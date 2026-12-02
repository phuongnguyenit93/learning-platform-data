# Rà soát bảo mật, dọn tài nguyên thử nghiệm và bàn giao hướng dẫn vận hành

## 1. Bối cảnh: stack chạy được chưa phải stack sẵn sàng bàn giao

Sau các bài học Docker Compose, nhóm phát triển đã dựng một stack có API, PostgreSQL và một số tác vụ kiểm thử. `docker compose up -d` chạy thành công, hai container hiển thị `Up`, một request HTTP trả 200. Người phụ trách dự án chuẩn bị bàn giao cho nhóm vận hành và muốn dọn những tài nguyên thử nghiệm trên máy.

Nhưng ba rủi ro còn chưa được trả lời:

- **Bảo mật:** API có đang chạy root, mở cổng ra mọi interface, chứa password trong environment/image hoặc có quyền điều khiển Docker host không? Dependency và image đã được kiểm tra chưa?
- **Dữ liệu và tài nguyên:** lệnh dọn nào chỉ xóa container/network, lệnh nào có thể xóa **named volume** PostgreSQL? Có log, backup hoặc evidence nào phải giữ trước khi cleanup?
- **Bàn giao:** người tiếp nhận có biết đúng Docker context, project name, các secret cần cấp, cách khởi động, healthcheck, logs, backup/restore, đổi image và xử lý sự cố không?

Bài này thuộc chương **Thực hành tổng hợp** của module **DEVOPS_DOCKER_COMPOSE**. Mục đích là kết hợp khai báo service, network, volume, environment, healthcheck, secrets, build/image, quan sát logs và lifecycle để hoàn thiện **ba sản phẩm cuối của một bài lab**:

1. Một **biên bản rà soát bảo mật** có bằng chứng và các rủi ro chưa giải quyết.
2. Một **quy trình dọn tài nguyên có kiểm soát**, tách “giữ dữ liệu” và “xóa dữ liệu demo”.
3. Một **runbook bàn giao vận hành** đủ rõ để người khác tiếp nhận mà không phải đoán lệnh hay tìm password trong tin nhắn cá nhân.

> **Nguyên tắc xuyên suốt:** **thu bằng chứng → phân loại rủi ro → xác định phạm vi tài nguyên → bàn giao/backup → dọn đúng mức**. Không dùng `docker compose down -v` hoặc `docker system prune` như phản xạ để “làm sạch” một Docker host đang có nhiều project.

### 1.1. Tiêu chí hoàn thành

Học viên cần chứng minh được:

- Nhận diện đúng Docker Engine/context, Compose project, service, image, network, volume và secret.
- Phân biệt **port nội bộ** với **port publish ra host**; không publish DB ra host trong lab.
- Đọc được container user, read-only rootfs, capabilities, privilege mode và trạng thái health.
- Biết những kiểm tra **bản thân Compose không thực hiện**: scan CVE/SBOM, ký image, xác thực quyền của ứng dụng, kiểm thử restore.
- Thực hành lưu dữ liệu mẫu rồi kiểm chứng vẫn còn sau `down`/`up`.
- Thu log/bằng chứng trước khi xóa container và hiểu giới hạn retention.
- Lựa chọn cleanup an toàn: chỉ stop, `down` giữ volume, hoặc hủy dữ liệu demo khi **đã duyệt và xác minh đúng đích**.
- Viết biên bản bàn giao kèm owner, runbook, điều kiện sẵn sàng, rollback, giới hạn và rủi ro còn tồn tại.

## 2. Phân biệt ba đích: development, test/CI và production

| Khía cạnh | Development | Test/CI | Production |
|---|---|---|---|
| Dữ liệu | Dữ liệu giả hoặc được cho phép | Fixture/ephemeral có lifecycle | Dữ liệu thật, backup/retention chặt |
| Identity | Developer được cấp quyền | Runner/service account | Quyền tối thiểu, change approval |
| Cổng API | Thường bind loopback | Nội bộ runner/loopback | Gateway/ingress/TLS và access control |
| Secret | Dummy hoặc dev secret riêng | CI secret nguồn kiểm soát | Secret manager/rotation/audit |
| Image | Build local để thử nghiệm | Pin version/digest, quét/test | Digest, provenance, scan, release gate |
| Volume | Có thể giữ để debug | Có policy hủy test data | Không xóa ngoài kế hoạch DR/retention |
| Cleanup | Lựa chọn theo dữ liệu cá nhân | Scoped project, retention CI | Chỉ theo change/incident procedure |
| Bàn giao | README chạy lab | Kết quả và evidence CI | Runbook, SLO, alerts, DR, owner |

Một cấu hình tốt cho **lab** không đương nhiên đạt chuẩn **production**. Bài sẽ cố ý để lại một số khác biệt được gắn nhãn “không dùng nguyên trên production”, chẳng hạn API demo chưa có authentication/TLS và tài khoản DB bootstrap của official image không phải role least privilege.

### 2.1. Định nghĩa phạm vi mà người rà soát phải ghi lại

```text
Module: DEVOPS_DOCKER_COMPOSE
Bài: Rà soát bảo mật, dọn tài nguyên thử nghiệm và bàn giao hướng dẫn vận hành
Môi trường: Docker Engine thử nghiệm
Project dự kiến: handoff-sandbox
Các service: api, db
Host port: 127.0.0.1:18089 -> api:8000
DB port: chỉ container TCP/5432, KHÔNG publish
Networks: front_net + back_net (back_net internal)
Data: named volume pg_data của project
Secret: db_password, nguồn file dummy local
Owner: <điền người hoặc nhóm chịu trách nhiệm thật>
Được phép xóa dữ liệu: CHƯA, cần quyết định ở bước cleanup
```

**Không lấy số liệu trong mẫu làm kết quả kiểm tra thực tế.** Sau khi chạy lab, ghi container ID, image ID, network name, volume name và Docker context mà CLI thực sự sử dụng.

## 3. Mô hình đe dọa tối thiểu cho một stack Compose

Trước khi bật “hardening flags”, hãy xác định tài sản và đường tấn công.

```mermaid
flowchart TB
    U["Developer / HTTP client<br/>127.0.0.1:18089"]
    subgraph P["Compose project: handoff-sandbox"]
      subgraph F["front_net: bridge"]
        API["api<br/>Python HTTP 8000<br/>non-root"]
      end
      subgraph B["back_net: bridge internal"]
        DB["db<br/>PostgreSQL 17:5432"]
      end
      V[("pg_data<br/>named volume")]
      S["db_password<br/>file-backed secret"]
      API -->|"db:5432"| DB
      DB --> V
      S -.-> API
      S -.-> DB
    end
    U -->|"loopback host port"| API
    OP["Operator có quyền Docker Engine"] -.->|"quản lý project và mounts"| P
```

Các tài sản quan trọng là **DB data**, credentials, image/code được thực thi, Docker Engine/host và log chứa metadata. Những bề mặt tấn công cần xem:

- **Ingress:** host port nào được publish; bind vào `0.0.0.0` hay `127.0.0.1`?
- **Lateral movement:** container nào kết nối cùng network; service có nhiều network không cần thiết không?
- **Privileges:** root/UID, Linux capabilities, `privileged`, `no-new-privileges`, writable rootfs, Docker socket, host PID/network.
- **Secrets:** password nằm trong image layer, command line, environment, logs hay file mount được cấp riêng?
- **Supply chain:** image/tag từ đâu, có digest, CVE scan, SBOM và provenance không?
- **Persistence:** container nào được mount named volume; có bind mount PGDATA vào thư mục host hoặc external/shared volume không?
- **Availability:** giới hạn memory/CPU/PIDs, healthcheck, graceful shutdown, logs/monitoring.
- **Operations:** ai có quyền `docker compose down`/`down -v` và tài nguyên nào có thể bị ảnh hưởng?

**Network `internal: true` không phải air gap.** Database trong lab chỉ tham gia `back_net` internal, nhưng API tham gia cả `front_net` để nhận traffic. Vì API còn kết nối `front_net` thông thường, điều này **không chứng minh API đã bị chặn mọi kết nối outbound**. Người có quyền Docker Engine/host cũng có thể thao tác container/volume. Production cần mạng, firewall/egress policy, tài khoản và Engine isolation tương ứng.

## 4. Ma trận rà soát bảo mật theo bằng chứng

Không đánh dấu PASS chỉ vì một trường YAML xuất hiện. **Desired Compose model** và **container thực tế đã tạo** có thể khác nhau nếu chưa recreate hoặc đang dùng sai project.

| Mã | Hạng mục | Bằng chứng cần thu | Trạng thái/rủi ro nếu sai |
|---|---|---|---|
| SEC-01 | Docker context/Engine | `docker context show`, `docker version` | Nhầm Engine có thể thao tác production |
| SEC-02 | Project/name scope | `docker compose -p ... ps -a` | Trộn tài nguyên nhiều nhóm |
| SEC-03 | Image provenance | Tag/digest, registry, build pipeline | Tag mutable, image không kiểm soát |
| SEC-04 | CVE/SBOM | Báo cáo scanner đã duyệt, ngày scan | Không được coi là PASS nếu chưa scan |
| SEC-05 | Published ports | `ps`/`port`/`inspect PortBindings` | API/DB lộ ra host/public |
| SEC-06 | Network attachments | `network ls/inspect` | DB nối network không cần thiết |
| SEC-07 | User/privilege | `Config.User`, `Privileged`, `CapDrop` | App root/privileged |
| SEC-08 | Filesystem | `ReadonlyRootfs`, Mounts, tmpfs | Ghi rootfs rộng, mount host quá mức |
| SEC-09 | Docker socket/devices | Compose và Mounts/Devices | Container điều khiển Engine/host |
| SEC-10 | Secrets scope | `secrets` cấp cho đúng services | Password trong Git/env/log/image |
| SEC-11 | Data roles | DB user, GRANT/REVOKE, app role | App có quyền superuser |
| SEC-12 | Authentication/TLS | Endpoint, proxy, network policy | API public không bảo vệ |
| SEC-13 | Resource limits | `mem_limit`, `cpus`, `pids_limit` | Exhaustion ảnh hưởng host |
| SEC-14 | Health/restarts | `State.Health`, logs, policy | Unhealthy mà không ai phát hiện |
| SEC-15 | Log retention/PII | Driver/rotation/access | Mất logs hoặc lộ token |
| SEC-16 | Volumes/backup | `volume ls`, mount identity, DR drill | Mất dữ liệu sau cleanup |
| SEC-17 | Cleanup authority | Project/Engine/data classification | `down -v`/prune xóa nhầm |
| SEC-18 | Runbook ownership | Owner, escalation, recovery | Người tiếp nhận không thể vận hành |

