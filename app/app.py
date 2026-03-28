import random
import re
from urllib.parse import urlparse

from faker import Faker
from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_login import (
    LoginManager,
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from werkzeug.security import check_password_hash, generate_password_hash

#Flask-Login это библиотека для аутентификации пользователей во Flask
#login_required Декоратор для защиты маршрутов
#UserMixin Готовый набор методов для класса пользователя.
#LoginManager Основной объект настройки библиотеки. 
#login_user Функция, которая “логинит” пользователя

fake = Faker()


app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this-in-production'
app.config['SESSION_PERMANENT'] = False
application = app


login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'


class User(UserMixin):
    def __init__(self, id, username, password_hash):
        self.id = id
        self.username = username
        self.password_hash = password_hash


users = {
    'user': User('1', 'user', generate_password_hash('qwerty'))
}


@login_manager.user_loader
def load_user(user_id):
    for user in users.values():
        if user.id == user_id:
            return user
    return None


@login_manager.unauthorized_handler
def unauthorized():
    flash('Для доступа к этой странице необходимо войти в систему.', 'danger')
    return redirect(url_for('login', next=request.url))


images_ids = [
    '7d4e9175-95ea-4c5f-8be5-92a6b708bb3c',
    '2d2ab7df-cdbc-48a8-a936-35bba702def5',
    '6e12f3de-d5fd-4ebb-855b-8cbc485278b7',
    'afc2cfe7-5cac-4b80-9b9a-d5c65ef0c728',
    'cab5b7f2-774e-4884-a200-0c0180fa777f',
]


def generate_comments(replies=True):
    comments = []
    for _ in range(random.randint(1, 3)):
        comment = {'author': fake.name(), 'text': fake.text()}
        if replies:
            comment['replies'] = generate_comments(replies=False)
        comments.append(comment)
    return comments


def generate_post(i):
    return {
        'title': 'Заголовок поста',
        'text': fake.paragraph(nb_sentences=100),
        'author': fake.name(),
        'date': fake.date_time_between(start_date='-2y', end_date='now'),
        'image_id': f'{images_ids[i]}.jpg',
        'comments': generate_comments(),
    }


posts_list = sorted(
    [generate_post(i) for i in range(5)],
    key=lambda post_item: post_item['date'],
    reverse=True,
)


@app.route('/')
def index():
    session.permanent = False
    visits = session.get('visits', 0)
    session['visits'] = visits + 1

    welcome_msg = None
    if current_user.is_authenticated:
        welcome_msg = f'Добро пожаловать, {current_user.username}!'

    return render_template(
        'index.html',
        visits=visits + 1,
        welcome_msg=welcome_msg,
    )


@app.route('/posts')
def posts():
    return render_template('posts.html', title='Посты', posts=posts_list)


@app.route('/posts/<int:index>')
def post(index):
    selected_post = posts_list[index]
    return render_template('post.html', title=selected_post['title'], post=selected_post)


@app.route('/about')
def about():
    return render_template('about.html', title='Об авторе')


@app.route('/request-info/url-params')
def request_url_params():
    return render_template(
        'request_url_params.html',
        title='Параметры URL',
        url_params=request.args,
    )


@app.route('/request-info/headers')
def request_headers():
    return render_template(
        'request_headers.html',
        title='Заголовки запроса',
        headers=request.headers,
    )


@app.route('/request-info/cookies')
def request_cookies():
    return render_template(
        'request_cookies.html',
        title='Cookie',
        cookies=request.cookies,
    )


@app.route('/login', methods=['GET', 'POST'])
def login():
    form_data = None
    next_page = request.args.get('next')

    if request.method == 'POST':
        username = request.form.get('username', '')
        password = request.form.get('password', '')
        remember = 'remember' in request.form
        form_data = {
            'username': username,
            'password': password,
            'remember': 'on' if remember else 'off',
        }

        if username in users and check_password_hash(users[username].password_hash, password):
            login_user(users[username], remember=remember)
            flash('Успешный вход в систему!', 'success')
            if not is_safe_redirect_url(next_page):
                next_page = url_for('index')
            return redirect(next_page)
        else:
            flash('Неверный логин или пароль!', 'danger')

    return render_template(
        'login.html',
        title='Авторизация',
        form_data=form_data,
        next_page=next_page,
    )


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Вы вышли из системы.', 'info')
    return redirect(url_for('index'))


@app.route('/phone', methods=['GET', 'POST'])
def phone():
    phone_input = ''
    formatted = None
    error = None

    if request.method == 'POST':
        phone_input = request.form.get('phone', '')
        formatted, error = validate_phone(phone_input)

    return render_template(
        'phone.html',
        title='Проверка номера телефона',
        phone_input=phone_input,
        formatted=formatted,
        error=error,
    )


@app.route('/counter')
def counter():
    visits = session.get('counter_visits', 0)
    session['counter_visits'] = visits + 1
    return render_template('counter.html', title='Счётчик посещений', visits=visits + 1)


@app.route('/secret')
@login_required
def secret():
    return render_template('secret.html', title='Секретная страница')


def validate_phone(phone):
    if re.search(r'[^\d\s()\-.+]', phone):
        return None, 'Недопустимый ввод. В номере телефона встречаются недопустимые символы.'

    digits = re.sub(r'\D', '', phone)
    stripped_phone = phone.strip()
    requires_eleven_digits = stripped_phone.startswith('+7') or stripped_phone.startswith('8')
    required_length = 11 if requires_eleven_digits else 10

    if len(digits) != required_length:
        return None, 'Недопустимый ввод. Неверное количество цифр.'

    if len(digits) == 10:
        digits = f'8{digits}'

    formatted = f'8-{digits[1:4]}-{digits[4:7]}-{digits[7:9]}-{digits[9:11]}'
    return formatted, None


def is_safe_redirect_url(target):
    if not target:
        return False

    current_url = urlparse(request.host_url)
    redirect_url = urlparse(urlparse(target).geturl())
    return redirect_url.scheme in ('http', 'https') and current_url.netloc == redirect_url.netloc


if __name__ == '__main__':
    app.run(debug=True)
