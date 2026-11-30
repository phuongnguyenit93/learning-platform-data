# Đo độ trễ, tỷ lệ lỗi và tốc độ tải lên hoặc tải xuống

> **Chương:** Quan sát hệ thống
> **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Phạm vi:** Xây dựng observability cho Sonatype Nexus Repository từ góc nhìn client, reverse proxy, request logs, metrics và upstream; đo latency, error rate, request/byte throughput cho download/upload và biến dữ liệu thành dashboard, alert, SLI/SLO.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:
1. Phân biệt usage metrics, health checks và performance metrics.
2. Xác định điểm đo latency từ client, ingress, Nexus và upstream.
3. Tính request rate, error rate và latency percentiles.
4. Đo tốc độ download/upload theo bytes và thời gian, có phân biệt hướng truyền.
5. Thu thập Prometheus metrics và Nexus request/outbound logs theo đúng version.
6. Thiết kế dashboard để phân biệt lỗi client, Nexus, reverse proxy, storage và upstream.
7. Đặt alert theo SLI/SLO, tránh cảnh báo dựa trên một mẫu nhỏ.
8. Thực hiện bài lab đo tải Maven/npm/Docker và diễn giải kết quả.

**Nguyên tắc:** đo bằng request thực tế và bytes thực tế. Tổng request trong Usage Center không phải số lần download; p95 latency không thể suy ra từ average; throughput của một HTTP response không đại diện toàn bộ tốc độ một package/image nhiều request.

## 2. Mô hình quan sát end-to-end

Latency một lần tải artifact có thể đi qua nhiều lớp:

```mermaid
flowchart LR
    C[Client / CI runner] --> P[DNS / TLS / Reverse proxy]
    P --> N[Nexus Repository request handling]
    N --> B[Blob store / database / cache]
    N --> U[Upstream proxy repository]
    U --> R[Remote registry/repository]
    N --> P --> C
    M[Prometheus / log collector] -. scrape .-> N
    M -. collect .-> P
    M -. collect .-> C
```

Trong luồng cache hit, Nexus có thể phục vụ từ blob store mà không gọi upstream. Cache miss cần outbound fetch và có thể bị chi phối bởi DNS, outbound proxy, TLS, upstream latency hoặc rate limit. Upload hosted thường không đi tới upstream nhưng phụ thuộc request body, validation, blob store và metadata/database.

### 2.1. Các góc nhìn đo

| Điểm đo | Đại lượng | Trả lời câu hỏi |
| --- | --- | --- |
| Client | End-to-end elapsed time, bytes received/sent, retry | Người dùng/CI thực sự chờ bao lâu? |
| Reverse proxy/LB | Request duration, upstream duration, request/response size, status | Thời gian nằm ở ingress hay upstream? |
| Nexus request log | HTTP status, bytes sent, total response time, user/client metadata | Nexus xử lý request mất bao lâu? |
| Nexus outbound log | Remote status, bytes sent/received, response time | Proxy fetch từ upstream mất bao lâu? |
| Prometheus/JMX metrics | JVM, process, connector, repository/system metrics tùy version | Có nghẽn tài nguyên hoặc xu hướng hệ thống không? |
| Storage/database | I/O latency, throughput, queue, connection pool | Đọc/ghi blob hay database có bị nghẽn? |

Không cộng các duration một cách máy móc: một số lớp đo bao gồm thời gian của lớp bên trong. Ví dụ reverse proxy total duration có thể bao gồm toàn bộ thời gian Nexus xử lý request.

## 3. Định nghĩa SLI và công thức

### 3.1. Request rate

Request rate là số HTTP requests mỗi giây trong một cửa sổ thời gian:

\[
RPS = \frac{\text{Số request trong cửa sổ}}{\text{Số giây của cửa sổ}}
\]

Ví dụ 12.000 request trong 5 phút:

\[
RPS = \frac{12000}{300} = 40
\]

Một lần `docker pull` có thể tạo nhiều request: token challenge, manifest, blob và retry. Vì vậy RPS không tương đương số package/image download.

### 3.2. Error rate

