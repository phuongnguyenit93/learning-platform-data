# Ẩn lỗi Authorization Server trong OAuth 2.0 opaque token

> **Chương:** Anti-pattern token  
> **Bài học:** Ẩn lỗi Authorization Server  
> **Phạm vi:** OAuth 2.0 opaque access token, RFC 7662 Token Introspection, Resource Server (RS), Authorization Server (AS), Spring Security, HTTP error semantics, fail-closed, retry/cache/resilience và vận hành production.
>
> **Mục tiêu:** Nhận diện và loại bỏ anti-pattern biến sự cố introspection thành lỗi token giả, trả quyền truy cập khi AS không xác minh được token, hoặc nuốt lỗi khiến client/operator không biết trạng thái thật. Phân loại đúng `active:false`, AS caller failure, rate limit, server error, timeout và protocol failure; giữ nguyên security boundary trong khi trả error contract có thể vận hành.

## 1. Anti-pattern: ẩn lỗi Authorization Server là gì?

Opaque access token thường được Resource Server xác minh bằng cách gọi endpoint introspection của Authorization Server. Khi AS không phản hồi, một số triển khai cố “làm cho API tiếp tục chạy” bằng cách:

- Bắt mọi exception rồi trả `401 invalid_token`.
- Trả `200 OK` với principal mặc định khi AS timeout.
- Nuốt lỗi, trả empty principal hoặc bỏ qua filter.
- Trả `403 insufficient_scope` cho mọi lỗi AS.
- Retry vô hạn đến khi AS hồi phục.
- Dùng cached `active:true` quá hạn hoặc sau revocation.
- Ghi log “invalid token” dù AS trả 503.
- Trả lỗi chung nhưng không có metrics/logs để phân biệt nguyên nhân.

Đây là anti-pattern vì **trạng thái token và khả năng liên lạc với AS là hai sự kiện khác nhau**. Khi AS không thể trả lời, RS chưa biết token active hay inactive. Gọi nó là invalid token làm sai semantics; cho phép request đi tiếp làm mất authorization boundary.

## 2. Vì sao lỗi introspection phải được phân loại chính xác?

Một request opaque-token có ít nhất ba lớp kết quả:

1. **Token result:** AS xác nhận token active hoặc inactive.
2. **Dependency result:** RS có gọi được AS và nhận response đúng contract không?
3. **Resource authorization result:** principal đã xác thực có đúng issuer, audience, scope, tenant, owner và ACL cho operation không?

Ví dụ:
- AS trả HTTP 200, `active:false`: token không usable đối với caller/context đó.
- AS trả HTTP 503: AS đang không phục vụ được; chưa có kết luận token invalid.
- AS trả HTTP 200, `active:true`, nhưng thiếu `orders:write`: token active nhưng request không đủ quyền.
- AS trả HTTP 200, `active:true`, đúng scope nhưng audience là Billing: Orders RS phải deny.

Gộp các trường hợp này thành một boolean `authenticated` làm mất thông tin cần thiết cho security và operations.

## 3. Luồng introspection và điểm có thể phát sinh lỗi

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Resource Server
    participant Cache as L1/L2 Cache
    participant A as Authorization Server
    participant P as Protected API

    C->>R: Authorization: Bearer token
    R->>Cache: Lookup token + trusted context
    alt Fresh verified cache hit
        Cache-->>R: Cached introspection result
    else Cache miss
        R->>A: POST /introspect + RS caller authentication
        alt Valid active token
            A-->>R: 200 active=true + metadata
        else Inactive token
            A-->>R: 200 active=false
        else Dependency failure
            A-->>R: 429 / 5xx / timeout / TLS error
        end
    end
    R->>R: Validate issuer, audience, expiry, scope
    R->>R: Validate tenant, owner, ACL
    alt Authorized
        R->>P: Execute protected operation
        P-->>C: Business response
    else Denied or unverifiable
        R-->>C: Correct sanitized error
    end
