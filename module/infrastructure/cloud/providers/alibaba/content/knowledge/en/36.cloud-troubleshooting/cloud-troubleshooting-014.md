# Khoanh vùng latency bằng metrics, logs và traces trên Alibaba Cloud

## 1. Mục tiêu học tập và bối cảnh

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless và sự kiện. Bài thuộc chương **Khắc phục sự cố**, tập trung vào việc **khoanh vùng độ trễ (*latency*) bằng ba trụ cột quan sát: metrics, logs và distributed traces**.

Giả sử hệ thống Java/Spring Boot `orders-api` chạy trên ECS hoặc ACK, nhận HTTPS qua Application Load Balancer (ALB), truy cập ApsaraDB RDS MySQL, Tair/Redis, Object Storage Service (OSS) và Message Queue. Người dùng thông báo việc mở danh sách đơn hàng mất 8–12 giây thay vì dưới một giây. CPU trung bình trên ECS chỉ 25%; ALB vẫn báo backend Healthy. Từ hai tín hiệu đó **không thể kết luận** ứng dụng bình thường hay Alibaba Cloud đang chậm. Cần đo **chính xác đoạn đường nào chiếm thời gian**, có bao nhiêu request bị ảnh hưởng và sự cố bắt đầu khi nào.

Hoàn thành bài, người học có thể:

1. Phân biệt **end-to-end latency**, latency từng hop, service time, queue wait, network time, throughput, saturation và tỷ lệ lỗi.
2. Đọc đúng **p50, p90, p95, p99**, hiểu vì sao không lấy trung bình đơn thuần và vì sao không cộng các percentile của nhiều thành phần.
3. Sử dụng **CloudMonitor/ALB metrics**, **ALB access logs trong Simple Log Service (SLS)** và **ARMS Trace Explorer** để xác định lớp xử lý chậm.
4. Thiết kế telemetry cho Java/Spring Boot với `trace_id`, `span_id`, `request_id`, route, version, region, AZ và mã lỗi mà không lộ dữ liệu nhạy cảm.
5. Chẩn đoán latency do ALB/client, VPC/network, ECS/ACK/SAE, JVM/GC/thread pool, HikariCP/RDS, Tair, OSS và MQ.
6. Lựa chọn phép thử an toàn, kiểm chứng giả thuyết thay vì tùy tiện tăng timeout, mở security group hoặc restart production.
7. Thực hiện lab có delay giả lập, thu metrics/logs/traces tương ứng và chứng minh tác động đã hết bằng SLI/SLO sau khi khắc phục.

**Nguyên tắc:** metrics cho biết **ở đâu và khi nào bất thường xảy ra**; logs cho biết **sự kiện và ngữ cảnh**; traces cho biết **các bước của một request và thời lượng từng bước**. Mỗi nguồn có giới hạn, phải đối chiếu với nhau.

## 2. Định nghĩa latency chính xác trước khi điều tra

### 2.1. Những mốc thời gian trong một HTTP request

~~~mermaid
flowchart LR
    C["Browser/Client"] --> DNS["DNS/TCP/TLS"]
    DNS --> LB["ALB/WAF/API Gateway"]
    LB --> N["VPC/Backend network"]
    N --> APP["Java Spring Boot"]
    APP --> RDS["RDS"]
    APP --> CACHE["Tair/Redis"]
    APP --> OSS["OSS/MQ/External API"]
    APP --> LB
    LB --> C
~~~

| Khái niệm | Phạm vi đo | Tại sao quan trọng |
| --- | --- | --- |
| **Client perceived latency** | Từ phía client gửi request đến nhận/hiển thị kết quả | Bao gồm DNS, TCP, TLS, request, response, network và đôi khi xử lý UI |
| **ALB request_time** | Khoảng ALB xử lý request HTTP và hoàn tất response theo định nghĩa log sản phẩm | Không bao gồm toàn bộ DNS/TLS handshake từ client trước khi HTTP được thiết lập |
| **ALB upstream_response_time** | Thời lượng trao đổi ALB với backend sau khi kết nối backend được thiết lập theo định nghĩa ALB | Cao thường hướng điều tra về backend/app/dependency, không chứng minh chính xác một SQL chậm |
| **Server handling time** | Từ lúc web server Java nhận tới khi kết thúc xử lý HTTP | Có thể gồm filter, thread queue, serialization và lời gọi downstream |
| **Dependency span duration** | Thời gian một lời gọi JDBC/Redis/HTTP/OSS/MQ chiếm trong trace | Có thể gồm chờ connection, network và response, tùy instrumentation |
| **Queue wait** | Chờ thread/connection/buffer trước khi công việc thực chạy | Dễ bị bỏ sót trong SQL duration |
| **Time to first byte (TTFB)** | Đến byte response đầu tiên; đo ở client hoặc gateway | Khác thời gian tải xong body; quan trọng cho streaming |
| **Batch/event processing latency** | Từ event được tạo/nhận đến khi xử lý nghiệp vụ hoàn tất | Khác HTTP latency, cần queue age, consumer lag |

**Đơn vị là lỗi phổ biến:** nhiều field ALB như `request_time` và `upstream_response_time` dùng **giây**, trong khi `read_request_time` và `write_response_time` dùng **mili giây** ở một số log edition. Không so trực tiếp `request_time=2.4` với `read_request_time=200` rồi nghĩ ALB chỉ đọc request chậm hơn 80 lần; cần chuẩn hóa đơn vị trước.

### 2.2. Latency budget của ứng dụng

Ví dụ một request checkout có mục tiêu **p95 dưới 800 ms**:

| Đoạn xử lý (giả định) | Mức ngân sách mục tiêu |
| --- | ---: |
| Client/gateway/network trong phạm vi đo | 100 ms |
| Auth + validation + Java business logic | 100 ms |
| Chờ và gọi RDS | 250 ms |
| Gọi Redis / OSS / HTTP dependency | 200 ms |
| Serialization / overhead dự phòng | 150 ms |
| **Tổng budget tuyến tính minh họa** | **800 ms** |

Đây là **bảng ngân sách thiết kế**, không phải phép chứng minh p95 tổng bằng tổng p95 từng hop. Trên thực tế nhiều lời gọi có thể chạy song song, có queue ngoài trace, và request chậm nhất của từng dependency có thể xảy ra ở những request khác nhau. Muốn đo p95 end-to-end, phải đo phân phối của **request end-to-end thật**.

### 2.3. Latency, traffic, errors, saturation

Một dashboard hiệu quả xem bốn nhóm tín hiệu đồng thời:

- **Latency:** p50, p95, p99, histogram, thời gian từng route.
- **Traffic:** request/s, payload bytes, concurrent requests, queue throughput.
- **Errors:** HTTP 5xx, timeout, 429/throttling, business failure, dependency exceptions.
- **Saturation:** CPU, memory, GC, queue depth, pending threads, Hikari pending, DB connections, network I/O.

Ví dụ CPU 20% không loại trừ việc 150 request đang chờ lấy connection từ một pool size 20; CPU thấp nhưng latency rất cao là tình huống hoàn toàn có thể xảy ra.

## 3. Hiểu p50/p95/p99 trước khi tìm bottleneck

### 3.1. Percentile và long tail

Cho 100 request với latency theo thứ tự tăng dần:

- **p50:** xấp xỉ một nửa số request có latency không vượt giá trị này.
- **p95:** xấp xỉ 95% request không vượt giá trị này; khoảng 5% request chậm hơn.
- **p99:** giúp quan sát tail latency ảnh hưởng tới nhóm request chậm nhất.
- **Average:** dễ bị kéo lệch bởi vài request rất chậm, hữu ích trong một số bài toán nhưng không thay được tail metrics.

Ví dụ 99 request mất 100 ms và một request mất 10.000 ms; trung bình khoảng **199 ms**, trong khi người dùng ở request chậm nhất vẫn phải chờ 10 giây. p99 phụ thuộc **cách nội suy và số lượng mẫu** của công cụ; không dùng một giá trị p99 đơn lẻ với rất ít request để kết luận định lượng chính xác.

### 3.2. Các bẫy thống kê

1. **Không lấy trung bình của p95 theo Pod/instance** làm p95 toàn dịch vụ. Cần histogram hoặc dữ liệu request thô để gộp đúng theo phân phối.
2. **Không cộng p95 của nhiều dependency** để suy ra p95 end-to-end; percentiles không cộng tuyến tính.
3. **Không xem p99 đáng tin nếu chỉ có 20 request** trong cửa sổ đo; số mẫu nhỏ khiến tail dễ nhiễu.
4. So sánh p95 phải **giữ nguyên population**: cùng route, method, region, version, status class và sampling policy.
5. Khi endpoint có 90% request nhanh và 10% request tải file lớn, p95 cao có thể do **kích thước response hoặc loại thao tác**; cần phân lớp trước.
6. **Histogram bucket** quá thô làm percentile ước lượng sai; `approx_percentile` trong SLS cũng là kết quả **xấp xỉ**, không có bảo đảm chính xác tuyệt đối.

### 3.3. Vì sao p95 xấu nhưng p50 ổn?

| Quan sát | Giả thuyết ưu tiên |
| --- | --- |
| p50 ổn, p95/p99 tăng | Một số Pod/instance chậm, GC pause, cold start, retry, cache miss, một AZ bị vấn đề |
| Cả p50 và p95 tăng | Dependency dùng chung chậm, capacity thiếu toàn hệ thống, thay đổi code/query phổ biến |
| Latency tăng theo QPS | Saturation hoặc queueing; xác minh CPU, concurrency, DB pool, throttling |
| Latency cao ngay cả khi ít QPS | Misconfiguration, network timeout, external API, DB lock, cold path |
| Latency tốt nhưng error rate tăng | Fast-fail do circuit breaker, quá ít backend, authorization hoặc misroute |
| p99 tăng sau deploy nhưng p95 ổn | Regression ở một code path hoặc nhóm request hiếm, pool/lock contention |

**Không tự động tăng timeout vì p99 cao**. Timeout quá dài có thể giữ thread/connection, làm sự cố lan rộng. Trước tiên tìm **đoạn chậm trên critical path**.

## 4. Lộ trình khoanh vùng latency theo bằng chứng

### 4.1. Triage đầu tiên

Trước khi mở profiler, hãy ghi:

