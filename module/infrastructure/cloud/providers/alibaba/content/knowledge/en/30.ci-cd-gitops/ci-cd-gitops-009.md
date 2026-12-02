# Phối hợp database migration với phát hành ứng dụng trên Alibaba Cloud

## 1. Mục tiêu và bối cảnh

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud: tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu, container, serverless, sự kiện, giám sát và chi phí. Ở chương **CI/CD và GitOps**, việc phát hành ứng dụng chỉ an toàn khi **cấu trúc dữ liệu và mã ứng dụng tương thích trong toàn bộ quá trình chuyển phiên bản**. Bài này giải thích cách phối hợp database migration với release trên **ApsaraDB RDS for MySQL**, ứng dụng **Java/Spring Boot** triển khai bằng **ECS** hoặc **Container Service for Kubernetes (ACK)**, có thể kết hợp **ACK One GitOps/Argo CD**, **Data Management (DMS)** và các công cụ versioned migration như **Flyway/Liquibase**.

Sau bài học, người học có thể:

1. Phân biệt **schema migration**, **data migration/backfill**, **application release** và **database backup/restore**.
2. Giải thích vì sao rolling deployment, blue/green và GitOps reconciliation làm nhiều phiên bản ứng dụng cùng truy cập một schema.
3. Thiết kế chuỗi **expand → migrate/backfill → contract** có kiểm soát cho thay đổi cột, index, ràng buộc và dữ liệu.
4. Triển khai migration có phiên bản bằng Flyway hoặc Liquibase, tránh để mỗi pod tự thay schema khi khởi động.
5. Tách các bước **preflight**, **database migration**, **application rollout**, **canary**, **postcheck** và **cleanup** trong CI/CD hoặc GitOps.
6. Đánh giá lock/metadata lock, replication lag, thời gian chạy DDL, backup/PITR, đặc thù MySQL DDL không luôn rollback được và phương án DMS lock-free change.
7. Xử lý lỗi hoặc rollback ứng dụng mà vẫn bảo vệ dữ liệu do phiên bản mới đã ghi.

**Tình huống xuyên suốt:** `order-service` chạy Spring Boot, có nhiều pod trong ACK phía sau ALB, ghi đơn hàng vào RDS MySQL và hóa đơn lên OSS. Nhóm muốn đổi cột `customer_name` thành `recipient_name`. Nếu xóa hoặc đổi tên cột ngay rồi triển khai ứng dụng mới, các pod phiên bản cũ còn nhận request có thể lỗi SQL, trong khi rollback image mới về image cũ cũng không khôi phục schema. Thiết kế đúng cần duy trì các hợp đồng dữ liệu trong thời gian chuyển tiếp.

## 2. Vì sao database migration khác application deployment?

**Application release** đưa artifact mới (JAR, container image, manifest) vào runtime. **Database migration** thay đổi trạng thái dữ liệu bền vững dùng chung bởi nhiều phiên bản ứng dụng. Deployment có thể đảo về image cũ tương đối nhanh; schema và dữ liệu đã biến đổi có thể khó hoặc không thể đảo về mà không mất những bản ghi mới.

| Thành phần | Ví dụ | Có thể revert bằng Git không? | Rủi ro |
| --- | --- | --- | --- |
| Application code | Spring Boot v2 đọc thêm cột mới | Có thể checkout/roll back image, nhưng phải xét schema hiện tại | Image cũ không hiểu schema đã bị contract |
| Kubernetes manifests | Deployment tăng replica và image tag | Có thể sync commit trước | Rollback manifests không chạy ngược migration SQL |
| Schema DDL | `ADD COLUMN`, `DROP COLUMN`, `ALTER TABLE` | Không tự động | Lock, rebuild table, khác biệt phiên bản DB |
| Data migration | Backfill triệu dòng, chuyển đổi kiểu/định dạng | Thường không đơn giản | Mất thông tin, update trùng, độ lệch bản ghi |
| Backup/restore | Snapshot/backup RDS và binlog | Phục hồi theo phương pháp riêng, phụ thuộc thời gian/engine | Có thể bỏ mất các giao dịch phát sinh sau điểm khôi phục |

Trong **rolling update**, ví dụ có 6 pod v1 và controller thay lần lượt bằng pod v2, **v1 và v2 cùng đọc/ghi RDS** trong vài phút hoặc lâu hơn nếu readiness/progressive rollout bị chặn. Với **blue/green**, hai môi trường có thể cùng đọc/ghi database chung trong lúc cắt traffic. Với **canary**, một phần nhỏ traffic đi vào v2 trong khi đa số vẫn ở v1. Với **GitOps**, Argo CD đồng bộ image và manifests theo Git, nhưng việc revert manifest không suy ra dữ liệu bền vững tự quay về mốc cũ.

### 2.1. Sơ đồ mối liên hệ

```mermaid
flowchart LR
  Git["Git: app code + migration scripts + deploy manifests"] --> CI["CI: build / tests / image scan"]
  CI --> Registry["Container Registry / immutable image"]
  CI --> CD["Release approval / GitOps revision"]
  CD --> Migrator["One-off DB migration (schema expand)"]
  Migrator --> RDS[("ApsaraDB RDS MySQL")]
  Migrator --> Rollout["ECS rollout hoặc ACK/Argo CD sync"]
  Rollout --> V1["Pod v1 / instance cũ"]
  Rollout --> V2["Pod v2 / instance mới"]
  V1 --> RDS
  V2 --> RDS
  Rollout --> Obs["ARMS / CloudMonitor / RDS metrics"]
  Obs --> Gate{"Error, p95, DB health đạt?"}
  Gate -->|"Có"| Promote["Promote / complete"]
  Gate -->|"Không"| Pause["Pause rollout / rollback app / xử lý DB riêng"]
```

**Nguyên tắc:** migration và deployment có thứ tự, nhưng **cùng hướng tới tính tương thích**. Không chỉ cần chọn đúng thứ tự chạy scripts; schema phải phù hợp với tất cả versions có thể cùng tồn tại, kể cả bản được rollback về.

## 3. Từ vựng và phân loại thay đổi

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **DDL** | Thay đổi cấu trúc database | `ALTER TABLE orders ADD COLUMN recipient_name ...` |
| **DML** | Thay đổi rows/dữ liệu | `UPDATE orders SET recipient_name = customer_name ...` |
| **Schema migration** | Một thay đổi DDL có version và lịch sử | Flyway `V20261129_001__add_recipient_name.sql` |
| **Data migration / backfill** | Chuyển dữ liệu cũ sang cách biểu diễn mới | Copy tên khách từ cột cũ sang cột mới theo batch |
| **Expand** | Mở rộng schema nhưng giữ cái cũ hoạt động | Thêm cột nullable; thêm index |
| **Migrate** | Đổi logic đọc/ghi và chuyển dữ liệu | Dual write, backfill, chuyển feature flag |
| **Contract** | Xóa thành phần không còn dùng | Drop cột cũ sau khi không còn consumer |
| **Forward fix** | Sửa tiếp bằng một migration/version mới | Sửa lỗi dữ liệu mà không phục hồi toàn DB |
| **Compensation** | Bước nghiệp vụ bù khi không thể đảo transaction | Chuyển traffic, re-sync dữ liệu, hoàn tiền |
| **PITR** | Point-in-time recovery | Khôi phục RDS tới một mốc nằm trong backup window |

**Phân loại mức rủi ro sơ bộ:**

- **Additive:** thêm bảng/cột nullable/index; có thể tương thích nhưng vẫn có nguy cơ metadata lock, I/O và chi phí.
- **Behavioral:** thay đổi validation, dữ liệu ghi, enum hoặc ý nghĩa giá trị; có thể phá version cũ dù không đổi schema.
- **Transformative:** backfill lớn, đổi kiểu, tách bảng; cần chia batch, kiểm tra và khả năng tiếp tục.
- **Destructive:** drop column, rename column trực tiếp, xóa dữ liệu, siết `NOT NULL`; khó rollback và chỉ thực hiện sau cửa sổ tương thích.

Không đánh giá rủi ro chỉ từ độ ngắn của câu SQL. `ALTER TABLE ... DROP COLUMN` có thể rất nhanh hoặc tốn tài nguyên tùy MySQL version/engine, nhưng về mặt logic luôn mang tính phá hợp đồng với code còn dùng cột đó.

