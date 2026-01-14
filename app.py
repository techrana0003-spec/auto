import os
import random
import asyncio
import aiohttp
import logging
import signal
import time
import hashlib
from urllib.parse import quote_plus
from colorama import Fore, init
from telethon import TelegramClient, events

# =========================
# UI / Logging
# =========================
init(autoreset=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

# =========================
# HTTP CONFIG
# =========================
AUTO_URL = "https://mastertopupbazar.shop/smtp/mail.php"
MSG_URL = "https://mastertopupbazar.top/smtp/call.php?msg="
MIN_INTERVAL = 10
MAX_INTERVAL = 20
HTTP_RETRY = 3
TIMEOUT = aiohttp.ClientTimeout(total=30)

USER_AGENTS = [
    "Mozilla/5.0 Chrome/120.0",
    "Mozilla/5.0 Android Mobile Safari/537.36",
    "Mozilla/5.0 Mac OS Safari/537.36"
]

PROXY = os.getenv("HTTP_PROXY")

# =========================
# TELEGRAM CONFIG (NEW)
# =========================
api_id = 22903531
api_hash = "55a2625b84d86f20b7472d1c8c1cb0a7"

session_file = "psycho_demon_account"
client = TelegramClient(session_file, api_id, api_hash)

ADMIN_USER_ID = 8072333394
FORWARD_USER_ID = 5998427438

# 🔥 SOURCE BOT UPDATED
SOURCE_BOT_USERNAME = "Master_topup_bazer_Bot"

# =========================
# RUNTIME STATS
# =========================
stats = {
    "auto_success": 0,
    "auto_fail": 0,
    "messages_forwarded": 0,
    "duplicates_blocked": 0
}

# =========================
# ADVANCED MEMORY LOGIC
# =========================
RECENT_MESSAGES = {}
DUPLICATE_TTL = 30          # seconds
RATE_LIMIT_WINDOW = 3       # seconds

# =========================
# SHARED HTTP SESSION
# =========================
http_session: aiohttp.ClientSession | None = None
shutdown_event = asyncio.Event()

# =========================
# UTILS
# =========================
def message_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()

def is_duplicate(text: str) -> bool:
    h = message_hash(text)
    now = time.time()
    if h in RECENT_MESSAGES and now - RECENT_MESSAGES[h] < DUPLICATE_TTL:
        stats["duplicates_blocked"] += 1
        return True
    RECENT_MESSAGES[h] = now
    return False

# =========================
# AUTO HTTP WORKER
# =========================
async def auto_request_worker():
    while not shutdown_event.is_set():
        headers = {"User-Agent": random.choice(USER_AGENTS)}
        for attempt in range(HTTP_RETRY):
            try:
                async with http_session.get(
                    AUTO_URL,
                    headers=headers,
                    proxy=PROXY,
                    timeout=TIMEOUT
                ) as r:
                    if r.status == 200:
                        stats["auto_success"] += 1
                        logging.info("✅ Auto request success")
                        break
                    else:
                        raise Exception(f"HTTP {r.status}")
            except Exception as e:
                if attempt == HTTP_RETRY - 1:
                    stats["auto_fail"] += 1
                    logging.error(f"❌ Auto request failed: {e}")
                await asyncio.sleep(2)

        await asyncio.sleep(random.uniform(MIN_INTERVAL, MAX_INTERVAL))

# =========================
# SEND MESSAGE TO API
# =========================
async def send_message_to_url(text: str):
    encoded = quote_plus(text)
    url = MSG_URL + encoded
    try:
        async with http_session.get(url, timeout=TIMEOUT):
            logging.info("🌐 Message forwarded to API")
    except Exception as e:
        logging.error(f"❌ API error: {e}")

# =========================
# TELEGRAM HANDLER
# =========================
@client.on(events.NewMessage(incoming=True))
async def handler(event):
    try:
        sender = await event.get_sender()
        text = (event.raw_text or "").strip()
        lower = text.lower()

        # 🤖 Smart greeting reply
        if lower in {"hi", "hello", "hey", "hii", "hlw"}:
            await event.reply("Hello! 👋 How can I help you?")
            return

        if not sender or not sender.username:
            return

        if sender.username != SOURCE_BOT_USERNAME:
            return

        if event.sender_id in (ADMIN_USER_ID, FORWARD_USER_ID):
            return

        if not text or is_duplicate(text):
            return

        await client.send_message(FORWARD_USER_ID, text)
        await send_message_to_url(text)

        stats["messages_forwarded"] += 1
        logging.info(f"📩 Copied from @{SOURCE_BOT_USERNAME}")

    except Exception as e:
        logging.error(f"Handler error: {e}")

# =========================
# SHUTDOWN HANDLER
# =========================
async def shutdown():
    logging.warning("🛑 Shutting down safely...")
    shutdown_event.set()
    if http_session:
        await http_session.close()
    await client.disconnect()

# =========================
# MAIN
# =========================
async def main():
    global http_session
    http_session = aiohttp.ClientSession()

    logging.info("🚀 Advanced Bot Started")
    logging.info(f"📡 Source Bot: @{SOURCE_BOT_USERNAME}")

    await client.start()
    asyncio.create_task(auto_request_worker())

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, lambda: asyncio.create_task(shutdown()))

    await client.run_until_disconnected()

if __name__ == "__main__":
    asyncio.run(main())
