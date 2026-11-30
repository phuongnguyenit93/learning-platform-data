# Database hết kết nối, tăng lock hoặc chậm truy vấn

> **Chương:** Khắc phục sự cố  
> **Module:** `CLOUD_PROVIDERS_ALIBABA` — xây dựng và vận hành hệ thống trên Alibaba Cloud, từ RAM, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless, tích hợp sự kiện, giám sát, bảo mật và chi phí.  
> **Đề bài:** Phân tích và khôi phục ba nhóm sự cố thường gặp: **cạn kết nối**, **lock/deadlock tăng**, **truy vấn chậm**. Trọng tâm là **ApsaraDB RDS for MySQL** với Java/Spring Boot/HikariCP; bổ sung khác biệt quan trọng của **RDS for PostgreSQL**, **PolarDB for MySQL**, và những điểm cần kiểm tra khi workload chạy trên ACK/ECS/SAE. Các ID, ngưỡng và số liệu dưới đây chỉ là ví dụ.

Khi một API đặt hàng trả HTTP 503, có thể log Spring Boot chứa `SQLTransientConnectionException`, đồng thời trên RDS MySQL hiển thị `Too many connections`, hàng trăm sessions ở trạng thái chờ khóa và rất nhiều slow SQL. Nếu chỉ tăng `max_connections` hoặc restart database mà không điều tra vì sao session bị giữ lâu, sự cố dễ lặp lại, đôi khi còn nghiêm trọng hơn.

Cách chẩn đoán hiệu quả là đi theo tuyến **người dùng → HTTP request → application threads/connection pool → network/DB endpoint → database sessions → transaction/locks/SQL → CPU/IO/storage**. Phải tách triệu chứng của app khỏi trạng thái server, ghi bằng chứng theo thời gian, chỉ thay đổi cấu hình khi biết tác động. **Backup/restore, restart, KILL session, schema migration và index build không phải biện pháp thử ngẫu nhiên trên production.**

## 1. Mục tiêu và tình huống xuyên suốt

Sau bài học, người học có thể:

1. Phân biệt lỗi hết slot database, hết connection trong pool, lỗi DNS/VPC/TLS, failover và authentication.
2. Đo connection usage, active/idle/waiting sessions, pool pending, QPS/TPS, CPU/IOPS, transaction age và lock waits.
3. Phân biệt **row lock**, **metadata lock**, **lock wait timeout** và **deadlock**; xác định transaction giữ khóa và request bị chặn.
4. Tra RDS Monitoring and Alerts, DAS Sessions/Lock Analysis/Slow Query Logs/Performance Insight/SQL Explorer, ARMS và SLS.
5. Dùng SQL chỉ đọc cho MySQL/PostgreSQL, đọc `EXPLAIN` an toàn và lập kế hoạch tối ưu SQL/index.
6. Tính connection pool budget theo số replica và điều chỉnh backpressure/retry thay vì mở đồng thời vô hạn.
7. Chọn biện pháp giảm tác động và khắc phục gốc, theo dõi phục hồi bằng SLO và giao dịch nghiệp vụ.
8. Thực hành tạo lock contention, slow SQL và pool saturation trong **sandbox**, rồi xác minh runbook.

**Tình huống:** `orders-api` (Spring Boot) chạy trên ACK và kết nối ApsaraDB RDS MySQL qua private VPC endpoint. HPA tăng từ 6 lên 18 Pod khi có chiến dịch bán hàng; mỗi Pod giữ pool 20 connections. Một background job mở transaction dài và cập nhật hàng nghìn đơn; các requests khác phải chờ khóa. App trả 503 do Hikari chờ mượn connection quá hạn. CPU RDS chỉ 55%, nhưng connection và active sessions tăng nhanh. Kỹ sư phải xác định **đâu là nút thắt gốc** trước khi đổi pool size hoặc tăng instance.

## 2. Nhận diện triệu chứng trước khi can thiệp

| Triệu chứng | Điểm xảy ra | Giả thuyết đầu tiên | Bằng chứng phải tìm |
| --- | --- | --- | --- |
| MySQL `ERROR 1040 (HY000): Too many connections` | Database server từ chối connection | `max_connections` hết | Server limit, `Threads_connected`, sessions theo host/user |
| MySQL `max_user_connections` exceeded | Database giới hạn một account | User bị giới hạn riêng | Account/quota, sessions theo user |
| Hikari `Connection is not available, request timed out` | Pool trong một JVM | Pool không còn connection khả dụng | Pool active, idle, pending, acquire time, transaction duration |
| `Communications link failure` / connect timeout | Driver/network | VPC/SG/DNS/TLS, DB failover hoặc network loss | Endpoint, TCP/TLS, RDS events, app exceptions |
| MySQL `Lock wait timeout exceeded` (1205) | Database transaction chờ lock | Blocker giữ khóa quá lâu | Waiter/blocker, transaction age, SQL |
| MySQL `Deadlock found when trying to get lock` (1213) | InnoDB phát hiện vòng chờ | Các transaction khóa tài nguyên khác thứ tự | Deadlock graph, SQL pattern và transaction logic |
| `Waiting for table metadata lock` | Metadata/DDL lock | DDL gặp transaction mở lâu | Processlist, MDL, migration/DDL gần đây |
| Slow query tăng + CPU/IOPS cao | Engine/storage | Scan/join/sort/index hoặc capacity limit | Slow SQL digest, EXPLAIN, rows examined, CPU, disk |
| Slow query tăng + CPU bình thường + active sessions chờ | Transaction lock | Lock contention | Lock waits, blocker age và session list |
| HTTP p95 tăng mà SQL execution logs bình thường | App/network/pool | Chờ connection hoặc gọi service khác | ARMS trace phân rã latency, Hikari pending |
| PostgreSQL SQLSTATE `53300` | PostgreSQL hết connection slots | Max connections/reserved slots | `pg_stat_activity`, `max_connections` |
| PostgreSQL SQLSTATE `40P01` | PostgreSQL deadlock | Vòng chờ lock | `pg_blocking_pids`, server logs |
| PostgreSQL SQLSTATE `55P03` | Lock không sẵn sàng | `NOWAIT` hoặc `lock_timeout` | Session wait/DDL timeline |

**Hai câu hỏi phải tách:** "Database còn slot kết nối không?" và "Ứng dụng có mượn được connection từ pool của chính nó không?". Một Pod có thể cạn pool trong khi RDS còn 70% connection slots; ngược lại, tổng pool của mọi Pod có thể lớn hơn DB limit.

### 2.1. Vòng khuếch đại phổ biến

~~~mermaid
flowchart TD
    A["Transaction giữ lock quá lâu"] --> B["Nhiều UPDATE/SELECT FOR UPDATE chờ"]
    B --> C["Connection được giữ lâu"]
    C --> D["Hikari active/pending tăng"]
    D --> E["API timeout và retry"]
    E --> F["Request load / Pod / threads tăng"]
    F --> B
    C --> G["RDS total sessions tăng"]
    G --> H["Có thể chạm max_connections"]
    H --> I["New connection từ chối"]
~~~

Khi **lock chờ** là nguyên nhân gốc, mở thêm nhiều connections có thể làm tăng hàng chờ. Khi **slow scan** làm query chậm, tình trạng tương tự xảy ra dù không có deadlock. **Retry vô hạn** thường khuếch đại sự cố.

## 3. Runbook phản ứng trong 15 phút đầu

1. **Xác định phạm vi:** Có bao nhiêu API/services bị ảnh hưởng? Chỉ writer hay reader? Có giao dịch đặt hàng/thanh toán thất bại hoặc dữ liệu bị sai không? Mở incident với severity phù hợp.
2. **Ghi mốc:** UTC timestamp, RDS instance/cluster ID, engine/version/region, account, VPC, endpoint đang dùng, application release, số Pod/instance, change ticket.
3. **Xem health RDS:** Instance status, maintenance/failover events, storage exhausted, alarms, network/security changes. Xem dashboard trước khi mở quá nhiều SQL diagnostic sessions trên DB đang đầy.
4. **Đọc metric cùng thời điểm:** Connections, running sessions, slow queries, lock waits, deadlocks, CPU, memory, IOPS, QPS/TPS, replica lag; Hikari active/idle/pending và HTTP p95/5xx.
5. **Khoanh lỗi:** Từ log app phân biệt server 1040, pool timeout, lock timeout 1205, deadlock 1213, JDBC connect timeout, permission 1045; với PostgreSQL dùng SQLSTATE.
6. **Đọc bằng chứng SQL có quyền:** Processlist/transaction age/lock graph/slow SQL digest; nếu DB quá tải ưu tiên tính năng DAS/console đã có.
7. **So timeline:** Deploy mới, HPA scale-out, batch/ETL, DDL Flyway/Liquibase, new index, RDS parameter change, DB proxy/failover, security group modification.
8. **Ổn định tải:** Dừng hoặc hoãn batch non-critical; giới hạn retry và concurrency, giảm số writers đồng thời. Thay đổi phải có owner/approval.
9. **Chỉ tác động blocker khi có bằng chứng:** `KILL QUERY`, `KILL CONNECTION`, `pg_cancel_backend` hoặc `pg_terminate_backend` có thể gây rollback, lỗi giao dịch hoặc tác dụng phụ; không thao tác theo `TIME` dài nhất một cách mù quáng.
10. **Xác minh phục hồi:** Pending pool giảm, lock waits/slow SQL giảm, số transaction hợp lệ tăng, 5xx/p95 trở lại SLO, không có retry storm hoặc lỗi dữ liệu.

