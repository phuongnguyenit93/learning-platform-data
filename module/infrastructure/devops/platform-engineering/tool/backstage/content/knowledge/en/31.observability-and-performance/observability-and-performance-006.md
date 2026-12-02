# Đo tải cơ sở dữ liệu, cache và kết nối tới dịch vụ ngoài

Backstage là một ứng dụng tổng hợp nhiều backend plugin và hệ thống tích hợp. Một thao tác tưởng như đơn giản trên portal, chẳng hạn tìm service trong Software Catalog, mở TechDocs hoặc chạy Software Template, có thể tạo truy vấn database, đọc cache, gọi Git provider, tải nội dung repository và tương tác với nhiều dịch vụ bên ngoài. Khi portal chậm, CPU của Backstage chưa chắc là nguyên nhân; bottleneck có thể nằm ở connection pool, query database, cache miss, DNS/TLS, API quota hoặc dịch vụ phụ thuộc.

Bài học này thuộc chương **Quan sát và hiệu năng** của module DEVOPS_BACKSTAGE. Module hướng dẫn xây dựng cổng thông tin lập trình viên với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời thực hành phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai portal an toàn. Người học sẽ đo tải database, cache và kết nối tới dịch vụ ngoài trong kiến trúc Backstage; xây baseline, đọc metric/log/trace, xác định bottleneck, ước lượng capacity và kiểm chứng bằng bài load test có kiểm soát.

## 1. Mục tiêu thực hành

Sau bài này, người học có thể:

1. Phân rã một thao tác Backstage thành các bước frontend, backend plugin và dependency.
2. Đo database connection pool, query latency, active sessions, lock wait và transaction.
3. Đánh giá cache hit/miss, latency, eviction, memory và tính đúng đắn của invalidation.
4. Đo outbound connection tới Git provider, Kubernetes API, object storage, identity provider và dịch vụ khác.
5. Phân biệt latency của ứng dụng với latency của dependency.
6. Dùng metrics, structured logs và distributed traces để tìm bottleneck.
7. Ước lượng connection budget, concurrency và headroom.
8. Thiết kế load test phản ánh hành vi thực tế của developer portal.
9. Đề xuất tuning an toàn cho pool, cache, timeout, retry và concurrency.
10. Xác minh hiệu quả sau thay đổi bằng cùng workload và cùng cửa sổ đo.

## 2. Vì sao phải đo cả ba nhóm dependency?

Backstage backend thường dựa vào database để lưu trạng thái Catalog, Scaffolder và dữ liệu plugin; cache để tránh tính toán hoặc truy vấn lặp; và các kết nối outbound để lấy thông tin từ hệ thống khác.

~~~mermaid
flowchart TD
    U["Developer / Browser"] --> F["Backstage Frontend"]
    F --> B["Backstage Backend"]
    B --> P["Core and Plugin Services"]
    P --> DB[("Database")]
    P --> C[("Cache")]
    P --> G["Git Provider API"]
    P --> K["Kubernetes API"]
    P --> T["TechDocs Storage"]
    P --> I["Identity Provider"]
    P --> O["Other External Services"]
~~~

Các triệu chứng có thể giống nhau nhưng nguyên nhân khác nhau:

- Database pool cạn: request chờ lấy connection dù query thực tế nhanh.
- Query chậm: connection đã được cấp nhưng database mất nhiều thời gian xử lý.
- Cache miss tăng: request phải đọc database hoặc gọi dịch vụ ngoài nhiều hơn.
- Cache stale: portal phản hồi nhanh nhưng hiển thị metadata cũ.
- External API chậm: backend giữ connection và worker lâu hơn, kéo theo pool cạn.
- Rate limit: Git provider trả 429, retry làm tăng thêm tải.
- DNS/TLS lỗi: kết nối thất bại trước khi request tới ứng dụng đích.

Nếu chỉ nhìn CPU hoặc request latency tổng, nhóm khó phân biệt các trường hợp này. Cần đo riêng từng hop và liên kết chúng bằng trace/correlation ID.

## 3. Mô hình tải của developer portal

Không phải mọi thao tác Backstage đều tạo tải giống nhau.

| Hành vi | Công việc backend có thể phát sinh | Dependency thường liên quan |
| --- | --- | --- |
| Mở Catalog entity | Đọc entity, relations và metadata | Database, cache |
| Tìm kiếm Catalog | Query/filter/pagination | Database, search backend nếu có |
| Refresh entity | Đọc repository, parse descriptor, xử lý relations | Git provider, database |
| Mở TechDocs | Tìm metadata và tải tài liệu đã build | Database, object storage |
| Chạy Software Template | Tạo task, fetch skeleton, publish repository, register entity | Database, Git provider, Scaffolder actions |
| Xem Kubernetes plugin | Đọc cluster/resource state | Kubernetes API, cache |
| Đăng nhập | Xác thực và đồng bộ profile/group | Identity provider, database/cache |
| Mở plugin DevOps | Lấy build/deploy/quality data | API của công cụ ngoài |

Một portal có thể phục vụ nhiều nhóm người dùng và nhiều kiểu tải:

- Tải tương tác: mở trang, tìm kiếm, điều hướng.
- Tải nền: Catalog refresh, provider sync, scheduled task.
- Tải burst: onboarding campaign hoặc nhiều template chạy cùng lúc.
- Tải tích hợp: plugin gọi Git, CI, Kubernetes hoặc cloud APIs.
- Tải quản trị: import hàng loạt entity, migration hoặc reindex.

Đo tải phải bao gồm cả request tương tác và background workload. Một dashboard chỉ đo HTTP request từ browser có thể bỏ sót provider sync hoặc task nền gây áp lực database.