Định nghĩa error phải phù hợp với SLI và client semantics. Có thể bắt đầu với:

\[
Error\ Rate = \frac{\text{Số response lỗi}}{\text{Tổng request}} \times 100\%
\]

Không mặc định mọi 4xx là lỗi Nexus:

| Status | Diễn giải thường gặp | Đưa vào server error SLI? |
| --- | --- | --- |
| 2xx | Thành công | Không |
| 3xx | Redirect | Theo dõi riêng, không mặc định lỗi |
| 400 | Request/client config sai | Thường tách khỏi server failure |
| 401/403 | Authentication/authorization | Tách riêng; có thể là lỗi người dùng hoặc cấu hình |
| 404 | Resource/path không tồn tại hoặc behavior che quyền | Phân loại theo endpoint |
| 408/429 | Timeout/rate limiting | Theo dõi riêng theo mục tiêu dịch vụ |
| 5xx | Server/proxy/upstream failure | Thường tính vào availability/error SLI |

Đối với consumer experience, có thể định nghĩa failed artifact operation gồm các request khiến package install/pull thất bại, kể cả 401 do secret hết hạn. Đối với Nexus server reliability, nên tách client auth/config errors khỏi 5xx. Ghi rõ denominator, status classes và excluded routes.

### 3.3. Latency percentiles

Latency là thời gian từ lúc request bắt đầu đến khi response hoàn tất theo điểm đo đã chọn. Theo dõi p50, p90, p95 và p99 thay vì chỉ average:

- p50 mô tả request điển hình;
- p95 cho thấy phần chậm của đa số request;
- p99 làm lộ tail latency, nhưng nhạy với traffic nhỏ;
- max hữu ích để điều tra nhưng không ổn định làm SLO.

Percentile phải tính từ phân phối observations trong cùng cửa sổ/nhóm. Không lấy trung bình p95 từ nhiều node hoặc nhiều phút để ra p95 toàn cụm; cần histogram buckets hoặc raw samples phù hợp.

### 3.4. Download throughput

\[
Download\ throughput = \frac{\text{Số bytes response}}{\text{Elapsed seconds}}
\]

Đơn vị thường dùng MB/s hoặc MiB/s. Ghi rõ decimal (MB = 10^6 bytes) hay binary (MiB = 2^20 bytes). Đo ở client phản ánh end-to-end delivery; đo `bytes sent` ở request log phản ánh response body bytes mà Nexus ghi nhận theo semantics của logger.

### 3.5. Upload throughput

\[
Upload\ throughput = \frac{\text{Số bytes request body}}{\text{Elapsed seconds}}
\]

Để đo upload, cần request body size/received bytes và thời gian upload. Nexus `request.log` có thể ghi response bytes sent và duration; đừng giả định field đó là upload body size. Dùng reverse proxy/LB access log hoặc client instrumentation có request size/upload duration, rồi correlate với Nexus log bằng request ID, URI và timestamp.

### 3.6. Tách cache hit và cache miss

Đối với proxy repository, đo riêng:

- Cache hit: component đã có trong Nexus, không cần lấy upstream;
- Cache miss: Nexus phải fetch upstream;
- Upstream error/timeout: remote không phục vụ được;
- Revalidation/metadata: request kiểm tra metadata/ETag có thể không truyền toàn bộ artifact.

Nếu gộp các nhóm, một upstream chậm có thể làm latency dashboard tăng dù cache-hit latency bình thường.

## 4. Nexus metrics endpoint và Prometheus

Nexus Repository có thể export metrics ở định dạng Prometheus. Endpoint phụ thuộc version:

| Nexus version | Prometheus metrics path |
| --- | --- |
| Trước 3.81.0 | `/service/metrics/prometheus` |
| 3.81.0 trở lên | `/service/rest/metrics/prometheus` |

Endpoint yêu cầu privilege `nx-metrics-all` theo tài liệu Prometheus hiện hành. Tài liệu Support cũng mô tả `/service/rest/metrics/*` yêu cầu administrator hoặc user có `nx-metrics-all`. Cấp riêng scrape identity với đúng quyền metrics; không dùng admin token cho Prometheus.

