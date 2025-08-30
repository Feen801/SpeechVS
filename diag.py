import sounddevice as sd

for i, dev in enumerate(sd.query_devices()):
    try:
        if dev['max_input_channels'] > 0:
            # Try opening the stream in mono or stereo
            sd.check_input_settings(device=i, samplerate=44100, channels=1)
            print(f"{i}: {dev['name']} ✅")
    except Exception as e:
        print(f"{i}: {dev['name']} ❌ {e}")