## 4. Xác định SLI và baseline trước khi tuning

Baseline là tập số liệu đại diện cho trạng thái hoạt động bình thường trước khi thay đổi. Không chọn một khoảng thời gian bất thường hoặc chỉ đo khi portal ít người dùng.

### SLI cần theo dõi

| Nhóm | SLI gợi ý |
| --- | --- |
| User experience | HTTP latency p50/p95/p99, error rate, page/API success |
| Database | Pool acquire wait, query latency, active connections, lock wait |
| Cache | Hit ratio, miss rate, operation latency, eviction |
| External calls | Connect time, request latency, timeout, 429/5xx |
| Background work | Task duration, queue age, provider refresh duration |
| Capacity | CPU, memory, file descriptors, sockets, DB connection budget |
| Correctness | Catalog freshness, entity processing error, task completion |

### Ghi lại điều kiện đo

Mỗi baseline nên có:

- Thời gian bắt đầu/kết thúc và timezone.
- Backstage version và plugin versions.
- Số backend replicas/processes.
- Database engine, size và pool configuration.
- Cache implementation/topology.
- External provider quota/region.
- Số user hoạt động và request mix.
- Background refresh/task schedule.
- Thay đổi triển khai hoặc incident đang diễn ra.

Không so sánh hai lần đo nếu một lần chạy 1 backend replica, lần khác chạy 5 replica mà không chuẩn hóa request volume và concurrency.

### Đọc percentile thay vì chỉ mean

Mean latency có thể che giấu một nhóm request chậm. Theo dõi p50, p95 và p99 cùng request count. Với histogram phân tán qua nhiều instance, aggregate buckets trước khi tính percentile; không lấy trung bình p95 của từng instance.

## 5. Đo database connection pool

Backstage backend dùng database service để các plugin truy cập database. Nhiều triển khai dùng PostgreSQL và connection pool do database client quản lý. Pool giúp tái sử dụng connection, giảm chi phí thiết lập kết nối, nhưng giới hạn pool quá thấp có thể khiến request chờ; quá cao có thể làm database quá tải.

### Các số liệu quan trọng

| Metric | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Pool size / max | Số connection tối đa trong pool | Luôn chạm max |
| Active connections | Connection đang được sử dụng | Tăng liên tục hoặc giữ lâu |
| Idle connections | Connection sẵn sàng tái sử dụng | Quá nhiều so với nhu cầu |
| Pending acquires | Request đang chờ connection | Tăng khi traffic tăng |
| Acquire wait p95/p99 | Thời gian lấy connection | Tăng dù query latency không đổi |
| Connection create rate | Tốc độ mở connection mới | Cao bất thường, churn |
| Connection errors | Lỗi tạo hoặc dùng connection | Timeout, refused, auth failure |
| Transaction duration | Thời gian transaction giữ connection | Transaction dài hoặc bị treo |

### Phân biệt pool wait và query time

Thời gian database operation từ góc nhìn backend có thể gồm:

\[
T_{db\_operation} = T_{pool\_wait} + T_{query} + T_{result\_handling}
\]

Nếu pool wait tăng nhưng query time ổn định, tăng pool chưa chắc là giải pháp tốt; cần xem connection bị giữ lâu, transaction mở quá lâu hoặc external call đang nằm bên trong transaction.

Nếu query time tăng trong khi pool wait thấp, điều tra query plan, index, lock, I/O và database saturation.

### Ước lượng connection budget

Tổng connection tối đa từ ứng dụng gần đúng:

\[
C_{app,max} = N_{replicas} \times P_{max}
\]

Nếu Backstage chạy 4 backend replicas và mỗi replica có pool max 10, ứng dụng có thể mở tới 40 connection cho pool đó. Cần cộng các pool khác, migration jobs, admin clients, monitoring và ứng dụng dùng chung database.

Ngân sách database:

\[
C_{db,total} = C_{backstage} + C_{plugins} + C_{jobs} + C_{other} + C_{admin}
\]

Không đặt pool max bằng toàn bộ giới hạn kết nối của PostgreSQL. Database cần connection cho replication, maintenance, monitoring và các workload khác. Giữ headroom theo capacity plan.

### Ví dụ cấu hình khái niệm

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: postgres.internal
      port: 5432
      database: backstage
      user: backstage
      # Secret lấy từ secret manager hoặc env injection
    # Pool options phụ thuộc database client và phiên bản Backstage.
    # Chỉ đặt min/max sau khi kiểm tra schema cấu hình đang dùng.
~~~

Ví dụ trên minh họa cấu trúc database config, không phải một pool profile hoàn chỉnh. Cách khai báo pool và tên option cần được xác nhận theo Backstage version, database client và schema config hiện tại. Không đưa password thật vào file cấu hình được commit.

## 6. Đo tải PostgreSQL

Khi dùng PostgreSQL, có thể kết hợp database statistics, query telemetry và dashboard của managed database.

### Connection state

~~~sql
SELECT
    state,
    COUNT(*) AS connections
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state
ORDER BY connections DESC;
~~~

Truy vấn này cho biết số session theo state trong database hiện tại. Có thể xem thêm application_name, wait_event_type, wait_event và thời gian transaction để tìm session chờ lâu.

~~~sql
SELECT
    pid,
    application_name,
    usename,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS query_age,
    left(query, 160) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
  AND state <> 'idle'
ORDER BY query_start NULLS LAST;
~~~

Không công khai query text nếu có thể chứa dữ liệu nhạy cảm. Hạn chế quyền đọc view và chỉ hiển thị thông tin cần thiết.

### Transaction và lock

