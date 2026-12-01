# Quản lý dữ liệu lưu bền vững riêng theo từng thành phần

## Mục tiêu và bối cảnh

Trong chương **Ứng dụng nhiều tầng** của module **DEVOPS_DOCKER_COMPOSE**, một ứng dụng thường gồm nhiều container có chức năng rất khác nhau: reverse proxy đón HTTP, API xử lý nghiệp vụ, PostgreSQL lưu bản ghi, Redis giữ cache và một thư mục chứa file người dùng tải lên. Docker Compose giúp khai báo các service, network, volume, biến môi trường, secret và healthcheck trong cùng một mô hình.

Vấn đề cốt lõi: **không phải thành phần nào cũng cần lưu dữ liệu bền vững, và những thành phần cần lưu dữ liệu không nên dùng chung một vùng lưu trữ tùy tiện**.

Nếu gắn cùng một thư mục host vào database và API, hoặc để file upload chỉ nằm trong writable layer của container, hệ thống có thể gặp những lỗi khó phát hiện:

- Recreate API làm mất file người dùng đã tải lên.
- Reset Redis để thử cache lại vô tình xóa luôn dữ liệu giao dịch PostgreSQL.
- Backup PostgreSQL thành công nhưng mất file đính kèm vì chúng nằm ở volume khác.
- Nâng image database mà quên kiểm tra đường dẫn data directory.
- Dùng `down --volumes` để dọn môi trường rồi xóa cả dữ liệu cần giữ.
- Chạy hai bản sao cùng Compose file với tên volume cố định và khiến dữ liệu test dùng lẫn dữ liệu thật.

Sau bài học, bạn sẽ có thể:

1. Phân loại dữ liệu theo tầng: **stateless, dữ liệu nghiệp vụ bền vững, file bền vững, cache có thể tái tạo, log và secrets**.
2. Thiết kế **volume riêng cho từng owner** thay vì chia sẻ tùy tiện giữa các container.
3. Phân biệt writable layer, named volume, bind mount, anonymous volume, external volume và dữ liệu được lưu ở dịch vụ ngoài Docker.
4. Hiểu vòng đời dữ liệu khi `stop`, `restart`, `up --force-recreate`, `down` và `down --volumes`.
5. Dựng stack bốn service **Nginx gateway → Python API → PostgreSQL + Redis**, dùng hai named volume tách biệt.
6. Chứng minh bằng phép thử rằng bản ghi database và file upload vẫn còn sau recreate/down, còn cache Redis trong lab sẽ mất khi restart.
7. Kiểm tra project name, đường dẫn volume, quyền ghi, backup, restore và mức độ nhất quán giữa các tầng.
8. Nhận biết tại sao **volume là cơ chế lưu dữ liệu, không tự là backup, replication hoặc migration**.

**Nguyên tắc thiết kế:** Hãy hỏi `ai là chủ sở hữu dữ liệu?`, `dữ liệu có thể tạo lại không?`, `khi xóa/recreate một service thì dữ liệu nào phải còn?` trước khi viết từng dòng `volumes:`.

## 1. Nhìn theo luồng dữ liệu, không chỉ danh sách container

Một kiến trúc nhiều tầng đơn giản:

~~~mermaid
flowchart LR
    U["Người dùng"] --> G["gateway / Nginx<br/>không giữ state nghiệp vụ"]
    G --> A["app / Python API"]
    A --> D["db / PostgreSQL<br/>dữ liệu giao dịch"]
    A --> R["cache / Redis<br/>dữ liệu có thể tạo lại"]
    A --> F["uploads_data<br/>file do người dùng gửi"]
    D --> V["postgres_data<br/>named volume độc lập"]
~~~

Trong sơ đồ, **PostgreSQL** là tác giả có thẩm quyền đối với bản ghi, **uploads volume** giữ nội dung file, còn **Redis** chỉ lưu dữ liệu đệm có thể tạo lại. Gateway không sở hữu dữ liệu nghiệp vụ.

Một tên Compose project có thể quản lý cả bốn service, nhưng điều đó **không đồng nghĩa chúng phải dùng chung một volume**.

| Thành phần | Dữ liệu điển hình | Có cần giữ qua recreate? | Nơi lưu gợi ý | Điều không nên làm |
| --- | --- | --- | --- | --- |
| Gateway/reverse proxy | Cấu hình route, trạng thái kết nối ngắn hạn | Không cần lưu state nghiệp vụ | Cấu hình từ image hoặc bind/config read-only | Lưu file upload hay database vào writable layer của gateway |
| API/worker | Code, biến cấu hình, bộ nhớ xử lý | Code có thể build lại; state nghiệp vụ phải ở nơi khác | Image + configs/secrets + kết nối DB | Giữ bản ghi giao dịch trong RAM hoặc writable layer |
| Database | Bảng, index, WAL, metadata | **Có, bắt buộc** | Named volume hoặc dịch vụ DB có lưu trữ được quản trị | Dùng chung PGDATA với container khác, xóa volume để sửa lỗi app |
| File upload | Ảnh, PDF, tệp người dùng | **Có, nếu chưa chuyển sang object storage** | Named volume riêng, bind mount có quản lý hoặc object storage | Để file trong `/tmp` hay filesystem ephemeral của API |
| Cache Redis | Key/TTL/session cache có thể tái tạo | Tùy yêu cầu nghiệp vụ | Không persistence cho cache thuần; volume riêng nếu cần giữ | Dùng cache làm nguồn duy nhất của dữ liệu quan trọng |
| Log/metrics | Log request, số liệu, trace | Có chính sách lưu giữ riêng | Docker logging driver/collector/monitoring | Coi container logs là backup dữ liệu |
| Secrets | Mật khẩu, token, private key | Có vòng đời quản trị riêng | Secret manager hoặc Compose secrets được bảo vệ | Đưa vào Git, cùng volume public uploads hoặc log |

**Một chú ý quan trọng:** Redis không phải lúc nào cũng là cache có thể xóa. Nếu dùng Redis làm queue, stream, session store quan trọng hoặc primary datastore, nó có thể **cần persistence và backup riêng**. Trong bài lab, Redis được chủ động cấu hình là **cache có thể tạo lại**, không dùng để giữ dữ liệu có giá trị duy nhất.

## 2. Các lớp lưu trữ trong Docker khác nhau thế nào?

### 2.1. Writable layer của container

Khi ứng dụng chạy:

~~~python
with open("/tmp/upload.bin", "wb") as f:
    f.write(b"example")
~~~

và `/tmp` không nằm trên mount bền vững, file thường vào **writable layer của container**. Nó tồn tại qua việc stop/start cùng container nhưng **có thể mất khi container bị xóa hoặc recreate**.

Đây là nơi phù hợp cho dữ liệu tạm, không phải dữ liệu người dùng cần giữ.

Một câu hỏi kiểm thử quan trọng: *Nếu tôi chạy `docker compose up -d --force-recreate app` thì file này còn không?* Nếu không chắc, thiết kế lưu trữ chưa đủ rõ.

### 2.2. Named volume

Trong Compose:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - postgres_data:/var/lib/postgresql/data

volumes:
  postgres_data:
~~~

`postgres_data` là tên **logical volume** của model. Docker Engine quản lý vùng dữ liệu này bên ngoài writable layer của container. Sau khi thay container DB nhưng gắn lại đúng volume, dữ liệu **vẫn còn**, miễn database và format dữ liệu tương thích.

Named volume có thể được dùng lại qua nhiều lần `up/down` của **cùng project**, nhưng không tự có backup hoặc replication sang host khác.

### 2.3. Bind mount

Ví dụ:

~~~yaml
services:
  gateway:
    image: nginx:stable-alpine
    volumes:
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
~~~

