# Phân biệt địa chỉ API mà trình duyệt truy cập với địa chỉ dùng giữa container

Trong chương **Ứng dụng nhiều tầng**, Docker Compose thường quản lý một stack gồm **frontend**, **API/backend** và **cơ sở dữ liệu**. Từ frontend trong trình duyệt, người dùng có thể gọi API bằng đường dẫn như `/api/info` hoặc địa chỉ `https://app.example.test/api/info`. Nhưng bên trong Docker network, reverse proxy hoặc service backend lại có thể gọi cùng API bằng hostname **`api`** và cổng **`8000`**. Hai cách gọi này thuộc **hai không gian mạng và hai ngữ cảnh phân giải tên khác nhau**.

Một lỗi quen thuộc khi phát triển ứng dụng là viết trong JavaScript chạy ở trình duyệt:

~~~javascript
fetch("http://api:8000/info")
~~~

Người viết Compose biết mình có service `api` nên tưởng hostname này luôn truy cập được. Thực tế, JavaScript đó được **trình duyệt trên máy người dùng** thực thi; trình duyệt không tự tham gia Docker network và thường **không phân giải được hostname nội bộ `api`**. Ngược lại, nếu container frontend gọi `http://localhost:8000`, `localhost` lại chỉ tới **chính container frontend**, không tới API ở container khác.

Bài học hướng dẫn cách xác định **ai là client, client chạy ở đâu, hostname/cổng nào có ý nghĩa tại vị trí đó**, rồi tổ chức reverse proxy để trình duyệt truy cập API qua **cùng origin** với trang web. Bạn sẽ dựng một lab Docker Compose gồm Nginx frontend, Python API, PostgreSQL, các network có phạm vi riêng, named volume, secret và healthcheck; sau đó thử đúng/sai địa chỉ từ cả trình duyệt, host và container.

## 1. Ba đường đi không thể dùng một URL cho mọi nơi

Cùng một ứng dụng có thể cần ba địa chỉ khác nhau:

| Nơi phát sinh request | Ví dụ địa chỉ | Địa chỉ có ý nghĩa với ai? |
| --- | --- | --- |
| **Trình duyệt** mở website từ máy host đang chạy Docker | `http://127.0.0.1:8080/` | Browser tới host port `8080` đã được Compose publish. |
| **Trình duyệt** gọi API qua reverse proxy cùng website | `/api/info` → `http://127.0.0.1:8080/api/info` | Browser tới **cùng origin**; proxy quyết định chuyển tới API nào. |
| **Container Nginx/frontend** gọi API trên network Compose | `http://api:8000/info` | Docker DNS phân giải `api` cho container có chung network với service API. |
| **Container API** gọi PostgreSQL | `db:5432` | Docker DNS phân giải `db` trong network dữ liệu mà API và DB chia sẻ. |
| **Ứng dụng chạy trực tiếp trên host** gọi API được publish riêng | Ví dụ `http://127.0.0.1:8081/info` | Chỉ hợp lệ nếu API được publish ở host port `8081`. |
| **Người dùng ở thiết bị khác** mở website | Ví dụ `https://app.example.com/` | DNS/TLS/route bên ngoài hệ thống; không dùng `127.0.0.1` của host Docker một cách máy móc. |

**Điểm khác biệt quyết định:** hostname `api` thuộc DNS do Docker cung cấp trong phạm vi mạng container; hostname `app.example.com` hoặc địa chỉ `127.0.0.1:8080` là một endpoint mà **trình duyệt** phải tiếp cận được từ máy người dùng.

### Sơ đồ đường đi

~~~mermaid
flowchart LR
    subgraph User["Máy người dùng"]
        B["Browser<br/>GET /api/info"]
    end
    subgraph Host["Docker host: publish 127.0.0.1:8080"]
        P["Host port 8080"]
    end
    subgraph Engine["Docker Compose"]
        subgraph FE["Network backend"]
            N["frontend: Nginx :80<br/>proxy /api/"]
            A["api: Python :8000"]
        end
        subgraph DATA["Network data"]
            D["db: PostgreSQL :5432"]
            V[("Named volume db_data")]
        end
    end
    B -->|"http://127.0.0.1:8080/api/info"| P
    P --> N
    N -->|"http://api:8000/info<br/>Docker DNS"| A
    A -->|"db:5432"| D
    D --- V
~~~

Trong sơ đồ, frontend **không trực tiếp kết nối database**. API tham gia cả network cho proxy và network dữ liệu; database chỉ tham gia network dữ liệu. Đây là một cách phân tầng quyền truy cập, không phải thay thế authentication hay network policy ở production.

## 2. “localhost” luôn phụ thuộc vào nơi chạy chương trình

`localhost` hoặc `127.0.0.1` thường chỉ **loopback của chính môi trường mạng đang thực thi chương trình**. Hãy hỏi “localhost của ai?” trước khi dùng.

- **Trình duyệt trên laptop** gọi `http://localhost:8080`: đó là loopback của **laptop**. Nếu Docker Engine/Desktop publish frontend ở laptop và cổng ấy khả dụng, request tới frontend.
- **Container frontend** gọi `http://localhost:8000`: đó là loopback **bên trong container frontend**. Nó không tự trỏ sang container API.
- **Container API** gọi `http://localhost:8000`: đó là chính API nếu tiến trình lắng nghe cổng `8000`.
- **Container API** gọi PostgreSQL ở `localhost:5432`: thường sai khi database chạy trong **container db riêng**.
- **Trình duyệt trên điện thoại** gọi `http://127.0.0.1:8080`: đó là loopback **của điện thoại**, không phải laptop đang chạy Docker.

| Biểu thức | Browser trên host Docker | Nginx container | API container |
| --- | --- | --- | --- |
| `localhost` | Máy host/thiết bị chạy browser | Chính container Nginx | Chính container API |
| `api` | Thường **không resolve** bằng DNS của browser | Có thể resolve nếu cùng Docker network với API | Tên service API trong network Compose phù hợp |
| `db` | Thường **không resolve** từ browser | Không resolve nếu Nginx không thuộc network của DB | Resolve được nếu API và DB cùng network dữ liệu |
| `127.0.0.1:8080` | Host published port (khi Docker ở cùng máy) | Loopback container Nginx, không phải host port | Loopback container API, không phải host port |

**Ngoại lệ có thể tồn tại** nếu người vận hành tự cấu hình DNS, host networking, proxy hoặc routing đặc biệt. Nhưng đó không phải hành vi mặc định nên dựa vào khi thiết kế một Compose stack di động.

### Đừng lấy URL trong cấu hình backend đưa thẳng vào JavaScript browser

Một biến `API_URL=http://api:8000` có thể hoàn toàn đúng cho một **server-side** process chạy trong Docker network, nhưng sai đối với **client-side** JavaScript được trình duyệt thực thi. Cùng tên biến “API_URL” cũng dễ gây lẫn lộn nếu vừa dùng lúc build frontend, vừa dùng khi browser chạy.

Hãy đặt tên tường minh theo ngữ cảnh, ví dụ:

~~~text
INTERNAL_API_URL=http://api:8000
PUBLIC_API_BASE=/api
~~~

Giá trị đầu tiên dành cho reverse proxy hoặc server-side client trong Docker network; giá trị thứ hai dành cho JavaScript browser. Đây là **quy ước đặt tên**, không phải hai biến mà Docker tự hiểu; ứng dụng/proxy phải được lập trình sử dụng đúng.