## 4. Ba bất biến khi phối hợp migration với release

### 4.1. Tương thích cả chiều trước và chiều sau

Giả sử:

- `App N−1`: version đang chạy.
- `App N`: version chuẩn bị triển khai.
- `Schema S0`: database hiện tại.
- `Schema S1`: schema sau bước expand.
- `Schema S2`: schema sau contract.

Điều kiện rollout thông thường:

| Kết hợp | Phải chạy được? | Lý do |
| --- | --- | --- |
| App N−1 + Schema S0 | Có | Trạng thái trước release |
| App N−1 + Schema S1 | **Có** | Pod cũ còn sống khi migration đã chạy |
| App N + Schema S1 | **Có** | Pod mới bắt đầu nhận traffic |
| App N + Schema S0 | Tùy chiến lược; tốt nhất có preflight hoặc startup gate | Nếu migration chưa hoàn tất không được chuyển traffic vào code cần cột mới |
| App N−1 + Schema S2 | **Không** nếu S2 xóa cột cũ | Chỉ contract sau khi rollback về N−1 đã hết hiệu lực |
| App N / N+1 + Schema S2 | Chỉ khi code không tham chiếu cột bị xóa | Contract cần release tương thích đã được triển khai trước |

**Quy tắc an toàn:** database expand trước khi bản mới phụ thuộc cột mới; database contract chỉ sau khi toàn bộ code còn cần schema cũ đã rời hệ thống **và** rollback plan không còn cần code đó.

### 4.2. Migration chỉ có một nguồn thực thi

Một app có 10 pod không nên để 10 tiến trình cùng cố `ALTER TABLE`. Flyway/Liquibase có cơ chế quản lý lịch sử và khóa migration, nhưng chạy migration ở startup mọi pod vẫn làm startup chậm, tăng coupling với database và gây lỗi hàng loạt khi gặp DDL dài.

Khuyến nghị cho production:

- Thực thi schema migration bằng **một** runner (CI job hoặc Kubernetes Job) có kiểm soát.
- Để ứng dụng Spring Boot runtime chạy với quyền DML tối thiểu, **không cấp quyền DDL** thường trực.
- Disable migration-on-startup trên app pod nếu đã dùng runner riêng.
- Nếu chọn DMS là nguồn thực thi DDL phức tạp, tránh lại chạy cùng DDL đó qua Flyway; vẫn ghi nhận thay đổi schema/version trong release ledger rõ ràng.

### 4.3. Có dấu vết, tiền điều kiện và hậu kiểm

Mỗi migration phải trả lời: **mã nào**, áp vào **database nào/region nào**, do **ai/role nào**, lúc nào, ảnh hưởng bao nhiêu rows, có lock hoặc replication lag không, và bằng chứng schema/dữ liệu đã đạt là gì?

Một release tốt có execution ID, image digest, Git commit, migration version/checksum, change ticket và các biểu đồ trước/sau. Lỗi cần chặn bước sau: migration không đạt thì **không rollout** code phụ thuộc migration.

## 5. Thiết kế expand → migrate → contract

Ví dụ muốn đổi từ `orders.customer_name` sang `orders.recipient_name` trên RDS MySQL. Giả sử:

```sql
-- Schema trước khi đổi; khóa chính và các cột khác chỉ minh họa.
CREATE TABLE orders (
  id BIGINT NOT NULL PRIMARY KEY,
  customer_name VARCHAR(255) NOT NULL,
  status VARCHAR(32) NOT NULL,
  created_at DATETIME(6) NOT NULL
);
```

Cách **không an toàn**:

```sql
-- Không triển khai trực tiếp khi pod cũ còn đọc/ghi customer_name.
ALTER TABLE orders CHANGE COLUMN customer_name recipient_name VARCHAR(255) NOT NULL;
```

Nếu v1 chạy `SELECT customer_name FROM orders`, phiên bản này có thể lỗi sau khi rename. Cũng không nên triển khai v2 chỉ hiểu `recipient_name` trước khi DDL chạy.

### 5.1. Bước A – Expand: thêm cột mới

Tạo một migration **chỉ thêm**:

```sql
-- V20261129_001__add_recipient_name.sql
ALTER TABLE orders
  ADD COLUMN recipient_name VARCHAR(255) NULL;
```

Sau bước này:

- App v1 vẫn đọc/ghi `customer_name` bình thường.
- Cột `recipient_name` tồn tại và cho phép NULL đối với rows cũ.
- App v2 có thể được triển khai với logic tương thích.
- Chưa đổi/xóa `customer_name`, chưa thêm ràng buộc `NOT NULL` cho cột mới.

Tùy bản MySQL 8.0, thao tác thêm cột có thể hỗ trợ thuật toán `INSTANT`; MySQL 5.7 và một số thay đổi khác cần rebuild/metadata locks. **Không mặc định additive DDL luôn an toàn dưới tải cao**: kiểm tra loại DDL và thuật toán được hỗ trợ trên bản RDS cụ thể.

### 5.2. Bước B – Deploy app v2: dual-write, đọc tương thích

Trong giai đoạn **mixed-version** (v1 + v2), v2 phải viết cả hai trường. Ví dụ câu SQL có tham số:

```sql
-- App v2 khi tạo đơn hàng.
INSERT INTO orders (id, customer_name, recipient_name, status, created_at)
VALUES (:id, :name, :name, :status, CURRENT_TIMESTAMP(6));

-- App v2 khi đổi người nhận; thực hiện đồng thời trong cùng transaction.
UPDATE orders
SET customer_name = :name,
    recipient_name = :name
WHERE id = :id;
```

Ở bước rollout ban đầu, **v2 tiếp tục coi cột cũ là nguồn đọc chính** trong khi v1 còn có thể cập nhật cột cũ. Tại sao? Nếu v1 cập nhật `customer_name` mà không biết `recipient_name`, cột mới có thể trở nên stale; đọc ưu tiên cột mới quá sớm là một lỗi logic. App v2 có thể có feature flag `readRecipientName=false` để đọc cột cũ, chỉ bật sau khi toàn bộ v1 ngừng ghi và backfill hoàn tất.

Ví dụ phương án đọc theo trạng thái release:

```text
Trong thời gian v1 + v2:
  readName(row) = row.customer_name
  writeName(value) = cập nhật customer_name và recipient_name cùng giao dịch

Sau khi toàn bộ v1 đã dừng và backfill/verify:
  readName(row) = COALESCE(row.recipient_name, row.customer_name)
  writeName(value) = cập nhật cả hai cột cho đến contract
```

Đây là **pseudocode**, không phải câu lệnh ứng dụng hoàn chỉnh. Với Spring Boot, có thể điều phối bằng feature flag/config hoặc code release riêng. Tránh bật/tắt flag không đồng bộ giữa các pods nếu điều đó làm dữ liệu mất nhất quán; thiết kế flag theo môi trường, version và giai đoạn migration.

### 5.3. Bước C – Chờ pod v1 rời hệ thống rồi backfill

Khi tất cả writer cũ đã ngừng (bao gồm worker, batch jobs, scheduled functions, canary cũ, admin script), chạy backfill theo batch:

```sql
-- Ví dụ trên một khoảng ID nhỏ trong môi trường lab.
-- Không dùng một UPDATE toàn bảng trên dữ liệu sản xuất lớn.
UPDATE orders
SET recipient_name = customer_name
WHERE recipient_name IS NULL
  AND id >= :from_id
  AND id < :to_id;
```

**Thiết kế job backfill production:**

1. Đọc primary-key range; giữ checkpoint `last_processed_id` trong bảng trạng thái hoặc job metadata.
2. Chạy mỗi batch 1.000–5.000 rows **là giá trị minh họa**; benchmark để chọn kích thước phù hợp.
3. Commit từng batch; kiểm tra số rows, thời gian, lock wait, IOPS, CPU, replica lag.
4. Chạy có giới hạn concurrency và backoff; dừng nếu DB chậm hoặc replica lag vượt budget.
5. Chỉ update rows mà cột mới chưa có dữ liệu (ví dụ `IS NULL`) để tránh ghi đè thay đổi mới từ ứng dụng.
6. Có thể chạy lại từ checkpoint hoặc chạy lại batch an toàn nếu job gián đoạn.
7. Khi backfill hoàn tất, kiểm tra dữ liệu theo toàn bảng và các sample ngẫu nhiên; không dựa chỉ vào log “Job succeeded”.

