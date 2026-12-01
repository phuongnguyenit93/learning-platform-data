# Kiểm chứng luồng nghiệp vụ đi qua nhiều service thay vì chỉ kiểm tra container

Một Docker Compose stack có thể báo ba container đều `running` hoặc `healthy`, nhưng người dùng vẫn không đặt được hàng. Reverse proxy có thể đang hoạt động nhưng định tuyến sai đường dẫn; API có thể trả `200` ở endpoint healthcheck nhưng không kết nối được database bằng tài khoản ứng dụng; hoặc PostgreSQL có thể chấp nhận kết nối nhưng bảng đơn hàng thiếu schema, quyền hay dữ liệu cần thiết. **Sức khỏe của từng container không đồng nghĩa với việc một luồng nghiệp vụ đi xuyên nhiều tầng đã thành công.**

Bài thuộc chương **Ứng dụng nhiều tầng** của module **DEVOPS_DOCKER_COMPOSE**. Trọng tâm là thiết kế phép thử kiểm chứng từ góc nhìn client, đi qua các service và kiểm tra hệ quả thực trong hệ lưu trữ, thay vì dừng ở `docker compose ps` hay `curl /health`. Bạn sẽ dựng một lab ba service **Nginx gateway → Python API → PostgreSQL**, tạo đơn hàng làm giảm tồn kho, kiểm tra phản hồi API và truy vấn database, thử các tình huống thất bại, rồi rút ra quy trình kiểm thử tích hợp có thể tái tạo cho stack có network, volume, biến môi trường, secrets, healthcheck và phụ thuộc.

> **Giới hạn:** Lab dùng mật khẩu thử nghiệm, Flask development server và dữ liệu giả để học cách kiểm chứng luồng xuyên tầng. Không coi cấu hình này là mẫu production hoàn chỉnh. STEP 4 là bước soạn bài; các lệnh sau là hướng dẫn để người học tự thực hành, không phải kết quả chạy Docker đã được xác nhận trong quá trình soạn.

## 1. Phân biệt container sống, service sẵn sàng và nghiệp vụ đúng

Giả sử hệ thống nhận đơn hàng theo luồng:

```text
Người dùng / curl trên host
           │ HTTP POST /api/orders
           ▼
    gateway (Nginx :80)
           │ Reverse proxy qua tên service và cổng container
           ▼
      api (Python :8000)
           │ Kiểm tra SKU/số lượng
           │ BEGIN transaction
           │ UPDATE products SET stock=stock-quantity
           │ INSERT orders(...)
           │ COMMIT
           ▼
      db (PostgreSQL :5432)
           │ Dữ liệu nằm trong named volume
           ▼
    JSON kết quả quay về qua API → gateway → client
```

Phép thử một tầng chỉ quan sát được một phần:

| Tầng kiểm tra | Ví dụ | Điều chứng minh được | Điều **chưa chứng minh** |
| --- | --- | --- | --- |
| Docker runtime | `docker compose ps` | Container có được tạo, chạy và trạng thái health hiện tại | Client gọi được URL hay nghiệp vụ đúng |
| Liveness | `GET /health/live` | Tiến trình ứng dụng có trả lời HTTP | Database sẵn sàng, schema/quyền đúng |
| Readiness | `GET /health/ready`, thử truy vấn đơn giản | Một số dependency cần thiết có thể truy cập | Cập nhật tồn kho và ghi đơn hàng chính xác |
| Gateway routing | `GET /health` tại proxy | Proxy lắng nghe host port | Proxy chuyển `/api/*` đúng backend |
| Tích hợp xuyên tầng | `GET /api/catalog/BOOK-01` qua host port | Gateway → API → DB có thể đọc dữ liệu | Ghi transaction, xử lý lỗi/đồng thời đúng |
| Luồng nghiệp vụ | `POST /api/orders` rồi `GET /api/orders/{id}` | Kiểm tra hợp đồng API và hệ quả nghiệp vụ | Độ bền qua recreate nếu chưa thử |
| Dữ liệu bền vững | `down`/`up`, truy vấn order và stock | Named volume vẫn giữ trạng thái sau vòng đời container | Có backup, restore, HA hoặc chống mất đĩa |

**Kết luận thực dụng:** Cần nhiều cấp kiểm tra, nhưng **quyết định hoàn thành một yêu cầu nghiệp vụ phải dựa trên cả phản hồi client lẫn trạng thái liên quan ở backend**. Một healthcheck chỉ nên xác nhận điều kiện sẵn sàng phù hợp với mục tiêu của nó; không nhét tất cả tình huống nghiệp vụ vào healthcheck chạy liên tục.

### Một “business flow” cần những bất biến rõ ràng

Với đơn hàng có SKU `BOOK-01` và số lượng `2`, yêu cầu thành công phải thỏa:

1. Client gửi đúng HTTP method, URL, body và header.
2. Gateway chuyển request đến API đúng path, không trả HTML lỗi proxy thay cho JSON nghiệp vụ.
3. API kiểm tra payload, không cho số lượng âm hoặc bằng không.
4. Database chỉ trừ tồn kho khi còn đủ hàng, không để stock âm.
5. Một đơn hàng mới được ghi với SKU/số lượng/status đúng.
6. Phản hồi `201 Created` chứa ID có thể dùng để truy xuất.
7. Sau transaction commit, đọc lại hàng tồn và đơn hàng cho ra trạng thái tương ứng.

Nếu thiếu một trong các điều kiện trên, chỉ báo `running` hoặc `healthy` chưa đủ để gọi là thành công.

## 2. Thiết kế cấu trúc lab và ranh giới các service

Ta dùng ba service để tránh làm bài thực hành phụ thuộc vào một hệ thống phức tạp bên ngoài:

| Service | Nhiệm vụ | Port bên trong container | Network | Publish ra host? |
| --- | --- | --- | --- | --- |
| `gateway` | Nginx nhận HTTP, route `/api/`, gắn request ID | `80` | `app_net` | **Có**, chỉ `127.0.0.1:18080` |
| `api` | Flask nhận yêu cầu, kiểm tra business rule và gọi SQL | `8000` | `app_net` + `data_net` | **Không** |
| `db` | PostgreSQL giữ catalog, orders, transactions | `5432` | `data_net` | **Không** |

Hai network cho phép gateway nói chuyện với API, API nói chuyện với database, nhưng gateway **không có network chung với db**. `data_net.internal: true` hạn chế đường giao tiếp ngoài mạng nội bộ theo cách Docker hỗ trợ; nó không phải firewall toàn diện hay cơ chế cấp quyền SQL.

```text
                 Host: 127.0.0.1:18080
                           │
                           ▼
                        gateway
                           │
                   app_net │
                           ▼
                          api
                           │
                  data_net │  (internal)
                           ▼
                           db
                           │
                        db_data
```

Chỉ gateway khai báo `ports`. Trong container gateway, upstream là `http://api:8000`, **không** phải `http://localhost:18080`. Trong API, database hostname là `db` và cổng là `5432`. Những tên service này được phân giải qua network của Docker Compose khi hai container có network chung.

### Các tệp mà người học cần chuẩn bị

```text
order-flow-lab/
├── compose.yaml
├── nginx/
│   └── default.conf
├── api/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
├── db/
│   └── 001-schema.sql
└── secrets/
    └── db_password.txt
```

Trong Bash/Zsh/WSL2, tạo các thư mục từ `order-flow-lab`:

```bash
mkdir -p nginx api db secrets
printf 'local-demo-password-only\n' > secrets/db_password.txt
```

Trên PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path '.\nginx', '.\api', '.\db', '.\secrets' | Out-Null
Set-Content -Path '.\secrets\db_password.txt' -Value 'local-demo-password-only'
```

File mật khẩu này **chỉ dành cho lab**. Trong dự án thật, không commit secrets vào Git; nên thêm đường dẫn secrets vào `.gitignore` của project khi được phép quản lý repository và cấp file an toàn qua CI/secret store. Với Compose local, file-backed secrets vẫn phụ thuộc bảo vệ filesystem của host; không mặc định được mã hóa at-rest.

## 3. File `compose.yaml`: cấu hình ba tầng có dependency rõ ràng

Lưu nội dung sau ở thư mục gốc lab:

```yaml
name: order-flow-lab

services:
  gateway:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - type: bind
        source: ./nginx/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      api:
        condition: service_healthy
    networks:
      - app_net
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/health || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10

  api:
    build:
      context: ./api
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: orders_demo
      DB_USER: demo
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    networks:
      - app_net
      - data_net
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=3).close()"
      interval: 5s
      timeout: 4s
      retries: 12
      start_period: 10s

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: orders_demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
      - type: bind
        source: ./db/001-schema.sql
        target: /docker-entrypoint-initdb.d/001-schema.sql
        read_only: true
        bind:
          create_host_path: false
    networks:
      - data_net
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d orders_demo"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 15s

networks:
  app_net: {}
  data_net:
    internal: true

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Các quyết định quan trọng:

- **Chỉ gateway publish cổng.** Binding `127.0.0.1` dùng để thử trên chính máy Docker; không phải cấu hình Internet-facing. Cần chủ động cấu hình TLS, authentication, firewall và domain khi công khai.
- **Network theo tầng.** `gateway` không được gắn vào `data_net`. Nhưng một API bị xâm nhập vẫn có thể dùng tài khoản DB được cấp; network không thay cho kiểm soát quyền SQL.
- **Secrets được cấp theo service.** `db_password` được cấp cho `db` và `api`, không cấp cho gateway. Bootstrap của PostgreSQL đọc `POSTGRES_PASSWORD_FILE`; API đọc file ở `/run/secrets/db_password`.
- **Named volume `db_data`** giữ dữ liệu khi container được recreate hoặc khi dùng `docker compose down` thông thường; không dùng `down --volumes` nếu muốn giữ đơn hàng.
- **`depends_on`** biểu thị `db healthy → api healthy → gateway start`. Nó cải thiện startup nhưng không thay cho retry/reconnect khi database bị restart sau đó.
- **Healthcheck của API** sẽ thực hiện truy vấn SQL đọc catalog trong lab; đây là readiness sâu hơn `GET /health/live` nhưng vẫn **không thực hiện giao dịch đặt hàng**.
- **`create_host_path: false`** giúp phát hiện file cấu hình/SQL chưa tồn tại thay vì tự tạo nhầm một thư mục trên host (cần phiên bản Compose hỗ trợ).

**Lưu ý quyền DB:** `POSTGRES_USER: demo` tạo một role có đặc quyền quản trị của cluster trong bước bootstrap image chính thức. Cách này đơn giản hóa lab, **không phải mô hình least privilege cho production**. Hệ thống thật nên khởi tạo role quản trị và role ứng dụng riêng, cấp `SELECT/INSERT/UPDATE` phù hợp, và luân chuyển secrets có kiểm soát.

## 4. Tạo database schema và API thực hiện luồng đặt hàng

### Bước 1 — Schema trong `db/001-schema.sql`

