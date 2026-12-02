# Thiết kế logging có luân chuyển để tránh đầy đĩa host

Trong chương **Quan sát và chẩn đoán**, Docker Compose giúp vận hành nhiều container cùng network, volume, environment, secret và healthcheck. Tuy nhiên, một stack vẫn có thể ngừng hoạt động dù mọi service đã được cấu hình đúng: **log tăng không giới hạn khiến filesystem của Docker host hoặc Linux VM trên Docker Desktop đầy**. Một vòng lặp retry lỗi, truy vấn database thất bại liên tục hoặc HTTP access log quá chi tiết có thể tạo hàng gigabyte dữ liệu. Khi hết dung lượng, container có thể không tạo được, database không ghi được WAL, image pull/build lỗi, log mới không lưu được và quá trình điều tra trở nên khó khăn.

Mục tiêu của bài là thiết kế **logging có luân chuyển (log rotation)** để kiểm soát dung lượng, duy trì đủ thông tin chẩn đoán và không làm hỏng dữ liệu bền vững. Ta cần trả lời:

1. **Ứng dụng ghi log ở đâu?** Stdout/stderr hay file ứng dụng trong writable layer, bind mount, named volume?
2. **Docker thu log bằng cơ chế nào?** `json-file`, `local`, journal hay một remote logging driver?
3. **Retention bị giới hạn như thế nào?** `max-size`, `max-file`, nén, retention theo thời gian và log shipping.
4. **Cấu hình đã được thực thi chưa?** `docker compose config` khác gì `docker inspect`, `docker compose logs` và quan sát disk thật?
5. **Khi đã gần đầy đĩa thì làm gì an toàn?** Giảm log storm, thu bằng chứng, dọn đúng loại dữ liệu, không xóa PostgreSQL volume.

Bài có lab **Python HTTP API + PostgreSQL + service tạo log một lần**, dùng chung logging policy với quota rất nhỏ để quan sát rotation. Lab chỉ publish cổng API trên loopback host, dùng Docker DNS `db:5432`, named volume lưu dữ liệu DB, secret file cho password và healthcheck để giữ đúng bối cảnh của module **DEVOPS_DOCKER_COMPOSE**.

**Phạm vi bảo đảm:** rotation giới hạn **log do logging driver tương ứng quản lý**. Nó không tự giới hạn file ứng dụng ghi riêng, dữ liệu trong volumes, image layers, build cache hoặc tổng disk usage của Docker host.

## 1. Log đi từ process tới filesystem như thế nào?

~~~mermaid
flowchart TD
    APP["Container process<br/>API / worker / database"]
    STD["stdout, stderr"]
    DRIVER["Docker logging driver"]
    LOCAL["Driver-managed storage<br/>rotation / retention"]
    CLI["docker compose logs<br/>docker logs"]
    REMOTE["Collector / log backend<br/>nếu có"]
    FILE["Application file logging<br/>/var/log/app.log"]
    FS["Writable layer / bind / named volume"]
    HOST["Docker host / Docker Desktop VM disk"]
    APP --> STD --> DRIVER
    DRIVER --> LOCAL --> HOST
    DRIVER --> CLI
    DRIVER -.-> REMOTE
    APP --> FILE --> FS --> HOST
~~~

Có **hai đường đi độc lập** rất dễ bị nhầm:

- **Stdout/stderr:** tiến trình container in log ra standard streams; Docker logging driver được gắn với container thu các record này. `logging` của Compose áp dụng cho đường đi này.
- **File logging trong ứng dụng:** tiến trình tự mở `/var/log/app.log` hoặc `/logs/errors.jsonl` rồi ghi vào file. Dữ liệu có thể nằm trong writable layer, bind mount hoặc named volume. **`logging.options.max-size` không tự xoay file đó.**

| Loại log | Ví dụ | Cần cơ chế retention ở đâu? |
| --- | --- | --- |
| HTTP/API ghi `print(...)` hoặc logger ra stdout | Log container Python, Node, Go | Docker logging driver hoặc collector nhận stdout. |
| App ghi stderr | Stack trace/ERROR từ process chính | Docker logging driver hoặc collector. |
| PostgreSQL ghi stderr | Log của server DB theo cấu hình image | Driver của container `db`. |
| Ứng dụng ghi `/var/log/app.log` | Custom file handler | Application rotation, logrotate/agent hoặc chuyển stdout. |
| Database data/WAL | `/var/lib/postgresql/data` | Quản trị database/storage; **không phải Docker log driver**. |
| Log file trong named volume | `app_logs:/logs` | File rotation/storage lifecycle riêng. |

### Một số suy luận sai thường gặp

**Sai:** “Tôi thấy log trong container nên `docker compose logs` sẽ hiện tất cả”. Nếu app ghi vào file riêng mà không forward sang stdout, log driver có thể không biết file ấy.

**Sai:** “Tôi đã đặt `max-size` trong Compose, vậy toàn bộ container không quá 10 MiB”. Chính sách log không giới hạn database data, writable layer hay RAM; nó cũng không giới hạn những file do ứng dụng tự ghi.

**Sai:** “Tôi dùng `docker compose exec api echo hello`, dòng `hello` phải nằm trong Docker logs”. Lệnh `exec` có stream/TTY riêng, không phải cách chắc chắn để tạo log qua standard streams của process chính. Lab dùng một **container one-shot với process chính tạo log**, dễ đối chiếu.

## 2. Log rotation giữ lại những gì, loại bỏ những gì?

Rotation theo **kích thước** thường hoạt động theo ý tưởng: một file đạt ngưỡng thì driver chuyển sang file mới, chỉ giữ một số file gần nhất và loại file cũ khi vượt giới hạn.

~~~text
Log stream → active log file
                 |
        tới max-size
                 ↓
        rotate → file mới
                 |
      vượt max-file retained
                 ↓
         bỏ file cũ nhất
~~~

Hai tham số hay gặp:

- **`max-size`:** giới hạn dung lượng danh nghĩa mỗi file log do driver quản lý, ví dụ `"10m"`.
- **`max-file`:** số file được giữ, ví dụ `"5"`.

Nếu driver giữ 5 file và mỗi file tối đa khoảng 10 MiB, ngân sách **log payload danh nghĩa** xấp xỉ 50 MiB **cho mỗi container**, chưa tính overhead/format/compression. Không dùng phép nhân này làm cam kết filesystem chính xác đến từng byte.

### Retention theo size không phải theo thời gian

- Một service yên tĩnh có thể giữ log cũ nhiều ngày.
- Một service log storm có thể làm các record cách đó vài phút bị xoay/xóa.
- `max-file` không có nghĩa giữ “5 ngày”.
- Log đã bị loại khỏi driver cục bộ không được khôi phục chỉ bằng `docker compose logs`.
- Nếu cần giữ 30–90 ngày vì audit/sự cố, phải thiết kế **log shipping và retention theo thời gian** ở nơi phù hợp.

Ngoài ra, file log cục bộ thường gắn với vòng đời container; khi container bị xóa/recreate, các record cũ có thể không còn đọc được bằng Docker Logs. **Log cục bộ không phải kho lưu trữ dài hạn.**

## 3. `json-file`: cấu hình rotation tường minh

Trong nhiều Docker Engine, `json-file` là logging driver mặc định lịch sử. Nếu không đặt giới hạn, log của container dùng `json-file` có thể tăng không giới hạn.

Ví dụ service:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "5"
~~~

Ở đây:

1. `driver: json-file` chọn cơ chế lưu bản ghi JSON của Docker.
2. `max-size: "10m"` đặt ngưỡng xoay file.
3. `max-file: "5"` giới hạn số file giữ lại.
4. Các giá trị trong `logging.options` nên được viết **dưới dạng chuỗi**. Với Docker daemon JSON, log options cũng phải là chuỗi.

### Cảnh báo khi chỉ khai báo `max-file`

~~~yaml
logging:
  driver: json-file
  options:
    max-file: "5"
~~~

