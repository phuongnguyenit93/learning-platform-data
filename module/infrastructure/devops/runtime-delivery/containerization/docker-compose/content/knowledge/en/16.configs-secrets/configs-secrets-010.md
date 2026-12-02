# Xử lý thiếu tệp cấu hình hoặc bí mật trước khi khởi động ứng dụng

Trong chương **Configs và secrets**, Docker Compose giúp khai báo **file cấu hình** và **file chứa dữ liệu nhạy cảm** mà từng service được phép đọc. Tuy nhiên, một khai báo `configs:` hoặc `secrets:` hợp lệ về cú pháp không bảo đảm rằng file nguồn đang tồn tại, có nội dung phù hợp, có quyền đọc hoặc sẽ sẵn sàng ở đúng đường dẫn lúc tiến trình ứng dụng khởi động.

Ví dụ, PostgreSQL dùng `POSTGRES_PASSWORD_FILE=/run/secrets/db_password`; nếu file secret chưa được chuẩn bị, Compose có thể thất bại khi tạo container. Nếu file có tồn tại nhưng rỗng, service có thể từ chối khởi tạo database. Một API đọc `/etc/lab/app.ini` có thể bị lỗi khi file bị xóa, thiếu section hoặc không đủ quyền. Những vấn đề này nên được phát hiện **càng sớm càng tốt**, trước khi một stack phát triển/kiểm thử tích hợp hoạt động dở dang.

Bài học hướng dẫn quy trình **fail fast** cho Docker Compose: kiểm tra file nguồn trước `up`, kiểm tra cấu hình Compose, xác minh file mount bên trong container, để ứng dụng xác thực nội dung và dừng rõ ràng khi thiếu dữ liệu bắt buộc. Bạn sẽ thực hành trên stack **Python API + PostgreSQL** có network nội bộ, named volume, secret và healthcheck; đồng thời học cách xử lý an toàn mà không in mật khẩu ra log hoặc xóa dữ liệu database để sửa lỗi cấu hình.

## 1. Phân biệt config, secret, environment và volume

Không phải mọi giá trị ứng dụng cần đều nên đặt vào biến môi trường hoặc Docker image. Compose cung cấp các cơ chế có vai trò khác nhau:

| Cơ chế | Dữ liệu phù hợp | Service nhận dữ liệu thế nào? | Lưu ý quan trọng |
| --- | --- | --- | --- |
| `configs` | Cấu hình không bí mật: file INI, YAML, JSON, template, policy | File được mount vào container được cấp quyền | Kiểm tra đường dẫn, cấu trúc và quyền đọc. |
| `secrets` | Mật khẩu, API token, chứng chỉ/private key cần bảo vệ | File được mount vào container được cấp quyền | Không in nội dung; file-backed local Compose không tự trở thành vault mã hóa. |
| `environment` | Biến runtime thường: host, port, mode, đường dẫn file | Key/value trong môi trường tiến trình | Không phù hợp để giấu mật khẩu trong mô hình/metadata dễ inspect. |
| `env_file` | Tập biến runtime của một service | Biến môi trường được truyền cho service | Không đồng nghĩa với secret file mount. |
| `.env` cho Compose CLI | Biến nội suy như `${APP_PORT:-8080}` | Thay giá trị trong mô hình Compose | **Không tự truyền mọi biến vào container.** |
| `volumes` | Database, upload, cache cần giữ hoặc host bind | Filesystem mount có vòng đời riêng | Không thay thế config/secret; chú ý dữ liệu bền vững. |

Hai ví dụ:

~~~yaml
services:
  api:
    environment:
      APP_CONFIG_FILE: /etc/lab/app.ini
    configs:
      - source: api_settings
        target: /etc/lab/app.ini

configs:
  api_settings:
    file: ./config/app.ini
~~~

~~~yaml
services:
  db:
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**`APP_CONFIG_FILE` và `POSTGRES_PASSWORD_FILE` chỉ chứa đường dẫn** mà chương trình cần mở. Nội dung file được cấp thông qua `configs`/`secrets`. Việc khai báo `APP_CONFIG_FILE=/etc/lab/app.ini` **không tự tạo** `app.ini`; tương tự, `POSTGRES_PASSWORD_FILE` không tự sinh mật khẩu.

### Configs và secrets không tự là image hoặc volume bền vững

- Source `file: ./config/app.ini` hoặc `file: ./secrets/db_password.txt` là **file do người vận hành/CI chuẩn bị**. Không phải một volume được Docker tự đổ đầy nội dung theo ý ứng dụng.
- Compose gắn nội dung cho **service được khai báo cấp quyền**. Service khác không tự có file đó chỉ vì cùng network/project.
- Một file secret vẫn là dữ liệu nhạy cảm **ở nơi nguồn của nó tồn tại**. Với Docker Compose local, nguồn file-backed thường được thực hiện qua bind mount; không nên khẳng định nó đã được mã hóa hoặc lưu trong kho bí mật.
- Config và secret có thể khác cách triển khai giữa Docker Compose local, Docker Swarm và các nền tảng khác. Các tùy chọn ownership/mode cần kiểm tra ở **runtime đang dùng**, không chỉ dựa vào YAML.
- Dữ liệu PostgreSQL trong named volume có vòng đời khác config/secret. Thay file password không đồng nghĩa database đã tự đổi password của user tồn tại.

## 2. Những loại lỗi “thiếu tệp” thực sự cần phân biệt

Cùng một thông báo ứng dụng “không đọc được config” có thể do nhiều nguyên nhân:

| Tình huống | Dấu hiệu | Hướng kiểm tra |
| --- | --- | --- |
| File nguồn **không tồn tại** | Host `test -f` thất bại; Compose có thể báo lỗi source/mount | Tên file, thư mục, đường dẫn tương đối, việc cấp file ở CI. |
| File là **thư mục thay vì tệp** | Mount file không phù hợp; runtime báo is a directory | Kiểm tra loại đường dẫn bằng `test -f` hoặc công cụ OS tương ứng. |
| File **rỗng** | File tồn tại nhưng secret/config thiếu giá trị | `test -s`, kích thước file; ứng dụng kiểm tra nội dung bắt buộc. |
| File có nội dung nhưng **không hợp lệ** | App không tìm thấy key, parse error, giá trị ngoài phạm vi | Xác thực schema/section/key; không chỉ kiểm tra tồn tại. |
| File không đọc được vì **quyền** | `Permission denied`, `EACCES` | UID/GID tiến trình, mode/ACL, quyền thư mục cha, mount policy. |
| Đường dẫn **trong container sai** | Source host tồn tại nhưng app mở nhầm target | Đối chiếu `target` và biến `*_FILE`, inspect mount. |
| Service **chưa được cấp** config/secret | Không có file dưới đường dẫn mong đợi | Xem `services.<name>.configs/secrets`; khai báo top-level chưa đủ. |
| File được thay nhưng app vẫn dùng **giá trị cũ** | Runtime đọc config một lần lúc start | Cần restart/recreate/reload có kiểm soát và kiểm tra quá trình rotation. |
| External config/secret không tồn tại | Compose/platform báo đối tượng external không tìm thấy | Cấp object ở môi trường đích trước; không tự giả định Compose sẽ tạo. |

