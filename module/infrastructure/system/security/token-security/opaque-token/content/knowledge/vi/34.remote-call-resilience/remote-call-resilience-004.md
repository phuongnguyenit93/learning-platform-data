# Retry introspection trong Remote call resilience của OAuth 2.0 opaque token

Một **Resource Server (RS)** nhận opaque access token qua `Authorization: Bearer ...` và cần xác minh trạng thái token với **Authorization Server (AS)**. Theo **RFC 7662 — OAuth 2.0 Token Introspection**, RS thường gửi **HTTPS POST** tới introspection endpoint và đọc trường `active`, `scope`, `aud`, `exp` cùng metadata liên quan. Nhưng điều gì xảy ra khi kết nối bị timeout, AS trả `503 Service Unavailable`, hoặc AS áp rate limit `429 Too Many Requests`?

**Retry introspection** là cơ chế **thử lại một yêu cầu xác minh token khi lỗi thực sự có khả năng tạm thời**. Nó giúp cải thiện tính sẵn sàng trong một số sự cố ngắn, nhưng nếu thiết kế sai sẽ biến một hệ thống xác thực chậm thành **introspection storm**, làm tăng tải AS, kéo dài tail latency, che khuất lỗi credential, hoặc nguy hiểm nhất là tạo đường **fail open**.

Bài **“Retry introspection”** thuộc chương **Remote call resilience**, mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Bài kết nối HTTP/retry semantics, Spring Boot/Spring Security WebFlux và MVC, Reactor retry/backoff, per-request deadline, caching/revocation, fail closed, scope/audience, monitoring và kiểm thử với mock AS. Phạm vi trọng tâm là **opaque access token**; JWT chỉ được so sánh khi giúp làm rõ dependency. Ví dụ dùng **Spring Boot 3.x / Spring Security 6.x**, Java 17+ và RFC; kiểm tra API chính xác của dependency version trước triển khai.

> **Quy tắc vàng:** **Retry không được tạo quyền truy cập**. Nó chỉ cho RS thêm một số cơ hội hữu hạn để lấy **phản hồi introspection đáng tin**. Nếu không thể xác minh token bằng cache còn hiệu lực đúng chính sách hoặc AS, RS **không được suy đoán `active:true`**. HTTP 200 + `active:false` là kết luận token không hợp lệ, **không phải lỗi mạng cần retry**.

## 1. Bối cảnh: AS nằm trên đường xác thực

Luồng thông thường:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / BFF
    participant RS as Resource Server
    participant A as Authorization Server
    participant D as Orders Domain Service
    C->>RS: GET /api/orders/ord-123<br/>Authorization: Bearer T
    RS->>A: POST /introspect<br/>token=T + RS caller authentication
    A-->>RS: HTTP 200 {"active":true, "scope":"orders.read", ...}
    RS->>RS: Kiểm tra active / audience / expiry / scope
    RS->>D: Principal đã xác minh + action
    D->>D: Kiểm tra tenant / owner / ACL
    D-->>C: 200 hoặc 403/404
```

Khi RS **không có cached metadata hợp lệ**, bước RS → AS là dependency **đồng bộ theo quyết định xác thực**, dù HTTP được thực hiện bằng reactive client. Một network call chậm có thể làm cả request API chậm.

### 1.1. Opaque token và JWT có dependency khác nhau

| Tính chất | Opaque token với introspection | JWT xác minh cục bộ |
| --- | --- | --- |
| RS nhận được | Chuỗi không tự mang claims có thể tin cậy | Token chứa claims và chữ ký |
| Nguồn xác minh chính | AS introspection/trusted token store | Verify chữ ký và claims |
| Mất kết nối AS | Cache miss có thể không xác minh được | Nếu đã có key, vẫn có thể verify offline |
| Revocation trước expiration | AS có thể báo inactive ở lần truy vấn mới | Signature verification offline không tự biết revoke |
| Retry cho từng token | Có thể khi network/AS lỗi tạm thời | Không có introspection call mặc định |
| Nguy cơ cache stale | `active:true` có thể cũ sau revoke | Claims vẫn hợp lệ đến exp nếu không có revoke state bổ sung |

**Không đổi từ opaque sang JWT chỉ để bỏ xử lý retry** mà chưa đánh giá yêu cầu revoke, sender constraint, audience và độ trễ.

### 1.2. Retry ở layer nào?

Có thể có retry tại nhiều nơi:

```text
Client SDK
    -> API gateway
       -> Spring Resource Server
          -> HTTP/WebClient to AS
             -> AS gateway
                -> token store
```

Nếu mỗi tầng tự retry nhiều lần, tổng số lời gọi có thể tăng theo cấp số nhân. Ví dụ **RS retry 2 lần, proxy cũng retry 2 lần**, một inbound introspection request ở RS có thể thành **tối đa 3 × 3 = 9 HTTP attempts** ở downstream, tùy thực tế timeout/proxy behavior.

**Cần quy định một tầng chịu trách nhiệm retry chính**, hoặc phân chia budgets rõ ràng. Không để gateway, service mesh, WebClient và Reactor cùng retry vô kiểm soát.

## 2. Retry là gì và không phải là gì?

**Retry**: thực hiện lại cùng một yêu cầu introspection khi lần trước **không cho kết quả xác minh tin cậy** vì lỗi được phân loại là tạm thời.

**Không phải retry**:

- Thử lại để biến token inactive thành active.
- Đổi issuer URL theo input client cho đến khi có AS trả active.
- Bỏ lỗi TLS certificate verification.
- Dùng secret admin hoặc caller credential khác khi AS trả 401.
- Chuyển sang token cache đã hết hạn.
- Tạo principal giả khi AS outage.
- Refresh access token hộ OAuth client tại Resource Server.
- Gửi lại **POST business operation** của client chỉ vì introspection lỗi.

### 2.1. So sánh phản hồi

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**Không retry** vì AS đã trả lời về **token state**.

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 1
```

Đây có thể là **lỗi AS tạm thời**. RS có thể retry nếu còn total deadline, retry budget, và AS policy cho phép.

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

Đây có thể là **caller authentication failure của RS đối với AS**; retry cùng client ID/secret thường chỉ tăng tải và che nguyên nhân. Phải phân biệt với HTTP 401 RS trả cho client khi Bearer token không hợp lệ.

### 2.2. Xác minh caller khác xác minh token

| Thông tin | Nằm ở đâu? | Mục đích |
| --- | --- | --- |
| `Authorization: Bearer T` | Client → RS | Trình access token T |
| `token=T` | Form body RS → AS | Token cần introspect |
| `Authorization: Basic ...` | RS → AS | Xác thực RS caller |
| `active: true/false` | AS → RS | Trạng thái token |
| `scope`, `aud`, `exp` | AS → RS | Metadata cần được RS kiểm tra |

Nếu Basic credential của RS sai, **retry cùng credential không sửa được lỗi**; cần rotation/config/AS registration. Nếu Bearer token của user bị revoke, **không retry để cố tìm một response active**.

## 3. RFC 7662: ngữ nghĩa của request introspection

Request mẫu:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <ORDERS_RS_INTROSPECTION_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_EXAMPLE_TOKEN&token_type_hint=access_token
```

- `POST`: phương thức được RFC 7662 quy định.
- `application/x-www-form-urlencoded`: định dạng form body.
- `token`: parameter bắt buộc.
- `token_type_hint`: tùy chọn, không phải bằng chứng token type.
- HTTP Basic chỉ là **một cơ chế caller authentication**; AS có thể yêu cầu phương thức khác.
- Endpoint phải là **trusted HTTPS URL**, không do client khai.

### 3.1. POST introspection có được retry không?

**HTTP POST không được mặc định coi là idempotent ở tầng HTTP nói chung.** Tuy nhiên, introspection theo mục đích chuẩn là **truy vấn trạng thái token**, không phải lệnh thay đổi nghiệp vụ. Trong một AS tuân thủ contract và hỗ trợ retry, việc lặp lại truy vấn có thể chấp nhận được về mặt dữ liệu.

Vẫn cần đánh giá:

1. AS có side effects như audit records, throttling counters, quota charging không?
2. Lần truy vấn thứ hai có thể xảy ra sau khi token đã revoke hoặc hết hạn không?
3. Client authentication có nonce/one-time assertion nào phải tạo mới mỗi attempt không?
4. Proxy có retry thêm lần nữa không?
5. AS có nêu giới hạn số lần hoặc `Retry-After` không?
6. Có bảo đảm request được thực thi lại nguyên vẹn, đúng issuer/credential không?

**Một POST introspection lặp lại có thể cho kết quả khác do token state thay đổi theo thời gian; đó là điều bình thường.** Không cố ép response mới giống response cũ hoặc “lấy active=true của một lần bất kỳ”.

### 3.2. Retry phải xây dựng request mới an toàn

Với HTTP client reactive, mỗi subscription/retry có thể tạo lại network call. Cần:

- Form-encode lại **đúng token**.
- Không gửi token dưới dạng URL query.
- Xác thực RS caller đúng phương thức, đúng secret version.
- Không gửi credential đến redirect host lạ.
- Không lưu/log raw token giữa attempts.
- Không tự dùng cache của một token/issuer khác.
- Không tạo ra side-effect business operation vì retry introspection chỉ là **truy vấn xác thực**.

## 4. Phân loại lỗi: quyết định quan trọng nhất

**Không retry dựa trên mọi Exception.** Trước tiên phải phân biệt **token state**, **caller auth/config**, **network/transient AS availability** và **trust/protocol failure**.

### 4.1. Bảng chính sách retry

| Tình huống | Retry? | Lý do và xử lý |
| --- | --- | --- |
| HTTP 200 + `active:true` | **Không** | Có kết quả; tiếp tục validation/policy |
| HTTP 200 + `active:false` | **Không** | AS xác nhận token inactive |
| HTTP 200 + `active:"true"` | **Không** | Sai kiểu JSON, protocol error |
| HTTP 200 thiếu `active` | **Không** | Invalid response contract |
| HTTP 200 + sai `aud` | **Không** | Token không dành cho RS |
| HTTP 200 + thiếu scope | **Không** | Authorization deny, không phải transient |
| HTTP 400 `invalid_request` | **Không** | Request form/contract lỗi |
| HTTP 401 tại AS | **Không** | Caller RS auth thất bại |
| HTTP 403 tại AS | **Không** | Caller RS không đủ quyền introspect |
| HTTP 404 endpoint không tồn tại | **Không mặc định** | Thường cấu hình URI sai |
| HTTP 408 | **Có thể** | Timeout; chỉ với policy và deadline |
| HTTP 409 | **Không mặc định** | Phụ thuộc contract extension |
| HTTP 429 | **Có điều kiện** | Tôn trọng `Retry-After` và budget |
| HTTP 500 | **Có điều kiện** | Tạm thời nếu AS contract cho phép |
| HTTP 502 | **Có điều kiện** | Gateway upstream lỗi |
| HTTP 503 | **Có điều kiện** | AS unavailable |
| HTTP 504 | **Có điều kiện** | Gateway timeout |
| Network connection reset | **Có điều kiện** | Có thể transient, phải phân loại nguyên nhân |
| Connect timeout | **Có điều kiện** | Có thể temporary |
| Read/response timeout | **Có điều kiện** | Có thể temporary, total deadline quan trọng |
| DNS NXDOMAIN/hostname sai | **Không mặc định** | Có thể cấu hình/trust lỗi lâu dài |
| TLS invalid certificate/hostname | **Không** | Trust/security failure |
| SSL handshake auth failure | **Không** | Credential/mTLS/trust issue |
| Body JSON malformed | **Không mặc định** | Protocol/data issue, retry không đảm bảo |
| DPoP/mTLS holder proof sai | **Không** | Sender binding failure |
| Token `exp` đã qua | **Không** | Không cấp quyền |
| Revoke/authoritative deny | **Không** | Dấu hiệu token đã bị chặn |

### 4.2. Cẩn thận với `WebClientRequestException`

Một client có thể gom nhiều nguyên nhân khác nhau vào một exception bao bọc:

```text
WebClientRequestException
  -> ConnectException
  -> SocketTimeoutException
  -> SSLHandshakeException
  -> UnknownHostException
  -> ...
