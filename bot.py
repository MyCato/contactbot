import json
import logging
from telegram import Update, Message
from telegram.ext import (
    ApplicationBuilder,
    MessageHandler,
    CommandHandler,
    ContextTypes,
    filters,
)

# --- CONFIGURATION ---
BOT_TOKEN = "YOUR TOKEN"
ADMIN_GROUP_ID =  # Replace with your chat id
DB_FILE = "message_links.json"

# --- LOGGING ---
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# --- MESSAGE LINK MAPPING ---
message_link = {}  # forwarded_message_id -> user_chat_id

# --- DATABASE HELPERS ---
def load_db():
    global message_link
    try:
        with open(DB_FILE, "r") as f:
            message_link = json.load(f)
            message_link = {int(k): v for k, v in message_link.items()}
        logger.info(f"Loaded {len(message_link)} message links from database.")
    except FileNotFoundError:
        logger.info("No DB file found, starting fresh.")
        message_link = {}
    except Exception as e:
        logger.error(f"Error loading DB: {e}")
        message_link = {}

def save_db():
    try:
        with open(DB_FILE, "w") as f:
            json.dump(message_link, f)
    except Exception as e:
        logger.error(f"Error saving DB: {e}")

# --- HANDLERS ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text('''Hello''') #replace with your start messege

async def forward_to_admins(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Forward every user message to admin group."""
    user = update.effective_user
    msg = update.message

    # 1️⃣ Forward original message
    forwarded: Message = await msg.forward(chat_id=ADMIN_GROUP_ID)

    # 2️⃣ Send user info as a separate message (admins should reply to forwarded message)
    info = f"📩 Message from {user.full_name}"
    if user.username:
        info += f" (@{user.username})"
    info += f"\n🆔 ID: {user.id}"

    await context.bot.send_message(
        chat_id=ADMIN_GROUP_ID,
        text=info,
        reply_to_message_id=forwarded.message_id
    )

    # 3️⃣ Save mapping
    message_link[forwarded.message_id] = user.id
    save_db()
    logger.info(f"Forwarded message from {user.id} to admin group.")

async def handle_admin_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Forward admin reply to the correct user."""
    msg = update.message

    if not msg.reply_to_message:
        return  # Not a reply

    replied_msg_id = msg.reply_to_message.message_id

    if replied_msg_id not in message_link:
        logger.warning(f"No user mapping found for message_id {replied_msg_id}")
        return  # Admin replied to an unlinked message

    user_id = message_link[replied_msg_id]

    try:
        # Handle all types of messages
        if msg.text:
            await context.bot.send_message(chat_id=user_id, text=msg.text)
        elif msg.photo:
            await context.bot.send_photo(chat_id=user_id, photo=msg.photo[-1].file_id, caption=msg.caption or "")
        elif msg.video:
            await context.bot.send_video(chat_id=user_id, video=msg.video.file_id, caption=msg.caption or "")
        elif msg.document:
            await context.bot.send_document(chat_id=user_id, document=msg.document.file_id, caption=msg.caption or "")
        elif msg.voice:
            await context.bot.send_voice(chat_id=user_id, voice=msg.voice.file_id)
        elif msg.audio:
            await context.bot.send_audio(chat_id=user_id, audio=msg.audio.file_id, caption=msg.caption or "")
        elif msg.sticker:
            await context.bot.send_sticker(chat_id=user_id, sticker=msg.sticker.file_id)
        elif msg.animation:
            await context.bot.send_animation(chat_id=user_id, animation=msg.animation.file_id, caption=msg.caption or "")
        elif msg.video_note:
            await context.bot.send_video_note(chat_id=user_id, video_note=msg.video_note.file_id)
        else:
            await context.bot.send_message(chat_id=user_id, text="(Unsupported message type)")
        logger.info(f"Sent admin reply to user {user_id}")
    except Exception as e:
        logger.error(f"Failed to send message to {user_id}: {e}")

# --- MAIN ---
def main():
    load_db()
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))

    # Private user messages
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & ~filters.COMMAND, forward_to_admins))

    # Admin replies in group
    app.add_handler(MessageHandler(filters.ChatType.GROUPS | filters.ChatType.SUPERGROUP, handle_admin_reply))

    logger.info("🤖 Bot is running...")
    app.run_polling()

if __name__ == "__main__":
    main()
