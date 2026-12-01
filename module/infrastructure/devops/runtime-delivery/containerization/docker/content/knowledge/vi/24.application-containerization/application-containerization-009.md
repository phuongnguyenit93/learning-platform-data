# Chạy thay đổi lược đồ có kiểm soát thay vì để mọi bản sao cùng thực hiện

## 1. Bối cảnh: ba bản sao ứng dụng không nên cùng sửa một database

Giả sử ứng dụng quản lý đơn hàng chạy dưới Docker Compose hoặc nền tảng điều phối container. Để chịu tải, nhóm vận hành tăng từ một lên ba bản sao API. Mỗi bản sao đều kết nối cùng một PostgreSQL. Nếu lệnh khởi động của image có dạng **“chạy migration rồi mới start server”**, cả ba bản sao sẽ cùng cố thay đổi schema khi được tạo.

Ví dụ **không nên dùng như mặc định**:

```dockerfile
# Minh họa anti-pattern: không phải Dockerfile đầy đủ.
CMD ["sh", "-c", "alembic upgrade head && exec gunicorn app:app --bind 0.0.0.0:8080"]
```

Hoặc trong Compose:

```yaml
services:
  api:
    image: example/orders-api:1.0
    command:
      - sh
      - -c
      - "prisma migrate deploy && exec node server.js"
```

Nếu chạy nhiều replicas, **mỗi container đều thực thi command của chính mình**. Một replica có thể đang tạo cột mới, replica khác đang cố tạo cùng cột, còn replica thứ ba đọc schema nửa chừng hoặc chờ lock. Kết quả tùy database, migration tool, phiên bản ứng dụng và thứ tự thực thi: migration có thể báo lỗi, block lâu, làm startup trễ hoặc gây gián đoạn giao dịch.

Vấn đề trung tâm của bài là:

> **Schema migration là hoạt động thay đổi trạng thái chung của database, còn mỗi replica ứng dụng chỉ là một tiến trình phục vụ tải. Không nên gắn một thao tác thay đổi trạng thái toàn cục vào vòng đời khởi động của mọi replica.**

Bài thuộc chương **Container hóa ứng dụng** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**. Nội dung kết nối Docker Engine, image/container, Dockerfile, BuildKit, Compose, network, volume, kiểm soát tài nguyên, bảo mật và quy trình triển khai vận hành.

Sau bài học, bạn có thể:

1. Giải thích vì sao migration trong `ENTRYPOINT`/`CMD` của mọi replica tạo ra race condition và rủi ro khi autoscale/restart.
2. Phân biệt **build image**, **chạy migration**, **kiểm chứng schema** và **khởi động ứng dụng**.
3. Thiết kế **một migration job có chủ sở hữu, quyền riêng, trạng thái hoàn tất và điều kiện chặn rollout khi thất bại**.
4. Hiểu vai trò của **bảng version history, checksum, transaction, advisory lock hoặc lock có hỗ trợ của migration tool**.
5. Áp dụng mẫu **expand → migrate/backfill → contract** cho triển khai liên tục khi hai phiên bản ứng dụng cùng tồn tại.
6. Dùng Docker Compose chạy migration **một lần theo yêu cầu** thay vì chạy trong tất cả service replicas.
7. Tạo thực hành PostgreSQL với SQL versioned, khóa transaction, một job migrate, job verify và hai reader replicas mô phỏng.
8. Nhận diện các thao tác DDL có thể khóa bảng hoặc không chạy được trong transaction; thiết kế release/rollback tương ứng.
9. Chọn cách phản ứng khi migration lỗi giữa chừng, job chạy lại hoặc database có schema drift.
10. Vận hành an toàn với backup, secrets, quyền database tối thiểu, CI/CD, log và giám sát.

## 2. Hiểu đúng migration và vòng đời container

### 2.1 Bốn công việc khác nhau

| Công việc | Đầu vào | Đầu ra / trách nhiệm | Có nên xảy ra ở mọi replica? |
| --- | --- | --- | --- |
| **Build image** | Source, Dockerfile, dependencies, BuildKit | Image artifact có version/digest | **Không**; build tập trung rồi phân phối image |
| **Schema migration** | Migration scripts, schema version hiện tại, database | Thay đổi lược đồ hoặc dữ liệu có kiểm soát | **Không**; thực hiện qua một quy trình migration riêng |
| **Schema verification** | Expected schema version và các điều kiện dữ liệu | PASS/FAIL cho release gate | Có thể kiểm tra readiness nhẹ; **kiểm chứng đầy đủ** nên là bước release |
| **Run application** | Image đã duyệt, configuration, credentials, network | Xử lý HTTP/jobs/requests | **Có**; mỗi replica chạy ứng dụng |

Container hóa giúp đóng gói và nhân bản tiến trình dễ dàng. Nhưng chính khả năng tự động tạo lại container khiến các lệnh **có side effect chung** trong startup trở nên nguy hiểm.

### 2.2 Các tình huống kích hoạt migration ngoài ý muốn

- `docker compose up -d --scale api=3` tạo ba container API.
- Một node restart, Engine khởi động lại container theo restart policy.
- CI/CD rollout version mới bằng cách recreate hai replicas.
- Autoscaler tăng replicas khi traffic cao.
- Healthcheck sai dẫn tới quá trình khởi động lại lặp đi lặp lại.
- Một người chạy `docker compose run api ...` và command image vô tình chứa migration.
- Nhiều môi trường/job cùng dùng một database do cấu hình nhầm.

Nếu migration nằm trong startup, **bất kỳ sự kiện nào trong danh sách** đều có thể đưa code thay đổi schema chạy lại. Một script có `IF NOT EXISTS` không đủ làm giải pháp cho mọi race, vì check-then-act vẫn có thể không an toàn và một số thay đổi dữ liệu không idempotent.

### 2.3 “Ứng dụng cần bảng mới” không có nghĩa nó phải tạo bảng

API cần một bảng mới để đọc/ghi. Điều hợp lý là:

1. Pipeline kiểm tra version database hiện tại.
2. Một migration runner đã được phê duyệt áp dụng schema mới.
3. Bước xác minh kiểm tra schema thực và hậu điều kiện.
4. Nếu đạt, hệ thống mới cho phép rollout API sử dụng schema đó.
5. Nếu không đạt, **dừng rollout** và giữ phiên bản đang phục vụ ở trạng thái có thể hoạt động.

Ứng dụng có thể **từ chối readiness** khi schema không tương thích; điều đó khác với việc ứng dụng tự ý sửa schema.

## 3. Anti-pattern: mọi replica chạy DDL khi startup

### 3.1 Dòng thời gian của một cuộc đua

```mermaid
sequenceDiagram
    participant R1 as API replica 1
    participant R2 as API replica 2
    participant R3 as API replica 3
    participant DB as PostgreSQL
    Note over R1,R3: Cùng image chứa "migrate && start"
    R1->>DB: ALTER TABLE ... ADD COLUMN
    R2->>DB: ALTER TABLE ... ADD COLUMN
    R3->>DB: ALTER TABLE ... ADD COLUMN
    DB-->>R1: Migration thành công
    DB-->>R2: Lock wait hoặc lỗi cột đã tồn tại
    DB-->>R3: Lock wait hoặc lỗi do state thay đổi
    Note over R1,R3: Các replicas có thể start/lỗi khác thời điểm
```

Đây là sơ đồ tình huống **có thể xảy ra**, không phải cam kết PostgreSQL luôn phản ứng theo đúng thứ tự hoặc trả cùng loại lỗi. Một số migration tools đã có khóa và lịch sử version nên có thể serialize các runners; tuy vậy, việc cho mọi replica khởi chạy migrator vẫn tạo **tải và sự phụ thuộc startup không cần thiết**, giảm kiểm soát rollout.

### 3.2 Những kiểu lỗi không chỉ là “duplicate column”

| Loại sự cố | Ví dụ | Tác động |
| --- | --- | --- |
| **Tranh chấp DDL lock** | Nhiều runners cùng `ALTER TABLE` | Startup chậm, transaction ứng dụng bị block |
| **Thay đổi đã tồn tại** | Runner B tạo cột sau runner A | Exit nonzero nếu migration không có quản lý version đúng |
| **Version history race** | Hai runners cùng nghĩ version `002` chưa áp dụng | Ghi lịch sử trùng, trạng thái dữ liệu khó đoán |
| **Data backfill trùng** | Hai runners cùng cập nhật/bổ sung dữ liệu | Duplicates hoặc ghi đè không mong muốn |
| **Không tương thích hai phiên bản** | App cũ đọc schema đã bị drop cột | HTTP lỗi/queue failure trong rolling deploy |
| **Lock duration quá dài** | DDL đợi giao dịch dài của ứng dụng | Tăng latency, downtime từng phần |
| **Partial failure** | DDL hoặc external side effect chạy một phần | Rollback khó, cần đánh giá manual recovery |
| **Startup loop** | Migration fail, container restart policy chạy lại | Tăng log noise, làm chậm chẩn đoán |
| **Quyền quá rộng** | Mọi API có `ALTER/CREATE/DROP` | Tăng blast radius nếu API bị xâm nhập |

### 3.3 “Chạy một lần trong mỗi pod/container” vẫn là chạy nhiều lần

