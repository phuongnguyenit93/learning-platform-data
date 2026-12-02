# Sao lưu và phục hồi

## Phân biệt quay lui image với khôi phục dữ liệu sau migration

Khi cập nhật ứng dụng Docker Compose, một lần triển khai thường thay đổi **hai loại trạng thái độc lập**:

1. **Ứng dụng**: image, command, environment, service definition và container được tạo từ image đó.
2. **Dữ liệu**: schema, bản ghi, transaction, file và volumes của PostgreSQL/Redis hoặc dịch vụ lưu trữ khác.

Vì vậy, **quay lui image** (đưa service về image ứng dụng cũ) **không đồng nghĩa khôi phục database**. Docker Compose có thể tạo lại container API từ image v1, nhưng những câu SQL migration đã commit trong PostgreSQL vẫn nằm trong database volume; những bản ghi mà app v2 vừa ghi cũng không tự biến mất.

Ngược lại, **khôi phục database từ backup trước migration** có thể đưa schema và dữ liệu về thời điểm snapshot cũ, nhưng **không tự đổi image ứng dụng** đang chạy. Nếu image v2 cần cột vừa thêm bởi migration mà database bị restore về schema v1, API v2 có thể không khởi động đúng hoặc trả lỗi truy vấn. Khôi phục backup cũ cũng có thể **làm mất các giao dịch được ghi sau thời điểm backup**.

Bài học thuộc chương **Sao lưu và phục hồi**, module **DEVOPS_DOCKER_COMPOSE**: khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường, healthcheck, phụ thuộc, secrets và dữ liệu bền vững; tạo stack phát triển/kiểm thử tích hợp có thể tái tạo và xử lý sự cố runtime. Chủ đề trực tiếp là **phân biệt quyết định rollback image với quyết định restore dữ liệu sau migration**, không thực hiện khôi phục phá hủy trên database thật.

> **Nguyên tắc cần nhớ:** Rollback image thay **mã chương trình đang chạy**; restore database thay **trạng thái dữ liệu**. Chúng là hai thao tác khác nhau, có rủi ro, điểm kiểm chứng và điều kiện tương thích riêng. Không dùng **docker compose down -v** hoặc xóa volume làm cách “rollback database”.

### 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **image rollback**, **container recreate**, **schema migration rollback**, **database restore** và **point-in-time recovery (PITR)**.
2. Hiểu lý do **docker compose restart** không tự áp dụng image mới/cũ và **docker compose up** không tự đảo ngược database migration.
3. Xác định điều kiện **backward-compatible schema** khi quay từ image v2 về v1.
4. Giải thích nguy cơ khi migration **DROP/RENAME column**, thay kiểu dữ liệu, cập nhật hàng loạt hoặc loại bỏ thông tin không thể tạo lại.
5. Tạo **backup trước migration** bằng PostgreSQL **pg_dump -Fc** và sao chép binary archive ra ngoài container.
6. Kiểm tra tính đọc được và phạm vi của backup; hiểu vì sao **backup artifact chưa qua restore drill** chưa đủ bảo đảm khôi phục.
7. Vận hành lab có **PostgreSQL, API image v1/v2** và một **restore_db** độc lập trên Docker Compose.
8. Thực hiện migration thêm cột tương thích, triển khai image v2, ghi dữ liệu mới, rồi quay về image v1 mà không làm mất dữ liệu.
9. Restore **pre-migration backup** vào database riêng, kiểm chứng schema v1 và số bản ghi cũ.
10. So sánh tình trạng **live DB vẫn v2** với **restored DB v1**, tính tác động RPO của những giao dịch sau backup.
11. Chọn **rollback app**, **fix forward**, **data repair**, **restore/PITR** dựa trên sự cố thực tế thay vì một mệnh lệnh chung.
12. Lập runbook về cửa sổ bảo trì, writer freeze, backup, compatibility, kiểm chứng và giao tiếp sự cố.

### 2. Năm cơ chế thường bị nhầm

| Thao tác | Cái gì thay đổi? | Cái gì **không** tự thay đổi? | Ví dụ |
|---|---|---|---|
| **Rollback image** | API container chạy image/release cũ | Volume DB, schema, records và migration history | app v2 → app v1 |
| **Recreate container** | Container process, config, image được áp dụng lại | Named volume vẫn tồn tại trừ khi có thao tác xóa riêng | docker compose up -d app |
| **Rollback migration logic** | SQL/schema/data nếu có script đảo ngược an toàn | App image không tự được quay về | DROP cột vừa thêm, chỉ nếu không mất dữ liệu cần giữ |
| **Restore database backup** | DB được xây lại từ snapshot/backup | App image và traffic routing không tự đổi | pg_restore pre_v2.dump |
| **PITR** | DB được phục hồi tới một điểm thời gian/LSN khả thi từ base backup + log | Image/Compose config không tự đổi | Phục hồi PostgreSQL đến trước transaction lỗi |

Một migration trong **transaction chưa commit** có thể được **ROLLBACK** ở cấp SQL; sau khi **COMMIT**, việc triển khai image cũ **không thể hoàn tác transaction đó**. Một migration đảo ngược bằng SQL mới cũng không chắc thu hồi được thông tin đã mất do thao tác phá hủy.

**Khác biệt trọng tâm:** Image là artifact có thể thay đổi qua Compose; database là trạng thái có vòng đời độc lập gắn với volume, backup và transaction log.

### 3. Tại sao Docker Compose không rollback database?

Ví dụ service:

~~~yaml
services:
  app:
    image: registry.example.org/team/app:v2
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
~~~

Sau khi migration v2 chạy thành công trong **db**, database volume **db_data** có schema/dữ liệu v2. Nếu chỉ thay app image reference thành **v1** rồi chạy:

~~~bash
docker compose up -d --no-deps app
~~~

Compose có thể tạo lại API container với image cũ nếu cấu hình/image thay đổi, nhưng nó **không chạy reverse SQL migration**, **không tự restore backup** và **không xóa db_data**. Database vẫn ở trạng thái đã được migration.

**Cờ --no-deps** chỉ phù hợp khi DB/service phụ thuộc đã chạy và được xác minh sẵn sàng; nó không bảo đảm DB có schema tương thích với image mới/cũ.

Ngược lại, **docker compose restart app** chỉ restart container app hiện có; không phải cách chắc chắn để đổi image/config/environment. Muốn áp dụng release mới/cũ từ Compose, phải kiểm tra model hiệu lực và tạo lại container khi cần.

### 4. Ma trận tương thích app và database

Ta gọi **v1** là API cũ chỉ dùng hai cột **id, email**, và **v2** là API mới dùng thêm **display_name**.

| App image | DB schema | Kết quả kỳ vọng | Ghi chú |
|---|---|---|---|
| **v1** | **v1**: id, email | **Hoạt động** | Trạng thái trước migration |
| **v2** | **v1**: chưa có display_name | **Có thể lỗi** | Code v2 query cột chưa tồn tại |
| **v2** | **v2 additive**: thêm display_name nullable | **Hoạt động** | Đã expand schema |
| **v1** | **v2 additive**: vẫn giữ id, email | **Hoạt động** | Image rollback không cần data restore |
| **v1** | **v2 breaking**: email bị drop/rename | **Lỗi** | Image rollback một mình không đủ |
| **v2** | DB được restore về **v1** | **Có thể lỗi** | Image v2 yêu cầu migration phải chạy lại theo kế hoạch |

**Tương thích là thuộc tính thực của code + SQL schema + dữ liệu**, không phải bảo đảm của một số phiên bản. Với migration phức tạp, cần cả test đọc/ghi, defaults, constraints, indexes, triggers, views và dependency khác.

### 5. Expand–migrate–contract để giữ đường quay lui

Một chiến lược cập nhật database có thể chia thành ba pha:

~~~mermaid
flowchart LR
    A["Schema v1<br/>app v1"] --> B["EXPAND<br/>thêm cột nullable"]
    B --> C["Deploy app v2<br/>đọc/ghi schema mới"]
    C --> D["MIGRATE DATA<br/>backfill, dual-write khi cần"]
    D --> E["CONTRACT<br/>bỏ cột cũ sau khi an toàn"]
    C -->|"Rollback image nếu tương thích"| B
    E -. "Không mặc định rollback app v1" .-> C
~~~

Trong pha **expand**, tránh phá những cột/ràng buộc mà app v1 còn cần. Có thể thêm cột nullable, backfill dữ liệu, bảo đảm app v1 tiếp tục đọc/ghi được và dùng feature flag/dual-read/dual-write khi thiết kế cần.

Trong pha **contract**, ví dụ **DROP COLUMN email** sau khi các consumer đã chuyển đi, app v1 không còn đường quay lui đơn giản. Contract cần được coi là một thay đổi có cửa sổ và quyết định rủi ro riêng; không nên ghép mù vào cùng deployment với image mới.

**SQL DDL PostgreSQL có tính transaction ở nhiều thao tác**, nhưng một migration đã commit không được “undo” chỉ bằng thay tag ứng dụng. Một ALTER TABLE lớn cũng có thể giữ lock và ảnh hưởng traffic; cần review locking, thời gian chạy và backup.

### 6. Recovery Point Objective, Recovery Time Objective và sự mất giao dịch

**RPO — Recovery Point Objective** là mức mất dữ liệu theo thời gian tối đa được chấp nhận đối với một tình huống phục hồi. **RTO — Recovery Time Objective** là khoảng thời gian khôi phục dịch vụ được chấp nhận.

Giả sử:

~~~text
09:00 — backup trước migration
09:10 — migration v2 commit
09:20 — app v2 nhận một đơn hàng mới
09:40 — phát hiện app bug
09:50 — phục hồi backup 09:00
~~~