Đối với `json-file`, **đừng suy rằng rotation hoạt động khi thiếu `max-size`**. Theo cơ chế thông thường, `max-file` có ý nghĩa khi đã đặt ngưỡng `max-size`. Muốn một policy có thể kiểm tra, khai báo cả hai và xác minh bằng `docker inspect`.

### Vì sao không đọc/truncate file JSON của Docker trực tiếp?

Docker lưu các file driver dưới data root mà daemon quản lý. Tự `tail`/truncate/rename/xóa file Docker log trong lúc daemon đang sử dụng có thể gây mất dữ liệu, hỏng state luân chuyển hoặc lỗi khi đọc log. **Dùng `docker logs`/`docker compose logs` để xem, dùng cấu hình driver để xoay và recreate container khi cần.** Không áp logrotate host một cách mù quáng lên raw log files do Docker quản lý.

Nếu một agent bên ngoài cần đọc raw Docker log, đó là tích hợp chuyên biệt phải biết chính xác format, quyền, lifecycle và compatibility; không phải giải pháp mặc định cho người học.

## 4. `local`: driver được thiết kế cho log cục bộ có giới hạn

Docker Engine cung cấp `local` logging driver, có rotation và nén theo cấu hình/các mặc định được hỗ trợ. Ví dụ:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "5"
        compress: "true"
~~~

- `local` lưu dữ liệu theo **định dạng nội bộ của Docker**, không phải file JSON thông thường để mở bằng editor.
- Trên Engine hỗ trợ, `docker logs` và `docker compose logs` vẫn có thể đọc những record còn được giữ.
- Các mặc định phổ biến của `local` ở các Docker Engine thông dụng tương đương khoảng **20 MiB/file và 5 file/container**, với hỗ trợ compression; cần kiểm tra theo phiên bản Engine cụ thể.
- Khi áp dụng một chính sách vận hành có chủ đích, nên khai báo quota tường minh thay vì dựa duy nhất vào mặc định có thể khác giữa các môi trường.

| Tiêu chí | `local` | `json-file` |
| --- | --- | --- |
| Mục tiêu chính | Log cục bộ do Docker quản lý hiệu quả | Lưu Docker log theo JSON records. |
| Rotation mặc định thường gặp | Có mức giới hạn mặc định | Có thể không bị giới hạn nếu chưa thiết lập. |
| Cấu hình phổ biến | `max-size`, `max-file`, `compress` | `max-size`, `max-file`. |
| Đọc bằng Docker CLI | Có, trên Engine hỗ trợ | Có. |
| Raw file | Định dạng riêng, không mở như text JSON | Không nên sửa trực tiếp file driver. |
| Khi dùng log collector | Cần kiểm tra pipeline/driver tương thích | Cần kiểm tra pipeline/driver tương thích. |

Bài lab chọn **`local`** để dễ kiểm soát log cục bộ. Nếu doanh nghiệp đã dùng journald, syslog, Fluentd, cloud logging hoặc plugin driver, **không chuyển nguyên các options này sang driver khác mà không kiểm tra tính tương thích**.

## 5. Đặt policy ở Compose service hay Docker daemon?

### 5.1. Service-level logging

~~~yaml
services:
  worker:
    logging:
      driver: local
      options:
        max-size: "20m"
        max-file: "4"
~~~

Ưu điểm: chính sách rõ ràng ở ngay cấu hình service, dễ review trong pull request, có thể đặt ngưỡng theo đặc tính từng service. Khi dùng nhiều file Compose, phải đọc **mô hình cuối sau merge**; một override có thể ghi đè hoặc giữ những trường không mong muốn.

### 5.2. Docker daemon default

Ví dụ cấu hình daemon khi bạn có quyền quản trị và nền tảng hỗ trợ:

~~~json
{
  "log-driver": "local",
  "log-opts": {
    "max-size": "10m",
    "max-file": "5"
  }
}
~~~

Đây chỉ là **ví dụ JSON cấu hình Docker daemon**, **không phải file cần tạo trong lab** và không thuộc `compose.yaml`. Vị trí cấu hình khác nhau giữa Linux Engine, rootless và Docker Desktop. Thay logging defaults của daemon/khởi động lại Engine có thể ảnh hưởng các workload khác; cần quy trình thay đổi riêng, không tự can thiệp máy dùng chung.

**Mấu chốt về vòng đời:** thay daemon defaults thường chỉ áp dụng cho **container mới được tạo**, không tự cập nhật các container đang tồn tại. Một service có `logging` riêng có thể override mặc định daemon. Lệnh:

~~~bash
docker info --format '{{.LoggingDriver}}'
~~~

cho biết **logging driver mặc định của Engine**, không khẳng định driver của mọi container. Muốn biết policy service thật, kiểm tra **`HostConfig.LogConfig`** của chính container đó.

### 5.3. So sánh phạm vi

| Nơi cấu hình | Phù hợp | Điểm cần kiểm tra |
| --- | --- | --- |
| `services.api.logging` | Project cần policy rõ, có thể kiểm thử trong CI | Render config, inspect container sau create/recreate. |
| Docker daemon default | Đội hạ tầng đặt policy tối thiểu cho mọi container mới | Phạm vi toàn host, runtime version, service overrides. |
| Application rotating file handler | Ứng dụng buộc phải ghi file | Path, file descriptor, rotation/backup count, permissions. |
| Log agent/backend | Tra cứu nhiều host, retention dài, audit | Network/TLS/auth, buffer, drop/backpressure, quyền truy cập. |

## 6. Tính ngân sách log theo container, replica và stack

Với policy `max-size: "10m"`, `max-file: "5"`, ngân sách log payload cục bộ danh nghĩa là khoảng **50 MiB/container**. Nếu service `api` được scale thành 4 replicas thì có 4 container, mỗi container có quota riêng.

\[
B_{\mathrm{logs}} \approx
\sum_{s \in \mathrm{services}}
\left(\mathrm{replicas}_s \times \mathrm{maxFile}_s \times \mathrm{maxSize}_s\right)
\]

Ví dụ:

| Service | Replicas | Max-size | Max-file | Ngân sách giữ lại danh nghĩa |
| --- | ---: | ---: | ---: | ---: |
| API | 4 | 10 MiB | 5 | 200 MiB |
| Worker | 2 | 20 MiB | 5 | 200 MiB |
| PostgreSQL | 1 | 50 MiB | 3 | 150 MiB |
| **Tổng** | **7** | — | — | **550 MiB** |

**Không coi 550 MiB là tổng disk usage host.** Còn có container cũ, các project khác, named volumes, PostgreSQL WAL/data, file log riêng, writable layer, image layers, build cache, Engine metadata và các dịch vụ ngoài Docker. Compression, filesystem overhead và cơ chế driver cũng khiến số byte thực khác ước tính.

### Giới hạn mỗi container không phải hạn mức admission cho host

Docker Compose local không tự xem tổng các giới hạn logging của mọi project để ngăn bạn tạo container khi disk sắp đầy. Cần đo **dung lượng trống trên filesystem Engine thực sự sử dụng**, thiết lập alerts và dành headroom cho dữ liệu ứng dụng/DB. Một stack có thể dùng log quota nhỏ nhưng host vẫn đầy do volume hoặc image.

### Dung lượng và độ dài retention là hai trục khác nhau

Giữ log 5 ngày không thể suy ra trực tiếp từ 5 file. Muốn giữ một thời gian cụ thể, phải đo **log rate**, ước tính peak, và nếu cần yêu cầu chặt thì dùng backend có time-based retention/archiving. Một đợt lỗi lớn có thể đẩy log bình thường ra khỏi buffer trong vài phút dù trước đó log tồn tại hàng tuần.

## 7. Lab: API + PostgreSQL + log burst hữu hạn

Ta dựng ba service:

- **`db`:** PostgreSQL 16, có named volume `db_data`, file secret cho password, healthcheck. Log DB đi qua logging policy.
- **`api`:** Python HTTP API, bind cổng container 8000, host chỉ publish `127.0.0.1:8080`, gọi DB qua tên service `db:5432`, ghi log JSON được allowlist.
- **`log_burst`:** container Python one-shot dưới profile `demo`, in số dòng hữu hạn nhằm vượt ngưỡng rotation nhỏ. Không nhận database secret và không cần DB readiness.

