# Full load, CDC và kiểm soát độ trễ đồng bộ trên Alibaba Cloud

## 1. Bài toán: di chuyển dữ liệu đang thay đổi mà không bỏ sót giao dịch

Nền tảng Orders đang chạy MySQL trên ApsaraDB RDS. Do lượng giao dịch tăng, đội kỹ thuật cần chuyển sang một cụm PolarDB for MySQL mới, đồng thời đưa một phần thay đổi giao dịch sang nền tảng phân tích. Cơ sở dữ liệu nguồn có vài trăm GiB dữ liệu lịch sử, nhiều bảng đang được `INSERT/UPDATE/DELETE` liên tục và hệ thống không thể dừng ghi trong toàn bộ thời gian sao chép.

Nếu chỉ thực hiện **full load** (sao chép dữ liệu hiện có) trong khi ứng dụng vẫn ghi, những thay đổi xảy ra sau thời điểm snapshot hoặc trong quá trình quét bảng có thể không xuất hiện đầy đủ ở đích. Nếu chỉ bật **CDC** (Change Data Capture) vào ngày cutover, đích sẽ thiếu dữ liệu lịch sử trước thời điểm bật CDC. Phương án phổ biến là **khởi tạo dữ liệu nền + thu nhận thay đổi liên tục + áp dụng theo đúng thứ tự + kiểm chứng + cutover có kiểm soát**.

Trong chương **Quản trị và di chuyển dữ liệu** của module **CLOUD_PROVIDERS_ALIBABA**, bài học sử dụng **Alibaba Cloud Data Transmission Service (DTS)** để minh họa hai tình huống: (1) di chuyển online từ RDS MySQL sang PolarDB/RDS tương thích; (2) đồng bộ liên tục sang database phục vụ phân tích hoặc một hệ thống đích được DTS hỗ trợ. Kiến thức liên hệ với VPC, ECS/ACK, RDS/PolarDB, OSS, RAM, DataWorks, MaxCompute, giám sát, bảo mật và FinOps.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **schema migration, full data migration/synchronization, incremental CDC, data subscription và data verification** của DTS.
2. Giải thích điểm bắt đầu log, snapshot consistency, transaction ordering, checkpoint/offset và các tình huống duplicate hoặc thiếu thay đổi.
3. Cấu hình các điều kiện MySQL quan trọng: **binlog bật, ROW format, FULL row image**, khóa chính và retention đủ dài.
4. Xây quy trình **full load đồng thời capture CDC**, sau đó áp dụng backlog và chuyển sang theo dõi incremental.
5. Phân biệt **replication latency** với end-to-end freshness, source commit rate, backlog và đích đã apply tới đâu.
6. Xác định bottleneck bằng **RPS, BPS, network latency, DTS instance class, source CPU và destination write capacity**.
7. Lập lịch giám sát, SLO, cảnh báo, backpressure và runbook cho độ trễ tăng, log sắp hết hạn, failover hoặc schema drift.
8. Kiểm chứng dữ liệu bằng DTS verification kết hợp business reconciliation, tránh nhầm **task Running** với dữ liệu đã đúng.
9. Thiết kế cutover ít gián đoạn, khả năng rollback, dữ liệu nhạy cảm, quyền RAM/DB, topology network và bài lab an toàn.

**Luận điểm chính:** Full load tạo **baseline**, CDC mang **delta**, còn độ trễ thấp và task `Running` chỉ là tín hiệu vận hành. Không thể khẳng định migration thành công nếu chưa kiểm chứng tính đầy đủ, nhất quán và khả năng phục vụ ứng dụng trên đích.

## 2. Phân biệt các chế độ của DTS trước khi tạo task

**DTS** có các luồng nghiệp vụ khác nhau; chọn nhầm chế độ có thể làm task chạy thành công về kỹ thuật nhưng không đạt yêu cầu ứng dụng.

| Khả năng | Dữ liệu/đối tượng xử lý | Mục tiêu | Trạng thái kết thúc |
| --- | --- | --- | --- |
| **Schema migration** | DDL/table definitions và objects được hỗ trợ | Tạo cấu trúc đích trước khi nạp | Hoàn tất theo stage |
| **Full data migration** | Dữ liệu hiện có trong các bảng được chọn | Seed đích một lần | Kết thúc sau khi full copy xong |
| **Incremental data migration** | DML/DDL được hỗ trợ phát sinh sau điểm bắt đầu | Bắt kịp thay đổi để cutover | Thường duy trì cho tới khi chủ động dừng |
| **Schema/Full/Incremental synchronization** | Tương tự nhưng là link đồng bộ liên tục | Đồng bộ dài hạn phục vụ read replica/DR/analytics | Chạy cho đến khi stop/change |
| **Change tracking / Data Subscription** | Event thay đổi để consumer tự xử lý | Tích hợp downstream custom consumer | Consumer phải quản lý checkpoint/retention |
| **Data verification** | So source và destination theo mode hỗ trợ | Phát hiện rows/schema khác nhau | Chạy độc lập/cùng task theo chính sách |

### 2.1. Ba chế độ kết hợp trong online migration

Với **MySQL online migration** được DTS hỗ trợ, chọn **Schema Migration + Full Data Migration + Incremental Data Migration** trong **cùng một cấu hình task**. DTS bắt đầu quản lý capture changes từ thời điểm phù hợp, chép baseline, rồi áp dụng log delta để giảm thời gian cần khóa writes lúc cutover.

**Không tạo full migration hôm nay rồi tạo một incremental-only task ngày mai** và cho rằng mọi thay đổi ở giữa chắc chắn đã được capture. Tài liệu DTS cảnh báo có thể thiếu những changes phát sinh **trước lúc incremental task bắt đầu**. Nếu full-only, tốt nhất ngừng writes hoặc chấp nhận downtime và đối soát riêng.

### 2.2. Migration so với synchronization

- **Migration:** chuyển nơi phục vụ từ nguồn sang đích. Sau khi kiểm chứng, freeze writes, chờ lag giảm, đổi app endpoint và **ngừng hoặc giải phóng task migration** đúng quy trình. Không duy trì replication một chiều rồi cho cả hai bên cùng ghi.
- **Synchronization:** giữ một đích được đồng bộ dài hạn theo phạm vi được hỗ trợ. Khi đích phục vụ báo cáo, phải công bố **staleness** và giới hạn data contract.
- **Data Subscription:** ứng dụng tự consume change events, có thể chuyển đổi thành event bus/outbox/lake. Consumer phải xử lý ack, offset, duplicate, replay và retention; không mặc định giống một DTS task ghi thẳng vào database.

**Phạm vi được hỗ trợ** phụ thuộc engine/edition, version, Region và source–destination pair. Không áp một cấu hình MySQL–MySQL cho PostgreSQL WAL, MongoDB change stream hoặc Oracle redo logs mà không đối chiếu hỗ trợ sản phẩm.

## 3. Kiến trúc full load + CDC: snapshot, log stream và apply

```mermaid
flowchart LR
    APP["Orders API trên ECS/ACK"] --> SOURCE["RDS MySQL — source"]
    SOURCE -->|"Snapshot full copy"| FULL["DTS full load stage"]
    SOURCE -->|"Binlog events"| CAP["DTS incremental capture"]
    FULL --> TARGET["PolarDB / RDS — destination"]
    CAP --> QUEUE["DTS change cache / ordering"]
    QUEUE --> APPLY["Incremental apply"]
    APPLY --> TARGET
    MON["DTS metrics + CloudMonitor + verification"] -.-> FULL
    MON -.-> CAP
    MON -.-> APPLY
```

Luồng thực tế của DTS có thêm các module data collection/cache/writer do nền tảng quản lý. Sơ đồ chỉ mô tả logic. **Không tùy ý chỉnh sửa bảng checkpoint nội bộ do DTS tạo trong database đích**.

### 3.1. Trình tự logic

```text
T0: DTS xác định điểm log L0 / nhất quán snapshot (theo cơ chế hỗ trợ).
T1: Bắt đầu capture thay đổi phát sinh sau mốc phù hợp.
T2: Full scan/copy source tables -> destination baseline.
T3: Delta events được buffer/apply theo mô hình DTS và thứ tự được hỗ trợ.
T4: Full copy hoàn tất; incremental tiếp tục đến gần real-time.
T5: Data verification + app test + latency gate + cutover.
T6: Ngừng/giải phóng task migration, decommission nguồn theo approval.
```

Đừng coi T0/T1 là một API do mọi engine đều cho người vận hành tự chọn. DTS chịu trách nhiệm quản lý snapshot/log position trong pipeline của nó. Khi tự thiết kế CDC bằng Debezium, Flink CDC hoặc code riêng, phải giải quyết ranh giới snapshot–log rõ ràng để không hở một khoảng thay đổi.

### 3.2. Bất biến quan trọng

**Mọi thay đổi đã commit ở nguồn sau điểm nhất quán phải được mô tả trong baseline hoặc trong delta stream có thể replay** (hoặc cả hai rồi được khử trùng theo semantics của engine). Nếu source có writes mà log retention không đủ để DTS đọc hết backlog, migration có thể bị mất dữ liệu.

Điều này không đồng nghĩa mọi **event/row** có thể thấy ở đích ngay lập tức. Full copy, log caching, conflict resolution, DDL compatibility và apply throughput đều có thể gây trễ.

### 3.3. Giới hạn atomicity

MySQL transaction gồm `UPDATE orders`, `INSERT payments`, `UPDATE inventory` có tính nhất quán trong **source**. Nhưng nếu downstream biến CDC events thành nhiều queue messages độc lập hoặc nhiều bảng phân tích, consumer phải phục hồi semantics theo **commit boundary, transaction ID/source offset** khi có. Không đọc một phần event rồi đưa cho business API như giao dịch đã hoàn tất.

Với DTS MySQL–MySQL trong phạm vi được hỗ trợ, DTS chịu trách nhiệm replication/apply theo cơ chế sản phẩm; **không suy ra mọi sink khác nhau đều hỗ trợ cross-table atomicity như RDS**.

## 4. Điều kiện tiên quyết với MySQL/RDS/PolarDB

### 4.1. Binlog config và retention

Với các kịch bản **DTS incremental migration MySQL** trong tài liệu hiện hành:

| Thiết lập | Giá trị/điều kiện đề xuất | Tác dụng |
| --- | --- | --- |
| Binary logging | `log_bin=ON` | Có nguồn thay đổi để CDC đọc |
| `binlog_format` | `ROW` | Ghi các thay đổi ở cấp row |
| `binlog_row_image` | `FULL` | Có before/after values đủ theo yêu cầu DTS |
| Binlog retention – incremental only | **Hơn 24 giờ** trong kịch bản được tài liệu nêu | Cho phép bắt kịp sau gián đoạn ngắn |
| Binlog retention – full + incremental | **Ít nhất 7 ngày** trong kịch bản được tài liệu nêu | Giữ log trong khi full copy có thể kéo dài |
| Dữ liệu | Bảng có **PRIMARY KEY hoặc UNIQUE key** ổn định | Định danh row khi UPDATE/DELETE/verification |
| Source/dest capacity | Có CPU/IO/network/storage headroom | Không làm đình trệ OLTP hoặc apply |
| DDL | Freeze schema changes trong schema/full phase | Tránh đứt luồng do đổi schema không đúng lúc |

