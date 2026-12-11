# Đặt cảnh báo theo timeout, lỗi kết nối và độ trễ của hệ thống phụ thuộc

Một hệ thống đặt hàng có thể vẫn trả HTTP `200 OK` ở endpoint của chính mình nhưng dành 4,8 giây trong tổng 5 giây để chờ Payment API. Lúc lưu lượng thấp, lỗi chỉ xuất hiện dưới dạng vài lần timeout. Khi lưu lượng tăng, các kết nối chờ lấy từ pool, request bị retry, worker xếp hàng và toàn bộ hệ thống bị ảnh hưởng. Nếu chỉ đặt cảnh báo “CPU cao” hoặc “tỷ lệ HTTP 500 của ứng dụng”, nhóm vận hành có thể nhận ra sự cố **sau khi khách hàng đã gặp độ trễ**.

Bài học thuộc chương **Quan sát lời gọi**, module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Module tập trung thiết kế HTTP client đáng tin cậy: URI, headers, phương thức, response, authentication, timeout, retry, connection pooling, xử lý lỗi, quan sát và kiểm thử mạng bất thường trên JDK `HttpClient`, Spring `RestClient`/`WebClient`. Ở đây, mục tiêu cụ thể là xây dựng **cảnh báo hành động được** cho timeout, kết nối thất bại và độ trễ của từng dịch vụ HTTP phụ thuộc — thay vì chỉ thu thập logs và metrics rồi hy vọng người trực hệ thống tự phát hiện.

> **Nguyên tắc:** Cảnh báo phải mô tả tác động đến một **nghiệp vụ hoặc SLO cụ thể**, có mẫu số lưu lượng, thời gian quan sát, ngưỡng có căn cứ và người chịu trách nhiệm. Timeout/connection error/latency là những tín hiệu khác nhau; không được trộn chúng thành một nhãn `UNKNOWN_ERROR` hoặc lấy HTTP 5xx làm đại diện cho mọi lỗi mạng.

Tên endpoint, hệ thống, ngưỡng và ví dụ Prometheus trong bài là **minh họa**. Trước khi áp dụng thật, hãy đo baseline, kiểm tra tên metric/labels mà phiên bản Micrometer/Spring/Reactor Netty đang xuất, và điều chỉnh theo SLA của provider cùng SLO của sản phẩm.

## 1. Ta đang cảnh báo điều gì?

Một cuộc gọi outbound HTTP có thể gặp một trong ba nhóm triệu chứng:

| Nhóm triệu chứng | Quan sát điển hình | Ý nghĩa thực tế |
| --- | --- | --- |
| **Timeout** | `HttpTimeoutException`, connect timeout, response timeout, read idle timeout, deadline exceeded | Một phase/request không hoàn tất trong thời hạn đã đặt |
| **Lỗi kết nối** | DNS resolution error, `ConnectException`, TLS handshake failure, connection reset/EOF, pool acquisition timeout | Không thiết lập/duy trì được kênh giao tiếp đáng tin |
| **Độ trễ cao** | p95/p99 latency tăng, queue/pool pending tăng, retry kéo dài end-to-end duration | Gọi vẫn có thể thành công nhưng đã chậm hoặc sắp timeout |

Ngoài ba nhóm chính, cần đo **HTTP response status**: `429`, `502`, `503` và `504` có thể phản ánh rate limit hay lỗi upstream dù client **đã nhận được một HTTP response**. Ngược lại, DNS error thường **không có HTTP status**. Vì vậy metric `status=500` không thể được gán thay cho lỗi không nhận được response.

### Cảnh báo phải có mục tiêu hành động

Một alert tốt trả lời đủ năm câu hỏi:

1. **Ai bị ảnh hưởng?** Endpoint nghiệp vụ nào, tenant nào theo phạm vi cho phép, luồng thanh toán hay danh mục sản phẩm?
2. **Phụ thuộc nào có vấn đề?** Payment API, Inventory API, CRM, token service, proxy hay DNS nội bộ?
3. **Tác động hiện tại là gì?** Tỷ lệ thất bại logic, p95/p99 vượt thời hạn, backlog hay suy giảm một optional enrichment?
4. **Bằng chứng nào?** Số requests trong cửa sổ, tỷ lệ lỗi, histogram, saturation, trace/error class.
5. **Ai làm gì?** On-call owner, dashboard, runbook, cách giảm tải, rollback hoặc liên hệ provider.

Một cảnh báo “connection error detected” mỗi khi xuất hiện một lỗi DNS đơn lẻ có thể tạo hàng trăm notifications vô ích. Một cảnh báo “Payment provider connection errors 28% trong 10 phút, ảnh hưởng 680 attempts, order checkout SLO bị vi phạm, owner integration-oncall” hữu ích hơn nhiều.

## 2. Vòng đời HTTP request: timeout phát sinh ở phase nào?

Thời gian của một logical outbound call không phải chỉ là thời gian server xử lý request. Có thể bao gồm:

```mermaid
flowchart LR
    A["Caller bắt đầu logical operation"] --> B["Chờ connection pool / queue"]
    B --> C["DNS resolution"]
    C --> D["TCP connect"]
    D --> E["TLS handshake"]
    E --> F["Write request headers/body"]
    F --> G["Chờ response headers / first byte"]
    G --> H["Đọc response body + decode"]
    H --> I["Map/validate domain response"]
    I --> J["Hoàn thành operation / retry/reconcile"]
```

Một kết nối có sẵn trong pool có thể **bỏ qua DNS/TCP/TLS của attempt này**, nhưng logical call vẫn có thể chậm do pool acquire, server response, body read hoặc parse. HTTP/2 có thể multiplex nhiều streams trên một connection; không được dùng “số TCP connections” làm đại diện duy nhất cho “số HTTP requests đang chạy”.

### Taxonomy lỗi có ích cho cảnh báo

| Phase / loại lỗi | Dấu hiệu | Cần phân biệt |
| --- | --- | --- |
| **Pool acquire timeout** | Không mượn được connection/stream trong thời hạn | Saturation nội bộ hoặc provider chậm giữ slots; không nhất thiết DNS lỗi |
| **DNS error** | Không phân giải được hostname; ví dụ `UnknownHostException` | DNS config/cache/resolver, sai hostname; không có response status |
| **TCP connect refused** | `ConnectException: Connection refused` | Endpoint/port/listener/firewall, load balancer; khác connect timeout |
| **Connect timeout** | TCP connection không được thiết lập kịp | Route/firewall/packet loss; khác response timeout |
| **TLS handshake/certificate** | `SSLHandshakeException`, trust/hostname mismatch | Cert expiry/chain/SNI/proxy; thường không khắc phục bằng retry liên tục |
| **Write timeout/error** | Không gửi request body đủ hoặc socket đóng | Với POST có side effect, remote outcome có thể UNKNOWN |
| **Response header timeout** | Request đã gửi, không nhận headers kịp | Provider chậm, queue/load; không chứng minh chưa xử lý |
| **Read/idle timeout** | Body đang đọc rồi ngừng truyền quá lâu | Có thể đã nhận `200`, nhưng payload chưa đầy đủ |
| **Total deadline exceeded** | Toàn operation hết ngân sách, gồm retries/backoff | Là vấn đề ở tầng business orchestration, không nhất thiết là một network timeout |
| **Connection reset/EOF** | Socket bị đóng đột ngột, mất phản hồi hoặc body bị cắt | Với write HTTP, side effect có thể đã xảy ra |
| **HTTP 408/429/504** | Nhận được response HTTP từ server/proxy | Không đồng nhất với exception client timeout; phải xét contract và Retry-After |
| **Cancelled by caller** | Request/publisher bị hủy | Có thể là hành vi bình thường do user rời màn hình, không tự tính provider failure |

**Một exception type chưa chắc xác định chính xác phase.** Cùng kiểu `IOException` có thể được ném khi connect, read body, proxy reset hoặc JSON parsing wrapper. Ưu tiên labels từ API/transport phase và error cause được phân loại rõ; không regex `exception.getMessage()` để tạo metric labels.

### Bảng trạng thái nên có

```text
result:
  success
  http_4xx_expected
  http_4xx_unexpected
  http_429
  http_5xx
  connect_timeout
  response_timeout
  read_timeout
  total_deadline
  pool_acquire_timeout
  dns_error
  connect_error
  tls_error
  connection_reset
  cancelled
  contract_error
  unknown_error
```

Đây là một **danh mục minh họa**. Trong Prometheus, số lượng giá trị của label result cần **bị giới hạn và quản trị**. Không đặt exception message, exception class tùy ý, raw path hoặc user ID thành label. Tên hạng mục có thể giảm bớt khi số dependencies lớn, nhưng tránh hợp nhất `timeout` và `http_5xx` nếu hai nhóm có runbook khác nhau.

## 3. Đơn vị đo: HTTP attempt, logical operation và tác động người dùng

Một lần khách hàng nhấn “Đặt hàng” có thể tạo:
- một HTTP attempt tới Payment API thành công;
- hoặc attempt 1 timeout, attempt 2 trả `503`, attempt 3 trả `201`;
- hoặc một attempt bị cancel vì caller deadline hết;
- hoặc đã gửi POST nhưng mất response nên outcome nghiệp vụ vẫn `UNKNOWN`.

Nếu chỉ nhìn metric HTTP **attempts**, nhóm vận hành có thể thấy tỷ lệ thành công 1/3 trong khi operation cuối đã hoàn thành. Ngược lại, tỷ lệ operation cuối thành công có thể tạm đẹp nhờ retries nhưng latency và tải provider đã tăng gấp ba.

### Hai tầng metric phải tách

| Tầng | Counter/timer | Dùng để |
| --- | --- | --- |
| **Attempt-level** | Một kết quả của **mỗi HTTP request attempt** | Phát hiện DNS/TLS/pool/connect/read lỗi, upstream status, saturation |
| **Operation-level** | Một kết quả cuối của **một logical business call** sau retry/fallback/reconciliation | Đo SLO tác động lên caller: thành công, failed, pending, deadline |
| **Route-level ingress** | HTTP API của chính ứng dụng | Liên hệ downstream issues với trải nghiệm người dùng |
| **Dependency health** | Synthetic check, TLS expiry, rate limit quota | Phát hiện sớm khi ít traffic |

Ví dụ:

```text
checkout operation O-42:
   payment attempt 1 -> response_timeout
   payment attempt 2 -> http_503
   payment attempt 3 -> success
Result:
   outbound attempts: 3
   connection/timeouts: 1
   HTTP 503: 1
   logical operation: success
   extra latency/backoff: 1.4 s
   provider request amplification: 3x
```

Tỷ lệ lỗi attempts = 2/3; tỷ lệ lỗi logical operation = 0/1. **Cả hai đều hữu ích nhưng trả lời câu hỏi khác nhau.** Không dùng numerator attempt failures chia cho denominator operations: có thể cho tỷ lệ vượt 100%.

Với POST có side effect, một transport timeout không phải `payment_failed`. Metrics có thể dùng `attempt_result="response_timeout"` và `operation_outcome="unknown"` cho đến khi reconciliation xác nhận. Alert “Payment failure” không được suy ra trực tiếp từ mọi `IOException`.

### Denominator và traffic gating

Giả sử Inventory API có 2 calls trong 5 phút và 1 timeout: tỷ lệ timeout 50% nghe rất nghiêm trọng nhưng **mẫu quá nhỏ** để kết luận provider-wide outage. Trong khi đó Payment API có 100.000 calls/5 phút với 1% timeout là **1.000 request bị ảnh hưởng**.

Cần giữ cả:
- số requests tuyệt đối trong cửa sổ;
- tỷ lệ lỗi trên tổng requests có cùng tập định nghĩa;
- độ dài cửa sổ quan sát;
- tính quan trọng và ngân sách lỗi của workflow.

Một source rất ít traffic cần **synthetic probe hoặc long-window count**, không mặc định tắt cảnh báo chỉ vì thiếu samples.

