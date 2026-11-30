# Slow query, execution plan và tối ưu chỉ mục trên Alibaba Cloud RDS

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học tìm hiểu cách xây dựng và vận hành ứng dụng Alibaba Cloud, từ tài khoản, RAM, VPC/ECS/OSS và cơ sở dữ liệu đến container, serverless, tích hợp sự kiện, giám sát, bảo mật và tối ưu chi phí. Bài thuộc chương **Cơ sở dữ liệu quan hệ** này tập trung vào một kỹ năng vận hành có thể tác động trực tiếp tới độ trễ API và hóa đơn database: **phát hiện slow query, đọc execution plan và thiết kế chỉ mục có bằng chứng đo lường**.

Giả sử một hệ thống học trực tuyến chạy **Spring Boot trên ECS/ACK**, dùng **ApsaraDB RDS for MySQL** lưu đơn đăng ký khóa học, học viên và giao dịch. Trang "Đơn hàng của tôi" từng trả về trong 60 ms, nhưng sau khi tăng lên vài triệu đơn, p95 API lên 1,8 giây, CPU RDS cao và người dùng bấm tải lại nhiều lần. Tăng vCPU có thể tạm che triệu chứng, nhưng nếu truy vấn đang quét toàn bảng rồi sắp xếp hàng triệu bản ghi, giải pháp bền vững thường là **xác định SQL template gây tải, đọc execution plan, chọn index đúng thứ tự cột và sửa cách phân trang**.

Các ví dụ chính dùng **MySQL 8.0/8.4 InnoDB trên RDS**, có ghi rõ phần khác nhau khi dùng **RDS PostgreSQL, SQL Server và MariaDB**. Các bước có thể thực hành trên một database lab riêng, không yêu cầu quyền root OS của RDS.

> **Nguyên tắc:** Một truy vấn "có index" vẫn có thể chậm, và một lần `EXPLAIN` đẹp chưa chứng minh production nhanh hơn. Phải đo **tần suất × latency × số hàng đã đọc × tác động CPU/I/O/lock**, rồi kiểm thử **trước/sau** trên dữ liệu và tải đại diện.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **slow query log, SQL template/fingerprint, SQL Explorer and Audit, execution plan, optimizer estimates và actual execution**.
2. Sử dụng **RDS Console, DAS** và các metrics để tìm slow SQL theo **tổng thời gian tiêu thụ**, p95/p99, tần suất, số hàng đọc và tỷ lệ lỗi.
3. Đọc kết quả MySQL `EXPLAIN`: `type`, `possible_keys`, `key`, `key_len`, `rows`, `filtered`, `Extra` và những cảnh báo như `ALL`, `Using temporary`, `Using filesort`.
4. Giải thích **`EXPLAIN FORMAT=JSON`, `EXPLAIN FORMAT=TREE` và `EXPLAIN ANALYZE`**, cũng như giới hạn an toàn khi chạy các lệnh này trên SQL nặng hoặc có tác dụng phụ.
5. Phân biệt primary key, secondary B-tree index, index selectivity/cardinality, clustered index, **composite index, leftmost prefix, range condition và covering index**.
6. Thiết kế index cho `WHERE + JOIN + ORDER BY + LIMIT`, biết khi nào nên dùng keyset pagination và tránh non-SARGable expressions.
7. Hiểu chi phí chỉ mục: **INSERT/UPDATE/DELETE overhead, storage, buffer pool, replication/DDL và lock**, thay vì thêm index cho mọi cột.
8. Thực hành tối ưu một truy vấn danh sách đơn hàng bằng SQL mẫu, so sánh plan, rows examined và latency trước/sau trên RDS lab.
9. Vận hành thay đổi index trên RDS an toàn: canary, maintenance window, Online DDL theo hỗ trợ, backup, query plans, metrics và rollback.
10. Áp dụng công cụ tương đương trên RDS PostgreSQL/SQL Server/MariaDB, không sao chép cú pháp MySQL sang engine khác.

## 2. Khái niệm: từ latency người dùng đến chi phí truy vấn

Một request API chậm có thể gồm nhiều phần:

\[
T_{\text{API}} \approx T_{\text{network}} + T_{\text{pool wait}}
+ T_{\text{SQL service}} + T_{\text{serialization}} + T_{\text{downstream}}.
\]

**`T_SQL service`** có thể chia tiếp thành chờ lock, lấy/giữ connection, optimize/parse, đọc từ buffer cache hoặc disk, join, sort và trả kết quả. Tối ưu index chỉ tác động một phần trong các nguyên nhân đó.

| Thuật ngữ | Diễn giải | Vì sao quan trọng |
| --- | --- | --- |
| **Slow query** | Một lần thực thi SQL vượt threshold được cấu hình | Cho biết mẫu truy vấn chậm, nhưng có thể bỏ sót câu nhanh chạy cực nhiều lần |
| **SQL fingerprint/template** | Nhóm SQL chỉ khác literal/parameter, ví dụ `WHERE tenant_id=?` | Gộp tần suất và chi phí tổng thay vì từng câu độc lập |
| **Query latency** | Thời gian một lần thực thi | p95/p99 phản ánh tail latency tốt hơn một giá trị trung bình |
| **Execution count** | Số lần SQL được gọi | 20 ms × 50.000 lần có thể tốn hơn 1,5 giây × 5 lần |
| **Rows examined** | Số hàng engine phải kiểm tra/đọc khi thực thi, theo metric | Dấu hiệu scan quá nhiều so với số hàng trả |
| **Rows returned/sent** | Số hàng trả về client | Query trả quá nhiều dữ liệu có thể chậm vì network/serialization |
| **Execution plan** | Các thao tác optimizer chọn để thực thi | Cho thấy access path, join order, index, sort |
| **Estimated rows/cost** | Ước lượng optimizer từ statistics | Có thể sai vì thống kê cũ, skew phân phối, correlation |
| **Actual rows/time/loops** | Số đo khi thực thi với công cụ hỗ trợ | So sánh estimate và thực tế, tìm node đắt đỏ |
| **SARGable predicate** | Điều kiện có thể hỗ trợ tìm kiếm qua index hiệu quả | Tránh bọc hàm trên indexed column không cần thiết |
| **Selectivity/cardinality** | Độ phân biệt giá trị của cột, mức hẹp của filter | Quyết định thứ tự và ích lợi của index |
| **Lock wait** | Chờ transaction khác nhả khóa | Tăng index không luôn giúp nếu nguyên nhân là transaction dài |

Ví dụ:

| SQL template | Số lần/giờ | Avg latency | Tổng thời gian thực thi cộng dồn/giờ (ước tính) |
| --- | ---: | ---: | ---: |
| Query A: tìm khóa học | 100.000 | 15 ms | 1.500 giây |
| Query B: báo cáo | 30 | 1.800 ms | 54 giây |
| Query C: cập nhật enrollment | 20.000 | 90 ms | 1.800 giây |

Tổng **cộng dồn thời gian thực thi SQL** có thể vượt **1 giờ thời gian đồng hồ** vì nhiều query chạy đồng thời. Bảng nhằm minh họa **ưu tiên tối ưu query C/A theo tổng tài nguyên**, đồng thời vẫn phải xử lý **query B** nếu nó chặn một API quan trọng có SLA ngắn.

### 2.1. Nút thắt cổ chai có thể nằm ngoài MySQL

~~~mermaid
flowchart TD
  API["API p95 tăng"] --> BREAK["Tách latency: mạng, pool, SQL, serialization"]
  BREAK --> POOL{"Pool wait cao?"}
  POOL -->|"Có"| CONN["Kiểm tra leak, pool size, DB connections"]
  POOL -->|"Không"| SQL["Đối chiếu RDS QPS/TPS, CPU, IOPS, locks"]
  SQL --> LOCK{"Lock waits/deadlocks cao?"}
  LOCK -->|"Có"| TX["Tìm transaction dài và contention"]
  LOCK -->|"Không"| PLAN{"Rows examined / plan xấu?"}
  PLAN -->|"Có"| FIX["EXPLAIN + index/query rewrite + benchmark"]
  PLAN -->|"Không"| OTHER["Kiểm tra network/IO saturation, cache, downstream"]
  FIX --> VERIFY["Kiểm chứng latency + throughput + write cost trước/sau"]
  TX --> VERIFY
  CONN --> VERIFY
  OTHER --> VERIFY
~~~

**Không kết luận "RDS chậm" chỉ từ frontend.** Cần trace request từ Spring Boot đến JDBC, đo connection acquisition time, SQL execution time và thời gian serialize JSON.

## 3. Phát hiện slow query trên Alibaba Cloud RDS và DAS

### 3.1. Những nguồn quan sát phù hợp

| Nguồn | Xem gì | Phạm vi và lưu ý |
| --- | --- | --- |
| **RDS Monitoring and Alerts** | CPU, memory, active connections, QPS/TPS, IOPS, disk usage, cache metrics | Định vị sự cố tài nguyên theo thời gian |
| **RDS Logs → Slow Log Details/Statistics** | SQL vượt ngưỡng, thời gian, số lần, rows theo trường hỗ trợ | Slow log có giới hạn retention, kích thước và độ trễ thu thập |
| **Autonomy Services → Slow Query Logs (DAS)** | Trend, SQL templates, sample, optimization suggestions | Tính năng phụ thuộc edition/engine/Region |
| **SQL Explorer and Audit** | Lịch sử thực thi SQL, account, source IP, tần suất, thời gian | Cần DAS Enterprise Edition/điều kiện hỗ trợ; có tính phí và nhạy cảm dữ liệu |
| **DMS SQL Diagnostics / DAS SQL optimization** | Execution plan, index và rewrite recommendations | Đề xuất **không phải quyết định tự động luôn đúng** |
| **Performance Schema / engine views** | Statements digest, waits, locks theo quyền | Có thể cần bật collector/giới hạn quyền, không phải mọi engine giống nhau |
| **Application metrics/APM** | Endpoint-to-SQL trace, Hikari pool, retries, p95 latency | Cần instrument và sampling để không log secrets |

Theo tài liệu Alibaba Cloud cập nhật **2026**:

- Với **RDS for MySQL**, trang **Autonomy Services → Slow Query Logs** cho phép chọn khoảng thời gian, xem **Slow Log Analysis / Statistics / Details**. **Basic Edition** có thể xem/export slow logs nhưng **không có đầy đủ SQL diagnostics/optimization** trên trang tương ứng.
- Trang **RDS Logs** liệt kê các câu vượt `long_query_time`; một tài liệu quản lý log nêu **mặc định 1 giây trên RDS MySQL**, nhưng **không lấy đó là mặc định của mọi MySQL upstream/Region**. Luôn xem parameter thật.
- RDS MySQL thu thập `mysql.slow_log` qua **logagent định kỳ (khoảng mỗi phút)** và có thể xóa dữ liệu bảng hệ thống sau khi đồng bộ. **Đừng dùng `SELECT * FROM mysql.slow_log` trống để khẳng định không có slow SQL**; kiểm tra Console/DAS hoặc API.
- Một log entry quá dài có thể bị **cắt ở khoảng 16 KiB** trong view phân tích; lấy SQL source chính xác từ application/code nếu cần.
- **SQL Explorer and Audit** ghi cả statements không vượt threshold, phục vụ xác định **SQL chạy nhiều lần** và phân tích lịch sử; cần DAS Enterprise Edition khi tính năng áp dụng, quyền RAM và **chi phí lưu log**. Nội dung có thể chứa SQL literal/PII nên phải kiểm soát retention/export.