```

Một cache hit hợp lệ có thể tránh remote call. Nhưng nếu cache miss và AS lỗi, RS không được suy ra trạng thái active từ việc “không nhận được câu trả lời”.

## 4. RFC 7662: `active:false` là response hợp lệ

RFC 7662 định nghĩa introspection response có member `active`. Với token không active/không usable đối với caller, AS có thể trả response HTTP 200 với:

```json
{
  "active": false
}
```

Đây không phải lỗi kết nối. AS đã trả lời đúng giao thức và cho biết token không active đối với resource server đang hỏi.

Không suy diễn `active:false` luôn đồng nghĩa token đã bị revoke. Nó có thể là unknown, expired, revoked, chưa có hiệu lực hoặc không được phép sử dụng trong caller/resource context. RS thường không cần tiết lộ nguyên nhân chi tiết ra client.

## 5. RFC 7662: lỗi gọi AS không phải `active:false`

Các trường hợp khác nhau:

| Tình huống upstream | Ý nghĩa | Kết luận về token |
| --- | --- | --- |
| HTTP 200, `active:true` | Introspection thành công | Token active theo response |
| HTTP 200, `active:false` | Introspection thành công | Token inactive đối với caller |
| HTTP 400 | Request sai/thiếu parameter theo AS contract | Chưa kết luận token invalid |
| HTTP 401 | RS caller authentication thất bại hoặc credential sai | Chưa kết luận end-user token invalid |
| HTTP 403 | RS caller không được phép introspect | Chưa kết luận end-user token invalid |
| HTTP 429 | AS rate limit/quota | Chưa kết luận token invalid |
| HTTP 5xx | AS/service dependency failure | Chưa kết luận token invalid |
| Connect/read timeout | Không nhận được kết quả kịp thời | Unknown/unverifiable |
| TLS/DNS/network failure | Không thiết lập được dependency call | Unknown/unverifiable |
| Malformed response | Vi phạm response contract | Unknown/unverifiable |

HTTP status cụ thể của AS có thể tùy implementation/profile. Bảng này là taxonomy vận hành; không được dựa một mình vào status code nếu AS contract có error body/headers riêng. Đặc biệt, RS caller 401 không được biến thành user token invalid.

## 6. RFC 6750: phân biệt invalid token và insufficient scope

Ở API Resource Server, Bearer token error semantics cần phân biệt:

- **`invalid_token`**: token không hợp lệ, hết hạn, bị revoke hoặc không usable sau khi RS đã xác minh.
- **`insufficient_scope`**: token đã được xác thực nhưng thiếu quyền cần cho resource/operation.
- **`invalid_request`**: request dùng Bearer authentication sai định dạng/không hợp lệ theo RFC 6750.

Một lỗi AS dependency không chứng minh token invalid hoặc scope thiếu. Vì vậy không tự động map AS timeout/503 thành `401 invalid_token` hay `403 insufficient_scope`.

Với lỗi hạ tầng, API có thể trả `502`, `503` hoặc `504` theo error contract của hệ thống, kèm body đã sanitize. Chọn status cụ thể theo gateway/API conventions và test end-to-end; không đưa upstream internal response hoặc AS detail cho client.

## 7. Anti-pattern: map mọi introspection exception thành 401

Ví dụ sai:

```java
try {
    return introspector.introspect(token);
} catch (Exception ex) {
    throw new InvalidBearerTokenException("Invalid token");
}
```

Đoạn code này gộp:
- AS trả inactive.
- AS caller secret hết hạn.
- AS 429 quota.
- AS 503.
- Network timeout.
- TLS trust failure.
- Malformed JSON.
- Programming/configuration bug.

Hậu quả:
1. Client nghĩ token của mình hết hạn và refresh.
2. Nhiều client refresh đồng loạt, tạo tải thêm cho AS.
3. Operator không thấy AS outage hoặc credential rotation failure.
4. Availability dashboard ghi nhầm auth failures.
5. Incident response tập trung vào user/session thay vì dependency.
6. Retry/refresh storm có thể kéo dài outage.

Chỉ phát `invalid_token` khi RS có evidence rằng token không usable, chẳng hạn AS response `active:false` hoặc trusted expiry/validation policy đã kết luận deny.

## 8. Anti-pattern: map mọi lỗi thành 403

`403 Forbidden` thường diễn đạt principal đã được xác thực nhưng không đủ quyền cho resource. Nếu AS timeout, RS chưa có principal đã được xác minh.

Trả 403 cho AS outage gây:
- Client có thể không refresh/retry dù dependency sẽ hồi phục.
- Security dashboard ghi nhầm insufficient scope.
- Support yêu cầu cấp thêm scope sai nguyên nhân.
- Authorization-denial analytics bị nhiễu.
- Retry policy của client không xử lý dependency failure đúng.

Dùng 403 cho scope/authorization deny sau khi authentication thành công; dùng dependency error contract cho lỗi introspection không xác định được token state.

## 9. Anti-pattern nghiêm trọng: fail open khi AS không phản hồi

Ví dụ sai:

```java
try {
    return introspector.introspect(token);
} catch (RuntimeException unavailable) {
    return defaultAuthenticatedPrincipal();
}
```

Hoặc cấu hình tương đương:
- AS timeout → `permitAll`.
- AS 5xx → giả `active:true`.
- Không parse được response → principal với scope mặc định.
- Cache miss → tin claims client gửi.
- Circuit breaker OPEN → bypass Bearer filter.

Hậu quả có thể là unauthenticated access, cross-tenant data exposure, privilege escalation và audit không đáng tin.

**Không có verified result thì không có quyền truy cập.** Nếu không có positive cache entry còn hợp lệ theo policy, RS phải từ chối xử lý protected operation và báo dependency failure phù hợp.

## 10. Phân biệt fail closed với “trả 401 cho mọi lỗi”

Fail closed là không cấp quyền khi không thể xác minh. Nó **không bắt buộc** phải nói với client rằng token invalid.

| Kết quả xác minh | Authentication decision | Public response minh họa |
| --- | --- | --- |
| Thiếu/malformed Bearer token | Không authenticated | 400/401 theo RFC 6750/request contract |
| AS trả `active:false` | Authentication denied | 401 `invalid_token` |
| AS active, scope thiếu | Authenticated, unauthorized | 403 `insufficient_scope` |
| AS timeout/503, không có fresh cache | Không thể xác minh; deny operation | 503/504 theo dependency contract |
| AS caller 401/403 | Dependency/configuration failure | 502/503 hoặc internal service error contract |
| AS response malformed | Dependency protocol failure | 502/503 theo API contract |
| Wrong audience | Authentication/profile validation denied | 401 hoặc 403 theo policy được công bố |
| Tenant/owner ACL deny | Authenticated nhưng unauthorized | 403 hoặc 404 theo resource-disclosure policy |

Response status là một phần API contract. Dù status nào được chọn, **không trả protected data hoặc thực hiện side effect khi chưa xác minh/authorize**.

## 11. Phân loại exception trước khi map ra HTTP

Một taxonomy nội bộ có thể:

```text
TOKEN_INACTIVE
TOKEN_PROFILE_INVALID
INSUFFICIENT_SCOPE
TENANT_OR_OWNER_DENIED

AS_CALLER_AUTH_FAILURE
AS_CALLER_FORBIDDEN
AS_RATE_LIMITED
AS_SERVER_FAILURE
AS_TIMEOUT
AS_CONNECT_FAILURE
AS_TLS_FAILURE
AS_PROTOCOL_FAILURE