## 4. Phân biệt latency client thấy và latency của provider

Độ trễ HTTP là một đại lượng phụ thuộc **điểm bắt đầu/kết thúc đo**:

| Metric | Bắt đầu → kết thúc | Cần lưu ý |
| --- | --- | --- |
| `pool.acquire.duration` | Bắt đầu chờ slot → nhận slot | Đo saturation của chính client |
| `connect.duration` | Tạo connection → connect xong | Bỏ qua nếu reuse connection |
| `tls.handshake.duration` | TLS start → handshake xong | Không phải per-request trên keep-alive |
| `time_to_first_byte` | Request gửi → có response byte đầu | Chưa tính đọc body |
| `http.attempt.duration` | Bắt đầu attempt → response body được xử lý/đóng theo contract | Với streaming có thể rất dài |
| `http.headers.duration` | Bắt đầu attempt → response headers | Nếu dừng timer khi có headers sẽ đánh giá thiếu body |
| `logical.operation.duration` | Bắt đầu nghiệp vụ → thành công/fail/UNKNOWN theo policy | Bao gồm attempts, queue, backoff, fallback, mapping |
| `business.sla.duration` | User action → đáp ứng nghiệp vụ hữu dụng | Bao gồm cả ingress, DB, HTTP, serialize/UI phần liên quan |

Nếu dùng `HttpResponse.BodyHandlers.ofInputStream()`, `HttpClient.send()` có thể trả về **trước khi ứng dụng đọc hết body**. Dừng timer ngay sau `send()` sẽ báo latency tốt hơn thực tế nếu provider truyền body chậm. Ngược lại, download stream 2 GiB phải có SLO throughput/time riêng, không đo bằng cùng threshold với GET JSON 2 KiB.

### Histogram thay vì trung bình đơn thuần

Giả sử 99 requests mất 60 ms, một request mất 8 giây:

- Mean latency ≈ 139 ms.
- P95 ≈ 60 ms.
- P99 có thể phụ thuộc thuật toán định nghĩa percentile, nhưng long tail vẫn có thể tác động một người dùng.
- Request chậm 8 giây đã vượt một deadline 2 giây nghiêm trọng dù mean trông ổn.

Không dùng mean latency làm cảnh báo duy nhất. Theo SLO, có thể đo:
- tỷ lệ requests **vượt 1 giây** (threshold SLI);
- p95/p99 latency theo histograms;
- timeout tỷ lệ và absolute counts;
- latency của logical operations để thấy ảnh hưởng retries.

**P95 không đủ thể hiện một sự cố hiếm nhưng nghiêm trọng**, và một p99 không có đủ samples dễ dao động. Ưu tiên phân phối/histogram, traffic gating, multi-window burn-rate; xem thêm raw traces cho cases cực trị.

### Histogram buckets và phép tính percentile

Prometheus histogram time series có các series `..._bucket{le="..."}`, `..._count` và `..._sum`. `histogram_quantile(0.95, ...)` ước lượng p95 từ buckets, **không phải phép đo chính xác từng request**. Chọn bucket boundaries gần SLO thresholds (ví dụ 0.1, 0.25, 0.5, 1, 2, 5 giây) để đo đúng tỷ lệ vượt ngưỡng; một histogram có buckets quá thưa có thể báo p95 sai lệch.

Không lấy trung bình các p95 của từng instance rồi gọi là p95 toàn cụm. Phải cộng **bucket rates** theo `le` trước, rồi mới áp `histogram_quantile`. Nếu dùng native histograms, hàm/query khác đôi chút; các ví dụ bên dưới dùng **classic histograms**.

### Latency threshold phải theo dependency và operation

Một service token exchange kỳ vọng 100 ms không nên dùng cùng ngưỡng với một API xuất báo cáo 30 giây. Có thể phân nhóm:

| Dependency / endpoint group | Ý nghĩa | Minh họa ngưỡng SLO |
| --- | --- | --- |
| Payment authorization | Critical synchronous | 99% logical operations dưới 2 s |
| Inventory lookup | Synchronous enrichment | 95% attempts dưới 500 ms |
| CRM search | Read-only | 95% dưới 1.5 s |
| Bulk export | Batch/streaming | Deadline 2 phút, throughput/size cap, không dùng p95 của GET JSON |
| Async job submission | Accepted, chưa hoàn tất | Time-to-accept riêng với time-to-business-completion |

Các giá trị trên chỉ là **ví dụ**, phải xác minh bằng baseline và business SLA. Nếu endpoint chung có hai modes kích thước response khác nhau, tách low-cardinality `operation` label hoặc định nghĩa SLO riêng để không so khập khiễng.


## 5. SLI, SLO và error budget trước khi đặt ngưỡng

Một **SLI** (Service Level Indicator) là đại lượng đo được, ví dụ tỷ lệ logical payment operations hoàn tất đúng hợp đồng và đúng deadline. **SLO** (Service Level Objective) là mục tiêu của SLI trong một cửa sổ, ví dụ 99,9% trong 30 ngày. **Error budget** là phần sai lệch cho phép so với mục tiêu. Các giá trị này khác với SLA pháp lý của provider.

Giả sử:

```text
Payment authorization SLO: 99.9% eligible logical operations
                           succeed within 2 seconds
Measurement window:        rolling 30 days
Error budget:              1 - 0.999 = 0.001 = 0.1%
Bad operation:
   - terminal FAILED, or
   - exceeded 2-second useful-response deadline, or
   - unresolved UNKNOWN when business deadline has passed
Excluded (by explicitly published eligibility policy):
   - caller sent invalid payload / lacked permissions,
   - requests cancelled before attempting provider for user reasons
```

**Eligibility phải được định nghĩa trước khi đo**, không tùy tiện bỏ các request khó ra khỏi mẫu để SLO đẹp hơn. Nếu user nhận `202 Accepted` mà nghiệp vụ mong “đã thanh toán”, không được tính `202` là completed success cho business SLO; có thể đo **time-to-accept** và **time-to-payment-confirmation** thành hai SLIs.

### Công thức tỉ lệ lỗi

\[
\text{errorRate}(W)=
\frac{\text{eligible logical operations failed or over deadline in window }W}
     {\text{all eligible logical operations in window }W}
\]

Với SLO 99,9%, error budget fraction `B = 0.001`. Tốc độ tiêu thụ ngân sách (burn rate):

\[
\text{burnRate}(W)=\frac{\text{errorRate}(W)}{B}
\]

Ví dụ trong cửa sổ gần nhất, 2% eligible operations thất bại:

\[
\text{burnRate}=\frac{0.02}{0.001}=20
\]

Nếu duy trì trong 1 giờ, tỷ lệ này tiêu thụ khoảng `20 / 720 ≈ 2.78%` ngân sách lỗi 30 ngày (30 ngày = 720 giờ), giả định lưu lượng/eligibility có cấu trúc ổn định. Đây là **ước lượng theo thời gian và error budget model**, không phải phần trăm khách hàng bị ảnh hưởng của toàn tháng.

### Multi-window, multi-burn-rate

Một cấu hình khởi điểm thường dùng các cặp cửa sổ:

| Burn rate | Cửa sổ dài | Cửa sổ ngắn | Mức tiêu thụ budget 30 ngày nếu duy trì ở rate đó trong cửa sổ dài |
| --- | --- | --- | --- |
| 14,4× | 1 giờ | 5 phút | Khoảng 2% ngân sách |
| 6× | 6 giờ | 30 phút | Khoảng 5% ngân sách |
| 1× | 3 ngày | 6 giờ | Khoảng 10% ngân sách |

Các cặp trên là **minh họa mô hình theo thời gian** cho 30-day SLO và không bảo đảm phù hợp từng workload. Đặt điều kiện **cả cửa sổ dài và ngắn** cùng vượt threshold giúp phát hiện sự cố đang diễn ra, giảm alert “dư âm” sau sự cố đã hết.

Với low-volume dependency, việc gắn 14,4× burn rate trên 5 phút có thể quá nhạy hoặc không đủ mẫu. Thay bằng event count, synthetic probes, long window, hoặc business impact alerts.

### Khi nào alert theo SLO, khi nào theo triệu chứng?

- **Page on-call** khi user/business SLO đang bị tiêu thụ nhanh hoặc critical path không thể tiếp tục.
- **Warning/ticket** khi p95 latency tăng hoặc DNS/connect error xuất hiện nhưng fallback/retry giữ trải nghiệm người dùng trong SLO.
- **Preemptive alert** khi pool pending hoặc connection saturation tăng, ngay cả khi hiện tại ít HTTP errors, vì đây là dấu hiệu sắp gặp deadline.
- **Security alert** cho cert invalid, unapproved origin hoặc auth misconfiguration; không được che bằng SLO paging suppression.
- **Synthetic failure** cho API critical rất ít lưu lượng, nơi error-rate denominator không đủ.

Không buộc tất cả alert phải là SLO burn-rate: một TLS certificate sắp hết hạn cần alert theo **thời gian hiệu lực cert**, không đợi người dùng bắt đầu thất bại.

## 6. Thiết kế ngưỡng cảnh báo: tỉ lệ, số tuyệt đối, cửa sổ và mức ưu tiên

Một rule production tối thiểu nên chứa:

```yaml
name: Payment outbound timeout rate
signal: ratio(timeout_attempts / total_attempts)
dimension: payment provider, stable operation
short_window: 5m
long_window: 30m
threshold: 3%       # ví dụ, phải calibrate theo baseline/SLO
minimum_samples: 50 # tránh 1 lỗi/2 requests gây page
severity: warning
owner: integration-oncall
runbook: https://runbooks.example/payments/outbound-timeouts
```

Đây là **mẫu đặc tả alert**, không phải PrometheusRule CRD hay Prometheus syntax đầy đủ. Threshold phải được điều chỉnh theo traffic, provider SLAs, retry behavior, business criticality và các incidents quá khứ.

### Ma trận cảnh báo gợi ý

| Tín hiệu | Điều kiện ví dụ | Mức | Hành động |
| --- | --- | --- | --- |
| Payment logical operation SLO burn | 14,4× ở 5m và 1h, đủ sample | **Page** | Xem tỷ lệ checkout failures, fallback/kill switch, provider incident |
| Timeout attempts của dependency | Hơn 3% trong 5m, ≥50 attempts, vẫn cao trong 15m | Warning/Page tùy impact | Kiểm tra phase và source deadline |
| DNS/connect/TLS failures | Trên 5% attempts trong 5m, ≥50 attempts | Page nếu critical | Kiểm tra resolver, routing, certificate, target |
| Pool acquire timeout | Có >1% attempts hoặc hàng chờ tăng nhanh | Warning/Page | Kiểm tra pool, leaked bodies, concurrency, dependency latency |
| P95 latency | >1s liên tục 10m, ≥100 samples/5m | Warning | Đối chiếu baseline, pool pending và upstream TTFB |
| P99 latency critical | >2s, đủ volume, user SLO bị ảnh hưởng | Page | Ưu tiên root cause theo spans/attempts |
| `429` / rate limit | >2% attempts + retry queue/backoff tăng | Warning | Giảm concurrency, kiểm tra quota và Retry-After |
| 5xx from provider | >5% attempts, đủ sample | Warning/Page | Kiểm tra provider status, circuit breaker |
| Circuit breaker open | ≥N lần liên tục hoặc mất dịch vụ critical | Warning/Page | Xem upstream outage, không cưỡng ép đóng breaker |
| Missing telemetry | `up=0` liên tục, probe exporter không xuất số liệu | Monitoring alert | Kiểm tra scrape/exporter pipeline |
| No requests | Chỉ có ý nghĩa nếu **đáng lẽ** phải có traffic | Warning | Kiểm tra cron/scheduler/traffic path, không suy provider down |
| Synthetic probe fails | 3/5 probes thất bại, có route/region relevance | Page nếu critical | Khoanh vùng endpoint/config/outbound network |
| TLS cert expires soon | Cert của provider/egress chuẩn bị hết hạn | Ticket/Page tùy thời điểm | Renew trust/cert trước outage |