### 4.1. Phân loại mức độ ưu tiên

| Mức | Ví dụ | Cách xử lý |
|---|---|---|
| **Critical** | Mount Docker socket cho untrusted API; xóa nhầm production DB; secret thật lộ công khai | Dừng triển khai, xử lý sự cố/thu hồi quyền |
| **High** | API public không auth; DB expose Internet; app dùng DB superuser trong production; không có backup khả dụng | Không bàn giao production khi chưa khắc phục hoặc có phê duyệt ngoại lệ phù hợp |
| **Medium** | Thiếu CPU/PID limit, log rotation, healthcheck hợp lý, tag image mutable | Có owner, hạn xử lý, giám sát rủi ro |
| **Low** | Thiếu mô tả biến không nhạy cảm, nhãn inventory hoặc cách trình bày runbook | Khắc phục theo chu kỳ tài liệu |

**Mức độ thực tế tùy dữ liệu và môi trường.** Lab không mở Internet và dùng dữ liệu giả; một điểm yếu có thể được chấp nhận có điều kiện trong lab nhưng thành lỗi nghiêm trọng nếu copy sang production.

### 4.2. Những phản ví dụ phải nhận diện

```yaml
# PHẢN VÍ DỤ — không đưa vào stack thực.
services:
  api:
    image: example.invalid/team/api:latest
    privileged: true
    network_mode: host
    user: "0:0"
    ports:
      - "8080:8080"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - /:/host
    environment:
      DB_PASSWORD: "plaintext-secret"
```

Các vấn đề không được sửa bằng cách chỉ thêm healthcheck: `privileged` và Docker socket/host mount mở quyền mạnh, image mutable không truy xuất nguồn, password có thể lộ trong Compose/metadata, và cổng không chỉ rõ host IP thường được publish trên các interface của host.

**Ngược lại**, `read_only: true`, `cap_drop: [ALL]` hoặc chạy non-root **không tự thay thế** authentication, TLS, image scanning, firewall, backup và role DB tối thiểu.

## 5. Lab cuối khóa: stack để rà soát và bàn giao

Chúng ta dùng một stack **tự chứa** với API Python và PostgreSQL. Khác bài CRUD đầy đủ, mục tiêu ở đây là vừa có một đường ghi dữ liệu mẫu để thử cleanup, vừa có các thuộc tính cần kiểm tra:

- `api` dùng Python 3.12 slim + Psycopg 3, lắng nghe HTTP cổng 8000, có `GET /health/live`, `GET /health/ready`, `GET /notes` và `POST /notes`.
- `db` dùng PostgreSQL 17 Alpine, một named volume `pg_data`, SQL bootstrap chỉ chạy khi cluster trống.
- `api` chạy UID/GID 10001, read-only root filesystem, drop Linux capabilities, no-new-privileges và giới hạn CPU/RAM/PIDs.
- `db` chỉ nối `back_net`, không publish cổng 5432. `api` nối cả `front_net` và `back_net`.
- Hai service nhận password demo qua **Compose secret file**, không in secret trong log.
- Healthcheck của DB kiểm tra TCP PostgreSQL; readiness API thực thi SQL thật.
- Logging driver `local` có giới hạn dung lượng/số file.

Lab **chỉ dành cho Engine test**, vì API demo **không có auth**, chưa có TLS, scan CI, DB role least privilege, backup ngoài host hoặc alerting production.

### 5.1. Cấu trúc các file học viên cần tạo

```text
handoff-sandbox/
├── compose.yaml
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── .dockerignore
│   └── app.py
├── db/
│   └── init/
│       └── 001_init.sql
├── secrets/
│   └── db_password.txt        # nguồn secret dummy, KHÔNG commit
└── artifacts/                # logs/manifest/backup tạo khi cần, KHÔNG commit
```

Từ thư mục workspace của riêng bạn:

```bash
mkdir -p api db/init secrets artifacts
printf '%s' 'DUMMY_LAB_SECRET_NOT_FOR_PRODUCTION' > secrets/db_password.txt
```

Trên PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path api, db/init, secrets, artifacts
Set-Content -Path secrets/db_password.txt -Value 'DUMMY_LAB_SECRET_NOT_FOR_PRODUCTION' -NoNewline -Encoding Ascii
```

Nếu dùng Linux host với umask hoặc ACL hạn chế, **API non-root phải có quyền đọc file-backed secret**. Hãy kiểm tra cơ chế mount và quyền trên Engine thử nghiệm; **không** dùng `chmod 777` cho secret thật. Theo Docker Compose, `uid/gid/mode` đối với **file-backed secret** có giới hạn vì được cung cấp qua bind mount; không giả định việc đặt `mode: 0400` trong YAML chắc được thực thi trên mọi Engine.

Tạo `.gitignore`:

```gitignore
secrets/
artifacts/
.env
.env.*
*.log
*.dump
*.backup
__pycache__/
```

`.gitignore` chỉ ngăn file **chưa được track** bị commit vô tình; nó không gỡ bí mật từng có trong Git history. Nếu phát hiện secret thật đã bị commit, phải xử lý exposure/rotation.

### 5.2. api/requirements.txt

```text
psycopg[binary]==3.2.6
```

Phiên bản được pin làm ví dụ, không có nghĩa đã được scanner xác nhận không có CVE vào ngày triển khai. Khi dùng thật, cập nhật theo policy, kiểm tra transitive dependencies và hỗ trợ cả target CPU architecture.

### 5.3. api/Dockerfile

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN python -m pip install --no-cache-dir -r /app/requirements.txt

COPY --chown=10001:10001 app.py /app/app.py
USER 10001:10001

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
```

**Quan sát trong security review:**

- Có `USER 10001:10001`; Python không phải chạy root để bind cổng 8000.
- Không đưa secret, SSH key, `.env` hay Docker socket vào image.
- `COPY requirements.txt` trước `COPY app.py` cho build cache phù hợp.
- Base tag `python:3.12-slim` vẫn có thể thay digest theo thời gian; **production cần pin digest và cập nhật có kiểm soát**.
- UID không có tên trong `/etc/passwd` vẫn có thể chạy Python; một số ứng dụng thực có thể cần user entry/working home, phải kiểm tra khi hardening.
- Không có HTTPS/auth; API chỉ dùng loopback trên host lab.

Tạo `api/.dockerignore`:

```dockerignore
.git/
__pycache__/
*.pyc
.venv/
venv/
node_modules/
dist/
build/
secrets/
.env
.env.*
*.log
```

Docker build context là `./api`; tệp secret nằm **ngoài** context này. Dẫu vậy, người xây image phải đảm bảo không copy secret ở các Dockerfile stage khác.

### 5.4. api/app.py — API có readiness và ghi dữ liệu giả

```python
import json
import os
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
from psycopg.rows import dict_row


def log_event(event, **details):
    # Không log password, SQL parameters, request bodies.
    payload = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "service": "api",
        "event": event,
        **details,
    }
    print(json.dumps(payload), flush=True)


def require(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"missing config: {name}")
    return value


def settings():
    secret_path = Path(require("DB_PASSWORD_FILE"))
    password = secret_path.read_text(
        encoding="utf-8"
    ).rstrip("\r\n")
    if not password:
        raise RuntimeError("database password is empty")
    return {
        "host": require("DB_HOST"),
        "port": 5432,
        "dbname": require("DB_NAME"),
        "user": require("DB_USER"),
        "password": password,
        "connect_timeout": 3,
        "application_name": "handoff-sandbox",
    }


try:
    DB_SETTINGS = settings()
except (OSError, ValueError, RuntimeError) as exc:
    log_event("config_error", kind=type(exc).__name__)
    raise SystemExit(2)


def connection():
    return psycopg.connect(
        **DB_SETTINGS,
        row_factory=dict_row,
    )


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Không in URL/request body ra mặc định.
        pass

    def send_json(self, status, payload):
        encoded = (
            json.dumps(payload, ensure_ascii=False) + "\n"
        ).encode("utf-8")
        self.send_response(status)
        self.send_header(
            "Content-Type", "application/json; charset=utf-8"
        )
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(encoded)

    def execute(self, handler):
        try:
            with connection() as conn:
                status, payload = handler(conn)
        except (psycopg.Error, OSError) as exc:
            log_event(
                "db_operation_failed",
                kind=type(exc).__name__,
            )
            status = 503
            payload = {"error": "database_unavailable"}
        self.send_json(status, payload)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/health/live":
            self.send_json(200, {"alive": True})
            return

        if path == "/health/ready":
            def probe(conn):
                conn.execute(
                    "SELECT 1 FROM public.notes LIMIT 1"
                ).fetchall()
                return 200, {"ready": True}
            self.execute(probe)
            return

        if path == "/notes":
            def list_notes(conn):
                items = conn.execute(
                    "SELECT id, note FROM public.notes "
                    "ORDER BY id LIMIT 100"
                ).fetchall()
                return 200, {
                    "count": len(items),
                    "items": items,
                }
            self.execute(list_notes)
            return

        self.send_json(404, {"error": "not_found"})

    def do_POST(self):
        if urlsplit(self.path).path != "/notes":
            self.send_json(404, {"error": "not_found"})
            return

        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            size = 0
        if not 0 < size <= 2048:
            self.send_json(400, {"error": "invalid_body_size"})
            return

        try:
            data = json.loads(
                self.rfile.read(size).decode("utf-8")
            )
        except (ValueError, UnicodeDecodeError):
            self.send_json(400, {"error": "invalid_json"})
            return

        note = data.get("note") if isinstance(data, dict) else None
        if not isinstance(note, str):
            self.send_json(400, {"error": "note_must_be_string"})
            return
        note = note.strip()
        if not 1 <= len(note) <= 120:
            self.send_json(400, {"error": "note_length_1_to_120"})
            return

        def add_note(conn):
            result = conn.execute(
                "INSERT INTO public.notes (note) "
                "VALUES (%s) RETURNING id, note",
                (note,),
            ).fetchone()
            return 201, result

        self.execute(add_note)


log_event("start", pid=os.getpid(), db_host=DB_SETTINGS["host"])
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Hàm `settings()` chỉ đọc secret **lúc startup**; đổi file secret không tự đổi password server PostgreSQL hoặc connection đang dùng. Với production phải có quy trình rotation và restart/recreate client phù hợp.

`/health/live` không gọi DB nên trả 200 nếu process HTTP còn sống. `/health/ready` thực hiện SQL thật và trả 503 nếu DB không có sẵn hoặc bảng thiếu. `POST /notes` chỉ dùng `VALUES (%s)` với parameter binding, không nối input thành SQL. Đây là **demo chưa có authn/authz**, chỉ được phép dùng với dữ liệu giả và port loopback.

### 5.5. db/init/001_init.sql — seed data và ràng buộc

```sql
CREATE TABLE public.notes (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    note TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT note_length_check
      CHECK (CHAR_LENGTH(BTRIM(note)) BETWEEN 1 AND 120)
);

