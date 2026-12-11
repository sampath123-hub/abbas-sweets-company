"""Abbas Sweets Company - Flask backend (serves API + website)."""
import os, re, sqlite3, smtplib
from email.message import EmailMessage
from functools import wraps
from flask import Flask, request, jsonify, session, g
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE = os.path.dirname(os.path.abspath(__file__))
FRONT = os.path.abspath(os.path.join(BASE, '..', 'frontend'))
UPLOADS = os.path.join(FRONT, 'uploads'); os.makedirs(UPLOADS, exist_ok=True)
DB = os.path.join(BASE, 'abbas_sweets.db')
if os.path.exists(os.path.join(BASE, '.env')):          # tiny .env loader
    for line in open(os.path.join(BASE, '.env'), encoding='utf-8'):
        if '=' in line and not line.startswith('#'):
            k, v = line.strip().split('=', 1); os.environ.setdefault(k, v)

app = Flask(__name__, static_folder=FRONT, static_url_path='')
app.secret_key = os.environ.get('SECRET_KEY') or os.urandom(24)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', MAX_CONTENT_LENGTH=3*1024*1024)

SCHEMA = """
CREATE TABLE IF NOT EXISTS admin(id INTEGER PRIMARY KEY, username TEXT UNIQUE, password_hash TEXT);
CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, name TEXT NOT NULL, description TEXT DEFAULT '', price REAL, unit TEXT DEFAULT '', category TEXT DEFAULT 'Sweets', image TEXT DEFAULT '', available INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY, name TEXT, phone TEXT, address TEXT);
CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, customer_id INTEGER REFERENCES customers(id), total REAL, status TEXT DEFAULT 'Pending', payment TEXT, notes TEXT DEFAULT '', created_at TEXT DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS order_items(id INTEGER PRIMARY KEY, order_id INTEGER REFERENCES orders(id) ON DELETE CASCADE, product_id INTEGER, name TEXT, price REAL, qty INTEGER);
CREATE TABLE IF NOT EXISTS chatbot_enquiries(id INTEGER PRIMARY KEY, name TEXT, phone TEXT, message TEXT, category TEXT, status TEXT DEFAULT 'New', created_at TEXT DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS business_settings(key TEXT PRIMARY KEY, value TEXT);
"""
DEFAULTS = {'business_name': 'Abbas Sweets Company', 'owner_name': 'Syed Pasha', 'owner_email': 'sampathgoud12560@gmail.com',
            'phone': '9963132895', 'whatsapp': '919963132895', 'timings': '', 'location': '', 'facebook': '', 'instagram': '',
            'about': 'Abbas Sweets Company makes Mysorepak, Mixture and Ghat Mixture.', 'payment_options': 'Cash on Delivery,Pay at Store'}
STATUSES = ['Pending', 'Confirmed', 'Preparing', 'Ready', 'Delivered', 'Cancelled']

def init():
    c = sqlite3.connect(DB); c.executescript(SCHEMA)
    for k, v in DEFAULTS.items(): c.execute('INSERT OR IGNORE INTO business_settings VALUES(?,?)', (k, v))
    if not c.execute("SELECT 1 FROM business_settings WHERE key='seeded'").fetchone():
        for n, d, cat in [('Mysorepak', 'Traditional Indian sweet.', 'Sweets'), ('Mixture', 'Crunchy savoury snack mix.', 'Snacks'), ('Ghat Mixture', 'Savoury snack mix.', 'Snacks')]:
            c.execute('INSERT INTO products(name,description,category) VALUES(?,?,?)', (n, d, cat))   # price left empty on purpose
        c.execute("INSERT INTO business_settings VALUES('seeded','1')")
    u, p = os.environ.get('ADMIN_USERNAME'), os.environ.get('ADMIN_PASSWORD')
    if u and p and not c.execute('SELECT 1 FROM admin').fetchone():
        c.execute('INSERT INTO admin(username,password_hash) VALUES(?,?)', (u, generate_password_hash(p)))
    c.commit(); c.close()

