import sqlite3
from flask import Flask, render_template, url_for, flash, redirect, request
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField
from wtforms.validators import DataRequired, Length, EqualTo, ValidationError
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, UserMixin, login_user, logout_user, current_user, login_required

app = Flask(__name__)
app.config['SECRET_KEY'] = 'a_very_secret_key' # In production, use a real secret key
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

DATABASE = 'tasks.db'

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

class User(UserMixin):
    def __init__(self, id, username, password):
        self.id = id
        self.username = username
        self.password = password

    @staticmethod
    def get(user_id):
        conn = get_db()
        user_data = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
        conn.close()
        if user_data:
            return User(user_data['id'], user_data['username'], user_data['password'])
        return None

    @staticmethod
    def find_by_username(username):
        conn = get_db()
        user_data = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        conn.close()
        if user_data:
            return User(user_data['id'], user_data['username'], user_data['password'])
        return None

@login_manager.user_loader
def load_user(user_id):
    return User.get(user_id)

class RegistrationForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=2, max=20)])
    password = PasswordField('Password', validators=[DataRequired()])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Sign Up')

    def validate_username(self, username):
        if User.find_by_username(username.data):
            raise ValidationError('That username is taken. Please choose a different one.')

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=2, max=20)])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('home'))
    form = RegistrationForm()
    if form.validate_on_submit():
        hashed_password = bcrypt.generate_password_hash(form.password.data).decode('utf-8')
        conn = get_db()
        conn.execute('INSERT INTO users (username, password) VALUES (?, ?)', (form.username.data, hashed_password))
        conn.commit()
        conn.close()
        flash('Your account has been created! You are now able to log in', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', title='Register', form=form)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('home'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.find_by_username(form.username.data)
        if user and bcrypt.check_password_hash(user.password, form.password.data):
            login_user(user)
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('home'))
        else:
            flash('Login Unsuccessful. Please check username and password', 'danger')
    return render_template('login.html', title='Login', form=form)

@app.route("/logout")
def logout():
    logout_user()
    return redirect(url_for('login'))

from wtforms import TextAreaField
from wtforms.fields import DateField
from datetime import datetime, timedelta

class TaskForm(FlaskForm):
    title = StringField('Title', validators=[DataRequired()])
    notes = TextAreaField('Notes')
    start_date = DateField('Start Date', format='%Y-%m-%d', validators=[DataRequired()])
    end_date = DateField('End Date', format='%Y-%m-%d', validators=[DataRequired()])
    submit = SubmitField('Add Task')

@app.route("/")
@app.route("/home")
@login_required
def home():
    conn = get_db()
    active_tasks = conn.execute('SELECT * FROM tasks WHERE user_id = ? AND status = ? ORDER BY priority', (current_user.id, 'active')).fetchall()
    completed_tasks = conn.execute('SELECT * FROM tasks WHERE user_id = ? AND status = ? ORDER BY completed_date DESC', (current_user.id, 'completed')).fetchall()
    conn.close()
    return render_template('index.html', active_tasks=active_tasks, completed_tasks=completed_tasks, title='Home', form=TaskForm())

@app.route("/add_task", methods=['POST'])
@login_required
def add_task():
    form = TaskForm()
    if form.validate_on_submit():
        conn = get_db()
        # Get the highest priority for the user's tasks and add 1
        priority = conn.execute('SELECT MAX(priority) FROM tasks WHERE user_id = ?', (current_user.id,)).fetchone()[0]
        if priority is None:
            priority = 1
        else:
            priority += 1

        conn.execute('INSERT INTO tasks (user_id, title, notes, start_date, end_date, priority, status) VALUES (?, ?, ?, ?, ?, ?, ?)',
                     (current_user.id, form.title.data, form.notes.data, form.start_date.data, form.end_date.data, priority, 'active'))
        conn.commit()
        conn.close()
        flash('Task has been created!', 'success')
    return redirect(url_for('home'))

