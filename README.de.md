# 🏷️ TagVision

🌐 [Deutsch](README.de.md) · [English](README.md)

> **KI-gestützte Bildverschlagwortung und Volltextsuche für lokale Bildsammlungen**

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-FTS5-003B57?logo=sqlite&logoColor=white)
![LM Studio](https://img.shields.io/badge/LM%20Studio-kompatibel-purple)
![vLLM](https://img.shields.io/badge/vLLM-kompatibel-orange)
![Lizenz](https://img.shields.io/badge/Lizenz-MIT-green)

TagVision verbindet sich mit einem lokalen Vision-KI-Modell, analysiert Bilder, generiert beschreibende Schlüsselwörter und ermöglicht die Suche in der gesamten Bildsammlung — vollständig lokal, ohne Cloud.

---

## ✨ Features

![Systemübersicht](docs/system.png)

- 🤖 **KI-Verschlagwortung** – Bilder werden über eine OpenAI-kompatible API an ein lokales Vision-Modell gesendet
- 🗂️ **Nicht-destruktiv** – Schlüsselwörter werden als `.txt`-Sidecar-Dateien neben den Bildern gespeichert
- ⏭️ **Bereits verarbeitete überspringen** – Bilder mit vorhandener `.txt`-Datei werden nicht erneut verarbeitet
- 🔍 **Volltextsuche** – SQLite FTS5 mit Präfixsuche (z. B. `Berg` findet `Bergwandern`)
- ⚡ **Zwei Backends** – [LM Studio](https://lmstudio.ai) und [vLLM](https://github.com/vllm-project/vllm) werden unterstützt
- ⏸️ **Pausieren / Stoppen** – Verarbeitung jederzeit unterbrechen und fortsetzen
- 🖼️ **Bildvorschau** – Thumbnail-Raster mit Lightbox, Schlüsselwörter beim Hovern sichtbar
- ⏱️ **Performance-Log** – Verarbeitungszeit pro Bild zum Vergleich der Backends
- 🌐 **Deutsch / Englisch** – Sprache in den Einstellungen wechselbar, wird in der Konfiguration gespeichert
- 💾 **Persistente Konfiguration** – alle Einstellungen werden in `config.json` gespeichert

---

## 📸 Screenshots

| Verschlagworten | Suche | Einstellungen |
|---|---|---|
| ![Tab Verschlagworten](docs/screenshot-tagging.png) | ![Tab Suche](docs/screenshot-search.png) | ![Tab Index](docs/screenshot-index.png) |

> 📷 Du willst solche Bilder selbst erzeugen? Dann schau dir mein [3DStickman LoRA auf CivitAI](https://civitai.com/models/2498672/3dstickmanzit) an!*

---

## 🚀 Quickstart

### Voraussetzungen

- Python 3.10+
- [LM Studio](https://lmstudio.ai) **oder** [vLLM](https://github.com/vllm-project/vllm) lokal mit geladenem Vision-Modell
- Empfohlenes Modell: **Qwen2.5-VL** oder **Qwen3-VL** (beliebige Variante)

### Installation

```bash
# 1. Repository klonen
git clone https://github.com/joednemesis/tagvision.git
cd tagvision

# 2. Virtuelle Umgebung erstellen und aktivieren
python -m venv venv
source venv/bin/activate        # Linux / macOS
venv\Scripts\activate           # Windows

# 3. Abhängigkeiten installieren
pip install -r requirements.txt

# 4. Beispielkonfiguration kopieren und anpassen
cp config.example.json config.json
# → config.json öffnen und image_folder sowie Backend-URL eintragen

# 5. App starten
python app.py
```

Browser öffnen: **http://localhost:7842**

---

## ⚙️ Konfiguration

`config.example.json` nach `config.json` kopieren und anpassen:

```json
{
  "backend":      "lm-studio",
  "base_url":     "http://localhost:1234/v1",
  "api_key":      "lm-studio",
  "image_folder": "C:/Users/Benutzer/Bilder",
  "language":     "de"
}
```

| Feld | Beschreibung |
|---|---|
| `backend` | `"lm-studio"` oder `"vllm"` |
| `base_url` | Basis-URL des OpenAI-kompatiblen API-Endpunkts |
| `api_key` | API-Schlüssel — bei LM Studio beliebiger Text, bei vLLM ggf. echter Key |
| `image_folder` | Absoluter Pfad zum Bildordner (wird rekursiv durchsucht) |
| `language` | Oberflächensprache: `"de"` (Deutsch) oder `"en"` (Englisch) |

Alle Einstellungen können auch direkt im **Tab Einstellungen** der App geändert werden — keine manuelle Bearbeitung der Datei nötig.

---

## 🤖 Unterstützte Backends

### LM Studio

1. [LM Studio](https://lmstudio.ai) herunterladen und installieren
2. Ein Vision-Modell laden (z. B. `Qwen2.5-VL-7B-Instruct`)
3. Lokalen Server starten (Standard: `http://localhost:1234`)
4. In den TagVision-Einstellungen **LM Studio** als Backend auswählen

### vLLM

1. vLLM installieren: `pip install vllm`
2. Server starten:
   ```bash
   vllm serve Qwen/Qwen2.5-VL-7B-Instruct --port 8000
   ```
3. In den TagVision-Einstellungen **vLLM** auswählen (URL: `http://localhost:8000/v1`)

> **Performance-Hinweis:** vLLM verarbeitet Bilder typischerweise ca. 4× schneller als LM Studio.

---

## 🗂️ Funktionsweise

```
📁 Bildordner
    └── foto.jpg  ──→  [TagVision]  ──→  KI-Vision-Modell
                             │
                             ▼
                       foto.jpg.txt   ← Schlüsselwörter als Sidecar-Datei
                             │
                             ▼
                       SQLite FTS5 Index  ←→  Volltextsuche
```

1. **Scannen** – TagVision durchsucht den Ordner nach `.jpg`, `.jpeg`, `.png`, `.webp`-Dateien
2. **Überspringen** – Bilder mit vorhandener `.txt`-Datei werden ausgelassen
3. **Analysieren** – jedes Bild wird als Base64-kodierte Data-URL an das Vision-Modell gesendet
4. **Speichern** – die vom Modell generierten Schlüsselwörter werden in `<bild>.txt` geschrieben
5. **Indizieren** – Bildpfad und Schlüsselwörter werden in den SQLite FTS5-Index aufgenommen
6. **Suchen** – Suchanfragen laufen gegen den Index und liefern sofort passende Bilder

---

## 🔍 Suchindex

Der Suchindex ist eine SQLite-Datenbank (`picture_index.db`) mit der **FTS5**-Volltexterweiterung.

- **Präfixsuche** – Teilwörter funktionieren: `Berg` findet `Bergwandern`, `Bergsee`, …
- **Neu aufbauen** – indiziert alle vorhandenen `.txt`-Dateien neu
- **Bereinigen** – entfernt Indexeinträge für Bilder, die nicht mehr auf der Festplatte existieren
- **Leeren** – löscht den gesamten Index (`.txt`-Dateien bleiben erhalten)

Indexstatistiken (Gesamtanzahl, letztes Update) sind im **Tab Index** sichtbar.

---

## 🌐 Sprache

Die Oberfläche ist auf **Deutsch** und **Englisch** verfügbar. Umschalten über **Einstellungen → Sprache**. Die Auswahl wird in `config.json` gespeichert und beim nächsten Start wiederhergestellt.

---

## 📁 Projektstruktur

```
tagvision/
├── app.py                  # FastAPI-Backend (API + SSE + SQLite)
├── requirements.txt        # Python-Abhängigkeiten
├── config.example.json     # Beispielkonfiguration (nach config.json kopieren)
├── config.json             # Lokale Konfiguration (per .gitignore ausgeschlossen)
├── picture_index.db        # SQLite FTS5-Index (per .gitignore ausgeschlossen)
└── static/
    ├── index.html          # Single-Page-Frontend (HTML + CSS + JS)
    ├── favicon.ico
    └── favicon-32x32.png
```

---

## 📄 Lizenz

MIT-Lizenz — Details in [LICENSE](LICENSE).

---

<p align="center">Gebaut mit FastAPI · SQLite FTS5 · OpenAI-kompatiblen APIs · Pillow</p>