Nếu có giá trị mới vốn có thể NULL theo nghiệp vụ, **`recipient_name IS NULL` chưa đủ để phân biệt “chưa migrate” với “giá trị hợp lệ là NULL”**. Trong ví dụ này tên người nhận là bắt buộc; với dữ liệu khác cần marker/version hoặc quy tắc rõ ràng.

Truy vấn kiểm tra:

```sql
SELECT
  COUNT(*) AS total_rows,
  SUM(CASE WHEN recipient_name IS NULL THEN 1 ELSE 0 END) AS missing_new,
  SUM(CASE WHEN NOT (recipient_name <=> customer_name)
           THEN 1 ELSE 0 END) AS mismatched_values
FROM orders;
```

`<=>` là toán tử **null-safe equality** của MySQL. Điều kiện cho phép chuyển đọc sang cột mới là không còn writer cũ, các giá trị cần backfill đã đầy đủ, mismatch không có hoặc được điều tra/giải thích, và metric ứng dụng ổn định. Ở bảng rất lớn, một truy vấn aggregate toàn bảng có thể tốn I/O; có thể xác minh theo shard/range và checkpoint, kèm sampling và kiểm tra độ bao phủ.

### 5.4. Bước D – Chuyển đọc sang cột mới

Bật feature flag hoặc release v2.1 ưu tiên `recipient_name` và fallback về `customer_name` trong thời gian chuyển đổi:

```sql
SELECT id,
       COALESCE(recipient_name, customer_name) AS display_name,
       status
FROM orders
WHERE id = :id;
```

Quan sát lỗi đọc, request rate, p95 latency, kết quả nghiệp vụ và log mismatch. Tiếp tục **dual-write** trong cửa sổ rollback về v2, vì v2 vẫn cần cột cũ.

Không đánh đồng `COALESCE` với sửa dữ liệu: nếu cột mới chứa giá trị sai nhưng khác NULL, phép đọc vẫn lấy giá trị sai. Hậu kiểm dữ liệu vẫn bắt buộc.

### 5.5. Bước E – Chuẩn bị ứng dụng chỉ dùng cột mới

Đối với ví dụ, cột cũ ban đầu có ràng buộc `NOT NULL`. Nếu deploy phiên bản **chỉ ghi cột mới** mà cột cũ vẫn `NOT NULL`, các lệnh INSERT có thể thất bại. Vì vậy cần một bước chuyển tiếp có chủ đích:

```sql
-- V20261201_002__relax_legacy_column.sql
-- Cần DBA xem lại thuật toán DDL, lock và phiên bản MySQL.
ALTER TABLE orders
  MODIFY COLUMN customer_name VARCHAR(255) NULL;
```

Sau đó deploy **app v3** chỉ đọc/ghi `recipient_name`. Trong lúc v2 và v3 cùng chạy, v2 vẫn ghi cả hai; v3 ghi cột mới, cột cũ có thể NULL. App v2.1 phải được thiết kế đọc ưu tiên cột mới (và fallback cột cũ nếu cần), nên v2.1 và v3 cùng hoạt động trên schema mở rộng.

**Ranh giới rollback:** sau khi v3 tạo bản ghi mới mà `customer_name` là NULL, **không thể giả định rollback về v1 an toàn**. Chỉ cho phép rollback tới một version đã được kiểm tra có khả năng đọc các rows mới này. Đây là thời điểm cần cập nhật release policy/rollback target.

### 5.6. Bước F – Contract khi cửa sổ tương thích đã kết thúc

Sau khi mọi pod, async worker, batch job, report, BI query và client đều không dùng `customer_name`, và rollback về v2/earlier không còn nằm trong kế hoạch:

```sql
-- V20261210_003__drop_legacy_customer_name.sql
-- Bước phá hợp đồng; cần change approval riêng.
ALTER TABLE orders
  DROP COLUMN customer_name;
```

Không đưa migration phá hủy này vào cùng release đầu tiên thêm cột mới. MySQL có thể phải rebuild table và chiếm metadata lock tùy engine/version, nên cần ước lượng thời gian, backup và DMS lock-free nếu phù hợp.

**Trạng thái cuối:** App v3+ chỉ phụ thuộc `recipient_name`. GitOps rollback về image v2 vốn còn ghi `customer_name` sẽ lỗi; phạm vi rollback phải **giới hạn vào các bản tương thích với schema sau contract**.

### 5.7. Ma trận phát hành mẫu

| Giai đoạn | DB schema | Writer/reader | Điều kiện cho phép |
| --- | --- | --- | --- |
| 0. Ban đầu | Chỉ `customer_name NOT NULL` | v1 đọc/ghi cũ | Baseline |
| 1. Expand | Thêm `recipient_name NULL` | v1, sau đó v2 dual-write/đọc cũ | DDL thành công, old app vẫn healthy |
| 2. Drain + backfill | Hai cột | Chỉ v2 writer, đọc cũ | Không còn v1 hoặc side-job cũ |
| 3. Switch read | Hai cột, dữ liệu đã backfill | v2.1 đọc mới, dual-write | Verify consistency + canary |
| 4. Relax legacy | `customer_name NULL` | v2.1, chuẩn bị v3 | DDL/test INSERT cùng v2.1 đạt |
| 5. Deploy v3 | Hai cột | v2.1/v3, read mới | Không rollback về v1 |
| 6. Contract | Chỉ `recipient_name` | v3+ | Không còn consumer cột cũ, approval, backup |

Bảng này là một **lịch mẫu**, không phải yêu cầu bắt buộc số lượng releases. Một số thay đổi có thể gộp giai đoạn nếu đã chứng minh tương thích; nhưng **contract cần tách khỏi migration mở rộng** khi có rolling deployments và rollback window.

## 6. Flyway/Liquibase: quản lý migration có phiên bản

### 6.1. Flyway trong ứng dụng Spring Boot

Flyway lưu lịch sử applied migrations trong bảng như `flyway_schema_history`: version, script, checksum, trạng thái. Các migration có phiên bản nên **immutable** sau khi đã chạy ở một môi trường có dữ liệu thật. Khi cần sửa, tạo migration mới; không sửa script cũ rồi “repair” để ép qua lỗi checksum mà chưa phân tích.

Cấu trúc minh họa:

```text
src/
  main/
    resources/
      db/
        migration/
          V20261129_001__add_recipient_name.sql
          V20261201_002__relax_legacy_column.sql
          V20261210_003__drop_legacy_customer_name.sql
```

Với Spring Boot và MySQL, dùng các dependency Flyway phù hợp **phiên bản Spring Boot/Flyway đang sử dụng** và MySQL driver. Với các phiên bản Flyway hiện hành có thể cần mô-đun hỗ trợ MySQL riêng; tránh chỉ thêm `flyway-core` rồi giả định driver/DB plugin luôn được gói kèm.

Ví dụ cấu hình ứng dụng **khi migration được chạy từ runner bên ngoài**:

```yaml
spring:
  datasource:
    url: jdbc:mysql://rds-private.example.internal:3306/shopdb?sslMode=VERIFY_IDENTITY
    username: ${APP_DB_USER}
    password: ${APP_DB_PASSWORD}
  flyway:
    enabled: false
  jpa:
    hibernate:
      ddl-auto: validate
```

- `spring.flyway.enabled=false`: app runtime không tự áp migrations lúc mỗi pod startup.
- `ddl-auto: validate`: kiểm tra Hibernate mapping và schema theo cấu hình hiện có; không thay đổi schema tự động.
- `sslMode=VERIFY_IDENTITY`: minh họa xác minh TLS và tên host của MySQL Connector/J; cần đúng certificate/CA/truststore và endpoint của RDS thật.
- `APP_DB_USER` chỉ có quyền DML theo chức năng của ứng dụng, **không có `ALTER`, `DROP`** trong production.

**Đừng cùng lúc dùng `hibernate.hbm2ddl.auto=update`, `schema.sql` và Flyway để tự điều chỉnh cùng schema.** Spring Boot khuyến nghị dùng một cơ chế schema initialization/migration chính. <https://docs.spring.io/spring-boot/how-to/data-initialization.html>

### 6.2. Liquibase là lựa chọn khác

