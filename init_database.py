import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()


def init_database():
    conn = psycopg2.connect(
        host=os.getenv('HOST'),
        database=os.getenv('NAME'),
        user=os.getenv('USER'),
        password=os.getenv('PASSWORD')
    )
    
    cur = conn.cursor()
    
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id BIGINT PRIMARY KEY,
            username VARCHAR(100),
            first_name VARCHAR(100),
            last_name VARCHAR(100)
        );
    """)
    
    cur.execute("""
        CREATE TABLE IF NOT EXISTS words (
            word_id SERIAL PRIMARY KEY,
            english_word VARCHAR(100) NOT NULL UNIQUE,
            russian_translation VARCHAR(100) NOT NULL,
            is_common BOOLEAN DEFAULT FALSE
        );
    """)
    
    cur.execute("""
        CREATE TABLE IF NOT EXISTS user_words (
            user_id BIGINT REFERENCES users(user_id),
            word_id INT REFERENCES words(word_id),
            PRIMARY KEY (user_id, word_id)
        );
    """)
    
    cur.execute("""
        INSERT INTO words (english_word, russian_translation, is_common) VALUES
        ('apple', 'яблоко', TRUE),
        ('cat', 'кот', TRUE),
        ('dog', 'собака', TRUE),
        ('house', 'дом', TRUE),
        ('book', 'книга', TRUE),
        ('pen', 'ручка', TRUE),
        ('sun', 'солнце', TRUE),
        ('water', 'вода', TRUE),
        ('tree', 'дерево', TRUE),
        ('car', 'машина', TRUE)
        ON CONFLICT (english_word) DO NOTHING;
    """)
    
    conn.commit()
    cur.close()
    conn.close()
    print("Таблицы созданы и заполнены данными!")


if __name__ == "__main__":
    init_database()