def db():
    if 'db' not in g:
        g.db = sqlite3.connect(DB); g.db.row_factory = sqlite3.Row; g.db.execute('PRAGMA foreign_keys=ON')
    return g.db
@app.teardown_appcontext
def _close(e):
    d = g.pop('db', None)
    if d: d.close()
def q(sql, a=(), one=False):
    rows = [dict(r) for r in db().execute(sql, a).fetchall()]
    return (rows[0] if rows else None) if one else rows
def run(sql, a=()):
    cur = db().execute(sql, a); db().commit(); return cur.lastrowid
def settings(): return {r['key']: r['value'] for r in q('SELECT * FROM business_settings') if r['key'] != 'seeded'}
def err(m, c=400): return jsonify(error=m), c
def admin_only(f):
    @wraps(f)
    def w(*a, **k):
        if not session.get('admin'): return err('Please log in as the owner.', 401)
        return f(*a, **k)
    return w
def notify(subject, body):
    """Optional email alert. Credentials come only from environment variables."""
    h, u, p = os.environ.get('SMTP_HOST'), os.environ.get('SMTP_USER'), os.environ.get('SMTP_PASSWORD')
    if not (h and u and p): return
    try:
        m = EmailMessage(); m['Subject'], m['From'], m['To'] = subject, u, settings().get('owner_email') or u; m.set_content(body)
        with smtplib.SMTP(h, int(os.environ.get('SMTP_PORT', 587)), timeout=10) as s: s.starttls(); s.login(u, p); s.send_message(m)
    except Exception as e: print('Email failed:', e)

@app.get('/')
def home(): return app.send_static_file('index.html')
@app.get('/admin')
def admin_page(): return app.send_static_file('admin.html')

# ---------- public API ----------
@app.get('/api/settings')
def get_settings(): return jsonify(settings())
@app.get('/api/products')
def get_products(): return jsonify(q('SELECT * FROM products ORDER BY id'))

@app.post('/api/orders')
def new_order():
    d = request.get_json(silent=True) or {}
    name, addr = (d.get('name') or '').strip()[:80], (d.get('address') or '').strip()[:300]
    phone = re.sub(r'\D', '', d.get('phone') or '')[-10:]
    if len(name) < 2: return err('Please enter your name.')
    if not re.fullmatch(r'\d{10}', phone): return err('Enter a valid 10-digit mobile number.')
    if len(addr) < 5: return err('Please enter your delivery address.')
    if d.get('payment') not in settings()['payment_options'].split(','): return err('Choose a payment option.')
    items, total = [], 0
    for it in d.get('items') or []:
        p = q('SELECT * FROM products WHERE id=?', (it.get('id'),), one=True)
        try: n = int(it.get('qty'))
        except (TypeError, ValueError): n = 0
        if not p or not p['available'] or p['price'] is None or not 1 <= n <= 100: return err('An item in your cart is not available to order.')
        items.append((p, n)); total += p['price'] * n
    if not items: return err('Your cart is empty.')
    cid = run('INSERT INTO customers(name,phone,address) VALUES(?,?,?)', (name, phone, addr))
    oid = run('INSERT INTO orders(customer_id,total,payment,notes) VALUES(?,?,?,?)', (cid, total, d['payment'], (d.get('notes') or '')[:300]))
    for p, n in items: run('INSERT INTO order_items(order_id,product_id,name,price,qty) VALUES(?,?,?,?,?)', (oid, p['id'], p['name'], p['price'], n))
    notify(f'New order #{oid}', f'{name} ({phone})\n{addr}\nTotal: Rs {total:g}\n' + '\n'.join(f'{p["name"]} x {n}' for p, n in items))
    return jsonify(order_id=oid, total=total)

