# Hoàn tất giao dịch hoặc tác vụ đang chạy trong thời gian cho phép

Trong chương **Tiến trình và dừng an toàn**, một service Docker Compose có thể đang xử lý HTTP request, ghi database, tiêu thụ message từ queue hoặc xuất báo cáo đúng lúc người vận hành chạy `docker compose stop`, `docker compose down` hoặc triển khai phiên bản mới. Nếu ứng dụng tắt ngay khi nhận tín hiệu, các tác vụ dở dang có thể bị gián đoạn; nếu ứng dụng đợi vô hạn, Docker cuối cùng có thể **buộc kết thúc tiến trình** sau thời hạn dừng.

Mục tiêu của *graceful shutdown* không phải “bằng mọi giá hoàn tất tất cả việc”, mà là **dừng nhận việc mới, dành một khoảng thời gian có kiểm soát để hoàn thành/rollback các tác vụ đang thực hiện, giải phóng tài nguyên và thoát đúng hạn**. Với giao dịch, cần xác định **điểm commit**. Với worker xử lý queue, cần hiểu khi nào **ack** message để tránh báo thành công trước khi dữ liệu thật sự được lưu.

Bài học dùng Docker Compose để kiểm soát tín hiệu dừng, `stop_grace_period`, process PID 1 và healthcheck. Bạn sẽ dựng một API Python có tác vụ kéo dài vài giây, lưu kết quả vào SQLite trong named volume và minh họa cả hai tình huống: **dừng đủ thời gian để commit** và **dừng quá sớm khiến tác vụ không được ghi nhận**. Kiến thức này áp dụng cho stack phát triển/kiểm thử tích hợp có thể tái tạo, kể cả khi production dùng PostgreSQL, Redis, message broker hoặc hệ thống điều phối khác.

## 1. Vấn đề: tác vụ đang chạy khi container phải dừng

Hãy xét một service `worker` lấy một message “tạo hóa đơn” rồi làm ba bước:

1. Đọc dữ liệu và tính toán.
2. Ghi kết quả vào database.
3. Xác nhận message đã xử lý (**ack**).

Nếu container bị dừng ở giữa, các kết quả có thể khác nhau:

| Thời điểm bị dừng | Trạng thái có thể xảy ra | Biện pháp cần thiết |
| --- | --- | --- |
| Trước khi bắt đầu | Message chưa được xử lý | Không nhận việc mới khi bắt đầu shutdown. |
| Đang tính toán, chưa commit | Công việc bị bỏ dở | Cho phép hủy/đưa vào retry; tránh ghi dở dữ liệu. |
| Trong giao dịch DB chưa commit | Database có thể rollback giao dịch chưa commit theo cơ chế của DB | Kiểm tra tính nguyên tử và cách retry. |
| Đã commit nhưng chưa ack message | Message có thể được giao lại | Dùng idempotency key/deduplication, không coi retry là thao tác mới chắc chắn. |
| Đã ack trước khi commit rồi bị dừng | Message có nguy cơ bị mất về mặt nghiệp vụ | Tránh ack trước khi kết quả bền vững. |
| Đang trả HTTP response sau khi commit | Client có thể bị ngắt dù dữ liệu đã ghi | Cần request ID và cơ chế đối soát/idempotency khi client retry. |

**Điểm then chốt:** graceful shutdown **giảm rủi ro**, không tự bảo đảm xử lý *exactly once*. Khi tiến trình bị `SIGKILL`, máy mất điện, kernel OOM-kill hoặc mạng đứt, ứng dụng không còn cơ hội chạy cleanup. Thiết kế đúng vẫn cần **transaction, idempotency, retry và khả năng phục hồi sau crash**.

## 2. Docker dừng container bằng tín hiệu và thời hạn

Với container Linux thông thường, khi được yêu cầu dừng có kiểm soát, Docker gửi tín hiệu dừng (mặc định thường là `SIGTERM`) tới tiến trình chính/PID 1 của container. Sau đó Engine chờ trong một **grace period**. Nếu tiến trình vẫn chưa thoát khi hết thời hạn, Engine có thể dùng `SIGKILL` để kết thúc cưỡng bức.

~~~mermaid
sequenceDiagram
    participant O as Người vận hành / Compose
    participant D as Docker Engine
    participant P as Tiến trình ứng dụng
    participant W as Tác vụ đang chạy
    O->>D: docker compose stop api
    D->>P: SIGTERM
    P->>P: Đánh dấu draining / ngừng nhận việc mới
    P->>W: Cho hoàn tất trong deadline
    alt Tác vụ hoàn tất kịp
        W-->>P: Commit/ack an toàn
        P-->>D: Process exit
        D-->>O: Stop hoàn tất
    else Vượt grace period
        D->>P: SIGKILL
        Note over P,W: Cleanup không được bảo đảm
        D-->>O: Container bị buộc dừng
    end
~~~

| Khái niệm | Ý nghĩa | Điều dễ nhầm |
| --- | --- | --- |
| `SIGTERM` | Yêu cầu tiến trình kết thúc có kiểm soát | Không tự buộc ứng dụng drain request/transaction. |
| `SIGINT` | Tín hiệu ngắt, thường liên quan Ctrl+C | Không phải lúc nào là tín hiệu Docker dùng khi stop. |
| `SIGKILL` | Kết thúc cưỡng bức, không xử lý bằng signal handler | Không thể dùng handler để commit sau khi bị kill. |
| `stop_signal` | Tín hiệu Docker/Compose dùng để yêu cầu dừng | Chỉ thay đổi tín hiệu, không tự triển khai cleanup. |
| `stop_grace_period` | Thời hạn Docker chờ trước khi buộc dừng | Không phải bảo đảm tác vụ nào cũng sẽ hoàn tất. |
| `docker compose stop -t N` | Chọn timeout dừng theo CLI cho thao tác cụ thể | Có thể ghi đè thời hạn cấu hình và khiến drain bị cắt ngắn. |
| `restart` policy | Điều kiện khởi động lại container sau khi tiến trình kết thúc | Không phải cơ chế retry nghiệp vụ hoặc bảo toàn transaction. |

Với Compose, có thể khai báo:

~~~yaml
services:
  api:
    image: example/api:1.0
    stop_signal: SIGTERM
    stop_grace_period: 30s
~~~

Ví dụ này yêu cầu Docker dành tối đa khoảng **30 giây** từ tín hiệu dừng tới lúc buộc kết thúc trong tình huống áp dụng cơ chế stop thông thường. Giá trị thực tế và hành vi của lệnh có thể phụ thuộc phiên bản Compose/Engine và timeout CLI. App nên có **deadline riêng ngắn hơn grace period** để còn thời gian flush log, close connection và thoát.

