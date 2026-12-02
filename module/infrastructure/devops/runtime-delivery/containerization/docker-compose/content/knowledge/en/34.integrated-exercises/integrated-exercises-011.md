# Sao lưu rồi phục hồi cơ sở dữ liệu vào project mới

## Mục tiêu bài thực hành

Trong chương **Thực hành tổng hợp** của module **DEVOPS_DOCKER_COMPOSE**, bạn sẽ vận dụng Docker Compose để khai báo và vận hành nhiều container cùng **service, network, volume, biến môi trường, secrets, healthcheck và quan hệ phụ thuộc**. Bài này tập trung vào một nhiệm vụ vận hành có kết quả đo được: **sao lưu PostgreSQL từ Compose project A rồi phục hồi dữ liệu đó vào Compose project B hoàn toàn mới**.

Hai project có thể dùng cùng image, cùng file Compose và cùng tên service `db`, nhưng **phải có namespace, container, network, named volume và password riêng**. Bản backup là cầu nối có kiểm soát từ nguồn sang đích, không phải việc gắn lại volume nguồn vào project mới.

### Kịch bản

Ứng dụng “đơn hàng” chạy PostgreSQL trong Compose project `lab-source`. Database có hai đơn hàng. Bạn sẽ:

1. Seed dữ liệu mẫu vào source.
2. Ghi dấu vân tay dữ liệu trước khi backup.
3. Dùng `pg_dump -Fc` tạo archive logic tại thư mục backup của host.
4. Sinh checksum để phát hiện archive bị sửa/hỏng.
5. Ghi thêm một đơn hàng vào source **sau** backup.
6. Tạo project `lab-target` mới, với password và volume database khác.
7. Kiểm tra target thực sự trống.
8. Kiểm tra checksum rồi `pg_restore` vào target, có bước xác nhận rõ ràng.
9. Đối chiếu target với trạng thái source **trước** backup.
10. Kiểm chứng source hiện tại vẫn có đơn hàng mới và target không dùng nhầm volume nguồn.
11. Dọn đúng project, không vô tình xóa named volumes và backup artifacts.

~~~mermaid
flowchart LR
    S["Project lab-source<br/>db + pgdata nguồn"] -->|"pg_dump -Fc"| B["Archive appdb-ID.dump<br/>SHA-256 trên host"]
    B -->|"verify checksum"| R["Restore job của lab-target"]
    R --> T["Project lab-target<br/>db + pgdata đích"]
    S -. "Không share container/network/volume" .- T
~~~

**Kết quả bắt buộc:** Sau bước ghi thêm, source có **3 đơn hàng**, nhưng target được restore từ archive cũ có **2 đơn hàng**. Hai project dùng named volumes khác nhau và mật khẩu database độc lập.

### Bạn sẽ học được

- Vì sao `docker compose down`, `restart`, `up --force-recreate` hay `docker commit` **không phải phương pháp backup database**.
- Phân biệt **project name** với service name, container name và physical volume name.
- Dùng `-p` và `--env-file` để triển khai **cùng một Compose model** thành hai môi trường cô lập.
- Hiểu rằng `--env-file` cấp giá trị **nội suy**; chỉ biến được khai báo trong `environment` mới đi vào container.
- Cấp secret riêng cho đúng service thay vì hard-code password vào YAML hoặc CLI arguments.
- Sử dụng healthcheck để chờ PostgreSQL chấp nhận kết nối, nhưng không nhầm readiness với tính đúng của dữ liệu.
- Dùng một one-off backup container kết nối DB qua Docker network, **không copy PGDATA đang chạy**.
- Định dạng `pg_dump` custom, `pg_restore --list`, kiểm tra SHA-256 và restore vào database trống.
- Hiểu giới hạn: một logical dump database **không** tự bao gồm mọi cluster globals, file uploads, external volumes hay điểm phục hồi liên tục.
- Thiết kế guardrails trước restore: đúng target, target trống, checksum hợp lệ, có xác nhận thao tác.
- Kiểm tra dữ liệu bằng các con số và fingerprint ổn định, không chỉ nhìn trạng thái container `running`.
- Biết cách chuyển quy trình này sang CI/staging hoặc host khác với kiểm soát quyền, lưu backup off-host và restore drill.

## 1. Định nghĩa “phục hồi vào project mới” cho chính xác

Mỗi Compose project có namespace tài nguyên riêng. Trong bài, cùng file:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
~~~

nhưng lệnh:

~~~bash
docker compose -p lab-source up -d db
docker compose -p lab-target up -d db
~~~

có thể tạo **hai** container `db` và **hai** named volumes khác nhau, thông thường mang tên tương tự:

~~~text
lab-source-db-1          -> lab-source_pgdata
lab-target-db-1          -> lab-target_pgdata
~~~

Đây là tên minh họa. Hãy luôn xem tên vật lý trong Docker bằng `docker compose ps` và `docker volume ls`.

Điều kiện để sự tách biệt có hiệu lực:

- Không dùng `container_name: shared-db` cố định.
- Không gắn `volumes.pgdata.name: fixed_shared_name` hoặc `external: true` trỏ tới cùng volume.
- Không bind mount cùng thư mục host làm `PGDATA` cho cả hai container.
- Không dùng `network_mode: host` hoặc đặt hai project lên một network chung ngoài chủ đích.
- Không publish cùng host IP/port cho hai PostgreSQL instances chạy đồng thời.
- Không vô tình dùng cùng `-p`, `COMPOSE_PROJECT_NAME` hoặc file cấu hình secrets cho source và target.

Dùng một `compose.yaml` không có nghĩa tự có hai project. **Tham số `-p` mới là lựa chọn namespace chủ động** và có độ ưu tiên cao trong cách xác định project name. Với Compose hiện đại, named volumes thông thường được scoped theo project; nhưng đây là quy tắc tên/tổ chức, không phải một ranh giới bảo mật chống lại người có quyền quản trị Docker Engine.

### Project mới khác clone volume

| Cách làm | Kết quả | Có phải restore project mới? |
| --- | --- | --- |
| `docker compose -p lab-source restart db` | Khởi động lại **cùng** container | Không |
| `docker compose -p lab-source up -d --force-recreate db` | Container mới nhưng có thể dùng lại volume source | Không |
| `docker compose -p lab-target up -d db` | Tạo DB/container/volume **mới, ban đầu trống** | Mới tạo hạ tầng, **chưa có dữ liệu** |
| Gắn volume `lab-source_pgdata` vào target | Target dùng **dữ liệu nguồn**, có thể gây xung đột ghi | **Không an toàn**, không đúng mục tiêu |
| Dump logic source → archive → verify → restore vào target empty DB | Dữ liệu được chuyển bằng công cụ PostgreSQL | **Đúng** |
| Backup/restore raw PGDATA đúng quy trình physical backup/PITR | Phục hồi ở mức file/cluster với công cụ chuyên dụng | Có thể đúng trong kiến trúc khác, nhưng **không phải lab này** |

## 2. Phạm vi và tính nhất quán của `pg_dump`

`pg_dump` tạo bản export database PostgreSQL logic với một transaction snapshot nhất quán của các đối tượng được chọn, kể cả khi database vẫn phục vụ các transaction khác. Điều này khác với `tar` trực tiếp thư mục `/var/lib/postgresql/data` đang được database ghi.

Bài dùng:

~~~bash
pg_dump --host=db --username=labadmin --dbname=labdb \
  --format=custom --file=/backups/appdb-ID.dump
~~~

- `--format=custom`, viết tắt `-Fc`, tạo archive để dùng với `pg_restore`.
- Nó sao lưu **một database** `labdb`; không tự sao lưu mọi database trong PostgreSQL cluster.
- Archive có schema/table/data/sequences trong phạm vi dump; không tự bao gồm Docker named volumes hoặc file bên ngoài DB.
- Các global objects như roles/tablespaces cần backup/migrate riêng, ví dụ quy trình `pg_dumpall --globals-only` khi phù hợp.
- Dump logic có thể restore sang cluster khác theo giới hạn version/extension/schema; nó **không phải physical copy** của PGDATA.
- Một dump không liên tục không cung cấp **point-in-time recovery**. Nếu yêu cầu RPO 5–15 phút, phải xem thêm WAL archiving/PITR, backup managed DB hoặc cơ chế tương đương.
- Restore archive từ nguồn không tin cậy có thể thực thi mã SQL nguy hiểm trong DB đích; chỉ restore từ nguồn đã xác thực, review và môi trường được phép.

### Vì sao dùng đúng PostgreSQL major version ở cả hai project?

Bài dùng image `postgres:17-alpine` cho source, backup client, target và restore client, tránh trộn version khi người học mới làm quen. Trong thực tế:

- `pg_dump` client có thể có giới hạn khi server source **mới hơn** client.
- Restore sang server **cũ hơn** không được bảo đảm tương thích với dump từ server mới.
- Extensions phải hiện diện và tương thích trên target.
- Collation/locale, encoding, roles, privileges, schemas, tablespaces và extensions có thể yêu cầu kế hoạch riêng.
- Cần pin image tag/digest có kiểm soát; tag major không pin patch build, nên production cần chiến lược quản lý image rõ ràng.

**Không** tự coi phép chuyển project là một lần nâng major version PostgreSQL. Hãy tách bài học backup/restore khỏi database upgrade.

## 3. Thiết kế cấu trúc bài lab

Tạo một thư mục dự án mới trên **Docker Engine sandbox**:

~~~text
compose-db-restore-lab/
├── compose.yaml
├── env/
│   ├── source.env
│   └── target.env
├── .private/
│   ├── source/
│   │   └── db_password
│   └── target/
│       └── db_password
├── scripts/
│   ├── seed.sh
│   ├── fingerprint.sh
│   ├── add-after-backup.sh
│   ├── backup.sh
│   ├── check-empty.sh
│   └── restore.sh
├── backups/
└── .gitignore
~~~

**Chỉ thực thi các lệnh lab trong thư mục này**, không chạy trên project/ngữ cảnh production. Những câu lệnh ví dụ sử dụng shell POSIX (Linux/macOS/WSL), Python 3 trên host để tạo secret, và Docker Engine chạy Linux containers.

### 3.1. Chuẩn bị thư mục

~~~bash
mkdir -p env scripts backups .private/source .private/target
chmod 700 backups .private .private/source .private/target
~~~

`.gitignore`:

~~~gitignore
.private/
backups/
*.dump
*.sha256
.env.local
~~~

