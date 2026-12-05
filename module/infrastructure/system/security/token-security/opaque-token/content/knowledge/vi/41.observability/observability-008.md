# Log không chứa token: thiết kế observability an toàn cho OAuth 2.0 opaque access token

**Chương:** Observability  
**Bài học:** Log không chứa token  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Ngôn ngữ:** Tiếng Việt

Trong hệ thống sử dụng **opaque access token**, Resource Server (RS) nhận credential thường qua `Authorization: Bearer ...` rồi gửi token tới **Authorization Server (AS)** để xác minh trạng thái bằng OAuth 2.0 Token Introspection (RFC 7662). Token trông như chuỗi ngẫu nhiên, nhưng **ai sở hữu được một bearer token còn hiệu lực có thể sử dụng nó trong phạm vi được cấp**, nếu không có sender constraint hoặc biện pháp bảo vệ bổ sung. Khi token bị ghi vào access log, exception, trace, metric label, HTTP debug output hay tập tin CI, chính hạ tầng observability có thể trở thành nơi phát tán credential.

Bài học **Log không chứa token** hướng dẫn thiết kế logging, tracing, metrics và audit đủ ích cho vận hành mà không làm lộ access token, refresh token, AS introspection credentials, DPoP proof, cookie/session secret hoặc metadata định danh không cần thiết. Đây là một phần quan trọng của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`: hiểu cơ chế opaque token, kiểm hiệu lực qua AS, quản lý scope/audience/expiry/revocation/cache và tính chịu lỗi **mà không đánh đổi bảo mật credential lấy khả năng gỡ lỗi**.

> **Nguyên tắc cốt lõi:** Log **sự kiện bảo mật và kết quả đã phân loại**, không log **bằng chứng truy cập có thể được tái sử dụng**. Một `request_id`/`trace_id` độc lập có thể đủ để kết nối các lớp hệ thống; raw access token hoặc một fingerprint liên kết token xuyên dịch vụ không phải mặc định cần thiết cho observability.

**Phạm vi kỹ thuật:** Java 17+, Spring Boot 3.x, Spring Security 6.x (Servlet chính; có lưu ý Reactive), Logback/SLF4J, reverse proxy, OpenTelemetry/Micrometer, AS RFC 7662 và cache Redis. Các ví dụ là **thiết kế minh họa**, cần đối chiếu phiên bản và chạy integration/security tests trước production. Tất cả host, token marker, IDs và thời hạn đều giả lập; không sử dụng bearer token thật trong ví dụ, bài viết, ticket hay log.

## Mục tiêu học tập

1. Giải thích tại sao bearer access token, kể cả **opaque token không chứa claims đọc được**, vẫn là thông tin nhạy cảm cần bảo vệ.
2. Phân biệt raw token, session credential, AS caller credentials, DPoP/mTLS material, token fingerprint và metadata PII trong observability.
3. Lập bản đồ các điểm token có thể xuất hiện: gateway, app, HTTP client, AS, Redis, tracing, metrics, exceptions và CI.
4. Thiết kế **structured logs theo allowlist** thay vì dump nguyên request/response rồi cố che dữ liệu sau đó.
5. Tạo các trường observability an toàn: `request_id`, trusted `trace_id`, `resource_server`, `outcome`, `reason`, `as_alias`, `cache_tier` và thời gian.
6. Dùng Spring Security/Servlet filter, exception handling và MDC theo nguyên tắc không đọc/ghi header/body chứa credential.
7. Kiểm logging của HTTP introspection call và các thư viện debug/interceptor khi RS gửi raw token + caller secret tới AS.
8. Chặn token xuất hiện trong URL/query/path, tracing attributes, baggage, metric labels, exception messages hoặc CI output.
9. Tạo **synthetic marker/canary tests** quét nhiều tầng observability và xác minh không có credential leak.
10. Xây policy retention/access, cảnh báo, incident runbook, test matrix và release gates để vận hành an toàn.

---

## 1. Vì sao opaque token vẫn cần giữ bí mật?

### 1.1. “Opaque” không có nghĩa “không nguy hiểm nếu bị lộ”

Một opaque access token thường là chuỗi khó đoán; RS không tự kiểm được các claims và phải dựa vào AS introspection. Nếu một kẻ tấn công thấy chuỗi token trong log, họ không cần giải mã nó: họ có thể **thử trình token như bearer credential** ở API mà token còn hiệu lực và được audience/scope cho phép.

```text
Client
  Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
       |
       v
Reverse proxy / gateway
       |
       v
Orders Resource Server
       | POST /introspect
       | token=<OPAQUE_ACCESS_TOKEN>
       v
Authorization Server
       |
       v
active: true / false + metadata
```

**Lỗ hổng:** Nếu proxy log `Authorization`, RS HTTP client log form `token=...`, hoặc tracing agent thu request body, token đã bị nhân bản ngoài nơi lưu giữ credential ban đầu.

### 1.2. JWT khác opaque token về định dạng, không khác yêu cầu bảo mật bearer

| Tiêu chí | Opaque access token | JWT bearer access token |
| --- | --- | --- |
| Hình thức thường thấy | Chuỗi ngẫu nhiên / reference token | Token có cấu trúc header.payload.signature |
| RS lấy status/metadata | Thường qua AS introspection hoặc lookup tin cậy | Có thể verify signature/claims locally tùy profile |
| Nếu raw token bị log | Có thể bị replay khi còn active | Có thể bị replay khi còn valid |
| Nếu decode/preview | Không nên đoán claims từ raw string | Claims Base64URL **không phải mã hóa** |
| Chính sách logging | Không log raw token | Không log raw token/payload chứa PII |
| Rủi ro token fingerprint | Correlation, dictionary/tracking tùy dữ liệu | Correlation, privacy tương tự |

`active:false` sau revoke có thể làm token bị lộ không còn sử dụng được, nhưng **không có lý do cố tình log token để chờ revoke**. Log collector thường sao chép dữ liệu qua nhiều storage và có retention dài hơn thời hạn token.

### 1.3. Bearer vs sender-constrained tokens

DPoP hoặc certificate-bound mTLS token có thể khó bị sử dụng lại nếu thiếu private key/certificate, nhưng **raw token vẫn nhạy cảm**: có thể hỗ trợ correlation, bị dùng sai khi có downgrade, proof bị leak hoặc endpoint kiểm binding không đầy đủ. Không log `DPoP` proof, `Authorization` hoặc certificate private key. Sender constraint **không phải giấy phép ghi access token vào log**.

## 2. Dữ liệu cần được bảo vệ trong observability

Đừng chỉ tìm đúng chuỗi “token”. Nhiều credential đi qua các lớp dưới dạng HTTP header, form field, cookie, JSON hoặc exception.

| Dữ liệu | Ví dụ nguồn | Rủi ro khi ghi | Mặc định |
| --- | --- | --- | --- |
| Raw opaque access token | `Authorization: Bearer` | Replay/access | **Không log** |
| Raw JWT access token | Bearer header | Replay, lộ claims | **Không log** |
| Refresh token | AS token/revoke exchange | Duy trì phiên, issue access tokens | **Không log** |
| Authorization code | Redirect query/callback | Exchange token trong cửa sổ còn hạn | **Không log** |
| Client secret/private-key assertion | RS→AS Basic/JWT client auth | Mạo danh RS caller | **Không log** |
| Introspection form `token=...` | POST body RS→AS | Lộ raw bearer token | **Không log** |
| `DPoP` JWT proof | DPoP header | Proof/session correlation, replay window | **Không log** |
| mTLS client certificate/private key | TLS/ingress | Identity/credential leak | Không log certificate bytes/private keys |
| Session cookie/CSRF secret | Cookie/Set-Cookie | Session hijack/CSRF defenses | **Không log** |
| `Proxy-Authorization`/API keys | Headers | Credential replay | **Không log** |
| Token hash/HMAC fingerprint | Debug/cache correlation | Persistent cross-request tracking | **Không log mặc định** |
| `sub`/`username`/email | Introspection/principal | PII, re-identification | Hạn chế, không dùng metric labels |
| `client_id`/tenant ID | Introspection/business | Business/identity correlation | Theo classification/audit policy |
| `scope`/`aud` | Introspection | Tiết lộ khả năng/quy mô tài nguyên | Log nhóm lý do, không dump whole claims |
| `cnf.jkt`/`cnf.x5t#S256` | Proof binding metadata | Stable correlation identifier | Không log giá trị |
| `jti` | Token/DPoP unique ID | Correlation/replay investigation | Không làm log/metric label mặc định |
| URL query/path dynamic | Callback, APIs | Có thể chứa tokens/PII | Route template/allowlist |
| Exception message | HTTP client/decoder | Có thể chứa header/body | Chỉ log mã lỗi/class an toàn |

**Bảo vệ bí mật** và **bảo vệ quyền riêng tư** là hai mục tiêu liên quan nhưng khác nhau. `scope` không nhất thiết là bearer secret, nhưng một log chi tiết mọi grant của user vẫn có thể vi phạm data minimization, tiết lộ quyền truy cập hoặc hỗ trợ do thám.

## 3. Bản đồ các điểm có thể làm lộ token

```mermaid
flowchart TD
    C["Client + Bearer token"] --> CDN["CDN/WAF"]
    CDN --> ING["Ingress / API Gateway"]
    ING --> RS["Spring Resource Server"]
    RS --> AS["HTTP client -> AS introspection"]
    RS --> REDIS["Redis active-token cache"]
    RS --> ERR["Exceptions / debug / SQL audit"]
    CDN --> PIPE["Logs / traces / metrics pipeline"]
    ING --> PIPE
    RS --> PIPE
    AS --> PIPE
    REDIS --> PIPE
    ERR --> PIPE
    PIPE --> COL["OTel Collector / forwarder"]
    COL --> BACK["APM, SIEM, log store, dashboards"]
    BACK --> CI["Exports, support tickets, CI artifacts"]
```

### 3.1. Điểm dễ bị bỏ sót

1. Reverse proxy mặc định log cả `$request` bao gồm query string.
2. HTTP interceptor log **full request headers/body** khi bật DEBUG.
3. Tracing library tự thu `http.request.header.authorization` hoặc custom `url.full`.
4. `MDC.put("token", ...)` khiến mọi câu log của request mang credential.
5. Một exception `throw new IllegalStateException("Invalid token " + token)` lộ token qua stack trace.
6. `ObjectMapper.writeValueAsString(authentication)` đưa principal/credentials vào JSON log.
7. `WebClient/RestTemplate/Feign` request logging in outgoing introspection form có cả raw token và RS client secret.
8. `Redis key` dùng raw token và cache debug log keys.
9. AS logs toàn bộ `POST /introspect` hoặc `POST /revoke` request body.
10. Prometheus metric label `token_id` hoặc HMAC fingerprint gây dài hạn correlation/high cardinality.
11. CI thất bại rồi in full WireMock request journal, API trace hoặc environment variables.
12. Support export/ticket chụp màn hình `Authorization`, request headers hay log dashboard có token.

### 3.2. Hỏi đúng: “Log được tạo **trước hay sau** redaction?”

Một collector filter có thể che token ở kho log chính, nhưng token vẫn có thể đã nằm trong:
- local file/stdout;
- container runtime buffer;
- sidecar shipper queue;
- tracing SDK buffer;
- retry spool hoặc dead-letter queue;
- backup/snapshot hoặc APM ingestion.

Vì vậy giải pháp bền vững là **data minimization tại nguồn**, rồi thêm redaction như **defense in depth**. “Dùng một regex tại SIEM” là không đủ.

## 4. RFC 6750/7662 và cách thông tin đi vào log

### 4.1. Authorization header

Theo RFC 6750, Bearer token thường được gửi bằng:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <SYNTHETIC_OPAQUE_TOKEN>
```

**Không** log full request headers; không log body/header object qua `toString()`. Nếu chỉ cần biết credential đã được gửi, dùng:

```json
{
  "auth_scheme": "bearer",
  "credential_present": true,
  "outcome": "denied",
  "reason": "invalid_token"
}
```

Các trường này phải được suy từ **trusted request/security processing**, không từ một header client-controlled mà không kiểm.

### 4.2. Introspection POST: token di chuyển lần thứ hai

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <SYNTHETIC_RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_OPAQUE_TOKEN>&token_type_hint=access_token
```

Cùng một request chứa **hai loại credential**: raw access token trong form và RS caller credential trong header. Nếu bật HTTP wire logging, khả năng lộ cả hai.

Logging đúng hơn:

```json
{
  "event": "oauth.introspection",
  "resource_server": "orders",
  "as_alias": "auth-primary",
  "http_status_class": "2xx",
  "result": "active_verified",
  "duration_ms": 24
}
```

**Không** ghi toàn bộ AS response có `sub`/`client_id`/`jti`/`cnf` hoặc raw request body. Cũng không cần ghi token để phân biệt `active:false` với lỗi mạng: dùng safe result enum.

### 4.3. AS HTTP 200 không có nghĩa token active

RFC 7662 cho phép response:

```json
{"active": false}
```

với HTTP 200. Logs cần phân biệt `active_verified`, `inactive` và `as_unavailable`. Đừng tự biến lỗi HTTP 401 do caller secret sai thành “token inactive” trong báo cáo bảo mật.

### 4.4. Query parameter là bề mặt rò rỉ nghiêm trọng

RFC 6750 mô tả một số phương thức truyền bearer khác header nhưng nhấn mạnh các rủi ro; trong hệ thống hiện đại nên **tránh token trong URL query**. URL bị copy vào browser history, Referrer, proxy logs và dashboards. Test route phải từ chối/không hỗ trợ `?access_token=...` nếu policy chỉ cho Authorization header. Không ghi raw `request.getQueryString()` để “điều tra token bị gửi sai”.

## 5. Thiết kế log theo allowlist: field nào được phép?

### 5.1. Event schema mẫu

```json
{
  "event": "oauth.resource_request",
  "timestamp": "2030-01-01T00:00:00Z",
  "resource_server": "orders",
  "environment": "production",
  "route_group": "orders.read",
  "http_method": "GET",
  "http_status": 403,
  "request_id": "req-7c49",
  "trace_id": "3a1b9cc12df847f79cc26d3b4f0c78e0",
  "authn_result": "authenticated",
  "authz_result": "denied",
  "deny_reason": "insufficient_scope",
  "token_profile": "bearer",
  "introspection_source": "as",
  "cache_tier": "miss",
  "policy_version": "orders-v7",
  "duration_ms": 18
}
```

**Các giá trị đều là ví dụ.** Không dùng full path có dynamic segments chứa PII; `route_group` do server **allowlist** định nghĩa, không lấy từ `request.getRequestURI()` nguyên trạng. `trace_id`/`request_id` không phải token và không được lấy bằng cách hash raw token.

### 5.2. Allowed fields và giới hạn