Liquibase dùng changelog XML/YAML/JSON/SQL, bảng `DATABASECHANGELOG` và `DATABASECHANGELOGLOCK`, hỗ trợ preconditions, labels/contexts và cách quản lý changesets. Cách điều phối release vẫn như Flyway: một migration runner, identity có quyền phù hợp, kiểm tra change log, audit, tránh phá schema trong một lần deploy.

| Tiêu chí | Flyway | Liquibase |
| --- | --- | --- |
| Đơn vị version | Versioned/repeatable migration | Changelog changesets |
| SQL | Rất phù hợp cho SQL theo engine | Hỗ trợ SQL và định nghĩa thay đổi trừu tượng |
| Theo dõi | `flyway_schema_history` | `DATABASECHANGELOG` và lock table |
| Rollback | Có thể viết migration khôi phục riêng; không tự đảo mọi DDL | Có rollback cho một số changeset, nhưng phải kiểm tra theo engine và thao tác |
| Quy tắc với Git | Không chỉnh migration đã chạy; review checksum | Không sửa changeset đã được ghi nhận tùy cơ chế checksum |
| Production discipline | Tương thích giữa versions, backup, approval | Giống Flyway |

**Chọn một nguồn quản lý schema chính cho mỗi database**, thay vì đồng thời cho hai công cụ áp changes lên cùng objects mà không có chiến lược phối hợp.

### 6.3. MySQL DDL và transactional behavior

Flyway giúp ghi nhận thứ tự scripts, nhưng **không biến MySQL DDL thành giao dịch có thể rollback**. MySQL thường thực hiện implicit commit quanh các DDL; atomic DDL ở MySQL 8.0 giúp tính nhất quán khi crash, **không có nghĩa đổi schema xong có thể chạy ROLLBACK để trả về cấu trúc cũ**.

Nếu một migration gồm nhiều lệnh DDL và lệnh sau thất bại, **một phần thay đổi trước đó có thể đã tồn tại**. Khi retry:

1. Kiểm tra schema hiện thực và bảng lịch sử Flyway/Liquibase.
2. Xác định DDL nào đã áp, có dữ liệu phát sinh hay không.
3. Chọn migration sửa tiếp, khôi phục có chủ đích hoặc kế hoạch DBA.
4. Không chạy mù `repair`/delete history rồi chạy lại trên production.

## 7. Điều phối CI/CD: migration runner trước application rollout

Một pipeline mẫu tách phần **mở rộng schema** và **phát hành ứng dụng**:

```mermaid
flowchart TD
  Start["Commit / pull request"] --> Review["Review SQL, compatibility, risks"]
  Review --> CI["Build image + tests + lint migrations"]
  CI --> StageDB["Staging RDS: apply expand + test"]
  StageDB --> StageApp["Staging: deploy app + integration tests"]
  StageApp --> Approval{"Production change approved?"}
  Approval -->|Không| Stop["Stop"]
  Approval -->|Có| Preflight["Prod: backup/PITR, locks, capacity, privileges"]
  Preflight --> Expand["Run versioned expand migration once"]
  Expand --> SchemaGate{"Schema/version/health đạt?"}
  SchemaGate -->|Không| Hold["Hold application rollout, triage DB"]
  SchemaGate -->|Có| App["Rollout ECS/ACK app + canary"]
  App --> AppGate{"Metrics + data invariants đạt?"}
  AppGate -->|Không| Pause["Pause/rollback compatible image"]
  AppGate -->|Có| Backfill["Controlled background backfill"]
  Backfill --> Verify["Verify data, downstream consumers, replica lag"]
  Verify --> Later["Future releases: contract with separate approval"]
```

Mỗi cạnh trong sơ đồ nên có **điều kiện dừng rõ**. Khi migration fail, không deploy version phụ thuộc schema mới. Khi code fail nhưng schema đã expand, thường giữ **schema mở rộng tương thích** và rollback application; không tự chạy `DROP COLUMN` ngay.

### 7.1. Checklist preflight khi chuẩn bị đổi RDS

- **Đúng đích:** account, region, RDS instance ID, database/schema, environment, engine/minor version; tránh nhầm staging với production.
- **Quyền:** migration role có đúng DDL privilege; app role chỉ có DML. RAM/DB credentials lấy từ secret manager, không dùng root mặc định.
- **Backup và PITR:** kiểm tra full backup + log backup và **restore test** có thể thực hiện, chọn recovery window phù hợp.
- **DDL profile:** `EXPLAIN` không áp cho ALTER như DML; phải xác định thuật toán/lock hỗ trợ của câu DDL, dùng thử bản có dữ liệu và engine tương tự.
- **Khóa:** kiểm tra transaction dài, `metadata lock`, số connection, long-running queries, replica lag và workload giờ cao điểm.
- **Năng lực:** dung lượng disk, IOPS, CPU, backup storage, binlog, vùng trống cho table-copy/online DDL.
- **Readiness:** số pod đang chạy, traffic, feature flags và backward-compatible matrix.
- **Change window:** thời gian giới hạn, đội chịu trách nhiệm, điểm pause và phương án khôi phục.

Alibaba Cloud RDS MySQL có **full backup và log backup**, nhưng chính sách **PITR khả dụng theo engine/instance/region và thời gian giữ backup**. Kiểm tra cấu hình hiện hành trong console trước khi coi PITR là phương án restore. Backup có thể cần thời gian lâu và chi phí lưu trữ; một lần backup “success” chưa đủ thay cho thử khôi phục. <https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/any-point-in-time-recovery-protection>

### 7.2. Gate sau migration

```text
Gate: DB_EXPAND_COMPLETE
  - Đúng RDS instance/region/schema
  - flyway_schema_history: version mong muốn success
  - INFORMATION_SCHEMA: cột recipient_name tồn tại, nullable
  - Không có task DDL đang chạy, metadata lock bất thường
  - RDS CPU/IOPS/connection/replica lag trong ngưỡng
  - Query kiểm tra dữ liệu cũ thành công
  - Có execution ID, checksum và log của runner
=> PASS thì mới cập nhật image/version của order-service
```

Với thay đổi chỉ do **DMS** thực hiện, gate thay `flyway_schema_history` bằng **DMS ticket ID + trạng thái completed + kiểm tra INFORMATION_SCHEMA**. Không đánh dấu Flyway version “đã áp” nếu công cụ đó không thực thi hoặc không được đồng bộ lịch sử bằng quy trình được thiết kế.

## 8. Dùng Kubernetes Job và ACK One GitOps

**ACK One GitOps** tích hợp Argo CD, đồng bộ manifests từ Git tới ACK clusters. Argo CD có **PreSync hook** chạy trước khi các resource chính được sync. Cách này có thể dùng cho *schema expand tương thích* trước khi Deployment chuyển sang image mới.

### 8.1. Ví dụ Job chạy Flyway một lần

Đầu vào giả định:

- Namespace `shop-staging` đã tồn tại.
- Image `registry.example.com/shop/order-db-migrator:2026-11-29-001` đã được build từ source migrations, **chứa Flyway CLI/MySQL driver** và thư mục `/flyway/sql`. Image này là **placeholder**, không thể pull trực tiếp.
- Secret `order-db-migration` đã được cấp từ cơ chế secret bảo mật; có keys `username` và `password`.
- Kết nối tới **RDS private endpoint** qua VPC, MySQL TLS/CA trust và network policies hợp lệ.
- ServiceAccount `order-db-migrator` đã được tạo, chỉ cấp quyền Kubernetes cần thiết. Database migration privileges được xác định độc lập.

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: order-db-expand-20261129-001
  namespace: shop-staging
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 1800
  template:
    spec:
      serviceAccountName: order-db-migrator
      restartPolicy: Never
      containers:
        - name: migrator
          image: registry.example.com/shop/order-db-migrator:2026-11-29-001
          imagePullPolicy: IfNotPresent
          command: ["flyway"]
          args: ["-connectRetries=30", "migrate"]
          env:
            - name: FLYWAY_URL
              value: "jdbc:mysql://rds-private.example.internal:3306/shopdb?sslMode=VERIFY_IDENTITY"
            - name: FLYWAY_LOCATIONS
              value: "filesystem:/flyway/sql"
            - name: FLYWAY_USER
              valueFrom:
                secretKeyRef:
                  name: order-db-migration
                  key: username
            - name: FLYWAY_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: order-db-migration
                  key: password
