# Quản lý số kết nối, thời gian chờ và tác vụ nền

## Mục tiêu bài học

Nexus Repository phục vụ đồng thời nhiều loại workload: developer tải dependency, CI upload package, proxy repository gọi upstream, Docker client tải layer lớn, API quản trị và các maintenance task như cleanup, compact blob store hoặc tính toán metadata. Các workload này dùng chung CPU, memory, network, database connection, Jetty request threads và Blob Store I/O. Khi số request đồng thời tăng nhanh hoặc task nặng chạy cùng giờ cao điểm, hệ thống có thể chậm, timeout, hết connection hoặc làm hàng đợi request kéo dài.

Tối ưu hiệu năng không đơn giản là tăng số thread, tăng timeout hoặc mở thêm database connections. Mỗi giới hạn bảo vệ một tài nguyên khác nhau. Tăng concurrency có thể làm CPU, database hoặc storage quá tải nhanh hơn; tăng timeout có thể khiến request lỗi tồn tại lâu và giữ tài nguyên; xếp lịch task không hợp lý có thể cạnh tranh I/O với traffic build/release.

Bài thuộc chương **Hiệu năng** trong module vận hành Sonatype Nexus Repository để quản lý và phân phối artifact qua build/release. Sau bài học, bạn có thể:

- Phân biệt inbound request concurrency, outbound connection/retry, PostgreSQL connection pool và background task workload.
- Nhận diện dấu hiệu Jetty thread saturation, database pool exhaustion, storage/network bottleneck và upstream timeout.
- Hiểu vai trò của Jetty thread pool, JDBC pool, HTTP socket/request timeout và keep-alive.
- Đọc các giá trị mặc định được Sonatype công bố và xử lý khác biệt giữa UI/API/version.
- Tính ngân sách database connections trong single-node và HA.
- Chọn timeout/retry theo latency thực tế và failure mode.
- Sắp lịch maintenance task để giảm cạnh tranh tài nguyên.
- Đo baseline, chạy tải có kiểm soát và xác định bottleneck trước khi tuning.
- Thay đổi cấu hình runtime an toàn, có rollback và xác minh sau restart.
- Xây runbook xử lý request chậm, 503/504, connection timeout và task backlog.

> **Phạm vi:** Sonatype Nexus Repository 3.x Self-Hosted, PostgreSQL và Jetty runtime. Giá trị mặc định có thể khác theo version, edition, UI/API hoặc cấu hình triển khai. Ví dụ cấu hình chỉ minh họa, không phải sizing chuẩn cho mọi hệ thống. Đọc đúng tài liệu của phiên bản đang chạy và đo tải thực tế trước khi thay đổi production.

## 1. Bản đồ tài nguyên khi Nexus xử lý tải đồng thời

Một request đi vào Nexus có thể cần nhiều tài nguyên: Jetty nhận request, ứng dụng xác thực/ủy quyền, đọc metadata từ database, đọc hoặc ghi Blob Store, gọi upstream nếu là proxy cache miss, sau đó trả dữ liệu qua network. Một task nền có thể sử dụng cùng database, thread pool, CPU và storage I/O.

~~~mermaid
flowchart TD
    Clients["Maven / npm / Docker / REST clients"] --> LB["Load balancer / reverse proxy"]
    LB --> Jetty["Nexus Jetty request threads"]
    Jetty --> App["Repository services"]
    App --> DB["PostgreSQL connection pool"]
    App --> Blob["Blob Store / object storage"]
    App --> Upstream["Remote repository / outbound HTTP"]
    Tasks["Scheduled background tasks"] --> App
    Tasks --> DB
    Tasks --> Blob
    App --> Response["HTTP response"]
~~~

Cần phân biệt bốn lớp chính:

| Lớp | Giới hạn điều khiển | Khi bão hòa |
|---|---|---|
| Inbound HTTP | Jetty request thread pool, load balancer limits | Request queue/latency tăng, client timeout |
| Database | JDBC connection pool và PostgreSQL max connections | Chờ connection, query/transaction chậm |
| Outbound HTTP | Connect/request timeout, retry, keep-alive, proxy | Proxy repository fetch chậm hoặc fail |
| Background tasks | Schedule, thời lượng, tài nguyên storage/DB | Task backlog, tranh I/O với traffic chính |

CPU/RAM, network, disk/object storage và database query performance là tài nguyên nền ảnh hưởng tất cả các lớp. Một request timeout không tự chứng minh Jetty thiếu thread; nguyên nhân có thể là database, blob store hoặc upstream.

## 2. Hiểu các loại concurrency và connection

### 2.1. Inbound request threads

Jetty nhận HTTP requests từ client. Một request đang được xử lý có thể chiếm một request thread trong một phần hoặc toàn bộ thời gian xử lý. Nếu request chậm do upstream hoặc storage, thread có thể bị giữ lâu hơn và số request đồng thời tăng sẽ gây áp lực lên thread pool.