```

**Không viết** `retryWhen(...filter(WebClientRequestException.class::isInstance))` mà không phân biệt nguyên nhân, vì **TLS certificate mismatch** có thể bị xem như “network error” và bị retry không cần thiết.

Nên có một **error classifier** kiểm tra:

- HTTP response status, nếu có.
- Root cause được allowlist là tạm thời.
- Trường hợp timeout do deadline của **chính inbound API request** đã hết thì **không cố retry tiếp**.
- Trust failures có loại riêng, không retry.
- AS caller auth/config failures có loại riêng, không retry.

### 4.3. Không suy token revoked từ AS 401

```mermaid
flowchart TD
    A["AS response hoặc transport result"] --> B{"Nhận HTTP 200 + JSON?"}
    B -->|Có| C{"active đúng kiểu boolean true?"}
    C -->|Có| D["Kiểm tra aud/scope/exp và domain policy"]
    C -->|Không| X["DENY token; KHÔNG retry"]
    B -->|Không| E{"HTTP 400/401/403 hoặc trust error?"}
    E -->|Có| F["KHÔNG retry; báo lỗi cấu hình/quyền"]
    E -->|Không| G{"Transient 429/5xx/timeout phù hợp?"}
    G -->|Không| H["KHÔNG retry; fail closed"]
    G -->|Có| I{"Còn deadline, quota và retry budget?"}
    I -->|Không| J["Fail closed / dependency error"]
    I -->|Có| K["Backoff + jitter / Retry-After"]
    K --> L["Tạo lại POST tới AS đáng tin"]
    L --> A
```

Cần bảo đảm vòng retry **hữu hạn**, được giới hạn cả **số attempts** lẫn **thời gian**.

## 5. Retry chỉ là một thành phần của resilience

Một cơ chế bền vững thường cần phối hợp:

| Thành phần | Mục tiêu | Tránh |
| --- | --- | --- |
| Timeout | Giới hạn thời gian chờ AS | Thread/connection treo vô hạn |
| Retry có điều kiện | Vượt qua lỗi ngắn | Retry lỗi 401/active:false |
| Exponential backoff | Giảm tần suất tái gọi AS | Request storm |
| Jitter | Tránh nhiều replica retry đồng thời | Thundering herd |
| Total deadline | Không vượt ngân sách của API request | Latency kéo dài nhiều giây |
| Retry budget | Giới hạn lưu lượng sinh thêm | Amplification khi AS outage |
| Bulkhead | Cách ly AS dependency khỏi tài nguyên chung | Cạn event loop/worker pool |
| Rate limit | Giảm token spraying | Caller tùy ý gây QPS lớn |
| Circuit breaker | Dừng gọi khi dependency lỗi kéo dài | Retry vô ích |
| Cache TTL hữu hạn | Giảm số cache misses | Stale active sau revoke |
| Deny overlay/invalidation | Đáp ứng revoke-to-deny SLO | Token đã revoke vẫn được ALLOW |
| Metrics/runbook | Phân biệt token invalid với outage | Điều tra nhầm hoặc log secret |

**Không thành phần nào được biến “chưa xác minh được token” thành “token có quyền”**.

## 6. Số lần thử và công thức khuếch đại tải

Giả sử Spring RS cấu hình **2 retries**. Trong nhiều API retry, con số này nghĩa là:

```text
Initial attempt: 1
Retry attempts: 2
Maximum total attempts: 3
```

Không nhầm `maxAttempts=3` với `maxRetries=3` nếu thư viện dùng khái niệm khác.

### 6.1. Khi AS lỗi hoàn toàn

Với 1.000 cache misses mỗi giây, **3 attempts mỗi miss** có thể tạo:

```text
1,000 inbound introspection needs / sec
  × 3 total attempts
  = up to 3,000 outbound AS calls / sec
```

Đây là upper bound đơn giản nếu không có circuit breaker, cancellation, retry budget và thời gian chờ; **không phải số liệu hiệu năng thực**. Trong sự cố, thêm retries có thể khiến AS phục hồi chậm hơn.

### 6.2. Khi lỗi độc lập theo mỗi attempt

Giả sử xác suất thành công mỗi attempt là 20%, một retry policy tối đa 3 attempts tạo số attempts kỳ vọng:

\[
E[N] = 1 + (1-0.2) + (1-0.2)^2 = 2.44.
\]

Với 1.000 requests/giây cần AS, kỳ vọng khoảng 2.440 attempts/giây trong mô hình đơn giản này. **Mô hình độc lập không đúng hoàn toàn cho outage thực tế**: các attempts có thể lỗi tương quan do cùng AS/region/network.

### 6.3. Retry ở nhiều tầng gây nhân tải

```text
RS HTTP client:    3 attempts
Gateway to AS:     2 attempts per RS attempt

Potential calls at AS edge:
    3 × 2 = 6
```

Cần kiểm soát **end-to-end total attempts**, không chỉ cấu hình từng library. Tốt nhất có **retry owner** rõ ràng; tránh service mesh retry tự động mọi POST và WebClient lại retry.

## 7. Exponential backoff và jitter

Một chính sách minh họa:

```text
retryNumber = 1, 2, ...

baseDelay = 100 ms
maxBackoff = 400 ms

nominalDelay = min(
    maxBackoff,
    baseDelay × 2^(retryNumber - 1)
)

actualDelay = jitter(nominalDelay)
```

Ví dụ với **full jitter**:

```text
retry 1 nominal 100 ms -> random from 0 to 100 ms
retry 2 nominal 200 ms -> random from 0 to 200 ms
```

Đây là **một chiến lược jitter**, không phải khẳng định Reactor `Retry.backoff(...).jitter(0.5)` triển khai đúng phân phối full jitter như ví dụ. Mỗi thư viện có semantics khác nhau; cần xem docs/version.

### 7.1. Vì sao cần jitter?

Nếu 100 RS replicas đều gặp AS `503` ở cùng thời điểm và đồng loạt retry sau 100 ms:

```mermaid
flowchart LR
    A["AS 503 at T0"] --> B["100 replicas schedule retry +100ms"]
    B --> C["Burst 100 POST /introspect at T0+100ms"]
    C --> D["AS vẫn quá tải"]
```

Khi retry có jitter, các attempts trải ra nhiều thời điểm hơn, giảm **đỉnh đồng bộ**. Jitter **không làm tổng tải biến mất**, nên vẫn cần **retry budget**.

### 7.2. Backoff không được vượt deadline

Nếu request còn 60 ms ngân sách mà backoff tiếp theo cần 200 ms, **không retry**. Không ngủ đến khi hết deadline chỉ để ghi “đã thử” rồi mới fail.

## 8. Total deadline: bộ giới hạn quan trọng nhất

Có nhiều timeout khác nhau:

- **Connect timeout:** thiết lập TCP/TLS/proxy connection.
- **Response/read timeout:** chờ data từ AS.
- **Pool acquisition timeout:** chờ connection trống.
- **Per-attempt timeout:** một lần introspection.
- **Retry backoff delay:** thời gian giữa attempts.
- **Overall deadline:** toàn bộ auth validation từ lúc nhận request.

### 8.1. Công thức ngân sách

Ví dụ minh họa:

```text
API total request deadline:        1,500 ms
Non-auth business reserve:           600 ms
Introspection total budget:          700 ms
Other margin:                        200 ms
```

Một retry policy phải đáp ứng:

\[
\sum_{i=1}^{n} t_{\text{attempt},i}
+
\sum_{i=1}^{n-1} t_{\text{backoff},i}
\leq
D_{\text{introspection}}
\]

với `D_introspection` là tổng ngân sách dành cho introspection. Nếu request đã bị client hủy hoặc gateway deadline hết, dừng retries.

### 8.2. Giới hạn trên về thời gian

Giả sử:

```text
Attempt 1 timeout 200 ms
Backoff 100 ms
Attempt 2 timeout 200 ms
Backoff 200 ms
Attempt 3 timeout 200 ms