LOCAL_CONFIGURATION_FAILURE
LOCAL_RESOURCE_EXHAUSTED
UNEXPECTED_INTERNAL_FAILURE
```

Mỗi category cần:
- Source exception/status rõ ràng.
- Security decision rõ (deny/unknown).
- Public response mapping.
- Retryability.
- Metrics label bounded.
- Logging/redaction policy.
- Owner/runbook.

Không dùng exception message tự do làm category hoặc metrics label. Một enum/typed exception giúp code và dashboards nhất quán hơn.

## 12. Spring Security: đừng giả định mọi exception có cùng semantics

Spring Security Resource Server xử lý Bearer token qua filter/provider/introspector pipeline. Khi opaque introspector ném exception, kết quả public phụ thuộc:
- Spring Security version.
- Introspector implementation (Spring default hay custom).
- Exception type/cause được giữ hay bị wrap.
- Authentication failure handler/entry point.
- ExceptionTranslationFilter và controller advice.
- Gateway có rewrite status/body không.

Không giả định mọi phiên bản đều map `OAuth2IntrospectionException`, `AuthenticationServiceException` và `BadOpaqueTokenException` giống nhau. Đọc behavior của version đang dùng và viết integration test trên **HTTP request thật qua filter chain**.

Nếu AS timeout bị framework biến thành 401 invalid_token, cần error mapping có chủ đích để phân biệt dependency failure. Không thay bằng custom code nuốt exception.

## 13. Giữ nguyên root cause và category

Một adapter có thể phân loại lỗi upstream thành typed exceptions:

```java
final class IntrospectionDependencyException
        extends AuthenticationServiceException {

    private final IntrospectionFailureKind kind;

    IntrospectionDependencyException(
            IntrospectionFailureKind kind,
            String message,
            Throwable cause) {
        super(message, cause);
        this.kind = kind;
    }

    IntrospectionFailureKind kind() {
        return this.kind;
    }
}

enum IntrospectionFailureKind {
    CALLER_AUTH,
    RATE_LIMITED,
    SERVER_ERROR,
    TIMEOUT,
    CONNECTIVITY,
    TLS,
    PROTOCOL
}
```

Đây là **custom application type**, không phải class có sẵn của Spring. Giữ cause để operator chẩn đoán trong restricted logs, nhưng message public không chứa URL nội bộ, response body, token hay secret.

Không wrap mọi lỗi thành cùng một AuthenticationException mà mất category. Cũng không để raw exception message tự do trở thành public response.

## 14. Adapter phân loại lỗi cần dựa trên transport evidence

Pseudo-implementation:

```java
try {
    return delegate.introspect(token);
} catch (OAuth2IntrospectionException ex) {
    Throwable cause = rootCause(ex);

    if (isTimeout(cause)) {
        throw dependency(TIMEOUT, ex);
    }
    if (isTlsFailure(cause)) {
        throw dependency(TLS, ex);
    }
    if (isConnectionFailure(cause)) {
        throw dependency(CONNECTIVITY, ex);
    }
    if (isUpstreamRateLimit(cause)) {
        throw dependency(RATE_LIMITED, ex);
    }
    if (isUpstreamServerError(cause)) {
        throw dependency(SERVER_ERROR, ex);
    }
    if (isMalformedResponse(cause)) {
        throw dependency(PROTOCOL, ex);
    }

    throw classifyKnownFailureOrPropagate(ex);
}
```

Đây là **pseudocode**, không phải drop-in implementation. Default introspector có thể wrap HTTP status/cause theo Spring Security và HTTP client version. Nếu adapter không thể phân biệt an toàn, giữ trạng thái unknown và fail closed; không đoán đó là invalid token.

Không phân loại dựa trên message string nếu có thể dùng typed HTTP exceptions/status metadata. Không expose root cause ra client.

## 15. Map lỗi dependency ra HTTP bằng failure handler có chủ đích

Public contract có thể:
- Token inactive/profile invalid: 401 Bearer invalid_token.
- Scope insufficient: 403 Bearer insufficient_scope.
- AS unavailable/timeout: 503/504 theo API contract.
- RS-to-AS credential/config error: 502/503 và alert vận hành.
- Internal programming failure: 500 generic.

Trong Spring Security, custom AuthenticationEntryPoint hoặc AuthenticationFailureHandler có thể tham gia mapping, nhưng **phải xác minh exception type còn nguyên khi đến handler**. Nếu framework đã chuyển dependency exception thành invalid-token exception, chỉ đổi entry point không đủ; cần adapter/provider integration phù hợp version để giữ category.

Một skeleton minh họa:

```java
final class DependencyAwareBearerEntryPoint
        implements AuthenticationEntryPoint {

    private final AuthenticationEntryPoint bearerEntryPoint;

    @Override
    public void commence(
            HttpServletRequest request,
            HttpServletResponse response,
            AuthenticationException exception) throws IOException {

        IntrospectionDependencyException dependency =
            findCause(exception, IntrospectionDependencyException.class);

        if (dependency != null) {
            response.setStatus(statusFor(dependency.kind()));
            response.setContentType("application/json");
            response.getWriter().write(
                "{\"error\":\"authentication_service_unavailable\"}");
            return;
        }

        bearerEntryPoint.commence(request, response, exception);
    }
}
```

Skeleton cần constructor, helper methods, imports và policy mapping thực tế. Không hard-code 503 cho mọi lỗi nếu API contract phân biệt timeout (504), upstream protocol error (502) hoặc internal config error (503). Body phải sanitized; không trả AS response/cause.

## 16. Giữ Bearer challenge đúng cho token failures

Với token invalid, RFC 6750 định nghĩa Bearer challenge semantics. Ví dụ response 401 có thể mang:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
```

Với insufficient scope, challenge có thể mô tả scope cần thiết theo policy. Không đưa scope/claim nội bộ nhạy cảm vào challenge nếu không cần.

Với AS dependency outage, đừng giả vờ challenge invalid_token nếu RS chưa biết token invalid. Public 503/504 có thể không cần Bearer invalid_token; API có thể cung cấp Retry-After nếu có retry-after policy đáng tin.

Không forward nguyên WWW-Authenticate của AS introspection endpoint tới client API; đó là challenge dành cho RS caller, không phải end-user bearer token.

## 17. Không nhầm hai loại Authorization header

Có thể tồn tại hai credential headers ở hai hop:

```text
Client -> Resource Server:
  Authorization: Bearer <access-token>

Resource Server -> Authorization Server:
  Authorization: Basic <introspection-client-credentials>
  Content-Type: application/x-www-form-urlencoded
  token=<access-token>
```

AS HTTP 401 có thể nghĩa **RS introspection client** không authenticate được. Đây không phải user access token 401. Không forward Basic challenge hoặc thông tin client credential tới end user.

Logs/proxy/APM phải redaction cả hai headers và body form chứa token. Không dùng chung một metric outcome 401 cho hai hop.