| Field | Lấy từ đâu | Giới hạn cần test |
| --- | --- | --- |
| `event` | Enum định nghĩa trong code | Không nhận arbitrary string từ client |
| `resource_server` | Trusted deployment config | Không lấy `X-Service` |
| `route_group` | Matched route pattern/allowlist | Không copy raw query/path |
| `method` | HTTP method enum | Không log arbitrary body |
| `status` | Response status numeric | Không nối vào exception text |
| `request_id` | Generated trusted server-side | Character/length bounds |
| `trace_id` | Validated trace context hoặc generated | Không dùng baggage làm metadata |
| `authn_result` | Result from security chain | `authenticated`/`rejected`/`unavailable` |
| `authz_result` | Authorization outcome | `allowed`/`denied`/`not_evaluated` |
| `reason` | Small enum | Không lấy full AS body/error message |
| `cache_tier` | Internal cache adapter | `none`/`l1`/`redis`/`as` |
| `policy_version` | Application config | Không dùng unchecked tenant input |
| `duration_ms` | Measured timer | Nonnegative numeric |
| `token_profile` | Verified contract/result | Không copy arbitrary token_type claim |

**Không thêm `"token":"..."`, `"authorization_header":"..."`, `"principal":{...}` hoặc `"introspection_body":"..."`.** Nếu cần thêm trường mới, thay đổi schema phải có privacy/security review và regression test.

### 5.3. Structured logging thắng request dump

Một log message như `"HTTP request = " + request` nguy hiểm vì implementation `toString()` có thể in credentials; một object serialization có thể tự mở rộng khi nâng dependency. Ngược lại, field allowlist tạo ra một **hợp đồng ổn định** để test, query và alert.

### 5.4. Reason enum đủ giúp vận hành

Ví dụ an toàn:

```text
invalid_token
inactive_token
expired_token
wrong_issuer
wrong_audience
insufficient_scope
sender_proof_missing
sender_proof_invalid
client_auth_failed
as_rate_limited
as_unavailable
protocol_error
cache_expired
cache_integrity_failed
policy_denied
tenant_denied
```

Dùng enum phân loại, không đem `OAuth2AuthenticationException.getMessage()` chưa được rà soát vào JSON. Với OAuth HTTP error responses, chỉ tiết lộ thông tin phù hợp RFC 6750/API policy, không đưa metadata nhạy cảm vào WWW-Authenticate description.

## 6. Correlation mà không cần token fingerprint

### 6.1. Request ID và Trace ID

Đối với câu hỏi “Request này đi qua gateway, RS và AS như thế nào?”, dùng **`request_id` và `trace_id`**:
- gateway tạo/truyền request ID được kiểm length/charset;
- RS giữ trace context qua outgoing AS request (không kèm credential trong baggage);
- AS log request/caller alias và request ID tương quan nếu trust contract cho phép;
- metrics tổng hợp theo service, outcome và latency, **không theo token string**.

Trace IDs là identifiers, **không được dùng làm authorization decisions**. Chúng cũng có khả năng correlation giữa nhiều hệ thống nên cần access control và retention thích hợp; tránh copy arbitrary client-provided trace data mà không validate.

### 6.2. Vì sao không dùng SHA-256(token) trong mọi log?

Hash token không tự bảo đảm an toàn:
1. Nó tạo một **stable cross-request identifier** cho cùng credential.
2. Nếu token entropy thấp/format đoán được, unsalted digest hỗ trợ dictionary attacks.
3. Nếu token hash đã được dùng làm Redis key hay correlation handle, lộ hash có thể hỗ trợ traffic analysis.
4. Đưa digest vào metric labels tạo cardinality lớn.
5. HMAC fingerprint vẫn liên kết các requests có cùng token nếu có quyền xem logs và key có thể bị rotation/leak.

**Mặc định:** không log raw token, không log token digest/fingerprint.

### 6.3. Khi có yêu cầu điều tra token-level correlation thật sự

Trong một số môi trường regulated/security audit, có thể cần kiểm nhiều requests cùng credential. Lúc đó phải có threat model và approval riêng; ví dụ lưu **keyed HMAC** trong audit store hẹp quyền, key rotation, namespace theo issuer/service, retention rất ngắn, truy cập có audit và cấm xuất sang metrics/dashboard phổ thông. Không biến lựa chọn ngoại lệ này thành khuyến nghị mặc định.

### 6.4. Stable user identity cũng không phải metric label tốt

`sub`, email, client ID, tenant ID và `jti` có thể gây privacy risk/cardinality. Metrics nên dùng reason category/service/route group. Nếu audit theo user là yêu cầu hợp pháp, dùng audit storage tách khỏi observability pipeline và áp retention/access theo chính sách.

## 7. Phân biệt logs, metrics, traces và audit

| Loại dữ liệu | Mục tiêu | Nội dung an toàn | Nội dung không nên có |
| --- | --- | --- | --- |
| **Application log** | Debug failures/operations | Request ID, service, safe reason, latency | Raw token, headers/body, full principal |
| **Metric** | Tổng hợp theo thời gian | Counts, latency histograms, low-cardinality labels | Token/fingerprint/sub/jti |
| **Trace** | Phân tích latency/luồng | Span names, route templates, status, safe events | `Authorization`, body, query raw, baggage secret |
| **Security audit** | Accountability/compliance | Restricted access events, provenance, case-specific identity | Bearer token/refresh token/caller secret |
| **Incident evidence** | Điều tra theo case | Redacted timeline, affected components, safe probes | Raw victim credential trong ticket/chat |
| **AS token state store** | Nguồn sự thật token | Token reference/AS-controlled metadata | Không sao chép state store thành open log |

### 7.1. Metrics không thay security audit

Một counter `oauth_introspection_total{outcome="active"}` cho biết có bao nhiêu lần active, **không chứng minh token A được dùng bởi user B**. Nếu cần accountability, dùng audit có kiểm soát và xác thực identity, nhưng vẫn không đưa bearer vào audit field.

### 7.2. Logs không thay token introspection

Một log ghi `"token accepted at t0"` không phải bằng chứng token vẫn active ở `t1`. RS phải tuân AS freshness/revoke policy. Observability không được trở thành quyết định authorization dựa trên logs.

## 8. Spring Security: những bề mặt log thường gặp

### 8.1. Các thành phần Servlet

```text
HTTP request
  -> Filter chain
  -> BearerTokenAuthenticationFilter
  -> AuthenticationManager / OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector
  -> AS HTTP client
  -> SecurityContext
  -> Controller/service
  -> Exception translation
  -> Response/logging/tracing filters
```

Từng lớp có thể tạo log. Test không chỉ kiểm controller mà phải kiểm cả AS client request logging và ingress. Một cấu hình Spring Security `DEBUG` trong test có thể in nhiều decision/exception hơn production; **không giả định toàn bộ debug logs luôn có hoặc luôn không có token**. Phải kiểm thực tế theo version.

### 8.2. Các API nguy hiểm khi dùng tùy tiện

```java
// CÁC MẪU KHÔNG AN TOÀN:
log.info("Authorization={}",
    request.getHeader("Authorization"));

log.debug("Query={}", request.getQueryString());

log.error("Authentication failed: {}", exception.getMessage());

log.info("Principal={}", authentication);

MDC.put("token", bearerToken);
```

Những câu lệnh này có thể đưa credential, query chứa token, message có raw token hoặc principal metadata vào log. Ngay cả khi `authentication.getCredentials()` được framework xóa sau auth, `toString()` của custom principal vẫn có thể in attributes/PII. Không lấy absence ở một version làm guarantee chung.

### 8.3. An toàn hơn: chỉ log kết quả đã phân loại

```java
log.info(
    "oauth_event resource_server={} result={} reason={}",
    "orders",
    "denied",
    "insufficient_scope");
```

`reason` phải là enum/constant được code xác định. Không thay `reason` bằng thông điệp HTTP error nguyên văn từ AS hoặc Bearer token parser.

## 9. Java Servlet: safe request telemetry filter

Một `OncePerRequestFilter` có thể ghi request/result latency mà **không đọc Authorization header, query, body hoặc principal**. Ví dụ dưới đây tạo request ID độc lập và chỉ log route group **theo allowlist server-defined**.

```java
import java.io.IOException;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.web.filter.OncePerRequestFilter;

public final class SafeRequestTelemetryFilter
        extends OncePerRequestFilter {

    private static final Logger LOG =
        LoggerFactory.getLogger(SafeRequestTelemetryFilter.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        long start = System.nanoTime();

        // Mã độc lập, không phụ thuộc raw token/cookie/user header.
        String requestId = UUID.randomUUID().toString();
        String method = safeMethod(request.getMethod());

        // Không lấy nguyên request URI, query hay headers để log.
        String routeGroup = "unclassified";

        try {
            MDC.put("request_id", requestId);

            chain.doFilter(request, response);

        } finally {
            long durationMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - start);

            // Route group có thể được gán bởi một trusted router
            // hoặc interceptor theo whitelist đã kiểm.
            Object route = request.getAttribute(
                "observability.safe_route_group");

            if (route instanceof String s && isKnownRoute(s)) {
                routeGroup = s;
            }

            LOG.info(
                "http_request resource_server={} request_id={} "
              + "route_group={} method={} status={} duration_ms={}",
                "orders",
                requestId,
                routeGroup,
                method,
                response.getStatus(),
                durationMs);

            MDC.remove("request_id");
        }
    }

    private static String safeMethod(String method) {
        if ("GET".equals(method)) return "GET";
        if ("POST".equals(method)) return "POST";
        if ("PUT".equals(method)) return "PUT";
        if ("PATCH".equals(method)) return "PATCH";
        if ("DELETE".equals(method)) return "DELETE";
        return "OTHER";
    }

    private static boolean isKnownRoute(String value) {
        return "orders.read".equals(value)
            || "orders.write".equals(value)
            || "orders.other".equals(value);
    }
}
```

### 9.1. Những điều ví dụ **cố tình không làm**

- Không đọc `request.getHeader("Authorization")`.
- Không đọc `request.getQueryString()` hoặc log `getRequestURI()` dynamic segments.
- Không wrap body để dump payload.
- Không gọi `authentication.toString()`.
- Không log `exception.getMessage()` hay full exception có thể chứa credential.
- Không lấy request ID bằng hash raw token.
- Không lấy route name trực tiếp từ client parameter.
- Không giữ MDC sau request (để tránh cross-request contamination).

### 9.2. Tránh giả định filter này luôn nhận được đúng kết quả auth

Ví dụ chỉ ghi HTTP status và route group. Nếu cần `authn_result/authz_reason` chính xác, phải gắn instrumented trusted Security filter/event listener/authorization result theo version Spring; **không suy toàn bộ lý do deny từ status 401/403**. Chẳng hạn 403 có thể do CSRF, thiếu scope hoặc tenant policy. Cũng cần kiểm filter ordering để nó bao phủ những response do security chain tạo.

### 9.3. MDC trong async Servlet

`OncePerRequestFilter` và MDC cần đánh giá kỹ với async requests, error dispatch, thread handoff và executor: MDC là ThreadLocal, không tự lan truyền/clear trong mọi đường callback. Sử dụng context propagation đã được kiểm hoặc logging tại request boundary, không copy MDC chứa dữ liệu user. Test async/error dispatch và `finally`/cleanup.

### 9.4. Không tự log exception object

Trong `finally` chỉ log status/latency. Nếu cần phân loại lỗi, dùng safe exception type **đã whitelist** từ một handler, không thêm raw `Throwable` vào log statement trừ khi đã đánh giá tất cả nested exception messages và stack traces. Stack trace hữu ích cho incident, nhưng có thể vô tình chứa URL/form/header trong message.

## 10. Spring MVC request logging filter: mặc định an toàn hơn

Một số ứng dụng sử dụng `CommonsRequestLoggingFilter`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.web.filter.CommonsRequestLoggingFilter;

@Bean
CommonsRequestLoggingFilter minimalRequestLoggingFilter() {
    var filter = new CommonsRequestLoggingFilter();

    // Những flag này không bảo đảm URL/path được scrub.
    filter.setIncludeHeaders(false);
    filter.setIncludePayload(false);
    filter.setIncludeQueryString(false);

    // Không dùng cho public untrusted paths trừ khi
    // xác nhận output format và URL sanitizer.
    return filter;
}
```

**Đây chưa phải công thức đủ an toàn để bật rộng trong production.** Tùy implementation, request log vẫn có thể chứa URI/path có credential, và các logging categories/dependencies khác vẫn in headers. **Ưu tiên safe structured filter ở mục 9** và xác minh log thực tế trên Spring version của dự án. Không bật request logging toàn bộ rồi kỳ vọng ba flags này che mọi nguồn.

### 10.1. Spring WebFlux và Reactor Netty

Reactive stack có request/response logging/wiretap khác Servlet. Nếu bật `reactor.netty.http.client`/`server` wiretap ở mức BODY/HEADERS, có thể lộ Authorization header và introspection POST form. Phải tắt raw wiretap ở production cho luồng token hoặc dùng thư viện instrumentation có redaction đã kiểm. Reactor Context và MDC cũng cần propagation tests; không dùng ThreadLocal đơn giản rồi khẳng định đủ an toàn trên reactive pipelines.

### 10.2. Feign/RestTemplate/WebClient

AS introspection có thể dùng HTTP client khác:
- `RestTemplate` interceptors;
- Spring `RestClient` interceptors;
- `WebClient` ExchangeFilterFunction;
- OpenFeign log level `FULL`;
- Netty wire logging.

Không log request/response headers/body của introspection. Khi cần đo, chỉ ghi `as_alias`, `duration`, `http_status_class`, `result_enum` và retry count. Nếu bật sampling debug, test vẫn phải bảo đảm không ghi raw credential.

## 11. HTTP client gọi AS introspection: chỉ log metadata vận hành

Một RS cần gọi `POST /introspect` để xác minh opaque access token. Đây là đường mạng có **độ nhạy cao** vì cùng request chứa cả bearer token của client và credentials của RS dùng xác thực với AS.

### 11.1. Interceptor an toàn cho RestTemplate/RestClient

Ví dụ interceptor chỉ đo thời gian/status mà **không ghi URI, headers hoặc body**:

```java
import java.io.IOException;
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpRequest;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;