INSERT INTO public.notes (note)
VALUES ('seed-demo-record');
```

Official PostgreSQL image sẽ chạy script trong `/docker-entrypoint-initdb.d` khi database **lần đầu khởi tạo trên data directory trống**. Nó không chạy lại vì bạn gọi `docker compose restart db` hoặc thay SQL trong bind mount khi volume đã có cluster.

Do đó, nếu thay schema sau khi đã lưu dữ liệu, phải dùng migration versioned và kiểm tra backup/rollback. **Không xóa volume chỉ để chạy lại init script.**

### 5.6. compose.yaml — model đầy đủ

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: handoffdb
      POSTGRES_USER: labowner
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - type: volume
        source: pg_data
        target: /var/lib/postgresql/data
      - type: bind
        source: ./db/init/001_init.sql
        target: /docker-entrypoint-initdb.d/001_init.sql
        read_only: true
        bind:
          create_host_path: false
    networks:
      - back_net
    mem_limit: 512m
    pids_limit: 150
    stop_grace_period: 30s
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2'
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 20s
    logging:
      driver: local
      options:
        max-size: "5m"
        max-file: "3"

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: handoff-lab-api:dev
    user: "10001:10001"
    environment:
      DB_HOST: db
      DB_NAME: handoffdb
      DB_USER: labowner
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    networks:
      - front_net
      - back_net
    ports:
      - "127.0.0.1:18089:8000"
    depends_on:
      db:
        condition: service_healthy
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=16m
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    mem_limit: 128m
    cpus: 0.5
    pids_limit: 80
    stop_grace_period: 15s
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=3).close()"
      interval: 5s
      timeout: 4s
      retries: 3
      start_period: 10s
    logging:
      driver: local
      options:
        max-size: "5m"
        max-file: "3"

networks:
  front_net:
    driver: bridge
  back_net:
    driver: bridge
    internal: true

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

### 5.7. Ranh giới và trade-off của model lab

| Thành phần | Đã làm | Điều **chưa** chứng minh |
|---|---|---|
| `api.user` và Dockerfile `USER` | Non-root UID 10001 | Không bảo vệ khỏi mọi kernel/container escape |
| `read_only` | Root filesystem API read-only | DB volume vẫn phải writable; secret mount có semantics riêng |
| `tmpfs /tmp` | Cấp nơi ghi tạm có giới hạn | Không phải durable storage |
| `cap_drop ALL` | Bỏ Linux capabilities mặc định ở API | Không thay kiểm soát syscall, app auth, network |
| `no-new-privileges` | Ngăn process nâng quyền qua một số cơ chế exec | Không ngăn mã độc dùng quyền hiện có |
| `front_net/back_net` | DB chỉ ở backend internal | API vẫn có thể egress qua frontend; Engine admin vẫn mạnh |
| `ports loopback` | Chỉ publish API loopback theo Engine | Không thay host firewall; Docker Engine cũ có caveat L2 |
| `secrets file` | Không đặt password literal trong Compose | File local/Engine access chưa tương đương vault |
| `mem_limit/cpus/pids_limit` | Hạn chế tài nguyên theo container khi được hỗ trợ | Không thay capacity planning, OOM monitoring |
| `local logging` | Có log rotation/retention cục bộ | Không thay central collector/audit retention |
| `pg_data` | PostgreSQL data tồn tại sau container replace | Không phải backup ngoài host hoặc PITR |
| `depends_on service_healthy` | Giảm startup race | Không bảo đảm runtime reconnect, không tự restart khi DB unhealthy |
| `POSTGRES_USER=labowner` | Khởi tạo DB/user cho lab | **User bootstrap có quyền quản trị**, không phải app least privilege cho production |

**Bẫy bảo mật cần tìm:** API dùng `DB_USER=labowner`, đúng bằng `POSTGRES_USER` của official image. Trong lab official image sẽ tạo bootstrap role có quyền cao. Đối với production, đây phải là **finding cần khắc phục**: tách bootstrap/admin, migration role và app role có GRANT tối thiểu; không che finding chỉ vì API đang chạy non-root ở mức Linux.

## 6. Preflight: xác nhận đúng Engine, project và tệp nguồn

### 6.1. Kiểm tra trước lệnh tạo tài nguyên

Từ thư mục `handoff-sandbox`:

```bash
docker compose version
docker context show
docker version
docker info --format 'Engine={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
docker compose -p handoff-sandbox config --quiet
docker compose -p handoff-sandbox config --services
docker compose -p handoff-sandbox config --networks
docker compose -p handoff-sandbox config --volumes
```

Các giá trị cần thấy:

- `api` và `db` trong danh sách service.
- `front_net` và `back_net` trong danh sách networks.
- `pg_data` trong volumes.
- Không có `ports` của `db` trong resolved model.
- API publish `127.0.0.1:18089:8000`.
- File secret dummy và SQL bootstrap tồn tại, được cấp quyền đọc phù hợp trên Engine.

`config --quiet` có thể pass nhưng Dockerfile build vẫn lỗi, file secret chưa đọc được, DB chưa healthy hoặc application chưa xác thực đúng. Đây là preflight model, **không phải security scan** hay runtime test.

Nếu lệnh đọc `docker compose config` toàn bộ model, output có thể chứa biến nhạy cảm từ môi trường khác; **không** dán output vào ticket/chat công khai. `docker compose config --environment` càng cần kiểm soát khi shell có secrets dùng để nội suy.

### 6.2. Ghi project name tường minh cho mọi lệnh

Bài dùng tên project ví dụ:

```text
handoff-sandbox
```

Các lệnh sau luôn có `-p handoff-sandbox` để giảm nguy cơ thao tác nhầm project mặc định theo thư mục. Nếu máy đã có project cùng tên, **không tiếp tục tạo đè**; chọn project mới và ghi lại tên thật trong runbook. Dùng project name khác sẽ làm network/volume names thay đổi.

**Đặc biệt:** `-p` tách tài nguyên Compose theo project nhưng không tự tách **external volumes**, Docker host ports, daemon permissions hoặc cùng secret file source. Đối chiếu model để tránh tài nguyên dùng chung.

### 6.3. Hành động cần dừng khi preflight không đạt

Dừng và kiểm tra lại nếu:

- `docker context show` trỏ Engine production hoặc một remote không được phép thử.
- Một service có `privileged: true`, host PID/network hoặc mount `/var/run/docker.sock` không cần thiết.
- Database publish `5432` ra host.
- Secret thật xuất hiện trong Git, Dockerfile, environment hoặc output log.
- `pg_data` trỏ `external: true` hoặc bind mount đường dẫn chứa dữ liệu của project khác.
- Không biết liệu dữ liệu trong volume đã tồn tại và có cần giữ hay không.

Không dùng `down -v`, `docker volume rm` hoặc `prune` để giải quyết những nghi vấn trên.

## 7. Dựng stack và tạo dữ liệu kiểm chứng

### 7.1. Khởi động có kiểm soát

```bash
docker compose -p handoff-sandbox up -d --build --wait --wait-timeout 120
docker compose -p handoff-sandbox ps -a
```

Tùy chọn `--wait` yêu cầu bản Compose hỗ trợ; nếu CLI cũ, chạy:

```bash
docker compose -p handoff-sandbox up -d --build
docker compose -p handoff-sandbox ps -a
docker compose -p handoff-sandbox logs --tail=80 api db
```

và chờ container healthy trước khi thử API. Nếu image cần tải từ registry/PyPI, thời gian build phụ thuộc mạng/cache. Không coi việc `up` trả 0 là bằng chứng các endpoint nghiệp vụ đều an toàn.

### 7.2. Kiểm tra liveness và readiness

Bash/Zsh trên Docker host local:

```bash
curl -i http://127.0.0.1:18089/health/live
curl -i http://127.0.0.1:18089/health/ready
curl -i http://127.0.0.1:18089/notes
```

Dự kiến `/health/live` và `/health/ready` trả 200; `/notes` ban đầu có `seed-demo-record`.

Trên PowerShell:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:18089/health/live'
Invoke-RestMethod -Uri 'http://127.0.0.1:18089/health/ready'
Invoke-RestMethod -Uri 'http://127.0.0.1:18089/notes'
```

Nếu Docker context trỏ remote Engine, cổng loopback 18089 thuộc **Docker host remote**, không phải laptop. Có thể kiểm tra nội bộ bằng:

```bash
docker compose -p handoff-sandbox exec -T api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=3).read().decode())"
```

Không đổi port binding thành `0.0.0.0` chỉ vì máy client chưa truy cập được remote Engine.

### 7.3. Ghi một dữ liệu đánh dấu cần giữ

Bash/Zsh:

```bash
curl -i -X POST http://127.0.0.1:18089/notes \
  -H 'Content-Type: application/json' \
  --data '{"note":"HANDOFF-PERSISTENCE-MARKER"}'
```

PowerShell:

```powershell
$body = ${ note = 'HANDOFF-PERSISTENCE-MARKER' } | ConvertTo-Json -Compress
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:18089/notes' -ContentType 'application/json' -Body $body
```

Nhận HTTP 201 với `id` do PostgreSQL cấp, rồi gọi lại:

```bash
curl -i http://127.0.0.1:18089/notes
```

Dự kiến marker hiện trong danh sách. Không dùng dữ liệu cá nhân hay secret trong nội dung note demo; API lab chưa có authentication.

### 7.4. Vì sao dữ liệu phải tồn tại trước cleanup?

Một lệnh `docker compose down` chạy thành công có thể được xem là “đã dọn sạch”, nhưng nó **không chứng minh dữ liệu đã được giữ hoặc đã được tiêu hủy**. Marker tạo từ API giúp thử cả hai hướng:

- **Retention branch:** `down`, rồi `up`; marker phải còn.
- **Destruction branch:** chỉ nếu được phê duyệt **xóa dữ liệu giả**, `down --volumes` có thể xóa volume, làm marker không còn sau khi init cluster mới.

Không chạy cả hai nhánh vô ý trong cùng một quy trình. Người phụ trách phải chọn nhánh dựa vào **data classification và yêu cầu giữ evidence**.

## 8. Rà soát runtime: thu bằng chứng thay vì chỉ đọc YAML

### 8.1. Chụp danh sách tài nguyên theo project

```bash
docker compose -p handoff-sandbox ps -a
docker compose -p handoff-sandbox images
docker network ls --filter label=com.docker.compose.project=handoff-sandbox
docker volume ls --filter label=com.docker.compose.project=handoff-sandbox
```

