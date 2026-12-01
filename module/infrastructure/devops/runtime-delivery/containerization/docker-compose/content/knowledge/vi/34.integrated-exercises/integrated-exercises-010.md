# Cập nhật image, kiểm tra dữ liệu và diễn tập quay lui có kiểm soát

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Phân biệt **nâng cấp image**, **recreate container**, **restart container**, **chuyển phiên bản cấu hình**, **migration dữ liệu**, **backup**, **restore** và **rollback**. Mỗi thao tác có phạm vi, khả năng quay lui và rủi ro khác nhau.
- Chuẩn bị một đợt nâng cấp Docker Compose có version/digest rõ, mô hình Compose đã kiểm tra, danh sách dữ liệu cần giữ, điều kiện thành công, mốc dừng (go/no-go), phương án fallback và người chịu trách nhiệm.
- Hiểu vì sao một container mới có thể mất nội dung **writable layer** cũ, trong khi named volume phù hợp được giữ khi container được thay thế; nhận biết trường hợp volume khác do đổi project/context/mount target.
- Xây dựng lab nhiều container gồm **ứng dụng Python HTTP + SQLite**, **Nginx reverse proxy** và **named volume** lưu dữ liệu, với các image ứng dụng `v1`, `v2` và `broken` được build cục bộ.
- Dùng `docker compose config`, `images`, `ps`, `logs`, `exec`, `up -d`, healthcheck và các request HTTP để xác định image nào đang chạy và dữ liệu nào vẫn tồn tại.
- Tạo **SQLite online backup** bằng API `sqlite3.Connection.backup()`, sao chép snapshot ra ngoài container trước khi nâng cấp và kiểm tra tính toàn vẹn của bản sao.
- Thực hiện nâng cấp app image `v1 → v2` bằng thay đổi một giá trị `APP_TAG`; kiểm tra endpoint mới, dữ liệu cũ, một thao tác ghi mới và trạng thái healthcheck.
- Cố ý triển khai image `broken` có healthcheck thất bại trong **lab disposable**, rồi quay về `v2` bằng một thay đổi có kiểm soát; không vô tình xóa volume trong quá trình xử lý.
- Diễn tập **rollback image `v2 → v1`** và chứng minh cả dữ liệu tạo từ v1 lẫn dữ liệu tạo khi chạy v2 vẫn được đọc, vì lab **không thay schema database**.
- Giải thích vì sao rollback image **không đồng nghĩa rollback database**; chọn chiến lược migration expand/contract, backward compatibility, data backup và restore khi có thay đổi schema không tương thích.
- Xây dựng runbook cập nhật trên một host, quan sát downtime, health/readiness, upstream DNS, timeout, rollback gates, audit/log retention và những điều không nên tự động hóa bằng `down -v` hay prune.
- Đánh giá bài lab bằng tiêu chí đo được, checklist, tình huống sự cố và câu hỏi tự kiểm tra.

Bài thuộc chương **Thực hành tổng hợp** của module **DEVOPS_DOCKER_COMPOSE**: sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; dựng stack phát triển/kiểm thử tích hợp tái tạo được, xử lý dependencies, secrets, dữ liệu bền vững và sự cố khi chạy.

**Thông điệp quan trọng:** rollback là một **kế hoạch kiểm soát trạng thái ứng dụng và dữ liệu**, không chỉ là đổi tag rồi gọi `docker compose up -d`. Một deployment chỉ được coi là thành công khi image/config đúng, endpoint hoạt động, dữ liệu vẫn nguyên và phương án khôi phục đã được kiểm tra.

> **Phạm vi an toàn:** Tất cả ví dụ thao tác được dành cho **project lab disposable** với dữ liệu giả, host port chỉ bind `127.0.0.1`. Không đưa mã/command lab vào production mà không rà soát security, HA, database backups, migration và quyền thay đổi. Các bước Docker trong bài là hướng dẫn để người học tự thực hành; việc soạn bài không thực thi Docker Engine.

## 1. Phân biệt image, container và dữ liệu khi nâng cấp

### 1.1. Những thành phần khác vòng đời

```text
Release v1                                     Release v2
┌─────────────────────┐                       ┌─────────────────────┐
│ Image app:v1        │                       │ Image app:v2        │
│ read-only layers    │                       │ read-only layers    │
└────────┬────────────┘                       └───────────┬─────────┘
         │ create                                           │ create
         v                                                  v
┌─────────────────────┐                       ┌─────────────────────┐
│ Container app v1    │  -- replace/recreate ->│ Container app v2    │
│ writable layer #A   │                       │ writable layer #B   │
└─────────┬───────────┘                       └───────────┬─────────┘
          │ mount                                           │ mount
          └──────────────────┐    ┌────────────────────────┘
                             v    v
                       ┌──────────────────┐
                       │ Named volume     │
                       │ notes_data       │
                       │ /data/notes.db   │
                       └──────────────────┘
                             |
                    dữ liệu cần xác minh
```

- **Image**: artifact có layers bất biến theo image ID/digest. Một mutable tag có thể được gán lại image khác; tag string tự nó không bảo đảm provenance.
- **Container**: instance chạy từ một image và cấu hình runtime. Khi `up` cần thay container do image/config khác, writable layer cũ có thể bị mất lúc container cũ được gỡ.
- **Named volume**: storage Docker-managed, ngoài writable layer của container, có thể được gắn vào container v1 rồi v2 nếu project/volume name/mount target vẫn đúng.
- **Bind mount**: dữ liệu ở host path/daemon filesystem; vòng đời không gắn trực tiếp với container, nhưng sai source/path hoặc quyền có thể khiến app thấy dữ liệu khác.
- **Database schema và data content**: thay image có thể đồng thời thay hành vi đọc/ghi hoặc chạy migration, nên volume còn nguyên **không bảo đảm app v1 đọc được dữ liệu đã bị v2 thay đổi**.

### 1.2. Các lệnh thường bị nhầm

| Lệnh/tác động | Container | Image | Named volume dữ liệu |
| --- | --- | --- | --- |
| `docker compose restart app` | Restart **container hiện có**, không áp dụng cấu hình/image mới chỉ vì YAML đổi. | Không tự pull/rebuild. | Tiếp tục mount như cũ. |
| `docker compose up -d app` | Reconcile/recreate nếu cấu hình hoặc image thay đổi được Compose phát hiện. | Dùng image theo model và pull/build policy. | Giữ volume hiện có nếu mapping không đổi. |
| `docker compose up -d --force-recreate app` | Buộc thay container dù cấu hình có thể không đổi. | Không đồng nghĩa build/pull image mới. | Giữ named volume nếu mapping nhất quán. |
| `docker compose pull app` | Chưa thay container chạy. | Tải/cập nhật image theo source/tag. | Không đụng data volume trực tiếp. |
| `docker compose build app` | Chưa thay container chạy. | Build image theo `build` nếu service khai báo. | Không đụng data volume trực tiếp. |
| `docker compose down` | Dừng/gỡ service containers và networks thuộc phạm vi. | Image vẫn còn mặc định. | Giữ named volumes mặc định. |
| `docker compose down -v` | Gỡ container/network và xóa volumes theo phạm vi CLI. | Image vẫn còn trừ tùy chọn khác. | **Có thể xóa named volume và anonymous volumes; nguy cơ mất data.** |
| `docker compose down --rmi all` | Dừng/gỡ containers. | Cố gỡ images của services theo phạm vi/refs. | Không tự xóa named volumes nếu không có `-v`; ảnh hưởng rollback images. |

**Không sử dụng** `down -v`, `volume prune` hay `system prune --volumes` như cách “sửa nâng cấp thất bại”. Chúng có thể xóa nguồn dữ liệu đang cần khôi phục.

### 1.3. Vì sao phải quản lý image bằng version hoặc digest?

Nếu image là `example/app:latest`:

- Tag có thể trỏ sang image khác sau một lượt pull.
- Mọi người có thể gọi cùng tên tag nhưng chạy các image IDs khác nhau.
- Không đủ cơ sở để tái tạo bản release trước khi cần rollback.
- Khi registry offline hoặc tag bị ghi đè, rollback có thể không thực hiện được.

Trong lab, dùng các tag cục bộ **rõ ràng** `compose-rollout-lab/app:v1` và `:v2` để quan sát. Trong production nên lưu cả **image digest**, source commit, SBOM/signature nếu policy áp dụng, và artifact retention. Không rely vào việc registry vẫn giữ một mutable tag như lời bảo đảm rollback.

## 2. Điều kiện nâng cấp có kiểm soát

### 2.1. Năm nhóm bằng chứng trước khi đổi image

| Nhóm | Câu hỏi bắt buộc | Bằng chứng có thể ghi |
| --- | --- | --- |
| **Phạm vi** | Đang ở Docker context và project nào? Bộ `-f`/profiles/env nào đang thực thi? | `docker context show`, `docker compose config`, service list, release manifest. |
| **Artifact** | Image mới đã build/pull, scan và có identity không? Image cũ còn để rollback không? | Image tag/digest, build provenance, ``docker image inspect`. |
| **Dữ liệu** | App ghi chính xác path nào; đây là named volume, bind mount hay writable layer? Đã backup/restore test chưa? | `docker inspect .Mounts`, app DB queries, backup artifact. |
| **Readiness/traffic** | Healthcheck có thực sự kiểm tra app? Reverse proxy có reconnect khi IP container đổi không? | `ps`, `logs`, HTTP smoke tests, error metrics. |
| **Rollback** | Khi nào dừng rollout, quay lại tag nào, schema có backward-compatible không? | Định nghĩa ngưỡng go/no-go, playbook, người duyệt, RPO/RTO. |

### 2.2. RTO, RPO và “rollback đủ tốt”

- **RTO (Recovery Time Objective)**: khoảng thời gian gián đoạn tối đa được chấp nhận trước khi phục hồi dịch vụ. Một host duy nhất thường có downtime khi app container được recreate.
- **RPO (Recovery Point Objective)**: lượng dữ liệu (đo theo thời gian) có thể mất tối đa khi phải restore từ backup. Rollback **chỉ image** mà không sửa DB thì khác hoàn toàn restore DB về snapshot cũ.
- **Smoke tests**: bộ test ngắn xác nhận health, chức năng quan trọng, dữ liệu cũ/new và security/network boundary.
- **Go/no-go gate**: tiêu chí quyết định giữ phiên bản mới hay rollback, không dựa vào cảm giác “container đang Up”.

Ví dụ lab đặt tiêu chí:

1. `GET /healthz` trả 200.
2. `GET /version` trả đúng `v1` hoặc `v2` mong đợi.
3. `GET /notes/note-001` vẫn trả nội dung đã tạo trước deploy.
4. `GET /features/summary` chỉ có khi chạy `v2`.
5. Một ghi mới bằng `PUT` rồi đọc lại phải chính xác.
6. Docker `app` có `healthy` và proxy trả lời HTTP từ host loopback.
7. Không có `down -v`, không đổi tên volume hoặc project.

### 2.3. Vì sao ưu tiên “expand/contract” cho thay đổi database?

Nếu image v2 chạy migration:

```text
ALTER TABLE notes DROP COLUMN message;
```

thì image v1 có thể lỗi khi đọc `message`. Đổi image ngược lại **không tự phục hồi column hoặc data đã xóa**.

Chiến lược ít rủi ro hơn khi cần thay schema thường là:

1. **Expand**: bổ sung schema mới còn tương thích ứng dụng cũ.
2. Deploy app code hiểu cả schema mới/cũ, có dual-read/write hay backfill theo kế hoạch.
3. Quan sát và kiểm tra dữ liệu/khả năng rollback.
4. **Contract**: chỉ loại schema cũ khi đã qua cửa sổ rollback và có kế hoạch migration/restore.

Lab dưới đây **cố ý giữ cùng schema ở v1/v2**. Điều đó cho phép diễn tập quay lui image mà không đòi rollback database. Phần cuối bài sẽ phân tích trường hợp không thể quay lại đơn giản.

## 3. Kiến trúc lab nhiều container

```text
                     Host browser / curl
                          127.0.0.1:18080
                                  |
                                  v
                    +-------------------------+
                    | Nginx reverse proxy     |
                    | compose service: proxy  |
                    | port 80 internal        |
                    +------------+------------+
                                 |
                            app_net / DNS
                                 |
                       http://app:8080
                                 |
                    +------------v------------+
                    | Python HTTP app         |
                    | image :v1 / :v2 / broken|
                    | port 8080 internal      |
                    | /healthz, /notes, ...   |
                    +------------+------------+
                                 |
                         /data/notes.db
                                 |
                    +------------v------------+
                    | Named volume notes_data |
                    | persistent across       |
                    | app container recreate  |
                    +-------------------------+

Backup path:
  SQLite online backup API -> /tmp/notes-backup.db trong container
        -> docker compose cp -> ./backups/notes-backup.db trên host
```

**Lý do chọn SQLite trong bài:**

- Có sẵn trong thư viện chuẩn Python; không phụ thuộc package driver từ PyPI hoặc database server thứ ba.
- Có thể chủ động tạo một bản ghi, kiểm tra truy vấn và dùng `sqlite3.Connection.backup()` để tạo snapshot nhất quán của file DB theo semantics SQLite.
- Dễ chứng minh ranh giới **container writable layer vs named volume**.
- Hai Compose services khác nhau (Nginx proxy và app) vẫn thực hành network, dependencies và healthcheck.

**Giới hạn quan trọng:** SQLite không tự thay thế PostgreSQL/Redis production, clustering hay bài tập migration đa hệ. SQLite file trên một Docker named volume có thể phù hợp lab/một tiến trình đơn giản; không scale nhiều writers vào cùng DB file hoặc đặt trên filesystem network không được SQLite hỗ trợ. Trong production, dùng quy trình backup/restore/replication và migration đúng **loại database thực tế**.

### 3.1. Cấu trúc repository thực hành

```text
compose-rollout-lab/
├── compose.yaml
├── deploy.env
├── Dockerfile
├── app.py
├── nginx/
│   └── default.conf
└── backups/             # tạo khi backup, KHÔNG commit dữ liệu thực
    └── notes-backup.db
```

Mỗi tệp được cung cấp trọn vẹn ngay dưới đây. Lab dùng POSIX Bash cho các lệnh minh họa; trên Windows PowerShell chỉ cần điều chỉnh cách tạo thư mục/sửa file và các dấu nháy theo shell. **Các đường dẫn bên trong Linux container không đổi khi host là Windows**.

### 3.2. File `Dockerfile` — image ứng dụng có version baked-in

```dockerfile
FROM python:3.13-alpine