Nên tách rõ **tồn tại** (existence), **đọc được** (readability), **không rỗng** (nonempty), **đúng định dạng** (validity), **đúng nguồn** (provenance) và **sẵn sàng ở runtime** (availability). Một câu lệnh duy nhất hiếm khi xác thực đủ sáu yếu tố.

## 3. Fail fast: kiểm tra trước khi tạo container

Khi thiếu file bắt buộc, tốt hơn nên **dừng bước triển khai** trước khi `docker compose up` khởi tạo một phần stack. Compose không phải hệ thống transaction đảm bảo mọi service hoặc không service nào được tạo; một số dependency/container có thể đã chạy trước khi service khác báo lỗi.

Một trình tự gợi ý:

~~~mermaid
flowchart TD
    A["Nguồn cấu hình và secret do người vận hành/CI cấp"]
    A --> B{"File nguồn tồn tại, là tệp, đọc được và không rỗng?"}
    B -->|"Không"| X["Dừng trước docker compose up"]
    B -->|"Có"| C["Kiểm tra cấu trúc nội dung không bí mật"]
    C --> D{"docker compose config -q hợp lệ?"}
    D -->|"Không"| Y["Sửa YAML / biến nội suy / cấu hình"]
    D -->|"Có"| E["docker compose up -d --build --wait"]
    E --> F{"Containers chạy và healthchecks đạt?"}
    F -->|"Không"| G["ps/logs/inspect mount; kiểm tra runtime user"]
    F -->|"Có"| H["Thử endpoint, kết nối và dữ liệu thực tế"]
~~~

**`docker compose config -q` là bước cần nhưng chưa đủ.** Nó kiểm tra mô hình và nội suy; tùy phiên bản/loại nguồn, nó có thể phát hiện một số lỗi file. Tuy nhiên **không nên dựa duy nhất vào nó** để chứng minh file nguồn có nội dung đúng, process trong container đọc được, ứng dụng chấp nhận config hoặc secret đã hợp lệ. Các việc đó cần kiểm tra riêng.

### 3.1. Shell POSIX: kiểm tra file bắt buộc

Giả sử project có `config/app.ini` và `secrets/db_password.txt`, người học có thể dùng đoạn preflight sau **tại gốc project**:

~~~sh
#!/bin/sh
set -eu

for file in ./config/app.ini ./secrets/db_password.txt; do
  if [ ! -f "$file" ]; then
    printf 'Required regular file missing: %s\n' "$file" >&2
    exit 1
  fi

  if [ ! -r "$file" ]; then
    printf 'Required file unreadable to preflight user: %s\n' "$file" >&2
    exit 1
  fi

  if [ ! -s "$file" ]; then
    printf 'Required file is empty: %s\n' "$file" >&2
    exit 1
  fi
done

docker compose config -q
docker compose up -d --build --wait
~~~

Các điểm quan trọng:

- `-f` xác nhận **regular file**, tránh nhầm thư mục.
- `-r` xác nhận **tài khoản chạy preflight** đọc được; **không đủ** để chứng minh UID của ứng dụng trong container đọc được.
- `-s` xác nhận kích thước khác 0; một file chỉ chứa khoảng trắng vẫn có thể không có giá trị hợp lệ.
- Script chỉ in **đường dẫn file** khi lỗi, **không in nội dung secret**.
- `set -e` khiến script dừng khi `docker compose config -q` hoặc `up` trả mã lỗi khác 0.
- Dùng `set -u` để phát hiện biến shell chưa đặt trong chính script; không thay cho kiểm tra biến nội suy bắt buộc của Compose.
- Nếu preflight được lưu thành script ở nơi khác, phải chuyển tới **đúng thư mục dự án** trước khi gọi các lệnh hoặc truyền đường dẫn absolute một cách rõ ràng. Đừng nhầm `./...` được shell hiểu từ thư mục đang chạy với `file: ./...` được Compose phân giải theo file Compose.

Với hệ thống thật, cần thêm **validate nội dung** của `app.ini` và chính sách quản lý credentials trước khi build/push/release. Phần lab sẽ có kiểm tra cấu trúc ngay trong mã Python để tránh việc một file “khác rỗng nhưng vô nghĩa” lọt qua.

### 3.2. Windows PowerShell: preflight tương đương

Trên môi trường dùng PowerShell, kiểm tra file theo cách tương ứng:

~~~powershell
$requiredFiles = @(".\config\app.ini", ".\secrets\db_password.txt")

foreach ($file in $requiredFiles) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
        throw "Required regular file missing: $file"
    }

    if ((Get-Item -LiteralPath $file).Length -eq 0) {
        throw "Required file is empty: $file"
    }
}

docker compose config -q
if ($LASTEXITCODE -ne 0) {
    throw "Compose configuration validation failed"
}

docker compose up -d --build --wait
if ($LASTEXITCODE -ne 0) {
    throw "Compose startup/healthcheck failed"
}
~~~

`Test-Path` và `Length` không chứng minh người dùng/process bên trong Linux container sẽ đọc được source qua lớp Docker Desktop. Khi nghi ngờ ACL hoặc quyền mount, cần quan sát container và Docker Engine. Đây là ví dụ cho **file nguồn đã được cấp sẵn**; không có bước ghi mật khẩu vào log hay tự tạo secret mặc định.

## 4. Đường dẫn file: phân biệt nguồn host và đích trong container

Với khai báo:

~~~yaml
configs:
  api_settings:
    file: ./config/app.ini

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

`file` trỏ tới đường dẫn **nguồn** trong không gian filesystem của nơi Compose đọc project/daemon chia sẻ tương ứng; đường dẫn tương đối của `file:` được xác định theo file Compose và cách ghép cấu hình. Điều này **khác** việc shell đọc `./config/app.ini` theo thư mục làm việc hiện hành.

