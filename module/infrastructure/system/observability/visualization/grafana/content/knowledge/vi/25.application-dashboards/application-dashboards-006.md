# Theo dõi cơ sở dữ liệu, nhóm kết nối và dịch vụ phụ thuộc

> **Chương:** Dashboard ứng dụng  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Thiết kế dashboard Grafana để theo dõi database, connection pools và các dịch vụ mà ứng dụng phụ thuộc. Bài học kết hợp metrics từ ứng dụng và database exporters, logs Loki, traces Tempo, variables, panels, transformations, cảnh báo và quy trình drill-down khi xảy ra sự cố.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **connection pool của ứng dụng** với **số kết nối đang mở ở database server**.
2. Giải thích ý nghĩa của active, idle, pending, max, timeout và connection acquisition latency.
3. Tính connection budget khi có nhiều service replicas, nhiều pools, worker nền và nhiều ứng dụng dùng chung database.
4. Nhận biết pool saturation, database connection exhaustion và query latency là các vấn đề liên quan nhưng khác nhau.
5. Chọn metrics phù hợp để theo dõi PostgreSQL, MySQL hoặc database tương thích mà không giả định mọi exporter dùng cùng tên metric.
6. Thiết kế dashboard theo luồng: sức khỏe ứng dụng → pool → database → dependency → logs/traces.
7. Dùng PromQL để tổng hợp đúng theo service, pool, database, instance và region; phân biệt gauge với counter.
8. Theo dõi latency, errors, throughput, locks, deadlocks, replication lag và freshness của dữ liệu.
9. Dùng Grafana variables, transformations, annotations và data links để chuyển từ tín hiệu tổng hợp tới truy vấn điều tra.
10. Đặt cảnh báo dựa trên saturation, waiting, timeouts và SLO, có xét thời gian kéo dài và mức độ ảnh hưởng.
11. Phân biệt lỗi ở application pool, network, database engine, downstream service và telemetry pipeline.
12. Hoàn thành lab dashboard checkout có PostgreSQL/MySQL, connection pool và một dependency như Redis hoặc HTTP service.

**Câu hỏi trung tâm:** “Ứng dụng đang chờ kết nối, database đang hết khả năng phục vụ, hay một dependency/query chậm đang khiến connection bị giữ quá lâu?”

## 2. Vì sao phải theo dõi pool và dependency cùng nhau?

Một ứng dụng có thể dùng database connection pool để tái sử dụng kết nối thay vì mở/đóng connection cho từng request. Khi request tăng, pool có thể mở thêm connection đến giới hạn. Nếu các connection đều đang bận, request mới phải chờ.

Nhưng pool đầy không tự chứng minh database đã hết connection. Một connection có thể bị giữ lâu vì query chậm, transaction mở quá lâu, lock contention, network delay hoặc ứng dụng không trả connection về pool.

Ngược lại, database có thể gần chạm giới hạn kết nối do nhiều service/worker cùng mở pool, ngay cả khi từng pool riêng lẻ chưa báo saturation.

### 2.1. Ba lớp cần quan sát

| Lớp | Câu hỏi | Ví dụ metrics |
|---|---|---|
| **Application connection pool** | Ứng dụng có bao nhiêu connection đang dùng/chờ? | active, idle, pending, max, timeout, acquisition latency |
| **Database server** | Database còn bao nhiêu session/connection và đang làm gì? | current connections, max connections, active/idle sessions, locks, transactions |
| **Dependency/request path** | Vì sao request hoặc query giữ connection lâu? | DB query duration, dependency latency, errors, retries, trace spans |

### 2.2. Một tình huống điển hình

Checkout có 12 application replicas. Mỗi replica có pool tối đa 20 connections. Nếu tất cả pool đều mở hết, ứng dụng có thể yêu cầu tối đa 240 connections chỉ từ checkout. Nếu payment, worker, reporting và công cụ vận hành cũng dùng chung database, tổng nhu cầu có thể vượt giới hạn server.

Một dashboard chỉ hiển thị “checkout active connections = 15” có thể bỏ sót việc 12 replicas đang giữ tổng cộng 180 connections. Cần biết cả cấp instance và tổng service.

### 2.3. Luồng quan sát

~~~mermaid
flowchart TD
    A["Request / user impact"] --> B["Application metrics"]
    B --> C["Connection pool: active / idle / pending / max"]
    C --> D["Database server: sessions / locks / query load"]
    D --> E["Dependency metrics: cache / queue / HTTP"]
    B --> F["Trace: request và DB spans"]
    D --> G["Database logs / slow query logs"]
    E --> F
    F --> H["Correlate theo service, instance, time và trace ID"]
    G --> H
    H --> I["Xác minh nguyên nhân và hành động"]
~~~

## 3. Connection pool hoạt động như thế nào?

Một pool quản lý một nhóm kết nối vật lý tới database. Request lấy connection từ pool, thực hiện thao tác, sau đó trả connection về pool.

~~~mermaid
sequenceDiagram
    participant Req as Application request
    participant Pool as Connection pool
    participant DB as Database
    Req->>Pool: Acquire connection
    alt Có connection rảnh
        Pool-->>Req: Trả connection
    else Pool còn capacity
        Pool->>DB: Mở connection mới
        DB-->>Pool: Connection established
        Pool-->>Req: Trả connection
    else Pool đã đầy
        Pool-->>Req: Chờ trong queue
    end
    Req->>DB: Execute query / transaction
    DB-->>Req: Result
    Req->>Pool: Release connection
~~~

Các pool có thể khác nhau về chính sách mở rộng, minimum idle, lifetime, validation, timeout và cách ghi nhận metrics. Ví dụ phổ biến là HikariCP trong Java, nhưng mô hình tương tự xuất hiện trong nhiều runtime và driver.

### 3.1. Active connections

Số connection đang được ứng dụng mượn khỏi pool. Active tăng khi concurrency tăng hoặc connection bị giữ lâu.

