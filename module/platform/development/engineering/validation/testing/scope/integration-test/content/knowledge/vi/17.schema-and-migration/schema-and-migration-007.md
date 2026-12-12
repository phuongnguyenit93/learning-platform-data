# Xử lý migration lỗi, dở dang hoặc xung đột phiên bản

Một ứng dụng có thể chạy tốt trên database trống nhưng không khởi động được khi deploy lên môi trường có dữ liệu thật: migration thêm cột bị lỗi giữa chừng, hai nhánh Git cùng phát hành một phiên bản migration, checksum của script đã chạy không còn khớp, hoặc index mới chỉ được tạo một phần trước khi job bị hủy. Nếu nhóm chỉ xóa database test và chạy migration từ đầu, lỗi này có thể không bao giờ xuất hiện trong CI.

**Xử lý migration lỗi, dở dang hoặc xung đột phiên bản** là xây dựng khả năng **nhận diện trạng thái schema thực**, **ngăn ghi đè lịch sử**, **phục hồi một cách kiểm soát** và **kiểm thử đường nâng cấp** từ database đã tồn tại. Migration là một thao tác thay đổi dữ liệu và cấu trúc của hệ thống đang chạy, không chỉ là một file SQL mới.

Bài thuộc chương **Schema và migration** trong học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Học phần tập trung kiểm thử tích hợp giữa API, service, database, messaging và phụ thuộc ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu trong CI. PostgreSQL được dùng làm database mục tiêu; Flyway và Liquibase là hai công cụ ví dụ. Các chi tiết metadata, câu lệnh và tùy chọn cần được đối chiếu với **phiên bản công cụ/engine thực tế** của dự án.

**Kết quả học tập mong đợi:**

- Phân loại lỗi *chưa chạy*, *chạy thất bại*, *thay đổi dở dang*, *checksum drift*, *version conflict* và *schema drift*.
- Phân biệt atomic migration với các thao tác DDL không thể chạy trong transaction ở database mục tiêu.
- Đọc migration history, kiểm trạng thái vật lý và quyết định khi nào **chạy lại**, **sửa tiếp bằng migration mới**, **khôi phục backup** hoặc **dừng rollout**.
- Thiết kế script tương thích với nhiều phiên bản ứng dụng bằng chiến lược *expand–migrate–contract*.
- Viết integration test trên PostgreSQL Testcontainers kiểm fresh migration, incremental migration, failure, lock, dữ liệu và business behavior.
- Giảm lỗi ngẫu nhiên khi nhiều CI worker hoặc nhiều application instances cùng hoạt động.

## 1. Migration là một phần của hợp đồng ứng dụng–database

Xét hệ thống đặt hàng gồm API, service, repository, PostgreSQL, outbox và broker:

```mermaid
flowchart LR
    API["Order API"] --> SVC["OrderService"]
    SVC --> JPA["JPA / JDBC Repository"]
    JPA --> DB[("PostgreSQL schema vN")]
    SVC --> OUT["OutboxWriter"]
    OUT --> DB
    MIG["Flyway / Liquibase"] --> DB
    DB --> PUB["Outbox Publisher"]
    PUB --> MQ[("Message broker")]
```

Một migration có thể tác động tới nhiều đường chạy:

- Thêm hoặc đổi cột làm Hibernate/JDBC mapping thay đổi.
- Tạo index/unique constraint làm việc ghi dữ liệu có thể thất bại tại `flush` hoặc `commit`.
- Backfill dữ liệu để service phiên bản mới hiểu được record lịch sử.
- Đổi foreign key ảnh hưởng thứ tự cleanup fixture và transaction.
- Đổi outbox schema ảnh hưởng producer, consumer hoặc job publish bất đồng bộ.
- Tạo trigger/default ảnh hưởng giá trị thực sau khi đọc lại database.

Vì thế, integration test không nên chỉ chứng minh `SELECT 1` thành công; nó cần bảo vệ **cấu trúc schema, dữ liệu lịch sử và những thao tác ứng dụng quan trọng**.

### 1.1. Ba loại “đúng” cần tách

| Loại kiểm chứng | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| **Migration history đúng** | Công cụ ghi nhận phiên bản/checksum/trạng thái phù hợp không? | `flyway_schema_history` hoặc `DATABASECHANGELOG` |
| **Schema vật lý đúng** | Cột, kiểu, index, constraint, trigger và quyền có thực sự tồn tại không? | `information_schema`, `pg_catalog`, SQL kiểm constraint |
| **Ứng dụng tương thích** | Code hiện tại có đọc/ghi đúng dữ liệu sau nâng cấp không? | API → service → PostgreSQL, committed row/outbox |

Ba loại này không tương đương. Lịch sử migration có thể đúng nhưng ứng dụng dùng nhầm schema; ngược lại, ai đó có thể sửa bảng bằng tay khiến database “trông đúng” nhưng lịch sử không còn phản ánh nguồn gốc.

## 2. Nhận diện trạng thái trước khi sửa

Một migration workflow thường có nhiều trạng thái khác nhau hơn “PASS/FAIL”:

```mermaid
flowchart TD
    A["Database ở version N"] --> B["Đọc history + validate"]
    B --> C{"Có conflict/drift?"}
    C -- "Có" --> STOP["DỪNG: phân tích và chặn rollout"]
    C -- "Không" --> D["Áp dụng migration N+1"]
    D --> E{"Commit/hoàn tất?"}
    E -- "Có" --> F["History ghi success"]
    F --> G["Schema/behavior verification"]
    G --> H["Cho ứng dụng mới nhận traffic"]
    E -- "Không" --> I{"DDL rollback toàn bộ được?"}
    I -- "Có" --> J["Về trạng thái trước migration"]
    I -- "Không/chưa rõ" --> K["Có thể còn partial schema/data"]
    J --> TRIAGE["Phân tích nguyên nhân và kiểm tra lại"]
    K --> TRIAGE
    TRIAGE --> STOP
```

Một lỗi không chỉ là exception; nó cần được phân loại đúng.

| Trạng thái | Dấu hiệu | Hành động đầu tiên |
|---|---|---|
| Chưa áp dụng migration | Chưa có entry cho version mới | Kiểm precondition và rollout order |
| Validation không khớp checksum | File hiện tại khác file đã áp dụng | Dừng deploy, đối chiếu bản đã chạy |
| Version collision | Hai script có cùng version không hợp lệ | Xác định lịch sử từng môi trường và nhánh |
| Migration transaction rollback | Statement lỗi, DDL được rollback theo DB | Kiểm history và schema thực trước khi chạy lại |
| Partial nontransactional DDL | Một số thay đổi đã tồn tại dù script lỗi | Kiểm object và dữ liệu còn sót |
| Failed history entry | Công cụ báo migration thất bại đã ghi nhận | Không xóa metadata mù quáng |
| Lock đang giữ | Job khác chạy hoặc kết thúc bất thường | Phân biệt đang hoạt động và orphaned lock |
| Drift thủ công | Schema khác migration source dù history hợp lệ | So sánh catalog, kiểm change ticket |
| Application/schema không tương thích | Migration thành công nhưng app cũ/mới lỗi | Kiểm rolling deployment compatibility |
| Backfill dở dang | Dữ liệu chỉ cập nhật một phần | Kiểm tiến độ và idempotent resume |
| Thiếu quyền/disk/timeout | SQL không thực hiện như dự kiến | Kiểm role, logs, tài nguyên, session |

**Quy tắc vận hành:** không bắt đầu bằng `repair`, xóa history, đổi filename hay chạy `clean`. Bắt đầu bằng **snapshot bằng chứng**: phiên bản ứng dụng, migration history, SQL failure, schema/data thực, transaction boundary và khả năng khôi phục.

## 3. Flyway quản lý phiên bản và lịch sử như thế nào?

Trong một dự án dùng Flyway, file migration theo convention phổ biến:

```text
src/main/resources/db/migration/
  V1__create_orders.sql
  V2__add_order_status.sql
  V3__create_outbox_table.sql
  V4__add_order_reference_index.sql
  R__refresh_reporting_view.sql
```

- `V...__...sql`: *versioned migration* có thứ tự version.
- `R__...sql`: *repeatable migration* được chạy lại khi checksum thay đổi theo cơ chế công cụ.
- `flyway_schema_history`: bảng mặc định lưu metadata về các migration đã được áp dụng, bao gồm version, description, checksum và trạng thái phù hợp.
- `validate`: so sánh các migration đã lưu với các migration được resolve từ source, theo rules/configuration tương ứng.
- `migrate`: xác định và chạy các migration phù hợp với version đã có.

