# Retry không giới hạn trong OAuth 2.0 opaque token: khuếch đại sự cố và cách đặt giới hạn an toàn

## 1. Vì sao retry không giới hạn là anti-pattern nguy hiểm?

Trong OAuth 2.0 opaque access token, Resource Server (RS) thường gọi Authorization Server (AS) qua token introspection để xác minh trạng thái token theo RFC 7662. Một request API có thể cần remote introspection trước khi RS tạo authenticated principal và chạy authorization policy. Nếu AS tạm thời chậm hoặc unavailable, developer có thể thêm retry để tăng khả năng thành công.

Retry có giới hạn và có deadline là một kỹ thuật resilience hợp lý. **Retry không giới hạn** là thiết kế cho phép một operation tiếp tục thử lại mãi, hoặc retry count/backoff không có upper bound thực tế, trong khi caller, worker, thread, connection, queue slot hoặc token request vẫn giữ tài nguyên.

Ví dụ anti-pattern:

```java
while (true) {
    try {
        return introspectionClient.introspect(token);
    } catch (Exception ex) {
        log.warn("Introspection failed; retrying", ex);
        // No attempt cap, no deadline, no backoff.
    }
}
```

Nếu AS outage kéo dài, mỗi incoming request có thể giữ một thread và lặp remote calls liên tục. Nhiều RS instances cùng làm vậy sẽ biến một AS incident thành **retry storm**: request volume tăng đúng lúc downstream capacity giảm.

Bài này thuộc chương **Anti-pattern token**, đề mục **Retry không giới hạn**, module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Trọng tâm là opaque token introspection, HTTP error semantics, deadline, bounded retry, backoff/jitter, retry budget, circuit breaker, bulkhead, single-flight, refresh-token rotation, observability và kiểm thử.

> **Nguyên tắc:** Retry chỉ được thực hiện khi lỗi có khả năng tạm thời, operation có semantics cho phép thử lại, còn đủ deadline/budget và retry không làm security state hoặc downstream capacity xấu đi. Khi hết giới hạn mà chưa có verified result, RS phải fail closed.

## 2. Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận biết retry không giới hạn trong AS introspection, token endpoint và background jobs.
2. Phân biệt retry với polling, redelivery, replay và refresh.
3. Phân loại lỗi token inactive, RS caller authentication, protocol, network và AS overload.
4. Tính retry amplification qua nhiều request, pods và service layers.
5. Đặt end-to-end deadline, per-attempt timeout và maximum attempts.
6. Áp dụng exponential backoff, full jitter và `Retry-After`.
7. Xây retry budget theo AS/client/region thay vì chỉ đếm retry mỗi request.
8. Kết hợp retry với circuit breaker, bulkhead, rate limiting và single-flight.
9. Phân biệt introspection POST có semantics read-only với token issuance/refresh POST.
10. Tránh duplicate token issuance và refresh-token reuse khi response bị mất.
11. Thiết kế fail-closed behavior và HTTP error mapping cho protected API.
12. Đo logical operations, HTTP attempts, retries, queue wait và deadline exhaustion.
13. Kiểm thử outage, overload, partial failure, cancellation và recovery.
14. Xây runbook để dừng retry storm và khôi phục traffic an toàn.

## 3. Retry là gì và khi nào nó có ích?

Retry là việc thực hiện lại một operation sau khi attempt trước thất bại. Nó có ích khi lỗi có khả năng tự hết trong một khoảng ngắn và operation có thể được lặp lại an toàn.

Ví dụ có thể retry có giới hạn:

- Kết nối tới AS bị reset trước khi nhận response.
- Một introspection attempt gặp HTTP 503 tạm thời.
- HTTP 429 kèm `Retry-After`, nếu còn deadline và retry budget.
- Một DNS/network interruption ngắn đã được phân loại transient.
- Một lỗi timeout ở read-only introspection call, nếu contract và policy cho phép lặp lại.

Retry không tự sửa được:

- Client secret sai hoặc RS không có quyền gọi introspection.
- Token đã bị AS xác nhận inactive.
- Token sai audience hoặc thiếu scope.
- TLS certificate/hostname trust failure.
- JSON/protocol contract bị sai.
- AS capacity đã cạn trong outage kéo dài.
- Refresh token cũ đã bị rotate hoặc reuse detection đã kích hoạt.

### 3.1. Retry không phải cách xác minh token nhiều lần cho tới khi active

Một token `active=false` là kết quả xác minh từ AS tại thời điểm introspection. Lặp lại cùng token với hy vọng nó sẽ active là sai semantics và có thể tạo token oracle hoặc tải vô ích. Khi token inactive, RS reject credential theo policy.

### 3.2. Retry không phải refresh

Refresh là OAuth grant operation dùng refresh token để xin access token mới. Retry là thử lại một operation đã thất bại. Không tự gọi refresh token flow từ RS khi introspection unavailable; RS thường không sở hữu refresh token của user và không nên biến lỗi AS dependency thành một grant flow khác.

### 3.3. Retry không phải replay request business

Client có thể gửi lại API request sau khi nhận lỗi, nhưng request đầu có thể đã thực hiện side effect trước khi response bị mất. Retry một POST business operation cần idempotency design riêng; không mặc định mọi HTTP request có thể lặp lại.

## 4. Các tầng có thể retry trong opaque-token architecture

```mermaid
flowchart TD
    C[OAuth Client] -->|Protected API request| G[Gateway]
    G --> RS[Resource Server]
    RS -->|Introspection POST| AS[Authorization Server]
    AS --> DB[(Token / grant state)]
    C -->|Token / refresh grant| AS
    RS --> API[Business API]
    API --> DB2[(Business data)]
```

Retry policy phải được đặt đúng tầng:

| Tầng | Operation | Rủi ro retry |
|---|---|---|
| Client → Gateway/RS | API request | Duplicate business side effect, retry fan-out. |
| RS → AS | Token introspection | AS overload, request threads bị giữ, stale assumptions nếu sai cache. |
| Client → AS | Token issuance | Duplicate issuance/response ambiguity. |
| Client → AS | Refresh token grant | Refresh-token rotation/reuse detection, family revocation. |
| AS → database | Token/grant transaction | Duplicate state transitions nếu transaction/idempotency không đúng. |
| AS → event bus | Revocation/outbox publish | Duplicate events nếu consumer không idempotent. |
| RS → Redis/cache | Cache operation | Repeated load hoặc stale/fallback behavior. |

### 4.1. Mỗi tầng cần một retry owner

Nếu gateway, RS HTTP client, service mesh và AS SDK đều tự retry, một lỗi có thể bị nhân lên qua từng layer. Chọn một tầng chịu trách nhiệm retry cho mỗi operation; các tầng còn lại cần policy tương thích và không tự thêm attempts vô hình.

### 4.2. Retry policy phải biết operation identity

Không áp một retry decorator chung cho mọi HTTP POST. Introspection POST là query về token state theo RFC 7662; token endpoint POST có thể issue/rotate credentials. Semantics khác nhau dù cùng method POST.

## 5. Anti-pattern: retry vô hạn khi AS introspection timeout

Một ví dụ khác thường thấy:

```java
OAuth2AuthenticatedPrincipal introspect(String token) {
    for (;;) {
        try {
            return remoteIntrospector.introspect(token);
        } catch (RuntimeException ex) {
            Thread.sleep(100);
        }
    }
}
```

Đoạn code có các vấn đề:

- Không có maximum attempts.
- Không có overall deadline.
- Mỗi failure tạo một request mới tới AS.
- Delay cố định khiến nhiều RS instances retry đồng bộ.
- Thread đang phục vụ API bị block vô thời hạn.
- Không phân biệt inactive token với AS unavailable.
- Không có circuit breaker hoặc retry budget.
- Không xử lý interruption/cancellation đúng.
- Không có metric cho attempts exhausted.
- Không giới hạn tổng tải trong AS outage.

### 5.1. Vì sao sleep cố định không đủ?

Nếu 500 pods cùng retry mỗi 100 ms, mỗi pod có thể tạo một nhịp request đồng bộ. Khi AS vừa phục hồi, hàng nghìn retries cùng đến trong một burst. Đây là thundering herd.

### 5.2. Retry liên tục giữ tài nguyên lâu hơn

Trong Servlet application, thread có thể bị giữ trong HTTP call, backoff sleep hoặc chờ connection pool. Khi số requests tăng, thread pool cạn, queue phình to và các APIs khác cũng chậm.

### 5.3. Retry vô hạn làm che lỗi cấu hình

Nếu RS Client secret sai, mỗi retry chỉ tạo thêm HTTP 401/403 và log noise. Một configuration incident có thể trông như transient network issue nếu không phân loại status.

## 6. Retry amplification: một request có thể biến thành nhiều AS calls

Giả sử mỗi protected API request cho phép tối đa r retries sau initial attempt. Một request tạo tối đa:

\[
A = 1 + r
\]

Nếu có N API requests và K retrying layers, amplification phụ thuộc tổng số attempts ở từng layer; một mô hình nhân đơn giản là:

\[
A_{total} = \prod_{i=1}^{K}(1+r_i)
\]

Đây là upper-bound mô hình khi mọi layer retry đầy đủ, không phải prediction chính xác cho mọi network path.

Ví dụ:

| Layer | Initial + retries | Attempts |
|---|---:|---:|
| Gateway → RS | 1 + 2 | 3 |
| RS → AS | 1 + 3 | 4 |
| Service mesh → AS | 1 + 1 | 2 |
| Tổng upper-bound theo tầng | 3 × 4 × 2 | **24** |

Một user action có thể khiến 24 introspection attempts trong tình huống xấu nhất nếu retries lồng nhau.

### 6.1. Outage tạo positive feedback loop

AS chậm → RS timeout → RS retry → AS nhận nhiều hơn → AS chậm hơn → retries tăng. Hệ thống tự khuếch đại failure thay vì giảm tải.

### 6.2. Backoff không thay retry cap

Backoff làm giãn attempts nhưng nếu loop không có deadline/cap thì operation vẫn có thể chạy mãi. Một lần retry mỗi 30 giây trong nhiều giờ vẫn giữ state, timer, future, worker hoặc business obligation.

### 6.3. Unique tokens và hot tokens

Single-flight có thể gom nhiều requests cùng token trong cùng RS instance, nhưng không giúp nhiều unique tokens. Token spray hoặc cache cold start vẫn có thể tạo rất nhiều unique leaders. Retry budget/bulkhead vẫn bắt buộc.

## 7. Deadline: giới hạn thời gian của toàn operation

Một request có end-to-end deadline, ví dụ 300 ms. Deadline gồm:

- Chờ admission/bulkhead.
- Chờ connection pool.
- Connect/TLS handshake.
- Một hoặc nhiều HTTP attempts.
- Backoff.
- Parse và validate introspection response.
- Các bước authentication còn lại.

Ví dụ budget:

```text
Incoming API authentication deadline: 300 ms
Queue/admission wait:                 20 ms
Attempt 1 max duration:              100 ms
Backoff after attempt 1:              20 ms
Attempt 2 max duration:              100 ms
Validation/response reserve:          30 ms
Total planned:                       270 ms
Remaining safety margin:              30 ms
```

### 7.1. Deadline truyền xuyên service boundary

Nếu gateway đã dùng 200 ms trong tổng 300 ms, RS không được bắt đầu retry policy 300 ms mới. Propagate remaining budget qua trusted internal context; không tin header deadline do Internet Client tự đặt nếu gateway chưa sanitize/validate.

### 7.2. Per-attempt timeout và overall deadline khác nhau

- `connectTimeout`: giới hạn thiết lập connection.
- `responseTimeout`/read timeout: giới hạn chờ response.
- `attemptTimeout`: giới hạn một attempt gồm các phases liên quan.
- `overallDeadline`: giới hạn cả attempts, queue và backoff.
- `waiterDeadline`: giới hạn một caller chờ shared single-flight operation.