~~~sql
SELECT
    pid,
    application_name,
    state,
    now() - xact_start AS transaction_age,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
~~~

Transaction giữ connection lâu có thể làm pool cạn. Đặc biệt kiểm tra code giữ transaction trong lúc gọi Git provider, object storage hoặc API bên ngoài. Transaction database nên được giữ ngắn và không bao quanh network call chậm nếu không có lý do rõ ràng.

### Database-level counters

~~~sql
SELECT
    datname,
    numbackends,
    xact_commit,
    xact_rollback,
    blks_read,
    blks_hit,
    tup_returned,
    tup_fetched
FROM pg_stat_database
WHERE datname = current_database();
~~~

Đây là counter tích lũy từ khi statistics được reset hoặc database khởi động. Để tính rate, lấy delta theo thời gian và xử lý trường hợp reset/restart. blks_hit và blks_read ở cấp database không thay thế đầy đủ metric cache của hệ điều hành hoặc storage.

### Query performance

Nếu đã bật và được phép sử dụng pg_stat_statements, có thể xếp hạng query theo tổng thời gian hoặc mean execution time:

~~~sql
SELECT
    calls,
    total_exec_time,
    mean_exec_time,
    rows,
    left(query, 160) AS query_sample
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
~~~

Extension pg_stat_statements cần được cài đặt/cấu hình bởi database administrator. Query text có thể chứa thông tin nhạy cảm tùy cách query được tạo; áp dụng quyền và redaction phù hợp.

### Những dấu hiệu bottleneck

- Active connection gần giới hạn và pending acquire tăng.
- Query p95 tăng cùng lock wait.
- Transaction idle-in-transaction kéo dài.
- Rollback hoặc deadlock tăng.
- Buffer/cache hit giảm cùng I/O tăng.
- Một query chiếm phần lớn total execution time.
- Connection churn cao do pool bị tạo/hủy liên tục.

Không tăng giới hạn kết nối hoặc pool size trước khi hiểu nguyên nhân. Nhiều connection đồng thời có thể làm tăng context switching, memory và lock contention.

## 7. Đo cache hit, miss và eviction

Backstage có cache service abstraction để plugin lưu dữ liệu tạm hoặc kết quả tính toán. Backend có thể dùng implementation trong memory hoặc một cache service phân tán tùy cấu hình và plugin. Không mặc định mọi Backstage instance đều dùng Redis.

### Metric cache cần có

| Metric | Ý nghĩa | Cách đọc |
| --- | --- | --- |
| Hits | Cache trả được dữ liệu | Tăng khi workload lặp lại |
| Misses | Không có entry phù hợp | Tăng có thể làm database/external load tăng |
| Hit ratio | Tỷ lệ hit trên tổng lookup | Cần xem theo cache scope và workload |
| Get/set latency | Thời gian đọc/ghi cache | Tách client latency và server latency nếu có |
| Evictions | Entry bị loại do memory/policy | Tăng có thể gây miss storm |
| Expirations | Entry hết TTL | Tăng đồng loạt có thể tạo thundering herd |
| Memory usage | Bộ nhớ cache sử dụng | Cần headroom cho peak |
| Connection count | Client connection tới cache | So với pool/limit của cache server |
| Error/timeout | Cache không truy cập được | Xem fallback và dependency impact |

Hit ratio thường được tính:

\[
HitRatio = \frac{Hits}{Hits + Misses}
\]

Chỉ số này có ý nghĩa khi hits và misses cùng cache scope, cùng time window và cùng semantics. Một hit ratio cao không bảo đảm cache đúng hoặc response mới; cần kiểm tra freshness và invalidation.

### Cache key design

Cache key cần:

- Có namespace để tránh va chạm giữa plugin.
- Chứa những dimension ảnh hưởng kết quả.
- Không chứa secret hoặc raw PII.
- Có version khi schema/cache value thay đổi.
- Có TTL phù hợp.
- Tránh key cardinality không giới hạn.

Ví dụ key có thể gồm plugin, entity reference và version. Không cache dữ liệu theo một key chung nếu kết quả phụ thuộc user permission hoặc tenant scope; điều đó có thể làm rò rỉ dữ liệu giữa người dùng.

### TTL và invalidation

TTL dài giảm external calls nhưng tăng nguy cơ stale data. TTL ngắn tăng freshness nhưng có thể tạo tải lớn khi nhiều key hết hạn cùng lúc. Kết hợp TTL jitter, explicit invalidation khi metadata thay đổi và cache stampede protection.

Cache không nên là nguồn dữ liệu chuẩn cho Catalog ownership, identity hoặc authorization. Khi cache unavailable, fallback phải giữ đúng security semantics.

## 8. Đo Redis nếu cache implementation dùng Redis

Nếu triển khai cache backend bằng Redis hoặc dịch vụ tương thích, có thể theo dõi:

- used_memory và memory fragmentation.
- connected_clients.
- blocked_clients.
- keyspace_hits và keyspace_misses.
- Evicted keys và expired keys.
- Command latency và slow log.
- Network throughput.
- CPU và persistence activity nếu có.

Một số thông tin có thể lấy bằng INFO trong môi trường được phép:

~~~bash
redis-cli INFO stats
redis-cli INFO memory
redis-cli INFO clients
~~~

Lệnh trên là ví dụ cho Redis CLI. Dịch vụ managed có thể giới hạn command hoặc cung cấp metric qua cloud monitoring. Không chạy lệnh quản trị trên production nếu chưa có quyền và runbook.

### Tính hit ratio từ counter

Nếu cache server cung cấp keyspace hits và misses:

\[
HitRatio = \frac{keyspace\_hits}{keyspace\_hits + keyspace\_misses}
\]