```sql
CREATE TABLE IF NOT EXISTS products (
    sku TEXT PRIMARY KEY,
    stock INTEGER NOT NULL CHECK (stock >= 0)
);

INSERT INTO products (sku, stock)
VALUES ('BOOK-01', 5)
ON CONFLICT (sku) DO NOTHING;

CREATE TABLE IF NOT EXISTS orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL REFERENCES products(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status TEXT NOT NULL DEFAULT 'accepted',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Sản phẩm `BOOK-01` có tồn kho ban đầu là **5**. Một request tạo đơn hàng số lượng **2** phải đưa tồn kho về **3** và tạo một bản ghi `orders`.

Ràng buộc `CHECK (stock >= 0)` bảo vệ dữ liệu khỏi số âm ngay cả khi có lỗi lập trình. API còn phải cập nhật stock có điều kiện để tránh race condition khi hai người cùng đặt hàng. Tệp `/docker-entrypoint-initdb.d/001-schema.sql` được image PostgreSQL chạy **chỉ khi cluster trên volume được khởi tạo lần đầu**. Nếu đã chạy lab trước đó với cùng volume, chỉnh sửa SQL file không tự tạo lại bảng hay reset stock; khi đổi schema cho dữ liệu cũ, cần dùng migration.

### Bước 2 — Dependency của API trong `api/requirements.txt`

```text
Flask==3.1.0
psycopg[binary]==3.2.3
```

Lab dùng Flask để phục vụ HTTP và Psycopg 3 để thực hiện giao dịch PostgreSQL. Lần build đầu tiên cần tải các gói Python từ package index được cấu hình và tải base image; nếu môi trường không có Internet hoặc chỉ cho phép registry nội bộ, cần chuẩn bị image/dependency mirror phù hợp. Phiên bản được pin giúp giảm biến động giữa các lần build; trong dự án thật cần cơ chế rà soát lỗ hổng, cập nhật và pin digest theo chính sách.

### Bước 3 — Dockerfile trong `api/Dockerfile`

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

USER 10001
EXPOSE 8000
CMD ["python", "-u", "app.py"]
```

Tiến trình API chạy với UID không phải root; code ứng dụng và gói cài từ image phải có quyền đọc phù hợp. `EXPOSE 8000` là mô tả cổng container, **không publish cổng host**. Lệnh `python -u` giúp log được flush dễ quan sát trong lab. Flask development server bên dưới chỉ phục vụ thực hành; production nên dùng một WSGI server phù hợp, cấu hình worker, timeout, signal và tài nguyên.

### Bước 4 — API trong `api/app.py`

```python
import logging
import os

import psycopg
from psycopg.rows import dict_row
from flask import Flask, g, jsonify, request

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)


def connect_db():
    with open("/run/secrets/db_password", encoding="utf-8") as fh:
        password = fh.read().strip()

    return psycopg.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=password,
        connect_timeout=3,
        row_factory=dict_row,
    )


@app.before_request
def log_request():
    g.request_id = request.headers.get("X-Request-ID", "direct")
    if request.path.startswith("/api/"):
        app.logger.info(
            "request_id=%s method=%s path=%s",
            g.request_id, request.method, request.path
        )


@app.after_request
def set_request_id(response):
    response.headers["X-Request-ID"] = g.get("request_id", "unknown")
    return response


@app.get("/health/live")
def liveness():
    return jsonify(status="alive")


@app.get("/health/ready")
def readiness():
    try:
        with connect_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT stock FROM products WHERE sku = %s", ("BOOK-01",))
                row = cur.fetchone()
        if row is None:
            return jsonify(ready=False, reason="catalog_missing"), 503
        return jsonify(ready=True)
    except (psycopg.Error, OSError):
        app.logger.exception("readiness failed")
        return jsonify(ready=False), 503


@app.get("/api/catalog/<sku>")
def get_product(sku):
    try:
        with connect_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT sku, stock FROM products WHERE sku = %s", (sku,))
                product = cur.fetchone()
        if product is None:
            return jsonify(error="unknown_sku"), 404
        return jsonify(product)
    except (psycopg.Error, OSError):
        app.logger.exception("catalog lookup failed")
        return jsonify(error="database_unavailable"), 503


@app.post("/api/orders")
def create_order():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="json_object_required"), 400

    sku = payload.get("sku")
    quantity = payload.get("quantity")
    if not isinstance(sku, str) or not sku.strip():
        return jsonify(error="sku_required"), 400
    if type(quantity) is not int or quantity <= 0:
        return jsonify(error="positive_integer_quantity_required"), 400

    try:
        with connect_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE products
                       SET stock = stock - %s
                     WHERE sku = %s AND stock >= %s
                     RETURNING stock
                    """,
                    (quantity, sku, quantity),
                )
                changed = cur.fetchone()
                if changed is None:
                    cur.execute("SELECT stock FROM products WHERE sku = %s", (sku,))
                    existing = cur.fetchone()
                    if existing is None:
                        return jsonify(error="unknown_sku"), 404
                    return jsonify(error="insufficient_stock"), 409

                remaining = changed["stock"]
                cur.execute(
                    "INSERT INTO orders (sku, quantity) VALUES (%s, %s) RETURNING id",
                    (sku, quantity),
                )
                order_id = cur.fetchone()["id"]

        return jsonify(
            order_id=order_id,
            sku=sku,
            quantity=quantity,
            status="accepted",
            remaining_stock=remaining,
        ), 201
    except (psycopg.Error, OSError):
        app.logger.exception("order creation failed")
        return jsonify(error="database_unavailable"), 503


@app.get("/api/orders/<int:order_id>")
def get_order(order_id):
    try:
        with connect_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, sku, quantity, status FROM orders WHERE id = %s",
                    (order_id,),
                )
                order = cur.fetchone()
        if order is None:
            return jsonify(error="order_not_found"), 404
        return jsonify(order)
    except (psycopg.Error, OSError):
        app.logger.exception("order lookup failed")
        return jsonify(error="database_unavailable"), 503


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=False)
```

Điểm then chốt nằm trong `POST /api/orders`:

- Dữ liệu đầu vào được kiểm tra trước khi mở transaction. `quantity` phải là **số nguyên dương**; `True` của Python không được chấp nhận như `1` nhờ kiểm tra `type(quantity) is int`.
- Câu `UPDATE ... WHERE stock >= quantity RETURNING stock` cập nhật tồn kho **nguyên tử** trong PostgreSQL. Khi nhiều request đồng thời nhắm cùng SKU, PostgreSQL quản lý khóa và điều kiện cập nhật để tránh việc cả hai cùng trừ từ cùng một số tồn kho cũ rồi ghi đè nhau.
- Câu `INSERT orders` nằm **cùng transaction** với `UPDATE products`. Nếu INSERT thất bại trước commit, context manager của Psycopg rollback giao dịch, tránh chỉ trừ kho mà không có đơn hàng.
- `404` cho SKU không tồn tại, `409` cho thiếu tồn kho, `400` cho payload sai, `201` cho đơn hàng mới. Không nên coi mọi HTTP status khác `500` là thành công nghiệp vụ.
- `connect_db` dùng file secret thay vì để password trong câu SQL. Ví dụ vẫn dùng role bootstrap có quyền rộng của lab; môi trường thật phải cấp role ứng dụng ít quyền và có connection pooling thích hợp.
- Request ID giúp đối chiếu log gateway và API. Log không in payload đầy đủ hoặc password; đây là định hướng tốt khi payload có thông tin nhạy cảm.

Phép thử này **chưa có idempotency key**: nếu client gửi cùng request POST hai lần do retry không kiểm soát, có thể tạo **hai đơn hàng** nếu tồn kho còn đủ. Đây là ranh giới cần nêu rõ khi kiểm thử nghiệp vụ thật; bổ sung idempotency/unique constraints là phần mở rộng sản phẩm, không được tự giả định có sẵn.

## 5. Cấu hình gateway Nginx: một điểm vào, đúng path và request ID

Lưu `nginx/default.conf`:

```nginx
server {
    listen 80;
    server_name _;

    location = /health {
        access_log off;
        default_type text/plain;
        return 200 "gateway-ok\n";
    }

    location /api/ {
        proxy_pass http://api:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;
    }

    location / {
        return 404;
    }
}
```

Chú ý `proxy_pass http://api:8000;` **không có dấu `/` sau cổng**. Trong cấu hình prefix location thông thường này, request `/api/orders` được chuyển đến backend với đường dẫn `/api/orders`, đúng với route đã khai báo trong Flask. Nếu viết `proxy_pass http://api:8000/;`, Nginx có thể thay prefix `/api/` bằng `/`, làm API nhận `/orders` và trả `404` dù gateway, API, database đều healthy.

Các biến `$host`, `$request_id`... nằm trong file Nginx được **bind mount trực tiếp**, không phải nội dung YAML được Compose nội suy. Vì thế **không** đổi `$request_id` thành `$$request_id` trong tệp này. Gateway tạo và chuyển `X-Request-ID` cho API, rồi API gửi lại header này trong response; có thể dùng nó để đối chiếu dòng log. Ở môi trường production với nhiều proxy, cần chính sách tin cậy/chuẩn hóa forwarded headers, không cho client tùy ý giả mạo thông tin dùng để phân quyền.

`GET /health` do gateway tự trả `200` chỉ xác nhận Nginx đang lắng nghe. Nó không chứng minh `POST /api/orders` thành công; đó là lý do bài cần cả phép thử xuyên tầng.

## 6. Chạy lab và kiểm chứng luồng đặt hàng thật

### Bước 1 — Preflight và dựng stack

Đứng trong thư mục `order-flow-lab` chứa đầy đủ các file đã tạo:

```bash
docker context show
docker compose version
docker compose -p order-flow-lab -f compose.yaml config --quiet
docker compose -p order-flow-lab -f compose.yaml build api
docker compose -p order-flow-lab -f compose.yaml up -d
docker compose -p order-flow-lab -f compose.yaml ps -a
```

Vì file khai báo `name: order-flow-lab` và CLI cũng truyền `-p order-flow-lab`, project name thống nhất. Nếu dùng một tên `-p` khác, volume/namespaces có thể khác; nên dùng đúng một tên xuyên suốt bài. Lần đầu chạy có thể phải pull image và cài dependency Python. Không chạy trên daemon đang chứa database production.

Quan sát:

```bash
docker compose -p order-flow-lab -f compose.yaml logs --tail=60 db
docker compose -p order-flow-lab -f compose.yaml logs --tail=60 api
docker compose -p order-flow-lab -f compose.yaml logs --tail=60 gateway
```

Kỳ vọng `db` tạo cluster và thực thi file SQL trong volume mới; API sẵn sàng sau khi đọc catalog; gateway start khi API healthy. Tuy nhiên, `up -d` trả exit code `0` **không có nghĩa POST order đã chạy thành công**. Dấu hiệu đầu tiên chỉ là container đã được khởi tạo theo mô hình.

### Bước 2 — Phân biệt health endpoint và đọc dữ liệu thật

Từ **máy host chạy Docker**:

```bash
curl -i http://127.0.0.1:18080/health
curl -i http://127.0.0.1:18080/api/catalog/BOOK-01
```

Kỳ vọng:

```text
GET /health                  → HTTP 200; gateway-ok
GET /api/catalog/BOOK-01     → HTTP 200; {"sku":"BOOK-01","stock":5}
```

Lệnh thứ nhất chỉ đi tới Nginx; lệnh thứ hai đi qua **gateway → API → PostgreSQL** rồi quay lại. Nếu GET catalog trả `200` nhưng stock không bằng `5`, có thể bạn đang dùng named volume từ một lần thực hành trước; **đừng xóa volume ngay**, hãy kiểm tra dữ liệu và project name.

Trên Windows PowerShell, `curl` có thể là alias của công cụ khác tùy phiên bản; sử dụng `curl.exe` khi muốn tham số giống lệnh curl trên Linux/macOS, hoặc dùng `Invoke-RestMethod` với cú pháp tương ứng.

### Bước 3 — Gửi request tạo đơn hàng từ client thật

