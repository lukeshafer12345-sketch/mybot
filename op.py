import logging
import os
import json
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, CallbackQueryHandler,
    ContextTypes, MessageHandler, filters
)

# ============================================================
#               APNI SETTINGS YAHAN DAALO
# ============================================================

BOT_TOKEN = "8802849387:AAEqsuXMXhcwKsCJ3KNOBpw6eV8509PVX6g"
ADMIN_IDS = [8586345806]  # Apna Telegram User ID daalo

DATA_FILE = "bot_data.json"

# ============================================================

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

# ============================================================
#                    DATA MANAGEMENT
# ============================================================

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    return {
        "channels": [],
        "rewards": {
            "text": "🎁 Yeh hai tera reward!\n\n✨ Channel join karne ka shukriya!\n\nNeeche se apni file choose karo 👇",
            "files": [],
            # files format: [{"name": "File Name", "file_id": "xxx", "file_type": "document", "thumb_id": null}, ...]
            "thumb_id": None  # global thumb (agar file ka thumb na ho)
        },
        "users": []
    }

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def is_admin(user_id):
    return user_id in ADMIN_IDS

# ============================================================
#                    MEMBERSHIP CHECK
# ============================================================

async def check_all_channels(bot, user_id, channels):
    if not channels:
        return True
    for channel in channels:
        try:
            member = await bot.get_chat_member(channel, user_id)
            if member.status not in ["member", "administrator", "creator"]:
                return False
        except:
            return False
    return True

# ============================================================
#                    USER: /start
# ============================================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    data = load_data()

    if user.id not in data["users"]:
        data["users"].append(user.id)
        save_data(data)

    joined = await check_all_channels(context.bot, user.id, data["channels"])

    if joined or not data["channels"]:
        await send_reward(update, context, data)
    else:
        buttons = []
        for ch in data["channels"]:
            try:
                chat = await context.bot.get_chat(ch)
                invite = await context.bot.export_chat_invite_link(ch)
                buttons.append([InlineKeyboardButton(f"📢 {chat.title}", url=invite)])
            except:
                buttons.append([InlineKeyboardButton(f"📢 {ch}", url=f"https://t.me/{ch.replace('@','')}")])

        buttons.append([InlineKeyboardButton("✅ Maine Join Kar Liya!", callback_data="verify")])
        await update.message.reply_text(
            f"👋 Hello {user.first_name}!\n\n"
            f"🔒 Reward pane ke liye pehle saare channels join karo!\n\n"
            f"Join karne ke baad ✅ button dabaao.",
            reply_markup=InlineKeyboardMarkup(buttons)
        )

# ============================================================
#                    SEND REWARD (file buttons)
# ============================================================

async def send_reward(update, context, data=None):
    if data is None:
        data = load_data()

    chat_id = update.effective_chat.id
    rewards = data["rewards"]
    files = rewards.get("files", [])

    # Text reward bhejo
    if files:
        # File buttons banao — har file ka naam button pe
        buttons = []
        row = []
        for i, f in enumerate(files):
            row.append(InlineKeyboardButton(f"📁 {f['name']}", callback_data=f"getfile_{i}"))
            if len(row) == 2:  # 2 buttons per row
                buttons.append(row)
                row = []
        if row:
            buttons.append(row)

        await context.bot.send_message(
            chat_id=chat_id,
            text=rewards["text"],
            reply_markup=InlineKeyboardMarkup(buttons)
        )
    else:
        await context.bot.send_message(chat_id=chat_id, text=rewards["text"])

# ============================================================
#                    FILE BUTTON TAP
# ============================================================