Lưu ý `.gitignore` ngăn file chưa được track vô tình thêm vào Git; nó **không mã hóa file** và **không xóa những secret đã bị commit trước đó**.

### 3.2. Mỗi project có password khác nhau

Tạo hai password ngẫu nhiên mà không in giá trị:

~~~bash
python3 - <<'PY'
from pathlib import Path
import secrets

for role in ("source", "target"):
    path = Path(".private") / role / "db_password"
    if path.exists():
        raise SystemExit(f"Refusing to overwrite {role} password")
    path.write_text(secrets.token_urlsafe(36) + "\n", encoding="utf-8")
    # Lab Docker Compose local: file-backed secret có thể bind mount
    # sang image PostgreSQL chạy dưới UID postgres không phải root.
    # Thư mục cha đã có quyền 0700 trên POSIX host.
    path.chmod(0o644)
    print(f"Provisioned {role} password: [REDACTED]")
PY
~~~

**Vì sao file lab để `0644`?** Compose local dùng file-backed secrets qua bind-mount; PostgreSQL official image có thể hạ quyền xuống process `postgres` khi đọc password. Với file nguồn `0600` sở hữu root, container process không phải root có thể không đọc được. Trong bài lab **thư mục cha trên host được khóa `0700`**, còn file bên trong được phép đọc qua mount của service đã được cấp. Đây **không phải mẫu quyền production để áp dụng máy móc**. Production nên dùng secret manager, xác lập owner/ACL/UID/GID và xem xét quyền host/daemon thực tế; không đặt file password world-readable ở thư mục công khai, không dùng `chmod 777` để chữa lỗi.

**Quy tắc quan trọng:** File nguồn secret của project source **khác** file nguồn của target. Dù bên trong container đều dùng path `/run/secrets/db_password`, hai giá trị không giống nhau. Không lưu password vào Compose YAML hoặc `env/*.env`.

### 3.3. Hai env files chỉ chứa tham số không bí mật

`env/source.env`:

~~~dotenv
LAB_ROLE=source
LAB_PASSWORD_FILE=./.private/source/db_password
~~~

`env/target.env`:

~~~dotenv
LAB_ROLE=target
LAB_PASSWORD_FILE=./.private/target/db_password
~~~

`--env-file` được Compose CLI dùng để **nội suy** các biến `${LAB_ROLE}` và `${LAB_PASSWORD_FILE}`. Nó **không tự động gửi toàn bộ env file vào container**; Compose file bên dưới khai báo rõ biến nào được cấp tại `services.<name>.environment`.

**Cảnh báo precedence:** Biến cùng tên đã export trên host/CI có thể ghi đè giá trị từ `--env-file`. Trước khi chạy, nên kiểm tra environment nguồn và model cuối; đặc biệt không được để target vô tình dùng đường dẫn `.private/source/db_password`.

## 4. Một Compose model, hai project cô lập

Tạo `compose.yaml`:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: labadmin
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - db_net
    healthcheck:
      test:
        - CMD-SHELL
        - "pg_isready -h 127.0.0.1 -U labadmin -d labdb"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s
    stop_grace_period: 30s
    restart: unless-stopped

  sql:
    image: postgres:17-alpine
    profiles: [tools]
    entrypoint: ["/bin/sh"]
    command: ["/scripts/fingerprint.sh"]
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGDATABASE: labdb
      PGUSER: labadmin
      LAB_ROLE: ${LAB_ROLE:?LAB_ROLE is required}
    secrets:
      - db_password
    volumes:
      - ./scripts:/scripts:ro
    networks:
      - db_net
    depends_on:
      db:
        condition: service_healthy
    restart: "no"

  backup:
    image: postgres:17-alpine
    profiles: [backup]
    entrypoint: ["/bin/sh", "/scripts/backup.sh"]
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGDATABASE: labdb
      PGUSER: labadmin
      LAB_ROLE: ${LAB_ROLE:?LAB_ROLE is required}
    secrets:
      - db_password
    volumes:
      - ./scripts:/scripts:ro
      - ./backups:/backups
    networks:
      - db_net
    depends_on:
      db:
        condition: service_healthy
    read_only: true
    tmpfs:
      - /tmp:mode=1777
    cap_drop: [ALL]
    security_opt:
      - no-new-privileges:true
    restart: "no"

  restore:
    image: postgres:17-alpine
    profiles: [restore]
    entrypoint: ["/bin/sh", "/scripts/restore.sh"]
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGDATABASE: labdb
      PGUSER: labadmin
      LAB_ROLE: ${LAB_ROLE:?LAB_ROLE is required}
    secrets:
      - db_password
    volumes:
      - ./scripts:/scripts:ro
      - ./backups:/backups:ro
    networks:
      - db_net
    depends_on:
      db:
        condition: service_healthy
    read_only: true
    tmpfs:
      - /tmp:mode=1777
    cap_drop: [ALL]
    security_opt:
      - no-new-privileges:true
    restart: "no"

volumes:
  pgdata:

networks:
  db_net:
    internal: true

secrets:
  db_password:
    file: ${LAB_PASSWORD_FILE:?LAB_PASSWORD_FILE is required}
~~~

**Đọc kỹ thiết kế trước khi chạy:**

| Thành phần | Tác dụng | Bất biến cần giữ |
| --- | --- | --- |
| `db` | PostgreSQL container lâu dài | Không có published DB port trên host |
| `pgdata` | Named volume chứa `PGDATA` | Mỗi project có volume riêng; không dùng fixed physical name |
| `db_net` | Compose network nội bộ | `db` được tìm bằng DNS trong project; không chia network ngoài ý muốn |
| `db_password` | File secret lấy từ env source/target | Chỉ services đã grant mới thấy secret |
| `sql` | One-off seeding/query/fingerprint | Có profile `tools`; không chạy mặc định |
| `backup` | One-off `pg_dump` | Chỉ source được phép tạo archive; mount `./backups` writable |
| `restore` | One-off `pg_restore` | Chỉ target được phép restore; mount `./backups` **read-only** |
| `LAB_ROLE` | Guardrail mềm trong scripts | Chỉ là biến lab, **không thay IAM** |
| `depends_on.service_healthy` | Compose chờ DB health lúc điều phối | Không thay thử authentication/data/schema |
| `restart: unless-stopped` | DB có thể tự lên lại sau process crash/host reboot theo policy | Không thay backup hoặc HA |

**Vì sao không có `name:` và `container_name:`?** Bài bắt buộc chọn rõ `-p lab-source` hoặc `-p lab-target`. Một file dùng chung tránh vô tình ghi tên project cố định. Named volume sẽ được scoped theo project vì không có `external` hoặc `name` riêng.

**Vì sao dùng `internal: true`?** Các client PostgreSQL trong lab chỉ cần liên lạc nội bộ. Không publish cổng 5432 ra host, tránh xung đột giữa source và target và hạn chế bề mặt truy cập. Network isolation theo Compose **không thay cơ chế phân quyền trên Docker daemon/host**.

**Vì sao đặt cả `sql`, `backup`, `restore` trong profiles?** `docker compose up -d` chỉ khởi động `db` mặc định; one-off tools không chạy nhầm như daemon. Khi gọi trực tiếp `docker compose run ... backup`, Compose hỗ trợ target service thuộc profile mà không cần bật profile cho toàn stack.

**Vì sao giữ PostgreSQL version cố định theo major?** Để phép thử tập trung vào **chuyển dữ liệu giữa hai project**, không phải ứng dụng/DB version migration.

### 4.1. Ghi nhận nguy cơ thực tế của credentials trong lab

Để lab ngắn gọn, source và target database đều khởi tạo `POSTGRES_USER=labadmin`. Trong official Postgres image, role đó được tạo với quyền quản trị cao khi init cluster. Job backup dùng account đó: **đây là simplification cho sandbox, không phải least-privilege production**.

Khi áp dụng vào staging/production, tách:

- DBA/admin credential phục vụ init, restore, migration.
- Backup reader role chỉ có quyền dump các objects cần thiết, theo chính sách PostgreSQL.
- Backup uploader identity chỉ ghi artifact vào repository riêng.
- Restore operator có approval và quyền ghi vào **đích phục hồi**, không dùng credentials source.
- Key/secret manager và retention/delete privileges độc lập.

Các bước mở rộng ở cuối bài chỉ rõ cách giảm quyền và quản lý archive. Đừng copy nguyên `labadmin` superuser vào backup pipeline thật.

## 5. Viết các script thao tác dữ liệu

Các script phía dưới đều được mount vào container PostgreSQL client tại `/scripts` dưới dạng read-only. Chúng được gọi bằng `/bin/sh` từ image đã định nghĩa, nên **không cần** tạo Dockerfile hoặc cài `psql` trên máy host.

Các script cố ý có các guardrails:

- `seed.sh` và `add-after-backup.sh` chỉ cho `LAB_ROLE=source`.
- `check-empty.sh` và `restore.sh` chỉ cho `LAB_ROLE=target`.
- `backup.sh` yêu cầu `BACKUP_SET` hợp lệ, từ chối ghi đè artifact cũ.
- `restore.sh` yêu cầu thêm `CONFIRM_RESTORE=YES` và checksum đúng.
- `restore.sh` kiểm tra target chưa có bảng nghiệp vụ trước khi apply.
- Không script nào in mật khẩu, và không lệnh nào tự dùng `down --volumes`.

**Chú ý:** `LAB_ROLE` là một guardrail để giảm lỗi thao tác trong lab, **không phải cơ chế xác thực hoặc quyền truy cập tin cậy**. Một người có quyền Docker daemon có thể can thiệp biến môi trường, container và mounts. Ở production cần IAM, secret manager, target allowlist và approval ngoài script.

### 5.1. `scripts/seed.sh` — chỉ tạo dữ liệu nguồn một lần

~~~sh
#!/bin/sh
set -eu

if [ "${LAB_ROLE:-}" != "source" ]; then
    echo "Refuse to seed: target project is not source" >&2
    exit 64
fi

export PGPASSWORD="$(cat /run/secrets/db_password)"

# Cố tình không dùng IF NOT EXISTS: chạy lại trên DB đã seed phải báo lỗi.
psql -X -v ON_ERROR_STOP=1 <<'SQL'
CREATE SCHEMA app;

CREATE TABLE app.orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_no TEXT NOT NULL UNIQUE,
    total_cents INTEGER NOT NULL CHECK (total_cents >= 0),
    state TEXT NOT NULL
);