```bash
curl -i -X POST http://127.0.0.1:18080/api/orders \
  -H 'Content-Type: application/json' \
  -d '{"sku":"BOOK-01","quantity":2}'
```

Trên volume mới, kỳ vọng status **`201 Created`** và JSON tương tự:

```json
{
  "order_id": 1,
  "sku": "BOOK-01",
  "quantity": 2,
  "status": "accepted",
  "remaining_stock": 3
}
```

Lưu ý `order_id=1` chỉ là kỳ vọng nếu bảng mới và chưa có order nào; với volume cũ hoặc nhiều lần gọi, ID sẽ khác. Trong test tự động, hãy **đọc ID từ response** thay vì hard-code `1`. Header `X-Request-ID` cũng xuất hiện ở response, có thể dùng để tìm log API tương ứng.

Một lệnh chỉ khớp status `201` chưa đủ; cần kiểm tra cả `sku`, `quantity`, `status` và `remaining_stock`. Ngoài ra, đừng retry POST một cách mù quáng nếu response bị mất: server có thể đã commit order dù client chưa thấy response, dẫn tới đặt trùng.

### Bước 4 — Đọc lại qua API và đối chiếu trạng thái DB

Với `order_id` trả về là `1`:

```bash
curl -i http://127.0.0.1:18080/api/orders/1
curl -i http://127.0.0.1:18080/api/catalog/BOOK-01
```

Kỳ vọng đơn hàng có `sku=BOOK-01`, `quantity=2`, `status=accepted`; catalog cho `stock=3`. Nếu ID khác, thay `/1` bằng ID thực từ POST.

Kiểm tra database từ đúng container `db`:

```bash
docker compose -p order-flow-lab -f compose.yaml exec -T db \
  psql -U demo -d orders_demo \
  -c 'SELECT sku, stock FROM products ORDER BY sku;'

docker compose -p order-flow-lab -f compose.yaml exec -T db \
  psql -U demo -d orders_demo \
  -c 'SELECT id, sku, quantity, status FROM orders ORDER BY id;'
```

Kết quả phải khớp trạng thái API vừa công bố. Phép truy vấn SQL này không thay thế E2E: database có dữ liệu đúng mà gateway sai route vẫn là một trải nghiệm người dùng thất bại. Ngược lại, một response JSON đúng định dạng cũng không chứng minh transaction đã commit nếu không có phép đọc lại hoặc xác minh persistence.

### Bước 5 — Ghi nhận chuỗi bằng chứng

```text
1. POST /api/orders
   └─ HTTP 201 + order_id + remaining_stock=3 + X-Request-ID

2. GET /api/orders/{order_id}
   └─ HTTP 200 + sku/quantity/status khớp POST

3. GET /api/catalog/BOOK-01
   └─ HTTP 200 + stock=3

4. SELECT trên PostgreSQL
   └─ Có order mới và products.stock=3
```

Đây là **bằng chứng từ hai phía**: client thấy kết quả, và database lưu đúng trạng thái. Khi hệ thống có queue/worker bất đồng bộ, bước 4 có thể cần polling với deadline thay vì kiểm tra tức thì; bài này dùng transaction đồng bộ nên sau `201` đã commit, phép đọc lại phải thấy dữ liệu tương ứng.

## 7. Kiểm thử tình huống lỗi và bất biến dữ liệu

Một luồng nghiệp vụ được kiểm chứng tốt không chỉ có happy path. Hãy thử các request **sau khi đơn hàng số lượng 2 đã được tạo trên volume mới**, khi tồn kho còn `3`:

| Request | Kết quả kỳ vọng | Bất biến cần xác nhận |
| --- | --- | --- |
| `POST {"sku":"BOOK-01","quantity":0}` | HTTP `400` | Không có order mới, stock vẫn `3` |
| `POST {"sku":"BOOK-01","quantity":-1}` | HTTP `400` | Không giảm stock |
| `POST {"sku":"BOOK-01","quantity":4}` | HTTP `409` | Không có order mới vì thiếu stock, stock vẫn `3` |
| `POST {"sku":"UNKNOWN","quantity":1}` | HTTP `404` | Không thêm sản phẩm/đơn hàng |
| `POST` với JSON lỗi cú pháp | HTTP `400` | Không chạm đến transaction |
| `GET /api/orders/999999` | HTTP `404` | Không tạo dữ liệu mới |
| `GET /api/catalog/BOOK-01` | HTTP `200`, stock `3` | Không biến động sau các thao tác lỗi |

Ví dụ gửi request số lượng không hợp lệ:

```bash
curl -i -X POST http://127.0.0.1:18080/api/orders \
  -H 'Content-Type: application/json' \
  -d '{"sku":"BOOK-01","quantity":0}'
```

Ví dụ hết hàng:

```bash
curl -i -X POST http://127.0.0.1:18080/api/orders \
  -H 'Content-Type: application/json' \
  -d '{"sku":"BOOK-01","quantity":4}'
```

Sau đó kiểm tra lại cả API và SQL:

```bash
curl -i http://127.0.0.1:18080/api/catalog/BOOK-01

docker compose -p order-flow-lab -f compose.yaml exec -T db \
  psql -U demo -d orders_demo \
  -c 'SELECT count(*) FROM orders;'
```

Trên volume mới và chỉ sau một POST thành công, `count(*)` phải là **1**; các request lỗi không được tạo đơn. Đây là phép thử **negative path + no-side-effect**, mạnh hơn chỉ kiểm tra HTTP `400/404/409`.

### Kiểm thử cạnh tranh tồn kho

Nếu có nhiều request đồng thời, một cách kiểm chứng là đưa stock về số xác định trong **database thử nghiệm riêng**, rồi gửi hai request cùng mua vượt tổng stock. Ví dụ còn `3`, hai request mỗi request lấy `2` thì chỉ **một** request được chấp nhận; request còn lại phải gặp thiếu hàng. API dùng `UPDATE ... WHERE stock >= quantity` trong cùng transaction để hạn chế oversell ở cấp database.