## 3. Tên service chỉ được Docker DNS phân giải trong phạm vi network

Trong Compose:

~~~yaml
services:
  frontend:
    image: nginx:1.27-alpine
    networks:
      - backend

  api:
    image: python:3.12-alpine
    networks:
      - backend

networks:
  backend: {}
~~~

`frontend` có thể gọi `api` vì hai service cùng `backend`. Thông thường, không cần viết IP container và không cần khai báo `container_name` cố định. Docker Engine quản lý DNS/địa chỉ của các endpoint trong mạng này.

Điều cần nhớ:

1. **Tên service `api`** là hostname logic được các container cùng network phân giải.
2. **Cổng `8000`** là cổng **API lắng nghe bên trong container**. Docker DNS không tự biết ứng dụng đang dùng cổng nào; client vẫn phải chỉ định đúng cổng/protocol.
3. Nếu container bị tạo lại và IP đổi, hostname service vẫn là hợp đồng kết nối phù hợp hơn việc hard-code `172.x.x.x`.
4. Nếu hai service không có network chung, tên service có thể không resolve từ nơi gọi.
5. Nếu frontend reverse proxy giữ IP đã phân giải từ trước, việc API được recreate có thể đòi hỏi **proxy re-resolve/reload** tùy cấu hình. Không nên suy rằng DNS tự động cập nhật mọi connection/proxy cache đang hoạt động.

### `expose` khác `ports`

~~~yaml
services:
  api:
    expose:
      - "8000"
~~~

`expose` mô tả các cổng dự kiến phục vụ cho container khác; nó **không publish cổng ra host** và cũng không phải firewall cho phép/chặn traffic. Với user-defined network, container đủ điều kiện truy cập có thể gọi một cổng lắng nghe trên peer nếu routing và policy cho phép, kể cả khi không ghi `expose`. Đừng dùng `expose` làm bằng chứng API đã được khóa chỉ cho service được ủy quyền.

Ngược lại:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8081:8000"
~~~

`ports` tạo mapping **host loopback `8081` → container API `8000`**. Việc này làm API có thêm một đường vào từ host; không bắt buộc để frontend container gọi `api:8000`. Khi không có nhu cầu browser hoặc công cụ ngoài Compose truy cập trực tiếp, bỏ `ports` trên API là thiết kế đơn giản và ít bề mặt truy cập hơn.

## 4. Hai chiến lược để browser truy cập API

### Chiến lược A — Browser gọi API đã publish trực tiếp

Giả sử frontend được publish tại:

~~~text
http://127.0.0.1:8080
~~~

và API được publish riêng:

~~~text
http://127.0.0.1:8081
~~~

JavaScript browser có thể viết:

~~~javascript
fetch("http://127.0.0.1:8081/info");
~~~

Cách này **có thể kết nối TCP** khi host đã publish API đúng, nhưng request là **cross-origin** vì port `8081` khác `8080`. Browser áp dụng chính sách CORS; API phải cấu hình header CORS hợp lệ cho frontend origin, và một số request có preflight `OPTIONS`. Nếu không, bạn có thể thấy lỗi CORS dù gọi cùng máy.

Mặt khác, khi frontend được người dùng truy cập từ **máy khác**, `127.0.0.1:8081` lại chỉ tới **máy của người dùng**, không phải host Docker. Nếu chuyển sang tên miền công cộng, cần cấu hình public API URL, TLS, firewall, xác thực và CORS đúng domain/port/scheme.

**Chỉ nên chọn cách này có chủ đích**, chẳng hạn khi frontend và backend được phục vụ từ hai domain công khai độc lập.

### Chiến lược B — Browser gọi đường dẫn tương đối qua reverse proxy

Frontend và API được phục vụ với **cùng origin công khai**:

~~~text
Browser trang web:  http://127.0.0.1:8080/
Browser API:        http://127.0.0.1:8080/api/info
Reverse proxy nội bộ: http://api:8000/info
~~~

JavaScript:

~~~javascript
fetch("/api/info");
~~~

Nginx nằm trong container `frontend` nhận request ở `/api/info`, sau đó **proxy sang service API** bằng Docker DNS. Browser không cần biết hostname `api`, IP container, Docker network hay cổng nội bộ API. Hơn nữa, do request browser tới cùng scheme/host/port với website, đây là **same-origin request**, không cần cấu hình CORS chỉ để gọi API này.

| Tiêu chí | Browser gọi public API trực tiếp | Browser gọi `/api` qua proxy cùng origin |
| --- | --- | --- |
| URL trong JavaScript | Thường phải có public host và port/domain | Có thể dùng đường dẫn tương đối `/api/info` |
| Docker hostname `api` | Không được dùng trực tiếp trong browser mặc định | Chỉ Nginx/container dùng nội bộ |
| CORS | Có thể cần nếu frontend và API khác origin | Thường không cần cho request same-origin |
| Publish API ra host | Có thể cần nếu API phục vụ độc lập | Không cần; chỉ publish frontend/proxy |
| TLS ở môi trường thật | Cần xử lý cho frontend và public API | Có thể terminate TLS tại edge/reverse proxy |
| Quy tắc route | Browser gọi API endpoint trực tiếp | Proxy cần viết đúng path và header |
| Điểm cần giám sát | Cả public frontend và public API | Public frontend/proxy, route backend và API |

Bài lab dùng **chiến lược B** vì nó phù hợp với một stack Compose phát triển/kiểm thử tích hợp gồm frontend, API và database.

## 5. Hiểu origin và CORS trước khi sửa cấu hình

Đối với browser, một **origin** được xác định bằng bộ ba **scheme, hostname, port**. Vì vậy:

| URL trang | URL API | Same-origin? |
| --- | --- | --- |
| `http://127.0.0.1:8080/` | `http://127.0.0.1:8080/api/info` | Có. |
| `http://127.0.0.1:8080/` | `http://127.0.0.1:8081/info` | Không: khác port. |
| `http://localhost:8080/` | `http://127.0.0.1:8080/api/info` | Không: khác hostname, dù thường về cùng máy. |
| `https://app.example.com/` | `http://app.example.com/api/info` | Không: khác scheme, còn có vấn đề mixed content. |
| `https://app.example.com/` | `https://api.example.com/info` | Không: khác hostname. |
| `https://app.example.com/` | `https://app.example.com/api/info` | Có. |

**CORS không phải Docker networking.** CORS là cơ chế mà browser sử dụng để quyết định trang web có được đọc response cross-origin hay không. `curl` từ host hoặc từ container không áp dụng CORS theo cách browser làm, vì vậy:

- `curl` thành công nhưng browser báo CORS **không chứng minh Docker DNS sai**.
- Browser báo `ERR_NAME_NOT_RESOLVED` khi gọi `http://api:8000` thường là vấn đề **hostname không tồn tại đối với browser**, xảy ra trước việc CORS có ý nghĩa.
- Browser báo `Failed to fetch` là thông báo tổng quát; cần mở tab **Network/Console** để phân biệt DNS, kết nối, CORS, TLS và status HTTP.
- Đặt `mode: "no-cors"` không biến response JSON của API khác origin thành dữ liệu JavaScript đọc được; response có thể bị opaque.
- Với request có cookie/credentials cross-origin, không nên cấu hình wildcard origin vô điều kiện; cần chính sách cho phép origin và credentials đúng theo yêu cầu bảo mật.