Potential elapsed: 900 ms
```

Nếu `D_introspection=700 ms`, attempt cuối không thể được cấp toàn bộ 200 ms. Phải **cắt theo remaining deadline** hoặc không bắt đầu retry. Trong reactive pipeline, đặt `timeout(totalBudget)` **bên ngoài toàn bộ retry chain**; đồng thời cấu hình transport/per-attempt timeouts cho HTTP client.

### 8.3. Retry sau client disconnect?

Với Reactor/WebFlux, cancellation của upstream subscriber có thể lan xuống network publisher. Không nên detach introspection call bằng `subscribe()` thủ công rồi tiếp tục retry sau khi request client đã hủy, trừ một nghiệp vụ audit riêng có lý do và budget. Đặc biệt không giữ raw bearer token trong một background queue chỉ để “retry xác thực sau”.

## 9. Spring Security: lớp nên gắn retry ở đâu?

Trong WebFlux, Spring Security sử dụng **`ReactiveOpaqueTokenIntrospector`**; trong servlet/MVC dùng **`OpaqueTokenIntrospector`**.

```text
Client / BFF
    -> Spring Security Bearer authentication
       -> Opaque token introspector
          -> HTTP client POST /introspect
             -> AS
```

Có hai hướng:

1. **Wrapper/decorator** quanh trusted introspector: retry **chỉ exception đã được phân loại transient**, không thay đổi token validation.
2. **Custom HTTP adapter**: phân loại HTTP statuses/network errors gần `WebClient`/`RestClient`, sau đó xử lý retry và JSON/claims validation.

**Ưu tiên built-in introspector** nếu AS RFC 7662 tiêu chuẩn và framework đáp ứng yêu cầu. Khi cần custom retry, phải kiểm tra built-in đã có timeout/retry hay transport wrapper nào chưa để tránh double retry.

### 9.1. Không đặt retry trong `BearerTokenResolver`

Resolver chỉ lấy Bearer token từ HTTP header. Nó **không sở hữu AS call**.

Sai:

```text
BearerTokenResolver.resolve(request):
    call AS with token
    retry until success
    return token

OpaqueTokenIntrospector.introspect(token):
    call AS again
```

Như vậy mỗi request có thể gọi AS hai lần, không quản lý tập trung errors/cache và khó chặn amplification. Giữ retry ở **introspection dependency boundary**.

### 9.2. Không retry business action của user

Nếu một POST `/api/orders` yêu cầu token validation, RS có thể retry **chỉ POST introspection** khi lỗi transient. **Không tự chạy lại tạo order**. Một nghiệp vụ ghi không idempotent cần idempotency key/transaction handling riêng; đừng nhầm với retry xác minh token.

## 10. WebFlux: Reactor Retry.backoff có điều kiện

Ví dụ một **decorator** quanh `ReactiveOpaqueTokenIntrospector`. Điều kiện quan trọng: **delegate phải phân biệt rõ retryable AS transport failure với token-invalid/trust/auth failure**.

### 10.1. Kiểu lỗi riêng

```java
package example.security;

/**
 * Chỉ tạo khi transport/classifier xác định lỗi AS là tạm thời:
 * ví dụ HTTP 429/502/503/504, connect/response timeout được cho phép.
 * Không dùng cho active:false, AS caller 401/403 hoặc lỗi TLS trust.
 */
public final class RetryableIntrospectionException
        extends RuntimeException {

    public RetryableIntrospectionException(String safeMessage) {
        super(safeMessage);
    }

    public RetryableIntrospectionException(
            String safeMessage, Throwable cause
    ) {
        super(safeMessage, cause);
    }
}
```

**Không gán mọi `RuntimeException` là retryable.** AS caller auth failure, malformed JSON và scope/audience deny phải có lớp lỗi khác.

### 10.2. Decorator có deadline và backoff

```java
package example.security;

import java.time.Duration;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;

import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public final class RetryingReactiveOpaqueTokenIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    private final ReactiveOpaqueTokenIntrospector delegate;
    private final Duration totalBudget;

    public RetryingReactiveOpaqueTokenIntrospector(
            ReactiveOpaqueTokenIntrospector delegate,
            Duration totalBudget
    ) {
        this.delegate = delegate;
        this.totalBudget = totalBudget;
    }

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        // Mono.defer ensures delegate is re-invoked for each retry
        // if delegate.introspect() has non-deferred side effects.
        return Mono.defer(() -> delegate.introspect(token))
            .retryWhen(
                Retry.backoff(2, Duration.ofMillis(80))
                    .maxBackoff(Duration.ofMillis(250))
                    .jitter(0.5)
                    .filter(RetryableIntrospectionException.class::isInstance)
                    .onRetryExhaustedThrow((spec, signal) ->
                        signal.failure()
                    )
            )
            // Encompasses attempts and backoff delays.
            .timeout(totalBudget);
    }
}
```

Đọc đúng:

- `Retry.backoff(2, ...)` nghĩa là **tối đa 2 retry attempts**, không phải tổng 2 attempts.
- `.filter(...)` đảm bảo **chỉ** `RetryableIntrospectionException` được thử lại.
- `.maxBackoff(...)` và `.jitter(...)` giảm hiện tượng đồng loạt retry.
- `.timeout(totalBudget)` ở **sau `retryWhen`** để chặn tổng attempts/backoff.
- `Mono.defer(...)` giúp mỗi subscription/retry gọi lại delegate khi cần; delegate cũng nên trả **cold publisher**.
- `onRetryExhaustedThrow(...)` giữ lỗi gốc để tầng handling phân loại dependency thay vì một wrapper lỗi không rõ.
- Đoạn code **chưa có global retry budget/bulkhead**, nên **không dùng riêng decorator như đầy đủ production resilience**.
- `totalBudget` cần là giá trị cấu hình dương được validate ở startup; không nhận từ HTTP request do caller khai.
- Không log `token` trong `doOnError` hoặc retry signal hooks.

### 10.3. Vì sao không dùng `retry(3)`?

```java
// PHẢN VÍ DỤ:
return delegate.introspect(token).retry(3);
```

`retry(3)` có thể retry **mọi error signal** nếu không filter: token inactive, AS caller 401, wrong audience, JSON schema error hoặc TLS trust error. Ngoài ra không có backoff/jitter mặc định; trong outage, các attempts có thể đổ dồn tới AS.

### 10.4. Vì sao `onErrorResume(...allow...)` nguy hiểm?

```java
// PHẢN VÍ DỤ NGUY HIỂM:
return delegate.introspect(token)
    .onErrorResume(ex ->
        Mono.just(principalWithAdminAuthorities())
    );
```

AS không trả lời **không phải bằng chứng token active**. Chỉ được dùng **metadata cache hợp lệ đúng security policy**; nếu không, propagate error/fail closed.

### 10.5. Retry cần tổng deadline theo request context

Ví dụ decorator dùng `totalBudget` tĩnh. Trong hệ thống thật, inbound request/gateway có thể còn ít thời gian hơn. Dùng **effective deadline = min(configurationBudget, verifiedRemainingRequestBudget)**, không tin tùy ý `X-Deadline` do client khai. Cancellation, overall timeout và downstream call phải được kết nối chính xác.

## 11. Phân loại lỗi HTTP ở WebClient trước khi retry

Nếu viết custom WebClient adapter, **gán mã lỗi có ngữ nghĩa** ngay tại nơi nhìn thấy HTTP status.

### 11.1. Ví dụ classifier theo status

```java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.reactive.function.client.ClientResponse;
import reactor.core.publisher.Mono;

// Pseudocode gần API Spring WebClient:
// Các lớp exception cần được định nghĩa bởi ứng dụng.
Mono<? extends Throwable> classifyAsStatus(
        ClientResponse response
) {
    int status = response.statusCode().value();

    if (status == 429 || status == 502
            || status == 503 || status == 504) {
        return Mono.just(
            new RetryableIntrospectionException(
                "AS temporary HTTP failure: " + status
            )
        );
    }

    if (status == 400 || status == 401 || status == 403) {
        return Mono.just(
            new NonRetryableIntrospectionException(
                "AS request/client authentication failure: " + status
            )
        );
    }

    return Mono.just(
        new NonRetryableIntrospectionException(
            "AS returned unexpected HTTP status: " + status
        )
    );
}
```

Ở đây `NonRetryableIntrospectionException` là **application-defined type**, không có sẵn trong Spring. Ví dụ minh họa chỗ phân loại status, **chưa** phải class runnable độc lập, chưa xử lý HTTP 408/500 theo contract, không xét body/status header `Retry-After`.

### 11.2. Gắn vào `retrieve()`

```java
// Đặt tại nơi đã cấu hình trusted WebClient, Basic caller auth
// và body form-urlencoded đúng RFC 7662.
return webClient.post()
    .uri(trustedIntrospectionUri)
    .headers(h -> h.setBasicAuth(callerId, callerSecret))
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .accept(MediaType.APPLICATION_JSON)
    .body(BodyInserters.fromFormData("token", rawToken))
    .retrieve()
    .onStatus(
        HttpStatusCode::isError,
        this::classifyAsStatus
    )
    .bodyToMono(
        new ParameterizedTypeReference<Map<String, Object>>() {}
    );
```

**Đây chỉ là HTTP adapter outline**. Sau khi nhận JSON phải kiểm tra `active` boolean, audience, exp, scope, sender binding và policy. `setBasicAuth` cần kiểm tra chuẩn encoding client password với AS contract nếu ID/secret chứa special characters; production nên dùng helper/client auth implementation đúng OAuth `client_secret_basic`.

### 11.3. Đừng bỏ sót HTTP 500

Trong một số AS, `500` là lỗi tạm thời đáng retry. Classifier ở trên cố ý chỉ allowlist `429/502/503/504`: nếu contract cho phép `500`, thêm nó vào retry policy và test. **Không tự động coi mọi HTTP 5xx luôn an toàn để retry**, vì hệ thống có thể trả 501/505 do incompatibility hoặc misconfiguration.

### 11.4. Network exception classifier

Dùng một bảng quyết định rõ:

```text
Connect refused / connect timeout:
    retryable? -> yes if bounded and dependency policy allows

