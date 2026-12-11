# Phân biệt một thao tác nghiệp vụ với các lần retry bên dưới

## 1. Sự cố mở đầu: 90% thao tác tra giá thành công nhưng dashboard HTTP chỉ báo 64%

Một ứng dụng tích hợp gọi dịch vụ danh mục đối tác để tra giá trước khi tạo đơn. Hệ thống xử lý **100 thao tác nghiệp vụ** `lookupPrice`. Chính sách retry cho phép tối đa ba **lần thử HTTP** trên các lỗi tạm thời.

Giả sử có ba nhóm kết quả:

| Nhóm thao tác | Số thao tác | Các lần HTTP | Kết quả nghiệp vụ |
|---|---:|---|---|
| Thành công ngay | 70 | Mỗi thao tác một lần: `200` | 70 thành công |
| Thất bại tạm thời, thử lại thành công | 20 | `503 → 200` | 20 thành công |
| Hết retry budget | 10 | `503 → 503 → 503` | 10 thất bại |
| **Tổng** | **100** | **140 lần HTTP** | **90 thành công, 10 thất bại** |

Khi nhìn dashboard ở **tầng HTTP attempt**: 90 response `200` và 50 response `503`, tức tỷ lệ HTTP responses thành công chỉ `90/140 ≈ 64,3%`. Khi nhìn ở **tầng thao tác nghiệp vụ**: 90 trong 100 `lookupPrice` trả kết quả hợp lệ, tức **90% thành công**. Cả hai số đều có thể đúng, nhưng đang trả lời **hai câu hỏi khác nhau**.

Một cách đo sai có thể gây ba hậu quả: báo động sai vì đếm cùng một thao tác nhiều lần; che giấu tình trạng upstream chập chờn vì chỉ đo kết quả cuối; và tăng retry vô hạn để đẩy business success lên cao nhưng làm đối tác quá tải.

Đây là bài thuộc chương **Quan sát lời gọi** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, có mục tiêu thiết kế HTTP client tin cậy từ URI, header, method, response, authentication tới timeout, retry, kết nối và kiểm thử mạng bất thường bằng JDK HttpClient, Spring RestClient/WebClient. Chủ đề trực tiếp là **phân biệt một thao tác nghiệp vụ với các lần retry bên dưới** để đo đúng độ tin cậy và tác động tải.

### Kết quả học tập

Sau khi học, bạn có thể:

1. Định nghĩa rõ `logical operation`, `attempt`, `wire request`, `retry`, `resend`, `redirect` và `cache hit`.
2. Tính chính xác success rate, retry rate, attempts per operation, retry amplification, latency và error budget ở **đúng tầng**.
3. Tracing một operation qua nhiều outbound HTTP attempts mà không tạo duplicate “HTTP client logical span” trái semantic conventions.
4. Cấu hình Micrometer Observation của Spring RestClient/WebClient và chủ động đo **business operation** riêng.
5. Nhận biết số attempt do Resilience4j, Reactor retry operator, Apache HttpClient, OkHttp, JDK transport hoặc proxy che giấu.
6. Thiết kế budget, deadline, backoff, `Retry-After`, idempotency và cancellation không làm số liệu sai.
7. Xác định dữ liệu nào được phép vào metrics/traces/logs mà không rò token, ID hoặc tăng cardinality.
8. Tạo kiểm thử với HTTP stub, kiểm cả logical calls, HTTP attempts, final outcome và spans sau retry.

**Phạm vi ví dụ:** Java 17, Spring Framework 6.2/Boot 3.x, Micrometer Observation/Tracing, Project Reactor 3.x, Resilience4j 2.x khi chọn, Apache HttpClient 5.x, OkHttp 4.x/5.x. Các API đo lường/semantic conventions có thể khác theo version; kiểm chính runtime dependencies và instrumentations đang dùng. Các địa chỉ `example.invalid` chỉ là ví dụ, không phải dịch vụ thật.

## 2. Mỗi tầng có một đơn vị đếm khác nhau

| Tên | Đơn vị | Khi bắt đầu / kết thúc | Ví dụ |
|---|---|---|---|
| **Business operation** | Một yêu cầu mang ý nghĩa nghiệp vụ | Từ khi adapter nhận lệnh tới khi có final result/error/cancel | `lookupPrice(productId)` |
| **Logical client call** | Một lần gọi API của HTTP facade | Gọi `RestClient.get...` hoặc một subscription WebClient tùy instrumentation | `GET /prices/{id}` |
| **Retry execution** | Một policy invocation quản lý 1..N attempts | Từ attempt đầu đến khi thành công/hết điều kiện retry | Resilience4j `Retry` |
| **Retry attempt** | Một lần thực thi lại hành động được decorate | Mỗi lần supplier/publisher được chạy/subscribed | 1/2/3 |
| **HTTP exchange** | Một request và response/exception theo client instrumentation | Có thể đo header/body tùy transport | `GET→503` |
| **Wire request** | Một request thực sự đi tới mạng/peer | Tính khi transport phát request; có thể chưa tới origin | HTTP/2 stream |
| **Origin request** | Một request thực sự tới server origin | Sau proxy/CDN/network middleboxes | CDN miss tới origin |
| **TCP connection** | Một connection/HTTP2 transport | Connect → close/reuse | N requests dùng chung connection |
| **Trace** | Quan hệ nhân quả giữa spans | Theo sampling/propagation | Một inbound request dẫn tới 3 HTTP attempts |
| **Cache hit** | Dùng stored representation | Có thể không phát wire request | OkHttp disk HTTP cache |
| **Queue wait** | Chờ permit/bulkhead/pool | Trước khi phát attempt hoặc trước socket | Pool acquire 200ms |

**Một request trong code không đồng nghĩa một packet, connection hay origin call.** Một HTTP client có thể theo redirect, xác thực lại, revalidate cache hoặc tự retry connection. Hệ thống trung gian cũng có thể retry request mà caller không thấy.

### 2.1. Cần đặt tên metric phản ánh đơn vị

Một hệ thống có thể dùng các metric **do ứng dụng tự định nghĩa**, ví dụ:

- `integration.operation.total` — **một lần cho mỗi kết quả cuối**.
- `integration.operation.duration` — timer **toàn thao tác**, gồm các attempts và backoff trong scope.
- `integration.http.attempts.total` — **một lần cho mỗi attempt được quan sát ở layer xác định**.
- `integration.retry.scheduled.total` — khi policy quyết định sẽ có một retry (không tính first attempt).
- `integration.retry.exhausted.total` — khi policy dùng hết quota mà operation cuối cùng thất bại.
- `integration.http.network.requests.total` — khi có hook network thực, không phải chỉ facade invocation.
- `integration.operation.inflight` — số operations đang mở.
- `integration.http.attempt.inflight` — số attempts đang hoạt động.

Đây là **tên đề xuất**, không phải các metric Java/Spring tự động xuất bản. Trong phần còn lại, luôn nói rõ tầng được đếm; không mặc định `http.client.requests` của Spring tương đương network wire attempt ở mọi HTTP backend.

## 3. Sơ đồ ba lớp: operation → retry policy → outbound exchanges

```mermaid
flowchart TD
    A["Business caller: lookupPrice"] --> B["Operation boundary: auth + final outcome + duration"]
    B --> C["Retry policy: eligibility, max attempts, backoff, deadline"]
    C --> D["Attempt 1: GET -> 503"]
    C --> E["Attempt 2: GET -> 503"]
    C --> F["Attempt 3: GET -> 200"]
    D --> G["HTTP client observation / transport"]
    E --> G
    F --> G
    G --> H["DNS / pool / TLS / proxy / network"]
    I["Operation metric: one final success"] -.-> B
    J["Retry metric: two retries"] -.-> C
    K["Attempt metric: three exchanges"] -.-> G
```

Với một thao tác đã thành công ở attempt thứ ba:

```text
logical operation:   1
retry-policy calls:  1
attempts observed:   3
scheduled retries:   2
final business result: SUCCESS
intermediate HTTP:   503, 503
final HTTP:          200
connection creations: 0..3 (reused / already pooled)
origin requests:     0..3+ (proxy/cache behavior)
```

Số connections/origin requests **không suy trực tiếp** từ số attempts nếu có pooling, redirects, proxies hoặc cache. Không tuyên bố “3 attempts = 3 TCP connections”.

## 4. Kết quả attempt khác kết quả operation

Một lần thử HTTP trả `503` là một **failed attempt**, nhưng nếu retry sau đó trả `200` và body hợp lệ, operation có thể là `SUCCESS`.

Ngược lại, attempt HTTP trả `200` không nhất thiết là business success:

- Body không parse được do schema partner thay đổi.
- JSON chứa `{"success":false,"errorCode":"PAYMENT_REJECTED"}`.
- Response 202 chỉ chấp nhận xử lý bất đồng bộ, chưa xác nhận hoàn tất.
- Body thuộc nhầm tenant hoặc data version không hợp lệ.
- HTTP 204 nhưng operation cần bắt buộc một ID.
- Operation phải ghi DB sau response, nhưng DB commit thất bại.

**Một HTTP status không thay được domain outcome.** Gateway/adapter biết operation thành công khi nào; low-level HTTP client chỉ biết một exchange đang ở trạng thái gì.

### 4.1. Quy ước final outcome có thể triển khai

| Outcome thao tác | Mô tả |
|---|---|
| `success` | Trả kết quả hợp đồng nghiệp vụ hợp lệ |
| `business_rejected` | Lệnh được xử lý và từ chối hợp lệ theo domain; phân biệt với hỏng hạ tầng |
| `not_found` | Resource không tồn tại theo contract, có thể là expected result |
| `failed_dependency` | Hết attempts hoặc gặp non-retryable dependency error |
| `failed_validation` | Không đọc/kiểm tra được payload |
| `timed_out` | Hết tổng deadline khi operation chưa có kết quả |
| `cancelled` | Caller dừng operation (không tự đồng nghĩa error hoặc rollback) |
| `unknown_outcome` | Không biết remote side effect đã commit hay chưa |
| `blocked_policy` | Bị bulkhead/circuit/destination policy từ chối trước network |

Đây là **classification đề xuất**, tùy SLO mà `not_found` hoặc `business_rejected` có thể được xem là expected/“successful” về mặt reliability. Không gộp thành `500` chỉ để dashboard dễ vẽ.

### 4.2. Success rate của business operation

Với `N_ops` final operations đủ điều kiện SLO và `N_success` có outcome được định nghĩa là thành công:

\[
S_\mathrm{operation} = \frac{N_\mathrm{success}}{N_\mathrm{ops}}.
\]

Không lấy `N_http_2xx / N_http_attempts` làm business SLO khi một operation có thể gọi HTTP nhiều lần.

## 5. Metric nào nên đếm thất bại tạm thời?

Mục tiêu của observability là **đồng thời** trả lời:

1. Người dùng/luồng nghiệp vụ có được phục vụ không?
2. Đối tác và network đang trục trặc ở mức nào?
3. Retry policy đang sửa được lỗi hay khuếch đại tải?

| Câu hỏi | Metric phù hợp | Đơn vị |
|---|---|---|
| Khách hàng thành công bao nhiêu %? | Final operation success ratio | Operations |
| Đối tác trả 5xx bao nhiêu? | HTTP attempts theo status | Exchanges |
| Có bao nhiêu operations cần retry? | Retry incidence / operations with retries | Operations |
| Đã phát thêm bao nhiêu calls vì retry? | Scheduled/executed retry count | Attempts phụ trội |
| Retry có cứu được thao tác không? | Recovered operations / retried operations | Operations |
| Có bao nhiêu fail sau retry? | Exhausted operations | Operations |
| Proxy/CDN có giảm origin calls không? | Peer/origin logs + cache hits | Requests |
| p95 mà user cảm nhận? | End-to-end operation duration | Operations |
| Chậm ở connect hay response? | Transport phase timers | Phases |
| Đang bị overload? | Inflight, queues, pool acquire, 429, concurrency | Đồng thời/lần |

Tỷ lệ attempt errors tăng nhưng operation failures chưa tăng có thể là **early warning** tốt. Ngược lại, nếu chỉ đo final success, bạn có thể không biết hệ thống đang dùng hết retry budget và sắp suy giảm mạnh.

## 6. Toán học chuẩn: retry amplification và recovery effectiveness

Ký hiệu:
- `O`: số logical operations đã bắt đầu/hoàn tất theo cửa sổ đo được xác định.
- `A`: số HTTP attempts thực sự được **tầng đo đang xét** đếm.
- `R`: số retry attempts sau lần đầu.
- `T`: số operations đã có ít nhất một lần retry.
- `Q`: số operations retry rồi phục hồi thành công.
- `E`: số operations hết retry và không phục hồi.

Nếu **mỗi operation luôn thực hiện ít nhất một attempt, không có redirect/cache/internal resend và mọi attempt được instrument**, thì:

\[
A = O + R,\qquad \text{amplification} = \frac{A}{O}.
\]

Với ví dụ 100 operations, 140 HTTP exchanges:
- `A/O = 1.4` attempts/operation.
- `R = 140 - 100 = 40` retry attempts.
- `T = 20+10 = 30` operations có retry; retry incidence = `30%`.
- `Q=20` recovered operations; rescue rate trong nhóm retried = `20/30 ≈ 66,7%`.
- `E=10` cuối cùng thất bại.
- `90/100 = 90%` business success.
- `90/140 ≈ 64,3%` HTTP-attempt success.

**Không dùng `R=A−O` khi có zero-attempt short circuits** (cache hit, circuit breaker open), concurrent windows chưa hoàn tất, transport resends, redirects hoặc khác cách đo. Trong thực tế nên ghi `executedRetries` và `attempts` trực tiếp, dùng quan hệ `A≈O+R` như sanity check chỉ khi các giả định đúng.

### 6.1. Phân biệt retry scheduled và retry executed