Đây là **bind mount** file host để cung cấp cấu hình cho Nginx. Phần `:ro` giới hạn việc ghi từ container vào mount. Đường dẫn tương đối thường được giải quyết theo cơ chế base path của Compose file.

Bind mount cũng có thể chứa dữ liệu nghiệp vụ, nhưng bạn phải tự quản lý quyền host, bố cục thư mục, backup, security và khả năng di chuyển môi trường. Không nên dùng bind mount tùy tiện nếu một named volume đơn giản đã đáp ứng lab.

### 2.4. Anonymous volume

Một volume không có tên logical rõ ràng có thể được tạo bởi khai báo mount hoặc chỉ thị `VOLUME` của image. Nó có thể còn trên Docker Engine sau một số thao tác, nhưng **không có tên ổn định dễ dùng lại theo Compose project như named volume**.

Vì vậy, dữ liệu cần bảo toàn nên có tên và ownership rõ. **Đừng dựa vào anonymous volume để bảo vệ database** chỉ vì nó tồn tại sau `down`.

### 2.5. External volume và storage bên ngoài

Một volume đã được tạo/được quản lý ở ngoài project có thể khai báo:

~~~yaml
volumes:
  shared_data:
    external: true
    name: explicitly-managed-volume
~~~

Compose sử dụng tài nguyên có sẵn; `down --volumes` **không xóa external volume** theo quy tắc Compose. Nhưng `external: true` không đồng nghĩa volume đã được backup, mã hóa hoặc an toàn khi nhiều service cùng ghi.

Ngoài Docker volumes, một ứng dụng thật có thể lưu file trên object storage (S3-compatible, cloud blob storage), database trên dịch vụ managed DB, hoặc dữ liệu trên storage driver được quản trị riêng. Khi đó Compose quản lý **client/config/network**, không nhất thiết sở hữu vòng đời dữ liệu.

## 3. Nguyên tắc một chủ sở hữu cho mỗi vùng dữ liệu

Tách storage theo **mục đích và quyền ghi**:

~~~yaml
volumes:
  postgres_data:
  uploads_data:
~~~

- `db` mount **`postgres_data`** vào đúng data directory PostgreSQL.
- `app` mount **`uploads_data`** vào thư mục file do ứng dụng sở hữu.
- `gateway` **không** mount hai volume ấy.
- `cache` **không** mount một trong hai; cache trong lab có thể được tái tạo.

| Vùng lưu trữ | Writer hợp lệ trong lab | Reader hợp lệ | Cách backup | Reset độc lập? |
| --- | --- | --- | --- | --- |
| `postgres_data` | PostgreSQL process | Ứng dụng qua SQL/TCP, không đọc file PGDATA trực tiếp | `pg_dump`, backup phù hợp DB, snapshot nhất quán | Chỉ khi xác nhận được phép phá hủy dữ liệu DB |
| `uploads_data` | Python API | API; gateway chỉ truy cập qua HTTP API | Archive/snapshot file có kiểm soát | Chỉ khi file upload không còn giá trị |
| Redis RAM | Redis server | API qua giao thức Redis | Không cần backup nếu cache tạo lại được | Có, dự kiến khi Redis restart |
| Config `nginx.conf` | Người quản trị/source control | Nginx read-only | Git/release artifacts đã review | Deploy lại từ nguồn đáng tin |

Một network dùng chung **không cấp quyền ghi trực tiếp lên volume**. API nên trao đổi với PostgreSQL qua `db:5432`, **không mount `postgres_data` vào app** rồi tự mở/sửa các file database. Nhiều tiến trình sửa PGDATA ngoài cơ chế PostgreSQL có thể gây hỏng dữ liệu.

### Không chia sẻ volume chỉ để “tiện truy cập”

Ví dụ **không nên làm**:

~~~yaml
services:
  app:
    image: python:3.12-alpine
    volumes:
      - all_data:/data

  db:
    image: postgres:17-alpine
    volumes:
      - all_data:/var/lib/postgresql/data

volumes:
  all_data:
~~~

Nếu hai service mount **cùng một volume root** vào các đường dẫn khác nhau, chúng có thể thấy/sửa những file của nhau. Trong ví dụ này, API có thể vô tình ghi vào dữ liệu PostgreSQL, làm sai ownership và tăng rủi ro mất dữ liệu.

**Giải pháp:** dùng `postgres_data` và `uploads_data` riêng, hoặc một kiến trúc storage có subpath và chính sách ownership được thiết kế có chủ đích. Với database, tốt nhất là tránh chia sẻ data directory cho một service không phải database.

## 4. Gắn storage với vòng đời đúng của từng tầng

| Lệnh/tác động | Gateway/App container | PostgreSQL data trên named volume | File trên uploads named volume | Cache không persistence trong lab |
| --- | --- | --- | --- | --- |
| `docker compose stop` | Dừng, container còn | Giữ | Giữ | Bộ nhớ RAM mất khi cache process dừng |
| `docker compose start` | Chạy lại container cũ | Giữ | Giữ | Redis khởi động với cache rỗng |
| `docker compose restart app` | Restart process app | Không đụng volume DB | Giữ file upload | Redis không bị reset nếu không restart nó |
| `docker compose up -d --force-recreate app` | App container mới | Vẫn trên DB service/volume | Vẫn mount đúng volume | Không mất nếu Redis không bị recreate |
| `docker compose down` rồi `up -d` | Container mới | **Giữ named volume** mặc định | **Giữ named volume** mặc định | Redis RAM được tạo mới nên cache rỗng |
| `docker compose down --volumes` | Gỡ container/network | **Có thể xóa** named volume DB | **Có thể xóa** named volume uploads | Cache rỗng vì container bị gỡ |
| Đổi project name `-p` | Thường là tập container khác | Thường là **volume khác** nếu không dùng tên external/fixed | Thường là **volume khác** | Cache độc lập |

**Không gọi `down --volumes` chỉ vì cần triển khai phiên bản API mới.** Nó là thao tác có khả năng xóa dữ liệu chứ không phải cách “restart sạch” vô hại.

### Vấn đề đường dẫn và version của image

Trong bài lab dùng `postgres:17-alpine` với `postgres_data:/var/lib/postgresql/data`. Với những **major version** khác, đường dẫn mặc định/PGDATA hoặc chiến lược nâng cấp có thể thay đổi. Đặc biệt image PostgreSQL 18+ có quy ước volume khác mà bạn cần đối chiếu tài liệu của tag cụ thể.

Dữ liệu trong volume **không tự được nâng schema hoặc định dạng** chỉ vì image được đổi tag. Cần quy trình migration/upgrade riêng, backup và kiểm thử khôi phục.

## 5. Những ranh giới cần bảo vệ ngoài volume

Một thiết kế nhiều tầng thường nên có:

~~~mermaid
flowchart LR
    H["Host: 127.0.0.1:18241"] --> G["gateway<br/>network edge"]
    G --> A["app<br/>network edge + data"]
    A --> D["db<br/>network data"]
    A --> C["cache<br/>network data"]
    D --- V["postgres_data"]
    A --- U["uploads_data"]
~~~

Trong đó:

- `gateway` được publish lên **loopback của Docker host** (lab).
- `app` ở cả `edge` và `data`; gọi `db` và `cache` bằng **service name**.
- `db` và `cache` chỉ ở mạng `data`, không publish cổng ra host.
- Mạng `data` có thể dùng `internal: true` để giảm kết nối mặc định ra bên ngoài.
- Password PostgreSQL được cấp qua `secrets`, không đặt trực tiếp trong YAML.