Một process manager như Gunicorn có thể khởi tạo nhiều worker processes trong một container. Nhưng vấn đề thường lớn hơn: Compose scale một service thành nhiều **containers**. Nếu dùng Kubernetes, mỗi pod/container có thể được khởi tạo lại. Do vậy logic “chỉ chạy khi process start lần đầu” **không phải one-time toàn hệ thống**.

Không dùng biến `FIRST_INSTANCE=true` gán thủ công cho một replica nếu không có cơ chế điều phối đáng tin; khi replica đó bị xóa hoặc scale, quy ước có thể vỡ. Migration cần một **người thực thi được điều phối tường minh**.

## 4. Kiến trúc nên chọn: migration là bước phát hành riêng

### 4.1 Quy trình chuẩn theo release

```mermaid
flowchart TD
    SOURCE["Code + migration files"] --> CI["Build & test image có version/digest"]
    CI --> CHECK["Preflight: backup, DB health, current schema"]
    CHECK --> RUN["One-shot migration runner (quyền DDL có kiểm soát)"]
    RUN --> RESULT{"Exit code + schema verification PASS?"}
    RESULT -->|"Không"| HALT["DỪNG rollout / điều tra / phục hồi"]
    RESULT -->|"Có"| DEPLOY["Deploy API/worker replicas (quyền DML)"]
    DEPLOY --> SMOKE["Smoke test / health / metrics"]
    SMOKE --> REVIEW["Theo dõi và quyết định contract sau"]
```

Đây là mô hình *migrate-before-app* phù hợp khi migration **tương thích ngược** với phiên bản app cũ đang chạy. Nếu một thay đổi schema không tương thích, phải chia thành nhiều release (xem phần expand–migrate–contract) thay vì chạy migration rồi lập tức làm hỏng app cũ.

### 4.2 Bốn thành phần trách nhiệm

**Migration artifact:** migration scripts đi cùng một version source/release, được review và có quy tắc versioning; có thể đóng gói trong image migration riêng hoặc image ứng dụng với command riêng.

**Migration runner:** một job/command được pipeline hoặc người có quyền phê duyệt kích hoạt, được cấp quyền DB đủ để đổi schema nhưng **không phải** mỗi replica production.

**Schema history:** bảng quản lý phiên bản và checksum của migration tool để phân biệt đã áp dụng/chưa áp dụng và phát hiện việc sửa file migration sau khi release.

**Release gate:** kiểm tra exit status, schema version, hậu điều kiện và tương thích app. Nếu fail, không rollout image mới.

### 4.3 Số lượng container không phải số lượng migration runners

Có thể chạy 3, 10 hay 100 replicas API, nhưng **mỗi lần phát hành cần một luồng migration được điều phối** cho một database/tenant/schema mục tiêu. Nếu có nhiều database độc lập, mỗi mục tiêu có thể có migration riêng nhưng vẫn phải xác định ranh giới ownership.

Ví dụ:

```text
Release 2026.11.30
  -> DB tenant A: migrate theo version 009
  -> DB tenant B: migrate theo version 009
  -> Verify tất cả mục tiêu bắt buộc
  -> Rollout API replicas
```

Đây là thứ tự khái niệm. Khi có nhiều tenants, cần registry/version tracking cho từng mục tiêu, giới hạn đồng thời và chiến lược tiếp tục khi một tenant thất bại; không chạy DDL đồng loạt không kiểm soát.

## 5. Chọn cơ chế thực thi: pipeline, job hay Compose service?

### 5.1 Các lựa chọn thường gặp

| Hình thức | Ví dụ | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **CI/CD migration stage** | Job có quyền DB, chạy tool versioned | Có approval, log, exit code, release gate rõ | Cần network/credentials và tránh pipeline chạy song song |
| **Compose one-shot service** | `docker compose run --rm migrate` | Phù hợp một Engine, dễ tái hiện dev/staging | Compose không tự là distributed scheduler/lock manager |
| **Swarm/Kubernetes Job** | Dedicated task/job | Nền tảng quản lý lifecycle task theo mô hình riêng | Phải hiểu retry policy, parallelism, completion semantics |
| **Admin command thủ công có runbook** | Operater chạy migration trên môi trường bị hạn chế | Dễ kiểm soát khi sự cố/không có CI | Rủi ro thao tác nhầm, cần audit và review |
| **Tự migrate ở startup mọi replica** | `CMD migrate && serve` | Trông đơn giản lúc chỉ có một container | Race, quyền DDL lan rộng, khó rollback và kiểm soát |

**Khuyến nghị vận hành:** migration độc lập với startup của replicas, được gọi trong bước phát hành có gate. Bản thân job cũng phải có khóa/điều phối chống trùng nếu hai pipelines hoặc người vận hành vô tình chạy cùng lúc.

### 5.2 Image ứng dụng và image migrator có thể dùng chung mã nguồn

Không nhất thiết tạo hai repositories. Có thể build image từ cùng source đã kiểm thử, nhưng dùng **hai lệnh runtime khác nhau**:

```text
Migration job:
  image = registry.example.invalid/orders@sha256:<digest-đã-xác-minh>
  command = migration-tool upgrade

API replicas:
  image = cùng artifact được duyệt
  command = server only
```

Đây là ví dụ khái niệm; placeholder digest chưa phải image chạy được. Điều cần tránh là command mặc định của API chứa DDL. Với các nhóm có yêu cầu quyền mạnh, có thể tách image migrator riêng chỉ chứa tool/SQL và cung cấp DB DDL credential theo thời hạn ngắn.

### 5.3 Tool nào phù hợp với stack nào?

| Stack | Ví dụ công cụ | Vấn đề cần kiểm soát |
| --- | --- | --- |
| Java/Spring | Flyway, Liquibase | Version/checksum, transaction, lock, môi trường chạy |
| Python/SQLAlchemy | Alembic | Revision graph/head, transaction, dữ liệu tùy chỉnh |
| Django | Django migrations | App/model state, migration dependencies, data migration |
| Node.js/TypeScript | Prisma Migrate, Knex migrations, TypeORM migrations | Release command riêng, lock/history và compatibility |
| .NET | EF Core migrations hoặc tool quản lý DB riêng | Migration bundle/command, permissions và review |
| SQL thuần | `psql`/database-native scripts + ledger có kiểm soát | Phải tự thiết kế version, lock, checksum, transaction và drift detection |

**Không phải mọi tool đều dùng chung cơ chế khóa và rollback.** Cần kiểm tra cụ thể phiên bản tool, database backend và cách đồng thời được xử lý. Ví dụ lab phía dưới dùng PostgreSQL + SQL thuần để **nhìn thấy nguyên lý**, không thay thế các migration tools chuyên dụng trong hệ thống lớn.

## 6. Những lớp bảo vệ một migration runner cần có

### 6.1 Một luồng thực thi tại thời điểm phát hành

**Single-run** nghĩa là chỉ một job được pipeline chủ động chạy cho database mục tiêu. Với nhiều pipelines hoặc nhiều môi trường, một bước serializing tại CI/CD là tốt, nhưng **không nên coi nó là lớp duy nhất**: người quản trị khác hoặc một job khác vẫn có thể truy cập DB.

Nên kết hợp **release lock** ở cấp pipeline với **DB-side lock/lock của migration tool**, nhờ vậy nếu có một đường thực thi ngoài ý muốn, database vẫn hạn chế race.

### 6.2 Schema history và file migration bất biến

Một migration tool thường có một bảng như `schema_version` hoặc `schema_migrations` lưu:

- Version/revision được áp dụng.
- Thời điểm và trạng thái kết quả.
- Checksum hoặc hash của migration source theo khả năng tool.
- Actor/job ID/release version nếu chính sách yêu cầu.

Không sửa file `V001__create_orders.sql` sau khi đã triển khai lên production rồi coi đó là cùng một version. Nếu cần thay đổi tiếp, tạo một **migration mới**. Chỉnh sửa file đã apply có thể khiến môi trường dev/prod chạy cùng số version nhưng **schema khác nhau**.

Bài lab SQL thuần có một ledger tối giản. Nó minh họa nguyên lý nhưng **không có checksum và graph reconciliation đầy đủ**; production nên sử dụng migration tool hoặc bổ sung những bảo vệ đó.

### 6.3 Transaction có thể tạo tính nguyên tử, nhưng phải biết giới hạn DDL

PostgreSQL hỗ trợ nhiều thao tác DDL trong transaction. Trong trường hợp áp một migration transactionally, có thể rollback cả DDL và lần ghi schema history khi lỗi.

Tuy nhiên:

- Một số thao tác không được chạy trong transaction block, ví dụ `CREATE INDEX CONCURRENTLY` ở PostgreSQL.
- Một số database/backends có DDL auto-commit hoặc giới hạn rollback khác PostgreSQL.
- DDL có thể đợi lock và block các transaction khác tùy loại thao tác.
- Thao tác ngoài database như gửi email, gọi external API hay ghi object storage **không tự rollback** cùng SQL transaction.
- Migration có cả database change và data backfill lớn có thể cần phân tách thành nhiều bước có checkpoint.

Không kết luận “mọi ALTER TABLE đều atomic, không downtime” chỉ từ việc script có `BEGIN`/`COMMIT`.