Nên tính delta giữa hai lần scrape để tránh counter tích lũy bị hiểu sai khi reset/restart. Không trộn counter từ nhiều cluster nếu chưa tổng hợp đúng.

### Phân tích eviction

Eviction tăng có thể do:

- Memory limit quá thấp.
- Cache key cardinality tăng.
- TTL không hợp lý.
- Cache value quá lớn.
- Một plugin ghi cache không có giới hạn.
- Một workload burst làm đầy cache.

Trước khi tăng memory, xem keyspace, TTL, value size và cache policy. Tăng memory có chi phí và không giải quyết được cache key leak.

## 9. Đo kết nối tới dịch vụ ngoài

Backstage plugin thường gọi các dịch vụ bên ngoài qua HTTP/gRPC hoặc SDK:

- GitHub/GitLab/Bitbucket để đọc repository, pull request và metadata.
- Kubernetes API để hiển thị cluster/resource.
- Object storage để tải TechDocs hoặc artifact.
- Identity provider để đăng nhập và đồng bộ group.
- CI/CD và quality tools để lấy build/deployment status.
- Container registry và cloud APIs.
- SMTP hoặc notification service.

### Phân rã thời gian outbound

Một outbound request có thể gồm:

\[
T_{outbound} =
T_{pool\_wait} + T_{dns} + T_{connect} + T_{tls} +
T_{server} + T_{transfer}
\]

Các thư viện không phải lúc nào cũng cung cấp đủ từng thành phần. Nếu chỉ có tổng duration, dùng trace span hoặc client instrumentation để tách connect, TLS, server wait và transfer.

### Metric cần thu thập

| Metric | Ý nghĩa |
| --- | --- |
| Request count | Số call theo dependency/operation |
| Request latency p50/p95/p99 | Độ trễ phía client |
| Connect latency | Thời gian thiết lập TCP/TLS |
| Connection pool wait | Thời gian chờ lấy connection |
| Active/idle connections | Số connection đang dùng và nhàn rỗi |
| Timeout count | Request hết deadline |
| Error rate | Lỗi network, protocol hoặc HTTP |
| 429/rate limit | Provider giới hạn tốc độ |
| Retry count | Số lần thử lại |
| Circuit breaker state | Dependency bị mở circuit hay không |
| Response bytes | Payload và băng thông |

Phân nhóm theo dependency host/service và operation. Không đưa access token, URL chứa secret, raw user ID hoặc query string nhạy cảm vào labels/logs.

## 10. Connection pooling, keep-alive và socket churn

Tạo kết nối mới cho mọi request có thể làm tăng DNS lookup, TCP handshake, TLS handshake và áp lực file descriptor. HTTP keep-alive hoặc connection pool giúp tái sử dụng kết nối nhưng phải có giới hạn.

Theo dõi:

- Số connection active/idle.
- Connection creation/close rate.
- Pool acquire wait.
- Connection lifetime.
- Stale connection/reset.
- Socket errors và file descriptor usage.
- DNS lookup latency/cache behavior.

### Khi pool quá nhỏ

- Request xếp hàng chờ connection.
- Latency tăng dù dependency server khỏe.
- Throughput bị giới hạn.

### Khi pool quá lớn

- Dependency bị quá nhiều concurrent request.
- Connection idle chiếm tài nguyên.
- File descriptor và memory tăng.
- Retry hoặc burst có thể khuếch đại tải.

Pool size phải phù hợp concurrency, timeout và quota của dependency. Một pool riêng cho mỗi backend replica cần tính tổng across replicas.

## 11. Timeout, retry và circuit breaker

Một external service chậm có thể giữ worker và connection trong thời gian dài. Timeout phải được đặt theo deadline của thao tác và budget end-to-end.

### Timeout layers

- Connection timeout: giới hạn thời gian thiết lập kết nối.
- TLS handshake timeout: giới hạn thương lượng TLS nếu client hỗ trợ riêng.
- Request/read timeout: giới hạn chờ response.
- Overall deadline: giới hạn tổng thời gian workflow.
- Pool acquire timeout: giới hạn chờ lấy connection.

Không đặt timeout vô hạn. Cũng không đặt timeout quá ngắn khiến request bình thường bị retry không cần thiết.

### Retry policy

Retry chỉ phù hợp với lỗi tạm thời và thao tác có thể lặp an toàn:

- Dùng exponential backoff và jitter.
- Giới hạn số lần retry và tổng deadline.
- Tôn trọng Retry-After khi provider trả.
- Không retry mọi lỗi 4xx.
- Không retry write không idempotent nếu chưa có idempotency key.
- Giới hạn retry concurrency để tránh retry storm.

### Circuit breaker

Khi dependency lỗi liên tục, circuit breaker có thể ngừng gửi request trong một khoảng thời gian, sau đó cho phép probe. Cần hiển thị trạng thái circuit và fallback behavior.

Fallback không được bỏ qua authorization hoặc trả dữ liệu stale vượt policy. Nếu không có dữ liệu an toàn để trả, hiển thị trạng thái unavailable có thể hiểu được.

## 12. Rate limit và quota của provider

Git provider, cloud API hoặc Kubernetes API có thể giới hạn request theo token, user, organization, cluster hoặc thời gian.

Theo dõi:

- Remaining quota.
- Reset time.
- 429 response count.
- Retry-After.
- Request rate theo plugin/operation.
- Số repository/cluster được đồng bộ.
- Concurrency và batch size.

### Cách giảm áp lực

- Cache metadata phù hợp.
- Dùng webhook/event thay polling dày nếu provider hỗ trợ.
- Poll theo lịch và stagger giữa repository/organization.
- Dùng pagination và conditional request/ETag.
- Giới hạn concurrency.
- Chỉ refresh entity cần thiết.
- Tránh retry đồng loạt sau outage.