Dùng reverse proxy same-origin có thể đơn giản hóa frontend routing, nhưng **không thay thế authentication, authorization, CSRF protection hoặc kiểm soát quyền truy cập** của backend.

## 6. Lab: frontend Nginx + API Python + PostgreSQL

Ta triển khai ba tầng:

1. **`frontend`:** Nginx phục vụ trang `index.html` và nhận đường dẫn `/api/*` từ browser. Chỉ service này publish host port `8080`; Nginx gọi API qua `http://api:8000`.
2. **`api`:** Python HTTP API chạy trên container port `8000`, không publish ra host; API ở cả `backend` và `data` network. Endpoint `/info` cho biết API được gọi tới đúng path và có mở được TCP tới PostgreSQL hay không.
3. **`db`:** PostgreSQL 16, chỉ ở network `data`, dùng secret password và named volume dữ liệu.
4. **`probe`:** Container curl chạy khi yêu cầu qua Compose profile `tools`, dùng để minh họa client **trong Docker network** gọi thẳng `api:8000`.

Mục tiêu chính là **địa chỉ/route giữa các tầng**. API chỉ mở socket TCP tới DB để kiểm tra reachability, **không chạy SQL và không chứng minh xác thực PostgreSQL**. Trong ứng dụng thật, API cần database driver, credential theo quyền tối thiểu, migration và kiểm thử truy vấn.

### 6.1. Cấu trúc project

Tạo thư mục lab:

~~~text
browser-api-compose-lab/
├── compose.yaml
├── .env
├── frontend/
│   ├── index.html
│   └── nginx.conf
├── api/
│   └── app.py
└── secrets/
    └── db_password.txt
~~~

Chuẩn bị các thư mục/file này **trước khi khởi động** để bind mount không trỏ nhầm đường dẫn. Tệp secret phải được cấp từ một nguồn an toàn hoặc tạo riêng cho bài lab với mật khẩu thử nghiệm mạnh ở một dòng; **không tái sử dụng mật khẩu production, không commit secret lên Git và không in nội dung khi debug**.

`.env`:

~~~dotenv
WEB_PORT=8080
~~~

`WEB_PORT` là biến phục vụ **nội suy Compose host port**, không tự được chuyển vào environment của tất cả container.

### 6.2. File Nginx `frontend/nginx.conf`

~~~nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_pass http://api:8000/;
    }
}
~~~

Đây là file Nginx được mount thay cho cấu hình server default của image. Các ý quan trọng:

- `listen 80` là cổng **Nginx trong container**. Host port của frontend sẽ do Compose publish (mặc định `8080`).
- `location /` phục vụ static website. `try_files ... /index.html` là mẫu hỗ trợ frontend route fallback cơ bản.
- `location /api/` nhận request browser như `/api/info`.
- **`proxy_pass http://api:8000/;` có dấu `/` cuối**. Với cách cấu hình `location /api/` này, Nginx thay tiền tố `/api/` bằng `/` khi chuyển tiếp, nên backend nhận **`/info`**.
- `api` là hostname Docker DNS mà **container frontend** phân giải qua network `backend`; browser không nhìn thấy tên này.
- `X-Forwarded-For`, `X-Forwarded-Proto` hỗ trợ ghi nhận thông tin proxy. Nếu ứng dụng dùng header forwarded để tạo URL hoặc xác định IP client, phải cấu hình danh sách proxy tin cậy; không tin mọi giá trị do client tự gửi.

### Chú ý dấu slash trong `proxy_pass`

Hai cấu hình Nginx trông giống nhau nhưng có thể chuyển request tới path khác:

~~~nginx
location /api/ {
    proxy_pass http://api:8000/;
}
~~~

Với `GET /api/info`, backend nhận `GET /info`.

Còn:

~~~nginx
location /api/ {
    proxy_pass http://api:8000;
}
~~~

Không có URI `/` sau host:port, backend thường nhận nguyên `GET /api/info`. Nếu API chỉ định nghĩa `/info`, request có thể trả `404` dù DNS, port và network đều đúng. Lab sử dụng **biến thể có dấu slash cuối**; khi thiết kế proxy production, phải kiểm tra cả URL rewrite, query string và router prefix của framework.

### 6.3. Trang web `frontend/index.html`

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Browser API URL vs Docker service URL</title>
</head>
<body>
  <h1>Frontend được phục vụ qua Nginx</h1>
  <p>Browser gọi đường dẫn tương đối <code>/api/info</code>.</p>
  <pre id="output">Đang gọi API...</pre>

  <script>
    async function loadInfo() {
      const output = document.getElementById("output");
      try {
        const response = await fetch("/api/info");
        const data = await response.json();
        if (!response.ok) {
          throw new Error("HTTP " + response.status);
        }
        output.textContent = JSON.stringify(data, null, 2);
      } catch (error) {
        output.textContent = "API request failed: " + error.message;
      }
    }
    loadInfo();
  </script>
</body>
</html>
~~~

Điểm quyết định là **`fetch("/api/info")`**:

- Browser lấy origin từ trang đang mở, chẳng hạn `http://127.0.0.1:8080`.
- Request thật của browser là `GET http://127.0.0.1:8080/api/info`.
- Nginx chuyển tiếp nội bộ đến `http://api:8000/info`.
- JavaScript không cần biết Docker network và **không hề gọi hostname `api` trực tiếp**.

**Không mở `index.html` trực tiếp bằng URL `file://` rồi kỳ vọng reverse proxy hoạt động.** Hãy mở trang thông qua Nginx `http://127.0.0.1:8080/`; chỉ lúc đó đường dẫn tương đối `/api/info` mới đi tới server/proxy đã cấu hình.

### 6.4. API Python `api/app.py`

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))
API_NAME = os.environ.get("API_NAME", "compose-api")


def database_tcp_reachable():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=2):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        route = urlsplit(self.path).path

        if route == "/health":
            ready = database_tcp_reachable()
            self.send_json(
                200 if ready else 503,
                {"status": "ok" if ready else "db_unreachable"},
            )
            return

        if route == "/info":
            self.send_json(
                200,
                {
                    "api_name": API_NAME,
                    "request_path": route,
                    "db_host": DB_HOST,
                    "db_port": DB_PORT,
                    "database_tcp_reachable": database_tcp_reachable(),
                },
            )
            return

        self.send_json(404, {"error": "not_found", "request_path": route})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    print("API listening on container port 8000", flush=True)
    server.serve_forever()
~~~

API thực thi trong container, vì thế `DB_HOST=db` được giải quyết qua Docker DNS của **network `data`** mà API và PostgreSQL cùng tham gia.

API bind `0.0.0.0:8000` **bên trong container** để nhận kết nối từ Nginx và healthcheck. Điều đó **không tự publish host port `8000`**. Chỉ có `ports` (hoặc cơ chế mạng khác do người vận hành chọn) mới tạo đường truy cập từ host bên ngoài Docker network.

Response `database_tcp_reachable=true` chỉ chứng minh API mở được socket TCP tới `db:5432`; chưa chứng minh tài khoản SQL đăng nhập được, schema đúng hoặc database có quyền truy vấn. Bài này cố tình phân biệt **đường đi mạng** với **xác thực và nghiệp vụ database**.