Read timeout / connection reset:
    retryable? -> yes if bounded and downstream is safe to repeat

SSLHandshakeException due to cert/trust:
    retryable? -> NO

Unverified hostname / wrong endpoint:
    retryable? -> NO

UnknownHostException:
    retryable? -> only if known transient DNS policy,
                  otherwise NO

Caller credential failure:
    retryable? -> NO
```

Implementation cần kiểm tra **cause chain** của HTTP client/connector đang dùng; không catch mọi IOException rồi gán tạm thời. Một lỗi TLS trust không được biến thành “thử host khác” hoặc tắt certificate verification.

### 11.5. HTTP 200 chưa phải kết quả hợp lệ

```json
{
  "active": false
}
```

Đây là token inactive, không retry. Nếu `active` missing, sai kiểu hoặc response không parse được, **không tạo principal**. Với malformed response, mặc định coi protocol error, không retry đến khi may mắn parse thành quyền có lợi.

## 12. Retry-After: tôn trọng yêu cầu giảm tải từ AS

Khi AS trả `429 Too Many Requests` hoặc `503 Service Unavailable`, có thể kèm header:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
```

Hoặc ngày HTTP:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
```

**`Retry-After` có thể là số giây không âm hoặc HTTP-date** theo HTTP semantics. Cần parse chặt, tránh overflow và chỉ nhận header từ **AS endpoint tin cậy**.

### 12.1. Không chờ khi hết deadline

Giả sử:

```text
Remaining introspection budget = 400 ms
AS Retry-After = 2 seconds

Decision:
  do not retry within this request
  fail closed / dependency unavailable
```

Retry-After **không cấp quyền bỏ qua xác minh**. Nó chỉ cho biết nên đợi trước khi **gọi lại**, nếu request còn hữu ích và policy cho phép.

### 12.2. Không tuân header vô hạn từ môi trường sai

Một hệ thống có thể đặt:

```text
Retry-After: 999999999999999
```

Phải giới hạn bằng `maxBackoff`, total deadline và policy, không giữ vô hạn một `Mono` authentication.

### 12.3. Kết hợp với jitter đúng hợp đồng

Nếu AS yêu cầu *không retry trước 2 giây*, không áp jitter khiến attempt tiếp theo xảy ra **sớm hơn 2 giây**. Có thể thêm jitter **không âm sau mốc sớm nhất** trong giới hạn deadline. Nếu deadline không cho phép thì không retry.

### 12.4. Shared rate limit và Retry-After

AS có thể rate limit theo `client_id` của RS. Một `Retry-After` áp dụng cho caller có thể liên quan nhiều requests đồng thời. Cân nhắc **per-caller shared cooldown** thay vì từng request tự retry và gây `429` liên tục.

## 13. Retry budget và token bucket

Một hệ thống có hàng nghìn concurrent requests không thể cho mọi request sử dụng 2 retries nếu AS đang gặp sự cố.

### 13.1. Per-request và global budget

**Per-request cap**:

```text
maxRetries = 2
totalIntrospectionTime <= 700 ms
```

**Global retry budget**:

```text
Allow retries only while retry tokens available.
Retry token budget refills at controlled rate.
Per-issuer / per-caller retry quota separate.
```

Một cách đặt budget là cho retry traffic chiếm **tỷ lệ nhỏ hơn lưu lượng attempt đầu**, hoặc dùng token bucket. Tỷ lệ và limit cần dựa vào AS capacity/SLO; không có tỷ lệ chuẩn duy nhất áp dụng mọi dịch vụ.

### 13.2. Pseudocode token bucket

```text
function canRetry(context):
    if context.error is not transient:
        return false

    if context.deadlineRemaining < minimumUsefulRetryTime:
        return false

    if context.retryCount >= configuredMaxRetries:
        return false

    if circuitBreaker.isOpen(context.issuer):
        return false

    if !retryTokenBucket.tryAcquire(context.issuer, context.caller):
        return false

    return true
```

Điểm quan trọng: **hết retry budget thì dừng retry**, không trở thành ALLOW.

### 13.3. Bounded per-issuer concurrency

Một AS yếu có thể phục hồi tốt hơn khi RS giới hạn:

- In-flight introspection.
- Pending queue size.
- Requests/s.
- Retries/s.
- Per-client/issuer fairness.
- Connection pool size.

Khi limit chạm ngưỡng, **fail fast** hoặc xử lý theo cache còn hiệu lực, không xếp hàng vô hạn rồi làm API timeout dây chuyền.

## 14. Circuit breaker: không phải quyền bỏ qua AS

**Circuit breaker** theo dõi dependency failures:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure threshold exceeded
    OPEN --> HALF_OPEN: Cooldown elapsed
    HALF_OPEN --> CLOSED: Probe calls succeed
    HALF_OPEN --> OPEN: Probe calls fail
```

- **CLOSED**: cho phép request tới AS, retry ngắn theo policy.
- **OPEN**: từ chối phần lớn calls đến AS để giảm tải, không ALLOW token chưa xác minh.
- **HALF_OPEN**: cho rất ít probe calls vào AS để kiểm tra phục hồi.

### 14.1. Chỉ count dependency failures

Một AS trả `active:false` là **trả lời đúng**, không phải dependency failure. Nếu circuit breaker count mọi invalid token là lỗi, attacker có thể gửi nhiều token giả để **mở circuit**, gây DoS cho user hợp lệ.

Nên tính:

```text
Dependency failure:
  AS 5xx/timeout/connection error selected by policy

Not dependency failure:
  active:false, invalid token, wrong audience, insufficient scope
```

### 14.2. HALF_OPEN cần chống thundering herd

Giới hạn số calls thử nghiệm/đồng thời, đừng cho mọi RS replicas cùng mở HALF_OPEN và gửi hàng nghìn POST lúc AS vừa hồi phục.

### 14.3. Circuit breaker và cache

Nếu circuit OPEN:

- Cached metadata còn hợp lệ theo TTL/revocation policy có thể được dùng khi security contract cho phép.
- Token không có cache hợp lệ **không được ALLOW**.
- Cache expired hoặc authoritative deny phải được tôn trọng.
- Không lấy trạng thái `active:true` gần nhất rồi cho phép vô thời hạn.

## 15. Cache introspection có thể giảm nhu cầu retry

Một RS có thể cache token metadata để giảm AS QPS. Điều này cũng làm giảm số cache misses cần retry, nhưng có **rủi ro stale allow sau revoke**.

### 15.1. Cấu trúc cache key

```text
tokenFingerprint = HMAC(secretCacheKey, rawOpaqueToken)

cacheKey = (
    trustedIssuer,
    resourceOrIntrospectionCallerContext,
    tokenFingerprint
)
```

Không dùng token prefix, `sub` hoặc plain access token làm metric label. Một subject có thể có nhiều token với scopes/expiration khác nhau.

### 15.2. TTL theo `exp`

```text
remaining = max(0, expUnixSeconds - nowUnixSeconds - skewMargin)

positiveCacheTtl = min(
    configuredMaxPositiveTtl,
    remaining
)
```

`exp` theo profile là Unix epoch seconds; không nhầm milliseconds. `exp` optional trong RFC 7662; khi thiếu, dùng TTL hữu hạn theo AS–RS contract hoặc không cache.

### 15.3. Retry và caching có hai loại thời hạn

```text
Request deadline:
   giới hạn bao lâu được chờ các attempts

Positive cache TTL:
   giới hạn bao lâu được coi một introspection result còn đủ mới
```

Không dùng request retry timeout làm TTL và ngược lại. **Một stale cached result không thành hợp lệ chỉ vì retry AS thất bại**.

### 15.4. Caching negative results

Có thể cache `active:false` trong TTL rất ngắn khi AS contract cho phép, để giảm token spraying. Nhưng cần cân nhắc lifecycle, khả năng trạng thái thay đổi, quota và memory cardinality.

**Không negative-cache lỗi AS 401/503 như token inactive**, vì caller credential rotation hoặc outage có thể ảnh hưởng toàn bộ token và không hề nói token bị revoke.

## 16. Retry và revocation: trạng thái có thể đổi giữa các lần gọi

Giả sử token T active tại thời điểm đầu:

```mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant AS as Authorization Server
    participant SOC as Revocation Controller

    RS->>AS: Introspect T attempt 1
    AS--xRS: Network timeout
    SOC->>AS: Revoke T
    AS->>AS: Commit T inactive
    RS->>RS: Backoff + retry budget check
    RS->>AS: Introspect T attempt 2
    AS-->>RS: HTTP 200 {"active":false}
    RS-->>RS: DENY; no more retries
```

**Retry là một truy vấn mới**, AS có thể phản ánh trạng thái mới. Không dùng kết quả “có lẽ active” của attempt trước vì attempt đó **không có response tin cậy**.

### 16.1. Active response đến muộn sau deny

```text
T0: attempt 1 reads T active=true at AS, response delayed.
T1: AS revokes T.
T2: RS receives trusted deny event version=42.
T3: old active=true response arrives.

Expected: authoritative deny still wins.
```

Nếu có cache/invalidation events, đảm bảo **deny marker mới thắng cached allow cũ**, kể cả khi retries làm các responses đến không đúng thứ tự.

### 16.2. Retry cùng token hay xin token mới?

**Resource Server** có trách nhiệm xác minh token đã được trình. Nó không tự thực hiện `refresh_token` grant hộ client khi AS trả `active:false`. Client/BFF có thể có cơ chế refresh token riêng, nhưng đó là **một nghiệp vụ khác**, không phải Retry introspection.

### 16.3. Token rotation không phải retry

Một access token T1 được rotate thành T2 (hoặc client refresh nhận T2) thì RS phải xác minh **token thực sự được trình trong request**. Không tự thay T1 bằng T2 từ một cache/context không có cơ sở.

### 16.4. AS revocation endpoint khác introspection

**RFC 7009** cung cấp cơ chế revoke, nhưng HTTP 200 từ revoke không bảo đảm mọi RS đã hết cache. Retry introspection có thể lấy trạng thái mới, nhưng **không thay invalidation architecture** khi yêu cầu revoke-to-deny gần thời gian thực.