**Đừng coi tên file là bản ghi duy nhất của sự thật.** Database production mang theo trạng thái lịch sử. Một file versioned migration đã được triển khai phải được xem như **tài liệu bất biến**; chỉnh nội dung SQL sau deploy có thể gây checksum mismatch giữa các môi trường.

### 3.1. Kiểm lịch sử Flyway bằng SQL

Ví dụ đối với cấu hình history table mặc định:

```sql
SELECT
    installed_rank,
    version,
    description,
    type,
    script,
    checksum,
    installed_on,
    execution_time,
    success
FROM flyway_schema_history
ORDER BY installed_rank;
```

Một kiểm tra nhanh entry thất bại, nếu history table tồn tại:

```sql
SELECT version, description, script, installed_on
FROM flyway_schema_history
WHERE success = false
ORDER BY installed_rank;
```

Chú ý: trên một database hỗ trợ transactional DDL như PostgreSQL, **khi Flyway chạy migration trong transaction và nó rollback thành công, thường sẽ không có failed history entry được commit**. Với migration không transaction hoặc engine khác, failed entry có thể còn. Vì thế **không thấy `success=false` không có nghĩa mọi thay đổi vật lý chắc chắn sạch**; cần kiểm DDL và trạng thái database.

### 3.2. Các hành động Flyway dễ bị nhầm

| Thao tác | Tác động chính | Không làm gì? |
|---|---|---|
| `info` | Báo trạng thái migration theo history và source | Không sửa schema |
| `validate` | Kiểm các mismatch theo cấu hình | Không tự khôi phục schema |
| `migrate` | Áp dụng pending migrations | Không tự đảm bảo application compatibility |
| `repair` | Sửa metadata history theo chức năng/version công cụ: ví dụ chỉnh checksum/description/type hoặc loại failed entries phù hợp | **Không hoàn tác DDL hoặc sửa data bị dở dang** |
| `baseline` | Đánh dấu một baseline cho database có sẵn theo chính sách | Không thực thi các migration cũ |
| `clean` | Xóa các schema objects do công cụ quản lý trong phạm vi cấu hình | **Không phải công cụ khôi phục production**, có thể mất dữ liệu nghiêm trọng |

Tùy edition/major version, các lựa chọn và cú pháp có thể khác. `repair` chỉ được dùng **sau khi đã kiểm chứng schema vật lý và có quyết định remediation có phê duyệt**. Dùng `repair` để “làm hết đỏ CI” mà không sửa nguyên nhân có thể che lỗi tích hợp nghiêm trọng.

## 4. Liquibase: changelog, checksum và lock là mô hình liên quan nhưng khác Flyway

Liquibase quản lý các **changeset** trong changelog và ghi lịch sử áp dụng ở những bảng mặc định như `DATABASECHANGELOG`, `DATABASECHANGELOGLOCK` (tên bảng có thể được cấu hình khác).

Ví dụ một changeset formatted SQL minh họa:

```sql
--liquibase formatted sql

--changeset checkout:add-order-status
ALTER TABLE orders
    ADD COLUMN status VARCHAR(32);

--rollback ALTER TABLE orders DROP COLUMN status;
```

Đây là ví dụ có rollback instruction, **không có nghĩa rollback lúc nào cũng an toàn**: nếu application mới đã ghi dữ liệu vào cột, xóa cột sẽ mất dữ liệu. Cũng không có gì bảo đảm mọi thay đổi dữ liệu/DDL đều có rollback tự động thích hợp.

| Khái niệm | Ý nghĩa khi xử lý sự cố |
|---|---|
| Changeset ID + author + file path | Định danh changeset theo cơ chế Liquibase, cần giữ ổn định |
| Checksum | Phát hiện thay đổi nội dung đã ghi nhận |
| `DATABASECHANGELOG` | Metadata changeset đã áp dụng |
| `DATABASECHANGELOGLOCK` | Trạng thái khóa tránh chạy migration đồng thời |
| `update` | Áp dụng các changeset cần chạy |
| `validate` | Kiểm tính hợp lệ của changelog theo chức năng hỗ trợ |
| `clearCheckSums` | Yêu cầu tính lại checksum ở lần chạy tiếp theo | 
| `changelogSync` | Đánh dấu các changeset phù hợp đã được xử lý mà không chạy SQL |

**Cảnh báo:** `clearCheckSums` và `changelogSync` không sửa một bảng thiếu cột hay backfill chưa hoàn tất. Đặc biệt `changelogSync` có thể khiến history nói “đã chạy” khi SQL **chưa từng được thực thi**, nên chỉ dành cho quy trình reconcile được kiểm chứng và phê duyệt.

### 4.1. Kiểm history/lock trên Liquibase

Ví dụ SQL với bảng mặc định:

```sql
SELECT id, author, filename, dateexecuted, orderexecuted, exectype
FROM databasechangelog
ORDER BY orderexecuted;
```

```sql
SELECT id, locked, lockgranted, lockedby
FROM databasechangeloglock;
```

Nếu lock báo đang giữ, đừng vội “release all locks”. Có thể migration khác vẫn đang chạy và giữ lock hợp lệ. Trước tiên xác minh job/pod/process, connection và session đang hoạt động; sau đó mới thực hiện quy trình xử lý orphan lock theo policy.

Flyway và Liquibase có cách quản lý metadata/lock riêng; không chạy lẫn hai công cụ lên cùng tập schema một cách tùy tiện nếu không có quy tắc phân quyền rõ.

## 5. PostgreSQL transactional DDL: rollback được nhưng không phải mọi trường hợp

PostgreSQL hỗ trợ transactional DDL với nhiều lệnh thường gặp. Ví dụ:

```sql
BEGIN;

ALTER TABLE orders
    ADD COLUMN status VARCHAR(32);

UPDATE orders
SET status = 'CREATED'
WHERE status IS NULL;

-- Giả lập một statement lỗi trong transaction:
SELECT 1 / 0;

COMMIT;
```

Trong transaction PostgreSQL, câu lệnh lỗi đưa transaction vào trạng thái lỗi và các thay đổi trong transaction đó không commit thành công; cần `ROLLBACK`. Với một Flyway migration được công cụ chạy **thật sự trong một transaction**, kết quả thường là các DDL/DML của migration bị rollback.

**Không suy rộng từ ví dụ này rằng “mọi migration trên PostgreSQL đều atomic”.** Điều kiện quan trọng gồm:

- Migration tool có cấu hình chạy migration trong transaction hay không.
- SQL có chứa lệnh không được phép thực hiện bên trong transaction block không.
- Công cụ có tách script hoặc chạy autocommit cho những statement đặc thù không.
- Migration có gọi process ngoài DB, gửi HTTP/message hoặc ghi vào hệ thống khác không.
- Một backfill lớn có được chia thành nhiều batch/transaction độc lập không.

### 5.1. Những lệnh cần chú ý

Một số hoạt động PostgreSQL như `CREATE INDEX CONCURRENTLY` và `VACUUM` có các giới hạn liên quan transaction block; chi tiết còn phụ thuộc phiên bản PostgreSQL/command. Nếu migration phải dùng chúng, hãy thiết kế rõ **nontransactional execution** tương ứng và thử chính đường lỗi, thay vì kỳ vọng rollback như các lệnh `ALTER TABLE` thông thường.

Ví dụ:

```sql
CREATE INDEX CONCURRENTLY
    idx_orders_customer_id
ON orders(customer_id);
```

Nếu operation bị hủy/lỗi, PostgreSQL có thể để lại **invalid index** cần kiểm tra và xử lý theo hướng dẫn vận hành. Một câu `CREATE INDEX` thông thường và một câu `CREATE INDEX CONCURRENTLY` **không có cùng khả năng chạy bên trong transaction block**.

Một truy vấn kiểm index validity:

```sql
SELECT
    ns.nspname AS schema_name,
    tbl.relname AS table_name,
    idx.relname AS index_name,
    pg_index.indisvalid AS is_valid,
    pg_index.indisready AS is_ready
FROM pg_index
JOIN pg_class idx ON idx.oid = pg_index.indexrelid
JOIN pg_class tbl ON tbl.oid = pg_index.indrelid
JOIN pg_namespace ns ON ns.oid = tbl.relnamespace
WHERE tbl.relname = 'orders';
```

Vì một index có tên tồn tại **chưa chắc đang valid**, test chỉ kiểm `pg_indexes` hoặc `CREATE INDEX IF NOT EXISTS` không đủ để xác nhận trạng thái vận hành của index.

### 5.2. Bảng so sánh rollback