## 18. Retry: chỉ retry lỗi transient và có ngân sách

Một retry policy có thể phân loại:

| Outcome | Retry? | Lý do |
| --- | --- | --- |
| HTTP 200 `active:false` | Không | Token result hợp lệ |
| Invalid/malformed Bearer request | Không | Client phải sửa request |
| AS caller 401/403 | Không | Credential/policy config cần sửa |
| AS 429 | Có điều kiện | Tuân Retry-After/quota, bounded |
| AS 5xx | Có điều kiện | Chỉ transient, deadline còn đủ |
| Connect/read timeout | Có điều kiện | Retry có thể tăng tải |
| TLS trust/hostname failure | Không | Security/config error, không retry mù |
| Malformed response | Thường không | Protocol/contract issue |
| Local pool exhausted | Thường không retry ngay | Admission/backpressure issue |

Retry không bao giờ biến token unknown thành active. Nếu attempts hết budget, trả dependency failure và fail closed.

## 19. Anti-pattern: retry vô hạn hoặc retry đồng bộ quá dày

Ví dụ sai:

```java
while (true) {
    try {
        return introspector.introspect(token);
    } catch (Exception ignored) {
        // keep trying
    }
}
```

Hoặc retry 10 lần ngay lập tức cho mọi lỗi. Khi AS đang overload, mỗi request tạo thêm requests, kéo dài outage.

Dùng:
- Max attempts thấp, có thể 1–2 retries tùy latency budget.
- Exponential backoff.
- Jitter để tránh đồng bộ clients.
- Overall deadline cho toàn logical request.
- Retry chỉ cho failure categories được cho phép.
- Retry budget/global cap.
- Không retry active:false, caller 401/403, TLS trust error hoặc protocol bug.

Số lần retry và backoff phải phù hợp AS quota, API deadline và SLO; không copy một con số chung vào production.

## 20. Retry amplification: tính tải AS thật

Nếu mỗi logical lookup có tối đa 3 HTTP attempts và AS đang lỗi, một RS nhận 1.000 lookups/s có thể tạo gần 3.000 outbound attempts/s trước khi tính các pods khác.

\[
\lambda_{\text{AS}} =
\lambda_{\text{logical misses}}
\times E[\text{attempts per miss}]
\]

Ví dụ 800 misses/s, trung bình 1,4 attempts/miss:

\[
800 \times 1{,}4 = 1.120\ \text{AS attempts/s}
\]

Đây là tải AS, không phải số client requests. Theo dõi attempts/lookup, retry count, 429/5xx và queue. Nếu retry ratio tăng khi error ratio tăng, giảm retry fan-out và áp bulkhead trước khi AS sụp hoàn toàn.

## 21. Circuit breaker không phải “fallback authenticated”

Circuit breaker có thể:
- Ngăn gọi dependency liên tục khi AS đang lỗi.
- Mở state trong thời gian recovery.
- Cho phép một số half-open probes.
- Giảm pressure và giúp AS phục hồi.

Circuit breaker **không** được trả principal mặc định hoặc coi token active. Khi OPEN:
- Fresh verified cache entry chỉ được dùng nếu còn trong approved TTL/exp/revocation budget.
- Cache miss/expired entry không xác minh được thì deny protected operation.
- Trả dependency error contract.
- Emit breaker state/metrics và alert phù hợp.

Không dùng fallback allow cho authentication. Một fallback an toàn có thể là cached verified result còn hợp lệ, nhưng phải được policy phê duyệt và giới hạn cứng.

## 22. Bulkhead và bounded concurrency

Nếu mọi request cùng dùng một AS HTTP pool không giới hạn, AS chậm có thể làm cạn threads, sockets và memory của RS.

Thiết kế:
- Bounded connection pool.
- Bounded in-flight introspection calls.
- Bounded queue/acquire timeout.
- Per-AS/caller concurrency budgets.
- Overall request deadline.
- Cancellation propagation nếu request client disconnect.
- Metrics cho active/pending/rejected/timeouts.

Khi bulkhead đầy, RS phải fail closed và trả overload/dependency error; không bỏ Bearer filter. Bulkhead rejection là local capacity signal, không phải token invalid.

## 23. Timeout: không chờ AS vô hạn

Đặt timeout cho:
- Connection pool acquire.
- DNS/connect.
- TLS handshake.
- Response/read.
- Tổng logical introspection operation.
- Toàn bộ API request deadline.

Ví dụ nếu API p99 budget 300ms, không thể cho introspection block 10 giây rồi mới trả lỗi. Cần dành budget cho authorization, DB và response.

Timeout phải kết thúc operation; không để future/background request tiếp tục ghi cache sau khi caller đã timeout hoặc token bị revoke. Cancellation/late-response handling phải được test.

## 24. Anti-pattern: cache stale để che AS outage

Cache positive introspection response có thể giảm AS load và hỗ trợ outage ngắn trong **freshness budget đã phê duyệt**. Nhưng không được:
- Dùng cache entry sau exp.
- Gia hạn TTL mỗi lần hit (sliding expiry vượt absolute validity).
- Dùng stale-if-error vô thời hạn.
- Reuse entry khác issuer/resource-server caller/tenant context.
- Restore snapshot trước revocation.
- Cho in-flight active response ghi đè revoke fence mới hơn.

Cache TTL phải bị chặn bởi expiry và revocation/claim freshness policy. Nếu không còn fresh verified state, AS outage dẫn tới deny.

## 25. Phân biệt stale cache với verified cache

Một positive cache entry cần tối thiểu:
- Issuer/trust registration.
- Resource-server/introspection caller context.
- Token fingerprint bằng HMAC key được quản lý.
- Principal/claims projection tối thiểu.
- Scope/audience/profile.
- validatedAt và absolute notAfter.
- Policy/cache schema version.
- Revocation generation/fence nếu hệ thống có.
- Source/validation metadata để audit.

Không cache raw bearer token trong key nếu có thể tránh; không ghi fingerprint vào metric labels. Khi copy L2 sang L1, giữ nguyên absolute notAfter/validatedAt, không bắt đầu TTL mới.

## 26. Cache outage không được biến thành AS success

