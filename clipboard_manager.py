import pyperclip
import time
import threading
import keyboard
import tkinter as tk
from tkinter import ttk

clipboard_history = []
last_clipboard = ""

root = None
popup = None
text_widget = None
last_rendered_hash = None


# -----------------------------
# Load Hotkey from Config
# -----------------------------
def load_hotkey():
    try:
        with open("config.txt", "r") as f:
            for line in f:
                if line.startswith("HOTKEY="):
                    return line.replace("HOTKEY=", "").strip()
    except:
        pass

    return "ctrl+shift+0"


# -----------------------------
# Clipboard Monitoring Thread
# -----------------------------
def monitor_clipboard():
    global last_clipboard

    while True:
        try:
            current = pyperclip.paste()

            if current:
                # Add only if not already in active history
                if current not in clipboard_history:
                    if current != last_clipboard:
                        clipboard_history.insert(0, current)
                        last_clipboard = current
                        print("Saved:", current[:100])
                else:
                    last_clipboard = current

            time.sleep(0.4)

        except Exception as e:
            print("Clipboard Error:", e)
            time.sleep(1)


# -----------------------------
# Render Clips (Smart Refresh)
# -----------------------------
def render_clips():
    global last_rendered_hash

    if not text_widget:
        return

    data_hash = hash(tuple(clipboard_history))
    if data_hash == last_rendered_hash:
        return  # Prevent re-render → no scroll jump

    last_rendered_hash = data_hash

    # Save scroll position
    yview = text_widget.yview()

    text_widget.delete("1.0", tk.END)

    for i, item in enumerate(clipboard_history, start=1):
        start_index = text_widget.index(tk.END)

        # Bold title
        title = f"Clip {i}\n"
        text_widget.insert(tk.END, title)
        text_widget.tag_add("title", start_index, f"{start_index} lineend")

        text_widget.insert(tk.END, "-" * 50 + "\n")
        text_widget.insert(tk.END, item)
        text_widget.insert(tk.END, "\n\n")

    text_widget.tag_configure("title", font=("Segoe UI", 11, "bold"))

    # Restore scroll
    text_widget.yview_moveto(yview[0])


# -----------------------------
# Periodic UI Update
# -----------------------------
def ui_update_loop():
    render_clips()
    root.after(1000, ui_update_loop)


# -----------------------------
# Robust Clip Index Detection (FIXED for Clip 1)
# -----------------------------
def get_clip_index_from_cursor():
    try:
        index = text_widget.index(tk.INSERT)
        line = int(index.split(".")[0])

        while line >= 1:
            text = text_widget.get(f"{line}.0", f"{line}.end").strip()

            if text.lower().startswith("clip"):
                parts = text.split()
                for p in parts:
                    if p.isdigit():
                        return int(p) - 1

            line -= 1
    except Exception as e:
        print("Clip detection error:", e)

    return None


# -----------------------------
# Copy Selected Clip
# -----------------------------
def copy_selected_clip():
    idx = get_clip_index_from_cursor()
    if idx is not None and 0 <= idx < len(clipboard_history):
        pyperclip.copy(clipboard_history[idx])
        print(f"Copied Clip {idx + 1}")


# -----------------------------
# Delete Selected Clip (NO CONFIRM)
# -----------------------------
def delete_selected_clip():
    global last_clipboard

    idx = get_clip_index_from_cursor()
    if idx is None or not (0 <= idx < len(clipboard_history)):
        return

    deleted = clipboard_history.pop(idx)
    print(f"Deleted Clip {idx + 1}")

    # Allow re-copy of same content
    if deleted == last_clipboard:
        last_clipboard = ""

    render_clips()