Một timeout nhỏ ở HTTP client không tự bảo đảm operation tổng thể kết thúc đúng deadline.

### 7.3. Không bắt đầu retry nếu không đủ thời gian

Nếu `remainingDeadline` nhỏ hơn backoff + minimum attempt budget + validation reserve, dừng retry ngay. Gửi thêm request khi caller đã hết thời gian chỉ tạo work vô ích.

### 7.4. Deadline dùng monotonic clock

Đo elapsed duration bằng monotonic time source như `System.nanoTime()`; dùng wall-clock/UTC cho timestamp cần hiển thị/audit. Clock adjustment không được kéo dài retry operation.

## 8. Phân loại lỗi trước khi retry

| Kết quả | Có retry? | Lý do / hành động |
|---|---|---|
| HTTP 200 `active=true`, metadata hợp lệ | Không | Verification thành công. |
| HTTP 200 `active=false` | Không | AS xác nhận token inactive; reject credential. |
| HTTP 400 do request sai | Không | Fix RS request/config; không spam AS. |
| HTTP 401 từ introspection endpoint | Không mặc định | RS caller authentication có thể sai; xử lý secret/permission. |
| HTTP 403 từ AS | Không mặc định | RS client không được phép introspect. |
| HTTP 408 | Có thể, có giới hạn | Transient timeout; còn deadline/budget. |
| HTTP 429 | Có thể, có giới hạn | Tôn trọng `Retry-After`, budget và AS capacity. |
| HTTP 500 | Có thể, theo policy | Chỉ retry bounded nếu AS contract xác định transient. |
| HTTP 502/503/504 | Có thể, có giới hạn | Upstream/network transient candidate. |
| Connect reset/temporary DNS failure | Có thể | Cần phân loại transient, deadline và retry budget. |
| TLS trust/hostname failure | Không | Security/trust configuration failure. |
| Malformed JSON/schema | Không mặc định | Protocol failure; alert, không coerce response. |
| Unknown exception | Không mặc định | Không retry mọi Exception theo kiểu catch-all. |
| Circuit breaker OPEN | Không | Fail fast, không gọi AS. |
| Retry budget exhausted | Không | Stop và fail closed. |

### 8.1. `active=false` không phải AS outage

RFC 7662 định nghĩa response introspection chứa Boolean `active`; nếu token không active, AS có thể trả HTTP 200 với `active=false`. Đây là một response thành công về giao thức, không phải lỗi mạng để retry.

### 8.2. HTTP 401 của AS không phải HTTP 401 cho API Client

RS gửi introspection request bằng credentials của RS. HTTP 401 từ AS thường phản ánh authentication của RS caller. Nó không chứng minh access token người dùng sai. Không negative-cache raw token inactive dựa trên lỗi caller credentials.

### 8.3. AS unavailable không nên giả thành `active=false`

Timeout/503 có nghĩa RS không có kết quả authoritative hiện tại. Không tạo principal, không biến failure thành confirmed inactive và không ghi negative cache như AS đã trả `active=false`.

### 8.4. Fail closed nhưng giữ đúng error category

Protected request không được cấp quyền khi không có verified evidence. API có thể map dependency unavailable thành 503 theo contract riêng; token invalid có thể map 401 `invalid_token`. Đừng biến mọi AS failure thành 401 nếu điều đó che lỗi vận hành hoặc kích Client refresh storm.

## 9. Introspection POST và token endpoint POST: không dùng cùng retry policy

### 9.1. Introspection là query về token state

RFC 7662 định nghĩa token introspection endpoint được gọi bằng HTTP POST. Về application semantics, request introspection truy vấn trạng thái token; nó không nên issue một credential mới. Một bounded retry khi network/AS transient failure có thể chấp nhận nếu AS contract và implementation bảo đảm operation read-only/idempotent.

### 9.2. Token endpoint có thể tạo hoặc xoay credential

Token endpoint POST có thể:

- Issue access token mới.
- Issue/rotate refresh token.
- Consume authorization code.
- Mark previous refresh token used.
- Create grant/session state.

Nếu Client gửi POST, AS commit issuance/rotation nhưng response bị mất trên đường về, Client không biết operation đã thành công hay chưa.

### 9.3. Retry mù có thể tạo duplicate hoặc reuse

Đặc biệt với refresh token rotation, Client retry cùng refresh token cũ sau khi lần đầu đã commit có thể bị coi là reuse/replay. Tùy AS policy, cả token family có thể bị revoke.

### 9.4. Chỉ retry token issuance khi có contract rõ

Cần idempotency key/protocol được AS hỗ trợ, operation-status lookup hoặc recovery semantics cụ thể. Không tự thêm `Idempotency-Key` và giả AS sẽ hiểu. Với authorization code/refresh token, tuân thủ exact OAuth provider contract.

## 10. Exponential backoff và jitter

Exponential backoff tăng khoảng cách giữa các attempts:

\[
d_n = \min(d_{max}, d_0 \times 2^{n-1})
\]

Nếu tất cả clients dùng cùng lịch, chúng vẫn có thể đồng bộ. **Full jitter** chọn delay ngẫu nhiên:

\[
sleep_n \sim U(0, d_n)
\]

Ví dụ:

| Attempt number | Exponential cap | Full jitter delay range |
|---:|---:|---:|
| 1 | 50 ms | 0–50 ms |
| 2 | 100 ms | 0–100 ms |
| 3 | 200 ms | 0–200 ms |
| 4 | 400 ms | 0–400 ms |
| 5 | 800 ms | 0–800 ms |

Giới hạn cap và tổng deadline; không tăng delay vượt deadline.

### 10.1. Vì sao full jitter hữu ích?

Jitter phân tán retries theo thời gian, giảm synchronized burst khi nhiều pods nhận cùng lỗi. Equal jitter/decorrelated jitter cũng có thể dùng, nhưng chọn một algorithm nhất quán và test.

### 10.2. Không dùng random delay để che unlimited retries

Jitter không thay maximum attempts, deadline, retry budget hay circuit breaker. Nếu loop có thể chạy mãi, nó vẫn là unlimited retry.

### 10.3. Tránh backoff sleep chiếm Servlet threads

Trong synchronous MVC flow, sleep giữ worker thread. Nếu cần chờ retry, cân nhắc async scheduling/HTTP client strategy nhưng vẫn phải có bounded in-flight state, cancellation và context propagation. Không dùng unbounded scheduler queue.

## 11. Xử lý HTTP Retry-After đúng cách

HTTP 429 hoặc 503 có thể mang header `Retry-After`. Giá trị có thể là số giây (delay-seconds) hoặc HTTP date.

### 11.1. Không bỏ qua server guidance

Nếu AS yêu cầu chờ 10 giây nhưng RS luôn retry sau 20 ms, RS đang làm nặng overload. Parse header theo HTTP semantics; nếu giá trị không hợp lệ, dùng local bounded backoff policy.

### 11.2. Clamp theo deadline và policy

Server-provided delay không được kéo operation vượt overall deadline. Nếu `Retry-After` lớn hơn remaining budget, dừng operation và trả dependency unavailable; không sleep qua deadline.

### 11.3. Không coi Retry-After là lệnh retry vô hạn

Header chỉ gợi ý thời điểm retry. Nó không xóa maximum attempts, global retry budget hoặc circuit breaker. Nếu AS trả 429 liên tục, retry budget sẽ cạn và RS ngừng tạo thêm requests.

### 11.4. HTTP date và clock skew

Khi header là HTTP date, tính delay từ wall clock; clamp negative/absurd values, và vẫn dùng monotonic deadline để giới hạn tổng operation. Ghi metric parse failure, không log raw tokens.

## 12. Maximum attempts: đếm initial attempt và retries rõ ràng

Một policy có `maxAttempts=3` thường có nghĩa **tối đa ba HTTP attempts tổng cộng**: một initial attempt và tối đa hai retries. Một số libraries dùng tên khác hoặc cấu hình retries riêng; kiểm tra semantics thực tế.

| Tham số | Ví dụ | Ý nghĩa |
|---|---:|---|
| `maxAttempts` | 3 | Initial + tối đa 2 retries. |
| `overallDeadline` | 300 ms | Toàn operation không vượt mốc. |
| `connectTimeout` | 50 ms | Thiết lập kết nối. |
| `responseTimeout` | 100 ms | Chờ response mỗi attempt. |
| `initialBackoff` | 20 ms | Cap delay đầu. |
| `maxBackoff` | 80 ms | Backoff cap. |
| `retryBudget` | 10% | Phần retry traffic so với baseline budget. |

Các giá trị chỉ minh họa. Chọn theo AS latency/capacity, API SLO, region RTT và risk tier.

### 12.1. Count attempts, not just failures

Metric cần phân biệt một logical introspection operation và các outbound HTTP attempts của nó. Nếu một operation có 3 attempts, report một logical operation và ba HTTP attempts.

### 12.2. Retry counter phải bắt đầu từ zero cho mỗi operation

Không giữ retry counter toàn cục dùng chung giữa các requests; nhưng cũng không chỉ có per-request counter. Cần thêm shared retry budget để giới hạn tổng tải.

### 12.3. Giới hạn retry cho mỗi token không đủ

Attacker có thể gửi hàng triệu unique tokens; mỗi token có một retry budget riêng vẫn tạo tải lớn. Cần global/per-AS admission, rate limiting và circuit breaker.

## 13. Retry budget: bảo vệ downstream bằng ngân sách chung

Retry budget giới hạn số retries được phép trong một cửa sổ hoặc tỷ lệ so với baseline traffic. Một policy đơn giản:

\[
retryRate \leq \alpha \times originalRequestRate
\]

Trong đó `alpha` là tỷ lệ budget do vận hành chọn. Ví dụ `alpha=0.1` nghĩa retry attempts không vượt khoảng 10% baseline operations trong cửa sổ đo.

### 13.1. Vì sao cần budget ngoài maxAttempts?

Nếu 10.000 incoming requests đều có maxAttempts=3, mỗi request vẫn có thể tạo thêm hai retries. Per-request cap không bảo vệ AS khỏi burst lớn.

### 13.2. Budget theo AS/issuer/region

Một budget cho mỗi trusted AS endpoint giúp tách failure domain. AS-A quá tải không nên tiêu hết retry budget của AS-B. Key budget dùng cấu hình trusted alias, không dùng issuer URL do Client gửi.

### 13.3. Token/client quotas

Có thể giới hạn retry theo trusted client hoặc tenant sau khi context đã được xác minh. Trước authentication, chỉ dùng gateway-level rate limits và network controls; không tin arbitrary tenant header.

### 13.4. Khi budget hết

Không tiếp tục retry chỉ vì từng request còn attempts. Trả dependency-unavailable outcome, record budget exhaustion và để circuit breaker/admission giảm tải. Không trả principal.

### 13.5. Token bucket và rolling window

Token bucket dễ kiểm soát burst và refill; rolling window cho tỷ lệ theo thời gian chính xác hơn nhưng tốn state hơn. Dù dùng cách nào, budget state phải bounded và có behavior khi store unavailable.

## 14. Retry algorithm có deadline và full jitter

Một flow bounded:

```mermaid
flowchart TD
    A[Start operation and deadline] --> B{Circuit open?}
    B -->|Yes| Z[Fail fast: unavailable]
    B -->|No| C{Admission and retry budget available?}
    C -->|No| Z
    C -->|Yes| D[Attempt introspection]
    D --> E{Verified response?}
    E -->|Active| F[Validate metadata; return principal]
    E -->|Inactive| G[Reject token; no retry]
    E -->|Caller/config/protocol failure| H[Alert; stop]
    E -->|Transient failure| I{Attempts and deadline remain?}
    I -->|No| Z
    I -->|Yes| J[Compute bounded backoff + jitter]
    J --> K{Budget and remaining time sufficient?}
    K -->|No| Z
    K -->|Yes| L[Sleep/schedule and retry]
    L --> D
```