| Chỉ số kết hợp | Điều cần nghĩ tới |
| --- | --- |
| `Threads_connected` gần max, nhiều `Sleep`, CPU thấp | Pool quá lớn, session không trả/không đóng, autoscaling |
| Connected gần max, active cao, nhiều lock wait | Transactions giữ khóa, connection bị giữ khi chờ |
| Connected vừa, CPU/IOPS cao, rows examined lớn | SQL/index/capacity |
| Connected/CPU bình thường, một Pod pending rất cao | Local pool saturation hoặc leak |
| Nhiều lỗi cùng thời điểm failover | DNS/connection lifecycle/reconnect storm |
| Slow logs không thấy vấn đề, HTTP chậm | Pool acquisition, network, gọi API khác, sampling/threshold |

Không suy ra nguyên nhân chỉ từ một metric: `Sleep` là trạng thái bình thường của idle pooled connections; CPU thấp cũng **không loại trừ** lock contention.

## 4. Bản đồ quan sát trên Alibaba Cloud

~~~mermaid
flowchart LR
    U["Client / ALB"] --> A["ACK/ECS/SAE: orders-api"]
    A --> P["HikariCP: active/idle/pending"]
    P --> N["DNS, TLS, VPC, SG, route"]
    N --> E["Private RDS endpoint / DB Proxy"]
    E --> DB["RDS writer / replica"]
    DB --> X["Sessions, transactions, locks, indexes"]
    A --> S["ARMS traces + SLS logs"]
    DB --> D["RDS Monitoring + DAS"]
    D --> S
~~~

| Dịch vụ/công cụ | Dữ liệu cần xem | Lưu ý |
| --- | --- | --- |
| **RDS Monitoring and Alerts** | Connections, CPU, memory, IOPS, storage, QPS/TPS, replica metrics | Tên metric khác theo engine/edition và sampling |
| **Database Autonomy Service (DAS)** | Sessions, Slow Query Logs, Lock Analysis, Performance Insight | Không phải tính năng nào cũng có ở mọi region/edition |
| **SQL Explorer and Audit** | SQL audit, account/client source và query stats | Có điều kiện DAS Enterprise Edition, quyền/chi phí |
| **PolarDB Quick Diagnostics** | Sessions, lock/deadlock, SQL performance theo node | Phân biệt writer/read-only node và cluster endpoint |
| **CloudMonitor** | RDS/compute/network alarms | Không có toàn bộ SQL transaction graph |
| **ARMS** | Distributed traces, JDBC timing, external calls | Phụ thuộc instrumentation và sampling |
| **SLS** | App/database logs khi được tích hợp | Tránh log SQL literal chứa PII/password |
| **ActionTrail/CI-CD** | Change history, scale/deploy, quyền, network | Không chỉ ra mọi transaction chạy bên trong DB |

Theo tài liệu chính thức cập nhật 2026, **DAS Lock Analysis** hỗ trợ MySQL/PolarDB MySQL theo gói và region; **DAS Performance Insight New** cần điều kiện về engine, bộ nhớ và `performance_schema`; **SQL Explorer and Audit** của RDS MySQL yêu cầu DAS Enterprise ở vùng hỗ trợ. Không giả định mọi menu xuất hiện trong Basic Edition hoặc mọi region.

## 5. MySQL: kiểm tra connection limits, session và áp lực

### 5.1. Hai giới hạn không được nhầm

- `max_connections`: tổng giới hạn server; vượt sẽ tạo `ERROR 1040`.
- `max_user_connections` hoặc quota của từng account: một user có thể bị từ chối dù toàn instance còn slot.

Tài liệu RDS MySQL tháng 8/2026 mô tả hai tham số có thể điều chỉnh qua console/API ở các instance áp dụng; **tăng số connection đòi hỏi thêm memory**, và không giải quyết transaction/SQL chậm.

~~~sql
-- Chỉ đọc. Chạy từ connection đã được cấp quyền.
SELECT
    @@GLOBAL.max_connections AS max_connections,
    @@GLOBAL.max_user_connections AS default_max_user_connections;

SHOW GLOBAL STATUS LIKE 'Threads_connected';
SHOW GLOBAL STATUS LIKE 'Threads_running';
SHOW GLOBAL STATUS LIKE 'Connections';
SHOW GLOBAL STATUS LIKE 'Aborted_connects';
~~~

Cách đọc:

- `Threads_connected` = số session hiện mở, gồm session `Sleep`.
- `Threads_running` = số thread đang chạy/chờ nội bộ, khác số transaction thành công.
- `Connections` = bộ đếm cộng dồn connection attempts, **không** phải concurrent connections.
- `Aborted_connects` hỗ trợ theo dõi lỗi kết nối; cần xem log/metric bổ sung để biết nguyên nhân.
- Giới hạn per-user thực tế có thể khác mặc định; kiểm tra account configuration cùng DBA.

### 5.2. Tổng hợp sessions

~~~sql
-- SHOW PROCESSLIST có thể hiện SQL text; hạn chế chia sẻ raw output.
SHOW FULL PROCESSLIST;

-- Gom theo database account, host và trạng thái.
SELECT
    USER AS db_user,
    HOST AS client_host,
    COMMAND,
    COUNT(*) AS session_count,
    MAX(TIME) AS max_seconds_in_current_state
FROM information_schema.PROCESSLIST
GROUP BY USER, HOST, COMMAND
ORDER BY session_count DESC
LIMIT 30;
~~~

Để thấy session của người khác cần quyền phù hợp. Nếu có DB proxy, IP/port trong `PROCESSLIST` có thể là của proxy, không phải Pod. `TIME` phản ánh thời gian ở trạng thái hiện tại, **không** luôn là transaction age. Kết hợp logs/trace với app release và DB user để tìm nguồn.

### 5.3. Nếu server đã cạn kết nối và không login được

- Dùng **RDS console/DAS Sessions/monitoring** trước để xác nhận 1040 và scope.
- Xem gần thời điểm đó có HPA/ACK scale-out, batch job, failover/reconnect storm hay deployment mới không.
- Tạm chặn **retries vô hạn**, giảm tạo connections mới, hoãn batch ít quan trọng hoặc giới hạn request concurrency.
- Nếu có công cụ quản lý session, chỉ kết thúc **session được xác nhận** và được phê duyệt; một session `Sleep` vẫn có thể đang giữ transaction/lock.
- Chỉ xem xét tăng instance specification/connection limit sau khi có đủ memory/slot headroom và sửa được nguyên nhân kéo dài connection.
- Đo lại DB connections, pool pending, transaction success và p95/5xx.

**Không restart database hoặc `KILL` tất cả connections như bước đầu.** Hành động diện rộng có thể làm failover, rollback transaction hàng loạt hoặc bão reconnect.

## 6. Spring Boot/HikariCP: tính budget pool theo số Pod

Một `HikariDataSource` nằm trong **mỗi JVM/Pod**. Nếu 18 Pod, mỗi pool tối đa 20 connections, upper bound từ API là **360 connections**; thêm 4 batch workers × 10 = **40**, tổng tối đa **400** chưa gồm DBA, monitoring và dịch vụ khác. RDS có `max_connections=300` là rủi ro cấu hình, không cần chờ đạt 400 mới điều tra.

~~~text
possible_connections =
    sum(each_service_replicas * each_service_pool_max)
  + batch_worker_pools
  + admin_monitoring_and_other_clients
~~~

Đây là **upper bound**, không phải số đang mở. Nhưng khi HPA scale-out hoặc failover gây reconnect, upper bound có ý nghĩa để đặt guardrail.

| Triệu chứng | DB server | Pool một Pod | Ý nghĩa |
| --- | --- | --- | --- |
| `Threads_connected` gần `max_connections` | Gần hết slots | Nhiều Pod đang mở connection | Budget tổng hoặc server capacity |
| DB connections chỉ ~40% max | Còn slots | Active=max, pending tăng | **Pool local** đang tắc |
| DB connections vừa | Lock waits cao | Active=max | Session bị giữ do lock |
| DB connections thấp | Không đạt TCP/TLS | Pending/connect errors | Network/proxy/failover |

### 6.1. Cấu hình ví dụ

~~~yaml
spring:
  datasource:
    url: jdbc:mysql://db-private.example.invalid:3306/orders
    username: DB_USERNAME_FROM_SECRET
    password: DB_PASSWORD_FROM_SECRET
    hikari:
      pool-name: orders-primary
      maximum-pool-size: 10
      minimum-idle: 2
      connection-timeout: 10000
      validation-timeout: 3000
      idle-timeout: 600000
      max-lifetime: 1800000
      keepalive-time: 120000
  jpa:
    open-in-view: false