| Tình huống | Kỳ vọng khái quát | Việc phải xác minh |
|---|---|---|
| PostgreSQL DDL trong transaction và statement lỗi | Transaction rollback, DDL/DML trong transaction không commit | History, table/column/index thực |
| `CREATE INDEX CONCURRENTLY` được chạy ngoài transaction | Có thể để lại object/index không valid | `pg_index`, dependencies, lock, cleanup |
| Backfill theo nhiều batch commit | Batch trước có thể đã commit | Tiến độ theo key/range, tính idempotent |
| Migration gửi event ra broker | DB rollback không thu hồi event đã gửi | Event ID, outbox/transactional boundary |
| Công cụ bị kill giữa lúc kết nối | Kết quả tùy transaction/statement/commit timing | Không đoán; kiểm DB thật |
| Database storage đầy hoặc mất quyền | Có thể fail trước/trong DDL/DML | Log PostgreSQL, role, space, schema state |

Điểm mấu chốt là **transaction boundary thực**, không chỉ tên file migration.

## 6. Chuẩn bị trước phục hồi: quy trình kiểm chứng năm câu hỏi

Khi pipeline báo “migration failed”, người trực vận hành cần trả lời:

1. **Đã chạy ở đâu?** Database host, cluster, schema/search_path, user/role, môi trường, phiên bản PostgreSQL.
2. **Bản nào đang chạy?** Application build SHA, migration version/checksum, Flyway/Liquibase version, container image hoặc release artifact.
3. **Lỗi xảy ra ở đâu?** Validate trước khi chạy, SQL statement, transaction commit, history write, lock acquire hay application startup sau migration?
4. **Đã có side effect nào?** Schema object, dữ liệu backfill, index invalid, constraint, event/outbox, transaction ngoài DB.
5. **Cách quay về trạng thái an toàn là gì?** Rollback transaction có đủ không, có backup/snapshot và restore test không, hay phải roll-forward với migration sửa lỗi?

### 6.1. Mẫu thông tin sự cố

```text
Incident ID:
Environment / database / schema:
Deployment build and migration artifact hash:
Tool/version (Flyway or Liquibase):
Last successful migration:
Failed or pending migration:
Original SQL error / SQLState:
History state and lock owner:
Objects/data changed:
Transaction mode and whether commit succeeded:
Latest verified backup and recovery point:
Applications still running and compatible schema range:
Decision: retry / forward fix / restore / stop
Owner, approver, validation evidence:
```

Việc ghi nhận bối cảnh trước khi sửa metadata quan trọng vì một thao tác “repair” có thể xóa dấu vết hữu ích để phân tích lỗi gốc.

## 7. Tình huống A: migration transaction rollback sạch

Giả sử `V12__add_order_status.sql` chứa:

```sql
ALTER TABLE orders
    ADD COLUMN status VARCHAR(32);

UPDATE orders
SET status = 'CREATED'
WHERE status IS NULL;

ALTER TABLE orders
    ADD CONSTRAINT ck_order_status
    CHECK (status IN ('CREATED', 'PAID', 'CANCELLED'));

-- Lỗi cố ý để minh họa:
UPDATE orders SET unknown_column = 'x';
```

Nếu Flyway/PostgreSQL chạy toàn migration trong **một transaction** và statement cuối fail, những thay đổi đã thực hiện trong transaction thông thường sẽ rollback.

**Quy trình xử lý:**

1. Dừng rollout của application mới; giữ ứng dụng cũ hoạt động nếu còn tương thích.
2. Lưu error log và SQLState, xác nhận migration tool đang chạy transactional.
3. Kiểm cột `status` và constraint `ck_order_status` có tồn tại sau lỗi không; không đoán theo history.
4. Xác định nguyên nhân SQL, sửa file **nếu migration đó chưa áp dụng thành công ở bất kỳ môi trường cần giữ bất biến nào**.
5. Nếu một môi trường khác đã áp dụng version đó, **không tùy tiện sửa script cùng version**; lập kế hoạch migration forward/fix thích hợp.
6. Chạy validate và migrate lại trên database thử nghiệm là bản sao trạng thái trước lỗi.
7. Kiểm schema, fixture và application behavior trước khi retry có kiểm soát.

**Lưu ý:** không sửa migration versioned đã deploy chỉ vì môi trường hiện tại rollback sạch; các môi trường khác có thể đã ghi checksum thành công.

### 7.1. Assert điều gì trong test?

Với database riêng chỉ có schema tới `V11`, cố ý chạy `V12` lỗi:

- Migration phải báo lỗi.
- Không thấy cột/constraint chưa được commit từ `V12`.
- History không được hiểu sai thành success.
- Dữ liệu `orders` trước lỗi còn nguyên.
- Sau khi dùng một bản sửa hợp lệ, migrate đi tiếp và service query được.

Một test chỉ `assertThatThrownBy(flyway::migrate)` **chưa đủ**; nó không chứng minh trạng thái sau lỗi đúng.

## 8. Tình huống B: migration không transaction đã thay đổi dở dang

Ví dụ một migration nontransactional chạy hai lệnh theo thứ tự:

```sql
-- Chỉ dùng khi tool/config đã định rõ cách chạy ngoài transaction.
CREATE INDEX CONCURRENTLY
    idx_orders_customer_id
ON orders(customer_id);

-- Lỗi giả lập ở bước sau:
CREATE INDEX CONCURRENTLY
    idx_orders_unknown
ON orders(column_does_not_exist);
```

Index đầu tiên có thể đã được tạo thành công trước khi câu thứ hai lỗi. Khi chạy lại không kiểm tra trạng thái, lệnh đầu có thể báo “relation already exists” hoặc bị xử lý khác nếu script có `IF NOT EXISTS`.

**Không chỉ thêm `IF NOT EXISTS` rồi kết luận đã phục hồi.** Một object có tên đúng nhưng definition, predicate, columns hoặc validity không đúng vẫn là drift.

### 8.1. Quy trình phục hồi an toàn

1. **Khoanh vùng:** dừng job migration đang lỗi và ngăn chạy song song trên schema đó.
2. **Xác minh history:** version/checksum/state, bản công cụ, transaction mode.
3. **Kiểm catalog:** index/table/constraint hiện hữu, definition, validity, dependencies.
4. **Kiểm dữ liệu:** những batch đã commit, những row chưa cập nhật, giới hạn tenant/range.
5. **Chọn remediation:** xóa object không hợp lệ **có chủ đích** hoặc tạo một migration mới để sửa tiếp, tùy đã deploy tới đâu.
6. **Bảo đảm script resumable:** chạy lại trên trạng thái partial phải có semantics được thiết kế, không chỉ “không lỗi”.
7. **Chỉ sau khi physical state được kiểm và phê duyệt mới xử lý history** bằng chức năng repair/sync phù hợp.
8. Chạy `validate`/migration và kiểm application behavior, lock/metric.
9. Ghi lại quyết định và evidence.

### 8.2. Kiểm definition, không chỉ tên object

```sql
SELECT
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'orders'
ORDER BY indexname;
```

Kết hợp `pg_index.indisvalid`/`indisready` với `pg_indexes.indexdef` khi cần. Nếu object sai, thao tác `DROP INDEX` hoặc `DROP INDEX CONCURRENTLY` phải tuân thủ ràng buộc lock/transaction của PostgreSQL và chính sách thay đổi schema của hệ thống, không chạy bừa trong môi trường chia sẻ.

**Không khuyến nghị áp dụng tự động `DROP ... CASCADE`** chỉ để làm migration test xanh; có thể xóa những object phụ thuộc hoặc dữ liệu quan trọng.

## 9. Tình huống C: hai nhánh Git dùng trùng version

Giả sử nhóm A thêm:

```text
V24__add_order_discount.sql
```

Trong khi nhóm B cũng tạo:

```text
V24__create_outbox_index.sql
```

Sau khi merge, cùng một migration version có hai file khác nhau. Hoặc tệ hơn, môi trường staging đã áp dụng một bản `V24` còn production sắp chạy bản khác cùng version.

### 9.1. Xử lý khi chưa deploy

- Chọn lại version theo quy ước repository và release order.
- Rebase/rename file của một nhánh.
- Kiểm dependencies giữa migrations: file tạo cột phải chạy trước file tạo index trên cột.
- Chạy test **fresh schema** và **incremental upgrade** trên PostgreSQL.
- Đảm bảo artifact sau build chỉ có một mapping cho mỗi version hợp lệ.
- Không dùng tùy chọn bỏ validation để “vượt qua” duplicate version.

### 9.2. Xử lý khi đã có môi trường áp dụng

Nếu staging đã áp dụng `V24` của nhóm A, không thể tùy tiện đổi nội dung `V24` trong repository rồi sửa history để coi nhóm B cũng đã chạy.