### 14.1. Pseudocode

```text
deadline = monotonicNow() + overallTimeout
attempt = 1

while attempt <= maxAttempts:
    if deadline expired:
        failUnavailable()

    response = introspectOnce(token, min(attemptTimeout, remaining(deadline)))

    if response is active:
        validate issuer, audience, token kind, expiry, scope
        return verified result

    if response is confirmed inactive:
        reject invalid token

    if failure is not explicitly retryable:
        failUnavailableOrConfiguration()

    if attempt == maxAttempts:
        failUnavailable()

    if retryBudget cannot be acquired:
        failUnavailable()

    delay = max(fullJitter(backoffCap(attempt)), retryAfterIfPresent)
    if delay + minimumNextAttemptBudget >= remaining(deadline):
        failUnavailable()

    wait(delay)
    attempt += 1
```

Đây là algorithm minh họa. Trong production, phân biệt Retry-After absent/present, parse errors, cancellation, thread interruption, budget lease/refund semantics và AS error taxonomy.

### 14.2. Không retry khi đã có result

Một valid active response cần strict validation; một confirmed inactive response cần reject. Không chạy thêm introspection để “xác nhận lần hai” theo mặc định, vì điều đó tăng latency/tải và có thể tạo inconsistent snapshots.

### 14.3. Retry classifier phải fail closed

Unknown exception không được tự động coi là transient. Chỉ whitelist error types/status classes đã hiểu. Lỗi parsing/validation, trust, credentials hoặc programming errors cần dừng và alert.

## 15. Java implementation sketch: finite attempts và remaining deadline

Đoạn code sau là pseudocode gần Java; nó minh họa control flow và không thay thế typed HTTP client/error mapping của ứng dụng.

```java
record RetryPolicy(
    int maxAttempts,
    Duration overallTimeout,
    Duration attemptTimeout,
    Duration initialBackoff,
    Duration maxBackoff
) {}

interface RetryableCall<T> {
    T execute(Duration timeout) throws Exception;
}

interface RetryClassifier {
    boolean isTransient(Exception error);
}

interface RetryBudget {
    boolean tryAcquire();
}

final class BoundedRetryExecutor {
    private final RetryPolicy policy;
    private final RetryClassifier classifier;
    private final RetryBudget budget;

    BoundedRetryExecutor(
        RetryPolicy policy,
        RetryClassifier classifier,
        RetryBudget budget
    ) {
        if (policy.maxAttempts() < 1) {
            throw new IllegalArgumentException("maxAttempts");
        }
        this.policy = policy;
        this.classifier = classifier;
        this.budget = budget;
    }

    <T> T execute(RetryableCall<T> call) throws Exception {
        long deadline =
            System.nanoTime() + policy.overallTimeout().toNanos();
        Exception last = null;

        for (int attempt = 1;
             attempt <= policy.maxAttempts();
             attempt++) {

            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw unavailable("deadline exhausted", last);
            }

            long attemptNanos = Math.min(
                policy.attemptTimeout().toNanos(),
                remaining
            );

            try {
                return call.execute(Duration.ofNanos(attemptNanos));
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw ex;
            } catch (Exception ex) {
                last = ex;

                if (!classifier.isTransient(ex)) {
                    throw ex;
                }
                if (attempt == policy.maxAttempts()) {
                    break;
                }
                if (!budget.tryAcquire()) {
                    throw unavailable("retry budget exhausted", ex);
                }

                long delay = fullJitterNanos(attempt);
                long afterDelay =
                    deadline - System.nanoTime() - delay;
                if (afterDelay <= 0) {
                    break;
                }

                TimeUnit.NANOSECONDS.sleep(delay);
            }
        }

        throw unavailable("retry attempts exhausted", last);
    }

    private long fullJitterNanos(int attempt) {
        long initial = policy.initialBackoff().toNanos();
        long cap = policy.maxBackoff().toNanos();
        long exponentialCap = initial;

        for (int i = 1; i < attempt && exponentialCap < cap; i++) {
            exponentialCap = Math.min(cap, exponentialCap * 2);
        }

        return ThreadLocalRandom.current()
            .nextLong(Math.max(1L, exponentialCap) + 1L);
    }

    private static RuntimeException unavailable(
        String reason, Exception cause
    ) {
        return new IllegalStateException(reason, cause);
    }
}
```

### 15.1. Giới hạn của sketch

- Cần kiểm overflow khi cộng deadline hoặc nhân backoff; production code nên dùng saturating arithmetic.
- `call.execute(timeout)` phải thực sự áp timeout vào HTTP client; chỉ truyền Duration mà không enforce là không đủ.
- `RetryClassifier` cần typed errors/status, không chỉ Exception.
- `RetryBudget.tryAcquire()` phải atomic và bounded.
- `Retry-After` chưa được thể hiện trong sketch; thêm vào delay calculation theo policy.
- Interruption phải propagate/restore interrupt flag; không swallow.
- Cancellation và request deadline cần truyền vào call và sleep/scheduler.
- Result active vẫn phải strict validate trước khi trả authenticated principal.

### 15.2. Blocking và reactive

Ví dụ dùng blocking sleep có thể block Servlet worker. Trong WebFlux, không sleep/block event loop; dùng nonblocking delay operator và Reactor context. Cả hai mô hình vẫn cần max attempts, deadline, budget và bounded concurrency.

## 16. Spring Security Resource Server: retry ở introspector boundary

Với Spring Security opaque token support, `OpaqueTokenIntrospector` là abstraction thực hiện introspection. Một retry decorator có thể bọc remote introspector, nhưng phải giữ semantics của exception và authentication flow.

```java
final class RetryingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final BoundedRetryExecutor retry;

    RetryingOpaqueTokenIntrospector(
        OpaqueTokenIntrospector delegate,
        BoundedRetryExecutor retry
    ) {
        this.delegate = delegate;
        this.retry = retry;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        try {
            return retry.execute(timeout ->
                delegate.introspect(token)
            );
        } catch (BadOpaqueTokenException ex) {
            // Confirmed invalid/inactive credential: never retry.
            throw ex;
        } catch (Exception ex) {
            // Dependency unavailable: preserve a typed failure
            // that the API security layer maps according to contract.
            throw new OAuth2IntrospectionException(
                "Token introspection unavailable", ex
            );
        }
    }
}
```

Đây là integration sketch; exact exception constructors và client timeout hooks cần đối chiếu Spring Security version. Không nuốt `BadOpaqueTokenException` hoặc đổi AS outage thành inactive token.

### 16.1. Phân biệt lỗi trong delegate

Một production adapter nên ánh xạ HTTP response/transport errors thành typed internal categories trước khi retry classifier quyết định. Nếu delegate chỉ ném một exception chung, decorator không đủ thông tin để retry đúng.

### 16.2. Không retry exception của business authorization

Retry introspection không được bọc quanh toàn bộ `SecurityFilterChain` hoặc business controller. Nếu route scope/object check thất bại, đó không phải lỗi AS transient để retry.

### 16.3. Không retry parse/validation failure

Nếu AS trả active response nhưng audience, issuer, token type hoặc required metadata không hợp lệ, reject. Không gọi lại AS để hy vọng response tiếp theo permissive hơn.

## 17. Resilience4j và framework retry: cấu hình không thay semantics

Một thư viện retry giúp chuẩn hóa max attempts, wait interval và metrics. Tuy nhiên cấu hình library không tự hiểu OAuth error semantics.

Ví dụ cấu hình mang tính khái niệm:

```yaml
oauth:
  introspection:
    retry:
      max-attempts: 3
      initial-backoff: 20ms
      max-backoff: 80ms
      overall-timeout: 300ms
      retryable-statuses:
        - 408
        - 429
        - 502
        - 503
        - 504
      retry-on-transport-error: true
      retry-on-invalid-token: false
      retry-on-client-auth-error: false
```

Các key trên là application-defined, không phải property chuẩn của Spring Boot hoặc Resilience4j. Nếu dùng Resilience4j, cấu hình `maxAttempts`, interval function, exception predicates và ignored exceptions theo đúng version.

### 17.1. Exclude invalid token exception

Confirmed inactive/invalid token phải dừng retry ngay. Đừng dùng một predicate quá rộng như `retryExceptions=RuntimeException.class`.

### 17.2. Retry policy chỉ bọc remote call

Không đặt retry annotation lên controller method nếu toàn method chứa database write, message publish hoặc business side effect. Bọc hẹp operation introspection.

### 17.3. Annotation có thể retry cả exception đã wrap

Nếu delegate wrap lỗi AS 401 vào một runtime exception, predicate có thể không nhận ra status gốc. Giữ typed cause/status hoặc translate rõ trước khi decorator quyết định.

### 17.4. Kiểm đếm attempts của framework

Một số API dùng `maxAttempts` gồm initial call; một số option biểu diễn retries sau lần đầu. Viết test assert chính xác outbound call count khi AS luôn 503.


## 18. Circuit breaker: ngừng gọi AS khi dependency đang lỗi

Circuit breaker quan sát failures/slow calls và chuyển trạng thái:

- **CLOSED:** cho phép requests theo policy, ghi nhận kết quả.
- **OPEN:** fail fast, không gửi request mới tới AS trong thời gian cool-down.
- **HALF_OPEN:** cho một số ít probe thử phục hồi; nếu ổn thì đóng lại, nếu lỗi thì mở lại.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure threshold reached
    OPEN --> HALF_OPEN: wait duration elapsed
    HALF_OPEN --> CLOSED: probes succeed
    HALF_OPEN --> OPEN: probe fails
```

### 18.1. Circuit breaker không thay retry policy

Retry xử lý một số lỗi transient trong cùng logical operation; circuit breaker bảo vệ dependency khi nhiều operations thất bại. Có thể kết hợp nhưng cần ordering rõ.

### 18.2. Tránh probe storm ở HALF_OPEN

Cho phép số probe rất nhỏ và có giới hạn concurrency. Nếu 100 RS pods cùng chuyển HALF_OPEN, mỗi pod tạo 10 probes thì AS vừa phục hồi nhận 1.000 calls. Dùng jittered open wait và distributed/centralized coordination nếu phù hợp.

### 18.3. Không mở breaker vì confirmed inactive token

`active=false` là kết quả nghiệp vụ hợp lệ, không phải AS failure. Không tính invalid token là dependency failure trong circuit breaker.

### 18.4. Caller authentication/config errors

AS HTTP 401/403 do RS credentials sai cần alert/config incident và có thể mở circuit theo policy để tránh spam. Không chờ retry threshold dài mới phát hiện secret đã sai.

### 18.5. Breaker OPEN không có nghĩa token invalid

RS chưa có authoritative result; fail closed về authorization, nhưng giữ error category dependency unavailable. Không ghi negative cache cho token.

## 19. Bulkhead và bounded concurrency

Bulkhead giới hạn số remote calls đang chạy để một dependency không chiếm hết tài nguyên:

```text
RS authentication
  -> per-AS semaphore (max 32 leaders)
  -> bounded HTTP connection pool
  -> bounded pending queue (small or zero)
  -> AS introspection
