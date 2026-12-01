# Diễn tập cập nhật, quay lại phiên bản và phục hồi dữ liệu

Một bản triển khai Docker chỉ được xem là có thể phục hồi khi đội vận hành chứng minh được **đã triển khai đúng image và cấu hình**, **có thể quay về phiên bản ứng dụng trước**, và **có thể khôi phục dữ liệu khi chính dữ liệu bị hỏng hoặc mất**. Ba việc này liên quan nhưng không tương đương. `docker compose up -d` có thể recreate container mà vẫn giữ named volume; rollback image không tự đảo ngược database migration; và có file backup mà chưa từng thử restore thì chưa chứng minh hệ thống có thể phục hồi.

Bài **Thực hành tổng hợp** này kết nối các kiến thức trong module Docker (`DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`): Dockerfile và multi-stage/image identity, Docker Engine/container lifecycle, Compose, mạng, volumes, giới hạn tài nguyên, healthcheck, CI/CD, bảo mật chuỗi cung ứng và xử lý sự cố. Người học sẽ làm một **diễn tập có kiểm soát** trên Docker Engine lab, sử dụng Python standard library và SQLite, với các điểm kiểm chứng trước/sau mỗi thao tác.

Chúng ta tạo **hai image với hai tag cố định trong suốt bài lab** `e2e-rehearsal:v1` và `e2e-rehearsal:v2`, deploy một API nhỏ trên port loopback, ghi dữ liệu vào một **named volume**, tạo backup riêng bằng **SQLite Online Backup API**, cập nhật v1 → v2, quay lại v1, rồi cố tình xóa một bản ghi giả và restore từ backup đã kiểm tra. Mọi thay đổi dữ liệu trong ví dụ đều là dữ liệu **do lab tự tạo**, không bao giờ chạy với database sản xuất.

> **Giới hạn bắt buộc:** Chỉ thực hành trên Docker Engine/VM được phép, project Compose hoàn toàn riêng và không chứa dữ liệu thật. Đừng dùng database, volume, registry hoặc credentials production. Không chạy `docker compose down -v`, `docker volume prune`, `docker system prune` hoặc `docker rm -f` hàng loạt. Bước khôi phục sẽ **ghi đè nội dung database lab**, chỉ chạy khi đã xác định đúng volume và dừng service ghi dữ liệu; hướng dẫn có các guard để giảm nguy cơ gõ nhầm.

## 1. Kết quả cần đạt và tiêu chí thành công

Sau bài này, người học có thể:

1. Phân biệt **update image/config**, **rollback ứng dụng** và **restore dữ liệu** theo mục tiêu, rủi ro và điều kiện cho phép.
2. Đóng gói một ứng dụng có state thành hai image `v1/v2`; kiểm tra image ID, Compose model và container image ID trước/sau recreate.
3. Chuẩn bị named volumes cho dữ liệu **đang hoạt động** và **bản backup**, xác minh dữ liệu còn sau recreate.
4. Tạo SQLite backup nhất quán bằng `sqlite3.Connection.backup()`, kiểm tra integrity và **thử restore** thay vì chỉ nhìn thấy file.
5. Thực hiện migration theo hướng **expand trước, chuyển code sau** để v1 và v2 cùng đọc được schema trong giai đoạn chuyển tiếp.
6. Dùng `docker compose up -d --no-build --pull never --wait` và `docker compose run --rm -T --no-deps` đúng mục đích.
7. Rollback image v2 → v1 mà không xóa data volume, rồi kiểm tra **dữ liệu mới vẫn tồn tại** dù code trở lại v1.
8. Diễn tập **recovery point**: phục hồi một snapshot tốt sau khi đã mô phỏng xóa nhầm; chấp nhận rằng các thay đổi **sau snapshot** có thể mất.
9. Tính và giải thích **RPO/RTO**, thiết lập GO/NO-GO gates, backup retention, quyền hạn, logs và kế hoạch diễn tập cho môi trường thật.

### 1.1. Ba phép thử khác nhau

| Phép thử | Bạn thay đổi gì? | Điều mong đợi | Không tự xử lý được |
| --- | --- | --- | --- |
| **Update** | Image/config đang chạy từ v1 sang v2 | API chạy v2, dữ liệu cũ còn, health đạt | Migration sai, dữ liệu mất, secret sai |
| **Rollback** | Chuyển code/config về release v1 đã biết | API lại chạy v1, app tương thích schema đang có | Hoàn tác DB migration, hồi phục bản ghi bị xóa |
| **Restore** | Đưa database về snapshot được chọn | Trạng thái DB tại recovery point được khôi phục | Những ghi mới sau snapshot, nếu không có log/replication để replay |

**Một lệnh rollback không phải là một bản backup.** Và một bản backup không tự là rollback executable khi chưa có toolchain/schema/runtime tương thích.

## 2. Bản đồ lab, ranh giới dữ liệu và release timeline

```mermaid
flowchart TD
    SRC["Dockerfile + app.py<br/>Python stdlib"] --> B1["Image v1: e2e-rehearsal:v1"]
    SRC --> B2["Image v2: e2e-rehearsal:v2"]
    CFG["compose.yaml + lab.env<br/>APP_IMAGE"] --> API["API service<br/>127.0.0.1:18087"]
    B1 --> API
    B2 --> API
    API --> DB["Named volume: app-data<br/>/data/items.sqlite3"]
    OPS["One-off ops service<br/>init/add/list/migrate/backup/restore"] --> DB
    OPS --> BACKUP["Named volume: backup-data<br/>/backup/*.sqlite3"]
    DB -. "SQLite backup() snapshot" .-> BACKUP
    BACKUP -. "Restore có chủ đích<br/>khi API đã stop" .-> DB
```

Tên `app-data` và `backup-data` là **keys bên trong Compose project**. Docker đặt tên volume thực tế theo **project name** (ví dụ `e2e-dr14_app-data`), nên không nhầm hai volumes với nhau. Chúng cùng tồn tại trên **một Docker Engine lab**: đây là bài tập minh họa recovery, **không phải backup chịu được mất host/disk**. Production cần bản sao ngoài failure domain, immutable/offsite retention, kiểm thử restore và chính sách mã hóa.

### 2.1. Timeline của diễn tập

```mermaid
flowchart LR
    A["T0: build image v1/v2"] --> B["T1: start v1<br/>schema 1, item alpha"]
    B --> C["T2: backup trước migration<br/>snapshot B0"]
    C --> D["T3: ADD COLUMN note<br/>schema 2, vẫn chạy v1"]
    D --> E["T4: deploy v2<br/>thêm item beta"]
    E --> F["T5: rollback image v1<br/>data & schema vẫn là mới"]
    F --> G["T6: backup tốt B1<br/>2 items, schema 2"]
    G --> H["T7: delete alpha + add gamma<br/>sự cố giả lập"]
    H --> I["T8: stop API + restore B1<br/>alpha và beta trở lại, gamma mất"]
```

| Mốc | Image API | Schema | Items được mong đợi | Bằng chứng |
| --- | --- | --- | --- | --- |
| T1 | v1 | 1 | `alpha` | `/version`, `ops list` |
| T2 | v1 | 1 | `alpha` | B0 có integrity `ok` |
| T3 | v1 | 2 | `alpha` | Migration additive, v1 health vẫn đạt |
| T4 | v2 | 2 | `alpha, beta` | Container image ID v2, v2 health |
| T5 | v1 | 2 | `alpha, beta` | Code rollback, schema **không tự rollback** |
| T6 | v1 | 2 | `alpha, beta` | B1 có 2 rows |
| T7 | v1 | 2 | `beta, gamma` | Thao tác xóa giả lập đã được guard |
| T8 | v1 | 2 | `alpha, beta` | B1 được restore, gamma sau B1 không còn |

Các giá trị là **kỳ vọng theo trình tự trên một project sạch**. Nếu có volume cũ hoặc người khác đang dùng project name, không chạy tiếp và không xóa tài nguyên để đạt kỳ vọng; tạo môi trường lab mới sau khi xác minh ownership.

## 3. Preflight: xác nhận Docker context và chống đụng dữ liệu khác

### 3.1. Điều kiện đầu vào

Lab cần Docker Engine hỗ trợ Linux containers, Docker Compose v2, kết nối registry để lấy image nền `python:3.13-slim` (hoặc nguồn được cấp phép), terminal Bash trên Linux/macOS/WSL và quyền tạo image/containers/volumes trên **máy lab riêng**. Không cần Docker Swarm, Kubernetes, registry write credentials hoặc dịch vụ cloud.

```bash
# READ-ONLY: kiểm tra Docker Engine được kết nối.
docker context show
docker version
docker compose version
docker info --format 'Server={{.ServerVersion}} OS={{.OSType}}'

# Xác minh project name chưa thuộc môi trường nào khác.
docker compose ls -a
docker volume ls --filter label=com.docker.compose.project=e2e-dr14
```

Nếu project `e2e-dr14` hoặc volumes do project này quản lý đã tồn tại nhưng bạn không biết owner, **dừng** và chọn một project name khác, rồi thay nó **nhất quán** trong mọi lệnh. Docker context trỏ remote Engine đồng nghĩa việc tạo/xóa volumes sẽ diễn ra trên **remote daemon**; đừng tưởng dữ liệu nằm ở laptop.

### 3.2. Bảo vệ dữ liệu trước các thao tác ghi

Đặt các điều kiện đơn giản cho mọi chặng:

- **Trước update:** đã tạo backup B0, backup được verify, image v1 vẫn truy cập được, migration đã được thử.
- **Trước rollback:** image v1 còn, v1 chạy được với schema hiện tại, không có migration mang tính phá hủy.
- **Trước xóa giả lập:** B1 đã verify, mọi row là dữ liệu giả, môi trường chính xác là `e2e-dr14`.
- **Trước restore:** API đã được stop, target path/database và snapshot B1 đã được kiểm tra; chỉ runner `ops` được quyền ghi database.
- **Sau restore:** kiểm tra `PRAGMA integrity_check`, item count, nội dung cụ thể, API health và release image ID.

**Các bước này không thể rút gọn thành “container đang healthy”**. Một service khỏe vẫn có thể kết nối nhầm database hoặc phục hồi sai recovery point.

## 4. Tạo file lab: Python chuẩn thư viện và hai release images

