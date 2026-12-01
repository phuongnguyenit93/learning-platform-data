# Phối hợp migration thành công trước khi khởi động ứng dụng

Trong chương **Cơ sở dữ liệu và khởi tạo** của module **DEVOPS_DOCKER_COMPOSE**, chỉ khởi động database trước ứng dụng là chưa đủ. Một PostgreSQL container có thể đã chạy và chấp nhận kết nối trong khi bảng, chỉ mục, quyền hoặc phiên bản schema mà API yêu cầu vẫn chưa tồn tại. Nếu nhiều service của stack cùng khởi động không có rào chắn, ứng dụng có thể gặp lỗi kiểu `relation "tasks" does not exist`, đọc sai cấu trúc dữ liệu hoặc ghi vào schema chưa cập nhật.

Cách phối hợp cần tách ba mốc:

1. **Database sẵn sàng nhận kết nối** theo healthcheck.
2. **Migration chạy xong thành công**, xác nhận bằng tiến trình migration kết thúc với **exit code 0**.
3. **Ứng dụng mới bắt đầu** và tự kiểm tra những điều kiện nghiệp vụ mà nó thật sự cần.

Docker Compose cho phép mô tả thứ tự bằng **`depends_on` dạng dài**, kết hợp **`condition: service_healthy`** cho database và **`condition: service_completed_successfully`** cho job migration hữu hạn. Bài học xây dựng một lab chạy được với PostgreSQL, một container chạy `psql` để migration, một container đóng vai ứng dụng đọc schema, named volume, network, healthcheck và file-backed secret. Sau đó ta thử migration thất bại, phân tích restart/recreate, vấn đề dữ liệu bền vững và cách tổ chức CI/deployment an toàn.

## 1. Migration là gì và tại sao cần một bước riêng?

**Migration database** là tập thay đổi có kiểm soát đối với schema hoặc dữ liệu, chẳng hạn tạo bảng, thêm chỉ mục, bổ sung cột, chuyển đổi dữ liệu cũ hoặc cập nhật bảng ghi nhận phiên bản. Nó khác với việc chỉ bật một database server.

Một lifecycle đơn giản:

```mermaid
flowchart LR
    A["db: PostgreSQL start"] --> B{"db healthy?"}
    B -->|"Có"| C["migrate: chạy SQL phiên bản"]
    C --> D{"Exit code 0?"}
    D -->|"Có"| E["app: khởi động và đọc schema"]
    B -->|"Chưa"| F["Chờ / kiểm tra db healthcheck"]
    D -->|"Không"| G["Chặn khởi động app, điều tra lỗi"]
```

Nếu backend cần bảng `public.tasks` nhưng chỉ khai báo:

```yaml
services:
  db:
    image: postgres:16-alpine

  app:
    image: example.invalid/team/api:dev
    depends_on:
      - db
```

thì `depends_on` dạng ngắn chỉ yêu cầu **db được khởi động trước app**. Nó **không bảo đảm DB đã nhận kết nối**, càng không bảo đảm bảng `tasks` được tạo. Ví dụ trên chỉ minh họa cú pháp: image `example.invalid` là placeholder và database chưa đủ environment để chạy.

### Ba khái niệm không được đánh đồng

| Mốc | Dấu hiệu có thể kiểm tra | Chưa thể suy ra |
|---|---|---|
| **Container started** | Docker báo container đang `running`. | PostgreSQL đã nhận connection. |
| **Database healthy** | Healthcheck như `pg_isready` thành công trên endpoint thật. | Schema/seed data và migration đã đúng. |
| **Migration completed successfully** | Job migration kết thúc **exit code 0** sau khi công cụ migration xác nhận thành công. | Mọi chức năng ứng dụng đều chạy đúng; app vẫn cần tự kiểm tra và retry runtime. |

**Lưu ý:** `pg_isready` kiểm tra PostgreSQL có khả năng chấp nhận kết nối, không phải một integration test của schema, credentials hoặc quyền nghiệp vụ. Muốn khẳng định bảng mới tồn tại, phải kiểm tra bằng SQL/migration tool thích hợp.

## 2. Ba điều kiện depends_on cần hiểu chính xác

Docker Compose có các điều kiện thường dùng trong `depends_on` dạng dài:

```yaml
services:
  db:
    image: postgres:16-alpine
    # Cấu hình DB và healthcheck đầy đủ sẽ có ở lab.

  migrate:
    image: postgres:16-alpine
    depends_on:
      db:
        condition: service_healthy
    # Chạy một tác vụ hữu hạn: thành công thì exit 0.

  app:
    image: example.invalid/team/app:dev
    depends_on:
      migrate:
        condition: service_completed_successfully
```

Đoạn này **chỉ để nhận diện dependency graph**, chưa phải Compose file chạy được. File đầy đủ ở mục 4 có user/database/secret, script migration, network và volume.

| `condition` | Compose chờ điều gì? | Khi nào nên chọn? |
|---|---|---|
| `service_started` | Dependency đã được khởi động. | Dependent tự retry hoặc chỉ cần thứ tự start cơ bản. |
| `service_healthy` | Dependency có healthcheck và đạt `healthy`. | Chờ DB nhận kết nối trước migration. |
| `service_completed_successfully` | Dependency là tác vụ hữu hạn, **thoát mã 0**. | Chờ migration/init job thành công trước khi start app. |

**Job migration phải thật sự kết thúc.** Nếu bạn đưa migration vào một container vừa chạy `psql` vừa giữ process sống mãi bằng `sleep infinity`, nó không bao giờ đạt `service_completed_successfully`. Ngược lại, **không nên áp dụng `service_completed_successfully` cho database**: database thường là dịch vụ chạy lâu dài, không phải job cần exit 0.

