"""
clap-AGI v3 – Precision Clap Detection + Live Web Dashboard
────────────────────────────────────────────────────────────
Improvements over v2:
  • Adaptive noise-floor  – baseline RMS is measured continuously;
    a clap must exceed it by a configurable SNR ratio (default 6×).
  • Impulse sharpness test – the peak must be ≥ 3× the chunk RMS
    (claps are brief & spiky; continuous noise / speech is not).
  • Sustain guard (40 ms)  – unchanged, still prevents music/fans.
  • Warm-up window         – unchanged, discards mic init noise.
  • Zero-crossing rate gate – real claps have a distinctive ZCR
    spike at onset; pure hum / air-con does not.
  • Flask web dashboard    – http://localhost:5001 shows live events,
    clap count, and lets you adjust the threshold from the browser.
"""

import pyaudio
import numpy as np
import time, os, sys, platform, threading, json, webbrowser
from datetime import datetime
from pathlib import Path
from collections import deque

# ── optional Flask import ────────────────────────────────────────────
try:
    from flask import Flask, jsonify, request, render_template
    FLASK_AVAILABLE = True
except ImportError:
    FLASK_AVAILABLE = False

# ─────────────────────────────────────────────
#  DEFAULT CONFIG
# ─────────────────────────────────────────────
DEFAULT_CONFIG = {
    "threshold":    2500,   # Absolute peak floor (secondary guard)
    "snr_ratio":    6.0,    # Peak must be snr_ratio × noise_floor RMS
    "impulse_ratio":3.0,    # Peak must be impulse_ratio × chunk RMS
    "min_delay":    0.18,   # Min seconds between claps
    "max_delay":    0.85,   # Max seconds between claps before reset
    "cooldown":     1.5,    # Seconds to pause after pattern fires
    "web_port":     5001,   # Port for the live web dashboard
    "actions": {
        "single": {
            "enabled": True,
            "description": "Single Clap → Hello!",
            "command": ""
        },
        "double": {
            "enabled": True,
            "description": "Double Clap → Open YouTube",
            "command": "open https://youtube.com"   # macOS; see README for Linux/Windows
        },
        "triple": {
            "enabled": True,
            "description": "Triple Clap → Open GitHub",
            "command": "open https://github.com/bhoomika28-bhoomi"
        }
    }
}

CONFIG_FILE = Path("config.json")

# ─────────────────────────────────────────────
#  COLOUR HELPERS
# ─────────────────────────────────────────────
CYAN   = "\033[96m"; GREEN  = "\033[92m"; YELLOW = "\033[93m"
RED    = "\033[91m"; BOLD   = "\033[1m";  DIM    = "\033[2m"; RESET  = "\033[0m"
def c(text, colour=CYAN): return f"{colour}{text}{RESET}"

def banner():
    print(f"""
{CYAN}{BOLD}
  ██████╗██╗      █████╗ ██████╗       █████╗  ██████╗ ██╗
 ██╔════╝██║     ██╔══██╗██╔══██╗     ██╔══██╗██╔════╝ ██║
 ██║     ██║     ███████║██████╔╝     ███████║██║  ███╗██║
 ██║     ██║     ██╔══██║██╔═══╝      ██╔══██║██║   ██║██║
 ╚██████╗███████╗██║  ██║██║          ██║  ██║╚██████╔╝██║
  ╚═════╝╚══════╝╚═╝  ╚═╝╚═╝          ╚═╝  ╚═╝ ╚═════╝ ╚═╝
{RESET}
{DIM}  v3 · Precision Detection · Live Dashboard · bhoomika28-bhoomi{RESET}
""")

# ─────────────────────────────────────────────
#  SHARED STATE  (detector ↔ web server)
# ─────────────────────────────────────────────
state = {
    "events":       deque(maxlen=50),  # last 50 clap events
    "total":        0,
    "noise_floor":  0.0,
    "last_peak":    0,
    "listening":    False,
}
state_lock = threading.Lock()