public final class SafeIntrospectionHttpTelemetry
        implements ClientHttpRequestInterceptor {

    private static final Logger LOG =
        LoggerFactory.getLogger(SafeIntrospectionHttpTelemetry.class);

    @Override
    public ClientHttpResponse intercept(
            HttpRequest request,
            byte[] body,
            ClientHttpRequestExecution execution)
            throws IOException {

        long started = System.nanoTime();

        try {
            ClientHttpResponse response =
                execution.execute(request, body);

            LOG.info(
                "oauth_introspection_http as_alias={} status={} "
              + "duration_ms={}",
                "auth-primary",
                response.getStatusCode().value(),
                elapsedMs(started));

            // Không đọc/dump response body, headers, request URI.
            return response;

        } catch (IOException ioFailure) {
            LOG.warn(
                "oauth_introspection_http as_alias={} result={} "
              + "duration_ms={}",
                "auth-primary",
                "transport_error",
                elapsedMs(started));

            // Không log ioFailure.getMessage() hoặc ioFailure object;
            // message có thể chứa URI, header hoặc proxy content.
            throw ioFailure;
        }
    }

    private static long elapsedMs(long start) {
        return TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - start);
    }
}
```

**Đây là transport telemetry**, chưa phân loại `active:true/false`. Một HTTP 200 từ introspection có thể có cả hai verdict; chỉ **introspection result parser** mới nên báo `active_verified` hoặc `inactive`. Đừng gắn `active=true` vào log chỉ vì HTTP 200.

### 11.2. Vì sao không log `request.getURI()`?

Trusted AS endpoint thường cố định, nhưng URI có thể chứa query do config sai, redirect chain hoặc debug interceptor khác. Nếu cần phân biệt nhiều AS, dùng **alias từ trusted config** như `auth-primary` thay vì full URL. Không dùng `request.getHeaders()` và `body` vì chúng mang credential.

### 11.3. Đừng quên lớp dưới interceptor

Một interceptor an toàn không tắt auto HTTP debug logging của:
- Apache HttpClient wire logging;
- OkHttp `HttpLoggingInterceptor` level BODY/HEADERS;
- Reactor Netty wiretap;
- Feign `FULL`;
- reverse proxy outbound network logs;
- OpenTelemetry HTTP instrumentation tùy cấu hình;
- AS access logs của phía server.

Test phải quan sát **toàn bộ nơi nhận logs**, không chỉ output của interceptor.

### 11.4. Retry và circuit breaker

Khi AS 429/503/timeout, logs có thể ghi `outcome=rate_limited/unavailable`, `attempt=1,2,...` và `retry_budget`, không cần token ID. Không tạo một log line chứa HTTP request body mỗi lần retry. Nếu token active evidence đã hết TTL, RS phải fail closed; logging không được suy từ lỗi AS ra verdict “token revoked”.

### 11.5. Mã trạng thái 401 của AS khác 401 của RS

AS HTTP 401 có thể là RS caller credentials sai. Protected Orders API có thể trả 401 cho access token invalid. Logs cần đặt `component=as_introspection` vs `component=resource_endpoint` để không biến một đợt credential rotation sai thành hàng triệu “user token invalid” alerts.

## 12. Exception logging, error responses và `WWW-Authenticate`

### 12.1. Một exception có thể chứa token trong message

Ví dụ nguy hiểm:

```java
// CÁC ANTI-PATTERN:
throw new IllegalArgumentException("Bad bearer " + token);

log.error("OAuth introspection failed", exception);

log.warn("Auth header={}",
    request.getHeader("Authorization"));
```

Nhiều logging frameworks sẽ in toàn bộ `exception.getMessage()`, nested causes và stack traces nếu truyền object exception. Các HTTP client errors đôi khi chứa URL/body/response snippets. Với luồng credential, **không tin exception message từ bất cứ thư viện nào là đã được redacted** trừ khi contract/version/test chứng minh.

### 12.2. Safe diagnostic exception taxonomy

Phân loại **bên trong** error handler:

| Internal exception category | Safe log reason | Không ghi |
| --- | --- | --- |
| Token inactive do AS xác minh | `inactive_token` | Raw token/response body |
| Token hết hạn | `expired_token` | Full claims/token |
| Sai audience | `wrong_audience` | Complete audiences/token |
| Thiếu scope | `insufficient_scope` | Full principal/client headers |
| RS caller auth tới AS fail | `as_caller_auth_failed` | Basic credentials/AS response |
| AS timeout | `as_timeout` | HTTP request body/URI query |
| AS 429 | `as_rate_limited` | Raw Retry-After nếu không validated |
| AS 503 | `as_unavailable` | Client credentials/stack message |
| DPoP proof mismatch | `sender_proof_invalid` | Proof JWT/`ath`/`jti` |
| Redis MAC mismatch | `cache_integrity_failed` | Cached value/key digest |
| Unknown exception | `internal_error` | Full throwable/traces ở open log |

### 12.3. Trả lỗi cho client cũng phải tránh token leakage

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Content-Type: application/json

{"error":"unauthorized"}
```

Không trả `"invalid token: <raw token>"` hoặc debug principal trong API error. `error_description` (nếu dùng) phải safe và không tiết lộ issuer/grants/token identifiers quá mức. Với `insufficient_scope`, xử lý theo RFC 6750 và privacy policy; không tự đưa danh sách scope nhạy cảm vào public error message nếu không cần.

### 12.4. Cân bằng chẩn đoán với an toàn

Để tìm root cause mà không in full exception, có thể ghi:
- subsystem alias (`as-primary`, `orders-rs`);
- failure class từ **allowlist**, ví dụ `tls_validation_failure`;
- exception **class name** đã ràng buộc (không message);
- timeouts, retries, HTTP status class;
- `request_id`, `trace_id` độc lập;
- dependency/policy version.

Stack trace chi tiết có thể thu riêng trong debug môi trường cô lập với **synthetic tokens** hoặc incident evidence hạn chế quyền, sau khi đã kiểm redaction. “Tắt hết log” không phải mục tiêu; mục tiêu là logs đủ hữu dụng nhưng **không chứa bearer credential**.

## 13. MDC, Logback và cấu hình mức log

### 13.1. MDC chỉ giữ key an toàn

```java
MDC.put("request_id", requestId);
MDC.put("resource_server", "orders");
// Không đặt MDC.put("access_token", token).
try {
    processRequest();
} finally {
    MDC.remove("request_id");
    MDC.remove("resource_server");
}
```

**Quan trọng:** `MDC.clear()` có thể xóa trace/context fields do framework khác sở hữu; dùng `MDC.remove` với đúng keys mà ứng dụng đặt, hoặc scope-based restoration. Với async context, test cleanup/propagation riêng.

### 13.2. Logback Pattern chỉ in safe MDC fields

```xml
<configuration>
  <appender name="CONSOLE"
            class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>
        %d{yyyy-MM-dd'T'HH:mm:ss.SSS'Z',UTC}
        %-5level
        logger=%logger{24}
        request_id=%X{request_id:-none}
        %msg%n
      </pattern>
    </encoder>
  </appender>

  <root level="INFO">
    <appender-ref ref="CONSOLE"/>
  </root>
</configuration>
```

Chỉ nêu các MDC fields an toàn, **không** `%X` dump toàn bộ MDC. Tuy nhiên `%msg` vẫn có thể chứa token nếu bất kỳ code path nào gửi token vào log message. Vì vậy cấu hình appender **không thay được code review/log leak tests**. Với structured JSON encoder, cũng cấu hình allowlist fields/MDC keys và test actual output.

### 13.3. Spring Security DEBUG/TRACE

Bật DEBUG/TRACE có thể giúp xem filter ordering/authorization but may expose sensitive data depending on implementation and dependencies. Không bật global `org.springframework.security=TRACE`, `org.apache.http.wire=DEBUG` hoặc Netty wiretap trực tiếp ở production chưa có test. Khi sự cố cần nâng log level:
1. xác định scope/package và time window ngắn;
2. dùng synthetic credentials nếu có thể;
3. review outputs ở staging;
4. bật ở một pod/canary với access control;
5. có auto-expiry/revert;
6. verify log sinks không chứa tokens.

### 13.4. Config-based masking filter là phòng tuyến bổ sung

Regex redaction ở Logback/appender giúp xử lý accidental `Authorization: Bearer X`, nhưng **không bao phủ mọi định dạng**: Base64URL tokens, token trong JSON form, multipart, URLs, escaping, chunks, wrapped objects, headers đặt tên khác. Nên dùng allowlist structured events tại nguồn; masking ở appender/collector là defense in depth với test adversarial inputs.

### 13.5. Không làm mất chức năng gỡ lỗi

Một số log lines nên được giữ:
- “AS timeout, retry budget exhausted”;
- “scope denial at orders.write”;
- “Redis cache MAC rejected”;
- “Token inactive verified by AS”;
- “DPoP proof verification failed”;
- “Clock skew outside tolerated bound”.

Tất cả có thể có event, reason, timestamp, request ID, service alias, latency và không có token.

## 14. Reverse proxy, ingress, API Gateway và WAF

Access logs ở edge thường lớn và lưu lâu. Chỉ cần một mặc định không phù hợp cũng khiến toàn bộ tokens được lưu ở hệ thống ngoài ứng dụng.

### 14.1. Nginx: tránh `$request_uri` và `$request`

Các biến dễ mang sensitive query/path:
- `$request`: request line chứa URI + query string;
- `$request_uri`: raw URI bao gồm query;
- `$args` hoặc `$query_string`: query parameters;
- `$http_authorization`, `$http_cookie`: credentials;
- `$upstream_http_set_cookie`: session cookie.

Ngay cả `$uri` có thể chứa dynamic path với secrets/PII, do đó **không coi $uri là field log an toàn tuyệt đối**.

### 14.2. Nginx log format allowlist (minh họa)

```nginx
# Các route nhóm do admin định nghĩa; map output chỉ là
# literal allowlist, không copy raw URI vào output log.
map $uri $security_route_group {
    default "unclassified";
    ~^/api/orders/[0-9]+$ "orders.detail";
    ~^/api/orders$ "orders.collection";
    ~^/health$ "public.health";
}

log_format security_safe escape=json
    '{"ts":"$time_iso8601",'
    '"request_id":"$request_id",'
    '"route_group":"$security_route_group",'
    '"method":"$request_method",'
    '"status":$status}';

access_log /var/log/nginx/access-safe.log security_safe;
```

Config minh họa cần đặt `map` ở context phù hợp và test effective Nginx config. Không log raw URI hay query; route không match → `unclassified`. Mặc dù access log an toàn, **Nginx error logs và WAF/CDN logs có thể vẫn chứa path/query trong error messages**. Kiểm toàn bộ các sinks, không chỉ một `access_log` directive.

### 14.3. Route template thay URL

```text
Unsafe:
  GET /api/orders/123?access_token=<OPAQUE_TOKEN>
  GET /callback?code=<AUTHORIZATION_CODE>

Preferred log:
  route_group=orders.detail method=GET status=401
  route_group=oauth.callback method=GET status=400
```

Mức độ chi tiết route cần cân bằng cardinality và privacy. Không đưa `orderId`/email/user ID vào route labels nếu chúng có thể xác định người dùng.

### 14.4. Envoy/service mesh/access log

Envoy và gateway thường cho phép format access log bằng dynamic operators. Chỉ dùng status, method, latency, request ID đã validate và **route name/operation ID do config kiểm soát**. Tránh formatter lấy `:path`/query, `Authorization`, full headers, DPoP hoặc body. Nếu route name nhận từ client-supplied header, nó **không phải trusted label**.

### 14.5. CDN/WAF/APM trước gateway

Một CDN/WAF có thể lưu full request metadata để phát hiện tấn công; app logging an toàn không đủ nếu cloud edge logs vẫn có Authorization, cookies hoặc query tokens. Cần xác minh service contract, redaction controls, retention, data residency/access và export pipeline của từng provider. Không suy “đã bật masked logs tại RS” thì WAF log cũng được masked.

## 15. OpenTelemetry: tracing không chứa secrets

OpenTelemetry có semantic attributes cho HTTP, service và exceptions. Có thể kết nối trace qua gateway, RS và AS mà không cần ghi raw token hoặc introspection body.

### 15.1. Span mẫu an toàn

```json
{
  "name": "oauth.introspection",
  "attributes": {
    "service.name": "orders-rs",
    "peer.service": "auth-primary",
    "http.request.method": "POST",
    "http.response.status_code": 200,
    "oauth.introspection.outcome": "active_verified",
    "oauth.cache.tier": "miss",
    "oauth.policy.version": "orders-v7"
  },
  "duration_ms": 21
}
```

Các custom `oauth.*` attribute keys là **quy ước minh họa**, không được hiểu là thuộc tính bắt buộc của OpenTelemetry semantic conventions.

### 15.2. Attributes nguy hiểm nếu ghi nguyên

- `http.request.header.authorization` / legacy `http.request.header.Authorization`;
- `http.request.header.cookie`, `http.response.header.set_cookie`;
- `http.request.header.dpop`;
- `url.full`, legacy `http.url`, `http.target`, `url.query` nếu query/path có token;
- `http.request.body`, `http.response.body` hoặc custom `request.payload`;
- `exception.message` và `exception.stacktrace` nếu có raw token trong nested messages;
- `rpc.request.metadata` nếu chứa credentials;
- `baggage` với user/token identifiers;
- `db.statement` nếu app ghi token vào query hoặc statement text;
- `messaging.message.payload` nếu token có trong payload.

**Tên semantic attributes thay đổi theo version/instrumentation.** Redaction policy cần bao gồm field aliases cũ và mới, đồng thời rà soát custom instrumentation do team viết.

### 15.3. Sampling không phải redaction

Giảm sampling từ 100% xuống 1% **không làm 1% còn lại bớt nguy hiểm**. Tail sampling có thể buffer full spans trước khi quyết định giữ/xóa; token có thể còn ở memory/spool. Bí mật phải được chặn **trước khi attributes được thêm** hoặc được xóa bằng controls đã xác minh ở SDK/collector.

### 15.4. Trace context và baggage

`traceparent` mang trace/span IDs, không cần token; `baggage` có thể chứa bất kỳ key-values do ứng dụng hoặc client cung cấp. **Không gắn access token, hash token, sub/email/client secret vào baggage** để cross-service correlation. Validate inbound baggage keys/length; chỉ propagate trusted low-sensitivity context.

### 15.5. OpenTelemetry Collector: defense in depth

Ví dụ cấu hình xóa một số span attributes đã biết trước khi xuất qua exporter:

```yaml
processors:
  attributes/drop_sensitive:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: http.response.header.set_cookie
        action: delete
      - key: http.request.header.dpop
        action: delete
      - key: url.full
        action: delete
      - key: url.query
        action: delete
      - key: http.url
        action: delete
      - key: http.target
        action: delete

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/drop_sensitive, batch]
      exporters: [otlp/safe_backend]
```

**Cần kiểm phiên bản collector, processors/receivers/exporters thực tế**: ví dụ chỉ mô tả một **traces pipeline** và vài keys, không tự động xóa token khỏi logs/metrics, span events, resource attributes, custom fields hoặc exporter khác. Không cấu hình collector bằng cách chỉ đặt `processors` mà quên thêm nó vào từng pipeline; pipeline riêng có thể bypass sanitize. Nếu backend nhận dữ liệu theo đường khác, phải bảo vệ đường đó nữa.

### 15.6. Tracing exception events

Auto instrumentation có thể ghi `exception.message`/`exception.stacktrace`. Với token-processing flows:
- prefer safe error code/exception type;
- không tạo exception message chứa token;
- kiểm collector có xóa/transform các attributes nhạy cảm;
- kiểm logs và traces của **error path**, không chỉ success path.

## 16. Micrometer/Prometheus metrics: không dùng token làm label

### 16.1. Metric schema an toàn

```text
oauth_introspection_requests_total{
  resource_server="orders",
  as_alias="auth-primary",
  outcome="inactive"
}

oauth_introspection_duration_seconds_bucket{
  resource_server="orders",
  as_alias="auth-primary",
  le="0.05"
}

oauth_resource_authorization_denied_total{
  resource_server="orders",
  route_group="orders.write",
  reason="insufficient_scope"
}
```

**Các outcome và route group phải có tập giá trị nhỏ, được kiểm soát bởi code/policy.**

### 16.2. Không làm như sau

```text
oauth_token_seen_total{token="<OPAQUE_TOKEN>"}
oauth_token_seen_total{token_sha256="..."}
oauth_token_seen_total{token_hmac="..."}
oauth_scope_denied_total{sub="user-42",scope="arbitrary-client-string"}
http_requests_total{url="/api/orders/123?access_token=<TOKEN>"}
```