Nếu migration kết thúc với exit code khác 0, Compose không được xem điều kiện hoàn thành thành công là đã thỏa để start dependent đang chờ. Kết quả dòng lệnh, thông báo lỗi và trạng thái các container phụ thuộc có thể khác giữa các bản CLI; cần xác nhận bằng `ps` và `logs`, không dựa vào một chuỗi error cố định.

## 3. Lab: db healthy → migration exit 0 → app chạy

Ta xây dựng ba service dùng chung Docker network:

- **`db`** chạy PostgreSQL, dùng named volume `pg_data` và healthcheck có **địa chỉ TCP loopback nội bộ**.
- **`migrate`** dùng image PostgreSQL có sẵn `psql`, mount thư mục SQL chỉ đọc, chạy migration một lần và **thoát**. Nó chỉ start sau khi `db` healthy.
- **`app`** dùng `psql` trong image PostgreSQL để **mô phỏng điểm khởi động của backend**: kiểm tra bảng phiên bản và bảng dữ liệu, ghi log `APP_SCHEMA_VERIFIED`, rồi giữ tiến trình chạy để quan sát. Nó chỉ start khi `migrate` hoàn tất thành công.

**Phạm vi mô phỏng:** `app` ở đây là **harness minh họa thứ tự khởi động**, không phải HTTP API hoàn chỉnh. Ứng dụng thật sẽ thay bằng image API/worker của dự án và cần logic startup, healthcheck, truy vấn DB cùng xử lý lỗi thực tế. Dùng chung image `postgres:16-alpine` cho cả DB, job migration và harness giúp lab không phải build thêm image hay cài client ở runtime.

### 3.1. Chuẩn bị cấu trúc project

Tạo các file dưới thư mục `migration-gate-lab`:

```text
migration-gate-lab/
├── compose.yaml
├── migrations/
│   └── 001_create_tasks.sql
└── secrets/
    └── db_password.txt
```

**`secrets/db_password.txt` chỉ dùng trong lab**. Đặt một mật khẩu giả **không dùng lại ở bất kỳ hệ thống thật nào**, chẳng hạn chuỗi `local-demo-change-me`. Trên Linux/macOS với Bash:

```bash
mkdir -p migrations secrets
printf '%s\n' 'local-demo-change-me' > secrets/db_password.txt
chmod 600 secrets/db_password.txt
```

Trên Windows, có thể tạo tệp qua editor hoặc công cụ phù hợp và bảo vệ quyền truy cập của tệp trên máy; kiểm tra cách mã hóa/line ending để tránh ký tự không chủ ý. Nội dung file là **một giá trị password**, không phải dòng `POSTGRES_PASSWORD=...`. Nếu Compose/Docker chạy với user namespace hoặc cơ chế file sharing khác, quyền đọc secret bind-backed cần được kiểm tra ở runtime.

Bổ sung `secrets/` vào `.gitignore` của repository nếu tự triển khai lab, nhưng nhớ rằng `.gitignore` **không tự gỡ các file từng được commit**. Trong production, dùng secret store và cấp quyền tối thiểu; file-backed secret của Compose local **không tự mã hóa file nguồn trên host**.

### 3.2. Viết migration SQL có transaction và dấu mốc phiên bản

Nội dung `migrations/001_create_tasks.sql`:

```sql
BEGIN;

CREATE TABLE IF NOT EXISTS public.schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.tasks (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO public.schema_migrations (version)
VALUES ('001_create_tasks')
ON CONFLICT (version) DO NOTHING;

COMMIT;
```

Cách đọc file:

1. `BEGIN` và `COMMIT` bao các lệnh DDL/DML của **bài thực hành** trong một transaction PostgreSQL. Nếu có lỗi làm transaction bị abort trước `COMMIT`, thay đổi chưa commit không được lưu.
2. `CREATE TABLE IF NOT EXISTS` cho phép chạy lại cùng script trong lab mà không báo lỗi vì bảng **đã có**.
3. Bảng `schema_migrations` là **dấu mốc đơn giản** để app biết version `001_create_tasks` đã được ghi nhận.
4. `INSERT ... ON CONFLICT DO NOTHING` tránh chèn trùng khóa version khi chạy lại.

**Cảnh báo học thuật:** Đây là **minh họa tối giản**, không phải migration framework đầy đủ. `IF NOT EXISTS` **không xác nhận cấu trúc bảng cũ thực sự khớp**; khi nâng schema từ nhiều version, công cụ chuyên dụng cần quản lý thứ tự, checksum, lock, lịch sử applied migrations, transactional boundaries và rollback phù hợp. Không viết lại một migration đã được áp dụng rồi coi version cũ vẫn mang ý nghĩa như trước.

Với những thay đổi PostgreSQL không cho phép chạy trong transaction thông thường hoặc thao tác dữ liệu quá lớn, cần tách migration và lập kế hoạch an toàn; không áp dụng bừa mẫu `BEGIN ... COMMIT` cho mọi DDL.

### 3.3. Viết file compose.yaml hoàn chỉnh