async def getfile_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = load_data()

    try:
        index = int(query.data.replace("getfile_", ""))
        files = data["rewards"].get("files", [])
        if index >= len(files):
            await query.answer("❌ File nahi mili!", show_alert=True)
            return

        f = files[index]
        file_id = f["file_id"]
        file_type = f.get("file_type", "document")
        thumb_id = f.get("thumb_id") or data["rewards"].get("thumb_id")
        caption = f"📁 {f['name']}"

        await query.answer(f"📥 {f['name']} bhej raha hoon!")

        if file_type == "document":
            await context.bot.send_document(
                chat_id=query.message.chat_id,
                document=file_id,
                thumbnail=thumb_id if thumb_id else None,
                caption=caption
            )
        elif file_type == "video":
            await context.bot.send_video(
                chat_id=query.message.chat_id,
                video=file_id,
                thumbnail=thumb_id if thumb_id else None,
                caption=caption
            )
        elif file_type == "audio":
            await context.bot.send_audio(
                chat_id=query.message.chat_id,
                audio=file_id,
                thumbnail=thumb_id if thumb_id else None,
                caption=caption
            )
        elif file_type == "photo":
            await context.bot.send_photo(
                chat_id=query.message.chat_id,
                photo=file_id,
                caption=caption
            )

    except Exception as e:
        logging.error(f"getfile error: {e}")
        await query.answer("❌ Error aa gaya!", show_alert=True)

# ============================================================
#                    VERIFY CALLBACK
# ============================================================

async def verify_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user = query.from_user
    data = load_data()

    joined = await check_all_channels(context.bot, user.id, data["channels"])
    if joined:
        await query.answer("✅ Verified!")
        await query.message.delete()
        await send_reward(update, context, data)
    else:
        await query.answer("❌ Saare channels join nahi kiye!", show_alert=True)

# ============================================================
#                    ADMIN PANEL
# ============================================================

async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("❌ Tu admin nahi hai!")
        return
    await show_admin_menu(update.message, context)

async def show_admin_menu(message, context):
    data = load_data()
    channels_list = "\n".join(data["channels"]) if data["channels"] else "Koi channel nahi"
    files = data["rewards"].get("files", [])
    files_list = "\n".join([f"• {f['name']}" for f in files]) if files else "Koi file nahi"
    users_count = len(data["users"])

    keyboard = [
        [InlineKeyboardButton("📢 Channel Add", callback_data="adm_add_ch"),
         InlineKeyboardButton("🗑 Channel Delete", callback_data="adm_del_ch")],
        [InlineKeyboardButton("✏️ Text Reward", callback_data="adm_text_reward")],
        [InlineKeyboardButton("📁 File Add", callback_data="adm_add_file"),
         InlineKeyboardButton("🗑 File Delete", callback_data="adm_del_file")],
        [InlineKeyboardButton("🖼 Global Thumb Set", callback_data="adm_set_thumb"),
         InlineKeyboardButton("🗑 Thumb Hatao", callback_data="adm_del_thumb")],
        [InlineKeyboardButton("📢 Broadcast", callback_data="adm_broadcast")],
        [InlineKeyboardButton("📊 Stats", callback_data="adm_stats")],
    ]

    await message.reply_text(
        f"🔧 *Admin Panel*\n\n"
        f"📢 *Channels:*\n{channels_list}\n\n"
        f"📁 *Files ({len(files)}):*\n{files_list}\n\n"
        f"👥 *Total Users:* {users_count}",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )

async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user = query.from_user

    if not is_admin(user.id):
        await query.answer("❌ Tu admin nahi hai!", show_alert=True)
        return

    cb = query.data

    if cb == "adm_add_ch":
        await query.message.reply_text("📢 Channel username bhejo\nExample: @mychannel\n\n/cancel se cancel")
        context.user_data["waiting"] = "add_channel"
        await query.answer()

    elif cb == "adm_del_ch":
        bot_data = load_data()
        if not bot_data["channels"]:
            await query.answer("Koi channel nahi!", show_alert=True)
            return
        buttons = [[InlineKeyboardButton(f"🗑 {ch}", callback_data=f"delch_{ch}")] for ch in bot_data["channels"]]
        buttons.append([InlineKeyboardButton("❌ Cancel", callback_data="adm_cancel")])
        await query.message.reply_text("Konsa channel delete karna?", reply_markup=InlineKeyboardMarkup(buttons))
        await query.answer()

    elif cb.startswith("delch_"):
        channel = cb.replace("delch_", "")
        bot_data = load_data()
        if channel in bot_data["channels"]:
            bot_data["channels"].remove(channel)
            save_data(bot_data)
        await query.message.edit_text(f"✅ {channel} delete ho gaya!")
        await query.answer()

    elif cb == "adm_text_reward":
        await query.message.reply_text("✏️ Naya reward text bhejo:\n\n/cancel se cancel")
        context.user_data["waiting"] = "text_reward"
        await query.answer()

    elif cb == "adm_add_file":
        await query.message.reply_text(
            "📁 File bhejo (document/video/audio)\n\n"
            "⚠️ File ke *caption* mein file ka naam likho!\n"
            "Example caption: `My Movie 2024`\n\n"
            "Caption nahi likha toh file naam 'File X' hoga.\n\n"
            "/cancel se cancel",
            parse_mode="Markdown"
        )
        context.user_data["waiting"] = "add_file"
        await query.answer()

    elif cb == "adm_del_file":
        bot_data = load_data()
        files = bot_data["rewards"].get("files", [])
        if not files:
            await query.answer("Koi file nahi!", show_alert=True)
            return
        buttons = [[InlineKeyboardButton(f"🗑 {f['name']}", callback_data=f"delf_{i}")] for i, f in enumerate(files)]
        buttons.append([InlineKeyboardButton("❌ Cancel", callback_data="adm_cancel")])
        await query.message.reply_text("Konsi file delete karni?", reply_markup=InlineKeyboardMarkup(buttons))
        await query.answer()

    elif cb.startswith("delf_"):
        idx = int(cb.replace("delf_", ""))
        bot_data = load_data()
        files = bot_data["rewards"].get("files", [])
        if idx < len(files):
            removed = files.pop(idx)
            bot_data["rewards"]["files"] = files
            save_data(bot_data)
            await query.message.edit_text(f"✅ '{removed['name']}' delete ho gaya!")
        await query.answer()

    elif cb == "adm_set_thumb":
        await query.message.reply_text("🖼 Thumb image bhejo:\n\n/cancel se cancel")
        context.user_data["waiting"] = "set_thumb"
        await query.answer()

    elif cb == "adm_del_thumb":
        bot_data = load_data()
        bot_data["rewards"]["thumb_id"] = None
        save_data(bot_data)
        await query.message.edit_text("✅ Global thumb delete ho gaya!")
        await query.answer()

    elif cb == "adm_broadcast":
        await query.message.reply_text("📢 Broadcast message bhejo (text/photo/video/file):\n\n/cancel se cancel")
        context.user_data["waiting"] = "broadcast"
        await query.answer()

    elif cb == "adm_stats":
        bot_data = load_data()
        files = bot_data["rewards"].get("files", [])
        files_info = "\n".join([f"  • {f['name']}" for f in files]) if files else "  Koi file nahi"
        await query.message.reply_text(
            f"📊 *Bot Stats*\n\n"
            f"👥 Total Users: {len(bot_data['users'])}\n"
            f"📢 Channels: {len(bot_data['channels'])}\n"
            f"📁 Files ({len(files)}):\n{files_info}\n"
            f"🖼 Global Thumb: {'✅' if bot_data['rewards'].get('thumb_id') else '❌'}",
            parse_mode="Markdown"
        )
        await query.answer()

    elif cb == "adm_cancel":
        context.user_data["waiting"] = None
        await query.message.edit_text("❌ Cancel ho gaya.")
        await query.answer()