**Không page chỉ vì p95 tăng nếu** traffic quá thấp, user SLO không bị ảnh hưởng và alert không có hành động rõ. Ngược lại, với dịch vụ quan trọng không có traffic, một sự cố TLS hoặc token expiry vẫn cần alert riêng thay vì dựa vào p95 vô nghĩa.

### Hysteresis, `for` và noise control

- Dùng `for: 2m`, `for: 10m` hoặc điều kiện sustained để tránh ngưỡng dao động gây alert flapping.
- Chia cảnh báo **critical vs optional dependencies**: Inventory enrichment lỗi có thể cho partial, Payment capture lỗi thường chặn checkout.
- Alert trên **sustained rate** và **minimum volume**; không dựa vào một exception log.
- Tách **symptom alert** (business SLO đang cháy budget) khỏi **cause indicators** (pool, DNS, TLS, 503); tránh page cả 10 rule cho một incident.
- Đặt routing theo dependency owner/team + environment; có maintenance windows được duyệt, không mute diện rộng không kiểm soát.
- Có cooldown hoặc grouping hợp lý, nhưng **không suppress security/integrity incidents** theo các suppression của performance.
- Kiểm tra alert firing khi mất telemetry; không dùng `or vector(0)` một cách mù để biến sự cố scrape thành “0 lỗi”.

Cảnh báo tốt là **kênh ra quyết định**; dashboard/traces/logs cung cấp bối cảnh điều tra, không thay thế ngưỡng có policy.

## 7. Quy ước metrics cho Prometheus: định nghĩa rõ trước khi viết PromQL

Để các truy vấn tiếp theo nhất quán, giả định hệ thống đã instrument/export **bộ metrics chuẩn hóa riêng** như sau:

| Metric (Prometheus) | Kiểu | Labels cardinality thấp | Diễn giải |
| --- | --- | --- | --- |
| `outbound_http_attempts_total` | Counter | `dependency`, `operation`, `result` | Mỗi attempt được đếm đúng một lần khi hoàn tất/timeout/cancel |
| `outbound_http_attempt_duration_seconds_bucket` | Classic histogram | `dependency`, `operation`, `result`, `le` | Thời gian một attempt từ điểm start đến kết quả được định nghĩa |
| `outbound_http_attempt_duration_seconds_count` | Histogram count | Cùng labels trừ `le` | Số attempt có duration sample |
| `dependency_operations_total` | Counter | `dependency`, `operation`, `eligible`, `outcome` | Mỗi logical operation có **một terminal outcome** sau policy/SLO deadline |
| `dependency_operation_duration_seconds_bucket` | Histogram | `dependency`, `operation`, `le` | Duration logic bao gồm retries/backoff |
| `outbound_pool_pending_acquires` | Gauge | `dependency`, `pool` | Số yêu cầu đang chờ pool/stream slot |
| `outbound_pool_active_connections` | Gauge | `dependency`, `pool` | Số connections active; không đồng nghĩa HTTP/2 in-flight streams |
| `outbound_retries_total` | Counter | `dependency`, `operation`, `reason` | Số lần gửi bổ sung do retry |
| `outbound_inflight_requests` | Gauge | `dependency`, `operation` | Attempts đang xử lý |
| `dependency_probes_total` | Counter | `dependency`, `region`, `result` | Kết quả synthetic checks đã được thiết kế |

**Đây là tên metrics do bài học quy ước, không phải metrics mặc định của Spring Boot hay Micrometer.** Các bản Spring Boot, Micrometer, Reactor Netty, OpenTelemetry có tên metric/labels khác nhau. Trước khi sao chép PromQL, dùng Prometheus /metrics (chỉ nội bộ) hoặc metric catalog để xác nhận chính xác tên và labels; nếu có tên mặc định như `http_client_requests_seconds_*` thì điều chỉnh query/recording rules nhất quán.

### Result labels được phép

Giả định `result` chỉ nhận những giá trị:

```text
success
http_4xx_expected
http_4xx_unexpected
http_429
http_5xx
connect_timeout
response_timeout
read_timeout
total_deadline
pool_acquire_timeout
dns_error
connect_error
tls_error
connection_reset
contract_error
cancelled
other_error
```

Khi HTTP response đã đến, có thể thêm label `status_class=2xx|4xx|5xx` **nếu** dùng cùng taxonomy. Nhưng **không giả lập HTTP status cho network errors**; network outcome không có response code. Một metric `status="IO_EXCEPTION"` có thể là convention cụ thể của Micrometer, không phải chuẩn HTTP status.

### Operation-level outcomes và SLO eligibility

Giả định operation-level:
- `outcome="success"`: đã cung cấp dữ liệu/kết quả nghiệp vụ có ích trong deadline.
- `outcome="failed"`: không hoàn thành theo policy.
- `outcome="deadline"`: trễ quá SLO time.
- `outcome="unknown"`: chưa xác định kết quả vào thời điểm SLO deadline.
- `eligible="true"`: nằm trong tập SLO đã công bố.

**Không đếm pending operation hai lần** (lần đầu 202 pending, lần sau succeeded) vào cùng terminal `dependency_operations_total`. Nếu muốn đo lifecycle dài, bổ sung trạng thái gauge/event counters và SLI time-to-finality riêng. Counters cần xử lý instance restart qua Prometheus `rate()/increase()`.

### Cardinality budget

Dùng `dependency="payments"`, `operation="authorize"`, `environment="prod"` thay vì `uri="/payments/ORD-42"` hoặc `customer_id="..."`. Với 50 dependencies × 10 operations × 17 results × 20 hist buckets × 100 pods, cardinality có thể rất lớn. Không ghép tenant/customer/token/idempotency key/raw URI/exception message vào metric label. Các ID phục vụ điều tra được ghi ở **traces/logs đã redacted và kiểm soát truy cập**, không ở time series labels.

### Tự đo/công bố metric nào?

- Nếu đã bật Spring Boot Observability/Micrometer, **ưu tiên sử dụng metrics built-in** cho HTTP attempts/latency và thêm metric business logical operation riêng.
- Không bọc client bằng một Timer rồi lại copy built-in Timer thành metric cùng tên, vì có thể **đếm đôi** cùng một attempt.
- Normalize labels khi có nhiều stack (JDK, Apache, Reactor) bằng instrumentation layer đã kiểm thử; không mất attribution `dependency` khi DNS lỗi trước lúc có status.
- Số metric phải đủ để alert, nhưng ít đủ để owner duy trì cách phân loại; label churn gây dashboards đứt khi upgrade.


## 8. PromQL: tính timeout, lỗi kết nối, latency và traffic chính xác

**Giả định bắt buộc:** Các query dưới đây sử dụng tên **metric chuẩn hóa tự định nghĩa** ở mục 7. Chúng không tự động có sẵn chỉ vì ứng dụng dùng Spring Boot; trước khi deploy alert phải xác minh thực tế endpoint `/actuator/prometheus`, collector/exporter và tên metrics.

### 8.1. Tỷ lệ timeout attempts trong 5 phút

```promql
sum by (dependency) (
  rate(outbound_http_attempts_total{
    result=~"connect_timeout|response_timeout|read_timeout|pool_acquire_timeout|total_deadline"
  }[5m])
)
/
sum by (dependency) (
  rate(outbound_http_attempts_total[5m])
)
```

Cần thêm **điều kiện mẫu số đủ lớn** trước khi page:

```promql
sum by (dependency) (
  increase(outbound_http_attempts_total[5m])
) >= 50
```

Nối tỷ lệ và số requests bằng `and on (dependency)`. Nếu một dependency ít traffic, dùng probe/long-window thay vì coi 1 lỗi trên 2 requests là sự cố toàn hệ thống.

### 8.2. Lỗi DNS/TCP/TLS/reset

```promql
sum by (dependency) (
  rate(outbound_http_attempts_total{
    result=~"dns_error|connect_error|tls_error|connection_reset"
  }[5m])
)
/
sum by (dependency) (
  rate(outbound_http_attempts_total[5m])
)
```

Không giả mạo `status=500` cho exceptions mạng vì không có HTTP response. Giữ lỗi `pool_acquire_timeout` trong taxonomy nhưng khi điều tra cần tách khỏi lỗi mạng của provider: đó thường là **saturation bên client**.

### 8.3. Tỷ lệ 429 hoặc 5xx trả từ upstream

```promql
sum by (dependency) (
  rate(outbound_http_attempts_total{result=~"http_429|http_5xx"}[5m])
)
/
sum by (dependency) (
  rate(outbound_http_attempts_total[5m])
)
```

`429` thường báo rate limit; `502/503/504` có thể đến từ proxy hoặc gateway. Không gộp 429 vào “network timeout”, không đồng nhất 504 response từ proxy với client-side `HttpTimeoutException`.

### 8.4. P95 latency từ classic histogram

```promql
histogram_quantile(
  0.95,
  sum by (dependency, le) (
    rate(outbound_http_attempt_duration_seconds_bucket{
      operation="authorize"
    }[5m])
  )
)
```

- Phải giữ `le` trong phép tổng histogram buckets.
- Cộng bucket rates từ các pods/instances **trước** khi tính percentile.
- P95 là ước lượng từ buckets, không phải số đo chính xác; histogram phải có boundaries gần deadline.
- Chỉ alert khi có đủ samples. P99 trên 10 requests có độ ổn định rất thấp.
- Nếu metric kết thúc lúc nhận headers, đây là **headers latency**, không phải full-body latency. Time boundary phải được đo/ghi tài liệu.

Để tính P99, thay `0.95` bằng `0.99`; đừng lấy trung bình P99 của từng instance.

### 8.5. Tỷ lệ requests chậm hơn 1 giây

Với classic histogram có bucket `le="1"`:

```promql
(
  sum by (dependency) (
    rate(outbound_http_attempt_duration_seconds_count{
      operation="authorize"
    }[5m])
  )
  -
  sum by (dependency) (
    rate(outbound_http_attempt_duration_seconds_bucket{
      operation="authorize",le="1"
    }[5m])
  )
)
/
sum by (dependency) (
  rate(outbound_http_attempt_duration_seconds_count{
    operation="authorize"
  }[5m])
)
```

Công thức đếm **fraction của durations >1s** mà không cần suy ra từ p95. Nếu histogram không có bucket exactly `le="1"`, phải cấu hình buckets trước, không thay bằng bucket gần nhất rồi khẳng định đây là một giây chính xác.

### 8.6. Connection pool và retry amplification

```promql
max by (dependency, pool) (outbound_pool_pending_acquires)
```

Dùng `max` để phát hiện một pod bị nghẽn; dùng `sum by(dependency)` để xem tổng backlog cả cụm nếu đây là điều cần đo. Với HTTP/2, active TCP connection count không đủ phản ánh số streams.

```promql
sum by (dependency) (
  rate(outbound_http_attempts_total[5m])
)
/
sum by (dependency) (
  rate(dependency_operations_total{eligible="true"}[5m])
)
```

Ratio thứ hai gần với **attempts per logical operation**, nhưng chỉ đúng khi operation và attempt coverage tương thích. Một operation fan-out gọi ba APIs sẽ tự nhiên có ≥3 attempts; nếu denominator chỉ đếm terminal operations trong khi nhiều operations đang pending, ratio cũng có thể lệch. Dùng `outbound_retries_total` hoặc metric operation-specific nếu cần chứng minh retry amplification.

### 8.7. Không có dữ liệu không phải không có lỗi

- `up{job="my-service"} == 0`: Prometheus không scrape được target còn trong discovery.
- `absent_over_time(outbound_http_attempts_total{dependency="payments"}[10m])`: series bị thiếu, nhưng phải hiểu lifecycle/labels để không báo sai.
- `increase(dependency_probes_total{dependency="payments",result="failed"}[10m]) > 0`: synthetic probes đã phát hiện lỗi thực.
- `increase(outbound_http_attempts_total[10m]) == 0`: chỉ có ý nghĩa khi **được kỳ vọng** phải có calls; có thể là ngoài giờ làm việc hoặc deployment im lặng.

