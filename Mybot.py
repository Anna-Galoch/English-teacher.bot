import os
import random
import psycopg2
from telebot import types, TeleBot, custom_filters
from telebot.storage import StateMemoryStorage
from telebot.handler_backends import State, StatesGroup
from dotenv import load_dotenv


load_dotenv()

print('Start telegram bot...')

state_storage = StateMemoryStorage()
token_bot = os.getenv('TOKEN_BOT')
bot = TeleBot(token_bot, state_storage=state_storage)


def get_db_connection():
    return psycopg2.connect(
        host=os.getenv('HOST'),
        database=os.getenv('NAME'),
        user=os.getenv('USER'),
        password=os.getenv('PASSWORD')
    )


known_users = []
userStep = {}
buttons = []


def show_hint(*lines):
    return '\n'.join(lines)


def show_target(data):
    return f"{data['target_word']} -> {data['translate_word']}"


class Command:
    ADD_WORD = 'Добавить слово ➕'
    DELETE_WORD = 'Удалить слово🔙'
    NEXT = 'Дальше ⏭'


class MyStates(StatesGroup):
    target_word = State()
    translate_word = State()
    another_words = State()
    add_english = State()
    add_russian = State()


def get_user_step(uid):
    if uid in userStep:
        return userStep[uid]
    else:
        known_users.append(uid)
        userStep[uid] = 0
        print("New user detected, who hasn't used \"/start\" yet")
        return 0


def save_user(user_id, username, first_name, last_name):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO users (user_id, username, first_name, last_name) "
        "VALUES (%s, %s, %s, %s) ON CONFLICT (user_id) DO NOTHING",
        (user_id, username, first_name, last_name)
    )
    conn.commit()
    cur.close()
    conn.close()


