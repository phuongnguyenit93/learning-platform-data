# Tách migration thành công việc một lần khi phù hợp

## 1. Vì sao không để mọi container ứng dụng tự chạy migration?

Một ứng dụng được triển khai bằng Docker Compose thường có API, database, Redis, worker và một hoặc nhiều dịch vụ kiểm thử. Khi ứng dụng cập nhật phiên bản, cấu trúc database (schema) có thể cần đổi: thêm bảng, cột, index, ràng buộc hoặc cập nhật dữ liệu hiện có.

Cách dễ viết lúc đầu là đặt lệnh migration ngay trong `command` hoặc `entrypoint` của API:

```sh
# Mẫu chống chỉ định khi nhiều replica cùng khởi động
python manage.py migrate
exec python -m app
```

Với một container development, cách này có thể trông ổn. Nhưng khi có nhiều replica/API worker cùng khởi động, **nhiều tiến trình có thể cùng đụng vào schema**:

- Hai API cùng thử `ALTER TABLE` hoặc tạo index; một tiến trình bị lock, tiến trình kia báo duplicate object.
- API bị restart vì lỗi runtime khiến migration bị chạy lại ngoài lịch triển khai.
- Migration thất bại nhưng script vẫn chạy app do không kiểm tra exit code, khiến ứng dụng dùng schema chưa tương thích.
- Quyền thực thi DDL bị cấp cho mọi API replica, làm tăng rủi ro bảo mật.
- Việc rollback image ứng dụng không đồng nghĩa rollback được schema/database đã thay đổi.
- Việc scale API từ một lên nhiều container làm tăng số tiến trình có thể khởi chạy migration.

Một phương án phổ biến là **tách migration thành một công việc (job) có điểm bắt đầu, điểm kết thúc và exit code rõ ràng**, chạy trước khi ứng dụng phiên bản mới nhận công việc.

Trong chương **Cơ sở dữ liệu và khởi tạo** của module **DEVOPS_DOCKER_COMPOSE**, bài học này hướng dẫn **khi nào nên dùng migration one-off, tổ chức Compose như thế nào, chặn startup nếu migration thất bại và giữ dữ liệu an toàn**. Trọng tâm là một stack nhiều container có PostgreSQL, secret, named volume, healthcheck, network nội bộ và một service chỉ khởi động sau khi migration hoàn tất thành công.

> **Nguyên tắc:** migration là **bước thay đổi trạng thái database có kiểm soát**, không chỉ là “chạy thêm một container”. Tách thành job giúp quản lý thứ tự, log, exit code và quyền; nhưng việc **chạy đúng một lần trên thực tế** còn cần migration tool, bảng phiên bản và cơ chế xử lý chạy lại hoặc chạy đồng thời.

## 2. Phân biệt khởi tạo database, migration và seed dữ liệu

Ba việc thường bị gọi chung là “init database” nhưng có vòng đời khác nhau.

| Loại công việc | Mục tiêu | Khi nào thực hiện? | Rủi ro khi lặp lại |
|---|---|---|---|
| **Bootstrap/initialization** | Tạo database, user, data directory ban đầu | Khi triển khai một DB mới, còn trống | Có thể phá dữ liệu nếu giả định DB luôn sạch |
| **Schema migration** | Chuyển cấu trúc từ phiên bản N sang N+1 | Khi phát hành thay đổi cần schema mới | DDL trùng, lock, lỗi tương thích hoặc mất dữ liệu |
| **Data migration/backfill** | Chuyển đổi dữ liệu đang có, điền giá trị cho cột mới | Khi nghiệp vụ hoặc schema thay đổi | Có thể chạy hàng giờ; nguy cơ xử lý trùng/chưa đủ |
| **Seed dữ liệu** | Tạo dữ liệu mẫu, mã danh mục hoặc fixture | Khi dựng dev/test hoặc cập nhật dữ liệu tham chiếu | Tạo bản ghi trùng/ghi đè dữ liệu thật |
| **Migration verification** | Đọc schema/version, test truy vấn mới | Sau migration và trước/đồng thời rollout | Nếu chỉ test nông, không phát hiện lỗi nghiệp vụ |

### 2.1. Vai trò của /docker-entrypoint-initdb.d trong PostgreSQL

PostgreSQL official image hỗ trợ các script khởi tạo ở `/docker-entrypoint-initdb.d`, ví dụ:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - ./init-scripts:/docker-entrypoint-initdb.d:ro
      - db_data:/var/lib/postgresql/data
```

**Đây là minh họa cơ chế**, chưa có mật khẩu khởi tạo và không phải lab chạy được độc lập.

Các script `/docker-entrypoint-initdb.d` của PostgreSQL image chỉ chạy trong quá trình **khởi tạo data directory chưa có database**. Khi named volume đã chứa cluster, khởi động lại container **không làm các script này chạy lại**. Nếu script init thất bại sau khi data directory đã hình thành, chỉ restart container cũng không bảo đảm phần script còn thiếu được tiếp tục.

Vì vậy:

- `/docker-entrypoint-initdb.d` phù hợp với **bootstrap lúc tạo database mới**.
- Migration theo từng bản phát hành cần **cơ chế phiên bản/hệ thống job riêng** trên database đang có dữ liệu.
- Không xóa named volume hoặc chạy `docker compose down -v` để “ép” script khởi tạo chạy lại, trừ khi bạn chủ ý hủy toàn bộ dữ liệu và có quy trình phù hợp.

### 2.2. Migration không phải init container của chính database

Một migration job thường là **container client** chạy công cụ migration (như `psql`, Alembic, Flyway, Liquibase, Prisma migrate hoặc công cụ của framework). Nó kết nối tới database service qua Docker network, thực hiện thay đổi, rồi **thoát**.

Không cần và thường **không nên** mount trực tiếp volume `PGDATA` của PostgreSQL vào migrator. Công cụ migration làm việc qua **giao thức SQL và tài khoản DB được cấp quyền**, không phải sửa file database trên filesystem.

## 3. Khi nào nên tách migration thành job một lần?

Một job tách biệt rất đáng cân nhắc khi:

1. **Có nhiều replica hoặc worker** cùng dùng database; chỉ một luồng migration nên làm việc trên schema mỗi đợt phát hành.
2. **Thay đổi schema là điều kiện bắt buộc** để app version mới hoạt động; cần chặn app nếu migration thất bại.
3. **Cần ghi nhận exit code/log/audit** riêng thay vì trộn migration log vào server startup.
4. **Cần phân quyền DB riêng**: migrator được cấp DDL vừa đủ, còn API runtime chủ yếu có quyền đọc/ghi dữ liệu.
5. **Migration có thể mất nhiều thời gian hoặc lock bảng**; cần quản lý thời điểm chạy và ngân sách timeout độc lập với web request.
6. **Pipeline triển khai có nhiều bước**: backup → kiểm tra DB readiness → migrate → kiểm thử schema → rollout app.
7. **Database giữ dữ liệu qua nhiều container** bằng named volume/external storage; thay image không được làm mất lịch sử schema.

Không nhất thiết phải tách ngay nếu chỉ là prototype một container, không có dữ liệu quan trọng, schema được tạo lại từ đầu theo chủ đích và việc migrate nằm trong một công cụ đã **bảo đảm khóa và version tracking**. Tuy nhiên, trước khi scale/deploy thực tế, nên đánh giá lại thay vì coi `migration-on-start` là mặc định vĩnh viễn.

### 3.1. Tách job vẫn chưa tự bảo đảm “exactly once”

Câu “job một lần” trong Compose thường nói tới **vòng đời một lần của một container thực thi**, không phải cam kết sẽ không bao giờ chạy lại.

- Một người có thể gọi `docker compose run --rm migrate` nhiều lần.
- CI có thể retry sau timeout, ngay cả khi migration đã commit nhưng CLI mất kết nối.
- Hai pipeline trên cùng database có thể đồng thời tạo hai migrator.
- `docker compose up` có thể tạo lại service migration theo thay đổi cấu hình/image, hoặc giữ container đã hoàn tất tùy trạng thái và cách gọi.
- Tên project Compose khác nhau **không tự khóa cùng một database** nếu cả hai project trỏ tới chung DB external.

**Giải pháp:** migration framework cần lưu **version/checksum**, kiểm tra trạng thái đã áp dụng, hỗ trợ transaction/lock phù hợp và có chính sách xử lý retry. Bài lab sẽ tự minh họa một bản SQL tối thiểu, nhưng dự án thật nên sử dụng migration tool chuyên dụng.

## 4. Hai mô hình vận hành Compose phải được phân biệt

### Mô hình A — Một service migrate là dependency lúc khởi động

Đồ thị khởi động:

```mermaid
flowchart LR
    DB["db<br/>PostgreSQL<br/>healthcheck"]
    M["migrate<br/>one-off process<br/>exit 0 / exit khác 0"]
    API["app/reader<br/>khởi động sau khi<br/>migration thành công"]
    DB -->|"service_healthy"| M
    M -->|"service_completed_successfully"| API
    DB -->|"service_healthy"| API
