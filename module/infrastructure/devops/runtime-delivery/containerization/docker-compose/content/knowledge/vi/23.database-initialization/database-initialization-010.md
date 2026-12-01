# Cơ sở dữ liệu và khởi tạo

## Sao lưu trước thay đổi và kiểm chứng khả năng khôi phục

Một stack Docker Compose có thể khởi động PostgreSQL thành công, dữ liệu vẫn còn sau khi tạo lại container và healthcheck luôn báo **healthy**. Tuy nhiên, khi nhóm chuẩn bị chạy migration đổi schema, cập nhật hàng nghìn bản ghi hoặc nâng cấp phiên bản ứng dụng, các dấu hiệu đó **không chứng minh có thể quay về trạng thái trước thay đổi**.

Giả sử phiên bản mới thêm cột **status** vào bảng **orders**. Nếu migration sai, dữ liệu bị cập nhật nhầm hoặc ứng dụng mới không tương thích với schema, bạn cần biết rõ:

- **Bản sao dữ liệu trước thay đổi được tạo vào lúc nào?**
- **Nó được lưu ở đâu, có tách khỏi named volume đang bị thay đổi không?**
- **Artifact có thể được PostgreSQL đọc và phục hồi thành database dùng được không?**
- **Schema, số dòng và số liệu nghiệp vụ sau restore có khớp điểm khôi phục không?**
- **Nếu xảy ra sự cố, mất bao nhiêu dữ liệu và cần bao lâu để phục hồi?**

Bài thuộc chương **Cơ sở dữ liệu và khởi tạo** của module **DEVOPS_DOCKER_COMPOSE**. Module hướng đến dùng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường, healthcheck, dependency và secrets; xây dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, bảo vệ dữ liệu bền vững và xử lý sự cố. Ở đây, trọng tâm không chỉ là **tạo backup**, mà là **đặt một checkpoint được kiểm chứng trước thay đổi database**.

> **Nguyên tắc vận hành:** Trước một thay đổi có rủi ro đối với dữ liệu, phải xác định được điểm khôi phục, tạo backup nhất quán, giữ bản sao ở nơi thích hợp và **thử restore sang môi trường riêng**. Sự tồn tại của một file dump hoặc một named volume chưa đủ để chứng minh khôi phục được.

### 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **khởi tạo database lần đầu**, **migration trên database đã có dữ liệu** và **restore từ recovery point**.
2. Giải thích tại sao **docker compose restart/up/down** không tự chạy lại init scripts hoặc tạo backup.
3. Lập checklist **pre-change backup** trước migration, batch update hoặc nâng cấp image.
4. Tạo **PostgreSQL custom-format logical dump** bằng **pg_dump** từ container nguồn.
5. Đưa bản dump ra ngoài volume nguồn bằng **docker compose cp**, ghi thời gian, kích thước, checksum và vị trí lưu.
6. Dựng **restore_db** trên **named volume độc lập**, không mount script init có thể gây xung đột, và chạy **pg_restore** vào database rỗng.
7. Kiểm chứng dữ liệu **trước migration** bằng số dòng, tổng tiền, ràng buộc/schema và truy vấn qua tên service Compose.
8. Chạy migration có kiểm soát trên nguồn, xác minh kết quả rồi so sánh nó với recovery point đã restore.
9. Nhận biết giới hạn của **pg_dump**, vai trò của role/ACL, tệp upload, backup vật lý/WAL/PITR, RPO và RTO.
10. Phân tích phương án xử lý lỗi mà không vội **down -v**, **volume rm** hoặc restore đè lên database nguồn.

### 2. Ba hoạt động dễ bị nhầm lẫn

| Hoạt động | Khi nào xảy ra? | Mục tiêu | Không tự bảo đảm |
|---|---|---|---|
| **Initialization** | Lần đầu official PostgreSQL image tạo cluster trên thư mục dữ liệu rỗng | Tạo database, bảng, seed data ban đầu | Chạy lại sau mỗi lần start |
| **Migration** | Khi database đã có dữ liệu cần đổi cấu trúc hoặc chuyển dữ liệu | Đưa schema/data sang phiên bản mới | Có rollback đầy đủ nếu thất bại hoặc đã ghi sai |
| **Backup** | Trước/sau thay đổi theo lịch hoặc checkpoint | Lưu một trạng thái dữ liệu để có thể phục hồi | Artifact đã ra khỏi vùng lỗi hay restore thành công |
| **Restore** | Khi kiểm thử khôi phục hoặc sau sự cố | Tạo lại trạng thái từ backup phù hợp | Tự đáp ứng yêu cầu nghiệp vụ nếu còn thiếu role, file hoặc app version |
| **Recreate container** | Khi Compose tạo container mới từ image/config | Đổi tiến trình/container, giữ mount được khai báo | Quay dữ liệu trong named volume về trước migration |