~~~

Giá trị Hikari timeout/lifetime trong YAML mẫu tính bằng **milliseconds**; endpoint `example.invalid` và secret placeholders không chạy được nếu chưa thay bằng nguồn bí mật được phép (ví dụ secret injection/KMS). Không commit password vào Git.

- `maximum-pool-size` chọn theo concurrency hữu ích và CPU/IOPS của RDS, không tăng để che query chậm.
- `minimum-idle` phải xét số replica HPA; 30 Pod × min idle 10 tạo hàng trăm idle connections.
- `connection-timeout` là giới hạn **chờ borrow từ pool**, không phải SQL execution timeout.
- `max-lifetime` cần nhỏ hơn vòng đời connection tại DB/proxy/network, nhưng không quá ngắn gây tạo lại liên tục.
- `keepalive-time` có tác dụng cho connection idle theo điều kiện Hikari, không sửa route/SG.
- `spring.jpa.open-in-view=false` tránh kéo dài persistence context qua web layer; kiểm tra lazy-loading và transaction design.
- `leak-detection-threshold` chỉ bật tạm khi cần điều tra; log giữ connection lâu **không phải bằng chứng chắc chắn leak**.

### 6.2. Vì sao connection bị giữ quá lâu?

- JDBC `Connection`, `Statement`, `ResultSet` không được đóng đúng cách; code thiếu `try-with-resources`.
- `@Transactional` bao một cuộc gọi HTTP/S3/OSS/SMTP hoặc xử lý file kéo dài.
- Dùng streaming cursor/lazy loading giữ connection trong lúc serialization.
- Batch transaction quá lớn, giữ khóa tới cuối.
- Tạo `DataSource` mới theo request, không quản lý vòng đời pool.
- Network read timeout/retries kéo dài trong transaction.
- Self-invocation trong Spring làm `@Transactional` không hoạt động như mong đợi; có thể commit/rollback ngoài dự kiến.

Một nguyên tắc triển khai: thực hiện I/O bên ngoài transaction khi nghiệp vụ cho phép; khi cần bảo đảm consistency giữa database và event, dùng **transactional outbox/idempotency** thay vì giữ DB transaction để chờ API đối tác. Với JDBC thuần, luôn đóng resource theo phạm vi và đo duration của transaction.

## 7. MySQL: tăng lock, lock wait timeout và deadlock

### 7.1. Bốn hiện tượng khác nhau

| Hiện tượng | Giải thích | Biểu hiện | Cách xử lý ưu tiên |
| --- | --- | --- | --- |
| **Row lock wait** | Transaction A giữ lock, B phải chờ cùng bản ghi/index range | Active sessions chờ, `Lock wait timeout` | Tìm blocker, rút ngắn transaction, index/SQL |
| **Metadata lock (MDL)** | Một câu DDL cần khóa metadata nhưng transaction/SQL khác chưa thả | `Waiting for table metadata lock`, traffic xếp hàng | Kiểm tra DDL và transaction đang mở, lịch deploy |
| **Deadlock** | Transaction A chờ B và B chờ A; không thể tự đi tiếp | InnoDB chọn victim, lỗi 1213 | Chuẩn hóa lock order, retry *có giới hạn* |
| **Long-running transaction** | Transaction chưa commit/rollback dù query hiện tại có thể `Sleep` | Row versions/lock giữ lâu, nhiều waiters | Tìm transaction age, sửa code/job, điều tra owner |

**Đợi khóa không đồng nghĩa deadlock.** Trong lock wait thông thường, transaction có thể đi tiếp khi blocker commit. Deadlock là chu trình chờ, engine chọn một transaction rollback để phá chu trình. Cũng không đồng nhất **deadlock count tăng** với database bị sập: ứng dụng phải kiểm tra retry semantics và tần suất.

### 7.2. Vì sao index ảnh hưởng lock contention?

Một câu `UPDATE orders SET status='PAID' WHERE external_ref=?` không có index phù hợp có thể phải đọc nhiều dòng, kéo dài thời gian thực thi và phạm vi lock theo execution plan/engine isolation. Một lệnh update hàng loạt trong một transaction giữ lock đến commit, chặn nhiều requests ngắn khác.

Các biện pháp gốc cần đánh giá:

- Tạo index chọn lọc theo predicate/join/order của query **sau khi đo plan/traffic/write overhead**.
- Chia DML batch lớn thành các transaction nhỏ hơn có giới hạn và checkpoint.
- Luôn cập nhật các bản ghi theo **thứ tự nhất quán** khi nhiều transaction cùng chạm bảng/row (giảm một loại deadlock).
- Giữ transaction càng ngắn càng tốt; không gọi remote API trong transaction khi có thể tránh.
- Dùng isolation/locking pattern phù hợp business semantics; không hạ isolation tùy tiện để "hết khóa".
- Thiết kế **optimistic concurrency/version** hoặc queue serialization khi dữ liệu tranh chấp cao.
- Định kỳ kiểm tra DDL: `ALTER TABLE`/migration có thể chờ MDL rồi chặn cả truy vấn đến sau.

### 7.3. SQL chỉ đọc để tìm transaction và lock wait

Áp dụng cho MySQL tương thích có `information_schema.innodb_trx`; cần quyền xem theo RDS và phiên bản:

~~~sql
-- Snapshot transaction đang mở: TRX_QUERY có thể NULL ở session idle.
SELECT
    trx_id,
    trx_mysql_thread_id AS connection_id,
    trx_state,
    trx_started,
    trx_wait_started,
    TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS transaction_age_seconds,
    trx_rows_locked
FROM information_schema.innodb_trx
ORDER BY trx_started
LIMIT 30;
~~~

Đối với **MySQL 8.0**, có thể đọc mối quan hệ blocking qua `performance_schema.data_lock_waits` khi `performance_schema` và instruments phù hợp:

~~~sql
SELECT
    waiters.PROCESSLIST_ID AS waiting_connection,
    blockers.PROCESSLIST_ID AS blocking_connection,
    w.REQUESTING_THREAD_ID AS waiting_thread,
    w.BLOCKING_THREAD_ID AS blocking_thread
FROM performance_schema.data_lock_waits AS w
LEFT JOIN performance_schema.threads AS waiters
       ON waiters.THREAD_ID = w.REQUESTING_THREAD_ID
LEFT JOIN performance_schema.threads AS blockers
       ON blockers.THREAD_ID = w.BLOCKING_THREAD_ID
LIMIT 50;
~~~

Nếu instance có **MySQL sys schema** và quyền tương ứng, view `sys.innodb_lock_waits` có thể thuận tiện hơn:

~~~sql
-- Tên cột/view và tính năng phải đối chiếu version/permissions.
SELECT
    wait_age,
    waiting_pid,
    blocking_pid,
    locked_table,
    waiting_query,
    blocking_query
FROM sys.innodb_lock_waits
ORDER BY wait_age DESC
LIMIT 20;
~~~

**Không áp dụng nguyên cú pháp trên MySQL 5.7.** Với phiên bản cũ, engine có thể dùng `information_schema.innodb_lock_waits`, `innodb_locks` và `innodb_trx`; cách join và quyền khác MySQL 8.0. DAS Lock Analysis có thể cung cấp graph dễ hiểu hơn khi có tính năng/region hỗ trợ.

**Các giới hạn khi đọc dữ liệu:**

- Một blocker có thể **`Sleep`** nhưng transaction chưa commit; đừng chỉ lọc `COMMAND='Query'`.
- Một waiting thread có thể chờ một **metadata lock** (DDL) không xuất hiện trong data row lock view; cần kiểm tra `performance_schema.metadata_locks`/DAS/DDL timeline.
- `trx_query`/`blocking_query` có thể NULL, bị cắt hoặc chứa literal nhạy cảm; log phải được redaction.
- Snapshot query là **ảnh chụp tại một thời điểm**, lock graph có thể đổi rất nhanh; cần metric và vài mẫu quan sát khi an toàn.

### 7.4. Thu thập deadlock evidence

~~~sql
-- Đầu ra có thể dài và chứa SQL/data literals.
-- Cần đặc quyền phù hợp; chỉ đọc.
SHOW ENGINE INNODB STATUS;
~~~

Trong `LATEST DETECTED DEADLOCK`, đọc transaction IDs, SQL statements, lock mode, index/table và transaction nào bị rollback. DAS **Recent Deadlock Analysis** có thể phân tích **deadlock gần nhất**, không phải toàn bộ quá khứ. Muốn xem trend/log chi tiết thường cần bật tính năng log/edition tương ứng.

Khi ứng dụng nhận MySQL error **1213**, transaction bị chọn làm victim phải được xử lý như **rollback** và **retry toàn bộ thao tác có thể lặp an toàn**, không chỉ retry một câu UPDATE trong transaction hỏng. Đặt **retry có giới hạn, backoff+jitter**, giữ idempotency key cho nghiệp vụ tạo đơn/thanh toán và ghi log lỗi đủ để điều tra.