Trong service:

~~~yaml
services:
  api:
    configs:
      - source: api_settings
        target: /etc/lab/app.ini

  db:
    secrets:
      - db_password
~~~

- `/etc/lab/app.ini` là **đích bên trong container API**.
- Với secret dạng ngắn `- db_password` trên Linux container, đường dẫn đích mặc định là **`/run/secrets/db_password`**, trong **container DB**.
- Config và secret top-level chỉ là khai báo **nguồn**; service cần **cấp quyền sử dụng** bằng `configs` hoặc `secrets` của chính service.
- Một file nằm trong project không tự đi vào container nếu chưa mount/copy/cấp nguồn một cách tường minh.
- Đường dẫn có khác biệt chữ hoa/chữ thường có thể chạy trên host này nhưng không chạy trên Linux filesystem khác. Dùng tên nhất quán và kiểm tra trên CI.

**Không sửa bằng cách trỏ ứng dụng vào đường dẫn host.** Ví dụ, app Python không nên mở `./secrets/db_password.txt` nếu file thực sự được mount vào `/run/secrets/db_password` bên trong container. Hãy đối chiếu **source → target → biến path → hành vi của tiến trình**.

## 5. Lab nhiều container: API đọc config file, PostgreSQL đọc secret

Lab gồm:

1. **`db`**: PostgreSQL có mật khẩu khởi tạo từ **secret file**, named volume dữ liệu và healthcheck.
2. **`api`**: Python HTTP server dùng config file INI để biết môi trường và hostname/cổng PostgreSQL; trước khi mở cổng, chương trình **kiểm tra file tồn tại, đọc được và có các key hợp lệ**. API phụ thuộc DB healthy và chỉ publish cổng HTTP ra loopback host.
3. **`backend`**: network để API phân giải hostname service `db`.
4. **Preflight ở host**: kiểm tra cả hai file nguồn trước khi gọi Compose.

Ví dụ tập trung vào cơ chế **kiểm tra đầu vào và đường đi dữ liệu**; API chỉ kiểm tra kết nối TCP tới PostgreSQL, **chưa thực hiện xác thực SQL**. Mục đích là phân biệt lỗi config/secret với lỗi network và database readiness, không xây một API production.

### 5.1. Cấu trúc project

Tạo thư mục `configs-secrets-lab`:

~~~text
configs-secrets-lab/
├── compose.yaml
├── .env
├── app/
│   ├── Dockerfile
│   └── app.py
├── config/
│   └── app.ini
└── secrets/
    └── db_password.txt
~~~

File secret phải do người vận hành/CI cấp. Với bài lab cá nhân có thể tạo **mật khẩu thử nghiệm riêng**, không tái sử dụng credential thật. Không đưa nội dung file vào Git, log, ảnh chụp hoặc tài liệu xuất bản.

`.env`:

~~~dotenv
API_PORT=8080
APP_IMAGE_TAG=dev
~~~

Hai biến này phục vụ **nội suy Compose**, không phải mật khẩu. Đừng ghi mật khẩu thật vào `.env` rồi nghĩ file đó đã thành một cơ chế bảo vệ secret.

### 5.2. File config không bí mật

`config/app.ini`:

~~~ini
[app]
mode = development

[database]
host = db
port = 5432
~~~

Các trường:

- `[app].mode` là nhãn môi trường được API trả trong HTTP response để dễ kiểm chứng.
- `[database].host=db` là **tên service Compose** trên network `backend`, không phải `localhost` của API.
- `[database].port=5432` là **cổng bên trong container PostgreSQL**; DB không cần publish 5432 lên host để API truy cập.

Cấu hình không chứa password/token, nên có thể được kiểm tra định dạng và chia sẻ khi cần. Nếu một config thực tế chứa thông tin nhạy cảm, nên tách phần đó ra secret và kiểm soát đầu ra công cụ.

### 5.3. File secret PostgreSQL

Tạo `secrets/db_password.txt` chứa một mật khẩu lab mạnh ở một dòng, ví dụ bằng trình soạn thảo hoặc cơ chế cấp secret của môi trường. **Không sử dụng password thật hoặc tài khoản production.** Đặt file ngoài Git, cấu hình `.gitignore` và quản lý quyền host/ACL phù hợp.

**Lưu ý tính tương thích khi đặt quyền:** với file-backed secret của Docker Compose local, việc mount thường dựa trên cơ chế bind mount. Một file nguồn bị khóa chỉ đọc cho UID trên host có thể gây `Permission denied` đối với tiến trình không đặc quyền trong container, đặc biệt trên Linux Engine, rootless hoặc user namespace. Không áp dụng `chmod 600` mù quáng rồi giả định mọi image đều đọc được; hãy bảo vệ file nguồn theo policy host **và** kiểm tra user thực sự đọc được đường dẫn mount. Cũng không dùng `chmod 777` để sửa lỗi.

### 5.4. Dockerfile của API

`app/Dockerfile`:

~~~dockerfile
FROM python:3.12-alpine

WORKDIR /opt/app
COPY app.py .

USER 10001:10001
EXPOSE 8000

CMD ["python", "app.py"]
~~~

Chương trình Python chạy bằng UID/GID không đặc quyền. File config cần được mount read-only với quyền đọc phù hợp cho UID này. Nếu Dockerfile chạy bằng UID root thay vì `10001`, một số lỗi quyền có thể bị che, nên lab cố tình dùng non-root để kiểm chứng thực tế.

### 5.5. Python API kiểm tra cấu hình ngay lúc khởi động

`app/app.py`:

~~~python
import configparser
import json
import os
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def load_settings(path):
    parser = configparser.ConfigParser(interpolation=None)

    try:
        with open(path, "r", encoding="utf-8") as stream:
            parser.read_file(stream)
    except (OSError, UnicodeError, configparser.Error) as exc:
        raise ValueError(
            f"Cannot read valid application config at {path}: "
            f"{type(exc).__name__}"
        ) from exc

    if not parser.has_section("app") or not parser.has_section("database"):
        raise ValueError("Missing required [app] or [database] section")

    mode = parser.get("app", "mode", fallback="").strip()
    host = parser.get("database", "host", fallback="").strip()
    port_text = parser.get("database", "port", fallback="").strip()

    if not mode or not host:
        raise ValueError("Required app.mode or database.host is empty")

    try:
        port = int(port_text)
    except ValueError as exc:
        raise ValueError("database.port must be an integer") from exc

    if not 1 <= port <= 65535:
        raise ValueError("database.port must be between 1 and 65535")

    return mode, host, port