Khi Redis/L2 lỗi:
- L1 fresh entry có thể dùng theo policy.
- L1 miss có thể gọi AS nếu còn capacity/deadline.
- AS miss cũng lỗi thì fail closed.
- Không chuyển sang local active=true.
- Không dùng stale L2 snapshot.
- Emit cache dependency error và AS fallback attempt metrics.
- Giới hạn concurrency để cache outage không tạo AS stampede.

Nếu AS outage đồng thời cache outage, protected API có thể unavailable. Đó là degraded availability cần xử lý bằng resilience/capacity planning, không bằng bỏ xác minh token.

## 27. Local configuration error phải được phát hiện sớm

Các lỗi như introspection URI sai, secret thiếu, caller registration bị disable, truststore thiếu CA hoặc audience policy rỗng thường không phải lỗi user token.

Nên:
- Validate required config lúc startup.
- Dùng secret manager và rotation procedure.
- Expose readiness/config version theo access control.
- Alert AS caller 401/403.
- Không retry vô hạn config error.
- Không dùng global fallback credential có quyền rộng.
- Không đổi lỗi config thành invalid_token.
- Có smoke test sau deploy/rotation.

Config thiếu có thể làm service không ready hoặc trả 503; không nên nhận request protected rồi âm thầm cho qua.

## 28. Protocol failure: response malformed không đồng nghĩa token inactive

Ví dụ response:

```json
{
  "scope": "orders:read"
}
```

Field active bị thiếu. RS không được tự suy ra active=true. Các trường hợp khác:
- JSON parse error/truncated body.
- active không phải boolean theo contract.
- scope/aud sai type.
- exp sai đơn vị hoặc parse overflow.
- Response content type sai.
- Body quá lớn.
- Duplicate/ambiguous JSON fields theo parser behavior.

Đây là protocol/AS failure. Fail closed, log sanitized diagnostic, metric AS_PROTOCOL_FAILURE, alert AS/RS integration owner. Không báo client “token hết hạn” nếu chưa biết.

## 29. Error body phải sanitized và không lộ chi tiết nội bộ

Không trả cho client:
- AS internal hostname/IP.
- Introspection endpoint path nội bộ.
- Caller registration/client ID nếu nhạy cảm.
- Basic credential/secret version.
- Raw AS response body.
- Exception stacktrace.
- Token value/fingerprint.
- Database/Redis error.
- Tenant membership details của resource khác.

Có thể trả body ổn định như:

```json
{
  "error": "authentication_service_unavailable",
  "message": "Authentication could not be completed. Retry later.",
  "request_id": "correlation-id"
}
```

request_id phải là correlation ID do server/gateway quản lý, không phải token hay credential. Body không nên tiết lộ token state nếu AS chưa xác minh.

## 30. Client behavior: đừng biến dependency outage thành refresh storm

Nếu RS trả 401 invalid_token cho AS timeout:
- SDK có thể refresh access token.
- Nhiều refresh calls dồn tới AS.
- Refresh token rotation/reuse detection có thể bị kích hoạt.
- Client logout người dùng hoặc xóa session không cần thiết.
- AS càng quá tải.

Nếu RS trả 503/504 theo contract:
- Client có thể retry request với exponential backoff+jitter.
- Không refresh token trừ khi có evidence token invalid.
- Tôn trọng Retry-After nếu có.
- Không retry non-idempotent operation nếu chưa có idempotency key.
- Có maximum retry budget và deadline.
- Giữ error telemetry theo request ID.

## 31. Client SDK: phân loại response trước khi refresh

Client nên xử lý:
- 401 `invalid_token`: refresh/re-auth theo client grant policy, có single-flight và bounded attempts.
- 403 `insufficient_scope`: không refresh liên tục; cần scope/consent/authorization change.
- 502/503/504 dependency error: retry request có backoff+jitter nếu operation safe; không mặc định refresh token.
- 429: tuân `Retry-After` và client quota.
- Network timeout: bounded retry, idempotency key cho write.

Nếu API contract dùng error body ổn định, SDK có thể phân loại dependency unavailable mà không biết chi tiết AS. Không đưa upstream internals vào client.

## 32. AS caller 401 sau secret rotation: runbook

1. Phân loại upstream 401 tại hop RS→AS, không ghi thành user invalid_token.
2. Xác định caller registration/issuer group bị ảnh hưởng.
3. So secret version/config version giữa các RS pods.
4. Kiểm AS client registration, authentication method và permission.
5. Kiểm secret mount/reload semantics.
6. Kiểm proxy có strip/modify Basic Authorization header không.
7. Dùng controlled test call với synthetic token.
8. Không dump Basic header/secret vào logs.
9. Không retry vô hạn cùng credential.
10. Giữ fail closed đến khi caller authentication được khôi phục.
11. Sau fix, chạy valid/inactive/AS outage smoke tests.

Không yêu cầu user refresh token vì credential giữa RS và AS sai.

## 33. AS 429/5xx/timeout: runbook

1. Kiểm AS attempts/s và attempts per logical miss.
2. Tách AS 429, 5xx, connect timeout, read timeout, TLS và protocol failure.
3. Kiểm pool active/pending/acquire timeout.
4. Kiểm cache L1/L2 hit/miss, eviction và cold start.
5. Kiểm retry budget/backoff/jitter/circuit breaker.
6. Kiểm AS quota, token store DB/queue và deploy events nếu có quyền.
7. Giảm retry amplification và áp bounded concurrency.
8. Cache fresh chỉ dùng trong approved TTL/exp/revocation budget.
9. Cache miss/expired fail closed.
10. Khi AS hồi phục, kiểm attempts/lookup, p99 và revoke-to-deny.

Không map các lỗi này thành active:false hoặc invalid_token.

## 34. Cache stale hoặc revocation bị che: runbook

1. Kiểm positive entry age và remaining TTL.
2. Xác minh absolute notAfter không bị reset khi L2→L1.
3. Kiểm issuer/RS caller/resource/tenant cache key context.
4. Kiểm invalidation event lag và revoke fence.
5. Kiểm in-flight active response ghi cache sau revoke.
6. Không restore cache snapshot trước incident.
7. Scoped invalidate theo namespace/policy.
8. Giới hạn AS concurrency khi cache bị purge để tránh stampede.
9. Chạy controlled revoked-token test trên mọi RS regions.
10. Nếu revoked/wrong-audience token được ALLOW, xử lý như security incident.

