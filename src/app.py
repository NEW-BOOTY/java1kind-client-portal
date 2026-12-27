# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""JAVA1KIND™ Client Portal Platform | J1K-MS-CPP-004 | v1.0.0"""
import os, secrets
from pathlib import Path
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date

DATA_DIR = Path(os.environ.get('DATA_DIR', Path.home() / '.java1kind' / 'J1K-MS-CPP-004'))
DATA_DIR.mkdir(parents=True, exist_ok=True)
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', secrets.token_hex(32))
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', f'sqlite:///{DATA_DIR}/app.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['BRAND_NAME'] = os.environ.get('BRAND_NAME', 'Client Portal')
db = SQLAlchemy(app); login_manager = LoginManager(app); login_manager.login_view = 'login'

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), default='user')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    def set_password(self, p): self.password_hash = generate_password_hash(p)
    def check_password(self, p): return check_password_hash(self.password_hash, p)


class Project(db.Model):
    __tablename__ = 'projects'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    client_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    status = db.Column(db.String(30), default='active')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Message(db.Model):
    __tablename__ = 'messages'
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    recipient_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    subject = db.Column(db.String(200))
    body = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Invoice(db.Model):
    __tablename__ = 'invoices'
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'))
    client_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='unpaid')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


@login_manager.user_loader
def load_user(uid): return db.session.get(User, int(uid))
def first_run(): return User.query.count() == 0

@app.before_request
def check_setup():
    if request.endpoint in ('setup','static'): return
    if first_run(): return redirect(url_for('setup'))

@app.route('/setup', methods=['GET','POST'])
def setup():
    if not first_run(): return redirect(url_for('dashboard'))
    if request.method == 'POST':
        u,e,p = request.form.get('username','').strip(), request.form.get('email','').strip(), request.form.get('password','')
        if not (u and e and p): flash('All fields required.','error'); return render_template('setup.html', brand=app.config['BRAND_NAME'])
        user=User(username=u,email=e,role='admin'); user.set_password(p); db.session.add(user); db.session.commit()
        flash('Admin created.','success'); return redirect(url_for('login'))
    return render_template('setup.html', brand=app.config['BRAND_NAME'])

@app.route('/login', methods=['GET','POST'])
def login():
    if current_user.is_authenticated: return redirect(url_for('dashboard'))
    if request.method == 'POST':
        user=User.query.filter_by(username=request.form.get('username','').strip()).first()
        if user and user.check_password(request.form.get('password','')): login_user(user); return redirect(url_for('dashboard'))
        flash('Invalid credentials.','error')
    return render_template('login.html', brand=app.config['BRAND_NAME'])

@app.route('/logout')
@login_required
def logout(): logout_user(); return redirect(url_for('login'))


@app.route('/')
@login_required
def dashboard():
    if current_user.role == 'admin':
        stats = dict(clients=User.query.filter_by(role='client').count(), projects=Project.query.count(),
                     active=Project.query.filter_by(status='active').count(),
                     invoices=Invoice.query.count(), unpaid=Invoice.query.filter_by(status='unpaid').count(),
                     unread=Message.query.filter_by(recipient_id=current_user.id, is_read=False).count())
    else:
        stats = dict(clients=0, projects=Project.query.filter_by(client_id=current_user.id).count(),
                     active=Project.query.filter_by(client_id=current_user.id, status='active').count(),
                     invoices=Invoice.query.filter_by(client_id=current_user.id).count(),
                     unpaid=Invoice.query.filter_by(client_id=current_user.id, status='unpaid').count(),
                     unread=Message.query.filter_by(recipient_id=current_user.id, is_read=False).count())
    return render_template('dashboard.html', brand=app.config['BRAND_NAME'], stats=stats)

@app.route('/clients', methods=['GET','POST'])
@login_required
def clients():
    if current_user.role != 'admin': flash('Admin only.','error'); return redirect(url_for('dashboard'))
    if request.method == 'POST':
        u,e = request.form.get('username','').strip(), request.form.get('email','').strip()
        pw = request.form.get('password','')
        if u and e and not pw:
            flash('A password is required for the new client.','error')
        elif u and e:
            c=User(username=u,email=e,role='client'); c.set_password(pw)
            db.session.add(c); db.session.commit(); flash('Client added.','success')
    return render_template('clients.html', brand=app.config['BRAND_NAME'], clients=User.query.filter_by(role='client').all())

@app.route('/projects', methods=['GET','POST'])
@login_required
def projects():
    if request.method == 'POST' and current_user.role == 'admin':
        n, cid = request.form.get('name','').strip(), request.form.get('client_id')
        if n and cid:
            db.session.add(Project(name=n, description=request.form.get('description',''), client_id=int(cid)))
            db.session.commit(); flash('Project created.','success')
    ps = Project.query.all() if current_user.role=='admin' else Project.query.filter_by(client_id=current_user.id).all()
    return render_template('projects.html', brand=app.config['BRAND_NAME'], projects=ps,
                           client_list=User.query.filter_by(role='client').all())

@app.route('/invoices', methods=['GET','POST'])
@login_required
def invoices():
    if request.method == 'POST' and current_user.role == 'admin':
        cid, amt = request.form.get('client_id'), request.form.get('amount','0')
        if cid and amt:
            db.session.add(Invoice(client_id=int(cid), amount=float(amt))); db.session.commit(); flash('Invoice created.','success')
    inv = Invoice.query.all() if current_user.role=='admin' else Invoice.query.filter_by(client_id=current_user.id).all()
    return render_template('invoices.html', brand=app.config['BRAND_NAME'], invoices=inv,
                           client_list=User.query.filter_by(role='client').all())

@app.route('/messages', methods=['GET','POST'])
@login_required
def messages():
    if request.method == 'POST':
        rid, body = request.form.get('recipient_id'), request.form.get('body','').strip()
        if rid and body:
            db.session.add(Message(sender_id=current_user.id, recipient_id=int(rid),
                                   subject=request.form.get('subject',''), body=body))
            db.session.commit(); flash('Message sent.','success')
    inbox = Message.query.filter_by(recipient_id=current_user.id).order_by(Message.created_at.desc()).all()
    return render_template('messages.html', brand=app.config['BRAND_NAME'], messages=inbox,
                           users=User.query.filter(User.id != current_user.id).all())


def create_app(testing=False):
    if testing: app.config.update(TESTING=True, SQLALCHEMY_DATABASE_URI='sqlite:///:memory:', WTF_CSRF_ENABLED=False)
    with app.app_context(): db.create_all()
    return app

if __name__ == '__main__':
    with app.app_context(): db.create_all()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT',5104)), debug=False)
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