class Handler(BaseHTTPRequestHandler):
    def database_tcp_ready(self):
        try:
            with socket.create_connection(
                (self.server.db_host, self.server.db_port),
                timeout=2,
            ):
                return True
        except OSError:
            return False

    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not found")
            return

        ready = self.database_tcp_ready()
        status_code = 200 if ready else 503
        if self.path == "/health":
            payload = {"status": "ok" if ready else "dependency_unavailable"}
        else:
            payload = {
                "mode": self.server.app_mode,
                "database_tcp_reachable": ready,
            }

        encoded = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


if __name__ == "__main__":
    config_path = os.environ.get(
        "APP_CONFIG_FILE",
        "/etc/lab/app.ini",
    )

    try:
        mode, db_host, db_port = load_settings(config_path)
    except ValueError as exc:
        # Chỉ in tên lỗi cấu hình, không in dữ liệu bí mật.
        print(f"STARTUP CONFIG ERROR: {exc}", file=sys.stderr)
        sys.exit(78)

    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    server.app_mode = mode
    server.db_host = db_host
    server.db_port = db_port
    print(f"Application started in mode={mode}", flush=True)
    server.serve_forever()
~~~

Các điểm cốt lõi:

- App mở chính xác **`APP_CONFIG_FILE`** khi khởi động. Nếu file không đọc được/không đúng INI, app **thoát khác 0**, không âm thầm chạy với config sai.
- App kiểm tra hai section bắt buộc, hai giá trị không rỗng và cổng nằm trong khoảng hợp lệ. Một file chỉ chứa vài ký tự nhưng sai định dạng không qua được bước này.
- Thông báo lỗi cho biết **loại lỗi và vị trí file**, không in secret. File này chỉ chứa cấu hình không nhạy cảm nhưng cách xử lý lỗi vẫn nên theo nguyên tắc không lộ dữ liệu.
- `/health` thử mở TCP tới DB. Phép thử này **không xác thực password và không chứng minh một câu SQL sẽ thành công**; nó là một lớp kiểm tra khác sau preflight.
- Với DB tạm mất kết nối, HTTP endpoint có thể trả 503. Một hệ thống thật cần thêm retry/backoff, timeout, logging có cấu trúc và thiết kế health/readiness phù hợp.
- `USER 10001:10001` nhắc bạn kiểm tra quyền đọc **trong container**, không chỉ quyền của tài khoản đang chạy script preflight trên host.

### 5.6. Compose YAML hoàn chỉnh

`compose.yaml`:

~~~yaml
name: configs-secrets-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: labuser
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", 'pg_isready -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"']
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  api:
    image: "configs-secrets-lab-api:${APP_IMAGE_TAG:-dev}"
    build:
      context: ./app
      dockerfile: Dockerfile
    environment:
      APP_CONFIG_FILE: /etc/lab/app.ini
    configs:
      - source: api_settings
        target: /etc/lab/app.ini
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:${API_PORT:-8080}:8000"
    networks:
      - backend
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

networks:
  backend: {}

volumes:
  db_data: {}

configs:
  api_settings:
    file: ./config/app.ini

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Dòng `configs.api_settings.file` đọc **file nguồn trên host/project**. Dòng `services.api.configs.target` xác định **nơi file xuất hiện trong container**. API biết nơi ấy qua `APP_CONFIG_FILE`. Tương tự, `secrets.db_password.file` là nguồn của password, `services.db.secrets` cấp secret cho DB, và PostgreSQL đọc nó bằng `POSTGRES_PASSWORD_FILE`.

**Đối chiếu hai lớp cấu hình:**

| File/đường dẫn | Tồn tại ở đâu? | Ai cần đọc? |
| --- | --- | --- |
| `./config/app.ini` | Trong source/project trên host hoặc môi trường CI | Docker Compose/Engine cần truy cập file nguồn. |
| `/etc/lab/app.ini` | Bên trong container `api` | Tiến trình API UID `10001`. |
| `./secrets/db_password.txt` | Nguồn secret do người vận hành/CI cấp | Compose/Engine và quy trình cấp secret. |
| `/run/secrets/db_password` | Bên trong container `db` | Entrypoint PostgreSQL theo yêu cầu image. |
| `/var/lib/postgresql/data` | Trong `db`, gắn named volume `db_data` | PostgreSQL ghi dữ liệu bền vững. |
| `127.0.0.1:8080` | Host publish API, sau nội suy `API_PORT` | Trình duyệt/curl trên host. |

DB không khai báo `ports` nên API kết nối qua `db:5432` trên network chung. API có `depends_on.condition: service_healthy` để chờ DB khỏe khi khởi động, nhưng **không** thay thế việc ứng dụng xử lý mất kết nối về sau.

## 6. Chạy quy trình chuẩn: file → config → up → runtime checks

### 6.1. Kiểm tra file nguồn trước `up`

Tại gốc project, có thể làm bằng lệnh đơn giản (POSIX shell):

~~~bash
test -f ./config/app.ini
test -r ./config/app.ini
test -s ./config/app.ini

test -f ./secrets/db_password.txt
test -r ./secrets/db_password.txt
test -s ./secrets/db_password.txt
~~~

Nếu dùng script đầy đủ ở mục 3, các kiểm tra sẽ được gom thành một bước dừng ngay khi lỗi. Không chạy nối tiếp các lệnh trên mà bỏ qua mã thoát; một `test` thất bại không tự dừng một shell tương tác thông thường.

Kiểm tra mô hình:

~~~bash
docker compose version
docker compose config -q
docker compose config
~~~

`config` có thể hiển thị đường dẫn file nguồn và biến cấu hình. Nó **không phải phép thử đọc config với UID 10001**. Không đăng output của `docker compose config` lên nơi công khai nếu bạn có thể đã đưa giá trị nhạy cảm vào trường environment hoặc biến nội suy.

### 6.2. Khởi động và xem trạng thái

~~~bash
docker compose up -d --build --wait
docker compose ps -a
docker compose logs --tail=50 db
docker compose logs --tail=50 api
~~~

`--build` build image API trước khi áp dụng. `--wait` yêu cầu Compose đợi service running/healthy theo healthcheck được khai báo; tùy phiên bản Compose, nếu không hỗ trợ, dùng `docker compose up -d --build` rồi xem `ps`/`logs`. PostgreSQL lần đầu cần tạo thư mục dữ liệu trước khi healthy; API được khởi động sau khi điều kiện `depends_on` được thỏa.