Ví dụ ranh giới retry:

~~~text
Client gửi createOrder(orderKey=K)
  -> Application begin transaction
  -> UPDATE / INSERT có xung đột
  -> MySQL deadlock (1213), transaction rollback
  -> App retry có giới hạn với cùng orderKey=K
  -> Đảm bảo unique constraint/idempotency xử lý một đơn duy nhất
~~~

**Không retry vô hạn**, và không gộp toàn bộ lỗi SQL vào nhánh retry: syntax error, permission error, invalid schema hay dữ liệu bị vi phạm ràng buộc phải fail rõ để sửa, không tạo tải lặp.

### 7.5. Quy tắc trước khi kết thúc blocker

Khi `blocking_connection` là một session nghi ngờ, cần xác nhận:

1. Transaction bắt đầu lúc nào, đang giữ những lock gì, đang xử lý request/job của ai?
2. Dữ liệu đã ghi trong transaction sẽ rollback nếu terminate? Rollback mất bao lâu?
3. Có batch/retry nào tự chạy lại và nắm lock lần nữa không?
4. Có thể hoãn **waiting DDL** thay vì hủy transaction nghiệp vụ không?
5. DBA/on-call và business owner đã phê duyệt mức gián đoạn chưa?
6. Có backup, audit log và cảnh báo sau can thiệp không?

Lệnh `KILL QUERY <id>` và `KILL CONNECTION <id>` (MySQL) có tác động **khác nhau**; tùy engine/trạng thái, dừng câu SQL không đồng nghĩa đóng toàn bộ transaction và giải phóng mọi lock. Không đưa lệnh kill tự động vào playbook không có xác minh.

## 8. RDS PostgreSQL: session, lock và query chậm theo semantics khác

**Không dùng câu truy vấn `INNODB_TRX` của MySQL trên PostgreSQL**. Engine có SQLSTATE, catalog và khả năng theo dõi riêng.

### 8.1. Kiểm tra connection limit và session

~~~sql
-- PostgreSQL; chỉ đọc.
SHOW max_connections;

SELECT
    state,
    COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state
ORDER BY sessions DESC;

SELECT
    pid,
    usename,
    application_name,
    client_addr,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start AS transaction_age,
    now() - query_start AS query_age
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST
LIMIT 30;
~~~

Trong PostgreSQL, `max_connections` không hoàn toàn là số slot cho mọi ordinary role: còn **reserved connections/privileged slots** tùy version và cấu hình. Lỗi `too many clients already` (SQLSTATE 53300) có thể xảy ra **trước** khi đếm sessions của riêng một database bằng global max. `pg_stat_activity` cho biết nhiều database trong cùng instance; bộ lọc `current_database()` chỉ lấy một DB.

Đặc biệt, session **`idle in transaction`** khác session `idle`. `idle in transaction` có thể giữ snapshot/locks trong lúc không chạy SQL, gây bloat và chặn DDL. Kiểm tra timeout như `idle_in_transaction_session_timeout` theo chính sách và hiệu ứng lên ứng dụng, không đổi production tùy ý.

### 8.2. Tìm blocker bằng `pg_blocking_pids`

~~~sql
-- PostgreSQL, chỉ đọc. Query text chỉ xem với quyền thích hợp.
SELECT
    a.pid,
    a.usename,
    a.state,
    a.wait_event_type,
    a.wait_event,
    now() - a.xact_start AS transaction_age,
    pg_blocking_pids(a.pid) AS blocking_pids,
    left(a.query, 180) AS query_sample
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
ORDER BY a.xact_start NULLS LAST
LIMIT 30;
~~~

Chú ý:

- `pg_blocking_pids` trả về process IDs đang chặn; dùng kết hợp `pg_locks`, session owner và SQL text khi điều tra.
- `wait_event_type='Lock'` là một dấu hiệu; process có thể chờ I/O hoặc thứ khác, cần đọc `wait_event`.
- `query_sample` có thể chứa dữ liệu thật; không gửi nguyên văn ra kênh không được bảo vệ.
- Khi SQLSTATE `40P01` (deadlock) xảy ra, PostgreSQL hủy một transaction và app phải retry theo business contract.
- SQLSTATE `55P03` có thể xuất hiện khi `NOWAIT`/`lock_timeout` khiến không lấy được lock, **không có nghĩa deadlock**.

### 8.3. DDL lock queue cascade

Ví dụ một session giữ transaction đọc/ghi trên bảng `orders`, một migration chạy `ALTER TABLE orders ...` cần khóa mạnh và phải chờ. Những query tới sau có thể xếp hàng **sau DDL đang chờ**, dù bản thân query đó trước đây chạy song song bình thường.

Tài liệu RDS PostgreSQL năm 2026 mô tả hiện tượng này và đề xuất đặt `lock_timeout` ngắn cho DDL, thử lại có giới hạn trong cửa sổ bảo trì. Một **mẫu thử trong sandbox**:

~~~sql
-- Chỉ thực hành trên bảng sandbox, không chạy DDL này ở production.
BEGIN;
SET LOCAL lock_timeout = '500ms';
ALTER TABLE lab_orders ADD COLUMN note TEXT;
COMMIT;
~~~

Lệnh `SET LOCAL` có phạm vi transaction. Nếu lock không có trong 500 ms, PostgreSQL có thể hủy statement để tránh DDL đứng chặn một hàng dài; transaction lỗi phải ROLLBACK trước khi retry. Ngưỡng phải đo từ workload thực, không áp 500 ms cho mọi hệ.

**Đừng tự động `pg_terminate_backend` với autovacuum hoặc người dùng** khi chưa hiểu ảnh hưởng. Có thể dùng `pg_cancel_backend` cho câu query trong trường hợp được phê duyệt, nhưng hủy query/connection không thay thế sửa transaction hoặc DDL design.

### 8.4. Thống kê câu SQL của PostgreSQL

Nếu instance được cấu hình extension `pg_stat_statements` và account đủ quyền:

~~~sql
-- Chỉ có sau khi extension/tính năng được cho phép.
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time,
    rows,
    left(query, 180) AS normalized_sql
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
~~~

Tên cột/tính năng khác theo PostgreSQL version; phiên bản cũ dùng các tên như `total_time` thay vì `total_exec_time`. Nếu extension chưa bật, dùng RDS Logs/Slow Query Logs, engine metrics, `pg_stat_activity` và những tính năng DAS phù hợp. Không tự bật extension hay log tất cả SQL trên production khi chưa có kế hoạch overhead/bảo mật.

## 9. Slow SQL: tìm câu nào thật sự gây tải

### 9.1. Slow log của RDS MySQL không phải toàn bộ bức tranh

Trên RDS MySQL, các câu SQL vượt ngưỡng `long_query_time` có thể xuất hiện trong **Slow Query Logs** của RDS/DAS. Tài liệu RDS MySQL cập nhật 2026 mô tả giá trị mặc định thường là **1 giây** và có `log_queries_not_using_indexes` tùy cấu hình.

- `SQL template/digest` gom các câu cùng cấu trúc khác literal để tìm workload nặng.
- `Execution count`: Query 20 ms nhưng chạy 200.000 lần có thể tạo tải lớn hơn một query 5 giây chạy một lần.
- `Total execution time`: Tổng thời gian CPU/wait từ nhiều executions, giúp xếp hạng tối ưu.
- `Rows examined / rows sent`: Tỷ lệ rất lớn có thể gợi ý scan/filter không hiệu quả.
- `Lock wait time`: Phải tách wait khỏi scan/CPU; không phải mọi slow query cần index mới.
- `Top clients/users`: Nguồn nào phát sinh SQL, liên kết với release/batch.
- `Timestamps`: Time zone session/DB/system và thời điểm start/end có thể khác theo engine version.

**Các giới hạn:** Slow log chỉ ghi theo ngưỡng/cài đặt, có thể bị trễ, truncate SQL hoặc thiếu events trong tải cực cao. DAS SQL Explorer and Audit cung cấp dữ liệu chi tiết hơn ở edition hỗ trợ; không tự kết luận "không thấy slow SQL" nghĩa mọi truy vấn đều nhanh.

### 9.2. Đọc thời điểm và đơn vị đúng

Ví dụ một truy vấn chạy `900 ms` lặp 100 lần trong request; tổng DB wall time có thể nhiều giây dù không câu nào vượt `long_query_time=1s`. Ngược lại, nếu một query bị giữ 10 giây do MDL, thêm index cũng không giải quyết blocker.

Tài liệu RDS MySQL lưu ý thống kê slow log có thể dùng **seconds**, còn một số full SQL statistics dùng **milliseconds**. Không gộp biểu đồ khác đơn vị rồi so thẳng.

### 9.3. Truy vấn `EXPLAIN` đúng cách

