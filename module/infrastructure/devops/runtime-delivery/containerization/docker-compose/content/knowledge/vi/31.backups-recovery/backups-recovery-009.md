# Diễn tập phục hồi toàn bộ ứng dụng và xác nhận luồng nghiệp vụ

Trong chương **Sao lưu và phục hồi**, một bản backup chỉ thực sự có giá trị khi đội vận hành **đã chứng minh có thể khôi phục một ứng dụng hoạt động được** từ những hiện vật đã giữ. Tải một file dump thành công chưa chắc API đăng nhập database được; container báo `healthy` chưa chắc đơn hàng đọc/ghi đúng; khôi phục named volume chưa chắc file cấu hình, image, secret và phiên bản schema tương thích. Đặc biệt trên **Docker Compose**, dữ liệu bền vững, image và cấu hình có những vòng đời khác nhau. Không có một lệnh `docker compose restore-all` tự khôi phục tất cả.

Bài này hướng dẫn **diễn tập khôi phục toàn bộ ứng dụng** trong bối cảnh module **DEVOPS_DOCKER_COMPOSE**: một stack nhiều container có service, network, volume, biến môi trường, healthcheck, secret và dependency. Mục đích không phải là diễn tập một lần để xem database lên lại, mà là chứng minh bằng **bằng chứng có thể tái hiện** rằng người dùng vẫn hoàn thành được một luồng nghiệp vụ từ đầu đến cuối trên môi trường phục hồi cô lập.

Quy trình được tổ chức thành năm phần:

1. **Định nghĩa điều phải phục hồi:** image và release config, database, volume/file, secret references, network, dịch vụ phụ thuộc và các luồng nghiệp vụ quan trọng.
2. **Xác định RPO/RTO:** chấp nhận mất dữ liệu đến đâu và cần khôi phục trong bao lâu, phân biệt mục tiêu với kết quả đo.
3. **Tạo backup có thể kiểm chứng:** bản dump database nhất quán, image artifact/digest, cấu hình tương thích, manifest, checksum, lưu giữ ngoài host và quyền truy cập secrets.
4. **Khôi phục trên project/host thử nghiệm độc lập:** không ghi đè container/volume của nguồn, không dùng lệnh phá hủy đối với dữ liệu thật.
5. **Chạy phép thử nghiệp vụ:** đọc dữ liệu từ trước backup, tạo giao dịch mới, xác nhận trạng thái, kiểm tra idempotency, lỗi đầu vào, dependency và log; ghi PASS/FAIL kèm RPO/RTO thực đo.

Lab thực hành sử dụng **Python HTTP API + PostgreSQL**. API cung cấp một luồng đơn hàng tối giản: tạo đơn bằng mã yêu cầu, xác nhận đơn, đọc lại đơn đã xác nhận. Ta sẽ sao lưu PostgreSQL bằng `pg_dump -Fc`, giữ image/config và secret reference, tạo một Compose project phục hồi riêng, dùng `pg_restore` để nạp dữ liệu, rồi kiểm tra cả **đơn cũ** lẫn **khả năng xử lý đơn mới**. Những thao tác liên quan file backup và database trong bài **chỉ thực hiện trên lab có thể xóa**; hệ thống thật cần phê duyệt, backup validation và thủ tục dữ liệu riêng.

> **Một lần diễn tập chỉ PASS khi có bằng chứng luồng nghiệp vụ đúng trên môi trường phục hồi.** “Restore command exit 0”, “container running” hoặc “port mở được” là các điều kiện cần, nhưng chưa đủ.

## 1. “Phục hồi toàn bộ ứng dụng” gồm những gì?

Trên một Docker host, Compose tập hợp các resource nhưng **không mặc nhiên sao lưu chúng**. Cần lập inventory theo những thứ cần tái tạo và những thứ phải khôi phục dữ liệu.

| Thành phần | Ví dụ trong stack | Đưa vào kế hoạch phục hồi bằng cách nào? | Điều dễ bỏ sót |
| --- | --- | --- | --- |
| **Image** | API image, PostgreSQL image | Registry digest có retention, hoặc archive image được kiểm chứng | Tag có thể bị ghi đè; image cũ có thể bị prune. |
| **Compose model** | `compose.yaml`, thứ tự `-f`, profiles, project name | Git release commit và bản cấu hình đã render/redact | File override mới có thể giữ port/volume/env khác. |
| **Runtime config** | Endpoint, port, flags, lệnh start, healthcheck | Snapshot config có version, file env không nhạy cảm | Shell env và `--env-file` có precedence. |
| **Secrets** | DB password, TLS key, API token | Secret manager/backup riêng được mã hóa và phân quyền | Mất quyền đọc secret có thể làm API không đăng nhập được. |
| **Database** | PostgreSQL schema và bản ghi đơn hàng | `pg_dump`/`pg_restore`, backup physical/PITR phù hợp | Dump một DB không tự chứa mọi role, extension hoặc dữ liệu ở DB khác. |
| **Volumes/bind mounts** | Uploads, media, các file nghiệp vụ | Backup nhất quán theo loại dữ liệu và lifecycle riêng | `pg_dump` không bao gồm file media ngoài database. |
| **Network/ingress** | Backend network, host port, DNS, TLS/proxy | Recreate từ Compose + host/network runbook | Restore trên host mới có firewall, DNS và routing khác. |
| **Dependencies bên ngoài** | Mail, queue, S3, payment API | Kế hoạch tích hợp và xác nhận độc lập | Side effects ở ngoài Docker không tự rollback. |
| **Observability** | Logs, metrics, alerting, dashboards | Retention/log shipping, khôi phục cấu hình quan sát | Container mới healthy nhưng lỗi nghiệp vụ không được phát hiện. |
| **Chứng cứ kiểm thử** | Order ID, test result, checksums | Manifest/thời điểm/biên bản có kiểm soát | Chỉ ghi “đã khôi phục” mà không có assertion. |

“Khôi phục toàn bộ” **không có nghĩa copy nguyên Docker data root từ host hỏng**. Docker data root chứa nhiều thành phần do Engine quản lý, không phải tất cả đều portable giữa phiên bản runtime/host. Thông thường, cách an toàn hơn là **tái tạo container/network bằng image và cấu hình đúng**, rồi **khôi phục state** bằng phương pháp phù hợp cho database và từng volume.

### Khả năng khôi phục khác độ sẵn sàng

Một ứng dụng có thể tự restart khi process crash nhưng vẫn không có đường phục hồi khi mất host hoặc xóa nhầm volume. Ngược lại, backup đầy đủ chưa chắc đáp ứng thời gian phục hồi. Cần cả **khả năng khôi phục** và **thủ tục đã đo/kiểm tra**.

~~~mermaid
flowchart LR
    S["Source Compose project<br/>API + PostgreSQL"]
    B["Backup set<br/>DB + image + config + secret refs"]
    O["Kho lưu độc lập<br/>mã hóa + phân quyền"]
    R["Restore environment<br/>project/host tách biệt"]
    H["Infra checks<br/>Compose + health + SQL"]
    T["Business tests<br/>read + write + confirm + negative"]
    E["Report<br/>RPO/RTO + PASS/FAIL"]
    S --> B --> O --> R --> H --> T --> E
    S -.->|"Không overwrite nguồn"| R
~~~

## 2. Xác định RPO, RTO và phạm vi trước khi làm lab

### RPO: mất bao nhiêu dữ liệu là chấp nhận được?

**Recovery Point Objective (RPO)** là **mục tiêu độ cũ tối đa của dữ liệu** khi phục hồi, ví dụ RPO 15 phút. Nó không phải lệnh Docker, cũng không đồng nghĩa một file dump cứ tạo cách 15 phút thì sẽ luôn đạt RPO. Phải tính thời điểm snapshot nhất quán, độ trễ upload/replication, khả năng backup lỗi và việc mất cả host/kho lưu.

Ví dụ với một backup được tạo lúc 10:00, sự cố xảy ra 10:12 và chỉ restore backup 10:00: các thay đổi giữa 10:00–10:12 **không có trong snapshot**, trừ khi có WAL/PITR hoặc cơ chế đồng bộ khác. Độ mất dữ liệu ở kịch bản này khoảng 12 phút; nếu RPO đặt 5 phút thì không đạt.

### RTO: cần bao lâu để dịch vụ thực sự phục hồi?

**Recovery Time Objective (RTO)** là thời gian tối đa chấp nhận được để **khôi phục chức năng** sau sự cố. Trong diễn tập, ghi rõ mốc:

- `t0`: thời điểm bắt đầu thực hiện quy trình phục hồi theo kịch bản.
- `t_infra`: thời điểm container/network/DB sẵn sàng.
- `t_business`: thời điểm **luồng nghiệp vụ đã PASS**, không phải chỉ container healthy.

\[
T_{\mathrm{restore,observed}} =
t_{\mathrm{business}} - t_0
\]

Nếu chỉ đo từ lúc `pg_restore` bắt đầu đến lúc nó kết thúc, bạn đã bỏ qua thời gian lấy artifact, nhập secret, tạo môi trường, migrate/verify và chạy test.

### Bảng xác nhận mục tiêu

| Điều kiện | Giá trị minh họa cho lab | Cách chứng minh |
| --- | --- | --- |
| Phạm vi nguồn | Một Compose project API + PostgreSQL | Inventory và Compose model. |
| Mất dữ liệu tối đa | Chỉ dữ liệu sau snapshot lab có thể không phục hồi | Sentinel record trước/sau backup. |
| Mục tiêu RTO | Chọn trước theo năng lực host, ví dụ 15 phút | Ghi `t0`/`t_business` thực đo. |
| Đơn vị kiểm tra | Tạo/xác nhận/đọc đơn hàng | HTTP + truy vấn SQL tương ứng. |
| Isolation | Project `recovery-drill`, host port riêng, volume riêng | `docker compose -p ... ps`/`docker volume ls`. |
| Tác động lên nguồn | Không dừng hay ghi đè volume nguồn trong drill | Kiểm tra project/volume IDs trước và sau. |
| Ranh giới bài lab | Một DB, không có upload file ngoài DB | Nêu rõ cần mở rộng với hệ thống thật. |

**RPO/RTO ví dụ không phải cam kết vận hành.** Giá trị phải được người sở hữu nghiệp vụ phê duyệt theo dữ liệu, mức độ quan trọng và tài nguyên thực tế. Một cuộc diễn tập cần ghi kết quả không đạt, thay vì tự nâng mục tiêu sau khi đo.

## 3. Một backup set tốt phải được tạo và kiểm tra như một đơn vị

Đừng chỉ giữ `appdb.dump` rồi hy vọng môi trường khác tự biết dùng image và secret nào. Nên có **backup manifest** mô tả:

~~~yaml
backup_set: drill-2026-11-30-001
application_release: local/recovery-api:1.0
compose_revision: REPLACE_WITH_ACTUAL_COMMIT
compose_project_source: recovery-source
postgres_major: "16"
database: appdb
logical_dump: appdb.dump
schema_version_expected: "1"
snapshot_time_utc: REPLACE_WITH_ACTUAL_UTC
consistency: one_database_pg_dump_snapshot
other_persistent_volumes: none_in_this_lab
secret_refs:
  - db-password-in-approved-secret-store
checksums:
  appdb.dump: REPLACE_WITH_ACTUAL_SHA256
restore_verified: false
~~~