Kết quả mong đợi khi file hợp lệ và có quyền đọc:

- `db` healthy sau khi PostgreSQL sẵn sàng nhận kết nối.
- `api` chạy bằng user `10001:10001` và mở HTTP cổng `8000` bên trong container.
- API endpoint `/health` trả HTTP 200 khi mở TCP tới `db:5432` thành công.
- Named volume `configs-secrets-lab_db_data` giữ dữ liệu DB khi container được tạo lại, trừ khi project/volume name bị thay đổi hoặc volume bị xóa.

### 6.3. Quan sát file đã được mount ở đúng nơi

Không in nội dung secret. Kiểm tra sự hiện diện và khả năng đọc theo cách an toàn:

~~~bash
docker compose exec api sh -c 'id; test -r /etc/lab/app.ini && echo "config readable"'
docker compose exec api sh -c 'ls -ldn /etc/lab /etc/lab/app.ini'
docker compose exec db sh -c 'test -r /run/secrets/db_password && echo "secret readable"'
docker compose exec db sh -c 'test -s /run/secrets/db_password && echo "secret nonempty"'
~~~

Lệnh `exec db` ở ví dụ kiểm tra dưới user được container cấu hình mặc định. Để xác định chính xác user nào đọc secret trong tiến trình khởi động, cần quan sát entrypoint/image và runtime; **không mặc định `exec` luôn chạy bằng cùng user hiệu lực của mọi subprocess**.

Kiểm tra API trên host:

~~~bash
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
~~~

Nếu `API_PORT` khác 8080, dùng cổng thực từ `docker compose port api 8000`. Response dự kiến khi kết nối TCP tới PostgreSQL được:

~~~json
{
  "mode": "development",
  "database_tcp_reachable": true
}
~~~

Health response:

~~~json
{"status":"ok"}
~~~

Những JSON này **không chứa password**. Việc API trả healthy **không chứng minh authentication PostgreSQL hoặc migration đã thành công** — các phép thử đó cần có SQL/client phù hợp.

## 7. Bài thử lỗi 1: thiếu file config ngay từ nguồn

Bài này được thực hiện **trên project lab**, không thử trên stack chứa dữ liệu thật. Khi đã có kết quả baseline, dừng stack nhưng **giữ named volume**:

~~~bash
docker compose down
~~~

Tạm đổi tên `config/app.ini` thành `config/app.ini.bak` bằng file manager hoặc lệnh shell phù hợp. Với POSIX shell:

~~~bash
mv ./config/app.ini ./config/app.ini.bak
~~~

Giờ thử bước kiểm tra nguồn:

~~~bash
test -f ./config/app.ini
~~~

Kết quả là **exit code khác 0** vì file chính không tồn tại. Script preflight ở mục 3 nên dừng **trước khi gọi `up`**, chỉ nêu đường dẫn thiếu. Điều này giúp tránh stack được tạo dở dang.

Nếu bỏ qua preflight và chạy `docker compose up -d api`, tùy phiên bản/implementation, Compose hoặc Engine có thể báo lỗi khi đọc/mount config source. **Không nên dựa vào chi tiết thông báo lỗi đồng nhất trên mọi Docker Compose/Engine.**

Khôi phục file:

~~~bash
mv ./config/app.ini.bak ./config/app.ini
~~~

Sau đó chạy lại preflight và `up` để xác nhận cấu hình đã được phục hồi. Trên Windows PowerShell dùng `Rename-Item` hoặc file manager với đường dẫn tương ứng. Đừng xóa file config gốc khi chỉ muốn mô phỏng lỗi: **đổi tên và hoàn nguyên** sẽ ít rủi ro hơn.

### Lỗi ở nguồn khác lỗi bên trong container

Nếu file nguồn tồn tại nhưng `APP_CONFIG_FILE` trong container lại trỏ sai, preflight ở host có thể **PASS** mà ứng dụng vẫn lỗi. Khi đó xem ba giá trị:

1. `configs.api_settings.file` đang trỏ tới file nguồn nào?
2. `services.api.configs.target` mount vào đường dẫn nào?
3. `APP_CONFIG_FILE` và code Python thực sự mở đường dẫn nào?

**Ba đường dẫn phải khớp theo vai trò của chúng**, không cần viết giống nhau.

## 8. Bài thử lỗi 2: secret thiếu, rỗng hoặc không đọc được

### 8.1. Secret thiếu

Tại project lab, dừng stack `docker compose down`; tạm đổi tên file secret, không in nội dung:

~~~bash
mv ./secrets/db_password.txt ./secrets/db_password.txt.bak
test -f ./secrets/db_password.txt
~~~

Preflight phải báo thiếu và dừng. Khôi phục bằng:

~~~bash
mv ./secrets/db_password.txt.bak ./secrets/db_password.txt
~~~

Khi secret file không tồn tại, một số bản Compose có thể phát hiện ở bước đọc project/config, một số thông báo lỗi xuất hiện khi tạo service. Trong mọi trường hợp, **fail-fast host check** giúp có thông báo rõ ràng và tránh phụ thuộc vào điểm phát hiện của runtime.

### 8.2. Secret rỗng

Một file 0 byte vẫn thỏa điều kiện **tồn tại**, nhưng không phù hợp làm mật khẩu DB. Kiểm tra `test -s ./secrets/db_password.txt` hoặc `(Get-Item ...).Length` trên PowerShell. **Không in nội dung mật khẩu ra terminal.**

Nếu PostgreSQL khởi tạo dữ liệu mới bằng password rỗng, official image thường từ chối khởi tạo an toàn khi không có password hợp lệ và không đặt cơ chế auth khác. Nhưng **không nên dùng lỗi startup của PostgreSQL làm bước xác thực đầu tiên**; file rỗng phải bị chặn từ preflight.

Cẩn trọng: nếu `db_data` đã có database khởi tạo từ trước, đổi file password thành rỗng hay nội dung khác có thể không tạo cùng lỗi khởi tạo. Điều đó **không có nghĩa file secret đã hợp lệ**, vì quy trình khởi tạo chỉ chạy trên data directory trống. Đừng xóa named volume để tái hiện lỗi nếu dữ liệu có giá trị.

### 8.3. Secret không đọc được do quyền

File có thể đọc được với account chạy preflight nhưng không đọc được bởi process trong container. Nguyên nhân có thể là:

- File nguồn host có permission/ACL không tương thích với user trong container.
- Docker Engine rootless hoặc user namespace ánh xạ UID/GID theo cách khác.
- File-backed secret có hành vi bind mount khác với secret store của môi trường orchestration.
- File/đường dẫn cha không cấp quyền traverse/read phù hợp; SELinux hoặc chính sách host hạn chế.
- Cấu hình sai khiến secret được mount ở đường dẫn khác với `POSTGRES_PASSWORD_FILE`.

Không sửa bằng `chmod 777` hoặc đổi toàn bộ service sang root. Hãy xem file source/mount, UID/GID của tiến trình đọc, quyền thư mục cha, policy của nền tảng và phạm vi quyền tối thiểu cần cấp. Khi chẩn đoán, **không copy hoặc print nội dung secret**.

## 9. Bài thử lỗi 3: config tồn tại nhưng sai cấu trúc

Giả sử `config/app.ini` vẫn có nội dung, nhưng bạn thay nó thành:

~~~ini
[app]
mode = development

[database]
host = db
port = not-a-number
~~~

Preflight `test -f -r -s` sẽ **PASS**, vì file có mặt và không rỗng. Nhưng Python API gọi `int(port_text)` khi khởi động; lỗi `database.port must be an integer` khiến process thoát mã `78`.

Khác với thiếu source mount, lỗi này được bắt bởi **validation ở lớp ứng dụng**. Xem:

~~~bash
docker compose up -d --build
docker compose ps -a
docker compose logs --tail=50 api
~~~

Nếu trước đó container đã chạy và file-backed config được cập nhật, cách thay đổi có hiệu lực phụ thuộc cách mount và lúc app đọc file. Để thử kết quả khởi động cho chắc, hãy dùng `docker compose up -d --force-recreate api` sau khi sửa config trong lab (không dùng với dữ liệu production tùy tiện). Lỗi log dự kiến nêu `STARTUP CONFIG ERROR` và tên trường cần sửa, **không lộ secret**.

Khôi phục:

~~~ini
[app]
mode = development

[database]
host = db
port = 5432
~~~

Sau khi file đúng, chạy lại `up` để tạo/khởi động service API phù hợp. Lưu ý ứng dụng Python trong lab **đọc config một lần khi start**; đổi file nguồn khi process đang chạy không tự làm nó áp dụng giá trị mới.

### Nguyên tắc validation theo tầng

| Tầng | Kiểm tra được | Không kiểm tra được |
| --- | --- | --- |
| Host preflight | File nguồn tồn tại, đúng loại, đọc được với user host, không rỗng | UID thực trong container, chính xác ngữ nghĩa ứng dụng. |
| `docker compose config -q` | Cấu trúc Compose và nội suy các giá trị bắt buộc; một số vấn đề nguồn tùy implementation | Toàn bộ schema nội dung và bí mật có đúng không. |
| Runtime mount check | File có ở đúng path container và user kiểm tra đọc được | Giá trị có hợp lệ với ứng dụng hoặc backend không. |
| Application startup validation | Section/key/port/mật khẩu-format theo logic ứng dụng | Dịch vụ bên ngoài có khỏe hoặc credential được backend chấp nhận không. |
| Health/integration tests | Endpoint phản hồi, phụ thuộc kết nối, thao tác nghiệp vụ có thể chạy | Mọi tình huống production và các tác động thay đổi về sau. |

Một quy trình tốt cần phối hợp nhiều tầng, **không dùng healthcheck thay cho preflight** hay preflight thay cho ứng dụng tự validate.

## 10. Tại sao `depends_on` và healthcheck không giải quyết file thiếu?

`depends_on` điều phối thứ tự khởi động; điều kiện `service_healthy` giúp Compose chờ dependency khỏe. Nhưng nó **không tạo config/secret file** và cũng không tự sửa quyền.

Trong lab:

~~~yaml
depends_on:
  db:
    condition: service_healthy
~~~

có nghĩa API chỉ được khởi động sau khi PostgreSQL được đánh giá healthy trong quá trình startup. Nếu `app.ini` không tồn tại hoặc sai, API vẫn có thể không khởi động được, dù DB đã healthy. Nếu secret DB thiếu, DB có thể không khởi động, khiến API không có dependency healthy để tiếp tục.

**Healthcheck cũng không phải cơ chế tạo secret.** API healthcheck chỉ thử HTTP `/health`. Nếu ứng dụng fail trước lúc mở HTTP server do cấu hình sai, healthcheck không thể “sửa” lỗi; nó chỉ khiến tình trạng không healthy được quan sát.

Trình tự xử lý sự cố:

~~~bash
docker compose config
docker compose ps -a
docker compose logs --tail=100 db
docker compose logs --tail=100 api
docker compose port api 8000
~~~

Nếu container chưa được tạo do lỗi mount, `docker compose logs` có thể không có log ứng dụng cho service đó. Khi đó phải đọc **lỗi từ lệnh `docker compose up`** và kiểm tra file nguồn/Engine, thay vì tìm một log bên trong container chưa tồn tại.

## 11. Compose config/secret file-backed và quyền sở hữu thực tế

Một số phần trong Compose long syntax cho phép khai báo thêm `uid`, `gid` và `mode` cho config/secret. Tuy nhiên, với **Docker Compose local khi nguồn là file** và implementation dựa trên bind mount, các thuộc tính owner/mode này có thể **không được áp dụng như bạn dự kiến**. Đừng dựa hoàn toàn vào YAML để khẳng định một tiến trình non-root sẽ đọc được file.

Ví dụ minh họa long syntax:

~~~yaml
services:
  api:
    configs:
      - source: api_settings
        target: /etc/lab/app.ini
        mode: 0444
~~~

Trong bối cảnh local file-backed, phải kiểm tra mode/owner thật bằng `ls -ln` và `stat` trong container. Khác biệt giữa Linux Engine, Docker Desktop, rootless/userns và nền tảng triển khai khác có thể ảnh hưởng khả năng đọc. **Không hạ quyền của file secret trên host một cách bừa bãi** chỉ để khiến lab qua bước này.

Đối với môi trường production, quy trình cấp config/secret cần được thiết kế tương ứng với runtime thực tế: vault/secret manager, file provisioned bằng công cụ quản trị cấu hình, quyền host, cập nhật định kỳ và audit. Một Compose file có `secrets:` tự nó chưa chứng minh mọi biện pháp bảo vệ đó đã có.

### Kiểm tra mount bằng Docker Engine

Lấy container ID thật:

~~~bash
docker compose ps -q api
docker compose ps -q db
~~~

Sau đó:

~~~bash
docker container inspect <CONTAINER_ID>
~~~