Các ngưỡng retention trên là khuyến nghị/điều kiện của **một số DTS MySQL migration scenarios**, không phải con số chung cho mọi sản phẩm và account. Sau full stage, tài liệu nêu có thể giảm retention nhưng vẫn cần vượt 24 giờ tùy kịch bản. **Nếu backlog dự kiến lâu hơn retention thì retention phải tăng**, không chỉ đạt tối thiểu trên bảng.

### 4.2. Lệnh kiểm tra chỉ đọc

```sql
-- Chạy trên source MySQL bằng tài khoản có quyền đọc biến trạng thái.
SHOW VARIABLES LIKE 'log_bin';
SHOW VARIABLES LIKE 'binlog_format';
SHOW VARIABLES LIKE 'binlog_row_image';
SHOW VARIABLES LIKE 'binlog_expire_logs_seconds';
SHOW VARIABLES LIKE 'expire_logs_days';

-- Xem schema của một bảng nguồn đã được phê duyệt:
SHOW CREATE TABLE orders;
SHOW CREATE TABLE payments;
```

Một vài biến retention khác theo MySQL version/RDS product settings; không tự sửa parameter group Production bằng SQL trái quy trình. Với nguồn self-managed, cần kiểm tra replica binlog và `log_slave_updates` nếu kiến trúc HA yêu cầu.

### 4.3. Primary key và unique key

Không có khóa định danh hàng có thể làm full copy chậm, incremental UPDATE/DELETE khó đối chiếu và verification không đầy đủ. Tài liệu DTS verification **không xác minh một bảng hơn 10.000 rows nếu thiếu primary key/unique index**, và **không incremental verify bảng không có PK/UNIQUE**. Việc đồng bộ có thể vẫn chạy nhưng kết quả không nên được đánh dấu đã kiểm chứng đầy đủ.

Thêm PK lên bảng lớn là **DDL có tác động khóa/IO**, cần maintenance plan, benchmark và kiểm tra duplicate sẵn có. Không tự động sửa bảng Production khi DTS precheck báo thiếu PK.

### 4.4. Quyền database và whitelist

Nguồn cần quyền đọc bảng/log/metadata phù hợp từng migration type; đích cần quyền ghi schema/DML cần thiết. Không dùng root credential nếu có thể tạo tài khoản `dts_migration` tối thiểu theo tài liệu connector. DTS server CIDRs có thể cần được thêm vào whitelist/SG của source/dest; dùng tuyến VPC/CEN/VPN/Express Connect được hỗ trợ, hạn chế public endpoint.

**RAM** kiểm soát ai được tạo/sửa DTS tasks và tài nguyên cloud; **DB GRANT** kiểm soát SQL/log access bên trong database. Một RAM role có quyền thao tác DTS không tự có quyền SELECT trong source.

## 5. Full load: tính nhất quán snapshot và tác động nguồn

Full load là quá trình đọc lượng dữ liệu có sẵn và ghi sang đích. Không nên hiểu nó là một câu `SELECT *` thông thường chạy một lần; có thể được phân mảnh, chạy song song theo bảng/ranges và bị giới hạn bởi source/destination I/O, mạng và DTS class.

### 5.1. Ba rủi ro khi source vẫn ghi

1. **Non-repeatable reads:** dữ liệu thay đổi trong khi scanner đang đọc.
2. **Phát sinh records mới:** các rows mới có thể xuất hiện sau range đã quét.
3. **UPDATE/DELETE:** row đã copy xong có thể bị đổi/xóa trước lúc full stage kết thúc.

Vì thế online migration cần **full load gắn cùng incremental CDC** theo cơ chế DTS. Nếu chỉ chọn full-only mà nguồn tiếp tục nhận writes, **không có bảo đảm toàn bộ changes được phản ánh**. Tài liệu DTS khuyến nghị ngừng writes ở full-only migration.

### 5.2. Tác động tới OLTP

Full load tạo read pressure lên source và write pressure lên destination. Hệ quả có thể gồm:

- CPU, disk IO và network source tăng khiến checkout p95 chậm.
- Destination có nhiều concurrent INSERT, index updates, binlog và storage fragmentation; dung lượng target có thể lớn hơn source sau copy.
- Long-running snapshot/read có thể ảnh hưởng MVCC/undo retention tùy engine.
- Dữ liệu lớn, bảng thiếu PK, transaction dài hoặc index đặc biệt làm full copy kéo dài.
- Số connections ở source/dest tăng theo task spec, có thể đụng `max_connections`.

Chạy full load vào **off-peak** và có resource headroom. Không tự kết luận bản copy hợp lệ chỉ vì dung lượng file/bảng đích bằng gần số byte nguồn; row counts, checksums, decimal precision, charset/collation và business metrics đều cần kiểm.

### 5.3. Throttling full load

Theo phương án DTS và instance class, có thể chỉnh giới hạn **full load RPS/MBps**, parallelism hoặc resource configuration để bảo vệ source. Giảm tốc quá mạnh có thể làm full load kéo dài, **tích backlog CDC nhiều hơn** và tăng nguy cơ chạm retention binlog.

**Trade-off:** Source khỏe hơn nhưng full load chậm hơn có thể khiến migration rủi ro hơn nếu log chỉ giữ được vài ngày. Trước khi giảm băng thông, ước lượng `full_duration` và `binlog_retention`.

### 5.4. Kiểm tra đầy đủ sau full stage

```text
source_snapshot_count / destination_count
source_pk_ranges / destination_pk_ranges
sample_row_hashes with same encoding
schema/types/collation/indices
large DECIMAL / datetime / null / binary values
source changes generated during full stage
```

Các kiểm tra này cần làm **ở cùng logical cutoff/consistent comparison point**. Nếu source vẫn ghi trong khi so `COUNT(*)` hai bên, chênh lệch nhất thời chưa chứng minh lỗi; phải xem DTS verification hoặc freeze/checkpoint window hợp lệ.

## 6. Incremental CDC: từ binlog/WAL đến delta apply

**CDC** ghi nhận thay đổi `INSERT`, `UPDATE`, `DELETE` và có thể ghi nhận một số **DDL** từ transaction/change logs của source. Với MySQL, DTS đọc binlog. Với PostgreSQL có thể sử dụng WAL/logical decoding theo connector; mỗi nguồn có cách đặt checkpoint và giới hạn riêng.

### 6.1. Ví dụ thay đổi nghiệp vụ

```sql
-- Đây là SQL mô tả giao dịch, chỉ chạy với dữ liệu lab.
START TRANSACTION;
UPDATE orders
SET status='PAID', updated_at=NOW(6)
WHERE order_id=1001;
INSERT INTO payments(payment_id,order_id,amount,status)
VALUES ('pay-1001',1001,150000.00,'PAID');
COMMIT;
```

Trong source, hai thay đổi thuộc một transaction đã commit. CDC capture delta ở log position thích hợp, sau đó target được cập nhật. Nếu connection đến target nghẽn, **source transaction vẫn có thể commit thành công trong khi target chưa thấy thay đổi**, bởi đây là đồng bộ bất đồng bộ.

### 6.2. Các thuộc tính cần quản lý

| Thuộc tính | Ý nghĩa | Rủi ro nếu thiếu |
| --- | --- | --- |
| Source commit timestamp | Khi change được commit ở source | Đo freshness và đối soát theo thời gian sai |
| Log offset/position | Vị trí đọc trong binlog/WAL | Replay bỏ sót/duplicate hoặc không resume được |
| Transaction boundary | Nhóm thay đổi atomic tại source | Sink có thể thấy nửa giao dịch |
| Primary/unique key | Định danh row để update/delete | Tạo trùng/không xác định row đích |
| Source schema version | Cách parse before/after image | Schema drift làm crash hoặc sai cột |
| Tombstone/delete | Thông tin row đã xóa | Target giữ row cũ nếu chỉ sync insert/update |
| Consumer checkpoint | Vị trí consumer đã xử lý/ack | Resume lại sai điểm, gây duplicate hoặc mất event |

Đối với **DTS task ghi thẳng sang database**, DTS quản lý checkpoint nội bộ; **không chỉnh sửa** các bảng/metadata checkpoint như `increment_trx` do DTS tạo ở một số kịch bản. Với **Data Subscription SDK**, consumer chủ động xác nhận offset sau khi xử lý, với retention độc lập.

### 6.3. CDC không có nghĩa exactly-once business effect

Trong vận hành, task có thể restart sau network partition, binlog/commit processing có thể phát lại một đoạn dữ liệu. Cơ chế DTS và sink có thể chống trùng trong những cặp engine được hỗ trợ, nhưng với **consumer tùy biến**, hãy giả định **at-least-once** và thiết kế:

- Upsert theo primary key và source version/offset.
- `DELETE` theo key, không chỉ append event.
- Dead-letter/quarantine khi schema hoặc dữ liệu lỗi.
- Atomic write + checkpoint/ack khi có thể; không ack trước khi sink commit.
- Xử lý out-of-order/duplicate, và transaction boundary theo yêu cầu nghiệp vụ.

**Không dùng thời gian nhận message ở consumer làm thứ tự logic** nếu các changes cùng key có source transaction order. Trên hệ đích analytical không có ACID tương đương, áp dụng snapshot/versioned state và định nghĩa consistency cụ thể.

## 7. Full + CDC với cùng task và checkpoint an toàn

### 7.1. Tại sao không ghép hai task độc lập một cách ngẫu nhiên?

```text
Sai:
  01:00 tạo full-only snapshot
  02:30 full copy hoàn tất
  03:00 mới bật incremental-only
  -> thay đổi 01:00..03:00 có thể bị mất

Đúng hướng:
  configure schema + full + incremental trong cùng DTS task
  -> DTS quản lý ranh giới snapshot/log
  -> after full: incremental applies backlog
  -> verify + cutover
```

Khi chọn một giải pháp tự xây, phải có cơ chế **consistent snapshot + log position** trước khi full scan, giữ binlog/WAL đủ lâu, replay idempotent để xử lý overlaps, và checkpoint chỉ được advance sau khi sink commit. Không đủ chỉ lưu `last_seen_timestamp` nếu có nhiều transactions cùng timestamp, lag hoặc clock skew.

### 7.2. Checkpoint, offset và khôi phục sau lỗi