Nếu chỉ restore backup **09:00**, bản ghi ở **09:20** không có trong snapshot và có nguy cơ bị mất khi thay database live. Tác động thực tế phụ thuộc toàn bộ các writes sau backup, không chỉ một đơn hàng minh họa. Một backup dạng **pg_dump -Fc** không tự cho khả năng recovery tới **09:19** bằng WAL; muốn PostgreSQL PITR cần thiết kế **base backup + continuous WAL archiving** và restore process tương thích.

**Image rollback lúc 09:40**, nếu schema vẫn tương thích và dữ liệu không hỏng, có thể giữ nguyên bản ghi 09:20. Vì vậy việc **restore DB cũ chỉ vì app có lỗi** có thể tạo mất dữ liệu không cần thiết.

### 7. Bảng chọn hành động khi phát hiện lỗi sau migration

| Tình huống | Hướng ưu tiên để đánh giá | Cảnh báo |
|---|---|---|
| App v2 lỗi logic, schema v2 vẫn tương thích v1, dữ liệu không bị hỏng | **Rollback image v1** | Cần kiểm tra dữ liệu đã được v2 ghi vẫn được v1 chấp nhận |
| App v2 lỗi nhỏ, rollback image v1 không tương thích DB mới | **Fix forward** app/schema hoặc restore có kế hoạch | Không đưa image v1 lên DB mà code không hiểu |
| Migration thất bại khi transaction chưa commit | Để transaction rollback, kiểm tra DB state và rerun kế hoạch | Không suy schema đã quay về nếu migration gồm bước ngoài transaction |
| Migration đã commit và làm hỏng dữ liệu | **Data repair, restore/PITR** tùy RPO/RTO | Cần cô lập writers, đánh giá giao dịch mới |
| Backup tồn tại nhưng chưa thử restore | **Restore drill trên instance riêng** | Không ghi đè live DB trước khi xác minh archive |
| Image v2 vẫn chạy nhưng DB được restore về schema v1 | Chuyển app về phiên bản tương thích hoặc reapply migration theo kế hoạch | Restore không tự đổi app image |
| Container DB bị recreate, volume vẫn còn | Không phải restore | Named volume được giữ, phải đánh giá DB cụ thể |

### 8. Ranh giới trách nhiệm của Compose, migration tool và backup tool

**Docker Compose** quản lý service/container/network/volume và truyền env/secrets. Nó hỗ trợ healthcheck/dependencies lúc startup, nhưng không tự bảo đảm schema DB đã đúng hay migration an toàn.

**Migration tool** (Alembic, Flyway, Liquibase, Rails migrations hoặc SQL có kiểm soát) quản lý version schema, ordering và lịch sử thay đổi. Migration cần có cơ chế khóa/chạy một lần, tránh mọi API replica cùng chạy migration lúc khởi động.

**Backup tool** (pg_dump, pg_basebackup/WAL archive, snapshot được thiết kế nhất quán, giải pháp DB chuyên dụng) tạo khả năng phục hồi dữ liệu. Nó có các yếu tố retention, encryption, restore validation và off-host storage.

**Ứng dụng** phải có chiến lược tương thích code/schema, timeout, retry, transaction và xử lý lỗi. Healthcheck **database ready** không đồng nghĩa **schema ở đúng version**. Trong production có thể dùng một **one-shot migration job** riêng với điều kiện **service_completed_successfully** trước khi app v2 khởi tạo; dù vậy, việc migration thành công vẫn phải được kiểm chứng theo schema/data.

### 9. Cảnh báo trước bài thực hành

Phần lab dưới đây chỉ dùng **dữ liệu mẫu vô hại**, local host ports **127.0.0.1**, Docker volumes riêng và image demo. **Không chạy các lệnh pg_restore, DROP hoặc down -v trên production database**. Không kết nối bài lab tới DB có dữ liệu khách hàng hoặc credential thật.

Các mục tiêu của lab là:

1. Đứng ở trạng thái **app image v1 + schema v1** với 2 tài khoản mẫu.
2. Tạo **backup PostgreSQL custom format** trước thay đổi.
3. Chạy migration **additive** thêm **display_name**, rồi triển khai image v2.
4. Ghi tài khoản thứ ba trên v2.
5. Quay image API về v1 và chứng minh **database vẫn có 3 records + cột mới**.
6. Restore backup vào **restore_db riêng**, dùng **recovery_app v1** và chứng minh database khôi phục chỉ có **2 records + schema v1**.
7. So sánh những gì được giữ khi rollback image với những gì mất khi restore snapshot cũ.

Lab tập trung vào cơ chế kỹ thuật; sản phẩm thật cần phương án backup/off-host, writer freeze, PITR, secret manager và phê duyệt trước restore.

### 10. Điều kiện và cấu trúc lab

Cần Docker Engine/Compose plugin v2 hiện đại, terminal, editor, dung lượng đủ cho hai PostgreSQL named volumes và Internet lần đầu để tải image/cài Python dependency. Các ví dụ có thể chạy trên Linux/macOS và Docker Desktop; **các lệnh shell tạo thư mục** dưới đây dùng POSIX shell. Với Windows PowerShell, tạo thư mục bằng File Explorer hoặc cmdlet tương đương.

Kiểm tra:

~~~bash
docker version
docker compose version
docker info
~~~

Tạo cấu trúc:

~~~text
image-vs-data-recovery-lab/
├── compose.yaml
├── .env
├── .gitignore
├── app/
│   ├── Dockerfile
│   └── app.py
├── db/
│   ├── init/
│   │   └── 001_accounts.sql
│   └── migrations/
│       └── 002_expand.sql
└── backups/
    └── (để trống trước khi sao lưu)
~~~

**Chỉ chạy các lệnh Compose ở dưới từ thư mục image-vs-data-recovery-lab.** Sử dụng project name tường minh **restore-lab** cho tất cả các thao tác. Không tạo tên container hay volume external cố định. Một project name mới ở lần thực hành sau giúp bạn không vô tình dùng lại database cũ.

Tạo **.gitignore**:

~~~gitignore
.env
backups/
*.dump
__pycache__/
~~~

Trong lab **.env** chỉ chứa image tag và một password **giả dùng cho test**, nhưng vẫn nên giữ ngoài Git để thực hành thói quen bảo mật. **Không sử dụng password minh họa này ở bất kỳ mạng hay hệ thống thật nào**.

### 11. Cấu trúc data schema v1 và migration v2

Tạo **db/init/001_accounts.sql**:

~~~sql
CREATE TABLE public.accounts (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email text NOT NULL UNIQUE
);

INSERT INTO public.accounts (email) VALUES
    ('alice@example.test'),
    ('bob@example.test');
~~~

Đây là schema v1, có **2 records** và các cột **id, email**. Đường dẫn **/docker-entrypoint-initdb.d** của PostgreSQL official image chỉ xử lý init scripts khi **PGDATA chưa được khởi tạo**; **docker compose restart db** hoặc recreate container dùng lại named volume **không chạy lại các script init này**.

Tạo migration **db/migrations/002_expand.sql**:

~~~sql
BEGIN;

ALTER TABLE public.accounts
    ADD COLUMN IF NOT EXISTS display_name text;

UPDATE public.accounts
SET display_name = split_part(email, '@', 1)
WHERE display_name IS NULL;

COMMIT;
~~~

Tác dụng:

- Thêm cột **display_name nullable**, giữ nguyên **email** để API v1 vẫn query được.
- Backfill tên từ phần trước dấu **@** cho records hiện tại.
- Gói DDL và UPDATE trong một PostgreSQL transaction, giúp lỗi trước COMMIT rollback các thay đổi nằm trong transaction.
- **IF NOT EXISTS** không có nghĩa migration luôn an toàn để chạy lặp trong mọi tình huống; cần migration history/locking trong môi trường thực.

**Không cần hoặc không nên DROP email trong migration này.** Nếu bỏ cột email, API v1 không còn tương thích và rollback image không đủ.

### 12. API v1/v2: cùng code source nhưng image artifact khác

Lab dùng Python HTTP app và PostgreSQL driver **psycopg 3**. Một Dockerfile build thành **hai image tags**, thay **APP_VERSION** ở build-time:

- **rollback-lab-app:v1** chỉ truy vấn **id, email**.
- **rollback-lab-app:v2** truy vấn thêm **display_name** và cho phép POST tài khoản mới.

Hai images có cùng source Python nhưng metadata và code path v1/v2 khác do build argument được đóng gói trong image **ENV**. Đây là mô phỏng có kiểm soát của quá trình phát hành hai phiên bản ứng dụng; không phải một thao tác đổi volume/database.

Tạo **app/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

RUN pip install --no-cache-dir "psycopg[binary]==3.2.9"

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 \
       --create-home --shell /usr/sbin/nologin app

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

ARG APP_VERSION=v1
ENV APP_VERSION=${APP_VERSION}
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 10001:10001

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
~~~

**Ghi chú:** Pin một phiên bản thư viện giúp lab có tính nhất quán hơn so với cài latest, nhưng bản image cơ sở vẫn có thể thay đổi theo tag. Với CI production cần lock dependency, pin base image digest, scan và quản lý builder.

Trong lab database password chỉ là chuỗi giả để tránh phức tạp quyền file-backed secrets trên host khác nhau. **Không xem cách truyền password bằng environment trong demo là quy trình production**: env có thể xuất hiện trong inspect/diagnostics. Với môi trường thật phải sử dụng secret manager hoặc Compose secrets đúng scope và kiểm tra file ownership/permission của runtime non-root.

### 13. Viết API v1/v2 bằng Python và psycopg