Policy có thể phát sự kiện “đợi 5 giây rồi retry”, nhưng caller cancel sau 2 giây. Retry **đã được lên lịch** nhưng **chưa gửi** HTTP attempt. Nếu chỉ dùng `onRetry` event để đếm `network_requests`, sẽ đếm dư. Nên tách:
- `retry_scheduled` khi quyết định.
- `retry_executed` tại start attempt sau.
- `http_network_requests` khi transport thực sự phát.
- `operation_cancelled` khi caller cancel.

### 6.2. Một operation có thể có 0 network attempts

Ví dụ CircuitBreaker OPEN trước connect hoặc app cache hit. Business operation có thể trả fallback thành công mà không phát HTTP, hoặc fail-fast với một error được phân loại là policy rejection. Không nhét chúng vào `HTTP 503 attempts`; cần tag `blocked_policy`/`cache_hit` ở operation.

## 7. Latency: cộng thời gian các attempts chưa đủ

Cho một operation với ba attempts:

```text
t=0ms        operation start
t=0..120     attempt 1 (503)
t=120..320   retry backoff 200ms
t=320..700   attempt 2 (503)
t=700..1200  retry backoff 500ms
t=1200..1500 attempt 3 (200)
t=1500..1550 decode/validate DTO
t=1550       operation success
```

Khi đó:
- Attempt durations = `120ms, 380ms, 300ms`.
- Backoff time = `700ms`.
- Decode/validation = `50ms`.
- **Operation duration = 1.550ms**.
- Trung bình attempt = `800/3 ≈ 267ms`, **không** đại diện perceived latency.

```mermaid
gantt
    title Một operation gồm network, backoff và decode
    dateFormat X
    axisFormat %L ms
    section Operation
    HTTP attempt 1        :a1, 0, 120
    Backoff 1             :b1, 120, 320
    HTTP attempt 2        :a2, 320, 700
    Backoff 2             :b2, 700, 1200
    HTTP attempt 3        :a3, 1200, 1500
    Decode/validate       :d1, 1500, 1550
```

Mermaid Gantt dùng numeric time có thể cần chỉnh renderer tùy Markdown processor; timeline text phía trên là nguồn giải thích chính.

### 7.1. Thời gian operation còn nhiều thành phần

\[
T_\mathrm{operation}
= T_\mathrm{queue}
+ \sum_i T_{\mathrm{attempt},i}
+ \sum_j T_{\mathrm{backoff},j}
+ T_\mathrm{transform}
+ T_\mathrm{persistence}
+ T_\mathrm{other}.
\]

Công thức là mô hình **tuần tự**: với fan-out song song, thời gian end-to-end **không** bằng tổng durations các branches, mà liên quan critical path. Khi một operation gọi ba services đồng thời rồi chọn kết quả, đừng cộng thời gian của các spans con để suy total latency.

### 7.2. Histogram và percentiles phải đo đúng tầng

- p95 của `http.client.requests` cho biết phân bố **HTTP client exchanges theo instrumentation**.
- p95 của `integration.operation.duration` cho biết **business operation** bao retry/backoff/validation.
- p95 **không tính được** bằng trung bình p95 của individual attempts, và percentiles không có tính cộng/trừ trực tiếp.
- Một retry policy có thể tăng business success nhưng làm p95/p99 operation latency tệ hơn. SLO phải xem **cả success và latency**.

## 8. “Retry” có thể xuất hiện ở nhiều tầng mà bạn không nhìn thấy

Một thao tác có thể đi qua:

```mermaid
flowchart TD
    A["Application operation"] --> B["Resilience4j / Reactor Retry"]
    B --> C["RestClient / WebClient exchange"]
    C --> D["HTTP library automatic retry / redirect / auth challenge"]
    D --> E["Client HTTP cache or proxy"]
    E --> F["Service mesh / gateway retry"]
    F --> G["Origin"]
```

Các số:
- Application thấy `1 logical operation`.
- Resilience4j thấy `1 decorated call` với ví dụ `3 supplier invocations`.
- HTTP backend có thể follow một redirect và phát `2 network exchanges` trong mỗi invocation.
- Egress proxy có thể retry tới origin 2 lần sau một request client.
- Origin có thể nhận nhiều hơn số “attempt” mà application đã đếm.

Nếu hai tầng retry độc lập đều cho tối đa **3 attempts**, worst-case đơn giản có thể là **3 × 3 = 9** network requests cho một logical operation (trong phạm vi không có short-circuit), chưa tính proxy/redirect. Đây là lý do cần inventory retry ở từng tầng và vô hiệu/giới hạn policy chồng lặp khi không cần thiết.

### 8.1. “HTTP client call” và “wire attempt” không phải luôn 1:1

- OkHttp application interceptor thường một lần per high-level call, nhưng network interceptor theo network exchanges.
- Apache HttpClient protocol hooks có thể được gọi khác exec-chain hooks khi retry/redirect.
- Spring Observation có scope **HTTP client exchange** theo abstraction, không mặc nhiên chứng minh mọi hidden socket-level resend đã được ghi.
- JDK HttpClient có thể có transport-specific retry/redirect behavior; không có builder-level generic interceptor giống Spring.
- Cache hit có thể không tạo network exchange, dù caller vẫn nhận response.

Khi dashboard đòi **physical attempts**, phải có transport/network instrumentation tương ứng và đối chiếu HTTP stub/proxy/origin logs.

## 9. Retry budget: cùng một request không được nhân vô hạn

Có ba giới hạn khác nhau:

1. **Số attempts tối đa**: ví dụ tối đa ba lần tính cả attempt đầu.
2. **Tổng thời gian**: ví dụ operation deadline 2,5 giây tính cả backoff.
3. **Tải/chi phí cho upstream**: ví dụ mỗi partner chỉ cho 200 outbound attempts/s, concurrency 40.

Một policy có `maxAttempts=3` không có nghĩa sẽ thực hiện đủ ba lần: nếu attempt đầu thành công thì stop; nếu caller cancel hoặc deadline hết thì stop; nếu lỗi không retryable thì stop; nếu quota/circuit không cho phép thì fail/short-circuit.

### 9.1. Max attempts khác max retries theo library

- **Resilience4j Retry `maxAttempts(3)`:** thường gồm **initial call** và tối đa 2 retries.
- **Reactor `Retry.backoff(2, ...)`:** số **retries thêm**, nên tối đa 3 subscriptions/attempts nếu eligible.
- **Một số transport retry strategies:** có conventions riêng về execution count, idempotency và exception classes.
- **Feign/OpenFeign:** retry defaults/cấu hình có thể khác Spring Cloud OpenFeign; đừng suy chỉ từ interface name.

Để tránh lỗi off-by-one, luôn viết test “first response 503, second 503, third 503” rồi assert **exact** count tại HTTP stub.

### 9.2. Retry budget theo lưu lượng

Nếu 1.000 logical operations/s và average amplification = 1,4 thì sẽ tạo khoảng **1.400 attempt invocations/s** tại layer đó. Đối tác chỉ cho 1.100 requests/s có thể bị 429 nhiều hơn, dẫn tới feedback loop:

```text
partner slow → more retries → higher attempt QPS
             → more queuing/429 → more retries
```

Cần rate limiting theo **attempt thực**, adaptive concurrency, jitter và error/latency budgets. Không tăng attempts vô điều kiện khi partner quá tải.

## 10. Safe retry: thành công không có nghĩa request chưa hề tạo side effect

Với HTTP GET danh mục (safe/idempotent theo contract), một retry sau `503` thường có thể chấp nhận. Với `POST /orders`, timeout có thể xảy ra **sau khi server tạo đơn**, nhưng client chưa nhận response.

```mermaid
sequenceDiagram
    participant B as Business
    participant C as Client retry policy
    participant P as Partner API
    B->>C: createOrder(opId=order-42)
    C->>P: POST /orders Idempotency-Key=order-42
    Note over P: Partner commits order
    P--xC: Response lost / read timeout
    Note over C: Outcome UNKNOWN
    C->>P: Retry SAME key + replayable body
    P-->>C: Prior result / deduplicated receipt
    C-->>B: One business order result
```

Nếu partner **không** thực thi idempotency key hoặc lookup-by-business-ID, retry có thể tạo hai đơn. Interceptor tự tạo UUID mới cho mỗi attempt càng làm dedup vô hiệu.

**Ba kết quả cần phân biệt:**
- `HTTP attempt failed`: client không nhận được response hoàn chỉnh.
- `Business operation unknown_outcome`: remote side effect có thể đã commit.
- `Business operation failed`: thực sự biết operation không hoàn thành theo contract.

Không báo “order failed, có thể thử lại an toàn” chỉ vì request timeout, nếu chưa có reconciliation/idempotency.

### 10.1. Idempotency key khác trace ID và attempt ID

| ID | Giữ nguyên qua retries? | Gắn với gì? |
|---|---|---|
| `business operation ID` | **Có** | Một ý định nghiệp vụ |
| `Idempotency-Key` | **Có** | Một logical side effect mà partner dedup |
| `trace ID` | Thường **có** trong cùng distributed trace khi có parent context | Quan hệ nhân quả |
| `operation span ID` | Một span cho logical business operation | Business boundary |
| `HTTP client span ID` | **Khác cho từng attempt span** | Một attempt/exchange |
| `HTTP attempt ID` | Có thể khác theo attempt | Debug network |
| `request server ID` | Do partner phát theo request | Server exchange |
| `retry ordinal` | 0,1,2… tùy quy ước | Attempt order, không unique global |

Không dùng raw idempotency key chứa PII/order number làm metrics label; chỉ đưa vào protected audit nếu thật sự cần và có redaction/retention.

## 11. HTTP 429, 503 và Retry-After: kết quả ngắn hạn không phải final outcome

Một `429 Too Many Requests` có thể đi kèm `Retry-After`, giá trị là **delay seconds** hoặc **HTTP-date**. `503 Service Unavailable` cũng có thể phát Retry-After theo HTTP semantics.

Ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Content-Type: application/problem+json
```

Tầng HTTP nên ghi:
- Attempt status `429`.
- Partner/approved endpoint.
- Retry-After delay bucket nếu được phép, không raw untrusted high-cardinality header.
- Attempt duration.
- Error body đã được consume/release đúng.

Tầng retry quyết định:
- Có quyền retry operation này không?
- Thời gian còn lại trong deadline có đủ ≥ 2s?
- RateLimiter/bulkhead còn capacity không?
- Tổng attempts đã tới budget chưa?
- Request body có replayable không?
- Đối tác quy định 429 quota theo user/tenant/client-registration nào?

Tầng operation ghi **một final outcome**, bất kể có một hay nhiều 429 trước đó.

### 11.1. Không đánh dấu retry scheduled là một network request

Khi Retry-After yêu cầu đợi 30 giây nhưng caller deadline chỉ còn 5 giây, chính sách có thể từ chối retry. Metric operation là `timed_out`/`failed_dependency`, retry scheduled/executed có thể là **0** tùy thời điểm quyết định, HTTP attempt đầu là 1. Đừng “dự đoán” sẽ có attempt thứ hai ngay khi đọc Retry-After.

### 11.2. 401, 403, 409, 422 không phải transient network failure mặc định

- `401` có thể yêu cầu refresh token; nếu được phép, chỉ thử lại trong giới hạn và đúng user.
- `403` thường là authorization/scope problem, không retry mù.
- `409/412` thường cần reconciliation/optimistic concurrency logic.
- `422` thường validation lỗi bền vững.
- `404` ở catalog có thể là expected not-found; ở API khác có thể là endpoint misconfiguration.

Retry classification thuộc **API contract**, không chỉ status class.

## 12. Traces: mô hình quan hệ nhân quả thay vì đếm spans làm KPI

Một inbound request `POST /checkout` có thể gọi gateway `lookupPrice`, retry ba HTTP attempts:

```text
Trace T1
  HTTP SERVER POST /checkout               (server span)
    INTERNAL partner.catalog.lookup_price    (business operation span)
      HTTP CLIENT GET /prices/{id} #1 503    (client span)
      HTTP CLIENT GET /prices/{id} #2 503    (client span, resend_count=1)
      HTTP CLIENT GET /prices/{id} #3 200    (client span, resend_count=2)
```

**Quan trọng với OpenTelemetry:** HTTP semantic conventions ưu tiên tạo **một HTTP CLIENT span cho mỗi lần gửi qua wire**, dùng thuộc tính `http.request.resend_count` cho lần gửi lại (bao gồm redirects và auth retries theo spec), và **không đồng thời tạo một “HTTP client logical encompassing span”** trùng với các attempt spans. **Một span business `SpanKind.INTERNAL` là hợp lệ về mặt thiết kế** khi nó thực sự biểu diễn một operation mang ý nghĩa khác với “HTTP client logical request”.

### 12.1. Trường hợp instrumentation chỉ thấy high-level call

Nếu transport không expose per-wire-attempt hooks, OTel cho phép một HTTP client span ở tầng high-level. **Không tự nhân thêm** attempt spans khi không có evidence rằng mỗi span thực sự đo một send. Khi backend auto retries/redirects ẩn, trace có thể chỉ có một client span, còn origin có nhiều server spans. Ghi rõ giới hạn instrumentation và dùng transport events/server logs để điều tra.

### 12.2. Span status vs final business status

- Attempt `503` có thể có HTTP client span `Error`.
- Operation cuối có thể `success` nếu attempt sau thành công; internal operation span có thể giữ `OK` hoặc unset theo instrumentation policy.
- Một `404` có thể không là error ở business layer nếu API tra cứu optional resource.
- Caller cancellation không mặc nhiên là dependency error; OTel khuyến nghị không coi intentional cancellation là HTTP client span error khi biết chắc.
- Một status `200` với JSON mapping exception vẫn có thể tạo business operation error.

**Không tính “số span Error / tổng spans” thành tỷ lệ thao tác nghiệp vụ thất bại.** Một operation thường có nhiều spans, sampling có thể loại một số và span hierarchy không đồng nghĩa denominator logic.

## 13. OpenTelemetry HTTP spans: per-send và resend_count

Theo OpenTelemetry HTTP semantic conventions, HTTP client span nên đại diện **một lần gửi request qua wire** khi instrumentation làm được. Thuộc tính `http.request.resend_count` biểu diễn số lần gửi lại tính từ lần gửi ban đầu, thường:

| HTTP send trong cùng logical client request | resend_count |
|---|---:|
| Lần đầu | Không có hoặc 0 theo implementation/spec |
| Lần gửi lại thứ nhất | 1 |
| Lần gửi lại thứ hai | 2 |

**Đừng** hiểu `http.request.resend_count` là số operations đã retry, và **đừng** giả định một HTTP client instrumentation đã hỗ trợ đầy đủ thuộc tính đó. Semantics của resend có thể bao gồm **redirects và authorization retries**, không chỉ resilience-layer retries. OpenTelemetry cũng mô tả trường hợp HTTP client chỉ có thể tạo một high-level client span; quan hệ các spans thực tế phải được đối chiếu với library/version đang dùng.

### 13.1. Ba dạng trace có thể hợp lý

**A — Manual operation span + per-attempt HTTP spans:**

```text
SERVER POST /checkout
└── INTERNAL partner.catalog.lookup
    ├── CLIENT GET /prices 503
    ├── CLIENT GET /prices 503
    └── CLIENT GET /prices 200