Tạo một thư mục sạch, ví dụ `docker-e2e-dr14-lab/`, với đúng các file sau do **người học tự tạo để thực hành** (không phải những file worker ghi trong module):

```text
docker-e2e-dr14-lab/
├── Dockerfile
├── app.py
├── compose.yaml
└── lab.env
```

Không đặt database thật, `.env` chứa secrets hoặc SSH keys trong build context. Mỗi lệnh sau được chạy từ thư mục lab và yêu cầu chỉ có những file trên.

### 4.1. Thiết kế ứng dụng

Ứng dụng có bảng `items`, với schema ban đầu:

```sql
CREATE TABLE items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL
);
```

Release `v2` bổ sung trường `note`:

```sql
ALTER TABLE items ADD COLUMN note TEXT NOT NULL DEFAULT '';
```

Đây là migration **additive**: code v1 chỉ đọc `id, name` vẫn hoạt động với bảng đã có thêm `note`. Code v2 yêu cầu cột `note` có trước khi được coi là ready. Trường mới có giá trị mặc định cho records cũ, giúp rehearsal rollback không cần xóa cột.

### 4.2. app.py — logic SQLite, backup/restore và HTTP health

Nội dung đầy đủ:

```python
import json
import os
import sqlite3
import sys
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


DB = Path("/data/items.sqlite3")
RELEASE = Path("/app/version.txt").read_text(encoding="utf-8").strip()


def connect(path=DB, readonly=False):
    if readonly:
        return sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
    return sqlite3.connect(str(path), timeout=10)


def columns(db):
    return {row[1] for row in db.execute("PRAGMA table_info(items)")}


def schema(db):
    return 2 if "note" in columns(db) else 1


def init_db():
    with closing(connect()) as db:
        with db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS items ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "name TEXT NOT NULL)"
            )
    print("INIT_OK")


def migrate_v2():
    init_db()
    with closing(connect()) as db:
        if "note" not in columns(db):
            with db:
                db.execute(
                    "ALTER TABLE items "
                    "ADD COLUMN note TEXT NOT NULL DEFAULT ''"
                )
    print("MIGRATION_OK schema=2")


def add_item(name, note=""):
    if not name.strip():
        raise ValueError("name must not be empty")
    init_db()
    with closing(connect()) as db:
        if RELEASE == "v2":
            if "note" not in columns(db):
                raise RuntimeError("v2 requires schema 2; run migrate-v2")
            sql, params = (
                "INSERT INTO items(name, note) VALUES (?, ?)",
                (name, note),
            )
        else:
            if note:
                raise ValueError("v1 accepts only name")
            sql, params = "INSERT INTO items(name) VALUES (?)", (name,)
        with db:
            cursor = db.execute(sql, params)
            item_id = cursor.lastrowid
    print(f"INSERT_OK id={item_id}")


def list_items():
    init_db()
    with closing(connect()) as db:
        if RELEASE == "v2":
            if "note" not in columns(db):
                raise RuntimeError("v2 requires schema 2")
            rows = db.execute(
                "SELECT id, name, note FROM items ORDER BY id"
            ).fetchall()
            items = [
                {"id": rid, "name": name, "note": note}
                for rid, name, note in rows
            ]
        else:
            rows = db.execute(
                "SELECT id, name FROM items ORDER BY id"
            ).fetchall()
            items = [
                {"id": rid, "name": name} for rid, name in rows
            ]
        info = {"release": RELEASE, "schema": schema(db), "items": items}
    print(json.dumps(info, ensure_ascii=False))


def print_schema():
    init_db()
    with closing(connect()) as db:
        count = db.execute("SELECT COUNT(*) FROM items").fetchone()[0]
        print(f"schema={schema(db)} count={count}")


def check_backup(path):
    with closing(connect(path, readonly=True)) as db:
        result = db.execute("PRAGMA integrity_check").fetchone()[0]
        count = db.execute("SELECT COUNT(*) FROM items").fetchone()[0]
        print(
            f"BACKUP_CHECK integrity={result} "
            f"schema={schema(db)} count={count}"
        )
        if result != "ok":
            raise RuntimeError("backup integrity check failed")


def backup(path):
    target_path = Path(path)
    if target_path.exists():
        raise FileExistsError(f"refuse to overwrite: {target_path}")
    if not DB.is_file():
        raise FileNotFoundError(f"database not found: {DB}")
    with closing(connect(readonly=True)) as source:
        with closing(connect(target_path)) as target:
            source.backup(target)
    check_backup(target_path)
    print(f"BACKUP_OK path={target_path}")


def restore(path):
    if os.getenv("LAB_RESTORE_ALLOWED") != "YES":
        raise PermissionError("set LAB_RESTORE_ALLOWED=YES in lab only")
    # Caller must stop API writers before this operation.
    check_backup(path)
    with closing(connect(path, readonly=True)) as source:
        with closing(connect()) as target:
            source.backup(target)
            if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("restored database integrity check failed")
    print(f"RESTORE_OK snapshot={path}")


def delete_demo(item_id):
    if os.getenv("LAB_DELETE_ALLOWED") != "YES":
        raise PermissionError("set LAB_DELETE_ALLOWED=YES in lab only")
    with closing(connect()) as db:
        with db:
            changed = db.execute(
                "DELETE FROM items WHERE id=?", (int(item_id),)
            ).rowcount
    print(f"DELETE_DEMO_OK rows={changed}")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/health", "/version"):
            self.send_error(404, "not found")
            return
        try:
            with closing(connect()) as db:
                count = db.execute(
                    "SELECT COUNT(*) FROM items"
                ).fetchone()[0]
                current_schema = schema(db)
            if RELEASE == "v2" and current_schema < 2:
                raise RuntimeError("migration required")
            code = 200
            body = {
                "ok": True, "release": RELEASE,
                "schema": current_schema, "items": count,
            }
        except (sqlite3.Error, RuntimeError) as exc:
            code = 503
            body = {"ok": False, "error": type(exc).__name__}
        data = (json.dumps(body) + "\n").encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main():
    if len(sys.argv) < 2:
        raise SystemExit("usage: app.py <command> [args...]")
    command, *args = sys.argv[1:]
    if command == "init":
        init_db()
    elif command == "migrate-v2":
        migrate_v2()
    elif command == "add":
        if not args:
            raise SystemExit("add requires name [note]")
        add_item(args[0], args[1] if len(args) > 1 else "")
    elif command == "list":
        list_items()
    elif command == "schema":
        print_schema()
    elif command == "backup":
        if len(args) != 1:
            raise SystemExit("backup requires snapshot path")
        backup(args[0])
    elif command == "check-backup":
        if len(args) != 1:
            raise SystemExit("check-backup requires snapshot path")
        check_backup(args[0])
    elif command == "restore":
        if len(args) != 1:
            raise SystemExit("restore requires snapshot path")
        restore(args[0])
    elif command == "delete-demo":
        if len(args) != 1:
            raise SystemExit("delete-demo requires item id")
        delete_demo(args[0])
    elif command == "serve":
        init_db()
        ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
    else:
        raise SystemExit(f"unknown command: {command}")


if __name__ == "__main__":
    main()
```

**Điểm kiểm chứng trong chương trình:**

- `RELEASE` lấy từ file `/app/version.txt` **được đóng gói lúc build**, không phải environment variable mà người dùng có thể đổi để giả lập image v2.
- `init_db()` dùng `CREATE TABLE IF NOT EXISTS`, không xóa rows khi API restart.
- `migrate_v2()` chỉ thêm cột `note` nếu chưa có; gọi lại không nhân đôi cột.
- v1 chỉ đọc `id/name`, nên chạy được với cả schema 1 và schema 2. v2 yêu cầu schema 2.
- `backup()` dùng SQLite `Connection.backup()`, **không đơn thuần copy file database đang được ghi**; snapshot được kiểm tra `PRAGMA integrity_check` và row count.
- `restore()` **ghi đè nội dung database đích từ snapshot**. Biến `LAB_RESTORE_ALLOWED=YES` là guard tránh chạy nhầm, **không phải cơ chế cấp quyền bảo mật**. Phải dừng API writer ngoài chương trình.
- `delete-demo` chỉ được dùng với dữ liệu giả do bài lab tạo, yêu cầu biến xác nhận riêng. Không chuyển lệnh này sang hệ thống thật.
- `/health` phụ thuộc khả năng đọc SQLite và schema tương thích, trả 503 khi không đạt; trong sản phẩm thật còn phải kiểm tra thêm dependencies, latency và dữ liệu nghiệp vụ.

**Giới hạn:** Đây là lab có một SQLite database, một API instance và không có write traffic production. Restore/backup cho PostgreSQL, MySQL, distributed database, multi-node volumes và message queues đòi công cụ/snapshot/transaction log chuyên dụng. Không sao chép nguyên cách restore SQLite sang các hệ đó.

## 5. Dockerfile và Compose: tách image khỏi data và backup

### 5.1. Dockerfile — build hai release tags từ cùng source

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim

ARG APP_RELEASE=v1
WORKDIR /app
COPY app.py /app/app.py

# Đặt version vào image, không đổi bằng env khi recreate.
RUN case "$APP_RELEASE" in v1|v2) ;; *) exit 1 ;; esac \
    && printf '%s\n' "$APP_RELEASE" > /app/version.txt \
    && mkdir -p /data /backup \
    && printf 'lab-volume-init\n' > /data/.volume-init \
    && printf 'lab-volume-init\n' > /backup/.volume-init \
    && chown -R 10001:10001 /app /data /backup