Cần xác định:

1. Môi trường nào đã áp dụng bản nào, với checksum/script gì?
2. Có dữ liệu/schema side effect nào từ từng bản?
3. Version nào là canonical trong lịch sử release?
4. Có thể giữ migration đã áp dụng bất biến và đưa thay đổi còn thiếu vào `V25` hoặc version forward mới không?
5. Nếu môi trường đã drift, cần remediation riêng để đồng bộ về trạng thái canonical như thế nào?

**Lựa chọn thường an toàn hơn:** giữ migration đã triển khai bất biến; tạo migration **mới**, có precondition/validation rõ, để đưa từng môi trường về trạng thái mong muốn. Không ngụy tạo rằng hai thay đổi khác nhau cùng là một phiên bản thành công.

### 9.3. Out-of-order migrations

Một số công cụ có tùy chọn cho phép chạy migration version thấp hơn version đã áp dụng (ví dụ Flyway `outOfOrder` theo cấu hình). Đây không phải công cụ giải quyết mọi xung đột; nó có thể làm **đường lịch sử áp dụng giữa các môi trường khác nhau**. Chỉ sử dụng khi đã phân tích compatibility và có integration tests trên đúng đường nâng cấp.

## 10. Tình huống D: checksum mismatch do chỉnh script đã chạy

Một migration `V17__create_customer_index.sql` đã chạy thành công. Sau đó có người đổi tên index hoặc sửa SQL trong file cùng version.

Flyway có thể báo validation error do checksum khác; Liquibase cũng theo dõi checksums của changesets. Đây là **cơ chế bảo vệ tính bất biến của lịch sử**, không phải một lỗi nên tắt.

### 10.1. Phân loại nguyên nhân checksum drift

| Nguyên nhân | Hướng xử lý |
|---|---|
| Chỉnh file versioned migration sau khi deploy | Khôi phục bản gốc, thêm migration forward mới |
| Merge/format làm đổi nội dung file được checksum | Xác minh artifact lịch sử, không tự `repair` hàng loạt |
| File history đổi path/name do refactor resource | Đánh giá cấu hình và cơ chế nhận diện của công cụ |
| Manual hotfix DB không có migration | Đối chiếu schema/catalog, tạo remediation/change record |
| Có deliberate repeatable migration thay đổi | Hiểu repeatable rerun behavior; test idempotency/result |
| Chuyển tool/version làm metadata khác | Theo tài liệu migration của chính công cụ và quy trình nâng cấp |

### 10.2. Khi nào `repair` hoặc `clearCheckSums` có thể hợp lý?

Chỉ khi tất cả điều sau được chứng minh:

- Có bằng chứng xác thực rằng metadata cần reconcile chứ không phải lỗi schema vật lý.
- Dữ liệu và schema thực đã đối chiếu với trạng thái mong muốn.
- Không có pending SQL chưa chạy bị che giấu.
- Đã có backup/rollback plan phù hợp.
- Thay đổi được review/approve và có audit log.
- Sau thao tác sẽ chạy validate, physical assertions và service integration tests.

Đừng dùng `Flyway.repair` hoặc `Liquibase.clearCheckSums` để âm thầm công nhận một thay đổi không tương thích giữa các môi trường.

## 11. Tình huống E: ứng dụng cũ và mới cùng dùng một schema

Trong rolling deployment, có khoảng thời gian các instance phiên bản cũ và mới hoạt động đồng thời:

```mermaid
flowchart LR
    OLD["App vN instances"] --> DB[("Schema chuyển tiếp")]
    NEW["App vN+1 instances"] --> DB
    MIG["Migration job"] --> DB
    DB --> OUT["Outbox/consumer versions khác nhau"]
```

Một migration có thể thành công trên database nhưng làm application cũ lỗi khi nó vẫn đang phục vụ traffic. Ví dụ:

- Đổi tên cột `customer_name` ngay lập tức khiến app cũ tiếp tục đọc cột cũ.
- Thêm column `NOT NULL` không default trong khi app cũ không ghi column đó.
- Thay enum values làm consumer phiên bản cũ không deserialize được.
- Drop index khiến truy vấn cũ vượt giới hạn latency.
- Đổi schema outbox trước khi publisher/consumer được cập nhật.

Đây là lỗi **compatibility** chứ không nhất thiết là lỗi công cụ migration.

## 12. Expand–migrate–contract: thay schema mà không phá rolling deployment

Một chiến lược phổ biến:

1. **Expand:** thêm cột/bảng/index theo cách app cũ vẫn hoạt động.
2. **Migrate/backfill:** bổ sung dữ liệu, thay đổi code đọc/ghi, quan sát tiến độ.
3. **Contract:** loại cột hoặc cấu trúc cũ **sau khi mọi code phụ thuộc đã dừng**.

### 12.1. Ví dụ đổi `full_name` thành `customer_name`

**Trạng thái ban đầu:**

```sql
CREATE TABLE customers (
    id UUID PRIMARY KEY,
    full_name TEXT NOT NULL
);
```

**Bước expand — migration V41:**

```sql
ALTER TABLE customers
    ADD COLUMN customer_name TEXT;
```

Không drop `full_name` ngay. App cũ còn dùng `full_name`; app mới có thể bắt đầu dual-write hoặc đọc fallback theo contract đã được thiết kế.

**Bước backfill — chạy theo batch phù hợp:**

```sql
UPDATE customers
SET customer_name = full_name
WHERE customer_name IS NULL;
```

Câu SQL đơn ở trên chỉ minh họa semantic. Với bảng lớn, chạy batch theo primary key, commit từng batch có kiểm soát, theo dõi lock/bloat/WAL/replication lag. Không giả định một transaction UPDATE toàn bảng là an toàn cho mọi production dataset.

**Bước thiết lập invariant — sau khi hoàn tất backfill:**

```sql
SELECT COUNT(*) AS missing_customer_name
FROM customers
WHERE customer_name IS NULL;
```

Chỉ khi dữ liệu và toàn bộ writers đã tương thích mới thêm ràng buộc `NOT NULL`, nếu nghiệp vụ yêu cầu. Với bảng lớn cần đánh giá chiến lược tránh lock kéo dài theo version PostgreSQL.

**Bước contract — release về sau:**

```sql
-- Chỉ thực thi sau khi mọi reader/writer cũ đã ngừng dùng:
ALTER TABLE customers DROP COLUMN full_name;
```

### 12.2. Ma trận compatibility bắt buộc

| Phiên bản | Schema cũ | Schema expand | Schema đã contract |
|---|---|---|---|
| App vN chỉ biết `full_name` | Chạy | Phải chạy | Không chạy |
| App vN+1 dual-read/dual-write | Có thể cần bước chuyển tiếp | Chạy | Tùy code đã bỏ dependency cũ |
| App vN+2 chỉ dùng `customer_name` | Không chạy | Chạy nếu đã backfill | Chạy |

Kế hoạch release phải bảo đảm không có thời điểm rolling deploy để app vN gặp schema đã contract. Không áp dụng drop column chỉ vì CI fresh-schema test của app mới xanh.

### 12.3. Khi nào phải dual-write?

Nếu app cũ và app mới đồng thời ghi cùng logical field, chỉ backfill một lần có thể không đủ: app cũ tiếp tục ghi `full_name` sau khi backfill làm `customer_name` stale. Cần chiến lược thống nhất như:

- Giai đoạn chuyển tiếp với code dual-write.
- Trigger đồng bộ hai chiều/đơn chiều có kiểm soát (cần xử lý conflict).
- Chuyển các writers trước khi backfill hoàn tất.
- Chặn contract cho tới khi dữ liệu và các writers được xác minh.

Không chọn dual-write như giải pháp mặc định mà không đánh giá ownership và source of truth; nó mở thêm rủi ro mất đồng bộ.

## 13. Backfill lớn: thiết kế resumable và idempotent

Một migration xử lý hàng triệu row có thể fail giữa chừng vì timeout, CPU, disk, locking hoặc job bị hủy. Nếu mỗi batch đã commit, trạng thái vật lý là **partial progress** chứ không rollback toàn bộ.

### 13.1. Tính chất cần có

- **Resumable:** chạy lại có thể tiếp tục từ row chưa xử lý.
- **Idempotent:** chạy lại không nhân đôi hoặc ghi sai dữ liệu đã hoàn tất.
- **Bounded:** mỗi batch có giới hạn row/thời gian/lock.
- **Observable:** có tiến độ, error count, high-watermark hoặc metrics.
- **Concurrent-safe:** không ghi đè thay đổi nghiệp vụ trong lúc backfill.
- **Verifiable:** có truy vấn đếm phần còn thiếu và sample consistency.