### 4.1. Ví dụ scrape config

Ví dụ dưới đây dùng endpoint Nexus 3.81+; thay hostname/port/auth theo deployment:

```yaml
scrape_configs:
  - job_name: nexus
    metrics_path: /service/rest/metrics/prometheus
    scheme: https
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - nexus.example.internal
    basic_auth:
      username: prometheus-scraper
      password_file: /etc/prometheus/secrets/nexus-metrics-password
```

Đây là ví dụ cơ bản. Trong production, nên dùng secret management của Prometheus/secret file mount, kiểm tra TLS CA, không để password trong config được commit và bảo đảm endpoint metrics không public.

### 4.2. Kiểm tra endpoint thủ công

```bash
curl --fail --silent --show-error \
  --user "$NEXUS_METRICS_USER:$NEXUS_METRICS_PASSWORD" \
  https://nexus.example.internal/service/rest/metrics/prometheus
```

Ví dụ dùng Basic auth để minh họa. Authentication scheme có thể khác theo cấu hình. Không bật shell tracing hoặc lưu output có secret.

### 4.3. JSON metrics và status endpoints

Support documentation hiện ghi Nexus 3.81+ có các endpoint metrics:

| Endpoint | Mục đích | Quyền |
| --- | --- | --- |
| `/service/rest/metrics/data` | JSON formatted metric data | Admin hoặc `nx-metrics-all` / metrics permission theo version |
| `/service/rest/metrics/ping` | Kiểm tra HTTP connector còn sống | Metrics permission |
| `/service/rest/metrics/threads` | Chụp thread dump | Metrics permission; thao tác nhạy cảm, bảo vệ chặt |
| `/service/rest/metrics/prometheus` | Metrics Prometheus | Metrics permission |

Trước 3.81, path dùng prefix `/service/metrics/*`. Status endpoints `/service/rest/v1/status` và `/status/writable` có lịch sử hỗ trợ riêng; `/status/check` yêu cầu authentication với quyền thích hợp và có thể trả 200 dù một số checks thất bại. Đọc mô tả endpoint của version đang chạy, không chỉ dựa status code.

Không scrape thread dump liên tục. Thread dump là dữ liệu chẩn đoán có thể chứa thông tin nội bộ và tạo tải.

### 4.4. Metrics có sẵn không đồng nghĩa đã có mọi SLI

Prometheus endpoint có thể expose JVM, process, connector và Nexus metrics tùy release. Không giả định mọi bản Nexus cung cấp histogram HTTP request latency hoặc upload bytes với cùng tên metric. Trước khi viết PromQL:

1. Scrape một sample từ instance.
2. Xem metric names, type (counter/gauge/histogram) và labels.
3. Ghi version/edition.
4. Kiểm tra cardinality và labels có chứa username/path không.
5. Chỉ dùng `rate()` cho counter.
6. Nếu thiếu request histogram, thu latency từ reverse proxy/request logs hoặc instrument client.

Không bịa metric name dựa trên tên dashboard khác phiên bản.

## 5. Request logs: nguồn chi tiết cho latency và throughput

Sonatype lưu log trong `$data-dir/log/`. Các log quan trọng:

| Log | Dữ liệu chính | Dùng để |
| --- | --- | --- |
| `request.log` | Inbound HTTP request: timestamp, client IP, authenticated user, user-agent, status, bytes sent, total response time | Latency/error/response bytes theo request |
| `outbound-request.log` | Outbound HTTP: time, user, method, URL, status, bytes sent/received, response time, thread ID | Proxy fetch và upstream performance |
| `nexus.log` | Startup/shutdown, application activity, warning, error, debug | Correlate lỗi application |
| `tasks/*.log` | Log riêng của scheduled/system tasks | Cleanup, compact, repair và background task |
| `audit.log` | Login, permission changes và sensitive operational events khi auditing bật | Security/administrative event |
| `jvm.log` | JVM stdout/stderr và thread dumps khi được trigger | Chẩn đoán JVM |