LABEL edu.example.module="docker-e2e-dr14"
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001:10001
EXPOSE 8080
CMD ["python", "/app/app.py", "serve"]
```

Những quyết định có chủ đích:

- `APP_RELEASE` là **build argument**, được ghi vào `/app/version.txt` trong image. Mỗi tag v1/v2 sẽ được kiểm tra cùng image ID; không dùng `APP_VERSION` runtime để giả lập phiên bản. Để lab tự chứa trong một thư mục, cả hai image cùng sử dụng `app.py` có hai nhánh hành vi theo release; ở dự án thật, v1/v2 thường được build từ những source commits khác nhau và phải test compatibility tương ứng.
- `/data` và `/backup` là **mount targets**, không chứa database/backup thật bên trong image.
- File `.volume-init` giúp empty named volumes trên Docker Engine với local volume driver **được populate lần đầu từ thư mục trong image**; cả file và thư mục được cấp quyền cho UID 10001. Nếu dùng volume driver khác, vẫn phải **kiểm tra thực tế quyền ghi**, không giả định.
- Ứng dụng chạy non-root, không có secret và không công bố cổng ra ngoài chỉ vì `EXPOSE 8080`.
- `python:3.13-slim` là tag dễ học, **không phải base digest đã pin**. Release production cần pin digest, kiểm thử và scan theo chính sách chuỗi cung ứng.

**Một image v1 hoặc v2 đều không chứa dữ liệu database phát sinh lúc chạy.** Dữ liệu sẽ được lưu trong volume; đây là điều kiện để có thể recreate app container mà vẫn giữ dữ liệu.

### 5.2. compose.yaml — api service + công cụ ops one-off

```yaml
services:
  api:
    image: "${APP_IMAGE:?Set APP_IMAGE in lab.env}"
    ports:
      - "127.0.0.1:18087:8080"
    volumes:
      - app-data:/data
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=16m
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    pids_limit: 64
    mem_limit: 256m
    stop_grace_period: 10s
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2).close()"
      interval: 3s
      timeout: 3s
      retries: 12
      start_period: 5s

  ops:
    image: "${APP_IMAGE:?Set APP_IMAGE in lab.env}"
    profiles: ["ops"]
    entrypoint: ["python", "/app/app.py"]
    network_mode: "none"
    volumes:
      - app-data:/data
      - backup-data:/backup
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=16m
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    pids_limit: 64
    mem_limit: 256m

volumes:
  app-data:
  backup-data:
```

**Hai service có vai trò khác nhau:**

- `api` là dịch vụ HTTP chạy lâu dài, chỉ được mount `app-data`, **không được mount volume backup**. Như vậy app runtime không có đường truy cập thẳng vào snapshot.
- `ops` chỉ là công cụ chạy một lệnh quản trị rồi thoát; có quyền truy cập **cả data và backup volumes** để tạo/migrate/backup/restore. Vì quyền rộng hơn, **chỉ gọi ops ở những bước có kiểm soát**.
- `profiles: ["ops"]` tránh tự khởi chạy ops khi `docker compose up` bình thường. Khi **target rõ service ops** qua `docker compose run ... ops ...`, Compose cho phép chạy service ấy dù profile không bật mặc định.
- `network_mode: none` cho ops ngăn nó kết nối IP ra ngoài. Điều này phù hợp với SQLite, nhưng **không phù hợp** cho công cụ backup cần gửi tới remote object storage; production backup phải có cơ chế vận chuyển và mạng riêng được cấp phép.
- `read_only` làm root filesystem của container chỉ đọc; các paths `/data`, `/backup` vẫn ghi được qua mounts và `/tmp` qua tmpfs.
- `ports: ["127.0.0.1:18087:8080"]` chỉ publish API trên loopback của máy Docker host lab; không phải lời khuyên mở database/API public.
- Mức memory/pids chỉ dành cho **lab nhỏ**; không sao chép máy móc sang workload production.

### 5.3. lab.env — chọn release image cho cả api và ops

```dotenv
APP_IMAGE=e2e-rehearsal:v1
```

Không đưa credentials vào file này. `--env-file lab.env` ở Docker Compose được dùng **để nội suy APP_IMAGE** trong model, chứ không phải secret store. Khi đổi release, người học chỉnh **duy nhất dòng APP_IMAGE** theo hướng dẫn rồi chạy lại `config` trước khi up.

### 5.4. Quy ước lệnh để không tác động nhầm project

Tất cả ví dụ sử dụng cùng Compose project:

```text
docker compose --env-file lab.env -p e2e-dr14 <subcommand...>
```

Trong tài liệu này, mỗi lệnh được viết đầy đủ để tránh lệ thuộc biến alias của shell. **Project name cố định chỉ chấp nhận trên Docker Engine lab riêng**; với shared CI phải dùng project name duy nhất theo job/build ID. Nếu đã đổi tên project vì đụng owner, thay nó xuyên suốt trước khi chạy.

## 6. Build và xác minh đúng hai release images

Trong thư mục lab chứa `Dockerfile` và `app.py`:

```bash
docker build --progress=plain \
  --build-arg APP_RELEASE=v1 \
  -t e2e-rehearsal:v1 .

docker build --progress=plain \
  --build-arg APP_RELEASE=v2 \
  -t e2e-rehearsal:v2 .

docker image ls e2e-rehearsal
docker image inspect e2e-rehearsal:v1 \
  --format 'v1_id={{.Id}} user={{.Config.User}}'
docker image inspect e2e-rehearsal:v2 \
  --format 'v2_id={{.Id}} user={{.Config.User}}'
```

Trên Docker Engine bình thường và với cùng source, hai image có thể chia sẻ phần lớn **read-only layers**, nhưng `version.txt` khác khiến final image IDs khác nhau. Dừng nếu build một bản fail; **không push/deploy image cũ chỉ vì tag đã có từ lần chạy trước**.

### 6.1. Đọc version trực tiếp từ mỗi image

```bash
docker run --rm --network none --entrypoint cat \
  e2e-rehearsal:v1 /app/version.txt

docker run --rm --network none --entrypoint cat \
  e2e-rehearsal:v2 /app/version.txt
```

Kỳ vọng in lần lượt `v1` và `v2`. Các container tạm tạo bằng `docker run --rm` biến mất sau khi command kết thúc, **không phải API đang chạy** và cũng không chạm volumes.

### 6.2. Kiểm tra Compose model trước khi tạo data

```bash
docker compose --env-file lab.env -p e2e-dr14 config --quiet
docker compose --env-file lab.env -p e2e-dr14 config --images
docker compose --env-file lab.env -p e2e-dr14 config --services
```

Các output phải nhất quán: `APP_IMAGE=e2e-rehearsal:v1`, cả `api`/`ops` dùng image v1, named volumes `app-data`/`backup-data`, port loopback và healthcheck theo YAML. `config --quiet` chỉ kiểm tra model, **không xác minh image thực sự tồn tại, database đã backup hay ứng dụng đã khỏe**.

### 6.3. Release thật phải sử dụng digest

Tag local `v1/v2` trong lab được tạo bởi chính người học và không đổi trong suốt bài. Nhưng ở CI/CD và registry thật, mutable tag có thể trỏ sang artifact khác. Quy trình production cần:

```text
Trusted CI builds/tests image
       ↓
Push image → record registry manifest/index digest
       ↓
Verify signature/provenance, SBOM, security scan, target platform
       ↓
Deploy image: registry.example.invalid/team/api@sha256:<APPROVED_DIGEST>
       ↓
Record running container image ID + release config revision
```

**Image ID local, registry manifest digest và OCI index digest là các hash ở những cấp khác nhau.** Không so `docker inspect CONTAINER .Image` trực tiếp với registry index digest rồi kết luận phải bằng nhau; cần dùng release record/manifest mapping tương ứng.

## 7. Điểm xuất phát T1: tạo schema v1 và một item

### 7.1. Kiểm tra không có volume cũ của project

```bash
docker volume ls --filter label=com.docker.compose.project=e2e-dr14
docker compose --env-file lab.env -p e2e-dr14 ps -a
```

Trên một project mới, chưa có volumes/containers. Nếu đã có volumes từ lần thử trước mà bạn chưa biết trạng thái, **không ghi đè**. Rehearsal phải bắt đầu từ dữ liệu giả được nhận diện rõ, không tự xoá volume để lấy số lượng rows đẹp.

### 7.2. Tạo database ban đầu bằng one-off ops container

```bash
docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops init

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops schema
```

Kỳ vọng:

```text
INIT_OK
schema=1 count=0
```

Lần đầu `ops` chạy, Docker tạo hai **named volumes** của project và mount chúng vào `/data`/`/backup`. Thư mục từ image với file `.volume-init` được copy vào volume rỗng theo semantics phổ biến của Docker local volume driver, cùng ownership cần thiết để UID 10001 ghi file. Nếu có `PermissionError`, dừng kiểm tra owner/driver; **không dùng `chmod -R 777` hay `--privileged`**.

`run --rm` xóa **ops container** khi nó kết thúc, không tự xóa named volume. `-T` tắt pseudo-TTY, `--no-deps` không tự start dependencies, còn `--pull never` không lén tải image ngoài những image đã build local.

### 7.3. Ghi item đầu tiên và khởi chạy API v1

```bash
docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops add alpha

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops list

docker compose --env-file lab.env -p e2e-dr14 \
  up -d --no-build --pull never --wait --wait-timeout 90 api

docker compose --env-file lab.env -p e2e-dr14 ps
```

Kỳ vọng `INSERT_OK id=1`, `schema=1` với một row `alpha`, và API health đạt. Vì Compose service có image local tồn tại, `--no-build --pull never` đảm bảo bước up **không build lại image hoặc tự pull một tag khác**.

### 7.4. Kiểm tra HTTP và image đang chạy

```bash
curl --noproxy '*' --fail --silent \
  http://127.0.0.1:18087/health

curl --noproxy '*' --fail --silent \
  http://127.0.0.1:18087/version

CID="$(docker compose --env-file lab.env -p e2e-dr14 ps -q api)"
docker inspect --format \
  'container={{.Id}} image_id={{.Image}} state={{.State.Status}}' \
  "$CID"
docker image inspect e2e-rehearsal:v1 --format '{{.Id}}'
```

Hai endpoint trả JSON có `"ok": true`, `"release": "v1"`, `"schema": 1`, `"items": 1`. Image ID của running container phải khớp ID local của `e2e-rehearsal:v1` trên cùng daemon/platform. `curl` chỉ gọi loopback của Docker host lab; trên Docker Desktop/remote Engine, port forwarding và cách truy cập host có thể khác.

**Lưu evidence T1:** Docker context, project name, CID, image ID v1, output health/version, schema/count và logs ở `docker compose ... logs api`. Chưa có bằng chứng nào về khả năng **phục hồi** cho tới khi backup/restore được diễn tập.

## 8. Điểm T2: backup trước thay đổi schema

Trước khi nâng version, tạo một recovery point B0 trên volume backup **khác data volume**:

```bash
docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops \
  backup /backup/before-v2.sqlite3

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops \
  check-backup /backup/before-v2.sqlite3