Ví dụ ý tưởng:

```sql
-- Chọn một batch còn thiếu dựa trên khóa ổn định.
SELECT id
FROM customers
WHERE customer_name IS NULL
ORDER BY id
LIMIT 500;
```

Sau đó cập nhật đúng tập ID trong transaction được kiểm soát. Nếu có worker song song, cần thiết kế lock/claim đúng, ví dụ sử dụng cơ chế row locking của PostgreSQL phù hợp, không chỉ để hai worker cùng SELECT một batch.

### 13.2. Bẫy “idempotent vì có `WHERE ... IS NULL`”

`UPDATE ... WHERE customer_name IS NULL` tránh ghi lại row đã có giá trị, nhưng chưa chứng minh:

- Giá trị hiện hữu đúng.
- Những writers mới có đang tiếp tục ghi field cũ không.
- Một row đã từng được cập nhật sai và không còn null có được phát hiện không.
- Source field có thay đổi giữa lúc SELECT và UPDATE không.
- Retry có đưa ra kết quả theo cùng business rule không.

Kiểm các invariant như **missing count bằng 0** và **mismatch count bằng 0** mới quan trọng. Nếu có dữ liệu nhạy cảm, chỉ ghi aggregate/ID đã mã hóa trong log, tránh dump toàn bộ record.

## 14. Repeatable migrations và dữ liệu khởi tạo

Flyway repeatable migrations (thường có tiền tố `R__`) có thể chạy lại khi checksum thay đổi. Điều này phù hợp với một số đối tượng như view/function, nhưng cần hiểu side effect khi rerun.

Ví dụ view:

```sql
CREATE OR REPLACE VIEW order_summary AS
SELECT
    customer_id,
    COUNT(*) AS total_orders
FROM orders
GROUP BY customer_id;
```

Khi definition thay đổi, repeatable migration có thể cập nhật view tùy thứ tự/cấu hình. Nhưng một repeatable migration kiểu:

```sql
INSERT INTO system_roles (name)
VALUES ('ADMIN');
```

có thể lỗi hoặc nhân đôi nếu rerun mà không có unique invariant hoặc logic upsert. Với seed data, cần xác định identity, ownership và update semantics.

**Nguyên tắc:** repeatable script phải được thiết kế cho khả năng chạy lại, có test thay đổi dữ liệu/definition và không phụ thuộc thứ tự tình cờ. Không dùng repeatable migration như cách âm thầm chỉnh sửa lịch sử versioned migrations.

## 15. Concurrency: nhiều application instances và migration lock

Trong hệ thống nhiều replica, nếu mỗi instance chạy migration khi startup, có thể xảy ra:

- Instance A bắt đầu migrate.
- Instance B chờ lock.
- Load balancer đưa traffic vào instance đã khởi động chưa đủ schema.
- Instance C timeout khi chờ lock.
- Migration long-running làm deployment vượt readiness/liveness budget.
- Một tiến trình bị kill khi đang giữ resource/lock.

Công cụ Flyway/Liquibase có cơ chế điều phối migration/lock phù hợp theo DB và phiên bản. Nhưng **có lock không đồng nghĩa rollout tự an toàn**; deployment ordering và startup/readiness vẫn phải được thiết kế.

### 15.1. Mô hình migration job trước application rollout

```mermaid
sequenceDiagram
    participant CI as Deploy Pipeline
    participant JOB as Migration Job
    participant PG as PostgreSQL
    participant APP as Application vN+1
    CI->>JOB: Start một job migration được quản lý
    JOB->>PG: Acquire migration lock / validate
    JOB->>PG: Apply pending migrations
    PG-->>JOB: Commit, history success
    JOB->>PG: Verify schema invariants
    JOB-->>CI: Pass
    CI->>APP: Rollout instances mới
    APP->>PG: Kết nối schema tương thích
    APP-->>CI: Readiness success
```

Mô hình này giúp tách failure của migration với failure của ứng dụng, dù cần review điều kiện backward compatibility nếu app cũ vẫn chạy trong lúc job migrate.

### 15.2. Khi lock bị kẹt

Trước khi xóa/release lock:

1. Kiểm còn migration job đang chạy không.
2. Kiểm PostgreSQL sessions/locks/transactions và SQL hiện tại.
3. Kiểm job có thực sự chết hay chỉ chậm do blocking/lock.
4. Ghi nhận history và object đã thay đổi.
5. Chỉ khi xác minh lock orphaned mới làm theo runbook/tool command để release.
6. Chạy validate + physical verification trước khi retry.

Không tự động “unlock every startup”, vì có thể giải phóng khóa của một migration **đang chạy hợp lệ**, tạo xung đột ghi schema.

## 16. Kiểm thử migration với PostgreSQL Testcontainers

Muốn bảo vệ hành vi của PostgreSQL cần chạy **đúng engine**, không dùng H2 ở PostgreSQL compatibility mode rồi kết luận DDL, transaction hay index behavior tương đương.

Các lớp test quan trọng:

| Nhóm | Database bắt đầu ở đâu? | Test chứng minh |
|---|---|---|
| **Fresh bootstrap** | Database trống | Migrations tạo schema hiện tại từ đầu |
| **Incremental upgrade** | Schema/data ở version N có thực | Lên N+1 không làm hỏng dữ liệu cũ |
| **Transactional failure** | Trạng thái trước migration lỗi | Rollback và recovery không để side effect bất hợp lệ |
| **Partial/nontransactional failure** | DB có thể đã thay đổi một phần | Có detection/remediation, không che invalid objects |
| **Version/checksum conflict** | History ghi một artifact khác | Validate chặn deploy và giữ evidence |
| **Rolling compatibility** | Schema chuyển tiếp, app N và N+1 | Hai phiên bản cùng hoạt động theo contract |
| **Post-migration behavior** | Schema đã nâng cấp | API/service/repository/outbox hoạt động thật |
| **Concurrency/lock** | Hai migrator hoặc rollout job | Không cùng lúc sửa schema mất kiểm soát |

### 16.1. Dependencies mẫu cho Spring Boot/JUnit

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")

    // Chọn đúng starter/library và version tương thích.
    implementation("org.flywaydb:flyway-core")

    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")

    // Tọa độ minh họa theo Testcontainers Java 1.x.
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Ở các phiên bản Flyway mới, support cho một số database có thể được tách thành module riêng (ví dụ PostgreSQL module); xem BOM và dependency thực của project. Các tọa độ Testcontainers giữa các major version cũng có thể khác. Cần dùng bộ phiên bản tương thích, không copy một snippet rồi mặc định chạy trên mọi major.

### 16.2. Spring Boot tự migrate khi khởi tạo context

Ví dụ cấu hình:

```yaml
# src/test/resources/application-it.yml (ví dụ, không tạo file tại đây)
spring:
  flyway:
    enabled: true
    locations: classpath:db/migration
  jpa:
    hibernate:
      ddl-auto: validate
```

Trong application đã có Flyway autoconfiguration thích hợp, Spring Boot thường chạy migrations khi context khởi tạo, trước khi repository test bắt đầu. `ddl-auto: validate` giúp kiểm metadata của ORM với schema có sẵn, nhưng **không thay thế** migration test cho index, triggers, deferred constraints và application behavior.

Nếu test khởi động context thất bại ngay do migration lỗi, code trong `@Test` thường **chưa được gọi**. Vì vậy, không thể chỉ viết một method trong `@SpringBootTest` để assert exception khởi tạo context mà không thiết kế test harness phù hợp. Test fault-injection thường nên **tự tạo Flyway instance và gọi migrate** ngoài Spring Boot startup lifecycle.

### 16.3. Ví dụ: fresh schema smoke test bằng Testcontainers