## 17. Single-flight: gộp concurrent introspection của cùng token

Nếu 100 requests đồng thời dùng token T và cache miss, 100 calls tới AS có thể không cần thiết.

**Single-flight** gộp những công việc xác minh **đồng thời** của **cùng token và cùng trust context**, cho các waiter chia sẻ **một result**.

```mermaid
flowchart TD
    R1["Request 1: token T"] --> K["Same issuer/resource + token fingerprint"]
    R2["Request 2: token T"] --> K
    R3["Request 3: token T"] --> K
    K --> SF{"In-flight lookup?"}
    SF -->|Có| W["Join existing Mono/promise"]
    SF -->|Không| A["Start one introspection with bounded retry"]
    A --> W
    W --> V["Distribute verified result or failure"]
```

### 17.1. Single-flight không phải positive cache vô hạn

- **Single-flight** chỉ gộp **in-flight** công việc.
- **Positive cache** giữ metadata sau khi request hoàn tất, chịu TTL/revocation.
- **Retry** chỉ lặp lại outbound AS call khi transient.

Ba cơ chế nên có ownership rõ, tránh cache một `Mono` lỗi lâu dài.

### 17.2. Key phải đúng trust context

Không gộp:

- Token cùng string ở AS-A và AS-B.
- Cùng token string nhưng caller/resource permission khác.
- Token A và B cùng `sub`.
- Token đã authoritative denied với request chờ allow cũ.

### 17.3. Cần hạn chế memory

Attacker có thể gửi vô số random tokens khiến map in-flight không bao giờ co lại nếu logic cleanup lỗi. Phải có size cap, timeout, evict-on-terminal-signal và hạn rate. Không ghi raw token vào logs/cache diagnostics.

### 17.4. Cancellation semantics

Nếu một waiter hủy request, không nên mặc định hủy network call của tất cả waiters còn sống; nhưng nếu không ai còn chờ, có thể cancel theo policy. Một Reactor `Mono.cache()` có semantics lưu terminal signal, kể cả error; không áp dụng tùy tiện vào global map in-flight.

## 18. Retry token spraying: đối thủ dùng AS làm mục tiêu DoS

Một attacker có thể gửi:

```http
GET /api/orders HTTP/1.1
Authorization: Bearer random-token-0001
```

rồi thay token mỗi lần. Nếu mỗi token kích hoạt 3 AS attempts, attacker có thể khuếch đại tải.

### 18.1. Lớp bảo vệ trước introspection

- Giới hạn kích thước `Authorization` header/token tại ingress.
- Chỉ hỗ trợ Bearer token từ nguồn được cho phép.
- Reject malformed/duplicate credential transports.
- Rate limit request theo caller/IP/route/threat model.
- Giới hạn concurrency introspection.
- Circuit breaker theo AS dependency signals.
- Retry budget per issuer/caller.
- Không log raw tokens.
- Negative cache cực ngắn nếu AS profile cho phép.

**Không cố dự đoán opaque token hợp lệ từ prefix như `opq_`** nếu AS không cam kết format; token đúng có thể không có prefix.

### 18.2. Bảo vệ Redis/cache khỏi cardinality

Dùng bounded caches, TTL, token HMAC fingerprints và memory accounting. Một negative cache per random token cũng có thể bị lạm dụng để tăng memory. Không biến caching thành bề mặt DoS mới.

### 18.3. Throttling không được làm token hợp lệ hơn

Khi rate limiter/circuit breaker từ chối introspection, không được:

```text
return active = true "because AS too busy"
```

Đó là lỗi bảo mật. Giữ fail closed.

## 19. MVC/Servlet: retry khác WebFlux thế nào?

Trong Spring MVC (servlet), `OpaqueTokenIntrospector` đồng bộ:

```java
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

Trong WebFlux, `ReactiveOpaqueTokenIntrospector` trả `Mono`.

### 19.1. Synchronous decorator

Pseudocode:

```text
function introspect(rawToken):
    deadline = nowMonotonic() + totalBudget
    attempts = 0

    while attempts < maxTotalAttempts:
        attempts += 1
        try:
            return trustedDelegate.introspect(rawToken)
        catch error:
            classification = classify(error)

            if classification != TRANSIENT:
                throw error

            if attempts >= maxTotalAttempts:
                throw dependencyUnavailable

            delay = computeBoundedBackoffJitter(attempts)

            if nowMonotonic() + delay + minimumAttemptBudget > deadline:
                throw dependencyUnavailable

            sleepOnBoundedWorkerThread(delay)

    throw dependencyUnavailable
```

Đây là **pseudocode**, không phải Java chạy trực tiếp. Trong servlet:

- Không sleep/retry trong một thread pool không giới hạn.
- Giới hạn số blocked worker/connection.
- Có total timeout, per-call timeout và cancellation/interrupt handling theo library.
- Không retry exception generic từ parser/custom validator.
- Có retry budget toàn cục và circuit breaker.
- Nếu dùng Resilience4j/Spring Retry, lựa chọn API theo **phiên bản** và có integration tests.

### 19.2. Đừng gọi `block()` trong WebFlux

Sai:

```java
// PHẢN VÍ DỤ nếu chạy trên reactive event-loop:
Mono<OAuth2AuthenticatedPrincipal> mono = callAs(token);
return mono.block();
```

Gọi `block()` trên event loop làm mất lợi ích non-blocking, có thể dẫn đến blocked event loop và timeout dây chuyền. Ở MVC, việc dùng blocking code thuộc mô hình khác nhưng vẫn cần bounded latency và threads.

### 19.3. Synchronous retries có thể tăng thread occupancy

Mỗi attempt chờ AS + backoff có thể giữ một servlet worker. Nếu AS outage, hàng trăm workers có thể cùng chờ retries, làm hệ thống không còn thread để trả health/error responses. Dùng concurrency limits, circuit breaker và bounded retry.

## 20. Cấu hình Spring Boot mẫu

### 20.1. Auto-configuration opaque token

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

Các properties trên cấu hình introspection endpoint và caller auth trong Spring Boot support. **Chúng không tự bảo đảm một retry policy đúng** cho mọi Spring Security/HTTP client version.

### 20.2. Policy retry application-specific

```yaml
app:
  security:
    introspection:
      retry:
        enabled: true
        max-retries: 2
        min-backoff: 80ms
        max-backoff: 250ms
        jitter: 0.5
        total-budget: 700ms
      outbound:
        connect-timeout: 200ms
        response-timeout: 350ms
      limits:
        max-concurrent-calls: 100
        retry-budget-per-second: 20
```

**Đây là schema tự thiết kế cho ví dụ**, không phải chuẩn Spring Boot/Resilience4j properties. Muốn có hiệu lực, phải tạo `@ConfigurationProperties`, validate các giá trị và **wiring đúng HTTP client/introspector**. Những số trên là **minh họa**, không phải thông số khuyến nghị chung.

### 20.3. Không dùng retry policy động do caller quyết định

Sai:

```http
GET /api/orders HTTP/1.1
X-Retry-Count: 100
X-Retry-AS: https://untrusted.example
```

Không lấy `maxRetries`, AS endpoint hay Basic credential từ headers của client. Chỉ cấu hình trusted server-side hoặc từ control plane đã xác thực.

## 21. Gắn decorator vào Spring Security WebFlux

Ví dụ:

```java
package example.orders.security;

import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveApiSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http,
            ReactiveOpaqueTokenIntrospector retryingIntrospector
    ) {
        return http
            .authorizeExchange(ex -> ex
                .pathMatchers("/actuator/health").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(retryingIntrospector)
                )
            )
            .build();
    }

    // Construct the trusted delegate separately with:
    // trusted AS URI, caller authentication, WebClient transport
    // timeouts and safe error classification.
}
```

Cần một bean `ReactiveOpaqueTokenIntrospector` được tạo đúng, nhưng **đừng tự tạo recursive bean**:

```java
// PHẢN VÍ DỤ: bean có thể tự phụ thuộc chính nó.
@Bean
ReactiveOpaqueTokenIntrospector introspector(
        ReactiveOpaqueTokenIntrospector introspector) {
    return new RetryingReactiveOpaqueTokenIntrospector(
        introspector,
        Duration.ofMillis(700)
    );
}
```

Thay vào đó, tạo delegate rõ ràng bằng factory, tên bean/qualifier và wrapper riêng, hoặc cấu hình theo API của Spring Security version thực tế. Đảm bảo **một retry owner** và không quên AS Basic/mTLS/private-key JWT caller auth khi thay auto-configuration.

### 21.1. Scope không do retry quyết định

Nếu AS trả:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

Spring có thể ánh xạ scope thành `SCOPE_orders.read`. Retry decorator không được tự tạo `SCOPE_orders.write` hoặc `ROLE_ADMIN` để tăng khả năng thành công. **Chỉ được dùng metadata đã xác minh.**

### 21.2. Bổ sung audience validation

Chỉ có:

```java
.hasAuthority("SCOPE_orders.read")
```

là **chưa đủ** nếu token có `aud=https://api.billing.example`. Custom introspector/validator cần check expected audience và object permissions. Retry không làm mất/đổi yêu cầu này.

## 22. DPoP và mTLS: retry không bỏ qua sender constraint

Opaque token có thể là **sender-constrained token** theo DPoP hoặc mTLS.

### 22.1. DPoP

AS introspection có thể trả:

```json
{
  "active": true,
  "scope": "orders.read",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT"
  }
}
```

Resource Server phải kiểm tra DPoP proof của **request client→RS**: chữ ký, public JWK thumbprint, `htm`/`htu`, `ath`, `iat`/`jti`, nonce khi yêu cầu và replay store.

**Retry POST introspection RS→AS không xác minh DPoP proof hộ client**. Nếu token yêu cầu proof và request thiếu proof, phải từ chối dù AS response active.

### 22.2. mTLS certificate-bound access token

AS có thể trả:

```json
{
  "active": true,
  "cnf": {
    "x5t#S256": "BASE64URL_CERT_THUMBPRINT"
  }
}
```

RS phải kiểm tra certificate của **client→RS** đã được xác thực, không dùng certificate của **RS→AS** làm bằng chứng holder. Nếu TLS terminate ở gateway, verified certificate context phải đi qua trust boundary được bảo vệ.

### 22.3. Retry không sửa token binding lỗi

DPoP proof sai chữ ký, mTLS cert sai thumbprint, nonce expired hoặc `jti` replay là **authorization/authentication failure**, không phải AS transient error. Không retry introspection để cố làm token bound trở thành Bearer.

## 23. Fail closed và HTTP status trả về client

Khi mọi attempts thất bại, có các cách xử lý API response:

- **Token invalid/inactive**: thường `401 Unauthorized` với Bearer error `invalid_token`.
- **Token active nhưng thiếu scope**: thường `403 Forbidden`, có thể `insufficient_scope`.
- **AS unavailable/timeouts**: **không được ALLOW**; có thể trả `503 Service Unavailable` qua handler phù hợp để biểu đạt dependency failure.
- **AS caller secret sai/permission 403**: vấn đề vận hành tích hợp, **không** mặc định coi mọi token người dùng đã revoke.
- **Request malformed**: xử lý theo `invalid_request`/400 hoặc policy tương ứng.

### 23.1. 401 RS và 401 AS không giống nhau

```text
Client -> RS:
  Bearer token T

RS -> AS:
  Basic RS credential

AS -> RS:
  HTTP 401 because RS Basic credential invalid

RS -> Client:
  authentication not established;
  response depends on tested exception mapping
```

**Không retry AS 401** chỉ vì caller cuối cùng thấy HTTP 401. Cần phân loại **nguồn** 401.

### 23.2. Lỗi không được leak vào WWW-Authenticate

Không đưa vào response công khai:

```text
AS client_secret value
raw opaque access token
Authorization: Basic ...
stack trace with token form body
full introspection response containing PII
```

Có thể trả error code nội bộ đã được phê duyệt và `traceId`, nhưng không tiết lộ secrets.

### 23.3. Đừng map mọi lỗi thành `invalid_token`

Nếu AS outage bị thể hiện như mọi user token hết hạn, client có thể đăng nhập lại hàng loạt gây load OAuth/token endpoint, tạo vòng lặp tệ hơn. Tách observability và status khi kiến trúc cho phép, dù **security invariant** vẫn là không cấp quyền.

## 24. Observability: đo retries nhưng không log token

Metrics hữu ích:

| Metric | Ý nghĩa | Ghi chú |
| --- | --- | --- |
| `introspection_requests_total` | Số lần auth cần introspection | Phân biệt cache hit/miss |
| `introspection_attempts_total` | Tổng outbound attempts | Bao gồm retry |
| `introspection_retries_total` | Số retries đã kích hoạt | Labels: AS alias, reason category |
| `introspection_retry_exhausted_total` | Hết retries/deadline | Alert theo SLO |
| `introspection_duration_seconds` | End-to-end auth dependency latency | Histogram/P95/P99 |
| `introspection_as_http_status_total` | AS 2xx/4xx/5xx theo class | Không log raw response |
| `introspection_active_false_total` | Token state inactive | Không count là AS outage |
| `introspection_caller_auth_failures_total` | AS caller 401/403 | Cảnh báo rotation/registration |
| `introspection_circuit_open_total` | Circuit breaker open | Phân biệt AS degradation |
| `introspection_cache_hit_ratio` | Cache effectiveness | Gắn với revocation SLO |
| `revocation_to_deny_latency` | Thời gian RS ngừng chấp nhận token bị revoke | Security metric |

### 24.1. Labels không chứa token

Không sử dụng:

```text
token=<raw bearer token>
authorization=<Authorization header>
sub=<user email>
secret=<AS caller credential>
```

làm metric labels hoặc log fields. Những giá trị này tạo leak và high-cardinality problem. Dùng **issuer alias**, **resource alias**, **safe error category**, **retry attempt number** và **trace ID** theo policy.

### 24.2. Log thử lại an toàn

```json
{
  "operation": "oauth.introspection",
  "issuerAlias": "as-primary",
  "resource": "orders",
  "attempt": 2,
  "maxAttempts": 3,
  "failureCategory": "AS_TEMPORARY_UNAVAILABLE",
  "retryDecision": "BACKOFF",
  "delayMs": 119,
  "remainingBudgetMs": 380,
  "token": "REDACTED",
  "callerSecret": "REDACTED"
}
```

Số là minh họa. Nếu token reference cần tương quan, dùng **HMAC fingerprint** trong logs được bảo vệ, không dùng raw token hoặc unsalted hash yếu làm định danh công khai.

### 24.3. Phân biệt retries do client và server

Một OAuth client có thể retry request **GET API** vì thấy 503. RS lại retry introspection nhiều lần; monitoring phải tính tổng inbound client attempts và AS outbound attempts, tránh nhầm tăng QPS với số người dùng tăng.

### 24.4. Error logs phải redact cả trên failure path

Tránh HTTP wiretap/trace ghi:

- Inbound Bearer.
- Outbound Basic caller secret.
- Form `token=...`.
- JSON AS metadata chứa PII.
- mTLS private key/DPoP proof.

Lúc AS lỗi và debug được bật là thời điểm leak phổ biến. Redaction cần test ở **success và failure paths**.

## 25. SLA/SLO: độ tin cậy không chỉ là tỷ lệ 200

Một team có thể đo:

- **Authentication dependency availability**: % requests cần introspection nhận response trong budget.
- **Latency**: P95/P99 thời gian token validation.
- **Retry success**: % transient errors được khắc phục bằng retry.
- **Retry amplification ratio**: outbound attempts / introspection-needed requests.
- **Circuit open duration** và AS saturation.
- **Cache staleness risk** và revoke-to-deny SLO.
- **Fail-open incidents**: phải bằng 0 theo security policy.
- **Bad credential incidents**: số lần AS caller 401 sau rotation.

### 25.1. Retry thành công có thể vẫn không đáp ứng SLO

Nếu initial AS call mất 200 ms, backoff 300 ms và retry mất 400 ms, tổng 900 ms có thể vượt API latency SLO dù cuối cùng AS trả active. Cần cân bằng xác suất phục hồi với latency budget, không chỉ tối đa hóa success count.

### 25.2. Retry có thể giảm availability khi AS quá tải

Trong overload, tăng requests khiến queue time tăng, timeout tăng và retries tiếp tục tăng tải. **Circuit breaker, load shedding và retry budget** đôi khi cải thiện availability hơn là tăng số retries.

### 25.3. Tránh đánh đổi revoke correctness lấy availability

Một cache TTL quá dài có thể làm benchmark đẹp nhưng tăng khoảng thời gian chấp nhận token đã bị revoke. Tối ưu phải xét **security SLO**, không chỉ API p99.

## 26. Testing: unit, HTTP contract, resilience và end-to-end

Cần tách tầng:

1. **Unit test classifier:** lỗi nào retryable, lỗi nào không.
2. **Retry decorator test:** số attempts, backoff, overall deadline, cancellation.
3. **HTTP contract test:** WebClient/RestClient gửi đúng POST/form/caller auth.
4. **Reactive integration:** SecurityWebFilterChain + mock AS.
5. **Load/chaos tests:** AS slow/429/5xx, retry budgets, circuit breaker, rate limits.
6. **Revocation tests:** token active→revoke, cache invalidation, out-of-order response.

### 26.1. Test retry 503 rồi 200 active

```text
Given:
  attempt 1 -> AS HTTP 503
  attempt 2 -> AS HTTP 200 + active=true, correct aud/scope
When:
  RS introspects T
Then:
  exactly 2 AS requests
  non-zero backoff
  principal is based only on verified second response
  domain authorization still runs
```

### 26.2. Test active:false không retry

```text
Given:
  attempt 1 -> AS HTTP 200 {"active":false}
When:
  RS introspects T
Then:
  exactly 1 AS request
  token is DENIED
  retry metrics do not count this as AS outage
```

### 26.3. Test AS 401 caller auth

```text
Given:
  AS rejects introspection client secret with HTTP 401
When:
  RS introspects T
Then:
  no retry with same secret
  no authenticated principal
  caller-auth error metric/alert
  no secret/token in logs
```

### 26.4. Test backoff và deadline với virtual time

Reactor có `StepVerifier.withVirtualTime` cho các publisher/Retry sử dụng schedulers tương thích:

```java
// Cấu trúc minh họa, cần test setup/virtual scheduler đúng.
StepVerifier.withVirtualTime(
        () -> retryingIntrospector.introspect("opq_SYNTHETIC_T")
    )
    .thenAwait(Duration.ofMillis(500))
    .expectError()
    .verify();
```

**Không dùng chỉ đoạn code trên làm test đầy đủ**: phải kiểm tra số attempts, emitted error type, thời gian delay và subscription behavior. Với WebClient network thật, **virtual time không thay TCP timeout**; cần fake delegate hoặc mock server phù hợp.

### 26.5. Fake delegate đếm attempts

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger attempts = new AtomicInteger();

ReactiveOpaqueTokenIntrospector delegate = token ->
    Mono.defer(() -> {
        int n = attempts.incrementAndGet();

        if (n == 1) {
            return Mono.error(
                new RetryableIntrospectionException(
                    "Temporary AS outage"
                )
            );
        }

        return Mono.just(validTestPrincipal);
    });
```

`validTestPrincipal` là test fixture đã được tạo với scope/audience đúng. Kỳ vọng **2 calls**, không 3. Cần dùng assertions/StepVerifier trong test case đầy đủ.

### 26.6. Test cancellation

```text
Given:
  AS call is pending
  client cancels upstream request
When:
  Reactor subscription is cancelled
Then:
  no detached subscribe loop continues to retry
  outstanding resources are eventually released