```

Kỳ vọng:

```text
BACKUP_CHECK integrity=ok schema=1 count=1
BACKUP_OK path=/backup/before-v2.sqlite3
BACKUP_CHECK integrity=ok schema=1 count=1
```

Điều đã được xác minh:

- SQLite đọc database nguồn qua một connection riêng và tạo **snapshot nhất quán** sang một database file khác bằng `Connection.backup()`.
- Snapshot được mở lại, chạy `PRAGMA integrity_check` và đếm rows. Điều này mạnh hơn việc chỉ chạy `ls -l /backup`.
- `backup()` **từ chối ghi đè file backup đã có**, tránh làm mất recovery point B0 vì chạy lệnh lặp lại.

**Những gì chưa được chứng minh:** Backup chưa được restore, chưa có offsite copy, chưa được mã hóa/đặt retention, và không có bằng chứng chống lỗi hỏng host/disk. B0 và source DB đều nằm trong cùng Docker Engine lab; trong production đó **không phải** chiến lược disaster recovery hoàn chỉnh.

### 8.1. Vì sao không sao chép file SQLite sống bằng docker cp?

SQLite có transaction/journal/WAL semantics. Dùng `docker cp` hoặc `cp` trực tiếp trên database **đang ghi** có thể tạo bản sao không nhất quán hoặc thiếu WAL/journal cần thiết. SQLite Backup API được thiết kế để tạo snapshot nhất quán khi nguồn có thể đang được sử dụng. Với database khác, dùng native backup/log shipping/snapshot procedure được vendor hỗ trợ; **không lấy “container đang running” làm tiêu chí backup hợp lệ**.

### 8.2. Nếu backup fail phải làm gì?

Không chạy tiếp migration. Ghi lại error code/stdout/stderr của `ops backup`, quyền ghi `/backup`, dung lượng volume/host và trạng thái DB. Nếu file snapshot partial được tạo, **không đánh dấu đó là backup tốt**. Chỉ sau khi sửa nguyên nhân và tạo backup có tên mới, kiểm tra integrity/rows, mới cho phép update.

## 9. Điểm T3: migration tương thích ngược trước khi đổi API image

**Mục tiêu:** chuyển schema 1 → 2 trong khi API v1 vẫn có thể tiếp tục đọc `id/name`. Đây là hình thức đơn giản của chiến lược **expand → migrate/dual compatibility → switch application → contract later**.

### 9.1. Chuyển APP_IMAGE trong lab.env sang v2, chưa recreate API

Sửa **duy nhất** dòng trong `lab.env` thành:

```dotenv
APP_IMAGE=e2e-rehearsal:v2
```

Kiểm tra model mong muốn:

```bash
docker compose --env-file lab.env -p e2e-dr14 config --quiet
docker compose --env-file lab.env -p e2e-dr14 config --images

# READ-ONLY: existing API vẫn có thể là v1 cho đến khi chạy up.
CID="$(docker compose --env-file lab.env -p e2e-dr14 ps -q api)"
docker inspect --format '{{.Image}}' "$CID"
docker image inspect e2e-rehearsal:v1 --format '{{.Id}}'
```

**Quan trọng:** Đổi `lab.env` và chạy `compose config` **không tự recreate container**. Desired config hiện tham chiếu v2, nhưng API đang chạy vẫn được tạo từ image v1. Đây là thời điểm cần phân biệt **config dự định** và **runtime thực tế**.

### 9.2. Chạy migration v2 bằng container ops một lần

```bash
# API v1 đang chạy. Migration additive chỉ trên dữ liệu lab.
docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops migrate-v2

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops schema

curl --noproxy '*' --fail --silent \
  http://127.0.0.1:18087/version
```

Kỳ vọng `MIGRATION_OK schema=2` và `schema=2 count=1`. HTTP từ API đang chạy vẫn in `"release": "v1"`, nhưng `"schema": 2`. v1 tiếp tục đọc dữ liệu được vì cột `note` không phá giao diện `id/name`.

**Tính idempotent:** chạy `migrate-v2` lần thứ hai sẽ thấy cột đã có và không thêm lại. Đây là đặc tính hữu ích nhưng không thay thế migration version table/locking/transaction policy của các hệ cơ sở dữ liệu thật.

### 9.3. Vì sao không xóa cột cũ ngay?

Rollback v2 → v1 yêu cầu **v1 còn hiểu schema sau migration**. Nếu thay vì `ADD COLUMN` bạn đổi tên `name` hoặc xóa cột mà v1 đang đọc, rollback image có thể khởi động nhưng truy vấn lỗi. Với hệ thống thật, migration phá vỡ tương thích thường cần:

1. **Expand:** thêm cột/table/interface mới mà code cũ vẫn dùng được.
2. **Migrate:** backfill/dual-write và chạy tests dữ liệu.
3. **Switch:** chuyển sang code mới, giữ compatibility window đủ dài.
4. **Contract:** chỉ xóa cấu trúc cũ sau khi hết đường rollback và có approval/backup.

**Không áp dụng contract step trong lab này** vì chúng ta muốn chứng minh rollback có thể thực hiện an toàn.

## 10. Điểm T4: cập nhật ứng dụng v1 → v2

### 10.1. Pre-update gate

Trước khi cho Compose thay container:

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| B0 đã có và integrity đạt? | `check-backup B0` trả `ok`, schema 1/count 1 |
| Schema hiện tại đã là 2? | `ops schema` |
| v1 vẫn phục vụ được? | HTTP `/health` trả `ok=true` |
| Image v2 tồn tại và đúng source? | `docker image inspect e2e-rehearsal:v2` |
| Model chỉ đổi image như kế hoạch? | `docker compose config --images`, review mounts/port |
| Data volume/backup volume còn nguyên? | `docker volume ls/inspect` theo project |
| Có đường rollback? | Image v1 còn, schema 2 tương thích code v1 |

Nếu một gate FAIL hoặc chưa rõ, **NO-GO**. Không cố sửa bằng cách `down -v` hoặc tạo data volume mới.

### 10.2. Reconcile API container sang v2

```bash
docker compose --env-file lab.env -p e2e-dr14 \
  up -d --no-build --pull never --wait --wait-timeout 90 api

docker compose --env-file lab.env -p e2e-dr14 ps
docker compose --env-file lab.env -p e2e-dr14 logs --tail 40 api

CID="$(docker compose --env-file lab.env -p e2e-dr14 ps -q api)"
docker inspect --format \
  'container={{.Id}} image_id={{.Image}} status={{.State.Status}}' \
  "$CID"
docker image inspect e2e-rehearsal:v2 --format '{{.Id}}'
```

Theo Docker Compose, `up` thường **recreate** container khi image hoặc service config đã đổi, nhưng **giữ named volumes đã gắn**. Vì vậy container ID có thể thay, image ID chuyển từ v1 sang v2, còn `/data/items.sqlite3` vẫn ở cùng named volume.

`--wait` đợi điều kiện running/healthy, **không là end-to-end business test**. Đây cũng không phải rollout zero-downtime: Compose single-host có thể tạo khoảng gián đoạn khi recreate; nếu cần canary/blue-green, phải có chiến lược ingress/routing và capacity riêng.

### 10.3. Kiểm tra dữ liệu cũ và thêm dữ liệu bằng code v2

```bash
curl --noproxy '*' --fail --silent \
  http://127.0.0.1:18087/version

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops list

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops add beta note-for-beta

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops list
```

Kỳ vọng HTTP trả `release=v2, schema=2`, item `alpha` còn với `note=""` và item `beta` được thêm với `note="note-for-beta"`. Đây là bằng chứng quan trọng: **nâng image không mặc nhiên reset database**.

Ví dụ đầu ra (IDs giả định project mới):

```json
{
  "release": "v2",
  "schema": 2,
  "items": [
    {"id": 1, "name": "alpha", "note": ""},
    {"id": 2, "name": "beta", "note": "note-for-beta"}
  ]
}
```

**Dừng tại đây để ghi evidence T4.** Lưu image ID/container ID sau update, Compose config hash nếu cần, schema/count và HTTP/version. `docker compose restart api` không phải cách phát hành image mới: nó chỉ restart container đã có, không thay đổi image hoặc cập nhật biến cấu hình đã đổi.

## 11. Điểm T5: rollback code v2 → v1, không rollback database

Giả sử bản v2 có lỗi nghiệp vụ cần quay về image v1. Trong bài lab, chúng ta thực hiện rollback **có kế hoạch**, không tạo lỗi nguy hiểm để ép fallback. Quan trọng nhất là biết **v1 còn đọc được schema 2** nhờ migration additive.

### 11.1. Kiểm tra điều kiện rollback

| Điều kiện | Bằng chứng |
| --- | --- |
| Image v1 còn tồn tại | `docker image inspect e2e-rehearsal:v1` |
| DB đang ở schema 2 | `ops schema` khi APP_IMAGE còn là v2 |
| Bản v1 hỗ trợ schema 2 | v1 truy vấn `id/name`, không cần xóa `note` |
| Named data volume vẫn đúng | `docker inspect .Mounts`, Compose volumes |
| Backup B0 còn và đã được kiểm tra | `ops check-backup /backup/before-v2.sqlite3` |
| Không có migration phá dữ liệu | Đã review SQL `ADD COLUMN`, không drop/rename cột v1 cần |

**Không tự áp dụng cách rollback này cho ứng dụng thật nếu migration đã xóa cột hoặc format dữ liệu cũ không đọc được.** Khi cần, phải dùng compatibility release, feature flag, forward fix hoặc data restore theo quy trình riêng.

### 11.2. Chọn lại image v1 trong lab.env

Đổi duy nhất:

```dotenv
APP_IMAGE=e2e-rehearsal:v1
```

Preflight:

```bash
docker compose --env-file lab.env -p e2e-dr14 config --quiet
docker compose --env-file lab.env -p e2e-dr14 config --images
docker image inspect e2e-rehearsal:v1 --format '{{.Id}}'
```

Mục tiêu của thao tác này là **chọn lại artifact v1 đã build trước**, không sửa database, không xóa volume, không chạy `docker image rm`.

### 11.3. Recreate API theo spec v1 và kiểm chứng

```bash
docker compose --env-file lab.env -p e2e-dr14 \
  up -d --no-build --pull never --wait --wait-timeout 90 api