### 5.1. Inbound request log

`request.log` là nguồn quan trọng để đo performance HTTP repository endpoint. Log có thông tin response status, bytes sent và total response time cùng user/client metadata. Có thể tổng hợp theo:

- Repository path/format;
- HTTP method và status class;
- User hoặc service identity (đảm bảo privacy);
- Client subnet/user-agent;
- Time bucket;
- Response bytes;
- Response duration.

Field layout có thể thay đổi theo version/logging configuration. Đọc parser theo format thực tế, không giả định cột cố định.

### 5.2. Outbound request log

`outbound-request.log` được giới thiệu từ Nexus 3.59.0 theo tài liệu Support. Log này cho biết Nexus gọi remote URL nào, status, bytes sent/received và response time. Mặc định tài liệu hiện hành nêu log rotate hàng ngày và giữ lịch sử 90 ngày; xác minh retention/config tại instance.

Dùng log này để phân biệt:

- Remote chậm;
- Outbound proxy chậm hoặc trả lỗi;
- TLS/DNS/connectivity failure;
- Remote rate limiting;
- Request gửi tới host ngoài dự kiến.

Không bật verbose request/response logging ở mức cao lâu dài nếu chưa đánh giá dữ liệu nhạy cảm và log volume.

### 5.3. Correlation

Để ghép một request inbound với outbound fetch:

1. Đồng bộ NTP trên client, proxy, Nexus và collector.
2. Ghi timestamp với timezone rõ.
3. Dùng request ID/correlation header nếu reverse proxy và logging có hỗ trợ.
4. Đối chiếu thread ID/URI/host và khoảng thời gian.
5. Mask credential/query token trong log tập trung.

Không phải mọi version có correlation ID xuyên suốt. Khi thiếu ID, dùng timestamp, endpoint, client identity, URI và thread information cẩn trọng.

### 5.4. Log Viewer

Nexus UI có Log Viewer trong Settings → Logs. Tài liệu Sonatype nêu user có `nx-all` privilege có thể xem log qua UI; trong HA deployment, Log Viewer không có sẵn trong UI và log được lưu riêng từng node. Với HA, cần thu log từ từng node/volume vào hệ thống tập trung.

## 6. Dashboard: latency, error rate và throughput

### 6.1. Dashboard cấp dịch vụ

Dashboard tổng quan nên có:

| Panel | Metric/SLI | Nhóm |
| --- | --- | --- |
| Request rate | Requests/s | Inbound |
| 5xx error rate | 5xx / total requests | Inbound |
| 4xx breakdown | 401, 403, 404, 429 | Client/auth/rate |
| Latency | p50/p95/p99 | Inbound |
| Download throughput | Response bytes/s và per-download MB/s | Inbound |
| Upload throughput | Request bytes/s và per-upload MB/s | Inbound |
| Upstream latency | Outbound response time p95 | Outbound |
| Upstream error rate | Outbound 4xx/5xx/connect errors | Outbound |
| JVM | Heap, GC, threads, CPU | Runtime |
| Storage | Blob I/O latency/throughput/capacity | Data |
| Task health | Duration, failure, last successful run | Background |

Phân tách theo repository format/type khi cần. Không đưa username, full package path hoặc arbitrary URL làm Prometheus labels nếu tạo cardinality cao; các dimension chi tiết phù hợp log analytics hơn.

### 6.2. Dashboard theo client experience

Với Maven/npm/Docker, hiển thị:

- Resolve/pull/install duration;
- Số request trong một package operation;
- Bytes transferred;
- Cache hit/miss nếu log/metrics hỗ trợ;
- Retry và timeout;
- HTTP status cuối cùng của operation.

Đo ở client giúp phát hiện vấn đề mà server request log không thể hiểu trọn vẹn, ví dụ Maven resolve gồm hàng trăm metadata/POM/JAR requests hoặc Docker pull gồm nhiều manifest/layer requests.

### 6.3. Tính latency percentiles từ histogram

Nếu scrape metrics có histogram HTTP duration (xác nhận metric name trước), PromQL dạng tổng quát:

```promql
histogram_quantile(
  0.95,
  sum by (le) (rate(<http_request_duration_seconds_bucket>[5m]))
)
```

`<http_request_duration_seconds_bucket>` là placeholder. Thay bằng histogram metric có thật trên instance hoặc instrument từ reverse proxy. Không chạy nguyên văn với placeholder.

### 6.4. Request rate và error ratio

Với counter request có labels status/method/repository, công thức tổng quát:

```promql
sum(rate(<http_requests_total>[5m]))
```

Error ratio cho 5xx:

```promql
sum(rate(<http_requests_total>{status=~"5.."}[5m]))
/
sum(rate(<http_requests_total>[5m]))
```

Đây là template. Nếu request log được export qua Loki/Elastic thay vì Prometheus, dùng query tương ứng trên log metrics. Chuẩn hóa status label và loại trừ health checks/static UI requests nếu SLI không tính chúng.

### 6.5. Throughput

Với byte counter:

```promql
sum(rate(<nexus_response_bytes_total>[5m]))
```

Với upload body bytes, cần metric/proxy log có request bytes received:

```promql
sum(rate(<http_request_body_bytes_total>[5m]))
```

Metric trong dấu `<...>` là placeholder, không phải tên metric Nexus đảm bảo có sẵn. Nếu chưa có byte counters, tính từ request/proxy logs hoặc client telemetry.

## 7. Đo tốc độ download

### 7.1. Theo từng response

Client nên ghi:

- Start timestamp và end timestamp;
- HTTP status;
- Total bytes thực nhận;
- Retry count;
- URL/repository/format;
- Cache state nếu biết;
- Client environment và network zone.

Per-response throughput:

\[
MB/s = \frac{\text{bytes received}}{\text{duration in seconds} \times 10^6}
\]

Ví dụ client tải 250 MiB trong 5 giây:

\[
250 \times 2^{20} / 5 / 10^6 \approx 52.4\ MB/s
\]

### 7.2. Package operation gồm nhiều requests

Maven dependency resolve và Docker image pull thường gồm nhiều HTTP requests. Đo operation-level throughput bằng tổng bytes nhận chia cho thời gian toàn bộ operation, không cộng các per-request throughput.

Ví dụ Docker image 1.2 GiB tải trong 40 giây:

\[
1.2 \times 2^{30} / 40 \approx 32.2\ MiB/s
\]

Đây là throughput hiệu dụng phía client; có thể thấp hơn tổng tốc độ các layer do request overlap, retries, decompression, disk write và network contention.

### 7.3. Log bytes sent

`request.log` ghi bytes sent theo semantics của inbound HTTP logger. Với download response, đây là chỉ số hữu ích để ước lượng bytes server gửi. Đối chiếu với client bytes để nhận diện abort/partial transfer và proxy buffering. Không dùng một response với status 200 làm bằng chứng toàn bộ file đã được client lưu thành công.

## 8. Đo tốc độ upload

### 8.1. Client-side measurement

Đo thời gian bắt đầu gửi body đến khi nhận kết quả hoàn tất. Ghi bytes được gửi, request ID, response status và retry. Client instrumentation là cách rõ nhất để tính upload operation throughput.

### 8.2. Reverse proxy access log

Nếu reverse proxy đứng trước Nexus, cấu hình log fields tương ứng:

- Request body bytes hoặc request length;
- Response bytes;
- Request duration;
- Upstream response time;
- Status và upstream status;
- Request ID;
- Client source và route.

Tên field phụ thuộc NGINX/Envoy/HAProxy/load balancer. Kiểm tra semantics: `$request_length` có thể gồm request line/header/body, không phải body bytes thuần; nếu cần body-only, dùng field/telemetry chính xác của proxy.

### 8.3. Upload có thể bị chi phối bởi gì?

- Client uplink/network;
- Reverse proxy body size limit, buffering và timeout;
- TLS encryption và CPU;
- Nexus request processing và format validation;
- Blob store write latency/throughput;
- Database metadata transaction;
- Concurrent upload và thread pools;
- Antivirus/content scanning hoặc lifecycle integration nếu nằm trong path.