Không dùng một token chia sẻ quyền rộng cho mọi plugin nếu có thể tách identity/scope. Khi provider quota dùng chung, cần có budget giữa interactive requests và background sync để một job không làm portal mất khả năng phục vụ developer.

## 13. Tương quan database, cache và external calls

Các dependency ảnh hưởng lẫn nhau. Một external API chậm có thể khiến backend giữ worker lâu hơn; cache miss tăng làm số query database và outbound request tăng; database chậm làm cache refresh bị chậm.

Ví dụ:

~~~text
Cache miss tăng
     |
     v
Database lookup tăng
     |
     v
Pool acquire wait tăng
     |
     v
Backend request latency tăng
     |
     v
Client retry / user reload
     |
     v
Tải tăng thêm
~~~

Đây là vòng khuếch đại tải. Chỉ tăng pool hoặc bật retry có thể làm tình trạng xấu hơn.

### Phân tích bằng trace

Một trace ví dụ:

~~~text
GET /api/catalog/entities
  backend request: 1,450 ms
    cache.get: 8 ms (miss)
    database.acquire: 520 ms
    database.query: 110 ms
    entity processing: 80 ms
    git provider call: 620 ms
    response serialize: 45 ms
~~~

Trong ví dụ, database acquire wait và Git provider call chiếm phần lớn thời gian. Query time 110 ms không phải bottleneck duy nhất. Cần xác minh trace spans có overlap hay không trước khi cộng thời gian.

### Correlation fields

Giữ các thuộc tính có ích:

- trace_id/correlation_id.
- plugin/service name.
- operation/route.
- dependency name.
- environment/region.
- result/status class.
- release/version.
- cache outcome.

Không dùng user ID, repository URL đầy đủ có token, raw entity payload hoặc query text nhạy cảm làm metric labels.

## 14. Metrics cho Backstage backend và plugin

Backstage version, backend system và plugin có thể expose metrics khác nhau. Không giả định một tên metric chuẩn tồn tại trên mọi instance.

### Các nhóm metric cần instrument

**HTTP/backend**

- Request count theo route/method/status class.
- Duration histogram.
- In-flight requests.
- Event loop/thread pool hoặc worker utilization tùy runtime.
- Process CPU, memory và event loop lag.

**Plugin**

- Catalog ingestion/refresh duration và processing errors.
- Scaffolder task count, duration, step failure.
- TechDocs build/publish duration.
- Kubernetes/Git provider API call latency và error.
- Background task queue age.

**Dependency**

- Database pool wait/query duration.
- Cache hit/miss/latency.
- External request latency/error/timeout/rate limit.

### Instrumentation

Có thể dùng metrics instrumentation sẵn có của Backstage/plugin, Prometheus exporter hoặc OpenTelemetry instrumentation theo kiến trúc tổ chức. Trước khi bổ sung instrumentation, kiểm tra plugin đã phát metric/log/trace nào để tránh thu thập trùng hoặc tạo cardinality cao.

### Dashboard nên có

1. Portal overview: request latency/error/throughput.
2. Database: pool, query, lock, connections.
3. Cache: hit ratio, miss, latency, eviction, memory.
4. External dependencies: latency, error, timeout, quota.
5. Background work: refresh, Scaffolder, TechDocs.
6. Runtime: CPU, memory, restarts, file descriptors.
7. User journey: Catalog search, entity detail, template completion.

## 15. Logging và tracing an toàn

Metrics giúp nhận biết xu hướng; logs và traces giúp tìm request cụ thể.

### Structured logs

Ghi các trường:

- timestamp.
- severity.
- service/plugin.
- operation.
- trace_id.
- dependency.
- duration_ms.
- status/error_class.
- retry_attempt.

Tránh ghi:

- Authorization header hoặc access token.
- Password, private key, cookie.
- Payload có PII hoặc dữ liệu business nhạy cảm.
- URL chứa signed query string.
- SQL bind values nhạy cảm.

### Distributed tracing

Trace cần nối từ inbound request qua plugin và dependency. Dùng span attributes có giới hạn, thống nhất tên dependency và operation. Khi gọi external service, ghi status class và duration; không ghi secret hoặc body đầy đủ.

### Sampling

Head-based sampling có thể bỏ qua request lỗi nếu tỷ lệ thấp. Tail-based sampling có thể giữ trace chậm/lỗi nhưng cần pipeline và capacity. Trong incident, tăng sampling có kiểm soát cho route/dependency liên quan và đặt thời gian kết thúc.

## 16. Load test cho Backstage

Load test cần mô phỏng hành vi người dùng và workload nền, không chỉ gửi cùng một GET endpoint hàng nghìn lần.

### Workload model

Ví dụ một giờ cao điểm:

| Hành vi | Tỷ trọng request | Đặc điểm |
| --- | ---: | --- |
| Catalog browse/search | 40% | Nhiều read, filter và pagination |
| Entity detail | 25% | Read entity, relations, annotations |
| TechDocs | 15% | Metadata lookup và object storage |
| Plugin integrations | 10% | Outbound APIs |
| Scaffolder | 5% | Task create và nhiều bước bất đồng bộ |
| Background refresh | 5% workload tương đương | Polling/provider processing |

Tỷ trọng chỉ là ví dụ. Thu thập traffic thực tế hoặc phỏng vấn nhóm sử dụng để xây workload mix. Không tạo tải production bằng tài khoản thật hoặc dữ liệu nhạy cảm.

### Các kịch bản