Trong DTS Data Subscription, `consumption checkpoint` là vị trí event cuối đã được consumer xác nhận. Tài liệu DTS năm 2026 mô tả **change tracking channel có retention 24 giờ theo mặc định**. Khi consumer ngừng lâu hơn retention, offset cũ có thể không còn dữ liệu để replay; phải kiểm tra/tái khởi tạo hoặc thiết kế kho log bền vững hơn.

**Phân biệt hai retention:** (1) **MySQL source binlog retention** bảo vệ nguồn thay đổi cho DTS; (2) **DTS change tracking channel retention** bảo vệ consumer của data subscription. Chúng **không thay thế nhau**. Với data migration trực tiếp, phải kiểm tra trạng thái source log và DTS task, không dùng channel TTL như chỉ số duy nhất.

### 7.3. Khi reset/reconfigure, đừng tạo lỗ hổng lịch sử

Nếu reconfigure task rồi bỏ chọn Full Data Migration khi incremental mới bắt đầu ở thời điểm sau, những changes ở thời gian task chưa hoạt động **có thể bị mất**. Trong trường hợp nghi dữ liệu thiếu, cần có quy trình reset/rebuild và verification, không đơn giản bấm Restart.

Theo tài liệu DTS, **data synchronization task** có quy trình resynchronize objects bằng xóa dữ liệu đích của phạm vi tương ứng và cấu hình **schema + full + incremental** lại; đây là thao tác phá dữ liệu nếu chạy trên Production và phải có backup, approval và runbook.

## 8. Định nghĩa và đo độ trễ đồng bộ đúng cách

### 8.1. DTS replication latency

Theo tài liệu DTS năm 2026, **synchronization/migration latency** được tính dựa trên **chênh lệch giữa timestamp của record gần nhất đã được đồng bộ tới đích và thời gian hiện tại ở nguồn**, đơn vị **milliseconds**. DTS FAQ mô tả điều kiện thông thường **dưới khoảng 1.000 ms**, nhưng cũng nêu **không thể cam kết latency cố định** vì phụ thuộc workload, mạng và đích.

```text
DTS reported lag ≈ source current time
                   - source timestamp of latest change applied to destination
```

Đây là cách hiểu theo tài liệu, không phải công thức dùng để suy ra một SLO tuyệt đối ở mọi engine. Trong khoảng nguồn **không có DML**, lag hiển thị có thể dao động khoảng **2 giây** dù thực tế đã đồng bộ xong; có nguồn dùng heartbeat để đo tiến độ khi idle.

### 8.2. End-to-end freshness khác DTS lag

Hệ thống có thể có thêm nhiều chặng:

```text
Orders API COMMIT in RDS
   -> MySQL binlog visible
   -> DTS capture
   -> DTS cache/queue
   -> DTS sink apply
   -> downstream ETL/DataWorks job
   -> MaxCompute partition/BI materialization
   -> Dashboard reads
```

Nếu DTS lag 500 ms nhưng batch DataWorks chỉ chạy mỗi 15 phút, **dashboard có thể trễ 15 phút hoặc hơn**. Phải định nghĩa **data freshness SLO tại điểm consumer cần dữ liệu**, không đồng nhất với một metric của DTS.

### 8.3. Những metric quan trọng

| Metric | Diễn giải | Hành động khi cao |
| --- | --- | --- |
| **DTS latency (ms)** | Tuổi thay đổi gần nhất đang được target áp dụng | Khoanh vùng capture/cache/apply |
| Source write RPS/TPS | Số row/transactions thay đổi mỗi giây | Kiểm tra spike, large transactions |
| DTS collect RPS/BPS | Tốc độ đọc changes từ source | Kiểm tra log reader/network/spec |
| DTS cache/backlog | Lượng delta chưa apply | Đối chiếu collect vs write throughput |
| DTS destination write RPS/BPS | Tốc độ áp dụng vào target | Kiểm tra target CPU/locks/IO/network |
| Network latency/throughput | Chi phí truyền giữa các modules | Cross-Region/VPC/network route |
| Source binlog headroom | Thời gian còn log chưa tiêu thụ | Rủi ro mất delta khi retention hết |
| Verification differences | Số rows/schema khác nhau | Không cutover nếu chưa giải quyết |
| Application query freshness | Tuổi dữ liệu được API/BI phục vụ | SLO nghiệp vụ thật |
| DTS task state | Running/Failed/Paused/Delayed | Khác với data correctness |

### 8.4. Công thức ước tính backlog bằng tốc độ

Giả định source tạo **8.000 changed rows/s** còn target chỉ apply **6.000 rows/s**, backlog tăng khoảng:

```text
net_backlog_growth = source_change_rate - destination_apply_rate
                   = 8000 - 6000
                   = 2000 changed rows/s

after 30 minutes:
  backlog_growth ≈ 2000 × 1800 = 3,600,000 changed rows
```

Đây chỉ là ước tính số rows để hình dung; thực tế source/sink có transaction sizes, row sizes, DDL, retries, cache và RPS đo khác nhau. Nếu **apply_rate vẫn thấp hơn ingest_rate**, lag sẽ tăng dài hạn dù DTS task `Running`.

## 9. Theo dõi DTS link: nơi xem metrics và cách diễn giải

### 9.1. Quan sát trong DTS Console

Theo tài liệu **Monitor task performance** cập nhật tháng 08/2026:

1. Vào **DTS Console** hoặc phần DTS trong **Data Management (DMS)**; chọn đúng **Region** và task ID.
2. Mở **Data Synchronization** hoặc **Data Migration** theo loại task đã tạo.
3. Vào **Performance Monitoring** để xem **full synchronization** và **incremental synchronization** (tên tab thay đổi theo loại task/Console).
4. Với incremental, xem topology **source → data collection → data cache → data writing → destination** cùng **RPS, BPS, network latency** và time-series charts.
5. Vào **Task Management → Quick Diagnostics → Health Details** để xem bottleneck và gợi ý khi có lỗi.
6. Đối chiếu với **CloudMonitor metrics**, source RDS/PolarDB metrics, destination locks/CPU/IO và application SLO trong cùng khoảng thời gian.

**Đừng chỉ xem màu xanh của task status.** Một incremental task có thể đang `Running` nhưng apply chậm dần, cache backlog tăng và dữ liệu target stale.

### 9.2. DTS Insight khi trễ kéo dài

Theo tài liệu DTS **22/09/2026**, **DTS Insight** tạo chẩn đoán chủ động cho một số trường hợp delay vượt **600 giây**; các nhóm nguyên nhân có thể gồm **instance class throttling, hotspot tables, cross-region transport và destination write performance**. Gợi ý chẩn đoán là điểm bắt đầu điều tra, **không phải lệnh tự động thực hiện trên Production**. Một số lỗi không được hệ thống sửa tự động và cần operator hỗ trợ.

### 9.3. Các ngưỡng minh họa cho Orders

| Mức | Ngưỡng giả định | Phản ứng |
| --- | --- | --- |
| Bình thường | Lag p95 dưới 2 giây trong một số giờ ổn định | Quan sát xu hướng và freshness |
| Cảnh báo | Lag trên 10 giây liên tục 5 phút | Kiểm tra collect/apply RPS, đích và mạng |
| Nghiêm trọng | Lag trên 60 giây liên tục 3 phút | Thông báo data consumers, chuẩn bị giảm tải |
| Nguy cơ log mất | Remaining source binlog headroom dưới 2 giờ | Ưu tiên khôi phục DTS hoặc kéo dài retention theo policy |
| Cấm cutover | Lag hoặc consistency gate không đạt | Giữ source là writer, không đổi endpoint |

Các ngưỡng là **SLO ví dụ**, không phải SLA/giá trị mặc định DTS. Một nghiệp vụ realtime fraud có thể cần mục tiêu nghiêm hơn; batch T+1 có thể nới rộng, nhưng luôn phải có **metric độ tươi dữ liệu cuối**. Cảnh báo theo cả **giá trị tuyệt đối và độ dốc** để phát hiện backlog tăng nhanh.

## 10. Chẩn đoán độ trễ theo từng tầng và hướng xử lý

```mermaid
flowchart TD
    AL["DTS lag > SLO"] --> ST{"Task Running? Binlog còn đủ?"}
    ST -->|Không| REC["Bảo toàn log, sửa task, đánh giá reinitialize"]
    ST -->|Có| S{"Source log/capture RPS thấp?"}
    S -->|Có| SRC["Nguồn quá tải, network, log reader, permissions"]
    S -->|Không| Q{"Cache/backlog tăng?"}
    Q -->|Không| IDLE["Kiểm tra idle heartbeat/metric definition"]
    Q -->|Có| W{"Destination write RPS thấp?"}
    W -->|Có| DST["Destination CPU/locks/index/IO/connection"]
    W -->|Không| NET["DTS class, cross-region bandwidth, hot tables, retries"]
    SRC --> TEST["Canary fix + so lại lag and correctness"]
    DST --> TEST
    NET --> TEST
```

### 10.1. Nguồn MySQL quá tải hoặc transaction khổng lồ

**Triệu chứng:** source CPU/IO cao, log generation spike, DTS collector chậm, transaction chứa hàng triệu rows khiến apply phải xử lý thành một block lớn.

**Kiểm tra:** RDS slow SQL, active sessions, binlog generation/retention, transaction size, lock waits, source replication events và batch jobs gần đây. Tài liệu DTS latency troubleshooting nêu **large transactions** làm vượt khả năng xử lý của instance class.

**Khắc phục:** giảm transaction/batch size khi nghiệp vụ cho phép, chọn off-peak cho bulk updates, tăng source resource, kiểm tra DTS class và giới hạn lưu log; không ngắt transaction của hệ thống Production tùy tiện.

### 10.2. Destination ghi chậm

**Triệu chứng:** DTS collect RPS cao nhưng destination write RPS thấp; backlog tăng, đích CPU/storage IO cao, nhiều locks hoặc unique conflicts.

**Kiểm tra:** database target CPU/memory, disk IOPS/latency, `max_connections`, active sessions, `InnoDB row lock`, index/foreign keys, triggers, conflict handling và storage free space.

**Khắc phục:** right-size destination, cải thiện schema/index theo migration plan, giảm competing report queries, điều chỉnh task spec; không tắt foreign keys/triggers hoặc uniqueness Production chỉ để “cho DTS nhanh” nếu làm sai ràng buộc dữ liệu.

### 10.3. Tải mạng và cross-Region

**Triệu chứng:** network latency/BPS thấp hoặc biến động, source/destination ở hai Region, transit NAT/VPN/Express Connect tắc, packet loss.

**Khắc phục:** kiểm tra đường truyền private, quota/bandwidth/VPC peering/CEN/Express Connect, chọn Region DTS phù hợp, tối ưu data path/codec theo connector. **Không chuyển database public cho mọi nguồn** chỉ để tránh một cấu hình network sai. Cross-region latency không thể cải thiện bằng cách tăng số row scanners vô hạn.