```

Đây là **manifest mẫu để học**, cần thay image digest, private endpoint, CA/truststore và secrets trước khi sử dụng. Chưa bao gồm namespace, service account, image pull secret hoặc provisioning RDS. Trong production nên **pin image digest** và kiểm tra image provenance; tag thay đổi được có thể khiến migrations không khớp release.

**Giải thích:**

- `PreSync`: Job phải hoàn tất thành công trước khi Argo CD áp manifest Deployment tương ứng.
- `BeforeHookCreation`: xóa hook resource cũ cùng tên trước lần tạo hook mới; **không** khiến migration SQL chạy ngược hay lặp dữ liệu, vì Flyway lưu version applied.
- `backoffLimit: 0`: giới hạn retry từ Kubernetes Job để tránh DDL bị phát lại vô tình. Có thể thay theo chính sách sau khi đánh giá idempotency.
- `activeDeadlineSeconds`: chặn Job chạy vô hạn; nếu bị terminate giữa DDL cần DBA kiểm tra thực tế trước lần chạy lại.
- Secret tham chiếu bằng `secretKeyRef`; không commit mật khẩu vào Git.
- Không đặt `ttlSecondsAfterFinished` cho Argo CD hook Job một cách tùy tiện; Argo CD cần đọc trạng thái Job để biết sync thành công hay thất bại.

**Cảnh báo:** Hook PreSync có thể được gọi lại ở các lần sync sau. Dùng versioned migration lịch sử và kiểm tra checksum để migration đã applied không bị chạy lại. Nếu cần thay đổi schema phá hủy, dùng **change riêng với approval**, không gộp tất cả expand/backfill/contract vào một PreSync Job.

Tài liệu Argo CD: <https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/>

### 8.2. Cách phối hợp GitOps và migration runner

Có hai hướng:

| Cách làm | Điểm mạnh | Điểm phải kiểm soát |
| --- | --- | --- |
| **CI/CD chạy migration trước rồi GitOps deploy** | Migration có change window/approval riêng, rõ log và quyền | Cần gate để Argo CD không tự rollout trước khi DB chuẩn bị |
| **Argo CD PreSync Job** | Order rõ trong cùng sync/revision, kết quả Job chặn Deploy | Hook có thể chạy lại; cần idempotency, quyền DB và chiến lược cleanup |
| **DMS ticket + GitOps** | DBA review, hỗ trợ lock-free cho DDL lớn | Phối hợp trạng thái DMS ticket với release; không có gate tự động nếu không tích hợp rõ |

Khi dùng GitOps auto-sync, phải đảm bảo **commit app phụ thuộc schema mới chỉ được đưa vào desired state sau khi expand pass**, hoặc được gắn PreSync hook phù hợp. Nếu database migration do pipeline chạy bên ngoài, nên dùng **manual sync/approval** trong môi trường có rủi ro để tránh race giữa DB và image.

### 8.3. Blue/green và canary không làm mất nguy cơ tương thích

- **Rolling update:** các pods v1/v2 chạy đồng thời; expand first, data-compatible reads/writes.
- **Canary:** v2 xử lý 1% traffic vẫn có thể ghi rows mà v1 không hiểu; cần thử **cả chiều ngược**.
- **Blue/green:** nếu blue và green chia sẻ RDS, vẫn là mixed-version; chỉ khi green có database hoàn toàn tách biệt mới cần chiến lược đồng bộ/cutover dữ liệu khác.
- **Rollback Argo CD revision:** chỉ đổi Kubernetes resources về trạng thái Git, **không chạy ngược Flyway/Liquibase** hoặc xóa dữ liệu mới; phải chọn image tương thích với DB hiện tại.

## 9. Chạy migration ngoài ACK: ECS, CI runner và DMS

### 9.1. ECS deployment

Với Spring Boot JAR chạy trên nhiều ECS:

1. Build migration artifact/version trong CI.
2. Trên một **bastion/CI runner riêng** có mạng đến RDS, chạy Flyway/Liquibase bằng DB migration credentials.
3. Kiểm tra migration history, schema và RDS metrics.
4. Chỉ sau đó thực hiện rolling update ECS instances/Auto Scaling image hoặc artifact.
5. Gỡ quyền migration khỏi runtime; hậu kiểm ứng dụng qua ALB health check và ARMS.

Không chạy SQL DDL từ từng ECS startup script trong Auto Scaling Group: instance bổ sung hoặc restart giữa giờ có thể vô tình đụng DDL production.

### 9.2. DMS lock-free schema change cho bảng lớn

Alibaba Cloud **Data Management (DMS)** hỗ trợ **lock-free schema change** cho MySQL-compatible databases, gồm RDS MySQL, PolarDB MySQL, MyBase và MySQL khác theo điều kiện. DMS tạo một bảng tạm, copy dữ liệu, áp thay đổi từ binlog và hoán đổi bảng nhằm giảm tác động khóa so với nhiều thao tác native DDL.

Tuy nhiên **lock-free** không có nghĩa **0 tác động**:

- Cần engine/instance được hỗ trợ, control mode **Stable Change** hoặc **Security Collaboration**, và bật lock-free schema change.
- Theo tài liệu DMS 2026, có điều kiện về **primary/unique key**, binlog `ROW`, quyền DDL cần thiết và dung lượng trống **lớn hơn khoảng gấp hai kích thước bảng** để phục vụ copy (xem yêu cầu chính xác ở đúng DMS task).
- Vẫn có chi phí I/O, copy và đồng bộ; cần theo dõi disk usage, CPU, replication lag, thời gian chờ cutover.
- Không áp cơ chế này cho **RDS PostgreSQL**; đối với engine khác phải tìm lựa chọn DDL phù hợp.
- Khi DMS lock-free bị tắt, direct MySQL DDL được thực thi theo hỗ trợ native Online DDL, không hưởng cơ chế DMS.
- **DMS ticket có workflow phê duyệt**, nhưng không tự đánh dấu Flyway history nếu quá trình SQL được DMS thực hiện độc lập.

Nguồn: [Enable DMS lock-free schema change](https://www.alibabacloud.com/help/en/dms/enable-the-lock-free-schema-change-feature), [Perform lock-free DDL](https://www.alibabacloud.com/help/en/dms/perform-lock-free-ddl-operations).

### 9.3. Native Online DDL trên RDS MySQL

MySQL 5.6+ có **Online DDL** cho nhiều thao tác. Ví dụ thêm index trên bảng phù hợp:

```sql
-- Chỉ dùng nếu operation và engine version thực sự hỗ trợ.
-- ALGORITHM=INPLACE, LOCK=NONE nhằm yêu cầu phương thức ít chặn hơn;
-- MySQL có thể trả lỗi nếu không hỗ trợ, nên cần test trước.
ALTER TABLE orders
  ADD INDEX idx_orders_status_created (status, created_at),
  ALGORITHM=INPLACE,
  LOCK=NONE;
```

**Không suy ra “LOCK=NONE” nghĩa không có metadata lock**: DDL vẫn có thể phải chờ khóa metadata ở đầu/cuối; transaction dài gây queue các truy vấn sau. Một số ALTER cần **COPY** hoặc rebuild bảng, làm tăng I/O/disk và gián đoạn. Luôn tra bảng hỗ trợ Online DDL theo **version MySQL RDS thực tế**, phân tích transaction dài và tiến độ replica.

Nguồn: [RDS MySQL Online DDL](https://www.alibabacloud.com/help/en/rds/support/how-do-i-perform-ddl-operations-online-on-apsaradb-rds-for-mysql).

## 10. Data migration/backfill có kế hoạch riêng

Với bảng vài chục triệu rows, một `UPDATE ... SET ...` toàn bảng có thể:

- Chiếm nhiều row locks, tăng undo/redo/binlog và disk I/O.
- Kéo dài transaction, gây replica lag, làm dữ liệu mới chậm xuất hiện ở read replica.
- Làm hết disk hoặc kéo dài PITR/backup window.
- Gây timeout với application queries, connection pool cạn.
- Chưa bảo đảm logic nghiệp vụ nhất quán nếu old writers còn chạy.

### 10.1. Backfill theo primary key range

```text
job_name = backfill_recipient_name
table = orders
batch_size = 2000  # giá trị khởi đầu minh họa; phải đo
checkpoint = last_processed_order_id
for each id range:
  UPDATE orders SET recipient_name = customer_name
  WHERE recipient_name IS NULL
    AND id >= range_start AND id < range_end
  COMMIT
  verify affected rows and error budget
  persist checkpoint
  if RDS CPU / replica lag / lock time exceeds threshold:
      pause + notify operator