Phân biệt client-to-proxy duration với proxy-to-Nexus upstream duration để xác định bottleneck.

## 9. Usage Metrics không phải performance SLI

Nexus Usage Center hiển thị component/request usage tùy Community/Pro edition. Các usage metrics được cập nhật theo chu kỳ, không phải real-time performance dashboard:

- Một số request counts chỉ đếm HTTP requests tới `/repository/*`;
- Một download component có thể tạo nhiều request;
- Metadata, Docker token/manifest lookup, upload và browse cũng làm tăng request count;
- Một số số liệu cập nhật theo giờ, monthly request metrics theo ngày;
- Usage Center dùng cho quy mô/entitlement review, không thay thế latency/error/throughput monitoring.

Nexus Repository Cloud có egress/storage usage metrics; đó là tổng lượng dữ liệu theo tháng và dung lượng lưu trữ, không phải instantaneous MB/s.

## 10. SLO và cảnh báo

### 10.1. Chọn SLO theo loại operation

Không dùng một latency target cho cả health endpoint, Maven metadata, JAR lớn và Docker multi-layer pull. Ví dụ SLO nội bộ có thể tách:

| SLI | Mục tiêu ví dụ để thảo luận | Lưu ý |
| --- | --- | --- |
| Repository read availability | 99.9% successful eligible requests trong 30 ngày | Loại client errors có chủ đích nếu policy xác định |
| Download latency | p95 dưới ngưỡng theo repository/size class | So sánh cùng nhóm kích thước |
| Upload latency | p95 dưới ngưỡng theo artifact size class | Tách validation/storage time |
| 5xx error rate | Dưới ngưỡng trong cửa sổ 5 phút | Cần minimum request volume |
| Upstream proxy health | Outbound success/latency theo remote | Cache hit không kiểm chứng upstream |

Con số mục tiêu cần đo baseline và thống nhất với consumer teams; bảng không phải SLA Sonatype.

### 10.2. Alert gợi ý

- 5xx rate vượt threshold liên tục trong nhiều cửa sổ;
- p95/p99 latency tăng đồng thời với request volume;
- Download throughput giảm ở client nhưng Nexus response bytes/duration ổn định (gợi ý network/client bottleneck);
- Upstream error/latency tăng trong khi cache-hit requests bình thường;
- JVM heap/GC/threads gần giới hạn;
- Blob store latency/capacity bất thường;
- Request timeout/429 tăng;
- Task cleanup/compact kéo dài hoặc fail;
- Certificate sắp hết hạn.

Alert cần có minimum traffic, `for` duration, runbook link và owner. Tránh alert trên một request thất bại hoặc một p99 không có đủ sample.

### 10.3. Error budget

Với SLO availability 99.9%, error budget trong 30 ngày xấp xỉ 0.1% tổng eligible operations. Theo dõi burn rate ở cửa sổ ngắn và dài để ưu tiên reliability work. Định nghĩa eligible operation và user-visible failure trước khi tính.

## 11. Chẩn đoán theo tín hiệu

| Quan sát | Khả năng | Hướng kiểm tra |
| --- | --- | --- |
| Client latency cao, Nexus request duration thấp | DNS/TLS/network/client disk/proxy buffering | Client trace, ingress duration, network metrics |
| Reverse proxy upstream time cao, Nexus time cao | Nexus/storage/database/runtime | Nexus logs, JVM, blob/database metrics |
| Inbound latency tăng, outbound latency tăng | Upstream/downstream registry chậm | `outbound-request.log`, proxy status, remote health |
| Cache hit tốt, cache miss chậm | Upstream hoặc egress | DNS, TLS trust, outbound proxy, remote rate limit |
| 5xx tăng, RPS bình thường | Regression/dependency/storage/runtime | `nexus.log`, request log, task logs |
| 401/403 tăng | Credentials, token rotation, role changes | Auth logs, CI secrets, audit log |
| Upload chậm, download bình thường | Blob store writes, request body limits, client uplink | Proxy request size/upstream time, storage write metrics |
| Download chậm ở một format | Connector/routing/remote metadata/cache | Repository-specific request logs and client trace |
| Latency tăng khi cleanup/compact | Background I/O contention | `tasks/*.log`, storage I/O, task schedule |
| HA node lệch latency | Node/network/load balancer/storage path | Per-node logs/metrics, LB routing and data layer |

