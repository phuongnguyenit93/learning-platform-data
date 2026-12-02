# Đặt reverse proxy để định tuyến và phục vụ nhiều thành phần bằng Docker Compose

## Mục tiêu học tập

Một ứng dụng nhiều tầng thường không chỉ có một process HTTP. Người dùng cần trang giao diện, trình duyệt gọi API, hệ thống có dịch vụ báo cáo, còn API cần database lưu dữ liệu. Nếu mỗi thành phần tự publish một cổng host — giao diện ở `localhost:3000`, API ở `localhost:8000`, báo cáo ở `localhost:9000` — việc cấu hình URL, CORS, firewall và triển khai trở nên khó quản lý.

**Reverse proxy** là một thành phần đặt trước các service HTTP. Client gọi một địa chỉ đầu vào thống nhất, ví dụ `http://127.0.0.1:8080`, còn reverse proxy quyết định nên phục vụ file tĩnh hay chuyển request tới backend nào. Trong Docker Compose, reverse proxy thường là một service Nginx, Caddy hoặc Traefik, sử dụng **tên service Docker DNS** để truy cập các upstream nằm cùng network.

Trong chương **Ứng dụng nhiều tầng** của module Docker Compose, bài này giúp bạn:

1. Mô tả vai trò của reverse proxy trong kiến trúc nhiều tầng: browser → gateway → backend → database.
2. Thiết kế **một điểm vào HTTP** cho trang tĩnh `/`, API `/api/` và dịch vụ báo cáo `/reports/`.
3. Viết cấu hình Nginx với `location`, `proxy_pass`, `try_files`, forwarded headers, timeout và xử lý dấu `/` cuối URL.
4. Giải thích vì sao hostname upstream là **tên service Compose**, không phải `localhost` hoặc địa chỉ IP container cố định.
5. Tổ chức network để Nginx chỉ nhìn thấy các HTTP backend cần thiết, còn MariaDB chỉ nằm trong network dữ liệu; không publish DB ra host.
6. Kết hợp Docker Compose `services`, `networks`, `volumes`, `secrets`, `environment`, `healthcheck` và `depends_on` trong một lab có thể dựng lại.
7. Kiểm tra từ đầu đến cuối bằng browser/`curl`, smoke test, `nginx -t`, `docker compose config`, `ps` và `logs`.
8. Chẩn đoán các lỗi `404`, `502 Bad Gateway`, `503`, sai base path, sai cổng, DNS, upstream bị recreate, CORS, dữ liệu DB và lỗi quyền.
9. Nhận diện những trách nhiệm **reverse proxy không tự giải quyết**: xác thực người dùng, phân quyền SQL, mã hóa TLS, lưu dữ liệu, retry nghiệp vụ và bảo mật Docker daemon.

> Phạm vi thực hành: Docker Compose v2, Linux containers, Nginx, Python và MariaDB. Lab được cấu hình HTTP trên **loopback** của máy dev; đây không phải cấu hình production có TLS, authentication, rate limiting và giám sát đầy đủ. Các image dùng tag minh họa; trước khi triển khai thực tế cần xác minh, cập nhật có kiểm soát và cân nhắc pin digest.

## 1. Reverse proxy là gì và vì sao ứng dụng nhiều tầng cần nó?

Một **forward proxy** thường đại diện cho phía client khi đi tới nhiều dịch vụ bên ngoài. **Reverse proxy** đại diện cho phía server: client gọi gateway, gateway phục vụ nội dung hoặc chuyển tiếp request đến một upstream thích hợp. Người dùng không cần biết địa chỉ/cổng riêng của từng process backend.

### Khi không có reverse proxy

~~~text
Browser ── http://localhost:3000 ──> Frontend
   ├───── http://localhost:8000 ──> API
   └───── http://localhost:9000 ──> Reports
                                      API ──> Database
~~~

Nhược điểm thường gặp:

- Browser cần biết nhiều host/port, dễ sai giữa dev, CI và staging.
- Nếu frontend chạy ở một origin khác API, browser có thể áp dụng chính sách CORS.
- Nhiều service phải publish host port không cần thiết.
- Khó tập trung TLS, logging, giới hạn request hoặc định tuyến theo path/hostname.
- Có thể vô tình publish một service nội bộ vốn không cần truy cập trực tiếp từ host.

### Khi có reverse proxy

~~~mermaid
flowchart LR
    Browser["Browser / curl"]
    Host["127.0.0.1:8080<br/>cổng host được publish"]
    Gateway["gateway:80<br/>Nginx"]
    Static["Static site<br/>/usr/share/nginx/html"]
    API["api:8000<br/>Python API"]
    Reports["reports:9000<br/>Python Reports"]
    DB["db:3306<br/>MariaDB + volume"]

    Browser --> Host --> Gateway
    Gateway -->|"/"| Static
    Gateway -->|"/api/*"| API
    Gateway -->|"/reports/*"| Reports
    Reports -->|"HTTP nội bộ"| API
    API -->|"SQL, network dữ liệu"| DB
~~~

Trong mô hình này, một client gọi:

| URL mà client thấy | Nginx xử lý | Đích thực tế |
|---|---|---|
| `GET /` | Phục vụ file tĩnh | `site/index.html` gắn vào Nginx. |
| `GET /api/orders` | Reverse proxy đến API | `GET http://api:8000/orders`. |
| `POST /api/orders` | Chuyển HTTP method/body | `POST http://api:8000/orders`. |
| `GET /reports/summary` | Reverse proxy đến Reports | `GET http://reports:9000/summary`. |
| `GET /assets/logo.svg` | Phục vụ file tĩnh nếu tồn tại | `site/assets/logo.svg`; thiếu thì 404. |

**Một điểm vào không có nghĩa một container làm mọi việc.** Nginx giữ vai trò HTTP entrypoint; ứng dụng API vẫn xử lý nghiệp vụ; Reports có trách nhiệm tổng hợp; database quản lý dữ liệu và transaction.

## 2. Quy tắc định tuyến: path, upstream và tên service

Trong Docker Compose, tên service là địa chỉ logic được Docker DNS cung cấp trong **network chung**. Nếu Nginx và API cùng nối vào `app_net`, Nginx có thể gọi `http://api:8000`. `8000` là cổng **bên trong container API**, không phải host port 8080.

### Không dùng `localhost` của gateway để tìm API

Cấu hình sai:

~~~nginx
location /api/ {
    proxy_pass http://localhost:8000/;
}
~~~

Ở đây `localhost` trỏ về **container gateway đang chạy Nginx**, không trỏ tới container API. Nếu Nginx không có tiến trình nào lắng nghe cổng 8000, request có thể nhận `502 Bad Gateway`.

Cấu hình đúng về nguyên tắc:

~~~nginx
location /api/ {
    proxy_pass http://api:8000/;
}
~~~

Điều kiện: service `api` phải tồn tại, sẵn sàng lắng nghe `0.0.0.0:8000` trong container và **cùng network phù hợp** với gateway.

### Không dựa vào IP container cố định

Một container có thể đổi IP sau khi bị recreate. Compose cho phép service được tìm theo tên logic trong network tương ứng. Thay vì ghi IP như `172.20.0.5` trong config Nginx, dùng hostname `api`.

Tuy nhiên, **Docker DNS có thể cập nhật IP mà tiến trình Nginx vẫn giữ địa chỉ upstream đã phân giải từ lúc tải config**. Vì thế DNS service name giúp tránh hard-code IP trong file cấu hình, nhưng bạn vẫn cần thiết kế việc Nginx re-resolve/reload khi upstream được recreate. Phần xử lý sẽ được phân tích riêng ở cuối bài.

## 3. Dấu `/` cuối `location` và `proxy_pass` quyết định URL backend

Đây là một nguồn lỗi phổ biến khi reverse proxy một API dưới tiền tố `/api/`.

### Trường hợp dùng trong lab

~~~nginx
location /api/ {
    proxy_pass http://api:8000/;
}
~~~

Với dạng trên, Nginx thay phần path khớp `/api/` bằng `/` của `proxy_pass`:

~~~text
Client:  GET /api/orders
                     │
                     ▼
Backend: GET /orders
~~~

Vì backend trong lab **định nghĩa route `/orders`**, đây là cấu hình mong muốn.

### Trường hợp thiếu dấu `/` sau upstream

~~~nginx
location /api/ {
    proxy_pass http://api:8000;
}
~~~