### Dừng và kill không giống nhau

~~~bash
docker compose stop api
docker compose down
docker compose kill api
~~~

- `stop api` yêu cầu dừng service `api`, giữ đối tượng container đã dừng để có thể `start` lại.
- `down` dừng rồi loại bỏ các container/network thuộc project theo phạm vi của lệnh; named volume thường **không bị xóa** nếu không dùng `--volumes`.
- `kill api` dùng tín hiệu kết thúc được chỉ định (mặc định thường là `SIGKILL`), **không phải cách thử graceful shutdown**.

Đừng dùng `kill`, `docker kill` hoặc nút “force stop” để đánh giá ứng dụng có xử lý `SIGTERM` đúng không. Với `SIGKILL`, không có cơ hội cho handler hoàn tất công việc.

## 3. Quy trình drain: ngừng nhận mới, giữ việc cũ, thoát có hạn

Một quy trình dừng tốt thường có các pha:

~~~mermaid
flowchart TD
    R["Ứng dụng đang phục vụ request / nhận message"]
    T["Nhận SIGTERM"]
    G["Đánh dấu stopping và ngừng nhận việc mới"]
    A["Đợi các tác vụ in-flight"]
    D{"Hết thời hạn app?"}
    C["Commit / rollback, ack hợp lệ, đóng tài nguyên"]
    E["Exit trước grace period"]
    F["Thoát có kiểm soát với tác vụ chưa xong"]
    K["Docker có thể SIGKILL nếu process không thoát"]
    R --> T --> G --> A
    A --> D
    D -->|"Còn thời gian, hoàn tất"| C --> E
    D -->|"Hết deadline nội bộ"| F --> E
    G -.-> K
~~~

Ba thao tác cốt lõi:

**Một: không nhận thêm việc.** HTTP service nên giảm/đóng khả năng nhận request mới và cập nhật trạng thái readiness thích hợp; queue worker nên dừng poll/fetch/claim message mới. Nếu vẫn nhận liên tục, số tác vụ in-flight không giảm về 0.

**Hai: theo dõi và xử lý in-flight.** Đếm request/task đã được nhận, để chúng commit hoặc rollback an toàn, cân nhắc timeout per-task và một deadline chung. Không chỉ gọi `sleep(10)` trong signal handler rồi hy vọng mọi tác vụ đã xong.

**Ba: thoát có giới hạn.** Khi đã hết deadline nội bộ, ghi lại trạng thái đủ để retry hoặc cho hệ thống queue giao lại việc chưa ack; đóng listener, connection pool, file và tiến trình con khi có thể. Sau grace period, Docker có thể cưỡng bức dừng dù ứng dụng chưa kết thúc.

### Thời gian xử lý phải khớp ngân sách

Giả sử:

~~~text
Docker stop_grace_period = 20 s
Application drain deadline = 15 s
Phần dự phòng để đóng tài nguyên và exit ≈ 5 s
Task dài nhất trong lab = 12 s
~~~

Nếu tác vụ được nhận ngay trước tín hiệu dừng và cần tối đa 12 giây, app có khả năng hoàn tất trong 15 giây. Nhưng trong production, độ trễ thực tế gồm I/O DB, mạng, backlog, flush log và transaction commit. Cần đo p95/p99, đặt timeout hợp lý và dự trù sai số; **không suy ra 20 giây là đủ chỉ vì tác vụ trung bình mất 8 giây**.

## 4. PID 1, ENTRYPOINT và việc chuyển tiếp tín hiệu

Docker gửi tín hiệu tới tiến trình chính của container. Nếu tiến trình đó là shell wrapper nhưng không chuyển tín hiệu cho ứng dụng, app có thể không nhận `SIGTERM` để drain.

Ví dụ không nên dùng khi không chủ ý xử lý forwarding:

~~~dockerfile
CMD python app.py
~~~

Dạng shell có thể chạy qua `/bin/sh -c`, dẫn đến shell làm tiến trình chính và app là child. Tín hiệu gửi đến PID 1 không nhất thiết đến đúng tiến trình xử lý việc. Thay bằng dạng exec:

~~~dockerfile
CMD ["python", "-u", "app.py"]
~~~

Hoặc trong entrypoint shell:

~~~sh
#!/bin/sh
set -e
# Thực hiện chuẩn bị tối thiểu nếu cần.
exec python -u app.py
~~~

`exec` thay shell bằng tiến trình ứng dụng nên app nhận tín hiệu trực tiếp ở vị trí đó. Với image có nhiều child process, còn phải thu hồi zombie và forward signal đến các tiến trình con.

### `init: true` trong Compose

~~~yaml
services:
  api:
    image: example/api:1.0
    init: true
~~~

Trong môi trường hỗ trợ, Docker chèn một init process nhỏ làm PID 1 để chuyển tiếp tín hiệu và thu hồi child process. Điều này hữu ích, nhưng **không thay thế signal handler của ứng dụng**. Khi `init: true`, Python có thể không còn là PID 1 theo nghĩa số; tín hiệu dừng được init chuyển tiếp tới tiến trình app. Cần kiểm chứng trên image/runtime thực tế.

### Ứng dụng cần xử lý tín hiệu một cách an toàn

Handler nên nhanh, ví dụ đặt một trạng thái/event; logic drain, đóng listener và chờ task nên nằm trong vòng điều khiển chính hoặc cơ chế đồng bộ an toàn. Đặc biệt trong Python, không nên làm I/O phức tạp, gọi lock tùy tiện hoặc thực hiện transaction trực tiếp trong signal handler.

Các framework phổ biến (Gunicorn/Uvicorn, Spring Boot, Node.js, .NET, Nginx, queue consumer) có cơ chế shutdown riêng. Hãy dùng API lifecycle của framework thay vì tự bắt signal nhưng bỏ qua request/server/worker pool của nó.

## 5. Healthcheck, readiness và dependency là ba việc khác nhau

Trong một stack nhiều service:

- **Healthcheck** mô tả một phép kiểm tra Docker có thể chạy định kỳ, ví dụ endpoint `/health`. Nó không tự buộc container dừng khi unhealthy.
- **Readiness** nghĩa là service **có nên nhận công việc mới không**. Khi draining, readiness nên chuyển sang “không sẵn sàng” ở nơi load balancer/orchestrator thực sự sử dụng trạng thái đó.
- **`depends_on`** giúp Compose điều phối thứ tự khởi động và một phần thứ tự dừng của service, đặc biệt khi dùng điều kiện `service_healthy`. Nó **không tự làm API hoàn tất request**, không đảm bảo mọi connection pool đã drain và không xử lý transaction nghiệp vụ thay app.