### 6.5. Compose YAML ba tầng

`compose.yaml`:

~~~yaml
name: browser-api-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "app"
      POSTGRES_DB: "appdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - data
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -p 5432 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s

  api:
    image: python:3.12-alpine
    init: true
    user: "10001:10001"
    working_dir: /opt/app
    command: ["python", "-u", "/opt/app/app.py"]
    environment:
      DB_HOST: "db"
      DB_PORT: "5432"
      API_NAME: "compose-api"
    volumes:
      - ./api/app.py:/opt/app/app.py:ro
    networks:
      - backend
      - data
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  frontend:
    image: nginx:1.27-alpine
    volumes:
      - ./frontend/nginx.conf:/etc/nginx/conf.d/default.conf:ro
      - ./frontend/index.html:/usr/share/nginx/html/index.html:ro
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    networks:
      - edge
      - backend
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  probe:
    image: curlimages/curl:8.11.1
    profiles:
      - tools
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy

networks:
  edge: {}
  backend: {}
  data: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Trước khi chạy**, kiểm tra các file nguồn của bind mount `api/app.py`, `frontend/nginx.conf`, `frontend/index.html` và secret đã tồn tại. API được chạy non-root; file `app.py` trên host cần quyền đọc phù hợp với UID của tiến trình trong container.

### Bản đồ network của các service

| Service | Network tham gia | Đối tượng nó cần kết nối | Host port publish |
| --- | --- | --- | --- |
| `frontend` | `edge`, `backend` | Gọi `api:8000` qua `backend` | `127.0.0.1:8080 → 80` (hoặc `WEB_PORT` khác) |
| `api` | `backend`, `data` | Nhận từ frontend; gọi `db:5432` qua `data` | **Không có** |
| `db` | `data` | Nhận từ API; ghi named volume `db_data` | **Không có** |
| `probe` (profile `tools`) | `backend` | Gọi `api:8000` để kiểm thử | **Không có** |

`edge` ở lab là một mạng Compose được đặt tên để thể hiện ranh giới frontend; nó **không** tự đại diện Internet hay thêm chính sách an toàn. Đường vào từ browser thực sự đi qua **`ports` trên service frontend**. Network chỉ là một phần của mô hình cách ly; production còn cần xác thực, firewall và chính sách host.

**Không đưa cả ba service vào mọi network chỉ để sửa lỗi DNS.** Nếu `frontend` được thêm vào `data`, nó có thể tiếp cận trực tiếp database qua Docker network, dù kiến trúc chỉ yêu cầu frontend nói chuyện với API.

### 6.6. Tại sao chỉ database nhận secret?

Lab cấp `db_password` cho `db` để PostgreSQL khởi tạo. API chỉ kiểm tra TCP reachability nên **không cần đọc password**. Đây là chủ đích về **least privilege**.

Với API production thực hiện truy vấn SQL, nó sẽ cần database credentials riêng, nên cấp secret **riêng đúng service**, không đưa password vào JavaScript browser và không gửi credential DB trong response `/info`. Bí mật truy cập database chỉ nên tồn tại ở phía server.

### 6.7. Biến môi trường và service DNS

`DB_HOST=db` và `DB_PORT=5432` là biến runtime của API, không phải frontend browser. Nginx dùng `proxy_pass http://api:8000/` trong file cấu hình của nó; JavaScript dùng `/api/info`. Ba giá trị có ý nghĩa khác nhau:

~~~text
Browser API base:       /api
Nginx upstream API:     http://api:8000
API database endpoint:  db:5432
~~~

Không chuyển `http://api:8000` thành `window.API_URL` trong HTML hoặc bundle JavaScript chỉ vì nó là địa chỉ Nginx sử dụng được.

## 7. Preflight và chạy lab

### 7.1. Kiểm tra file nguồn và mô hình Compose

Trong thư mục `browser-api-compose-lab`:

~~~bash
test -f ./frontend/index.html
test -f ./frontend/nginx.conf
test -f ./api/app.py
test -s ./secrets/db_password.txt
docker compose version
docker compose config -q
docker compose config
~~~

Các lệnh `test` ở shell tương tác chỉ trả exit code khác 0 nếu lỗi; trong CI hãy dùng script có kiểm tra thất bại hoặc `set -e` và **không tiếp tục `up` khi thiếu file**. `docker compose config` giúp kiểm tra cú pháp và nội suy `WEB_PORT`, nhưng không chứng minh Nginx proxy được tới API, API có quyền đọc file, hay PostgreSQL đã sẵn sàng.

Nếu trên Windows PowerShell, có thể dùng `Test-Path -PathType Leaf` và kiểm tra `Length` của secret, hoặc chuẩn bị file bằng editor. Với Docker Desktop, mount đi qua cơ chế file sharing của VM; với remote Docker Engine, đường dẫn nguồn bind mount phải khả dụng theo môi trường daemon. Không tự suy ra host filesystem có cùng đường dẫn trên mọi nền tảng.

### 7.2. Khởi động stack

~~~bash
docker compose up -d --wait
docker compose ps -a
docker compose logs --tail=50 db
docker compose logs --tail=50 api
docker compose logs --tail=50 frontend
~~~

Trên Compose hỗ trợ `--wait`, lệnh đợi các service running/healthy theo healthcheck; nếu CLI cũ không hỗ trợ, dùng `docker compose up -d` rồi theo dõi `ps`/`logs`. Service `probe` thuộc profile `tools` nên **không được khởi động mặc định**.

Trình tự mong muốn:

1. PostgreSQL khởi tạo data directory nếu named volume trống, đọc secret password, rồi healthy.
2. API khởi động sau khi DB healthy, mở port container `8000` và healthcheck kiểm tra `/health`.
3. Nginx frontend khởi động sau khi API healthy, đọc cấu hình proxy và phục vụ trang ở cổng container `80`.
4. Docker publish **chỉ** cổng frontend theo `WEB_PORT` qua `127.0.0.1` của host.

Lưu ý: `depends_on` điều phối startup, **không** tạo retry liên tục cho mọi tình huống database/API ngắt sau khi stack đã chạy. Ứng dụng và reverse proxy thực tế vẫn cần timeout, retry/backoff, readiness và recovery phù hợp.

### 7.3. Kiểm tra Nginx config ở runtime

~~~bash
docker compose exec frontend nginx -t
~~~

Nginx cần cấu hình hợp lệ và có thể phân giải hostname API khi khởi động. Nếu config sai cú pháp, `frontend` có thể không start; nếu upstream `api` không resolve tại lúc Nginx đọc cấu hình, Nginx cũng có thể báo lỗi. Vì vậy đừng chỉ kiểm tra `docker compose config` rồi nghĩ Nginx đã chắc chắn hợp lệ.

## 8. Quan sát browser API URL và Docker API URL song song

### 8.1. Từ browser: chỉ dùng URL public frontend

Mở:

~~~text
http://127.0.0.1:8080/
~~~

Trang hiển thị JSON từ endpoint `/api/info`. Trong DevTools của browser, tab **Network**, xem request:

~~~text
Request URL: http://127.0.0.1:8080/api/info
Status:      200
Origin:      http://127.0.0.1:8080
~~~

Status và origin trên là **kết quả dự kiến khi lab hoạt động**; DevTools có thể không hiện một trường “Origin” riêng cho mọi GET same-origin. Bạn vẫn xác định được origin từ URL của trang và URL request.