```

**B — Manual operation span + một client span ở abstraction layer:**

```text
SERVER POST /checkout
└── INTERNAL partner.catalog.lookup
    └── CLIENT GET /prices 200  (HTTP library did hidden retries)
```

Trong B, một client span `200` **không chứng minh** không có resend bên dưới.

**C — Không có parent transaction trace (scheduled background job):**

```text
INTERNAL partner.catalog.lookup (new root trace)
├── CLIENT GET /prices 503
└── CLIENT GET /prices 200
```

Một scheduled job có thể khởi tạo business span/root trace rõ, truyền context qua retry chain; không cần cố chế inbound SERVER span nếu không có HTTP caller.

### 13.2. Span status không phải SLO counter

HTTP 503 span là lỗi của lần HTTP đó. Nếu client trả 200 sau retry thì operation span có thể thành công. Nếu một operation có 10 spans và một bị sampled out, tỷ lệ spans lỗi không phản ánh tỷ lệ business operations thất bại. **SLO nên lấy từ operation-level metric với denominator rõ**, trace chủ yếu phục vụ causal diagnostics.

### 13.3. Thận trọng với semconv migration

OpenTelemetry đã chuyển một số tên:
- `http.method` → `http.request.method`.
- `http.status_code` → `http.response.status_code`.
- `http.client.duration` → `http.client.request.duration`, unit từ milliseconds sang seconds.

Một số instrumentation có `OTEL_SEMCONV_STABILITY_OPT_IN` và có thể phát old/new/duplicated semconv trong giai đoạn chuyển tiếp. **Không** ép đổi dashboard chỉ vì xem được doc mới; kiểm exporter/collector/runtime version và tránh double counting khi cùng metric cũ/mới đều được xuất.

## 14. Micrometer Observation trong Spring HTTP clients

Spring Framework 6.2 hỗ trợ `ObservationRegistry` để phát observation tên **`http.client.requests`** cho `RestTemplate`, `RestClient` và `WebClient`. Tài liệu Spring mô tả HTTP client exchange observation bao gồm request/response exchange, có thể tới bước body deserialization.

Khi dùng Spring Boot, `RestClient.Builder` và `WebClient.Builder` do Boot cấu hình có thể đã có registry/handlers; nếu tự dùng `RestClient.builder()`/`WebClient.builder()` ở ngoài auto-configuration, cần kiểm việc attach registry.

**Mẫu cấu hình** (nếu ứng dụng đã có `ObservationRegistry`):

```java
@Configuration(proxyBeanMethods = false)
class PartnerHttpObservabilityConfig {

    @Bean
    RestClient priceRestClient(
            RestClient.Builder builder,
            ObservationRegistry observations) {

        return builder.clone()
            .baseUrl(
                "https://prices.partner.example.invalid")
            .observationRegistry(observations)
            .build();
    }

    @Bean
    WebClient orderWebClient(
            WebClient.Builder builder,
            ObservationRegistry observations) {

        return builder.clone()
            .baseUrl(
                "https://orders.partner.example.invalid")
            .observationRegistry(observations)
            .build();
    }
}
```

Thực tế cấu hình TLS, OAuth2, pooling, proxy, redirect policy và timeouts vẫn bắt buộc. `ObservationRegistry` **không** làm client an toàn hơn về security, và không tự tạo một business-level operation metric.

### 14.1. ObservationRegistry không phải MeterRegistry

`ObservationRegistry` quản lý lifecycle observations; `MeterRegistry` quản lý metrics. Observation cần handlers (ví dụ Micrometer metrics/tracing handler) được đăng ký để ghi timers/spans. Trong Spring Boot Actuator/Tracing cấu hình đúng, handlers thường do Boot cung cấp. Nếu tạo `ObservationRegistry.create()` trong unit test mà không add handlers, việc start/stop observation **không tự sinh metric**.

### 14.2. HTTP client low-cardinality tags

Theo Spring Framework 6.2 reference, HTTP client observation thường có:
- `method`.
- `uri` dạng request URI template (hoặc fallback).
- `client.name`.
- `status` (hoặc `IO_ERROR`/`CLIENT_ERROR` khi không có status).
- `outcome`.
- `error` class (theo instrumentation).

`http.url` là **high-cardinality context**; URL tuyệt đối có thể chứa query/signed token. **Không** copy high-cardinality values sang Prometheus tags hoặc logs. Giữ URI template như `/v1/prices/{id}`, không `/v1/prices/12345?token=...`.

### 14.3. Spring metric không đồng nghĩa custom business metric

`http.client.requests` báo về **outbound HTTP exchange** theo Spring client instrumentation. `integration.operation.duration` do bạn định nghĩa báo toàn bộ operation gồm các attempts, backoff, application validation, fallback và final outcome.

Không tái sử dụng tên `http.client.requests` cho timer application operation, vì semantic mismatch sẽ phá dashboard và có thể sinh metric series trùng nghĩa sai.

## 15. Micrometer Timer cho một business operation đồng bộ

Một `Timer.Sample` được tạo **một lần** trước retry và stop **một lần** khi operation kết thúc. Mã mẫu dùng `MeterRegistry` do Spring Boot quản lý:

```java
public final class OperationMetrics {
    private final MeterRegistry registry;

    public OperationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T record(
            String partner,
            String operation,
            Supplier<T> work) {

        // partner/operation PHẢI thuộc allowlist cố định.
        Timer.Sample sample = Timer.start(registry);
        String outcome = "failed_dependency";

        try {
            T result = work.get();
            outcome = "success";
            return result;

        } catch (PartnerBusinessException ex) {
            outcome = "business_rejected";
            throw ex;

        } catch (RuntimeException ex) {
            outcome = "failed_dependency";
            throw ex;

        } finally {
            sample.stop(
                Timer.builder("integration.operation.duration")
                    .description("Whole logical operation duration")
                    .tag("partner", partner)
                    .tag("operation", operation)
                    .tag("outcome", outcome)
                    .register(registry));

            Counter.builder("integration.operation.total")
                .tag("partner", partner)
                .tag("operation", operation)
                .tag("outcome", outcome)
                .register(registry)
                .increment();
        }
    }
}
```

`PartnerBusinessException` là loại exception do app định nghĩa. Đây là **mẫu synchronous happy/error**, chưa xử lý checked exceptions, `Error`, cancellation, typed timeout/unknown-outcome và caller disconnect đầy đủ. Production cần một classifier typed/closed enum được review, và xác định metrics có bao gồm domain validation/persistence hay không.

### 15.1. Cùng một Timer.Sample bao quanh toàn retry

Sai:

```java
return retry.executeSupplier(() ->
    metrics.record("catalog", "read_product", callHttp));
// -> record một 'operation' mỗi attempt nếu decorator ở trong retry.
```

Đúng hơn:

```java
return metrics.record("catalog", "read_product",
    () -> retry.executeSupplier(callHttp));
// -> record một logical operation; retry xảy ra bên trong.
```

`retry` và `callHttp` là các đối tượng/supplier ứng dụng. Kiểm decorator ordering thực tế khi dùng Spring AOP `@Retry`, Resilience4j aspects và annotations; **vị trí code/bean wrapper quyết định scope**. Một `@Timed` trên method được retry qua proxy có thể bị ghi mỗi attempt nếu advice order không như kỳ vọng; test metric count.

### 15.2. Đừng đếm operation success trước khi decode

Nếu `callHttp` chỉ trả `ClientHttpResponse`/`ClientResponse` thì `metrics.record` có thể stop khi mới nhận headers, trước khi body parse. Muốn SLO tới `ProductDto` usable, bọc **đúng method/gateway** trả value đã validate, không chỉ bọc `execution.execute`.

### 15.3. Counter và Timer không thay thế nhau

`Timer` đã có count và total time, nhưng Counter thêm outcome breakdown dễ truy vấn. Nếu cả hai đều đo operation, **không cộng `Timer.count + Counter.count`**; đó là hai phép đo cho cùng events. Chọn một source-of-truth cho SLO và đặt dashboard/rules theo nó.

## 16. RestClient + Resilience4j: một operation, tối đa ba attempts

Ví dụ một price GET có thể retry tạm thời; body trả DTO sau `retrieve`. Spring RestClient có default status handling cho 4xx/5xx, và exception classification phải được kiểm theo version.

```java
RetryConfig retryConfig = RetryConfig.custom()
    .maxAttempts(3) // 1 initial + max 2 retries.
    .waitDuration(Duration.ofMillis(200))
    .retryExceptions(
        HttpServerErrorException.class,
        ResourceAccessException.class)
    .build();

Retry catalogRetry =
    Retry.of("catalog.read_price", retryConfig);

Supplier<PriceDto> oneHttpAttempt =
    () -> priceRestClient.get()
        .uri("/v1/prices/{productId}", productId)
        .retrieve()
        .body(PriceDto.class);

Supplier<PriceDto> withRetry =
    Retry.decorateSupplier(
        catalogRetry, oneHttpAttempt);

PriceDto result = operationMetrics.record(
    "catalog",
    "read_price",
    withRetry);
```

`PriceDto`, `productId`, `priceRestClient`, `operationMetrics` là components ứng dụng. `ResourceAccessException` thường bọc I/O/timeout trong Spring blocking client; `HttpServerErrorException` biểu diễn 5xx. **Không retry mọi 5xx/IOException mù** trong production: có thể cần chọn status 502/503/504, `Retry-After`, deadline, partner quota, body replayability và idempotency. Đối với GET danh mục, thường hợp lệ hơn POST thanh toán.

### 16.1. Biểu đồ đo đếm kỳ vọng

Nếu server giả trả `503, 503, 200`:

| Phép đo | Giá trị kỳ vọng |
|---|---:|
| `integration.operation.total{outcome=success}` | +1 |
| `integration.operation.duration` sample count | +1 |
| `http.client.requests` nếu Spring observation ghi mỗi facade exchange | +3 |
| Retry attempts thực tế | 3 |
| Retry executions sau attempt đầu | 2 |
| `Retry` invocation hoàn thành thành công sau retry | +1 trong category tương ứng |
| Final business result | `PriceDto` hợp lệ |

Khi HTTP backend/proxy có thêm hidden retries, **HTTP wire request count có thể khác 3**. Test trên HTTP stub để xác nhận.

### 16.2. Resilience4j maxAttempts và exception mapping

`maxAttempts(3)` tính cả initial call; không viết dashboard rằng “3 retries” vì thực tế tối đa 2 retries. Mọi 5xx default exception đều được retry nếu bạn liệt kê toàn bộ `HttpServerErrorException`; còn 429 thuộc `HttpClientErrorException.TooManyRequests` và **không nằm** trong ví dụ này. Muốn retry 429 phải thêm classifier riêng và honor `Retry-After` theo business contract.

### 16.3. Tránh Retry nằm ở cả transport và service

Nếu Apache HttpClient tự retry `IOException` ở tầng request factory và Resilience4j cũng retry, ba supplier invocations có thể phát nhiều hơn ba wire requests. Audit transport retry strategy và control knobs, không chỉ annotation `@Retry`.

## 17. Resilience4j metrics và events khác số HTTP attempts

Resilience4j `Retry` cung cấp các category thống kê như:

- Successful calls without retry attempt.
- Successful calls after one or more retry attempts.
- Failed calls without retry attempt.
- Failed calls after all applicable retries.

Khi bật module `resilience4j-micrometer` và bind `TaggedRetryMetrics`, metric thường được export theo tên `resilience4j.retry.calls` với tag `name` và `kind`. Theo tài liệu Resilience4j hiện hành, các `kind` có thể dạng `successful.with.retry`, `successful.without.retry`, `failed.with.retry`, `failed.without.retry`; **các bản cũ/Prometheus conversion có cách đặt separator khác**. Kiểm actual metrics endpoint của phiên bản triển khai.

### 17.1. Metric category “successful with retry” không phải “2 extra requests”

Nếu một Retry call thử 3 lần rồi thành công, nó thuộc **một** successful-with-retry call category. Nhưng operation đó đã phát **hai extra attempts**. Vì vậy:
- Dùng Retry library metric để xem *kết quả retry invocations*.
- Dùng HTTP attempt metrics để xem traffic thực.
- Dùng operation metrics để xem final business SLO.

**Không cộng** `successful.with.retry` làm network attempts rồi báo downstream QPS.

### 17.2. Retry event onRetry là signal gì?

`retry.getEventPublisher().onRetry(event -> ...)` phản ánh policy đã quyết định một retry, nhưng không chứng minh HTTP attempt tiếp theo đã bắt đầu (caller có thể cancel/deadline trước đó). Đếm **executed** attempts ở điểm start thực, và để metric event riêng theo `retry_scheduled`.

Ví dụ:

```java
catalogRetry.getEventPublisher().onRetry(event -> {
    Counter.builder("integration.retry.scheduled.total")
        .tag("partner", "catalog")
        .tag("policy", "read_price")
        .register(meterRegistry)
        .increment();
});
```

`meterRegistry` có thể inject từ Boot. Không gắn `event.getLastThrowable().getMessage()` làm tag hoặc log raw error, vì có thể lộ URL/token. Nếu nhiều singleton Retry instances cùng đăng ký event publisher nhiều lần, bạn có thể double-count; khai báo metrics binders/listeners một lần theo lifecycle.

### 17.3. Bind library metrics một lần

```java
TaggedRetryMetrics.ofRetryRegistry(retryRegistry)
    .bindTo(meterRegistry);
