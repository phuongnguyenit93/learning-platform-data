# Dashboard kết hợp proxy, Tomcat, ứng dụng và cơ sở dữ liệu

Một hệ thống web Java có thể nhận rất nhiều request nhưng người dùng vẫn thấy chậm, dù biểu đồ CPU Tomcat còn thấp. Nguyên nhân có thể ở Nginx chờ upstream, các thread Servlet đang giữ connection pool, ứng dụng retry quá nhiều hoặc PostgreSQL bị khóa giao dịch. Ngược lại, Tomcat có thể báo nhiều kết nối nhưng database hoàn toàn khỏe vì client đang giữ HTTP keep-alive. **Dashboard một tầng hiếm khi đủ để tìm ra chỗ nghẽn end-to-end.**

Dashboard đa tầng kết hợp dữ liệu từ **proxy/load balancer → Tomcat Connector và JVM → ứng dụng Java → JDBC pool và database**, đặt các chỉ số vào cùng một trục thời gian và thống nhất các nhãn service, môi trường, phiên bản, node, route. Mục tiêu không chỉ là tạo nhiều biểu đồ, mà trả lời nhanh những câu hỏi vận hành: *Người dùng bị ảnh hưởng ở mức nào? Lỗi xuất hiện trước hay sau Tomcat? Thành phần nào đang bão hòa? Thay đổi vừa triển khai có liên quan không? Cần hành động nào an toàn?*

Bài thuộc chương **Giám sát** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, phục vụ việc học kiến trúc và vận hành Apache Tomcat như servlet container cho ứng dụng web Java, từ Connector, Servlet lifecycle, classloader, WAR, session, JNDI đến TLS, logging, hiệu năng và troubleshooting production. Nội dung tập trung vào lựa chọn tín hiệu, thiết kế dashboard Prometheus/Grafana theo cách tiếp cận tham khảo, gắn kết bốn tầng với log/tracing, đặt cảnh báo theo tác động người dùng và kiểm chứng dữ liệu trước khi sử dụng cho quyết định production.

## 1. Mục tiêu và phạm vi của dashboard

Giả sử dịch vụ Inventory có topology:

~~~mermaid
flowchart LR
    C[Browser / API Client] --> LB[Edge LB]
    LB --> P[Nginx proxy]
    P --> T1[Tomcat node A]
    P --> T2[Tomcat node B]
    T1 --> A[Inventory WAR]
    T2 --> A
    A --> Pool[JDBC pool]
    Pool --> DB[(PostgreSQL)]
~~~

Sơ đồ lược bỏ các dependency khác như Redis, message broker, outbound HTTP, DNS và TLS termination. Nếu workload có các thành phần này, dashboard cũng cần thể hiện chúng khi chúng có thể tạo ra latency hoặc lỗi. Một số node có WAR riêng và pool riêng, không phải một ứng dụng hoặc một pool duy nhất theo nghĩa bộ nhớ của sơ đồ.

### 1.1. Bốn câu hỏi theo thứ tự ưu tiên

1. **Impact:** bao nhiêu request thất bại, bao nhiêu người dùng bị ảnh hưởng, latency p95/p99 có vượt SLO?
2. **Location:** lỗi xảy ra tại edge/proxy, trước Servlet, trong ứng dụng, khi mượn JDBC Connection hay trong database?
3. **Cause:** có bão hòa CPU/thread/connection/pool, query chậm, lock contention, GC pause, upstream timeout hay deploy mới?
4. **Action:** tiếp tục điều tra, giới hạn traffic, rollback release, điều chỉnh connection pool, xử lý database hay chuyển traffic sang node khỏe?

Một dashboard tốt phải cho phép đi theo chuỗi này mà không bắt operator tìm từng metric tùy hứng trong hàng trăm biểu đồ.

### 1.2. Hai lớp người dùng dashboard

| Người xem | Câu hỏi chính | Ưu tiên hiển thị |
|---|---|---|
| On-call / Incident Commander | Có incident thực sự không? Mức độ và phạm vi? | SLO, traffic, lỗi, p95/p99, thay đổi gần đây |
| SRE / Platform | Node/proxy/Tomcat nào nghẽn? | Busy threads, connections, JVM, queue, exporter health |
| Application engineer | Endpoint hoặc phiên bản nào gây lỗi? | Route/method/status, exception, app timing, outbound calls |
| Database engineer | Database hay connection pool nghẽn? | Active sessions, locks, query latency, connection wait, disk/WAL |

Dashboard overview không nhất thiết hiển thị mọi chi tiết. Thông thường nên có một **Service Overview** dùng chung và các trang drill-down cho Proxy, Tomcat/JVM, Application, Database, Deployment.

## 2. Kiến trúc thu thập dữ liệu

Một mô hình phổ biến:

~~~mermaid
flowchart TB
    PX[Nginx stub_status / LB API] --> PE[Proxy Exporter]
    JMX[Tomcat/JVM MBeans] --> JE[JMX Exporter]
    APP[Inventory app metrics endpoint] --> AM[Application Exporter / Micrometer]
    PG[(PostgreSQL statistics views)] --> PGE[Postgres Exporter]
    PE --> PR[Prometheus / metrics backend]
    JE --> PR
    AM --> PR
    PGE --> PR
    PR --> GF[Grafana Dashboards]
    PR --> AL[Alerting rules / Alertmanager]
    L[Proxy/Tomcat/Application logs] --> LOG[Log backend]
    TR[Distributed traces] --> TRACE[Tracing backend]
    GF -. drill-down .-> LOG
    GF -. drill-down .-> TRACE
~~~

Prometheus thường **scrape** HTTP metrics endpoints theo chu kỳ. Exporter là thành phần đọc nguồn có giao diện khác (ví dụ JMX hoặc pg_stat_database) rồi chuyển đổi thành metrics với tên, kiểu dữ liệu và labels. Nó không tự làm database truy vấn nhanh hơn hoặc ngăn Tomcat bị quá tải.

### 2.1. Ai cung cấp dữ liệu ở mỗi tầng?

| Tầng | Nguồn dữ liệu | Cách thu thập thường gặp | Giới hạn cần nhớ |
|---|---|---|---|
| Proxy OSS Nginx | stub_status | NGINX Prometheus Exporter | Chủ yếu connections/request counters; không có sẵn p95 latency/status per route |
| Nginx Plus / Ingress | Plus API, controller metrics, proxy logs | Exporter/Ingress instrumentation | Tên metric và độ chi tiết phụ thuộc sản phẩm |
| HAProxy / LB | HAProxy statistics, cloud LB metrics | Native endpoint, exporter, vendor integration | Counter/status và histogram không nhất quán giữa vendor |
| Tomcat | Catalina JMX MBeans | Prometheus JMX Exporter Java agent | Metric name do exporter rules quy định |
| JVM | Memory/GC/thread/class metrics | JMX Exporter, JVM runtime instrumentation | JMX heap/GC không thay OS/container metrics |
| Application | Timers, counters, histograms | Micrometer, OpenTelemetry hoặc custom endpoint | Phải instrument đúng route/operation, không tự có mọi metric |
| JDBC pool | Pool MBeans hoặc framework metrics | JMX exporter/Micrometer | DB pool active != PostgreSQL active sessions trong mọi thời điểm |
| PostgreSQL | Statistics views | postgres_exporter hoặc DB monitoring | Không tự có query-level traces/latency của từng HTTP endpoint |
| Hệ điều hành/container | CPU, memory, I/O, network | node_exporter, cAdvisor, runtime metrics | Cần phân biệt container limit và host capacity |

Không giả định các tên metric từ một dashboard template trên Internet sẽ khớp bản exporter đang dùng. Trước khi vẽ panel, mở endpoint thực tế, xem tên/loại metric và labels; tài liệu chính thức cho từng version là nguồn tham khảo.

### 2.2. Mỗi luồng observability giải quyết gì?

**Metrics** cho biết xu hướng và kích thước sự cố. **Logs** cho biết các sự kiện và exception cụ thể. **Traces** giúp thấy các span/hop của một request. **Health checks** trả lời node hiện có nên nhận traffic không. Chúng bổ sung nhau:

- Dashboard thấy p99 tăng và pool pending tăng.
- Trace cho biết phần lớn latency nằm ở JDBC acquire.
- Log có request ID gắn với pool timeout.
- DB metrics cho thấy active sessions và lock waits.

Không cố gắng nhét request ID, SQL text hay stack trace vào labels của time series chỉ để làm dashboard “đầy đủ”; đây là dữ liệu có độ biến thiên cao, nên nằm trong logs/traces đã được bảo vệ.

## 3. RED, USE và các Golden Signals

### 3.1. RED cho traffic ở mức dịch vụ

RED = **Rate, Errors, Duration**:

| Tín hiệu | Ví dụ | Trả lời |
|---|---|---|
| Rate | Requests/second qua API /orders | Bao nhiêu traffic đang được phục vụ? |
| Errors | Tỷ lệ request thất bại theo định nghĩa SLI | Khách hàng gặp bao nhiêu lỗi? |
| Duration | p50, p95, p99 latency | Người dùng phải chờ bao lâu? |

Đây thường là hàng đầu của dashboard, cùng với số liệu deploy/canary và traffic split theo version. Các metric cần tính trên **cùng tập request đủ điều kiện** để tỷ lệ lỗi không vô nghĩa.

### 3.2. USE cho tài nguyên

USE = **Utilization, Saturation, Errors**:

| Tài nguyên | Utilization | Saturation | Errors |
|---|---|---|---|
| Tomcat worker threads | Busy/available threads | Requests đợi executor hoặc queue | Thread pool rejects/timeout, nếu có |
| Tomcat connections | Active/max connections | Backlog/accept pressure nếu đo được | Connection reset/timeout |
| JVM heap | Used/max hoặc so với committed | GC pressure/allocation rate | OOM, GC overhead |
| JDBC pool | Active/max connections | Pending/waiting borrowers | Acquire timeout |
| PostgreSQL | DB CPU, active connections | Locks, long queries, I/O queue | Deadlocks, failed queries |
| Disk | Space/throughput utilization | I/O queue/latency | I/O errors, out-of-space |

Không tự suy “CPU thấp nghĩa là còn nhiều capacity”. Thread có thể chờ network hoặc DB lock nên CPU thấp trong khi request latency rất cao.

### 3.3. Golden Signals

Bốn tín hiệu phổ biến là **latency, traffic, errors và saturation**. RED đặc biệt dễ đọc ở cấp HTTP service, USE thích hợp cho hạ tầng. Trên dashboard đa tầng, kết hợp chúng để lần theo **tác động khách hàng → áp lực tài nguyên**, tránh xem mỗi con số một cách cô lập.

## 4. Thiết kế SLI và SLO trước khi chọn panel

SLI (Service Level Indicator) là phép đo chất lượng dịch vụ. SLO (Service Level Objective) là mục tiêu cho SLI trên khoảng thời gian xác định.

### 4.1. Ví dụ dịch vụ Inventory

Một mô hình **minh họa**, không phải tiêu chuẩn áp cho mọi công ty:

| SLI | Định nghĩa đề xuất | SLO ví dụ |
|---|---|---|
| Availability của API đọc | 1 - bad/eligible requests | 99,9% trong 28 ngày |
| Latency API đọc | Request đủ điều kiện hoàn tất trong 500 ms | >= 95% trong 28 ngày |
| Latency API tạo đơn | Request hợp lệ hoàn tất dưới 2 s | >= 99% trong 28 ngày |
| Upload availability | Không gặp lỗi server đối với upload hợp lệ theo contract | Theo nhu cầu sản phẩm |

Chọn rõ **eligible requests**: có loại bỏ health checks, robot traffic, 4xx do client gửi sai, timeout do client chủ động hủy hay không? Nên phân biệt 5xx do hệ thống với 429 rate limit có chủ đích, và 499 do client rời đi (Nginx log status riêng). Một định nghĩa sai tạo dashboard xanh dù khách hàng thật đang bị ảnh hưởng.

### 4.2. Error budget và tỷ lệ đốt

Với availability SLO 99,9%, tỷ lệ lỗi cho phép trong cửa sổ là **0,1% = 0,001** của request đủ điều kiện. Nếu tỷ lệ lỗi hiện tại là 1%, burn rate xấp xỉ:

~~~text
burn rate = current error ratio / allowed error ratio
          = 0.01 / 0.001
          = 10
~~~

Burn rate 10 nghĩa là ngân sách lỗi bị tiêu hao với tốc độ gấp khoảng 10 lần tốc độ tương ứng với mục tiêu, **không** khẳng định SLO 28 ngày đã bị vi phạm. Muốn cảnh báo đáng tin cậy, xem đồng thời cửa sổ ngắn và dài, volume requests, sự thay đổi trong lưu lượng và metric không có dữ liệu.