def record_event(pattern: str, clap_count: int, peak: int):
    with state_lock:
        state["events"].appendleft({
            "time":    datetime.now().strftime("%H:%M:%S"),
            "pattern": pattern,
            "count":   clap_count,
            "peak":    peak,
        })
        state["total"] += clap_count

# ─────────────────────────────────────────────
#  DESKTOP NOTIFICATION
# ─────────────────────────────────────────────
def notify(title: str, message: str):
    system = platform.system()
    try:
        if system == "Darwin":
            os.system(f'osascript -e \'display notification "{message}" with title "{title}"\'')
        elif system == "Linux":
            os.system(f'notify-send "{title}" "{message}" 2>/dev/null || true')
        elif system == "Windows":
            ps = (
                f'[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications,'
                f'ContentType=WindowsRuntime]>$null;'
                f'$t=[Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent('
                f'[Windows.UI.Notifications.ToastTemplateType]::ToastText02);'
                f'$t.GetElementsByTagName("text")[0].AppendChild($t.CreateTextNode("{title}"))>$null;'
                f'$t.GetElementsByTagName("text")[1].AppendChild($t.CreateTextNode("{message}"))>$null;'
                f'[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("clap-AGI")'
                f'.Show([Windows.UI.Notifications.ToastNotification]::new($t))'
            )
            os.system(f'powershell -Command "{ps}"')
    except Exception:
        pass

def terminal_popup(title: str, message: str, colour=GREEN):
    width = max(len(title), len(message)) + 6
    border = "─" * width
    print(f"\n{colour}{BOLD}┌{border}┐")
    print(f"│  {title.center(width - 2)}  │")
    print(f"├{border}┤")
    print(f"│  {message.ljust(width - 2)}  │")
    print(f"└{border}┘{RESET}\n")

# ─────────────────────────────────────────────
#  CONFIG MANAGEMENT
# ─────────────────────────────────────────────
def load_config() -> dict:
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE) as f:
                saved = json.load(f)
            merged = {**DEFAULT_CONFIG, **saved}
            merged["actions"] = {**DEFAULT_CONFIG["actions"], **saved.get("actions", {})}
            return merged
        except json.JSONDecodeError:
            print(c("⚠  config.json malformed – using defaults.", YELLOW))
    return DEFAULT_CONFIG.copy()

def save_config(cfg: dict):
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=2)
    print(c("✔  Configuration saved.", GREEN))

# ─────────────────────────────────────────────
#  ACTION DISPATCHER
# ─────────────────────────────────────────────
def run_action(pattern: str, cfg: dict, peak: int):
    action = cfg["actions"].get(pattern, {})
    if not action.get("enabled", True):
        return

    ts   = datetime.now().strftime("%H:%M:%S")
    desc = action.get("description", pattern)
    cmd  = action.get("command", "").strip()
    cnt  = {"single": 1, "double": 2, "triple": 3}.get(pattern, 0)
    colour = GREEN if pattern == "single" else CYAN if pattern == "double" else YELLOW

    terminal_popup(f"👏  {pattern.capitalize()} Clap  [{ts}]", desc, colour)
    notify(f"clap-AGI · {pattern.capitalize()} clap", desc)
    record_event(pattern, cnt, peak)

    if cmd:
        print(c(f"  ▶  {cmd}", DIM))
        threading.Thread(target=os.system, args=(cmd,), daemon=True).start()
    else:
        msgs = {
            "single": c(f"  👋  Hello! Single clap at {ts}", GREEN),
            "double": c("  🚀  Double clap! Set a command in config.json", CYAN),
            "triple": c("  ⚡  Triple clap! Set a command in config.json", YELLOW),
        }
        print(msgs.get(pattern, ""))