Ví dụ khung cho ứng dụng có `CheckoutApplication`, Flyway và migration path thật:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(
    classes = CheckoutApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
@ActiveProfiles("it")
class FreshSchemaMigrationIT {

    @Container
    static final PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("checkout_it");

    @DynamicPropertySource
    static void connection(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", db::getJdbcUrl);
        registry.add("spring.datasource.username", db::getUsername);
        registry.add("spring.datasource.password", db::getPassword);
    }

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void migrationsBuildRequiredSchemaAndConstraints() {
        Long successfulMigrations = jdbc.queryForObject(
            "SELECT COUNT(*) FROM flyway_schema_history "
                + "WHERE success = true",
            Long.class
        );

        assertThat(successfulMigrations).isPositive();

        Integer ordersTable = jdbc.queryForObject(
            "SELECT COUNT(*) FROM information_schema.tables "
                + "WHERE table_schema = 'public' "
                + "AND table_name = 'orders'",
            Integer.class
        );

        assertThat(ordersTable).isEqualTo(1);
    }
}
```

Các import/bean/domain/schema thực phải phù hợp với dự án. Tên bảng history, schema `public` và table `orders` chỉ là ví dụ; nếu ứng dụng cấu hình nhiều schemas hoặc tên history riêng, thay assertion tương ứng.

**Không dừng ở `successfulMigrations > 0`.** Hãy kiểm những schema objects quan trọng và chạy ít nhất một thao tác repository/service thật để xác minh mapping, constraints và committed state.

### 16.4. Test lỗi migration phải kiểm *sau lỗi*

Với kịch bản fault injection, có thể tạo Flyway instance trỏ tới migration locations dành riêng cho test. Các location như `db/migration/fixture-base`, `db/migration/fixture-broken` dưới đây là **đề xuất cấu trúc test fixture cần được dự án cung cấp**, không phải file mới mà bài học yêu cầu tạo.

```java
// Đoạn định hướng chạy trên PostgreSQL Testcontainers riêng.
Flyway flyway = Flyway.configure()
    .dataSource(
        db.getJdbcUrl(),
        db.getUsername(),
        db.getPassword()
    )
    .locations("classpath:db/migration/fixture-broken")
    .load();

assertThatThrownBy(flyway::migrate)
    .isInstanceOf(Exception.class);

// Sau đó đọc catalog/history bằng JDBC từ một connection mới:
// 1. Migration nào được ghi nhận thành công?
// 2. Object nào còn tồn tại / có valid không?
// 3. Dữ liệu từ version trước có còn đúng không?
// 4. Recovery có thể chạy lại và đưa DB về schema đích không?
```

Nếu cần test “một script lỗi sau một số statement”, bố trí các file fixture test và SQL theo transaction mode dự định. **Không gọi `clean()` với datasource production**, và không sửa tool history trực tiếp chỉ để làm exception disappear.

## 17. Kiểm incremental upgrade thay vì chỉ fresh database

Một số migration chỉ lỗi khi có dữ liệu lịch sử hoặc khi schema cũ thiếu một field đặc biệt. Database mới hoàn toàn có thể chạy xanh.

### 17.1. Quy trình incremental test

1. Tạo PostgreSQL container sạch.
2. Áp dụng migrations tới **version N** theo cơ chế giới hạn target version mà công cụ hỗ trợ.
3. Seed dữ liệu đại diện ở schema N: nulls, duplicates hợp lệ, Unicode, timestamp, foreign key, record lớn.
4. Commit seed data.
5. Chạy phần migrations từ N lên N+1.
6. Đọc lại dữ liệu với SQL và code của application mới; kiểm lossless transformation nếu contract yêu cầu.
7. Kiểm index/constraint mới và thao tác ghi của app cũ nếu đang rolling.
8. Kiểm migration history là tuyến tiến hợp lệ và không còn dirty/failed state.
9. Nếu có outbox, kiểm event records được giữ nguyên và publisher không gửi trùng.

```mermaid
sequenceDiagram
    participant J as JUnit
    participant FW as Flyway
    participant DB as PostgreSQL Container
    participant APP as App N+1
    J->>FW: Migrate đến N
    FW->>DB: Tạo schema N
    J->>DB: Seed dữ liệu lịch sử, commit
    J->>FW: Migrate N -> N+1
    FW->>DB: Apply upgrade DDL + backfill
    J->>DB: Inspect metadata + rows
    J->>APP: Execute repository/service operations
    APP->>DB: Read/write theo schema N+1
    DB-->>APP: Kết quả đúng
    APP-->>J: Business assertions PASS
```

**Điểm khác biệt quan trọng:** test fresh schema chỉ kiểm kết quả tạo từ đầu; test incremental còn kiểm **tính tương thích với dữ liệu đang tồn tại**.

### 17.2. Dữ liệu seed nào giúp lộ lỗi?

| Dữ liệu trạng thái cũ | Lỗi có thể phát hiện |
|---|---|
| Cột nullable chứa nhiều `NULL` | Thêm `NOT NULL` không backfill |
| Hai row trùng business key từng hợp lệ | Unique constraint mới không áp dụng được |
| Tên tiếng Việt/Unicode normalization | Collation/encoding khác |
| Timestamp với nhiều offset | Convert timestamp không đúng |
| Row có JSON field cũ | Backfill JSONB mapping sai |
| Foreign key tới record đã soft-delete | Constraint/migration order sai |
| Outbox event chưa publish | Dữ liệu bị mất hoặc publisher đọc sai schema |
| Bảng lớn nhiều row | Timeout/lock duration và batch strategy |
| Dữ liệu đã qua nhiều version | Drift hoặc transformer dựa trên giả định sai |

Một dataset quá “đẹp” chỉ có vài row không null sẽ không đại diện cho những rủi ro quan trọng của migration production.

## 18. Fault injection cho lỗi transaction, network và resource

Khi thiết kế negative tests, cần kiểm đúng **failure mode**:

| Failure injection | Điều test nên quan sát |
|---|---|
| SQL syntax error trong transactional migration | Migration fail và rollback state phù hợp |
| Unique constraint vi phạm từ dữ liệu cũ | Migration fail có SQLState và không làm mất dữ liệu |
| Nontransactional DDL lỗi giữa chừng | Partial object được nhận diện; recovery không che drift |
| Database connection bị ngắt | Tool phản ánh lỗi; kết quả commit được kiểm từ connection mới |
| Two migrators cùng chạy | Lock/serialization theo engine/tool; không double-apply |
| Lock timeout hoặc migration quá lâu | Rollout fail fast theo policy, không phục vụ traffic trên schema nửa chừng |
| Disk/permission error | Dừng, giữ history/evidence, không auto repair |
| Ứng dụng mới deploy khi schema cũ | Readiness fail hoặc code dùng backward-compatible path |
| Old application chạy sau expand | Hoạt động theo compatibility matrix |

### 18.1. Không giả lập lỗi bằng cách kill production database

Fault injection thực hiện trên **container/database test riêng**. Có thể dùng Testcontainers stop/kill, network proxy hoặc SQL injection có kiểm soát để tạo failure, nhưng mỗi cách có độ chính xác khác nhau:

- Kill connection trước commit **không có nghĩa transaction chắc chắn commit/rollback theo cách client nghĩ** nếu outcome mơ hồ.
- Timeout exception ở client không phải luôn bằng chứng server đã rollback.
- Cần mở **connection mới** để đọc committed state sau failure.
- Nếu kết quả commit chưa xác định, một migration recovery runbook cần cơ chế phát hiện idempotent và đối chiếu physical state.

Một test tốt ghi lại điều kiện fault, log và state cuối, không chỉ assert “có exception”.

## 19. Test schema history không thay thế kiểm chức năng

Giả sử test:

```java
assertThat(
    jdbc.queryForObject(
        "SELECT COUNT(*) FROM flyway_schema_history",
        Long.class
    )
).isGreaterThan(0);
```

Kết quả đó cho biết history có entry, nhưng không chứng minh:

- Entity mapping `customer_name` đã trùng schema.
- Constraint thực có đúng predicate.
- Index có valid và được xây với column đúng.
- Backfill không làm sai dữ liệu.
- API đọc/ghi trên schema mới.
- Transaction rollback không gửi event ngoài DB.
- Application được cấu hình dùng **chính datasource** mà Flyway vừa migrate.

### 19.1. Các lớp assertion nên nối với nhau

```text
Flyway/Liquibase history
        |
        v
information_schema / pg_catalog
        |
        v
Insert + update + select trên PostgreSQL
        |
        v
Spring repository và transaction
        |
        v
HTTP API / outbox / consumer (nếu thuộc phạm vi)
```

Ví dụ sau migration, một bài API→DB cần:

1. Gửi `POST /api/orders` với JSON contract hợp lệ.
2. Assert HTTP status, ID và response.
3. Query committed row từ database test bằng ID đó.
4. Assert cột vừa thêm có giá trị đúng.
5. Nếu service ghi outbox, assert outbox row đã commit.
6. Nếu cần broker, chờ event/consumer side effect theo eventId.

Mỗi bước thêm một ranh giới thực và giúp phát hiện loại regression riêng.

## 20. Fixture, transaction và cô lập CI khi test migration

Migration test thường thay đổi **schema toàn cục**, không chỉ dữ liệu một row. Vì vậy cần độ cô lập cao hơn một repository test đơn giản.

### 20.1. Quy tắc ownership

- Ưu tiên một database/container **riêng** cho các bài destructive/DDL/failure injection.
- Không dùng chung một schema để chạy đồng thời hai test có `DROP`/`ALTER`.
- Nếu test chỉ ghi dữ liệu, dùng UUID và prefix theo invocation/worker.
- Không dùng `TRUNCATE` toàn bảng trên datasource chung giữa nhiều worker.
- Không chỉnh `flyway_schema_history` hoặc `DATABASECHANGELOG` ngoài đúng test database riêng.
- Dùng image/version/schema/locale được pin và cấu hình rõ.
- Giữ application context cache tương thích với vòng đời PostgreSQL container.

### 20.2. Test transaction rollback không hoàn tác mọi migration

Với JUnit/Spring TestContext:

- `@Transactional` trên test method có thể rollback DML của test-managed transaction, nhưng không bao phủ mọi DDL/job thực thi trên connection khác.
- Flyway/Liquibase có thể chạy khi Spring context startup, **trước** test method.
- Migration có thể chứa nontransactional DDL hoặc external side effects.
- Outbox/consumer/scheduler chạy bất đồng bộ ngoài transaction của test.
- `@DirtiesContext` không khôi phục database schema hay data.

Do đó, không dùng `@Transactional` như “phương pháp cleanup migration”. Hủy database/container riêng sau khi thu được log và assertion thường dễ bảo đảm sạch hơn.

### 20.3. Spring context cache với container lifecycle

Một `@Container static` do JUnit extension quản lý thường có vòng đời **test class**, trong khi Spring TestContext có thể cache `ApplicationContext` lâu hơn. Một lớp sau nhận context đã cache với datasource tới container đã dừng sẽ có lỗi ngẫu nhiên khi chạy suite.

Đối với các test migration:

- Tránh tái sử dụng context tới container đã stop.
- Chọn lifecycle container/context có chủ đích và kiểm được.
- Dùng context riêng cho các nhóm có migration locations/history khác nhau.
- Không dùng `@DirtiesContext` để che thiết kế lifecycle sai mà không hiểu chi phí startup.
- Với fault injection, cân nhắc test không dùng full Boot context để chủ động kiểm thời điểm migration được chạy.

## 21. Các anti-pattern khi phục hồi migration

| Anti-pattern | Vì sao nguy hiểm | Thay bằng |
|---|---|---|
| Xóa history rồi chạy lại ngay | Có thể áp dụng trùng DDL/DML đã commit | Đối chiếu schema, history và transaction |
| `repair` ngay khi thấy lỗi | Có thể che partial schema | Chỉ repair metadata sau physical remediation |
| `clearCheckSums` như cách bỏ qua review | Không sửa mismatch về hành vi | Khôi phục artifact gốc hoặc migration mới |
| `changelogSync` để ép “đã chạy” | SQL chưa thực thi vẫn được ghi nhận | Reconcile có chứng cứ và phê duyệt |
| `clean` trên production để “bắt đầu lại” | Mất schema/dữ liệu | Restore/forward fix theo runbook |
| Sửa versioned migration đã deploy | Checksum drift giữa môi trường | Giữ file gốc, thêm version forward |
| Cho phép out-of-order tùy tiện | Lịch sử áp dụng không nhất quán | Kiểm dependencies và upgrade paths |
| Chỉ chạy migration trên DB trống | Bỏ qua dữ liệu/schema lịch sử | Incremental upgrade test |
| Coi mọi PostgreSQL DDL đều transactional | Nontransactional DDL có thể để partial state | Kiểm transaction mode và catalog |
| Dùng `IF NOT EXISTS` để che object sai | Tên object tồn tại chưa chắc definition đúng | Assert definition/validity |
| Chạy lại backfill không idempotent | Nhân đôi hoặc ghi đè dữ liệu | Batches, ownership, progress checks |
| Bỏ qua app cũ khi rolling deploy | Schema mới có thể phá reader/writer cũ | Expand–migrate–contract và compatibility matrix |
| Tăng migration timeout vô hạn | Giữ lock lâu, mất khả năng chẩn đoán | Phân tích query/locks/resource và giới hạn hợp lý |
| Dùng H2 để kiểm PostgreSQL migration | Không cùng engine/dialect | PostgreSQL Testcontainers |
| Dùng shared database cho fault injection | Phá test/worker khác | Database container riêng |
| Chỉ assert history success | Không chứng minh schema/dữ liệu/service đúng | Catalog + DB operations + API assertions |
| Thấy tool error là chắc chắn rollback | Client error có thể không nói rõ server commit | Connection mới, physical state và history |
| Tự động unlock mọi lần startup | Có thể phá migration đang chạy | Kiểm lock owner/session, release theo runbook |

## 22. Runbook phục hồi theo cấp độ rủi ro

Khi sự cố xuất hiện trong môi trường dùng chung hoặc production, người trực vận hành có thể theo trình tự sau:

### Bước 1 — Chặn khuếch đại lỗi

- Dừng migration jobs mới cho cùng database/schema.
- Tạm hoãn rollout hoặc traffic sang phiên bản không tương thích nếu cần.
- Xác định ứng dụng cũ còn chạy và schema hiện tại có bảo đảm tương thích hay không.
- Không xóa history, drop objects hoặc restart hàng loạt trước khi có bằng chứng.

### Bước 2 — Thu thập bằng chứng

- Build SHA, migration artifact list/checksum, database engine/version.
- History, migration lock và sessions.
- SQLState, statement, stack trace, thời điểm fail.
- Catalog objects/definitions, invalid indexes, table/column/constraint.
- Dữ liệu đã backfill, count mismatch, transaction/outbox state.
- Backup/snapshot gần nhất, khả năng PITR và kết quả kiểm thử restore.

### Bước 3 — Phân loại

| Câu hỏi | Nếu “Có” | Nhánh xử lý |
|---|---|---|
| Chỉ validation/checksum fail, SQL chưa chạy? | Có | Artifact/history reconciliation |
| Transaction migration rollback sạch? | Có | Sửa nguyên nhân, kiểm lại rồi retry |
| Có partial DDL/data đã commit? | Có | Physical remediation hoặc forward fix |
| Có nhiều application versions hoạt động? | Có | Compatibility/rolling deployment plan |
| Có external side effect? | Có | Outbox/idempotency/reconciliation riêng |
| Trạng thái commit không chắc chắn? | Có | Đọc DB độc lập, không chạy lại mù quáng |
| Có backup nhưng không chắc restore được? | Có | Test restore trước quyết định rollback |

### Bước 4 — Chọn phương án và xin phê duyệt

- **Retry sau rollback sạch:** chỉ khi transaction, schema và history đã xác minh.
- **Roll-forward migration:** ưu tiên khi versioned change đã triển khai hoặc có dữ liệu mới; tạo version mới sửa trạng thái.
- **Manual reconcile:** cho một partial object/data cụ thể, có SQL review và chứng cứ kiểm tra.
- **Restore/PITR:** khi forward fix không đáp ứng yêu cầu an toàn; phải tính đến mất dữ liệu sau restore point và side effects ngoài DB.
- **Canary rollout:** sau khi đã có môi trường thử nghiệm tương thích, giảm phạm vi ảnh hưởng.

### Bước 5 — Xác minh kết quả

- Tool validate/migrate success theo history đúng.
- Không còn failed/dirty/invalid objects ngoài những trạng thái đã giải thích.
- Schema objects và definitions đúng, dữ liệu bảo toàn.
- Migration idempotent/resumable theo thiết kế.
- App cũ/mới hoạt động theo compatibility matrix.
- Giao dịch API → DB và outbox/consumer đúng ở ranh giới cần kiểm.
- Thông số lock latency, query error, replication lag và resource trở về phạm vi chấp nhận.

### Bước 6 — Đóng sự cố, ngăn lặp lại

- Ghi postmortem gọn: root cause, timeline, impact, remediation.
- Thêm regression test **trên đúng trạng thái trước lỗi**, không chỉ trên DB sạch.
- Thêm guardrail build/checksum conflict và migration lint theo công cụ.
- Định nghĩa owner và review bắt buộc đối với nontransactional DDL/backfill lớn.
- Kiểm xác suất tái phát khi nhiều replica, CI workers và deployment pipelines đồng thời.

**Không có một nút “undo migration” phổ quát.** Khả năng khôi phục phụ thuộc engine, công cụ, transaction boundaries, dữ liệu đã thay đổi và hệ thống bên ngoài.

## 23. Bài thực hành: giải cứu lần deploy Checkout bị kẹt ở V42

**Bối cảnh:** Checkout sử dụng PostgreSQL, Spring Boot, Flyway và outbox. Deployment hiện tại có:

- `V40__create_orders.sql` và `V41__create_outbox.sql` đã thành công.
- `V42__add_customer_name.sql` bắt đầu thêm cột và backfill.
- Một nhánh Git khác cũng từng tạo file `V42__add_customer_index.sql`.
- Production vẫn chạy một số replica app vN trong lúc rollout vN+1.
- Job migration bị fail; log có thể xuất phát từ SQL hoặc version validation.
- Hàng đợi outbox có event đang chờ publisher.

### 23.1. Phân nhánh điều tra

**Ca A — Validate fail trước khi chạy SQL:**

1. Đọc migration history `V42` và checksum thực.
2. So sánh với artifact đang deploy.
3. Nếu hai nội dung khác nhau cùng version, không sửa history để nhận cả hai.
4. Giữ script đã deploy bất biến, đưa thay đổi thiếu vào version mới.
5. Chạy upgrade từ bản V41 với dữ liệu seed.

**Ca B — SQL lỗi trong transaction:**

1. Kiểm transaction mode và xem có rollback sạch không.
2. Kiểm cột/constraint mới bằng catalog.
3. Kiểm row/outbox trước lỗi còn nguyên.
4. Sửa nguyên nhân và chạy lại trong database cô lập trước.
5. Không giả định `success=false` phải có entry trên PostgreSQL.

**Ca C — Backfill partial:**

1. Kiểm batch đã commit và row còn null.
2. Thiết kế resume theo ID/range với query có ownership.
3. Kiểm không overwrite dữ liệu do app mới/old writers vừa tạo.
4. Kiểm count/mismatch bằng SQL sau backfill.
5. Chỉ đặt `NOT NULL`/contract schema khi dữ liệu và writers đã sẵn sàng.

**Ca D — Nontransactional index lỗi:**

1. Kiểm index definition/`indisvalid`.
2. Xác minh còn migration job/lock nào đang chạy không.
3. Remediate invalid/partial index có kiểm soát.
4. Không chỉ thêm `IF NOT EXISTS` để bỏ qua.
5. Validate và kiểm query trên schema đã phục hồi.

### 23.2. Ma trận acceptance cần được tự động hóa

| ID | Scenario | Điều phải chứng minh |
|---|---|---|
| M01 | Fresh database migration | Schema hiện tại được tạo đúng từ đầu |
| M02 | Upgrade V41 → V42 với row lịch sử | Không mất order/outbox |
| M03 | Có null/duplicate trước migration | Constraint được xử lý đúng hoặc fail có kiểm soát |
| M04 | Transactional SQL error | Rollback sạch, history không báo success |
| M05 | Nontransactional DDL error | Partial state được phát hiện và remediation rõ |
| M06 | Checksum mismatch | Validate chặn deploy, không auto repair |
| M07 | Duplicate version từ hai nhánh | Build/test phát hiện conflict |
| M08 | Migration lock khi hai jobs cùng chạy | Không áp dụng schema đồng thời trái quy tắc |
| M09 | App cũ sau bước expand | Đọc/ghi theo contract cũ vẫn chạy |
| M10 | App mới trên expanded schema | Đọc/ghi field mới đúng |
| M11 | Contract/drop field cũ | Chỉ chạy sau khi không còn reader/writer cũ |
| M12 | Backfill chạy lại | Không nhân đôi/làm sai dữ liệu |
| M13 | Index sau lỗi | Object definition và validity đúng |
| M14 | API → DB sau upgrade | HTTP contract và committed row đúng |
| M15 | Outbox sau migration | Event trước/sau upgrade được xử lý đúng |
| M16 | CI song song | Không trùng schema/container/fixture |
| M17 | Startup ứng dụng gặp lỗi migration | Fail fast, không nhận traffic sai schema |
| M18 | Recovery được báo hoàn tất | Lịch sử, schema, dữ liệu và app đều qua kiểm tra |

### 23.3. Câu hỏi tự đánh giá

1. Vì sao thấy `flyway_schema_history` không có entry `success=false` chưa đủ kết luận rollback sạch?
2. `Flyway.repair` có tự xóa index invalid hay phục hồi backfill không?
3. Trong trường hợp nào chỉnh file `V42` đã triển khai là nguy hiểm?
4. Liquibase `changelogSync` có thực thi SQL của những changesets được đánh dấu không?
5. Vì sao `CREATE INDEX CONCURRENTLY` cần được kiểm như nontransactional DDL?
6. Nếu migration V42 chạy trên DB trống nhưng fail trên DB có 10 triệu row, cần những test nào?
7. Tại sao rolling deploy cần schema tương thích cả app vN và vN+1?
8. Nếu backfill chạy theo batch và job bị kill, vì sao restart từ đầu có thể không an toàn?
9. Vì sao `ALTER TABLE ... ADD COLUMN ... NOT NULL` có thể phá ứng dụng cũ?
10. Khi nào dùng migration forward tốt hơn cố rollback schema?
11. Khi timeout xảy ra lúc client gửi `COMMIT`, làm sao xác định kết quả thực?
12. `@DirtiesContext` có dọn schema hay sửa history sau test không?
13. Vì sao một fault-injection test cần PostgreSQL container riêng?
14. Nếu history success nhưng repository query sai column, còn thiếu loại assertion nào?
15. Làm thế nào kiểm consumer không mất event khi outbox schema thay đổi?

## 24. Checklist trước khi đánh dấu migration test đã đạt

- [ ] Biết database engine/version, schema và role được dùng trong test.
- [ ] Dùng PostgreSQL mục tiêu cho DDL/locking/transaction tests, không chỉ H2.
- [ ] Có test fresh bootstrap **và** incremental upgrade từ schema có dữ liệu lịch sử.
- [ ] Kiểm đúng application migration locations, không dùng schema tạo thủ công thay thế.
- [ ] Versioned migration đã triển khai được giữ bất biến.
- [ ] Duplicate version/checksum mismatch bị phát hiện sớm trong CI.
- [ ] History table/lock state được hiểu đúng theo Flyway/Liquibase/version.
- [ ] Test rollback DDL chỉ kết luận khi transaction mode thực sự hỗ trợ.
- [ ] Nontransactional DDL có bài kiểm partial state và invalid object.
- [ ] Backfill có cơ chế idempotent/resumable và query kiểm dữ liệu còn thiếu/sai.
- [ ] Không dùng `repair`/`clearCheckSums`/`changelogSync` để che schema drift.
- [ ] Không dùng `clean` với datasource có dữ liệu cần giữ.
- [ ] Recovery runbook có backup/restore plan và audit evidence.
- [ ] Migration lock không bị release khi còn process hợp lệ.
- [ ] Expand–migrate–contract có compatibility matrix cho các app versions.
- [ ] Những constraint/index quan trọng được kiểm bằng catalog và hành vi SQL thực.
- [ ] Test không chỉ assert metadata success mà còn thao tác repository/API thật.
- [ ] Assertion cần committed state không chỉ đọc dữ liệu trong transaction chưa commit.
- [ ] Có kịch bản lỗi commit, timeout hoặc kết quả không chắc chắn khi liên quan.
- [ ] Outbox/broker side effects được kiểm riêng với correlation/event IDs.
- [ ] Test destructive được cách ly bằng database/container riêng.
- [ ] Fixture, schema, container và context cache có vòng đời tương thích trong CI.
- [ ] Có log SQLState, migration version/checksum, schema state và correlation ID, không lộ secrets.
- [ ] CI phân tầng test nhanh và test migration chuyên sâu theo rủi ro.
- [ ] Báo cáo kết quả nêu rõ đã kiểm đường nâng cấp nào, không chỉ “migration passed”.

## Kết luận

**Migration lỗi không phải lúc nào cũng là rollback sạch; migration thành công trong history không phải lúc nào cũng là schema và ứng dụng đúng.** Một sự cố có thể nằm ở transaction boundary, nontransactional DDL, backfill partial, checksum/version conflict, lock, hoặc compatibility giữa các phiên bản ứng dụng đang chạy đồng thời.

Quy trình an toàn là **dừng khuếch đại lỗi → thu thập history và trạng thái vật lý → phân loại transaction/side effect → chọn remediation có kiểm soát → xác minh schema, dữ liệu và hành vi nghiệp vụ**. Kết hợp Flyway/Liquibase với PostgreSQL Testcontainers, JUnit/Spring TestContext, kiểm incremental upgrade, fault injection và chiến lược expand–migrate–contract sẽ giúp nhóm phát hiện sớm lỗi migration, tránh sửa metadata để che vấn đề thật và vận hành bộ integration test ổn định trong CI.
