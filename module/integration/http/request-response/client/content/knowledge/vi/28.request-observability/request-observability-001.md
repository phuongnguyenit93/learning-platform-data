# Đo số request, tỷ lệ lỗi và độ trễ p50, p95, p99 theo hệ thống đích

Một ứng dụng OrderService gọi ba hệ thống ngoài: **Inventory** để lấy tồn kho, **Pricing** để tính giá và **Payment** để thu tiền. Dashboard tổng hợp cho thấy outbound requests có p95 = 150 ms và error rate 1%. Tuy nhiên, khi tách theo hệ thống đích, **Inventory** có p95 = 70 ms, **Pricing** có p95 = 400 ms, còn **Payment** có p99 = 5 giây và nhiều timeout. Con số gộp ban đầu đã che khuất downstream thật sự gây độ trễ checkout.

Một vấn đề khác: Một lần gọi Pricing logic được retry ba lần (503, 503, 200). Metrics HTTP ghi **3 attempts và 2 failures**, nhưng application nhận **một kết quả cuối thành công**. Nếu không phân biệt attempt và logical operation, dashboard có thể báo lỗi 66,7% trong khi tỷ lệ thao tác thất bại thực tế là 0% trong ví dụ đó.

Bài thuộc chương **Quan sát lời gọi** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`: thiết kế HTTP client tin cậy cho tích hợp dịch vụ, từ URI, headers, HTTP methods, responses đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường. Các ví dụ thực hành dùng **Java 21**, **Spring Framework 6.1 / Spring Boot 3.3**, **JDK HttpClient**, **Spring RestClient/WebClient**, **Micrometer/Observation**, **Prometheus** và **Grafana**.

**Đích học tập:** Biết xác định **mẫu số** trước khi tính tỷ lệ lỗi, **ranh giới thời gian** trước khi tính latency và **chiều hệ thống đích** trước khi nhóm dữ liệu. Đo được số requests, request rate, HTTP/transport/business failures, p50/p95/p99, số lần retry, đồng thời không làm lộ credentials hoặc tạo vô số time series vì nhãn cardinality cao.

## 1. Ba tín hiệu cốt lõi của outbound HTTP

Một dashboard client integration thường bắt đầu từ mô hình **RED**: **Rate**, **Errors**, **Duration**.

| Tín hiệu | Câu hỏi | Đại lượng |
|---|---|---|
| Request count | Đã ghi nhận bao nhiêu outbound HTTP exchanges? | Counter/timer count |
| Request rate | Trong một giây có bao nhiêu outbound exchanges? | req/s |
| Error rate | Trong số exchanges/operations, bao nhiêu thất bại theo định nghĩa? | % hoặc errors/s |
| Latency p50 | Một nửa số phép đo có thời gian không quá mức nào? | ms hoặc s |
| Latency p95 | 95% số phép đo không quá mức nào? | ms hoặc s |
| Latency p99 | 99% số phép đo không quá mức nào? | ms hoặc s |

**Ba chỉ số không thay thế nhau.** p50 đẹp nhưng p99 xấu là dấu hiệu long tail. Error rate thấp nhưng request volume đột biến có thể làm cạn connection pool. Request count lớn không nhất thiết có nhiều users; có thể do retry hoặc pagination.

### 1.1. “Theo hệ thống đích” nghĩa là gì?

Một HTTP client có thể gửi tới:

```text
orders-app
  ├── inventory.partner.example → /v1/stock/{sku}
  ├── pricing.partner.example   → /v1/quotes
  └── payment.partner.example   → /v1/charges
```

Mỗi endpoint có SLO, quota, retries, credential scope và failure modes khác nhau. Vì vậy metrics nên có **logical downstream** ổn định như `inventory`, `pricing`, `payment` — chứ không chỉ gộp `http.client.requests` của mọi máy chủ.

Có thể thêm operation đã được allowlist: `get-stock`, `create-quote`, `charge-payment`. Hostname thực tế từ HTTP observations vẫn có ích, nhưng cần nghĩ tới DNS aliases, load balancers, nhiều hosts cho cùng một logical service và chuyện đổi host khi rollout.

### 1.2. Đừng gọi client metrics là server metrics

- **Server-side inbound:** một request tới OrderService, ví dụ `GET /checkout`.
- **Client-side outbound:** OrderService gọi Pricing, Inventory hoặc Payment.
- Một inbound request có thể gây nhiều outbound attempts; tổng request counts của hai phía **không bằng nhau**.
- Server metrics đo từ góc nhìn OrderService tiếp nhận request; client metrics đo từ góc nhìn OrderService gọi dependency.
- Downstream có server metrics riêng; so sánh hai phía cần cùng time window, correlation và semantics, không mong counts khớp tuyệt đối.

### 1.3. Sơ đồ luồng đo

```mermaid
flowchart TD
    U["Checkout inbound request"] --> A["OrderService logical operation"]
    A --> I["Inventory HTTP attempt"]
    A --> P["Pricing logical call"]
    P --> P1["Attempt 1 → HTTP 503"]
    P --> P2["Attempt 2 → HTTP 503"]
    P --> P3["Attempt 3 → HTTP 200"]
    A --> M["Payment HTTP attempt"]
    I --> H["http.client.requests observations"]
    P1 --> H
    P2 --> H
    P3 --> H
    M --> H
    P --> L["integration outbound logical metric"]
    H --> O["Meters by downstream/status/operation"]
    L --> O
    O --> D["Rates + error ratios + p50/p95/p99"]
```

Ở sơ đồ, **HTTP attempts** và **logical call** được đo ở những tầng khác nhau. Phải đặt measurement boundary rõ trước khi gắn labels.

## 2. Hai đơn vị đo phải tách: HTTP attempt và logical operation

| Đơn vị | Đếm cái gì? | Dùng để đánh giá |
|---|---|---|
| HTTP attempt | Một lần thực sự đi qua HTTP client exchange/instrumentation boundary | Tải lên downstream, errors HTTP, retry amplification, connection pool |
| Logical outbound operation | Một lần nghiệp vụ yêu cầu adapter hoàn thành tác vụ, có thể gồm nhiều attempts | Success rate cuối cùng, SLO của phụ thuộc từ góc ứng dụng, business deadline |
| Inbound business operation | Một yêu cầu người dùng hoặc job application | Customer-visible availability/latency |
| Transport-level attempt | Có thể có connect/DNS/proxy retries trước khi một exchange hoàn tất | Khi cần phân tích chi tiết network stack |

### 2.1. Ví dụ retry khuếch đại

```text
Pricing.quote() logical call #A
  attempt 1: HTTP 503, 120 ms
  retry backoff: 100 ms
  attempt 2: HTTP 503, 170 ms
  retry backoff: 200 ms
  attempt 3: HTTP 200, 90 ms
  decode + validation: 20 ms
  final outcome: SUCCESS
```

Giả sử chưa tính overhead khác:

- **Logical operations:** 1.
- **HTTP attempts:** 3.
- **HTTP failure attempts:** 2.
- **HTTP attempt failure rate trong chuỗi:** `2/3 = 66,7%`.
- **Logical failure rate trong chuỗi:** `0/1 = 0%`.
- **Tổng duration logic:** xấp xỉ `120+100+170+200+90+20=700 ms`.
- **Latency per attempt:** 120 ms, 170 ms, 90 ms, không bao gồm backoff giữa attempts.

Không kết luận “Pricing khả dụng 100%” từ **một mẫu**; ví dụ chỉ cho thấy cách đặt mẫu số. Nếu hệ thống đo HTTP attempts ở tầng thấp hơn và retry xảy ra **bên trong transport** mà không tạo observation mới cho mỗi attempt, số liệu có thể khác — cần test bằng mock server và kiểm xem interceptor/Observation nằm ngoài hay trong retry decorator.

### 2.2. Kết quả của operation có thể khác HTTP status cuối

Ví dụ HTTP 200 chứa business envelope `{"code":"PAYMENT_REJECTED"}`. HTTP attempt kết thúc bằng 2xx nhưng nghiệp vụ đã thất bại theo quy tắc của Payment. Ngược lại HTTP 404 từ Inventory có thể biểu diễn “SKU không tồn tại” — đôi khi là một **kết quả domain bình thường**, không phải dependency outage.

**Không dùng một tỷ lệ lỗi duy nhất cho mọi mục đích.** Đặt tên rõ `http_attempt_failure_ratio`, `logical_failure_ratio` và `business_rejection_ratio`. Mỗi tỷ lệ có tử số và mẫu số khác nhau.

## 3. Request count và request rate: Counter khác Gauge

Một **monotonic counter** tăng theo số sự kiện hoàn thành, như `http_client_requests_seconds_count` do Timer xuất ra trên Prometheus, và thường reset khi process restart. Để đo tốc độ trong cửa sổ thời gian, dùng `rate()` hoặc `increase()` phù hợp.

### 3.1. Công thức

Cho \(N(t)\) là tổng count từ lúc khởi động process:

\[
\text{request rate}_{[t_1,t_2]}
\approx \frac{\Delta N}{t_2-t_1}
\]

Trong Prometheus, `rate(counter[5m])` xử lý counter reset và ước lượng rate trên cửa sổ 5 phút; không tự lấy chênh lệch hai mẫu scrape mà bỏ qua process restart.

Ví dụ một downstream nhận 12.000 attempts trong 10 phút:

\[
\bar{r}=\frac{12{,}000}{10\times60}=20\ \text{requests/second}
\]

Con số 20 req/s là trung bình, không cho biết trong vài giây đầu có burst lên 500 req/s hay không.

### 3.2. Counter không đo số requests đang chạy

| Meter | Trường hợp dùng |
|---|---|
| Counter/Timer count | Bao nhiêu operations/attempts đã hoàn tất |
| Gauge | Bao nhiêu requests đang inflight tại thời điểm scrape |
| LongTaskTimer | Có bao nhiêu operations dài đang chạy và tổng thời gian active |
| Histogram buckets | Phân bố durations để tính quantiles/SLO thresholds |
| Timer totalTime | Tổng thời gian đã ghi, tính average với count |
| Pool lease/pending Gauge | Số connections đã thuê/chờ lấy từ pool |

**Không tính request rate bằng Gauge.** Một Gauge có thể tăng rồi giảm, còn Counter của completed calls chỉ tăng. Muốn biết saturation, theo dõi cả `inflight`, pool acquisition wait và queue depth.

### 3.3. Requests đã bắt đầu và đã hoàn tất

Counter đo tại thời điểm **finish** có thể bỏ lỡ các operations đang treo cho tới khi chúng hoàn tất. Nếu mục tiêu là traffic vào client thật sự, có thể có hai metrics:

- `outbound.started` tăng ngay trước exchange.
- `outbound.completed` tăng khi exchange kết thúc với success/failure/cancel.

Hiệu số tích lũy bắt đầu - hoàn tất gần giống inflight, nhưng không phải Gauge thay thế hoàn hảo: restart, timeout/cancellation, asynchronous contexts và missing finally đều ảnh hưởng. Dùng một inflight Gauge/LongTaskTimer chuyên dụng khi cần.

### 3.4. Đếm response không đồng nghĩa đếm calls

Một HTTP response 429 không có business data vẫn tính một HTTP attempt. DNS failure không có HTTP status cũng tính một attempt đã được thực thi qua client instrumentation boundary. Một operation bị circuit breaker từ chối **trước khi gửi request** không được đếm là HTTP attempt, nhưng nên được đếm như một logical operation rejected.

Nếu metrics chỉ tăng sau khi parse JSON thành công, chúng **bỏ sót lỗi decode, HTTP 5xx và transport exceptions**, khiến error rate giả thấp.

## 4. Định nghĩa tỷ lệ lỗi trước khi tính toán

Một “error rate” hữu ích cần **định nghĩa toán học rõ**:

\[
\text{error rate}=\frac{\text{errors trong cửa sổ}}{\text{eligible requests trong cùng cửa sổ}}\times 100\%
\]

**Tử số và mẫu số phải cùng cấp đo**, cùng downstream, cùng operation, cùng khoảng thời gian và cùng loại events. Không chia số lỗi logical operations cho số HTTP attempts.

### 4.1. Có ít nhất bốn loại lỗi

| Loại | Ví dụ | Có HTTP status? | Cách nhìn |
|---|---|---|---|
| HTTP 5xx | 500/502/503/504 | Có | Thường là upstream/gateway failure |
| HTTP 4xx | 400/401/403/404/409/422/429 | Có | Nhiều khi caller/business error, 429 là rate limit; policy tùy API |
| Network/transport | DNS, connect timeout, reset, TLS handshake | **Không nhất thiết** | HTTP attempt thất bại trước response |
| Business/contract | HTTP 200 nhưng code=FAILED hoặc JSON schema sai | Có thể 200 | Failure của integration/domain, không tự thành HTTP 5xx |
| Cancellation | Caller hủy, deadline hết, WebClient cancel | Có thể không | Phải đặt policy riêng: cancel do user hay timeout |
| Circuit breaker/bulkhead reject | Từ chối trước HTTP network | Thường không | Logical failed/rejected, không HTTP attempt |
| Decode/response-body error | Body malformed, truncated, oversized | Có thể status 200 | Phụ thuộc measurement boundary |

### 4.2. “5xx error ratio” không bằng “dependency failure ratio”

Định nghĩa hẹp:

\[
E_{5xx}=
\frac{\#(\text{HTTP 5xx responses})}
{\#(\text{all outbound HTTP attempts})}
\]

Nó **không bắt** DNS/SSL/socket timeout hoặc connection reset. Một API bị hoàn toàn mất DNS sẽ có 0 response 5xx nhưng outage 100%.

Định nghĩa kỹ thuật rộng hơn có thể dùng:

\[
E_{\text{technical}}=
\frac{\#(5xx\ \text{or selected}\ 429\ \text{or transport failures})}
{\#(\text{eligible HTTP attempts})}
\]

Tập selected HTTP statuses phải được **documented**. Không mặc định đếm mọi 4xx là lỗi dependency; 400 do request invalid thường là application bug/caller error. 429 có thể là capacity/quota signal quan trọng nên cần dashboard riêng ngay cả khi đưa vào technical numerator.

### 4.3. Business failure ratio tách khỏi technical failure ratio

Một Payment API có thể trả 200 cho yêu cầu đã xử lý và `paymentStatus=DECLINED`. Đây là business outcome bình thường đối với card decline, dù transaction không thành công; không phải “Payment service unavailable”. Nên có metric `payment.declined` riêng.

Nếu Pricing trả `code=TOKEN_EXPIRED` trong 200, đó là auth/session failure của integration. Có thể được tính vào logical failure ratio, nhưng không tự biến thành HTTP status 401 trong logs/metrics.

### 4.4. Ví dụ tính ratio có mẫu số rõ

Giả sử trong 5 phút, Inventory nhận **10.000 HTTP attempts**:

| Kết quả | Số attempts |
|---|---:|
| 2xx | 9.600 |
| 4xx khác 429 | 200 |
| 429 | 50 |
| 5xx | 120 |
| Transport failure trước HTTP response | 30 |
| **Tổng** | **10.000** |

Từ đó:

- HTTP 5xx ratio: `120/10000 = 1,20%`.
- Transport failure ratio: `30/10000 = 0,30%`.
- Throttling (429): `50/10000 = 0,50%`.
- Technical failure theo policy "5xx + transport + 429": `(120+30+50)/10000 = 2,00%`.
- Nếu coi mọi 4xx là lỗi thì numerator tăng thêm 200; **đó là metric khác**, không được gọi cùng tên mà không giải thích.

Đối với một inventory GET, 404 có thể diễn giải như “SKU không tìm thấy”, nhưng với query SKU hợp lệ mà phải tồn tại trong catalog, tần suất 404 tăng vẫn đáng theo dõi. **Classification giữ cả HTTP status lẫn ý nghĩa operation**.

### 4.5. Tránh chọn mẫu số sai khi retry

Nếu 100 logical Pricing calls mỗi call có tối đa 3 attempts, tổng 150 HTTP attempts, trong đó 20 attempts là 503 nhưng chỉ 5 logical calls thất bại cuối cùng:

- Attempt error ratio: `20/150 ≈ 13,33%`.
- Logical failure ratio: `5/100 = 5,00%`.

Dùng hai tỷ lệ trên trong cùng dashboard để phân biệt chất lượng network với xác suất customer/application phải chịu lỗi cuối cùng.

## 5. Độ trễ: đo từ đâu đến đâu?

Một “latency 200 ms” phải chỉ rõ ranh giới. Có nhiều giai đoạn:

```mermaid
flowchart LR
    A["Begin logical call"] --> B["Pool acquire/queue"]
    B --> C["DNS + TCP connect"]
    C --> D["Proxy/TLS handshake"]
    D --> E["Write request"]
    E --> F["Wait for response headers"]
    F --> G["Read body"]
    G --> H["Decode + validate"]
    H --> I["Business result"]
    F -.-> R["Retry backoff if failed"]
    R -.-> B
