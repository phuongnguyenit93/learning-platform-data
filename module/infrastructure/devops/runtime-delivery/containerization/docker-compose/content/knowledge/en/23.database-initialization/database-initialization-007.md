# Quản lý dữ liệu mẫu và tránh nạp lặp gây trùng dữ liệu

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Phân biệt **khởi tạo database**, **migration schema**, **seed dữ liệu tham chiếu**, **seed demo** và **test fixtures** trong dự án Docker Compose.
- Hiểu khi nào Docker Official Image PostgreSQL chạy các file dưới `/docker-entrypoint-initdb.d` và vì sao chúng không tự chạy lại khi named volume đã chứa database.
- Thiết kế khóa nghiệp vụ ổn định, `PRIMARY KEY`/`UNIQUE` và lệnh `INSERT ... ON CONFLICT` để seed có thể chạy lại mà không tạo duplicate.
- Dùng transaction và kiểm tra exit code để tránh nạp dữ liệu dang dở; phân biệt tính idempotent với việc chạy chính xác một lần.
- Thực hành PostgreSQL 16 trong Compose: khởi tạo schema một lần, seed hai lần, đối chiếu số dòng và giữ dữ liệu sau `down`/`up`.
- Xử lý bài toán seed thay đổi qua version, cạnh tranh giữa nhiều job, dữ liệu người dùng bị ghi đè, test isolation và cleanup an toàn.
- Kiểm tra secrets, healthcheck, named volumes và log trong quy trình dev/CI mà không xóa nhầm dữ liệu thật.

Bài thuộc chương **Cơ sở dữ liệu và khởi tạo** của module **DEVOPS_DOCKER_COMPOSE**. Module tập trung vào Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; thực hành stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy.

**Thông điệp trọng tâm:** việc một file seed có thể được thực thi nhiều lần là bình thường trong CI và môi trường phát triển. Thiết kế an toàn phải bảo đảm **kết quả dữ liệu đúng khi seed được chạy lại**, thay vì chỉ hy vọng lệnh chỉ chạy đúng một lần.

## 1. Phân biệt khởi tạo schema, migration, seed và fixtures

Các khái niệm dưới đây có vòng đời khác nhau:

| Loại | Chức năng | Thời điểm thích hợp | Có nên chạy lại tự do? |
| --- | --- | --- | --- |
| **Bootstrap database** | Tạo cluster, database, role và thiết lập nền. | Khi cấp database hoàn toàn mới. | Không mặc định; tùy công cụ/nguồn dữ liệu. |
| **Schema migration** | Tạo/thay đổi bảng, cột, index, constraints. | Mỗi lần nâng phiên bản schema. | Qua migration runner có version history; không chạy tùy tiện. |
| **Reference seed** | Mã danh mục, đơn vị tiền, trạng thái nghiệp vụ. | Khi tạo môi trường và cập nhật danh mục có kiểm soát. | Có, nếu idempotent, có owner và version. |
| **Demo seed** | Sản phẩm, người dùng, đơn hàng **giả** phục vụ giới thiệu. | Dev/demo/kiểm thử cho phép. | Có, nếu key ổn định; không đưa vào production mặc định. |
| **Test fixtures** | Bộ record riêng cho từng test hoặc suite. | Trước từng test hay nhóm test. | Có, nhưng cần isolation, rollback hoặc cleanup rõ ràng. |

Ví dụ: tạo bảng `products` là **schema**, còn ba dòng có `sku` `DEMO-BOOK-001`, `DEMO-PEN-001`, `DEMO-NOTE-001` là **seed**. Đừng kết hợp cả hai một cách mù quáng rồi kỳ vọng việc thay một file SQL sẽ đồng bộ mọi database đang chạy.

### 1.1. Vì sao cần tách dữ liệu mẫu khỏi dữ liệu thật?

Dữ liệu demo thường dễ bị thay, xóa hoặc reset theo nhu cầu học tập. Dữ liệu thật có thể chứa giao dịch, quan hệ khóa ngoại, lịch sử thay đổi hoặc dữ liệu nhạy cảm. Nếu seed trộn hai loại mà không phân định ownership, một lần chạy lại có thể:

- Thêm hai bản ghi cho cùng một sản phẩm nếu mỗi lần sinh ID mới.
- Ghi đè tên/giá người dùng vừa chỉnh.
- Xóa dữ liệu thật khi script áp dụng `DELETE`/`TRUNCATE` không có điều kiện.
- Làm test flake khi nhiều job cùng nạp một database shared.
- Tạo dữ liệu có schema cũ sau một lần deploy mới.

Một dataset mẫu nên có **mã nhận diện ổn định** và phạm vi môi trường rõ ràng. Không đưa PII, password thật hoặc thông tin từ production vào seed version-controlled.

## 2. Cơ chế `/docker-entrypoint-initdb.d` của PostgreSQL

Docker Official Image PostgreSQL có entrypoint xử lý các tệp `*.sql`, `*.sql.gz` và `*.sh` dưới thư mục `/docker-entrypoint-initdb.d` khi **khởi tạo một data directory chưa có database cluster**.

Với image `postgres:16-alpine` theo layout mặc định:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: training
      POSTGRES_DB: training
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
      - ./init/01-schema.sql:/docker-entrypoint-initdb.d/01-schema.sql:ro

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

Ở đây:

- `db_data` là named volume bền vững, không phải một thư mục mã nguồn.
- `/var/lib/postgresql/data` là đường dẫn dữ liệu mặc định của **tag PostgreSQL 16**; các major version khác có thể yêu cầu mount/`PGDATA` khác.
- `01-schema.sql` chỉ là file được mount. **Entrypoint** mới là thành phần quyết định có chạy nó hay không.
- `POSTGRES_PASSWORD_FILE` là biến được official image hỗ trợ để đọc password khởi tạo từ file Compose secret; không in password trong YAML.

### 2.1. Dòng thời gian: lần đầu và những lần sau

```text
Volume chưa chứa PostgreSQL cluster
    docker compose up -d
        |
        +-- entrypoint gọi initdb
        +-- chạy script trong /docker-entrypoint-initdb.d
        +-- PostgreSQL sẵn sàng

Volume đã chứa PostgreSQL cluster
    docker compose stop / restart / down rồi up
        |
        +-- entrypoint nhận ra dữ liệu hiện có
        +-- KHÔNG replay các init scripts
        +-- PostgreSQL mở dữ liệu cũ
```

**Không được nhầm** việc Compose **tái tạo container** với việc database được **khởi tạo lại**. Container có thể bị thay sau `up --force-recreate` mà named volume vẫn nguyên, nên `initdb.d` không chạy lại.

Nếu bạn cập nhật SQL trong `init/01-schema.sql` khi cluster đã tồn tại, `docker compose restart db` **không nâng schema**. Hãy dùng migration có version hoặc bước quản trị có kiểm soát.

### 2.2. Lỗi khởi tạo dở đặc biệt nguy hiểm

Docker Official Image cảnh báo: nếu một script trong `/docker-entrypoint-initdb.d` thất bại, entrypoint có thể thoát **sau khi cluster đã được tạo**. Lần restart tiếp theo thấy data directory không còn trống nên **không tiếp tục những script chưa hoàn tất**.