def get_user_words(user_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT w.word_id, w.english_word, w.russian_translation
        FROM words w
        LEFT JOIN user_words uw ON w.word_id = uw.word_id AND uw.user_id = %s
        WHERE w.is_common = TRUE OR uw.user_id = %s
    """, (user_id, user_id))
    words = cur.fetchall()
    cur.close()
    conn.close()
    return words


@bot.message_handler(commands=['cards', 'start'])
def create_cards(message):
    cid = message.chat.id
    user_id = message.from_user.id
    save_user(user_id, message.from_user.username,
              message.from_user.first_name, message.from_user.last_name)

    if cid not in known_users:
        known_users.append(cid)
        userStep[cid] = 0
        bot.send_message(cid, '''
        Привет, я твой персональный учитель английского. 👋 Давай учить слова вместе!
        Ты можешь добавлять в этот тренажер слова и пополнять свой словарны запас.
        Вот мои основные функции:
        добавить слово ➕,
        удалить слово 🔙.
        Let's study together ⬇️
        ''')

    words = get_user_words(user_id)
    if not words:
        bot.send_message(
            cid, "У вас пока нет слов для изучения. Добавьте первые слова")
        return

    word = random.choice(words)
    other_words = random.sample(
        [w for w in words if w[0] != word[0]], min(3, len(words)-1))
    other_words = [w[1] for w in other_words]

    markup = types.ReplyKeyboardMarkup(row_width=2)
    global buttons
    buttons = []

    target_word_btn = types.KeyboardButton(word[1])
    buttons.append(target_word_btn)
    other_words_btns = [types.KeyboardButton(w) for w in other_words]
    buttons.extend(other_words_btns)
    random.shuffle(buttons)

    next_btn = types.KeyboardButton(Command.NEXT)
    add_word_btn = types.KeyboardButton(Command.ADD_WORD)
    delete_word_btn = types.KeyboardButton(Command.DELETE_WORD)
    buttons.extend([next_btn, add_word_btn, delete_word_btn])
    markup.add(*buttons)

    greeting = f"Выбери перевод слова:\n🇷🇺 {word[2]}"
    bot.send_message(cid, greeting, reply_markup=markup)
    bot.set_state(user_id, MyStates.target_word, cid)

    with bot.retrieve_data(message.from_user.id, message.chat.id) as data:
        data['target_word'] = word[1]
        data['translate_word'] = word[2]
        data['word_id'] = word[0]
        data['other_words'] = other_words


@bot.message_handler(func=lambda message: message.text == Command.NEXT)
def next_cards(message):
    create_cards(message)


@bot.message_handler(func=lambda message: message.text == Command.DELETE_WORD)
def delete_word(message):
    cid = message.chat.id
    user_id = message.from_user.id
    with bot.retrieve_data(user_id, cid) as data:
        word_id = data['word_id']
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(
            "DELETE FROM user_words WHERE user_id = %s AND word_id = %s",
            (user_id, word_id)
        )
        cur.close()
        conn.close()
        bot.send_message(cid,
                         f"Слово {data['target_word']} удалено из вашего словаря"
                         )


@bot.message_handler(func=lambda message: message.text == Command.ADD_WORD)
def add_word(message):
    cid = message.chat.id
    user_id = message.from_user.id
    bot.set_state(user_id, MyStates.add_english, cid)
    bot.send_message(cid, "Введите слово на английском:")


@bot.message_handler(state=MyStates.add_english)
def process_english(message):
    cid = message.chat.id
    user_id = message.from_user.id
    with bot.retrieve_data(user_id, cid) as data:
        data['new_english'] = message.text
    bot.set_state(user_id, MyStates.add_russian, cid)
    bot.send_message(cid, "Теперь введите перевод на русский:")


@bot.message_handler(state=MyStates.add_russian)
def process_russian(message):
    cid = message.chat.id
    user_id = message.from_user.id
    with bot.retrieve_data(user_id, cid) as data:
        english_word = data['new_english']
        russian_translation = message.text

        conn = get_db_connection()
        cur = conn.cursor()

        cur.execute(
            "SELECT word_id FROM words WHERE english_word = %s",
            (english_word,)
        )
        existing_word = cur.fetchone()

        if existing_word:
            word_id = existing_word[0]
        else:
            cur.execute(
                "INSERT INTO words (english_word, russian_translation) "
                "VALUES (%s, %s) RETURNING word_id",
                (english_word, russian_translation)
            )
            word_id = cur.fetchone()[0]

        cur.execute(
            "INSERT INTO user_words (user_id, word_id) "
            "VALUES (%s, %s) ON CONFLICT DO NOTHING",
            (user_id, word_id)
        )

        conn.commit()
        cur.close()
        conn.close()

        words_count = len(get_user_words(user_id))
        bot.send_message(
            cid,
            f"Слово добавлено! Теперь вы изучаете {words_count} слов."
        )
    bot.delete_state(user_id, cid)
    create_cards(message)


@bot.message_handler(func=lambda message: True, content_types=['text'])
def message_reply(message):
    text = message.text
    markup = types.ReplyKeyboardMarkup(row_width=2)
    with bot.retrieve_data(message.from_user.id, message.chat.id) as data:
        target_word = data['target_word']
        if text == target_word:
            hint = show_target(data)
            hint_text = ["Отлично!❤", hint]
            next_btn = types.KeyboardButton(Command.NEXT)
            add_word_btn = types.KeyboardButton(Command.ADD_WORD)
            delete_word_btn = types.KeyboardButton(Command.DELETE_WORD)
            buttons.extend([next_btn, add_word_btn, delete_word_btn])
            hint = show_hint(*hint_text)
        else:
            for btn in buttons:
                if btn.text == text:
                    btn.text = text + '❌'
                    break
            hint = show_hint(
                "Допущена ошибка!",
                f"Попробуй ещё раз вспомнить слово 🇷🇺{data['translate_word']}"
            )
    markup.add(*buttons)
    bot.send_message(message.chat.id, hint, reply_markup=markup)


bot.add_custom_filter(custom_filters.StateFilter(bot))
bot.infinity_polling(skip_pending=True)


if __name__ == '__main__':
    print('Bot is running')
    bot.polling()