```

Khai báo cốt lõi:

```yaml
services:
  db:
    image: postgres:17-alpine
    # Khai báo DB, secret, volume, healthcheck ở lab đầy đủ.

  migrate:
    image: postgres:17-alpine
    restart: "no"
    depends_on:
      db:
        condition: service_healthy
    # Command chạy migration và thoát.

  app:
    image: your-app-image:dev
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
```

Đây là **mẫu kiến trúc**, chưa đủ cấu hình để chạy nguyên văn.

Trong mô hình này:

- `db` khởi động và đạt `healthy`.
- `migrate` chạy lệnh thay đổi schema rồi **thoát** với exit code 0 hoặc khác 0.
- `app` chỉ bắt đầu sau khi `migrate` **completed successfully**. Nếu migration lỗi và báo nonzero, Compose không được coi đó là thành công để mở gate startup cho app.
- `restart: "no"` tránh vòng restart vô hạn cho job lỗi; người vận hành cần xem lỗi và quyết định chạy lại có kiểm soát.

**Giới hạn quan trọng:** `service_completed_successfully` là **điều kiện trong đồ thị khởi động**, không phải hệ thống phát hành schema tự động mỗi lần bạn thay nội dung file SQL. Nếu migration file đã mount từ host nhưng Compose model không đổi, một container migration đã kết thúc từ lần trước có thể không được tạo lại theo cách bạn kỳ vọng. Cần quy trình kiểm soát phiên bản/chạy lại job rõ ràng. Đồng thời, nếu `app` đã chạy, điều kiện này không tự dừng app khi sau đó có migration lỗi.

### Mô hình B — Pipeline chạy migration rõ ràng bằng run --rm

Ở mô hình này, công cụ CI/deploy điều phối:

```mermaid
flowchart LR
    Start["Khởi động DB<br/>và đợi healthy"]
    Job["docker compose run --rm migrate<br/>kiểm tra exit code"]
    OK{"Migration thành công?"}
    App["Khởi động/rollout API"]
    Fail["Dừng rollout,<br/>xem log và phục hồi"]
    Start --> Job --> OK
    OK -->|"Có"| App
    OK -->|"Không"| Fail