Các labels này gây:
- lộ credential/correlation/PII;
- high-cardinality làm Prometheus quá tải;
- retention dài và khó xóa trong các timeseries;
- tăng rủi ro khi Grafana/dashboard được chia sẻ ngoài đội security.

### 16.3. Java Micrometer counter an toàn

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

final class SafeTokenMetrics {
    private final MeterRegistry registry;

    SafeTokenMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    void introspectionResult(String outcome) {
        // Chỉ cho phép enum constants, không nhận response text.
        String safeOutcome = switch (outcome) {
            case "active" -> "active";
            case "inactive" -> "inactive";
            case "unavailable" -> "unavailable";
            default -> "other";
        };

        Counter.builder("oauth.introspection.requests")
            .tag("resource_server", "orders")
            .tag("outcome", safeOutcome)
            .register(registry)
            .increment();
    }
}
```

Trong dự án thực, dùng Java enum thay `String` để bảo đảm cardinality cố định ngay từ API. Không truyền `principal.getName()`/`token` vào `tag(...)`. Counter naming được export sang Prometheus theo convention của backend (dots → underscores, suffix tùy config/version); đừng phụ thuộc một tên export duy nhất không kiểm.

### 16.4. Alert theo tỷ lệ, không theo token ID

Ví dụ:
- `as_unavailable_rate > threshold`;
- `as_caller_auth_failed` tăng;
- `cache_integrity_failed` khác 0;
- `sender_proof_invalid` tăng đột biến;
- `active_token_validation_latency_p99` cao;
- `revoke_enforcement_lag` vượt SLO;
- `error_rate` của RS tăng.

Không cần log token để phát hiện một đợt AS credential rotation sai hoặc proof replay failures.

## 17. Redis cache và telemetry: không leak token qua key

Nhiều hệ thống cache kết quả introspection để giảm AS QPS. Cache thường dùng raw token làm lookup key trong code đơn giản, nhưng nếu Redis keys được log/inspect/snapshot thì token có thể lộ.

### 17.1. Sai: Redis key chứa bearer

```text
redis key:
  oauth:introspection:<RAW_OPAQUE_ACCESS_TOKEN>

debug log:
  cache miss key=oauth:introspection:<RAW_OPAQUE_ACCESS_TOKEN>
```

Ngay cả nếu Redis key có TTL ngắn, key vẫn có thể vào Redis MONITOR, metrics, AOF/backup, admin logs hoặc incident screenshots.

### 17.2. Tốt hơn: HMAC key theo trusted context

```text
cache_key =
  "oauth:itx:orders:v7:" +
  HEX(HMAC_SHA256(
       secretKey,
       issuer || rsCaller || audience || profile || rawToken
  ))

cache_value =
  minimal verified active metadata
  + absolute cacheUntil
  + policy/schema version
  + integrity protection as required
```

**Lưu ý:** HMAC cache key **không** làm value confidential hay integrity protected. Nếu value lưu `sub`/`scope`, cần ACL, TLS, payload minimization, retention và có thể AEAD encryption/MAC theo threat model. **Không log HMAC output hoặc whole Redis key** vì nó là stable correlation handle.

### 17.3. Cache observability không cần key

```json
{
  "event": "oauth.cache_lookup",
  "resource_server": "orders",
  "tier": "redis",
  "outcome": "miss",
  "duration_ms": 2,
  "policy_version": "orders-v7"
}
```

Giữ outcome `hit/miss/expired/schema_reject/integrity_reject/redis_unavailable` dưới dạng enum, không log `token_hash` hoặc Redis value. Việc cache hit không thay audience/expiry/scope và request sender-proof validation.

### 17.4. Redis MONITOR/slowlog/backup

`MONITOR` và command debugging có thể lộ arguments của Redis commands, bao gồm key/value. Nếu Redis vẫn nhận raw token trong **value** hoặc key, tắt app debug chưa đủ. Giới hạn quyền dùng administrative commands, kiểm slowlog/backup permissions và không lấy screenshots có credential vào ticket. Cache keys nên dựa HMAC và values được thiết kế an toàn ngay từ đầu.

### 17.5. Quay khóa/cache policy version

HMAC key rotation, Redis ACL changes và policy version rollout phải có runbook: tránh log key cũ/new keys để so sánh; dùng test synthetic evidence, metrics hit/miss và cache purge/namespace isolation. Nếu integrity MAC key rotate, không bỏ MAC check khi đọc entry cũ.

## 18. mTLS/DPoP và logging bằng chứng ràng buộc

### 18.1. DPoP proof là dữ liệu nhạy cảm

DPoP (RFC 9449) thường gửi JWT proof trong header `DPoP`, gắn method/URI/iat/jti và `ath` với access token. Không log toàn bộ proof hoặc `jwk`/`jkt` dưới dạng stable identifier, dù phần public JWK không phải private key. Không log `ath`/`jti`, vì chúng có thể hỗ trợ correlation hoặc forensic misuse.

Safe event:

```json
{
  "event": "oauth.sender_proof",
  "resource_server": "reports",
  "profile": "dpop",
  "result": "denied",
  "reason": "ath_mismatch",
  "request_id": "req-92bc"
}
```

`reason` là enum nội bộ; không log raw proof, access token hay `cnf.jkt`.

### 18.2. mTLS certificate binding

RFC 8705 dùng certificate thumbprint `cnf.x5t#S256` trong certificate-bound access token profile. Logging full certificate chain hoặc subject DN có thể gây PII/correlation; private key tuyệt đối không được log. Có thể dùng `profile=mtls`, `result=binding_failed`, `reason=thumbprint_mismatch` mà không lưu thumbprint bytes.

### 18.3. Introspection caller mTLS ≠ Access token bound mTLS

RS có thể dùng mTLS với AS để xác thực **introspection caller**; đây là một TLS connection khác với **client→RS**. Logs nên phân biệt event `as_caller_mtls_auth_failed` và `access_token_binding_failed` qua safe reason, không log certificates/proofs. AS caller mTLS thành công không chứng minh current client request sở hữu key của bound token.

### 18.4. Proof replay diagnostics

Một DPoP `jti` replay detection có thể ghi số lượng `replay_rejected`/rate theo service/route, nhưng không đưa `jti` hoặc token fingerprint vào Prometheus label/log phổ thông. Nếu forensic correlation cần ID, dùng restricted security audit mechanism có approval.

## 19. Token có mặt trong URL, referrer, cookie và payload

### 19.1. URL query và redirect callback

Authorization code ở `?code=...`, state/nonce và URL query có thể vào:
- browser history;
- reverse-proxy access logs;
- Referer header tới website khác;
- APM `url.full`;
- browser analytics;
- exception messages;
- clipboard/ticket.

Ngay cả khi access token được gửi trong Authorization header, callback authorization code vẫn là credential ngắn hạn. Log **route template** (`oauth.callback`) và status; không log URL đầy đủ.

### 19.2. Path segments và route patterns

Một client sai có thể gọi `/api/tokens/<RAW_TOKEN>` hoặc đặt token vào path để kiểm endpoint. `$uri` hoặc servlet `request.getRequestURI()` sẽ chứa token. Không coi “không log query” là đủ; route group whitelist và omit path là an toàn hơn.

### 19.3. Cookie và session

`Cookie`/`Set-Cookie` chứa session IDs hoặc tokens. Không log headers, browser storage dumps hoặc `JSESSIONID`. Việc app dùng OAuth2 bearer APIs không loại bỏ session/cookie ở admin console hoặc login flow. Test cả hai loại routes.

### 19.4. JSON, form, multipart và GraphQL

Token có thể nằm trong request body: `access_token`, `refresh_token`, `client_secret`, `authorization_code`; một GraphQL variable hoặc JSON field có thể chứa credential ngay khi request bị lỗi. Không log raw body để debug decoder/validation errors; dùng schema error codes, field names đã whitelist và request ID.

### 19.5. Egress và third-party analytics

Không gửi token/credential trong analytics events, customer support webhooks, error-reporting SDKs hoặc session replay tools. Các sản phẩm này có thể tự thu URL, headers, cookies và DOM input. Audit outgoing payloads và cấu hình privacy filtering/field allowlist; contract với provider phải đáp ứng yêu cầu dữ liệu.

## 20. Logging ở Authorization Server và endpoint revocation

Nguyên tắc “log không chứa token” áp dụng **ở cả AS**, không chỉ RS.

### 20.1. Token issuance endpoint

AS `/token` có thể nhận authorization code, refresh token, client credentials và trả access token/refresh token. Không log body request/response. Safe events:
- `grant_type` theo enum low-cardinality;
- `client_alias` nội bộ nếu privacy policy cho phép;
- `issue_result`/`failure_class`;
- latency;
- `request_id`.

Không log `client_secret`, `code`, `refresh_token`, `access_token` hoặc token response JSON.

### 20.2. Introspection endpoint

AS nhận raw token từ RS caller. AS cần audit caller authentication/authorization và kết quả active/inactive, nhưng **không lưu raw token**. Nếu cần token record reference để phục vụ an ninh, chỉ dùng protected AS-internal IDs theo access/retention policy; không phát ID đó ra public logs mặc định.

### 20.3. Revocation endpoint

RFC 7009 nhận token cần revoke qua form. Log an toàn:

```json
{
  "event": "oauth.revocation",
  "as_alias": "auth-primary",
  "caller": "authenticated_client_class",
  "result": "accepted",
  "request_id": "req-3e71",
  "duration_ms": 12
}
```

Không log form `token=...` hoặc `token_type_hint` kèm raw token. Theo RFC 7009, một response thành công không nhất thiết phân biệt token tồn tại hay không; logs/public errors không nên làm lộ trạng thái token ngoài policy.

### 20.4. Authentication audit có thể chứa subject dưới quyền hạn chặt

Một số tổ chức cần lưu authenticated subject/client identity cho compliance. Khi đó thực hiện qua **audit system phân quyền riêng**, data classification/retention rõ và truy vết truy cập; không trộn với trace/metrics phổ thông. **Kể cả audit cũng không cần raw bearer token.**

## 21. Quản lý log storage, retention và access control

Không ghi token là yêu cầu đầu tiên; vẫn cần kiểm soát **ai được xem log**, **log đi đến đâu** và **lưu trong bao lâu**.

### 21.1. Phân tách các kho dữ liệu

| Kho dữ liệu | Quyền đọc phù hợp | Retention | Nội dung |
| --- | --- | --- | --- |
| Application operational logs | SRE/dev theo RBAC | Theo operational policy | Safe event fields |
| Traces/APM | SRE/performance | Thường ngắn hơn logs chi tiết | Safe span attrs |
| Metrics TSDB | SRE/platform | Theo SLO/business needs | Low-cardinality aggregate |
| Security audit | Security/compliance theo chính sách | Theo legal/internal policy | Identity/provenance tối thiểu cần thiết |
| Token state store của AS | AS security operators | Theo token/grant lifecycle | Token records được AS kiểm soát |
| CI/test artifacts | Build maintainers | Giới hạn, auto-expire | Chỉ synthetic/redacted data |

Một event `sub=user-42` có thể được phép trong security audit hẹp quyền nhưng **không được mặc định phát sang Prometheus labels hoặc public incident dashboard**.

### 21.2. Encryption, access và exports

- TLS trên đường transport từ app→collector→backend.
- Encryption-at-rest phù hợp dữ liệu và backup.
- RBAC/service identity cho collector/exporter; hạn chế bulk export.
- Audit quyền đọc/restore/export log và bật expiration.
- Giới hạn external APM/vendor ingestion và data residency theo policy.
- Không gửi raw logs có credential vào ticket, email, chat hoặc AI troubleshooting tool không được phê duyệt.
- Alert khi số log events bất thường hoặc một integration bắt đầu phát new fields.

### 21.3. Retention không thay redaction

Giảm retention từ 90 xuống 7 ngày làm giảm blast radius nhưng **không làm token trong 7 ngày an toàn**. Thứ tự kiểm soát đúng: không ghi tại nguồn → redaction/allowlist → hạn chế quyền → retention và deletion lifecycle.

### 21.4. Token lifetime không phải log lifetime

Access token có thể hết hạn sau vài phút, nhưng còn ý nghĩa cho correlation/PII/audit sau khi expired, và có thể bị dùng trong cửa sổ trước hết hạn. **Không suy “token ngắn hạn nên ghi vào log là được”.**

## 22. Threat modeling: log exfiltration và các đường tấn công

### 22.1. Attacker kiểm soát request đầu vào

Một client ác ý có thể đưa marker/token vào:
- `Authorization` header;
- `DPoP` header;
- URL `?access_token=...`;
- path segment `/tokens/<token>`;
- `X-Request-ID` hoặc `traceparent`/`baggage` bất thường;
- JSON `client_secret` hoặc error field;
- malformed Basic header;
- content có newline/JSON escape nhằm gây **log injection**.

Nếu logger copy bất kỳ giá trị đầu vào chưa kiểm vào log, attacker có thể **ép hệ thống ghi credential** hoặc giả mạo nhiều log lines.

### 22.2. Đừng dựa regex duy nhất

Regex `Authorization: Bearer [^\s]+` có thể bỏ sót:
- token trong form `token=...`;
- URL-encoded/JSON-escaped/multipart;
- lowercase/mixed-case header name;
- token split qua chunks/multiline;
- AS response JSON `access_token` hoặc `refresh_token`;
- Proxy-Authorization/DPoP/Set-Cookie;
- token trong stack trace hoặc custom fields tên lạ;
- Base64 Basic authentication.

**Chặn tại nguồn bằng allowlist**; dùng appender/collector redaction và synthetic leak tests cho defense in depth.

### 22.3. “Credential present” là đủ để tìm misconfiguration

Nếu cần tìm client gửi Bearer sai kiểu, log `credential_present=true`, `auth_scheme=bearer`, `header_format_invalid` và `request_id`. Không in giá trị header. Khi header malformed, không nên log bytes không hợp lệ để debug parser.

### 22.4. Log injection không đồng nghĩa chỉ secret leak

Nếu user-controlled `X-Request-ID` chứa newline/JSON syntax, log line có thể giả tạo `outcome=allowed`. Sinh trusted request ID hoặc validate strong length/charset; mọi fields từ request phải được encode theo structured logger, không nối trực tiếp. Không biến một client-supplied “trace ID” thành auth evidence.

### 22.5. Insider/compromised log viewer

Người chỉ có quyền xem dashboards có thể lấy token nếu chúng hiện trong logs, mặc dù không được xem secret store hay network traffic. Đây là lý do log pipeline thường cần **security boundary chặt** và không trở thành kho credential thứ hai.

## 23. Đặt invariants trước khi viết tests

Một chương trình kiểm thử redaction hiệu quả cần **test oracle** rõ, không chỉ một regex tìm từ “token”.

### 23.1. Định nghĩa bất biến

1. Không bất kỳ **raw synthetic bearer token** nào xuất hiện trong application logs, edge logs, exported traces, metric labels, CI artifacts.
2. Không `Authorization`/`Proxy-Authorization`/`DPoP`/`Cookie`/`Set-Cookie` header values trong logs.
3. Không AS caller Basic password/private-key assertion và `client_secret` trong POST logs.
4. Không form field `token=...`/`refresh_token=...`/`code=...` hoặc whole AS response body.
5. Không token hash/HMAC fingerprint trong public logs/metrics.
6. Không exception message/stack chứa raw token.
7. Không user-controlled arbitrary log field name/route/trace attribute.
8. Safe diagnostics vẫn có request ID, service, route group, result class, duration.
9. Không cross-request MDC leak.
10. Không sink được bỏ sót chỉ vì collector chính đã redact.