Khi `proxy_pass` không có URI/path đi kèm, Nginx thường chuyển tiếp request URI đến upstream thay vì bỏ prefix theo cách trên. Với `GET /api/orders`, backend có thể nhận `/api/orders` và trả `404` nếu code chỉ có route `/orders`.

| Khai báo trong Nginx | URL client | Path upstream thường nhận |
|---|---|---|
| `location /api/` + `proxy_pass http://api:8000/;` | `/api/orders` | `/orders` |
| `location /api/` + `proxy_pass http://api:8000;` | `/api/orders` | `/api/orders` |
| `location /reports/` + `proxy_pass http://reports:9000/;` | `/reports/summary` | `/summary` |

Quy tắc thực tế của Nginx còn phụ thuộc việc có rewrite, regex location hoặc biến trong `proxy_pass`. Không nên áp dụng bảng này một cách máy móc cho cấu hình phức tạp hơn. Khi thay đổi route, hãy kiểm tra request thật và log của upstream.

### Xử lý client truy cập đúng `/api` hoặc `/reports`

Location `/api/` chỉ rõ tiền tố có slash. Để tránh mơ hồ, lab có redirect riêng:

~~~nginx
location = /api {
    return 308 /api/;
}

location = /reports {
    return 308 /reports/;
}
~~~

`308` giữ method/body theo ngữ nghĩa HTTP của redirect tốt hơn so với một số client gặp redirect chuyển POST thành GET. Dù vậy, API client vẫn nên sử dụng **đường dẫn chuẩn** thay vì dựa vào redirect để sửa request.

## 4. Sơ đồ network và giới hạn quyền giữa các tầng

Stack lab có hai network:

~~~mermaid
flowchart TB
    Client["Host/browser<br/>127.0.0.1:8080"]
    subgraph AppNet["app_net — mạng HTTP nội bộ"]
      Gateway["gateway<br/>Nginx :80"]
      API["api<br/>Python :8000"]
      Reports["reports<br/>Python :9000"]
      Smoke["smoke<br/>profile tests"]
    end
    subgraph DataNet["data_net — internal: true"]
      APIDB["api<br/>cùng service"]
      DB["db<br/>MariaDB :3306"]
    end

    Client -->|"ports chỉ tại gateway"| Gateway
    Gateway --> API
    Gateway --> Reports
    Smoke --> Gateway
    Reports --> API
    API --- APIDB
    APIDB --> DB
~~~

**API là cùng một container nối hai network**, dù sơ đồ vẽ hai nút để dễ nhìn. Nginx và Reports chỉ nối `app_net`; database chỉ nối `data_net` và không publish host port. Reports phải gọi API để lấy dữ liệu tổng hợp, không có lý do nhận mật khẩu SQL.

Các ranh giới cần giữ rõ:

- **`ports`**: publish một container port ra địa chỉ host. Chỉ gateway có `ports` trong lab.
- **`networks`**: cho các service chia sẻ đường giao tiếp và DNS nội bộ. Không tạo quyền ứng dụng hoặc chứng nhận an toàn.
- **`internal: true`**: có thể hạn chế kết nối ra ngoài từ network `data_net` theo cơ chế Docker, nhưng **không phải firewall toàn năng** hay biện pháp chống người có quyền quản trị Docker.
- **`secrets`**: cấp credential SQL cho API/DB; Nginx và Reports **không nhận** secret database.
- **`volumes`**: giữ dữ liệu MariaDB bền vững; khác với cấp secret và không tự thay backup.
- **`healthcheck` và `depends_on`**: điều phối trạng thái sẵn sàng khi khởi động; không đảm bảo các kết nối hoặc truy vấn sẽ luôn thành công về sau.

### Vì sao không publish DB port?

Browser không cần nói chuyện với MariaDB. API kết nối bằng `db:3306` trên `data_net`. Thêm `ports: ["3306:3306"]` vào DB chỉ để Nginx hoạt động là sai nhu cầu, tăng bề mặt tiếp xúc và dễ gây xung đột port host.

Nếu người quản trị cần truy cập DB trong môi trường khác, phải thiết kế đường quản trị riêng, xác thực SQL, quyền tối thiểu, network policy và audit phù hợp; không dùng port công cộng mặc định.

## 5. Lab hoàn chỉnh: Nginx + trang tĩnh + API + Reports + MariaDB

Bài lab này phục vụ nhiều thành phần qua **một gateway HTTP duy nhất**:

- Trang HTML được Nginx phục vụ từ thư mục `site`.
- API Python cung cấp `GET /orders`, `POST /orders`, `GET /healthz` và thực sự truy vấn MariaDB.
- Reports Python gọi API qua `http://api:8000/orders` để tổng hợp số đơn theo trạng thái.
- MariaDB khởi tạo bảng và dữ liệu demo trong **volume mới**.
- Một job `smoke` có profile `tests` gọi **gateway** và kiểm tra các đường đi thật.
- Secret được cấp cho API và DB theo nhu cầu; không để mật khẩu trong YAML.

Không cần cài Python hoặc MariaDB trên host để chạy các container; cần Docker Engine/Compose, khả năng pull image và một công cụ tạo file.

### 5.1. Cấu trúc project

~~~text
multi-tier-proxy-lab/
├── compose.yaml
├── .env
├── .gitignore
├── nginx/
│   └── default.conf
├── site/
│   └── index.html
├── api/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
├── reports/
│   └── app.py
├── db/
│   └── init/
│       └── 01-seed.sql
└── secrets/
    ├── db_password.txt
    └── db_root_password.txt
~~~

### 5.2. Chuẩn bị file secrets

Ví dụ Bash trên Linux/macOS/WSL với OpenSSL:

~~~bash
mkdir -p nginx site api reports db/init secrets
umask 077
openssl rand -hex 24 > secrets/db_password.txt
openssl rand -hex 24 > secrets/db_root_password.txt
~~~

Trên Windows/PowerShell, tạo hai file UTF-8 chứa giá trị ngẫu nhiên riêng bằng công cụ quản lý secrets phù hợp và thiết lập ACL để không lộ với người không liên quan. Không dùng password demo cố định để triển khai ra internet.

Tạo `.gitignore`:

~~~gitignore
secrets/
.env.local
__pycache__/
*.pyc
~~~

Và `.env` chỉ chứa giá trị không nhạy cảm:

~~~dotenv
WEB_PORT=8080
~~~

`.gitignore` không mã hóa file và không thu hồi mật khẩu đã từng commit. Đối với dự án thật, kiểm soát secret source/CI, rotate và audit theo quy trình riêng.

## 6. Cấu hình Nginx gateway

### 6.1. File `nginx/default.conf`

~~~nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    # Không nhập nhằng /api với /api/.
    location = /api {
        return 308 /api/;
    }

    # /api/orders ở client trở thành /orders tại Python API.
    location /api/ {
        proxy_pass http://api:8000/;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 3s;
        proxy_read_timeout 15s;
    }

    location = /reports {
        return 308 /reports/;
    }

    # /reports/summary trở thành /summary tại Reports.
    location /reports/ {
        proxy_pass http://reports:9000/;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 3s;
        proxy_read_timeout 15s;
    }

    # File asset không tồn tại phải trả 404, không trả nhầm HTML.
    location /assets/ {
        try_files $uri =404;
        expires 1h;
    }

    # Trang chủ và fallback cho những đường frontend client-side.
    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

Một vài lựa chọn quan trọng:

- `root` và `try_files` cho phép Nginx **phục vụ file tĩnh trực tiếp** mà không cần một frontend development server.
- Hai prefix `/api/` và `/reports/` đứng riêng để request API không rơi vào fallback HTML.
- `proxy_pass http://api:8000/;` và `proxy_pass http://reports:9000/;` dùng hostname Compose nội bộ và path thay thế phù hợp backend.
- `proxy_set_header Host` và `X-Forwarded-*` truyền một số thông tin về request gốc. Backend phải có quy tắc **tin cậy proxy nào** nếu dùng các header đó để suy ra IP, HTTPS hoặc quyền người dùng.
- `proxy_connect_timeout` giới hạn thời gian thiết lập kết nối upstream; `proxy_read_timeout` giới hạn thời gian chờ giữa các lần đọc response theo ngữ nghĩa Nginx. Chúng không phải thời gian chờ tổng cho toàn bộ một HTTP request.
- `/assets/` trả `404` khi thiếu file; không phục vụ nhầm `index.html` với Content-Type/ý nghĩa không đúng.

