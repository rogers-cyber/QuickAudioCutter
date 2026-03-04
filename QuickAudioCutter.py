import os
import sys
import threading
import time
import traceback
from queue import Queue, Empty
from tkinter import filedialog, messagebox
import ttkbootstrap as tb
import tkinter as tk
from tkinterdnd2 import DND_FILES, TkinterDnD
import subprocess
import threading

# Windows-only flag
CREATE_NO_WINDOW = 0x08000000

# =================== CONFIG ===================
APP_NAME = "QuickAudioCutter – Audio Cutter"
APP_VERSION = "1.0.0"

FFMPEG_PATH = r"C:\ffmpeg\bin\ffmpeg.exe"
FFPLAY_PATH = r"C:\ffmpeg\bin\ffplay.exe"
SUPPORTED_FORMATS = ["mp3", "wav", "ogg", "m4a", "flac"]

# =================== APP ===================
app = TkinterDnD.Tk()
app.title(f"{APP_NAME} v{APP_VERSION}")
app.geometry("1150x740")
tb.Style("darkly")

# =================== STATE ===================
audio_list = []
ui_queue = Queue()
stop_flag = False
pause_flag = False
preview_process = None
audio_duration = tb.IntVar(value=0)
start_sec = tb.DoubleVar(value=0)
end_sec = tb.DoubleVar(value=0)

# =================== UTIL ===================
def log_error():
    with open("error.log", "a", encoding="utf-8") as f:
        f.write(traceback.format_exc() + "\n")

def ffmpeg_exists():
    return os.path.isfile(FFMPEG_PATH)

def resource_path(file_name):
    base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, file_name)

def hhmmss_to_seconds(value: str) -> float:
    try:
        parts = value.split(":")
        parts = [float(p) for p in parts]
        if len(parts) == 3:
            h, m, s = parts
            return h * 3600 + m * 60 + s
        elif len(parts) == 2:
            m, s = parts
            return m * 60 + s
        return parts[0]
    except Exception:
        return 0.0


def seconds_to_hhmmss(seconds: float) -> str:
    seconds = max(0, int(seconds))
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02}:{m:02}:{s:02}"


def get_audio_duration(file_path):
    try:
        cmd = [
            FFMPEG_PATH,
            "-i", file_path,
            "-hide_banner"
        ]
        proc = subprocess.Popen(
            cmd,
            stderr=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            text=True,
            creationflags=CREATE_NO_WINDOW
        )
        for line in proc.stderr:
            if "Duration:" in line:
                dur = line.split("Duration:")[1].split(",")[0].strip()
                h, m, s = dur.split(":")
                return int(float(h) * 3600 + float(m) * 60 + float(s))
    except Exception:
        log_error()
    return 0

def load_duration_from_selection(event=None):
    if not listbox.curselection():
        return

    audio = listbox.get(listbox.curselection()[0])
    duration = get_audio_duration(audio)

    audio_duration.set(duration)
    start_sec.set(0)
    end_sec.set(duration)

    start_time_var.set(seconds_to_hhmmss(0))
    end_time_var.set(seconds_to_hhmmss(duration))

    start_scale.config(to=duration)
    end_scale.config(to=duration)

def show_about():
    messagebox.showinfo(
        f"About {APP_NAME} v{APP_VERSION}",
        f"{APP_NAME} v{APP_VERSION}\n"
        "Batch audio cutter / trimmer with live preview and FFmpeg processing.\n\n"
        "Features:\n"
        "• Drag & drop or browse audio files\n"
        "• Trim audio by start/end times\n"
        "• Batch processing\n"
        "• Live preview (Play / Stop)\n"
        "• Multiple export formats\n"
        "• Output folder selection\n"
        "• Pause / Stop processing\n"
        "• Real-time progress & log\n\n"
        "Powered by FFmpeg\n"
        "Built with Python, Tkinter & ttkbootstrap\n"
        "© 2026 Mate Technologies"
    )

try:
    app.iconbitmap(resource_path("logo.ico"))
except Exception:
    pass

# =================== MENU ===================
menubar = tb.Menu(app)
help_menu = tb.Menu(menubar, tearoff=0)
help_menu.add_command(label="About", command=show_about)
menubar.add_cascade(label="Help", menu=help_menu)
app.config(menu=menubar)

# =================== HEADER ===================
tb.Label(app, text=APP_NAME, font=("Segoe UI", 22, "bold")).pack(pady=(12, 2))
tb.Label(
    app,
    text="Trim or cut audio files • Batch processing",
    foreground="#9ca3af"
).pack(pady=(0, 10))

# =================== CARD: FILES ===================
files_card = tb.Labelframe(app, text="🎵 Audio Files", padding=12)
files_card.pack(fill="x", padx=12, pady=6)

list_frame = tb.Frame(files_card)
list_frame.pack(fill="x")

listbox = tk.Listbox(list_frame, height=4)
listbox.pack(side="left", fill="x", expand=True)

scroll = tk.Scrollbar(list_frame, command=listbox.yview)
scroll.pack(side="right", fill="y")
listbox.config(yscrollcommand=scroll.set)