Active cao không luôn là xấu. Nếu pool max là 100 và active thường quanh 70 trong giờ cao điểm mà không có waiting/timeouts, đó có thể là mức hoạt động bình thường.

### 3.2. Idle connections

Connection đang mở nhưng không được request sử dụng. Idle giúp pool phục vụ request tiếp theo nhanh hơn.

Idle thấp không tự là sự cố. Nếu active thấp, pending bằng 0 và latency bình thường, pool không cần duy trì nhiều connection rảnh.

### 3.3. Pending/waiting threads

Số request hoặc thread đang chờ lấy connection. Đây là tín hiệu saturation quan trọng hơn active đơn lẻ.

Pending kéo dài có thể làm tăng request latency, queueing và timeout ở tầng ứng dụng.

### 3.4. Maximum và minimum

- **Max:** giới hạn connection mà pool có thể mở.
- **Min:** số connection rảnh tối thiểu hoặc mức duy trì tùy pool implementation.

Không phải mọi pool exporter đều phát cả hai metrics. Cần kiểm tra tài liệu library và metric labels thực tế.

### 3.5. Acquisition latency và timeout

- Acquisition latency đo thời gian chờ lấy connection.
- Timeout counter đếm số lần không lấy được connection trong thời hạn cấu hình.
- Connection creation latency có thể phản ánh network/authentication/database handshake.

Không nhầm acquisition latency với SQL execution latency. Một request có thể chờ pool 500 ms nhưng query chỉ chạy 20 ms.

## 4. Phân biệt metrics của application pool và database server

Đây là điểm thiết kế quan trọng nhất.

| Tình huống | Application pool | Database server |
|---|---|---|
| Pool đang chờ vì query chậm | Pending tăng, active cao | Active sessions/query duration có thể tăng |
| Pool max quá thấp | Pending tăng dù DB còn capacity | Current connections có thể còn thấp |
| Nhiều replicas mở pool quá lớn | Tổng connection của app tăng | Server connections tiến gần max |
| Connection leak | Active tăng và idle giảm lâu dài | Sessions từ app giữ lâu/idle in transaction |
| Database restart | Acquisition errors/timeouts tăng | Server availability hoặc restart metrics thay đổi |
| Network/auth issue | Connection creation failures | DB có thể không thấy session mới |
| Lock contention | Active connections bị giữ lâu | Lock waits/blocked sessions tăng |

Một dashboard nên có panel từ cả hai lớp để phân biệt.

### 4.1. Một pool metric không đại diện toàn database

Nếu mỗi pod có một pool, metric active thường được gắn label instance/pod. Query chỉ xem một instance có thể bỏ sót các replicas khác.

Tương tự, database server có thể được nhiều service cùng sử dụng. Metrics ở server không cho biết pool nào đang chiếm connection nếu exporter không có labels/client attribution tương ứng.

### 4.2. Phân biệt session active và connection active

Từ “active” có thể mang nghĩa khác nhau:

- Application pool active: connection đang được ứng dụng mượn.
- Database session active: backend session đang thực thi hoặc ở trạng thái active theo định nghĩa database.
- TCP connection established: socket đã kết nối, không nhất thiết đang chạy query.

Không dùng chung một tên panel “Active connections” nếu không ghi rõ nguồn và định nghĩa.

## 5. Các metrics cần thu thập từ connection pool

Tên metric phụ thuộc thư viện, exporter, instrumentation và phiên bản. Các tên dưới đây là ví dụ thường gặp để nhận diện schema, không phải chuẩn bắt buộc.

### 5.1. Bộ metric pool cơ bản

| Metric logic | Ví dụ tên có thể gặp | Loại | Ý nghĩa |
|---|---|---|---|
| Active | hikaricp_connections_active | Gauge | Connection đang được mượn |
| Idle | hikaricp_connections_idle | Gauge | Connection đang rảnh |
| Pending | hikaricp_connections_pending | Gauge | Thread/request chờ connection |
| Max | hikaricp_connections_max | Gauge | Pool capacity |
| Min | hikaricp_connections_min | Gauge | Pool minimum |
| Timeout total | hikaricp_connections_timeout_total | Counter | Tổng timeout tích lũy |
| Acquire duration | Metric histogram từ instrumentation | Histogram | Thời gian lấy connection |
| Creation duration | Metric từ pool/driver | Histogram/Gauge | Thời gian tạo connection |
| Usage duration | Metric từ instrumentation | Histogram | Thời gian giữ connection |

Trong Micrometer hoặc exporter khác, tên có thể mang prefix khác như jdbc_connections_*; tags cũng có thể khác. Luôn khám phá metric thực trong Prometheus trước khi viết dashboard.

### 5.2. Labels nên giữ

Thông thường cần phân biệt:

- service: service logic;
- pool: tên pool/datasource;
- instance hoặc pod: application replica;
- environment: prod/staging/lab;
- region hoặc cluster: vùng triển khai;
- database: database logical hoặc endpoint nếu có.

Không gộp nhiều pool khác nhau vào cùng một đường nếu chúng có capacity hoặc workload khác nhau.

### 5.3. Counter và gauge

- Active, idle, pending, max, min là gauges.
- Timeout total là counter; dùng rate() hoặc increase() để xem timeout mới phát sinh.
- Acquire duration thường là histogram; dùng histogram_quantile() sau khi tổng hợp bucket đúng cách.
- Không dùng rate() cho gauge active/idle.
- Không cộng counter thô trước khi xử lý reset; tính rate từng series rồi mới sum.

## 6. Tính pool utilization và connection budget

### 6.1. Pool utilization

Một tỷ lệ đơn giản:

\[
\text{Pool utilization} =
\frac{\text{Active connections}}{\text{Max connections}}
\times 100\%
\]

Tỷ lệ này chỉ có ý nghĩa khi tử và mẫu cùng pool, cùng instance hoặc được tổng hợp trên cùng phạm vi.

Ví dụ: active 18, max 20 → utilization 90%.

Nhưng utilization 90% trong vài giây không nhất thiết là sự cố. Cần xem pending, acquisition latency, timeout và request latency.