Ví dụ:

~~~yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
    stop_grace_period: 30s
~~~

Điều này không có nghĩa API sẽ tự ngừng nhận request khi DB báo unhealthy, hoặc Compose sẽ giữ DB phục vụ vô hạn cho tới khi API hoàn tất mọi tác vụ. Một kế hoạch shutdown nhiều service vẫn cần xác định thứ tự và thời hạn rõ ràng, đặc biệt nếu tác vụ phụ thuộc DB/queue trong lúc drain.

**Cẩn thận với HTTP keep-alive và proxy:** đóng listener của API không đảm bảo mọi load balancer đã ngừng gửi request. Với production, thường cần phối hợp deregister/drain ở proxy, readiness và thời gian chờ của client. Bài lab sẽ minh họa một tiến trình đơn, không có load balancer.

## 6. Lab: API xử lý tác vụ và commit SQLite trước khi dừng

Để quan sát có bằng chứng, ta tạo một API Python có endpoint:

| Endpoint | Chức năng |
| --- | --- |
| `GET /health` | Trả 200 khi service chưa ở trạng thái stopping, dùng cho healthcheck. |
| `GET /state` | Cho biết số task in-flight và cờ draining khi listener còn phục vụ. |
| `GET /jobs` | Đọc những job **đã commit** trong SQLite. |
| `POST /task?id=job-001&seconds=8` | Giả lập việc kéo dài 8 giây, sau đó ghi một record vào SQLite rồi trả HTTP response. |

Trong lab, phần chờ `seconds` mô phỏng tính toán/I/O; **không giữ một transaction database mở trong suốt thời gian chờ**. Sau đó API thực hiện thao tác insert/commit ngắn. Đây là cách minh họa “đang làm việc” và “điểm bền vững” mà không cố tình giữ DB lock lâu.

Cấu trúc:

~~~text
compose-graceful-lab/
├── compose.yaml
├── .env
└── api/
    ├── Dockerfile
    └── app.py
~~~

Các service Compose gồm:

- `prepare`: tác vụ một lần để cấp quyền cho named volume `jobs_data`.
- `api`: chạy bằng UID `10001`, nhận `SIGTERM`, drain request và lưu record SQLite.
- `probe`: công cụ curl tùy chọn trên cùng network để thử API mà không cần port publish.

Lab chạy trên **Linux containers** của Docker Engine/Docker Desktop, Docker Compose CLI v2. Không cần PostgreSQL hay package Python bên ngoài; `sqlite3` và HTTP server đã có trong Python standard library.

### 6.1. Dockerfile

Nội dung `api/Dockerfile`:

~~~dockerfile
FROM python:3.12-alpine

WORKDIR /app
COPY app.py .

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "app.py"]
~~~

Dạng exec `CMD ["python", "-u", "app.py"]` giúp tránh lớp shell không forward tín hiệu. `-u` giúp log Python được flush sớm hơn, thuận tiện khi quan sát shutdown.

### 6.2. Ứng dụng Python với drain deadline

Nội dung `api/app.py`:

~~~python
import json
import os
import re
import signal
import socketserver
import sqlite3
import sys
import threading
import time
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit


DB_PATH = os.environ.get("DB_PATH", "/data/jobs.sqlite3")
GRACE_SECONDS = float(os.environ.get("GRACE_SECONDS", "15"))

if not 0 < GRACE_SECONDS <= 300:
    raise SystemExit("GRACE_SECONDS must be in (0, 300]")

stopping = threading.Event()
condition = threading.Condition()
active_jobs = 0


def initialize_database():
    with closing(sqlite3.connect(DB_PATH, timeout=5)) as db:
        with db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS finished_jobs ("
                "id TEXT PRIMARY KEY, finished_at TEXT NOT NULL)"
            )


def on_signal(signum, frame):
    # Handler chỉ đặt cờ; không commit DB hoặc giữ lock trong handler.
    stopping.set()


class TaskServer(ThreadingHTTPServer):
    daemon_threads = True
    block_on_close = False


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            # Client có thể đã ngắt; DB commit không nên bị đảo ngược.
            pass

    def do_GET(self):
        if self.path == "/health":
            ready = not stopping.is_set()
            self.respond(200 if ready else 503, {"ready": ready})
            return

        if self.path == "/state":
            with condition:
                count = active_jobs
            self.respond(200, {"active_jobs": count,
                               "draining": stopping.is_set()})
            return

        if self.path == "/jobs":
            try:
                with closing(sqlite3.connect(DB_PATH, timeout=5)) as db:
                    rows = db.execute(
                        "SELECT id, finished_at FROM finished_jobs "
                        "ORDER BY finished_at, id"
                    ).fetchall()
                self.respond(200, {"finished_jobs": [
                    {"id": job_id, "finished_at": timestamp}
                    for job_id, timestamp in rows
                ]})
            except sqlite3.Error:
                self.respond(500, {"error": "database unavailable"})
            return

        self.respond(404, {"error": "unknown endpoint"})

    def do_POST(self):
        global active_jobs

        path = urlsplit(self.path)
        if path.path != "/task":
            self.respond(404, {"error": "unknown endpoint"})
            return

        query = parse_qs(path.query)
        job_id = query.get("id", [""])[0]

        try:
            seconds = int(query.get("seconds", ["8"])[0])
        except ValueError:
            self.respond(400, {"error": "seconds must be integer"})
            return

        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", job_id):
            self.respond(400, {"error": "invalid job id"})
            return

        if not 1 <= seconds <= 12:
            self.respond(400, {"error": "seconds must be 1..12"})
            return

        with condition:
            accepted = not stopping.is_set()
            if accepted:
                active_jobs += 1

        if not accepted:
            self.respond(503, {"error": "service draining"})
            return

        try:
            print(f"job={job_id} accepted seconds={seconds}", flush=True)
            time.sleep(seconds)

            # Chỉ mở giao dịch lúc cần ghi; INSERT OR IGNORE
            # giúp cùng job id không tạo record trùng.
            with closing(sqlite3.connect(DB_PATH, timeout=5)) as db:
                with db:
                    db.execute(
                        "INSERT OR IGNORE INTO finished_jobs "
                        "(id, finished_at) VALUES "
                        "(?, strftime('%Y-%m-%dT%H:%M:%fZ','now'))",
                        (job_id,),
                    )

            print(f"job={job_id} committed", flush=True)
            self.respond(200, {"id": job_id, "status": "committed"})
        except (sqlite3.Error, OSError) as exc:
            print(f"job={job_id} failed type={type(exc).__name__}",
                  file=sys.stderr, flush=True)
            self.respond(500, {"id": job_id, "status": "failed"})
        finally:
            with condition:
                active_jobs -= 1
                condition.notify_all()