**Quan trọng với PostgreSQL official image:** Các script **.sql/.sh** được đặt trong **/docker-entrypoint-initdb.d/** được xử lý **khi thư mục dữ liệu chưa được khởi tạo**. Nếu named volume đã chứa một PostgreSQL cluster, entrypoint **không chạy lại init scripts** chỉ vì container restart hoặc image rebuild. Vì vậy, thêm một file migration vào thư mục init rồi gọi **docker compose up -d** không phải một chiến lược migration đáng tin cho database đã có dữ liệu.

Ví dụ:

~~~text
Lần đầu:
  empty volume → initdb → tạo appdb → chạy 001_schema_seed.sql

Những lần sau:
  existing volume → PostgreSQL dùng lại cluster hiện có
                  → không tự chạy lại 001_schema_seed.sql

Khi cần đổi schema:
  xác định điểm khôi phục → pg_dump → restore drill
                          → migration rõ ràng → kiểm chứng sau thay đổi
~~~

### 3. Named volume bền vững nhưng không phải một bản sao trước thay đổi

Trong Compose, tệp cơ sở có thể khai báo:

~~~yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
~~~

Khi container **db** được recreate và mount lại cùng **db_data**, database thường vẫn chứa dữ liệu trước đó. Đây là **persistence qua vòng đời container**.

Nhưng nếu chạy:

~~~sql
UPDATE orders SET amount_cents = 1;
~~~

và commit một cập nhật sai, volume vẫn còn nguyên về mặt vật lý nhưng **nội dung nghiệp vụ đã bị thay đổi**. Recreate container không tự khôi phục các giá trị trước transaction đó.

Các sự cố volume không tự bảo vệ:

- Xóa nhầm bảng hoặc dữ liệu qua SQL.
- Migration sai điều kiện **WHERE**, làm thay đổi nhiều bản ghi.
- Database storage bị corruption hoặc host/ổ đĩa mất.
- Mã độc hoặc tài khoản có quyền xóa cả volume và dữ liệu backup cùng nơi.
- Nâng major version/extension không tương thích với dữ liệu cũ.
- Ứng dụng ghi dữ liệu theo schema mới trong khi muốn rollback về app version cũ.

**Không dùng docker compose down -v để “thử khởi tạo lại cho sạch”** trên database có dữ liệu cần giữ. Cờ **-v** có thể xóa named volumes thuộc project. Khi volume nguồn mất, Docker có thể tạo volume rỗng và chạy init scripts như một hệ thống mới; điều đó **không khôi phục dữ liệu cũ**.

### 4. Tại sao backup phải được thực hiện trước thay đổi?

Một recovery point sau khi migration sai đã commit có thể chứa **chính dữ liệu sai**. Vì vậy, thời điểm tạo backup là một thành phần quan trọng của kế hoạch thay đổi.

~~~mermaid
flowchart LR
    Old["DB nguồn<br/>schema v1, dữ liệu đúng"] --> Backup["Pre-change backup<br/>snapshot v1"]
    Backup --> Copy["Artifact lưu ngoài volume"]
    Copy --> Drill["Restore thử trên DB/volume riêng"]
    Drill --> Validate{"Kiểm chứng đạt?"}
    Validate -->|"Không"| Fix["Dừng thay đổi<br/>sửa phương án backup/restore"]
    Validate -->|"Có"| Change["Chạy migration v1 → v2"]
    Change --> Check{"Kiểm chứng sau migration?"}
    Check -->|"Đạt"| Continue["Cho phép release/traffic theo kế hoạch"]
    Check -->|"Lỗi"| Recover["Chọn rollback/restore/cutover<br/>theo RPO/RTO và giao dịch mới"]
~~~

Đây là thứ tự **giảm rủi ro**, không phải lời hứa sẽ không có mất dữ liệu. Sau khi backup được tạo, ứng dụng nguồn có thể tiếp tục nhận transaction. Nếu khôi phục toàn bộ dữ liệu về checkpoint cũ, những giao dịch mới hơn điểm đó **có thể không còn**. Cần thiết kế **RPO**, đóng băng ghi lúc cutover khi thích hợp, hoặc dùng backup vật lý kết hợp **WAL/PITR** để có điểm khôi phục gần sự cố hơn.

### 5. Checklist trước một thay đổi database có rủi ro

Trước khi chạy migration, cập nhật dữ liệu hàng loạt hoặc nâng image, ghi lại:

| Nhóm kiểm tra | Câu hỏi cần trả lời |
|---|---|
| **Phạm vi** | Database nào, schema nào, bảng nào, file upload nào chịu tác động? |
| **Phiên bản** | PostgreSQL major/minor, extension, image digest, phiên bản app và migration code nào? |
| **Dữ liệu gốc** | Những số liệu nghiệp vụ nào dùng làm bằng chứng đối chiếu (count, sum, mẫu bản ghi)? |
| **Điểm khôi phục** | Backup lúc nào, ai tạo, logical hay physical, khả năng PITR có cần thiết không? |
| **Artifact** | Tệp nằm ở đâu, kích thước/checksum, quyền truy cập và mã hóa thế nào? |
| **Failure domain** | Backup có tồn tại ngoài volume/host/tài khoản có thể cùng hỏng hay bị xóa không? |
| **Khôi phục** | Đã restore vào nơi tách biệt và chạy query/integration test chưa? |
| **Tương thích** | App version cũ có dùng được schema được restore không? Có cần khôi phục roles/secrets không? |
| **RPO** | Chấp nhận mất tối đa bao nhiêu transaction/dữ liệu khi khôi phục? |
| **RTO** | Mất tối đa bao lâu để khởi tạo DB mới, restore, verify và chuyển traffic? |
| **Quyết định go/no-go** | Ai xác nhận backup/restore test đạt trước khi được phép chạy migration? |
| **Phục hồi** | Khi lỗi, rollback DDL được không, cần restore snapshot, PITR hay tạo bản sửa tiến lên? |

**Không nên chỉ ghi “backup OK”** trong ticket thay đổi. Một biên bản có ích cần **backup ID, thời điểm UTC, checksum, phiên bản PostgreSQL, kết quả restore test và số liệu kiểm chứng**.

### 6. Chọn cơ chế backup nhất quán với PostgreSQL

Có nhiều cách sao lưu nhưng không hoán đổi tùy ý:

| Cách tiếp cận | Hợp với nhu cầu nào? | Giới hạn đáng nhớ |
|---|---|---|
| **pg_dump -F c** | Snapshot logic của **một database**, phục hồi bằng **pg_restore**, hữu ích trước migration nhỏ/vừa | Không bao gồm toàn bộ cluster globals và không cung cấp PITR một mình |
| **pg_dumpall** | Sao lưu logic ở phạm vi rộng hơn, kể cả globals tùy cách dùng | Khả năng restore/hiệu năng và kích thước cần đánh giá; không thay PITR |
| **pg_dumpall --globals-only** | Roles và một số đối tượng toàn cluster | Phải kết hợp với database backup nếu ứng dụng cần các đối tượng đó |
| **Physical base backup + WAL archive** | Recovery của PostgreSQL cluster và **point-in-time recovery (PITR)** theo chiến lược | Phức tạp hơn; cần giám sát WAL, retention, version và thử phục hồi |
| **Snapshot storage có phối hợp** | Hệ thống hỗ trợ snapshot nhất quán và quy trình cho database | Snapshot tệp live không phối hợp có thể không nhất quán |
| **cp/tar trực tiếp PGDATA khi database đang ghi** | **Không** nên coi như backup database đúng quy trình | Files và WAL có thể ở trạng thái không nhất quán |

**pg_dump** tạo snapshot logic nhất quán trong phạm vi database được dump khi database đang chạy. Nó không cần dừng toàn bộ PostgreSQL để lấy bản logic. Nhưng với ứng dụng có **file upload nằm ở một volume khác**, một dump database có thể chưa đủ để tạo trạng thái toàn hệ thống nhất quán. Khi có nhiều database, nhiều service hoặc object storage, phải lập inventory và tổ chức checkpoint xuyên thành phần.

Bài lab dùng **pg_dump custom format** nhằm minh họa checkpoint trước migration và restore thực tế. Đây là một phương án học tập có phạm vi rõ ràng, **không đại diện cho một thiết kế backup production hoàn chỉnh**.

### 7. Lab: PostgreSQL init → backup → restore drill → migration

Ta xây dựng stack có **ba service** theo Compose:

- **db:** PostgreSQL 16 Alpine, dữ liệu nguồn ở named volume **source_data**, nhận script khởi tạo lần đầu qua **/docker-entrypoint-initdb.d** và file migration qua **/migrations**.
- **inspector:** image PostgreSQL client, kết nối tới service bằng tên DNS Docker để chạy các query kiểm chứng mà không publish cổng PostgreSQL ra host.
- **restore_db:** PostgreSQL độc lập, thuộc profile **restore** nên không được tạo ở lần **up mặc định**, dùng named volume **restored_data**. **Không mount script seed init** vào restore_db, để database đích rỗng và phù hợp với pg_restore.

Các service dùng một tệp secret local cho mật khẩu **chỉ trong lab**. Named volumes tách biệt để khi thử restore không ghi lên dữ liệu nguồn.

#### 7.1. Điều kiện và giới hạn an toàn

Cần Docker Engine hoạt động, Docker Compose plugin v2, terminal, editor và Internet lần đầu để pull **postgres:16-alpine**. Bài tập chạy trong **project thử nghiệm mới**, không dùng dữ liệu production và **không chạy lệnh reset volume** trên project khác.

Cấu trúc thư mục:

~~~text
db-prechange-lab/
├── compose.yaml
├── .gitignore
├── secrets/
│   └── db_password.txt
├── db/
│   ├── init/
│   │   └── 001_schema_seed.sql
│   └── migrations/
│       └── 002_add_status.sql
└── backups/
    └── (ban đầu rỗng)
~~~

Bạn cần tạo trước các thư mục **secrets**, **db/init**, **db/migrations** và **backups** cùng các tệp tương ứng. **Tất cả lệnh docker compose bên dưới chạy từ thư mục db-prechange-lab**.

Nội dung **secrets/db_password.txt**:

~~~text
lab-only-unsafe-password
~~~

Đây là mật khẩu **minh họa**, không được tái sử dụng cho dữ liệu thật. Tệp secret nguồn vẫn tồn tại trên filesystem host; cần giới hạn quyền đọc, không commit vào Git, không đưa vào log. Với production hãy dùng secret manager, mã hóa, rotation và quyền truy cập theo chính sách tổ chức.