Tên phổ biến của tài nguyên:

```text
handoff-sandbox_front_net
handoff-sandbox_back_net
handoff-sandbox_pg_data
```

Đây là ví dụ; tên thật do Engine/Compose xác định, nhất là khi project đã đổi, có `external`/`name` hoặc override. Ghi lại tên/ID từ output, không suy chính xác tên chỉ từ tên file.

### 8.2. Kiểm tra quyền của API từ metadata container

Trên Bash/Zsh:

```bash
api_id="$(docker compose -p handoff-sandbox ps -q api)"
printf 'API container id: %s\n' "$api_id"

docker inspect "$api_id" --format \
  'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadOnly={{.HostConfig.ReadonlyRootfs}} PidsLimit={{.HostConfig.PidsLimit}}'
docker inspect "$api_id" --format \
  'CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}}'
```

**Không chạy inspect khi `api_id` rỗng**; dùng `ps -a` và logs để tìm nguyên nhân container chưa được tạo. Trên PowerShell:

```powershell
$apiId = docker compose -p handoff-sandbox ps -q api
if ($apiId) {
    docker inspect $apiId --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadOnly={{.HostConfig.ReadonlyRootfs}} PidsLimit={{.HostConfig.PidsLimit}}'
    docker inspect $apiId --format 'CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}}'
}
```

Kỳ vọng API:

| Trường | Giá trị kỳ vọng | Ý nghĩa |
|---|---|---|
| `Config.User` | `10001:10001` | Chạy non-root |
| `Privileged` | `false` | Không bật privileged |
| `ReadOnly` | `true` | Root filesystem read-only |
| `CapDrop` | Có `ALL` | Không giữ capabilities mặc định |
| `SecurityOpt` | Có `no-new-privileges` | Hạn chế nâng quyền qua exec |
| `PidsLimit` | 80 | Hạn chế số process trong container |

Những giá trị này là **bằng chứng cấu hình đã áp dụng**, không phải báo cáo kiểm thử thâm nhập. Nếu Engine không hỗ trợ một flag hoặc có runtime khác, phải ghi rõ trạng thái thực.

### 8.3. Xem UID/GID thật từ process

```bash
docker compose -p handoff-sandbox exec -T api \
  python -c "import os; print('uid=', os.getuid(), 'gid=', os.getgid())"
```

Kỳ vọng `uid=10001` và `gid=10001` trong Linux container. Lệnh không cần in secret, env hoặc file nội bộ.

**Không dùng `docker compose exec -u root` để tuyên bố container an toàn**: operator có quyền Docker Engine thường có thể thay user runtime khi `exec`, nên quyền daemon/host là một ranh giới riêng cần kiểm soát.

### 8.4. Kiểm tra ports và networks

```bash
docker compose -p handoff-sandbox port api 8000
docker compose -p handoff-sandbox ps
docker network ls --filter label=com.docker.compose.project=handoff-sandbox
```

Cổng API được publish ở loopback 18089; service DB **không có `ports`** trong model. Lệnh sau dự kiến không tìm thấy published host port DB và có thể trả nonzero:

```bash
docker compose -p handoff-sandbox port db 5432
```

**Không dùng exit nonzero dự kiến của phép thử này để dừng một CI pipeline vô điều kiện.** Điều cần chứng minh là DB không được publish ra host, trong khi API vẫn dùng DNS service `db` qua `back_net`.

Trong Linux Docker Engine phiên bản **cũ hơn 28.0.0**, Docker Docs từng cảnh báo một số host cùng L2 segment có thể truy cập port publish vào localhost. Vì vậy loopback binding **không thay thế** chính sách firewall, phiên bản Engine và network tests của môi trường thật.

### 8.5. Kiểm tra mount và volume mà không lộ secret

```bash
docker volume ls --filter label=com.docker.compose.project=handoff-sandbox
docker volume inspect handoff-sandbox_pg_data
```

Nếu project được đặt tên khác, dùng volume name thật từ `volume ls`.

`docker inspect <db_id> --format '{{json .Mounts}}'` hữu ích khi cần chứng minh PostgreSQL đang gắn đúng volume, nhưng output có thể chứa **đường dẫn host tới file secret và data mountpoints**. Khi đưa vào báo cáo, chỉ giữ phần metadata cần thiết và redact đường dẫn nhạy cảm. Không gửi nội dung file `/run/secrets/db_password` vào logs/ticket.

### 8.6. CPU/RAM/PID và logs

```bash
docker compose -p handoff-sandbox stats --no-stream
docker compose -p handoff-sandbox logs --since=10m --tail=80 --timestamps api db
```

`stats --no-stream` là **snapshot**, không phải biểu đồ peak/history. Container bị OOM/restart trước đó có thể đã mất peak memory; hệ thống production cần metrics retention.

Log driver `local` có rotation (lab `max-size: 5m`, `max-file: 3`). Nó giúp kiểm soát dung lượng log local, **không** thay central collector. Khi container bị xóa bởi `down`, khả năng truy cập log cũ từ Engine thường mất; hãy xuất **bằng chứng đã được redaction** trước cleanup.

### 8.7. Kiểm tra image security và SBOM

```bash
docker compose -p handoff-sandbox images
docker image inspect handoff-lab-api:dev \
  --format 'ID={{.Id}} OS={{.Os}} Arch={{.Architecture}}'
```

Ghi tag/digest/source revision để tái tạo. `docker image inspect` **không quét CVE** và **không chứng minh image được ký**. Bước audit tiếp theo cần scanner đã được tổ chức duyệt (Docker Scout/Trivy/Grype hoặc công cụ khác), SBOM/provenance và policy của từng variant/architecture.

Không ghi “CVE PASS” chỉ vì lệnh `docker compose config --quiet` thành công. Nếu chưa có scanner/quyền truy cập registry, điền `NOT TESTED`, owner và hạn xử lý, không tự khẳng định không tồn tại lỗ hổng.

## 9. Đưa kết quả rà soát vào risk register

### 9.1. Một finding phải có bằng chứng và người nhận xử lý

Ví dụ biểu ghi:

```text
ID: SEC-11
Title: API dùng PostgreSQL bootstrap role quyền cao
Asset/service: handoff-sandbox/api -> handoff-sandbox/db
Environment: local training ONLY
Evidence:
  - POSTGRES_USER=labowner
  - DB_USER=labowner
Risk:
  - Nếu copy mẫu vào production, app credential có quyền rộng
Proposed remediation:
  - Tách bootstrap/admin role, migrator role và app role
  - GRANT chỉ SELECT/INSERT/UPDATE/DELETE trên bảng cần dùng
  - Tách quyền schema migration khỏi API
Owner: <team DB/platform được giao>
Severity for production: HIGH
Current lab decision: ACCEPTED ONLY FOR SYNTHETIC DATA
Expiry/review: <điền thời hạn thực>
Status: OPEN FOR PRODUCTION HARDENING
```

Từ việc tìm được finding đến việc ghi `RESOLVED` phải có **bằng chứng sau thay đổi**, không chỉ câu “đã biết rủi ro”.

### 9.2. Các finding mẫu cần ghi rõ là chưa giải quyết

| ID | Kết quả ở lab | Kết luận nếu bàn giao production |
|---|---|---|
| SEC-03/04 | Tag base mutable và chưa quét CVE/SBOM trong bài | **OPEN**: pin digest, build provenance, scan |
| SEC-07/08 | API non-root, read-only, cap-drop | Có bằng chứng hardening, nhưng còn cần runtime/security test |
| SEC-10 | Secret file demo; không hardcode value | **OPEN**: cấp qua secret manager, rotation, quyền file |
| SEC-11 | App dùng role bootstrap `labowner` | **HIGH / OPEN** nếu dùng production |
| SEC-12 | HTTP API chưa auth/TLS | **HIGH / OPEN** nếu có ingress từ bên ngoài lab |
| SEC-13 | Có memory/CPU/PID limits | Cần capacity/load test, tránh OOM do giới hạn quá thấp |
| SEC-15 | Local logs có rotation | **OPEN**: central log/alert, retention/audit |
| SEC-16 | Named volume giữ dữ liệu | **OPEN**: backup, restore drill, RPO/RTO |
| SEC-18 | Có mẫu runbook trong bài | Chưa có owner/đường dẫn liên hệ thật, phải hoàn thiện |

**Không thể tuyên bố “hệ thống production đã an toàn” chỉ bằng checklist mẫu này.** Review phải dựa trên image build thật, code thật, data classification, quyền truy cập, network và chính sách tổ chức.

## 10. Thử một sự cố trước khi bàn giao

Một runbook đáng tin nên có ít nhất một phép thử failure/recovery an toàn.

### 10.1. Dừng DB trên project lab

```bash
docker compose -p handoff-sandbox stop db
docker compose -p handoff-sandbox ps -a
```

Kiểm tra:

```bash
curl -i http://127.0.0.1:18089/health/live
curl -i http://127.0.0.1:18089/health/ready
```

Dự kiến:

- `/health/live` vẫn 200 nếu Python process còn chạy.
- `/health/ready` trả 503 vì SQL query tới DB lỗi.
- Log API ghi loại lỗi tổng quát, không in DB password.
- Docker có thể đánh dấu API `unhealthy` sau đủ healthcheck failures, nhưng **unhealthy không tự restart PID 1**.

### 10.2. Khởi động DB lại và xác minh dữ liệu

```bash
docker compose -p handoff-sandbox start db
docker compose -p handoff-sandbox ps -a
docker compose -p handoff-sandbox logs --tail=50 api db
```

Khi database healthy:

```bash
curl -i http://127.0.0.1:18089/health/ready
curl -i http://127.0.0.1:18089/notes
```

Marker `HANDOFF-PERSISTENCE-MARKER` vẫn phải hiện. App lab mở kết nối PostgreSQL mới mỗi request; khi DB trở lại, API có thể hoạt động mà không recreate. Điều này **không có nghĩa `depends_on` tự reconnect**; hành vi phụ thuộc code ứng dụng.

### 10.3. Vì sao không dùng lệnh kill trong review này?

`docker compose kill` gửi signal kill, có thể khiến DB phải recovery và làm tăng rủi ro dữ liệu. Trong một bài bàn giao, kiểm thử `stop`/`start` có kiểm soát đủ minh họa điều tra health/dependency; không cần `SIGKILL` database chỉ để tạo exit 137.

## 11. Thu thập bằng chứng trước khi cleanup

### 11.1. Bộ thông tin nên giữ