Tất cả tái sử dụng cùng mapping `logging` thông qua **YAML anchor**, chỉ để tránh lặp cấu hình trong lab.

### 7.1. Cấu trúc thư mục

~~~text
compose-log-rotation-lab/
├── compose.yaml
├── .env
├── api/
│   └── server.py
└── secrets/
    └── db_password.txt
~~~

Yêu cầu Docker Engine/Docker Desktop Linux containers, Docker Compose CLI v2, logging driver `local` được Engine hỗ trợ, image `python:3.12-alpine` và `postgres:16-alpine` có thể pull hoặc đã cache. Môi trường remote Engine/Docker Desktop có khác biệt về đường dẫn bind mount và disk storage; khi lỗi cần kiểm tra Docker context trước.

Tạo file `secrets/db_password.txt` chứa **mật khẩu riêng cho lab, một dòng, không rỗng**; không tái sử dụng production credentials, không commit source này vào Git. Thêm `secrets/` vào `.gitignore` theo chính sách repository. Không in nội dung secret khi chẩn đoán.

`.env`:

~~~dotenv
WEB_PORT=8080
~~~

Biến này dùng để **nội suy Compose host port**, không tự cấp `WEB_PORT` vào environment mọi container.

### 7.2. API Python ghi structured log ra stdout/stderr

Nội dung `api/server.py`:

~~~python
import json
import os
import socket
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))


def emit(level, event, **fields):
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "service": "api",
        "event": event,
        **fields,
    }
    target = sys.stderr if level == "ERROR" else sys.stdout
    print(json.dumps(payload, ensure_ascii=False),
          file=target, flush=True)