Nội dung **.gitignore**:

~~~gitignore
secrets/
backups/
~~~

Cần hiểu: **.gitignore chỉ hạn chế Git theo dõi tệp chưa được theo dõi**, không xóa lịch sử commit có secret trước đó và không phải lớp bảo mật filesystem. Backup database có thể chứa PII/tài chính nên cần bảo vệ như dữ liệu nguồn.

#### 7.2. Script khởi tạo lần đầu

Tạo **db/init/001_schema_seed.sql**:

~~~sql
-- Chỉ chạy tự động khi PostgreSQL official image khởi tạo PGDATA rỗng.
CREATE TABLE customers (
    id integer PRIMARY KEY,
    email text NOT NULL UNIQUE,
    customer_name text NOT NULL
);

CREATE TABLE orders (
    id integer PRIMARY KEY,
    customer_id integer NOT NULL REFERENCES customers(id),
    amount_cents integer NOT NULL CHECK (amount_cents > 0),
    created_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO customers (id, email, customer_name)
VALUES
    (1, 'alpha@example.test', 'Alpha'),
    (2, 'beta@example.test', 'Beta'),
    (3, 'gamma@example.test', 'Gamma');

INSERT INTO orders (id, customer_id, amount_cents)
VALUES
    (101, 1, 2500),
    (102, 2, 3000),
    (103, 3, 1500);
~~~

Tổng số tiền trong ba đơn hàng theo đơn vị cent là:

~~~text
2500 + 3000 + 1500 = 7000
~~~

Đó là **bằng chứng nghiệp vụ mẫu** để kiểm chứng backup/restore. Các email trong tệp seed đều thuộc miền ví dụ **example.test**, không chứa khách hàng thật.

Tại thời điểm này, bảng **orders chưa có cột status**. Bản dump tạo trước migration sẽ ghi schema đó.

**Đừng đặt script migration vào db/init rồi mong nó tự chạy lại sau docker compose restart.** Init scripts chỉ phục vụ khởi tạo cluster lần đầu. Migration của database đã có dữ liệu cần một bước áp dụng được kiểm soát.

#### 7.3. Script migration mô phỏng một thay đổi

Tạo **db/migrations/002_add_status.sql**:

~~~sql
-- Ví dụ một migration chạy một lần trên database đã có dữ liệu.
BEGIN;

ALTER TABLE orders
ADD COLUMN status text NOT NULL DEFAULT 'new'
CHECK (status IN ('new', 'shipped', 'cancelled'));

UPDATE orders
SET status = 'shipped'
WHERE id = 101;

COMMIT;
~~~

Đây là migration minh họa:

- Bổ sung cột **status** bắt buộc và giá trị mặc định cho đơn hàng cũ.
- Thêm ràng buộc kiểm soát các giá trị status hợp lệ.
- Cập nhật đơn hàng **101** thành **shipped**.
- Gói thao tác trong một transaction vì các câu lệnh cụ thể này phù hợp với transactional DDL của PostgreSQL.

**Không phải mọi migration đều có thể rollback đơn giản**: một số thao tác không được chạy trong transaction, bước đổi kiểu dữ liệu có thể khóa bảng lâu, một số migration ứng dụng còn có side effects bên ngoài database. Sử dụng migration tooling của dự án, review SQL và kế hoạch triển khai phù hợp trước khi thay đổi dữ liệu thật.

#### 7.4. Tạo compose.yaml đầy đủ

~~~yaml
name: db-prechange-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - source_data:/var/lib/postgresql/data
      - ./db/init:/docker-entrypoint-initdb.d:ro
      - ./db/migrations:/migrations:ro
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s

  inspector:
    image: postgres:16-alpine
    command: ["sh", "-c", "sleep 86400"]
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy

  restore_db:
    image: postgres:16-alpine
    profiles:
      - restore
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - restored_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s

secrets:
  db_password:
    file: ./secrets/db_password.txt

volumes:
  source_data:
  restored_data:
~~~

**Những quyết định kỹ thuật quan trọng:**

1. **source_data** và **restored_data** là **hai named volumes khác nhau**. Bản restore không được phép mount **source_data**.
2. **db** có bind mount **db/init** vào **/docker-entrypoint-initdb.d**; **restore_db không có mount đó**. Do đó, khi restore_db mới tạo cluster và appdb rỗng, nó không tự tạo bảng customers/orders trước pg_restore.
3. **db/migrations** được mount read-only vào **db** để có thể chạy file SQL rõ ràng sau bước backup.
4. **restore_db** mang profile **restore**, nên **docker compose up -d** mặc định không bật service này. Khi khôi phục thử, dùng **--profile restore** và nhắm đúng service.
5. **inspector** dùng cùng network mặc định nên truy cập database qua service name **db** hoặc **restore_db** khi được bật; không publish 5432 ra host.
6. **pg_isready** cho biết PostgreSQL đang chấp nhận kết nối ở mức probe, **không chứng minh schema đã đúng, user app có quyền nghiệp vụ hoặc backup đã tồn tại**.
7. **POSTGRES_USER**, **POSTGRES_DB** và mật khẩu khởi tạo áp dụng khi image init cluster rỗng; đổi giá trị chúng sau đó không tự sửa role/database của volume đã có dữ liệu.
8. User **app** được official entrypoint tạo với quyền cao trong lab để giảm phức tạp. Production nên dùng role ứng dụng ít quyền hơn, tách account migration/backup và quản lý credential theo chính sách.

### 8. Bước 1 — Khởi tạo database nguồn

Kiểm tra cấu hình trước khi tạo container:

~~~bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --profiles
~~~

**config --services** cho biết các service trong model theo ngữ cảnh CLI; **config --profiles** giúp nhận diện profile **restore** trong cấu hình. Cả hai đều **không phải bằng chứng rằng container đang chạy**.

Khởi động service mặc định:

~~~bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=80 db
~~~

Compose sẽ khởi tạo **db**, chờ healthcheck sẵn sàng rồi tạo **inspector** theo **depends_on**. **restore_db không được tạo** trong project sạch vì có profile restore mà bạn chưa bật.

Trong lần đầu, PostgreSQL init cluster ở **source_data**, tạo appdb theo biến môi trường và xử lý script **001_schema_seed.sql**. Tệp script ở host được mount read-only, không nằm trong volume dữ liệu; script chỉ dùng trong quy trình init do entrypoint điều khiển.

Kiểm tra bằng inspector qua DNS service **db**:

~~~bash
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d appdb -Atc "SELECT COUNT(*) FROM customers;"'
~~~

Kỳ vọng:

~~~text
3
~~~

Kiểm tra bảng orders:

~~~bash
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d appdb -Atc "SELECT COUNT(*), SUM(amount_cents) FROM orders;"'
~~~

Kỳ vọng:

~~~text
3|7000
~~~

Kiểm tra schema chưa có cột status:

~~~bash
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d appdb -Atc "SELECT column_name FROM information_schema.columns WHERE table_schema = '"'public'"' AND table_name = '"'orders'"' AND column_name = '"'status'"';"'
~~~

Kỳ vọng lệnh cuối **không in dòng nào**, vì cột **status** chưa tồn tại. Kết quả trống ở phép kiểm tra này **chỉ hợp lệ khi các phép query customers/orders phía trên đã thành công**, tránh nhầm lỗi kết nối với schema trống.

> Nếu script init không chạy như mong đợi, kiểm tra **docker compose logs db** và xác minh bạn đang dùng một volume nguồn mới. **Không xóa volume để sửa nhanh** nếu volume chứa dữ liệu có giá trị.

### 9. Bước 2 — Lập bằng chứng baseline và thời điểm thay đổi

Trước khi chạy migration, ghi nhận ba thông tin:

- **Định danh nguồn:** project **db-prechange-lab**, service **db**, database **appdb**, PostgreSQL image **postgres:16-alpine**.
- **Dữ liệu baseline:** customers=3, orders=3, total amount_cents=7000, orders.status **chưa tồn tại**.
- **Thời gian backup:** thời điểm UTC đo thực tế, không đặt một mốc giả cố định.

Ví dụ đo thời gian trên Linux/macOS:

~~~bash
date -u +"%Y-%m-%dT%H:%M:%SZ"
~~~

Ví dụ trên PowerShell:

~~~powershell
[DateTime]::UtcNow.ToString("o")
~~~

**Ranh giới quan trọng:** Trong lab không có ứng dụng khác ghi dữ liệu vào PostgreSQL. Trong hệ thống thực, **snapshot của pg_dump được tạo tại một thời điểm**, và transaction có thể tiếp tục đến sau snapshot. Đừng gắn nhãn “backup ngay trước migration” nếu thực tế có thời gian dài/hoạt động ghi quan trọng giữa hai thao tác mà RPO chưa cho phép.

### 10. Bước 3 — Tạo backup trước migration bằng pg_dump

Tạo **custom-format dump** của database **appdb**. Để tránh phụ thuộc việc shell host xử lý dữ liệu nhị phân, ta ghi tệp tạm **trong db container**, rồi dùng **docker compose cp** chuyển nó ra ngoài:

~~~bash
docker compose exec -T db sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" pg_dump -h 127.0.0.1 -U app -d appdb -F c -f /tmp/appdb-before-change.dump'
~~~

Ý nghĩa:

| Tham số | Giải thích |
|---|---|
| **-h 127.0.0.1** | Kết nối PostgreSQL trong chính db container |
| **-U app -d appdb** | Dùng role và database cần sao lưu |
| **-F c** | PostgreSQL **custom archive** để dùng cùng **pg_restore** |
| **-f /tmp/appdb-before-change.dump** | Tạo tệp archive tạm; **chưa có bản sao độc lập** |

**Exit code 0 của pg_dump** là tín hiệu công cụ hoàn thành, nhưng chưa chứng minh artifact đã được sao chép ra khỏi container, đưa tới nơi bảo vệ phù hợp hoặc phục hồi được.

Xem mục lục archive bằng công cụ PostgreSQL:

~~~bash
docker compose exec -T db pg_restore --list /tmp/appdb-before-change.dump
~~~

Đầu ra dự kiến có các đối tượng tương ứng **customers**, **orders**, sequence/constraint/index nếu có. **--list** không phải restore test: nó chỉ cho biết pg_restore đọc được danh mục archive.

Sao chép dump từ container ra thư mục backups đã tạo sẵn:

~~~bash
docker compose cp db:/tmp/appdb-before-change.dump ./backups/appdb-before-change.dump
~~~

**Vì sao không redirect nhị phân tùy tiện?** Trên một số shell/platform, đặc biệt các môi trường text redirection có chuyển mã, redirect output nhị phân có nguy cơ làm thay đổi bytes. Lưu tệp trong container rồi dùng **compose cp** tránh phụ thuộc đường đi text của terminal. Vẫn phải kiểm tra kích thước/checksum và restore.

Trong lab, **./backups/appdb-before-change.dump** nằm ngoài named volume nguồn. Nhưng nếu thư mục project và Docker data-root cùng một host/ổ đĩa, nó vẫn thuộc **cùng failure domain** với database trước sự cố mất host. Đối với production, phải sao chép artifact sang storage độc lập, bảo vệ quyền/mã hóa và retention.

### 11. Bước 4 — Ghi metadata, checksum và vị trí backup

Sau khi copy, ghi ít nhất các thông tin này:

| Metadata | Giá trị của bài lab | Điều cần kiểm chứng |
|---|---|---|
| Database nguồn | **db / appdb** | Không dump nhầm một database rỗng |
| Version | PostgreSQL 16 Alpine và phiên bản thực tế | Khả năng tương thích công cụ restore |
| Archive | **appdb-before-change.dump** | Có file và kích thước khác 0 |
| Format | PostgreSQL custom | **pg_restore --list** đọc được |
| Snapshot | Trước **002_add_status.sql** | Trong dump chưa có cột status |
| Baseline | **3 customers, 3 orders, 7000 cents** | Đối chiếu sau restore |
| Timestamp UTC | Giá trị ghi từ hệ thống | Xác định điểm khôi phục/RPO |
| SHA-256 | Checksum đo thực tế | Phát hiện thay đổi artifact sau khi chuyển |
| Storage | Local lab, hoặc backup repository độc lập trong production | Có lấy lại được khi host nguồn mất không? |
| Restore drill | Target, ngày giờ, kết quả schema và dữ liệu | Bằng chứng backup có thể khôi phục trong phạm vi kiểm thử |

Trên Linux:

~~~bash
sha256sum ./backups/appdb-before-change.dump
~~~

Trên macOS:

~~~bash
shasum -a 256 ./backups/appdb-before-change.dump
~~~

Trên PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 .\backups\appdb-before-change.dump
~~~

**Checksum khớp** xác nhận bytes đúng theo giá trị đã ghi, **không chứng minh nội dung SQL đã đủ hoặc restore được**. Sau khi đưa artifact tới storage độc lập, hãy đo lại checksum ở nơi nhận và kiểm tra điều kiện truy cập/giải mã.

**Không in nội dung dump ra terminal**. Backup có thể chứa email, token, thông tin khách hàng và dữ liệu nhạy cảm ngay cả khi tên tệp trông vô hại. Không commit **backups/** hoặc **secrets/** vào Git.

Sau khi xác nhận file backup đã copy ra ngoài container, có thể dọn file tạm trong **container nguồn**:

~~~bash
docker compose exec -T db rm -f /tmp/appdb-before-change.dump
~~~

Lệnh này **chỉ xóa tệp tạm nằm ở /tmp bên trong container db**, không xóa tệp **./backups/appdb-before-change.dump** trên host. Không dùng một lệnh cleanup có phạm vi lớn hơn khi chưa hiểu đường dẫn.

### 12. Bước 5 — Khởi động restore_db trên volume riêng

**Chưa chạy migration v2.** Trước tiên, thử rằng bản dump có thể restore vào một database độc lập.

Khởi động riêng service kiểm thử thuộc profile **restore**:

~~~bash
docker compose --profile restore up -d restore_db
docker compose --profile restore ps -a
docker volume ls
~~~

Kiểm tra volume của nguồn và đích; chúng thường có tên theo project:

~~~text
db-prechange-lab_source_data
db-prechange-lab_restored_data
~~~

Tên thực tế phụ thuộc project name/volume naming; **không dùng tên dự đoán để xóa volume**. Với lab này, **source_data** được mount ở **db**, còn **restored_data** ở **restore_db**. Hai service cùng Docker network mặc định nhưng **không dùng chung PGDATA**.

~~~mermaid
flowchart TD
    Source["db / appdb<br/>named volume source_data<br/>schema v1"] --> Dump["pg_dump custom archive"]
    Dump --> File["./backups/appdb-before-change.dump<br/>bản sao ngoài volume nguồn"]
    File --> Target["restore_db / appdb<br/>named volume restored_data<br/>khởi tạo DB rỗng"]
    Target --> Verify["pg_restore + query customers/orders<br/>schema v1, 3/3/7000"]
    Source --> Migration["Migration 002<br/>schema v2"]
    Verify -. "Điểm khôi phục độc lập" .-> Migration
~~~

**Lưu ý:** Hai volume khác nhau trên **cùng Docker host** đủ để minh họa **isolation khi restore test** và tránh ghi đè dữ liệu nguồn, **chưa đủ để chống mất toàn bộ host**. Production cần thêm off-host backup và kế hoạch phục hồi trên hạ tầng khác.

**Điều kiện cực kỳ quan trọng:** **restored_data phải rỗng/chưa từng init trước lần thử này**. Nếu bạn đã chạy lab trước đó, restore_db có thể đang chứa schema/data từ lần restore cũ. **Đừng chạy pg_restore chồng lên DB có dữ liệu rồi cố tiếp tục qua lỗi**. Hãy dùng môi trường lab mới hoặc có quy trình reset **chỉ riêng volume đích** được xác minh. Không dùng **docker compose down -v** vì lệnh này có thể xóa cả **source_data**.

### 13. Bước 6 — Copy artifact và thực sự chạy pg_restore

Khi restore_db đã khởi tạo một PostgreSQL cluster với database **appdb rỗng**, copy artifact từ host vào **container restore_db**:

~~~bash
docker compose --profile restore cp ./backups/appdb-before-change.dump restore_db:/tmp/prechange.dump
~~~

Đọc metadata archive từ chính container đích:

~~~bash
docker compose --profile restore exec -T restore_db pg_restore --list /tmp/prechange.dump
~~~

Lệnh này nên liệt kê đối tượng trong dump. Nhưng bước quan trọng nhất vẫn là **phục hồi thực sự**:

~~~bash
docker compose --profile restore exec -T restore_db sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" pg_restore -h 127.0.0.1 -U app -d appdb --no-owner --no-acl --exit-on-error --single-transaction /tmp/prechange.dump'
~~~

Các tham số bổ sung:

- **--no-owner:** không cố đổi ownership theo nguồn; phù hợp với lab khi role **app** ở đích sẽ là owner của các object được restore.
- **--no-acl:** không phục hồi câu lệnh GRANT/REVOKE; phù hợp với lab đơn giản, **không phải bản sao đầy đủ quyền production**.
- **--exit-on-error:** dừng khi có SQL error thay vì tiếp tục với trạng thái restore không chắc chắn.
- **--single-transaction:** gom thao tác restore của lab vào một transaction; khi lỗi trong phạm vi được hỗ trợ, tránh để lại một phần schema. Với archive lớn hoặc các đối tượng/chiến lược restore phức tạp, cần chọn phương án phù hợp và đo thời gian/lock.

**Tại sao không mount db/init vào restore_db?** Nếu restore_db tự chạy **001_schema_seed.sql**, appdb đích đã có bảng customers/orders. Pg_restore sẽ đụng lỗi **relation already exists** hoặc duplicate data. Một restore drill nên dùng database đích mới/rỗng, không chạy song song một script init tạo lại chính schema mà dump cần phục hồi.

**Tại sao không restore đè vào db?** Bài tập phải bảo toàn dữ liệu nguồn để đối chiếu và tránh thao tác phá hủy. Trong production, restore sang hệ thống cô lập cho phép kiểm tra trước khi lên kế hoạch chuyển traffic, thay vì mất cả source lẫn rollback option.

### 14. Bước 7 — Kiểm chứng dữ liệu và schema ở database khôi phục

Thực hiện truy vấn từ **inspector** qua service name **restore_db**, thay vì chỉ truy cập PostgreSQL local socket trong restore container:

~~~bash
docker compose --profile restore exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h restore_db -U app -d appdb -Atc "SELECT COUNT(*) FROM customers;"'
~~~

Kỳ vọng:

~~~text
3
~~~

Kiểm tra orders:

~~~bash
docker compose --profile restore exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h restore_db -U app -d appdb -Atc "SELECT COUNT(*), SUM(amount_cents) FROM orders;"'
~~~

Kỳ vọng:

~~~text
3|7000
~~~

Kiểm tra sample records:

~~~bash
docker compose --profile restore exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h restore_db -U app -d appdb -Atc "SELECT id, customer_id, amount_cents FROM orders ORDER BY id;"'
~~~

Kỳ vọng:

~~~text
101|1|2500
102|2|3000
103|3|1500
~~~

Kiểm tra **schema vẫn là v1**:

~~~bash
docker compose --profile restore exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h restore_db -U app -d appdb -Atc "SELECT column_name FROM information_schema.columns WHERE table_schema = '"'public'"' AND table_name = '"'orders'"' AND column_name = '"'status'"';"'
~~~

Kỳ vọng không có dòng **status** nào, vì dump được tạo **trước migration**.

**Đây mới là bằng chứng có ý nghĩa của restore:** một instance PostgreSQL mới có thể nhận schema/data từ file dump; client khác trong network đọc được database; các con số nghiệp vụ khớp baseline.

Một file có kích thước lớn hơn 0 hoặc **pg_restore --list** thành công **không thay thế** các bước restore và query này.

### 15. Bước 8 — Chỉ sau restore drill mới chạy migration trên nguồn

Khi đã ghi nhận backup artifact, checksum, thời điểm và restore test PASS, mới thực hiện migration mô phỏng **trên source db**:

~~~bash
docker compose exec -T db sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h 127.0.0.1 -U app -d appdb -v ON_ERROR_STOP=1 -f /migrations/002_add_status.sql'
~~~

Giải thích các phần:

- **-h 127.0.0.1:** truy cập PostgreSQL chạy trong container nguồn.
- **-U app -d appdb:** xác định role và database.
- **-v ON_ERROR_STOP=1:** yêu cầu psql dừng và trả lỗi khi gặp lỗi SQL.
- **-f /migrations/002_add_status.sql:** dùng file migration đã mount read-only, không phải script init.
- Bên trong SQL có **BEGIN/COMMIT** nhằm giữ nhóm DDL/DML của migration minh họa trong một transaction.

Khi migration thành công, kiểm tra cột mới từ inspector:

~~~bash
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d appdb -Atc "SELECT id, status FROM orders ORDER BY id;"'
~~~

Kỳ vọng:

~~~text
101|shipped
102|new
103|new
~~~

Kiểm tra tổng tiền **không đổi**:

~~~bash
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d appdb -Atc "SELECT COUNT(*), SUM(amount_cents) FROM orders;"'
~~~

Kỳ vọng:

~~~text
3|7000
~~~

**Quan sát khác biệt:** Source hiện có schema **v2**, còn restore_db vẫn có schema **v1** từ backup. Đây là trạng thái mong muốn để chứng minh backup thực sự lưu **điểm trước thay đổi**, không phải chỉ copy dữ liệu sau migration.

**Không chạy lại migration này một cách máy móc.** Script **ALTER TABLE ... ADD COLUMN status** không idempotent nếu cột đã tồn tại; chạy lại có thể báo duplicate column. Production nên dùng công cụ migration lưu phiên bản đã áp dụng, có lock/ordering và chiến lược rollback/forward rõ ràng.

### 16. Bước 9 — So sánh điểm khôi phục và trạng thái đã thay đổi

Dùng hai câu hỏi khác nhau:

**Source db hiện ở phiên bản nào?**

~~~bash
docker compose exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h db -U app -d appdb -Atc "SELECT column_name FROM information_schema.columns WHERE table_schema = '"'public'"' AND table_name = '"'orders'"' AND column_name = '"'status'"';"'
~~~

Kỳ vọng:

~~~text
status
~~~

**Restore_db hiện ở phiên bản nào?**

~~~bash
docker compose --profile restore exec -T inspector sh -c 'PGPASSWORD="$(cat /run/secrets/db_password)" psql -h restore_db -U app -d appdb -Atc "SELECT column_name FROM information_schema.columns WHERE table_schema = '"'public'"' AND table_name = '"'orders'"' AND column_name = '"'status'"';"'
~~~

Kỳ vọng **không có dòng status**, dù cả hai database đều có **3 orders và tổng 7000 cents**.

| Bằng chứng | **db / source_data** sau migration | **restore_db / restored_data** từ backup |
|---|---|---|
| Customers | 3 | 3 |
| Orders | 3 | 3 |
| Total amount_cents | 7000 | 7000 |
| Cột orders.status | **Có** | **Không** |
| Order 101 status | **shipped** | Không áp dụng ở schema v1 |
| Nguồn hình thành | Init v1 rồi migration v2 | Dump v1 được khôi phục vào DB rỗng |

Thí nghiệm này chứng minh trong phạm vi lab:

1. Đã có **bản sao logic trước thay đổi**.
2. Tệp dump có thể **khôi phục schema và dữ liệu baseline**.
3. Migration đã được áp dụng **chỉ lên nguồn**.
4. Database restore **không tự nhận migration** khi nguồn thay đổi.
5. Dữ liệu gốc sau migration vẫn có thể đối chiếu với bản trước thay đổi.

**Nó chưa chứng minh** backup off-host, đáp ứng RPO/RTO production hay khôi phục toàn bộ ứng dụng có uploads/secrets/roles phức tạp. Những phần đó cần thiết kế và diễn tập riêng.

### 17. Nếu migration thật bị lỗi thì làm gì?

Giả sử một migration đã chạy sai trong một hệ thống thật. **Không bắt đầu bằng restore đè lên database nguồn khi ứng dụng còn ghi**. Hãy phân loại lỗi và lựa chọn:

~~~mermaid
flowchart TD
    Fail["Migration / release gặp lỗi"] --> Freeze["Ổn định hệ thống, ghi nhận thời điểm và dữ liệu"]
    Freeze --> Check{"Thay đổi đã commit hay rollback được?"}
    Check -->|"Chưa commit / transaction rollback"| Verify["Kiểm chứng schema/data nguồn<br/>sửa migration và thử lại"]
    Check -->|"Đã commit / dữ liệu sai"| Options{"Cần lựa chọn khôi phục"}
    Options --> Forward["Fix-forward có kiểm soát<br/>giữ transaction mới"]
    Options --> Restore["Restore checkpoint v1<br/>có nguy cơ mất ghi mới"]
    Options --> PITR["PITR / WAL nếu có<br/>chọn thời điểm hợp lý"]
    Forward --> Validate["Kiểm chứng nghiệp vụ, app, quyền, dữ liệu"]
    Restore --> Validate
    PITR --> Validate
    Verify --> Validate
~~~

Những điểm phải đánh giá:

- **Migration đã commit chưa?** Với một transaction DDL/DML bị lỗi và rollback hoàn toàn, có thể không cần restore dữ liệu.
- **Ứng dụng đã ghi transaction mới sau backup chưa?** Phục hồi nguyên checkpoint cũ có thể làm mất chúng.
- **Schema của bản backup tương thích phiên bản ứng dụng đang chạy không?** Khôi phục v1 nhưng vẫn để app v2 ghi dữ liệu có thể khiến lỗi tiếp tục.
- **Có PITR không?** Nếu đã cấu hình physical backup + WAL archiving đúng, có thể khôi phục đến thời điểm chính xác hơn một logical dump định kỳ.
- **Có file upload hoặc đối tượng ngoài database không?** Phải xét sự nhất quán giữa bảng dữ liệu và file/object tương ứng.
- **Quy trình cutover được phê duyệt chưa?** Phải kiểm soát writer, connection, secrets, DNS/endpoint, traffic và rollback plan.

Đối với database production lớn, **restore thường là một quy trình vận hành nhiều bước**, không phải một lệnh pg_restore duy nhất. Việc thực hành vào service restore_db độc lập giúp xác minh artifact và thao tác kỹ thuật **trước khi có sự cố thật**.

### 18. Tại sao rollback migration không giống restore database?

Ba lựa chọn có mục đích khác nhau:

| Cách khắc phục | Tác dụng | Điều cần lưu ý |
|---|---|---|
| **Transaction rollback** | Hủy các thay đổi chưa commit trong transaction đang có lỗi | Chỉ hữu ích nếu thay đổi thuộc transaction rollback được |
| **Migration down / fix-forward** | Chỉnh schema hoặc dữ liệu bằng SQL mới | Không luôn hoàn tác đủ dữ liệu đã bị mất/biến đổi |
| **Restore từ backup** | Xây dựng lại trạng thái từ một recovery point | Có thể mất giao dịch sau checkpoint, cần cutover và app/schema tương thích |
| **PITR** | Khôi phục PostgreSQL tới một thời điểm/LSN theo khả năng WAL | Cần cấu hình physical backup/WAL **trước sự cố**, không thể bật sau để tạo lại lịch sử đã mất |

Ví dụ, một migration **DROP COLUMN** đã commit có thể không phục hồi được dữ liệu cột cũ chỉ bằng câu lệnh **ADD COLUMN** ngược lại. Một migration đã nhân đôi số tiền có thể không sửa đúng bằng phép chia hai nếu đã phát sinh ghi mới/xử lý khác trong khi đó. **Backup trước thay đổi** bảo lưu một checkpoint để kiểm chứng/khôi phục khi cách sửa tiến lên không an toàn.

**Một restore thành công kỹ thuật vẫn cần bước xác thực nghiệp vụ.** Ở lab, chúng ta dùng count/sum/schema/sample rows. Trong hệ thống thật, nên kiểm tra khóa ngoại, dữ liệu khách hàng đại diện, số dư/đơn hàng, quyền của role và integration tests sau restore.

### 19. RPO, RTO và giới hạn của backup trước thay đổi

**RPO (Recovery Point Objective)** là độ mất dữ liệu tối đa chấp nhận được so với thời điểm sự cố. **RTO (Recovery Time Objective)** là thời gian mục tiêu để hệ thống hoạt động trở lại.

Ví dụ tình huống:

| Điều kiện | Ảnh hưởng đến kế hoạch |
|---|---|
| Backup một lần trước migration | Có điểm khôi phục rõ cho dữ liệu **trước migration** |
| Có ghi liên tục sau khi backup | Rủi ro mất dữ liệu sau snapshot nếu restore nguyên dump |
| RPO 15 phút | Một logical dump duy nhất trước thay đổi dài nhiều giờ có thể không đủ |
| RTO 1 giờ nhưng restore thực tế 4 giờ | Kế hoạch không đạt RTO dù artifact hợp lệ |
| PostgreSQL rất lớn | Logical dump/restore có thể quá chậm; đánh giá physical backup/PITR |
| Cần rollback ứng dụng | Phải lưu image/app config tương thích schema tại recovery point |
| Nhiều services cùng ghi | Cần nhất quán xuyên database, upload, queue và bên ngoài |

**Không đo RTO chỉ bằng thời gian pg_restore.** Tính cả cấp host/storage, tải backup, giải mã, restore role/global objects, migration khi cần, kiểm tra dữ liệu, start application, switch traffic và xác nhận hệ thống sau cutover.

Với yêu cầu mất dữ liệu rất thấp, có thể cần **WAL archiving/PITR**, replication, quiesce/writer fencing hoặc phương án ứng dụng phù hợp. Replication không tự thay backup: **DELETE** sai có thể lan tới replica. Một physical snapshot trên cùng host cũng chưa chống được mất host.

### 20. Backup cần độc lập tới mức nào?

Bài lab có ba nơi:

~~~text
PostgreSQL db container
    └─ source_data (named volume chứa dữ liệu nguồn)

Project host
    └─ ./backups/appdb-before-change.dump (artifact local)

PostgreSQL restore_db container
    └─ restored_data (named volume riêng để verify)
~~~

Đây là cấu trúc tốt để học **isolation**, nhưng với production cần xác định **failure domains**:

- Nếu host hỏng toàn bộ, cả source_data, restored_data và backups folder có thể cùng mất.
- Nếu một tài khoản quản trị có quyền xóa cả database và backup repository, tách thư mục không đủ bảo vệ.
- Nếu backup không được mã hóa hoặc kiểm soát truy cập, artifact có thể làm lộ dữ liệu tương đương database gốc.
- Nếu mất khóa giải mã, có backup nhưng không thể sử dụng.
- Nếu chỉ giữ một bản dump và ghi đè mỗi ngày, lỗi logic phát hiện chậm có thể đã nằm trong bản backup duy nhất.

Một chiến lược đáng tin cần **nhiều recovery points theo retention**, một hoặc nhiều bản ở **storage độc lập**, quyền hạn tách biệt khi phù hợp, kiểm tra checksum, giám sát thành công và **diễn tập restore theo lịch**. Nếu sử dụng immutable retention/object lock, phải thiết kế cả quy trình quản lý khóa và xóa hợp pháp.

### 21. Đối tượng nào có thể bị thiếu trong bản dump?

Một custom-format **pg_dump của appdb** bao gồm các đối tượng/dữ liệu trong phạm vi database được dump theo quyền và tùy chọn của lệnh. Nhưng đừng tự suy từ đó rằng toàn bộ stack được sao lưu:

| Thành phần | Có trong pg_dump appdb theo mặc định? | Phương án cần xem xét |
|---|---|---|
| Tables, schema, data thuộc appdb | Phần chính của logical dump | Kiểm tra object list và restore test |
| Cluster roles và passwords | **Không đầy đủ** ở phạm vi một database dump | Backup/khôi phục global objects/role theo kế hoạch |
| Tablespaces, một số metadata cluster | Không đủ nếu chỉ dump một database | Kế hoạch cluster-level restore phù hợp |
| Extension binary/system package | Không tự đóng gói binary của extension | Bảo đảm môi trường đích cài extension tương thích |
| PostgreSQL server config ngoài DB | Không phải toàn bộ | Version-controlled config/secret management |
| Tệp upload trên volume khác | **Không** | Backup file volume/object storage |
| Image tag/digest và app code | **Không** | Lưu artifact deploy/migration compatibility |
| Message queue hoặc Redis | **Không** | Backup tùy datastore và tính nhất quán liên service |
| Keys giải mã backup | **Không** | Khôi phục khóa theo hệ thống bảo mật được kiểm soát |

Trong lab, **--no-owner --no-acl** ở **pg_restore** làm phục hồi đơn giản hơn khi dùng cùng role app. Nhưng nếu production có nhiều role, quyền theo bảng, row-level security hoặc extension đặc biệt, **bỏ ownership/ACL có thể làm DB restore hoạt động khác nguồn**. Restore drill production phải kiểm tra đúng quyền như yêu cầu, không copy y nguyên các lựa chọn giản lược của lab.

### 22. Sự cố thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý đúng |
|---|---|---|
| Restart db mà **001_schema_seed.sql không chạy lại** | PGDATA đã có cluster trên source_data | Hành vi đúng của official image; dùng migration tường minh cho DB tồn tại |
| **relation customers already exists** khi restore | restore_db không rỗng hoặc mount nhầm seed init | Dùng target/volume restore mới sạch, kiểm tra mounts |
| **pg_restore: input file does not appear to be a valid archive** | Sai format, file copy lỗi hoặc dump hỏng | Kiểm tra -F c, kích thước, SHA-256, pg_restore --list |
| Restore được schema nhưng thiếu role/GRANT | Backup một DB không gồm globals; lab bỏ ACL/owner | Lập kế hoạch role/global objects/permissions |
| Source và restore cùng thay đổi dữ liệu | Hai container đang mount chung PGDATA/volume hoặc truy vấn nhầm service | Dừng thao tác, kiểm tra volume inspect và hostname DB |
| Source có status nhưng restore không | Backup tạo trước migration | Đây là bằng chứng đúng về recovery point v1 |
| Migration chạy lần hai báo duplicate column | SQL không idempotent, migration chưa có history tracking | Dùng migration tool/versioning, không chạy lại tùy tiện |
| pg_dump exit 0 nhưng file không có ở host | Quên **docker compose cp**, target directory chưa có hoặc copy thất bại | Kiểm tra artifact, kích thước/checksum ở host |
| Dump có file và checksum nhưng chưa restore | Mới có integrity check, chưa có usability test | Restore sang database riêng và query/integration test |
| Lệnh psql báo authentication failed | Secret file/mật khẩu role đã thay, env init không cập nhật DB cũ | Xác minh credential và quy trình rotate; không reset volume |
| pg_isready healthy nhưng SELECT lỗi | Readiness cơ bản không kiểm tra schema/role/data | Dùng psql qua network bằng role phù hợp, kiểm chứng dữ liệu |
| Backup lưu cùng host mất khi host hỏng | Cùng failure domain | Lưu bản sao off-host và thử phục hồi trên host khác |
| Restore mất nhiều giờ | DB lớn/I/O, toolchain chưa tối ưu hoặc thiếu rehearsal | Đo RTO thật, chọn chiến lược phù hợp như physical backup/PITR |
| App mới không chạy với schema v1 được restore | Code/migration schema version mismatch | Chọn image app tương thích với recovery point/cutover plan |
| Rủi ro mất dữ liệu mới sau backup | Restore nguyên checkpoint bỏ các transaction mới | Xác định RPO, quiesce writes hoặc PITR nếu có |
| **down -v** làm mất source_data | Xóa named volume dự án | Không dùng lệnh phá hủy khi chưa có backup/restore plan |
| Không chạy được restore_db do profile | restore_db có **profiles: [restore]** | Dùng **docker compose --profile restore up -d restore_db** |
| Restore cũ vẫn nằm trong restored_data sau down/up | Named volume được giữ mặc định | Không restore chồng lên DB cũ; dùng mục tiêu mới hoặc cleanup đúng volume |
| Backup chứa dữ liệu nhạy cảm bị upload vào CI artifact công khai | Thiếu data classification và access control | Mã hóa, quyền hạn, retention, không commit dump vào Git |

### 23. Một quy trình phản ứng khi migration lỗi

Khi kết quả sau migration không đúng, quy trình điều tra/khôi phục nên đi theo thứ tự:

1. **Ổn định tình huống:** ngừng thao tác phá hủy, ghi nhận app version, thời điểm, migration ID, logs và người phụ trách.
2. **Đánh giá writer:** ứng dụng có tiếp tục ghi không? Có cần tạm chặn ghi để tránh phát sinh dữ liệu mới trong lúc chọn phương án phục hồi?
3. **Kiểm tra transaction:** migration đã commit hay tự rollback? Query schema và dữ liệu thực tế thay vì suy từ mã exit của công cụ.
4. **Xác minh backup hiện có:** tên artifact, timestamp, SHA-256, nơi lưu độc lập và quyền/khóa giải mã.
5. **Chọn điểm khôi phục phù hợp RPO:** tránh dùng bản dump cũ hơn cần thiết nếu có PITR hoặc backup gần hơn.
6. **Restore sang môi trường riêng:** không ghi đè nguồn trước khi bảo vệ bằng chứng và xác nhận tình trạng dữ liệu.
7. **Kiểm chứng nghiệp vụ:** row count, totals, samples, constraints, application smoke tests và quyền.
8. **Chuẩn bị cutover:** xác định image, schema, network, secret, endpoint và cách chuyển traffic; xét dữ liệu phát sinh từ lúc backup.
9. **Ghi nhận RTO/RPO thực tế:** thời gian từ lỗi tới phục hồi, giao dịch bị mất/khôi phục lại bằng cách khác, nguyên nhân.
10. **Cải tiến:** tăng chất lượng backup, migration review, monitoring và restore drills.

**Không chạy restore trực tiếp trên nguồn chỉ vì nó có thể sửa nhanh một lỗi nhỏ trong lab.** Cách chọn rollback transaction, fix-forward hay restore phụ thuộc dữ liệu và yêu cầu kinh doanh, không chỉ khả năng thực hiện một câu lệnh.

### 24. Bài tập tự thực hành

**Bài 1 — Nhận diện điểm khôi phục.** Sau khi tạo 3 customers và 3 orders (tổng 7000 cents), bạn backup rồi migration thêm status. Hãy ghi thời điểm nào có schema v1, thời điểm nào có schema v2; bản dump phải chứa trạng thái nào mới thật sự là **pre-change backup**?

**Bài 2 — Persistence không đủ.** Một đồng đội nói “Tôi đã chạy **docker compose down** rồi **up**, bảng orders còn nguyên nên không cần backup trước migration.” Hãy nêu sai lầm và ít nhất ba rủi ro mà named volume không tự giải quyết.

**Bài 3 — Init script chỉ chạy lần đầu.** Một người đặt **002_add_status.sql** vào **/docker-entrypoint-initdb.d** trên volume đã khởi tạo và restart db. Vì sao script không chạy? Phương án migration phù hợp là gì?

**Bài 4 — Backup có bằng chứng.** Liệt kê tối thiểu: path archive, timestamp UTC, version, database name, SHA-256, nơi lưu độc lập, kết quả restore test và số liệu đối chiếu. Phân loại cái nào là bằng chứng tồn tại/bytes, cái nào chứng minh khôi phục.

**Bài 5 — Khôi phục độc lập.** Giải thích vì sao service **restore_db** cần **restored_data** riêng, và vì sao không được mount cùng script seed init vào DB đích trước khi chạy pg_restore.

**Bài 6 — Truy vấn kiểm chứng.** Viết hai câu SQL xác nhận **COUNT(*)=3** và **SUM(amount_cents)=7000** trong DB restore. Thêm một truy vấn kiểm tra **orders.status** **chưa tồn tại**.

**Bài 7 — Source và target khác schema.** Sau migration, source có cột **status**, target không có, nhưng số dòng và tổng tiền bằng nhau. Có phải restore sai không? Giải thích recovery point và phạm vi mỗi phép kiểm tra.

**Bài 8 — Migration thất bại.** Một ALTER TABLE đã commit và ứng dụng tiếp tục có nhiều giao dịch mới. Vì sao restore toàn bộ dump trước migration có thể gây mất dữ liệu mới? Cần hỏi gì về RPO/RTO và PITR?

**Bài 9 — Có file nhưng vẫn chưa có backup đáng tin.** Pipeline chạy pg_dump thành công, file có SHA-256 nhưng chưa từng restore. Bạn sẽ bổ sung bước kiểm tra nào để đánh giá khả năng khôi phục thực tế?

**Bài 10 — Thiếu globals và dữ liệu ngoài DB.** Một hệ thống có PostgreSQL roles phức tạp và file upload lưu ở object storage. Chỉ **pg_dump appdb** có đủ phục hồi ứng dụng không? Xây dựng danh sách cần backup/khôi phục thêm.

**Bài 11 — Bảo mật.** Backup có thông tin khách hàng và được tạo trong **./backups** của laptop. Nêu những rủi ro khi commit file vào Git, chia sẻ trên chat, để cùng host hoặc mất khóa giải mã, rồi đề xuất các lớp bảo vệ tương ứng.

**Bài 12 — Cleanup an toàn.** Project có **source_data** và **restored_data**. Vì sao **docker compose down -v** không phải cách hợp lý để “chạy lại restore từ đầu”? Hãy trình bày cách nhận diện đích, cô lập volume và bảo toàn dữ liệu nguồn trước khi dọn.

### 25. Checklist trước khi phê duyệt thay đổi database

- [ ] Tôi biết **init scripts** của official PostgreSQL image chỉ được chạy khi PGDATA chưa khởi tạo.
- [ ] Tôi không coi named volume bền vững là bằng chứng đã có backup/rollback.
- [ ] Tôi đã xác định database, schema, dữ liệu và file ngoài DB chịu ảnh hưởng migration.
- [ ] Tôi có số liệu **baseline** trước thay đổi để so sánh sau restore.
- [ ] Tôi đã tạo **pg_dump -F c** trước migration và kiểm tra exit code.
- [ ] Tôi đã copy archive ra khỏi container/volume nguồn.
- [ ] Tôi đã ghi timestamp UTC, kích thước, SHA-256 và nguồn/phiên bản.
- [ ] Tôi biết backup trên cùng host chưa đủ để chống mất host; cần storage độc lập khi dữ liệu quan trọng.
- [ ] Tôi đã chạy **pg_restore** vào database rỗng trên **restored_data**, không ghi đè source_data.
- [ ] Tôi đã truy vấn được **3 customers, 3 orders, 7000 cents** trên DB đích.
- [ ] Tôi xác minh DB restore mang schema **trước migration**, source sau migration mang schema mới.
- [ ] Tôi hiểu dùng **--no-owner/--no-acl** trong lab không thay thế việc phục hồi role/grants thật.
- [ ] Tôi đã xem xét RPO, RTO và các transaction phát sinh sau backup.
- [ ] Tôi đã đánh giá phương án transaction rollback, fix-forward, restore hoặc PITR khi lỗi.
- [ ] Tôi biết **docker compose up/down/restart** không tự tạo backup hay chạy lại init SQL trên volume cũ.
- [ ] Tôi không dùng **down -v**, **volume rm** hay restore đè lên nguồn theo phản xạ.
- [ ] Tôi có kế hoạch lưu backup an toàn, retention, quyền truy cập, mã hóa và restore drill định kỳ.

### 26. Kết thúc lab không phá hủy dữ liệu

Dừng và xóa container/network của project sau khi đã xong các phép so sánh:

~~~bash
docker compose --profile restore down
~~~

Lệnh **down** mặc định **giữ cả source_data và restored_data**. File backup **./backups/appdb-before-change.dump** nằm trên filesystem host cũng không bị Compose xóa. Nếu bạn chạy **docker compose up -d** trở lại, PostgreSQL sẽ sử dụng volume nguồn đã có schema v2, **không tự quay về v1 hay chạy lại seed script**.

Đối với một lần restore drill tiếp theo, dùng database/volume đích mới được xác nhận trống hoặc quy trình cleanup **chỉ đúng restored_data** sau khi đã bảo vệ kết quả và xác nhận không có container dùng volume. **Không xóa source_data** để reset bài học; không dùng **down -v** chỉ vì thấy lệnh pg_restore báo relation already exists.

**Kết quả mong đợi:** Bạn xây dựng được một trình tự an toàn từ **PostgreSQL initialization → baseline → pre-change pg_dump → lưu artifact → restore drill trên volume riêng → kiểm chứng dữ liệu/schema → migration → đối chiếu recovery point**. Bạn hiểu rằng backup phải **khôi phục được**, một volume còn dữ liệu không thay thế bản sao trước thay đổi, và phục hồi production cần cân nhắc giao dịch mới, app tương thích, RPO/RTO, quyền, bí mật và vị trí lưu độc lập.