Chạy trên DB test hoặc production trong phạm vi có quyền và giới hạn tải, ưu tiên `EXPLAIN` **không thực thi** để đọc ước lượng plan:

~~~sql
-- Đọc kế hoạch dự kiến, không chạy câu SELECT như một workload.
EXPLAIN
SELECT id, status, created_at
FROM orders
WHERE user_id = 42
ORDER BY created_at DESC
LIMIT 20;
~~~

Các trường cần xem: `type`, `possible_keys`, `key`, `rows`, `Extra` (ví dụ `Using filesort` hoặc `Using temporary`) hoặc plan JSON. Với query trên, có thể cân nhắc index phù hợp như `(user_id, created_at)` **sau khi đo selectivity, cardinality, tốc độ write và kích thước index**.

- `EXPLAIN ANALYZE` (MySQL 8.0, PostgreSQL) **thực sự chạy** câu query; có thể tốn thời gian, tài nguyên, giữ lock hoặc gây tác dụng phụ đối với DML. Không dùng trên query phá dữ liệu production để "xem plan".
- Query plan thay đổi theo bind parameters, statistics, table size, optimizer và cache; cần so plan của lúc tốt/xấu.
- Một index mới tăng overhead ghi, disk và DDL lock; review trước khi tạo.
- `ANALYZE TABLE`/`ANALYZE` có tác động đến statistics và tải; chỉ làm có kế hoạch, không phải lệnh chữa mọi query chậm.
- Không tự động chạy `OPTIMIZE TABLE`, rebuild index hoặc `ALTER TABLE` trên table lớn giữa sự cố nếu chưa biết lock/IO impact.

### 9.4. MySQL Performance Schema digest (nếu bật)

~~~sql
-- Đọc số liệu cộng dồn kể từ khi instrumentation/reset.
SELECT
    DIGEST_TEXT,
    COUNT_STAR AS calls,
    ROUND(SUM_TIMER_WAIT / 1000000000000, 2) AS total_seconds,
    ROUND(AVG_TIMER_WAIT / 1000000000, 2) AS avg_milliseconds,
    SUM_ROWS_EXAMINED,
    SUM_ROWS_SENT
FROM performance_schema.events_statements_summary_by_digest
WHERE SCHEMA_NAME = 'orders'
ORDER BY SUM_TIMER_WAIT DESC
LIMIT 20;
~~~

Đơn vị các timer trong Performance Schema thường là **picoseconds**; chia `10^12` để ra giây, `10^9` để ra mili-giây. View chỉ có dữ liệu nếu instrumentation có bật và có quyền; số liệu có thể bị giới hạn/reset/truncate theo cấu hình, không phải dữ liệu lịch sử vô hạn. Nếu instance không cho bật Performance Schema, dùng DAS/slow log và metrics có sẵn.

### 9.5. Phân loại slow SQL trước khi sửa

| Triệu chứng | Bằng chứng | Hướng khắc phục |
| --- | --- | --- |
| Scan nhiều rows, trả ít rows | `rows_examined≫rows_sent`, full scan | Index/predicate/query rewrite, partition khi hợp lý |
| Nhiều executions rất nhỏ | Calls cao, total time cao | Batch/N+1 fix, caching đúng semantics, giảm round trips |
| Sort/temp disk nhiều | `Using filesort`/temp table, IOPS | Composite index, phân trang, memory/plan tuning |
| Lock wait time cao | Blocking graph, CPU vừa/thấp | Rút ngắn transaction/DDL, lock order |
| DB CPU/IOPS sát giới hạn | RDS resource metrics cao | Giảm scan/requests, scale specification nếu cần |
| DB execution ổn nhưng app p95 cao | Pool pending/network spans | Hikari/pool/network/remote dependencies |
| Query chỉ chậm sau deploy | SQL digest/plan khác, data growth | Regression review, revert query/plan theo change |
| Read replica lag | Lag cao/reader overload | Workload routing, lag-aware reads, writer consistency |

Khi query tốn thời gian do lock, **tìm blocker trước**, không tự động tạo index. Khi query nhanh riêng lẻ nhưng request gọi 100 lần, **giảm số round trips** có thể hiệu quả hơn tăng DB size.

## 10. Phân rã latency: pool, network hay SQL?

Một HTTP request chậm có thể chờ **mượn connection**, **kết nối TCP/TLS**, **network round trips**, **lock**, **SQL execution** hoặc **đọc result set**. Hãy đo riêng từng phần.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Spring Boot
    participant P as Hikari pool
    participant N as VPC/TLS/DB proxy
    participant D as RDS
    C->>A: POST /orders
    A->>P: Borrow connection
    Note over P: Pool acquisition wait
    P-->>A: Connection available
    A->>N: JDBC execute
    N->>D: SQL
    Note over D: Lock wait, plan, CPU/IO
    D-->>A: Result
    A->>P: Commit/rollback + return connection
    A-->>C: Response
~~~

| Timeout | Cấp | Cần nhớ |
| --- | --- | --- |
| Hikari `connectionTimeout` | JVM pool | Thời gian chờ **mượn** connection, không phải SQL execution |
| Driver `connectTimeout` | TCP/JDBC | Thời gian thiết lập connection |
| Driver `socketTimeout` | Network read | Có thể hết thời gian khi DB/route chậm |
| Statement/query timeout | SQL client/DB | Thời gian chạy statement |
| MySQL `innodb_lock_wait_timeout` | InnoDB row locks | Khác tham số metadata `lock_wait_timeout` |
| PostgreSQL `lock_timeout` | PostgreSQL lock acquire | Khác `statement_timeout` |
| PostgreSQL `idle_in_transaction_session_timeout` | PostgreSQL transaction idle | Có thể cắt session giữ transaction lâu |
| ALB/HTTP/client timeout | End-to-end request | Có thể client bỏ cuộc dù DB vẫn đang chạy |

Thiết kế các timeout theo **SLO và retry budget**. Giảm timeout mà không có backoff/idempotency có thể làm tăng số request vô ích; tăng timeout để che lock có thể giữ connection đến hết pool.

### 10.1. Khi lỗi do endpoint/VPC/failover thay vì SQL

- Kiểm tra RDS event, primary/replica switchover, maintenance, network/SG/whitelist changes.
- Xác định app dùng đúng **private VPC endpoint** ở region/VPC có route phù hợp; không mở public database để xử lý tạm mà không đánh giá bảo mật.
- Kiểm tra DNS caching của JVM/containers, TLS truststore, chứng chỉ và credential rotation.
- Nếu qua DB proxy, phân biệt front-end client sessions và backend sessions; pooling có thể thay đổi session semantics.
- Kiểm tra request traffic retry/backoff sau failover, tránh toàn bộ Pod reconnect cùng một lúc.
- TCP connect thành công chưa chứng minh SQL/auth hợp lệ; dùng kiểm tra đọc đơn giản với quyền thấp từ vị trí mạng tương đương ứng dụng.

## 11. PolarDB, database proxy và các giới hạn engine

| Nền tảng | Điểm đặc thù |
| --- | --- |
| **ApsaraDB RDS MySQL** | `max_connections`, processlist, InnoDB locks, RDS/DAS metrics theo edition |
| **PolarDB for MySQL** | Cluster endpoint, writer và read-only nodes, proxy/pooling, Quick Diagnostics |
| **RDS PostgreSQL** | `pg_stat_activity`, `pg_blocking_pids`, SQLSTATE, autovacuum và PostgreSQL lock modes |
| **MySQL self-managed trên ECS** | Quyền OS/mysqld logs, filesystem, binlogs, tuning khác managed RDS |
| **Database proxy** | Session mapping/pooling ảnh hưởng theo dõi IP và prepared statements |

Theo tài liệu PolarDB tháng 8/2026, Quick Diagnostics cung cấp thông tin sessions theo user/source/database, transaction duration, query state và quản lý session. Một proxy dùng **transaction-level pooling** có thể giữ/pin backend connection trong những trường hợp dùng temporary tables, user variables hoặc session-level prepared statements; không tự thay session pooling như một cách "sửa SQL chậm".

**Các điều kiện cần kiểm tra:** DAS Lock Analysis/Performance Insight yêu cầu region/engine/edition/performance_schema phù hợp; `performance_schema.data_lock_waits` của MySQL 8 không tồn tại giống như vậy ở MySQL 5.7; Postgres không dùng InnoDB. Mọi câu SQL cần được lựa chọn theo engine/version.

## 12. Biện pháp giảm tải theo mức rủi ro