# ─────────────────────────────────────────────
#  PRECISION CLAP DETECTOR
# ─────────────────────────────────────────────
def is_clap(audio_chunk: np.ndarray, peak: int, cfg: dict,
            noise_rms: float, last_peak_time: float, now: float) -> bool:
    """
    Multi-gate clap test – ALL must pass:
      1. Absolute threshold   – basic amplitude floor
      2. SNR gate             – peak > snr_ratio × noise_floor
      3. Impulse gate         – peak > impulse_ratio × chunk RMS  (clap = spiky)
      4. Sustain guard        – not continuous loud audio (< 40 ms gap)
      5. ZCR gate             – zero-crossing rate must be high  (transient onset)
    """
    # Gate 1 – absolute floor
    if peak < cfg["threshold"]:
        return False

    # Gate 2 – SNR above adaptive noise floor
    if noise_rms > 0 and (peak / noise_rms) < cfg.get("snr_ratio", 6.0):
        return False

    # Gate 3 – impulse sharpness
    chunk_rms = float(np.sqrt(np.mean(audio_chunk.astype(np.float64) ** 2)))
    if chunk_rms > 0 and (peak / chunk_rms) < cfg.get("impulse_ratio", 3.0):
        return False

    # Gate 4 – sustain guard  (< 40 ms = continuous noise)
    if (now - last_peak_time) < 0.04:
        return False

    # Gate 5 – ZCR (zero-crossing rate) must be in clap range
    signs    = np.sign(audio_chunk)
    zcr      = float(np.sum(np.abs(np.diff(signs))) / (2 * len(audio_chunk)))
    # Real claps: ZCR typically 0.02 – 0.35. Hum/fans: very low ZCR.
    if zcr < 0.015:
        return False

    return True


# ─────────────────────────────────────────────
#  AUDIO LISTENER  (runs in its own thread)
# ─────────────────────────────────────────────
def listen(cfg: dict):
    CHUNK    = 1024
    FORMAT   = pyaudio.paInt16
    CHANNELS = 1
    RATE     = 44100
    NOISE_WINDOW = 40   # frames used to estimate ambient noise floor

    try:
        pa     = pyaudio.PyAudio()
        stream = pa.open(format=FORMAT, channels=CHANNELS, rate=RATE,
                         input=True, frames_per_buffer=CHUNK)
    except Exception as e:
        print(c(f"✖  Microphone error: {e}", RED))
        sys.exit(1)

    print(f"\n{GREEN}{BOLD}🎙  Listening…{RESET}  {DIM}(Ctrl+C to stop){RESET}")
    print(f"{DIM}    threshold={cfg['threshold']}  snr={cfg.get('snr_ratio',6)}×  "
          f"impulse={cfg.get('impulse_ratio',3)}×  "
          f"min_delay={cfg['min_delay']}s  max_delay={cfg['max_delay']}s{RESET}\n")

    last_clap_time  = 0.0
    clap_count      = 0
    cooldown_until  = 0.0
    warmup_until    = time.time() + 1.0   # slightly longer warm-up
    last_peak_time  = 0.0
    last_fire_peak  = 0

    # Circular buffer of recent RMS values for adaptive noise floor
    noise_buf = deque(maxlen=NOISE_WINDOW)

    with state_lock:
        state["listening"] = True

    try:
        while True:
            data       = stream.read(CHUNK, exception_on_overflow=False)
            audio_data = np.frombuffer(data, dtype=np.int16)
            peak       = int(np.abs(audio_data).max())
            rms        = float(np.sqrt(np.mean(audio_data.astype(np.float64) ** 2)))
            now        = time.time()

            # Update shared state for web dashboard
            with state_lock:
                state["last_peak"]    = peak
                state["noise_floor"]  = float(np.mean(noise_buf)) if noise_buf else 0.0

            # ── 1. Warm-up ───────────────────────────────────────────────
            if now < warmup_until:
                noise_buf.append(rms)
                continue

            # ── 2. Cooldown ──────────────────────────────────────────────
            if now < cooldown_until:
                if clap_count > 0:
                    clap_count = 0
                noise_buf.append(rms)
                continue

            noise_rms = float(np.mean(noise_buf)) if noise_buf else 1.0

            # ── 3. Clap gate ─────────────────────────────────────────────
            if is_clap(audio_data, peak, cfg, noise_rms, last_peak_time, now):
                last_peak_time = now
                elapsed = now - last_clap_time

                if elapsed > cfg["min_delay"]:
                    if clap_count > 0 and elapsed < cfg["max_delay"]:
                        clap_count += 1
                    else:
                        clap_count = 1

                    last_clap_time = now
                    last_fire_peak = peak
                    snr = round(peak / noise_rms, 1) if noise_rms else "∞"
                    dot = "●" * clap_count
                    print(f"  {CYAN}{dot}{RESET}  clap #{clap_count}  "
                          f"{DIM}peak={peak}  snr={snr}×{RESET}")
            else:
                # Only update noise floor when audio is quiet
                if peak < cfg["threshold"]:
                    noise_buf.append(rms)

            # ── 4. Fire pattern after silence ────────────────────────────
            if clap_count > 0 and (now - last_clap_time) > cfg["max_delay"]:
                pattern = {1: "single", 2: "double", 3: "triple"}.get(clap_count)
                if pattern:
                    run_action(pattern, cfg, last_fire_peak)
                elif clap_count > 3:
                    terminal_popup("👏 Many claps!", f"{clap_count} claps detected", YELLOW)
                    notify("clap-AGI", f"{clap_count} claps!")
                    record_event("many", clap_count, last_fire_peak)

                clap_count     = 0
                cooldown_until = now + cfg["cooldown"]

    except KeyboardInterrupt:
        print(f"\n{YELLOW}Stopping listener…{RESET}")
    finally:
        with state_lock:
            state["listening"] = False
        stream.stop_stream()
        stream.close()
        pa.terminate()
        print(c("🛑  Microphone released.", RED))