```

Cấu hình này cần dependency Micrometer module tương ứng; nếu Spring Boot Actuator/Resilience4j starter đã auto-bind, không bind lặp. Theo dõi `resilience4j.retry.calls` như metric library, không sửa nhãn/ngữ nghĩa âm thầm để giả làm `integration.operation.total`.

## 18. WebClient: tạo một metric operation trên mỗi subscription

WebClient trả **cold publisher** trong trường hợp thông thường: nếu subscribe hai lần tới cùng một `Mono` chưa memoize, hai HTTP exchanges có thể phát. Đơn vị `logical operation` trong reactive cần gắn với **subscription/command được thực thi**, không chỉ với thời điểm gọi method Java để xây publisher.

Một ví dụ dùng `Mono.defer` để start timer tại subscription, **bên ngoài retry**:

```java
Mono<PriceDto> readPrice(String productId) {
    return Mono.defer(() -> {
        Timer.Sample sample = Timer.start(meterRegistry);
        AtomicReference<String> outcome =
            new AtomicReference<>("failed_dependency");

        Mono<PriceDto> source = priceWebClient.get()
            .uri("/v1/prices/{id}", productId)
            .retrieve()
            .bodyToMono(PriceDto.class)
            .switchIfEmpty(Mono.error(
                new IllegalStateException("Missing price body")));

        return source
            .retryWhen(
                Retry.backoff(2, Duration.ofMillis(150))
                    .filter(this::isRetryablePriceError))
            .doOnSuccess(value -> outcome.set("success"))
            .doOnError(error ->
                outcome.set(classifyFinalError(error)))
            .doFinally(signal -> {
                if (signal == SignalType.CANCEL) {
                    outcome.set("cancelled");
                }
                sample.stop(
                    Timer.builder("integration.operation.duration")
                        .tag("partner", "catalog")
                        .tag("operation", "read_price")
                        .tag("outcome", outcome.get())
                        .register(meterRegistry));

                Counter.builder("integration.operation.total")
                    .tag("partner", "catalog")
                    .tag("operation", "read_price")
                    .tag("outcome", outcome.get())
                    .register(meterRegistry)
                    .increment();
            });
    });
}
```

`isRetryablePriceError` và `classifyFinalError` là **application methods cần được định nghĩa**. Đặt classifier dựa trên typed errors; không retry tất cả `Throwable`. `Retry.backoff(2,...)` có tối đa **hai retries thêm**. Ở Reactor, `doFinally` quan sát `onComplete`, `onError` và `cancel`; nó không tự biết remote side effect đã commit.

### 18.1. Tại sao Timer.Sample phải ở trong Mono.defer?

Sai:

```java
Timer.Sample sample = Timer.start(meterRegistry);
return priceWebClient.get()
    .uri("/v1/prices/{id}", id)
    .retrieve().bodyToMono(PriceDto.class)
    .doFinally(signal -> sample.stop(timer));
```

Nếu caller giữ Mono 5 giây trước subscribe, timer sẽ đo cả thời gian **chưa có operation đang chạy**. Nếu hai subscribers subscribe cùng Mono, cả hai callbacks có thể stop **cùng một sample**. `Mono.defer` tạo state/sample riêng cho mỗi subscription, giữ mô hình đếm đúng.

### 18.2. Reactive error/empty/cancellation classification

- `bodyToMono` có thể complete empty nếu body không có value; ví dụ dùng `switchIfEmpty` để không coi “200 nhưng thiếu price body” là thành công.
- `doOnError` xảy ra sau `retryWhen` → nhìn **final error**, không đếm mỗi intermediate 503 như một operation failure.
- `doFinally(CANCEL)` không phải business failure mặc định; lưu `cancelled` riêng và quy định mẫu số SLO.
- Trong chain phức tạp, có race giữa cancel/completion/side effects ở các layers; hãy stress-test và không để hai instrumentation mechanisms cùng count một subscription.
- Với streaming `Flux` không hoàn tất trong nhiều giờ, “operation duration” cần định nghĩa riêng cho subscription lifetime, time-to-first-byte và bytes delivered.

### 18.3. Mono.cache và nhiều subscribers

`Mono.cache()` có thể chia sẻ một execution/replay result. Nếu bạn đo operation **phía trong** `cache`, hai subscribers có thể chỉ được ghi một operation, trong khi hai callers đã nhận response cached. Nếu đo bên ngoài cache, có thể đếm hai logical reads nhưng **một** HTTP attempt. Cả hai đúng theo định nghĩa khác nhau; chọn một owner, phân biệt `business read` và `origin fetch`. **Không** cache Mono trả user-specific data rồi chia sẻ across principals.

## 19. Dùng Observation để tạo business span, không dùng lại HTTP client span

Trong hệ thống đã có Micrometer Observation/Tracing, một operation-level Observation riêng là lựa chọn tốt hơn tự tạo một nested “HTTP client logical span” trùng nghĩa:

```java
public PriceDto lookupPrice(String productId) {
    Observation observation =
        Observation.createNotStarted(
                "integration.operation", observationRegistry)
            .lowCardinalityKeyValue("partner", "catalog")
            .lowCardinalityKeyValue("operation", "read_price")
            .start();

    try (Observation.Scope scope = observation.openScope()) {
        PriceDto result = retryingReadPrice(productId);
        observation.lowCardinalityKeyValue(
            "outcome", "success");
        return result;

    } catch (RuntimeException ex) {
        observation.error(ex);
        observation.lowCardinalityKeyValue(
            "outcome", "failed_dependency");
        throw ex;

    } finally {
        observation.stop();
    }
}
```

Đây là ví dụ **blocking**: `retryingReadPrice` là method do app định nghĩa, còn HTTP RestClient có instrumentation riêng. `ObservationRegistry` cần handlers metrics/tracing; `Observation.Scope` đóng khi rời try block. Đặt name/tag theo business operation, không cố phát nested HTTP CLIENT span mới **chỉ để biểu diễn lại cùng HTTP request**.

### 19.1. Không truyền scope ThreadLocal sai qua Reactive chain

Đoạn `try (Observation.Scope...) { return webClient...bodyToMono(...); }` **không** giữ scope đến lúc Mono được subscribe; scope đóng ngay khi method trả publisher. Với WebClient, dùng instrumentation/reactive context propagation hỗ trợ bởi Micrometer/Spring, hoặc đặt business Observation trong `Mono.defer` + reactive Observation pattern phù hợp version, không bọc synchronous try scope quanh construction.

### 19.2. Tránh đo hai lần nếu kết hợp Observation và Timer tự viết

Nếu ObservationHandler đã xuất metrics cho `integration.operation` và bạn đồng thời tạo manual `Timer.builder("integration.operation.duration")`, có thể tạo hai series/đếm trùng hoặc semantics lệch nhau. **Chọn một cơ chế làm nguồn truth** cho operation duration. Manual Timer example và Observation example ở hai mục là **hai lựa chọn thay thế**, không phải chỉ thị bật cả hai.

## 20. JDK HttpClient: chỉ có method call wrapper, không mặc định biết mọi wire send

`java.net.http.HttpClient` của Java 17 không có builder generic `requestInterceptor(...)` tương đương Spring. Muốn đo operation/attempt, dùng wrapper/gateway hoặc instrumentation agent phù hợp.

```java
HttpRequest req = HttpRequest.newBuilder(
        URI.create(
            "https://catalog.partner.example.invalid/v1/prices/p-42"))
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

long started = System.nanoTime();
HttpResponse<String> response;
try {
    response = http.send(
        req, HttpResponse.BodyHandlers.ofString());

    attemptMetrics.record(
        "catalog",
        response.statusCode(),
        System.nanoTime() - started);

} catch (IOException | InterruptedException ex) {
    attemptMetrics.recordFailure(
        "catalog",
        ex.getClass().getSimpleName(),
        System.nanoTime() - started);
    throw ex;
}
```

`attemptMetrics` là helper cần cài, chỉ nhận bounded tags. Đây là **một invocation của `http.send`**, không chắc là một physical wire request nếu backend tự làm redirect/auth resend hoặc proxy retry. `BodyHandlers.ofString` đợi body thành String nên timer này đo tới body consumption; với `BodyHandlers.ofInputStream`, thời điểm `send` return có thể **trước khi caller đọc hết stream**. Không gộp hai loại BodyHandler vào cùng “end-to-end body latency” nếu semantics khác.

### 20.1. sendAsync và thời điểm hoàn thành

```java
long started = System.nanoTime();

CompletableFuture<HttpResponse<String>> future =
    http.sendAsync(
        req, HttpResponse.BodyHandlers.ofString());

return future.whenComplete((response, error) -> {
    long elapsed = System.nanoTime() - started;
    if (error != null) {
        attemptMetrics.recordFailure(
            "catalog", "async_http_failure", elapsed);
    } else {
        attemptMetrics.record(
            "catalog", response.statusCode(), elapsed);
    }
});
```

Code minh họa helper method trả CompletableFuture; cần integrate vào class/service thực. `whenComplete` không tự chặn exception hoặc biến operation thành success; body deserialize sang domain object có thể xảy ra **sau** `HttpResponse<String>` future và cần đo ở operation scope khác. `CompletionException` wrapper cần unwrap/normalize cho classifier; không đưa raw message có URL/token vào tag.

### 20.2. Kiểm thêm request resend/redirect của JDK

Khi cần attempt metrics thật, cân nhắc `followRedirects(HttpClient.Redirect.NEVER)` và auth policy rõ để giảm hidden sends; tuy nhiên transport có thể vẫn có implementation-specific retry behaviors. HTTP stub/proxy logs là bằng chứng số wire requests, còn JDK gateway wrapper là bằng chứng số invocations của app. Không giả định `HttpClient.send` gọi đúng một TCP connect.

## 21. Apache HttpClient 5 và OkHttp: các hook nhìn tầng khác nhau

### 21.1. Apache HC5

Apache HttpClient 5 classic có protocol `HttpRequestInterceptor`/`HttpResponseInterceptor` và execution chain `ExecChainHandler`. Những hook này nhìn ở những điểm khác nhau so với Spring `ClientHttpRequestInterceptor` khi RestClient sử dụng Apache request factory. Internal retry/redirect execution strategy có thể quyết định một protocol interceptor được gọi bao nhiêu lần.

**Khi đo:** phân biệt
- Gateway/RestClient call.
- Apache request execution/redirect/retry.
- Socket/connection events.

Không cộng số events từ cả ba tầng lại như ba requests khác nhau.

Nếu dùng Resilience4j retry ở gateway, kiểm `HttpClients.custom().disableAutomaticRetries()` (khi policy muốn tắt auto retry) và redirect policy để tránh amplification ẩn. Việc tắt auto retry không thay thế idempotency hoặc network timeout handling.

### 21.2. OkHttp application vs network interceptors

`OkHttpClient.Builder.addInterceptor(...)` thường đại diện một logical OkHttp Call. `addNetworkInterceptor(...)` chạy cho **network exchanges**, có thể nhiều lần khi redirect/cache validation, và **không** chạy khi response được phục vụ hoàn toàn từ cache.

```java
AtomicLong applicationCalls = new AtomicLong();
AtomicLong networkExchanges = new AtomicLong();

Interceptor appCount = chain -> {
    applicationCalls.incrementAndGet();
    return chain.proceed(chain.request());
};

Interceptor networkCount = chain -> {
    networkExchanges.incrementAndGet();
    return chain.proceed(chain.request());
};

OkHttpClient client = new OkHttpClient.Builder()
    .addInterceptor(appCount)
    .addNetworkInterceptor(networkCount)
    .followRedirects(false)
    .build();