Vì đây là local lab, Nginx chỉ lắng nghe HTTP port 80 **bên trong** container; mapping Compose sẽ giới hạn cổng host tại `127.0.0.1`. Production thường cần TLS, chứng chỉ được quản lý an toàn, redirect HTTP→HTTPS và cấu hình proxy trước gateway nếu có cloud load balancer.

### 6.2. File `site/index.html`

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Compose multi-tier</title>
  <style>
    body { font: 16px/1.5 system-ui, sans-serif; max-width: 780px;
           margin: 2rem auto; padding: 0 1rem; }
    pre { padding: 1rem; background: #f3f4f6; white-space: pre-wrap; }
    button { padding: .55rem 1rem; }
  </style>
</head>
<body>
  <h1>Compose multi-tier</h1>
  <p>Một điểm vào Nginx cho trang tĩnh, API và báo cáo.</p>
  <button id="refresh" type="button">Tải lại dữ liệu</button>
  <h2>Đơn hàng qua /api/orders</h2>
  <pre id="orders">Đang tải...</pre>
  <h2>Báo cáo qua /reports/summary</h2>
  <pre id="summary">Đang tải...</pre>

  <script>
    async function getJson(path) {
      const response = await fetch(path);
      if (!response.ok) {
        throw new Error(path + " returned HTTP " + response.status);
      }
      return await response.json();
    }

    async function refresh() {
      for (const [path, elementId] of [
        ["/api/orders", "orders"],
        ["/reports/summary", "summary"]
      ]) {
        const element = document.getElementById(elementId);
        try {
          const data = await getJson(path);
          element.textContent = JSON.stringify(data, null, 2);
        } catch (error) {
          element.textContent = "Lỗi: " + error.message;
        }
      }
    }

    document.getElementById("refresh").addEventListener("click", refresh);
    refresh();
  </script>
</body>
</html>
~~~

Ở đây, JavaScript gọi **đường dẫn tương đối theo origin hiện tại**: `/api/orders` và `/reports/summary`. Vì browser cũng tải `/` từ cùng scheme/host/port, lab không cần thiết lập CORS riêng cho hai API.

Mã sử dụng `textContent` để hiển thị JSON, không chèn chuỗi nhận từ backend bằng `innerHTML`. Đây là cách giảm rủi ro XSS cho ví dụ đơn giản, nhưng **không biến một ứng dụng không có xác thực thành an toàn**.

## 7. Python API thực hiện truy vấn MariaDB thật

### 7.1. `api/requirements.txt`

~~~text
PyMySQL==1.1.1
~~~

`PyMySQL` là driver Python để kết nối MariaDB/MySQL. Việc pin một package trực tiếp giúp lab rõ ràng, nhưng chưa phải lockfile đầy đủ/hashes hoặc pin base image digest để đạt tái hiện bit-for-bit trong môi trường sản xuất.

### 7.2. `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY app.py /app/app.py

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
~~~

Chúng ta `COPY` requirements trước mã nguồn để build cache có thể giữ bước cài dependency nếu chỉ sửa `app.py`. `EXPOSE` là metadata về cổng trong image, **không publish** cổng đó ra host.

### 7.3. `api/app.py`

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import json
import os

import pymysql
from pymysql.cursors import DictCursor

DB_PASSWORD = Path(
    os.environ["DB_PASSWORD_FILE"]
).read_text(encoding="utf-8").strip()


def open_db():
    return pymysql.connect(
        host=os.environ.get("DB_HOST", "db"),
        port=int(os.environ.get("DB_PORT", "3306")),
        user=os.environ["DB_USER"],
        password=DB_PASSWORD,
        database=os.environ["DB_NAME"],
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=True,
        connect_timeout=3,
        read_timeout=5,
        write_timeout=5,
    )


def list_orders():
    conn = open_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, item, status FROM orders ORDER BY id"
            )
            return cursor.fetchall()
    finally:
        conn.close()


def check_db():
    conn = open_db()
    try:
        with conn.cursor() as cursor:
            # Kiểm tra cả schema demo, không chỉ cổng TCP DB.
            cursor.execute("SELECT COUNT(*) AS total FROM orders")
            return cursor.fetchone()["total"]
    finally:
        conn.close()


def add_order(item):
    conn = open_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO orders (item, status) VALUES (%s, %s)",
                (item, "pending"),
            )
            return cursor.lastrowid
    finally:
        conn.close()


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        try:
            if path == "/healthz":
                check_db()
                self.respond(200, {"status": "ready"})
            elif path == "/orders":
                self.respond(200, {"orders": list_orders()})
            else:
                self.respond(404, {"error": "not found"})
        except (pymysql.MySQLError, OSError) as exc:
            print("DB read failure:", type(exc).__name__, flush=True)
            self.respond(503, {"error": "database unavailable"})

    def do_POST(self):
        if urlsplit(self.path).path != "/orders":
            self.respond(404, {"error": "not found"})
            return

        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 2048:
                self.respond(400, {"error": "invalid body size"})
                return

            data = json.loads(self.rfile.read(size))
            item = data.get("item") if isinstance(data, dict) else None
            if not isinstance(item, str) or not 1 <= len(item) <= 80:
                self.respond(400, {"error": "invalid item"})
                return

            new_id = add_order(item)
            self.respond(
                201, {"id": new_id, "item": item, "status": "pending"}
            )
        except (ValueError, UnicodeDecodeError):
            self.respond(400, {"error": "invalid JSON or length"})
        except (pymysql.MySQLError, OSError) as exc:
            print("DB write failure:", type(exc).__name__, flush=True)
            self.respond(503, {"error": "database unavailable"})

    def log_message(self, fmt, *args):
        print("api:", fmt % args, flush=True)


