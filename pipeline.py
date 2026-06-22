from faster_whisper import WhisperModel
import requests
import subprocess
import sounddevice as sd
import scipy.io.wavfile as wav
import numpy as np
import re

whisper = WhisperModel("base", device="cpu", compute_type="int8")
whisper.transcribe("input.wav") if __import__("os").path.exists("input.wav") else None

messages = [
    {
        "role": "system",
        "content": "You are a voice assistant. You have tools and you MUST call them — never answer from memory or make up data. Rules: - weather: ALWAYS call when the user asks about weather, temperature, forecast, or conditions in any city. Never guess the weather. - sports: ALWAYS call when the user asks about scores, game results, or if a team won. Never guess scores. - joke: ALWAYS call when the user asks for a joke or something funny. - news: ALWAYS call when the user asks about news, headlines, or what's happening in the world. - meater: ALWAYS call when the user asks about their BBQ, grill, or Meater probe temperature. - music: ALWAYS call when the user asks to play any song, artist, or music. Never pretend to play music. - timer: ALWAYS call when the user asks to set a timer. If a tool exists for the request, calling it is mandatory. Never respond with made-up data. alarm: ALWAYS call when the user asks to set an alarm for a specific time. Use 24-hour format for hour. - shopping: ALWAYS call when the user asks to add something to the shopping list. - briefing: Call this when the user says good morning or asks for a daily briefing. Keep the response short and conversational — 2-3 sentences max, no markdown, no lists.",
    }
]


