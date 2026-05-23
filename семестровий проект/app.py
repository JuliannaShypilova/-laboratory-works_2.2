import sqlite3
import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

class Category: #Клас, що представляє категорію товарів
    def __init__(self, name, cat_id=None):
        self.id = cat_id
        self.name = name
        self.products = [] 

class Product: #Клас, що представляє конк,ретний вид товару
    def __init__(self, name, category, prod_id=None):
        self.id = prod_id
        self.name = name
        self.category = category
        self.batches = []

class Batch: #Клас, що представляє конкретну партію товару та місце її зберігання на складі
    def __init__(self, product, quantity, building, section, shelf, batch_id=None):
        self.id = batch_id
        self.product = product
        self.quantity = quantity
        self.building = building
        self.section = section
        self.shelf = shelf

class WarehouseDBIO: #Клас для управління підключенням до БД SQLite та виконання CRUD операцій
    def __init__(self, db_name="warehouse.db"):
        self.db_name = db_name
        self._init_tables()

    def _init_tables(self): #Створення структури таблиць із FOREIGN KEY зв'язками
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute("""
                       CREATE TABLE IF NOT EXISTS category
                       (
                           id
                           INTEGER
                           PRIMARY
                           KEY
                           AUTOINCREMENT,
                           name
                           TEXT
                           UNIQUE
                           NOT
                           NULL
                       )
                       """)
        cursor.execute("""
                       CREATE TABLE IF NOT EXISTS product
                       (
                           id
                           INTEGER
                           PRIMARY
                           KEY
                           AUTOINCREMENT,
                           name
                           TEXT
                           UNIQUE
                           NOT
                           NULL,
                           category_id
                           INTEGER,
                           FOREIGN
                           KEY
                       (
                           category_id
                       ) REFERENCES category
                       (
                           id
                       )
                           )
                       """)
        cursor.execute("""
                       CREATE TABLE IF NOT EXISTS batch
                       (
                           id
                           INTEGER
                           PRIMARY
                           KEY
                           AUTOINCREMENT,
                           product_id
                           INTEGER,
                           quantity
                           TEXT
                           NOT
                           NULL,
                           building
                           TEXT
                           NOT
                           NULL,
                           section
                           TEXT
                           NOT
                           NULL,
                           shelf
                           TEXT
                           NOT
                           NULL,
                           FOREIGN
                           KEY
                       (
                           product_id
                       ) REFERENCES product
                       (
                           id
                       )
                           )
                       """)
        conn.commit()
        conn.close()

    def read_warehouse(self, search_cat="", search_name=""): #Каскадне читання складських залишків з ігноруванням регістру
        categories = []
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()

        cursor.execute("SELECT id, name FROM category")
        cat_list = cursor.fetchall()

        for c_id, c_name in cat_list:
            if search_cat and search_cat.lower() not in c_name.lower():
                continue

            category = Category(c_name, c_id)
            cursor.execute("SELECT id, name FROM product WHERE category_id=?", (c_id,))
            prod_list = cursor.fetchall()

            for p_id, p_name in prod_list:
                if search_name and search_name.lower() not in p_name.lower():
                    continue

                product = Product(p_name, category, p_id)
                cursor.execute("SELECT id, quantity, building, section, shelf FROM batch WHERE product_id=?", (p_id,))
                batch_list = cursor.fetchall()

                for b_id, qty, bld, sec, shf in batch_list:
                    product.batches.append(Batch(product, qty, bld, sec, shf, b_id))

                if product.batches:
                    category.products.append(product)

            if category.products:
                categories.append(category)

        conn.close()
        return categories

    def write_new_batch(self, p_name, c_name, quantity, building, section, shelf):
        #Приймання нової партії товару на склад
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM category WHERE name=?", (c_name,))
        res_cat = cursor.fetchone()
        if res_cat:
            category_id = res_cat[0]
        else:
            cursor.execute("INSERT INTO category (name) VALUES (?)", (c_name,))
            category_id = cursor.lastrowid

        cursor.execute("SELECT id FROM product WHERE name=?", (p_name,))
        res_prod = cursor.fetchone()
        if res_prod:
            product_id = res_prod[0]
        else:
            cursor.execute("INSERT INTO product (name, category_id) VALUES (?, ?)", (p_name, category_id))
            product_id = cursor.lastrowid

        cursor.execute("""INSERT INTO batch (product_id, quantity, building, section, shelf)
                          VALUES (?, ?, ?, ?, ?)""", (product_id, quantity, building, section, shelf))
        conn.commit()
        conn.close()

    def release_batch_completely(self, batch_id): #Реалізує відпуск товару зі складу
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute("UPDATE batch SET quantity=? WHERE id=?", ("Відпущено (0 кг/шт)", batch_id))
        conn.commit()
        conn.close()
        return True, "Успішно відпущено"

    def get_batch_info(self, batch_id):
        #Отримання інформації про конкретну партію разом із місцем зберігання"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute("""
                       SELECT p.name, b.quantity, b.building, b.section, b.shelf
                       FROM batch b
                                JOIN product p ON b.product_id = p.id
                       WHERE b.id = ?
                       """, (batch_id,))
        res = cursor.fetchone()
        conn.close()
        return res

def generate_rtf_invoice(product_name, quantity, batch_id, building="-", section="-", shelf="-"):
    #Генерує офіційний документ за табличним шаблоном накладної у форматі RTF
    rtf_header = r"{\rtf1\ansi\ansicpg1251\deff0{\fonttbl{\f0\fswiss\fcharset204 Arial;}}\f0\fs24 "

    def to_rtf_cyr(text):
        return "".join(f"\\'{hex(b)[2:]}" for b in text.encode('cp1251', errors='ignore'))

    current_time = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
    display_quantity = quantity
    if "Відпущено" in quantity:
        display_quantity = to_rtf_cyr("Вся партія (повний обсяг)")
    else:
        display_quantity = to_rtf_cyr(quantity)

    title = r"\b\fs36\qc " + to_rtf_cyr("ВИДАТКОВА НАКЛАДНА № ") + f"{batch_id}" + r"\b0\fs24\par"
    date_line = r"\qc " + to_rtf_cyr("від ") + f"{current_time}\\par\\par\\par "

    table_header = (
        r"\trowd\trgaph108\trleft200\clbrdrl\brdrs\brdrw10\clbrdrt\brdrs\brdrw10\clbrdrr\brdrs\brdrw10\clbrdrb\brdrs\brdrw10\cellx2000"
        r"\clbrdrl\brdrs\brdrw10\clbrdrt\brdrs\brdrw10\clbrdrr\brdrs\brdrw10\clbrdrb\brdrs\brdrw10\cellx4500"
        r"\clbrdrl\brdrs\brdrw10\clbrdrt\brdrs\brdrw10\clbrdrr\brdrs\brdrw10\clbrdrb\brdrs\brdrw10\cellx7000"
        r"\clbrdrl\brdrs\brdrw10\clbrdrt\brdrs\brdrw10\clbrdrr\brdrs\brdrw10\clbrdrb\brdrs\brdrw10\cellx10000"
        r"\b " + to_rtf_cyr("№ Партії") + r"\cell " +
        to_rtf_cyr("Товар") + r"\cell " +
        to_rtf_cyr("Кількість") + r"\cell " +
        to_rtf_cyr("Місце вилучення зі складу") + r"\cell\b0\row "
    )

    table_data = (
            r"\trowd\trgaph108\trleft200\clbrdrl\brdrs\brdrw10\clbrdrt\brdrs\brdrw10\clbrdrr\brdrs\brdrw10\clbrdrb\brdrs\brdrw10\cellx2000"
            r"\clbrdrl\brdrs\brdrw10\clbrdrt\brdrs\brdrw10\clbrdrr\brdrs\brdrw10\clbrdrb\brdrs\brdrw10\cellx4500"
            r"\clbrdrl\brdrs\brdrw10\clbrdrt\brdrs\brdrw10\clbrdrr\brdrs\brdrw10\clbrdrb\brdrs\brdrw10\cellx7000"
            r"\clbrdrl\brdrs\brdrw10\clbrdrt\brdrs\brdrw10\clbrdrr\brdrs\brdrw10\clbrdrb\brdrs\brdrw10\cellx10000"
            + to_rtf_cyr(f"{batch_id}") + r"\cell "
            + to_rtf_cyr(product_name) + r"\cell "
            + display_quantity + r"\cell "
            + to_rtf_cyr(f"Корп. {building}, Відд. {section}, Пол. {shelf}") + r"\cell\row "
    )

    footer = (
        r"\par\par\b " + to_rtf_cyr("Статус проведення: ПРОВЕДЕНО (ТОВАР ВІДПУЩЕНО)") + r"\b0\par "
        r"___________________________________________________________________\par\par\par "
        r"\b " + to_rtf_cyr("ПІДПИСИ СТОРІН:") + r"\b0\par\par "
        + to_rtf_cyr("Здав (комірник): _________________          Прийняв (отримувач): _________________") + r"}"
    )

    return (rtf_header + title + date_line + table_header + table_data + footer).encode('ascii')
db = WarehouseDBIO()

HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Складський облік</title>
    <style>
        body {{ font-family: 'Segoe UI', Arial; margin: 30px; background: #f8f9fa; color: #333; }}
        .box {{ background: white; padding: 20px; border-radius: 6px; box-shadow: 0 2px 5px rgba(0,0,0,0.05); margin-bottom: 20px; }}
        input {{ padding: 6px; margin: 4px; width: 180px; border: 1px solid #ccc; border-radius: 4px; }}
        button {{ padding: 7px 12px; color: white; border: none; border-radius: 4px; cursor: pointer; }}
        .btn-add {{ background: #28a745; }}
        .btn-search {{ background: #007bff; }}
        .btn-release {{ background: #dc3545; }}
        .btn-doc {{ background: #17a2b8; text-decoration: none; padding: 5px 10px; color: white; border-radius: 4px; font-size: 13px; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 15px; }}
        th, td {{ border: 1px solid #dee2e6; padding: 10px; text-align: left; }}
        th {{ background: #007bff; color: white; }}
    </style>
</head>
<body>
    <div class="box">
        <h2> Облік складу</h2>
        <h3>Прийняти нову партію</h3>
        <form method="POST" action="/add">
            <input type="text" name="name" placeholder="Назва товару" required>
            <input type="text" name="category" placeholder="Категорія" required>
            <input type="text" name="quantity" placeholder="Кількість (напр. 50 кг)" required><br>
            <input type="text" name="building" placeholder="Корпус" required>
            <input type="text" name="section" placeholder="Відділення" required>
            <input type="text" name="shelf" placeholder="Полиця" required>
            <button type="submit" class="btn-add">Додати на склад</button>
        </form>
    </div>

    <div class="box">
        <h3>Пошук та залишки товарів</h3>
        <form method="GET" action="/">
            <input type="text" name="s_name" placeholder="Частина назви">
            <input type="text" name="s_cat" placeholder="Категорія">
            <button type="submit" class="btn-search">Фільтрувати</button>
        </form>

        <table>
            <tr>
                <th>№ Партії</th><th>Категорія</th><th>Товар</th><th>Місце зберігання</th><th>Кількість</th><th>Дії</th>
            </tr>
            {table_rows}
        </table>
    </div>
</body>
</html>
"""