```

Trong ví dụ này counters tổng hợp là **test/diagnostic hooks**, không chia theo tenant/URL. Nếu có concurrency thì `AtomicLong` giúp tăng đếm an toàn, nhưng **không** thay per-identity credential isolation. Không đọc response body trong interceptors chỉ để đếm. Application interceptor đo call scope; network interceptor đo calls tới network stack; server/proxy logs vẫn cần nếu yêu cầu origin requests thực.

### 21.3. OkHttp EventListener cho phases

`okhttp3.EventListener` có callbacks như DNS start/end, connect start/end, secure-connect TLS, request headers/body, response headers/body và call failure/end tùy version. Dùng nó khi cần phân tích **pool acquire, DNS, TLS, request write, response read**; không dùng generic application interceptor ước lượng mọi phase từ một timestamp.

### 21.4. Cache làm network/exchange lệch số

Với OkHttp `Cache` bật:
- Một application call được trả từ fresh disk cache có thể có **0 network interceptor invocations**.
- Conditional revalidation có thể có một network exchange `304`, application nhận **stored 200 body** sau HTTP cache merge.
- Nếu application có thêm `@Cacheable` ở tầng DTO, HTTP client có thể **không được gọi** dù business method vẫn được gọi.

Theo dõi `cache_hit`/`miss` và định nghĩa rõ từng counter.

## 22. Bảng năng lực instrumentation theo client

| HTTP client | Có Observation tự động khi cấu hình Spring? | Hook ngoài để phân biệt network attempts | Caveat |
|---|---|---|---|
| Spring RestClient | Có `http.client.requests` qua ObservationRegistry | Underlying HTTP backend/proxy instrumentation | Một RestClient exchange không chắc bằng one wire send |
| Spring RestTemplate | Có khi registry được cấu hình | Request factory/backend | Không tự ghi business SLO |
| Spring WebClient | Có `http.client.requests` theo subscription/exchange | Reactor Netty / connector metrics/tracing | Reactive cancel/body lifecycle |
| JDK HttpClient | Không tự thuộc Spring Observation nếu dùng raw JDK | Gateway wrapper, JDK/agent transport hooks | `sendAsync` và BodyHandler completion semantics |
| Apache HttpClient 5 | Tùy instrumentation/library integration | Protocol/exec chain + transport diagnostics | Hidden retries/redirects |
| OkHttp | Tùy instrumentation/agent | Application vs network interceptors, EventListener | Cache hit/redirect làm số khác |
| Spring Cloud OpenFeign | Tùy config Micrometer Capability/Feign | Feign client/underlying transport | Retryer/defaults khác theo environment |
| Service mesh/egress proxy | Không phải Spring application metrics | Envoy/gateway metrics/logs | Origin retries có thể bị app che |
| CDN/shared HTTP cache | Không phải application operation | CDN hit/miss/origin metrics | Origin load khác edge requests |

“Có” nghĩa framework có **khả năng khi cấu hình**, không bảo đảm registry đã được attach, handlers/exporter hoạt động, trace được sampled hoặc metric đã có trong monitoring. Test /actuator/metrics hoặc test MeterRegistry thực tế.

## 23. Metrics cardinality, sampling và bảo mật

### 23.1. Những tags an toàn hơn

| Tag | Ví dụ | Quy tắc |
|---|---|---|
| `partner` | `catalog`, `billing` | Allowlist |
| `operation` | `read_price`, `create_order` | Allowlist |
| `http.method` | `GET`, `POST` | Closed set |
| `route` | `/v1/prices/{id}` | URI template, không raw URL |
| `status_class` | `2xx`, `4xx`, `5xx`, `none` | Bounded |
| `outcome` | `success`, `failed_dependency` | Enum |
| `retry_policy` | `catalog_read` | Fixed names |
| `attempt_bucket` | `initial`, `retry_1`, `retry_2plus` | Bounded |
| `error_type` | `timeout`, `connect`, `rate_limited` | Normalize |
| `transport` | `jdk`, `reactor_netty` | Low cardinality |

Không đưa raw `productId`, `orderId`, `userId`, `tenantId`, `traceId`, `Idempotency-Key`, bearer token, cookie SID, full URL query hoặc exception message vào **metrics labels**. Một triệu order IDs × 20 labels có thể tạo hàng triệu time series, tăng chi phí và làm lộ PII.

### 23.2. Traces và logs có chính sách dữ liệu khác metrics

Tracing thường có high-cardinality span attributes (ví dụ correlation IDs), nhưng **không có nghĩa được phép đưa secrets/PII** vào attributes hay span events. Thực hiện redaction/sampling/retention/access controls ở cả application instrumentation và collector. Không log `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization` hoặc signed `url.full`.

### 23.3. Sampling làm trace count không đại diện toàn traffic

Head sampling 10% có thể giữ khoảng 1/10 traces, nhưng phân bố lỗi không chắc đều, còn tail sampling có thể ưu tiên error traces. **Không** chia số spans retained để tính chính xác retry rate/SLO. Dùng unsampled/appropriate aggregation **metrics**, còn trace là mẫu điều tra. Nếu metrics được tạo từ sampled traces (spanmetrics), ghi rõ sampling effects.

### 23.4. W3C traceparent không là credential

`traceparent` liên kết requests trong distributed trace; không thay `Authorization` hoặc `Idempotency-Key`. Tránh ghi đè parent trace trên mỗi retry; tiếp tục cùng causal operation context, tạo HTTP client span riêng theo attempt khi instrumentation hỗ trợ. Tracing baggage có thể được gửi liên dịch vụ — không cho PII/raw user identifiers vào baggage chỉ để lọc traces.

## 24. Connection reuse, DNS/TLS và timeouts làm latency metric khác nhau

Một attempt có thể mất thời gian ở:
1. Chờ Bulkhead/RateLimiter.
2. Chờ HTTP connection pool acquire.
3. DNS lookup.
4. TCP connect.
5. TLS handshake.
6. Gửi request headers/body.
7. Chờ response headers.
8. Đọc/deserialize response body.
9. Validate business DTO.
10. DB commit/finalization.

### 24.1. Một timer HTTP không nói được bottleneck

`http.client.requests` p95 2s có thể do 1,9s chờ pool acquire, hoặc do body streaming 1,9s. Muốn tìm nguyên nhân, cần transport phase metrics/traces như Reactor Netty connection provider pending/active/acquire, OkHttp EventListener, Apache pool metrics, plus operation-level queueing metrics.

### 24.2. HTTP/2 streams và sockets không đồng nhất

Một HTTP/2 connection có thể mang nhiều concurrent streams; pool `maxConnections=10` không có nghĩa tối đa 10 concurrent requests. Attempt count đo requests/streams, connection count đo sockets, và bulkhead đo logical operations. Không dùng connection count làm proxy tuyệt đối cho tải hoặc retries.

### 24.3. Timeout không bảo đảm không còn side effect

Khi deadline hết hoặc caller cancel, HTTP request có thể đã được server xử lý. Operation outcome cần `timed_out` hoặc `unknown_outcome` tùy business semantics; transport attempt có thể `cancelled`/I/O error. Không vì cancellation mà đổi operation thành success hoặc tự động retry POST nguy hiểm.

## 25. Tổng deadline, backoff và retry-limiter: đo đúng “đang chờ”

Khi operation có 2s deadline, một attempt 1,5s và Retry-After 5s, retry tiếp là vô ích nếu không có override contract. Timer operation cần bao gồm:
- Thời gian chờ permit/bulkhead.
- HTTP attempts.
- Backoff.
- Response parsing/validation.
- Fallback/reconciliation nếu nằm trong cùng business contract.

Đặt per-phase timeouts và **overall deadline**. Không chỉ dùng `responseTimeout(5s)` cho từng attempt rồi mặc nhiên SLO 2s vẫn được giữ.

### 25.1. Bulkhead queue cũng có thể gây lỗi trước HTTP

Một operation có thể bị từ chối bởi Bulkhead khi **0 HTTP attempts** được phát. Trên dashboard:
- `integration.operation.total{outcome=blocked_policy}` +1.
- `integration.http.attempts.total` +0.
- `bulkhead.calls{kind=rejected}` theo library (nếu được bật).

Đừng ghi một `HTTP 503` giả để làm số liệu “đẹp” nếu không có HTTP response từ network.

### 25.2. Cancel trong backoff

Retry đã được schedule, operation đang sleep. Nếu user disconnect/cancel:
- Operation final outcome `cancelled`.
- Đã thực thi một attempt, có thể không có attempt thứ hai.
- Retry-scheduled có thể +1, retry-executed không tăng thêm.
- Timer end-to-end stop.
- Bulkhead permits và reactive subscriptions release đúng.
- Không log lần retry thứ hai như “sent” nếu chưa có wire exchange.

## 26. Định nghĩa SLO theo kết quả nghiệp vụ, không theo HTTP status

`createOrder` có thể gọi đối tác ba lần, nhận `202 Accepted` và chờ kết quả bất đồng bộ. Một SLO nghiệp vụ phải xác định rõ đơn vị và thời điểm hoàn tất:

| Quyết định | Câu hỏi cần trả lời |
|---|---|
| Start boundary | Khi nhận command, qua authorization hay sau queue? |
| End boundary | Nhận tracking ID, remote commit, local ledger commit hay toàn workflow? |
| Result categories | `success`, `business_rejected`, `not_found`, `failed_dependency`, `timed_out`, `cancelled`, `unknown_outcome` |
| Eligible denominator | Có tính user cancellation, validation rejects và synthetic health calls không? |
| Fallback policy | Stale public catalog response có được tính thành công không? |
| Time window | Operations được bắt đầu hay hoàn tất trong khoảng đo? |
| Sampling | SLO có độc lập với trace sampling không? |
| Error budget | Một final failed operation trừ budget một lần hay theo số HTTP attempts? |

Một `404` có thể là kết quả bình thường của tra cứu sản phẩm không tồn tại; một `202` có thể chỉ là bước nhận lệnh, chưa có kết quả của giao dịch dài. Không chuẩn hóa mọi API bằng `2xx=success`. Nếu operation trả fallback có giới hạn, dùng `success_with_fallback` và đo riêng upstream degradation. **Nguồn truth cho SLO phải ở operation boundary**, không phải số error spans hoặc HTTP attempts.

## 27. Bản đồ instrumentation: đếm ở đâu, hiểu đúng tầng đó

```mermaid
flowchart TB
    C["Caller / business command"] --> O["Operation instrumentation"]
    O --> A["Authorization + domain policy"]
    A --> R["Retry policy / backoff"]
    R --> H["HTTP facade / Spring observation"]
    H --> T["HTTP transport"]
    T --> P["Proxy / service mesh / CDN"]
    P --> U["Origin"]
    O -. "final outcome + duration" .-> M1["integration.operation"]
    R -. "retry scheduled/exhausted" .-> M2["retry policy metrics"]
    H -. "client exchange observations" .-> M3["http.client.requests"]
    T -. "wire sends + DNS/TLS" .-> M4["transport metrics"]
    P -. "origin request counts" .-> M5["proxy/provider metrics"]
```

Các số đo là **những projections khác nhau** của một flow, không phải events rời để cộng lại.

### 27.1. Counter đặt trong retry lambda có thể đếm sai

```java
Retry retry = retryRegistry.retry("partnerPrice");

// SAI: mỗi supplier invocation là một attempt,
// không phải một logical operation mới.
Supplier<PriceDto> wrong = Retry.decorateSupplier(
    retry, () -> {
        operationCounter.increment();
        return fetchPriceOnce();
    });
```

Đúng:

```java
Supplier<PriceDto> attempted = () -> {
    attemptInvocationCounter.increment();
    return fetchPriceOnce();
};

Supplier<PriceDto> withRetry =
    Retry.decorateSupplier(retry, attempted);

return operationMetrics.record(
    "catalog", "read_price", withRetry);
```

`retryRegistry`, `attemptInvocationCounter`, `fetchPriceOnce` và `operationMetrics` là components ứng dụng. Counter trong supplier đếm **supplier invocations**, không tự bằng wire sends nếu HTTP backend có redirect, auth challenge hoặc automatic retry.

### 27.2. Reactive publisher chưa subscribe chưa gửi HTTP

```java
attempts.incrementAndGet(); // SAI: đếm khi mới dựng Mono.
Mono<PriceDto> pending = webClient.get()
    .uri("/v1/prices/p-42")
    .retrieve()
    .bodyToMono(PriceDto.class);
return pending;
```

Có thể caller không subscribe, nhưng counter đã tăng. Đặt ở `Mono.defer`/điểm subscribe đúng, hoặc instrument connector nếu cần số **wire sends thực**.

## 28. Retry amplification, concurrency và tải gây ra

Nếu mỗi giây có 1.000 operations và trung bình 1,4 attempts/operation, hệ thống sinh khoảng 1.400 attempt invocations/s. Khi đối tác chỉ chịu 1.100 requests/s, 429 có thể tăng rồi kích thêm retries:

```text
partner latency/5xx tăng
  → clients retry
  → attempt QPS vượt capacity
  → pool acquire/queue chậm và 429 tăng
  → latency + retry tiếp tục tăng
```

Cần max attempts/deadline, exponential backoff+jitter, tôn trọng Retry-After, rate limiter tính theo attempts, bulkhead theo concurrency, circuit breaker, và retry budget tổng theo partner. Không để service, HTTP transport và proxy cùng auto-retry vô hạn.

### 28.1. Little’s Law cần đơn vị nhất quán

\[
L = \lambda \cdot W
\]

Trong trạng thái gần ổn định, `L` là in-flight average, `λ` throughput và `W` duration tương ứng. `operation throughput × operation duration` phản ánh operations in-flight; `attempt throughput × attempt duration` phản ánh attempts in-flight. Không lấy attempt QPS nhân operation duration rồi coi đó là network concurrency.

### 28.2. Final success có thể tốt trong khi p99 xấu

Retry có thể giữ operation success trên 99% nhưng p99 latency vượt deadline của caller. `200 sau 8 giây` không giúp nếu user timeout lúc 2 giây. Theo dõi **operation success + p95/p99 + retry amplification + timeout/cancel rate**.

## 29. Một operation có thể có nhiều dependencies

`checkout` gọi Inventory, Pricing và Shipping, trong đó Pricing retry:

```mermaid
flowchart TD
    B["checkout operation"] --> I["inventory reserve"]
    B --> P["pricing lookup"]
    B --> S["shipping create"]
    I --> I1["HTTP inventory #1"]
    P --> P1["HTTP pricing #1 503"]
    P --> P2["HTTP pricing #2 200"]
    S --> S1["HTTP shipping #1"]
    S --> S2["HTTP shipping retry (idempotent-only)"]