Không dùng `or vector(0)` mù quáng để biến mất scrape/metric thành “0 lỗi”. Một histogram chưa có mẫu không thể cho ta p95=0 ms một cách đáng tin.

## 9. Prometheus recording và alert rules: burn-rate lẫn triệu chứng

Ví dụ Prometheus rule files dưới đây dùng các metrics trong mục 7. Phải xác nhận **actual metric names, retention, cardinality, alert owner và traffic baseline** trước deployment.

### 9.1. Error budget burn rate của Payment Authorization

Giả định Payment SLO 99,9%, error budget fraction `0.001`, eligible logical operations được xuất đúng một lần khi terminal hoặc vượt business deadline.

```yaml
groups:
  - name: payment-outbound-slo
    interval: 30s
    rules:
      - record: payments:eligible_operations:increase5m
        expr: |
          sum(increase(dependency_operations_total{
            dependency="payments",operation="authorize",eligible="true"
          }[5m]))

      - record: payments:eligible_error_ratio:5m
        expr: |
          sum(rate(dependency_operations_total{
            dependency="payments",operation="authorize",
            eligible="true",outcome=~"failed|deadline|unknown"
          }[5m]))
          /
          sum(rate(dependency_operations_total{
            dependency="payments",operation="authorize",eligible="true"
          }[5m]))

      - record: payments:eligible_error_ratio:1h
        expr: |
          sum(rate(dependency_operations_total{
            dependency="payments",operation="authorize",
            eligible="true",outcome=~"failed|deadline|unknown"
          }[1h]))
          /
          sum(rate(dependency_operations_total{
            dependency="payments",operation="authorize",eligible="true"
          }[1h]))

      - alert: PaymentAuthorizationFastErrorBudgetBurn
        expr: |
          (payments:eligible_error_ratio:5m > 0.0144)
          and
          (payments:eligible_error_ratio:1h > 0.0144)
          and
          (payments:eligible_operations:increase5m >= 50)
        for: 2m
        labels:
          severity: critical
          team: integration
          dependency: payments
        annotations:
          summary: "Payment authorization đang tiêu thụ error budget nhanh"
          description: >-
            SLO 99.9%; error ratio >1.44% ở cả 5m và 1h;
            ít nhất 50 eligible logical operations / 5m.
          runbook_url: "https://runbooks.example/payments/error-budget"
```

Vì 14,4 × (1 − 0,999) = `0.0144`, ngưỡng high burn là 1,44% error ratio. **Không copy threshold này cho một dependency có SLO 99%**; error budget của 99% là 0,01 và các burn-rate thresholds phải tính lại.

**Quan trọng:** `outcome="unknown"` được tính bad only khi **đã vượt mốc xác nhận kết quả theo SLO**. Một response 202 còn đang xử lý không tự động là failure nếu API đã công bố time-to-accept và time-to-completion là hai mục tiêu riêng. Một timeout HTTP attempt có thể làm operation thành công sau retry; không đếm nó là lỗi operation nếu business SLO vẫn được đáp ứng.

### 9.2. Alert tỷ lệ timeout có traffic gate

```yaml
groups:
  - name: outbound-http-symptoms
    rules:
      - alert: DependencyTimeoutRatioHigh
        expr: |
          (
            sum by (dependency) (
              rate(outbound_http_attempts_total{
                result=~"connect_timeout|response_timeout|read_timeout|pool_acquire_timeout|total_deadline"
              }[5m])
            )
            /
            sum by (dependency) (
              rate(outbound_http_attempts_total[5m])
            )
          ) > 0.03
          and on (dependency)
          (
            sum by (dependency) (
              increase(outbound_http_attempts_total[5m])
            ) >= 50
          )
        for: 5m
        labels:
          severity: warning
          team: integration
        annotations:
          summary: "Outbound timeout cao: {{ $labels.dependency }}"
          runbook_url: "https://runbooks.example/http/timeouts"

      - alert: DependencyConnectionErrorRatioHigh
        expr: |
          (
            sum by (dependency) (
              rate(outbound_http_attempts_total{
                result=~"dns_error|connect_error|tls_error|connection_reset"
              }[5m])
            )
            /
            sum by (dependency) (
              rate(outbound_http_attempts_total[5m])
            )
          ) > 0.05
          and on (dependency)
          (
            sum by (dependency) (
              increase(outbound_http_attempts_total[5m])
            ) >= 50
          )
        for: 3m
        labels:
          severity: warning
          team: integration
        annotations:
          summary: "Outbound connection error cao: {{ $labels.dependency }}"
          runbook_url: "https://runbooks.example/http/connectivity"
```

Nếu application ghi **hai outcome events cho một attempt** (một lần `response_timeout`, sau đó lại `other_error`), numerator/denominator đều sai. Instrument tại một ownership point để attempt kết thúc chỉ với **một kết quả**. Nếu một lỗi TLS critical xảy ra trên endpoint ít traffic, nên có cảnh báo synthetic/TLS-specific chứ không chờ 50 requests.

### 9.3. Alert p95 latency

```yaml
groups:
  - name: outbound-http-latency
    rules:
      - alert: DependencyP95LatencyHigh
        expr: |
          (
            histogram_quantile(
              0.95,
              sum by (dependency, le) (
                rate(outbound_http_attempt_duration_seconds_bucket{
                  operation="authorize"
                }[10m])
              )
            ) > 1
          )
          and on (dependency)
          (
            sum by (dependency) (
              increase(outbound_http_attempt_duration_seconds_count{
                operation="authorize"
              }[10m])
            ) >= 100
          )
        for: 10m
        labels:
          severity: warning
          team: integration
        annotations:
          summary: "Outbound p95 latency >1s: {{ $labels.dependency }}"
          runbook_url: "https://runbooks.example/http/latency"
```

Ngưỡng `>1` nghĩa là **giây**, do histogram có suffix `_seconds`. Đây chỉ là một threshold cho operation nhóm `authorize`. Nếu server có nhiều endpoints với các SLO khác nhau, giữ label `operation` low-cardinality hoặc tách rules; không dùng một threshold cho bulk export và token refresh.

### 9.4. Kết hợp symptom và SLO, tránh paging storm

- **Page** theo business error-budget burn hoặc mất phụ thuộc critical.
- **Warning** theo timeout/connection/p95 khi còn resilience headroom, để giảm tải trước khi khách hàng lỗi.
- **Route** theo owner/dependency/environment; Alertmanager có thể group/inhibit symptom alerts khi đã có một critical incident cùng dependency.
- **Không suppress** TLS/credential compromise, dữ liệu cross-tenant hoặc integrity errors chỉ vì đang có alert hiệu năng.
- Khi không có lỗi HTTP nhưng logical deadline tăng vì retries/backoff, SLO alert vẫn nên firing. Khi HTTP attempts lỗi nhiều nhưng fallback hoàn tất kịp, symptom warning giúp phát hiện chi phí ẩn.

Các tên metric và label của rules này là một **compatibility contract giữa instrumentation và alerting**, cần version hóa và kiểm tra khi nâng cấp library.


## 10. Triage theo phase: một alert timeout chưa phải root cause

Một alert `timeout ratio 8%` mới là điểm bắt đầu. Nhìn thêm connection pool, DNS/TLS failures, status, retry attempts và trace timing trước khi kết luận rằng “provider chậm”.

| Tín hiệu | Bằng chứng bổ sung | Giả thuyết cần kiểm tra |
| --- | --- | --- |
| `pool_acquire_timeout` tăng | Pending acquire, active/idle pool, response bodies chưa close | Client saturation hoặc leaked streams |
| `connect_timeout` tăng, DNS vẫn phân giải | Route/network, firewall, load balancer, connect duration | TCP route mất gói/không đến listener |
| `dns_error` xảy ra ở nhiều dependencies | Resolver/node/region metrics | DNS hạ tầng hoặc cấu hình host sai |
| `tls_error` tăng sau deploy | Cert validity, truststore, SNI, proxy interception | Chứng chỉ/trust chain không hợp lệ |
| `response_timeout` tăng, pool rảnh | Upstream TTFB, server queue, provider status | Provider xử lý chậm |
| `read_timeout` tăng sau headers 200 | Bytes read/expected, body size, gzip decode | Stream ngắt giữa chừng, không thể dùng body partial |
| `429` tăng, retries/backoff cũng tăng | Quota, merchant/account limits, Retry-After | Client quá tải quota provider |
| `503` tăng khi pool bình thường | Provider response distribution, region | Remote overload/maintenance |
| p95 tăng nhưng lỗi chưa xuất hiện | TTFB, body decode, retries, payload size | Early degradation |
| Logical operation latency tăng nhưng attempt p95 ít đổi | Attempts per operation, fallback, backoff | Retry amplification |
| Chỉ một pod có pending cao | Per-pod pool, threads, GC, leaked body | Local bottleneck |
| `504` trả từ proxy nhưng không có `IOException` | Gateway traces, upstream/proxy policies | Gateway trả HTTP error, không phải client timeout |
| Không có metric bất kỳ | `up`, target discovery, exporter, deploy | Telemetry pipeline failure, không phải 0 lỗi |

### Decision flow của on-call

```mermaid
flowchart TD
    A["Alert outbound HTTP timeout / connection / latency"] --> B{"Có đủ samples & telemetry?"}
    B -->|không| C["Synthetic probe, up, long-window, collector"]
    B -->|có| D{"Có HTTP response?"}
    D -->|không| E{"Phase nào gây lỗi?"}
    E -->|pool| F["Pool acquire, active/pending, leaked body"]
    E -->|DNS/TCP/TLS| G["Resolver, route, cert, SNI, proxy"]
    E -->|headers/read| H["TTFB, server queue, stream, payload"]
    D -->|có| I{"Status?"}
    I -->|429| J["Quota + Retry-After"]
    I -->|502/503/504| K["Upstream/gateway incidents"]
    I -->|2xx nhưng chậm| L["Histogram, read/decode, pool"]
    F --> M["Đối chiếu logical SLO + quyết định mitigation"]
    G --> M
    H --> M
    J --> M
    K --> M
    L --> M
```

### Hành động giảm tác động

- **Pool saturation:** xác nhận close/release response streams và Netty buffers; giảm fan-out hoặc giới hạn concurrency trước khi tăng pool vô hạn.
- **Provider 429:** honor `Retry-After`, giảm throughput và số retries; không “chữa” rate limit bằng retry storm.
- **Provider 503:** xem circuit breaker/bulkhead, giảm retry amplification, ưu tiên critical traffic và tạo incident với provider.
- **DNS/TLS:** sửa cấu hình/secret/trust; không tắt TLS verification chỉ để hết alert.
- **SLO critical:** chọn degradation cho optional service theo contract, không tự trả dữ liệu nhạy cảm stale hoặc che payment UNKNOWN thành success.
- **No data:** kiểm tra telemetry health trước khi kết luận outage kết thúc.

Một rule đúng nhưng runbook lại bảo “retry ngay đến khi thành công” với POST thu tiền có thể tạo lỗi nghiệp vụ nghiêm trọng. Mọi mitigation phải tuân thủ idempotency và xử lý **outcome chưa xác định**.

## 11. Bật HTTP client observations với Spring Boot, Micrometer và Prometheus

Spring Boot hiện đại có cơ chế **Micrometer Observation** và HTTP client instrumentation tùy framework/transport/configuration. Các bước dưới đây trình bày khung điển hình cho **Spring Boot 3.x và Spring Framework 6.x**, nhưng property, meter name và labels cần **xác minh trên phiên bản đang triển khai**. Không giả định có số liệu chỉ vì app đã import thư viện.

### Dependencies ví dụ