Đây là **mẫu manifest**, không phải file đã được tạo sẵn. Không dùng các placeholder trên làm chứng cứ. Trong môi trường thật, lưu release commit, image digest, checksum, kích thước, thời điểm kết thúc thành công, version tool và nơi lưu bản sao được phép.

### Kiểm tra trước khi tuyên bố backup thành công

1. `pg_dump`/backup tool hoàn tất với exit code 0; output không rỗng.
2. Artifact có kích thước hợp lý và cấu trúc đọc được (ví dụ `pg_restore --list` với dump custom).
3. Có checksum/hash và cơ chế phát hiện artifact bị thay đổi sau khi chuyển kho lưu.
4. Backup đã **được sao chép ra ngoài failure domain** của host nguồn; bản sao cùng ổ đĩa không giúp khi ổ hỏng.
5. Secret/config/image **có thể truy cập** trong môi trường phục hồi, không chỉ còn nằm trong RAM của host nguồn.
6. Quyền truy cập/encryption/retention được kiểm tra; không đưa mật khẩu/backup dữ liệu cá nhân vào Git hoặc CI log.
7. Quan trọng nhất: đã thử **restore trên đích sạch** và chạy test dữ liệu/nghiệp vụ.

**Checksum không thay chữ ký số và access control.** Một attacker có quyền sửa cả backup lẫn file hash cũng có thể tạo hash mới. Với backup nhạy cảm cần integrity/authenticity và encryption theo chính sách.

## 4. Khác biệt giữa backup logic, physical và snapshot volume

### `pg_dump`/`pg_restore`

Lab dùng `pg_dump -Fc` để tạo **custom-format logical dump** của **một database PostgreSQL**, rồi `pg_restore` nạp lại schema/data. Ưu điểm là tương đối dễ di chuyển, xác minh object list và phục hồi trên một DB mới trong phạm vi version tương thích.

Giới hạn:

- Không tự backup mọi database trong cluster, user roles/tablespace globals, replication slots, WAL history hoặc secrets ngoài DB.
- Không tự đồng bộ nhất quán với uploads, queue, S3 objects hoặc files trên volume khác.
- Không phải PITR: dump có một điểm nhất quán của database, không cung cấp khôi phục đến từng thời điểm sau snapshot.
- Thời gian dump/restore tăng theo dữ liệu; với database lớn, RTO có thể không đạt.
- `pg_restore` vẫn có thể fail vì extension, privileges, version, encoding, owner hoặc schema conflicts.

### Physical PostgreSQL backup và WAL/PITR

Đối với hệ thống có RPO nhỏ và DB lớn, có thể cần `pg_basebackup`/công cụ physical backup với WAL archiving và Point-in-Time Recovery. Đây là **quy trình PostgreSQL riêng** đòi hỏi cấu hình backup chain, cluster version, WAL retention và thử nghiệm phục hồi thực tế. Không thay nó bằng câu lệnh tar volume PostgreSQL đang chạy.

### Sao chép raw named volume

Một lệnh kiểu:

~~~bash
# Không dùng làm hot backup PostgreSQL đang ghi dữ liệu:
docker run --rm -v some_db_volume:/data:ro alpine \
  tar -C /data -czf /tmp/pgdata.tar.gz .
~~~

**không đủ để bảo đảm nhất quán PostgreSQL** khi database đang hoạt động. Copy file PGDATA không phối hợp với WAL/checkpoint/snapshot consistency có thể tạo backup không thể restore. Lựa chọn đúng phụ thuộc loại dữ liệu: logical dump, physical backup chuẩn hoặc snapshot filesystem được phối hợp với ứng dụng.

Đối với **volume chứa media/uploads**, việc tar/snapshot có thể phù hợp hơn nếu có cơ chế quiesce hoặc point-in-time consistency, nhưng phải kiểm tra file upload đang ghi dở, metadata trong DB và cross-volume consistency. Lab không có upload volume, do đó **không giả vờ** rằng `pg_dump` đã bao trùm loại dữ liệu ấy.

## 5. Lab: cấu trúc và cách cô lập source với restore

Cấu trúc project trên máy phát triển:

~~~text
compose-recovery-lab/
├── compose.yaml
├── .env
├── restore.env
├── api/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
├── db/
│   └── init/
│       └── 001-schema.sql
├── secrets/
│   └── db_password.txt
└── backups/
    ├── appdb.dump              # sinh trong lúc thực hành
    └── SHA256SUMS              # sinh trong lúc thực hành
~~~

Lệnh trong bài viết theo **shell POSIX** trên Linux/macOS/WSL. Docker Compose có thể chạy trên Windows, nhưng redirection binary và script shell của PowerShell có khác biệt; bài sẽ đưa phương án `docker cp` để tránh việc copy dump binary bằng redirection không an toàn. Không chạy các lệnh với quyền admin nếu không cần.

**Hai môi trường trên cùng máy được phân biệt bởi project name và host port:**

| Thành phần | Source | Restore drill |
| --- | --- | --- |
| Compose project | `recovery-source` | `recovery-drill` |
| Host port API | `127.0.0.1:18081` | `127.0.0.1:18082` |
| API image | `local/recovery-api:1.0` | **Đúng image cùng version** |
| PostgreSQL image | `postgres:16-alpine` | Tương thích major version |
| DB named volume | `recovery-source_db_data` | `recovery-drill_db_data` |
| Network | `recovery-source_backend` | `recovery-drill_backend` |
| Secret | File nguồn lab riêng được cấp có chủ đích | Trong drill dùng cùng credential **chỉ vì là lab** |
| Business test | Tạo/xác nhận đơn trước backup | Đọc đơn cũ và tạo/xác nhận đơn mới |

Trong một buổi diễn tập trên môi trường sản xuất, nên phục hồi ở **host/VM/cluster thử nghiệm cách ly** với dữ liệu được ẩn danh hoặc kiểm soát chặt. Hai project khác tên trên cùng Docker Engine là **cách cách ly kỹ thuật đủ cho bài học**, không phải security boundary tuyệt đối: chúng vẫn chia sẻ host, disk, daemon và có thể chia sẻ source/secret file. Phải xem điều kiện an toàn và quyền dữ liệu của tổ chức.

### 5.1. `.env` và `restore.env`

`.env` dành cho source:

~~~dotenv
API_HOST_PORT=18081
~~~

`restore.env` dành cho đích drill:

~~~dotenv
API_HOST_PORT=18082
~~~

Khi chạy `docker compose -p recovery-drill --env-file restore.env ...`, Compose dùng file chỉ định để **nội suy** port trong YAML. Source chạy với `-p recovery-source` và file `.env` mặc định. Các file này không chứa password.

**Cẩn thận với biến môi trường shell:** nếu terminal đã đặt `API_HOST_PORT=18081`, nó có thể ưu tiên hơn `restore.env` và làm hai project tranh port. Trước khi khởi động drill, kiểm tra `docker compose ... config` và xóa/đổi những override shell không mong muốn theo quy trình an toàn.

### 5.2. API Dockerfile và dependencies

`api/requirements.txt`:

~~~text
psycopg[binary]==3.2.3
~~~

`api/Dockerfile`:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
~~~

Dockerfile đọc trực tiếp `requirements.txt`, vì vậy dependency được khai báo tại **một nguồn duy nhất** trong lab. Nếu thay phiên bản thư viện, cần build lại image có tag/digest mới, kiểm thử và lưu artifact cùng release manifest; không tự rebuild một image “gần giống” trong khi khôi phục.

`EXPOSE 8000` chỉ là metadata image; host port chỉ được công bố khi Compose khai báo `ports`. Image/tag ở đây là **ví dụ học tập**, không phải bằng chứng chuỗi cung ứng an toàn: production nên pin base image digest và kiểm soát dependencies/vulnerability scanning.

### 5.3. Schema SQL tạo ra một lần khi PGDATA mới

`db/init/001-schema.sql`:

~~~sql
CREATE TABLE IF NOT EXISTS app_meta (
    key text PRIMARY KEY,
    value text NOT NULL
);

INSERT INTO app_meta (key, value)
VALUES ('schema_version', '1')
ON CONFLICT (key) DO NOTHING;

CREATE TABLE IF NOT EXISTS orders (
    id bigint GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    request_id text NOT NULL UNIQUE,
    amount_cents bigint NOT NULL CHECK (amount_cents > 0),
    status text NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'confirmed')),
    created_at timestamptz NOT NULL DEFAULT now(),
    confirmed_at timestamptz
);
~~~

Đây là schema nhỏ để diễn tập, không phải schema e-commerce đầy đủ. Ràng buộc quan trọng:

- `request_id` unique để thử **idempotency**, tránh tạo hai đơn khi client retry cùng yêu cầu.
- `amount_cents > 0` để kiểm tra dữ liệu âm bị từ chối.
- `status` chỉ có `pending` hoặc `confirmed`, và xác nhận đơn có thể lặp mà không cập nhật thời điểm xác nhận lần nữa.
- `app_meta.schema_version` giúp nhận diện rằng môi trường restore có đúng schema mong đợi.

**Đặc điểm official PostgreSQL image:** script trong `/docker-entrypoint-initdb.d` chỉ được thực thi khi data directory của PostgreSQL **chưa được khởi tạo**. Khi source hoặc restore đã có PGDATA, sửa `001-schema.sql` **không tự chạy migration**. Lab giữ schema tương thích và sử dụng `pg_restore --clean --if-exists` có chủ đích trên **đích restore riêng**, không áp vào database nguồn.

## 6. API Python: luồng nghiệp vụ có thể kiểm chứng

API đọc password từ Compose secret file, kết nối PostgreSQL bằng `psycopg` và cung cấp các endpoint:

| HTTP | Endpoint | Kết quả nghiệp vụ |
| --- | --- | --- |
| `GET` | `/health` | SQL đọc schema version được, không chỉ TCP mở. |
| `GET` | `/version` | Release và schema version. |
| `POST` | `/orders` | Tạo đơn bằng `request_id`; retry cùng payload không tạo đơn thứ hai. |
| `GET` | `/orders/by-ref/<request_id>` | Đọc đúng đơn, amount và trạng thái. |
| `POST` | `/orders/by-ref/<request_id>/confirm` | Xác nhận đơn; gọi lặp vẫn giữ trạng thái confirmed. |

`api/app.py`:

~~~python
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, unquote

import psycopg
from psycopg.rows import dict_row


DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))
DB_NAME = os.environ.get("DB_NAME", "appdb")
DB_USER = os.environ.get("DB_USER", "app")
PASSWORD_FILE = os.environ.get(
    "DB_PASSWORD_FILE", "/run/secrets/db_password"
)
APP_RELEASE = os.environ.get("APP_RELEASE", "unknown")
REF_RE = re.compile(r"[A-Za-z0-9_-]{1,64}")


def connect_db():
    with open(PASSWORD_FILE, "r", encoding="utf-8") as stream:
        password = stream.read().strip()
    return psycopg.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=password,
        connect_timeout=3,
        row_factory=dict_row,
    )


def schema_version():
    with connect_db() as conn:
        row = conn.execute(
            "SELECT value FROM app_meta WHERE key = %s",
            ("schema_version",),
        ).fetchone()
    if row is None:
        raise RuntimeError("schema_version missing")
    return row["value"]


def order_public(row):
    return {
        "request_id": row["request_id"],
        "amount_cents": row["amount_cents"],
        "status": row["status"],
        "confirmed": row["confirmed_at"] is not None,
    }