listbox.bind("<<ListboxSelect>>", load_duration_from_selection)

def add_audio():
    files = filedialog.askopenfilenames(
        filetypes=[("Audio Files", "*.mp3 *.wav *.ogg *.m4a *.flac")]
    )

    for f in files:
        if f not in audio_list:
            audio_list.append(f)
            ui_queue.put(("add", f))

    # ✅ Auto-select first file
    if listbox.size() > 0:
        listbox.selection_clear(0, "end")
        listbox.selection_set(0)
        load_duration_from_selection()

def clear_audio():
    audio_list.clear()
    ui_queue.put(("clear", None))

tb.Button(files_card, text="➕ Add Files", command=add_audio, bootstyle="success").pack(side="left", pady=(12,0))
tb.Button(files_card, text="🧹 Clear", command=clear_audio, bootstyle="danger-outline").pack(side="left", padx=8, pady=(12,0))

# =================== CARD: SETTINGS ===================
settings = tb.Labelframe(
    app,
    text="✂ Trim & Output Settings",
    padding=16,
    bootstyle="primary"
)
settings.pack(fill="x", padx=14, pady=8)

start_time_var = tb.StringVar(value="00:00:00")
end_time_var   = tb.StringVar(value="00:00:00")
output_format  = tb.StringVar(value="mp3")
output_dir     = tb.StringVar()

# =================== TIME INPUT ROW ===================
time_row = tb.Frame(settings)
time_row.pack(fill="x", pady=(0, 6))

tb.Label(
    time_row,
    text="Start",
    font=("Segoe UI", 10, "bold")
).pack(side="left")

tb.Entry(
    time_row,
    textvariable=start_time_var,
    width=10,
    justify="center"
).pack(side="left", padx=(6, 16))

tb.Label(
    time_row,
    text="End",
    font=("Segoe UI", 10, "bold")
).pack(side="left")

tb.Entry(
    time_row,
    textvariable=end_time_var,
    width=10,
    justify="center"
).pack(side="left", padx=(6, 0))

# =================== RANGE SLIDERS ===================
slider_frame = tb.Frame(settings)
slider_frame.pack(fill="x", pady=(6, 12))

tb.Label(
    slider_frame,
    text="Start → End Selection",
    font=("Segoe UI", 9),
    foreground="#6c757d"
).pack(anchor="w", pady=(0, 4))

def update_from_slider(*_):
    start_sec.set(int(start_sec.get()))
    end_sec.set(int(end_sec.get()))

    if start_sec.get() > end_sec.get():
        end_sec.set(start_sec.get())

    start_time_var.set(seconds_to_hhmmss(start_sec.get()))
    end_time_var.set(seconds_to_hhmmss(end_sec.get()))

start_scale = tb.Scale(
    slider_frame,
    from_=0,
    to=0,
    variable=start_sec,
    orient="horizontal",
    command=lambda e: update_from_slider()
)
start_scale.pack(fill="x", expand=True)

end_scale = tb.Scale(
    slider_frame,
    from_=0,
    to=0,
    variable=end_sec,
    orient="horizontal",
    command=lambda e: update_from_slider()
)
end_scale.pack(fill="x", expand=True, pady=(4, 0))

# =================== FORMAT + OUTPUT ===================
bottom_row = tb.Frame(settings)
bottom_row.pack(fill="x", pady=(8, 4))

# Export format
tb.Label(
    bottom_row,
    text="Format",
    font=("Segoe UI", 10, "bold")
).pack(side="left")

tb.Combobox(
    bottom_row,
    values=SUPPORTED_FORMATS,
    textvariable=output_format,
    width=8,
    state="readonly"
).pack(side="left", padx=(6, 20))

# Output folder
tb.Label(
    bottom_row,
    text="Output Folder",
    font=("Segoe UI", 10, "bold")
).pack(side="left")

tb.Entry(
    bottom_row,
    textvariable=output_dir
).pack(side="left", fill="x", expand=True, padx=(6, 6))

tb.Button(
    bottom_row,
    text="Browse",
    bootstyle="secondary-outline",
    command=lambda: output_dir.set(filedialog.askdirectory())
).pack(side="left")

# =================== CARD: PROGRESS ===================
progress_card = tb.Labelframe(app, text="📊 Progress", padding=12)
progress_card.pack(fill="x", padx=12)

progress_var = tb.IntVar()
tb.Progressbar(progress_card, variable=progress_var,
               maximum=100, length=700).pack(side="left", padx=10)

status_lbl = tb.Label(progress_card, text="Ready")
status_lbl.pack(side="left")

# =================== CARD: LOG ===================
log_card = tb.Labelframe(app, text="📝 Log", padding=12)
log_card.pack(fill="both", expand=True, padx=12, pady=6)

log_text = tk.Text(log_card, height=4)
log_text.pack(fill="both", expand=True)
log_text.config(state="disabled")