```

### 5.1. Các loại duration thường gặp

| Duration | Khoảng thời gian | Có bao gồm retry/backoff? |
|---|---|---|
| Connect time | Bắt đầu connect → socket established | Không, theo một connection attempt |
| Pool acquire wait | Chờ lease/stream capacity | Tùy HTTP library |
| TLS handshake | Negotiation/cert verification | Không, theo từng handshake |
| Time to first byte (TTFB) | Gửi request → byte response đầu | Không đồng nghĩa full response |
| HTTP client exchange duration | Boundary observation quanh request/response exchange | **Phụ thuộc** framework/BodyHandler/lifecycle |
| Body download duration | Headers/body start → tiêu thụ đủ body | Tùy streaming/aggregate |
| Decode/validate duration | Bytes → DTO + business invariant | Có thể nằm ngoài HTTP observation |
| Logical operation duration | Gọi adapter → kết quả cuối/error | Thường có all attempts, backoffs, decode/fallback |
| User-facing request latency | Inbound → HTTP response tới user | Thêm database, CPU, application orchestration |

Không giả định metric `http.client.requests` của mọi client/mode đều đo **full body streamed**; xác minh observation stop point bằng tests với slow body. Với WebClient trả `Flux<DataBuffer>`/JDK `BodyHandlers.ofInputStream()`, response headers có thể tới trước khi body tiêu thụ xong. Nên bổ sung một operation-level timer nếu mục tiêu là thời gian **đến khi đã xử lý xong dữ liệu**.

### 5.2. Monotonic clock cho duration

Đo elapsed bằng `System.nanoTime()`/Micrometer Timer, không dùng `System.currentTimeMillis()` trừ timestamps cho logs. Đồng hồ wall-clock có thể bị NTP/time adjustments, gây duration âm hoặc sai.

```java
long startedAt = System.nanoTime();
try {
    return doWork();
} finally {
    long elapsedNanos = System.nanoTime() - startedAt;
    // Record nonnegative duration with a Timer.
}
```

Không log `elapsedNanos` thành milliseconds mà không chuyển đơn vị; Prometheus Timers thông thường xuất durations theo **seconds**, dù Java đo bằng nanoseconds.

### 5.3. Latency của failure có cần tính không?

Nếu chỉ record successful requests, p95 nhìn rất nhanh khi mọi slow requests timeout. Thường nên:

- Đo duration của **mọi completed HTTP attempts**, kể cả HTTP 5xx/network errors/cancel.
- Phân tách success/error với labels có cardinality thấp để phân tích.
- Đo operation latency tới **kết quả cuối**, kể cả khi retry thất bại.
- Nếu có timeout cap 2 s, histogram có thể dồn nhiều lỗi ở gần 2 s; giải thích rằng tail bị cắt do deadline.

Một số requests bị hủy trước khi bắt đầu network không nên xuất hiện trong HTTP attempt Timer nhưng nên xuất hiện trong logical timer.

## 6. p50, p95, p99: phân vị không phải trung bình

Cho danh sách \(N\) độ trễ đã sắp tăng dần:

\[
d_{(1)}\le d_{(2)}\le\cdots\le d_{(N)}
\]

Theo phương pháp **nearest rank** đơn giản, vị trí của p-quantile là:

\[
k=\lceil pN\rceil,\qquad q_p=d_{(k)}
\]

Các thư viện/hệ thống khác có thể dùng **interpolation/ước lượng histogram**, nên kết quả có thể khác nearest-rank trên cùng dữ liệu.

### 6.1. Ví dụ 20 requests

Giả sử latency tính bằng ms của 20 requests:

- 18 requests: 80 ms.
- Request thứ 19: 400 ms.
- Request thứ 20: 3.000 ms.

Đã sắp tăng dần. Ta có:

| Đại lượng | Cách tính | Kết quả |
|---|---|---:|
| p50 | ceil(0,50 × 20) = vị trí 10 | 80 ms |
| p95 | ceil(0,95 × 20) = vị trí 19 | 400 ms |
| p99 | ceil(0,99 × 20) = vị trí 20 | 3.000 ms |
| Average | (18×80 + 400 + 3.000)/20 | 242 ms |
| Maximum | Vị trí 20 | 3.000 ms |

Mặc dù **p50 chỉ 80 ms**, 5% requests cuối rất chậm. Dựa duy nhất vào trung bình 242 ms hoặc p50 sẽ bỏ sót tình huống người dùng chịu độ trễ 3 s.

### 6.2. Ý nghĩa thực tế

- **p50**: trải nghiệm trung vị; ít nhạy với outliers.
- **p95**: đuôi trễ của khoảng 5% requests chậm nhất; hợp với nhiều SLOs.
- **p99**: 1% requests chậm nhất; giúp thấy tail do pool saturation, GC, TLS/connect, retries.
- **Average**: có ích cho tổng thời gian/capacity, nhưng có thể bị skew mạnh bởi outliers.
- **Max**: nhạy với một số mẫu bất thường; không đại diện toàn volume.

**p95 = 400 ms không nghĩa là 95% requests mất đúng 400 ms**; nghĩa là ngưỡng thời gian để xấp xỉ 95% requests nằm ở hoặc dưới ngưỡng đó theo định nghĩa/ước lượng được dùng.

### 6.3. p99 cần sample size và window đủ lớn

Nếu một downstream chỉ có **10 requests trong 5 phút**, một p99 5 phút có thể gần như phản ánh maximum một sample, thay đổi mạnh giữa hai lần scrape. Ở 100 requests, top 1% tương ứng rất ít observations; kết luận nguyên nhân từ p99 đơn độc là không chắc chắn.

Khi hiển thị p95/p99, đặt bên cạnh:

- Sample count và request rate cùng cửa sổ.
- Error rate, timeout counts, retry counts.
- Histogram bucket density/coverage.
- Error bars/uncertainty hoặc cảnh báo “low traffic” khi phù hợp.
- Cùng aggregation window (ví dụ 5 phút cho tình hình nhanh, 30 phút/1 giờ cho xu hướng).

Không dùng `p99(5m)` của một service 2 req/phút như thể có độ tin cậy giống service 20.000 req/phút.

### 6.4. Percentiles không cộng/trung bình được như counts

Giả sử:

- Inventory có 10.000 attempts với p95 = 70 ms.
- Payment có 100 attempts với p95 = 2.000 ms.

Không thể tính overall p95 bằng `(70+2000)/2`, cũng không thể cộng hai p95. Percentile của tập hợp kết hợp phải được **tính lại từ các quan sát gốc hoặc histogram buckets được cộng**, không từ các percentile đã tính từng hệ thống.

Một biểu đồ “p95 toàn hệ thống” có thể che Payment chậm bởi traffic Inventory rất nhiều. Mặc định nên hiển thị **p50/p95/p99 theo downstream**, với một overall dashboard chỉ dùng làm góc nhìn bổ sung.

## 7. Histogram và summary: cách tính percentile có thể tổng hợp

Micrometer Timer có thể ghi:

- Count và total duration.
- Histogram buckets phù hợp Prometheus.
- Client-side percentile estimates theo từng meter ID.

Hai cách tính quantiles khác nhau:

| Cách | Ưu điểm | Hạn chế |
|---|---|---|
| Client-side percentiles, ví dụ `publishPercentiles(0.5,0.95,0.99)` | Tiện khi backend không hỗ trợ histogram quantile | **Không aggregatable** qua hosts/instances/tags |
| Percentile histogram, ví dụ `publishPercentileHistogram()` | Cộng buckets theo instance/destination rồi dùng `histogram_quantile` | Ước lượng phụ thuộc buckets, chi phí time series |
| SLO boundary buckets | Đếm số calls dưới các mốc latency quan trọng | Độ phân giải ngoài mốc SLO có thể thấp |
| Raw events/traces | Phân tích chi tiết từng request sampled | Dữ liệu lớn, sampling bias, không thay metrics RED toàn bộ |

### 7.1. Classic histogram trên Prometheus

Một timer `http.client.requests` khi được xuất thành Prometheus classic histogram thường có các series (tên được chuẩn hóa):

```text
http_client_requests_seconds_bucket{client_name="pricing.partner.example",le="0.1",...}
http_client_requests_seconds_bucket{client_name="pricing.partner.example",le="0.5",...}
http_client_requests_seconds_bucket{client_name="pricing.partner.example",le="+Inf",...}
http_client_requests_seconds_count{client_name="pricing.partner.example",...}
http_client_requests_seconds_sum{client_name="pricing.partner.example",...}
```

- `le` là **upper bound tính bằng giây**, inclusive; buckets là **cumulative**.
- `_count` là số completed measurements.
- `_sum` là tổng durations tính bằng giây.
- `histogram_quantile(0.95, ...)` ước lượng p95 từ các cumulative bucket counts.
- Tên metrics/tags cuối cùng phụ thuộc Prometheus registry, Micrometer phiên bản và convention. **Kiểm endpoint scrape thực tế** trước khi copy query.

### 7.2. Phải giữ nhãn le khi cộng classic buckets

Ví dụ PromQL:

```promql
histogram_quantile(
  0.95,
  sum by (le, client_name) (
    rate(http_client_requests_seconds_bucket[5m])
  )
)
```

Bỏ `le` khi group làm mất boundaries cần thiết để tính quantile. Cộng theo `client_name` giúp tổng hợp nhiều instances của **cùng downstream**. Nếu dùng native histograms, cấu trúc metric/query khác; bài này minh họa **classic histogram** do Micrometer/Prometheus thường dùng.

### 7.3. Quantile histogram chỉ là ước lượng

Các bucket giới hạn precision; giá trị p95 được ước lượng từ số quan sát trong mỗi bucket, không đọc lại exact sorted samples. Nếu buckets quá thưa quanh SLO 300 ms, quantile có thể không chính xác đủ để quyết định alert ngưỡng. Chọn `serviceLevelObjectives(Duration.ofMillis(...))` và min/max expected durations phù hợp nhu cầu.

Micrometer có thể phát nhiều buckets cho mỗi combination tags; **bật histograms cho mọi meter/dynamic URI** có thể gây bùng nổ time series. Chọn metric quan trọng, hạn chế cardinality, xem memory/network cost.

## 8. Thiết kế nhãn metrics theo hệ thống đích mà không tạo cardinality explosion

Metric name và **low-cardinality labels** nên đủ để tách các chiều có ý nghĩa, nhưng không làm xuất hiện một series mới cho mỗi request.

### 8.1. Bộ nhãn gợi ý

| Label | Ví dụ | Có nên dùng? | Lý do |
|---|---|---|---|
| `downstream` | inventory, pricing, payment | **Có** | Logical destination ổn định |
| `operation` | get-stock, quote, charge | Có nếu allowlisted | Tách API semantics/SLO |
| `method` | GET, POST | Có | HTTP semantics |
| `status` | 200, 429, 503, IO_ERROR | Có, bounded | Phân loại HTTP/transport |
| `outcome` | SUCCESS, SERVER_ERROR | Có, bounded | Phân nhóm kỹ thuật |
| `result` | success, timeout, contract_error | Có nếu taxonomy cố định | Operation result |
| `error_kind` | io, http_5xx, rejected, none | Có nếu bounded | Failure category |
| `attempt_kind` | initial, retry | Có nếu cần | Retry analysis |
| `service.instance.id` | deployment instance | Có ở resource metadata | Roll-up across replicas |
| `region/zone` | ap-southeast-1 | Có nếu tập hữu hạn | Tách network path |
| `client.name` | pricing.partner.example | Có nếu host scope bounded | Spring default HTTP client convention |
| `uri` | /v1/orders/{id} | Có nếu URI template | Không chứa giá trị path động |

### 8.2. Tránh high-cardinality labels

**Không dùng** các giá trị sau làm metric labels:

- Raw URL hoặc query: `/v1/orders?cursor=eyJ...`.
- `orderId`, `sku` hàng triệu giá trị, user ID, tenant ID trong hệ có nhiều tenants.
- Tracing span ID, request ID, correlation ID.
- Access tokens, API keys, Cookie/Set-Cookie, session ID, cursor.
- Error message chi tiết, exception message chứa dynamic data.
- HTTP header value tùy ý hoặc full body snippet.
- Exception full stack trace/serialized objects.

Số combinations labels tạo time series. Nếu có 10 downstream × 20 operations × 6 outcomes × 10 status classes/buckets × 70 histogram boundaries, lượng buckets lý thuyết tới **840.000 series** trước cả replicas — dù thực tế không phải mọi combination xuất hiện. Vì vậy chỉ thêm nhãn có mục đích, pre-normalize `status` hoặc operation nếu cần, và giữ số phép đo đủ để không đánh đổi khả năng vận hành.

### 8.3. Hostname thực khác logical service

Spring HTTP client observation có label `client.name` dựa vào **request URI host**. Nhưng cùng logical upstream có thể đi qua:

```text
inventory-a.partner.example
inventory-b.partner.example
inventory-int.partner.example
```

Nếu muốn dashboard theo "inventory" thay vì 3 hosts, cần có mapping chủ động:

- Metric logical operation cấp adapter dùng tag `downstream=inventory`.
- Hoặc custom `ClientRequestObservationConvention` thêm nhãn low-cardinality theo trusted configuration/request context.
- Hoặc mapping trên dashboard từ **một tập hosts cố định, kiểm chứng được**, không regex tùy tiện từ URL không tin.
- Hoặc service discovery/OTel resource metadata do hệ thống quản lý.

**Không suy logical upstream từ URL user input chưa validate**. Dynamic hostnames do request tạo ra có thể khiến `client.name` trở thành cardinality cao; điều này cũng báo hiệu phải kiểm SSRF.

### 8.4. URI template khác raw URI

Dùng `uri="/v1/orders/{id}"` thay vì `uri="/v1/orders/938417"`. Khi xây `RestClient/WebClient` với template expansion, framework thường có thể giữ template; nhưng nếu tự truyền absolute `URI`, một số observation implementations có thể dùng `uri="none"` nếu template không có, hoặc custom logic có thể lộ raw path. Kiểm actual exported tags.

Không "chữa" `uri=none` bằng cách gắn full URL vào metrics. Có thể bổ sung `operation=get-order` (allowlisted) cho metric logic.

### 8.5. High-cardinality trace attributes khác metric dimensions

Một URL đã sanitized có thể nằm ở span attribute để debug request cụ thể, nhưng **không** vì vậy mà được đưa nguyên vào metric labels. Trace attributes có thể vẫn chứa secrets và phải được redacted/sampled/retained đúng policy. “High-cardinality trong traces” không đồng nghĩa “được phép thu PII”.

## 9. Bộ metric model: từ HTTP attempt tới logical operation

Một thiết kế thực dụng gồm hai lớp metric:

| Metric nội bộ/Micrometer | Phạm vi | Ghi khi nào? |
|---|---|---|
| `http.client.requests` | HTTP exchange được Spring instrument | Framework observation khi exchange kết thúc |
| `integration.outbound.operation.duration` | Adapter logical call, retries và validation | Khi operation trả kết quả cuối/thất bại |
| `integration.outbound.attempt.duration` | HTTP attempt được tự instrument (nếu không có auto HTTP metrics) | Mỗi exchange qua JDK custom wrapper |
| `integration.outbound.retry.attempts` | Số retry **bổ sung** | Trước hoặc sau attempt retry theo định nghĩa |
| `integration.outbound.rejected` | Circuit breaker/bulkhead reject trước network | Khi reject |
| `integration.outbound.inflight` | Operations đang chạy | Gauge có tăng/giảm đúng |
| `integration.outbound.deadline.exceeded` | Overall deadline hit | Khi deadline kết thúc operation |
| `integration.outbound.response.bytes` | Bytes read (nếu cần) | Khi body tiêu thụ/closed |
| `integration.outbound.pool.pending` | Resource saturation | Từ pool-specific instrumentation |

**Không bắt buộc tạo tất cả.** Trước tiên kiểm Spring Boot/Micrometer/connector đã tự xuất gì. Nếu `http.client.requests` đã có cả Timer count/duration, không đăng ký một Counter thứ hai cùng tên cho cùng HTTP exchanges. Metric logic nên có **tên khác** và semantics khác.

### 9.1. Naming và source-of-truth

Mỗi metric phải có tài liệu:

- **Tên, unit:** seconds, bytes, calls.
- **Measurement boundary:** từ đâu tới đâu; có retries/body decode không?
- **Event type:** HTTP attempt, logical call, retry/rejection.
- **Result taxonomy:** HTTP 5xx, IO_ERROR, business decline, cancellation.
- **Tag allowlist:** downstream, operation, status/outcome.
- **Who instruments:** Spring Observation, custom JDK wrapper hoặc adapter.
- **Which code path:** RestClient/WebClient/JDK, proxy, fallback.
- **Whether sampling applies:** metrics cố gắng ghi toàn traffic; traces có thể sampled.

Nếu hai teams đặt tên giống nhau nhưng scope khác nhau, cộng metrics sẽ tạo con số sai hơn là thiếu dashboard.

### 9.2. Một Timer có sẵn count và total time

Với Micrometer Timer, Prometheus thường xuất:

```text
integration_outbound_operation_duration_seconds_count
integration_outbound_operation_duration_seconds_sum
integration_outbound_operation_duration_seconds_bucket
```

Timer count đã có thể cung cấp logical operation count. Không cần Counter `operation.count` cho cùng events trừ khi có yêu cầu riêng và đã kiểm double-count/correlation. Histogram buckets chỉ có khi được cấu hình hỗ trợ.

## 10. Spring Boot 3.3: instrumentation HTTP client có sẵn

Theo tài liệu **Spring Boot 3.3 Actuator**, Spring Boot instrument `RestTemplate`, `RestClient` và `WebClient` qua các **auto-configured builders**:

- `RestTemplateBuilder` cho RestTemplate.
- `RestClient.Builder` cho RestClient.
- `WebClient.Builder` cho WebClient.

Metric mặc định là **`http.client.requests`**. Nếu tự xây client/builder mà không áp ObservationRegistry/customizers, bạn có thể không có auto-observation. Trong Spring Framework, builder `observationRegistry(...)` cho phép cấu hình cụ thể; không có registry hợp lệ, observations có thể là no-op.

### 10.1. Dependencies và monitoring backend

Trong một Spring Boot 3.3 application, thường cần:

```xml
<!-- dependency fragment, quản lý versions bằng Spring Boot BOM -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Không cần tự hardcode Micrometer versions khi dùng Boot dependency management phù hợp. Prometheus scrape endpoint chỉ có nếu dependency/exporter và Actuator exposure được cấu hình. Đừng nhầm việc có `MeterRegistry` với việc đã cấu hình Prometheus scrape/job.