```

### 19.1. Semaphore phải bao trọn remote attempt

Acquire trước outbound call, release trong finally; nếu retry có nhiều attempts, quyết định rõ permit giữ suốt logical operation hay release giữa attempts. Thường cần bảo vệ cả leader slot và HTTP pool separately.

### 19.2. Không tạo queue vô hạn

Một queue lớn chỉ chuyển AS overload thành RS memory/thread exhaustion. Reject sớm khi không đủ capacity/deadline; giữ protected request fail closed.

### 19.3. Per-AS bulkhead

Mỗi trusted AS alias có capacity riêng để một issuer chậm không ảnh hưởng issuer khác. Không tạo pool theo arbitrary issuer URL từ Client input.

### 19.4. Retry và bulkhead interaction

Retry không nên giữ một outbound connection trong lúc backoff. Release HTTP connection/stream sau mỗi attempt; quản lý leader slot theo logical operation bằng deadline và cancellation. Tránh giữ socket idle trong sleep.

## 20. Single-flight: giảm duplicate introspection, không làm retry vô hạn an toàn

Single-flight gom nhiều concurrent requests cùng token/trust context thành một leader operation và nhiều waiters. Nó có thể giảm duplicate AS calls, nhưng không giải quyết unique token spray hoặc AS outage.

### 20.1. Retry nằm trong leader operation

Nếu một leader retry tối đa hai lần, tất cả waiters cùng chờ kết quả cuối cùng. Waiters không tự retry thêm lần nữa. Nếu mỗi waiter lại wrap future bằng một retry decorator riêng, duplicate attempts có thể quay lại.

### 20.2. Waiter deadline riêng, leader deadline bounded

Mỗi API request có deadline riêng. Một waiter có thể timeout trước leader; không cancel shared future làm các waiters khác thất bại. Leader vẫn có overall deadline, max attempts và retry budget.

### 20.3. Key phải partition theo trust context

HMAC(token) + trusted AS/issuer/audience/token-kind/RS client profile khi response phụ thuộc các yếu tố đó. Không dùng raw token, prefix hoặc String.hashCode().

### 20.4. Shared result không phải shared authorization

Waiters có thể nhận verified token metadata nếu cùng context; mỗi request vẫn phải kiểm scope, tenant, object permission và DPoP/mTLS proof của chính request.

### 20.5. Local single-flight không phải distributed single-flight

Mỗi JVM/pod có in-flight map riêng. Nhiều pods vẫn có thể tạo một leader mỗi pod. L2 cache hoặc distributed coordination có trade-offs consistency; không giả định một future duy nhất toàn cluster.

## 21. Cache không phải lý do để retry vô hạn

Positive introspection cache có thể giảm remote calls; cache entry phải có absolute deadline bị kẹp bởi token exp và revocation freshness policy. Cache miss/expired không đồng nghĩa phải retry AS mãi.

### 21.1. Positive cache và negative cache

- Positive cache chỉ lưu trusted verified active snapshot trong TTL ngắn.
- Negative cache chỉ lưu confirmed inactive từ AS, với TTL/size bounded.
- AS timeout/401/429/5xx không được negative-cache như token inactive.

### 21.2. Không stale-if-error vô hạn

Nếu AS outage, chỉ dùng snapshot còn eligible theo security policy. Không kéo dài TTL, không reset deadline khi promotion L2→L1 và không chấp nhận cache stale chỉ vì retry hết attempts.

### 21.3. Critical route có thể fresh-only

Admin, payment, credential rotation hoặc high-risk operations có thể yêu cầu fresh introspection/strict revoke freshness. Không dùng stale cache fallback để cải thiện p99 trái policy.

### 21.4. Cache cold start cũng cần admission

Khi deploy/restore làm cache rỗng, nhiều tokens cùng miss. Single-flight, bounded leader concurrency, jittered warmup và retry budgets bảo vệ AS; không tăng max attempts vì cache đang cold.

## 22. Client token issuance: response mất không đồng nghĩa operation chưa commit

Ví dụ Client gọi authorization code grant hoặc client credentials grant. AS có thể commit token issuance nhưng mạng mất response. Client không biết token đã được issue hay chưa.

### 22.1. Retry có thể tạo credential khác

Nếu Client retry request, AS có thể issue thêm token thứ hai. Với một số grant, duplicate issuance có thể có side effects hoặc audit/accounting implications.

### 22.2. Không tự phát minh idempotency

Chỉ dùng idempotency key/operation handle nếu AS hỗ trợ rõ semantics, storage và retention. Nếu provider không hỗ trợ, tuân thủ grant flow recovery behavior; không giả POST là idempotent.

### 22.3. Client credentials grant

Client credentials flow có thể issue access token mới cho cùng client. Việc retry sau timeout có thể tạo thêm token; hãy giới hạn retries và tránh token acquisition storm bằng client-side cache/single-flight theo client+scope+audience.

### 22.4. Không log token response để debug

Nếu response đến trễ sau Client timeout, đừng log raw access/refresh token. Dùng operation correlation ID và safe outcome metadata.

## 23. Refresh token rotation: anti-pattern retry nguy hiểm nhất

Giả sử Client dùng refresh token R1:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server

    C->>AS: Refresh grant with R1
    AS->>AS: Consume R1; issue R2
    AS--xC: Response with R2 lost
    C->>AS: Retry refresh grant with R1
    AS->>AS: Detect reuse of rotated R1
    AS-->>C: Reject; possibly revoke token family
```

### 23.1. Client không biết refresh đầu đã commit

Timeout là ambiguity: request có thể chưa tới AS, AS có thể reject, hoặc AS đã commit và response bị mất. Retry mù cùng refresh token có thể kích hoạt reuse detection.

### 23.2. Single-flight refresh phía Client

Nhiều API requests cùng nhận access-token expiry nên dùng một refresh operation chung theo session/grant. Cập nhật access/refresh token pair atomically; các requests khác chờ kết quả đó, không gửi cùng refresh token đồng thời.

### 23.3. Chỉ retry khi provider contract cho phép

Nếu AS có idempotent refresh operation, grace window hoặc operation recovery endpoint, tuân thủ chính xác contract. Không tự thêm delay rồi gửi lại refresh token cũ.

### 23.4. Refresh token reuse là security signal

Không biến reuse response thành transient lỗi để retry tiếp. Dừng refresh, yêu cầu re-auth theo policy, revoke family nếu AS chỉ định và phát security telemetry không chứa token.

### 23.5. Một request retry không được làm mất refresh response

Nếu Client đã nhận R2, token store phải update atomically trước khi tiếp tục APIs; tránh một thread dùng R2 trong khi thread khác vẫn dùng R1.

## 24. Service mesh và gateway retries: tránh nhân attempts qua nhiều lớp

Một mesh có thể tự retry 503; gateway cũng có thể retry; application HTTP client lại retry. Nếu không inventory, developer nhìn code thấy maxAttempts=2 nhưng tổng attempts thực tế cao hơn nhiều.

### 24.1. Tạo retry ownership matrix

| Call path | Retry owner | Policy |
|---|---|---|
| Client → API gateway | Client hoặc gateway theo contract | Bounded, business idempotency aware. |
| Gateway → RS | Một tầng duy nhất | Không retry auth failures vô điều kiện. |
| RS → AS introspection | RS introspection adapter | Bounded status classifier + deadline + budget. |
| Client → AS refresh | Client refresh coordinator/provider contract | Rotation-safe, single-flight. |
| AS → DB | Transaction/repository | DB driver + transaction retry semantics. |

### 24.2. Mesh không biết OAuth token semantics

Một proxy có thể chỉ thấy HTTP 500/503. Nó không biết 200 active=false là valid negative token result, hay AS 401 là RS caller auth failure. Đặt retry policy hẹp ở application layer nơi biết operation semantics.

### 24.3. Disable overlapping retries

Nếu application retry đã có ownership, cân nhắc tắt mesh retries cho introspection route hoặc giới hạn rõ. Quan sát actual wire attempts qua trace/AS metrics.

### 24.4. Request hedging không phải retry miễn phí

Hedging gửi duplicate request trước khi attempt đầu timeout để giảm tail latency. Với introspection, nó vẫn tạo extra AS load; với token endpoint/refresh, có thể duplicate side effects. Chỉ cân nhắc cho read-only operation có budget, idempotency và AS capacity rõ.

## 25. Background jobs, scheduled tasks và message redelivery

Retry không giới hạn cũng xuất hiện trong worker xử lý token revocation, sync Client registry hoặc publish outbox events.

### 25.1. Durable retry state

Lưu attempt count, next-attempt time, last safe error category và operation ID. Dùng maximum delivery attempts/age; sau đó chuyển dead-letter/quarantine và alert. Không lặp trong memory vô thời hạn.

### 25.2. Idempotent consumer

Revocation event có event ID/sequence; consumer phải dedupe và apply idempotently. Redelivery sau crash không được phát sinh side effect lặp hoặc rollback state.

### 25.3. DLQ không được làm mất revoke

Dead-letter một revoke event là security-critical. Alert high severity, giữ event bền vững và có manual replay/reconciliation; không coi DLQ như kết thúc an toàn mà quên event.

### 25.4. Backoff cho worker khác request path

Worker có thể dùng longer retry windows nhưng vẫn cần max age, attempt cap, jitter, circuit breaker và poison-message handling. Không để một bad message chặn toàn partition.

## 26. Error mapping ở Resource Server: token invalid khác dependency unavailable

RS cần giữ đúng hai loại outcome:

| Outcome | Evidence | Authentication/API handling |
|---|---|---|
| Token active và metadata hợp lệ | Trusted AS 200 active=true | Có thể tạo principal rồi tiếp tục authorization. |
| Token inactive/expired/revoked | Trusted AS 200 active=false hoặc contract tương đương | Reject credential; 401 invalid_token theo Bearer profile. |
| Scope thiếu | Token active, route yêu cầu scope khác | 403 insufficient_scope nếu policy/response phù hợp. |
| Wrong audience/issuer/type | Token không dành cho resource/trust context này | Reject credential theo policy; không retry. |
| AS timeout/429/5xx sau budget | Không có verified token result | Fail closed; API có thể trả 503 theo service contract. |
| RS caller credentials sai | AS 401/403 | Internal dependency/config failure; alert, không kết luận user token invalid. |
| Protocol/TLS error | Không thể tin response | Fail closed và security/operational alert. |

### 26.1. Không phát Bearer invalid_token cho mọi outage

Nếu AS unavailable, RS chưa biết token invalid hay valid. Trả 401 invalid_token có thể khiến Client refresh token vô ích, tạo refresh storm và che outage. Có thể dùng 503/service-unavailable mapping tùy API contract.

### 26.2. Spring Security cần error translation rõ

Default authentication entry point có thể coi nhiều authentication exceptions là 401. Nếu application cần phân biệt dependency unavailable thành 503, phải có typed exception + custom entry point/exception translation được kiểm thử. Không đổi error code bằng cách bỏ authentication.

### 26.3. Không trả chi tiết AS error cho Client

Client chỉ cần stable API error category và correlation ID. Không expose AS endpoint, Client ID/secret issue, stack trace, raw introspection response hoặc token state internals.

### 26.4. WWW-Authenticate header

Với invalid Bearer credential, RFC 6750 quy định challenge/error semantics như `invalid_token`; insufficient scope có thể dùng `insufficient_scope`. Với 503 dependency outage, không gắn `invalid_token` giả nếu token chưa được xác minh là invalid.

## 27. Logging và observability không được tạo thêm credential leak

Retry storm thường khiến log volume tăng. Logging mọi attempt với full exception/body có thể gây thêm chi phí và làm lộ bearer token.

### 27.1. Không log các giá trị sau

- Raw Authorization header hoặc access/refresh token.
- Introspection form body chứa token.
- Client secret/private key hoặc Basic Authorization của RS.
- HMAC token fingerprint làm stable user/token identifier trên public logs/metrics.
- Full AS response nếu có subject/client/tenant PII.
- Untrusted issuer/URL/header values chưa sanitize.

### 27.2. Correlation IDs