# =================== CORE ===================
def process_audio():
    global stop_flag, pause_flag
    stop_flag = pause_flag = False

    if not ffmpeg_exists():
        messagebox.showerror("Error", "FFmpeg not found at configured path.")
        return

    if not audio_list:
        messagebox.showerror("Error", "No audio files selected.")
        return

    try:
        start_sec_val = hhmmss_to_seconds(start_time_var.get())
        end_sec_val = hhmmss_to_seconds(end_time_var.get())
    except Exception:
        messagebox.showerror("Error", "Invalid start/end time format.")
        return

    if start_sec_val >= end_sec_val:
        messagebox.showerror("Error", "Start time must be less than end time.")
        return

    out_dir = output_dir.get() or os.path.dirname(audio_list[0])
    total = len(audio_list)

    for idx, audio in enumerate(audio_list):
        if stop_flag:
            break
        while pause_flag:
            time.sleep(0.1)

        base = os.path.splitext(os.path.basename(audio))[0]
        out_file = os.path.join(
            out_dir, f"{base}_trim.{output_format.get()}"
        )

        cmd = [
            FFMPEG_PATH, "-y",
            "-ss", str(start_sec_val),
            "-to", str(end_sec_val),
            "-i", audio,
            out_file
        ]

        ui_queue.put(("log", f"▶ Processing: {audio}"))

        try:
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                creationflags=CREATE_NO_WINDOW
            )
            process.wait()

            ui_queue.put(("log", f"✅ Done: {out_file}"))
            percent = int((idx + 1) / total * 100)
            ui_queue.put(("progress", percent))
        except Exception:
            log_error()
            ui_queue.put(("log", f"❌ Failed: {audio}"))

    ui_queue.put(("complete", "All files processed"))

# =================== UI QUEUE ===================
def process_ui():
    try:
        while True:
            cmd, data = ui_queue.get_nowait()
            if cmd == "add":
                listbox.insert("end", data)
            elif cmd == "clear":
                listbox.delete(0, "end")
            elif cmd == "progress":
                progress_var.set(data)
            elif cmd == "log":
                log_text.config(state="normal")
                log_text.insert("end", data + "\n")
                log_text.see("end")
                log_text.config(state="disabled")
            elif cmd == "complete":
                status_lbl.config(text=data)
                progress_var.set(100)
    except Empty:
        pass
    app.after(100, process_ui)

# =================== PREVIEW ===================

def play_preview():
    global preview_process

    if not os.path.isfile(FFPLAY_PATH):
        messagebox.showerror("Error", "FFplay not found.")
        return

    selection = listbox.curselection()
    if not selection:
        if listbox.size() > 0:
            listbox.selection_set(0)
            selection = (0,)
        else:
            messagebox.showerror("Error", "No audio files available.")
            return

    audio = listbox.get(selection[0])

    stop_preview()

    start_sec_val = hhmmss_to_seconds(start_time_var.get())
    end_sec_val = hhmmss_to_seconds(end_time_var.get())

    cmd = [FFPLAY_PATH, "-nodisp", "-autoexit", "-loglevel", "quiet",
           "-ss", str(start_sec_val)]
    if end_sec_val > start_sec_val:
        cmd += ["-to", str(end_sec_val)]
    cmd.append(audio)

    def run_preview():
        global preview_process
        try:
            preview_process = subprocess.Popen(
                cmd,
                creationflags=CREATE_NO_WINDOW
            )
            preview_process.wait()
        except Exception:
            log_error()
        finally:
            preview_process = None
            status_lbl.config(text="⏹ Preview Stopped")

    threading.Thread(target=run_preview, daemon=True).start()
    status_lbl.config(text="▶ Preview Playing...")


def stop_preview():
    global preview_process
    if preview_process and preview_process.poll() is None:
        preview_process.terminate()
        preview_process = None
        status_lbl.config(text="⏹ Preview Stopped")

# =================== CONTROLS ===================
control_bar = tb.Frame(app)
control_bar.pack(pady=8)

def start():
    threading.Thread(target=process_audio, daemon=True).start()

tb.Button(control_bar, text="🚀 Start", bootstyle="success", command=start).pack(side="left", padx=6)
tb.Button(control_bar, text="⏸ Pause", bootstyle="warning-outline",
          command=lambda: setattr(sys.modules[__name__], "pause_flag", not pause_flag)).pack(side="left", padx=6)
tb.Button(control_bar, text="🛑 Stop", bootstyle="danger-outline",
          command=lambda: setattr(sys.modules[__name__], "stop_flag", True)).pack(side="left", padx=6)

tb.Button(control_bar, text="▶ Play Preview",
          bootstyle="info",
          command=play_preview).pack(side="left", padx=6)
tb.Button(control_bar, text="⏹ Stop Preview",
          bootstyle="secondary-outline",
          command=stop_preview).pack(side="left", padx=6)

# =================== DRAG & DROP ===================
def drop(event):
    files = app.tk.splitlist(event.data)
    for f in files:
        if os.path.isfile(f) and f not in audio_list:
            audio_list.append(f)
            ui_queue.put(("add", f))

app.drop_target_register(DND_FILES)
app.dnd_bind("<<Drop>>", drop)

# =================== START ===================
app.after(100, process_ui)
app.mainloop()