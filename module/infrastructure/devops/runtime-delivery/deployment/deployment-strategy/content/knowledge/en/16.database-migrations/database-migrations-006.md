# Đánh giá khóa bảng, thời gian chạy và ảnh hưởng của thay đổi schema

Database migration thường được xem là một bước kỹ thuật trong quá trình phát hành, nhưng một câu lệnh thay đổi schema có thể ảnh hưởng trực tiếp tới request production. Một thao tác DDL có thể phải chờ transaction đang mở, giữ khóa làm chặn truy vấn, quét hoặc viết lại hàng triệu dòng, tạo index tiêu tốn I/O, làm tăng WAL/binlog và khiến replica bị trễ. Vì vậy, đánh giá migration không chỉ là xác nhận SQL chạy đúng; cần dự đoán **khóa nào được lấy, thời gian chờ và thời gian giữ khóa, lượng tài nguyên tiêu thụ, ảnh hưởng tới ứng dụng và khả năng phục hồi**.

Bài này hướng dẫn cách phân loại thay đổi schema, đọc rủi ro khóa trên PostgreSQL và MySQL, ước lượng thời gian, thực hiện online DDL hoặc backfill theo batch, theo dõi tác động và lập kế hoạch dừng/rollback. Các hành vi cụ thể phụ thuộc engine, phiên bản, storage engine, loại bảng và cấu hình; luôn xác minh trên đúng môi trường trước khi chạy production.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt thời gian chờ khóa, thời gian giữ khóa và tổng thời gian migration.
2. Nhận diện DDL chỉ đổi metadata, DDL cần scan/rewrite và DDL xây dựng index.
3. Đánh giá table lock, row lock và metadata lock trong PostgreSQL/MySQL.
4. Ước lượng tác động của migration lên latency, I/O, CPU, disk, WAL/binlog và replication lag.
5. Chọn online DDL, concurrent index hoặc backfill theo batch khi phù hợp.
6. Dùng lock timeout, statement timeout, monitoring và runbook để giới hạn rủi ro.
7. Kết hợp migration với Rolling Update, Blue-Green, Canary và expand-migrate-contract.

## 1. Migration có thể tác động tới production như thế nào?

### 1.1. Ba khoảng thời gian cần phân biệt

Tổng thời gian một migration có thể chia thành:

- **Lock wait time:** thời gian chờ lấy được khóa cần thiết. DDL có thể chưa bắt đầu làm việc nhưng đã nằm trong hàng đợi khóa.
- **Lock hold time:** thời gian giữ khóa có thể chặn hoặc hạn chế transaction khác. Một số thao tác giữ khóa mạnh chỉ trong thời gian ngắn; một số thao tác giữ lâu trong suốt quá trình scan/rewrite.
- **Execution time:** thời gian thực hiện công việc như scan bảng, copy dữ liệu, tạo index, validate constraint hoặc cập nhật metadata. Một phần thời gian này có thể chạy đồng thời với DML nếu engine và loại DDL hỗ trợ.

Thời gian tổng có thể biểu diễn khái quát:

\[
T_{migration} = T_{wait} + T_{execute} + T_{commit/cleanup}
\]

Không được nhầm một DDL chạy “online” với DDL không có lock. Online DDL thường vẫn cần lấy metadata lock hoặc lock ngắn ở đầu/cuối; nó chủ yếu giảm thời gian chặn DML trong phần việc dài.

### 1.2. Các loại tác động

| Loại tác động | Biểu hiện | Hệ quả có thể gặp |
| --- | --- | --- |
| Lock contention | DDL chờ transaction hoặc DML chờ DDL | Request treo, connection pool cạn, p95/p99 tăng |
| Table scan | Đọc toàn bộ hoặc phần lớn bảng | Tăng I/O, cache churn, cạnh tranh với query ứng dụng |
| Table rewrite/copy | Tạo lại dữ liệu hoặc cấu trúc bảng | Tốn CPU, disk, I/O, WAL/binlog và thời gian |
| Index build | Đọc bảng và tạo cấu trúc index | Tăng I/O, CPU, disk tạm và replication traffic |
| Constraint validation | Kiểm tra dữ liệu hiện có | Scan bảng, lock theo engine và thời gian chạy dài |
| Backfill | Cập nhật nhiều dòng theo batch | Tăng write load, WAL/binlog, dead tuple, replica lag |
| Metadata lock | Thay đổi định nghĩa bảng/schema | Có thể bị transaction dài giữ chặn; DDL chờ có thể làm query mới xếp hàng |
| Replica catch-up | Replica xử lý log phát sinh từ migration | Read replica trễ, failover readiness giảm |

```mermaid
flowchart TD
    A[Review schema diff] --> B[Kiểm tra engine, version và dữ liệu]
    B --> C[Rehearsal: lock, runtime, disk, log]
    C --> D{Có đủ headroom và compatibility?}
    D -- Không --> E[Đổi thiết kế hoặc lịch chạy]
    D -- Có --> F[Chạy migration có timeout]
    F --> G[Theo dõi lock, latency, I/O và replica]
    G --> H{Vượt stop condition?}
    H -- Có --> I[Pause/abort theo runbook]
    H -- Không --> J[Validate schema và dữ liệu]
    J --> K[Tiếp tục rollout / contract sau rollback window]
```

### 1.3. Tại sao một câu lệnh ngắn có thể gây outage?

Một lệnh `ALTER TABLE` chỉ có vài chục ký tự nhưng có thể cần lock mạnh. Nếu transaction khác đang mở và giữ lock lâu, DDL phải chờ. Trong một số hệ quản trị, khi DDL mạnh đã chờ trong hàng đợi, các query mới cũng có thể bị xếp sau nó dù bản thân chúng chỉ cần lock nhẹ. Kết quả là nhiều request cùng bị chặn, connection pool tăng và dịch vụ có thể timeout.

Ngược lại, một thao tác tạo index mất 20 phút nhưng cho phép DML tiếp tục có thể ít ảnh hưởng hơn một DDL mất 100 ms nhưng giữ lock độc quyền làm dừng toàn bộ truy cập bảng. Vì vậy, hãy đánh giá cả thời gian chạy lẫn mức độ và thời gian giữ khóa.