Trong Maven:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Không pin một phiên bản riêng thiếu kiểm soát nếu project dùng Spring Boot dependency management. Khi muốn distributed traces, cần tracing bridge/exporter tương thích (Micrometer Tracing với OpenTelemetry bridge và OTLP exporter, hoặc Java agent theo chiến lược tổ chức), tránh bật hai lớp auto-instrumentation làm span/metric trùng.

### Application properties khởi điểm

```properties
# Metrics không nên public trên Internet; chỉ expose qua
# network/auth policy cho Prometheus scraper.
management.endpoints.web.exposure.include=health,info,prometheus

# Với versions Spring Boot/Micrometer hỗ trợ property này,
# bật histogram cho HTTP client observations.
management.metrics.distribution.percentiles-histogram.http.client.requests=true

# Tham số SLO buckets có thể cấu hình theo meter-specific config.
# Kiểm tra metric names và bucket le thực tế sau startup.
```

**Quan trọng:** Endpoint `/actuator/prometheus` phải được bảo vệ bằng network ACL/auth/monitoring policies; đây không phải dữ liệu công khai. Instrumentation có thể phơi bày URI templates, client names, status/error categories và hạ tầng. Không mở toàn bộ Actuator endpoints chỉ để scrape metrics.

### Reuse auto-configured client builders

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
class PartnerHttpClients {
    @Bean
    RestClient paymentRestClient(RestClient.Builder builder) {
        // Spring Boot injection có thể cung cấp ObservationRegistry,
        // codecs/request factory và các customizers phù hợp.
        return builder
                .baseUrl("https://pay.partner.example")
                .build();
    }

    @Bean
    WebClient inventoryWebClient(WebClient.Builder builder) {
        return builder
                .baseUrl("https://inventory.partner.example")
                .build();
    }
}
```

Ví dụ minh họa hai beans độc lập; trong project thực cần tách đúng transport, TLS, credentials, timeouts, proxy, pool và circuit breaker theo provider. Nếu dùng chung mutable builder instance cho nhiều beans, ưu tiên `builder.clone()` khi phiên bản builder hỗ trợ hoặc tạo builders được framework quản lý riêng để tránh side effects ngoài ý muốn.

**Tại sao nên dùng builder từ Spring Boot?** Một client được tạo tùy tiện qua static factory hoặc WebClient không gắn `ObservationRegistry` có thể **không nhận cùng instrumentation/customizers** với clients còn lại. Hãy thử một request thật rồi đối chiếu metrics; không dựa vào tên class để kết luận.

### Những kiểm tra sau khi deploy

1. Gọi một dependency sandbox/test endpoint có kiểm soát.
2. Đọc metrics từ endpoint nội bộ; xác định có meter HTTP client nào được xuất.
3. Xác nhận các labels `method`, `uri` (template/low cardinality), `client.name` hoặc `client_name`, `status`, `outcome`, `error` theo framework.
4. Gây một DNS/connection failure rồi kiểm tra **metric vẫn được ghi khi không có HTTP response**.
5. Gây HTTP 503 và xác nhận đó là **response status**, không phải transport exception.
6. Bật histogram buckets và kiểm tra time boundary của request (headers vs body consumption).
7. Xác minh PromQL dùng đúng tên metric **sau Prometheus normalization** (ví dụ Timer `http.client.requests` thường thành dạng `http_client_requests_seconds_*`, nhưng phải xem exporter thực tế).
8. Thử nhiều instances, pod restart và các trạng thái không có sample; tránh alerts firing sai khi deploy.
9. Thiết lập dashboards theo dependency/operation và trace linking.
10. Giới hạn data retention/sampling/route names để không nổ cardinality.

### Không tự động nhân đôi meter

Nếu Spring đã record `http.client.requests`, thêm một `Timer.builder("http.client.requests")` khác tại HTTP interceptor có thể đếm hai lần hoặc tạo distribution khác cho cùng một request. Khi cần taxonomy riêng, dùng tên riêng `outbound.http.attempts`, instrumentation ownership rõ ràng và mapping giữa built-in metric với normalized alert series.

**Micrometer Observation != HTTP client business success:** mặc định HTTP status 200/201 có thể được đo như success ở transport; việc JSON parse fail hoặc provider trả 202 Pending cần **business-level outcome metric riêng** sau validation/reconciliation.

## 12. JDK `HttpClient`: tự đo request attempt và phân loại exceptions

JDK `HttpClient` hỗ trợ timeouts và HTTP responses nhưng không tự xuất bộ metric Prometheus tùy chỉnh như mục 7. Có thể bọc **một request attempt** bằng Micrometer `MeterRegistry`. Ví dụ dưới dùng `BodyHandlers.ofByteArray()` chỉ cho **response body rất nhỏ có cap bên ngoài**; production đọc streaming phải có giới hạn bytes/decoder và chỉ kết thúc full-body timer sau khi đã consume/close.

### Instrument một attempt ở đúng một điểm

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.io.IOException;
import java.net.ConnectException;
import java.net.UnknownHostException;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import javax.net.ssl.SSLException;

final class MeteredJdkHttpClient {
    private final HttpClient http;
    private final MeterRegistry metrics;
    private final String dependency;

    MeteredJdkHttpClient(
            HttpClient http,
            MeterRegistry metrics,
            String dependency) {
        this.http = http;
        this.metrics = metrics;
        this.dependency = dependency; // Allowlisted low-cardinality name.
    }

    HttpResponse<byte[]> sendSmall(
            HttpRequest request, String operation)
            throws IOException, InterruptedException {

        long startedNanos = System.nanoTime();
        String result = "other_error";

        try {
            HttpResponse<byte[]> response = http.send(
                    request, HttpResponse.BodyHandlers.ofByteArray());

            int status = response.statusCode();
            if (status == 429) {
                result = "http_429";
            } else if (status >= 500) {
                result = "http_5xx";
            } else if (status >= 400) {
                // Phải thay thế bằng operation-specific error policy.
                result = "http_4xx_unexpected";
            } else if (status >= 300 || status < 200) {
                // Redirect/protocol result không phải thành công domain.
                result = "contract_error";
            } else {
                result = "success";
            }
            return response;
        } catch (HttpConnectTimeoutException e) {
            result = "connect_timeout";
            throw e;
        } catch (HttpTimeoutException e) {
            result = "response_timeout";
            throw e;
        } catch (UnknownHostException e) {
            result = "dns_error";
            throw e;
        } catch (ConnectException e) {
            result = "connect_error";
            throw e;
        } catch (SSLException e) {
            result = "tls_error";
            throw e;
        } catch (IOException e) {
            // Thực tế còn cần phân biệt reset, early EOF, proxy, etc.
            result = "other_error";
            throw e;
        } catch (InterruptedException e) {
            result = "cancelled";
            Thread.currentThread().interrupt();
            throw e;
        } finally {
            long elapsedNanos = System.nanoTime() - startedNanos;

            metrics.counter("outbound.http.attempts",
                    "dependency", dependency,
                    "operation", operation,
                    "result", result).increment();

            Timer.builder("outbound.http.attempt.duration")
                    .tags("dependency", dependency,
                          "operation", operation,
                          "result", result)
                    .publishPercentileHistogram()
                    .register(metrics)
                    .record(elapsedNanos, TimeUnit.NANOSECONDS);
        }
    }
}
```

Ở Prometheus registry, counter Micrometer tên `outbound.http.attempts` thường xuất thành `outbound_http_attempts_total`; Timer `outbound.http.attempt.duration` thường xuất thành `outbound_http_attempt_duration_seconds_bucket/count/sum` khi histogram được bật. **Kiểm tra bản registry/exporter đang dùng**; không đoán tên metric chỉ từ Java API.

### Giới hạn của snippet và cách hoàn thiện

- `operation` phải là enum/tên được cho phép (ví dụ `authorize`, `lookup`), không nhận raw URI hoặc order ID.
- `result` chỉ được gán **một lần** ở finally cho attempt, tránh double-count khi exception đi qua nhiều interceptors.
- BodyHandlers.ofByteArray **không bảo vệ memory** trước response lớn; snippet chỉ cho fixture nhỏ. Production dùng bounded streaming và đo đúng full-body completion, không dừng đồng hồ ở headers.
- `HttpTimeoutException` có thể là timeout khi gửi/chờ, không tự chứng minh đó là `response_timeout` của **giai đoạn cụ thể**. Trong production kết hợp per-phase telemetry và exception origin để classify chính xác.
- `SSLException` rộng hơn `SSLHandshakeException`; dùng nhóm tls_error ở mức cao, chi tiết root cause trong redacted trace/log.
- Pool acquire timeout không phải exception chuẩn của JDK HttpClient API theo một type riêng được cam kết; không gắn nhãn `pool_acquire_timeout` dựa trên exception message.
- HTTP client có thể có automatic internal retry trong một số tình huống transport tùy implementation, nên “một call tới send()” chưa chắc là một physical network attempt. Nếu SLO cần exact wire-attempt count, instrument ở tầng transport hỗ trợ tracing hoặc định nghĩa rõ metric này là **adapter attempt**.
- `IOException` khi body parse (ngoài wrapper) không được tự tính chung với connect failure; bổ sung typed metric `contract_error` sau parsing ở tầng application.
- `HttpRequest.timeout` không thay thế absolute logical deadline qua retries/backoff. Một request timed out với POST có side effect để lại **UNKNOWN outcome**, không mặc định operation failure terminal.

### Ví dụ gọi có timeouts và connection reuse

```java
HttpClient transport = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

// Metrics counter này chỉ ghi HTTP adapter outcome,
// không phải kết luận thanh toán đã thành công.
MeteredJdkHttpClient metered =
        new MeteredJdkHttpClient(
                transport, meterRegistry, "payments");

HttpRequest request = HttpRequest.newBuilder(
        java.net.URI.create(
                "https://pay.partner.example/v1/health-check"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();

HttpResponse<byte[]> result = metered.sendSmall(
        request, "health_check");
```

Đối với requests thật, cần authentication/approved hosts và không dùng một probe có side effect để kiểm tra health. Đừng thêm mỗi request một client mới; reuse transport/connection pool và bảo vệ redirect/credential policy.


## 13. Spring `WebClient` / Reactor Netty: pool, phase timeouts và cancellation

`WebClient` làm việc ở tầng HTTP/reactive, còn connection pool và TCP/TLS thường do Reactor Netty quản lý. Vì vậy một `Mono.timeout` ở lớp service không tự chỉ ra nguyên nhân đến từ **pool acquire**, **connect**, **TLS**, **response headers** hay **đọc body**. Cần kết hợp HTTP Observation với transport metrics.

### Cấu hình minh họa một pool riêng theo provider

```java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
class ReactivePartnerConfig {
    @Bean(destroyMethod = "dispose")
    ConnectionProvider inventoryPool() {
        return ConnectionProvider.builder("inventory")
                .maxConnections(80)
                .pendingAcquireMaxCount(160)
                .pendingAcquireTimeout(Duration.ofMillis(350))
                .metrics(true)
                .build();
    }

    @Bean
    WebClient inventoryClient(
            WebClient.Builder builder,
            ConnectionProvider inventoryPool) {
        HttpClient http = HttpClient.create(inventoryPool)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2000)
                .responseTimeout(Duration.ofSeconds(3));

        return builder
                .baseUrl("https://inventory.partner.example")
                .clientConnector(
                        new ReactorClientHttpConnector(http))
                .build();
    }
}
```

Các ngưỡng 80 connections, 160 pending, 350 ms acquire và 3 s response **chỉ để minh họa**. Phải tính concurrency, số replicas, provider quotas, HTTP/2 multiplexing, response size và SLO; không nhân pool vô hạn để chữa sự cố service phụ thuộc.

`ConnectionProvider.metrics(true)` có thể xuất metrics pool của Reactor Netty tùy bản/registry. **Tên metrics này khác bộ normalized metrics ở mục 7**, nên cần xác minh tên/labels thật ở exporter. Nếu Spring Boot injected `WebClient.Builder` đã gắn `ObservationRegistry`, request observation có thể bổ sung HTTP-level duration/status; tránh tạo meter trùng với transport observation.