### 10.4. DTS instance class bị giới hạn

Các lớp DTS có mức **RPS** khác nhau. Với **DTS Serverless instance** theo tài liệu tháng 03/2026, ví dụ:

| DTS Units (DUs) | Mức maximum RPS tham khảo |
| --- | ---: |
| 1 | 200 |
| 2 | 1.000 |
| 4 | 3.000 |
| 8 | 9.000 |
| 16 | 17.000 |
| 32 | 35.000 |

Đây là **mức trần tham khảo** trong điều kiện lý tưởng của một dòng DTS Serverless, **không có cam kết SLA throughput**. Không cộng DU/RPS từ bảng này với các instance class khác. Nếu source tạo 10.000 row changes/s trong thời gian dài, một cấu hình có trần 3.000 RPS sẽ không bắt kịp chỉ nhờ retry.

### 10.5. Hotspot tables và DDL

Một bảng `orders` duy nhất nhận phần lớn UPDATE còn những bảng khác gần idle có thể tạo **skew** trên luồng apply. Thay đổi DDL khi schema/full stage đang chạy có thể làm task lỗi hoặc dữ liệu lệch. Trước khi chia task theo bảng, cần đánh giá **giao dịch cross-table** và conflict handling: chia đôi một transaction thành hai streams độc lập có thể làm đích thấy trạng thái tạm thời không nhất quán.

### 10.6. Mẫu bảng điều tra incident

| Triệu chứng | Kiểm tra ưu tiên | Thao tác có kiểm soát |
| --- | --- | --- |
| Lag tăng tuyến tính | Source changes > destination applies | Tăng sink throughput, tối ưu transaction/batch |
| Lag tăng ngay sau task restart | Backlog bình thường đang được replay | Theo dõi catch-up rate và source log headroom |
| Lag hiển thị 1–2s khi source idle | Không có DML mới, timestamp metric dao động | Heartbeat lab/đối chiếu source committed watermark |
| DTS `Failed` do log purged | Source retention không đủ | Không restart mù quáng; đánh giá rebuild snapshot |
| Chỉ một hot table chậm | PK/indices, target conflicts/locks | Tối ưu target, phân loại writer contention |
| Lag tăng sau DDL | Schema mismatch/unsupported operations | Freeze DDL, kiểm tra precheck/task errors |
| Source CPU tăng khi full load | Full copy quá nặng | Giảm full load RPS, chạy off-peak, tăng headroom |
| Các rows sai dù lag thấp | Mapping, triggers, PK, cascade, type conversion | Data verification + business reconciliation |
| App mới kết nối đích thấy lỗi | Target không đủ account/schema/endpoint/permissions | Khôi phục route nguồn, sửa đích, kiểm chứng |

## 11. Giới hạn độ trễ bằng backpressure, throttling và binlog headroom

Độ trễ không phải nút bấm có thể đặt `latency=0`. Nó là kết quả của **tốc độ dữ liệu phát sinh, pipeline capacity và thời gian hệ thống bị ngắt**.

### 11.1. Tốc độ catch-up

Giả sử backlog hiện có 2.000.000 changed rows; sau khi mở rộng destination, source sinh 4.000 rows/s, đích apply 9.000 rows/s:

```text
Net catch-up rate = 9000 - 4000 = 5000 rows/s
Estimated drain time = 2,000,000 / 5,000 = 400s (~6 phút 40 giây)
```

Con số chỉ để lập capacity budget. Thực tế `RPS` có thể biến động mạnh bởi row size, transactions/DDL, network và retries; kiểm chứng bằng metric thực và cộng thêm margin trước cutover.

### 11.2. Binlog headroom

Nếu source chỉ giữ **24 giờ binlog**, DTS ngừng hơn 24 giờ có nguy cơ mất điểm đọc. Khi full stage chạy dài, cần giữ logs lâu hơn, ví dụ **ít nhất 7 ngày** trong các MySQL full+incremental scenarios tài liệu DTS nêu. Nhưng retention phải bù được cả:

```text
Required_retention > expected_full_duration
                    + maximum_task_outage
                    + backlog_drain_time
                    + operational_safety_margin
```

Đây là phương pháp lập kế hoạch, không phải quy tắc API chính thức. Cần xem dung lượng binlog/storage phát sinh: tăng retention bảo vệ CDC nhưng có thể tăng phí storage/source disk pressure. Bật alert **log headroom**, không chờ đến khi có lỗi `binlog not found`.

### 11.3. Khi nào throttle và khi nào scale?

| Tình huống | Biện pháp ưu tiên | Trade-off |
| --- | --- | --- |
| Full copy làm OLTP chậm | Giảm full RPS/MBps hoặc dời off-peak | Snapshot kéo dài; tăng log backlog |
| Destination quá tải | Tăng capacity/giảm workloads khác | Tốn phí, cần maintenance |
| DTS instance đạt class limit | Chọn higher class/DU nếu hỗ trợ | Tăng DTS phí |
| Cross-region bandwidth tắc | Đánh giá network/region plan | Có phí traffic, không đổi locality miễn phí |
| Backlog đã lớn nhưng source nhẹ | Tăng apply throughput, bảo vệ destination | Có thể làm đích lag/locks nếu quá nhanh |
| Source rate burst không kiểm soát | Source producer rate limit/batch nhỏ hơn | Phải cân nhắc ảnh hưởng nghiệp vụ |

Không có lý do để tăng tốc DTS đến mức khiến **RDS Production mất SLO checkout**. Đặt cả **source health** và **target freshness** vào quyết định.

## 12. Data verification: lag thấp chưa đủ chứng minh dữ liệu đúng

Theo tài liệu DTS **12/10/2026**, có thể cấu hình **schema verification, full data verification và incremental data verification**, trong task hoặc dưới dạng verification task tùy mode được hỗ trợ.

### 12.1. Ba phương pháp

| Kiểu | Kiểm tra | Giới hạn quan trọng |
| --- | --- | --- |
| **Schema verification** | Tên bảng/cột, types/structure theo phạm vi hỗ trợ | Có thể báo khác khi hidden columns/field mappings |
| **Full data verification** | Full row count hoặc **field validation by sampling** | Có phí/đọc nguồn, không phải luôn so mọi byte |
| **Incremental verification** | Các changes đã xảy ra trong incremental window | Không phát hiện mọi chỉnh sửa thủ công trực tiếp ở đích |

Với full verification, tài liệu nêu **row-count verification** không kiểm tra giá trị từng field; **full-field validation by row sampling** so các cột ở các rows được chọn, thường chọn tỷ lệ 10–100% theo task. **Một kết quả row count bằng nhau không chứng minh từng row giống nhau**.

### 12.2. Các giới hạn dễ quên

- Một bảng hơn **10.000 rows không có PK/unique index** có thể bị bỏ qua trong full verification.
- Incremental verification yêu cầu PK/unique key để định danh rows.
- Full verification và incremental verification **độc lập**, có thể bắt đầu khi replication lag về zero lần đầu tùy task type.
- Với external filters, column mappings, ETL changes hoặc một số network/edition, kết quả có thể khác và có mode không hỗ trợ.
- Verification có thể **tăng CPU/IO** của source và destination. Cấu hình **rate limit RPS/MBps** và chạy off-peak.
- Một số verification tasks vẫn **bị tính phí khi paused**, nên cần kiểm tra billing/lifecycle.
- Data verification **không thay business reconciliation**: một đích có payment status mới nhưng logic tính doanh thu sai vẫn có thể row-equal ở một tầng khác.

### 12.3. Kiểm chứng nghiệp vụ song song

Với Orders:

```sql
-- Chạy ở nguồn và đích với cùng cutoff/transaction consistency.
-- Không dùng một COUNT tại hai thời điểm khác nhau khi source vẫn ghi
-- rồi kết luận chênh lệch nhất thời là mất dữ liệu.
SELECT COUNT(*) AS n_orders
FROM orders
WHERE created_at >= '2026-11-28 00:00:00'
  AND created_at <  '2026-11-29 00:00:00';

SELECT currency, COUNT(*) AS n_paid, SUM(amount) AS gross_amount
FROM payments
WHERE status='PAID'
  AND paid_at >= '2026-11-28 00:00:00'
  AND paid_at <  '2026-11-29 00:00:00'
GROUP BY currency;
```

Đây là ví dụ cho dữ liệu đã xác định timezone và schema; **tổng doanh thu không được trộn VND/USD**. Nếu source có writes liên tục, nên dùng DTS verification, consistent snapshots hoặc một **frozen cutoff/watermark** để so sánh. Kiểm tra count/hash theo PK ranges và sample rows với cùng normalization, bao gồm `NULL`, `DECIMAL`, timezone, Unicode, BLOB.

### 12.4. Verification gate trước cutover

```text
GATE 1: Full load completed; incremental healthy
GATE 2: Data verification status success for supported objects
GATE 3: No unexplained row count or field mismatches
GATE 4: Critical business metrics/orders/payments reconciled
GATE 5: Latency below cutover threshold for sustained window
GATE 6: Source logs/backup still available; rollback plan approved
```

Không dùng nút `Ignore Error` để đi qua verification failures nếu chưa có documented business acceptance. Một số conflicts hay differences có thể do transforms/filtering được thiết kế, nhưng phải có **mapping contract** và báo cáo giải thích.

## 13. Schema drift, DDL và kiểu dữ liệu không tương thích

CDC không chỉ chuyển DML. Ứng dụng Production vẫn phát hành code và **ALTER TABLE**; nếu source đổi schema khi DTS chưa xử lý tương ứng, pipeline có thể lỗi, bỏ cột hoặc ghi sai dữ liệu.

### 13.1. Phân biệt thay đổi có thể và không thể tương thích

| Thay đổi | Rủi ro trong migration | Kiểm soát |
| --- | --- | --- |
| Thêm cột nullable/default | Target chưa có column, mapping khác | Versioned schema migration & verification |
| Rename cột/bảng | DTS object mapping còn tên cũ | Plan DDL cutover và update selected objects |
| Đổi `VARCHAR` → `DECIMAL` | Cast/truncation, dữ liệu sai kiểu | Test conversion bằng sample và strict mode |
| Đổi collation/charset | Unicode/case-sensitive join behavior khác | Compatibility test và text hash normalization |
| Thay PK/UNIQUE | UPDATE/DELETE không định danh đúng | Freeze DDL, migration script và re-precheck |
| Triggers/foreign-key cascades | Side effects khác ở đích | Test semantics, kiểm tra DTS constraints |
| Partitioning/large objects | Performance và SQL support khác | Table-by-table plan, sample verification |