## 2. Phân loại thay đổi schema trước khi chọn cách chạy

### 2.1. Thay đổi metadata đơn giản

Một số thao tác chỉ cần thay đổi metadata hoặc có thể hoàn thành rất nhanh trên phiên bản engine cụ thể. Ví dụ thêm một cột nullable không có default phức tạp có thể là thao tác metadata-only ở một số engine/phiên bản. Tuy nhiên, nó vẫn cần lock để cập nhật định nghĩa bảng và có thể chờ transaction đang sử dụng bảng.

Không suy luận “thêm cột luôn nhanh”. Default có tính volatile, thay đổi kiểu dữ liệu, constraint, generated column hoặc đặc điểm storage có thể làm engine phải đánh giá hay viết lại dữ liệu.

### 2.2. Thay đổi cần scan hoặc rewrite

Các thao tác sau thường có khả năng tốn thời gian theo kích thước dữ liệu:

- Đổi kiểu cột cần chuyển đổi từng giá trị.
- Đặt `NOT NULL` hoặc thêm constraint cần xác minh dữ liệu hiện có.
- Thay đổi encoding/collation hoặc cấu trúc lưu trữ.
- Thêm cột có default cần materialize trên phiên bản/engine cũ.
- Rebuild hoặc copy bảng.
- Backfill hàng triệu dòng.

Một scan có thể chỉ đọc dữ liệu, nhưng vẫn tiêu thụ I/O và buffer cache. Rewrite/copy còn cần ghi dữ liệu mới, log transaction và disk tạm. Hãy đo riêng hai loại này.

### 2.3. Tạo, xóa hoặc thay đổi index

Index build thường đọc bảng và tạo cấu trúc index. Tác động phụ thuộc thuật toán:

- Tạo index thông thường có thể lấy lock làm hạn chế ghi hoặc đọc trong quá trình build.
- Cách tạo concurrent/online cho phép một số DML tiếp tục nhưng thường cần nhiều lượt scan, thêm bước xác minh và có thể kéo dài hơn.
- Rebuild index có thể cần dung lượng tạm gần với kích thước index mới.
- Index mới làm tăng chi phí INSERT/UPDATE/DELETE và dung lượng lưu trữ sau khi hoàn tất.

Index không phải lúc nào cũng cải thiện hiệu năng tổng thể. Index thừa làm write chậm hơn và tăng I/O; cần xem query plan và workload trước khi thêm.

### 2.4. Bảng đánh giá sơ bộ

| Thay đổi | Công việc có thể phát sinh | Rủi ro chính | Việc cần xác minh |
| --- | --- | --- | --- |
| Thêm cột nullable | Metadata update hoặc rewrite tùy engine/version | Lock ngắn, transaction chờ | Engine version, default, table size |
| Thêm cột với default | Metadata-only ở một số trường hợp; có thể rewrite ở trường hợp khác | Scan/rewrite, lock, log tăng | Default constant/volatile, phiên bản DB |
| Đổi kiểu cột | Scan, cast, rewrite, rebuild index | Thời gian dài, lock và disk | Kiểu cũ/mới, dữ liệu không chuyển đổi được |
| Thêm `NOT NULL` | Kiểm tra dữ liệu, constraint validation | Scan, lock và lỗi nếu còn NULL | Có thể thêm constraint rồi validate riêng không |
| Thêm foreign key | Kiểm tra dữ liệu và khóa các bảng liên quan | Chặn DML, scan lớn | Kích thước cả hai bảng, orphan rows |
| Tạo index | Scan và ghi index | I/O, CPU, disk, lock | Online/concurrent algorithm và write load |
| Xóa cột/bảng | Thay đổi metadata; cleanup vật lý có thể khác | Consumer cũ lỗi, lock, dữ liệu mất | Không còn consumer, backup và rollback |
| Backfill dữ liệu | Nhiều transaction UPDATE | WAL/binlog, bloat, replica lag | Batch size, throttle, idempotency |

Đây là ma trận định hướng, không phải cam kết về lock mode. Cần xem tài liệu đúng phiên bản database và thử nghiệm trên schema/dữ liệu tương tự production.

## 3. Khóa bảng và metadata lock

### 3.1. Phân biệt row lock, table lock và metadata lock

- **Row lock:** khóa một hoặc nhiều hàng, thường do UPDATE/DELETE hoặc SELECT FOR UPDATE tạo ra. Transaction khác có thể vẫn thao tác hàng khác.
- **Table lock:** khóa ở mức bảng, có thể ngăn một số loại truy cập hoặc DDL tùy lock mode.
- **Metadata lock (MDL):** bảo vệ định nghĩa bảng/schema trong lúc truy vấn hoặc thay đổi cấu trúc. MySQL dùng metadata lock; PostgreSQL quản lý catalog và relation lock với cơ chế lock riêng.

Một câu lệnh DDL có thể cần lock bảng dù không sửa từng row. Một transaction SELECT kéo dài cũng có thể giữ lock/metadata reference khiến DDL không thể hoàn tất. Hãy kiểm tra transaction age và lock graph thay vì chỉ nhìn CPU.

### 3.2. PostgreSQL: lock mode và DDL

PostgreSQL có nhiều table-level lock mode. Một số ví dụ thường gặp:

| Thao tác | Lock tham khảo | Ghi chú |
| --- | --- | --- |
| SELECT thông thường | `ACCESS SHARE` | Thường tương thích với nhiều lock khác; bị chặn bởi `ACCESS EXCLUSIVE` |
| INSERT/UPDATE/DELETE | `ROW EXCLUSIVE` | Cũng dùng row-level locks khi sửa dữ liệu |
| CREATE INDEX thông thường | `SHARE` | Có thể chặn DML trong lúc build |
| CREATE INDEX CONCURRENTLY | Lock nhẹ hơn trên bảng trong phần lớn quá trình | Cho phép DML nhưng có thêm scan/wait và giới hạn transaction |
| Nhiều dạng ALTER TABLE | Thường `ACCESS EXCLUSIVE` trừ subcommand có quy định khác | Có thể chặn cả SELECT trong thời gian giữ lock |

