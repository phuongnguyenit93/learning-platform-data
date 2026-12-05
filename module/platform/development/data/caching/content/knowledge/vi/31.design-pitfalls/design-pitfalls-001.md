# Dùng cache để che truy vấn chậm chưa được đo đạc

> **Chương:** Lỗi thiết kế  
> **Module:** DATA_CACHING

Một nhóm phát triển nhận phản ánh màn hình đơn hàng thường mất hơn một giây để tải. Họ chưa kiểm tra SQL, số truy vấn phát sinh, connection pool hay thời gian serialization, nhưng lập tức thêm `@Cacheable` với TTL 30 phút. Trong demo, request thứ hai chỉ mất 12 ms, dashboard hiển thị hit rate 96% và nhóm tuyên bố đã khắc phục hiệu năng. Đến ngày khuyến mãi, một đợt deploy làm Caffeine L1 của các pod lạnh, Redis lại bị eviction vì thiếu bộ nhớ. Hàng nghìn request đồng thời chạy lại **truy vấn chưa từng được đo**, database cạn kết nối, p99 tăng vọt; một số khách hàng còn thấy trạng thái đơn hàng cũ vì TTL quá dài.

Vấn đề không phải cache luôn xấu. Vấn đề là **dùng cache để che một truy vấn chậm chưa được quan sát và hiểu nguyên nhân**, dẫn tới quyết định kỹ thuật dựa trên phần trăm HIT thay vì chi phí thật của đường đọc, độ mới dữ liệu và hành vi khi cache MISS. Cache giảm số lần cần tính lại hoặc truy vấn nguồn, không phải phép màu tối ưu bản thân SQL. Nếu source query đang sai kế hoạch thực thi, ORM thực hiện N+1, chờ lock hoặc bị bottleneck ở network/connection pool, cache có thể giảm triệu chứng trong một số thời điểm nhưng làm nguy cơ outage khó thấy hơn.

Bài **“Dùng cache để che truy vấn chậm chưa được đo đạc”** thuộc chương **Lỗi thiết kế** của module **DATA_CACHING**. Module tập trung thiết kế cache để giảm độ trễ và tải nguồn mà vẫn kiểm soát **tính đúng đắn, độ mới, dung lượng**; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán, Caffeine, Redis, Spring Cache và đo hiệu quả. Câu hỏi nền tảng của bài là **“Đã đo đúng nút thắt trước khi quyết định cache chưa?”**

Các ví dụ Java, SQL, số liệu và SLO là **giả định sư phạm**, không phải benchmark hệ thống thực. Câu lệnh đo chính xác phụ thuộc database, JDBC driver, Spring Boot, Caffeine/Redis và môi trường. Đừng chạy truy vấn đo tải hoặc `EXPLAIN ANALYZE` trên production nếu chưa đánh giá chi phí và ảnh hưởng vận hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện anti-pattern **cache-first without baseline** và phân biệt giảm độ trễ quan sát được với sửa nguyên nhân truy vấn chậm.
2. Đo **response time, SQL latency, query count, CPU/IO, lock wait, pool wait, serialization và network time** theo từng đoạn.
3. Tạo baseline **cache disabled/cold/hot** có traffic, dataset, concurrency và parameters tương đương.
4. Đọc `EXPLAIN`/`EXPLAIN ANALYZE` và thống kê truy vấn để đặt giả thuyết về index, join, sort, cardinality và N+1.
5. Phân biệt SQL plan, ORM, connection pool, network, contention và data skew.
6. Tính L1 Caffeine/L2 Redis/source QPS, độ trễ MISS và tác động khi HIT giảm.
7. Quyết định khi nào **tối ưu SQL**, khi nào **cache**, và khi nào cả hai hoặc không cái nào.
8. Thiết kế A/B/canary đo **đúng dữ liệu, hit rate có điều kiện, p95/p99, DB load, memory và chi phí**.
9. Kiểm thử stampede, TTL, eviction, lỗi Redis, replica lag và warm-up khi truy vấn nguồn đắt.
10. Lập checklist và runbook để tránh che một nguồn chậm chưa đo.

## 2. Anti-pattern hấp dẫn như thế nào?

Một triển khai thường gặp:

~~~java
@Cacheable(cacheNames = "orderList", key = "#customerId")
public List<OrderView> getOrders(long customerId) {
    return orderRepository.findOrdersWithItems(customerId);
}
~~~

Test thủ công:

~~~text
GET /customers/42/orders lần đầu:  1.240 ms (MISS)
GET /customers/42/orders lần hai:     12 ms (HIT)
GET /customers/42/orders lần ba:      10 ms (HIT)
~~~

Nhóm nhìn request thứ hai và kết luận “tăng tốc hơn 100 lần”, nhưng chưa biết:

- Một MISS thực hiện **bao nhiêu SQL statements**?
- Query có quét bảng lớn, join sai hoặc ORM N+1 không?
- Khi trạng thái đơn hàng đổi, cache key có invalidate đúng không?
- Entry size/cardinality có gây Redis eviction/heap pressure không?
- Redis down, L1 cold, TTL wave hoặc release đổi namespace thì DB chịu bao nhiêu tải?
- Các HIT còn phải kiểm quyền/tenant và source version ở đâu?

Đây là **thành công của cache HIT path**, không phải bằng chứng source query đã được tối ưu.

## 3. Định nghĩa bài toán hiệu năng trước khi thêm cache

Một yêu cầu “endpoint chậm” chưa đủ để quyết định công cụ. Cần mục tiêu kiểm chứng được:

~~~text
Workload: GET /orders?customerId=...&state=...
Traffic: 2,500 requests/s giờ cao điểm.
Dataset: 15 million orders, tenants phân bố không đồng đều.
API SLO: p95 <= 200ms, p99 <= 500ms.
Source DB safe budget: 1,200 query executions/s for endpoint.
Consistency: sau PUT phải đọc thấy v mới theo contract.
Correctness: không cross-tenant, view không stale quá 10s.
~~~

Số liệu trên là **giả định**; không dùng một TTL/p99 mặc định cho mọi hệ thống.

| Câu hỏi | Ví dụ trả lời | Vì sao quan trọng |
| --- | --- | --- |
| Chậm ở percentile nào? | p99 2.1s, p50 50ms | Tail có thể do contention |
| Traffic mix nào? | 80% hot customers | Hit rate dễ đẹp giả |
| Request nào chậm? | Orders có nhiều items | N+1 / row explosion |
| Dataset lớn đến đâu? | 15M rows; tenants skew | Query plan lệch |
| Độ mới bắt buộc? | PUT xong phải thấy status mới | Invalidation có chi phí |
| Ai chịu MISS? | Shared Postgres replica | Cold-start overload |
| Query có thật sự chậm? | DB 18ms, JSON 600ms | Cache SQL không chữa serialization |

Nếu chưa biết câu trả lời, hãy bắt đầu từ **instrumentation và baseline**, không phải TTL.

## 4. Sơ đồ thời gian của request

~~~mermaid
flowchart LR
    HTTP[HTTP request] --> AUTH[Auth/tenant gate]
    AUTH --> L1{Caffeine L1}
    L1 -->|HIT| RESP[Serialization + response]
    L1 -->|MISS| L2{Redis L2}
    L2 -->|HIT| RESP
    L2 -->|MISS| POOL[DB pool wait]
    POOL --> SQL[SQL execute + fetch]
    SQL --> MAP[ORM mapping and DTO]
    MAP --> PUT[Cache put]
    PUT --> RESP
~~~

Thời gian client thấy gần đúng:

\[
T_{\mathrm{request}}
=T_{\mathrm{auth}}+T_{\mathrm{cache}}
+T_{\mathrm{pool\ wait}}+T_{\mathrm{source}}
+T_{\mathrm{mapping}}+T_{\mathrm{serialization}}+T_{\mathrm{network}}
\]

Các phần chỉ cộng nếu chúng thuộc **đường thực thi**, và span async/nested có thể chồng lắp. Không cộng nested span duration hai lần.

~~~text
API response p99               = 920ms
Redis GET                      =   3ms
Waiting DB connection          = 680ms
Actual SQL execution           =  40ms
ORM/DTO + JSON serialization   = 110ms
Other                          =  87ms
~~~

Trong ví dụ, phần lớn tail nằm ở **pool wait**, không phải bản thân SQL execution. Tối ưu index có thể giúp nhưng không được nói “SQL mất 920ms” chỉ nhìn endpoint duration.

## 5. Số đo tối thiểu trước khi quyết định

| Lớp | Metric | Câu hỏi |
| --- | --- | --- |
| API | Requests/s, p50/p95/p99, errors, payload | Khách hàng chậm khi nào? |
| Cache | L1/L2 hit/miss/error, load, entry age | Tránh nguồn được bao nhiêu? |
| Pool | Active/idle/pending, acquisition time | Chờ connection chiếm tail? |
| SQL | Query count/request, duration, rows scanned/returned | Câu nào đắt? |
| DB | CPU, buffer/IO, temp spill, locks | Resource nào nghẽn? |
| ORM | N+1, lazy-load, mapping time | Mỗi request chạy bao nhiêu queries? |
| Serialization | JSON encode bytes/duration | Payload quá lớn? |
| Network | RTT, bytes, timeouts | Remote hop chiếm thời gian? |
| Consistency | Stale reads, sourceVersion, lag | HIT có đúng dữ liệu? |
| Chi phí | Memory, CPU/GC, Redis egress, DB capacity | Cache chuyển chi phí đi đâu? |

Một SQL 2ms chạy 200 lần trong một request vẫn làm request chậm và tăng DB load. Thêm cache che hot requests nhưng không xử lý N+1 khi MISS.

## 6. Baseline tối thiểu có ba trạng thái

~~~text
A. Uncached baseline: source path chạy thật, không L1/L2.
B. Cold-cache workload: L1/L2 chưa warm.
C. Warm-cache workload: hot-key mix như production.

Nếu đa tầng:
D. L1 cold, L2 warm -> đo Redis/network cost.
E. L1 warm, L2 cold -> kiểm local HIT và freshness.
F. Redis unavailable -> bounded fallback/source budget.
G. Rolling deploy, key schema change -> cold-start wave.
~~~

### Điều kiện so sánh công bằng

- Cùng dataset, indexes, pool và database configuration.
- Cùng hot/cold distribution, concurrency, request rates, payload sizes.
- Cùng parameters SQL cho tenants lớn/nhỏ, time ranges rộng/hẹp.
- Biết DB buffer cache warm hay cold, tách khỏi application cache.
- Giữ auth/version checks, không bỏ kiểm soát đúng đắn để lấy số đẹp.
- Báo p50/p95/p99 và sample/window, không chỉ average vài requests.
- Ghi background load, test environment và measurement overhead.