Không cần công cụ load test cho bài này, nhưng khi đưa vào CI có thể thêm một bài test đồng thời với bộ dữ liệu được reset **có kiểm soát** trước mỗi lần chạy. Không dùng `down --volumes` trên stack thật để tạo điều kiện test; dùng project/volume riêng, transaction rollback cho fixtures phù hợp hoặc một cơ chế seed idempotent.

## 8. Kiểm chứng dữ liệu bền vững sau restart, recreate và down/up

Container là lớp vận hành; orders và stock nằm trong `db_data`. Sau khi đã tạo đơn hàng và xác minh dữ liệu:

```bash
docker compose -p order-flow-lab -f compose.yaml down
docker volume inspect order-flow-lab_db_data
docker compose -p order-flow-lab -f compose.yaml up -d
docker compose -p order-flow-lab -f compose.yaml ps -a
```

Sau đó truy vấn lại:

```bash
curl -i http://127.0.0.1:18080/api/catalog/BOOK-01
curl -i http://127.0.0.1:18080/api/orders/1

docker compose -p order-flow-lab -f compose.yaml exec -T db \
  psql -U demo -d orders_demo \
  -c 'SELECT sku, stock FROM products;'
```

Nếu đây là volume mới và ID đầu tiên đúng `1`, stock phải vẫn là `3` và order còn đó. Named volume **không bị xóa bởi `down` thông thường**. Lần `up` tiếp theo, init script SQL cũng **không chạy lại** để trả stock về `5`; đó là hành vi đúng của PostgreSQL với data directory đã có cluster.

**Không dùng `docker compose down --volumes`, `docker volume rm` hoặc `docker volume prune` chỉ để sửa lỗi test.** Những lệnh này có thể xóa dữ liệu PostgreSQL. Nếu muốn chạy lại từ dữ liệu sạch, hãy tạo một **project/volume lab mới** hoặc chủ động reset database thử nghiệm sau khi chắc chắn không cần dữ liệu cũ.

### Khi service bị recreate mà DNS vẫn hợp lệ nhưng upstream lỗi

Nếu chỉ recreate `api`, IP container mới có thể thay đổi. Nginx ở cấu hình lab dùng `proxy_pass http://api:8000;` thông thường phân giải tên upstream khi tải cấu hình; tùy phiên bản/cấu hình, nó có thể giữ IP cũ và trả `502` sau khi API được recreate. Điều này là một ví dụ điển hình của **container healthy nhưng luồng qua gateway thất bại**. Trong lab, khi API đã healthy, kiểm tra và reload Nginx:

```bash
docker compose -p order-flow-lab -f compose.yaml exec -T gateway nginx -t
docker compose -p order-flow-lab -f compose.yaml exec -T gateway nginx -s reload
```

Ở production, cần thiết kế proxy hỗ trợ DNS re-resolution, service discovery hoặc cơ chế refresh upstream theo phiên bản proxy đang dùng; không xem reload thủ công là HA. Khi thử recreate, đừng dựa vào `depends_on` như cơ chế bảo đảm downstream tự reconnect liên tục.

## 9. Quan sát log và định vị chính xác tầng lỗi

### Theo dõi một request qua gateway và API

Gateway tạo `X-Request-ID` và API ghi:

```text
request_id=<mã-request> method=POST path=/api/orders
```

Sau khi gửi POST, xem:

```bash
docker compose -p order-flow-lab -f compose.yaml logs --tail=80 gateway
docker compose -p order-flow-lab -f compose.yaml logs --tail=80 api
docker compose -p order-flow-lab -f compose.yaml logs --tail=80 db
```

Dòng access log Nginx mặc định có method/path/status, nhưng **không chắc in request ID** nếu chưa sửa log_format. Nếu muốn truy request ID xuyên gateway và API trong dự án thật, cần thêm log format có `$request_id` ở gateway và dùng structured logging ở API; trong lab, header `X-Request-ID` của response và log request_id của API đã là điểm tham chiếu ban đầu.

Nên quan sát tối thiểu: timestamp, service name, request ID, method, path, status, latency, mã lỗi tầng backend và kết quả transaction nếu phù hợp. **Không log mật khẩu, secret files, thông tin cá nhân hay raw request body nhạy cảm** để debug.

### Ma trận triệu chứng → tầng cần kiểm tra

| Triệu chứng | Tầng nghi ngờ | Cách kiểm tra tiếp |
| --- | --- | --- |
| `curl: Connection refused` tại `127.0.0.1:18080` | Host port/gateway | `compose ps`, `port gateway 80`, logs gateway, cổng host trùng |
| `GET /health` trả `200` nhưng `/api/catalog` trả `502` | Gateway → API | DNS `api`, upstream IP, API port `8000`, reload Nginx sau recreate |
| `/api/orders` trả `404` dạng HTML của Nginx | Routing | Kiểm tra `location /api/`, `proxy_pass` và prefix `/api/` |
| `/api/orders` trả `404` dạng JSON `unknown_sku` | Quy tắc API/data | Kiểm tra SKU, sản phẩm có trong DB hay không |
| `/api/orders` trả `400` | Payload | `Content-Type`, cú pháp JSON, kiểu/số lượng |
| `/api/orders` trả `409` | Business rule | Stock không đủ; query lại `products` |
| `/api/orders` trả `503` và API báo DB error | API → PostgreSQL | DNS `db`, cổng `5432`, secret/auth, schema, logs |
| API health live `200` nhưng ready `503` | Database/schema dependency | Kiểm tra `products`, DB health, grants, volume |
| POST `201` nhưng GET order không khớp | API/DB correctness | Query lại bằng SQL, transaction/serialization/ID |
| Dữ liệu “mất” sau `down/up` | Volume/project/DB selection | Kiểm tra `-p`, `db_data`, mount target, Docker context và database URL |
| Có hai order từ một hành động client | Retry/idempotency | Kiểm tra retry POST, request ID, thiết kế idempotency key |