### 6.4 Advisory lock, lock_timeout và statement_timeout

PostgreSQL có **advisory locks** do ứng dụng tự thỏa thuận sử dụng. Ví dụ:

```sql
BEGIN;

SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '60s';

DO $lock$
BEGIN
  IF NOT pg_try_advisory_xact_lock(24009, 1) THEN
    RAISE EXCEPTION 'another migration runner holds the lock';
  END IF;
END
$lock$;

-- Các bước DDL/ledger có kiểm soát ...
COMMIT;
```

Trong ví dụ:

- `pg_try_advisory_xact_lock(24009, 1)` cố giành **transaction-scoped advisory lock** và trả kết quả ngay. Nếu một runner khác giữ cùng key, script báo lỗi và transaction rollback.
- Lock chỉ bảo vệ những runners dùng **cùng quy ước key và database đích**; nó không ngăn một lệnh DDL thủ công không tuân thủ quy ước.
- `lock_timeout` giúp giới hạn thời gian chờ các loại lock thuộc phạm vi áp dụng, còn `statement_timeout` giới hạn thời gian câu lệnh; các ngưỡng phải chọn theo đặc điểm workload.
- Lock transaction được giải phóng khi `COMMIT` hoặc `ROLLBACK`, kể cả khi session chết theo cách PostgreSQL xử lý.
- Đối với migration chia nhiều transaction, khóa transaction này **không** tự bao trùm tất cả bước; cần migration tool/lock session hoặc cơ chế phối hợp khác.

**Không dùng một advisory lock ngẫu nhiên rồi cho rằng đã giải quyết toàn bộ concurrency.** Cần thống nhất key namespace, DB target, thời gian sở hữu lock, hành vi khi lock bận và cách ghi version history.

### 6.5 “IF NOT EXISTS” không thay version và lock

Câu lệnh như `CREATE TABLE IF NOT EXISTS` có ích cho một số thao tác idempotent, nhưng:

- Nó có thể che **schema drift**: đối tượng có cùng tên nhưng không đúng cấu trúc mong muốn.
- Nó không chứng minh các dữ liệu phụ thuộc đã được migrate.
- Hai runners vẫn có thể gặp race ở các thao tác khác.
- Nó không cung cấp lịch sử phiên bản và checksum.
- Một số DDL chỉ có thể đánh giá an toàn khi biết phiên bản trước đó.

Với production, ưu tiên **versioned migrations + locking + verification**, thay vì thêm `IF NOT EXISTS` vào mọi câu SQL.

## 7. Triển khai tương thích: expand → migrate → contract

### 7.1 Vì sao phải tính tới hai phiên bản API cùng tồn tại?

Trong rollout nhiều replicas, thường có một khoảng thời gian:

- App version cũ tiếp tục phục vụ traffic.
- App version mới đã được tạo nhưng chưa nhận toàn bộ traffic.
- Database là tài nguyên dùng chung.

Nếu migration **xóa ngay cột mà app cũ còn đọc**, một số request của app cũ có thể lỗi ngay trước khi rollout app mới hoàn tất. Đây là vấn đề **tương thích schema giữa các phiên bản ứng dụng**, không chỉ chuyện hai migrators chạy đồng thời.

### 7.2 Ba giai đoạn

```mermaid
flowchart LR
    EXP["EXPAND: thêm cấu trúc tương thích ngược"] --> DEPLOY["DEPLOY: app cũ và mới cùng hoạt động"]
    DEPLOY --> BACK["MIGRATE/BACKFILL: dữ liệu được chuyển theo batch"]
    BACK --> VERIFY["VERIFY: đọc/ghi, metrics và dữ liệu đạt"]
    VERIFY --> CON["CONTRACT: xóa cấu trúc cũ ở release sau"]
```

**Expand:** thêm cột nullable, bảng mới, index phù hợp hoặc API DB mới mà **không làm code cũ hỏng**.

**Migrate/backfill:** ứng dụng chuyển sang ghi/đọc cấu trúc mới theo kế hoạch; dữ liệu lịch sử được chuyển có checkpoint, hạn mức và kiểm tra.

**Contract:** chỉ bỏ cột/bảng/ràng buộc cũ sau khi xác nhận **không còn phiên bản app cũ** sử dụng chúng và dữ liệu đã được chuyển đủ.

### 7.3 Ví dụ đổi tên cột `full_name` thành `display_name`

Tránh lệnh đổi tên trực tiếp trong một release khi app cũ vẫn chạy:

```sql
-- Cẩn trọng: rename trực tiếp có thể làm app cũ lỗi ngay.
ALTER TABLE public.customers RENAME COLUMN full_name TO display_name;
```

Một kế hoạch nhiều bước thường an toàn hơn:

1. **Release A — Expand:** thêm `display_name` nullable, giữ `full_name`, thêm index thích hợp nếu thật sự cần.
2. **Release B — App chuyển tiếp:** code mới đọc ưu tiên `display_name`, fallback `full_name`, có chiến lược dual-write/đồng bộ dữ liệu theo yêu cầu.
3. **Backfill:** cập nhật dữ liệu cũ theo batch, có checkpoint, không giữ transaction khổng lồ.
4. **Verify:** so sánh dữ liệu, lỗi đọc/ghi và tỉ lệ record chưa được backfill; xác nhận mọi replicas cũ đã rời hệ thống.
5. **Release C — Contract:** bỏ `full_name` và logic fallback chỉ sau khi qua cửa sổ rollback đã xác định.

**Dual-write không tự bảo đảm nhất quán tuyệt đối** khi một trong hai lần ghi lỗi. Cần transaction hoặc cơ chế bảo toàn invariant phù hợp; nếu lưu ở nhiều hệ thống, có thể cần outbox/CDC/compensation. Không biến một ví dụ schema đơn giản thành giải pháp dual-write chung cho mọi hệ thống.

### 7.4 Bảng ma trận tương thích

| Trạng thái database | App cũ | App mới | Điều kiện phát hành |
| --- | --- | --- | --- |
| Chưa expand | Hoạt động | Có thể chưa tương thích | **Không rollout app mới** trước migration cần thiết |
| Đã expand, chưa contract | Hoạt động | Hoạt động theo code đã hỗ trợ | Phù hợp để rolling deploy/cutover |
| Đang backfill | Hoạt động nếu truy cập field cũ được giữ | Hoạt động nếu xử lý dữ liệu chuyển tiếp | Cần invariant/metrics và retry |
| Đã contract | Có thể hỏng nếu còn dùng field cũ | Hoạt động | Chỉ contract khi không còn old replicas và rollback window đã xử lý |

Đây là ma trận **mục tiêu thiết kế**; phải kiểm thử với schema và app thực tế trước khi triển khai.

## 8. Migration dữ liệu lớn và DDL có tác động tới traffic

### 8.1 Không chạy backfill hàng triệu record như một bước startup

Dù chỉ có một migration job, cập nhật hàng triệu dòng trong một transaction có thể:

- Giữ row locks lâu và tăng áp lực WAL/replication lag.
- Tăng disk I/O, memory và dung lượng temporary files.
- Tạo deadlocks hoặc làm transaction nghiệp vụ chờ.
- Khi job lỗi giữa chừng, rollback tốn thời gian.
- Làm API timeout và hệ thống giám sát báo lỗi lan rộng.

Đối với backfill lớn, cân nhắc **job chuyên biệt xử lý batch có checkpoint**, giới hạn concurrency, rate limiting và khả năng resume an toàn. Job đó vẫn cần ownership, idempotency và kiểm soát progress.

### 8.2 Lock mức bảng và index

PostgreSQL có nhiều loại lock; một số lệnh `ALTER TABLE` có thể cần khóa mạnh, chặn đọc/ghi hoặc chờ giao dịch lâu. Với bảng lớn, cần:

- Kiểm tra chính xác DDL được chạy và mức lock theo phiên bản DB.
- Đo thử trên bản sao staging có kích thước dữ liệu gần thực tế.
- Dùng `lock_timeout` thích hợp để **fail** thay vì chờ vô hạn.
- Thiết lập `statement_timeout` có chủ đích; tránh áp một timeout chung cho mọi migration dài.
- Đặt lịch triển khai/maintenance window nếu cần.
- Xác định phương án rollback/fail-forward trước khi bắt đầu.

`CREATE INDEX CONCURRENTLY` là ví dụ thao tác PostgreSQL được thiết kế để giảm một số dạng khóa ghi so với tạo index bình thường, nhưng có giới hạn transaction riêng và vẫn cần quan sát khi fail. **Không copy mẫu transaction ở bài lab cho mọi migration DDL.**

### 8.3 Backfill an toàn thường cần trạng thái tiến độ riêng

Ví dụ kế hoạch khái niệm:

```text
Job name: backfill-display-name-2026-11
Batch size: 500 records
Checkpoint: last processed primary key
Idempotency: UPDATE chỉ khi display_name IS NULL
Rate limit: nghỉ ngắn giữa batch
Metrics: rows_processed, remaining_rows, error_rate, lag
Stop condition: remaining_rows = 0 và đối chiếu thành công
```

Các con số và chiến lược chỉ là **mẫu thiết kế**, phải hiệu chỉnh theo dữ liệu thật. Không dùng `LIMIT/OFFSET` không ổn định cho một bảng đang thay đổi mà không phân tích. Với pipeline có nhiều writers, cần lock/lease và tránh xử lý trùng.