Lock mode chính xác phụ thuộc subcommand và phiên bản. Không nên áp dụng một nhãn lock cho mọi `ALTER TABLE`; hãy kiểm tra PostgreSQL documentation và xác nhận trong staging. Điểm quan trọng là `ACCESS EXCLUSIVE` xung đột với mọi table-level lock khác, kể cả `ACCESS SHARE` của SELECT.

### 3.3. Transaction dài có thể chặn DDL

Một transaction mở lâu có thể:

- Giữ lock trên bảng dù ứng dụng không còn gửi câu lệnh mới.
- Giữ snapshot cũ khiến vacuum không thu hồi được phiên bản row cũ.
- Làm DDL chờ lấy lock.
- Khi DDL đang chờ lock mạnh, query mới có thể xếp hàng sau yêu cầu đó.

Trước migration, tìm transaction idle-in-transaction, transaction có thời gian mở lâu và query bị chặn. Không kill transaction tùy tiện; xác định owner, tác động và cách rollback transaction trước.

### 3.4. PostgreSQL: kiểm tra lock và blocker

Các truy vấn chỉ đọc tham khảo:

```sql
-- Transaction/query đang chạy lâu hoặc chờ lock
SELECT
    pid,
    usename,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start AS transaction_age,
    pg_blocking_pids(pid) AS blocked_by,
    left(query, 160) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
```

```sql
-- Lock trên bảng cần migration
SELECT
    l.pid,
    l.mode,
    l.granted,
    a.state,
    now() - a.xact_start AS transaction_age,
    left(a.query, 160) AS query_sample
FROM pg_locks AS l
LEFT JOIN pg_stat_activity AS a ON a.pid = l.pid
WHERE l.relation = 'public.orders'::regclass
ORDER BY l.granted, a.xact_start NULLS LAST;
```

Tên bảng trong ví dụ cần thay theo schema/table thực tế. `pg_blocking_pids` hữu ích để tìm blocker; cần xem toàn bộ chuỗi blocker nếu nhiều transaction chặn lẫn nhau.

### 3.5. MySQL: metadata lock

MySQL sử dụng metadata lock để bảo vệ metadata của bảng. Một transaction đã truy cập bảng có thể giữ metadata lock tới khi transaction kết thúc. DDL cần metadata lock độc quyền để thay đổi định nghĩa, vì vậy transaction dài có thể khiến `ALTER TABLE` chờ.

Một DDL đang chờ metadata lock cũng có thể khiến các query mới bị xếp sau nó tùy thứ tự hàng đợi và loại lock. Khi đó, dù DDL chưa chạy phần copy/rebuild, ứng dụng vẫn có thể thấy request treo và connection tăng.

Kiểm tra metadata lock qua Performance Schema nếu được bật:

```sql
SELECT
    OBJECT_SCHEMA,
    OBJECT_NAME,
    LOCK_TYPE,
    LOCK_DURATION,
    LOCK_STATUS,
    OWNER_THREAD_ID
FROM performance_schema.metadata_locks
WHERE OBJECT_SCHEMA = 'production'
  AND OBJECT_NAME = 'orders';
```

Có thể đối chiếu transaction đang mở trong `information_schema.innodb_trx` và thread/query tương ứng trong Performance Schema. Quyền đọc Performance Schema và tên cột có thể khác theo phiên bản/cấu hình.

### 3.6. Không dùng kill query như biện pháp đầu tiên

Kết thúc session có thể giải phóng lock nhưng cũng có thể rollback một transaction lớn, tạo thêm I/O và kéo dài phục hồi. Trước khi terminate:

1. Xác định session đang giữ lock hay đang chờ.
2. Xác định owner/service và transaction có side effect gì.
3. Kiểm tra rollback time và ảnh hưởng connection pool.
4. Ưu tiên yêu cầu ứng dụng kết thúc transaction đúng cách nếu có thể.
5. Chỉ terminate theo runbook và quyền được duyệt.

## 4. PostgreSQL: chọn cách chạy DDL phù hợp

### 4.1. Thêm cột với default

Trên PostgreSQL 11 trở lên, thêm cột với một default hằng số thường có thể tránh rewrite toàn bộ bảng bằng cách lưu default trong metadata cho các row cũ. Tuy nhiên, thao tác vẫn cần lock trên bảng và có thể chờ transaction đang mở. Default volatile hoặc các trường hợp khác có thể có hành vi khác.

Ví dụ:

```sql
ALTER TABLE orders
ADD COLUMN source VARCHAR(30) DEFAULT 'web';
```

Trước khi chạy, xác minh phiên bản PostgreSQL, kiểu default và kích thước/hoạt động của bảng. Nếu cần tương thích với code cũ, kiểm tra ứng dụng có chịu được cột mới và giá trị mặc định hay không.

### 4.2. Tạo index concurrent

Với bảng đang nhận traffic ghi, `CREATE INDEX CONCURRENTLY` thường phù hợp hơn tạo index thông thường vì cho phép INSERT/UPDATE/DELETE tiếp tục trong phần lớn quá trình build:

```sql
CREATE INDEX CONCURRENTLY idx_orders_created_at
ON orders (created_at);
```

Lưu ý:

- PostgreSQL thực hiện nhiều giai đoạn/scan và có thể phải chờ transaction cũ.
- Index concurrent thường tốn thời gian và tài nguyên hơn build thông thường.
- Không chạy trong transaction block.
- Nếu thất bại, có thể để lại index trạng thái `INVALID`; cần kiểm tra và xử lý trước khi chạy lại.
- Concurrent không có nghĩa không dùng lock hoặc không ảnh hưởng I/O.

Kiểm tra trạng thái index sau khi chạy:

```sql
SELECT
    indexrelid::regclass AS index_name,
    indisvalid,
    indisready
FROM pg_index
WHERE indexrelid = 'idx_orders_created_at'::regclass;
```