Quy trình theo lớp: **host → published port → gateway routing → API listener → DB DNS/TCP → schema/credential → transaction → state readback**. Không mở cổng database ra host để chữa một lỗi `404` từ proxy; không xóa volume vì một healthcheck `unhealthy`.

## 10. Kiểm thử có thể tái tạo trong CI và môi trường tích hợp

Để một luồng nghiệp vụ là **bài test**, không chỉ là một lần bấm thử thành công, cần kiểm soát dữ liệu đầu vào và tiêu chí pass/fail:

1. Dùng **Compose project name riêng cho mỗi CI job**, tránh chia sẻ container, port và named volume ngoài ý muốn.
2. Chọn image, dependency và file secret test có thể tái tạo; không dựa vào thư mục host hoặc database chỉ có trên laptop của người viết.
3. Khởi động stack, đợi readiness có giới hạn, không chỉ `up -d` rồi chạy request ngay.
4. Gửi yêu cầu qua **gateway giống client thật**; không chỉ gọi trực tiếp Flask API từ trong container.
5. Kiểm tra HTTP status, JSON field, transaction state và các **negative path**.
6. Kiểm tra persistence hoặc recreate nếu đó là yêu cầu của hệ thống; không gộp với mọi unit test vì tăng thời gian chạy.
7. Thu logs theo service khi fail, che secrets; sau đó dọn đúng project/volume thử nghiệm theo chính sách.

### Các phép thử tối thiểu cần assert

| ID | Phép thử | Pass condition |
| --- | --- | --- |
| E2E-01 | `GET /api/catalog/BOOK-01` trước khi đặt | HTTP `200` và stock `5` trên dữ liệu test mới |
| E2E-02 | `POST /api/orders` với qty `2` | HTTP `201`, có order ID và remaining stock `3` |
| E2E-03 | `GET /api/orders/{id}` | HTTP `200`, SKU/qty/status khớp POST |
| E2E-04 | `GET catalog` và query DB | Cả hai đều cho stock `3` |
| E2E-05 | POST qty `0` | HTTP `400`, stock và order count không đổi |
| E2E-06 | POST qty `4` khi còn `3` | HTTP `409`, stock và order count không đổi |
| E2E-07 | `down/up` cùng project và volume | Order vẫn có, stock không tự reset |

Lệnh kiểm tra sơ bộ trong môi trường shell hỗ trợ:

```bash
docker compose -p order-flow-lab -f compose.yaml config --quiet
docker compose -p order-flow-lab -f compose.yaml up -d --build
docker compose -p order-flow-lab -f compose.yaml ps -a

# Kiểm tra request từ cùng host với published port
curl -fsS http://127.0.0.1:18080/api/catalog/BOOK-01
curl -i -X POST http://127.0.0.1:18080/api/orders \
  -H 'Content-Type: application/json' \
  -d '{"sku":"BOOK-01","quantity":2}'
```

Các lệnh trên là **smoke workflow**, chưa phải một test runner có assertion đầy đủ. `curl -fsS` giúp fail ở nhiều HTTP lỗi, nhưng không so sánh stock và số lượng order; `curl -i` chỉ hiển thị phản hồi. Một pipeline đáng tin cậy cần parse JSON, so sánh giá trị mong đợi, kiểm tra exit code, thu logs khi fail và timeout hữu hạn khi đợi readiness.

**Tránh host-port collision khi chạy CI song song:** project name riêng không tự thay `127.0.0.1:18080`. Nếu nhiều CI job dùng chung Docker daemon/host, chúng vẫn tranh cùng cổng host. Có thể chọn port khác cho mỗi job hoặc chạy test client trong network Compose và không publish host port, nhưng khi đó phải bảo đảm test vẫn đi **qua gateway**, không bypass tầng ingress. Đối với phép thử E2E như lab trên host, điều phối host port là một phần bắt buộc của tính tái tạo.

### Dữ liệu test và tính độc lập của lần chạy

Nếu chạy cùng script POST hai lần trên cùng named volume, lần thứ hai có thể trả `201` với remaining stock `1`, không phải `3`; bài test cố định stock `5` sẽ fail dù hệ thống hoạt động đúng. Đó là lỗi **tiền điều kiện test không được cô lập**. Chọn một trong các cách phù hợp:

- Mỗi job dùng project/volume riêng, database khởi tạo từ seed kiểm soát.
- Test setup đưa dữ liệu về trạng thái xác định **trong database thử nghiệm**, không tác động dữ liệu thật.
- Thiết kế test dùng SKU/order ID riêng, có cleanup hoặc rollback theo giao dịch khi phù hợp.

Không dùng `down --volumes` hay xóa global volumes như “mẹo reset” trên môi trường có dữ liệu không thuộc test. Với project ephemeral hoàn toàn do CI sở hữu, có thể có chính sách dọn volume test sau khi chắc chắn artifact/log đã được lưu; hành động đó phải được tách rõ khỏi quy trình vận hành stack thật.

## 11. Những trường hợp vượt ngoài happy path của lab

### Kết nối lại khi DB hoặc API bị restart

`depends_on.condition: service_healthy` chỉ giúp điều phối giai đoạn khởi động theo mô hình Compose. Khi PostgreSQL bị restart sau đó, API đang chạy có thể nhận lỗi kết nối hoặc trả `503`. Ứng dụng thực cần giới hạn timeout, retry với backoff cho lỗi có thể hồi phục, và quản lý connection pool. Không retry vô điều kiện mọi thao tác ghi, nhất là `POST` không có idempotency.

### Tác vụ bất đồng bộ và eventual consistency