```

**Không lưu checkpoint chỉ trong RAM**. Nếu job restart sau một nửa dữ liệu, nó cần resume mà không bỏ sót/ghi đè. Nếu dữ liệu được ghi trong lúc backfill, cần kết hợp dual write, feature gate và điều kiện `WHERE` không ghi đè giá trị mới.

### 10.2. Kiểm chứng đúng hơn đếm rows

Ví dụ đo:

- `missing_new` = số hàng bắt buộc mà `recipient_name IS NULL`.
- `mismatched_values` = số hàng không khớp với `customer_name` trước thời điểm chính thức cắt nguồn.
- `processed_primary_keys` và checkpoint cao nhất, số lần retry.
- Tỷ lệ cập nhật thất bại và sample checksums theo khoảng ID.
- Business-level test: đơn đặt hàng sau release vẫn hiển thị đúng tên người nhận, hóa đơn lưu OSS khớp và notification dùng trường mới.

Nếu dữ liệu là tiền tệ, timezone, enum hoặc dữ liệu đã chuẩn hóa, việc so sánh giá trị cũ/mới cần **hàm chuyển đổi và invariant nghiệp vụ**. Ví dụ đổi tiền USD→VND phải xác định tỷ giá/mốc thời gian và độ chính xác, không chỉ so chuỗi.

### 10.3. DMS lock-free DML

DMS có **lock-free data change** với việc chia các UPDATE/DELETE đủ điều kiện thành những batch nhỏ. Đây là lựa chọn cho data change trên MySQL và một số engine khác theo tài liệu, có review/ticket. Không áp bừa cho join phức tạp hay mọi SQL; xác minh giới hạn hỗ trợ và chính sách transaction của DMS.

Nguồn: [DMS lock-free DML](https://www.alibabacloud.com/help/en/dms/perform-lock-free-dml-operations).

## 11. Kiểm thử trước khi phát hành

### 11.1. Migration tests trên database cùng engine

Dùng RDS staging hoặc database test có **MySQL major/minor tương ứng** với production. Unit test trên H2 không đảm bảo DDL MySQL được hỗ trợ, vì khác grammar, index/charset, locking và behavior giao dịch.

Các lớp test:

1. **Fresh database:** chạy toàn bộ migration từ đầu; đảm bảo schema cuối khớp ORM và seed data.
2. **Upgrade database:** restore schema/dữ liệu từ snapshot staging gần production và chạy các migrations mới.
3. **Repeatability:** migration đã apply chạy lại không làm sai dữ liệu; checksum/history khớp.
4. **Old app + new schema:** chạy test API v1 trên schema đã expand; đây là điều kiện quan trọng.
5. **New app + new schema:** chạy integration test v2 trên schema đã expand/backfill.
6. **Rollback app:** thử rollback về bản được phép sau mỗi mốc; xác minh cả rows mới do version mới tạo.
7. **Concurrency/load:** chạy traffic/transactions trong lúc DDL/backfill để đo locks, p95/p99, replica lag.
8. **Failure injection:** ngắt migrator giữa batch, thử resume, lỗi permission, lỗi disk gần đầy ở staging.

### 11.2. Ma trận test theo giai đoạn

| Test | Expand | Mixed rollout | Backfill | Contract |
| --- | --- | --- | --- | --- |
| v1 đọc/ghi được | Có | Có | Không còn v1 writer | Không còn yêu cầu |
| v2 đọc/ghi được | Sau migration | Có | Có | Chỉ nếu code không còn dùng cột cũ |
| v3 new-only được | Chưa bắt buộc | Chưa | Sau chuẩn bị constraint | Có |
| DB schema/checksum | Đúng version | Không thay đổi bất ngờ | Dữ liệu đúng invariant | Không còn cột cũ |
| Business API | Không tăng 5xx | Canary/rollback test | Dữ liệu hiển thị đúng | New-only test |
| RDS health | Lock/IO trong budget | Query latency ổn | Replica lag trong budget | DDL và replica ổn |

### 11.3. Release gates thực tế

```text
Gate 1: Migrations reviewed
  PASS nếu script version unique, SQL lint, phù hợp old+new app, capacity estimate.

Gate 2: Schema expand on production
  PASS nếu schema expected, checksum/history valid, RDS metrics ổn.

Gate 3: Canary v2
  PASS nếu HTTP 5xx/p95/DB errors không vượt ngưỡng, business test đạt.

Gate 4: Backfill
  PASS nếu checkpoint complete, no legacy writer, missing/mismatch đạt mục tiêu.

Gate 5: Contract approval
  PASS nếu tất cả consumers đã chuyển, rollback target tương thích, backup/PITR đã thử.