Dùng request ID, trace ID, trusted AS alias và logical operation ID. Correlation ID không được suy ra trực tiếp từ token. Ghi one logical operation summary và attempts aggregate; tránh stack trace lặp lại ở mỗi retry.

### 27.3. Sampling và rate-limited logs

Log lần đầu, transition trạng thái breaker, retry exhaustion và representative error; sample repetitive failures. Security-relevant events như credential misconfiguration, TLS trust failure hoặc revoke consistency violation cần alert riêng.

### 27.4. Audit khác debug log

Audit ghi ai thay retry policy, secret, AS endpoint, truststore hoặc breaker thresholds. Không ghi token; debug logs có retention/access khác audit.

## 28. Metrics: đo logical operations và HTTP attempts riêng

Các meter gợi ý (application-defined, không phải mặc định Spring Security):

| Meter | Đơn vị | Labels bounded |
|---|---|---|
| `oauth.opaque.introspection.operations` | Counter mỗi logical operation | as_alias, outcome, route_tier |
| `oauth.opaque.introspection.http_attempts` | Counter mỗi outbound HTTP attempt | as_alias, status_class, retry |
| `oauth.opaque.introspection.retries` | Counter mỗi retry sau initial | as_alias, reason |
| `oauth.opaque.introspection.duration` | Timer toàn logical operation | as_alias, outcome |
| `oauth.opaque.introspection.attempt_duration` | Timer từng HTTP attempt | as_alias, status_class |
| `oauth.opaque.retry.backoff` | Timer/duration delay | as_alias |
| `oauth.opaque.retry.budget_rejected` | Counter | as_alias, route_tier |
| `oauth.opaque.retry.deadline_exhausted` | Counter | as_alias, route_tier |
| `oauth.opaque.circuit.state` | Gauge/state | as_alias |
| `oauth.opaque.bulkhead.rejected` | Counter | as_alias |
| `oauth.opaque.pool.pending` | Gauge | as_alias |
| `oauth.opaque.singleflight.waiters` | Gauge/counter | as_alias |
| `oauth.opaque.cache.hit` | Counter | layer, result |
| `oauth.opaque.authn.unavailable` | Counter | as_alias, cause |

### 28.1. Retry ratio

\[
retryRatio = \frac{retryAttempts}{initialAttempts}
\]

Tỷ lệ tăng đột ngột là tín hiệu AS hoặc network đang bất ổn. Đo cùng retry volume tuyệt đối; ratio cao trên traffic rất nhỏ có thể không đáng kể, trong khi ratio thấp trên millions RPS vẫn tạo nhiều load.

### 28.2. Attempts per logical operation

\[
attemptsPerOperation =
\frac{outboundHttpAttempts}{logicalIntrospectionOperations}
\]

Bình thường gần 1; nếu tiến sát maxAttempts liên tục, retry policy đang che một outage hoặc latency regression.

### 28.3. Deadline exhaustion và retry budget rejection

Đo riêng deadline exhausted, attempts exhausted, budget rejected, breaker open và bulkhead rejected. Các outcome này cần giúp on-call phân biệt AS latency, overload, config failure và RS capacity.

### 28.4. Cardinality

Không gắn raw token, HMAC digest, subject, email, arbitrary tenant ID, Authorization header hoặc request URI chứa object IDs vào labels. Dùng allowlisted AS alias và bounded enums.

## 29. Prometheus/PromQL: nhận biết retry storm

Ví dụ metric exporter đặt tên theo Prometheus convention:

```text
oauth_opaque_introspection_http_attempts_total{as_alias="primary",retry="false",status_class="2xx"} 100000
oauth_opaque_introspection_http_attempts_total{as_alias="primary",retry="true",status_class="5xx"} 25000
oauth_opaque_introspection_operations_total{as_alias="primary",outcome="unavailable"} 12000
oauth_opaque_retry_budget_rejected_total{as_alias="primary"} 500
```

Đây là số minh họa, không phải dữ liệu thật.

### 29.1. Outbound attempts per second

```promql
sum by (as_alias) (
  rate(oauth_opaque_introspection_http_attempts_total[5m])
)
```

### 29.2. Retry ratio

```promql
sum by (as_alias) (
  rate(oauth_opaque_introspection_http_attempts_total{retry="true"}[5m])
)
/
clamp_min(
  sum by (as_alias) (
    rate(oauth_opaque_introspection_http_attempts_total{retry="false"}[5m])
  ),
  1e-9
)
```

### 29.3. Logical operation unavailable rate

```promql
sum by (as_alias) (
  rate(oauth_opaque_introspection_operations_total{outcome="unavailable"}[5m])
)
```

### 29.4. Attempts per operation

```promql
sum by (as_alias) (
  rate(oauth_opaque_introspection_http_attempts_total[5m])
)
/
clamp_min(
  sum by (as_alias) (
    rate(oauth_opaque_introspection_operations_total[5m])
  ),
  1e-9
)
```

### 29.5. p99 logical duration

```promql
histogram_quantile(
  0.99,
  sum by (le, as_alias) (
    rate(oauth_opaque_introspection_duration_seconds_bucket[5m])
  )
)
```

### 29.6. Histogram correctness

Export histogram buckets và aggregate rate() per pod trước sum by (le, as_alias). Không average p99 của từng pod. Đảm bảo failed/timeouts cũng được record vào logical duration để p99 không đẹp giả tạo khi overloaded.

## 30. SLO và alert cho retry behavior

SLO không nên chỉ đo success rate cuối cùng. Một operation có thể thành công sau 5 retries nhưng đã tạo tải nguy hiểm và latency xấu.

Các mục tiêu cần cân nhắc:

- Protected API authentication availability.
- Introspection logical operation latency p95/p99.
- AS HTTP attempts per logical operation.
- Retry ratio và retry budget consumption.
- Deadline exhaustion/bulkhead rejection rate.
- Circuit breaker open duration.
- Revocation freshness và cache stale admission (security SLO).
- Token endpoint/refresh success và refresh-token reuse signals.

### 30.1. Alert khi retry amplification tăng

Alert khi attempts/operation vượt baseline trong cửa sổ đủ traffic, kết hợp AS 429/5xx và p99. Tránh alert chỉ vì một spike nhỏ trên low volume.

### 30.2. Alert khi retry budget liên tục cạn

Budget rejection là overload protection hoạt động; nếu tăng kéo dài, cần giảm caller load, phục hồi AS capacity hoặc sửa latency. Không tăng budget mù quáng để làm alert xanh.

### 30.3. Alert khi 401 introspection caller tăng

Nhiều HTTP 401/403 từ AS có thể là secret rotation/config regression. Tách khỏi user token invalid metrics để phát hiện sớm.

### 30.4. Security alert khi fail-open

Bất kỳ request nào được authenticated khi AS unavailable và không có eligible verified snapshot là security invariant violation. Không coi đó là availability optimization.

## 31. Load test và chaos test cho retry policy

Một benchmark cần mô tả:

| Yếu tố | Câu hỏi |
|---|---|
| Token cardinality | Bao nhiêu unique tokens? |
| Reuse distribution | Hot token chiếm bao nhiêu traffic? |
| Arrival pattern | Open-loop, burst hay closed-loop? |
| AS latency | p50/p95/p99 và tail behavior? |
| AS errors | 429, 5xx, timeout, caller 401/403? |
| Retry policy | max attempts, deadline, backoff, jitter, budget? |
| Retry layers | Gateway, mesh, RS client, SDK có overlap? |
| Cache | Cold/warm, positive/negative TTL? |
| Single-flight | Một pod hay nhiều pods? |
| Pool/bulkhead | Connections, pending queue, max leaders? |
| Token state | Active, inactive, expired, revoked, wrong audience? |
| Client behavior | Retry API, refresh storm, cancellation? |
| Observability | Attempts, operations, p99, logs, alerts? |

### 31.1. Hot-token burst

Gửi hàng nghìn requests cùng synthetic token khi cache miss. Single-flight có thể giảm AS calls, nhưng leader vẫn chỉ được retry trong policy; waiters không tạo retry loops riêng.

### 31.2. Unique-token burst

Gửi nhiều synthetic unique tokens. Đây là test quan trọng cho bounded leaders, retry budget và AS capacity vì single-flight không gom được.

### 31.3. AS 503 liên tục

Giả lập AS luôn 503. Xác minh mỗi logical operation dừng ở maxAttempts/deadline, breaker mở, retry budget cạn theo policy, RS fail closed và HTTP attempts không vượt bounds.

### 31.4. AS 429 với Retry-After

Giả lập delay-seconds và HTTP-date. Verify RS tôn trọng delay trong deadline, clamp giá trị quá lớn và không retry khi không đủ budget.

### 31.5. AS 401 caller credentials

Xoay secret sai có kiểm soát trong test. Verify không retry như transient network, có alert cấu hình, không negative-cache user tokens và không trả user invalid_token giả.

### 31.6. Token inactive và revoked

AS trả HTTP 200 active=false. Verify đúng một attempt, reject token và không tăng retry counter. Sau revoke, kiểm cache invalidation/freshness theo SLO.

### 31.7. Response mất sau commit

Với refresh grant, giả lập AS commit rotation nhưng response bị drop. Verify Client không mù quáng gửi lại old refresh token trừ khi provider contract hỗ trợ recovery.

### 31.8. Open-loop load và coordinated omission

Dùng arrival rate độc lập với response completion. Record generator lag/rejections; không chỉ dùng closed-loop virtual users vì nó có thể giảm load tự nhiên khi server chậm và che retry storm.

## 32. Ma trận kiểm thử Retry không giới hạn: 100 tình huống

Ma trận này là bộ regression/chaos-test gợi ý. Dùng synthetic tokens và test clients; kiểm cả outbound HTTP attempts, logical operations, security result, deadline và resource cleanup.