```

`docker compose run --rm migrate` tạo **container one-off** từ cấu hình service `migrate`, chạy command rồi xóa container đó. Nó phù hợp với pipeline vì người vận hành chủ động xác định **lần chạy của release** và lấy exit code.

Để dùng mô hình B đúng:

- **Không phụ thuộc đồng thời vào startup gate của mô hình A** nếu pipeline đã điều phối tuần tự; nếu `app` vẫn `depends_on: migrate`, một lần `up app` sau `run --rm migrate` có thể khởi tạo lại migration service theo đồ thị.
- Có thể đặt `migrate.profiles: ["maintenance"]` trong mô hình B để migration **không chạy khi gọi `up` mặc định**. Khi gọi đích danh `docker compose run --rm migrate`, service profile này vẫn được chọn.
- App trong mô hình B thường chỉ `depends_on db: service_healthy`, còn điều kiện migration pass được **pipeline đảm nhiệm**.
- Dùng `--no-deps` **chỉ khi DB đã chạy và sẵn sàng**; tùy chọn này bỏ bước tự khởi động dependency của `run`, không bảo đảm DB ready.

Không nên trộn cả hai mô hình mà không hiểu khi nào mỗi migrator được gọi. **Bài lab chọn mô hình A**; phần sau trình bày rõ cách chuyển sang B để tích hợp CI.

## 5. Các điều kiện depends_on không thể thay thế nhau

| `depends_on.condition` | Compose chờ điều gì? | Áp dụng phù hợp |
|---|---|---|
| `service_started` | Service dependency đã được start | Service đơn giản không cần đợi sẵn sàng nghiệp vụ |
| `service_healthy` | Healthcheck của dependency thành công | Đợi DB nhận kết nối, API sẵn sàng |
| `service_completed_successfully` | Job dependency đã **kết thúc thành công** | Migration, seed/verification job hoặc tác vụ một lần |

Với migration, thứ tự thường là:

1. **DB healthy** trước khi migrator kết nối.
2. **Migrator exit 0** trước khi app yêu cầu schema mới khởi động.
3. App có **retry/backoff** sau startup, vì DB có thể gián đoạn bất kỳ lúc nào về sau.

### 5.1. Healthcheck PostgreSQL không xác minh schema

```yaml
healthcheck:
  test: ["CMD-SHELL", 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2']
  interval: 5s
  timeout: 3s
  retries: 12
  start_period: 20s
```

`pg_isready` dùng để hỏi PostgreSQL có **nhận kết nối** hay chưa. Nó **không chứng minh** user/password của app hợp lệ, migration đã hoàn tất, hoặc bảng/cột mới đã tồn tại. Đó là lý do có **job migration riêng** dùng kết nối SQL thật và exit code riêng.

`$$POSTGRES_USER` và `$$POSTGRES_DB` là cách escape Compose interpolation để shell trong container đọc biến environment lúc runtime, không nội suy sớm từ máy phát triển.

### 5.2. Thứ tự startup không ngăn lỗi schema khi hai phiên bản app cùng hoạt động

Trong rolling/canary deployment, instance ứng dụng phiên bản cũ có thể vẫn chạy trong khi migration thêm/sửa schema. Vì vậy điều kiện `service_completed_successfully` của instance mới **không tự bảo đảm schema tương thích ngược**. Cần thiết kế migration theo chiến lược **expand → deploy → backfill → contract** và xem xét lock/khả năng rollback.

## 6. Lab chạy được: PostgreSQL + migrate + reader

Lab sử dụng **PostgreSQL 17 Alpine** làm cả server và client migration. Điều này có ưu điểm: image chứa `psql` và `pg_isready`, nên không cần cài client bổ sung. Lệnh SQL được mount **read-only** vào migrator và thực thi qua mạng Compose.

Service `reader` dùng cùng PostgreSQL client image để **kiểm tra schema đã sẵn sàng**, sau đó giữ container sống nhằm quan sát. Đây là service minh họa startup gate, **không phải một API production**.

### 6.1. Cấu trúc thư mục

Tạo trong một thư mục lab riêng:

```text
migration-oneoff-lab/
├── compose.yaml
├── migrations/
│   └── 001_init.sql
└── secrets/
    └── db_password.txt
```

Không sử dụng mật khẩu thật cho lab. Tệp `secrets/db_password.txt` chứa chuỗi demo chỉ dành cho môi trường thử nghiệm. Trên Bash/Zsh:

```bash
mkdir -p migrations secrets
printf '%s' 'training-only-db-pass' > secrets/db_password.txt
```

Trên PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path migrations, secrets
Set-Content -Path secrets/db_password.txt -Value 'training-only-db-pass' -NoNewline -Encoding Ascii
```

Đừng commit secret file vào Git. Thiết kế `.gitignore` hoặc phương án cấp secret phù hợp nếu đưa cấu hình lab vào repository. File secret sẽ được dùng để khởi tạo DB và cấp riêng cho client cần xác thực.

### 6.2. Viết migration SQL số 001

Tạo `migrations/001_init.sql`:

```sql
-- Chỉ dùng làm lab: mô phỏng migration có ghi version và lock.
BEGIN;

-- Những migrator cùng tuân thủ lock key này sẽ chạy tuần tự.
SELECT pg_advisory_xact_lock(238765);

CREATE TABLE IF NOT EXISTS public.schema_migrations (
    version text PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT now()
);

DO $migration$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM public.schema_migrations
        WHERE version = '001_init'
    ) THEN
        CREATE TABLE public.todo_items (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            title text NOT NULL UNIQUE
        );

        INSERT INTO public.todo_items (title)
        VALUES ('created by migration 001');

        INSERT INTO public.schema_migrations (version)
        VALUES ('001_init');
    END IF;
END;
$migration$;

COMMIT;
```

**Ý tưởng của script:**

- `BEGIN/COMMIT` đặt các lệnh trong một transaction PostgreSQL.
- `pg_advisory_xact_lock` cung cấp **khóa giao dịch** cho những migrator cùng sử dụng lock key đã thống nhất; hai migrator hỗ trợ cùng lock sẽ tuần tự vào vùng quan trọng.
- `schema_migrations` ghi bản migration đã áp dụng.
- `DO ... IF NOT EXISTS` tránh tạo lại bảng/seed ở lần chạy thứ hai khi version `001_init` đã có.
- Nếu lệnh SQL thất bại trước `COMMIT`, transaction PostgreSQL được rollback theo cơ chế của server. Đây là lý do chọn PostgreSQL làm lab, **không có nghĩa mọi DDL trên mọi hệ quản trị DB đều transactional**.
- Đây chỉ là **hệ thống migration tối thiểu**. Nó không lưu checksum, không phát hiện file 001 bị sửa sau khi áp dụng, không làm được rollback tự động và không thay thế Flyway/Alembic/Liquibase/Prisma trong dự án thật.

**Không tự sửa file 001 sau khi đã áp dụng vào DB thật.** Trong một hệ versioned migrations, hãy tạo file `002_...` mới khi schema cần đổi và kiểm tra thứ tự/compatibility. Nếu cần sửa lỗi 001 ở môi trường chưa phát hành, phải biết môi trường nào đã nhận bản cũ.

### 6.3. Tạo compose.yaml

```yaml
name: migration-oneoff-lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: labdb
      POSTGRES_USER: labuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 20s

  migrate:
    image: postgres:17-alpine
    restart: "no"
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGUSER: labuser
      PGDATABASE: labdb
    secrets:
      - db_password
    volumes:
      - type: bind
        source: ./migrations
        target: /migrations
        read_only: true
        bind:
          create_host_path: false
    command:
      - sh
      - -ec
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        exec psql -X -v ON_ERROR_STOP=1 -f /migrations/001_init.sql

  reader:
    image: postgres:17-alpine
    restart: "no"
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGUSER: labuser
      PGDATABASE: labdb
    secrets:
      - db_password
    command:
      - sh
      - -ec
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        psql -X -v ON_ERROR_STOP=1 -Atc "SELECT count(*) FROM public.todo_items"
        echo "[READER] SCHEMA_READY"
        exec sleep 3600

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

**Giải thích từng lựa chọn:**

| Thành phần | Mục đích |
|---|---|
| `db` | PostgreSQL chạy dài hạn, dùng named volume `db_data` để giữ dữ liệu |
| `POSTGRES_PASSWORD_FILE` | Lấy mật khẩu **khởi tạo** DB từ secret file; không ghi password literal trong YAML |
| `pg_isready` | Báo DB nhận kết nối để `migrate` có thể bắt đầu |
| `migrate` | Container client chạy `psql -f /migrations/001_init.sql` rồi thoát |
| `restart: "no"` | Không lặp vô hạn khi migration trả nonzero |
| `ON_ERROR_STOP=1` | Khi SQL lỗi, yêu cầu psql trả exit code không thành công thay vì bỏ qua |
| `-X` | Không đọc cấu hình `.psqlrc` ngoài dự kiến |
| `/migrations` read-only bind | Cho phép migrator đọc script mà không ghi ngược vào nguồn host |
| `PGHOST=db` | Kết nối qua **tên service và cổng container** trên Docker network |
| `reader depends_on migrate: service_completed_successfully` | Chặn startup reader cho tới khi migration exit 0 |
| `db_data` | Giữ cluster Postgres khi container bị tạo lại; không chia sẻ raw PGDATA với migrator |

**Bảo mật trong lab:** `export PGPASSWORD=...` tránh hard-code password vào Compose command line, nhưng secret **tạm thời tồn tại trong environment của tiến trình migrator**. Người có quyền truy cập container/Engine phù hợp vẫn có thể xem nó. Đây là cách đơn giản hóa bài tập; môi trường thật nên đánh giá `PGPASSFILE` được bảo vệ, công cụ migration có hỗ trợ secret manager, quyền file và cách quản lý biến môi trường. Không in mật khẩu ra log.

**Quyền DB:** `POSTGRES_USER=labuser` trong official PostgreSQL image tạo user khởi tạo có đặc quyền cao. Lab dùng một tài khoản cho dễ thực hành; **production không nên cấp quyền DDL và superuser cho API runtime**. Migrator và app nên có tài khoản DB **riêng, quyền tối thiểu**.

### 6.4. Preflight: xác định Engine và Compose version

Từ thư mục `migration-oneoff-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
```

Đọc `docker context show`/`docker info` trước khi thao tác: cùng một tên volume trên hai Docker Engines **không phải cùng dữ liệu**. Lab không publish cổng database ra host vì migrator và reader kết nối nội bộ tới `db:5432`.

`docker compose config --quiet` kiểm tra Compose model, nhưng **không thực thi SQL hoặc xác minh DB đủ quyền**. Nếu dùng Docker Compose quá cũ không hỗ trợ `service_completed_successfully`, cần nâng Compose V2 hoặc dùng mô hình pipeline tuần tự của phần 8; không lược bỏ điều kiện rồi tưởng startup vẫn được đảm bảo.

### 6.5. Chạy cả đồ thị bằng up -d

```bash
docker compose up -d
docker compose ps -a
docker compose logs migrate
docker compose logs reader
```

Lần chạy đầu trên một database chưa có schema sẽ diễn ra theo thứ tự:

1. `db` khởi động, khởi tạo cluster trong named volume nếu volume mới/rỗng.
2. Khi `db` báo `healthy`, Compose chạy `migrate`.
3. `migrate` kết nối tới `db` qua TCP bằng secret và thực thi `001_init.sql`.
4. Sau `COMMIT` thành công, `psql` thoát mã **0**, container `migrate` chuyển trạng thái `Exited (0)`.
5. `reader` được khởi động sau đó, chạy `SELECT count(*) FROM public.todo_items` và ghi log `SCHEMA_READY`.

Đầu ra đọc schema dự kiến trong log reader:

```text
1
[READER] SCHEMA_READY
```

`reader` sau đó ngủ để giữ container chạy, thuận tiện cho `exec` và quan sát. Nó **không phải HTTP app**; trong ứng dụng thật, thay reader bằng API dùng migration gate khi startup.

### 6.6. Xác minh bằng truy vấn SQL

Trên DB container, trong lab có thể truy vấn bằng Unix socket cục bộ, không cần in password:

```bash
docker compose exec db psql -U labuser -d labdb -Atc "SELECT version FROM public.schema_migrations ORDER BY version;"
docker compose exec db psql -U labuser -d labdb -Atc "SELECT count(*) FROM public.todo_items;"
```

Dự kiến:

```text
001_init
```

và:

```text
1
```

Để xem migration đã thành công hay chưa:

```bash
docker compose ps -a
docker compose logs --tail=100 migrate
```

**Lệnh `docker compose logs` không đủ để khẳng định thành công** nếu job có thể in thông báo “done” rồi vẫn exit nonzero. Hãy kết hợp trạng thái `Exited (0)`, bảng phiên bản và truy vấn schema thật.

### 6.7. Thử tính chạy lại an toàn

Một migration phải dự liệu tình huống pipeline retry. Trong lab này, sau khi đã chạy thành công, gọi một one-off container khác:

```bash
docker compose run --rm migrate
```

Lệnh tạo container one-off theo định nghĩa `migrate`; vì DB đang chạy và healthy, script chạy thêm một lần. Do `schema_migrations` đã có `001_init`, script demo sẽ bỏ qua việc tạo lại bảng và seed.

Kiểm tra lại:

```bash
docker compose exec db psql -U labuser -d labdb -Atc "SELECT count(*) FROM public.todo_items;"
docker compose exec db psql -U labuser -d labdb -Atc "SELECT count(*) FROM public.schema_migrations;"
```

Dự kiến cả hai đều là:

```text
1
```

`--rm` chỉ xóa **one-off container** sau khi chạy; không xóa named volume `db_data`, không xóa SQL file và không dọn database.

**Đây là kiểm chứng idempotency của riêng script demo**, không chứng minh mọi DDL hoặc migration tool đều an toàn khi chạy lại. Ví dụ thao tác `INSERT` không có khóa, `ALTER COLUMN` không có precondition, hoặc backfill ghi đè dữ liệu vẫn có thể gây hậu quả khi retry.

### 6.8. Quan sát khi migration thất bại

Hãy xem xét tình huống script SQL bị sai, database thiếu quyền DDL hoặc network kết nối lỗi. Với `ON_ERROR_STOP=1` và shell `-e`:

- `psql` thoát với mã khác 0 khi gặp lỗi không thể xử lý.
- `migrate` ở trạng thái `Exited (nonzero)`; service `reader` phụ thuộc điều kiện `service_completed_successfully` không được coi là đủ điều kiện khởi động.
- Xem `docker compose logs migrate` và `docker compose ps -a` để tìm lệnh SQL/permission/connection gây lỗi.
- Sau khi sửa script hoặc cấu hình, thực hiện **lần chạy có kiểm soát**, đồng thời kiểm tra bảng phiên bản/data state trước khi retry.

**Đừng mặc định một lỗi migration luôn rollback được tất cả hiệu ứng**: transaction hỗ trợ rollback một số thao tác PostgreSQL, nhưng các công việc external, long-running backfill, công cụ khác hoặc câu lệnh không chạy trong transaction có thể để lại thay đổi. Một migrator phải có kế hoạch **recovery/resume**.

Để chủ động chạy lại service migration sau khi xác minh trạng thái, có thể dùng `docker compose run --rm migrate` như bước riêng; với mô hình A, phải tính đến reader/app đang chạy và cách Compose xử lý container migration cũ. Không tự xóa dữ liệu hoặc bỏ qua exit code để cho app chạy bằng mọi giá.

### 6.9. Dọn lab và giữ dữ liệu

Khi kết thúc thực hành:

```bash
docker compose down
```

`down` thường dừng/xóa container và network nhưng **giữ named volume** `db_data`. Lần chạy lại thường vẫn nhìn thấy bảng schema và dữ liệu từ lần trước; initialization scripts không tự chạy lại.

**Không dùng lệnh sau** nếu muốn giữ dữ liệu lab hoặc database thật:

```bash
docker compose down -v
```

`down -v` có thể xóa `db_data` và toàn bộ cluster PostgreSQL. Không dùng nó để “sửa” migration lỗi, reset password hoặc làm lại script SQL khi chưa có sự chấp thuận xóa dữ liệu.

## 7. Nếu migration cần nhiều file hoặc framework chuyên dụng

Một hệ thống thật thường có chuỗi:

```text
001_create_users.sql
002_add_orders.sql
003_add_orders_status.sql
004_backfill_orders_status.sql
005_add_constraints.sql
```

Mỗi file cần thứ tự, trạng thái áp dụng, checksum và chính sách retry thích hợp. Các công cụ như Flyway, Liquibase, Alembic, Rails Active Record migrations hoặc Prisma Migrate đã có cơ chế quản lý lịch sử theo framework; đừng sao chép thủ công những chức năng mà công cụ của dự án đang có.

### 7.1. Image cho migrator nên có đúng công cụ cần thiết

Ví dụ mô hình Python/Alembic:

```yaml
services:
  migrate:
    build:
      context: .
      target: migration
    command: ["alembic", "upgrade", "head"]
    restart: "no"
    depends_on:
      db:
        condition: service_healthy
```

Đây là **mẫu kiến trúc**, không chạy được nếu Dockerfile không có stage `migration` và Alembic chưa được cài/cấu hình. Ý nghĩa là migrator sử dụng **artifact schema migration đi kèm release**, không fetch tùy ý từ branch đang thay đổi.

Migration image nên:

- Có tool/driver phiên bản được kiểm soát.
- Chứa các file migration immutable của release.
- Không lẫn server runtime phải chạy lâu dài.
- Có user/DB credential đúng scope, đủ DDL cần thiết nhưng không rộng hơn cần thiết.
- Trả **exit code khác 0** khi fail và không nuốt exception.
- Có log version và thời gian, không in password/connection string chứa secret.
- Được build/test và có tag/digest để rollback/đối chiếu.

### 7.2. Đừng dùng restart policy để chữa migration lỗi

```yaml
services:
  migrate:
    restart: "always"  # Phản ví dụ: không nên đặt cho migration job
```

Với job chạy xong rồi thoát 0, `restart: always` có thể làm Docker Engine khởi động lại job, gây lặp mãi một thao tác không phải dịch vụ dài hạn. Với job lỗi, `on-failure` có thể tạo vòng retry nhanh mà không có điều phối/kiểm tra dữ liệu.

Thường dùng:

```yaml
restart: "no"
```

và để pipeline/operator quyết định retry sau khi đã kiểm tra log và trạng thái DB. Nếu ứng dụng framework tự có logic backoff/lock idempotent, vẫn cần đánh giá rõ chính sách retry.

## 8. Chuyển sang mô hình B: migration do pipeline chạy trước rollout

Khi cần chạy migration **mỗi lần release theo một bước CI có kiểm soát**, không dựa vào việc Compose tự tạo lại một service exited trước đó, có thể chuyển thành pipeline tuần tự.

### 8.1. Điều chỉnh mô hình (thay vì cộng thêm)

Trong bản cấu hình dành riêng cho mô hình B:

- Xóa dependency `reader/app → migrate: service_completed_successfully`, để app **chỉ phụ thuộc DB readiness** trong Compose.
- Thêm `profiles: ["maintenance"]` vào service `migrate` để `up -d` thông thường **không tự chạy** job.
- Giữ migration command và secret/mount từ lab; migrator vẫn `depends_on db: service_healthy` khi chạy đích danh.
- **Pipeline** chịu trách nhiệm chặn bước `up app` nếu migration trả nonzero.

Mẫu cấu trúc cần điều chỉnh:

```yaml
services:
  migrate:
    profiles: ["maintenance"]
    restart: "no"
    depends_on:
      db:
        condition: service_healthy
    # Giữ image, command, secrets, volumes từ lab.

  app:
    depends_on:
      db:
        condition: service_healthy
    # Không depends_on migrate trong mô hình pipeline này.
```

**Đây không phải compose.yaml hoàn chỉnh**. Bạn phải chỉnh đúng service đang dùng (ví dụ `reader` thay cho `app` trong lab), không chỉ copy đoạn này vào tệp cũ rồi để lại dependency gây chạy job trùng.

### 8.2. Trình tự CI minh họa cho Bash

Khi bản Compose hỗ trợ `up --wait`:

```bash
set -eu

docker compose config --quiet
docker compose up -d --wait db

# Run là job một lần; nếu exit khác 0, set -e dừng pipeline.
docker compose run --rm migrate

# Chỉ triển khai app khi migration thành công.
docker compose up -d app
```

Thay `app` bằng service ứng dụng thực của bạn. `up --wait` đợi service ở trạng thái running/healthy theo healthcheck; nếu Compose cũ không có `--wait`, dùng `up -d db` rồi một cơ chế chờ readiness có timeout và exit code rõ.

Trên Windows/PowerShell, `set -eu` không phải cú pháp tương đương; cần **kiểm tra `$LASTEXITCODE`** sau mỗi lệnh native hoặc dùng runner có fail-on-nonzero. Không suy ra script tiếp tục nghĩa là migration thành công.

### 8.3. Không nên để CI nuốt exit code

Phản ví dụ:

```bash
# Sai: dù migration hỏng, script vẫn cho phép chạy app.
docker compose run --rm migrate || true
docker compose up -d app
```

Trong pipeline chuẩn, migration nonzero phải khiến quá trình phát hành **dừng lại**, ghi nhận nguyên nhân và giữ schema/DB ở trạng thái điều tra an toàn. Chỉ bỏ qua lỗi nếu đã đánh giá nó thuộc loại không ảnh hưởng và có tài liệu vận hành rõ ràng.

### 8.4. Tại sao run --no-deps cần thận trọng?

```bash
docker compose run --rm --no-deps migrate
```

`--no-deps` không tự khởi động dependency cho one-off container. Dùng khi DB thực sự đã chạy, đã healthy và pipeline chịu trách nhiệm điều phối. Không phải một lối tắt khiến migration nhanh hơn mà vẫn giữ bảo đảm readiness.

### 8.5. Project name và database external

Trong CI, `-p job_123` giúp tách container, network và named volume theo project. Nhưng nếu migrator từ nhiều project khác nhau cùng trỏ tới **một database external**, project name **không bảo vệ schema khỏi migration đồng thời**.

Cần quy trình **one migrator per target database/release**, kết hợp khóa migration ở mức DB/tool, tài khoản phù hợp và điều phối giữa pipeline. `pg_advisory_xact_lock` trong lab chỉ bảo vệ những migrator cùng dùng chính lock key đó trong cùng database; nó không thay cho toàn bộ deployment lock của hệ thống.

## 9. Migration an toàn trong thời gian application đang phục vụ

Tách migration thành job không tự biến một thay đổi schema nguy hiểm thành an toàn. Cần xem tính tương thích giữa app cũ, app mới và schema.

### 9.1. Expand → deploy → backfill → contract

Ví dụ đổi cột `users.full_name` thành `users.display_name`. Một cách **nguy hiểm** là đổi tên/xóa cột cũ ngay trước khi rollout app mới; các replica đang chạy app cũ có thể tiếp tục truy vấn `full_name` và lỗi.

Một trình tự an toàn hơn có thể là:

1. **Expand:** thêm cột mới `display_name`, giữ cột `full_name` cũ; bảo đảm SQL/constraint không làm app cũ ngừng hoạt động.
2. **Deploy ứng dụng chuyển tiếp:** app hỗ trợ đọc/ghi theo schema mới và cũ khi cần.
3. **Backfill dữ liệu:** chuyển dữ liệu hiện có theo batch có checkpoint, giới hạn lock và tải DB.
4. **Kiểm chứng:** số lượng bản ghi, dữ liệu NULL, ràng buộc và đường đọc/ghi.
5. **Contract:** chỉ bỏ cột cũ khi chắc chắn không còn app/worker nào dùng nó.

Sơ đồ:

```mermaid
flowchart LR
    Old["App cũ + schema cũ"]
    Expand["Migration expand<br/>schema tương thích"]
    Dual["App chuyển tiếp<br/>hỗ trợ cả hai"]
    Backfill["Backfill + verify"]
    Contract["Migration contract<br/>bỏ cột cũ sau cutover"]
    Old --> Expand --> Dual --> Backfill --> Contract
```

`service_completed_successfully` chỉ kiểm tra job đã kết thúc với exit 0. Nó không xác minh **schema tương thích với mọi replica đang sống** hoặc việc chuyển dữ liệu đã hoàn tất về mặt nghiệp vụ.

### 9.2. Khi migration quá lâu để chặn startup

Một job backfill hàng triệu bản ghi có thể chạy vài giờ. Nếu ứng dụng mới không thực sự cần toàn bộ dữ liệu backfill để phục vụ:

- Tách **schema migration ngắn** và **data backfill dài**.
- Cho app chạy ở trạng thái có tính tương thích trong khi backfill từng batch.
- Ghi checkpoint và idempotency cho mỗi batch.
- Theo dõi progress, lag, lock duration và khả năng pause/resume.
- Chỉ bật tính năng mới sau khi dữ liệu đã đạt trạng thái hợp lệ.

Đừng đặt mọi data migration dài vào một dependency bắt buộc của `up -d app` nếu nó khiến downtime tăng mà không cần thiết. “One-off” phù hợp với **điều kiện rõ ràng, phạm vi hữu hạn và thời gian kiểm soát được**.

### 9.3. DDL có thể gây lock và không phải thao tác nào rollback đơn giản

PostgreSQL hỗ trợ transaction cho nhiều lệnh DDL, nhưng không phải mọi thao tác đều có thể chạy trong một transaction như ví dụ lab. Với hệ quản trị khác, DDL có thể tự commit hoặc có khóa bảng dài.

Vì vậy, trước migration thực tế cần xem:

- Câu SQL nào cần lock, ở mức nào và thời lượng dự kiến?
- Có chạy được trong transaction không? Có cần index concurrently/online migration không?
- Có ảnh hưởng API/worker đang phục vụ không?
- Có đủ dung lượng cho index/backfill không?
- Backup và phương án rollback/roll-forward thế nào?
- Có phát hiện partial failure và chạy tiếp an toàn không?

**Không tự động tạo “down migration” phá dữ liệu** chỉ để có cặp up/down. Với thay đổi mất dữ liệu, phục hồi thường cần backup, sửa script tiến và quy trình kiểm chứng.

## 10. Secrets, quyền database và cách phân tách nhiệm vụ

### 10.1. Migrator không cần mount raw DB volume

Một lỗi nguy hiểm là tạo migrator kiểu:

```yaml
services:
  migrate:
    image: some-tool:approved
    volumes:
      - db_data:/var/lib/postgresql/data
```

rồi kỳ vọng tool sửa cấu trúc SQL bằng cách thao tác file PGDATA. Đây là **phản ví dụ**, không phải một cách migration PostgreSQL thông thường. Hai tiến trình đọc/ghi trực tiếp cùng data directory có thể hỏng dữ liệu.

Đúng hơn: migrator kết nối `db:5432` bằng **giao thức SQL**, dùng quyền DB phù hợp. Volume PGDATA chỉ được PostgreSQL server quản lý theo kiến trúc thông thường.

### 10.2. Phân quyền theo nhiệm vụ

| Actor | Quyền cần xem xét |
|---|---|
| DB server | Quyền quản lý data directory, chạy engine, tạo backup theo chính sách |
| Migrator | Kết nối DB, DDL cần thiết, ghi version ledger, thao tác dữ liệu phục vụ migration |
| API runtime | Quyền SELECT/INSERT/UPDATE/DELETE tối thiểu; tránh superuser/DDL rộng |
| Healthcheck | Kiểm tra server readiness, thường không cần password/DDL |
| CI runner | Quyền chạy job, đọc secret theo scope và nhận exit code/log; không nhất thiết trực tiếp đọc PGDATA |

Compose `secrets` giới hạn file được cấp **theo service**, nhưng không tự biến nguồn secret thành vault có rotation/ACL hoàn chỉnh. Với Docker Compose local, file-backed secrets còn phụ thuộc permission của file host và Docker Engine.

### 10.3. Không log mật khẩu hoặc nhét vào CLI argument

Tránh:

```sh
# Phản ví dụ: lộ password trong command/history/log
psql "postgresql://labuser:plaintext-password@db:5432/labdb"
```

Ưu tiên file secret hoặc cách quản lý credential được tool hỗ trợ; cấm debug in `PGPASSWORD`, URI connection chứa secret hay nội dung `/run/secrets/db_password`.

Khi cần rotate DB password, việc thay `POSTGRES_PASSWORD_FILE` ở image PostgreSQL **không tự đổi mật khẩu account của cluster đã tồn tại**. Phải thay credential trong DB bằng quy trình chính thức và phối hợp cập nhật client/migrator. Tránh xóa volume để tái khởi tạo.

## 11. Quan sát và xử lý migration thất bại

### 11.1. Checklist quan sát không phá dữ liệu

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100 db
docker compose logs --tail=200 migrate
```

Sau đó kiểm tra bảng phiên bản bằng SQL **chỉ đọc** nếu có thể. Trong lab:

```bash
docker compose exec db psql -U labuser -d labdb -Atc \
  "SELECT version, applied_at FROM public.schema_migrations ORDER BY applied_at;"
```

**Không kết luận migration đã pass chỉ vì database healthy.** Đó là trạng thái server; phải có exit code và kiểm chứng schema/data.

### 11.2. Bảng sự cố nhanh

| Triệu chứng | Giả thuyết đầu tiên | Cách xử lý |
|---|---|---|
| `migrate` không được tạo | Service không nằm trong model do profile, sai lệnh target hoặc dependency lỗi | Kiểm tra `docker compose config --services`, profiles, `ps -a` |
| Job chờ DB mãi | Healthcheck DB sai endpoint/timeout, DB init lâu, secret lỗi | Xem `logs db`, `pg_isready` và tình trạng volume |
| Job bị `Exited (nonzero)` | SQL lỗi, thiếu quyền, network/auth hoặc script không tồn tại | Xem `logs migrate`, mã thoát và path script |
| `reader/app` không khởi động | `service_completed_successfully` chưa đạt | Sửa migration, không bỏ gate để “cho app chạy” |
| App đã chạy dù migration file mới được sửa | Container migration đã hoàn tất trước đó; model không đổi | Thiết kế pipeline one-off rõ ràng, không dựa vào auto rerun |
| Chạy lại migration tạo dữ liệu trùng | Script không idempotent/chưa có version ledger | Dùng migration tool, version/checksum, precondition và transaction |
| Hai CI job gây deadlock/DDL conflict | Cùng migration trên cùng DB; lock chưa đủ | Serialize theo DB/release và kiểm tra lock/tool behavior |
| Script 001 thay đổi nhưng không được chạy lại | Version `001` đã đánh dấu applied | Không sửa migration đã áp dụng; thêm version mới |
| DB healthy nhưng migration không xác thực được | `pg_isready` không thử credential thực | Kiểm tra secret/role/pg_hba/network bằng tool migration |
| `psql` báo lỗi nhưng script exit 0 | Thiếu `ON_ERROR_STOP` hoặc shell nuốt mã lỗi | Bật `-v ON_ERROR_STOP=1`, fail pipeline khi nonzero |
| `down -v` làm mất bảng migration | Named volume DB đã bị xóa | Phục hồi từ backup; không thể bảo đảm lấy lại nếu không có backup |
| Đổi project name xong DB trống | Compose gắn volume vật lý mới theo project | Xác minh `<project>_db_data` và Docker Engine, không xóa volume cũ |
| Recreate Postgres khiến init script không chạy lại | Data directory đã tồn tại | Đây là hành vi của image; chạy migration versioned riêng |
| Rollback app cũ bị lỗi schema | Migration mới phá tính tương thích ngược | Expand/contract, rollback plan, hotfix schema có kiểm soát |
| Migration hoàn thành nhưng dữ liệu vẫn sai | Chỉ kiểm exit 0, thiếu verification | Bổ sung query kiểm chứng constraint, row counts và nghiệp vụ |

### 11.3. Xử lý lỗi theo nguyên tắc stop–inspect–recover

1. **Dừng rollout ứng dụng mới** nếu schema yêu cầu chưa đạt.
2. Kiểm tra DB có đang hoạt động, có transaction đang treo/lock lâu không.
3. Đọc log migration và version ledger, không in secrets.
4. Xác định tác vụ đã **commit, rollback hay thực hiện một phần**.
5. Nếu có thể, sửa lỗi bằng **migration mới** hoặc retry idempotent theo tài liệu.
6. Nếu cần phục hồi, dùng backup/restore đã kiểm chứng, không chạy lệnh xóa volume mù quáng.
7. Chỉ mở gate ứng dụng khi verification vượt qua và schema tương thích với các phiên bản đang chạy.

Không tự chạy `docker compose down -v`, `docker volume rm` hoặc xóa `schema_migrations` như một mẹo “reset migration”. Những thao tác đó có thể làm mất dữ liệu thật hoặc phá lịch sử đã áp dụng.

## 12. Các phương án khác và giới hạn lựa chọn

### 12.1. Migration chạy trong entrypoint API

Phù hợp nhất khi ứng dụng đơn giản, có duy nhất một instance và migration tool đã có lock/idempotency phù hợp; cũng có thể là lựa chọn của một framework hoặc môi trường thử nghiệm ngắn hạn.

Rủi ro: scale nhiều replica, restart app kéo theo migration, khó phân quyền và quan sát riêng. Nếu dùng cách này, ít nhất phải **dừng startup app khi migration nonzero**, có startup timeout phù hợp và không chạy DDL không kiểm soát từ mọi replica.

### 12.2. One-off service trong Compose graph

Phù hợp với stack local/dev/test integration khi `app` thật sự **cần migration pass trước khi chạy**, và người học muốn biểu diễn thứ tự khởi động hoàn chỉnh ngay trong Compose.

Điểm mạnh: dễ nhìn dependency graph và tái tạo từ tệp Compose. Giới hạn: cần kiểm soát mỗi lần release có chạy lại job hay không; file SQL đổi không tự bảo đảm container job đã hoàn tất được tạo lại.

### 12.3. Pipeline gọi migrate riêng

Phù hợp khi deploy nhiều môi trường, có phê duyệt/backup, cần log riêng và chỉ mở rollout khi exit 0. Quyền triển khai và migration có thể được tách khỏi runtime API.

Điểm mạnh: kiểm soát thời điểm, retry, traffic cutover và kiểm toán. Giới hạn: nếu ai đó bỏ qua pipeline và chạy `docker compose up -d app` trực tiếp, Compose không biết migration đã được chạy theo quy trình; cần bổ sung kiểm tra schema compatibility ở app hoặc kiểm soát thao tác triển khai.

### 12.4. Init/pre-start hooks, job model mới hoặc orchestrator riêng

Các phiên bản Compose và hệ thống điều phối mới có thể cung cấp cơ chế **pre-start/init/job** riêng. Chỉ dùng khi **phiên bản và môi trường của dự án đã được xác minh**. Với mục tiêu bài học này, một service migration kết thúc có exit code hoặc `docker compose run --rm` vẫn là mô hình dễ hiểu, tương thích rộng trong Compose V2.

Trong Kubernetes, migration có thể là Job hoặc init container, nhưng semantics của pod lifecycle/rollout khác Compose. Không sao chép kết luận “migrate job thành công rồi mọi instance luôn an toàn” sang một orchestrator khác mà không xem routing, concurrency và readiness.

## 13. Checklist trước khi triển khai migration one-off

1. **Loại thay đổi là gì?** Bootstrap, schema migration, backfill hay seed?
2. **Database đã có dữ liệu chưa?** Không dựa vào `/docker-entrypoint-initdb.d` để cập nhật cluster đã tồn tại.
3. **Một hay nhiều app replica?** Có cần tách migration khỏi entrypoint để tránh tranh chấp không?
4. **Chọn mô hình điều phối rõ ràng:** graph `service_completed_successfully` hoặc pipeline `run --rm` — tránh chạy trùng ngoài ý muốn.
5. **DB readiness được kiểm tra chưa?** `service_healthy` hoặc cơ chế chờ riêng; không nhầm với schema readiness.
6. **Job dùng đúng image/tool?** Có `psql`/driver và migration scripts đúng version không?
7. **Job trả nonzero khi lỗi không?** `ON_ERROR_STOP` hoặc behavior tương đương; CI fail đúng.
8. **Có version ledger và lock không?** Xử lý retry, concurrency, checksum theo tool.
9. **Migration có thể rollback không?** Đánh giá transaction, lock, partial failure và phương án restore.
10. **Schema có tương thích app cũ/mới không?** Áp dụng expand/contract khi rollout từng phần.
11. **Quyền và secrets đã tách chưa?** Migrator chỉ có DDL cần thiết, app không cần superuser.
12. **Có backup/restore đã thử không?** Đặc biệt với DDL phá dữ liệu hoặc backfill lớn.
13. **Có verification sau khi migrate?** Kiểm tra schema version, truy vấn, constraint và nghiệp vụ.
14. **Không phá named volume** khi gặp lỗi; không dùng `down -v` như bước retry.
15. **Đúng Docker Engine/project/database đích?** Kiểm tra context, tên DB và external connectivity trước khi thay đổi dữ liệu.

## 14. Bài tập tự kiểm tra

### Câu 1 — Migration trong entrypoint khi scale

Một API có 3 replica; mỗi replica chạy `alembic upgrade head` trước khi phục vụ HTTP. Tại sao nên cân nhắc job riêng?

**Đáp án:** Ba replica có thể thực thi migration đồng thời, gây lock/DDL conflict hoặc chạy lại ngoài lịch. Job riêng có exit code, giới hạn tác vụ và quyền, dễ đặt trước rollout. Vẫn cần version tracking/lock và idempotency.

### Câu 2 — Khác nhau giữa init script và migration

Bạn mount `./sql:/docker-entrypoint-initdb.d` vào PostgreSQL có named volume đã chứa cluster. Sau khi thêm `002_add_column.sql` và recreate DB, script có tự chạy không?

**Đáp án:** Thông thường **không**. Script init của image chạy khi data directory chưa được khởi tạo. Cập nhật schema cho DB đã tồn tại cần cơ chế migration versioned riêng; không xóa volume để ép chạy init.

### Câu 3 — service_healthy và service_completed_successfully

Migrator cần DB nhận kết nối, còn API chỉ được chạy sau khi migrator exit 0. Hai điều kiện nên dùng là gì?

**Đáp án:** `migrate depends_on db: condition: service_healthy`, còn `api depends_on migrate: condition: service_completed_successfully`.

### Câu 4 — Exit code 0 giả

Lệnh job chạy hai câu SQL, câu thứ hai báo lỗi nhưng shell vẫn in `done` rồi exit 0. Compose có chặn app không?

**Đáp án:** **Không**, vì `service_completed_successfully` dựa vào thành công của tiến trình/exit code. Dùng công cụ migration báo lỗi đúng và `psql -v ON_ERROR_STOP=1`; không nuốt exception.

### Câu 5 — Có nên đặt restart: always?

Một service `migrate` chạy xong rồi exit 0. Nếu đặt `restart: always`, có phù hợp one-off job không?

**Đáp án:** Không. Engine có thể restart job sau khi nó kết thúc, gây chạy lại lặp vô hạn. Thường đặt `restart: "no"` và để CI/operator quyết định retry.

### Câu 6 — Run --rm có xóa dữ liệu DB?

Lệnh `docker compose run --rm migrate` hoàn tất. Nó có xóa named volume của PostgreSQL không?

**Đáp án:** Không. `--rm` xóa container one-off của migrator, không xóa `db_data`. Nếu migration đã commit SQL, thay đổi trong DB vẫn tồn tại.

### Câu 7 — Sửa migration file 001 sau khi đã chạy

DB có `schema_migrations.version='001_init'`. Bạn sửa nội dung file 001 rồi chạy lại. Script demo có tự chạy lại DDL mới không?

**Đáp án:** Không. Nó dùng ledger để bỏ qua version đã áp dụng. Với tool thực tế, sửa migration đã phát hành còn có thể gây checksum mismatch. Cần migration version mới và kế hoạch tương thích.

### Câu 8 — Vì sao cần kiểm tra quyền DB ngoài pg_isready?

`pg_isready` trả success, nhưng migrator không thể `CREATE TABLE`. Hai điều này có mâu thuẫn không?

**Đáp án:** Không. `pg_isready` chỉ cho biết server nhận kết nối; nó không kiểm tra quyền DDL thực tế. Cần truy vấn/DDL qua connection và role migrator đúng.

### Câu 9 — Pipeline và dependency gate trùng nhau

CI chạy `docker compose run --rm migrate` thành công rồi gọi `docker compose up -d api`. Nhưng API vẫn `depends_on migrate: service_completed_successfully`. Có thể có vấn đề gì?

**Đáp án:** Lệnh `run --rm` là một container one-off, không đồng nghĩa service migration trong đồ thị `up` đã hoàn tất. Compose có thể cần tạo/chạy lại `migrate` để đáp ứng dependency. Chọn một mô hình điều phối, không dựa vào việc chạy ngoài rồi tự thỏa điều kiện graph.

### Câu 10 — Hai project cùng DB external

Hai job CI có project names khác nhau nhưng cùng dùng một database external. Đổi `-p` có loại bỏ tranh chấp migration không?

**Đáp án:** Không. Project name tách tài nguyên Compose theo Engine, không khóa schema chung. Cần serialization theo database, migration lock và kiểm soát release.

### Câu 11 — Rollback image ứng dụng

Migration đã xóa một cột mà app version trước còn sử dụng. Bạn rollback image app cũ. Hệ thống chắc hoạt động không?

**Đáp án:** Không. Database/schema đã thay đổi và image rollback không tự phục hồi cột/dữ liệu. Cần backward compatibility, expand/contract, backup và chiến lược roll-forward/restore.

### Câu 12 — Khi nào không nên chặn startup bằng backfill?

Một backfill có thể mất 6 giờ, trong khi app mới có thể chạy an toàn với dữ liệu chưa backfill đủ và đã có fallback. Có nên đặt toàn bộ backfill thành dependency bắt buộc cho API?

**Đáp án:** Không nhất thiết. Nên tách schema migration ngắn và backfill dài có checkpoint, cho app chạy ở trạng thái tương thích, rồi bật tính năng/constraint chỉ khi kiểm chứng dữ liệu xong.

---

## Tài liệu tham khảo

- [Docker Docs — Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Compose services: depends_on và service_completed_successfully](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Docker Docs — docker compose run, --rm, --no-deps](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — Secrets in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Compose volumes và vòng đời dữ liệu](https://docs.docker.com/reference/compose-file/volumes/)
- [PostgreSQL official image — lưu ý /docker-entrypoint-initdb.d chỉ dùng khi DB mới](https://github.com/docker-library/docs/blob/master/postgres/README.md)
- [PostgreSQL Docs — psql và ON_ERROR_STOP](https://www.postgresql.org/docs/current/app-psql.html)
- [PostgreSQL Docs — Explicit locking và advisory locks](https://www.postgresql.org/docs/current/explicit-locking.html)
- [PostgreSQL Docs — Transaction control](https://www.postgresql.org/docs/current/tutorial-transactions.html)

**Ghi nhớ:** khi migration là điều kiện bắt buộc để ứng dụng phiên bản mới chạy, hãy cân nhắc **migrator one-off có exit code** thay vì để mọi API replica tự đổi schema lúc startup. Trong Compose, có thể dùng **`db: service_healthy → migrate → app: service_completed_successfully`**, hoặc để pipeline chạy **`docker compose run --rm migrate`** rồi mới rollout app. Chọn **một mô hình điều phối rõ ràng**, kiểm soát version/lock/idempotency, dùng secrets và quyền DB phù hợp, kiểm thử schema sau migration và **giữ named volume an toàn**. Tách job giúp thao tác dễ quan sát, nhưng không thay thế transaction, chiến lược tương thích schema hoặc backup/rollback.