### 10.2. Dùng auto-configured RestClient.Builder

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
public class DownstreamClientsConfig {

    @Bean("inventoryClient")
    RestClient inventoryClient(RestClient.Builder builder) {
        return builder.clone()
                .baseUrl("https://inventory.partner.example")
                .build();
    }

    @Bean("pricingClient")
    RestClient pricingClient(RestClient.Builder builder) {
        return builder.clone()
                .baseUrl("https://pricing.partner.example")
                .build();
    }

    @Bean("paymentClient")
    RestClient paymentClient(RestClient.Builder builder) {
        return builder.clone()
                .baseUrl("https://payment.partner.example")
                .build();
    }
}
```

Trong Spring Boot, builder được auto-customized và Observations được áp theo cấu hình khi bạn inject builder được quản lý. `clone()` giúp giữ tách biệt các thay đổi builder; đồng thời cần kiểm Spring Boot customizers, request factory và metrics thực trong dự án, không giả định mọi `RestClient.create()` thủ công đều được instrument.

**Quan trọng:** Beans trên chỉ đặt base URL. TLS, credentials, timeout, retry, request factory, pool, custom URI tags và histogram config là các policy khác phải thiết kế thêm. Dùng các RestClient beans đúng nơi; không tự gắn một Bearer token cố định của user A vào shared default headers.

### 10.3. Dùng auto-configured WebClient.Builder

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class ReactiveClientsConfig {

    @Bean("pricingWebClient")
    WebClient pricingWebClient(WebClient.Builder builder) {
        return builder.clone()
                .baseUrl("https://pricing.partner.example")
                .build();
    }
}
```

Nếu không có auto-configured builder, cách explicit:

```java
import io.micrometer.observation.ObservationRegistry;

WebClient client = WebClient.builder()
        .baseUrl("https://pricing.partner.example")
        .observationRegistry(observationRegistry)
        .build();
```

Biến `observationRegistry` cần được cung cấp bởi Spring container/app; đoạn sau là snippet bên trong configuration method, không standalone class. Không tự đăng ký ObservationRegistry hoàn toàn tách rời Actuator MeterRegistry rồi mong metrics xuất hiện nếu chưa kết nối observation handlers.

### 10.4. Kiểm chứng thay vì đoán auto-metrics

- Mở application với dependencies và actuator export phù hợp.
- Gửi ít nhất một outbound call có response thành công, một HTTP 503 và một IO failure test.
- Xem tên meter logic qua `/actuator/metrics/http.client.requests`.
- Xem Prometheus endpoint khi đã expose, xác nhận `http_client_requests_seconds_count` và tags thực.
- Nếu không thấy metric: kiểm builder có lấy từ Spring hay dùng `RestClient.create()`, cấu hình observationRegistry, sampling filters, exporter/scrape.
- Kiểm một request chỉ được record **một lần** ở tầng HTTP observation mong muốn.
- Test request templates/host tagging: `uri` không có dynamic identifiers.

### 10.5. HTTP client tags mặc định trong Spring Framework 6.1

Theo Spring Framework Observability reference, low-cardinality keys thường có:

| Tag | Giá trị |
|---|---|
| `method` | GET/POST/... |
| `uri` | URI template đã expand, hoặc `none` nếu không có |
| `client.name` | Host của request URI |
| `status` | Raw status code, hoặc giá trị như `IO_ERROR`/`CLIENT_ERROR` khi không có response |
| `outcome` | HTTP outcome |
| `error` | Exception class hoặc `none` |
| `exception` | Deprecated ở một số conventions |

Có thể có high-cardinality key `http.url` **trong observation/traces**, không được đưa trực tiếp thành metric label. Cấu hình tags có thể thay đổi theo Spring/Micrometer versions; luôn quan sát actual metric export thay vì ghi cứng một bộ tag như vĩnh viễn.

## 11. Bật histogram cho p50/p95/p99 trong Spring Boot 3.3

Cấu hình ví dụ `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        http.client.requests: true
      minimum-expected-value:
        http.client.requests: 1ms
      maximum-expected-value:
        http.client.requests: 10s
      slo:
        http.client.requests: 100ms,300ms,1s,3s
```

Đây là **ví dụ về thiết lập** cho Spring Boot 3.3 khi dependencies Actuator/Prometheus có sẵn. Không nhất thiết áp cho mọi outbound HTTP traffic:

- Histogram bucket cost nhân với tổ hợp labels.
- Expected range 1 ms–10 s phải phù hợp response/timeout thực, không nhầm streaming hàng phút.
- Các SLO boundaries 100 ms, 300 ms, 1 s, 3 s giúp đếm calls dưới/ngưỡng. Chọn mốc theo SLO từng downstream.
- Đừng bật cả histogram và client-side percentile emission cho mọi meter nếu backend chỉ dùng histogram, vì tốn thêm series mà percentiles client-side không aggregatable.
- Với Spring Boot property binding, kiểm startup logs/config để chắc giá trị Duration được parse đúng và quan sát buckets thực tế.
- Production nên giới hạn Actuator management endpoints bằng network/RBAC/TLS. Không public `/actuator/prometheus` cho Internet chỉ vì cần monitoring.

### 11.1. Chỉ instrument histogram cho logical operation quan trọng

Nếu chỉ Payment cần p99 chi tiết, có thể cấu hình trên custom metric riêng, thay vì mặc định hist cho tất cả HTTP URIs:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;

Timer chargeTimer = Timer.builder(
                "integration.outbound.operation.duration")
        .description("End-to-end outbound operation duration")
        .tags(
                "downstream", "payment",
                "operation", "charge")
        .publishPercentileHistogram()
        .serviceLevelObjectives(
                Duration.ofMillis(250),
                Duration.ofMillis(500),
                Duration.ofSeconds(1),
                Duration.ofSeconds(3))
        .minimumExpectedValue(Duration.ofMillis(1))
        .maximumExpectedValue(Duration.ofSeconds(10))
        .register(registry);