**Nguyên tắc quyền và riêng tư:** tài khoản chỉ đọc diagnostics nên có RAM permission phù hợp, không cần `AliyunRDSFullAccess`. Trước khi bật SQL audit/thu thập toàn bộ câu lệnh, kiểm tra chi phí, data residency và việc SQL chứa thông tin cá nhân.

### 3.2. Chọn slow SQL theo ưu tiên

Khi mở trang slow query trong RDS/DAS:

1. Chọn **đúng Instance ID + Region + khoảng thời gian** trùng lúc p95 API tăng.
2. Nhóm theo **SQL template/fingerprint**, không chỉ theo IP hay một SQL literal.
3. Xếp theo **total execution time**, execution count, avg/p95 latency, rows examined và ảnh hưởng chức năng.
4. Tách **SELECT** khỏi **UPDATE/DELETE/INSERT** và transaction; SQL DML chậm do lock khác SQL SELECT quét lớn.
5. Lấy một query sample có **binding values/tenant/data distribution đại diện**; cùng template nhưng tenant nhỏ/lớn có plan khác.
6. Kiểm tra metrics tại cùng thời điểm: CPU/IOPS/connections/lock waits; đừng quy mọi triệu chứng vào optimizer.
7. Lập baseline để so sánh sau khi thay SQL/index.

**Một query trung bình 20 ms nhưng chạy 10.000 lần/giây** có thể là nút thắt lớn hơn một báo cáo chạy 2 giây một lần mỗi giờ. Cũng không được bỏ qua một query chậm hiếm gặp nếu nó nằm trên đường thanh toán, đăng ký hoặc kỳ thi trực tuyến.

### 3.3. Slow query log không phải tổng quan mọi truy vấn

Mô hình ví dụ:

~~~text
Cấu hình slow query threshold: 1.0 s

SQL A: 0.95 s × 1,000 calls → KHÔNG hiện ở slow log theo threshold này
SQL B: 1.50 s × 3 calls → Có thể xuất hiện 3 entries
SQL C: 0.010 s × 100,000 calls → KHÔNG hiện nhưng tốn 1,000 s cộng dồn

Cần xem thêm SQL Explorer/APM/statement digest/QPS để thấy A và C.
~~~

Giảm threshold có thể tăng lượng log, tài nguyên thu thập và chi phí phân tích; đừng đặt `long_query_time=0` trên production chỉ để "bắt hết". Nếu cần điều tra sâu, nên bật ngắn hạn trên môi trường kiểm soát hoặc dùng SQL Explorer/Audit phù hợp và bảo vệ dữ liệu nhạy cảm.

### 3.4. DAS Automatic SQL Optimization và Query Governance

**Database Autonomy Service (DAS)** có **automatic SQL optimization**, **query governance** và **automatic throttling** ở những edition/Region được hỗ trợ. Theo tài liệu **10/2026**, DAS có thể đề xuất hoặc tạo index bằng online DDL của engine.

Tuy nhiên:

- **Không phải MySQL 8.4/8.0/5.7 ở mọi edition/Region** đều hỗ trợ tất cả tính năng.
- Một số trang RDS mô tả matrix version/edition hẹp hơn tài liệu tổng DAS; kiểm tra **Console cho instance thực**.
- **Tự động tạo index có thể làm tổng workload chậm hơn**, tăng disk, write amplification và thay optimizer plan của SQL khác.
- Auto SQL optimization yêu cầu dịch vụ/phiên bản DAS thích hợp và có thể phát sinh **chi phí O&M riêng**.
- **Query governance** có thể phân loại slow SQL theo template theo chu kỳ ngày, không phải luôn real-time.

Chỉ bật auto-apply ở môi trường được phê duyệt khi đã có change-control, baseline, rollback và monitoring; ở production nhạy cảm nên ưu tiên **chế độ xem đề xuất và DBA review**.

## 4. Quy trình chẩn đoán có bằng chứng, tránh tối ưu ngẫu nhiên

### 4.1. Workflow chuẩn

~~~mermaid
flowchart TB
  S["SLO hoặc cảnh báo slow SQL"] --> T["Chọn time window + SQL template + sample input"]
  T --> B["Baseline: latency, count, rows examined, CPU/IOPS/locks"]
  B --> H{"Triệu chứng chính?"}
  H -->|"Scan/sort lớn"| E["EXPLAIN và kiểm tra index/statistics"]
  H -->|"Lock waits"| L["Transaction timeline, blocker, deadlock"]
  H -->|"I/O/CPU capacity"| R["Query mix, buffer pool, storage/instance class"]
  H -->|"Pool wait"| C["Pool size, leak, max connections"]
  E --> FIX["Giả thuyết: index hoặc rewrite một thay đổi"]
  FIX --> STAGE["PoC trên dữ liệu gần thực"]
  STAGE --> REL["Canary/Online DDL theo điều kiện"]
  REL --> CMP{"p95 + CPU + IOPS + writes cải thiện?"}
  CMP -->|"Có"| DONE["Ghi plan và tài liệu, mở rollout"]
  CMP -->|"Không"| REV["Rollback/đổi hướng điều tra"]
  L --> STAGE
  R --> STAGE
  C --> STAGE
~~~

Một tối ưu tốt có **giả thuyết cụ thể**: "Truy vấn `WHERE tenant_id=? AND status=? ORDER BY created_at DESC LIMIT 20` đang đọc nhiều rows, nên index `(tenant_id, status, created_at DESC, id DESC)` có thể giảm scan và sort". Sau đó mới thực nghiệm.

### 4.2. Bộ số liệu baseline cần lưu

| Thuộc tính | Trước thay đổi | Sau thay đổi |
| --- | --- | --- |
| SQL fingerprint và params | Query/tenant test | Phải giống hoặc tương đương |
| Số hàng trong bảng | `COUNT(*)` trên data snapshot/stats | Cùng dataset hoặc có ghi khác biệt |
| Query plan | `EXPLAIN`, used index, estimated rows | So kế hoạch và chi phí |
| Actual rows/time | `EXPLAIN ANALYZE` hoặc APM/metrics an toàn | So thực thi thật |
| Avg / p95 / p99 latency | Ghi từ APM/DAS/load test | Ghi lại sau warm-up |
| Rows examined / rows sent | Slow log/SQL Explorer nếu có | Mục tiêu giảm read amplification |
| CPU, IOPS, disk latency | RDS Monitoring | Không làm bottleneck nơi khác |
| Writes TPS / commit latency | RDS metrics | Tránh index làm chậm ghi quá mức |
| Lock waits, deadlocks | DAS/engine views | Tránh DDL làm nghẽn giao dịch |
| Index storage tăng | Metadata/instance capacity | Xác nhận chi phí storage |
| Impact API | Error rate/timeout/p95 | Thực sự đáp ứng SLO |

**Đừng lấy một lần chạy trên cache ấm để so với lần trước cold cache.** Nên lặp nhiều lần trên dataset và mức tải tương đương; ghi percentiles và biến động.

## 5. Đọc execution plan của MySQL: bảng truyền thống, TREE và JSON

### 5.1. `EXPLAIN` trả kế hoạch ước tính, không chạy dữ liệu SELECT

Ví dụ:

~~~sql
EXPLAIN
SELECT id, created_at
FROM lab_orders
WHERE tenant_id = 42 AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Trong **MySQL 8.0/8.4**, có những dạng hiển thị:

~~~sql
EXPLAIN FORMAT=TRADITIONAL
SELECT id, created_at
FROM lab_orders
WHERE tenant_id = 42 AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;

EXPLAIN FORMAT=JSON
SELECT id, created_at
FROM lab_orders
WHERE tenant_id = 42 AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;

EXPLAIN FORMAT=TREE
SELECT id, created_at
FROM lab_orders
WHERE tenant_id = 42 AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Các format và chi tiết fields phụ thuộc **major/minor MySQL/AliSQL kernel**. `EXPLAIN` thông thường chủ yếu mô tả **kế hoạch dự tính** của optimizer; **`EXPLAIN ANALYZE` chạy truy vấn và đo thực tế**, không được xem là cùng thao tác.

### 5.2. Những cột quan trọng trong EXPLAIN truyền thống

| Cột | Đọc như thế nào | Cảnh báo cần đối chiếu |
| --- | --- | --- |
| `id` | Query block/độ sâu tương đối | Subquery/materialization làm plan phức tạp |
| `select_type` | SIMPLE, PRIMARY, SUBQUERY, DERIVED... | Derived table lớn/không được push predicate |
| `table` | Bảng hoặc derived table đang được xử lý | Xác định node gây đọc lớn |
| `type` | Cách truy cập rows | `ALL` là full table scan; `range`/`ref`/`eq_ref` thường hẹp hơn |
| `possible_keys` | Index có thể chọn | Có index nhưng không chọn chưa chắc lỗi |
| `key` | Index **thực tế optimizer chọn** | `NULL` có thể do table scan hoặc optimizer thấy index không đáng dùng |
| `key_len` | Độ dài prefix key dự kiến dùng | Không phải số byte thực SQL gửi/trả |
| `ref` | Cột/hằng dùng để lookup bằng index | Xem điều kiện JOIN equality |
| `rows` | Số rows **ước tính** đọc tại node | Không phải rows examined đo thực |
| `filtered` | Tỷ lệ % rows dự kiến qua filter | Ước lượng, có thể sai |
| `Extra` | Các dấu hiệu như Using where/index/filesort/temporary | Đọc trong ngữ cảnh plan tổng thể |

**`type=ALL` không tự động là lỗi.** Với bảng rất nhỏ hoặc query cần đọc gần hết bảng, full scan có thể nhanh hơn random index access. Ngược lại `type=index` có thể là **full index scan**, không có nghĩa đã lọc hiệu quả. Nhìn **rows thực tế và tỷ lệ rows returned**.

### 5.3. `Extra` và cách tránh suy diễn

| Extra | Ý nghĩa phổ biến | Nhận định đúng |
| --- | --- | --- |
| `Using where` | Có điều kiện lọc rows | Không tự nói rằng index đang được dùng |
| `Using index` | Query có thể lấy các cột từ một index, **covering access** theo plan | Không đồng nghĩa mọi predicate đều dùng index seek |
| `Using index condition` | Index Condition Pushdown (ICP), lọc ở index trước khi đọc row | Có thể vẫn cần đọc full row |
| `Using filesort` | Cần bước sort ngoài thứ tự index hiện tại | Không nhất thiết dùng file vật lý trên disk; phải xem rows/sort size |
| `Using temporary` | Dùng bảng tạm trong bước xử lý | Không luôn gây vấn đề, nhưng nên xem kích thước/IO |
| `Backward index scan` | Duyệt index ngược chiều | Có thể hữu ích cho ORDER BY DESC |
| `Using join buffer` | Join có thể cần buffer/hash/BKA theo engine/version | Kiểm tra join predicate/index và tổng rows |