if __name__ == "__main__":
    initialize_database()
    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)

    server = TaskServer(("0.0.0.0", 8000), Handler)
    server.timeout = 0.25

    print("API ready on port 8000", flush=True)
    while not stopping.is_set():
        server.handle_request()

    # Ngừng chấp nhận kết nối mới nhưng giữ các handler đã nhận.
    server.server_close()
    deadline = time.monotonic() + GRACE_SECONDS
    print("SIGTERM received: draining active jobs", flush=True)

    with condition:
        while active_jobs > 0:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            condition.wait(timeout=remaining)
        unfinished = active_jobs

    if unfinished:
        print(f"drain timed out: unfinished={unfinished}",
              file=sys.stderr, flush=True)
        sys.exit(1)

    print("all active jobs finished: graceful exit", flush=True)
~~~

### 6.3. Phân tích cơ chế trong code

**Tín hiệu không tự commit dữ liệu.** Hàm `on_signal` chỉ gọi `stopping.set()`. Main loop thấy cờ này, ngừng chấp nhận kết nối mới, đóng listener và chờ số task in-flight về 0.

**Tác vụ đã được nhận được đếm.** Khi `POST /task` hợp lệ và chưa stopping, `active_jobs` tăng; trong `finally` sau khi hoàn tất response/ghi DB, nó giảm và báo cho main thread qua `condition.notify_all()`. Điều này ngăn main exit quá sớm khi vẫn còn task.

**Commit xảy ra tại một điểm riêng.** Phần `time.sleep(seconds)` mô phỏng xử lý dài; thao tác SQLite chỉ bắt đầu sau đó. Nếu tiến trình bị kill trước `INSERT`/commit, job **không xuất hiện** ở `/jobs`. Nếu commit đã thành công nhưng HTTP client mất kết nối, client có thể không nhận được response dù record đã tồn tại.

**Idempotency ở mức dữ liệu lab.** `id` là khóa chính, `INSERT OR IGNORE` ngăn tạo nhiều record trùng ID. Nó **không bảo đảm toàn bộ tính toán chỉ thực thi một lần**. Trong ứng dụng thật, phải thiết kế idempotency và xử lý concurrent claims/retry theo semantics nghiệp vụ.

**Deadline có hạn.** App dùng `GRACE_SECONDS=15` để chờ. Khi hết hạn, main process thoát mã khác 0 và các handler daemon chưa xong bị dừng khi interpreter kết thúc. Cách này minh họa giới hạn thời gian; một hệ thống thật cần cơ chế hủy công việc/rollback hợp tác, tránh để thread tiếp tục thực hiện side effect sau khi đã quyết định bỏ tác vụ.

**Giới hạn lab:** `ThreadingHTTPServer` và SQLite dùng cho demo; không có load balancer, queue broker, worker pool phân tán hay transactional outbox. HTTP request được xử lý trong thread, và `GET /state` chỉ truy cập được **khi listener còn mở**. Sau khi nhận `SIGTERM`, một request mới có thể bị refused thay vì nhận HTTP 503, tùy thời điểm; **không coi trạng thái trả về sau signal là phép thử ổn định tuyệt đối**.

## 7. Compose YAML: dành đủ thời gian cho app drain

Nội dung `.env`:

~~~dotenv
APP_PORT=8080
~~~

Nội dung `compose.yaml`:

~~~yaml
name: graceful-lab

services:
  prepare:
    image: alpine:3.20
    user: "0:0"
    command:
      - sh
      - -ec
      - |
        mkdir -p /data
        chown 10001:10001 /data
        chmod 0750 /data
        echo "data directory prepared"
    volumes:
      - jobs_data:/data
    restart: "no"

  api:
    image: graceful-lab-api:dev
    build:
      context: ./api
      dockerfile: Dockerfile
    init: true
    user: "10001:10001"
    environment:
      DB_PATH: "/data/jobs.sqlite3"
      GRACE_SECONDS: "15"
    depends_on:
      prepare:
        condition: service_completed_successfully
    volumes:
      - jobs_data:/data
    ports:
      - "127.0.0.1:${APP_PORT:-8080}:8000"
    networks:
      - backend
    stop_signal: SIGTERM
    stop_grace_period: 20s
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

  probe:
    image: curlimages/curl:8.11.1
    profiles:
      - tools
    networks:
      - backend

networks:
  backend: {}

volumes:
  jobs_data: {}
~~~

Giải thích các trường đáng chú ý:

| Trường | Ý định |
| --- | --- |
| `prepare` + `jobs_data` | Bước init quyền giúp app UID `10001` ghi SQLite vào named volume. |
| `depends_on: service_completed_successfully` | Đợi `prepare` hoàn tất thành công trước khi khởi động `api`. |
| `api.init: true` | Dùng init nhỏ để forward signal/reap child khi runtime hỗ trợ. |
| `api.user: "10001:10001"` | Chạy API không đặc quyền; không tự chown dữ liệu. |
| `DB_PATH` | File SQLite ở named volume, tồn tại qua tạo lại container. |
| `GRACE_SECONDS: "15"` | App tự chờ in-flight tối đa khoảng 15 giây **sau khi nhận tín hiệu**. |
| `stop_grace_period: 20s` | Docker có khoảng 20 giây để app dừng trước khi có thể bị buộc kill. |
| `stop_signal: SIGTERM` | Yêu cầu dừng có kiểm soát; không gửi `SIGKILL` trực tiếp. |
| `ports` | Host loopback `8080` tới cổng API `8000`; không mở app ra mạng công cộng của host. |
| `probe` + `backend` | Dùng tên service `api:8000` từ container probe trên network chung, nếu muốn. |
| `healthcheck` | Kiểm tra HTTP endpoint khi app đang phục vụ; **không thực hiện drain thay app**. |

**Lưu ý quyền volume:** bước `prepare` chỉ chown **thư mục gốc của volume**. Với lab mới, file SQLite do UID `10001` tạo sẽ thuộc UID đó. Nếu bạn thay `user` hoặc tái sử dụng volume chứa file thuộc user khác, việc chỉ chown thư mục không tự sửa ownership của các file đã tồn tại; cần kiểm tra `id`, `ls -ln` và quyền thật trước khi sửa.

## 8. Chạy baseline: API và database file khỏe

Trong thư mục `compose-graceful-lab`:

~~~bash
docker compose version
docker compose config -q
docker compose config
docker compose up -d --build --wait api
docker compose ps -a
docker compose logs --tail=50 prepare
docker compose logs --tail=50 api
~~~