```

Biến `registry` là Spring-managed `MeterRegistry`. Đoạn trên chỉ tạo Timer có low-cardinality tags; để tách success/error, chọn meter với tags `result` cố định hoặc một approach rõ. **Không dùng raw request URI, userId hoặc exception message làm tags**.

### 11.2. Metrics endpoint không phải Prometheus names

Trong Spring Boot Actuator:

```text
GET /actuator/metrics/http.client.requests
GET /actuator/metrics/http.client.requests?tag=client.name:pricing.partner.example
```

Trong Prometheus:

```text
http_client_requests_seconds_count{client_name="pricing.partner.example"}
http_client_requests_seconds_bucket{client_name="pricing.partner.example",le="0.3"}
```

Tên query thực ở Actuator dùng **Micrometer meter name** có dấu chấm; Prometheus thường chuẩn hóa snake_case và gắn suffix `_seconds_*` cho Timer. Không sao chép tên Prometheus vào selector `/actuator/metrics/<name>`.

## 12. Tự gắn logical-operation metric với Micrometer Timer

Auto HTTP observations rất hữu ích cho **attempt-level transport metrics**. Nhưng muốn đo logical latency gồm retry/backoff/decode, đặt Timer tại **biên adapter/application**, tránh đè tên `http.client.requests`.

### 12.1. Wrapper đồng bộ, typed và giới hạn nhãn

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;
import java.util.function.Supplier;

public final class OperationMetrics {
    private final MeterRegistry registry;

    public OperationMetrics(MeterRegistry registry) {
        this.registry = Objects.requireNonNull(registry);
    }

    public <T> T measure(
            Downstream downstream,
            Operation operation,
            Supplier<T> action) {

        // Enum values không do user tùy ý chọn.
        Timer.Sample sample = Timer.start(registry);
        String result = "success";

        try {
            return action.get();

        } catch (UpstreamUnavailable ex) {
            result = "dependency_error";
            throw ex;

        } catch (ContractViolation ex) {
            result = "contract_error";
            throw ex;

        } catch (RuntimeException ex) {
            result = "unexpected_error";
            throw ex;

        } finally {
            Timer timer = Timer.builder(
                            "integration.outbound.operation.duration")
                    .tags(
                            "downstream", downstream.metricName(),
                            "operation", operation.metricName(),
                            "result", result)
                    .register(registry);
            sample.stop(timer);
        }
    }
}
```

`Downstream`, `Operation`, `UpstreamUnavailable` và `ContractViolation` là types **ứng dụng tự định nghĩa**; có thể thay bằng enums:

```java
public enum Downstream {
    INVENTORY("inventory"),
    PRICING("pricing"),
    PAYMENT("payment");

    private final String value;

    Downstream(String value) { this.value = value; }
    public String metricName() { return value; }
}

public enum Operation {
    GET_STOCK("get-stock"),
    QUOTE("quote"),
    CHARGE("charge");

    private final String value;

    Operation(String value) { this.value = value; }
    public String metricName() { return value; }
}
```

Hàm measure chỉ thích hợp **synchronous method** có `Supplier<T>`. Nếu wrapper trả một `Mono<T>` hoặc `CompletionStage<T>`, nó sẽ đo **thời gian tạo publisher/future** thay vì thời gian operation thực sự hoàn tất. Cần đo ở completion/cancellation signal (xem phần reactive).

### 12.2. Một số điểm tinh chỉnh trước production

- Không catch `Throwable` để biến mọi lỗi JVM thành một nhãn; cách catch exceptions tùy failure taxonomy.
- Nếu code ném checked exceptions, dùng custom functional interface hỗ trợ checked; không che IOException bằng "success" do missing catch/finally.
- Với dynamic measurement, mỗi lần gọi `Timer.builder(...).register(registry)` vẫn có lookup vào registry; Micrometer reuse meter theo name/tags. Với đường gọi cực nóng, có thể cache meter theo **bounded combinations** để giảm overhead.
- Nếu action bị cancel/rejected ở tầng khác, đưa `result` riêng thay vì tự coi success.
- Nếu business failure được biểu diễn bằng **result value** không ném exception, wrapper trên sẽ ghi `success`. Có thể mở rộng API nhận `ResultClassifier<T>` để đo business outcome — nhưng không thêm reflection/global status rules rồi biến nó thành God helper.
- Giữ logical metric riêng với HTTP attempt Timer; có thể cùng tồn tại mà không tính nhầm tổng counts.

## 13. WebClient reactive: đo sau subscription, không đo lúc xây Mono

Trong Reactor, method thường tạo publisher **lười**:

```java
Mono<Quote> mono = pricingGateway.quote(request);
// Chưa chắc HTTP call đã bắt đầu.
```

Nếu đặt `long start=System.nanoTime()` ngay khi method trả `Mono`, rồi stop ngay lúc return, metric chỉ đo **construction**, không đo network.

### 13.1. Dùng Timer.Sample theo subscription/final signal

Ví dụ logic-oriented instrumentation:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;
import java.util.Objects;

public final class ReactiveOperationMetrics {
    private final MeterRegistry registry;

    public ReactiveOperationMetrics(MeterRegistry registry) {
        this.registry = Objects.requireNonNull(registry);
    }

    public <T> Mono<T> measureQuote(Mono<T> source) {
        return Mono.defer(() -> {
            Timer.Sample sample = Timer.start(registry);

            return source
                    .materialize()
                    .flatMap(signal -> {
                        // A Mono terminal signal is success, empty or error.
                        String result = signal.isOnError()
                                ? "error"
                                : (signal.isOnComplete()
                                        ? "empty"
                                        : "success");

                        Timer timer = Timer.builder(
                                "integration.outbound.operation.duration")
                                .tags("downstream", "pricing",
                                      "operation", "quote",
                                      "result", result)
                                .register(registry);

                        sample.stop(timer);
                        return Mono.just(signal);
                    })
                    .dematerialize()
                    .doFinally(st -> {
                        // Cancellation handling needs separate guard
                        // if it should be measured exactly once.
                    });
        });
    }
}
```

**Đây là ví dụ về ranh giới và semantics cần xét**, không phải bộ đo reactive hoàn chỉnh: đoạn trên ghi khi terminal signal đã materialize nhưng **không ghi cancellation** và cần kiểu hóa `Signal<T>` đúng khi compile với tổ hợp operators cụ thể. Khi triển khai thật nên dùng một state machine đơn giản bảo đảm **record exactly once** trên complete/error/cancel, và không đo trùng trong `doOnError`, `doOnSuccess`, `doFinally`. Có thể dùng `Mono.defer` + `doOnEach`/`doFinally` kèm `AtomicBoolean` per subscription hoặc Micrometer Observation tích hợp Reactor.

### 13.2. Mẫu đơn giản hơn cho đo duration không phân kết quả

```java
public <T> Mono<T> timeAllOutcomes(
        Mono<T> source,
        MeterRegistry registry) {

    return Mono.defer(() -> {
        Timer.Sample sample = Timer.start(registry);

        Timer timer = Timer.builder(
                "integration.outbound.operation.duration")
                .tags(
                        "downstream", "pricing",
                        "operation", "quote")
                .register(registry);

        return source.doFinally(
                ignoredSignal -> sample.stop(timer));
    });
}
```

Cách này đo subscription tới final signal, bao gồm cancel; nó **không phân tách result** nên cần metric/error taxonomy hoặc wrapper nâng cao khi cần error ratio. `Mono.defer` tạo `Timer.Sample` mới cho mỗi subscriber, không để hai user subscriptions dùng chung một mutable Timer.Sample.

**Đừng** đặt `timer.record(() -> webClientCall())` nếu lambda chỉ trả một Mono chưa subscribe; nó sẽ đo thời gian xây Mono.

### 13.3. WebClient HTTP observation và app timer có duration khác

`http.client.requests` thường đo phần HTTP client exchange theo framework; `integration.outbound.operation.duration` có thể bao gồm:

- Kiểm access token/session.
- Retry/filtering/circuit-breaker.
- Network call.
- Body decode và contract validation.
- Backoff, fallback hoặc cached retrieval nếu action source gồm các bước đó.

Không trộn hai series trong cùng p95 panel mà đặt cùng tên "HTTP latency". Đặt panel riêng: **HTTP attempt p95** và **logical quote p95**.

### 13.4. Reactor Context và tag bảo mật

Một call có thể chạy trên nhiều threads; không lấy `tenantId` từ `ThreadLocal` trong metric listener mà có thể stale. Dùng immutable request context/Reactor Context đúng cách; nhưng tuyệt đối không gắn userId, requestId hoặc token thành metric labels.

## 14. JDK HttpClient Java 21: đo thủ công khi không có auto-instrumentation

Một plain JDK `java.net.http.HttpClient` **không tự xuất Spring Boot `http.client.requests`** chỉ nhờ được tạo trong ứng dụng, trừ khi có wrapper/agent/instrumentation riêng. Nếu dùng JDK trực tiếp, một cách là bọc `send()` và đo attempt:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.io.IOException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public final class MeasuredInventoryHttp {
    private final HttpClient client;
    private final MeterRegistry registry;

    public MeasuredInventoryHttp(
            HttpClient client, MeterRegistry registry) {
        this.client = client;
        this.registry = registry;
    }

    public HttpResponse<String> send(HttpRequest request)
            throws IOException, InterruptedException {

        Timer.Sample sample = Timer.start(registry);
        String result = "unexpected_error";
        String status = "NO_RESPONSE";

        try {
            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            int httpStatus = response.statusCode();
            status = Integer.toString(httpStatus);
            result = httpStatus >= 500 ? "http_5xx"
                    : httpStatus == 429 ? "rate_limited"
                    : httpStatus >= 400 ? "http_4xx"
                    : "http_response";

            return response;

        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            result = "interrupted";
            throw ex;

        } catch (IOException ex) {
            result = "io_error";
            status = "IO_ERROR";
            throw ex;

        } finally {
            Timer timer = Timer.builder(
                    "integration.outbound.attempt.duration")
                    .tags(
                            "downstream", "inventory",
                            "operation", "get-stock",
                            "result", result,
                            "status", status)
                    .register(registry);

            sample.stop(timer);
        }
    }
}
```

**Quan trọng:**

- `request` phải đã được validate thuộc trusted Inventory origin. Không lấy arbitrary URL từ user và gắn credential tự động.
- `send()` đo tới khi `BodyHandlers.ofString()` hoàn tất body string; nếu đổi thành `ofInputStream()`, elapsed có thể dừng trước khi stream được tiêu thụ.
- `InterruptedException` cần re-interrupt để upstream biết cancellation, không swallow rồi retry vô hạn.
- `IOException` có thể bao gồm TLS/connect/read errors; phân loại chi tiết nếu cần với bounded `error_kind` labels, không dùng exception message.
- Nếu Jackson decode/validate nằm **sau** `send()`, attempt timer không tính decode; logical timer có thể bao trùm.
- Timer chỉ đếm khi method thoát. Để đo concurrent/inflight, thêm gauge hoặc LongTaskTimer thích hợp.
- Không thêm interceptor đo cùng attempt rồi cộng vào metric này, tránh double instrumentation.
- Tags `downstream`/`operation` là static, bounded. `status` là số nguyên HTTP có tập hữu hạn hoặc IO_ERROR/NO_RESPONSE.
- Với `sendAsync`, **không** stop Timer sau khi future được tạo; dừng khi future hoàn tất/cancelled.

### 14.1. Async CompletableFuture: điểm kết thúc thực sự

```java
Timer.Sample sample = Timer.start(registry);

CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());

return future.whenComplete((response, error) -> {
    String result = error != null
            ? "error"
            : (response.statusCode() >= 500
                    ? "http_5xx" : "http_response");

    Timer timer = Timer.builder(
            "integration.outbound.attempt.duration")
            .tags(
                    "downstream", "inventory",
                    "operation", "get-stock",
                    "result", result)
            .register(registry);
    sample.stop(timer);
});
```

Đoạn là **snippet trong method** với các imports `java.util.concurrent.CompletableFuture` và các biến đã khởi tạo, không phải một class hoàn chỉnh. Trong code production, xem xét thời điểm ghi `sample.stop` khi cancellation xảy ra trước network hoàn thành và propagation từ future trả về tới underlying HTTP operation. Nếu future bị cancel nhưng underlying work chưa hủy ngay, metric completion/cancellation semantics phải được document rõ.

### 14.2. Dùng OpenTelemetry/HTTP agent không miễn test double-count

Nếu JDK HttpClient đã được instrument bởi OpenTelemetry Java agent hoặc một wrapper khác, manual timer sẽ đo thêm một metric với **tên khác**; không nhất thiết là sai nếu đây là logical dimension bổ sung, nhưng không được coi cả hai là cùng HTTP attempt count. Rà lại export/trace spans và kiểm mock server request counts.

## 15. Prometheus/PromQL: request rate theo hệ thống đích

Những truy vấn sau dành cho **Spring Boot 3.3 + Micrometer Timer** đã xuất sang Prometheus classic histogram. Nhãn `client_name` là cách chuẩn hóa thường gặp của `client.name`. Khi đổi tên metric hoặc observation convention, hãy xem `/actuator/prometheus` thực tế để điều chỉnh.

### 15.1. Requests/giây theo host đích

```promql
sum by (client_name) (
  rate(http_client_requests_seconds_count[5m])
)
```

Trả về số **completed HTTP observations/giây** trung bình trong 5 phút, gom các status/method/uri/instances của cùng host. Không nhất thiết bằng số business operations vì retry và fan-out.

### 15.2. Ước lượng số calls trong một giờ

```promql
sum by (client_name) (
  increase(http_client_requests_seconds_count[1h])
)
```

`rate` trả req/s, `increase` ước lượng events trong window. Cả hai xử lý counter resets và phép nội suy theo cách của Prometheus; không tính “request count 1 giờ” bằng giá trị counter hiện tại trừ một giá trị lấy ngẫu nhiên trước process restart.

### 15.3. Một upstream cụ thể

```promql
sum(
  rate(
    http_client_requests_seconds_count{
      client_name="pricing.partner.example"
    }[5m]
  )
)
```

Nếu hệ thống dùng DNS aliases hoặc nhiều hosts cho một logical service, metric logic `downstream="pricing"` có thể là nguồn đáng tin hơn để tính roll-up. Không normalize hosts bằng cách lấy hostname tự do từ user input.