Nếu index invalid, xác định nguyên nhân trước khi drop/recreate. `DROP INDEX CONCURRENTLY` cũng có giới hạn transaction tương tự; xem đúng phiên bản trước khi dùng.

### 4.3. Thêm constraint rồi validate riêng

Với một số constraint như CHECK hoặc FOREIGN KEY, PostgreSQL cho phép thêm ở trạng thái `NOT VALID`, sau đó xác minh dữ liệu hiện có bằng `VALIDATE CONSTRAINT`:

```sql
ALTER TABLE orders
ADD CONSTRAINT orders_total_nonnegative
CHECK (total_amount >= 0) NOT VALID;
```

Sau khi xử lý dữ liệu cũ và theo dõi ghi mới:

```sql
ALTER TABLE orders
VALIDATE CONSTRAINT orders_total_nonnegative;
```

`NOT VALID` tránh scan toàn bộ dữ liệu cũ ngay ở bước thêm constraint, nhưng constraint vẫn được áp dụng cho các row mới hoặc row bị thay đổi theo quy tắc PostgreSQL. `VALIDATE` vẫn phải scan dữ liệu và tiêu thụ tài nguyên; lock mode và tương tác với DML khác với thao tác thêm constraint thông thường. Hãy kiểm tra tài liệu phiên bản đang chạy.

### 4.4. Đổi kiểu dữ liệu

Ví dụ:

```sql
ALTER TABLE orders
ALTER COLUMN external_code TYPE VARCHAR(200);
```

Đổi kiểu có thể cần rewrite bảng hoặc index tùy cặp kiểu, USING expression và phiên bản. Cần xem xét:

- Có giá trị nào không cast được không?
- Có index, constraint, view, function hoặc foreign key phụ thuộc không?
- Có cần lock mạnh trong suốt thao tác không?
- Dung lượng tạm và WAL có đủ không?
- Replica có theo kịp lượng WAL phát sinh không?

Với thay đổi rủi ro cao, cân nhắc thêm cột mới, dual-write/backfill, chuyển consumer rồi contract thay vì đổi trực tiếp một cột lớn đang được sử dụng.

### 4.5. Đặt timeout có chủ đích

PostgreSQL hỗ trợ `lock_timeout` để giới hạn thời gian chờ lock và `statement_timeout` để giới hạn thời gian chạy statement:

```sql
SET lock_timeout = '3s';
SET statement_timeout = '15min';

ALTER TABLE orders
ADD COLUMN source VARCHAR(30);
```

Đặt timeout trong đúng session/migration connection và chọn theo loại thao tác. `lock_timeout` không giới hạn thời gian thực thi sau khi lấy được lock; `statement_timeout` giới hạn tổng thời gian statement. Timeout giúp DDL thất bại có kiểm soát thay vì chờ vô hạn, nhưng không thay thế việc chọn cửa sổ và thiết kế migration an toàn.

## 5. MySQL: online DDL và metadata lock

### 5.1. ALGORITHM và LOCK

MySQL InnoDB có các thuật toán DDL phổ biến:

| Algorithm | Ý nghĩa khái quát | Tác động |
| --- | --- | --- |
| `INSTANT` | Thay đổi metadata cho các thao tác được hỗ trợ | Thường nhanh, không rebuild dữ liệu; vẫn cần metadata lock ngắn |
| `INPLACE` | Thực hiện thay đổi trong engine mà không nhất thiết copy toàn bảng theo cách COPY | Có thể vẫn rebuild/scan, tốn I/O và tài nguyên |
| `COPY` | Tạo cấu trúc bảng mới và copy dữ liệu | Thường tốn thời gian, disk và có giới hạn DML lớn hơn |

Tùy operation, MySQL có thể hỗ trợ `LOCK=NONE`, `LOCK=SHARED` hoặc `LOCK=EXCLUSIVE`. `LOCK=NONE` cho phép concurrent DML trong phần được hỗ trợ, nhưng không có nghĩa không có metadata lock ở đầu/cuối hoặc không có tác động tài nguyên.

Khả năng `INSTANT`/`INPLACE`/`LOCK=NONE` phụ thuộc phiên bản MySQL, InnoDB, loại bảng, row format và thao tác cụ thể. Đừng lấy ví dụ từ một phiên bản khác áp dụng trực tiếp cho production.

### 5.2. Yêu cầu thuật toán rõ ràng

Nếu cần tránh fallback âm thầm sang thuật toán tốn kém, có thể yêu cầu thuật toán và mức lock mà môi trường phải hỗ trợ:

```sql
ALTER TABLE orders
ADD COLUMN source VARCHAR(30) NULL,
ALGORITHM=INSTANT;
```

Hoặc với thao tác được xác nhận hỗ trợ online:

```sql
ALTER TABLE orders
ADD INDEX idx_orders_created_at (created_at),
ALGORITHM=INPLACE,
LOCK=NONE;
```

Nếu server không hỗ trợ combination đó, câu lệnh có thể thất bại thay vì tự chuyển sang cách khác. Đây thường là hành vi mong muốn trong change có ràng buộc an toàn, nhưng cần xác nhận cú pháp và khả năng trên đúng phiên bản trước khi phát hành.

### 5.3. Metadata lock và transaction dài

Một transaction mở lâu có thể giữ metadata lock trên bảng. Khi DDL cần exclusive metadata lock, nó sẽ chờ. Kiểm tra transaction age, `performance_schema.metadata_locks`, process list và trạng thái InnoDB trước migration.

`lock_wait_timeout` của MySQL kiểm soát thời gian chờ metadata lock; đây không phải giới hạn thời gian thực thi toàn bộ DDL. Cần đặt trong session migration và có kế hoạch khi timeout. Không tăng timeout thật cao để “chắc chắn chạy được” vì có thể làm hàng đợi query bị kéo dài.

### 5.4. Dung lượng và log

Online DDL vẫn có thể cần temporary space, online alter log, redo/undo, binlog và tài nguyên I/O. Theo dõi dung lượng disk, filesystem, InnoDB tablespace, tốc độ sinh log và replica apply rate. Một DDL hoàn tất ở primary nhưng replica chưa apply xong có thể làm read traffic trễ hoặc failover không sẵn sàng.