```

### 26.7. Test load spike

Tạo 1.000 concurrent synthetic tokens, AS mock trả 503 trong một khoảng ngắn. Xác minh:

- Max concurrency không vượt cấu hình.
- Retry token bucket cắt tải theo policy.
- Circuit breaker OPEN sau dependency failure threshold.
- AS outbound QPS không khuếch đại vô kiểm soát.
- Error response không biến thành ALLOW.
- Logs không có raw credentials.

**Chạy load tests trên môi trường được phép**, không dùng AS production của bên thứ ba làm target thử tải.

## 27. Ma trận kiểm thử Retry introspection

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 01 | AS trả 200 + `active:true` | Không retry, tiếp tục aud/scope policy |
| 02 | AS trả 200 + `active:false` | Không retry, token deny |
| 03 | AS trả 200 + `active:"true"` | Không retry, reject malformed schema |
| 04 | AS trả 200 nhưng thiếu `active` | Fail closed, không retry mặc định |
| 05 | AS trả `scope` thiếu | Route cần scope deny, không retry |
| 06 | AS trả wrong audience | Deny, không retry |
| 07 | AS trả token hết `exp` | Deny, không retry |
| 08 | AS HTTP 400 malformed introspection form | Không retry |
| 09 | AS HTTP 401 caller secret sai | Không retry, alert credential |
| 10 | AS HTTP 403 caller thiếu quyền introspect | Không retry, alert policy |
| 11 | AS HTTP 404 endpoint sai | Không retry mặc định |
| 12 | AS HTTP 408 tạm thời | Retry có điều kiện/budget |
| 13 | AS HTTP 429 có Retry-After | Tôn trọng floor, budget và deadline |
| 14 | AS HTTP 429 Retry-After > deadline | Không chờ/retry; fail closed |
| 15 | AS HTTP 429 Retry-After HTTP-date hợp lệ | Parse date theo HTTP contract |
| 16 | Retry-After có số quá lớn | Cap/reject, không chờ vô hạn |
| 17 | Retry-After có giá trị âm/malformed | Safe policy không gây crash/busy-loop |
| 18 | AS HTTP 500 tạm thời theo contract | Bounded retry nếu policy cho phép |
| 19 | AS HTTP 501 không hỗ trợ | Không retry mặc định |
| 20 | AS HTTP 502 | Bounded retry |
| 21 | AS HTTP 503 | Bounded retry |
| 22 | AS HTTP 504 | Bounded retry |
| 23 | AS TCP connection refused | Retry nếu classifier cho phép |
| 24 | AS connection reset | Retry nếu contract/transport cho phép |
| 25 | Connect timeout | Bounded retry và total deadline |
| 26 | Read timeout | Bounded retry và total deadline |
| 27 | TLS invalid certificate | Không retry |
| 28 | TLS hostname mismatch | Không retry và không tắt TLS verification |
| 29 | AS mTLS caller certificate invalid | Không retry cùng cert |
| 30 | DNS hostname cấu hình sai | Không retry mặc định |
| 31 | AS response malformed JSON | Không tạo principal, không retry mặc định |
| 32 | AS response body quá lớn | Bound memory, không cấp quyền |
| 33 | `Retry.backoff(2)` | Tối đa 3 attempts, không phải 2 |
| 34 | Retry decorator filter transient exception | Chỉ đúng lỗi transient được retry |
| 35 | Delegate ném `BadOpaqueTokenException` | Không retry |
| 36 | Delegate ném generic RuntimeException | Không retry khi chưa phân loại |
| 37 | `WebClientRequestException` do TLS trust | Không retry chỉ vì class wrapper |
| 38 | `retry(3)` không filter lỗi | Regression test phát hiện |
| 39 | Mono.error AS 503 rồi 200 | Success dùng response đã verify |
| 40 | Mono.error AS 503 ba lần | Retry exhausted, fail closed |
| 41 | Timeout tổng nhỏ hơn một backoff | Không thực hiện retry vô ích |
| 42 | Backoff+jitter đồng bộ 100 replicas | Jitter phân tán attempts |
| 43 | AS outage 1000 RPS + 2 retries | Global budget hạn amplification |
| 44 | Gateway cũng retry toàn bộ POST | Phát hiện double retry |
| 45 | Circuit OPEN do AS 5xx | Không tạo allow principal |
| 46 | Circuit OPEN do `active:false` bất thường | Không count invalid token như dependency failure |
| 47 | HALF_OPEN nhiều replicas | Bounded probe concurrency |
| 48 | Retry budget hết | Fail closed |
| 49 | Token spraying tạo 10000 random tokens | Rate limit/concurrency bảo vệ AS |
| 50 | Client bỏ kết nối trước retry | Cancel/cleanup network publisher |
| 51 | Request A và B cùng token T | Single-flight nếu đúng context |
| 52 | Token T ở AS-A và AS-B | Không gộp single-flight/cache |
| 53 | Cùng token T nhưng caller resource khác | Không cross-context cache |
| 54 | In-flight map không xóa khi error | Test phát hiện memory leak |
| 55 | Mono cache lưu 503 error vô hạn | Test phát hiện |
| 56 | AS returned active=true cached quá exp | Từ chối stale |
| 57 | AS revoked T, cache vẫn active | Đo revoke-to-deny |
| 58 | Trusted deny event đến trước old active reply | Deny wins |
| 59 | AS trả active:false sau retry thứ hai | Deny, không retry thêm |
| 60 | AS 401 sau rotate secret A→B | Không retry A, alert instance cũ |
| 61 | Secret bị gửi tới untrusted redirect | HTTP client chặn |
| 62 | Client tự gửi X-Introspection-URL | Bỏ qua, không SSRF |
| 63 | AS endpoint dùng HTTP plaintext | Config review chặn production |
| 64 | Form token chứa dấu `+`/`&` | Encode đúng, không đổi token |
| 65 | Token bị lộ trong HTTP query | Test chặn |
| 66 | Basic Authorization lộ wire log | Redaction test chặn |
| 67 | Token lộ error log khi retry exhausted | Redaction test chặn |
| 68 | Metrics dùng raw token label | Test chặn |
| 69 | Client Bearer token bị lộ | Revoke token riêng, không chỉ rotate caller secret |
| 70 | RS caller secret bị lộ | Rotate caller secret riêng, không suy AT tự revoke |
| 71 | DPoP token đúng scope nhưng proof thiếu | Deny, không retry introspection để cứu |
| 72 | DPoP `jti` replay | Deny, không retry |
| 73 | mTLS-bound token cert mismatch | Deny, không retry |
| 74 | Wrong tenant/object nhưng token active | Domain policy deny, không retry |
| 75 | Token multi-audience có wrong resource | Deny theo aud, không retry |
| 76 | Client POST business operation với AS outage | Không retry business side effect |
| 77 | WebFlux code dùng `block()` trong event loop | Architecture/performance test phát hiện |
| 78 | WebFlux dùng `subscribe()` tách authentication | Test phát hiện |
| 79 | MVC sync retry sleep giữ worker vô hạn | Deadline/bulkhead test chặn |
| 80 | Retry.success cải thiện nhưng P99 tăng quá SLO | Tuning từ latency + availability |
| 81 | AS rate limit per caller identity | Shared cooldown/rate control |
| 82 | Circuit OPEN nhưng cached metadata còn hạn | Chỉ dùng theo policy đã chấp thuận |
| 83 | Circuit OPEN + expired cache | Không ALLOW |
| 84 | AS outage + no cache | Fail closed / dependency error |
| 85 | Mock principal test pass nhưng HTTP client retry sai | HTTP contract test phát hiện |
| 86 | Reactor virtual time test nhưng TCP network thật | Test setup không giả định network được virtualized |
| 87 | AS HTTP 503 + response without Retry-After | Bounded backoff mặc định |
| 88 | AS HTTP 200 active=true sau revoke marker | Marker deny mới vẫn thắng |
| 89 | Service mesh auto retry + app backoff | Total outbound attempt cap được xác minh |
| 90 | Caller retry policy lấy từ HTTP request header | Bỏ qua policy không tin cậy |

Các test trên phải dùng **synthetic tokens/test credentials** và AS mock/staging được phép. Không chủ động gửi hàng loạt introspection calls vào hệ thống không có quyền kiểm thử.

## 28. Runbook: AS không trả lời hoặc retry gây lỗi

### 28.1. Mọi API chậm hơn sau khi bật retry

Kiểm tra theo thứ tự:

1. `introspection_attempts_total` tăng bao nhiêu so với cache misses?
2. Có **double retry** từ gateway/service mesh không?
3. Backoff + per-attempt timeout + total deadline đặt thế nào?
4. AS P95/P99 latency đang là bao nhiêu?
5. Retry có áp dụng cho `active:false` hoặc 401 do classifier sai?
6. Circuit breaker/bulkhead có được bật không?
7. WebFlux có dùng `block()` trên event loop không?
8. Có token spraying gây nhiều unique token misses không?

Khắc phục thường là **giảm attempts, rút total budget, phân loại đúng lỗi và giới hạn concurrency**, không tăng retries vô hạn.

### 28.2. Một số replica trả 401 sau secret rotation

Có thể RS replica cũ giữ client secret A, AS đã tắt A. **AS HTTP 401 caller authentication không phải user token invalid**.

- Kiểm tra AS caller-auth failures theo replica/client ID.
- Kiểm tra secret version reference, không in giá trị secret.
- Rollout/restart đúng cách để các instance nhận B.
- Không retry A lặp lại.
- Nếu A đã bị compromise, không re-enable A chỉ để chữa một pod lỗi.

### 28.3. AS trả 429 liên tục

- Xác định rate limit theo caller/resource/issuer.
- Tôn trọng `Retry-After`.
- Cắt retries vượt deadline.
- Giảm cache misses nếu security policy cho phép.
- Bật per-caller shared cooldown, rate limit và circuit breaker theo thiết kế.
- Liên hệ AS owner về quota/capacity.
- Không “thử” bằng credential của resource khác hoặc admin secret.

### 28.4. AS 503 nhưng circuit không OPEN

Kiểm tra error classifier/meter: có vô tình count `active:false` như lỗi, nhưng bỏ sót HTTP 503? Có exception bị wrap không? Per-instance breaker vs global AS saturation? Nếu cần fail fast, cấu hình breaker threshold/probe policy theo metrics, nhưng không biến OPEN state thành ALLOW.

### 28.5. Token bị revoke vẫn gọi API được

Retry không phải lỗi đầu tiên cần tìm. Kiểm tra:

- AS token state có thật sự inactive?
- Positive cache TTL và `exp`?
- Trusted revocation event/deny overlay có tới mọi region?
- Old active response có ghi đè deny mới?
- AS có nhiều replicas/replication lag?
- Gateway có bypass route?
- Có token khác trong grant family vẫn active?

Đo **revoke-to-deny** thay vì chỉ xem AS revocation endpoint HTTP 200.

### 28.6. Retry bị đánh dấu thành công nhưng user vẫn 403

Có thể retry cuối nhận `active:true` đúng, nhưng token thiếu scope, sai audience hoặc principal không được quyền trên object. Đây là **authorization decision đúng**. Không retry thêm để “đổi” quyền.

### 28.7. AS timeout và client login lại liên tục

Nếu AS outage được map thành `invalid_token` cho mọi request, frontend có thể khởi chạy login/refresh loop. Tách dependency failure theo contract/API mapping có kiểm thử và ghi metric đúng; không trả plaintext upstream secrets. **Dù UI được thông báo “dịch vụ tạm thời unavailable”, RS vẫn fail closed.**

## 29. Bài thực hành end-to-end

Bối cảnh:

```text
Authorization Server:
  https://auth.example/oauth2/introspect