@app.route("/update_task/<int:task_id>", methods=['POST'])
@login_required
def update_task(task_id):
    notes = request.form.get('notes')
    extend_days = request.form.get('extend_days')

    if notes is not None:
        conn = get_db()
        conn.execute('UPDATE tasks SET notes = ? WHERE id = ? AND user_id = ?',
                     (notes, task_id, current_user.id))
        conn.commit()
        conn.close()
        flash('Task notes have been updated!', 'success')

    if extend_days:
        try:
            days_to_extend = int(extend_days)
            conn = get_db()
            task = conn.execute('SELECT end_date FROM tasks WHERE id = ? AND user_id = ?', (task_id, current_user.id)).fetchone()
            if task:
                current_end_date = datetime.strptime(task['end_date'], '%Y-%m-%d')
                new_end_date = current_end_date + timedelta(days=days_to_extend)
                conn.execute('UPDATE tasks SET end_date = ? WHERE id = ? AND user_id = ?',
                             (new_end_date.strftime('%Y-%m-%d'), task_id, current_user.id))
                conn.commit()
                flash(f'Task has been extended by {days_to_extend} days!', 'success')
            conn.close()
        except (ValueError, TypeError):
            flash('Invalid number of days.', 'danger')

    return redirect(url_for('home'))

@app.route("/delete_task/<int:task_id>", methods=['POST'])
@login_required
def delete_task(task_id):
    conn = get_db()
    conn.execute('DELETE FROM tasks WHERE id = ? AND user_id = ?', (task_id, current_user.id))
    conn.commit()
    conn.close()
    flash('Task has been deleted!', 'success')
    return redirect(url_for('home'))

@app.route("/update_task_priority", methods=['POST'])
@login_required
def update_task_priority():
    task_ids = request.json.get('task_ids')
    if task_ids:
        conn = get_db()
        for index, task_id in enumerate(task_ids):
            conn.execute('UPDATE tasks SET priority = ? WHERE id = ? AND user_id = ?',
                         (index + 1, task_id, current_user.id))
        conn.commit()
        conn.close()
        return '', 204 # No Content
    return 'Invalid request', 400

@app.route("/update_task_status/<int:task_id>", methods=['POST'])
@login_required
def update_task_status(task_id):
    status = request.form.get('status')
    if status == 'completed':
        completion_date = datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
        conn = get_db()
        conn.execute('UPDATE tasks SET status = ?, completed_date = ? WHERE id = ? AND user_id = ?',
                     (status, completion_date, task_id, current_user.id))
        conn.commit()
        conn.close()
        flash('Task marked as complete!', 'success')
    return redirect(url_for('home'))

@app.route("/archive_tasks", methods=['POST'])
@login_required
def archive_tasks():
    conn = get_db()
    # Archive tasks that were completed more than 30 days ago
    # This is a simplified example. A more robust solution would use a proper date/time library
    # and potentially a background job scheduler.
    thirty_days_ago = (datetime.utcnow() - timedelta(days=30)).strftime('%Y-%m-%d %H:%M:%S')
    conn.execute("UPDATE tasks SET status = 'archived' WHERE status = 'completed' AND completed_date < ? AND user_id = ?",
                 (thirty_days_ago, current_user.id))
    conn.commit()
    conn.close()
    flash('Old completed tasks have been archived.', 'success')
    return redirect(url_for('home'))

@app.route("/reopen_task/<int:task_id>", methods=['POST'])
@login_required
def reopen_task(task_id):
    conn = get_db()
    conn.execute("UPDATE tasks SET status = 'active', completed_date = NULL WHERE id = ? AND user_id = ?",
                 (task_id, current_user.id))
    conn.commit()
    conn.close()
    flash('Task has been reopened.', 'success')
    return redirect(request.referrer or url_for('home'))

@app.route("/search")
@login_required
def search():
    query = request.args.get('query')
    if not query:
        return redirect(url_for('home'))

    conn = get_db()
    search_results = conn.execute("SELECT * FROM tasks WHERE user_id = ? AND (title LIKE ? OR notes LIKE ?)",
                                  (current_user.id, f'%{query}%', f'%{query}%')).fetchall()
    conn.close()

    return render_template('search_results.html', tasks=search_results, query=query)

if __name__ == '__main__':
    app.run(debug=True)