INSERT INTO app.orders (order_no, total_cents, state)
VALUES
    ('PO-1001', 12500, 'paid'),
    ('PO-1002', 20800, 'pending');
SQL

echo "Source seeded with two example orders"
~~~

Khi dùng `POSTGRES_USER=labadmin`, image chính thức tạo role quản trị `labadmin` khi init database mới; đây là lab với dữ liệu giả. Không dùng user admin để seed dữ liệu production qua một script không có change approval.

Lệnh `psql -X` bỏ cấu hình `.psqlrc` cá nhân; `-v ON_ERROR_STOP=1` làm job non-zero khi SQL lỗi, tránh báo thành công giả. Việc `CREATE SCHEMA app` không có `IF NOT EXISTS` giúp **phát hiện seed lặp**, thay vì tự chèn thêm đơn hàng.

### 5.2. `scripts/fingerprint.sh` — phép đo có thể so sánh hai project

~~~sh
#!/bin/sh
set -eu

export PGPASSWORD="$(cat /run/secrets/db_password)"

psql -X -A -t -v ON_ERROR_STOP=1 -c "
SELECT
    count(*)::text
    || '|'
    || COALESCE(sum(total_cents), 0)::text
    || '|'
    || md5(
        COALESCE(
            string_agg(
                order_no || ':' || total_cents::text || ':' || state,
                '|' ORDER BY order_no
            ),
            ''
        )
    )
FROM app.orders;
"
~~~

Script in **một dòng** gồm:

~~~text
<row_count>|<total_cents_sum>|<md5_of_sorted_business_fields>
~~~

Ý nghĩa:

- `row_count` để phát hiện thiếu/thừa đơn hàng.
- `total_cents_sum` phát hiện sai tổng giá trị.
- `md5` ở đây là **fingerprint demo để so sánh kết quả query**, **không phải mã hóa backup hoặc chữ ký chống giả mạo**.
- `ORDER BY order_no` khiến thứ tự ghép chuỗi xác định, tránh khác nhau chỉ do thứ tự trả rows.
- Không dùng dấu vân tay này làm bằng chứng pháp lý về tính nguyên vẹn dữ liệu thật: một bài production còn cần kiểm tra constraints, grants, sequences, attachments, schema, bytes/encoding và nghiệp vụ.

Với seed ban đầu, `row_count=2`, `total_cents_sum=33300`. Digest MD5 có thể tính trên output thực; **không cần đoán trước chuỗi hash**.

### 5.3. `scripts/add-after-backup.sh` — làm source thay đổi có chủ đích

~~~sh
#!/bin/sh
set -eu

if [ "${LAB_ROLE:-}" != "source" ]; then
    echo "Refuse to mutate: project is not source" >&2
    exit 64
fi

export PGPASSWORD="$(cat /run/secrets/db_password)"

psql -X -v ON_ERROR_STOP=1 <<'SQL'
INSERT INTO app.orders (order_no, total_cents, state)
VALUES ('PO-1003', 7600, 'created');
SQL

echo "Source now has a post-backup order"
~~~

Chạy script này **chỉ sau khi backup đã tạo và verify thành công**. Nó làm tăng source lên 3 rows, tổng `40900`. Nếu restore đúng thời điểm cũ, target chỉ có 2 rows và tổng `33300`.

### 5.4. `scripts/backup.sh` — tạo archive, đọc thử catalog và hash

~~~sh
#!/bin/sh
set -eu
umask 077

if [ "${LAB_ROLE:-}" != "source" ]; then
    echo "Refuse backup: LAB_ROLE must be source" >&2
    exit 64
fi

: "${BACKUP_SET:?BACKUP_SET is required}"

if ! printf '%s' "$BACKUP_SET" |
    grep -Eq '^[0-9]{8}T[0-9]{6}Z$'; then
    echo "Invalid BACKUP_SET; expected YYYYMMDDTHHMMSSZ" >&2
    exit 64
fi

name="appdb-${BACKUP_SET}.dump"
archive="/backups/$name"
part="${archive}.part"
checksum="${archive}.sha256"

# Không đè một lần backup trước hoặc file dở dang chưa xử lý.
if [ -e "$archive" ] || [ -e "$part" ] || [ -e "$checksum" ]; then
    echo "Backup set exists or has stale partial artifact" >&2
    exit 73
fi

# Không in password; đọc từ secret được cấp riêng cho service.
export PGPASSWORD="$(cat /run/secrets/db_password)"

# Nếu job lỗi, dọn file .part; file cuối chỉ xuất hiện khi dump xong.
trap 'rm -f "$part"' EXIT HUP INT TERM

pg_dump \
    --host="$PGHOST" \
    --username="$PGUSER" \
    --dbname="$PGDATABASE" \
    --format=custom \
    --file="$part"

# Chỉ kiểm tra catalog đọc được, chưa phải restore drill.
pg_restore --list "$part" >/dev/null

mv "$part" "$archive"

# Hash theo tên file tương đối; khi kiểm tra cần cd vào /backups.
(cd /backups && sha256sum "$name" > "$name.sha256")

echo "Backup ready: $name"
echo "Checksum ready: $name.sha256"
~~~

**Các điểm thiết kế:**

- `pg_dump` kết nối service `db` qua Compose network nội bộ, không cần host port 5432.
- `--format=custom` tạo archive có cấu trúc để dùng `pg_restore`.
- File tạm `.part` tránh cho người quản trị nhầm một file đang tạo với backup hoàn tất.
- `umask 077` hạn chế permissions của artifact mới trong container/host staging tùy platform.
- `trap` xóa `.part` nếu job lỗi; nếu đã đổi tên thành archive nhưng tạo checksum thất bại, trạng thái **chưa đủ để công bố backup thành công**. Cần runbook xử lý artifact incomplete, không tự bỏ qua.
- `sha256sum` xác minh file không đổi so với checksum **được tin cậy**. Người sửa được cả archive lẫn hash có thể tính lại hash; production nên có authenticated manifest và immutable/off-host copy.
- Bản backup ở `./backups` của host sandbox: đây **không** phải backup an toàn nếu host/disk bị hỏng.

**Giới hạn lý thuyết:** `pg_dump` có transaction snapshot nhất quán của một database, nhưng **không** sao lưu password/global roles của toàn cluster, file uploads ở volume khác, external data source hay toàn bộ state của ứng dụng.

### 5.5. `scripts/check-empty.sh` — không restore vào DB đã có dữ liệu

~~~sh
#!/bin/sh
set -eu

if [ "${LAB_ROLE:-}" != "target" ]; then
    echo "Refuse empty-target check: LAB_ROLE is not target" >&2
    exit 64
fi

export PGPASSWORD="$(cat /run/secrets/db_password)"

# Project đích mới sẽ không có schema app.
app_schema_count="$(
    psql -X -A -t -v ON_ERROR_STOP=1 -c \
      "SELECT count(*) FROM pg_namespace WHERE nspname='app';"
)"

# Ngoài schema system, một DB đích mới chưa có bảng nghiệp vụ.
user_table_count="$(
    psql -X -A -t -v ON_ERROR_STOP=1 -c \
      "SELECT count(*) FROM pg_tables
       WHERE schemaname NOT IN ('pg_catalog', 'information_schema');"
)"

if [ "$app_schema_count" != "0" ] ||
   [ "$user_table_count" != "0" ]; then
    echo "Refuse restore: target has an app schema or user tables" >&2
    exit 75
fi

echo "Target verification: empty application schema/data"
~~~

**Không gọi phép kiểm tra này là chứng nhận an toàn tuyệt đối.** Một database vẫn có thể chứa custom extensions, functions, roles và objects khác dù không có table trong `pg_tables`. Với production, phục hồi vào **cluster/database mới có provenance rõ**, kiểm tra inventory/owner và phê duyệt target trước khi thực hiện bất kỳ lệnh ghi nào.

### 5.6. `scripts/restore.sh` — check quyền, archive, hash và target

~~~sh
#!/bin/sh
set -eu

if [ "${LAB_ROLE:-}" != "target" ]; then
    echo "Refuse restore: LAB_ROLE must be target" >&2
    exit 64
fi

if [ "${CONFIRM_RESTORE:-}" != "YES" ]; then
    echo "Refuse restore: set CONFIRM_RESTORE=YES explicitly" >&2
    exit 64
fi

: "${BACKUP_SET:?BACKUP_SET is required}"

if ! printf '%s' "$BACKUP_SET" |
    grep -Eq '^[0-9]{8}T[0-9]{6}Z$'; then
    echo "Invalid BACKUP_SET; expected YYYYMMDDTHHMMSSZ" >&2
    exit 64
fi

name="appdb-${BACKUP_SET}.dump"
archive="/backups/$name"
checksum="/backups/$name.sha256"

if [ ! -r "$archive" ] || [ ! -r "$checksum" ]; then
    echo "Archive or SHA-256 manifest missing or unreadable" >&2
    exit 66
fi

# Verify backup bytes before first write to target database.
(cd /backups && sha256sum -c "$name.sha256")

# Check custom-format TOC. Source/trust vẫn phải được xác nhận ngoài script.
pg_restore --list "$archive" >/dev/null

# Không xóa schema/tables đã tồn tại để cố restore.
sh /scripts/check-empty.sh

export PGPASSWORD="$(cat /run/secrets/db_password)"

pg_restore \
    --host="$PGHOST" \
    --username="$PGUSER" \
    --dbname="$PGDATABASE" \
    --no-owner \
    --no-acl \
    --single-transaction \
    --exit-on-error \
    "$archive"

echo "Restore complete: $name"
~~~

**Tại sao `--no-owner --no-acl` được đặt ở `pg_restore`?** Với custom-format archive, các tùy chọn này có ý nghĩa tại giai đoạn restore: đối tượng được tạo bởi user đích, không cố tái tạo mọi owner/grant từ source. Điều này giúp clone sang database mới với credentials khác nhưng **không có nghĩa đã phục hồi đầy đủ mô hình quyền production**. Khi dùng thật, cần kế hoạch roles/ACL/extension riêng.

**Tại sao `--single-transaction --exit-on-error`?** Restore các câu lệnh trong một transaction có thể giúp tránh để lại nửa database khi có lỗi SQL đối với kịch bản hỗ trợ. Tuy nhiên, không phải mọi phương pháp/công cụ/đối tượng nâng cao đều phù hợp với cùng chế độ; phải thử với schema thật và version phù hợp.