`up -d --build --wait api` khởi động `api` và các dependency cần thiết; Compose chờ trạng thái running/healthy theo healthcheck. Nếu bản Compose không hỗ trợ `--wait`, dùng `up -d --build api` và theo dõi `ps`/`logs`.

Kiểm tra endpoint trên host:

~~~bash
curl http://127.0.0.1:8080/health
curl http://127.0.0.1:8080/state
curl http://127.0.0.1:8080/jobs
~~~

Khi chưa có tác vụ, kết quả tương tự:

~~~json
{"ready": true}
~~~

~~~json
{"active_jobs": 0, "draining": false}
~~~

~~~json
{"finished_jobs": []}
~~~

Nếu port host khác `8080` do `APP_PORT`, dùng `docker compose port api 8000` để xác nhận port published. Lệnh `curl` trong ví dụ dùng shell Bash; trên PowerShell có thể dùng `curl.exe` hoặc `Invoke-RestMethod -Uri "http://127.0.0.1:8080/state"`.

### Kiểm tra tiến trình và volume

~~~bash
docker compose exec api sh -c 'id; ps'
docker compose exec api sh -c 'ls -ldn /data; ls -ln /data'
docker compose ps -q api
docker volume ls --filter "label=com.docker.compose.project=graceful-lab"
~~~

Bạn sẽ thấy app chạy dưới UID/GID số `10001`. Với `init: true`, process tree có thể có init process làm PID 1 và Python là child. Điều quan trọng là tín hiệu stop được chuyển tới Python và log in được `SIGTERM received`, **không phải** Python luôn có PID 1.

Named volume `graceful-lab_jobs_data` là nơi lưu `jobs.sqlite3`. Trên Docker Desktop, vị trí volume thuộc môi trường Engine/VM; không cần truy cập trực tiếp host path để kiểm tra giao dịch.

## 9. Thí nghiệm A: cho tác vụ hoàn tất trong 20 giây grace period

Đây là thí nghiệm chính. Cần **hai terminal** trong cùng thư mục Compose project.

**Terminal A — khởi tạo một request kéo dài 8 giây:**

~~~bash
curl -sS -X POST "http://127.0.0.1:8080/task?id=good-001&seconds=8"
~~~

**Terminal B — kiểm tra request đã được nhận:**

~~~bash
curl -sS http://127.0.0.1:8080/state
docker compose logs --tail=30 api
~~~

Chỉ dừng khi `active_jobs` đã là `1` hoặc log có `job=good-001 accepted`. Nếu tác vụ đã xong quá nhanh, hãy dùng ID khác để thử lại.

**Terminal B — yêu cầu dừng có kiểm soát trước khi 8 giây trôi qua:**

~~~bash
docker compose stop api
~~~

Kỳ vọng:

1. Engine gửi `SIGTERM` (qua init process nếu bật).
2. Python ngừng nhận task mới.
3. Request đang chạy được tiếp tục cho tới bước ghi SQLite.
4. Log hiển thị `job=good-001 committed` trước khi app thoát.
5. Khi `active_jobs` về `0`, app in `all active jobs finished: graceful exit` và Docker stop hoàn tất trước hạn.
6. Terminal A thường nhận JSON thành công nếu kết nối giữ được tới lúc response:

~~~json
{"id": "good-001", "status": "committed"}
~~~

Đọc log sau stop:

~~~bash
docker compose ps -a
docker compose logs --tail=80 api
~~~

**Không xem HTTP response là bằng chứng duy nhất.** Nếu client ngắt kết nối sau commit, dữ liệu có thể vẫn tồn tại trong named volume dù terminal A báo lỗi. Hãy xác minh record được commit sau khi khởi động lại.

### Khởi động lại và kiểm tra dữ liệu đã commit

~~~bash
docker compose start api
docker compose ps -a
curl -sS http://127.0.0.1:8080/jobs
~~~

`/jobs` dự kiến có record `good-001` cùng timestamp, ví dụ:

~~~json
{
  "finished_jobs": [
    {
      "id": "good-001",
      "finished_at": "2026-11-30T00:00:00.000Z"
    }
  ]
}
~~~

Timestamp trên chỉ minh họa hình dạng, **không phải thời gian thực cần khớp**. Record tồn tại qua `stop`/`start` vì SQLite đã commit vào named volume. Với cách vận hành thực tế, vẫn cần xem chính sách durability, filesystem, backup và phản ứng khi host mất điện; demo này không thay thế kiểm thử an toàn dữ liệu.

**Thử container khác cùng network:** nếu muốn kiểm tra từ `probe`, dùng:

~~~bash
docker compose run --rm probe -fsS http://api:8000/jobs
~~~

Ở đây `api:8000` là hostname service/cổng **nội bộ** trên network `backend`; không dùng `localhost:8080` bên trong probe.

## 10. Thí nghiệm B: timeout quá ngắn làm mất tác vụ chưa commit

Thí nghiệm này chỉ làm trên dữ liệu lab, **không phải phương pháp vận hành production**. Ta tạo một request 12 giây nhưng chủ động giới hạn dừng chỉ 2 giây.

Đảm bảo app đang chạy:

~~~bash
docker compose up -d api
~~~

**Terminal A — bắt đầu tác vụ dài:**

~~~bash
curl -sS -X POST "http://127.0.0.1:8080/task?id=short-timeout-001&seconds=12"
~~~

**Terminal B — xác minh tác vụ thật sự in-flight:**

~~~bash
curl -sS http://127.0.0.1:8080/state
docker compose logs --tail=20 api
~~~

Chờ `active_jobs=1` hoặc thấy `job=short-timeout-001 accepted`, rồi ngay lập tức:

~~~bash
docker compose stop -t 2 api
~~~

`-t 2` là timeout CLI cho thao tác stop này, được dùng để minh họa trường hợp **ngắn hơn** `stop_grace_period: 20s` và `GRACE_SECONDS=15`. Python nhận `SIGTERM`, dừng accept và chờ in-flight, nhưng Engine chỉ dành khoảng 2 giây trước khi có thể gửi `SIGKILL`. Vì job còn nhiều giây mới đến bước commit, record thường **không được ghi**.

Kiểm tra sau khi start lại:

~~~bash
docker compose start api
curl -sS http://127.0.0.1:8080/jobs
docker compose logs --tail=80 api
~~~

Dự kiến danh sách vẫn có `good-001`, nhưng **không có** `short-timeout-001`. Terminal A có thể báo `Empty reply from server`, `Connection reset` hoặc lỗi tương đương. Nếu lệnh stop xảy ra **sau khi job đã hoàn tất**, kết quả có thể khác; khi đó cần thử với ID mới và bảo đảm thời điểm dừng trước bước commit.

