import asyncio
import base64
import json
import re
import sqlite3
import time
from io import BytesIO
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from openai import OpenAI
from PIL import Image
from pydantic import BaseModel

app = FastAPI(title="TagVision")
app.mount("/static", StaticFiles(directory="static"), name="static")

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
DB_PATH = "picture_index.db"
CONFIG_PATH = "config.json"

DEFAULT_PROMPT_TEXT = (
    "Analysiere dieses Bild und erstelle ausschließlich eine kommagetrennte Liste "
    "mit deutschen Schlagworten (Keywords). "
    "Kein Fließtext, keine Nummerierung, keine Erklärungen – nur Keywords."
)

DEFAULT_CONFIG = {
    "backend": "lm-studio",
    "base_url": "http://localhost:1234/v1",
    "api_key": "lm-studio",
    "image_folder": "",
    "language": "de",
    "active_prompt_id": "default",
    "system_prompts": [
        {
            "id": "default",
            "name": "Standard Deutsch",
            "text": DEFAULT_PROMPT_TEXT,
        }
    ],
}


# ---------------------------------------------------------------------------
# Konfiguration
# ---------------------------------------------------------------------------

def load_config() -> dict:
    if Path(CONFIG_PATH).exists():
        try:
            saved = json.loads(Path(CONFIG_PATH).read_text(encoding="utf-8"))
            return {**DEFAULT_CONFIG, **saved}
        except Exception:
            pass
    return DEFAULT_CONFIG.copy()


def save_config(cfg: dict):
    Path(CONFIG_PATH).write_text(
        json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8"
    )


config = load_config()
lm_client = OpenAI(base_url=config["base_url"], api_key=config["api_key"])


def rebuild_client():
    global lm_client, config
    config = load_config()
    lm_client = OpenAI(base_url=config["base_url"], api_key=config["api_key"])


# ---------------------------------------------------------------------------
# Datenbank
# ---------------------------------------------------------------------------