**Quan trọng:** `CONFIRM_RESTORE=YES` là lời xác nhận thủ công đơn giản, không phải một cơ chế approval mạnh. Ở production cần kiểm tra project/context/cluster identity và quyền operator độc lập với container environment.

## 6. Kiểm tra Compose model trước khi chạy

### Bước 1 — xác minh Docker Engine và hai cấu hình

Từ thư mục `compose-db-restore-lab`:

~~~bash
docker compose version
docker context show

docker compose -p lab-source \
  --env-file env/source.env config --quiet

docker compose -p lab-target \
  --env-file env/target.env config --quiet
~~~

Xem danh sách services, networks và volumes:

~~~bash
docker compose -p lab-source --env-file env/source.env \
  config --services

docker compose -p lab-source --env-file env/source.env \
  config --volumes

docker compose -p lab-target --env-file env/target.env \
  config --volumes
~~~

Kỳ vọng cả hai model có logical volume `pgdata`, nhưng khi triển khai project names khác nhau thì physical volumes khác nhau.

### Bước 2 — kiểm tra secret source không bị trộn

Trong **lab không có token plaintext trong model**, có thể dùng:

~~~bash
docker compose -p lab-source --env-file env/source.env config

docker compose -p lab-target --env-file env/target.env config
~~~

Đối chiếu:

- Source có `LAB_ROLE=source` ở `sql`, `backup`, `restore`.
- Target có `LAB_ROLE=target`.
- Source top-level secret file trỏ `.private/source/db_password`.
- Target top-level secret file trỏ `.private/target/db_password`.
- Mỗi project có `db` dùng `POSTGRES_PASSWORD_FILE=/run/secrets/db_password`.
- `backup` ghi vào bind mount `./backups`; `restore` đọc cùng thư mục nhưng `:ro`.
- `db` chỉ có network nội bộ, không published port.

**Bảo mật:** Không in raw `docker compose config` trong CI production nếu chứa environment nội suy/secret paths/hostname nhạy cảm. Dùng `config --quiet` cho validation và trích trường an toàn khi review. Kiểm tra thêm host shell variables có trùng `LAB_ROLE` hoặc `LAB_PASSWORD_FILE` để tránh override giá trị từ env file.

### Bước 3 — bảo đảm không có container cũ của hai project

~~~bash
docker compose -p lab-source --env-file env/source.env ps --all
docker compose -p lab-target --env-file env/target.env ps --all
docker compose ls --all
~~~

Một bài học chạy lần đầu nên chưa có container của `lab-source` hoặc `lab-target`. Nếu các project này **đã tồn tại**, không xóa/reuse vội: kiểm tra liệu chúng có đang giữ dữ liệu từ bài lab trước hay từ ứng dụng khác.

**Đổi project name khi cần** chỉ sau khi xác nhận tên mới chưa sử dụng và sửa đồng bộ mọi lệnh trong bài. Không tự lấy một project name đang chạy trên máy của người khác.

## 7. Chạy source, sao lưu và tạo project đích

Phần này là luồng thực hành chính. Tất cả lệnh được chạy trên **Docker Engine sandbox**, từ thư mục có `compose.yaml`. Giữ cùng một terminal khi dùng các shell variables `SOURCE_AT_BACKUP` và `BACKUP_SET`.

### Bước 1 — start PostgreSQL ở project nguồn

~~~bash
docker compose -p lab-source \
  --env-file env/source.env \
  up -d db

docker compose -p lab-source \
  --env-file env/source.env \
  ps --all
~~~

Đợi `db` đạt trạng thái `healthy`. Nếu hiển thị `starting`, hãy xem logs và chờ trong giới hạn hợp lý:

~~~bash
docker compose -p lab-source \
  --env-file env/source.env \
  logs --tail=50 db
~~~

**Lưu ý:** `pg_isready` báo server chấp nhận kết nối, **không tự chứng minh** các bảng nghiệp vụ đã tồn tại hoặc mật khẩu đúng. Kết nối SQL ở bước tiếp theo là kiểm tra riêng.

Không có published port PostgreSQL: container client `sql` sẽ kết nối bằng `PGHOST=db` trong network `lab-source`. Không cần dùng `localhost:5432` của máy host.

### Bước 2 — seed hai đơn hàng mẫu

~~~bash
docker compose -p lab-source \
  --env-file env/source.env \
  run --rm -T --no-deps sql /scripts/seed.sh
~~~

Kỳ vọng có log:

~~~text
CREATE SCHEMA
CREATE TABLE
INSERT 0 2
Source seeded with two example orders
~~~

Ở đây:

- `run` tạo **one-off container** từ service `sql`.
- `--rm` gỡ container one-off sau khi kết thúc.
- `-T` tắt pseudo-TTY, thuận tiện đọc kết quả trong script/CI.
- `--no-deps` tránh việc lệnh này tự start/recreate dependency ngoài dự kiến; vì vậy chúng ta đã chủ động start và kiểm tra `db` ở bước 1.
- `sql` có `entrypoint: ["/bin/sh"]` nên tham số `/scripts/seed.sh` được shell thực thi như script.
- `LAB_ROLE=source` do Compose service `environment` nhận từ `--env-file env/source.env` sau nội suy.

Chạy lại seed trên project đã seed sẽ thất bại ở `CREATE SCHEMA app`; đó là hành vi được thiết kế để **không âm thầm chèn bản ghi trùng**.

### Bước 3 — ghi fingerprint của nguồn trước backup

~~~bash
SOURCE_AT_BACKUP="$(
  docker compose -p lab-source \
    --env-file env/source.env \
    run --rm -T --no-deps sql /scripts/fingerprint.sh
)"

printf 'source-at-backup=%s\n' "$SOURCE_AT_BACKUP"
~~~

Dạng kết quả:

~~~text
source-at-backup=2|33300|<md5-digest>
~~~

Digest thực sẽ là một chuỗi 32 ký tự hex, được tính từ dữ liệu mẫu.

Nếu câu lệnh báo `relation "app.orders" does not exist` hoặc từ chối mật khẩu, **không tạo backup vội**: xác nhận đúng project, database, schema và secret source.

### Bước 4 — đặt ID backup duy nhất rồi chạy one-off backup job

~~~bash
BACKUP_SET="$(date -u +%Y%m%dT%H%M%SZ)"
printf 'backup-set=%s\n' "$BACKUP_SET"
~~~

Sau đó:

~~~bash
docker compose -p lab-source \
  --env-file env/source.env \
  run --rm -T --no-deps \
  -e BACKUP_SET="$BACKUP_SET" \
  backup
~~~

Nếu thành công, job in ví dụ:

~~~text
Backup ready: appdb-20261130T091500Z.dump
Checksum ready: appdb-20261130T091500Z.dump.sha256
~~~

Thời điểm thực tế tùy lúc chạy; **không copy timestamp minh họa** sang lệnh restore nếu khác shell variable.

**Vì sao `-e BACKUP_SET`?** Đây là biến điều khiển tên artifact cho **one-off container**, không phải password. Nó chỉ đến từ runtime CLI, không phải tự xuất toàn bộ nội dung `--env-file` vào container. Script kiểm tra định dạng để ngăn đưa path tùy ý vào tên file.

**Vì sao backup chạy trong source project?** Khi container kết nối hostname `db`, nó phải dùng network của project **lab-source**. Nếu chạy nhầm `-p lab-target`, ngay cả khi source/target cùng có service `db`, client sẽ kết nối **target**, không phải source. Guardrail `LAB_ROLE` từ chối backup nếu vai trò không đúng.

### Bước 5 — kiểm kê artifacts, không in password hay nội dung dump

~~~bash
ls -lh backups/
~~~

Kỳ vọng có tối thiểu:

~~~text
appdb-<BACKUP_SET>.dump
appdb-<BACKUP_SET>.dump.sha256
~~~

Với host Linux có quyền đọc file output:

~~~bash
(cd backups && \
  sha256sum -c "appdb-${BACKUP_SET}.dump.sha256")
~~~

Kỳ vọng:

~~~text
appdb-<BACKUP_SET>.dump: OK
~~~

**Vấn đề quyền thực tế:** Backup container mặc định có thể tạo artifacts với owner **root** và mode hạn chế trong bind mount; user host không nhất thiết đọc được chúng dù `ls` vẫn liệt kê. Nếu lệnh kiểm tra hash trên host trả `Permission denied`, **không đổi thư mục thành `chmod 777`**. Bài đã có kiểm tra checksum tự động **trong restore container** ở bước 10, chạy theo quyền container phù hợp. Trên host thật, quản lý output UID/GID/ACL hoặc uploader identity riêng đã được kiểm chứng.

Trên macOS có thể dùng `shasum -a 256 -c` thay cho `sha256sum -c` nếu định dạng checksum tương thích; Docker Desktop còn có layer file-sharing riêng, nên cần xác nhận quyền/khả năng đọc.

**Một archive chỉ nằm trong `./backups` trên cùng host không phải phương án DR.** Production phải chuyển artifact đến object storage/backup repository có encryption, retention, integrity và quyền đọc/xóa tách biệt.

### Bước 6 — thay đổi nguồn **sau** khi đã tạo backup

Bây giờ mới thêm một đơn hàng:

~~~bash
docker compose -p lab-source \
  --env-file env/source.env \
  run --rm -T --no-deps sql /scripts/add-after-backup.sh
~~~

Đo lại:

~~~bash
SOURCE_NOW="$(
  docker compose -p lab-source \
    --env-file env/source.env \
    run --rm -T --no-deps sql /scripts/fingerprint.sh
)"

printf 'source-before=%s\n' "$SOURCE_AT_BACKUP"
printf 'source-now=%s\n' "$SOURCE_NOW"

test "$SOURCE_NOW" != "$SOURCE_AT_BACKUP" &&
  echo "PASS: source changed after backup"
~~~

Kỳ vọng:

~~~text
source-before=2|33300|<digest-A>
source-now=3|40900|<digest-B>
PASS: source changed after backup
~~~

Nếu hai fingerprint vẫn giống nhau, chưa đủ bằng chứng về điểm restore; kiểm tra `add-after-backup.sh` có thực sự chạy trên source và SQL đã commit không.

**Quan trọng:** Không cập nhật hoặc ghi đè archive cũ sau bước này. Bản backup phải giữ trạng thái trước lần insert thứ ba.