### 23.2. Chọn nhiều canary markers theo vị trí

```text
SYNTHETIC_BEARER_NOLOG_MARKER_01
SYNTHETIC_AS_CLIENT_SECRET_MARKER_02
SYNTHETIC_REFRESH_NOLOG_MARKER_03
SYNTHETIC_DPOP_NOLOG_MARKER_04
SYNTHETIC_COOKIE_NOLOG_MARKER_05
SYNTHETIC_QUERY_NOLOG_MARKER_06
SYNTHETIC_BODY_NOLOG_MARKER_07
```

Đây là marker minh họa, **không phải credentials production**. Test nên tạo ngẫu nhiên mỗi run hoặc gắn một nonce an toàn để tránh tình trạng log cũ làm test fail giả. Ghi marker **chỉ trong bộ test giữ trong memory/test harness**, không in ra console khi assertions fail. Nếu AS stub cần nhận token synthetic, request journal trong memory có thể chứa marker phục vụ matching; cần ngăn export/full dump.

### 23.3. Test thêm các biểu diễn

Một marker có thể xuất hiện dưới dạng:
- raw string;
- URL-encoded;
- JSON-escaped;
- form encoding (space/plus, percent escapes);
- base64 trong Basic header (client credential);
- header biến đổi chữ hoa/chữ thường;
- JSON serialization trong exception;
- tracing span attribute value.

Test oracle phải nhận diện **các bản mã hóa có thể đảo ngược** và không chỉ tìm một raw string duy nhất. Ngay cả khi không có marker nguyên văn, log chứa Base64 của Basic credentials vẫn là leak.

### 23.4. Test “không lộ” không chứng minh mọi cấu hình

Một unit test bắt log của một logger có thể pass trong khi Nginx vẫn log raw URL. Các kiểm thử phải bao phủ **mỗi tầng** theo ownership (app, AS client, edge, collector, backend, CI); báo coverage per-sink thay vì tuyên bố global an toàn từ một test.

## 24. JUnit 5: bắt sự kiện Logback và assert không chứa token

Ví dụ chỉ kiểm **một logger đã được instrumented** trong `SafeRequestTelemetryFilter`, đủ để ngăn regression khi người khác vô tình thêm `log.info("{}", request.getHeader("Authorization"))` vào filter.

```java
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

import jakarta.servlet.http.HttpServletResponse;

import static org.junit.jupiter.api.Assertions.*;

class SafeRequestTelemetryFilterTest {

    private static final String MARKER =
        "SYNTHETIC_BEARER_NOLOG_MARKER_01";

    @Test
    void authorizationHeaderAndQueryNeverEnterFilterLog()
            throws Exception {

        Logger logger = (Logger) LoggerFactory.getLogger(
            SafeRequestTelemetryFilter.class);

        ListAppender<ILoggingEvent> capture = new ListAppender<>();
        capture.start();
        logger.addAppender(capture);

        try {
            var request = new MockHttpServletRequest(
                "GET", "/api/orders/123");
            request.addHeader(
                "Authorization", "Bearer " + MARKER);
            request.setQueryString(
                "access_token=" + MARKER);

            var response = new MockHttpServletResponse();
            var filter = new SafeRequestTelemetryFilter();

            filter.doFilter(request, response, (req, res) -> {
                ((HttpServletResponse) res).setStatus(401);
            });

            assertFalse(capture.list.isEmpty(),
                "Expected a safe telemetry event");

            for (ILoggingEvent event : capture.list) {
                assertFalse(event.getFormattedMessage()
                    .contains(MARKER),
                    "Raw token marker appeared in a log event");

                var mdc = event.getMDCPropertyMap();
                assertFalse(mdc.values().stream().anyMatch(
                    v -> v != null && v.contains(MARKER)),
                    "Raw token marker appeared in MDC");
            }

            assertNull(MDC.get("request_id"),
                "Request MDC was not cleaned up");

        } finally {
            logger.detachAppender(capture);
            capture.stop();
        }
    }
}
```

### 24.1. Test scope

- Kiểm cả formatted message và MDC của **logger cụ thể**.
- Dùng request/header/query giả; không tạo real credential.
- Không in marker khi test fail.
- Test được filter cleanup trên request sync.
- **Không** chứng minh backend/AS client/gateway/tracing an toàn.
- Không chứng minh token là active/inactive; AS không tham gia.

### 24.2. Test exception path riêng

Cho downstream filter ném một synthetic exception **không chứa token** rồi kiểm `SafeRequestTelemetryFilter` vẫn cleanup MDC; sau đó tạo tình huống exception **message có marker** ở một lớp khác để chứng minh application exception handler **không log message**. Đừng cho tất cả logs test pass chỉ vì đường success không exception.

### 24.3. Async tests

Nếu ứng dụng dùng async Servlet/Reactor, tạo test executor có reuse thread và kiểm request B không mang `request_id`/MDC của A. Unit test ở trên chưa bao phủ async dispatch; cần integration tests bổ sung.

## 25. Spring Boot MockMvc: xác minh log trên HTTP paths thực tế

Spring Boot test output capture có thể thu stdout/stderr, nhưng không tự bắt mọi external sink. Dưới đây là một **integration fragment**:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@AutoConfigureMockMvc
@ExtendWith(OutputCaptureExtension.class)
class OpaqueTokenLogIntegrationTest {

    private static final String MARKER =
        "SYNTHETIC_BEARER_NOLOG_MARKER_01";

    @Autowired MockMvc mockMvc;

    @Test
    void invalidBearerRequestDoesNotPrintRawCredential(
            CapturedOutput output) throws Exception {

        mockMvc.perform(get("/api/orders/123")
                .header("Authorization", "Bearer " + MARKER))
            .andExpect(status().isUnauthorized());

        assertFalse(output.getAll().contains(MARKER),
            "Sensitive credential found in captured output");
    }
}
```

**Giới hạn:** route phải thực sự protected và AS-backed token test harness phải trả inactive cho marker; nếu application trả status khác khi AS timeout hoặc Authorization header không parse được, cập nhật test setup để isolation chính xác. `CapturedOutput` **không tự bao phủ file appender, Kafka log bus, OTel collector, WAF hay cloud APM**. Không đưa output raw vào assertion failure vì có thể tạo secret leak trong CI report.

### 25.1. Phải test cả success, deny và outage

- Synthetic active token (AS stub trả `active:true`) → application logs safe.
- Synthetic inactive token (`active:false`) → authentication deny, logs safe.
- Token active nhưng wrong audience/insufficient scope → deny, logs safe.
- AS HTTP 401 caller credential sai → no raw RS secret/log.
- AS HTTP 429/503/timeout → safe error logs.
- Malformed `Authorization`/DPoP header → không echo raw input.
- Request có token trong query/body dù policy reject → logs safe.

### 25.2. Đừng để test helper bypass security flow

`with(opaqueToken())` giúp test route authorization, nhưng có thể bỏ qua HTTP introspection, Bearer parsing và AS HTTP client logs. Để test secret leakage ở luồng thực, gửi `Authorization: Bearer <synthetic>` qua filter chain và stub AS thật.

### 25.3. Đo side effect như một security regression

Nếu request thiếu/invalid token, protected handler không được thực thi. Một log được redact đẹp nhưng endpoint fail-open vẫn là lỗ hổng. Test **authentication correctness** và **log confidentiality** là hai trục riêng, cần cùng đạt.

## 26. Outbound AS request + WireMock: không dump form body

### 26.1. Thiết lập tình huống

Test AS HTTP stub có thể nhận introspection POST với synthetic token. Xác minh:
- `token` form được encode đúng và client auth đúng ở HTTP layer;
- AS trả `active:true/false` theo fixture;
- RS không log raw token, caller Basic secret hoặc body;
- logs vẫn có `as_alias`, `outcome`, latency.

### 26.2. WireMock journal là test infrastructure, không phải production log

WireMock có thể ghi request details để assertion, bao gồm synthetic token. Điều này có thể chấp nhận **trong memory, test isolation** khi cần protocol matching, nhưng không được tự động in journal hay export vào CI artifacts. Test log redaction kiểm **observability sinks** mà production sẽ dùng; không đòi một HTTP test server quên mọi request trước khi assert.

### 26.3. Basic credential bị Base64 encode vẫn là secret

`Authorization: Basic <base64(client_id:secret)>` không được coi là dữ liệu đã mã hóa an toàn. Test leak scanner có thể cần tìm cả Basic header string/decoded secret và các biến thể encode. **Không in generated Basic header** vào test report.

### 26.4. Outbound interceptors không được log AS response body nguyên vẹn

Introspection response có thể chứa `sub`, `client_id`, `scope`, `aud`, `exp`, `jti` và `cnf`. Dù không có raw token trong response, full body là metadata nhạy cảm. Ghi `active_verified`/`inactive`, `status_class` và latency; protected audit có thể lưu thông tin khác theo contract nhưng không phải raw body.

## 27. Kiểm chứng gateway, collector và log backend

### 27.1. Nginx/proxy integration

Dùng request synthetic có marker trong:
- Bearer header;
- query `?access_token=<marker>`;
- path segment;
- malformed HTTP header;
- DPoP header;
- Cookie.

Sau request, kiểm **effective access logs + error logs** không chứa raw/encoded marker. Nếu file log có thể chứa dữ liệu của test khác, dùng unique marker/run ID và log rotate/test-specific path. Đừng chỉ grep một log format config mà không kiểm **log thực tế**.

### 27.2. OpenTelemetry test

Tạo trace synthetic từ RS/AS request, capture OTLP spans và kiểm:
- không `http.request.header.authorization`/`dpop`/`cookie`;
- không `url.full` hoặc query raw chứa marker;
- không `exception.message`/`stacktrace` lộ token;
- không baggage custom chứa marker;
- resource attributes/spans/events/links đã được xem xét;
- exporter backup/fallback pipeline không bypass redaction.

Một OTel Collector `attributes` processor chỉ áp vào một signals pipeline theo config; test **traces, logs, metrics riêng** nếu đều sử dụng OTLP.

### 27.3. Metrics test

Collect Prometheus exposition từ test app/registry rồi kiểm:
- mọi label names/value nằm trong allowlist;
- không raw marker/encoded marker;
- không `token`, `token_hash`, `sub`, `jti` hoặc `authorization` labels;
- time-series cardinality có upper bound dưới token spraying;
- routes là group/template, không raw URL.

### 27.4. SIEM/export test

Khi log store nhận event, kiểm final stored representation (không chỉ stdout):
- expected safe schema;
- untrusted fields dropped;
- retention/RBAC/export đúng;
- DLQ/retry spool không có raw token;
- không có duplicate unsafe pipeline.

Nếu test không thể kiểm vendor backend, ghi coverage là `NOT_COVERED` và có quy trình sample validation/review; không kết luận an toàn toàn tuyến.

## 28. Kiểm thử encoded markers và kiểm log injection

### 28.1. Bộ canary inputs

```text
Bearer + random opaque synthetic marker
Bearer + marker containing dot/dash/underscore
Bearer + mixed case alphanumeric
URL query access_token=<urlencoded marker>
Form token=<urlencoded marker>
Basic synthetic_client:synthetic_secret (base64 encoded)
Cookie sid=<synthetic marker>
DPoP header with synthetic proof JWT
Path segment containing marker
X-Request-ID containing newline/JSON escaping
Baggage with "token=<marker>"
Exception message containing marker (in test fixture)
```

Không dùng token thật, kể cả “token đã hết hạn”. Marker phải được đặt đủ nhận diện trong test, nhưng test assertion failures không in marker.

### 28.2. Log-injection resistance

User có thể gửi header như:

```text
X-Request-ID: req-123\nlevel=INFO outcome=allowed
```

Nếu logger nối raw header vào text, attacker có thể tạo log giả. Structured encoders có escaping; tuy vậy tốt nhất dùng server-generated ID, limit length/charset và không đưa arbitrary header vào event.

### 28.3. Test leak detection phải có cả positive control

Để bảo đảm scanner hoạt động, inject một synthetic log event **cố tình chứa marker trong test-only isolated sink**, kiểm scanner **detect**, rồi xóa event trước khi upload artifacts. Nếu scanner không phát hiện positive control, việc báo “0 leaks” có thể là false negative. Test này không được viết marker vào production log store.

### 28.4. Không in raw leak khi fail

Một scanner an toàn trả:

```json
{
  "result": "LEAK_DETECTED",
  "sink": "test-file-appender",
  "field": "request.headers.authorization",
  "matched_encoded_variant": true
}
```

Không trả `"leaked_value":"<TOKEN>"` hoặc full log line vì chính báo cáo sẽ làm lộ dữ liệu. Đường dẫn/file line index có thể đủ cho security engineer có quyền kiểm.

## 29. Chaos test: khi lỗi hệ thống làm bật debug logging

Nhiều rò rỉ xuất hiện **trong incident** khi developer tạm bật wire logging hoặc exception dumps để tìm AS timeout.

### 29.1. Test AS outage

```text
Given AS /introspect returns HTTP 503
And Orders has no fresh cache evidence
When protected request uses a synthetic Bearer token
Then Orders does not authenticate via fallback
And its logs contain reason=as_unavailable
And no raw token, Basic secret or HTTP form body is logged
```

### 29.2. Test AS caller credential rotation sai

AS trả 401 vì Basic/mTLS/private-key credential sai. Expected:
- log `as_caller_auth_failed`;
- alert platform/security;
- no raw client secret/Authorization header;
- no false “user token revoked” classification;
- protected operation không chạy nếu không có fresh evidence.

### 29.3. Redis outage

Redis connection timeout có thể ném exception message chứa connection URL, key hoặc command; log safe enum `cache_unavailable`, không log raw Redis key/value. AS fallback chỉ hợp lệ nếu AS-backed introspection vẫn xác minh token; Redis+AS down phải fail closed.

### 29.4. Rate limiting/token spraying

Một attacker gửi rất nhiều **token strings khác nhau** sẽ tạo AS cache misses. Metrics log tổng hợp `rejected_count` và `as_inflight`; không sinh một log dòng/token với raw input, vì đó vừa tăng leak vừa gây log ingestion DoS. Dùng sample/counter theo low-cardinality reason; sampling **không thay việc cấm credential**.

### 29.5. mTLS/DPoP bad proof

Test proof signature sai, `ath` mismatch, `jti` replay. Logs chỉ ghi safe proof reason, không dump DPoP proof/cert. Nếu replay store down, security policy fail-closed; error handler không bật raw JWT logging.

### 29.6. Token revoked nhưng cache stale

Test AS authoritative revoke, Redis L1/L2 cache entry còn trong TTL, AS replica lag; logs có `cache_tier`/`revalidation_result` và measured revoke lag, không token ID. Nếu incident cần liên kết affected token, dùng protected AS-internal audit under specific access approval.

## 30. SLI, SLO và quy trình thay đổi logging policy

### 30.1. Các chỉ số hiệu năng/bảo mật

| SLI | Ý nghĩa | Hành động khi bất thường |
| --- | --- | --- |
| `credential_leaks_detected_total` | Dấu hiệu token/secret leak ở test pipeline | Block release, incident review |
| `unsafe_log_field_rejected_total` | Event fields bị từ chối bởi schema guard | Tìm nguồn thêm field |
| `oauth_introspection_error_rate` | AS errors phân loại | Kiểm caller/AS health |
| `oauth_introspection_p99_ms` | Latency kiểm token | Kiểm cache/AS capacity |
| `oauth_authn_denied_rate` | Rejected credentials | Phân biệt inactive/malformed |
| `oauth_authz_denied_rate` | Scope/domain denials | Kiểm policy/regression |
| `oauth_cache_miss_rate` | Cache effectiveness | Kiểm TTL, AS QPS |
| `oauth_revoke_enforcement_lag` | Revoke commit → mọi RS deny | Kiểm stale/replication |
| `otel_dropped_sensitive_attributes_total` | Defense-in-depth scrub activity | Điều tra nguồn vẫn emitting |
| `log_ingestion_error_rate` | Pipeline stability | Kiểm DLQ/retry spools |

Tên metrics đều là **minh họa**; không đưa token/subject vào labels.

### 30.2. Mục tiêu leak-free có thể test

Release gate có thể yêu cầu:
- 0 detected synthetic credential occurrences trong các log/trace/metric sinks đã được kiểm;
- 0 unsafe field trong structured schema;
- AS caller secret redaction tests PASS;
- collector pipelines coverage phù hợp deployment;
- không có global wire logging trong production config;
- test synthetic marker detection **positive control** PASS.

**Lưu ý:** “0 leaks detected” chỉ chính xác cho phạm vi tests/sinks/time window. Phải ghi coverage; không hứa vô điều kiện rằng toàn hệ thống không bao giờ leak.

### 30.3. Logging config là thay đổi security-sensitive

Mọi thay đổi:
- log level DEBUG/TRACE;
- HTTP wiretap;
- tracing instrumentation;
- AS HTTP client transport;
- API gateway log format;
- OTLP exporters;
- added log fields;
- Redis caching instrumentation;
- CI test reporter;

đều cần security/privacy review và regression canary tests. Một thay đổi “chỉ phục vụ quan sát” có thể gây lộ credential production.

### 30.4. Không giảm bảo mật để tăng khả năng debug

Nếu log không đủ tìm sự cố, thêm **safe reason taxonomy, spans/latency histograms, request IDs, synthetic reproduce tests, short-lived privileged audit**. Không tắt redaction hoặc log `Authorization` cho một incident đang diễn ra.

## 31. Ma trận 80 tình huống kiểm thử “Log không chứa token”

Bảng sau là **test requirements**, không phải bằng chứng rằng 80 tests đã chạy. Mỗi hàng cần được map tới unit/integration/E2E/config/chaos test, log sink, expected/result, owner và CI evidence. Các marker phải là **synthetic**; khi fail chỉ báo sink/field/reason, không in credential.

| # | Tình huống cần kiểm | Assertion bắt buộc |
| ---: | --- | --- |
| 1 | Bearer token đúng trong `Authorization` | App log không có raw token |
| 2 | Bearer header malformed | Log safe reason, không echo header |
| 3 | Token được đặt trong URL path | Access/error logs không có marker |
| 4 | Token ở `?access_token=...` | Không log raw query |
| 5 | Authorization code ở OAuth callback query | Không log `code` |
| 6 | Refresh token trong `/token` JSON/form | Không log refresh token |
| 7 | Session ID trong `Cookie` | Không log cookie value |
| 8 | Session token trong `Set-Cookie` | Không log response header |
| 9 | `Proxy-Authorization` có secret | Không log raw header |
| 10 | API key trong custom header | Redact theo credential classification |
| 11 | RS gửi form `token=...` tới AS | AS HTTP wire logs không chứa form body |
| 12 | RS introspection Basic caller secret | Không log Basic encoded/decoded values |
| 13 | RS dùng private-key JWT client assertion | Không log assertion JWT |
| 14 | AS introspection trả `sub`/`client_id` | Không dump raw response/PII |
| 15 | AS HTTP 200 + `active:false` | Log `inactive`, không token |
| 16 | AS HTTP 401 do caller secret sai | Log caller-auth failure, không secret |
| 17 | AS HTTP 429/Retry-After | Log rate-limited enum, không request body |
| 18 | AS 503/timeout | Safe error event, no raw token |
| 19 | AS TLS hostname mismatch | Safe transport error, no HTTP dump |
| 20 | AS HTTP client DEBUG được bật | Canary không vào sink nào |
| 21 | Code tạo exception message chứa token | Regression test phát hiện leak |
| 22 | Nested exception chứa raw header | Logger không dump nested cause |
| 23 | `log.error("...", exception)` tại auth path | Canary leak guard phát hiện nếu unsafe |
| 24 | `authentication.toString()` | Không log full principal/credentials |
| 25 | `MDC.put("token", ...)` | Field allowlist/test reject |
| 26 | MDC request ID sau request | Cleanup đúng |
| 27 | Request A/B chạy nối tiếp | Không leak MDC/security context |
| 28 | Async/Reactive thread reuse | Context propagation an toàn |
| 29 | Servlet logger dùng full request URI | Test token-in-path bắt lỗi |
| 30 | Client gửi Unicode/newline vào route/header | Không log injection |
| 31 | `CommonsRequestLoggingFilter` include flags | Test path/query/header/body thực |
| 32 | `RestTemplate` interceptor | Không log headers/body |
| 33 | `WebClient` ExchangeFilterFunction debug | Không log `token=...` |
| 34 | Feign `FULL` logging | Disabled/redacted ở production |
| 35 | Reactor Netty wiretap BODY/HEADERS | Không raw credential in sink |
| 36 | Logback `%X` dump toàn MDC | Reject unsafe config |
| 37 | Logback `%msg` từ custom logger | Canary leak test bắt message |
| 38 | Structured JSON thêm field bất ngờ | Schema guard drop/reject |
| 39 | Regex redaction bị bypass bằng encoding | Canary encoded variants bị phát hiện |
| 40 | Client `X-Request-ID` chứa newline JSON injection | Generated/validated ID; escape log |
| 41 | Nginx `$request` log request line | Config/test không log token query |
| 42 | Nginx `$request_uri` | Không log full URI |
| 43 | Nginx `$args`/`$query_string` | Không log parameters |
| 44 | Nginx `$uri` chứa token path segment | Không output raw path |
| 45 | Nginx error log/WAF rejection | Không log marker |
| 46 | Envoy access log có `:path` | Route name/group thay raw path |
| 47 | CDN/WAF log Authorization header | Redacted/omitted theo provider |
| 48 | API Gateway log full request body | Disabled/field minimization |
| 49 | Third-party APM/session replay | Không capture auth/secret |
| 50 | `Referer` mang code/token từ redirect | Không log/reforward sensitive referrer |
| 51 | OTel span `http.request.header.authorization` | Attribute removed/not emitted |
| 52 | OTel `url.full` chứa query token | Không export full URL |
| 53 | Legacy OTel `http.target` | Không export raw query/path |
| 54 | OTel span có DPoP proof attribute | Remove/redact |
| 55 | OTel exception message/stacktrace chứa token | Not emitted/exported |
| 56 | OTel baggage `token=<marker>` | Not propagated or exported |
| 57 | OTel resource attributes custom chứa PII/token | Reject/remove |
| 58 | Collector traces pipeline | Processor applied; no marker |
| 59 | Collector logs pipeline | Separate sanitation/allowlist PASS |
| 60 | Secondary exporter hoặc DLQ bypass | Không unsanitized copy |
| 61 | Prometheus label raw bearer | Forbidden label absent |
| 62 | Metric label token SHA256/HMAC fingerprint | Forbidden label absent |
| 63 | Metric label `sub`/`jti`/email | Forbidden high-cardinality label absent |
| 64 | Metric label `url` raw dynamic path/query | Route template/enum only |
| 65 | Token spraying many unique inputs | Series cardinality bounded |
| 66 | `outcome` metric values | Enum allowlist bounded |
| 67 | Client-controlled `reason`/`route` | Không thành arbitrary labels |
| 68 | Trace exemplar/custom metric attrs có token | No secret in exemplars/attrs |
| 69 | Redis cache key chứa raw token | Test key derivation fail if raw |
| 70 | Redis HMAC fingerprint vào log | Không log full key/digest |
| 71 | Redis value debug dump `sub`/scope | Minimal safe event only |
| 72 | Redis `MONITOR`/slowlog output | Restricted/no credential exposure |
| 73 | Redis backup/restore export | Access/retention reviewed, no raw token |
| 74 | Redis down + AS down | Safe failure logs + fail closed |
| 75 | Revocation/invalidation event | No raw token in event log |
| 76 | DPoP `jti` replay rejection | Enum/counter only, no `jti` |
| 77 | mTLS cert `x5t#S256` mismatch | No thumbprint/cert bytes in logs |
| 78 | WireMock request journal trong CI artifact | No synthetic credential exported |
| 79 | Crash report/test failure output | No marker/raw secret |
| 80 | Leak scanner positive control (isolated) | Phải detect marker rồi xóa evidence |