JSON từ API có dạng:

~~~json
{
  "api_name": "compose-api",
  "request_path": "/info",
  "db_host": "db",
  "db_port": 5432,
  "database_tcp_reachable": true
}
~~~

`request_path: "/info"` cho thấy Nginx đã **bỏ tiền tố `/api/`** trước khi chuyển tiếp. Nếu backend báo `request_path: "/api/info"` hoặc trả `404`, hãy kiểm tra dấu slash trong `proxy_pass`.

Từ host cũng có thể thử:

~~~bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/api/info
curl -i http://127.0.0.1:8080/api/health
docker compose port frontend 80
~~~

Các lệnh này gửi request tới **host published port**; Docker chuyển vào Nginx rồi Nginx mới gọi API.

### 8.2. Từ container probe: dùng Docker service hostname

~~~bash
docker compose --profile tools run --rm probe -fsS http://api:8000/info
~~~

Lệnh tạo một container công cụ trên network `backend`, nơi hostname `api` được Docker DNS phân giải. Vì `probe` dùng image curl, phép thử trực tiếp này **không đi qua Nginx `/api/`**. Endpoint path đúng của API là `/info`, không phải `/api/info`.

Bạn có thể kiểm tra cùng đường đi từ container frontend:

~~~bash
docker compose exec frontend wget -qO- http://api:8000/info
~~~

Nếu image Nginx đang dùng có BusyBox `wget` hỗ trợ các tùy chọn đó, nó sẽ in JSON từ API. Nếu image không có công cụ, dùng `probe` thay vì tự cài thêm gói trong container runtime.

**Kết luận:** request browser tới `127.0.0.1:8080/api/info` và request container tới `api:8000/info` cho cùng dữ liệu cuối, nhưng được **định tuyến qua các lớp khác nhau**. Đây là minh họa cốt lõi của bài.

### 8.3. Từ container API: dùng `db:5432`

~~~bash
docker compose exec api sh -c 'id; ls -ln /opt/app/app.py'
docker compose exec api python -c "import socket; print(socket.getaddrinfo('db', 5432, type=socket.SOCK_STREAM)[0][4])"
docker compose exec api python -c "import socket; s=socket.create_connection(('db',5432),timeout=3); print('db TCP connected'); s.close()"
~~~

Lệnh đầu kiểm tra user/file runtime, hai lệnh sau kiểm tra DNS và TCP từ **container API** sang DB. Địa chỉ IP trả về có thể thay đổi theo lần tạo mạng/container; không ghi cố định IP đó trong cấu hình.

Với thiết kế network của lab, frontend không tham gia network `data` nên không nên dùng trực tiếp `db:5432` từ frontend. API đóng vai trò tầng trung gian kiểm soát việc truy cập data.

## 9. Thử các địa chỉ sai để biết lỗi ở đâu

Đây là các phép thử có mục đích trên **lab tách biệt**, không phải cấu hình cần áp dụng vào ứng dụng thật.

### Sai 1 — Browser gọi `http://api:8000/info`

Thay tạm dòng trong HTML:

~~~javascript
const response = await fetch("http://api:8000/info");
~~~

Sau khi lưu và reload trang, trên một máy phát triển thông thường browser sẽ không phân giải được hostname `api` hoặc không route tới địa chỉ đó. API container có thể vẫn healthy, Nginx có thể proxy tốt, nhưng **request từ browser không đi qua Nginx nữa**.

Cách đúng:

~~~javascript
const response = await fetch("/api/info");
~~~

Nếu dùng một hostname nội bộ trong browser mà doanh nghiệp có cấu hình DNS đặc biệt, kết quả có thể khác. Tuy nhiên đó không phải hợp đồng portable của Docker Compose, và còn nảy sinh chuyện public routing, TLS/CORS.

### Sai 2 — Nginx gọi `localhost:8000`

Thay tạm trong `nginx.conf`:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:8000/;
}
~~~

Nginx sẽ thử kết nối tới **loopback container Nginx** ở port `8000`. API lại chạy trong container `api`, vì vậy thường nhận `Connection refused` và browser có thể thấy **502 Bad Gateway**. Địa chỉ sai này **không sửa bằng cách đổi host published port**.

Khôi phục:

~~~nginx
location /api/ {
    proxy_pass http://api:8000/;
}
~~~

Sau khi sửa Nginx config, cần **reload/restart hoặc recreate** Nginx để đọc config mới; chỉnh file bind mount không nhất thiết khiến Nginx tự reload. Ví dụ trong lab:

~~~bash
docker compose exec frontend nginx -t
docker compose exec frontend nginx -s reload
~~~

Chạy `nginx -t` trước khi reload để tránh áp dụng một file lỗi cú pháp. Nếu frontend không chạy được do config sai, sửa file trên host rồi dùng `docker compose up -d frontend` hoặc `restart frontend` theo trạng thái thực tế.

### Sai 3 — Browser gọi `localhost:8000` vì API đang nghe cổng 8000

JavaScript:

~~~javascript
fetch("http://localhost:8000/info");
~~~

Trong lab, API **không** khai báo `ports`, nên không có host port `8000` được publish bởi project này. Browser tới loopback **host** ở port `8000`, thường gặp lỗi kết nối nếu không có dịch vụ khác tình cờ lắng nghe. Nếu lại có một chương trình khác ở host port ấy, bạn còn có nguy cơ gọi **nhầm service**.

Đừng khắc phục bằng cách publish API ra ngoài chỉ để browser gọi được; với proxy same-origin, dùng `fetch("/api/info")` là đủ.

### Sai 4 — Nginx proxy đúng hostname nhưng sai path

Giả sử bạn xóa dấu `/` cuối của `proxy_pass`:

~~~nginx
location /api/ {
    proxy_pass http://api:8000;
}
~~~

Request `/api/info` có thể được giữ nguyên path khi chuyển sang API. API lab chỉ hỗ trợ `/info` nên trả **404**. Như vậy hostname `api` và cổng `8000` đã đúng, nhưng **routing** sai. Không đổ lỗi cho DNS hoặc healthcheck chỉ vì browser báo lỗi từ API.

### Sai 5 — Cổng host và cổng container bị hoán đổi

Lab dùng:

~~~yaml
ports:
  - "127.0.0.1:8080:80"
~~~

đối với frontend. Điều đó **không** khiến Nginx phải `listen 8080`; Nginx vẫn lắng nghe **cổng 80 trong container**. Và API vẫn lắng nghe **8000 trong container API**. Nginx phải gọi `api:8000`, không phải `api:8080` hoặc `api:80` chỉ vì browser dùng `8080`.

Một chuỗi cần ghi nhớ:

~~~text
Browser 127.0.0.1:8080
        ↓ host publishing
frontend (Nginx) :80
        ↓ Docker DNS / backend network
api :8000
        ↓ Docker DNS / data network
db :5432
~~~

## 10. Nếu cần frontend và API dùng hai origin riêng

Có hệ thống chủ động triển khai frontend tại `https://app.example.com` và API tại `https://api.example.com`. Khi đó browser có thể fetch public API URL riêng, nhưng phải đáp ứng yêu cầu:

- **Public DNS** của `api.example.com` trỏ được từ thiết bị người dùng.
- **TLS hợp lệ** cho API, không tạo mixed content khi frontend dùng HTTPS.
- **CORS** chỉ cho phép frontend origins được tin cậy theo chính sách; với credential/cookie cần xử lý `Access-Control-Allow-Credentials` và allow-origin cụ thể.
- **Authentication/authorization** ở API, không xem CORS như tường lửa; một công cụ không phải browser vẫn có thể gửi request.
- **Cookie domain, SameSite, CSRF** và security headers được cân nhắc nếu phiên đăng nhập dựa vào cookie.
- **API base URL được cấu hình theo môi trường browser**. Biến runtime của container frontend không tự thay giá trị đã được bundler nhúng vào JavaScript lúc build.

Ví dụ JavaScript theo public API base:

~~~javascript
const PUBLIC_API_BASE = "https://api.example.com";
const response = await fetch(PUBLIC_API_BASE + "/info");
~~~

Đây là kiến trúc khác lab same-origin, không được hiểu là browser có thể gọi hostname Docker `api`. Với deployment đa môi trường, cần version/config cụ thể và kiểm thử trên URL thật người dùng sẽ mở.

### CORS có giải quyết lỗi Docker DNS không?

**Không.** Khi browser không phân giải được `api`, server chưa nhận được request để trả header CORS. Thêm `Access-Control-Allow-Origin: *` trên container API không giúp browser phân giải một hostname chỉ tồn tại trong Docker network. Sửa đúng **endpoint public/browser** trước, rồi mới đánh giá CORS nếu request thực sự đi qua hai origin khác nhau.

## 11. Vòng đời IP, DNS và reverse proxy khi container được tạo lại

Dùng tên service thay IP giúp giảm phụ thuộc vào container ID và địa chỉ mạng. Tuy vậy, có một giới hạn quan trọng đối với reverse proxy:

- Nginx có thể phân giải hostname `api` tại thời điểm đọc cấu hình hoặc khởi động, rồi giữ địa chỉ đã phân giải.
- Khi container API được recreate, Docker có thể cấp IP mới; một Nginx giữ IP cũ có thể bắt đầu trả 502 dù Docker DNS mới đã có bản ghi đúng.
- Trong lab nhỏ, một cách quan sát và khôi phục là kiểm tra `docker compose logs frontend`, sau đó reload/restart frontend Nginx khi API đã healthy.
- Với production, nên thiết kế **upstream DNS re-resolution**, cơ chế discovery/load balancing hoặc platform ingress phù hợp với phiên bản Nginx và topology triển khai, không phụ thuộc thao tác restart proxy thủ công mãi mãi.

Ví dụ tình huống lab:

~~~bash
docker compose up -d --force-recreate api
docker compose ps -a
curl -i http://127.0.0.1:8080/api/info
~~~

Nếu API healthy nhưng Nginx trả 502, kiểm tra upstream DNS/cache/reload:

~~~bash
docker compose logs --tail=80 frontend
docker compose exec frontend nginx -t
docker compose exec frontend nginx -s reload
curl -i http://127.0.0.1:8080/api/info
~~~

`--force-recreate` được dùng ở đây để **mô phỏng thay container**, không phải thao tác cần chạy mỗi lần sử dụng stack. Lệnh có thể gián đoạn request đang chạy. Không thử trên production nếu chưa có kế hoạch drain, triển khai không downtime và rollback.

### `depends_on` không có nghĩa frontend tự phục hồi mọi lỗi upstream

`depends_on: condition: service_healthy` giúp thứ tự **startup**; nó không bảo đảm Nginx liên tục cập nhật địa chỉ của API sau mọi lần recreate, cũng không khiến client request retry an toàn. Healthcheck frontend của lab chỉ kiểm tra static homepage; Nginx có thể healthy dù route `/api/info` bị lỗi. Do đó cần **phép thử end-to-end qua cùng URL browser dùng**.

## 12. Kiểm thử từ ba vị trí để khoanh đúng lỗi

Một phép thử trong container API không đủ chứng minh browser route đúng. Nên có ít nhất ba điểm quan sát:

| Vị trí kiểm thử | Ví dụ lệnh/URL | Chứng minh điều gì? |
| --- | --- | --- |
| **Browser/host** | `curl -i http://127.0.0.1:8080/api/info` | Host port → Nginx → API rewrite/upstream. |
| **Container frontend/probe** | `curl http://api:8000/info` | Docker DNS `api` và cổng nội bộ `8000`. |
| **Container API** | TCP tới `db:5432` | API có route DNS/network tới database. |

Điều chưa được ba phép thử chứng minh:

- User/role của PostgreSQL đã đăng nhập thành công hay chưa.
- API có thể thực hiện truy vấn SQL đúng schema hay không.
- Backend authentication/authorization có bảo vệ endpoint nhạy cảm hay không.
- TLS và public DNS có đúng khi ứng dụng được triển khai ra môi trường thật không.
- Healthcheck có bao phủ mọi thao tác nghiệp vụ quan trọng không.

### Một chuỗi chẩn đoán cơ bản

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose logs --tail=100 frontend
docker compose logs --tail=100 api
docker compose logs --tail=100 db
docker compose exec frontend nginx -t
docker compose port frontend 80
docker compose --profile tools run --rm probe -fsS http://api:8000/info
curl -i http://127.0.0.1:8080/api/info
~~~

Nếu đường dẫn `probe → api:8000/info` thành công nhưng browser/proxy trả 502, nghi vấn thường nằm ở **Nginx upstream, DNS cache, đường truyền từ frontend, cấu hình proxy hoặc trạng thái frontend**. Nếu `probe` cũng thất bại, chuyển sang kiểm tra API process, network `backend` và cổng 8000. Nếu API trả thông tin DB unreachable, xem network `data`, PostgreSQL readiness, hostname `db` và credential nếu đã thực hiện SQL.

## 13. Khi nào cần publish API port lên host?

Trong một số workflow phát triển, developer muốn gọi API trực tiếp từ Insomnia/Postman hoặc một service **chạy trên host**, không qua Nginx. Khi đó có thể khai báo bổ sung host binding trong môi trường dev:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8081:8000"
~~~

Đây là **biến thể tùy chọn**, không phải phần của `compose.yaml` lab chính. Khi áp dụng, API có hai đường vào:

~~~text
Từ Nginx container:   http://api:8000/info
Từ công cụ trên host: http://127.0.0.1:8081/info
Từ browser same-origin: /api/info qua frontend :8080
~~~

Nếu browser chọn gọi trực tiếp `http://127.0.0.1:8081/info` trong trang đang ở `http://127.0.0.1:8080`, request sẽ **cross-origin** vì khác port. Không có gì sai với Docker port mapping, nhưng API phải có chính sách CORS phù hợp nếu muốn browser JavaScript đọc response.

**Không publish DB port chỉ để giải quyết frontend gọi API.** Frontend Nginx chỉ cần giao tiếp với API; database chỉ nên tiếp nhận các client được phép trên network dữ liệu.

Đối với máy remote hoặc khi muốn truy cập từ điện thoại trong LAN, `127.0.0.1` bind trên host không cho client ở thiết bị khác truy cập theo cách thông thường. Nếu cần truy cập từ xa, phải chọn địa chỉ host/gateway phù hợp và kiểm soát TLS, firewall, identity và mạng; không tự đổi thành `0.0.0.0` trên dịch vụ chứa dữ liệu nhạy cảm.