### 6.2. Tổng pool capacity theo service

Nếu mỗi instance phát active và max với cùng labels, có thể tính tỷ lệ tổng service bằng cách cộng active và max theo service rồi chia:

~~~promql
sum by (service, pool) (hikaricp_connections_active)
/
sum by (service, pool) (hikaricp_connections_max)
~~~

Đây là utilization tổng theo capacity. Nó có thể che một pod bão hòa nếu các pod khác còn rảnh.

### 6.3. Tìm instance nóng nhất

Để tìm pool instance có utilization cao nhất:

~~~promql
max by (service, pool) (
  hikaricp_connections_active
  /
  hikaricp_connections_max
)
~~~

Kiểm tra labels đầu vào có matching đúng theo pool và instance. Nếu metric max không mang cùng labels, cần chuẩn hóa trước khi chia.

### 6.4. Connection budget của database

Tổng capacity lý thuyết có thể tính:

\[
C_{\text{app}} =
\sum_{\text{service}}
(\text{replicas} \times \text{pool max per replica})
\]

Sau đó cộng worker, migration jobs, reporting, admin tools và các ứng dụng khác:

\[
C_{\text{total}} =
C_{\text{app}} + C_{\text{workers}} + C_{\text{other clients}}
\]

Giới hạn cần thỏa:

\[
C_{\text{total}} <
C_{\text{database max}} - C_{\text{reserved}}
\]

Trong thực tế phải tính cả autoscaling maximum, rolling deployments có thể chạy song song pod cũ/mới, failover và kết nối quản trị. Không cấu hình tổng pool max bằng đúng max_connections của database.

### 6.5. Ví dụ budget

| Thành phần | Replicas tối đa | Pool max mỗi replica | Capacity |
|---|---:|---:|---:|
| checkout | 12 | 20 | 240 |
| payment | 6 | 15 | 90 |
| worker | 4 | 10 | 40 |
| reporting | 2 | 8 | 16 |
| **Tổng app pool** | | | **386** |

Nếu database cho phép 400 connections và cần dành 30 cho quản trị/replication/maintenance, budget 386 vượt xa phần capacity ứng dụng có thể dùng. Cần giảm pool max, giới hạn replicas, tách workload hoặc dùng pooler/proxy phù hợp.

Đây là ví dụ số học. Ngưỡng thực tế phải theo DB configuration, reserved slots, workload và kiến trúc.

## 7. PromQL cho connection pool

Ví dụ dưới giả định metrics có tên và labels như HikariCP. Nếu môi trường dùng metric names khác, thay bằng tên đã xác minh.

### 7.1. Active connections theo service và pool

~~~promql
sum by (service, pool) (
  hikaricp_connections_active
)
~~~

Dùng để xem tổng connection đang được mượn trong các replicas.

### 7.2. Idle connections

~~~promql
sum by (service, pool) (
  hikaricp_connections_idle
)
~~~

Idle thấp chỉ là tín hiệu bổ sung; đọc cùng active, pending và max.

### 7.3. Pending connections

~~~promql
sum by (service, pool) (
  hikaricp_connections_pending
)
~~~

Pending khác 0 kéo dài có thể cho biết pool đang queue request. Cần xem max theo instance để phát hiện một replica nóng:

~~~promql
max by (service, pool) (
  hikaricp_connections_pending
)
~~~

### 7.4. Timeout rate

~~~promql
sum by (service, pool) (
  rate(hikaricp_connections_timeout_total[5m])
)
~~~

Đơn vị timeout/second. Có thể dùng increase() trong cửa sổ phù hợp để đếm timeout mới phát sinh.

### 7.5. Acquisition latency p95

Nếu instrumentation phát histogram bucket cho thời gian lấy connection:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, pool) (
    rate(db_client_connections_acquire_seconds_bucket[5m])
  )
)
~~~

Tên metric trong ví dụ là placeholder logic; thay bằng histogram thực tế. Giữ label le cho classic histogram và tổng hợp theo cùng service/pool trước khi tính quantile.

### 7.6. Utilization theo từng instance

~~~promql
hikaricp_connections_active
/
hikaricp_connections_max
~~~

Legend nên thể hiện service, pool và instance/pod. Nếu dùng multi-pool hoặc labels không khớp, hãy kiểm tra vector matching trước khi publish.

## 8. Database server health

Pool metrics cho biết hành vi từ phía ứng dụng. Cần thêm database exporter/telemetry để hiểu server.

### 8.1. Số connections/sessions

Theo dõi:

- current connections;
- max connections;
- sessions theo state;
- connection attempts/failed connections;
- connection churn;
- số session idle in transaction nếu database cung cấp.

Không giả định mọi database có cùng khái niệm active/idle hoặc cùng metric names.

### 8.2. Query throughput và transaction

Các tín hiệu thường hữu ích:

- transactions committed/rolled back;
- queries/operations per second;
- rows read/written;
- slow query count;
- query duration hoặc statement statistics;
- deadlocks;
- lock waits;
- long-running transactions.

Counter cần rate/increase. Gauge cần xem giá trị hiện tại và xu hướng.

### 8.3. Locks và deadlocks

Lock contention có thể khiến connection bị giữ lâu dù CPU database thấp. Theo dõi:

- blocked sessions;
- lock wait duration;
- deadlock counter/rate;
- long transactions;
- oldest transaction age nếu có.

Khi panel lock tăng, drill-down tới query/transaction theo công cụ database và trace/log context được phép. Không hiển thị SQL literal có secrets hoặc dữ liệu cá nhân trên dashboard chung.

### 8.4. Cache/buffer efficiency

Cache hit ratio có thể hữu ích nhưng phải hiểu công thức của database engine và workload. Một tỷ lệ cao không bảo đảm query nhanh; query có thể chậm vì locks, I/O, CPU hoặc plan kém.

Không so sánh trực tiếp cache hit ratio giữa các database khác engine hoặc exporter nếu semantics khác nhau.

### 8.5. Replication và storage

Với database có replication, theo dõi:

- replication lag;
- replica health;
- replication slot/backlog nếu có;
- disk usage/free space;
- I/O latency;
- checkpoint/flush pressure.

Một replica lag có thể khiến read-after-write hoặc read traffic bị ảnh hưởng dù primary vẫn khỏe.

## 9. PostgreSQL và MySQL: cách đối chiếu exporter

Tên metric phụ thuộc exporter, custom queries, phiên bản và cấu hình. Bảng này chỉ gợi ý các nhóm dữ liệu cần tìm.

| Chủ đề | PostgreSQL | MySQL |
|---|---|---|
| Sessions/connections | pg_stat_activity hoặc metrics exporter tương ứng | Threads_connected/current connection metrics |
| Max connections | server setting max_connections | global variable max_connections |
| Transactions | pg_stat_database counters | global status transaction/command counters |
| Locks/deadlocks | pg_locks, pg_stat_database deadlocks | InnoDB row lock/deadlock status |
| Query stats | pg_stat_statements nếu bật | Performance Schema nếu bật |
| Replication | pg_stat_replication, replay lag | replication status/replica lag |
| Storage | database size, relation/table metrics | table/database size, InnoDB metrics |

### 9.1. PostgreSQL

Một số exporter có thể phát metrics dựa trên pg_stat_database, pg_stat_activity, pg_locks, pg_stat_replication và pg_stat_statements. Các tên metric cụ thể phụ thuộc exporter và custom query configuration.

Khi khám phá:

1. Xác định exporter đang dùng.
2. Kiểm tra metric names và labels trong Prometheus.
3. Phân biệt session state active, idle và idle in transaction.
4. Xem deadlocks/transactions theo database.
5. Kiểm tra replication lag và query statistics nếu đã bật extension/quyền cần thiết.

Không giả định pg_stat_statements đã được bật hoặc exporter có quyền đọc mọi view.

### 9.2. MySQL

Exporter có thể cung cấp metrics từ global status, global variables, InnoDB status và Performance Schema. Ví dụ nhóm cần tìm là threads connected, max connections, aborted connects, slow queries, row lock time và replication state.

Kiểm tra:

1. Exporter version và metric names.
2. MySQL version/edition.
3. Quyền account exporter.
4. Performance Schema/replication instrumentation có bật không.
5. Metric labels có phân biệt instance, role, database và cluster không.

### 9.3. Không ghép metrics khác semantics thành một panel chung

Có thể xây dashboard thống nhất về mặt khái niệm, nhưng phải chuẩn hóa đơn vị và semantics trước. Ví dụ “connections active” của PostgreSQL exporter và “threads running” của MySQL không nhất thiết cùng định nghĩa. Ghi rõ nguồn và phép đo trên panel.

## 10. Theo dõi dịch vụ phụ thuộc bằng RED metrics

Database thường chỉ là một trong nhiều dependencies. Ứng dụng có thể gọi Redis, Kafka, object storage, payment gateway hoặc internal HTTP services.

RED là cách nhìn hữu ích cho mỗi dependency:

- **Rate:** tốc độ request/operation;
- **Errors:** tỷ lệ hoặc số lỗi;
- **Duration:** độ trễ.

### 10.1. Bảng dependency

| Dependency | Rate | Errors | Duration | Tín hiệu bổ sung |
|---|---|---|---|---|
| PostgreSQL/MySQL | queries/transactions | connection/query errors | query/acquire latency | pool, locks, replication |
| Redis | commands/s | command errors/timeouts | command latency | connected clients, evictions, memory |
| Kafka/message broker | produce/consume rate | failures/retries | publish/consume latency | consumer lag, under-replicated partitions |
| HTTP dependency | requests/s | 4xx/5xx/timeouts | client request duration | retries, circuit breaker |
| Object storage | operations/s | failed requests | request duration | throttling, transfer bytes |

### 10.2. Rate và error ratio theo dependency

Nếu application instrumentation có metric counter theo dependency:

~~~promql
sum by (service, dependency) (
  rate(dependency_requests_total[5m])
)
~~~

Error rate:

~~~promql
sum by (service, dependency) (
  rate(dependency_requests_total{outcome="error"}[5m])
)
~~~

Error ratio phải có tử và mẫu cùng grouping:

~~~promql
sum by (service, dependency) (
  rate(dependency_requests_total{outcome="error"}[5m])
)
/
sum by (service, dependency) (
  rate(dependency_requests_total[5m])
)
~~~

Metric names và label outcome là ví dụ; dùng schema đã instrument. Nếu counter chỉ ghi lỗi và không ghi tổng request, không thể tính tỷ lệ đúng từ metric đó.

### 10.3. Dependency latency p95

Với histogram có bucket:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, dependency) (
    rate(dependency_request_duration_seconds_bucket[5m])
  )
)
~~~

Đảm bảo các series cùng đơn vị, cùng operation semantics và giữ le. Nếu có nhiều operation khác nhau, giữ thêm operation hoặc lọc đúng operation.

## 11. Thiết kế dashboard: thứ tự panel và câu hỏi

Một dashboard ứng dụng nên dẫn người trực từ user impact tới thành phần gây ảnh hưởng.

~~~text
[Variables: environment / region / service / database / dependency]
[Time range + refresh]

1. User impact
   - Request rate, error ratio, p95/p99
   - Availability / SLO burn
   - Freshness / No data

2. Application connection pools
   - Active / Idle / Pending / Max
   - Utilization by service/pool
   - Acquire latency p95
   - Timeout rate

3. Database server
   - Current sessions vs max
   - Active/idle/idle-in-transaction
   - Query rate and duration
   - Locks / deadlocks / long transactions
   - Replication lag / storage

4. Dependencies
   - RED by dependency
   - Redis / broker / HTTP client health
   - Retry / circuit breaker / queue lag

5. Investigation
   - Logs by service/database
   - Trace links and DB spans
   - Slow query / database console links
   - Runbook / deployment annotations
~~~

### 11.1. Hàng đầu phải cho biết tác động