### 4.3. Dashboard phải thể hiện tác động, không chỉ hạ tầng

Tomcat busyThreads=90% chưa đủ để page đội trực nếu p95 latency và tỷ lệ lỗi vẫn bình thường, traffic có thể chỉ tăng đột biến ngắn. Ngược lại, 5xx tăng nhanh trong khi CPU thấp vẫn cần phản ứng vì database bị lock hoặc proxy không kết nối được backend.

Nên tách **customer-impact alerts** (page) khỏi **capacity/diagnostic alerts** (ticket/warning) theo runbook và ownership.

## 5. Nhãn (labels), đơn vị và khả năng so sánh

Các tầng chỉ có thể được so sánh nếu dữ liệu có danh tính thống nhất. Một chỉ số requests/second từ Nginx, Tomcat và framework có thể đo ở thời điểm khác nhau, trên các nhóm request khác nhau, với số lần retry khác nhau. Tên tương tự không đảm bảo số liệu tương đương.

### 5.1. Bộ nhãn tối thiểu

Ví dụ chuẩn hóa metadata:

| Label | Ví dụ | Ý nghĩa |
|---|---|---|
| service | inventory | Tên dịch vụ logic |
| environment | production | Môi trường |
| cluster | hcm-prod | Cụm triển khai |
| layer | proxy, tomcat, application, database | Tầng dữ liệu |
| instance | 10.0.10.21:9404 | Endpoint scrape; không đồng nhất với HTTP node name |
| node | inventory-01 | Danh tính node nếu được cấp |
| version | 2.4.0 | Artifact version; chỉ khi có nguồn tin cậy |
| route | /api/orders/{id} | Route template có cardinality hữu hạn |
| method | GET | Phương thức HTTP |
| status hoặc status_class | 200 hoặc 2xx | Kết quả response |

Không phải mỗi metric đều cần mọi label. Một metric PostgreSQL nên gắn database/instance, một metric Tomcat nên có Connector/Host khi thực sự liên quan, và traffic nên gắn route template sau khi framework resolve routing. Thống nhất tên các nhãn cần thiết cho phép dashboard dùng bộ lọc service/environment/cluster chung.

### 5.2. Tránh cardinality explosion

Mỗi tổ hợp labels tạo ra một time series. Ví dụ:

~~~text
100 routes × 5 methods × 5 status classes × 30 instances
  = 75.000 series trước khi tính histogram buckets và các labels khác
~~~

Nếu dùng 20 histogram buckets, số lượng time series cho riêng một nhóm đo có thể tăng thêm hàng trăm nghìn hoặc hơn, tùy layout của histogram và các series count/sum. Không cần gắn mọi label lên mọi bucket để có dashboard tốt.

Các labels **không nên** đưa vào metrics:

- Request ID, trace ID, session ID.
- User ID, email, IP client riêng lẻ.
- Raw URL như /orders/123456, query string hoặc SQL text.
- Exception message chứa chi tiết dữ liệu.
- Object ID nghiệp vụ có hàng triệu giá trị.

Thay URL cụ thể bằng route template như /orders/{id}, gom các status codes theo nhóm khi phù hợp và kiểm tra số series sau mỗi lần thay instrumentation.

### 5.3. Các đơn vị phải công bố rõ ràng

| Loại | Đơn vị khuyến nghị trong metrics | Hiển thị Grafana |
|---|---|---|
| Thời gian | Seconds | ms hoặc s tùy panel |
| Bytes | Bytes | MiB/GiB cho bộ nhớ và disk |
| Request rate | Requests/second | req/s |
| Error ratio | 0–1 | Percent |
| CPU usage | Theo seconds/second hoặc core usage tùy metric | Core hoặc percent sau chuẩn hóa |
| Connection/thread/session counts | Count | Số nguyên |

Một metric tên có hậu tố _seconds không được nhân 1000 trong biểu thức rồi vẫn đặt unit seconds. Tương tự, metric JVM used bytes không nên chia thêm hệ số khi Grafana đã được đặt unit bytes.

### 5.4. Time alignment và scrape interval

Nếu proxy được scrape 15 giây/lần, Tomcat 30 giây/lần và database 60 giây/lần, một spike kéo dài 10 giây có thể chỉ xuất hiện ở một số nguồn. Điều này không chứng minh các nguồn khác không chịu ảnh hưởng; cần xét độ phân giải mẫu.

Chọn scrape interval theo mức biến động, chi phí và nhu cầu điều tra, ví dụ:

- Proxy/Tomcat/JVM/app: 15–30 giây với workload có thay đổi nhanh.
- Database: 15–60 giây tùy truy vấn exporter và khả năng DB.
- Tracing/logs: sự kiện gần thời gian thực theo ingestion pipeline.

Đây là ví dụ thiết kế, không phải con số tối ưu phổ quát. Bất kể interval, đồng bộ clock (NTP), timezone và kiểm tra ingestion lag để so sánh cùng một incident.

## 6. Proxy/LB metrics: biết traffic bị chặn ở đâu

### 6.1. NGINX OSS stub_status

NGINX bản open source có thể xuất một số counters/connections qua ngx_http_stub_status_module. Ví dụ endpoint nội bộ:

~~~nginx
server {
    listen 127.0.0.1:8081;

    location = /stub_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

Đây là cấu hình **minh họa** nếu exporter cùng host có thể kết nối loopback. Nếu exporter ở container khác, phải chọn interface/mạng quản trị phù hợp và giới hạn firewall; không chỉ sao chép 127.0.0.1 khi topology khác. Một số bản phân phối/module không bật stub_status mặc định.

NGINX Prometheus Exporter có thể scrape endpoint này rồi cung cấp metrics như:

| Metric trong exporter NGINX OSS | Ý nghĩa |
|---|---|
| nginx_up | Exporter kết nối và lấy status NGINX thành công hay không |
| nginx_connections_active | Số kết nối client active |
| nginx_connections_reading | Các kết nối đang đọc request headers |
| nginx_connections_writing | Các kết nối đang viết response |
| nginx_connections_waiting | Kết nối client keep-alive idle |
| nginx_connections_accepted | Tổng số connections đã accept |
| nginx_connections_handled | Tổng connections đã xử lý |
| nginx_http_requests_total | Tổng số HTTP requests theo stub_status |

Các tên trên là nhóm metrics của NGINX Prometheus Exporter hiện hành, nhưng phải kiểm tra output phiên bản cụ thể. Counter không tăng theo cách tương đương với application request count nếu Nginx có health requests, HTTP/2 multiplexing, proxy retries hoặc request bị chặn trước backend.

### 6.2. Điểm mù của NGINX OSS stub_status

stub_status **không** cung cấp trực tiếp toàn bộ những thứ thường muốn vẽ:

- HTTP status per route (2xx/4xx/5xx).
- p50/p95/p99 upstream response latency.
- Status của từng backend node hoặc nguyên nhân 502/504.
- Request/response bytes theo route.
- TLS handshake errors per hostname.

Muốn có các biểu đồ đó, cần thêm access log dựa trên log pipeline, instrumentation của Ingress controller, bản NGINX Plus API hoặc nguồn metric bổ sung. Không tạo panel “Nginx 5xx” trỏ vào nginx_http_requests_total rồi suy rằng counter này chứa nhãn status.

### 6.3. NGINX Plus, HAProxy và cloud LB

Với HAProxy, cần dùng metrics/stats endpoint hoặc exporter phù hợp. Với NGINX Plus, API cung cấp telemetry phong phú hơn stub_status. Cloud LB có thể cung cấp các chỉ số như request count, backend response latency, 4xx/5xx, healthy targets, connection errors nhưng tên và semantics thay đổi theo nhà cung cấp.

Dashboard overview nên chuẩn hóa các **tín hiệu logic**:

~~~text
edge_requests_per_second
edge_server_error_ratio
proxy_upstream_error_ratio
proxy_upstream_p95_seconds
backend_healthy_targets
proxy_active_connections
~~~

Những tên trên là **mô hình tín hiệu cần có**, không phải Prometheus metric được bảo đảm tồn tại. Phải định nghĩa mapping tới metric thực từ LB/Ingress/log collector trước khi viết PromQL.

### 6.4. Kiểm tra lỗi chặn trước Tomcat

Một request upload 60 MiB có thể bị Nginx trả 413 vì client_max_body_size, không vào Tomcat. Khi đó:

- Counter số request ở edge/proxy tăng.
- Application request counter có thể không tăng.
- Tomcat busy threads chưa chắc thay đổi.
- Database metrics không đổi.

Vì vậy, biểu đồ **edge status vs application status** đặc biệt quan trọng. Nếu chỉ nhìn 5xx của app, toàn bộ lỗi 413/429/502 ở proxy có thể bị bỏ sót.

### 6.5. Phân biệt frontend 5xx và upstream 5xx

Một 502 từ proxy có thể là lỗi kết nối Tomcat, response header không hợp lệ hoặc backend reset; ứng dụng có thể không tạo HTTP 502 nào. Ngược lại, một Servlet tự trả 503 có thể đi qua Nginx và được ghi thành upstream_status=503.

Để điều tra, nên đo riêng:

- Client-facing response status ở edge/proxy.
- Upstream status mà proxy nhận, nếu có.
- Tomcat/application response status.
- Lý do lỗi hoặc counters của upstream connection reset/timeout.

Không cộng ba bộ 5xx này thành “tổng số lỗi của khách hàng” vì **một request có thể xuất hiện ở nhiều tầng**. Chọn một điểm đo SLI chuẩn tại edge hoặc app phù hợp với hợp đồng sản phẩm.

## 7. Tomcat metrics qua JMX

Tomcat cung cấp nhiều MBeans trong domain Catalina, ví dụ ThreadPool, GlobalRequestProcessor và Manager. JMX giúp quan sát bộ xử lý HTTP, lifecycle, session và một số thống kê runtime. Tên và thuộc tính MBean còn phụ thuộc Connector, Host/Context, Tomcat version và exporter.

### 7.1. Các nhóm MBean quan trọng

| MBean / nhóm khái niệm | Chỉ số cần quan tâm |
|---|---|
| Catalina:type=ThreadPool,... | currentThreadsBusy, currentThreadCount, maxThreads và các thuộc tính kết nối phù hợp |
| Catalina:type=GlobalRequestProcessor,... | requestCount, errorCount, bytesReceived, bytesSent, processingTime, maxTime |
| Catalina:type=Manager,... | activeSessions, expiredSessions và số liệu phiên theo Context |
| java.lang:type=Memory | Heap/non-heap used, committed, max |
| java.lang:type=GarbageCollector,... | Collection count, collection time hoặc telemetry GC phù hợp |
| java.lang:type=Threading | Live thread count, daemon threads, peak thread count |

ObjectName đầy đủ của Connector có thể chứa name="http-nio-8080" hoặc một tên khác; các thuộc tính cần được kiểm chứng bằng JMX MBean browser hoặc exporter thực tế. **Không mặc định mọi thuộc tính có trên mọi Connector hoặc Executor**. Nếu Connector dùng Executor dùng chung hoặc virtual threads, cách giải thích busy/max threads phải được điều chỉnh theo runtime.

### 7.2. Thread pool utilization

Một panel tham khảo có thể biểu diễn:

~~~text
Busy thread ratio =
  currentThreadsBusy / maxThreads
~~~

Tỷ lệ này hữu ích khi dùng thread pool truyền thống với MBean/thuộc tính tương thích. Nhưng nó không biểu diễn số request đang chờ trong accept backlog, không đo query latency và không phải concurrency limit của DB pool. Khi dùng Executor chia sẻ nhiều Connectors, cần đo đúng pool sở hữu worker threads, tránh chia một thuộc tính busy theo một maxThreads không thực sự áp dụng.

### 7.3. GlobalRequestProcessor

Nhóm này thường có các counters như:

- requestCount: tổng requests đã xử lý theo phạm vi processor.
- errorCount: lỗi theo cách Tomcat xác định cho processor.
- processingTime: tổng processing duration được tính theo đơn vị của MBean.
- bytesReceived/bytesSent: tổng bytes được ghi nhận.
- maxTime: thời gian xử lý request lớn nhất ghi nhận theo phạm vi theo dõi.

**Không** lấy maxTime làm p99 latency. Đây là giá trị cực đại theo lịch sử của một processor/MBean và không tạo distribution. Tương tự, average từ processingTime/requestCount không cho biết tail latency. Muốn p95/p99 theo route, cần histogram/trace từ ứng dụng hoặc proxy.

Khi chuyển các attributes này qua Prometheus, cần kiểm tra kiểu counter/gauge và đơn vị. Một số JMX attributes dùng milliseconds trong khi Prometheus metric convention ưu tiên seconds; exporter rule nên có quy đổi nếu muốn tên metric mang hậu tố _seconds.

### 7.4. Tomcat sessions

MBeans quản lý session có thể cho biết activeSessions, số session expired và những thống kê khác. Đây là tín hiệu hữu ích cho ứng dụng dùng HttpSession, nhưng **activeSessions không đồng nghĩa active users hoặc request concurrency**. Một user có thể mở nhiều sessions, một session có thể idle, và API stateless/JWT có thể gần như không tạo HttpSession.

Nếu có session replication/clustering, thêm metrics của replication hoặc sticky sessions theo kiến trúc. Đừng cảnh báo “người dùng mất hết” chỉ vì activeSessions giảm khi release stateless app.

### 7.5. Công cụ xem trước MBeans

Trong môi trường được phép, operator có thể dùng JConsole/VisualVM/JMX tooling cục bộ với quyền OS phù hợp, hoặc MBean inspection đã được bảo vệ. Tomcat có Manager JMX Proxy Servlet nhưng đó là **management interface nhạy cảm**; không mở public chỉ để Grafana có số liệu.

Đối với việc thu thập thường trực, dùng Java agent exporter hoặc một collector nội bộ có authentication/network isolation phù hợp, thay vì bật remote JMX RMI không kiểm soát.

## 8. JMX Exporter Java agent và thực tế đặt tên metrics

Prometheus không trực tiếp hiểu mọi thuộc tính JMX. Prometheus JMX Exporter có thể chạy dạng **Java agent** trong JVM Tomcat, đọc MBeans cục bộ và phơi metrics qua HTTP endpoint cho Prometheus scrape.

### 8.1. Mẫu khởi chạy tham khảo

Giả sử đã tải đúng JAR exporter theo quy trình quản lý dependency và có config riêng:

~~~text
-javaagent:/opt/monitoring/jmx_prometheus_javaagent.jar=9404:/etc/monitoring/tomcat-jmx.yml
~~~

Khai báo này là **ví dụ cú pháp**, dùng tên JAR giả định để không khóa vào một version. Cần đối chiếu cú pháp javaagent/version, file path và các tham số bảo mật của release JMX Exporter cụ thể. JVM option phải được cấu hình ở cơ chế khởi chạy thật sự của Tomcat (systemd, service wrapper, container entrypoint hoặc setenv) và thường cần restart JVM.

### 8.2. Config exporter cần chọn đối tượng hữu ích

Ví dụ rút gọn thể hiện cách whitelist thuộc tính, không phải bảng mapping đầy đủ cho Tomcat:

~~~yaml
# tomcat-jmx.yml - minh họa cấu trúc.
startDelaySeconds: 0
lowercaseOutputName: true
lowercaseOutputLabelNames: true

rules:
  # Từng pattern cho ObjectName/attribute cần được xác nhận
  # trên đúng phiên bản exporter và Tomcat.
  - pattern: 'java.lang<type=Memory><HeapMemoryUsage>Used'
    name: demo_jvm_heap_used_bytes
    type: GAUGE
~~~

Rule ví dụ chỉ minh họa định hướng và **không bảo đảm khớp MBean ở mọi phiên bản**; JMX Exporter có ngữ pháp pattern dựa trên cách nó biểu diễn MBean/CompositeData, cần kiểm tra output trực tiếp và cấu hình chính thức của release đang dùng. Trong production, nên bắt đầu từ một tập rules đã kiểm thử của tổ chức, giữ tên metric/units ổn định qua upgrade và tránh regex bắt toàn bộ MBeans.

Nếu không chắc một rule có khớp hay không, xem endpoint /metrics trong staging để xác minh có time series; không chỉ thấy exporter up=1 rồi kết luận tất cả Tomcat MBeans đã được thu.

### 8.3. Đừng mở exporter ra Internet

Endpoint metrics có thể lộ tên host, runtime version, danh sách class, memory, thread, database pool và nội dung vận hành nhạy cảm. Bảo vệ bằng network policy, bind interface/port thích hợp, authentication hoặc TLS ở collector/proxy khi cần. Không mở JMX RMI remote chỉ vì muốn xem MBeans nếu Java agent trong process đủ đáp ứng.

Nếu exporter dùng một HTTP listener trong JVM, phải đánh giá thêm footprint, giới hạn scrape load và hành vi khi collector chậm. Một scrape timeout của exporter không nên làm request nghiệp vụ bị block.

### 8.4. Phân biệt các dấu hiệu exporter

- Prometheus metric up=1 chỉ chứng minh scrape endpoint trả lời theo quy tắc Prometheus.
- Một metric riêng do exporter tạo có thể cho biết exporter có đọc được nguồn dữ liệu hay không.
- Đối với Nginx exporter, nginx_up=1 cho biết lấy stub_status thành công.
- Đối với DB exporter, pg_up=1 (nếu exporter cung cấp) báo kết nối/thu thập PostgreSQL theo semantics phiên bản.
- Business health/readiness cần kiểm tra riêng; Prometheus scrape thành công **không** chứng minh API /checkout đang hoạt động.

## 9. JVM và tài nguyên của Tomcat node

Một Tomcat khỏe cần không chỉ đủ worker threads mà còn đủ heap, native memory, CPU, network và file descriptors.

### 9.1. JVM heap và GC

Những panel quan trọng:

- Heap used/committed/max, ưu tiên xem theo memory pool/generation khi exporter cung cấp.
- Allocation rate và số lần GC, thời gian pause hoặc duration histogram khi có.
- Live threads, thread states, deadlock warning.
- Class loading/unloading và metaspace usage.
- Process uptime và số lần restart trong một khoảng thời gian.

Heap used cao nhưng GC vẫn ổn định không tự chứng minh memory leak. Cần quan sát **xu hướng sau GC, allocation, pause và OOM**, so với memory limit của container. Không chỉ dùng heap max để tính memory pressure vì JVM còn metaspace, thread stacks, direct buffers, native allocations và các vùng khác.

### 9.2. OS/container saturation

| Tài nguyên | Metric cần có | Triệu chứng |
|---|---|---|
| CPU | CPU usage/quota/throttling | Latency tăng cùng CPU throttling hoặc run queue |
| Memory | RSS/container working set, limit, OOM kills | Pod bị restart hoặc JVM bị kill |
| Disk | Free space, inode, write latency | Access/log/temporary files bị lỗi |
| Network | RX/TX, drops, errors, connection resets | 502, handshake failure, retransmits |
| File descriptors | Open FDs/max FDs | Không accept socket mới, lỗi mở file |

Trong Kubernetes, CPU throttling xảy ra khi dùng quota dù host có idle CPU. Node CPU 20% không có nghĩa pod Tomcat còn 80% CPU budget. Cần xem container cgroup metrics và limits thực tế.

### 9.3. Thread trạng thái WAITING không tự là sự cố

JVM có thể có nhiều threads ở trạng thái WAITING/TIMED_WAITING vì pool threads nhàn rỗi. Muốn tìm thread starvation, kết hợp:

- Tomcat busy threads và request concurrency.
- Latency p95/p99 theo route.
- Thread dump đúng thời điểm.
- JDBC acquire wait, downstream HTTP latency, lock contention.

Không alert chỉ vì tổng live JVM thread count vượt một con số cố định chưa được sizing.

### 9.4. Virtual threads cần cách đọc khác

Nếu Tomcat được cấu hình dùng virtual threads với JDK phù hợp, số virtual thread có thể lớn và MBeans platform thread pool không còn phản ánh request concurrency theo cùng cách như mô hình một request/một platform thread. Khi đó phải đo **in-flight requests, queueing, CPU, downstream pool saturation và virtual-thread diagnostics** phù hợp.

Không xây alert dựa trên busy/maxThreads truyền thống rồi áp nguyên cho workload đã chuyển virtual threads.

## 10. Application instrumentation: đo những gì người dùng trải nghiệm

Tomcat JMX biết tổng số request và mức sử dụng thread ở Connector, nhưng không biết mọi endpoint nào chậm vì logic nào. Instrumentation ở tầng ứng dụng cung cấp route, status, exception, service dependency và business events.

### 10.1. Nhóm metrics tối thiểu

| Tín hiệu ứng dụng | Loại metric | Labels nên có |
|---|---|---|
| HTTP requests | Counter | service, environment, route, method, status |
| HTTP duration | Histogram hoặc timer | service, environment, route, method, outcome |
| In-flight HTTP requests | Gauge | service, node, route nhóm rộng nếu cần |
| Outbound HTTP calls | Counter/histogram | dependency, operation, status/outcome |
| Retry attempts | Counter | dependency, reason loại nhỏ |
| Queue depth/job pending | Gauge | queue/job_type |
| Business outcomes | Counter | operation, outcome; không user ID |
| Exceptions | Counter | exception category hữu hạn, không exception message |

Ví dụ Inventory: /api/orders/{id}, /api/upload và /api/items nên có latency distribution độc lập. Không đo chung một p95 của tất cả endpoints nếu workload gồm cả upload lớn và API truy vấn 30 ms; kết quả có thể che tình trạng của cả hai.

### 10.2. Ví dụ contract tên metrics tự định nghĩa

Để làm bài thực hành, giả sử ứng dụng **tự instrument** những metric sau:

~~~text
inventory_http_requests_total
inventory_http_request_duration_seconds_bucket
inventory_http_request_duration_seconds_sum
inventory_http_request_duration_seconds_count
inventory_http_inflight_requests
inventory_outbound_requests_total
inventory_business_operations_total
~~~

Đây là **tên giả định được định nghĩa cho bài**, không phải số liệu tự động xuất hiện khi deploy WAR lên Tomcat. Một framework Micrometer hoặc OpenTelemetry có thể dùng tên khác, như http_server_requests_seconds_* sau khi bật xuất histogram phù hợp, với nhãn như uri, method, status, outcome. Trước khi dùng PromQL mẫu, mapping chính xác theo exporter đang chạy là bước bắt buộc.

### 10.3. Ví dụ instrument bằng Micrometer

Giả sử ứng dụng đã có Micrometer registry, một đoạn Java đo duration của nghiệp vụ:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class OrderService {
    private final Timer orderTimer;

    public OrderService(MeterRegistry registry) {
        this.orderTimer = Timer.builder("inventory.order.process")
                .description("Thời gian xử lý đơn hàng")
                .tag("operation", "create")
                .register(registry);
    }

    public void createOrder() {
        orderTimer.record(() -> {
            // Gọi nghiệp vụ thật; ví dụ tối giản.
            process();
        });
    }

    private void process() {
        // ...
    }
}
~~~

Tên và labels sau khi xuất Prometheus phụ thuộc registry, convention và cấu hình histogram. Timer thường cung cấp count/sum; để tính p95/p99 bằng histogram_quantile trên Prometheus, **phải bật các buckets phù hợp** hoặc sử dụng native histogram với query tương ứng. Không lấy p95 trực tiếp từ một counter hoặc chỉ từ timer sum/count.

### 10.4. Chọn histogram buckets theo SLO

Với API mục tiêu dưới 500 ms, buckets có thể tập trung quanh 100, 250, 500, 750 ms và những vùng rộng hơn để thấy tail. Với upload lớn, cần một bucket scheme khác.

Ví dụ về ngưỡng giả định (đơn vị seconds):

~~~text
0.05, 0.1, 0.25, 0.5, 0.75, 1, 2, 5, +Inf
~~~

Histogram classic buckets là tích lũy, vì vậy bucket le="0.5" đếm mọi observation có duration <= 0.5 s. Buckets không phải raw event; không thể nội suy mọi percentile chính xác tuyệt đối. Quá nhiều buckets × labels làm tăng cardinality, nên thiết kế theo SLO và truy vấn thực tế.

### 10.5. Phân biệt server latency và client-facing latency

Ứng dụng có thể ghi duration chỉ từ lúc filter/handler bắt đầu đến khi response được tạo, không gồm thời gian chờ client upload vào Nginx hoặc download chậm. Proxy client-facing request time có thể lớn hơn. So sánh hai biểu đồ chỉ hợp lệ khi ghi rõ điểm đo và khả năng buffering/streaming.

Một request đã được proxy trả 504 có thể khiến application tiếp tục chạy và sau đó log business success. Dashboard phải hiển thị cả **lỗi phía client** và **kết quả xử lý backend** để phát hiện sự lệch pha này.

### 10.6. Application metrics không thay audit log

Counter inventory_business_operations_total{operation="order", outcome="success"} cho xu hướng số đơn thành công. Nó không nên gắn orderId/userId và không thể dùng làm bằng chứng giao dịch duy nhất. Audit/event store với tính bền vững phù hợp vẫn là nơi tra cứu chi tiết.

## 11. JDBC connection pool: tầng thường gây nhầm với Tomcat

Tomcat có thể cấu hình DataSource qua JNDI, nhưng pool được quản lý bởi DBCP 2, Tomcat JDBC Pool, HikariCP hoặc framework khác. Mỗi implementation có tên MBean và metric khác nhau.

### 11.1. Những tín hiệu cần nhìn

| Metric logic | Loại | Ý nghĩa |
|---|---|---|
| Active connections | Gauge | Kết nối đang được mượn từ pool |
| Idle connections | Gauge | Kết nối đang rảnh trong pool |
| Max pool size | Gauge/config | Giới hạn tương ứng |
| Pending acquisition | Gauge | Caller đang chờ mượn connection |
| Acquisition duration | Histogram/timer | Thời gian lấy connection |
| Acquisition timeouts | Counter | Số lần không lấy được connection đúng hạn |
| Connection lifetime/validation failures | Counter/timer | Tình trạng stale hoặc lỗi backend |
| Leak detector warnings | Logs/metrics nếu có | Connection giữ quá lâu hoặc leak nghi vấn |

**Active/max gần 100% và pending tăng** là dấu hiệu pool saturation. Tuy nhiên active cao không nhất thiết là connection leak: traffic hợp lệ, query chậm hoặc transaction dài cũng giữ connections.

### 11.2. Chọn nguồn đo theo pool

- DBCP 2: đọc đúng pool MBeans và attributes theo Tomcat config/factory.
- Tomcat JDBC Pool: các pool-related JMX attributes nếu bật.
- HikariCP: có Micrometer/MetricsTracker hoặc MBeans khi được cấu hình.

Không giả định metric hikaricp_connections_active tồn tại trong một app sử dụng Tomcat DBCP 2. Hãy kiểm tra factory class trong Resource/JNDI hoặc ứng dụng, số lượng pool và nơi pool được khởi tạo.

### 11.3. Aggregate nhiều node đúng cách

Giả sử 3 pods có max pool size là 20 mỗi pod. Tổng capacity 60 chỉ là giới hạn tối đa lý thuyết của 3 pools; database còn phải phục vụ các clients khác. Nếu một pod active=20/20 và hai pods còn lại active=2/20, biểu đồ tổng active/max=24/60=40% **che sự cố tại pod đầu tiên**.

Vì vậy nên có:

- Tổng số active và pending cho toàn service.
- **max utilization theo pod**.
- Bảng top pods có pool pending/acquire timeouts.
- Tổng capacity so với DB max_connections.

Không chỉ hiển thị trung bình cluster.

### 11.4. Thời gian mượn pool vs thời gian chạy SQL

Một request có thể chậm vì:

~~~text
HTTP request start
  -> 350 ms chờ DataSource.getConnection()
  -> 40 ms query SQL
  -> 10 ms map response
HTTP response
~~~

Trong ví dụ này, query SQL chỉ 40 ms nhưng request tốn 400 ms; nếu chỉ nhìn DB query latency, database tưởng như khỏe. Tracing và pool acquire timer cho biết 350 ms nằm ở pool wait. Nguyên nhân gốc có thể là concurrency, query khác giữ connection quá lâu, transaction leak hoặc max pool size thấp.

### 11.5. Không tăng pool size theo phản xạ

Nếu tăng maxTotal từ 20 lên 100 trên 10 nodes, DB có thể phải chịu tới 1.000 connections từ một dịch vụ. Điều này có thể tăng lock contention, memory và connection overhead, khiến hệ thống tệ hơn. Cần kiểm tra:

1. Request concurrency và workload.
2. Active/pending/acquire timeout theo từng pod.
3. DB active sessions, long transactions và lock waits.
4. DB max_connections, CPU và I/O.
5. Connection leak và transaction timeout.

Chỉ tăng pool size sau khi capacity plan cho thấy DB đủ khả năng và có test đo cải thiện thực sự.

## 12. PostgreSQL: database metrics không chỉ là số connections

PostgreSQL có các statistics views như pg_stat_database, pg_stat_activity, pg_stat_user_tables, pg_stat_bgwriter/pg_stat_io (tùy version), replication views và catalog phù hợp. postgres_exporter của cộng đồng Prometheus truy vấn những thống kê này bằng một database user có quyền phù hợp rồi xuất ra HTTP metrics.

### 12.1. Các nhóm cần giám sát

| Nhóm | Tín hiệu | Câu hỏi điều tra |
|---|---|---|
| Availability | DB reachable, scrape success | Exporter/Prometheus có lấy được thông tin? DB có sẵn sàng cho ứng dụng? |
| Connections | Số sessions, active, idle, idle in transaction | DB còn connection slots không? Có transaction treo không? |
| Throughput | Commits/rollbacks mỗi giây, rows read/modified | Tải thay đổi ra sao? |
| Transactions | Long-running transactions, lock waits | Có giao dịch giữ lock kéo dài không? |
| Locks/deadlocks | Lock conflicts, deadlock count | Query bị blocking hoặc deadlock không? |
| Disk/I/O | Read/write latency, cache hit, WAL, checkpoint | Tắc nghẽn storage hay quá nhiều writes? |
| Replication | Replica lag, WAL generation, slot retention | Read replica có bị chậm hoặc đầy disk không? |
| Database size | Bytes theo database/table/index | Có sắp hết dung lượng không? |

Không phải mọi metric đều được exporter bật mặc định và không phải mọi PostgreSQL version có cùng statistics views. Chọn các collector cần thiết, kiểm tra query cost và xác nhận tên metrics thực tế trước khi dựng Grafana panel.

### 12.2. Những metrics tiêu biểu của postgres_exporter

Ví dụ tên thường gặp (cần đối chiếu version):

~~~text
pg_up
pg_stat_database_numbackends
pg_stat_database_xact_commit
pg_stat_database_xact_rollback
pg_stat_database_blks_read
pg_stat_database_blks_hit
pg_stat_database_deadlocks
~~~

Trong đó numbackends thường là gauge tại thời điểm scrape; xact_commit, xact_rollback, deadlocks và block reads/hits được dùng như counters tùy exporter. Các labels như datname cho phép lọc đúng database. Không tính rate() cho gauge numbackends; dùng giá trị hiện tại để biết số sessions.

### 12.3. Connection pool và DB connections có thể lệch nhau

Một app có 20 active JDBC pool connections, nhưng PostgreSQL hiển thị nhiều hơn vì:

- Các instance khác cùng kết nối.
- Pool idle connections vẫn được DB giữ làm sessions.
- Job batch, migration tool hoặc admin sessions.
- Các DataSource khác trong cùng WAR.
- Replica, connection proxy hoặc PgBouncer nằm giữa app và DB.

Ngược lại, nếu app dùng PgBouncer transaction pooling, nhiều client-side connections có thể được multiplex thành ít PostgreSQL backend sessions hơn. Cần ghi topology thật trên dashboard, tránh so sánh hai số từ hai tầng như thể chúng phải bằng nhau.

### 12.4. DB query latency cần nguồn phù hợp

pg_stat_database counters không tự cung cấp duration của từng SQL query. Muốn biết query nào chậm, có thể sử dụng:

- Instrumentation JDBC ở ứng dụng.
- Distributed traces gắn SQL operation đã được làm sạch dữ liệu nhạy cảm.
- pg_stat_statements hoặc các tính năng monitoring do DBA quản lý.
- Database logs cho slow queries với retention/permissions phù hợp.

Không gắn nguyên SQL statement hoặc parameter values làm Prometheus labels. Nếu dùng pg_stat_statements, truy vấn thống kê theo fingerprint/queryid cần được DBA cấu hình và bảo vệ. Không bật log toàn bộ SQL cùng bind parameters trong production nếu không có phê duyệt bảo mật.

### 12.5. Database exporter không được dùng superuser mặc định

DB monitoring thường cần đọc các statistics views; nên tạo database user chuyên cho exporter, cấp quyền cần thiết theo version, ví dụ thông qua role quan sát được hỗ trợ như pg_monitor nếu chính sách cho phép. Không cấp superuser chỉ để dashboard có đủ chart.

Database credentials phải nằm trong secret store hoặc mechanism tương đương, không đưa password vào command line, source hoặc Grafana text panel. Giới hạn network giữa exporter và DB, cùng network giữa Prometheus và exporter.

### 12.6. Không dùng exporter query gây quá tải chính database

Một exporter scrape quá thường xuyên, quét toàn bộ table catalog hoặc dùng custom query nặng có thể làm tăng tải DB. Cần xem scrape_duration, scrape_timeout, số lần query fail, quyền truy cập, kích thước kết quả và cardinality labels. Một dashboard giúp quan sát DB không nên trở thành nguyên nhân DB chậm.

## 13. Kết nối pipeline Prometheus: ví dụ cấu hình staging

Ví dụ giả định có bốn endpoints metrics:

~~~text
10.0.10.10:9113  -> nginx exporter
10.0.10.21:9404  -> Tomcat A JMX exporter
10.0.10.22:9404  -> Tomcat B JMX exporter
10.0.10.21:9101  -> Inventory A application metrics
10.0.10.22:9101  -> Inventory B application metrics
10.0.20.10:9187  -> PostgreSQL exporter
~~~

Địa chỉ, port, exporter và việc đặt hai listeners metrics riêng chỉ để minh họa. Trong ứng dụng thực, app metrics có thể nằm trong cùng port hoặc path khác, cần auth/network policy thích hợp; không dùng các ví dụ IP như địa chỉ sản xuất.

### 13.1. Scrape config minh họa

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: inventory-proxy
    static_configs:
      - targets: ["10.0.10.10:9113"]
        labels:
          service: inventory
          environment: staging
          layer: proxy

  - job_name: inventory-tomcat-jmx
    static_configs:
      - targets: ["10.0.10.21:9404", "10.0.10.22:9404"]
        labels:
          service: inventory
          environment: staging
          layer: tomcat

  - job_name: inventory-application
    metrics_path: /metrics
    static_configs:
      - targets: ["10.0.10.21:9101", "10.0.10.22:9101"]
        labels:
          service: inventory
          environment: staging
          layer: application

  - job_name: inventory-postgres
    static_configs:
      - targets: ["10.0.20.10:9187"]
        labels:
          service: inventory
          environment: staging
          layer: database
~~~

Đây chỉ là khung của scrape_configs: không có production service discovery, HTTPS/auth, RBAC, relabeling, high availability, storage retention hay alert rules. Endpoint metrics không được public. Mỗi job nên có nhãn **job** và **instance** tự nhiên của Prometheus, nhưng label service/environment giúp lọc nhiều tầng đồng nhất.

### 13.2. Xác minh target trước khi mở Grafana

Sau khi cấu hình collector, người vận hành cần kiểm tra:

1. Các targets được scrape và metric up theo từng job/instance.
2. Nginx exporter có nginx_up phù hợp và nginx_http_requests_total thực sự tăng theo traffic.
3. JMX exporter trả những thuộc tính Catalina cần thiết, không chỉ JVM-only metrics.
4. Application exporter có request histogram buckets và labels phù hợp.
5. postgres_exporter có dữ liệu database thực, không chỉ process Go metrics.
6. Scrape duration nhỏ hơn scrape timeout có khoảng dự phòng.
7. Số series/label cardinality và retention nằm trong budget quan sát.

Không trộn staging và production vào cùng panel tổng mà thiếu nhãn environment. Một endpoint của staging ghi nhãn production sẽ làm sai cả tỷ lệ lỗi và cảnh báo.

### 13.3. Tên metric mẫu và tính di động

Các truy vấn phần sau giả định một ứng dụng tự xuất những metrics:

~~~text
inventory_http_requests_total
inventory_http_request_duration_seconds_bucket
inventory_db_pool_active_connections
inventory_db_pool_max_connections
inventory_db_pool_pending_connections
inventory_db_pool_acquire_timeout_total
inventory_db_query_duration_seconds_bucket
~~~

Chúng là **contract minh họa phải được implement hoặc ánh xạ**; không thuộc bộ metric Tomcat 10.1 mặc định. Trong deployment dùng Micrometer/HikariCP có thể thấy http_server_requests_seconds_* và hikaricp_connections_*; với DBCP2/JMX exporter lại có tên do JMX rules tạo. Dashboard production phải được gắn vào tên đúng của dữ liệu đang thu, không chỉ paste query rồi chờ biểu đồ hiện ra.

## 14. Bố cục dashboard nhiều tầng

Một service overview nên ưu tiên tín hiệu theo thứ tự:

~~~text
╔══════════════════════════════════════════════════════════════╗
║ SERVICE INVENTORY       environment  cluster  version  node  ║
╠══════════════════════════════════════════════════════════════╣
║ SLO availability   Error budget burn   Traffic RPS   p95/p99 ║
╠══════════════════════════════════════════════════════════════╣
║ PROXY / LB: edge 5xx, 413/429, upstream 502/504, connect,    ║
║ active connections, healthy backends                         ║
╠══════════════════════════════════════════════════════════════╣
║ TOMCAT / JVM: request rate, busy threads, active connections,║
║ heap/GC, restarts, pod CPU throttling                        ║
╠══════════════════════════════════════════════════════════════╣
║ APPLICATION: route RPS, errors, p95/p99, in-flight, retries   ║
╠══════════════════════════════════════════════════════════════╣
║ JDBC / DATABASE: pool active/pending, acquire latency,       ║
║ DB sessions, locks, query latency, disk and replication       ║
╠══════════════════════════════════════════════════════════════╣
║ Deploy markers | Relevant alerts | Links to logs/traces      ║
╚══════════════════════════════════════════════════════════════╝
~~~

Sơ đồ là **layout định hướng**, không có nghĩa tất cả panel phải nằm trong một màn hình không cuộn. Khi số liệu dày, nhóm từng hàng với drill-down chi tiết. Chọn Grafana time range mặc định theo use case (ví dụ 1 giờ cho incident, 24 giờ cho xu hướng, 28 ngày cho SLO) và sử dụng cùng time range cho các panel đang so sánh.

### 14.1. Hàng “customer impact”

Ưu tiên hiển thị:

- Availability SLI hiện tại và so với SLO.
- Requests/second.
- 5xx error rate và số lỗi tuyệt đối.
- p50/p95/p99 latency theo route chính.
- Error budget còn lại hoặc burn rate với ngữ nghĩa rõ.
- Traffic split theo version khi đang canary.

Không chỉ hiển thị “green” khi metric không có dữ liệu. Panel **No data** phải được phân biệt với trạng thái bình thường.

### 14.2. Hàng proxy

Vẽ client-facing statuses riêng với upstream statuses; thêm Nginx active/reading/writing/waiting connections nếu có. Thêm backend healthy targets và upstream latency nếu integration cung cấp. Với Nginx OSS stub_status đơn lẻ, không có per-route 5xx nên phải bổ sung log-based metrics hoặc ingress telemetry thực.

### 14.3. Hàng Tomcat và JVM

Theo Connector, node và version:

- Busy vs max threads trên pool thực sự dùng.
- Request rate và errors từ GlobalRequestProcessor với đơn vị đã quy đổi.
- Active connections, memory/heap và GC pause.
- Restart/uptime và resource limits.

Khi một node bão hòa còn cluster average vẫn thấp, panel **max per-node utilization** hoặc top-N giúp thấy lệch phân tải.

### 14.4. Hàng application

Chia theo route/operation có SLO:

- Latency distribution qua histogram.
- Request concurrency và errors.
- Outbound dependency calls và retries.
- Business operations success/failure.

Không đặt route labels chứa ID riêng lẻ, không hiển thị raw SQL/text exception có PII trong biểu đồ.

### 14.5. Hàng database

Đặt pool metrics của ứng dụng ở bên trái, database metrics ở bên phải cùng time axis. Ví dụ pool pending tăng, DB lock waits tăng sau cùng một deploy sẽ giúp chọn hướng điều tra nhanh hơn. Nếu chỉ thấy database sessions cao nhưng pool idle cũng cao, đó có thể chỉ là connection reuse.

### 14.6. Drill-down và owner

Mỗi panel nên có:

- Đơn vị và định nghĩa metric.
- Data source và thời gian làm mới.
- Owner/team và dashboard/runbook link.
- Link tới logs/traces với time range, service, node và route phù hợp.
- Annotation của deploy/config change, failover và incident.

Tránh “dashboard nghĩa địa”: hàng trăm panels không ai sở hữu, metric đã bị đổi tên, query trả No data và không có runbook.

## 15. PromQL: tính RPS, lỗi, p95, saturation và DB signals

Phần này dùng metrics **minh họa do Inventory app tự xuất** như đã định nghĩa ở mục 13.3. Các tên thuộc JMX/DB/NGINX chỉ dùng khi exporter thực sự có metrics tương ứng. Trong production, mọi query phải được đối chiếu nhãn, kiểu dữ liệu và đơn vị bằng chính endpoint /metrics.

### 15.1. RPS theo route

~~~promql
sum by (route) (
  rate(inventory_http_requests_total{environment="production"}[5m])
)
~~~

rate() chuyển counter tích lũy thành tốc độ trên giây trung bình trong cửa sổ, có xử lý counter reset khi target restart. Chọn cửa sổ theo scrape interval, biến động workload và mục đích quan sát. Một dashboard 5m mượt hơn 1m nhưng có thể che spike rất ngắn.

Muốn tổng RPS của dịch vụ:

~~~promql
sum(rate(inventory_http_requests_total{environment="production"}[5m]))
~~~

Không cộng RPS từ cả proxy và application để tính “tổng RPS khách hàng” vì cùng request có thể được đếm ở cả hai tầng.

### 15.2. Server error ratio

~~~promql
sum(
  rate(inventory_http_requests_total{
    environment="production", status=~"5.."
  }[5m])
)
/
clamp_min(
  sum(rate(inventory_http_requests_total{
    environment="production"
  }[5m])),
  1e-9
)
~~~

Kết quả là tỷ lệ 0–1; nếu Grafana dùng unit Percent (0.0–1.0), màn hình sẽ hiển thị 0–100%. **clamp_min chỉ tránh chia 0 về mặt số học**, không biến kết quả ít request thành thống kê đáng tin. Khi alert, cần thêm điều kiện tối thiểu về số request và có quy tắc xử lý No data.

Nếu SLI muốn đo *client-facing error ratio*, nên dùng metrics ở edge/proxy có status và tập request đủ điều kiện, **không** tự động lấy app 5xx làm đại diện cho các request bị edge trả 502/504.

### 15.3. p95 latency theo route bằng classic histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(inventory_http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

Điều kiện:

- Metric thực sự có các cumulative histogram buckets với label le.
- Đơn vị là seconds và buckets bao phủ vùng SLO.
- Các instances dùng cùng bucket boundaries nếu muốn aggregate.
- Labels được group theo đúng phạm vi người xem.
- Mỗi route có đủ request trong khoảng quan sát để percentile ổn định.

histogram_quantile tính **ước lượng p95 từ bucket data**, không phải percentile chính xác từ mọi request gốc. Với Prometheus native histograms, cú pháp và aggregation khác; phải dùng tài liệu đúng loại histogram đã triển khai.

### 15.4. Mean latency không phải p95

~~~promql
sum(rate(inventory_http_request_duration_seconds_sum[5m]))
/
clamp_min(
  sum(rate(inventory_http_request_duration_seconds_count[5m])),
  1e-9
)
~~~

Biểu thức trả **mean duration**, không phải p95/p99. Một vài request chậm có thể bị che trong mean. Dùng mean để bổ sung, không dùng thay cho tail latency SLI.

### 15.5. Phần trăm pool utilization theo node

~~~promql
100 *
max by (instance) (
  inventory_db_pool_active_connections{environment="production"}
  /
  inventory_db_pool_max_connections{environment="production"}
)
~~~

Truy vấn giả định hai gauge có **cùng bộ label** tại từng time series, bao gồm pool/instance. Nếu nhãn khác, phải dùng vector matching phù hợp (on/ignoring/group_left) sau khi kiểm tra dữ liệu và cardinality. Không dùng phép chia giữa hai metric của hai pools khác nhau rồi kết luận utilization.

Để thấy số caller đang đợi:

~~~promql
sum by (instance) (
  inventory_db_pool_pending_connections{environment="production"}
)
~~~

Pool active gần max nhưng pending=0 có thể phản ánh tải cao nhưng chưa nghẽn. Pool pending và acquisition timeouts tăng cùng p95 latency là dấu hiệu nghiêm trọng hơn.

### 15.6. Query acquisition timeout của pool

~~~promql
sum by (instance) (
  rate(inventory_db_pool_acquire_timeout_total{
    environment="production"
  }[5m])
)
~~~

Đây là **metric tự instrument hoặc mapping từ pool**, không phải thuộc tính mặc định của mọi JDBC pool. Counter phải tăng khi application thực sự bị lỗi acquire, không đếm mọi SQL timeout dưới cùng một label.

### 15.7. PostgreSQL sessions

Nếu postgres_exporter hiện có metric pg_stat_database_numbackends và label datname:

~~~promql
sum by (datname) (
  pg_stat_database_numbackends{datname="inventory"}
)
~~~

Metric này là gauge số backend sessions theo database tại thời điểm scrape, **không** phải số truy vấn đồng thời đang chạy. Nếu nhiều exporters cùng thu một PostgreSQL instance, sum có thể đếm đôi; trước hết xác định danh tính instance/primary/replica rồi mới aggregate.

### 15.8. PostgreSQL transaction throughput

~~~promql
sum by (datname) (
  rate(pg_stat_database_xact_commit{datname="inventory"}[5m])
)
~~~

Với bản exporter có metric counter phù hợp, biểu thức cho tốc độ commit transactions/giây. Không lấy con số này làm HTTP RPS: một request có thể mở nhiều transactions hoặc không transaction nào, trong khi jobs/admin clients tạo transaction riêng.

### 15.9. NGINX OSS active connections và RPS

~~~promql
sum(nginx_connections_active{service="inventory"})
~~~

~~~promql
sum(rate(nginx_http_requests_total{service="inventory"}[5m]))
~~~

Với nhiều NGINX exporter, cần xác nhận mỗi target chỉ đại diện một NGINX instance để không đếm trùng. nginx_http_requests_total thường không có status/route labels trong NGINX OSS stub_status; không cố thêm status=~"5.." vào metric này rồi kết luận không có lỗi.

### 15.10. Scrape success và application health

~~~promql
up{job="inventory-tomcat-jmx"} == 0
~~~

Kết quả chỉ chỉ ra những targets **đã biết** đang scrape lỗi. Nếu cả job bị xóa khỏi discovery, query có thể trả No data; cần alert thiếu series riêng và monitoring cấu hình discovery. Đồng thời, scrape success không thay thế HTTP readiness, dependency health hoặc SLI availability.

## 16. Recording rules và cách giảm chi phí dashboard

Một service overview có nhiều người xem thường tạo cùng những query phức tạp trên rất nhiều raw time series. Recording rules giúp tính trước những series tổng hợp có ngữ nghĩa ổn định.

Ví dụ:

~~~yaml
groups:
  - name: inventory-observability
    interval: 30s
    rules:
      - record: inventory:http_requests:rate5m
        expr: |
          sum by (environment, route) (
            rate(inventory_http_requests_total[5m])
          )

      - record: inventory:http_server_errors:rate5m
        expr: |
          sum by (environment) (
            rate(inventory_http_requests_total{status=~"5.."}[5m])
          )
~~~

Đây là recording rules cho **metrics demo đã instrument**. Cần validate bằng promtool (hoặc kiểm tra tương đương trong hệ quản trị Prometheus), nạp rules theo quy trình và xác nhận metric mới xuất hiện. Cấu hình không tự bật ở Grafana nếu chưa được Prometheus tải.

### 16.1. Chọn aggregation level

Nếu tổng hợp quá sớm thành một series cho cả cluster, sẽ mất khả năng drill-down theo route/version/node. Nếu giữ mọi label ở recording rules, chi phí lưu trữ và tính toán vẫn cao. Thiết kế một tập nhỏ:

- Global/service SLI cho alert và overview.
- Per-route error/latency cho ứng dụng.
- Per-node capacity/saturation cho platform.
- Per-dependency/pool cho troubleshooting.

Đồng thời giữ raw data với retention phù hợp để điều tra khi cần.

### 16.2. Counter reset và aggregation order

Với counters, thông thường phải thực hiện:

~~~promql
sum(rate(inventory_http_requests_total[5m]))
~~~

Không tính rate của một tổng các counters có nhiều instances trước:

~~~promql
rate((sum(inventory_http_requests_total))[5m:])
~~~

Trong mô hình nhiều targets, khi một instance restart, total counter sum có thể thay đổi theo cách làm méo phép tính reset nếu tổng hợp quá sớm. **Tính rate per series trước rồi mới sum** để Prometheus nhận biết counter resets.

### 16.3. Không dùng labels đã làm mất ý nghĩa

Ví dụ một recording rule đã aggregate bỏ nhãn instance không thể dùng để tìm instance nào gây lỗi. Một dashboard per-node phải dùng raw metric hoặc rule vẫn giữ instance. Không “tự động” dựng p99 của cả cụm bằng cách lấy average của p99 từ từng node; percentile toàn cụm cần phân phối/buckets đã aggregate đúng cách.

## 17. Alerts: ưu tiên tác động và tránh cảnh báo giả

Một dashboard đẹp chưa đủ nếu operator chỉ biết có incident sau khi khách hàng khiếu nại. Alerts nên chia hai nhóm:

1. **Page:** user impact hoặc SLO burn rate vượt ngưỡng đáng kể.
2. **Warning/Ticket:** resource saturation, capacity trend, noisy error không gây tác động rõ hoặc exporter health.

### 17.1. Ví dụ HTTP 5xx ratio có volume guard

~~~yaml
groups:
  - name: inventory-service-alerts
    rules:
      - alert: InventoryHighServerErrorRatio
        expr: |
          (
            sum(increase(inventory_http_requests_total{
              environment="production", status=~"5.."
            }[10m]))
            /
            clamp_min(
              sum(increase(inventory_http_requests_total{
                environment="production"
              }[10m])),
              1
            )
          ) > 0.02
          and
          sum(increase(inventory_http_requests_total{
            environment="production"
          }[10m])) > 100
        for: 10m
        labels:
          severity: warning
          team: inventory
        annotations:
          summary: "Inventory có tỷ lệ server 5xx cao"
          description: "Kiểm tra impact, deploy, proxy và dependency."
~~~

Ngưỡng 2%, volume trên 100 requests/10m và for 10m **chỉ là ví dụ kỹ thuật**; chúng không phải policy cảnh báo chuẩn. Với SLO 99,9% và traffic lớn, nên thiết kế burn-rate multi-window thay vì dùng duy nhất một ngưỡng 5xx ngẫu nhiên.

### 17.2. Multi-window burn-rate

Một thiết kế SLO alert thường kết hợp:

- Cửa sổ ngắn để phát hiện spike nhanh.
- Cửa sổ dài để tránh page bởi vài request ngẫu nhiên.
- Ngưỡng burn rate gắn với error budget và SLO period.
- Điều kiện đủ dữ liệu và hành vi No data.

Ví dụ với SLO 99,9%, allowed error ratio là 0,001. Nếu thấy error ratio 0,0144, burn rate là 14,4. Đây là phép tính, **không** khẳng định nên page bằng chính ngưỡng đó với mọi dịch vụ: phải chọn cặp cửa sổ và burn thresholds theo error-budget policy.

### 17.3. Saturation alerts có context

Pool active/max trên 90% trong 2 phút chưa chắc cần page. Có thể thêm điều kiện pending connections tăng hoặc acquire timeout:

~~~text
POOL WARNING khi:
  utilization cao kéo dài
  VÀ pending borrowers > 0 / acquire latency tăng

POOL PAGE khi:
  request SLI đã vi phạm
  VÀ pool acquire timeouts tăng hoặc latency bị ảnh hưởng
~~~

Các ngưỡng và thời lượng phải được đo trên workload thực tế. Tránh alert ngay trên mọi JVM GC pause nhỏ, thread count spike hoặc DB lock tồn tại rất ngắn.

### 17.4. Scrape failure khác application down

Nếu up{job="inventory-application"}=0, có thể:

- App JVM chết.
- Metrics endpoint bị firewall hoặc auth chặn.
- Collector mất network.
- Exporter bị crash nhưng app vẫn phục vụ.

Một alert như “metrics target down” nên dẫn tới runbook kiểm tra thêm readiness và client-facing SLI. **No data không được tô xanh**. Nếu metric không còn tồn tại do config/label drift, hãy có điều kiện phát hiện missing targets, dashboard panel hiển thị tình trạng dữ liệu và theo dõi scrape coverage.

### 17.5. Alertmanager routing và noise

Alert phải có owner/team, severity, environment, runbook và dashboard link. Thiết lập grouping, inhibition, silences có lý do và thời gian hết hạn. Khi một DB incident làm hàng chục API alert, tránh page trùng lặp nhiều đội nếu đã xác định root cause; nhưng cũng không suppress toàn bộ impact alerts đến mức bỏ sót vấn đề thứ hai.

## 18. Điều tra đa tầng: đọc các chỉ số cùng một timeline

Sức mạnh của dashboard không nằm ở số lượng panel mà ở khả năng lần theo một **chuỗi nguyên nhân có thể kiểm chứng**. Ba ví dụ dưới đây là dữ liệu giả định để học phương pháp; không xem chúng như quy luật tất yếu.

### 18.1. Case A — 504 tăng, Tomcat CPU vẫn thấp

Giả định một cụm Inventory có các tín hiệu trong khoảng 10:00–10:10:

| Mốc | Nginx/LB | Tomcat/App | JDBC/DB |
|---|---|---|---|
| 10:00 | 5xx dưới 0,2%; p95 200 ms | Busy threads 30/200 | Pool active 6/20, pending 0 |
| 10:03 | p95 3 s; 504 tăng | Busy threads 160/200 | Pool active 20/20, pending 12 |
| 10:05 | 504 8% | CPU 25%, app acquire timeouts tăng | DB nhiều sessions chờ lock |
| 10:08 | Vẫn 504 sau khi tăng proxy read timeout | Busy threads vẫn cao | Lock wait và long transaction chưa giảm |

**Suy luận có cơ sở:** Vì pool active/max và pending tăng, có thể nhiều request bị giữ khi chờ connection. Vì DB lock waits đồng thời tăng, cần kiểm tra giao dịch lâu/lock contention; CPU thấp không loại trừ nút thắt này. Tăng proxy_read_timeout không giải quyết lock.

**Bằng chứng kế tiếp cần lấy:** trace chứa span acquire JDBC và query, DB lock graph, transaction start time, SQL fingerprint, tình trạng pool leak và một deploy/config change gần 10:03.

**Hành động có thể cân nhắc:** chặn workload gây lock, rollback query/release nếu xác minh liên quan, xử lý transaction đang giữ lock theo runbook DBA, giảm retry amplification. Không tự động kill mọi DB session hoặc tăng pool size trước khi hiểu tác động tới tính toàn vẹn giao dịch.

### 18.2. Case B — 502 tăng nhưng không có HTTP 500 trong ứng dụng

Một nhóm request nhận 502 từ Nginx, trong khi application 5xx counter gần như không đổi. Cần kiểm tra:

1. Nginx error log: connection refused, upstream reset, invalid header hoặc timeout khi connect?
2. Healthy backend targets: LB có đưa request tới node chưa readiness hay vừa shutdown không?
3. Tomcat process uptime và restarts: có OOM kill, crash, rolling deploy không?
4. Tomcat connections/threads: có accept backlog, quá maxConnections hoặc socket errors không?
5. TLS/chặng upstream: nếu proxy gọi HTTPS backend, certificate/SNI/trust có lỗi không?

Số 502 từ proxy **không có nghĩa Servlet đã trả status 502**. Một connection refused có thể xảy ra trước khi request vào Tomcat, nên app không có log là điều hợp lý.

### 18.3. Case C — 413 tăng, Tomcat vẫn khỏe

Một release frontend tăng kích thước file upload hợp lệ từ 10 MiB lên 20 MiB, nhưng Nginx client_max_body_size vẫn là 10 MiB.

Dashboard có thể thấy:

- Edge/proxy 413 tăng mạnh.
- Application upload request counter không tăng tương ứng.
- Tomcat busy threads, JVM heap và DB metrics gần như bình thường.

Lỗi xuất hiện **trước ứng dụng**. Biện pháp phù hợp là kiểm tra hợp đồng upload, giới hạn WAF/LB/proxy, MultipartConfig trong Servlet và temp capacity; không tăng Tomcat maxPostSize một cách máy móc vì nó không phải giới hạn chung cho mọi body.

### 18.4. Case D — p99 tăng chỉ ở một node

Cluster-wide CPU trung bình 40%, pool utilization trung bình 35%, nhưng latency p99 tăng. Phân chia theo node cho thấy Tomcat A bị GC pause dài hoặc pool A pending tăng; Tomcat B vẫn khỏe.

Nếu chỉ có biểu đồ trung bình cluster, sự cố có thể bị che. Xem thêm:

- Traffic split và backend balancing policy.
- Deployment version của node A so với B.
- Heap/GC, CPU throttling, native memory của node A.
- JDBC pool A so với B và DB server affinity.
- Retry/connection reuse ở upstream.

Không vội tăng tài nguyên toàn cụm khi nguyên nhân chỉ là một pod bị limit/throttle hoặc cấu hình drift.

### 18.5. Case E — database xanh nhưng khách hàng vẫn chậm

Nếu DB query latency bình thường, JDBC pool pending=0, nhưng proxy upstream response p95 và application CPU đều tăng, nguyên nhân có thể ở serialization, JSON validation, CPU-heavy crypto, thread contention, external API khác hoặc GC. Dashboard nên bao gồm outbound dependency timings và JVM profiling signals để không mặc định mọi request chậm đều do DB.

### 18.6. Ma trận “nếu X tăng, nhìn Y”

| Quan sát đầu tiên | Tín hiệu kiểm tra tiếp | Tránh kết luận quá sớm |
|---|---|---|
| Edge RPS giảm | Upstream health, DNS, error rate, clients | “Ít traffic hơn nên hệ thống khỏe” |
| Proxy 502 tăng | Backend connect/reset, readiness, Tomcat restarts | “Ứng dụng đã trả 502” |
| Proxy 504 tăng | App duration, pool pending, SQL locks, retry budget | “Chỉ cần tăng timeout” |
| App p99 tăng | Route/instance, thread busy, GC, dependencies | “CPU thấp nên không quá tải” |
| Tomcat busyThreads cao | Queue, active requests, DB wait | “Thread count cao là lỗi JVM” |
| Pool pending tăng | DB query latency, transactions/locks, leaked connections | “Nâng pool size chắc chắn tốt” |
| DB sessions tăng | Pool idle/active, other consumers, PgBouncer | “Một session tương đương một query đang chạy” |
| GC pause tăng | Heap after-GC, allocation rate, container limits | “Phải tăng -Xmx ngay” |
| 413 tăng | Body size limits ở edge/proxy/framework | “Tomcat maxPostSize quá nhỏ” |
| Số metrics giảm | Scrape failures, relabeling, target discovery | “Hệ thống hết lỗi” |

## 19. Logs, traces và deployment annotations

Metrics giúp phát hiện bất thường nhưng không chứng minh root cause của từng request. Dashboard đa tầng cần có đường truy cập sang nguồn log và trace ở cùng service, môi trường, node, route và khoảng thời gian.

### 19.1. Một trace kết nối request từ proxy tới DB

Ví dụ luồng:

~~~text
Trace ID: abc123 (minh họa)
  HTTP GET /api/orders/{id}              900 ms
    AuthFilter                             12 ms
    InventoryService.getOrder             850 ms
      DataSource.acquire                  700 ms
      JDBC SELECT                         110 ms
    JSON serialize                         20 ms
~~~

Trace cho thấy 700 ms nằm ở pool acquire chứ không phải SQL query. Khi nhìn cùng lúc pool pending và DB metrics, operator có cơ sở xác định bước tiếp theo. Tracing không nên ghi bind parameters hoặc PII vào span attributes. IDs được dùng để tra log/traces, không dùng làm Prometheus labels.

### 19.2. Correlation ID giữa proxy và Tomcat

Proxy hoặc API gateway ở biên tin cậy có thể tạo request ID và chuyển vào HTTP header:

~~~nginx
location / {
    proxy_set_header X-Request-ID $request_id;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://inventory_upstream;
}
~~~

Ứng dụng Java đưa ID vào logging context (MDC tương ứng framework), rồi xóa ở cuối request để tránh rò giữa các thread tái sử dụng. Với Servlet async/virtual threads, cần chủ động truyền context sang công việc async. Không coi một ID do client tự gửi là đáng tin cậy nếu proxy chưa kiểm tra/ghi đè.

### 19.3. Gắn deploy marker

Giả sử error rate tăng ngay sau khi image inventory:2.4.0 được rollout. Một annotation tại 10:03 gồm:

~~~text
time=10:03
event=deployment
service=inventory
environment=production
version=2.4.0
revision=<immutable artifact digest>
change_ticket=<approved change reference>
~~~

Các trường <...> là placeholder, không phải yêu cầu đưa dữ liệu thật vào tài liệu. Dashboard cần vẽ marker theo thời điểm triển khai và cho phép so sánh trước/sau release, đồng thời phân biệt rollback, config change, certificate rotation và autoscaling.

Một tương quan thời gian không tự chứng minh quan hệ nhân quả. Cần kiểm tra canary vs control, route affected, traces và metrics dependency trước khi kết luận release là root cause.

### 19.4. Tôn trọng trust boundary và sampling

Distributed traces có thể bị sampling ở một hoặc nhiều tầng. Khi chỉ có 10% traces, không được coi số traces 5xx là tổng số request lỗi. Dùng metrics counters cho tỷ lệ lỗi, tracing để điều tra mẫu. Nếu ứng dụng hỗ trợ tail sampling cho các traces có lỗi, thiết kế phải tính chi phí và dữ liệu nhạy cảm.

### 19.5. Cách dùng logs trong incident

Từ một điểm p99 spike trên Grafana:

1. Giữ nguyên time range và filter environment/service/route.
2. Xem ứng dụng và proxy có chung request ID không.
3. Mở application log theo request ID, tìm exception/timeout cụ thể.
4. Mở trace nếu có để xem span đang chờ ở đâu.
5. Đối chiếu JMX, JDBC pool và database metrics đúng thời điểm.
6. Ghi hypothesis, bằng chứng và hành động trong incident timeline.

Không bật FINEST toàn Tomcat hoặc log raw request body chỉ để lấy thêm thông tin nếu không có kế hoạch chi phí, bảo mật và hoàn nguyên.

## 20. Kiểm chứng dashboard bằng thí nghiệm có kiểm soát

Một dashboard chỉ thật sự đáng tin khi đã thử được cả đường đi **metrics producer → exporter → collector → query → panel → alert**, không chỉ import một JSON dashboard có sẵn.

### 20.1. Ma trận thử trên staging

| Kịch bản | Tín hiệu dự kiến | Điều cần đối chiếu |
|---|---|---|
| Gọi 100 request hợp lệ | App RPS tăng, latency histogram có samples | Rate gần volume thực, labels đúng route |
| Gọi endpoint trả 500 có kiểm soát | App 5xx tăng, có alert sau cửa sổ phù hợp | Phân biệt app 500 và proxy-generated 502 |
| Proxy chặn file vượt body limit | Edge 413 tăng, app không nhận request | Không quy 413 thành lỗi DB |
| Tạm làm một backend không ready | Healthy target giảm, proxy errors có thể tăng | Readiness, draining, upstream route |
| Tạo một truy vấn DB chậm hợp lệ trên test DB | App latency và SQL timing tăng | DB query vs pool acquire |
| Pool maxTotal nhỏ, tải có giới hạn | Pool active/max tăng, pending/acquire timeout | Không làm quá tải DB thật |
| Restart một Tomcat node | up thay đổi, counter reset được rate xử lý | Không tạo spike giả do reset |
| Restart một exporter | up có thể gián đoạn, app vẫn khỏe | Không nhầm metrics outage với service outage |
| Thay version canary | Deploy marker và version filter đổi | Panel không trộn version không mong muốn |
| Ngắt collector ingest tạm trên staging | No data hoặc ingestion lag | No data không hiện màu success |

Mọi test lỗi cần thực hiện trên môi trường và dữ liệu được cấp phép; không tạo deadlock, full disk, OOM hoặc connection storm trong production để “chứng minh dashboard hoạt động”.

### 20.2. Kiểm tra con số ở nguồn

Ví dụ nếu công cụ test gửi 600 request/1 phút trong điều kiện không retry, RPS đo ở ứng dụng có thể gần 10 req/s sau khi có đủ sample và window ổn định. Nhưng nếu metric không tăng:

- Endpoint có thực sự được instrument không?
- Metric có chỉ tăng khi response hoàn tất không?
- Route labels có khác tên giả định không?
- Có request bị chặn ở proxy trước ứng dụng không?
- Collector có target up=1 và metric nằm trong /metrics không?
- Dashboard đang lọc đúng environment/cluster/version không?

Nếu proxy RPS 12/s và app RPS 10/s, đừng vội kết luận “mất 2 requests/s” nếu proxy còn đếm health check, static requests hoặc có traffic từ service khác. Trước khi so sánh, phải thống nhất **cùng tập request và cùng khoảng thời gian**.

### 20.3. Test alert đến người nhận

Một expression trả true trong Prometheus chưa đủ. Cần kiểm tra cả:

1. Rule expression đúng và được load.
2. Rule evaluation interval, for duration, trạng thái Pending/Firing.
3. Alertmanager routing, grouping, inhibit, silence.
4. Kênh nhận (on-call/ticket) và người trực thực sự nhận.
5. Runbook/dashboard link mở đúng môi trường và thời gian.
6. Alert tự resolve khi tình trạng phục hồi.

Không gửi một loạt paging alerts vào production để kiểm thử khi chưa có bảo trì/điều phối. Dùng staging hoặc một alert test được đánh dấu rõ và giới hạn routing.

### 20.4. Kiểm tra pipeline khi thiếu metrics

Nếu JMX exporter đưa metrics đều nhưng Grafana mất dữ liệu:

~~~text
JMX MBean exists?
    -> JMX exporter rule matches?
    -> /metrics returns expected series?
    -> Prometheus target UP?
    -> Scrape contains series?
    -> Recording rule evaluation?
    -> Grafana datasource, time range, variables?
~~~

Một thời điểm No data có thể do filter label sai, quyền datasource, scrape failure hoặc exporter không còn hỗ trợ metric; **không** phải lúc nào Tomcat cũng gặp lỗi.

## 21. Bảo mật, quyền vận hành và chi phí quan sát

Metrics thường không chứa password, nhưng vẫn có thể tiết lộ trạng thái nội bộ: hostname, runtime version, schema/database name, đường dẫn endpoint, số sessions và dung lượng bộ nhớ. Traces/logs còn có nguy cơ cao hơn do dữ liệu đầu vào, exception và query parameters.

### 21.1. Tách monitoring plane khỏi data plane

Một kiến trúc an toàn thường:

- Không publish các cổng exporter/JMX/Prometheus trực tiếp ra Internet.
- Chỉ cho collector được phép truy cập endpoints metrics.
- Sử dụng TLS/authentication phù hợp khi traffic vượt trust boundary.
- Dùng Grafana RBAC, datasource permissions và audit logs.
- Tách quyền xem dashboard khỏi quyền sửa alert rules, datasource hoặc management actions.
- Bảo vệ credential PostgreSQL exporter bằng secret management và user chỉ đọc tối thiểu.
- Có giới hạn network và resource cho exporter, tránh trở thành đường tấn công/DoS.

Remote JMX/RMI có thể cho phép gọi management operations, không chỉ đọc metrics. Nếu không thực sự cần remote JMX, ưu tiên Java agent trong JVM với endpoint HTTP chỉ giới hạn nội bộ. Tomcat Manager JMX Proxy Servlet cũng là giao diện quản trị nhạy cảm, không nên biến thành nguồn scrape public.

### 21.2. Bảo vệ dữ liệu nhạy cảm và label contents

Không đưa những thứ sau vào Prometheus label, trace attribute hoặc log event nếu không có lý do và kiểm soát phù hợp:

- Password, API token, private key, session cookie.
- Order ID, user ID, email, IP cá nhân, raw URL.
- Raw SQL bind parameters và request/response body.
- Access tokens nhúng trong query string.

Metrics labels được lặp lại qua nhiều samples, index và replicas. Ngay cả khi dữ liệu không nhạy cảm, một label có hàng triệu giá trị sẽ gây chi phí lưu trữ và query. Dùng route template, error code category, dependency name đã được chuẩn hóa và môi trường có số giá trị hữu hạn.

### 21.3. Observability cũng có failure modes

Các tác động cần dự trù:

| Lỗi pipeline | Hậu quả | Biện pháp |
|---|---|---|
| Prometheus mất scrape | Dashboard gap, alerts No data | Monitoring của chính collector, HA/quorum phù hợp |
| JMX Exporter rule quá rộng | Nhiều series, scrape chậm | Whitelist MBeans, ổn định nhãn |
| Collector log bị nghẽn | Mất hoặc trễ log, disk local đầy | Buffer/queue/retention, backpressure policy |
| DB exporter query nặng | Database thêm tải | Chọn collectors, scrape interval phù hợp |
| Tracing sampling sai | Thiếu traces cần điều tra | Sampling policy và metric SLI độc lập |
| Grafana biến lọc sai | Panel trống hoặc lẫn môi trường | Biến chuẩn hóa, xác minh links và defaults |
| Alert routing lỗi | Incident không đến on-call | Test end-to-end định kỳ |

Dashboard phải có **dấu hiệu sức khỏe của chính hệ thống observability**: target up/scrape duration, ingestion lag, data source errors, rule evaluation duration, alert delivery status và chi phí cardinality.

### 21.4. Đo chi phí trước khi tăng độ chi tiết

Một phép ước lượng:

~~~text
Series count ≈ targets × metrics_per_target × label_combinations

Samples/day ≈ total_series × (86400 / scrape_interval_seconds)

Ví dụ:
  100.000 series × (86400 / 15)
  = 576.000.000 samples/day
~~~

Đây là phép tính sample count trước compression, replication, indexing, remote write, query và storage overhead. Khi tăng 10 labels values lên một metric, số series có thể tăng theo tổ hợp chứ không tăng tuyến tính đơn giản. Theo dõi active series count, chunks, query latency và storage growth sau mỗi release instrumentation.

## 22. Lộ trình triển khai cho một cụm Tomcat đang chạy

Một lộ trình theo giai đoạn giúp đội vận hành không cùng lúc thay đổi quá nhiều thành phần đang phục vụ người dùng.

### Giai đoạn A — xác định service contract

1. Chọn 3–5 endpoints quan trọng nhất đối với khách hàng.
2. Định nghĩa SLI và SLO theo mục tiêu sản phẩm.
3. Ghi sơ đồ traffic: LB, Nginx/HAProxy, Tomcat nodes, WARs, pool và PostgreSQL.
4. Xác định instrumentation/exporter hiện có và những khoảng trống.
5. Ghi owner của từng tầng và phân quyền truy cập monitoring.

**Deliverable:** tài liệu mapping tín hiệu → nguồn metric → đơn vị → labels → owner.

### Giai đoạn B — dữ liệu nền tảng

1. Thu status/connection của proxy bằng exporter phù hợp.
2. Thu Catalina ThreadPool, GlobalRequestProcessor và JVM MBeans qua JMX Exporter hoặc instrumentation tương đương.
3. Thu application requests/duration/5xx theo route.
4. Thu JDBC pool active/max/pending/acquire timeouts.
5. Thu PostgreSQL connections, transaction throughput, deadlocks, lock/replication/IO phù hợp.
6. Thu node/container CPU, memory và disk.

**Deliverable:** targets thực sự UP, có metrics theo labels/units được kiểm chứng, không lộ endpoint nhạy cảm.

### Giai đoạn C — dashboard và drill-down

1. Dựng một trang Service Overview theo hàng customer impact → proxy → Tomcat → app → pool/DB.
2. Dựng các trang chi tiết cho tầng có đủ telemetry.
3. Thêm deploy annotations và links sang logs/traces.
4. Kiểm tra bộ lọc environment/cluster/instance và No data.
5. Chuẩn hóa panel names, legends, units và time ranges.

**Deliverable:** on-call có thể tìm đúng node/route và evidence trong vài bước.

### Giai đoạn D — alerts và runbooks

1. Alert impact theo SLI/SLO, không chỉ dựa trên resource thresholds.
2. Thêm warnings cho pool saturation, DB locks, exporter/scrape failures.
3. Gắn runbook, ownership và severity.
4. Test alert routing end-to-end trên môi trường được cho phép.
5. Thiết kế silence/inhibition, handover on-call và escalation.

**Deliverable:** alert có người nhận, có điều kiện resolve, có hướng xử lý.

### Giai đoạn E — vận hành và nâng chất lượng

1. Kiểm tra dashboards sau mỗi nâng cấp Tomcat, JDK, exporter, framework.
2. Xác minh schema/version của metrics không thay đổi âm thầm.
3. Xem lại cardinality, sample cost và retention.
4. Dùng postmortem để bổ sung những tín hiệu đã thiếu.
5. Loại bỏ panels trùng lặp, labels vô ích hoặc alert nhiễu.

**Deliverable:** dashboard có tuổi thọ và khả năng bảo trì, không chỉ xuất hiện trong một buổi demo.

### 22.1. Runbook năm phút đầu của incident

| Thời điểm tương đối | Hành động có thể thực hiện |
|---|---|
| Phút 0–1 | Xác định SLI impact, error ratio và p95/p99; ghi time range, environment, version |
| Phút 1–2 | Kiểm tra proxy statuses và healthy targets: lỗi phát sinh trước Tomcat không? |
| Phút 2–3 | So sánh Tomcat busy connections/threads, GC, pod restarts |
| Phút 3–4 | Xem route latency, app exceptions, pool pending, DB locks/queries |
| Phút 4–5 | Hình thành hypothesis, mở trace/log đúng request ID, chọn mitigation/owner |

Bảng là **cách ưu tiên thông tin**, không phải cam kết mọi incident có thể xử lý trong năm phút. Nếu thấy hệ thống có nguy cơ mất dữ liệu, áp dụng incident response và bảo vệ tính toàn vẹn trước khi thử các biện pháp điều chỉnh thông số.

### 22.2. Quy trình rollback dashboard/alerts

Thay đổi dashboard có thể làm mất khả năng quan sát dù ứng dụng vẫn khỏe. Vì vậy:

- Lưu version của dashboard JSON/rules trong hệ quản lý cấu hình có review.
- Với exporter/metrics rename, duy trì compatibility hoặc migration plan.
- Kiểm tra trên staging rồi canary cho datasource/rules.
- Giữ bản dashboard đã biết tốt.
- Khi rollback exporter, bảo đảm rule names/labels không xung đột với metrics mới.
- Không đổi SLI definition âm thầm giữa kỳ báo cáo SLO.

## 23. Những sai lầm cần tránh

**“Đủ CPU/RAM chart là đã giám sát Tomcat.”** Không. Cần client-facing latency/errors và Tomcat/Servlet/JDBC/DB pressure.

**“Tomcat requestCount bằng Nginx request count.”** Không chắc: health requests, retries, edge rejection, static content và khác biệt điểm đo khiến số liệu lệch.

**“NGINX stub_status xuất p95 upstream latency và status per route.”** Không với NGINX OSS cơ bản; cần telemetry bổ sung.

**“JMX Exporter up=1 nghĩa là mọi MBean cần thiết đã được xuất.”** Không. Một exporter có thể trả HTTP 200 nhưng regex rule không khớp MBean.

**“Tomcat maxTime là p99.”** Không. Nó là giá trị cực đại theo phạm vi MBean, không phải percentile.

**“App p95 là p95 người dùng thấy.”** Chưa chắc, vì proxy queuing, request buffering và client download time có thể nằm ngoài đồng hồ ứng dụng.

**“Tính trung bình p95 của mỗi node là p95 toàn cluster.”** Sai về mặt thống kê; cần aggregate histogram buckets/distribution đúng cách.

**“Pool active 95% chắc chắn DB thiếu connection.”** Có thể hợp lệ nếu pending=0 và latency ổn; cần xem acquire wait, query duration, database limits.

**“DB sessions cao nghĩa là SQL chạy đồng thời cao.”** Idle sessions cũng được đếm; phải phân biệt active, idle, idle-in-transaction và poolers.

**“Có 504 thì chỉ cần tăng proxy_read_timeout.”** Có thể backend đang mắc lock, GC pause hoặc dependency quá tải; tăng timeout chỉ làm connection giữ lâu hơn.

**“up=1 nghĩa là ứng dụng sẵn sàng phục vụ.”** up chỉ là scrape success; cần readiness và SLI của khách hàng.

**“No data = không có lỗi.”** Không. No data có thể là exporter fail hoặc query label drift; phải đánh dấu khác trạng thái bình thường.

**“Đưa request ID và user ID làm labels giúp tìm log nhanh hơn.”** Có thể gây cardinality explosion và lộ dữ liệu; đưa chúng vào logs/traces phù hợp.

**“Một dashboard có thật nhiều panels sẽ tìm root cause nhanh.”** Không nếu thiếu thứ tự ưu tiên, owner, định nghĩa đơn vị và links.

**“Một incident có thể dùng ngay exporter SQL custom ở production.”** Custom queries có thể tạo tải lên DB; cần review và staging test.

**“Prometheus có thể thay thế hoàn toàn trace và log.”** Metrics tổng hợp không chứa đầy đủ chuỗi hành động của một request; cần correlation và bằng chứng khác.

**“Chỉ cần import dashboard community là có dữ liệu.”** Metric names, labels, pool backend, Tomcat Connector và JMX rules phải khớp thực tế.

**“Một vài request staging đủ chứng minh alert đúng.”** Alert có evaluation intervals, for state, routing và no-data behavior; phải test cả chuỗi từ metric tới on-call.

## 24. Checklist dashboard production

### 24.1. Phạm vi và SLO

- [ ] Có sơ đồ client → edge/LB → proxy → Tomcat → app → JDBC pool → DB theo topology thật.
- [ ] Đã định nghĩa service, environment, cluster, route groups và các dependencies.
- [ ] SLI có eligible/bad request definition rõ, phù hợp hợp đồng API.
- [ ] Các panel SLO, error budget và burn rate có owner và thời gian đo.
- [ ] Tách client-facing errors khỏi upstream/app errors, không cộng hai bộ đếm một request.
- [ ] p50/p95/p99 dựa trên histogram/traces phù hợp, không lấy average/max làm percentile.
- [ ] Có chỉ số volume khi sử dụng tỷ lệ trên tập request ít.

### 24.2. Metrics và labels

- [ ] Mỗi endpoint exporter thực tế có data ở /metrics theo đúng version.
- [ ] Phân biệt metric demo tự instrument với tên metric có sẵn của exporter.
- [ ] Đã xác nhận mỗi metric là counter, gauge, histogram hay native histogram.
- [ ] Units thống nhất: seconds, bytes, req/s, ratio, count.
- [ ] Không dùng raw URL, user ID, SQL, request ID hoặc trace ID làm labels.
- [ ] Có giới hạn cardinality, active series count và chi phí lưu trữ/remote write.
- [ ] Tránh trộn staging/production hoặc cùng một backend được thu hai lần.
- [ ] Đã kiểm tra PromQL dùng rate trước aggregation và xử lý counter reset.
- [ ] No data hiển thị khác trạng thái healthy; scrape failures có cảnh báo.

### 24.3. Proxy và Tomcat

- [ ] Proxy có request rate, errors, latency và backend health từ nguồn thực sự hỗ trợ.
- [ ] Biết giới hạn của NGINX OSS stub_status và đã bổ sung log-based metrics khi cần.
- [ ] Có thể phân biệt proxy-generated 502/504 với application-returned 5xx.
- [ ] Các MBeans Catalina ThreadPool/GlobalRequestProcessor/Manager được kiểm chứng.
- [ ] Tomcat threads, connections và Executor được đọc đúng cấu hình đang dùng.
- [ ] JVM heap/GC/thread, process uptime và OS/container resource pressure có dữ liệu.
- [ ] Virtual thread workloads không sử dụng sai biểu đồ maxThreads/busyThreads truyền thống.
- [ ] Cụm có panel theo node/top-N, không chỉ trung bình toàn cluster.

### 24.4. Application và database

- [ ] Application có HTTP duration histogram theo route template quan trọng.
- [ ] Có request counts, error counts, in-flight requests, outbound calls, retries.
- [ ] Các nghiệp vụ có side effects có số liệu errors/retries/idempotency phù hợp.
- [ ] JDBC pool metrics gồm active/max/idle, pending, acquisition latency/timeouts.
- [ ] Pool size được kiểm tra cả mỗi pod và tổng toàn cụm so với DB limits.
- [ ] PostgreSQL metrics gồm sessions, transactions, locks, deadlocks và I/O theo nhu cầu.
- [ ] Có nguồn query latency hoặc trace riêng, không suy từ pg_stat_database counters.
- [ ] Exporter DB không dùng superuser, không có custom query nặng ngoài kiểm soát.

### 24.5. Alerts, tracing và vận hành

- [ ] Alerts impact (page) và diagnostics (warning) được phân cấp rõ.
- [ ] Các alerts có threshold/window/volume/no-data policy và đã kiểm thử.
- [ ] Alertmanager routing tới đúng team, có runbook và dashboard link.
- [ ] Có request ID/trace ID xuyên proxy và application, không chứa PII trong metrics.
- [ ] Có marker cho deploy/config change, autoscaling và incident.
- [ ] Dashboards có time range, units, legend, owner, datasource và drill-down dễ hiểu.
- [ ] Thử nghiệm 5xx, 413, DB wait, exporter failure và canary đã được thực hiện trên staging.
- [ ] Bảo vệ các endpoints metrics, JMX, Grafana, Prometheus và database credentials.
- [ ] Có monitoring cho chính pipeline: scrape duration, ingestion lag, missing data, alert delivery.
- [ ] Có version control, review, canary và rollback cho dashboard/rules/exporter configs.

## 25. Tài liệu tham khảo chính thức

- [Apache Tomcat 10.1 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html): JMX MBeans, local/remote management và JMX Proxy Servlet; đánh giá bảo mật trước khi bật remote JMX.
- [Apache Tomcat 10.1 — Manager Application](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): server status, JVM, Connector thread/connection statistics và quyền truy cập công cụ quản trị.
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): ThreadPool, Executor, limits và cách hiểu Connector configuration.
- [Apache Tomcat 10.1 — Access Log Valve](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): HTTP access timings và patterns để tương quan request.
- [Prometheus — PromQL Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase, histogram_quantile và cách xử lý counters/histograms.
- [Prometheus — Metric and Label Naming](https://prometheus.io/docs/practices/naming/): lựa chọn tên metric, đơn vị và labels.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): quantiles, histogram buckets, error budget và aggregation.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert expressions, for, keep_firing_for, labels và annotations.
- [Prometheus — Recording Rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): recording rule groups và query precomputation.
- [Prometheus JMX Exporter — Java Agent](https://prometheus.github.io/jmx_exporter/1.5.0/deployment/java-agent/): Java agent mode, HTTP port và cấu hình exporter.
- [Prometheus JMX Exporter — Rule Configuration](https://prometheus.github.io/jmx_exporter/1.5.0/configuration/rules/): patterns, type, value factor và metric name mapping.
- [NGINX Prometheus Exporter](https://github.com/nginx/nginx-prometheus-exporter): stub_status, metrics của NGINX OSS và API của NGINX Plus.
- [NGINX — ngx_http_stub_status_module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html): các trạng thái connection và counters NGINX.
- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): biến/format access log hỗ trợ metrics từ HTTP requests.
- [Prometheus Community — postgres_exporter](https://github.com/prometheus-community/postgres_exporter): exporter PostgreSQL, collectors và các thống kê database.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): pg_stat_database, pg_stat_activity, locks, I/O và các statistics views.
- [Micrometer — Concepts and Meter Types](https://docs.micrometer.io/micrometer/reference/concepts.html): counters, timers, gauges và histogram instrumentation.
- [OpenTelemetry — Observability Primer](https://opentelemetry.io/docs/concepts/observability-primer/): metrics, logs, traces và telemetry correlation.
- [Grafana — Panels and Visualizations](https://grafana.com/docs/grafana/latest/panels-visualizations/): xây dashboards, variables, units và drill-down.
- [Google SRE — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): Golden Signals, hiệu quả cảnh báo và giám sát theo mục tiêu dịch vụ.

Các ví dụ trong bài lấy Apache Tomcat 10.1, NGINX, PostgreSQL và Prometheus/Grafana làm công nghệ tham khảo. **Tên metric của Tomcat/JMX/pool không được chuẩn hóa giữa mọi exporter hoặc phiên bản**; các metrics Inventory là hợp đồng ví dụ, cần instrument hoặc đổi mapping theo môi trường. Không chép nguyên cấu hình/staging addresses vào production. Khi triển khai, đối chiếu tài liệu đúng bản JDK, Tomcat, proxy, exporter, framework và database đang chạy.

**Kết luận:** Một dashboard giám sát Tomcat đáng tin cậy phải đặt **ảnh hưởng tới người dùng** lên trước, sau đó lần theo dấu hiệu qua **proxy → Tomcat/JVM → ứng dụng → JDBC pool → database**. Điều quan trọng là SLI/SLO rõ ràng, labels/units nhất quán, metrics có nguồn và semantics được xác minh, histogram latency phù hợp, alerts có volume/no-data policy và khả năng drill-down sang logs/traces. Khi kết hợp biểu đồ theo node/route với deploy annotations, runbook và thử nghiệm lỗi có kiểm soát, dashboard trở thành công cụ quyết định vận hành chứ không chỉ là màn hình hiển thị số liệu.
