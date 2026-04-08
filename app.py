from __future__ import annotations

import sqlite3
from collections import Counter
from pathlib import Path
from datetime import datetime

from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'ecotrack-demo-secret-key'
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / 'ecotrack.db'

TRANSPORT = {
    'walk': {'label': 'Пешком / Велосипед', 'impact': -3 },
    'bus': {'label': 'Маршрутка / Автобус', 'impact': 0 },
    'taxi': {'label': 'Такси (Яндекс/Максим)', 'impact': 2 },
    'car': {'label': 'Личная машина', 'impact': 4 },
}

FOOD = {
    'veggies': {'label': 'Овощи / Фрукты', 'impact': -3 },
    'local': {'label': 'Местная кухня', 'impact': 0 },
    'meat': {'label': 'Много мяса (бешбармак и т.д.)', 'impact': 3 },
}

SHOPPING = {
    'none': {'label': 'Ничего не покупал', 'impact': -2 },
    'bazaar': {'label': 'Покупал на базаре', 'impact': 0 },
    'mall': {'label': 'Покупал в торговом центре', 'impact': 2 },
}

ENERGY = {
    'save': {'label': 'Экономил (выключал свет/тепло)', 'impact': -3 },
    'normal': {'label': 'Обычно', 'impact': 0 },
    'coal': {'label': 'Топил углём / много отопления', 'impact': 4 },
}

WATER = {
    'save_water': {'label': 'Экономил воду', 'impact': -2},
    'normal_water': {'label': 'Обычно', 'impact': 0},
    'waste_water': {'label': 'Тратил много воды', 'impact': 2},
}

TRASH = {
    'sort_trash': {'label': 'Сортировал мусор', 'impact': -2},
    'normal_trash': {'label': 'Обычно', 'impact': 0},
    'mix_trash': {'label': 'Выбросил всё вместе', 'impact': 2},
}

PLASTIC = {
    'no_plastic': {'label': 'Без пластика / своя бутылка', 'impact': -2},
    'some_plastic': {'label': 'Немного пластика', 'impact': 0},
    'much_plastic': {'label': 'Много одноразового пластика', 'impact': 2},
}

CATEGORY_MAP = {
    'transport': TRANSPORT,
    'food': FOOD,
    'shopping': SHOPPING,
    'energy': ENERGY,
    'water': WATER,
    'trash': TRASH,
    'plastic': PLASTIC,
}