# ─────────────────────────────────────────────
#  FLASK WEB DASHBOARD
# ─────────────────────────────────────────────
def create_app(cfg: dict):
    flask_app = Flask(__name__, template_folder="templates")

    @flask_app.route("/")
    def index():
        return render_template("dashboard.html")

    @flask_app.route("/api/state")
    def api_state():
        with state_lock:
            return jsonify({
                "events":      list(state["events"]),
                "total":       state["total"],
                "noise_floor": round(state["noise_floor"], 1),
                "last_peak":   state["last_peak"],
                "listening":   state["listening"],
                "threshold":   cfg["threshold"],
            })

    @flask_app.route("/api/threshold", methods=["POST"])
    def api_threshold():
        val = request.json.get("value")
        try:
            cfg["threshold"] = int(val)
            save_config(cfg)
            return jsonify({"ok": True, "threshold": cfg["threshold"]})
        except (TypeError, ValueError):
            return jsonify({"ok": False}), 400

    return flask_app


def start_web(cfg: dict, port: int):
    if not FLASK_AVAILABLE:
        print(c("⚠  Flask not installed – web dashboard disabled.\n   pip install flask", YELLOW))
        return
    app = create_app(cfg)
    print(c(f"🌐  Dashboard → http://localhost:{port}", CYAN))
    # Open browser after a short delay
    threading.Timer(1.5, lambda: webbrowser.open(f"http://localhost:{port}")).start()
    app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)