curl --noproxy '*' --fail --silent \
  http://127.0.0.1:18087/version

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops schema

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops list

CID="$(docker compose --env-file lab.env -p e2e-dr14 ps -q api)"
docker inspect --format '{{.Image}}' "$CID"
docker image inspect e2e-rehearsal:v1 --format '{{.Id}}'
```

Kỳ vọng:

- API trả `"release":"v1"`; container đang tham chiếu image ID v1.
- `ops schema` vẫn trả `schema=2 count=2`. **Database schema không tự trở về 1.**
- `ops list` ở v1 vẫn thấy `alpha` và `beta`; nó không in `note` vì code v1 cố tình chỉ query `id/name`.
- Tất cả rows vẫn nằm trong `app-data` volume. Rollback chỉ đổi **runtime image**, không khôi phục snapshot B0.

### 11.4. Vì sao rollback image nhanh mà vẫn nguy hiểm?

Trong lab, SQL `ADD COLUMN note ... DEFAULT ''` không xóa hay đổi cột `name`, nên code cũ hoạt động. Với hệ thống thật, các dạng thay đổi sau có thể phá rollback:

1. Đổi tên hoặc xóa cột mà release cũ vẫn truy vấn.
2. Ghi dữ liệu theo enum/format mới mà release cũ không parse được.
3. Mã hóa/serialization payload bằng thuật toán hoặc key version mà release cũ không hỗ trợ.
4. Đổi quy tắc khóa/unique constraints làm code cũ không thể ghi.
5. Triển khai job migration làm thay đổi hàng triệu rows và không có cách reverse an toàn.
6. Update một service trong kiến trúc nhiều service nhưng không đảm bảo contract compatibility với các service khác.

**Tuyên bố “rollback thành công” phải có cả image identity, app health, API smoke và kiểm chứng dữ liệu.** Chỉ thấy container `running` không đủ.

## 12. Điểm T6: tạo snapshot B1 trước khi diễn tập phục hồi dữ liệu

B0 chụp **trước migration**, chỉ có schema 1 và `alpha`. Để phục hồi một trạng thái tốt **sau update và rollback**, cần snapshot mới B1.

### 12.1. Tạo snapshot B1 từ schema 2 với hai items

```bash
docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops \
  backup /backup/good-after-rollback.sqlite3

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops \
  check-backup /backup/good-after-rollback.sqlite3

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops list
```

Kỳ vọng:

```text
BACKUP_CHECK integrity=ok schema=2 count=2
BACKUP_OK path=/backup/good-after-rollback.sqlite3
BACKUP_CHECK integrity=ok schema=2 count=2
```

Nên ghi **cả danh sách items theo dữ liệu nghiệp vụ** hoặc checksum báo cáo đã lọc thông tin nhạy cảm, không chỉ row count. Hai cơ sở dữ liệu khác nội dung vẫn có thể cùng số rows. Trong bài lab, expected set là `{alpha, beta}`.

### 12.2. Hai recovery points không tương đương

| Snapshot | Thời điểm | Schema | Dữ liệu | Hệ quả nếu restore |
| --- | --- | --- | --- | --- |
| **B0** | Trước migration | 1 | `alpha` | Mất beta, quay về schema 1; v2 app sẽ **không healthy** nếu chưa migrate |
| **B1** | Sau rollback code | 2 | `alpha, beta` | Giữ schema 2; mất mọi writes sau B1 |

Trong production, việc chọn recovery point phải dựa trên sự cố cụ thể, dữ liệu cần cứu, replica/log continuity và mục tiêu RPO, không chỉ chọn bản backup “mới nhất” theo tên file.

## 13. Điểm T7: tạo sự cố dữ liệu giả lập có guard

**Chỉ thực hiện nếu các bước 7–12 đạt kỳ vọng trên project sạch e2e-dr14.** Không dùng command này với bất kỳ service, volume hoặc database khác. Chúng ta chỉ xóa một record giả `alpha`, sau đó tạo một record giả `gamma` để thấy rõ chênh lệch giữa **DB hiện tại** và **B1**.

### 13.1. Mô phỏng xóa nhầm alpha (id=1)

```bash
# Cờ xác nhận được truyền riêng cho one-off ops, không bật cho API.
docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never \
  -e LAB_DELETE_ALLOWED=YES \
  ops delete-demo 1

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops list
```

Kỳ vọng `DELETE_DEMO_OK rows=1` và danh sách chỉ còn `beta`. Nếu `rows=0`, **dừng điều tra**; có thể bạn đang ở sai project/volume hoặc dữ liệu trước đó đã khác kỳ vọng. Không thử xóa nhiều IDs khác cho đến khi hiểu nguyên nhân.

**Guard không phải authorization:** Bất kỳ người nào có quyền Docker/Compose và sửa env đều có thể đặt `LAB_DELETE_ALLOWED=YES`. Quyền Docker daemon vốn là quyền rộng; hệ thống thật cần RBAC, approval, auditing và quyền cơ sở dữ liệu tối thiểu.

### 13.2. Thêm gamma **sau** thời điểm B1

```bash
docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops add gamma

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops list

curl --noproxy '*' --fail --silent \
  http://127.0.0.1:18087/health
```

Kỳ vọng DB hiện tại có `beta` và `gamma`, nhưng B1 vẫn chỉ có `alpha` và `beta`. Health endpoint vẫn có thể trả 200 vì SQLite hoạt động: **ứng dụng khỏe về kỹ thuật không đồng nghĩa dữ liệu nghiệp vụ đúng**.

### 13.3. Phân biệt loại sự cố trước khi quyết định phục hồi

| Loại lỗi | Có nên rollback image? | Có cần restore dữ liệu? |
| --- | --- | --- |
| Chỉ release v2 trả lỗi, data chưa bị đổi | Có thể, nếu v1 tương thích schema | Thường **không** |
| Một record bị xóa nhầm | Không nhất thiết đổi image | Có thể dùng point-in-time recovery/khôi phục chọn lọc |
| Schema migration phá hỏng dữ liệu | Rollback image một mình không đủ | Cần đánh giá restore và replay |
| Named volume bị gắn nhầm path | Sửa config/mount trước | Chưa chắc data mất; phải inventory |
| Host disk mất hoàn toàn | Rollback image trên host cũ không giải quyết | Cần **backup ngoài failure domain** và môi trường thay thế |

Trong lab, chúng ta chọn **restore toàn bộ snapshot B1** vì dữ liệu đều giả và không có writes khác cần giữ. Với production, có thể phải khôi phục **chọn lọc** bản ghi bằng transaction logs hoặc recovery database riêng để không mất các giao dịch hợp lệ xuất hiện sau backup.

## 14. Điểm T8: dừng writer, restore B1 và kiểm chứng RPO

Đây là bước có tác động dữ liệu lớn nhất. Hãy đọc kỹ trước khi chạy: **restore B1 sẽ ghi đè DB hiện tại**, khiến `alpha` trở lại nhưng `gamma` bị mất, vì gamma được tạo **sau** B1. Đó là hành vi có chủ đích để minh họa recovery point; không phải “lỗi restore”.

### 14.1. Chốt phạm vi và dừng API trước restore

```bash
# Xác nhận chỉ có service app của lab, không phải project production.
docker context show
docker compose --env-file lab.env -p e2e-dr14 ps -a
docker volume ls --filter label=com.docker.compose.project=e2e-dr14

# Tạm dừng application writer; không xóa container hoặc named volumes.
docker compose --env-file lab.env -p e2e-dr14 stop api

docker compose --env-file lab.env -p e2e-dr14 ps -a
```

Kỳ vọng service `api` ở trạng thái stopped/exited. Không còn ops one-off nào đang chạy; mỗi lệnh `run --rm` trước đó đã kết thúc. **Phải xác nhận không còn process khác ghi cùng database** trước khi restore; việc chỉ stop một API không đủ trong kiến trúc nhiều replicas, workers hoặc jobs.

### 14.2. Verify snapshot một lần nữa **trước khi ghi đè**

```bash
docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops \
  check-backup /backup/good-after-rollback.sqlite3
```

Kỳ vọng `integrity=ok schema=2 count=2`. Nếu snapshot không tồn tại, integrity fail hoặc row count/schema không đúng, **NO-GO**; không thử restore một file bất kỳ để “cho command chạy được”.

### 14.3. Phục hồi DB từ B1 bằng one-off ops

```bash
# CHỈ trên project disposable e2e-dr14, API writer đã stop.
docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never \
  -e LAB_RESTORE_ALLOWED=YES \
  ops restore /backup/good-after-rollback.sqlite3

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops schema

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops list
```

Kỳ vọng:

```text
BACKUP_CHECK integrity=ok schema=2 count=2
RESTORE_OK snapshot=/backup/good-after-rollback.sqlite3
schema=2 count=2
```

Danh sách sau restore phải có `alpha` và `beta`, **không có gamma**. Nếu `list` chỉ trả đúng count mà name sai, bài tập **chưa đạt**; cần so tập tên/ID và schema ở cùng recovery point.

**Cách restore trong code:** SQLite `Connection.backup(target)` chép nội dung logical database từ connection của snapshot sang connection database đích. Dữ liệu đích hiện tại bị thay bởi snapshot; nó **không merge** rows từ B1 vào DB hiện có. Vì thế nhất thiết phải dừng writers và chọn đúng recovery point.

### 14.4. Start API v1 trở lại và xác minh end-to-end

```bash
docker compose --env-file lab.env -p e2e-dr14 \
  up -d --no-build --pull never --wait --wait-timeout 90 api

curl --noproxy '*' --fail --silent \
  http://127.0.0.1:18087/health

curl --noproxy '*' --fail --silent \
  http://127.0.0.1:18087/version

docker compose --env-file lab.env -p e2e-dr14 \
  run --rm -T --no-deps --pull never ops list