Tạo **app/app.py**:

~~~python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg


APP_VERSION = os.environ.get("APP_VERSION", "v1")
DB_HOST = os.environ.get("DB_HOST", "db")
DB_NAME = os.environ.get("DB_NAME", "appdb")
DB_USER = os.environ.get("DB_USER", "app")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "")


def connect_db():
    return psycopg.connect(
        host=DB_HOST,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        connect_timeout=3,
    )


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path not in ("/health", "/accounts"):
            self.respond(404, {"error": "not_found"})
            return

        try:
            with connect_db() as conn:
                with conn.cursor() as cur:
                    if self.path == "/health":
                        if APP_VERSION == "v2":
                            cur.execute(
                                "SELECT display_name "
                                "FROM public.accounts LIMIT 1"
                            )
                        else:
                            cur.execute(
                                "SELECT email FROM public.accounts LIMIT 1"
                            )
                        self.respond(
                            200,
                            {"status": "ok", "app_version": APP_VERSION},
                        )
                        return

                    if APP_VERSION == "v2":
                        cur.execute(
                            "SELECT id, email, display_name "
                            "FROM public.accounts ORDER BY id"
                        )
                        columns = ("id", "email", "display_name")
                    else:
                        cur.execute(
                            "SELECT id, email "
                            "FROM public.accounts ORDER BY id"
                        )
                        columns = ("id", "email")

                    rows = [
                        dict(zip(columns, values))
                        for values in cur.fetchall()
                    ]
                    self.respond(
                        200,
                        {"app_version": APP_VERSION, "accounts": rows},
                    )
        except psycopg.Error:
            self.respond(503, {"error": "database_or_schema_unavailable"})

    def do_POST(self):
        if self.path != "/accounts":
            self.respond(404, {"error": "not_found"})
            return

        if APP_VERSION != "v2":
            self.respond(405, {"error": "v1_is_read_only_in_this_lab"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > 4096:
                self.respond(400, {"error": "invalid_payload_length"})
                return

            payload = json.loads(self.rfile.read(length))
            email = str(payload.get("email", "")).strip()
            display_name = str(payload.get("display_name", "")).strip()

            if not email or "@" not in email or not display_name:
                self.respond(400, {"error": "invalid_account"})
                return

            with connect_db() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO public.accounts "
                        "(email, display_name) "
                        "VALUES (%s, %s) RETURNING id",
                        (email, display_name),
                    )
                    account_id = cur.fetchone()[0]

            self.respond(
                201,
                {"id": account_id, "app_version": APP_VERSION},
            )
        except (ValueError, TypeError, AttributeError):
            self.respond(400, {"error": "invalid_payload"})
        except psycopg.errors.UniqueViolation:
            self.respond(409, {"error": "email_already_exists"})
        except psycopg.Error:
            self.respond(503, {"error": "database_or_schema_unavailable"})


if __name__ == "__main__":
    print(f"API {APP_VERSION} listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

**Cách bài lab sử dụng API:**

- Ở image **v1**, **GET /accounts** chỉ đọc **id, email**; **GET /health** truy vấn cột **email**. Nó vẫn hoạt động sau migration v2 **nếu email chưa bị xóa**.
- Ở image **v2**, **GET /accounts** đọc thêm **display_name**, healthcheck query trực tiếp cột mới. Nếu schema còn v1, endpoint có thể trả HTTP 503.
- **POST /accounts** chỉ được kích hoạt ở v2, tạo một bản ghi mới sau thời điểm backup. Đây là bằng chứng dễ thấy về **writes after backup**.
- SQL parameterization với **%s** dùng để truyền dữ liệu vào INSERT; không nối trực tiếp email vào câu SQL.
- Response lỗi không in DB password hoặc query có secrets. Lab chưa có authentication và không nên publish API ra Internet.
- PostgreSQL transaction được commit khi rời context manager **with connect_db()** thành công. Nếu SQL ném lỗi, context rollback transaction chưa commit.

**Hạn chế cố ý của demo:** Client xử lý request đơn giản, chưa có connection pool, rate limit, authentication, migrations lock hay schema version contract. App production cần các cơ chế đó và phải định nghĩa rõ HTTP/API compatibility trước khi dùng rollback image làm chiến lược khôi phục.

### 14. Compose model: database nguồn và nơi restore độc lập

Tạo **compose.yaml**:

~~~yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD: "${LAB_DB_PASSWORD:-local-lab-only-not-secret}"
    volumes:
      - source_data:/var/lib/postgresql/data
      - ./db/init:/docker-entrypoint-initdb.d:ro
    healthcheck:
      test:
        - CMD-SHELL
        - "pg_isready -U app -d appdb && psql -U app -d appdb -Atqc 'SELECT 1 FROM public.accounts LIMIT 1' >/dev/null"
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 5s

  app:
    image: "${APP_IMAGE:-rollback-lab-app:v1}"
    environment:
      DB_HOST: db
      DB_NAME: appdb
      DB_USER: app
      DB_PASSWORD: "${LAB_DB_PASSWORD:-local-lab-only-not-secret}"
    ports:
      - "127.0.0.1:8088:8000"
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"
      interval: 3s
      timeout: 4s
      retries: 15
      start_period: 5s

  restore_db:
    profiles: ["recovery"]
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD: "${LAB_DB_PASSWORD:-local-lab-only-not-secret}"
    volumes:
      - restore_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 5s

  recovery_app:
    profiles: ["recovery"]
    image: rollback-lab-app:v1
    environment:
      DB_HOST: restore_db
      DB_NAME: appdb
      DB_USER: app
      DB_PASSWORD: "${LAB_DB_PASSWORD:-local-lab-only-not-secret}"
    ports:
      - "127.0.0.1:8089:8000"
    depends_on:
      restore_db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"
      interval: 3s
      timeout: 4s
      retries: 15
      start_period: 5s

volumes:
  source_data:
  restore_data:
~~~

**Những chi tiết bảo vệ dữ liệu:**

| Phần cấu hình | Ý nghĩa |
|---|---|
| **source_data** | Named volume PostgreSQL live của lab; sẽ được migration |
| **restore_data** | Named volume **khác hẳn** để phục hồi/test; không được trỏ vào source_data |
| **restore_db profiles: recovery** | Không khởi động khi chỉ chạy các service mặc định |
| **recovery_app image v1** | Chạy đúng API v1 lên database đã restore |
| **db/init chỉ trên db** | Seed SQL cho source DB khi PGDATA rỗng |
| **restore_db không mount db/init** | Khi tạo mới, database appdb rỗng để nhận pg_restore |
| **app image từ APP_IMAGE** | Có thể chuyển image v1/v2 bằng release metadata mà không đổi database volume |
| **Port 8088 và 8089 chỉ loopback** | Giữ cả API source/recovery ngoài truy cập public theo thiết kế lab |
| **Không publish DB 5432** | Các container dùng Docker DNS và mạng nội bộ |
| **db health kiểm tra bảng accounts** | Tránh bắt đầu app trước khi init schema mẫu hoàn tất |
| **restore_db health chỉ pg_isready** | Chưa có bảng accounts trước restore, vẫn cho phép thao tác pg_restore |

**Không tự đưa profile recovery vào production stack một cách thiếu kiểm soát.** Lab đặt source và restored database cùng Docker Engine nhưng **khác named volumes** để dạy cơ chế. Với dữ liệu thật, nên restore vào host/cluster hoặc môi trường cô lập về credential, network và quyền truy cập; không chỉ khác service name.

**Bảo mật:** LAB_DB_PASSWORD là password demo **không được sử dụng trong hệ thống thật**. Truyền password qua environment trong Compose giúp lab dễ chạy, nhưng nó có thể lộ qua inspect, logs hoặc config. Với production dùng secret manager hoặc file-backed Compose secret phù hợp, phân quyền đúng service, secret rotation và không in nội dung vào logs.

### 15. Tạo .env và build image v1/v2

Tạo **.env** trong thư mục lab:

~~~dotenv
APP_IMAGE=rollback-lab-app:v1
LAB_DB_PASSWORD=local-lab-only-not-secret
~~~

**APP_IMAGE** là biến cho Compose nội suy chọn image ở service app. **APP_VERSION** nằm trong Docker image đã build, không lấy từ .env; điều này giúp demo phân biệt image artifacts. Khi đổi image v1 ↔ v2, phải **sửa APP_IMAGE** rồi recreate app container.

Build hai image từ cùng source:

~~~bash
docker build \
  --build-arg APP_VERSION=v1 \
  -t rollback-lab-app:v1 ./app

docker build \
  --build-arg APP_VERSION=v2 \
  -t rollback-lab-app:v2 ./app
~~~

Hai lệnh build này tạo hai artifacts có version path khác nhau trong image config. Cả hai cần thư viện **psycopg** để kết nối DB; build lần đầu có thể cần network để tải Python packages.

Kiểm tra:

~~~bash
docker image inspect rollback-lab-app:v1 \
  --format '{{.Id}} {{json .Config.Env}}'

docker image inspect rollback-lab-app:v2 \
  --format '{{.Id}} {{json .Config.Env}}'
~~~

**Đừng in metadata chứa credentials trong production logs.** Image demo chỉ chứa APP_VERSION, không có DB_PASSWORD trong image layers; DB_PASSWORD được Compose cấp lúc runtime.

### 16. Kiểm tra Compose model và project name

Từ thư mục lab:

~~~bash
docker compose -p restore-lab config --quiet
docker compose -p restore-lab config --services
docker compose -p restore-lab config --images

docker compose -p restore-lab --profile recovery config --services
~~~

Bảng expected:

| Tình huống | Service được chọn |
|---|---|
| **Mặc định** | **db, app** |
| **--profile recovery** | **db, app, restore_db, recovery_app** |
| **APP_IMAGE v1** | app dùng **rollback-lab-app:v1** |
| **APP_IMAGE v2** sau khi sửa .env | app dùng **rollback-lab-app:v2** |

**config --quiet** xác minh model về schema, không kết nối DB và không cho biết dữ liệu đã được restore đúng. **config --images** phải được kiểm tra trước thao tác recreate: đây là cách phát hiện bạn đang chọn nhầm image/version.

**Cảnh báo về quyền project:** Không chạy project này trên host chứa một Compose project thực có cùng tên hoặc external resources trùng đường dẫn. Dùng tên duy nhất và chỉ các named volumes của lab.

### 17. Khởi động app v1 và schema v1

Khi .env còn **APP_IMAGE=rollback-lab-app:v1**, chạy:

~~~bash
docker compose -p restore-lab up -d db app
docker compose -p restore-lab ps -a
docker compose -p restore-lab logs --tail=80 db app
~~~

Compose tạo:

1. Docker network riêng của project.
2. Named volume **restore-lab_source_data** (tên thực tùy Compose và project).
3. Container **db**; PostgreSQL khởi tạo appdb và thực thi **001_accounts.sql** khi volume chưa có PGDATA.
4. Healthcheck DB query được bảng **accounts**.
5. App image v1, được truyền DB_HOST=db và password demo.

Smoke test trên Docker host:

~~~bash
curl -i http://127.0.0.1:8088/health
curl -fsS http://127.0.0.1:8088/accounts
~~~

Phản hồi minh họa:

~~~json
{
  "app_version": "v1",
  "accounts": [
    {"id": 1, "email": "alice@example.test"},
    {"id": 2, "email": "bob@example.test"}
  ]
}
~~~

**id** được sequence identity cấp theo dữ liệu mẫu; với volume mới kết quả dự kiến là 1 và 2. Nếu bạn dùng lại **source_data** từ lần thực hành trước, schema/rows có thể khác. Đừng xóa volume bừa bãi để “reset”; chỉ sử dụng một project lab mới hoàn toàn, hoặc backup/dọn chính xác tài nguyên test sau khi xác minh không có dữ liệu cần giữ.

Kiểm tra trực tiếp DB source:

~~~bash
docker compose -p restore-lab exec -T db \
  psql -U app -d appdb -Atc \
  "SELECT count(*) FROM public.accounts;"

docker compose -p restore-lab exec -T db \
  psql -U app -d appdb -Atc \
  "SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='accounts' ORDER BY ordinal_position;"
~~~

Kỳ vọng trước migration:

~~~text
2
id
email
~~~

**Đây là baseline** cần ghi nhận trước backup/migration. Lệnh truy vấn chỉ đọc; nó không thay đổi dữ liệu.

### 18. Tạo recovery point trước migration

Để có artifact backup PostgreSQL portable dưới dạng custom format, dùng **pg_dump -Fc** trong container DB rồi **docker compose cp** bản binary sang thư mục **backups** trên host. Cách này tránh rủi ro redirection binary qua các shell có encoding khác nhau.

Đảm bảo thư mục **backups/** tồn tại (đã tạo ở mục 10). Trên POSIX shell có thể dùng:

~~~bash
mkdir -p backups
~~~

Tạo archive trong DB container:

~~~bash
docker compose -p restore-lab exec -T db \
  pg_dump -U app -d appdb -Fc -f /tmp/pre_v2.dump
~~~

**Chỉ sau khi pg_dump thành công**, sao chép ra host:

~~~bash
docker compose -p restore-lab cp \
  db:/tmp/pre_v2.dump ./backups/pre_v2.dump
~~~

Kiểm tra backup artifact có thể liệt kê nội dung:

~~~bash
docker compose -p restore-lab exec -T db \
  pg_restore --list /tmp/pre_v2.dump
~~~

Lệnh **pg_restore --list** kiểm tra archive đọc được và liệt kê cấu trúc, **chưa chứng minh data restore thành công**. Bước sau sẽ thực hiện restore drill trên **restore_db**.

Có thể ghi SHA-256 cho file host:

~~~bash
sha256sum ./backups/pre_v2.dump
~~~

Trên PowerShell thay bằng **Get-FileHash ./backups/pre_v2.dump -Algorithm SHA256**. Hash hỗ trợ kiểm tra archive không đổi trong quá trình sao chép/lưu trữ, **không bảo đảm SQL/schema/records khôi phục đúng**.

Ghi metadata backup:

~~~text
Backup artifact: backups/pre_v2.dump
Source project: restore-lab
Source service/database: db / appdb
Schema version: v1 (id, email)
Rows at baseline: 2
Backup format: PostgreSQL custom (-Fc)
Image/source version: rollback-lab-app:v1
Time UTC: <ghi thực tế>
SHA-256: <ghi giá trị thực>
Restore drill: PENDING đến khi kiểm chứng trên restore_db
~~~

**Một backup tốt không chỉ là file .dump tồn tại.** Đối với dữ liệu production cần mã hóa, backup off-host, retention, permissions, backup job monitoring, test restore, RPO/RTO và phương án nếu host mất hoàn toàn. File nằm trong **backups/** của cùng host chỉ là bản sao để học, không phải bảo vệ trước host failure.

### 19. Migration expand schema v2 trên database nguồn

**Quan trọng:** Migration được chạy **sau khi** backup đã tạo và artifact đã được sao chép ra host. Không chạy migration nếu chưa xác minh project/context DB nguồn.

Sao chép migration SQL vào DB container:

~~~bash
docker compose -p restore-lab cp \
  ./db/migrations/002_expand.sql db:/tmp/002_expand.sql
~~~

Chạy dưới database user app và để psql dừng khi lỗi:

~~~bash
docker compose -p restore-lab exec -T db \
  psql -v ON_ERROR_STOP=1 -U app -d appdb \
  -f /tmp/002_expand.sql
~~~

Kỳ vọng các bước trả **BEGIN**, **ALTER TABLE**, **UPDATE 2**, **COMMIT** (thứ tự output tùy psql). Nếu migration lỗi trước COMMIT trong transaction, PostgreSQL rollback những thay đổi của transaction đó khi giao dịch bị hủy. **Đừng suy điều này áp dụng với mọi công cụ migration hoặc thao tác ngoài transaction**.

Kiểm tra schema/data ngay sau migration:

~~~bash
docker compose -p restore-lab exec -T db \
  psql -U app -d appdb -Atc \
  "SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='accounts' ORDER BY ordinal_position;"

docker compose -p restore-lab exec -T db \
  psql -U app -d appdb -Atc \
  "SELECT id || '|' || email || '|' || display_name FROM public.accounts ORDER BY id;"
~~~

Kỳ vọng:

~~~text
id
email
display_name

1|alice@example.test|alice
2|bob@example.test|bob
~~~

Giữa các truy vấn ở trên có thể là một dòng trống do hai lệnh khác nhau. **DB schema giờ đã là v2, dù app image vẫn là v1.** Vì migration chỉ thêm cột nullable và giữ **id,email**, app v1 vẫn đọc được. Đây là pha **expand** giữ đường rollback.

### 20. Đổi image ứng dụng sang v2

Mở file **.env**, đổi duy nhất:

~~~dotenv
APP_IMAGE=rollback-lab-app:v2
LAB_DB_PASSWORD=local-lab-only-not-secret
~~~

Kiểm tra Compose đã chọn image v2:

~~~bash
docker compose -p restore-lab config --images
~~~

Sau khi DB có schema v2 và đang healthy, recreate riêng app:

~~~bash
docker compose -p restore-lab up -d \
  --no-deps --force-recreate app

docker compose -p restore-lab ps -a
docker compose -p restore-lab logs --tail=80 app
~~~

**--no-deps** có chủ đích: DB đã chạy và migration xong. **--force-recreate** bảo đảm app container được tạo lại để sử dụng image/config theo model hiệu lực. Trong deployment thật, đánh giá downtime/cutover, readiness và tránh recreate nhiều replicas một cách không có kế hoạch.

Kiểm tra:

~~~bash
curl -i http://127.0.0.1:8088/health
curl -fsS http://127.0.0.1:8088/accounts
~~~

Phản hồi minh họa:

~~~json
{
  "app_version": "v2",
  "accounts": [
    {
      "id": 1,
      "email": "alice@example.test",
      "display_name": "alice"
    },
    {
      "id": 2,
      "email": "bob@example.test",
      "display_name": "bob"
    }
  ]
}
~~~

Kết quả chứng minh image v2 nhìn thấy cột display_name sau migration. **Đừng dùng một status 200 làm chứng minh toàn bộ nghiệp vụ đúng**; với production cần kiểm tra các request đọc/ghi, migration history và quan sát lỗi.

### 21. Tạo một giao dịch sau backup

Ở image v2, gửi một POST tạo tài khoản mới:

~~~bash
curl -i -X POST http://127.0.0.1:8088/accounts \
  -H "Content-Type: application/json" \
  -d '{"email":"charlie@example.test","display_name":"Charlie"}'
~~~

Kỳ vọng HTTP **201 Created** và body có **id=3**, **app_version=v2** khi DB source sạch.

Kiểm tra lại:

~~~bash
curl -fsS http://127.0.0.1:8088/accounts

docker compose -p restore-lab exec -T db \
  psql -U app -d appdb -Atc \
  "SELECT count(*) FROM public.accounts;"
~~~

Kỳ vọng count:

~~~text
3
~~~

**Đây là giao dịch được ghi sau backup pre_v2.dump.** Nó không tồn tại trong snapshot trước migration. Đừng làm bài này với dữ liệu thật; ở production writes sau backup có thể gồm đơn hàng, thanh toán hoặc cập nhật khách hàng cần giữ.

### 22. Quay image về v1 mà không restore database

Giả sử v2 xuất hiện lỗi ứng dụng, nhưng migration đã thêm cột mà **không phá giao diện DB của v1**. Trong lab, thay **.env**:

~~~dotenv
APP_IMAGE=rollback-lab-app:v1
LAB_DB_PASSWORD=local-lab-only-not-secret
~~~

Xác minh image reference rồi recreate app:

~~~bash
docker compose -p restore-lab config --images

docker compose -p restore-lab up -d \
  --no-deps --force-recreate app

docker compose -p restore-lab ps -a
~~~

Kiểm tra endpoint:

~~~bash
curl -i http://127.0.0.1:8088/health
curl -fsS http://127.0.0.1:8088/accounts
~~~

Response ví dụ sau rollback:

~~~json
{
  "app_version": "v1",
  "accounts": [
    {"id": 1, "email": "alice@example.test"},
    {"id": 2, "email": "bob@example.test"},
    {"id": 3, "email": "charlie@example.test"}
  ]
}
~~~

**Bằng chứng cốt lõi:** Image API đã về v1, nhưng **bản ghi charlie từ v2 vẫn còn trong DB**. Cột **display_name** cũng vẫn tồn tại, mặc dù app v1 không trả field này trong JSON.

Xem schema và count từ DB source:

~~~bash
docker compose -p restore-lab exec -T db \
  psql -U app -d appdb -Atc \
  "SELECT count(*) FROM public.accounts;"

docker compose -p restore-lab exec -T db \
  psql -U app -d appdb -Atc \
  "SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='accounts' ORDER BY ordinal_position;"
~~~

Kỳ vọng:

~~~text
3

id
email
display_name
~~~

Hai lệnh xuất riêng; dòng trống trên chỉ để phân biệt outputs. Không có **pg_restore**, không có migration down, không có xóa volume. Đó là lý do **rollback image an toàn hơn việc restore backup cũ khi dữ liệu mới còn hợp lệ**, với điều kiện app/schema thật sự tương thích.

### 23. Ghi nhận sự khác biệt trước khi restore

Ở thời điểm này, có hai đối tượng khác nhau:

| Đối tượng | App image | Schema | Số accounts | Có charlie@example.test? |
|---|---|---|---|---|
| **Live source DB** | app v1 (sau image rollback) | **v2 additive** | **3** | **Có** |
| **Backup pre_v2.dump** | Không chứa app image | **v1** | **2** | **Không** |

**Backup .dump chỉ chứa DB state**, không chứa container image, Compose YAML, registry credentials hay app release metadata. Muốn khôi phục toàn hệ thống phải quản lý cả **image artifacts** và **database backup/recovery** cùng một release record.

Bước tiếp theo sẽ restore backup thành một **database khác**, không ghi đè source DB. Điều này cho phép kiểm tra archive và nhìn rõ sự khác biệt mà không phá dữ liệu phát sinh sau backup.

### 24. Khởi động database khôi phục trên volume riêng

Chỉ định profile **recovery** và nhắm tường minh service **restore_db**:

~~~bash
docker compose -p restore-lab --profile recovery \
  up -d restore_db

docker compose -p restore-lab --profile recovery \
  ps -a
~~~

**restore_db** dùng named volume **restore_data**, khác hoàn toàn **source_data**. Trong lần tạo đầu khi volume restore_data còn rỗng, PostgreSQL init sẽ tạo role **app** và database **appdb**, nhưng **không chạy 001_accounts.sql**, vì restore_db không mount thư mục init.

Kiểm tra database restore đang chạy và chưa có bảng accounts:

~~~bash
docker compose -p restore-lab --profile recovery \
  exec -T restore_db \
  psql -U app -d appdb -Atc \
  "SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_name='accounts';"
~~~

Kỳ vọng trước restore là:

~~~text
0
~~~

**Nếu bảng đã có từ một lần chạy trước**, volume restore_data không còn mới. Dừng quy trình để kiểm tra tài nguyên, không xóa volume theo phản xạ. Trong một recovery drill mới, dùng project riêng hoặc chuẩn bị một target thực sự rỗng có chủ đích.

### 25. Sao chép backup vào target restore và kiểm tra archive

Sao chép file backup **từ host vào restore_db**, không copy bằng cách chạm source_data:

~~~bash
docker compose -p restore-lab --profile recovery \
  cp ./backups/pre_v2.dump restore_db:/tmp/pre_v2.dump
~~~

Kiểm tra custom format archive có thể liệt kê:

~~~bash
docker compose -p restore-lab --profile recovery \
  exec -T restore_db \
  pg_restore --list /tmp/pre_v2.dump
~~~

Nếu **pg_restore --list** báo file không hợp lệ hoặc version unsupported, **không tiếp tục** thao tác restore. Kiểm tra version PostgreSQL client/server, artifact checksum, định dạng **-Fc** và đường copy. Một archive có thể đọc TOC mà vẫn chứa dữ liệu hỏng/chưa đầy đủ; vì thế cần chạy restore + so sánh sau đó.

### 26. Restore vào database cô lập, tuyệt đối không vào source DB

**Chỉ trên restore_db của lab** đã xác nhận là mục tiêu phục hồi, chạy:

~~~bash
docker compose -p restore-lab --profile recovery \
  exec -T restore_db \
  pg_restore \
    -U app \
    -d appdb \
    --no-owner \
    --no-acl \
    --clean \
    --if-exists \
    --single-transaction \
    --exit-on-error \
    /tmp/pre_v2.dump
~~~

Ý nghĩa các lựa chọn:

| Tùy chọn | Ý nghĩa |
|---|---|
| **-U app -d appdb** | Kết nối vào database đích, ở đây là appdb trên **restore_db** |
| **--no-owner** | Không cố khôi phục quyền sở hữu theo owner trên host nguồn |
| **--no-acl** | Không áp dụng GRANT/REVOKE từ archive |
| **--clean --if-exists** | Gỡ những objects được dump khi đã tồn tại, **có tác động xóa** |
| **--single-transaction** | Thực hiện các lệnh restore trong một transaction khi được hỗ trợ |
| **--exit-on-error** | Dừng khi gặp lỗi SQL thay vì bỏ qua và tiếp tục |
| **/tmp/pre_v2.dump** | Archive pre-migration đã copy vào restore_db |

**Cảnh báo quyết định:** Cặp **--clean/--if-exists** có thể xóa các đối tượng hiện có trong database target; chỉ chạy khi bạn chắc target **là restore_db cô lập**, không phải db nguồn, và đã phê duyệt mọi dữ liệu đang có ở target là có thể thay thế. **Không sao chép lệnh này vào database production** chỉ vì người dùng muốn quay image.

**--single-transaction** giúp tránh tình trạng nhiều đối tượng được restore một phần rồi commit rời rạc trong trường hợp tương thích, nhưng nó không thay thế checksum, tính nhất quán của backup, quyền truy cập và kiểm chứng ứng dụng. Ở hệ thống thật, restore có thể cần xử lý extensions, roles, tablespaces, replication, sequences, ownership và version compatibility.

### 27. Xác minh restored schema v1 và dữ liệu v1

Trên **restore_db**, kiểm tra số bản ghi:

~~~bash
docker compose -p restore-lab --profile recovery \
  exec -T restore_db \
  psql -U app -d appdb -Atc \
  "SELECT count(*) FROM public.accounts;"
~~~

Kỳ vọng:

~~~text
2
~~~

Kiểm tra schema:

~~~bash
docker compose -p restore-lab --profile recovery \
  exec -T restore_db \
  psql -U app -d appdb -Atc \
  "SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='accounts' ORDER BY ordinal_position;"
~~~

Kỳ vọng:

~~~text
id
email
~~~

Kiểm tra dữ liệu theo key:

~~~bash
docker compose -p restore-lab --profile recovery \
  exec -T restore_db \
  psql -U app -d appdb -Atc \
  "SELECT id || '|' || email FROM public.accounts ORDER BY id;"
~~~

Kỳ vọng:

~~~text
1|alice@example.test
2|bob@example.test
~~~

**Không có charlie@example.test và không có display_name** vì backup được tạo khi database còn schema v1, có 2 records. Đó là sự khác biệt giữa **restore snapshot** với **rollback image**: restore đưa **database state** về trước migration; image rollback chỉ đổi API container.

Đừng dừng ở phép kiểm tra count 2. Với production, cần đối chiếu nhiều invariant nghiệp vụ: tổng tiền, số orders, khóa ngoại, sequence, bảng migration history, schema objects, indexes, constraints, permissions và các dữ liệu có thể bị cập nhật trước/ sau backup.

### 28. Chạy một API v1 riêng lên restored database

Chỉ sau khi **pg_restore** thành công, khởi động recovery_app:

~~~bash
docker compose -p restore-lab --profile recovery \
  up -d recovery_app

docker compose -p restore-lab --profile recovery \
  ps -a
~~~

recovery_app được pin **image rollback-lab-app:v1**, kết nối **DB_HOST=restore_db** và chỉ publish host loopback **127.0.0.1:8089**. Nó không dùng database source.

Kiểm tra:

~~~bash
curl -i http://127.0.0.1:8089/health
curl -fsS http://127.0.0.1:8089/accounts
~~~

Kỳ vọng:

~~~json
{
  "app_version": "v1",
  "accounts": [
    {"id": 1, "email": "alice@example.test"},
    {"id": 2, "email": "bob@example.test"}
  ]
}
~~~

Đây là **restore drill thực sự**: archive được load vào DB khác và app v1 đọc được dữ liệu/schema như kỳ vọng. Việc API ở cổng 8088 và recovery_app ở 8089 giúp quan sát hai trạng thái cùng lúc trong lab.

### 29. So sánh kết quả hai chiến lược trên cùng thời điểm

Trong khi source DB và recovery DB cùng hoạt động:

~~~bash
curl -fsS http://127.0.0.1:8088/accounts
curl -fsS http://127.0.0.1:8089/accounts
~~~

| Kiểm chứng | **Rollback image** trên source DB | **Restore pre-migration backup** trên restore_db |
|---|---|---|
| Image của app | **v1** | **v1** |
| Nguồn dữ liệu | **source_data** | **restore_data** |
| Database schema | **v2 additive**, có display_name | **v1**, không có display_name |
| Bản ghi | **3** | **2** |
| charlie@example.test | **Có** | **Không** |
| Writes sau thời điểm backup | **Được giữ** | **Không có trong snapshot** |
| Mất dữ liệu vì thao tác demo | Không, nếu app không ghi sai và rollback tương thích | Chỉ target restore_db trở về snapshot, source DB không bị chạm |
| Khả năng dùng làm production rollback | Phụ thuộc compatibility với DB v2 | Cần quy trình cutover/khôi phục và chấp nhận RPO |

**Kết luận thực nghiệm:** Cùng là API image v1 nhưng **hai databases khác nhau cho trạng thái dữ liệu khác nhau**. Không thể đánh giá thành công chỉ bằng nhãn app_version=v1; cần kiểm chứng schema, rows và business invariants.

### 30. Vì sao không restore thẳng vào live database?

Một câu lệnh restore có **--clean** vào source appdb có thể xóa/ghi đè schema và dữ liệu hiện tại. Những transaction mới sau backup có nguy cơ biến mất khỏi trạng thái được khôi phục. Đồng thời các app processes vẫn có thể ghi, mở transactions hoặc giữ connections vào DB đang bị thay đổi, gây xung đột, lỗi và dữ liệu không nhất quán.

Quy trình production thường cần:

1. **Phê duyệt recovery plan** gồm RPO/RTO và phạm vi mất dữ liệu được chấp nhận.
2. **Ngăn writes mới** có chủ đích: maintenance mode, đóng producers, queue/drain requests và ngắt các đường ghi theo topology hệ thống.
3. **Chụp recovery point hiện tại** trước khi áp một phương án restore có tác động phá hủy, nếu còn khả thi.
4. **Khôi phục vào instance/volume riêng** để xác minh artifact, schema/data và app compatibility.
5. **Xử lý transaction giữa backup và sự cố**: replay WAL/PITR, merge dữ liệu theo quy tắc nghiệp vụ hoặc chấp nhận mất dữ liệu có phê duyệt.
6. **Lập kế hoạch chuyển traffic/cutover** tới DB đã khôi phục, cập nhật credentials/DNS/config và xác minh.
7. **Giám sát sau khôi phục** và giữ lại bằng chứng điều tra, backup trước khi sửa.
8. **Ghi nhận thời điểm, actor, artifact, checksum, số liệu và quyết định** trong incident log.

Không có một lệnh **docker compose down** hay **pg_restore** đơn lẻ nào thay được toàn bộ quy trình này. Một lỗi hạ tầng vẫn có thể đòi failover/HA ngoài năng lực Compose single-host.

### 31. Migration phá vỡ tương thích: tại sao image rollback có thể thất bại?

Một ví dụ **chỉ để phân tích, không chạy trên database của lab hoặc production**:

~~~sql
-- Ví dụ phá vỡ tương thích: KHÔNG CHẠY.
ALTER TABLE public.accounts DROP COLUMN email;
~~~

Nếu thay đổi này được commit và API v1 vẫn cần SELECT **email**, v1 sẽ fail dù image rollback thành công về mặt container lifecycle. Một migration đổi tên cột, chuẩn hóa lại dữ liệu, xóa giá trị cũ hoặc chỉnh constraint cũng có thể phá vỡ logic v1 dù tên cột còn tồn tại.

Trước khi quyết định rollback v2 → v1, phải hỏi:

- API v1 có thể đọc schema v2 mà không query cột/bảng đã bị xóa?
- API v1 có thể ghi dữ liệu phù hợp các constraints mới?
- Dữ liệu do v2 vừa ghi có semantic mà v1 không hiểu không?
- API v1 có thể phản hồi đúng với clients đang dùng API v2?
- Có background jobs, queue workers, cache keys, events hoặc replicas khác vẫn chạy v2 không?
- Có thể giữ schema expanded trong một thời gian để rollback an toàn không?
- Nếu không tương thích, có bản **v2 hotfix/fix-forward** thay vì restore và mất dữ liệu không?

**Đừng tự động chạy migration down** nếu nó bỏ dữ liệu do migration v2 tạo. Một down migration có vẻ đối xứng về cú pháp (ADD rồi DROP) nhưng có thể **không đảo ngược thông tin đã được viết**.

### 32. SQL transaction rollback khác restore backup

Một transaction có thể được hủy trước commit:

~~~sql
BEGIN;
UPDATE public.accounts
SET email = 'temporary@example.test'
WHERE id = 1;

ROLLBACK;
~~~

Ví dụ này chỉ là minh họa cú pháp rollback trong một session PostgreSQL; **không chạy trên DB production để học thử**. Vì có ROLLBACK trước COMMIT, cập nhật trong transaction không được giữ.

Nếu transaction đã **COMMIT**, chạy ROLLBACK ở một transaction khác **không đảo ngược commit trước đó**. Khi ấy có các lựa chọn: một SQL compensation/data repair có kiểm soát, restore snapshot hoặc PITR tùy cơ chế backup/log; không có khái niệm “Docker image tự undo transaction”.

**Một migration tool có thể gồm nhiều câu lệnh/transactions**, một số DDL hoặc external side effects không nằm trong một transaction chung, và DB engines khác PostgreSQL có semantics khác. Cần đọc execution history thực tế, không suy từ tên file migration.

### 33. PITR cần gì khác pg_dump -Fc?

**pg_dump -Fc** tạo logical snapshot của database tại thời điểm có hiệu lực; phục hồi archive dựng lại trạng thái theo snapshot, không tự áp dụng những ghi chép giao dịch sau đó.

**PostgreSQL PITR** thường yêu cầu:

- Một **physical base backup** nhất quán.
- **Continuous WAL archiving** từ thời điểm cần thiết, được lưu và bảo vệ phù hợp.
- Quy trình recovery target theo thời gian hoặc LSN.
- Version/compatibility của PostgreSQL server, tablespaces, replication và backup set.
- Đảm bảo **WAL đầy đủ**; nếu thiếu đoạn WAL quan trọng, có thể không phục hồi đến điểm mong muốn.
- Môi trường thử restore, kiểm tra consistency và ứng dụng.
- Retention/encryption/access control/monitoring của toàn bộ chuỗi base backup và WAL.

**Không thể lấy pre_v2.dump trong lab rồi yêu cầu nó tự phục hồi tới 09:19** nếu không có các artifact/cơ chế tương ứng. Khi cần RPO nhỏ, lập chiến lược PITR hoặc database replication/backup khác ngay từ trước sự cố, không phải sau khi đã mất transaction logs.

### 34. Những khoảng trống của backup logic

Một backup custom-format PostgreSQL không mặc nhiên chứa mọi thứ cần cho khôi phục toàn hệ thống:

| Thành phần | Có trong pg_dump của một database? | Cần chuẩn bị thêm? |
|---|---|---|
| Tables, rows, indexes, constraints trong DB đã dump | Thường có theo phạm vi và options | Restore/test/permission compatibility |
| PostgreSQL cluster-wide roles | Không đầy đủ trong pg_dump một database | Quản lý roles/privileges riêng hoặc công cụ phù hợp |
| Other databases trong cùng cluster | Không | Backup riêng hoặc phương án cluster |
| WAL cho PITR | Không | Base backup + WAL archive |
| Docker image và Compose YAML | Không | Git, registry, release metadata |
| Service credentials/secrets | Không như một nguồn bí mật độc lập | Secret manager + rotation |
| Uploaded files/object storage | Không | Backup riêng và consistency với DB |
| Queue messages, Redis state | Không | Thiết kế backup/replication riêng |
| External APIs và business events | Không | Idempotency/replay/reconciliation |
| Actual recovery instructions | Không | Runbook, RTO/RPO và restore drill |

Với hệ thống có database, object storage và queue, một timestamp DB snapshot không tự đảm bảo mọi subsystem được khôi phục nhất quán. Cần thiết kế snapshot boundaries, event replay và consistency checks theo nghiệp vụ.

### 35. Đối chiếu dữ liệu trước và sau khôi phục

Một restore drill có bằng chứng nên kiểm tra nhiều lớp:

1. **Backup identity:** file name, SHA-256, tạo bởi host/DB nào, thời điểm UTC, retention policy.
2. **Archive readability:** pg_restore --list và logs backup/restore.
3. **Schema:** tables, columns, indexes, constraints, sequences, extensions và migration version.
4. **Row counts:** đếm records ở các bảng quan trọng, không chỉ một bảng.
5. **Business invariants:** tổng giao dịch, unique constraints, foreign keys, order totals, đối chiếu dữ liệu giữa tables.
6. **Application compatibility:** chạy đúng image v1/v2 tương ứng với schema vừa restore.
7. **Security:** roles, grants, secrets, TLS, network isolation, access audit.
8. **Operational metrics:** thời gian restore thực tế, disk usage, downtime, RPO/RTO đạt hay không.
9. **Post-recovery:** kiểm tra writes mới không gây lỗi, queue/replay/replication nếu cần.
10. **Evidence:** lưu kết quả smoke, người thực hiện và quyết định go/no-go.

Trong lab, ta dùng **count=2**, cột **id,email** và response recovery_app v1. Với production, ba tín hiệu đó chỉ là ví dụ nhỏ, không đủ thay một data reconciliation plan.

### 36. Đừng dùng healthcheck thay kiểm tra schema/data

Trong Compose, **db** healthcheck gồm **pg_isready** và truy vấn bảng accounts. **restore_db** healthcheck chỉ dùng **pg_isready** vì table accounts chưa tồn tại trước restore.

Ba trạng thái khác nhau:

| Kiểm tra | Chứng minh | Chưa chứng minh |
|---|---|---|
| DB container **running** | PostgreSQL process đang chạy | Kết nối truy vấn/scheme đúng |
| **pg_isready** | PostgreSQL đang chấp nhận kết nối theo probe | Bảng/cột nghiệp vụ tồn tại, dữ liệu chính xác |
| Query app **/health** | App query được schema cần thiết cho version của nó | Toàn bộ dữ liệu/transactions không hỏng |
| Restore drill + invariant checks | Backup có thể được restore và đáp ứng kiểm tra đặt ra | Đảm bảo mọi tình huống production đều an toàn |

**depends_on: service_healthy** kiểm soát thứ tự khởi tạo, **không là migration manager**. Nếu bạn bật image v2 trước khi schema expand, nó có thể bị unhealthy; Compose không tự chạy **002_expand.sql** chỉ vì DB đã healthy.

### 37. Quản lý image rollback đúng cách

Quay về app v1 trong lab sử dụng hai động tác **tách biệt**:

1. Chọn lại **APP_IMAGE=rollback-lab-app:v1** trong .env.
2. Chạy **docker compose up -d --no-deps --force-recreate app** với project đúng.

Trên production, thay việc chọn tag local bằng **digest release đã duyệt**, ví dụ placeholder:

~~~text
registry.example.org/team/app@sha256:<digest-v1-thực>
~~~

Sau rollback cần kiểm tra:

- Compose model đã chỉ image v1/digest dự kiến chưa?
- Container đã recreate chưa, image ID thực là gì?
- App version endpoint và logs tương ứng v1?
- App v1 có đọc/ghi DB v2 đúng không?
- Có workers, cron, queue consumers vẫn chạy v2 không?
- Schema version và data invariants có được giữ?
- Traffic, error rates, latency và transactions mới có bình thường?

**Không chỉ chạy docker compose restart** rồi kết luận rollback xong. Restart không tự sửa image reference hoặc database schema.

### 38. Khi nào sửa tiếp thay vì quay lui?

**Fix forward** có thể là lựa chọn phù hợp nếu:

- Migration đã commit và thay đổi schema không còn tương thích v1.
- App v2 có lỗi cụ thể có thể sửa nhanh, nhưng dữ liệu v2 đã hợp lệ và phải được giữ.
- Một số clients hoặc workers đã phụ thuộc format v2.
- Restore backup sẽ làm mất giao dịch có giá trị cao, vượt RPO.
- Có thể phát hành hotfix/migration bổ sung được review, test và quan sát.
- Feature flag hoặc compatibility layer có thể khôi phục chức năng mà không phá dữ liệu.

**Fix forward không mặc định luôn tốt hơn rollback.** Nó vẫn là thay đổi mới trong lúc sự cố; cần đánh giá độ tin cậy, test, phạm vi ảnh hưởng và cửa sổ khôi phục. Nếu dữ liệu đã bị phá hủy hoặc tiếp tục ghi sẽ làm lỗi tăng, cần cô lập writers và dùng kế hoạch data repair/restore/PITR phù hợp.

### 39. Giữ chứng cứ và ngăn writes khi cần restore thật

Trước khi thay database live:

1. Xác nhận ai có quyền ra quyết định, RPO/RTO và mức mất dữ liệu được chấp nhận.
2. Ghi mốc thời gian và nhận diện lỗi (migration nào, app release nào, transactions nào).
3. Dừng hoặc cô lập các **writers** theo thiết kế nghiệp vụ: API, background jobs, workers, scheduled tasks, external importers.
4. Snapshot hiện trạng còn lại, nếu an toàn và khả thi, để giữ khả năng điều tra/merge.
5. Thử phục hồi backup ở môi trường khác; không chạy thử trực tiếp trên production PGDATA.
6. Xác định dữ liệu/transactions nào không có trong snapshot và cách replay/compensate.
7. Chỉ sau phê duyệt mới thiết kế cutover/restore theo runbook.
8. Giám sát sau phục hồi và cập nhật các trạng thái bên ngoài DB (cache, queues, search index).
9. Giữ logs/audit và bằng chứng backup/restore theo retention policy.

**Không tự động dùng docker compose down -v để “đưa DB về mặc định”.** Xóa volume là thao tác có khả năng phá hủy dữ liệu, và database init scripts chạy lại trên volume rỗng cũng **không khôi phục dữ liệu cũ**.

### 40. Troubleshooting theo hiện tượng

| Hiện tượng | Nguyên nhân có thể | Kiểm chứng/hành động |
|---|---|---|
| App v2 unhealthy, v1 healthy | Schema v1 chưa có display_name | Query schema, chạy migration đã review trước khi bật v2 |
| App v1 fail sau rollback | Migration đã drop/rename cột v1 cần | Xem schema compatibility, cân nhắc fix-forward/restore |
| Đã revert image nhưng DB vẫn có display_name | Image rollback không thay DB | Hành vi đúng; không cần xóa cột nếu tương thích |
| Đã revert image nhưng vẫn có record mới | Record thuộc volume DB, không thuộc image | Hành vi đúng; đừng restore snapshot cũ vô cớ |
| Restore pre_v2.dump thấy thiếu charlie | charlie ghi sau backup | Phân tích RPO và chiến lược replay/PITR |
| **pg_restore --list** lỗi | Archive hỏng/sai file/version không tương thích | Checksum, nguồn backup, PostgreSQL tool version |
| **pg_restore** lỗi object already exists | Target có schema/data sẵn, clean/recreate policy không khớp | Xác minh target, chỉ dọn trên restore environment được phê duyệt |
| **pg_restore** báo permission denied | Role app thiếu quyền hoặc ownership/ACL | Kiểm tra database role, --no-owner/--no-acl và policy |
| restore_db healthy nhưng recovery_app 503 | Database appdb chưa có schema v1 | Thực hiện restore vào đúng target, kiểm tra schema |
| Target restore có accounts trước khi bắt đầu | restore_data không sạch | Dừng, tránh ghi đè, chuẩn bị target mới |
| App v1 vẫn trả 2 accounts sau POST v2 | Đã dùng sai DB/project hoặc request không commit | Xem .env, service DB_HOST, logs và SQL count |
| DB init script không chạy lại | PGDATA volume đã tồn tại | Hành vi expected; migrations không phụ thuộc init scripts |
| Image v2 vẫn chạy dù .env đã đổi về v1 | Chưa recreate, sai Compose project hoặc context | config --images, ps/inspect, up --force-recreate |
| Source DB và restore_db có cùng dữ liệu ngoài dự kiến | Reused external volume hoặc nhắm sai target | Xem volumes/mounts và project name trước thao tác |
| Backup file chỉ còn 0 byte | Backup/copy lỗi hoặc shell redirection sai | Kiểm tra exit code, file size, binary archive và pg_restore --list |
| Health DB green nhưng migration sai | pg_isready không kiểm schema | Query actual columns/migration history |
| PostgreSQL thiếu disk khi restore | Image/data-root/restore_data hết chỗ | df, docker system df, capacity/retention |
| Schema rollback script làm mất dữ liệu | DROP/overwrite không reversible | Dừng, đánh giá backup/PITR và mất dữ liệu |
| **docker compose down** giữ lại rows | Named volume còn tồn tại | Hành vi đúng, không tự xóa data |
| **down --volumes** xóa dữ liệu | Xóa named volume của project | Chỉ dùng với môi trường disposable có xác minh; không dùng production |

Một trình tự điều tra hữu ích:

~~~text
1. Xác minh Docker context, project name, Compose file set.
2. Kiểm tra APP_IMAGE thực tế và image ID container.
3. Đọc ps -a / logs của app và DB.
4. Query schema, migration history, DB version và row counts.
5. Xác định app v1/v2 có tương thích schema hiện tại không.
6. Xác minh backup archive và thử restore trên target độc lập.
7. Tính writes sau backup, RPO/RTO, phụ thuộc dữ liệu ngoài DB.
8. Chọn image rollback, fix forward, data repair hoặc restore/PITR.
9. Kiểm chứng chức năng, dữ liệu và ghi nhận bằng chứng.
~~~

### 41. Những sai lầm cần tránh

**Sai lầm A — “Rollback image đồng nghĩa rollback migration”.** Không. Compose thay container/image, không tự chạy SQL đảo ngược hoặc restore volume.

**Sai lầm B — “Mọi lỗi app đều phải restore database”.** Không. Nếu DB tốt và schema tương thích image v1, restore backup cũ có thể gây mất transactions mới không cần thiết.

**Sai lầm C — “Migration down luôn hoàn tác được”.** Không. SQL đảo ngược schema có thể làm mất dữ liệu của cột/bảng mới; data transform không luôn reversible.

**Sai lầm D — “Volume vẫn còn nghĩa là đã backup”.** Không. Volume cùng host có thể bị xóa, corruption hoặc hỏng disk.

**Sai lầm E — “pg_dump -Fc cho PITR tới bất cứ thời gian nào”.** Không. Logical dump là snapshot, không phải chuỗi physical base backup + WAL archive.

**Sai lầm F — “pg_isready healthy nghĩa schema đúng”.** Không. Query metadata/schema/ứng dụng phải được kiểm tra thêm.

**Sai lầm G — “Backup có file, restore chắc thành công”.** Không. Archive có thể lỗi, thiếu roles, không phù hợp version, thiếu external state hoặc có dữ liệu không nhất quán với hệ khác.

**Sai lầm H — “Nếu image v1 chạy được thì migration v2 có thể bị xóa”.** Không. Có thể app v2/worker khác vẫn sử dụng schema/data mới và một DROP làm mất dữ liệu.

**Sai lầm I — “Restore DB tự sửa version app”.** Không. Image và DB có release lifecycle khác nhau.

**Sai lầm J — “Docker project name khác là đủ cô lập production restore”.** Không. Host context, external volumes, bind mounts, port conflicts và quyền daemon vẫn phải được xác minh.

### 42. Bài tập ứng dụng

**Bài 1 — Phân loại state.** Nêu ba ví dụ thuộc image/container state và ba ví dụ thuộc database/volume state. Vì sao thay image tag không làm thay đổi records?

**Bài 2 — Tương thích schema.** API v1 SELECT id,email. Migration v2 chỉ ADD display_name nullable. Có thể rollback v1 sau deploy v2 không? Những điều kiện ngoài schema còn cần kiểm tra?

**Bài 3 — Breaking migration.** Nếu migration v2 đã DROP email, điều gì xảy ra khi rollback image v1? So sánh fix-forward và restore.

**Bài 4 — Baseline.** Trước migration lab có bao nhiêu rows, cột gì? Viết lệnh kiểm tra count và information_schema.

**Bài 5 — Backup artifact.** Vì sao dùng **pg_dump -Fc -f** trong DB container rồi **docker compose cp** ra host an toàn hơn việc chuyển trực tiếp binary qua một số shell redirection?

**Bài 6 — Restore drill.** Vì sao phải khôi phục vào **restore_db** trên **restore_data**, không nên chạy pg_restore --clean trực tiếp vào DB nguồn chỉ để kiểm chứng backup?

**Bài 7 — So sánh hai chiến lược.** Sau khi v2 tạo charlie và rollback image v1, DB nguồn có mấy rows? Sau restore pre_v2.dump, DB phụ có mấy rows? Giải thích.

**Bài 8 — RPO.** Backup lúc 09:00, writes lúc 09:20, restore backup 09:00. Những dữ liệu nào có thể mất? RPO liên quan thế nào?

**Bài 9 — PITR.** Pg_dump custom format có cho phục hồi tới 09:19 không? Muốn PostgreSQL PITR cần những artifacts và cấu hình nào?

**Bài 10 — Transaction.** Phân biệt SQL ROLLBACK trước COMMIT với restore backup sau khi migration đã commit.

**Bài 11 — Docker CLI.** Người vận hành đổi APP_IMAGE nhưng chỉ chạy docker compose restart. Vì sao image container có thể vẫn cũ? Cách kiểm tra Config.Image và Image ID?

**Bài 12 — Healthcheck.** Vì sao pg_isready chưa đủ chứng minh schema đã migration xong? Nêu readiness probe thích hợp cho API v2.

**Bài 13 — Init script.** Vì sao file trong /docker-entrypoint-initdb.d không chạy lại khi restart container DB với volume cũ? Migration cần cơ chế nào?

**Bài 14 — Data repair.** Migration đã ghi sai display_name vào 2.000 rows nhưng hàng nghìn writes mới vẫn hợp lệ. Vì sao restore snapshot trước migration có thể tệ hơn một data repair được kiểm soát?

**Bài 15 — Writers.** Trước restore production, cần xử lý API, background workers, queue consumers và scheduled jobs như thế nào để không ghi vào DB đang đổi state?

**Bài 16 — Secret handling.** Password demo có trong .env và Compose environment. Vì sao điều này không thích hợp cho production? Nêu hướng secret manager và log redaction.

**Bài 17 — RTO/RPO.** Nếu restore drill mất 25 phút nhưng RTO yêu cầu dưới 10 phút, cần xem lại kiến trúc/backup hoặc chiến lược nào?

**Bài 18 — Backup completeness.** Pg_dump một database có chứa files trong object storage, Redis cache, cluster-wide roles và Docker images không? Cần kế hoạch gì thêm?

**Bài 19 — Ownership.** Nếu restore archive có owners/ACL từ môi trường khác, vì sao lab dùng --no-owner --no-acl? Những quyền nào cần được thiết lập lại một cách có kiểm soát?

**Bài 20 — Go/no-go.** Image v2 lỗi, nhưng schema đã phá v1 và backup trước migration đã cũ 3 giờ. Hãy lập bảng lựa chọn: fix-forward, maintenance/data repair, PITR hay full restore; nêu điều kiện quyết định và ảnh hưởng mất dữ liệu.

### 43. Checklist cuối bài

- [ ] Tôi phân biệt rollback image, recreate container, migration rollback, restore và PITR.
- [ ] Tôi biết Compose không tự đảo ngược migration đã commit.
- [ ] Tôi biết **docker compose restart** không tự đổi image/config.
- [ ] Tôi xác minh app/schema/data compatibility trước khi rollback.
- [ ] Tôi hiểu additive migration giúp giữ đường quay lui v1.
- [ ] Tôi biết DROP/RENAME/data transform có thể phá rollback.
- [ ] Tôi hiểu RPO/RTO và tác động của writes sau backup.
- [ ] Tôi biết pg_dump -Fc là logical snapshot, không phải PITR.
- [ ] Tôi biết PostgreSQL PITR cần base backup và WAL archive liên tục.
- [ ] Tôi đã kiểm tra đúng host/context/project/file set trước thao tác DB.
- [ ] Tôi không nhầm named volume persistence với backup.
- [ ] Tôi tạo được pre-migration backup dưới dạng binary archive.
- [ ] Tôi biết kiểm tra archive và ghi checksum/metadata.
- [ ] Tôi đã chạy migration additive trong transaction có kiểm soát.
- [ ] Tôi kiểm chứng schema v2 và app image v2.
- [ ] Tôi đã ghi một row mới sau backup, biết đây là ví dụ writes at risk.
- [ ] Tôi đã rollback image v1 và thấy row mới vẫn tồn tại trên source DB.
- [ ] Tôi restore backup trên restore_db/restore_data độc lập.
- [ ] Tôi kiểm tra restored schema v1 và hai records ban đầu.
- [ ] Tôi chạy recovery_app v1 trên DB restore và kiểm tra endpoint.
- [ ] Tôi biết vì sao không chạy pg_restore --clean trên source DB để thử backup.
- [ ] Tôi không dùng docker compose down -v để rollback schema/data.
- [ ] Tôi có kế hoạch writer freeze, data reconciliation và cutover nếu restore thật.
- [ ] Tôi phân biệt fixing forward với rollback/restore và biết không có lựa chọn mặc định cho mọi sự cố.
- [ ] Tôi lưu release image digest cùng backup metadata và DB migration version.
- [ ] Tôi hiểu các rủi ro về backups, roles, secrets, files, queues và monitoring ngoài database.

### 44. Kết thúc lab, không xóa dữ liệu nguồn

Khi đã hoàn thành cả phần source và restore, dùng cùng project name:

~~~bash
docker compose -p restore-lab --profile recovery down
~~~

Lệnh **down** mặc định xóa các containers và project network nhưng **giữ named volumes source_data/restore_data**. Sau đó, nếu bạn khởi động lại cùng project, database có thể vẫn giữ schema/records của lần thử trước — đó là hành vi persistence bình thường.

**Không thêm --volumes hoặc -v trong bài học** để tránh hình thành thói quen xóa dữ liệu khi chỉ muốn dừng container. Nếu cần xóa các volumes thử nghiệm không chứa dữ liệu cần giữ, phải xác định project/volume/backup thật sự và thực hiện thao tác xóa riêng có chủ đích, không áp dụng lên production.

File **./backups/pre_v2.dump** nằm ngoài containers, nên **down** không tự xóa file đó. Tuy nhiên, bản sao nằm trên cùng host cũng không phải một chiến lược backup an toàn khi host hỏng; với hệ thống thật, archive phải được lưu ở storage độc lập, mã hóa/kiểm soát quyền và có restore drill định kỳ.

### 45. Tổng kết

Tình huống thực hành đã thể hiện hai kết quả khác nhau:

- **Rollback API image v2 → v1** sau migration additive: API trở về mã phiên bản cũ nhưng PostgreSQL **vẫn giữ schema v2 và record charlie đã ghi sau backup**.
- **Restore pre_v2.dump** vào database khác: database trở về **schema v1 với 2 records**, không có column display_name và không có record charlie. API v1 hoạt động trên restored DB, nhưng đó là **database state cũ**.

Vì vậy, không thể chọn recovery strategy chỉ bằng cách hỏi “có quay image về v1 được không?”. Cần hỏi **schema có tương thích không, dữ liệu mới có hợp lệ không, backup ở thời điểm nào, RPO/RTO ra sao, có PITR hay không và restore đã được thử chưa**.

**Kết quả mong đợi:** Bạn có thể đưa ra quyết định có căn cứ giữa **image rollback**, **fix-forward**, **data repair** và **database restore/PITR** sau migration, dựa trên trạng thái dữ liệu và mức độ tương thích thực tế, thay vì dùng lệnh xóa volume hoặc đổi image mà không đánh giá hậu quả.