### Bảng cấu hình và giới hạn

| Cơ chế | Giới hạn chính | Không thay thế |
| --- | --- | --- |
| `pendingAcquireTimeout` | Thời gian chờ pool slot | TCP connect, response, body |
| `CONNECT_TIMEOUT_MILLIS` | Thời gian TCP connect | DNS, chờ pool, logical deadline |
| `responseTimeout` | Response read timeout theo Reactor Netty semantics | Toàn business operation |
| `Mono.timeout` | Thời gian publisher từ vị trí operator | Phân loại chính xác network phase |
| `maxInMemorySize`/DataBuffer cap | Byte allocation/codec | Deadline hoặc backpressure tùy ý |
| Global deadline | Toàn retries, backoff, queue, domain mapping | Per-phase diagnostics |

### Phân loại HTTP status và transport exceptions

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

record StockReply(String sku, Integer quantity) {}

final class InventoryHttpAdapter {
    private final WebClient webClient;

    InventoryHttpAdapter(WebClient webClient) {
        this.webClient = webClient;
    }

    Mono<StockReply> lookup(String approvedSku) {
        return webClient.get()
                .uri("/v1/stock/{sku}", approvedSku)
                .exchangeToMono(response -> {
                    if (response.statusCode().is2xxSuccessful()) {
                        return response.bodyToMono(StockReply.class)
                                .switchIfEmpty(Mono.error(
                                        new IllegalStateException(
                                                "Missing required JSON body")));
                    }
                    return response.createException()
                            .flatMap(Mono::error);
                })
                .timeout(Duration.ofSeconds(2))
                .doOnError(WebClientRequestException.class,
                        this::recordTransportFailure)
                .doOnError(WebClientResponseException.class,
                        this::recordHttpStatus);
    }

    private void recordTransportFailure(
            WebClientRequestException ex) {
        // Safe classification từ cause tree; không log token/URI.
    }

    private void recordHttpStatus(
            WebClientResponseException ex) {
        // Có HTTP response, tách 429, 5xx và expected 4xx.
    }
}
```

Snippet chỉ là adapter minh họa. Lỗi `TimeoutException` do `Mono.timeout` không nhất thiết thuộc hai lớp `WebClient...Exception` mà `doOnError` trên đang bắt: muốn có **terminal publisher outcome metric**, ghi riêng tại một điểm thống nhất. Đừng ghi hai counters cho một attempt khi Spring/Micrometer Observation đã instrument ở dưới.

Một `200` với `StockReply.quantity=null` hoặc sai account/sku vẫn cần schema/business validation; không tính `operation=success` chỉ vì `bodyToMono` đã phát ra object.

### Retry vẫn phải nằm trong deadline tổng

```java
// Pseudocode khi đã triển khai isApprovedTransientFailure:
Mono<StockReply> reply = adapter.lookup("SKU-42")
        .retryWhen(
                reactor.util.retry.Retry.backoff(
                    2, Duration.ofMillis(100))
                .filter(this::isApprovedTransientFailure))
        .timeout(Duration.ofSeconds(4));
```

`isApprovedTransientFailure` phải dựa trên typed exception/status policy và không retry mọi `Throwable`. TLS certificate invalid, 401/403, contract mismatch và bị chặn outbound origin không tự khỏi qua retries. Với POST có side effect, `cancel` hoặc `timeout` **không chứng minh remote operation bị hủy**; có thể cần stable idempotency key và reconciliation.

## 14. Kết nối metrics, traces và structured logs nhưng không lộ dữ liệu

| Tín hiệu | Giúp giải đáp | Không nên dùng làm |
| --- | --- | --- |
| Metrics | Bao nhiêu requests lỗi/chậm và SLO bị ảnh hưởng? | Kho chứa user ID, tokens, raw exception text |
| Distributed traces | Một logical call đi qua phases/attempts/backoff nào? | Denominator chính xác của SLO khi sampling |
| Structured logs | Một sự cố cụ thể có những safe error codes/state transitions nào? | Dump toàn bộ body, Authorization, Cookie |
| Synthetic probes | Phụ thuộc có phản hồi khi chưa có user traffic? | Bảo chứng mọi tài khoản/operation đều khỏe |

### W3C Trace Context và propagation

W3C Trace Context định nghĩa `traceparent` và `tracestate`; baggage là cơ chế riêng cần kiểm soát chặt vì có thể mang thông tin nhạy cảm. Khi Micrometer Tracing/OpenTelemetry bridge hoặc Java agent được cấu hình đúng, outbound HTTP spans và propagation có thể được tạo tự động theo framework. **Không tự thêm thêm một tracing interceptor** nếu đã có agent/framework instrumentation, tránh double spans.

```text
traceId = ...sanitized...
  POST /checkout                          2100 ms
    db.order.transaction                    45 ms
    HTTP payments.authorize attempt 1      500 ms -> timeout
    retry.backoff                          200 ms
    HTTP payments.authorize attempt 2      920 ms -> 201
    db.payment.confirm                      32 ms
    response.serialization                  10 ms
```

Metrics thống kê **tất cả attempts/operations**; traces giải thích **một vài execution paths**. Sampling 1% nghĩa là trace không đủ để suy ra error ratio chính xác. Nếu collector hỗ trợ exemplars, có thể liên kết một p95 spike với trace mẫu mà vẫn bảo vệ quyền truy cập.

### Trường ghi log/traces an toàn

```json
{
  "event": "outbound_http_attempt_completed",
  "dependency": "payments",
  "operation": "authorize",
  "attemptNumber": 2,
  "durationMs": 1800,
  "result": "response_timeout",
  "deadlineRemainingMs": 500,
  "retryEligible": false,
  "logicalOutcome": "UNKNOWN",
  "providerRegion": "region-a",
  "errorCode": "UPSTREAM_RESPONSE_TIMEOUT",
  "traceId": "redacted-example"
}
```

`dependency`/`operation` là danh mục low-cardinality. Không log raw Authorization, cookies, OAuth tokens, payment/PAN, user PII, request body, URL có signed query hay exception message chưa sanitize. Traces/logs có operation/correlation IDs thì phải qua ACL, masking và retention policy; **không đưa những IDs đó thành metric labels**.

Sampling traces và error log rate limiting nên có policy riêng. Một DNS/TLS failure có thể xảy ra **trước khi HTTP application span được tạo**, nên cần transport-level metrics và exporter health. Đừng để tracing exporter retry sync/blocking làm HTTP client chậm hơn trong outage.

## 15. Alert routing và runbook để người trực hành động

Một Prometheus rule chỉ có expression và threshold **chưa đủ**: owner cần biết tác động, hướng điều tra và cách giảm rủi ro.

### Định tuyến theo dependency và severity

| Trường trong alert | Ví dụ | Mục đích |
| --- | --- | --- |
| `service` | `order-gateway` | Nơi phát sinh outbound request |
| `dependency` | `payments` | Provider chịu tác động |
| `operation` | `authorize` | Luồng cụ thể |
| `environment` | `prod` | Không page production vì test |
| `severity` | critical/warning | Trang trực hoặc ticket |
| `team` | integration | Owner runbook |
| `runbook_url` | Internal runbook | Quy trình điều tra |
| `dashboard_url` | Latency/error/pool panels | Bằng chứng nhanh |

Alertmanager hoặc hệ thống paging tương đương nên **group theo service/dependency/environment**, inhibit các symptom alerts trùng khi đã có SLO critical của cùng incident (không che security alerts), và audit maintenance silences. Critical cần escalation nếu chưa được xử lý; warning có thể đưa vào ticket khi chưa có user impact.

### Runbook mẫu: Payment API timeout tăng

1. **Xác minh signal.** Xem alert đang firing window nào, eligible logical operations/attempts bao nhiêu; `up` và exporter có khỏe không? Synthetic probe có lỗi không?
2. **Đánh giá tác động.** Checkout SLO, number of failed/deadline operations, backlog jobs và payment UNKNOWN có tăng không?
3. **Khoanh vùng.** Lỗi chỉ một provider region/pod hay nhiều dependencies? Phase nào: pool, DNS, TCP, TLS, response/read hay global deadline?
4. **Kiểm tra retry amplification.** Attempts per operation, 429/503, Retry-After, circuit/bulkhead states, pending queue.
5. **Giảm tải an toàn.** Giảm concurrency/retry budget hoặc disable optional enrichment; không tự đổi idempotency key hoặc đánh dấu UNKNOWN là thanh toán thất bại cuối.
6. **Liên hệ provider.** Gửi sanitized timestamps, route category, region, HTTP status/error class và correlation references được phép chia sẻ; không gửi tokens/body.
7. **Xác nhận phục hồi.** Error/latency về baseline, pool pending giảm, retries giảm, business SLO ổn, UNKNOWN backlog được reconcile.
8. **Hậu kiểm.** Đánh giá false positives/false negatives, time-to-detect/ack/mitigate, điều chỉnh thresholds và bổ sung tests.

### Các mức độ nên khác theo nghiệp vụ

- Payment/authorization critical: **page** theo fast burn hoặc provider outage ảnh hưởng checkout.
- Inventory optional: warning và graceful degradation theo contract; chỉ page nếu lan sang core path.
- Bulk export: job age/deadline/capacity alert, không dùng p95 của GET JSON.
- Token issuer/TLS trust shared: cảnh báo sớm nếu nhiều dependencies cùng sắp mất quyền/kết nối.
- Test/sandbox: dev ticket thay vì production paging.

Một runbook chỉ nói “tăng timeout và retry thật nhiều” thường nguy hiểm: nó che provider degradation, làm queue lớn và có thể tạo duplicate side effects nếu write HTTP không idempotent.


## 16. Low traffic, synthetic probes, missing telemetry và baseline động

Một hệ thống có thể không gọi Inventory trong 30 phút do ngoài giờ, nhưng vẫn cần biết Payment API còn reachable trước giờ cao điểm. Ngược lại, một alert `0 calls in 5m` có thể do **khách hàng không có nhu cầu**, chứ không phải provider down.

### Tách bốn trạng thái

| Trạng thái | Bằng chứng | Alert đúng |
| --- | --- | --- |
| Không có user traffic theo lịch bình thường | Synthetic vẫn khỏe, app scraper up | Không page chỉ vì `0 requests` |
| Không có user traffic nhưng **đáng lẽ** cron/job phải chạy | Scheduled job missing, queue tăng | Job scheduling/integration pipeline alert |
| Không có metrics vì exporter/scraper down | `up=0`, target discovery lỗi, remote-write fail | **Telemetry pipeline alert** |
| Provider thực sự không reachable khi ít traffic | Bounded synthetic GET/HEAD probe thất bại | Dependency availability alert |

### Thiết kế synthetic probe an toàn

Một synthetic probe **không** nên tạo charge thực, cấp quyền cho user, đặt hàng hay gây hiệu ứng bên ngoài để đo health. Chọn operation read-only có phạm vi credential riêng, timeouts/budgets và low rate:

```text
GET https://status.partner.example/v1/health
  request frequency: 1/minute from approved egress region
  connect timeout: 1s
  response deadline: 2s
  expected: HTTP 200 + documented small schema
  authentication: scoped synthetic credential, if needed
  allowed host: fixed
  no user data, no payment side effect
