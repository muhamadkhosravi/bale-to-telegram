import os
import requests

BALE_TOKEN = os.environ["BALE_TOKEN"]
TG_TOKEN = os.environ["TELEGRAM_TOKEN"]

# هر خط: شناسه کانال بله : مقصد در تلگرام
ROUTES = {
    "5283876631": "@sarmayehfa",
    "6257372393": "@pilyadedu",
}

BALE_API = f"https://tapi.bale.ai/bot{BALE_TOKEN}"
BALE_FILES = f"https://tapi.bale.ai/file/bot{BALE_TOKEN}"
TG_API = f"https://api.telegram.org/bot{TG_TOKEN}"

MEDIA = {
    "photo": ("sendPhoto", "photo"),
    "video": ("sendVideo", "video"),
    "animation": ("sendAnimation", "animation"),
    "document": ("sendDocument", "document"),
    "audio": ("sendAudio", "audio"),
    "voice": ("sendVoice", "voice"),
}


def bale_updates(offset=None):
    params = {"timeout": 0}
    if offset is not None:
        params["offset"] = offset
    r = requests.get(f"{BALE_API}/getUpdates", params=params, timeout=30)
    r.raise_for_status()
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError(f"Bale error: {data}")
    return data["result"]


def tg_call(method, data=None, files=None):
    r = requests.post(f"{TG_API}/{method}", data=data, files=files, timeout=120)
    if not r.ok:
        raise RuntimeError(f"Telegram error: {r.text}")


def download(file_id):
    r = requests.get(f"{BALE_API}/getFile", params={"file_id": file_id}, timeout=30)
    r.raise_for_status()
    path = r.json()["result"]["file_path"]
    f = requests.get(f"{BALE_FILES}/{path}", timeout=120)
    f.raise_for_status()
    return f.content, os.path.basename(path)


def forward(post, dest):
    text = post.get("text")
    caption = post.get("caption") or ""
    if text:
        tg_call("sendMessage", data={"chat_id": dest, "text": text})
        return True
    for kind, (method, field) in MEDIA.items():
        if kind in post:
            item = post[kind]
            if kind == "photo":
                item = item[-1]
            content, name = download(item["file_id"])
            data = {"chat_id": dest}
            extra = ""
            if len(caption) <= 1024:
                data["caption"] = caption
            else:
                extra = caption
            tg_call(method, data=data, files={field: (name, content)})
            if extra:
                tg_call("sendMessage", data={"chat_id": dest, "text": extra})
            return True
    print("UNSUPPORTED message type. Fields:", list(post.keys()))
    return False


def main():
    updates = bale_updates()
    print(f"{len(updates)} new updates")
    if not updates:
        return
    last_id = max(u["update_id"] for u in updates)
    for u in updates:
        post = u.get("channel_post") or u.get("message")
        if not post:
            print("SKIPPED (no message)")
            continue
        chat = post.get("chat", {})
        chat_id = str(chat.get("id"))
        print("CHAT:", chat.get("type"), chat_id, chat.get("title"))
        dest = ROUTES.get(chat_id)
        if not dest:
            print("SKIPPED (chat not in ROUTES)")
            continue
        try:
            if forward(post, dest):
                print(f"Forwarded {u['update_id']} -> {dest}")
            else:
                print(f"NOT forwarded {u['update_id']}")
        except Exception as e:
            print(f"FAILED {u['update_id']}: {e}")
    bale_updates(offset=last_id + 1)


main()