```

Kết quả hoàn thành:

- API chạy `v1`, health trả `ok=true`.
- Schema vẫn là 2, không bị rollback xuống 1.
- Item `alpha` trở lại, `beta` còn, `gamma` (sinh sau B1) không còn.
- Container có thể được start lại hoặc được Compose reconcile theo model, nhưng dữ liệu được phục hồi là **của named volume**, không phải file có sẵn trong image.

### 14.5. Không nhầm “backup tốt” với “hệ thống phục hồi tốt”

`PRAGMA integrity_check` xác minh cấu trúc SQLite ở mức nhất định; nó không chứng minh mọi nghiệp vụ và liên kết dữ liệu liên dịch vụ đều chính xác. Sau restore production còn cần:

1. Xác minh schema/app version compatibility.
2. Kiểm tra các giao dịch/records quan trọng, constraint/business invariants.
3. Đối chiếu external systems: payment gateway, message queue, object storage và event IDs.
4. Xác định giao dịch nào sau recovery point cần replay hoặc reconciliation thủ công.
5. Kiểm tra quyền, audit log, monitoring và health/SLO trong thời gian theo dõi.

**Nếu không có rollback/backup tested procedure, dừng rollout trước khi tạo thêm trạng thái dữ liệu khó phục hồi.**

## 15. RPO, RTO và lựa chọn recovery point

**RPO (Recovery Point Objective)** là mức độ mất dữ liệu theo thời gian mà tổ chức chấp nhận: nếu backup gần nhất cách hiện tại 15 phút và restore từ đó, có thể mất các writes trong khoảng ấy. **RTO (Recovery Time Objective)** là mục tiêu thời gian tối đa để khôi phục chức năng dịch vụ sau sự cố, tính theo tiêu chuẩn đã thỏa thuận.

| Chỉ số | Trong bài lab | Ý nghĩa ở production |
| --- | --- | --- |
| **RPO quan sát** | Gamma được tạo sau B1 và không còn sau restore | Xác định khoảng writes không có trong snapshot; cần replay nếu không chấp nhận mất |
| **RTO quan sát** | Thời gian từ khi phát hiện sự cố T7 tới khi T8 verify xong | Đo thực tế stop/restore/start/check, không tự suy từ “backup nhỏ” |
| **Recovery point** | File `good-after-rollback.sqlite3` đã verify | Phải có timestamp, schema version, checksum, owner, retention |
| **Recovery fidelity** | Integrity ok và items alpha/beta đúng | Test business invariants, cross-system consistency |
| **Failure domain** | Hai named volumes trên một Engine | Cần offsite/immutable backup nếu muốn chống mất host/ransomware |

### 15.1. RPO/RTO phải được đo chứ không phải tuyên bố suông

Giả sử một hệ thống thật cam kết RPO 5 phút và RTO 30 phút. Một pipeline backup mỗi ngày và chưa thử restore rõ ràng **không có bằng chứng** đáp ứng mục tiêu ấy. Cần xác định backup frequency/replication, thời gian tải restore artifact, restore database, migration/validation, DNS/traffic cutover và verification.

Trong lab, có thể tự ghi các mốc thời gian bằng `date -u` trước khi mô phỏng sự cố, trước restore và sau smoke test. **Không biến thời gian giả định trong bài thành số đo thực nghiệm.**

### 15.2. Vì sao rollback nhanh chưa chắc cải thiện RTO?

Nếu lỗi chỉ nằm ở image v2, quay về v1 có thể đủ nhanh. Nhưng nếu v2 đã ghi dữ liệu schema mới không tương thích hoặc xóa sai hàng triệu rows, một thao tác `docker compose up` không xử lý được data corruption. Phải tính cả thời gian restore/replay và kiểm tra nghiệp vụ, có thể vượt RTO dù container đã `healthy`.

### 15.3. Một snapshot không phải chiến lược lưu trữ dài hạn

Snapshot B0/B1 của lab cùng nằm trên Docker host; nếu ổ đĩa host hỏng, cả database lẫn backup cùng mất. Trong hệ thống thật nên thiết kế:

- Bản backup ngoài failure domain (khác host/zone/account phù hợp threat model).
- Encryption at rest/in transit, access control và rotation.
- Retention theo chính sách, immutable/WORM khi thích hợp.
- Chống xóa nhầm: tài khoản backup riêng, quyền không sửa/xóa bản cũ dễ dàng.
- Định kỳ restore test trong môi trường cô lập, kiểm tra checksum/integrity/business invariants.
- Khả năng point-in-time recovery bằng transaction logs/WAL/binlogs nếu yêu cầu RPO nhỏ.
- Chứng cứ automation khi backup fail và cảnh báo backup age vượt ngưỡng.

## 16. Khi diễn tập không theo dự kiến: playbook theo bằng chứng

**Đừng cố chạy tiếp đủ các bước cho xong bảng.** Một trạng thái sai ở T1/T2 có thể khiến T7/T8 xóa hoặc ghi đè dữ liệu **khác với dữ liệu giả dự định**. Khi gặp điều bất thường, xác nhận **Docker context, Compose project, image ID, volume mount, schema, backup integrity và service health** theo thứ tự ít tác động.

| Triệu chứng | Nguyên nhân cần kiểm tra | Bước an toàn tiếp theo |
| --- | --- | --- |
| `config -q` fail | Thiếu `APP_IMAGE`, lỗi YAML hoặc thiếu file lab.env | Kiểm tra interpolation, file path; chưa chạy `up` |
| Image `e2e-rehearsal:v2` chưa có | Chưa build hoặc build fail | `docker image inspect` và build log; không tự pull tag từ nguồn khác |
| Image ID v1/v2 giống nhau ngoài dự kiến | APP_RELEASE không đi vào output hoặc build dùng sai Dockerfile/context | Đọc `/app/version.txt` bằng one-off, build args |
| API `unhealthy` sau khi đổi v2 | Chưa migrate schema hoặc DB không truy cập được | `ops schema`, logs, volume permissions; không xóa data |
| `PermissionError` khi tạo DB | Local volume ownership/driver không cho UID 10001 ghi | Inspect owner/mount và quy trình init được duyệt |
| `database is locked` | Có writer khác, transaction đang mở hoặc restore sai thời điểm | Xác định process/connections, dừng writer trước restore |
| `BACKUP_CHECK` integrity fail | Snapshot hỏng/không nhất quán/file không đúng | NO-GO, tạo bản backup mới sau khi điều tra |
| `FileExistsError` khi backup | Tên snapshot đã tồn tại | Dùng **tên recovery point mới**, không overwrite bản cũ |
| `BACKUP_OK` nhưng count sai | Trỏ nhầm volume/project hoặc dữ liệu đầu vào khác | Kiểm tra release/project/ops image và item list |
| `delete-demo rows=0` | Sai item ID, data chưa như mô tả hoặc project sai | Dừng T7; không thử xóa hàng loạt |
| `ops restore` từ chối | Thiếu explicit guard hoặc snapshot không tồn tại | Xác minh API đã stop và path/snapshot, rồi mới xác nhận |
| Restore xong gamma vẫn còn | Lệnh không restore đúng database/volume hoặc snapshot không phải B1 | Đối chiếu mount/backup contents và `ops list` |
| Restore xong schema về 1 | Đã dùng B0 thay vì B1 | Chọn đúng recovery point; nếu định dùng v2 cần migrate |
| Rollback v1 nhưng API SQL lỗi | Migration thực tế không tương thích code cũ | Dừng rollback, dùng compatibility/fix hoặc data recovery plan |
| `up --wait` PASS nhưng HTTP business fail | Healthcheck không phản ánh logic giao dịch | Smoke nghiệp vụ và log/metric; không tuyên bố GO |
| `docker compose restart api` vẫn là version cũ | Restart không recreate từ image/config mới | `compose up` theo config đã review |
| App volume đúng nhưng API khác dữ liệu | Container khác/replica khác, mount source khác hoặc DB ref sai | `docker inspect .Mounts`, project and container identity |
| Host port 18087 đang bận | Service khác đã publish port | Chọn port lab khác đã được kiểm tra; không stop dịch vụ người khác |
| Restore “thành công” nhưng records mới mất | Đã restore từ một recovery point cũ | Đúng semantics snapshot; đánh giá RPO/replay thay vì ghi đè tiếp |

### 16.1. Chuỗi lệnh chẩn đoán đọc-only

```bash
docker context show
docker compose --env-file lab.env -p e2e-dr14 config --images
docker compose --env-file lab.env -p e2e-dr14 ps -a
docker compose --env-file lab.env -p e2e-dr14 logs --tail 80 api
docker volume ls --filter label=com.docker.compose.project=e2e-dr14

# Không in raw environment secrets từ inspect trên hệ thống thật.
CID="$(docker compose --env-file lab.env -p e2e-dr14 ps -q api)"
docker inspect --format '{{.Image}}' "$CID"
docker inspect --format '{{json .Mounts}}' "$CID"
```

**Lưu ý:** `docker inspect` khi `CID` rỗng sẽ trả lỗi; đó là dấu hiệu service chưa có container, không phải lý do tạo một container mới ngẫu nhiên. Khi API bị stop, `ps -q` có thể không liệt kê theo cách bạn kỳ vọng; dùng `docker compose ps -a` và ID còn tồn tại nếu cần.

### 16.2. Cây quyết định khi update thất bại

```mermaid
flowchart TD
    A["Sau update v2: health FAIL"] --> B["Kiểm tra context, project,<br/>container image ID"]
    B --> C{"Đã thực sự chạy v2?"}
    C -->|"Không"| D["Kiểm tra lab.env, Compose config,<br/>recreate đúng artifact"]
    C -->|"Có"| E["Xem logs + health + schema"]
    E --> F{"Schema 2 tồn tại?"}
    F -->|"Không"| G["NO-GO: dừng rollout,<br/>kiểm tra backup & migration plan"]
    F -->|"Có"| H{"Volume permissions/DB OK?"}
    H -->|"Không"| I["Sửa owner/storage theo runbook,<br/>giữ data + backup"]
    H -->|"Có"| J["Điều tra code/HTTP/resource<br/>và rollback compatibility"]
    D --> K["Verify health + data"]
    G --> K
    I --> K
    J --> K