~~~text
Incident: INC-EXAMPLE-2026-122
Started: 2026-11-29T02:15:00Z (ví dụ)
User symptom: GET /api/orders p95 tăng từ 350 ms lên 3.5 s
Service: orders-api
Environment: prod
Account/Region/AZ: account-id / ap-southeast-1 / multiple AZ
Entry: WAF? -> ALB -> ACK/ECS -> Spring Boot -> RDS/Tair
Traffic: 750 req/s (trước/sau)
Error rate: từ 0.1% lên 2%
Recent changes: deploy, scaling, DB maintenance, secret rotate?
Evidence IDs: trace_id / ALB slb_xtrace / request_id
Rollback safe?: cần kiểm tra tương thích dữ liệu
Owner: incident commander + on-call
~~~

Các số chỉ minh họa. **Không chép token, Cookie, customer ID, payload thanh toán hoặc password** vào incident ticket.

### 4.2. Cây quyết định

~~~mermaid
flowchart TD
    A["p95/p99 tăng hoặc khách hàng báo chậm"] --> B["Chốt time window, route, version và SLI"]
    B --> C{"Client chậm nhưng ALB<br/>request_time bình thường?"}
    C -->|Có| D["DNS/TLS/client network/CDN/WAF, response size, UI"]
    C -->|Không| E{"ALB upstream_response_time cao?"}
    E -->|Không| F["ALB/request size/client transfer, network, throttling"]
    E -->|Có| G{"Backend traces có bao phủ<br/>request chậm?"}
    G -->|Có| H["Trace critical path, self-time và downstream spans"]
    G -->|Không| I["Lọc backend logs/metrics, kiểm tra sampling + tracing"]
    H --> J{"Thành phần nào chiếm<br/>tỷ trọng thời gian lớn?"}
    I --> J
    J -->|Pool wait/SQL| K["Hikari + RDS"]
    J -->|HTTP/OSS/Redis/MQ| L["Dependency/network/retry"]
    J -->|JVM/app| M["CPU/GC/lock/thread/queue/serialization"]
    J -->|Chỉ một node/AZ| N["ECS/ACK/SAE placement/capacity"]
    D --> O["Phép thử phân biệt + kiểm chứng"]
    F --> O
    K --> O
    L --> O
    M --> O
    N --> O
    O --> P["Mitigation có phê duyệt -> verify end-to-end"]
~~~

Cây này là **hướng ưu tiên, không phải chứng minh nguyên nhân**. Ví dụ ALB thấy upstream chậm và span JDBC cũng chậm không loại trừ rằng nguồn gốc thực sự là retry do network hoặc connection pool bị cấu hình nhỏ. Cần thêm phép thử phản chứng.

### 4.3. Phép thử phân biệt có giá trị

| Câu hỏi | Phép đo có ích | Nếu đúng/không đúng thì sao? |
| --- | --- | --- |
| Chậm ở mọi route hay một route? | ALB path breakdown, ARMS interface analysis | Một route → business logic/dependency riêng; mọi route → shared bottleneck |
| Chỉ một bản deploy? | Logs/traces theo `service.version` / image digest | Có thể canary regression hoặc config drift |
| Chỉ một AZ/instance? | `upstream_addr`, pod/node/AZ labels | Định hướng tới node, network, AZ capacity |
| Chỉ ở tải cao? | QPS vs p95 vs Hikari pending/CPU | Queue/saturation có thể là nguyên nhân |
| Dữ liệu cũ hay mới? | DB query plan, data size, index, schema change | Cardinality/plan regression hoặc hot key |
| Chỉ sau cache miss? | Cache hit/miss, RDS reads và spans | Cache stampede kéo nhiều request xuống DB |
| Chỉ ở client, ALB nhanh? | Browser DevTools, curl timings, TTFB/body size | DNS/TLS/WAF/CDN/slow client/response |
| p95 cao nhưng trace thiếu? | Sampling, context propagation, ARMS agent và SLS index | Thiếu telemetry không đồng nghĩa không có lỗi |

## 5. Công cụ Alibaba Cloud: nguồn dữ liệu và giới hạn

### 5.1. Metrics — CloudMonitor, ALB, ARMS

**CloudMonitor** phục vụ metrics/alarms hạ tầng và dịch vụ; **ALB Monitoring Center/Fine-grained Monitoring** cung cấp request rate, latency, status code, target và các phân tích chuyên biệt; **ARMS Application Monitoring** có request metrics, service topology, traces và slow calls.

| Công cụ | Dữ liệu dùng khoanh latency | Giới hạn |
| --- | --- | --- |
| CloudMonitor | ECS CPU/network/disk, RDS connections/CPU/I/O, alarms, metric của dịch vụ được hỗ trợ | Một số host metrics cần agent; aggregation có thể che spike ngắn |
| ALB Monitoring Center | Request success, average/p50/p90/p99 latency, top routes/targets | Chỉ đại diện traffic đến ALB được đo |
| ALB Fine-grained Monitoring | Access/upstream latency, QPS, errors với độ phân giải chi tiết khi hỗ trợ | Không tự chỉ ra controller, SQL hay cache bên trong JVM |
| ARMS Application Monitoring | API response time, error rate, downstream calls, topology, Trace Explorer | Cần agent/instrumentation, sampling và quyền |
| ACK/SAE consoles | Pod/instance count, restart, app monitoring, scaling, release events | Phải map Pod/instance với trace/route |
| SLS dashboards | Aggregation từ access log và application logs | Chịu index, ingestion delay, cardinality và chi phí |

**Metrics dùng để quyết định nơi cần đào sâu**, không phải bằng chứng duy nhất của root cause. Ví dụ CPU trung bình cao trên node ACK có thể do Pod khác cùng node, không phải Java service được người dùng báo chậm.

### 5.2. Logs — ALB access logs và SLS