### 11.1. Ví dụ cache miss chậm

1. Client request qua group.
2. Request log cho thấy endpoint proxy và response duration cao.
3. Outbound log có cùng khoảng thời gian, remote response chậm/timeout.
4. Blob store không phải bottleneck trong cùng thời gian.
5. Kết luận vấn đề thuộc upstream/egress, không phải toàn bộ Nexus request handling.

### 11.2. Ví dụ upload chậm

1. Client đo upload 800 MiB mất 90 giây.
2. Reverse proxy ghi request length và upstream time cao.
3. Nexus response status 201 nhưng tổng duration cao.
4. Storage telemetry ghi write latency tăng cùng lúc.
5. Kiểm tra blob store throughput, concurrent uploads, proxy buffering và I/O queue.

Không kết luận storage là nguyên nhân chỉ từ một triệu chứng; cần tương quan theo thời gian và cùng request.

## 12. Thực hành: đo latency, error rate và throughput

### Điều kiện lab

- Nexus Repository lab/staging;
- Prometheus và Grafana hoặc log analytics;
- Scrape identity có `nx-metrics-all`/metrics read privilege;
- Một Maven/npm/Docker client;
- Một hosted và một proxy/group repository;
- Có thể xem `$data-dir/log/request.log`, `outbound-request.log` và Nexus logs;
- Test artifacts kích thước nhỏ/vừa/lớn không chứa dữ liệu nhạy cảm.

### Bước A — Thu baseline

1. Ghi Nexus version/edition và node topology.
2. Lấy Prometheus metrics endpoint theo version.
3. Lưu metric names/types và xác nhận scrape target UP.
4. Thu request.log và outbound-request.log trong thời gian baseline.
5. Ghi JVM/storage/network baseline.

### Bước B — Đo download cache hit

1. Dùng client tải một artifact đã có trong hosted/proxy cache.
2. Ghi start/end, bytes và status.
3. Lặp lại nhiều lần với cùng client/network.
4. Tính p50/p95 và MB/s từ client samples.
5. Đối chiếu request.log và Nexus metrics.

### Bước C — Đo cache miss

1. Chọn dependency test chưa có trong proxy cache.
2. Tải qua Nexus proxy.
3. Đối chiếu inbound request với outbound-request.log.
4. Ghi remote status, bytes received và response time.
5. Tải lại lần hai để so cache hit.

### Bước D — Đo upload

1. Publish artifact test có kích thước được ghi rõ vào hosted.
2. Ghi client upload bytes/duration.
3. Thu proxy request length/body bytes và upstream time.
4. Đối chiếu Nexus request.log status/duration.
5. Kiểm tra component/asset có được lưu và checksum khớp.

### Bước E — Tạo một lỗi có kiểm soát

1. Dùng identity read-only thử publish vào hosted lab.
2. Ghi 401/403 và Nexus audit/request logs.
3. Không tính auth denial là Nexus 5xx failure.
4. Dùng test endpoint/upstream lab không khả dụng nếu được phép để quan sát 5xx/outbound error.
5. Khôi phục cấu hình và xác nhận lỗi biến mất.

### Bước F — Dashboard và alert

1. Tạo panels RPS, status classes và latency percentiles.
2. Tạo upload/download throughput riêng.
3. Phân biệt cache hit/miss và upstream response time.
4. Thiết lập alert có threshold, duration, min traffic và owner.
5. Gắn dashboard/runbook vào release/operations documentation.

### Phiếu nghiệm thu