```

Không tự động thực thi migration nhiều lần hay restore B0 sau mỗi lần `up` fail. Restore có thể gây mất các writes mới và thay schema; đó là một **quyết định về dữ liệu**, không phải một lệnh restart thường ngày.

## 17. Biến bài lab thành release runbook cho môi trường thật

Mẫu lab cố ý nhỏ và chỉ có một API instance. Khi triển khai thật, cần bổ sung các bước kiểm soát:

### 17.1. Trước deployment

1. **Freeze artifact identity:** Git commit, build job, image repository@digest, platform, test results và scan/provenance/signing policy.
2. **Freeze config identity:** Compose/Swarm manifests, `-f` files, env sources, secrets versions, port/volume/network/resources diff và owner.
3. **Review migration:** additive hay breaking, thời điểm expand/contract, background backfill, concurrency/locks, query performance.
4. **Backup and restore readiness:** Recovery point/retention, checksum, backup age, offsite copy, restore test và data privacy.
5. **Capacity and availability:** healthcheck, grace period, canary/blue-green capacity, load balancer draining, database failover.
6. **GO/NO-GO:** approval theo risk, rollback digest/config, monitoring dashboard và đầu mối incident.

### 17.2. Trong deployment

```mermaid
flowchart TD
    ART["Release: image digest + config revision"] --> PRE["Preflight and backups"]
    PRE --> MIG["Expand schema (compatible)"]
    MIG --> SMOKE1["Verify old app still works"]
    SMOKE1 --> CAN["Deploy new image to canary / controlled scope"]
    CAN --> SMOKE2["Health + business smoke + monitoring"]
    SMOKE2 --> DEC{"SLO/data invariants PASS?"}
    DEC -->|"Có"| ROLL["Expand rollout gradually"]
    DEC -->|"Không"| BACK["Pause; rollback image/config<br/>or data restore only if approved"]
    ROLL --> POST["Verify actual digest, data and traffic"]
    POST --> AUDIT["Release record; contract schema later"]
```

Compose single-host `up` **không tự cung cấp** canary traffic splitting hay zero-downtime rolling update. Trong production cần reverse proxy/blue-green topology hoặc orchestrator hỗ trợ rolling updates với health gates, connection draining và đủ capacity. **Swarm `docker service rollback`** có thể quay về service spec trước đó nhưng vẫn **không đảo DB changes**; Kubernetes có semantics riêng, không áp dụng nguyên xi CLI Compose.

### 17.3. Khi rollback

- Xác minh **previous artifact digest** vẫn còn truy xuất được.
- Đọc **DB schema/data format hiện tại** và bảng compatibility giữa code cũ/mới.
- Chọn rollback image/config nếu data vẫn đúng, tránh restore database không cần thiết.
- Giám sát traffic/errors; kiểm tra sessions, queues, asynchronous jobs và version skew giữa replicas.
- Không phá schema cũ ngay sau release mới: giữ **rollback window** thực tế.
- Đặt event marker/audit trong release record để không tự động redeploy lại artifact lỗi.

### 17.4. Khi restore dữ liệu

- Dừng hoặc cô lập mọi writers: API, workers, scheduled jobs, stream processors, replication writers.
- Tìm recovery point **trước** sự cố, xác minh checksum/integrity/source identity.
- Nếu có giao dịch hợp lệ sau snapshot, đánh giá PITR/WAL/binlog/replay hoặc khôi phục chọn lọc trước khi overwrite.
- Chạy restore trong **môi trường cô lập** nếu cần kiểm tra lại trước khi cutover; không trực tiếp ghi lên production DB khi chưa review.
- Giữ dữ liệu bị hỏng và logs theo yêu cầu forensic/compliance nếu có.
- Xác minh schemas, row counts, business invariants, external consistency và restart services theo dependency order.
- Ghi RPO/RTO **đã đo được**, các transactions phải reconcile và audit approval.

### 17.5. Bí mật và quyền quản trị

Trong lab, `ops` có quyền đọc/ghi đồng thời app volume và backup volume. Đó là **quyền cao hơn app runtime**, chỉ phù hợp với công cụ quản trị dùng có chủ đích. Môi trường thật phải:

| Tài sản | Quyền tối thiểu khuyến nghị |
| --- | --- |
| API runtime | Chỉ dữ liệu cần phục vụ; không mount backup repository |
| Backup job | Read DB + write backup target, không tùy ý xóa bản cũ |
| Restore job | Quyền đặc biệt, approval/two-person rule khi cần, audit và target isolation |
| Registry | CI test read-only; release job mới có quyền push/promote |
| Docker daemon | Không cấp rootful socket cho untrusted code hoặc PR |
| Snapshot store | Encryption, retention, immutable copy và quyền truy xuất giới hạn |
| CI logs | Không in plaintext secrets, DB credentials, customer records |

**Build/test code có thể thực thi tùy ý**; không trao production secrets cho PR chưa được tin cậy. Docker rootless/non-root và read-only rootfs giúp giảm rủi ro, nhưng **không biến Docker container thành sandbox hoàn toàn chống mã độc**.

## 18. Thu thập bằng chứng, dọn lab và quản lý bản backup

### 18.1. Phiếu kết quả theo từng điểm

| Mốc | Evidence tối thiểu cần giữ | Điều phải kết luận |
| --- | --- | --- |
| T0 | Image IDs v1/v2, version file, Compose config | Hai artifact khác nhau và đúng target |
| T1 | Container ID/image ID v1, schema1, alpha | v1 hoạt động trên named data volume |
| T2 | B0 integrity=ok, schema1/count1 | Có snapshot trước migration |
| T3 | Schema2, HTTP release vẫn v1 | Migration additive chạy trước code update |
| T4 | Container/image ID v2, schema2, alpha+beta | Update app không xóa data |
| T5 | Container/image ID v1, schema **vẫn 2**, alpha+beta | Rollback app không rollback schema |
| T6 | B1 integrity=ok, schema2/count2 | Có recovery point tốt sau update |
| T7 | beta+gamma, alpha vắng; B1 vẫn alpha+beta | Sự cố dữ liệu giả lập sau snapshot |
| T8 | RESTORE_OK, schema2, alpha+beta; gamma vắng | Restore đưa DB về recovery point B1 |
| Cleanup | Project containers/network dỡ đúng owner; volumes giữ hoặc xóa có chủ đích | Không mất dữ liệu ngoài phạm vi |

Không lưu full DB dumps/raw secrets vào public report. Với bài lab chỉ có tên alpha/beta/gamma nên có thể lưu output JSON như bằng chứng; với dự án thật phải ẩn danh/redact và tuân thủ data retention.

### 18.2. Kiểm tra tài nguyên trước khi dọn

```bash
docker compose --env-file lab.env -p e2e-dr14 ps -a
docker volume ls --filter label=com.docker.compose.project=e2e-dr14
docker image ls e2e-rehearsal

# Xem cấu hình mounts của API trên Docker Engine nếu container còn tồn tại.
CID="$(docker compose --env-file lab.env -p e2e-dr14 ps -q api)"
docker inspect --format '{{json .Mounts}}' "$CID"
```

Phải ghi nhận **volume nào chứa DB** và **volume nào chứa B0/B1**. Trong lab, volumes có thể là `e2e-dr14_app-data` và `e2e-dr14_backup-data`; tên thực tế được xác nhận bằng Docker CLI, không suy từ tên folder rồi xóa.

### 18.3. Dỡ service mà không xóa named volumes

```bash
# Chỉ tác động project lab e2e-dr14 đã xác minh owner.
docker compose --env-file lab.env -p e2e-dr14 down

# Volumes vẫn được giữ theo semantics của down mặc định.
docker volume ls --filter label=com.docker.compose.project=e2e-dr14
```

`docker compose down` mặc định dừng/xóa project containers và networks, **không xóa named volumes**. Đây là lựa chọn phù hợp nếu người học muốn giữ database/backup để kiểm tra lần sau. **Không chạy `down -v`** theo thói quen: nó có thể xóa cả app-data và backup-data.

### 18.4. Chỉ xóa volumes khi muốn hủy toàn bộ dữ liệu lab

Nếu và **chỉ nếu** người học sở hữu project lab, đã ghi nhận kết quả, B0/B1 không còn cần thiết và Docker Engine không chứa work thật trong hai volumes:

```text
# THAO TÁC PHÁ HỦY: chỉ tham khảo sau khi xác minh owner/retention.
docker volume rm e2e-dr14_app-data
docker volume rm e2e-dr14_backup-data