**`key_len` lớn không mặc định "tốt hơn"**; độ dài chỉ giúp hiểu phần index có thể được dùng trong truy cập. Thứ tự các điều kiện, kiểu dữ liệu, collation, NULL và cost estimator mới quyết định hiệu quả.

### 5.4. `EXPLAIN ANALYZE` thực thi câu SQL

Với MySQL 8.0.18+ và MySQL 8.4, `EXPLAIN ANALYZE` tạo TREE plan có **actual timing, rows, loops** cho iterator:

~~~sql
-- CHỈ chạy SELECT giới hạn trên database lab.
EXPLAIN ANALYZE
SELECT id, created_at
FROM lab_orders
WHERE tenant_id = 42 AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Một đoạn minh họa dạng TREE (**số liệu giả định, không phải kết quả đã đo**):

~~~text
-> Limit: 20 row(s)  (cost=... rows=20)
   (actual time=0.05..0.08 rows=20 loops=1)
   -> Index lookup on lab_orders using idx_tenant_status_created_id
      (tenant_id=42, status='PAID')
      (cost=... rows=400)
      (actual time=0.04..0.07 rows=20 loops=1)
~~~

| Trường TREE | Ý nghĩa |
| --- | --- |
| `cost=...` | Ước tính cost model của optimizer, **không phải mili-giây** |
| `rows=N` trong phần estimate | Số hàng optimizer dự đoán cho iterator |
| `actual time=a..b` | Thời gian thực đo theo iterator, thường ms; khi có loops là trung bình theo loop |
| `rows=N loops=M` phần actual | Số rows mỗi lần chạy iterator và số lần lặp |
| Iterator ở node cha/con | Biểu thị luồng thực thi, join, scan, filter, sort, limit |

**Cẩn thận:** `EXPLAIN ANALYZE` **thực sự chạy query**, có thể tiêu tốn CPU/IO, giữ lock hoặc gây side effects với DML tùy engine/version. **Trong lab bài này chỉ chạy với SELECT an toàn, có LIMIT và trên dữ liệu test**. Trên production phải kiểm tra version, quyền, query cost và maintenance window trước; đừng dùng với UPDATE/DELETE để "xem thử" mà không biết tác dụng phụ.

### 5.5. Estimated rows vs actual rows

Giả sử optimizer ước lượng 5.000 rows nhưng thực tế 500.000 rows. Đó là dấu hiệu:

- Thống kê bảng/index stale hoặc sample không đại diện.
- Dữ liệu tenant phân bố lệch (một tenant có 70% records).
- Hai cột có tương quan, optimizer giả định phân phối độc lập.
- Filter dùng function/implicit conversion khiến estimator thiếu thông tin.
- Query plan bị buộc bởi hint/parameter không phù hợp.

Với MySQL, sau khi **xác nhận DB load và quyền**, có thể cân nhắc:

~~~sql
-- Thực hiện trên database lab hoặc theo change window được phê duyệt.
ANALYZE TABLE lab_orders;

-- Sau đó kiểm tra EXPLAIN lại để xem optimizer chọn khác không.
EXPLAIN SELECT id
FROM lab_orders
WHERE tenant_id = 42 AND status = 'PAID';
~~~

`ANALYZE TABLE` cập nhật statistics và có chi phí/metadata locks tùy version/storage; không chạy hàng loạt trên production khi chưa đánh giá. Nếu vẫn sai estimate, cần xem histogram/statistics và thiết kế schema/SQL, không dùng hint để ép index ngay.

## 6. Chỉ mục B-tree trên MySQL InnoDB: lợi ích và chi phí

### 6.1. Primary key, secondary index và covering index

Trong **InnoDB**, dữ liệu hàng thường được tổ chức theo **clustered primary key**. Một **secondary index** chứa các khóa phụ và thông tin dẫn về hàng theo primary key. Việc lookup đúng index có thể giảm số page đọc, nhưng query vẫn có thể cần đọc thêm các hàng đầy đủ.

~~~mermaid
flowchart LR
  QUERY["WHERE tenant_id=42"] --> SEC["Secondary B-tree index"]
  SEC --> LEAF["Leaf: tenant_id, status, created_at, PK"]
  LEAF --> FULL{"Index đã chứa đủ cột SELECT?"}
  FULL -->|"Có"| COVER["Covering access, tránh thêm lookup"]
  FULL -->|"Không"| PK["Tìm clustered PRIMARY KEY"]
  PK --> ROW["Đọc hàng đầy đủ"]
~~~

| Loại index | Vai trò | Chi phí/giới hạn |
| --- | --- | --- |
| **Primary key** | Định danh duy nhất và tổ chức clustered data | PK dài làm secondary indexes nặng hơn |
| **Unique index** | Bảo toàn tính duy nhất, hỗ trợ lookup | Update/insert phải duy trì ràng buộc |
| **Single-column index** | Tìm kiếm theo một cột | Có thể không phục vụ lọc nhiều cột + sort |
| **Composite index** | Kết hợp nhiều cột theo thứ tự | Thứ tự leading columns rất quan trọng |
| **Covering index** | Lấy đủ projection từ index, tránh đọc row | Tăng kích thước index nếu thêm nhiều cột |
| **Functional/generated index** | Tối ưu expression khi version hỗ trợ | Syntax và chi phí update khác |
| **Full-text/spatial index** | Tìm kiếm văn bản hoặc dữ liệu không gian | Không thay thế B-tree cho mọi query |

**Index không tự làm mọi SQL nhanh hơn.** Mỗi `INSERT/DELETE` phải cập nhật các indexes liên quan; `UPDATE` thay cột được index cũng tạo thêm I/O. Index chiếm disk, memory, backup, thời gian DDL và đôi khi tăng replication lag.

### 6.2. Selectivity, cardinality và thứ tự cột

Giả sử bảng `lab_orders` có một triệu hàng:

- `status` chỉ có `NEW`, `PAID`, `CANCELLED`.
- `tenant_id` có hàng trăm tenants, phân phối không đều.
- `created_at` thay đổi liên tục.

Một index riêng `(status)` có thể không ích lợi nếu `PAID` chiếm đa số dữ liệu. Index `(tenant_id, status, created_at DESC)` lại phù hợp khi ứng dụng **luôn lọc theo tenant + status và lấy đơn gần nhất**.

Tuy nhiên **"cột có selectivity cao nhất luôn đứng trước" không phải quy tắc phổ quát**. Với nhiều điều kiện equality, lựa chọn thứ tự còn phụ thuộc những query tái sử dụng leading prefix, range/order và phân phối dữ liệu. **Xem plan thực** để quyết định.

### 6.3. Leftmost prefix rule và ngoại lệ

Composite B-tree index:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON lab_orders (tenant_id, status, created_at DESC);
~~~

| Query pattern | Có thể dùng index làm seek tốt? | Vì sao |
| --- | --- | --- |
| `WHERE tenant_id=42` | Có | Leading column |
| `WHERE tenant_id=42 AND status='PAID'` | Có | Hai leading columns |
| `WHERE tenant_id=42 AND status='PAID' AND created_at>=...` | Có | Equality + range |
| `WHERE status='PAID'` | Thường không tối ưu | Thiếu leading tenant |
| `WHERE created_at>=...` | Thường không tối ưu | Thiếu hai leading columns |
| `WHERE tenant_id=42 AND created_at>=...` | Chỉ tận dụng một phần | Thiếu status nên không thể tìm một khoảng liên tục theo created_at |
| `ORDER BY created_at DESC` trên mọi tenant | Thường không dùng thứ tự toàn cục mong muốn | Có hai cột nằm trước |

Optimizer MySQL có thể dùng **skip scan, index merge hoặc full index scan** ngay khi thiếu leading equality; vì vậy không nói tuyệt đối là index "không bao giờ được dùng". **Hiệu quả** của nó vẫn phải dựa trên rows examined, actual time và cost. Cơ chế skip scan cũng khác theo version và engine.

### 6.4. Range conditions và thứ tự index

Với index `(tenant_id, created_at, status)`:

~~~sql
SELECT id, created_at
FROM lab_orders
WHERE tenant_id=42 AND created_at >= '2026-10-01'
  AND status='PAID'
ORDER BY created_at DESC
LIMIT 20;
~~~

`tenant_id` là equality, `created_at` là range; `status` phía sau có thể được lọc bằng Index Condition Pushdown nhưng thường **không thu hẹp khoảng seek** như equality `status` đứng trước range. Nếu gần như mọi query đều lọc status, index `(tenant_id,status,created_at DESC)` là ứng viên hợp lý. Nếu có nhiều query không lọc status thì phải xem lại.

### 6.5. Covering index, `SELECT *` và read amplification

~~~sql
CREATE INDEX idx_tenant_status_created_id
ON lab_orders (tenant_id, status, created_at DESC, id DESC);

-- Có thể lấy cột SELECT chỉ từ index nếu plan hỗ trợ covering.
SELECT id, created_at
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Trong InnoDB, secondary index đã chứa primary-key columns theo cơ chế lưu trữ; ví dụ thêm `id DESC` để biểu diễn thứ tự phân trang rõ ràng. Với query chỉ lấy `id, created_at`, covering access có thể tránh đọc full rows. Nếu `SELECT *`, engine có thể phải truy vấn nhiều rows thêm để lấy `amount, note, payload`.

**Không thêm tất cả columns vào một index chỉ để "cover" mọi projection**: index rộng gây overhead lớn. Mục tiêu là tối ưu **hot queries**, còn full-row read hiếm có thể để riêng.

## 7. Composite index theo WHERE, ORDER BY, LIMIT và consistency

### 7.1. Từ SQL nghiệp vụ đến access path

Ví dụ "20 đơn PAID mới nhất của tenant 42":

~~~sql
SELECT id, created_at, amount
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Một **ứng viên** phù hợp:

~~~sql
CREATE INDEX idx_tenant_status_created_id
ON lab_orders (tenant_id, status, created_at DESC, id DESC);
~~~

- `tenant_id=42`: thu hẹp tập tenant.
- `status='PAID'`: thu hẹp tiếp trong tenant.
- `created_at DESC, id DESC`: hỗ trợ lấy mới nhất và thứ tự tất định khi timestamp trùng.
- `LIMIT 20`: có thể dừng ngay khi có 20 rows phù hợp.
- `amount`: nếu không có trong index, có thể cần đọc row nhưng chỉ với tập kết quả nhỏ.

**Không khẳng định index này tối ưu tất cả query.** Những query tìm theo `id` đã có PK, còn báo cáo lọc theo ngày cho **mọi tenant** có access pattern khác. Hãy đo workload tổng.

### 7.2. Khi nào ORDER BY dùng được index?

Thứ tự index có thể giúp bỏ sort nếu tương thích **equality prefix + ORDER BY**. Trái lại, optimizer vẫn cần sort khi:

- `ORDER BY` dùng expression, ví dụ `DATE(created_at)`.
- Các cột order khác direction hoặc không khớp index.
- `WHERE` dùng range/`IN` trên leading key khiến thứ tự tổng hợp khó đảm bảo.
- Join/derived-table thay đổi order, hoặc optimizer chọn access path khác.
- Số hàng cần sort ít khiến filesort thực tế rẻ hơn index khác.