## 9. Backup, rollback và xử lý thất bại

### 9.1 Rollback container không đồng nghĩa rollback database

Giả sử migrator đã thêm cột mới và chuyển dữ liệu. Sau đó app version mới gặp bug, bạn rollback image về bản cũ. **Database vẫn giữ schema/data sau migration** trừ khi có một thao tác thay đổi DB khác được thực hiện.

Vì vậy:

- Phần **expand** cần tương thích với app cũ để rollback ứng dụng an toàn.
- Một số migration data/DDL **không thể đảo ngược** nếu đã xóa cột, mất giá trị hoặc thay quy tắc dữ liệu.
- “Down migration” là code phải được test chứ không phải nút hoàn tác chắc chắn.
- Backup không tự đảm bảo khả năng khôi phục: cần restore drill và kiểm tra RPO/RTO.
- Nếu khôi phục snapshot database, các giao dịch hợp lệ sau thời điểm snapshot có thể bị mất; cần runbook và quyết định nghiệp vụ.

### 9.2 Trước khi migration

Một release đáng tin cần có:

1. **Danh tính database mục tiêu**: host/cluster, tên DB, schema, tenant, environment; không chỉ dựa vào một biến `DATABASE_URL` không được xác minh.
2. **Backup/restore plan**: thời điểm bản backup, loại backup logic/physical, retention, khả năng phục hồi và quyền.
3. **Compatibility check**: app version cũ có tiếp tục chạy khi schema expand không?
4. **Risk review**: bảng lớn, index, lock timeout, transaction dài, dữ liệu nhạy cảm.
5. **Migration artifact**: version/digest/checksum và review SQL.
6. **Release lock**: ngăn hai pipelines cùng apply migration vào một DB.
7. **Monitoring baseline**: latency, errors, locks, connections, replication lag, disk/WAL.
8. **Go/no-go criteria**: ngưỡng lỗi/tải, kế hoạch dừng và ownership.

### 9.3 Khi job thất bại

Không tự động chạy lặp vô hạn. Hãy:

- Dừng rollout app mới.
- Ghi lại job ID/release digest, migration version, câu SQL/chặng lỗi và exit status.
- Kiểm tra transaction đã rollback hay đã có side effects ngoài transaction.
- Xem schema history và database state bằng công cụ được cấp quyền; không sửa version ledger thủ công để “cho pass”.
- Xác định có lock/transaction còn treo và tiến trình khác vẫn đang migrate không.
- Quyết định **retry, fix-forward, rollback app, restore DB hay dừng** theo loại lỗi và dữ liệu thực.
- Chỉ tiếp tục rollout khi có bằng chứng schema tương thích.

**Không chỉnh sửa một migration đã triển khai rồi deploy lại cùng version** nếu tool có checksum/history: hãy tạo bước sửa chữa version mới theo quy trình đúng và giữ audit trail.

## 10. Docker Compose: tách migration khỏi replicas bằng một service riêng

### 10.1 Điều không nên làm

```yaml
services:
  api:
    image: registry.example.invalid/orders-api:1.0
    command: ["sh", "-c", "python manage.py migrate && exec python server.py"]
```

Mỗi container `api` tạo lại sẽ chạy `manage.py migrate`. Tăng replicas có thể làm migration chạy đồng thời, và mọi API cần quyền DDL.

### 10.2 Tách một service `migrate`

Một mô hình tốt hơn về mặt trách nhiệm:

```yaml
services:
  api:
    image: registry.example.invalid/orders-api:1.0
    # Server-only command, không chạy DDL.
    command: ["python", "server.py"]
    depends_on:
      db:
        condition: service_healthy

  migrate:
    image: registry.example.invalid/orders-api:1.0
    profiles: ["ops"]
    # Chạy lệnh migrate riêng, được pipeline gọi tường minh.
    command: ["python", "manage.py", "migrate"]
    depends_on:
      db:
        condition: service_healthy
    restart: "no"

  db:
    image: postgres:17
    # Cần bổ sung volumes, secrets và healthcheck đúng môi trường.
```

Đây là **mẫu khai báo minh họa**, không phải stack chạy được nếu thiếu image ứng dụng và DB credentials. Điểm cốt lõi: `api` chỉ chạy server, `migrate` chỉ được gọi trong **bước release được kiểm soát**, không scale theo API.

### 10.3 Có nên dùng `depends_on: service_completed_successfully`?

Compose hiện đại hỗ trợ cho một one-shot service:

```yaml
services:
  api:
    image: example/api:dev
    depends_on:
      migration:
        condition: service_completed_successfully

  migration:
    image: example/migration:dev
    command: ["run-migrations"]
    restart: "no"
```

Mẫu này có ích cho **lab hoặc stack nhỏ**, giúp Compose chờ job kết thúc với exit code thành công **trong phạm vi thao tác khởi động phù hợp**.

Nhưng cần hiểu giới hạn:

- Container migration đã Exited(0) từ lần trước có thể được giữ hoặc recreate tùy cách gọi `up` và thay đổi config/image. Không nên suy ra nó chạy đúng một lần **cho từng release**.
- Khi dùng `docker compose run --rm migrate`, container one-off được xóa khi kết thúc; một `depends_on` khác không thể mặc nhiên dùng nó như một bản ghi migration toàn hệ thống.
- Không tự bảo vệ khỏi **hai pipeline** cùng chạy trên hai host/Engine.
- Không thay khóa DB, checksum/version history, compatibility checks và kiểm chứng.
- Một job migration trả 0 chưa chứng minh dữ liệu đúng; phải thêm verification.

**Trong production:** nếu có pipeline, ưu tiên **migration stage có release gate tường minh**. Có thể dùng `depends_on` cho health/startup của DB hoặc các thành phần phụ trợ, nhưng không dùng nó thay việc quản lý migration theo release.

## 11. Bài lab A: PostgreSQL + một migration job + hai bản sao đọc schema

**Mục tiêu:** thực hành một luồng triển khai an toàn ở phạm vi lab:

1. Chỉ khởi động database.
2. Chạy **một migration job** có mã lỗi rõ ràng và cơ chế chống trùng.
3. Chạy **một verification job** kiểm tra schema sau migration.
4. Chạy **hai replicas đọc schema** mà **không thực thi DDL**.

Để không cài nhiều thư viện và tập trung vào lược đồ, các replicas ở đây là **tiến trình PostgreSQL client mô phỏng ứng dụng**, *không phải HTTP API production*. Mỗi replica chỉ query schema rồi duy trì process; chúng minh họa sự phân tách vai trò mà một API thực tế cần áp dụng.

**Điều kiện:** Docker Engine chạy Linux containers và Docker Compose CLI plugin được hỗ trợ; quyền tạo network, container và named volume trong **môi trường lab riêng**; có thể pull `postgres:17`; máy đủ tài nguyên; không trùng project name `schema-migration-lab-009`. Không chạy lab trên DB chứa dữ liệu người dùng. Tất cả password trong bài là **fixture giả**, không dùng cho production.

### 11.1 Cấu trúc thư mục

```text
schema-migration-lab-009/
├── compose.yaml
├── .gitignore
├── migrations/
│   └── 001_create_customers.sql
└── secrets/
    └── db_password.txt
```

Không cần Dockerfile riêng: bài lab dùng image PostgreSQL chính thức cho DB và `psql` client. Trong ứng dụng thật, migrator có thể dùng image tạo từ cùng source/Dockerfile với API hoặc image chuyên dụng đã được phê duyệt.

### 11.2 Tạo mật khẩu giả và ignore

Trên POSIX shell, trong thư mục lab:

```bash
mkdir -p migrations secrets
printf '%s\n' 'fixture-only-not-for-production-009' > secrets/db_password.txt
chmod 600 secrets/db_password.txt
```

Tạo `.gitignore`:

```gitignore
secrets/
.env
.env.*
!.env.example
backups/
*.dump
*.sql.gz
```

`.gitignore` chỉ ngăn thêm file mới theo mẫu nếu chưa được track. Nó **không xóa secret đã commit khỏi lịch sử**, không mã hóa file và không thay thế secret manager. Không dùng password thật trong lab hoặc đưa đường dẫn secret vào build context.

### 11.3 Migration SQL có lock và bảng version

Tạo `migrations/001_create_customers.sql`:

```sql
-- Chỉ dùng với PostgreSQL trong môi trường lab.
-- Toàn bộ phần DDL/ledger nằm trong một transaction.
BEGIN;

SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '60s';

-- Fail-fast nếu một runner khác đang giữ cùng advisory key.
DO $lock$
BEGIN
  IF NOT pg_try_advisory_xact_lock(24009, 1) THEN
    RAISE EXCEPTION 'migration lock is already held';
  END IF;
END
$lock$;

CREATE TABLE IF NOT EXISTS public.schema_migrations (
    version text PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT now()
);

DO $migration$
BEGIN
  IF NOT EXISTS (
    SELECT 1
    FROM public.schema_migrations
    WHERE version = '001'
  ) THEN
    CREATE TABLE public.customers (
      id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
      email text NOT NULL UNIQUE,
      created_at timestamptz NOT NULL DEFAULT now()
    );

    INSERT INTO public.schema_migrations (version) VALUES ('001');
  END IF;
END
$migration$;

COMMIT;
```