```

Một provider health endpoint có thể báo khỏe dù operation authorize của một merchant đang hỏng. **Probe chỉ chứng minh đường đi và semantics mà nó thực sự kiểm tra**, không thay thế canary/read-only contract tests cho nghiệp vụ.

### Các góc nhìn cần có với probe

- **Region:** probe từ nơi outbound traffic thật đi ra; một probe chạy trong một data center khác có thể không thấy network outage của ứng dụng.
- **TLS:** dùng verification chuẩn; không bỏ qua hostname/trust vì là probe.
- **DNS:** ghi resolver failure riêng với connect/TLS/HTTP failures.
- **Auth:** credential của probe phải có rotation/expiry alert, nhưng không để probe thay credentials thật khi tra cứu nghiệp vụ.
- **Sampling:** một probe/phút với 3/5 failures là một cảnh báo khả dụng, nhưng không đủ khẳng định tỷ lệ lỗi của 10.000 user calls.
- **Quota:** probes cũng dùng provider quota; frequency phải tuân thủ contract.

### Khi một số series mất sau deployment

Metric label/route thay đổi có thể khiến PromQL cũ **không còn match**. Trước rollout, so sánh:
- Số scrape targets healthy.
- HTTP attempt counters đã từng có samples.
- Names/labels sau exporter migration.
- Cardinality/churn và datasource permissions.
- Alert rule evaluation errors (Prometheus rules health).
- Có thể scrape endpoints mới trên tất cả replicas chưa?

Không xem dashboard “xanh vì không có đường đỏ” là bằng chứng phục hồi. Một dashboard đúng cần hiển thị **No data** khác **0 failures**; một recording rule không có series không nên bị coi là 0 nếu chưa có telemetry health xác nhận.

### Baseline theo giờ và anomaly detection

Các dependencies có chu kỳ theo giờ/ngày. P95 900 ms lúc 19:00 có thể bình thường với bulk export nhưng quá chậm cho checkout lúc 09:00. Có thể:
1. Định nghĩa **ngưỡng cứng theo SLO** trước.
2. Ghi baseline lịch sử theo operation, region, payload size class (low-cardinality).
3. Thêm anomaly warning khi latency tăng >2× baseline trong thời gian đủ dài.
4. Luôn có traffic/sample gate và hard SLO guard; anomaly detection không thay thế error-budget alert.
5. Kiểm tra những thay đổi do traffic mix, release, data size hoặc SDK update chứ không vội kết luận provider outage.

Đừng xây alert dựa vào p95 lịch sử mà không có **ngưỡng tuyệt đối**: baseline có thể dần suy giảm và biến “ngày càng chậm” thành bình thường.

## 17. Kiểm thử metrics và alert rules bằng fault injection

Một alert không được kiểm thử có thể bị hỏng trong nhiều tháng: metric name thay đổi, status/exception class bị map sai, label biến mất hoặc `for` delay dài hơn incident. Cần kiểm thử theo ba tầng:

1. **Instrumentation unit tests:** request/timeout/response phải sinh đúng metrics và labels, mỗi attempt đếm đúng một lần.
2. **HTTP integration tests:** MockWebServer mô phỏng response chậm, HTTP 503, reset, body bị ngắt để kiểm tra adapter/transport behavior.
3. **Alert rule tests:** PromQL recordings, volume gate, sustained windows, no-data và severity phải firing/không firing đúng từ synthetic time series.

### 17.1. JUnit Jupiter + MockWebServer: timeout không phải 5xx

Giả sử dùng lớp `MeteredJdkHttpClient` ở mục 12, Micrometer `SimpleMeterRegistry` và MockWebServer 4.x:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpTimeoutException;
import java.net.http.HttpResponse;
import java.time.Duration;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.SocketPolicy;
import org.junit.jupiter.api.Test;

class DependencyAttemptMetricsTest {
    @Test
    void responseTimeoutIsNotReportedAsHttp5xx() throws Exception {
        try (MockWebServer server = new MockWebServer();
             SimpleMeterRegistry registry = new SimpleMeterRegistry()) {

            // Server chấp nhận socket nhưng không trả response.
            server.enqueue(new MockResponse()
                    .setSocketPolicy(SocketPolicy.NO_RESPONSE));
            server.start();

            HttpClient transport = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofMillis(500))
                    .build();
            var metered = new MeteredJdkHttpClient(
                    transport, registry, "payments");

            HttpRequest request = HttpRequest.newBuilder(
                    server.url("/v1/health").uri())
                    .timeout(Duration.ofMillis(300))
                    .GET()
                    .build();

            assertThrows(HttpTimeoutException.class,
                    () -> metered.sendSmall(request, "health_check"));

            assertEquals(1.0,
                    registry.get("outbound.http.attempts")
                            .tags("dependency", "payments",
                                  "operation", "health_check",
                                  "result", "response_timeout")
                            .counter().count());
            assertEquals(1L,
                    registry.get("outbound.http.attempt.duration")
                            .tags("dependency", "payments",
                                  "operation", "health_check",
                                  "result", "response_timeout")
                            .timer().count());
        }
    }

    @Test
    void upstream503HasHttpStatusInsteadOfNetworkTimeout()
            throws Exception {
        try (MockWebServer server = new MockWebServer();
             SimpleMeterRegistry registry = new SimpleMeterRegistry()) {

            server.enqueue(new MockResponse()
                    .setResponseCode(503)
                    .addHeader("Retry-After", "2"));
            server.start();

            var transport = HttpClient.newHttpClient();
            var metered = new MeteredJdkHttpClient(
                    transport, registry, "payments");

            var request = HttpRequest.newBuilder(
                    server.url("/v1/health").uri())
                    .timeout(Duration.ofSeconds(2))
                    .GET()
                    .build();

            HttpResponse<byte[]> response =
                    metered.sendSmall(request, "health_check");

            assertEquals(503, response.statusCode());
            assertEquals(1.0,
                    registry.get("outbound.http.attempts")
                            .tags("dependency", "payments",
                                  "operation", "health_check",
                                  "result", "http_5xx")
                            .counter().count());
        }
    }
}
```

Các timeouts nhỏ dùng cho test có thể dao động trên CI; thiết kế production tests nên có budget đủ ổn định và chống race. `SocketPolicy.NO_RESPONSE` tạo tình huống server không trả response, nhưng **không chứng minh per-phase classification chính xác** nếu transport ném loại exception khác theo môi trường. Với deterministic unit test, có thể truyền fake transport ném typed exception và assert taxonomy; với integration test, kiểm tra **HTTP effects và counter ownership**.

### 17.2. Kiểm thử lỗi kết nối và body bị cắt

| Fault injection | Kết quả cần assert |
| --- | --- |
| Host sai không resolve | DNS classification nếu adapter nhận dạng đúng cause |
| Port không có listener | Connect refused, không có HTTP status |
| Kết nối bị chặn/blackhole | Connect timeout; test ở network-test environment có kiểm soát |
| TLS certificate/hostname sai | TLS error, không retry như transient 503 |
| Hết pool acquire deadline | Pool timeout, phân biệt provider response time |
| Server trả HTTP 503 | `http_5xx`, HTTP status được giữ |
| Server trả HTTP 429 với Retry-After | `http_429`, retry policy có delay và budget |
| Response headers chậm hơn deadline | Response timeout hoặc total deadline theo class |
| Headers 200 rồi cắt body | Incomplete body error, không tính successful domain parse |
| Gzip trả body nén rất nhỏ nhưng decoded quá lớn | Byte cap decoded, không OOM |
| Client cancel request vì user rời màn hình | `cancelled` theo policy, không luôn tính provider outage |
| Retry 3 attempts cho một operation thành công | 3 attempt results, 1 logical success |
| HTTP 200 trả JSON sai schema | Transport success có thể có, nhưng logical operation contract error |
| POST timeout sau server side-effect | Attempt timeout; business outcome UNKNOWN cho đến reconciliation |
| Metrics exporter hỏng | Alert telemetry unhealthy riêng, không tắt business paging mù |

**Không dùng test POST charge thật** để đo mạng hoặc cảnh báo; nếu phải test write flow, dùng sandbox/fake provider có idempotency và không phát sinh giao dịch tài chính.

### 17.3. Kiểm thử alert expression

Với Prometheus có thể dùng:

```bash
promtool check rules outbound-alerts.yml
promtool test rules outbound-alerts-test.yml
```

Đây là các lệnh **để học viên chạy trong môi trường phù hợp**, không phải bước đã thực thi trong bài. Các rule files trong ví dụ cần được tách ra thành một file cấu hình thực và có test fixtures trước khi dùng.

Kiểm tra tối thiểu:

| Test case | Alert mong đợi |
| --- | --- |
| Payment error ratio 2% ở 5m, 2% ở 1h, 200 ops/5m | Fast-burn firing sau `for` |
| Error ratio 2% ở 5m nhưng 0.1% ở 1h | Fast-burn không firing |
| Error ratio 3% nhưng 4 ops/5m | Timeout ratio gate không firing; có thể synthetic/low traffic alert |
| Provider healthy, 10.000 ops/5m | Không firing |
| HTTP 503 tăng, DNS errors không tăng | HTTP 5xx rule firing, connection-error rule không bị gán sai |
| TLS errors tăng, HTTP statuses hoàn toàn không có | Connection-error alert firing nếu đủ sample |
| 0 requests do ngoài giờ | Không giả lập 0% error như số liệu đo được |
| Target biến mất, `up=0` | Monitoring/telemetry alert firing |
| Metric label `dependency` đổi sau SDK upgrade | Test phát hiện no data/rule không match |
| P95 >1s nhưng 10 samples | Latency alert không firing vì sample gate |
| P95 >1s trong 10m với ≥100 samples | Alert firing sau `for:10m` |
| Issue hồi phục 2m rồi lại tái phát | Kiểm tra reset `for`/flapping behavior |
| Alertmanager nhận 20 pod alerts cùng dependency | Grouping/inhibition hoạt động như policy |
| Backend exporter down | Không có kết luận “provider đã khỏe” chỉ vì thiếu metrics |

### 17.4. Test khả năng phục hồi sau lỗi

Sau mỗi fault injection, chạy thêm một request **hợp lệ** qua cùng client/pool để chắc rằng:
- Pooled connections/response streams được release.
- Không còn request/subscription kẹt hoặc pending acquire tăng vô hạn.
- Metrics cho request mới vẫn cập nhật đúng.
- Retry count không tăng vĩnh viễn.
- Không có error logs chứa tokens/cookies/body.
- Histogram observations không bị đếm đôi sau exception/retry.
- Correlation trace có đủ parent-child relationship mà không duplicate spans.

Có thể kiểm tra các dashboards/synthetic alerts bằng cách bơm traffic vào **test namespace riêng**, tránh khiến production paging thật nhận notifications do bài test.


## 18. Case study: báo động Checkout bị chậm dù HTTP 500 chưa tăng

Một hệ thống `order-gateway` gọi:
- `payments.authorize` — bắt buộc, timeout toàn logical operation 2 giây, business SLO 99,9%;
- `inventory.lookup` — bổ sung, có thể degrade thành “chưa biết tồn kho” theo contract;
- `customer-profile.read` — optional, cho phép fallback khi không tiết lộ dữ liệu sai.

Hệ thống vừa nâng traffic gấp ba sau một chiến dịch. Trong 15 phút, Payment API không tăng HTTP 500; nhưng có nhiều client-side timeouts, pool acquire queue và retry chồng lấp.

### 18.1. Dữ liệu quan sát ban đầu

**Ví dụ minh họa với số liệu giả định:**

| Chỉ số | Trước chiến dịch | Khi xảy ra sự cố |
| --- | --- | --- |
| Payment logical operations / 5m | 2.000 | 6.000 |
| Payment logical failures/deadlines / 5m | 2 | 120 |
| Payment SLI error ratio | 0,10% | **2,00%** |
| Error budget burn với SLO 99,9% | 1× | **20×** |
| Payment HTTP attempt p95 | 180 ms | 1.350 ms |
| Payment HTTP 5xx ratio | 0,3% | 0,4% |
| Connection pool pending acquisitions | 0–3 | 120 |
| Pool acquisition timeouts / 5m | 0 | 180 |
| Average attempts / logical operation | 1,03 | 2,4 |
| Inventory optional fallback ratio | 1% | 2% |

Tính toán ở đây cố tình cho thấy **logical failures tăng nhưng provider HTTP 5xx gần như không tăng**. Nếu chỉ alert bằng status 5xx, hệ thống sẽ bỏ lỡ phần lớn tác động.