ONBOARDING_QUESTIONS = {
    1: {
        'key': 'transport',
        'title': 'Как ты обычно добираешься?',
        'subtitle': 'Выбери основной способ передвижения',
        'options': [
            ('walk', 'Пешком / Велосипед', '👣'),
            ('bus', 'Маршрутка / Автобус', '🚌'),
            ('taxi', 'Такси', '🚕'),
            ('car', 'Личная машина', '🚗'),
        ],
    },
    2: {
        'key': 'taxi',
        'title': 'Как часто пользуешься такси?',
        'subtitle': 'Это влияет на углеродный след',
        'options': [
            ('rarely', 'Редко', '🙂'),
            ('sometimes', 'Иногда', '😐'),
            ('often', 'Часто', '🚕'),
        ],
    },
    3: {
        'key': 'food',
        'title': 'Что ты обычно ешь?',
        'subtitle': 'Питание тоже влияет',
        'options': [
            ('veggies', 'Овощи / Фрукты', '🥗'),
            ('local', 'Смешанно / местная кухня', '🍽️'),
            ('meat', 'Много мяса', '🥩'),
        ],
    },
    4: {
        'key': 'plastic',
        'title': 'Берёшь ли пластиковые пакеты?',
        'subtitle': 'В магазине или на базаре',
        'options': [
            ('no', 'Нет, беру свою сумку', '👜'),
            ('sometimes', 'Иногда', '🛍️'),
            ('yes', 'Да, часто', '📦'),
        ],
    },
    5: {
        'key': 'water',
        'title': 'Сколько обычно длится душ?',
        'subtitle': 'Расход воды тоже важен',
        'options': [
            ('short', 'До 5 минут', '🚿'),
            ('medium', '5–15 минут', '💧'),
            ('long', 'Больше 15 минут', '🌊'),
        ],
    },
    6: {
        'key': 'electricity',
        'title': 'Выключаешь ли свет и зарядки?',
        'subtitle': 'Когда не пользуешься',
        'options': [
            ('yes', 'Да, почти всегда', '💡'),
            ('sometimes', 'Иногда', '🔌'),
            ('no', 'Редко', '⚡'),
        ],
    },
    7: {
        'key': 'trash',
        'title': 'Сортируешь ли мусор?',
        'subtitle': 'Это полезная привычка',
        'options': [
            ('yes', 'Да', '♻️'),
            ('sometimes', 'Иногда', '🗑️'),
            ('no', 'Нет', '🚮'),
        ],
    },
    8: {
        'key': 'shopping',
        'title': 'Как часто покупаешь новую одежду?',
        'subtitle': 'Покупки тоже влияют',
        'options': [
            ('rarely', 'Редко', '👕'),
            ('sometimes', 'Иногда', '🛍️'),
            ('often', 'Очень часто', '🛒'),
        ],
    },
}


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_db_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS survey_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            transport TEXT,
            taxi TEXT,
            food TEXT,
            plastic TEXT,
            water TEXT,
            electricity TEXT,
            trash TEXT,
            shopping TEXT,
            co2_percent INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS daily_scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            day_index INTEGER NOT NULL,
            score INTEGER NOT NULL,
            created_date TEXT NOT NULL,
            UNIQUE (user_id, created_date)
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    conn.commit()
    conn.close()

init_db()


@app.context_processor
def inject_helpers():
    return {
        'nav_items': [
            ('dashboard', 'Главная', '⌘'),
            ('add_action_menu', 'Действие', '+'),
            ('recommendations', 'Советы', '💡'),
            ('progress', 'Прогресс', '🏆'),
        ]
    }


def is_logged_in() -> bool:
    return 'user_id' in session


def login_required():
    if not is_logged_in():
        return redirect(url_for('login'))
    return None


def init_user_session_data() -> None:
    session.setdefault('answers', {})
    session.setdefault('actions', [])
    session.setdefault('score', 0)


def score_label(score: int) -> tuple[str, str, str]:
    if score >= 70:
        return 'Плохо', 'danger', 'Высокий уровень выбросов СО2'
    if score >= 40:
        return 'Средне', 'warning', 'Средний уровень выбросов СО2'
    return 'Хорошо', 'good', 'Низкий уровень выбросов СО2'


def calculate_co2_percent(answers: dict[str, str]) -> int:
    score_map = {
        'transport': {'walk': 5, 'bus': 10, 'taxi': 17, 'car': 22},
        'taxi': {'rarely': 3, 'sometimes': 8, 'often': 15},
        'food': {'veggies': 5, 'local': 10, 'meat': 18},
        'plastic': {'no': 2, 'sometimes': 7, 'yes': 12},
        'water': {'short': 3, 'medium': 7, 'long': 12},
        'electricity': {'yes': 2, 'sometimes': 7, 'no': 12},
        'trash': {'yes': 2, 'sometimes': 6, 'no': 10},
        'shopping': {'rarely': 3, 'sometimes': 7, 'often': 12},
    }

    total_score = 0
    max_score = 0

    for key, options in score_map.items():
        answer = answers.get(key)
        if answer in options:
            total_score += options[answer]
        max_score += max(options.values())

    percent = int((total_score / max_score) * 100) if max_score else 0
    return max(1, min(100, percent))


def add_action_score(score: int, category: str, option: str) -> int:
    impact = CATEGORY_MAP[category][option]['impact']
    delta = 4 if impact > 0 else (-4 if impact < 0 else 0)
    return max(1, min(100, score + delta))