```

Có thể có **một checkout**, **ba logical dependency calls**, **năm HTTP attempts**. Gắn các tag bounded `business.operation=checkout`, `dependency.operation=price_lookup`/`inventory_reserve`/`shipping_create`, `partner=...`; đừng biến mỗi HTTP attempt thành một checkout mới.

### 29.1. Parallel latency là critical path

Inventory mất 300ms, Pricing kể cả retry 850ms, Shipping bắt đầu sau cả hai và mất 400ms. End-to-end khoảng `max(300,850)+400=1250ms` cộng overhead, **không phải** `300+850+400=1550ms`. Spans song song có thể overlap; không cộng durations của chúng để suy operation latency.

### 29.2. Hedging khác retry tuần tự

Hedging phát hai attempts đồng thời tới replicas rồi dùng kết quả nhanh hơn. Một operation có thể thành công và cancel losing attempt; losing cancellation không mặc nhiên là dependency outage. Với side effects, hedging cần idempotency/coordination đặc biệt hoặc không dùng.

## 30. HTTP cache, redirect và proxy làm các counters lệch nhau

| Kịch bản | Business ops | Facade calls | Wire sends từ client | Origin requests |
|---|---:|---:|---|---|
| GET bình thường | 1 | 1 | Thường 1 | Thường 1 |
| App cache hit trước HTTP | 1 | 0 | 0 | 0 |
| HTTP client fresh cache hit | 1 | 1 | 0 | 0 |
| Gateway retry 503→200 | 1 | 2 | Ít nhất 2 khi mỗi invocation gửi | Tùy proxy |
| Auto redirect 302→200 | 1 | Có thể 1 | Có thể 2 | Tùy proxy |
| CDN cached response | 1 | 1 | 1 tới CDN | 0 |
| Egress proxy resend | 1 | 1 | 1 tới proxy | Có thể nhiều hơn 1 |
| CircuitBreaker OPEN | 1 | 0 | 0 | 0 |

Đây là **mô hình**, không là cam kết mọi implementation. Muốn đo origin QPS phải lấy logs/metrics ở origin/proxy, không chỉ client observation. Một conditional `If-None-Match` có thể tạo `304` trên wire nhưng application nhận cached body `200`. Đo cache hit/revalidation riêng.

### 30.1. Không rò credential qua redirect/retry

Một redirect hoặc retry đổi URI có thể đưa token sang origin khác. Kiểm HTTPS, approved host/port/path, TLS hostname verification và egress restrictions. Redact `Authorization`, `Cookie` và signed URL query khỏi metrics/tracing/logging.

## 31. PromQL: tỷ lệ đúng tử số, mẫu số

Giả sử exporter xuất những **counter mẫu** sau; tên sau exporter phải được kiểm thực tế do Micrometer/Prometheus có quy tắc chuyển suffix:

```text
integration_operation_completed_total{partner="catalog",outcome="success"} 900
integration_operation_completed_total{partner="catalog",outcome="failed_dependency"} 100
integration_http_attempts_total{partner="catalog",status_class="2xx"} 900
integration_http_attempts_total{partner="catalog",status_class="5xx"} 500
integration_retry_executed_total{partner="catalog"} 400
```

### 31.1. Business operation success ratio

```promql
sum(rate(integration_operation_completed_total{
  partner="catalog",outcome="success"}[5m]))
/
sum(rate(integration_operation_completed_total{
  partner="catalog"}[5m]))
```

Nếu `cancelled`/`business_rejected` không nằm trong SLO theo policy, filter chúng nhất quán. Đề phòng mẫu số bằng 0 khi lưu lượng thấp.

### 31.2. Attempt amplification quan sát trong một cửa sổ

```promql
sum(rate(integration_http_attempts_total{
  partner="catalog"}[5m]))
/
sum(rate(integration_operation_completed_total{
  partner="catalog"}[5m]))
```

Đây là attempt/completed operation intensity của cửa sổ, không chắc là cohort average: operations bắt đầu trước cửa sổ/hoàn tất sau, cache hits 0 attempts, multi-dependency calls. Muốn số chính xác per operation, ghi `attempts_used` trong histogram một lần khi operation hoàn thành; không đưa raw operationId làm label.

### 31.3. HTTP attempt 5xx ratio

```promql
sum(rate(integration_http_attempts_total{
  partner="catalog",status_class="5xx"}[5m]))
/
sum(rate(integration_http_attempts_total{
  partner="catalog"}[5m]))
```

Đây không phải customer failure ratio. Network exception không có HTTP response cần `status_class="none"` và `error_type` bounded; không biến connect timeout thành HTTP 504 giả.

### 31.4. p95 business duration

Nếu exporter có histogram `integration_operation_duration_seconds_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (le, operation) (
    rate(integration_operation_duration_seconds_bucket{
      partner="catalog"}[5m])
  )
)
```

Phải cấu hình histogram buckets, đơn vị giây, scrape/window và min traffic. p95 operation khác p95 attempts và percentiles không cộng/trừ được.

### 31.5. Cảnh báo phải có ba hướng

- **Business:** operation failure ratio, operation p95/p99, timeout/cancel.
- **Dependency:** attempt 429/503, retry exhaustion, error types.
- **Capacity:** attempts/operation, pool acquire wait, bulkhead queue, rate limiter denial.

Ngưỡng phải dựa SLO/traffic/partner quota, không áp chung `attempts/operation > 1.5` cho workflow cố ý gọi nhiều dependencies.

## 32. Metrics theo thời điểm start/completion và process crash

Một operation bắt đầu 12:59:59, retry ba lần, hoàn thành lúc 13:00:03:
- `operation.started` tăng trước 13:00.
- `operation.completed` tăng sau 13:00.
- HTTP attempts có thể xuất hiện ở hai phía cửa sổ.
- `operation.inflight` tăng lúc bắt đầu, giảm lúc kết thúc.
- `retry_scheduled` có thể tăng nhưng `retry_executed` không tăng nếu caller cancel trong backoff.

Không yêu cầu trong **mọi cửa sổ 5 phút** số started bằng completed, hoặc attempts − completed bằng retries; chỉ dùng quan hệ đó sau khi kiểm cohort/inflight và tất cả layer assumptions.

### 32.1. Telemetry không phải durable ledger

Hard process kill có thể làm `operation.started` được ghi nhưng `finally`/`doFinally` không chạy, `operation.completed` bị mất. Metrics export có thể bị flush trễ hoặc mất khi pod chết. Với tác vụ dài, use database job status/checkpoint/outbox và reconciliation để biết durable outcome, không lấy trace span cuối cùng làm transaction log.

### 32.2. Per-operation IDs dùng cho logs/traces, không làm metric labels

Một operation ID giúp stitch attempts trong structured logs hoặc audit, nhưng không gắn raw UUID/order/customer ID vào Prometheus tags. Trace IDs có thể sampled out; durable idempotency ledger nếu cần accounting/exactly-once side effects.

## 33. MockWebServer: một operation, hai HTTP attempts

Test JUnit dưới đây minh họa 503→200 với một caller và một retry. Mã dùng vòng retry trực tiếp **chỉ để minh họa cách assert số đếm**; integration test production phải dùng chính Resilience4j/Reactor policy đã cấu hình.

```java
@Test
void oneOperationCanProduceTwoHttpRequests()
        throws Exception {

    try (MockWebServer server = new MockWebServer()) {
        server.enqueue(new MockResponse()
            .setResponseCode(503)
            .setHeader("Retry-After", "0")
            .setBody("temporarily unavailable"));
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "text/plain")
            .setBody("129000"));
        server.start();

        RestClient client = RestClient.builder()
            .baseUrl(server.url("/").toString())
            .build();

        AtomicInteger operationCompleted = new AtomicInteger();
        AtomicInteger attemptInvocations = new AtomicInteger();
        AtomicInteger retriesExecuted = new AtomicInteger();

        String result = null;

        for (int attempt = 1; attempt <= 2; attempt++) {
            if (attempt > 1) {
                retriesExecuted.incrementAndGet();
            }

            attemptInvocations.incrementAndGet();

            try {
                result = client.get()
                    .uri("/v1/prices/p-42")
                    .retrieve()
                    .body(String.class);
                break;

            } catch (HttpServerErrorException ex) {
                if (attempt == 2 ||
                        ex.getStatusCode().value() != 503) {
                    throw ex;
                }
            }
        }

        operationCompleted.incrementAndGet();

        assertEquals("129000", result);
        assertEquals(1, operationCompleted.get());
        assertEquals(2, attemptInvocations.get());
        assertEquals(1, retriesExecuted.get());
        assertEquals(2, server.getRequestCount());

        RecordedRequest first =
            server.takeRequest(5, TimeUnit.SECONDS);
        RecordedRequest second =
            server.takeRequest(5, TimeUnit.SECONDS);
        assertNotNull(first);
        assertNotNull(second);
        assertEquals("/v1/prices/p-42", first.getPath());
        assertEquals("/v1/prices/p-42", second.getPath());
    }
}
```

Cần JUnit 5, Spring Framework RestClient và MockWebServer đúng version; MockWebServer 4.x/5.x có artifact/package khác nhau. Không dùng test này chứng minh Resilience4j production đã honor Retry-After, jitter hoặc deadline. Nếu HTTP request chạy qua proxy, local stub count là bằng chứng chỉ cho đường kết nối test đó.

### 33.1. Kịch bản 503→503 hết quota

Cấu hình maxAttempts=2:
- `operation_completed{outcome=failed_dependency}` +1.
- Attempt invocations = 2.
- Retries executed = 1.
- HTTP stub nhận 2 requests, không có request thứ ba.
- Operation timer count = 1.
- Nếu caller thấy exception, nó là final failure đúng typed mapping.

### 33.2. Kiểm nesting retry thật

Thay test loop bằng `Retry.decorateSupplier`/`@Retry` production path; inject RestClient trỏ stub và kiểm counts. Khi test tự viết một vòng retry khác production, nó không bắt được lỗi retry chồng tầng Spring AOP, Apache transport, Feign Retryer hay proxy.

### 33.3. Test idempotency key không đổi khi POST được phép retry

Nếu partner thực sự hỗ trợ idempotency và bạn bật retry cho POST, đặt cùng `Idempotency-Key` ở mọi attempts, cùng canonical payload bytes, và assert server stub thấy đúng một logical operation ID. Nếu partner không hỗ trợ dedup, không kiểm “POST retry thành công” như tính năng mong muốn; cần reconciliation/unknown-outcome workflow.

## 34. Micrometer Observation test: registry phải có handler và tag series

`ObservationRegistry.create()` không tự sinh timer nếu không có ObservationHandler ghi metrics. Trong test, có thể nối Micrometer observation tới `SimpleMeterRegistry`:

```java
SimpleMeterRegistry meters =
    new SimpleMeterRegistry();

ObservationRegistry observations =
    ObservationRegistry.create();

observations.observationConfig()
    .observationHandler(
        new DefaultMeterObservationHandler(meters));

RestClient client = RestClient.builder()
    .baseUrl(server.url("/").toString())
    .observationRegistry(observations)
    .build();
```

`server` là HTTP stub fixture, `DefaultMeterObservationHandler` thuộc `io.micrometer.core.instrument.observation` theo Micrometer version. Gọi hai exchanges đã set response 503 và 200, rồi đếm **tất cả series** của metric:

```java
long observedExchanges = meters
    .find("http.client.requests")
    .timers()
    .stream()
    .mapToLong(Timer::count)
    .sum();

assertEquals(2L, observedExchanges);
```

**Tại sao không dùng `meters.find("http.client.requests").timer().count()`?** Vì `status`/`outcome` khác nhau có thể tạo **hai time series**. `find().timer()` chỉ trả một Timer phù hợp bất kỳ, dễ cho số 1 rồi test báo fail sai. Khi kiểm một status cụ thể, dùng `.tag("status","503")` với metric convention đúng version.

### 34.1. Kết hợp operation metric mà không double count

Nếu `OperationMetrics.record` bao quanh retry:
- Tổng counter `integration.operation.total` = 1.
- Tổng HTTP client observation timer counts = 2.
- HTTP status tagged series có `503` và `200`.
- Operation outcome tagged series chỉ `success`.

Nếu Spring Boot đã auto-configure Observation handlers, đừng đăng ký một `DefaultMeterObservationHandler` thứ hai trong production; metrics có thể bị double-count. Test riêng với registry private/isolated để tránh chồng auto-configuration.

### 34.2. HTTP exchange count không đồng nghĩa origin QPS

Hai Spring observations không chắc bằng hai origin requests nếu connector tự resend hoặc CDN/proxy caching. Nếu cần evidence, dùng local HTTP stub count, proxy logs hoặc transport instrumentation.

## 35. Reactor StepVerifier: kiểm retry subscriptions và cancellation

Một fake `ExchangeFunction` có thể phát response 503 ở exchange đầu rồi 200 ở exchange thứ hai. Mã sau không dùng network, nên chỉ kiểm **client exchange subscriptions**, không phải wire requests.

```java
@Test
void reactorRetryHasTwoExchangesOneFinalResult() {

    AtomicInteger exchanges = new AtomicInteger();

    ExchangeFunction fake = request ->
        Mono.defer(() -> {
            int n = exchanges.incrementAndGet();

            if (n == 1) {
                return Mono.just(
                    ClientResponse.create(
                            HttpStatus.SERVICE_UNAVAILABLE)
                        .body("temporarily unavailable")
                        .build());
            }

            return Mono.just(
                ClientResponse.create(HttpStatus.OK)
                    .header(
                        HttpHeaders.CONTENT_TYPE,
                        MediaType.TEXT_PLAIN_VALUE)
                    .body("129000")
                    .build());
        });

    WebClient client = WebClient.builder()
        .exchangeFunction(fake)
        .build();

    Mono<String> read = client.get()
        .uri("https://catalog.partner.example.invalid/v1/prices/p-42")
        .retrieve()
        .bodyToMono(String.class)
        .retryWhen(
            Retry.backoff(1, Duration.ofMillis(100)));

    StepVerifier.withVirtualTime(() -> read)
        .thenAwait(Duration.ofSeconds(2))
        .expectNext("129000")
        .verifyComplete();

    assertEquals(2, exchanges.get());
}
```

`Retry` ở đây là `reactor.util.retry.Retry`, không phải `io.github.resilience4j.retry.Retry`; trong ví dụ dùng cả hai libraries, imports/qualified names phải rõ. Nếu test framework đã khởi tạo schedulers trước khi `withVirtualTime` thay scheduler, cần dựng `Mono`/`Retry` bên trong supplier của `withVirtualTime` hoặc dùng scheduler injection để test deterministic. Test trên fake ExchangeFunction không chứng minh Netty pool cleanup hay body streaming.

### 35.1. Đặt doFinally sau retryWhen để đếm final một lần

```java
AtomicInteger finalOps = new AtomicInteger();

Mono<String> oneOperation = read
    .doFinally(signal -> finalOps.incrementAndGet());