## 6. Ước lượng thời gian và tài nguyên trước migration

### 6.1. Những yếu tố quyết định thời gian

- Kích thước bảng và số row.
- Phân bố row, độ rộng row và số page.
- Index hiện có và index cần rebuild.
- Tốc độ storage, IOPS, throughput và cache hit.
- Concurrent workload: query, write, vacuum/purge, backup và replication.
- Lock wait do transaction dài.
- Engine version và thuật toán DDL.
- Trigger, constraint, foreign key và partitioning.
- Disk tạm, WAL/binlog và replica apply capacity.

Không ước lượng chỉ dựa trên số row. Một bảng ít row nhưng row lớn hoặc nhiều index có thể tốn thời gian hơn dự kiến.

### 6.2. Rehearsal trên dữ liệu gần production

Trước khi chạy production:

1. Dùng bản sao schema và dữ liệu có kích thước/phân bố tương tự.
2. Giữ cấu hình engine, phiên bản, extension và index tương đồng.
3. Chạy workload nền đại diện trong lúc migration.
4. Ghi thời gian lock wait, execution, CPU, I/O, disk, WAL/binlog và replica lag.
5. Kiểm tra request latency và lock queue trong suốt quá trình.
6. Lặp lại nếu thay đổi thuật toán, batch size hoặc schema.

Test trên bảng nhỏ không thể dự đoán tuyến tính thời gian trên bảng lớn. Cần thêm buffer cho peak traffic, sự khác biệt dữ liệu và thời gian phục hồi nếu thao tác phải dừng.

### 6.3. Ước lượng scan/rewrite

Một ước lượng đơn giản cho scan có thể dựa trên dung lượng dữ liệu và throughput đọc thực tế:

\[
T_{scan} \approx \frac{DataSize}{EffectiveReadThroughput}
\]

Rewrite/copy cần đọc và ghi, có thể tạo log và index mới:

\[
T_{rewrite} \approx \frac{ReadBytes + WriteBytes + IndexWork}{EffectiveThroughput}
\]

Đây chỉ là mô hình sơ bộ. Effective throughput bị ảnh hưởng bởi workload đồng thời, cache, random I/O, lock và replication. Benchmark trên môi trường tương tự đáng tin hơn việc dùng thông số tối đa của storage.

### 6.4. Kiểm tra dung lượng trống

Trước migration, xác nhận đủ chỗ cho:

- Index hoặc table copy mới.
- Temporary files và sort/build workspace.
- WAL/binlog/redo/undo trong thời gian migration.
- Replica relay log hoặc archive log.
- Backup và snapshot theo policy.
- Khoảng trống vận hành để tránh filesystem đầy.

Disk đầy giữa migration có thể làm thao tác thất bại, tăng downtime hoặc khiến replication dừng. Không chỉ kiểm tra dung lượng data directory; cần kiểm tra mount point và volume chứa temporary/log files.

## 7. Backfill an toàn theo batch

### 7.1. Vì sao không cập nhật toàn bảng một lần?

Một lệnh `UPDATE` hàng triệu row trong một transaction có thể:

- Giữ row lock lâu và chặn transaction khác.
- Tạo lượng WAL/binlog/undo lớn.
- Tăng replication lag.
- Làm phình bảng/index hoặc tăng dead tuple.
- Tạo rollback rất lâu nếu phải hủy.
- Làm transaction log hoặc disk tạm cạn.

Backfill theo batch nhỏ giúp giới hạn thời gian mỗi transaction, quan sát được tiến độ và có thể điều chỉnh tốc độ. Batch size không nên chọn theo một con số cố định; cần benchmark và theo dõi downstream.

### 7.2. Ví dụ batch theo khóa tăng dần

Giả sử cần điền `display_name` từ `customer_name`. Có thể cập nhật theo khoảng khóa:

```sql
UPDATE customers
SET display_name = customer_name
WHERE id > :last_id
  AND id <= :next_id
  AND display_name IS NULL;
```

Sau mỗi batch:

1. Commit transaction.
2. Ghi checkpoint `next_id`.
3. Đo thời gian, số row, lock wait, replication lag và lỗi.
4. Nghỉ hoặc giảm batch khi tải tăng.
5. Tiếp tục từ checkpoint đã xác minh.

Điều kiện `display_name IS NULL` giúp một số lần chạy lại không ghi đè dữ liệu đã được cập nhật bởi ứng dụng, nhưng cần xác định rõ semantics nếu null là giá trị hợp lệ. Với dữ liệu thay đổi đồng thời, thiết kế dual-write hoặc watermark để tránh bỏ sót row mới.

### 7.3. Chọn batch size và throttle

Có thể bắt đầu với batch nhỏ, ví dụ vài trăm hoặc vài nghìn row, rồi tăng nếu thời gian transaction và replication lag ổn định. Theo dõi:

- Thời gian mỗi batch và lock wait.
- Rows affected và số row còn lại.
- CPU, I/O, disk và log generation.
- Database connection, deadlock và query latency.
- Replica lag và queue backlog.
- Tải ứng dụng trong cùng thời gian.

Nếu latency production hoặc replica lag vượt ngưỡng, giảm batch, tăng thời gian nghỉ hoặc pause job. Backfill nên có rate limit và khả năng tiếp tục, không chạy như một transaction khổng lồ.

### 7.4. Idempotency và concurrency

Backfill phải được thiết kế để chạy lại an toàn sau lỗi. Cần xác định:

- Checkpoint được lưu sau khi commit hay trước khi commit?
- Nếu job chết giữa batch, có thể chạy lại batch mà không tạo sai dữ liệu không?
- Ứng dụng có ghi cùng field trong lúc backfill không?
- Có cần optimistic condition hoặc version column để tránh ghi đè cập nhật mới?
- Nhiều worker có thể chạy chồng lấn không?

Không dùng checkpoint chỉ dựa trên `MAX(id)` nếu ID có thể được tạo ngoài thứ tự hoặc có transaction chèn row cũ hơn watermark. Cần chiến lược quét lại khoảng, timestamp/watermark hoặc đối soát cuối để bảo đảm đầy đủ.