def get_db() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    with get_db() as con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS images (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                path     TEXT NOT NULL UNIQUE,
                folder   TEXT NOT NULL,
                keywords TEXT NOT NULL
            );

            CREATE VIRTUAL TABLE IF NOT EXISTS images_fts USING fts5(
                filename,
                keywords,
                content = images,
                content_rowid = id
            );

            CREATE TRIGGER IF NOT EXISTS images_ai AFTER INSERT ON images BEGIN
                INSERT INTO images_fts(rowid, filename, keywords)
                VALUES (new.id, new.filename, new.keywords);
            END;

            CREATE TRIGGER IF NOT EXISTS images_ad AFTER DELETE ON images BEGIN
                INSERT INTO images_fts(images_fts, rowid, filename, keywords)
                VALUES ('delete', old.id, old.filename, old.keywords);
            END;

            CREATE TRIGGER IF NOT EXISTS images_au AFTER UPDATE ON images BEGIN
                INSERT INTO images_fts(images_fts, rowid, filename, keywords)
                VALUES ('delete', old.id, old.filename, old.keywords);
                INSERT INTO images_fts(rowid, filename, keywords)
                VALUES (new.id, new.filename, new.keywords);
            END;
        """)


def upsert_image(path: str, keywords: str):
    p = Path(path)
    with get_db() as con:
        con.execute("""
            INSERT INTO images (filename, path, folder, keywords)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(path) DO UPDATE SET keywords = excluded.keywords
        """, (p.name, str(p), str(p.parent), keywords))


init_db()


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

def extract_comfyui_prompt(image_path: str) -> str | None:
    try:
        img = Image.open(image_path)
        raw = img.info.get("prompt") or img.info.get("workflow")
        if not raw:
            return None
        data = json.loads(raw)
        texts: list[str] = []

        def collect(obj):
            if isinstance(obj, dict):
                for k, v in obj.items():
                    if k in ("text", "positive") and isinstance(v, str) and len(v) > 15:
                        texts.append(v.strip())
                    else:
                        collect(v)
            elif isinstance(obj, list):
                for item in obj:
                    collect(item)

        collect(data)
        return texts[0] if texts else None
    except Exception:
        return None


def image_to_base64(image_path: str, max_size: int = 1024) -> str:
    img = Image.open(image_path).convert("RGB")
    img.thumbnail((max_size, max_size), Image.LANCZOS)
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=85)
    b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
    return f"data:image/jpeg;base64,{b64}"


def make_thumbnail(image_path: str, max_size: int = 300) -> bytes:
    img = Image.open(image_path).convert("RGB")
    img.thumbnail((max_size, max_size), Image.LANCZOS)
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return buf.getvalue()


def analyze_image(image_path: str, comfyui_prompt: str | None, model_name: str, system_prompt: str = "") -> str:
    data_url = image_to_base64(image_path)

    user_text = system_prompt.strip() if system_prompt.strip() else DEFAULT_PROMPT_TEXT
    if comfyui_prompt:
        user_text += (
            f"\n\nDas Bild wurde mit folgendem Prompt erstellt (zur Unterstützung): "
            f"{comfyui_prompt[:400]}"
        )

    response = lm_client.chat.completions.create(
        model=model_name,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": data_url}},
                    {"type": "text", "text": user_text},
                ],
            }
        ],
        temperature=0.3,
        max_tokens=300,
    )

    raw = response.choices[0].message.content or ""
    return re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()


# ---------------------------------------------------------------------------
# API-Endpunkte
# ---------------------------------------------------------------------------

@app.get("/")
def root():
    return FileResponse("static/index.html")


# ---- Einstellungen ----

class PromptEntry(BaseModel):
    id: str
    name: str
    text: str


class SettingsModel(BaseModel):
    backend: str = "lm-studio"
    base_url: str = "http://localhost:1234/v1"
    api_key: str = "lm-studio"
    image_folder: str = ""
    language: str = "de"
    active_prompt_id: str = "default"
    system_prompts: list[PromptEntry] = []


@app.get("/api/settings")
def get_settings():
    return load_config()


@app.post("/api/settings")
def post_settings(s: SettingsModel):
    save_config(s.model_dump())
    rebuild_client()
    return {"ok": True}


# ---- Modelle ----

@app.get("/api/models")
def get_models():
    try:
        models = lm_client.models.list()
        return {"models": [m.id for m in models.data]}
    except Exception as e:
        return {"error": str(e), "models": []}


# ---- Thumbnails ----

@app.get("/api/thumbnail")
def thumbnail(path: str = Query(...), max_size: int = Query(300)):
    try:
        data = make_thumbnail(path, max_size=max_size)
        return Response(content=data, media_type="image/jpeg")
    except Exception as e:
        return Response(content=str(e), status_code=404)


# ---- Scan ----

class ScanRequest(BaseModel):
    folder_path: str


@app.post("/api/scan")
def scan_folder(req: ScanRequest):
    folder = Path(req.folder_path)
    if not folder.exists() or not folder.is_dir():
        return {"error": f"Ordner nicht gefunden: {req.folder_path}"}

    images = []
    for f in sorted(folder.iterdir()):
        if f.suffix.lower() in IMAGE_EXTENSIONS:
            images.append({
                "name": f.name,
                "path": str(f),
                "has_txt": f.with_suffix(".txt").exists(),
                "has_comfy_prompt": extract_comfyui_prompt(str(f)) is not None,
            })

    pending = sum(1 for i in images if not i["has_txt"])
    return {"images": images, "total": len(images), "pending": pending}


# ---- Index ----

@app.get("/api/index/stats")
def index_stats():
    with get_db() as con:
        total = con.execute("SELECT COUNT(*) FROM images").fetchone()[0]
        folders = con.execute(
            "SELECT folder, COUNT(*) as cnt FROM images GROUP BY folder ORDER BY folder"
        ).fetchall()
    return {"total": total, "folders": [dict(r) for r in folders]}


@app.post("/api/index/build")
def build_index(req: ScanRequest):
    folder = Path(req.folder_path)
    if not folder.exists() or not folder.is_dir():
        return {"error": f"Ordner nicht gefunden: {req.folder_path}"}

    added = 0
    for txt in sorted(folder.glob("*.txt")):
        img_path = None
        for ext in IMAGE_EXTENSIONS:
            candidate = txt.with_suffix(ext)
            if candidate.exists():
                img_path = candidate
                break
        if img_path is None:
            continue
        keywords = txt.read_text(encoding="utf-8").strip()
        if keywords:
            upsert_image(str(img_path), keywords)
            added += 1

    return {"indexed": added}


@app.post("/api/index/cleanup")
def cleanup_index():
    """Entfernt Einträge aus dem Index, deren Bilddatei nicht mehr existiert."""
    with get_db() as con:
        paths = con.execute("SELECT id, path FROM images").fetchall()
        removed = 0
        for row in paths:
            if not Path(row["path"]).exists():
                con.execute("DELETE FROM images WHERE id = ?", (row["id"],))
                removed += 1
        if removed:
            con.execute("INSERT INTO images_fts(images_fts) VALUES('rebuild')")
    return {"removed": removed}


@app.post("/api/index/clear")
def clear_index():
    with get_db() as con:
        con.executescript("""
            DELETE FROM images;
            INSERT INTO images_fts(images_fts) VALUES('rebuild');
        """)
    return {"ok": True}


# ---- Suche ----

@app.get("/api/search")
def search(
    q: str = Query(...),
    mode: str = Query("and"),
):
    terms = [t.strip() for t in q.split(",") if t.strip()]
    if not terms:
        return {"results": []}

    connector = " AND " if mode == "and" else " OR "
    fts_query = connector.join(f'"{t}"*' for t in terms)

    with get_db() as con:
        rows = con.execute(
            """
            SELECT i.filename, i.path, i.folder, i.keywords
            FROM images_fts f
            JOIN images i ON i.id = f.rowid
            WHERE images_fts MATCH ?
            ORDER BY rank
            LIMIT 500
            """,
            (fts_query,),
        ).fetchall()

    return {"results": [dict(r) for r in rows], "count": len(rows)}


# ---- Verarbeitung ----

proc_state = {"paused": False, "stopped": False}


@app.post("/api/process/pause")
def process_pause():
    proc_state["paused"] = True
    return {"ok": True}


@app.post("/api/process/resume")
def process_resume():
    proc_state["paused"] = False
    return {"ok": True}


@app.post("/api/process/stop")
def process_stop():
    proc_state["stopped"] = True
    return {"ok": True}


@app.get("/api/process")
async def process_folder(
    folder_path: str = Query(...),
    model_name: str = Query("qwen3-vl-8b-instruct-abliterated-v2@q4_k_m"),
):
    folder = Path(folder_path)

    async def event_stream():
        proc_state["paused"] = False
        proc_state["stopped"] = False
        cfg = load_config()
        prompts_list = cfg.get("system_prompts", [])
        active_id = cfg.get("active_prompt_id", "")
        sys_prompt_text = next((p["text"] for p in prompts_list if p["id"] == active_id), "")

        images = sorted(f for f in folder.iterdir() if f.suffix.lower() in IMAGE_EXTENSIONS)
        pending = [f for f in images if not f.with_suffix(".txt").exists()]

        yield f"data: {json.dumps({'type': 'start', 'total': len(pending)})}\n\n"

        for i, img_path in enumerate(pending):
            # Pause: warten bis fortgesetzt oder gestoppt
            while proc_state["paused"] and not proc_state["stopped"]:
                await asyncio.sleep(0.5)

            if proc_state["stopped"]:
                yield f"data: {json.dumps({'type': 'stopped', 'done': i})}\n\n"
                return

            try:
                comfyui_prompt = extract_comfyui_prompt(str(img_path))
                t_start = time.perf_counter()
                keywords = await asyncio.to_thread(
                    analyze_image, str(img_path), comfyui_prompt, model_name, sys_prompt_text
                )
                duration = round(time.perf_counter() - t_start, 1)
                img_path.with_suffix(".txt").write_text(keywords, encoding="utf-8")
                upsert_image(str(img_path), keywords)
                yield f"data: {json.dumps({'type': 'progress', 'current': i + 1, 'total': len(pending), 'file': img_path.name, 'keywords': keywords, 'had_comfy': comfyui_prompt is not None, 'duration': duration})}\n\n"
            except Exception as e:
                yield f"data: {json.dumps({'type': 'error', 'file': img_path.name, 'error': str(e)})}\n\n"

            await asyncio.sleep(0.05)

        yield f"data: {json.dumps({'type': 'done', 'total': len(pending)})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=7842, reload=True)