Tài liệu DTS MySQL synchronization nêu trong **full/incremental synchronization**, DTS có thể tạm **vô hiệu hóa foreign-key checks/cascade operations ở session**. Vì vậy source sử dụng `ON DELETE CASCADE` có thể gây khác biệt nếu CDC không mang đủ child-row semantics theo trường hợp hỗ trợ. **Không mặc định dữ liệu sẽ nhất quán chỉ vì khai báo FK giống nhau ở đích**; phải test cascade operations và document constraint behavior.

### 13.2. Freeze DDL ở giai đoạn nhạy cảm

Với MySQL migration, tài liệu chính thức khuyến cáo **không thực hiện DDL trong schema/full stage**. Trong incremental stage, supported DDL operations phụ thuộc source/dest pair; danh sách hỗ trợ không bảo đảm tất cả online DDL, custom SQL, triggers, routine privileges đều giống nhau.

Lập một **schema change freeze window**, so khớp migrations trên CI/CD, rà MaxCompute/analytics consumers nếu có. Nếu bắt buộc deploy DDL, cần change review, staging rehearsal, kiểm tra DTS task health và khả năng replay/backfill.

### 13.3. Rename/mapping và data ownership

DTS cho phép chọn **database/table/column objects** và một số mapping. Nhưng mapping một bảng sang tên khác không tự hợp nhất schema semantics; conflict handling `Ignore Errors and Proceed` có thể bỏ qua rows có duplicate PK. Dùng mode này mà không reconciliation có thể gây mất dữ liệu một cách âm thầm.

Không nên chỉnh đích bằng tay trong khi source vẫn là authoritative writer. Mọi sửa chữa thiếu dữ liệu tại đích cần có runbook để tránh bị log apply sau đó ghi đè.

## 14. Những lỗi khiến đồng bộ không an toàn dù task không Failed

### 14.1. Hai nơi cùng ghi (split-brain)

Nếu cả source và destination cùng chấp nhận writes trong thời gian DTS migration một chiều:

```text
Source update order 1001 -> PAID
Destination update order 1001 -> CANCELLED
DTS applies source change -> destination PAID (overwrites CANCELLED)
```

Đây không phải “active-active replication” mà là **xung đột nghiệp vụ**. Chỉ có một authoritative writer trước cutover. Đích chỉ được test bằng queries/controlled synthetic data ở namespace tách biệt, không nhận production writes độc lập cho tới khi đã hoàn tất chuyển quyền ghi.

### 14.2. DTS tự retry task sau sự cố

Trong một số migration scenarios, DTS có cơ chế **automatic retry failed task** kéo dài tới bảy ngày theo tài liệu. Sau khi cutover, nếu không **stop/release task** hoặc thu hồi DTS write permission ở đích, một task tự phục hồi có thể **ghi thay dữ liệu mới trên đích bằng dữ liệu cũ từ nguồn**. Vì vậy dừng/giải phóng DTS migration task là bước **bắt buộc** trong kế hoạch handoff.

### 14.3. Full copy chậm vì bảng không PK

Không có PK/unique key có thể khiến full migration kém hiệu quả hoặc verification bị bỏ qua. Cần kiểm tra bảng, xây kế hoạch thêm khóa hoặc alternative replication strategy với business owner. Không tự đặt surrogate key lên dữ liệu lịch sử sai/đã có duplicates mà chưa kiểm chứng semantics.

### 14.4. Source idle làm lag hiển thị tăng

Khi source không có DML, timestamp change cuối cùng có thể cũ, gây **lag metric dao động** dù không có backlog. Tài liệu DTS mô tả heartbeat table cập nhật định kỳ ở một số **self-managed MySQL** scenarios để hỗ trợ phép đo. Chỉ tạo heartbeat khi connector/doc cho phép và có quyền; heartbeat không được lẫn với dữ liệu nghiệp vụ hoặc gây chi phí/lock không cần thiết.

### 14.5. Xóa nhầm bảng nội bộ DTS

DTS có thể tạo bảng checkpoint `increment_trx` trên destination trong một số kiểu incremental migration. **Không xóa hoặc truncate bảng này** khi task đang chạy; làm vậy có thể khiến task thất bại hoặc mất điểm resume. Các bảng metadata khác phụ thuộc version, nên cần hỏi hỗ trợ khi nghi là object nội bộ.

## 15. Cutover ít gián đoạn từ RDS MySQL sang PolarDB/RDS

Mục tiêu của cutover là chuyển **single writer** từ nguồn sang đích khi full load hoàn tất, backlog CDC đã được áp dụng và business validation đạt.

### 15.1. Timeline minh họa

```mermaid
sequenceDiagram
    participant App as Orders API
    participant SRC as Source RDS
    participant DTS as DTS
    participant DST as Destination PolarDB
    participant Ops as Operator
    Ops->>DTS: Configure schema + full + incremental
    DTS->>SRC: Read snapshot + binlog
    DTS->>DST: Full load + apply changes
    Ops->>DTS: Verify full & incremental
    Ops->>App: Pause new writes / enter maintenance mode
    App-->>SRC: Drain in-flight transactions
    DTS->>DST: Catch up to final source watermark
    Ops->>DTS: Confirm low lag + consistency
    Ops->>App: Switch connection to destination
    App->>DST: New writes + read/write smoke tests
    Ops->>DTS: Stop/release migration task after approval
```

### 15.2. Checklist trước cutover

1. Đã test ứng dụng với engine version, SQL mode, charset, collation và driver của đích.
2. Đích có storage/CPU/IO và **connection capacity** đủ tải cao điểm; indexes/permissions/SSL/VPC/whitelist đã hoàn thiện.
3. DTS full stage completed, incremental khỏe, log retention đủ; **data verification và business reconciliation PASS**.
4. Có maintenance window, người duyệt, feature flag/traffic switch, TTL DNS/connection pool restart plan.
5. Có source backup/PITR và lịch giữ nguồn read-only, rõ ai chịu trách nhiệm rollback dữ liệu sau khi đích nhận writes.
6. Có idempotency key cho checkout/payment vì transaction commit có thể mơ hồ khi connection reset.

### 15.3. Freeze và chuyển quyền ghi

1. Bật maintenance mode hoặc pause write traffic upstream; **đợi transactions đang chạy hoàn tất**.
2. Ghi **final source high watermark** / một business commit marker đã được xác nhận.
3. Đợi DTS apply tới mốc này; so row counts/critical sums và replication lag nhiều mẫu liên tiếp.
4. Đổi app DB endpoint/secret/connection pool theo deployment đã phê duyệt; khởi tạo service và smoke tests.
5. Chỉ mở writes ở **destination** khi chắc chắn source không còn writer; không để hai môi trường cùng nhận thanh toán.
6. Sau giai đoạn theo dõi thành công, **stop/release DTS migration** hoặc revoke write privilege của DTS trên đích đúng quy trình để tránh replay cũ.

**RPO=0 chỉ có thể được đánh giá** nếu không có writes sau final watermark ở source và mọi change trước đó đã được xác minh ở đích; “lag hiển thị 0 ms” một lần không đủ để cam kết không mất dữ liệu.

### 15.4. Rollback không phải chỉ đổi hostname

Sau khi destination đã nhận writes mới, chuyển ngược về source cũ sẽ **mất hoặc đảo chiều những transaction mới** nếu không có reverse sync/reconciliation. Phương án:

- **Trước khi mở writes ở đích:** có thể chuyển kết nối về nguồn nếu chưa mất consistency/đã xác minh write freeze.
- **Sau khi mở writes ở đích:** cần plan reverse CDC hoặc business reconciliation, controlled source promotion theo quy trình và chính sách data-loss/compensation đã duyệt.
- Với payment, refund, inventory, audit, không “xóa dữ liệu đích để làm lại” nếu đã có giao dịch thật chưa được đồng bộ ngược.

Ghi rõ **point of no simple rollback** trong cutover checklist, không để operator giả định undo được việc đã chuyển dữ liệu chỉ bằng một DNS record.

## 16. CDC phục vụ phân tích: data subscription, DataWorks và sink-specific semantics

Không phải mọi trường hợp CDC đều để **thay database giao dịch**. Nhiều hệ thống dùng CDC để đẩy thay đổi vào warehouse hoặc dịch vụ tìm kiếm gần thời gian thực. Với Orders, kiến trúc có thể là:

```mermaid
flowchart LR
    RDS["RDS/PolarDB OLTP"] --> DTS["DTS synchronization / change tracking"]
    DTS --> DST["Supported OLAP/NoSQL destination"]
    DTS --> SUB["DTS data subscription consumer"]
    SUB --> EVENT["Durable change-event log / buffer"]
    EVENT --> ETL["DataWorks / stream processing"]
    ETL --> DW["MaxCompute ODS, DWD, DWS"]
    DW --> BI["Hologres / BI"]
```

Đây là **kiến trúc tham khảo**, không có nghĩa DTS data subscription tự ghi sang bất kỳ queue, DataWorks hay MaxCompute nào. Cần chọn **cặp source–destination DTS hỗ trợ**; nếu consumer tùy biến, ứng dụng phải vận hành buffer, schema conversion, offset và target writes.

### 16.1. Những điểm khác biệt với migration

| Thuộc tính | Migration sang DB tương thích | CDC sang warehouse |
| --- | --- | --- |
| Mục tiêu | Chuyển authoritative writer | Xây dữ liệu phân tích/serving |
| Cấu trúc đích | Thường gần schema nguồn | Có thể đổi grain, partition, denormalize |
| DELETE | Phải phản ánh xóa đúng row | Có thể cần tombstone hoặc lịch sử SCD |
| UPDATE nhiều lần | Giá trị mới nhất | SCD/history event hay current snapshot tùy contract |
| Transaction | Giữ semantic OLTP trong source/dest pair | Consumer phải định nghĩa transaction boundary |
| End-to-end freshness | Gần cutover và app health | DTS lag + ETL lag + materialization + BI cache |
| Error handling | DTS task error, target conflict | Dead-letter/quarantine, replay theo event ID |
| Retention | Source binlog và task checkpoint | Cả source binlog, DTS subscription window và downstream event log |

### 16.2. Bảng event contract mẫu

```json
{
  "eventId": "orders-mysql:binlog-001:seq-10001",
  "source": "rds-orders-primary",
  "schemaVersion": "orders-v3",
  "table": "orders",
  "operation": "UPDATE",
  "primaryKey": {"orderId": "1001"},
  "before": {"status": "CREATED"},
  "after": {"status": "PAID"},
  "sourceCommitTimestamp": "2026-11-29T03:01:00Z",
  "sourceOffset": "example-opaque-log-position",
  "transactionId": "txn-example-01"
}
```

Đây là **envelope do ứng dụng tự chuẩn hóa**, **không phải JSON chính thức do mọi DTS connector phát ra**. Các trường `transactionId`, `before`, `after`, source offset có thể không sẵn ở mọi source/mode. Không xây business correctness phụ thuộc trường mà connector không cam kết cung cấp.