Không dùng stale-if-error vô thời hạn để làm dashboard availability xanh.

## 35. Ma trận 40 tình huống kiểm thử anti-pattern

| # | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| 1 | AS trả HTTP 200 active:true | Authentication success đúng |
| 2 | AS trả HTTP 200 active:false | 401 invalid_token, không retry |
| 3 | AS HTTP 401 caller auth | Dependency failure, không user invalid |
| 4 | AS HTTP 403 caller permission | Dependency/config error |
| 5 | AS HTTP 429 | Rate-limit category, bounded retry |
| 6 | AS HTTP 503 | Dependency error, no principal |
| 7 | AS connect timeout | Unknown state, fail closed |
| 8 | AS read timeout | Unknown state, fail closed |
| 9 | TLS trust failure | No fallback, alert |
| 10 | Malformed introspection JSON | Protocol failure |
| 11 | Missing active member | Không mặc định active |
| 12 | active sai type | Reject response |
| 13 | Scope thiếu sau active:true | 403 insufficient_scope |
| 14 | Wrong audience sau active:true | Deny |
| 15 | Tenant mismatch | Deny, no protected side effect |
| 16 | Owner ACL deny | Deny, không gọi business mutation |
| 17 | Catch Exception rồi trả invalid_token | Test phải phát hiện sai mapping |
| 18 | Catch Exception rồi trả 200 | Test phải phát hiện fail open |
| 19 | Catch Exception rồi empty principal | Test phải deny |
| 20 | Circuit breaker OPEN | No default principal |
| 21 | Cache fresh positive | Chỉ accept trong bound |
| 22 | Cache expired + AS down | Deny |
| 23 | Cache stale-if-error | Không accept ngoài policy |
| 24 | Cache hit sau exp | Reject |
| 25 | L2→L1 copy | Giữ absolute notAfter |
| 26 | Revocation event trước cache write | Không stale resurrection |
| 27 | Retry active:false | Không tạo retry |
| 28 | Retry AS 401 | Không retry cùng credentials |
| 29 | Retry AS 503 | Bounded attempts/backoff |
| 30 | Retry storm nhiều pods | Global AS budget giữ |
| 31 | Bulkhead full | Local overload, no bypass |
| 32 | Pool acquire timeout | Dependency/local capacity error |
| 33 | AS caller secret rotation | Không log secret, caller alert |
| 34 | Gateway rewrite 503 thành 401 | End-to-end test fail |
| 35 | Gateway forwards Basic challenge | Redaction/contract test fail |
| 36 | Client nhận 503 | Không refresh storm |
| 37 | Client nhận 401 invalid_token | Bounded refresh behavior |
| 38 | Metrics taxonomy | Inactive tách AS errors |
| 39 | Logs/traces | Không raw token/secret/PII |
| 40 | AS outage + no verified cache | Protected operation luôn fail closed |

Ma trận cần kết hợp unit tests cho classifier, integration tests qua filter chain, AS HTTP stub, cache integration, gateway E2E và client SDK tests. Không chỉ assert status; kiểm SecurityContext, authorities, database side effects, retry attempts và logs.

## 36. Checklist code review

- [ ] Không catch broad Exception rồi đổi thành invalid_token.
- [ ] active:false được phân biệt với AS caller/transport/protocol errors.
- [ ] Không có default principal/active=true/fail-open fallback.
- [ ] Exception cause/category được giữ để vận hành.
- [ ] HTTP mapping có chủ đích và integration-tested theo Spring Security version.
- [ ] 401 invalid_token chỉ dùng khi token thực sự được xác minh là unusable.
- [ ] 403 insufficient_scope chỉ dùng sau authentication thành công.
- [ ] AS caller 401/403 không bị nhầm với user token 401.
- [ ] Retry chỉ cho transient categories, có deadline/budget/backoff.
- [ ] Circuit breaker/bulkhead không bypass validation.
- [ ] Cache positive có hard exp/revocation freshness bound.
- [ ] Stale cache không được dùng vô thời hạn.
- [ ] Logs/metrics/traces không chứa bearer token/Basic secret/PII.
- [ ] Gateway/client không rewrite dependency errors thành invalid token.
- [ ] Negative tests xác nhận không có protected side effects khi AS lỗi.

## 37. Checklist vận hành production

- [ ] Có dashboard tách client→RS và RS→AS.
- [ ] Có metrics cho attempts/lookup, AS status, latency, retry và pool.
- [ ] Có alert AS caller 401/403, 429, 5xx, timeout và protocol failure.
- [ ] active:false ratio được theo dõi riêng.
- [ ] Có SLO dependency, RS authn và protected API.
- [ ] Có runbook secret rotation, AS outage, cache stale và retry storm.
- [ ] Có synthetic valid/inactive/AS unavailable probes.
- [ ] Có redaction kiểm thử trên APM, proxy, application logs.
- [ ] Có AS quota/concurrency budget được chia sẻ giữa RS pods.
- [ ] Có fail-closed test khi cache và AS đồng thời unavailable.
- [ ] Có client SDK retry/refresh contract.
- [ ] Có incident owner/escalation path với AS platform.

## 38. Câu hỏi tự kiểm tra

**1. Vì sao AS timeout không phải invalid_token?**  
Vì RS chưa nhận được kết quả để kết luận token active hay inactive.

**2. RFC 7662 active:false có phải lỗi AS không?**  
Không. Đó là response hợp lệ cho token không usable đối với caller.

**3. Vì sao AS HTTP 401 khác API HTTP 401?**  
AS 401 có thể là RS caller credential sai; API 401 có thể là end-user bearer token invalid.

**4. Khi nào trả 403 insufficient_scope?**  
Sau khi token đã được xác thực và thiếu scope cần thiết.

**5. Fail closed có bắt buộc trả 401 không?**  
Không. Có thể trả 502/503/504 theo dependency error contract trong khi vẫn deny protected operation.