## 14. Xác thực cấu hình sau khi thay đổi source, port hoặc network

Không phải mọi thay đổi đều được áp dụng bằng cùng một lệnh:

| Thay đổi | Việc cần làm trong lab | Vì sao? |
| --- | --- | --- |
| Sửa `frontend/index.html` bind mount | Reload trang browser; kiểm tra file đã lưu | Browser phải tải lại HTML/JS mới. |
| Sửa `frontend/nginx.conf` bind mount | `nginx -t` rồi `nginx -s reload` hoặc restart frontend | Nginx không nhất thiết tự đọc lại file cấu hình. |
| Sửa `api/app.py` bind mount | Restart/recreate API process/container | Python server lab không có auto-reloader. |
| Đổi `WEB_PORT` trong `.env` | `docker compose up -d frontend` | Host port mapping là cấu hình container; restart đơn thuần không tạo mapping mới. |
| Đổi `api.environment`/`networks` | `docker compose up -d api` và kiểm tra recreate | Network/ENV mới phải áp dụng vào container runtime. |
| Đổi `proxy_pass` sang backend khác | Validate/reload Nginx; kiểm tra network tương ứng | Hostname/path upstream thuộc ngữ cảnh proxy. |
| Đổi image PostgreSQL | Kế hoạch upgrade/backup/migration dữ liệu phù hợp | Named volume không tự được migrate an toàn chỉ vì image đổi. |
| Đổi password file của DB đã có dữ liệu | Rotation credential có kiểm soát | `POSTGRES_PASSWORD_FILE` không tự thay password role đã tồn tại. |

**Đừng dùng `docker compose down --volumes` để sửa lỗi route/DNS/CORS.** Nó có thể xóa database và không thay đổi bản chất của lỗi frontend. Bảo toàn named volume và đọc log đúng service trước khi can thiệp.

## 15. Sự cố thường gặp và cách chọn lớp xử lý

| Triệu chứng | Lớp lỗi khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| Browser báo `ERR_NAME_NOT_RESOLVED` với `http://api:8000` | Browser không có Docker DNS | Đổi sang `/api/info` hoặc public API URL thật, không sửa tên service ngẫu nhiên. |
| `curl` ở container probe gọi `api:8000` được nhưng browser gọi `api` không được | Hai nơi chạy client có không gian DNS khác nhau | Đây là kết quả đúng; không coi là lỗi Docker network. |
| Browser báo 502 khi gọi `/api/info` | Nginx không kết nối được upstream hoặc dùng IP cũ | Xem log frontend, `nginx -t`, DNS, trạng thái API và reload proxy. |
| Browser báo 404 ở `/api/info`, probe `/info` được | Quy tắc rewrite path trong `proxy_pass` sai | Kiểm tra dấu slash cuối và route thực API nhận. |
| Browser báo 404 ở URL `/info` trên host port 8080 | Request đi tới Nginx route static, không qua `/api/` | Dùng `/api/info` theo cấu hình frontend. |
| Browser báo CORS ở cổng 8081, nhưng `curl` trả 200 | Frontend/API khác origin | Dùng same-origin proxy hoặc cấu hình CORS server đúng origin. |
| Browser mở `file://index.html` nhưng fetch `/api/info` sai | Không có HTTP origin/proxy lab | Mở trang qua `http://127.0.0.1:8080/`. |
| Browser trên điện thoại gọi `127.0.0.1:8080` không được | Loopback điện thoại, không phải Docker host | Dùng địa chỉ host được định tuyến và publish theo chính sách an toàn. |
| Frontend healthy nhưng `/api/info` trả 502 | Healthcheck chỉ xác nhận static homepage | Thêm phép thử end-to-end và kiểm tra upstream. |
| API healthy nhưng JSON báo DB unreachable | Network `data`/DB readiness/DNS có vấn đề | Xem `DB_HOST=db`, `DB_PORT=5432`, logs DB. |
| API container dùng `DB_HOST=localhost` và không tới DB | Loopback API thay vì container DB | Đổi `DB_HOST=db`, kiểm tra network chung. |
| Nginx gọi `api:8080` không được | Nhầm host port 8080 với API internal port 8000 | Dùng `api:8000` từ container. |
| Nginx khởi động lỗi “host not found in upstream” | API chưa sẵn sàng/DNS sai/network không chung | Kiểm tra `depends_on`, networks, tên service, trạng thái runtime. |
| API được recreate, Nginx vẫn trả 502 | Upstream IP cache/connection cũ | Reload Nginx hoặc dùng giải pháp DNS refresh phù hợp. |
| Thay `nginx.conf` mà route không đổi | Nginx chưa reload config | Chạy `nginx -t` rồi `nginx -s reload`. |
| Thay `app.py` mà API trả dữ liệu cũ | Process Python chưa restart | Restart/recreate API (hoặc dùng reloader dev thích hợp). |
| Browser truy cập được website nhưng không gọi được API khi dùng HTTPS | Mixed content, TLS hoặc proxy/public URL sai | Dùng HTTPS cùng origin hoặc public API HTTPS hợp lệ. |
| Dữ liệu PostgreSQL biến mất sau cleanup | Xóa/switch named volume | Kiểm tra project/volume, tránh `down --volumes` ngoài ý muốn. |
| Cấu hình `ports` đúng nhưng host không bind được | Host port đã được process khác sử dụng | Chọn cổng trống, đổi `WEB_PORT` rồi áp dụng Compose. |

### Phân biệt lỗi bằng status HTTP

- **502 Bad Gateway:** proxy không lấy được phản hồi hợp lệ từ upstream; kiểm tra Nginx → API.
- **503 Service Unavailable:** backend hoặc proxy chủ động báo chưa sẵn sàng; xem health/dependency.
- **404 Not Found:** request đã tới một HTTP server nhưng route/path có thể sai; kiểm tra rewrite `/api/`.
- **200 OK nhưng dữ liệu sai:** request đã thành công ở HTTP; kiểm tra service trả response, bản code/container và nội dung nghiệp vụ.
- **Browser network error không có HTTP status:** DNS, kết nối, TLS, policy browser/CORS có thể chặn trước khi ứng dụng nhận response.

Không dùng cùng một cách sửa cho tất cả lỗi; phải xác định **request đi tới lớp nào rồi dừng**.

## 16. Triển khai thực tế: không mang hostname Docker vào bundle browser

Trong dev, `http://127.0.0.1:8080/api/info` có thể là endpoint đủ dùng. Trong staging/production, browser có thể mở `https://portal.example.com`; khi đó `fetch("/api/info")` tự dùng origin tương ứng mà không hard-code host/port cho từng môi trường.

Đây là ưu điểm của **relative API path**:

~~~javascript
const response = await fetch("/api/info");
~~~

Tuy nhiên, nó chỉ đúng khi **edge reverse proxy của từng môi trường đều cung cấp route `/api/`**. Nếu production host frontend và API trên domain khác mà không có reverse proxy cùng origin, ứng dụng phải dùng một **public API base URL** hợp lệ, đồng thời xử lý CORS/TLS/credentials.

### Vấn đề build-time so với runtime