### 16.3. Consumer có checkpoint đúng

```text
receive change event E with source offset O
  -> validate schema / deduplicate (sourceId, transactionId, event seq)
  -> write durable sink / process tombstone / transaction equivalent
  -> verify success or record deterministic failure
  -> ONLY THEN acknowledge/checkpoint O

if consumer crashes before ack:
  -> E may be delivered again; same idempotency key avoids duplicate effect
```

Nếu ack offset **trước** khi sink commit, crash ở giữa có thể làm **mất event**. Nếu commit sink rồi crash trước ack, event có thể **được gửi lại**, do đó idempotency là bắt buộc. Khi subscription retention hết, replay từ offset cũ không còn khả thi; phải backfill/re-snapshot hoặc dùng durable event-log storage tùy kiến trúc.

### 16.4. Chất lượng dữ liệu và quyền xóa

CDC xử lý `DELETE` và privacy delete requests phải truyền xuyên các tầng. Nếu nguồn xóa PII nhưng warehouse chỉ append snapshots mãi mãi, hệ thống có nguy cơ không đáp ứng data lifecycle/privacy policy. Thiết kế retention, tombstone, data subject lookup/masking và sự kiện xóa theo phương án quản trị dữ liệu đã duyệt.

## 17. Mạng, RAM, quyền database và bảo vệ dữ liệu trong quá trình di chuyển

### 17.1. Mô hình tối thiểu

```text
Alibaba Cloud account/project
  |
  +-- VPC Source: RDS/PolarDB private endpoint
  |        |
  |        +-- dts_source_user (read/log privileges)
  |
  +-- DTS task (approved Region and instance class)
  |        |
  |        +-- RAM control plane / service linkage authorization
  |        +-- Secure source/destination network path
  |
  +-- VPC Destination: PolarDB/RDS private endpoint
           |
           +-- dts_sink_user (schema/DML as required)
           +-- app_orders_user (after cutover)
```

Tùy Region, endpoint type và source–destination pair, DTS có thể truy cập qua Alibaba Cloud instance network, VPC, CEN, VPN, Express Connect hoặc private/public routes được hỗ trợ. Nếu dùng external/self-managed source, phải cấu hình connectivity và IP/CIDR whitelist chính xác.

### 17.2. Các lớp quyền

| Lớp | Cấp quyền đúng | Không nên làm |
| --- | --- | --- |
| RAM/API | Tạo/sửa DTS task, xem trạng thái, whitelist theo vai trò | Runtime service có quyền xóa mọi DTS/RDS |
| Source DB | SELECT + binlog/replication/metadata cần cho task | Dùng tài khoản root lâu dài |
| Destination DB | DDL/DML tương ứng migration/sync phases | Cho DTS quyền admin vĩnh viễn sau cutover |
| Network | DTS CIDR cụ thể/SG và private routes | `0.0.0.0/0` cho MySQL 3306 |
| Secret lifecycle | Secrets Manager/managed credential và rotation plan | Hardcode password trong job definitions/screenshots |
| Encryption | SSL/TLS/secure network theo endpoint | Tắt verification để “đơn giản cho kịp cutover” |
| Governance/audit | Change approval, logs, verification reports | Export raw PII ra laptop/ticket công khai |

DTS có thể tự thêm CIDRs máy chủ của nó vào source/dest whitelist theo một số đường kết nối. Tài liệu DTS cảnh báo việc này tạo bề mặt truy cập cần kiểm soát: chỉ dùng các CIDRs cần thiết, kiểm tra lại sau migration, không để public endpoint/whitelist mở vô thời hạn.

### 17.3. Data minimization trong migration

Nếu chỉ cần cột `order_id`, `status`, `amount` cho phân tích, không tự chuyển mọi `customer_phone`, `identity_number`, token hoặc raw payment payload. DTS hỗ trợ chọn object ở một số cấp schema/table/column và filtering theo connector; kiểm tra row/filter semantics trước khi dùng. **Việc loại PII khỏi bản sao phân tích giảm rủi ro và chi phí**, nhưng không dùng filter cột cho migration giao dịch nếu làm mất logic ứng dụng.

Đối với dữ liệu nhạy cảm: mã hóa trên đường truyền và tại nơi lưu, KMS/secret rotation, chính sách Region/data residency, retention, quyền download/export và audit. Đừng dùng sample production data chưa ẩn danh trong lab.

### 17.4. Quản trị thay đổi schema và quyền

Trước khi bật task, lưu **migration manifest**:

```yaml
# Mẫu ghi chép thao tác, KHÔNG phải DTS API config có thể apply.
migrationId: orders-move-20261129
source: rds-orders
destination: polardb-orders
sourceAuthoritative: true
enginePair: MySQL-to-MySQL-compatible
objects:
  - orders
  - order_items
  - payments
  - inventory
phases: [schema, full, incremental, verify, cutover]
dataOwner: orders-domain
securityApproval: required
binlogRetentionPolicy: ">= expected full + outage + catchup + margin"
dataVerification: required
rollbackPlan: reviewed
```

Manifest là tài liệu review, không chứa password. Với source/dest pair khác, cập nhật phạm vi hỗ trợ DTS; không copy nguyên manifest rồi coi là đã cấu hình resource thật.

## 18. Vận hành: cảnh báo, runbook và đường phân cấp trách nhiệm

### 18.1. Quan sát đa tầng

| Nhóm | Metrics/event | Người xử lý |
| --- | --- | --- |
| DTS task | Running/Failed, stage progress, retries, lag | Data platform/SRE |
| DTS data plane | Collect/cache/write RPS/BPS, network latency | SRE/data platform |
| Source MySQL | CPU, IO, binlog retention/headroom, long transactions | DBA |
| Destination DB | CPU, write latency, locks, free disk, max connections | DBA/SRE |
| Data correctness | DTS verification differences, business reconciliation | Data owner/DBA |
| Application | Checkout success/latency, read-after-write, errors | App team |
| Security | Whitelist changes, role creation, credential expiry | Security/platform |
| FinOps | DTS class/duration, cross-region traffic, temporary dual DB cost | Platform/Finance |

Alert nhận từ DTS verification và **CloudMonitor** có thể cần cấu hình/subscription riêng. Theo tài liệu DTS verification, thiết lập rule trong DTS **chưa đủ** nếu không đăng ký nhận thông báo qua CloudMonitor tương ứng. Kiểm thử đường alert bằng một sự kiện lab, không chỉ nhìn “đã bật”.

### 18.2. Runbook mức ưu tiên

1. **Lag vượt ngưỡng nhưng task Running:** kiểm tra source rate, DTS class, target apply và network; so với SLO app/BI.
2. **Log gần hết retention:** ưu tiên giữ nguồn logs và khôi phục xử lý; xem có cần tăng retention/source disk, không đơn giản chờ task tự hồi phục.
3. **DTS task Failed:** đọc chính xác error code/Quick Diagnostics, kiểm tra source/failover/credentials/schema. Không reset task nếu điều đó xóa checkpoint/hở log.
4. **Verification mismatch:** dừng cutover, lưu báo cáo chênh lệch, đối chiếu PK ranges và changes sau cutoff.
5. **Destination quá tải:** giảm full load RPS hoặc competing workload, tăng target capacity có điều kiện; không tắt constraints mà bỏ kiểm thử.
6. **Schema change chưa phê duyệt:** freeze DDL, cân nhắc restore schema compatibility hoặc reinitialize object theo tài liệu.
7. **Source failover:** xác nhận DTS vẫn đọc đúng binlog topology; một số self-managed MySQL scenarios có thể fail task khi primary/replica switch.
8. **Sau cutover bị lỗi ứng dụng:** áp dụng đường rollback/reconciliation theo giai đoạn, tránh tạo split-brain writes.

### 18.3. Không nhầm task health với business readiness

Một task `Running` với `lag=0` không xác nhận:

- Source và dest đúng cùng schema, collation, unique constraints.
- Full dataset đã được verify mà không bị bỏ qua các bảng thiếu PK.
- Business metrics không có duplicate.
- Đích đã có user/grants/index/query plans để phục vụ ứng dụng.
- Không còn writes vào source sau cutover.

Do đó báo cáo trạng thái nên có hai nhãn riêng: **Replication Health** và **Migration Business Readiness**.

## 19. FinOps: chi phí cả thời gian chạy song song lẫn dữ liệu truyền

Trong online migration, **nguồn và đích cùng hoạt động** trong nhiều giờ/ngày. Chi phí tổng thể không chỉ là DTS instance.

| Thành phần | Vì sao phát sinh | Cách kiểm soát |
| --- | --- | --- |
| DTS migration/sync instance | Instance class/DU, thời gian chạy và billing mode | Chọn class theo source delta rate và window |
| Source DB | Full scan read IO, binlog retention, tăng log/disk | Off-peak, throttling, storage capacity |
| Destination DB | Compute, write IO, indexes/redo, storage/logs | Right-size và tuning trước migration |
| Dual-running databases | Giữ hai môi trường cho verification/rollback | Đặt ngày review/cleanup rõ ràng |
| Cross-region/network | Bandwidth/transfer qua VPC/NAT/CEN/VPN, inter-region | Chọn topology và cost path phù hợp |
| Verification task | Row sampling/full checks và incremental checks | Chọn rate limits và audit billing |
| Monitoring/logging | CloudMonitor/SLS, metric/log retention | Chọn ngưỡng, sampling và retention |
| Downstream CDC | Event buffer, queue/OSS, DataWorks/MaxCompute | Retention/compaction và batch policy |
| Backfill/reinitialize | Lặp full scan, writes và job-hours | Data owner approval, avoid unnecessary resets |

### 19.1. Công thức dự toán định tính

```text
Migration_total ≈
    DTS_instance_hours × DTS_price_by_class
  + source_database_extra_IO_and_log_storage
  + destination_database_node_hours_and_storage
  + temporary_dual_run_days × base_DB_daily_costs
  + network_transfer_and_cross_region_fees
  + verification_monitoring_backup
  + downstream_consumer_and_backfill_costs
```

Đây là biểu thức quản lý chi phí, không phải báo giá. Pricing phụ thuộc Region, dịch vụ, instance class, RPS/data transfer và chính sách hiện hành. Không áp **RPS tối đa của Serverless DTS** làm cam kết performance hoặc công thức tuyến tính của hóa đơn.

### 19.2. Trade-off: tăng class hay chấp nhận backlog?

Ví dụ: source trung bình 5.000 row changes/s, đích chỉ xử lý 3.000/s. Giữ class nhỏ khiến backlog tăng, binlog retention rủi ro, migration kéo dài nhiều ngày (tăng dual-run cost). Tăng class có thể giảm thời gian và tổng phí nếu đích/network đủ mạnh. Ngược lại, tăng DTS class khi target IOPS đã full chỉ tăng hóa đơn mà lag không giảm. Quyết định từ **end-to-end bottleneck metrics**, không từ giá DTS một mình.