Nếu nghiệp vụ có thêm service `worker` lấy event từ queue, một response `202 Accepted` chỉ nói request đã được nhận để xử lý; nó **không** chứng minh worker đã hoàn thành, email đã gửi hoặc database đã cập nhật. Bài test phải theo dõi ID công việc đến trạng thái kết thúc, dùng polling có deadline và kiểm tra hệ quả, thay vì thêm `sleep 5` rồi đoán thành công.

### Phân quyền và secrets

Lab tối giản dùng role bootstrap để tránh cấu hình SQL quyền phức tạp. Khi triển khai thật, API nên có role riêng với quyền vừa đủ; Nginx không nên nhận DB secret; database không cần publish `5432`; network và firewall cần được review. Test E2E production phải bao gồm auth/authorization, không dùng một lab không có xác thực làm bằng chứng bảo mật. Secret file và response/log phải được bảo vệ, đặc biệt khi đưa output `docker compose config` hoặc `docker inspect` vào CI artifact.

### Healthcheck và giám sát

Healthcheck không nên tạo đơn hàng, trừ tồn kho hoặc gửi thông báo mỗi vài giây. Những phép thử **ghi dữ liệu** thuộc bộ synthetic transaction/E2E chạy có kiểm soát và dữ liệu riêng. Liveness nên nhẹ; readiness kiểm tra dependency thiết yếu; business test xác minh kết quả người dùng cần. Phân lớp như vậy giảm nguy cơ hệ thống giám sát tự làm sai dữ liệu nghiệp vụ.

## 12. Checklist trước khi gọi một stack đa tầng là “đã kiểm chứng”

- [ ] Mô tả rõ client gọi endpoint nào, qua service nào, đến database/queue nào.
- [ ] Không dùng mỗi `docker compose ps` hoặc `GET /health` làm tiêu chí hoàn thành nghiệp vụ.
- [ ] Chỉ publish gateway ra host khi phù hợp; API/DB giao tiếp qua service DNS và container port.
- [ ] Có healthcheck/readiness đúng tầng và giới hạn thời gian chờ khi khởi động.
- [ ] Có dữ liệu test xác định, project/volume cô lập, không dựa vào state sót lại.
- [ ] Kiểm tra cả HTTP status **và** nội dung JSON, không chỉ response body có chữ `ok`.
- [ ] Sau POST thành công, đọc lại order/catalog và query DB để xác nhận transaction đã commit.
- [ ] Với request không hợp lệ/không đủ stock, xác nhận **không phát sinh side effect**.
- [ ] Nếu có transaction đồng thời, xác minh bất biến như stock không âm.
- [ ] Nếu có worker bất đồng bộ, theo dõi trạng thái công việc với deadline, không chỉ check container worker `running`.
- [ ] Có request ID/log theo service để khoanh vùng lỗi mà không lộ password hoặc payload nhạy cảm.
- [ ] Xác minh persistence khi recreate/down/up cùng named volume; không xóa dữ liệu để reset tùy tiện.
- [ ] Kiểm tra Nginx path rewriting, stale upstream DNS và phục hồi kết nối khi một service restart.
- [ ] CI có assertion thực, timeout, thu log và cleanup theo đúng project.

### Câu hỏi tự kiểm tra

**Câu 1:** `gateway` và `api` đều healthy, nhưng `POST /api/orders` trả `404`. Có thể kết luận database bị lỗi không? **Không.** Hãy xem status/body đến từ Nginx hay Flask, quy tắc `proxy_pass`, route `/api/orders` và SKU; PostgreSQL có thể hoàn toàn bình thường.

**Câu 2:** `POST` trả `201` và `remaining_stock=3`. Phép thử đã đầy đủ chưa? **Chưa.** Cần GET lại order/catalog và, khi phù hợp, kiểm tra trạng thái SQL để xác minh DB lưu đúng transaction.

**Câu 3:** `pg_isready` trả thành công nhưng API không đọc được bảng `products`. Điều gì đang thiếu? **Kiểm tra schema, quyền, database name và secret thực dùng**, vì healthcheck DB chỉ phản ánh mức chấp nhận kết nối.

**Câu 4:** Thử tạo đơn số lượng `4` khi còn `3` trả `409`. Tiêu chí quan trọng tiếp theo là gì? **Không có order mới và stock vẫn `3`.** Negative test cần kiểm tra không có side effect.

**Câu 5:** Sau `down`/`up` cùng project, stock vẫn `3` thay vì về `5`. Đây có phải lỗi không? **Không.** Named volume giữ cluster PostgreSQL; init script chỉ chạy khi bootstrap dữ liệu mới.

**Câu 6:** Hai CI job có `-p` khác nhau nhưng cùng publish `127.0.0.1:18080` trên một daemon. Có thể chạy đồng thời không? **Thông thường không**, vì tranh host IP/protocol/port. Cần thiết kế host port riêng hoặc test client trong Docker network nhưng vẫn đi qua gateway.

**Câu 7:** Một request POST timeout sau khi client gửi đi. Có an toàn để retry ngay mà không kiểm tra? **Không mặc định.** Server có thể đã commit đơn hàng. Cần idempotency key, trạng thái giao dịch hoặc cách đối soát phù hợp trước khi retry thao tác ghi.

**Kết luận:** Một stack Docker Compose nhiều tầng chỉ được kiểm chứng đúng khi **yêu cầu thật đi qua toàn bộ đường phục vụ** và hệ quả nghiệp vụ cũng đúng: gateway route chính xác, API xử lý đúng hợp đồng, PostgreSQL commit trạng thái hợp lệ và client đọc lại kết quả nhất quán. `ps`, healthcheck và readiness là các bước cần nhưng chưa đủ. Thiết kế phép thử từ bất biến nghiệp vụ, bao gồm happy path, negative path, persistence và khi service gặp sự cố, sẽ giúp stack phát triển hoặc kiểm thử tích hợp có thể tái tạo và đáng tin cậy hơn.