| Hạng mục | Kết quả | Evidence |
| --- | --- | --- |
| Prometheus scrape | PASS/FAIL | Target status/scrape sample |
| Metrics version path | PASS/FAIL | Nexus version and endpoint |
| Request log parsing | PASS/FAIL | Sample with status/bytes/duration |
| Outbound log correlation | PASS/FAIL/NA | Remote request sample |
| Download p95/throughput | PASS/FAIL | Client measurement set |
| Upload p95/throughput | PASS/FAIL | Client/proxy measurement |
| Error classification | PASS/FAIL | 4xx/5xx test |
| Dashboard | PASS/FAIL | Panel screenshot/link |
| Alerts | PASS/FAIL | Rule evaluation evidence |

**Tiêu chí đạt:** đo được latency distribution, request error ratio, download và upload throughput; phân biệt cache hit/miss và inbound/outbound; metric names/path khớp version; 4xx/5xx được phân loại; dashboard có runbook.

## 13. Best practices và giới hạn

- Scrape metrics qua private management/monitoring network; không expose metrics endpoint public.
- Dùng dedicated metrics identity, chỉ cấp quyền đọc metrics.
- Không dùng admin credential trong Prometheus.
- Giữ log tập trung với timestamp/timezone đồng bộ.
- Tránh label cardinality cao từ username, package path, request ID hoặc arbitrary URL.
- Sampling/retention phù hợp volume; bảo vệ request logs vì có thể chứa path/user/IP.
- Không bật debug logging lâu dài trên production nếu chưa đánh giá overhead.
- Đo operation ở client cho Maven/npm/Docker thay vì coi mỗi HTTP request là một download.
- Phân tách upload body bytes và response bytes.
- So sánh cùng size class và cùng network zone.
- Theo dõi theo node trong HA; không gom log của một node rồi suy cho toàn cluster.
- Kiểm tra metrics schema sau upgrade Nexus.

## 14. Tài liệu tham khảo

Đối chiếu theo Nexus Repository version và deployment model đang chạy:

1. [Sonatype — Prometheus](https://help.sonatype.com/en/prometheus.html): Prometheus metrics endpoint, path change ở Nexus 3.81 và `nx-metrics-all` privilege.
2. [Sonatype — Logging](https://help.sonatype.com/en/logging.html): `request.log`, `outbound-request.log`, `nexus.log`, task/audit logs và Log Viewer.
3. [Sonatype Support — System Status and Metrics REST API](https://support.sonatype.com/hc/en-us/articles/226254487-System-Status-and-Metrics-REST-API-for-Sonatype-Nexus-Repository): status và metrics endpoints theo version.
4. [Sonatype — Service Metrics Data API](https://help.sonatype.com/en/service-metrics-data-api.html): JSON usage metrics và privilege.
5. [Sonatype — Usage Metrics](https://help.sonatype.com/en/usage-metrics.html): cách tính request/component usage và giới hạn diễn giải.
6. [Sonatype — Usage Center](https://help.sonatype.com/en/usage-center.html): usage/scale metrics và Community/Pro distinctions.
7. [Sonatype Support — Debug Outbound HTTP Requests](https://support.sonatype.com/hc/en-us/articles/115015441707-How-to-Debug-Outbound-HTTP-Requests-in-Repository-3): outbound request log từ 3.59.0 và cách chẩn đoán upstream.
8. [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): percentile calculation và histogram aggregation.

## 15. Tổng kết

Đo latency, error rate và throughput cho Nexus cần kết hợp client telemetry, reverse proxy, Nexus request/outbound logs và Prometheus metrics. Request log cho biết status, bytes sent và response duration; outbound-request log giúp đo upstream; Prometheus giúp quan sát runtime/system metrics. Endpoint Prometheus đổi ở Nexus 3.81, và scrape identity cần quyền metrics riêng.

Đừng nhầm Usage Center với performance SLI: request count không phải download count, average không thay p95, response bytes không phải upload body bytes và một Docker pull không phải một HTTP request. Đo operation ở client, correlate với logs, tách cache hit/miss và dùng dashboard/alerts theo persona và repository. Khi định nghĩa rõ denominator, status classes, percentile window và byte direction, nhóm vận hành có thể xác định bottleneck ở client, ingress, Nexus, storage hay upstream và hành động dựa trên bằng chứng.