def db_tcp_reachable():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=2):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format_string, *args):
        # Không log nguyên request line/query/header mặc định.
        pass

    def respond(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        route = urlsplit(self.path).path

        if route == "/health":
            ready = db_tcp_reachable()
            self.respond(200 if ready else 503, {
                "status": "ok" if ready else "db_unreachable",
            })
            return

        if route == "/info":
            emit("INFO", "info_requested", path=route)
            self.respond(200, {
                "service": "api",
                "logging": "stdout-stderr",
                "db_tcp_reachable": db_tcp_reachable(),
            })
            return

        if route == "/demo-error":
            emit("ERROR", "synthetic_failure",
                 path=route, error_code="DEMO_UNAVAILABLE")
            self.respond(503, {"error": "demo_unavailable"})
            return

        emit("WARN", "unknown_route", path=route)
        self.respond(404, {"error": "not_found"})


if __name__ == "__main__":
    emit("INFO", "api_starting", port=8000)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Thiết kế có chủ đích:

- `python -u` chạy unbuffered; mỗi record được flush.
- JSON có các key rõ nghĩa `timestamp`, `level`, `service` và `event`, dễ lọc hơn text không cấu trúc.
- `/health` không in log cho mọi lần healthcheck, tránh tạo log noise mỗi 5 giây.
- `/info` ghi INFO; `/demo-error` ghi ERROR mô phỏng, **không phải lỗi thật của Docker**.
- API không in request query, body, header, password, token hay toàn bộ `os.environ`.
- API chỉ thử **TCP** tới DB, không đăng nhập SQL; `db_tcp_reachable=true` không chứng minh password/schema đúng.
- Endpoint demo chỉ phục vụ môi trường học, **không nên triển khai public**.

### 7.3. Compose YAML với YAML anchor tái sử dụng policy

Nội dung `compose.yaml`:

~~~yaml
name: log-rotation-lab

x-log-policy: &bounded-logs
  driver: local
  options:
    max-size: "256k"
    max-file: "3"
    compress: "true"

services:
  db:
    image: postgres:16-alpine
    logging: *bounded-logs
    environment:
      POSTGRES_USER: "labuser"
      POSTGRES_DB: "labdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -p 5432 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
    stop_grace_period: 20s

  api:
    image: python:3.12-alpine
    logging: *bounded-logs
    init: true
    user: "10001:10001"
    working_dir: /app
    command: ["python", "-u", "/app/server.py"]
    environment:
      DB_HOST: "db"
      DB_PORT: "5432"
    volumes:
      - ./api/server.py:/app/server.py:ro
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    networks:
      - backend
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
    stop_grace_period: 15s

  log_burst:
    image: python:3.12-alpine
    logging: *bounded-logs
    profiles:
      - demo
    command:
      - python
      - -u
      - -c
      - |
        import sys
        for i in range(2500):
            print(f"rotation-demo seq={i:05d} payload=" + ("x" * 500))
        print("LOG_BURST_COMPLETE", flush=True)
        sys.stdout.flush()
    networks:
      - backend
    restart: "no"

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**`x-log-policy`** là extension field lưu mapping có tên anchor `&bounded-logs`, còn `logging: *bounded-logs` tái sử dụng cùng policy. Đây là tính năng YAML, không phải biến environment container. Với nhiều Compose file/override, **phải kiểm tra model sau merge** để bảo đảm policy vẫn đúng; không coi anchor là cơ chế bảo mật.

**Vì sao `256k × 3`?** Một quota khoảng 768 KiB log payload danh nghĩa/container là mức rất nhỏ, chỉ để dễ quan sát rotation. `log_burst` in tổng hơn một MiB dữ liệu, đủ vượt giới hạn trong điều kiện lab thông thường. Production có thể cần ngưỡng lớn hơn nhiều tùy log rate và nhu cầu giữ lại.

### 7.4. Phân vai service và vòng đời dữ liệu

| Service | Logging driver | Tạo log từ | Cổng host | Dữ liệu khác |
| --- | --- | --- | --- | --- |
| `api` | `local`, 256k/3 | Python stdout/stderr | `127.0.0.1:8080` → 8000 | Read-only source bind. |
| `db` | `local`, 256k/3 | PostgreSQL stderr/stdout | Không publish | Secret và named volume `db_data`. |
| `log_burst` | `local`, 256k/3 | Script stdout hữu hạn | Không publish | Không cần secrets; thuộc profile demo. |

`log_burst` không dùng `depends_on` vì bài test driver không cần DB; việc chạy service này không nên phụ thuộc vào database initialization. Named volume của PostgreSQL **không bị giới hạn bởi logging policy**. Khi kết thúc lab, `docker compose down` giữ volume DB theo mặc định, còn `down --volumes` có thể xóa nó.

## 8. Preflight: kiểm tra policy trước khi tạo container

Tại thư mục lab:

~~~bash
test -f ./compose.yaml
test -f ./api/server.py
test -s ./secrets/db_password.txt
docker compose version
docker compose --profile demo config -q
docker compose --profile demo config
~~~

Trong shell tương tác, mỗi `test` trả exit code nhưng không tự dừng các lệnh sau. Với script/CI, cần fail-fast hoặc kiểm tra mã lỗi; không chạy container nếu thiếu source/secret.

Trong output `docker compose config`, tìm:

- `logging.driver: local` cho `db`, `api`, `log_burst`.
- `options.max-size: "256k"`, `max-file: "3"` và `compress: "true"`, hoặc dạng chuẩn hóa tương đương.
- API host binding **`127.0.0.1`** với port từ `WEB_PORT`; DB không có `ports`.
- `db` có secret, named volume và healthcheck; API `DB_HOST=db`, `DB_PORT=5432`.
- `log_burst` có profile `demo` và command một lần; không có vòng lặp vô hạn.

`docker compose config -q` chỉ chứng minh mô hình hợp lệ theo CLI; nó **không xác nhận Engine đã gắn logging options vào container**. Nếu phiên bản Docker Engine không hỗ trợ `local`/option tương ứng, lỗi có thể chỉ xuất hiện lúc tạo container.

**An toàn khi chia sẻ:** `config` trên project thật có thể chứa value từ environment hoặc đường dẫn secret. Không đẩy raw config vào CI logs/ticket công khai; chỉ trích phần logging không nhạy cảm sau khi rà soát.

## 9. Khởi động và đọc log ứng dụng

~~~bash
docker compose up -d --wait db api
docker compose ps -a
docker compose logs --tail=50 db
docker compose logs --tail=50 api
~~~

`--wait` trên phiên bản Compose hỗ trợ chờ running/healthy; nếu không hỗ trợ, dùng `up -d db api` rồi kiểm tra `ps`/`logs`. Lần đầu PostgreSQL có thể cần khởi tạo PGDATA và DB image có thể phải pull.

Từ host (với `WEB_PORT=8080`):

~~~bash
curl -i http://127.0.0.1:8080/health
curl -i http://127.0.0.1:8080/info
curl -i http://127.0.0.1:8080/demo-error
~~~

Dự kiến:

- `/health` trả 200 khi DB TCP sẵn sàng, hoặc 503 khi không kết nối được.
- `/info` trả JSON và tạo một log event `info_requested` mức INFO.
- `/demo-error` trả HTTP 503 cố ý và tạo event `synthetic_failure` mức ERROR trong stderr.
- Dù 503, API container **không nhất thiết unhealthy** vì healthcheck kiểm tra `/health`, không phải `/demo-error`.

Đọc các record:

~~~bash
docker compose logs --tail=30 api
docker compose logs --timestamps --tail=30 api
docker compose logs --since=10m --tail=100 api
docker compose logs -f --tail=20 api
~~~

Tùy phiên bản CLI, có thể lọc theo thời gian, tail, timestamps và follow. Bấm **Ctrl+C** dừng follow logs, không dừng container. Không mặc định timestamp của application JSON trùng hoàn toàn timestamp do Docker logging driver gắn vào record; hãy hiểu nguồn thời gian/cách đồng bộ đồng hồ.

### Vì sao cần phân biệt INFO và ERROR?

Structured log giúp tìm sự kiện theo `level`, `event`, `service`. Tuy vậy, **severity chỉ có ý nghĩa khi được ứng dụng gán đúng**: một dòng ghi stderr chưa tự chứng minh hệ thống đang lỗi nghiêm trọng, và một HTTP 200 không chứng minh tất cả dependency an toàn. Trong lab, `/demo-error` chỉ là một sự kiện mô phỏng không chứa thông tin nhạy cảm.

## 10. Kiểm tra policy logging của container đang tồn tại

Lệnh `docker compose config` cho biết **cấu hình mong muốn** của một lần triển khai. Để xác nhận Docker Engine đã cấp driver/options cho container, cần kiểm tra runtime.

### 10.1. Lấy container ID thật

~~~bash
docker compose ps -q api
docker compose ps -q db
~~~

Lấy ID thực được trả về rồi thay cho `<API_CONTAINER_ID>` trong câu lệnh sau:

~~~bash
docker container inspect --format \
  '{{json .HostConfig.LogConfig}}' \
  <API_CONTAINER_ID>
~~~

Với lab, giá trị mong đợi có ý nghĩa tương tự:

~~~json
{
  "Type": "local",
  "Config": {
    "max-size": "256k",
    "max-file": "3",
    "compress": "true"
  }
}
~~~

Thứ tự key và cách chuẩn hóa có thể khác giữa các Engine; **đọc nghĩa các trường**, không so chuỗi output nguyên văn. Kiểm tra tên driver riêng khi không cần các options:

~~~bash
docker container inspect --format \
  '{{.HostConfig.LogConfig.Type}}' \
  <API_CONTAINER_ID>
~~~

Điểm mạnh của `--format` là chỉ trích một phần metadata; việc in toàn bộ `docker inspect` có thể vô tình lộ environment, tên secret, mount source hay thông tin hạ tầng khác. Bản thân `HostConfig.LogConfig` thường không chứa password nhưng vẫn cần xem trước khi chia sẻ.

### 10.2. Ba loại bằng chứng không thay thế lẫn nhau

| Công cụ | Điều nó cho biết | Điều nó **không** chứng minh |
| --- | --- | --- |
| `docker compose config` | Compose hiểu driver/options nào sau merge và nội suy | Container hiện có đã được recreate theo policy mới. |
| `inspect HostConfig.LogConfig` | Engine đã gắn cấu hình logging nào cho container cụ thể | Các bản ghi còn lại đủ cho nhu cầu điều tra lâu dài. |
| `docker compose logs` | Bản ghi còn khả dụng qua logging driver | Record đã xoay/xóa có thể khôi phục từ local store. |
| `docker stats` | Mẫu CPU/RAM/I/O/PIDs | Chính sách log rotation hoặc tổng disk usage đầy đủ. |
| Disk metrics host/VM | Filesystem đang còn bao nhiêu dung lượng | Service nào là nguyên nhân nếu chưa phân loại. |

Không kết luận rằng rotation hoạt động chỉ vì `config -q` trả 0. Cũng không kết luận rotation hỏng chỉ vì không thấy dòng log cũ trong lệnh `logs --tail=20`: có thể bạn đã **lọc bản ghi khi xem**, chứ chưa bị xóa do retention.

### 10.3. Vì sao thay `logging` rồi `restart` chưa đủ?

Giả sử bạn đổi `max-size` của API từ `256k` sang `1m` trong `compose.yaml` rồi chạy:

~~~bash
docker compose restart api
~~~

`restart` thường khởi động lại **container đã được tạo**, còn driver/options được gắn tại **thời điểm tạo container**. LogConfig có thể vẫn là `256k`. Để áp dụng mô hình mới:

~~~bash
docker compose config -q
docker compose up -d api
docker compose ps -q api
~~~

Khi Compose phát hiện thay đổi cấu hình, nó có thể recreate API với LogConfig mới. Kiểm tra ID trước/sau và inspect lại. Nếu gặp hành vi khó hiểu trong **lab**, có thể dùng:

~~~bash
docker compose up -d --force-recreate api
~~~

**Cảnh báo:** recreate có thể gián đoạn request và làm container cũ bị xóa cùng các log cục bộ chưa được ship/thu thập. Không tự chạy `--force-recreate` ở production khi chưa có kế hoạch drain, log preservation, rollout và rollback.

### 10.4. Thay cấu hình daemon không tự đổi container cũ

Tương tự, việc administrator đổi default logging driver của Docker Engine thường chỉ tác động đến **container mới**. Một stack không khai báo `logging` có thể có container cũ dùng `json-file`, còn container mới dùng `local` trên cùng host. Vì thế cần inspect **từng container**, không chỉ nhìn `docker info --format '{{.LoggingDriver}}'`.

## 11. Quan sát rotation thật bằng one-shot `log_burst`

Service `log_burst` sinh đúng **2.500 dòng** với payload khoảng 500 ký tự/dòng, sau đó in một marker cuối và thoát. Tổng output lớn hơn quota log retained nhỏ của lab, nhưng thời gian và lượng dữ liệu vẫn hữu hạn, tránh thử nghiệm nguy hiểm kiểu log storm không giới hạn.

### 11.1. Khởi động và giữ container sau khi chạy

~~~bash
docker compose --profile demo up -d --no-deps log_burst
docker compose --profile demo ps -a log_burst
docker compose --profile demo logs --tail=30 log_burst
~~~

`--no-deps` giúp không tự khởi động các dependency khi chỉ thử logging; bản thân `log_burst` không có dependency. `up -d` tạo và chạy one-shot container; do script kết thúc, trạng thái dự kiến là `Exited (0)`. Dùng `ps -a` vì container đã thoát có thể không xuất hiện trong danh sách chỉ hiển thị running.

Log cuối có thể chứa:

~~~text
rotation-demo seq=02498 payload=xxxxxxxx...
rotation-demo seq=02499 payload=xxxxxxxx...
LOG_BURST_COMPLETE
~~~

Marker `LOG_BURST_COMPLETE` giúp kiểm tra script đã đi tới cuối. Output thực có thể có prefix service và timestamp khác tùy lệnh.

### 11.2. Phân biệt log bị rotate với log bị lọc khi xem

Đầu tiên bạn đã chạy `--tail=30` nên không thấy `seq=00000` là điều đương nhiên. Để điều tra retention:

~~~bash
docker compose --profile demo logs log_burst
~~~

Lệnh trên không đặt tail nhỏ. Nếu Docker `local` đã xoay và loại bản ghi cũ, những sequence đầu có thể không còn. Điều cần xem:

- Container `log_burst` đã thoát với code 0 hay chưa?
- Log cuối/marker có xuất hiện không?
- Policy driver thực có quota `256k`/`3` không?
- Các record rất cũ đã hết khả năng đọc qua driver hay chỉ đang bị lọc bởi `--tail`/`--since`?
- Có khác biệt do nén, định dạng và kích thước record trên Engine đang dùng không?

**Đừng đếm số dòng còn lại rồi khẳng định một con số retention tuyệt đối.** Driver có overhead, định dạng, cách cắt file và nén có thể khác nhau. Bằng chứng quan trọng là **policy được áp dụng, log được phát sinh có giới hạn và các bản ghi được giữ lại theo cửa sổ retention**.

### 11.3. Inspect LogConfig của container đã thoát

Lấy ID:

~~~bash
docker compose --profile demo ps -a -q log_burst
~~~

Sau đó:

~~~bash
docker container inspect --format \
  '{{json .HostConfig.LogConfig}}' \
  <LOG_BURST_CONTAINER_ID>
~~~

`<LOG_BURST_CONTAINER_ID>` chỉ là placeholder; phải thay bằng ID thật. Nếu container đã bị xóa, inspect không có gì để đọc. Khi service là one-shot, điều này giải thích vì sao **dùng `docker compose run --rm log_burst` không thuận tiện cho thí nghiệm kiểm tra log driver sau khi kết thúc**: `--rm` xóa one-off container và log cục bộ gắn với nó.

### 11.4. Chạy lại có chủ đích

Nếu muốn thực hiện lại với policy mới:

~~~bash
docker compose --profile demo up -d --no-deps --force-recreate log_burst
docker compose --profile demo ps -a log_burst
docker compose --profile demo logs --tail=30 log_burst
~~~

Khi recreate, container cũ có thể bị loại bỏ cùng bản ghi log cũ. Trong incident thật, nên **thu bằng chứng trước khi recreate**. Không tăng script thành hàng triệu dòng hoặc vòng lặp vô hạn chỉ để kiểm thử rotation.

## 12. Khi `logging` không giới hạn thứ làm đầy đĩa: file ứng dụng

Xét một cấu hình **khác** lab chính:

~~~yaml
services:
  worker:
    image: example/worker:1.0
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "5"
    volumes:
      - app_logs:/var/log/app

volumes:
  app_logs: {}
~~~

Nếu ứng dụng ghi `/var/log/app/worker.log` vào named volume `app_logs`, file ấy vẫn có thể tăng không giới hạn dù Docker driver đã có quota. Có ít nhất ba lớp dữ liệu:

1. **Log stdout/stderr:** do Docker driver quản lý; chính sách `max-size`/`max-file` liên quan.
2. **File `/var/log/app/worker.log`:** do ứng dụng/agent quản lý; volume có vòng đời riêng, chính sách Docker driver không xoay nó.
3. **Data/log của database:** PostgreSQL data directory, WAL và các file logging collector nếu được cấu hình riêng; cần quản trị database/storage.

### Các lựa chọn đúng cho file logging

| Phương án | Khi nên dùng | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Đưa application log về stdout/stderr | Container app không cần file log riêng | Retention do Docker driver/collector quản lý. |
| Rotating file handler trong app | Framework bắt buộc ghi file | Giới hạn file size/count/time và đường dẫn/permission. |
| Logrotate hoặc agent quản lý file | Tệp log dùng chung/legacy app | Reopen file descriptor, race khi copy/truncate, quyền truy cập. |
| Ship file log về backend | Cần tra cứu từ nhiều host | Offset, buffer, retry, retention trên backend và disk cục bộ. |
| Storage/volume quota theo nền tảng | File logging không thể thay đổi | Khả năng hỗ trợ khác nhau, alert và tác động khi đầy. |

### Vì sao file descriptor quan trọng?

Một process đã mở file `app.log` có thể tiếp tục ghi vào **file descriptor cũ** ngay cả khi một công cụ bên ngoài rename file sang `app.log.1`. Nếu không có cơ chế reopen, log có thể không xuất hiện ở `app.log` mới; dữ liệu vẫn tăng ở inode cũ. `copytruncate` là giải pháp cho một số ứng dụng legacy nhưng có cửa sổ race làm mất/nhân bản record. Không áp một script truncate vào mọi ứng dụng mà chưa hiểu logger.

File log trong **container writable layer** cũng gây rủi ro đầy Docker data root; nó không tự biến thành log được driver quản lý. Nếu image ghi file vào `/tmp`, `/var/log` hoặc đường dẫn tùy chỉnh, kiểm tra image/runtime mounts và config logger, không chỉ xem một trường `logging` trong Compose.

## 13. Chẩn đoán thiếu dung lượng mà không phá dữ liệu

Một tình huống điển hình: API/DB chập chờn, Docker Engine báo `no space left on device`, và người vận hành muốn chạy `docker system prune -a --volumes`. Đó là phản ứng có thể **xóa dữ liệu quan trọng** mà chưa xác định đúng nguồn.

### Bước 1 — xác định Docker Engine và filesystem thật

~~~bash
docker context show
docker info --format '{{.DockerRootDir}}'
docker system df
docker compose ps -a
~~~

`docker info --format '{{.DockerRootDir}}'` cho biết data root của Engine được chọn. Với **Docker Desktop**, nó có thể là đường dẫn bên trong Linux VM/disk image; với **remote Engine**, nó ở máy từ xa. `df -h` trên laptop không nhất thiết phản ánh dung lượng trống của filesystem mà daemon thực sự ghi log.

`docker system df` cung cấp tổng quan images, containers, volumes và build cache do Engine theo dõi, nhưng **không nên coi là phép đo đầy đủ của mọi raw log file, bind mount và dữ liệu trên host**. Dùng thêm disk metrics tại host/VM, alerting và công cụ filesystem có quyền phù hợp để xác định đúng phân vùng, nguồn và tăng trưởng.

### Bước 2 — so cấu hình logging với nguồn phát sinh

~~~bash
docker compose config
docker compose ps -a
docker compose logs --tail=100 api
docker compose logs --tail=100 db
~~~

Tiếp theo kiểm tra `HostConfig.LogConfig` cho những container nghi vấn, xem mounts trong runtime và xác định app có ghi file riêng không. Nếu có log storm, xử lý retry loop, connection failure, log level hoặc request flood trước khi chỉ tăng log quota.

### Bước 3 — thu bằng chứng rồi dọn đúng phạm vi

- Lưu phần log còn hữu ích ở kênh an toàn và **redact** credential/PII.
- Đánh giá container nào đã dừng và có thể dọn, project nào thuộc quyền sở hữu của bạn.
- Dùng `docker compose down` khi muốn loại bỏ **container/network của đúng project** sau khi ngừng sử dụng, nhưng không xem nó là giải pháp thay thế cho việc sửa logger.
- Named volume PostgreSQL **thường được giữ sau `down`**. Không thêm `--volumes` nếu dữ liệu cần giữ.
- Nếu cần dọn images/build cache, xác nhận những đối tượng không còn cần thiết, tác động tới các project/CI khác và chính sách vận hành trước khi xóa.
- Sau thay đổi driver/options, tạo lại container theo kế hoạch và kiểm tra disk usage/alerts để phát hiện tái phát.

### Những thao tác không nên thực hiện theo phản xạ

| Thao tác | Vì sao rủi ro? | Thay bằng |
| --- | --- | --- |
| `docker compose down --volumes` | Có thể xóa named volume chứa PostgreSQL data. | `down` thường và quản trị volume riêng. |
| `docker system prune -a --volumes` | Có thể xóa nhiều tài nguyên không mong muốn trên shared host. | Liệt kê/kiểm tra đối tượng cụ thể và dọn theo policy. |
| Xóa/truncate raw Docker log file | Can thiệp driver state/rotation khi daemon đang quản lý. | Cấu hình logging driver và recreate có kiểm soát. |
| `logging.driver: none` để hết log | Mất khả năng chẩn đoán nếu không có pipeline khác. | Giới hạn retention, giảm noise, dùng collector phù hợp. |
| Tăng `max-file` rất lớn | Chỉ dời thời điểm disk đầy, có thể tăng chi phí. | Đo log rate, ngân sách, giảm log storm và ship log. |
| Tắt healthcheck | Che triệu chứng, không sửa nguồn log. | Giảm access-log noise của healthcheck hoặc sampling. |

**Sự cố đầy đĩa ảnh hưởng trực tiếp database**, nên cần thận trọng với log PostgreSQL, WAL và tình trạng transaction. Named volume giúp giữ dữ liệu qua recreate nhưng không thay backup, transaction recovery và disk headroom.

## 14. Logging chất lượng cao không chỉ là retention

Một hệ thống giữ được hàng triệu dòng log vẫn có thể khó điều tra nếu không có cấu trúc, timestamp, correlation ID hoặc các tín hiệu lỗi phù hợp.

### 14.1. Chọn level theo ngữ cảnh

| Level | Nên dùng cho | Cần tránh |
| --- | --- | --- |
| DEBUG | Quan sát kỹ thuật ngắn hạn, có chọn lọc | Bật dài ngày cho mọi request/query ở production. |
| INFO | Startup, state transitions, request summary cần thiết | Log mỗi health probe hoặc in payload lớn vô ích. |
| WARN | Retry, trạng thái bất thường nhưng còn xử lý được | Lặp hàng nghìn lần/giây không có backoff/sampling. |
| ERROR | Lỗi cần hành động, context có kiểm soát | Password, token, session cookie, raw DSN, PII. |

Một response từ API có thể thất bại vì dependency, nhưng không phải mọi lần retry đều cần một stack trace lớn. Dùng **exponential backoff với jitter**, rate-limit/sampling log lặp và một tổng hợp cuối cùng khi recovery/failure lâu kéo dài.

### 14.2. Structured logs và request correlation

Ví dụ JSON:

~~~json
{
  "timestamp": "2026-11-30T12:00:00Z",
  "level": "ERROR",
  "service": "api",
  "event": "database_timeout",
  "request_id": "req-demo-42",
  "duration_ms": 2000,
  "retryable": true
}
~~~

Đây là **bản ghi minh họa**, không phải sự cố thật. Trong stack nhiều service, có thể bổ sung `trace_id`, `span_id`, `instance_id`, service version hoặc release label để ghép sự kiện giữa API, worker và database. Không dùng request ID làm nơi nhét access token hay dữ liệu cá nhân.

### 14.3. Đừng log mọi healthcheck một cách vô điều kiện

Giả sử healthcheck mỗi 5 giây, mỗi lần sinh một record 2 KiB. Một container tạo khoảng 12 record/phút, tức ~24 KiB/phút chỉ cho tín hiệu “healthy”. Trong ngày, riêng phần noise này đã nhiều MiB; khi có hàng chục replica, lượng log lớn hơn nhiều mà giá trị chẩn đoán thấp.

Giải pháp có thể là **không ghi INFO cho healthcheck thành công**, chỉ ghi khi state đổi, khi healthcheck thất bại hoặc khi cần sampling. Không bỏ healthcheck vì log quá nhiều; hãy sửa **chính sách ghi log** của tuyến health.

### 14.4. Logging secrets và dữ liệu nhạy cảm

Không log:

- Password, token, API key, session cookie, authorization header.
- Toàn bộ `process.env`/`os.environ` hay `docker inspect Config.Env`.
- Raw request/response bodies chứa PII, thẻ thanh toán hoặc dữ liệu khách hàng.
- Connection URI có credential chưa redact.
- Secret source/target và hạ tầng nội bộ ngoài phạm vi được phép chia sẻ.

**Rotation không phải xóa an toàn mọi bản sao.** Nếu đã ship log tới collector, ghi vào CI artifacts, backup hoặc gửi cho người khác, bản ghi cũ có thể còn tồn tại dù local driver đã xoay/xóa. Khi lỡ lộ credential, thực hiện quy trình incident và rotation/revocation phù hợp, không chỉ chờ log quay vòng.

## 15. Remote driver, log collector và những đánh đổi

Nhiều hệ thống production cần tra cứu log từ **nhiều host**, liên kết traces và giữ lại lâu hơn quota cục bộ. Có thể dùng các driver tích hợp với journald, syslog, Fluentd, GELF, cloud log service hoặc một agent thu thập stdout/file.

Khi thay driver hoặc dùng log shipping, phải kiểm chứng riêng:

| Câu hỏi | Hậu quả nếu bỏ qua |
| --- | --- |
| `docker compose logs` có đọc được log với driver này không? | Mất cách điều tra quen thuộc trên host. |
| Khi collector mất kết nối, ứng dụng có bị block/backpressure không? | Tăng latency, treo tiến trình hoặc chậm xử lý. |
| Có non-blocking buffer không? Buffer đầy có drop record không? | Thiếu log tại đúng thời điểm sự cố. |
| Local retry/buffer có giới hạn không? | Dữ liệu đệm có thể lại làm đầy host. |
| Backend có time-based retention và access control không? | Không đáp ứng yêu cầu audit/điều tra hoặc giữ log quá lâu. |
| Log được truyền bằng TLS/auth không? | Lộ thông tin nội bộ khi vận chuyển. |
| Có metrics về dropped logs và collector health không? | Không biết pipeline đã mất dữ liệu. |

### Blocking so với non-blocking

Một số Docker logging configurations hỗ trợ `mode: "non-blocking"` và lựa chọn kích thước buffer theo driver/cơ chế. Non-blocking có thể giảm khả năng ứng dụng bị chặn khi driver chậm, nhưng **có thể drop log nếu buffer đầy**. Không khẳng định chọn non-blocking sẽ vừa không mất log vừa luôn có latency thấp.

Bài lab **không đặt non-blocking** để tập trung vào luân chuyển cục bộ. Khi production cần cơ chế này, thử nghiệm với collector bị ngắt, đo số log bị drop, latency ứng dụng và khả năng hồi phục.

### Audit log cần chính sách riêng

Nếu doanh nghiệp yêu cầu giữ audit log 90 ngày hoặc chống sửa đổi, log driver local xoay theo kích thước **không đủ**. Cần backend lưu trữ có retention theo thời gian, integrity/immutability controls khi cần, quyền truy cập, lịch sử truy xuất và chiến lược backup/archiving. Rotation local chỉ là vùng đệm ngắn hạn.

## 16. CI, integration tests và vòng đời log

Trên CI runner, nhiều job ngắn có thể tạo hàng trăm container; logs, images, cache và volumes dễ cạnh tranh dung lượng. Vì thế, mỗi job nên có **project name riêng**, budget log hữu hạn và cleanup có chủ đích.

### Mẫu trình tự

~~~text
Preflight config → Up dependencies → Run tests
→ Capture exit status → Collect/redact logs
→ Down project resources → Report original test result
~~~

Ví dụ shell POSIX minh họa:

~~~sh
#!/bin/sh
set -u

PROJECT="ci_log_demo_123"

if ! docker compose -p "$PROJECT" config -q; then
  echo "Compose configuration invalid" >&2
  exit 2
fi

if docker compose -p "$PROJECT" up -d --wait db api; then
  setup_status=0
else
  setup_status=$?
fi

if [ "$setup_status" -eq 0 ]; then
  if docker compose -p "$PROJECT" exec -T api \
     python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/info', timeout=5)"
  then
    test_status=0
  else
    test_status=$?
  fi
else
  test_status="$setup_status"
fi

# Thu và redact log theo chính sách runner trước cleanup.
docker compose -p "$PROJECT" logs --tail=100 api
docker compose -p "$PROJECT" logs --tail=100 db

docker compose -p "$PROJECT" down
cleanup_status=$?

if [ "$test_status" -ne 0 ]; then
  exit "$test_status"
fi
exit "$cleanup_status"
~~~

Đây là **skeleton học tập**, không phải pipeline production: cần bảo đảm project name duy nhất cho từng job, secrets được cấp an toàn, retry/timeout thích hợp, cleanup trong finally/trap (vẫn có giới hạn khi runner bị kill), artifact retention và redaction. Nếu test thất bại, phải **lưu mã lỗi trước khi gọi `down`**; không để exit code cleanup thành kết quả cuối che lỗi test.

`docker compose run --rm tests` xóa one-off container khi xong; nếu muốn lưu log, nên thu từ CI console/collector hoặc artifacts phù hợp **trước khi container bị xóa**. Với logging driver local, việc dọn container cũ có thể làm log cục bộ biến mất; không dùng nó như nơi lưu test artifacts dài hạn.

### CI nhiều job đồng thời

Giả sử 5 CI jobs chạy trên một Engine, mỗi job dựng 3 container, tất cả dùng quota 10 MiB × 5 files. Ngân sách danh nghĩa có thể tới **5 × 3 × 50 MiB = 750 MiB**, trước khi tính image/cache/DB volumes. Một pipeline chỉ kiểm tra quota per-container mà không cộng theo số job có thể vẫn làm đầy runner.

## 17. Ngân sách khi scale replica và deploy nhiều file

### 17.1. Một service, nhiều container

`logging` khai báo ở service là policy **cho từng container được tạo từ service đó**. Scale API lên nhiều replica không tạo một “kho log chung” với quota duy nhất; mỗi replica có driver, ID, file retention và vòng đời riêng. Tổng ngân sách tăng cùng replica count.

Khi nhiều replica sinh log, dùng `service`, `instance`, `request_id` và timestamp để ghép sự kiện. Docker Compose `logs` có thể hiển thị prefix service/container, nhưng việc phân tích request phân tán tốt hơn nên dựa vào structured logs và collector/tracing.

### 17.2. Khi các file Compose được merge

Giả sử file nền có:

~~~yaml
services:
  api:
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "5"
~~~

File debug lại có:

~~~yaml
services:
  api:
    logging:
      driver: json-file
~~~

Không nên đoán policy cuối chỉ từ file debug; mapping có thể được merge và giữ options cũ, hoặc tạo một tổ hợp không phù hợp với driver mới tùy phiên bản/cách chuẩn hóa. **Đọc cấu hình cuối**:

~~~bash
docker compose -f compose.yaml -f compose.debug.yaml config -q
docker compose -f compose.yaml -f compose.debug.yaml config
~~~

Sau khi deploy cũng phải inspect `LogConfig` ở container thật. Nếu muốn đổi driver trong override, khai báo **đầy đủ logging options tương thích** với driver mới hoặc thiết kế file nền tối thiểu; không dựa vào việc một key vắng mặt trong override đồng nghĩa key cũ được xóa.

Lệnh deploy, inspect và cleanup phải dùng **cùng `-f`, `-p`, profile, nguồn env và Docker context**. Nếu `config` và `up` chọn khác file/project, kết luận “Compose áp dụng sai logging driver” có thể chỉ là do bạn đang nhìn nhầm container.

## 18. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Bước kiểm tra |
| --- | --- | --- |
| Docker log file tăng liên tục | `json-file` chưa có `max-size`, hoặc quota không được áp | `config`, inspect LogConfig, Engine support. |
| `max-file` có nhưng không rotate | Với `json-file` có thể thiếu `max-size` | Đặt cả hai; recreate và kiểm tra. |
| `config` mới mà inspect vẫn policy cũ | Container chưa recreate, mới `restart` | Xem ID, `up -d` đúng project/file. |
| `docker compose logs` trống | App ghi file riêng hoặc driver không hỗ trợ đọc cục bộ như mong đợi | Xem app logger, LogConfig, mounts. |
| Không thấy log đầu với `--tail=20` | Chính bạn đã lọc 20 dòng cuối | Đọc log không có `--tail` trước khi kết luận retention. |
| `log_burst` biến mất khỏi `ps` | One-shot đã thoát, mặc định `ps` có thể chỉ hiện running | `ps -a` và inspect container. |
| Không inspect được log sau `run --rm` | Container đã bị xóa | Thu log trước cleanup hoặc dùng `up -d` cho lab. |
| `local` trả log nhưng file trong data root không đọc như JSON | `local` có định dạng riêng | Dùng Docker CLI, không mở raw file. |
| Host vẫn đầy sau khi giới hạn log driver | DB volumes, app file logs, images, cache, project khác | Đo filesystem, phân loại storage. |
| `docker system df` thấp nhưng disk gần đầy | Công cụ không phản ánh mọi log/bind mount/host storage | Kiểm tra host/VM disk metrics và nguồn ngoài Engine. |
| API có log storm khi DB mất kết nối | Retry không backoff, log mỗi thất bại | Giảm noise, giới hạn retry, sửa DB/network. |
| PostgreSQL log quá lớn | Query/connection errors lặp, cấu hình file collector | Đọc logs an toàn, DB logging config và volume. |
| Exit 137 khi tải tăng | Có thể do OOM/SIGKILL, không tự suy vì disk | Inspect `OOMKilled`, kernel/events, logs, disk metrics. |
| `docker compose logs` thiếu record khi dùng non-blocking | Buffer có thể bị đầy và drop | Monitor dropped events, collector health, throughput. |
| Sau recreate mất log cũ | Container log local bị loại cùng container cũ | Ship hoặc thu log trước khi recreate. |
| `docker info` báo driver khác service | Service override, container cũ hoặc nhầm Engine | `docker context show`, inspect LogConfig từng container. |
| Docker Desktop disk image lớn | Docker VM còn nhiều image, volume, file logging và metadata | Dùng Desktop/Engine storage diagnostics, dọn đúng scope. |
| Log chứa token/password | Application/collector vô tình ghi bí mật | Ngừng ghi, thu hồi/rotate credential và điều tra bản sao. |
| New container không tạo được vì `no space left on device` | Filesystem Engine hết chỗ | Điều tra nguồn, xử lý có kiểm soát, tăng dung lượng khi cần. |

### Một cây quyết định đơn giản

~~~mermaid
flowchart TD
    A["Disk gần đầy hoặc log mất?"]
    B["docker compose config<br/>logging policy"]
    C{"Model có đúng không?"}
    D["Sửa driver / max-size / max-file<br/>và file merge"]
    E["Inspect HostConfig.LogConfig<br/>container ID hiện tại"]
    F{"Runtime đúng không?"}
    G["up -d/recreate theo kế hoạch<br/>thu log cũ trước"]
    H["Kiểm tra nguồn log:<br/>stdout/stderr hay file/volume?"]
    I{"Do driver quản lý?"}
    J["Quan sát rotation, log rate<br/>và disk metrics"]
    K["Thiết kế application file rotation<br/>hoặc chuyển stdout/collector"]
    L["Cảnh báo, retention, headroom<br/>và kiểm chứng lại"]
    A --> B --> C
    C -->|"Không"| D --> B
    C -->|"Có"| E --> F
    F -->|"Không"| G --> E
    F -->|"Có"| H --> I
    I -->|"Có"| J --> L
    I -->|"Không"| K --> L
~~~

**Không dùng một kết luận duy nhất cho mọi sự cố.** Nếu log driver đã được ràng buộc mà database volume vẫn tăng do WAL, sửa policy logging không giải quyết nguyên nhân. Nếu log cũ không còn do rotation, tăng disk quota không thể khôi phục record đã bị loại; cần log shipping và retention đúng cho các lần tiếp theo.

## 19. Checklist trước khi triển khai hoặc duyệt CI

~~~text
[ ] Đã xác định stdout/stderr logs và mọi file logging riêng trong image.
[ ] Các service cần thiết có logging driver được hỗ trợ và policy rõ ràng.
[ ] json-file có cả max-size và max-file khi muốn rotation.
[ ] local có quota phù hợp, hiểu mặc định/phiên bản Engine.
[ ] Các logging options dùng kiểu string đúng nơi cần.
[ ] Tổng disk budget đã tính theo số replica và CI jobs đồng thời.
[ ] Có headroom cho volumes, DB WAL, image/cache và OS/VM.
[ ] Không giả định rotation theo size bảo đảm retention theo ngày.
[ ] Có log shipping nếu cần lưu nhiều ngày, truy vấn nhiều host hoặc audit.
[ ] Đã có disk alerts ở host/VM và metrics collector/dropped records khi phù hợp.
[ ] Không log request body/headers/secret hoặc toàn bộ environment.
[ ] Đã giảm log noise từ healthcheck, retry loop và debug quá chi tiết.
[ ] Đã dùng docker compose config với đúng -f, -p, profile, nguồn env.
[ ] Đã xác minh HostConfig.LogConfig trên container thật.
[ ] Đã thử log_burst hữu hạn và kiểm tra đọc log/retention.
[ ] Hiểu restart không cấp logging policy mới; recreate có thể xóa logs cũ.
[ ] Cleanup có phương án thu bằng chứng trước khi xóa container.
[ ] Không xóa named volume DB hay tự chỉnh file driver để giải quyết log đầy.
[ ] Có runbook xử lý disk full, trách nhiệm quản trị daemon và rollback.
~~~

Một policy CI có thể kiểm tra JSON output từ `docker compose config --format json` trên CLI hỗ trợ, bảo đảm `logging.driver` và `logging.options` thuộc allowlist. Nhưng **config validation chỉ là một tầng**; Engine đích và container thực mới xác nhận driver/options được áp dụng. Trên shared host, không tự thay daemon defaults nếu chưa được phân quyền.

## 20. Bài tập thực hành

**Bài 1 — Vẽ đường đi.** Vẽ hai luồng log: stdout/stderr qua Docker logging driver và file `/var/log/app.log` trong named volume. Cấu hình `max-size` của service tác động trực tiếp vào đường nào?

**Bài 2 — So sánh driver.** Nêu khác biệt giữa `json-file` và `local` về định dạng, rotation và khả năng đọc bằng `docker compose logs`. Vì sao không nên sửa raw Docker log file?

**Bài 3 — Viết policy.** Khai báo `logging.driver: local`, `max-size: "10m"`, `max-file: "5"`. Vì sao các option nên là chuỗi?

**Bài 4 — Daemon vs service.** Daemon default dùng `json-file`, còn API mới khai báo `local`. Bạn dự kiến driver nào? Lệnh nào xác minh runtime thật?

**Bài 5 — Dựng lab.** Tạo `compose.yaml`, `api/server.py`, `.env` và secret; chạy `config -q`, `up -d --wait db api`. Gọi `/info` và `/demo-error`, so log INFO/ERROR.

**Bài 6 — Inspect chính sách.** Lấy container ID API, đọc `HostConfig.LogConfig`. Đối chiếu `max-size`/`max-file` với `docker compose config`.

**Bài 7 — Rotation hữu hạn.** Chạy `log_burst` theo profile `demo` bằng `up -d --no-deps`. Đọc log có và không có `--tail`. Chứng minh khác nhau giữa record bị lọc khi xem với record đã bị rotate/xóa.

**Bài 8 — One-shot lifecycle.** Vì sao dùng `run --rm` có thể khiến không còn container/log để inspect sau test? Bạn sẽ thu log/artifact thế nào trong CI thật?

**Bài 9 — Restart vs recreate.** Thay `max-size` của API từ `256k` sang `1m`, chạy `restart` rồi inspect. Sau đó chạy `up -d api` và inspect lại. Giải thích sự khác biệt.

**Bài 10 — Tính ngân sách.** API 4 replicas dùng 10 MiB × 5 files, worker 2 replicas dùng 20 MiB × 5 files. Tính budget danh nghĩa và những thành phần disk chưa được tính.

**Bài 11 — Giữ log theo ngày.** Một hệ thống cần retention 90 ngày. Vì sao `max-file: "90"` không có nghĩa 90 ngày? Đề xuất backend/archiving phù hợp.

**Bài 12 — File logs trong volume.** Worker ghi file riêng vào `app_logs` dù driver `local` có quota. Giải thích vì sao host vẫn đầy và đề xuất application rotation.

**Bài 13 — Tránh log storm.** DB timeout khiến API log hàng nghìn lỗi mỗi giây. Nêu ba cách giảm noise mà vẫn giữ đủ tín hiệu điều tra.

**Bài 14 — Healthcheck.** HTTP healthcheck 5 giây và server in 2 KiB access log cho mỗi request. Tại sao log tăng liên tục? Nên sampling/suppress thế nào?

**Bài 15 — Log chứa secret.** Một token xuất hiện trong log API. Rotation cục bộ có đủ để loại mọi bản sao không? Cần xử lý log shipping/CI artifacts, credential rotation thế nào?

**Bài 16 — Disk đầy trên Desktop.** Vì sao `df -h` trên máy host không nhất thiết phản ánh filesystem của Docker Desktop VM? Dùng những nguồn kiểm tra nào để xác định đúng disk?

**Bài 17 — Non-blocking.** So backpressure khi logging delivery blocking với rủi ro mất record khi non-blocking buffer đầy. Cần giám sát chỉ số nào?

**Bài 18 — Merge nhiều Compose file.** Base dùng `local`, debug override đổi sang `json-file` nhưng giữ options cũ. Bạn sẽ kiểm tra model đã merge và driver thực ở container ra sao?

**Bài 19 — CI cleanup.** Viết pipeline lưu exit code test, thu log an toàn rồi `down`. Tại sao không dùng `down --volumes` làm cleanup mặc định với PostgreSQL có data volume?

**Bài 20 — Container lỗi 137.** Khi log storm xảy ra và container exit 137, bạn cần thêm những bằng chứng gì trước khi kết luận do disk hay OOM?

**Bài 21 — Runbook sự cố.** Host gần hết dung lượng, `docker system df` hiển thị thấp. Hãy liệt kê cách phân biệt raw logs, bind-mounted app file logs, named volume DB, image/cache và filesystem host.

**Bài 22 — Thiết kế production.** Một stack có 8 API replicas, 4 workers và 1 DB. Đề xuất quota log, log rate/sampling, shipping, retention, disk alert, security và cách rollout policy mà không mất bằng chứng incident.

**Tiêu chí đạt:** bạn hiểu Docker logging driver chỉ quản lý stdout/stderr chứ không xoay file ứng dụng riêng; biết khai báo `local`/`json-file` với `max-size`/`max-file`, tính quota theo replica, phân biệt `config` và container LogConfig, kiểm tra rotation bằng thử nghiệm hữu hạn, không can thiệp raw driver files hoặc xóa database volume để sửa disk, và thiết kế retention/log shipping an toàn nếu cần.

## Ghi nhớ

**Muốn tránh đầy đĩa host do log trong Docker Compose, phải kiểm soát cả nguồn phát log, logging driver, retention và vòng đời container.** Ưu tiên stdout/stderr để driver thu log; dùng `local` hoặc `json-file` có cấu hình rotation phù hợp, giới hạn `max-size`/`max-file` và xác minh qua **`docker compose config` → `docker inspect HostConfig.LogConfig` → `docker compose logs` → disk metrics**. `restart` không cấp lại logging options cho container cũ; cần `up`/recreate với kế hoạch thu log trước. Rotation theo size không giới hạn file ứng dụng trong volumes và không bảo đảm retention audit theo ngày. Luôn tính ngân sách theo service/replica/CI jobs, giảm log lặp, bảo vệ secrets, thiết lập cảnh báo dung lượng và chỉ dọn tài nguyên đã xác minh — **không xóa named volume PostgreSQL hoặc sửa log files do Docker Engine quản lý** chỉ để giải phóng đĩa.