### Bước 7 — khởi động project mới với named volume mới

Trước khi chạy, kiểm tra project target không có container hoặc volume có dữ liệu thật:

~~~bash
docker compose -p lab-target \
  --env-file env/target.env \
  ps --all

docker volume ls \
  --filter "label=com.docker.compose.project=lab-target"
~~~

Khi xác nhận target là lab disposable mới:

~~~bash
docker compose -p lab-target \
  --env-file env/target.env \
  up -d db

docker compose -p lab-target \
  --env-file env/target.env \
  ps --all
~~~

Target dùng cùng image `postgres:17-alpine` và database name `labdb` nhưng **secret password lấy từ `.private/target/db_password`**. Vì volume mới trống, PostgreSQL khởi tạo cluster mới với role `labadmin` và database `labdb`. Nó không tự có schema `app` vì bài không mount init SQL scripts vào database service.

Sau khi target `healthy`:

~~~bash
docker compose -p lab-target \
  --env-file env/target.env \
  run --rm -T --no-deps sql /scripts/check-empty.sh
~~~

Kỳ vọng:

~~~text
Target verification: empty application schema/data
~~~

**Nếu target đã có bảng/schema, không chạy `restore.sh` và không tự `down --volumes` để vượt qua guardrail.** Xác định vì sao volume/project tồn tại, ai sở hữu data, và tạo một target sandbox mới đã được phê duyệt.

### Bước 8 — chứng minh hai volume và network khác nhau

Liệt kê theo Compose project labels:

~~~bash
docker volume ls \
  --filter "label=com.docker.compose.project=lab-source"

docker volume ls \
  --filter "label=com.docker.compose.project=lab-target"

docker network ls \
  --filter "label=com.docker.compose.project=lab-source"

docker network ls \
  --filter "label=com.docker.compose.project=lab-target"
~~~

Thông thường:

~~~text
lab-source_pgdata
lab-target_pgdata
lab-source_db_net
lab-target_db_net
~~~

Tên vật lý thực tế có thể khác tùy Compose version/project name. **Điều cần xác nhận là source và target không trỏ cùng volume/network**, không phải chuỗi tên phải giống ví dụ từng ký tự.

Đối chiếu cấu hình service:

~~~bash
docker compose -p lab-source --env-file env/source.env \
  config --volumes

docker compose -p lab-target --env-file env/target.env \
  config --volumes
~~~

Cả hai có thể đều in logical volume `pgdata`. Đây **không mâu thuẫn** với việc physical volumes riêng; `config --volumes` liệt kê tên logical trong model, còn `docker volume ls`/`inspect` cho biết object thực trên Engine.

### Bước 9 — kiểm tra chuỗi backup được đưa tới đúng nơi

Trong lab source và target đang dùng **cùng thư mục project trên host**, nên cả hai có thể mount `./backups`. Đây là **đường vận chuyển artifact có chủ đích**:

~~~text
source container backup
       |
       v
Docker host ./backups/appdb-ID.dump
       |
       v
target container restore (mount read-only)
~~~

Các dữ liệu khác **không** được chia sẻ: `pgdata` của source và target vẫn là hai named volumes khác nhau, hai `db` ở hai networks riêng, passwords riêng.

Nếu source và target ở **hai Docker hosts khác nhau**, một bind mount `./backups` cùng tên sẽ không tự copy file từ host này sang host kia. Khi ấy cần:

1. Upload archive và checksum từ source host vào repository được phép.
2. Verify checksum/signature/trust khi nhận ở target host.
3. Giải mã bằng restore identity có quyền thích hợp.
4. Đưa archive vào đường dẫn `/backups` của **target host/runner** đã được cấp phép.
5. Chỉ sau đó mới bắt đầu `pg_restore`.

Không gửi database dump qua chat, issue tracker hoặc CI artifacts công khai.

### Bước 10 — restore vào project target mới

Kiểm tra lần cuối:

~~~bash
docker context show

docker compose -p lab-target \
  --env-file env/target.env \
  ps --all
~~~

Tất cả những điều sau phải đúng:

- Đang thao tác trên Engine sandbox mong muốn.
- Tham số `-p lab-target` là tên project đích đã kiểm tra.
- `--env-file env/target.env` chọn đúng file password target.
- Target PostgreSQL healthy và ứng dụng `app` chưa được seed.
- Archive `appdb-$BACKUP_SET.dump` cùng checksum tồn tại ở `./backups`.
- Backup đến từ project source do bạn kiểm soát, không phải từ nguồn tùy ý.
- Bạn đã kiểm tra ảnh hưởng của việc tạo schema/data mới và có quyền restore vào target.

Chạy **một lần**:

~~~bash
docker compose -p lab-target \
  --env-file env/target.env \
  run --rm -T --no-deps \
  -e BACKUP_SET="$BACKUP_SET" \
  -e CONFIRM_RESTORE=YES \
  restore
~~~

Kết quả kỳ vọng:

~~~text
appdb-<BACKUP_SET>.dump: OK
Target verification: empty application schema/data
Restore complete: appdb-<BACKUP_SET>.dump
~~~

Thứ tự guardrails trong script:

1. Kiểm tra `LAB_ROLE=target`.
2. Kiểm tra người vận hành cố ý đặt `CONFIRM_RESTORE=YES`.
3. Kiểm tra ID backup có format chấp nhận được.
4. Kiểm tra archive và checksum readable.
5. Kiểm tra SHA-256 và `pg_restore --list`.
6. Kiểm tra target chưa có schema/bảng nghiệp vụ.
7. Mới thực hiện `pg_restore`.

**Không phải mọi lỗi xảy ra đều rollback được tự động ngoài phạm vi SQL transaction.** Nếu app có external side effects, migrations, extensions hoặc nhiều database, cần quy trình restore/cutover rộng hơn.

### Bước 11 — đối chiếu fingerprint trước backup với target sau restore

~~~bash
TARGET_RESTORED="$(
  docker compose -p lab-target \
    --env-file env/target.env \
    run --rm -T --no-deps sql /scripts/fingerprint.sh
)"

printf 'source-at-backup=%s\n' "$SOURCE_AT_BACKUP"
printf 'target-restored=%s\n' "$TARGET_RESTORED"
printf 'source-now=%s\n' "$SOURCE_NOW"

test "$SOURCE_AT_BACKUP" = "$TARGET_RESTORED" &&
  echo "PASS: target matches source at backup time"

test "$SOURCE_NOW" != "$TARGET_RESTORED" &&
  echo "PASS: source post-backup changes were not replayed"
~~~

Kỳ vọng:

~~~text
source-at-backup=2|33300|<digest-A>
target-restored=2|33300|<digest-A>
source-now=3|40900|<digest-B>
PASS: target matches source at backup time
PASS: source post-backup changes were not replayed
~~~

**Đây là điểm chấm chính của bài thực hành.** Một container healthy và lệnh `pg_restore` exit 0 **chưa đủ**. Phải có bằng chứng dữ liệu target đúng snapshot và không làm mất thay đổi nguồn sau backup.

### Bước 12 — đọc source lần nữa để chứng minh không ghi đè

~~~bash
docker compose -p lab-source \
  --env-file env/source.env \
  run --rm -T --no-deps sql /scripts/fingerprint.sh

docker compose -p lab-source \
  --env-file env/source.env \
  ps --all

docker compose -p lab-target \
  --env-file env/target.env \
  ps --all
~~~

Kỳ vọng source vẫn có **3 đơn hàng**, target có **2**. Hai container PostgreSQL vẫn được quản lý bởi hai project độc lập.

Nếu source bất ngờ trở về 2 rows sau restore, đó là tín hiệu **rất nghiêm trọng**: có thể bạn dùng cùng project name, gắn chung volume, kết nối sai DB hoặc vô tình restore vào nguồn. Dừng các thao tác ghi tiếp theo và điều tra mount/project metadata.

## 8. Bảng kết quả thực hành cần ghi lại

Có thể dùng mẫu sau để ghi nhận bằng chứng, **không điền “PASS” trước khi thực sự chạy**:

| Kiểm tra | Kỳ vọng | Kết quả thực tế |
| --- | --- | --- |
| Docker context | Engine sandbox chính xác | ... |
| Source project | `lab-source`, DB healthy | ... |
| Target project | `lab-target`, DB healthy | ... |
| Project names khác nhau | `lab-source != lab-target` | ... |
| Physical `pgdata` volumes | Hai volumes khác nhau | ... |
| Secret sources | Hai file password khác nhau | ... |
| Source trước backup | `2 / 33300 / digest A` | ... |
| Archive | Custom-format dump tồn tại, catalog đọc được | ... |
| Checksum | `sha256sum -c` trả OK | ... |
| Source sau backup | `3 / 40900 / digest B` | ... |
| Target trước restore | Không có schema/bảng nghiệp vụ | ... |
| Target restore | Exit 0, không bị lỗi SQL | ... |
| Target fingerprint | Giống source-at-backup | ... |
| Source còn nguyên | Vẫn là 3 rows | ... |
| Role guardrails | Seed/restore sai role bị từ chối | ... |
| Dữ liệu sau `down` | Volume giữ theo mong đợi khi không `-v` | ... |

Khi cần chứng cứ CI, ghi **exit code, timestamps, names/IDs và safe metrics**; không ghi password hoặc dump chứa dữ liệu thật vào log.

## 9. Những phép thử từ chối thao tác sai (negative tests)

Một bài backup/restore tốt cần chứng minh **các guardrails từ chối** thao tác nhầm, không chỉ trường hợp thuận lợi.

Chỉ dùng **token giả, database lab và project sandbox**. Những lệnh dưới đây được thiết kế **thất bại an toàn**; không làm mất dữ liệu nếu guardrails còn nguyên.

### 9.1. Thử seed trên target — phải bị từ chối

~~~bash
docker compose -p lab-target \
  --env-file env/target.env \
  run --rm -T --no-deps sql /scripts/seed.sh
~~~

Kỳ vọng:

~~~text
Refuse to seed: target project is not source
~~~

Exit code phải khác 0. Nếu target vẫn chấp nhận seed, kiểm tra việc truyền `LAB_ROLE` và nội dung `seed.sh` trước khi tiếp tục dùng scripts.

### 9.2. Thử restore bằng project nguồn — phải bị từ chối

~~~bash
docker compose -p lab-source \
  --env-file env/source.env \
  run --rm -T --no-deps \
  -e BACKUP_SET="$BACKUP_SET" \
  -e CONFIRM_RESTORE=YES \
  restore