```

Mỗi gate có owner và threshold đo từ baseline thực tế. Không đặt một ngưỡng chung như “p95 dưới 200 ms” cho mọi ứng dụng.

## 12. Quan sát hệ thống và đánh giá chi phí

### 12.1. Những chỉ số nên theo dõi

| Nguồn | Metrics / logs | Cần trả lời |
| --- | --- | --- |
| **ARMS Application Monitoring** | p95/p99 latency, exceptions, JDBC spans, 5xx | Release mới có làm tăng thời gian đáp ứng? |
| **ALB access log / CloudMonitor** | Requests, backend 5xx, unhealthy targets | Rollout có gây giảm khả dụng? |
| **RDS CloudMonitor** | CPU, IOPS, connections, free disk, replication delay | DDL/backfill có làm nghẽn DB hoặc replica? |
| **RDS slow query/SQL diagnostics** | Slow query, lock waits, long transactions | Truy vấn cũ/mới có tạo lock mới? |
| **Flyway/Liquibase history** | Version, checksum, trạng thái | DB đã ở đúng schema expected? |
| **DMS change tickets** | Approval, task, affected rows, execution log | Ai cho phép, DDL thực thi như thế nào? |
| **ACK / Argo CD** | Job status, sync health, pod readiness, image | Migration hook và application có đúng sequence? |
| **ActionTrail / SLS** | Thao tác thay đổi, logs đã mask | Phục hồi bằng chứng và truy vết sự cố? |

**Tương quan sự kiện:** dùng release ID, Git commit, image digest, migration version, Job UID/DMS ticket ID, RDS instance ID và timestamp cùng timezone. Không log plaintext DB password, access token, dữ liệu đơn hàng hoặc DSN có mật khẩu.

### 12.2. Chi phí phát sinh

- Thay đổi schema có thể tăng CPU/IOPS/RDS storage, ảnh hưởng đến loại instance và read replicas.
- Online/lock-free DDL có thể tạo shadow table hoặc dữ liệu copy, cần dung lượng trống lớn.
- Snapshot/full backup/log backup/PITR có chi phí theo retention và lượng dữ liệu; kiểm tra bảng giá và quota.
- Backfill tạo binlog, tăng network/replica work, có thể kéo dài thời gian đồng bộ DTS nếu hệ thống dùng replication.
- Kubernetes migration Job dùng compute, log retention; ACK One GitOps tạo tài nguyên điều phối có chi phí riêng theo gói/cấu hình.
- Canary chạy song song hai bản ứng dụng sẽ tăng compute trong lúc chuyển đổi.

Không đánh đổi khả năng phục hồi lấy vài phút tiết kiệm chi phí. Nhưng cũng không giữ forever shadow tables, snapshot tạm, migration job logs và pod canary không còn dùng; có retention policy rõ.

## 13. Rollback và xử lý sự cố: ứng dụng dễ quay lại hơn dữ liệu

### 13.1. Có thể rollback những gì?

| Sự cố | Hành động ưu tiên | Giới hạn |
| --- | --- | --- |
| App v2 lỗi nhưng schema chỉ mới expand | Rollback image/manifests về v1; giữ cột mới | V1 phải được chứng minh tương thích với schema expand |
| Backfill fail giữa chừng | Dừng job, giữ checkpoint, sửa nguyên nhân rồi resume | Không xóa cột mới; không rollback mù dữ liệu đã ghi |
| DDL fail giữa nhiều lệnh | Dừng rollout, kiểm tra schema hiện thực và migration history | MySQL DDL có implicit commit, có thể đã đổi một phần |
| Có long metadata lock | Hủy/điều phối transaction/DDL theo runbook DBA; dừng traffic nếu cần | Không tự kill connection tùy tiện, có thể gián đoạn giao dịch |
| Contract đã drop cột cũ | Chỉ rollback về version không đọc/ghi cột cũ; hoặc forward fix | Git revert application không khôi phục dữ liệu đã drop |
| Biến đổi dữ liệu sai | Cô lập thay đổi, xác định phạm vi, xem forward fix hoặc PITR restore test | Restore toàn DB có thể làm mất các giao dịch hợp lệ mới |

### 13.2. Runbook sự cố sau phát hành

1. **Đóng băng rollout:** pause Argo CD sync hoặc CI release; giữ pods hiện tại ở trạng thái an toàn, tránh tự động đẩy thêm thay đổi.
2. **Phân loại lỗi:** app exception, schema mismatch, lock/replica lag, permission, checksum failure, data corruption.
3. **Lấy bằng chứng:** migration version, task log, RDS metrics, slow queries, binary log/backup status, application traces.
4. **Xác định last compatible version:** dựa trên ma trận version-schema, không dựa chỉ vào Git tag “previous”.
5. **Chọn phương án:** app rollback nếu schema vẫn tương thích; pause/resume backfill; forward migration cho DDL; hoặc phục hồi dữ liệu có phê duyệt.
6. **Kiểm tra tác động dữ liệu:** nhất là rows được app mới ghi sau thời điểm phát hành, external events và hóa đơn OSS.
7. **Hậu kiểm:** SLO ứng dụng, data invariants, replication lag, trạng thái backups và health.
8. **Ngăn tái diễn:** sửa migration gates/tests, quyền, alert và playbook.

### 13.3. Vì sao PITR không phải nút Undo tức thời?

Giả sử 14:00 migration xóa cột; từ 14:00 đến 14:20 khách hàng tạo 2.000 đơn hàng. Restore RDS về 13:59 có thể **làm mất các đơn mới** nếu dùng thẳng DB restore thay DB production. Quy trình có thể cần:

- Restore vào **instance mới/cô lập** tới mốc trước sự cố.
- So sánh và trích xuất dữ liệu cần cứu từ instance khôi phục.
- Hòa giải những giao dịch mới đã phát sinh ở production, kiểm tra outbox/events và external side effects.
- Chuyển lưu lượng hoặc copy rows sau khi có kế hoạch chi tiết, đảm bảo không ghi trùng hay mất đơn.

ApsaraDB RDS MySQL có các hình thức full/data backup và log backup cho PITR trong cửa sổ hợp lệ; điều kiện và retention phụ thuộc cấu hình instance. Tham khảo [RDS restore FAQ](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/faq-about-data-restoration). **Không coi `git revert` hoặc `kubectl rollout undo` là phương án khôi phục database.**

## 14. Bảo mật và phân quyền cho pipeline migration

| Identity | Quyền đúng phạm vi | Không nên có |
| --- | --- | --- |
| App runtime role | DML `SELECT/INSERT/UPDATE/DELETE` trên schema cần thiết | `ALTER`, `DROP`, tạo user DB |
| Migrator/DBA role | DDL cho schema cụ thể, audit đầy đủ | Quyền account/root rộng ngoài phạm vi |
| CI builder | Build/test/push image vào Container Registry | Truy cập DB production nếu không cần |
| Release operator | Duyệt rollout, xem DMS ticket/migration status | Trực tiếp giữ plaintext DB password |
| GitOps controller | Quản lý manifests cần thiết trong namespaces đã phân quyền | Quyền cluster-admin tràn lan nếu không cần |
| Auditor | Xem lịch sử release, DMS/ActionTrail/ARMS | Quyền thay đổi schema hoặc secret |

Triển khai:

- RDS dùng private endpoint trong VPC. Runner trong ACK/ECS/CI private network phải có đường kết nối hợp lệ; không mở public RDS chỉ để runner “nhìn thấy”.
- Database credentials trong Kubernetes Secret/secret manager có RBAC/kênh truy cập phù hợp; mã hóa at rest và audit theo chính sách.
- Sử dụng TLS kết nối database; xác minh CA/certificate/hostname theo MySQL driver. Với MySQL Connector/J có thể dùng `sslMode=VERIFY_IDENTITY` khi endpoint và CA hỗ trợ.
- Migration scripts trong Git được review như code; SQL cần approval khi chạm production, đặc biệt DDL phá dữ liệu.
- Khi dùng DMS, giới hạn người submit/approve/execute ticket; không để cùng một principal tự duyệt mọi thay đổi rủi ro nếu quy trình yêu cầu tách nhiệm vụ.
- Không in đầy đủ DSN/connection string có password hoặc rows chứa PII vào CI logs.
- Tránh auto-sync không kiểm soát đối với change destructive; có rollback plan và change window.

## 15. Bài thực hành: thay cột đơn hàng mà không gián đoạn

### 15.1. Đề bài

Hệ thống test trên Alibaba Cloud có:

- RDS MySQL 8.0, database `shopdb` và bảng `orders` khoảng 100.000 bản ghi giả lập.
- Spring Boot `order-service` phiên bản v1 với 3 pods trên ACK hoặc 2 ECS instances.
- Pipeline CI build image; bản manifest triển khai được ACK One GitOps/Argo CD theo dõi hoặc thay bằng pipeline ECS.
- Bộ dữ liệu test có nhiều trạng thái đơn và một API cập nhật người nhận.

Mục tiêu: đổi từ `customer_name` sang `recipient_name` bằng **ít nhất hai releases** có giữ tương thích, không dùng `DROP` trong release đầu, có backfill và hậu kiểm.

### 15.2. Các bước thực hiện

**Bước 1 – Baseline và sao lưu.** Xác minh engine/region, database, phiên bản app, số pod/instance, backup retention, trạng thái PITR và restore thử ở staging. Ghi baseline request rate, p95 latency, RDS CPU/IOPS.

**Bước 2 – Viết migration expand.** Tạo `V20261129_001__add_recipient_name.sql`, review SQL, chạy trên staging. Kiểm tra cột mới nullable bằng `INFORMATION_SCHEMA.COLUMNS` và xác nhận app v1 vẫn đọc/ghi.

**Bước 3 – Deploy v2 dual-write.** V2 ghi cả hai cột cùng transaction; trong lúc v1/v2 còn chạy, v2 đọc cột cũ. Dùng canary/rolling update, test có cả request tạo mới và cập nhật.

**Bước 4 – Drain v1 và chạy backfill.** Khi chắc chắn mọi writer cũ đã ngừng, backfill theo ID ranges. Dừng batch khi RDS có lock hoặc lag bất thường, checkpoint bền vững và có khả năng resume.

**Bước 5 – Kiểm chứng dữ liệu.** Chạy kiểm tra null/mismatch theo range hoặc tổng hợp; đối chiếu một số đơn hàng ở API và nội dung hóa đơn test. Chuyển đọc sang `recipient_name` theo feature flag sau khi đủ điều kiện.

**Bước 6 – Chuẩn bị contract.** Mô tả vì sao cột `customer_name NOT NULL` phải được xử lý trước khi v3 ghi chỉ vào cột mới. Lập migration relax legacy constraint, thử trên staging, rồi deploy v3 compatible.

**Bước 7 – Contract có phê duyệt.** Sau khi không còn consumer/readers cũ và rollback window đã hết, thử `DROP COLUMN customer_name` trên staging, đánh giá Online DDL/DMS, lập migration riêng và phê duyệt theo quy trình production.

**Bước 8 – Diễn tập sự cố.** Ở staging, cho một batch backfill fail giữa chừng và thử resume. Rollback v2 về version đã xác minh sau bước expand; giải thích tại sao rollback v1 không còn được phép sau v3 đã tạo rows không có cột cũ.

### 15.3. Output nộp bài

1. Sơ đồ luồng **CI → migration gate → application rollout → canary → backfill → contract**.
2. File SQL migration và thông tin version/checksum hoặc DMS ticket ID.
3. Bảng compatibility matrix **App v1/v2/v3 × Schema S0/S1/S2**.
4. Chính sách least privilege của migrator vs runtime app.
5. Số liệu RDS/ARMS trước và sau từng giai đoạn.
6. Backfill checkpoint, điều kiện pause và kết quả mismatch/null.
7. Quy trình rollback app và kế hoạch forward fix/PITR nếu contract gây lỗi.
8. Quy định thời gian contract và người phê duyệt.

### 15.4. Tiêu chí đạt

| Tiêu chí | Bằng chứng |
| --- | --- |
| Expand tương thích | App v1 vẫn chạy khi cột mới được thêm |
| Mixed version safe | App v1/v2 đồng thời hoạt động mà không ghi dữ liệu mâu thuẫn trong giai đoạn đọc cũ |
| Backfill an toàn | Chạy batch, có checkpoint, không ghi đè dữ liệu mới |
| Chuyển đọc hợp lý | Không còn old writer, dữ liệu đã đối chiếu |
| Contract đúng thời điểm | Không còn old consumer hoặc rollback target không tương thích |
| DDL risk | Đã phân tích metadata lock, thuật toán online và DMS khi cần |
| Restore plan | Có backup/PITR kiểm tra và giải thích tác động lên giao dịch mới |
| GitOps/CI governance | Có một migration runner, secrets, approval và audit |
| Quan sát | Metrics và lỗi ứng dụng/DB được đối chiếu |
| Bảo mật/chi phí | Role quyền tối thiểu, đo backup/DB overhead |

### 15.5. Câu hỏi tự kiểm tra

1. Tại sao một app v1 vẫn còn nhận request là lý do phải **expand trước contract**?
2. Vì sao v2 không nên đọc cột mới làm nguồn chính trong lúc v1 vẫn chỉ ghi cột cũ?
3. Nếu v1 được rollback sau khi v3 đã ghi các row chỉ có `recipient_name`, có nguy cơ gì?
4. Tại sao không chạy DDL từ mỗi pod khi Spring Boot startup?
5. `flyway_schema_history` cho biết điều gì, và vì sao không tùy tiện sửa script đã applied?
6. Vì sao MySQL DDL không tự hoàn tác khi một migration gồm nhiều câu bị lỗi ở giữa?
7. `LOCK=NONE` có bảo đảm không bao giờ chờ metadata lock không?
8. DMS lock-free schema change cần những điều kiện nào về key, binlog, quyền và disk?
9. Nếu Argo CD PreSync Job chạy lại khi sync, điều gì giúp migration đã applied không chạy lặp?
10. Vì sao Argo CD revert Git commit không thể khôi phục một cột DB đã drop?
11. Tại sao PITR về 13:59 có thể làm mất những đơn đặt hàng mới sau 14:00?
12. Nếu backfill dài làm replica lag tăng, nên áp điều kiện pause và resume thế nào?
13. Vì sao role runtime không nên giữ quyền `ALTER/DROP`?
14. Khi migration do DMS thực hiện, làm thế nào tránh Flyway và DMS cùng thay đổi schema lặp lại?
15. Cần theo dõi chỉ số nào ở ARMS/CloudMonitor/RDS để quyết định tiếp tục canary hay dừng?
16. Thay đổi enum hoặc giá trị dữ liệu mà không đổi schema có thể phá app cũ theo cách nào?

## 16. Các sai lầm thường gặp

**Sai 1 – Rename/drop cột trong cùng release với code mới.** Rolling update còn bản cũ; áp dụng expand/migrate/contract qua nhiều giai đoạn.

**Sai 2 – App mới đọc cột mới ngay khi v1 vẫn ghi cột cũ.** Nếu có writer chưa dual-write, dữ liệu bị stale; giữ đường đọc phù hợp đến khi drain old writers và backfill.

**Sai 3 – Cho Hibernate `ddl-auto=update` và Flyway cùng tự sửa DB.** Tạo hai nguồn schema mutations; tách migrator và đặt ORM ở `validate`/chính sách rõ.

**Sai 4 – Chạy một UPDATE toàn bảng cho data migration.** Có thể gây lock, binlog, replica lag và timeout; chia batch, checkpoint và có giới hạn tải.

**Sai 5 – Tin “online DDL” nghĩa không có lock hay ảnh hưởng.** Native MySQL DDL và DMS lock-free có yêu cầu riêng; metadata lock và chi phí I/O vẫn cần kiểm tra.

**Sai 6 – Khi lỗi chỉ cần revert Git commit.** GitOps chỉ quay lại manifest và image, không hoàn tác SQL/rows đã thay; phải có compatibility matrix và runbook dữ liệu riêng.

**Sai 7 – Backup tồn tại thì khỏi thử restore.** PITR/retention/permissions có giới hạn; test restore vào môi trường cô lập với dữ liệu giả trước khi cần dùng thật.

**Sai 8 – Dùng root DB trong application vì runner cần DDL.** Tách DDL migrator identity khỏi runtime DML identity.

**Sai 9 – Sửa một Flyway migration cũ rồi ép repair.** Có thể che drift; tạo migration mới và kiểm tra schema/history.

**Sai 10 – Bỏ qua consumer ngoài HTTP API.** Batch, async worker, ETL/DTS, report, BI và serverless functions có thể vẫn dùng schema cũ sau khi pod API v1 đã dừng.

**Sai 11 – Thiết kế contract mà không xét ràng buộc cũ.** App v3 chỉ ghi cột mới không thể INSERT nếu cột cũ vẫn `NOT NULL`; cần bước relax constraint trước.

**Sai 12 – Cho rằng DMS tự cập nhật Flyway history.** Hai hệ thống có trạng thái riêng; chọn nguồn thực thi và thực hiện release reconciliation rõ ràng.

## 17. Tài liệu tham khảo chính thức

Các tài liệu sau cần được kiểm tra theo phiên bản engine, region, framework và dịch vụ đang sử dụng:

1. [Spring Boot – Database Initialization (Flyway/Liquibase)](https://docs.spring.io/spring-boot/how-to/data-initialization.html): migration startup và cấu hình ứng dụng.
2. [Alibaba Cloud RDS for MySQL – Online DDL](https://www.alibabacloud.com/help/en/rds/support/how-do-i-perform-ddl-operations-online-on-apsaradb-rds-for-mysql): khả năng `ALGORITHM/LOCK`, metadata locks và ví dụ.
3. [RDS MySQL – Does RDS support Online DDL?](https://www.alibabacloud.com/help/en/rds/support/does-apsaradb-rds-for-mysql-support-online-ddl-operations-how-do-i-perform-online-ddl-operations-on-an-apsaradb-rds-for-mysql-instance): phiên bản MySQL hỗ trợ.
4. [Data Management – Enable lock-free schema change](https://www.alibabacloud.com/help/en/dms/enable-the-lock-free-schema-change-feature): điều kiện và phương án ưu tiên native/DMS.
5. [Data Management – Perform lock-free DDL operations](https://www.alibabacloud.com/help/en/dms/perform-lock-free-ddl-operations): primary key, binlog, disk capacity, ticket và phê duyệt.
6. [Data Management – Lock-free DML](https://www.alibabacloud.com/help/en/dms/perform-lock-free-dml-operations): backfill/update/delete theo batch trong DMS.
7. [Data Management – Change management quick start](https://www.alibabacloud.com/help/en/dms/getting-started/overview-5): ticket, quyền và quy trình kiểm soát SQL.
8. [RDS MySQL – Backup guide](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/backup-guide): data/log backups.
9. [RDS MySQL – Configure PITR policy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/any-point-in-time-recovery-protection): recovery window và retention.
10. [RDS MySQL – Full backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/full-backup): backup trước high-risk DDL.
11. [RDS MySQL – Restoration FAQ](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/faq-about-data-restoration): lựa chọn restore.
12. [ACK One – GitOps overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/gitops-overview): Argo CD reconciliation và multi-cluster.
13. [ACK One – GitOps best practices](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/best-practice-overview): phối hợp CI/CD, canary và rollout.
14. [Argo CD – Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/): PreSync hooks, thứ tự và lifecycle.
15. [ACK One – Build multi-cluster CD pipeline](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/fast-multi-cluster-cd-with-ack-one-gitops): GitOps deployment theo môi trường.

**Kết quả quan trọng của bài:** migration thành công chỉ khi **đúng thứ tự, đúng quyền, đúng schema, đúng dữ liệu và tương thích với các phiên bản ứng dụng đang hoặc có thể quay lại chạy**. Đối với Alibaba Cloud, cần kết hợp versioned migrations, DMS khi có DDL lớn, backup/PITR của RDS, pipeline/GitOps gates và ARMS/CloudMonitor để mỗi lần phát hành có thể đo lường, kiểm chứng và xử lý sự cố an toàn.