**Giới hạn:** `internal: true` không phải tường bảo mật tuyệt đối. Service `app` có hai network vẫn có thể dùng mạng không internal `edge` để egress; quyền Docker Engine/host vẫn phải được quản lý. Các network cũng **không thay thế** chính sách database user, file permissions, secrets và firewall.

## 6. Lab bốn service: dữ liệu DB, uploads và cache có vòng đời khác nhau

Bài lab tạo một API nhỏ với **chỉ Python standard library**. API dùng PostgreSQL client `psql` cho truy vấn SQL demo và giao thức Redis đơn giản qua socket; Nginx reverse proxy đưa HTTP từ host tới app. Chương trình **không dùng thư viện framework hoặc connection pool**, để dễ thấy dữ liệu nằm ở đâu.

**Mục tiêu của lab:** tạo một bản ghi PostgreSQL, lưu một file nhỏ và đặt một cache key; sau đó recreate/dừng từng tầng để kiểm tra loại dữ liệu nào còn.

**Điều kiện:** Docker Engine/Desktop, Docker Compose V2, có thể pull `nginx:stable-alpine`, `python:3.12-alpine`, `postgres:17-alpine`, `redis:7-alpine`; build image app cần tải package Alpine `postgresql-client`. Cổng TCP `18241` trên Docker host còn trống. Chỉ dùng dữ liệu/mật khẩu demo, không triển khai lab công khai lên Internet.

### 6.1. Cấu trúc thư mục

~~~text
tiered-data-lab/
├── compose.yaml
├── nginx.conf
├── .gitignore
├── .private/
│   └── db_password
├── initdb/
│   └── 01_schema.sql
└── app/
    ├── Dockerfile
    └── app.py
~~~

Ở thư mục gốc lab, có thể tạo các thư mục bằng shell POSIX:

~~~bash
mkdir -p .private initdb app
printf '%s\n' 'demo-password-only-never-production' > .private/db_password
~~~

Trên PowerShell, dùng editor để tạo file UTF-8 và đảm bảo không sinh khoảng trắng/ký tự khác ngoài ý muốn. File demo dùng cho bài này **không phải credential production**.

`.gitignore`:

~~~gitignore
.private/
.env.local
backups/
~~~

`.gitignore` chỉ giảm nguy cơ commit nhầm file chưa được track; nó **không xóa secret đã commit** khỏi lịch sử Git và không mã hóa dữ liệu trên host.

### 6.2. SQL bootstrap: `initdb/01_schema.sql`

~~~sql
CREATE SCHEMA IF NOT EXISTS lab;