Những tính chất đáng chú ý:

- **`BEGIN...COMMIT`:** DDL và ledger trong cùng transaction của PostgreSQL; lỗi khiến transaction rollback theo cơ chế database.
- **`pg_try_advisory_xact_lock`:** nếu runner thứ hai đụng cùng lock key, transaction phát lỗi sớm thay vì cả hai cùng thay đổi bảng.
- **`schema_migrations`:** ghi version `001` khi migration đã đi tới thành công trong transaction.
- **Không dùng `CREATE TABLE IF NOT EXISTS customers` bên trong migration:** nếu bảng `customers` đã tồn tại nhưng version ledger chưa có, script báo lỗi để người vận hành xem xét drift thay vì âm thầm chấp nhận cấu trúc có thể sai.
- **Chạy lần hai:** nếu ledger đã có version `001`, block tạo bảng sẽ được bỏ qua; verification riêng phải kiểm tra bảng vẫn tồn tại và phù hợp.
- Đây là **minh họa học thuật**, không có checksum, owner metadata và cơ chế giải quyết drift đầy đủ như Flyway/Liquibase/Alembic. Không dùng nguyên script tự chế để thay migration framework production.
- Không lấy thời gian chờ `5s` hoặc `60s` làm mặc định chuẩn; tùy tình huống bảng lớn, lock contention và SLO, cần thiết kế timeout riêng.

### 11.4 Compose file

Tạo `compose.yaml`:

```yaml
name: schema-migration-lab-009

services:
  db:
    image: postgres:17
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
      interval: 3s
      timeout: 2s
      retries: 15
      start_period: 5s
    networks:
      - backend

  migrate:
    image: postgres:17
    profiles: ["ops"]
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGHOST: db
      PGDATABASE: appdb
      PGUSER: appuser
    secrets:
      - db_password
    volumes:
      - type: bind
        source: ./migrations
        target: /migrations
        read_only: true
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        exec psql -X -v ON_ERROR_STOP=1 -f /migrations/001_create_customers.sql
    restart: "no"
    networks:
      - backend

  verify:
    image: postgres:17
    profiles: ["ops"]
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGHOST: db
      PGDATABASE: appdb
      PGUSER: appuser
    secrets:
      - db_password
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        result="$$(psql -X -v ON_ERROR_STOP=1 -At -c "SELECT CASE WHEN to_regclass('public.customers') IS NOT NULL AND EXISTS (SELECT 1 FROM public.schema_migrations WHERE version = '001') THEN 'ok' ELSE 'fail' END")"
        test "$$result" = "ok"
        printf 'schema-verification=PASS\n'
    restart: "no"
    networks:
      - backend

  reader:
    image: postgres:17
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGHOST: db
      PGDATABASE: appdb
      PGUSER: appuser
    secrets:
      - db_password
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        count="$$(psql -X -v ON_ERROR_STOP=1 -At -c 'SELECT COUNT(*) FROM public.customers')"
        printf 'schema-read-ok; rows=%s\n' "$$count"
        exec sleep 600
    restart: "no"
    networks:
      - backend

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

**Thiết kế của file:**

| Service | Mục đích | Tần suất theo luồng lab | Có sửa schema? |
| --- | --- | --- | --- |
| `db` | PostgreSQL lưu schema, dữ liệu trên named volume | Chạy nền | Server nhận DDL, không tự chạy migration file |
| `migrate` | Job chạy `psql` với SQL version `001` | Chỉ khi operator/pipeline gọi | **Có**, đúng một job được yêu cầu |
| `verify` | Kiểm tra version ledger và bảng `customers` | Sau migration, trước reader | **Không**, chỉ đọc schema |
| `reader` | Mô phỏng một replica ứng dụng truy vấn bảng | Scale thành hai containers sau verification | **Không**, chỉ đọc dữ liệu |

Các service `migrate` và `verify` được gắn `profiles: ["ops"]` để không tự chạy trong tập service mặc định. **Profiles không phải khóa bảo mật**: bất cứ ai có quyền Docker Engine và Compose CLI vẫn có thể chủ động chạy service đó. Quyền CI/DB và release policy phải được quản lý riêng.

Cú pháp `$$(cat ...)` trong block `command` dùng **hai dấu đô la** ở bản Compose YAML để Compose không nội suy `$` dành cho shell; khi container chạy shell sẽ thực thi `$(cat ...)`. Nếu copy ví dụ vào Compose file, hãy giữ đúng `$$`. Chỉ có file password được mount, **không đặt mật khẩu literal trong YAML**.

**Cảnh báo về password môi trường:** mẫu lab dùng `PGPASSWORD` được đọc từ secret file để `psql` kết nối. Giá trị này tồn tại tạm trong environment của tiến trình bên trong container và có thể bị quan sát bởi chủ thể có quyền phù hợp; production nên dùng secret manager hoặc `PGPASSFILE` với file permissions đúng chuẩn libpq, kèm một migration user riêng. Không in password vào logs hoặc chạy shell tracing.

### 11.5 Preflight: xác nhận đúng Engine và project

```bash
docker context show
docker version
docker compose version
docker compose config --quiet
docker compose config --services
docker compose ps -a
```

Các lệnh này phục vụ **đúng thư mục lab**. `config --quiet` kiểm tra model mà không in bản cấu hình đã nội suy, giảm nguy cơ đưa thông tin nhạy cảm vào logs. Trên lab mới, `ps -a` thường không có container thuộc project.

Nếu project `schema-migration-lab-009` đã tồn tại trên Engine bạn chọn, **dừng và dùng một tên mới riêng**; không xóa đối tượng của người khác. Nếu CLI đang kết nối Engine từ xa, mounts/volumes thuộc phía daemon; thao tác có thể ảnh hưởng server không phải laptop.

### 11.6 Khởi động DB trước

Với Compose CLI hỗ trợ `--wait`:

```bash
docker compose up -d --wait db
docker compose ps
```

`--wait` có ý nghĩa chờ trạng thái running/healthy theo khả năng Compose CLI; nếu phiên bản không hỗ trợ, dùng `docker compose up -d db` rồi quan sát `docker compose ps` hoặc health state cho đến khi DB healthy. **Không chỉ dựa vào `pg_isready` để chứng minh credentials và schema đã đúng**: đây chỉ là kiểm tra mức DB listener.

Nếu image chưa được pull hoặc secret file không tồn tại, khởi động có thể thất bại. Không thay password thật từ production để “chạy cho qua”.

### 11.7 Chạy migration đúng một lần theo quy trình release

Sau khi DB đã healthy:

```bash
docker compose --profile ops run --rm --no-deps migrate
```

Ý nghĩa:

- `run` tạo **one-off container** dựa trên service `migrate`, không khởi động API replicas.
- `--rm` xóa container one-off sau khi hoàn tất, **không xóa database volume hay schema history**.
- `--no-deps` không khởi động lại dependencies theo lệnh này; DB đã được khởi động trước.
- Exit code của `psql` được truyền ra theo cách shell `exec` kết thúc; với `ON_ERROR_STOP=1`, lỗi SQL làm job thất bại thay vì tiếp tục các statement còn lại.
- `migrate` có cùng network với DB để truy cập hostname `db`.

**Chỉ tiếp tục bước kế tiếp nếu lệnh này exit code 0.** Nếu lỗi, đọc log/SQL, tìm nguyên nhân, không chạy `reader` hoặc API release mới theo thói quen.

### 11.8 Chạy verification như một release gate riêng

```bash
docker compose --profile ops run --rm --no-deps verify
```

Nếu bảng và version ledger tồn tại đúng theo điều kiện ví dụ, stdout dự kiến:

```text
schema-verification=PASS
```

Nếu query trả `fail` hoặc `psql` lỗi, shell trả mã thất bại; **không triển khai app**. Lưu ý verification trong lab mới chỉ kiểm tra tên bảng và ledger version, chưa kiểm tra đầy đủ column types, constraints, checksum hoặc số liệu nghiệp vụ. Production cần verification phù hợp schema thật.

### 11.9 Khởi động hai replicas mô phỏng ứng dụng

Chỉ khi migration và verification PASS:

```bash
docker compose up -d --scale reader=2 reader
docker compose ps
docker compose logs --tail=50 reader
```

Nếu DB vẫn healthy và bảng tồn tại:

- Compose chạy **hai containers** của service `reader`.
- Mỗi container chỉ thực hiện `SELECT COUNT(*) FROM public.customers`, in kết quả rồi `sleep` để tiếp tục tồn tại.
- Không container nào chạy `CREATE`/`ALTER`/`DROP`.
- Tên host/địa chỉ container được Docker cấp động, không hardcode.
- Logs dự kiến chứa `schema-read-ok; rows=0` nếu chưa có dữ liệu.

**Quan trọng:** `reader` ở đây chỉ là *mô phỏng ứng dụng*, không chạy HTTP server và không có readiness thật. Nó chứng minh rằng **số lượng replicas độc lập với số lần migration**. Với API thực tế, thay `reader` bằng image ứng dụng và command server-only; migration vẫn nằm ở bước phát hành riêng.

### 11.10 Thử chạy lại migration sau khi đã apply

Trong **lab stateless** đã tạo, có thể chạy lại một lần để quan sát ledger:

```bash
docker compose --profile ops run --rm --no-deps migrate
docker compose --profile ops run --rm --no-deps verify
```

Migration `001` được thiết kế để bỏ qua phần tạo bảng nếu ledger đã có version. Đây là **bài học về idempotent replay**. Đừng suy ra mọi migration production đều chạy lại an toàn: script có data changes, nontransactional DDL hoặc external side effects có thể không idempotent.

### 11.11 Quan sát mà không in credentials

```bash
docker compose ps -a
docker compose logs --tail=50 db
docker compose logs --tail=50 reader
docker volume ls
```

`docker compose run --rm migrate` xóa container one-off sau chạy, nên **không nhìn thấy container migrate còn Exited(0)** là hành vi bình thường của lab. Bằng chứng durable hơn nằm trong **schema_migrations ledger** và báo cáo job của pipeline, không phải việc giữ một container đã kết thúc.

Không paste raw `docker inspect` hoặc `docker compose config` không có `--quiet` lên issue công khai: output có thể chứa environment, đường dẫn secret, network topology và metadata nhạy cảm.

### 11.12 Dọn môi trường lab

Trong đúng thư mục đã xác minh:

```bash
docker compose down
```

Lệnh dừng/gỡ containers và mạng thuộc project theo cơ chế hỗ trợ; **named volume `db_data` thông thường vẫn còn**. Nếu muốn xóa dữ liệu DB của **lab riêng** sau khi kiểm tra không có gì cần giữ:

```bash
# CHỈ lab. Lệnh này có thể xóa dữ liệu trong volumes.
docker compose down --volumes
```

Không bao giờ dùng `down --volumes` như bước cleanup mặc định của migration production. **Volume không phải backup**; trước khi thử những thay đổi có thể xóa dữ liệu, phải có backup/restore plan phù hợp.

## 12. Bài lab B: thay đổi schema tương thích với app cũ

**Mục tiêu:** mở rộng ví dụ khách hàng bằng một cột nullable mà không buộc các replicas đang chạy phải cập nhật cùng thời điểm. Thực hành khái niệm để thiết kế release mới; không sửa file SQL version `001` đã apply.

### 12.1 Tạo migration version mới

Trong **project lab** tạo `migrations/002_add_display_name.sql`:

```sql
BEGIN;

SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '60s';

DO $lock$
BEGIN
  IF NOT pg_try_advisory_xact_lock(24009, 1) THEN
    RAISE EXCEPTION 'migration lock is already held';
  END IF;
END
$lock$;

DO $migration$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM public.schema_migrations WHERE version = '002'
  ) THEN
    ALTER TABLE public.customers
      ADD COLUMN display_name text;

    INSERT INTO public.schema_migrations (version) VALUES ('002');
  END IF;
END
$migration$;

COMMIT;
```

Cột `display_name` cho phép `NULL` nên các câu SQL cũ chỉ đọc `id/email/created_at` vẫn có thể tiếp tục hoạt động. Nhưng đây **chưa đủ** để khẳng định app cũ và mới tương thích: cần xem mọi query, ORM mapping, serialization, trigger và quy tắc dữ liệu thực tế.

### 12.2 Chạy qua một job versioned riêng

Trong hệ thống thật, bạn sẽ gắn lệnh migrator vào **đúng artifact release version 002** và pipeline đảm bảo chỉ chạy một lần theo điều kiện đã duyệt. Để thử riêng trên lab, có thể tạo một Compose override cho `migrate.command` trỏ tới `002_add_display_name.sql` hoặc chạy `psql` với file thứ hai qua một job có quyền phù hợp.

Không được lặng lẽ thay `001_create_customers.sql` rồi vẫn giữ version `001`. Nếu tool production có checksum, thay source cũ có thể gây mismatch và chặn deploy.

### 12.3 Thử nghiệm tương thích

Trước khi cho API mới đọc `display_name`:

1. Apply migration `002` qua một runner, không chạy ở hai replicas.
2. Verify cột mới tồn tại và tên/kiểu đúng.
3. Kiểm tra các replicas cũ vẫn thực hiện được các query cũ.
4. Deploy app mới hỗ trợ cột mới và fallback theo yêu cầu.
5. Backfill dữ liệu thật theo batch nếu cần.
6. Chỉ contract/xóa cột cũ ở một release khác sau khi hết cửa sổ rollback.

**Đừng thêm `NOT NULL` hoặc xóa cột cũ ngay** khi chưa chứng minh dữ liệu đã được điền đủ và mọi ứng dụng sử dụng schema mới.

## 13. CI/CD và quản trị release: biến migration thành một gate bắt buộc

### 13.1 Luồng CI/CD đề xuất

Một pipeline có thể định nghĩa các stages:

```text
01 Build + unit tests
02 Static analysis / dependency & image scan
03 Migration plan review + database compatibility checks
04 Backup readiness / release lock / approval
05 Apply schema migration (exact versioned artifact)
06 Verify schema version + data invariants
07 Rollout application replicas
08 Smoke tests + monitor error rate/locks/lag
09 Contract later (separate reviewed release)
```

Điều kiện **fail closed**: nếu stage 05 hoặc 06 thất bại, **không chạy stage 07**. Không “cho qua” migration fail vì API container vẫn có thể start.

### 13.2 Script shell minh họa cho lab

Trong thư mục lab, có thể dùng các lệnh:

```bash
set -eu

docker compose config --quiet
docker compose up -d --wait db
docker compose --profile ops run --rm --no-deps migrate
docker compose --profile ops run --rm --no-deps verify
docker compose up -d --scale reader=2 reader
docker compose ps
```

Với `set -e`, script sẽ dừng khi một lệnh trả status lỗi theo quy tắc shell trong ngữ cảnh này. Tuy vậy, đây mới là **script minh họa trên Engine lab**, chưa có cơ chế acquire release lock tập trung, approval, backup status, timeout tổng, metrics gate hay audit đầy đủ của production.

**Không dùng script này để thử migration trên database production.** Người triển khai cần nhập đúng context và credentials qua secret manager, xác minh DB target, chọn đúng phiên bản và có runbook phục hồi.

### 13.3 Một database đích, nhiều pipelines

Nếu hai pipeline cùng nhắm database `orders-prod`:

```mermaid
flowchart LR
    P1["Pipeline A: release v15"] --> LOCK["Release lock theo DB target"]
    P2["Pipeline B: release v16"] --> LOCK
    LOCK --> DBLOCK["DB migration lock/tool coordination"]
    DBLOCK --> MIG["One active migration stream"]
    MIG --> VERIFY["Verify + update schema history"]
    VERIFY --> DEPLOY["Rollout ứng dụng đúng version"]