```yaml
name: migration-gate-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 3s
      timeout: 3s
      retries: 20
      start_period: 10s
    networks:
      - data_net

  migrate:
    image: postgres:16-alpine
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGUSER: appuser
      PGDATABASE: appdb
    secrets:
      - db_password
    volumes:
      - type: bind
        source: ./migrations
        target: /migrations
        read_only: true
        bind:
          create_host_path: false
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        echo "MIGRATE_BEGIN"
        psql -X -v ON_ERROR_STOP=1 -f /migrations/001_create_tasks.sql
        echo "MIGRATE_SUCCESS"
    restart: "no"
    networks:
      - data_net

  app:
    image: postgres:16-alpine
    depends_on:
      migrate:
        condition: service_completed_successfully
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGUSER: appuser
      PGDATABASE: appdb
    secrets:
      - db_password
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        applied="$$(psql -X -At -v ON_ERROR_STOP=1 -c "SELECT COUNT(*) FROM public.schema_migrations WHERE version = '001_create_tasks';")"
        [ "$$applied" = 1 ] || { echo "APP_FAIL: missing migration" >&2; exit 1; }
        task_count="$$(psql -X -At -v ON_ERROR_STOP=1 -c "SELECT COUNT(*) FROM public.tasks;")"
        echo "APP_SCHEMA_VERIFIED task_count=$$task_count"
        trap 'echo "APP_STOP"; exit 0' TERM INT
        while :; do sleep 30 & wait $$!; done
    restart: unless-stopped
    networks:
      - data_net

volumes:
  pg_data:

networks:
  data_net:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

**Chú ý cơ chế shell:** `migrate` và `app` ghi đè `entrypoint` của image PostgreSQL để chạy `/bin/sh -ec` như một tiến trình client, **không start PostgreSQL server trong hai service này**. Chỉ `db` chạy database server. Với `command` dạng một phần tử YAML block scalar, cả script được truyền làm **một đối số** cho shell `-c`.

### 3.4. Giải thích những dòng dễ nhầm

| Thành phần | Tác dụng | Giới hạn cần hiểu |
|---|---|---|
| `db.healthcheck` sử dụng `pg_isready -h 127.0.0.1` | Kiểm tra PostgreSQL nhận kết nối TCP **từ trong container db**. | Không kiểm tra schema hoặc quyền của appuser với từng bảng. |
| `migrate.depends_on.db.condition: service_healthy` | Job chỉ được start sau khi DB healthy lúc tạo stack. | DB có thể mất kết nối sau đó; `psql` vẫn cần xử lý lỗi. |
| `migrate.entrypoint: ["/bin/sh","-ec"]` | Chạy script, dừng khi lệnh thất bại theo `-e`, không biến job thành server chạy mãi. | Shell `-e` có ngoại lệ; `psql` vẫn phải bật `ON_ERROR_STOP=1`. |
| `psql -X -v ON_ERROR_STOP=1 -f ...` | Chạy file SQL và trả mã lỗi khi gặp SQL error, không bị file cấu hình `psqlrc` cá nhân ảnh hưởng. | Chỉ bảo đảm exit code phản ánh lệnh `psql`; không thay migration manager. |
| `restart: "no"` của `migrate` | Job kết thúc rồi giữ trạng thái để Compose kiểm tra; không tự lặp khi lỗi. | Job lỗi cần sửa và chạy lại có chủ đích, không restart vô hạn. |
| `app.depends_on.migrate.condition: service_completed_successfully` | App chỉ start sau khi job migration kết thúc **thành công**. | Không giám sát mọi thay đổi schema sau khi app đã chạy. |
| `POSTGRES_PASSWORD_FILE` | Entry point PostgreSQL đọc file secret thay vì password literal trong YAML. | File nguồn trên host vẫn cần bảo vệ; dữ liệu auth ở PGDATA có vòng đời riêng. |
| `PGPASSWORD="$$(cat ...)"` | Script đọc secret trong container; `$$` giữ dấu đô la cho shell runtime. | `PGPASSWORD` nằm trong environment tiến trình sau export; lab thuận tiện nhưng production nên cân nhắc cơ chế credential hạn chế lộ. |
| `pg_data:/var/lib/postgresql/data` | Named volume giữ PGDATA qua recreate/down thông thường. | `down --volumes` có thể xóa dữ liệu; không dùng khi chỉ muốn chạy lại migration. |
| Không có `ports:` trên `db` | Service cùng `data_net` kết nối qua `db:5432`. | Chỉ cần publish host port nếu có nhu cầu thực sự và bảo vệ kết nối. |

**Vì sao có dấu `$$` trong script Compose?** Compose nội suy giá trị chứa dấu `$` trước khi container chạy. Trong `command`, viết `$$(cat /run/secrets/db_password)` để Docker Compose chuyển thành `$(cat /run/secrets/db_password)` cho shell **bên trong container**. Tương tự `$$applied` và `$$!` trở thành `$applied` và `$!` ở runtime. Nếu dùng `$applied` trực tiếp trong YAML, Compose có thể cố nội suy từ môi trường CLI hoặc biến thành chuỗi rỗng.

File SQL được bind mount **chỉ đọc** từ host. Nếu chứa đường dẫn sai hoặc thiếu `001_create_tasks.sql`, job migration sẽ lỗi; đừng tạo thư mục source ngẫu nhiên để che lỗi path.

## 4. Khởi chạy và kiểm chứng migration đã hoàn tất

### 4.1. Kiểm tra cấu hình và image trước

Tại thư mục chứa `compose.yaml`, `migrations/001_create_tasks.sql` và `secrets/db_password.txt`:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose pull
```

`config --quiet` kiểm tra Compose model được phân tích; **nó chưa khẳng định** database login được hay SQL đúng. `pull` tải image trước để giảm nhiễu thời gian download khi học thứ tự chạy.

**Lưu ý về secret:** `docker compose config` không nên được in nguyên văn lên log công khai khi project có biến/đường dẫn nhạy cảm. Trong lab, tên file secret có thể hiện ra dù nội dung không được đưa nguyên văn vào YAML.

### 4.2. Dựng stack

```bash
docker compose up -d
docker compose ps --all
docker compose logs --timestamps --tail=100 db migrate app
```

Kết quả mong đợi khi chạy thành công:

- `db` ở trạng thái `running` và health `healthy`.
- `migrate` là container **đã kết thúc thành công**, exit code 0; **nó không cần running**.
- `app` ở trạng thái `running` sau migration; log app chứa `APP_SCHEMA_VERIFIED task_count=0` nếu bảng đang trống.
- Log migration có `MIGRATE_BEGIN`, output SQL và `MIGRATE_SUCCESS`.

Thời điểm log chính xác phụ thuộc tốc độ khởi tạo PostgreSQL và máy chạy. **Không nên yêu cầu app luôn có log sau đúng một số giây cố định**. Hãy đối chiếu timestamp và các trạng thái.

Nếu muốn lọc rõ:

```bash
docker compose logs migrate
docker compose logs app
docker compose ps --all
```

Đừng nhầm container `migrate` ở trạng thái **exited (0)** với lỗi. Đây chính là một job hữu hạn được thiết kế để hoàn tất.

### 4.3. Kiểm tra schema và version thực sự trong DB

Sau khi DB healthy, dùng `psql` từ **container app** (đã có biến kết nối `PGHOST`/`PGUSER`/`PGDATABASE`) để kiểm tra thêm:

```bash
docker compose exec app sh -ec \
  'export PGPASSWORD="$(cat /run/secrets/db_password)"; psql -X -v ON_ERROR_STOP=1 -c "\dt public.*"'

docker compose exec app sh -ec \
  'export PGPASSWORD="$(cat /run/secrets/db_password)"; psql -X -v ON_ERROR_STOP=1 -c "SELECT version, applied_at FROM public.schema_migrations;"'
```

Lệnh trên chỉ nên chạy trong lab không có dữ liệu nhạy cảm; nếu output có thông tin riêng tư, không dán vào log/issue công khai. Kết quả dự kiến có bảng `schema_migrations`, `tasks` và version `001_create_tasks`.

Có thể ghi một bản ghi thử bằng kết nối từ `app`:

```bash
docker compose exec app sh -ec \
  'export PGPASSWORD="$(cat /run/secrets/db_password)"; psql -X -v ON_ERROR_STOP=1 -c "INSERT INTO public.tasks(title) VALUES ('\''learn-compose'\'');"'
```

Nếu shell/terminal không hỗ trợ kiểu quoting Bash trên, hãy chạy `docker compose exec app sh` tương tác và tự nhập lệnh `psql` với giá trị SQL phù hợp. Trong production, mọi chuỗi đầu vào động của ứng dụng phải dùng **parameterized query**, không nối thẳng dữ liệu người dùng vào SQL.

### 4.4. Giải thích thứ tự theo timestamp

```mermaid
sequenceDiagram
    participant C as Compose
    participant D as db / PostgreSQL
    participant M as migrate / psql
    participant A as app / verifier
    C->>D: Start db
    D-->>C: Healthcheck healthy
    C->>M: Start migrate
    M->>D: Chạy SQL transaction
    D-->>M: SQL thành công
    M-->>C: Exit code 0
    C->>A: Start app
    A->>D: SELECT schema_migrations và tasks
    D-->>A: Trả kết quả
    A-->>C: APP_SCHEMA_VERIFIED (app tiếp tục chạy)
```

Mục tiêu không phải “migration chạy càng nhanh càng tốt”, mà là có **rào chắn đáng tin cậy** trước khi ứng dụng dùng một schema mới.

## 5. Khi migration lỗi: phải chặn app và giữ bằng chứng

Một migration không thành công có thể do SQL sai, sai credential, schema cũ khác dự kiến, thiếu quyền, mất kết nối database hoặc volume/disk hết dung lượng. **Không được biến lỗi đó thành exit code 0** chỉ để Compose cho app start.

### 5.1. Thử gây lỗi có kiểm soát

Trong **môi trường lab riêng, không có dữ liệu cần giữ**, sửa `migrations/001_create_tasks.sql` bằng cách thêm một câu SQL chắc chắn lỗi **ngay trước dòng `COMMIT;`**:

```sql
SELECT 1 / 0;
COMMIT;
```

Giữ nguyên `BEGIN;` và các câu khác phía trên. Đây là đoạn **thay đổi cuối file để gây lỗi**, không phải toàn bộ migration SQL hợp lệ. Vì câu `SELECT 1 / 0` gây lỗi trong transaction, `psql -v ON_ERROR_STOP=1` phải dừng với mã lỗi thay vì in `MIGRATE_SUCCESS`.

Để quan sát từ một vòng đời tạo container sạch, dừng và xóa **container/network**, nhưng giữ dữ liệu volume:

```bash
docker compose down
docker compose up -d
docker compose ps --all
docker compose logs --tail=100 migrate app
```

Kết quả mong đợi:

- `db` được khởi động và healthy.
- `migrate` lỗi và exit **khác 0**.
- Service `app` trong lần khởi chạy mới **không được vượt qua** điều kiện `service_completed_successfully`.
- `docker compose up -d` có thể trả mã lỗi hoặc thông báo dependency failure tùy CLI; luôn kiểm tra trạng thái/log thực tế.

Nếu database volume đã có bảng từ một lần migration thành công trước đó, **không được kết luận câu lệnh tạo bảng đã “rollback sạch cả database”**: transaction lỗi lần hiện tại chỉ rollback những thay đổi chưa commit của lần này, không xóa cấu trúc đã commit trước đó.

**Tuyệt đối không đưa câu SQL gây lỗi này vào môi trường có dữ liệu thật.** Chỉ thử trong project lab cô lập và kiểm tra đúng Docker context/project.

### 5.2. Sửa migration rồi chạy lại

Xóa dòng `SELECT 1 / 0;`, kiểm tra file trở về phiên bản hợp lệ. Dùng một vòng đời sạch của các container:

```bash
docker compose down
docker compose config --quiet
docker compose up -d
docker compose logs --tail=100 migrate app
docker compose ps --all
```

Lần chạy mới, job migration có thể kết thúc mã 0 và app được start.

Vì SQL được **bind mount**, việc sửa nội dung file SQL trên host không nhất thiết được Compose xem là **thay đổi cấu hình container**; một container migration đã kết thúc ở lần trước **không tự chạy lại chỉ vì bạn sửa file**. Cần chủ động chạy lại job đúng cách. Trong lab, `down` rồi `up` là cách dễ quan sát; trong production, phải có orchestration migration rõ ràng và không tùy tiện tháo database.

### 5.3. Vì sao không viết `|| true`?

Đây là **phản ví dụ không nên dùng**:

```sh
psql -f /migrations/001_create_tasks.sql || true
echo "migration done"
```

Dù `psql` lỗi, `true` làm shell tiếp tục và có thể khiến job thoát mã 0. Compose sẽ hiểu migration **thành công** dù schema chưa đúng.

Cách phù hợp hơn:

```sh
set -e
psql -X -v ON_ERROR_STOP=1 -f /migrations/001_create_tasks.sql
echo "MIGRATE_SUCCESS"
```

Khi thao tác cần xử lý lỗi để retry, phải giữ **kết quả cuối cùng phản ánh đúng thành công/thất bại**, giới hạn số lần retry và log nguyên nhân mà không lộ secret. Không chuyển mọi lỗi DDL thành “bỏ qua” một cách vô điều kiện.

## 6. Tại sao initdb.d không thay thế migration lặp lại?

Image PostgreSQL chính thức hỗ trợ chạy các script khởi tạo trong đường dẫn `/docker-entrypoint-initdb.d` khi **data directory còn mới/chưa có cluster DB**. Điều này hữu ích để chuẩn bị dữ liệu ban đầu trên một volume trống, nhưng không phải cơ chế migration đáng tin cậy cho các lần cập nhật sau.

| Trường hợp | Script `/docker-entrypoint-initdb.d` | Migration job độc lập |
|---|---|---|
| PGDATA mới, DB chưa init | Có thể được chạy trong giai đoạn init của entrypoint. | Có thể chạy sau khi DB healthy nếu được điều phối. |
| PGDATA đã có dữ liệu từ lần trước | Thông thường **không chạy lại** init scripts. | Có thể chạy theo pipeline/chính sách migration, theo dõi version đã áp dụng. |
| Cần đưa schema từ version N lên N+1 | Không phù hợp nếu trông chờ init scripts tự chạy lại trên volume cũ. | Dùng migration được version hóa, kiểm tra lỗi và rollback/recovery. |
| Cần dữ liệu bền vững qua `down`/`up` | Dựa vào named volume và DB engine. | Cũng dựa vào volume; job không sở hữu dữ liệu DB. |
| Chạy nhiều bản ứng dụng cùng lúc | Không xử lý chiến lược tương thích schema. | Vẫn cần kế hoạch backward-compatible, serialization và coordination. |

Đồng thời, thay `POSTGRES_DB`, `POSTGRES_USER` hoặc `POSTGRES_PASSWORD_FILE` trong Compose **không tự sửa cluster DB đã tồn tại**. Các biến khởi tạo PostgreSQL này chủ yếu có tác dụng khi tạo cluster lần đầu; người vận hành phải quản lý user, database, password rotation hoặc schema thay đổi trên dữ liệu hiện hữu bằng thao tác phù hợp.

**Không xóa volume để “ép initdb.d chạy lại” trên môi trường có dữ liệu cần giữ.** `docker compose down --volumes` có thể phá hủy PGDATA của lab/project; trong production, đây là sự cố mất dữ liệu nghiêm trọng nếu không có backup/restore đúng.

## 7. Rerun, idempotency và version: phần khó của migration thực tế

Một migration được triển khai tốt thường cần:

- **Theo dõi phiên bản đã áp dụng** để không thực thi lại những bước không an toàn.
- **Phát hiện migration cũ bị sửa** qua checksum hoặc cơ chế lịch sử của migration tool.
- **Đảm bảo thứ tự**: version N phải hoàn tất trước khi áp dụng version N+1.
- **Kiểm soát transaction** ở nơi DB hỗ trợ và có kế hoạch recovery với thay đổi không giao dịch được.
- **Giữ lỗi thật**: khi migrate fail, không phát tín hiệu “completed successfully”.
- **Giới hạn đồng thời**: tránh hai runner cùng nâng schema bằng lock/leader orchestration hoặc công cụ migration có khóa an toàn.
- **Tương thích app phiên bản cũ và mới**: dùng mô hình expand–migrate–contract khi triển khai rolling update.

### IF NOT EXISTS chưa đủ cho production

Ví dụ lab:

```sql
CREATE TABLE IF NOT EXISTS public.tasks (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title TEXT NOT NULL
);
```

Nếu bảng `tasks` đã tồn tại nhưng có cấu trúc khác kỳ vọng, PostgreSQL có thể chỉ bỏ qua lệnh tạo bảng; **không xác nhận** các cột/kiểu/constraint khớp. Bởi vậy, đừng dùng `IF NOT EXISTS` thay thế framework migration phiên bản hóa như Flyway, Liquibase, Alembic hoặc công cụ phù hợp hệ sinh thái dự án.

### Chạy job một lần theo deployment không đồng nghĩa Compose luôn chạy lại