| # | Nhóm | Tình huống | Kết quả bắt buộc |
|---|---|---|---|
| 1 | Classification | AS trả 200 active=true metadata hợp lệ. | Một attempt, validate và return. |
| 2 | Classification | AS trả 200 active=false. | Một attempt, reject; không retry. |
| 3 | Classification | Token expired. | Reject; không retry để chờ token sống lại. |
| 4 | Classification | Token revoked. | Reject; không retry. |
| 5 | Classification | Wrong audience. | Reject; không retry. |
| 6 | Classification | Required scope thiếu. | 403 theo policy; không retry introspection. |
| 7 | Classification | AS HTTP 400 malformed request. | Stop, alert config/protocol. |
| 8 | Classification | AS HTTP 401 RS caller credential sai. | Stop, alert; không token-negative-cache. |
| 9 | Classification | AS HTTP 403 RS caller unauthorized. | Stop, alert. |
| 10 | Classification | AS HTTP 408. | Retry bounded nếu budget/deadline cho phép. |
| 11 | Classification | AS HTTP 429 no Retry-After. | Local bounded backoff + budget. |
| 12 | Classification | AS HTTP 429 delay-seconds. | Respect/clamp header. |
| 13 | Classification | AS HTTP 429 HTTP-date. | Parse date, clamp và giữ deadline. |
| 14 | Classification | AS HTTP 500. | Chỉ retry nếu policy/contract whitelist. |
| 15 | Classification | AS HTTP 502. | Bounded retry theo transient policy. |
| 16 | Classification | AS HTTP 503. | Bounded retry rồi fail closed. |
| 17 | Classification | AS HTTP 504. | Bounded retry rồi fail closed. |
| 18 | Classification | Connect reset trước response. | Có thể retry bounded. |
| 19 | Classification | Temporary DNS failure. | Retry chỉ khi transient và deadline còn. |
| 20 | Classification | TLS hostname mismatch. | Không retry; trust failure alert. |
| 21 | Classification | Malformed JSON response. | Protocol failure; không retry mù. |
| 22 | Classification | active là string "true". | Reject protocol response; không coerce. |
| 23 | Classification | Missing required audience. | Reject theo contract; không retry. |
| 24 | Classification | Unknown runtime exception. | Không mặc định retry. |
| 25 | Classification | Circuit breaker OPEN. | Fail fast; không gửi AS request. |
| 26 | Attempts | maxAttempts=1, AS 503. | Đúng một HTTP attempt. |
| 27 | Attempts | maxAttempts=3, luôn 503. | Đúng ba attempts tổng cộng. |
| 28 | Attempts | AS success ở attempt thứ hai. | Hai attempts; stop ngay khi success. |
| 29 | Attempts | AS inactive ở attempt thứ nhất. | Một attempt; không tiếp tục. |
| 30 | Attempts | Exception non-retryable ở attempt đầu. | Một attempt; propagate typed failure. |
| 31 | Deadline | Overall deadline 100 ms. | Logical operation không vượt deadline theo tolerance. |
| 32 | Deadline | Queue wait tiêu hết budget. | Không bắt đầu HTTP call. |
| 33 | Deadline | First attempt dùng hết deadline. | Không retry. |
| 34 | Deadline | Backoff lớn hơn remaining budget. | Stop; không sleep. |
| 35 | Deadline | HTTP call ignores timeout. | Test phát hiện call không enforce deadline; release blocked capacity. |
| 36 | Deadline | Clock wall time thay đổi. | Monotonic deadline vẫn đúng. |
| 37 | Deadline | Client disconnect/cancel. | Stop caller work; no unbounded retry. |
| 38 | Deadline | Waiter timeout, leader còn waiter khác. | Chỉ waiter đó kết thúc; shared leader không bị cancel. |
| 39 | Deadline | Thread interrupted trong backoff. | Restore interrupt/propagate; no retry loop. |
| 40 | Deadline | Overall deadline expired while breaker HALF_OPEN. | Probe không vượt deadline. |
| 41 | Backoff | Exponential sequence. | Delay cap tăng theo policy và không overflow. |
| 42 | Backoff | Full jitter. | Delay nằm trong [0, cap]. |
| 43 | Backoff | Max backoff reached. | Không vượt configured cap. |
| 44 | Backoff | 500 pods cùng lỗi. | Jitter giảm synchronized retry burst. |
| 45 | Backoff | Retry-After vượt deadline. | Stop; không chờ qua deadline. |
| 46 | Backoff | Retry-After negative/invalid. | Clamp/fallback bounded; metric parse failure. |
| 47 | Backoff | HTTP-date clock skew. | Clamp theo policy; monotonic deadline giữ giới hạn. |
| 48 | Backoff | Fixed-delay retry accidentally enabled. | Load test phát hiện synchronized bursts. |
| 49 | Budget | Retry budget còn đủ. | Retry acquire thành công, counter đúng. |
| 50 | Budget | Budget exhausted. | Stop dù per-request attempts còn. |
| 51 | Budget | Budget service unavailable. | Conservative bounded behavior; no fail-open retry. |
| 52 | Budget | 10.000 requests đồng thời. | Shared budget giới hạn aggregate retries. |
| 53 | Budget | AS-A quá tải, AS-B khỏe. | Per-AS budgets isolate failure domains. |
| 54 | Budget | One client retry flood. | Trusted client quota/gateway limit hoạt động. |
| 55 | Budget | Arbitrary tenant header spoofed. | Không dùng header đó làm budget identity. |
| 56 | Budget | Retry ratio spike trên low traffic. | Alert có minimum-volume gate. |
| 57 | Circuit | CLOSED nhận success. | Remain CLOSED. |
| 58 | Circuit | Failure threshold reached. | OPEN theo configured threshold. |
| 59 | Circuit | OPEN state. | Fail fast; attempts không tăng. |
| 60 | Circuit | HALF_OPEN probe success. | Close breaker theo policy. |
| 61 | Circuit | HALF_OPEN probe fails. | Reopen breaker. |
| 62 | Circuit | 200 active=false. | Không count dependency failure. |
| 63 | Circuit | AS caller 401. | Config alert; breaker behavior theo policy. |
| 64 | Circuit | 100 pods HALF_OPEN cùng lúc. | Probe concurrency/jitter tránh thundering herd. |
| 65 | Bulkhead | Max concurrent leaders reached. | Reject/bounded queue; không tạo vô hạn tasks. |
| 66 | Bulkhead | AS-A pool full. | AS-B pool vẫn phục vụ. |
| 67 | Bulkhead | Connection released during backoff. | Không giữ socket idle giữa attempts. |
| 68 | Bulkhead | Queue deadline expired. | Reject trước khi outbound call. |
| 69 | Bulkhead | Permit release after exception. | Không leak semaphore permit. |
| 70 | Bulkhead | Retry holds leader slot too long. | Overall deadline frees slot. |
| 71 | Single-flight | Same token/context concurrent. | Một leader; waiters không retry riêng. |
| 72 | Single-flight | Different tokens. | Independent leaders bounded by capacity. |
| 73 | Single-flight | Different issuer/audience context. | Không share future. |
| 74 | Single-flight | Leader gets inactive. | Waiters reject; no retry. |
| 75 | Single-flight | Leader gets transient 503 then success. | One leader performs bounded attempts; waiters share final result. |
| 76 | Single-flight | One waiter cancels. | Other waiters remain unaffected. |
| 77 | Single-flight | All waiters cancel. | Leader cancellation policy/cleanup bounded. |
| 78 | Single-flight | Leader timeout. | Future exceptional, map/permit cleanup. |
| 79 | Single-flight | Old future cleanup race. | Conditional remove does not delete new future. |
| 80 | Single-flight | 10.000 waiters hot token. | Waiter limit/memory bound holds. |
| 81 | Token endpoint | Client credentials response lost after issue. | No blind unbounded POST replay. |
| 82 | Token endpoint | Authorization code response lost. | Provider contract recovery; no blind replay. |
| 83 | Refresh | Refresh R1 committed, response lost. | Client does not blindly retry R1. |
| 84 | Refresh | 20 APIs trigger refresh concurrently. | One Client-side refresh per grant/session. |
| 85 | Refresh | Old R1 reused after rotation. | Reuse detection honored; no retry loop. |
| 86 | Refresh | Token pair persistence fails. | Atomic/secure recovery; no mixed R1/R2 state. |
| 87 | Refresh | Provider supports idempotency operation ID. | Retry follows exact provider contract. |
| 88 | Refresh | Provider does not support idempotency. | No invented idempotency header assumption. |
| 89 | Mesh | Gateway + RS both retry. | Wire-attempt multiplier detected. |
| 90 | Mesh | Service mesh retries introspection 503. | Duplicate retry ownership disabled/limited. |
| 91 | Worker | Outbox publish timeout. | Durable retry state, idempotent publish. |
| 92 | Worker | Duplicate revocation event. | Consumer idempotent. |
| 93 | Worker | Poison message repeatedly fails. | Max age/attempts then DLQ + alert. |
| 94 | Worker | Revoke event reaches DLQ. | Security-critical alert and durable replay path. |
| 95 | Worker | Worker process restarts mid-backoff. | Retry schedule persists; no infinite in-memory loop. |
| 96 | Observability | One operation has 3 attempts. | 1 operation, 3 HTTP attempts, 2 retries. |
| 97 | Observability | AS 401 vs user invalid token. | Separate metrics/outcomes. |
| 98 | Observability | Raw token in logs/labels. | Privacy test fails and redaction enforced. |
| 99 | Observability | Timeout failures omitted from latency timer. | Test detects misleading p99. |
| 100 | E2E | AS outage then recovery. | Bounded load, fail closed during outage, recovery without retry storm. |

### 32.1. Assertions tối thiểu

- HTTP attempts không vượt maximum attempts cho mỗi logical operation.
- Tổng retries không vượt shared budget.
- Không attempt nào bắt đầu sau overall deadline.
- Confirmed inactive token không retry.
- AS caller authentication/protocol/TLS errors không bị nhầm thành token inactive.
- Retry budget, circuit breaker và bulkhead thực sự giảm tải khi AS unavailable.
- No raw bearer credentials trong logs, traces, metrics hoặc test artifacts.
- Client refresh rotation không reuse refresh token cũ do blind retry.
- Protected request không được authenticated khi chưa có verified evidence.

## 33. Runbook khi AS introspection gặp retry storm

1. **Xác nhận symptom:** xem AS 429/5xx/timeout, RS attempts per operation, retry ratio và p99.
2. **Xác định retry owners:** inventory gateway, service mesh, HTTP client, SDK và custom decorators.
3. **Ngăn lồng retry:** disable policy trùng lặp trên introspection route theo rollout control.
4. **Giữ security behavior:** protected API fail closed; không bypass authentication/audience/scope.
5. **Giảm incoming load:** gateway rate limit/load shedding theo route/client policy.
6. **Giảm outbound attempts:** lower max attempts hoặc disable retry tạm thời khi AS capacity cạn.
7. **Tôn trọng Retry-After:** clamp theo deadline; không override AS overload guidance.
8. **Bật circuit breaker:** fail fast trong cửa sổ AS unhealthy, giới hạn HALF_OPEN probes.
9. **Giới hạn bulkhead:** cap concurrent leaders và HTTP pool; reject sớm khi capacity hết.
10. **Kiểm AS caller credentials:** phân biệt HTTP 401/403 của RS với invalid user token.
11. **Kiểm token state:** confirmed active=false vẫn reject; không retry.
12. **Kiểm cache/single-flight:** chỉ dùng verified snapshots eligible; waiters không tự retry riêng.
13. **Kiểm deadline:** queue, pool wait, attempts và backoff phải nằm trong remaining request budget.
14. **Kiểm refresh storm:** Client-side single-flight refresh; không retry rotated refresh token mù quáng.
15. **Theo dõi phục hồi:** attempts/operation, AS p99, breaker state, budget consumption và 503/401 split.
16. **Mở traffic từ từ:** staged canary, jittered recovery, bounded warmup và per-AS capacity.
17. **Xác minh security probes:** active, inactive, expired, revoked, wrong audience/scope và AS caller auth.
18. **Post-incident:** ghi root cause, retry owner, actual attempts, SLO impact và regression tests.

### 33.1. Mitigation không được hạ security

Không đổi default-deny thành permitAll, không bỏ audience/scope/expiry, không coi AS timeout là active hoặc kéo dài cache TTL để giảm error rate.

### 33.2. Disable retries tạm thời có thể là mitigation hợp lệ

Nếu AS đang quá tải, zero retries trong thời gian incident có thể bảo vệ AS. Điều đó không đồng nghĩa disable introspection; request chưa có verified result vẫn fail closed.

### 33.3. Recovery không tạo retry surge thứ hai

Khi AS phục hồi, không đồng loạt reset circuit breakers và retry queue. HALF_OPEN probes, jitter và staged traffic giúp kiểm tra capacity trước khi mở rộng.

## 34. Case study A — AS 503 kéo dài và retry vô hạn giữ cạn Servlet threads

### 34.1. Bối cảnh

Một RS dùng Servlet MVC. Mỗi request gọi introspection; khi timeout, custom code lặp vô hạn với fixed sleep 100 ms.

### 34.2. Triệu chứng

AS RPS tăng, RS worker threads bận, API p99 tăng và health endpoints cũng chậm. Các APIs không cần introspection cũng bị ảnh hưởng vì thread pool cạn.

### 34.3. Root cause

Không có attempt cap, overall deadline, bulkhead hoặc circuit breaker. Mỗi incoming request sở hữu một retry loop riêng.

### 34.4. Khắc phục