**`Using filesort` không nhất thiết là file vật lý trên đĩa**, cũng không tự chứng minh query chậm. Đo actual rows/time, memory/temp và I/O trước khi ưu tiên sửa.

### 7.3. Read-after-write và read replicas

Nếu chuyển SELECT sang **RDS read-only replica** để giảm tải primary, **replica lag** có thể khiến người vừa mua khóa học không thấy đơn. Đây là vấn đề **read-after-write consistency**, không giải quyết bằng cách thêm index. Đưa các truy vấn yêu cầu dữ liệu mới nhất về primary hoặc dùng cơ chế consistency phù hợp kiến trúc.

Khi dữ liệu thay đổi liên tục, offset pagination còn dễ lặp/bỏ sót bản ghi giữa các trang. Cần chọn sort keys bất biến hoặc giải pháp snapshot/cursor tương ứng.

## 8. Viết lại SQL để tận dụng index hiệu quả

### 8.1. Tránh bọc hàm quanh cột indexed

~~~sql
-- Không dễ dùng B-tree range seek trên created_at:
SELECT COUNT(*) FROM lab_orders
WHERE DATE(created_at) = '2026-10-01';

-- Thường dễ sargable hơn với half-open range:
SELECT COUNT(*) FROM lab_orders
WHERE created_at >= '2026-10-01 00:00:00'
  AND created_at <  '2026-10-02 00:00:00';
~~~

**Lưu ý timezone:** ứng dụng có thể lưu UTC nhưng người dùng lọc theo ngày địa phương. Phải chuyển ranh giới ngày cho đúng timezone/kiểu dữ liệu, không đơn giản thay `DATE()` mà bỏ qua thời gian.

### 8.2. Prefix LIKE so với leading wildcard

~~~sql
-- B-tree có thể tận dụng prefix range (tùy collation và optimizer).
SELECT * FROM learners WHERE email LIKE 'student%';

-- B-tree thông thường không seek hiệu quả theo leading wildcard.
SELECT * FROM learners WHERE email LIKE '%@example.com';
~~~

Với tìm kiếm substring thực, cân nhắc full-text/inverted search, generated normalized column hoặc dịch vụ search chuyên dụng. Không thêm B-tree rồi kỳ vọng `LIKE '%abc%'` biến thành fast seek.

### 8.3. Tránh implicit conversion không chủ đích

~~~sql
-- Nên binding JDBC tham số kiểu BIGINT tương ứng cột id.
SELECT * FROM lab_orders WHERE id = 42;

-- Literal string có thể vẫn được MySQL cast, nhưng đừng dựa vào điều đó.
SELECT * FROM lab_orders WHERE id = '42';
~~~

MySQL **có thể** chuyển `'42'` sang số và vẫn dùng PK. Vấn đề thường rõ hơn khi so sánh **VARCHAR column** với **number parameter**, function trên cột, khác charset/collation hoặc SQL driver dùng type sai, làm plan khó tối ưu hay kết quả sai. Dùng prepared statements và driver type đúng schema.

### 8.4. OR/UNION không tự tương đương

~~~sql
SELECT id FROM lab_orders
WHERE tenant_id = 42 OR status='CANCELLED';
~~~

Optimizer có thể dùng index merge hoặc full scan. Không đổi sang `UNION ALL` nếu cùng hàng thỏa cả hai điều kiện: nó sẽ xuất hiện **hai lần**. Dùng `UNION` để deduplicate hoặc điều kiện loại trùng có kiểm chứng và so plan.

### 8.5. COALESCE và NULL semantics

~~~sql
-- Có thể cản trở B-tree seek thông thường trên status.
SELECT id FROM lab_orders
WHERE COALESCE(status, 'NEW') = 'PAID';

-- Tương đương nếu chỉ tìm PAID vì NULL trở thành NEW:
SELECT id FROM lab_orders WHERE status='PAID';
~~~

Không tự rewrite mọi `COALESCE` mà bỏ qua NULL semantics: với giá trị filter khác, hai biểu thức không còn tương đương.

### 8.6. Chỉ lấy cột/hàng cần dùng

~~~sql
SELECT id, created_at, amount
FROM lab_orders
WHERE tenant_id=42
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

`SELECT *` kéo các cột lớn không cần cho UI, tăng network, memory và serialization. Tương tự, không nên load toàn bộ table lên JVM rồi `stream().filter(...)`: đẩy lọc/pagination xuống SQL khi ngữ nghĩa và index phù hợp.

## 9. JOIN, aggregation, N+1 và phân trang sâu

### 9.1. Index ở hai phía JOIN phải phản ánh access path

Giả sử ứng dụng có bảng order items:

~~~sql
-- Tạo sau khi lab_orders đã tồn tại; chỉ dùng database lab.
CREATE TABLE lab_order_items (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INT NOT NULL,
    CONSTRAINT fk_lab_items_order
      FOREIGN KEY (order_id) REFERENCES lab_orders(id),
    INDEX idx_lab_items_order_id (order_id)
) ENGINE=InnoDB;
~~~

Query sau **không nhất thiết trả đúng 20 đơn hàng**:

~~~sql
SELECT o.id, o.created_at, i.product_id, i.quantity
FROM lab_orders AS o
JOIN lab_order_items AS i ON i.order_id=o.id
WHERE o.tenant_id=42 AND o.status='PAID'
ORDER BY o.created_at DESC, o.id DESC
LIMIT 20;
~~~

Nếu mỗi order có 10 items, 20 joined rows có thể chỉ tương ứng 2 orders. Để lấy **20 orders rồi mới tìm items**, tách thành hai giai đoạn:

~~~sql
WITH latest_orders AS (
  SELECT id, created_at
  FROM lab_orders
  WHERE tenant_id=42 AND status='PAID'
  ORDER BY created_at DESC, id DESC
  LIMIT 20
)
SELECT o.id, o.created_at, i.product_id, i.quantity
FROM latest_orders AS o
JOIN lab_order_items AS i ON i.order_id=o.id
ORDER BY o.created_at DESC, o.id DESC;
~~~

Khi cần hiển thị cả đơn hàng **không có items**, dùng `LEFT JOIN` thay `JOIN`, nhưng vẫn lưu ý cardinality. Có index `lab_order_items(order_id)` để tránh scan toàn bảng items cho từng order. Với MySQL, CTE có thể materialize hoặc merge tùy version và plan; cần `EXPLAIN` để xác nhận.

### 9.2. N+1 khi dùng Hibernate/JPA

Ví dụ không tối ưu:

~~~text
1 query: SELECT ... FROM orders WHERE tenant_id=42 LIMIT 20
20 queries: SELECT ... FROM order_items WHERE order_id=?
=> 21 SQL round trips, chưa tính các lookup khác.
~~~

Index `order_items(order_id)` giúp từng lookup, nhưng **không loại bỏ 20 round trips**. Cách sửa tùy use case:

- DTO projection lấy đúng fields cần.
- Batch fetching hoặc entity graph được kiểm soát.
- Hai query: lấy 20 order IDs, sau đó lấy items với `WHERE order_id IN (...)`.
- Sử dụng fetch join chỉ khi pagination và collection semantics đã được kiểm chứng; Hibernate có thể chuyển pagination collection fetch join sang **in-memory pagination** hoặc phát cảnh báo.

**Chẩn đoán N+1** bằng số SQL statements/request trong application tracing hoặc SQL Explorer; đừng chỉ đo một câu SQL riêng lẻ rồi kết luận API đã tối ưu.

### 9.3. OFFSET pagination và keyset pagination

Offset sâu:

~~~sql
SELECT id, created_at
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 50000;
~~~

Ngay cả khi có index đúng thứ tự, engine thường phải **đi qua rất nhiều entries** rồi bỏ đi 50.000 records đầu. Với màn hình cuộn vô tận, nên cân nhắc **keyset/cursor pagination**:

~~~sql
-- Các dấu ? được JDBC truyền bằng PreparedStatement.
-- Cursor gồm created_at và id của record cuối trang trước.
SELECT id, created_at
FROM lab_orders
WHERE tenant_id=?
  AND status='PAID'
  AND (
       created_at < ?
       OR (created_at = ? AND id < ?)
  )
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Điều kiện cần:

- Sort keys **ổn định và tạo được thứ tự duy nhất**. `created_at` có thể trùng, nên thêm `id`.
- Cursor mang đủ keys, timezone và kiểu dữ liệu chính xác.
- Cân nhắc khi bản ghi bị thêm/xóa giữa các requests; cursor tránh phần lớn rủi ro offset nhưng không thay snapshot isolation khi yêu cầu tính nhất quán snapshot.
- `OR` trong keyset predicate và row-constructor comparison có thể có access path khác nhau giữa version; đo `EXPLAIN` thay vì mặc định tối ưu.
- Với tính năng "nhảy tới trang 2.500", offset, search index hoặc precomputed anchors có thể cần giải pháp riêng.

### 9.4. Aggregation có access pattern khác OLTP

~~~sql
SELECT tenant_id, status, COUNT(*) AS total
FROM lab_orders
WHERE created_at >= '2026-10-01'
GROUP BY tenant_id, status;
~~~

Index `(tenant_id,status,created_at)` không nhất thiết phù hợp khi báo cáo quét **mọi tenant** và chỉ filter theo ngày. Một index bắt đầu bằng `created_at`, partition pruning, summary table hoặc một **reporting replica/analytics engine** có thể phù hợp hơn.

Nếu cập nhật bảng summary theo event, phải xử lý **duplicate event/idempotency** để không cộng doanh thu hai lần. Read replica có thể trễ; đừng dùng dữ liệu báo cáo lag để xác nhận thanh toán vừa hoàn tất.

## 10. Triển khai thay đổi index trên RDS an toàn

### 10.1. Online DDL không đồng nghĩa zero impact

Tạo index trên bảng lớn có thể tiêu tốn CPU, I/O, disk temp, redo/replication, memory và thời gian. Ngay cả khi dùng **online DDL**, vẫn có thể có **metadata locks** ở đầu/cuối và ảnh hưởng latency của các giao dịch đang chạy.

Trước khi thay:

1. Xác nhận engine/version/edition/storage đúng với cú pháp Online DDL định dùng.
2. Ước lượng kích thước bảng/index mới, free storage, IOPS và write rate.
3. Kiểm tra transaction dài, đang chạy `ALTER TABLE` nào, lịch backup/PITR và maintenance window.
4. Ghi baseline latency, QPS/TPS, CPU/IOPS, replica lag, lock waits.
5. Chạy PoC trên snapshot/staging có **phân phối dữ liệu gần production**.
6. Chuẩn bị khả năng rollback SQL/app/index và các rủi ro cho unique/FK constraints.
7. Được DBA/owner phê duyệt, thực hiện một thay đổi có thể quan sát được.

### 10.2. Ví dụ DDL MySQL

~~~sql
-- Chạy trong DB lab hoặc maintenance window có phê duyệt.
ALTER TABLE lab_orders
  ADD INDEX idx_tenant_status_created_id
    (tenant_id, status, created_at DESC, id DESC),
  ALGORITHM=INPLACE,
  LOCK=NONE;
~~~