# Sau đó, nếu hai image chỉ phục vụ bài lab và không có container tham chiếu:
docker image rm e2e-rehearsal:v1 e2e-rehearsal:v2
```

**Không tự động hóa việc xóa database + cả backup bằng một câu lệnh chung cho dự án thật.** Trong production, xóa backup phải đi qua retention policy và quyền riêng, không phụ thuộc vào lifecycle ứng dụng.

### 18.5. Tại sao container đã xóa không đồng nghĩa mất database?

Writable layer được tạo riêng cho mỗi container và biến mất khi container bị remove. Nhưng trong lab, `/data/items.sqlite3` nằm trên named volume, nên khi Compose recreate API container từ v1/v2, dữ liệu vẫn được mount trở lại. `/backup/*.sqlite3` nằm trên **named volume khác**, không nằm trong image, không đi theo `docker image save` và không được `docker commit` đóng gói.

Lưu ý hệ quả: nếu bạn **vô ý sử dụng Compose project name khác**, Docker có thể tạo một **volume mới rỗng** cùng key `app-data` dưới project khác; ứng dụng trông như “mất dữ liệu” dù volume cũ có thể vẫn tồn tại. Trước khi restore/xóa, kiểm tra **tên volume thực tế và owner**.

## 19. Bài tập thực hành và tình huống tự đánh giá

### 19.1. Thực hành trên Docker Engine lab riêng

1. Tạo bốn file `Dockerfile`, `app.py`, `compose.yaml`, `lab.env`. Trước khi chạy, vẽ nơi đặt code, active DB và backups; giải thích tại sao backup volume không nên được mount cho API runtime.
2. Build v1/v2 và dùng `docker image inspect` + `docker run --entrypoint cat` để chứng minh hai image có version file khác nhau.
3. Dùng `docker compose config -q/--images` xác nhận model v1; tạo schema1 và alpha qua one-off ops, sau đó `up --wait`.
4. Chụp image ID/container ID, đọc `/health`, `/version` và danh sách items. Vì sao một HTTP health response không đủ để chứng minh không mất dữ liệu?
5. Tạo B0 bằng SQLite Backup API, chạy `check-backup` và ghi recovery point schema1/count1. Giải thích tại sao backup file tồn tại chưa đủ.
6. Đổi `lab.env` sang v2 **nhưng chưa up**, đối chiếu desired image và container image đang chạy. Tại sao thay config file chưa đổi container?
7. Chạy additive `migrate-v2`. Giải thích vì sao v1 có thể tiếp tục chạy trên schema2 và vì sao tính này cần được kiểm thử trước production rollout.
8. Update API sang v2, thêm beta kèm note. Chứng minh alpha vẫn còn và container image ID đúng v2.
9. Rollback bằng chọn lại image v1 và `compose up`; chứng minh schema còn 2 và beta vẫn tồn tại dù v1 không in note.
10. Tạo B1 sau rollback. Xác minh B0/B1 có schema/count khác nhau; giải thích vì sao chọn sai recovery point sẽ làm mất dữ liệu.
11. **Chỉ trên lab sạch:** dùng guard `LAB_DELETE_ALLOWED=YES` xóa alpha, thêm gamma. So sánh DB hiện tại với B1.
12. Stop API, verify B1, dùng guard `LAB_RESTORE_ALLOWED=YES` restore B1, start API và chứng minh alpha/beta còn, gamma mất.
13. Ghi thực tế thời điểm bắt đầu và kết thúc restore; phân biệt **thời gian restore** với **RTO tính từ lúc phát hiện sự cố**.
14. Dùng `docker volume ls/inspect` phân biệt actual data volume và backup volume; giải thích vì sao `docker compose down` không tự xóa hai volumes.
15. Tạo một bảng risk review cho tình huống vô ý chạy `docker compose down -v`: mất data/backup gì, có thể phục hồi bằng cách nào nếu đã có offsite copy?
16. Thiết kế một pipeline CI/CD gắn source commit, image digest, config revision, migration/backups và rollback approval vào một release record.
17. Viết kế hoạch nâng cấp ứng dụng **hai replicas** dùng PostgreSQL: cách ngăn double-write/migration race, canary, compatibility window và rollback.
18. So sánh backup bằng SQLite `Connection.backup()` với việc copy trực tiếp file database đang hoạt động; giải thích cơ chế snapshot nhất quán.
19. Trên giấy, lập kế hoạch khôi phục dữ liệu khi bản backup B1 thiếu một giao dịch thanh toán có thật xảy ra sau đó. Nêu vì sao restore toàn DB có thể tạo thêm lỗi nghiệp vụ.
20. Dọn đúng project lab, phân biệt `down` giữ volume với thao tác xóa volume cụ thể sau khi đã xác nhận ownership.

### 19.2. Câu hỏi suy luận

1. Update code/container khác update database schema ở điểm nào?
2. Khi chạy `docker compose up`, vì sao container ID có thể thay nhưng dữ liệu named volume vẫn giữ?
3. Vì sao `docker compose restart api` không triển khai image mới nếu `lab.env` đã đổi?
4. Khi nào việc dùng mutable image tag thay cho registry digest khiến rollback không tái lập được?
5. Image ID và registry manifest/index digest khác nhau như thế nào?
6. Vì sao cần backup **trước** schema migration kể cả khi migration chỉ thêm cột?
7. Migration `ADD COLUMN note NOT NULL DEFAULT ''` tương thích với code v1 đọc `id/name` vì sao?
8. Nếu migration xóa cột `name`, image v1 có thể rollback thành công không?
9. Code v1 sau rollback vẫn thấy schema 2, điều đó là lỗi hay là kết quả chủ đích?
10. Tại sao API health=200 sau khi alpha bị xóa không chứng minh dữ liệu chính xác?
11. Snapshot B0 và B1 khác nhau ở thời điểm/schema/items ra sao?
12. `sqlite3.Connection.backup()` giúp tránh rủi ro nào khi nguồn DB đang sử dụng?
13. Vì sao `PRAGMA integrity_check` PASS chưa chứng minh mọi business records chính xác?
14. Tại sao restore B1 khiến gamma biến mất dù gamma là một insert hợp lệ?
15. RPO khác RTO ở mục tiêu đo lường nào?
16. Nếu cả app-data và backup-data nằm cùng Docker host, có thể tuyên bố chịu được mất host không?
17. Vì sao phải dừng mọi writers trước restore vào active database?
18. Trong Compose, `run --rm --no-deps ops` khác `exec api` ở lifecycle và quyền mounts ra sao?
19. Khi Compose project name đổi, vì sao có thể xuất hiện một volume rỗng khiến app tưởng đã mất DB?
20. Vì sao không cho runtime API access trực tiếp vào backup volume hoặc production signing credentials?
21. Nếu rollback code nhanh nhưng DB migration không tương thích ngược, có thể tuyên bố RTO đã đạt chưa?
22. Việc `docker compose down -v` có thể làm mất những đối tượng nào của bài lab?
23. Nếu backup B1 thiếu giao dịch xảy ra sau B1, những chiến lược PITR/replay/restore chọn lọc có ưu điểm nào?
24. Vì sao cần kiểm thử restore định kỳ dù backup jobs luôn trả exit code 0?

### 19.3. Bài toán quyết định GO/NO-GO

**Tình huống:** Một release v3 có image digest mới, migrations đổi tên cột `name`, CI unit tests PASS nhưng chưa chạy integration tests, chưa có backup bên ngoài Docker host, chưa xác định rollback schema. Người vận hành đề xuất triển khai ngay và “nếu lỗi thì đổi tag về v2”.

Hãy lập biên bản GO/NO-GO và nêu ít nhất năm điều kiện phải bổ sung. Một phương án đúng phải nhận ra:

- **NO-GO** cho tới khi có test với schema/data thật được mô phỏng.
- Migration rename/breaking cần compatibility strategy, không giả định image rollback sẽ sửa DB.
- Cần backup verified **và restore rehearsal** ở failure domain khác.
- Cần artifact digest, configuration revision và rollback image còn truy xuất được.
- Cần application smoke/health, monitoring, approval, write-traffic plan và data reconciliation.

Không có đáp án đúng kiểu “chỉ cần chờ Docker container healthy”. Khả năng phục hồi là bài toán **artifact + application + data + operational control**.

## 20. Tổng kết và tài liệu tham khảo

### 20.1. Bảng kết luận

| Nguyên tắc | Bằng chứng trong lab |
| --- | --- |
| **Update khác migration** | Đổi APP_IMAGE sang v2 là một hành động; `migrate-v2` là hành động khác |
| **Container khác volume** | Container ID đổi khi recreate, database vẫn tồn tại ở app-data |
| **Rollback code không rollback DB** | v1 chạy lại trong khi schema vẫn 2, alpha/beta còn |
| **Backup phải verify** | B0/B1 trả `integrity=ok` và đúng schema/row count |
| **Restore khác rollback** | Sau thao tác xóa, B1 khôi phục alpha nhưng loại gamma |
| **Recovery point có giới hạn** | Writes sau B1 không có trong snapshot, trừ khi có replay/PITR |
| **Health không đủ** | API vẫn healthy khi item alpha đã bị xóa nhầm |
| **RPO/RTO phải đo** | Ghi mốc sự cố, snapshot và thời gian service phục hồi thực tế |
| **Backup cùng host chưa đủ DR** | app-data/backup-data cùng Docker Engine là một failure domain |
| **GO/NO-GO cần đa tầng** | Image identity, config, schema, backup/restore, health, approval |
| **Cleanup phải bảo vệ data** | `docker compose down` giữ named volumes; tránh `down -v` |

**Kết luận:** Một diễn tập triển khai Docker đáng tin cậy phải **xác minh đúng artifact trước khi thay**, **mở rộng schema tương thích trước rollout**, **có backup được kiểm chứng**, **đo tình trạng ứng dụng sau update/rollback**, và **thật sự phục hồi dữ liệu từ recovery point trong môi trường cô lập**. Nếu chỉ đổi image thành công nhưng chưa thử khôi phục database, hệ thống vẫn chưa có bằng chứng phục hồi end-to-end.

### 20.2. Tài liệu tham khảo chính thức

- [Docker Docs — Compose up](https://docs.docker.com/reference/cli/docker/compose/up/): cập nhật/recreate services, giữ mounted volumes, `--no-build`, `--pull`, `--wait`.
- [Docker Docs — Compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off containers, `--rm`, `-T`, `--no-deps`, `-e`, `--pull`.
- [Docker Docs — Compose profiles](https://docs.docker.com/compose/how-tos/profiles/): profiled ops/tools services, explicit target qua `run`.
- [Docker Docs — Compose config](https://docs.docker.com/reference/cli/docker/compose/config/): render/validate Compose model, image names và biến nội suy.
- [Docker Docs — Compose down](https://docs.docker.com/reference/cli/docker/compose/down/): sự khác nhau giữa dỡ containers/networks và xóa named volumes với `-v`.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): vòng đời named volume, copy-up khi volume mới được mount vào directory có dữ liệu, quyền lưu trữ.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `ARG`, `COPY`, `RUN`, `USER`, `EXPOSE`, `CMD`.
- [Docker Docs — Image digests](https://docs.docker.com/reference/cli/docker/image/pull/): tag mutable và pin image bằng registry digest.
- [Docker Docs — Docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): kiểm chứng image ID, mounts và trạng thái container đang chạy.
- [Docker Docs — Docker Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/): healthchecks, `service_healthy` và dependencies.
- [Docker Docs — Build provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): truy xuất nguồn build và danh tính artifact.
- [Docker Docs — Swarm services and rolling update](https://docs.docker.com/engine/swarm/services/): orchestration, service update, failure handling và rollback giới hạn ở service spec.
- [Python Docs — sqlite3 Connection.backup](https://docs.python.org/3/library/sqlite3.html#sqlite3.Connection.backup): cơ chế SQLite online backup sang connection đích.
- [SQLite — Online Backup API](https://www.sqlite.org/backup.html): snapshot consistency và cách dùng API khi database nguồn đang hoạt động.
- [SQLite — PRAGMA integrity_check](https://www.sqlite.org/pragma.html#pragma_integrity_check): xác minh cấu trúc database sau backup/restore.
- [SQLite — ALTER TABLE](https://www.sqlite.org/lang_altertable.html): thêm cột, migration tương thích và giới hạn của các thao tác thay schema.