| Evidence | Giá trị | Có thể nhạy cảm? |
|---|---|---|
| Docker context/Engine name | Xác nhận đúng nơi vận hành | Tên host/internal infrastructure |
| `docker compose ps -a` | Service/health/exit code/container IDs | Container IDs và metadata |
| Image IDs/digests | Reproduce build/release | Registry namespace nội bộ |
| Network/volume inventory | Giữ/xóa đúng resource | Host mount paths |
| Sanitized service logs | Debug startup/DB errors | Payload, token, PII nếu app log sai |
| HTTP smoke test result | Chứng minh endpoints hoạt động | Không ghi production payload |
| DB data marker/count | Kiểm chứng persistence | Có thể chứa dữ liệu cá nhân nếu không giả |
| Security risk register | Các finding còn mở | Có thể mô tả lỗ hổng hệ thống |
| Backup artifact/manifest | Cần cho restore | **Rất nhạy cảm** nếu backup dữ liệu thật |
| Runbook version và owner | Hướng dẫn vận hành được review | Liên hệ cá nhân theo policy |

Để giữ log stdout/stderr trên **máy thực hành**:

```bash
docker compose -p handoff-sandbox logs \
  --since=30m --timestamps api db \
  > ./artifacts/service-logs.txt
```

Trên PowerShell, tránh chuyển hướng dữ liệu nhị phân qua pipeline text; **logs là text**, nhưng encoding/line endings vẫn phụ thuộc shell. Với báo cáo chính thức, rà soát và redact trước khi chia sẻ.

**Không** xuất thẳng output `docker inspect` hoặc `docker compose config --environment` của hệ thống thật ra thư mục chia sẻ nếu có thể chứa secrets/mount paths. Chỉ giữ những field cần dùng, áp dụng ACL/retention theo chính sách.

### 11.2. Một manifest evidence ngắn

```text
Exercise: secure-cleanup-handoff
Project: handoff-sandbox
Docker context: <thực tế>
Engine name/version: <thực tế>
Compose version: <thực tế>
API image ID/digest: <thực tế>
DB image tag/digest: <thực tế>
Network IDs: <front_net/back_net thực>
Named volume ID/name: <pg_data thực>
Secret logical name: db_password
Secret value: NEVER RECORD
API /health/ready: PASS/FAIL, timestamp
API /notes marker: PRESENT/MISSING
Security review: <risk register ID>
Logs artifact: <đường dẫn có quyền truy cập>
Data retention choice: KEEP / DELETE_SYNTHETIC_ONLY
Operator + reviewer: <người thực>
```

Không điền `PASS`/`PRESENT` trước khi chạy lệnh thực. Manifest là bằng chứng hoạt động **của môi trường đã quan sát**, không phải mẫu đảm bảo đúng cho mọi Engine.

## 12. Phân biệt các thao tác dọn tài nguyên của Compose

### 12.1. Bảng phạm vi của lệnh

| Lệnh | Hành vi chính | Ảnh hưởng named volume `pg_data` |
|---|---|---|
| `docker compose stop` | Dừng container, không remove | **Giữ** |
| `docker compose start` | Khởi động container cũ | **Giữ** |
| `docker compose restart` | Restart các container đang có | **Giữ**, không áp config mới khi chưa recreate |
| `docker compose down` | Xóa service containers và network thuộc model | **Giữ** named volume theo mặc định |
| `docker compose down --remove-orphans` | Cộng thêm xóa các container orphan cùng project | **Giữ** named volume theo mặc định; rủi ro xóa orphan chưa được audit |
| `docker compose down --volumes` | Xóa container/network và named volumes được khai báo, cùng anonymous volumes gắn container | **XÓA** `pg_data` nếu thuộc project/không external |
| `docker compose down --rmi all` | Cộng thêm remove images dùng bởi services | Ảnh hưởng image/cache; không thay chế độ bảo vệ volume nếu không có `-v` |
| `docker image rm ...` | Remove một image tham chiếu cụ thể | Không xóa PostgreSQL volume, nhưng có thể ảnh hưởng project khác |
| `docker volume rm ...` | Remove volume cụ thể khi được phép | Có thể làm mất dữ liệu không phục hồi |
| `docker system prune -a --volumes` | Global cleanup nhiều loại resource | **Nguy hiểm trên host dùng chung**, không dùng như cleanup lab |

Docker Docs nêu `down` mặc định xóa **service containers** và **network của project**; **external volumes/networks** không được xóa bởi `down`. Khi có `--volumes`, các named volumes trong top-level `volumes` cùng anonymous volumes gắn vào container có thể bị xóa.

**Lưu ý:** tên project không tạo isolation tuyệt đối nếu Compose model dùng `external: true`, `name` cố định hoặc bind mount tới host directory dùng chung. Trước cleanup, phải inspect thực.

### 12.2. Containers, networks, images, volumes, build cache khác nhau

```mermaid
flowchart TD
    UP["docker compose up"]
    C["Service containers"]
    N["Project networks"]
    V["Named volume<br/>pg_data"]
    I["Images<br/>base + app build"]
    B["Build cache"]
    DOWN["docker compose down"]
    KEEP["Volume còn lại"]
    UP --> C
    UP --> N
    UP --> V
    UP --> I
    I --> B
    DOWN -->|"remove"| C
    DOWN -->|"remove"| N
    DOWN -->|"default keep"| KEEP
    V --> KEEP
```

`down` không mặc định xóa images, named volumes hoặc toàn bộ build cache. Đó là hành vi hữu ích để có thể khởi động lại stack mà vẫn giữ database.

**Dọn sạch container không đồng nghĩa tiêu hủy dữ liệu**: named volume có thể còn, image layers/cache có thể còn, backup artifacts và logs đã xuất ra host có thể còn, secrets file vẫn ở workspace.

## 13. Nhánh A — Dừng stack, giữ data để bàn giao

Đây là **lựa chọn mặc định an toàn** khi còn yêu cầu giữ database mẫu, evidence hoặc khả năng tiếp tục bài sau.

### 13.1. Xác minh trước khi dọn

```bash
docker context show
docker compose -p handoff-sandbox ps -a
docker volume ls --filter label=com.docker.compose.project=handoff-sandbox
docker network ls --filter label=com.docker.compose.project=handoff-sandbox
```

Chụp log/bằng chứng cần giữ trước khi container bị remove.

### 13.2. Down giữ named volume

```bash
docker compose -p handoff-sandbox down
```

Xác minh:

```bash
docker compose -p handoff-sandbox ps -a
docker volume ls --filter label=com.docker.compose.project=handoff-sandbox
```

Dự kiến containers/network Compose đã được dọn; volume `pg_data` vẫn hiện trong danh sách. Việc `ps` trống không chứng minh volume đã được xóa.

### 13.3. Khởi động lại và kiểm chứng marker

```bash
docker compose -p handoff-sandbox up -d --wait --wait-timeout 120
```

Nếu CLI thiếu `--wait`, dùng `up -d` rồi `ps`/logs/endpoint để chờ healthy.

```bash
curl -i http://127.0.0.1:18089/notes
```

**PASS nếu marker vẫn tồn tại.** PostgreSQL mount lại named volume; init SQL không chạy lại vì cluster đã tồn tại.

### 13.4. Vì sao runbook phải ghi đúng project name?

Nếu bạn vô tình gọi:

```bash
docker compose -p some-other-project up -d
```

Compose có thể tạo **named volume mới**, khiến DB có vẻ “trống” dù dữ liệu cũ vẫn ở project `handoff-sandbox`. Đừng xóa volume cũ hoặc restore đè trước khi đối chiếu Engine/project/volume name.

## 14. Nhánh B — Xóa dữ liệu thử nghiệm có chủ đích và kiểm soát

Chỉ chọn nhánh này khi **toàn bộ điều kiện** đã đạt:

1. Đây đúng là Docker Engine test, không phải production/host dùng chung chứa data không thuộc quyền.
2. Project name chính xác là `handoff-sandbox` hoặc tên thực được ghi trong evidence.
3. `pg_data` là named volume thuộc đúng project, **không** là external/shared volume hoặc bind PGDATA host.
4. Dữ liệu hoàn toàn **synthetic**, đã hết hạn giữ và không có yêu cầu audit/restore.
5. Logs/artifacts/backups cần giữ đã được chuyển vào nơi có quyền và retention phù hợp.
6. Người sở hữu dữ liệu hoặc chính sách test lifecycle **đã cho phép** tiêu hủy.
7. Có phương án xử lý nếu dự đoán về tài nguyên là sai.

### 14.1. Xác minh label và mount trước lệnh phá dữ liệu

```bash
docker context show
docker volume ls --filter label=com.docker.compose.project=handoff-sandbox
docker volume inspect handoff-sandbox_pg_data \
  --format 'Name={{.Name}} Labels={{json .Labels}}'
```

Tên volume trong ví dụ có thể khác nếu project được đổi; **không chạy dòng inspect với tên đoán khi kết quả `volume ls` khác**. Kiểm tra nhãn `com.docker.compose.project=handoff-sandbox` và `com.docker.compose.volume=pg_data` của volume thực.

Nếu có thông tin external/shared bất thường, **dừng** và chuyển cho owner. Không coi label duy nhất là bằng chứng đủ nếu model/mounts đã bị chỉnh hoặc có Docker Engine quyền cao.

### 14.2. Lệnh tiêu hủy dữ liệu chỉ dành cho nhánh B

```bash
# LỆNH PHÁ HỦY DỮ LIỆU DEMO — CHỈ THỰC HIỆN
# SAU KHI ĐÃ XÁC MINH CẢ 7 ĐIỀU KIỆN Ở TRÊN.
docker compose -p handoff-sandbox down --volumes
```

**Đây không phải lệnh cleanup mặc định.** Nó có thể xóa `pg_data` và toàn bộ notes trong PostgreSQL. Dữ liệu chỉ có thể khôi phục nếu bạn có backup phù hợp, và backup đó cũng phải tuân theo chính sách lưu giữ/tiêu hủy.

Sau lệnh hủy, kiểm tra volume:

```bash
docker volume ls --filter label=com.docker.compose.project=handoff-sandbox
```

Không tự suy “dữ liệu đã bị tiêu hủy không thể khôi phục” chỉ từ volume biến mất: snapshot/backup, file dump, cache và artifacts có thể vẫn còn ở những nơi khác. Cần có **data disposal policy** bao phủ các bản sao/backup/host paths và yêu cầu pháp lý nếu làm việc với dữ liệu thật.

### 14.3. Vì sao không dùng prune toàn Engine?

`docker system prune -a --volumes`, `docker volume prune`, `docker builder prune` có **phạm vi rộng hơn một project**. Trên máy phát triển có nhiều stack, chúng có thể xóa resources chưa dùng của nhóm khác hoặc cache quan trọng. Một số biến thể prune có filter, nhưng điều đó không thay việc phải hiểu toàn bộ phạm vi và quyền sở hữu.

Trong bài này:

- Ưu tiên `docker compose -p ... down` cho project cụ thể.
- Nếu cần xóa images lab, liệt kê và xác minh **đúng image ID/tag** trước `docker image rm`.
- Nếu cần xóa build cache, yêu cầu owner Docker host/CI runner phê duyệt phạm vi và chính sách; **không** tự dọn toàn daemon.
- Không dùng `--remove-orphans` một cách máy móc nếu chưa kiểm tra containers cùng project mà một Compose file mới không còn khai báo.

### 14.4. Cleanup là tác vụ có audit

Một bản ghi sau cleanup:

```text
Project: handoff-sandbox
Docker Engine/context: <đúng nơi đã xác minh>
Cleanup mode: KEEP_DATA / DESTROY_SYNTHETIC_DATA
Approved by: <owner hoặc policy>
Command executed: <nguyên văn đã chạy>
Execution UTC: <thời điểm thật>
Before: <container/network/volume inventory>
After: <container/network/volume inventory>
Evidence retained at: <vị trí ACL/retention>
Backup retention decision: <giữ/xóa theo policy>
Unexpected residual resources: <danh sách>
Operator signature: <người thực hiện>
```

Nếu dọn một project của team khác, phải có phê duyệt thích hợp; đừng thay `-p` rồi chạy lại `down -v` cho đến khi hết tài nguyên.

## 15. Có cần backup trước cleanup không?

### 15.1. Named volume không thay backup

Một named volume bảo vệ dữ liệu khỏi **container replacement thông thường** nhưng không bảo vệ khỏi:

- `down --volumes` hoặc `docker volume rm`.
- Lỗi disk/host/VM, ransomware hoặc tài khoản Docker quyền cao.
- PostgreSQL schema corruption hay thao tác SQL nhầm.
- Xóa nhầm database/table và overwrite sau khi volume vẫn tồn tại.
- Nâng major PostgreSQL không tương thích hoặc backup chưa kiểm thử.

Vì vậy, nếu yêu cầu bàn giao **phải phục hồi được dữ liệu**, nên có logical dump/snapshot/WAL phù hợp và **restore drill trên Engine/project cô lập**.

### 15.2. Ví dụ backup logic dữ liệu giả của lab

Chạy trong môi trường thử nghiệm **trước cleanup**:

```bash
docker compose -p handoff-sandbox exec -T db \
  pg_dump -U labowner -d handoffdb \
  -Fc -f /tmp/handoffdb.dump
```

Copy **file nhị phân** từ container DB ra workspace:

```bash
db_id="$(docker compose -p handoff-sandbox ps -q db)"
printf 'DB container id: %s\n' "$db_id"

# Chỉ copy khi db_id khác rỗng và đúng project.
docker cp "${db_id}:/tmp/handoffdb.dump" ./artifacts/handoffdb.dump
```

Trên PowerShell:

```powershell
$dbId = docker compose -p handoff-sandbox ps -q db
if ($dbId) {
    docker cp "${dbId}:/tmp/handoffdb.dump" "./artifacts/handoffdb.dump"
    Get-FileHash -Path "./artifacts/handoffdb.dump" -Algorithm SHA256
}
```

Bash trên Linux/macOS:

```bash
sha256sum ./artifacts/handoffdb.dump
```

`docker cp` giúp tránh làm hỏng archive nhị phân khi chuyển hướng `stdout` qua Windows PowerShell 5.1. Nhưng **file dump tồn tại + SHA-256 không chứng minh khôi phục được**: phải test `pg_restore`/schema/data trên target mới, kèm backup provenance và dữ liệu đúng điểm RPO.

**Không sử dụng dump production thật để luyện trong workspace cá nhân** khi chưa được cấp quyền. File `.dump` có thể chứa password/token/email hay dữ liệu nhạy cảm trong bảng; quản lý encryption, access, off-host copy, retention và deletion theo chính sách.

## 16. Bàn giao runbook vận hành

Một runbook tốt phải trả lời **đúng lệnh chạy trong ngữ cảnh nào, thế nào là thành công, thất bại thì ai xử lý và dữ liệu nào phải giữ**. Nó không phải một tập lệnh rời rạc không rõ project/Engine.

### 16.1. Mẫu nội dung OPERATIONS.md

Dưới đây là khung để học viên **sao chép và điền thông tin thực**. Nó là mẫu tài liệu, không phải một file được chương trình bài học tự sinh.

```text
# OPERATIONS — handoff-sandbox (LAB ONLY)

## Scope
- Module: DEVOPS_DOCKER_COMPOSE
- Environment: local/test only
- Docker context: <điền>
- Docker Engine/version: <điền>
- Compose project: handoff-sandbox
- Services: api, db
- Images/digests/source revision: <điền>
- Data owner: <điền>
- On-call/contact: <điền>

## Dependencies
- Docker Compose V2, Linux containers
- Host port 18089 loopback available
- ./secrets/db_password.txt created from dummy lab secret
- ./db/init/001_init.sql exists before first DB bootstrap
- Enough CPU, RAM, disk for PostgreSQL

## Preflight (read-only)
docker context show
docker compose version
docker compose -p handoff-sandbox config --quiet
docker compose -p handoff-sandbox ps -a

## Start / build
docker compose -p handoff-sandbox up -d --build --wait --wait-timeout 120

## Verify
docker compose -p handoff-sandbox ps -a
GET http://127.0.0.1:18089/health/live -> expected 200
GET http://127.0.0.1:18089/health/ready -> expected 200
GET http://127.0.0.1:18089/notes -> expected 200
docker compose -p handoff-sandbox logs --tail=80 api db

## Incident triage
1. Verify context/project and image version.
2. Read ps -a and recent logs.
3. Check health metadata and service DNS db:5432.
4. If DB unavailable, inspect DB logs/storage/secret.
5. Do not down -v, prune, rotate password or delete data as a first response.
6. Escalate to DB/platform/app owner.

## Backup/recovery
- pg_data is persistent but NOT a backup.
- See backup/restore policy, RPO/RTO and DR exercise <link>.
- Do not restore onto production or source DB as a test.

## Routine stop / retention
docker compose -p handoff-sandbox down
- Expected: containers/network removed; named volume retained.
- Evidence artifacts and secret file remain on host.

## Destruction (requires explicit approval)
- ONLY synthetic data and correct Engine/project/volume labels.
- Owner signs off on scope and evidence retention.
- Then perform documented data-disposal branch, not routine stop.
- Record inventory before/after.

## Release/change
- Review image digest, Compose diff and security findings.
- Update runbook and secrets references together with image revision.
- Apply config changes with controlled up/recreate.
- Run smoke tests, compare metrics, verify persistent data.
- Rollback image/config with DB schema compatibility review.

## Known non-production limitations
- Demo HTTP API lacks auth/TLS.
- DB bootstrap role also used by API.
- No central logging, alerting, off-host backup or DR assurance.
- Mutable tags/package versions have not been scanned here.
```

Runbook production phải thay mẫu bằng URL và policy nội bộ thực tế, không để placeholder như `<điền>` sau khi sign-off.

### 16.2. Ghi đúng khác biệt giữa model và runtime

| Thành phần | Desired trong Git | Runtime cần kiểm tra |
|---|---|---|
| Container user | `user: 10001:10001` | `docker inspect .Config.User` / `os.getuid()` |
| Rootfs | `read_only: true` | `HostConfig.ReadonlyRootfs` |
| Secret source | `./secrets/db_password.txt` | Mount tồn tại/đọc được; không đọc giá trị ra log |
| Published port | `127.0.0.1:18089:8000` | `docker compose port api 8000`, host firewall |
| DB volume | `pg_data` | Tên/ID thật, mounts, backup/retention |
| Networks | `front_net/back_net` | Attachments/container IDs thực |
| Image | `handoff-lab-api:dev` | Image ID/digest và thời điểm build/recreate |
| Resource limits | `mem_limit/cpus/pids_limit` | Engine HostConfig và stats/alerts |
| Health | `pg_isready` + SQL readiness | `ps`/health/logs và functional test |

Sửa YAML rồi chạy `docker compose restart` **không bảo đảm** container được áp config runtime mới. Với những thay đổi như port, user, memory limit hoặc environment, cần apply/recreate thích hợp và xác minh lại metadata; có thể gián đoạn request.

## 17. Bàn giao trách nhiệm và điều kiện ký nhận

### 17.1. RACI thực dụng

| Hoạt động | Người thực hiện | Người phê duyệt | Người được thông báo |
|---|---|---|---|
| Sửa API/code/Dockerfile | Application team | Code reviewer/release owner | Ops/Security |
| Đổi image/base tag/digest | Build/release team | Security/release gate | App/Ops |
| Cấp và rotate secret | Secret/platform owner | Đúng policy truy cập | App/DB |
| DB schema migration | DB/app owner | Data/release owner | Ops |
| Backup/restore drill | DB/platform team | Data owner | Ops/Security |
| Dọn container demo | Lab/operator | Project owner | Người dùng lab |
| Tiêu hủy test data/volume | Data owner được phân quyền | Data retention policy/approver | Security/audit |
| Incident response | On-call | Incident commander theo severity | Chủ hệ thống |

Các vai trò là **mẫu**, phải thay bằng owner thật khi bàn giao. Không thể bàn giao một dự án production chỉ với “liên hệ người viết Dockerfile nếu lỗi”.

### 17.2. Bộ tài liệu tối thiểu cần giao

1. **Architecture sketch** — service, port, network, volume, secret flow.
2. **Compose model + Dockerfile/source** — gắn với commit/version đã review.
3. **Config contract** — từng biến, type, default, required, owner, sensitivity; không có secret value.
4. **Runbook** — preflight, start, verify, deploy/rollback, logs, incidents, stop/cleanup.
5. **Security review** — SEC-01…SEC-18 với PASS/FAIL/NOT TESTED, evidence, owner và residual risk.
6. **Data contract** — location/mount/retention, backup/restore, schema migrations, RPO/RTO.
7. **Smoke-test results** — health, SQL, marker/persistence, Docker context và thời điểm đo.
8. **Cleanup record** — tài nguyên trước/sau, data retention decision, approval.
9. **Access/escalation contacts** — chủ sở hữu Engine, DB, secret và ứng dụng.
10. **Production gaps** — auth/TLS, least privilege, image security, logging/alerting, DR nếu chưa giải quyết.

Đừng đưa file `secrets/db_password.txt` thật vào gói bàn giao công khai; bàn giao **tên secret, nguồn cấp và quy trình rotation**, không bàn giao password trong Markdown.

### 17.3. Định nghĩa “bàn giao hoàn tất”

Không đủ nếu người viết có thể chạy `docker compose up`. Một bàn giao đủ điều kiện khi **người tiếp nhận**, trên môi trường được cấp quyền, có thể:

- Xác định đúng context/project, đọc runbook mà không phải đoán tệp `.env` hay tên volume.
- Start và verify services bằng lệnh đã review.
- Kiểm tra endpoint nghiệp vụ và các failure modes quan trọng.
- Tìm log và dashboard/alerts, phân biệt API unhealthy với DB down.
- Biết khi nào cần rollback, backup, restore và yêu cầu phê duyệt.
- Biết chính xác **những gì không được xóa** trong cleanup.
- Có danh sách rủi ro chưa xử lý và owner/date cam kết.

Một rủi ro critical/high còn mở có thể khiến **production sign-off bị từ chối** dù lab đã chạy xanh; đừng đánh đồng “knowledge bài tập WRITTEN” với “production release approved”.

## 18. Triển khai thay đổi và rollback không làm mất dữ liệu

### 18.1. Không sửa tag rồi chỉ restart

Giả sử bạn sửa `api/Dockerfile` hoặc đổi biến môi trường. `docker compose restart api` chỉ restart container đã tạo, không mặc định rebuild image hoặc thay HostConfig. Phải có quy trình:

1. Review code/Compose diff và risk register.
2. Build/pull image mới, kiểm tra digest/security scan.
3. Backup/rollback compatibility với DB schema.
4. Áp dụng bằng `docker compose up -d --build` hoặc pipeline deploy theo policy.
5. Chờ readiness, chạy smoke, kiểm tra log/error rate.
6. Nếu lỗi, rollback image/config **có kiểm soát**, không xóa `pg_data`.

### 18.2. Rollback code khác rollback data

Nếu release có migration thêm/bớt cột, quay lại image cũ chưa chắc tương thích schema mới. Named volume vẫn giữ DB data; `down --volumes` là **xóa dữ liệu**, không phải rollback.

Nên có quy trình migration expand/contract, backward compatibility, backup/restore plan và phê duyệt cho breaking change. Với PostgreSQL major upgrade phải tuân thủ `pg_upgrade` hoặc logical dump/restore theo tài liệu; không đổi image major rồi gắn PGDATA cũ một cách tùy tiện.

### 18.3. Đổi secret sau khi DB đã khởi tạo

`POSTGRES_PASSWORD_FILE` giúp official image đọc mật khẩu khi init. Đổi nội dung file nguồn sau khi cluster có dữ liệu **không tự đổi** mật khẩu của DB role. Nếu API đọc mật khẩu mới mà PostgreSQL vẫn dùng cũ, readiness sẽ fail.

Quy trình rotation đúng phải thay credential server-side, cập nhật client/secret provider, quản lý overlap và verify, không xóa volume để PostgreSQL “lấy lại mật khẩu từ file”.

## 19. Troubleshooting của giai đoạn security review và cleanup

| Triệu chứng | Giải thích khả dĩ | Cách xử lý |
|---|---|---|
| `config --quiet` pass nhưng API exit | Cấu hình runtime/secret/DB lỗi | `ps -a`, logs, health, app startup |
| API non-root không đọc được secret | Mode/UID của file-backed bind source | Kiểm tra mount/permission, không `chmod 777` |
| API read-only báo write permission | App ghi vào rootfs thay vì volume/tmpfs | Chuyển path cần ghi sang tmpfs/volume có scope đúng |
| API unhealthy khi DB healthy | Schema/credentials không đúng | SQL readiness, logs API, password và init |
| DB không lên vì volume đã có cluster khác | Nhầm project/data dir/major | Kiểm tra volume name, backup, không xóa |
| `pg_isready` pass nhưng SQL lỗi | Probe không xác minh app role/schema | Test SQL thật, sửa quyền/migration |
| `port is already allocated` | Host 18089 bị service khác giữ | Chọn port khác trong project test |
| `port api` hiện 0.0.0.0 | Model/override đã thay port binding | Đọc resolved config, inspect, sửa before deploy |
| Không thấy `pg_data` sau `down` | Đã dùng `--volumes` hoặc xem sai Engine/project | Đọc command history/evidence/backup, không tự tạo dữ liệu giả thay production |
| Sau `down` API mất nhưng volume còn | Hành vi mặc định đúng | `up` với cùng project/config để phục hồi |
| Sau `up` lại chỉ thấy seed | Dùng project/volume mới | Xác minh `-p`, external/mounts, backup; không suy data mất |
| Log biến mất sau `down` | Container log storage gắn vòng đời container | Thu sanitized logs trước cleanup/central collector |
| Image tag vẫn còn sau `down` | `down` không mặc định xóa image | Chỉ xóa image cụ thể khi chắc không project khác dùng |
| Disk vẫn đầy sau `down` | Named volume/build cache/images/artifacts còn | Inventory theo loại; không chạy global prune tùy tiện |
| `no-new-privileges` nhưng app vẫn bị khai thác | Flag không thay auth/code security | Patch ứng dụng, least privilege, network, scan |
| Image inspect có digest nhưng chưa quét CVE | Digest chỉ định danh artifact | Chạy scanner/SBOM policy, kiểm tra findings |
| `docker compose logs` không hiện remote logs | Logging driver/dual logging khác | Xem logging policy, collector, Engine logs |
| Debug cần `docker inspect .Mounts` nhưng lộ host paths | Inspect output nhạy cảm | Redact trước khi chia sẻ, giới hạn người xem |
| `down --remove-orphans` xóa container không dự kiến | Orphan cùng project, không có trong model hiện tại | Audit `ps -a` trước, xác minh owner |
| `down --volumes` làm mất notes | Nhánh phá hủy đã xóa volume | Kiểm tra backup/restore; ghi incident nếu không được phép |
| App DB role là bootstrap superuser | Lab dùng `POSTGRES_USER` trực tiếp | Prod cần tách bootstrap/migrator/app roles |
| API port loopback vẫn bị LAN truy cập trên Engine cũ | Caveat Docker Engine trước 28.0.0 | Upgrade/host firewall/policy, kiểm tra thực |
| Chuyển môi trường nhưng secret vẫn nguồn dev | Contract chưa phân tách env | Tách secret provider, không copy dev credential |
| Snapshot stats thấp nhưng trước đó OOM | Snapshot không có peak lịch sử | Metrics retention, inspect OOMKilled/events |

### 19.1. Quy trình chẩn đoán ít phá hủy

```bash
docker context show
docker compose -p handoff-sandbox config --quiet
docker compose -p handoff-sandbox ps -a
docker compose -p handoff-sandbox logs --since=15m --tail=100 api db
docker network ls --filter label=com.docker.compose.project=handoff-sandbox
docker volume ls --filter label=com.docker.compose.project=handoff-sandbox
```

Nếu chưa biết vì sao lỗi, đừng bắt đầu bằng `down -v`, `prune`, `docker volume rm` hoặc thay `privileged: true`. Tìm bằng chứng cụ thể và chỉ sửa phần thực sự gây lỗi.

## 20. Một quy trình kiểm toán ngắn theo thứ tự

```mermaid
flowchart TD
    Start["Stack đã chạy / chuẩn bị bàn giao"]
    Scope["Xác định Engine, project,<br/>resource inventory"]
    Review["Audit ingress, user, caps,<br/>secrets, image, volumes"]
    Verify["Smokes, health + DB marker,<br/>fault recovery"]
    Risk{"Finding HIGH/CRITICAL<br/>cho môi trường đích?"}
    Fix["Khắc phục, đánh giá lại<br/>hoặc dừng production handoff"]
    Record["Lưu evidence có redaction<br/>và risk register"]
    Choice{"Dữ liệu demo có cần giữ?"}
    Keep["Nhánh A: down,<br/>giữ volume"]
    Delete["Nhánh B: owner duyệt<br/>down --volumes đúng project"]
    Runbook["Bàn giao runbook/owner,<br/>scope + cleanup report"]
    Start --> Scope --> Review --> Verify --> Risk
    Risk -->|"Có"| Fix --> Review
    Risk -->|"Không/đã xử lý"| Record --> Choice
    Choice -->|"Có hoặc chưa rõ"| Keep --> Runbook
    Choice -->|"Không, đã duyệt xóa"| Delete --> Runbook
```

Điểm **quay lại Review sau Fix** ngăn tình trạng “sửa một flag rồi ký nhận”, trong khi thay đổi đó có thể tạo lỗi về permission, healthcheck hoặc resource limits.

## 21. Checklist chốt trước khi bàn giao

### A. Bảo mật và xác minh runtime

1. [ ] Đúng Docker context/Engine, không phải production vô tình.
2. [ ] Project name duy nhất và được ghi rõ trong runbook.
3. [ ] Các image/tag/digests/nguồn build đã được ghi nhận.
4. [ ] CVE/SBOM/provenance được kiểm tra hoặc đánh dấu **NOT TESTED**.
5. [ ] API bind loopback/test; DB không publish host port.
6. [ ] Network attachments đã inspect; external/shared resources được liệt kê.
7. [ ] API user non-root và `Privileged=false` đã xác minh trên runtime.
8. [ ] `CapDrop`, `SecurityOpt`, `ReadOnlyRootfs` đúng với mục tiêu.
9. [ ] Không có Docker socket/host mount hoặc capability không cần.
10. [ ] Secret không ở image, Git, command args, logs; source/permission đúng.
11. [ ] App DB role least privilege hoặc có finding rõ nếu còn bootstrap role.
12. [ ] Resource limits/healthchecks được kiểm tra và có monitoring phù hợp.
13. [ ] API, DB và smoke test hoạt động; runtime fault đã thử an toàn.
14. [ ] Không công khai HTTP API demo chưa có auth/TLS.

### B. Dữ liệu và dọn tài nguyên

15. [ ] Named volume thật và owner được xác minh; không nhầm external volume.
16. [ ] Đã kiểm tra marker dữ liệu còn sau restart/down-up nếu cần retention.
17. [ ] Có backup/restore policy khi data cần phục hồi.
18. [ ] Log/evidence cần thiết đã được thu thập và redaction.
19. [ ] Đã chọn **KEEP_DATA** hoặc **DESTROY_SYNTHETIC_ONLY**.
20. [ ] Phê duyệt xóa data có bằng chứng nếu dùng `--volumes`.
21. [ ] Không dùng global prune trên host dùng chung khi chưa được phép.
22. [ ] Sau cleanup đã kiểm tra container, network, volume, images còn lại.
23. [ ] Secrets/artifacts/backups host được xử lý theo retention riêng.
24. [ ] Không lầm cleanup với production rollback hoặc disaster recovery.

### C. Bàn giao và trách nhiệm