- Baseline: tải bình thường trong thời gian đủ dài.
- Peak: tải cao điểm dự kiến.
- Burst: nhiều developer mở portal hoặc tạo template cùng lúc.
- Soak: tải ổn định trong thời gian dài để phát hiện leak/churn.
- Dependency degradation: Git provider hoặc database chậm có kiểm soát.
- Cache cold: cache rỗng hoặc key hết hạn.
- Recovery: provider phục hồi và backlog được xử lý.

### Chỉ số kết quả

- Throughput và concurrency.
- p50/p95/p99 latency.
- Error/timeout rate.
- Pool wait và active connections.
- Cache hit/miss/eviction.
- External call rate và quota.
- CPU/memory/file descriptors.
- Background task duration/queue age.
- Catalog freshness và Scaffolder completion.

## 17. Dùng k6 để tạo tải HTTP có kiểm soát

Ví dụ script tối giản cho môi trường test:

~~~javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '2m', target: 5 },
    { duration: '5m', target: 20 },
    { duration: '2m', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<800'],
  },
};

export default function () {
  const response = http.get(
    'https://backstage-test.example.internal/api/catalog/entities?filter=kind=component',
    {
      headers: {
        Accept: 'application/json',
        // Token lấy từ secret environment của runner test.
      },
    },
  );

  check(response, {
    'Catalog responds successfully': (r) => r.status === 200,
  });

  sleep(1);
}
~~~

Đây là ví dụ cần điều chỉnh cho API, authentication và phiên bản k6 đang dùng. Không commit token vào script. Endpoint/filter phải được xác nhận trên môi trường test; tránh vô tình gọi API import, refresh hoặc mutation trong load test.

### Vì sao HTTP load test chưa đủ?

Một GET Catalog không mô phỏng đầy đủ:

- Git provider discovery/refresh.
- Scaffolder task chạy nhiều bước.
- TechDocs build.
- Cache cold start.
- Database migration.
- Kubernetes plugin gọi nhiều cluster.

Bổ sung workload nền riêng hoặc dùng test harness phù hợp cho từng plugin. Không chạy tác vụ tạo repository hàng loạt trên organization thật nếu chưa có sandbox và cleanup plan.

## 18. Đo tải Scaffolder và TechDocs

Hai workload này có thể tạo burst và nhiều bước bất đồng bộ.

### Scaffolder

Theo dõi:

- Task submissions/minute.
- Concurrent tasks.
- Queue/wait duration.
- Step duration theo action.
- Repository publish latency.
- Catalog registration latency.
- Task failure/retry.
- Backend worker/connection utilization.

Một template có thể gọi Git provider nhiều lần. Nếu 20 developer cùng tạo service, outbound API và database load có thể tăng đột biến.

Giới hạn concurrency, quota theo user/team nếu cần, và bảo đảm action có retry/idempotency. Khi publish repository thành công nhưng Catalog registration thất bại, không tạo repository thứ hai chỉ vì người dùng bấm retry.

### TechDocs

Phân biệt:

- Build generation time.
- Storage upload/download time.
- Metadata lookup time.
- Browser asset load time.
- Cache/CDN hit ratio nếu có.

Nếu tài liệu đã build được lưu ở object storage, mở TechDocs thường không nên kích hoạt build mới mỗi lần. Kiểm tra builder/publisher strategy và cache behavior của triển khai cụ thể.

## 19. Phân tích bottleneck theo triệu chứng

| Triệu chứng | Dấu hiệu phụ trợ | Hướng điều tra |
| --- | --- | --- |
| Backend latency cao, DB pool wait cao | Active connection gần max | Pool sizing, transaction duration, leak |
| Backend latency cao, query time cao | Lock/I/O/CPU database tăng | Query plan, index, lock, storage |
| Cache miss tăng cùng DB load | Eviction/TTL spike | Cache size, key churn, TTL jitter |
| Portal chậm khi Git provider gọi | Outbound latency/429 tăng | Quota, concurrency, cache, polling |
| Request timeout nhưng backend CPU thấp | Pool wait hoặc network wait cao | Database/external dependency |
| Scaffolder task queue tăng | Concurrent task vượt capacity | Step latency, worker/action capacity |
| TechDocs mở chậm | Object storage latency/cache miss | Storage, CDN, asset size |
| CPU cao sau cache hit giảm | Nhiều parse/transform lặp lại | Cache effectiveness, CPU profiling |
| Connection reset tăng | Socket churn hoặc idle timeout mismatch | Keep-alive, pool lifetime, proxy |
| Memory tăng theo thời gian | Cache growth hoặc retained objects | Heap profile, key cardinality, leak |

Không kết luận từ một metric. Tìm bằng chứng tương quan cùng timestamp và cùng operation.

## 20. Tuning theo thứ tự an toàn

Khi đã xác định bottleneck, thay đổi từng nhóm nhỏ để biết tác động.

### Database

- Rút ngắn transaction.
- Loại bỏ external call khỏi transaction.
- Tối ưu query/index sau khi xem plan.
- Giới hạn pagination và query fan-out.
- Điều chỉnh pool theo tổng connection budget.
- Dùng read replica khi workload và consistency cho phép.
- Theo dõi lock và connection churn.

### Cache

- Cache dữ liệu đọc lặp lại và không quá nhạy freshness.
- Thiết kế key có namespace và bounded cardinality.
- Chọn TTL theo yêu cầu freshness.
- Thêm jitter và stampede protection.
- Giới hạn value size và memory.
- Invalidate khi nguồn dữ liệu thay đổi.
- Không cache quyết định authorization sai scope.

### External calls