### 18.2. Quy trình điều tra

**Bước A — Alert firing.** Với error ratio 2%, SLO 99,9% tạo 20× burn. Nếu cả 5m và 1h đã vượt 14,4× cùng đủ traffic, fast-burn alert sẽ page. Nếu sự cố chỉ mới xảy ra 15 phút, cửa sổ 1h có thể **chưa** vượt threshold dù 5m đã cao; warning timeout/pool saturation giúp phát hiện sớm.

**Bước B — Phân tích phase.** HTTP 5xx gần như không đổi. Pool acquire pending tăng và acquisition timeout xuất hiện. Dashboard per-pod cho thấy hầu hết clients đang chờ slot; duration của HTTP call kéo dài làm connection giữ lâu.

**Bước C — Tìm nguyên nhân.** Trace cho thấy payment request 1 timeout sau 700 ms, retry 2 chờ backoff và acquire pool, retry 3 đến khi global deadline hết. Các retries làm tăng traffic amplification và chiếm slot, khiến request mới tiếp tục chậm.

**Bước D — Mitigation có kiểm soát.** Giảm số retries, đặt per-operation deadline không được reset, giới hạn concurrency bằng bulkhead, giữ provider HTTP pool/rate limiter trong quota. Không tăng pool vô hạn nếu provider thực sự quá tải. Với payment POST có side effect và timeout không rõ kết quả, không tạo idempotency key mới; dùng reconciliation theo provider contract.

**Bước E — Phục hồi.** Theo dõi logical operation success/deadline ratio, p95 attempts, pending acquire, retries/operation, UNKNOWN backlog và throughput ổn định. Synthetic probe có thể giúp xác nhận egress path, nhưng không thể tự chứng minh mọi payment đã hoàn tất.

**Bước F — Hậu kiểm.** Điều chỉnh timeout hierarchy, retry budget và alerts. Test lại sự cố với fault injection, kiểm tra performance/queue hồi phục sau provider chậm, không để alert 5xx là tín hiệu duy nhất.

### 18.3. Ba sai lầm thường gặp từ case này

1. **“HTTP 500 vẫn thấp nên provider khỏe.”** Sai: nhiều requests không nhận được response nên không có status; client pool cũng có thể tự nghẽn.
2. **“P95 latency cao thì tăng client timeout lên 30 giây.”** Có thể khiến pool bị giữ lâu hơn và làm trải nghiệm người dùng tệ hơn; phải nhìn end-to-end budget và root cause.
3. **“Retry thêm một lần để tăng success rate.”** Với overload, retries có thể tăng độ trễ và khuếch đại tải, đặc biệt nguy hiểm cho POST không có idempotency.

### 18.4. Câu hỏi tự kiểm tra

1. Một request DNS fail có HTTP status không?
2. `ConnectTimeoutException` và HTTP `504` có cùng ngữ nghĩa không?
3. Vì sao timeout ở pool acquire chưa chắc là provider down?
4. Một HTTP 200 mới nhận headers có đủ bằng chứng body đã được đọc xong không?
5. HTTP attempt metric và logical operation metric khác nhau khi retry?
6. Nếu 3 attempts, 2 lỗi rồi 1 thành công, attempt error ratio và operation error ratio là bao nhiêu?
7. Một HTTP POST timeout có cho phép tính payment terminal failure ngay không?
8. P95 của từng pod có nên được cộng/trung bình để tính p95 toàn cụm?
9. Histogram `le="1"` đo điều gì?
10. Tại sao cần đủ samples/traffic gate trước khi page theo p95/tỷ lệ lỗi?
11. Với SLO 99,9%, error rate 2% tương ứng bao nhiêu lần burn?
12. Vì sao 14,4× burn tương ứng 1,44% error ratio chỉ với SLO 99,9%?
13. Cảnh báo 5m rất cao nhưng 1h chưa vượt threshold có nên lập tức coi fast-burn hai cửa sổ đã đạt không?
14. HTTP 429 nên được phân loại giống TLS handshake failure không?
15. `up=0` nghĩa provider chắc chắn bị outage hay chỉ monitoring target không scrape được?
16. `0 requests` trong 5m có nhất thiết là lỗi không?
17. Vì sao synthetic GET health không chứng minh API thanh toán luôn hoạt động?
18. Những trường nào không được đưa vào metric labels?
19. Tracing sampling 1% có thay counter SLO được không?
20. Với WebClient, `Mono.timeout` có xác định được chính xác TCP/TLS/read phase không?
21. Vì sao cần kiểm tra cancellation cleanup sau test HTTP reset?
22. Nếu framework đã instrument `http.client.requests`, thêm Timer cùng tên có thể gây gì?
23. Một alert nên có những metadata/runbook nào để action được?
24. Khi Payment có nhiều retries nhưng cuối cùng thành công, vì sao cả alert symptom và logical SLO vẫn có giá trị?
25. Vì sao việc retry POST khi timeout phải xét idempotency key và outcome UNKNOWN?
26. Mẫu số của timeout ratio và mẫu số của business SLI có được hoán đổi không?
27. Vì sao một histogram không có bucket `le="1"` không chứng minh chính xác slow fraction >1s?
28. Khi exporter biến mất, có được mặc định error rate bằng 0 không?
29. Alert p95 dành cho bulk export có nên dùng cùng threshold với GET JSON 2 KiB không?
30. Điều gì chứng minh một đợt incident thực sự kết thúc ngoài việc p95 giảm?

**Gợi ý trả lời:** (1) Không. (2) Không, một bên client exception, một bên HTTP response. (3) Pool nội bộ quá tải/leak. (4) Không. (5) Attempts đếm mỗi lần gửi; operation đếm logical result. (6) Attempts 2/3, operation 0/1. (7) Không, có thể UNKNOWN. (8) Không, cộng bucket rates rồi tính percentile. (9) Requests có duration không quá 1 giây nếu bucket tồn tại. (10) Tránh đánh giá từ mẫu nhỏ. (11) 20×. (12) 14,4×0,001=0,0144. (13) Không; cả hai cửa sổ phải thỏa. (14) Không. (15) Monitoring scrape failure. (16) Không. (17) Probe chỉ test một path/credential. (18) Token, user ID, raw URI, exception message, signed URL. (19) Không. (20) Không. (21) Tránh leak pool/buffer/futures. (22) Đếm đôi/metrics không nhất quán. (23) Dependency, impact, owner, severity, thresholds/window, dashboard/runbook. (24) Attempt degradation cảnh báo sớm; operation SLI đo user impact. (25) Tránh duplicate effect. (26) Không. (27) Thiếu boundary chuẩn. (28) Không. (29) Không. (30) SLO/error ratios ổn, retry/pool/UNKNOWN backlog phục hồi và tests/probes xác nhận.

## 19. Checklist vận hành và tài liệu tham khảo

### 19.1. Checklist instrumentation

- [ ] Tách attempt-level HTTP metric khỏi **logical operation outcome** và ingress SLO.
- [ ] Định nghĩa điểm bắt đầu/kết thúc latency: pool wait, connect, headers, full-body, retries và business completion.
- [ ] Phân loại pool acquire, DNS, TCP connect, TLS, response/read timeout, global deadline, reset, cancellation, HTTP 429/5xx và schema error.
- [ ] Không gắn HTTP status giả cho network error; không coi mọi 2xx là business success.
- [ ] Mỗi attempt được đếm đúng **một lần** ở một instrumentation owner; không double-count khi có interceptors/agents.
- [ ] Dùng histogram buckets phù hợp deadline/SLO; cộng buckets trước percentile, không tính trung bình pod p95.
- [ ] Đo retry amplification, pool pending/active, bytes/codec constraints và operation deadlines.
- [ ] Giữ metrics labels low-cardinality theo dependency, operation template, bounded result taxonomy, environment.
- [ ] Không đưa raw URLs/IDs, bearer token/cookies, exception message hoặc private body vào metrics/traces/logs.
- [ ] Bật client observations ở đúng RestClient/WebClient/JDK transport; xác minh actual meter names sau deploy.
- [ ] Exporter/Actuator Prometheus endpoints được kiểm soát bằng ACL/auth, không public.
- [ ] Có telemetry/scrape health riêng, không giả định “no data = zero failures”.

### 19.2. Checklist cảnh báo

- [ ] SLI/SLO và error budget rõ theo critical business operation, gồm eligibility và handling `UNKNOWN`.
- [ ] Page khi error-budget burn nhanh, dependency critical mất khả dụng hoặc user impact rõ.
- [ ] Warning cho timeout/connection/p95 degradation sớm, kết hợp số requests tối thiểu và thời gian sustained.
- [ ] Dùng multi-window/multi-burn-rate phù hợp SLO; tính threshold từ error budget, không copy 14,4× vô điều kiện.
- [ ] Có loại trừ/handling expected 4xx theo business contract; không tự loại failure để SLO đẹp hơn.
- [ ] Các alerts 429/5xx, pool saturation, DNS/TLS và timeout được phân biệt.
- [ ] Latency thresholds theo operation/response-size class; low traffic dùng probe hoặc long window.
- [ ] Có alert probe failures, scraper no-data, certificate/token expiry theo policy.
- [ ] Alert severity, owner, dependency, environment, dashboard và runbook rõ.
- [ ] Group/inhibit symptom storms hợp lý, audit silences; không suppress integrity/security alerts.
- [ ] Kiểm tra alert firing/recovery và false positives/false negatives khi update SDK/metric labels.

### 19.3. Checklist kiểm thử và ứng cứu

- [ ] Mock HTTP response timeout, connect refused, HTTP 429/503, TLS failure, lost body, oversized payload và malformed JSON.
- [ ] Unit tests xác nhận HTTP 503 có status còn DNS/TCP error không có status.
- [ ] Test một logical operation nhiều retries chỉ sinh **một** terminal business result.
- [ ] Test end-to-end timeouts/alerts có sample gate và duration `for`.
- [ ] Test `promtool check rules` và `promtool test rules` với lỗi 5m/1h, outage, no data và phục hồi.
- [ ] Test pool cleanup, DataBuffer release, JDK InputStream close và worker concurrency sau cancellation.
- [ ] Không chạy synthetic payment side effect thực để kiểm tra provider health.
- [ ] Trong runbook, đối chiếu business SLO, per-phase metrics, attempt retries, traces, provider status và pool saturation trước mitigation.
- [ ] Với POST mất response, không auto retry bằng key mới; follow idempotency/reconciliation contract.
- [ ] Post-incident review bổ sung threshold, tests, trace/log privacy và SLO/error budget policy.

### 19.4. Tài liệu tham khảo

- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — cú pháp cảnh báo, `for`, labels và annotations.
- [Prometheus — Recording Rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — recording expressions và evaluation.
- [Prometheus — Querying: Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `histogram_quantile`, `absent_over_time`.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/) — percentile estimation, histogram buckets và aggregation.
- [Prometheus — Unit Testing for Rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/) — `promtool test rules`.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/) — grouping, inhibition và silences.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) — multi-window, multi-burn-rate error-budget alerting.
- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/) — latency, traffic, errors và saturation.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — Micrometer, HTTP client observations, histogram configuration.
- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html) — ObservationRegistry và HTTP client observations.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP, status handling và timeout lifecycle.
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html) — counters, timers, histograms và tags.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html) — observation contexts và instrumented boundaries.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connection provider metrics, pool behavior, timeouts và cancellation.
- [OpenTelemetry — Semantic Conventions for HTTP](https://opentelemetry.io/docs/specs/semconv/http/) — HTTP client metric/span attributes và naming conventions.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/) — `traceparent`/`tracestate` và propagation.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — 408, 429, 502/503/504 và Retry-After semantics.
- [Java SE — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — connect/request timeout, response handlers và lifecycle.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/#mockwebserver) — mô phỏng HTTP responses, disconnect, no-response và fault injection.