Resource Server:
  https://api.orders.example

Route:
  GET /api/orders/{id} -> SCOPE_orders.read

AS caller:
  orders-resource-server

Security:
  active=true
  aud includes https://api.orders.example
  scope includes orders.read
  token not expired or revoked
  order belongs to authorized principal/tenant
```

### Thực hành 1 — Baseline không retry

Tạo một HTTP mock AS nhận form `token` và trả `active:true`. Kiểm tra đúng một introspection attempt và quyền trên order được enforce.

### Thực hành 2 — AS 503 thoáng qua

AS mock trả `503` cho attempt 1 và `200 active:true` cho attempt 2. Áp bounded backoff + jitter. Kiểm tra chính xác **2 outbound attempts**, request hoàn tất trong deadline và không có raw token ở logs.

### Thực hành 3 — AS 401 do secret sai

AS trả `401`. Kiểm tra retry count bằng 0, no authenticated principal và metric caller auth failure tăng.

### Thực hành 4 — AS 200 active:false

Token inactive phải bị từ chối ngay sau **1 AS call**. Nếu retry count tăng, classifier sai.

### Thực hành 5 — Rate limit

AS trả `429 Retry-After: 2` nhưng request chỉ còn 300 ms. Hệ thống **không chờ 2 giây**; dừng retry và fail closed.

### Thực hành 6 — Timeout toàn bộ

AS mỗi attempt chờ 500 ms; total introspection budget chỉ 700 ms. Kiểm tra chuỗi retry bị cắt theo total budget, không kéo dài nhiều giây.

### Thực hành 7 — Circuit breaker

AS liên tục trả 503. Xác minh breaker OPEN dựa trên dependency failures, giảm outbound calls, và **không cho phép token chưa xác minh**.

### Thực hành 8 — Token spraying

Sinh nhiều synthetic random tokens, kiểm tra AS outbound QPS và retry budget không tăng vô hạn. Không dùng production AS để stress test.

### Thực hành 9 — Cache + revoke

AS trả active=true, RS cache trong TTL hữu hạn; sau đó AS revoke token và phát trusted invalidation nếu có. Đo thời gian RS bắt đầu deny. Thử event ordering bị đảo.

### Thực hành 10 — Wrong audience

AS sau retry trả active=true nhưng `aud=Billing`. RS **DENY** dù retry về mặt mạng đã thành công.

### Thực hành 11 — Domain permission

AS trả đúng scope `orders.read`, nhưng order thuộc tenant khác. RS **DENY** sau kiểm tra domain authorization.

### Thực hành 12 — Log redaction

Giả lập AS 401/503/timeout và inspect logs/traces của RS/gateway. Không xuất raw Bearer token, Basic secret, form token hoặc PII introspection.

### Thực hành 13 — Client disconnect

Hủy inbound subscription giữa backoff. Kiểm tra không có detached retry loop, network calls/resources được giải phóng theo lifecycle.

### Thực hành 14 — Rotation secret A→B

Khi AS chấp nhận B và ngừng A, chỉ những replica còn giữ A lỗi caller auth. Retry đúng policy **không thử lại cùng secret A** như transient; xử lý bằng deployment/secret management.

## 30. Checklist production cho Retry introspection

1. **Đặt retry đúng layer introspection**, không ở `BearerTokenResolver`.
2. **Dùng đúng RFC 7662 POST form-urlencoded** với `token`.
3. **RS caller auth được cấu hình riêng** với AS và quản lý secret an toàn.
4. **AS URI lấy từ trusted config**, không từ HTTP request.
5. **Không gửi raw token/secret vào URL** hoặc redirect host lạ.
6. **Không retry `active:false`**.
7. **Không retry wrong audience/scope/expired token**.
8. **Không retry AS 400/401/403** theo mặc định.
9. **Chỉ retry transient HTTP/network errors đã được classifier cho phép**.
10. **Không retry TLS certificate/hostname trust failures**.
11. **Kiểm tra cause chain của HTTP exceptions**, không retry mọi IOException.
12. **Giới hạn max retries và max total attempts** rõ ràng.
13. **Áp exponential backoff + jitter** giảm đồng bộ replicas.
14. **Tôn trọng `Retry-After`** nếu phù hợp mà không vượt deadline.
15. **Có total introspection deadline** bao gồm attempts và backoffs.
16. **Cấu hình connect/response/pool timeouts** ở HTTP transport.
17. **Không double retry** với gateway/service mesh.
18. **Có global retry budget** hoặc quota per issuer/caller.
19. **Có bulkhead/concurrency cap** cho outbound AS calls.
20. **Có circuit breaker theo dependency failures**; không count token inactive.
21. **Cảnh giác token spraying** và high-cardinality cache.
22. **Single-flight chỉ gộp đúng token/trust context** và cleanup in-flight state.
23. **Không cache success vô hạn**, TTL không vượt `exp` nếu có.
24. **Không cache AS 401/503 như token inactive**.
25. **Không cache error `Mono` vô hạn**.
26. **Đảm bảo authoritative deny mới thắng stale allow cũ**.
27. **Đo revoke-to-deny SLO** trong môi trường nhiều replicas/regions.
28. **Không tạo principal mặc định khi AS outage**, fail closed.
29. **Phân biệt AS caller 401 với RS invalid-token 401**.
30. **Có response mapping cho dependency failure**, có thể `503` theo policy.
31. **Kiểm tra audience, scope, expiry và domain object/tenant** sau retry.
32. **DPoP/mTLS binding không bị bỏ qua** khi retry thành công.
33. **Không retry business write của user** chỉ vì token introspection lỗi.
34. **WebFlux không gọi `block()`/`subscribe()` sai ngữ cảnh**.
35. **MVC không giữ blocking workers vô hạn** bằng sleep/retries.
36. **Metrics có attempts/retries/exhausted/dependency latency** riêng.
37. **Log không chứa token/Basic secret/PII**, kể cả error path.
38. **Có unit tests classifier, timeout, budget, jitter và cancellation**.
39. **Có HTTP mock AS contract tests** để xác minh wire format/caller auth.
40. **Có load/chaos tests được ủy quyền** để kiểm tra storm/breaker.
41. **Review client HTTP implementation và Spring/Reactor version**.
42. **Có runbook AS outage, rate-limit, rotation và token leakage**.
43. **Ghi rõ owner của retry policy**, tránh xung đột nhiều lớp.
44. **Đánh giá availability + latency + revoke correctness cùng lúc**.

**Kết luận:** **Retry introspection** chỉ nên được kích hoạt khi RS không nhận được kết quả xác minh token đáng tin **vì lỗi tạm thời** như AS 503, rate-limit hoặc network timeout được phân loại. Một thiết kế đúng phải kết hợp **lọc lỗi chính xác, tối đa vài attempts, exponential backoff có jitter, overall deadline, Retry-After, global retry budget, bulkhead và circuit breaker**. Kết quả `active:false`, token sai audience/scope hoặc lỗi AS caller authentication **không được retry để đổi quyết định**. Với opaque access token, hiệu lực truy cập vẫn phụ thuộc **AS state, expiration, revocation propagation, cache TTL, sender constraint và object/tenant policy**. Khi hết ngân sách mà không có metadata xác minh hợp lệ, **fail closed** — không biến sự cố mạng thành quyền truy cập.

### Tài liệu tham khảo

- **RFC 7662 — OAuth 2.0 Token Introspection:** request POST, response `active` và protected introspection endpoint.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth actors, scope và client authentication.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer header, `invalid_token` và `insufficient_scope`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoke trước expiration.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** audience/resource của access token.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** token holder proof, `jti` anti-replay và `cnf`.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** khuyến nghị bảo mật OAuth 2.0.
- **RFC 9110 — HTTP Semantics:** POST semantics, retry, `Retry-After` và status codes.
- **RFC 6585 — Additional HTTP Status Codes:** `429 Too Many Requests`.
- **Spring Security Reference — OAuth 2.0 Resource Server / Opaque Token:** introspection, principal và authorities.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** `ReactiveOpaqueTokenIntrospector`.
- **Spring Framework Reference — WebClient:** request/response, `retrieve()`, error handling và codecs.
- **Project Reactor Reference — Retry and Error Handling:** `Retry.backoff`, `Mono.timeout` và cancellation.
- **Resilience4j documentation:** retry, circuit breaker, rate limiter và bulkhead (khi chọn library này).
- **OWASP API Security Top 10:** object-level authorization, resource consumption và API resilience.
- **OWASP Logging Cheat Sheet:** bảo vệ token/secret trong logging và tracing.
- **OWASP Secrets Management Cheat Sheet:** AS introspection caller credential lifecycle.