ARG APP_VERSION=v1
ENV APP_VERSION=${APP_VERSION}

WORKDIR /opt/app
COPY app.py /opt/app/app.py

# Demo: chạy ứng dụng không đặc quyền, cấp quyền đúng /data.
RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup app \
    && mkdir -p /data \
    && chown 10001:10001 /data

USER 10001:10001
EXPOSE 8080
CMD ["python", "-u", "/opt/app/app.py"]
```

Giải thích:

- Cùng `app.py` nhưng `ARG APP_VERSION` khác tạo **hai image artifacts khác nhau**, mỗi image đóng gói version riêng thành environment trong image.
- `APP_VERSION` không được lấy trực tiếp từ Compose environment service khi chạy. Thay `APP_TAG` trong deployment chỉ chọn image **đã được build**.
- `python:3.13-alpine` là base image theo major/minor thuận tiện cho lab, vẫn có thể dịch chuyển theo tag. Production nên pin digest/version đã xác minh.
- Image tạo `/data` thuộc UID/GID `10001` để non-root app có quyền với thư mục dữ liệu; với named volume mới và Docker backend thông thường, ownership của thư mục mount được khởi tạo theo Docker volume semantics. Nếu backend/volume driver khác, kiểm tra quyền thay vì `chmod 777`.
- `CMD` chạy Python làm process chính; ứng dụng bên dưới sẽ xử lý SIGTERM để dừng gọn trong giới hạn thời gian.
- Không đưa file DB, secret, backup hoặc host path vào image layers.

### 3.3. File `app.py` — API thao tác dữ liệu có chủ đích

```python
import json
import os
import re
import signal
import sqlite3
import threading
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

VERSION = os.environ.get("APP_VERSION", "v1")
DB_FILE = "/data/notes.db"
ID_PATTERN = re.compile(r"[a-z0-9-]{1,40}")


def connect():
    return sqlite3.connect(DB_FILE, timeout=5)