**Điều cần học:** có signal handler là cần nhưng **không đủ**. Grace period của Engine phải phù hợp deadline ứng dụng và thời gian tác vụ. Và ngay cả khi đặt grace dài, hệ thống vẫn cần thiết kế phục hồi từ crash khi timeout không đủ hoặc process bị kill bất ngờ.

### Hậu quả của việc retry

Nếu một tác vụ bị cắt ở trước commit, client/queue có thể gửi lại cùng `id` để hoàn tất. Nếu tác vụ đã commit nhưng client không nhận được response, retry cùng ID cũng có thể xảy ra. Lab dùng khóa chính để không tạo **hai record trùng ID**; production cần bảo đảm các side effect bên ngoài (gửi email, chuyển tiền, gọi API thứ ba) cũng được xử lý idempotent hoặc được điều phối bằng outbox/saga thích hợp.

## 11. Thí nghiệm C: deadline nội bộ ngắn hơn tác vụ

Để phân biệt **app tự dừng theo deadline** với **Docker cưỡng bức kill**, có thể chỉnh `GRACE_SECONDS` thành `"3"` trong `compose.yaml`, giữ `stop_grace_period: 20s`. Đây là **biến thể riêng** của lab, chỉ thực hiện nếu muốn kiểm tra thêm.

Áp dụng cấu hình:

~~~bash
docker compose up -d --force-recreate api
~~~

Khởi động request 10 giây, xác nhận `active_jobs=1`, rồi:

~~~bash
docker compose stop api
docker compose logs --tail=80 api
~~~

Ứng dụng được lập trình để chờ tối đa 3 giây, sau đó in `drain timed out: unfinished=1` và thoát mã khác 0, **trước** khi Docker dùng hết 20 giây. Vì handler chưa kịp commit, record của job thử có thể không tồn tại. Đây là lỗi được **phát hiện và báo cáo bởi app**, khác với trường hợp Docker `SIGKILL` cắt tiến trình trước khi nó tự quyết định thoát.

**Không coi việc main process thoát mã 1 là rollback toàn bộ thế giới.** Nếu một tác vụ đã gọi API bên ngoài trước khi bị dừng, side effect có thể đã xảy ra. Ở ứng dụng thật, cần hủy tác vụ một cách hợp tác và có checkpoint/transaction/retry thích hợp.

Hoàn nguyên sau thí nghiệm:

~~~yaml
environment:
  DB_PATH: "/data/jobs.sqlite3"
  GRACE_SECONDS: "15"
~~~

Rồi dùng `docker compose up -d api` để áp dụng lại. `docker compose restart api` không tự áp dụng giá trị environment mới của service nếu container cũ chưa được tạo lại.

## 12. Tác vụ kéo dài có thể được xử lý theo những chiến lược nào?

Không phải mọi công việc đều nên chờ hoàn tất trong cùng một grace period. Chọn chiến lược tùy tính chất nghiệp vụ và thời hạn dừng.

| Loại công việc | Cách dừng hợp lý | Điều kiện để an toàn |
| --- | --- | --- |
| HTTP request ngắn | Ngừng nhận request mới; cho request in-flight hoàn tất | Deadline, timeout và khả năng trả lỗi/retry. |
| Ghi database ngắn | Cho giao dịch commit hoặc rollback trước khi thoát | ACID semantics của DB, transaction scope nhỏ. |
| Message consumer | Dừng fetch/claim mới; xử lý và ack đúng thứ tự | Ack sau khi kết quả bền vững; retry/idempotency. |
| Batch kéo dài phút/giờ | Chốt checkpoint rồi trả việc lại queue/scheduler | Checkpoint bền vững, resume và chống chạy trùng. |
| Upload lớn | Hỗ trợ resume hoặc dùng object storage/multipart upload | ID upload, offset/chunk và cleanup an toàn. |
| Background timer không quan trọng | Có thể hủy thay vì đợi | Tác vụ hủy không tạo side effect nguy hiểm. |
| Stream/WebSocket dài | Chủ động đóng phiên/drain có thông báo, client reconnect | Protocol-level close, reconnect và state handoff. |
| Distributed transaction | Thiết kế protocol phối hợp/compensation | Không giả định một signal ở một container quyết định toàn bộ transaction. |

**Tránh giữ database transaction mở trong khi chờ network lâu.** Việc đó làm giữ lock, kéo dài rollback, tăng nguy cơ deadlock hoặc timeout. Lab giả lập xử lý trước, rồi commit một record ngắn. Với hệ thống thật, hãy chia nhỏ thao tác, kiểm tra tính nguyên tử và chính sách consistency của từng bước.

### Queue worker: ack sau commit, không ack khi vừa bắt đầu

Một worker dùng broker thường có luồng:

~~~text
receive message → validate → process → DB commit → ack message
~~~

Khi nhận `SIGTERM`, nó nên ngừng nhận message mới, đợi những message đã nhận đạt trạng thái có thể ack, hoặc để message chưa ack được broker giao lại theo cơ chế cụ thể (visibility timeout, consumer group, lease...). Cần biết **semantics của broker đang dùng**: không phải mọi broker tự động redeliver giống nhau. Nếu đã commit nhưng mất trước ack, message có thể tới lần nữa, nên dedupe bằng ID bền vững.

### Request HTTP: commit rồi client mất kết nối

Một HTTP request có thể commit thành công nhưng client timeout trước khi thấy response. Nếu client retry với một ID mới, kết quả nghiệp vụ có thể bị làm hai lần. Nên dùng **idempotency key** do client truyền, lưu trạng thái và response/điểm commit phù hợp. Lab có `job_id` để minh họa nguyên tắc, không phải implementation hoàn chỉnh cho sản phẩm thực.

## 13. Dừng toàn stack và thứ tự phụ thuộc

Nếu một service API vẫn đang commit vào PostgreSQL thì việc **database bị dừng quá sớm** có thể làm drain thất bại. Compose có thể dựa trên `depends_on` để điều phối thứ tự tạo/dừng trong những tình huống được hỗ trợ, nhưng nó không thể tự biết giao dịch nào cần bao lâu.

Một mô hình tham khảo:

~~~yaml
services:
  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
    stop_grace_period: 30s
~~~

Đoạn trên chỉ minh họa dependency, **không phải một stack production chạy được** vì DB còn cần credential, volume, network và cấu hình ứng dụng. Trong triển khai thực:

- Quy định các service có **shutdown dependency**: API/worker cần DB/broker tồn tại đủ lâu để kết thúc việc.
- Chọn grace period cho từng service và deadline ứng dụng.
- Tránh `down -t 2` toàn stack khi tác vụ cần 20 giây để commit.
- Với hệ thống điều phối/rolling deployment, thực hiện **remove khỏi traffic / stop nhận message trước khi stop** theo cơ chế nền tảng.
- Đảm bảo database/broker có durability và recovery riêng; process exit của API không quyết định trực tiếp độ bền của mọi hệ thống phụ thuộc.
- Thử dừng đồng thời nhiều service và dừng từng service trong môi trường test; không suy luận hoàn toàn từ YAML.