Khi gặp tình huống này:

1. Xem log để biết script và câu SQL gây lỗi.
2. Kiểm tra trạng thái database/cluster, không đoán từ việc container healthy.
3. Với môi trường đã có dữ liệu cần giữ, backup và sửa bằng migration/repair có kiểm soát.
4. Chỉ reset volume nếu đây là **môi trường hoàn toàn disposable** và đã xác nhận đúng project/daemon.
5. Không dùng `down -v` như thao tác khắc phục mặc định.

Nguồn: [Docker Docs — PostgreSQL guide](https://docs.docker.com/guides/postgresql/) và [PostgreSQL Docker Official Image](https://hub.docker.com/_/postgres).

## 3. Định danh dữ liệu ổn định và ràng buộc uniqueness

### 3.1. Ví dụ dễ tạo bản ghi trùng

```sql
INSERT INTO products (name, price_vnd)
VALUES ('Sổ tay demo', 45000);
```

Nếu bảng có ID tự tăng và không có unique business key, mỗi lần chạy có thể tạo thêm một row `'Sổ tay demo'` mới. Việc tên giống nhau không đủ để database hiểu chúng là cùng một sản phẩm.

Chọn khóa nghiệp vụ:

```sql
CREATE TABLE products (
    sku TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    price_vnd BIGINT NOT NULL CHECK (price_vnd >= 0)
);
```

Seed có khóa cố định:

```text
DEMO-BOOK-001
DEMO-PEN-001
DEMO-NOTE-001
```

`PRIMARY KEY (sku)` làm database từ chối hai record có cùng SKU. Một hệ thống có thể dùng mã tự nhiên, UUID **cố định trong dataset**, hoặc unique composite key như `(tenant_id, external_id)`. Quan trọng là **mỗi lần seed dùng lại cùng khóa cho cùng bản ghi**, không sinh UUID ngẫu nhiên mới.

### 3.2. Unique constraint bảo vệ khỏi race condition

Một chiến lược không đủ an toàn:

```text
Job A: SELECT WHERE sku='DEMO-BOOK-001' -> chưa có
Job B: SELECT WHERE sku='DEMO-BOOK-001' -> chưa có
Job A: INSERT -> thành công
Job B: INSERT -> trùng hoặc tạo row mới nếu không có constraint
```

Chỉ kiểm tra `SELECT` trước `INSERT` ở application code không loại bỏ race condition. **Database phải enforce uniqueness** bằng primary/unique constraint. Khi muốn xử lý conflict mà không báo lỗi, dùng `INSERT ... ON CONFLICT` phù hợp.

### 3.3. Duplicate phải được định nghĩa theo nghiệp vụ

Không phải hai row có cùng `name` đều là trùng: hai tenant có thể cùng một sản phẩm, hai người dùng có thể cùng tên. Cần xác định:

- Unique toàn hệ thống hay theo tenant?
- Chuẩn hóa chữ hoa/thường, khoảng trắng hoặc mã external thế nào?
- Khóa ngoại hoặc lịch sử có dựa vào ID nội bộ không?
- Trùng do dataset, import hay từ hành vi người dùng?

Đừng “dọn trùng” bằng `DELETE` hàng loạt khi chưa xác định **row canonical** và các mối quan hệ phụ thuộc.

## 4. Hai cách dùng `ON CONFLICT` để seed có thể chạy lại

### 4.1. `DO NOTHING`: thêm nếu chưa tồn tại

```sql
INSERT INTO products (sku, name, price_vnd)
VALUES
    ('DEMO-BOOK-001', 'Sách mẫu', 45000),
    ('DEMO-PEN-001', 'Bút mẫu', 12000)
ON CONFLICT (sku) DO NOTHING;
```

Lần đầu thêm hai sản phẩm; lần hai không thêm duplicate. Cách này phù hợp khi chỉ muốn **cấp giá trị ban đầu** mà không ghi đè dữ liệu đã tồn tại.

Điểm phải nhớ:

- `DO NOTHING` không cập nhật row cũ nếu giá/nội dung trong file seed thay đổi.
- Nó có thể che một trường hợp **cùng khóa nhưng dữ liệu khác**. Nếu cần đảm bảo dataset nhất quán, phải kiểm tra nội dung sau seed.
- Nó không nuốt tất cả lỗi SQL: foreign key, CHECK constraint hoặc permission vẫn có thể lỗi.

### 4.2. `DO UPDATE`: đồng bộ field do seed sở hữu

Ví dụ mã danh mục chỉ được hệ thống quản trị thay đổi:

```sql
INSERT INTO categories (code, title)
VALUES ('BOOK', 'Sách')
ON CONFLICT (code) DO UPDATE
SET title = EXCLUDED.title
WHERE categories.title IS DISTINCT FROM EXCLUDED.title;
```

`EXCLUDED.title` là giá trị đề xuất insert. `WHERE ... IS DISTINCT FROM ...` tránh write lại một row khi nội dung thực sự không đổi.

**Không áp dụng UPSERT bừa bãi cho field người dùng có thể sửa.** Nếu người dùng được phép đổi giá sản phẩm demo, `DO UPDATE SET price_vnd = EXCLUDED.price_vnd` có thể ghi đè giá đó mỗi khi job seed chạy lại.

### 4.3. Không dùng xóa bảng rồi nạp lại làm mặc định

```sql
-- KHÔNG khuyến nghị cho dữ liệu thật:
DELETE FROM products;
-- INSERT lại toàn bộ sản phẩm...
```

Cách này có thể xóa bản ghi người dùng, làm hỏng foreign key/audit history và dẫn tới trạng thái partial nếu có lỗi. Việc **tránh duplicate** không biện minh cho xóa dữ liệu không thuộc bộ seed.

Tương tự, `CREATE TABLE IF NOT EXISTS` chỉ xử lý việc tên bảng đã tồn tại; nó **không** là migration framework và không chứng minh schema đúng phiên bản.

Nguồn: [PostgreSQL 16 — INSERT, ON CONFLICT](https://www.postgresql.org/docs/16/sql-insert.html).

## 5. Transaction và exit code: không để seed nạp nửa chừng

Một dataset có thể gồm danh mục cha và sản phẩm con có foreign key. Nếu thêm danh mục thành công rồi lệnh thêm sản phẩm lỗi, môi trường có thể còn dữ liệu dở dang nếu các bước đã commit riêng.

### 5.1. Một transaction cho nhóm thay đổi liên quan

```sql
BEGIN;

INSERT INTO categories (code, title)
VALUES ('BOOK', 'Sách')
ON CONFLICT (code) DO NOTHING;

INSERT INTO products (sku, category_code, name, price_vnd)
VALUES ('DEMO-BOOK-001', 'BOOK', 'Sách demo', 45000)
ON CONFLICT (sku) DO NOTHING;

COMMIT;
```

Đây là đoạn **minh họa** với bảng `products` có cột `category_code`, không chạy nguyên đoạn trong schema đơn giản ở mục 3. Bài lab đầy đủ phía dưới có hai bảng và các cột phù hợp.

Với PostgreSQL, khi một câu lệnh trong transaction bị lỗi, transaction chuyển sang trạng thái lỗi và cần rollback. Chạy `psql -v ON_ERROR_STOP=1 -f ...` giúp seed runner **trả exit code lỗi**, để CI dừng thay vì báo xanh dù SQL không thành công.

### 5.2. Hai cấp độ phải kiểm tra

- **Kết quả command:** exit code của `psql`, log SQL lỗi (không chứa secrets) và thông tin transaction.
- **Trạng thái database:** số lượng bản ghi, khóa duy nhất, foreign keys, giá trị seed mong đợi và thời điểm tạo row có bị thay đổi ngoài ý muốn không.

Một command kết thúc exit code 0 chưa chứng minh dataset đúng nếu file seed đang thiếu hàng hoặc `DO NOTHING` bỏ qua một collision không mong muốn.

### 5.3. Idempotent không có nghĩa exactly-once cho mọi side effect

`ON CONFLICT DO NOTHING` giúp **không thêm trùng một row theo khóa database**, nhưng script có thể còn trigger, gọi service ngoài, phát message hoặc thay timestamp. Những side effect đó cần xử lý theo nghiệp vụ riêng. Không coi một câu `ON CONFLICT` là bảo đảm exactly-once cho toàn bộ quy trình.

Nếu seed lớn, có các thao tác không hỗ trợ transaction hoặc cần phân batch, phải thiết kế checkpoint/version và rollback ở cấp workflow. Bài lab dùng SQL nhỏ, phù hợp một transaction.

## 6. Lab PostgreSQL 16: schema chạy một lần, seed chạy hai lần

Mục tiêu lab: dùng Docker Compose tạo database, chỉ khởi tạo schema khi volume mới, sau đó **chủ động chạy seed nhiều lần** mà vẫn có đúng hai danh mục và ba sản phẩm demo. Không publish port PostgreSQL ra host.

### 6.1. Điều kiện và cấu trúc dự án

- Docker Engine/Desktop chạy Linux containers với Compose plugin.
- Có thể tải image `postgres:16-alpine`.
- Chạy trên Docker context/test daemon được phép, không dùng host database production.
- Các thư mục/tệp nguồn phải được tạo đúng trước khi `up` vì mount file dùng `create_host_path: false`.
- Dataset và password của lab đều **giả**, không dùng credential thật.

```text
pg-seed-lab/
├── compose.yaml
├── .gitignore
├── .dockerignore
├── init/
│   └── 01-schema.sql
├── seed/
│   └── seed.sql
└── secrets/
    └── db-password.txt
```

`.gitignore`:

```gitignore
secrets/
*.local.sql
```

`.dockerignore` nếu sau này có bước build context:

```dockerignore
secrets/
**/.env
**/.env.*
```

Script SQL demo có thể được review và commit, nhưng file chứa password thật phải nằm ngoài Git. `.gitignore` không xóa thông tin nhạy cảm đã từng commit trong lịch sử; nếu credential đã lộ, cần thu hồi/rotate.

### 6.2. Tệp `compose.yaml`

```yaml
name: pg-seed-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: training
      POSTGRES_DB: training
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
      - type: bind
        source: ./init/01-schema.sql
        target: /docker-entrypoint-initdb.d/01-schema.sql
        read_only: true
        bind:
          create_host_path: false
      - type: bind
        source: ./seed/seed.sql
        target: /tmp/seed.sql
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U training -d training"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    stop_grace_period: 30s

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

Giải thích:

- `db_data` lưu PostgreSQL cluster tại đường dẫn mặc định của `postgres:16-alpine`. Dữ liệu có thể sống lâu hơn container.
- `01-schema.sql` mount tại `/docker-entrypoint-initdb.d/01-schema.sql`: image chạy khi tạo cluster mới.
- `seed.sql` mount tại `/tmp/seed.sql`: chỉ có mặt như **file để gọi tường minh**, không nằm trong thư mục entrypoint init.
- `POSTGRES_PASSWORD_FILE` trỏ tới Compose secret, không chứa password trong YAML.
- `pg_isready` chỉ kiểm tra PostgreSQL nhận kết nối, **không bảo đảm seed/schema version đúng**.
- Không có `ports`, nên ứng dụng/CLI trong container có thể dùng Unix socket mà không phải mở port 5432 ra host.

### 6.3. Tệp `init/01-schema.sql`

```sql
CREATE TABLE IF NOT EXISTS course_categories (
    code TEXT PRIMARY KEY,
    title TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS course_products (
    sku TEXT PRIMARY KEY,
    category_code TEXT NOT NULL
        REFERENCES course_categories(code),
    title TEXT NOT NULL,
    price_vnd BIGINT NOT NULL CHECK (price_vnd >= 0),
    origin TEXT NOT NULL
        CHECK (origin IN ('seed', 'user')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

`code` và `sku` là **khóa nghiệp vụ ổn định**. Foreign key buộc sản phẩm phải gắn với danh mục hợp lệ. `origin` phân biệt dữ liệu seed với dữ liệu do ứng dụng/người dùng tạo. `created_at` giúp nhận biết row có bị xóa và tạo lại khi chạy seed lần sau không.

Trong hệ thống production, schema migration nên được quản lý bằng công cụ có version; `IF NOT EXISTS` trong lab không bảo đảm một bảng cùng tên luôn có đúng cột/kiểu dữ liệu.

### 6.4. Tệp `seed/seed.sql`

```sql
BEGIN;

-- Nạp danh mục trước các sản phẩm có khóa ngoại.
INSERT INTO course_categories (code, title)
VALUES
    ('BOOK',   'Sách'),
    ('OFFICE', 'Văn phòng phẩm')
ON CONFLICT (code) DO NOTHING;

-- SKU cố định, luôn nhận diện được cùng bản ghi.
INSERT INTO course_products
    (sku, category_code, title, price_vnd, origin)
VALUES
    ('DEMO-BOOK-001', 'BOOK',   'Sách thử nghiệm', 45000, 'seed'),
    ('DEMO-PEN-001',  'OFFICE', 'Bút thử nghiệm',  12000, 'seed'),
    ('DEMO-NOTE-001', 'OFFICE', 'Sổ thử nghiệm',  30000, 'seed')
ON CONFLICT (sku) DO NOTHING;

COMMIT;
```

Đặc tính:

1. Hai category và ba product có các key cố định.
2. Lần đầu seed thêm dữ liệu chưa có.
3. Lần sau `DO NOTHING` bỏ qua các key đã tồn tại, không thêm trùng.
4. Không có `DELETE`, không dùng timestamp hoặc UUID ngẫu nhiên làm key.
5. Không ghi đè row có khóa trùng. Nếu muốn cập nhật reference data, cần **policy UPSERT riêng**.

### 6.5. Bước 1 — Cấp password thử và kiểm tra mô hình

Trong thư mục `pg-seed-lab`, dùng Bash Linux/macOS/WSL:

```bash
mkdir -p secrets
umask 077
printf '%s' 'lab-password-not-for-production' > secrets/db-password.txt

docker compose version
docker context show
docker compose config --quiet
docker compose config --services
docker compose config --volumes
```

Tại PowerShell:

```powershell
New-Item -ItemType Directory -Force secrets | Out-Null
Set-Content -Path secrets/db-password.txt -Value 'lab-password-not-for-production' -NoNewline
docker compose config --quiet
```

Mật khẩu ở đây là chuỗi **giả cho lab**, không dùng cho môi trường khác. Trong môi trường thật, password phải đến từ nguồn được phê duyệt và được quản lý ngoài repository. Các lệnh `config` chỉ validate mô hình, chưa chứng minh mount, permission và tiến trình PostgreSQL hoạt động.

### 6.6. Bước 2 — Tạo cluster và xác minh bảng

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=60 db
```

Chờ tới khi `db` báo healthy. Log lần đầu có thể hiện `initdb` và việc thực thi `01-schema.sql`. Khi có PostgreSQL running, dùng `psql` **trong chính container database**:

```bash
docker compose exec -T db \
  psql -U training -d training -c "\dt"
```

Kỳ vọng `course_categories` và `course_products`.

Với Docker Official Image PostgreSQL trong cấu hình mặc định, kết nối **Unix socket local trong container** có thể dùng trust authentication, nên ví dụ `psql -U training -d training` không cần in password trên command line. Nếu môi trường của bạn đã đổi `pg_hba.conf` hoặc policy auth, phải cấp credential cho client qua cơ chế an toàn tương ứng; đây **không** phải khuyến nghị bỏ xác thực production.

Kiểm tra số bản ghi seed **trước khi gọi seed**:

```bash
docker compose exec -T db \
  psql -U training -d training -At \
  -c "SELECT count(*) FROM course_products WHERE origin = 'seed';"
```

Kỳ vọng `0` trên một database vừa khởi tạo. Nếu có sẵn row, kiểm tra volume và project/daemon trước; không xóa dữ liệu để ép kết quả mong đợi.

### 6.7. Bước 3 — Nạp seed lần đầu

```bash
docker compose exec -T db \
  psql -U training -d training \
  -v ON_ERROR_STOP=1 -f /tmp/seed.sql
```

Kiểm tra:

```bash
docker compose exec -T db \
  psql -U training -d training -At \
  -c "SELECT count(*) FROM course_products WHERE origin = 'seed';"

docker compose exec -T db \
  psql -U training -d training \
  -c "SELECT sku, title, price_vnd FROM course_products ORDER BY sku;"
```

Kỳ vọng `3` sản phẩm demo với ba SKU:

```text
DEMO-BOOK-001
DEMO-NOTE-001
DEMO-PEN-001
```

Không suy luận thứ tự row theo thứ tự `INSERT`; truy vấn đã dùng `ORDER BY sku` để có kết quả ổn định.

### 6.8. Bước 4 — Chạy lại seed và so sánh

Chạy **lần thứ hai**:

```bash
docker compose exec -T db \
  psql -U training -d training \
  -v ON_ERROR_STOP=1 -f /tmp/seed.sql
```

Rồi xác minh:

```bash
docker compose exec -T db \
  psql -U training -d training -At \
  -c "SELECT count(*) FROM course_products WHERE origin = 'seed';"

docker compose exec -T db \
  psql -U training -d training \
  -c "SELECT sku, count(*) AS occurrences FROM course_products GROUP BY sku HAVING count(*) > 1;"
```

Kỳ vọng:

- Số row `origin='seed'` **vẫn là 3**.
- Truy vấn trùng theo `sku` **không có row nào**.
- Thời gian `created_at` không bị reset khi chạy lại, bởi `DO NOTHING` không xóa hay cập nhật row cũ.

Vì `sku` có `PRIMARY KEY`, không thể tồn tại hai row cùng SKU trong bảng theo schema lab. Truy vấn `GROUP BY` ở đây nhằm minh họa bước kiểm chứng.

### 6.9. Bước 5 — Dữ liệu còn sau `down`/`up`

```bash
docker compose down
docker volume ls
docker compose up -d

docker compose exec -T db \
  psql -U training -d training -At \
  -c "SELECT count(*) FROM course_products WHERE origin = 'seed';"
```

Kỳ vọng `3`. `down` mặc định **giữ named volume**, nên PostgreSQL mở lại cluster đã có. `01-schema.sql` không tự chạy lại và `seed.sql` vẫn chỉ là file mount.

Điều kiện là bạn sử dụng **cùng Docker context, project name và volume mapping**. Nếu thay `-p` hoặc Docker daemon, một volume mới có thể được tạo và bạn sẽ thấy database trống, dù volume cũ chưa chắc đã bị xóa.

### 6.10. Bước 6 — Khi thay nội dung file seed

Nếu đổi title của `DEMO-PEN-001` trong `seed.sql` rồi chạy lại với `DO NOTHING`, title của row đã tồn tại **không thay đổi**. Đây là thiết kế bảo toàn row cũ. Muốn đồng bộ một field do seed sở hữu, dùng UPSERT có review hoặc versioned migration.

Vì `seed.sql` được mount **file-to-file**, một số editor dùng atomic rename khi lưu có thể khiến container tiếp tục nhìn thấy phiên bản file cũ qua bind mount. Nếu sau khi sửa mà kết quả không như dự kiến, kiểm tra nội dung file tại `/tmp/seed.sql` trong container (chỉ với dữ liệu SQL không nhạy cảm) và recreate service trên lab khi cần.

### 6.11. Bước 7 — Dọn lab có kiểm soát

Giữ volume để học tiếp:

```bash
docker compose down
```

Chỉ khi dữ liệu **hoàn toàn có thể bỏ** và đã kiểm tra đúng Docker context/project:

```bash
# CẢNH BÁO: xóa named volume của project lab và dữ liệu bên trong.
docker compose down -v
```

Không chạy `down -v` với database thật hoặc volume chưa backup. Không dùng `docker volume prune` hàng loạt để “sửa” lỗi seed: thao tác đó có thể ảnh hưởng project khác trên cùng daemon.

## 7. Vì sao seed có thể trùng dù init script chỉ chạy một lần?

Có nhiều con đường khiến cùng bộ dữ liệu bị nạp lại:

| Tình huống | Cơ chế | Điều phải kiểm soát |
| --- | --- | --- |
| Entry point PostgreSQL trên volume mới | Script `/docker-entrypoint-initdb.d` chạy lần đầu. | Schema/data mới, thứ tự script và kết quả lỗi. |
| Pipeline gọi `psql -f seed.sql` ở mỗi job | Mỗi lần CI đều có thể chạy seed. | Idempotency, exit code, cô lập job. |
| Hai API replicas chạy seed khi khởi động | Hai process cùng ghi database. | Tránh seed tại startup của mọi replica; job riêng và unique constraint. |
| Job seed có restart policy không phù hợp | Job kết thúc nhưng bị chạy lại. | One-shot semantics, không `restart: always` tùy tiện. |
| Seed sinh `uuid()` mới cho cùng đối tượng | Khóa dữ liệu mỗi lần khác. | Dùng key ổn định/deterministic. |
| `ON CONFLICT DO UPDATE` cập nhật mọi field | Row không trùng nhưng bị overwrite. | Chỉ update những field seed sở hữu. |
| Test fixtures không cleanup | Test sau nhìn thấy row của test trước. | Transaction rollback, schema/database riêng. |
| File CSV có duplicate bên trong | Một batch tự chứa nhiều bản ghi cùng business key. | Dedup source trước merge. |
| Người vận hành gọi seed thủ công | Script “chỉ được chạy một lần” bị chạy lại. | Bảo vệ tại DB, transaction, version marker. |
| Mỗi `up` dùng project name mới | Mỗi project tạo volume khác nhau. | Biết đang chạy ở database nào, không nhầm dữ liệu cũ biến mất. |

**Nơi gọi seed** và **khả năng seed chạy lại an toàn** là hai câu hỏi tách biệt. Không thể dựa hoàn toàn vào Docker Compose để bảo đảm nghiệp vụ “nạp một lần duy nhất trong suốt đời database”.

### 7.1. Nạp seed từ nhiều service có thể dẫn tới race

Ví dụ API và worker cùng dùng một database, cả hai có mã:

```text
startup:
  if not exists product('DEMO-BOOK-001'):
      insert product('DEMO-BOOK-001')
```

Nếu hai process cùng kiểm tra trước khi bên còn lại insert, cả hai có thể cùng chạy lệnh ghi. Dùng unique constraint để không tạo duplicate, nhưng một job có nhiều bảng vẫn nên **chạy riêng**, có transaction và điều phối.

Trong triển khai nhiều replicas, nên chạy seed ở **bước chuẩn bị dữ liệu trước khi ứng dụng nhận traffic**, không nhét logic seed vào mỗi instance API. Dù chọn một owner, idempotency vẫn cần vì job có thể được retry sau crash/network outage.

### 7.2. `down`, recreate và “volume rỗng” là ba sự kiện khác nhau

- `docker compose restart db`: restart container đang tồn tại; không làm data directory trống.
- `docker compose up -d --force-recreate db`: tạo lại container; named volume còn, trừ khi mapping/tên khác hoặc có thao tác xóa riêng.
- `docker compose down` rồi `up`: mặc định giữ named volumes.
- `docker compose down -v`: **có thể xóa named volumes top-level** và dữ liệu, cần cảnh báo nghiêm túc.
- Đổi tên project bằng `-p` hoặc `COMPOSE_PROJECT_NAME`: Compose có thể tạo volume **khác** với tên project mới, không nhất thiết volume cũ đã mất.
- Đổi Docker context: đang thao tác trên **daemon khác**, nên những volume cũ có thể không hiện ra.

Vì thế nếu thấy “seed không có” hoặc “database trống”, trước tiên xác minh **database, Docker context, project và mount path**, không xóa volume ngay.

## 8. Tách quy trình theo môi trường phát triển, CI và production

### 8.1. Development cá nhân

Dữ liệu mẫu nên:

- Có prefix/mã rõ ràng như `DEMO-*` để giảm nguy cơ đụng key thật.
- Dùng dữ liệu giả, không chứa PII hoặc mật khẩu production.
- Có lệnh seed explicit và có thể chạy lại nhiều lần.
- Giữ database trong **named volume thuộc project riêng**.
- Chỉ reset khi developer **chủ động yêu cầu**, không gắn lệnh xóa dữ liệu vào `up`.

Với lab, lệnh `docker compose exec -T db psql ... -f /tmp/seed.sql` phù hợp để quan sát. Với dự án lớn, có thể dùng task runner hoặc service one-shot, nhưng vẫn phải thiết kế transaction và quyền DB.

### 8.2. CI và kiểm thử tích hợp

Mục tiêu của CI là **môi trường có thể tái tạo** và không ảnh hưởng lẫn nhau.

Quy trình gợi ý:

```text
Cấp project riêng cho job
        |
        v
Khởi chạy PostgreSQL / chờ health
        |
        v
Áp dụng schema migrations đúng version
        |
        v
Chạy seed idempotent + kiểm tra exit code
        |
        v
Kiểm tra row count, keys, foreign keys
        |
        v
Chạy integration tests
        |
        v
Thu thập logs đã loại dữ liệu nhạy cảm
        |
        v
Dọn đúng project theo chính sách dữ liệu
```

Nếu nhiều CI jobs cùng Docker daemon, truyền project name riêng qua `-p`:

```bash
# Ví dụ, job id phải được tạo bởi CI và có ký tự hợp lệ.
docker compose -p ci_seed_job_123 up -d
docker compose -p ci_seed_job_123 ps
```

**Lưu ý:** khi dùng `-p`, các lệnh `config`, `exec`, `down` của job cũng phải dùng **cùng project name**. Không thay project giữa chừng rồi nghĩ đang nhìn một database duy nhất.

Nếu mỗi test case sửa cùng một row demo và chạy song song, seed idempotent **không tạo test isolation**. Cần transaction rollback, database/schema riêng, key fixture riêng hoặc cơ chế cleanup có kiểm soát.

### 8.3. Production và staging

Production **không nên tự nạp demo records** chỉ vì chúng đi kèm repository. Chỉ nhập những mã tham chiếu thật sự cần theo quy trình có review:

- Dataset/reference code được version-control, phê duyệt và có owner.
- Chạy migration trước seed nếu schema đã đổi.
- Có backup nhất quán và phương án rollback nếu seed tác động dữ liệu quan trọng.
- Sử dụng DB role ít quyền nhất, không cấp superuser cho mọi seed runner.
- Cấm `DELETE`/`TRUNCATE` hàng loạt chỉ để giải quyết duplicate.
- Ghi số inserted/skipped/updated và version seed, **không log token, password hoặc dữ liệu nhạy cảm**.
- Không dùng credential production cho lab, kể cả khi Compose YAML chỉ chứa đường dẫn `*_FILE`.

Đặc biệt, thay file `POSTGRES_PASSWORD_FILE` sau khi database đã khởi tạo **không tự đổi password của PostgreSQL user**. Việc rotate credential là một quy trình quản trị database riêng.

## 9. Quản lý dữ liệu seed thay đổi theo phiên bản

Khi dataset phát triển từ ba sản phẩm lên năm, hoặc tên danh mục thay đổi, phải chọn chính sách rõ ràng.

| Chính sách | Phù hợp với | Rủi ro/giới hạn |
| --- | --- | --- |
| **Insert missing** bằng `DO NOTHING` | Demo records chỉ cần tạo nếu chưa tồn tại. | File seed đổi không cập nhật row cũ. |
| **UPSERT có field ownership** | Reference data do hệ thống quản lý. | Dễ overwrite field user-owned nếu không review. |
| **Versioned seed batch** | Bộ dữ liệu quan trọng cần audit và upgrade. | Cần tracking, transaction và điều phối runner. |
| **Import staging + merge** | CSV/batch lớn cần normalize và dedup. | Cần kiểm tra khóa, số lượng và giới hạn transaction. |
| **Test reset** trong môi trường cô lập | Fixture dùng cho test có thể bỏ hết. | Không an toàn nếu môi trường shared hoặc chứa dữ liệu thật. |

### 9.1. Một bảng theo dõi seed version

```sql
CREATE TABLE applied_seed_batches (
    seed_key TEXT PRIMARY KEY,
    checksum TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Ví dụ mã:

```text
reference-categories-v1
reference-categories-v2
demo-catalog-v3
```

Một seed runner đủ tin cậy nên:

1. Xác minh schema version, DB context và quyền trước khi chạy.
2. Kiểm tra batch key và checksum đã được ghi hay chưa.
3. Nếu chưa có, chạy thay đổi dữ liệu trong **transaction có điều phối concurrency**.
4. Ghi batch marker **trong cùng transaction** với thay đổi dữ liệu.
5. Nếu cùng seed key nhưng checksum khác, **báo conflict** thay vì ngầm chạy script đã sửa.
6. Khi lỗi, rollback và trả non-zero.
7. Có quy trình sửa/rollback đã review khi reference data thay đổi.

**Không** chỉ thêm `INSERT INTO applied_seed_batches ... ON CONFLICT DO NOTHING` rồi giả định mọi thao tác seed là exactly-once. Nếu marker và dữ liệu được ghi qua nhiều transaction, hoặc hai runners không được điều phối, vẫn có thể xảy ra partial state/race.

### 9.2. Cạnh tranh giữa nhiều seed jobs

Unique constraint bảo vệ trùng **theo khóa**; không bảo đảm:

- Hai phiên bản dataset không cập nhật field theo thứ tự ngược nhau.
- Migration và seed không tranh chấp schema/lock.
- Hai job không làm tăng database load.
- Trigger và side effects bên ngoài không chạy nhiều lần.

Có thể dùng database advisory lock, scheduler/job lock hoặc runner có migration history. Lock chỉ là một **lớp điều phối**; vẫn cần ràng buộc dữ liệu, transaction và policy về version.

### 9.3. Nạp CSV nhiều dòng

Với CSV/import lớn, nên:

1. Đọc vào staging table.
2. Normalize key, encoding, whitespace/case theo nghiệp vụ.
3. Loại hoặc giải quyết duplicate **ngay trong nguồn**.
4. Kiểm tra foreign keys và constraint của bảng đích.
5. Merge bằng `INSERT ... SELECT ... ON CONFLICT` phù hợp.
6. Ghi số row nguồn, insert, skip, update, reject; đối chiếu trước/sau.
7. Xử lý batch size và deadlock khi concurrency cao.

Một `INSERT ... ON CONFLICT DO UPDATE` có nhiều source rows đụng **cùng một row đích** trong cùng statement có thể bị PostgreSQL từ chối (cardinality violation). Phải deduplicate nguồn trước khi merge, thay vì dựa vào thứ tự xuất hiện tình cờ.

## 10. Seed job trong Compose không thay được idempotency

### 10.1. Chờ database healthy chưa chắc schema đã sẵn sàng

Ví dụ khái niệm:

```yaml
services:
  seed_job:
    image: example/seed-runner:1.0
    depends_on:
      db:
        condition: service_healthy
```

`service_healthy` khiến Compose chờ healthcheck database khi start job. Nhưng PostgreSQL `pg_isready` chỉ phản ánh database đang **chấp nhận kết nối**, không chứng minh schema migration mới đã được áp dụng hay seed cũ đúng version.

`example/seed-runner:1.0` chỉ là image giả định, không thể chạy nếu chưa cung cấp chương trình và credential đúng. Khi viết runner thật, hãy dùng timeout, kiểm tra schema, transaction, exit code và secret provisioning.

### 10.2. `service_completed_successfully` cho job một lần

Nếu app phải chờ seed job hoàn tất, Compose có điều kiện:

```yaml
services:
  app:
    image: example/app:1.0
    depends_on:
      seed_job:
        condition: service_completed_successfully
```

Điều này diễn đạt **đợi seed job exit thành công trong luồng khởi động**. Nó không biến seed thành thao tác chỉ được thực thi **một lần duy nhất trong suốt đời database**. Khi job chạy lại ở đợt triển khai khác, script vẫn cần idempotency.

Một job seed ngắn hạn không nên được cấu hình `restart: always` chỉ vì muốn “tự chữa lỗi”: nếu chạy xong thành công rồi bị restart, nó có thể liên tục nạp lại dataset. Cần chính sách retry/job lifecycle phù hợp với công cụ điều phối.

### 10.3. Tránh seed ở mỗi API/worker startup

Nếu API scale lên ba replicas và mỗi instance đều seed khi start:

- Database nhận ba job có thể tranh nhau lock.
- Thời gian khởi động tăng.
- Hai version app có thể seed hai version dữ liệu khác nhau.
- Lỗi seed một instance có thể để các instance khác chạy với trạng thái không đồng nhất.

Tốt hơn: migration/seed là một **bước deploy chủ động** với một owner, sau đó ứng dụng start. Dù vậy vẫn cần primary/unique constraints vì job có thể được retry.

### 10.4. Quyền và password cho seed runner

Trong lab, `psql` chạy **trong DB container** qua local Unix socket, phù hợp để học. Production nên có seed runner độc lập dùng:

- DB role chỉ có quyền cần thiết đối với bảng seed/migration.
- Credential lấy từ Compose secret hoặc secret manager.
- Kết nối qua service DNS `db` trong Compose network, không hardcode container IP.
- Kết nối có timeout, lỗi xác thực được phân loại và exit code rõ ràng.
- Không đưa password vào Docker Compose YAML, command-line args hay logs.

**Không mặc định** PostgreSQL client `psql` hỗ trợ một biến tự đặt tên `PGPASSWORD_FILE`. Libpq hỗ trợ `PGPASSFILE`/passfile với định dạng và quyền phù hợp; một image hỗ trợ `POSTGRES_PASSWORD_FILE` ở **server init** không có nghĩa mọi client đều tự đọc biến `*_FILE` giống nhau.

## 11. Phát hiện và xử lý dữ liệu trùng đã tồn tại

Idempotent seed **ngăn trùng mới theo constraint**, nhưng không tự sửa bảng đã có duplicate từ trước.

### 11.1. Chọn đúng business key trước khi dò trùng

Ví dụ một bảng cũ **giả định** là `legacy_products` chưa có unique constraint:

```sql
SELECT sku, COUNT(*) AS duplicate_count
FROM legacy_products
GROUP BY sku
HAVING COUNT(*) > 1
ORDER BY duplicate_count DESC, sku;
```

Lệnh này **không chạy trực tiếp trên bài lab**, vì lab dùng `course_products` với `PRIMARY KEY(sku)`. Nó minh họa cách tìm duplicate ở bảng legacy. Khi áp dụng thực tế, cần cân nhắc:

- Key có phân biệt chữ hoa/chữ thường không?
- Một `sku` có thể xuất hiện ở hai tenant khác nhau không?
- Giá trị NULL/cách normalize có ý nghĩa thế nào?
- Có row nào là bản ghi hợp lệ dù cùng tên hay không?

Không dùng `GROUP BY title` rồi xóa các tên trùng nếu tiêu chí nghiệp vụ thực sự là SKU hoặc `(tenant_id, external_id)`.

### 11.2. Quy trình xử lý duplicate an toàn

1. Dừng những job có thể tiếp tục sinh duplicate.
2. Xuất báo cáo số nhóm khóa trùng, nguồn gốc và các row liên quan.
3. Tạo backup **nhất quán** và thử khôi phục trên môi trường riêng.
4. Chọn row cần giữ theo quy tắc nghiệp vụ, không chỉ “giữ ID nhỏ nhất”.
5. Cập nhật các foreign key/trạng thái phụ thuộc khi cần.
6. Xử lý audit log, event history và side effects liên quan.
7. Dọn dữ liệu có kiểm soát bằng migration được review.
8. Thêm unique constraint sau khi dữ liệu đã hợp lệ.
9. Chạy seed idempotent nhiều lần và kiểm tra dữ liệu sau mỗi lần.

**Không dùng `DELETE WHERE id NOT IN (SELECT MIN(id) ...)` tùy tiện**; nó có thể xóa row được tham chiếu hoặc loại sai bản ghi canonical.

### 11.3. Khi `DO NOTHING` bỏ qua dữ liệu không như mong đợi

Giả sử cùng SKU `DEMO-PEN-001` đã có từ trước nhưng price/title không giống file seed.

- Nếu đây là **row user-owned**, không tự overwrite; báo rằng seed đã skip theo policy.
- Nếu đây là **reference row seed-owned**, áp dụng UPSERT đúng field hoặc versioned migration.
- Nếu có collision giữa một SKU thật và SKU demo, đổi quy ước key hoặc xử lý dữ liệu trước; không che xung đột.
- Nếu dataset yêu cầu chính xác, thêm bước **verify expected values** sau seed và fail nếu không đạt.

Một script idempotent tốt có thể chạy lại an toàn, đồng thời **báo sai lệch** khi dữ liệu thực tế không đạt yêu cầu; hai điều này không mâu thuẫn.

## 12. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và cách xử lý |
| --- | --- | --- |
| Sửa `init.sql` nhưng database không thay đổi | Named volume đã chứa cluster, `/docker-entrypoint-initdb.d` không replay. | Xem volume/PGDATA và migration version; không xóa volume thật. |
| `up -d` thành công nhưng bảng seed trống | Seed file chỉ được mount ở `/tmp/seed.sql`, chưa được thực thi. | Chạy bước seed explicit và kiểm tra exit code. |
| Mỗi lần seed có thêm dòng cùng nội dung | Sinh ID mới, thiếu stable business key hoặc constraint. | Dùng key ổn định và `PRIMARY KEY`/`UNIQUE`. |
| `duplicate key value violates unique constraint` | Insert key đã tồn tại mà không có conflict policy; nguồn có duplicate. | Xem key, dùng `DO NOTHING`/UPSERT đúng ngữ nghĩa, dedup file nguồn. |
| Chạy seed hai lần, số dòng không tăng nhưng title cũng không đổi | `ON CONFLICT DO NOTHING` giữ row cũ. | Xác định field ownership; chỉ dùng UPSERT nếu muốn đồng bộ. |
| Dữ liệu do người dùng sửa bị mất | `DO UPDATE` overwrite field user-owned hoặc script dùng DELETE. | Tách seed-owned/user-owned, bỏ thao tác phá dữ liệu và khôi phục nếu cần. |
| Seed script chạy được một nửa | Thiếu transaction, fail không được truyền exit code hoặc nhiều job ghi đồng thời. | Dùng transaction/`ON_ERROR_STOP`, kiểm tra trạng thái trước khi retry. |
| Entry point init lỗi, container restart không chạy script còn lại | Cluster đã init một phần, data dir không rỗng. | Xem logs, backup/repair/migration; reset chỉ cho lab disposable. |
| `psql: relation does not exist` | Schema init không chạy trên volume cũ, chọn sai database hoặc migration chưa áp dụng. | `\dt`, kiểm tra DB/schema/version/context. |
| Foreign key violation | Thứ tự seed sai, parent row không tồn tại. | Nạp parent trước child và kiểm tra khóa tham chiếu. |
| `docker compose config --quiet` pass nhưng `up` lỗi mount | SQL/secret file source thiếu, quyền sai, đường dẫn host không hợp lệ. | Kiểm tra source files và Docker daemon/context. |
| `POSTGRES_PASSWORD_FILE` đúng nhưng `psql` client không xác thực | Client khác cơ chế server init; auth qua TCP/socket khác nhau. | Dùng credential provider/passfile được libpq hỗ trợ, không in mật khẩu. |
| Test CI pass lúc fail lúc | Dùng chung DB, fixture sót, nhiều seed jobs chạy song song. | Cô lập project/schema, rollback fixtures và điều phối job. |
| `down`/`up` thấy database trống | Đổi project name, Docker daemon hoặc volume name/mount target. | Xem `docker context show`, `docker volume ls`, project và source volume. |
| Mất toàn bộ dữ liệu sau `down -v` | Cờ `-v` xóa named volume của project. | Kiểm tra backup và restore; không tiếp tục lệnh dọn. |
| UPSERT làm trigger chạy liên tục | `DO UPDATE` cập nhật cả khi field giống nhau. | Dùng `WHERE ... IS DISTINCT FROM ...` khi đúng semantics. |
| File SQL có hai row trùng trong cùng batch UPSERT | Một statement ảnh hưởng một row đích nhiều lần. | Deduplicate staging/source trước merge. |
| Healthcheck healthy nhưng seed SQL lỗi | `pg_isready` không kiểm tra schema/dataset. | Chạy migration/seed, kiểm tra exit code và query dữ liệu. |

**Lưu ý an toàn:** không thử lệnh xóa dữ liệu hoặc `down -v` chỉ để “xem nó có chạy lại init script không” trên environment có dữ liệu cần giữ.

## 13. Checklist trước khi chạy seed ở môi trường bất kỳ

| Kiểm tra | Tiêu chí đạt |
| --- | --- |
| **Đúng đích?** | Docker context, Compose project, DB/schema và volume đã được xác minh. |
| **Đúng nguồn?** | Dataset có version/commit, không chứa password, PII hoặc dữ liệu production sao chép trái phép. |
| **Đúng schema?** | Migrations đã áp dụng, bảng/column/constraints tương thích. |
| **Đúng khóa?** | Có business key ổn định, unique/primary constraint ở DB. |
| **Đúng chính sách conflict?** | `DO NOTHING` hoặc UPSERT có owner và field rõ ràng. |
| **Có transaction?** | Bước seed nhỏ được gói transaction; failure trả non-zero. |
| **Có concurrency control?** | Không chạy nhiều seed versions xung đột; có owner/lock nếu cần. |
| **Có verify sau chạy?** | Đếm row, kiểm tra key, foreign key và nội dung mong đợi. |
| **Có backup?** | Dữ liệu quan trọng có backup nhất quán và cách rollback. |
| **Có cleanup an toàn?** | Không xóa named volume/row của môi trường khác. |
| **Có log an toàn?** | Báo version, thời gian, inserted/skipped/error; không in credential hay dữ liệu nhạy cảm. |

### 13.1. Một luồng triển khai rõ ràng

```text
Xác minh context/project/database
               |
               v
        DB đã healthy?
               |
               v
    Schema/migrations phù hợp?
               |
               v
    Chạy seed có transaction
               |
               v
      Kiểm tra key và counts
               |
        +------+------+
        |             |
       PASS          FAIL
        |             |
        v             v
   Chạy app/test   Dừng pipeline,
                   phân tích và khôi phục,
                   KHÔNG xóa volume tùy tiện
```

`docker compose config --quiet` chỉ kiểm tra **mô hình Compose**. Để nghiệm thu seed, cần kiểm tra **trạng thái dữ liệu trong DB** sau khi thực thi.

## 14. Bài tập tự đánh giá

### Câu 1 — File init thay đổi nhưng schema không đổi

Bạn sửa `init/01-schema.sql`, chạy `docker compose restart db`, nhưng một cột mới không xuất hiện.

**Đáp án:** Volume đã chứa cluster; official PostgreSQL image không chạy lại init scripts trên data directory đã khởi tạo. Dùng migration đúng version, không xóa volume cần giữ.

### Câu 2 — Thêm seed hai lần

Một file SQL chỉ có:

```sql
INSERT INTO products (sku, name, price_vnd)
VALUES ('DEMO-PEN-001', 'Bút', 12000);
```

Bảng có `PRIMARY KEY (sku)`. Lần hai sẽ ra sao?

**Đáp án:** Lần đầu insert thành công nếu bảng hợp lệ và key chưa có. Lần hai bị lỗi unique constraint, **không tạo duplicate**. Nếu muốn chạy lại không lỗi với key đã có, dùng `ON CONFLICT (sku) DO NOTHING` hoặc một UPSERT có chính sách rõ ràng.

### Câu 3 — Random UUID trong dataset

Script tạo UUID mới mỗi lần cho cùng một sản phẩm demo.

**Đáp án:** Unique theo UUID không ngăn duplicate logic vì mỗi lần UUID khác nhau. Cần business key ổn định hoặc UUID cố định, cùng unique constraint theo nghiệp vụ.

### Câu 4 — UPSERT ghi đè dữ liệu người dùng

Người dùng sửa giá một row demo. Seed tiếp tục chạy `DO UPDATE SET price_vnd = EXCLUDED.price_vnd`.

**Đáp án:** Giá có thể bị ghi đè bởi seed. Phải xác định field thuộc quyền seed hay người dùng, rồi chọn `DO NOTHING`/UPSERT hoặc migration phù hợp.

### Câu 5 — Hai CI jobs chạy đồng thời

Hai job đều `SELECT` thấy SKU chưa có, sau đó cùng `INSERT`.

**Đáp án:** Đây là race. Unique constraint của DB và `ON CONFLICT` bảo vệ dữ liệu không trùng; workflow nhiều bảng/version còn cần transaction và điều phối.

### Câu 6 — `down` khác `down -v` thế nào?

Bạn muốn dừng stack rồi chạy lại mà không mất database.

**Đáp án:** `docker compose down` mặc định giữ named volume; `down -v` có thể xóa named volumes của project và dữ liệu. Đảm bảo context/project/name không đổi giữa các lệnh.

### Câu 7 — `service_healthy` có nghĩa schema đã đúng không?

Seed job chờ PostgreSQL healthy nhưng câu SQL lỗi vì thiếu cột mới.

**Đáp án:** Không. Healthcheck chỉ kiểm tra DB theo lệnh như `pg_isready`, không phải xác nhận schema migration/seed version. Cần chạy migration trước seed và xác minh dữ liệu.

### Câu 8 — Init script lỗi giữa chừng

`/docker-entrypoint-initdb.d/01-schema.sql` tạo được bảng A rồi lỗi ở bảng B. Container restart và bỏ qua các script init.

**Đáp án:** Data directory có thể đã được khởi tạo nên entrypoint không replay script. Kiểm tra log/trạng thái, dùng migration/repair theo quy trình hoặc reset chỉ trên **lab disposable**, không xóa production volume.

### Câu 9 — Một file CSV có hai dòng cùng SKU

Một statement UPSERT lấy cả hai dòng, mỗi dòng có một mức giá khác nhau.

**Đáp án:** Cần resolve duplicate **trong nguồn** trước khi merge. PostgreSQL có thể báo cardinality violation khi `ON CONFLICT DO UPDATE` tác động cùng row đích hơn một lần trong một statement.

### Câu 10 — Fixtures chạy song song

Hai test suites cùng sửa một bản ghi seed chung, test sau thường fail do giá trị thay đổi.

**Đáp án:** Seed idempotent không tự làm test isolation. Dùng transaction rollback, fixture keys riêng hoặc database/schema riêng cho mỗi suite; cleanup có kiểm soát.

### Checklist hoàn thành bài

- Tôi phân biệt được init scripts, schema migrations, reference seed, demo seed và test fixtures.
- Tôi hiểu `/docker-entrypoint-initdb.d` chỉ chạy khi PostgreSQL data directory chưa được khởi tạo.
- Tôi không kỳ vọng `restart`/`up` sẽ replay SQL trong volume cũ.
- Tôi biết chọn khóa nghiệp vụ ổn định, unique constraint và `ON CONFLICT` để chống nạp trùng.
- Tôi hiểu sự khác biệt giữa `DO NOTHING` và `DO UPDATE` đối với dữ liệu người dùng.
- Tôi có thể dùng Compose với PostgreSQL 16, named volume, secret file và hai file SQL tách biệt.
- Tôi đã hiểu cách chạy seed lần một/lần hai và kiểm chứng count/keys không tăng.
- Tôi biết `down` mặc định giữ named volume còn `down -v` có thể xóa dữ liệu.
- Tôi biết cần transaction, exit code, versioning, backup và concurrency control.
- Tôi không dùng thao tác xóa database thật để “reset seed”.

## Tài liệu tham khảo

- [Docker Docs — PostgreSQL guide](https://docs.docker.com/guides/postgresql/) — cơ chế init scripts và dữ liệu bền vững.
- [PostgreSQL Docker Official Image](https://hub.docker.com/_/postgres) — `/docker-entrypoint-initdb.d`, data directory đã tồn tại, `POSTGRES_PASSWORD_FILE` và local socket authentication.
- [PostgreSQL 16 — INSERT / ON CONFLICT](https://www.postgresql.org/docs/16/sql-insert.html) — `DO NOTHING`, UPSERT và conflict constraint.
- [PostgreSQL 16 — Constraints](https://www.postgresql.org/docs/16/ddl-constraints.html) — unique, primary/foreign keys và CHECK.
- [PostgreSQL 16 — Transactions](https://www.postgresql.org/docs/16/tutorial-transactions.html) — `BEGIN`, `COMMIT` và `ROLLBACK`.
- [PostgreSQL 16 — psql](https://www.postgresql.org/docs/16/app-psql.html) — `-f`, `-v ON_ERROR_STOP` và exit code.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/) — named volume và vòng đời dữ liệu.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — `down` và `down -v`.
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/) — cung cấp password qua file thay vì nhúng trong YAML.
- [Docker Docs — Startup order](https://docs.docker.com/compose/how-tos/startup-order/) — `depends_on` và `service_healthy`.
