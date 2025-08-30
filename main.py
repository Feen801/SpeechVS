import asyncio
import websockets
import sounddevice as sd
import vosk
import queue
import json
import threading
import tkinter as tk
from tkinter import ttk, messagebox

# ----------- Globals -----------
model_path = "_internal/vosk-model-small-en-us-0.15"  # replace with your actual model folder path
q = queue.Queue()
selected_device_index = None
ws_clients = set()
recognizer_thread = None
recognizer_running = False
ws_loop = None

# ----------- Audio Callback -----------
def audio_callback(indata, frames, time, status):
    if status:
        print("Audio Status:", status)
    q.put(bytes(indata))

# ----------- Recognizer Loop -----------
def start_recognizer():
    global recognizer_running
    recognizer_running = True

    try:
        device_info = sd.query_devices(selected_device_index, 'input')
        samplerate = int(device_info['default_samplerate'])  # should be 44100
        channels = 1  # safe choice

        # Double-check
        try:
            sd.check_input_settings(device=selected_device_index, samplerate=samplerate, channels=channels)
        except Exception as e:
            print(f"Device config error: {e}")
            return

        model = vosk.Model(model_path)
        rec = vosk.KaldiRecognizer(model, samplerate, '["thank you", "accept", "obey", "ready", "ok", "continue", "done", "yes", "confirm", "sorry", "pay", "goodbye", "spin", "good", "uh oh", "im ready", "cumming", "close", "edged", "mercy", "faster", "disobey", "i disobeyed", "decline", "bad", "no", "i failed", "i refuse", "beg", "[unk]"]')

        with sd.RawInputStream(
            samplerate=samplerate,
            blocksize=8000,
            dtype='int16',
            channels=channels,
            callback=audio_callback,
            device=selected_device_index
        ):
            print("Listening...")
            while recognizer_running:
                data = q.get()
                if rec.AcceptWaveform(data):
                    result = json.loads(rec.Result())
                    if result.get("text"):
                        print("Recognized:", result["text"])
                        asyncio.run(send_to_all_clients(result["text"]))

    except Exception as e:
        print(f"Recognizer Error: {e}")

def stop_recognizer():
    global recognizer_running
    recognizer_running = False

# ----------- WebSocket Server -----------
async def handle_ws(websocket):
    ws_clients.add(websocket)
    try:
        await websocket.wait_closed()
    finally:
        ws_clients.remove(websocket)

async def send_to_all_clients(text):
    if ws_clients:
        message = json.dumps({"text": text})
        await asyncio.gather(*[ws.send(message) for ws in ws_clients])

def start_ws_server():
    global ws_loop
    async def run_server():
        async with websockets.serve(handle_ws, "localhost", 8765):
            print("WebSocket server started on ws://localhost:8765")
            await asyncio.Future()  # Run forever

    ws_loop = asyncio.new_event_loop()
    asyncio.set_event_loop(ws_loop)
    ws_loop.run_until_complete(run_server())
    ws_loop.run_forever()

# ----------- GUI -----------
def list_input_devices():
    devices = sd.query_devices()
    return [f"{i}: {d['name']}" for i, d in enumerate(devices) if d['max_input_channels'] > 0]

def on_start():
    global selected_device_index, recognizer_thread
    selection = device_combo.get()
    if not selection:
        messagebox.showwarning("Warning", "Please select a microphone")
        return
    selected_device_index = int(selection.split(":")[0])
    recognizer_thread = threading.Thread(target=start_recognizer, daemon=True)
    recognizer_thread.start()
    start_btn.config(state=tk.DISABLED)
    stop_btn.config(state=tk.NORMAL)

def on_stop():
    stop_recognizer()
    start_btn.config(state=tk.NORMAL)
    stop_btn.config(state=tk.DISABLED)

def run_gui():
    global device_combo, start_btn, stop_btn

    root = tk.Tk()
    root.title("Offline Speech Recognition (Vosk)")

    tk.Label(root, text="Select Microphone:").pack(pady=5)
    device_combo = ttk.Combobox(root, values=list_input_devices(), width=50)
    device_combo.pack(pady=5)

    start_btn = ttk.Button(root, text="Start Recognition", command=on_start)
    start_btn.pack(pady=10)

    stop_btn = ttk.Button(root, text="Stop Recognition", command=on_stop, state=tk.DISABLED)
    stop_btn.pack(pady=5)

    root.protocol("WM_DELETE_WINDOW", lambda: (on_stop(), root.destroy()))
    root.mainloop()

# ----------- Main Entrypoint -----------
if __name__ == "__main__":
    # Start WebSocket server in background
    threading.Thread(target=start_ws_server, daemon=True).start()

    # Start the GUI
    run_gui()