`depends_on: condition: service_completed_successfully` mô tả **điều kiện start** trong một lần Compose điều phối. Nó **không định nghĩa hệ thống migration lịch trình theo release**. Trong một số trạng thái, container `migrate` đã **exited (0)** có thể được Compose tái sử dụng khi chạy `up` lại, hoặc được recreate tùy thay đổi cấu hình/lệnh/version; không nên xem `up -d` là cơ chế bảo đảm chạy một migration mới cho mọi deploy.

Một quy trình deployment thật có thể tách stage:

1. Đưa image/code migration của release mới tới môi trường.
2. Chạy **migration runner** có kiểm soát, đợi exit code 0 và ghi audit/version.
3. Nếu migration fail, **không** tiếp tục đưa application release phụ thuộc schema mới.
4. Nếu thành công, triển khai/cập nhật ứng dụng theo kế hoạch tương thích.
5. Theo dõi metrics, log và rollback ứng dụng/DB theo chiến lược đã thử.

Có thể dùng `docker compose run --rm migrate` để chạy một lần job migration trong môi trường thích hợp, nhưng hãy chú ý nó có thể khởi động dependencies; nếu sau đó bạn lại dùng `up app` với chính dependency graph chứa `migrate`, Compose có thể cần xét/chạy job một lần nữa theo trạng thái container hiện tại. **Không ghép hai bước một cách máy móc**; hãy thiết kế stage, file Compose/override, version table và khóa migration sao cho việc chạy lại an toàn và được kiểm chứng.

## 8. Chú ý về credential, network, storage và healthcheck

### 8.1. Secret đúng vai trò, không in password

Lab dùng một file secret `./secrets/db_password.txt` cho cả ba service:

- `db` đọc qua `POSTGRES_PASSWORD_FILE` của image PostgreSQL.
- `migrate` và `app` đọc file secret từ `/run/secrets/db_password` rồi export `PGPASSWORD` cho client `psql`.
- Secret **không nằm nguyên văn** trong `compose.yaml` hoặc trong lệnh SQL.

Đây là phương án minh họa local Compose. Khi vận hành thật, cần phân quyền database riêng giữa **migration role** (được phép DDL) và **application role** (quyền DML tối thiểu), hạn chế quyền root trong container, xem xét `.pgpass` với quyền `0600` hoặc secret store/runtime credential phù hợp. Việc export `PGPASSWORD` vẫn làm password có thể tồn tại trong environment của tiến trình; không coi nó là mô hình bảo mật tuyệt đối.

**Tuyệt đối không thêm `set -x` vào shell chứa secret**, vì nó có thể ghi lại câu lệnh và giá trị ra log. Không print `PGPASSWORD`, không commit secret file, không chia sẻ nguyên output chứa credential và không dùng mật khẩu lab ở nơi khác.

### 8.2. Network và port

Ba container dùng `data_net` nên client kết nối PostgreSQL bằng `db:5432`:

```text
migrate → db:5432
app     → db:5432
```

Tên `db` được Docker DNS phân giải trên network Compose. `localhost` trong container `app` là chính container app, không phải database. Không cần `ports: "5432:5432"` chỉ để migrate/app kết nối DB; publish database ra host có thể tăng bề mặt tấn công.

### 8.3. Named volume là dữ liệu của DB, không phải job migration

`pg_data:/var/lib/postgresql/data` gắn vào **db**. Container `migrate` không cần mount PGDATA và **không nên sửa trực tiếp file PostgreSQL trên volume**. Mọi thay đổi schema phải qua giao thức SQL/client và transaction phù hợp. Điều này tránh làm hỏng dữ liệu khi database server đang chạy.

`docker compose down` mặc định giữ named volume. Nếu muốn kiểm tra migration trên **database hoàn toàn mới**, có thể dùng **project name riêng cho lab** hoặc chủ động tạo một môi trường DB mới; không xóa volume của project cũ theo thói quen.

### 8.4. DB healthy khác migration success, app running khác app ready

`pg_isready` trả kết quả tốt nhưng role có thể thiếu quyền DDL, file SQL có lỗi hoặc phiên bản schema đã sai. Ngược lại, migration exit 0 chỉ chứng minh **job đó** kết thúc theo tiêu chí của nó; một ứng dụng web còn có thể fail vì secret khác, cache chưa ready hoặc port không mở.

Đối với app thật, nên bổ sung **healthcheck/readiness endpoint** phản ánh ứng dụng đã khởi tạo đủ điều kiện. Một CI pipeline có thể dùng `docker compose up --wait` nếu CLI hỗ trợ, nhưng **không** nhầm nó với `service_completed_successfully` và phải kiểm tra cách CLI xử lý one-shot job đã exited trong stack. Test nghiệp vụ vẫn cần chạy riêng sau bước khởi tạo.

## 9. Chẩn đoán khi app không được khởi động