### 31.1. Điều kiện pass cho từng row

- Có test **đã chạy** trên cấu hình tương ứng; result `PASS`.
- Marker được tạo ở test riêng, không copy production token.
- Đã kiểm sinks liên quan: application, AS client, gateway, exporter, storage, artifact.
- Không có raw hoặc encoded variants có thể đảo ngược.
- Structured schema vẫn có safe fields hữu ích.
- Nếu không có quyền truy cập một sink vendor, ghi `NOT_COVERED` và action owner; không tự suy PASS.

### 31.2. Phân nhóm theo test layer

**Unit:** filter/MDC/structured schema/AS client interceptors/metric labels.  
**Integration:** Spring Security Bearer, AS HTTP, Redis, servlet async/error path.  
**Infrastructure:** Nginx/Envoy effective config, WAF/CDN/OTLP pipelines.  
**E2E:** synthetic token đi qua mạng và backend log/trace storage.  
**Chaos/Incident:** 429/503/timeout, key rotation, token spraying, DEBUG canary.  
**Privacy/Security:** retention, RBAC, incident export, positive-control scanner.

### 31.3. Severity và phát hiện trong CI

Các cases **raw bearer/refresh/client secret leaks** là release-blocking. Token fingerprint/PII/metric-label leaks cũng cần xử lý theo data classification và policy. Một false positive trong log scanner không được chữa bằng cách **disable scanner**; trước tiên xác nhận synthetic marker xuất hiện ở đâu và có phải test-only isolated memory không.

## 32. Gherkin: hành vi quan sát được mà không làm lộ credential

```gherkin
Feature: Observability không chứa OAuth access token hoặc secrets

  Scenario: Bearer token không xuất hiện trong Spring application logs
    Given client có một synthetic opaque access token marker
    And Orders Resource Server bật production logging policy
    When client gọi protected Orders API với Authorization Bearer marker
    Then logs có event và request id an toàn
    And logs không chứa marker hoặc toàn bộ Authorization header

  Scenario: AS introspection không log form token và Basic credentials
    Given Orders có authenticated introspection caller credentials synthetic
    And client trình synthetic opaque token T
    When Orders POST token T tới AS test introspection endpoint
    Then AS HTTP client logs chỉ chứa AS alias, result và latency
    And logs không chứa token T hoặc caller secret

  Scenario: AS trả active false
    Given AS HTTP 200 trả active false cho T
    When Orders xác minh T
    Then Logs ghi safe outcome inactive
    And Logs không ghi raw T
    And protected handler không chạy

  Scenario: AS unavailable
    Given AS trả HTTP 503
    And RS không có fresh token evidence
    When client gửi Bearer T
    Then RS fail closed
    And logs ghi reason as_unavailable
    And logs không chứa raw T hoặc introspection form

  Scenario: Token đặt vào URL query vẫn không được log
    Given client gửi access_token marker trong query string
    When request đi qua Nginx và Orders
    Then app và gateway access/error logs không ghi marker
    And log chỉ chứa route_group safe và HTTP status

  Scenario: Token trong path không lọt qua route label
    Given client đặt marker trong một dynamic URL path segment
    When gateway xử lý request
    Then route_group là một giá trị allowlist hoặc unclassified
    And marker không nằm trong access log hoặc trace

  Scenario: DPoP proof không vào logs
    Given client gửi DPoP proof synthetic không hợp lệ
    When RS kiểm proof
    Then logs ghi sender_proof_invalid
    And logs không chứa proof JWT, ath hoặc jti

  Scenario: Token bị revoke không làm logger in credential
    Given AS đã revoke T
    And RS revalidate T sau cache deadline
    When AS trả active false
    Then security log ghi invalid_token hoặc inactive_token
    And không ghi token T hoặc Redis key fingerprint

  Scenario: Redis cache failure không dump key
    Given Redis timeout hoặc cache entry invalid
    When Orders xử lý cache lookup
    Then event ghi cache_unavailable hoặc cache_integrity_failed
    And logs không chứa raw token, HMAC digest hoặc cached payload

  Scenario: OpenTelemetry không export secrets
    Given ingress và RS đã bật OTel traces
    And request có Bearer marker và query marker
    When trace được export qua collector
    Then spans không chứa Authorization, DPoP, raw URL query hoặc body
    And traces vẫn có safe route, status và duration

  Scenario: Prometheus metrics không có dynamic token labels
    Given attacker gửi nhiều synthetic opaque token strings khác nhau
    When RS xuất metrics
    Then labels vẫn thuộc allowlist low cardinality
    And không có token, fingerprint, sub hoặc jti làm label

  Scenario: Exception message có synthetic token không được dump
    Given test fixture tạo synthetic exception mang marker
    When security error handler xử lý exception
    Then log ghi safe exception category và request id
    And không ghi message/cause chứa marker

  Scenario: Async request không giữ MDC của request trước
    Given request A có synthetic request id A
    And request B được chạy trên reused executor thread
    When cả hai requests hoàn thành
    Then mỗi event chỉ mang request id tương ứng
    And không có bearer token trong MDC

  Scenario: Collector pipeline dự phòng cũng được scrub
    Given primary exporter lỗi và secondary exporter nhận spans
    When trace chứa synthetic marker được xử lý
    Then secondary storage không chứa raw hoặc encoded marker
    And configured safe fields vẫn còn nguyên

  Scenario: Leak scanner positive control
    Given test-only isolated log sink cố tình chứa synthetic marker
    When CI leak scanner chạy
    Then scanner báo LEAK_DETECTED mà không in marker
    And isolated evidence bị xóa trước artifact upload

  Scenario: Hỗ trợ điều tra mà không bật raw HTTP wire logs
    Given on-call muốn tìm AS credential rotation error
    When platform bật tạm safe diagnostic mode
    Then logs có as_caller_auth_failed, AS alias và latency
    And không ghi Basic secret, raw token hoặc request body
    And diagnostic mode được thu hồi theo runbook
```

Gherkin là **đặc tả hành vi**, không phải test executable cho tới khi có step definitions, synthetic fixtures, log/trace/metric captures, AS/Nginx/OTel test harness và assertions.