if __name__ == "__main__":
    print("API listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

**Giải thích:**

- API lắng nghe `0.0.0.0:8000` để Nginx trong container khác truy cập được. Nếu API chỉ bind `127.0.0.1:8000` bên trong chính container, gateway thường không thể kết nối qua network Compose.
- `DB_HOST=db` là tên service MariaDB ở `data_net`. API kết nối bằng Docker DNS; không dùng host port hoặc IP container cố định.
- `DB_PASSWORD_FILE` chỉ chứa **đường dẫn secret mount**, không phải password plaintext. API chủ động đọc file; Compose không tự chuyển `_FILE` thành nội dung credential cho mọi ứng dụng.
- `GET /healthz` thực hiện `SELECT COUNT(*) FROM orders`. Vì vậy healthcheck API chỉ pass khi database nhận kết nối với đúng user và bảng demo đã tồn tại. Healthcheck DB riêng chỉ đo readiness theo script MariaDB; API readiness kiểm tra điều kiện của chính API.
- `INSERT` sử dụng placeholder SQL `%s` với parameters riêng, tránh nối item không đáng tin trực tiếp vào câu SQL.
- `POST /orders` cố ý **không có authentication** trong lab. Chỉ dùng cục bộ với dữ liệu demo; API nhận thao tác ghi trong production cần xác thực/phân quyền, giới hạn request, kiểm soát input, log và bảo vệ CSRF phù hợp kiến trúc.
- Mỗi request trong ví dụ mở/đóng connection để dễ hiểu; production có thể dùng connection pool, framework server, graceful shutdown, transaction và observability phù hợp.
- Secret được đọc một lần khi process bắt đầu; khi rotate credential phải cập nhật DB và khởi động/reload consumer một cách có kiểm soát, không chỉ sửa file secret.

## 8. Service Reports chỉ gọi API, không truy vấn SQL

Service Reports minh họa một tầng khác: nó tạo báo cáo từ **hợp đồng HTTP nội bộ của API**, thay vì tự nhận quyền truy cập MariaDB.

### 8.1. `reports/app.py`

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import urlopen
from urllib.parse import urlsplit
import json
import os

API_BASE = os.environ.get("API_BASE", "http://api:8000").rstrip("/")


def summarize():
    with urlopen(API_BASE + "/orders", timeout=4) as response:
        data = json.load(response)

    orders = data["orders"]
    counts = {}
    for order in orders:
        status = order["status"]
        counts[status] = counts.get(status, 0) + 1

    return {"total": len(orders), "by_status": counts}


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/healthz":
            self.respond(200, {"status": "running"})
            return

        if path != "/summary":
            self.respond(404, {"error": "not found"})
            return

        try:
            self.respond(200, summarize())
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print("Report upstream failure:", type(exc).__name__, flush=True)
            self.respond(503, {"error": "API unavailable"})

    def log_message(self, fmt, *args):
        print("reports:", fmt % args, flush=True)


if __name__ == "__main__":
    print("Reports listening on 0.0.0.0:9000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 9000), Handler).serve_forever()
~~~

Reports nhận `API_BASE=http://api:8000` từ environment runtime. Nó **không cần** `DB_HOST`, `db_password` hoặc network `data_net`.

Phân biệt hai phép kiểm tra:

- `GET /healthz` của Reports chỉ chứng minh **HTTP process của Reports còn phục vụ** (liveness nông), chưa kiểm tra được API.
- `GET /summary` mới gọi API để tổng hợp. Nếu API/DB hỏng, Reports có thể vẫn healthy nhưng `/summary` trả 503. Smoke test sẽ kiểm tra luồng **gateway → Reports → API → DB** thay vì chỉ tin health status.

## 9. MariaDB seed và dữ liệu bền vững

### 9.1. File `db/init/01-seed.sql`

~~~sql
CREATE DATABASE IF NOT EXISTS app;
USE app;

CREATE TABLE IF NOT EXISTS orders (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    item VARCHAR(80) NOT NULL,
    status VARCHAR(24) NOT NULL
);

INSERT INTO orders (item, status) VALUES
    ('Notebook', 'pending'),
    ('Keyboard', 'done');
~~~

Docker image MariaDB chính thức sử dụng cơ chế xử lý file trong `/docker-entrypoint-initdb.d/` khi **khởi tạo datadir mới theo cơ chế entrypoint**. Điều quan trọng:

- Script khởi tạo bảng và dữ liệu demo trên volume rỗng.
- Nếu volume DB **đã có dữ liệu từ lần chạy trước**, việc sửa `01-seed.sql` hoặc restart container thường **không khiến seed script tự chạy lại**.
- Không dựa vào seed script như cơ chế migration database production. Dùng migration tool và quy trình schema version/rollback riêng.
- Lệnh `docker compose down -v` có thể xóa volume và khiến DB khởi tạo lại từ đầu khi `up`, nhưng **đó là xóa dữ liệu**, chỉ được làm với lab disposable đã xác nhận.

Dữ liệu DB nằm tại `/var/lib/mysql` trong named volume. File seed SQL nằm trên host và mount read-only vào container DB; nó không phải nơi lưu dữ liệu giao dịch lâu dài.

## 10. File `compose.yaml` đầy đủ

~~~yaml
name: multi-tier-proxy-lab

services:
  gateway:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
      - ./site:/usr/share/nginx/html:ro
    networks:
      - app_net
    depends_on:
      api:
        condition: service_healthy
      reports:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: multi-tier-proxy-api:local
    environment:
      DB_HOST: db
      DB_PORT: "3306"
      DB_NAME: app
      DB_USER: app
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    networks:
      - app_net
      - data_net
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 8
      start_period: 10s

  reports:
    image: python:3.12-alpine
    working_dir: /srv
    command: ["python", "-u", "/srv/app.py"]
    environment:
      API_BASE: http://api:8000
    volumes:
      - ./reports/app.py:/srv/app.py:ro
    networks:
      - app_net
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9000/healthz', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

  db:
    image: mariadb:11.4
    environment:
      MARIADB_DATABASE: app
      MARIADB_USER: app
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
      - ./db/init/01-seed.sql:/docker-entrypoint-initdb.d/01-seed.sql:ro
    networks:
      - data_net
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

  smoke:
    image: python:3.12-alpine
    profiles: ["tests"]
    networks:
      - app_net
    depends_on:
      gateway:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import json
        from urllib.request import urlopen

        with urlopen("http://gateway/", timeout=5) as response:
            assert b"Compose multi-tier" in response.read()

        with urlopen("http://gateway/api/orders", timeout=5) as response:
            orders = json.load(response)["orders"]
            assert any(order["item"] == "Notebook" for order in orders)

        with urlopen("http://gateway/reports/summary", timeout=5) as response:
            report = json.load(response)
            assert report["total"] >= 2
            assert "by_status" in report

        print("smoke passed")

networks:
  app_net:
  data_net:
    internal: true

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

### Đọc cấu hình theo trách nhiệm

| Thành phần | Network | Có host `ports`? | Secret grant | Dữ liệu/health |
|---|---|---|---|---|
| `gateway` | `app_net` | Có, `127.0.0.1:8080 → :80` | Không | Static files + config mount read-only; healthcheck GET `/`. |
| `api` | `app_net` và `data_net` | Không | `db_password` | SQL trên DB; healthcheck truy vấn bảng orders. |
| `reports` | `app_net` | Không | Không | Gọi API HTTP; healthcheck process HTTP riêng. |
| `db` | `data_net` (internal) | Không | `db_password` và `db_root_password` | Named volume `db_data`; healthcheck MariaDB. |
| `smoke` | `app_net` | Không | Không | Job kiểm tra gateway, API và Reports khi được yêu cầu. |

**Không cần `ports` tại API, Reports hoặc DB.** Các container cùng network truy cập trực tiếp **container port**. `EXPOSE` hay `expose` cũng không bắt buộc để service liên lạc qua user-defined network; chúng chủ yếu mô tả cổng và không tương đương publish host port.

### Thứ tự phụ thuộc

~~~mermaid
flowchart TD
    DB["db<br/>MariaDB healthy"]
    API["api<br/>SELECT orders healthy"]
    Reports["reports<br/>HTTP process healthy"]
    Gateway["gateway<br/>Nginx healthy"]
    Smoke["smoke<br/>one-shot test"]
    DB -->|"service_healthy"| API
    API -->|"service_healthy"| Reports
    API -->|"service_healthy"| Gateway
    Reports -->|"service_healthy"| Gateway
    Gateway -->|"service_healthy"| Smoke
~~~

`depends_on` giúp điều phối **thời điểm startup**, không tự sửa mọi kết nối sau khi container bị recreate hoặc dependency crash. Code ứng dụng thực tế cần retry/reconnect, và gateway cần cách cập nhật upstream DNS khi endpoint thay đổi.

## 11. Dựng stack và kiểm tra từng tầng

### 11.1. Kiểm tra trước khi chạy

Từ thư mục `multi-tier-proxy-lab`:

~~~bash
docker compose version
docker compose config -q
docker compose config
docker compose config --services
~~~

Trong output hiệu lực, xác nhận:

- Host mapping chỉ có tại `gateway`.
- `api` nằm trên cả `app_net` và `data_net`; `db` chỉ trên `data_net`.
- `db_password` chỉ được cấp cho API và DB; root password chỉ cho DB.
- `proxy_pass` **không phải nội dung của `docker compose config`** vì nằm trong file Nginx mount; cần kiểm tra file riêng bằng `nginx -t` sau khi container có thể chạy.
- Biến `WEB_PORT` được nội suy đúng theo `.env`/shell.

Lưu ý lệnh `config` có thể hiện những environment/args đã nội suy của project; đừng đưa output chứa credential lên log công khai trong hệ thống thật.

### 11.2. Khởi động

~~~bash
docker compose up -d --build
docker compose ps -a
docker compose logs --tail=100 db api reports gateway
~~~

Với volume MariaDB mới, giai đoạn khởi tạo database và seed có thể mất thời gian. Dựa vào healthcheck và logs thay vì chỉ ngủ một khoảng `sleep 30` cố định.

Một diễn tiến hợp lý:

1. Compose tạo network, volume và các container phụ thuộc.
2. MariaDB khởi tạo datadir, account `app`, database và chạy `01-seed.sql` khi volume rỗng.
3. API được khởi động sau khi DB healthy; chính healthcheck API thử SQL đọc bảng `orders`.
4. Reports khởi động sau khi API healthy; Reports healthcheck xác nhận HTTP process của nó.
5. Nginx gateway khởi động khi API/Reports đã đạt điều kiện; Nginx đọc config và phân giải upstream qua `app_net`.
6. Service `smoke` chưa chạy bởi vì nó thuộc profile `tests`.

`docker compose up -d` thành công không chứng minh toàn bộ luồng trình duyệt đúng; hãy thực hiện các phép thử HTTP phía sau.

### 11.3. Kiểm tra cấu hình Nginx đang nạp

~~~bash
docker compose exec -T gateway nginx -t
docker compose exec -T gateway nginx -T
~~~

`nginx -t` kiểm tra cú pháp/cấu hình có thể nạp; `nginx -T` in cấu hình hiệu lực và hữu ích khi nghi một file config không được mount đúng. Nhưng chúng **không thay thế request thật**. Trong production, output `nginx -T` có thể chứa thông tin endpoint, đường dẫn, thậm chí bí mật nếu cấu hình viết sai; lọc trước khi chia sẻ.

Nếu Nginx không start vì config lỗi, `exec` không hoạt động được; đọc:

~~~bash
docker compose ps -a
docker compose logs --tail=100 gateway
~~~

Và sửa file `nginx/default.conf` trên host rồi đưa gateway chạy lại bằng lệnh Compose thích hợp. Đừng sửa file bên trong container rồi kỳ vọng thay đổi tồn tại qua recreate.

### 11.4. Kiểm tra một điểm vào từ host

Với `WEB_PORT=8080`:

~~~bash
docker compose port gateway 80

curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/api/orders
curl -i http://127.0.0.1:8080/reports/summary
~~~

Kỳ vọng:

- `GET /` trả HTTP 200 và HTML chứa `Compose multi-tier`.
- `GET /api/orders` trả JSON với hai đơn seed `Notebook` và `Keyboard`.
- `GET /reports/summary` trả JSON có `total: 2` và phân bố `pending`/`done` nếu volume mới rỗng trước khi seed.
- Không cần truy cập host port 8000, 9000 hoặc 3306; đó là các cổng nội bộ của container.

Nếu `WEB_PORT` được đổi, ví dụ 8081, dùng kết quả `docker compose port gateway 80` và thay URL host. Không đổi URL Nginx upstream thành `api:8081`; backend vẫn nghe `8000` trong network Compose.

### 11.5. Kiểm tra POST đi qua proxy và dữ liệu được giữ

Gửi một đơn demo qua **gateway**, không gọi thẳng API:

~~~bash
curl -i \
  -X POST \
  -H 'Content-Type: application/json' \
  -d '{"item":"Pen"}' \
  http://127.0.0.1:8080/api/orders
~~~

Kỳ vọng HTTP `201`, body JSON chứa một `id` mới và `status: pending`.

Sau đó:

~~~bash
curl -fsS http://127.0.0.1:8080/api/orders
curl -fsS http://127.0.0.1:8080/reports/summary
~~~

Kết quả `/api/orders` có thêm đơn `Pen` và `/reports/summary` tăng `total` tương ứng. Điều này chứng minh nhiều tầng đã phối hợp:

~~~text
POST /api/orders (host)
  → Nginx gateway /api/ strip prefix
  → API /orders
  → SQL INSERT MariaDB
  → named volume db_data

GET /reports/summary (host)
  → Nginx gateway /reports/ strip prefix
  → Reports /summary
  → Reports HTTP GET api:8000/orders
  → API SQL SELECT MariaDB
  → Reports tổng hợp JSON
~~~

**Đây là phép thử nghiệp vụ sâu hơn healthcheck gateway.** Gateway có thể healthy vì GET `/` trả HTML, ngay cả khi API/DB không còn hoạt động.

### 11.6. Chạy smoke test trên network nội bộ

~~~bash
docker compose --profile tests run --rm -T smoke
~~~

Kỳ vọng:

~~~text
smoke passed
~~~

Job `smoke` gọi gateway bằng hostname `gateway` trong `app_net`, kiểm tra HTML, API và Reports. Điều kiện `depends_on.gateway: service_healthy` giúp điều phối startup, còn **assertions** trong job mới quyết định test có pass hay không.

Có thể chạy job trực tiếp:

~~~bash
docker compose run --rm -T smoke
~~~

Với bản Compose hỗ trợ nhắm đích service có profile, service smoke có thể chạy dù bạn không bật profile qua flag. Profiles là công cụ lựa chọn service, không phải quyền truy cập bảo mật.

## 12. Kiểm tra luồng nội bộ và phát hiện nhầm network/port

Khi request từ host đến gateway thất bại, cần xác định **lỗi ở tầng nào**.

### 12.1. Gateway gọi API và Reports bằng DNS nội bộ

Với image Nginx Alpine có BusyBox `wget` phù hợp:

~~~bash
docker compose exec -T gateway \
  wget -q -O - http://api:8000/healthz

docker compose exec -T gateway \
  wget -q -O - http://reports:9000/summary
~~~

Nếu gateway truy cập upstream nội bộ được nhưng host `curl :8080` vẫn lỗi, ưu tiên điều tra port mapping, Nginx `location`, `proxy_pass`, response headers hoặc host firewall.

Nếu gateway không truy cập được `api:8000`, kiểm tra:

~~~bash
docker compose config
docker compose ps -a
docker compose logs --tail=100 api gateway
~~~

Xác minh cả hai service nối `app_net`, API đang lắng nghe `0.0.0.0:8000` và không bị crash.

### 12.2. API gọi database qua `data_net`

Chạy phép kiểm tra DNS/TCP từ API:

~~~bash
docker compose exec -T api python -c \
  "import socket; print(socket.gethostbyname('db'))"

docker compose exec -T api python -c \
  "import socket; s=socket.create_connection(('db',3306), timeout=3); print('db TCP reachable'); s.close()"
~~~

Hai phép thử chỉ chứng minh DNS và kết nối TCP. Với lab này, `GET /healthz` của API còn thực hiện **SELECT thật** bằng credential `app`, nhờ đó kiểm tra cả cơ sở dữ liệu/bảng.

### 12.3. Reports không nên cần đường SQL trực tiếp

Reports nằm trên `app_net`, có `API_BASE=http://api:8000`. Nó không nối `data_net`, không được cấp DB password và không gọi `db:3306`. Nếu Reports yêu cầu credential root DB để tính số đơn, đó là dấu hiệu phân tầng quyền chưa tốt.

**Nhưng đừng suy ra network là lớp authorization duy nhất.** Reports có thể truy cập API, vì vậy API phải tự áp dụng authentication/authorization với những endpoint nhạy cảm trong sản phẩm thật. Network separation giảm đường kết nối trực tiếp, không thay bảo mật ứng dụng.

## 13. Kiểm tra độ bền dữ liệu và hiểu giới hạn của seed

Dùng:

~~~bash
docker compose down
docker compose up -d --build
curl -fsS http://127.0.0.1:8080/api/orders
~~~

Theo hành vi mặc định, `down` dừng/xóa container và network thuộc project nhưng **giữ named volume `db_data`**. Đơn `Pen` đã được INSERT trước đó vẫn phải tồn tại nếu volume đúng và dữ liệu DB được ghi thành công.

Nếu kết quả là hai đơn seed ban đầu nhưng mất `Pen`, điều tra:

- Volume có bị xóa bởi `down -v`, prune hoặc thao tác quản trị khác?
- Project name/volume name có đổi giữa hai lần chạy?
- MariaDB có được mount đúng `db_data:/var/lib/mysql`?
- Có đang kết nối nhầm database hoặc Docker context khác không?
- Request POST trước đó có thực sự trả 201 và commit SQL hay không?

**Không** chạy `docker compose down -v` chỉ để “cho seed SQL chạy lại” khi dữ liệu đang cần giữ. Trong production, cần backup, kiểm tra restore, migration và chính sách retention.

## 14. Reverse proxy không tự giải quyết readiness hoặc lỗi upstream sau startup

### 14.1. Healthcheck gateway có thể healthy khi API lỗi

Gateway healthcheck trong lab gọi `http://127.0.0.1/` — Nginx phục vụ file HTML. Nếu API hoặc MariaDB bị lỗi sau khi gateway đã bắt đầu:

- `GET /` có thể vẫn trả 200.
- `GET /api/orders` có thể trả 502 nếu Nginx không kết nối được tới API, hoặc 503 nếu API trả lỗi DB.
- `GET /reports/summary` có thể trả 503 vì Reports không truy cập được API.
- `docker compose ps` vẫn có thể báo gateway healthy.

Đây là **thiết kế phân biệt health theo tầng**, không nhất thiết lỗi healthcheck. Muốn khẳng định ứng dụng toàn tuyến hoạt động, chạy smoke/integration test ở gateway.

### 14.2. `depends_on: service_healthy` chỉ giúp sắp thời điểm startup

`depends_on` không có chức năng giữ cho DB và API khỏe mãi về sau. Nếu MariaDB restart, API cần xử lý lỗi/retry, các connection pool trong ứng dụng thật cần reconnect và Reports cần xử lý HTTP 503 có kiểm soát.

Tương tự, việc backend bị recreate khiến Nginx cần cập nhật thông tin upstream trong những cấu hình dùng địa chỉ tĩnh theo tên service.

### 14.3. Vấn đề IP đổi sau khi recreate upstream

Nginx với cấu hình:

~~~nginx
proxy_pass http://api:8000/;
~~~

thường phân giải hostname khi nạp cấu hình. Nếu `api` được recreate và nhận IP container mới, DNS Docker đã biết IP mới nhưng worker Nginx có thể còn dùng IP đã phân giải trước đó. Triệu chứng: `api` healthy, service khác phân giải đúng `api`, nhưng gateway trả 502 cho đến khi Nginx reload.

Trong **lab**, có thể kiểm tra rồi reload Nginx:

~~~bash
docker compose exec -T gateway nginx -t
docker compose exec -T gateway nginx -s reload
~~~

Hoặc restart gateway có kiểm soát:

~~~bash
docker compose restart gateway
~~~

Đây là biện pháp quan sát/phục hồi của bài thực hành, **không phải chiến lược zero-downtime production**. Với backend thường xuyên scale/recreate, cân nhắc cấu hình Nginx có dynamic DNS resolution qua Docker resolver `127.0.0.11` theo phiên bản Nginx/tổ hợp `proxy_pass` phù hợp, hoặc dùng reverse proxy/service discovery hỗ trợ cập nhật endpoint động. Phải kiểm tra cả **ngữ nghĩa path rewrite** khi thay cách khai báo `proxy_pass` bằng biến — không copy một mẫu resolver rồi giả định `/api/` vẫn được bỏ prefix tự động.

## 15. Phân biệt mã HTTP lỗi theo tầng

| Kết quả quan sát | Nơi có thể sinh lỗi | Hướng điều tra |
|---|---|---|
| Host không kết nối được `127.0.0.1:8080` | Gateway không chạy, port sai/xung đột, publish/bind thất bại. | `docker compose ps -a`, `port gateway 80`, `logs gateway`. |
| `GET /` trả 200 nhưng `/api/orders` trả 502 | Nginx không kết nối được upstream API hoặc tên/IP/cổng sai. | `nginx -t`, `proxy_pass`, network, Nginx error logs, API state. |
| `/api/orders` trả 404 | Sai prefix/trailing slash; backend không có route nhận được; Nginx định tuyến sai. | Kiểm tra Nginx `location /api/` và `proxy_pass`, HTTP request trực tiếp nội bộ. |
| `/api/orders` trả 503 JSON `database unavailable` | API đã nhận request nhưng SQL/database/credential không khả dụng. | `logs api db`, SQL healthcheck, DB secrets, network `data_net`. |
| `/reports/summary` trả 503 JSON `API unavailable` | Reports không lấy được dữ liệu API hoặc API trả lỗi. | `logs reports api`, `API_BASE`, request `api:8000/orders`. |
| `/reports/summary` trả 502 | Nginx không kết nối được Reports. | `reports` state, hostname, port 9000, network `app_net`. |
| `GET /assets/missing.js` trả 404 | File static không có trong `site/assets`. | Bind mount, file path, `try_files`. |
| Browser nhận HTML ở URL API | `/api/` route không được match; fallback `index.html` hoặc proxy rewrite sai. | Kiểm tra URL, `location`, `nginx -T` và Content-Type. |
| API nhận được request nhưng `POST` trả 400 | Body JSON không hợp lệ, thiếu item hoặc sai validation. | Request `Content-Type`, body, log API; không nới validation bừa bãi. |
| Trang hiện data cũ sau POST | Browser cache/UI chưa refresh, request đến stack khác hoặc DB state khác. | Refresh frontend, `curl` trực tiếp gateway, project/context, volume và logs. |
| Mọi service healthy nhưng smoke fail | Healthcheck không kiểm tra toàn tuyến hoặc assertion nghiệp vụ thất bại. | Xem mã thoát smoke, logs và response thực. |

**Mã HTTP cho biết tầng nhìn thấy lỗi, không đủ để xác định nguyên nhân gốc.** Ví dụ 502 có thể do upstream chết, cổng sai hoặc Nginx giữ IP cũ; cần phối hợp nhiều nguồn bằng chứng.

## 16. Headers, HTTPS, authentication và CORS

### 16.1. Forwarded headers không phải nguồn sự thật tuyệt đối

Các header phổ biến:

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

Ý nghĩa:

- `Host`: cho upstream biết hostname mà client dùng với gateway.
- `X-Real-IP`: thông tin IP client theo cách proxy quan sát.
- `X-Forwarded-For`: chuỗi proxy/client IP, có thể chứa giá trị do client cung cấp trước đó.
- `X-Forwarded-Proto`: scheme HTTP/HTTPS mà gateway nhận.

Ứng dụng **không được** coi mọi `X-Forwarded-For` hoặc `X-Forwarded-Proto` từ bất kỳ request nào là đáng tin. Phải xác định trusted proxy, kiểm soát đường đi và chặn truy cập trực tiếp nếu dùng các header này để quyết định bảo mật.

### 16.2. HTTPS ở môi trường thật

Lab publish HTTP tại `127.0.0.1:8080`. Với domain công cộng, thường cần:

- Chứng chỉ TLS từ hệ thống tin cậy, renewal và lưu private key an toàn.
- Listener HTTPS ở gateway hoặc một load balancer đáng tin ở trước gateway.
- Redirect HTTP → HTTPS, HSTS khi phù hợp, và cấu hình cookie secure.
- Giới hạn giao thức/cipher theo chính sách hiện hành.
- Xác minh backend biết scheme gốc khi tạo absolute URLs/redirect.

Đừng tự thêm secret private key trực tiếp vào YAML hoặc đưa vào Git. Nếu gateway xử lý TLS, cấp đúng secret/file certificate cho gateway; điều đó **không có nghĩa gateway cũng cần DB root password**.

### 16.3. Single origin giảm nhu cầu CORS nhưng không thay authorization

Với lab, frontend `/`, API `/api/` và Reports `/reports/` đều ở **cùng origin** của browser. Do vậy phần lớn request `fetch` không gặp cross-origin request do tách port.

Tuy nhiên:

- CORS là cơ chế browser áp dụng, **không phải biện pháp xác thực người dùng**.
- API vẫn phải xác minh identity và quyền cho các thao tác đọc/ghi nhạy cảm.
- Khi dùng cookie-based authentication, cần cơ chế chống CSRF phù hợp; cùng origin không tự giải quyết mọi CSRF/XSS.
- Nếu public API có version hoặc base path khác, test URL và redirect trên gateway, không chỉ gọi upstream nội bộ.

### 16.4. Proxy timeout, body size và streaming

Không dùng `proxy_read_timeout 15s` làm tiêu chuẩn cho mọi request. Với upload lớn, streaming, long polling hay WebSocket, có thể cần chính sách riêng về:

- `client_max_body_size` và giới hạn payload ở ứng dụng.
- `proxy_read_timeout`, `proxy_send_timeout` và `proxy_connect_timeout`.
- Buffering/request streaming nếu đúng nhu cầu.
- `Upgrade` và `Connection` headers khi dùng WebSocket.
- Limits/rate limiting, logging request ID và xử lý client disconnect.

Bài này chỉ dùng HTTP GET/POST ngắn. Đừng suy luận cấu hình đã sẵn sàng cho WebSocket hoặc file upload lớn.

## 17. Khi Nginx phục vụ frontend tĩnh và khi nào proxy một frontend server?

Có hai kiến trúc frontend thường gặp.

### A. Frontend đã build ra file tĩnh

~~~text
Browser → Nginx → index.html, JS, CSS, assets
             ├→ /api/ → API
             └→ /reports/ → Reports
~~~

Trong lab, Nginx mount `./site` read-only. Với ứng dụng React/Vue/Svelte build sẵn, có thể copy dist assets vào image Nginx thông qua Dockerfile phù hợp, thay vì bind mount host path trong production.

Ưu điểm: ít process hơn, cache static assets dễ kiểm soát, không cần frontend dev server runtime. Nhược điểm: cần build frontend khi sửa mã UI (trừ quy trình dev riêng).

### B. Frontend là một service HTTP riêng

~~~text
Browser → gateway Nginx
             ├→ /        → frontend:3000
             ├→ /api/    → api:8000
             └→ /reports/→ reports:9000
~~~

Nếu dùng server-side rendering hoặc frontend dev server, Nginx có thể `proxy_pass` tới service `frontend`. Khi đó frontend cũng cần ở network chung, có healthcheck/readiness phù hợp và không nhất thiết publish cổng host.

Nhưng **không nên** thêm `ports: 3000:3000` cho frontend chỉ vì gateway cần gọi nó. Mạng Compose cho phép Nginx truy cập container port `3000` qua `frontend:3000`.

Bản lab chọn cách A để giảm số dependency mà vẫn thể hiện nhiều thành phần: static site, API, Reports và MariaDB.

## 18. Deploy/rebuild/reload và dữ liệu bền vững

### 18.1. Sửa Nginx config

Sau khi sửa `nginx/default.conf` trên host:

~~~bash
docker compose exec -T gateway nginx -t
docker compose exec -T gateway nginx -s reload
~~~

Vì file được bind mount, Nginx có thể nhìn thấy thay đổi. Nhưng **không có nghĩa Nginx tự reload khi file được sửa**: phải dùng reload/restart hoặc cơ chế tự động được thiết kế riêng. Test `nginx -t` trước khi reload để tránh đưa config lỗi vào worker mới.

Nếu container đang crash và không thể `exec`, sửa file nguồn trên host, rồi khởi động lại bằng lệnh Compose phù hợp và kiểm tra logs.

### 18.2. Sửa API Python

API source được `COPY` vào image từ `api/Dockerfile`. Đổi `api/app.py` trên host **không tự cập nhật process hiện tại**. Dùng:

~~~bash
docker compose up -d --build api
~~~

Compose sẽ build và cập nhật service theo thay đổi image/config. Nếu API bị recreate, cần chú ý Nginx upstream DNS như phần trước. Trong workflow phát triển nhanh, có thể bổ sung override riêng dùng bind mount + auto-reload/Compose Watch, nhưng phải giữ behavior HTTP/path/secret như cấu hình nền và không đưa debug server ra production.

### 18.3. Sửa seed SQL

Nếu DB có volume đã khởi tạo, sửa file `db/init/01-seed.sql` rồi `restart db` **không phải migration**. Cần một quy trình thay đổi schema/dữ liệu riêng. Chỉ khi chủ động tạo database mới với volume rỗng, init script mới được thực thi theo cơ chế entrypoint.

### 18.4. Dừng stack và xử lý named volume

~~~bash
docker compose down
~~~

Lệnh này dọn container và network theo project; named volume `db_data` thường được giữ.

~~~bash
docker compose down -v
~~~

Lệnh có `-v` có thể xóa `db_data`, dẫn đến **mất dữ liệu đơn hàng**. Chỉ dùng với môi trường lab disposable đã có quyết định dọn dữ liệu rõ ràng. Không copy lệnh dọn này vào runbook production.

## 19. Quy trình CI kiểm tra luồng nhiều tầng

Chỉ chạy `docker compose up -d` rồi tuyên bố integration test thành công là không đủ. Tốt hơn nên chạy job smoke **qua gateway** để thử đường đi giống client.

Ví dụ Bash:

~~~bash
#!/usr/bin/env bash
set -u

rc=0

docker compose config -q || rc=$?

if [ "$rc" -eq 0 ]; then
  docker compose up -d --build || rc=$?
fi

if [ "$rc" -eq 0 ]; then
  docker compose --profile tests run --rm -T smoke || rc=$?
fi

if [ "$rc" -ne 0 ]; then
  docker compose ps -a
  docker compose logs --no-color --tail=120 db api reports gateway
fi

# Chỉ dọn container/network; không mặc định xóa dữ liệu DB.
docker compose --profile tests down || true
exit "$rc"
~~~

Mục đích:

- `config -q` phát hiện lỗi Compose YAML và quan hệ.
- `up -d --build` tạo image API và dựng stack theo healthcheck.
- `smoke` gọi Nginx, API, Reports và dữ liệu DB thực tế; test trả nonzero nếu assertion thất bại.
- `rc` giữ lỗi startup/test; lệnh thu log và cleanup không che mã lỗi.
- Khi chạy CI song song, dùng project name riêng, host port riêng hoặc bỏ publish host port trong override CI nếu smoke chỉ chạy nội bộ.
- Đảm bảo secrets được cấp an toàn từ runner, không dùng mật khẩu cố định hay commit source secret.
- Mỗi job test cần dữ liệu seed/state cô lập; không dùng external volume production hoặc DB chung để “tiết kiệm thời gian”.

**Cảnh báo:** `docker compose config -q` có thể pass dù Nginx config lỗi — đó là file riêng được mount. Vì thế một pipeline kỹ hơn còn cần chạy `nginx -t` trong một container phù hợp và test đường HTTP qua gateway như bài.

## 20. Chẩn đoán theo luồng request

Khi gặp lỗi, đi từ **ngoài vào trong** thay vì restart tất cả container.

~~~mermaid
flowchart TD
    A["curl http://127.0.0.1:8080/api/orders"] --> B{"Host kết nối tới gateway?"}
    B -->|Không| C["Kiểm tra ports, gateway state,<br/>host bind và Docker context"]
    B -->|Có| D{"Gateway định tuyến đúng prefix?"}
    D -->|Không, 404/HTML| E["Kiểm tra location, proxy_pass,<br/>trailing slash, nginx -T"]
    D -->|Có| F{"Gateway kết nối được upstream?"}
    F -->|Không, 502| G["Kiểm tra hostname, app_net,<br/>upstream port và DNS stale"]
    F -->|Có| H{"API trả 200/201?"}
    H -->|Không, 503| I["Kiểm tra DB health, secrets,<br/>data_net, schema, logs"]
    H -->|Có| J["Kiểm tra JSON, DB state,<br/>Reports và smoke test"]
    J --> K{"Nghiệp vụ pass?"}
    K -->|Không| L["Kiểm tra logic/seed/transaction<br/>và query thực tế"]
    K -->|Có| M["Ghi nhận thành công<br/>đúng phạm vi phép thử"]
~~~

### Bộ lệnh nhanh

~~~bash
docker compose config -q
docker compose ps -a
docker compose logs --tail=80 gateway api reports db

docker compose port gateway 80

curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/api/orders
curl -i http://127.0.0.1:8080/reports/summary

docker compose exec -T gateway nginx -t
docker compose exec -T gateway \
  wget -q -O - http://api:8000/healthz

docker compose --profile tests run --rm -T smoke
~~~

Mỗi bước có câu hỏi cụ thể; không đổi `ports`, thêm DB password cho gateway hoặc tắt healthcheck chỉ để làm một lỗi 502 biến mất mà chưa biết nguyên nhân.

## 21. Một số lỗi thiết kế cần tránh khi thêm reverse proxy

### Lỗi 1 — Tưởng `expose` hoặc `ports` là điều kiện để service trao đổi

Nếu Nginx và API cùng user-defined network, Nginx có thể truy cập `api:8000` khi API lắng nghe phù hợp, kể cả API không có `ports` hay `expose`. `ports` chủ yếu dùng khi **host** cần truy cập trực tiếp.

### Lỗi 2 — Dùng `localhost` cho upstream trong container khác

`127.0.0.1` trong Nginx container không trỏ tới API. Dùng `api:8000` và kiểm tra network chung. Trong lab, `127.0.0.1` chỉ xuất hiện có chủ đích cho browser → host binding hoặc healthcheck bên trong **cùng container**.

### Lỗi 3 — Để SPA fallback che các API route lỗi

Nếu không khai báo `location /api/` riêng, request API có thể rơi vào `try_files ... /index.html` và trả HTTP 200 HTML. Client mong JSON sẽ lỗi parse. Test phải kiểm tra Content-Type/body, không chỉ HTTP status.

### Lỗi 4 — Cho mọi service vào network DB và cấp chung secrets

Reports chỉ cần API, gateway chỉ cần các upstream HTTP. Cấp DB root password hoặc nối gateway trực tiếp vào network DB không cần thiết làm tăng phạm vi rủi ro.

### Lỗi 5 — Giả định proxy tự tạo authentication

Reverse proxy có thể làm điểm đặt authentication, TLS, rate limit nếu cấu hình đúng, nhưng **mặc định proxy_pass không xác thực người dùng**. Endpoint ghi dữ liệu trong lab không có auth vì chỉ dùng local demo; không đưa nguyên trạng ra production.

### Lỗi 6 — Dùng `depends_on` thay cho retry và vận hành lâu dài

Backend có thể rớt mạng hoặc DB restart sau startup. `depends_on.condition: service_healthy` không tự tái tạo connection pool, không bảo đảm gateway phát hiện IP mới và không ngăn lỗi nghiệp vụ.

### Lỗi 7 — Xóa DB volume khi sửa lỗi route

Một lỗi `404` hoặc `502` thường là vấn đề route/port/upstream, không phải dữ liệu MariaDB. Đừng dùng `docker compose down -v` làm “mẹo reset tất cả” rồi mất dữ liệu.

### Lỗi 8 — Cache API nhạy cảm như asset tĩnh

`expires 1h` cho asset có thể chấp nhận khi có chiến lược versioning. Không tự áp dụng cùng chính sách cho `/api/orders` hoặc `/reports/summary` có dữ liệu người dùng, nhất là dữ liệu thay đổi hoặc cần kiểm soát quyền.

## 22. Bài tập thực hành

### Bài A — Thiết kế bảng route

Từ lab, thêm một HTTP service `notifications` lắng nghe container port 9100. Hãy thiết kế route `/notifications/` tại Nginx, network mà service cần tham gia, và quyết định có cần publish `9100` ra host không.

**Tiêu chí đạt:** Có `proxy_pass` theo đúng path backend, hostname service và network; không publish host port chỉ để gateway gọi service.

### Bài B — Sửa lỗi dấu `/` cuối

Một backend có route `GET /orders` nhưng gateway dùng:

~~~nginx
location /api/ {
    proxy_pass http://api:8000;
}
~~~

Giải thích vì sao client gọi `/api/orders` có thể nhận 404. Sửa cấu hình để backend nhận `/orders` và mô tả cách kiểm chứng qua HTTP/log.

**Đáp án định hướng:**

~~~nginx
location /api/ {
    proxy_pass http://api:8000/;
}
~~~

Sau đó `nginx -t` và request `GET /api/orders`, không kết luận chỉ từ việc Nginx khởi động thành công.

### Bài C — Kiểm tra một điểm vào

Chạy lab và ghi kết quả:

~~~bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/api/orders
curl -i http://127.0.0.1:8080/reports/summary
~~~

**Tiêu chí đạt:** Nêu được ba thành phần xử lý nội dung và chứng minh không cần host port riêng cho API/Reports.

### Bài D — Phân tích quyền database

Vì sao API được nối cả `app_net` và `data_net`, Reports chỉ `app_net`, còn DB chỉ `data_net`? Nêu ít nhất ba lý do gateway không cần DB root password.

**Tiêu chí đạt:** Phân biệt network reachability, file secret grant và xác thực SQL; không coi `internal: true` là bảo mật toàn diện.

### Bài E — Chứng minh dữ liệu bền vững

POST một đơn mới qua `/api/orders`, xác nhận Reports tổng hợp được, thực hiện `docker compose down` (không `-v`), sau đó `up -d` và kiểm tra đơn còn tồn tại.

**Tiêu chí đạt:** Hiểu dữ liệu do MariaDB lưu trong named volume, không do Nginx hoặc profile giữ lại.

### Bài F — Sửa lỗi 502 sau recreate API

Giả sử `docker compose up -d --build api` tạo lại container API với IP mới, và Nginx trả 502 dù API healthy. Đề xuất quá trình kiểm tra DNS/container state, sau đó reload Nginx như một phương pháp khôi phục lab. Với hệ thống lớn, nêu chiến lược dynamic discovery phù hợp.

**Tiêu chí đạt:** Không hard-code IP container và không tuyên bố một lần reload là giải pháp lâu dài cho mọi cách scale.

### Bài G — Thiết kế smoke test có ý nghĩa

Mở rộng smoke test để thử `POST /api/orders` với item duy nhất, kiểm tra GET trả đơn mới và Reports `total` tăng. Thiết kế cách tránh test làm bẩn môi trường có dữ liệu thật.

**Tiêu chí đạt:** Assertion end-to-end rõ ràng, dữ liệu test cô lập, không ghi đè/delete production volume.

### Bài H — Phân biệt lỗi 502, 503 và 404

Cho ba kết quả:

~~~text
GET /api/orders → 502 HTML từ Nginx
GET /api/orders → 503 JSON {"error":"database unavailable"}
GET /api/orders → 404 JSON {"error":"not found"}
~~~

Hãy giải thích mỗi loại cho biết gì và chưa cho biết gì về nguyên nhân gốc. Xác định thứ tự `config`, `ps`, `nginx -t`, `logs`, internal request và DB query cần kiểm tra.

### Bài I — Bổ sung HTTPS và authentication theo môi trường

Thiết kế cách chuyển lab thành kiến trúc staging/prod: domain, TLS/cert rotation, HTTP→HTTPS, cookie/CSRF, API auth, trusted proxy headers, rate limiting, observability và quyền DBA. Nêu rõ file secret nào gateway cần và file nào **không** cần.

**Tiêu chí đạt:** Không tin vào `proxy_pass` như cơ chế authentication hoặc tự đưa private key/plaintext DB password vào Compose YAML.

### Bài J — Chọn giữa static frontend và frontend service

So sánh Nginx phục vụ `site/index.html` từ file tĩnh với Nginx proxy đến `frontend:3000`. Đưa ra tiêu chí chọn: SSR, build artifact, vòng lặp dev, caching, healthcheck, port exposure và nhu cầu CI.

### Bài K — Sửa một pipeline false-positive

Pipeline chỉ chạy:

~~~bash
docker compose up -d --build
echo "All tiers passed"
~~~

Hãy viết lại để chạy `config -q`, khởi động stack, kiểm tra `nginx -t`, chạy smoke qua gateway, thu logs nếu fail, bảo toàn exit code và dọn project an toàn.

**Tiêu chí đạt:** Không báo PASS chỉ vì các container đã được tạo, không tự xóa volume có dữ liệu cần giữ.

## 23. Câu hỏi ôn tập

1. Reverse proxy đại diện cho phía client hay phía server? Nó khác forward proxy ở ý nghĩa nào?
2. Trong lab, vì sao browser chỉ cần biết một origin `127.0.0.1:8080`?
3. Vì sao `proxy_pass http://localhost:8000/;` sai khi Nginx và API ở hai container?
4. `/api/orders` được Nginx chuyển thành `/orders` nhờ những dấu `/` nào trong `location` và `proxy_pass`?
5. Vì sao nên dùng tên service `api` thay vì IP container cố định?
6. Nginx có thể cần reload sau khi API recreate dù Docker DNS đã cập nhật như thế nào?
7. Vì sao Nginx và Reports không cần kết nối `data_net` hay nhận DB password?
8. Cách `ports`, `networks`, `secrets` và `volumes` khác nhau về trách nhiệm?
9. `internal: true` có đảm bảo ai có quyền Docker daemon cũng không thể truy cập DB không?
10. `GET /` của gateway healthy có bảo đảm `GET /reports/summary` pass không?
11. Vì sao `depends_on: condition: service_healthy` chỉ là một phần của readiness nhiều tầng?
12. Khi backend trả 503 JSON, vì sao nguyên nhân có thể ở DB nhưng Nginx vẫn hoạt động đúng?
13. Một lỗi 502 khác lỗi 404 ở điểm nào khi chẩn đoán routing?
14. Vì sao SPA fallback có thể khiến request API nhận HTML 200 sai kỳ vọng?
15. Khi DB volume đã có dữ liệu, sửa `01-seed.sql` rồi restart có tự thêm seed mới không?
16. Vì sao `down -v` nguy hiểm khi mục tiêu chỉ là sửa Nginx config?
17. Khi phục vụ frontend và API trên cùng origin, còn cần authentication/authorization không?
18. Vì sao không được tự tin mọi `X-Forwarded-For` nhận được đều là IP client đáng tin?
19. Khi nào nên phục vụ frontend file tĩnh, khi nào nên proxy sang server frontend riêng?
20. CI cần gọi những endpoint hoặc phép thử nào để chứng minh proxy đang phục vụ **nhiều tầng** chứ không chỉ trả trang HTML?

**Ghi nhớ:** **Reverse proxy tạo một điểm vào và quyết định định tuyến HTTP; Docker Compose tổ chức network, service, secrets, volume và vòng đời các tầng phía sau.** Một Nginx gateway có thể phục vụ trang tĩnh tại `/`, chuyển `/api/` đến API và `/reports/` đến dịch vụ báo cáo, trong khi database chỉ nằm trong mạng dữ liệu nội bộ. Dùng tên service thay IP cứng, kiểm tra dấu slash của `proxy_pass`, không publish cổng backend nếu không cần, và **đo tính đúng bằng request từ gateway tới dữ liệu thật**. Reverse proxy không tự thay TLS, authentication, SQL authorization, backup, readiness nghiệp vụ hay vận hành an toàn khi upstream thay đổi.