# ─────────────────────────────────────────────
#  SETTINGS MENU
# ─────────────────────────────────────────────
def settings_menu(cfg: dict) -> dict:
    while True:
        print(f"\n{BOLD}── Settings ────────────────────────────────{RESET}")
        print(f"  1) Absolute threshold   : {c(cfg['threshold'])}")
        print(f"  2) SNR ratio            : {c(cfg.get('snr_ratio', 6.0))}× noise floor")
        print(f"  3) Impulse ratio        : {c(cfg.get('impulse_ratio', 3.0))}× chunk RMS")
        print(f"  4) Min clap delay (s)   : {c(cfg['min_delay'])}")
        print(f"  5) Max clap delay (s)   : {c(cfg['max_delay'])}")
        print(f"  6) Cooldown (s)         : {c(cfg['cooldown'])}")
        print(f"  7) Single-clap action   : {c(cfg['actions']['single']['description'])}")
        print(f"  8) Double-clap action   : {c(cfg['actions']['double']['description'])}")
        print(f"  9) Triple-clap action   : {c(cfg['actions']['triple']['description'])}")
        print(f" 10) Toggle single clap   : {c('ON' if cfg['actions']['single']['enabled'] else 'OFF')}")
        print(f" 11) Toggle double clap   : {c('ON' if cfg['actions']['double']['enabled'] else 'OFF')}")
        print(f" 12) Toggle triple clap   : {c('ON' if cfg['actions']['triple']['enabled'] else 'OFF')}")
        print(f"  s) Save & return   |  q) Return without saving")

        choice = input(f"\n{BOLD}Select option: {RESET}").strip().lower()
        if choice == "1":
            v = input(f"Threshold (current {cfg['threshold']}): ").strip()
            if v.isdigit(): cfg["threshold"] = int(v)
        elif choice == "2":
            v = input(f"SNR ratio (current {cfg.get('snr_ratio',6.0)}): ").strip()
            try: cfg["snr_ratio"] = float(v)
            except ValueError: pass
        elif choice == "3":
            v = input(f"Impulse ratio (current {cfg.get('impulse_ratio',3.0)}): ").strip()
            try: cfg["impulse_ratio"] = float(v)
            except ValueError: pass
        elif choice == "4":
            v = input(f"Min delay (current {cfg['min_delay']}): ").strip()
            try: cfg["min_delay"] = float(v)
            except ValueError: pass
        elif choice == "5":
            v = input(f"Max delay (current {cfg['max_delay']}): ").strip()
            try: cfg["max_delay"] = float(v)
            except ValueError: pass
        elif choice == "6":
            v = input(f"Cooldown (current {cfg['cooldown']}): ").strip()
            try: cfg["cooldown"] = float(v)
            except ValueError: pass
        elif choice in ("7","8","9"):
            key = {"7":"single","8":"double","9":"triple"}[choice]
            desc = input(f"Description for {key} clap: ").strip()
            cmd  = input(f"Shell command (blank=built-in): ").strip()
            if desc: cfg["actions"][key]["description"] = desc
            cfg["actions"][key]["command"] = cmd
        elif choice == "10": cfg["actions"]["single"]["enabled"] = not cfg["actions"]["single"]["enabled"]
        elif choice == "11": cfg["actions"]["double"]["enabled"] = not cfg["actions"]["double"]["enabled"]
        elif choice == "12": cfg["actions"]["triple"]["enabled"] = not cfg["actions"]["triple"]["enabled"]
        elif choice == "s": save_config(cfg); break
        elif choice == "q": break
        else: print(c("Unknown option.", YELLOW))
    return cfg


# ─────────────────────────────────────────────
#  MAIN
# ─────────────────────────────────────────────
def main():
    banner()
    cfg = load_config()

    while True:
        print(f"{BOLD}── Main Menu ───────────────────────────────{RESET}")
        print(f"  1) Start listening  (terminal only)")
        print(f"  2) Start listening  + web dashboard  http://localhost:{cfg.get('web_port',5001)}")
        print(f"  3) Settings")
        print(f"  4) Show current config")
        print(f"  5) Test notification")
        print(f"  q) Quit\n")

        choice = input(f"{BOLD}Select option: {RESET}").strip().lower()

        if choice == "1":
            listen(cfg)
            cfg = load_config()

        elif choice == "2":
            if not FLASK_AVAILABLE:
                print(c("Flask not installed. Run: pip install flask", YELLOW))
                continue
            # Start web server in background thread, listener in foreground
            port = cfg.get("web_port", 5001)
            web_thread = threading.Thread(target=start_web, args=(cfg, port), daemon=True)
            web_thread.start()
            time.sleep(0.5)   # give Flask a moment to boot
            listen(cfg)
            cfg = load_config()

        elif choice == "3":
            cfg = settings_menu(cfg)
        elif choice == "4":
            print(f"\n{CYAN}{json.dumps(cfg, indent=2)}{RESET}\n")
        elif choice == "5":
            terminal_popup("Test Notification", "clap-AGI is working! 🎉", GREEN)
            notify("clap-AGI", "Notification test successful!")
        elif choice == "q":
            print(c("Bye! 👋", CYAN)); break
        else:
            print(c("Unknown option.", YELLOW))

if __name__ == "__main__":
    main()