### 15.4. Requests theo method và URI template

```promql
sum by (client_name, method, uri) (
  rate(http_client_requests_seconds_count[5m])
)
```

Nhãn `uri` phải là route template, ví dụ `/v1/orders/{id}`, không phải `/v1/orders/139284` hoặc cursor/token raw. Nếu framework trả `uri="none"` do request builder không giữ template, **không** gắn raw full URL để lấp chỗ trống; thêm bounded `operation` ở một metric riêng hoặc custom convention được kiểm soát.

### 15.5. Đếm theo HTTP status

```promql
sum by (client_name, status) (
  rate(http_client_requests_seconds_count[5m])
)
```

Không filter chỉ `status=~"[1-5].."` rồi gọi đó là tất cả calls: DNS/TLS/connect failures có thể được gắn `IO_ERROR`/`CLIENT_ERROR` theo Spring observation convention. Để đo chính xác dependency error rate cần giữ các attempts không có HTTP response.

## 16. PromQL: technical error rate và logical failure rate

Giả sử chính sách technical error gồm HTTP 5xx, HTTP 429 và transport failures trước response. Đây là **một lựa chọn đo**, không phải mặc định tất cả tổ chức đều dùng.

### 16.1. Technical errors/giây

```promql
sum by (client_name) (
  rate(
    http_client_requests_seconds_count{
      status=~"5..|429|IO_ERROR|CLIENT_ERROR"
    }[5m]
  )
)
```

`status="CLIENT_ERROR"` ở đây là một sentinel cho trường hợp không có HTTP response trong một số observation conventions — khác với `outcome="CLIENT_ERROR"` của HTTP 4xx. Phải đọc đúng nhãn thực tế, không nhầm hai trường.

### 16.2. Error rate phần trăm

```promql
100 *
sum by (client_name) (
  rate(http_client_requests_seconds_count{
    status=~"5..|429|IO_ERROR|CLIENT_ERROR"
  }[5m])
)
/
clamp_min(
  sum by (client_name) (
    rate(http_client_requests_seconds_count[5m])
  ),
  1e-9
)
```

**Mẫu số:** mọi HTTP attempts được ghi nhận theo cùng timer trong 5 phút. Không phải total logical calls.

Lưu ý:

- `clamp_min` tránh chia cho zero ở series tồn tại, nhưng **không biến missing series thành “healthy”**.
- Trường hợp không có traffic cần alert/check riêng.
- Nếu framework hoặc HTTP transport retry nằm trong instrumentation boundary khác, verify number of observations bằng mock server.
- Nếu muốn coi 401/403/409 là failure tùy operation, thêm chúng vào một query theo contract, không ngầm đổi ý nghĩa metric chung.
- Không cộng riêng `RestClientResponseException` vào lỗi HTTP 503 rồi đếm hai lần một HTTP exchange.

### 16.3. Chỉ tính 5xx

```promql
100 *
sum by (client_name) (
  rate(http_client_requests_seconds_count{status=~"5.."}[5m])
)
/
clamp_min(
  sum by (client_name) (
    rate(http_client_requests_seconds_count[5m])
  ),
  1e-9
)
```

Đây là 5xx response ratio, **không bắt** DNS failure, socket reset hoặc TLS handshake errors. Một đối tác mất DNS hoàn toàn có thể không tạo thêm một 5xx nào.

### 16.4. Logical operation errors

Nếu custom timer `integration.outbound.operation.duration` được ghi một lần mỗi operation với nhãn `result` thuộc tập `success/dependency_error/contract_error/unexpected_error`:

```promql
100 *
sum by (downstream, operation) (
  rate(
    integration_outbound_operation_duration_seconds_count{
      result=~"dependency_error|contract_error|unexpected_error"
    }[5m]
  )
)
/
clamp_min(
  sum by (downstream, operation) (
    rate(integration_outbound_operation_duration_seconds_count[5m])
  ),
  1e-9
)
```

Đây mới gần với tỷ lệ **adapter call cuối cùng thất bại**. Nếu Payment trả DECLINED như kết quả nghiệp vụ hợp lệ, không tự đưa vào technical failure numerator; có thể ghi business decline metric riêng. Thay matcher theo taxonomy thật của code.

## 17. PromQL: p50, p95, p99 của HTTP client latency

Bật histogram trước, sau đó tính quantile trên `_bucket`. Với **classic histogram** cần giữ label `le` để duy trì bucket boundaries.

### 17.1. p50

```promql
histogram_quantile(
  0.50,
  sum by (client_name, le) (
    rate(http_client_requests_seconds_bucket[5m])
  )
)
```

### 17.2. p95

```promql
histogram_quantile(
  0.95,
  sum by (client_name, le) (
    rate(http_client_requests_seconds_bucket[5m])
  )
)
```

### 17.3. p99

```promql
histogram_quantile(
  0.99,
  sum by (client_name, le) (
    rate(http_client_requests_seconds_bucket[5m])
  )
)
```

Kết quả là **giây** nếu Timer được Prometheus exporter chuẩn hóa theo seconds. Nếu Grafana panel dùng milliseconds, nhân 1000:

```promql
1000 *
histogram_quantile(
  0.95,
  sum by (client_name, le) (
    rate(http_client_requests_seconds_bucket[5m])
  )
)
```

Không nhân 1000 hai lần khi panel đã xử lý unit.

### 17.4. p95 thành công và p95 tất cả có thể khác nhau

```promql
histogram_quantile(
  0.95,
  sum by (client_name, le) (
    rate(http_client_requests_seconds_bucket{
      status=~"2.."
    }[5m])
  )
)
```

Chỉ tính success-only p95 có thể **làm đẹp dashboard sai** nếu các slow requests thường bị timeout và bị loại khỏi mẫu. Nên xem p95 all attempts, success-only p95 và error/timeout rate cạnh nhau.

### 17.5. p99 logical operation

Nếu custom logical timer có histogram:

```promql
histogram_quantile(
  0.99,
  sum by (downstream, operation, le) (
    rate(
      integration_outbound_operation_duration_seconds_bucket[5m]
    )
  )
)
```

Nó có thể bao gồm retry backoff, decode và fallback, tùy vị trí timer. **Không trộn vào cùng panel như p99 của HTTP attempt nếu chưa làm rõ measurement boundary.**

### 17.6. Average seconds/attempt

```promql
sum by (client_name) (
  rate(http_client_requests_seconds_sum[5m])
)
/
clamp_min(
  sum by (client_name) (
    rate(http_client_requests_seconds_count[5m])
  ),
  1e-9
)
```

Average không phải p50 hoặc p95. Sum/count hữu ích cho tổng capacity nhưng không cho thấy distribution tail.

### 17.7. Khi không có histogram buckets

Một số lý do:

1. Chưa bật `percentiles-histogram` hoặc SLO buckets cho meter.
2. Không có Prometheus registry/scrape.
3. Metric names đã thay đổi.
4. Chưa có calls hoặc meter bị filter.
5. Backend đang dùng native histogram, không classic buckets.
6. Time series bị drop do limits/exporter config.
7. Tags/Registry không khớp với query.
8. Application tạo client không có ObservationRegistry.

Không dùng `histogram_quantile` trên `_sum` hoặc `_count`; cần series bucket có `le` cho classic histograms.

## 18. SLO latency: tỷ lệ requests đáp ứng ngưỡng

Một SLO như “99% các Inventory lookups hoàn tất trong 300 ms” có thể đo trực tiếp từ bucket ngưỡng, nếu histogram có boundary `le="0.3"`.

### 18.1. Tỷ lệ HTTP attempts ≤300 ms

```promql
100 *
sum by (client_name) (
  rate(http_client_requests_seconds_bucket{le="0.3"}[5m])
)
/
clamp_min(
  sum by (client_name) (
    rate(http_client_requests_seconds_count[5m])
  ),
  1e-9
)
```

Phải xác minh bucket `0.3` tồn tại trong exporter; Micrometer `serviceLevelObjectives(Duration.ofMillis(300))` có thể thêm boundary. Đây là SLI của **attempt latency**, không đo trực tiếp logical operation khi retry xảy ra.

### 18.2. Request-based SLO đúng cấp đo

Ví dụ cam kết:

> Trong 30 ngày, ít nhất 99,5% logical `InventoryPort.checkAvailability` operations kết thúc hợp lệ trong 500 ms.

Good event có **final valid outcome** và duration ≤500 ms. Bad event là eligible operations còn lại theo policy. Phải đo operation-level results và durations; một HTTP GET 200 nhanh sau hai retries vẫn có thể khiến logical operation vượt 500 ms.

### 18.3. Error budget

\[
1-0.995=0.005=0.5\%
\]

Với 1.000.000 eligible calls trong 30 ngày, allowed bad operations về mặt số học là 5.000. Không tính toàn bộ retry 503 attempts như những user calls riêng. Khi thiết lập alert burn rate, dùng **cùng định nghĩa good/bad và mẫu số**.

### 18.4. Alert với ít traffic

Một request thất bại trong 5 phút ở downstream chỉ có 2 calls làm error rate 50%, nhưng kết luận "đã outage" có độ tin cậy khác một service nhận 20.000 requests. Alert cần:

- Fast/slow windows (ví dụ 5m và 1h) với ngưỡng phù hợp.
- Minimum traffic/sample-count hoặc xác nhận lặp lại.
- No-traffic detection riêng.
- Alert circuit-breaker rejects, pool acquire waits và timeout rate.
- Phân biệt critical payment calls với background reporting.

Không dùng `clamp_min` để mặc định “không traffic = 0 lỗi = healthy”; đôi khi không traffic là do breaker đã chặn hết hoặc service chưa nhận một request nào.

## 19. Retry, circuit breaker và pool saturation: biết vì sao p99 tăng

HTTP request count/error rate/p99 là lớp quan sát đầu. Muốn tìm nguyên nhân, cần thêm metrics về retry, circuit breaker, queue và connection pool.

### 19.1. Retry metrics

- `retry.attempts.total`: số attempts bổ sung, **không** cộng attempt đầu nếu định nghĩa là “retry”.
- `retry.exhausted.total`: số logical calls hết retry budget.
- `retry.backoff.duration`: thời gian chờ giữa attempts.
- `retry.reason`: class bounded như `http_503`, `http_429`, `connection_reset`.
- `retry.after.honored`: số lần tuân thủ Retry-After khi hợp đồng cho phép.
- `logical.final_outcome`: success/fail/rejected sau mọi attempts.
- `attempt.http.status`: status từng HTTP exchange.

Cẩn thận: `HTTP attempts - logical calls` không phải luôn là retry count. Một logical call có thể fan-out, bị reject trước khi network, dùng batch requests hoặc có transport-internal retries không được instrument như exchanges riêng. Dùng một retry counter đúng vị trí thực hiện retry để biết số attempts thêm.

### 19.2. Circuit breaker có thể làm HTTP error rate giảm giả

Nếu Payment circuit breaker OPEN, nhiều logical `charge` calls bị reject trước khi gửi network:

```text
10 logical payment operations
10 rejected by circuit breaker
0 actual payment HTTP attempts
```

HTTP attempts sẽ giảm về 0; HTTP error rate có thể không có samples. Nhưng **logical failure/rejection rate là 100%** trong ví dụ. Cần đo named breaker state, rejected calls, permitted calls và logical outcome. Một breaker OPEN không được dashboard coi là "dependency recovered".

### 19.3. Connection pool và bulkhead

| Tín hiệu | Gợi ý nguyên nhân |
|---|---|
| Pool in-use/leased | Connections đang dùng |
| Pool pending acquire | Chờ lấy connection/stream slot |
| Pool acquire latency p95/p99 | Client-side queue trước network |
| Active operations | Tải đang thực thi |
| Bulkhead available permits | Capacity còn lại |
| Bulkhead rejected | Shed load trước HTTP |
| 429 ratio | Quota hoặc rate pressure |
| Connect timeout | DNS/TCP/TLS/proxy path |
| Response timeout | Server hoặc network chậm |
| Body throughput / bytes | Large payload, streaming |
| GC/direct memory pressure | Decoder/Netty buffers gây stalls |

**Không mặc định** Apache HttpClient 5, JDK HttpClient và Reactor Netty cùng xuất một bộ meter names. Dùng instrumentation/pool APIs của transport cụ thể và document semantics. Một HTTP/2 connection có thể có nhiều streams, nên sockets count không phải số concurrent calls.

### 19.4. Kết hợp metrics để phân tích

Ví dụ dữ liệu giả lập:

```text
Pricing HTTP p99:           200 ms → 2,4 s
Pricing logical p99:        300 ms → 6,1 s
HTTP 5xx ratio:           0,2% → 0,4%
Retries per logical call:  0,1 → 0,8
Pool acquire pending:      0 → 70
Connect timeouts:          không tăng
Response timeouts:         tăng
```

Giả thuyết hợp lý: downstream chậm dẫn tới retries, khiến queue/pool wait tăng; logical tail còn bao gồm backoff. Chưa thể kết luận chỉ từ 7 chỉ số: cần traces, request factory timing, slow body tests và pool utilization để xác minh.

## 20. Pagination, fan-out và streaming có measurement boundary khác

### 20.1. Pagination

Một job `syncAllOrders` có thể fetch 200 pages:

- Job/application nhìn thấy **1 logical sync operation**.
- HTTP metrics nhìn thấy **200+ page attempts**, gồm retries.
- Nếu trang thứ 199 lỗi, job là **partial/failed**, không hoàn chỉnh dù 198 trang trước HTTP 200.
- Latency job có thể hàng phút; không gộp p95 job với p95 của GET một page.

Có thể đo `pagination.pages_fetched`, `pagination.empty_pages`, `pagination.items_received`, `pagination.stop_reason` và `pagination.complete`. Chỉ EOF theo contract mới ghi complete=true; maxPages/deadline/cancel là incomplete. Không đưa raw cursor vào metrics.

### 20.2. Fan-out

Checkout gọi 10 Inventory GET requests song song:

- 1 checkout inbound operation.
- 10 Inventory calls.
- 10+ attempts nếu retries.
- Checkout latency có thể phụ thuộc call chậm nhất, không phải tổng durations của 10 calls.

Do đó client request rate có thể tăng gấp nhiều lần inbound checkout rate. Nếu p99 từng Inventory call = 500 ms, xác suất **ít nhất một** call rơi vào tail trong nhóm 10 có thể đáng kể; không so p99 HTTP với p99 checkout như thể cùng sample population.

### 20.3. Large body và streaming

Một download 2 GB có thể nhận headers trong 50 ms nhưng mất 8 phút để ghi file. Nếu HTTP observation dừng khi headers tới, `http.client.requests` p95 không phản ánh thời gian user chờ file hoàn tất.

Đo bổ sung:

- Time to headers/TTFB.
- Full body consumption duration.
- Bytes received, throughput, checksum.
- Time to durable file commit.
- Cancellation, timeout, partial-file cleanup.
- Disk quota, temp file cleanup, backpressure.

JDK `BodyHandlers.ofInputStream()` phải đóng stream, WebClient `DataBuffer` phải xử lý lifecycle. Đừng dùng `collectList()` toàn Flux bytes rồi gọi là streaming an toàn.

### 20.4. POST side effects và unknown outcome

Payment POST có thể timeout sau khi server đã thu tiền. Một metric `http.client.requests{status="IO_ERROR"}` chứng minh client không nhận response, **không chứng minh remote transaction failed**. Operation outcome có thể `UNKNOWN_REQUIRES_RECONCILIATION`; không tự gộp vào card DECLINED hoặc retriable 503. Theo dõi status reconciliation và idempotency key reuse policy riêng mà không log raw key.

## 21. Metrics, traces và logs hỗ trợ nhau

| Loại telemetry | Trả lời tốt nhất | Giới hạn |
|---|---|---|
| Metrics | Downstream nào có p95/p99/error ratio bất thường? | Aggregated; tags phải bounded |
| Traces | Một request chậm đi qua retries, calls, spans nào? | Sampling, context propagation |
| Logs | Trường hợp lỗi nào, safe error code và correlation nào? | Retention, privacy, chi phí |

### 21.1. Distributed tracing và HTTP context

Một outbound client có thể tạo client span, inject W3C `traceparent`/`tracestate` và gắn span dưới inbound checkout span khi instrumentation được cấu hình đúng.

```mermaid
sequenceDiagram
    participant U as Checkout caller
    participant O as OrderService
    participant P as Pricing API
    U->>O: Inbound request (trace)
    Note over O: Logical pricing operation
    O->>P: HTTP attempt 1
    P-->>O: HTTP 503
    Note over O: Retry backoff 100 ms
    O->>P: HTTP attempt 2
    P-->>O: HTTP 200
    O-->>U: Checkout response
```

Một trace cho thấy 2 attempts và backoff ở giữa, trong khi metrics tổng hợp tình trạng của mọi attempts. Nếu traces sampled ở 10%, **không dùng span count làm request count chính xác** cho SLO.

**Không tự gắn header traceparent từ chuỗi do người dùng gửi mà chưa kiểm**. Propagation phải tuân trust boundary và privacy policy với external partners; không gửi mọi inbound headers/cookies sang downstream.

### 21.2. Structured logs an toàn

```text
event=outbound_http_finished
downstream=pricing
operation=quote
uri_template=/v1/quotes
method=POST
http_status=503
error_kind=http_5xx
attempt_number=2
elapsed_ms=187
correlation_ref=approved-opaque-value
```

Không ghi:

```text
Authorization: Bearer ...
Cookie: SESSION=...
Set-Cookie: SESSION=...
/v1/orders?cursor=opaque-secret
request.body={"cardNumber":...}
response.body={"userEmail":...}
```

Log elapsed_ms và Prometheus seconds phải được chuyển đơn vị rõ. Timestamps/correlation trong logs không phải duration metric.

### 21.3. High-cardinality tracing attributes cũng phải được redacted

Một span attribute `http.url` có thể chứa full URL/query; dù không phải metric label, nó vẫn có thể lộ token hoặc PII. Cần redact userinfo, query secrets, headers và body, áp sampling/retention/RBAC phù hợp. Không biến request IDs hoặc exception messages thành metric labels chỉ để dễ debug.

## 22. Privacy, auth scope và cardinality budget

### 22.1. Các nhãn nên có nguồn đáng tin

- `downstream` từ enum/trusted client configuration.
- `operation` từ tên method/operation được allowlist.
- `status` HTTP số thực hoặc sentinel bounded.
- `error_kind` từ enum, không từ exception message.
- `uri` từ URI template, không raw path có IDs.
- `tenant_tier` có thể cho cardinality thấp nếu có business need; **không mặc định** dùng tenantId trong multi-tenant SaaS có hàng nghìn tenants.
- `region/zone` từ deployment metadata có tập hữu hạn.

### 22.2. SSRF và cardinality spike có thể liên quan

Một generic client nhận arbitrary URL có thể bị lạm dụng gọi vô số hosts. Nếu metrics dùng `client.name` theo request hostname, mỗi host tạo thêm time series, đồng thời chính network call có nguy cơ SSRF và credential exfiltration.

Validate scheme/host/port/redirect theo allowlist; dùng logical downstream name từ trusted configuration. **Metrics không thay thế egress policy**, nhưng cardinality spike là tín hiệu đáng điều tra.

### 22.3. Mặc định không log tài khoản, cookie hoặc token

Không ghi raw `Authorization`, `Cookie`, `Set-Cookie`, idempotency keys, request bodies có PII, session tokens, cursor, IP người dùng hoặc thông tin thẻ vào metric tags/traces/logs. Nếu cần forensic correlation, dùng reference an toàn đã được phê duyệt, giới hạn truy cập và retention.

### 22.4. Bảo vệ endpoint quan sát

Prometheus scrape endpoint có thể lộ downstream names, URI templates, lỗi và traffic patterns. Đặt `/actuator/prometheus` sau trusted network/TLS/auth hoặc platform controls, không công khai toàn Internet. Không bật tất cả Actuator endpoints mà không review exposure và security configuration.

### 22.5. Ước lượng chi phí histograms

Số time series tăng theo:

\[
\text{series}\sim
\text{metric dimensions}
\times\text{histogram buckets}
\times\text{replicas}
\]

Ví dụ 10 downstream × 15 operations × 5 result categories × 60 buckets × 8 replicas cho ra **360.000 bucket series** trong trường hợp mọi tổ hợp đều xuất hiện. Đây mới là ước lượng, chưa kể `_count`/`_sum` hoặc status/method, và chưa tính labels thực. Vì vậy:

- Bật histogram có chọn lọc cho SLO-critical metrics.
- Hạn chế nhãn operation/result/status có nhu cầu thực.
- Theo dõi số lượng series/scrape size và registry memory.
- Đặt min/max expected durations và SLO boundaries hợp lý.
- Không dùng `publishPercentiles` và histograms đại trà trong shared libraries khi applications không cần.

## 23. JUnit: kiểm tra Timer count và phân vùng kết quả

`SimpleMeterRegistry` cho phép unit test số lần ghi, total duration và tags mà không cần Prometheus thật.

### 23.1. JUnit 5 kiểm Timer count

```java
import static org.junit.jupiter.api.Assertions.*;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class HttpClientMetricsTest {

    @Test
    void countsEveryAttemptExactlyOnce() {
        try (SimpleMeterRegistry registry =
                new SimpleMeterRegistry()) {

            Timer timer = Timer.builder(
                    "integration.outbound.attempt.duration")
                    .tags(
                            "downstream", "inventory",
                            "operation", "get-stock",
                            "result", "http_response",
                            "status", "200")
                    .register(registry);

            timer.record(Duration.ofMillis(80));
            timer.record(Duration.ofMillis(120));

            assertEquals(2L, timer.count());
            assertEquals(
                    200.0,
                    timer.totalTime(TimeUnit.MILLISECONDS),
                    0.001);
        }
    }

    @Test
    void successAndFailureAreSeparateSeries() {
        try (SimpleMeterRegistry registry =
                new SimpleMeterRegistry()) {

            Timer success = Timer.builder(
                    "integration.outbound.operation.duration")
                    .tags(
                            "downstream", "pricing",
                            "operation", "quote",
                            "result", "success")
                    .register(registry);

            Timer failed = Timer.builder(
                    "integration.outbound.operation.duration")
                    .tags(
                            "downstream", "pricing",
                            "operation", "quote",
                            "result", "dependency_error")
                    .register(registry);

            success.record(100, TimeUnit.MILLISECONDS);
            failed.record(500, TimeUnit.MILLISECONDS);

            assertEquals(1L, success.count());
            assertEquals(1L, failed.count());

            assertNotNull(registry.find(
                    "integration.outbound.operation.duration")
                    .tags(
                            "downstream", "pricing",
                            "operation", "quote",
                            "result", "dependency_error")
                    .timer());
        }
    }
}
```

Unit tests này chỉ chứng minh **Micrometer nhận các events được ghi**. Nó chưa chứng minh RestClient/WebClient tự instrument đúng, không double count, đo đủ streaming body hoặc Prometheus histogram có đúng buckets. Cần các tests ở biên HTTP và exporter.

### 23.2. Percentiles không nên được assert bằng nearest-rank trên mọi backend

Khi tính p95/p99 từ histogram buckets, backend dùng interpolation; nó không đọc lại exact sorted latencies. Một test tốt:

1. Record những durations đã biết.
2. Xác minh Timer `count`/`totalTime`.
3. Dùng Prometheus test registry/exporter để kiểm buckets nếu cần.
4. Query `histogram_quantile` với tolerance phù hợp, không ép bằng nearest-rank exact.
5. Kiểm số sample và bucket boundaries quanh SLO.
6. Kiểm metric name được chuẩn hóa đúng (giây) và label `le` hiện diện.

Nếu không có Prometheus trong test, đừng khẳng định đã kiểm p99 dashboard chỉ bằng `SimpleMeterRegistry`.

## 24. HTTP mock tests: retry, error, cancellation và measurement boundary

Giả sử một logical Pricing call gặp:

```text
HTTP attempt 1: 503
Retry backoff: 100ms
HTTP attempt 2: 200
JSON envelope validation: success
```

Kỳ vọng:

- HTTP requests thực tới mock server = 2.
- HTTP attempts được ghi nhận = 2.
- 503 responses = 1; 200 responses = 1.
- Logical operations = 1; logical success = 1.
- Retry **bổ sung** = 1.
- Logical duration ≥ duration attempt1 + backoff + attempt2 + decode.
- Không nhầm attempt error rate 50% với logical error rate 0% trong phép thử này.

### 24.1. JDK HttpClient với HttpServer loopback

Ví dụ dưới dùng `MeasuredInventoryHttp` phần 14, HTTP test server trên `127.0.0.1`, không cần credential thực:

```java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class MeasuredInventoryHttpTest {

    @Test
    void countsHttp503And200AsTwoAttempts()
            throws Exception {

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        AtomicInteger requests = new AtomicInteger();

        server.createContext("/stock", exchange -> {
            int n = requests.incrementAndGet();
            int status = n == 1 ? 503 : 200;
            byte[] body = "{}".getBytes(
                    StandardCharsets.UTF_8);

            exchange.getResponseHeaders().set(
                    "Content-Type", "application/json");
            exchange.sendResponseHeaders(
                    status, body.length);

            try (var out = exchange.getResponseBody()) {
                out.write(body);
            }
        });

        server.start();

        try (SimpleMeterRegistry registry =
                    new SimpleMeterRegistry();
             HttpClient client = HttpClient.newHttpClient()) {

            MeasuredInventoryHttp measured =
                    new MeasuredInventoryHttp(client, registry);

            URI uri = URI.create(
                    "http://127.0.0.1:"
                    + server.getAddress().getPort()
                    + "/stock");

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .GET()
                    .build();

            HttpResponse<String> first =
                    measured.send(request);
            HttpResponse<String> second =
                    measured.send(request);

            assertEquals(503, first.statusCode());
            assertEquals(200, second.statusCode());
            assertEquals(2, requests.get());

            Timer failure = registry.find(
                    "integration.outbound.attempt.duration")
                    .tags(
                            "downstream", "inventory",
                            "operation", "get-stock",
                            "result", "http_5xx",
                            "status", "503")
                    .timer();

            Timer success = registry.find(
                    "integration.outbound.attempt.duration")
                    .tags(
                            "downstream", "inventory",
                            "operation", "get-stock",
                            "result", "http_response",
                            "status", "200")
                    .timer();

            assertNotNull(failure);
            assertNotNull(success);
            assertEquals(1L, failure.count());
            assertEquals(1L, success.count());

        } finally {
            server.stop(0);
        }
    }
}
```

Đoạn này kiểm JDK metric wrapper và actual HTTP attempt count, **không** phải production TLS test (server dùng HTTP loopback). Tests khác cần kiểm 429, Retry-After, 503 retry, DNS/SSL failures, slow headers/body, response cancellation và HTTP/2/proxy. Với WebClient, dùng StepVerifier và mock server để kiểm complete/error/cancel cùng measurement boundaries, không chỉ count của publisher construction.

### 24.2. WebClient test đúng thời điểm đo

Một WebClient `Mono<Quote>` là lazy publisher. Test nên:

- Tạo Mono nhưng **chưa subscribe** → không có logical completion event.
- Subscribe và server trả 200 → một duration event.
- Subscribe và server trả 503 → one HTTP attempt error, logical error nếu không retry.
- Retry 503 rồi 200 → hai attempts, một logical success.
- Hủy subscription giữa slow response → cancellation metric theo policy, không đo lại khi cleanup.
- Hai subscribers đồng thời → hai `Timer.Sample` riêng, không shared mutable state.
- Response body decode lỗi → HTTP 200 vẫn đúng nhưng logical contract failure.
- Trong streaming, xác minh Timer nào dừng ở headers và Timer nào dừng ở full body consumption.