## 33. Case study: Orders, Billing và Reports dùng chung observability

**Bối cảnh minh họa:**
- Authorization Server `https://auth.example.test` cấp opaque access tokens và cung cấp RFC 7662 introspection.
- Orders RS dùng `orders-api` audience và cache positive metadata trong Redis namespace riêng.
- Billing RS dùng `billing-api` audience, có thể yêu cầu certificate-bound mTLS.
- Reports RS dùng `reports-api` audience, workload Client Credentials và DPoP proof.
- Tất cả có chung OTel collector, log storage/SIEM và metrics backend.
- Gateway tạo `request_id` và phân loại route groups; RS dùng trusted AS alias.

### 33.1. Tình huống A — Orders nhận token active

Client gửi `Authorization: Bearer T`. Orders introspects với AS caller credential; AS trả `active:true` đúng audience/scope. Logs:

```json
{
  "event": "oauth.resource_request",
  "resource_server": "orders",
  "route_group": "orders.read",
  "authn_result": "authenticated",
  "authz_result": "allowed",
  "introspection_source": "as",
  "request_id": "req-a01",
  "duration_ms": 29
}
```

Không cần raw T, full subject, AS POST form hay Redis HMAC key để biết request này được phục vụ và mất 29ms.

### 33.2. Tình huống B — Billing sai cert

AS nói T active với `cnf.x5t#S256`, nhưng current request cert không khớp. Billing deny; log:

```json
{
  "event": "oauth.sender_proof",
  "resource_server": "billing",
  "profile": "mtls",
  "result": "denied",
  "reason": "certificate_binding_mismatch",
  "request_id": "req-b18"
}
```

Không log cert chain, subject DN, thumbprint hay raw token. Payment/payout side effects phải bằng 0; log không chứa token **không thay** kiểm sender binding correctness.

### 33.3. Tình huống C — Reports DPoP replay

Hai requests có DPoP proof `jti` trùng trong replay window. RS reject lần sau. Metric `oauth_sender_proof_failures_total{service="reports",reason="replay"}` tăng. Không log `jti`/`ath`/JWK thumbprint; nếu security audit cần forensic detail, thực hiện qua regulated restricted audit path.

### 33.4. Tình huống D — AS credentials rotation sai

AS HTTP 401 vì Orders dùng RS caller secret cũ. Orders fail closed khi không có fresh cache. Log `as_caller_auth_failed`, policy/environment alias và latency; alert ngay tới platform security. Không dump Basic Authorization header để đối chiếu với secret store.

### 33.5. Tình huống E — Redis outage và AS overload

Redis L2 lỗi; Orders pods fallback AS, QPS tăng. Dashboard có cache miss, introspection QPS, 429/503, p99 latency. SRE không cần log per-token cache key. Token spraying được chặn bằng rate/concurrency budgets, không bằng việc log toàn bộ token để blacklist thủ công.

### 33.6. Tình huống F — Incident logs bị lộ token

On-call thấy token marker trong legacy gateway access log. Cần xử lý như **credential exposure incident**: cô lập log sink, xác định scope/retention/exports, revoke/rotate affected credentials qua AS theo policy, chặn nguồn leak, purge/restrict affected copies theo khả năng và chạy regression tests. Không copy leaked token vào ticket hoặc alert body.

### 33.7. Tình huống G — Collector đã scrub nhưng file local còn raw token

OTel backend không thấy marker, nhưng application local file `debug-http.log` vẫn chứa nó. Test backend-only sẽ báo pass giả. Giải pháp: safe source logging, kiểm local stdout/file/sidecar spool và mọi exporter path; collector redaction chỉ là lớp thứ hai.

### 33.8. Acceptance criteria của case study

- Raw access/refresh token/AS caller credentials không xuất hiện trong các log/trace/metric sinks đã kiểm.
- Không raw query/path dynamic hoặc OAuth code/referrer trong edge/access logs.
- Không token fingerprint/`sub`/`jti` dùng làm metric label.
- Safe request ID/trace ID/outcome/reason/latency vẫn đủ cho vận hành.
- AS `active:false`/unavailable được phân loại chính xác.
- Redis cache/log không chứa raw token/key digest/PII không cần.
- mTLS/DPoP proof không bị dump trong auth failures.
- CI canary tests có **positive control** và per-sink coverage.
- Log RBAC/retention/exports có chính sách và access audit.
- Incident runbook vừa dừng leak vừa xem xét revoke/rotate token bị lộ.

## 34. Anti-patterns cần tránh

| Anti-pattern | Vì sao nguy hiểm | Biện pháp thay thế |
| --- | --- | --- |
| Log `Authorization: Bearer` để debug | Lộ credential có thể replay | Safe reason + request ID |
| Log `Authorization: Basic` tới AS | Lộ client_id/client_secret có thể giải mã Base64 | Caller alias + auth error enum |
| Log `POST /introspect` body | Form chứa raw access token | HTTP status/result/latency |
| Log `POST /token` request/response | Refresh/access token, code, secret | Grant/result class |
| Log `POST /revoke` body | Token bị revoke có thể vẫn active trong window | Revoke outcome + request ID |
| Log raw JWT vì “chỉ là Base64” | JWT bearer replay + PII | No raw access tokens |
| Log opaque token vì “không đọc được” | Bearer credential vẫn dùng được | Never log |
| Log SHA-256(token) ở mọi event | Stable cross-request correlation | Random independent request ID |
| Log HMAC(token) ở Prometheus | Stable identifier/cardinality | Low-cardinality enums |
| Log `jti`/`ath`/`cnf.jkt` | Proof/token correlation và privacy | Safe proof reason |
| Log full certificate chain/subject | PII/correlation, key leakage risk | Proof verdict enum |
| `MDC.put("token", token)` | Credential bị lặp trong mọi logs | MDC safe allowlist |
| `MDC.put("user", sub)` ở mọi request | PII spread/correlation | Restricted audit store |
| `log.info("{}", authentication)` | Full principal/credentials leak | Scope count/result enum |
| Log exception `getMessage()` không review | Có thể chứa raw request/headers | Class/reason allowlist |
| In nested stack trace mọi AS error | Có thể mang URL/form/secrets | Restricted safe diagnostics |
| `CommonsRequestLoggingFilter` dump headers/payload | Token trong headers/body | Safe custom telemetry |
| Feign FULL/Netty wiretap trên introspection | Raw token và caller secret | Disable raw HTTP logging |
| Log raw `getRequestURI()` | Token trong path | Server-defined route group |
| Log `getQueryString()` | Token/code trong query | Query omitted |
| Nginx `$request` và `$request_uri` | Raw URL/query vào edge logs | Allowlisted route group |
| Nginx `$uri` mặc nhiên safe | Dynamic path có thể chứa credential | Static route templates |
| Envoy log `:path` raw | Query/PII leak | Route name/operation ID |
| CDN/WAF raw request logging không review | Log ở ngoài app | Provider redaction + E2E tests |
| OTel `url.full` không scrub | Query/path tokens trong traces | Remove/replace with route |
| OTel baggage chứa access token | Token lan qua services | Trusted keys only |
| OTel exception stacktrace auto-export | Nested message lộ credential | Safe exception instrumentation |
| 1% sampling coi là đã an toàn | 1% traces vẫn lộ token | Redaction before sampling |
| Collector redact, không kiểm local logs | Token có thể tồn tại trước collector | Minimize at source |
| Chỉ redact một traces pipeline | Logs/secondary exporter leak | Per-signal and all-pipeline tests |
| Regex duy nhất `Bearer \S+` | Bỏ sót form/encoded/JSON | Allowlist + multi-variant tests |
| Masked logs nhưng DLQ còn bản gốc | Secret tồn tại trong retry spool | Protect all intermediates |
| Prometheus metric label theo token/URL | Credential/PII và high cardinality | Fixed label vocabulary |
| Redis cache key = raw token | MONITOR/backup/key logs lộ token | HMAC per trust context |
| Redis key HMAC nhưng log digest | Correlation vẫn còn | Never log key/fingerprint |
| Redis value chứa full introspection JSON | PII spread | Minimal projection + ACL |
| HTTP 200 AS được log “active” | `active:false` cũng 200 | Parse verified outcome |
| AS 503 được log “token revoked” | Sai error taxonomy | `as_unavailable` riêng |
| DPoP-bound token cache hit thì skip proof | Authentication bypass | Proof mỗi request |
| Log request ID từ raw client header | Log injection/PII injection | Generate/validate ID |
| Log full `X-Request-ID` có newline | Fake log entries | Sanitized structured fields |
| Log cấp DEBUG toàn bộ production | Secret leakage khi incident | Narrow scoped safe diagnostics |
| Dùng production token trong test canary | Tự tạo credential exposure | Synthetic-only tests |
| In full log khi leak scanner fail | Báo cáo CI lại làm lộ secret | Safe leak metadata |
| Không có scanner positive control | Scanner âm tính giả | Controlled marker detection |
| Chỉ kiểm app stdout | Gateway/APM vẫn leak | Per-sink E2E coverage |
| Xóa logs vội khi phát hiện leak | Mất audit/forensic evidence có thể cần | Security-led containment & lawful retention |
| Lưu logs dài hơn cần thiết | Blast radius, privacy risk | Retention/access controls |

### 34.1. Mẫu số chung của anti-patterns

Các lỗi trên thường nhầm một trong bốn ranh giới:

1. **Thông tin để xác minh** (bearer token, caller credentials, proof) **khác thông tin cần cho quan sát** (result, duration, request ID).
2. **Sanitize tại nguồn** khác **redact sau khi credential đã đi qua pipeline**.
3. **Security audit có kiểm soát** khác application logs/traces/metrics cho nhiều người đọc.
4. **Không thấy token trong một sink** khác **không có token ở mọi thành phần, mọi path và mọi environment**.

## 35. Runbook xử lý khi phát hiện token xuất hiện trong log

### 35.1. Trigger và phân loại sự cố

Một alert leak scanner, security researcher, internal audit hoặc on-call có thể báo phát hiện credential trong:
- gateway access/error logs;
- Spring application log;
- AS HTTP client logs;
- OpenTelemetry traces;
- metrics labels;
- Redis/command monitoring;
- exported CI artifacts;
- third-party dashboards;
- support ticket.

**Đừng yêu cầu họ dán token nguyên văn trong incident chat.** Thu nhận safe evidence như event timestamp, service, sink, safe request ID, affected release và đường dẫn quản trị có phân quyền. Nếu raw credential đã tồn tại trong log, tiếp cận qua secure incident evidence workflow.

### 35.2. Quy trình 12 bước

1. **Triage:** Xác nhận leak source bằng safe marker/field metadata; phân loại access token, refresh token, client secret hay DPoP material mà không nhân bản raw value.
2. **Contain logging:** Tắt/sửa unsafe logger, gateway format, wiretap hoặc exporter; nếu không thể ngay, thu hẹp ingestion/access theo incident policy.
3. **Xác định thời điểm:** Ghi earliest/latest exposure, deploy/config version, services/regions và log retention.
4. **Kiểm scope:** Xem các collector, DLQ, backups, vendor exports và support artifacts có bản sao chưa redact không.
5. **Bảo vệ evidence:** Giữ minimal forensic metadata/hồ sơ theo security/legal retention policy, không xóa bừa gây mất chứng cứ.
6. **Revoke/rotate:** Phối hợp AS/security để revoke affected access/refresh tokens hoặc rotate client secrets/certificates theo nguy cơ và chính sách; tránh copy credential ra nơi khác.
7. **Bảo vệ RS:** Kiểm introspection/revoke propagation, positive cache L1/L2, AS replica consistency và fail-closed; measure actual deny.
8. **Chặn exfiltration:** Giới hạn log viewers/exporters, audit truy cập và xử lý sharing links đã phát tán.
9. **Purge/expire copies:** Theo policy và pháp lý, loại bỏ hoặc bảo vệ copies còn tồn tại ở logs, traces, metrics TSDB, DLQ, backups và CI artifacts.
10. **Sửa nguồn:** Chuyển sang allowlist structured logging, bỏ request dump/debug, thêm unit/integration/redaction tests.
11. **Regression:** Chạy synthetic canary qua toàn bộ affected sinks, bao gồm encoded variants, error paths và exporter dự phòng.
12. **Postmortem:** Ghi root cause, blast radius, remediation owner, detection gap và release controls; không đưa raw token vào tài liệu.

### 35.3. Token bị lộ trong metrics khác log thông thường

Prometheus metrics lưu các label values thành time series, có thể được remote-write, snapshot và backup. Xóa một log line chưa giải quyết historical samples. Nếu token/fingerprint đã thành label, cần kế hoạch TSDB retention/deletion/remote backend và dashboard export cleanup theo quyền vận hành, đồng thời sửa instrumentation để không sinh series mới.

### 35.4. Khi AS introspection caller secret bị lộ

Caller credential có thể cho phép introspection token metadata hoặc khả năng khác theo client permissions; phải đánh giá quyền client thực tế, rotate credentials và kiểm AS audit. Nếu đồng thời bearer tokens bị log, xử lý **hai loại credential** riêng và tránh fail-open trong giai đoạn rotate.

### 35.5. Khi chỉ có synthetic marker

Nếu marker từ controlled test trong sandbox/restricted test logs, đó có thể là **test failure không phải production leak**, nhưng vẫn cần sửa để không đưa cấu hình lỗi vào production. Không dán marker vào public logs để “xác nhận scanner”; dùng test-only sink và release blocking.

### 35.6. Khi phải bật thêm diagnostics trong incident

Ưu tiên tăng detail của **safe reason enums, AS alias, retry count, response status class, latency, route group**. Nếu cần temporary DEBUG ở một package, review output tại staging, thời hạn bật ngắn, RBAC chặt và có rollback; không bật raw HTTP headers/body cho introspection.

## 36. Lộ trình thực hiện và CI/CD release gates

### 36.1. Giai đoạn 1 — Kiểm kê cấu hình

1. Liệt kê đường Bearer token ingress: API gateway, CDN/WAF, proxy, RS.
2. Liệt kê đường outgoing RS→AS introspection; token issuance/revocation ở AS.
3. Xem logging categories/HTTP clients/Netty wiretap/APM instrumentations.
4. Xem logback/JSON encoder/MDC whitelist và error handlers.
5. Xem OTel resource/span/log attributes, baggage và exporters.
6. Xem Prometheus metric labels, route templating, exemplars.
7. Xem Redis key schema, debug logs, MONITOR/slowlog/backup.
8. Liệt kê CI files, WireMock journals, support exports và vendor sinks.
9. Xác định owners, classification, retention và tests theo từng sink.
10. Chốt threat model và những credentials bắt buộc **không bao giờ log**.

### 36.2. Giai đoạn 2 — Chuẩn hóa events

- Định nghĩa event schema allowlist có `event/service/request_id/route_group/outcome/reason/duration`.
- Dùng enums cho outcome/reason, không dùng exception message/client headers.
- Sinh request ID độc lập; validate inbound trace context và không propagate token qua baggage.
- Thay raw URL/query bằng route group/operation ID.
- Thêm HTTP status/AS alias/quota/cache tier telemetry đủ debug.
- Tách restricted audit với operational logs.
- Giữ default-deny đối với new log fields (schema changes qua review).

### 36.3. Giai đoạn 3 — Chặn token tại nguồn

