# Copyright © Devin B. Royal. All Rights Reserved.
"""Tests for Client Portal Platform (J1K-MS-CPP-004)"""
import sys, os, pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

@pytest.fixture
def app():
    import sys as _sys
    _sys.modules.pop('app', None)
    os.environ['DATABASE_URL'] = 'sqlite://'
    from app import create_app, db
    application = create_app(testing=True)
    with application.app_context(): db.create_all(); yield application; db.drop_all()

@pytest.fixture
def client(app): return app.test_client()

@pytest.fixture
def auth_client(app, client):
    from app import db, User
    with app.app_context(): u=User(username='admin',email='admin@test.com',role='admin'); u.set_password('pass123'); db.session.add(u); db.session.commit()
    client.post('/login', data={'username':'admin','password':'pass123'}); return client

def test_app_creates(app): assert app is not None
def test_db_init(app):
    from app import User
    with app.app_context(): assert User.query.count() == 0
def test_login_200(client, app):
    from app import db, User
    with app.app_context(): u=User(username='a',email='a@a.com',role='admin'); u.set_password('p'); db.session.add(u); db.session.commit()
    assert client.get('/login').status_code == 200
def test_setup_200(client): assert client.get('/setup').status_code == 200
def test_first_run_redirect(client):
    r=client.get('/', follow_redirects=False); assert r.status_code in (301,302) and b'setup' in r.headers.get('Location','').encode()
def test_create_admin(client, app):
    client.post('/setup', data={'username':'admin','email':'a@a.com','password':'p'}, follow_redirects=True)
    from app import User
    with app.app_context(): assert User.query.count() == 1
def test_authenticate(client, app):
    from app import db, User
    with app.app_context(): u=User(username='admin',email='admin@test.com',role='admin'); u.set_password('pass'); db.session.add(u); db.session.commit()
    assert client.post('/login', data={'username':'admin','password':'pass'}, follow_redirects=True).status_code == 200
def test_dashboard_requires_auth(client): assert client.get('/', follow_redirects=False).status_code in (301,302)
def test_add_client(auth_client, app):
    auth_client.post('/clients', data={'username':'client1','email':'c1@test.com','password':'pass'}, follow_redirects=True)
    from app import User
    with app.app_context(): assert User.query.filter_by(role='client').count() == 1
def test_create_project(auth_client, app):
    from app import db, User
    with app.app_context(): c=User(username='cl',email='cl@t.com',role='client'); c.set_password('p'); db.session.add(c); db.session.commit(); cid=c.id
    auth_client.post('/projects', data={'name':'Website','client_id':str(cid),'description':''}, follow_redirects=True)
    from app import Project
    with app.app_context(): assert Project.query.filter_by(name='Website').count() == 1
def test_create_invoice(auth_client, app):
    from app import db, User
    with app.app_context(): c=User(username='cl2',email='cl2@t.com',role='client'); c.set_password('p'); db.session.add(c); db.session.commit(); cid=c.id
    auth_client.post('/invoices', data={'client_id':str(cid),'amount':'500'}, follow_redirects=True)
    from app import Invoice
    with app.app_context(): assert Invoice.query.filter_by(client_id=cid).count() == 1
def test_send_message(auth_client, app):
    from app import db, User
    with app.app_context(): c=User(username='cl3',email='cl3@t.com',role='client'); c.set_password('p'); db.session.add(c); db.session.commit(); cid=c.id
    auth_client.post('/messages', data={'recipient_id':str(cid),'subject':'Hi','body':'Hello'}, follow_redirects=True)
    from app import Message
    with app.app_context(): assert Message.query.count() == 1
def test_invoice_default_unpaid(app):
    from app import db, Invoice
    with app.app_context(): inv=Invoice(amount=100.0); db.session.add(inv); db.session.commit(); assert inv.status=='unpaid'
def test_data_persists(app):
    from app import db, Project
    with app.app_context(): p=Project(name='P'); db.session.add(p); db.session.commit(); pid=p.id
    with app.app_context(): assert db.session.get(Project, pid).name == 'P'
# Copyright © Devin B. Royal. All Rights Reserved.