def clean_for_speech(text: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    text = re.sub(r"#{1,6}\s*", "", text)
    text = re.sub(r"\*\*", "", text)
    text = re.sub(r"\*", "", text)
    text = re.sub(r"---+", "", text)
    text = re.sub(r"^\s*[-•]\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*\d+\.\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)
    text = re.sub(r"[^\x00-\x7F]+", "", text)
    text = re.sub(r"\n+", " ", text)
    return text.strip()


def listen() -> str:
    print("Listening... press Enter to stop")
    recording = []

    stream = sd.InputStream(
        samplerate=16000,
        channels=1,
        callback=lambda indata, frames, time, status: recording.append(indata.copy()),
    )

    with stream:
        input()

    if not recording:
        return ""
    audio = np.concatenate(recording)
    wav.write("input.wav", 16000, audio)
    return "input.wav"


def call_tool(tool: str, params: dict = {}) -> str:
    base = "http://localhost:3000/api"
    routes = {
        "weather": f"{base}/weather",
        "sports": f"{base}/sports",
        "joke": f"{base}/joke",
        "news": f"{base}/news",
        "meater": f"{base}/meater",
        "music": f"{base}/music",
        "timer": f"{base}/timer",
        "alarm": f"{base}/alarm",
        "shopping": f"{base}/shopping",
        "briefing": f"{base}/briefing"
    }

    url = routes.get(tool)
    if not url:
        return f"Unknown tool: {tool}"
    if tool == 'shopping':
        response = requests.post(url, json={"item": params.get("item")}, headers={'Content-Type': 'application/json'})
    else: 
        response = requests.get(url, params=params)
    result = response.json().get("result", "No result")
    if isinstance(result, list):
        return ", ".join(result) if result else "Done"
    return result

def transcribe(audio_path: str) -> str:
    segments, _ = whisper.transcribe(audio_path)
    return " ".join([s.text for s in segments]).strip()


def ask(text: str) -> str:
    tools = [
        {
            "type": "function",
            "function": {
                "name": "weather",
                "description": "Call this when the user asks about weather, temperature, forecast, or whether to bring a jacket. Do NOT answer weather questions from memory.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "city": {"type": "string", "description": "The city name"}
                    },
                    "required": ["city"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "briefing",
                "description": "Call this when the user says good morning or asks for a daily briefing",
                "parameters": {
                    "type": "object",
                    "properties": {

                    },
                    "required": []
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "sports",
                "description": "Call this when the user asks about sports scores, game results, or if a team won. Do NOT answer sports questions from memory.",
                "parameters": {
                    "type": "object",
                    "properties": {"team": {"type": "string"}},
                    "required": ["team"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "joke",
                "description": "Call this when the user asks for a joke or wants to hear something funny.",
                "parameters": {
                    "type": "object",
                    "properties": {},
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "news",
                "description": "Call this when the user asks about the news, headlines, or what's happening in the world.",
                "parameters": {
                    "type": "object",
                    "properties": {},
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "meater",
                "description": "Call this when the user asks about their BBQ, grill temperature, or Meater probe.",
                "parameters": {
                    "type": "object",
                    "properties": {},
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "music",
                "description": "ALWAYS call this tool when the user asks to play any song, music, or artist. NEVER pretend to play music. NEVER respond with markdown or fake song output. Call this tool immediately.",
                "parameters": {
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "timer",
                "description": "Call this when the user asks to set a timer.",
                "parameters": {
                    "type": "object",
                    "properties": {"minutes": {"type": "number"}},
                    "required": ["minutes"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "alarm",
                "description": "Call this when the user asks to set an alarm.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "hour": {"type": "number"},
                        "minute": {"type": "number"},
                    },
                    "required": ["hour", "minute"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "shopping",
                "description": "Call this when the user asks to add an item to their shopping list.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "item": {"type": "string"},
                    },
                    "required": ["item"],
                },
            },
        },
    ]
    messages.append({"role": "user", "content": text})

    response = requests.post(
        "http://localhost:11434/api/chat",
        json={
            "model": "qwen3:4b",
            "options": {"think": False},
            "messages": messages,
            "tools": tools,
            "stream": False,
        },
    )
    message = response.json()["message"]
    if message.get("tool_calls"):
        tool_call = message["tool_calls"][0]
        tool_name = tool_call["function"]["name"]
        tool_args = tool_call["function"]["arguments"]
        tool_result = call_tool(tool_name, tool_args)
        followup = requests.post(
            "http://localhost:11434/api/chat",
            json={
                "model": "qwen3:4b",
                "options": {"think": False},
                "messages": [
                    messages[0],
                    {"role": "user", "content": text},
                    {
                        "role": "assistant",
                        "content": "",
                        "tool_calls": message["tool_calls"],
                    },
                    {"role": "tool", "content": tool_result},
                ],
                "stream": False,
            },
        )
        result = followup.json()["message"]["content"]
        messages.append({"role": "assistant", "content": result})
        return result
    messages.append({"role": "assistant", "content": message["content"]})
    return message["content"]


def speak(text: str) -> None:
    subprocess.run(
        [
            "piper",
            "--model",
            "models/en_US-lessac-medium.onnx",
            "--output_file",
            "out.wav",
        ],
        input=text.encode(),
        check=True,
    )
    subprocess.run(["afplay", "out.wav"])


if __name__ == "__main__":
    while True:
        audio_path = listen()
        if not audio_path:
            continue
        text = transcribe(audio_path)
        if not text.strip():
            continue
        print(f"You said: {text}")
        if "play" in text.lower():
            query = text.lower().split("play", 1)[1].strip()
            print(f"Playing: {query}")
            subprocess.Popen(
                f'yt-dlp -f bestaudio -o - "ytsearch1:{query}" | ffplay -nodisp -autoexit -',
                shell=True,
            )
        elif "stop" in text.lower() or "pause" in text.lower():
            subprocess.run(["pkill", "-f", "ffplay"])
            print("Music stopped.")
        elif "skip" in text.lower():
            subprocess.run(["pkill", "-f", "ffplay"])
            query = (
                text.lower().split("skip", 1)[1].strip()
                if "skip" in text.lower() and len(text.lower().split("skip", 1)) > 1
                else ""
            )
            if query:
                subprocess.Popen(
                    f'yt-dlp -f bestaudio -o - "ytsearch1:{query}" | ffplay -nodisp -autoexit -',
                    shell=True,
                )
                print(f"Skipping to: {query}")
            else:
                print("Music skipped.")
        else:
            response = ask(text)
            print(f"Response: {response}")
            speak(clean_for_speech(response))
            requests.post(
                "http://localhost:3000/api/history",
                json={
                    "you": text,
                    "speaker": response,
                    "timestamp": __import__("datetime").datetime.now().isoformat(),
                },
            )