| Biện pháp | Khi phù hợp | Rủi ro cần quản trị |
| --- | --- | --- |
| Khoanh vùng và lấy evidence | Luôn luôn | Hạn chế SQL diagnostics nặng khi RDS đã quá tải |
| Hoãn batch non-critical | Một job giữ lock/đấu I/O | Cần checkpoint/resume; tránh mất công việc |
| Giới hạn API concurrency/retries | Retry storm, pool saturation | Có thể giảm throughput, cần giữ luồng quan trọng |
| Sửa pool budget/HPA | Tổng max connections các replica vượt DB budget | Pool quá nhỏ lại tăng pending |
| Rút transaction, giảm batch size | Row locks dài, DDL chặn | Bảo đảm transaction boundaries, idempotency |
| Tối ưu SQL/index | Rows scanned cao, slow query digest nặng | DDL có thể gây lock/write overhead/chi phí |
| DAS SQL throttling nếu hỗ trợ | Một SQL template gây tải lớn | Có thể làm chậm/chặn nghiệp vụ |
| Kết thúc **session cụ thể** | Blocker được xác minh, được phê duyệt | Rollback, retry storm, mất tiến độ batch |
| Scale RDS/đổi `max_connections` | Capacity giới hạn thực đã chứng minh | Memory, giá, cấu hình/failover |
| Restart/failover thủ công | Phương án cuối trong sự cố nghiêm trọng | Gây gián đoạn toàn dịch vụ, không sửa lỗi code |

Các hành động `KILL QUERY`/`KILL CONNECTION` của MySQL hoặc `pg_cancel_backend`/`pg_terminate_backend` của PostgreSQL phải theo **runbook DBA**, biết transaction sẽ bị ảnh hưởng và có approval. Dừng câu query không phải lúc nào cũng giải phóng toàn bộ khóa nếu transaction vẫn mở. Với transaction lớn, rollback có thể mất thời gian.

### 12.1. Ba kịch bản điển hình

**Kịch bản A — Server connection gần full, nhiều idle sessions.** Xem tổng pool budget (replicas × max), HPA events và `Sleep` sessions. Thử giảm `minimum-idle`/max pool hoặc batch concurrency sau kiểm thử; giữ DBA/admin headroom. Nếu query/lock vẫn chậm thì sửa gốc, không chỉ cắt pool.

**Kịch bản B — Một batch transaction chặn 100 requests.** Ghi blocker/transaction age, xác minh owner và data touched. Tạm ngăn batch mới, quyết định chờ/commit/rollback/terminate theo người phụ trách. Sau ổn định, chia transaction nhỏ hơn, thêm indexes hợp lý và đặt lock ordering.

**Kịch bản C — CPU/IOPS cao, SQL quét nhiều rows.** Thu SQL digest/plan và baseline, thử rewrite/index tại staging có data shape giống production, kiểm tra read/write tradeoff, rollout có maintenance policy và đo lại business SLO. Nếu RDS vẫn resource-saturated sau tối ưu, cân nhắc scale đúng bottleneck.

## 13. Dashboard và cảnh báo chủ động

| Tầng | Metric/cảnh báo | Lý do |
| --- | --- | --- |
| HTTP/business | 5xx, p95/p99, order success, payment flow, queue lag | Đo tác động tới khách hàng |
| HikariCP | Active, idle, pending, borrow latency, timeout count | Biết Pod nào bị cạn pool |
| DB connection | Threads_connected/active/max, by user/host, errors | Phân biệt server saturation và local pool |
| Locks | Waiters/blockers, transaction age, deadlocks, MDL waits | Phát hiện lock chain sớm |
| SQL | Slow log count, SQL digest total time, rows examined | Xếp hạng truy vấn gây tải |
| DB resources | CPU, memory, IOPS/storage, TPS/QPS, replication lag | Biết giới hạn công suất hoặc đọc replica bị trễ |
| Network/changes | TCP resets, failover, route/SG, HPA/release markers | Liên kết thời điểm lỗi và thay đổi |

Ví dụ **ngưỡng khởi tạo** cần hiệu chỉnh theo baseline:

- Connection utilization duy trì **70–80%** và tăng nhanh, kèm pending/5xx hoặc cạn headroom.
- Hikari pending kéo dài và borrow p95 tăng; không chỉ alert mỗi khi active=max một lần.
- Transaction tuổi quá yêu cầu của nghiệp vụ (ví dụ >30 giây) hoặc số waiters tăng liên tục.
- Deadlock rate cao hơn baseline sau một release.
- Slow SQL total time hoặc rows examined tăng trong khi QPS không đổi.
- CPU/IOPS đụng trần kèm p95 xấu; không tự coi CPU cao là sự cố khi SLO vẫn đạt.
- Lỗi JDBC/TLS/connect tăng đồng thời sau failover hoặc secret rotation.

Không có **một ngưỡng dùng chung** cho mọi RDS instance; phải tính traffic, engine, connection cap, nửa đêm/ngày cao điểm và độ trễ thu thập telemetry. Bảo vệ query text/literals trong SQL Explorer, processlist, traces, logs bằng redaction và RBAC.

## 14. Incident mẫu: pool hết do transaction giữ khóa

### 14.1. Timeline giả lập

| Thời điểm UTC+7 | Quan sát | Diễn giải |
| --- | --- | --- |
| 10:00 | Deploy mới, HPA 6 → 18 Pod | Upper bound connection tăng |
| 10:03 | Batch `settlement-reconcile` mở transaction UPDATE dài | Có thể tạo row locks |
| 10:05 | RDS 270/300 connections; CPU 55% | Không phải CPU saturation rõ ràng |
| 10:06 | Nhiều lock waits >15 giây | Có wait graph |
| 10:07 | Hikari active=max, pending tăng | Pool bị giữ connection |
| 10:08 | HTTP 5xx 8%, order p95 8 giây | Business impact nghiêm trọng |
| 10:10 | DBA xác minh blocker và tạm ngừng batch theo quy trình | Cần xét commit/rollback |
| 10:15 | Waits/pending giảm, order API phục hồi | Giả thuyết được củng cố |

Root cause không nên ghi đơn thuần "thiếu connection" khi evidence cho thấy **transaction batch giữ lock, pool bị cạn như hậu quả**. HPA pool budget lớn là **contributing factor**; không có cảnh báo transaction age là **detection gap**.

### 14.2. Biên bản incident

~~~yaml
# Dữ liệu giả lập; không phải API RDS/DAS.
incident_id: INC-20261129-ORDERS-DB
service: orders-api
database:
  engine: mysql
  product: ApsaraDB RDS
  instance_ref: rm-example-01
  region: ap-southeast-1
started_at: "2026-11-29T03:05:00Z"
evidence:
  server_connections: "270/300"
  db_cpu: "55%"
  long_transaction: "batch settlement-reconcile"
  active_pool: "at maximum on several pods"
  pending_pool: "increasing"
  lock_waits: "elevated"
hypothesis: "long UPDATE transaction blocks order writes"
mitigation: "pause batch; DBA-approved blocker resolution"
recovery_checks:
  - lock_waits_decrease
  - pending_pool_decrease
  - order_business_success
  - p95_and_5xx_within_slo
prevent:
  - small_idempotent_batch_transactions
  - HPA_connection_budget
  - lock_wait_and_transaction_age_alerts
status: pending_post_incident_review
~~~

Một incident record thật phải dẫn tới metrics snapshot, query digest đã che PII, release IDs, approved actions, người thực thi và bằng chứng phục hồi. Không coi trùng thời điểm là quan hệ nhân quả nếu chưa xác minh transaction/lock graph.

## 15. Bài thực hành: tạo và xử lý tình huống trong sandbox

**Mục tiêu:** Tái hiện lock wait, quan sát session và đọc `EXPLAIN` mà **không gây tác động lên production**. Chỉ sử dụng một RDS/ECS hoặc MySQL/PostgreSQL sandbox được phép, bảng giả, dữ liệu không nhạy cảm và account riêng. Nếu không có quyền tạo môi trường tính phí, phân tích mẫu logs/SQL/diagrams trên giấy; ghi `not_executed` cho thao tác chưa chạy.

### 15.1. Chuẩn bị

1. Một MySQL 8 sandbox hoặc môi trường test tương đương với ít nhất **hai sessions riêng** (Session A, Session B), quyền tạo bảng trong schema thử nghiệm.
2. App Spring Boot test sử dụng HikariCP hoặc một script tạo vài connections; **không** tăng request vào RDS production.
3. Có quyền xem `SHOW GLOBAL STATUS` và những performance-schema/sys views được phép; nếu không có, dùng ảnh minh họa/DAS console.
4. Đặt một `lab_id`, thời điểm UTC, owner, timebox 15 phút, script cleanup và budget cho tài nguyên cloud.
5. Ghi số liệu baseline: connections, QPS, CPU, lock waits, app p95, Hikari active/idle/pending. Không mở nhiều clients nếu instance test đang dùng chung.

### 15.2. Lab A — Tạo row lock wait trên MySQL

**Chỉ chạy trong schema sandbox**, không dùng tên bảng `orders` production. Chuẩn bị một bảng test nhỏ:

~~~sql
-- Chỉ chạy trên schema thử nghiệm có thể xóa; đây là DDL/DML có thay đổi.
CREATE TABLE lab_lock_orders (
    id BIGINT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    status VARCHAR(32) NOT NULL
) ENGINE=InnoDB;

INSERT INTO lab_lock_orders (id, user_id, status)
VALUES (1, 100, 'NEW'), (2, 100, 'NEW');
~~~