**Không xóa production cache** để tạo baseline một cách tùy tiện. Dùng traffic replay cô lập, shadow read có ngân sách, hoặc canary nhỏ với source permits.

## 7. Đo query thực sự mà ứng dụng đang gửi

ORM có thể tạo SQL khác câu developer tự chạy tay. Bắt đầu từ:

1. Tracing endpoint xác định repository method thực chạy.
2. Capture SQL shape bằng JDBC instrumentation có bảo vệ parameters nhạy cảm.
3. Ghi statement count/request và transaction.
4. Normalize query fingerprint thay vì log raw PII.
5. Ghi DB engine/schema/statistics/bind behavior.
6. Xếp top statements theo **total time, frequency, p95, buffer reads**.
7. Lấy cả mẫu chậm và mẫu phổ biến, không chỉ một outlier.

Tránh bật full SQL bind logging trên production không kiểm soát: dữ liệu đơn hàng/customer IDs có thể nhạy cảm, log đồng loạt cũng tạo I/O overhead. Dùng sampling/redaction theo policy.

## 8. Ưu tiên truy vấn theo tổng chi phí, không chỉ truy vấn chậm nhất

Giả sử có ba normalized statements:

| Query | Calls/s | Mean DB time | Tổng thời gian DB mỗi giây (ước tính) |
| --- | ---: | ---: | ---: |
| Q1: load order summary | 800 | 15ms | 12.000ms |
| Q2: search high-cardinality tenant | 10 | 600ms | 6.000ms |
| Q3: small lookup | 3.000 | 1ms | 3.000ms |

Một truy vấn Q2 600ms có thể là vấn đề tail latency cần sửa, nhưng Q1 15ms chạy 800 lần/s tạo **tổng DB execution time** lớn hơn. Đây là một thước đo tải, **không trực tiếp tương đương CPU cores** do thời gian chờ I/O/locks và parallel execution.

Đừng chỉ lấy top 10 query theo max duration. Nên xem ít nhất:

- **Total execution time** (frequency × cost) để ưu tiên sức chứa.
- **p95/p99/query variance** để ưu tiên tail latency.
- **Rows scanned/returned, buffer hits/reads, temp files** để tìm nguyên nhân.
- **Lock waits và pool waits** để biết query bị chờ hay đang tốn CPU.
- **Callsite/tenant/parameter distributions** để tránh optimize sai nhóm.

Nếu một query 15ms đã đủ nhanh nhưng chạy không cần thiết do N+1, sửa call pattern có thể hiệu quả hơn đặt cache trước nó.

## 9. PostgreSQL: thống kê query trước khi bật cache

Một cách tiếp cận khi dùng PostgreSQL là `pg_stat_statements` nếu extension và cấu hình được quản trị cho phép:

~~~sql
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time,
    rows,
    shared_blks_hit,
    shared_blks_read
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
~~~

Tên cột/tính năng tùy PostgreSQL và extension version. Kết quả là **aggregate từ khoảng thống kê**, không phải p99 per-request. `queryid`/normalized text được dùng để điều tra query shape nhưng không luôn đủ phân biệt các parameter skew khác nhau. Không mặc định extension đã enabled; nếu không có, dùng database telemetry/tracing khác được phê duyệt.

### Điều cần hỏi trước khi đọc số

1. Counter đã tích lũy từ mốc nào? Có reset/restart giữa kỳ không?
2. Phần trăm traffic nào thực sự gọi query này, không bị cache HIT chặn?
3. Query có nhiều SQL shapes chỉ khác bind values/tenant không?
4. Một application request gọi một normalized statement bao nhiêu lần?
5. Các counters bao gồm môi trường/background jobs nào?

Đặc biệt sau khi thêm cache, số calls có thể giảm mạnh; **không được kết luận bản thân SQL nhanh hơn chỉ vì total time giảm**.

## 10. Đọc query plan có trách nhiệm

Ví dụ truy vấn danh sách đơn hàng:

~~~sql
SELECT id, customer_id, status, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND customer_id = :customer_id
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

Trên môi trường dữ liệu/khối lượng thử nghiệm tương đồng, kiểm:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, customer_id, status, created_at, total_amount
FROM orders
WHERE tenant_id = 101
  AND customer_id = 42
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

**Chú ý:** `EXPLAIN ANALYZE` **thực sự thực thi truy vấn**. Với `SELECT` lớn có thể đọc nhiều dữ liệu và tốn tài nguyên; với câu lệnh thay đổi dữ liệu, rủi ro side effects cao hơn. Chỉ chạy ở môi trường phù hợp, có timeout/quyền được cấp, không dùng nó như câu lệnh “chỉ xem” vô hại trên production.

Đọc kế hoạch theo câu hỏi, không theo cảm tính:

- `Seq Scan` có thực sự đọc quá nhiều rows so với selectivity, hay sequential scan là lựa chọn rẻ đúng?
- `Index Scan` có fetch hàng nghìn tuples ngẫu nhiên và gây random IO không?
- `Sort` có lượng rows lớn, dùng memory hay spill disk?
- `Nested Loop` có inner scan lặp quá nhiều lần?
- Estimated rows khác actual rows bao xa? Có cần cập nhật statistics/đánh giá data skew?
- `shared_blks_read` tăng vì I/O thật hay chỉ buffer cache chưa warm?
- Planning time, execution time và network/fetch/ORM mapping time được tách thế nào?

**Không mặc định một `Seq Scan` là lỗi.** Trên bảng nhỏ hoặc query trả phần lớn rows, sequential scan có thể rẻ hơn index. Mục tiêu là so **độ trễ và tài nguyên dưới workload thật**, không “bắt mọi query dùng index”.

## 11. Index phù hợp truy vấn trước khi tăng TTL

Với mẫu filter theo tenant và customer, sort theo thời gian/id, có thể đánh giá composite index:

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_tenant_customer_created
ON orders (tenant_id, customer_id, created_at DESC, id DESC);
~~~

Đây là **ứng viên**, chưa phải khuyến nghị áp ngay. Phải xét:

- Existing indexes đã bao phủ chưa?
- Filtering/sorting/`LIMIT` có hợp với index key order không?
- Tenant lớn và nhỏ có statistics/plan khác không?
- Index có tăng write amplification, storage, VACUUM/maintenance cost không?
- Query chọn nhiều cột có cần heap fetch nhiều không?
- `CONCURRENTLY` có hạn chế transaction/lock và thời gian build riêng; cần migration plan.

Một test tốt đo lại `EXPLAIN (ANALYZE, BUFFERS)` trên nhiều parameter đại diện **trước và sau index**, p95/p99 source và DB resource sử dụng. Đừng sửa “truy vấn chậm” bằng index trước khi xác định query thật và plan thật, cũng đừng che query chưa đo bằng cache.

## 12. Offset pagination và query làm nhiều việc vô ích

Một pattern:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
OFFSET 50000
LIMIT 50;
~~~

Nhiều engine vẫn phải đi qua rất nhiều rows để bỏ 50.000 entries. Cache page 1 có thể HIT cao, nhưng user mở page rất sâu vẫn chậm. Với UX cho phép cursor:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND (created_at, id) < (:cursor_created_at, :cursor_id)
ORDER BY created_at DESC, id DESC
LIMIT 50;
~~~

Keyset pagination yêu cầu **ordering ổn định**, cursor đúng tuple/order, handling cho nulls/timezones và policy cho snapshot/concurrent inserts. Không phải thay thế trực tiếp offset trong mọi use case (ví dụ nhảy đến page số bất kỳ). Nhưng nếu query slow do deep pagination, chỉ cache các pages nóng **chưa sửa chi phí đường đọc ít hit**.

### Điều phải đo

- p95 cho trang đầu **và** trang sâu.
- Số rows engine duyệt, sort/temporary spill.
- Thời gian mapping/response payload.
- Query plan của tenant có 100 orders và tenant có hàng triệu orders.
- Correctness của pagination khi INSERT/DELETE giữa các lần GET.

## 13. ORM N+1: cache che vòng lặp chứ không sửa nó

Ví dụ code tải 50 orders, sau đó lazy load items của từng order:

~~~java
List<Order> orders = orderRepository.findTop50ByTenantId(tenantId);
for (Order order : orders) {
    long itemCount = order.getItems().size();
    // Một lazy-load query cho mỗi order nếu collection chưa được load.
}
~~~

Nếu ORM thực hiện 1 query lấy orders và 50 queries lấy items, đó là **N+1** (thực tế phụ thuộc fetch strategy và persistence context). Cache cả response list khiến các HIT không chạy vòng lặp, nhưng mỗi MISS vẫn tạo 51 statements.

Các hướng cải thiện cần đo:

- Projection đúng trường cần hiển thị, tránh tải full entity graph.
- Batch fetching hoặc query tải items theo tập order IDs.
- Join fetch có kiểm soát với nguy cơ row multiplication/pagination.
- Aggregate query nếu màn hình chỉ cần count/tổng.
- Đảm bảo `open-in-view`/lazy loading không làm phát sinh query trong JSON serialization.

Không mặc định join fetch luôn nhanh: một order với 1.000 items có thể làm result set và memory phình lên. **Test SQL count và số rows/bytes**, không chỉ thời gian trả HTTP.

## 14. Khi nào query chậm vì lock, pool hay network?

Không phải mọi span `repository.findOrders` mất 500ms đều là execution plan xấu:

| Nút thắt | Dấu hiệu | Cách kiểm |
| --- | --- | --- |
| JDBC pool wait | Pending connections, acquisition p99 cao | Pool instrumentation, thread traces |
| Row/table lock wait | DB wait events/blocked sessions | Lock view, transaction timeline |
| Disk I/O | Read latency, block reads, cache misses | DB storage/buffer metrics |
| Query plan | Rows scanned, sort/joins tốn CPU/IO | EXPLAIN + representative binds |
| Network | RTT, throughput, retries/timeouts | Client/DB network traces |
| ORM mapping | DB execution ngắn, result conversion dài | CPU profiler/JFR, allocation |
| JSON serialization | DB query nhanh, response encode dài | Request spans + payload bytes |
| Application thread pool | Queue, executor saturation | Pool queue/active metrics |

Nếu pool wait là bottleneck do có quá nhiều concurrent source loads, **tăng pool size không nhất thiết chữa được**; database có thể đã quá tải. Cần kiểm nguồn tạo concurrency, query duration và throughput capacity trước khi tăng giới hạn.

## 15. Định lượng hai tầng L1 Caffeine và L2 Redis