Nếu pool pending tăng nhưng user-facing latency và errors bình thường, mức độ khẩn cấp khác với trường hợp checkout 5xx tăng. Hàng đầu nên có tín hiệu trải nghiệm người dùng, sau đó mới là tài nguyên nội bộ.

### 11.2. Pool panels phải có cả count và ratio

Một utilization 90% ở pool max 10 nghĩa là 9 connections; 90% ở pool max 200 nghĩa là 180 connections. Hiển thị active, max, pending và ratio giúp người trực không diễn giải ratio tách rời capacity.

### 11.3. Phân rã theo instance

Một tổng service có thể che một pod bị nóng. Cung cấp drill-down theo instance/pod, nhưng không để dashboard overview có hàng trăm series mặc định. Dùng Top N, table hoặc dashboard chi tiết.

### 11.4. Gắn deployment annotations

Đánh dấu rollout, migration, failover, configuration changes và maintenance. Annotation giúp so sánh thời điểm thay đổi với pool saturation/query latency, nhưng sự trùng thời gian chưa chứng minh causation.

## 12. Grafana variables và labels

### 12.1. Variables thường dùng

- environment: prod/staging/lab;
- region hoặc cluster;
- service;
- database/database role;
- pool;
- dependency;
- instance/pod.

Đặt variables theo thứ tự cha-con nếu options phụ thuộc nhau. Khi đổi environment, xác minh service/database/pool options được refresh và không giữ lựa chọn cũ.

### 12.2. Phân biệt pool với database

Một service có thể có nhiều pools: read/write, primary/replica, reporting hoặc tenant-specific. Variable pool phải ánh xạ tới label pool thật; không thay bằng tên database nếu hai khái niệm khác nhau.

### 12.3. Multi-value và All

Khi bật multi-value, query cần matcher tương thích, thường dùng regex matcher thay cho equality. Kiểm tra query sau nội suy trong Query Inspector. All có thể mở rộng tới hàng trăm pools/instances; giới hạn phạm vi hoặc cung cấp dashboard drill-down.

### 12.4. Không dùng variables làm ranh giới bảo mật

Chọn environment=prod không phải cơ chế phân quyền. RBAC, datasource permissions, tenant isolation và database credentials phải thực thi độc lập.

## 13. Transformations và bảng so sánh pool

Một Table panel có thể kết hợp:

- active connections;
- idle connections;
- max capacity;
- pending;
- timeout rate;
- acquisition p95.

### 13.1. Join theo khóa, không theo thứ tự dòng

Nếu mỗi query trả một frame, join theo service, pool và instance khi muốn so sánh cùng một pool trên cùng một replica. Không join theo row position vì thứ tự series có thể thay đổi.

~~~text
Query A: service | pool | instance | active
Query B: service | pool | instance | max
Query C: service | pool | instance | pending
                         |
                    Join by fields
                         |
Table: service | pool | instance | active | max | pending
~~~

### 13.2. Giữ labels định danh tới cuối

Không ẩn service, pool hoặc instance trước khi join. Sau khi hoàn tất join và tính toán, có thể sắp xếp/ẩn các field phụ.

### 13.3. Reduce và Last

Gauge pool active/max thường cần giá trị hiện tại hoặc last non-null. Nhưng nếu panel dùng Last not null, phải hiển thị freshness để người xem không nhầm giá trị cũ là hiện tại. Với latency histogram, cần query quantile theo thời gian hoặc instant phù hợp, không Reduce tùy tiện thành một số không rõ cửa sổ.

## 14. Cảnh báo pool và database

Alert nên phản ánh tác động và kéo dài, không chỉ một ngưỡng utilization tức thời.

### 14.1. Các tín hiệu cảnh báo kết hợp

| Alert concept | Điều kiện gợi ý | Vì sao |
|---|---|---|
| Pool waiting | Pending > 0 liên tục | Request phải chờ connection |
| Pool saturation | Utilization cao kéo dài cùng pending/acquire latency | Capacity đang gần cạn |
| Connection timeout | Timeout rate hoặc increase vượt baseline | Request không lấy được connection |
| DB connection exhaustion | Current connections gần max và connection errors tăng | Server khó nhận thêm clients |
| Query latency | p95/p99 vượt SLO trong thời gian đủ dài | Database/dependency ảnh hưởng request |
| Lock contention | Blocked sessions/lock wait/deadlocks tăng | Transaction bị chặn |
| Replication lag | Lag vượt yêu cầu consistency/freshness | Read replica có thể stale |
| Dependency error | Error ratio tăng cùng user impact | Downstream ảnh hưởng ứng dụng |

Ngưỡng phải dựa trên SLO, capacity test, workload baseline và policy của database. Không dùng một con số utilization cố định cho mọi service.

### 14.2. Tránh alert chỉ theo active/max

Active/max 95% trong vài giây có thể là burst ngắn không gây vấn đề. Alert tốt hơn khi kết hợp:

- pending > 0;
- acquire latency tăng;
- timeout phát sinh;
- user-facing latency/error tăng;
- tình trạng kéo dài một khoảng đã chọn.

### 14.3. Alert theo từng instance và toàn service

- Alert theo instance giúp tìm pod nóng.
- Alert theo service phản ánh tổng capacity và ảnh hưởng chung.
- Alert database server giúp nhận biết giới hạn dùng chung.

Không chỉ alert tổng service; một pod có thể bão hòa trong khi các pod khác còn rảnh.

## 15. Logs và traces cho điều tra connection pool

Metrics phát hiện saturation, nhưng logs/traces thường giải thích request nào chờ và query nào giữ connection.

### 15.1. Trace spans

Instrument database client có thể tạo spans cho acquire/execute nếu library hỗ trợ. Kiểm tra:

- span duration;
- database system/name;
- operation;
- error status;
- peer/server;
- connection acquisition nếu instrumentation phát riêng;
- trace context qua service boundary.

Không phải mọi database instrumentation đều tách riêng acquire time và SQL execution time.

### 15.2. Logs

Tìm log pattern:

- connection acquisition timeout;
- connection validation failure;
- database unavailable;
- authentication failure;
- deadlock detected;
- query timeout;
- pool shutdown/reinitialization.

Không ghi password, connection string có secret hoặc SQL parameter nhạy cảm vào dashboard.

### 15.3. Data links

Từ panel pending/timeout:

- mở Loki theo service, pool, instance và time range;
- mở Tempo theo trace ID nếu có exemplar hoặc trace ID;
- mở runbook về pool sizing/DB connection limits.

Từ trace DB span:

- mở logs trong khoảng span;
- mở dashboard database theo database/instance;
- giữ environment và region khi datasource đích có labels tương ứng.

### 15.4. Correlation không đồng nghĩa nhân quả

Pool pending và DB latency cùng tăng có thể cùng do một nguyên nhân, nhưng cũng có thể một bên là hậu quả. So sánh timestamps, query duration, lock waits, network metrics và deployment changes trước khi kết luận.

## 16. Data freshness, No data và sai lệch telemetry

Một pool dashboard có thể hiển thị giá trị cuối cùng ngay cả khi exporter đã ngừng scrape.

Kiểm tra:

- up của exporter/target;
- last sample timestamp;
- scrape errors;
- datasource query errors;
- pool metrics có biến mất khi application replica restart không;
- database exporter có quyền và còn kết nối không.

### 16.1. No data không phải zero

Nếu pool metric biến mất, không có nghĩa active connections = 0. Có thể application process chết, exporter lỗi hoặc label selector sai.

### 16.2. Pool metrics và server metrics có độ trễ khác nhau

Application metrics có thể được scrape mỗi 15 giây; database metrics qua exporter có thể có scrape duration khác hoặc query tốn thời gian. Khi so hai panel, kiểm tra timestamp và freshness.

### 16.3. Cardinality

Không đưa raw SQL, query text, connection ID hoặc request ID vào labels. Dùng operation/query fingerprint đã chuẩn hóa nếu có. Giới hạn labels như service, pool, database, instance, region ở mức kiểm soát được.

## 17. Case study: checkout tăng latency do pool saturation

### 17.1. Hiện tượng

Sau một lần phát hành, checkout p95 tăng từ 220 ms lên 1,8 s. Error ratio tăng nhẹ. Dashboard pool cho thấy:

- active connections gần max;
- pending tăng trên một số replicas;
- acquisition p95 tăng;
- timeout counter bắt đầu tăng.

Database server current connections vẫn còn dưới max_connections.

### 17.2. Giả thuyết ban đầu

Có thể pool max quá thấp, connection bị giữ lâu, query chậm, lock contention hoặc một dependency khiến transaction mở lâu.

Không kết luận database hết connection chỉ từ pool saturation.

### 17.3. Kiểm tra

1. So sánh active/max/pending theo từng pod.
2. Kiểm tra query acquisition latency và timeout rate.
3. Mở traces có DB spans dài.
4. Kiểm tra PostgreSQL/MySQL locks, active sessions và long transactions.
5. Xem deployment annotation và thay đổi transaction boundaries.
6. Kiểm tra dependency HTTP/payment được gọi trong khi transaction còn mở hay không.
7. So connection budget với số replicas thực tế.

### 17.4. Kết quả giả định

Trace cho thấy checkout mở transaction, gọi một dịch vụ pricing qua HTTP trong transaction, sau đó mới trả connection. Pricing chậm làm connection bị giữ lâu. Pool đạt max và request mới phải chờ, dù database server chưa hết giới hạn tổng connections.

### 17.5. Hướng xử lý

- Rút ngắn transaction scope;
- không giữ connection trong lúc chờ HTTP dependency nếu kiến trúc cho phép;
- tối ưu query/lock;
- xem xét pool sizing sau khi đo capacity;
- điều chỉnh timeout theo deadline tổng request;
- bổ sung alert pending/acquisition latency;
- xác minh sau thay đổi bằng cùng dashboard và workload.

Tăng pool max ngay lập tức có thể đẩy nhiều connection hơn vào database và làm vấn đề nặng hơn. Phải kiểm tra connection budget và database capacity trước.

## 18. Lab: tạo dashboard theo dõi pool và database dependencies

### 18.1. Điều kiện đầu vào

- Grafana có Prometheus datasource;
- application pool metrics đã được export;
- database exporter hoặc telemetry tương thích;
- Loki/Tempo nếu thực hiện drill-down;
- dữ liệu lab hoặc môi trường được phép kiểm tra.

Nếu lab không có metric HikariCP, dùng metric tương đương của pool thực tế và ghi lại mapping. Không giả định metric name trong ví dụ đã tồn tại.

### 18.2. Bước A — Khám phá metric pool

Trong Explore Prometheus, tìm các metric có tên liên quan active, idle, pending, max, timeout và acquisition duration.

Ví dụ kiểm tra:

~~~promql
hikaricp_connections_active
~~~

Ghi labels thực tế: service, pool, instance, environment. Nếu metric không có, ghi instrumentation/exporter dependency thiếu.

### 18.3. Bước B — Tạo panel pool

Tạo các panels:

1. Active connections theo service/pool.
2. Idle connections.
3. Pending theo instance.
4. Utilization active/max.
5. Timeout rate.
6. Acquisition latency p95 nếu có histogram.

Đặt units, legend và descriptions rõ ràng. Hiển thị max capacity cạnh active count.

### 18.4. Bước C — Thêm database server metrics

Chọn các metric exporter thực có:

- current sessions/connections;
- configured maximum;
- active/idle state;
- deadlocks/locks;
- transaction/query throughput;
- replication lag nếu có.

Tạo panel current/max và các time series quan trọng. Ghi rõ engine, exporter và semantics.

### 18.5. Bước D — Thêm dependency RED

Nếu có metric client dependency:

~~~promql
sum by (service, dependency) (
  rate(dependency_requests_total[5m])
)
~~~

~~~promql
sum by (service, dependency) (
  rate(dependency_request_duration_seconds_count[5m])
)
~~~