~~~

Kỳ vọng:

~~~text
Refuse restore: LAB_ROLE must be target
~~~

Script dừng **trước** khi đọc archive hoặc ghi SQL. Nếu lệnh không bị chặn, cần dừng thực hành và điều tra sai lệch model/script.

### 9.3. Thử restore thiếu xác nhận — phải bị từ chối

~~~bash
docker compose -p lab-target \
  --env-file env/target.env \
  run --rm -T --no-deps \
  -e BACKUP_SET="$BACKUP_SET" \
  restore
~~~

Kỳ vọng:

~~~text
Refuse restore: set CONFIRM_RESTORE=YES explicitly
~~~

Ngay cả khi đang ở target, operator cũng phải biểu thị chủ ý. Trong CI/production, phê duyệt cần mạnh hơn một biến môi trường: RBAC/allowlist, identity, tickets và audit.

### 9.4. Thử restore lặp lại — phải bị từ chối vì đích đã có schema

Sau khi bài restore thật ở bước 10 đã thành công, chỉ trên target lab:

~~~bash
docker compose -p lab-target \
  --env-file env/target.env \
  run --rm -T --no-deps \
  -e BACKUP_SET="$BACKUP_SET" \
  -e CONFIRM_RESTORE=YES \
  restore
~~~

Kỳ vọng SHA-256 vẫn OK, nhưng `check-empty.sh` từ chối vì schema `app` đã tồn tại:

~~~text
Refuse restore: target has an app schema or user tables
~~~

Script **không tự DROP/DELETE** schema hoặc các bản ghi hiện hữu. Một lần restore lần hai chỉ được thực hiện trên **target mới/trống** và có lý do được phê duyệt.

### 9.5. Thử thiếu archive — phải từ chối trước khi ghi

Chọn một timestamp giả chắc chắn không có trong lab:

~~~bash
docker compose -p lab-target \
  --env-file env/target.env \
  run --rm -T --no-deps \
  -e BACKUP_SET=19990101T000000Z \
  -e CONFIRM_RESTORE=YES \
  restore
~~~

Kỳ vọng:

~~~text
Archive or SHA-256 manifest missing or unreadable
~~~

Đừng tạo archive giả để vượt qua phép thử. Nếu đã có backup với ID này do hoàn cảnh đặc biệt, chọn một ID khác chắc chắn không tồn tại.

### 9.6. Các phép thử **không nên** làm trên project có dữ liệu cần giữ

- Không thử `docker compose down --volumes` để xem database “có mất thật không”.
- Không mount volume `lab-source_pgdata` vào target để “đỡ phải dump”.
- Không cố ý làm hỏng file backup duy nhất hoặc file secret nguồn.
- Không thử `pg_restore --clean` trên database nguồn.
- Không thêm `DROP SCHEMA app CASCADE` vào script khôi phục để cho phép restore lặp.
- Không dùng production database dump chưa ẩn danh để luyện phép thử ở môi trường của developer.
- Không làm phép thử phá Docker daemon/host khi chỉ cần đánh giá một DB project.

Các trường hợp rủi ro phải được mô phỏng trong một sandbox riêng, dùng dữ liệu disposable và có kế hoạch backup/rollback.

## 10. Dọn dẹp đúng project mà không xóa nhầm dữ liệu

### 10.1. Phân biệt `stop`, `down` và `down --volumes`

| Thao tác | Container | Network do Compose quản lý | Named volume `pgdata` | Backup files host |
| --- | --- | --- | --- | --- |
| `stop` | Giữ container ở trạng thái stopped | Thường vẫn tồn tại | Giữ | Giữ |
| `down` | Gỡ container | Gỡ network do project tạo | **Mặc định giữ** | Giữ |
| `down --volumes` | Gỡ container | Gỡ network | **Có thể xóa** named volume do project khai báo | Giữ, vì `./backups` là bind-mounted host directory |
| Xóa `./backups` bằng thao tác host | Không trực tiếp | Không | Không | **Xóa artifact**, cần chính sách riêng |

**Không nhầm backup với named volume nguồn.** Backup được tạo là archive `appdb-ID.dump` ở thư mục host; `pgdata` là dữ liệu sống của PostgreSQL.

### 10.2. Sau lab, chọn một trong hai hướng

Nếu muốn giữ hai DB để kiểm tra thêm, **không cần dọn** ngay. Có thể chỉ dừng:

~~~bash
docker compose -p lab-source --env-file env/source.env stop db
docker compose -p lab-target --env-file env/target.env stop db
~~~

Khi hoàn thành toàn bộ bài và muốn gỡ containers/networks nhưng **giữ dữ liệu**:

~~~bash
docker compose -p lab-source \
  --env-file env/source.env \
  --profile tools --profile backup --profile restore \
  down

docker compose -p lab-target \
  --env-file env/target.env \
  --profile tools --profile backup --profile restore \
  down
~~~

Named volumes thường còn và có thể dùng lại khi `up` đúng project:

~~~bash
docker volume ls \
  --filter "label=com.docker.compose.project=lab-source"

docker volume ls \
  --filter "label=com.docker.compose.project=lab-target"
~~~

### 10.3. Chỉ xóa volumes khi dữ liệu hoàn toàn disposable

Nếu, và **chỉ nếu**, đã xác nhận toàn bộ là lab mới tạo và không còn cần bảo toàn source/target:

~~~bash
docker compose -p lab-source \
  --env-file env/source.env \
  --profile tools --profile backup --profile restore \
  down --volumes

docker compose -p lab-target \
  --env-file env/target.env \
  --profile tools --profile backup --profile restore \
  down --volumes
~~~

**Đây là lệnh có thể phá hủy dữ liệu**, không phải bước cần thiết để hoàn thành bài. Không chạy theo thói quen. Với PostgreSQL đang chứa dữ liệu thật, hãy kiểm tra backup/restore, ownership và sự phê duyệt trước mọi thao tác cleanup.

Thư mục `./backups` và `.private` **không bị `down --volumes` xóa**. Chúng cần retention/secret rotation/secure deletion theo chính sách host riêng.

### 10.4. Cách chạy lại bài từ đầu

Nếu muốn làm lại với source/target trống:

1. Xác nhận hai project là **sandbox do bạn sở hữu**.
2. Dừng/gỡ đúng projects, cân nhắc việc xóa named volumes **chỉ** sau khi xác nhận dữ liệu disposable.
3. Giữ hoặc chuyển archive cũ sang kho lưu trữ theo chính sách; không ghi đè tên backup set đã tồn tại.
4. Tạo project lại, không cần thay source/target passwords trừ khi có lý do rotation.
5. Chạy seed một lần trên source.
6. Dùng `BACKUP_SET` mới.
7. Ghi lại fingerprint mới và thực hiện restore vào target trống.
8. Xác minh kết quả; không coi `config --quiet` là dấu hiệu DB đã mới.

**Khôi phục dữ liệu và reset môi trường là hai nghiệp vụ khác nhau.** Dùng một quy trình reset lab riêng; không sửa `restore.sh` để tự xóa mọi bảng mỗi khi muốn thử lại.

## 11. Chẩn đoán sự cố có phương pháp

### 11.1. Tình huống thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và hướng xử lý |
| --- | --- | --- |
| `docker compose config` báo `LAB_ROLE is required` | Thiếu `--env-file` hoặc biến chưa khai báo | Chọn đúng `env/source.env` hoặc `env/target.env` |
| Model target dùng secret path của source | Biến shell `LAB_PASSWORD_FILE` override env-file, chọn nhầm file | Kiểm tra model an toàn, host vars, secret source; không chạy tiếp |
| Hai project chỉ thấy một DB | Dùng trùng `-p`, `COMPOSE_PROJECT_NAME` hoặc top-level `name` cố định | Xem `docker compose ls --all` và `-p` trong tất cả lệnh |
| Source và target cùng volume | Dùng `external` hoặc `volumes.name` cố định, mount host PGDATA chung | `docker volume inspect`, sửa topology; dừng viết dữ liệu |
| `db` container healthy nhưng SQL auth fail | Password file không đúng, role password khác, DB name sai | Xác nhận `POSTGRES_PASSWORD_FILE`, secret grant, credentials hiện có |
| Thay password file nhưng DB cũ không nhận mật khẩu mới | Official image chỉ dùng init vars khi data directory mới | Đổi password role bằng quy trình DB riêng; không xóa volume |
| Container báo `Permission denied` đọc secret | File-backed secret mode/UID/GID không khớp | Kiểm tra quyền nguồn và UID trong container; không dùng `chmod 777` |
| `pg_isready` trả healthy nhưng không có bảng `app.orders` | Healthcheck chỉ phản ánh PostgreSQL chấp nhận kết nối | Chạy `seed.sh` trên source đúng một lần, kiểm tra SQL |
| `seed.sh` chạy lại báo `schema app already exists` | Source đã được seed | Không seed lại; dùng fingerprint/đối chiếu hiện trạng |
| `seed.sh` bị từ chối trên target | `LAB_ROLE=target` | Đúng guardrail; không đổi role chỉ để vượt qua |
| Backup không có file output | Job fail, host mount sai, thiếu disk space hoặc permission | `run` exit code, logs, quyền `./backups` và đường dẫn trong model |
| Backup báo `already exists` | Trùng `BACKUP_SET` hoặc artifact partial | Dùng ID mới sau khi điều tra file cũ, không ghi đè |
| `sha256sum -c` fail | Archive bị đổi/hỏng hoặc manifest không tương ứng | Dừng restore, xác minh nguồn backup và copy lại artifact đáng tin |
| Host không đọc được file backup | Container rootful tạo file mode hạn chế | Xem owner/permissions; check checksum trong restore container, sửa quyền theo policy |
| `pg_restore --list` fail | File không phải custom dump hợp lệ hoặc bị hỏng | Kiểm tra archive, hash, version và backup logs |
| Restore báo `Target verification ...` fail | Target đã có app schema/tables | Không xóa data; chọn target mới/trống hoặc kế hoạch migration được duyệt |
| Restore thất bại vì thiếu extension/role | Dump chứa dependencies ngoài target | Kiểm tra TOC, extension version và globals, kế hoạch roles/ACL |
| Restore lỗi ownership/ACL | Source role không có trong target | Dùng `--no-owner --no-acl` khi phù hợp, tái cấp quyền theo chính sách |
| Restore SQL lỗi dù checksum OK | Checksum chỉ chứng minh bytes; schema/version/permissions có vấn đề | Đọc pg_restore stderr, thử trong DB mới, không sửa archive tùy tiện |
| Target có 3 rows thay vì 2 | Restore nhầm backup mới hoặc target đã bị seed, sai project | So `BACKUP_SET`, fingerprint, DB/volume identity |
| Source còn 2 rows khi mong 3 | Chưa chạy `add-after-backup.sh` hoặc chạy nhầm target | Xem guardrail/logs và SQL count nguồn |
| Source mất dữ liệu khi restore target | Có thể cùng project/volume hoặc sai credentials/endpoint | Dừng thao tác, thu thập metadata, thực hiện incident response |
| `run sql` không tìm script | Mount `./scripts:/scripts:ro` sai cwd/path | Chạy từ project root, `config` và xem mount target |
| `docker compose run` tự start DB ngoài ý muốn | Không dùng `--no-deps` và service có dependency | Chủ động start DB trước rồi dùng `--no-deps` |
| Network `db` không resolve | Container không cùng Compose network, sai service name | Xem `networks` và hostname `db` từ container client |
| `pg_dump`/`pg_restore` version incompatibility | Client/server major khác | Pin cùng major trong lab, kiểm tra vendor compatibility thực |
| Backup trên source host không có ở target host | Hai hosts có filesystem độc lập | Copy qua repository tin cậy, verify SHA/signature, đường dẫn/permission |
| Source DB không nhận writes sau reboot | Volume/disk full, PostgreSQL recovery còn chạy | Xem DB logs, storage/quota, đừng xóa PGDATA |
| `down --volumes` xóa target | Chạy cleanup phá hủy | Restore từ backup, phân tích quyền và cải thiện guardrails |
| Backup archive chứa dữ liệu nhạy cảm | Production data được export vào host staging không kiểm soát | Cô lập, mã hóa, phân quyền, audit, rotate secrets nếu lộ |
| Chạy đúng file nhưng sai Docker daemon | Docker context trỏ remote host | `docker context show`, change approval trước thao tác ghi |