Gọi:

- \(Q\): requests/s đến read adapter.
- \(h_1\): L1 hit probability.
- \(h_2\): L2 hit probability **có điều kiện** request đã L1 miss và thực sự lookup Redis.
- \(S\): source loader executions trên một L2 MISS, trước khi tính request coalescing/retries.
- \(t_1,t_2,t_s\): thời gian L1, L2 và source cho một lần gọi trong mô hình đơn giản.

Với \(S=1\) và mọi L1 MISS đều đi qua L2:

\[
Q_{\mathrm{source}}\approx Q(1-h_1)(1-h_2)
\]

\[
Q_{\mathrm{Redis\ GET}}\approx Q(1-h_1)
\]

Với latency tuần tự không chồng lắp, average gần đúng:

\[
\mathbb{E}[T_{\mathrm{lookup}}]\approx
t_1+(1-h_1)t_2+(1-h_1)(1-h_2)t_s
\]

Đây là **kỳ vọng của phần lookup path**, không phải công thức tính p99 hoặc toàn bộ HTTP response. Nó bỏ qua queue contention, retry, serialization, cache PUT và các source reads bắt buộc (ví dụ current auth check). Nếu các nhánh có fan-out khác nhau, phải đo model thực thay vì áp công thức đơn giản.

### Ví dụ tính source load

~~~text
Traffic Q             = 5,000 GET/s
Caffeine L1 hit       = 80%
Redis conditional hit = 90%
Normal source loads   = 5,000 * 0.20 * 0.10 = 100/s
Redis GET             = 5,000 * 0.20 = 1,000/s
~~~

Nếu Redis rỗng trong lúc L1 còn hit 80%, source có thể lên **1.000/s**. Nếu L1 cũng cold, source có thể tới gần **5.000/s** trước coalescing/source permits. Cùng một SQL chậm, cache chỉ trì hoãn lúc database phải trực tiếp đối mặt với nó.

## 16. Hit rate 98% vẫn không cứu p99

Giả định latency sau khi chuẩn hóa:

~~~text
98% requests HIT: 15ms
2% requests MISS: 800ms
~~~

Average:

\[
\overline T=0.98\times15+0.02\times800=30.7\ \mathrm{ms}
\]

Nhìn average 30,7 ms hoặc p95 15 ms, có vẻ rất tốt. Nhưng **p99 nằm trong nhánh 2% MISS**, nên với phân bố hai điểm giả định này p99 là khoảng 800 ms. Trong dữ liệu thực, p99 của tổng hỗn hợp phụ thuộc phân bố latency của từng nhánh và lưu lượng; **không được tính p99 bằng trung bình có trọng số các p99**.

### Đọc đúng dashboard

- Đo **p95/p99 của HIT và MISS riêng**, bên cạnh overall.
- Đo p99 theo tenant, key cardinality và query parameter classes.
- Nếu MISS có tần suất 2%, phải xem p99 tổng, không chỉ p95.
- Khi hit rate sụt từ 98% xuống 90%, nhóm MISS tăng từ 2% lên 10%, source load **gấp năm** ở cùng Q nếu không thay đổi coalescing.
- Rất nhiều alerts dựa vào average/hit rate sẽ phát hiện chậm khi tail đột ngột xấu.

## 17. Cache chuyển tải nguồn thành rủi ro phụ thuộc HIT

Một thiết kế vận hành bền vững cần trả lời:

> Nếu Caffeine và Redis đều không dùng được trong một khoảng, database có đủ năng lực chịu tải hợp lý, hay ứng dụng phải chủ động từ chối bớt requests?

Nếu không có câu trả lời, việc nâng hit rate từ 95% lên 99% chỉ làm hệ thống **phụ thuộc cache mạnh hơn**. Ngay cả cache tốt vẫn có cold starts, eviction, permission/namespace change, capacity limits, maintenance và những lần lỗi mạng.

### Mô hình stress

| Trạng thái | \(h_1\) | \(h_2\) | Q=5.000/s → nguồn |
| --- | ---: | ---: | ---: |
| Bình thường | 0,80 | 0,90 | 100/s |
| Redis cold | 0,80 | 0 | 1.000/s |
| Một nửa L1 HIT mất | 0,40 | 0,90 | 300/s |
| Cả hai cold | 0 | 0 | 5.000/s |

Nếu DB safe budget là **600 source loads/s**, hai tình huống cuối với Redis cold có thể vượt ngưỡng rất xa. Chọn **local/cluster-wide rate limits, concurrency bulkheads, bounded queue, selective warm-up hoặc load shedding** trước khi tin cache có thể bảo vệ nguồn tuyệt đối.

## 18. Kiểm thử cả nguồn đã tối ưu và chưa tối ưu

Giả định source query trước sửa là 700 ms, sau sửa 60 ms. Cùng source rate 600 calls/s:

~~~text
Before: avg 700ms per source call → ~420 in-flight calls
After:  avg  60ms per source call → ~36 in-flight calls
~~~

Đây là áp dụng gần đúng **Little's Law** \(L=\lambda W\) trong hệ ổn định: số in-flight trung bình bằng throughput × thời gian service/response tương ứng. Không dùng các số này trực tiếp làm DB connection pool size; query mix, parallelism, lock waits, variance và giới hạn tải phải được benchmark.

Khi query nguồn nhanh hơn, cold-cache behavior thường bền vững hơn. **Cache và source optimization có thể cộng hưởng**: source vẫn là fallback, Caffeine/Redis giảm tải thường ngày, còn sửa query giảm chi phí khi MISS.

### Không đồng nhất “giảm thời gian DB” với “giảm DB CPU”

Một query bị chặn lock 700 ms có thể không dùng 700 ms CPU. Một query 60 ms chạy parallel workers có thể dùng nhiều CPU hơn 60ms trên một core. Phải đo DB CPU/IO/wait categories và total resource consumption, không chỉ quy mọi latency thành CPU.

## 19. Cache không sửa sai cấu trúc key hay query semantics

Thêm:

~~~java
@Cacheable(cacheNames = "customerOrders", key = "#customerId")
public List<OrderView> find(long tenantId, long customerId) {
    return repository.findByTenantAndCustomer(tenantId, customerId);
}
~~~

Key trên **bỏ tenant**, có nguy cơ cache HIT giá trị của tenant khác khi customer ID trùng. Một kết quả nhanh nhưng rò dữ liệu **không phải cải thiện**.

Query khác có thêm currency/locale/filter/page/sort, nhưng cache key chỉ theo customer ID cũng có thể trả dữ liệu logic sai. Trước khi đo hit rate, kiểm **tính xác định của kết quả theo input, authorization scope, source snapshot/version**.

### Đừng tối ưu SQL chậm bằng cache key ngày càng rộng vô tội vạ

Key gồm toàn bộ request JSON có thể tạo cardinality cực cao, giảm hit rate, tăng memory và không giảm source load. Dùng canonical key theo fields có ảnh hưởng tới result và đánh giá hot-key distribution. Không đưa raw PII/token vào Redis key/log để tăng khả năng debug.

## 20. TTL dài có thể biến kết quả sai thành “nhanh”

Ví dụ trạng thái đơn hàng cập nhật từ `PENDING` sang `PAID` tại 10:01, cache TTL 30 phút chưa invalidated. User đọc lúc 10:02, cache HIT `PENDING` trong 3 ms.

**SLO latency đạt, SLO đúng đắn thất bại.**

Những câu hỏi trước khi chọn TTL:

- Status/payment/permissions có được phép stale bao lâu?
- Có after-commit invalidation không? Event delivery có bị mất không?
- L1 Caffeine và L2 Redis có phối hợp hardDeadline/sourceVersion không?
- Request read-your-writes có `minVersion` barrier hoặc route source phù hợp không?
- Derived query pages/aggregate results bị ảnh hưởng bởi record update như thế nào?

Đừng tăng TTL chỉ vì query chưa tối ưu. **TTL không làm query rẻ hơn**, nó chỉ giảm tần suất query và làm tăng khả năng phục vụ kết quả cũ.

## 21. Cache miss stampede nhân chi phí query chậm

Một hot key vừa expire. Có 200 concurrent callers và source query mất 800 ms. Với naïve cache-aside:

~~~java
OrderView value = cache.getIfPresent(key);
if (value == null) {
    value = repository.expensiveLoad(key);
    cache.put(key, value);
}
~~~

Các threads có thể cùng MISS và tạo tới nhiều source calls trùng key. Khi có nhiều JVM, `Caffeine.get(key, loader)` có thể coalesce trong **một instance**, không mặc nhiên across cluster. Redis distributed coordination cũng cần deadline/lease/fencing/correct failure handling riêng.

### Test phải phân biệt hai loại storm

| Storm | Nguyên nhân | Cơ chế bảo vệ |
| --- | --- | --- |
| Hot-key stampede | Cùng key hết hạn/nhiều callers | Local single-flight, distributed coalescing nếu cần |
| Wide-key miss storm | Hàng nghìn distinct keys cold | Global source QPS/concurrency admission, queue limits |

Nếu chỉ thêm single-flight mà chưa sửa query và chưa có global source budget, một đợt Redis cold trên 10.000 keys vẫn có thể làm DB quá tải.

## 22. Dữ liệu ít dùng và cardinality cao

Một cache được thêm vì một truy vấn 500 ms, nhưng 1 triệu combinations của filter/sort/page gần như không lặp lại. Hit rate 2% nghĩa là:

- Gần như mọi request vẫn phải chạy query chậm.
- Redis phải giữ nhiều entries, key overhead và payloads.
- Eviction churn làm CPU/network tăng.
- Invalidation khó vì query result phụ thuộc nhiều records.
- Người dùng vẫn chịu p99 gần source latency.

**Cache không phù hợp với mọi truy vấn chậm.** Với high-cardinality/ad hoc queries, trước hết xem lại product requirement, pagination/search engine, materialized results, query plan, indexing và giới hạn cost của query. Nếu dùng cache, cần phân đoạn hot workloads và admission policy có lợi ích đo được.

## 23. Negative cache không làm một truy vấn lỗi trở thành not-found

Giả sử source query theo ID 700 ms và một tỷ lệ requests hỏi ID không tồn tại. Team chọn lưu `Optional.empty()` TTL 10 phút để tránh truy vấn lại.

Điều đó chỉ đúng khi **nguồn đã trả lời thành công rằng record không tồn tại**. Ba trạng thái:

~~~text
Cache MISS -> source FOUND P18: cache positive.
Cache MISS -> source confirms ABSENT: optional negative cache.
Cache MISS -> DB timeout/connection error: FAIL, never ABSENT.
~~~