Bắt đầu từ cấu hình, trạng thái, log:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose ps --all
docker compose logs --timestamps --tail=100 db
docker compose logs --timestamps --tail=100 migrate
docker compose logs --timestamps --tail=100 app
```

| Triệu chứng | Khả năng nguyên nhân | Hướng xử lý |
|---|---|---|
| `db` chạy nhưng health `starting`/`unhealthy` | DB đang init, PGDATA lỗi, credentials/volume permission sai hoặc healthcheck chưa đúng. | Xem `logs db`, `pg_isready` và thời gian khởi tạo. |
| `migrate` chưa start | `db` chưa healthy hoặc dependency graph sai. | Kiểm tra `depends_on`, healthcheck và network. |
| `migrate` exit khác 0, không có `MIGRATE_SUCCESS` | SQL error, sai quyền, thiếu file SQL, password sai hoặc mất TCP connection. | Đọc log, kiểm tra `ON_ERROR_STOP=1`, source mount và role. |
| `migrate` exited (0) | **Đây là trạng thái kỳ vọng** của one-shot migration. | Kiểm tra log/SQL version rồi xem app đã được start chưa. |
| `app` không chạy sau migration fail | `service_completed_successfully` chưa thỏa; Compose chặn dependent. | Sửa migration; đừng bỏ điều kiện hay che lỗi bằng `|| true`. |
| `app` chạy rồi exit lỗi | App không truy vấn được schema, sai secret hoặc database mất kết nối sau migration. | Xem `logs app`, kiểm tra SQL và retry runtime. |
| `psql` báo `relation does not exist` | File SQL chưa chạy, chạy sai database/schema hoặc migration version không đúng. | Xác minh `PGDATABASE`/`search_path`, bảng version và migration log. |
| `permission denied` khi đọc secret | Quyền tệp nguồn, Docker Desktop/remote Engine hoặc user container không đọc được mount. | Kiểm tra file-backed secret/Engine thực tế, giới hạn quyền đúng. |
| `pg_data` có dữ liệu cũ dù sửa POSTGRES_DB | Biến init của Postgres không tự áp dụng lại trên cluster đã tồn tại. | Quản lý user/DB hiện hữu bằng SQL/migration, không xóa volume để ép init. |
| Sau khi sửa SQL, `up` không tự chạy job lại | Job exited và cấu hình container không đổi; file bind thay đổi không tự là lệnh rerun. | Chủ động tổ chức lại stage migration/recreate job sau khi đánh giá tác động. |
| Hai job CI migration cùng một DB | Race condition, lock hoặc schema conflict. | Dùng migration tool có lock và chỉ định runner/đường phối hợp triển khai. |

### Tách lỗi kết nối, SQL và thứ tự start

- **Connection refused/timeout:** Có thể là DB chưa nhận TCP, mạng sai, Docker context remote hoặc firewall/route.
- **Authentication failed:** Secret/role/credential sai, không phải lỗi DNS.
- **Permission denied for schema:** Role migration không có quyền DDL; không nên nâng quyền app runtime để né lỗi.
- **Relation does not exist:** Schema chưa được tạo, chạy migration sai DB/schema hoặc version không tương thích.
- **Job exited 0 nhưng app sai:** Migration tool có thể trả thành công giả, thiếu assertion/checksum hoặc app kỳ vọng phiên bản khác; phải kiểm tra sâu hơn.

**Đừng sửa sai bằng cách xóa volume hoặc bỏ `depends_on`**. Rào chắn migration đang giúp lộ lỗi sớm; xử lý nguyên nhân thật trước khi khởi chạy ứng dụng với schema không rõ trạng thái.

## 10. CI và triển khai: an toàn hơn một lệnh up may rủi

Một pipeline kiểm thử tích hợp có thể dùng Compose để tái tạo một DB riêng theo job:

```bash
docker compose -p ci-migration-example config --quiet
docker compose -p ci-migration-example up -d
docker compose -p ci-migration-example ps --all
docker compose -p ci-migration-example logs --tail=100 migrate app
```

**Đây là các bước minh họa**, chưa bao gồm assertion mã thoát của runner, chờ readiness có thời hạn, bước chạy bộ integration test và xử lý cleanup khi thất bại. CI thực tế cần:

1. **Project name duy nhất cho mỗi job**, dùng nhất quán cho `config`, `up`, `logs`, kiểm thử và `down`.
2. **Secrets test tách biệt**, không dùng credential production hoặc ghi secret vào log.
3. **Healthcheck có ý nghĩa**, chờ migration kết thúc thành công trước khi app start.
4. **Timeout/hủy bỏ khi kẹt**, tránh pipeline chờ job migration vô thời hạn.
5. **Khẳng định kết quả thực tế:** log/app readiness, câu SQL về phiên bản schema và kiểm thử nghiệp vụ; đừng chỉ xem `up -d` trả quyền điều khiển.
6. **Thu thập log khi thất bại** mà không tiết lộ dữ liệu nhạy cảm.
7. **Cleanup luôn chạy** qua `finally` hoặc `after_script` ngay cả khi migration/test lỗi.
8. **Cân nhắc giữ dữ liệu debug ngắn hạn**, nhưng xóa project/volume thử nghiệm theo chính sách và không đụng project khác.

Ví dụ dọn project CI riêng:

```bash
docker compose -p ci-migration-example down
```

Lệnh trên **giữ named volume theo mặc định**. Trong CI hoàn toàn cô lập, bạn có thể có chính sách chủ động dọn volumes test sau khi đã lưu artefact cần thiết, nhưng **không áp dụng `down --volumes` một cách mù quáng** trên môi trường có dữ liệu quan trọng.

### Production: chia giai đoạn và giữ tương thích

Với database có dữ liệu thật, migration thường cần được tách khỏi vòng đời tự khởi động của từng replica ứng dụng. Đặc biệt tránh tình huống nhiều API replica cùng chạy DDL trong entrypoint của mình.

Một quy trình có thể là:

```text
Backup/kiểm tra recovery
        ↓
Kiểm tra compatibility giữa app cũ và schema mới
        ↓
Chỉ một migration runner được điều phối
        ↓
Kiểm tra exit code, version/checksum và schema
        ↓
Cập nhật application version
        ↓