Với frontend build bởi Vite/React/Next hoặc công cụ khác, biến như `VITE_API_URL` hoặc `NEXT_PUBLIC_API_URL` có thể được **nhúng vào bundle trong lúc build**, tùy framework. Việc đổi biến môi trường của **container Nginx phục vụ static files** sau khi build không tự thay URL đã nằm trong JS bundle. Muốn cấu hình runtime, cần một cơ chế explicit như file config JS/JSON được render lúc start hoặc route relative path dùng chung.

Không dùng `http://api:8000` làm public build-time URL chỉ vì build job chạy trong Docker network và gọi được hostname ấy. Bundle cuối chạy ở **trình duyệt người dùng**, nơi DNS và routing có thể hoàn toàn khác.

### Security và các tầng tin cậy

- Chỉ service edge/frontend nên publish port theo yêu cầu; API/DB có thể giữ internal-only.
- API vẫn phải kiểm tra authentication và authorization cho mỗi endpoint; internal network không bảo đảm mọi caller đều đáng tin.
- Không đưa password/token DB vào browser code, HTML, response API hoặc environment được expose phía client.
- Với HTTPS, cấu hình TLS termination, forwarded headers và cookie security đúng tại edge.
- Khi dùng proxy, bảo vệ khỏi client tự giả mạo `X-Forwarded-*` bằng cách thiết lập trusted proxies và xử lý header phù hợp.
- Đặt timeout, giới hạn request body, bảo vệ upload, rate limit và ghi log có kiểm soát.
- Đánh giá CSRF nếu dùng cookie/session; same-origin proxy không tự loại bỏ mọi nguy cơ.
- Network `backend`/`data` giúp phân tách quyền tiếp cận, nhưng không thay firewall, secret store và quyền truy cập ứng dụng.

## 17. Bài tập thực hành và tự đánh giá

**Bài 1 — Xác định client ở đâu.** Từ sơ đồ, viết ba địa chỉ chính xác cho browser → Nginx, Nginx → API và API → PostgreSQL. Giải thích vì sao một chuỗi `localhost` không thể dùng cho cả ba chặng.

**Bài 2 — Tự dựng stack.** Tạo `compose.yaml`, `nginx.conf`, `index.html`, `app.py` và secret source. Chạy `docker compose config -q`, `up -d --wait`, mở trang browser và chụp (hoặc ghi lại) URL thật của request `/api/info` trong DevTools.

**Bài 3 — So hai URL API.** Dùng `curl http://127.0.0.1:8080/api/info` từ host và `docker compose --profile tools run --rm probe -fsS http://api:8000/info`. Hai request đi qua network/service nào? Vì sao path khác nhau nhưng response tương đương?

**Bài 4 — Hostname Docker trong browser.** Đổi HTML fetch sang `http://api:8000/info`. Dự đoán lỗi và lý giải vì sao cấu hình thêm CORS không tự tạo DNS cho trình duyệt. Sau bài thử, khôi phục `fetch("/api/info")`.

**Bài 5 — Localhost trong reverse proxy.** Thay upstream thành `http://127.0.0.1:8000/`, validate/reload Nginx và quan sát lỗi. Tại sao browser có thể thấy 502 dù API container vẫn healthy? Khôi phục `api:8000`.

**Bài 6 — Rewrite tiền tố.** So `proxy_pass http://api:8000/;` với `proxy_pass http://api:8000;` trong `location /api/`. Backend nhận path nào khi browser gọi `/api/info`? Tại sao một cấu hình có thể trả 404?

**Bài 7 — CORS.** Giả sử bạn publish API ở `127.0.0.1:8081` và browser ở `127.0.0.1:8080`. Vì sao khác origin dù cùng host? Khi nào browser cần preflight và vì sao `curl` không chứng minh CORS đã đúng?

**Bài 8 — Host port và container port.** Giữ Nginx container listen `80`, đổi `WEB_PORT=8085`. Browser cần URL nào? Nginx có cần đổi `proxy_pass http://api:8000/` không? Vì sao?

**Bài 9 — Network segmentation.** Frontend chỉ tham gia `backend`, API tham gia `backend` và `data`, DB chỉ tham gia `data`. Service nào có thể resolve `db`? Vì sao không thêm DB vào network frontend khi không cần?

**Bài 10 — Healthcheck chưa đủ.** Giả sử Nginx healthy nhờ trả static index nhưng `/api/info` báo 502. Hãy viết ba phép thử ở host, probe và API để xác định lỗi nằm ở proxy, API hay database.

**Bài 11 — Recreate container API.** Dùng `docker compose up -d --force-recreate api` trong lab và kiểm tra URL browser. Nếu 502 xuất hiện nhưng probe gọi `api:8000` được, bước kiểm tra nào liên quan Nginx upstream IP/DNS cache? Làm thế nào reload an toàn?

**Bài 12 — Trình duyệt trên thiết bị khác.** Laptop chạy Docker và publish frontend `127.0.0.1:8080:80`. Điện thoại cùng Wi-Fi dùng `http://127.0.0.1:8080` có đúng không? Cần thay đổi những gì khi muốn cho truy cập LAN một cách có kiểm soát?

**Bài 13 — Build frontend.** Một SPA build với `PUBLIC_API_URL=http://api:8000` bên trong CI. Vì sao build có thể thành công nhưng browser của người dùng không gọi được API? Đề xuất relative path hoặc public URL/runtime config đúng.

**Bài 14 — Database secret.** DB dùng `POSTGRES_PASSWORD_FILE` và named volume; tại sao browser không nên biết password? Tại sao API demo không được cấp secret dù có thể mở TCP tới DB? Trong API thật thực hiện SQL, bạn sẽ cấp credential thế nào?

**Bài 15 — Route sai với dữ liệu đúng.** `GET /api/info` trả 404 nhưng `GET /info` từ probe trả 200. Hãy giải thích sự khác biệt giữa lỗi routing và lỗi networking. Kiểm tra cấu hình nào ở Nginx?

**Bài 16 — Checklist vận hành.** Thiết kế một checklist triển khai đa tầng gồm: đúng public origin, route `/api`, upstream service DNS/port, network membership, TLS/CORS, auth, secret scope, health/end-to-end checks, data volume và cơ chế reload/recreate khi API thay IP.

**Tiêu chí đạt:** bạn mô tả được **trình duyệt dùng địa chỉ public/cùng origin** còn **container dùng service DNS/cổng nội bộ**; phân biệt `localhost` ở các vị trí; viết được reverse proxy có path rewrite đúng; hiểu CORS không phải giải pháp cho hostname Docker; biết xác minh từ browser, proxy và API; và thiết kế network, secret, volume, healthcheck phù hợp cho một ứng dụng nhiều tầng.

## Ghi nhớ

**Không có một API URL đúng cho mọi ngữ cảnh.** Browser chạy trên máy người dùng phải gọi **URL mà máy đó phân giải và route được**, thường là `/api/...` qua cùng origin với website hoặc một public API domain hợp lệ. Nginx/reverse proxy chạy trong container có thể dùng **`http://api:8000`** nhờ Docker DNS và network chung; API container lại dùng **`db:5432`** để kết nối cơ sở dữ liệu. `localhost` luôn phụ thuộc nơi tiến trình chạy, còn host published port không thay cổng nội bộ của service. Kiểm tra cả browser request, proxy upstream và container-to-container connection; giữ API/DB không publish khi không cần, bảo vệ secret và dữ liệu bền vững, và không xem CORS/healthcheck là cách sửa một đường đi mạng bị cấu hình sai.