```

Cần tránh để pipeline v16 apply schema trong khi pipeline v15 đang chuẩn bị rollout app không tương thích. **DB lock** ngăn một số thao tác DDL chạy đồng thời, nhưng không thay **release ordering và compatibility checks** giữa hai phiên bản khác nhau.

Có thể khóa theo environment/DB/schema/tenant. Khi job timeout, cần bảo đảm lock được giải phóng theo cách hệ thống thực thi; không tự xóa lock record thủ công khi chưa xác định chủ sở hữu.

### 13.4 Quyền migration và quyền ứng dụng nên tách

Ví dụ ma trận quyền:

| Identity | Quyền cần | Tránh cấp |
| --- | --- | --- |
| **Migration principal** | DDL phù hợp schema, đọc/ghi migration history, có thể cần DML cho backfill | Superuser toàn cluster nếu không cần; credential dài hạn phát tán cho API |
| **API runtime principal** | `SELECT/INSERT/UPDATE/DELETE` trên bảng/sequence cần thiết theo chức năng | `CREATE/ALTER/DROP` trên toàn schema theo mặc định |
| **Read-only analytics** | Quyền đọc giới hạn | DDL, quyền ghi/truy cập data nhạy cảm không cần |
| **CI/CD validator** | Kiểm tra model/source/image bằng fixture | Production DB credentials trên PR không đáng tin |
| **Release operator** | Khởi chạy job đã phê duyệt và xem trạng thái phù hợp | Quyền root/cluster admin rộng hơn yêu cầu |

Bài lab dùng cùng `appuser` để đơn giản hóa và **không mô phỏng đầy đủ nguyên tắc least privilege**. Trong production, hãy tạo **migration DB role riêng** và hạn chế credential ở bước release. Không mount Docker socket/secret DDL vào API replicas.

### 13.5 Image digest và migration script phải cùng phiên bản

Nên xác định:

- Release ID, Git commit, image digest của app.
- Image/script digest hoặc checksum của migrator.
- Current DB schema version trước migration.
- Target schema version và supported application version range.
- Kết quả từng migration, verification và actor.
- Thời điểm cutover, logs và metrics.

Không dùng tag trôi như `latest` làm bằng chứng hai môi trường đã chạy cùng migration file. Một image được build lại từ source có thể khác nếu base/dependencies thay đổi. Với BuildKit/registry, cần quy trình build reproducible/provenance theo mức assurance mong muốn.

## 14. Observability: biết lúc nào migration thật sự hoàn thành

### 14.1 Chỉ exit 0 chưa đủ cho production

Exit code giúp quyết định có thể tiếp tục rollout, nhưng chất lượng migration còn phụ thuộc:

- Bảng version history chứa target version đúng, checksum hợp lệ.
- Schema objects/columns/indexes/constraints có đặc điểm mong đợi.
- Các data invariants sau backfill đạt.
- Không có lock wait/blocked transactions còn bất thường.
- Replication lag, CPU, memory, disk/WAL và số connections trong ngưỡng.
- API cũ vẫn hoạt động trong giai đoạn expand.
- App mới smoke test được sau rollout.

Ví dụ query hậu điều kiện ở lab chỉ kiểm tra bảng `customers` và ledger version `001`. Trong production, verification phải được xây cho schema và dữ liệu thực.

### 14.2 Chỉ số cần thu

| Tín hiệu | Nguồn quan sát | Ý nghĩa |
| --- | --- | --- |
| Migration start/finish/exit code | CI job, migrator logs | Xác định phiên bản đã apply và thời điểm |
| Schema version/checksum | Migration tool history | Phát hiện missing/mismatch/drift |
| Lock wait / active locks | PostgreSQL/system DB monitoring | DDL đang block hoặc bị block |
| Transaction duration | DB metrics | Phát hiện migration/backfill quá lâu |
| Replication lag/WAL | DB metrics | Tác động lên replicas và recovery |
| Backfill progress | Job metrics/ledger | Có checkpoint/resume hay không |
| API 5xx/latency | App/APM | Xem compatibility khi rollout |
| Container restarts | Docker Engine/Compose metrics | Startup loop không nên chạy lại DDL |
| Disk/CPU/memory/PIDs | Host/cgroup metrics | Nguồn tài nguyên có thể chặn migration |
| Data integrity checks | SQL/assertions/test | Xác minh hậu điều kiện nghiệp vụ |

### 14.3 Log an toàn

Migration logs cần đủ thông tin để debug: version, statement group, duration, DB target **không nhạy cảm**, result/error code. Nhưng tránh:

- Password, bearer token, connection URL chứa credential.
- Nội dung dữ liệu cá nhân từ bảng trong logs.
- Raw `docker compose config` đã nội suy hoặc `docker inspect` có environment secrets.
- SQL query với giá trị nhạy cảm không được redacted.
- Dump database đính kèm ticket công khai.

Không bật `set -x` trong pipeline có secret. Sử dụng database role scope hẹp, môi trường CI được bảo vệ và retention có kiểm soát.

## 15. Các sự cố thường gặp và hướng chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Ba replicas đều log “migrating database” | DDL nằm trong startup command/image | Chuyển sang migration job riêng; API chỉ start server |
| `duplicate column` hoặc `relation already exists` | Race, ledger thiếu, manual drift hoặc script không idempotent | Xem current schema/version, lock và lịch sử; không skip lỗi mù |
| Migration tool báo checksum mismatch | File migration đã apply bị sửa | Giữ file cũ bất biến, tạo migration sửa chữa mới theo quy trình |
| Job bị block rất lâu trên `ALTER TABLE` | DDL lock wait do transaction khác | Kiểm tra active sessions/locks, timeout và maintenance window |
| `CREATE INDEX CONCURRENTLY` lỗi trong transaction | PostgreSQL không cho chạy lệnh đó trong transaction block | Tách migration với chiến lược/transaction policy tương thích |
| Migration trả 0 nhưng bảng không đúng | Verification thiếu, tool/script bỏ qua bước, drift | Bổ sung post-condition/schema comparison và fail gate |
| Migration đã chạy nhưng API cũ lỗi | Thay đổi schema không tương thích ngược | Dùng expand–migrate–contract, rollback app theo compatibility |
| App mới lỗi vì thiếu cột | API rollout trước khi migration/verify xong | Chặn deploy ở release gate, kiểm tra target version |
| `depends_on service_completed_successfully` không chạy lại job ở release mới | One-shot container/state và thao tác Compose khác mong đợi | Quản lý migration bằng pipeline/version ledger, không chỉ startup dependency |
| Migration job chạy lại sau retry | Retry policy/CI double submit/restart job | DB lock, history/checksums, idempotency, audit |
| Hai pipelines apply khác version cùng DB | Không có release serialization | Khóa theo DB target, release order và compatibility gate |
| App mất quyền chạy DDL sau khi tách role | App startup vẫn còn logic migration | Loại bỏ DDL khỏi command API, chỉ cấp DML cần thiết |
| API báo lỗi auth sau release | Secret/DB role, credential scope sai | Kiểm tra secret manager và quyền theo kênh bảo vệ |
| Chạy `docker compose run migrate` nhưng DB chưa sẵn sàng | Không có health gate hoặc đã dùng `--no-deps` quá sớm | Start/check DB healthy trước, xem logs và TCP/auth |
| Migration SQL lỗi nhưng script tiếp tục | Không bật error-stop của client hoặc bỏ qua exit code | `psql -v ON_ERROR_STOP=1`, shell fail-fast, release gate |
| Data backfill rất lâu, ảnh hưởng traffic | Transaction lớn, I/O, WAL và lock pressure | Chuyển batch, checkpoint, rate limit và quan sát DB |
| Backfill chạy trùng gây duplicate writes | Job có nhiều replicas hoặc không có lease/lock | Single writer, idempotency key và khóa trên dữ liệu |
| DB migration fail giữa chừng | Partial effects, nontransactional DDL, external side effects | Xác định đã commit gì trước khi retry/fix-forward |
| Rollback image nhưng lỗi schema vẫn còn | DB schema không rollback cùng container | Compatibility design, migration plan, restore/fix-forward |
| `docker compose down --volumes` làm mất DB lab | Xóa named volume chứa dữ liệu | Chỉ dùng cho lab đã kiểm tra, production phải có backup |
| Schema history nói đã apply nhưng bảng mất | Schema drift/manual deletion/corruption | Dừng release, phục hồi/analyze; không chỉnh ledger cho qua |
| Healthcheck PostgreSQL healthy nhưng migration không nối được | `pg_isready` chưa xác minh credential hoặc network | Kiểm tra PGHOST/PGUSER/secret/cấu hình kết nối |
| App replica crash khi thiếu schema | Code app không fail readiness có kiểm soát | Schema compatibility check, readiness và tách migration |
| PostgreSQL advisory lock không chặn job khác | Job khác dùng lock key khác/không dùng advisory lock | Thống nhất lock protocol; DB/tool/history là lớp bảo vệ |
| Migration bị OOM/timeout | Batch quá lớn, memory/CPU limits không phù hợp | Resource sizing, timeout plan, metrics và chia nhỏ công việc |
| Migrator bị chạy từ PR không đáng tin | CI cấp credentials production sai sự kiện | Protected branches/approval, không cấp secrets cho untrusted jobs |

### 15.1 Quy trình 8 bước khi migration fail

1. **Dừng rollout app mới**, giữ trạng thái app cũ nếu còn tương thích.
2. Xác nhận **đúng database/environment** và release artifact; tránh chạy lại trên DB nhầm.
3. Đọc exit code, logs, version history, active locks và transaction state qua kênh được cấp quyền.
4. Xác định failure thuộc **connection/auth, SQL syntax, lock, schema drift, data invariant, timeout** hay vấn đề tài nguyên.
5. Phân biệt migration **đã rollback atomically** hay đã có partial effects.
6. Quyết định retry, sửa bằng migration mới, fix-forward hoặc restore theo runbook; không xóa schema_history tùy tiện.
7. Chạy verification đầy đủ, smoke test app cũ/mới theo ma trận tương thích.
8. Chỉ tiếp tục rollout sau khi owner phê duyệt và có bằng chứng kết quả.

## 16. Checklist triển khai migration có kiểm soát

### Trước khi migration

- [ ] App replicas không chứa DDL/migration command trong startup path.
- [ ] Có migration job/CI stage **riêng, chạy khi được chỉ định**.
- [ ] Đã biết database/schema/tenant đích và xác minh đúng environment.
- [ ] Migration files có version, immutable source và kiểm tra checksum theo chính sách.
- [ ] Có schema history đáng tin để nhận diện đã apply/chưa apply.
- [ ] Có release lock và DB-side coordination phù hợp, nhất là khi có nhiều pipelines.
- [ ] Có plan compatibility với app cũ và mới trong rolling deploy.
- [ ] DDL được review về lock, transaction support, timeout và bảng lớn.
- [ ] Data backfill lớn tách thành batch/checkpoint/idempotent job khi cần.
- [ ] Backup/restore được chuẩn bị và thử nghiệm ở mức phù hợp.
- [ ] DB role migrator tách khỏi runtime role, credentials có scope/TTL phù hợp.
- [ ] Image/script digest của migrator và app gắn cùng release record.
- [ ] Có go/no-go criteria, operator và quy trình incident response.

### Khi thực thi

- [ ] Chỉ một migration stream được phép apply trên một DB mục tiêu.
- [ ] Pipeline kiểm tra exit code, **không bỏ qua lỗi**.
- [ ] Không có lệnh thủ công chạy DDL đồng thời ngoài quy trình.
- [ ] Theo dõi lock duration, errors, replication lag, disk/WAL và tài nguyên.
- [ ] Không in secrets hoặc dữ liệu người dùng trong CI/job logs.
- [ ] Migration failure **chặn rollout**, không auto-scale API để thử lại.
- [ ] Verification checks schema version và những invariants cần thiết.
- [ ] Có dấu vết audit: ai, khi nào, version nào, kết quả gì.

### Sau migration và rollout

- [ ] App cũ còn hoạt động nếu đang giai đoạn expand.
- [ ] App mới chỉ được deploy khi schema verification PASS.
- [ ] Các replicas dùng runtime account không có quyền DDL không cần thiết.
- [ ] HTTP/jobs/database queries được smoke test và metric ổn định.
- [ ] Rollback plan không giả định database tự rollback theo image.
- [ ] Contract/drop schema cũ được lập lịch **ở release sau** khi đủ điều kiện.
- [ ] Schema drift/migration checksum được monitor qua quy trình phù hợp.
- [ ] Database backup/restore vẫn khả dụng sau khi thay đổi.

## 17. Tình huống thiết kế để tự luyện

### Tình huống A — Ba replicas cùng gọi Alembic

Một API Python chạy ba replicas, Dockerfile dùng `CMD alembic upgrade head && gunicorn...`. Khi deploy, hai replicas báo lỗi migration và một replica chạy.

**Phân tích cần có:**

- Vì sao mỗi replica đều gọi migrator?
- Hệ thống có dùng bảng `alembic_version` hay lock tương ứng chưa?
- Có cần dừng app cũ khi migration expand tương thích ngược không?
- Thiết kế lệnh migrator riêng trong CI và command app-only.
- Xác định cách test schema history và smoke test sau khi migration PASS.

### Tình huống B — Đổi tên cột nhưng vẫn còn app cũ

Một release định rename `full_name` thành `display_name` ngay, trong khi rollout app mới cần 10 phút và app cũ vẫn truy vấn `full_name`.

**Phân tích cần có:**

- Vì sao migration **đúng một lần** vẫn có thể gây lỗi?
- Thiết kế expand (thêm field), code chuyển tiếp, data backfill và contract ở release sau.
- Khi rollback app về bản cũ, database schema phải ở trạng thái nào?
- Nghiệm thu dữ liệu và cách biết tất cả replicas cũ đã ngừng.

### Tình huống C — Backfill một bảng hàng triệu dòng

Migration SQL chạy `UPDATE` cả bảng trong một transaction, gây replication lag và request timeout.

**Phân tích cần có:**

- Số hàng/lock/WAL/timeout ảnh hưởng tới API như thế nào?
- Tách schema expand khỏi backfill data job.
- Thiết kế batch, checkpoint, idempotency và rate limit.
- Theo dõi những metrics nào để quyết định tiếp tục/dừng?

### Tình huống D — Migration runner có quyền superuser toàn cluster

Một container API bị xâm nhập và dùng credential DB có quyền `DROP TABLE` vì team gắn migration vào startup.

**Phân tích cần có:**

- Cách tách migration identity và runtime identity.
- Secret manager cấp credential ngắn hạn cho CI job như thế nào?
- Những quyền SQL tối thiểu nào app thực sự cần?
- Tại sao Docker network isolation một mình không đủ bảo vệ database?

## 18. Câu hỏi tự kiểm tra

1. **Vì sao không chạy migration trong `CMD` của mọi API replica?** Vì scale/restart/redeploy có thể kích hoạt DDL đồng thời, gây race, lock contention, startup failure và cấp quyền DDL quá rộng.
2. **Một app chạy duy nhất một replica có nên buộc DDL vào startup vĩnh viễn không?** Không nên nếu muốn release/restart được kiểm soát; tách migration giúp có gate, audit và chuẩn bị khi scale.
3. **One-shot migration job khác application replica thế nào?** Job thay đổi DB theo release, có exit status và điều phối riêng; replica chỉ phục vụ request/work.
4. **`depends_on` có tự bảo đảm migration chỉ chạy một lần cho mỗi release không?** Không. Nó là điều phối startup theo model, không phải global release ledger.
5. **`service_completed_successfully` dùng được cho gì?** Chờ một one-shot job kết thúc exit 0 theo khả năng Compose; không thay DB lock/history/verification.
6. **Tại sao cần bảng schema history?** Để biết revision nào đã apply, tránh chạy nhầm và đối chiếu trạng thái DB.
7. **Tại sao cần checksum migration?** Để phát hiện file migration đã apply bị thay đổi sau release.
8. **Advisory lock có tự chặn mọi DDL trên PostgreSQL không?** Không. Chỉ những tiến trình tuân thủ lock protocol tương ứng.
9. **Transaction-scoped advisory lock giữ đến khi nào?** Đến COMMIT/ROLLBACK của transaction liên quan.
10. **Nếu job chạy nhiều transactions, `pg_try_advisory_xact_lock` có khóa toàn job không?** Không; cần cơ chế khóa phù hợp xuyên các transaction hoặc job.
11. **`IF NOT EXISTS` có thay schema versioning không?** Không; nó có thể che drift và không kiểm chứng dữ liệu.
12. **PostgreSQL có cho `CREATE INDEX CONCURRENTLY` trong transaction block không?** Không; phải thiết kế migration phù hợp đặc tính lệnh.
13. **Vì sao nên dùng `psql -v ON_ERROR_STOP=1` trong job?** Để lỗi SQL làm client dừng và trả exit status thất bại cho release gate.
14. **Nếu migration fail, bước deploy app mới nên làm gì?** Dừng, thu bằng chứng, xác minh DB và xử lý lỗi trước khi rollout.
15. **Migrate schema xong rồi rollback container có tự rollback DB không?** Không. Database state là tài nguyên dùng chung có vòng đời riêng.
16. **Expand–migrate–contract giúp gì?** Duy trì tương thích app cũ/mới trong rollout và tách thời điểm loại bỏ schema cũ.
17. **Khi đổi tên cột, vì sao không nên drop cột cũ ngay?** App cũ vẫn có thể đọc/ghi cột đó trong giai đoạn chuyển đổi.
18. **Backfill lớn có nên chạy một transaction hàng triệu hàng không?** Không mặc định; phải đánh giá locks, WAL, rollback, batching và checkpoint.
19. **Chạy migrator hai lần có luôn an toàn nếu lần đầu thành công?** Không; chỉ an toàn khi migration framework/script có idempotency và history đúng.
20. **Vì sao hai pipelines cùng DB vẫn nguy hiểm dù mỗi pipeline chạy một job?** Có thể chạy cùng lúc hoặc apply hai versions sai thứ tự; cần release serialization và DB coordination.
21. **`pg_isready` có chứng minh app có quyền query schema mới không?** Không. Nó chủ yếu cho biết DB có thể nhận kết nối theo mức probe.
22. **Vì sao API runtime không nên có quyền `ALTER/DROP`?** Giảm blast radius khi app bị compromise và ngăn DDL bất ngờ.
23. **Named volume có thay database backup không?** Không; host failure/xóa/corruption vẫn có thể làm mất dữ liệu.
24. **Một migration exit 0 có chứng minh hậu điều kiện dữ liệu đúng không?** Không; cần schema/data verification.
25. **Lab chạy hai reader replicas nhưng chỉ một migration job chứng minh điều gì?** Migration là bước release riêng, số replicas không nhân số lần DDL.
26. **Vì sao script SQL version `001` không được sửa sau khi apply?** Làm mất khả năng kiểm chứng lịch sử giữa môi trường và có thể gây checksum mismatch.
27. **Nếu table đã tồn tại nhưng schema_history thiếu version, phải làm gì?** Điều tra drift và trạng thái DB, không cưỡng ép ledger cho qua.
28. **Khi dependency DB mất kết nối sau startup, migration job có giúp app reconnect không?** Không; resilience là trách nhiệm runtime app.
29. **Ở release nhiều tenants, có thể chạy cùng một migration trên tất cả tenants không kiểm soát không?** Không; phải xác định mục tiêu, concurrency, error handling, audit và rollout strategy.
30. **Điều gì quyết định thời điểm contract/drop cột cũ?** Xác minh dữ liệu/backfill, không còn app cũ, cửa sổ rollback và phê duyệt release.
31. **Một SQL transaction có rollback được API call bên ngoài không?** Không. Side effects ngoài DB cần xử lý riêng.
32. **Câu hỏi quan trọng nhất trước khi chạy DDL trên production là gì?** Đúng DB/schema mục tiêu, đúng release artifact, backup/compatibility/lock sẵn sàng và có người chịu trách nhiệm không?

**Ghi nhớ:** Migration là **thay đổi trạng thái dùng chung của database**, không phải một bước khởi động bình thường của từng container. Hãy **build một artifact đã kiểm thử → chạy migration job riêng có version/lock/quyền phù hợp → xác minh schema → mới rollout các replicas ứng dụng chỉ chạy server/worker**. Thiết kế **expand–migrate–contract** giúp app cũ và mới cùng hoạt động trong giai đoạn chuyển tiếp. Kể cả khi migrator chỉ chạy một lần, vẫn phải quản lý transaction/DDL locks, backfill, schema drift, secrets, backup/rollback, release ordering và giám sát. **Không dùng thêm replicas để “chạy lại migration” và không coi container restart là cơ chế cập nhật schema.**