Query thứ hai chỉ là ví dụ nếu metric histogram có _count; chọn query phù hợp metric thật. Dùng histogram bucket để tính latency quantile, và counter errors riêng để tính error ratio.

### 18.6. Bước E — Tạo variables

Tạo variables environment, service, pool, database và dependency theo labels thực. Thử single-value, multi-value và All. Xác minh query sau nội suy và tránh lựa chọn All làm dashboard quá nặng.

### 18.7. Bước F — Thêm Table so sánh

Join active, max và pending theo service/pool/instance. Kiểm tra:

- join theo field labels;
- không join theo thứ tự dòng;
- rows thiếu dữ liệu không bị hiểu thành zero;
- sorting theo utilization hoặc pending;
- link từ row sang dashboard/Explore chi tiết.

### 18.8. Bước G — Thử tình huống saturation trong lab

Dùng load test được phép hoặc fixture đã chuẩn bị để tạo mức concurrency cao trong môi trường lab. Quan sát:

- active tiến gần max;
- pending có xuất hiện không;
- acquisition latency thay đổi thế nào;
- timeout counter có tăng không;
- database sessions/locks có tăng không;
- user-facing latency có bị ảnh hưởng không.

Không tạo tải hoặc giữ transaction lâu trên production để làm bài thử.

### 18.9. Bước H — Kiểm tra quyền và freshness

Thử bằng Viewer. Xác minh panel không lộ SQL/credentials. Tạo hoặc chọn trường hợp exporter No data trong lab và kiểm tra dashboard thể hiện Unknown/stale rõ ràng, không hiện zero giả.

## 19. Troubleshooting nhanh

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Active gần max, pending = 0 | Burst ngắn hoặc pool vừa đủ capacity | Xem duration và user latency |
| Active gần max, pending tăng | Pool saturation | Acquisition latency, timeout, query duration |
| Pool pending tăng, DB connections thấp | Pool max thấp, pool metrics sai hoặc connection creation lỗi | Pool config, network/auth, per-instance metrics |
| DB connections gần max, pool utilization thấp | Nhiều clients/pools khác hoặc admin/workers | Client attribution, all services, connection budget |
| Active tăng dần, idle giảm | Connection leak hoặc transaction giữ lâu | Pool leak detection, long transactions, traces |
| Timeout tăng nhưng active thấp | Connection creation/auth/network issue hoặc metric mapping | Creation failures, DB availability, labels |
| Query latency tăng, pool bình thường | DB engine, locks, I/O hoặc query plan | DB metrics, slow query, trace DB span |
| Pool bão hòa ở một pod | Traffic imbalance hoặc replica-specific issue | Per-instance request rate, pool metrics |
| DB exporter No data | Exporter down/permissions/scrape failure | up, logs exporter, credentials policy |
| Replication lag tăng | Replica overload/network/replication issue | Replica metrics, I/O, WAL/binlog flow |
| Redis latency tăng | Cache saturation/network/large command | RED, connected clients, slow operations |
| Kafka lag tăng | Consumer throughput thấp hoặc broker issue | Produce/consume rate, partition lag |
| HTTP dependency timeout | Downstream latency, retries, circuit breaker | Trace spans, error rate, retry metrics |
| Table join có giá trị sai | Join theo row order hoặc labels thiếu | Join by service/pool/instance |
| Utilization > 100% | Active/max không cùng labels/units hoặc metric semantics sai | Query Inspector, raw series, pool mapping |
| Dashboard hiện zero khi exporter mất | No data bị zero-fill | Freshness, up, null handling |

## 20. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách làm đúng |
|---|---|---|
| Gọi pool active là database active sessions | Hai tầng đo khác nhau | Đặt tên panel theo nguồn |
| Chỉ xem tổng service | Một pod có thể bão hòa | Có drill-down per instance |
| Chỉ alert active/max | Không cho biết request có chờ hay không | Kết hợp pending, acquire latency, timeout và SLO |
| Tăng pool max khi thấy pending | Có thể làm DB hết connections | Tính connection budget và tìm lý do giữ connection |
| Cộng max của mọi service mà quên autoscaling | Tổng capacity thực tế có thể lớn hơn dự kiến | Tính replicas tối đa và rolling overlap |
| Lấy average utilization của pods | Che pod nóng | Xem max và phân bố theo instance |
| Dùng rate() trên gauge active | Sai semantics | Dùng giá trị gauge hoặc delta phù hợp |
| Dùng timeout counter thô | Không thấy tốc độ phát sinh mới | rate()/increase() |
| Dùng metric name ví dụ như chuẩn chung | Exporter/version có thể khác | Khám phá metric thật |
| Gộp pool read/write | Capacity và workload khác nhau | Giữ label pool |
| Xem database connection thấp là khỏe | Có thể pool max thấp hoặc app không tạo được connection | Đối chiếu acquire failures và user impact |
| Đếm logs để thay error rate | Một request có thể tạo nhiều logs | Dùng request metrics |
| Cache hit ratio cao nghĩa query tốt | Không phản ánh locks, CPU hoặc I/O | Xem nhiều tín hiệu |
| No data là zero | Exporter/target có thể mất | Hiển thị Unknown/freshness |
| Dashboard dùng All mặc định | Query có thể quá rộng | Default scope hợp lý, drill-down riêng |
| Dùng Admin cho mọi người để mở logs | Vi phạm least privilege | RBAC và datasource permissions |
| Kết luận deployment gây lỗi chỉ từ annotation | Tương quan thời gian chưa phải nhân quả | So trace, query, lock và thay đổi |
| Giữ connection trong lúc gọi HTTP dependency | Làm pool bị chiếm trong thời gian chờ | Rút ngắn transaction/connection scope |
| Chỉ theo dõi DB server | Không thấy pool wait ở ứng dụng | Thu cả application pool metrics |

## 21. Bài tập tự đánh giá

### Bài tập A — Phân biệt hai lớp

Một service có pool active=18, max=20, pending=5. Database server có 150 connections trên max=500. Có thể kết luận database hết connections không? Cần kiểm tra thêm điều gì?