```

Với 503→200, finalOps=1; với 503→503 rồi hết retries, finalOps=1; với cancel trong backoff, finalOps=1 theo lifecycle. Nếu đặt `doFinally` **trước `retryWhen`**, nó chạy theo từng source subscription/attempt và có thể đếm 2 lần.

### 35.2. Cancel trong backoff

Tạo first exchange trả 503, `Retry.backoff(1, Duration.ofSeconds(5))`, subscriber cancel sau 2s virtual. Assert:
- Một operation cancel.
- Chỉ một fake exchange đã thực hiện.
- Một retry **có thể đã schedule**, nhưng không có attempt thứ hai.
- Không còn timer/inflight gauge bị treo sau cancellation.

Cần phân biệt cancellation của subscriber với remote side effect đã gửi; cancel không chứng minh server không xử lý request.

## 36. Trace tests: một INTERNAL span và nhiều HTTP client attempts

Một in-memory tracing exporter có thể xác minh một operation `lookupPrice` có các spans:

```text
INTERNAL partner.catalog.lookup_price
  CLIENT GET /v1/prices/{id} 503
  CLIENT GET /v1/prices/{id} 200
```

Test assertions phù hợp **instrumentation có per-attempt spans**:

1. Có **một** business INTERNAL span với operation name bounded.
2. Có hai HTTP CLIENT attempt spans, status 503/200.
3. Cùng trace/causal parent khi có operation context.
4. Attempt thứ hai có `http.request.resend_count=1` **nếu** instrumentation hỗ trợ.
5. Không phát thêm một duplicate HTTP CLIENT enclosing span khi đã có per-send spans.
6. Không có bearer/cookie/raw signed URL/body/PII trong span attributes/events.
7. Business final outcome success đúng một lần.
8. Tracing bị sampled out không làm mất metric SLO ở pipeline metrics riêng.

Nếu backend **không expose** per-wire attempt hooks và chỉ có high-level HTTP client span, số HTTP spans có thể là 1 dù server stub thấy 2 wire sends. Đó là **giới hạn của instrumentation**, không tự kết luận retry thiếu. Kiểm instrumentation docs và làm test server-side/transport count.

### 36.1. Background jobs cần operation span root nếu muốn nối retries

Với scheduled jobs không có incoming server span, tạo một INTERNAL root span cho logical operation có thể giúp retries cùng trace. Không ép dùng giả HTTP SERVER span. Cần Context Propagation qua Reactor/CompletableFuture/executors; `ThreadLocal` scope của blocking method không tự bao reactive subscription được tạo sau.

## 37. Tám sự cố thực tế do nhìn sai đơn vị đo

### 37.1. HTTP 503 tăng cao nhưng khách hàng vẫn thành công

**Hiện tượng:** `http.client.requests{status=503}` tăng, operation success vẫn 99,5%.

**Nguyên nhân:** retry đang phục hồi lỗi tạm thời. HTTP attempt error ratio không phải business error ratio.

**Xử lý:** quan sát attempts/operation, retry recovered/exhausted, p99, quota và 429. Không xóa các 503 khỏi HTTP metrics để làm dashboard đẹp.

### 37.2. Success rate đẹp nhưng user timeout

**Hiện tượng:** retry thành công sau 8s nhưng caller deadline là 2s.

**Nguyên nhân:** business outcome được đánh dấu success mà không xét caller deadline/cancellation.

**Xử lý:** tổng operation deadline; đo p95/p99 gồm backoff/queue/body; phân loại `timed_out`/`cancelled` đúng. Thành công remote sau deadline không cứu SLO của request đã hết hạn.

### 37.3. Một command phát chín HTTP requests

**Hiện tượng:** Resilience4j maxAttempts=3, underlying HTTP backend/mesh còn auto-retry ba lần.

**Nguyên nhân:** retry policies lồng nhau, attempts có thể nhân 3×3.

**Xử lý:** kiểm mọi tầng, disable/limit retry ẩn, đặt total retry budget, count trên HTTP stub/proxy, áp partner rate limit.

### 37.4. Thêm interceptor làm metrics tăng gấp đôi

**Hiện tượng:** manual HTTP timer và Spring Observation đều xuất metric cùng tên, hoặc hai observation handlers cùng được đăng ký.

**Xử lý:** có một owner per scope, dùng `integration.operation` cho business và `http.client.requests` cho client exchange; kiểm one HTTP request → one expected observation theo config.

### 37.5. Retry event phát nhưng origin không thấy request mới

**Hiện tượng:** `onRetry` đã phát khi bước vào backoff, caller cancel trước retry.

**Nguyên nhân:** scheduled retry khác executed retry.

**Xử lý:** tách `retry_scheduled`, `retry_executed`, network sends và final cancelled operation; không đếm request từ intent chưa thực hiện.

### 37.6. Trace chỉ có một HTTP CLIENT span dù partner nhận nhiều requests

**Hiện tượng:** hidden auto-retries/redirects ở Apache/OkHttp/proxy, instrumentation đo high-level call.

**Xử lý:** dùng transport-level hooks, HTTP stub và server/proxy metrics để xác minh wire/origin count; không suy “không có retry” từ một span. OTel cho phép high-level span nếu không thể đo per-send.

### 37.7. Operation QPS thấp nhưng origin quá tải

**Hiện tượng:** mỗi checkout gọi ba dependencies và Pricing retry; service mesh có thể còn gửi thêm attempts.

**Xử lý:** per-dependency attempt QPS, fan-out concurrency, pool wait và proxy/origin counts; không đặt upstream quota từ `checkout` QPS đơn thuần.

### 37.8. POST timeout được báo failed nhưng remote đã commit

**Hiện tượng:** operator retry và tạo duplicate order.

**Nguyên nhân:** read timeout xảy ra sau remote side effect, outcome thực là `unknown_outcome`.

**Xử lý:** stable Idempotency-Key, durable ledger/outbox, reconciliation, hợp đồng với partner. Không coi timeout là remote rollback hoặc đủ điều kiện retry tự động.

## 38. Ma trận kiểm thử đếm đúng scope và xử lý lỗi

| Tình huống | Final operation | HTTP attempt invocations | Chú ý |
|---|---|---|---|
| GET 200 ngay | 1 success | 1 | Không retry |
| GET 503→200 | 1 success | 2 | 1 retry executed |
| GET 503→503→503 | 1 failed_dependency | 3 | Exhausted |
| GET 404 expected | 1 not_found/expected | 1 | Không retry |
| GET 422 | 1 business_rejected | 1 | Validation |
| GET 429→Retry-After→200 | 1 success | 2 | Backoff trong operation duration |
| Deadline hết trước next retry | 1 timed_out | 1 | Scheduled≠executed |
| Cancel trong backoff | 1 cancelled | 1 | Không gửi retry thứ hai |
| CircuitBreaker OPEN | 1 blocked_policy | 0 | Không HTTP status giả |
| Bulkhead reject | 1 blocked_policy | 0 | No network |
| App cache hit | 1 success | 0 | Cache metric riêng |
| HTTP cache hit | 1 success | 1 facade call | Wire sends có thể 0 |
| Auto redirect | 1 success | Có thể 1 facade call | Có thể 2 wire sends |
| Proxy retry ẩn | 1 operation | 1 facade call | Origin có thể nhận 2 |
| HTTP 200, DTO parse lỗi | 1 failed_validation | 1 | Attempt 2xx, op failure |
| HTTP body read reset | 1 failed_dependency | 1 | Có hoặc không có status tùy phase |
| POST timeout sau remote commit | 1 unknown_outcome | 1 | Reconciliation |
| Idempotent POST retry | 1 final result | 2+ | Same key, one durable business effect |
| Reactive Mono dựng mà không subscribe | 0 executed operations | 0 | Không đếm sớm |
| Mono subscribe hai lần | Thường 2 consumer operations | Thường 2 exchanges | Trừ khi shared/cached |
| Mono.cache hit | Theo consumer-vs-origin definition | Có thể 0 new HTTP | Scope và identity |
| Hard process kill | Có thể thiếu final metric | Attempts đã xảy ra | Durable ledger cần reconcile |
| Two-layer retry max=3 | 1 operation | Có thể tới 9 wire sends | Nested policy |
| 100 callers cùng gặp 503 | 100 operations | >100 attempts | Jitter, limiter, bulkhead |

### 38.1. Test redaction và cardinality

Dùng fixture có `Authorization: Bearer fake-secret`, `Cookie: SID=fake-secret`, `?signed=fake-secret` và error JSON giả PII. Capture logs/traces/metric labels rồi assert không có secret; chỉ bounded partner, URI template, status class, error type enum. Không dùng credentials thật trong tests.

### 38.2. Test cancel và pooled resources

Fake `ExchangeFunction` không chứng minh `DataBuffer`/Netty pool được release. Dùng local server có slow streaming response:
1. Subscribe, nhận vài chunks, cancel.
2. Kiểm pool active/pending về baseline trong deadline.
3. Không có retry mới sau cancel.
4. Operation final cancelled một lần; không success khi body chưa hoàn tất.
5. Không tăng memory/file handles qua nhiều vòng.

### 38.3. Test multi-tenant concurrency

A và B cùng gọi singleton RestClient/WebClient; token lấy theo đúng authenticated identity, không có global mutable `lastToken`. Assert headers/trace đúng mỗi caller và không raw tenant ID/token trong labels. Đồng thời kiểm kết quả nghiệp vụ không bị cache/share sai user scope.

## 39. Những ngộ nhận phổ biến

1. “Một RestClient method call luôn là một network request.” Có thể backend retry, redirect hoặc cache.
2. “Một HTTP 503 là một business failure.” Có thể retry thành công.
3. “Một HTTP 200 là business success.” DTO/schema/side effect có thể sai.
4. “HTTP status đủ xác định SLO mọi API.” Cần domain contract.
5. “Tỷ lệ error spans là customer failure ratio.” Một operation có nhiều spans.
6. “Trace sampling vẫn cho phép đếm chính xác attempts.” Không.
7. “Resilience4j maxAttempts(3) là ba retries thêm.” Không, gồm lần đầu.
8. “Reactor Retry.backoff(2) nghĩa tổng hai attempts.” Không, hai retries thêm.
9. “HTTP 503 tự chuyển thành onError ở ExchangeFunction.” Không, còn status mapping.
10. “successful.with.retry metric là số extra HTTP attempts.” Đây là category retry executions.
11. “onRetry event nghĩa HTTP attempt mới đã gửi.” Chưa chắc.
12. “Timer.Sample tạo lúc dựng Mono luôn đúng thời điểm bắt đầu.” Không.
13. “Mono.defer không ảnh hưởng cách đếm.” Nó tách state theo subscription.
14. “doFinally trước retryWhen chỉ chạy một lần.” Có thể mỗi subscription/attempt.
15. “Caller cancel luôn là dependency error.” Không.
16. “Timeout/cancel rollback remote POST.” Không bảo đảm.
17. “Mỗi retry nên có Idempotency-Key mới.” Phá dedup.
18. “Idempotency-Key và trace ID là cùng thứ.” Không.
19. “HTTP CLIENT span bắt buộc một cái cho toàn logical call.” OTel ưu tiên per-wire send.
20. “Cần một HTTP CLIENT logical span nữa khi đã có per-send HTTP spans.” Có thể double count/trái guidance.
21. “resend_count chỉ theo Resilience4j retry.” Có thể gồm redirect/auth resend.
22. “Mọi instrumentation emit resend_count.” Không.
23. “INTERNAL business span trùng với HTTP client span.” Không khi mô tả business scope thực.
24. “p95 attempt latency là p95 user latency.” Không, còn backoff/queue/validation.
25. “p95 parallel branches có thể cộng.” Không.
26. “HTTP/2 pool size là số requests đồng thời.” Có thể nhiều streams/connection.
27. “Attempt QPS × operation duration ra đúng HTTP concurrency.” Sai đơn vị.
28. “Attempts−operations luôn bằng số retries.” Chỉ dưới giả định chặt.
29. “Spring HTTP metric cho biết origin QPS tuyệt đối.” Không qua proxy/cache/retry.
30. “HTTP cache hit luôn có network interceptor event.” Không.
31. “Redirect có thể vẫn là một wire request.” Thường thêm send.
32. “Final 200 sau deadline cứu operation SLO.” Không.
33. “Retry không tăng load vì chỉ chạy lúc lỗi.” Nó có thể gây storm.
34. “Tăng attempts luôn cải thiện reliability.” Có thể gây overload/p99 xấu.
35. “ObservationRegistry.create tự sinh metric.” Phải có handler.
36. “Một Timer tìm bằng tên là tổng mọi status series.” Không.
37. “Sampling traces 10% đủ tính chính xác success SLO.” Không.
38. “Exception.getMessage là tag an toàn.” Có thể chứa token/PII.
39. “Raw orderId/tenantId giúp metrics hữu ích.” High cardinality và security risk.
40. “Operation started và completed bằng nhau mỗi 5 phút.” Có in-flight.
41. “Hard crash luôn chạy doFinally/finally để ghi completed.” Không.
42. “Bulkhead reject nên ghi HTTP 503 giả.” Không có HTTP response.
43. “Fallback cache success nghĩa upstream khỏe.” Không.
44. “Mock method count đủ chứng minh wire attempts.” Cần network stub.
45. “HTTP timeout chứng minh remote chưa commit.” Không.
46. “Retry POST giống GET.” Thiếu idempotency/replayability.
47. “http.client.requests tương đương integration.operation.duration.” Khác scope.
48. “CLIENT_ERROR/IO_ERROR của Spring là HTTP status từ origin.” Không, đó là fallback labels.
49. “Operation metrics đã đủ, không cần attempts.” Không phát hiện sớm dependency degradation.
50. “Attempt metrics đã đủ, không cần operations.” Không đo đúng trải nghiệm người dùng.

## 40. Checklist production

### 40.1. Định nghĩa và boundaries

- [ ] Có tên business operation cố định theo mỗi gateway/adapter.
- [ ] Start/end boundary, timeout, SLO denominator và final outcomes được định nghĩa.
- [ ] Business success không chỉ dựa HTTP 2xx.
- [ ] Một logical operation phát đúng một final outcome metric.
- [ ] Dependency logical calls được tách khỏi overall business workflow.
- [ ] Retry policy và HTTP/transport metrics có names/scopes riêng.
- [ ] Fallback và unknown outcomes được nhận diện, không làm đẹp success giả.
- [ ] Có hồ sơ những retry layers của client/transport/proxy/mesh.

### 40.2. Retry, deadline và correctness

- [ ] Hiểu maxAttempts của Resilience4j và maxRetries của Reactor.
- [ ] Per-attempt timeout khác total operation deadline.
- [ ] Có retry budget, backoff+jitter, RateLimiter và Bulkhead hợp lý.
- [ ] Retry scheduled khác executed/network send.
- [ ] 429/503 Retry-After parse seconds/date và bị giới hạn bởi deadline.
- [ ] HTTP status 400/401/403/404/409/412/422 không retry mù.
- [ ] POST side effects cần stable idempotency key, replayable body và reconciliation.
- [ ] Cancellation/timeout không được giả định rollback server.
- [ ] Nested auto-retries không nhân attempts ngoài quota.
- [ ] Metrics/alerts phát hiện retry amplification và p99 tăng.
- [ ] Circuit breaker/bulkhead rejects không tạo HTTP status giả.

### 40.3. Observability và dữ liệu

- [ ] Spring RestClient/WebClient ObservationRegistry được attach đúng runtime.
- [ ] ObservationHandlers/MeterRegistry không bị đăng ký đôi.
- [ ] Manual operation instrumentation nằm ngoài retry.
- [ ] Reactor Timer.Sample được tạo lúc subscription, không lúc dựng Mono.
- [ ] doFinally/cancel/error paths không double count operation.
- [ ] HTTP attempt và network origin metrics không bị đánh đồng.
- [ ] OTel HTTP per-send semantics được áp khi instrumentation hỗ trợ.
- [ ] Không tạo nested duplicate logical HTTP CLIENT span.
- [ ] INTERNAL business span có causal context khi cần.
- [ ] Trace sampling không là SLO source-of-truth.
- [ ] Prometheus labels không chứa raw IDs, URL query, token/cookie/PII.
- [ ] URI template, partner name và outcome enums có cardinality bounded.
- [ ] Histogram units/buckets/window được kiểm p95/p99 đúng scope.
- [ ] Metrics started/completed/inflight có ý nghĩa qua time windows.
- [ ] Durable job/operation ledger khi cần biết kết quả sau hard crash.

### 40.4. Kiểm thử và vận hành

- [ ] HTTP stub test 200, 503→200, 503→503→503 với exact counts.
- [ ] 429 + Retry-After và cancel trong backoff được test.
- [ ] 404/409/422 không bị retry do generic predicate.
- [ ] POST unknown outcome/idempotency/reconciliation được test.
- [ ] Micrometer test sum toàn bộ Timer series theo status/outcome.
- [ ] Reactive cold publisher, subscribe hai lần, Mono.cache/cancel được test.
- [ ] Trace count theo instrumentation capability, stub count tách riêng.
- [ ] Redirect/cache/proxy hidden retry behavior được kiểm.
- [ ] Large streaming response/cancellation không leak buffers/connections.
- [ ] Test multi-user credential isolation và redaction.
- [ ] Dashboard hiển thị operation SLO, attempt failures, retries, pool capacity.
- [ ] Alert phân biệt business impact vs early warning dependency issues.
- [ ] Runbook có cách giảm retry budget khi upstream overload.
- [ ] Khi nâng Micrometer/OTel/HTTP client, kiểm metric naming và semconv.

## 41. Câu hỏi và bài tập tự kiểm tra

1. Định nghĩa business operation, retry attempt, HTTP exchange, wire send và origin request.
2. Nếu 100 operations có 70 success first attempt, 20 success second attempt và 10 failure after three attempts, hãy tính operations successful, HTTP attempts và retry amplification.
3. Vì sao `90/140 HTTP 2xx` không bằng `90/100 business success`?
4. Một GET trả 503 rồi 200: operation failure counter nên tăng bao nhiêu?
5. Một POST timeout sau khi remote đã commit: trước reconciliation nên ghi outcome nào?
6. Idempotency-Key, trace ID, operation ID và attempt ID khác scope/lifetime thế nào?
7. Resilience4j `maxAttempts(3)` cho phép tối đa mấy retries thêm?
8. Reactor `Retry.backoff(2,...)` có tối đa mấy lần subscription/attempt nếu source cold và eligible?
9. Sự kiện Resilience4j `onRetry` có đủ chứng minh HTTP request tiếp theo đã gửi không?
10. Library metric `successful.with.retry` đếm retry executions hay số extra network requests?
11. Đặt `Timer.Sample` ở đâu trong RestClient + Retry decorator để đo một logical operation?
12. Vì sao `Mono.defer` hữu ích cho timer trong WebClient?
13. Hai subscribers cùng Mono dùng chung một Timer.Sample có thể gây lỗi gì?
14. `doFinally` đặt trước `retryWhen` khác sau `retryWhen` ra sao?
15. Một HTTP 200 có thể tạo operation `failed_validation` khi nào?
16. Spring `http.client.requests` có luôn bằng số requests đến origin không?
17. Vì sao `ObservationRegistry.create()` chưa chắc làm metric xuất hiện?
18. Tại sao test nên cộng `meters.find("http.client.requests").timers()` thay vì chỉ lấy một timer?
19. OTel HTTP span semantics khuyến nghị gì khi client có hook per-wire-send?
20. Có nên thêm logical HTTP CLIENT span bao per-send HTTP CLIENT spans không?
21. INTERNAL business span khác HTTP client span về ý nghĩa gì?
22. `http.request.resend_count` chỉ áp Resilience4j retry hay có thể bao redirects?
23. Trace sampling gây bias gì nếu dùng số spans để suy SLO?
24. Những trường nào không được đưa vào Prometheus metric labels?
25. Một operation timer nên bao gồm queue/backoff/body decode trong trường hợp nào?
26. Vì sao p95 HTTP attempt không đại diện p95 trải nghiệm người dùng?
27. Với fan-out song song, có được cộng durations của spans để tính total latency không?
28. Retry có thể tăng QPS và khiến upstream 429 nhiều hơn như thế nào?
29. Khi hai retry layers đều cho ba attempts, số wire sends worst-case đơn giản là bao nhiêu?
30. HTTP cache hit làm OkHttp application interceptor/network interceptor counts khác nhau thế nào?
31. Khi CDN phục vụ cached content, application vẫn có HTTP request tới CDN không?
32. CircuitBreaker OPEN và bulkhead reject nên được đếm vào những metrics nào?
33. Làm sao phân biệt `retry_scheduled` và `retry_executed`?
34. Khi caller cancel trong backoff, final operation outcome và số executed attempts là gì?
35. Thiết kế test MockWebServer 503→200 và ba counters cần assert.
36. Thiết kế test Resilience4j maxAttempts=3 để bắt off-by-one.
37. Thiết kế StepVerifier virtual-time test cancel giữa hai attempts.
38. Vì sao hai HTTP status tags có thể thành hai Micrometer timer series?
39. Khi DTO parse fail sau HTTP 200, HTTP metrics và operation metrics ghi gì?
40. Khi service mesh retry ẩn, có suy số origin requests từ Spring client spans được không?
41. Khi OTel semantic conventions chuyển phiên bản, những metric names/units nào có thể thay đổi?
42. Thiết kế dashboard cho payment client: operation, retry, HTTP và pool metrics.
43. Đặt retry budget để giữ origin dưới 1.100 requests/s nếu có 1.000 business ops/s.
44. Định nghĩa SLO cho `createOrder` trả 202 và hoàn tất sau callback.
45. Thiết kế trace cho scheduled job không có incoming HTTP span nhưng retry ba lần.
46. Vì sao operation completed metric có thể mất khi pod hard-kill?
47. Intentional caller cancellation có nên mặc định là HTTP client error span không?
48. Thiết kế redaction test với Authorization, Cookie, signed URL và response body.
49. Nêu runbook khi amplification tăng từ 1,1 lên 2,8 trong một giờ.
50. Vì sao tăng retries không phải giải pháp duy nhất cho upstream overload?

### 41.1. Bài tập phân tích số liệu có đáp án định hướng

Một hệ thống có dữ liệu trong 10 phút:

```text
Operations completed = 10,000
Operations success   = 9,700
Operations final fail= 300
HTTP facade attempts = 13,000
HTTP 2xx attempts    = 9,700
HTTP 429 attempts    = 800
HTTP 5xx attempts    = 2,500
```

Hãy tính:
- Operation success ratio = `9700/10000 = 97%`.
- HTTP 2xx attempt ratio = `9700/13000 ≈ 74,6%`.
- Observed attempt amplification = `13000/10000 = 1,3` **chỉ dưới scope giả định rằng một operation có đúng một outbound dependency chain và mọi attempt được đếm**.
- HTTP 429 ratio = `800/13000 ≈ 6,15%`.
- HTTP 5xx ratio = `2500/13000 ≈ 19,23%`.
- Operation final failure = 3%.

Các số không tự cho biết **bao nhiêu operations thực sự retry**, bao nhiêu lần proxy auto-resend, hoặc operation latency, vì chưa có phân phối attempts per operation và duration histogram. Hãy đề xuất hai metrics bổ sung để tính retry rescue rate và p95 trải nghiệm người dùng.

## 42. Tài liệu tham khảo chính thức

- **Spring Framework 6.2 — Observability Support:** `http.client.requests`, RestClient/WebClient, ObservationRegistry và các tags. https://docs.spring.io/spring-framework/reference/6.2/integration/observability.html
- **Spring Framework — REST Clients:** RestClient request factories, response/error handling, interceptors. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient:** outbound reactive HTTP API, request/response lifecycle. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **Spring Framework — WebClient Exchange:** `exchangeToMono`, status và body consumption/release. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html
- **Micrometer — Observation Introduction:** ObservationRegistry/handlers, start/stop/error/scope. https://docs.micrometer.io/micrometer/reference/observation/introduction.html
- **Micrometer — Timers:** Timer.Sample, histogram, percentiles/count/totalTime. https://docs.micrometer.io/micrometer/reference/concepts/timers.html
- **Micrometer — Counters:** counter rates and why timer count differs from another counter. https://docs.micrometer.io/micrometer/reference/concepts/counters.html
- **Micrometer — Context Propagation:** context handoff between threads/reactive flows. https://docs.micrometer.io/context-propagation/reference/
- **Resilience4j — Retry:** maxAttempts includes initial call, wait, retry predicates and event publisher. https://resilience4j.readme.io/docs/retry
- **Resilience4j — Micrometer:** Retry metrics, outcome categories and `TaggedRetryMetrics`. https://resilience4j.readme.io/docs/micrometer
- **Project Reactor — Retry API:** `Retry.backoff` max retries, filtering and exhaust behavior. https://projectreactor.io/docs/core/release/api/reactor/util/retry/Retry.html
- **Project Reactor — Mono API:** `defer`, `retryWhen`, `doFinally`, cancellation and `cache` semantics. https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html
- **Project Reactor — Testing:** StepVerifier and virtual-time retry tests. https://projectreactor.io/docs/core/release/reference/testing.html
- **OpenTelemetry — HTTP Span Semantic Conventions:** client send spans, `http.request.resend_count`, redirect, intentional cancellations and span status. https://opentelemetry.io/docs/specs/semconv/http/http-spans/
- **OpenTelemetry — HTTP Metric Semantic Conventions:** `http.client.request.duration` and stable HTTP attributes. https://opentelemetry.io/docs/specs/semconv/http/http-metrics/
- **OpenTelemetry — HTTP Semconv Migration:** old/new metric names, units and opt-in mode. https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/
- **W3C Trace Context:** `traceparent` and `tracestate` propagation. https://www.w3.org/TR/trace-context/
- **Prometheus — Histograms and Summaries:** aggregation and histogram_quantile caveats. https://prometheus.io/docs/practices/histograms/
- **Java SE 17 — java.net.http.HttpClient:** synchronous/asynchronous send, BodyHandlers, redirect and client lifecycle. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html
- **Java SE 17 — HttpRequest.Builder:** request URI, method, timeout, body publisher. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html
- **OkHttp — Interceptors:** application vs network interceptors, redirects and caching. https://square.github.io/okhttp/features/interceptors/
- **OkHttp — EventListener:** DNS, connection, TLS, headers/body and failure events. https://square.github.io/okhttp/features/events/
- **Apache HttpClient 5 — HttpClientBuilder:** automatic retries, protocol/exec interceptors, redirects and configuration. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/HttpClientBuilder.html
- **RFC 9110 — HTTP Semantics:** safe/idempotent methods, 429/503, Retry-After and status codes. https://www.rfc-editor.org/rfc/rfc9110
- **OWASP — Logging Cheat Sheet:** sensitive data masking and logging injection prevention. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- **OWASP — SSRF Prevention Cheat Sheet:** outbound destination and redirect restrictions. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html

## 43. Tổng kết: mỗi tầng quan sát trả lời một câu hỏi khác nhau

| Tầng | Câu hỏi | Cách đo |
|---|---|---|
| **Business operation** | Người dùng/nghiệp vụ cuối cùng có nhận kết quả hợp lệ đúng deadline không? | Một outcome và end-to-end timer cho mỗi operation |
| **Retry policy** | Đã có bao nhiêu attempts bổ sung, bao nhiêu được cứu hoặc hết quota? | Retry events, executed retries, recovered/exhausted categories |
| **HTTP client/transport** | Những exchange/wire sends nào thật sự phát và gặp lỗi gì? | Spring `http.client.requests`, network hooks, proxy/origin metrics |

**Ghi nhớ:** `503` ở lần thử đầu **không phải final business failure** nếu lần sau trả kết quả hợp lệ; `200` cũng chưa chắc là business success nếu DTO/validation/commit thất bại. **SLO đo ở operation boundary**, còn **HTTP attempts cho thấy sức khỏe upstream và retry amplification**. Resilience4j `maxAttempts` khác Reactor `maxRetries`; retry scheduled không đồng nghĩa network send; traces phải giữ causal context mà không nhân đôi HTTP CLIENT spans. Đặt **một chủ sở hữu phép đo** cho từng scope, áp retry budget/deadline và xác nhận số liệu bằng HTTP stub cùng test failure/cancellation; đó là nền tảng quan sát lời gọi đáng tin cậy.





