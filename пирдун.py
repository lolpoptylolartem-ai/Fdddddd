import logging
import sqlite3
import os
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, 
    CommandHandler, 
    MessageHandler, 
    CallbackQueryHandler, 
    filters, 
    ContextTypes
)

# Конфигурация - СЮДА СВОИ ДАННЫЕ!!!
BOT_TOKEN = "8479896196:AAF57EEQg_kGTEr213Rq0OpWFWfc8I4HquI"  # Токен
ADMIN_IDS = [8443023607]  # Твой ID
ITEMS_PER_PAGE = 5

class MusicBot:
    def __init__(self):
        # Удаляем старую базу нахуй
        if os.path.exists('music_bot.db'):
            os.remove('music_bot.db')
            print("Старая база выпилена")
        
        self.init_database()
        print("Бот готов, база новая")
    
    def init_database(self):
        conn = sqlite3.connect('music_bot.db')
        cursor = conn.cursor()
        
        # Таблица пользователей
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                join_date TIMESTAMP,
                is_banned INTEGER DEFAULT 0,
                ban_until TIMESTAMP,
                ban_reason TEXT,
                total_uploads INTEGER DEFAULT 0,
                is_admin INTEGER DEFAULT 0
            )
        ''')
        
        # Таблица музыки
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS music (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                file_id TEXT,
                file_name TEXT,
                artist_name TEXT,
                title TEXT,
                upload_date TIMESTAMP,
                is_approved INTEGER DEFAULT 0,
                album_name TEXT,
                plays INTEGER DEFAULT 0,
                saves INTEGER DEFAULT 0,
                is_blocked INTEGER DEFAULT 0,
                block_reason TEXT
            )
        ''')
        
        # Таблица сохраненных
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS saved_albums (
                user_id INTEGER,
                music_id INTEGER,
                saved_date TIMESTAMP,
                PRIMARY KEY (user_id, music_id)
            )
        ''')
        
        # Таблица модерации
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS moderation (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                music_id INTEGER,
                moderator_id INTEGER,
                action TEXT,
                action_date TIMESTAMP
            )
        ''')
        
        # Таблица жалоб
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS complaints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                music_id INTEGER,
                complainer_id INTEGER,
                reason TEXT,
                complaint_date TIMESTAMP,
                is_resolved INTEGER DEFAULT 0
            )
        ''')
        
        conn.commit()
        conn.close()
        print("База данных создана")
    
    async def is_admin(self, user_id):
        return user_id in ADMIN_IDS
    
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        print(f"Юзер {user.id} зашел в бота")
        
        # Сохраняем юзера
        try:
            conn = sqlite3.connect('music_bot.db')
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR IGNORE INTO users (user_id, username, first_name, join_date, is_admin)
                VALUES (?, ?, ?, ?, ?)
            ''', (user.id, user.username, user.first_name, datetime.now(), 1 if user.id in ADMIN_IDS else 0))
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"Ошибка сохранения юзера: {e}")
        
        # Меню
        keyboard = [
            [InlineKeyboardButton("🎵 Опубликовать музыку", callback_data="upload")],
            [InlineKeyboardButton("🔍 Искать музыку", callback_data="search")],
            [InlineKeyboardButton("👤 Мой профиль", callback_data="profile")],
            [InlineKeyboardButton("📚 Мои сохраненные", callback_data="my_saved")]
        ]
        
        if await self.is_admin(user.id):
            keyboard.append([InlineKeyboardButton("⚡ АДМИНКА", callback_data="admin")])
        
        await update.message.reply_text(
            f"🎵 Привет, {user.first_name}!\n\nВыбирай:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    
    async def button_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        
        data = query.data
        print(f"Кнопка: {data}")
        
        # Главное меню
        if data == "back":
            await self.back_to_menu(update, context)
        
        # Загрузка музыки
        elif data == "upload":
            await query.edit_message_text(
                "🎵 КИДАЙ АУДИОФАЙЛ!\n\n"
                "После отправки трек уйдет на модерацию.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("🔙 Назад", callback_data="back")
                ]])
            )
        
        # Поиск
        elif data == "search":
            await self.search_music(update, context, 1)
        
        # Профиль
        elif data == "profile":
            await self.show_profile(update, context)
        
        # Сохраненные
        elif data == "my_saved":
            await self.show_saved(update, context, 1)
        
        # Пагинация
        elif data.startswith("page_"):
            page = int(data.split("_")[1])
            await self.search_music(update, context, page)
        
        elif data.startswith("saved_page_"):
            page = int(data.split("_")[2])
            await self.show_saved(update, context, page)
        
        # Плеер
        elif data.startswith("play_"):
            music_id = int(data.split("_")[1])
            await self.play_music(update, context, music_id)
        
        # Сохранить/удалить
        elif data.startswith("save_"):
            music_id = int(data.split("_")[1])
            await self.save_music(update, context, music_id)
        
        elif data.startswith("unsave_"):
            music_id = int(data.split("_")[1])
            await self.unsave_music(update, context, music_id)
        
        # АДМИНКА
        elif data == "admin":
            await query.edit_message_text(
                "⚡ АДМИН ПАНЕЛЬ\n\n",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("📝 Модерация", callback_data="moderate")],
                    [InlineKeyboardButton("👥 Юзеры", callback_data="users")],
                    [InlineKeyboardButton("📊 Статистика", callback_data="stats")],
                    [InlineKeyboardButton("⚠️ Жалобы", callback_data="complaints")],
                    [InlineKeyboardButton("🔙 Назад", callback_data="back")]
                ])
            )
        
        elif data == "moderate":
            await self.moderate(update, context)
        
        elif data == "users":
            await self.users_list(update, context, 1)
        
        elif data == "stats":
            await self.stats(update, context)
        
        elif data == "complaints":
            await self.complaints(update, context)
        
        # Модерация треков
        elif data.startswith("approve_"):
            music_id = int(data.split("_")[1])
            await self.approve_track(update, context, music_id)
        
        elif data.startswith("reject_"):
            music_id = int(data.split("_")[1])
            await self.reject_track(update, context, music_id)
        
        # Пагинация юзеров
        elif data.startswith("users_page_"):
            page = int(data.split("_")[2])
            await self.users_list(update, context, page)
    
    # ========== ПРИЕМ МУЗЫКИ ==========
    async def handle_audio(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """САМАЯ ВАЖНАЯ ХУЙНЯ"""
        user_id = update.effective_user.id
        audio = update.message.audio
        
        print("\n" + "="*50)
        print("ПОЛУЧЕН АУДИОФАЙЛ")
        print("="*50)
        print(f"Юзер: {user_id}")
        print(f"File ID: {audio.file_id}")
        print(f"Имя: {audio.file_name}")
        print(f"Исполнитель: {audio.performer}")
        print(f"Название: {audio.title}")
        print("="*50)
        
        if not audio:
            await update.message.reply_text("Это не аудио, давай нормальный файл!")
            return
        
        try:
            conn = sqlite3.connect('music_bot.db')
            cursor = conn.cursor()
            
            # Сохраняем трек
            cursor.execute('''
                INSERT INTO music (
                    user_id, file_id, file_name, artist_name, 
                    title, upload_date, is_approved
                ) VALUES (?, ?, ?, ?, ?, ?, 0)
            ''', (
                user_id,
                audio.file_id,
                audio.file_name or "Unknown",
                audio.performer or "Unknown Artist",
                audio.title or "Unknown Track",
                datetime.now()
            ))
            
            # Обновляем счетчик
            cursor.execute('''
                UPDATE users SET total_uploads = total_uploads + 1 
                WHERE user_id = ?
            ''', (user_id,))
            
            conn.commit()
            
            # Проверяем что сохранилось
            track_id = cursor.lastrowid
            cursor.execute('SELECT * FROM music WHERE id = ?', (track_id,))
            if cursor.fetchone():
                print(f"✅ Трек {track_id} сохранен")
            else:
                print("❌ Трек НЕ сохранился!")
            
            conn.close()
            
            # Ответ юзеру
            await update.message.reply_text(
                "✅ Трек отправлен на модерацию!\nСкоро появится в поиске.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("🔙 В меню", callback_data="back")
                ]])
            )
            print("✅ Ответ отправлен")
            
        except Exception as e:
            print(f"❌ ОШИБКА: {e}")
            await update.message.reply_text("❌ Ошибка, попробуй еще раз")
    
    # ========== ПОИСК ==========
    async def search_music(self, update: Update, context: ContextTypes.DEFAULT_TYPE, page=1):
        query = update.callback_query
        
        conn = sqlite3.connect('music_bot.db')
        cursor = conn.cursor()
        
        offset = (page - 1) * ITEMS_PER_PAGE
        cursor.execute('''
            SELECT * FROM music 
            WHERE is_approved = 1 AND is_blocked = 0
            ORDER BY upload_date DESC
            LIMIT ? OFFSET ?
        ''', (ITEMS_PER_PAGE, offset))
        
        tracks = cursor.fetchall()
        
        cursor.execute('SELECT COUNT(*) FROM music WHERE is_approved = 1 AND is_blocked = 0')
        total = cursor.fetchone()[0]
        conn.close()
        
        if not tracks:
            await query.edit_message_text(
                "😕 Пока нет музыки.\nСтань первым!",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("🎵 Загрузить", callback_data="upload")
                ]])
            )
            return
        
        pages = max(1, (total + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE)
        
        text = f"📀 Музыка (стр {page}/{pages}):\n\n"
        for i, t in enumerate(tracks, 1):
            text += f"{i}. {t[4]} - {t[5]}\n▶️ {t[8]}\n\n"
        
        keyboard = []
        
        # Навигация
        nav = []
        if page > 1:
            nav.append(InlineKeyboardButton("⬅️", callback_data=f"page_{page-1}"))
        if page < pages:
            nav.append(InlineKeyboardButton("➡️", callback_data=f"page_{page+1}"))
        if nav:
            keyboard.append(nav)
        
        # Кнопки для треков
        for i, t in enumerate(tracks[:3], 1):
            keyboard.append([
                InlineKeyboardButton(f"▶️ Трек {i}", callback_data=f"play_{t[0]}"),
                InlineKeyboardButton(f"💾", callback_data=f"save_{t[0]}")
            ])
        
        keyboard.append([InlineKeyboardButton("🔙 В меню", callback_data="back")])
        
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    
    # ========== ПРОИГРЫВАТЕЛЬ ==========
    async def play_music(self, update: Update, context: ContextTypes.DEFAULT_TYPE, music_id):
        query = update.callback_query
        
        conn = sqlite3.connect('music_bot.db')
        cursor = conn.cursor()
        
        cursor.execute('SELECT file_id, artist_name, title FROM music WHERE id = ?', (music_id,))
        track = cursor.fetchone()
        
        if track:
            cursor.execute('UPDATE music SET plays = plays + 1 WHERE id = ?', (music_id,))
            conn.commit()
            await query.message.reply_audio(audio=track[0], caption=f"🎵 {track[1]} - {track[2]}")
        else:
            await query.message.reply_text("❌ Трек не найден")
        
        conn.close()
    
    # ========== СОХРАНЕНИЕ ==========
    async def save_music(self, update: Update, context: ContextTypes.DEFAULT_TYPE, music_id):
        query = update.callback_query
        user_id = query.from_user.id
        
        conn = sqlite3.connect('music_bot.db')
        cursor = conn.cursor()
        
        # Проверяем есть ли уже
        cursor.execute('SELECT * FROM saved_albums WHERE user_id = ? AND music_id = ?', (user_id, music_id))
        if cursor.fetchone():
            await query.answer("Уже сохранено!")
            conn.close()
            return
        
        # Сохраняем
        cursor.execute('INSERT INTO saved_albums (user_id, music_id, saved_date) VALUES (?, ?, ?)',
                      (user_id, music_id, datetime.now()))
        cursor.execute('UPDATE music SET saves = saves + 1 WHERE id = ?', (music_id,))
        
        conn.commit()
        conn.close()
        
        await query.answer("✅ Сохранено!")
    
    async def unsave_music(self, update: Update, context: ContextTypes.DEFAULT_TYPE, music_id):
        query = update.callback_query
        user_id = query.from_user.id
        
        conn = sqlite3.connect('music_bot.db')
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM saved_albums WHERE user_id = ? AND music_id = ?', (user_id, music_id))
        cursor.execute('UPDATE music SET saves = saves - 1 WHERE id = ?', (music_id,))
        
        conn.commit()
        conn.close()
        
        await query.answer("❌ Удалено")
        await self.show_saved(update, context, 1)
    
    # ========== ПРОФИЛЬ ==========
    async def show_profile(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        user_id = query.from_user.id
        
        conn = sqlite3.connect('music_bot.db')
        cursor = conn.cursor()
        
        cursor.execute('SELECT total_uploads, join_date FROM users WHERE user_id = ?', (user_id,))
        user = cursor.fetchone()
        
        cursor.execute('SELECT COUNT(*) FROM music WHERE user_id = ? AND is_approved = 1', (user_id,))
        approved = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM saved_albums WHERE user_id = ?', (user_id,))
        saved = cursor.fetchone()[0]
        
        conn.close()
        
        text = f"👤 Твой профиль\n\n"
        text += f"Загружено: {user[0]}\n"
        text += f"Одобрено: {approved}\n"
        text += f"Сохранено: {saved}\n"
        text += f"На сайте с: {str(user[1])[:10]}\n"
        
        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📚 Мои сохраненные", callback_data="my_saved")],
                [InlineKeyboardButton("🔙 Назад", callback_data="back")]
            ])
        )
    
    # ========== СОХРАНЕННЫЕ ТРЕКИ ==========
    async def show_saved(self, update: Update, context: ContextTypes.DEFAULT_TYPE, page=1):
        query = update.callback_query
        user_id = query.from_user.id
        
        conn = sqlite3.connect('music_bot.db')
        cursor = conn.cursor()
        
        offset = (page - 1) * ITEMS_PER_PAGE
        cursor.execute('''
            SELECT m.* 
            FROM saved_albums s
            JOIN music m ON s.music_id = m.id
            WHERE s.user_id = ?
            ORDER BY s.saved_date DESC
            LIMIT ? OFFSET ?
        ''', (user_id, ITEMS_PER_PAGE, offset))
        
        tracks = cursor.fetchall()
        
        cursor.execute('SELECT COUNT(*) FROM saved_albums WHERE user_id = ?', (user_id,))
        total = cursor.fetchone()[0]
        conn.close()
        
        if not tracks:
            await query.edit_message_text(
                "📚 Пусто\n\nНайди музыку и сохрани!",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("🔍 Искать", callback_data="search")
                ]])
            )
            return
        
        pages = max(1, (total + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE)
        
        text = f"📚 Сохраненные (стр {page}/{pages}):\n\n"
        for i, t in enumerate(tracks, 1):
            text += f"{i}. {t[4]} - {t[5]}\n\n"
        
        keyboard = []
        
        for i, t in enumerate(tracks, 1):
            keyboard.append([
                InlineKeyboardButton(f"▶️ Трек {i}", callback_data=f"play_{t[0]}"),
                InlineKeyboardButton(f"❌", callback_data=f"unsave_{t[0]}")
            ])
        
        # Навигация
        nav = []
        if page > 1:
            nav.append(InlineKeyboardButton("⬅️", callback_data=f"saved_page_{page-1}"))
        if page < pages:
            nav.append(InlineKeyboardButton("➡️", callback_data=f"saved_page_{page+1}"))
        if nav:
            keyboard.append(nav)
        
        keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="profile")])
        
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    
    # ========== АДМИНКА: МОДЕРАЦИЯ ==========
    async def moderate(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        
        conn = sqlite3.connect('music_bot.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM music 
            WHERE is_approved = 0 AND is_blocked = 0
            ORDER BY upload_date
        ''')
        
        tracks = cursor.fetchall()
        conn.close()
        
        if not tracks:
            await query.edit_message_text(
                "✅ Нет треков на модерации!",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("🔙 В админку", callback_data="admin")
                ]])
            )
            return
        
        text = "📝 НА МОДЕРАЦИИ:\n\n"
        keyboard = []
        
        for t in tracks:
            text += f"🎵 {t[4]} - {t[5]}\n👤 ID: {t[1]}\n📅 {str(t[6])[:19]}\n\n"
            keyboard.append([
                InlineKeyboardButton(f"✅ Одобрить", callback_data=f"approve_{t[0]}"),
                InlineKeyboardButton(f"❌ Отклонить", callback_data=f"reject_{t[0]}")
            ])
        
        keyboard.append([InlineKeyboardButton("🔙 В админку", callback_data="admin")])
        
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    
    async def approve_track(self, update: Update, context: ContextTypes.DEFAULT_TYPE, music_id):
        query = update.callback_query
        
        conn = sqlite3.connect('music_bot.db')
        cursor = conn.cursor()
        
        cursor.execute('UPDATE music SET is_approved = 1 WHERE id = ?', (music_id,))
        cursor.execute('INSERT INTO moderation (music_id, moderator_id, action, action_date) VALUES (?, ?, ?, ?)',
                      (music_id, query.from_user.id, 'approve', datetime.now()))
        
        conn.commit()
        conn.close()
        
        await query.answer("✅ Одобрено!")
        await self.moderate(update, context)
    
    async def reject_track(self, update: Update, context: ContextTypes.DEFAULT_TYPE, music_id):
        query = update.callback_query
        
        conn = sqlite3.connect('music_bot.db')
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM music WHERE id = ?', (music_id,))
        cursor.execute('INSERT INTO moderation (music_id, moderator_id, action, action_date) VALUES (?, ?, ?, ?)',
                      (music_id, query.from_user.id, 'reject', datetime.now()))
        
        conn.commit()
        conn.close()
        
        await query.answer("❌ Отклонено!")
        await self.moderate(update, context)
    
    # ========== АДМИНКА: ЮЗЕРЫ ==========
    async def users_list(self, update: Update, context: ContextTypes.DEFAULT_TYPE, page=1):
        query = update.callback_query
        
        conn = sqlite3.connect('music_bot.db')
        cursor = conn.cursor()
        
        offset = (page - 1) * ITEMS_PER_PAGE
        cursor.execute('''
            SELECT user_id, username, first_name, total_uploads, is_banned 
            FROM users
            ORDER BY join_date DESC
            LIMIT ? OFFSET ?
        ''', (ITEMS_PER_PAGE, offset))
        
        users = cursor.fetchall()
        
        cursor.execute('SELECT COUNT(*) FROM users')
        total = cursor.fetchone()[0]
        conn.close()
        
        pages = max(1, (total + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE)
        
        text = f"👥 Юзеры (стр {page}/{pages}):\n\n"
        for u in users:
            status = "⛔" if u[4] else "✅"
            text += f"{status} ID: {u[0]}\n{u[2]} @{u[1]}\nТреков: {u[3]}\n\n"
        
        keyboard = []
        
        nav = []
        if page > 1:
            nav.append(InlineKeyboardButton("⬅️", callback_data=f"users_page_{page-1}"))
        if page < pages:
            nav.append(InlineKeyboardButton("➡️", callback_data=f"users_page_{page+1}"))
        if nav:
            keyboard.append(nav)
        
        keyboard.append([InlineKeyboardButton("🔙 В админку", callback_data="admin")])
        
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    
    # ========== АДМИНКА: СТАТИСТИКА ==========
    async def stats(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        
        conn = sqlite3.connect('music_bot.db')
        cursor = conn.cursor()
        
        cursor.execute('SELECT COUNT(*) FROM users')
        users = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM users WHERE is_banned = 1')
        banned = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM music')
        tracks = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM music WHERE is_approved = 1')
        approved = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM music WHERE is_approved = 0 AND is_blocked = 0')
        pending = cursor.fetchone()[0]
        
        cursor.execute('SELECT SUM(plays) FROM music')
        plays = cursor.fetchone()[0] or 0
        
        cursor.execute('SELECT COUNT(*) FROM complaints WHERE is_resolved = 0')
        complaints = cursor.fetchone()[0]
        
        conn.close()
        
        text = f"📊 СТАТИСТИКА:\n\n"
        text += f"👥 Юзеров: {users}\n"
        text += f"⛔ Забанено: {banned}\n"
        text += f"🎵 Треков: {tracks}\n"
        text += f"✅ Одобрено: {approved}\n"
        text += f"⏳ В очереди: {pending}\n"
        text += f"▶️ Прослушиваний: {plays}\n"
        text += f"⚠️ Жалоб: {complaints}\n"
        
        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 В админку", callback_data="admin")
            ]])
        )
    
    # ========== АДМИНКА: ЖАЛОБЫ ==========
    async def complaints(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        
        conn = sqlite3.connect('music_bot.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT c.*, m.artist_name, m.title 
            FROM complaints c
            JOIN music m ON c.music_id = m.id
            WHERE c.is_resolved = 0
            ORDER BY c.complaint_date
        ''')
        
        complaints = cursor.fetchall()
        conn.close()
        
        if not complaints:
            await query.edit_message_text(
                "✅ Жалоб нет",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("🔙 В админку", callback_data="admin")
                ]])
            )
            return
        
        text = "⚠️ ЖАЛОБЫ:\n\n"
        keyboard = []
        
        for c in complaints:
            text += f"🎵 {c[5]} - {c[6]}\n⚠️ {c[3]}\n📅 {str(c[4])[:19]}\n\n"
            keyboard.append([
                InlineKeyboardButton(f"✅ Закрыть", callback_data=f"close_complaint_{c[0]}"),
                InlineKeyboardButton(f"🚫 Заблокировать", callback_data=f"block_track_{c[1]}")
            ])
        
        keyboard.append([InlineKeyboardButton("🔙 В админку", callback_data="admin")])
        
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    
    # ========== НАЗАД В МЕНЮ ==========
    async def back_to_menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        
        keyboard = [
            [InlineKeyboardButton("🎵 Опубликовать", callback_data="upload")],
            [InlineKeyboardButton("🔍 Искать", callback_data="search")],
            [InlineKeyboardButton("👤 Профиль", callback_data="profile")],
            [InlineKeyboardButton("📚 Сохраненные", callback_data="my_saved")]
        ]
        
        if await self.is_admin(query.from_user.id):
            keyboard.append([InlineKeyboardButton("⚡ АДМИНКА", callback_data="admin")])
        
        await query.edit_message_text(
            "🎵 ГЛАВНОЕ МЕНЮ\n\nВыбирай:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

def main():
    print("\n" + "="*50)
    print("ЗАПУСК БОТА")
    print("="*50)
    
    bot = MusicBot()
    app = Application.builder().token(BOT_TOKEN).build()
    
    # Обработчики
    app.add_handler(CommandHandler("start", bot.start))
    app.add_handler(MessageHandler(filters.AUDIO, bot.handle_audio))
    app.add_handler(CallbackQueryHandler(bot.button_handler))
    
    print("🚀 БОТ РАБОТАЕТ!")
    print(f"👑 АДМИН: {ADMIN_IDS[0]}")
    print("="*50 + "\n")
    
    app.run_polling()

if __name__ == "__main__":
    main()