Một anti-pattern:

~~~java
try {
    return repository.findById(id);
} catch (Exception ex) {
    return Optional.empty(); // Lỗi DB bị trộn với không tồn tại!
}
~~~

Nếu kết quả này được negative-cache, ứng dụng có thể trả 404 rất nhanh trong suốt TTL dù dữ liệu thật có trong database. Một dashboard có thể ghi **cache HIT thành công**, che cả truy vấn chậm lẫn lỗi nguồn.

Test phải xác nhận: DB timeout không tạo `ABSENT`, khi nguồn hồi phục request mới vẫn có thể tìm thấy dữ liệu, INSERT mới invalidate negative entry, và cache key luôn giữ tenant/scope.

## 24. Cache error khác source error; đo cả hai

Redis `GET` timeout không đồng nghĩa Redis key không tồn tại. Redis `SET` timeout có thể xảy ra **sau khi Redis đã thực thi lệnh** nhưng response bị mất. Một service có thể nạp source khi Redis lỗi, nhưng phải phân loại rõ và giới hạn source traffic.

| Điều kiện | Nhánh logic | Test oracle |
| --- | --- | --- |
| L1 MISS, Redis NIL | Cache miss | Loader có thể chạy |
| Redis timeout/reset | Cache error | Fallback có budget hoặc 503, không giả ABSENT |
| Redis deserialize error | Cache data/error | Reject incompatible value, reload/error policy |
| Source DB timeout | Source error | Không cache false 404/empty |
| Source success, Redis PUT fail | Cache write error | Có thể trả source value theo contract |
| Source write commit, Redis EVICT fail | Invalidation error | Không âm thầm phục vụ stale |

Nếu truy vấn nguồn còn đắt, fallback khi Redis lỗi **có thể là đường gây outage chính**. Do đó quyết định “bắt Redis exception rồi gọi DB” phải đi cùng global source rate/concurrency budget, bounded queue và retry/deadline policy.

## 25. Đừng bỏ qua chi phí sửa đúng dữ liệu

Khi cache response đơn hàng, thay đổi thanh toán hoặc thêm item khiến nhiều cached entries không còn hợp lệ:

~~~mermaid
sequenceDiagram
    participant U as User
    participant S as Spring service
    participant DB as Database
    participant O as Outbox/events
    participant R as Redis L2
    participant A as Caffeine L1 A
    participant B as Caffeine L1 B
    U->>S: Update order status to PAID
    S->>DB: UPDATE + COMMIT version 19
    S->>O: Durable invalidation metadata
    O->>R: Invalidate affected cached keys
    O-->>A: Apply version/invalidation
    O-->>B: Apply version/invalidation
~~~

Tính chi phí cache không chỉ gồm `GET`:

- Cache key derivation, serialization/deserialization.
- `PUT`, `EVICT`, event publishing và subscribers.
- Index/reverse dependencies cho query aggregates, search results.
- Reconciliation khi event mất hoặc service restart.
- Miss/cold regeneration, Redis memory, GC heap và network.
- Source version/authorization checks không được bỏ chỉ vì HIT.

Nếu dữ liệu thay đổi thường xuyên, invalidation cost có thể gần bằng hoặc vượt tiết kiệm do HIT. Một source query đã tối ưu chỉ 15 ms đôi khi **rẻ và dễ đúng hơn** một cache đa tầng có TTL, outbox và invalidation phức tạp.

## 26. Giá trị cache phải tính theo chi phí tái tạo

Mô hình quyết định đơn giản:

\[
B_{\mathrm{net}}
=C_{\mathrm{avoided\ source}}
-C_{\mathrm{cache\ lookup}}
-C_{\mathrm{cache\ maintenance}}
-C_{\mathrm{consistency\ risk}}
\]

Trong đó `consistency risk` là hạng mục đánh giá rủi ro/SLO chứ không thể luôn đổi thành tiền chính xác. Một đánh giá kinh tế cụ thể cần tính RAM, CPU, network, database costs, incident impact và chi phí phát triển/kiểm thử.

Ví dụ:

| Loại query | Source execution | Read frequency | Reuse | Có đáng cache? |
| --- | --- | --- | --- | --- |
| Product public detail | 50ms | Cao | Lặp theo ID | Có thể đáng, nếu version/TTL đúng |
| Transaction status | 15ms | Cao | Đổi thường xuyên | Cân nhắc consistency/invalidation |
| Ad hoc analytics filter | 900ms | Thấp | Hầu như không lặp | Ưu tiên optimize/limit compute |
| Static config | 3ms | Rất cao | Ít đổi | Cache local có thể hữu ích |
| Permission decision | 5ms | Cao | Nhạy với revoke | Không cache ALLOW cũ nếu policy chặt |

Các mức thời gian chỉ minh họa. **Truy vấn chậm là tín hiệu cần đo, không tự tạo quyền dùng cache**; correctness và workload reuse mới quyết định.

## 27. Memory, eviction và chi phí JVM cũng cần baseline

Cache trong Caffeine giữ Java object graph, không phải chỉ kích thước JSON payload. Ví dụ DTO JSON 1 KiB có thể dùng nhiều hơn 1 KiB heap do object headers, references, Strings/arrays/collections và allocator overhead. Redis cũng có key/value metadata, allocator fragmentation và replication/persistence overhead.

### Kiểm thử dung lượng

1. Đo số unique keys theo từng namespace/tenant.
2. Lấy histogram entry payload sizes, không chỉ average.
3. Với Caffeine, profile heap retained size/JFR và GC allocation rate.
4. Với Redis, đo `used_memory`, `used_memory_dataset`/memory stats và `evicted_keys` theo node theo capabilities/version.
5. Đo TTL churn, `PUT`/EVICT rate và serialization CPU.
6. Thử high-cardinality traffic để xác minh cache admission/eviction không gây thêm nguồn tải.
7. Khi có nhiều release namespaces, tính **double memory footprint** trong rolling deploy.

Một cache hit rate tăng từ 90% lên 92% nhưng Redis memory gấp đôi, GC pause tăng và invalidate phức tạp hơn có thể không đáng. Không chỉ theo dõi hit rate mà quên **chi phí để giữ hit rate đó**.

## 28. Ma trận quyết định: source query và reuse pattern

| Nguồn | Reuse cache cao | Reuse thấp / cardinality cao |
| --- | --- | --- |
| **Đã tối ưu, vẫn đắt** | Cache là lựa chọn có cơ sở; đo TTL và cold behavior | Tối ưu product/workload, precompute có chọn lọc |
| **Chưa tối ưu, đắt** | **Đo và sửa nguồn trước hoặc song song**; cache chỉ bổ trợ | Ưu tiên SQL/index/ORM/query limit, tránh cache toàn keyspace |
| **Rẻ và ổn định** | Cache chỉ khi tổng tiết kiệm đáng kể | Thường không nên thêm tầng cache |

Một quy trình lựa chọn:

~~~mermaid
flowchart TD
    A[Endpoint slow] --> B[Measure source and request spans]
    B --> C{Dominant cost known?}
    C -->|No| D[Improve instrumentation / baseline]
    D --> B
    C -->|Yes| E{SQL/ORM/pool bottleneck?}
    E -->|Yes| F[Optimize source path / capacity]
    E -->|No| G[Fix other bottleneck first]
    F --> H{Source still costly + reusable?}
    G --> H
    H -->|Yes| I[Design cache with freshness + fallback budget]
    H -->|No| J[Keep source path simple]
    I --> K[Canary / cold + warm verification]
    J --> K
~~~

Thứ tự không tuyệt đối: một hệ thống cực tải có thể cần **cache giảm áp lực tạm thời đồng thời sửa truy vấn**, nhưng việc đó phải ghi thành mitigative measure có deadline và theo dõi source debt, **không tuyên bố đã giải quyết gốc rễ**.

## 29. Spring Boot: tạo các span đo đường MISS thay vì chỉ đo controller

Một endpoint có `@Cacheable` cần quan sát cả **request span** và **source-loader span**. Khi HIT, body của cached method có thể không chạy; khi MISS, loader chạy và trace phải thấy SQL/query mapping tương ứng.

~~~java
@Service
class ObservedOrderSource {
    private final OrderRepository repository;
    private final MeterRegistry registry;

    ObservedOrderSource(
            OrderRepository repository, MeterRegistry registry) {
        this.repository = repository;
        this.registry = registry;
    }

    List<OrderDto> load(OrderQuery query) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "ok";
        try {
            return repository.fetchPage(query);
        } catch (RuntimeException error) {
            outcome = "error";
            throw error;
        } finally {
            sample.stop(registry.timer(
                "orders.source.load",
                "outcome", outcome,
                "queryShape", "orders_page"));
        }
    }
}
~~~

Code minh họa cần imports và DTO/repository types; `Timer`/`MeterRegistry` thuộc Micrometer. Để không rò dữ liệu và nổ cardinality, tags là **nhóm được kiểm soát** như `queryShape=orders_page`, `outcome=ok/error`; không đặt `customerId`, raw SQL bind values, cache key, email hoặc request ID vào metric label.

### Đo đúng số source executions

Tầng source nên ghi:

~~~text
orders.source.load.count
orders.source.load.duration
orders.source.load.error_count
orders.jdbc.statement_count_per_request
orders.jdbc.query_duration
orders.db.pool.acquire_duration
orders.mapping.duration
orders.response.serialize_duration
~~~

Các tên là **instrumentation gợi ý**, không khẳng định Spring/Micrometer đã tự sinh toàn bộ. Count source method không đồng nghĩa số SQL statements: một loader có thể gọi nhiều queries, và load có thể bị retry. Cần kết hợp tracing/JDBC observation và DB-side statistics.

## 30. Đo đúng source path khi Spring Cache dùng proxy

~~~java
@Service
class CachedOrderReader {
    private final ObservedOrderSource source;

    CachedOrderReader(ObservedOrderSource source) {
        this.source = source;
    }

    @Cacheable(
        cacheNames = "ordersByCustomer",
        key = "@ordersKeyFactory.keyOf(#p0)"
    )
    public List<OrderDto> read(OrderQuery query) {
        return source.load(query);
    }
}
~~~

`ordersKeyFactory` là bean giả định canonicalize tenant, customer, filter, sort và schema version (không chứa raw PII). Nếu code gọi `this.read(query)` từ method trong cùng bean khi dùng proxy AOP, cache advice có thể bị bỏ qua. Test integration phải gọi **Spring-managed bean qua proxy**, xác minh:

1. Lần đầu MISS → `source.load` chạy, JDBC statements được đo.
2. Lần hai HIT → expensive source loader không chạy; authorization vẫn được kiểm ở facade nếu cần.
3. Key cho hai tenant/filter khác nhau không bị trộn.
4. Khi source commit version mới, invalidation/version gate ngăn trả cache stale.
5. Khi Redis GET lỗi, handler không biến lỗi thành `ABSENT` hoặc flood source.

Đo hai đường **separately**. Nếu chỉ đặt Timer trong `source.load`, HIT path sẽ không ghi Timer này; đó là **hành vi đúng** chứ không phải mất metrics, miễn có metrics lookup riêng để tính miss/hit.

## 31. Hikari/DB pool: tìm bottleneck mà SQL index không sửa được

Spring Boot phổ biến dùng connection pool như HikariCP; tên metrics Actuator/Micrometer thực phụ thuộc phiên bản/cấu hình. Những giá trị nên thu:

- Active/idle/total connections và pending/waiting threads.
- Connection acquisition duration/timeout count.
- DB max connections, active transactions, long-running transactions.
- Query execution duration **sau khi có connection**, tách khỏi acquisition.
- Thread pool queue và HTTP concurrency của ứng dụng.

### Tránh công thức “pool lớn hơn = nhanh hơn”

Giả định DB chịu được 100 concurrent short queries. Khi ứng dụng mở 800 connections, contention/locks/CPU scheduling có thể làm **mọi query chậm hơn**. Khi thêm cache, pending requests giảm tạm thời, nhưng lúc cold nguồn lại bị dồn dập.

Test load với các mức concurrency:

~~~text
RPS:        100, 300, 600, 900, 1200
Measure:    DB CPU/IO, source QPS, pool waiting,
            query p95, API p99 and errors.
Stop when:  preset safety threshold exceeded.
~~~

Kết quả tìm điểm gãy throughput và safe recovery budget. Đừng benchmark bằng cách xả lưu lượng vô hạn vào production.

## 32. Số đo truy vấn phải xét tenant, data skew và bind parameters

Một query có thể trả trong 10 ms với tenant chỉ 500 orders nhưng mất 1,2 s với tenant có 5 triệu orders. Nếu test chỉ dùng customer 42 và cache nó trước, không thể đánh giá source cost của tenants lớn.

### Ma trận tham số đại diện

| Nhóm | Dữ liệu giả định | Mục đích |
| --- | --- | --- |
| Small tenant | 1.000 orders | Baseline nhẹ |
| Large tenant | 5.000.000 orders | Test skew/selectivity |
| Recent 24h | Ít rows, selective | Kiểm index/filter |
| All history | Nhiều rows | Scan/sort/temp spill |
| Customer hot | 20% traffic | Cache reuse |
| Customer cold | Unique IDs | Uncached/query cost |
| Empty result | 0 rows | Query overhead/negative caching |
| Wide payload | Nhiều order items | Mapping/serialization |

Khi query parameter distribution thay đổi, database có thể chọn generic/custom plan hoặc planner estimate khác nhau tùy engine/driver. Hãy đo **actual execution plans cho nhiều parameter classes** và giữ thống kê data tương ứng.

### Snapshot dữ liệu ảnh hưởng benchmark

Một database test chứa 1000 rows sẽ không tái hiện plan/sort/IO của dataset hàng triệu rows. Dùng synthetic dataset có phân bố/size gần với workload thật nhưng **không mang PII production**. Ghi data generation seed và thời điểm ANALYZE/statistics.

## 33. SQL plan thay đổi sau deploy dù không sửa SQL

Một query shape giống nhau có thể có plan khác sau:

- Tăng nhanh row count hoặc dữ liệu phân bố skew.
- Statistics stale hoặc được refresh.
- Tạo/bỏ index, thay schema, partition.
- Nâng database version hoặc thay optimizer settings.
- Thay bind parameter protocol, ORM generated SQL, collations.
- Thay transaction isolation, memory config hoặc concurrency.

Vì vậy không chỉ lưu một screenshot `EXPLAIN` từ máy developer. Trong review, lưu **query fingerprint, representative binds class, plan nodes/counters, observed latency và DB version** tại mốc baseline. Nếu tự động hóa, nên có performance regression tests theo **latency/query count** và plan sanity checks, nhưng không khóa cứng toàn bộ plan text vì planner hợp lệ có thể đổi.

### Khi nào plan regression là nguyên nhân thực?

Một index bị chọn khác chưa chắc làm query chậm. Phải so actual rows, execution time, resource consumption và query mix. Tránh “sửa” plan bằng ép index hoặc cấu hình planner toàn database khi chưa có bằng chứng và rollback path.

## 34. Thử nghiệm A/B: source optimization trước, cache sau

Thay vì so “không cache” và “cache warm” đơn giản, thiết kế bốn cấu hình:

| Nhóm | Query nguồn | Cache | Câu hỏi |
| --- | --- | --- | --- |
| A | Baseline | Off | Chi phí thật khi không cache? |
| B | Optimized | Off | Tối ưu SQL/ORM mang lại bao nhiêu? |
| C | Baseline | On | Cache giảm số calls nhưng nguồn còn đắt thế nào? |
| D | Optimized | On | Lợi ích bổ sung của cache khi nguồn đã khỏe? |

### Cần đo dưới cùng workload

- API p50/p95/p99 và error rate.
- Source query executions/s và SQL statements/request.
- DB CPU/IO/pool/lock waits, cost/source call.
- L1/L2 hit/miss/error, Redis memory/PUT/eviction.
- Correctness: stale reads, read-your-writes, tenant key isolation.
- Cold-cache/release/Redis outage impact và recovery time.
- Chi phí vận hành/project complexity.

Nếu B (query optimized, cache off) đã đáp ứng SLO và DB capacity, D có thể vẫn đáng dùng ở scale lớn, nhưng cần chứng minh lợi ích **vượt chi phí consistency và hệ thống mới**. Nếu C tốt lúc warm nhưng vỡ trong cold test, không nên deploy như một lời giải hoàn chỉnh.

## 35. Canary rollout có guardrail, không chỉ “bật cache cho 100%”

Một kế hoạch tương đối an toàn:

1. **Observe-only:** thêm metrics/tracing trước khi sửa; sampling có kiểm soát.
2. **Optimize source:** index/ORM/query rewrite, verify plan trên representative parameters.
3. **Canary nhỏ:** một nhóm traffic/tenant có cache, nhóm control không cache; giữ request mix tương đương.
4. **Measure:** so p99, DB load, cache hit, stale/error/evict, heap/Redis memory.
5. **Simulate loss:** trong test environment, Redis unavailable/cold + L1 restart; kiểm source budget.
6. **Expand gradually:** chỉ tăng khi correctness và recovery guardrails đạt.
7. **Rollback ready:** khả năng disable cache an toàn **không làm nguồn quá tải**; nếu DB chưa đủ sức, cần rate-limited fallback thay vì tắt toàn bộ cache đột ngột.

Không dùng một A/B cohort toàn hot users so với cohort toàn cold users; cần randomization/stratification hoặc matched traffic analysis. Thêm cache cũng thay đổi nguồn query distribution, nên khi so DB latency phải xem **tập queries còn được chạy** có khác trước không (selection bias).

## 36. Regression tests: kiểm source query count và consistency

Một test logic đơn giản:

~~~text
Given:
  Cache disabled, representative tenant fixture 50 orders.
When:
  Request order list including item counts.
Then:
  Query statement count <= agreed budget (e.g., 3).
  Result rows, order, pagination correct.

Given:
  Cache enabled, same query.
When:
  First request MISS, second HIT.
Then:
  Loader runs once in sequential case.
  Authoritative permission check still runs per policy.
  Value/sourceVersion identical within freshness contract.
~~~

Đếm SQL với instrumentation ở integration environment, không dựa vào Mockito count của repository method nếu method vẫn phát 51 statements. Có thể dùng DataSource proxy/profiler/test observation, nhưng phải đảm bảo nó tương thích JPA, transactions, pooling và framework version.

### Đừng tạo time-based unit test dễ flaky

Hạn chế `Thread.sleep(1000)` và assertions latency chính xác 20ms trong CI. Test TTL Caffeine bằng fake `Ticker`, business hardDeadline bằng injected `Clock`; Redis server-side TTL integration dùng bounded polling với tolerance. Performance benchmarks dùng statistical windows/thresholds và traffic cô lập thay vì nhét vào unit-test timing.

## 37. Case study: cache “giải quyết” truy vấn đơn hàng trong demo

**Bối cảnh giả định:**

~~~text
Ứng dụng: Spring Boot, 12 pods
Caffeine L1: TTL 30s
Redis L2: TTL 15 phút
Database: PostgreSQL, 12 triệu orders, 70 triệu order_items
Workload: 4.000 requests/s, nhiều khách hàng hot
Normal L1 hit: 70%
Normal L2 conditional hit: 80%
SLO API: p95 <= 200ms, p99 <= 500ms
~~~

Ban đầu, `GET /customers/{id}/orders` bị p99 > 1.000ms. Dev thêm `@Cacheable` cho cả `List<OrderView>`, chạy ba requests cùng customer và thấy request thứ hai mất 12ms. Nhóm định nâng TTL từ 15 phút lên một giờ để đạt HIT cao hơn.

### Dữ liệu đo khi đội bắt đầu điều tra

| Chỉ số *giả định* | Trạng thái ban đầu |
| --- | ---: |
| Warm API p50 | 16ms |
| Warm API p95 | 640ms |
| Warm API p99 | 1.200ms |
| Source loader mean | 620ms |
| SQL statements cho một MISS | 51 |
| DB pool acquisition p99 | 300ms trong peak |
| Dữ liệu trả về | Up to 50 orders kèm items |
| Source load bình thường | Khoảng 240/s |

Với \(Q=4000\), \(h_1=.70\), \(h_2=.80\):

\[
Q_{\mathrm{source,normal}}
=4000(1-.70)(1-.80)=240\ \mathrm{loads/s}
\]

Kết quả quan trọng nhất không phải hit rate, mà là **mỗi MISS tạo 51 SQL statements**: 1 query orders + 50 queries lấy items theo lazy association. Dù mỗi statement nhỏ, tổng latency/DB calls quá cao và pool bị giữ lâu. Tại steady state khoảng 240×51 = **12.240 statements/s** trong mô hình không retry và mọi MISS đều lấy 50 orders. Đây là con số cần được xác minh bằng JDBC/DB metrics, không chỉ suy từ method calls.

## 38. Điều tra nguồn theo thứ tự thay vì đặt cache lớn hơn

### Bước 1 — Profile request và database

Trace cho thấy:

~~~text
HTTP handler
  ├─ Auth/tenant check         8ms
  ├─ Caffeine lookup          <1ms
  ├─ Redis lookup             4ms
  ├─ Source/pool/ORM        ~600ms
  │    ├─ Get DB connection
  │    ├─ Load order page      1 query
  │    ├─ Lazy load items     50 queries
  │    └─ DTO mapping
  └─ JSON + response          15ms
~~~

Độ dài span/chi tiết ở trên chỉ minh họa; không có giả định rằng các thành phần luôn cộng chính xác, nhất là khi async.

### Bước 2 — Đo SQL count

Trong Spring integration test với 50 orders, đếm đúng 51 statements ở version gốc. Kiểm tra ORM fetch strategy, thêm projection/batch fetch hoặc query lấy counts/items trong một số truy vấn hữu hạn. **Không chỉ tăng connection pool** để phục vụ 51 statements nhanh hơn.

### Bước 3 — Kiểm database plan

Phân tích query đơn hàng theo tenant/customer/order-by; phát hiện một index candidate không phù hợp sort/pagination. Tạo index có kiểm soát và đo lại execution plans/rows/buffers trên tenant lớn/nhỏ. Với items, dùng batch query theo các order IDs thay vì query từng order khi contract/SQL semantics cho phép.

### Bước 4 — Đo lại với cache OFF

Giả định sau tối ưu:

| Chỉ số *giả định* | Trước | Sau sửa SQL/ORM |
| --- | ---: | ---: |
| SQL statements/MISS | 51 | 2 |
| Source loader mean | 620ms | 55ms |
| DB query executions/s tại 240 loads/s | 12.240 | 480 |
| Product output/version | Đúng ở baseline | Bằng baseline (đã kiểm) |
| DB pool waiting under test | Cao | Giảm |

Tính khoảng in-flight source requests theo Little's Law để hình dung:

\[
L_{\mathrm{before}}\approx240\times0.620=148.8
\]
\[
L_{\mathrm{after}}\approx240\times0.055=13.2
\]

Đây là mô hình **loader in-flight**, không phải pool size chính xác, vì loader có thể bao gồm CPU/serialization, connection không giữ suốt thời gian đó và các requests có concurrency khác nhau. Dù vậy, nó giúp định lượng mức giảm pressure.

### Bước 5 — Quyết định giữ cache hay không

Sau query optimization, các lần source load chỉ khoảng 55ms. Cache có thể vẫn hữu ích nếu throughput lớn và hot-key reuse cao, nhưng **TTL không còn phải kéo dài bất chấp consistency để che 620ms**. Có thể cân nhắc giảm TTL, thêm version-aware invalidation và đặt source budget thực.

## 39. Cùng case study: thử Redis cold trước khi tuyên bố hoàn tất

Nếu chỉ Redis L2 cold và Caffeine L1 còn hit 70%:

\[
Q_{\mathrm{source,cold\ L2}}
=4000(1-.70)=1200\ \mathrm{loads/s}
\]

Với query cũ 51 statements/MISS, tải SQL có thể lên tới khoảng **61.200 statements/s** trong mô hình giả định. Sau khi giảm còn 2 statements/MISS, tải tương ứng **2.400 statements/s**. Đây chưa phải chứng cứ DB chịu được 1.200 loads/s, nhưng cho thấy vì sao tối ưu nguồn làm cold recovery bền hơn.

### Phương án kiểm thử

~~~text
Scenario A: Redis L2 warm, L1 warm
Scenario B: Redis L2 cold, L1 warm
Scenario C: Redis L2 cold, L1 A restart/cold
Scenario D: Redis outage, no Redis GET allowed
Scenario E: All cache tiers cold, 5.000 distinct keys burst
~~~

Với từng case, đo:

- Actual source loader calls và SQL statements/s trên mọi JVM.
- DB CPU, IO, pool wait, active transactions và API errors.
- Response p95/p99, request deadline, retry attempts.
- Cache HIT/MISS/ERROR phân biệt, Caffeine/Redis memory/evictions.
- SourceVersion, tenant, authorized access và read-your-writes.

### Tiêu chí đề xuất dựa trên dữ liệu

Nếu DB sau tối ưu có safe tested budget 1.500 source loads/s, Redis cold + L1 warm tại 1.200/s **có thể nằm trong ngân sách tải giả định**, nhưng all-cold 4.000/s vẫn vượt. Cần rate/concurrency admission, bounded queue, ưu tiên live traffic và selective warm-up. **Không đánh đổi correctness chỉ để có HTTP 200**.

Kết luận case study không phải “bỏ cache”, mà là:

> Đã giảm chi phí source trước, sau đó đo xem cache tiết kiệm thêm bao nhiêu và mức rủi ro còn lại khi HIT biến mất.

## 40. Test đồng thời: cache MISS không được nhân N+1 lên toàn cụm

Muốn phát hiện regression khi SQL được tối ưu hoặc khi cache cold, test phải bao gồm **concurrency**, không chỉ request tuần tự:

~~~text
Given:
  Two independent Spring Boot JVMs A and B.
  PostgreSQL has representative synthetic dataset.
  L1 Caffeine A/B and Redis L2 for key K are empty.
  Order source loader returns version 18 after controlled delay.
When:
  Start 100 requests at the same instant, mixed A/B.
Then:
  All responses correct tenant/version and deadline.
  Source executions within the documented coalescing budget.
  Actual SQL statements per execution within optimized bound.
  DB pool pending/source inflight within configured budget.
~~~

**Caffeine `Cache.get(key, mappingFunction)` có khả năng atomic per-key computation trong một local cache instance**, nhưng không bảo đảm exactly-once source call giữa hai JVM. Spring `@Cacheable(sync=true)` cũng phụ thuộc cache provider và không mặc nhiên là distributed lock. Test phải đo số source loads **trên toàn cụm**, không chỉ A.

### Hai loại concurrency

1. **Same hot key:** 100 requests cho K, kiểm single-flight hoặc duplicate load bound.
2. **Many distinct keys:** 100 requests cho 100 keys, kiểm global rate/concurrency limit vì single-flight theo key không gộp được.

Để deterministic, dùng `CountDownLatch`/barrier trước loader completion, futures có timeout và cleanup executor trong `finally`. Không phụ thuộc `Thread.sleep(50)` để “chắc rằng 100 threads đều đang chạy”.

## 41. Test source fail và cache lỗi — truy vấn chậm không được che bằng 404

Một kịch bản kiểm thử có nhiều nhánh:

| Given | When | Then |
| --- | --- | --- |
| Cache HIT P18 hợp lệ | Đọc K | Không chạy expensive loader |
| L1/L2 MISS, source FOUND P18 | Đọc hai lần tuần tự | Loader một lần, sau đó HIT |
| L1/L2 MISS, source timeout | Đọc K | Không cache false `ABSENT`, 503/fallback có policy |
| Redis GET timeout, source healthy | Đọc K | Bounded source fallback, metrics ERROR |
| Redis GET timeout, source overloaded | Đọc K | Bounded 503/load shedding, không flood DB |
| Redis PUT timeout sau source FOUND | Đọc K | Có thể trả dữ liệu nguồn, đo PUT error |
| Redis EVICT fail sau write commit | Đọc current K | Invalidation retry/version barrier, không stale success |
| Caffeine P18, request minVersion19 | Đọc K | Không trả P18 dù TTL còn |
| Cached query empty, sau INSERT | Đọc query | Invalidate membership hoặc generation |
| Tenant B trùng ID tenant A | Đọc B | Không HIT value A |

### Một lỗi dễ bỏ sót: partial source results

Query joins trả một phần rows rồi loader exception, mapper catch rồi trả danh sách ngắn hơn. Nếu ứng dụng cache danh sách đó như full result, những lần HIT tiếp theo trả một bản **nhanh nhưng thiếu dữ liệu**. Test cần assert completeness marker, row count, pagination semantics và không PUT khi source lỗi giữa chừng.

## 42. Tránh các phép đo “đẹp” nhưng gây hiểu nhầm

### 42.1. Đo toàn hot keys

Load test 1.000 requests cho cùng 10 customers, đạt hit rate 99,9%. Production có 100.000 customers khác nhau. Kết quả không đại diện; phải giữ traffic distribution và key cardinality.

### 42.2. Đếm cả cache hit vào “query latency”

Một dashboard đo repository method `getOrders` bao ngoài `@Cacheable` và ghi average 10ms, trong khi actual SQL vẫn 700ms ở MISS. Đo source SQL riêng để không trộn các đường.

### 42.3. Chỉ đo p50/average

Ở hit rate 98%, p95 có thể đẹp trong khi p99 vào nhánh MISS chậm. Tail của mixture phải được đo thực, không suy bằng trung bình p99 các tiers.

### 42.4. Benchmark trên DB nhỏ

Test database có 10.000 orders còn production có hàng chục triệu: index/cardinality/joins/planner khác. Tạo dataset có kích cỡ và phân bố gần thật; tránh sao chép PII.

### 42.5. Đổi nhiều thứ cùng lúc

Sửa query, tăng pool, thêm index, bật Redis, thay HTTP compression trong một deploy. Không thể quy cải thiện cho cache. Thử nghiệm A/B theo giai đoạn và lưu configuration/version.

### 42.6. Quên warm state của DB buffer pool

Lần đầu SQL chậm vì data chưa nằm trong DB buffer cache, lần sau nhanh dù **không có application cache**. Phải phân biệt cache ở ứng dụng/Redis với page cache/buffer cache của database.

### 42.7. Đo tần suất source nhưng không đo chi phí mỗi source

Sau cache, SQL calls giảm 90%, nhưng những calls còn lại thuộc tenants lớn/cold queries phức tạp và p99 cao hơn. Cần xem selection bias của tập source loads còn chạy.

### 42.8. Quên giá trị dữ liệu trả về

Một cách “tối ưu” trả kết quả thiếu items, sai tenant hoặc cũ 30 phút không được tính pass dù latency giảm. Correctness assertions phải độc lập với performance.

## 43. Runbook khi endpoint chậm đã được che bằng cache

### Pha A — Nhận biết

1. Xác định SLO bị vi phạm, endpoints/tenants/parameter classes bị ảnh hưởng.
2. Thu request traces và L1/L2 hit/miss/error; kiểm thời điểm deploy/cache eviction.
3. Đo actual source loads và SQL query fingerprints.
4. Xem DB CPU/IO/pool wait, lock contention, slow query stats và JVM serialization/GC.
5. Phân biệt cache cold, network fault, SQL plan regression hay traffic mix thay đổi.

### Pha B — Bảo vệ hệ thống nếu đang overload