def validate_ref(value):
    return bool(REF_RE.fullmatch(value))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Tránh log query/header/body, không in secret.
        pass

    def respond(self, code, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def body_json(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("invalid content length") from exc
        if not 0 < length <= 4096:
            raise ValueError("body must be 1..4096 bytes")
        try:
            payload = json.loads(self.rfile.read(length))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("invalid JSON") from exc
        if not isinstance(payload, dict):
            raise ValueError("expected JSON object")
        return payload

    def do_GET(self):
        path = urlsplit(self.path).path
        try:
            if path == "/health":
                version = schema_version()
                self.respond(200, {
                    "status": "ok",
                    "schema_version": version,
                })
                return

            if path == "/version":
                self.respond(200, {
                    "release": APP_RELEASE,
                    "schema_version": schema_version(),
                })
                return

            prefix = "/orders/by-ref/"
            if path.startswith(prefix):
                ref = unquote(path[len(prefix):])
                if not validate_ref(ref):
                    self.respond(400, {"error": "invalid_request_id"})
                    return
                with connect_db() as conn:
                    row = conn.execute(
                        "SELECT request_id, amount_cents, status, "
                        "confirmed_at FROM orders WHERE request_id = %s",
                        (ref,),
                    ).fetchone()
                if row is None:
                    self.respond(404, {"error": "order_not_found"})
                else:
                    self.respond(200, order_public(row))
                return

            self.respond(404, {"error": "route_not_found"})
        except (psycopg.Error, OSError, RuntimeError):
            self.respond(503, {"error": "database_unavailable"})

    def do_POST(self):
        path = urlsplit(self.path).path
        try:
            if path == "/orders":
                body = self.body_json()
                ref = body.get("request_id")
                amount = body.get("amount_cents")
                if not isinstance(ref, str) or not validate_ref(ref):
                    raise ValueError("invalid request_id")
                if (
                    not isinstance(amount, int)
                    or isinstance(amount, bool)
                    or amount <= 0
                ):
                    raise ValueError("amount_cents must be positive integer")

                with connect_db() as conn:
                    existing = conn.execute(
                        "SELECT request_id, amount_cents, status, "
                        "confirmed_at FROM orders WHERE request_id = %s",
                        (ref,),
                    ).fetchone()
                    created = existing is None
                    if created:
                        conn.execute(
                            "INSERT INTO orders(request_id, amount_cents) "
                            "VALUES (%s, %s) ON CONFLICT DO NOTHING",
                            (ref, amount),
                        )
                    row = conn.execute(
                        "SELECT request_id, amount_cents, status, "
                        "confirmed_at FROM orders WHERE request_id = %s",
                        (ref,),
                    ).fetchone()
                    if row["amount_cents"] != amount:
                        self.respond(
                            409, {"error": "request_id_amount_conflict"}
                        )
                        return
                self.respond(201 if created else 200, order_public(row))
                return

            prefix = "/orders/by-ref/"
            suffix = "/confirm"
            if path.startswith(prefix) and path.endswith(suffix):
                ref = unquote(path[len(prefix):-len(suffix)])
                if not validate_ref(ref):
                    raise ValueError("invalid request_id")
                with connect_db() as conn:
                    row = conn.execute(
                        "UPDATE orders SET status = 'confirmed', "
                        "confirmed_at = COALESCE(confirmed_at, now()) "
                        "WHERE request_id = %s RETURNING "
                        "request_id, amount_cents, status, confirmed_at",
                        (ref,),
                    ).fetchone()
                if row is None:
                    self.respond(404, {"error": "order_not_found"})
                else:
                    self.respond(200, order_public(row))
                return

            self.respond(404, {"error": "route_not_found"})
        except ValueError as exc:
            self.respond(400, {"error": str(exc)})
        except (psycopg.Error, OSError, RuntimeError):
            self.respond(503, {"error": "database_unavailable"})


if __name__ == "__main__":
    print("API release=" + APP_RELEASE + " ready on port 8000",
          flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

### Điều gì khiến phép thử có giá trị?

- Client gửi `request_id` thay vì phụ thuộc ID auto-increment có thể khác giữa môi trường; sau restore, tìm đúng order bằng business reference.
- `POST /orders` trùng `request_id`/amount không tạo thêm row; trùng reference nhưng amount khác trả HTTP 409.
- `POST .../confirm` có thể lặp mà không đổi `confirmed_at` nhờ `COALESCE`.
- `/health` thực hiện câu SQL đọc `app_meta`, mạnh hơn chỉ thử port DB; **vẫn không thay được test tạo và xác nhận đơn**.
- Response trả những trường được chọn, không đưa password hoặc raw SQL error ra client.

**Giới hạn học thuật:** ví dụ API trên chưa có xác thực người dùng, TLS, CSRF controls, authorization, transaction/retry policy cho production hoặc protection trước traffic độc hại. Chỉ bind host loopback cho lab. PostgreSQL dùng role `app` có quyền cao vì official image `POSTGRES_USER` tạo role quản trị của lab; **production nên tách DB owner/admin khỏi app role quyền tối thiểu** và quản lý secret độc lập.

## 7. Compose YAML hoàn chỉnh và healthcheck

`compose.yaml`:

~~~yaml
name: recovery-source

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
      - ./db/init/001-schema.sql:/docker-entrypoint-initdb.d/001-schema.sql:ro
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    stop_grace_period: 20s

  api:
    image: local/recovery-api:1.0
    build:
      context: ./api
    init: true
    user: "10001:10001"
    environment:
      APP_RELEASE: "1.0"
      DB_HOST: "db"
      DB_PORT: "5432"
      DB_NAME: "appdb"
      DB_USER: "app"
      DB_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    ports:
      - "127.0.0.1:${API_HOST_PORT:-18081}:8000"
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

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Các điểm cần kiểm soát:**

- `name: recovery-source` là mặc định project. Khi truyền `-p recovery-drill`, Compose sử dụng tên project khác, tạo **container/network/named volume khác**. Không sửa top-level `name` để “nhìn giống restore” mà quên kiểm tra runtime.
- `ports` chỉ thuộc API, bind `127.0.0.1`; DB không publish cổng 5432 ra host.
- `db_data` giữ data PostgreSQL. Mount `001-schema.sql` read-only chỉ phục vụ lần PGDATA được tạo lần đầu; **không phải công cụ restore dump**.
- `api` và `db` tham gia `backend`, API dùng Docker DNS `db` chứ không kết nối tới `localhost:5432`.
- `depends_on.service_healthy` giúp khởi động có thứ tự theo khả năng Compose CLI nhưng không tự chữa DB schema lỗi.
- Secret `db_password` được Compose cấp cho cả API và DB vì ví dụ cần cùng credential để thực hiện SQL; production cần role quyền tối thiểu riêng.
- `healthcheck` API thử SQL đọc `app_meta`. Cặp healthcheck tốt **không chứng minh** backup và restore đầy đủ hoặc luồng POST→confirm đúng.

### Vì sao không bind mount PGDATA vào host để copy thủ công?

Named volume giảm sự phụ thuộc vào một path host cụ thể, nhưng **không tự backup dữ liệu**. Ta sao lưu bằng công cụ PostgreSQL. Không dùng `docker cp` để chép `/var/lib/postgresql/data` từ một DB đang chạy như một backup logic nhất quán.

## 8. Khởi động hệ nguồn và tạo dữ liệu nghiệp vụ

### 8.1. Preflight trước khi tác động tài nguyên

Tại thư mục `compose-recovery-lab`:

~~~bash
test -f compose.yaml
test -f api/Dockerfile
test -f api/app.py
test -f db/init/001-schema.sql
test -s secrets/db_password.txt
test -f .env
test -f restore.env
docker compose version
docker compose -p recovery-source config -q
docker compose -p recovery-drill --env-file restore.env config -q
~~~

Trong shell tương tác, `test` trả mã lỗi nhưng **không tự dừng các lệnh tiếp theo**. Với script/CI nên dùng fail-fast và kiểm tra rõ. Đừng chạy `cat secrets/db_password.txt` để đưa mật khẩu lên terminal hoặc log. Nếu môi trường dùng PowerShell, `Test-Path` và `Get-Item` phù hợp hơn lệnh POSIX `test`.

Kiểm tra cả hai bản render:

~~~bash
docker compose -p recovery-source config
docker compose -p recovery-drill --env-file restore.env config
~~~

Trước khi tiếp tục, xác nhận **host port của source là 18081, restore là 18082**, project names khác nhau và cả hai project sẽ dùng volumes riêng. Nếu shell environment đang ghi đè port, khắc phục **trước `up`**, không để hai service tranh cổng.

### 8.2. Build image và chạy source

~~~bash
docker compose -p recovery-source build api
docker compose -p recovery-source up -d --wait db api
docker compose -p recovery-source ps -a
docker compose -p recovery-source logs --tail=50 db
docker compose -p recovery-source logs --tail=50 api
~~~

`--wait` có trên các Docker Compose CLI phù hợp; nếu CLI cũ không hỗ trợ, dùng `up -d db api` và kiểm tra `ps`/`logs`, `/health` riêng. Nếu image chưa thể build/pull hoặc secret/mount không đúng, cần khắc phục lỗi ấy trước khi xem là backup được.

Gọi:

~~~bash
curl -fsS http://127.0.0.1:18081/health
curl -fsS http://127.0.0.1:18081/version
~~~

Dự kiến `/version` trả ý nghĩa tương đương:

~~~json
{"release": "1.0", "schema_version": "1"}
~~~

### 8.3. Tạo và xác nhận đơn trước backup

~~~bash
curl -i -X POST http://127.0.0.1:18081/orders \
  -H "Content-Type: application/json" \
  -d '{"request_id":"drill-before-001","amount_cents":12900}'

curl -i -X POST \
  http://127.0.0.1:18081/orders/by-ref/drill-before-001/confirm

curl -fsS \
  http://127.0.0.1:18081/orders/by-ref/drill-before-001
~~~

Sau xác nhận, response cần có:

~~~json
{
  "request_id": "drill-before-001",
  "amount_cents": 12900,
  "status": "confirmed",
  "confirmed": true
}
~~~

Đây là **sentinel nghiệp vụ trước backup**: một đối tượng có ID ổn định và các trường phải giữ nguyên khi phục hồi. Ghi lại kết quả ở biên bản diễn tập. Trong production, sentinel cần được thiết kế an toàn (test tenant/quyền phù hợp, cleanup có kiểm soát); **không tự tạo đơn giả trong tài khoản khách thật**.

### 8.4. Xác nhận dữ liệu ở PostgreSQL

~~~bash
docker compose -p recovery-source exec -T db \
  psql -U app -d appdb -c \
  "SELECT request_id, amount_cents, status FROM orders ORDER BY id;"
~~~

Nếu API trả dữ liệu đúng nhưng SQL backend không chứa row mong đợi, cần điều tra kết nối project/database sai, cache hoặc hành vi app. Một ứng dụng phục hồi đúng phải có **cùng sự thật nghiệp vụ** giữa API và nguồn lưu trữ.

## 9. Sao lưu database logic một cách có kiểm soát

Với PostgreSQL trong lab, dùng `pg_dump -Fc` (custom-format) vì `pg_restore` có thể liệt kê/khôi phục schema/data và xử lý object theo định dạng PostgreSQL.

### 9.1. Tạo directory và dump bên trong DB container

Shell POSIX:

~~~bash
mkdir -p backups

docker compose -p recovery-source exec -T db \
  pg_dump -U app -d appdb -Fc -f /tmp/appdb.dump
~~~

`-T` tắt pseudo-TTY; trong ví dụ dump được viết vào file binary **bên trong DB container** nên không phụ thuộc host shell redirection. Đây là cách dễ theo dõi trong lab nhỏ, **không phải phương án khuyến nghị cho backup DB lớn**: file tạm trong writable layer có thể làm thiếu disk. Khi production cần stream thẳng tới storage ngoài host và quản lý checkpoint/retention/thất bại đúng chuẩn.

Nếu `pg_dump` trả exit code khác 0, **không** coi file tạm còn lại là backup hợp lệ. Dừng và điều tra permission, capacity, DB state trước khi dùng.

### 9.2. Kiểm tra cấu trúc dump trước khi copy

~~~bash
docker compose -p recovery-source exec -T db \
  pg_restore --list /tmp/appdb.dump
~~~

Trong output, mong đợi có entries cho các bảng `orders` và `app_meta`, keys/constraints và table data. Output object list **không thay một lần restore thử thật**, nhưng giúp loại những file trống/corrupt hiển nhiên.

### 9.3. Copy file binary ra host bằng `docker cp`

POSIX:

~~~bash
SOURCE_DB_ID="$(docker compose -p recovery-source ps -q db)"
docker cp "${SOURCE_DB_ID}:/tmp/appdb.dump" ./backups/appdb.dump
docker compose -p recovery-source exec -T db rm -f /tmp/appdb.dump
~~~

Với PowerShell, có thể dùng:

~~~powershell
$sourceDbId = docker compose -p recovery-source ps -q db
docker cp "${sourceDbId}:/tmp/appdb.dump" .\backups\appdb.dump
docker compose -p recovery-source exec -T db rm -f /tmp/appdb.dump
~~~

Cách này giữ nguyên **byte stream của file dump**. Trên PowerShell 5.1, đừng mặc định `docker compose exec -T db pg_dump -Fc > file.dump` là binary-safe; shell redirection có thể làm biến đổi output. `docker cp` là lựa chọn dễ kiểm soát hơn khi sao lưu bằng binary custom format trong lab.

**Chỉ xóa file tạm trong DB container sau khi `docker cp` thành công và file host đã được kiểm tra.** Trong shell tương tác, lệnh tiếp theo vẫn có thể chạy dù lệnh trước thất bại; đừng copy–xóa không có kiểm tra exit code trong automation.

### 9.4. Checksum và bản sao ngoài host

POSIX Linux:

~~~bash
test -s ./backups/appdb.dump
sha256sum ./backups/appdb.dump > ./backups/SHA256SUMS
sha256sum -c ./backups/SHA256SUMS
~~~

Trên macOS nếu không có `sha256sum`, dùng `shasum -a 256` cùng thủ tục kiểm tra tương ứng. PowerShell:

~~~powershell
(Get-Item .\backups\appdb.dump).Length
Get-FileHash .\backups\appdb.dump -Algorithm SHA256
~~~

Một checksum giúp phát hiện file thay đổi giữa lúc tạo và lúc dùng; **không bảo đảm** file có schema/records đầy đủ. Lưu cả dump, hash, manifest, image/config release và cách lấy secrets trong một **kho ngoài Docker host nguồn**, có encryption/ACL/retention phù hợp. Nếu host mất hoàn toàn, backup chỉ nằm trong thư mục `./backups` trên cùng ổ cũng mất theo.

### 9.5. Giữ image artifact và release config

Image API đã build local có thể được giữ ở registry (ưu tiên **digest bất biến**) hoặc xuất archive nếu cần lab offline:

~~~bash
docker image inspect local/recovery-api:1.0 --format '{{.Id}}'
docker image save --output ./backups/recovery-api-1.0.tar \
  local/recovery-api:1.0
~~~

`docker image save` tạo archive của image; nó **không** tự bao gồm DB data, Compose file, source app, host secrets hoặc reverse proxy config. File tar có thể lớn; kiểm tra dung lượng trước khi chạy và lưu bản sao ngoài host. Để nạp image trên Engine phục hồi được ủy quyền:

~~~bash
docker image load --input ./backups/recovery-api-1.0.tar
~~~

Trong lab cùng host image thường đã tồn tại nên **không cần load lại chỉ để tạo project thứ hai**. Để diễn tập khôi phục sau **mất host thật**, tốt hơn dùng host/VM khác và xác minh registry archive/digest, không phụ thuộc local image cache.

Compose config và `db/init/001-schema.sql` nên được giữ qua Git release artifact hoặc snapshot có checksum. File `secrets/db_password.txt` phải được phục hồi từ kênh bí mật được phân quyền, **không** gộp plaintext vào tar công khai.

## 10. Tạo mốc RPO: phát sinh dữ liệu sau thời điểm backup

Sau khi đã tạo thành công `backups/appdb.dump` và ghi nhận thời điểm snapshot, hãy tạo **một đơn khác chỉ trên source**, nhằm phân biệt dữ liệu trước và sau backup:

~~~bash
curl -i -X POST http://127.0.0.1:18081/orders \
  -H "Content-Type: application/json" \
  -d '{"request_id":"drill-after-backup-001","amount_cents":5400}'

curl -fsS \
  http://127.0.0.1:18081/orders/by-ref/drill-after-backup-001
~~~

Dự kiến source trả record có amount 5400 và `status=pending`. Record này **không nằm trong dump đã hoàn tất trước đó**, vì vậy khi chỉ restore `appdb.dump` ta kỳ vọng:

- `drill-before-001`: **có**, đã `confirmed`, amount 12900.
- `drill-after-backup-001`: **không có** trên môi trường phục hồi; API trả 404.
- Source project vẫn giữ cả hai record trong DB gốc của nó.

Đây là một minh họa cụ thể của **RPO boundary**. Việc thiếu `drill-after-backup-001` trên restore không có nghĩa phục hồi lỗi; nó cho biết snapshot logic không bao gồm thay đổi sau thời điểm backup. Trong diễn tập thật cần ghi rõ **mức mất dữ liệu giả định có được nghiệp vụ chấp nhận không**.

**Không cố tình tạo giao dịch sau backup trên sản xuất để đo mất dữ liệu.** Thao tác này chỉ được thực hiện trong lab có thể xóa. Nếu cần kiểm tra RPO trên production, dùng metadata/LSN/timestamp và môi trường test được kiểm soát thay vì gây mất giao dịch thật.

## 11. Chuẩn bị môi trường phục hồi riêng biệt

### 11.1. Kiểm tra rằng đây thực sự là một đích mới

Trước khi chạy một lệnh restore có khả năng drop đối tượng DB, kiểm tra project và volumes:

~~~bash
docker compose -p recovery-source ps -a
docker compose -p recovery-drill --env-file restore.env ps -a

docker volume ls --filter "label=com.docker.compose.project=recovery-source"
docker volume ls --filter "label=com.docker.compose.project=recovery-drill"
~~~

Nếu `recovery-drill` đã được sử dụng trước đó và chứa dữ liệu cần giữ, **không ghi đè**. Chọn một project name mới theo quy trình của phòng lab, ví dụ `recovery-drill-002`, rồi dùng **cùng tên mới trong mọi lệnh phía sau**. Không tự động `down --volumes` trên một project chưa kiểm tra.

### 11.2. Xác nhận nguồn phục hồi đã sẵn sàng

Checklist tối thiểu:

- `backups/appdb.dump` tồn tại, không rỗng, checksum khớp, nội dung `pg_restore --list` đọc được.
- Image `local/recovery-api:1.0` có thể inspect trên Engine restore; nếu khác host phải pull digest đúng hoặc `docker image load` từ archive đã kiểm tra.
- PostgreSQL image compatible (lab dùng cùng `postgres:16-alpine`); các extension/roles/tablespaces thực tế cần chuẩn bị riêng.
- `compose.yaml`, `restore.env` và file init schema đúng release; CLI render host port **18082** chứ không phải 18081.
- File secret `secrets/db_password.txt` được cấp qua kênh bí mật với quyền phù hợp; **không** in plaintext.
- Đích không publish DB port ra host, không gửi email/thanh toán thật hoặc gọi external services có side effects.
- Người kiểm thử đã ghi mốc bắt đầu RTO và có tiêu chí kết thúc dựa trên business assertions.

Có thể đo thời gian bằng timestamp (POSIX):

~~~bash
RESTORE_START_UTC="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
RESTORE_START_EPOCH="$(date +%s)"
printf 'restore started at %s\n' "$RESTORE_START_UTC"
~~~

Trong đo RTO thực tế, bắt đầu đồng hồ **từ mốc sự cố/quy trình phục hồi đã xác định**, không tự bỏ qua thời gian truy xuất credentials, backup hoặc image. Ví dụ trên chỉ đo một phần **thực hiện lab** khi đã có artifacts cục bộ.

### 11.3. Render Compose cho restore và đối chiếu với source

~~~bash
docker compose -p recovery-drill --env-file restore.env config -q
docker compose -p recovery-drill --env-file restore.env config
~~~

Kiểm tra:

| Thuộc tính | Mong muốn ở restore |
| --- | --- |
| Project | `recovery-drill`, khác `recovery-source`. |
| API host port | `127.0.0.1:18082` → port container 8000. |
| API image | `local/recovery-api:1.0`, cùng version với source. |
| Database | `postgres:16-alpine` và DB `appdb`. |
| Network | `backend` thuộc **project mới**. |
| Named volume | `db_data` sẽ tạo theo **project mới**, không trỏ sang source. |
| Secret | File-backed `db_password` cấp đúng API và DB. |
| API healthcheck | Kết nối SQL tới DB schema đã phục hồi. |

Nếu thấy named volume source hoặc host port source trong config phục hồi, **dừng để sửa trước khi chạy**. `config -q` chỉ chứng minh mô hình hợp lệ, không ngăn vô ý trỏ mount vào volume có tên global/external.

## 12. Tạo PostgreSQL mới và restore custom dump

### 12.1. Chỉ khởi động database đích trước

~~~bash
docker compose -p recovery-drill --env-file restore.env \
  up -d --wait db

docker compose -p recovery-drill --env-file restore.env ps -a
docker compose -p recovery-drill --env-file restore.env \
  logs --tail=60 db
~~~

Chưa khởi động API để tránh request ghi dữ liệu trong lúc restore. DB mới dùng PGDATA mới và official PostgreSQL image sẽ chạy `001-schema.sql` khi database lần đầu khởi tạo. Trong lab, việc này là cố ý; `pg_restore --clean --if-exists` sẽ thay các đối tượng schema được dump.

Với hệ thống lớn, cần một **restore procedure cho DB hoàn toàn sạch** tương ứng với loại dump, role/schema và công cụ migration. Không mù quáng dùng `--clean` vào database đang chứa dữ liệu cần giữ.

### 12.2. Xác nhận project và DB identity trước lệnh destructive

~~~bash
docker compose -p recovery-drill --env-file restore.env \
  exec -T db psql -U app -d appdb -c "SELECT current_database(), current_user;"

docker volume ls \
  --filter "label=com.docker.compose.project=recovery-drill"
~~~

Không bỏ bước này. Nếu vô tình dùng `-p recovery-source` ở lệnh restore tiếp theo, `--clean` có thể xóa schema/records của hệ gốc. Trên production, cần một cơ chế **guardrail/approval** kiểm tra target identity, allowlist host/project/database và backup trước mọi thao tác có quyền ghi.

### 12.3. Chép dump vào database container đích

Shell POSIX:

~~~bash
RESTORE_DB_ID="$(
  docker compose -p recovery-drill --env-file restore.env ps -q db
)"
docker cp ./backups/appdb.dump "${RESTORE_DB_ID}:/tmp/appdb.dump"
~~~

PowerShell:

~~~powershell
$restoreDbId = docker compose -p recovery-drill --env-file restore.env ps -q db
docker cp .\backups\appdb.dump "${restoreDbId}:/tmp/appdb.dump"
~~~

**Không** dùng một đường dẫn chứa ID của container source. Bạn cần ID từ **project phục hồi**. Trước khi chạy `pg_restore`, xác minh file đích đọc được:

~~~bash
docker compose -p recovery-drill --env-file restore.env \
  exec -T db pg_restore --list /tmp/appdb.dump
~~~

Nếu file không tồn tại hoặc list lỗi, dừng và điều tra checksum, copy, permission, disk space. Không tiếp tục bằng một dump chưa được kiểm tra.

### 12.4. Khôi phục schema và data vào đúng database đích

Chỉ dùng trong lab có DB restore riêng:

~~~bash
docker compose -p recovery-drill --env-file restore.env \
  exec -T db pg_restore \
    -U app \
    -d appdb \
    --clean \
    --if-exists \
    --no-owner \
    --no-privileges \
    --exit-on-error \
    /tmp/appdb.dump
~~~

Ý nghĩa:

- `-d appdb` chọn DB **của container phục hồi**, đã tạo bởi image PostgreSQL.
- `--clean --if-exists` yêu cầu drop những đối tượng trong archive khi chúng đã tồn tại rồi recreate; đây là thao tác **có thể phá dữ liệu trên target**, không chạy với source DB.
- `--no-owner --no-privileges` phù hợp lab chỉ có một role quản trị `app`, giảm phụ thuộc owners/grants từ nguồn. **Production không được mặc định bỏ qua quyền SQL**: phải restore roles/grants theo thiết kế bảo mật.
- `--exit-on-error` khiến lỗi SQL/restore được báo thành failure thay vì lướt qua cảnh báo rồi cho rằng restore thành công.
- Archive custom dump có schema/table data/sequences/constraints; cần đảm bảo PostgreSQL version/tool compatibility.

**Không có `--create`** vì DB `appdb` đã được entrypoint của lab tạo. Với các quy trình dùng `pg_restore --create`, cần chọn maintenance database/role và xử lý database lifecycle khác; đừng trộn hai kiểu.

### 12.5. Kiểm tra bằng SQL trước khi bật API

~~~bash
docker compose -p recovery-drill --env-file restore.env \
  exec -T db psql -U app -d appdb -c \
  "SELECT key, value FROM app_meta ORDER BY key;"

docker compose -p recovery-drill --env-file restore.env \
  exec -T db psql -U app -d appdb -c \
  "SELECT request_id, amount_cents, status FROM orders ORDER BY id;"

docker compose -p recovery-drill --env-file restore.env \
  exec -T db psql -U app -d appdb -c \
  "SELECT count(*) AS restored_orders FROM orders;"
~~~

Mong đợi:

- `app_meta` có `schema_version=1`.
- Có `drill-before-001`, amount 12900, `status=confirmed`.
- **Không có** `drill-after-backup-001` nếu dump được tạo trước request ấy.
- Không có lỗi SQL/schema/ownership đang bị che bởi một `psql` exit code chưa kiểm tra.

Có thể xóa file tạm sau khi đã xác nhận restore:

~~~bash
docker compose -p recovery-drill --env-file restore.env \
  exec -T db rm -f /tmp/appdb.dump
~~~

Chỉ xóa file **tạm trong container restore**, **không** xóa `./backups/appdb.dump` dùng để kiểm chứng. Hãy giữ artifact theo retention policy, không chỉ dựa vào file đã copy vào container.

### 12.6. Cẩn thận với SQL và dữ liệu từ nhiều hệ thống

Một `pg_dump -Fc` của `appdb` có snapshot nhất quán cho database đó, nhưng không nhất quán tự động với message broker, object storage, uploads hoặc các DB khác. Nếu một đơn hàng tham chiếu file hóa đơn trong object storage mà file chưa được backup ở cùng điểm nghiệp vụ, restore SQL thành công vẫn có thể gây missing attachment.

Với production, cần một **quy trình consistency xuyên các nguồn state**: pause/quiesce writers, transaction/outbox, snapshot coordination, PITR hoặc reconciliation theo kiến trúc. Lab chỉ có một DB state để người học tập trung vào kiểm chứng nghiệp vụ.

## 13. Khởi động đầy đủ ứng dụng đã phục hồi

Trước tiên xác nhận image API có sẵn đúng phiên bản:

~~~bash
docker image inspect local/recovery-api:1.0 --format '{{.Id}}'
~~~

Nếu dùng host phục hồi khác, pull image theo digest đã lưu hoặc `docker image load` từ artifact đã kiểm tra. Trong lab, dùng **`--no-build`** để tránh vô tình build một image API khác từ source hiện tại:

~~~bash
docker compose -p recovery-drill --env-file restore.env \
  up -d --no-build --wait api

docker compose -p recovery-drill --env-file restore.env ps -a
docker compose -p recovery-drill --env-file restore.env \
  logs --tail=60 api
~~~

`--no-build` không phải cơ chế kiểm tra chữ ký/digest; nó chỉ tránh bước build tự động của Compose trong lệnh này. **Xác minh image ID/digest từ release record** vẫn cần thiết. Nếu image không tồn tại, đừng sửa source rồi build “một bản gần giống” để cho test PASS; hãy phục hồi đúng artifact.

### Kiểm tra đúng image được container sử dụng

Lấy ID container API rồi inspect:

~~~bash
RESTORE_API_ID="$(
  docker compose -p recovery-drill --env-file restore.env ps -q api
)"
docker container inspect --format '{{.Image}}' "$RESTORE_API_ID"
~~~

So với image ID đã lưu từ nguồn/release record. Dùng `docker compose config` kiểm tra network/mounts/port/env, nhưng **đừng in thẳng toàn bộ `docker inspect`** trong ticket: `Config.Env`, mounts và path secrets có thể là dữ liệu nhạy cảm.

### Đối chiếu health và version qua host port đích

~~~bash
curl -fsS http://127.0.0.1:18082/health
curl -fsS http://127.0.0.1:18082/version
~~~

Kỳ vọng `/health` trả `{"status":"ok","schema_version":"1"}` và `/version` trả release 1.0/schema version 1.

**Đây mới là điều kiện tầng hạ tầng và database.** Tiếp theo cần xác nhận API có thể **đọc đúng đơn cũ, xử lý đơn mới, xác nhận trạng thái và chống request trùng**. Không kết thúc diễn tập ở bước `up --wait`.

## 14. Xác nhận luồng nghiệp vụ qua cả HTTP và SQL

### 14.1. Đọc lại đơn đã xác nhận trước backup

~~~bash
curl -i \
  http://127.0.0.1:18082/orders/by-ref/drill-before-001
~~~

Phải nhận HTTP 200 và dữ liệu tương đương:

~~~json
{
  "request_id": "drill-before-001",
  "amount_cents": 12900,
  "status": "confirmed",
  "confirmed": true
}
~~~

Đây là **assertion về bảo toàn dữ liệu**, không chỉ kiểm tra table tồn tại. Sai amount hoặc status chưa xác nhận phải được đánh dấu **FAIL** dù API healthy.

### 14.2. Kiểm tra mốc RPO sau backup

~~~bash
curl -i \
  http://127.0.0.1:18082/orders/by-ref/drill-after-backup-001
~~~

Dự kiến HTTP **404** vì record này được tạo **sau** dump. Kết quả 404 ở đây chỉ là **đúng với giả định snapshot của lab**, không phải một tiêu chí để “vui mừng vì mất dữ liệu” trong sản xuất. Khi RPO nghiệp vụ không cho phép mất bản ghi đó, phương án backup/PITR hiện tại **không đạt**.

### 14.3. Thử ghi giao dịch mới trên ứng dụng phục hồi

~~~bash
curl -i -X POST http://127.0.0.1:18082/orders \
  -H "Content-Type: application/json" \
  -d '{"request_id":"drill-after-restore-001","amount_cents":32100}'

curl -i -X POST \
  http://127.0.0.1:18082/orders/by-ref/drill-after-restore-001/confirm

curl -fsS \
  http://127.0.0.1:18082/orders/by-ref/drill-after-restore-001
~~~

Kỳ vọng đơn mới amount 32100 và trạng thái `confirmed=true`. Điều này kiểm tra ít nhất các lớp **ingress → API → secret/DB connection → SQL write → SQL read → HTTP response**. Đây là điểm khác biệt giữa phục hồi stack và chỉ load lại dump.

### 14.4. Thử request lặp và dữ liệu sai

Gửi lại cùng `request_id` với amount như cũ:

~~~bash
curl -i -X POST http://127.0.0.1:18082/orders \
  -H "Content-Type: application/json" \
  -d '{"request_id":"drill-after-restore-001","amount_cents":32100}'
~~~

Dự kiến HTTP 200 (bản đã tồn tại) và dữ liệu đơn không nhân đôi.

Thử dùng cùng `request_id` nhưng amount khác:

~~~bash
curl -i -X POST http://127.0.0.1:18082/orders \
  -H "Content-Type: application/json" \
  -d '{"request_id":"drill-after-restore-001","amount_cents":99999}'
~~~

Dự kiến HTTP **409**, không sửa tiền của đơn cũ.

Thử amount không hợp lệ:

~~~bash
curl -i -X POST http://127.0.0.1:18082/orders \
  -H "Content-Type: application/json" \
  -d '{"request_id":"drill-invalid-001","amount_cents":-7}'
~~~

Dự kiến HTTP **400**. Phục hồi đúng phải giữ cả **điều kiện từ chối dữ liệu sai**, không chỉ happy path.

### 14.5. Đối chiếu dữ liệu thực trong PostgreSQL

~~~bash
docker compose -p recovery-drill --env-file restore.env \
  exec -T db psql -U app -d appdb -c \
  "SELECT request_id, amount_cents, status FROM orders ORDER BY id;"

docker compose -p recovery-drill --env-file restore.env \
  exec -T db psql -U app -d appdb -c \
  "SELECT count(*) FROM orders WHERE request_id = 'drill-after-restore-001';"
~~~

Kỳ vọng count là **1**, không bị tạo hai đơn khi request lặp. Cũng cần xác nhận `drill-invalid-001` **không xuất hiện** trong DB.

**Một request thành công có thể bị cache, proxy trả mock hoặc chạm nhầm project.** Kết hợp HTTP, SQL trực tiếp tới container DB của project restore, network/volume identity và image ID để tránh báo PASS giả.

## 15. Tự động hóa các assertions nghiệp vụ (không dựa vào nhìn JSON)

Với một kịch bản phục hồi định kỳ, kiểm tra thủ công bằng mắt dễ bỏ sót amount/status sai. Có thể viết một script **chạy trên host lab** chỉ dùng thư viện chuẩn Python, kết nối tới API restore trên host loopback. Thêm file `verify_restore.py` vào thư mục gốc project lab nếu muốn tự động hóa:

~~~python
import json
import os
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen


BASE = os.environ.get("DRILL_BASE", "http://127.0.0.1:18082")


def require(condition, message):
    if not condition:
        raise SystemExit("FAIL: " + message)


def request(method, path, payload=None):
    body = None
    headers = {}
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = Request(BASE + path, data=body, headers=headers, method=method)
    try:
        with urlopen(req, timeout=5) as response:
            status = response.status
            data = json.load(response)
    except HTTPError as err:
        status = err.code
        data = json.loads(err.read().decode("utf-8"))
    return status, data


def main():
    status, health = request("GET", "/health")
    require(status == 200, "API/DB health failed")
    require(health.get("schema_version") == "1", "wrong schema")

    status, version = request("GET", "/version")
    require(status == 200 and version.get("release") == "1.0",
            "wrong app release")

    status, before = request(
        "GET", "/orders/by-ref/drill-before-001"
    )
    require(status == 200, "pre-backup order missing")
    require(before.get("amount_cents") == 12900, "amount mismatch")
    require(before.get("status") == "confirmed", "status mismatch")
    require(before.get("confirmed") is True, "confirmation lost")

    status, after_backup = request(
        "GET", "/orders/by-ref/drill-after-backup-001"
    )
    require(status == 404, "unexpected post-backup record")

    payload = {
        "request_id": "drill-after-restore-001",
        "amount_cents": 32100,
    }
    status, created = request("POST", "/orders", payload)
    require(status in (200, 201), "new order creation failed")
    require(created.get("amount_cents") == 32100, "created wrong amount")

    status, repeated = request("POST", "/orders", payload)
    require(status == 200, "idempotent repeat failed")
    require(repeated.get("request_id") == payload["request_id"],
            "repeat returned wrong order")

    status, conflict = request("POST", "/orders", {
        "request_id": payload["request_id"],
        "amount_cents": 99999,
    })
    require(status == 409, "amount conflict not rejected")

    status, invalid = request("POST", "/orders", {
        "request_id": "drill-invalid-001",
        "amount_cents": -7,
    })
    require(status == 400, "invalid amount not rejected")

    confirm_path = "/orders/by-ref/drill-after-restore-001/confirm"
    for _ in range(2):
        status, confirmed = request("POST", confirm_path)
        require(status == 200, "confirmation failed")
        require(confirmed.get("status") == "confirmed",
                "not confirmed")
        require(confirmed.get("confirmed") is True,
                "confirmation flag missing")

    status, final = request(
        "GET", "/orders/by-ref/drill-after-restore-001"
    )
    require(status == 200, "new order not readable")
    require(final.get("amount_cents") == 32100, "read amount changed")
    require(final.get("status") == "confirmed", "read state changed")

    print("PASS: restore business flow and negative/idempotency tests")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("FAIL: unexpected verification error: "
              + type(exc).__name__, file=sys.stderr)
        raise SystemExit(1) from exc
~~~

Script dùng một `request_id` cố định cho lab, có thể chạy lại nếu lần trước đã tạo đúng đơn. Với production, test nên chạy trên **test tenant**, tạo mã `request_id` duy nhất theo phiên diễn tập và có cleanup/reconciliation phù hợp. Không tự tạo giao dịch tài chính/email thật khi thử phục hồi.

Chạy trên host có Python 3:

~~~bash
python3 verify_restore.py
~~~

Nếu Windows dùng Python Launcher, có thể chạy `py -3 verify_restore.py`. Không cài Python trên host? Có thể thực hiện bộ `curl`/`psql` thủ công ở mục 14, nhưng khi đánh giá PASS hãy ghi rõ từng assertion và bằng chứng. **Người học không cần chạy script này nếu chỉ muốn hiểu lý thuyết; nó minh họa kiểm thử có thể lặp lại trong CI/DR drill.**

### Tại sao kiểm thử tự động cần thêm SQL assertion?

Script đã chứng minh response API không sai, nhưng **không đếm row trực tiếp**; vẫn cần câu SQL `count(*)=1` trong mục 14.5 để xác nhận idempotency ở database. Một kiểm thử chặt hơn trong CI có thể dùng client SQL test riêng với quyền chỉ đọc và so dữ liệu với backup manifest.

## 16. Ghi kết quả RPO/RTO và quyết định PASS/FAIL

Một diễn tập có giá trị phải kết thúc bằng **biên bản đo được**, không phải cảm giác “stack đã lên”.

### 16.1. Kết thúc đồng hồ khi nghiệp vụ đã PASS

Sau khi chạy script kiểm thử và đối chiếu SQL thành công, ghi thời điểm kết thúc (POSIX):

~~~bash
RESTORE_END_UTC="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
RESTORE_END_EPOCH="$(date +%s)"

printf 'restore business verified at %s\n' "$RESTORE_END_UTC"
printf 'elapsed seconds: %s\n' \
  "$((RESTORE_END_EPOCH - RESTORE_START_EPOCH))"
~~~

Lưu ý: hai biến `RESTORE_START_EPOCH`/`RESTORE_END_EPOCH` phải tồn tại trong **cùng phiên shell** hoặc được lưu/khôi phục từ nhật ký có kiểm soát. Nếu mở terminal mới và biến start mất, phép trừ không còn có ý nghĩa. Để đo một đợt DR trên host khác, đồng bộ đồng hồ, ghi sự kiện start/finish ở hệ thống điều phối có timestamp nhất quán.

RTO quan sát được phải tính đến bước lấy image/backup/secret và thời gian khôi phục traffic được quy định trong kịch bản. Nếu bài lab chỉ tính thời gian kể từ khi đã có đủ artifact trên cùng host, ghi rõ **phạm vi đo hẹp này** và không công bố như RTO khi host mất hoàn toàn.

### 16.2. Bảng tiêu chí kiểm chứng

| Kiểm tra | Điều kiện PASS | Ví dụ FAIL đáng chú ý |
| --- | --- | --- |
| Artifact image | Đúng digest/ID của release đã phê duyệt, có thể chạy | Build lại image khác mà vẫn tự nhận “cùng version”. |
| Compose model | Đúng project/network/ports/config/secret refs | Restore dùng project/volume của source hoặc host port cũ. |
| Backup integrity | Dump không rỗng, checksum khớp, `pg_restore --list` đọc được | File bị truncate, chỉ còn metadata, upload không hoàn tất. |
| Database restore | Restore exit 0, schema version đúng, SQL đọc được records | Error extension/permission bị bỏ qua. |
| Read-after-restore | `drill-before-001` = 12900, `confirmed` | Chỉ có bảng rỗng; amount/status sai. |
| Snapshot boundary | `drill-after-backup-001` vắng mặt **đúng theo điểm backup lab** | Không có bản ghi trước backup hoặc kỳ vọng snapshot sai. |
| Write-after-restore | Tạo và xác nhận `drill-after-restore-001` | DB chỉ read-only hoặc app không còn quyền ghi. |
| Idempotency | Retry cùng ref không nhân đôi; amount khác 409 | Hai rows cho cùng business request. |
| Negative input | Amount âm bị 400 và không ghi DB | API chấp nhận giao dịch sai. |
| Database truth | SQL của restore project khớp API | API trả mock/cache hoặc đọc sai DB. |
| No source impact | Source container và source volume không bị đụng | Restore vô tình chạy `--clean` trên source DB. |
| RPO | Mức mất dữ liệu tính được và trong mục tiêu được duyệt | Snapshot cũ hơn yêu cầu hoặc không biết điểm nhất quán. |
| RTO | Thời gian đến lúc business PASS trong giới hạn mục tiêu | Chỉ đo tới lúc container healthy. |
| Security | Secrets không bị lộ, test không gửi side effects thật | Dump/credential xuất hiện trong log hoặc kho không mã hóa. |

**Các tiêu chí phải được thiết lập trước diễn tập.** Không sửa yêu cầu “phải giữ đơn trước backup” thành “chỉ cần DB start” để hợp thức hóa một lần restore lỗi.

### 16.3. Mẫu biên bản diễn tập

~~~text
DRILL_ID: drill-2026-11-30-001
SOURCE_PROJECT: recovery-source
RESTORE_PROJECT: recovery-drill
SOURCE_HOST: [định danh host đã được ẩn danh]
RESTORE_HOST: [host thử nghiệm, trùng host lab hay độc lập]
RELEASE: local/recovery-api:1.0
IMAGE_DIGEST_OR_ID: [giá trị đã xác minh]
COMPOSE_REVISION: [Git commit / artifact version]
POSTGRES_MAJOR: 16
DATABASE_BACKUP: appdb.dump
BACKUP_SHA256: [hash thực]
SNAPSHOT_POINT_UTC: [thời điểm nhất quán ước lượng/ghi nhận]
BACKUP_LOCATION: [kho mã hóa ngoài failure domain]
SECRET_REFERENCE: [tên/version, không plaintext]
RPO_TARGET: [phút]
RPO_OBSERVED_OR_BOUND: [phút, phương pháp đo]
RTO_TARGET: [giây/phút]
RTO_START_UTC: [mốc đã định]
BUSINESS_VERIFIED_UTC: [mốc business PASS]
RTO_OBSERVED: [khoảng thời gian]
CHECKS:
  - compose/model isolation: PASS/FAIL
  - pg_restore and schema: PASS/FAIL
  - pre-backup order: PASS/FAIL
  - post-backup snapshot boundary: PASS/FAIL
  - create and confirm order: PASS/FAIL
  - idempotency and validation: PASS/FAIL
  - source not modified: PASS/FAIL
  - secrets and access controls: PASS/FAIL
OVERALL: PASS/FAIL
BLOCKERS: [mô tả cụ thể, không chứa secret]
FOLLOW_UP: [owner, hành động, deadline]
~~~

Một biên bản tốt ghi cả **điều kiện không được kiểm chứng**, ví dụ “chưa thử mất toàn bộ host”, “chưa thử thay đổi PostgreSQL major version”, “chưa có WAL PITR”, “không có external object storage”. **Không mở rộng kết luận từ một lab một-DB thành bảo đảm phục hồi mọi hệ thống.**

## 17. Khi ứng dụng có nhiều volume, queue và dependency ngoài database

Lab có một named volume chứa PGDATA nên logical dump đủ để minh họa phần state chính. Ứng dụng thật thường có nhiều state sources; muốn nói **toàn bộ ứng dụng** phải lập bảng phủ sóng chúng.

| Loại state | Chiến lược sao lưu/phục hồi tham khảo | Test nghiệp vụ sau restore |
| --- | --- | --- |
| PostgreSQL | Logical dump hoặc physical/WAL PITR theo RPO/RTO | SQL + workflow create/read/update/transaction. |
| File uploads | Snapshot/tar có quiesce, versioned object storage, checksum | File được tải về, đúng hash, DB metadata khớp. |
| Redis cache | Có thể tái tạo hoặc backup nếu có state bền vững | Cache miss không làm sai nghiệp vụ; nếu dùng queue/session thì có kế hoạch riêng. |
| Broker/queue | Broker-specific backup/replication/replay và offset strategy | Job không mất/không xử lý trùng vượt mức cho phép. |
| Search index | Rebuild từ database hoặc snapshot search engine | Query tìm kiếm và phân trang đạt yêu cầu. |
| Object storage | Bucket versioning/replication/backup | Object key/checksum và quyền đọc hợp lệ. |
| TLS/certificates | Secret manager và quy trình cấp lại | HTTPS handshake, hostname, thời hạn cert hợp lệ. |
| Reverse proxy/DNS | IaC/config artifact và test ingress | Truy cập qua URL thật, không chỉ port local. |
| External payment/email | Không “restore” side effects tự động | Reconciliation, idempotency và kiểm soát phát lại. |
| Observability | Logs/metrics/traces retention ngoài host | Có cảnh báo, tìm được incident và log sau restore. |

### Tính nhất quán giữa DB và file

Ví dụ database có row:

~~~text
invoice_id = inv-001
storage_key = documents/inv-001.pdf
status = issued
~~~

Nếu snapshot SQL tại 10:00 nhưng snapshot file storage chỉ tới 09:50, restore có thể có record `issued` mà file PDF chưa tồn tại. Ngược lại, restore file mới hơn DB có thể để lại object mồ côi. Cần định nghĩa **consistent recovery point** hoặc một bước reconciliation, không coi hai lần backup độc lập là atomic.

### Hạn chế khi phục hồi queue

Ngay cả với backup DB đúng, một job đã thực hiện thanh toán rồi nhưng chưa ghi `processed` trước lúc sự cố có thể bị replay. Vì vậy kiểm thử sau phục hồi phải bao gồm **at-least-once delivery, idempotency key, outbox/inbox pattern hoặc reconciliation** nếu ứng dụng có workflow phân tán. Không dùng “container queue healthy” để kết luận không có tác vụ mất/trùng.

### Những kiểm thử nên có trong môi trường giống production hơn

Ngoài luồng đơn hàng lab, hãy chọn **một tập nhỏ luồng giá trị cao**:

- Người dùng đăng nhập hoặc xác thực hợp lệ, session/token không bị lộ.
- Tạo đơn và thanh toán thử với sandbox, có idempotency.
- Tải file đã tồn tại trước backup, kiểm tra hash/permission.
- Truy xuất dữ liệu cũ từ DB qua API, không chỉ query trực tiếp.
- Gửi message và xác minh consumer xử lý đúng một cách nghiệp vụ.
- Tạo mới dữ liệu sau phục hồi rồi đọc lại qua đường đi công khai.
- Kiểm tra role không có quyền thì bị từ chối, không chỉ test account admin.
- Kiểm tra metrics/logging/alerting có tín hiệu khi phát sinh lỗi giả lập.

Các phép thử này phải dùng **test fixtures**, tài khoản/tenant được kiểm soát và các dịch vụ sandbox, tránh phát sinh email, thông báo, thanh toán hoặc thay đổi hợp đồng thật trên môi trường production.

## 18. Runbook an toàn cho diễn tập phục hồi định kỳ

### Trước diễn tập

1. Chốt **mục tiêu RPO/RTO, phạm vi dữ liệu và kịch bản sự cố**: mất container, mất volume, mất host, hay mất cả vị trí lưu trữ?
2. Xác định chủ sở hữu môi trường nguồn/đích, quyền truy cập Docker Engine, quyền dùng backup và secrets.
3. Lập inventory image digests, Compose revisions, env/config files, named volumes, external dependencies và backup chain.
4. Xác nhận backup đã đi **ra ngoài failure domain**, có checksum/integrity, mã hóa và retention.
5. Chuẩn bị host/VM/project phục hồi **khác nguồn**; chặn lệnh destructive nhầm target.
6. Chuẩn bị dữ liệu sentinel/test tenant và bộ kiểm thử nghiệp vụ định lượng.
7. Dự trù disk/CPU/RAM cho cả image tar, dump tạm, restored database và test.
8. Đặt cơ chế quan sát thời gian phục hồi và nơi lưu báo cáo an toàn.

### Trong diễn tập

~~~mermaid
flowchart TD
    A["Xác nhận scope, RPO/RTO<br/>và authorization"]
    B["Inventory + hash backup<br/>image/config/secrets"]
    C{"Đích độc lập và trống?"}
    D["Dừng: chọn project/host mới,<br/>không overwrite"]
    E["Recreate project/network/DB"]
    F["Restore DB và volumes liên quan<br/>theo chiến lược nhất quán"]
    G["SQL/schema verification"]
    H{"DB và artifact đúng?"}
    I["Điều tra, không khai PASS"]
    J["Start API bằng image/config<br/>đúng release"]
    K["Health + end-to-end<br/>business & negative tests"]
    L{"RPO/RTO và luồng nghiệp vụ đạt?"}
    M["PASS + evidence + follow-up"]
    N["FAIL + root cause + action"]
    A --> B --> C
    C -->|"Không"| D
    C -->|"Có"| E --> F --> G --> H
    H -->|"Không"| I
    H -->|"Có"| J --> K --> L
    L -->|"Có"| M
    L -->|"Không"| N
~~~

Khi gặp lỗi, **giữ nguyên chứng cứ**, phân loại lỗi backup, image, secret, DB, permission, schema, application hoặc network. Không sửa ngầm dữ liệu source để “cho restore dễ thành công”.

### Sau diễn tập

- Ghi các bước thực tế, command context, thời gian và deviations so với runbook dự kiến.
- Lưu kết quả SQL/HTTP/healthcheck đã được redact, checksum và image IDs/digests có quyền thích hợp.
- Ghi **RPO/RTO quan sát được**; nếu FAIL, tạo hành động có owner và ngày hoàn thành.
- Ghi test nào chưa được chạy vì thiếu quyền, môi trường hoặc dữ liệu.
- Chỉ dọn project thử nghiệm sau khi đã xác nhận đúng project và giữ đủ evidence.
- Lên lịch diễn tập tiếp theo khi có thay đổi schema, backup tool, Engine/Compose version, secrets hoặc release architecture.

**Thực hành thường xuyên** quan trọng hơn một lần diễn tập “thành công” cách đó hai năm. Mỗi lần migration DB, đổi app contract, đổi secret store hoặc bổ sung volume/upload pipeline đều có thể tạo điểm lỗi mới.

## 19. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Khả năng nguyên nhân | Bằng chứng và hướng xử lý |
| --- | --- | --- |
| `pg_restore --list` không đọc được dump | File corrupt/truncated, không đúng format, copy binary sai | Checksum, kích thước, output `pg_dump`; tạo backup mới, không dùng file hỏng. |
| `pg_restore --exit-on-error` thất bại | Role/extension/owner/schema/version/permission | Đọc SQL error, PostgreSQL logs, target DB identity. |
| Dump restore vào DB nhưng thiếu table | Dump sai database, filter object, backup trước khi schema tạo | `pg_restore --list`, schema_version, source DB inventory. |
| API healthy nhưng không thấy đơn trước backup | Đang đọc DB khác, restore sai snapshot, mock cache | SQL trên đúng target + business reference. |
| Source mất dữ liệu sau thử restore | Đã dùng nhầm `-p recovery-source` hoặc overwrite volume nguồn | Dừng thao tác, xử lý incident/backup; thêm guardrail target. |
| Restore project tranh host port 18081 | Shell env override `restore.env` hoặc dùng sai file | `config`/`port`, env precedence, host binding. |
| DB container chạy nhưng API health 503 | Wrong secret, schema, credentials, DB_USER, DNS, app image | Logs an toàn, SQL role, secret target, network. |
| API image tag đúng nhưng code khác | Mutable tag hoặc rebuild image | So digest/ID với release record, không tự build lại. |
| PostgreSQL role app không đăng nhập được | Password file không khớp DB đã khởi tạo, secret missing | Kiểm tra secret reference, SQL role, rotation policy. |
| `/health` PASS nhưng `/orders` 500/503 | Role thiếu quyền ghi, schema mismatch, logic lỗi | End-to-end write/read test, SQL permissions/logs. |
| Đơn sau backup không có trên restore | Snapshot cũ hơn sự kiện — **đúng lab** | Xác định RPO thực tế; nếu ngoài mục tiêu thì FAIL. |
| Đơn trước backup không có | Snapshot sai hoặc restore thất bại | Restore artifact manifest và SQL assertions; FAIL. |
| Retry tạo trùng đơn | Thiếu unique constraint/idempotency, logic thay đổi | SQL `COUNT(*)`, request ID, transactional design. |
| Số tiền sai sau restore | Data corruption, parse/serialization, sai dataset | So record trước backup, dump/checksum, SQL trực tiếp. |
| API read hoạt động nhưng write fail | Read-only role/volume/DB, disk full | Test POST+confirm và kiểm tra PostgreSQL logs. |
| Image/DB restore đúng nhưng file upload thiếu | File volume/object storage không được backup | Inventory persistent state và kiểm tra cross-system consistency. |
| Docker Desktop restore rất chậm | VM disk/IO, image tar lớn, CPU/RAM giới hạn | Đo từng bước RTO, storage capacity, host/VM metrics. |
| Dung lượng không đủ khi pg_dump vào `/tmp` | Writable layer/host disk thiếu chỗ | Chọn streaming/off-host backup, dung lượng và cleanup có kiểm soát. |
| `docker compose config -q` PASS nhưng db.ports mở ra host | Cấu hình hợp lệ không có policy bảo mật | Kiểm tra final model, published ports, firewall/ingress. |
| Chạy `down --volumes` xóa PostgreSQL | Hiểu nhầm cleanup và recovery | Chỉ dọn lab được xác minh; restore từ backup nếu có. |
| Backup chỉ ở cùng host bị mất khi host hỏng | Không tách failure domain | Copy off-host, mã hóa, thử từ host/VM độc lập. |
| Mất credential secret khi chuyển host | Bí mật chỉ tồn tại ở source disk/local shell | Secret manager, recovery access plan, rotation có kiểm thử. |
| RTO được ghi ngắn bất thường | Chỉ đo thời gian `pg_restore` | Đo từ mốc đã chọn tới lúc business tests PASS, ghi phạm vi. |
| CI báo PASS dù script assertion fail | Không kiểm tra exit code hoặc làm mất mã lỗi khi cleanup | Fail-fast, giữ original status và artifact/report. |
| Dùng DB backup cũ cho image mới | Schema/app/data compatibility chưa kiểm tra | Release manifest và migration compatibility matrix. |

### Quy trình chẩn đoán tầng nào sai?

~~~text
1. BACKUP ARTIFACT
   checksum, format, image, config, secret refs
2. TARGET ISOLATION
   host/context, project name, volume, network, port
3. DATABASE
   pg_restore exit, schema, row counts, SQL permissions
4. APPLICATION
   image digest, env, DB secret, logs, healthcheck
5. BUSINESS FLOW
   read-after-restore, write, confirm, idempotency, negatives
6. OBJECTIVE
   RPO/RTO thực đo so với mục tiêu và phạm vi khôi phục
~~~

**Không chuyển một lỗi DB schema thành “lỗi Docker networking” chỉ vì API trả 503.** Đọc bằng chứng theo thứ tự từ backup đến dữ liệu, ứng dụng và nghiệp vụ.

## 20. Dọn môi trường diễn tập nhưng giữ nguồn và bằng chứng

Sau khi đã lưu báo cáo và các kiểm thử đạt/không đạt được ghi nhận, có thể dừng project restore:

~~~bash
docker compose -p recovery-drill --env-file restore.env down
docker compose -p recovery-source ps -a
docker volume ls --filter "label=com.docker.compose.project=recovery-drill"
docker volume ls --filter "label=com.docker.compose.project=recovery-source"
~~~

`down` thông thường xóa container và network của **project đích**, nhưng giữ named volume `db_data`. Điều này phù hợp nếu còn cần forensic/debug hoặc chạy lại assertion trên cùng dữ liệu restore.

Chỉ khi toàn bộ project `recovery-drill` được xác minh là **lab tạm không cần giữ**, người có quyền mới cân nhắc một quy trình xóa volume của riêng project đó. **Không chạy lệnh xóa volumes theo phản xạ**, và tuyệt đối không nhầm `-p recovery-source` với `-p recovery-drill`. Khi có project chung trên một Engine, sử dụng labels/project IDs và kiểm tra danh sách resource trước thao tác phá hủy.

**Không xóa `./backups/appdb.dump` ngay sau buổi diễn tập** nếu artifact cần giữ theo retention/audit. Đồng thời tránh giữ backup chứa dữ liệu nhạy cảm trên laptop hoặc share không mã hóa. Sau lab, file backup được xử lý theo chính sách dữ liệu và quyền sở hữu cụ thể.

### Về cách khôi phục trên host khác

Diễn tập hai project cùng một host chứng minh nhiều bước **đúng về mặt cấu hình và dữ liệu**, nhưng chưa kiểm thử:

- Mất hoàn toàn local image cache và local named volumes.
- Lấy image/secret/backup từ kho ngoài host khi network chậm hoặc bị gián đoạn.
- Quyền truy cập registry/secret manager sau khi source host không còn.
- Mount permissions, filesystem, Docker Engine/Compose version trên host khác.
- Firewall, DNS/TLS, ingress và external callbacks ở địa chỉ mới.
- Năng lực compute/disk đủ chịu tải tương đương production.

Với yêu cầu DR nghiêm túc, **phải có thêm diễn tập trên host/VM riêng** theo chính sách tổ chức; không tự công bố “đã thử host-loss recovery” chỉ dựa vào lab hai Compose project cùng Engine.

## 21. Checklist chấp nhận phục hồi toàn bộ ứng dụng

~~~text
[ ] Kịch bản và RPO/RTO đã định nghĩa trước khi thực hiện.
[ ] Inventory đầy đủ image, config, volume, secret, network và external state.
[ ] Có release manifest/digest và config revision được xác minh.
[ ] Backup logic/physical chọn đúng theo loại dữ liệu và RPO/RTO.
[ ] Artifact có checksum/integrity, encryption, ACL và retention.
[ ] Ít nhất một bản sao backup ngoài failure domain host nguồn.
[ ] Secret manager/restore credentials có quyền tối thiểu và kế hoạch rotation.
[ ] Project/host restore độc lập; không đụng source volume/data.
[ ] Đã xác minh host port khác, network/volume names đúng.
[ ] Không có external side effects thật trong test (email/payment).
[ ] pg_restore exit 0, schema version và SQL data đúng.
[ ] Image API/container khớp release artifact đã lưu.
[ ] Healthcheck và readiness PASS nhưng chưa dùng làm kết luận cuối.
[ ] Đọc record trước backup đúng ID/amount/status.
[ ] Snapshot boundary sau backup đúng RPO đã chấp nhận.
[ ] Tạo giao dịch mới và xác nhận thành công sau restore.
[ ] Retry cùng request_id không tạo giao dịch trùng.
[ ] Amount conflict và input invalid bị từ chối đúng.
[ ] Kiểm tra dữ liệu DB trực tiếp khớp response API.
[ ] Đã kiểm thử upload/queue/object store nếu hệ thống thật có.
[ ] RTO tính đến business PASS theo điểm bắt đầu đã thống nhất.
[ ] Có log/metrics và bằng chứng đã redact.
[ ] Có biên bản PASS/FAIL, blockers, owner và follow-up.
[ ] Cleanup không xóa source volume hay backup artifact ngoài ý muốn.
[ ] Đã lên lịch kiểm thử trên host độc lập nếu cần xác nhận host-loss DR.
~~~

## 22. Bài tập thực hành

**Bài 1 — Phân biệt backup và recovery.** Vì sao có `appdb.dump` và thấy container `healthy` vẫn chưa đủ để tuyên bố phục hồi toàn bộ ứng dụng?

**Bài 2 — Inventory.** Với API + PostgreSQL + uploads + queue + reverse proxy, lập bảng các thành phần state cần backup và config/image/secret cần giữ.

**Bài 3 — RPO.** Backup nhất quán lúc 10:00, mất host 10:12, chỉ có snapshot 10:00. Dữ liệu khoảng nào có thể mất? Nếu RPO yêu cầu 5 phút, kế hoạch đạt không?

**Bài 4 — RTO.** Một cuộc diễn tập lấy artifact 6 phút, restore DB 12 phút, start API 2 phút và chạy business tests 4 phút. Vì sao RTO không chỉ là 12 phút?

**Bài 5 — Dựng lab.** Tạo Compose, Dockerfile, SQL init, Python API, `.env`, `restore.env` và secret. Chạy `config -q` cho cả source/restore để kiểm tra project/ports/volumes tách biệt.

**Bài 6 — Tạo sentinel.** Tạo và xác nhận `drill-before-001` với amount 12900 trên source. Trước khi backup, kiểm tra cả HTTP và SQL.

**Bài 7 — Backup custom format.** Dùng `pg_dump -Fc` trong DB container, `pg_restore --list` và `docker cp` để lấy dump ra host. Vì sao không nên copy PGDATA từ database đang ghi?

**Bài 8 — Kiểm tra integrity.** Tính SHA-256 cho dump. Checksum chứng minh điều gì, còn thiếu gì về tính đầy đủ, authenticity và khả năng restore?

**Bài 9 — Backup ngoài host.** Nếu `backups/appdb.dump` nằm trên cùng ổ với Docker host nguồn, sự cố nào khiến backup vẫn mất? Đề xuất encryption và replication/retention phù hợp.

**Bài 10 — Image artifact.** Phân biệt local image tag, image ID và registry digest. Vì sao restore cần đúng image release thay vì rebuild source hiện tại tùy tiện?

**Bài 11 — RPO sentinel.** Sau backup tạo `drill-after-backup-001` trên source, rồi restore dump sang project khác. Bản ghi nào phải có/vắng? Nếu nghiệp vụ không chấp nhận thiếu record sau backup thì cần thay đổi gì?

**Bài 12 — Target guardrail.** Lệnh `pg_restore --clean --if-exists` có thể phá dữ liệu khi chạy nhầm project. Thiết kế bước xác nhận host/project/DB/volume để ngăn nhầm source.

**Bài 13 — Phục hồi DB.** Dùng `docker cp` chuyển dump vào DB restore, chạy `pg_restore --exit-on-error` rồi xác minh `schema_version=1` và dữ liệu orders qua SQL.

**Bài 14 — Bật API sau DB.** Vì sao nên khởi động DB và restore xong rồi mới bật API để nhận ghi? `depends_on.service_healthy` có thay được việc đó không?

**Bài 15 — Đọc dữ liệu cũ.** Kiểm tra API restore trả `drill-before-001` đã confirmed, amount 12900. Tại sao chỉ `SELECT count(*)` chưa đủ?

**Bài 16 — Ghi dữ liệu mới.** Tạo/xác nhận `drill-after-restore-001` trên restore. Những lớp nào đã được kiểm tra khi HTTP+SQL đều đúng?

**Bài 17 — Idempotency.** Gửi hai lần POST cùng request_id và amount, rồi gửi request_id đó với amount khác. Kỳ vọng code HTTP và số rows ra sao?

**Bài 18 — Negative tests.** Khi `amount_cents=-7`, API phải trả gì? Vì sao test từ chối dữ liệu sai là một phần xác nhận recovery?

**Bài 19 — Script kiểm thử.** Chạy `verify_restore.py` và kiểm tra exit code. Những assertions nào script chưa bao phủ, cần thêm SQL/permission check nào?

**Bài 20 — Không có Python trên host.** Thiết kế một kiểm thử tương đương bằng `curl` và `psql` trên các container mà vẫn ghi được HTTP status, business fields và SQL rows.

**Bài 21 — Volume upload.** Database được backup lúc 10:00 nhưng file uploads lúc 09:50. Nêu tình huống record DB trỏ tới file không tồn tại và cách phối hợp consistency.

**Bài 22 — PostgreSQL globals.** Vì sao một `pg_dump -Fc -d appdb` không tự gồm tất cả roles, tablespaces và DB khác? Khi nào cần bổ sung backup globals/cluster strategy?

**Bài 23 — PITR.** Khi RPO nhỏ hơn chu kỳ full dump, WAL archiving/PITR giải quyết điều gì? Vì sao phải thử backup chain và recovery timeline?

**Bài 24 — Secrets.** Nếu host nguồn mất và secret chỉ nằm ở file local chưa có bản sao an toàn, API restore sẽ ra sao? Làm thế nào để có quyền restore mà không lưu plaintext trong Git?

**Bài 25 — CI.** Thiết kế pipeline phục hồi vào project/host test riêng: provision, restore, integration tests, lưu logs/metrics đã redact, cleanup và trả FAIL khi có assertion lỗi.

**Bài 26 — RTO thực tế.** Tại sao diễn tập cùng host với image và dump đã nằm sẵn có thể đo RTO thấp hơn nhiều so với mất host hoàn toàn? Cần thử thêm điều gì?

**Bài 27 — Side effects.** Nếu khôi phục queue dẫn tới gửi lại email/thanh toán cũ, cần những cơ chế idempotency/reconciliation nào trước khi chuyển traffic thật?

**Bài 28 — Host security.** Một đội đề xuất mount `/var/run/docker.sock` vào app để tự restore volume. Rủi ro gì xảy ra? Phân tách quyền backup/restore thế nào?

**Bài 29 — Sự cố đĩa.** Host gần đầy, người vận hành muốn `docker compose down --volumes` để giải phóng chỗ rồi restore. Giải thích tác động mất dữ liệu và cách điều tra an toàn hơn.

**Bài 30 — Runbook hoàn chỉnh.** Viết kế hoạch diễn tập có mục tiêu RPO/RTO, manifest backup, phương án host khác, target guardrails, kiểm tra schema + nghiệp vụ + negative paths, report PASS/FAIL và biện pháp sau diễn tập.

**Tiêu chí đạt:** bạn xác định đầy đủ image/config/secrets/data/network và các dependency cần phục hồi; biết backup nhất quán bằng công cụ DB thay vì tar nóng PGDATA; tạo môi trường restore độc lập với source; kiểm tra dump bằng checksum và restore thực; xác minh **đơn cũ, đơn mới, trạng thái xác nhận, idempotency và dữ liệu âm bị từ chối**; tính RPO/RTO đúng phạm vi, nhận biết thiếu dữ liệu sau snapshot; và biết vì sao một lab hai project cùng host chưa thay thế hoàn toàn diễn tập mất host.

## Ghi nhớ

**Diễn tập phục hồi toàn bộ ứng dụng Docker Compose chỉ thành công khi có thể chạy lại đúng release và xác nhận luồng nghiệp vụ trên dữ liệu đã khôi phục.** Hãy giữ image digest, Compose/config revision, secret references, bản backup database và mọi volume/file state cần thiết trong kho an toàn ngoài host. Phục hồi trên project/host riêng; kiểm tra kỹ tên project, volume và DB trước lệnh `pg_restore --clean`. Sau khi nạp dữ liệu, đừng dừng ở `up --wait` hay `/health`: phải đọc đúng đơn trước backup, tạo/xác nhận đơn mới, thử request lặp và input sai, rồi đối chiếu với SQL. Ghi **RPO theo điểm snapshot** và **RTO đến lúc business PASS**, không che kết quả không đạt. Đối với ứng dụng có queue, uploads hay external side effects, cần bảo đảm consistency/replay riêng. Không xóa named volume PostgreSQL hoặc in secrets ra log chỉ để buổi diễn tập “xanh”; một bản backup được tin cậy là bản đã **phục hồi được, kiểm chứng được và được lưu giữ đúng failure domain**.