Với lỗi/hủy có tính bất đồng bộ, dùng fake scheduler/virtual time khi hỗ trợ và barrier-controlled mock server; tránh dựa riêng vào `Thread.sleep(100)`.

### 24.3. Test breaker không tạo phantom HTTP requests

Nếu breaker OPEN từ chối 10 logical operations:

- Mock HTTP server nhận 0 requests.
- HTTP attempt metrics không tăng.
- Logical rejected count tăng 10.
- Logical operation metric ghi rõ result=rejected nếu có policy.
- Monitoring không gọi “0 request HTTP errors = healthy”.

### 24.4. Test transport error không tạo HTTP status giả

Với DNS failure hoặc socket reset trước response, assert:

- Không có status 503/504 được tự tạo.
- `status=IO_ERROR`/`error_kind=io` hoặc convention tương ứng.
- Operation-level failure được ghi đúng.
- Nếu được retry, attempts và deadline được giới hạn.
- Exception messages không chứa raw credentials/URI query.

## 25. Dashboard Grafana: so sánh theo downstream rồi drill down

Một dashboard nên đặt **một hàng cho mỗi logical downstream** với các panels theo cùng time range.

| Panel | Nguồn/query | Câu hỏi |
|---|---|---|
| Attempts/giây | `rate(http_client_requests_seconds_count[5m])` | Downstream nào tăng traffic? |
| Attempts 1h | `increase(..._count[1h])` | Volume thực |
| HTTP statuses | `sum by (client_name,status)` | 429/5xx/IO errors ở đâu? |
| Technical error % | Technical numerator / HTTP attempts | Lỗi dependency/network |
| Logical error % | Custom operation Timer result | Fail cuối sau retries |
| HTTP attempt p50 | `histogram_quantile(0.50,...)` | Typical RTT/exchange |
| HTTP attempt p95 | `histogram_quantile(0.95,...)` | Tail 5% |
| HTTP attempt p99 | `histogram_quantile(0.99,...)` | Extreme tail 1% |
| Logical p95/p99 | Logical operation histogram | Backoff/validation overhead |
| Retry rate | Retry meter | Amplification |
| Breaker state/rejections | Resilience4j/event metrics | Fail-fast |
| Pool in-use/pending | Client connector metrics | Saturation |
| Count per window | Counter increase | p99 có đủ samples không? |

### 25.1. Định dạng đúng đơn vị

Prometheus Timer thường xuất seconds. Nếu query nhân 1000, Grafana chọn milliseconds; nếu không nhân, chọn seconds. Label `p99` không được dùng cho average. Đồng bộ window 5m/30m/1h giữa panels khi so sánh.

### 25.2. No data không bằng healthy

Nếu breaker OPEN, HTTP requests có thể giảm mạnh, p95 có thể không có dữ liệu. Đặt panel riêng logical failure/rejected và no-traffic alert; không vẽ missing series thành green zero theo thói quen.

### 25.3. Nhìn theo host và logical service

Host-level client.name hữu ích để so hai host cùng partner, nhưng system-level SLO có thể phải gộp nhiều hosts. Histogram quantile muốn gộp phải **sum buckets theo le và logical downstream trước**, không trung bình p95 của từng hostname. Nếu không có logical downstream tag, dùng trusted static mapping hoặc custom convention thay vì nhãn dynamic.

## 26. OrderService: phân tích số liệu giả lập Inventory/Pricing/Payment

Trong 5 phút, hệ thống ghi:

| Downstream | Attempts | 5xx | Transport errors | 429 | Technical failure % | p50 | p95 | p99 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Inventory | 30.000 | 90 | 30 | 0 | **0,4%** | 35 ms | 95 ms | 280 ms |
| Pricing | 4.000 | 100 | 40 | 60 | **5,0%** | 120 ms | 850 ms | 2.500 ms |
| Payment | 300 | 6 | 3 | 0 | **3,0%** | 250 ms | 2.100 ms | 4.900 ms |

Tỷ lệ tính theo định nghĩa `(5xx + transport + 429)/attempts`:

\[
E_I=\frac{90+30}{30000}=0.4\%
\]

\[
E_P=\frac{100+40+60}{4000}=5.0\%
\]

\[
E_{\text{Pay}}=\frac{6+3}{300}=3.0\%
\]

### 26.1. Inventory

Traffic cao và p95 thấp, nhưng 120 failed attempts trong 5 phút vẫn là tác động thật. Nếu lỗi chỉ tập trung trên một node hoặc data center, host-level metrics và regional tags bounded giúp phát hiện.

### 26.2. Pricing

Có 5% technical failures và p99 2,5 giây. Cần xem 429 quota, Retry-After, 503, retry amplification, pool pending và logical p99. Nếu Pricing dùng POST tạo quote state, không tăng retries mù để làm giảm attempt errors.

### 26.3. Payment

p95/p99 cao và các transport timeouts có khả năng để lại **unknown remote outcome**. Không diễn giải như card declined. Với 300 attempts/5m, p99 đại diện rất ít tail observations; xem thêm 30m/1h và từng operation. Điều tra Payment theo idempotency và reconciliation policy.

### 26.4. Vì sao p95 gộp có thể che Payment?

Inventory có 30.000 attempts, Payment chỉ 300. Overall p95 bị traffic Inventory chi phối, trong khi một checkout có thể vẫn cần Payment và chịu tail >4 giây. Giữ per-downstream p50/p95/p99 và end-to-end checkout latency riêng.

### 26.5. Một trace checkout chậm

```text
Checkout total: 6.2s
  Inventory GET: 55ms (200)
  Pricing POST: 180ms (503)
  Backoff: 200ms
  Pricing POST: 900ms (200)
  Payment POST: 3.5s (read timeout)
  Remaining: decode/orchestration/persistence
  Payment result: UNKNOWN, reconciliation required
```

Trace chỉ cho thấy đường đi của một request; metrics mới trả lời liệu pattern có lặp trên nhiều requests. Không phát POST charge thứ hai với idempotency key mới chỉ vì local timeout.

### 26.6. Ưu tiên xử lý

1. Pricing 429/retries: review quota, backoff/jitter, retry budget và concurrency cap.
2. Pricing pool pending: kiểm pool acquisition time và HTTP exchange duration boundary.
3. Payment timeout: kiểm response/body/network/transaction state; bắt đầu reconciliation.
4. Inventory error count: kiểm 120 failed attempts phân bố theo host và time.
5. So logical failure rate với HTTP attempts error rate để thấy retries có cứu operation nhưng kéo dài p99 không.
6. Xác nhận không có breaker OPEN khiến HTTP metrics “đẹp giả”.
7. Sau mitigation, so cả p50/p95/p99, logical success, errors, rate và pool pressure.

## 27. Quy trình điều tra khi outbound p99 hoặc error rate tăng

Một runbook có thể áp dụng theo thứ tự:

1. **Data freshness:** Prometheus scrape còn hoạt động không, metrics có bị stale/drop không?
2. **Đúng đối tượng:** Dashboard đang group theo `client_name`, `downstream` hay toàn hệ thống?
3. **Đúng scope:** Đang xem HTTP attempts, logical operations hay inbound checkout?
4. **Đúng đơn vị:** Giá trị từ Timer theo giây hay đã nhân 1000 thành ms?
5. **Đúng window:** p99 5m có bao nhiêu samples, có đủ dữ liệu so với 30m?
6. **Counts/rate:** Traffic thực tăng, giảm hay không có calls do breaker?
7. **HTTP status breakdown:** 429, 5xx, 401, 403, IO_ERROR, CLIENT_ERROR sentinels?
8. **Error taxonomy:** HTTP 404/409 có phải domain result hợp lệ của operation không?
9. **Logical vs attempt errors:** Retries có làm logical calls thành công nhưng tăng tail không?
10. **Latency distribution:** p50/p95/p99 cùng tăng hay chỉ p99?
11. **Compare success-only/all attempts:** Slow timeouts có bị lọc khỏi latency chart không?
12. **Pool acquire/bulkhead:** Pending queues, leased, concurrency, rejects có tăng?
13. **Network phases:** DNS/connect/TLS/proxy/read timeout thay đổi không?
14. **Body size/streaming:** HTTP timer dừng trước khi client đọc hết body không?
15. **Circuit breaker:** Có OPEN/HALF_OPEN làm outbound counts giảm?
16. **Changes:** Release, URL/DNS/proxy/cert, client library upgrade, credentials/quota?
17. **Trace/log correlation:** Đọc redacted trace timeline của một outlier; không log secrets.
18. **Mock/fault test:** Tái hiện 429/503/slow body/pool saturation/cancel.
19. **Mitigation:** Giảm concurrency/retry amplification, fail fast khi cần; tránh retry POST không an toàn.
20. **Verify:** Kiểm both logical SLO và HTTP metrics sau thay đổi, không tối ưu một panel làm hỏng panel khác.
21. **Document:** Ghi nguyên nhân, definitions, dashboard query, threshold và test hồi quy.

### 27.1. Dấu hiệu khi p50 tăng và khi chỉ p99 tăng

| Mẫu quan sát | Nguyên nhân có thể (chỉ là giả thuyết) |
|---|---|
| p50/p95/p99 đều tăng | Toàn downstream chậm, mạng mới, rate queuing chung |
| p50 ổn, p99 tăng mạnh | Hot shard, pool starvation, timeout, connection creation spikes |
| HTTP p95 ổn, logical p95 tăng | Retry/backoff, decode/validation, cache miss, application queue |
| Error rate tăng, p95 success giảm | Slow calls timeout bị loại khỏi successful samples |
| HTTP traffic giảm, logical rejects tăng | Circuit breaker/bulkhead đang chặn |
| Pool pending tăng, connect times ổn | Local pool capacity/bulkhead bottleneck |
| 429 tăng, retries tăng | Client vượt partner quota, retry storm |
| HTTP status 200 nhưng business failures tăng | Upstream contract/business code issue |
| Một hostname tăng p99, siblings ổn | Một node/AZ/route khác nhau |

Không suy "nguyên nhân" từ một metric duy nhất. So sánh cùng thời gian, cùng operation/snapshot và kiểm instrumentation/delayed scrape trước khi sửa production settings.

## 28. Ma trận kiểm thử tính đúng của observability

| Tình huống | Kịch bản | Metrics/behavior kỳ vọng |
|---|---|---|
| Request 200 | Một GET không retry | HTTP attempt=1, status=200 |
| Request 503 | Một GET 503 | Attempt=1, technical error=1 |
| 503 rồi 200 | Retry một lần | Attempts=2, logical=1 success |
| 503 x3 exhausted | maxAttempts=3 | Attempts=3, logical failure=1 |
| 429 + Retry-After | Chờ rồi retry | 429 count + retry/backoff timing |
| HTTP 400 | Invalid request | HTTP status đúng, classification theo policy |
| HTTP 404 Inventory | SKU không tồn tại | Không tự coi server outage |
| HTTP 404 Payment | Charge không tồn tại | Payment-specific mapping |
| TLS PKIX failure | Invalid certificate | IO/TLS failure; không status 503 giả |
| DNS failure | Unknown hostname | IO_ERROR, không HTTP response |
| Pool acquire timeout | All leases busy | Distinguish queue error |
| Response read timeout | Slow body | Latency duration/failure đúng boundary |
| Slow streaming body | Headers nhanh, body chậm | Distinguish TTFB/full transfer |
| Cancellation | Caller aborts | Logical cancellation, no phantom HTTP status |
| Breaker OPEN | Ten rejected calls | Logical rejected=10, HTTP attempts=0 |
| Bulkhead reject | Concurrency cap hit | Rejected operation riêng |
| Pagination empty middle | Empty page + next | HTTP page count tăng, not EOF |
| Pagination maxPages | Guard abort | Logical incomplete, no extra attempt |
| Fan-out 10 calls | Checkout → 10 GETs | 10 attempts, 1 checkout |
| Retry layering | 3x in multiple layers | Test actual request count cap |
| Multiple WebClient subscriptions | 2 independent subscribers | 2 calls, no shared Timer.Sample |
| Mono created not subscribed | No HTTP yet | No completed operation metric |
| 200 + business error | code=TOKEN_EXPIRED | HTTP 200, logical business/auth error |
| 200 + JSON invalid | Decoder throws | HTTP exchange vs logical decode failure |
| 204 / empty body | No content | Contract specific, not fake timeout |
| Response entity huge | Body > size cap | Error with bounded memory |
| Retry after user logout | Session expired mid-job | No cross-user token fallback |
| High-cardinality URLs | 10k dynamic orderIds | Tags stay route templated |
| Dynamic hostname SSRF | Attacker-controlled next URL | Outbound request blocked, labels bounded |
| Raw secret redaction | Authorization/Cookie/cursor present | No metric/log/trace exposure |
| Metrics process restart | Counter resets | rate/increase handles reset |
| Histogram no samples | No traffic | No misleading healthy p99 |
| Two application replicas | Summed histogram buckets | Aggregate p95 correctly |
| Histogram only client-side quantiles | p95 per instance | Never average quantiles |
| Prometheus absent | Exporter disabled | Alert/diagnose no data |
| Scrape stale | Instance gone | No fabricated zero results |
| HTTP2 multiplex | Multiple streams one connection | Inflight/request counters stay meaningful |

### 28.1. Test “exactly once” quan trọng hơn tên metric đẹp

Một custom interceptor có thể tăng Counter trước request và một error handler tăng thêm lần nữa khi 503. Nếu query lấy tổng “requests” từ cả hai, failure branch bị double count. Test bằng **network request count thật** từ mock server và kiểm sum của các mutually exclusive result series bằng total events.

### 28.2. Test histogram aggregation

Nếu hai instances có classic histograms, hãy cộng `_bucket` theo `le` rồi tính quantile. Đừng lấy trung bình p95 mỗi instance. Test với các sample populations lệch nhau để bắt lỗi; ví dụ instance A có 10.000 calls nhanh, instance B có 10 calls chậm — arithmetic mean của hai p95 không phải overall p95.