### 11.2. Bộ lệnh quan sát ưu tiên không phá hủy

~~~bash
# Đúng Docker Engine và hai Compose projects?
docker context show
docker compose ls --all

# Hai project có những containers nào?
docker compose -p lab-source --env-file env/source.env ps --all
docker compose -p lab-target --env-file env/target.env ps --all

# PostgreSQL đang gặp vấn đề gì?
docker compose -p lab-source --env-file env/source.env \
  logs --tail=50 db

docker compose -p lab-target --env-file env/target.env \
  logs --tail=50 db

# Model có đúng service, profiles, named volumes không?
docker compose -p lab-source --env-file env/source.env \
  config --quiet

docker compose -p lab-target --env-file env/target.env \
  config --volumes

# Đọc tên physical volumes theo project label.
docker volume ls --filter "label=com.docker.compose.project=lab-source"
docker volume ls --filter "label=com.docker.compose.project=lab-target"

# Chỉ liệt kê artifacts, không cat dump/password.
ls -lh backups/
~~~

Nếu lệnh có thể in resolved environment, secret sources, mount host paths hoặc credentials, chỉ thu thập những trường cần thiết và giới hạn người xem. Không copy toàn bộ `docker inspect`/`docker compose config` production lên kênh công khai.

### 11.3. Khi thấy database không kết nối được sau khi đổi secret

Một lỗi đặc trưng của PostgreSQL official image:

~~~text
Lần 1: tạo pgdata với POSTGRES_PASSWORD_FILE=old_password
Lần 2: thay file secret bằng new_password
Lần 3: docker compose restart db
Kết quả: cluster cũ vẫn có password role ban đầu
~~~

Với volume `PGDATA` đã tồn tại, entrypoint không chạy lại toàn bộ quá trình init role. Cần thao tác PostgreSQL `ALTER ROLE`/rotation phù hợp rồi cập nhật client credentials, không xóa volume để ép init.

Trong lab, source/target dùng hai volumes **mới** từ đầu nên mỗi volume được init bằng password tương ứng. Một khi đã có dữ liệu, thay secret file không tự chuyển đổi credentials của cluster.

## 12. Mở rộng bài lab theo nhu cầu thực tế

### 12.1. Từ backup trực tiếp sang backup role chỉ đọc

Bài tập chính dùng `labadmin` vì cần tối ưu tính tái tạo cho người học. Với môi trường thật, nên thiết kế một role backup chỉ có quyền:

~~~sql
GRANT CONNECT ON DATABASE appdb TO backup_reader;
GRANT USAGE ON SCHEMA app TO backup_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA app TO backup_reader;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA app TO backup_reader;
~~~

Ngoài ra, objects mới cần `ALTER DEFAULT PRIVILEGES` cho đúng role tạo objects; RLS, extensions, large objects và metadata đặc thù có thể đòi quyền bổ sung được review. Không tự trao `SUPERUSER` chỉ vì gặp một permission error.

Tách `backup_reader_password` khỏi admin secret, grant **chỉ cho service backup**. Restore target dùng identity riêng và approval. Một người có thể dùng role backup vẫn đọc được dữ liệu trong phạm vi quyền `SELECT`, vì vậy cần audit và bảo vệ dump.

### 12.2. Khi source và target ở hai hosts khác nhau

Lab dùng chung `./backups` vì hai project nằm trên **một Docker host sandbox**. Để copy sang host mới, nên có:

1. Backup artifact hoàn chỉnh, catalog hợp lệ, SHA-256 và metadata nguồn.
2. Kho off-host có TLS/encryption-at-rest; immutable nếu threat model yêu cầu.
3. Uploader identity có quyền chỉ ghi bản mới, tách quyền delete.
4. Target reader identity được duyệt và có quyền giải mã/tải đúng environment.
5. Kiểm tra tính toàn vẹn và publisher identity (signature/attestation) sau tải.
6. Kiểm tra image, PostgreSQL version, extensions, locale, roles và data storage target.
7. Restore drill vào database cô lập trước cutover.
8. Audit thời gian phục hồi, dữ liệu đã mất so với recovery point và người phê duyệt.

Không giả định `-p lab-target` ở host B sẽ tự tìm dữ liệu trong Docker volumes của host A.

### 12.3. Khi một DB chưa đủ để phục hồi ứng dụng

Một ứng dụng nhiều tầng có thể lưu:

- PostgreSQL: đơn hàng và đường dẫn file.
- File uploads: một named volume khác hoặc object storage.
- Redis: cache/session/queue.
- Configs, certs và secrets: nguồn riêng.
- Container images và schema migrations: release artifacts.

Một database dump **không đồng bộ** với các tài sản ngoài database. Nếu API ghi record và file riêng, cần **consistency point** giữa DB backup và uploads snapshot, hoặc object versioning/outbox/reconciliation. Không gọi một tập archive cùng timestamp là atomic snapshot khi không có cơ chế nhất quán được chứng minh.

### 12.4. Khi RPO/RTO nghiêm ngặt hơn bài lab

| Yêu cầu | Giới hạn `pg_dump -Fc` định kỳ | Hướng nghiên cứu |
| --- | --- | --- |
| RPO 10 phút trên DB ghi liên tục | Dump mỗi ngày có thể mất nhiều giờ dữ liệu | Base backup + WAL/PITR hoặc dịch vụ managed DB tương đương |
| Restore DB rất lớn trong 15 phút | Logical restore có thể chậm | Physical backup, snapshots, parallel restore, warm standby |
| Nhiều project/hosts độc lập | Backup file local không tự chuyển host | Off-host repository, versioned artifacts và IAM |
| Zero data loss | Dump không đồng nghĩa zero RPO | Synchronous replication/transaction semantics và DR architecture |
| Xóa hoặc ransomware | File dump dễ bị xóa nếu cùng host/identity | Immutable/offline copy, encryption, least privilege |
| Tái tạo ứng dụng hoàn chỉnh | Chỉ DB chưa đủ | Compose release, images/digests, config, secrets, uploads và smoke tests |

### 12.5. Đổi từ restore vào DB trống sang cutover ứng dụng

Lab chỉ phục hồi dữ liệu, **chưa chuyển traffic**. Trong triển khai thật, còn cần:

1. Kiểm tra consistency của DB và dữ liệu phụ thuộc.
2. Kiểm tra login, read/write, row-level permissions và performance.
3. Kiểm tra mọi client không còn ghi vào source khi chuẩn bị cutover.
4. Quyết định DNS/gateway/connection-string migration.
5. Giải quyết các giao dịch phát sinh sau recovery point, tránh split-brain.
6. Đặt thời điểm cutover được duyệt, rollback path và thời gian quan sát.
7. Đảm bảo secrets và quyền ứng dụng trên target không dùng chung source credentials ngoài ý muốn.
8. Ghi số liệu RPO/RTO thực sau chuyển đổi.

**Đừng gọi việc restore thành công đồng nghĩa ứng dụng đã chuyển sang project mới.** Project đích có dữ liệu vẫn cần app stack, network, secrets và kết nối đúng target.

## 13. Checklist đánh giá bài thực hành