### 19.3. Cleanup sau cutover là một bước thiết kế

Sau thành công phải có owner và lịch xử lý:

- Stop/release migration task hoặc revoke DTS write account trên đích theo approval.
- Thu hồi temporary DTS whitelist/SG rules, xóa secret cũ theo rotation policy.
- Đóng nguồn cũ **sau** rollback window và backup/data retention approval.
- Đóng verification task không cần thiết khi có thể (lưu ý có modes vẫn tính phí khi paused).
- Dọn temporary storage/logs, update CMDB/asset inventory, cost tags và tài liệu endpoint.

**Đừng xóa nguồn ngay khi thấy lag bằng 0**, và cũng đừng giữ toàn bộ song song vô hạn mà không có ngân sách/owner.

## 20. Bài thực hành: full load + CDC cho Orders và kiểm soát lag

### 20.1. Phạm vi và tài nguyên

Tạo **hai database MySQL-compatible lab** trong Alibaba Cloud theo tài khoản được cấp (ví dụ source RDS MySQL và destination RDS/PolarDB lab) và một **DTS migration/synchronization task** có quyền chỉ trên bảng thử nghiệm. Dùng private network và budget/alert. Dữ liệu mẫu không chứa PII/thông tin thanh toán thật.

```text
Region:              Region được Alibaba Cloud hỗ trợ cho cặp engine
Source:              RDS MySQL — orders_cdc_lab
Destination:         RDS/PolarDB MySQL — orders_cdc_lab
DTS migration types: Schema + Full + Incremental
Source log format:   ROW / FULL row image
Source binlog:       ON, retention phù hợp full + incremental
Sample tables:       orders, payments
Cutover plan:        Mô phỏng trên lab, không đổi Production endpoint
Target SLO example:  incremental lag < 5 seconds while source active
```

Số 5 giây là **ngưỡng lab minh họa**, không phải bảo đảm của DTS. Nếu không được tạo tài nguyên hoặc thiếu ngân sách, nộp bản thiết kế, dữ liệu mẫu và expected results; **không tuyên bố đã chạy một migration thật**.

### 20.2. Chuẩn bị source schema và dữ liệu

Chạy SQL **chỉ trên source lab**. Đích được DTS tự tạo schema khi stage tương ứng hỗ trợ; không ghi sẵn dữ liệu cùng primary keys nếu đã chọn migration full:

```sql
CREATE DATABASE IF NOT EXISTS orders_cdc_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE orders_cdc_lab;

CREATE TABLE orders (
  order_id BIGINT NOT NULL PRIMARY KEY,
  customer_ref VARCHAR(64) NOT NULL,
  status VARCHAR(24) NOT NULL,
  total_amount DECIMAL(18,2) NOT NULL,
  updated_at DATETIME(6) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE payments (
  payment_id VARCHAR(64) NOT NULL PRIMARY KEY,
  order_id BIGINT NOT NULL,
  currency CHAR(3) NOT NULL,
  amount DECIMAL(18,2) NOT NULL,
  status VARCHAR(24) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  KEY idx_order_id (order_id)
) ENGINE=InnoDB;

INSERT INTO orders
  (order_id, customer_ref, status, total_amount, updated_at)
VALUES
  (1001,'cust-lab-01','CREATED',150000.00,NOW(6)),
  (1002,'cust-lab-02','CREATED',250000.00,NOW(6)),
  (1003,'cust-lab-03','CREATED', 99000.00,NOW(6));

SELECT COUNT(*) AS order_count FROM orders;
```

**Kỳ vọng source trước migration:** ba orders. Cần ghi rõ table names/PK và tránh dùng `customer_ref` là người dùng thật. Bảng `payments` ban đầu trống.

### 20.3. Kiểm tra điều kiện CDC

```sql
SHOW VARIABLES LIKE 'log_bin';
SHOW VARIABLES LIKE 'binlog_format';
SHOW VARIABLES LIKE 'binlog_row_image';
SHOW VARIABLES LIKE 'binlog_expire_logs_seconds';

SHOW CREATE TABLE orders;
SHOW CREATE TABLE payments;
```

Ghi lại actual values, đối chiếu **ROW/FULL** và binlog retention của loại task được chọn. Nếu chưa đạt, yêu cầu DBA điều chỉnh trên **lab** theo hướng dẫn RDS/engine, không tự thay thông số Production.

### 20.4. Cấu hình DTS migration trong Console

1. Mở **DTS → Data Migration → Create Task** (hoặc trang DTS tương ứng trong DMS), chọn Region, tên task và resource group.
2. Chọn **source/destination engine, instance IDs, network access method, accounts**. Test Connectivity, chỉ mở whitelist CIDRs cần.
3. Chọn **Migration Types: Schema Migration + Full Data Migration + Incremental Data Migration**.
4. Chọn hai tables `orders` và `payments`. Giữ tên bảng/schema tương thích, **không dùng Ignore Errors and Proceed** nếu chưa có lý do.
5. Kiểm tra **binlog/precheck**, target storage, PK/unique keys, source permissions và DDL limitations.
6. Chọn instance class phù hợp lab; xem pricing, source/dest IO headroom và policy tốc độ full transfer.
7. Khi **precheck PASS**, khởi chạy. Ghi task ID, thời điểm stage chuyển từ full sang incremental và RPS/BPS/latency.
8. Không đổi source/dest DB instance spec trong khi DTS đang chạy nếu không có change management, vì có thể tăng lag hoặc làm mất data theo cảnh báo tài liệu.

### 20.5. Thử CDC khi source phát sinh thay đổi

Chờ **full stage hoàn tất và incremental healthy** rồi thực hiện transaction sau trên source lab:

```sql
USE orders_cdc_lab;

START TRANSACTION;
UPDATE orders
SET status='PAID', updated_at=NOW(6)
WHERE order_id=1001;

INSERT INTO payments
  (payment_id, order_id, currency, amount, status, updated_at)
VALUES
  ('pay-lab-1001',1001,'VND',150000.00,'PAID',NOW(6));
COMMIT;

-- Thử INSERT và DELETE không liên quan business thật.
INSERT INTO orders
  (order_id, customer_ref, status, total_amount, updated_at)
VALUES
  (1004,'cust-lab-04','CREATED',49000.00,NOW(6));
DELETE FROM orders WHERE order_id=1003;
```

**Trên destination lab**, đợi DTS bắt kịp rồi kiểm tra:

```sql
USE orders_cdc_lab;

SELECT order_id, status, total_amount
FROM orders ORDER BY order_id;

SELECT payment_id, order_id, amount, status
FROM payments ORDER BY payment_id;
```

**Kỳ vọng:** orders 1001=PAID, 1002=CREATED, 1004=CREATED; 1003 không còn; `pay-lab-1001` xuất hiện **một lần** đúng số tiền. Chênh lệch tạm thời trước khi incremental bắt kịp **không tự động đồng nghĩa DTS làm mất record**.

### 20.6. Đo lag, RPS và nguyên nhân

1. Ghi **lag timeseries** trước và sau transaction, cùng collect/apply RPS/BPS.
2. Quan sát lag trở lại baseline khi nguồn ngừng viết; ghi rõ lưu ý metric có thể dao động khi nguồn idle.
3. Thử một **controlled small batch** vào source lab, ví dụ 100–1.000 rows, khi đã có budget/rate limit. Không tạo số lượng khổng lồ để “cố làm nghẽn” instance.
4. Xem source CPU, destination CPU, DTS instance class và network metrics; thử giới hạn full transfer trong **lab** để thấy throughput/độ trễ thay đổi.
5. Tính backlog growth/catch-up time xấp xỉ và so với metric thực.
6. Nếu không có quyền tạo tải, thực hiện phép tính giả lập ở **mục 8/11** và giải thích vì sao không thể suy ra latency chính xác chỉ từ RPS ceiling.

### 20.7. Data verification và business reconciliation

1. Tạo verification task trong DTS nếu cặp engine hỗ trợ.
2. Chọn **Schema Verification**, **Full Data Verification** hoặc mode có thể dùng; ghi rõ nếu không hỗ trợ incremental verification.
3. Thử **row-count** và **field sampling** (nếu được phép, theo chi phí); xác nhận source/dest cùng logical cutoff.
4. So orders count, payments count/sum theo currency và sample row values.
5. Trong **lab**, gây một chênh lệch có kiểm soát ở đích **chỉ khi đã được phép và task không tiếp tục overwrite dữ liệu đó**, rồi quan sát cách verification báo cáo. Khôi phục dữ liệu bằng phương án đã được phê duyệt.
6. Không đưa SQL sửa/DELETE từ verification report chạy thẳng trên Production mà không review.

### 20.8. Mô phỏng cutover an toàn

Không cần đổi Production traffic. Trên lab:

1. Đặt nguồn sang trạng thái **ngừng phát sinh writes** theo bài thực hành.
2. Đợi DTS incremental apply hết changes tới watermark đã ghi, chạy verification.
3. Đổi **một ứng dụng kiểm thử** sang private destination endpoint và chạy read/write smoke test trên **key mới** đã được phê duyệt.
4. Ghi nhận rằng sau khi đích nhận writes mới, rollback cần reconciliation/reverse migration, **không chỉ đổi DNS**.
5. Stop/release DTS migration theo hướng dẫn/approval, bảo đảm không còn task có thể ghi đè dữ liệu ở đích.
6. Cleanup lab theo ngân sách và retention đã được phê duyệt.

### 20.9. Bằng chứng cần nộp

```text
Source/destination engine, Region, network:
Task ID and migration stages:
Source binlog values / retention:
Tables and PK/unique keys:
Full load start/end, elapsed time, source CPU:
Incremental capture/apply RPS/BPS:
Lag before/during/after controlled batch:
Source/dest row counts and amount checks:
Verification status, mismatches and fixes:
Final source watermark and cutover decision:
Schema changes or compatibility concerns:
Cost by DTS/source/target/network/verification:
Remaining risks and cleanup evidence:
```

## 21. Ma trận nghiệm thu và các tình huống lỗi cần mô phỏng