1. Giữ các cache entries **còn hợp lệ** thay vì clear toàn bộ để “reset”.
2. Giới hạn source requests/s và in-flight loads **toàn cụm**.
3. Dùng bounded queue/deadline và fail-fast/503 khi không còn capacity.
4. Ưu tiên live critical traffic, tạm dừng wide warm jobs/retries không cần thiết.
5. Chỉ dùng stale grace khi dữ liệu và quyền cho phép; không tự tăng TTL cho payment/permission.

### Pha C — Tìm và sửa nguyên nhân

1. Bắt SQL thực, query count và representative parameters ở môi trường an toàn.
2. Xem `EXPLAIN`/`EXPLAIN ANALYZE BUFFERS` và DB wait events; kiểm statement count/ORM N+1.
3. Đặt giả thuyết có thể bác bỏ: index sai, row explosion, lock, pool, serialization...
4. Thử query rewrite/index/DTO projection trên cùng workload, so source performance/correctness.
5. Nếu source vẫn đắt và reuse cao, thiết kế cache với TTL/invalidation/version/key/cost phù hợp.

### Pha D — Xác nhận và hoàn nguyên

1. So four-way A/B: old/optimized query × cache off/on.
2. Thử Redis cold/outage, rolling pod restart và TTL wave trong test environment.
3. Đo API p99, source QPS, DB pool, actual SQL count, hit/miss, memory và stale reads.
4. Triển khai canary; đặt rollback guardrails không làm DB quá tải khi tắt cache.
5. Ghi quyết định và technical debt còn lại nếu cache được dùng như biện pháp giảm áp lực tạm.

### Các thao tác không nên làm

Không tùy tiện `FLUSHALL` Redis production, không tăng TTL lên nhiều giờ để giấu vấn đề, không hạ quyền/consistency checks, không tăng JDBC pool vô hạn và không coi Redis `PING` thành công là dấu hiệu database đã an toàn.

## 44. Mẫu bản ghi quyết định thiết kế (ADR)

Một nhóm nên lưu rõ **vì sao cache được thêm** và điều kiện xem lại quyết định:

~~~text
Decision: Cache product/order summary after source optimization.
Context:
  Traffic shape: 4,000 GET/s, 70% L1 HIT, 80% conditional L2 HIT.
  Source query optimized: 51 -> 2 statements/MISS.
  Source latency: 620ms -> 55ms on representative test data.
  DB safe tested budget: 1,500 source loads/s.

Cache:
  L1: Caffeine, bounded size, short TTL.
  L2: Redis, namespaced keys and value sourceVersion.
  Invalidation: after-commit/durable pathway for mutable data.
  Source fallback: global load rate/concurrency cap.

Guardrails:
  No stale read below required minVersion.
  No cross-tenant cache key collision.
  API p99 and SQL statements/MISS monitored.
  Redis cold recovery does not exceed source budget.
  Error, negative, empty semantics verified.

Alternatives:
  Source-only optimized, materialized views,
  partial hot-key cache, pagination/query rewrite.

Review trigger:
  Query/source metrics regress, invalidation complexity grows,
  hit rate deteriorates, Redis/heap costs increase,
  or business freshness policy changes.
~~~

ADR không thay test, nhưng giúp đội sau không quên vì sao giới hạn TTL, key scope hoặc source budget được chọn. Nếu chỉ có dòng “bật Redis để giảm p99” mà không ghi baseline, hãy coi đó là một rủi ro thiết kế chưa được xử lý.

## 45. Bài tập tình huống có đáp án gợi ý

### Bài A — Demo 100 lần nhanh hơn

Request đầu mất 1.200ms, request thứ hai 12ms sau khi thêm cache. Có thể nói source query đã được tối ưu 100 lần chưa?

**Gợi ý:** chưa. Cache HIT tránh source; cần đo chính bản SQL/MISS trước và sau, kể cả total query count và database cost.

### Bài B — Một request có 51 SQL statements

Repository method trả danh sách 50 orders và lazy load items từng order; trace có 51 statements. Tăng Redis TTL có giải quyết N+1 không?

**Gợi ý:** không. TTL làm ít requests chạy N+1 hơn, nhưng MISS vẫn tốn 51 statements. Cần projection/batch fetching/query redesign.

### Bài C — Query 600ms nhưng ít chạy

Q1 15ms chạy 800 lần/s; Q2 600ms chạy 10 lần/s. Query nào có tổng execution time lớn hơn?

**Gợi ý:** Q1 = 12.000ms/s, Q2 = 6.000ms/s. Nhưng Q2 vẫn có thể là p99 problem. Ưu tiên theo cả frequency, tail và resource.

### Bài D — p95 đẹp, p99 xấu

98% requests mất 15ms; 2% requests mất 800ms. Vì sao p95 có thể đẹp còn p99 xấu?

**Gợi ý:** p99 nằm trong nhánh MISS 2% của phân bố hai điểm; không tính p99 bằng average của per-tier p99.

### Bài E — Redis cold

Q=5.000/s, L1 HIT 80%, L2 conditional HIT 90%. Tính source loads/s bình thường và khi Redis cold, L1 không đổi.

**Gợi ý:** bình thường 100/s; Redis cold khoảng 1.000/s khi không coalescing/retries.

### Bài F — Cả hai cache cold

Với Q=5.000/s và nguồn chỉ chịu được 600 loads/s, có thể bỏ qua source budget vì “cache sẽ warm dần” không?

**Gợi ý:** không. Tải tiềm năng 5.000/s; cần global limit, bounded queue/deadline và selective warm-up.

### Bài G — Source chậm do pool

API p99 900ms, DB acquisition 680ms, actual SQL 40ms. Thêm index có chắc giảm 900ms không?

**Gợi ý:** không. Cần điều tra pool contention/concurrency/long transactions, không gọi cả span source là SQL execution.

### Bài H — Seq Scan có phải lỗi?

`EXPLAIN` cho thấy sequential scan trên bảng 500 rows. Có nên tạo index ngay để “không còn Seq Scan”?

**Gợi ý:** không mặc định. Query trả nhiều rows/bảng nhỏ có thể scan tuần tự tốt hơn; đo actual cost/latency và workload.

### Bài I — Thấy query plan tốt trên máy dev

Máy dev chỉ có 1.000 orders nhưng production có 15 triệu. Có đủ chứng minh index tốt không?

**Gợi ý:** chưa. Dataset size, distribution, statistics và bind parameters thay đổi plan. Cần representative workload và môi trường an toàn.

### Bài J — Customer cực lớn

Query cùng SQL shape chạy nhanh với tenant nhỏ nhưng chậm với tenant lớn. Tại sao cache một hot customer không đủ làm bằng chứng?

**Gợi ý:** test bị skew, các tenants khác vẫn MISS và chịu cost cao. Benchmark theo parameter classes/tenant size.

### Bài K — Offset page 50.000

Endpoint deep pagination chậm, nhóm cache page 1. Có giải quyết deep pagination không?

**Gợi ý:** không. Tìm giới hạn offset sort/scan; cân nhắc keyset/cursor khi product semantics phù hợp.

### Bài L — Cache key thiếu tenant

`@Cacheable(key="#customerId")` được dùng cho query có tenantId. Cache HIT trả rất nhanh. Có vấn đề gì?

**Gợi ý:** có thể cross-tenant data leak. Key phải thể hiện tenant và mọi field ảnh hưởng result; authorization vẫn cần trước cache result.

### Bài M — TTL 30 phút cho trạng thái thanh toán

API trả `PENDING` 3ms dù DB đã commit `PAID`. Test latency pass; kết luận?

**Gợi ý:** correctness fail. Cần version-aware invalidation/RYW; không kéo TTL chỉ vì source chậm.

### Bài N — Negative cache từ timeout

DB timeout, service catch trả `Optional.empty()` và Redis cache 404 trong 10 phút. Sai ở đâu?

**Gợi ý:** source error bị đánh đồng ABSENT; không được cache false not-found.

### Bài O — Redis GET timeout

Redis timeout nhưng key có thể vẫn còn. Service coi là MISS và gọi DB không giới hạn. Rủi ro?

**Gợi ý:** overload nguồn khi network fault; cần tách cache ERROR, source budget, retries/deadline và telemetry.

### Bài P — Caffeine single-flight trên nhiều JVM

App A `cache.get(K, loader)` chỉ gọi DB một lần cho 20 threads. Có thể suy App B cũng chia sẻ computation này?

**Gợi ý:** không. Caffeine local process, distributed coordination riêng nếu cần; đo duplicate source loads toàn cụm.

### Bài Q — 10.000 distinct keys

Local single-flight hoàn hảo nhưng 10.000 unique cache misses đồng thời. DB có an toàn không?

**Gợi ý:** chưa. Không có duplicate key để gộp; cần global rate/concurrency admission.

### Bài R — DB buffer cache warm

Lần chạy SQL đầu 300ms, lần hai 30ms ngay cả khi app cache off. Vì sao?

**Gợi ý:** DB buffer/page cache hoặc JIT/planner/connection warm-up, không nhất thiết application cache. Tách cache layers trong benchmark.

### Bài S — Cache load metrics sau khi thêm cache

Total DB SQL time giảm 90%, nhưng mỗi query MISS còn chạy 700ms. Có thể nói SQL đã nhanh hơn không?

**Gợi ý:** chưa. Cần đo execution duration/query plan riêng; cache làm calls giảm.

### Bài T — Giảm DB query count

ORM rewrite giảm statements/MISS từ 51 xuống 2; một code test chỉ `verify(repository).findOrders()` một lần. Có đủ bằng chứng không?

**Gợi ý:** không. Một repository method vẫn có thể phát nhiều SQL; instrument JDBC/DB execution count.

### Bài U — Cache response lớn

Redis lưu List 500 KiB, key cardinality rất lớn; hit rate chỉ 4%. Có đáng giữ không?

**Gợi ý:** phải tính memory, network serialization/eviction, source savings và reuse; có thể không, dù source query chậm.

### Bài V — Thêm index không đo chi phí ghi

Composite index giúp read nhanh hơn nhưng writes tăng CPU/IO và storage. Điều gì thiếu trong report?

**Gợi ý:** đo workload write/update, index build/maintenance, disk và latency toàn hệ thống; không chỉ SELECT p95.

### Bài W — Cache warm A/B không công bằng

Nhóm A được test với hot users; B với cold users. A hit rate 98%, B 20%. Kết luận A architecture tốt hơn?

**Gợi ý:** không chắc. Traffic/key skew làm lệch kết quả; phải stratify/cân bằng distribution.

### Bài X — Query đã tối ưu vẫn cần cache?