**Session A** giữ khóa trên row `id=1`:

~~~sql
START TRANSACTION;

UPDATE lab_lock_orders
SET status = 'PROCESSING'
WHERE id = 1;

-- Giữ transaction mở trong thời gian lab có kiểm soát.
SELECT CONNECTION_ID() AS session_a_id;
~~~

**Session B** ở terminal/connection khác cố cập nhật cùng row:

~~~sql
SET SESSION innodb_lock_wait_timeout = 3;
START TRANSACTION;

UPDATE lab_lock_orders
SET status = 'DONE'
WHERE id = 1;

-- Có thể nhận MySQL 1205 sau khoảng 3 giây.
-- Dù UPDATE lỗi, vẫn đóng transaction ở session này:
ROLLBACK;
~~~

Trong lúc B chờ, một người quan sát thứ ba (nếu có) hoặc RDS/DAS console có thể xem session/lock graph. Sau khi ghi bằng chứng, **Session A phải kết thúc**:

~~~sql
ROLLBACK;

-- Khi chắc chắn không còn transaction lab đang mở,
-- kiểm tra dữ liệu trong sandbox:
SELECT * FROM lab_lock_orders ORDER BY id;
~~~

**Bài học:** `UPDATE` ở B có thể fail vì row lock của A dù CPU database thấp; nếu B có nhiều requests tương tự, pool kết nối sẽ đầy vì các connection bị giữ trong lúc chờ. MySQL `innodb_lock_wait_timeout` tính cho các **InnoDB row lock waits** theo cấu hình; đây không phải giải pháp tổng quát cho metadata lock.

### 15.3. Lab B — Phân biệt deadlock với lock wait

**Không cần cố tạo deadlock hàng loạt.** Vẽ hai transaction giả định:

~~~text
Transaction A: UPDATE row 1 -> UPDATE row 2
Transaction B: UPDATE row 2 -> UPDATE row 1

Tại thời điểm cả hai giữ lock đầu và chờ lock thứ hai:
  A waits for B
  B waits for A  => cycle, database chọn victim.
~~~

Trên DB test, có thể chạy có kiểm soát bằng hai sessions nếu được phép, nhưng không cần thao tác này để đạt mục tiêu bài. Câu hỏi: vì sao MySQL 1213 khác 1205? Vì sao thứ tự khóa bản ghi nhất quán và retry transaction có idempotency làm giảm rủi ro?

### 15.4. Lab C — Truy vấn và index trong sandbox

Dùng bảng test `lab_lock_orders` của bước A. Trước khi thay index:

~~~sql
-- Chỉ đọc plan, không thực thi workload phân tích lớn.
EXPLAIN
SELECT id, status
FROM lab_lock_orders
WHERE user_id = 100
ORDER BY id DESC;

-- Chỉ sandbox: tạo index để so sánh plan.
CREATE INDEX idx_lab_lock_orders_user_id_id
ON lab_lock_orders (user_id, id);

EXPLAIN
SELECT id, status
FROM lab_lock_orders
WHERE user_id = 100
ORDER BY id DESC;
~~~

Với **bảng chỉ hai rows**, optimizer có thể chọn scan dù đã tạo index; đây là kết quả bình thường, không đủ để kết luận index vô dụng. Bài lab nhấn mạnh **đọc execution plan**, không phải ép optimizer chọn index. Nếu muốn đo performance, dùng dataset test đủ đại diện, giới hạn tải và so số lần thực thi/CPU/IO/latency.

### 15.5. Lab D — PostgreSQL lock wait (tùy chọn)

Trong một PostgreSQL sandbox riêng, tạo bảng `lab_pg_orders`, sau đó:

~~~sql
-- Setup trong test database:
CREATE TABLE lab_pg_orders (
    id BIGINT PRIMARY KEY,
    status TEXT NOT NULL
);
INSERT INTO lab_pg_orders VALUES (1, 'NEW');
~~~

**Session A:**

~~~sql
BEGIN;
UPDATE lab_pg_orders SET status = 'PROCESSING' WHERE id = 1;
-- Giữ giao dịch mở chỉ trong thời gian diễn tập.
~~~

**Session B:**

~~~sql
BEGIN;
SET LOCAL lock_timeout = '1000ms';
UPDATE lab_pg_orders SET status = 'DONE' WHERE id = 1;
-- Nhận SQLSTATE 55P03 khi không lấy được lock.
ROLLBACK;
~~~

Tại session quan sát, dùng `pg_stat_activity` và `pg_blocking_pids` ở mục 8, sau đó **ROLLBACK Session A**. Tránh để transaction lab mở vô hạn và kéo theo autovacuum bloat.

### 15.6. Lab E — Mô phỏng pool saturation

Không cần làm đầy RDS bằng hàng trăm connections. Trong một Spring Boot test environment:

1. Đặt pool `maximum-pool-size=2` chỉ trong **test profile** và dùng hai tác vụ giữ connection có timebox (hoặc mock JDBC test).
2. Gửi vài requests song song có deadline; theo dõi `hikaricp.connections.active`, `idle`, `pending` và timeout logs.
3. Kiểm tra DB `Threads_connected` vẫn có thể thấp hơn `max_connections` dù app báo timeout.
4. Thả connections, xác minh pending giảm và request phục hồi; không để test giữ transaction production.
5. Giải thích tại sao tăng pool từ 2 lên 100 **không phải giải pháp** nếu query đang bị lock/timeout.
6. Trả pool/config về test baseline, lưu kết quả không có credentials.

### 15.7. Ma trận kiểm thử

| ID | Dữ kiện | Kết luận/đáp ứng đúng |
| --- | --- | --- |
| T01 | MySQL 1040, connected gần max | Phát hiện server connection exhaustion |
| T02 | MySQL per-user limit, global còn slot | Không tự nâng global max |
| T03 | RDS 40% connections, Hikari pending tăng | Xác định local pool/busy connections |
| T04 | HPA replica tăng 3 lần, max pool không đổi | Tính lại global connection upper bound |
| T05 | Batch giữ lock, CPU thấp, HTTP timeout | Tìm blocker/transaction age thay vì scale CPU |
| T06 | MySQL 1205 | Lock wait timeout, không gắn nhãn deadlock |
| T07 | MySQL 1213 | Deadlock; chỉ retry business transaction có idempotency |
| T08 | MySQL MDL wait sau Flyway DDL | Điều tra DDL + transaction, không chỉ row lock view |
| T09 | Postgres `idle in transaction` lâu | Kiểm tra blockers và timeout policy |
| T10 | Postgres `40P01` vs `55P03` | Phân biệt deadlock và lock-not-available |
| T11 | SQL rows examined lớn nhưng rows sent thấp | Review plan/index/cardinality |
| T12 | App chậm, DB SQL time thấp | Đo Hikari borrow và network/external calls |
| T13 | Slow log không có query >1s, app p95 cao | Không coi là bằng chứng DB ổn toàn diện |
| T14 | RDS failover, mọi Pod reconnect cùng lúc | Kiểm tra DNS/backoff/pool lifecycle |
| T15 | Query đã được tối ưu nhưng 5xx không giảm | Tiếp tục kiểm tra pool/network/remaining dependencies |
| T16 | `KILL` blocker không có owner/approval | Không thực hiện; xin DBA xác minh |
| T17 | Lab kết thúc nhưng Session A chưa ROLLBACK | Lab không được coi PASS |
| T18 | RDS cost tăng sau scale, lỗi SQL vẫn còn | Không coi scale là RCA fix |

### 15.8. Tiêu chí nghiệm thu

- Có sơ đồ **request → pool → DB → locks/SQL** và bảng phân biệt các lỗi kết nối.
- Có output MySQL global status/processlist (hoặc dữ liệu mô phỏng), tính được ratio và pool upper bound.
- Có quan sát **waiter vs blocker** trong sandbox hoặc giải thích graph bằng bằng chứng mẫu.
- Phân biệt được row lock, metadata lock, deadlock, long transaction và tình huống query chậm thuần CPU/IO.
- Có `EXPLAIN` và giải thích vì sao một plan có thể khác giữa bảng nhỏ và bảng thực tế.
- Có ít nhất một dashboard/incident report với thời điểm, engine, app release, metrics và action owner.
- Có biện pháp giảm ảnh hưởng với mức rủi ro, rollback và kiểm tra order success; không sử dụng `KILL ALL`/restart mặc định.
- Có kết quả dọn lab: transaction rollback, test connections đóng, resource tạm không phát phí ngoài dự kiến.
- Nếu chưa thực thi, ghi `not_executed`, không tự tuyên bố dữ liệu/ứng dụng đã phục hồi.

## 16. Runbook theo triệu chứng để người trực sử dụng

### 16.1. Runbook C01 — `Too many connections` / lỗi pool