- Reuse connection và bật keep-alive theo client.
- Đặt timeout theo deadline.
- Retry có backoff/jitter và idempotency.
- Giới hạn concurrency và tôn trọng quota.
- Cache metadata phù hợp.
- Dùng webhook/event thay polling nếu có.
- Tách interactive budget khỏi background sync.

### Backend/runtime

- Scale replica khi workload có thể scale ngang.
- Giới hạn task/background concurrency.
- Kiểm tra CPU/memory và event loop/worker utilization.
- Không scale app để che bottleneck database hoặc provider.
- Giữ dashboard và alert theo từng dependency.

## 21. Đánh giá cache correctness và consistency

Cache có thể cải thiện latency nhưng tạo lỗi nếu key hoặc invalidation không đúng.

### Những câu hỏi phải trả lời

- Dữ liệu có thể stale trong bao lâu?
- Cache key có bao gồm tenant/permission scope không?
- Ai invalidate khi Catalog entity thay đổi?
- Cache có shared giữa nhiều replica không?
- Khi cache unavailable, fallback có gây DB overload không?
- Có chống cache stampede không?
- Có thể xóa cache an toàn khi đổi schema không?

### Cache stampede

Khi nhiều request cùng miss một key vừa hết TTL, tất cả có thể gọi database/external service. Biện pháp:

- Single-flight/request coalescing.
- TTL jitter.
- Stale-while-revalidate nếu dữ liệu và policy cho phép.
- Lock ngắn có timeout.
- Background refresh.
- Giới hạn concurrency tới nguồn dữ liệu.

Không trả stale metadata nếu có thể ảnh hưởng quyền truy cập hoặc quyết định bảo mật.

## 22. Capacity planning và headroom

Capacity planning phải xét tổng tải từ interactive request, plugin calls và background jobs.

### Connection budget cho database

Giả sử:

- 3 backend replicas.
- Mỗi replica có pool max 8.
- 2 background worker pools, mỗi pool có 4 connection.
- 5 connection dành cho admin/monitoring/migration.

Khi đó:

\[
C_{expected,max} = 3 \times 8 + 2 \times 4 + 5 = 37
\]

Con số 37 chưa bao gồm các ứng dụng khác dùng chung database. So sánh với connection budget được DBA cấp và giữ headroom cho burst/recovery.

### Outbound concurrency

Nếu mỗi backend replica có thể tạo 20 outbound request đồng thời tới Git provider và chạy 4 replicas, peak concurrency có thể đạt 80 request. Cần đối chiếu provider quota, connection pool và số request phát sinh mỗi user action.

### Headroom

Đặt headroom dựa trên:

- Peak traffic dự kiến.
- Background refresh schedule.
- Recovery/retry burst.
- Rolling deployment surge.
- Một replica hoặc dependency bị mất.
- Quota và giới hạn managed service.

Không dùng một phần trăm headroom cố định cho mọi hệ thống. Chọn theo SLO, biến động tải và khả năng scale của dependency.

## 23. Alerting có thể hành động

Alert nên chỉ ra dependency nào đang ảnh hưởng user và bước đầu cần kiểm tra.

| Alert | Điều kiện gợi ý | Hành động |
| --- | --- | --- |
| DB pool saturation | Pending acquire kéo dài, active gần max | Kiểm tra transaction, query và pool budget |
| DB query latency | p95/p99 vượt baseline | Xem query stats, lock và I/O |
| Cache miss spike | Miss rate tăng cùng downstream load | Kiểm tra TTL/eviction/key churn |
| Cache unavailable | Error/timeout tăng | Kiểm tra cache service và fallback load |
| External API throttling | 429 tăng hoặc quota gần hết | Giảm concurrency, backoff và poll |
| External timeout | Timeout/latency vượt budget | Kiểm tra DNS/connect/server latency |
| Scaffolder queue delay | Task wait tăng | Kiểm tra worker/action capacity |
| Catalog refresh delay | Entity freshness vượt mục tiêu | Kiểm tra provider/API quota/database |
| Connection churn | Open/close rate bất thường | Kiểm tra keep-alive và pool lifecycle |

Alert threshold cần dựa trên baseline và SLO. Dùng duration window, error budget/burn rate khi phù hợp; tránh alert mỗi khi có một spike ngắn không ảnh hưởng người dùng.

## 24. Bài thực hành: tìm bottleneck khi Catalog và Scaffolder chậm

**Tình huống:** Developer báo Backstage chậm vào đầu giờ làm việc. Catalog search mất 2,5 giây ở p95 và Scaffolder task tạo repository thường chờ lâu. Backend CPU dưới 50%, nhưng database connection count và Git provider API latency có dấu hiệu tăng.

### Phần A — Thu thập baseline

1. Ghi Backstage version, plugin versions và backend replicas.
2. Ghi request rate, p50/p95/p99 và error rate.
3. Ghi database pool max, active, idle, pending acquire.
4. Ghi query latency, lock wait và transaction age.
5. Ghi cache hits/misses/evictions và operation latency.
6. Ghi Git provider request rate, p95, 429, timeout và connection reuse.
7. Ghi Catalog refresh và Scaffolder task duration theo step.

### Phần B — Phân tích database

1. Kiểm tra pending acquire có tăng cùng request latency không.
2. So sánh pool wait với query duration.
3. Dùng pg_stat_activity tìm transaction dài và wait event.
4. Nếu có pg_stat_statements, xếp hạng query theo total time/calls.
5. Xác định query hoặc plugin operation tạo fan-out.
6. Ước lượng connection budget khi chạy nhiều replicas.

**Câu hỏi:** Nếu pool wait chiếm 600 ms nhưng query chỉ 80 ms, cần điều tra gì trước khi tăng pool max?

### Phần C — Phân tích cache