Tài liệu Runtime Environment của Sonatype mô tả Jetty có mặc định 400 threads trong pool ở cấu hình được nêu. Đây là mức của web container, không phải lời khuyên tăng số thread lên 400 cho mọi workload hoặc số request đồng thời được đảm bảo. (https://help.sonatype.com/en/configuring-the-runtime-environment.html)

### 2.2. Outbound HTTP connections

Khi proxy repository tải metadata/artifact từ upstream, Nexus mở outbound connection. Cấu hình HTTP settings điều khiển timeout, retry, keep-alive, proxy và một số hành vi client. Outbound concurrency có thể tăng khi nhiều cache miss cùng lúc hoặc remote chậm.

HTTP client keep-alive giúp tái sử dụng kết nối trong thời gian cấu hình. Đây không phải connection pool database và cũng không phải số inbound Jetty threads.

### 2.3. PostgreSQL connection pool

Database pool giới hạn số connection Nexus dùng để truy cập PostgreSQL. Nếu mọi connection đang bận, request hoặc task cần database phải chờ lấy connection. Tăng pool có thể giúp khi pool thực sự quá nhỏ và database còn năng lực; nếu database đang CPU/IO-bound, thêm connection có thể làm contention tăng.

### 2.4. Background task concurrency

Task maintenance như cleanup, compact blob store, repair/indexing hoặc tính toán repository metadata có thể sử dụng database/storage trong khi client vẫn download/upload. Không coi tác vụ nền là “miễn phí” hoặc mặc định chạy độc lập với request traffic.

Task schedule, thời lượng và tài nguyên cần được quản lý như một phần capacity plan.

## 3. Đọc các giá trị mặc định trước khi tuning

### 3.1. HTTP request settings

Trang Sonatype HTTP Request and Proxy Settings công bố các giá trị mặc định sau:

| Setting | Default được tài liệu UI công bố | Vai trò |
|---|---:|---|
| Connection/Socket Retry Attempts | 2 | Số lần tự retry request tới remote khi lần đầu thất bại |
| Connection/Socket Timeout | 20 giây | Thời gian chờ thiết lập kết nối ban đầu |
| Request Timeout | 20 giây | Thời gian chờ response sau khi kết nối đã thiết lập |
| Keep Alive Duration | 30 giây | Thời gian giữ kết nối để tái sử dụng |
| Buffer Size | 8 KB | Buffer đọc/ghi request/response |

Nguồn: https://help.sonatype.com/en/http-request-and-proxy-settings.html

HTTP Configuration API hiện công bố Connection/Socket Timeout mặc định là 30 giây trong bảng API, trong khi trang UI mô tả 20 giây. Vì vậy hãy đọc effective configuration từ đúng instance và phiên bản trước khi tính thời gian chờ hoặc viết automation; không lấy một bảng mặc định làm đúng cho mọi deployment. (https://help.sonatype.com/en/http-configuration-api.html)

### 3.2. Jetty thread pool

Sonatype mô tả Jetty thread pool mặc định là 400 threads trong Runtime Environment documentation. Thread pool là giới hạn xử lý inbound ở tầng web server; nó không phải giới hạn database connection hoặc outbound request.

Tăng maxThreads có thể cho phép nhiều request chạy cùng lúc nhưng cũng tăng số công việc cạnh tranh CPU/database/storage. Nếu bottleneck là disk hoặc PostgreSQL, tăng thread có thể làm queue phía sau lớn hơn mà throughput không cải thiện.

### 3.3. PostgreSQL pool

Tài liệu cài đặt PostgreSQL của Sonatype mô tả Nexus dùng default connection pool 100. Tài liệu cũng cho phép cấu hình maximumPoolSize thông qua các cơ chế cấu hình được hỗ trợ. Khi chạy HA, phải tính tổng số connection pool của mọi node và bảo đảm không vượt PostgreSQL max_connections, đồng thời chừa chỗ cho admin, monitoring, migration và connection khác. (https://help.sonatype.com/en/install-nexus-repository-with-a-postgresql-database.html)

Không coi 100 là số connection toàn cluster: pool được áp dụng ở cấp Nexus runtime/node theo kiến trúc. Với 3 node mỗi node pool 100, database có thể phải cấp đến khoảng 300 connection từ Nexus khi pool đều mở đầy, cộng overhead khác.

## 4. Đo baseline trước khi thay đổi

### 4.1. Chọn một cửa sổ đại diện

Đo ở nhiều thời điểm:

- Giờ bình thường.
- Cao điểm CI build/release.
- Thời điểm Docker image lớn được push/pull.
- Khi cleanup/compact/index task chạy.
- Khi upstream/proxy có latency cao.

Ghi rõ số client, loại protocol/format, số request/giây, kích thước artifact và mức cache hit. Một benchmark chỉ dùng file nhỏ hoặc cache nóng không đại diện cho workload Docker layers hoặc cache miss.

### 4.2. Baseline cần lưu

| Nhóm | Chỉ số quan sát |
|---|---|
| HTTP | Request rate, active/queued requests nếu có metric, p50/p95/p99 latency, status 4xx/5xx |
| JVM | Heap/non-heap, GC pause/time, thread count, CPU |
| Host/container | CPU, memory, load, file descriptors, disk IOPS/latency, network throughput |
| PostgreSQL | Active/idle connections, pool wait, query latency, locks, CPU/IO, max connections |
| Blob Store | Throughput, latency, error rate, free capacity |
| Outbound | Remote latency, timeout, retry, 429/5xx, proxy error |
| Tasks | Start/end, duration, result, overlap, bytes/components processed |

Nếu metric cụ thể không có sẵn trong UI/version, lấy từ JMX/Prometheus/APM, PostgreSQL monitoring, reverse proxy/load balancer hoặc host-level metrics theo deployment. Không giả định một metric name cố định cho mọi Nexus version.

### 4.3. Đặt SLI và ngưỡng cảnh báo

Ví dụ mục tiêu nội bộ (phải thống nhất với SLA, không phải default Sonatype):

- Tỷ lệ HTTP 5xx dưới ngưỡng cảnh báo trong rolling window.
- p95 download latency dưới mục tiêu theo từng format/size.
- Database pool wait không kéo dài.
- PostgreSQL không chạm max_connections.
- Blob Store và data volume còn đủ capacity.
- Maintenance tasks hoàn tất trước cửa sổ build cao điểm.

Tách download nhỏ, Docker large layer, metadata request và upload lớn thành nhóm riêng; latency giữa các loại request không thể so trực tiếp.

## 5. Điều chỉnh Jetty request thread pool

### 5.1. Khi nào cần xem xét?

Dấu hiệu có thể liên quan thread pool:

- Inbound request latency/queue tăng trong khi CPU, DB và storage còn dư địa.
- Thread dump cho thấy nhiều request thread chờ cùng loại tài nguyên.
- Request timeout ở reverse proxy tăng đồng thời với số request đồng thời.
- Throughput không tăng dù load balancer gửi nhiều request hơn.

Cần loại trừ downstream bottleneck trước. Nếu nhiều thread đang chờ database connection, tăng Jetty threads có thể chỉ làm số waiter lớn hơn.

### 5.2. Cấu hình theo tài liệu runtime

Sonatype mô tả thay đổi maxThreads trong Jetty configuration tại:

~~~text
$install-dir/etc/jetty/jetty.xml
~~~

Ví dụ đoạn cấu hình minh họa:

~~~xml
<Arg name="threadpool">
    <New id="threadpool" class="org.sonatype.nexus.bootstrap.jetty.InstrumentedQueuedThreadPool">
        <Set name="maxThreads">400</Set>
    </New>
</Arg>
~~~

Giá trị 400 được dùng làm ví dụ/documentation value; không copy nếu file hiện tại đã có cấu hình riêng. Sonatype lưu ý thay đổi thread pool không phải phương án scale bền vững và nên thận trọng vì mỗi thread thêm có thể làm tăng workload đồng thời trong Nexus Repository. Cấu hình này cần restart Nexus để có hiệu lực. (https://help.sonatype.com/en/configuring-the-runtime-environment.html)

### 5.3. Quy trình thay đổi

1. Đo baseline và xác định bottleneck.
2. Kiểm tra CPU/RAM/thread state/database/storage capacity.
3. Ghi lại cấu hình Jetty đang chạy.
4. Chọn mức tăng nhỏ có lý do và được review.
5. Thử trên staging với tải đại diện.
6. Restart theo change window và kiểm health.
7. Chạy cùng workload trước/sau.
8. Theo dõi queue, latency, error rate và downstream saturation.
9. Rollback nếu throughput không tăng hoặc downstream contention xấu hơn.

Không chỉnh nhiều tham số trong cùng lần thử; nếu thay thread pool, timeout và DB pool đồng thời thì khó xác định thay đổi nào tạo tác động.

## 6. Điều chỉnh PostgreSQL connection pool

### 6.1. Dấu hiệu pool thiếu connection

- Nexus có request chờ database connection hoặc pool timeout.
- Pool active thường xuyên chạm maximum.
- Database CPU/IO còn dư địa và query latency ổn định.
- Số connection PostgreSQL vẫn thấp hơn giới hạn có thể cấp.
- Tăng pool có thể giảm queue mà không làm DB quá tải.

Nếu PostgreSQL đang CPU cao, disk latency cao, lock contention hoặc slow query, tăng pool thường không chữa nguyên nhân. Tối ưu query, index, vacuum, database sizing hoặc storage trước.

### 6.2. Cấu hình maximumPoolSize

Tài liệu Sonatype cho phép dùng setting maximumPoolSize trong các cách cấu hình được công bố, ví dụ:

~~~properties
maximumPoolSize=200
~~~

Hoặc advanced property:

~~~properties
advanced=maximumPoolSize=200
~~~

Tài liệu PostgreSQL installation cũng đưa ví dụ qua environment variable và JVM argument. Thứ tự ưu tiên/nguồn cấu hình có thể khác theo version; không khai báo cùng một setting ở nhiều nơi rồi không biết giá trị nào có hiệu lực. Kiểm tra Data Store/UI và tài liệu của version đang chạy. (https://help.sonatype.com/en/install-nexus-repository-with-a-postgresql-database.html; https://help.sonatype.com/en/data-store.html)

Ví dụ 200 chỉ minh họa cách viết setting, không phải khuyến nghị tăng pool mặc định lên 200. Trước thay đổi, tính tổng connection của tất cả Nexus nodes và ứng dụng khác.

### 6.3. Connection budget trong HA

Công thức planning đơn giản:

~~~text
Nexus DB connection budget =
  number of Nexus nodes
  x maximum pool size per node
  + admin/monitoring/migration headroom
  + other applications
~~~

Ví dụ 3 node, pool 100/node:

~~~text
3 x 100 = up to 300 Nexus pool connections
~~~

Nếu PostgreSQL max_connections chỉ là 250, cấu hình này không khả thi khi tất cả node cùng cần pool tối đa. Cần điều chỉnh pool/node, database max_connections và headroom cùng nhau; chỉ tăng max_connections mà không kiểm tra memory/CPU của PostgreSQL có thể làm database quá tải.

### 6.4. Max lifetime

Với database connection đi qua container orchestration, managed database hoặc infrastructure có giới hạn connection lifetime, Sonatype khuyến nghị đặt maxLifetime ngắn hơn giới hạn hạ tầng vài giây. Tài liệu nêu default 30 phút trong context được mô tả. Ví dụ 840000 ms là mẫu cấu hình, không phải giá trị áp dụng cho mọi môi trường. (https://help.sonatype.com/en/install-nexus-repository-with-a-postgresql-database.html)

### 6.5. Database maintenance

Sonatype khuyến nghị PostgreSQL vacuuming và có thể reindex định kỳ theo tình trạng database; các task maintenance database nên thực hiện ngoài giờ bình thường do có thể ảnh hưởng hiệu năng. Dùng PostgreSQL metrics/log để xác định autovacuum, lock waits và query latency. Không chạy REINDEX/VACUUM FULL theo lịch tùy tiện khi chưa hiểu lock/impact. (https://help.sonatype.com/en/install-nexus-repository-with-a-postgresql-database.html)

## 7. Timeout, retry và keep-alive cho outbound requests

### 7.1. Phân biệt connect timeout và request timeout

- **Connect/socket timeout:** thời gian chờ thiết lập kết nối ban đầu tới remote.
- **Request timeout:** thời gian chờ response sau khi đã kết nối.
- **Retry attempts:** số lần tự thử lại với loại lỗi được cấu hình/hỗ trợ.
- **Keep-alive duration:** thời gian giữ kết nối để tái sử dụng.

Connect timeout quá ngắn có thể gây false failure khi upstream/proxy có latency biến động. Request timeout quá ngắn làm download metadata/package chậm bị fail; quá dài có thể giữ tài nguyên lâu khi remote treo. Retry quá nhiều làm kéo dài thời gian thất bại và nhân tải lên upstream đang lỗi.

### 7.2. Tính tổng thời gian chờ

Tổng thời gian không đơn giản là connect timeout nhân retry. Request có thể trải qua DNS, connect, TLS handshake, request/response, redirect, backoff và nhiều HTTP exchanges. Một ước lượng vận hành cho một lần attempt:

~~~text
Attempt duration ≈ DNS + connect/TLS + response wait + transfer time
Total wall time ≈ sum(attempt durations) + retry/backoff delays
~~~

Dùng log outbound-request và client timing để đo từng phần. Không đặt timeout của reverse proxy/client thấp hơn rất nhiều so với thời gian operation hợp lệ của Nexus, nếu không client có thể bỏ cuộc trong khi Nexus vẫn xử lý.

### 7.3. Timeout phải phù hợp loại workload

| Workload | Cách nghĩ khi chọn timeout |
|---|---|
| Metadata/checksum nhỏ | Kỳ vọng response nhanh; timeout ngắn hợp lý sau khi đo |
| Maven/NPM package vừa | Tính cả upstream fetch và Blob Store read/write |
| Docker layer lớn | Transfer time phụ thuộc kích thước, network throughput và storage |
| Upstream chậm/rate-limited | Xem retry, cache và backoff; tránh tăng timeout không giới hạn |
| Health/status endpoint | Cần phản hồi ngắn và ổn định; không dùng endpoint tải artifact làm health probe |

Không đặt một timeout ngắn cho mọi operation nếu Docker layer lớn hoặc upload dài là workload hợp lệ. Cũng không kéo timeout lên hàng giờ để che upstream không phản hồi.

### 7.4. Retry có chọn lọc

Sonatype HTTP settings mô tả retry attempts cho remote request và có danh sách một số exception không retry. Kiểm tra UI/API của phiên bản trước khi thay; không giả định mọi lỗi HTTP 4xx/5xx đều được retry. Retry request upload/write có thể có semantics khác GET; cần kiểm chứng protocol/client trước khi retry operation có side effect.

Nếu upstream trả 429 hoặc 503, cần xem retry policy, request rate và cache. Retry ngay lập tức nhiều lần có thể làm tình trạng rate limit nặng hơn. Điều chỉnh upstream rate/concurrency hoặc dùng backoff có kiểm soát ở client/pipeline nếu phù hợp.

### 7.5. Keep-alive và connection reuse

Keep-alive hỗ trợ tái sử dụng kết nối tới remote. Thời gian quá ngắn có thể tăng TCP/TLS handshake; thời gian quá dài qua proxy/load balancer có idle timeout ngắn có thể gặp connection reset. So sánh keep-alive duration với giới hạn của proxy/firewall và quan sát reset/reconnect trước khi đổi.

## 8. Per-repository HTTP settings và global settings

Nexus có global HTTP settings và có thể có repository-level configurable fields ghi đè một số cấu hình tổng quát, như connection retries, timeout, User-Agent, redirect/cookies trong những trường hợp hỗ trợ. Khi debug một proxy repository, kiểm tra cả repository-specific settings; thay global setting không nhất thiết thay đổi hành vi endpoint đã override. (https://help.sonatype.com/en/configurable-repository-fields.html)

Quy trình:

1. Xác định repo cụ thể bị chậm.
2. Kiểm tra remote URL, authentication và repository-level HTTP settings.
3. So sánh với global Settings → HTTP.
4. Kiểm tra outbound proxy và TLS nếu remote HTTPS.
5. Tạo cache-miss test có kiểm soát.
6. Đọc outbound-request log và remote proxy log.
7. Chỉ thay setting thuộc đúng lớp gây lỗi.

Không bật circular redirects/cookies cho mọi repository chỉ để sửa một upstream đặc thù; những setting này thay đổi hành vi HTTP và có thể không cần thiết ở nơi khác.

## 9. Quản lý background tasks và lịch chạy

### 9.1. Task lifecycle

Nexus có thể schedule task ở chế độ Manual, Once, Hourly, Daily, Weekly, Monthly hoặc Advanced CRON. Task table hiển thị status, schedule, next run, last run và last result. Người có privilege nexus-tasks mới được quản lý Tasks. (https://help.sonatype.com/en/tasks.html)

Các task cần xem xét:

- Repository cleanup theo associated policies.
- Cleanup unused asset blobs.
- Compact blob store.
- Rebuild/reconcile/indexing hoặc repair task theo deployment.
- Task đồng bộ/replication nếu dùng.
- Task custom hoặc task do plugin cung cấp.

Từng loại task có workload khác nhau; kiểm tra task-specific documentation trước khi lên lịch.

### 9.2. Tránh trùng và chồng task nặng

Không schedule tất cả maintenance vào cùng một phút. Repository cleanup, unused asset cleanup và compact blob store có quan hệ dữ liệu; phải giữ đúng thứ tự phụ thuộc. Compact/repair/indexing có thể cạnh tranh I/O với Docker pull/push hoặc database query.

Xây maintenance calendar:

| Khung giờ | Hoạt động gợi ý | Kiểm soát |
|---|---|---|
| Giờ cao điểm | Phục vụ build/deploy/download | Hạn chế task nặng |
| Sau giờ làm | Cleanup repository theo policy | Theo dõi duration/result |
| Sau cleanup | Cleanup unused assets khi phù hợp | Tôn trọng delay upload |
| Maintenance window | Compact blob stores theo kế hoạch | Theo dõi I/O và free space |
| Ngoài giờ cao điểm | PostgreSQL maintenance được DBA duyệt | Kiểm lock/impact |
| Sau upgrade/change | Verification/smoke tests | Không chồng với task nặng khác |

### 9.3. Không xóa task auto-created tùy tiện

Một số task được Nexus tự tạo và schedule mặc định. Ví dụ repository cleanup được tự tạo sau server restart và lịch mặc định trong tài liệu là hàng ngày lúc 1 giờ sáng theo server time; admin có thể disable/reschedule. Cleanup unused asset blobs có task cho từng format và lịch riêng. Xác minh lịch thực tế của instance trước khi sửa. (https://help.sonatype.com/en/tasks.html)

### 9.4. Đo task duration và tác động

Theo dõi:

- Task start/end và duration.
- Số component/asset/blob xử lý nếu log có.
- CPU, I/O latency và database load trong thời gian chạy.
- Request latency/error rate đồng thời.
- Task overlap/queue hoặc lần chạy bị bỏ qua.
- Free storage trước/sau nếu có compact.

Nếu task kéo dài vào giờ build cao điểm, dịch lịch hoặc chia scope theo repository/blob store khi task hỗ trợ. Không chạy đồng thời nhiều compact trên cùng storage nếu chưa kiểm chứng.

### 9.5. Task API và cancellation

Tasks API có endpoint stop một task theo ID, nhưng không phải task nào cũng phản hồi cancellation. Ví dụ một task không còn chạy có thể trả 409. Trước khi gọi stop:

1. Xác định đúng task ID/name.
2. Xác nhận task đang chạy và tác động hiện tại.
3. Đọc task log để hiểu state.
4. Dùng stop endpoint chỉ khi loại task hỗ trợ và runbook cho phép.
5. Xác minh trạng thái sau request.
6. Không kill JVM/process hoặc xóa file dữ liệu để dừng task. (https://help.sonatype.com/en/tasks-api.html)

## 10. Thiết kế concurrency cho producer và consumer

### 10.1. Giới hạn tải từ CI

CI có thể tạo burst hàng trăm job cùng lúc. Những burst này gây:

- Nhiều metadata lookup đồng thời.
- Cache miss cùng dependency.
- Nhiều upload package/layer.
- Nhiều connection từ runner.
- Cạnh tranh Jetty/DB/Blob Store.

Dùng CI concurrency control để giới hạn job đồng thời theo repository/team; stagger schedule nightly builds; cache dependency ở runner phù hợp nhưng vẫn bảo đảm nguồn tin cậy; tránh tất cả runner cùng refresh dependency vào một thời điểm.

### 10.2. Tách download và upload paths

Dùng group/proxy endpoint cho read, hosted endpoint riêng cho publish. Có thể phân tách quyền và traffic theo workload, nhưng tất cả vẫn có thể chia sẻ node/storage/DB. Việc tách repository không tự tạo resource isolation.

### 10.3. Giảm cache miss không cần thiết

- Dùng lockfile và dependency cache hợp lý.
- Không dùng dynamic/latest version quá rộng nếu không cần.
- Tránh xóa proxy cache theo lịch không có lý do.
- Kiểm tra negative cache/metadata TTL theo format.
- Dùng mirror/group ổn định cho nhiều runner.
- Không đồng thời invalidate/rebuild toàn bộ cache trong giờ cao điểm.

### 10.4. Rate limiting ở lớp phù hợp

Nếu một team tạo burst lớn, có thể kiểm soát concurrency ở CI, API gateway/reverse proxy hoặc network layer theo khả năng kiến trúc. Cần bảo đảm không chặn request upload nhiều phần hoặc Docker manifest/layer hợp lệ. Nexus repository-specific HTTP settings không phải bộ rate limiter chung cho mọi inbound client.

## 11. Blob Store, database và network là bottleneck phổ biến

### 11.1. Blob Store latency

Sonatype nhấn mạnh storage performance ảnh hưởng mạnh đến Nexus. Blob Store nên đặt ở vùng có latency thấp với Nexus. Object storage khác region có thể rất chậm; tài liệu Storage Planning cảnh báo cloud object store có thể chậm tới ba lần file-based blob store trong một số phép đo/kiến trúc và phụ thuộc network giữa Nexus với object store. Đây không phải tỷ lệ cố định cho mọi vendor/workload. (https://help.sonatype.com/en/storage-planning.html)

Kiểm tra:

- Blob Store cùng region với Nexus khi dùng cloud object storage.
- Network latency/throughput và request errors.
- Disk IOPS/latency nếu file-based.
- Object-store request rate/throttling.
- Blob Store free capacity và lifecycle policy.
- Không sửa/xóa file bên trong blob directory bằng công cụ ngoài Nexus.

### 11.2. PostgreSQL latency

Đo active connections, connection wait, query duration, locks, checkpoint/autovacuum, CPU/IO và storage latency. Sonatype khuyến nghị vacuuming và routine reindexing theo tình trạng; database maintenance nặng thực hiện ngoài giờ hoạt động. Đặt slow query logging có kiểm soát, không log statement nhạy cảm không cần thiết. (https://help.sonatype.com/en/install-nexus-repository-with-a-postgresql-database.html)

### 11.3. Network và upstream

Đối chiếu request.log, outbound-request.log, proxy access logs, DNS, TLS và firewall. Một inbound GET chậm có thể chờ upstream khi cache miss, nhưng có thể nhanh khi cache hit. Đo cả hai trường hợp.

## 12. Capacity planning và sizing

Sonatype system requirements dùng profile size dựa trên request rate và đưa ra khuyến nghị CPU/RAM theo Extra-Small đến Extra-Large. Ví dụ tài liệu công bố các profile từ khoảng 100 sustained requests/second cho XS đến 15,000 cho XL, mỗi profile có spike target và số node/vCPU/memory tương ứng. Đây là sizing guideline cho kiến trúc tham chiếu, không thay cho load test của workload thực tế. (https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html)

Khi sizing, xác định:

- Sustained requests/second và burst.
- Tỷ lệ GET/HEAD/PUT/POST.
- Artifact size distribution.
- Docker layer size và concurrency.
- Cache hit ratio.
- Số repository/group/proxy và metadata load.
- Số CI agents và cadence.
- Blob Store backend/region/latency.
- Database mode/connection budget.
- Task schedule và peak maintenance work.
- HA nodes, failover capacity và PostgreSQL max connections.

### 12.1. Không chỉ nhìn CPU

Nexus performance thường phụ thuộc I/O disk và network hơn CPU theo tài liệu system requirements. CPU vẫn quan trọng với workload dài, indexing, compression, TLS và thread count. Nếu CPU thấp nhưng request chậm, xem storage/network/database trước khi tăng vCPU. (https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html)

### 12.2. Headroom và failover

HA cluster cần đủ capacity khi một node dừng hoặc failover. Không tính capacity ở trạng thái tất cả node khỏe rồi bỏ qua tải dồn lên node còn lại. Đảm bảo PostgreSQL max_connections và storage/network chịu được failover traffic.

## 13. Quy trình tuning từng bước

~~~mermaid
flowchart TD
    Symptom["Observe performance symptom"] --> Scope["Classify inbound / outbound / DB / storage / task"]
    Scope --> Baseline["Collect baseline metrics and logs"]
    Baseline --> Hypothesis["Form one bottleneck hypothesis"]
    Hypothesis --> Change["Change one setting or schedule"]
    Change --> Test["Repeat representative load test"]
    Test --> Better{"SLO and downstream healthy?"}
    Better -->|Yes| Record["Document effective config and monitor"]
    Better -->|No| Rollback["Restore previous setting"]
    Rollback --> Baseline
~~~

Quy trình:

1. Mô tả symptom có thể đo: p95 tăng, 503, pool wait, task overlap, blob latency.
2. Xác định scope: endpoint/repository/node/time/workload.
3. Thu thập baseline cùng load profile.
4. Xác định bottleneck có bằng chứng.
5. Chọn một thay đổi nhỏ nhất.
6. Thử trong staging hoặc canary.
7. Chạy lại cùng benchmark/load profile.
8. So throughput, tail latency, error rate và downstream metrics.
9. Giữ thay đổi chỉ khi cải thiện rõ và không tạo bottleneck mới.
10. Lưu config diff, version, owner, kết quả và rollback command.

Không tối ưu theo cảm giác hoặc thay đồng thời thread pool, DB pool, timeout và task schedule.

## 14. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Nhiều request timeout cùng lúc | Jetty threads bận, database wait, storage/network chậm | Correlate request latency, thread dump, DB pool, I/O |
| 503/504 khi CI burst | Inbound saturation hoặc reverse proxy timeout | Đo request rate/queue, proxy timeout và downstream |
| 407/502 từ proxy repository | Outbound proxy/auth/upstream timeout | Đọc outbound log, proxy log và remote status |
| PostgreSQL connection timeout | Pool cạn hoặc DB max_connections đạt giới hạn | So pool active/wait với DB connections |
| Tăng Jetty threads nhưng throughput không tăng | Bottleneck ở DB/storage/CPU/upstream | Rollback, xác định downstream saturation |
| Docker pull chậm | Blob Store/network/object storage latency hoặc concurrency burst | Đo layer size, storage throughput và node network |
| Task chạy lấn giờ build | Schedule không hợp lý hoặc task kéo dài | Đọc task log, chuyển maintenance window |
| Cleanup/compact tăng latency | Cạnh tranh Blob Store/database I/O | Điều chỉnh lịch, chạy từng task theo phụ thuộc |
| Upstream thỉnh thoảng timeout | Remote latency, DNS/TLS, timeout/retry không phù hợp | So connect vs response time và failure type |
| Connection reset sau idle | Keep-alive dài hơn proxy/LB idle timeout | So timeout giữa Nexus, proxy, firewall |
| Database CPU cao sau tăng pool | Quá nhiều query chạy đồng thời/lock contention | Hạ pool, tìm slow queries/locks |
| Heap/GC tăng theo concurrency | Nhiều request/response buffer hoặc task cùng chạy | Xem heap, GC, artifact size và task overlap |

### 14.1. Một request chậm

1. Ghi request URI, repo, user, node và timestamp.
2. Xem request.log để lấy status/elapsed time.
3. Nếu proxy cache miss, xem outbound-request.log.
4. Xem nexus.log quanh thời điểm đó.
5. Đối chiếu PostgreSQL query/connection metrics.
6. Kiểm tra Blob Store/network latency.
7. Phân loại chậm do connect, response wait hay file transfer.

### 14.2. Toàn hệ thống chậm vào giờ CI

1. Đối chiếu CI concurrency và request rate.
2. Kiểm Jetty active/queued thread nếu metric có.
3. Kiểm database pool và PostgreSQL max_connections.
4. Kiểm CPU, GC, disk IOPS, Blob Store throughput.
5. Xem maintenance task nào chạy cùng thời điểm.
6. Giảm burst ở CI hoặc dịch task nặng trước khi tăng giới hạn server.

### 14.3. Task background làm storage chậm

1. Tìm task và log execution.
2. Xác định repository/blob store được xử lý.
3. Xem task có overlap với cleanup/compact/backup khác không.
4. Theo dõi disk/object-store latency và DB load.
5. Dịch lịch hoặc chia scope nếu task cho phép.
6. Không kill tiến trình hoặc xóa lock/blob thủ công.

## 15. Bài tập thực hành

### Bài 1 — Đo baseline download

Tạo test Maven repository với một artifact nhỏ và một artifact lớn. Đo 10/50/100 client đồng thời, lưu throughput, p50/p95/p99, error rate, CPU, memory và Blob Store latency. Lặp lại với cache hit và cache miss để thấy khác biệt.

### Bài 2 — Tách connect timeout và request timeout

Dùng staging upstream test có latency mô phỏng. Tạo tình huống connect chậm và tình huống kết nối thành công nhưng response chậm. Quan sát outbound log, xác định timeout nào kích hoạt. Không đưa delay test vào remote production.

### Bài 3 — PostgreSQL pool budget

Với cluster 3 node và pool 100/node, tính connection tối đa từ Nexus. Đưa max_connections, monitoring/admin headroom và ứng dụng khác vào bảng. Chứng minh budget không vượt giới hạn DB; thử quan sát pool wait ở staging.

### Bài 4 — Jetty thread saturation

Tạo tải đồng thời có giới hạn trong staging. Thu thread dump/metric nếu có; phân biệt request thread đang xử lý CPU, chờ DB hay chờ I/O. Không tăng maxThreads cho tới khi xác định được downstream capacity. Thử tăng nhỏ một tham số, so throughput và tail latency, sau đó rollback.

### Bài 5 — Lịch background task

Tạo maintenance calendar cho repository cleanup, unused asset cleanup và compact blob store. Cố ý đặt hai task nặng trùng giờ trong staging, đo latency, sau đó tách lịch và so sánh. Xác nhận task phụ thuộc chạy đúng thứ tự.

### Bài 6 — Retry storm

Mô phỏng upstream trả 429/503 trong môi trường test. Quan sát retry behavior và request volume. Điều chỉnh concurrency/backoff ở client hoặc upstream policy có kiểm soát; không retry vô hạn.

### Bài 7 — Blob Store backend

So sánh cùng một workload trên file-based và object storage trong môi trường test cùng vùng. Ghi throughput/latency/error rate; kiểm tra object storage cross-region có gây chậm hay không. Không suy ra kết quả benchmark từ một lần tải duy nhất.

## 16. Checklist nghiệm thu

- [ ] Đã phân biệt Jetty threads, outbound HTTP settings, DB pool và task workload.
- [ ] Đã xác định Nexus version, deployment model và cấu hình hiệu lực.
- [ ] Đã đo baseline giờ thường, giờ cao điểm và maintenance window.
- [ ] Có p50/p95/p99, throughput, error rate và kích thước artifact theo workload.
- [ ] Có CPU, memory/GC, disk/network, Blob Store và PostgreSQL metrics.
- [ ] Timeout/retry/keep-alive được chọn theo latency thực tế và upstream limits.
- [ ] Không coi HTTP timeout là DB/Jetty timeout.
- [ ] Per-repository HTTP override đã được kiểm tra khi proxy chậm.
- [ ] Jetty thread pool chỉ tăng khi có bằng chứng và test downstream capacity.
- [ ] PostgreSQL maximumPoolSize được tính theo tổng số Nexus nodes và max_connections.
- [ ] Có headroom cho admin, monitoring, migration và ứng dụng khác.
- [ ] Max lifetime phù hợp giới hạn connection của infrastructure.
- [ ] Maintenance task không chồng lấn ngoài ý muốn; task dependencies được tôn trọng.
- [ ] Task logs/duration/result được theo dõi và schedule theo server timezone.
- [ ] CI concurrency và burst được kiểm soát.
- [ ] Blob Store đặt gần Nexus và có latency/throughput đủ.
- [ ] Tuning thử trên staging/canary, thay một tham số mỗi lần.
- [ ] Có change record, rollback và post-change monitoring.
- [ ] Có load test đại diện và test failure/retry.
- [ ] Không dùng tăng thread/pool/timeout để che bottleneck chưa xác định.

## Tài liệu tham khảo chính thức

1. [Sonatype — HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html): retry, connection/socket timeout, request timeout, keep-alive và buffer defaults.
2. [Sonatype — HTTP Configuration API](https://help.sonatype.com/en/http-configuration-api.html): outbound settings API và default values được công bố theo API.
3. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): repository-level HTTP settings có thể override global settings.
4. [Sonatype — Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): Jetty thread pool, runtime configuration và lưu ý không scale chỉ bằng cách tăng threads.
5. [Sonatype — Install Nexus Repository with a PostgreSQL Database](https://help.sonatype.com/en/install-nexus-repository-with-a-postgresql-database.html): maximumPoolSize, maxLifetime, PostgreSQL maintenance và logging.
6. [Sonatype — Data Store](https://help.sonatype.com/en/data-store.html): database connection configuration và thứ tự ưu tiên.
7. [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): task schedules, default maintenance tasks, task status và notifications.
8. [Sonatype — Tasks API](https://help.sonatype.com/en/tasks-api.html): task control/stop endpoint và CRON scheduling.
9. [Sonatype — Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): profile-based CPU/memory/request-rate sizing.
10. [Sonatype — Storage Planning](https://help.sonatype.com/en/storage-planning.html): Blob Store latency, region placement và object storage performance.