Không dùng `depends_on` làm giải pháp thay thế cho **application readiness, retry, migration và distributed transaction protocol**.

## 14. Restart policy, unhealthy và OOM-kill

Nhiều người nhầm `restart: always` hoặc `restart: unless-stopped` với graceful shutdown. Thực tế đây là **chính sách khởi động lại container** trong những tình huống nhất định, không phải cách giữ request in-flight khi process đang kết thúc.

~~~yaml
services:
  api:
    restart: unless-stopped
    stop_grace_period: 20s
~~~

Cần phân biệt:

- **Stop có chủ đích**: Docker gửi tín hiệu và đợi theo grace period; ứng dụng có cơ hội drain.
- **Process crash**: ứng dụng chết đột ngột, không có cơ hội cleanup đầy đủ; restart policy có thể khởi động lại.
- **Container unhealthy**: healthcheck thất bại **không mặc định khiến Docker Compose tự restart container** chỉ vì khai báo restart policy.
- **OOM-kill**: process có thể bị kill bất ngờ khi vượt giới hạn memory; không có cơ hội bảo đảm drain.
- **Docker daemon/host reboot**: vòng đời/restore tùy nền tảng, restart policy và trạng thái stop trước đó; không coi nó như một lần SIGTERM thành công tuyệt đối.
- **Compose `restart`**: khởi động lại container; nó không tự tạo lại container với environment mới khi cấu hình đã thay đổi.

Vì vậy, graceful shutdown phải kết hợp với thiết kế **crash recovery**. Named volume giữ dữ liệu đã được DB commit; nhưng tác vụ đang ở bộ nhớ của một process bị kill **không tự được khôi phục** chỉ vì có volume hoặc restart policy.

## 15. Quan sát, xác minh và phân tích lỗi shutdown

Khi yêu cầu dừng an toàn không đạt, hãy kiểm tra theo thứ tự **tín hiệu → tiếp nhận công việc → in-flight → commit/ack → process exit → Docker timeout**.

~~~bash
docker compose config
docker compose ps -a
docker compose logs --tail=100 api
docker compose port api 8000
docker compose exec api sh -c 'ps; id'
docker compose ps -q api
~~~

Nếu cần xem cấu hình thực ở Docker Engine, lấy ID thật từ `docker compose ps -q api` và dùng:

~~~bash
docker container inspect <API_CONTAINER_ID>
~~~

Tìm `Config.StopSignal`, `HostConfig.StopTimeout` hoặc các trường tương đương theo Engine; đối chiếu `State.ExitCode`, `State.OOMKilled` và timestamp start/finish. Chi tiết JSON có thể khác phiên bản/container state. `<API_CONTAINER_ID>` chỉ là chỗ giữ chỗ, cần thay ID thật, không chạy nguyên văn.

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra/khắc phục |
| --- | --- | --- |
| `docker compose stop` dừng ngay, job chưa commit | App không bắt SIGTERM hoặc main process thoát ngay | Kiểm tra PID 1, shell wrapper, signal handler và log drain. |
| Không thấy log `SIGTERM received` | Tín hiệu không đến app, app bị SIGKILL, hoặc log chưa flush | Kiểm tra `CMD` exec form, `init` và cách dừng; dùng log unbuffered. |
| Stop treo đến hết timeout | App tiếp tục nhận việc, quên giảm active count, I/O không timeout | Đặt stopping flag, timeout per-task, deadline và `finally` đúng. |
| Log báo `drain timed out` | Deadline app không đủ hoặc task không thể kết thúc | Tách task dài/checkpoint, điều chỉnh ngân sách có đo đạc. |
| Job không còn sau stop ngắn | Bị SIGKILL trước commit | Xem log và `/jobs`; bảo đảm retry/idempotency. |
| Job còn trong DB nhưng HTTP client báo lỗi | Commit xong nhưng response bị ngắt | Đối soát bằng job ID; tránh retry tạo side effect trùng. |
| Sau restart API thấy data cũ | Named volume giữ SQLite | Đây là hành vi đúng; không nhầm volume với RAM của process. |
| Healthcheck báo healthy nhưng request bị cắt | Health chưa đại diện drain/điểm commit | Kiểm tra in-flight và log; healthcheck không tự drain. |
| Worker ack rồi nhưng DB không có record | Ack được gửi trước commit | Đảo thứ tự ack/commit, thiết kế retry/recovery. |
| Task chạy lặp sau crash | Message retry hoặc client resend | Idempotency key, unique constraint và đối soát side effect. |
| `stop_grace_period: 20s` nhưng vẫn bị kill sau 2s | Lệnh `stop -t 2`/`down -t 2` ghi đè timeout hoặc khác biệt môi trường | Đọc lệnh thực tế, policy runtime và cấu hình Compose. |
| API đang commit thì DB đã dừng | Shutdown dependencies không được điều phối | Xem `depends_on`, thứ tự, thời hạn của service phụ thuộc. |
| Process bị OOM kill không có cleanup | OOM-kill không phải graceful SIGTERM | Kiểm tra memory, batch size và crash recovery. |
| Stop khi container không được tạo | Lỗi build/startup hoặc service không tồn tại | Đọc `config`/`ps -a`; phân biệt shutdown với startup failure. |

### Đo thời gian dừng thế nào?

Trong lab, ghi lại:

- Thời điểm phát `docker compose stop api`.
- Thời điểm log `SIGTERM received: draining active jobs`.
- Thời điểm job in `committed`.
- Thời điểm log `all active jobs finished`.
- Thời điểm lệnh stop trả về.

Khoảng từ signal đến exit phải nằm trong `stop_grace_period` khi mọi việc diễn ra bình thường. Từ những phép đo này, chọn **deadline app** nhỏ hơn **grace Engine**, cộng dự phòng cho việc đóng tài nguyên và độ trễ không dự đoán được. Ở production, nên có metrics về **số in-flight lúc nhận signal, số hoàn tất, số bị hủy, thời gian drain và tỷ lệ restart do timeout/OOM**.

## 16. Bảo vệ dữ liệu bền vững khi thử graceful shutdown

Bài lab dùng named volume `jobs_data`:

~~~bash
docker compose down
docker volume ls --filter "label=com.docker.compose.project=graceful-lab"
docker compose up -d --build --wait api
curl -sS http://127.0.0.1:8080/jobs
~~~

