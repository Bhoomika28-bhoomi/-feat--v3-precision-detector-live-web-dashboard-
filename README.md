# 👏 clap-AGI v3

<div align="center">

![clap-AGI Banner](<img width="617" height="168" alt="image" src="https://github.com/user-attachments/assets/5075cf3e-4d7c-4fdb-b29b-649f445574eb" />
g)
<!-- 📸 Replace with your banner/hero screenshot -->

**Precision Clap Detection + Live Web Dashboard**
*Control your computer with the sound of a clap.*

[![Python](https://img.shields.io/badge/Python-3.8+-blue?logo=python&logoColor=white)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-2.x-black?logo=flask)](https://flask.palletsprojects.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-macOS%20%7C%20Linux%20%7C%20Windows-lightgrey)]()

</div>

---

## 📖 Overview

**clap-AGI v3** is a real-time clap-detection engine that maps sound patterns to system actions — think smart home, but for your laptop. Built on a **5-gate precision detector**, it completely eliminates false positives from music, fans, voices, and ambient noise.

---

## 🖼️ Screenshots

### 🌐 Live Web Dashboard
![Dashboard Screenshot](<img width="1600" height="731" alt="image" src="https://github.com/user-attachments/assets/d5cc18c9-18b7-4d86-9c04-6825dde6a845" />
)
<!-- 📸 Upload your dashboard screenshot here → rename it to screenshots/dashboard.png -->

---

### 📊 Audio Meter & Threshold Slider
![Audio Meter](<img width="1323" height="776" alt="image" src="https://github.com/user-attachments/assets/c78bd48d-e129-4f53-bb02-6e958a5f2494" />
)
<!-- 📸 Upload your audio meter screenshot here → rename it to screenshots/audio_meter.png -->

---

### 📋 Event Log
![Event Log](<img width="1293" height="718" alt="image" src="https://github.com/user-attachments/assets/cd3a56e2-d9a0-4581-9010-562aa7c81107" />
)
<!-- 📸 Upload your event log screenshot here → rename it to screenshots/event_log.png -->

---

### 🖥️ Terminal / CLI View
![Terminal View](<img width="1293" height="596" alt="image" src="https://github.com/user-attachments/assets/8c4c67c7-e058-4b6e-a6cd-0ff7bd03ea2e" />
)
<!-- 📸 Upload your terminal screenshot here → rename it to screenshots/terminal.png -->

---

## ✨ What's New in v3

| Feature | Details |
|---|---|
| 🧠 5-Gate Detector | Absolute threshold + SNR + Impulse sharpness + Sustain guard + ZCR gate |
| 📊 Adaptive Noise Floor | Continuously measures ambient noise; clap must be **6×** louder |
| 🌐 Live Web Dashboard | `http://localhost:5001` — real-time event log, audio meter, threshold slider |
| 🎯 Zero False Positives | Music, fans, voices, and echoes no longer trigger claps |

---

## 🚀 Quick Start

### 1. Clone the repo

```bash
git clone https://github.com/bhoomika28-bhoomi/clap-AGI.git
cd clap-AGI
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Run

```bash
python app.py
# Choose option 2 → starts listening + opens dashboard at http://localhost:5001
```

> 💡 **Tip:** The dashboard opens automatically in your browser. Use the threshold slider to tune sensitivity without restarting.

---

## 🧠 5-Gate Precision Detector

Every audio chunk must pass **all 5 gates** to register as a clap. This makes false positives virtually impossible.

| # | Gate | Check | Rejects |
|---|---|---|---|
| 1 | **Absolute Threshold** | `peak > 2500` | Very quiet sounds |
| 2 | **SNR Ratio** | `peak > 6× noise floor` | Continuous background noise |
| 3 | **Impulse Ratio** | `peak > 3× chunk RMS` | Sustained sounds (music, fans) |
| 4 | **Sustain Guard** | No loud audio in last 40ms | Music, A/C, echoes |
| 5 | **ZCR Gate** | Zero-crossing rate `> 0.015` | Pure hum / drone |

---

## 🌐 Web Dashboard

Open **`http://localhost:5001`** in your browser to access:

- 📈 **Live audio meter** with threshold marker
- 🃏 **KPI cards** — total claps, last peak, noise floor, threshold
- 💫 **Clap ring animation** on every detection
- 📋 **Full event log** with timestamps
- 🎚️ **Live threshold slider** — no restart needed

---

## ⚙️ Configuration (`config.json`)

| Key | Default | Description |
|---|---|---|
| `threshold` | `2500` | Absolute peak floor |
| `snr_ratio` | `6.0` | Peak ÷ noise-floor ratio |
| `impulse_ratio` | `3.0` | Peak ÷ chunk-RMS ratio |
| `min_delay` | `0.18` | Minimum seconds between claps |
| `max_delay` | `0.85` | Max seconds before pattern resets |
| `cooldown` | `1.5` | Pause (seconds) after pattern fires |

---

## 📁 Project Structure

```
clap-AGI/
├── app.py                  # Main application entry point
├── templates/
│   └── dashboard.html      # Live web dashboard UI
├── config.json             # Tunable detector config
├── requirements.txt        # Python dependencies
├── screenshots/            # 📸 Add your screenshots here
│   ├── banner.png
│   ├── dashboard.png
│   ├── audio_meter.png
│   ├── event_log.png
│   └── terminal.png
└── README.md
```

---

## 🖥️ Platform Support

| Platform | Status | URL Open Command |
|---|---|---|
| 🍎 macOS | ✅ Supported | `open https://...` |
| 🐧 Linux | ✅ Supported | `xdg-open https://...` |
| 🪟 Windows | ✅ Supported | `start https://...` |

---

## 🔧 Requirements

- Python 3.8+
- Microphone access
- Modern web browser (for dashboard)

---

## 🤝 Contributing

Pull requests are welcome! For major changes, please open an issue first to discuss what you'd like to change.


---

## 📄 License

MIT © [@ChethanKumar485](https://github.com/ChethanKumar485) & [@bhoomika28-bhoomi](https://github.com/bhoomika28-bhoomi)

---

<div align="center">
  Made with 👏 and Python
</div>