Trong phần `Mounts`, đối chiếu `Source`, `Destination`, `Type` và `RW`. Với file-backed configs/secrets của Compose local, có thể thấy chi tiết nguồn mount liên quan tới file host; không nên phụ thuộc cố định vào một cách biểu diễn JSON giống nhau ở mọi Engine/Compose.

**Không dán output inspect hoặc log chứa thông tin nhạy cảm vào issue công khai.** Mặc dù dữ liệu file secret không nhất thiết được in trong inspect, các giá trị environment, mount paths, tên tài nguyên và metadata khác vẫn có thể là thông tin không nên chia sẻ.

## 12. Secret rotation và config update: tránh sai trạng thái

Giả sử hệ thống đã hoạt động với một password DB trong `db_password.txt`. Về sau bạn thay nội dung file hoặc cấp phiên bản secret mới. Không được mặc định rằng:

- Container đang chạy tự đọc lại file nguồn ngay lập tức.
- Một file-backed bind mount chắc chắn phản ánh nội dung mới theo cùng cách trên mọi nền tảng và kiểu thay file.
- PostgreSQL đổi password của user đã tồn tại chỉ vì `POSTGRES_PASSWORD_FILE` đổi.
- `docker compose restart` tự làm mọi config/resource được cấp lại theo trạng thái mong muốn.
- Một phiên bản secret có thể thay đồng thời mà không cần cập nhật client/service phụ thuộc.

Với PostgreSQL, biến `POSTGRES_PASSWORD_FILE` chủ yếu tham gia **khởi tạo** khi data directory trống. Khi DB đã tồn tại, đổi password cần thao tác quản trị database phù hợp, đồng bộ credential ứng dụng và kiểm soát thời điểm đổi secret. Việc xóa volume để ép khởi tạo là **nguy hiểm** vì làm mất dữ liệu.

Một quy trình thay đổi an toàn nên có:

1. Xác định secret/config đang được app dùng tại runtime và cơ chế reload thực sự.
2. Xác định các thành phần phụ thuộc và phương án chuyển tiếp/rollback.
3. Cấp file mới bằng cơ chế an toàn, giữ quyền đọc cần thiết; không log giá trị.
4. Validate file và ứng dụng ở môi trường thử nghiệm.
5. Recreate/redeploy hoặc reload service đúng cách theo runtime; không kỳ vọng mọi kiểu mount hỗ trợ hot reload.
6. Xác minh kết nối nghiệp vụ, healthcheck, audit và dữ liệu bền vững sau thay đổi.

Đối với config không bí mật, vẫn cần versioning, validation, backup và khả năng rollback nếu cấu trúc thay đổi. Với secret, phải có **quy trình rotation/thu hồi** và giới hạn phạm vi người có quyền đọc.

## 13. Sai lầm phổ biến

**“Có `secrets:` ở cuối YAML là tất cả container nhận được password.”** Không. Service phải khai báo `secrets: - db_password`. Một service khác không tự có file đó.

**“Tôi đặt `POSTGRES_PASSWORD_FILE` rồi, Docker sẽ tự tạo file password.”** Không. Biến chỉ chứa đường dẫn; bạn phải cấp source secret đúng nơi và mount cho service.

**“`docker compose config -q` chạy thành công nghĩa là file config đúng ngữ nghĩa.”** Không. Nó kiểm tra mô hình Compose; không thay application schema validation.

**“File 0 byte vẫn có thể dùng làm secret vì YAML không lỗi.”** Không nên. Preflight cần chặn file rỗng, còn ứng dụng/entrypoint cần từ chối giá trị không hợp lệ.

**“Không nhìn thấy file config trong container thì cần mở port.”** Không liên quan. File mount thuộc storage/configs/secrets; `ports` thuộc network host publishing.

**“Thiếu mật khẩu thì đặt default dev password trong Dockerfile.”** Không nên. Điều này dễ làm credential yếu lọt vào image, CI log hoặc môi trường khác. Để thiếu secret thì **fail closed**, cấp credential qua nguồn được kiểm soát.

**“Thử `cat /run/secrets/db_password` vào log để debug.”** Không. Hãy kiểm tra file có tồn tại/đọc được/không rỗng bằng kết quả boolean hoặc kích thước, không tiết lộ nội dung.

**“Service chạy root là hết lỗi quyền config.”** Không chắc. Root không sửa được mọi lỗi read-only mount, SELinux, rootless mapping hoặc nguồn mất. Chạy root còn làm tăng rủi ro nếu app bị khai thác.

**“`down --volumes` để tạo lại password DB mới.”** Nguy hiểm. Named volume chứa dữ liệu cần giữ; password rotation phải xử lý trong database, không xóa data.

## 14. Bảng chẩn đoán theo triệu chứng

| Triệu chứng | Khả năng chính | Bước xử lý |
| --- | --- | --- |
| `docker compose up` không tạo được `api`, báo nguồn config thiếu | `./config/app.ini` không tồn tại/sai đường dẫn | `test -f`, kiểm tra case và vị trí file Compose; tạo/cấp đúng nguồn. |
| `db` không tạo do secret source missing | `./secrets/db_password.txt` bị thiếu | Preflight; cấp secret an toàn trước `up`. |
| `db` start rồi exit vì password rỗng | Secret file có 0 byte hoặc không hợp lệ khi init | Kiểm tra `-s`, chính sách tạo password và log không chứa secret. |
| `api` exit code 78, log `STARTUP CONFIG ERROR` | INI parse lỗi, thiếu section/key hoặc port không hợp lệ | Xem file config **không bí mật**, sửa đúng schema rồi recreate/start. |
| File nguồn host đọc được, API báo `PermissionError` | UID non-root không đọc được mount | `id`, `ls -ln`, `Mounts`, ACL/SELinux/userns. |
| File host tồn tại nhưng app báo file not found | `target` và `APP_CONFIG_FILE` không khớp | Đối chiếu source → target → env path. |
| `db` healthy nhưng API unhealthy | API lỗi config/healthcheck hoặc không kết nối được DB | `ps`, log API, config path, DNS `db` và cổng 5432. |
| `api` healthy nhưng truy vấn thật báo auth failure | TCP reachability khác với password/SQL auth | Thử tích hợp thật bằng client phù hợp, kiểm tra credential rotation. |
| Thay config source mà app vẫn dùng giá trị cũ | App chỉ đọc lúc startup hoặc mount update chưa phản ánh | Kiểm tra reload/recreate và runtime path; đừng suy từ host file. |
| Mật khẩu đổi trong source nhưng DB vẫn nhận password cũ | PostgreSQL đã có dữ liệu, init env không tự đổi password | Thay password qua SQL/quy trình quản trị rồi đồng bộ secret. |
| Chỉ một service đọc được secret | Phạm vi `services.<name>.secrets` hoặc quyền khác nhau | Kiểm tra khai báo từng service và user runtime. |
| Sau `up` mới báo nhiều lỗi dù config pass | Preflight chưa validate source/contents/runtime | Thêm kiểm tra file, schema, readability và integration tests. |
| Chạy trên Desktop khác Linux server | Layer file sharing, UID/ACL/mount behavior khác | Kiểm chứng trên Engine đích; chuẩn hóa provisioning file/secret. |
| Dữ liệu DB “mất” sau đổi project name | Compose gắn volume khác | Xác nhận tên/labels volume trước khi khởi tạo hoặc xóa. |