Sau index/ORM rewrite, source query 20ms, DB còn headroom và business đòi dữ liệu mới ngay. Có nên mặc định thêm Redis?

**Gợi ý:** không. So lợi ích tải/latency với stale/invalidation/infra complexity; có thể giữ source path đơn giản.

### Bài Y — Khi cần cache khẩn cấp

DB đang quá tải, chưa sửa kịp SQL. Có được thêm cache như mitigation tạm thời không?

**Gợi ý:** có thể, nếu key/TTL/freshness đúng, có source budget, rollback path và backlog đo/sửa nguyên nhân; không tuyên bố đã khắc phục gốc.

### Bài Z — Đánh giá cuối rollout

Canary cache có p50 8ms và hit rate 99%, nhưng p99 800ms, stale status tăng và Redis memory quá giới hạn. Có PASS không?

**Gợi ý:** không. SLO cần correctness, tail, cold recovery và chi phí, không chỉ p50/hit rate.

## 46. Scorecard quyết định: giữ, sửa hoặc bỏ cache

Sau khi đo, một nhóm có thể dùng scorecard ước lượng để tránh tranh luận cảm tính:

| Tiêu chí | Cần ghi bằng chứng | Hướng xử lý nếu chưa đạt |
| --- | --- | --- |
| Baseline không cache | p95/p99, source cost, query count | Đo lại bằng workload đại diện |
| Nút thắt rõ | Query plan/lock/pool/ORM/network | Profile thêm trước khi đổi kiến trúc |
| Query đã được xem xét tối ưu | Rewrite/index/ORM alternatives | Thử sửa nguồn hoặc ghi debt |
| Read reuse đáng kể | Hot-key/cardinality/hit theo workload | Cân nhắc cache chỉ hot group |
| Độ mới dữ liệu được phép | TTL/hardDeadline/RYW/authorization | Không cache dữ liệu nhạy nếu không bảo đảm |
| Cache key đúng | Tenant, filter, sort, policy/schema | Sửa key trước khi tối ưu hit |
| Invalidation khả thi | After-commit/events/version/reconcile | Tách loại cache/mức consistency |
| Cold-cache behavior ổn | Source QPS/concurrency/error budget | Thêm rate limit, fix query, staged warm |
| HIT/MISS/Error metrics | Per-tier counters + source loads | Bổ sung instrumentation |
| Memory & CPU budget | Caffeine heap/GC, Redis RAM/egress | Weight-based capacity/eviction |
| Rollback an toàn | Disable cache mà nguồn không sập | Canary và bounded fallback |

Một kết quả scorecard hợp lệ có thể là:

~~~text
Decision 1: Optimize SQL/ORM first, keep Redis disabled.
Decision 2: Optimize SQL/ORM and cache a stable hot read model.
Decision 3: Temporarily cache hot keys while fixing source debt.
Decision 4: Do not cache; request shape/ad hoc query reuse too low.
~~~

Không phải mọi endpoint bắt buộc đi đến Decision 2. **Tính đơn giản và đúng đắn cũng là giá trị** nếu source đã đủ nhanh và tiết kiệm.

## 47. Checklist production trước khi thêm cache cho truy vấn chậm

### Đo vấn đề thật

- [ ] Xác định endpoint, traffic mix, p95/p99, payload size và error rate trước thay đổi.
- [ ] Có tracing phân tách cache lookup, DB pool wait, SQL execute, ORM mapping, serialization và network.
- [ ] Đo **source query latency** riêng, không pha các cache HIT vào query metric.
- [ ] Có DB-side query statistics/fingerprints và khoảng thời gian lấy mẫu.
- [ ] Đếm actual SQL statements/request, không chỉ repository method calls.
- [ ] Có representative tenants, hot/cold keys, query filters, sort và pagination depth.
- [ ] Dùng dataset đủ lớn và có data skew gần production, không sao chép PII trái policy.
- [ ] Đã kiểm DB buffer/page cache, background load và pool concurrency trong benchmark.
- [ ] So p50/p95/p99, không chỉ average hoặc một request thủ công.
- [ ] Đo DB CPU, IO, temp spill, lock waits, pool wait và actual rows scanned/returned.
- [ ] Ghi rõ DB/ORM/driver/schema version và index/statistics tại baseline.

### Điều tra và sửa nguồn

- [ ] Đã đọc execution plan với representative binds và guardrails vận hành.
- [ ] Không coi Seq Scan tự động là lỗi, không ép index chỉ để đẹp plan.
- [ ] Đã đánh giá index phù hợp filter/order, selectivity và write overhead.
- [ ] Đã kiểm ORM N+1, lazy loading, row explosion và DTO projection.
- [ ] Đã xem xét offset pagination sâu/keyset khi nghiệp vụ phù hợp.
- [ ] Đã kiểm connection pool wait vs SQL execute, long transactions, locks và network.
- [ ] Đã thử ít nhất một giả thuyết tối ưu source có số đo before/after.
- [ ] Có performance regression test theo source method **và** JDBC statements.
- [ ] Nếu chưa sửa nguồn, có ADR ghi lý do, mitigation, owner và thời hạn review.

### Chọn cache đúng bài toán

- [ ] Có reuse/hot-key distribution để chứng minh cache có thể giảm tải.
- [ ] Query high-cardinality/ad hoc được đánh giá admission/cost thay vì cache tất cả.
- [ ] Cache key canonical, có tenant/filter/sort/permission/schema scope khi cần.
- [ ] Không đưa raw PII/token vào cache keys/logs/metric labels.
- [ ] Value/entry size, số keys, TTL/eviction và Caffeine weight/heap budget đã đo.
- [ ] Redis memory/headroom, network/serialization CPU, persistence/replication nếu dùng được đánh giá.
- [ ] L1 Caffeine và L2 Redis được hiểu đúng đường lookup; không giả định CompositeCacheManager tạo pipeline.
- [ ] Đã so L1 HIT, L2 conditional HIT và overall source load với mẫu số đúng.
- [ ] Có test empty/ABSENT vs source ERROR, không cache false 404.
- [ ] Có policy TTL, hardDeadline, invalidation và version/RYW theo loại dữ liệu.
- [ ] Mọi protected cache HIT vẫn qua authorization boundary thích hợp.
- [ ] Cache PUT vs EVICT failures có xử lý consistency khác nhau khi cần.

### Khả năng chịu lỗi và chi phí hồi phục

- [ ] Test query không cache, cache cold, cache warm, L1 cold/L2 warm và Redis down.
- [ ] Test nhiều Spring Boot JVM với Caffeine L1 độc lập nếu production phân tán.
- [ ] Source loader có rate/concurrency admission **toàn cụm**, không chỉ local limiter quá lớn.
- [ ] Có bounded queue, request deadline, retry budget và load shedding khi nguồn overload.
- [ ] Đã thử hot-key stampede **và** many-distinct-key miss storm.
- [ ] Caffeine single-flight không bị coi là distributed exactly-once.
- [ ] Sau update/commit, loader cũ không repopulate version hiện hành bằng dữ liệu stale.
- [ ] Redis/caching errors không biến thành domain ABSENT hay default authorization ALLOW.
- [ ] Warm-up hot keys có giới hạn QPS/bytes/deadline; không tạo TTL wave thứ hai.
- [ ] Redis eviction/OOM và JVM GC/memory pressure được theo dõi.
- [ ] Rollback/disable cache có nguồn budget an toàn, không thả all-MISS đột ngột.
- [ ] Không xóa production keyspace để “thử” recovery một cách thiếu kiểm soát.

### Quyết định dựa trên bằng chứng

- [ ] Có A/B cho source old/optimized × cache off/on, cùng traffic mix.
- [ ] Canary có source query cost, hit/miss/error, p99 và freshness assertions.
- [ ] Chỉ tăng rollout khi correctness/security, load budget và SLO đạt.
- [ ] Decision record ghi alternatives, chi phí infra và complexity/invalidation.
- [ ] Monitoring có alert khi cache HIT giảm **và** source QPS/pool/p99 xấu đi.
- [ ] Có owner/triggers review lại cache khi query plan, data distribution hoặc business freshness đổi.
- [ ] Kết luận không chỉ dựa vào “HTTP 200 rất nhanh” hay “hit rate 99%”.

## 48. Tổng kết

**Dùng cache để che truy vấn chậm chưa được đo đạc** là lỗi thiết kế vì làm hệ thống phụ thuộc vào một lớp tối ưu chưa có baseline: request **HIT** có thể rất nhanh trong khi **MISS** vẫn thực hiện N+1, full scan, sort tốn kém, chờ lock/pool, hoặc phát sinh CPU/network lớn. Khi Redis cold, Caffeine restart, TTL wave hoặc invalidation, nguồn dữ liệu có thể bị dồn tải vượt sức chịu; thêm TTL dài còn có thể khiến dữ liệu cũ được phục vụ nhanh hơn nhưng sai hợp đồng.

Quy trình đúng bắt đầu bằng **đo và phân loại độ trễ**: request traces, SQL count, query fingerprints, DB plan/`EXPLAIN ANALYZE BUFFERS` trên môi trường an toàn, actual rows, CPU/IO, connection wait, ORM mapping và serializer. Tối ưu query/index/ORM, data access shape và pool/concurrency trước hoặc song song với cache; đo lại **uncached source latency** để biết nguyên nhân nào đã được khắc phục.

Sau đó dùng **mô hình Caffeine L1, Redis L2 và source QPS** để tính lợi ích thực, p99 khi MISS, chi phí memory/eviction/invalidation và khả năng DB chịu **cold-cache recovery**. Cache có thể rất đáng giá cho hot, reusable, expensive reads khi TTL/version/authorization đúng. Nhưng nó không phù hợp chỉ vì một query chậm: low-reuse/high-cardinality workload, dữ liệu cần độ mới tuyệt đối hoặc source đã đủ nhanh có thể không cần thêm tầng phức tạp.

Cuối cùng, kiểm chứng bằng **A/B source old/optimized × cache off/on, canary, fault injection, nhiều JVM và global source budgets**. Một giải pháp chỉ được coi là cải thiện khi vừa giảm latency và tải tài nguyên, vừa giữ được tenant isolation, dữ liệu đúng version, không cache lỗi nguồn như not-found và không làm database sập khi cache mất.

**Nguyên tắc nhớ lâu:** *Đo truy vấn, hiểu nút thắt, sửa đường MISS, rồi mới dùng cache để giảm tần suất phải chạy đường đó.* Cache là biện pháp tối ưu chi phí tái tạo đã được hiểu rõ, không phải tấm màn che một truy vấn chưa được điều tra.