def initialize_database():
    with closing(connect()) as conn:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS notes (
                    id TEXT PRIMARY KEY,
                    message TEXT NOT NULL
                )
            """)


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data):
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def key_from_path(self):
        path = urlsplit(self.path).path
        if not path.startswith("/notes/"):
            return None
        key = path[len("/notes/"):]
        if not ID_PATTERN.fullmatch(key):
            return None
        return key

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/version":
            return self.reply(200, {"version": VERSION})

        if path == "/healthz":
            if VERSION == "broken":
                return self.reply(503, {"status": "unhealthy-demo"})
            try:
                with closing(connect()) as conn:
                    conn.execute("SELECT 1").fetchone()
                return self.reply(200, {"status": "ok"})
            except sqlite3.Error:
                return self.reply(503, {"status": "db-unavailable"})

        if path == "/features/summary":
            if VERSION != "v2":
                return self.reply(404, {"error": "not-available"})
            try:
                with closing(connect()) as conn:
                    count = conn.execute(
                        "SELECT COUNT(*) FROM notes"
                    ).fetchone()[0]
                return self.reply(200, {"count": count})
            except sqlite3.Error:
                return self.reply(503, {"error": "db-unavailable"})

        key = self.key_from_path()
        if key is None:
            return self.reply(404, {"error": "not-found"})

        try:
            with closing(connect()) as conn:
                row = conn.execute(
                    "SELECT message FROM notes WHERE id = ?", (key,)
                ).fetchone()
            if row is None:
                return self.reply(404, {"error": "note-not-found"})
            return self.reply(200, {"id": key, "message": row[0]})
        except sqlite3.Error:
            return self.reply(503, {"error": "db-unavailable"})

    def do_PUT(self):
        key = self.key_from_path()
        if key is None:
            return self.reply(404, {"error": "not-found"})

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.reply(400, {"error": "bad-content-length"})

        if not (0 < length <= 4096):
            return self.reply(413, {"error": "invalid-body-size"})

        try:
            body = json.loads(self.rfile.read(length))
            message = body["message"]
            if not isinstance(message, str) or len(message) > 200:
                raise ValueError("bad-message")
        except (ValueError, KeyError, TypeError, UnicodeDecodeError):
            return self.reply(400, {"error": "invalid-json"})

        try:
            with closing(connect()) as conn:
                with conn:
                    conn.execute(
                        """
                        INSERT INTO notes (id, message)
                        VALUES (?, ?)
                        ON CONFLICT(id) DO UPDATE
                        SET message = excluded.message
                        """,
                        (key, message),
                    )
            return self.reply(200, {"id": key, "message": message})
        except sqlite3.Error:
            return self.reply(503, {"error": "db-unavailable"})


if __name__ == "__main__":
    initialize_database()
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)

    def graceful_stop(signum, frame):
        # shutdown() chạy trên thread khác để không deadlock.
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, graceful_stop)
    signal.signal(signal.SIGINT, graceful_stop)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()
```

Đặc điểm có chủ đích:

- `PUT /notes/{id}` dùng SQL parameters và `ON CONFLICT DO UPDATE`; ghi cùng một ID và message hai lần cho **cùng trạng thái cuối**. Đây là idempotency đơn giản ở phạm vi lab, không thay cơ chế idempotency cho hệ thống thanh toán.
- `GET /notes/{id}` đọc dữ liệu từ **SQLite file `/data/notes.db`**.
- `GET /version` cho biết version thực **bên trong image đang chạy**, tránh chỉ tin tag trong YAML.
- `GET /features/summary` tồn tại **chỉ trên v2** và đọc cùng DB schema. Đây là thay đổi tính năng backward-compatible để kiểm tra cả nâng cấp và quay lui.
- `GET /healthz` kiểm tra khả năng query SQLite, riêng `APP_VERSION=broken` cố ý trả HTTP 503 để diễn tập failure gate mà **không sửa schema hay xóa dữ liệu**.
- `initialize_database()` dùng `CREATE TABLE IF NOT EXISTS` để hai phiên bản app khởi tạo an toàn khi DB chưa có, **không** thực thi migration phá tương thích.
- App lắng nghe `0.0.0.0:8080` **bên trong container** để Nginx container khác kết nối qua Docker network; app không publish host port.
- Có giới hạn kích thước request và định dạng ID để lab dễ kiểm chứng; mã HTTP mẫu chưa có auth, rate limiting, TLS end-to-end hoặc đầy đủ hardening production.
- Handler bắt các lỗi SQLite thường gặp nhưng không thay observability/exception handling hoàn chỉnh. Khi không có DB permission, app có thể fail startup — đó là lỗi nên điều tra, không sửa bằng root/privileged một cách mù quáng.

### 3.4. File `nginx/default.conf` — proxy có thể resolve lại app sau recreate

```nginx
server {
    listen 80;
    server_name _;

    # Docker embedded DNS trong user-defined bridge network.
    resolver 127.0.0.11 valid=5s ipv6=off;

    location / {
        # Giá trị upstream dạng biến giúp Nginx resolve lại app.
        set $backend_url http://app:8080;
        proxy_pass $backend_url;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Tại sao không chỉ viết một `proxy_pass http://app:8080;` rồi quên DNS? Trong một số cấu hình Nginx, hostname upstream được resolve lúc start/reload; khi `app` bị recreate, **IP container có thể đổi** và upstream tĩnh có thể giữ IP cũ, gây 502. Trong lab dùng Docker DNS `127.0.0.11` với upstream dạng biến và `resolver ... valid=5s` để có khả năng resolve lại.

**Không giả định một kỹ thuật Nginx sẽ hoạt động y hệt với mọi phiên bản/router/proxy**. Hãy kiểm tra 502, logs và sau upgrade/rollback xem proxy có kết nối lại backend đúng tên service. Với Traefik/Caddy hoặc một Nginx config khác, phương thức service discovery có thể khác. DNS name của Compose ổn định theo service, còn container IP **không** phải contract ổn định.

### 3.5. File `deploy.env` — chọn version đang muốn chạy

Ban đầu:

```dotenv
APP_TAG=v1
```

File này là **deployment control input**, không chứa secret. Các bước sau sẽ thay đúng một dòng thành `APP_TAG=v2`, `APP_TAG=broken` hoặc `APP_TAG=v1`. Luôn gọi `docker compose --env-file deploy.env ...` nhất quán để Compose lấy cùng version qua các lệnh.

Nếu host shell đã có biến `APP_TAG` được export, nó có thể **ghi đè** giá trị từ env file theo precedence. Trước mỗi lần nâng cấp, kiểm tra `config --images`/`config` và gỡ biến host nếu có; đừng giả định chỉ cần mở file `deploy.env` là đủ.

### 3.6. File `compose.yaml`

```yaml
name: compose-rollout-lab

services:
  app:
    image: "compose-rollout-lab/app:${APP_TAG:-v1}"
    # Chỉ dùng image build cục bộ; lỗi rõ nếu tag chưa tồn tại.
    pull_policy: never
    restart: unless-stopped
    stop_grace_period: 15s
    volumes:
      - type: volume
        source: notes_data
        target: /data
    networks:
      - app_net
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2).read()"
      interval: 5s
      timeout: 3s
      start_period: 5s
      retries: 6

  proxy:
    image: nginx:stable-alpine
    depends_on:
      app:
        condition: service_healthy
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - type: bind
        source: ./nginx
        target: /etc/nginx/conf.d
        read_only: true
        bind:
          create_host_path: false
    networks:
      - app_net
    restart: unless-stopped

networks:
  app_net:

volumes:
  notes_data:
```

Điểm cần nhớ:

1. `image` dùng Compose interpolation `${APP_TAG:-v1}` từ `deploy.env`. Không có `build` bên trong service `app`, nên một lượt `up` **không tự build image mới**; người học phải build tag trước.
2. `pull_policy: never` (Compose V2 hỗ trợ) yêu cầu dùng image đã có trên daemon, không âm thầm pull một repository trùng tên trên registry. Nếu Compose plugin quá cũ không hiểu field này, cập nhật Compose hoặc điều chỉnh theo CLI docs trước khi làm bài.
3. `notes_data:/data` giữ SQLite DB qua việc thay **container app**, khi dùng cùng project/context, volume name và target. Không mount dữ liệu ứng dụng vào writable layer.
4. `proxy` chỉ publish cổng **host loopback `127.0.0.1:18080`**. `app` không có `ports`, hai containers liên lạc qua `app_net` và `app:8080`.
5. `depends_on: condition: service_healthy` chờ app healthy khi **khởi động phụ thuộc theo Compose**, nhưng không tự vận hành runtime failover/reconnect nếu app unhealthy sau đó.
6. Healthcheck dùng `python -c` bên trong **app image**, không dựa vào `curl` trong image; endpoint HTTP `/healthz` trả 503 cho image `broken`.
7. `stop_grace_period: 15s` cho app thời gian xử lý SIGTERM trước khi runtime buộc dừng. Đây không phải lời hứa không mất request hoặc zero downtime.
8. `nginx` bind mount config directory chỉ đọc, không cần host-mounted app source; muốn đổi hành vi ứng dụng phải rebuild/new image — đúng tinh thần kiểm chứng upgrade.
9. `nginx:stable-alpine` là tag tiện lab, không pin digest. Production phải kiểm soát bản proxy image riêng và kiểm tra CVEs.
10. Không có Docker socket, database credential hay volume external. Lab vẫn cần Docker daemon access theo user permission của host.

## 4. Preflight: xác định đúng Docker host, project và image artifacts

### 4.1. Điều kiện môi trường

Để thực hành:

- Docker Engine hoặc Docker Desktop đang chạy **Linux containers**; Docker Compose plugin hoạt động.
- Có thể pull `python:3.13-alpine` và `nginx:stable-alpine`.
- Có quyền build local image và sử dụng named volume trên daemon dành cho lab.
- Cổng host `127.0.0.1:18080` còn rảnh.
- Host có công cụ `curl` để gửi HTTP và một trình soạn file text. Trên Windows PowerShell dùng `curl.exe` để tránh khác biệt alias; hoặc dùng `Invoke-RestMethod` với method/body phù hợp.
- Không có Compose project khác dùng tên `compose-rollout-lab` trong **cùng Docker daemon**.
- Chuỗi lệnh bên dưới minh họa bằng Bash/POSIX shell. Với PowerShell, viết command trên một dòng và điều chỉnh `mkdir -p`, quote/file edit; Docker Compose YAML và đường dẫn trong container giữ nguyên.

**Bước chuẩn bị tệp:** tạo đúng `Dockerfile`, `app.py`, `compose.yaml`, `deploy.env` và thư mục `nginx/default.conf` theo mục 3. Đừng copy chỉ một số đoạn rồi chạy `up`; thiếu image hoặc bind source sẽ làm bài lab thất bại không liên quan đến rollback.

### 4.2. Xác minh daemon và tránh nhầm production

Trong thư mục `compose-rollout-lab`:

```bash
docker context show
docker version
docker compose version
docker compose --env-file deploy.env config --quiet
docker compose --env-file deploy.env config --services
docker compose --env-file deploy.env config --images
docker compose --env-file deploy.env config
```

Kỳ vọng:

- Project được đặt tên `compose-rollout-lab`.
- Service names `app` và `proxy`; app image là `compose-rollout-lab/app:v1`.
- `app` dùng named volume `notes_data` gắn vào `/data`.
- Chỉ `proxy` có mapping `127.0.0.1:18080:80`.
- `proxy` và `app` cùng network `app_net`.
- `healthcheck` của app gọi HTTP trên container loopback `127.0.0.1:8080`.
- Không có host bind cho `/data`, không có `privileged`, không có Docker socket.

`config --quiet` kiểm tra mô hình **tĩnh**, không chứng minh image đã được build, volume có quyền, app healthy hoặc test HTTP chạy. **Nếu Docker context trỏ nhầm host hoặc config ports/projects khác kỳ vọng, dừng ngay**.

### 4.3. Kiểm tra sự tồn tại của image trước khi up

Trước khi build, image local có thể chưa tồn tại:

```bash
docker image ls compose-rollout-lab/app
```

Do `pull_policy: never`, nếu chạy `up` trước khi build image `:v1`, Compose báo image không tìm thấy trên daemon. Đây là **fail-fast có chủ đích**, không phải lỗi phụ thuộc mạng. Nếu host dùng remote context, build cũng sẽ thực hiện qua daemon/builder tương ứng; giữ nhất quán context ở mọi bước.

### 4.4. Build hai image thật, giữ v1 làm fallback

Từ thư mục chứa Dockerfile:

```bash
docker build \
  --file Dockerfile \
  --build-arg APP_VERSION=v1 \
  --tag compose-rollout-lab/app:v1 \
  .

docker build \
  --file Dockerfile \
  --build-arg APP_VERSION=v2 \
  --tag compose-rollout-lab/app:v2 \
  .
```

Quan sát:

```bash
docker image ls compose-rollout-lab/app

docker image inspect \
  compose-rollout-lab/app:v1 \
  --format '{{.Id}} {{index .Config.Env 0}}'

docker image inspect \
  compose-rollout-lab/app:v2 \
  --format '{{.Id}}'
```

Lệnh inspect image đầu **không bảo đảm phần tử `.Config.Env[0]` là `APP_VERSION`**, vì base image có thể định nghĩa nhiều env vars theo thứ tự khác. Vì vậy để kiểm chứng version, nên đọc toàn bộ `.Config.Env` hoặc chạy một container ngắn:

```bash
docker run --rm \
  --entrypoint python \
  compose-rollout-lab/app:v1 \
  -c 'import os; print(os.environ.get("APP_VERSION"))'

docker run --rm \
  --entrypoint python \
  compose-rollout-lab/app:v2 \
  -c 'import os; print(os.environ.get("APP_VERSION"))'
```

Kỳ vọng in `v1` và `v2`. Hai image có thể dùng chung nhiều filesystem layers nhưng final image IDs khác nhau do baked environment. Đối với production, lưu digest/provenance của mỗi image thay vì chỉ dựa vào local tag.

### 4.5. Bảo đảm tag v1 không bị ghi đè

Không dùng:

```bash
docker build -t compose-rollout-lab/app:v1 \
  --build-arg APP_VERSION=v2 .
```

nếu mục tiêu là giữ v1 làm rollback image — lệnh này gán tag `:v1` sang một artifact chứa `APP_VERSION=v2`, khiến tên tag không còn phản ánh version mong muốn.

Đối chiếu build arguments, image ID và `GET /version`; production nên có chính sách tag immutability/signature để bảo đảm release provenance.

## 5. Tạo baseline v1 và dữ liệu mốc có thể kiểm chứng

### 5.1. Chạy stack v1

Xác nhận `deploy.env` đang có:

```dotenv
APP_TAG=v1
```

Sau đó:

```bash
docker compose --env-file deploy.env up -d

docker compose --env-file deploy.env ps
docker compose --env-file deploy.env logs --tail=80 app
docker compose --env-file deploy.env logs --tail=80 proxy
```

Kỳ vọng Compose tạo container app từ `compose-rollout-lab/app:v1`, tạo named volume `compose-rollout-lab_notes_data` theo naming thông thường, và Nginx chỉ chạy khi `app` healthy theo `depends_on`. Tên volume thực có thể khác nếu user đổi project name, dùng custom `name` hoặc Docker Compose version khác; lấy tên thực từ `docker compose volumes` thay vì hardcode.

**Nếu `up` trả thành công nhưng host HTTP chưa trả lời ngay**, chờ healthcheck/readiness rồi thử lại; `up -d` tự nó không bảo đảm request end-to-end sẽ thành công tại thời điểm lệnh kết thúc. Các Compose plugin mới hỗ trợ `up --wait` để chờ containers running/healthy, nhưng vẫn phải test ứng dụng.

### 5.2. Kiểm tra phiên bản thực tế qua reverse proxy

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:18080/healthz

curl --fail --silent --show-error \
  http://127.0.0.1:18080/version
```

Kỳ vọng JSON gần như:

```json
{"status": "ok"}
```

và:

```json
{"version": "v1"}
```

Kiểm tra health **khác** kiểm tra version: một image `v2` vẫn có thể healthy nhưng sai release đã duyệt. Cần cả hai.

Trên PowerShell:

```powershell
curl.exe --fail --silent --show-error http://127.0.0.1:18080/healthz
curl.exe --fail --silent --show-error http://127.0.0.1:18080/version
```

### 5.3. Tạo note trước khi nâng cấp

```bash
curl --fail --silent --show-error \
  --request PUT \
  --header 'Content-Type: application/json' \
  --data '{"message":"du-lieu-tao-o-v1"}' \
  http://127.0.0.1:18080/notes/note-001

curl --fail --silent --show-error \
  http://127.0.0.1:18080/notes/note-001
```

Kỳ vọng:

```json
{"id": "note-001", "message": "du-lieu-tao-o-v1"}
```

**Bằng chứng baseline nên lưu:** ID `note-001`, message chính xác, time, app image ID, container ID, volume name/mount target, HTTP status và image version. Đừng chỉ dựa vào “đã thử thấy trang mở”.

Ghi thêm note thứ hai nếu muốn:

```bash
curl --fail --silent --show-error \
  --request PUT \
  --header 'Content-Type: application/json' \
  --data '{"message":"ban-ghi-thu-hai"}' \
  http://127.0.0.1:18080/notes/note-002
```

Khi tới v2, endpoint summary sẽ trả `count` bằng số note khác nhau theo key (thông thường 2 trong lab mới). Nếu volume từng được dùng trước đó, count có thể lớn hơn; **đừng xem đó là lỗi v2 khi chưa xem dữ liệu hiện có**.

### 5.4. Kiểm tra feature v2 chưa có trên v1

```bash
curl --silent --show-error --include \
  http://127.0.0.1:18080/features/summary
```

Kỳ vọng HTTP 404 và JSON `{"error":"not-available"}`. Đây là **tín hiệu kiểm chứng rollback** sau này: khi quay lại v1, feature v2 biến mất nhưng dữ liệu phải còn.

Không thêm `--fail` vào lệnh đang **cố ý kiểm tra HTTP 404**, vì khi đó curl sẽ trả exit code khác 0 và có thể bỏ qua output trong scripts.

### 5.5. Xem mount thật để biết dữ liệu nằm đâu

```bash
docker compose --env-file deploy.env ps -a

docker compose --env-file deploy.env volumes

app_id="$(docker compose --env-file deploy.env ps -q app)"

docker inspect \
  --format '{{range .Mounts}}{{printf "%s %s -> %s RW=%t\n" .Type .Source .Destination .RW}}{{end}}' \
  "$app_id"
```

Kỳ vọng mount có:

```text
Type=volume  Destination=/data  RW=true
```

Cú pháp inspect ở trên in theo dạng `volume <source> -> /data RW=true`, **không in chữ `Type=`**; dòng text kỳ vọng chỉ mô tả giá trị. `Source` là đường dẫn hoặc thông tin storage của Docker daemon, không phải thư mục `./data` trên host.

Đối chiếu file SQLite trong container:

```bash
docker compose --env-file deploy.env exec -T app \
  python -c "import os; print(os.path.exists('/data/notes.db'))"
```

Kỳ vọng `True`. Tuy nhiên tồn tại file **không chứng minh dữ liệu đúng**; phải đọc note bằng API và kiểm tra DB integrity.

### 5.6. Kiểm tra tính toàn vẹn SQLite ở v1

```bash
docker compose --env-file deploy.env exec -T app \
  python -c "import sqlite3; c=sqlite3.connect('/data/notes.db'); print(c.execute('PRAGMA integrity_check').fetchone()[0]); print(c.execute('SELECT id,message FROM notes ORDER BY id').fetchall()); c.close()"
```

Kỳ vọng `ok`, sau đó các cặp `id/message`. `PRAGMA integrity_check` kiểm tra cấu trúc DB theo SQLite, **không** thay kiểm thử business semantics, backup consistency hay xác thực số bản ghi kỳ vọng. Trong production, nên thực hiện trên snapshot/replica nếu truy vấn kiểm tra nặng có thể ảnh hưởng tải.

## 6. Tạo backup dữ liệu **trước** khi nâng cấp

### 6.1. Vì sao không copy thẳng file SQLite đang được ghi?

Một lệnh như:

```bash
# KHÔNG coi là backup nhất quán nếu DB đang được ghi.
docker compose cp app:/data/notes.db ./backups/notes.db
```

có thể copy giữa lúc SQLite transaction đang thay đổi file; tùy journal/WAL mode, kết quả không nhất quán hoặc thiếu sidecar files. SQLite cung cấp **online backup API** để tạo snapshot hợp lệ khi source DB đang mở, nên lab dùng nó.

Với PostgreSQL, cần `pg_dump`/`pg_basebackup` hoặc backup/snapshot nhất quán theo PostgreSQL; với Redis, đánh giá RDB/AOF. **Không áp dụng `sqlite3.Connection.backup()` cho loại database khác**.

### 6.2. Tạo snapshot bên trong app container bằng SQLite API

Trong lab khi app v1 đang healthy:

```bash
docker compose --env-file deploy.env exec -T app \
  python -c "import sqlite3; src=sqlite3.connect('/data/notes.db'); dst=sqlite3.connect('/tmp/notes-backup.db'); src.backup(dst); print(dst.execute('PRAGMA integrity_check').fetchone()[0]); dst.close(); src.close()"
```

Kỳ vọng:

```text
ok
```

Đoạn trên dùng API `backup` của SQLite để tạo snapshot vào `/tmp/notes-backup.db`. Bản sao này **hiện vẫn nằm trong writable layer của app container** — khi app bị recreate, file `/tmp` này có thể mất. **Phải copy ra ngoài container trước khi nâng cấp**.

Trong một quy trình thực, đặt backup destination khác filesystem với DB source nếu có thể, kiểm tra dung lượng/ACL và mã hóa dữ liệu nhạy cảm. Lab chỉ có dữ liệu ASCII giả.

### 6.3. Sao chép snapshot ra thư mục backup của host

Trên Bash:

```bash
mkdir -p backups

docker compose --env-file deploy.env \
  cp app:/tmp/notes-backup.db ./backups/notes-backup.db
```

Trên PowerShell:

```powershell
New-Item -ItemType Directory -Path backups -Force | Out-Null
docker compose --env-file deploy.env cp app:/tmp/notes-backup.db ./backups/notes-backup.db
```

Bây giờ bản sao nằm **ngoài container**, tại `./backups/notes-backup.db` trên máy/đường dẫn nơi Docker Compose client ghi file. Với remote deployment, phải xác định vị trí lưu thực tế, quyền truy cập và khả năng lấy backup ra khỏi host để phục hồi khi cả host mất.

`docker compose cp` hỗ trợ sao chép giữa container service và local filesystem; **đừng nhầm với `docker compose run --rm`**, nơi one-off container có vòng đời riêng.

### 6.4. Kiểm tra snapshot thực sự chứa dữ liệu

Nếu host có `python3` hỗ trợ SQLite, từ repository root:

```bash
python3 -c "import sqlite3; c=sqlite3.connect('file:./backups/notes-backup.db?mode=ro', uri=True); print('integrity:', c.execute('PRAGMA integrity_check').fetchone()[0]); print('notes:', c.execute('SELECT id,message FROM notes ORDER BY id').fetchall()); c.close()"
```

Kỳ vọng:

- `integrity: ok`.
- Có `note-001` và message `du-lieu-tao-o-v1` (cùng các note thêm vào).
- File backup tồn tại trên host với kích thước khác 0.

Nếu host không có Python, có thể kiểm chứng bằng một container helper theo quy trình bind mount backup read-only riêng, nhưng **không cần đưa backup file trở lại volume đang chạy**. Với production, backup test nên bao gồm **restore vào môi trường tách biệt** và app-level validation, không chỉ có file trên đĩa.

### 6.5. Phân biệt backup và checkpoint rollout

| Bằng chứng | Dùng để làm gì? | Đủ để phục hồi không? |
| --- | --- | --- |
| `PRAGMA integrity_check=ok` trong DB live. | Kiểm tra cấu trúc DB hiện tại. | Không; DB có thể bị xóa/ghi sai sau đó. |
| `./backups/notes-backup.db` nằm ngoài container. | Cung cấp dữ liệu snapshot để restore. | Chưa; cần kiểm tra thực sự đọc và có kế hoạch restore. |
| `GET /notes/note-001` trả đúng value. | Chứng minh logic app đọc data hiện tại. | Không; đây là smoke test. |
| Image ID/tag v1 được lưu. | Tái triển khai app cũ. | Không nếu schema/data đã phá tương thích. |
| Compose config + image ID + backup + restore test. | Gói bằng chứng cho rollback/DR. | Gần đầy đủ hơn nhưng vẫn cần môi trường, credentials, networking và quyền. |

**Tuyệt đối không commit database backup, credentials, access tokens hoặc certificate keys của hệ thật vào Git**. Lab chứa dữ liệu giả nhưng vẫn nên đưa `backups/` vào `.gitignore` theo quy trình thực.

## 7. Nâng cấp image v1 → v2 với điều kiện chấp nhận rõ ràng

### 7.1. Trước nâng cấp: “go/no-go gate”

Chỉ tiếp tục nếu **tất cả** điều kiện sau đạt:

- [ ] Đang ở Docker context lab, project name `compose-rollout-lab`, không ảnh hưởng project khác.
- [ ] `docker image inspect compose-rollout-lab/app:v1` và `:v2` thành công.
- [ ] `GET /version` hiện là `v1`, `GET /healthz` HTTP 200.
- [ ] `GET /notes/note-001` trả đúng `du-lieu-tao-o-v1`.
- [ ] `GET /features/summary` hiện chưa tồn tại (404).
- [ ] `/data/notes.db` thực sự nằm trong named volume, không phải writable layer.
- [ ] Backup snapshot tại `./backups/notes-backup.db` tồn tại, đã kiểm tra `integrity_check` và note mốc.
- [ ] Có cách chuyển `deploy.env` về `APP_TAG=v1` và chạy lại image cũ; v1 image không bị ghi đè.
- [ ] V1/v2 cùng schema, không có migration phá tương thích.
- [ ] Chấp nhận một khoảng gián đoạn ngắn trên một host khi app bị recreate.

**Trên production**, gate này cần cả owner/approval, SLO/SLA, traffic/session impact, secret compatibility, release commit/digest và backup/restore test theo ứng dụng thật. Một lab pass không chứng minh đã sẵn sàng production.

### 7.2. Chỉ đổi một dòng `deploy.env`

Mở `deploy.env` và thay:

```dotenv
APP_TAG=v2
```

Không sửa `compose.yaml`, không đổi volume name, không đổi Docker context, không thêm `down -v` vào quá trình deploy. Nếu có biến `APP_TAG` đã được export trong host shell, bỏ nó hoặc điều chỉnh nhất quán trước khi chạy:

Bash (chỉ nếu biến đã được set từ bước khác):

```bash
unset APP_TAG
```

PowerShell:

```powershell
Remove-Item Env:APP_TAG -ErrorAction SilentlyContinue
```

Sau đó:

```bash
docker compose --env-file deploy.env config --quiet
docker compose --env-file deploy.env config --images
docker compose --env-file deploy.env config
```

**Kỳ vọng:** service `app` dùng `compose-rollout-lab/app:v2`, không đổi `notes_data` hay mount target `/data`; service `proxy` vẫn dùng Nginx image/network/bind source như trước.

Nếu output vẫn là `:v1`, **không tiếp tục up**: xác định giá trị `APP_TAG` từ host env, `--env-file` và nơi lệnh được gọi. Không đoán rằng Compose “cache sai”.

### 7.3. Thực hiện chuyển app image

Trong lab:

```bash
docker compose --env-file deploy.env \
  up -d --no-deps app
```

Giải thích:

- `up` reconcile service `app` với image tag mới trong effective model.
- `--no-deps` tránh tự tạo/reconcile dependencies của service đang target; `app` trong lab không có depends_on, proxy vẫn chạy.
- Compose sẽ thay container `app` khi phát hiện image config đã đổi theo service; **không cần `down` toàn stack**.
- Container IP có thể thay sau recreate; Nginx lab được cấu hình DNS resolver để reconnect theo service name `app`.
- Named volume `notes_data` tiếp tục được gắn vào `/data` nếu project/context/mapping không đổi.

Không diễn giải `up -d` là “zero downtime”. Trong khoảng recreate, một số requests có thể bị chặn, ngắt hoặc trả 502 nếu proxy chưa thấy backend khỏe lại.

### 7.4. Xác nhận container/image đã thực sự thay

```bash
docker compose --env-file deploy.env ps -a
docker compose --env-file deploy.env images

app_id="$(docker compose --env-file deploy.env ps -q app)"

docker inspect \
  --format 'Container={{.Name}} ImageName={{.Config.Image}} ImageID={{.Image}}' \
  "$app_id"

docker compose --env-file deploy.env \
  logs --tail=80 app
```

Một bằng chứng tốt gồm:

- `.Config.Image` chỉ đến `compose-rollout-lab/app:v2`.
- `.Image` là image ID tương ứng artifact v2 đã build.
- Container ID có thể khác container v1.
- Mount `/data` vẫn là named volume phù hợp.
- `Health` chuyển từ `starting` sang `healthy`.
- Logs không có lỗi SQLite permission, database schema hay OOM.

Image tag và image ID **không thay thế** kiểm tra ứng dụng bằng HTTP. Container đang Up có thể vẫn trả lỗi nghiệp vụ.

### 7.5. Chờ healthy rồi kiểm tra endpoint v2

Trên Compose V2 hỗ trợ `--wait`, có thể dùng sau khi thay container:

```bash
docker compose --env-file deploy.env \
  up -d --no-deps --wait --wait-timeout 90 app
```

`--wait` chờ service ở trạng thái running/healthy phù hợp với healthcheck hiện có; khi dùng với `--no-deps` và `app`, nó không tự kiểm tra Nginx proxy path end-to-end. Nếu CLI đang dùng thiếu `--wait`/`--wait-timeout`, theo dõi `docker compose ps` và healthcheck, rồi chạy các HTTP probes thủ công.

Kiểm tra:

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:18080/healthz

curl --fail --silent --show-error \
  http://127.0.0.1:18080/version

curl --fail --silent --show-error \
  http://127.0.0.1:18080/features/summary
```

Kỳ vọng:

```json
{"version": "v2"}
```

và một JSON kiểu:

```json
{"count": 2}
```

Con số `2` chỉ đúng nếu lab mới có chính xác `note-001` và `note-002`, không có note tồn từ lần chạy trước. Nếu volume cũ có nhiều rows, count sẽ khác; xác minh bằng truy vấn thay vì coi con số cố định là tiêu chí duy nhất.

### 7.6. Kiểm tra lại dữ liệu cũ ngay sau upgrade

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:18080/notes/note-001

curl --fail --silent --show-error \
  http://127.0.0.1:18080/notes/note-002
```

Kỳ vọng message `du-lieu-tao-o-v1` và `ban-ghi-thu-hai` vẫn chính xác. Đây là phép thử quan trọng hơn việc Nginx chỉ trả HTTP 200 tại trang root không gắn với DB.

Ghi thêm một note mới khi v2 đang chạy:

```bash
curl --fail --silent --show-error \
  --request PUT \
  --header 'Content-Type: application/json' \
  --data '{"message":"du-lieu-tao-o-v2"}' \
  http://127.0.0.1:18080/notes/note-003

curl --fail --silent --show-error \
  http://127.0.0.1:18080/notes/note-003
```

Kỳ vọng:

```json
{"id": "note-003", "message": "du-lieu-tao-o-v2"}
```

Đây là dữ liệu mới **sau thời điểm backup v1**. Nếu sau này **restore DB từ snapshot v1**, `note-003` có thể mất; nếu chỉ rollback image v2→v1 mà giữ named volume thì `note-003` **vẫn phải tồn tại** vì schema tương thích.

### 7.7. So sánh health, data và mounts sau rollout

```bash
docker compose --env-file deploy.env ps

docker compose --env-file deploy.env \
  exec -T app \
  python -c "import sqlite3; c=sqlite3.connect('/data/notes.db'); print(c.execute('PRAGMA integrity_check').fetchone()[0]); print(c.execute('SELECT id,message FROM notes ORDER BY id').fetchall()); c.close()"
```

Kỳ vọng `integrity_check=ok` và có cả `note-001`/`note-003`.

Nếu DB không tồn tại hoặc `note-001` biến mất, **không tiếp tục các bước ghi thử khác**: kiểm tra Docker context, project name, named volume mapping, logs và backup. Dữ liệu có thể nằm trong **volume cũ vẫn còn** nếu deploy đổi project/volume, chứ chưa chắc đã bị xóa. Không chạy `down -v` để “reset về đúng” khi chưa điều tra.

## 8. Diễn tập một release lỗi mà không đụng dữ liệu thật

Đây là phần **cố ý tạo lỗi**, chỉ dùng trong project disposable đã tạo bằng các tệp ở trên. Mục tiêu là nhìn thấy một deployment không healthy và **đưa service về image đã biết tốt** qua rollback procedure.

### 8.1. Cơ chế lỗi được kiểm soát

Trong `app.py`:

```python
if path == "/healthz":
    if VERSION == "broken":
        return self.reply(503, {"status": "unhealthy-demo"})
```

Build image thứ ba chỉ khác `APP_VERSION=broken`:

```bash
docker build \
  --file Dockerfile \
  --build-arg APP_VERSION=broken \
  --tag compose-rollout-lab/app:broken \
  .
```

Image `broken` vẫn có code và DB schema như v2/v1, không drop bảng, không xóa volume, nhưng `/healthz` trả 503. Healthcheck trong Compose sẽ thất bại vì Python `urllib.request.urlopen` raise `HTTPError` cho HTTP 503, làm command exit nonzero.

**Vì sao chọn lỗi này?** Nó tạo tín hiệu rõ ràng cho go/no-go gate mà không đòi phá dữ liệu hoặc network ngoài lab. Trong hệ thống thực, lỗi có thể là import error, schema mismatch, connection pool leak, permission, image crashloop hoặc certificate failure; cần xác định causal chain trước khi rollback.

### 8.2. Chuẩn bị kế hoạch quay lại v2 trước khi deploy broken

Kiểm tra:

```bash
docker image inspect compose-rollout-lab/app:v2 \
  --format '{{.Id}}'

docker compose --env-file deploy.env ps
```

Đảm bảo `deploy.env` đang là:

```dotenv
APP_TAG=v2
```

Và:

- `GET /version` là `v2`.
- `GET /healthz` trả 200.
- `GET /notes/note-003` có `du-lieu-tao-o-v2`.
- Image v2 có mặt, không bị retag/overwrite.
- Backup trước rollout vẫn được lưu ngoài container.

**Không bắt đầu failure drill** nếu baseline v2 chưa healthy hoặc dữ liệu trước đó chưa được xác nhận.

### 8.3. Đổi sang `broken` trong lab

Sửa đúng một dòng `deploy.env`:

```dotenv
APP_TAG=broken
```

Kiểm tra:

```bash
docker compose --env-file deploy.env config --quiet
docker compose --env-file deploy.env config --images
```

Kỳ vọng image `compose-rollout-lab/app:broken`.

Áp dụng và chờ trong môi trường **chỉ có dữ liệu thử**:

```bash
docker compose --env-file deploy.env \
  up -d --no-deps --wait --wait-timeout 35 app
```

Kỳ vọng **lệnh có thể kết thúc nonzero** do app không healthy trước timeout. Trạng thái cụ thể có thể là `starting` rồi `unhealthy` tùy chu kỳ probe/Compose version. **Không bắt buộc phải thấy exit code giống nhau giữa mọi platform**. Nếu CLI thiếu `--wait`, dùng `up -d --no-deps app` và xem `docker compose ps`/health/logs theo thời gian.

Kiểm tra:

```bash
docker compose --env-file deploy.env ps -a

docker compose --env-file deploy.env \
  logs --tail=80 app

curl --silent --show-error --include \
  http://127.0.0.1:18080/healthz
```

HTTP `503` ở `/healthz` là **dấu hiệu expected failure** trong lab. Nếu proxy đang gặp lỗi DNS tạm thời trong lúc recreate, có thể nhận HTTP 502 trước rồi 503 sau khi backend đã sẵn để xử lý; xem logs và thử lại có giới hạn.

### 8.4. Ghi nhận lỗi đúng cách

Một báo cáo có ích cho operator:

```text
Change: image v2 -> broken (controlled drill)
Context/project: đúng lab
Previous image: compose-rollout-lab/app:v2, image ID recorded
New image: compose-rollout-lab/app:broken
Compose config: passed static validation
Runtime: container running nhưng healthcheck nonzero/unhealthy
External HTTP: /healthz trả 503 hoặc tạm 502 khi backend recreate
Data status: named volume mapping chưa đổi
Decision: NO-GO, rollback về v2
```

**Không xem container Up hoặc HTTP 200 của endpoint khác là đạt** khi healthcheck thất bại. Nhưng cũng không tự động kết luận phải restore database chỉ vì app unhealthy; cần tách nguyên nhân image/config, dependency và data integrity.

### 8.5. Quay về image v2 đã biết tốt

Sửa `deploy.env`:

```dotenv
APP_TAG=v2
```

Kiểm tra `config --images` phải là `compose-rollout-lab/app:v2`, rồi:

```bash
docker compose --env-file deploy.env \
  config --quiet

docker compose --env-file deploy.env \
  up -d --no-deps app

docker compose --env-file deploy.env ps

docker compose --env-file deploy.env \
  logs --tail=80 app
```

Sau khi app healthy, kiểm tra lại:

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:18080/version

curl --fail --silent --show-error \
  http://127.0.0.1:18080/healthz

curl --fail --silent --show-error \
  http://127.0.0.1:18080/notes/note-003
```

Kỳ vọng `version=v2`, `healthz=ok` và note v2 vẫn còn.

**Quy tắc của drill:** khi một release bị đánh giá no-go, rollback **đúng version gần nhất đã được xác minh**; không chạy các lệnh xóa container/volume tràn lan vì nhìn thấy unhealthy. Container `broken` có thể được Compose recreate sang v2, nhưng file trong named volume không bị chủ ý xóa.

### 8.6. Ý nghĩa giới hạn của `--wait`

`docker compose up --wait` là bước quan sát container running/healthy; nó **không**:

- Kiểm tra business-critical read/write nếu health endpoint quá đơn giản.
- Đảm bảo request đang xử lý trước lúc recreate không bị ngắt.
- Kiểm tra TLS, DNS public, network policy hoặc auth ở phía người dùng.
- Tự restore dữ liệu đã bị phiên bản mới sửa sai.
- Tự rollback image khi healthcheck fail.

Một pipeline có thể dựa trên `--wait` để **phát hiện lỗi và kích hoạt runbook**, nhưng không gọi một lệnh chờ health là hệ thống rollback tự động hoàn chỉnh.

## 9. Diễn tập rollback image v2 → v1 trong khi giữ dữ liệu

### 9.1. Mục tiêu đo được

Sau khi đã rollback failure drill về v2, ta còn:

- `note-001` do v1 tạo.
- `note-003` do v2 tạo.
- SQLite schema `notes(id,message)` giống nhau ở v1 và v2.
- Named volume `notes_data` vẫn chứa cả hai bản ghi.

Rollback thành công trong lab phải đạt:

1. `GET /version` trả `v1`.
2. `GET /healthz` trả `ok`.
3. `GET /notes/note-001` trả `du-lieu-tao-o-v1`.
4. `GET /notes/note-003` trả `du-lieu-tao-o-v2`.
5. `GET /features/summary` trở lại 404, vì v1 không có feature.
6. DB `PRAGMA integrity_check` trả `ok`.
7. Dùng **cùng named volume**, không có thao tác `down -v`.

Đây là **image rollback giữ nguyên data sau deploy**, khác thao tác **restore snapshot v1** mà có thể xóa note được ghi khi v2 chạy.

### 9.2. Quay tag về v1

Sửa `deploy.env`:

```dotenv
APP_TAG=v1
```

Chạy:

```bash
docker compose --env-file deploy.env config --quiet
docker compose --env-file deploy.env config --images

docker compose --env-file deploy.env \
  up -d --no-deps app
```

Không dùng `docker compose restart app` vì `restart` **không làm container chuyển image** theo việc edit env file. `up` sẽ reconcile image khác và recreate app container nếu cần.

**Không thêm `--force-recreate` chỉ để làm “chắc ăn”** nếu image/config diff đã đủ kích hoạt recreation; trong production, recreate cưỡng bức có thể tạo downtime không cần thiết. Lab có thể dùng khi muốn thử vòng đời riêng, nhưng không thay hiểu biết về hiệu lực của image/config.

### 9.3. Đọc lại cả hai thế hệ dữ liệu

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:18080/version

curl --fail --silent --show-error \
  http://127.0.0.1:18080/healthz

curl --fail --silent --show-error \
  http://127.0.0.1:18080/notes/note-001

curl --fail --silent --show-error \
  http://127.0.0.1:18080/notes/note-003

curl --silent --show-error --include \
  http://127.0.0.1:18080/features/summary
```

Kỳ vọng:

```text
/version            -> {"version":"v1"}
/healthz            -> {"status":"ok"}
/notes/note-001     -> message="du-lieu-tao-o-v1"
/notes/note-003     -> message="du-lieu-tao-o-v2"
/features/summary   -> HTTP 404
```

Nếu `note-003` biến mất, **không kết luận đó là hệ quả bình thường của rollback image**. Trong thiết kế lab, rollback image không được xóa data. Điều tra Docker context/project/volume, app DB path, mount metadata hoặc hành vi thực tế của code.

### 9.4. So sánh image ID, mount và database

```bash
app_id="$(docker compose --env-file deploy.env ps -q app)"

docker inspect \
  --format 'ImageName={{.Config.Image}} ImageID={{.Image}}' \
  "$app_id"

docker inspect \
  --format '{{range .Mounts}}{{printf "%s -> %s RW=%t\n" .Name .Destination .RW}}{{end}}' \
  "$app_id"

docker compose --env-file deploy.env exec -T app \
  python -c "import sqlite3; c=sqlite3.connect('/data/notes.db'); print('integrity:', c.execute('PRAGMA integrity_check').fetchone()[0]); print('rows:', c.execute('SELECT id,message FROM notes ORDER BY id').fetchall()); c.close()"
```

Kỳ vọng image là v1, mount vẫn trỏ `/data` với `RW=true` và rows bao gồm note cũ/mới.

Đừng so sánh **container ID bằng nhau** giữa hai releases: khi image đổi, container có thể được recreate và ID khác là điều bình thường. So sánh dữ liệu/mount và image identity, không lấy container ID ổn định làm điều kiện thành công.

### 9.5. Kết luận của drill rollback

| Thay đổi | Kết quả kỳ vọng | Điều gì thực sự chứng minh? |
| --- | --- | --- |
| Tag v1 → v2 | `GET /version` thành v2. | Image mới đang chạy, không chỉ file env đã sửa. |
| Named volume giữ nguyên | Note v1 đọc được qua v2. | Dữ liệu trước upgrade tồn tại qua recreate. |
| Ghi note v2 | Note mới được đọc ngay. | Ứng dụng v2 ghi dữ liệu đúng mount. |
| v2 → broken | Healthcheck fail/HTTP 503. | Go/no-go gate có thể phát hiện release lỗi. |
| broken → v2 | Health và note mới còn. | Rollback image không nhất thiết restore DB. |
| v2 → v1 | Feature summary 404, notes v1/v2 vẫn đọc được. | Code rollback trong điều kiện **schema tương thích**. |

**Không suy rộng:** lab không chứng minh image rollback an toàn với schema migrations thật, queue workers có in-flight jobs, message ordering, cache format, authentication sessions hay external side effects. Đó là phần cần được kiểm chứng theo từng ứng dụng.

## 10. Khi image và dữ liệu không tương thích: không rollback mù quáng

### 10.1. Rollback image và restore dữ liệu có nghĩa khác nhau

Ví dụ thời gian:

```text
T0: v1 đang chạy, DB có note-001
T1: tạo backup DB snapshot-v1
T2: nâng cấp v2, DB vẫn còn note-001
T3: v2 tạo note-003
T4: v2 lỗi, cần quay về trạng thái phục vụ được

Phương án A — IMAGE ROLLBACK:
    Chuyển container về app:v1; GIỮ nguyên DB ở T4
    -> note-001 và note-003 còn nếu schema tương thích

Phương án B — DATA RESTORE từ T1:
    Thay DB live bằng snapshot-v1 theo quy trình restore
    -> note-001 còn, note-003 (tạo sau T1) có thể mất

Phương án C — HOTFIX/FORWARD FIX:
    Giữ app v2 và sửa lỗi bằng phiên bản v2.1
    -> Có thể phù hợp hơn nếu schema/data đã vượt điểm không thể quay lại
```

Đây là ba quyết định có rủi ro khác nhau:

| Chiều thay đổi | Có thể đảo ngược dễ không? | Phải kiểm tra |
| --- | --- | --- |
| Image `v2 → v1` | Có thể, **nếu v1 hiểu DB/config/message format hiện có**. | Schema compatibility, feature flags, data semantics, migrations. |
| Compose config v2 → v1 | Thường có thể, nhưng không chắc khi network/secret/volume thay đổi. | Effective `config`, mounts, ports, dependency names. |
| Schema database v2 → v1 | Không tự động. | DDL reversibility, backup consistency, data loss, backfill. |
| Nội dung database T4 → T1 | **Có thể mất các writes T1–T4**. | RPO được chấp nhận, downstream systems, audit trail. |
| External side effects | Thường không thể rollback bằng đổi image. | Email, payment, webhook, queue ack, 3rd-party API. |
| Cache/session format | Có thể cần invalidate/migration. | Compatibility, auth sessions, expiry và user impact. |

### 10.2. Migration phá tương thích khiến rollback v1 thất bại

Giả sử ứng dụng v1 truy vấn:

```sql
SELECT id, message FROM notes WHERE id = ?;
```

Một migration v2 **phá tương thích**:

```sql
ALTER TABLE notes DROP COLUMN message;
```

Sau đó v1 bị rollback, query của v1 sẽ lỗi dù volume vẫn tồn tại và container healthy ở mức process. Với SQLite/version cụ thể, cú pháp DDL có điều kiện hỗ trợ riêng; dòng SQL này là ví dụ nguy cơ, **không phải lệnh thực thi trong lab**.

**Không thử drop column trên DB lab đã tạo dữ liệu rồi coi rollback an toàn**. Mục tiêu bài này là rollback code khi **schema không đổi**; muốn học migration failure nên dùng **bản sao dữ liệu riêng, không phải volume đang giữ baseline**, và chuẩn bị restore.

### 10.3. Expand/contract cho nâng cấp có thể quay lui

Một lịch triển khai có thể gồm:

1. **Expand schema**: thêm cột/bảng/index mới mà v1 không bị ảnh hưởng; không xóa field cũ.
2. **Deploy app v2 tương thích kép**: v2 có thể đọc dữ liệu cũ, ghi dạng tương thích hoặc dual-write theo thiết kế và kiểm soát.
3. **Backfill dữ liệu**: chạy job có checkpoints, timeout, idempotency, giới hạn tải và quan sát lỗi.
4. **Canary/validation**: kiểm tra cả v1/v2 vẫn đọc được dữ liệu trọng yếu trước khi đóng cửa rollback.
5. **Kết thúc rollback window**: chỉ khi quyết định sẽ không trở lại v1 mới **contract schema** và xóa định dạng cũ.
6. **Backup/restore test ở các điểm quan trọng**, đặc biệt trước migration không thể đảo ngược.

Không phải mọi thay đổi có thể dual-write hoặc contract nhanh. Cần DBA/data owner và application owner phê duyệt, xác định **điểm không thể quay lui**.

### 10.4. Quản lý migration riêng khỏi startup mỗi container

Một anti-pattern:

```text
Mỗi lần app container start -> tự chạy destructive migration
```

Trong một Compose project, `up -d`/restart/scale có thể làm nhiều containers cùng chạy startup scripts. Nếu migration không idempotent, có thể race, lock DB hoặc mất data.

Nên:

- Có migration tool/one-off job riêng, versioned và được review.
- Phân biệt **schema prepare/expand** với **application rollout** và **contract** sau rollback window.
- Không ghi secrets/migration SQL trong log.
- Theo dõi metadata migration version trên DB, backup snapshot và rollback gate.
- Với PostgreSQL, dùng công cụ SQL migration tương ứng và locking/idempotency; không tái sử dụng thủ tục SQLite của lab.

### 10.5. Không dùng backup snapshot như “undo button” tùy tiện

Một restore từ T1 có thể:

- Xóa giao dịch hợp lệ sau T1.
- Mất idempotency keys hoặc thay đổi trạng thái message queue khiến xử lý lại/đúp.
- Làm mismatch dữ liệu DB với object storage, external APIs, search index hoặc cache.
- Khiến counters, audit logs và replication state không nhất quán.
- Vi phạm RPO/RTO nếu chưa được phê duyệt.

Vì thế khi v2 lỗi, đánh giá trước:

1. V1 có đọc được **DB hiện có** không?
2. Có thể disable feature/roll forward hotfix mà không cần restore DB không?
3. Có thể dùng selective repair hoặc migration tương thích ngược không?
4. Nếu buộc restore DB, backup trước restore, quiesce writers và ghi nhận data gap/cách reconcile.
5. Có thể restore thử ở môi trường riêng, xác minh app-level consistency trước khi chuyển traffic không?

**Trong lab này, lựa chọn đúng là image rollback, không restore snapshot** vì v1/v2 dùng schema giống nhau và ghi dữ liệu hợp lệ.

## 11. Diễn tập kiểm chứng backup bằng môi trường tách biệt

### 11.1. Vì sao backup tồn tại chưa đủ?

Một file `notes-backup.db` có kích thước khác 0 không chứng minh nó chứa đủ dữ liệu hoặc có thể mở được. SQLite `PRAGMA integrity_check` giúp phát hiện lỗi cấu trúc nhưng chưa xác minh nghiệp vụ. Trước production deploy nên có cả:

- File backup ở storage **khác vòng đời container/project**, được bảo vệ quyền truy cập.
- Checksum/metadata và timestamp.
- Restore test trong môi trường cô lập.
- Truy vấn data mốc và app-level smoke.
- RPO/RTO đo thực tế từ việc restore, không chỉ tính theo tài liệu.

### 11.2. Restore *bản sao* vào thư mục độc lập trên host

**Tùy chọn bổ sung cho lab**, không động tới named volume `notes_data` đang chạy:

```bash
mkdir -p restore-check

cp ./backups/notes-backup.db \
   ./restore-check/notes.db
```

Nếu đang dùng PowerShell:

```powershell
New-Item -ItemType Directory -Force restore-check | Out-Null
Copy-Item -Path backups/notes-backup.db -Destination restore-check/notes.db
```

Đây là **bản copy của backup**, không phải live SQLite DB của app.

Trên máy có Python:

```bash
python3 -c "import sqlite3; c=sqlite3.connect('file:./restore-check/notes.db?mode=ro', uri=True); print('integrity:',c.execute('PRAGMA integrity_check').fetchone()[0]); print('rows:',c.execute('SELECT id,message FROM notes ORDER BY id').fetchall()); c.close()"
```

Kỳ vọng snapshot T1 chứa `note-001` và những note được ghi **trước khi backup**; nếu `note-003` chỉ tạo sau T1, snapshot này **không có note-003**. Đây không phải lỗi backup, mà là minh họa RPO.

### 11.3. Không restore trực tiếp vào live volume khi app đang ghi

Không thực hiện:

```bash
# CẤM DÙNG LÀM QUY TRÌNH RESTORE LIVE DB:
cp ./backups/notes-backup.db /var/lib/docker/volumes/.../notes.db
```

Lý do:

- Đường dẫn volume host là implementation detail và có thể khác Docker Desktop/remote/volume driver.
- Ghi đè file SQLite/PostgreSQL/Redis **khi process đang hoạt động** có thể làm hỏng tính nhất quán.
- Đổi dữ liệu qua bind mount/host path mà không phối hợp app có thể gây state không khớp WAL/journal và cache.
- Restore vào production có thể làm mất writes sau thời điểm backup.

Nếu thực sự cần phục hồi data, quy trình an toàn phải gồm dừng/quiesce writers, chụp current state, chọn backup, restore vào volume **mới/isolated**, kiểm chứng integrity và app-level logic, rồi chuyển ứng dụng sang volume đó theo maintenance plan. Với PostgreSQL/Redis phải dùng DB-native restore/replication/backup tooling, không sao chép một file lab tùy tiện.

### 11.4. Restore test không cần thay app image

Có thể giữ app đang chạy v1 và dùng **một process độc lập** mở `./restore-check/notes.db` bằng SQLite ở chế độ chỉ đọc. Điều này kiểm tra bản sao backup mà không làm `docker compose up` hay gắn volume restore vào app. Với dữ liệu production, môi trường kiểm chứng phải cách ly network/credentials và không phát sinh external side effects.

## 12. Những thao tác Compose có thể ảnh hưởng kế hoạch nâng cấp

### 12.1. `restart` không áp dụng image tag mới

Nếu bạn sửa `deploy.env` từ `APP_TAG=v1` sang `v2` rồi chạy:

```bash
docker compose --env-file deploy.env restart app
```

thì Docker chỉ restart container hiện hữu; nó **không phải lệnh rollout image mới**. Phải dùng `up -d app` hoặc quy trình deployment khác để Compose reconcile image/config.

Để kiểm tra, đọc `docker inspect .Config.Image` và `GET /version`, không chỉ `docker compose config --images` (config mô tả **mong muốn**, không khẳng định trạng thái runtime đã đổi).

### 12.2. `pull`, `build`, `up` là những pha khác nhau

- `docker compose pull` tải images được khai báo nếu policy cho phép; nó chưa thay container đang chạy.
- `docker compose build` build services có `build`; Compose file lab không có `build` trong service `app`, nên **lab dùng `docker build` thủ công** để tạo tag v1/v2/broken.
- `docker compose up` tạo/chạy/recreate containers theo model; có thể lấy image mới theo pull policy, không tự bảo đảm artifact đã được kiểm định.
- `docker compose images` hiển thị images liên quan containers trong project, hỗ trợ xác minh image đang dùng, nhưng cần inspect image IDs/digests nếu yêu cầu truy xuất provenance.
- `docker compose config --images` chỉ hiển thị image references trong **effective model**, không chắc container đã dùng chúng.

Phân biệt **desired image** (`config`) với **running image** (`docker inspect`/HTTP version).

### 12.3. `up --force-recreate` không tương đương update image

Nếu image tag v1 vẫn chỉ tới cùng một image ID, lệnh:

```bash
docker compose --env-file deploy.env \
  up -d --force-recreate app
```

tạo container mới từ cùng image v1. Nó không tự biến code thành v2. Nó cũng có thể gây downtime và làm mất file trong writable layer. Dùng `--force-recreate` khi có lý do kiểm tra lifecycle, không coi nó là lệnh nâng cấp chung.

### 12.4. `down -v` và `--renew-anon-volumes`

Lab dùng named volume `notes_data`. Hai hành động cần tránh trong rollout:

```bash
# CẢNH BÁO: có thể xóa named volume dữ liệu.
docker compose --env-file deploy.env down -v

# CẢNH BÁO: renew anonymous volumes nếu service dùng loại này.
docker compose --env-file deploy.env up -d --renew-anon-volumes
```

`--renew-anon-volumes` liên quan đến **anonymous volumes**, không nhằm xóa named volume `notes_data` của lab. Nhưng trong stack khác, anonymous volume có thể chứa dữ liệu cần giữ; không thêm flag theo thói quen. `down -v` có thể phá dữ liệu SQLite trong named volume, không phải “rollback về bản clean”.

### 12.5. Project name, volume name và Docker context phải bất biến

Khi chạy với `name: compose-rollout-lab`, Docker thường đặt volume name giống `compose-rollout-lab_notes_data`. Nếu operator:

- Chạy thêm `-p compose-rollout-lab-v2`.
- Export `COMPOSE_PROJECT_NAME` khác.
- Đổi top-level `name:`.
- Đổi volume logical name hoặc `volumes.<name>.name`.
- Đổi Docker context/daemon.
- Đổi mount target `/data`.

... thì app v2 có thể thấy **một volume mới/trống** trong khi volume cũ vẫn tồn tại. Triệu chứng “mất dữ liệu sau deploy” khi đó **không tự chứng minh dữ liệu đã bị xóa**.

Dùng:

```bash
docker context show
docker compose --env-file deploy.env volumes
docker volume ls
docker compose --env-file deploy.env config
docker inspect <APP_CONTAINER_ID>
```

`<APP_CONTAINER_ID>` là placeholder; thay bằng ID thực tế từ `docker compose ... ps -q app`. Không xóa “volume rỗng” hoặc prune toàn daemon trước khi tìm đúng nguồn cũ.

### 12.6. Restart policy không bảo đảm rollback

`restart: unless-stopped` giúp Docker runtime restart app nếu process thoát theo policy, nhưng:

- Không tự quay image v2→v1 khi healthcheck `unhealthy`.
- Một process vẫn chạy nhưng trả HTTP 503 có thể tiếp tục running/unhealthy.
- Không tự phục hồi named volume bị xóa hoặc schema DB bị hỏng.
- Không xử lý hỏng Docker host/daemon, disk, DNS bên ngoài.
- Không cho phép zero-downtime rollout một host.

**Đừng suy luận một service có `restart: unless-stopped` sẽ luôn healthy hoặc có cơ chế tự quay lui.**

## 13. Runbook nâng cấp image cho ứng dụng thật

### 13.1. Chặng 0 — Chuẩn bị và chốt phạm vi

Ghi vào change record:

```text
Change ID: <ID theo tổ chức>
Docker context / server: <địa chỉ/cluster được phép>
Project: <tên chính xác>
Compose files / profiles / env files: <bộ thực thi>
Current app image digest: <image đã xác minh>
Target app image digest: <release đã duyệt>
Current schema version: <từ migration tool/DB>
Target schema version: <nếu có>
Data volumes / mount targets: <tên, driver, path>
Backup artifact: <ID, timestamp, verified restore>
RTO / RPO: <mục tiêu đã phê duyệt>
Maintenance window / on-call owner: <người phụ trách>
Go/no-go gates: <endpoint, query, error rate, latency>
Rollback limit / data compatibility: <điều kiện>
```

Không copy nguyên placeholder vào change ticket thật. Với production, cần xác minh bản release trước vẫn có thể pull/chạy (không chỉ còn tên tag) và credentials/secrets của nó còn hợp lệ.

### 13.2. Chặng 1 — Trước khi deploy

1. **Inventory**: context, Compose model, runtime containers và volume mounts.
2. **Artifact**: build/pull từ registry đáng tin, pin digest, vulnerability checks theo policy.
3. **Data baseline**: DB schema version, số liệu nghiệp vụ quan trọng, request/response mẫu, logs, backups.
4. **Migration review**: xác định v2 có phá tương thích với v1 hay không; nếu có, không hứa rollback image đơn giản.
5. **Blast radius**: services phụ thuộc, worker queue, proxy upstream, job scheduler, long-lived connections.
6. **Health design**: readiness probe kiểm tra cần thiết, không dùng endpoint luôn trả 200.
7. **Observability**: 5xx rate, latency, OOM, disk/inodes, connection errors, cert if HTTPS, healthcheck events.
8. **Approval**: owner ứng dụng/DB, thời gian bảo trì và on-call escalation.

### 13.3. Chặng 2 — Deploy theo kế hoạch

Trong lab, `up -d --no-deps app` đủ để chứng minh image rollout. Trong production, cách thực thi tùy stack:

- Nếu Nginx/Envoy/Traefik proxy tới app qua Compose DNS, phải kiểm tra **re-resolution** sau IP container thay đổi.
- Nếu app xử lý request lâu, cần SIGTERM drain, `stop_grace_period` hợp lý và idempotency/timeout bên client.
- Nếu có workers/queues, nên drain/stop nhận jobs mới trước khi thay instance, tránh double processing hoặc mất ack.
- Nếu có migrations, chạy theo trình tự đã duyệt; không gộp destructive DB migration vào mỗi app startup.
- Nếu nhiều replicas trên một host, việc recreate một service có thể vẫn gây gián đoạn; Compose không hứa rolling upgrade zero downtime theo cách của một orchestrator HA.
- Nếu proxy/DB cùng host, monitor CPU/memory/disk pressure khi pull/build cùng lúc; có thể hết đĩa trước khi deploy hoàn tất.

### 13.4. Chặng 3 — Gate sau deploy

Một gate tối thiểu:

| Gate | Điều kiện đạt | Nếu không đạt |
| --- | --- | --- |
| Image identity | Running container dùng approved digest/tag. | Dừng rollout, xác định image thực và config drift. |
| Runtime health | Service healthy, không restart loop/OOM. | Logs, dependency/permission/schema check. |
| Proxy/traffic | Route end-to-end trả đúng, error rate/latency trong ngưỡng. | Kiểm tra service DNS, connection pooling và upstream config. |
| Data continuity | Bản ghi cũ còn, writes/reads mới đúng, DB integrity check. | Ngăn tiếp tục writes, xác định data/mount/schema trước khi rollback. |
| Security | Ports, networks, credentials, TLS/headers đúng policy. | Không mở thêm ports/privileged để “chữa nhanh”. |
| Compatibility | v1/v2 và schema tương thích trong rollback window. | Xem forward-fix/migration/restore plan, không retag mù quáng. |
| Observability | Logging/metrics/alerts hoạt động, còn baseline. | Khôi phục monitoring trước khi mở rộng rollout. |

Tạo mốc go/no-go **dựa trên đo đạc**: số lỗi 5xx, timeout, business KPI, DB consistency và thời gian chờ quan sát. Một `healthy` duy nhất không đủ cho một ứng dụng dữ liệu quan trọng.

### 13.5. Chặng 4 — Rollback hoặc forward-fix

Nếu gate fail:

1. **Dừng mở rộng phạm vi** rollout; không triển khai cùng lỗi sang các services khác.
2. Thu evidence: image digest, Compose config, logs, health, DB state, latest writes.
3. Phân loại lỗi: image/code/config, transient dependency, schema/data incompatibility hay external side effect.
4. Nếu schema tương thích: dùng image fallback đã xác minh, **giữ DB volume**, kiểm tra health/data cũ-mới.
5. Nếu schema không tương thích: tham vấn migration owner/DBA, ưu tiên forward-fix hoặc backward-compatible patch khi có thể.
6. Nếu buộc restore dữ liệu: có approval về RPO, dừng writer, backup current state, restore vào môi trường cách ly và đối soát writes/side effects.
7. Kiểm tra lại user traffic và error metrics sau rollback.
8. Ghi release status, phân tích nguyên nhân và kế hoạch sửa lại, không xóa logs/volumes đang là bằng chứng.

### 13.6. Chặng 5 — Kết thúc và retention

- Giữ image previous release theo thời gian rollback window.
- Giữ backup theo RPO/retention, kiểm tra nơi lưu ngoài Docker host nếu cần DR.
- Theo dõi dữ liệu ứng dụng sau rollback ít nhất đủ chu kỳ traffic/job.
- Chỉ dọn old containers/images sau khi xác minh không còn cần forensics/rollback và owner phê duyệt.
- Không prune named volumes chung trên server vì chúng “unused”.
- Cập nhật tài liệu migration/Compose flags để deployment lần sau có thể tái tạo.

## 14. Tích hợp kiểm tra vào CI mà không phá dữ liệu của job khác

### 14.1. Những bài test có thể tự động hóa

Một pipeline trước khi triển khai có thể thực hiện:

1. **Compose model lint**: `docker compose --env-file deploy.env config --quiet`.
2. **Image build/provenance**: build tag ứng với commit/job, kiểm tra image ID và base image policy.
3. **App health**: chờ `healthcheck` healthy.
4. **API smoke**: `GET /version`, `GET /healthz`, `PUT/GET notes`.
5. **Persistence regression**: recreate app container rồi GET note đã tạo.
6. **Rollback regression**: chuyển tag v2→v1 nếu database schema tương thích, xác minh dữ liệu mới vẫn đọc được.
7. **Negative test**: image `broken` phải làm health gate thất bại; pipeline không được đánh dấu release đạt.
8. **Backup validation**: SQLite backup API, snapshot integrity, đọc dữ liệu mốc bằng bản sao.
9. **Cleanup scoped**: chỉ dọn project thuộc CI job, không prune daemon chung.

### 14.2. Vì sao phải tránh tên project và cổng cố định khi chạy song song?

Lab có:

```yaml
name: compose-rollout-lab
ports:
  - "127.0.0.1:18080:80"
```

Nếu hai CI jobs trên một Docker daemon chạy đồng thời:

- Hai jobs cùng project name có thể reconcile hoặc remove containers của nhau.
- Port host `18080` có thể bị job này chiếm trước, job kia fail bind.
- Images local cùng tag `compose-rollout-lab/app:v2` có thể bị build lại và gán tag khác trong khi job kia đang test.
- Cleanup `down -v` với project shared có thể xóa volume của job khác.
- `docker system prune` sẽ ảnh hưởng toàn daemon, không quan tâm thư mục CI hiện tại.

Để chạy song song, mỗi job cần **project name riêng**, image tag/digest gắn với build/job, cổng host khác nhau hoặc smoke tests trên Docker network không publish host port, và cleanup chỉ theo đúng project. Không mặc định lab này được thiết kế sẵn cho shared runner parallel.

### 14.3. Pseudocode gate trong pipeline

```text
RELEASE_IMAGE = build_immutable_image(commit)
FALLBACK_IMAGE = verify_previous_image_available()
DATA_BACKUP = create_and_verify_backup()

if not (image_scan_ok and compose_config_ok and backup_ok):
    BLOCK_DEPLOY

deploy(RELEASE_IMAGE)
wait_for_readiness_with_deadline()

if not (version_ok and app_health_ok and old_data_ok and new_write_ok):
    STOP_ROLLOUT
    if database_backward_compatible:
        deploy(FALLBACK_IMAGE)
        validate_old_and_new_data()
    else:
        ENTER_INCIDENT_RUNBOOK
        decide_forward_fix_or_db_recovery()

record_release_manifest_and_evidence()
```

Không tự động restore DB cũ trong mọi lần app health fail: một healthcheck timeout không có nghĩa data đã hỏng, trong khi restore có thể xóa dữ liệu hợp lệ được ghi sau snapshot.

### 14.4. Lưu exit code đúng trong Bash

Trong một CI job riêng, ví dụ:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

docker compose --env-file deploy.env config --quiet

docker compose --env-file deploy.env up -d --wait --wait-timeout 90

curl --fail --silent --show-error \
  http://127.0.0.1:18080/healthz >/dev/null

curl --fail --silent --show-error \
  http://127.0.0.1:18080/version >/dev/null
```

**Giới hạn của sample:** chỉ dùng trên runner chuyên biệt hoặc môi trường đã kiểm soát host port/project, image đã build sẵn và Docker context đúng. Không dùng trực tiếp trên shared runner song song. Một pipeline hoàn chỉnh còn cần cleanup `trap`, release manifest và backup gates. Nếu dùng `curl ... | tee`, bật `set -o pipefail` để lỗi `curl` không bị output command che.

### 14.5. Phát hiện nonzero từ bài test cố ý thất bại

Ở failure drill `broken`, `up --wait` **được kỳ vọng thất bại**. Trong một test script, phải phân biệt lỗi kỳ vọng với lỗi bất ngờ:

```bash
set +e
docker compose --env-file deploy.env \
  up -d --no-deps --wait --wait-timeout 35 app
rc=$?
set -e

if [ "$rc" -eq 0 ]; then
  echo "FAIL: broken image unexpectedly passed readiness"
  exit 1
fi

echo "PASS: readiness gate rejected broken image"
```

**Đây không phải toàn bộ bài test**: vẫn phải xác nhận image thực sự là `broken`, health endpoint 503 và data volume không thay đổi. Một lỗi vì thiếu Docker daemon/port hết chỗ cũng có thể tạo nonzero; test tốt phải kiểm tra **nguyên nhân**, không chỉ exit code.

Khi kết thúc bài test negative, **phải đổi `deploy.env` về tag healthy và deploy lại** trước khi runner được dùng cho job tiếp theo.

## 15. Bảng chẩn đoán khi nâng cấp hoặc rollback thất bại

| Hiện tượng | Nguyên nhân thường gặp | Bằng chứng cần xem | Hướng xử lý |
| --- | --- | --- | --- |
| `up` không tìm thấy `app:v2` | Chưa build image, build nhầm Docker context, tag sai, `pull_policy: never`. | `docker image ls`, `docker context show`, `config --images`. | Build/publish approved image đúng daemon; không đổi sang mutable latest để né lỗi. |
| `deploy.env` ghi v2 nhưng app vẫn v1 | Host env `APP_TAG` override hoặc chưa reconcile container. | `config --images`, `docker inspect .Config.Image`, `GET /version`. | Gỡ env override, dùng `up -d app`; không chỉ `restart`. |
| `config` báo v2, API báo v1 | Container đang dùng image cũ hoặc request trỏ sai host/project. | Docker context, proxy ports, runtime image ID. | Xác định đúng route/container, recreate app theo model được duyệt. |
| Image tag v1/v2 trả cùng version | Tag bị build đè, build arg không được dùng, image cache/provenance sai. | `docker run --rm --entrypoint python ...`, image IDs, Dockerfile. | Rebuild với tag/version rõ, không dùng image sai làm fallback. |
| `up -d` pass, healthcheck unhealthy | Ứng dụng running nhưng `/healthz` 503, DB không truy cập được hoặc probe sai. | `ps`, app logs, health command, GET `/healthz`. | Phân loại image/DB/permission/probe; rollback hoặc forward-fix có kiểm soát. |
| Proxy Nginx trả 502 sau app recreate | App chưa ready, DNS/IP upstream cũ hoặc network khác. | Nginx/app logs, `app_net` membership, DNS resolver. | Chờ readiness, sửa service discovery/resolver, không mở port app public. |
| HTTP port `18080` bị chiếm | Project khác hoặc process host lắng nghe. | `docker compose ps`, host listener/daemon contexts. | Dùng dedicated lab host/port khác đã được duyệt; không kill process lạ. |
| App fail mở `/data/notes.db` | Named volume permissions/UID/GID hoặc filesystem read-only/đầy. | `inspect .Mounts`, `ls -ldn /data`, app logs, disk free. | Provision ownership tối thiểu đúng mapping; không `chmod 777`. |
| Note v1 biến mất khi app v2 chạy | Đổi project name, Docker context, volume name/target hoặc app write path. | `config`, `volumes`, `inspect .Mounts`, DB path. | Tìm volume cũ và backup, không `down -v`/prune. |
| `note-003` biến mất sau rollback v1 | Có restore snapshot cũ, thay volume, code phá dữ liệu hoặc sai project. | Runbook/actions, volume mounts, API notes, snapshot times. | Điều tra data changes, dùng recovery policy thay vì ghi thêm. |
| `features/summary` vẫn 200 khi quay v1 | App runtime vẫn v2 hoặc request đi tới container khác. | `GET /version`, image inspect, proxy logs. | Reconcile image v1 và kiểm tra correct service/route. |
| `features/summary` 404 trên v2 | App image sai version hoặc route/proxy path không đúng. | `GET /version`, app logs và direct app checks. | Kiểm tra build arg, tag/image ID, Nginx proxy path. |
| Backup file không xuất hiện trên host | Chỉ tạo file ở container `/tmp` nhưng chưa `compose cp`, hoặc client path sai. | `ls /tmp` trong app, host `./backups`, `compose cp` logs. | Copy snapshot ngoài container **trước recreate** và verify. |
| Backup mở ra lỗi hoặc thiếu notes | Snapshot bị ghi đè, lấy nhầm thời điểm/DB path hoặc copy file live không nhất quán. | Backup timestamp, integrity check, source path. | Tạo lại qua DB-native online backup, test restore. |
| `PRAGMA integrity_check` trả lỗi | SQLite file bị hỏng hoặc I/O/storage issue. | SQLite logs, volume health, backup history. | Dừng writers và làm recovery theo DB policy; không chạy `rm`/`VACUUM` mù quáng. |
| App v1 không đọc schema sau v2 | v2 đã chạy migration phá tương thích. | DB migration version, SQL errors, release notes. | Không chỉ rollback image; forward-fix/restore đã được phê duyệt. |
| Image `broken` không bị đánh dấu unhealthy | Healthcheck thiếu/sai, request bị proxy che, image không thực sự broken. | `config`, runtime image ID, `docker compose ps`, direct health. | Kiểm tra endpoint trả 503 và health command báo nonzero. |
| `up --wait` timeout nhưng app trả 200 | Healthcheck quá nghiêm/sai URL hoặc readiness chạy chậm. | Health logs, timing và dependency readiness. | Điều chỉnh probe và budget có cơ sở; không đơn giản tăng timeout vô hạn. |
| Image v1 đã bị xóa khi muốn rollback | Dọn `image prune -a` hoặc registry tag bị thay/mất. | Local images, release artifact store/digest. | Giữ previous digest và registry artifact theo retention. |
| Cùng named volume nhưng file app vẫn không bền | Ứng dụng thực tế ghi vào path khác `/data`. | App config/write paths, Mounts, DB file. | Sửa write path hoặc mount target; backup layer cũ nếu còn. |
| Docker volume còn nhưng DB trống | App khởi tạo DB mới tại path khác, hoặc đổi image major/PGDATA trong stack thật. | Runtime env/mount/config và DB logs. | Xác minh đúng data dir, không xóa volume cũ. |
| DB restore khiến mất giao dịch mới | Snapshot T1 không chứa writes T1–T4. | Backup timestamps và change log. | Đánh giá RPO, reconcile, restore chỉ sau phê duyệt. |
| `restart: unless-stopped` không cứu unhealthy | Process chưa exit; Docker restart policy không dựa trên health trạng thái. | Container state và health status. | Alert/rollout controller/runbook, không dựa vào restart policy để rollback. |
| Disk đầy khi build/pull | Host/VM/docker-root disk, images và layers nhiều. | `docker system df -v`, host filesystem, build logs. | Mở rộng/dọn artifacts đã duyệt; không prune named volumes DB. |
| Pipeline xanh dù test lỗi | Dùng `|| true` hoặc pipeline không `pipefail`. | CI script và exit codes. | Propagate native command status, negative test xác minh nguyên nhân. |
| Lệnh cleanup xóa DB | `down -v`/`volume prune --all` trên wrong context/project. | Run logs, Docker context, backups. | Ngăn cleanup, incident recovery; không xóa thêm để “reset”. |

## 16. Tình huống thực tế để luyện quyết định

### 16.1. Case A — Healthy nhưng sai image

**Bối cảnh:** Deployment pipeline sửa `APP_TAG=v2` và `docker compose restart app`. Container báo healthy nhưng `GET /version` vẫn là `v1`.

**Chẩn đoán:** `restart` không áp dụng image mới. `config --images` mô tả desired v2 trong khi runtime vẫn chạy image v1.

**Hành động:** kiểm tra image v2 có sẵn, giữ backup, chạy `up -d --no-deps app` với env đúng; xác minh `.Config.Image`/image ID và HTTP version, không kết luận pass từ health riêng lẻ.

### 16.2. Case B — Dữ liệu biến mất do project mới

**Bối cảnh:** Operator chạy `docker compose -p release-v2 up -d` thay vì project cũ. App tạo SQLite file mới trong một named volume khác; `GET /notes/note-001` trả 404.

**Chẩn đoán:** project-scoped volume mới được tạo; volume cũ có thể vẫn tồn tại.

**Hành động:** dừng ghi thử, kiểm tra Docker context/project, `docker volume ls` và mounts trước khi đụng DB. Sửa project name/migration đúng, không `down -v` và không gọi data loss khi chưa xác minh nguồn cũ.

### 16.3. Case C — Image v2 chạy, proxy vẫn 502

**Bối cảnh:** App v2 healthy, nhưng Nginx vẫn gọi IP container v1 đã bị remove.

**Chẩn đoán:** service DNS name ổn định nhưng container IP thay đổi; Nginx config có thể giữ upstream IP cũ nếu resolve một lần.

**Hành động:** xem Nginx logs, resolver, network và upstream; dùng chiến lược dynamic DNS/service discovery phù hợp, hoặc reload proxy có kiểm soát khi cần. **Không publish app port public** chỉ vì upstream lỗi.

### 16.4. Case D — Mất dữ liệu sau “rollback” có restore snapshot

**Bối cảnh:** V2 đã ghi 500 bản ghi hợp lệ sau backup, operator lấy snapshot trước deploy và restore để rollback.

**Chẩn đoán:** Restore DB làm dữ liệu quay về thời điểm cũ (RPO), có thể mất 500 writes và tạo mismatch external side effects.

**Hành động:** ưu tiên kiểm tra image-only rollback tương thích schema/forward fix, còn restore cần data owner phê duyệt, quiesce writers, backup current DB và kế hoạch reconcile.

### 16.5. Case E — Image rollback không chạy vì schema đã đổi

**Bối cảnh:** V2 drop/rename cột mà V1 cần; image v1 process vẫn start nhưng endpoint đọc DB trả 500.

**Chẩn đoán:** Code cũ không tương thích database format hiện tại. Named volume tồn tại đúng nhưng logical schema đã thay.

**Hành động:** Không retag liên tục hoặc prune volume. Cần migration owner quyết định patch forward, compatibility shim, schema rollback được chứng minh hoặc restore trong maintenance window.

### 16.6. Case F — Backup file chỉ nằm trong container cũ

**Bối cảnh:** App v1 tạo `/tmp/notes-backup.db` bằng SQLite API nhưng không sao chép ra host. Sau upgrade, container v1 bị remove.

**Chẩn đoán:** `/tmp` ở writable layer cũ, không phải named volume hoặc backup storage tách biệt. Snapshot có thể đã mất dù DB volume vẫn còn.

**Hành động:** Thiết kế backup procedure chuyển snapshot ra nơi độc lập **trước recreate**, verify restore. Không gọi một file trong container là “backup disaster recovery” khi không tách vòng đời.

### 16.7. Case G — CI parallel jobs dùng chung image tag và project

**Bối cảnh:** Hai jobs cùng build `compose-rollout-lab/app:v2` và chạy project `compose-rollout-lab`, cùng host port 18080.

**Chẩn đoán:** Race về image tag/container/port và volume có thể làm kết quả test không xác định hoặc ghi đè dữ liệu.

**Hành động:** Dùng project name + image artifact riêng theo job, tách ports hoặc chạy network-only smoke, dedicated Docker daemon/runner khi cần; không prune global để “dọn” job kia.

### 16.8. Case H — Phát hiện unhealthy nhưng không rollback do sai gate

**Bối cảnh:** Pipeline kiểm tra mỗi `docker compose ps` thấy container `Up`, bỏ qua `(unhealthy)`.

**Chẩn đoán:** Process running không đồng nghĩa ready, đặc biệt khi healthcheck trả 503.

**Hành động:** Đánh giá health status, end-to-end request và data checks; đặt thời hạn chờ rõ và truyền exit code đúng. Rollback có điều kiện theo root cause/data compatibility.

## 17. Kết thúc lab và dọn tài nguyên có kiểm soát

### 17.1. Giữ named volume để thực hành tiếp

Sau khi rollback về v1 và kiểm tra notes, nếu muốn dừng containers nhưng **giữ toàn bộ dữ liệu**:

```bash
docker compose --env-file deploy.env down
```

Lệnh `down` mặc định dừng/gỡ containers và networks project, **giữ named volumes**. Khi chạy lại với `APP_TAG=v1`:

```bash
docker compose --env-file deploy.env up -d

curl --fail --silent --show-error \
  http://127.0.0.1:18080/notes/note-003
```

Kỳ vọng note v2 vẫn đọc được qua v1 nếu cùng Docker context/project/volume. Đây là một bài kiểm chứng persistence bổ sung. Khi quay lại project khác, nhớ dừng lab nếu không cần chiếm host port 18080.

### 17.2. Chỉ xóa dữ liệu lab khi thật sự muốn

Nếu đã hoàn thành, **chỉ trên đúng Docker daemon/project lab disposable**, không có người khác dùng named volume và đã chấp nhận mất toàn bộ note:

```bash
# TÙY CHỌN CÓ TÍNH PHÁ HỦY.
# Không áp dụng production, staging giữ data hoặc shared host.
docker compose --env-file deploy.env down -v
```

Thao tác này có thể xóa `notes_data`, làm notes không còn. `./backups/notes-backup.db` là file trên host tạo qua `docker compose cp`, thường **không bị `down -v` xóa**; tuy nhiên nó vẫn có thể bị các bước cleanup workspace/CI hoặc user xóa riêng. Đó là lý do backup thật cần storage ngoài Docker host và retention độc lập, không chỉ nằm trong một thư mục worktree.

### 17.3. Quản lý images sau lab

Bạn có thể để lại ba image `compose-rollout-lab/app:v1`, `:v2` và `:broken` để lặp lại bài học. Nếu cần dọn để giải phóng dung lượng:

1. Kiểm tra `docker ps -a`/`docker compose images` để xác nhận không container khác tham chiếu images.
2. Xác nhận chúng chỉ phục vụ lab và không là artifact rollback của project khác.
3. Nếu được phép, remove **đúng image tags/IDs đã xác minh**, không chạy `docker image prune -a` bừa bãi trên shared daemon.
4. Kiểm tra `docker system df -v` trước/sau nếu cần, hiểu image layers được chia sẻ.

Không dùng `docker system prune -a --volumes` để dọn một bài lab; lệnh ảnh hưởng nhiều nhóm objects trên **toàn daemon** và có thể phá dữ liệu/khả năng phục hồi của project khác.

### 17.4. Giữ hoặc xóa backup theo chính sách

File `./backups/notes-backup.db` trong lab chỉ chứa dữ liệu giả. Với hệ thống thật, database backups có thể chứa PII, secrets hoặc thông tin kinh doanh:

- Không commit vào Git hoặc upload lên artifact công khai.
- Không chia sẻ path/password thô trong báo cáo.
- Có encryption, access control, expiry và audit.
- Verify restore trước khi xóa bản cũ.
- Khi xóa, theo retention policy và requirements pháp lý; không dựa chỉ vào `rm -rf` hoặc xóa worktree.

## 18. Bài tập tự đánh giá và đáp án

### Câu 1 — Vì sao thay tag chưa phải triển khai?

Bạn sửa `deploy.env` từ v1 sang v2 rồi xem `docker compose config --images` đã hiện v2, nhưng `GET /version` vẫn là v1.

**Đáp án:** `config` cho biết **desired model**, không xác nhận container đã được thay. Cần kiểm tra runtime image ID/tag và dùng `docker compose up -d app` để reconcile image mới; `restart` không tự áp dụng image diff.

### Câu 2 — Image tag và image ID khác nhau thế nào?

Hai lần `docker image inspect` cùng tag `app:v2` trả image ID khác sau rebuild.

**Đáp án:** Tag là tên tham chiếu có thể thay đổi; image ID/digest định danh artifact cụ thể. Production cần release digest/provenance và immutable tagging policy để rollback đúng artifact đã thử.

### Câu 3 — Vì sao dùng named volume thay vì writable layer?

Image v1 ghi notes vào `/data/notes.db`, Compose gắn `notes_data:/data`.

**Đáp án:** Named volume nằm ngoài writable layer của container; khi thay v1 container bằng v2 container, dữ liệu có thể tiếp tục tồn tại nếu cùng volume/project/context. Ghi ngoài mount có nguy cơ mất file lúc recreate.

### Câu 4 — Lệnh nào có thể làm mất SQLite DB?

Chọn giữa `docker compose down` và `docker compose down -v`.

**Đáp án:** `down` mặc định giữ named volume; `down -v` **có thể xóa** named volume `notes_data` và DB. Không sử dụng `-v` trong rollback hoặc bảo trì giữ dữ liệu.

### Câu 5 — Sau upgrade note v1 biến mất

V2 báo healthy nhưng `GET /notes/note-001` trả 404.

**Đáp án:** Không kết luận upgrade thành công. Kiểm tra Docker context/project, volume name, `/data` mount target, app write path, DB contents và backup. Volume cũ có thể còn nhưng app đang gắn volume mới.

### Câu 6 — Dữ liệu v2 sau rollback v1

V2 tạo `note-003`. Rollback v1 thành công và schema không đổi. `note-003` có nên còn không?

**Đáp án:** Có. Image rollback giữ nguyên named volume, nên bản ghi sau upgrade vẫn nằm trong DB hiện tại. Nếu mất note, cần điều tra restore/đổi volume/logic phá dữ liệu.

### Câu 7 — Restore snapshot v1 làm mất gì?

Backup tạo ở T1, v2 ghi `note-003` ở T3, sau đó restore snapshot T1.

**Đáp án:** Snapshot T1 không chứa `note-003`; restore có thể làm mất dữ liệu T1–T3. Đây là tác động RPO khác hoàn toàn image rollback.

### Câu 8 — Healthcheck báo 503 nhưng app container Up

Với image `broken`, `docker compose ps` hiển thị running/unhealthy.

**Đáp án:** Container process còn chạy không đồng nghĩa sẵn sàng. Healthcheck và HTTP `/healthz` trả 503 là no-go signal; xử lý bằng rollback image đã biết tốt, không chỉ dựa vào restart policy.

### Câu 9 — `restart: unless-stopped` có tự rollback không?

**Đáp án:** Không. Restart policy dựa trên container process exit/restart conditions; nó không tự đổi tag v2 về v1, không restore DB và không tự xử lý unhealthy khi process vẫn chạy.

### Câu 10 — Có thể dùng `docker cp` file SQLite live làm backup an toàn không?

**Đáp án:** Không mặc định. File đang được ghi có thể không nhất quán hoặc phụ thuộc WAL/journal. Lab dùng SQLite `Connection.backup()`, sau đó copy snapshot ngoài container và kiểm tra integrity/read-back.

### Câu 11 — Vì sao backup trong `/tmp` không đủ?

**Đáp án:** `/tmp/notes-backup.db` nằm ở writable layer container nếu không có mount tại đó. Recreate có thể xóa file; phải copy ra storage có vòng đời độc lập trước update.

### Câu 12 — Nginx trả 502 sau app recreate

App v2 healthy nhưng Nginx có log upstream IP cũ.

**Đáp án:** Container IP có thể đổi; một số Nginx configurations resolve upstream hostname chỉ lúc start. Dùng DNS resolver/dynamic upstream phù hợp hoặc reload proxy có kiểm soát, kiểm chứng kết nối sau recreate. Không public app port để “sửa” DNS nội bộ.

### Câu 13 — V2 đổi schema phá tương thích

V2 xóa column `message` mà v1 cần.

**Đáp án:** Đổi image về v1 không phục hồi schema. Cần migration expand/contract, backward compatibility, forward fix hoặc restore DB đã được phê duyệt; không tự rollback mù quáng.

### Câu 14 — Có nên chạy destructive migration lúc mỗi app start?

**Đáp án:** Không nên. Recreate/restart/scale có thể làm nhiều instances cùng chạy migration, gây race/lock/data loss. Dùng migration job/versioning/backup và sequencing có kiểm soát.

### Câu 15 — Vì sao `APP_TAG` trong host shell lại quan trọng?

`deploy.env` ghi `APP_TAG=v2` nhưng effective config vẫn là v1.

**Đáp án:** Environment của host shell có thể có precedence cao hơn env file cho Compose interpolation. Kiểm tra `config --images`/`config --environment` cẩn thận, gỡ biến host không mong muốn rồi mới deploy.

### Câu 16 — Có thể đưa `pull_policy: always` vào lab để tự sửa thiếu image?

**Đáp án:** Không phù hợp khi image được build cục bộ với repository giả và mục tiêu là dùng artifact cụ thể. `pull_policy: never` giúp fail-fast nếu image chưa có. Trong production chọn pull/build policy theo registry và digest, không tải image không rõ nguồn chỉ để `up` thành công.

### Câu 17 — `up --wait` có chứng minh data đúng không?

**Đáp án:** Không. Nó chờ running/healthy theo healthcheck được khai báo, nhưng health endpoint có thể quá đơn giản. Cần thêm API read/write, DB integrity và business checks.

### Câu 18 — Tại sao không nên dùng `--force-recreate` mọi lần?

**Đáp án:** Recreate có thể tạo downtime, đổi container IP và xóa writable layer, nhưng không tự build/pull image mới. Chỉ dùng khi có yêu cầu lifecycle rõ ràng và cần quan sát hậu điều kiện.

### Câu 19 — Vì sao phải giữ image v1 sau khi lên v2?

**Đáp án:** Khi v2 lỗi, v1 là fallback. Nếu image/tag/digest cũ bị prune hoặc registry xóa, rollback có thể không thực hiện được hoặc trỏ sang artifact khác. Cần retention theo rollback window.

### Câu 20 — CI xanh dù image `broken` unhealthy

Pipeline chỉ thấy `docker compose up -d` exit 0.

**Đáp án:** `up -d` thành công không chứng minh health. Dùng `--wait` nếu hỗ trợ, health/HTTP tests và propagating exit code; negative drill phải xác minh đúng lý do failure.

### Câu 21 — Project name đổi khi nâng cấp

V1 dùng project `compose-rollout-lab`, v2 dùng `-p compose-rollout-lab-new`.

**Đáp án:** Named volume project-scoped có thể đổi tên và app thấy DB mới/trống. Phải giữ project identity hoặc migration có kiểm soát; không kết luận DB cũ đã mất trước khi inspect.

### Câu 22 — Health tốt nhưng request qua proxy lỗi

App v2 `/healthz` trả 200 nội bộ, nhưng `curl http://127.0.0.1:18080/notes/note-001` trả 502.

**Đáp án:** Health app và end-to-end proxy path khác nhau. Kiểm tra Nginx logs/DNS resolver, network membership, listener/port và user request; không chỉ app health.

### Câu 23 — Khi nào rollback image không an toàn?

**Đáp án:** Khi DB schema/data, queue formats, cache/session formats hoặc external side effects đã thay theo cách app cũ không hiểu. Khi đó cần forward-fix/migration plan hoặc restore đã được đánh giá RPO.

### Câu 24 — Vì sao không scale nhiều app instances cùng SQLite file trong lab?

**Đáp án:** SQLite có locking và filesystem semantics riêng; nhiều writers/containers cùng volume có thể gây contention/khác biệt storage drivers, và lab chưa thiết kế concurrency. Khi cần database nhiều service production, chọn DB/replication/transaction strategy phù hợp.

### Câu 25 — Lab có bảo mật production chưa?

Compose chỉ publish `127.0.0.1:18080`, không có TLS/auth trên API.

**Đáp án:** Chưa. Loopback giảm exposure ở môi trường local, không thay TLS, authentication, authorization, rate limiting, secrets management, security review và kiểm soát remote host. Không public trực tiếp API lab.

### Câu 26 — Backup đã verify integrity nhưng có đủ cho DR không?

**Đáp án:** Chưa. Cần backup retention/off-host copy, encryption, tested restore, app-level consistency và RTO/RPO cùng procedures cho loại DB thật.

## 19. Checklist và rubric nghiệm thu bài thực hành

### 19.1. Checklist trước mỗi lần chuyển image

- [ ] Docker context/daemon và project name chính xác.
- [ ] Bộ Compose files, profiles, `--env-file` và Compose version đã được xác minh.
- [ ] Tag image target đã build/pull, image ID/digest/provenance được ghi nhận.
- [ ] Fallback image còn và chưa bị retag/ghi đè.
- [ ] Dữ liệu thực nằm trong named volume `notes_data` gắn `/data`.
- [ ] App baseline healthy, version đúng và note mốc đọc được.
- [ ] Backup online snapshot đã được copy ra ngoài container.
- [ ] Snapshot được kiểm tra `integrity_check` và đọc dữ liệu thực.
- [ ] Không có migration DB phá tương thích trong lab.
- [ ] Có go/no-go criteria, maintenance window và người phụ trách nếu là hệ thật.
- [ ] Không có thao tác `down -v`/prune image/volume trong rollout.

### 19.2. Checklist sau nâng cấp v2

- [ ] `docker compose config --images` cho app:v2.
- [ ] Running `docker inspect .Config.Image`/image ID đúng v2.
- [ ] App container healthy.
- [ ] Proxy `127.0.0.1:18080` trả HTTP theo yêu cầu.
- [ ] `/version` trả v2, `/features/summary` trả 200.
- [ ] Note v1 được đọc lại nguyên vẹn.
- [ ] Note v2 ghi mới được đọc lại nguyên vẹn.
- [ ] SQLite `PRAGMA integrity_check` trả `ok`.
- [ ] Named volume name/target không đổi.
- [ ] Logs không có repeated 5xx/connection errors ngoài cửa sổ chuyển đổi chấp nhận được.

### 19.3. Checklist cho rollback/failure drill

- [ ] Image `broken` thật sự đang chạy khi negative test bắt đầu.
- [ ] Health gate từ chối image `broken` với bằng chứng rõ, không nhầm lỗi Docker daemon.
- [ ] Rollback `broken → v2` hoàn tất, app healthy và note mới còn.
- [ ] Rollback `v2 → v1` hoàn tất, runtime image/version đúng.
- [ ] `/features/summary` 404 trở lại trên v1.
- [ ] `note-001` (trước upgrade) và `note-003` (sau upgrade) vẫn còn.
- [ ] Không restore snapshot T1 lên live volume trong lab.
- [ ] Nếu đi sai, dừng ghi thử và xem Docker context/project/mount trước khi xóa gì.
- [ ] Có bản ghi command/output, mốc thời gian, kết quả health và DB.
- [ ] Sau lab, `down` giữ data; `down -v` chỉ dùng nếu chủ động xóa đúng project disposable.

### 19.4. Rubric tự chấm 100 điểm

| Nhóm | Điểm | Minh chứng tối thiểu |
| --- | ---: | --- |
| Preflight và image provenance | 15 | Docker context, config, hai image IDs/tags v1/v2 đúng. |
| Baseline dữ liệu v1 | 15 | Health/version v1, note-001 ghi và đọc đúng, volume mount rõ. |
| Backup nhất quán | 15 | SQLite online backup, file copy ngoài container, integrity/readback. |
| Upgrade v1→v2 | 20 | Runtime image v2, health, feature summary, note cũ và mới. |
| Negative drill + quay về v2 | 10 | Image broken bị health gate từ chối, v2 lại healthy. |
| Rollback v2→v1 | 20 | Runtime image v1, feature summary 404, note v1/v2 còn, DB integrity ok. |
| An toàn và tài liệu hóa | 5 | Không xóa volume, có log bằng chứng, biết phân biệt image vs DB restore. |
| **Tổng** | **100** | **Chỉ hoàn thành khi có bằng chứng kiểm tra, không chỉ câu lệnh đã chạy.** |

Một bài được đánh giá **chưa đạt** nếu thiếu bằng chứng dữ liệu sau rollback, xóa named volume trước khi xác minh, hoặc gọi `curl -k`/`restart`/`down -v` để che lỗi thay vì hiểu nguyên nhân. Với production, thêm security/DBA/change approval criteria theo tổ chức.

### 19.5. Tóm lược tư duy vận hành

```text
Build/pull image v2 đã kiểm định
           |
           v
Preflight: context + project + model + artifacts
           |
           v
Backup + verify data baseline
           |
           v
Deploy v2 bằng Compose up
           |
           v
Gate: image? healthy? proxy? old data? new writes?
           |
        +--+--------------------------+
        |                             |
        v                             v
      PASS                           FAIL
        |                             |
        v                             v
  Retain v1 for rollback      Phân loại lỗi/schema/side effects
  Monitor & record             |
                              v
                     Backward compatible?
                          /         \
                         /           \
                        v             v
                       YES           NO/UNKNOWN
                        |             |
                        v             v
                    Image rollback   Incident/forward-fix/
                    giữ DB live      data recovery approval
                        |
                        v
                    Verify cả old/new data
```

Mục tiêu là **đưa dịch vụ về trạng thái đã kiểm chứng và giữ dữ liệu đúng**, không phải làm Docker hết báo đỏ bằng bất kỳ phương tiện nào.

## 20. Tài liệu tham khảo

- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/) — recreate, `--no-deps`, `--wait`, `--wait-timeout` và lifecycle.
- [Docker Docs — docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/) — giới hạn khi thay image/config.
- [Docker Docs — docker compose images](https://docs.docker.com/reference/cli/docker/compose/images/) — inspect images gắn với Compose containers.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — effective model, image references và biến nội suy.
- [Docker Docs — docker compose cp](https://docs.docker.com/reference/cli/docker/compose/cp/) — copy file giữa service container và host.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — named volume retention và rủi ro `down -v`.
- [Docker Docs — docker compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/) — pull image không tự recreate container.
- [Docker Docs — docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/) — build services khi có `build`.
- [Docker Docs — Compose services](https://docs.docker.com/reference/compose-file/services/) — `image`, `pull_policy`, `healthcheck`, `restart`, `stop_grace_period` và `depends_on`.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/) — named volumes, lifecycle và external volumes.
- [Docker Docs — Docker volumes](https://docs.docker.com/engine/storage/volumes/) — data persistence ngoài container writable layer.
- [Docker Docs — Control startup order](https://docs.docker.com/compose/how-tos/startup-order/) — `service_healthy` và giới hạn startup dependencies.
- [Docker Docs — networking in Compose](https://docs.docker.com/compose/how-tos/networking/) — service DNS và container IP có thể đổi sau recreate.
- [Docker Docs — Compose interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/) — env source/precedence, `.env` và `--env-file`.
- [Docker Docs — Image tags and digests](https://docs.docker.com/dhi/core-concepts/digests/) — image identity và immutability.
- [Docker Docs — Pruning unused resources](https://docs.docker.com/engine/manage-resources/pruning/) — ảnh hưởng toàn daemon và cleanup risk.
- [SQLite — Backup API](https://www.sqlite.org/backup.html) — snapshot SQLite nhất quán khi DB live.
- [Python documentation — sqlite3 Connection.backup](https://docs.python.org/3/library/sqlite3.html#sqlite3.Connection.backup) — API backup dùng trong lab.
- [SQLite — PRAGMA integrity_check](https://www.sqlite.org/pragma.html#pragma_integrity_check) — kiểm tra cấu trúc database.
- [Nginx documentation — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — proxy_pass và upstream requests.
- [Nginx documentation — resolver](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver) — DNS resolution và cache validity.
- [PostgreSQL documentation — Backup and Restore](https://www.postgresql.org/docs/current/backup.html) — quy trình riêng cho DB production.
- [Redis documentation — Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — RDB/AOF và giới hạn khi giữ dữ liệu bền vững.