### Bài tập B — Connection budget

Có 10 replicas checkout, mỗi pool max 24; 5 replicas payment, mỗi pool max 16; worker tối đa 30 connections; reporting tối đa 20. Tính capacity lý thuyết. Nếu database max_connections=400 và reserved=40, phần capacity ứng dụng có thể dùng là bao nhiêu? Còn dư bao nhiêu?

**Đáp án:** 10×24 + 5×16 + 30 + 20 = 340. App budget 400−40 = 360. Còn dư 20 connections theo giả định; cần tính thêm clients khác và rollout overlap.

### Bài tập C — Chọn alert

Pool utilization 96% trong 10 giây, pending=0, timeout=0. Một tuần sau utilization 88% kéo dài 10 phút, pending tăng liên tục và acquisition p95 vượt SLO. Tình huống nào đáng alert hơn? Giải thích.

### Bài tập D — Query PromQL

Viết query cho:

1. Active connections tổng theo service/pool.
2. Pending lớn nhất theo instance.
3. Timeout rate theo service.
4. Utilization tổng theo service/pool.
5. Instance có utilization cao nhất.

Nêu labels cần giữ và điều kiện để phép chia active/max matching đúng.

### Bài tập E — Query chậm hay pool nhỏ?

Trace cho thấy acquire 600 ms, SQL execute 15 ms. Pool active gần max, pending tăng. Hãy đề xuất giả thuyết và các panel/log cần xem trước khi tăng pool size.

### Bài tập F — Database server connections thấp

Pool timeout tăng nhưng current DB connections thấp. Nêu ít nhất bốn nguyên nhân có thể xảy ra: pool max, connection creation, authentication, network, datasource mapping hoặc app lifecycle.

### Bài tập G — Dependency giữ connection

Một transaction mở connection rồi gọi HTTP pricing trong 800 ms trước khi commit. Vì sao pool có thể bão hòa dù SQL query nhanh? Đề xuất thay đổi transaction scope và cách kiểm chứng bằng trace.

### Bài tập H — PostgreSQL và MySQL metrics

Vì sao không nên dùng cùng một metric name và ngưỡng cho active sessions giữa PostgreSQL và MySQL nếu exporter định nghĩa khác nhau? Hãy nêu cách ghi schema, unit và source trên dashboard.

### Bài tập I — Table transformations

Query A trả active theo service/pool/instance, Query B trả max theo cùng labels nhưng thứ tự series khác nhau. Vì sao join theo row position sai? Hãy xác định join keys đúng.

### Bài tập J — No data

Exporter biến mất và panel active connections hiện 0 do zero-fill. Giải thích rủi ro và cách dùng up, freshness, null/No data state để tránh báo database khỏe giả.

### Bài tập K — Dependency RED

Redis request rate ổn định, error ratio thấp nhưng p99 latency tăng mạnh. Hãy nêu các metrics bổ sung như connected clients, evictions, command duration, network và slow operations cần xem.

## 22. Checklist nghiệm thu dashboard database và dependencies

- [ ] Đã phân biệt application pool metrics với database server sessions.
- [ ] Có active, idle, pending, max và timeout nếu instrumentation hỗ trợ.
- [ ] Có acquisition latency hoặc connection creation latency nếu có.
- [ ] Có labels service, pool, instance/pod và environment cần thiết.
- [ ] Đã kiểm tra metric names thực tế của pool library/exporter.
- [ ] Pool utilization được tính trên cùng labels/capacity.
- [ ] Có panel tổng service và drill-down per instance.
- [ ] Có connection budget tính theo replicas tối đa, workers và clients khác.
- [ ] Đã tính reserved connections và rolling deployment overlap.
- [ ] Có database current connections so với max.
- [ ] Có query/transaction throughput và latency.
- [ ] Có locks, deadlocks và long transaction signals nếu backend cung cấp.
- [ ] Có replication lag/storage khi kiến trúc sử dụng replica.
- [ ] Dependency RED metrics giữ đúng service/dependency labels.
- [ ] Histogram quantile giữ label le và unit đúng.
- [ ] Counter dùng rate()/increase(), gauge không dùng rate tùy tiện.
- [ ] Variables single/multi/All đã kiểm tra nội suy.
- [ ] Table transformations join theo service/pool/instance.
- [ ] Legend và titles phân biệt pool với database server.
- [ ] No data, stale sample, zero và query error được phân biệt.
- [ ] Có links sang Loki/Tempo/runbook với đúng time range và scope.
- [ ] Có annotations cho deploy/migration/failover.
- [ ] Alert kết hợp pending, acquisition latency, timeout và user impact.
- [ ] Ngưỡng alert dựa trên baseline/SLO/capacity test, không dùng số chung.
- [ ] Đã thử bằng Viewer và đúng datasource permissions.
- [ ] Không hiển thị secrets hoặc SQL parameters nhạy cảm.
- [ ] Có lab hoặc bằng chứng kiểm thử per-instance và service-wide.
- [ ] Dashboard provisioning và datasource UIDs được kiểm tra ở môi trường đích.

## 23. Ghi nhớ

**Pool saturation, database connection exhaustion và dependency latency là ba trạng thái khác nhau.** Pool metrics cho biết ứng dụng có connection để phục vụ request hay đang phải chờ; database metrics cho biết server còn capacity và đang xử lý session/query ra sao; dependency RED metrics và traces giúp tìm thành phần khiến connection bị giữ lâu.

Dashboard tốt phải có cả góc nhìn service-wide và per-instance, hiển thị active/idle/pending/max/timeout cùng user impact, tính connection budget theo số replicas tối đa và các clients dùng chung, rồi nối sang database locks, query latency, logs và traces. Hãy kiểm tra metric names theo exporter thực tế, giữ đúng labels và phân biệt No data với zero. Khi pool đầy, tìm nguyên nhân giữ connection trước khi tăng giới hạn; mọi thay đổi pool size đều phải được đối chiếu với capacity của database server.