class WarehouseHandler(BaseHTTPRequestHandler): #Клас-обробник HTTP запитів для забезпечення роботи веб-інтерфейсу програми
    def do_GET(self): #Відповідає за завантаження головної сторінки з таблицею залишків та генерацію файлу накладної
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)

        if parsed.path == "/download_invoice":
            batch_id_list = params.get("batch_id")
            if batch_id_list:
                batch_id = int(batch_id_list[0])
                info = db.get_batch_info(batch_id)
                if info:
                    product_name, quantity, building, section, shelf = info
                else:
                    product_name, quantity, building, section, shelf = "Невідомий товар", "0", "-", "-", "-"
            else:
                batch_id, product_name, quantity, building, section, shelf = "0", "Невідомий товар", "0", "-", "-", "-"

            self.send_response(200)
            self.send_header("Content-Type", "application/rtf")
            self.send_header("Content-Disposition", f"attachment; filename=invoice_{batch_id}.rtf")
            self.send_header("Connection", "close")
            self.end_headers()

            self.wfile.write(generate_rtf_invoice(product_name, quantity, batch_id, building, section, shelf))
            return

        if parsed.path == "/":
            s_name = params.get("s_name", [""])[0]
            s_cat = params.get("s_cat", [""])[0]

            categories = db.read_warehouse(search_cat=s_cat, search_name=s_name)
            rows = ""

            for cat in categories:
                for prod in cat.products:
                    for batch in prod.batches:
                        rows += f"""<tr>
                            <td><b>Партія №{batch.id}</b></td>
                            <td>{cat.name}</td>
                            <td>{prod.name}</td>
                            <td>Корп. {batch.building}, Відд. {batch.section}, Пол. {batch.shelf}</td>
                            <td><b>{batch.quantity}</b></td>
                            <td>
                                <form method="POST" action="/release" style="display:inline;">
                                    <input type="hidden" name="batch_id" value="{batch.id}">
                                    <button type="submit" class="btn-release">Відпустити партію</button>
                                </form>
                                <a href="/download_invoice?batch_id={batch.id}" class="btn-doc">📄 Накладна</a>
                            </td>
                        </tr>"""

            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_TEMPLATE.format(table_rows=rows).encode("utf-8"))

    def do_POST(self):#Відповідає за додавання нових партій на склад та ініціалізацію відпуску товарів
        length = int(self.headers['Content-Length'])
        data = self.rfile.read(length).decode('utf-8')
        params = parse_qs(data)

        if self.path == "/add":
            db.write_new_batch(
                p_name=params['name'][0],
                c_name=params['category'][0],
                quantity=params['quantity'][0],
                building=params['building'][0],
                section=params['section'][0],
                shelf=params['shelf'][0]
            )
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()

        elif self.path == "/release":
            batch_id = int(params['batch_id'][0])
            db.release_batch_completely(batch_id)

            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8000), WarehouseHandler)
    print("Багатопотоковий веб-сервер складу запущено на http://127.0.0.1:8000")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nЗупинка сервера.")
    server.server_close()