1. **Docker context** đã được xác nhận là sandbox được phép.
2. Hai project có tên rõ ràng: `lab-source` và `lab-target`.
3. File Compose dùng chung, không có `container_name` hoặc `name` cố định làm trùng namespace.
4. Hai project dùng named volumes `pgdata` **khác physical object**.
5. Hai project dùng network riêng, PostgreSQL không publish host port.
6. Có `healthcheck` và biết nó không chứng minh schema/SQL data đúng.
7. `env/source.env` và `env/target.env` khác source secret file, không chứa password giá trị thật.
8. Các service cần secret mới được grant `db_password`.
9. Không mount Docker socket cho backup/restore containers.
10. Thư mục `./backups` được giới hạn quyền host, không được commit lên Git.
11. `seed.sh` chỉ chạy ở source và tạo đúng **2** đơn hàng.
12. `fingerprint.sh` trước backup có row count **2**, tổng **33300**.
13. Backup sử dụng PostgreSQL logical dump `-Fc`, không copy raw PGDATA.
14. Backup được chạy từ **lab-source**, kết nối hostname `db` đúng network.
15. `BACKUP_SET` là ID duy nhất có định dạng rõ.
16. Archive có tên `appdb-ID.dump` và file `.sha256` tương ứng.
17. File `.part` không bị công bố như backup đã hoàn thành.
18. `pg_restore --list` của archive đọc được.
19. Bản backup có checksum và được kiểm tra **trước restore**.
20. `add-after-backup.sh` khiến source có **3** đơn hàng, tổng **40900**.
21. Target được tạo mới với **volume và password riêng**, không reattach source PGDATA.
22. Target empty-check pass trước khi ghi dữ liệu.
23. Restore có xác nhận `CONFIRM_RESTORE=YES` và chỉ cho `LAB_ROLE=target`.
24. Restore không tự xóa schema/table tồn tại.
25. Restore dùng `--no-owner --no-acl` theo phạm vi của lab.
26. Target fingerprint sau restore **bằng** source fingerprint ở thời điểm backup.
27. Source fingerprint hiện tại **khác** target do có đơn hàng sau backup.
28. Source không bị mất dữ liệu sau thao tác restore.
29. Negative tests từ chối seed target, restore source, thiếu xác nhận và restore lặp.
30. Không dùng `down --volumes`/`prune` để “làm sạch” trong quy trình backup.
31. Nhận diện giới hạn: dump một DB không tự backup roles toàn cluster, uploads, secrets hoặc external services.
32. Có hướng mở rộng cho backup off-host, RBAC, encryption, PITR, restore drill và cutover.

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao dùng `-p lab-source` và `-p lab-target`?  
**Đáp án:** Để tạo hai Compose projects riêng dù dùng cùng file và service names; từ đó tách containers/networks/named volumes.

**Câu 2.** Hai project cùng có service `db` có nghĩa chúng chạy một PostgreSQL container không?  
**Đáp án:** Không. Service name có phạm vi trong project; hai `-p` khác nhau tạo hai container và network khác nhau.

**Câu 3.** Nếu đặt `volumes.pgdata.name: shared_pgdata` cố định, còn bảo đảm tách dữ liệu không?  
**Đáp án:** Không. Hai projects có thể trỏ chung volume; phải review physical names/external semantics.

**Câu 4.** `--env-file env/target.env` tự đưa mọi biến vào process container không?  
**Đáp án:** Không. Nó cấp nguồn nội suy; chỉ những biến được khai báo ở `services.*.environment` hoặc `env_file` sẽ vào environment container.

**Câu 5.** Secret file của source và target có thể cùng target path `/run/secrets/db_password` không?  
**Đáp án:** Có. Target logical trong container giống nhau nhưng **source file khác nhau**, do Compose model được nội suy theo môi trường.

**Câu 6.** Tại sao không publish PostgreSQL port ra host?  
**Đáp án:** Client backup/restore cùng project dùng service DNS `db:5432`; published port không cần thiết, tạo thêm xung đột và bề mặt truy cập.

**Câu 7.** `pg_isready` healthy có chứng minh bảng `app.orders` đã tồn tại không?  
**Đáp án:** Không. Nó kiểm tra server đang chấp nhận kết nối, cần SQL/schema checks riêng.

**Câu 8.** Vì sao không tar trực tiếp `PGDATA` của PostgreSQL đang chạy?  
**Đáp án:** Raw file copy lúc DB ghi không đảm bảo transaction consistency; dùng `pg_dump` hoặc công cụ physical backup có protocol phù hợp.

**Câu 9.** `pg_dump -Fc` tạo gì?  
**Đáp án:** Custom-format logical archive của database đã chọn để dùng với `pg_restore`.

**Câu 10.** `pg_dump` có tự backup mọi roles và tablespaces toàn cluster không?  
**Đáp án:** Không. Phải lập kế hoạch cluster globals riêng nếu cần.

**Câu 11.** Tại sao không hard-code password vào YAML?  
**Đáp án:** Dễ lộ qua Git/config/log; nên cấp secret per-service, quản lý source và rotation riêng.

**Câu 12.** `LAB_ROLE=source/target` có phải phân quyền mạnh không?  
**Đáp án:** Không. Đây chỉ là guardrail lab; phải dùng DB grants, host/IAM và approval khi vận hành thật.

**Câu 13.** Tại sao backup file có đuôi `.part` khi đang tạo?  
**Đáp án:** Để phân biệt artifact chưa hoàn tất với archive sẵn sàng sử dụng.

**Câu 14.** Checksum SHA-256 giúp gì và không giúp gì?  
**Đáp án:** Phát hiện bytes thay đổi khi checksum đáng tin; không thay chữ ký/immutability nếu kẻ tấn công có thể sửa cả file lẫn hash.

**Câu 15.** `pg_restore --list` đọc được catalog đã chứng minh data khôi phục được chưa?  
**Đáp án:** Chưa. Cần restore thật vào target độc lập và kiểm tra dữ liệu/schema/nghiệp vụ.

**Câu 16.** Vì sao restore phải kiểm tra target empty?  
**Đáp án:** Để tránh ghi chồng dữ liệu tồn tại và phát hiện nhầm project/volume trước khi thay đổi database.

**Câu 17.** `--no-owner --no-acl` trong restore có mục đích gì?  
**Đáp án:** Tránh cố áp lại owner/privileges của source trong target clone; quyền production cần tạo riêng.

**Câu 18.** Trong lab sau backup, source có mấy đơn hàng?  
**Đáp án:** Sau khi chạy `add-after-backup.sh`, source có 3 đơn hàng với tổng 40900 cents.

**Câu 19.** Target sau restore nên có mấy đơn hàng?  
**Đáp án:** Hai đơn, tổng 33300 cents, khớp fingerprint source trước backup.

**Câu 20.** Nếu target có 3 đơn ngay sau restore thì kiểm tra điều gì?  
**Đáp án:** ID archive, thời điểm backup, target có dữ liệu cũ, project name, network và volumes có bị dùng chung hay không.

**Câu 21.** Vì sao ghi fingerprint trước và sau backup?  
**Đáp án:** Để chứng minh target phản ánh đúng recovery point chứ không chỉ có bảng dữ liệu nào đó.

**Câu 22.** `docker compose down` mặc định có xóa named volume `pgdata` không?  
**Đáp án:** Không; `down --volumes` mới có thể xóa named volumes do project quản lý.

**Câu 23.** `down --volumes` có xóa file `./backups` của host không?  
**Đáp án:** Không theo semantics xóa named volumes; bind-mounted host directory phải được quản lý riêng.

**Câu 24.** Hai Docker hosts khác nhau có tự chia sẻ `./backups` chỉ vì dùng cùng Compose file không?  
**Đáp án:** Không. Cần cơ chế chuyển backup có kiểm soát giữa hosts và verify tại nơi nhận.

**Câu 25.** Vì sao không đưa production dump lên laptop developer để test?  
**Đáp án:** Dump có thể chứa dữ liệu cá nhân hoặc credentials trong bảng; cần quyền, môi trường an toàn, encryption và dữ liệu synthetic/anonymized.

**Câu 26.** Việc restore target xong có tự chuyển ứng dụng/traffic sang target không?  
**Đáp án:** Không. Cần app config, secrets, gateway/DNS và kế hoạch cutover.

**Câu 27.** `pg_dump` định kỳ có tự cung cấp PITR không?  
**Đáp án:** Không. Cần base backup/WAL archiving hoặc giải pháp phù hợp RPO.

**Câu 28.** Vì sao không dùng cùng password source và target?  
**Đáp án:** Phân tách credential giảm khả năng truy cập sai môi trường; cũng giúp phát hiện việc chọn nhầm secret source.

**Câu 29.** Tại sao project name khác chưa phải ranh giới bảo mật tuyệt đối?  
**Đáp án:** Docker daemon admin và host có thể quản lý nhiều projects; external volumes/networks vẫn có thể được chia sẻ.

**Câu 30.** Bằng chứng cuối cùng nào xác nhận bài thực hành hoàn thành?  
**Đáp án:** Archive/hash hợp lệ, project/volumes tách biệt, source trước backup và target sau restore cùng fingerprint 2/33300, source hiện tại vẫn 3/40900, negative tests và cleanup không phá dữ liệu.

**Ghi nhớ:** **Phục hồi vào project mới = dữ liệu được chuyển bằng backup/restore đã xác minh, còn container/network/volume/credential mới thuộc về project đích.** Đừng nhầm việc đổi `-p` với một bản sao dữ liệu, đừng dùng chung PGDATA, và đừng dùng `down --volumes` như một bước “làm mới” trong quy trình backup.

## Tài liệu tham khảo

- Docker Docs — [Specify a project name](https://docs.docker.com/compose/how-tos/project-name/): project names, `-p` precedence và phạm vi resource.
- Docker Docs — [Use volumes in Docker Compose](https://docs.docker.com/compose/how-tos/volumes/): named volumes và cách Compose tạo/giữ dữ liệu.
- Docker Docs — [Docker Engine volumes](https://docs.docker.com/engine/storage/volumes/): volume lifecycle, backup/restore/migration.
- Docker Docs — [Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): project networks và service-name DNS.
- Docker Docs — [Manage secrets in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/): source files, `/run/secrets` và per-service grants.
- Docker Docs — [Startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on` và `service_healthy`.
- Docker Docs — [Use profiles](https://docs.docker.com/compose/how-tos/profiles/): one-off services và profile activation.
- Docker Docs — [`docker compose run`](https://docs.docker.com/reference/cli/docker/compose/run/): `--rm`, `--no-deps`, `-e` và one-off service commands.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): validate model, interpolation, service/volume names.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): giới hạn `down` và rủi ro `--volumes`.
- PostgreSQL 17 Docs — [`pg_dump`](https://www.postgresql.org/docs/17/app-pgdump.html): logical consistent dump, custom format và scope một database.
- PostgreSQL 17 Docs — [`pg_restore`](https://www.postgresql.org/docs/17/app-pgrestore.html): catalog, `--single-transaction`, `--exit-on-error`, `--no-owner`, `--no-acl`.
- PostgreSQL 17 Docs — [`pg_dumpall`](https://www.postgresql.org/docs/17/app-pg-dumpall.html): backup cluster-wide/global roles.
- PostgreSQL 17 Docs — [Continuous archiving and PITR](https://www.postgresql.org/docs/17/continuous-archiving.html): WAL và recovery point.
- Docker Official Image — [PostgreSQL](https://github.com/docker-library/docs/blob/master/postgres/README.md): `POSTGRES_PASSWORD_FILE`, init DB, versioned data directory.