@app.post('/api/enquiries')
def new_enquiry():
    d = request.get_json(silent=True) or {}
    name, msg = (d.get('name') or '').strip()[:80], (d.get('message') or '').strip()[:500]
    phone = re.sub(r'\D', '', d.get('phone') or '')[-10:]
    if len(name) < 2 or not re.fullmatch(r'\d{10}', phone) or len(msg) < 3: return err('Please enter your name, a 10-digit mobile number and a message.')
    cat = (d.get('category') or 'General')[:40]
    run('INSERT INTO chatbot_enquiries(name,phone,message,category) VALUES(?,?,?,?)', (name, phone, msg, cat))
    notify('New customer enquiry', f'{name} ({phone}) [{cat}]\n{msg}')
    return jsonify(ok=True)

@app.post('/api/chat')
def chat():
    m = ((request.get_json(silent=True) or {}).get('message') or '').lower()
    s, ps = settings(), q('SELECT * FROM products ORDER BY id')
    price = lambda p: None if p['price'] is None else f"₹{p['price']:g}" + (f" per {p['unit']}" if p['unit'] else '')
    hit = next((p for p in sorted(ps, key=lambda p: -len(p['name'])) if p['name'].lower() in m), None)
    has = lambda *w: any(x in m for x in w)
    owner = f"Please contact {s['owner_name']} at {s['phone']}."
    acts = []
    if has('price', 'cost', 'rate', 'how much'):
        if hit:
            r = f"{hit['name']} costs {price(hit)}. Would you like to place an order?" if price(hit) else f"The price of {hit['name']} is not available yet. {owner}"; acts = ['order']
        else:
            r = 'Our prices: ' + '; '.join(f"{p['name']}: {price(p) or 'not set yet'}" for p in ps) if ps else f'The menu is not available right now. {owner}'
    elif has('time', 'timing', 'open', 'close', 'hours'):
        r = f"Our shop timings are {s['timings']}." if s['timings'] else f'Timings are not available yet. {owner}'
    elif has('where', 'location', 'address', 'shop'):
        r = f"Our shop is located at {s['location']}." if s['location'] else f'The shop address is not available yet. {owner}'
    elif has('contact', 'phone', 'call', 'number', 'owner', 'syed'):
        r = f"You can contact {s['owner_name']} at {s['phone']}."; acts = ['contact']
    elif has('how', 'order', 'buy', 'place'):
        r = "To order: tap Add to Cart on a product, open your cart, fill in your name, mobile number and address, then confirm. You'll get an order ID."; acts = ['order']
    elif hit and has('available', 'stock', 'have'):
        r = f"{hit['name']} is {'available' if hit['available'] else 'currently unavailable'}."
    elif has('available', 'sweet', 'menu', 'product', 'offer', 'what', 'items'):
        av = [p['name'] for p in ps if p['available']]
        r = f"Welcome to {s['business_name']}! We currently offer " + ', '.join(av) + '.' if av else f'No products are listed right now. {owner}'
    elif has('company', 'name', 'about'):
        r = f"We are {s['business_name']}, owned by {s['owner_name']}."
    elif has('hi', 'hello', 'hey', 'namaste'):
        r = f"Hello! Welcome to {s['business_name']}. How can I help you?"
    else:
        r = f"I'm not sure about that. You can leave an enquiry and {s['owner_name']} will get back to you."; acts = ['enquiry']
    return jsonify(reply=r, actions=acts, quick=['Available sweets', 'Prices', 'Timings', 'Location', 'How to order'])

# ---------- admin API ----------
@app.post('/api/admin/login')
def login():
    d = request.get_json(silent=True) or {}
    a = q('SELECT * FROM admin WHERE username=?', (d.get('username') or '',), one=True)
    if not a or not check_password_hash(a['password_hash'], d.get('password') or ''): return err('Wrong username or password.', 401)
    session.clear(); session['admin'] = True; return jsonify(ok=True)
@app.post('/api/admin/logout')
def logout(): session.clear(); return jsonify(ok=True)
@app.get('/api/admin/me')
def me(): return jsonify(admin=bool(session.get('admin')))