`down` mặc định giữ named volume nên các record đã commit có thể còn khi start project lại. **Không dùng `docker compose down --volumes` để thử graceful shutdown**, vì thao tác này xóa volume và khiến bạn không còn bằng chứng giao dịch đã ghi.

Phân biệt:

| Hành động | Process | Dữ liệu SQLite trong named volume |
| --- | --- | --- |
| `docker compose stop api` | Dừng có tín hiệu và grace period | Các record đã commit vẫn có thể được giữ. |
| `docker compose start api` | Khởi động lại container đã dừng | Gắn lại volume đã có. |
| `docker compose restart api` | Dừng rồi khởi động lại | Không xóa named volume, nhưng tmp state của process mất. |
| `docker compose up -d --force-recreate api` | Có thể thay container | Vẫn gắn volume cũ nếu tên/cấu hình volume không đổi. |
| `docker compose down` | Dừng/xóa container và network project | Named volume thường còn. |
| `docker compose down --volumes` | Dừng/xóa và xóa volume thuộc phạm vi lệnh | **Có thể xóa toàn bộ record đã commit.** |

Dữ liệu bền vững không chỉ phụ thuộc Compose volume; còn phụ thuộc transaction của DB, filesystem, cách flush và backup. Với PostgreSQL/Redis thật, không nên sao chép máy móc mô hình SQLite hoặc cách init quyền của lab.

## 17. Bài tập thực hành

**Bài 1 — Phân biệt cơ chế dừng.** Giải thích `SIGTERM`, `SIGKILL`, `stop_signal`, `stop_grace_period`, `docker compose stop` và `docker compose kill`. Vì sao gọi `kill` không phải phép thử đúng để xác minh graceful shutdown?

**Bài 2 — Dự đoán ngân sách.** App chờ tối đa 15 giây, Docker chờ 20 giây, có task dài 8 giây. Nếu `SIGTERM` tới khi task mới chạy 2 giây, thời gian còn lại khoảng bao nhiêu? Điều gì có thể xảy ra nếu còn thêm 10 giây network timeout?

**Bài 3 — Chạy lab thành công.** Dựng `graceful-lab`, bắt đầu `POST /task?id=good-002&seconds=8`, xác nhận `active_jobs=1` rồi gọi `docker compose stop api`. Theo dõi log và `/jobs` sau start. Hãy chứng minh record đã commit bền vững.

**Bài 4 — Dừng quá gấp.** Bắt đầu một task 12 giây, xác nhận được nhận rồi chạy `docker compose stop -t 2 api`. So kết quả với bài 3. Vì sao container có thể bị `SIGKILL` dù Python có signal handler?

**Bài 5 — Deadline ứng dụng.** Đổi `GRACE_SECONDS` còn 3 giây, giữ Docker grace 20 giây. Lặp lại với task 10 giây. Log nào cho biết app tự kết thúc vì timeout? Trường hợp này khác gì Docker cưỡng bức kill?

**Bài 6 — PID 1 và shell wrapper.** So hai Dockerfile `CMD python app.py` và `CMD ["python", "-u", "app.py"]`. Vì sao dạng exec thường phù hợp hơn? `init: true` hỗ trợ điều gì và không tự xử lý điều gì?

**Bài 7 — Commit và HTTP retry.** Một request đã ghi DB thành công, nhưng client bị reset trước khi nhận HTTP 200. Nếu client retry, điều gì có thể bị lặp? Hãy giải thích vai trò của job ID, unique constraint và idempotency key.

**Bài 8 — Message queue.** Một worker nhận job, commit DB rồi bị kill trước khi ack. Broker có thể làm gì? Vì sao cần ack sau commit, và vì sao vẫn cần deduplication khi message được redeliver?

**Bài 9 — Health vs readiness.** Một service `/health` vẫn trả 200 trong lúc task đang chờ nhưng đã nhận `SIGTERM`. Theo bạn readiness nên chuyển trạng thái lúc nào? Vì sao healthcheck của Docker Compose không tự loại service khỏi mọi load balancer?

**Bài 10 — Nhiều service có dependency.** API phụ thuộc PostgreSQL để commit. Hãy thiết kế thứ tự shutdown và grace period cho API, worker, DB khi chạy `down`. Điều gì xảy ra nếu DB dừng trước khi in-flight của API commit?

**Bài 11 — Long-running batch.** Một tác vụ xử lý file 2 giờ, không thể hoàn thành trong grace period 30 giây. Đề xuất checkpoint, cancel/resume, retry và idempotency để nó có thể dừng an toàn mà không cần grace 2 giờ.

**Bài 12 — Crash recovery.** Phân biệt container tự dừng do `SIGTERM` với OOM-kill. Named volume giúp được gì và **không** giúp được gì? Khi nào cần durable queue hoặc status table thay vì chỉ giữ danh sách tác vụ trong RAM?

**Bài 13 — Chẩn đoán.** Trong log không có `SIGTERM received`, nhưng container bị stop. Hãy kiểm tra stop signal, PID 1, shell wrapper, `init`, timeout CLI và khả năng Docker gửi `SIGKILL` theo thứ tự hợp lý.

**Bài 14 — Đánh giá phát hành.** Viết một checklist tối thiểu cho CI hoặc staging: tạo task in-flight, yêu cầu stop, đo drain time, xác minh commit/rollback, thử timeout ngắn, retry idempotent, kiểm tra restart/volume và không xóa dữ liệu thật.

**Tiêu chí đạt:** bạn hiểu tín hiệu stop và thời hạn, xây dựng được quy trình stop-accept/drain/exit, có cách kiểm tra record đã commit, không nhầm healthcheck với drain, biết xử lý trường hợp bị kill hoặc client retry, phân biệt restart policy với graceful shutdown và không dùng việc xóa volume làm cách khắc phục giao dịch đang dở.

## Ghi nhớ

**Hoàn tất tác vụ khi dừng container cần được thiết kế ở lớp ứng dụng, không chỉ trong `compose.yaml`.** Docker Compose có thể gửi `SIGTERM` và dành `stop_grace_period`, nhưng ứng dụng phải **ngừng nhận việc mới, đếm in-flight, commit hoặc rollback an toàn, đóng tài nguyên và thoát trước deadline**. Hãy để deadline của app ngắn hơn grace của Docker, dùng exec form/`init: true` để tín hiệu đi đúng tiến trình, và thử cả dừng bình thường lẫn timeout cưỡng bức. Với HTTP request hoặc queue worker, vẫn cần idempotency, retry, checkpoint và dữ liệu bền vững: `SIGKILL`, OOM hoặc mất kết nối có thể xảy ra ngoài quy trình dừng an toàn.
