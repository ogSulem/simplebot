import asyncio
import os
import aiosqlite
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))
DB_NAME = "users.db"

bot = Bot(TOKEN)
dp = Dispatcher()

# ---------- DB ----------
async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                last_name TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS admin_state (
                id INTEGER PRIMARY KEY,
                message_id INTEGER
            )
        """)
        await db.commit()

async def save_user(user: types.User):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            INSERT OR IGNORE INTO users (user_id, username, first_name, last_name)
            VALUES (?, ?, ?, ?)
        """, (
            user.id,
            user.username,
            user.first_name,
            user.last_name
        ))
        await db.commit()

async def get_users():
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("SELECT user_id, username FROM users")
        return await cursor.fetchall()

async def get_admin_message_id():
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("SELECT message_id FROM admin_state WHERE id = 1")
        row = await cursor.fetchone()
        return row[0] if row else None

async def set_admin_message_id(message_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            INSERT OR REPLACE INTO admin_state (id, message_id)
            VALUES (1, ?)
        """, (message_id,))
        await db.commit()

# ---------- KEYBOARD ----------
admin_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Посмотреть / обновить", callback_data="refresh")]
    ]
)

# ---------- HANDLERS ----------
@dp.message(Command("start"))
async def start_handler(message: types.Message):
    if message.from_user.id == ADMIN_ID:
        await message.answer(
            "👑 Админ-панель",
            reply_markup=admin_kb
        )
    else:
        await save_user(message.from_user)
        await message.answer(
            "🔒 Доступ ограничен.\nОжидайте подтверждения администратора."
        )

@dp.callback_query(lambda c: c.data == "refresh")
async def refresh_handler(callback: types.CallbackQuery):
    users = await get_users()

    if not users:
        text = "Пользователей пока нет."
    else:
        lines = []
        for i, (user_id, username) in enumerate(users, start=1):
            tag = f"@{username}" if username else "без username"
            lines.append(f"{i}. {tag} | {user_id}")
        text = "👥 Пользователи:\n\n" + "\n".join(lines)

    msg_id = await get_admin_message_id()

    if msg_id:
        try:
            await bot.edit_message_text(
                chat_id=ADMIN_ID,
                message_id=msg_id,
                text=text,
                reply_markup=admin_kb
            )
        except:
            msg = await bot.send_message(ADMIN_ID, text, reply_markup=admin_kb)
            await set_admin_message_id(msg.message_id)
    else:
        msg = await bot.send_message(ADMIN_ID, text, reply_markup=admin_kb)
        await set_admin_message_id(msg.message_id)

    await callback.answer("Обновлено")

# ---------- START ----------
async def main():
    await init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