- Dừng loop vô hạn, thêm max attempts và overall deadline.
- Retry classifier chỉ whitelist transient errors.
- Add jitter, retry budget, breaker và per-AS bulkhead.
- Giữ AS unavailable là fail-closed dependency outcome.
- Test 503 kéo dài và assert HTTP attempts/thread usage bounded.

### 34.5. Bài học

**Retry không giới hạn biến dependency outage thành resource exhaustion ở caller.**

## 35. Case study B — 200 OK active=false bị retry như exception

### 35.1. Bối cảnh

Adapter coi mọi response không tạo principal là transient exception. Khi AS trả HTTP 200 `active=false`, RS retry introspection ba lần.

### 35.2. Triệu chứng

Token revoked tạo bốn introspection calls cho mỗi API request; AS load tăng nhưng token vẫn inactive.

### 35.3. Root cause

Không phân biệt protocol success với token-state result. `active=false` bị wrap vào exception chung rồi classifier retry.

### 35.4. Khắc phục

- Preserve typed inactive-token outcome.
- Không retry confirmed inactive.
- Chỉ retry transport/AS transient status đã whitelist.
- Test exactly one attempt cho active=false.
- Tách invalid-token metrics khỏi dependency failures.

### 35.5. Bài học

**Retry classifier phải hiểu OAuth introspection semantics, không chỉ exception class.**

## 36. Case study C — AS 401 do Client secret sai tạo retry storm

### 36.1. Bối cảnh

RS Client secret vừa rotate; một số pods còn secret cũ. Adapter retry mọi non-2xx response ba lần.

### 36.2. Triệu chứng

AS nhận nhiều HTTP 401, logs lặp stack trace, user requests trả 401 invalid_token dù token thực tế vẫn active.

### 36.3. Root cause

AS caller authentication failure bị nhầm với user token invalid/transient. Không có secret version observability.

### 36.4. Khắc phục

- Dừng retry HTTP 401/403 của introspection caller theo policy.
- Alert config/secret rotation mismatch.
- Triển khai secret overlap/rollout có phối hợp.
- Map dependency/config failure đúng API error category.
- Không negative-cache user token.

### 36.5. Bài học

**AS caller credential failure là lỗi cấu hình/tin cậy, không phải bằng chứng token người dùng invalid.**

## 37. Case study D — Gateway, mesh và RS retry chồng nhau

### 37.1. Bối cảnh

Gateway retry hai lần, service mesh retry một lần và RS HTTP client retry ba lần. Mỗi layer không biết retry của layer khác.

### 37.2. Triệu chứng

Một request logic có thể tạo hàng chục outbound calls; AS overload nhanh hơn khi lỗi 503 bắt đầu.

### 37.3. Root cause

Không có retry ownership matrix và wire-attempt telemetry. Mỗi team tối ưu layer của mình độc lập.

### 37.4. Khắc phục

- Chọn RS introspection adapter là retry owner cho RS→AS.
- Tắt hoặc giới hạn mesh retries cho introspection endpoint.
- Gateway không retry authentication failure vô điều kiện.
- Trace logical operation ID và actual AS attempts.
- Test upper-bound attempts qua full path.

### 37.5. Bài học

**Retry policy phải được thiết kế end-to-end; local maxAttempts không cho biết tổng số attempts.**

## 38. Case study E — Refresh token rotation bị phá bởi blind retry

### 38.1. Bối cảnh

SPA có 20 API calls cùng nhận 401. Mỗi interceptor gửi refresh grant với R1. AS rotate R1 thành R2 ở request đầu; các requests còn lại reuse R1.

### 38.2. Triệu chứng

AS reuse detection revoke token family; user bị logout dù session ban đầu hợp lệ.

### 38.3. Root cause

Client không có single-flight refresh và retry vô hạn/parallel trên token endpoint POST.

### 38.4. Khắc phục

- Một refresh operation per session/grant.
- Persist access/refresh pair atomically.
- Không retry old R1 sau response ambiguity trừ provider contract.
- Có one bounded recovery path hoặc re-authentication.
- Test 20 parallel 401 chỉ tạo một refresh operation.

### 38.5. Bài học

**Refresh token rotation biến retry mù thành replay signal có thể thu hồi cả family.**

## 39. Case study F — Retry-After 60 giây bị bỏ qua

### 39.1. Bối cảnh

AS trả 429 và Retry-After: 60. RS luôn retry sau 50 ms vì local backoff không đọc header.

### 39.2. Triệu chứng

AS rate limiter không thể hạ tải; 429 kéo dài và recovery chậm.

### 39.3. Root cause

Không parse Retry-After hoặc không có deadline-aware clamp. Developer coi header chỉ là optional decoration.

### 39.4. Khắc phục

- Parse delta-seconds/HTTP-date.
- Dùng delay theo header nếu còn deadline.
- Nếu delay vượt deadline, stop và fail closed.
- Vẫn giữ max attempts/retry budget.
- Test 429 với valid, invalid và oversized header.

### 39.5. Bài học

**Retry-After là tín hiệu điều tiết tải; bỏ qua nó có thể làm overload kéo dài.**

## 40. Case study G — Circuit breaker mở nhưng HALF_OPEN tạo probe storm

### 40.1. Bối cảnh

50 RS pods có breaker độc lập. Sau cool-down, tất cả cùng chuyển HALF_OPEN và mỗi pod gửi 20 probes.

### 40.2. Triệu chứng

AS vừa hồi phục lại bị burst 1.000 probes; breaker lập tức mở lại.

### 40.3. Root cause

Không jitter open wait, không giới hạn half-open calls và không staged recovery.

### 40.4. Khắc phục

- Giới hạn probes per pod ở mức rất nhỏ.
- Jittered cool-down và staged rollout.
- Dùng central coordination nếu có lợi và failure mode được hiểu.
- Capacity gate trước khi tăng traffic.
- Alert probe volume riêng.

### 40.5. Bài học

**Circuit breaker cần giới hạn cả cách thử phục hồi; HALF_OPEN không phải giấy phép gửi hàng loạt.**

## 41. Case study H — Retry thành công nhưng p99 và AS capacity vẫn hỏng

### 41.1. Bối cảnh

Dashboard chỉ đếm logical operations thành công. Một số request thành công sau ba attempts, nên success rate nhìn vẫn cao.

### 41.2. Triệu chứng

AS RPS gấp nhiều lần baseline, p99 tăng, retry budget thường cạn và một số requests hết deadline.

### 41.3. Root cause

Không đo attempts per operation, retry ratio và latency bao gồm failures. Retry được coi là success recovery miễn phí.

### 41.4. Khắc phục

- Đo logical operations riêng outbound HTTP attempts.
- Đưa attempts/operation, p99, budget rejection vào SLO.
- Include timeout/failure durations trong histogram.
- Giới hạn retry budget và giảm retry khi downstream overloaded.
- Load test open-loop và mixed hot/unique token workloads.

### 41.5. Bài học

**Success rate đơn lẻ có thể che retry amplification và sự suy giảm capacity.**

## 42. Checklist code review cho retry policy

### 42.1. Operation semantics và error classification

1. Retry policy chỉ bọc đúng remote introspection operation?
2. Introspection được phân biệt với token issuance và refresh grant?
3. AS 200 active=true được coi là verified result sau validation?
4. AS 200 active=false dừng ngay và không retry?
5. Token expired/revoked không bị retry như transient?
6. Wrong issuer/audience/token kind không bị retry?
7. Insufficient scope/object authorization không bị retry introspection?
8. AS HTTP 401/403 caller error được phân biệt với user token invalid?
9. AS 429/5xx/timeout được whitelist có chủ đích?
10. TLS/protocol/malformed response không bị retry mù?

### 42.2. Attempts, deadline và backoff

11. maxAttempts có semantics rõ gồm initial call hay retries?
12. Overall deadline bao gồm queue, pool wait, attempts và backoff?
13. Per-attempt connect/read/response timeout được enforce thật?
14. Retry dừng khi remaining deadline không đủ?
15. Deadline dùng monotonic clock cho elapsed duration?
16. Backoff có cap?
17. Jitter phân tán synchronized retry bursts?
18. Retry-After delta-seconds/HTTP-date được parse đúng?
19. Retry-After bị clamp theo deadline và local policy?
20. Interruption/cancellation không để loop tiếp tục?

### 42.3. Aggregate load và resilience

21. Có retry budget ngoài per-request maxAttempts?
22. Budget partition theo trusted AS/region khi cần?
23. Unique-token spray được giới hạn bằng admission/rate limit?
24. Circuit breaker không count active=false là dependency failure?
25. HALF_OPEN probes được bounded và jittered?
26. Bulkhead giới hạn concurrent remote leaders?
27. HTTP connection pool và pending queue bounded?
28. HTTP connection được release giữa attempts/backoff?
29. Single-flight đặt retry ở leader, không ở mỗi waiter?
30. Waiter cancellation không cancel shared future của mọi người?

### 42.4. OAuth security và Client behavior

31. RS fail closed khi không có verified evidence?
32. AS outage không bị biến thành confirmed active/inactive?
33. 401 invalid_token chỉ phát khi token được xác minh invalid?
34. Dependency unavailable có error mapping riêng theo API contract?
35. Scope/audience/tenant/object authorization vẫn kiểm per request?
36. DPoP/mTLS proof vẫn kiểm per request nếu dùng sender-constrained token?
37. Client refresh dùng single-flight theo grant/session?
38. Old refresh token không bị retry mù sau rotation ambiguity?
39. Idempotency chỉ dùng khi AS/provider contract hỗ trợ?
40. Business POST retry có idempotency/side-effect policy riêng?

### 42.5. Observability và vận hành

41. Logical operations và outbound HTTP attempts có metrics riêng?
42. Attempts per operation và retry ratio được dashboard?
43. Deadline/budget/breaker/bulkhead rejections được đo riêng?
44. p95/p99 bao gồm failed/timeouts?
45. Metrics labels không chứa raw token/HMAC digest/PII?
46. Logs không ghi Authorization header hoặc token endpoint body?
47. AS caller 401/403 được alert riêng?
48. Mesh/gateway/client retries được inventory?
49. Load test dùng open-loop và hot/unique token mix?
50. Chaos test AS 429/503/timeout/caller-auth failure?

### 42.6. Release readiness

51. Có test exact HTTP attempts cho always-503 scenario?
52. Có test active=false đúng một attempt?
53. Có test deadline exhausted không tạo thêm call?
54. Có test Retry-After vượt deadline?
55. Có test retry budget hết trên concurrent burst?
56. Có test breaker HALF_OPEN không probe storm?
57. Có test refresh response lost/rotation reuse?
58. Có test waiter cancel không hủy leader?
59. Có runbook giảm retry storm và staged recovery?
60. Security owner xác nhận no fail-open/no stale token acceptance trước release?

### 42.7. Tiêu chí PASS

Một retry optimization chỉ PASS khi đồng thời chứng minh **attempts bounded, deadline respected, aggregate load controlled, error semantics preserved, OAuth authorization correct và không lộ credentials**.

## 43. Câu hỏi tự kiểm tra và đáp án

**1. Retry không giới hạn là gì?**  
Operation có thể thử lại mãi hoặc không có upper bound thực tế về attempts/time/resources.

**2. Vì sao retry vô hạn nguy hiểm khi AS unavailable?**  
Nó tăng AS traffic trong lúc AS đã yếu, giữ threads/connections/queues và tạo retry storm.

**3. `active=false` có retry không?**  
Không. Đây là kết quả token-state negative hợp lệ từ AS, không phải transport failure.

**4. AS HTTP 401 khi introspection thường nói lên điều gì?**  
RS caller authentication/permission có thể sai; không chứng minh user access token invalid.