Readiness/integration smoke test và giám sát
```

Đối với thay đổi phá tương thích (xóa cột, đổi kiểu), nên lập kế hoạch **expand–migrate–contract** và rollback/roll-forward khả thi. **Rollback ứng dụng không tự động rollback schema/data**; với migration phá dữ liệu cần backup và quy trình khôi phục đã kiểm chứng. Không coi một `COMMIT` SQL đơn giản là đủ cho mọi database migration production.

## 11. Bài thực hành và câu hỏi tự kiểm tra

**Bài 1 — Ba điều kiện.** Phân biệt `service_started`, `service_healthy` và `service_completed_successfully`. Vì sao `db` nên được chờ healthy trước `migrate`, nhưng `app` phải chờ migration exit 0?

**Bài 2 — Đọc dependency graph.** Trong stack, service nào thực sự giữ PGDATA? Service nào chạy `psql` một lần rồi exit? Service nào đóng vai ứng dụng đang sử dụng schema? Vì sao không cần publish cổng 5432 ra host?

**Bài 3 — Kết quả migration thành công.** Khởi chạy lab và đối chiếu `docker compose ps --all` cùng log timestamp. Vì sao `migrate` ở trạng thái `exited (0)` là kết quả đúng, chứ không phải một service bị crash?

**Bài 4 — SQL version.** Đọc `schema_migrations` và `tasks` bằng `psql`. Vì sao việc tồn tại dòng `001_create_tasks` có ích? `CREATE TABLE IF NOT EXISTS` có bảo đảm schema đã đúng cấu trúc mong đợi không?

**Bài 5 — Migration thất bại.** Chèn `SELECT 1 / 0` vào trước `COMMIT` trong một môi trường lab riêng, khởi tạo lại container bằng `down`/`up -d` và quan sát. Điều gì xảy ra với exit code job, log `MIGRATE_SUCCESS` và điều kiện start app?

**Bài 6 — Đừng che lỗi.** Vì sao thêm `|| true` sau `psql` nguy hiểm? Hãy viết điều kiện nào để shell và Compose nhận biết job đã thất bại thật sự.

**Bài 7 — Init lần đầu.** Nếu bạn mount SQL vào `/docker-entrypoint-initdb.d`, nó có tự chạy lại khi file thay đổi nhưng PostgreSQL đã có volume dữ liệu không? Vì sao không nên xóa volume để cập nhật schema?

**Bài 8 — Secret.** `POSTGRES_PASSWORD_FILE` và `PGPASSWORD` trong lab khác nhau thế nào? Nếu file secret trên host có quyền đọc sai, bạn sẽ chẩn đoán ra sao mà không in password vào log?

**Bài 9 — Recreate/rerun.** Một job `migrate` đã exited 0, bạn sửa SQL mount và chạy `docker compose up -d`. Vì sao không được xem đây là bảo đảm migration mới sẽ chạy? Với dự án thật, bạn cần công cụ versioning/runner stage như thế nào?

**Bài 10 — Chạy song song.** Hai CI job hoặc hai API replica cùng chạy migration lên một DB. Những rủi ro race/lock/schema conflict là gì? Làm sao serialize hoặc dùng migration tool an toàn?

**Bài 11 — DB healthy nhưng app lỗi.** PostgreSQL trả `pg_isready` thành công, migration exit 0, nhưng app vẫn báo thiếu cột. Bạn kiểm tra những gì về database/schema/search_path, version và quyền? Vì sao healthcheck không đủ để chứng minh business correctness?

**Bài 12 — Dữ liệu bền vững.** Thêm một row vào `tasks`, `down` rồi `up -d`. Tại sao dữ liệu có thể giữ lại? Việc `down --volumes` sẽ tác động thế nào nếu đó là PostgreSQL production có dữ liệu thật?

**Bài 13 — Kiến trúc production.** Hãy xây dựng checklist cho một migration thay đổi schema phá tương thích: backup, kiểm tra app cũ/mới, phiên bản migration, runner đơn, lock, health/readiness, rollback hoặc roll-forward.

**Bài 14 — Định nghĩa thành công.** Sau khi `up -d` hoàn thành, bằng chứng tối thiểu nào chứng minh: (a) DB nhận TCP, (b) migration thành công, (c) app đã start đúng thứ tự, (d) chức năng nghiệp vụ thật sự hoạt động? Phân biệt việc quan sát log với assertion tự động trong CI.

### Dọn lab có kiểm soát

Trong đúng thư mục `migration-gate-lab`:

```bash
docker compose down
```

Lệnh này dừng/xóa container và network của project nhưng **giữ named volume `pg_data` theo mặc định**. File `migrations/001_create_tasks.sql` và `secrets/db_password.txt` vẫn ở host — hãy bảo vệ hoặc dọn file chứa password lab theo chính sách của workspace.

**Không thêm `--volumes` chỉ vì muốn sửa migration hoặc chạy lại container.** Nếu cần DB mới để kiểm thử, tạo project cô lập và chủ động quyết định vòng đời dữ liệu trước khi xóa.

## 12. Ghi nhớ

- **`db healthy` không đồng nghĩa `schema ready`.** Dùng healthcheck thực chất cho DB, sau đó chạy migration như một **job hữu hạn**.
- **`service_completed_successfully` là cổng điều kiện quan trọng**: app chỉ start sau khi migration exit code 0; job exit khác 0 phải chặn app, không che lỗi bằng `|| true`.
- **Migration phải có version, tính lặp lại có kiểm soát và xử lý concurrency.** `IF NOT EXISTS` hay việc Compose từng chạy job một lần không thay thế migration framework và pipeline release.
- **`/docker-entrypoint-initdb.d` chủ yếu dùng khi khởi tạo PGDATA mới**, không phải hệ thống migration tự chạy lại trên volume tồn tại.
- **Network, healthcheck, named volume và secrets giải quyết những phần khác nhau** của stack. Không publish DB không cần thiết, không log password, không xóa volume để ép schema thay đổi.
- **Khi triển khai thật, cần runner có kiểm soát, timeout, version check, backup và chiến lược tương thích/rollback**. `depends_on` giúp mô tả startup, không thay thế quản trị schema và dữ liệu lâu dài.