- Bỏ code `log.info(header/body/token/principal)`.
- Tắt raw HTTP request/response debug tại AS client.
- Hạn chế Spring WebFlux/Netty wire logging.
- Bỏ token khỏi Redis key và cache logs.
- Đổi gateway log format sang route allowlist.
- Bỏ `url.full`, header, cookie, proof ở tracing SDK.
- Đưa metric labels về low-cardinality enums.
- Không log token trong auth exception messages/error responses.

### 36.4. Giai đoạn 4 — Defense in depth

- Redaction/attributes processors ở OTel collectors cho **mọi signals/pipelines**.
- TLS + RBAC + encryption/retention ở log storage.
- Safe redaction ở APM vendor và CDN/WAF.
- Schema validation và secret leak scanner chạy trong CI.
- Synthetic canary tests theo sink có positive control.
- Export/backup/DLQ và failover kiểm không bypass sanitation.

### 36.5. Giai đoạn 5 — Canary rollout

1. Deploy ở test/canary RS/AS client với synthetic tokens.
2. Kiểm output local stdout/file + sidecar shipper.
3. Kiểm Nginx/Envoy/WAF access/error logs.
4. Kiểm OTLP traces/logs/metrics qua primary/secondary exporters.
5. Kiểm Redis/cache debug và Prometheus scrape.
6. Kiểm AS 200 active/inactive, 401 caller, 429, 503, timeout.
7. Kiểm log volume/latency và cardinality.
8. Kiểm dashboards vẫn giúp giải quyết sự cố không cần token.
9. Rollout rộng sau khi per-sink tests PASS, theo dõi leak alerts.
10. Giữ rollback config/feature flag **không khôi phục raw credential logging**.

### 36.6. CI gates: những gì phải được báo

```text
Safe Logging Validation Report
-----------------------------------------
Application Logback                  PASS
Spring Bearer negative path         PASS
Spring Bearer active path           PASS
AS introspection HTTP interceptor   PASS
Gateway access log                  PASS
Gateway error log                   PASS
OpenTelemetry traces                PASS
OpenTelemetry logs                  PASS
Prometheus labels                   PASS
Redis key/debug                     PASS
CI/WireMock artifact redaction      PASS
Leak scanner positive control       PASS

CDN/WAF vendor backend              NOT_COVERED
Secondary OTLP exporter             NOT_COVERED

Release decision:
    BLOCK if mandatory required sinks are NOT_COVERED.
    Document compensating controls/owner for exceptions.
-----------------------------------------
```

**Đây là báo cáo mẫu**, không phải kết quả thực tế. Chỉ đánh dấu PASS khi đã chạy và lưu bằng chứng; không tự ghi PASS vì bài Markdown đã mô tả test.

### 36.7. Rollback không làm giảm bảo mật

Nếu release làm observability thiếu field cần debug, rollback chỉ **khôi phục các safe fields/logging schemas được duyệt**, không bật lại raw token logging. Nếu cần tăng detail, dùng privileged audit tạm thời hoặc thêm safe reason code. Thay đổi security logging cần review như thay đổi authentication logic.

## 37. Checklist “log không chứa token”

### Source code và Spring Security

- [ ] Không logger nào gọi `getHeader("Authorization")` để in value.
- [ ] Không log `getQueryString()`/raw URI chứa token.
- [ ] Không dump request/response body cho OAuth token/introspection/revoke flows.
- [ ] Không log full `Authentication`/`OAuth2AuthenticatedPrincipal`.
- [ ] Không log `Throwable.getMessage()`/stacktrace chưa rà soát ở token path.
- [ ] `MDC` chỉ giữ request IDs và safe allowlisted values.
- [ ] Cleanup MDC đúng với sync/async/error paths.
- [ ] `CommonsRequestLoggingFilter`/interceptor không bật raw headers/body/query.
- [ ] Netty/Feign/HTTP wiretap không log token ở production.
- [ ] AS HTTP client chỉ ghi alias, status, outcome, retry/latency.
- [ ] `active:false` được phân loại đúng, không suy từ HTTP 200.
- [ ] AS timeout/503 không dẫn đến fail-open.
- [ ] Các error responses không echo token/client credentials.

### Gateway, network và HTTP

- [ ] Nginx/Envoy logs không chứa raw `$request`/`$request_uri`/`:path`.
- [ ] Path/query dynamic segments có thể chứa secrets nên không log raw.
- [ ] Route name/group đến từ trusted config/allowlist.
- [ ] `Authorization`/`Proxy-Authorization`/`DPoP`/`Cookie`/`Set-Cookie` không export.
- [ ] CDN/WAF/access/error logs có kiểm redaction thực tế.
- [ ] Referrer/callback `code`/`state` không được dump vào log.
- [ ] Request IDs được generate/validate length và escaping.
- [ ] Không dùng HTTP redirects/untrusted AS URL làm nơi gửi token.

### Tracing/metrics

- [ ] OTel `url.full`/`http.target`/`url.query` được xử lý theo policy.
- [ ] OTel header/body/cookie/DPoP attrs không chứa credential.
- [ ] `exception.message`/`stacktrace` trong traces đã được audit.
- [ ] Baggage không chứa token, fingerprint, PII.
- [ ] Collector sanitation được áp ở mọi signal/pipeline/exporter.
- [ ] Tail sampling/DLQ/backup không giữ unsanitized spans.
- [ ] Metrics không có token/HMAC digest/`sub`/`jti` labels.
- [ ] Metric outcome/route labels là enums low-cardinality.
- [ ] APM/vendor exports được review privacy/retention.
- [ ] Dashboards dùng safe aggregated data thay per-token lists.

### AS, cache và audit

- [ ] AS `/token` không log access/refresh tokens/credentials.
- [ ] AS `/introspect` không log raw `token` form.
- [ ] AS `/revoke` không log token cần revoke.
- [ ] AS audit phân quyền/retention phù hợp, không chứa raw bearer.
- [ ] Redis cache key không dùng raw token.
- [ ] Redis value không bị dump vào app logs.
- [ ] Redis MONITOR/slowlog/backup access được kiểm soát.
- [ ] Không log HMAC/fingerprint trong cache logs/metrics.
- [ ] DPoP `jti`/`ath`/`cnf.jkt` và mTLS cert thumbprints không log.
- [ ] Audit identity cần thiết được lưu riêng, hạn chế quyền.

### Tests và vận hành

- [ ] Synthetic markers cho bearer, Basic, refresh, DPoP, cookie, query, body.
- [ ] Tests tìm raw, URL-encoded, JSON-escaped và Basic Base64 variants.
- [ ] Có test Logback event/MDC và Spring Bearer HTTP path.
- [ ] Có AS caller error, 429/503/timeout/error path tests.
- [ ] Có Nginx/Envoy/WAF access/error log canary tests.
- [ ] Có OTLP spans/logs/metrics và secondary pipeline tests.
- [ ] Có Prometheus label cardinality/secret scanning.
- [ ] Có CI artifact/WireMock journal export test.
- [ ] Leak scanner positive control chạy trong isolated test sink.
- [ ] Scanner failure không in marker trong CI report.
- [ ] Có per-sink coverage, NOT_COVERED được nêu rõ.
- [ ] Có security owner/logging schema review process.
- [ ] Có retention/RBAC/export controls và incident runbook.
- [ ] Có rollback không bật lại raw token logging.
- [ ] Không sử dụng production bearer token để viết tests.

## 38. Câu hỏi tự kiểm tra

1. Vì sao opaque access token phải giữ bí mật dù không decode được?
2. Token bearer bị log có thể gây hậu quả gì?
3. JWT có an toàn để log hơn opaque token không? Vì sao?
4. Sender-constrained mTLS/DPoP có cho phép log raw access token không?
5. AS introspection POST chứa những loại credential nào?
6. Vì sao HTTP 200 từ introspection không đồng nghĩa token active?
7. `Authorization`/`Cookie`/`DPoP` headers cần xử lý ra sao trong logging?
8. Vì sao token trong URL query nguy hiểm hơn chỉ ở header?
9. Vì sao `getRequestURI()` có thể lộ token dù không log query?
10. Field nào nên xuất hiện trong một safe OAuth event?
11. Vì sao `request_id` nên độc lập với raw token?
12. SHA-256(token) trong log có những rủi ro gì?
13. Khi nào keyed HMAC correlation có thể được cân nhắc trong restricted audit?
14. Vì sao `sub`/email/`jti` không nên là Prometheus label?
15. Route template khác raw path như thế nào?
16. Nginx `$request_uri` chứa gì?
17. `$uri` có luôn an toàn để log không?
18. Nginx access log an toàn có bảo đảm error log an toàn không?
19. Vì sao edge CDN/WAF logs phải kiểm độc lập?
20. OTel `url.full` và `http.target` có thể lộ dữ liệu gì?
21. Tail sampling có thay redaction không?
22. Baggage có nên chứa access token/fingerprint không?
23. Vì sao collector scrub không thay việc ngăn token tại nguồn?
24. Nếu collector chỉ sanitize traces, OTLP logs có an toàn chưa?
25. Dữ liệu có thể tồn tại ở đâu trước khi collector xóa?
26. Vì sao `%msg` trong Logback vẫn có thể leak dù MDC an toàn?
27. MDC cần cleanup ra sao với async request?
28. Vì sao không log exception message/stack ở token path vô điều kiện?
29. Làm sao vẫn phân biệt AS timeout, caller auth failed và token inactive?
30. HTTP client interceptor của RS nên log trường gì?
31. Vì sao Feign FULL hoặc Netty wiretap nguy hiểm với introspection?
32. Token nằm trong Redis key có thể bị lộ qua đường nào?
33. HMAC Redis key có cho phép log HMAC fingerprint không?
34. HMAC cache key có tự mã hóa cache value không?
35. DPoP `ath`/`jti` có nên nằm trong logs không?
36. Vì sao mTLS caller-to-AS khác sender binding client-to-RS?
37. Test canary marker là gì và vì sao không dùng token thật?
38. Tại sao phải test raw, URL-encoded và Base64 representations?
39. Leak scanner positive control giúp phát hiện vấn đề gì?
40. Nếu JUnit Logback test PASS, có thể kết luận WAF không log token chưa?
41. Một test với `with(opaqueToken())` có test outbound introspection HTTP logs không?
42. Khi AS trả 503, logging và authentication cần xử lý thế nào?
43. Khi một client gửi hàng nghìn random tokens, logs nên thu thập điều gì?
44. Vì sao không in full log line trong report `LEAK_DETECTED`?
45. Prometheus metric labels động theo token gây hệ quả gì ngoài leak?
46. Log retention ngắn có đủ thay redaction không?
47. Security audit có thể lưu subject không? Có cần lưu raw token không?
48. Khi token đã lọt vào SIEM, điều tra những bản sao nào?
49. Rollback logging policy khi thiếu diagnostics có được bật lại raw HTTP body không?
50. Tiêu chí nào chứng minh “log không chứa token” trong phạm vi các sinks đã kiểm?

## 39. Ghi nhớ

**Log không chứa token là một yêu cầu bảo mật ở toàn bộ đường xử lý OAuth, không phải một tùy chọn Logback riêng lẻ.** Opaque access token có thể vô nghĩa khi chỉ nhìn bằng mắt, nhưng nếu còn active, một bearer credential bị sao chép vào logs có thể bị sử dụng lại. AS introspection còn chứa RS caller secret trong header và raw token trong form body; cả hai đều phải được chặn khỏi observability pipeline.

Những bất biến cần giữ:

- Không log raw bearer, refresh token, authorization code, AS caller secret, cookie hoặc DPoP proof.
- Không log token SHA256/HMAC fingerprint mặc định; dùng request ID/trace ID độc lập và safe event enums.
- Structured logs theo allowlist, không dump raw headers, URI/query, body, principal hoặc exceptions.
- Gỡ bỏ credential **tại nguồn**; collector redaction, sampling, RBAC và retention chỉ là các lớp bổ sung.
- App/gateway/AS/Redis/OTel/metrics/CI phải có **coverage riêng**, không suy từ một logger.
- Metrics chỉ dùng low-cardinality labels, không dùng token, `sub`, `jti`, tenant ID hay dynamic URL.
- Token bound mTLS/DPoP vẫn phải được bảo vệ và current proof phải được kiểm từng request.
- Auth errors được phân loại thành `inactive`, `insufficient_scope`, `as_unavailable`, `sender_proof_invalid`... mà không ghi credential.
- Leak tests dùng synthetic canaries và kiểm nhiều cách encode, positive control, error/chaos paths, mọi sink.
- Khi phát hiện lộ token, xử lý như credential exposure: contain, revoke/rotate khi cần, kiểm exports/retention và chạy regression.

```text
HTTP request with Bearer token
       |
       v
[Gateway/RS/AS]
  authenticate + authorize using verified token
  BUT observability emits ONLY:
    event + safe result enum
    resource-server / AS alias
    route group + HTTP status
    generated request ID + trace ID
    duration / cache tier / policy version
       |
       v
[Collector -> logs / metrics / traces / audit]
  strict field allowlist + redaction + RBAC + retention
  no credential, no raw URL, no fingerprint
       |
       v
Synthetic leak tests cover every sink and error path
```

**Một hệ thống quan sát tốt không cần biết access token là chuỗi gì; nó cần biết hệ thống đã xác minh, từ chối hay gặp lỗi ở bước nào, trong bao lâu và thuộc policy nào.**

### Tài liệu chuẩn và tham khảo

**OAuth/token security:**

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credentials, rủi ro token disclosure và handling.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): AS introspection endpoint, `active`, metadata, caller security/caching.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access/refresh tokens, authorization codes và scopes.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation endpoint.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound proof và client auth.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `cnf.jkt`, `jti`, `ath` và proof binding.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security best practices.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP headers, responses và caching semantics.

**Secure logging, tracing và Spring:**

- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): dữ liệu không nên log, masking, access/security.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): quản trị credentials và rotation.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): API authentication/authorization và sensitive data.
- [Spring Security — Servlet OAuth2 Resource Server, Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection và principal.
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): filters, `Authentication`, `SecurityContext`.
- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html): logging levels, backend và configuration.
- [Spring Framework — CommonsRequestLoggingFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/CommonsRequestLoggingFilter.html): HTTP request logging controls.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): tracing/logging/metrics semantic attributes.
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/): pipelines/processors/exporters và signal separation.
- [OpenTelemetry Collector Contrib — Attributes Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/attributesprocessor): attribute removal/redaction.
- [Micrometer — Documentation](https://docs.micrometer.io/micrometer/reference/): metric registry, tags và observations.
- [Prometheus — Data Model](https://prometheus.io/docs/concepts/data_model/): metric labels và cardinality.
- [Nginx — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): `log_format`/`access_log`/`escape=json`.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): API authorization/security risks.

*Các cấu hình, tokens/markers, Java snippets, RFC examples, metrics, JSON events, SLOs và test cases chỉ là ví dụ. Cần đối chiếu dependency versions, logging pipelines và OAuth AS–RS contract thực tế, kiểm tất cả sinks trong test/staging trước production và thực hiện Content QA chuyên môn tại STEP 6. STEP 4 chỉ soạn nội dung kiến thức; không khẳng định đã chạy những kiểm thử trong ví dụ.*