# -----------------------------
# Save Edited Clip Back
# -----------------------------
def save_edits_to_clip():
    idx = get_clip_index_from_cursor()
    if idx is None:
        return

    lines = text_widget.get("1.0", tk.END).splitlines()

    clips = []
    current = []

    for line in lines:
        if line.lower().startswith("clip"):
            if current:
                clips.append("\n".join(current).strip())
                current = []
        elif line.startswith("-" * 5):
            continue
        else:
            current.append(line)

    if current:
        clips.append("\n".join(current).strip())

    if idx < len(clips):
        clipboard_history[idx] = clips[idx]
        print(f"Saved edits to Clip {idx + 1}")
        render_clips()


# -----------------------------
# GUI Popup
# -----------------------------
def show_clipboard_popup_gui():
    global popup, text_widget

    if popup and popup.winfo_exists():
        popup.deiconify()
        popup.lift()
        popup.attributes("-topmost", True)
        popup.focus_force()
        return

    popup = tk.Toplevel(root)
    popup.title("Smart Clipboard Manager")
    popup.geometry("950x650")
    popup.configure(bg="#eef2f7")
    popup.attributes("-topmost", True)

    ttk.Label(
        popup,
        text="📋 Smart Clipboard Manager",
        font=("Segoe UI", 16, "bold")
    ).pack(pady=(15, 8))

    frame = ttk.Frame(popup, padding=10)
    frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=10)

    v_scroll = ttk.Scrollbar(frame, orient="vertical")
    v_scroll.pack(side=tk.RIGHT, fill=tk.Y)

    h_scroll = ttk.Scrollbar(frame, orient="horizontal")
    h_scroll.pack(side=tk.BOTTOM, fill=tk.X)

    text_widget = tk.Text(
        frame,
        wrap="none",
        font=("Consolas", 11),
        bg="white",
        fg="#1f2933",
        padx=12,
        pady=12,
        undo=True,
        xscrollcommand=h_scroll.set,
        yscrollcommand=v_scroll.set
    )
    text_widget.pack(fill=tk.BOTH, expand=True)

    v_scroll.config(command=text_widget.yview)
    h_scroll.config(command=text_widget.xview)

    # Double-click to copy clip
    text_widget.bind("<Double-Button-1>", lambda e: copy_selected_clip())

    # Footer Buttons
    footer = ttk.Frame(popup, padding=10)
    footer.pack(fill=tk.X)

    ttk.Button(footer, text="📋 Copy Clip", command=copy_selected_clip)\
        .pack(side=tk.LEFT, padx=5)

    ttk.Button(footer, text="💾 Save Edits", command=save_edits_to_clip)\
        .pack(side=tk.LEFT, padx=5)

    ttk.Button(footer, text="🗑 Delete Clip", command=delete_selected_clip)\
        .pack(side=tk.LEFT, padx=5)

    ttk.Label(
        footer,
        text="Tip: Edit text directly. Double-click to copy. Delete has no confirmation.",
        foreground="#555"
    ).pack(side=tk.RIGHT, padx=5)

    render_clips()
    ui_update_loop()

    def on_close():
        global popup, text_widget
        popup.destroy()
        popup = None
        text_widget = None

    popup.protocol("WM_DELETE_WINDOW", on_close)


# -----------------------------
# Hotkey Callback
# -----------------------------
def on_hotkey():
    root.after(0, show_clipboard_popup_gui)


# -----------------------------
# Register Shortcut
# -----------------------------
def register_shortcut():
    hotkey = load_hotkey()
    print(f"Using shortcut: {hotkey}")
    keyboard.add_hotkey(hotkey, on_hotkey)
    keyboard.wait()


# -----------------------------
# Main
# -----------------------------
if __name__ == "__main__":
    print("Smart Clipboard Manager Started")
    print("Copy anything. Press shortcut to view clipboard history.")

    root = tk.Tk()
    root.withdraw()

    t1 = threading.Thread(target=monitor_clipboard, daemon=True)
    t1.start()

    t2 = threading.Thread(target=register_shortcut, daemon=True)
    t2.start()

    root.mainloop()