| Mã | Tình huống | Điều kiện đạt |
| --- | --- | --- |
| T01 | Preflight/permissions | Cặp engine hỗ trợ, network/DB permissions hợp lệ |
| T02 | Binlog settings | `log_bin=ON`, ROW, FULL row image |
| T03 | Retention | Giữ log đủ full + outage + backlog margin |
| T04 | Source schema | Bảng có PK/unique key và type tương thích |
| T05 | Full stage | Full copy hoàn tất, source không nghẽn SLO |
| T06 | CDC UPDATE | `orders:1001` thành PAID ở target |
| T07 | CDC INSERT | Payment mới xuất hiện ở target chính xác |
| T08 | CDC DELETE | Order 1003 được loại khỏi target |
| T09 | No dual writes | Source là writer trước cutover, target sau cutover |
| T10 | DTS performance | Có RPS/BPS/latency/target IO metrics |
| T11 | Backlog reasoning | Tính được tăng backlog, catch-up và giới hạn retention |
| T12 | Idle source | Không nhầm lag dao động do thiếu change với lỗi |
| T13 | Full verification | Có row-count/field-check với giới hạn rõ |
| T14 | Incremental verification | Biết connector/PK requirements và khả năng hỗ trợ |
| T15 | Business correctness | Payment count/amount, currency, row sample khớp |
| T16 | Schema drift | Có DDL freeze/compatibility plan |
| T17 | Source failover/log purged | Có runbook, không restart vô hạn và bỏ qua dữ liệu mất |
| T18 | Cutover gate | Lag + verification + app smoke test + source writes frozen |
| T19 | Rollback | Rõ điểm không thể chỉ đổi hostname và cách reconcile |
| T20 | Security | RAM/DB privileges, whitelist, secrets, TLS, audit |
| T21 | Data subscription | Checkpoint sau sink commit, biết 24h window và replay |
| T22 | FinOps | Đủ DTS/dual-run/network/storage/verification costs |
| T23 | Cleanup | Không còn DTS task nguy cơ ghi đè target, quyền tạm thu hồi |

**Không cần gây lỗi nguy hiểm trên Production để đạt các test cases.** Những tình huống như log purged, failover hoặc schema incompatibility có thể được mô phỏng bằng bản thiết kế và trích metrics/history của môi trường lab; chỉ báo **PASS thực nghiệm** khi đã thực sự kiểm chứng.

## 22. Checklist Production và những anti-pattern phải loại bỏ

### 22.1. Checklist trước, trong và sau migration

- [ ] Có owner, mục tiêu RPO/RTO, SLO replication lag và data freshness được nghiệp vụ phê duyệt.
- [ ] Cặp source–destination engine/version/Region được DTS hỗ trợ, có compatibility test.
- [ ] Chọn đúng **migration** hay **continuous synchronization** hay **subscription**.
- [ ] Online migration dùng **schema + full + incremental trong cùng DTS task** khi kịch bản hỗ trợ.
- [ ] Đã kiểm tra PK/unique keys, binlog ROW/FULL và log retention an toàn.
- [ ] Có sizing source/DTS/destination/network và kế hoạch throttling full copy.
- [ ] Precheck lỗi quan trọng được sửa, không ignore vì áp lực timeline.
- [ ] Source DDL freeze trong schema/full stage và có migration manifest.
- [ ] Destination không nhận production writes độc lập trước cutover.
- [ ] DTS performance được theo dõi theo modules collect/cache/write, RPS/BPS/lag.
- [ ] Có cảnh báo lag, backlog growth, source binlog headroom và target saturation.
- [ ] Không coi lag 0 đơn lẻ là nguồn/đích đã đủ dữ liệu và nghiệp vụ đúng.
- [ ] DTS verification đã chạy đúng mode, không bỏ qua bảng thiếu PK và limitations.
- [ ] Business totals/row counts/key samples theo **cùng cutoff** đã được đối soát.
- [ ] Có phương án xử lý DELETE, foreign-key cascade và schema drift.
- [ ] Data subscription consumers ghi sink trước khi ack/checkpoint, có replay/retention plan.
- [ ] Cutover có freeze writes, final watermark, smoke tests, approvals và fallback plan.
- [ ] Có kế hoạch sau cutover để stop/release DTS task, thu hồi write privileges tạm.
- [ ] Rõ **point of no simple rollback** sau khi destination bắt đầu nhận writes.
- [ ] Dữ liệu nhạy cảm được bảo vệ qua VPC, RAM, database permissions, TLS, secrets và masking.
- [ ] Có đầy đủ tính toán phí DTS, hai DB chạy song song, log storage, network, verification và cleanup.
- [ ] Có runbook cho DTS Failed, log hết retention, target nghẽn, lag kéo dài và verification mismatch.

### 22.2. Những anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách thay thế |
| --- | --- | --- |
| Full-only trong khi source vẫn ghi | Thay đổi sau snapshot có thể thiếu | Kết hợp full + incremental hoặc freeze writes |
| Tạo CDC riêng sau full một ngày | Bỏ qua changes ở khoảng trống | Một task có ranh giới snapshot/log nhất quán |
| Binlog ở chế độ STATEMENT/MIXED | Connector có thể không capture đúng row changes | ROW/FULL theo yêu cầu DTS |
| Binlog retention quá ngắn | Log purged trước khi catch up | Retention theo full + outage + backlog |
| Không có PK/unique keys | Full load/verification kém, row mapping sai | Thiết kế key/compatibility trước khi migrate |
| Chỉ xem `Running` hoặc lag thấp | Dữ liệu sai hoặc thiếu vẫn không bị phát hiện | Verification + business reconciliation |
| Giảm full load không tính CDC backlog | Kéo dài migration tới sát log expiry | Tính end-to-end retention headroom |
| Chỉ tăng DTS DU khi target IO full | Phí tăng mà lag không giảm | Tìm bottleneck bằng RPS/BPS/IO |
| Tạo nguồn và đích cùng ghi | Conflict/split-brain và lost updates | Single writer với cutover gate |
| Dùng COUNT hai bên tại hai thời điểm khác | Báo lỗi giả hoặc che lỗi thật | Consistent cutoff và DTS verification |
| Ack subscription trước sink commit | Mất thay đổi khi consumer crash | Commit sink rồi ack/checkpoint |
| Không truyền CDC DELETE | Đích còn records đã xóa | Tombstone/apply deletes đúng contract |
| DDL tự do trong schema/full stage | Task crash/schema mismatch | DDL freeze và staged migrations |
| Ignore precheck/PK conflicts không review | Bỏ rows hoặc làm sai số liệu | Sửa nguyên nhân, verification |
| Sau cutover quên tắt DTS migration | Task tự phục hồi có thể overwrite target | Stop/release/revoke write rights |
| Rollback bằng đổi URL sau khi target đã ghi | Mất giao dịch mới ở đích | Reverse sync/reconciliation có phê duyệt |

## 23. Tài liệu Alibaba Cloud chính thức tham khảo

Các liên kết dưới đây thuộc tài liệu DTS chính thức được đối chiếu theo các bản cập nhật năm **2026**. Hạn mức/cú pháp/các cặp database hỗ trợ có thể thay đổi theo Region, edition, source/destination và console version. Luôn xem đúng hướng dẫn cho **cặp engine** của task trước khi triển khai Production.

- [What is Data Transmission Service (DTS)](https://www.alibabacloud.com/help/en/dts/product-overview/what-is-dts) — kiến trúc full load và incremental capture.
- [DTS synchronization scenarios](https://www.alibabacloud.com/help/en/dts/user-guide/data-synchronization-scenarios) — các loại synchronization và source/dest được hỗ trợ (06/2026).
- [Configure a migration task — new DTS console](https://www.alibabacloud.com/help/en/dts/getting-started/configure-a-data-migration-task-using-the-new-dts-console) — chọn schema/full/incremental, precheck và quyền.
- [Configure migration in a dedicated cluster](https://www.alibabacloud.com/help/en/dts/user-guide/configure-a-data-migration-task) — MySQL binlog ROW/FULL, retention và DDL limits (2026).
- [Create migration task — classic console](https://www.alibabacloud.com/help/en/dts/getting-started/create-a-data-migration-task) — lifecycle incremental migration và cutover.
- [DTS product terms and metrics](https://www.alibabacloud.com/help/en/dts/product-overview/terms) — synchronization latency, timestamp range, subscription checkpoint (2026).
- [How to monitor task performance](https://www.alibabacloud.com/help/en/dts/user-guide/monitor-task-performance) — full/incremental metrics, collection/cache/write topology (08/2026).
- [View synchronization link performance](https://www.alibabacloud.com/help/en/dts/user-guide/view-the-connection-status-and-performance-of-data-synchronization) — RPS/BPS và network latency (09/2026).
- [Troubleshoot incremental latency](https://www.alibabacloud.com/help/en/dts/support/an-incremental-migration-or-synchronization-task-of-dts-is-delayed) — source/instance/target bottlenecks (09/2026).
- [View DTS Insight latency messages](https://www.alibabacloud.com/help/en/dts/user-guide/view-latency-of-the-dts-insight) — chẩn đoán khi lag vượt 600s (09/2026).
- [DTS Serverless instance specifications](https://www.alibabacloud.com/help/en/dts/product-overview/specifications-of-serverless-instances) — DU và RPS tham khảo, không bảo đảm SLA (03/2026).
- [Configure data verification](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification) — schema/full/incremental, quota/rate-limiting và limitations (10/2026).
- [View data verification results](https://www.alibabacloud.com/help/en/dts/user-guide/view-data-verification-details) — differences, recheck và retention của báo cáo (09/2026).
- [DTS FAQ](https://www.alibabacloud.com/help/en/dts/faq) — latency, task precheck, performance (08/2026).
- [Data synchronization FAQ](https://www.alibabacloud.com/help/en/dts/support/data-synchronization-issue) — metric được tính và FAQ (10/2026).
- [Data migration issues](https://www.alibabacloud.com/help/en/dts/support/data-migration-issues) — `increment_trx`, full/incremental riêng và missing PK.
- [Synchronize an entire instance](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-entire-instance) — FK/cascade operations, idle heartbeat, self-managed MySQL.
- [Change tracking FAQ](https://www.alibabacloud.com/help/en/dts/support/advanced-configuration-problem-set) — CDC subscription và consumer behavior (09/2026).
- [Fix expired subscription checkpoint](https://www.alibabacloud.com/help/en/dts/data-subscription-fails-after-the-sdk-is-restarted) — subscription channel retention 24 giờ (06/2026).
- [Reset/reconfigure synchronization task](https://www.alibabacloud.com/help/en/dts/user-guide/reset-a-dts-instance) — resynchronize objects và reset considerations (2026).
- [DTS common errors](https://www.alibabacloud.com/help/en/dts/support/common-errors-and-troubleshooting/) — binlog image, network, task troubleshooting.

**Lưu ý triển khai:** Các hostname, schema, số liệu RPS, thông số SLO, ID, timestamp và dữ liệu Orders trong bài là ví dụ giả lập; không phải cấu hình tài khoản đã được kiểm chứng. Những lệnh SQL thay đổi dữ liệu chỉ chạy trong database lab. **Một kế hoạch full load + CDC tốt phải bảo đảm không có lỗ hổng giữa snapshot và log, duy trì đủ retention, đo được backlog, xác minh kết quả và chuyển quyền ghi đúng một lần bằng quy trình có thể kiểm toán.**