**5. AS timeout có thể map thành `invalid_token` không?**  
Không nên. RS chưa có verified result; dùng dependency-unavailable mapping theo API contract và fail closed.

**6. `maxAttempts=3` thường có nghĩa gì?**  
Thường là ba attempts tổng cộng, gồm initial và tối đa hai retries; phải kiểm semantics library đang dùng.

**7. Vì sao cần overall deadline?**  
Để queue, attempts và backoff không giữ request/tài nguyên vô thời hạn.

**8. Per-attempt timeout có thay overall deadline không?**  
Không. Ba attempts 100 ms cộng backoff/queue vẫn có thể vượt tổng budget.

**9. Full jitter có tác dụng gì?**  
Phân tán retry times giữa clients/pods, giảm synchronized bursts.

**10. Backoff có thay retry cap không?**  
Không. Backoff chỉ giãn attempts; loop vẫn vô hạn nếu không có cap/deadline.

**11. Retry-After có bỏ maximum attempts không?**  
Không. Nó chỉ hướng dẫn delay; retry budget/deadline vẫn áp dụng.

**12. Retry budget khác maxAttempts thế nào?**  
maxAttempts giới hạn mỗi logical operation; retry budget giới hạn aggregate retries trong hệ thống/cửa sổ.

**13. Vì sao circuit breaker cần?**  
Để fail fast khi dependency đang lỗi, giảm calls và cho AS thời gian phục hồi.

**14. HALF_OPEN có rủi ro gì?**  
Nhiều pods cùng probe tạo recovery storm; cần giới hạn concurrency và jitter.

**15. Bulkhead giới hạn gì?**  
Số remote operations/connections/queue slots đồng thời để một dependency không chiếm hết tài nguyên.

**16. Single-flight có loại bỏ retry budget không?**  
Không. Nó gom same-key concurrent work, nhưng unique tokens và multi-pod traffic vẫn cần budget.

**17. Waiter timeout có được cancel shared future không?**  
Không mặc định. Một waiter không sở hữu công việc mà nhiều requests đang chờ.

**18. Vì sao không áp một retry decorator cho mọi POST?**  
Introspection POST là query; token endpoint POST có thể issue/consume/rotate credentials và side effects.

**19. Refresh token rotation làm blind retry nguy hiểm thế nào?**  
Refresh token cũ có thể đã được consume; retry có thể bị phát hiện reuse và revoke family.

**20. Client có thể dùng gì để tránh 20 refresh calls song song?**  
Client-side single-flight refresh theo session/grant và atomic token-pair persistence.

**21. Mesh retry có thể gây gì?**  
Nhân outbound attempts với retry ở gateway/RS SDK và làm AS overload nhanh hơn.

**22. Khi nào không nên retry malformed JSON?**  
Khi đó là protocol/contract error; retry thường không sửa được và che lỗi triển khai.

**23. Có nên retry TLS hostname mismatch?**  
Không. Đây là trust failure cần dừng và sửa cấu hình/chứng chỉ.

**24. Retry ratio cao có luôn là sự cố không?**  
Cần xem volume, baseline, status và latency; ratio cao trên traffic thấp có thể nhỏ, nhưng ratio tăng kéo dài là tín hiệu đáng điều tra.

**25. Vì sao phải đo logical operations và HTTP attempts riêng?**  
Một operation có thể có nhiều attempts; chỉ đếm operations che retry amplification.

**26. Có nên log raw token để debug retries?**  
Không. Dùng correlation IDs, AS alias và safe error categories; redact bearer credentials.

**27. Có thể dùng cache stale vô hạn khi retry hết không?**  
Không. Chỉ dùng verified snapshot còn eligible theo expiry/revocation freshness policy; nếu không thì fail closed.

**28. Retry budget hết thì làm gì?**  
Stop outbound retries, record budget exhaustion và trả dependency-unavailable outcome; không tạo principal.

**29. Test retry storm cần workload nào?**  
Cả hot-token reuse và unique-token bursts, open-loop arrivals, AS 429/503/timeout và multiple pods.

**30. Quy tắc cốt lõi của retry an toàn là gì?**  
**Retry có điều kiện, có deadline, có cap và có budget; chỉ retry lỗi transient của operation có semantics cho phép, còn không có verified token result thì fail closed.**

## 44. Bài thực hành theo cấp độ

### 44.1. Lab A — Tái hiện retry vô hạn

Dựng fake AS trả HTTP 503 và một RS adapter có retry loop. Gửi một lượng request synthetic có kiểm soát; đo attempts, threads, pool pending và latency. Dừng test trước khi làm cạn môi trường dùng chung.

**Đầu ra:** Baseline retry storm và biểu đồ attempts per logical operation.

### 44.2. Lab B — Bounded retry executor

Viết helper với max attempts, overall deadline, per-attempt timeout, exponential backoff/full jitter và retry classifier. Test AS 503 rồi success, always 503, active=false và non-retryable errors.

**Đầu ra:** Unit tests chứng minh exact outbound attempts và deadline.

### 44.3. Lab C — Retry-After parser

Test delay-seconds, HTTP-date, malformed value, negative/oversized delay và clock skew. Dùng fake monotonic clock để assert retry không vượt overall deadline.

**Đầu ra:** Parser + policy tests.

### 44.4. Lab D — Retry budget

Dựng token bucket hoặc rolling-window budget cho một trusted AS alias. Tạo burst concurrent requests và assert aggregate retries không vượt budget; kiểm AS-B vẫn có budget độc lập.

**Đầu ra:** Concurrency tests và retry-budget dashboard.

### 44.5. Lab E — Circuit breaker và HALF_OPEN

Giả lập AS outage rồi phục hồi. Kiểm CLOSED→OPEN→HALF_OPEN→CLOSED, max probe calls và jitter giữa nhiều pods. Đếm AS calls trong recovery window.

**Đầu ra:** State-transition tests và recovery load report.

### 44.6. Lab F — Bulkhead và connection pool

Tạo nhiều unique-token requests đồng thời, giới hạn AS connections/leaders. Assert pending queue bounded, permit được release khi exception/timeout và requests fail closed khi capacity hết.

**Đầu ra:** Capacity test và resource-leak checks.

### 44.7. Lab G — Single-flight + retry

Gửi nhiều requests cùng token/trust context vào một pod khi cache miss. Leader gặp một transient 503 rồi success; waiters chỉ join leader, không tự retry. Sau đó thử nhiều unique tokens và nhiều pods.

**Đầu ra:** Leader/waiter/HTTP-attempt counts và trust-context isolation tests.

### 44.8. Lab H — AS caller 401 khác token inactive

Fake AS trả HTTP 401 khi RS Client secret sai và HTTP 200 active=false cho token inactive. Assert caller failure dừng retry/alert config, inactive token reject một attempt và không negative-cache AS outage.

**Đầu ra:** Error-classification integration tests.

### 44.9. Lab I — Refresh-token rotation ambiguity

Fake token endpoint commit rotation R1→R2 rồi drop response. Client không retry R1 mù; áp provider recovery contract hoặc re-auth. Gửi 20 parallel API 401 và assert một refresh coordinator.

**Đầu ra:** Refresh concurrency/reuse regression tests.

### 44.10. Lab J — Service mesh retry inventory

Bật tracing cho gateway, mesh và RS HTTP client. Cấu hình thử các retry layers chồng nhau; đo actual wire attempts, sau đó chỉ định một retry owner và so sánh.

**Đầu ra:** Retry ownership matrix và upper-bound verification.

### 44.11. Lab K — Prometheus dashboard

Export logical operations, HTTP attempts, retries, retry ratio, attempts/operation, p99, budget rejections và breaker state. Kiểm label cardinality và không có raw token/HMAC digest.

**Đầu ra:** Dashboard/alerts cho retry storm.

### 44.12. Lab L — Chaos game day

Mô phỏng AS 429/503/timeout, caller secret mismatch, network reset, cache cold start và recovery. Chạy open-loop workload với hot/unique token mix; áp runbook, canary và security probes.

**Đầu ra:** Incident report có attempts, p99, RPO/SLO impact, fail-closed proof và regression tests.

## 45. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection request/response và active token semantics.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): invalid_token, insufficient_scope và Bearer challenge.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization code, client credentials, refresh grant và token endpoint.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint và lifecycle.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): refresh-token rotation, replay và modern OAuth security.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP method semantics, Retry-After và status handling.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): HTTP 429 Too Many Requests.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication và certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained proof và replay protection.
- [Spring Security Reference — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): OpaqueTokenIntrospector và resource server setup.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): SecurityFilterChain và authentication filter flow.
- [Resilience4j Retry Documentation](https://resilience4j.readme.io/docs/retry): retry configuration, interval functions và exception predicates.
- [Resilience4j CircuitBreaker Documentation](https://resilience4j.readme.io/docs/circuitbreaker): CLOSED/OPEN/HALF_OPEN behavior.
- [Resilience4j Bulkhead Documentation](https://resilience4j.readme.io/docs/bulkhead): semaphore/thread-pool isolation.
- [Java SE — CompletableFuture](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html): asynchronous completion/cancellation semantics.
- [Java SE — Semaphore](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Semaphore.html): bounded concurrency and permits.
- [Java SE — System.nanoTime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime()): monotonic elapsed-time measurement.
- [Prometheus Documentation — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): latency distributions and cross-instance quantiles.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoid logging secrets and sensitive credentials.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle and rotation.

**Ghi chú triển khai:** Các max attempts, timeouts, backoff, budget percentages và meter names trong bài là ví dụ application policy, không phải chuẩn OAuth. Java/Spring snippets là sketch cần đối chiếu version, typed exception mapping và HTTP client timeout enforcement. Không có một con số retry phù hợp mọi hệ thống; chọn theo AS capacity, request SLO, region latency, grant semantics và security risk. Bài chưa được chạy build/test trên repository.

## 46. Kết luận: retry hữu hạn bảo vệ cả AS lẫn RS

Trong hệ thống OAuth 2.0 opaque access token, RS cần gọi AS introspection để có verified token state. Retry có thể xử lý một số lỗi transient, nhưng **retry không giới hạn** sẽ khuếch đại sự cố và giữ cạn tài nguyên đúng lúc AS cần được bảo vệ.

1. **Phân loại trước khi retry:** active=false, wrong audience, insufficient scope, AS caller 401/403, TLS và protocol errors không phải transient token lookup failures.
2. **Giới hạn mỗi operation:** max attempts, per-attempt timeout và overall deadline; không bắt đầu attempt khi hết thời gian.
3. **Giãn attempts:** exponential backoff, jitter và Retry-After; nhưng các kỹ thuật này không thay retry cap.
4. **Giới hạn aggregate load:** retry budget, circuit breaker, bulkhead, rate limit và single-flight.
5. **Đặt policy đúng tầng:** introspection POST khác token issuance/refresh POST; mesh/gateway/SDK không được retry chồng không kiểm soát.
6. **Bảo vệ refresh rotation:** Client-side single-flight và provider recovery contract; không retry refresh token cũ mù quáng.
7. **Giữ error semantics:** AS unavailable là dependency failure, không giả token inactive/active; protected request không có verified evidence phải fail closed.
8. **Đo đúng:** logical operations, HTTP attempts, retry ratio, attempts/operation, deadline exhaustion, budget rejection và p95/p99.
9. **Diễn tập:** hot/unique-token bursts, AS 429/503, caller credential mismatch, response loss và recovery storm.
10. **Không lộ credentials:** redact bearer tokens, refresh tokens, client secrets và sensitive AS response khỏi logs/metrics.

**Retry an toàn là retry có lý do, có giới hạn và có ngân sách. Khi operation không thể hoàn tất trong deadline hoặc không còn retry budget, hãy dừng outbound work và fail closed thay vì tiếp tục thử mãi.**