### 28.3. Test với Spring auto-configured builders

Spring Boot 3.3 instrumentation phụ thuộc việc dùng builder đã được auto-customized. Một integration test nên xác nhận:

- Client được tạo qua Spring-injected `RestClient.Builder`/`WebClient.Builder`.
- Meter `http.client.requests` xuất hiện sau request.
- `client.name`, `uri` template, `status`, `outcome` đúng.
- No-response error có sentinel phù hợp.
- Histogram buckets được tạo khi đã bật đúng config.
- Không có manual duplicate meters cho cùng attempt.
- Các URI path động không tạo 10.000 distinct series.

## 29. Checklist vận hành trước khi đưa outbound metrics lên dashboard

- [ ] Đã phân biệt inbound, HTTP attempt, logical outbound operation và batch job.
- [ ] Đã ghi rõ measurement boundary của mỗi Timer.
- [ ] Có request count và req/s theo từng downstream.
- [ ] Không dùng Gauge thay Counter để tính request rate.
- [ ] Đã phân biệt 5xx, 429, IO_ERROR và các 4xx theo contract.
- [ ] Không cộng exception và status vào numerator hai lần.
- [ ] Technical failure ratio và logical failure ratio có mẫu số nhất quán.
- [ ] Business declines/errors HTTP 200 có metric riêng phù hợp.
- [ ] p50/p95/p99 tính trên histogram có buckets đã kiểm.
- [ ] Không average p95/p99 giữa instances hoặc downstreams.
- [ ] Kết quả histogram quantile có units seconds/ms nhất quán.
- [ ] Sample count/time window được hiển thị cạnh p99.
- [ ] Không giả “no data = 0 latency / 0% error”.
- [ ] URI là template hoặc operation name được allowlist.
- [ ] Nhãn downstream là logical service từ trusted configuration.
- [ ] Không chứa userId/orderId/tenantId/cursor/session trong metric labels.
- [ ] Không log Authorization, Cookie, Set-Cookie, private keys hoặc PII.
- [ ] Prometheus/Actuator endpoints được bảo vệ qua network/auth/TLS.
- [ ] Histogram được bật có chọn lọc với min/max/SLO buckets phù hợp.
- [ ] Đã ước lượng cost/cardinality và theo dõi scrape size.
- [ ] RestClient/WebClient sử dụng auto-configured builders hoặc ObservationRegistry đúng.
- [ ] JDK HttpClient direct calls có manual/agent instrumentation rõ.
- [ ] Connection pool pending/leased và bulkhead/retry metrics có khi cần.
- [ ] Circuit-breaker rejections không được tính nhầm thành HTTP attempts.
- [ ] Cancellations/deadline errors được phân loại rõ.
- [ ] Streaming body duration khác time-to-headers khi cần.
- [ ] Pagination/fan-out có metrics cấp operation và attempts riêng.
- [ ] POST Payment unknown outcome không bị ghi thành decline hoặc retry mù.
- [ ] Test 503→200 đo hai attempts một logical success.
- [ ] Test breaker OPEN đo zero HTTP requests nhưng logical rejects tăng.
- [ ] Test JSON 200 business error và no-response transport error.
- [ ] Test query PromQL trên actual exporter names/labels.
- [ ] Dashboard theo downstream có volume, error, p50/p95/p99 cùng cửa sổ.
- [ ] Alert/SLO có burn-rate policy và xử lý low traffic.
- [ ] Có runbook điều tra p99, timeout, retries, pool saturation.
- [ ] Khi nâng Spring/Micrometer/HTTP engine, test lại measurement boundaries.

## 30. Anti-pattern và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ xem “All HTTP client p95” | Che chênh lệch downstream | Group by destination/operation |
| Đồng nhất attempts với logical calls | Retry làm rate/error sai | Hai metrics/semantics riêng |
| Đếm lỗi chỉ HTTP 5xx | Bỏ DNS/TLS/reset failures | Technical error taxonomy đầy đủ |
| Đếm mọi HTTP 4xx là upstream outage | Lẫn caller errors | Policy theo operation |
| HTTP 200 luôn là business success | Không thấy error envelope | Logical result validation |
| Retry 503 vừa tăng Counter vừa catch exception tăng Counter | Double-count | Exactly-once completion record |
| Đo Mono lúc được tạo | Latency vài microseconds giả | Đo subscription→terminal |
| Không đo cancel | Thiếu events chậm/bị hủy | doFinally / cancellation policy |
| Đo request nhưng không đo body stream | p99 giả thấp khi download | Full consumption timer |
| Tính p99 từ average duration | Không có tail information | Histogram buckets |
| Lấy trung bình p95 giữa services | Sai toán học | Sum hist buckets rồi quantile |
| Để `le` mất khi aggregate | histogram_quantile sai | Group by le |
| Bật histogram mọi labels | Cardinality/cost cao | Chọn SLO-critical meters |
| Dùng raw URL/orderId làm label | Rất nhiều time series, rò dữ liệu | URI templates, low-card tags |
| Đưa exception message thành label | Cardinality + PII | Enum error_kind |
| Quên đơn vị seconds/ms | SLO alert sai gấp 1000 | Naming/unit/test rõ |
| 0 attempts được coi healthy | Breaker có thể OPEN | Logical rejects/no-traffic |
| Không ghi retry attempts | Khó giải thích p99 | Retry count/backoff metric |
| Không ghi pool pending | Không thấy local queue | Connector-specific pool metrics |
| Timeout thành HTTP 504 giả | Phân loại sai tầng | IO_ERROR vs HTTP status 504 |
| Chỉ đo successful requests | Tail “đẹp” khi timeout tăng | Đo all attempts và error split |
| Đo status 503 riêng nhưng quên denominator | Error count thiếu ngữ cảnh | Ratio theo cùng window |
| Chỉ dùng sampled spans làm SLO count | Sampling bias | Counter/Timer toàn eligible events |
| Gắn auth token làm trace tag | Rò credential | Redaction và scoped metadata |
| Public Prometheus endpoint | Lộ hệ thống/traffic | Network/auth/TLS |
| Không test sau đổi request factory | Mất instrumentation | Contract/metrics integration tests |
| Gắn cùng tên metric cho duration khác nhau | Query cộng sai | Tên khác/định nghĩa boundary |
| Dashboard p99 cho 3 samples | Kết luận không vững | Sample count, longer window |

## 31. Câu hỏi tự kiểm tra

1. Ba tín hiệu RED đối với outbound HTTP là gì?
2. Vì sao request count của inbound checkout không bằng outbound calls?
3. Một logical call retry 503,503,200 có bao nhiêu attempts?
4. Trong ví dụ đó, attempt error rate và logical error rate khác nhau thế nào?
5. Vì sao Timer count có thể dùng làm request count mà không cần thêm Counter khác?
6. Counter reset sau process restart ảnh hưởng cách tính req/s ra sao?
7. `rate(counter[5m])` và `increase(counter[1h])` khác nhau thế nào?
8. Tại sao không dùng Gauge để tính request rate?
9. HTTP 5xx ratio bỏ sót những loại lỗi mạng nào?
10. HTTP 429 có nên nằm trong numerator technical failure không?
11. HTTP 404 của Inventory có luôn là dependency outage không?
12. HTTP 200 có thể chứa business failure không? Ví dụ?
13. Lỗi xảy ra trước HTTP response nên có status 503 tự tạo không?
14. Nếu circuit breaker OPEN, HTTP request rate giảm có đồng nghĩa hệ thống khỏe hơn không?
15. Measurement boundary của HTTP client Timer khác logical operation Timer ra sao?
16. p50, p95, p99 là gì theo nearest-rank?
17. Tại sao p50 thấp nhưng p99 cao vẫn gây trải nghiệm tệ?
18. Vì sao p99 cần hiển thị sample count và window?
19. p95 của hai services có thể lấy trung bình cộng không?
20. Percentile histogram khác client-side percentile thế nào?
21. Nhãn `le` có vai trò gì trong classic Prometheus histogram?
22. Vì sao phải sum buckets trước khi tính quantile giữa instances?
23. Prometheus Timer duration thường xuất theo seconds hay ms?
24. Tên Micrometer `http.client.requests` thường ra Prometheus series nào?
25. `client.name` của Spring HTTP client observation thường được lấy từ đâu?
26. Vì sao nên có logical downstream ngoài hostname thực tế?
27. Những nhãn nào gây cardinality explosion hoặc lộ secrets?
28. Bật histogram toàn bộ HTTP clients có chi phí gì?
29. Spring Boot 3.3 instrument RestClient/WebClient qua builder nào?
30. Nếu tự tạo `RestClient.create()` mà không observation registry, điều gì có thể xảy ra?
31. Với JDK HttpClient trực tiếp, đo attempts bằng cách nào?
32. Với `Mono<T>`, đo bằng Timer.Sample ở method return có đúng không?
33. `doFinally` cần xử lý cancellation ra sao để không double count?
34. Vì sao success-only p95 có thể thấp giả khi timeouts tăng?
35. Khi streaming, time-to-headers có phản ánh full transfer duration không?
36. Pagination 200 pages tương ứng bao nhiêu logical job operations?
37. Retry count có luôn bằng HTTP attempts trừ logical count không?
38. Pool acquire pending tăng giải thích loại latency nào?
39. HTTP/2 multiplexing ảnh hưởng cách hiểu sockets count ra sao?
40. Vì sao sampled tracing spans không dùng thay exact SLO request counts?
41. Tại sao phải redact `http.url` trong traces khi có query tokens?
42. `clamp_min` có tự khắc phục no-traffic/no-series không?
43. Alert p99 5m cho một service 2 requests/phút có nhược điểm gì?
44. Tại sao Payment timeout phải được báo unknown outcome?
45. Một dashboard per-downstream tốt cần những panels nào?

## 32. Tài liệu chính thức và chuẩn liên quan

Các tài liệu dưới đây phù hợp khi thực hành với **Java 21, Spring Framework 6.1, Spring Boot 3.3 và Micrometer**. Chúng mô tả cơ chế thư viện; metric naming, labels, SLO và timeout trong ứng dụng thực tế phải kiểm tra tại runtime.

- **Spring Boot 3.3 — Metrics:** [Spring Boot 3.3 Actuator Metrics](https://docs.spring.io/spring-boot/3.3/reference/actuator/metrics.html). HTTP client observations cho RestTemplate, RestClient, WebClient; builder auto-configuration, metric `http.client.requests` và distribution settings.
- **Spring Boot 3.3 — Application Properties:** [Common Application Properties](https://docs.spring.io/spring-boot/3.3/appendix/application-properties/). Các khóa `management.metrics.distribution.percentiles-histogram`, `minimum/maximum-expected-value`, `slo` và endpoint controls.
- **Spring Framework — Observability Support:** [Spring Observability](https://docs.spring.io/spring-framework/reference/integration/observability.html). Các low-cardinality labels `method`, `uri`, `client.name`, `status`, `outcome`, `error`.
- **Spring Framework 6.1 — RestClient.Builder:** [Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/client/RestClient.Builder.html). `observationRegistry`, `observationConvention`, `clone`.
- **Spring Framework 6.1 — WebClient.Builder:** [Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/reactive/function/client/WebClient.Builder.html). Cấu hình ObservationRegistry và conventions.
- **Micrometer — Histograms and Percentiles:** [Micrometer reference](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html). `publishPercentileHistogram`, `publishPercentiles`, `serviceLevelObjectives`, histogram aggregation.
- **Micrometer — Timers:** [Micrometer Timer reference](https://docs.micrometer.io/micrometer/reference/concepts/timers.html). Timer.Sample, count, totalTime và duration recording.
- **Prometheus — Querying Functions:** [Prometheus histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile). Classic vs native histogram, `le`, aggregation và bucket interpolation.
- **Prometheus — Histograms and Summaries:** [Prometheus practices](https://prometheus.io/docs/practices/histograms/). Những giới hạn của quantile aggregation.
- **Grafana — Prometheus query editor:** [Grafana docs](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/). Query, panels, rate và p95 histogram.
- **Java SE 21 HTTP client:** [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html). HTTP send/sendAsync, body lifecycle và request timeout semantics.
- **HTTP Semantics:** [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110). HTTP status, method semantics, 429/503 và Retry-After theo bối cảnh.
- **W3C Trace Context:** [W3C Trace Context](https://www.w3.org/TR/trace-context/). Traceparent/tracestate propagation cần trust-boundary và privacy review.

**Lưu ý áp dụng:** Ví dụ metrics/PromQL dùng classic histogram của Prometheus và convention Spring 6.1/Boot 3.3. Không có lệnh Gradle/test hoặc QA chuyên môn STEP 6 nào được thực thi ở bước viết bài này. Trước khi copy code vào production, xác minh request factory, ObservationRegistry, classifier, actual labels, histogram buckets, exporter, auth/TLS/pool policies và measurement boundary của HTTP client đang dùng.

**Ghi nhớ:** **Muốn đo số request, tỷ lệ lỗi và p50/p95/p99 theo hệ thống đích, phải định nghĩa đúng cấp đo và mẫu số.** HTTP attempts khác logical calls; 503→200 sau retry tạo hai attempts nhưng có thể chỉ một logical success. Theo dõi `http.client.requests` của Spring Boot 3.3 và bổ sung logical-operation metrics khi cần, gắn downstream/operation có cardinality thấp, không gắn raw URL/userId/cursor/token. Để có p50/p95/p99 tổng hợp giữa instances, xuất **histogram buckets**, `sum by (le, client_name)` rồi dùng `histogram_quantile`, không trung bình các percentiles riêng lẻ. Xem latency cùng sample count, errors, retries, circuit-breaker rejects, pool pressure và traces/logs đã redacted; luôn phân biệt không có HTTP traffic với dependency khỏe. Như vậy dashboard không chỉ đẹp mà còn giúp **chỉ đúng hệ thống đích đang gây lỗi hoặc độ trễ và xác định nguyên nhân để xử lý an toàn**.