**6. Vì sao map mọi exception thành 401 gây refresh storm?**  
Client tưởng token hết hạn và đồng loạt gọi token endpoint.

**7. Vì sao retry active:false là sai?**  
Đó là token result hợp lệ, không phải transient dependency failure.

**8. Retry AS 503 cần giới hạn gì?**  
Attempts, deadline, backoff, jitter, retry budget và global concurrency.

**9. Circuit breaker OPEN có thể dùng fallback active=true không?**  
Không. Chỉ verified fresh cache theo policy; nếu không có thì fail closed.

**10. Cache stale có thể che revocation thế nào?**  
RS tiếp tục dùng active state cũ sau khi token bị revoke.

**11. Vì sao 403 cho AS outage gây hiểu nhầm?**  
Nó nói principal authenticated nhưng thiếu quyền, trong khi RS chưa xác minh được principal.

**12. Vì sao phải tách logical lookups và HTTP attempts?**  
Một lookup có thể cache hit, single-flight hoặc nhiều retries; attempts mới là tải thật AS nhận.

**13. Có nên forward WWW-Authenticate của AS tới client?**  
Không; đó có thể là challenge cho RS caller, không phải end-user token.

**14. Response body dependency error nên chứa gì?**  
Error code ổn định và server-generated request ID, không có upstream details/credential.

**15. AS caller secret sai thì client có nên refresh user token?**  
Không. Cần sửa RS-to-AS registration/credential.

**16. AS protocol response thiếu active phải xử lý sao?**  
Reject response, classify protocol failure và fail closed.

**17. Health probe có nên gọi introspection liên tục?**  
Không; có thể tạo tải và khuếch đại outage. Dùng dependency health/synthetic probe cadence riêng.

**18. Khi nào dùng 502, 503 hay 504?**  
Theo API contract để biểu diễn upstream/protocol failure, service unavailable hoặc timeout; RFC 7662 không bắt buộc mapping public cụ thể.

**19. Làm sao chứng minh không fail open?**  
Fault-injection AS timeout/503/cache miss và assert không có principal, DB read/write hoặc protected side effect.

**20. Nguyên tắc cốt lõi?**  
**Không biết token active không có nghĩa token invalid; không liên lạc được AS không phải lý do cấp quyền. Phân loại đúng lỗi, trả error contract đúng, giữ fail closed và quan sát đủ để phục hồi dependency.**

## 39. Observability: phải nhìn được hai HTTP hops

Có hai HTTP exchanges khác nhau:

```text
Hop A: Client -> RS
  Bearer access token
  API status / WWW-Authenticate

Hop B: RS -> AS
  RS caller authentication
  POST introspection form with token
  AS HTTP status / active response
```

Dashboard phải tách:
- Client-facing API 401/403/502/503/504.
- AS-facing HTTP 200 active/inactive, 400/401/403/429/5xx.
- Connect/read/TLS errors.
- Logical introspection lookups và actual HTTP attempts.
- Cache hits/misses/age/stale rejection.
- Authentication result và post-authentication authorization result.

Nếu chỉ nhìn API 401, operator không biết AS đã trả inactive hay RS caller credential bị từ chối.

## 40. Metrics tối thiểu cho error taxonomy

Các tên sau là custom metrics minh họa:

```text
oauth_introspection_http_attempts_total
oauth_introspection_http_responses_total{outcome}
oauth_introspection_duration_seconds
oauth_introspection_inflight
oauth_introspection_pool_pending
oauth_introspection_retries_total{reason}
oauth_token_cache_accesses_total{layer,result}
oauth_token_cache_entry_age_seconds
oauth_authentication_results_total{result}
oauth_authorization_denials_total{reason}
oauth_dependency_failures_total{dependency,kind}
oauth_security_fail_open_total
```

Không nhất thiết phải triển khai mọi metric, nhưng taxonomy cần đủ để phân biệt token inactive với dependency error, caller authentication với end-user token, scope denied với AS outage, cache stale rejection với cache miss bình thường và retry attempt với logical request.

Metric oauth_security_fail_open_total nếu có phải tăng khi detector phát hiện bất kỳ path nào bypass validation; không được tạo metric luôn bằng zero mà không có test/oracle.

## 41. PromQL: AS dependency error ratio

Giả sử custom counter có outcomes active, inactive, caller_401, caller_403, rate_limited, server_error, timeout, protocol_error:

```promql
sum(rate(oauth_introspection_http_responses_total{
  outcome=~"caller_401|caller_403|rate_limited|server_error|timeout|protocol_error"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_http_responses_total[5m])), 1)
```

Inactive ratio riêng:

```promql
sum(rate(oauth_introspection_http_responses_total{
  outcome="inactive"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_http_responses_total[5m])), 1)
```

Không đưa inactive vào dependency error numerator nếu AS trả response đúng contract. Đây là schema ví dụ; metric labels phải khớp instrumentation thực tế.

## 42. PromQL: retries trên mỗi logical lookup

```promql
sum(rate(oauth_introspection_retries_total[5m]))
/
clamp_min(sum(rate(oauth_introspection_lookups_total[5m])), 1)
```

Nếu ratio tăng trong lúc AS 429/5xx tăng, có thể retry amplification. Kiểm attempts/lookup, cache misses và AS quota trước khi tăng retry count.

Không tính cache hits vào AS HTTP attempts. Nếu single-flight gộp nhiều lookups vào một call, logical lookup count có thể cao hơn actual attempts; dashboard cần giải thích rõ.

## 43. Logs: ghi category, không ghi credential

Một structured log event an toàn hơn:

```json
{
  "event": "oauth_introspection_failed",
  "service": "orders-resource-server",
  "issuer_group": "regional-a",
  "caller_registration": "orders-rs-prod",
  "outcome": "as_timeout",
  "upstream_status": null,
  "attempt": 1,
  "duration_ms": 180,
  "cache_layer": "miss",
  "trace_id": "restricted-correlation-id",
  "deployment_version": "2026.12.05.2"
}
```