1. Xác định lỗi **server**, **per-user** hay **Hikari borrow timeout** qua error code và metrics.
2. Ghi max connections, Threads_connected/Running, user/host session counts, Hikari active/pending/total, Pod replicas và cron jobs.
3. Kiểm tra event failover/reconnect và lỗi auth/network trước khi đổi `max_connections`.
4. Nếu nhiều idle connections do scale, điều chỉnh pool budget/HPA/batch dưới phê duyệt.
5. Nếu active connections giữ lâu vì lock/SQL, chuyển sang L01/Q01; không tăng connections để che.
6. Đo lại connection utilization, timeout count, p95 và business success.
7. Ghi root cause, giới hạn future replicas × pool, headroom và cảnh báo.

### 16.2. Runbook L01 — Lock/deadlock tăng

1. Đối chiếu MySQL 1205/1213, PostgreSQL 40P01/55P03, MDL/row lock, số waiters.
2. Lấy blocker graph/transaction age và mốc DDL/batch; đọc dữ liệu nhạy cảm bằng quyền giới hạn.
3. Tạm giữ batch/DDL mới, **không** rollback production toàn diện.
4. DBA xác định owner và tác động dừng blocker; ưu tiên commit/rollback có kiểm soát theo nghiệp vụ.
5. Khi deadlock, app xử lý victim transaction và retry có giới hạn/idempotent.
6. Kiểm tra recovery: wait time, pending pool, p95, số giao dịch thành công.
7. Tạo corrective action: transaction duration, row ordering, DDL maintenance, indexes và tests.

### 16.3. Runbook Q01 — Slow SQL tăng

1. Chốt engine/version, time range, release/version, region và tính năng slow logs có sẵn.
2. Gom SQL digest theo **total execution time, count, scanned rows, lock time**, không chỉ một câu chậm nhất.
3. So SQL/server CPU/IOPS với pool/network metrics và lock waits.
4. Dùng `EXPLAIN` trên query được redaction, kiểm tra indexes/cardinality/join/limit.
5. Ưu tiên sửa query, batching, transaction và N+1; tạo index có review/DDL impact trong staging trước.
6. Nếu capacity thực thiếu, cân nhắc đổi spec hoặc chia tải đọc với consistency chính xác.
7. Đo baseline sau deploy: slow SQL rate, total DB time, latency p95, error budget và chi phí.

## 17. Phòng ngừa, chi phí và SLO hậu kiểm

| Giải pháp lâu dài | Mục tiêu | Trade-off |
| --- | --- | --- |
| Pool sizing theo tổng replica | Không cạn DB slots khi HPA scale | Pool quá nhỏ gây borrow wait |
| Transaction ngắn và tách remote calls | Ít lock/connection hold time | Cần outbox/saga/idempotency |
| Index hợp lý | Giảm scanned rows và IOPS | Tốn storage/IO write, DDL risk |
| Read routing/replicas | Giảm tải SELECT lên writer | Replication lag, read-your-writes |
| Backpressure/rate limit | Chặn overload và retry storm | Giảm peak throughput |
| DAS/SQL Explorer/ARMS | Xác định chính xác vấn đề | Edition/region, phí audit/log và retention |
| RDS scaling | Có thêm CPU/RAM/IO/connection headroom | Tăng giá, đổi cấu hình có thể gián đoạn |
| SLO và capacity test định kỳ | Phát hiện regression trước production | Cần sandbox và dữ liệu đại diện |

Sau incident, lưu những mục: **RCA được xác nhận**, change timeline, evidence retention, corrective actions có owner/date, test load/canary, rule cảnh báo và **hiệu quả chi phí**. Một RDS lớn hơn mà vẫn có transaction giữ khóa 20 phút không chứng minh tối ưu.

## 18. Những sai lầm phổ biến

1. Đồng nhất Hikari borrow timeout với MySQL server hết connection.
2. Coi mọi session `Sleep` là connection leak.
3. Tăng `max_connections` mà bỏ qua memory và upper bound replicas × pool.
4. Tăng Hikari pool để che SQL/transaction chậm, gây quá tải nhiều hơn.
5. Không tính batch/jobs/admin connections chung trên RDS instance.
6. Thấy CPU thấp rồi kết luận database khỏe, bỏ qua lock wait.
7. Coi lock wait timeout và deadlock là cùng một loại lỗi.
8. Retry tất cả SQL errors vô hạn, tạo trùng đơn hàng/thanh toán.
9. Chạy `KILL` hàng loạt hoặc reboot RDS như thao tác đầu tiên.
10. Xem blocker chỉ theo `TIME` mà không xem transaction age/owner.
11. Không điều tra MDL/DDL; chỉ quan sát InnoDB row lock views.
12. Chạy migration `ALTER TABLE` lớn vào giờ cao điểm mà không có lock timeout.
13. Sao chép cú pháp MySQL sang PostgreSQL hoặc ngược lại.
14. Chạy `EXPLAIN ANALYZE` trên DML production mà không biết nó **thực thi** câu lệnh.
15. Tạo index trực tiếp trên bảng lớn, không tính write overhead/DDL lock.
16. So seconds từ slow log với milliseconds từ full SQL statistics mà không đổi đơn vị.
17. Nghĩ slow log không có bản ghi thì mọi query đều nhanh.
18. Không đối chiếu endpoint private/public, DB proxy, DNS/TLS và failover.
19. Dùng một sample query làm bằng chứng, không nhìn total execution count.
20. Không đo Hikari pending/acquire time, chỉ nhìn `Threads_connected`.
21. Log raw SQL literals/connection strings chứa dữ liệu nhạy cảm.
22. Tắt monitoring/audit để giảm chi phí nhưng không còn bằng chứng RCA.
23. Ký resolved khi instance Running mà order success/p95 chưa phục hồi.
24. Không giảm bão retry hoặc job nguồn khiến sự cố tái diễn.
25. Kết thúc lab mà không rollback các transactions hoặc xóa test resources.

## 19. Tài liệu Alibaba Cloud và cơ sở dữ liệu tham khảo

Các khả năng RDS/DAS/PolarDB thay đổi theo **engine, version, edition, region và thời điểm**; luôn đối chiếu giao diện và quyền đang có trước khi chạy production:

- [ApsaraDB RDS — Too many connections](https://www.alibabacloud.com/help/en/rds/support/what-do-i-do-if-the-number-of-connections-to-an-apsaradb-rds-for-mysql-instance-reaches-the-upper-limit): chẩn đoán `ERROR 1040` và connection saturation.
- [ApsaraDB RDS MySQL — Modify max connections](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/modify-the-parameters-that-specify-the-maximum-number-of-connections-to-an-apsaradb-rds-for-mysql-instance): `max_connections`, `max_user_connections` và tác động bộ nhớ.
- [ApsaraDB RDS MySQL — Troubleshoot slow SQL](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/troubleshoot-slow-sql-statements-on-an-apsaradb-rds-for-mysql-instance): phân biệt capacity, lock, query và network.
- [ApsaraDB RDS MySQL — Slow log analysis](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-slow-query-analysis-feature-for-an-apsaradb-rds-for-mysql-instance): ngưỡng log, SQL templates, rows examined và retention.
- [ApsaraDB RDS MySQL — SQL Explorer and Audit](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-sql-explorer-and-audit-feature-on-an-apsaradb-rds-for-mysql-instance): audit log, data sources, DAS Enterprise prerequisites.
- [DAS — Other lock analysis](https://www.alibabacloud.com/help/en/das/user-guide/other-lock-analysis): row/transaction blocking và metadata lock graph.
- [DAS — Deadlock analysis](https://www.alibabacloud.com/help/en/das/user-guide/deadlock-analysis-1): recent/full deadlocks, engine and edition limits.
- [DAS — Performance Insight](https://www.alibabacloud.com/help/en/das/user-guide/performance-insight-8): MySQL performance_schema, SQL digests và supported engines.
- [DAS — Slow query logs](https://www.alibabacloud.com/help/en/das/user-guide/slow-query-logs-1): MySQL slow query log trong DAS.
- [PolarDB for MySQL — Quick Diagnostics/Session Management](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/session-management): user/source/session state và diagnostics.
- [PolarDB for MySQL — Connection pools](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/connection-pools): session/transaction pooling và giới hạn.
- [PolarDB for MySQL — Performance Insight](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/performance-insight): phân tích active sessions/SQL performance.
- [ApsaraDB RDS PostgreSQL — View logs](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/view-the-logs-of-an-apsaradb-rds-for-postgresql-instance): PostgreSQL errors/slow logs.
- [ApsaraDB RDS PostgreSQL — DDL lock and timeout](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/rds-postgresql-second-level-field-ddl-best-practice): DDL lock cascade và timeout.
- [ApsaraDB RDS PostgreSQL — Development and O&M recommendations](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/development-and-o-and-m-recommendations-for-apsaradb-rds-for-postgresql): transaction safety, lock timeout, explain.
- [MySQL 8.0 — Performance Schema lock tables](https://dev.mysql.com/doc/refman/8.0/en/performance-schema-lock-tables.html): các bảng metadata/data locks.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): `pg_stat_activity`, `pg_stat_statements`, lock views.
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP): pool sizing, timeouts, maxLifetime, leak detection.