## 8. Constraint và index với ít gián đoạn

### 8.1. Thêm constraint sau khi dữ liệu đã sạch

Trước khi thêm `NOT NULL`, CHECK hoặc foreign key, kiểm tra dữ liệu hiện tại:

```sql
SELECT COUNT(*)
FROM orders
WHERE total_amount IS NULL OR total_amount < 0;
```

Xử lý dữ liệu không hợp lệ theo nghiệp vụ, sau đó thêm constraint bằng phương pháp phù hợp với engine. Không tự động gán giá trị mặc định cho record cũ nếu chưa xác nhận semantics.

### 8.2. PostgreSQL: thêm CHECK rồi validate

```sql
ALTER TABLE orders
ADD CONSTRAINT orders_total_nonnegative
CHECK (total_amount >= 0) NOT VALID;

ALTER TABLE orders
VALIDATE CONSTRAINT orders_total_nonnegative;
```

Tách bước thêm constraint và validate giúp kiểm soát thời điểm scan dữ liệu cũ. Vẫn cần theo dõi lock, scan và workload; validation có thể tiêu thụ I/O đáng kể.

### 8.3. PostgreSQL: index concurrent

```sql
CREATE INDEX CONCURRENTLY idx_orders_customer_created
ON orders (customer_id, created_at);
```

Chọn thứ tự cột theo query pattern và selectivity phù hợp. Concurrent build không chặn DML như index build thông thường nhưng cần nhiều scan và có thể chờ transaction lâu. Sau khi tạo, kiểm tra `indisvalid`, query plan và write overhead.

### 8.4. MySQL: online index/DDL

Với InnoDB, kiểm tra khả năng `ALGORITHM=INPLACE` và `LOCK=NONE` cho thao tác cụ thể. Nếu yêu cầu không thỏa, để câu lệnh thất bại có kiểm soát thay vì fallback sang COPY trong giờ cao điểm. Theo dõi online alter log, temporary disk, metadata lock và replica lag.

### 8.5. Index có thể làm chậm ghi sau migration

Sau khi index được tạo, mỗi INSERT/UPDATE/DELETE có thể cần cập nhật thêm index. Đánh giá:

- Tần suất ghi của bảng.
- Kích thước index và cache footprint.
- Index có trùng hoặc prefix với index khác không.
- Query plan có thực sự sử dụng index không.
- Có làm tăng write amplification hoặc vacuum/purge work không.

Không giữ index chỉ vì migration tạo thành công; cần xác nhận lợi ích và chi phí sau triển khai.

## 9. Tích hợp migration với deployment strategy

### 9.1. Rolling Update

Trong Rolling Update, Pod cũ và mới có thể cùng hoạt động. Migration phải giữ schema tương thích với cả hai phiên bản:

1. Expand schema theo hướng không phá code cũ.
2. Deploy ứng dụng mới có thể đọc/ghi schema mới và cũ trong giai đoạn chuyển tiếp.
3. Backfill theo batch và kiểm tra dữ liệu.
4. Chuyển toàn bộ consumer sang cấu trúc mới.
5. Hết rollback window rồi mới contract schema cũ.

Không chạy migration rename/drop cột ngay trước khi rollout nếu Pod cũ còn truy cập cột đó.

### 9.2. Blue-Green

Blue và Green có thể cùng dùng database. Nếu Green migration làm Blue không đọc được schema, rollback bằng cách đổi Service selector sẽ không đủ. Giữ schema tương thích với Blue trong toàn bộ rollback window; chỉ contract sau khi quyết định giữ Green lâu dài và có phương án phục hồi.

### 9.3. Canary

Canary chỉ nhận một phần traffic nhưng có thể ghi dữ liệu dùng chung. Nếu Canary tạo giá trị enum mới hoặc event schema mới mà consumer Stable không hiểu, sự cố có thể lan ra toàn hệ thống. Trước khi mở Canary, xác minh producer/consumer compatibility và dữ liệu shared.

### 9.4. Recreate

Recreate giảm thời gian hai phiên bản cùng chạy trong cùng Deployment nhưng không loại bỏ consumer cũ bên ngoài, worker khác, mobile client hoặc message trong queue. Migration phá vỡ vẫn có thể làm rollback code cũ thất bại. Cần kiểm tra dữ liệu và dependency trước khi thực hiện.

## 10. Monitoring trong và sau migration

### 10.1. Chỉ số cần theo dõi

| Nhóm | Chỉ số | Dấu hiệu rủi ro |
| --- | --- | --- |
| Lock | Lock wait, blocker age, blocked sessions | DDL chờ lâu, query queue tăng |
| Query | p95/p99, timeout, deadlock, active connections | Request chậm hoặc pool cạn |
| Compute | CPU, memory, I/O wait, cache hit | DB bị tranh chấp tài nguyên |
| Storage | Disk free, temporary space, table/index growth | Có nguy cơ hết dung lượng |
| Transaction log | WAL/binlog/redo generation và archive | Log tăng nhanh hoặc archive không theo kịp |
| Replication | Replica lag, apply rate, replication slot/relay log | Read replica stale hoặc failover readiness giảm |
| Application | Error rate, latency, pool wait, retry | Ảnh hưởng user-facing service |
| Data | Row count, null count, checksum/sample validation | Backfill thiếu hoặc sai |

### 10.2. PostgreSQL replication và WAL

Migration ghi nhiều dữ liệu hoặc tạo index có thể làm WAL tăng. Theo dõi replica lag, replication slot giữ WAL, archive throughput và dung lượng ổ đĩa. Nếu replica không theo kịp, read traffic có thể đọc dữ liệu cũ; failover có thể kéo dài hoặc không đáp ứng RPO.

### 10.3. MySQL replication và binlog

DDL và backfill tạo binlog/redo/undo tùy cấu hình. Replica cần apply thay đổi và có thể bị trễ nếu migration tạo lượng log lớn hoặc query dài. Theo dõi replication lag, applier worker, relay log, disk và trạng thái replica trước khi tiếp tục batch.