Không ghi Authorization header, raw token, token hash, Basic secret, form body hoặc toàn bộ AS response. Exception message có thể chứa URI/body/user input; chỉ ghi sanitized diagnostic code và exception category.

Nếu cần điều tra một token cụ thể, dùng audit workflow hạn quyền, retention và access logging; không dùng metric label hoặc debug log như token registry.

## 44. Tracing: phân biệt introspector duration và AS HTTP duration

Span tree minh họa:

```text
HTTP GET /api/orders/{id}             SERVER
  bearer.resolve                      INTERNAL
  oauth.introspection                 INTERNAL
    cache.lookup                      INTERNAL
    HTTP POST /oauth/introspect       CLIENT
  authorization.scope                 INTERNAL
  authorization.tenant_acl            INTERNAL
  db.orders.select                    CLIENT/DB
```

Một outer span quanh introspector có thể bao gồm cache và AS call. HTTP client span đo remote call riêng. Không gọi outer duration là AS latency.

Không gắn token, subject, email, tenant ID unbounded, request body hoặc Basic header vào span attributes. Sampled traces không thay metrics để tính exact attempt rate.

## 45. Alert theo failure category, không theo một counter tổng

| Alert | Ý nghĩa | Hành động |
| --- | --- | --- |
| AS caller 401/403 spike | RS credential/registration lỗi | Kiểm secret rotation, caller permissions |
| AS 429 tăng | Quota/rate limit | Giảm retries, xem cache miss/capacity |
| AS 5xx/timeout tăng | Dependency outage/degradation | AS incident, bulkhead, fail closed |
| Protocol failures | AS contract/parser mismatch | Kiểm version/schema/deploy |
| Inactive ratio spike | Token/client/issuer behavior đổi | Điều tra traffic, không mặc định AS outage |
| Retry amplification | RS tăng tải khi dependency lỗi | Hạ retry budget, backoff |
| Cache stale rejection | Cache age/policy issue | Kiểm TTL, exp, invalidation |
| Unauthorized success | Security boundary có thể bị phá | Critical incident/containment |

Alert cần minimum sample, duration, owner, runbook và dashboard. Một token inactive đơn lẻ thường là outcome bình thường; AS caller 401 có thể là critical ngay khi có spike đáng kể.

## 46. SLO và error budget không được che token outcomes

Nên có ít nhất ba SLO khác nhau:

- **AS dependency SLO:** tỷ lệ HTTP introspection attempts có response hợp lệ và latency đạt.
- **RS authentication SLO:** tỷ lệ logical auth attempts được phân loại đúng trong latency budget.
- **Protected API SLO:** tỷ lệ request hợp lệ nhận kết quả đúng trong latency budget.

Security invariants nằm ngoài việc “đạt SLO”: unauthorized success phải bằng zero; expired/revoked cache acceptance phải bằng zero theo policy.

Inactive không phải AS availability error. Nhưng nếu client-visible API từ chối một token active vì RS không thể gọi AS, đó vẫn là user-visible availability impact. Báo cáo cả dependency SLO lẫn API SLO để không che tác động.

## 47. Response contract cho dependency failure

Một response body ổn định có thể:

```json
{
  "error": "authentication_service_unavailable",
  "message": "Authentication could not be completed. Retry later.",
  "request_id": "server-generated-correlation-id"
}
```

Chọn HTTP 502/503/504 theo API contract:
- 502 có thể diễn đạt upstream response/protocol failure.
- 503 có thể diễn đạt service dependency/capacity unavailable.
- 504 có thể diễn đạt timeout chờ upstream.
- 500 dành cho lỗi nội bộ không mong đợi.

Đây là API design choice; RFC 7662 không quy định status public mà RS phải trả khi AS lỗi. Không forward AS body, AS headers hoặc caller challenge.

## 48. Gateway không được rewrite dependency error thành invalid_token

Kiểm:
- Gateway không biến mọi 5xx thành 401.
- Gateway không tự retry POST introspection ngoài RS retry budget.
- Gateway không forward AS Basic challenge cho client.
- Gateway không cache 401/503 auth responses theo key thiếu identity context.
- Gateway không strip WWW-Authenticate cho token failures hợp lệ.
- Gateway không chuyển Bearer token tới upstream host ngoài allowlist.
- API 503/504 giữ correlation ID.
- Retry non-idempotent business operation có idempotency policy.

Một RS mapping đúng vẫn có thể bị gateway làm sai semantics; cần test end-to-end.
## 49. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): request/response, active state, protected-resource caller authentication.
- [RFC 7662 section 2.1 — Introspection Request](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.1): POST request và caller authentication.
- [RFC 7662 section 2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): active và metadata.
- [RFC 7662 section 4 — Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): caching/freshness tradeoff.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): invalid_token, insufficient_scope và Bearer challenge.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revocation semantics.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth security recommendations.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): OpaqueTokenIntrospector and authentication.
- [Spring Security — Bearer Token Authentication](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): filter/provider and entry point behavior.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer and observations.
- [OpenTelemetry — HTTP Metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/): client/server duration metrics.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert rules and annotations.
- [Prometheus — Histograms](https://prometheus.io/docs/practices/histograms/): histogram buckets and quantiles.
- [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html): sanitized error handling.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): secrets/PII redaction.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and deny-by-default.
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/): overload control, load shedding and retries.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): error budgets and actionable alerts.

> **Ghi nhớ:** **AS không trả lời được không đồng nghĩa token invalid, và tuyệt đối không đồng nghĩa token active.** `active:false` là token result hợp lệ; AS caller 401/403, 429, 5xx, timeout, TLS và malformed response là dependency/config/protocol failures cần phân loại riêng. Không nuốt exception, không map mọi lỗi thành 401/403, không tạo principal mặc định, không retry vô hạn và không dùng stale cache để che outage. Trả 401 `invalid_token` chỉ khi token thực sự được xác minh là unusable; trả 403 `insufficient_scope` chỉ khi đã authenticated nhưng thiếu quyền; lỗi AS phải theo dependency error contract như 502/503/504. **Khi không có verified fresh state, fail closed, không có protected side effect, và cung cấp metrics/logs/traces đủ an toàn để operator khôi phục AS.**