def get_recommendations() -> list[dict[str, str]]:
    return [
        {'icon': '💡', 'text': 'Утепли окна и двери — это снизит расход угля на 20–30%'},
        {'icon': '🛍️', 'text': 'Бери тканевую сумку на базар вместо пластика'},
        {'icon': '💡', 'text': 'Выключай свет, уходя из комнаты'},
        {'icon': '💧', 'text': 'Используй многоразовую бутылку вместо пластиковой'},
        {'icon': '🚐', 'text': 'Доедь на маршрутке вместо такси'},
        {'icon': '🥬', 'text': 'Попробуй овощной лагман или самсу с картошкой вместо мяса'},
    ]

def save_survey_result(user_id: int, answers: dict[str, str], co2_percent: int) -> None:
    conn = get_db_connection()

    conn.execute("""
        INSERT INTO survey_results (
            user_id, transport, taxi, food, plastic, water,
            electricity, trash, shopping, co2_percent
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        user_id,
        answers.get('transport'),
        answers.get('taxi'),
        answers.get('food'),
        answers.get('plastic'),
        answers.get('water'),
        answers.get('electricity'),
        answers.get('trash'),
        answers.get('shopping'),
        co2_percent
    ))

    conn.commit()
    conn.close()


def get_latest_survey_result(user_id: int):
    conn = get_db_connection()
    row = conn.execute("""
        SELECT * FROM survey_results
        WHERE user_id = ?
        ORDER BY id DESC
        LIMIT 1
    """, (user_id,)).fetchone()
    conn.close()
    return row


def save_daily_score(user_id: int, score: int) -> None:
    today = datetime.now()
    day_index = today.weekday()  # 0=пн, 1=вт, 2=ср, 3=чт, 4=пт, 5=сб, 6=вс
    created_date = today.strftime('%Y-%m-%d')

    conn = get_db_connection()
    conn.execute("""
        INSERT INTO daily_scores (user_id, day_index, score, created_date)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(user_id, created_date)
        DO UPDATE SET score = excluded.score
    """, (user_id, day_index, score, created_date))
    conn.commit()
    conn.close()


def get_weekly_scores(user_id: int) -> list[int]:
    weekly = [0, 0, 0, 0, 0, 0, 0]

    conn = get_db_connection()
    rows = conn.execute("""
        SELECT day_index, score
        FROM daily_scores
        WHERE user_id = ?
    """, (user_id,)).fetchall()
    conn.close()

    for row in rows:
        weekly[row['day_index']] = row['score']

    return weekly

@app.route('/')
def landing():
    return render_template('landing.html', active='landing')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if is_logged_in():
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '').strip()
        confirm_password = request.form.get('confirm_password', '').strip()

        if not name or not email or not password or not confirm_password:
            flash('Заполни все поля')
            return redirect(url_for('register'))

        if password != confirm_password:
            flash('Пароли не совпадают')
            return redirect(url_for('register'))

        if len(password) < 6:
            flash('Пароль должен быть минимум 6 символов')
            return redirect(url_for('register'))

        conn = get_db_connection()
        existing_user = conn.execute(
            'SELECT * FROM users WHERE email = ?',
            (email,)
        ).fetchone()

        if existing_user:
            conn.close()
            flash('Пользователь с таким email уже существует')
            return redirect(url_for('register'))

        password_hash = generate_password_hash(password)

        conn.execute(
            'INSERT INTO users (name, email, password) VALUES (?, ?, ?)',
            (name, email, password_hash)
        )
        conn.commit()

        user = conn.execute(
            'SELECT * FROM users WHERE email = ?',
            (email,)
        ).fetchone()
        conn.close()

        session.clear()
        session['user_id'] = user['id']
        session['user_name'] = user['name']
        session['user_email'] = user['email']
        init_user_session_data()

        flash('Регистрация прошла успешно')
        return redirect(url_for('start'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if is_logged_in():
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '').strip()

        if not email or not password:
            flash('Заполни email и пароль')
            return redirect(url_for('login'))

        conn = get_db_connection()
        user = conn.execute(
            'SELECT * FROM users WHERE email = ?',
            (email,)
        ).fetchone()
        conn.close()

        if user and check_password_hash(user['password'], password):
            session.clear()
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['user_email'] = user['email']
            init_user_session_data()

            flash('Ты вошел в аккаунт')
            return redirect(url_for('dashboard'))

        flash('Неверный email или пароль')
        return redirect(url_for('login'))

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('Ты вышел из аккаунта')
    return redirect(url_for('landing'))


@app.route('/start')
def start():
    guard = login_required()
    if guard:
        return guard

    session['answers'] = {}
    return redirect(url_for('onboarding', step=1))


@app.route('/onboarding/<int:step>', methods=['GET', 'POST'])
def onboarding(step: int):
    guard = login_required()
    if guard:
        return guard

    total_steps = 8

    if step < 1 or step > total_steps:
        return redirect(url_for('landing'))

    question = ONBOARDING_QUESTIONS[step]

    if request.method == 'POST':
        selected = request.form.get('selected')
        if selected:
            answers = session.get('answers', {})
            answers[question['key']] = selected
            session['answers'] = answers

            if step < total_steps:
                return redirect(url_for('onboarding', step=step + 1))

            co2_percent = calculate_co2_percent(answers)
            session['score'] = co2_percent

            user_id = session['user_id']
            save_survey_result(user_id, answers, co2_percent)
            save_daily_score(user_id, co2_percent)

            return redirect(url_for('result'))

    selected = session.get('answers', {}).get(question['key'])
    return render_template(
        'onboarding.html',
        question=question,
        step=step,
        total_steps=total_steps,
        selected=selected,
        active='landing'
    )

@app.route('/result')
def result():
    guard = login_required()
    if guard:
        return guard

    user_id = session['user_id']
    survey = get_latest_survey_result(user_id)

    score = survey['co2_percent'] if survey else session.get('score', 0)
    label, tone, note = score_label(score)

    initial_recs = [
        'Чаще выбирай пешие прогулки или автобус',
        'Используй тканевую сумку вместо пластиковых пакетов',
        'Сокращай лишние покупки и экономь электричество',
    ]

    return render_template(
        'result.html',
        score=score,
        label=label,
        tone=tone,
        note=note,
        initial_recs=initial_recs,
        active='dashboard'
    )


@app.route('/dashboard')
def dashboard():
    guard = login_required()
    if guard:
        return guard

    user_id = session['user_id']
    survey = get_latest_survey_result(user_id)

    score = survey['co2_percent'] if survey else session.get('score', 0)
    label, tone, _ = score_label(score)
    weekly = get_weekly_scores(user_id)
    delta = score - 50
    recs = get_recommendations()[:2]

    day_names = ['пн', 'вт', 'ср', 'чт', 'пт', 'сб', 'вс']
    today_index = datetime.now().weekday()

    weekly_chart = [
        {'name': day_names[i], 'value': weekly[i], 'is_today': i == today_index}
        for i in range(7)
    ]

    return render_template(
        'dashboard.html',
        score=score,
        label=label,
        tone=tone,
        weekly=weekly,
        weekly_chart=weekly_chart,
        delta=delta,
        recs=recs,
        user_name=session.get('user_name', 'User'),
        active='dashboard'
    )

@app.route('/add')
def add_action_menu():
    guard = login_required()
    if guard:
        return guard

    init_user_session_data()
    return render_template('add_action_menu.html', active='add_action_menu')


@app.route('/add/<category>', methods=['GET', 'POST'])
def add_action(category: str):
    guard = login_required()
    if guard:
        return guard

    init_user_session_data()

    pages = {
        'transport': {
            'title': 'Транспорт',
            'options': [
                ('walk', 'Пешком / Велосипед'),
                ('bus', 'Маршрутка / Автобус'),
                ('taxi', 'Такси'),
                ('car', 'Личная машина'),
            ],
        },
        'food': {
            'title': 'Питание',
            'options': [
                ('veggies', 'Овощи / Фрукты'),
                ('local', 'Местная кухня'),
                ('meat', 'Мясо (бешбармак и т.д.)'),
            ],
        },
        'shopping': {
            'title': 'Покупки',
            'options': [
                ('none', 'Ничего не покупал'),
                ('bazaar', 'Покупал на базаре'),
                ('mall', 'Покупал в торговом центре'),
            ],
        },
        'energy': {
            'title': 'Энергия',
            'options': [
                ('save', 'Экономил (выключал свет/тепло)'),
                ('normal', 'Обычно'),
                ('coal', 'Топил углём / много отопления'),
            ],
        },
        'water': {
            'title': 'Вода',
            'options': [
                ('save_water', 'Экономил воду'),
                ('normal_water', 'Обычно'),
                ('waste_water', 'Тратил много воды'),
            ],
        },
        'trash': {
            'title': 'Мусор',
            'options': [
                ('sort_trash', 'Сортировал мусор'),
                ('normal_trash', 'Обычно'),
                ('mix_trash', 'Выбросил всё вместе'),
            ],
        },
        'plastic': {
            'title': 'Пластик',
            'options': [
                ('no_plastic', 'Без пластика / своя бутылка'),
                ('some_plastic', 'Немного пластика'),
                ('much_plastic', 'Много одноразового пластика'),
            ],
        },
    }

    if category not in pages:
        return redirect(url_for('add_action_menu'))

    if request.method == 'POST':
        selected = request.form.get('selected')
        if selected:
            actions = session.get('actions', [])
            actions.append({'category': category, 'option': selected})
            session['actions'] = actions

            current_score = session.get('score', 0)
            session['score'] = add_action_score(current_score, category, selected)
            save_daily_score(session['user_id'], session['score'])

            return redirect(url_for('dashboard'))

    return render_template(
        'add_action_category.html',
        page=pages[category],
        category=category,
        active='add_action_menu'
    )


@app.route('/recommendations')
def recommendations():
    guard = login_required()
    if guard:
        return guard

    init_user_session_data()
    recs = get_recommendations()
    return render_template('recommendations.html', recs=recs, active='recommendations')


@app.route('/progress')
def progress():
    guard = login_required()
    if guard:
        return guard

    init_user_session_data()
    actions = session.get('actions', [])
    counter = Counter(action['category'] for action in actions)

    badges = [
        ('Первый шаг', 'Записать первое действие', len(actions) >= 1),
        ('7 дней подряд', 'Записывать действия 7 дней', len(actions) >= 7),
        ('Пешеход', '5 пеших прогулок', counter['transport'] >= 5),
        ('Зелёный день', '3 растительных дня', counter['food'] >= 3),
        ('Осознанный', '3 эко-покупки', counter['shopping'] >= 3),
        ('Энергосбер.', '5 дней экономии', counter['energy'] >= 5),
        ('Активист', '10 действий записано', len(actions) >= 10),
        ('Улучшение', 'Снизить экослед', session.get('score', 74) < 72),
    ]

    achievements = sum(1 for _, _, unlocked in badges if unlocked)

    return render_template(
        'progress.html',
        badges=badges,
        action_count=len(actions),
        achievements=achievements,
        active='progress'
    )


@app.route('/reset')
def reset():
    guard = login_required()
    if guard:
        return guard

    user_id = session['user_id']

    conn = get_db_connection()
    conn.execute("DELETE FROM survey_results WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM daily_scores WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()

    session['answers'] = {}
    session['score'] = 0
    session['actions'] = []

    return redirect(url_for('start'))


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)