25. [ ] Có runbook đầy đủ preflight/start/verify/logs/stop/rollback.
26. [ ] Có config contract và cách cấp secret **không lộ giá trị**.
27. [ ] Có owner/on-call/escalation và RACI phù hợp.
28. [ ] Risk register có evidence, severity, owner, status, due/review date.
29. [ ] Người tiếp nhận thực hành một lần bằng runbook trên môi trường được phép.
30. [ ] Có biên bản sign-off/limitations; không tuyên bố production-ready khi còn finding ngăn phát hành.

## 22. Bài tập tự kiểm tra và câu hỏi tình huống

### Câu 1 — Container healthy đã an toàn?

`docker compose ps` cho thấy API/DB healthy. Có đủ ký bàn giao production không?

**Đáp án:** Chưa. Health đo khả năng phục vụ, không tự kiểm secrets, auth, TLS, privilege, image provenance, CVE, backup, DR hoặc runbook.

### Câu 2 — read_only rootfs thay data volume?

API có `read_only: true`. Điều này có làm PostgreSQL `pg_data` thành read-only không?

**Đáp án:** Không. Cài đặt đó áp dụng root filesystem của API. PostgreSQL ở service khác, volume data có mount và quyền ghi riêng.

### Câu 3 — Non-root có cần cap_drop không?

API chạy `USER 10001`. Có thể bỏ toàn bộ review Linux capabilities không?

**Đáp án:** Không. Non-root là một lớp; giảm capabilities và `no-new-privileges` tiếp tục giới hạn quyền khi thích hợp.

### Câu 4 — Docker socket trong API

Một developer mount `/var/run/docker.sock` vào API để gọi Docker CLI. Rủi ro?

**Đáp án:** Process có quyền điều khiển Docker daemon qua socket, có thể vượt phạm vi container và ảnh hưởng host/containers khác. Tránh, chỉ dùng kiến trúc riêng được đánh giá nếu thật sự cần.

### Câu 5 — Port localhost có luôn chỉ local?

`127.0.0.1:18089:8000` có giảm bề mặt ingress không? Có thay firewall và policy không?

**Đáp án:** Có giảm phạm vi theo quy tắc Engine hiện đại, nhưng không thay firewall/Engine security; tài liệu Docker cảnh báo phiên bản trước 28.0.0 có trường hợp cùng L2 truy cập port localhost.

### Câu 6 — DB không publish cổng, API vẫn truy cập?

`db` không có `ports`, tại sao API vẫn query được `db:5432`?

**Đáp án:** API và DB cùng `back_net`, service DNS và container port cho phép kết nối nội bộ. `ports` chỉ publish ra host.

### Câu 7 — back_net internal có khóa internet của API?

`back_net.internal=true` nhưng API còn nối `front_net`. Có thể khẳng định API không có outbound internet không?

**Đáp án:** Không. API còn đường network qua `front_net`. Cần egress policy/firewall hoặc Engine isolation thích hợp khi xử lý dữ liệu nhạy cảm.

### Câu 8 — File-backed secret có bảo đảm ACL trong YAML?

Bạn đặt `mode: 0400` cho secret từ file và nghĩ mọi Compose Engine sẽ áp đúng owner/group. Có chắc không?

**Đáp án:** Không. File-backed secret có giới hạn remap `uid/gid/mode` do bind mount. Kiểm tra platform và quyền thực, không tự `chmod 777`.

### Câu 9 — Chạy app bằng POSTGRES_USER?

API dùng cùng role với `POSTGRES_USER` của official PostgreSQL image. Vì sao cần finding?

**Đáp án:** Đây là bootstrap role quyền cao của lab; production phải tách app role least privilege, admin và migrator, giới hạn GRANT/REVOKE.

### Câu 10 — Có digest nghĩa không có CVE?

`docker image inspect` trả image ID/digest. Có đủ đánh dấu SEC-04 PASS không?

**Đáp án:** Không. Digest xác định artifact, không phải kết quả CVE scan, SBOM, signature hoặc provenance verification.

### Câu 11 — Dừng DB, API live/ready khác nhau?

Sau `docker compose stop db`, `/health/live` 200 nhưng `/health/ready` 503. Có hợp lý không?

**Đáp án:** Có. Process API còn sống nhưng không thể phục vụ workload cần DB. Healthcheck unhealthy không mặc định làm Docker Engine restart process.

### Câu 12 — down có xóa named volume?

`docker compose -p handoff-sandbox down` có mặc định xóa `pg_data` không?

**Đáp án:** Không. Named volume thường được giữ; muốn chứng minh, đọc `docker volume ls` và khởi động lại để thấy marker.

### Câu 13 — down --volumes dùng khi nào?

Bạn chỉ muốn dừng lab để mai tiếp tục. Có nên `down --volumes`?

**Đáp án:** Không. Nó có thể xóa `pg_data`. Chọn `down` thông thường nếu cần giữ dữ liệu.

### Câu 14 — Cần xóa toàn bộ dữ liệu giả đã hết hạn?

Nếu đã được duyệt tiêu hủy, bạn có thể dùng `down --volumes` mà không cần kiểm tra gì vì project name đã biết?

**Đáp án:** Không. Vẫn phải xác minh Engine, project, volume ownership, dữ liệu synthetic, backup/evidence retention và quyền phê duyệt, rồi mới thực hiện đúng nhánh phá hủy.

### Câu 15 — Global prune có phạm vi project?

Bạn chạy `docker system prune -a --volumes` để dọn project này trên host có nhiều team. Có an toàn không?

**Đáp án:** Không. Prune có thể tác động tài nguyên chưa sử dụng trên toàn Engine, không giới hạn tự nhiên vào một Compose project.

### Câu 16 — Tại sao logs phải được thu trước cleanup?

`down` xóa containers, sau đó `docker compose logs --tail=all` có chắc lấy lại stdout/stderr của container cũ không?

**Đáp án:** Không. Container local logs có thể mất theo vòng đời container và rotation; cần collector hoặc xuất evidence đã redaction trước khi dọn.

### Câu 17 — Sau down/up thấy DB chỉ có seed

Marker mất sau khi `down`/`up`. Có chắc `down` xóa dữ liệu?

**Đáp án:** Không. Có thể dùng nhầm project/context, mount volume mới, đã `down -v` trước đó, hoặc init vào data dir khác. Kiểm tra IDs/volume trước khi kết luận.

### Câu 18 — Chỉnh YAML rồi chỉ restart

Bạn đổi `mem_limit`/`user`/`ports`, sau đó chỉ `docker compose restart api`. Đã chắc HostConfig mới được áp dụng chưa?

**Đáp án:** Chưa. Container thường cần được recreate qua `up`/pipeline phù hợp để nhận cấu hình mới; xác minh với `docker inspect`.

### Câu 19 — Rotation DB password bằng đổi file

Bạn đổi nội dung `db_password.txt` nhưng PostgreSQL đã khởi tạo và API readiness lỗi. Vì sao?

**Đáp án:** File secret không tự đổi password server role; cần rotation server/client theo kế hoạch, không xóa volume để thử lại.

### Câu 20 — Backup file dump đủ để ký RTO?

Nhóm có `handoffdb.dump` và SHA-256, không có restore drill. Có thể ký RTO 30 phút không?

**Đáp án:** Không. Checksum chứng minh integrity đối với manifest đáng tin, không chứng minh restore hoặc app readiness; phải diễn tập trên đích cô lập và đo thời gian thực.

### Câu 21 — Người nhận chưa chạy được runbook

Người viết khẳng định “up được trên máy tôi”, nhưng người trực vận hành không biết context, secret source hay lệnh rollback. Đã bàn giao chưa?

**Đáp án:** Chưa. Phải hoàn thiện runbook, config contract, owner, access và handover rehearsal trên môi trường được phép.

### Câu 22 — High finding có thể bỏ qua vì lab pass?

Security review phát hiện API public chưa có auth/TLS, nhưng test CRUD vẫn pass. Có thể ký production-ready không?

**Đáp án:** Không. Functional PASS không xóa finding security. Cần fix/mitigate được phê duyệt và verify lại trước production release gate.

---

## Tài liệu tham khảo

- [Docker Docs — Compose Specification: services/container configuration](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Compose Container Specification: user, cap_drop, read_only, security_opt, mem_limit, tmpfs, logging](https://docs.docker.com/reference/compose-file/container-spec/)
- [Docker Docs — Compose secrets và phạm vi cấp secret cho service](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Compose secrets uid/gid/mode và giới hạn file-backed bind source](https://docs.docker.com/reference/compose-file/container-spec/#secrets)
- [Docker Docs — Docker Compose down, --remove-orphans, --rmi và --volumes](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — Docker Compose up và --wait](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — Docker Compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — Docker Compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Docs — Docker Compose logs](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker Docs — Docker Compose stats](https://docs.docker.com/reference/cli/docker/compose/stats/)
- [Docker Docs — Compose networking và service DNS](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Docker port publishing và caveat localhost trên Engine cũ](https://docs.docker.com/engine/network/port-publishing/)
- [Docker Docs — Docker bridge networking và firewall](https://docs.docker.com/engine/network/packet-filtering-firewalls/)
- [Docker Docs — Docker volumes và persistence](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Control startup order / service_healthy](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Logging drivers / local driver và retention](https://docs.docker.com/engine/logging/drivers/local/)
- [Docker Docs — Docker Scout CVE analysis](https://docs.docker.com/scout/explore/analysis/)
- [Docker Docs — Docker container security](https://docs.docker.com/engine/security/)
- [PostgreSQL 17 Docs — Roles and privileges](https://www.postgresql.org/docs/17/user-manag.html)
- [PostgreSQL 17 Docs — pg_dump / logical backup](https://www.postgresql.org/docs/17/app-pgdump.html)
- [PostgreSQL 17 Docs — pg_restore / verify restore](https://www.postgresql.org/docs/17/app-pgrestore.html)
- [Psycopg 3 Docs — Parameter binding](https://www.psycopg.org/psycopg3/docs/basic/params.html)

**Ghi nhớ:** một Docker Compose stack chỉ thực sự sẵn sàng bàn giao khi có **bằng chứng về runtime security**, **lựa chọn dọn tài nguyên đúng phạm vi** và **runbook được người tiếp nhận sử dụng được**. Kiểm tra Engine/context, project, ports, network, user, capabilities, secrets, image provenance, health, logs và named volumes; ghi finding có owner/severity thay vì tự coi “Up” là “Secure”. Dùng `docker compose -p <project> down` để dừng/xóa container/network **và giữ named volumes**; chỉ dùng `down --volumes` khi tiêu hủy **dữ liệu thử nghiệm đã được phê duyệt**, sau khi xác minh volume thật và lưu evidence. Không prune toàn host để dọn một project, không in password vào biên bản và không ký production-ready khi còn rủi ro nghiêm trọng chưa xử lý.