CREATE TABLE IF NOT EXISTS lab.notes (
    note_id UUID PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Image `postgres:17-alpine` chính thức chạy các file SQL được hỗ trợ trong `/docker-entrypoint-initdb.d` **khi khởi tạo một cluster mới**. Khi named volume đã có PostgreSQL cluster, đổi file này **không tự áp dụng thay đổi schema** lên dữ liệu cũ.

Trong hệ thống thật, dùng migration có version thay vì sửa init script rồi mong nó chạy lại khi recreate.

### 6.3. Cấu hình Nginx: `nginx.conf`

~~~nginx
server {
    listen 80;
    server_name _;

    client_max_body_size 8k;

    location / {
        proxy_pass http://app:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
    }
}
~~~

Nginx chuyển request tới service name `app` qua network `edge`. File cấu hình được bind **read-only**; không cần một named volume để lưu state HTTP gateway.

**Lưu ý:** Nginx có thể giữ địa chỉ IP đã resolve cho upstream khi khởi động. Trong lab, nếu recreate `app`, ta sẽ tạo lại `gateway` để tránh upstream trỏ vào IP cũ. Trong hệ thống thật, nên dùng cấu hình DNS/re-resolution hoặc mô hình service discovery phù hợp với proxy đã chọn.

### 6.4. Image API: `app/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

RUN apk add --no-cache postgresql-client

WORKDIR /opt/demo
COPY app.py /opt/demo/app.py

EXPOSE 8000
CMD ["python", "-u", "/opt/demo/app.py"]
~~~

`postgresql-client` cung cấp `psql`. API gọi `psql` một lần cho mỗi truy vấn của lab. Cách này **không tối ưu cho production** vì tạo process mới, khó tối ưu transaction và connection pooling; ứng dụng thật nên dùng driver PostgreSQL hỗ trợ **parameterized queries, pooling, quyền DB tối thiểu, retry và transaction**.

### 6.5. API Python: `app/app.py`

~~~python
import os
import socket
import subprocess
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

UPLOAD_DIR = Path("/srv/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

DB_PASSWORD = Path("/run/secrets/db_password").read_text(
    encoding="utf-8"
).strip()
if not DB_PASSWORD:
    raise RuntimeError("database password is missing")

PGHOST = os.environ.get("PGHOST", "db")
PGUSER = os.environ.get("PGUSER", "labuser")
PGDATABASE = os.environ.get("PGDATABASE", "labdb")
REDIS_HOST = os.environ.get("REDIS_HOST", "cache")


def db_query(sql):
    env = os.environ.copy()
    env["PGPASSWORD"] = DB_PASSWORD
    result = subprocess.run(
        [
            "psql", "-X", "-w", "-v", "ON_ERROR_STOP=1",
            "-h", PGHOST, "-U", PGUSER, "-d", PGDATABASE,
            "-At", "-c", sql
        ],
        env=env,
        text=True,
        capture_output=True,
        timeout=4,
        check=True,
    )
    return result.stdout.strip()


def redis_command(*parts):
    payload = ("*" + str(len(parts)) + "\r\n").encode()
    for part in parts:
        encoded = part.encode("utf-8")
        payload += (
            b"$" + str(len(encoded)).encode() + b"\r\n"
            + encoded + b"\r\n"
        )

    with socket.create_connection((REDIS_HOST, 6379), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(payload)
        reader = conn.makefile("rb")
        first = reader.readline()
        if first.startswith(b"+"):
            return first[1:].strip().decode("utf-8")
        if first.startswith(b"$"):
            length = int(first[1:].strip())
            if length < 0:
                return None
            return reader.read(length).decode("utf-8")
        raise OSError("unexpected Redis reply")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Không in header, cookie hoặc request body trong lab.
        pass

    def reply(self, status, message):
        body = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/healthz":
            self.reply(200, "alive\n")
            return

        try:
            if self.path == "/readyz":
                db_query("SELECT COUNT(*) FROM lab.notes;")
                self.reply(200, "ready\n")
            elif self.path == "/db":
                count = db_query("SELECT COUNT(*) FROM lab.notes;")
                self.reply(200, "notes=" + count + "\n")
            elif self.path == "/uploads":
                count = sum(
                    1 for item in UPLOAD_DIR.glob("*.bin")
                    if item.is_file()
                )
                self.reply(200, "uploads=" + str(count) + "\n")
            elif self.path == "/cache":
                value = redis_command("GET", "demo:marker")
                self.reply(200, "cache=" + (value or "missing") + "\n")
            else:
                self.reply(404, "not-found\n")
        except (OSError, ValueError, subprocess.SubprocessError):
            self.reply(503, "dependency-unavailable\n")

    def do_POST(self):
        try:
            if self.path == "/db":
                # UUID sinh ở server, không lấy SQL từ request.
                note_id = str(uuid.uuid4())
                db_query(
                    "INSERT INTO lab.notes (note_id) VALUES "
                    + "('" + note_id + "'::uuid);"
                )
                self.reply(201, "note-created\n")
            elif self.path == "/uploads":
                try:
                    size = int(self.headers.get("Content-Length", "0"))
                except ValueError:
                    self.reply(400, "invalid-length\n")
                    return

                if not 1 <= size <= 4096:
                    self.reply(413, "invalid-size\n")
                    return

                body = self.rfile.read(size)
                if len(body) != size:
                    self.reply(400, "incomplete-body\n")
                    return

                # Tên file do server sinh, không dùng path từ client.
                target = UPLOAD_DIR / (uuid.uuid4().hex + ".bin")
                with target.open("xb") as output:
                    output.write(body)
                self.reply(201, "upload-created\n")
            elif self.path == "/cache":
                redis_command("SET", "demo:marker", "warm")
                self.reply(201, "cache-updated\n")
            else:
                self.reply(404, "not-found\n")
        except (OSError, ValueError, subprocess.SubprocessError):
            self.reply(503, "dependency-unavailable\n")


print("app: HTTP listening on :8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Chú thích kỹ thuật:

- `POST /db` tạo một hàng chỉ gồm UUID do **server sinh**, không ghép dữ liệu người dùng vào SQL. Đây vẫn chỉ là code demo; production phải dùng **SQL parameter binding** và driver chuyên dụng.
- `POST /uploads` giới hạn body tối đa **4 KiB**, tạo tên file ngẫu nhiên từ server rồi ghi vào **`/srv/uploads`**. Không chấp nhận filename hoặc path từ request nên tránh dạng path traversal đơn giản.
- `POST /cache` đặt một key cố định `demo:marker` trong Redis. Đây là dữ liệu **có thể tạo lại**.
- `GET /db`, `GET /uploads`, `GET /cache` dùng để quan sát độc lập từng lớp storage.
- `/healthz` chỉ báo tiến trình còn phục vụ HTTP; `/readyz` truy vấn bảng PostgreSQL để xác minh DB/schema cần thiết.
- `psql` nhận password qua **environment của process con**, lấy từ file secret, không từ query string hay command argument. Đây là mức minh họa; process có quyền cao vẫn có thể quan sát environment. Với production, sử dụng driver và cơ chế credentials an toàn.
- Code không có authentication, rate limit, transaction giữa database và file, quét virus, quota hay cơ chế backup. **Không sử dụng như server upload production.**

### 6.6. Tạo `compose.yaml` tách storage theo service

~~~yaml
name: tiered-data-lab

services:
  gateway:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18241:80"
    volumes:
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
    networks:
      - edge
    depends_on:
      app:
        condition: service_healthy

  app:
    build:
      context: ./app
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGUSER: labuser
      PGDATABASE: labdb
      REDIS_HOST: cache
    secrets:
      - db_password
    volumes:
      - uploads_data:/srv/uploads
    networks:
      - edge
      - data
    depends_on:
      db:
        condition: service_healthy
      cache:
        condition: service_started
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import sys
          import urllib.request
          try:
              urllib.request.urlopen(
                  "http://127.0.0.1:8000/healthz", timeout=2
              )
          except Exception:
              sys.exit(1)
      interval: 10s
      timeout: 3s
      retries: 4
    stop_grace_period: 10s

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: labuser
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./initdb:/docker-entrypoint-initdb.d:ro
    networks:
      - data
    healthcheck:
      test:
        - CMD-SHELL
        - "pg_isready -h 127.0.0.1 -U labuser -d labdb"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s
    stop_grace_period: 20s

  cache:
    image: redis:7-alpine
    # Cache thuần: không ghi snapshot RDB, không ghi AOF.
    command: ["redis-server", "--save", "", "--appendonly", "no"]
    networks:
      - data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 3s
      retries: 4

networks:
  edge:
  data:
    internal: true

volumes:
  postgres_data:
  uploads_data:

secrets:
  db_password:
    file: ./.private/db_password
~~~

Đọc lại sơ đồ quyền lưu trữ:

| Service | Mount chứa dữ liệu nghiệp vụ | Biến/secret quan trọng | Network |
| --- | --- | --- | --- |
| `gateway` | **Không**; chỉ `nginx.conf` read-only | Không cần mật khẩu DB | `edge` |
| `app` | **`uploads_data:/srv/uploads`** | Được cấp `db_password` để kết nối SQL | `edge` + `data` |
| `db` | **`postgres_data:/var/lib/postgresql/data`**, init SQL read-only | Được cấp cùng `db_password` | `data` |
| `cache` | **Không có named volume cho cache** | Không nhận DB secret | `data` |

**Quan trọng:** Có cùng file secret password giữa `app` và `db` không có nghĩa cả hai dùng chung **volume dữ liệu**. Secret là dữ liệu cấu hình nhạy cảm được cấp theo service; `postgres_data` và `uploads_data` là vùng lưu trữ nghiệp vụ với vòng đời riêng.

**Nên biết:** Redis image có thể khai báo vị trí `/data` dưới dạng volume của image, từ đó Docker tạo **anonymous volume** tùy cấu hình. Nhưng ở lab này RDB và AOF đều đã tắt, nên Redis không lưu key cache xuống đó. Kết quả `demo:marker` không được bảo toàn qua restart process.

## 7. Thực hành kiểm chứng từng loại dữ liệu

### Bước 1: Kiểm tra cấu hình trước khi khởi động

Trong thư mục `tiered-data-lab`:

~~~bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --volumes
docker compose config
~~~

Xác nhận:

- Có `gateway`, `app`, `db`, `cache`.
- Có đúng hai **named volume chủ đích**: `postgres_data`, `uploads_data`.
- Database có data mount tại `/var/lib/postgresql/data` theo **PostgreSQL 17**.
- App chỉ có upload data mount, không mount PGDATA.
- Redis **không gắn** một trong hai named volume này.
- Chỉ `gateway` publish cổng `127.0.0.1:18241`.
- `db`, `cache` không publish host port.
- `gateway` chỉ ở `edge`, `db` và `cache` chỉ ở `data`.
- `app` ở cả hai network, giúp kết nối các tầng.
- File secret và script init thực sự tồn tại ở các đường dẫn host phù hợp.

`config` hợp lệ không bảo đảm rằng image build được, quyền mount hợp lệ hoặc cổng host còn trống. Những lỗi này phải được kiểm tra khi `up`.

### Bước 2: Build và chạy stack

~~~bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=40 db app gateway cache
~~~

Trình tự dự kiến: Redis khởi động; PostgreSQL init cluster/schema và đạt healthy; app chạy sau các dependency; gateway chờ app healthcheck trước khi start.

Kiểm tra qua gateway trên **Docker host**:

~~~bash
curl -i http://127.0.0.1:18241/healthz
curl -i http://127.0.0.1:18241/readyz
curl -i http://127.0.0.1:18241/db
curl -i http://127.0.0.1:18241/uploads
curl -i http://127.0.0.1:18241/cache
~~~

Nếu đây là volume mới và chưa có dữ liệu:

~~~text
/db       -> notes=0
/uploads  -> uploads=0
/cache    -> cache=missing
~~~

Các endpoint trả chuỗi đơn giản, không dùng JSON hay HTTP authentication. Nếu thấy `503`, đọc `docker compose ps` và log để phân biệt database chưa sẵn sàng, schema chưa tạo hay cache chưa thể kết nối.

### Bước 3: Ghi một dữ liệu ở mỗi tầng

~~~bash
# 1. Một bản ghi transaction trong PostgreSQL
curl -i -X POST http://127.0.0.1:18241/db

# 2. Một file upload lưu trên named volume của app
curl -i -X POST --data-binary 'hello-file'   http://127.0.0.1:18241/uploads

# 3. Một giá trị cache cố ý không bền vững
curl -i -X POST http://127.0.0.1:18241/cache
~~~

Kiểm tra lại:

~~~bash
curl http://127.0.0.1:18241/db
curl http://127.0.0.1:18241/uploads
curl http://127.0.0.1:18241/cache
~~~

Kết quả kỳ vọng, nếu bạn chỉ gọi mỗi lệnh POST **một lần**:

~~~text
notes=1
uploads=1
cache=warm
~~~

Nếu chạy POST nhiều lần, số bản ghi/file sẽ tăng tương ứng. API sinh UUID riêng cho mỗi lần ghi. Đây là **dữ liệu test**, không chứa thông tin người dùng thật.

Xác minh trực tiếp database mà không mount PGDATA vào app:

~~~bash
docker compose exec db psql -U labuser -d labdb -Atc   "SELECT COUNT(*) FROM lab.notes;"
~~~

Kết quả kỳ vọng `1`. Trong lab, kết nối `psql` từ bên trong container PostgreSQL qua Unix socket cục bộ dùng cấu hình xác thực của image; app vẫn kết nối từ container khác qua TCP với password.

### Bước 4: Kiểm tra named volumes và mount thực tế

Liệt kê:

~~~bash
docker compose config --volumes
docker volume ls --filter "label=com.docker.compose.project=tiered-data-lab"
docker compose ps -q db
docker compose ps -q app
~~~

Dùng **container ID thật** từ `ps -q`, rồi xem mount:

~~~bash
docker inspect --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}' <DB_ID>
docker inspect --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}' <APP_ID>
~~~

Trên Docker Engine thông dụng, named volumes sẽ có tên vật lý theo project, ví dụ:

~~~text
tiered-data-lab_postgres_data -> /var/lib/postgresql/data
tiered-data-lab_uploads_data  -> /srv/uploads
~~~

Đường dẫn vật lý thật khác tùy Docker context/volume driver; đừng giả định dữ liệu nằm dưới thư mục hiện hành của Compose trên host.

**Kiểm tra ownership:** DB chỉ mount `postgres_data`; app chỉ mount `uploads_data`. Đó là điểm kiểm chứng quan trọng hơn việc hai volume có tên gần giống nhau.

### Bước 5: Tạo lại **app** và **gateway**, giữ DB và cache

Để chứng minh code/app container có thể thay đổi mà không xóa dữ liệu:

~~~bash
docker compose up -d --no-deps --force-recreate app
docker compose up -d --no-deps --force-recreate gateway
docker compose ps
~~~

`--no-deps` ở đây ngăn việc `up` thêm các dependency không được target vào lần recreate. Gateway được recreate sau app để làm mới việc resolve service name `app` nếu proxy đã lưu IP cũ.

Kiểm tra:

~~~bash
curl http://127.0.0.1:18241/db
curl http://127.0.0.1:18241/uploads
curl http://127.0.0.1:18241/cache
~~~

Dự kiến vẫn có:

~~~text
notes=1
uploads=1
cache=warm
~~~

Vì:

- PostgreSQL và `postgres_data` không bị recreate/xóa.
- Container app mới gắn lại **cùng `uploads_data`**.
- Redis vẫn chạy và chưa mất key trong RAM.

Nếu DB count hoặc uploads count về 0, kiểm tra **project name**, tên volume, mount target và việc bạn có vô tình dùng `down -v` hoặc Compose context khác không.

### Bước 6: Restart riêng Redis để chứng minh cache mất mà dữ liệu bền vững vẫn còn

~~~bash
docker compose restart cache
docker compose ps
curl http://127.0.0.1:18241/cache
curl http://127.0.0.1:18241/db
curl http://127.0.0.1:18241/uploads
~~~

Redis của lab chạy với `--save ""` và `--appendonly no`, vì vậy key `demo:marker` chỉ ở RAM và sẽ mất khi Redis process restart.

Kết quả kỳ vọng:

~~~text
cache=missing
notes=1
uploads=1
~~~

Nếu request đến quá sớm khi Redis chưa sẵn sàng, endpoint cache có thể tạm trả HTTP 503. Hãy kiểm tra `docker compose ps`/healthcheck và thử lại sau khi Redis healthy. **Không xóa PostgreSQL volume để khắc phục cache connection error.**

Thử lại:

~~~bash
curl -i -X POST http://127.0.0.1:18241/cache
curl http://127.0.0.1:18241/cache
~~~

Giá trị `cache=warm` xuất hiện trở lại. Đó là ý nghĩa “**cache có thể tạo lại**”.

### Bước 7: `down` toàn bộ stack rồi `up` lại

~~~bash
docker compose down
docker volume ls --filter "label=com.docker.compose.project=tiered-data-lab"
docker compose up -d
docker compose ps
~~~

`down` gỡ container/network nhưng mặc định **không xóa named volumes**. Kiểm tra:

~~~bash
curl http://127.0.0.1:18241/db
curl http://127.0.0.1:18241/uploads
curl http://127.0.0.1:18241/cache
~~~

Dự kiến:

~~~text
notes=1
uploads=1
cache=missing
~~~

Hãy hiểu kết quả theo **vòng đời lưu trữ**, không theo việc container ID đã đổi:

- Database có cluster cũ trên `postgres_data`, nên bảng và bản ghi còn.
- API có thể mới nhưng mount lại `uploads_data`, nên file còn.
- Redis process mới có RAM rỗng và không được cấu hình ghi key ra storage.

Nếu bạn đã tạo thêm dữ liệu ở bước trước, các số đếm DB/uploads lớn hơn 1 là đúng.

### Bước 8: Điều gì xảy ra khi cố ý xóa named volumes?

**Chỉ trong lab mà bạn chấp nhận mất toàn bộ dữ liệu**, có thể dùng:

~~~bash
docker compose down --volumes
docker compose up -d
~~~

Lệnh `down --volumes` có thể xóa cả `postgres_data` và `uploads_data`, không chỉ cache. PostgreSQL sẽ khởi tạo cluster mới theo init SQL, còn thư mục uploads gắn volume mới trống.

Kết quả sau reset thường trở về:

~~~text
notes=0
uploads=0
cache=missing
~~~

**Không chạy bước này trên dữ liệu cần giữ.** Đây là thao tác có tính phá hủy. Nó cũng không xóa file nguồn `./initdb/01_schema.sql`, `./nginx.conf`, source app hay `.private/db_password` trên host. Muốn xóa/thu hồi credential cần quy trình riêng.

## 8. Chính sách lưu bền vững phải tách theo yêu cầu nghiệp vụ

Một thành phần “có dữ liệu” chưa chắc cần lưu bền vững; một thành phần “cache” chưa chắc có thể mất dữ liệu. Hãy phân loại theo tác động thật:

| Loại dữ liệu | Nếu mất thì sao? | Chính sách phù hợp |
| --- | --- | --- |
| Bản ghi thanh toán/đơn hàng | Sai lệch nghiệp vụ, không thể tạo lại dễ dàng | Database bền vững, backup, PITR/replication khi cần |
| File người dùng tải lên | Mất nội dung gốc nếu không còn ở client | Storage bền vững, backup, checksum, quy trình khôi phục |
| Cache giá sản phẩm được tính lại từ DB | Tăng latency khi cache miss nhưng có thể nạp lại | TTL, cache warming, có thể không cần persistence |
| Redis queue chứa job chưa xác nhận | Có thể mất công việc và trạng thái xử lý | Redis persistence/queue store bền vững phù hợp; idempotency |
| Phiên đăng nhập chỉ nằm trong Redis | Người dùng có thể bị logout khi mất session | Đánh giá SLA; có thể cần persistence hoặc cơ chế stateless session |
| File tạm khi upload đang dở | Có thể yêu cầu client retry | Temp storage có quota và cleanup |
| Log điều tra sự cố | Mất bằng chứng sự cố, vi phạm retention | Thu thập log bên ngoài container và lưu theo chính sách |
| Secret/token | Lộ quyền hoặc không khôi phục được hệ thống | Secret manager, rotation, kiểm soát truy cập, không cùng volume upload |

Trong production, **RPO** (mất dữ liệu tối đa chấp nhận) và **RTO** (thời gian khôi phục tối đa) cần được xác định cho từng loại dữ liệu. Dữ liệu PostgreSQL có thể yêu cầu RPO vài phút, file upload yêu cầu lưu đủ bản sao, còn cache có thể chấp nhận RPO “mất toàn bộ”.

Đừng chọn volumes chỉ theo câu “cần chạy lại container mà không mất file”; hãy chọn **loại storage, backup, retention và phương án khôi phục** đáp ứng yêu cầu tương ứng.

## 9. Backup hai nơi không đồng nghĩa khôi phục nhất quán

Khi API vừa cập nhật bản ghi PostgreSQL vừa ghi file uploads, ta có **hai vùng dữ liệu bền vững riêng**. Chúng độc lập về storage, nhưng **có thể liên quan về nghiệp vụ**.

Ví dụ một ứng dụng thật:

~~~text
DB: attachment_id=123, file_path=/srv/uploads/123.pdf
Volume: /srv/uploads/123.pdf
~~~

Nếu backup DB ở 10:00 nhưng backup volume uploads ở 10:15, một thay đổi giữa hai thời điểm có thể khiến:

- DB tham chiếu file **chưa có** trong backup uploads.
- Backup uploads chứa file **không có metadata** tương ứng trong DB.
- Quy trình restore tạo “orphan files” hoặc “broken references”.

**Tách volume để quản lý đúng ownership; không tách trách nhiệm khôi phục nghiệp vụ.**

### 9.1. Mẫu backup lab tối thiểu

Ở thư mục root lab, tạo thư mục backup:

~~~bash
mkdir -p backups
~~~

Để tránh API đang ghi trong lúc snapshot file, với lab đơn giản ta có thể **tạm ngừng ghi**:

~~~bash
docker compose stop gateway app
~~~

Database vẫn chạy, nên có thể dump schema và dữ liệu qua client trong DB:

~~~bash
docker compose exec -T db pg_dump -U labuser -d labdb -Fc   > backups/labdb.dump
~~~

`-T` tắt pseudo-TTY cho binary dump; `-Fc` tạo PostgreSQL custom-format archive. Kiểm tra **exit code và kích thước file**; không coi file tồn tại là backup chắc chắn hợp lệ.

Với uploads named volume, xác minh **tên volume vật lý** qua:

~~~bash
docker volume ls --filter "label=com.docker.compose.project=tiered-data-lab"
docker volume inspect tiered-data-lab_uploads_data
~~~

Trong lab dùng project name cố định, ví dụ POSIX shell:

~~~bash
docker run --rm   -v tiered-data-lab_uploads_data:/source:ro   -v "$PWD/backups:/backup"   alpine:3.21   tar -czf /backup/uploads.tar.gz -C /source .
~~~

Lệnh archive chạy trên helper container, chỉ mount uploads **read-only**. Không mount PostgreSQL data directory và `tar` nó khi DB đang ghi để coi là backup database nhất quán.

Khôi phục hai service đã tạm dừng:

~~~bash
docker compose start app gateway
docker compose ps
~~~

**Đây chỉ là minh họa backup trong lab.** Với production cần kiểm tra restore vào môi trường độc lập, lưu trữ bản backup an toàn, mã hóa, kiểm soát quyền, retention, version compatibility và tính nhất quán giữa dữ liệu DB/files. Tạm dừng API không đảm bảo mọi hệ thống khác đã ngừng ghi nếu có worker khác, scheduler hoặc client truy cập DB trực tiếp.

### 9.2. Khi cần restore thật

Một quy trình khôi phục an toàn về nguyên tắc:

1. **Xác định đúng project, Docker context, volume và dữ liệu cần phục hồi.**
2. Chuẩn bị **môi trường restore cô lập**, không đè database production đang chạy.
3. Tạo một cluster PostgreSQL hợp lệ với phiên bản/extension phù hợp, rồi dùng công cụ như `pg_restore` cho dump `-Fc`; không copy file PGDATA giữa các phiên bản tùy tiện.
4. Khôi phục file uploads vào volume/đường dẫn có quyền sở hữu đúng.
5. Chạy kiểm tra schema, số bản ghi, file có tồn tại, checksum và các liên kết DB ↔ file.
6. Chỉ sau khi kiểm chứng mới chuyển traffic hoặc chạy các bước release theo kế hoạch.
7. Lưu lại bằng chứng kết quả restore, thời gian, checksum và quyền truy cập backup.

**Một backup chưa từng được thử restore không phải bảo đảm khôi phục.** Named volume chỉ cho dữ liệu tồn tại ở Docker host hiện tại; nếu host hỏng hoặc volume driver lỗi, bạn vẫn có thể mất dữ liệu.

## 10. Những lỗi thiết kế storage thường gặp trong ứng dụng nhiều tầng

### 10.1. Lưu uploads vào writable layer của app

~~~yaml
services:
  app:
    image: example/app:dev
    # Không mount thư mục ứng dụng ghi file.
~~~

Nếu app ghi file dưới `/srv/uploads` mà đường dẫn đó không có mount bền vững, recreate container có thể mất file. **Sửa:** mount named volume đúng đường dẫn hoặc chuyển uploads sang object storage.

### 10.2. Dùng cùng một named volume cho database và upload

Nếu app và PostgreSQL cùng được cấp một volume, file của hai owner có thể chồng lấp về đường dẫn/quyền, gây hỏng dữ liệu và mở rộng phạm vi quyền. **Sửa:** hai volume riêng, DB truy cập qua giao thức SQL.

### 10.3. Nghĩ có `volumes:` ở top-level là đủ

~~~yaml
volumes:
  uploads_data:
~~~

Định nghĩa logical volume ở top-level **không tự đưa volume vào container**. Phải khai báo dưới đúng service:

~~~yaml
services:
  app:
    volumes:
      - uploads_data:/srv/uploads

volumes:
  uploads_data:
~~~

Tương tự, tạo volume trong Compose không tự làm ứng dụng ghi đúng thư mục đó. Cần kiểm tra đường dẫn app cấu hình và mount thực tế.

### 10.4. Mount sai đường dẫn database

Với `postgres:17-alpine`, lab dùng `/var/lib/postgresql/data`. Một image/tag khác có thể dùng `PGDATA` khác. Mount sai có thể khiến database tạo dữ liệu **ngoài volume dự định**, làm mất dữ liệu sau recreate hoặc phát sinh anonymous volume bất ngờ.

**Sửa:** đối chiếu tài liệu image/tag, `docker compose config`, `docker inspect .Mounts`, `SHOW data_directory` trong PostgreSQL và kế hoạch backup/upgrade.

### 10.5. Thấy dữ liệu Redis “mất” rồi mount Redis vào volume PostgreSQL

Redis và PostgreSQL **không thể chia sẻ data directory** để tự phục hồi cache. Nếu Redis cần bền vững, cấu hình **volume Redis riêng** tại vị trí phù hợp và bật RDB/AOF với yêu cầu durability đã chọn. Nếu Redis chỉ là cache, mất key sau restart là hành vi dự kiến.

### 10.6. Dùng `docker commit` làm backup database

`docker commit` tạo image từ trạng thái filesystem của container nhưng **không bao gồm dữ liệu của mounted volumes** theo cách có thể dùng làm backup đầy đủ. Với PostgreSQL nên dùng công cụ backup database, với uploads dùng backup file/object storage phù hợp.

### 10.7. Trùng project name hoặc tên volume cố định

Với project `tiered-data-lab`, Docker thường tạo volume có tên kiểu `tiered-data-lab_postgres_data`. Nếu một project khác dùng **cùng project name** trên cùng Engine, hai lần triển khai có thể cùng quản lý resource.

Nếu đặt:

~~~yaml
volumes:
  postgres_data:
    name: shared-postgres-data
~~~

thì tên vật lý cố định **không được tự prefix bởi project**. Đây có thể là điều mong muốn cho tài nguyên được quản trị chung, nhưng cũng tăng nguy cơ hai bản sao dev/test dùng chung dữ liệu ngoài ý muốn.

**Sửa:** đặt project name riêng cho mỗi môi trường, tránh tên vật lý cố định khi không có thiết kế chia sẻ rõ ràng; kiểm tra `docker volume ls` và labels trước khi thay/xóa.

## 11. Dữ liệu bền vững không đồng nghĩa availability cao

Một named volume theo driver `local` thường gắn với **Docker Engine host hiện tại**. Nó không tự:

- Sao chép dữ liệu sang máy khác.
- Tự chuyển failover khi host chết.
- Tạo snapshot hoặc backup có lịch.
- Bảo đảm nhất quán khi hai writer cùng sửa file.
- Mã hóa hoặc đặt chính sách retention.
- Nâng schema khi ứng dụng/database đổi phiên bản.

Vì vậy, production có thể cần **managed database, object storage, replication, snapshot nhất quán, backup theo lịch, giám sát dung lượng và kế hoạch disaster recovery**. Docker Compose vẫn có ích trong dev/test và một số deployment, nhưng không tự trở thành hệ thống storage HA.

### Dung lượng và quyền ghi của volume

Nếu app không ghi được vào `/srv/uploads`, kiểm tra:

- Process chạy bằng UID/GID nào?
- Volume có được tạo từ lần trước với owner khác không?
- Host/volume driver có đặt quyền ACL/SELinux/AppArmor khiến ghi lỗi không?
- Filesystem còn dung lượng/inode không?
- Container đang mount `ro` thay vì `rw` không?
- Ứng dụng có đang ghi nhầm sang thư mục khác không?

Trong lab, app dùng user mặc định của image để giản lược quyền. **Production nên chạy non-root**, chuẩn bị ownership cho named volume có kiểm soát và kiểm tra quyền thực tế, tránh `chmod 777` hoặc cấp privileged chỉ để chữa lỗi mount.

## 12. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Recreate app làm mất file upload | File nằm trong writable layer hoặc mount sai target | `docker inspect .Mounts`, xác minh `uploads_data:/srv/uploads` và đường dẫn app ghi |
| Database mất dữ liệu sau deploy | Dùng nhầm volume/project, `down -v`, mount sai PGDATA hoặc data chưa được lưu | Kiểm tra `docker compose config`, volume thật, DB logs và backup |
| PostgreSQL healthy nhưng app SQL lỗi | Schema chưa có, password sai, network hoặc migration thiếu | `pg_isready`, `psql`, SQL schema, `depends_on` và logs |
| Redis key mất sau restart | Cache lab tắt RDB/AOF | Hành vi đúng; nếu Redis giữ dữ liệu quan trọng, thiết kế persistence riêng |
| Cache restart khiến `/db` cũng lỗi | App xử lý lỗi cache thành lỗi toàn hệ thống hoặc readiness phụ thuộc cache quá mức | Phân biệt dependency bắt buộc/tùy chọn, kiểm tra logic ứng dụng |
| Gateway trả 502 sau recreate app | Proxy giữ IP upstream cũ hoặc app chưa ready | Kiểm tra DNS/network; recreate/reload gateway trong lab |
| `docker compose config --volumes` có volume nhưng app không thấy data | Volume chỉ khai báo top-level hoặc mount target sai | Kiểm tra `services.app.volumes` và runtime Mounts |
| Hai project nhìn thấy cùng DB | Dùng cùng `-p`, `external: true` hoặc `volumes.name` cố định | Kiểm tra tên volume vật lý và chính sách ownership |
| `down` xong volume vẫn còn | Named volume mặc định không bị xóa | Đây là hành vi bảo toàn dữ liệu; không tự xóa nếu còn cần |
| `down --volumes` làm mất uploads | Upload volume thuộc project và bị xóa | Phải restore backup; không dùng `-v` trong cleanup dữ liệu cần giữ |
| File SQL mới không chạy trên DB cũ | Image PostgreSQL chỉ init data directory chưa có cluster | Dùng migration có version, không xóa volume để áp schema |
| App không kết nối `db` qua `localhost` | `localhost` là chính container app | Dùng service name `db`, container port 5432, network chung |
| Nginx không đọc được `nginx.conf` | Bind source sai hoặc quyền file host | Kiểm tra đường dẫn, Compose config, Nginx logs, read-only mount |
| `pg_dump` thành công nhưng file uploads thiếu | Chỉ backup DB, không backup `uploads_data` | Lập lịch/snapshot nhất quán cho cả DB và uploads |
| Sau đổi image PostgreSQL, volume dữ liệu không được nhận | Tag/major thay PGDATA hoặc data format không tương thích | Kiểm tra docs đúng tag, backup và kế hoạch upgrade |
| `docker volume prune` xóa tài nguyên không mong muốn | Dọn phạm vi Engine thay vì đúng project/volume | Kiểm kê tài nguyên trước mọi cleanup; dùng thao tác có phạm vi |
| File bí mật còn trên host sau `down -v` | Secret nguồn là file bind/host, không phải Docker named volume | Quản lý rotation/xóa credential theo quy trình riêng |
| Backup nằm trên cùng host bị hỏng | Không có bản sao off-host hoặc kiểm thử restore | Backup off-host, kiểm tra checksum, thực hiện restore drill |

### Bộ lệnh kiểm tra theo lớp

~~~bash
# 1. Mô hình và tên volume logical
docker compose config --quiet
docker compose config --volumes
docker compose config --services

# 2. Project/container và healthcheck
docker compose ps -a
docker compose logs --tail=50 db app gateway cache

# 3. Named volumes thực tế do project quản lý
docker volume ls --filter "label=com.docker.compose.project=tiered-data-lab"

# 4. SQL còn bản ghi không?
docker compose exec db psql -U labuser -d labdb -Atc   "SELECT COUNT(*) FROM lab.notes;"

# 5. API còn file upload không?
curl http://127.0.0.1:18241/uploads

# 6. Redis còn key demo không?
docker compose exec cache redis-cli GET demo:marker
~~~

Đừng suy ra dữ liệu đã mất chỉ từ `curl` gặp 503. Phải phân biệt **service không sẵn sàng**, **network không thông**, **mount sai**, **volume khác**, **bảng không tồn tại** và **dữ liệu thật đã bị xóa**.

## 13. Checklist review storage cho một stack nhiều tầng

1. **Phân loại từng loại dữ liệu:** transaction, upload, cache, session, queue, log, secret, file tạm.
2. **Chỉ định owner:** service nào được ghi, service nào chỉ dùng qua API/protocol?
3. **Tách vùng lưu:** DB có volume riêng; uploads có volume hoặc object storage riêng; cache có chính sách persistence riêng.
4. **Gắn đúng mount target:** theo docs image/tag và đường dẫn ứng dụng thật sự sử dụng.
5. **Chọn scope và naming:** project name, external volume và tên vật lý có thể làm môi trường chia sẻ dữ liệu không?
6. **Tránh direct file sharing với DB:** app kết nối PostgreSQL qua SQL, không sửa PGDATA.
7. **Xác định vòng đời:** stop/start/recreate/down/down -v ảnh hưởng từng loại dữ liệu ra sao?
8. **Thiết kế backup/restore:** RPO/RTO, retention, snapshot nhất quán khi DB và uploads liên quan.
9. **Kiểm tra permissions:** UID/GID, quyền ghi, read-only mounts và mức sử dụng đĩa.
10. **Bảo vệ secrets:** file nguồn không trong Git, chỉ cấp đúng service, không in vào log.
11. **Chia network hợp lý:** gateway không cần truy cập DB; app là tầng trung gian, DB không publish cổng host.
12. **Kiểm chứng bằng dữ liệu mẫu:** tạo row/file/key rồi recreate từng service và so sánh kết quả.
13. **Kiểm thử mất cache:** ứng dụng có chịu được cache miss và tự tạo lại giá trị không?
14. **Lập kế hoạch upgrade:** DB schema/major version và app code không thể chỉ nâng tag rồi hy vọng dữ liệu tương thích.
15. **Dọn lab có chủ đích:** không chạy `down -v`, `volume prune` hoặc xóa thư mục host khi chưa xác định dữ liệu.
16. **Kiểm tra khôi phục vào môi trường độc lập** thay vì chỉ xác nhận đã tạo file backup.

## 14. Tự kiểm tra kiến thức

**Câu 1.** Một API ghi file người dùng vào `/tmp` mà không mount volume. `--force-recreate app` có bảo đảm file còn không?  
**Đáp án:** Không. File có thể nằm trong writable layer bị xóa theo container. Cần named volume/bind mount có quản lý hoặc object storage.

**Câu 2.** Vì sao PostgreSQL và thư mục uploads nên dùng hai named volume khác nhau?  
**Đáp án:** Khác owner, định dạng, quyền ghi, backup, retention và cách restore; không nên chia sẻ PGDATA với app.

**Câu 3.** Nếu `volumes: {uploads_data: {}}` chỉ xuất hiện top-level, app tự mount volume đó không?  
**Đáp án:** Không. Cần khai báo `services.app.volumes` với đúng target.

**Câu 4.** `docker compose down` mặc định có xóa `postgres_data` không?  
**Đáp án:** Không; named volume được giữ theo mặc định.

**Câu 5.** `docker compose down --volumes` có thể xóa những gì trong lab?  
**Đáp án:** Cả named volume `postgres_data` và `uploads_data`, gây mất bản ghi và file; không chỉ cache.

**Câu 6.** Vì sao Redis key `demo:marker` mất sau `docker compose restart cache`?  
**Đáp án:** Lab cố ý tắt RDB/AOF, nên key chỉ ở RAM của process Redis.

**Câu 7.** Có thể dùng cache Redis **không persistence** làm nguồn duy nhất cho đơn hàng đã thanh toán không?  
**Đáp án:** Không. Dữ liệu có giá trị duy nhất cần nguồn bền vững và chính sách backup phù hợp.

**Câu 8.** Đổi project name `-p` có thể làm PostgreSQL thấy database rỗng dù volume cũ vẫn còn không?  
**Đáp án:** Có. Project name khác thường tạo tên named volume khác, khiến DB dùng cluster mới.

**Câu 9.** Chỉ `pg_dump` PostgreSQL có bảo đảm khôi phục đầy đủ hệ thống chứa file đính kèm trên `uploads_data` không?  
**Đáp án:** Không. Cần backup uploads và bảo đảm các bản sao có tính nhất quán về thời điểm/nghiệp vụ.

**Câu 10.** Một named volume local có tự replication/backup sang Docker host khác không?  
**Đáp án:** Không. Cần storage/backup/replication độc lập.

**Câu 11.** API muốn truy cập PostgreSQL trên network Compose, nên dùng `localhost:5432` hay `db:5432`?  
**Đáp án:** `db:5432` theo service name nếu cùng network. `localhost` trong app là chính container app.

**Câu 12.** Có nên mount trực tiếp `postgres_data` vào app để đọc các file table không?  
**Đáp án:** Không. Truy cập dữ liệu qua PostgreSQL protocol/SQL, không sửa hoặc đọc file PGDATA như dữ liệu ứng dụng.

**Câu 13.** App recreate và gateway trả 502 dù app đã chạy. Một nguyên nhân có thể là gì?  
**Đáp án:** Proxy còn giữ IP upstream cũ; cần kiểm tra DNS và chính sách resolve/reload, hoặc recreate gateway trong lab.

**Câu 14.** Thêm tệp SQL init mới vào `/docker-entrypoint-initdb.d` có tự nâng database PostgreSQL đã tồn tại không?  
**Đáp án:** Không. Init scripts image thường chỉ chạy khi tạo cluster mới; dùng migration cho DB cũ.

**Câu 15.** Bind mount `./nginx.conf:...:ro` có phải nơi lưu bền vững file upload không?  
**Đáp án:** Không. Nó cấp cấu hình Nginx read-only từ host, không thuộc ownership dữ liệu upload.

**Câu 16.** Tại sao `docker volume ls` còn volume không đủ để nói dữ liệu đã an toàn?  
**Đáp án:** Volume có thể chứa dữ liệu lỗi, nằm ở một host duy nhất, chưa được backup, không có restore test hoặc thiếu quyền đọc.

**Câu 17.** Lợi ích của `-p` khác nhau cho các bản sao lab là gì, và giới hạn?  
**Đáp án:** Tách tên container/network/named volume thông thường; **không tự tách host port cố định**, nên hai lab vẫn có thể tranh cổng.

**Câu 18.** Nếu upload metadata ở PostgreSQL và file ở một volume riêng, tại sao cần backup nhất quán?  
**Đáp án:** Vì DB và file có thể thay đổi ở hai thời điểm khác nhau; restore lệch snapshot sẽ tạo file mồ côi hoặc DB tham chiếu file không tồn tại.

**Ghi nhớ:** Trong ứng dụng nhiều tầng, hãy **lưu bền vững theo từng loại dữ liệu và từng chủ sở hữu**, không theo số container hay theo sự tiện lợi của một thư mục chia sẻ. PostgreSQL, file uploads và cache có thể có vòng đời hoàn toàn khác nhau; Docker Compose giúp khai báo các ranh giới đó, còn backup, migration và khôi phục vẫn cần được thiết kế rõ.

## Tài liệu tham khảo

- Docker Docs — [Use volumes in Docker Compose](https://docs.docker.com/compose/how-tos/volumes/): khai báo top-level volumes, gắn vào service, reuse và external volumes.
- Docker Docs — [Compose Specification: Volumes](https://docs.docker.com/reference/compose-file/volumes/): named volume, driver, `external`, `name`.
- Docker Docs — [Volumes in Docker Engine](https://docs.docker.com/engine/storage/volumes/): dữ liệu ngoài writable layer, volume lifecycle và backup/migration.
- Docker Docs — [Compose networking](https://docs.docker.com/compose/how-tos/networking/): service-name DNS, mạng mặc định và custom networks.
- Docker Docs — [Compose network specification](https://docs.docker.com/reference/compose-file/networks/): service network attachments và `internal: true`.
- Docker Docs — [PostgreSQL guide](https://docs.docker.com/guides/postgresql/): volume cho DB, mount path theo phiên bản và lưu dữ liệu.
- Docker Official Image — [PostgreSQL initialization](https://github.com/docker-library/docs/blob/master/postgres/README.md): init scripts, `POSTGRES_PASSWORD_FILE` và điều kiện cluster mới.
- Docker Docs — [Use secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/): cấp bí mật cho service qua file thay vì hard-code.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): gỡ container/network, giữ volume mặc định và tác động của `--volumes`.
- PostgreSQL Docs — [pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html) và [pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html): logical backup và khôi phục database.