### Quy trình điều tra ngắn

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose logs --tail=100 db
docker compose logs --tail=100 api
docker volume ls --filter "label=com.docker.compose.project=configs-secrets-lab"
~~~

Nếu lỗi xảy ra **trước khi container được tạo**, hãy ưu tiên thông báo của `docker compose up`, kiểm tra source file và Docker context. Nếu container đã tạo nhưng ứng dụng thoát, hãy ưu tiên log ứng dụng và mount/runtime user. Nếu container healthy nhưng nghiệp vụ lỗi, hãy chuyển sang kiểm tra authentication, schema database và kết nối thực sự.

## 15. Bài tập thực hành

**Bài 1 — Đọc nguồn và đích.** Từ `compose.yaml` của lab, chỉ ra đường dẫn host của config/secret, target trong mỗi container và environment variable chứa đường dẫn. Vì sao `POSTGRES_PASSWORD_FILE` không tương đương `POSTGRES_PASSWORD`?

**Bài 2 — Preflight khi thiếu config.** Tạm đổi tên `config/app.ini`, chạy kiểm tra tồn tại rồi `docker compose config -q`. Ghi nhận bước nào bắt lỗi trong môi trường của bạn; vì sao vẫn cần một preflight file rõ ràng trước `up`? Khôi phục file sau bài thử.

**Bài 3 — Secret rỗng.** Không đọc/in nội dung password, hãy dùng kiểm tra file size để biết secret có rỗng không. Nếu cần thử lỗi, dùng project lab mới với dữ liệu không quan trọng; giải thích vì sao named volume PostgreSQL đã khởi tạo có thể che đi lỗi password rỗng của lần init.

**Bài 4 — Sai cấu trúc.** Đổi `port=5432` thành `port=invalid` trong `config/app.ini`, rồi quan sát API startup và log. Vì sao `test -s` PASS nhưng chương trình vẫn phải thoát mã lỗi? Viết thêm một phép validate ngữ nghĩa trước deploy.

**Bài 5 — Thiếu quyền đọc.** Giả sử file config host thuộc owner khác và container chạy UID `10001`. Hãy mô tả trình tự kiểm tra `id`, `ls -ldn`, `stat` và `Mounts`; tại sao không nên dùng `chmod 777` hoặc đổi app sang root?

**Bài 6 — Config không phải secret.** Hãy phân loại: tên environment, hostname DB, cổng, API token, password DB, chứng chỉ private key và file template HTML. Đặt dữ liệu phù hợp vào `configs`, `secrets`, `environment` hoặc volume, có giải thích.

**Bài 7 — Đường dẫn sai.** Giả sử `configs.api_settings.file` đúng nhưng `APP_CONFIG_FILE=/etc/lab/other.ini`. Preflight trên host báo gì? API báo gì? Làm thế nào để đối chiếu source/target/runtime path?

**Bài 8 — Network và healthcheck.** Giả sử DB healthy nhưng API trả 503 do config đặt `host=localhost`. Vì sao `localhost` trong API không trỏ tới container DB? Sửa lại hostname service nào và kiểm chứng thế nào?

**Bài 9 — Rotation mật khẩu.** Bạn thay `db_password.txt` trong project đã có named volume PostgreSQL. Giải thích vì sao không thể coi đó là thay password của user SQL, và đề xuất trình tự rotation không làm mất dữ liệu.

**Bài 10 — Quy trình CI.** Viết thứ tự các bước: cấp secret từ secret manager cho runner, tạo config non-sensitive, kiểm tra nguồn tồn tại/không rỗng/quyền đọc, validate schema, chạy `docker compose config -q`, `up -d --build --wait`, kiểm tra service/health, chạy integration tests và cleanup không xóa volume ngoài ý muốn.

**Bài 11 — Kiểm tra phạm vi cấp secret.** Thêm service `worker` không có `secrets` và thử kiểm tra sự tồn tại của `/run/secrets/db_password` từ container này. Dự đoán kết quả và giải thích vì sao chung project/network không cấp quyền đọc secret.

**Bài 12 — Sự cố đa nền tảng.** Một stack chạy được trên Docker Desktop nhưng lỗi quyền file-backed secret trên Linux Engine rootless. Bạn sẽ kiểm tra những lớp nào trước khi thay image/Compose YAML? Liệt kê các giả định không được suy từ máy phát triển.

**Tiêu chí đạt:** bạn phân biệt rõ source host và target container của config/secret; viết preflight chặn file thiếu/rỗng; dùng `docker compose config -q` đúng vai trò; để ứng dụng validate nội dung và fail fast; kiểm tra UID/GID, mount, healthcheck và network; không in credential ra log; không dùng volume reset để sửa secret; và giữ khả năng tái tạo stack nhiều container trên môi trường được hỗ trợ.

## Ghi nhớ

**Configs và secrets chỉ hoạt động đáng tin cậy khi nguồn được cấp đầy đủ, đúng đường dẫn, đọc được và có nội dung hợp lệ trước khi ứng dụng cần sử dụng.** Hãy kiểm tra **file nguồn** ở host/CI, **cấu trúc Compose** bằng `docker compose config -q`, **file mount thực tế** bên trong container và **schema nội dung** ở lớp ứng dụng. Dùng secret file/secret manager thay vì nhúng mật khẩu trong Dockerfile hoặc YAML; không log giá trị nhạy cảm. `depends_on` và healthcheck giúp điều phối/quan sát runtime nhưng không tự tạo file thiếu. Với PostgreSQL và các service có named volume, đừng nhầm thay secret source với thay password đã lưu trong database; xử lý rotation có kiểm soát và bảo toàn dữ liệu.