ALB access logs có thể đưa vào **Simple Log Service (SLS)** để tìm request cụ thể, latency, URI và backend, phân tích percentiles. Theo tài liệu chính thức (cập nhật tháng 9/2026), logs này **chỉ ghi các HTTP/HTTPS request đã thiết lập thành công**, không ghi mọi lỗi TCP connection hoặc TLS handshake trước HTTP. Nếu client timeout nhưng không có log ALB, vẫn cần kiểm tra DNS/TLS/client network và trạng thái thu log. [ALB access logs](https://www.alibabacloud.com/help/en/slb/application-load-balancer/access-logs).

Một số field quan trọng:

| Field | Đơn vị | Cách dùng |
| --- | --- | --- |
| `time` | ISO 8601 | Chốt mốc so logs/traces |
| `request_uri`, `request_method`, `host` | Text | Chia theo API route/hostname |
| `status`, `upstream_status` | HTTP status | Phân biệt lỗi client-facing và backend |
| `request_time` | **Giây** | Thời gian request ở ALB |
| `upstream_response_time` | **Giây** | Thời lượng trao đổi với backend |
| `read_request_time` | **Mili giây** | Thời gian ALB đọc request, khi log edition có field |
| `write_response_time` | **Mili giây** | Thời gian ALB ghi response, khi log edition có field |
| `tcpinfo_rtt` | **Mili giây** ở ALB Standard Edition | Tín hiệu độ trễ kết nối, không phải tổng thời gian HTTP |
| `upstream_addr` | IP:port | Backend thực nhận request |
| `slb_xtrace` | Trace ID của ALB nếu bật tính năng tương ứng | Không đồng nghĩa với W3C `trace_id` của ARMS; cần mapping |
| `client_ip` | Địa chỉ | Tìm khác biệt theo nguồn mạng; xử lý dữ liệu cá nhân có kiểm soát |

Field phụ thuộc **ALB Standard/Extensible Edition** và cấu hình logging. Không mặc định mọi Logstore có đủ `slb_xtrace`, `status_details` hoặc custom headers. Một số headers nhạy cảm không được ghi theo chức năng log của ALB. Khi cần tương quan, dùng **application request ID và W3C Trace Context có cơ chế truyền xuyên lớp** thay vì đoán rằng hai trace ID tự giống nhau.

### 5.3. Traces — ARMS Trace Explorer

**ARMS Trace Explorer** cho phép lọc trace theo service, operation, duration, status, instance/IP và xem các spans. Công cụ có phân tích slow traces giúp xác định đặc trưng tương quan với request chậm. [ARMS Trace Explorer](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/call-chain-analysis).

Các bước:

1. Chọn đúng region, environment, application và time range.
2. Xem request metrics/interface có p95 cao, lấy operation/route.
3. Trong Trace Explorer, lọc **duration > ngưỡng** và nếu cần, theo phiên bản, Pod, AZ hoặc error status.
4. Chọn trace đại diện cho **slow** và trace đại diện cho **normal** của cùng route.
5. Phân tích parent-child timeline, critical path, thời gian chờ pool, HTTP client, JDBC/SQL, cache, MQ.
6. Dùng trace ID để tìm application logs trong SLS; kiểm tra chênh lệch so với ALB `request_time`.
7. Xác minh giả thuyết bằng metrics của dependency/host, không chỉ nhìn một trace.

**Traces có thể bị sampling:** một request chậm không xuất hiện trong Trace Explorer không chứng minh nó chưa xảy ra. Đặc biệt tail analysis phải ghi rõ có head/tail-based sampling hoặc trace retention nào, và các giá trị p95 tổng traffic không nên được suy từ tập traces đã được chọn không ngẫu nhiên.

### 5.4. Những kết nối cần cấu hình trước sự cố

~~~mermaid
flowchart LR
    ALB["ALB HTTP access logs"] --> SLS["SLS Project / Logstore + Index"]
    APP["Spring Boot logs<br/>trace_id, span_id, request_id"] --> SLS
    APP --> AGENT["ARMS Java Agent / OTel"]
    AGENT --> ARMS["ARMS Traces + APM Metrics"]
    ECS["ECS / ACK / SAE / RDS metrics"] --> CMS["CloudMonitor + Product Metrics"]
    SLS --> COR["Incident: correlate UTC window<br/>route/version/ID"]
    ARMS --> COR
    CMS --> COR
~~~

SLS không tự động nhận application logs chỉ vì đã có ARMS. Phải cấu hình thu thập (ví dụ LoongCollector/log agent hoặc pipeline được hỗ trợ), project/Logstore và index. Tính năng **ARMS log analysis** cần liên kết Logstore đúng và log có trace context; khi không thấy log, kiểm tra collector/index/time range/trace propagation. [ARMS log analysis](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/log-analysis).

## 6. Thu thập baseline và dựng timeline tin cậy

### 6.1. Time windows cần so sánh

Chọn ba giai đoạn:

- **T0 — Trước sự cố:** cùng route và traffic pattern với 15–60 phút trước, hoặc kỳ tương đồng.
- **T1 — Trong sự cố:** thời điểm p95/p99 tăng, liên hệ deploy/scale/failover/maintenance.
- **T2 — Sau mitigation:** các SLI trở lại mức chấp nhận, quan sát đủ mẫu.

Không so p95 cao điểm buổi tối với p95 buổi sáng không cùng tải rồi kết luận bản deploy gây chậm. Nếu traffic từ 100 lên 2.000 req/s, phải tách **thay đổi tải** khỏi **thay đổi hiệu năng**.

### 6.2. Đồng bộ đồng hồ và nhãn

Một trace/log có thể trải qua browser, CDN, ALB, ECS, ACK, RDS và OSS. Để so sánh phải:

- Chuẩn hóa timestamps theo **UTC** hoặc ghi timezone rõ.
- Kiểm tra NTP/clock skew; không lấy hiệu timestamp của hai máy lệch đồng hồ làm network latency.
- Giữ các thuộc tính có tính ổn định: `service.name`, `service.version`, `environment`, `region`, `az`, `instance_id`, `pod`/`node`, `http.route`.
- Tránh dùng URL nguyên vẹn với ID khách hàng hoặc raw SQL làm **metric label** vì tăng cardinality và rủi ro bảo mật.
- So sánh cùng HTTP method, route template (ví dụ `/orders/{id}`) thay vì mỗi URL chứa ID.

### 6.3. Chẩn đoán khi thiếu telemetry

| Tình huống | Không được suy ra | Cần kiểm tra |
| --- | --- | --- |
| Không có ALB access log | ALB chắc chắn không nhận request | Access logging enabled, TLS/TCP pre-HTTP, time range, SLS ingestion |
| Không có ARMS trace | Request không chậm | Agent active, sampling, framework support, context propagation |
| Trace có nhưng không có business log | Ứng dụng không log lỗi | SLS collector, project, Logstore, index, log statement/context |
| Metrics thấy CPU thấp | Không có bottleneck | Pool/queue/network/lock/GC, per-Pod metrics |
| p95 dashboard khác log query | Một nguồn sai chắc chắn | Cùng population, units, time window, data delay, aggregation |
| Request lỗi nhanh trong ARMS | Không có trải nghiệm xấu | Error rate và success criteria cần xem cùng latency |

## 7. Phân tích latency thực tế qua ALB access logs và SLS

### 7.1. Xác định Logstore và quyền truy cập

Trong console ALB, bật **Access Logs** tới SLS Project/Logstore đúng region, có service-linked role và quyền cần thiết. Logstore phải có **field index** cho các trường cần search/SQL, ví dụ `request_uri`, `status`, `request_time`, `upstream_response_time` và `upstream_addr`.

Khi log chưa được bật từ trước, **không thể tái tạo các request lịch sử chỉ bằng việc bật log hôm nay**. Việc ghi log cũng phát sinh chi phí SLS cho ingestion, lưu trữ, query hoặc downstream transfer. Chọn retention phù hợp và giới hạn quyền xem những field có thể chứa dữ liệu cá nhân.

Theo tài liệu ALB cập nhật ngày 29/09/2026, các dashboard có cả Monitoring Center và Fine-grained Monitoring; độ phân giải, số field và giao diện phụ thuộc edition và cấu hình. Xem [Enable and manage ALB access logs](https://www.alibabacloud.com/help/en/slb/application-load-balancer/access-logs).

### 7.2. Tìm những request thực sự chậm

Giả sử API `GET /api/orders` có latency p95 tăng sau deploy. Bước đầu tiên là giới hạn **time range** tới cửa sổ sự cố, lọc hostname/method/URI. Ví dụ cú pháp tìm kiếm SLS:

~~~text
request_uri:/api/orders
~~~

Khi `request_uri` có field index phù hợp, có thể kết hợp `request_method` hoặc `status` để phân đoạn. Sau đó xem một số request có `request_time` và `upstream_response_time` cao, đối chiếu `upstream_addr` và thời gian thực tế.

**Phải đọc loại và đơn vị field:** ALB `request_time` dùng giây; khi chuyển sang mili giây nhân 1000. Dữ liệu có thể được lưu dạng text; chỉ aggregate sau khi ép kiểu hợp lệ và xử lý missing/non-numeric.

### 7.3. Tính p50, p95, p99 của request qua ALB

Trên Logstore đã index, truy vấn SLS SQL dạng tham khảo:

~~~sql
-- SLS Search and Analytics; kiểm tra field index/type của Logstore.
* | SELECT
      count(*) AS requests,
      approx_percentile(TRY_CAST(request_time AS DOUBLE), 0.50) AS p50_seconds,
      approx_percentile(TRY_CAST(request_time AS DOUBLE), 0.95) AS p95_seconds,
      approx_percentile(TRY_CAST(request_time AS DOUBLE), 0.99) AS p99_seconds,
      approx_percentile(TRY_CAST(upstream_response_time AS DOUBLE), 0.95)
        AS p95_upstream_seconds
    FROM log
    WHERE request_uri LIKE '/api/orders%'
~~~

**Lưu ý cú pháp:** đây là truy vấn theo phong cách SLS SQL dùng các field của ALB. Độ tương thích của `TRY_CAST`, tên bảng mặc định `log`, field index và kiểu dữ liệu phải được kiểm tra tại Logstore/phiên bản thực tế. Một số truy vấn SLS dùng `* | SELECT ...` không khai báo `FROM log` hoặc thay bằng field-index SQL tùy giao diện; áp dụng đúng cú pháp của chế độ query đang mở. Không dùng một đoạn query mẫu để khẳng định nó đã được chạy trên account thật.

SLS cung cấp hàm `approx_percentile(x, percentage)`, với `percentage` nằm trong [0, 1], cho kết quả xấp xỉ. Xem [SLS approximate functions](https://www.alibabacloud.com/help/en/sls/approximate-functions). Để tránh lỗi tương thích, có thể bắt đầu bằng truy vấn ngắn:

~~~sql
* | SELECT
    count(*) AS request_count,
    approx_percentile(request_time, 0.95) AS p95_request_time
~~~

Truy vấn ngắn này giả định **`request_time` đã được lập index kiểu DOUBLE**. Nếu là string, cần ép kiểu hoặc sửa index phù hợp và kiểm tra dữ liệu mới. Luôn ghi đơn vị kết quả là **giây**.

### 7.4. Lọc theo backend để tìm "một node chậm"

~~~sql
-- Mẫu phân tích theo backend trong incident window.
* | SELECT
      upstream_addr,
      count(*) AS requests,
      approx_percentile(TRY_CAST(request_time AS DOUBLE), 0.95)
        AS p95_seconds,
      approx_percentile(TRY_CAST(upstream_response_time AS DOUBLE), 0.95)
        AS p95_upstream_seconds
    FROM log
    WHERE request_uri LIKE '/api/orders%'
    GROUP BY upstream_addr
    ORDER BY p95_seconds DESC
~~~

Một backend `10.20.10.21:8080` có p95 4 giây, các backend còn lại 0,3 giây là dấu hiệu cần tra Pod/ECS tương ứng, CPU throttling, GC, network hoặc rollout version. **Không kết luận chắc do host** nếu backend này nhận request nặng hơn, payload khác hoặc có sampling bias; phải so cùng route/method/status và traffic.

Nếu backend là IP Pod hay Node, ánh xạ bằng **Pod/node inventory ở cùng thời điểm sự cố**. Đừng nhìn IP hiện tại để đoán chắc Pod nào xử lý request từ nhiều giờ trước, vì Pod/IP có thể được tái sử dụng.

### 7.5. So `request_time` và `upstream_response_time`

Ví dụ:

| Request | ALB `request_time` | `upstream_response_time` | Hướng điều tra |
| --- | ---: | ---: | --- |
| A | 3,8 giây | 3,5 giây | Backend/Java/dependency hoặc backend network |
| B | 3,8 giây | 0,2 giây | Đọc request, ghi response, client/network/gateway hoặc cơ chế buffering |
| C | 0,2 giây | 0,15 giây | ALB/backend nhanh; nếu client thấy 5 giây, xem DNS/TLS/CDN/client/UI |
| D | 5 giây | Không có giá trị hợp lệ | Không đủ kết luận upstream; xem response flags, routing, status |

**Cẩn trọng với phép trừ:** `request_time - upstream_response_time` chỉ là một tín hiệu về phần thời gian còn lại **theo phạm vi đo của ALB**. Nó không tương đương hoàn toàn "latency network" và có thể không hợp lệ khi request có retry, upstream chuyển tiếp nhiều backend hoặc field bị thiếu. Kiểm tra log format và các field read/write tương ứng.

### 7.6. Phân tách theo thời gian và release

Một phép phân tích hữu ích là vẽ p95 và QPS từng phút của `/api/orders`, đánh dấu commit SHA/rollout, RDS failover hoặc đột biến traffic. Trong SLS có thể dùng hàm nhóm time bucket phù hợp với index và SQL engine được hỗ trợ. Ý tưởng:

~~~text
For each 1-minute bucket in incident window:
    count requests
    compute p50/p95 from request_time (seconds)
    compute error-rate (5xx)
    record release/version when available
Compare with:
    ALB monitoring
    ARMS interface latency
    RDS, ECS/ACK metrics
~~~

Không gộp latency của HTTP 200 và HTTP 504 mà không trình bày cả **error rate**. Nếu hệ thống fast-fail nhiều request, p95 của chỉ **request thành công** có thể được cải thiện giả tạo dù trải nghiệm tổng thể xấu hơn.

## 8. Tương quan log với trace Java/Spring Boot

### 8.1. Một trace cần đi cùng request ID và thông tin ứng dụng

Một request có thể có:

- **W3C `traceparent`:** truyền trace ID, parent span ID và sampling flags giữa các dịch vụ khi framework/instrumentation hỗ trợ.
- **`trace_id` và `span_id`:** định danh trace/span trong ARMS/OTel, dùng để nối các log.
- **`request_id`:** ID riêng của API/gateway, thuận tiện cho support và log nghiệp vụ; không phải lúc nào cũng bằng trace ID.
- **`service.version` hoặc release SHA:** giúp so bản lỗi và bản khỏe.
- **`http.route`:** route template để tránh cardinality quá cao.
- **`instance/pod/AZ`:** giúp định vị host cụ thể.

Không tạo trace ID mới cho mỗi downstream hop rồi bỏ trace context cũ; làm vậy mỗi service trở thành trace riêng và không thể dựng critical path toàn hệ thống.

### 8.2. Ví dụ structured log an toàn

~~~json
{
  "timestamp": "2026-11-29T02:18:10.241Z",
  "level": "WARN",
  "service": "orders-api",
  "environment": "prod",
  "region": "ap-southeast-1",
  "service_version": "release-example-123",
  "trace_id": "example-trace-id",
  "span_id": "example-span-id",
  "request_id": "example-request-id",
  "http_method": "GET",
  "http_route": "/api/orders",
  "latency_ms": 3581,
  "status_code": 200,
  "dependency": "rds-mysql",
  "dependency_operation": "select-orders",
  "error_code": "POOL_ACQUIRE_SLOW"
}
~~~

Đây là **schema log do ứng dụng định nghĩa**, không phải log mặc định của Spring Boot, ARMS hoặc SLS. Tránh đưa nguyên URL có PII, raw SQL parameters, customer IDs, password, Authorization header, Cookie, access token, body, OSS signed URL vào logs.

### 8.3. ARMS agent và OpenTelemetry context

ARMS Application Monitoring có Java agent tự động instrument nhiều framework, đồng thời từ **agent 4.x** sử dụng nền tảng OpenTelemetry instrumentation. Khi cần theo dõi một business method chưa có span, có thể bổ sung **custom OpenTelemetry instrumentation** theo hướng dẫn. [ARMS custom instrumentation](https://www.alibabacloud.com/help/en/arms/application-monitoring/use-cases/use-opentelemetry-sdk-for-java-to-manually-instrument-applications).

Một ví dụ Java minh họa tạo span cho business operation (giả định application đã có tracing agent/SDK cấu hình và thư viện OTel API):

~~~java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class PricingProbe {
    private static final Tracer TRACER =
        GlobalOpenTelemetry.getTracer("orders-api-pricing");

    public PriceQuote calculate(PricingService pricingService, OrderInput input) {
        Span span = TRACER.spanBuilder("pricing.calculate").startSpan();

        try (Scope scope = span.makeCurrent()) {
            // Không dùng orderId/customerId làm span attribute có cardinality cao.
            span.setAttribute("business.operation", "pricing");
            return pricingService.calculate(input);
        } catch (RuntimeException ex) {
            span.recordException(ex);
            span.setStatus(StatusCode.ERROR);
            throw ex;
        } finally {
            span.end();
        }
    }
}
~~~

`PricingService`, `OrderInput` và `PriceQuote` là kiểu nghiệp vụ giả định; ví dụ nhấn mạnh **vòng đời span**. Nếu `GlobalOpenTelemetry` chỉ chứa no-op vì agent/exporter chưa được cấu hình, bạn sẽ không thấy trace ở ARMS dù đoạn Java đã chạy. Không đưa order ID hay payload nhạy cảm thành span attributes.

**Tránh trùng instrumentation:** khi dùng ARMS Java agent hoặc OTel Java agent với Spring Boot/Micrometer, xác minh các nguồn cùng ghi span theo một quy ước. Bật nhiều tracing agents/exporters không được kiểm soát có thể gây double-span, tốn phí hoặc context khó đọc.

### 8.4. Logback MDC và context propagation

Với ứng dụng dùng Logback, structured log có thể đọc `trace_id` và `span_id` từ **MDC** khi agent/instrumentation có cơ chế tự inject tương ứng. Tên MDC key và hỗ trợ khác nhau theo agent/logging framework/version; không mặc định cứ bật Spring Actuator thì log đã có trace ID.

Đối với tác vụ bất đồng bộ `@Async`, Reactor, thread pool, Kafka/MQ consumer, scheduled jobs:

- Xác nhận trace context đi qua executor/message headers đúng chuẩn.
- Nếu log chỉ có request ID ở controller nhưng thiếu trong worker thread, kiểm tra **context propagation**, không tự nối các log theo thời gian rồi khẳng định chung một trace.
- Một background job có thể có **trace gốc riêng** thay vì thuộc HTTP request; chủ động tạo/propagate trace khi cần.
- Không sao chép toàn bộ baggage/headers người dùng sang message mà chưa lọc dữ liệu nhạy cảm.

Tài liệu [ARMS log analysis](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/log-analysis) nêu cơ chế liên kết business logs và trace ID với SLS, cùng các tình huống mất context do framework và async.

### 8.5. Ví dụ truy tìm một request từ ALB tới Java

Giả sử support cung cấp **request ID** trong response `X-Request-Id`, log Java ghi ID này và trace ID.

1. Tìm ALB access log theo time window, `request_uri` và client/source đã che dữ liệu.
2. Lấy `time`, `request_time`, `upstream_addr`, `status`.
3. Tìm application log ở SLS bằng `request_id` tương ứng nếu hệ thống đã truyền/capture đúng ID.
4. Từ application log lấy `trace_id`, mở ARMS Trace Explorer.
5. So HTTP root/server span với JDBC/Redis/HTTP client spans.
6. Nếu app log có ID nhưng không tìm thấy trace, kiểm tra sampling, agent và context propagation.
7. Nếu ALB có `slb_xtrace` khác ARMS trace ID, **không coi nó là cùng một ID** khi chưa có mapping được thiết kế.

### 8.6. Làm gì khi thiếu một span?

Một root span 2,8 giây có các child spans tổng chỉ 0,2 giây có thể do:

- Logic Java/serialization chưa được instrument.
- Chờ thread lock, connection acquisition hoặc queue không có span.
- Tracing agent bỏ qua framework/SDK version.
- Context propagation bị đứt giữa async tasks.
- Sampling hoặc span exporter làm mất một phần spans.

Cần xem **self-time/critical path** và thêm instrumentation có chủ đích. Không mặc định 2,6 giây còn lại là CPU time; có thể hoàn toàn là thời gian chờ.

## 9. Đọc trace waterfall mà không chẩn đoán sai

### 9.1. Span cha/con và thời gian chồng lấp

Một trace Java minh họa:

~~~text
HTTP GET /api/orders (3,100 ms)
|
+-- Spring Security filter (20 ms)
+-- OrderService.listOrders (2,950 ms)
|   +-- Hikari pool acquire (2,100 ms)
|   +-- JDBC SELECT orders (90 ms)
|   +-- Redis GET user-summary (60 ms)
|   +-- JSON mapping (35 ms)
+-- HTTP response serialization (40 ms)
~~~

Nếu các spans nằm lồng nhau hoặc chạy song song, **không cộng tất cả duration** vì có thể đếm cùng khoảng thời gian nhiều lần. Hãy xác định **critical path**, tức đường quyết định thời điểm response hoàn tất. Với spans đồng thời A và B, thời gian thực có thể gần `max(A, B)` chứ không phải `A+B`. Nhưng trong một đường tuần tự, các bước chờ có thể cộng trực tiếp.

**Đừng nhầm "self time" với thời gian dùng CPU:** phần không thuộc child spans có thể là queue, lock, network hoặc công việc chưa instrument.

### 9.2. So slow trace và normal trace

| Span/Metric | Request thường | Request chậm | Giả thuyết |
| --- | ---: | ---: | --- |
| HTTP total | 320 ms | 3.100 ms | Có tăng tail |
| Hikari acquire | 5 ms | 2.100 ms | Pool saturation/connection held |
| SQL execution | 80 ms | 90 ms | Query không phải phần tăng chính |
| Redis GET | 50 ms | 60 ms | Redis ít thay đổi |
| JVM GC pause | 2 ms | 2 ms | GC không phải tín hiệu chính |
| Hikari pending | 0 | 140 | Có hàng đợi lấy connection |

Từ đó chọn kiểm tra **active/idle/pending/max pool**, transaction duration và leak; không sửa SQL index theo cảm tính chỉ vì API đi qua RDS.

### 9.3. Trace chậm nhưng không có lỗi

Một HTTP 200 kéo dài 12 giây vẫn có thể vi phạm SLO nghiêm trọng. Để tìm, lọc trace theo **duration threshold** kể cả `status=OK`. Ngược lại HTTP 503 trả trong 10 ms không phải hiệu năng tốt; cần theo dõi error rate cùng latency để tránh tối ưu giả tạo bằng fast-fail.

### 9.4. Trace cho request không kết thúc

Timeout ở client/gateway có thể khiến downstream tiếp tục chạy trong Java/DB. Trong trace có thể thấy server span hoặc downstream spans kết thúc sau response timeout, thậm chí trace không đủ dữ liệu nếu request bị hủy. Cần kiểm tra:

- Client đã cancel request chưa?
- Java/Spring có propagate cancellation/deadline tới downstream không?
- JDBC/socket/query timeouts có hợp lý không?
- Có đang giữ connection/thread sau khi client không còn chờ không?
- Retry từ gateway/client có gây request trùng không?

Đừng tăng timeout 504 lên 120 giây chỉ để biểu đồ lỗi xanh nếu người dùng vẫn phải đợi quá lâu và thread pool bị chiếm.

## 10. Khoanh bottleneck ở Java: JVM, thread, HikariCP và RDS

### 10.1. Ma trận chứng cứ JVM

| Metrics / triệu chứng | Nghi vấn | Bằng chứng bổ sung |
| --- | --- | --- |
| CPU JVM cao và p95 tăng | Hot code path, serialization, compression, GC | CPU profiler, thread CPU, GC logs, trace self-time |
| GC pause tăng, old-gen/heap cao | Memory pressure, allocation rate, leak | GC pause histogram, heap occupancy, allocation profile |
| CPU thấp, request thread bận, active DB pool cao | I/O/lock/DB wait, connection held | Hikari active/pending, thread dump, transaction duration |
| CPU throttling ở Pod ACK | CPU limit thấp, scheduling/quota | Pod CPU throttling metrics, node allocatable, requests/limits |
| Thread pool queue tăng | Executor quá tải hoặc downstream đang chậm | Active/queued/rejected, caller spans |
| Disk I/O cao, container log blocking | Log nhiều, I/O contention, file system | Per-node I/O, logging throughput, disk metrics |
| OOMKilled/Pod restart | Memory limit/buffer/cache, JVM memory | Pod events, `lastState`, JVM max heap |
| RDS slow query tăng | Index plan/lock/DB CPU/IO | RDS slow SQL, execution plan, lock metrics |
| RDS SQL nhanh nhưng Hikari pending cao | Pool wait, long transactions, leak | Hikari, traces trước SQL, code path |
| Errors tăng khi tăng pool | RDS max connections/quota | RDS connections, instance CPU, total replicas × pool |

Cần so số liệu theo **đúng ECS/Pod, đúng release và đúng cửa sổ**. CPU node ACK cao không nhất thiết do container Java đang điều tra; có thể node chạy Pod khác.

### 10.2. Kiểm tra chỉ đọc trên ECS/Pod

Trên ECS Linux khi đã đăng nhập hợp lệ:

~~~bash
date -Is
uptime
free -h
df -h
df -i
ps -eo pid,etime,%cpu,%mem,cmd | grep '[j]ava'
ss -s
# Chỉ đọc các dòng cuối của log đã kiểm soát quyền:
journalctl -u orders-api --since '15 minutes ago' --no-pager -n 100
~~~

Trên ACK, dùng context và namespace lab/chính xác:

~~~bash
kubectl -n orders-prod get pods -l app=orders-api -o wide
kubectl -n orders-prod top pods
kubectl -n orders-prod describe pod <POD_NAME>
kubectl -n orders-prod logs <POD_NAME> --tail=100
kubectl -n orders-prod get events --sort-by=.lastTimestamp
~~~

`kubectl top` yêu cầu metrics API có sẵn; không phải cluster nào cũng đã triển khai metrics tương ứng. Các lệnh trên có thể in hostnames và thông tin nhạy cảm trong logs, nên **lọc dữ liệu trước khi chia sẻ**. Tránh lấy heap dump toàn bộ production vì dump có thể chứa credential, tốn disk và tăng pause.

Khi có JDK diagnostic tools, có thể dùng `jcmd` hoặc **ARMS Arthas Diagnostics** theo quy trình phê duyệt để xem thời gian thực thi phương thức/stack; không chạy profiling sâu liên tục trên mọi Pod. [ARMS Arthas diagnostics](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/arthas-diagnostics).

### 10.3. HikariCP pool wait so với query execution

Một request Spring Boot có thể đợi:

~~~text
HTTP thread nhận request
  -> transaction starts
  -> chờ lấy connection từ Hikari: 2,400 ms
  -> gửi SQL tới RDS: 35 ms
  -> nhận và deserialize data: 20 ms
  -> trả response
~~~

Nếu chỉ xem slow SQL log của RDS, bạn sẽ thấy 35 ms và khó giải thích API chậm hơn 2 giây. **Connection acquisition nằm ngoài thời gian SQL execution**. Xem `hikaricp.connections.active`, `idle`, `pending`, `timeout` khi Micrometer/Hikari exporter hỗ trợ.

Kiểm tra tổng capacity:

~~~text
maximumPoolSize per Pod = 20
Số Pod tối đa = 15
Tối đa từ pool ứng dụng = 20 × 15 = 300 connections
~~~

Con số chưa bao gồm background jobs, migration, admin connections hay service khác. Tăng `maximumPoolSize` từ 20 lên 50 trên 15 Pod có thể nâng mức kết nối lý thuyết từ 300 lên 750, gây quá tải RDS nếu không xét `max_connections` và throughput.

Một số nguyên nhân pool pending cao:

- Transaction mở lâu nhưng chờ HTTP call hoặc xử lý CPU trong transaction.
- Code không giải phóng connection đúng cách.
- DB đang failover nên kết nối mới chậm/đứt.
- Pool quá nhỏ so với mức tải **đã được đo**, nhưng tăng pool chỉ có ích nếu RDS còn năng lực.
- Thread executor chạy quá nhiều request đồng thời, dẫn tới queue phát triển.
- Query lock/large result giữ connection lâu, nhưng SQL trung bình trong slow log có thể không phản ánh mọi request chờ.

### 10.4. RDS: kết hợp trace và metrics dịch vụ

Khi JDBC span **thực sự chậm**, tìm:

| RDS evidence | Diễn giải hợp lý |
| --- | --- |
| CPU và SQL elapsed tăng | Query plan regression hoặc tải tăng; xem slow log/SQL insight |
| Connection count đạt giới hạn | Quá nhiều Pod/pool hoặc leak, không chỉ DB CPU |
| Lock waits tăng | Transaction tranh chấp, cần phân tích locking |
| IOPS/IO latency hoặc storage utilization tăng | Storage bottleneck, query scan, disk hoặc backup activity |
| Failover/maintenance event gần latency spike | Kết nối cũ mất, reconnect và retry tạo tail latency |
| RDS metrics bình thường, application JDBC span cao | Có thể chậm ở pool, DNS/TCP/TLS/network hoặc instrumentation chưa chính xác |

**Không sửa whitelist để xử lý SQL chậm** nếu TCP/TLS/auth đang thành công. Không thay instance class/restart RDS khi chưa so query, connection metrics và timeline; đó là thay đổi ảnh hưởng dữ liệu/availability.

### 10.5. Retry và timeout budget

Giả sử một downstream HTTP client có `readTimeout=10s` và retry 3 lần. Request HTTP phía người dùng chỉ cho 5 giây. Nếu client Java không tôn trọng deadline, có thể tiếp tục chiếm thread hơn 30 giây và nhân tải lên dependency đang lỗi.

Thiết kế:

- Deadline end-to-end theo SLO của request.
- Connect timeout và response timeout riêng cho mỗi dependency.
- Retry **có giới hạn** cho lỗi tạm thời với exponential backoff và jitter.
- Circuit breaker, bulkhead và concurrency limit để chống retry storm.
- Chỉ retry thao tác ghi nếu có **idempotency key** hoặc cách kiểm chứng transaction đã commit hay chưa.
- Đo retry attempts, timeout và queue wait như những tín hiệu latency chính.

Khi thử thay timeout, phải đánh giá ảnh hưởng lên số thread, connection và backlog; việc tăng timeout có thể cải thiện tỷ lệ 504 tạm thời nhưng làm trải nghiệm chờ lâu hơn và giảm năng lực hệ thống.

## 11. Khoanh bottleneck ở lớp cloud: ALB, VPC, ECS, ACK, SAE, OSS và MQ

### 11.1. ALB và client/network

Nếu **ALB `upstream_response_time` thấp** nhưng client perceived latency cao:

1. Đo bằng Browser DevTools: DNS lookup, TCP connect, TLS handshake, TTFB, content download.
2. Đo từ hai vị trí mạng khác nhau, dùng cùng route/cùng payload và status.
3. Kiểm tra CDN/WAF, DNS, certificate, proxy và kích thước response.
4. Đối chiếu `request_time`, `read_request_time`, `write_response_time`, `tcpinfo_rtt` nếu có.
5. Nếu ALB request time cao còn upstream thấp, xem thời gian đọc body request, ghi response, slow client, routing và các field edition hỗ trợ.
6. Với lỗi trước HTTP/TLS, access log ALB có thể **không tồn tại**; đừng kết luận không có request từ việc không thấy log.

Ví dụ đo `curl` từ một máy **được phép**:

~~~bash
curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 15 \
  --write-out 'status=%{http_code} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/api/orders'
~~~

Các giá trị `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer` và `time_total` là **mốc tích lũy từ đầu giao dịch curl**, không phải các đoạn độc lập để cộng lại. Muốn tính thời gian giữa hai giai đoạn, lấy **hiệu hai mốc phù hợp**; `time_appconnect` thường bao gồm kết nối TCP và TLS cho HTTPS.

Không dùng `curl -k` để "chứng minh" kết nối an toàn. Nếu cần kiểm TLS, dùng cert chain/SNI đúng và không bỏ validation trong production.

### 11.2. VPC, AZ, NAT và đường mạng

Các triệu chứng nghiêng về network:

- Chỉ Pod của một node/AZ chậm.
- Thời gian TCP connect cao nhưng backend service time thấp.
- Retransmission, drops hoặc DNS timeout tăng.
- App từ ECS nội bộ nhanh nhưng từ Internet qua WAF/CDN chậm.
- Truy cập OSS/RDS dùng endpoint sai region hoặc đi đường public không cần thiết.

Đối chiếu **VPC, vSwitch, route tables, security groups, network ACLs, NAT, private endpoint**, đồng thời kiểm tra billing/egress và hành vi endpoint. Một security group chặn lưu lượng thường tạo timeout/refusal, không phải luôn tạo latency chậm ổn định; phân biệt theo TCP evidence.

Không tự mở `0.0.0.0/0` hoặc thay route production để thử. Nếu thật sự cần packet capture, phải có phê duyệt, phạm vi nhỏ và che payload nhạy cảm.

### 11.3. ECS: saturation khác với average CPU

- Kiểm tra CPU theo **instance** và theo **process**, không chỉ average của scaling group.
- Đối chiếu network packets/throughput, disk I/O, file descriptors, TCP sockets, connection backlog.
- Xem ECS instance type có giới hạn network performance hoặc burst credits theo loại tính năng.
- Kiểm tra JVM GC, process thread states và kernel logs.
- Một instance chậm trong server group có thể làm p99 xấu nếu ALB vẫn phân phối một phần traffic tới nó.

Nếu chỉ một ECS có p99 cao, đừng vội tăng máy cho toàn scaling group; trước tiên so build/runtime/config và AZ placement của instance lỗi.

### 11.4. ACK: Pod, node, CPU throttling và scheduling

Với ACK:

- So Pod metrics theo `pod`, `node` và `topology.kubernetes.io/zone`.
- Xem Pod CPU throttling khi có cAdvisor/Prometheus metrics, CPU limits, memory limits, JVM max heap và Pod restarts.
- Kiểm tra node allocatable, taints, requests/limits, HPA/cluster autoscaler, pending Pods và thiếu Pod IP.
- Xác định một Deployment có Pod đang warm-up/cold start hoặc liveness probe gây restart loop.
- Dùng `topologySpreadConstraints` hoặc affinity theo thiết kế khi latency chỉ xảy ra tại một AZ, nhưng không tùy tiện chuyển Pod production trước khi biết nguyên nhân.

**Running/Ready không có nghĩa "đủ hiệu năng".** Health endpoint thường rất nhẹ, có thể xanh trong khi API thật bị đợi JDBC pool hoặc CPU throttling.

### 11.5. SAE: instance lifecycle và scaling

Với Serverless App Engine (SAE), ưu tiên:

- Application monitoring, change orders, instance health và deployment revision.
- Tỷ lệ request, latency, số instance, CPU/memory và autoscale timing.
- Java startup, runtime image/JDK, health path, VPC/vSwitch và kết nối dependency.
- So request tới instance mới warm-up với instance đang ổn định.
- Khi có RDS/Redis timeout, đối chiếu cấu hình mạng/role/secret theo môi trường SAE.

Không giả định có thể chạy mọi `kubectl` command như trên ACK; SAE là nền tảng quản lý khác. Thao tác chẩn đoán phải dùng console/API/runtime logs được SAE hỗ trợ.

### 11.6. OSS và Tair/Redis

**OSS:** theo dõi `GetObject`/`PutObject` latency, SDK retry, request size, multipart/concurrency, timeouts, region/endpoint, network route. Nếu object lớn, thời gian tải body có thể là nguyên nhân mà CPU Java vẫn thấp. Nếu presigned URL dùng từ browser, cần đo latency phía browser và kiểm tra CORS/TLS riêng; log Java có thể không chứa chính request download.

**Tair/Redis:** xem hit ratio, command latency, connections, slow log/hot key, failover và timeout. Một cache miss storm có thể kéo hàng nghìn request xuống RDS làm p99 tăng, dù Redis p95 không tăng đáng kể. Cần đo **cache hit/miss** trong ứng dụng, không chỉ thời gian một `GET`.

### 11.7. Message Queue và latency không đồng bộ

Với MQ, client có thể nhận HTTP 202 nhanh nhưng nghiệp vụ hoàn thành sau nhiều phút. Thay vì chỉ HTTP p95, đo:

- Queue backlog và **age of oldest message**.
- Thời điểm producer publish, broker accept, consumer start, consumer ack/commit.
- Số retry và DLQ, lỗi kết nối, tốc độ consumer.
- Tổng **event end-to-end latency** từ event được sinh tới khi tác dụng nghiệp vụ được xác nhận.

~~~text
event_latency
  = consumer_completed_at - event_created_at
queue_wait
  = consumer_started_at - message_enqueued_at
processing_time
  = consumer_completed_at - consumer_started_at
~~~

Nếu các timestamp được ghi trên máy khác nhau, cần clock synchronization và chuẩn hóa UTC. Nếu một message được retry nhiều lần, cần ghi attempt và event ID, không lấy timestamp lần retry mới như thời điểm event gốc.

## 12. Mẫu chẩn đoán theo tổ hợp metrics, logs và traces

| Quan sát metrics | ALB/SLS log | ARMS trace | Nhánh xử lý tiếp |
| --- | --- | --- | --- |
| p95 tăng, QPS ổn, CPU thấp | Upstream response cao ở nhiều backend | Hikari acquire cao, SQL thấp | Pool wait/transactions/concurrency |
| p95 tăng cùng RDS CPU/slow SQL | Request chậm trên route DB-heavy | SQL span cao | Query plan/index/locks, RDS capacity |
| p99 tăng chỉ ở một ECS/Pod | `upstream_addr` của một backend nổi bật | Spans Java chậm cục bộ | Node/Pod CPU throttling, GC, config, AZ |
| p95 client cao, ALB request nhanh | ALB log request bình thường | App server span nhanh | DNS/TLS/CDN/client/body size |
| 504 tăng khi QPS tăng | Upstream gần timeout | Nhiều retry downstream | Saturation, retry storm, timeout budget |
| Errors nhanh, p95 thành công tốt | 503/429 tăng | Circuit breaker fast-fail | SLI lỗi, capacity, dependency |
| API nhanh nhưng hàng đợi lâu | HTTP 202 nhanh | Producer nhanh, consumer spans chậm/missing | MQ backlog/consumer processing |
| Chỉ một route chậm sau deploy | URI/route tập trung | Business method mới có self-time cao | Code regression, algorithm, serialization |
| p95 tốt ở traces nhưng log xấu | ALB có nhiều request chậm | Chỉ ít traces do sampling | Sampling/trace completeness, đo toàn traffic |
| Metrics trống nhưng log vẫn có | SLS có request | ARMS application No Data | Agent/exporter/discovery, không coi app không hoạt động |

### 12.1. Ví dụ A — JDBC pool starvation

Giả sử:

~~~text
Baseline:
  /api/orders p95 = 320 ms
  Hikari pending = 0
Incident:
  /api/orders p95 = 3,100 ms
  ALB upstream p95 = 2,800 ms
  Hikari pending = 140
  Hikari active = max (20)
  RDS slow SQL: không tăng đáng kể
Trace:
  HTTP root = 3,100 ms
  Hikari acquire = 2,100 ms
  SELECT = 90 ms
~~~

**Kết luận có thể kiểm tra:** độ trễ lớn nằm **trước** SQL, ở việc chờ connection pool. Việc cần làm là xem transaction dài, leak, concurrency, số Pod, Hikari max và DB connection quota; **không** sửa index đầu tiên hoặc tăng connection pool không có giới hạn.

Mitigation có thể là giới hạn concurrency hoặc rollback code giữ transaction lâu, nếu tương thích dữ liệu. Kiểm chứng bằng Hikari pending giảm, p95 giảm và business success rate ổn định.

### 12.2. Ví dụ B — Một AZ gặp CPU throttling

~~~text
ALB p95 tổng: từ 300 ms -> 1,200 ms
Backend AZ A p95: 350 ms
Backend AZ B p95: 3,500 ms
ACK Pod CPU throttling ở AZ B: tăng cao
Traces ứng dụng: self-time cao ở các Pod B
RDS metrics: không đổi
~~~

**Giả thuyết:** CPU limits/placement/capacity tại AZ B gây chậm. Xác minh trên nhiều Pod, so requests/limits, node utilization, GC và release version. Nếu Pod B mới rollout version khác, code regression cũng là khả năng. Không đổi route production toàn bộ sang AZ A nếu AZ A không đủ capacity.

### 12.3. Ví dụ C — Cache stampede gây DB slowdown

~~~text
Tair hit ratio: 97% -> 50%
RDS read QPS: tăng 4 lần
RDS CPU/connection utilization: tăng
ALB upstream latency: tăng
Trace: cache miss -> nhiều JDBC SELECT dài
Deploy: thay cache key format trước incident
~~~

**Giả thuyết:** thay cache key làm miss hàng loạt và dồn tải xuống DB. Phân biệt với sự cố Redis bằng cache error metrics và log key-version. Mitigation có thể rollback key logic tương thích, bổ sung TTL jitter/single-flight/backpressure, không tắt cache vô điều kiện.

### 12.4. Ví dụ D — Body response lớn làm client chậm

~~~text
Browser total time: 5,000 ms
ALB request_time: 4,600 ms
ALB upstream_response_time: 180 ms
body_bytes_sent: lớn
Java root server span: 150 ms
Mobile network: tốc độ tải thấp
~~~

**Giả thuyết:** tải response/client transfer chiếm phần lớn thời gian. Xác minh read/write timing fields, response size, CDN/WAF, compression và điều kiện mạng thật. Không tăng CPU ECS hoặc pool RDS chỉ vì client thấy 5 giây.

### 12.5. Ví dụ E — Trace mất context sau xử lý async

~~~text
ALB request_time: 3.0 s
Root trace server span: 200 ms
Application log: task submitted, sau đó có timeout ở worker
Worker logs: không có trace_id
MQ queue age: tăng cao
~~~

**Giả thuyết:** request kích hoạt tác vụ async và latency nghiệp vụ nằm ngoài root HTTP span; context không propagate. Cần instrument consumer/worker, truyền trace context theo chuẩn và đo event end-to-end. Không tự suy rằng root span 200 ms nghĩa là người dùng hoàn thành nghiệp vụ trong 200 ms.

## 13. Kiểm chứng giả thuyết và tránh kết luận nhầm

### 13.1. Mẫu bằng chứng

| Bước | Giả thuyết | Nếu đúng thì thấy | Phép thử | Kết quả | Quyết định |
| --- | --- | --- | --- | --- | --- |
| 1 | DNS/TLS là bottleneck | Client connect/TLS time cao | `curl -w` và browser waterfall | ... | Giữ/bác bỏ |
| 2 | ALB forwarding chậm | Request vs upstream timing lệch | ALB/SLS fields | ... | Giữ/bác bỏ |
| 3 | Chậm chỉ trên Pod B | Backend/pod/AZ phân tán latency | Backend + Pod labels | ... | Giữ/bác bỏ |
| 4 | Hikari pool nghẽn | Pending cao, acquire span dài | ARMS + Micrometer | ... | Giữ/bác bỏ |
| 5 | SQL chậm | SQL span/slow query tăng | RDS/ARMS | ... | Giữ/bác bỏ |
| 6 | Đã giải quyết | p95 + error rate trở lại baseline | Synthetic request + metrics | ... | Nghiệm thu |

**Yêu cầu có ít nhất một giả thuyết bị bác bỏ bằng bằng chứng.** Nếu người trực chỉ ghi "RDS chậm vì Java báo timeout" thì đó là suy diễn, chưa phải chẩn đoán.

### 13.2. Ba nhầm lẫn đặc biệt nguy hiểm

1. **Correlation không tự chứng minh causation.** Latency tăng sau deploy không chứng minh deploy gây lỗi: có thể workload spike hoặc RDS maintenance xảy ra cùng lúc. So per-version A/B và phép thử phản chứng.
2. **Average không đại diện tail.** CPU average 25% có thể che một Pod bị throttling hoặc p99 mỗi 100 request. Đo theo instance, histogram và window.
3. **Trace sampling không đại diện toàn bộ traffic.** Nếu ARMS chỉ giữ những trace chậm, tính p95 từ traces đó sẽ sai. Dùng metrics từ toàn request population để tính SLI, traces để tìm path cụ thể.

### 13.3. Hành động khôi phục cần có căn cứ

| Mitigation | Khi phù hợp | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Dừng rollout/canary | Lỗi bắt đầu rõ theo release | Không xóa evidence phiên bản lỗi |
| Giảm traffic khỏi Pod/instance lỗi | Chỉ một backend chậm, có capacity dự phòng | Giảm replica có thể tạo overload |
| Rollback artifact | Có bản trước tương thích DB/schema và được duyệt | Không rollback mù quáng khi migration không tương thích |
| Bổ sung capacity | CPU/node saturation được xác nhận | Cold start, quota, DB connection storm |
| Thay đổi pool/timeout | Có metrics chứng minh và test tải | Tăng quá mức có thể làm dependency lỗi thêm |
| Bật circuit breaker/rate limit | Dependency quá tải, muốn bảo vệ hệ thống | Có thể giảm tỷ lệ request thành công; cần thông báo |
| Điều chỉnh cache | Cache stampede được xác nhận | Có thể gây stale data hoặc dồn tải DB |
| Query/index optimization | Slow SQL được tái hiện và có execution plan | Migration/index lock và ảnh hưởng dữ liệu |

Thao tác rủi ro cao cần change approval và phương án phục hồi; không chỉnh RAM, SG, whitelist, bucket ACL để điều tra latency khi chưa có bằng chứng network/permission.

## 14. Runbook khoanh vùng latency cho Spring Boot trên Alibaba Cloud

### 14.1. Điều kiện vào và quyền hạn

Runbook nên được kích hoạt khi một ngưỡng được phê duyệt bị vượt, ví dụ:

- p95 của `GET /api/orders` > 800 ms liên tục trong năm phút, **với số lượng mẫu đủ lớn**.
- HTTP 5xx vượt ngưỡng hoặc error budget bị tiêu thụ bất thường.
- Một nhóm người dùng báo hoàn thành giao dịch chậm, có request ID và timestamp.
- Queue age tăng dù HTTP producer vẫn phản hồi nhanh.

Trước khi hành động:

1. Xác định account, region, environment, ALB ID, ECS/ACK/SAE application và RDS instance liên quan.
2. Chốt incident ID và **time window UTC**.
3. Ghi rõ người on-call, quyền read-only, ai có thể phê duyệt rollback/scale/change.
4. Lấy baseline cùng route, method, status mix và traffic level.
5. Không thu thập raw request payload, credentials hoặc dữ liệu người dùng không cần thiết.

### 14.2. Runbook dạng cây (pseudocode)

~~~yaml
# PSEUDOCODE RUNBOOK, KHÔNG PHẢI TEMPLATE OOS CHẠY ĐƯỢC.
name: investigate-orders-api-latency
service: orders-api
environment: prod
entry:
  route: GET /api/orders
  symptom: "p95 > agreed SLO threshold"
  min_sample_count: "defined by service owner"
  time_window: "UTC start/end"
  incident_id: "INC-EXAMPLE"
read_only_steps:
  - check: "ALB QPS, 5xx, p95 and target health"
  - check: "ALB access logs: request_time, upstream_response_time, upstream_addr"
  - check: "ARMS slow versus normal traces for the same route"
  - check: "SLS application logs by trace_id / request_id"
  - check: "ECS/ACK/SAE host, pod and deployment metrics"
  - check: "Hikari pending, RDS SQL/connections, Tair/OSS/MQ metrics"
branch:
  - if: "Client slow, ALB request time normal"
    investigate: "client DNS/TLS/CDN/network/body transfer"
  - if: "ALB upstream high and JDBC acquire high"
    investigate: "Hikari pool, connection lifetime, long transaction"
  - if: "ALB upstream high and SQL span high"
    investigate: "RDS lock/slow SQL/IO/CPU"
  - if: "Only one backend/AZ high"
    investigate: "node/pod CPU/GC/route/release version"
  - if: "Traces missing"
    investigate: "agent, sampling, context, logs/index"
mitigation:
  approval: "incident commander/change approver"
  options:
    - "pause rollout"
    - "safe rollback or traffic shift"
    - "approved capacity/concurrency changes"
verification:
  - "external synthetic request with same route"
  - "p95, error rate, QPS, downstream pool return to baseline"
  - "read-only business test and data consistency"
  - "observe for an agreed stability window"
exit:
  - "write evidence, actual cause, action items and limitations"
~~~

### 14.3. Thứ tự kiểm tra trong 15 phút đầu

**Phút đầu: biết người dùng có còn phục vụ được không.** So actual 5xx, request success và p95 với SLO. Nếu có rủi ro dữ liệu hoặc lỗi toàn bộ production, kích hoạt incident commander trước khi profiling.

**Tiếp theo: xác định đường chậm.** So ALB client-facing và upstream fields, kiểm tra healthy backend, top routes/targets và xem có chỉ một AZ bị lỗi hay không.

**Sau đó: trace một request chậm và một request bình thường.** Tìm span hoặc khoảng chưa instrument chiếm critical path, xác minh bằng log cùng trace ID và metrics dependency.

**Chọn một giả thuyết ưu tiên**, dùng phép thử chỉ đọc để xác nhận/bác bỏ, rồi quyết định mitigation an toàn. Không tăng timeout, chỉnh DB pool và scale app đồng thời: làm vậy khó biết thay đổi nào thực sự giúp, thậm chí có thể tạo lỗi mới.

### 14.4. Tiêu chí kết thúc sự cố

Một incident latency được xem là phục hồi khi:

- Synthetic requests qua **đường người dùng** hoạt động và trả đúng kết quả.
- Error rate và p95/p99 của route quan trọng về mức chấp nhận trong **cửa sổ quan sát đủ mẫu**.
- Hikari/RDS/ACK/ALB/queue saturation không còn tiến triển xấu.
- Không có giao dịch ghi chưa được đối chiếu hoặc dữ liệu bị xử lý trùng.
- Đã ghi timeline, thay đổi được thực hiện, nguyên nhân đã chứng minh hoặc phần chưa chắc chắn, người chịu trách nhiệm follow-up.

Không đóng incident chỉ vì `systemctl` active, Pod Ready hoặc `curl localhost` có HTTP 200.

## 15. Bài thực hành: dựng delay và khoanh vùng bằng metrics–logs–traces

### 15.1. Mô hình lab

Một **sandbox** với ứng dụng Spring Boot `latency-demo` trên ECS hoặc ACK; có thể thay ALB bằng HTTP gateway lab nếu thiếu ngân sách. Kết nối telemetry:

- **ALB** bật access logging tới SLS khi có thể.
- **Spring Boot** có Actuator/Micrometer và ARMS Java agent hoặc OpenTelemetry exporter được cấu hình đúng.
- **SLS** nhận application logs có `trace_id`, `span_id`, `service`, `route`, `latency_ms`.
- **CloudMonitor/ARMS** hiển thị request rate, p95, errors và resource utilization.
- **RDS sandbox** hoặc dependency mock mô phỏng delay; không cần dùng database production.
- Tạo request load với tốc độ giới hạn và quyền lab, không bắn vào public API thật.

**Chi phí:** ALB, ECS/ACK, RDS, ARMS, SLS và network đều có thể phát sinh phí. Đặt budget/retention nhỏ cho lab, giới hạn thời gian và xóa tài nguyên test sau khi hoàn thành.

### 15.2. Tạo hai đường request khác nhau

Ví dụ một controller demo **chỉ chạy trong sandbox**:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public final class DemoLatencyController {

    @GetMapping("/lab/quick")
    public String quick() {
        return "ok";
    }

    @GetMapping("/lab/slow")
    public String slow(@RequestParam(defaultValue = "500") long delayMs)
            throws InterruptedException {
        // Giới hạn để tránh tạo sleep vô hạn.
        long boundedDelay = Math.max(0, Math.min(delayMs, 2000));
        Thread.sleep(boundedDelay);
        return "ok";
    }
}
~~~

`Thread.sleep` trong HTTP handler **chỉ để tạo thời gian chờ có kiểm soát trong lab**. Không copy endpoint này vào production vì nó chiếm servlet threads và có thể gây từ chối dịch vụ khi bị gọi nhiều lần.

Để minh họa một **dependency span thực** thay vì chỉ self-time, có thể tạo một service mock ở cổng khác rồi gọi qua HTTP client đã được agent instrument hoặc tự tạo span custom như mục 8.3; ghi rõ đây là mock, không phải RDS thật.

### 15.3. Sinh tải kiểm soát

Thực hiện vài lần GET đơn lẻ, sau đó chạy một công cụ load test có rate limit (k6, JMeter hoặc tương đương do tổ chức cho phép) trên **endpoint sandbox**. Chọn hai tình huống:

| Case | Request | Kỳ vọng |
| --- | --- | --- |
| Baseline | `GET /lab/quick` | p50/p95 thấp, ít errors |
| Injected latency | `GET /lab/slow?delayMs=700` | p95 tăng khoảng mức delay khi chưa có queue |
| Tail latency | 95% quick, 5% slow | p95/p99 có thể khác nhau, phụ thuộc số mẫu/estimator |
| High concurrency quá khả năng (lab giới hạn) | Số concurrent tăng có kiểm soát | Có thể thấy thread/queue saturation và error rate |

Không sử dụng số `700 ms` làm quy chuẩn vì network, JVM, cold-start và telemetry overhead cũng ảnh hưởng kết quả. Khi dừng load generator, đợi metrics windows ổn định.

### 15.4. Thu metrics và logs

1. Ghi baseline QPS, success rate, p50/p95/p99 và CPU cho `/lab/quick`.
2. Chạy `/lab/slow`, xem ALB `request_time` và `upstream_response_time` (đơn vị giây).
3. Trong SLS Logstore đúng, tìm các requests theo `request_uri` và time window.
4. Dùng `approx_percentile` để so p95 của hai route và số request.
5. Kiểm tra application log có `trace_id` và `latency_ms` không.
6. So runtime metrics: CPU có thể **không tăng tương ứng** với sleep; thread utilization có thể thay đổi.

### 15.5. Thu traces và so normal/slow

1. Mở **ARMS Trace Explorer** đúng application/region/time range.
2. Lọc `/lab/slow`, duration > 500 ms hoặc ngưỡng tương ứng.
3. Chọn một trace và ghi parent/server span duration.
4. Nếu sleep không được instrument riêng, thấy root span dài nhưng child spans ngắn; giải thích **khoảng chưa có span**, không tự suy ra CPU work.
5. Nếu mock HTTP dependency có span, đọc span duration và xác định critical path.
6. Tìm application log qua trace ID trong SLS.
7. So trace với ALB access log cùng thời điểm và request ID nếu truyền được; ghi mọi thiếu khớp từ sampling.

### 15.6. Kiểm thử nhánh khác bằng bằng chứng giả lập

Để không gây lỗi thật trên production, chuẩn bị các telemetry case sau:

**Case Hikari:** app p95 3.1 giây, pool acquire 2.1 giây, SQL 90 ms, pending 140. Chọn nhánh pool, không nhánh query index.

**Case ALB/client:** client 5 giây, upstream 180 ms, body lớn. Chọn nhánh client/gateway/response transfer, không sửa RDS.

**Case ACK:** một AZ p95 4 giây và có CPU throttling trên Pod, các AZ khác bình thường. Chọn nhánh Pod/node/release và capacity.

**Case missing trace:** SLS có request chậm nhưng ARMS không có trace. Kiểm tra agent/sampling/context trước khi tuyên bố request không đi qua service.

### 15.7. Bảng bằng chứng nghiệm thu

| Tiêu chí | Bằng chứng cần nộp |
| --- | --- |
| Latency được định nghĩa | User-facing vs ALB vs app vs dependency, đơn vị |
| Baseline và thời gian | UTC window, route, method, sample count |
| Metrics đủ | p50/p95/p99, QPS, errors, saturation trước/trong/sau |
| ALB/SLS logs | `request_time`, `upstream_response_time`, backend/URI khi có |
| Trace Explorer | Slow/normal trace, critical path và sampling note |
| Correlation | Trace ID hoặc cách nối request log với trace có bằng chứng |
| Giả thuyết | Ít nhất một giả thuyết được **bác bỏ** |
| Mitigation | Chỉ thao tác sandbox hoặc phê duyệt, ghi trước/sau |
| Post-verification | p95/error rate trở lại mức chấp nhận |
| An toàn | Không có token/password/PII, không chỉnh production |

### 15.8. Gợi ý báo cáo kết quả

~~~text
Lab: latency-demo
Time: UTC time window
Entry route: /lab/slow
Request count: N
Baseline p95: ... ms
During p95: ... ms
Recovered p95: ... ms
ALB request_time p95: ... s
ALB upstream_response_time p95: ... s
ARMS critical path: ...
Top suspect: ...
Rejected hypotheses: ...
SLS logstore/time/index: ...
Sampling and missing span notes: ...
Mitigation: ...
Verification: ...
Owner and next action: ...
~~~

Không điền số giả tưởng rồi ghi "đã đo". Nếu dùng dataset mẫu, nhãn phải là **số minh họa**; nếu chạy lab thực mới báo số từ dashboard/logs.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách đúng |
| --- | --- | --- |
| Dùng average latency thay p95/p99 | Che nhóm request tail | Xem histogram và số mẫu |
| Cộng p95 của Java, RDS, Redis | Sai thống kê, bỏ qua parallel spans | Đo end-to-end per request và critical path |
| Cộng thời lượng parent+child spans | Double-count thời gian | Xem nesting, overlap và self-time |
| Coi CPU thấp nghĩa là không nghẽn | Bỏ sót pool wait, I/O, lock, queue | Saturation và trace spans |
| Coi ALB `request_time` gồm DNS/TLS từ client | Định vị sai đoạn chậm | So phạm vi đo từng hop |
| Nhầm đơn vị giây của ALB với mili giây | Sai số 1000 lần | Chuẩn hóa units trong dashboard/report |
| Dùng p95 từ tập slow traces có chọn lọc | Chệch phân phối toàn traffic | Dùng metrics/logs population đầy đủ |
| Chỉ xem một Pod/zone | Bỏ sót backend skew | Phân tích theo instance/AZ/version |
| Không ghi release SHA | Không phân biệt regression | Gắn `service.version` an toàn |
| Ghi `customerId` làm metric label | Cardinality cao, phí lớn và rủi ro dữ liệu | Dùng route template, group labels ít giá trị |
| Không thiết lập SLS index | Field query không ra đúng dữ liệu | Kiểm tra field-level index và ingestion |
| Đọc absence of logs là absence of request | Bỏ sót TLS failure/sampling | Kiểm logging, packet/network/client |
| Double instrumentation Java | Traces trùng, tăng chi phí | Chọn agent/exporter phù hợp và kiểm thử |
| Mất trace context ở async | Không thấy critical path | Propagate W3C context/message headers |
| Tăng timeout ngay khi thấy 504 | Giam thread và kéo dài sự cố | Đo root cause, giới hạn deadline |
| Tăng Hikari pool không xét RDS | Cạn max_connections | Capacity toàn cụm = replicas × pool |
| Restart JVM trước khi thu evidence | Mất thread state/trace context | Thu logs/metrics/diagnostic an toàn trước |
| Fix chỉ bằng localhost health | Người dùng vẫn chậm qua ALB | Synthetic request từ client path |
| Quên tính chi phí telemetry | SLS/ARMS tốn phí, retention không phù hợp | Sampling, index, retention, budget |
| Log request body hoặc signed URL | Lộ secret/PII | Redact và giữ quyền tối thiểu |

## 17. Checklist điều tra latency production

- [ ] Có incident ID, user impact, SLO, route/method, thời điểm UTC.
- [ ] Có baseline và window trong sự cố với request count đủ.
- [ ] Đo cả **latency, traffic, errors, saturation**, tránh chỉ xem CPU.
- [ ] Dùng p50/p95/p99 đúng, không cộng percentiles hay average per-instance p95.
- [ ] So client timings với ALB request/upstream times, chuẩn hóa đơn vị.
- [ ] Kiểm tra ALB access logs đã bật và Logstore/index có dữ liệu.
- [ ] Lọc theo route, status, backend, release/region/AZ khi đủ dữ liệu.
- [ ] Đã chọn slow trace và normal trace cùng population.
- [ ] Có trace_id, span_id, request_id liên kết log/trace đúng context.
- [ ] Đã xác định critical path, self-time và khoảng chưa instrument.
- [ ] Đối chiếu Hikari/DB, JVM/GC, ACK/SAE/ECS, OSS/Redis/MQ theo nhánh.
- [ ] Ghi rõ sampling, ingestion delay và dữ liệu không đủ kết luận.
- [ ] Có ít nhất một phép thử **bác bỏ** giả thuyết yếu.
- [ ] Mitigation/rollback có phê duyệt, không nới security để đo latency.
- [ ] Sau fix đo external endpoint, p95/errors/QPS và dependency health.
- [ ] Timeline, root cause, giới hạn bằng chứng, action items đã được lưu.
- [ ] Telemetry retention/chi phí và xử lý PII được xem xét.

## 18. Câu hỏi tự kiểm tra

1. Metrics, logs và traces trả lời ba loại câu hỏi khác nhau nào khi API Java chậm?
2. Khi ALB `request_time=2.4` còn log Java `latency_ms=2400`, có được nói ALB chậm gấp nghìn lần không?
3. Tại sao không thể cộng p95 của JDBC và p95 Redis để có p95 HTTP?
4. CPU 20%, Hikari pending 140 và SQL execution 30 ms gợi ý điều gì?
5. Backend `upstream_response_time` thấp nhưng client total cao, nên điều tra lớp nào?
6. Vì sao p99 với 20 request không đáng tin bằng p99 với vài chục nghìn request?
7. Khi ARMS có nhiều slow traces, có thể dùng chúng để tính p95 toàn bộ requests không?
8. Trace root 2.8 giây nhưng tổng child spans 0.2 giây chứng minh thời gian còn lại là CPU không?
9. Vì sao không nên dùng raw path chứa user ID làm metric label?
10. SLS không tìm được một request chậm; các khả năng nào phải kiểm tra trước khi kết luận nó không tồn tại?
11. So sánh p95 của các Pod ở hai AZ cần đối chiếu thêm điều kiện nào?
12. Khi RDS failover, vì sao latency tăng dù DB instance đã trở lại healthy?
13. Vì sao `Thread.sleep` trong HTTP controller chỉ phù hợp lab, không phù hợp production?
14. Lúc một request tạo đơn timeout, vì sao retry không có idempotency key có rủi ro?
15. HTTP producer trả 202 nhanh, nhưng consumer mất 3 phút: phải đo thêm latency gì?
16. Sau mitigation, chỉ thấy CPU giảm và Pod Ready đã đủ đóng incident chưa?
17. Tính năng ARMS log analysis liên kết SLS có tự thu application logs cho bạn không?
18. Dữ liệu ALB từ trước khi enable access logs có thể tra lại chỉ bằng cách bật logging hôm nay không?

**Gợi ý trả lời:** (1) Metrics: xu hướng; logs: sự kiện; traces: path request. (2) Không, ALB giây, Java mili giây. (3) Percentiles không cộng và spans có thể chồng lấp. (4) Pool acquisition/connection bị giữ, chưa chắc SQL chậm. (5) Client/TLS/CDN/network/transfer. (6) Tail ít mẫu dễ nhiễu. (7) Không nếu selection/sampling bị lệch. (8) Không, có thể chờ queue/lock/IO hoặc thiếu instrumentation. (9) Cardinality, chi phí và PII. (10) Logging enabled, field index, time, Logstore, pre-HTTP error, sampling. (11) Cùng route/status/traffic/release/payload. (12) JDBC connections cần reconnect và pool/retry có thể nghẽn. (13) Giữ servlet thread và dễ gây quá tải. (14) Giao dịch có thể đã commit. (15) Event end-to-end, queue wait và consumer processing. (16) Chưa; cần p95/error rate và request nghiệp vụ từ client path. (17) Không, phải cấu hình collector/Logstore. (18) Không.

## 19. Tài liệu tham khảo

Nguồn chính thức dưới đây là điểm tra cứu về API/edition/phiên bản. Kiểm tra cấu hình theo **Alibaba Cloud region, ALB edition, ARMS agent version và Spring Boot version** trước khi dùng trong production:

1. [Alibaba Cloud — ALB access logs](https://www.alibabacloud.com/help/en/slb/application-load-balancer/access-logs): đơn vị `request_time`/`upstream_response_time`, field, SLS và giới hạn logs.
2. [Alibaba Cloud — ALB FAQ về latency](https://www.alibabacloud.com/help/en/slb/application-load-balancer/support/faq-about-alb): so client-facing và upstream latency.
3. [Alibaba Cloud — ARMS Trace Explorer](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/call-chain-analysis): lọc traces chậm, phân tích theo thời lượng và đặc trưng.
4. [Alibaba Cloud — ARMS Query traces](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/query-traces): request/interface snapshots và trace detail.
5. [Alibaba Cloud — ARMS log analysis](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/log-analysis): kết hợp business logs trong SLS với trace ID.
6. [Alibaba Cloud — ARMS traces và SLS logs](https://www.alibabacloud.com/help/en/arms/application-monitoring/use-cases/identify-business-exceptions-by-analyzing-traces-and-logs): liên kết log với call chain.
7. [Alibaba Cloud — Custom OpenTelemetry Java instrumentation](https://www.alibabacloud.com/help/en/arms/application-monitoring/use-cases/use-opentelemetry-sdk-for-java-to-manually-instrument-applications): custom spans và trace context.
8. [Alibaba Cloud — ARMS Arthas Diagnostics](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/arthas-diagnostics): phân tích Java methods trong môi trường được kiểm soát.
9. [Alibaba Cloud — SLS approximate functions](https://www.alibabacloud.com/help/en/sls/approximate-functions): `approx_percentile` và percentile query.
10. [Alibaba Cloud — SLS create indexes](https://www.alibabacloud.com/help/en/sls/create-indexes): field-level index và dữ liệu ingest.
11. [Alibaba Cloud — CloudMonitor](https://www.alibabacloud.com/help/en/cms/): metrics và alarms theo sản phẩm.
12. [Alibaba Cloud — ARMS product documentation](https://www.alibabacloud.com/help/en/arms/): Application Monitoring và tracing.
13. [Alibaba Cloud — ApsaraDB RDS](https://www.alibabacloud.com/help/en/rds/): connections, slow SQL, failover và giám sát.
14. [Alibaba Cloud — Container Service for Kubernetes (ACK)](https://www.alibabacloud.com/help/en/ack/): Pod, node, networking và resource metrics.
15. [Alibaba Cloud — Serverless App Engine (SAE)](https://www.alibabacloud.com/help/en/sae/): application lifecycle và monitoring.
16. [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation, metrics và tracing.
17. [OpenTelemetry — Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/): W3C trace context giữa service/async.
18. [Micrometer — Histograms and percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): percentile ở backend monitoring và giới hạn aggregation.