### 10.4. Xác minh dữ liệu sau migration

Không chỉ dựa vào exit code. Kiểm tra:

- Row count trước/sau và số row được backfill.
- Số giá trị null hoặc vi phạm constraint.
- Sample record theo các trường hợp biên.
- Tổng tiền, số lượng, checksum hoặc aggregate theo nghiệp vụ.
- Replica đã apply tới vị trí log cần thiết.
- Ứng dụng mới và cũ có thể đọc dữ liệu trong rollback window.

## 11. Dừng, rollback và phục hồi migration

### 11.1. Khi nào nên dừng migration?

Đặt stop condition trước khi chạy, ví dụ:

- Lock wait vượt giới hạn đã duyệt.
- p95/p99 hoặc error rate production vượt ngưỡng.
- Database connection pool gần cạn.
- Disk free xuống dưới safety reserve.
- Replica lag vượt RPO hoặc ngưỡng vận hành.
- Deadlock, timeout hoặc query cancellation tăng bất thường.
- Backfill làm tăng queue backlog hoặc ảnh hưởng luồng ghi cốt lõi.

Khi vi phạm, dừng hoặc pause theo cách phù hợp với loại migration. Không tự động kill process nếu thao tác đang ở giai đoạn commit/cleanup; kiểm tra trạng thái database và tài liệu engine trước.

### 11.2. DDL rollback không phải lúc nào cũng đơn giản

Một số DDL PostgreSQL có thể nằm trong transaction và rollback được; `CREATE INDEX CONCURRENTLY` là ngoại lệ không chạy trong transaction block. MySQL DDL thường có implicit commit và khả năng atomic DDL phụ thuộc phiên bản/operation; không giả định có thể `ROLLBACK` toàn bộ câu lệnh sau khi đã hoàn tất.

Với thao tác destructive như drop column/table hoặc rewrite semantics, rollback có thể cần backup/restore, forward migration hoặc phục hồi dữ liệu riêng. Restore có thể làm mất thay đổi hợp lệ phát sinh sau backup, nên phải đánh giá RPO và quy trình point-in-time recovery.

### 11.3. Ưu tiên forward-fix khi dữ liệu đã chuyển

Nếu ứng dụng mới đã ghi dữ liệu theo cấu trúc mới, quay lại schema cũ có thể làm mất dữ liệu hoặc khiến ứng dụng không đọc được. Trong nhiều trường hợp, forward-fix an toàn hơn:

- Sửa code để hỗ trợ cả schema trung gian.
- Khôi phục index/constraint bị thiếu.
- Backfill dữ liệu còn thiếu hoặc chuyển đổi lại theo batch.
- Tạo adapter/view để phiên bản cũ đọc được trong thời gian chuyển tiếp.
- Tạm tắt luồng ghi mới bằng feature flag nếu nhánh cũ vẫn tương thích.

### 11.4. Runbook khi migration đang gây blocking

1. Xác định migration session, trạng thái và câu lệnh đang chạy.
2. Tìm blocker/blocked sessions và transaction age.
3. Đánh giá tác động user-facing và replica.
4. Nếu DDL chưa lấy lock và vượt lock timeout, cho phép thất bại có kiểm soát rồi xử lý blocker.
5. Nếu DDL đang chạy, xác định engine có thể cancel an toàn ở giai đoạn hiện tại không.
6. Dừng nguồn backfill/migration theo checkpoint nếu phù hợp.
7. Xác minh dữ liệu, index/constraint và replica sau khi dừng.
8. Chỉ chạy lại khi nguyên nhân đã được xử lý và có cửa sổ/giới hạn mới.

## 12. Ví dụ kế hoạch migration an toàn

### 12.1. Yêu cầu

Ứng dụng `orders-api` cần thêm `delivery_note` và index trên `created_at` cho bảng `orders` có hàng chục triệu dòng. Dịch vụ vẫn phải nhận ghi trong giờ làm việc.

### 12.2. Kế hoạch

| Giai đoạn | Thao tác | Gate |
| --- | --- | --- |
| 1. Baseline | Đo lock, latency, I/O, disk, WAL/replica lag | Dashboard và ngưỡng stop sẵn sàng |
| 2. Expand | Thêm cột nullable, default tương thích | Lock ngắn, migration hoàn tất trong timeout |
| 3. App compatibility | Deploy code đọc được cả giá trị null và mới | Rolling/Blue-Green không lỗi |
| 4. Backfill | Điền dữ liệu theo batch, commit từng batch | Latency và replica lag trong ngưỡng |
| 5. Index | Tạo index concurrent/online phù hợp engine | Index valid, query plan cải thiện |
| 6. Validate | Đếm null, đối chiếu dữ liệu và query | Dữ liệu đúng, consumer mới ổn định |
| 7. Contract (nếu cần) | Thêm constraint hoặc xóa field cũ ở release sau | Không còn consumer cũ, rollback window hết |

### 12.3. Ví dụ PostgreSQL

```sql
-- Expand: thêm cột tương thích
SET lock_timeout = '3s';
SET statement_timeout = '2min';

ALTER TABLE orders
ADD COLUMN delivery_note VARCHAR(500);

-- Tạo index không chặn DML trong phần lớn quá trình build
CREATE INDEX CONCURRENTLY idx_orders_created_at
ON orders (created_at);
```

Backfill chạy bằng job riêng theo batch và có checkpoint. Không đặt toàn bộ hàng chục triệu row trong một transaction. Sau khi ứng dụng mới đã ghi/đọc ổn định, kiểm tra dữ liệu rồi mới quyết định constraint hoặc contract ở release sau.

### 12.4. Ví dụ MySQL

Trước hết xác nhận phiên bản và operation hỗ trợ `INSTANT`:

```sql
ALTER TABLE orders
ADD COLUMN delivery_note VARCHAR(500) NULL,
ALGORITHM=INSTANT;
```

Nếu tạo index, thử nghiệm và xác minh khả năng online DDL cụ thể:

```sql
ALTER TABLE orders
ADD INDEX idx_orders_created_at (created_at),
ALGORITHM=INPLACE,
LOCK=NONE;
```

Không áp dụng các clause này nếu engine/version không hỗ trợ. Nếu lệnh thất bại do không đáp ứng thuật toán/lock yêu cầu, dừng để đánh giá; không bỏ clause rồi chạy lại trong production mà chưa biết server sẽ dùng COPY hay lock mode nào.

## 13. Checklist review migration

### Trước khi chạy

- [ ] Xác định database engine, version, storage engine và loại bảng.
- [ ] Phân loại thao tác: metadata, scan, rewrite/copy, index hoặc backfill.
- [ ] Xác định lock mode, thời gian lock wait và lock hold theo tài liệu/diễn tập.
- [ ] Kiểm tra transaction dài, idle-in-transaction và blocker.
- [ ] Rehearsal trên dữ liệu có kích thước/phân bố gần production.
- [ ] Ước lượng CPU, I/O, disk, WAL/binlog, temp space và replica lag.
- [ ] Đặt lock timeout/statement timeout phù hợp.
- [ ] Xác định cửa sổ, owner, người trực và điều kiện dừng.
- [ ] Kiểm tra tương thích code cũ/mới và rollback constraint.

### Trong khi chạy

- [ ] Theo dõi lock queue, blocker và transaction age.
- [ ] Theo dõi p95/p99, error rate, connection pool và deadlock.
- [ ] Theo dõi CPU, I/O, disk, WAL/binlog và replication lag.
- [ ] Backfill theo batch có checkpoint, idempotency và throttle.
- [ ] Không tăng batch hoặc chạy DDL tiếp khi guardrail bị vượt.
- [ ] Ghi lại thời gian, số row và trạng thái từng bước.

### Sau khi chạy

- [ ] Xác minh schema, index valid và constraint đúng.
- [ ] Đối chiếu row count, null, aggregate và sample data.
- [ ] Xác minh replica theo kịp và read path đúng.
- [ ] Theo dõi workload ứng dụng sau khi query plan thay đổi.
- [ ] Lưu migration ID, output, thời gian và audit record.
- [ ] Chỉ contract/xóa cấu trúc cũ sau khi hết rollback window và không còn consumer.

## 14. Bài tập thực hành

### Bài tập 1 — Phân biệt lock wait và execution time

Một lệnh `ALTER TABLE` mất tổng cộng 12 phút. Log cho thấy 10 phút chờ lock và 2 phút thực thi. Hãy giải thích vì sao tăng tốc storage không giải quyết phần lớn thời gian và cần kiểm tra gì trước khi chạy lại.

**Gợi ý:** bottleneck là lock wait. Tìm transaction giữ lock, owner, thời gian mở và query liên quan; xử lý blocker hoặc chọn cửa sổ phù hợp. Không chỉ tăng IOPS.

### Bài tập 2 — Chọn cách tạo index

Bảng `orders` có hàng chục triệu row và vẫn nhận INSERT liên tục. So sánh `CREATE INDEX` thông thường với `CREATE INDEX CONCURRENTLY` trên PostgreSQL. Vì sao concurrent không có nghĩa miễn phí?

**Gợi ý:** index thông thường có thể chặn DML; concurrent cho phép DML trong phần lớn quá trình nhưng cần nhiều scan/wait, tốn I/O và không chạy trong transaction block; thất bại có thể để lại index invalid.

### Bài tập 3 — Đánh giá MySQL online DDL

Một migration MySQL được đề xuất với `ALGORITHM=INPLACE, LOCK=NONE`. Hãy liệt kê các yếu tố phải xác minh trước khi áp dụng production.

**Gợi ý:** phiên bản MySQL/InnoDB, operation và table format có hỗ trợ không, có rebuild/scan không, metadata lock đầu/cuối, temporary space, online alter log, DML load và replica lag. Rehearsal trên bản sao gần production.

### Bài tập 4 — Thiết kế backfill

Một bảng có 30 triệu row cần chuyển giá trị từ `old_code` sang `new_code`. Hãy đề xuất cách chia batch, checkpoint, throttle và xác minh dữ liệu.

**Gợi ý:** chia theo primary key hoặc cursor ổn định, commit từng batch, lưu checkpoint sau commit, điều kiện update tránh ghi đè thay đổi mới, giới hạn concurrency, theo dõi WAL/replica/latency và đối soát cuối.

### Bài tập 5 — Migration gây replica lag

Backfill vẫn chạy thành công ở primary nhưng replica lag tăng từ 2 giây lên 4 phút, vượt ngưỡng read freshness. Hãy quyết định tiếp tục, giảm tốc hay dừng và nêu các kiểm tra cần làm.

**Gợi ý:** dừng tăng tải; giảm batch/throttle hoặc pause job theo policy. Kiểm tra log generation, replica apply rate, I/O, query và read path; xác minh RPO/failover readiness trước khi tiếp tục.

## Ghi nhớ

- Đánh giá migration phải tách lock wait, lock hold và execution time; một DDL ngắn vẫn có thể gây blocking lớn.
- Thay đổi metadata, scan/rewrite, index build và backfill có profile lock/tài nguyên khác nhau.
- PostgreSQL `ACCESS EXCLUSIVE` có thể chặn cả SELECT; `CREATE INDEX CONCURRENTLY` giảm blocking DML nhưng cần scan/wait và không chạy trong transaction block.
- MySQL `INSTANT`, `INPLACE`, `COPY` và `LOCK=NONE` phụ thuộc version/operation; online DDL vẫn có metadata lock và chi phí tài nguyên.
- Transaction dài, metadata lock, disk tạm, WAL/binlog và replica lag là các điểm phải kiểm tra trước và trong migration.
- Backfill nên chia batch, commit, checkpoint, idempotent và có throttle; không mặc định chạy một UPDATE toàn bảng.
- Dùng lock timeout/statement timeout và stop condition để thất bại có kiểm soát.
- Chỉ contract schema sau khi code cũ/consumer cũ không còn phụ thuộc và rollback window đã kết thúc.