@app.get('/api/admin/stats')
@admin_only
def stats():
    n = lambda sql: q(sql, one=True)['c']
    return jsonify(orders=n('SELECT COUNT(*) c FROM orders'), pending=n("SELECT COUNT(*) c FROM orders WHERE status='Pending'"),
                   completed=n("SELECT COUNT(*) c FROM orders WHERE status='Delivered'"), enquiries=n('SELECT COUNT(*) c FROM chatbot_enquiries'),
                   unread=n("SELECT COUNT(*) c FROM chatbot_enquiries WHERE status='New'"))

@app.route('/api/admin/products', methods=['POST'])
@app.route('/api/admin/products/<int:pid>', methods=['PUT', 'DELETE'])
@admin_only
def products(pid=None):
    if request.method == 'DELETE': run('DELETE FROM products WHERE id=?', (pid,)); return jsonify(ok=True)
    f = request.form; name = (f.get('name') or '').strip()
    if not name: return err('Product name is required.')
    try: price = float(f['price']) if f.get('price', '').strip() else None
    except ValueError: return err('Price must be a number.')
    if price is not None and price < 0: return err('Price cannot be negative.')
    img = request.files.get('image'); fname = None
    if img and img.filename:
        ext = os.path.splitext(img.filename)[1].lower()
        if ext not in ('.jpg', '.jpeg', '.png', '.webp', '.gif'): return err('Image must be JPG, PNG, WEBP or GIF.')
        fname = os.urandom(6).hex() + '_' + secure_filename(img.filename); img.save(os.path.join(UPLOADS, fname)); fname = 'uploads/' + fname
    v = [name[:80], f.get('description', '')[:300], price, f.get('unit', '')[:40], f.get('category', 'Sweets')[:40] or 'Sweets', 1 if f.get('available') == '1' else 0]
    if pid is None: run('INSERT INTO products(name,description,price,unit,category,available,image) VALUES(?,?,?,?,?,?,?)', v + [fname or ''])
    else:
        run('UPDATE products SET name=?,description=?,price=?,unit=?,category=?,available=? WHERE id=?', v + [pid])
        if fname: run('UPDATE products SET image=? WHERE id=?', (fname, pid))
    return jsonify(ok=True)

@app.get('/api/admin/orders')
@admin_only
def orders():
    rows = q('SELECT o.*,c.name,c.phone,c.address FROM orders o JOIN customers c ON c.id=o.customer_id ORDER BY o.id DESC')
    for o in rows: o['items'] = q('SELECT name,price,qty FROM order_items WHERE order_id=?', (o['id'],))
    return jsonify(rows)
@app.put('/api/admin/orders/<int:oid>')
@admin_only
def set_order(oid):
    st = (request.get_json(silent=True) or {}).get('status')
    if st not in STATUSES: return err('Invalid status.')
    run('UPDATE orders SET status=? WHERE id=?', (st, oid)); return jsonify(ok=True)

@app.get('/api/admin/enquiries')
@admin_only
def enquiries(): return jsonify(q('SELECT * FROM chatbot_enquiries ORDER BY id DESC'))
@app.put('/api/admin/enquiries/<int:eid>')
@admin_only
def set_enquiry(eid):
    st = (request.get_json(silent=True) or {}).get('status')
    if st not in ('New', 'Read', 'Resolved'): return err('Invalid status.')
    run('UPDATE chatbot_enquiries SET status=? WHERE id=?', (st, eid)); return jsonify(ok=True)

@app.put('/api/admin/settings')
@admin_only
def put_settings():
    for k, v in (request.get_json(silent=True) or {}).items():
        if k in DEFAULTS: run('INSERT OR REPLACE INTO business_settings VALUES(?,?)', (k, str(v).strip()[:500]))
    return jsonify(ok=True)

init()
if __name__ == '__main__': app.run(debug=False, port=5000)