**`ALGORITHM=INPLACE, LOCK=NONE` chỉ là yêu cầu thử**: nếu version/engine/operation không hỗ trợ, MySQL có thể báo lỗi. Không tự động fallback sang copy/rebuild có lock dài trên production. Đối với bảng lab nhỏ, có thể dùng `CREATE INDEX` bình thường.

**`LOCK=NONE` vẫn có thể phải chờ metadata locks** và chịu ảnh hưởng workload. Giám sát progress và thời gian chờ, tránh DDL kẹt hàng giờ làm các câu SQL phía sau cùng chờ.

### 10.3. Đề xuất DAS cũng cần DBA review

**DAS automatic SQL optimization** có thể đề xuất hoặc tạo index bằng cơ chế online DDL trong các engine/edition/Region hỗ trợ. Theo tài liệu cập nhật 2026, có **giới hạn riêng và phí dịch vụ DAS O&M**. Không tự động bật tối ưu production nhạy cảm nếu chưa có:

- Approval cho schema change.
- Kiểm thử **read + write + report workload**, không chỉ một slow SELECT.
- Disk headroom, timeout và giới hạn concurrency.
- Monitoring đủ để phát hiện index làm tăng write latency.
- Kế hoạch rollback và record tên index/SQL/version đã áp dụng.

**Không lấy nhãn "automatic" làm bằng chứng an toàn hoặc tối ưu tuyệt đối.** Một index có thể làm query A nhanh nhưng ảnh hưởng plan của query B.

### 10.4. Rollback khi index không cải thiện

1. Xác minh query plan thật và kết quả business của SQL mới.
2. Nếu sửa code, có thể rollback ứng dụng có kiểm soát; phải xem schema tương thích ngược.
3. Nếu index mới gây regressions, đánh giá drop index và tác động metadata lock/replication; không drop trong giờ cao điểm một cách bốc đồng.
4. Nếu optimizer estimate sai, cân nhắc cập nhật statistics theo quy trình, không ép index hints vô thời hạn.
5. Theo dõi sau rollback để chắc chắn API p95, write latency và locks về baseline.
6. Ghi postmortem và điều chỉnh index-review checklist.

**Không DROP một index chỉ vì một query không dùng nó.** Nó có thể được dùng bởi query khác, uniqueness, FK hoặc kế hoạch của optimizer trong tình huống dữ liệu khác.

### 10.5. Chi phí tổng của một index

| Mặt lợi | Mặt hại cần cân đo |
| --- | --- |
| Giảm full scans, sort và rows examined | Duy trì B-tree khi ghi |
| Giảm CPU/IO cho hot SELECT | Tăng storage, backup, buffer pool pressure |
| Hạ p95/p99 query/API latency | Tăng DDL duration, có thể replication lag |
| Giảm nhu cầu scale up instance | Cần review/canary/rollback khi thay schema |

Khi một hệ thống có 80% SELECT, index phù hợp thường đáng giá; nhưng **20% writes quan trọng có SLA riêng** nên vẫn phải kiểm tra. Chi phí tối ưu là **tổng chi phí toàn workload**, không chỉ số ms của một câu SELECT.

## 11. Thực hành RDS MySQL: đo truy vấn trước và sau khi thêm index

### 11.1. Mục tiêu và điều kiện an toàn

**Mục tiêu:** tạo bảng đơn hàng lab, phát sinh dữ liệu giả, đo một SQL list/query trước và sau một **composite index**, quan sát `EXPLAIN` và `EXPLAIN ANALYZE`, rồi dọn resources.

| Thành phần | Giá trị minh họa |
| --- | --- |
| Cloud | Alibaba Cloud RDS for MySQL 8.0/8.4 có SQL access |
| Environment | **DB lab riêng**, không dùng production hoặc dữ liệu người dùng thật |
| Region | Chọn gần ECS/ACK lab, ví dụ `ap-southeast-1` nếu SKU có sẵn |
| Table | `lab_orders`; ~100.000 rows giả |
| Query | 20 đơn `PAID` mới nhất của một tenant |
| Baseline | Không có composite index trên tenant/status/time |
| Candidate | `(tenant_id, status, created_at DESC, id DESC)` |
| Metrics | Execution plan, rows examined, actual duration, CPU/IOPS, write impact |
| Cleanup | Chỉ xóa các bảng/index do chính lab tạo, sau khi được cho phép |

**Không thực hiện lab trên bảng production.** Tạo 100.000 rows có thể tốn CPU/IO/disk và phát sinh phí RDS; trên instance lab nhỏ có thể giảm dữ liệu xuống 10.000 rows nhưng plan sẽ khác. **Bảng trống hoặc 100 rows** không đủ để kết luận index có lợi trong quy mô lớn.

Quyền SQL lab cần có thể tạo/xóa table, tạo index, INSERT và SELECT trên database riêng; không cấp quyền sửa system database. Không bật public endpoint/whitelist `0.0.0.0/0` chỉ để chạy các lệnh SQL.

### 11.2. Bước 1 — Tạo schema chỉ trong database lab

Dùng SQL client được phép (DMS hoặc MySQL CLI trên ECS cùng VPC), bảo đảm đã chọn **đúng instance, database và user**. Tham số/charset/engine phù hợp MySQL:

~~~sql
-- CHỈ chạy trong database lab, không phải production.
CREATE DATABASE IF NOT EXISTS slow_sql_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE slow_sql_lab;