# ============================================================
#                    MESSAGE HANDLER
# ============================================================

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    waiting = context.user_data.get("waiting")

    if not is_admin(user.id) or not waiting:
        return

    bot_data = load_data()
    msg = update.message

    if waiting == "add_channel":
        text = msg.text.strip() if msg.text else ""
        if not text.startswith("@"):
            await msg.reply_text("❌ @ se shuru karo! Example: @mychannel")
            return
        if text not in bot_data["channels"]:
            bot_data["channels"].append(text)
            save_data(bot_data)
            await msg.reply_text(f"✅ {text} add ho gaya!")
        else:
            await msg.reply_text("⚠️ Yeh channel pehle se hai!")
        context.user_data["waiting"] = None

    elif waiting == "text_reward":
        if msg.text:
            bot_data["rewards"]["text"] = msg.text
            save_data(bot_data)
            await msg.reply_text("✅ Text reward update ho gaya!")
            context.user_data["waiting"] = None

    elif waiting == "add_file":
        file_entry = None
        files = bot_data["rewards"].get("files", [])
        file_num = len(files) + 1

        # Caption se naam lo, warna default
        name = msg.caption.strip() if msg.caption else f"File {file_num}"

        if msg.document:
            file_entry = {"name": name, "file_id": msg.document.file_id, "file_type": "document", "thumb_id": None}
        elif msg.video:
            file_entry = {"name": name, "file_id": msg.video.file_id, "file_type": "video", "thumb_id": None}
        elif msg.audio:
            file_entry = {"name": name, "file_id": msg.audio.file_id, "file_type": "audio", "thumb_id": None}
        elif msg.photo:
            file_entry = {"name": name, "file_id": msg.photo[-1].file_id, "file_type": "photo", "thumb_id": None}

        if file_entry:
            files.append(file_entry)
            bot_data["rewards"]["files"] = files
            save_data(bot_data)
            await msg.reply_text(
                f"✅ File add ho gayi!\n\n"
                f"📁 Naam: {name}\n"
                f"📊 Total files: {len(files)}\n\n"
                f"Aur file add karni? Bhejo! Ya /cancel karo."
            )
            # waiting reset nahi — taaki multiple files add ho sakein
        else:
            await msg.reply_text("❌ Document, video, audio ya photo bhejo!")

    elif waiting == "set_thumb":
        if msg.photo:
            thumb_id = msg.photo[-1].file_id
            bot_data["rewards"]["thumb_id"] = thumb_id
            save_data(bot_data)
            await msg.reply_text("✅ Global thumb set ho gaya!")
            context.user_data["waiting"] = None
        else:
            await msg.reply_text("❌ Photo/image bhejo!")

    elif waiting == "broadcast":
        users = bot_data["users"]
        success = 0
        failed = 0

        await msg.reply_text(f"📢 Broadcast shuru... {len(users)} users ko bhej raha hoon!")

        for uid in users:
            try:
                if msg.text:
                    await context.bot.send_message(chat_id=uid, text=msg.text)
                elif msg.photo:
                    await context.bot.send_photo(chat_id=uid, photo=msg.photo[-1].file_id, caption=msg.caption or "")
                elif msg.video:
                    await context.bot.send_video(chat_id=uid, video=msg.video.file_id, caption=msg.caption or "")
                elif msg.document:
                    await context.bot.send_document(chat_id=uid, document=msg.document.file_id, caption=msg.caption or "")
                success += 1
                await asyncio.sleep(0.05)
            except Exception as e:
                failed += 1

        await msg.reply_text(f"✅ Broadcast complete!\n✅ Success: {success}\n❌ Failed: {failed}")
        context.user_data["waiting"] = None

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["waiting"] = None
    await update.message.reply_text("❌ Cancel ho gaya.")

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 *Commands:*\n\n"
        "/start - Reward lo\n"
        "/admin - Admin panel\n"
        "/cancel - Cancel karo\n"
        "/help - Help",
        parse_mode="Markdown"
    )

# ============================================================
#                         MAIN
# ============================================================

def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_panel))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CallbackQueryHandler(verify_callback, pattern="^verify$"))
    app.add_handler(CallbackQueryHandler(getfile_callback, pattern="^getfile_"))
    app.add_handler(CallbackQueryHandler(admin_callback, pattern="^adm_"))
    app.add_handler(CallbackQueryHandler(admin_callback, pattern="^delch_"))
    app.add_handler(CallbackQueryHandler(admin_callback, pattern="^delf_"))
    app.add_handler(MessageHandler(filters.ALL & ~filters.COMMAND, handle_message))

    print("🤖 Bot chal raha hai!")
    app.run_polling()

if __name__ == "__main__":
    main()
