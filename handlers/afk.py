#!/usr/bin/env python3
# afk.py
# Requires: pip install python-telegram-bot==20.3

import json
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any

from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes

# ----------------- CONFIG -----------------
BOT_TOKEN = "8402713540:AAGtgGXewgtUZYFdW41CY2uRCsqnuiYTvqs"  # your token
AFK_DB_FILE = Path("afk.json")
DEFAULT_REASON = "Kaha jaa rhe ho , meri bowling se bhi fast 😭"
# ------------------------------------------

def load_afk() -> Dict[str, Any]:
    if AFK_DB_FILE.exists():
        try:
            return json.loads(AFK_DB_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}

def save_afk(data: Dict[str, Any]) -> None:
    AFK_DB_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

def format_duration(seconds: int) -> str:
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    parts = []
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    parts.append(f"{secs}s")
    return " ".join(parts)

async def afk_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user or not update.effective_message:
        return

    reason = " ".join(context.args).strip() if context.args else ""
    if not reason:
        reason = DEFAULT_REASON

    afk = load_afk()
    uid = str(user.id)
    afk[uid] = {
        "user_id": user.id,
        "first_name": user.first_name or "",
        "username": user.username or None,
        "reason": reason,
        "start": datetime.now(timezone.utc).isoformat(),
        "mentions": 0,
    }
    save_afk(afk)

    # Use reply_html to format mention properly
    await update.effective_message.reply_html(
        f"{user.mention_html()} ab AFK hai.\nReason: {reason}"
    )

async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not message or not message.from_user:
        return

    afk = load_afk()
    sender_id_str = str(message.from_user.id)

    # If sender was AFK and now sends any non-/afk message -> treat as returned
    if sender_id_str in afk:
        text = message.text or ""
        if text.strip().startswith("/afk"):
            # user re-set AFK; let the command handler handle it
            return

        entry = afk.pop(sender_id_str)
        save_afk(afk)

        start = datetime.fromisoformat(entry["start"]) if isinstance(entry["start"], str) else datetime.now(timezone.utc)
        now = datetime.now(timezone.utc)
        delta = int((now - start).total_seconds())
        duration = format_duration(delta)
        mentions = entry.get("mentions", 0)

        # Return message as requested
        await message.reply_html(
            f"{message.from_user.mention_html()} , aa gye firse 😍\nTotal AFK: {duration}\nYou were mentioned {mentions} time{'s' if mentions != 1 else ''} while AFK."
        )
        return

    # Otherwise: check if message mentions or replies to any AFK user
    to_notify = []

    # 1) reply-to
    if message.reply_to_message and message.reply_to_message.from_user:
        rid = str(message.reply_to_message.from_user.id)
        if rid in afk:
            to_notify.append(rid)

    # 2) entity mentions (text_mention or @username)
    text = message.text or ""
    if message.entities:
        for ent in message.entities:
            if ent.type == "text_mention" and ent.user:
                ment_id = str(ent.user.id)
                if ment_id in afk and ment_id not in to_notify:
                    to_notify.append(ment_id)
            elif ent.type == "mention":
                start, end = ent.offset, ent.offset + ent.length
                mention_text = text[start:end] if text else ""
                # compare with stored usernames
                for rid, entry in afk.items():
                    uname = entry.get("username")
                    if uname and mention_text.lower() == ("@" + uname.lower()) and rid not in to_notify:
                        to_notify.append(rid)

    if to_notify:
        for rid in to_notify:
            entry = afk.get(rid)
            if not entry:
                continue
            # increment mentions
            entry["mentions"] = entry.get("mentions", 0) + 1
            save_afk(afk)

            name = entry.get("first_name") or (entry.get("username") or "User")
            reason = entry.get("reason", DEFAULT_REASON)
            start = datetime.fromisoformat(entry["start"]) if isinstance(entry["start"], str) else datetime.now(timezone.utc)
            delta = int((datetime.now(timezone.utc) - start).total_seconds())
            since = format_duration(delta)

            # mention link to user id
            mention_link = f'<a href="tg://user?id={entry["user_id"]}">{name}</a>'
            notify_text = f"{mention_link} AFK hai.\nReason: {reason}\nSince: {since}"

            try:
                await message.reply_html(notify_text, quote=True)
            except Exception:
                await message.reply_text(f"{name} is AFK. Reason: {reason}. Since: {since}")

def main() -> None:
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("afk", afk_command))
    # handle all non-command messages (to detect return and mentions)
    app.add_handler(MessageHandler(filters.ALL & ~filters.COMMAND, message_handler))

    print("AFK bot started...")
    app.run_polling()

if __name__ == "__main__":
    main()
