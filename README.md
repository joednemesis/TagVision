# 🏷️ TagVision

🌐 [Deutsch](README.de.md) · [English](README.md)

> **AI-powered image keyword tagging and full-text search for local image collections**

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-FTS5-003B57?logo=sqlite&logoColor=white)
![LM Studio](https://img.shields.io/badge/LM%20Studio-compatible-purple)
![vLLM](https://img.shields.io/badge/vLLM-compatible-orange)
![License](https://img.shields.io/badge/License-MIT-green)

TagVision connects to a local vision AI model, analyzes your images, generates descriptive keywords, and lets you search your entire image library in milliseconds — all running 100% locally, no cloud required.

---

## ✨ Features

![System overview](docs/system.png)

- 🤖 **AI keyword generation** – images are sent to a local vision model via OpenAI-compatible API
- 🗂️ **Non-destructive** – keywords are saved as `.txt` sidecar files next to each image
- ⏭️ **Skip existing** – images with an existing `.txt` file are never processed twice
- 🔍 **Full-text search** – SQLite FTS5 index with prefix search (e.g. `Mount` finds `Mountain`)
- ⚡ **Two backends** – [LM Studio](https://lmstudio.ai) and [vLLM](https://github.com/vllm-project/vllm) supported
- ⏸️ **Pause / Stop** – interrupt processing at any time and resume where you left off
- 🖼️ **Image preview** – thumbnail grid with lightbox viewer, keywords shown on hover
- ⏱️ **Performance log** – per-image processing time for backend comparison
- 🌐 **German / English UI** – switch language in settings, persisted to config
- 💾 **Persistent config** – all settings saved to `config.json`

---

## 📸 Screenshots

| Tagging | Search | Settings |
|---|---|---|
| ![Tagging tab](docs/screenshot-tagging.png) | ![Search tab](docs/screenshot-search.png) | ![Index tab](docs/screenshot-index.png) |

> 📷 Want to generate images like these yourself? Check out my [3DStickman LoRA on CivitAI](https://civitai.com/models/2498672/3dstickmanzit)!*

---

## 🚀 Quickstart

### Prerequisites

- Python 3.10+
- [LM Studio](https://lmstudio.ai) **or** [vLLM](https://github.com/vllm-project/vllm) running locally with a vision model loaded
- Recommended model: any **Qwen2.5-VL** or **Qwen3-VL** variant

### Installation

```bash
# 1. Clone the repository
git clone https://github.com/joednemesis/tagvision.git
cd tagvision

# 2. Create and activate a virtual environment
python -m venv venv
source venv/bin/activate        # Linux / macOS
venv\Scripts\activate           # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy and edit the example config
cp config.example.json config.json
# → open config.json and set your image_folder and backend URL

# 5. Start the app
python app.py
```

Open **http://localhost:7842** in your browser.

---

## ⚙️ Configuration

Copy `config.example.json` to `config.json` and adjust the values:

```json
{
  "backend":      "lm-studio",
  "base_url":     "http://localhost:1234/v1",
  "api_key":      "lm-studio",
  "image_folder": "C:/Users/you/Pictures",
  "language":     "en"
}
```

| Field | Description |
|---|---|
| `backend` | `"lm-studio"` or `"vllm"` |
| `base_url` | Base URL of the OpenAI-compatible API endpoint |
| `api_key` | API key — use any string for LM Studio, real key for vLLM if needed |
| `image_folder` | Absolute path to your image folder (scanned recursively) |
| `language` | UI language: `"de"` (German) or `"en"` (English) |

All settings can also be changed in the **Settings tab** of the UI — no manual file editing required.

---

## 🤖 Supported Backends

### LM Studio

1. Download and install [LM Studio](https://lmstudio.ai)
2. Load a vision model (e.g. `Qwen2.5-VL-7B-Instruct`)
3. Start the local server (default: `http://localhost:1234`)
4. Select **LM Studio** as backend in TagVision settings

### vLLM

1. Install vLLM: `pip install vllm`
2. Start the server:
   ```bash
   vllm serve Qwen/Qwen2.5-VL-7B-Instruct --port 8000
   ```
3. Select **vLLM** as backend in TagVision settings (URL: `http://localhost:8000/v1`)

> **Performance note:** vLLM typically processes images ~4× faster than LM Studio.

---

## 🗂️ How it works

```
📁 Image folder
    └── photo.jpg  ──→  [TagVision]  ──→  AI Vision Model
                              │
                              ▼
                        photo.jpg.txt   ← keywords saved as sidecar file
                              │
                              ▼
                        SQLite FTS5 Index  ←→  Full-text search
```

1. **Scan** – TagVision scans your folder for `.jpg`, `.jpeg`, `.png`, `.webp` images
2. **Skip** – images that already have a `.txt` sidecar file are skipped
3. **Analyze** – each image is sent to the vision model as a base64-encoded data URL
4. **Save** – the model's comma-separated keywords are written to `<image>.txt`
5. **Index** – the image path and keywords are added to the SQLite FTS5 index
6. **Search** – queries run against the index and return matching images instantly

---

## 🔍 Search Index

The search index is a SQLite database (`picture_index.db`) using the **FTS5** full-text search extension.

- **Prefix search** – partial words work: `Mount` matches `Mountain`, `Mountaintop`, …
- **Rebuild** – re-indexes all existing `.txt` files from scratch
- **Cleanup** – removes index entries for images that no longer exist on disk
- **Clear** – wipes the entire index (does not delete `.txt` files)

Index statistics (total images, last update) are shown in the **Index tab**.

---

## 🌐 Language

The UI is available in **German** and **English**. Switch via **Settings → Language**. The selection is saved to `config.json` and restored on the next page load.

---

## 📁 Project structure

```
tagvision/
├── app.py                  # FastAPI backend (API + SSE + SQLite)
├── requirements.txt        # Python dependencies
├── config.example.json     # Example configuration (copy to config.json)
├── config.json             # Your local config (git-ignored)
├── picture_index.db        # SQLite FTS5 index (git-ignored)
└── static/
    ├── index.html          # Single-page frontend (HTML + CSS + JS)
    ├── favicon.ico
    └── favicon-32x32.png
```

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

<p align="center">Built with FastAPI · SQLite FTS5 · OpenAI-compatible APIs · Pillow</p>