CREATE TABLE lab_orders (
  id BIGINT NOT NULL AUTO_INCREMENT,
  tenant_id INT NOT NULL,
  status VARCHAR(16) NOT NULL,
  created_at DATETIME(6) NOT NULL,
  amount DECIMAL(12,2) NOT NULL,
  note VARCHAR(255) NULL,
  PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

SHOW CREATE TABLE lab_orders;
SHOW INDEX FROM lab_orders;
~~~

Nếu bảng `lab_orders` đã tồn tại, **không chạy lại `CREATE TABLE` hoặc `DROP TABLE` khi chưa xác nhận nó thuộc lab**. Tên bảng/DB là ví dụ; tránh trùng resource dùng chung.

### 11.3. Bước 2 — Nạp dữ liệu giả lập có phân phối lặp

Không cần thêm tool bên ngoài: tạo bảng chữ số 0–9 rồi kết hợp năm vị trí số để sinh 100.000 rows. Dữ liệu **không chứa PII**.

~~~sql
-- Temporary table chỉ tồn tại trong session SQL hiện tại.
CREATE TEMPORARY TABLE lab_digits (
  d TINYINT NOT NULL PRIMARY KEY
) ENGINE=MEMORY;

INSERT INTO lab_digits(d)
VALUES (0),(1),(2),(3),(4),(5),(6),(7),(8),(9);

-- 10^5 = 100.000 combinations; mỗi row có seq duy nhất 0..99.999.
INSERT INTO lab_orders(tenant_id, status, created_at, amount, note)
SELECT
  1 + MOD(t.seq, 100) AS tenant_id,
  CASE
    WHEN MOD(t.seq DIV 100, 10) < 7 THEN 'PAID'
    WHEN MOD(t.seq DIV 100, 10) < 9 THEN 'NEW'
    ELSE 'CANCELLED'
  END AS status,
  DATE_ADD('2026-10-01 00:00:00', INTERVAL t.seq SECOND) AS created_at,
  10 + MOD(t.seq, 500) / 10.0 AS amount,
  CONCAT('lab-order-', t.seq) AS note
FROM (
  SELECT a.d + 10*b.d + 100*c.d + 1000*d.d + 10000*e.d AS seq
  FROM lab_digits AS a
  CROSS JOIN lab_digits AS b
  CROSS JOIN lab_digits AS c
  CROSS JOIN lab_digits AS d
  CROSS JOIN lab_digits AS e
) AS t
ORDER BY t.seq;

-- Kiểm tra sample size và phân phối; không chứa dữ liệu thật.
SELECT COUNT(*) AS total_rows FROM lab_orders;
SELECT tenant_id, status, COUNT(*) AS total
FROM lab_orders WHERE tenant_id=42
GROUP BY tenant_id, status;
~~~

**Giải thích phân phối:** có khoảng 100 tenants, mỗi tenant 1.000 records; status luân phiên theo nhóm `seq DIV 100`, tỷ lệ gần **70% PAID / 20% NEW / 10% CANCELLED** cho mỗi tenant. Timestamps tăng từ 01/10/2026 trong khoảng ~28 giờ. Số `tenant_id=42` không dựa vào học viên thật.

Nếu instance lab có cấu hình nhỏ, thay thành bốn cross joins để sinh **10.000 rows**; cần ghi rõ kích thước trong bảng kết quả vì optimizer có thể chọn full scan trên dataset nhỏ. **Không tùy tiện nạp 10 triệu rows** hoặc tái chạy bulk insert mà không kiểm tra budget.

### 11.4. Bước 3 — Đo trước khi có composite index

Chạy SQL trên bảng **chỉ có primary key**:

~~~sql
USE slow_sql_lab;

SELECT COUNT(*) AS total_rows FROM lab_orders;
SHOW INDEX FROM lab_orders;

EXPLAIN
SELECT id, created_at, amount
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;

EXPLAIN FORMAT=TREE
SELECT id, created_at, amount
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;

-- Có thực thi SELECT: CHỈ sử dụng trong database lab.
EXPLAIN ANALYZE
SELECT id, created_at, amount
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

**Dự kiến (không phải kết quả đo):** optimizer có thể chọn `type=ALL` hoặc full table scan và sort, `key=NULL`, `rows` gần kích thước bảng. Tuy nhiên MySQL có nhiều cách tối ưu, nên phải ghi **kết quả thực tế**. Không đưa số “giảm 100 lần” vào biên bản nếu chưa đo.

Ghi bảng:

| Chỉ số | Trước index — điền từ kết quả thực |
| --- | --- |
| `EXPLAIN.type` | ... |
| `EXPLAIN.key` | ... |
| Estimated rows | ... |
| `Extra` / TREE operators | ... |
| Actual rows/loops | ... |
| Actual time (ms) | ... |
| API p95/p99 nếu có | ... |
| RDS CPU / IOPS / connections | ... |

Chạy lại query một vài lần với cùng parameters để quan sát warm-cache variance; nếu có load generator lab, so sánh dưới cùng mức đồng thời.

### 11.5. Bước 4 — Tạo candidate index

~~~sql
-- Lưu ý DDL sửa schema và tốn I/O; chỉ thực hiện trong lab.
CREATE INDEX idx_tenant_status_created_id
ON lab_orders (tenant_id, status, created_at DESC, id DESC);

SHOW INDEX FROM lab_orders;
~~~

Với MySQL 8.0/8.4 trên RDS, **descending index** có thể áp dụng với engine InnoDB theo hỗ trợ. Với MariaDB/MySQL 5.7 hoặc version khác, cách hiểu DESC/index storage có thể khác; kiểm tra syntax và explain trước khi áp dụng.

Nếu bạn đã tạo index từ lần thử trước, **không chạy lại `CREATE INDEX` và nhầm lỗi "duplicate index name" là lỗi tối ưu**; kiểm tra `SHOW INDEX` và dọn lab theo quy trình được phê duyệt.

### 11.6. Bước 5 — Đo lại chính truy vấn

~~~sql
EXPLAIN
SELECT id, created_at, amount
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;

EXPLAIN FORMAT=TREE
SELECT id, created_at, amount
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;

-- Chỉ trong lab:
EXPLAIN ANALYZE
SELECT id, created_at, amount
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

**Kỳ vọng:** `key=idx_tenant_status_created_id` (nếu optimizer chọn), index lookup/range access trên tenant/status, giảm số rows phải đọc, có thể tránh sort lớn. Query chọn thêm `amount` nên có thể phải đọc hàng qua clustered PK, nhưng với `LIMIT 20` số lookup dự kiến nhỏ. Nếu index không được chọn, **đừng ép `FORCE INDEX` ngay**; kiểm tra statistics, distribution, index definition và cost estimates.

Bảng so sánh:

| Metric | Trước | Sau | Nhận xét |
| --- | ---: | ---: | --- |
| Index được chọn | Điền từ EXPLAIN | Điền từ EXPLAIN | Query plan có đổi không? |
| Rows examined/actual rows | Đo | Đo | Giảm scan? |
| `Using filesort` / Sort operator | Có/không | Có/không | Sort có giảm? |
| Actual duration p50/p95 | Đo | Đo | Thử nhiều lần |
| CPU/IOPS | Đo | Đo | Không dịch bottleneck? |
| Write TPS / INSERT latency | Đo | Đo | Index overhead có chấp nhận? |
| Table/index storage | Đo | Đo | Giá ESSD/backup tăng bao nhiêu? |

**Tuyệt đối không điền số giả định thành số đo**. Với 100k rows, query thường chỉ tồn tại vài ms trên máy mạnh; đây là lab để **học plan**, không phải benchmark quy mô production.

### 11.7. Bước 6 — Kiểm tra truy vấn mà index không hỗ trợ tối đa

~~~sql
-- Query theo status, không có tenant_id dẫn đầu.
EXPLAIN SELECT id FROM lab_orders WHERE status='PAID' LIMIT 20;

-- Query toàn tenant theo thời gian, không filter status.
EXPLAIN SELECT id FROM lab_orders
WHERE tenant_id=42
ORDER BY created_at DESC
LIMIT 20;

-- Query với function trên indexed created_at (khó dùng range).
EXPLAIN SELECT COUNT(*) FROM lab_orders
WHERE DATE(created_at)='2026-10-01';

-- Query date range cần access pattern khác.
EXPLAIN SELECT COUNT(*) FROM lab_orders
WHERE created_at >= '2026-10-01'
  AND created_at < '2026-10-02';
~~~

Những query này minh họa rằng **index tốt cho một template có thể không tốt cho mọi template**. Với hàng nhỏ, optimizer có thể vẫn chọn table scan. Không thêm ngay bốn index mới khi chưa có slow log/APM chứng minh chúng đáng được ưu tiên.

### 11.8. Bước 7 — Thử keyset pagination và covering

~~~sql
-- Covering projection: chỉ lấy những cột trong index.
EXPLAIN SELECT id, created_at
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;

-- Non-covering projection: thêm amount.
EXPLAIN SELECT id, created_at, amount
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

So sánh `Extra` hoặc TREE, xác định có lookup hàng đầy đủ hay không. Sau đó lấy cursor từ trang đầu:

~~~sql
-- Ví dụ: thay bằng giá trị created_at/id thực lấy từ row cuối trang 1.
SELECT id, created_at
FROM lab_orders
WHERE tenant_id=42 AND status='PAID'
  AND (
    created_at < '2026-10-02 02:00:00'
    OR (created_at = '2026-10-02 02:00:00' AND id < 50000)
  )
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

**Cursor ví dụ có thể không khớp dữ liệu đã nạp**, nên không nhất thiết trả 20 rows. Lab phải lấy **cursor thực** từ truy vấn đầu tiên; không coi ví dụ literal là một test phân trang hoàn chỉnh.

### 11.9. Bước 8 — Dọn dữ liệu lab

Sau khi lưu kết quả và xác nhận database/table **chỉ do lab này tạo, không dùng chung**, có thể:

~~~sql
-- THAO TÁC XÓA: KHÔNG dùng ngoài DB lab được phê duyệt.
USE slow_sql_lab;
DROP TABLE IF EXISTS lab_order_items;
DROP TABLE IF EXISTS lab_orders;
-- Bảng lab_digits là TEMPORARY và mất khi session đóng.
-- Chỉ DBA/người có quyền mới cân nhắc DROP DATABASE slow_sql_lab
-- nếu chắc chắn database không còn tài nguyên khác.
~~~

**Không thực hiện `DROP DATABASE`** theo thói quen nếu database thuộc tài nguyên chung. RDS instance và DAS SQL Explorer/Audit nếu có bật vẫn có thể phát sinh phí; kiểm tra Billing và tắt/xóa đúng resource lab theo quyền.

## 12. PostgreSQL, SQL Server và MariaDB: nguyên lý giống nhưng công cụ khác

### 12.1. RDS PostgreSQL

PostgreSQL cung cấp nhiều dạng plan:

~~~sql
-- PostgreSQL syntax; không chạy trong MySQL.
EXPLAIN
SELECT id, created_at
FROM orders
WHERE tenant_id=42
ORDER BY created_at DESC
LIMIT 20;

-- ANALYZE thực thi SELECT; dùng trên DB lab an toàn.
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at
FROM orders
WHERE tenant_id=42
ORDER BY created_at DESC
LIMIT 20;
~~~

Các node thường gặp:

| PostgreSQL node | Ý nghĩa |
| --- | --- |
| `Seq Scan` | Quét tuần tự bảng, không nhất thiết sai nếu bảng nhỏ hoặc selectivity thấp |
| `Index Scan` | Lookup theo index, có thể đọc heap |
| `Index Only Scan` | Có thể lấy từ index; vẫn có thể cần heap checks tùy visibility map |
| `Bitmap Index Scan` + `Bitmap Heap Scan` | Gom vị trí rows từ index, đọc heap hiệu quả theo page |
| `Nested Loop` | Join theo từng row, phù hợp khi outer set nhỏ/index tốt |
| `Hash Join` | Dùng hash join, có thể hiệu quả khi join nhiều rows |
| `Sort` / `Aggregate` | Sắp xếp/nhóm, có thể dùng memory/disk spill |

**`EXPLAIN (ANALYZE)` thực thi SQL**, không chỉ giải thích. Với PostgreSQL, ngay cả khi thử DML bên trong `BEGIN; ... ROLLBACK;`, một số side effects ngoài DB/sequence hoặc external calls không nhất thiết được hoàn tác, nên bài này **chỉ hướng dẫn SELECT trên lab**.

PostgreSQL khác MySQL ở nhiều tính năng chỉ mục như **partial indexes, expression indexes, INCLUDE columns, GIN/GiST/BRIN**. B-tree multicolumn thường hiệu quả khi filter leading columns, nhưng PostgreSQL mới có **skip scan** trong điều kiện thích hợp. Không copy khẳng định MySQL về `Using index` hay `type=ref` sang EXPLAIN PostgreSQL.

RDS PostgreSQL có **DAS Slow Query Logs**, SQL Explorer and Audit và có thể có automatic SQL optimization tùy **High-availability Edition, DAS Enterprise và Region**. Khi bật audit/pg_stat_statements hoặc thay `log_min_duration_statement`, kiểm tra quyền, overhead, retention, billing.

### 12.2. RDS SQL Server

Trong **SQL Server**, sử dụng:

- **Estimated Execution Plan** (SHOWPLAN) để xem operator tree mà không thực thi statement theo chế độ tương ứng.
- **Actual Execution Plan** và `SET STATISTICS IO/TIME` để thấy số đọc/truy cập/thời gian khi SQL thật chạy.
- **Query Store** để nhìn plan history/regressions khi feature/edition/permissions hỗ trợ.
- **Missing-index hints** chỉ là đầu vào review; không phải index duy nhất nên tạo.

Ví dụ T-SQL đọc kế hoạch **ước tính** trong một batch riêng (client phải hỗ trợ tách batches):

~~~sql
-- T-SQL SQL Server; không chạy trong MySQL/PostgreSQL.
SET SHOWPLAN_XML ON;
GO

SELECT TOP (20) id, created_at
FROM dbo.orders
WHERE tenant_id = 42 AND status = 'PAID'
ORDER BY created_at DESC, id DESC;
GO

SET SHOWPLAN_XML OFF;
GO
~~~

**`GO` là batch separator của client như SSMS/sqlcmd**, không phải T-SQL gửi trực tiếp đến server. DMS/SQL client khác có thể cần cách thực thi riêng. Khi dùng actual plan hoặc `SET STATISTICS IO/TIME`, SELECT **có chạy thật**; tránh query nặng ngoài maintenance window.

RDS SQL Server có **DAS Slow SQL** ở những Region, storage editions được tài liệu hỗ trợ; không mặc định mọi instance SQL Server 2008 R2/Region đều có. Đối với database dùng T-SQL/stored procedures phức tạp, đo operator spills, missing indexes, parameter sniffing/plan cache và lock waits theo semantics SQL Server.

### 12.3. RDS MariaDB

MariaDB có `EXPLAIN` và một số phiên bản hỗ trợ `ANALYZE`/`EXPLAIN FORMAT=JSON` theo cú pháp riêng. **Không sao chép `EXPLAIN ANALYZE` của MySQL 8.4** sang MariaDB mà không kiểm tra engine version. Kiểm tra:

- Optimizer/stats và engine (InnoDB/Aria/v.v.) đang dùng.
- Cú pháp descending index, expression/function indexes và online DDL.
- Slow query log/threshold và công cụ RDS/DAS khả dụng.
- Query plan để xem filesort/temp và index access, nhưng diễn giải theo tài liệu MariaDB.

### 12.4. Bảng quy đổi công cụ

| Nhu cầu | MySQL 8.0/8.4 | PostgreSQL | SQL Server | MariaDB |
| --- | --- | --- | --- | --- |
| Plan ước lượng | `EXPLAIN`, TREE/JSON | `EXPLAIN` | Estimated Execution Plan / SHOWPLAN | `EXPLAIN` theo version |
| Plan thực thi | `EXPLAIN ANALYZE` | `EXPLAIN (ANALYZE, BUFFERS)` | Actual Execution Plan | `ANALYZE` hoặc cơ chế hỗ trợ |
| Từ khóa đáng xem | `type, key, rows, Extra` | Scan nodes, actual rows, buffers | Seek/Scan, logical reads, spills | Type/key/rows và optimizer notes |
| Thống kê lâu dài | DAS/Performance Schema/SQL Explorer | DAS/pg_stat_statements khi hỗ trợ | Query Store/DMVs/DAS | DAS/logs/engine views |
| Index đặc thù | Composite/functional/covering InnoDB | Partial/GIN/GiST/BRIN/INCLUDE | Included columns/filtered indexes | Kiểm tra version và storage engine |
| Online index DDL | `ALGORITHM/LOCK` theo operation | `CREATE INDEX CONCURRENTLY` theo điều kiện | `ONLINE=ON` theo edition/operation | Theo syntax/version |
| Cảnh báo | EXPLAIN ANALYZE chạy SQL | ANALYZE chạy SQL; CONCURRENTLY có hạn chế transaction | Actual plan chạy SQL | Không dùng cú pháp MySQL 8.4 mặc định |

**Mọi engine:** đo latency, rows, I/O, locks và correctness trước/sau. Ý tưởng tối ưu chung, nhưng **ngôn ngữ SQL và phương thức bảo trì index khác nhau**.

## 13. Giám sát, bảo mật dữ liệu SQL và kiểm soát chi phí

### 13.1. Dashboard slow SQL nên có

| Nhóm | Metric | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Ứng dụng** | API p50/p95/p99, timeout, error rate | Người dùng có nhận lợi ích sau tối ưu không? |
| **SQL templates** | Calls, avg/p95 time, cumulative time, rows examined | Query nào tạo tổng tải lớn nhất? |
| **Execution plans** | Index được chọn, rows estimates/actual, sort/temporary | Optimizer có đổi access path sau release không? |
| **Database compute** | CPU, memory, cache/buffer, DB load | Tối ưu có giảm resource saturation không? |
| **Storage** | IOPS, throughput, disk latency, free capacity | Index mới có làm tăng I/O/storage? |
| **Connections** | Active/idle DB sessions, Hikari active/pending, connection errors | Slow query có giữ connection quá lâu? |
| **Locking** | Lock waits, deadlocks, oldest transaction | SQL chậm do chờ khóa hay do thiếu index? |
| **Replication** | Read replica lag, HA health, switchover events | DDL/write overhead có làm lag hoặc rủi ro HA? |
| **DAS/Logs** | Slow log count, SQL Explorer size, retention, audit exports | Có đủ dữ liệu điều tra và chi phí phù hợp? |
| **Cost** | RDS instance/storage, DAS, backup, data transfer | Tối ưu index có tránh được scale up mà vẫn đáp ứng SLO? |

Một query tốt nên giảm **tổng lượng công việc**; hiệu quả có thể là **CPU/IOPS thấp hơn, ít locks hơn và throughput cao hơn** chứ không chỉ giảm một số ms trong test. Nếu p95 API vẫn cao do Hikari pool wait, tối ưu DB chưa đủ.

### 13.2. Đặt SLO đo được

Ví dụ mục tiêu **minh họa**, phải điều chỉnh theo ứng dụng:

| Thành phần | SLO mẫu | Phương pháp đo |
| --- | --- | --- |
| API "Đơn hàng gần đây" | p95 dưới 200 ms khi 200 RPS | APM/tracing, benchmark |
| SQL danh sách đơn | p95 dưới 40 ms, không scan toàn bảng khi tăng data | DAS/slow SQL/APM + EXPLAIN |
| RDS CPU | Dưới ngưỡng alert trong giờ cao điểm | RDS Monitoring |
| DB connections | Còn headroom cho failover/burst | Active sessions + app pool metrics |
| Write throughput | Không giảm trên 10% sau thêm index (giả định) | So TPS/commit latency |
| No regression | Không tăng deadlocks, timeouts, replica lag | Metrics trước/sau |

Số 200 ms, 40 ms, 200 RPS và 10% là **tiêu chí lab ví dụ, không phải SLO chính thức Alibaba Cloud**. Với học viên đang thanh toán, SLA có thể chặt hơn; với báo cáo chạy nền có thể rộng hơn.

### 13.3. SQL audit và bảo mật

Slow logs/SQL Explorer có thể lưu **literal parameters** như email, student ID, đơn thanh toán hoặc token nếu ứng dụng gắn chúng vào câu SQL. Do đó:

- **Dùng prepared statements**, tránh nối dữ liệu người dùng thành SQL literal trong ứng dụng.
- Giới hạn RAM/DAS/DMS permission cho người cần điều tra, theo least privilege.
- Kiểm soát retention/export/storage location, cấm chia sẻ raw SQL có PII ra ticket công cộng.
- Ưu tiên **normalized SQL template/fingerprint** và mã tài nguyên đã ẩn danh khi báo cáo.
- Không bật **general query log** dài hạn chỉ để "có đủ dữ liệu"; nó có thể tăng storage, IO và log volume đáng kể.
- Khi bật SQL Explorer and Audit, xem **DAS Enterprise/O&M charges**, Region và cảnh báo chi phí.
- Ghi nhật ký thay đổi index/parameter với owner, thời gian, reason, evidence và rollback plan.

### 13.4. Bài toán chi phí và tính bền vững

Một chỉ mục đúng có thể giảm I/O và tránh nâng cấp RDS từ 4 vCPU lên 8 vCPU, nhưng chính nó tăng storage. Cân nhắc theo công thức định hướng:

\[
\Delta C_{\text{total}} =
\Delta C_{\text{RDS compute/IO}}
+ \Delta C_{\text{storage/backup}}
+ \Delta C_{\text{DAS/logs}}
+ \Delta C_{\text{engineering/operations}}.
\]

Không có đơn giá chung cho mọi Region/edition/storage. **Đừng hứa "thêm index sẽ giảm bill 50%"**; cần quan sát Billing trước/sau ở cùng workload và tính chi phí xây dựng/duy trì index. Nếu SQL đã tối ưu nhưng vẫn đạt trần IOPS/CPU ở peak, **scale instance/storage** có thể là bước đúng tiếp theo.

## 14. Troubleshooting và runbook xử lý slow SQL trên RDS

### 14.1. Bảng nguyên nhân theo triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Hướng điều tra an toàn |
| --- | --- | --- |
| CPU RDS tăng, query rows examined lớn | Thiếu composite index, full table scan, query N+1 | DAS slow log/template, EXPLAIN, APM |
| Query có index nhưng vẫn chậm | Selectivity thấp, plan chọn full index scan, lookup quá nhiều | `key/type/rows/Extra`, actual rows/loops |
| SQL chậm khi bảng lớn lên | Index chưa phù hợp, stats stale hoặc offset sâu | EXPLAIN theo data thực, keyset pagination |
| `Using filesort` xuất hiện | ORDER BY không tương thích index hoặc optimizer chọn sort | Kiểm tra sort size/time; filesort không tự là lỗi |
| `Using temporary` tăng | GROUP BY, ORDER BY, DISTINCT, derived table | Đo temp tables/spills và query shape |
| SQL chậm nhưng CPU thấp | Lock waits, disk latency, network hoặc pool wait | Wait metrics, blockers, IOPS, Hikari |
| Transaction ghi bị treo | Long transaction, row locks, deadlock/retry | Transaction timeline, lock graph, index lọc UPDATE |
| Bật index xong INSERT chậm | Write amplification, disk IOPS hoặc index quá rộng | So TPS, I/O, index storage, rollback plan |
| DDL chờ nhiều phút | Metadata lock do transaction dài | Inspect active sessions, không hủy mù quáng |
| Plan khác giữa hai tenants | Data skew/cardinality, parameter values khác nhau | EXPLAIN với bind values đại diện, statistics |
| API chậm nhưng SQL nhanh | Network, serialization, N+1 hoặc pool queue | Distributed traces, query count/request |
| `EXPLAIN` key=NULL | Optimizer chọn scan, index không hợp WHERE | Kiểm tra schema, statistics, filter selectivity |
| `rows` estimate sai xa actual | Stats lệch, correlation, histogram thiếu | Evaluate ANALYZE TABLE/statistics theo change plan |
| Slow log trống | Threshold quá cao, thu thập trễ hoặc logagent đã clear bảng | Kiểm tra Console/DAS/threshold, không chỉ mysql.slow_log |
| SQL Explorer không có | DAS Enterprise chưa bật, engine/Region/edition không hỗ trợ | Kiểm tra Console, permissions và billing |
| Query mới regress sau engine upgrade | Optimizer/SQL mode/stats/collation thay đổi | So execution plan, upgrade history và rollback |
| Dữ liệu sai sau rewrite | NULL semantics, JOIN multiplicity, DISTINCT bị mất | So row count/results, integration tests |
| Read replica trả dữ liệu cũ | Replica lag | Route read-after-write về primary hoặc cơ chế consistency |
| RDS hết disk sau index | Index/storage/temporary files chiếm nhiều | Storage metrics, headroom, không auto-drop |
| SQL Server plan có spills | Memory grant/estimate sai, sort/hash lớn | Actual plan, Query Store, IO/TIME |
| PostgreSQL `Seq Scan` | Có thể là plan đúng nếu bảng nhỏ hoặc filter rộng | EXPLAIN ANALYZE BUFFERS, stats |
| MariaDB `ANALYZE` syntax lỗi | Dùng cú pháp không khớp version | Kiểm tra MariaDB docs/version |
| DAS tự tối ưu xong workload tệ hơn | Auto index tác động write/plan khác | Change records, rollback index theo approval |

### 14.2. Runbook 15 bước khi nhận cảnh báo p95 query

1. **Xác nhận phạm vi:** API nào, tenant nào, thời điểm nào, Region/Instance ID nào.
2. Kiểm tra mức độ ảnh hưởng: thanh toán/đăng ký có lỗi không, SLO đã vi phạm bao lâu.
3. Nếu sự cố đang diễn ra, ưu tiên **giữ availability**: rate-limit batch/report, dùng cache hợp lệ, giảm read storm theo runbook; tránh thử DDL trực tiếp.
4. Dùng APM tách DB execution time với **pool wait/network/serialization**.
5. Mở RDS Monitoring: CPU, memory, IOPS, throughput, connections, lock waits, free storage.
6. Mở RDS Slow Query Logs/DAS với **cùng time window**, nhóm SQL templates.
7. Xếp theo **cumulative execution time**, p95, rows examined và business criticality.
8. Xác định query sample và tham số/tenant đại diện; không đưa PII ra log/ticket.
9. Chạy `EXPLAIN` ước lượng trước; nếu an toàn, đo SELECT bằng `EXPLAIN ANALYZE` trên lab/staging.
10. Đặt giả thuyết: thiếu index, sai thứ tự index, N+1, offset sâu, non-SARGable, lock hay I/O saturation.
11. Đề xuất **một thay đổi** và ghi benchmark/expected impact; đánh giá tác dụng phụ lên writes và constraints.
12. Test trên dữ liệu gần production, chạy lặp, so plan/latency/IO/locks.
13. Phê duyệt rollout trong maintenance window; chọn Online DDL/feature flags/canary thích hợp.
14. Theo dõi p95/p99 API, SQL rows examined, CPU/IOPS, writes TPS, lag và cost; rollback khi regression.
15. Ghi postmortem và cập nhật dashboard/query review, tránh tái diễn.

### 14.3. Không làm những điều sau khi SQL chậm

- **Không chạy `KILL QUERY` trên production** nếu chưa hiểu query là DML, rollback cost hoặc tác động business.
- **Không sửa `long_query_time=0` vĩnh viễn** trên RDS để thu thập tất cả SQL.
- **Không chạy `EXPLAIN ANALYZE` trên UPDATE/DELETE** với giả định nó không có side effects.
- **Không dùng `FORCE INDEX` ngay** khi `key=NULL` mà chưa đo dữ liệu thật.
- **Không tạo hàng loạt overlapping indexes** chỉ vì DAS gợi ý hoặc một SQL benchmark tốt.
- **Không đẩy reporting đọc-sau-ghi qua replica** nếu nghiệp vụ cần consistency.
- **Không bật public RDS endpoint** hoặc cấp DBA quyền đầy đủ chỉ để chẩn đoán.
- **Không bỏ qua permissions và retention** của SQL audit logs chứa dữ liệu cá nhân.

## 15. Case study, bài tập tổng hợp và nguồn chính thức

### 15.1. Tình huống: API đăng ký khóa học chậm khi mở đợt tuyển sinh

Một nền tảng học trực tuyến trên ACK sử dụng **RDS MySQL 8.4 High-availability Edition** tại một Region có engine/version này. Bảng `orders` có 8 triệu rows, mỗi bản ghi gồm `tenant_id, student_id, status, created_at, amount, note`. API danh sách đơn hàng:

~~~sql
SELECT *
FROM orders
WHERE tenant_id = ?
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50 OFFSET 20000;
~~~

Quan sát giả định: p95 API **1,7 giây**, RDS CPU cao, query count 3.000 lần/phút. DBA phát hiện chỉ có các index riêng `(tenant_id)`, `(status)` và `(created_at)`. Có một số tenants nhỏ, nhưng tenant lớn nhất chứa gần 40% rows. Ứng dụng dùng Spring Data JPA với lazy items.

**Yêu cầu:**

1. Xác định các nguyên nhân có thể **ngoài index**: pool wait, N+1, replica lag, network, lock waits.
2. Vào RDS/DAS, chọn **SQL template** và metrics nào để ưu tiên?
3. So sánh **execution count × average latency** với p95 SQL và ảnh hưởng đến API.
4. Viết lệnh MySQL `EXPLAIN` và `EXPLAIN FORMAT=TREE` cho query.
5. Đề xuất composite index theo **tenant/status/created_at/id**, giải thích vì sao `status` một mình ít chọn lọc.
6. Viết lại `SELECT *` thành projection và sort bằng hai khóa `created_at, id`.
7. Đổi offset pagination sâu thành keyset nếu UI cho phép; nêu những dữ liệu phải có trong cursor.
8. Với tenant lớn và nhỏ, optimizer có thể chọn plan khác vì sao?
9. Nêu khác biệt giữa `EXPLAIN.rows` và actual rows/loops trong `EXPLAIN ANALYZE`.
10. Lập kế hoạch Online DDL, free disk, write TPS, replication lag và maintenance window.
11. Sau khi tạo index, viết ma trận benchmark trước/sau cho SELECT và write paths; **không giả định % cải thiện**.
12. Sửa N+1 order items mà không làm sai pagination theo joined rows.
13. Nếu DAS automatic SQL optimization khuyến nghị thêm index thứ hai trùng phần lớn index cũ, bạn sẽ làm gì?
14. Thiết kế rollback cho trường hợp index mới khiến insert latency tăng hoặc plan query khác regress.
15. Lập dashboard p95 SQL/API, rows examined, CPU, IOPS, Hikari wait và cost.
16. Chọn ai có quyền đọc audit logs, ai có quyền tạo index và cách bảo vệ SQL parameters có PII.

### 15.2. Ma trận chấm bài

| Tiêu chí | Bằng chứng cần đạt |
| --- | --- |
| Chẩn đoán đúng | Phân biệt CPU/IO scan, lock wait, pool wait, ORM N+1 |
| Dữ liệu đo | Có SQL fingerprint, count, latency, rows examined, resource baseline |
| Plan | Hiểu type/key/rows/Extra, estimated vs actual |
| Index | Có candidate theo leading equality + sort/range, không thêm index vô tội vạ |
| SQL rewrite | Bảo toàn kết quả, NULL semantics, projection, deterministic pagination |
| DDL an toàn | Backup, Online DDL theo engine, free disk, maintenance, approval |
| Chống regression | Đo cả reads/writes, QPS/TPS, lag, storage và cost |
| Khả năng rollback | Có kế hoạch khi index/plan mới bất lợi |
| Bảo mật | Không đưa PII/secret vào logs, RAM/SQL permissions tối thiểu |
| Tính ứng dụng | P95 API cải thiện thực, không chỉ đẹp một EXPLAIN |
| Khác engine | Biết PostgreSQL/SQL Server/MariaDB có công cụ khác |
| Lab | Dữ liệu test, execution plans trước/sau và cleanup có kiểm soát |

### 15.3. Câu hỏi tự kiểm tra

1. Một slow query có phải là mọi SQL tiêu tốn CPU nhiều không?
2. SQL chạy 10 ms nhưng 100.000 lần có thể nguy hiểm hơn SQL 2 giây chạy 2 lần không?
3. Khi p95 API tăng nhưng SQL execution time thấp, phải kiểm tra gì?
4. Tại sao `rows` trong `EXPLAIN` không phải số rows thực đã đọc?
5. `EXPLAIN ANALYZE` có thực thi câu SQL không?
6. `type=ALL` trong MySQL luôn chứng tỏ lỗi chứ?
7. `Extra: Using index` khác `Using index condition` như thế nào?
8. Có thể luôn bỏ sort nếu đã có index `created_at` không?
9. Composite index `(tenant_id,status,created_at)` có giúp query chỉ lọc `status` tốt như prefix leading không?
10. “Cột có cardinality cao nhất luôn phải đứng đầu index” đúng không?
11. Vì sao `DATE(created_at)=...` thường khó index range seek?
12. `LIKE '%abc%'` có thể dùng B-tree seek tiền tố không?
13. Khi thêm `SELECT *`, covering index có thể mất lợi ích nào?
14. Một câu JOIN + LIMIT 20 có luôn trả 20 đơn hàng riêng biệt không?
15. N+1 query trong Hibernate giải quyết chỉ bằng thêm index được không?
16. Tại sao OFFSET 50.000 vẫn chậm dù có index order?
17. Khi RDS HA failover, query plan đẹp có đảm bảo connection không bị reset không?
18. Tại sao Online DDL không đồng nghĩa không có metadata locks?
19. Thêm index có làm INSERT/UPDATE/DELETE nặng hơn không?
20. Nếu DAS tự đề xuất index, có cần review và rollback plan nữa không?
21. Vì sao trang `mysql.slow_log` trống trên RDS chưa chứng minh không có slow SQL?
22. RDS MySQL Basic có đầy đủ DAS SQL diagnostic/optimization như HA không?
23. PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)` có giống về cú pháp với MySQL `EXPLAIN ANALYZE` không?
24. SQL Server dùng estimated/actual execution plan và Query Store khác gì MySQL `Extra`?
25. Vì sao tối ưu query phải đo **p95 API + tổng workload cost**, không chỉ thời gian một SQL?

**Định hướng đáp án:** (1) không, phụ thuộc threshold, frequency và workload; (2) có; (3) pool/network/serialization/APM; (4) optimizer estimate; (5) có; (6) không, bảng nhỏ hay selectivity thấp scan có thể đúng; (7) covering vs index condition pushdown; (8) không; (9) thường không; (10) không; (11) function trên cột; (12) không với B-tree thường; (13) phải tra full row; (14) không, JOIN nhân bản số rows; (15) không, cần sửa access pattern; (16) phải bỏ qua nhiều index entries; (17) không; (18) vẫn có các pha DDL cần metadata lock; (19) có; (20) có; (21) logagent thu thập/xóa, threshold và pipeline; (22) không; (23) khác cú pháp nhưng cùng ý tưởng đo actual; (24) tools/plan operators khác; (25) tác động tổng thể mới quyết định giá trị.

### 15.4. Tổng kết

Slow query trên RDS không chỉ là một câu `SELECT` vượt ngưỡng. Đó là **mối quan hệ giữa phân phối dữ liệu, query shape, engine execution plan, concurrency, lock/resource limits và hành vi của ứng dụng**. Quy trình bền vững là **quan sát → tìm SQL template → giải thích plan → thử index/rewrite → so trước/sau → triển khai có kiểm soát → giám sát regression**.

Composite index tốt khi nó phản ánh truy cập thực tế; covering index có thể giảm row lookup; query rewrite đúng giúp optimizer tận dụng index; nhưng DDL/index luôn có chi phí ghi, lưu trữ và vận hành. Với Alibaba Cloud, kết hợp **RDS Monitoring, Slow Query Logs, DAS SQL Explorer and Audit, DMS** và instrument Spring Boot giúp định vị vấn đề trước khi mua thêm CPU/IOPS. Đối với engine khác MySQL, dùng **bộ công cụ và cú pháp riêng của PostgreSQL, SQL Server hoặc MariaDB**.

### 15.5. Tài liệu chính thức tham khảo (kiểm tra lại theo Region, engine và phiên bản)

**Alibaba Cloud RDS / DAS:**

- [RDS MySQL — Slow query log analysis](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-slow-query-analysis-feature-for-an-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — View error logs and slow logs](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/view-error-logs-and-slow-logs)
- [RDS MySQL — Collection policy for slow query logs](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-collection-policy-for-slow-logs-in-rds)
- [RDS MySQL — SQL Explorer and Audit](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-sql-explorer-and-audit-feature-on-an-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — Troubleshoot slow SQL statements](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/troubleshoot-slow-sql-statements-on-an-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — SQL performance optimization and diagnosis](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/performance-optimization-and-diagnosis)
- [RDS MySQL — Automatic SQL optimization](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-automatic-sql-optimization-feature-for-an-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — Query governance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-query-governance-feature-for-an-apsaradb-rds-for-mysql-instance)
- [DAS — Global slow query log analysis](https://www.alibabacloud.com/help/en/das/user-guide/slow-log-legacy)
- [DAS — Automatic SQL optimization and conditions](https://www.alibabacloud.com/help/en/das/user-guide/automatic-sql-optimization)
- [RDS PostgreSQL — Slow SQL analysis](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/use-the-slow-query-log-analysis-feature-for-an-apsaradb-rds-for-postgresql-instance)
- [RDS PostgreSQL — SQL Explorer and Audit](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/sql-insight-and-audit)
- [RDS PostgreSQL — Automatic SQL optimization](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/use-the-automatic-sql-optimization-feature-for-an-apsaradb-rds-for-postgresql-instance)
- [RDS SQL Server — Slow SQL analysis](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-sql-server/use-the-slow-query-analysis-feature-for-an-apsaradb-rds-for-mysql-instance-1)

**Database engine references:**

- [MySQL 8.4 — EXPLAIN and EXPLAIN ANALYZE](https://dev.mysql.com/doc/refman/8.4/en/explain.html)
- [MySQL 8.4 — EXPLAIN output and Extra](https://dev.mysql.com/doc/refman/8.4/en/explain-output.html)
- [MySQL 8.4 — Multiple-column indexes](https://dev.mysql.com/doc/refman/8.4/en/multiple-column-indexes.html)
- [MySQL 8.4 — How MySQL uses indexes](https://dev.mysql.com/doc/refman/8.4/en/mysql-indexes.html)
- [PostgreSQL — EXPLAIN statement](https://www.postgresql.org/docs/current/sql-explain.html)
- [PostgreSQL — Multicolumn B-tree indexes](https://www.postgresql.org/docs/current/indexes-multicolumn.html)