1. So sánh hit ratio trước và trong giờ cao điểm.
2. Kiểm tra miss theo plugin/cache namespace.
3. Kiểm tra eviction, expiration và memory.
4. Đối chiếu cache miss với database query rate.
5. Xác định key có TTL đồng loạt hoặc cardinality tăng.
6. Kiểm tra cache invalidation sau Catalog refresh.

**Câu hỏi:** Nếu hit ratio giảm đồng thời với database load tăng, dữ liệu nào giúp phân biệt cache cold start với key churn?

### Phần D — Phân tích outbound connections

1. Nhóm request theo Git provider operation.
2. Đo connect time, request latency, 429 và retry.
3. Kiểm tra connection pool/keep-alive.
4. So sánh interactive calls với background refresh.
5. Xác định có nhiều repository refresh đồng thời không.
6. Đề xuất stagger polling hoặc giới hạn concurrency.

**Câu hỏi:** Vì sao tăng retry khi Git provider trả 429 có thể làm Scaffolder chậm hơn?

### Phần E — Thử nghiệm một thay đổi

Chọn một thay đổi có giả thuyết rõ ràng, ví dụ giảm refresh concurrency hoặc thêm cache cho metadata đọc lặp lại. Trước khi thay:

- Ghi baseline và thời gian đo.
- Định nghĩa metric thành công.
- Xác định rủi ro và rollback.
- Chỉ thay một nhóm cấu hình.

Sau thay đổi:

1. Chạy lại workload tương đương.
2. So sánh p95/p99 và error rate.
3. So sánh DB pool/query, cache và outbound metrics.
4. Kiểm tra Catalog freshness và Scaffolder success.
5. Xác minh không có stale data hoặc permission leakage.
6. Giữ thay đổi chỉ khi kết quả có lợi và không vi phạm SLO.

### Phần F — Viết kết luận

Ghi:

- Bottleneck chính và bằng chứng.
- Dependency liên quan.
- Tác động tới developer journey.
- Thay đổi đã thử.
- Kết quả trước/sau.
- Rủi ro còn lại.
- Owner và hành động tiếp theo.

## 25. Checklist vận hành hằng ngày

- [ ] Backend request latency/error/throughput bình thường.
- [ ] Database pool acquire wait không tăng kéo dài.
- [ ] Active connections còn trong budget.
- [ ] Query latency và lock wait ổn định.
- [ ] Cache hit/miss/eviction trong baseline.
- [ ] Cache memory và connection còn headroom.
- [ ] External API latency/error/429 trong quota.
- [ ] DNS/TLS/connect errors không tăng.
- [ ] Catalog refresh và entity freshness đạt mục tiêu.
- [ ] Scaffolder task queue và step duration bình thường.
- [ ] TechDocs build/publish và object storage hoạt động.
- [ ] Logs/traces không chứa secret hoặc PII ngoài policy.

## 26. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Chỉ nhìn CPU backend | Bỏ sót pool wait và network wait | Đo từng dependency |
| Chỉ nhìn số DB connections | Không biết connection đang chạy hay idle/chờ | Kết hợp pool wait, query, transaction và lock |
| Tăng pool max tùy ý | Database quá tải hoặc hết connection | Tính tổng budget across replicas |
| Dùng mean latency | Tail latency bị che khuất | Theo dõi p95/p99 và sample count |
| Gộp mọi external API | Không biết provider nào gây chậm | Phân nhóm theo dependency/operation |
| Retry mọi lỗi | Retry storm và quota exhaustion | Timeout, backoff, jitter, idempotency |
| Cache mọi dữ liệu | Stale data, permission leakage và memory growth | Cache theo freshness/security semantics |
| Chỉ xem hit ratio | Không thấy eviction, stale hoặc key churn | Xem latency, eviction, freshness và memory |
| Load test một endpoint duy nhất | Không phản ánh Catalog/Scaffolder/TechDocs | Mô hình hóa user journey và background jobs |
| Chạy test trên production không kiểm soát | Ảnh hưởng người dùng và provider quota | Test environment, rate cap và cleanup |
| Log toàn bộ request/response | Lộ token hoặc dữ liệu nhạy cảm | Structured logs và redaction |
| Scale backend để che dependency | Tăng connection và outbound pressure | Xử lý bottleneck gốc trước |

## 27. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Vẽ dependency map cho một user journey của Backstage.
2. Thiết lập baseline và SLI cho database, cache và external calls.
3. Đọc connection pool wait và phân biệt với query latency.
4. Dùng PostgreSQL statistics để kiểm tra connection, transaction, lock và query.
5. Đánh giá cache hit/miss, eviction, TTL và invalidation.
6. Đo outbound connection, DNS/TLS, timeout, retry và rate limit.
7. Liên kết metrics/logs/traces theo operation và dependency.
8. Tính connection budget và concurrency across backend replicas.
9. Thiết kế load test cho Catalog, Scaffolder, TechDocs và background refresh.
10. Chẩn đoán bottleneck bằng bằng chứng trước khi tuning.
11. Thử một thay đổi và so sánh kết quả trước/sau.
12. Bảo vệ secret, PII, authorization và cache correctness trong quá trình quan sát.

Hiệu năng Backstage phụ thuộc vào toàn bộ đường đi từ thao tác developer qua backend plugin tới database, cache và dịch vụ ngoài. Đo riêng pool wait, query time, cache behavior và outbound latency giúp phân biệt nơi request đang chờ; kết hợp chúng với workload thực tế, capacity budget và business outcome sẽ cho phép nhóm tối ưu đúng bottleneck mà không làm quá tải dependency hoặc giảm tính đúng đắn và bảo mật của developer portal.
