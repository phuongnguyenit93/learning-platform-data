# Theo dõi introspection trong vận hành OAuth 2.0 opaque token

> **Chương:** Operations  
> **Bài học:** Theo dõi introspection  
> **Phạm vi:** OAuth 2.0 opaque access token, RFC 7662 Token Introspection, Authorization Server (AS), Resource Server (RS), Spring Security, Micrometer, Spring Boot Actuator, OpenTelemetry, alerting và incident response.  
> **Mục tiêu:** Thiết kế khả năng quan sát để đội vận hành trả lời được: RS có gọi đúng AS không, AS có trả lời đúng và kịp thời không, token inactive có bị phân biệt với dependency failure không, cache có che revocation không, và request bị từ chối có thật sự không được truy cập dữ liệu?

## 1. Vì sao phải theo dõi remote introspection?

Với opaque access token, Resource Server thường không tự xác định trạng thái token bằng cách giải mã nội dung. RS gửi token tới AS qua endpoint introspection, nhận metadata như `active`, `scope`, `aud`, `exp`, rồi áp dụng authorization policy.

```mermaid
flowchart LR
    C[Client] --> G[Gateway]
    G --> R[Resource Server]
    R --> I[Bearer filter / Introspector]
    I --> A[Authorization Server]
    A --> T[Token state / policy]
    T --> A
    A --> I
    I --> R
    R --> P[Audience / scope / tenant / ACL]
    P --> D[Business data]
    D --> R
    R --> C
```

Khi người dùng báo “API chậm” hoặc “tất cả request bị 401”, đội vận hành phải phân biệt:

- RS không nhận request hoặc route sai.
- RS không trích được Bearer token.
- RS không gọi introspection vì cache hit.
- RS gọi sai AS/caller credential.
- AS trả `active:false` cho token.
- AS bị 429/5xx/timeout.
- Response AS sai schema hoặc không parse được.
- Audience/scope/tenant policy từ chối sau khi token active.
- DB/ACL chậm hoặc từ chối domain access.
- Gateway thay đổi status/header sau khi RS trả kết quả.

**Không có một metric “auth failures” duy nhất đủ để chẩn đoán tất cả các trường hợp này.**

## 2. Observability gồm metrics, logs, traces và events

| Signal | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| Metrics | Bao nhiêu, nhanh/chậm, xu hướng nào? | AS p99, inactive ratio, cache hit rate |
| Logs | Một sự kiện cụ thể đã xảy ra vì sao? | Caller registration B nhận HTTP 401 từ AS |
| Traces | Request đi qua những tầng nào và mất thời gian ở đâu? | Gateway → RS → introspection → DB |
| Events | Trạng thái vận hành/security thay đổi lúc nào? | AS credential rotated, tenant disabled, breaker opened |

Bốn signals bổ trợ nhau. Metrics phát hiện bất thường trên diện rộng; logs giải thích một sự kiện bằng correlation ID; traces chỉ ra dependency/span gây latency; events cung cấp bối cảnh deploy, secret rotation, failover hoặc revoke event.

Không dùng metrics labels làm log database, cũng không ghi toàn bộ token introspection response vào trace để “dễ debug”.

## 3. Phân biệt kết quả token với tình trạng dịch vụ

RFC 7662 cho phép AS trả HTTP 200 với `active:false` khi token không usable đối với caller. Đây là **một introspection response hợp lệ**, không phải AS outage.

| Quan sát | Phân loại nội bộ | Có phải token invalid? | Có tính là AS availability error? |
| --- | --- | --- | --- |
| HTTP 200 `active:true` | `TOKEN_ACTIVE` | Không | Không |
| HTTP 200 `active:false` | `TOKEN_INACTIVE` | Có, đối với caller/context đó | Không |
| HTTP 401 từ AS | `AS_CALLER_AUTH_FAILURE` | Chưa chứng minh | Có, theo dependency contract |
| HTTP 403 từ AS | `AS_CALLER_POLICY_FAILURE` | Chưa chứng minh | Có/contract failure |
| HTTP 429 | `AS_RATE_LIMITED` | Chưa chứng minh | Có, capacity/rate signal |
| HTTP 5xx | `AS_SERVER_FAILURE` | Chưa chứng minh | Có |
| Timeout/connection reset | `AS_NETWORK_FAILURE` | Chưa chứng minh | Có |
| TLS trust/hostname failure | `AS_TRUST_FAILURE` | Chưa chứng minh | Có |
| Malformed response | `AS_PROTOCOL_FAILURE` | Chưa chứng minh | Có |
| Audience/scope policy deny ở RS | `RS_AUTHZ_DENY` | Token có thể active | Không phải AS outage |

Đây là taxonomy ví dụ; nhóm phải thống nhất exception mapping thực tế trong Spring Security version/app. **Không catch mọi exception rồi ghi “invalid token”**: nó che AS outage và có thể kích hoạt client refresh storm.

## 4. Xác định SLI đúng cho introspection

Một bộ SLI hữu ích:

1. **Introspection request rate:** số HTTP calls thực tế RS gửi tới AS, bao gồm retries.
2. **Introspection latency:** thời gian từ client HTTP call bắt đầu đến khi nhận/parse response.
3. **Introspection availability:** tỷ lệ attempts nhận được response hợp lệ theo dependency contract.
4. **Token inactive ratio:** tỷ lệ response HTTP 200 `active:false`.
5. **AS protocol failure ratio:** response malformed/thiếu field bắt buộc/invalid type theo strictness policy.
6. **Cache hit ratio:** L1/L2 hit trên lookup đủ điều kiện.
7. **Cache age/freshness:** tuổi entry positive khi được dùng.
8. **Revocation visibility lag:** thời gian từ revoke event/AS state change tới lần RS deny theo policy.
9. **Authentication outcome:** accepted/inactive/dependency error.
10. **Authorization outcome:** scope/tenant/owner/ACL deny sau authentication.
11. **Pool saturation:** active connections, pending acquire, acquire timeout.
12. **Retry amplification:** số HTTP attempts trên mỗi logical cache miss.

Đừng gộp `TOKEN_INACTIVE` vào `AS_UNAVAILABLE` trong availability SLI. AS trả `active:false` thành công có nghĩa dependency đang trả lời; user token bị từ chối là kết quả bảo mật khác.

## 5. Ví dụ SLO cho dependency introspection

Một SLO minh họa:

> Trong cửa sổ 30 ngày, ít nhất 99,95% logical introspection lookups **cần gọi AS** hoàn tất bằng response hợp lệ trong 150ms; loại `active:false` khỏi lỗi availability nhưng tính AS 429/5xx/timeout/protocol failures; không chấp nhận positive cache entry quá `exp`; revocation visibility không vượt 5 giây theo policy; không có unauthorized success.

Cần phân biệt dependency SLO, RS authentication SLO, API SLO và security invariant. Các số trên chỉ là ví dụ; chọn theo risk, AS contract, topology, token TTL, revoke requirements và customer commitments.

**Không định nghĩa availability chỉ bằng HTTP 2xx của API**: API 401 hợp lệ có thể là success về authentication behavior nhưng không phải business success.

## 6. Logical lookup khác HTTP attempt

Một request có thể L1 hit, L2 hit, cache miss gọi AS, retry sau transient failure, hoặc đợi một single-flight call. Vì vậy, các counters cần định nghĩa riêng:

```text
logical_introspection_lookups_total
  = authentication lookups reaching introspector

introspection_cache_accesses_total
  = cache operations by layer and result

introspection_http_attempts_total
  = actual outbound HTTP requests to AS, including retries

introspection_http_responses_total
  = actual AS HTTP responses by status class

authentication_results_total
  = final RS authentication result

authorization_decisions_total
  = post-authn scope/tenant/ACL decisions
```

Nếu đếm logical lookups thay cho HTTP attempts, retry storm có thể bị che. Nếu đếm cache hit như AS request, dashboard ước lượng sai tải AS.

## 7. Đo latency ở đúng ranh giới

```text
RS request duration
  ├─ Bearer token resolution
  ├─ introspector duration
  │    ├─ cache lookup
  │    └─ AS HTTP client duration
  │         ├─ connection pool wait
  │         ├─ DNS/connect/TLS
  │         ├─ request write
  │         ├─ AS queue + token lookup
  │         └─ response read/parse
  ├─ scope/audience/tenant authorization
  ├─ business DB/service
  └─ response serialization
```

Timer đặt quanh `OpaqueTokenIntrospector.introspect` có thể đo toàn bộ introspector gồm cache + delegate. HTTP client timer bên trong delegate đo outbound call. Hai metric có thể khác nhau; đó là chủ ý.

Đừng gắn nhãn “AS latency” cho timer bao gồm Redis L2 và local cache lookup.

## 8. Không suy p99 tổng bằng tổng p99 từng tầng

Ví dụ AS client p99=120ms, DB p99=80ms, gateway p99=30ms **không chứng minh** API p99=230ms. Percentile của tổng phụ thuộc phân phối và tương quan giữa các tầng. Dùng end-to-end traces/histograms trên cùng traffic để đo API p95/p99 thực tế.

Khi AS p99 tăng nhưng API p99 không tăng, có thể cache hit nhiều. Khi API p99 tăng mà AS p99 ổn định, tìm DB, Redis, thread/pool queue, CPU/GC hoặc gateway.

## 9. Bộ metric tối thiểu và định nghĩa

Tên dưới đây là **custom application metrics**, không mặc định Spring Boot tự xuất đúng tên này:

| Metric | Type | Ý nghĩa |
| --- | --- | --- |
| `oauth_introspection_lookups_total` | Counter | Logical lookups |
| `oauth_introspection_http_attempts_total` | Counter | Outbound HTTP attempts, gồm retry |
| `oauth_introspection_http_responses_total` | Counter | AS responses theo status/outcome |
| `oauth_introspection_duration_seconds` | Histogram/Timer | Introspector end-to-end duration |
| `oauth_introspection_http_duration_seconds` | Histogram/Timer | AS HTTP client duration |
| `oauth_introspection_inflight` | Gauge | Calls đang in-flight |
| `oauth_introspection_pool_pending` | Gauge | Requests đang chờ connection |
| `oauth_token_cache_accesses_total` | Counter | L1/L2 hit/miss/expired |
| `oauth_token_cache_entry_age_seconds` | Histogram | Tuổi entry khi được dùng |
| `oauth_authentication_results_total` | Counter | Accepted/inactive/dependency error |
| `oauth_authorization_denials_total` | Counter | Scope/tenant/ACL denials |
| `oauth_introspection_retries_total` | Counter | Retry attempts |
| `oauth_revocation_visibility_seconds` | Histogram | Độ trễ revoke-to-deny nếu đo được |

Metric phải có help/description, unit, owner, label schema và cách reset/aggregation. Tránh tạo nhiều metric gần giống nhau nhưng định nghĩa khác nhau.

## 10. Label cardinality: đừng biến Prometheus thành kho danh tính

Không dùng raw bearer token, token fingerprint, `sub`, username, email, client session ID, order ID, invoice ID, request ID, trace ID, full URL chứa resource ID hoặc AS response body làm metric labels.

Các label bounded có thể dùng:

```text
environment = prod|staging|dev
issuer_group = primary|regional-a|regional-b
resource_server = orders|billing|profile
as_outcome = active|inactive|caller_401|rate_limited|server_error|timeout|protocol_error
cache_layer = l1|l2|none
cache_result = hit|miss|expired|stale_rejected
http_method = GET|POST|PUT|DELETE|OTHER
route = /api/orders/{id}
```

`tenant_tier`/`region_group` chỉ nên dùng nếu giá trị bounded, được whitelist và có mục đích vận hành rõ. Điều tra tenant cụ thể qua access-controlled logs/traces/audit với retention/RBAC; không đẩy ID vào mọi time series.

## 11. Micrometer Timer wrapper quanh introspector

Ví dụ wrapper đo thời gian `introspect`:

```java
final class TimedOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final MeterRegistry registry;

    TimedOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            MeterRegistry registry) {
        this.delegate = delegate;
        this.registry = registry;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";

        try {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);
            outcome = "accepted";
            return principal;
        } catch (BadOpaqueTokenException inactive) {
            outcome = "inactive";
            throw inactive;
        } finally {
            sample.stop(Timer.builder("oauth.introspection.duration")
                .description("Duration of opaque token introspection")
                .tag("outcome", outcome)
                .register(registry));
        }
    }
}
```

Cần imports Spring Security/Micrometer phù hợp phiên bản. Đây là **custom Timer**, không phải metric built-in chắc chắn có sẵn.

Giới hạn:
- `BadOpaqueTokenException` cần đúng exception taxonomy/version.
- Nếu network error cũng bị wrap cùng exception, tag `inactive` sẽ sai; phân loại nguồn lỗi rõ hơn.
- Wrapper ngoài cache đo hit+miss; wrapper trong delegate đo phần khác.
- Không tag token, `sub`, email hoặc tenant ID.
- Không swallow exception hoặc tạo principal giả để timer không ghi lỗi.

## 12. Tách metric HTTP client khỏi metric introspector

Spring Boot có HTTP client observations tùy client implementation và auto-configuration/version. OpenTelemetry stable convention gồm `http.client.request.duration`, unit giây; inbound counterpart là `http.server.request.duration`. Micrometer registry có thể xuất tên khác qua exporter.

Kiểm tra series thực tế:

- HTTP method/route normalized, không token query.
- Status code hoặc low-cardinality outcome.
- Client/server address ở mức service name/group.
- Duration histogram.
- Retry count/attempt.
- Connection pool wait/active/pending nếu client cung cấp.

**Không giả định Spring tự instrument mọi custom HTTP client/connection pool**. Nếu thư viện không có instrumentation, thêm custom observation/metrics.

## 13. Dashboard vận hành tối thiểu

Một dashboard nên chia panel:

1. **Traffic:** API received/completed/useful RPS, logical introspection lookups, outbound AS attempts/s.
2. **Latency:** introspector p50/p95/p99, AS HTTP p50/p95/p99, API p95/p99.
3. **Outcome:** active, inactive, AS 401, 403, 429, 5xx, timeout, malformed.
4. **Cache:** L1/L2 hit/miss, entry age, expired/stale reject, eviction, occupancy.
5. **Capacity:** AS in-flight, RS outbound pool active/pending, pool timeouts, AS CPU/DB saturation nếu được chia sẻ.
6. **Resilience:** retries, circuit state, bulkhead rejects, queue depth.
7. **Security:** audience/issuer/scope/tenant/ACL denies, revoke-to-deny lag, unauthorized success indicator (must remain zero).
8. **Change context:** deployments, AS credential rotations, config/policy version, failovers.

Dashboard phải giúp operator đi từ **triệu chứng → dependency → request sample/log/trace**.

## 14. PromQL: đo AS error ratio mà không tính inactive là outage

Giả sử custom counter `oauth_introspection_http_responses_total` có labels `outcome`, `issuer_group`. Tỷ lệ dependency errors minh họa:

```promql
sum(rate(oauth_introspection_http_responses_total{
  outcome=~"caller_401|caller_403|rate_limited|server_error|timeout|protocol_error"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_http_responses_total[5m])), 1)
```

Tỷ lệ inactive riêng:

```promql
sum(rate(oauth_introspection_http_responses_total{
  outcome="inactive"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_http_responses_total[5m])), 1)
```

Không đưa `inactive` vào dependency error numerator. Tên metric/labels là **schema ví dụ**; cần đồng bộ instrumentation thực tế và tránh denominator bằng 0.

## 15. PromQL: p99 introspection duration

Nếu metric là custom histogram `oauth_introspection_http_duration_seconds_bucket`:

```promql
histogram_quantile(
  0.99,
  sum by (le, issuer_group) (
    rate(oauth_introspection_http_duration_seconds_bucket[5m])
  )
)
```

Và p99 end-to-end RS:

```promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
```

Tên thứ hai chỉ là **một ví dụ exporter mapping**. Spring Boot/Micrometer có thể export `http.server.requests` hoặc tên khác; OTel stable metric convention dùng `http.server.request.duration`. Kiểm registry thật trước khi dùng query.

Histogram cần bucket đủ gần latency SLO (ví dụ 50ms, 100ms, 150ms, 250ms, 500ms, 1s) và không làm cardinality/series tăng vô hạn.

## 16. PromQL: cache hit ratio

Giả sử counter `oauth_token_cache_accesses_total` có labels `layer` và `result`:

```promql
sum(rate(oauth_token_cache_accesses_total{result="hit"}[5m]))
/
clamp_min(
  sum(rate(oauth_token_cache_accesses_total{
    result=~"hit|miss"
  }[5m])),
  1
)
```

Cần tách L1 và L2. Nếu L2 hit được tính sau L1 miss, denominator có thể là **cache lookups theo layer** chứ không phải logical token lookups; document rõ để không cộng nhầm.

Hit ratio tăng bất thường có thể là cache key sai, cross-caller projection reuse hoặc metrics instrumentation đếm double. So sánh hit ratio với AS request count và test correctness.

## 17. PromQL: retries và in-flight

Retries per logical lookup:

```promql
sum(rate(oauth_introspection_retries_total[5m]))
/
clamp_min(sum(rate(oauth_introspection_lookups_total[5m])), 1)
```

In-flight gauge:

```promql
max(oauth_introspection_inflight)
```

Pending pool gauge:

```promql
max(oauth_introspection_pool_pending)
```

Một giá trị in-flight cao không tự là incident; so với capacity, p99, AS concurrency và queue wait. Retry ratio tăng nhanh khi AS error rate tăng là tín hiệu retry amplification. Gauge nên được cập nhật/cleanup đúng lifecycle để không kẹt số liệu khi request bị cancel.

## 18. Alert theo triệu chứng và tác động

Không nên alert chỉ vì AS 503 xuất hiện một lần. Alert cần xem:

- Tỷ lệ lỗi và absolute volume.
- Duration và persistence.
- Tác động đến API SLO/useful RPS.
- Cache freshness còn an toàn không.
- Số RS pods/tenants/regions bị ảnh hưởng.
- Có thể tự recover không hay cần on-call action.

Ví dụ alert policy:

| Alert | Điều kiện minh họa | Mức |
| --- | --- | --- |
| AS introspection error ratio high | >2% trong 5 phút và có đủ sample | Warning |
| AS caller auth failure | Bất kỳ spike đáng kể theo caller group | Critical config/security |
| AS p99 high | >150ms trong 10 phút | Warning |
| Pool acquire timeout | Tăng liên tục và pool pending cao | Critical nếu ảnh hưởng API |
| Retry amplification | Attempts/lookup >1,2 trong 5 phút | Warning |
| Cache stale rejection spike | Tăng bất thường | Warning/security investigation |
| Revocation visibility SLO breach | p99 vượt approved budget | Critical |
| Unauthorized success | >0 confirmed | Critical security incident |
| AS inactive ratio changed | lệch baseline lớn | Investigate traffic/token issuer |

Số thresholds phải theo SLO, baseline và error budget. Một tenant-specific burst có thể là normal usage hoặc attack; cần bounded tenant tier context và logs có quyền truy cập.

## 19. Multi-window burn-rate alert cho SLO

Nếu SLO 99,95%, error budget ratio là 0,0005. Burn rate:

\[
\text{burn rate} =
\frac{\text{observed error ratio}}{\text{allowed error ratio}}
\]

Ví dụ error ratio 0,5% = 0,005:

\[
0{,}005/0{,}0005=10
\]

Tức tiêu thụ budget nhanh gấp 10 lần tốc độ cho phép. Có thể kết hợp short window và long window để tránh noise, ví dụ 5m/1h cho page và 30m/6h cho ticket, nhưng policy thực tế tùy SLO.

**Không dùng `active:false` làm availability error** nếu AS trả đúng protocol. Đối với user-facing API SLO, có thể đo client-visible request failure separately, nhưng phải ghi rõ định nghĩa.

## 20. Logs có cấu trúc cho một lần introspection lỗi

Một event nội bộ đã redacted có thể:

```json
{
  "event": "oauth_introspection_failed",
  "timestamp": "2026-12-05T10:15:30.120Z",
  "service": "orders-resource-server",
  "environment": "production",
  "issuer_group": "regional-a",
  "resource_server": "orders",
  "caller_registration": "orders-rs-prod",
  "outcome": "as_timeout",
  "upstream_status": null,
  "attempt": 1,
  "duration_ms": 180,
  "cache_layer": "miss",
  "trace_id": "access-controlled-correlation-id",
  "deployment_version": "2026.12.05.2"
}
```

Không có `Authorization`, raw token, token hash, Basic secret, `sub`, email hoặc toàn bộ AS response. `trace_id`/correlation ID không được dùng làm metric label.

Logs phải cho operator biết **service/caller/issuer group, outcome, latency, attempt và version** để xác định phạm vi; nếu cần điều tra token cụ thể, dùng audit flow riêng với access controls.

## 21. Không log lỗi exception message tùy tiện

Ví dụ nguy hiểm:

```java
log.error("Introspection failed for token {}", token);
log.error("AS error: {}", exception.getMessage());
```

`exception.getMessage()` có thể chứa URI, body, user input hoặc data do HTTP library đưa vào. Tốt hơn:

```java
log.warn("OAuth introspection failed: outcome={}, caller={}, traceId={}",
    outcome, callerRegistration, traceId);
```

Chỉ log exception class/category và sanitized diagnostic code nếu đã kiểm nội dung. Stack traces có thể được giữ trong restricted telemetry theo policy, nhưng cần redaction và retention. **Không biến logs thành nơi lưu credential**.

## 22. Traces: một span cho introspection HTTP call

Span structure:

```text
HTTP GET /api/orders/{id}             SERVER
  oauth.bearer.resolve                INTERNAL
  oauth.introspection                 INTERNAL
    cache.lookup                      INTERNAL
    HTTP POST /oauth/introspect       CLIENT
  authz.scope                         INTERNAL
  authz.tenant_owner_acl              INTERNAL
  SELECT orders                       CLIENT/DB
```

Gắn attributes bounded:

- `oauth.issuer_group` (custom, whitelist).
- `oauth.resource_server`.
- `oauth.introspection.outcome`.
- `oauth.cache.layer`.
- `http.response.status_code` cho HTTP client span.
- `server.address`/`http.route` theo semantic conventions.

Không gắn raw token, `sub`, PII, request body hoặc Basic header. Không đặt token trong URL/query để trace tự thu thập.

## 23. Trace sampling phải giữ được lỗi hiếm và tail

Head-based sampling 1% có thể bỏ phần lớn traces bình thường và cũng có thể bỏ lỗi hiếm. Tail sampling có thể giữ slow/error traces ở collector nhưng tăng memory/collector requirements.

Một policy có thể:

- Sample tỷ lệ nhỏ các successful requests.
- Giữ AS timeout/5xx/429 traces.
- Giữ requests vượt latency threshold.
- Giữ một số 401/403 theo security investigation policy, nhưng tránh flood bởi random invalid tokens.
- Giữ deployment/credential-rotation trace context.
- Redact trước khi export.
- Giới hạn collector queue/storage.
- Kiểm overhead bằng benchmark sampling level.

Metrics vẫn là tín hiệu tổng thể; **không dựa hoàn toàn vào sampled traces** để tính exact AS QPS hoặc availability SLI.

## 24. Health checks không nên introspect token giả liên tục

Một liveness/readiness probe chạy mỗi giây và gọi AS introspection có thể:

- Tạo thêm AS QPS không gắn với người dùng.
- Làm AS outage khiến mọi RS pods restart liên tục.
- Khuếch đại outage và tạo thundering herd.
- Làm health status phản ánh dependency theo cách không đúng ý nghĩa.

Nên tách:

- **Liveness:** process/JVM có còn hoạt động và event loop/thread health ổn không?
- **Readiness:** RS có thể nhận traffic an toàn theo policy triển khai không?
- **Dependency health:** AS/Redis/DB reachability và latency, đo riêng.
- **Synthetic authentication probe:** một job riêng, có token/test caller/test AS được quản lý, chạy cadence thấp và alert độc lập.

Nếu readiness buộc phụ thuộc AS, hãy có design để AS outage không khiến mọi pod restart liên tục. Liveness đặc biệt **không** nên fail chỉ vì AS không phản hồi.

## 25. Synthetic monitoring có thể kiểm gì?

Một synthetic test có thể gửi token synthetic đã cấp trong môi trường monitoring tới một protected health-like route hoặc test-only endpoint và xác minh:

1. RS nhận Bearer header.
2. AS đúng được gọi với caller registration đúng.
3. AS trả `active:true` cho synthetic token.
4. RS kiểm audience/scope đúng.
5. Route trả kết quả expected, không có data nhạy cảm.
6. Latency nằm trong threshold.
7. Khi AS stub trả `active:false`, request bị deny.
8. Khi AS unavailable, RS fail closed theo contract.

**Không dùng production user token** trong synthetic monitor. Cần hạn chế quyền token, TTL ngắn, rotation, vault storage, log redaction và một resource không có side effects.

Synthetic monitoring bổ sung chứ không thay metrics thật; cadence 1/min không phản ánh burst 5.000 RPS.

## 26. Theo dõi cache freshness và revocation visibility

Cache dashboard tối thiểu:

- L1/L2 hits/misses theo issuer/RS group.
- Positive entry age distribution khi được dùng.
- Remaining lifetime to `notAfter`.
- Entries rejected vì stale/expired.
- Cache invalidation events received/processed/lag.
- Cache eviction, capacity, Redis errors.
- Inflight introspection response delayed sau revoke.
- AS fresh check rate sau cache expiry.

Để đo revoke-to-deny:

```text
t0 = authoritative revoke timestamp/event
t1 = first RS denial caused by new state
visibility lag = t1 - t0
```

Cần đồng bộ clock và phân biệt **first observed denial** với guarantee toàn bộ pods đã deny. Nếu có nhiều RS/regions, đo propagation tới từng deployment group. Không log token raw để correlate; dùng controlled test token ID trong test environment hoặc opaque event correlation có access controls.

## 27. Phân biệt revocation lag với token expiration

`exp` là thời điểm hết hạn của token theo AS response. Revocation có thể xảy ra **trước `exp`**. Hai tín hiệu khác nhau:

| Điều kiện | Cách quan sát |
| --- | --- |
| Token hết hạn tự nhiên | AS trả inactive/expired hoặc RS reject theo trusted expiry semantics |
| Token bị revoke | Revoke event/AS state thay đổi, RS deny trước exp theo SLO |
| Cache stale | RS dùng positive entry đã xác minh trước revoke trong TTL cho phép |
| AS outage | Không có kết quả xác minh mới; fail closed khi cache miss/expired |
| Clock skew | RS và AS hiểu thời điểm khác nhau, ảnh hưởng expiry/freshness |

Không suy mọi `active:false` là revocation; AS có thể trả inactive vì unknown, expired, revoked hoặc caller-specific policy. Public API không cần tiết lộ lý do chi tiết.

## 28. Alert cache hit ratio tăng bất thường

Cache hit tăng thường tốt, nhưng spike đột ngột có thể do:

- Traffic đổi sang vài hot tokens.
- TTL/config được tăng.
- Cache key thiếu issuer/RS caller/tenant context.
- Metrics double-count.
- Một pod đọc nhầm Redis namespace.
- AS outage khiến code reuse stale entries quá policy.

Điều tra song song:

1. AS HTTP attempts/s có giảm tương ứng không?
2. Cache entry age có tăng không?
3. `notAfter`/`exp` vẫn tuân thủ không?
4. Revocation visibility có vượt SLO không?
5. Có token audience/tenant mismatch hoặc cross-caller projection reuse?
6. L1/L2 versions/config hash có đồng nhất?
7. Unauthorized success/security-negative tests có báo gì?

**Không tự động tăng TTL khi hit ratio thấp**, cũng không coi hit ratio cao là bằng chứng đúng.

## 29. Alert AS caller credential failure

AS HTTP 401/403 thường gợi ý:

- Client ID/secret sai hoặc đã rotate.
- Secret mới chưa được mount ở mọi RS pods.
- Wrong tenant registration dùng caller credentials khác.
- AS client registration bị disabled/permission changed.
- RS đang gọi sai AS endpoint.
- Basic auth header bị proxy stripping/rewriting.
- Secret manager outage hoặc version mismatch.

Runbook nhanh:

- Xem caller registration/issuer group (không hiển thị secret).
- Kiểm deploy/rotation event và pod versions.
- Xác minh endpoint và TLS peer.
- Dùng test credential check có quyền hạn hẹp.
- Không retry vô hạn cùng secret.
- Không map thành user `invalid_token` rồi yêu cầu mọi clients refresh.
- Fail closed; nếu API policy định nghĩa 503, trả đúng dependency error.
- Rollback/rotate qua secret manager theo quy trình.

## 30. Alert AS 429/5xx và retry amplification

Một AS 429 spike có thể do RS QPS tăng, cache cold, burst, một tenant flood hoặc AS quota giảm. AS 5xx/timeout có thể do overload, token store, network hoặc deploy.

Theo dõi:

- AS calls/s theo caller registration.
- Logical lookups/s và attempts/lookup.
- AS status distribution.
- p95/p99 AS duration.
- Pool active/pending/timeouts.
- Cache hit/miss/cold-start.
- Retry budget consumed.
- AS CPU/DB/queue nếu có access.
- Per-tenant-tier traffic fairness.
- Client-visible 503/504 và SDK refresh/retry behavior.

Nếu retry ratio tăng trong khi AS error ratio tăng, **giảm retry fan-out và bounded concurrency** thường quan trọng hơn tăng retry count. Không tắt TLS hoặc fail open để giảm alert.

## 31. Alert khi revocation visibility vượt SLO

Nếu revoke-to-deny budget là 5 giây, alert cần đo distribution/measurement thực tế, không chỉ nhìn cache TTL config.

Các tín hiệu:
- p99 revocation visibility vượt approved budget.
- Event consumer lag tăng hoặc invalidation errors.
- Một RS pod không nhận revoke event đúng hạn.
- Positive cache age vượt hard policy.
- AS trả inactive nhưng RS vẫn trả protected 2xx.
- Cache entry được ghi sau revocation fence.
- Clock skew vượt margin cho phép.

Unauthorized success là critical security incident. Với low-volume systems, synthetic revoke tests giúp xác nhận propagation; không suy “không có alert” nghĩa là revoke đang hoạt động.

## 32. Security monitoring: audience/scope/tenant denial riêng biệt

Sau khi AS trả active, RS vẫn có thể từ chối vì audience không dành cho API, thiếu scope, tenant mismatch, membership bị revoke, owner/ACL deny, principal kind không phù hợp hoặc sender proof sai.

Metric taxonomy minh họa:

```text
authorization_denials_total{
  reason="wrong_audience|insufficient_scope|tenant_mismatch|owner_denied|principal_kind|sender_proof"
}
```

Không đưa resource ID/subject vào labels. Logs restricted có thể chứa context tối thiểu nếu policy cho phép. Alert khi pattern lệch baseline, ví dụ caller group tăng đột biến wrong-audience hoặc tenant mismatch.

Không coi mọi 403 là AS failure, và không giảm alert bằng cách bỏ authorization checks.

## 33. Unauthorized success phải có detector thực

Một counter tên oauth_unauthorized_success_total chỉ hữu ích nếu có oracle đáng tin. Có thể phát hiện qua:

- Security canary request dự kiến deny nhưng nhận 2xx.
- Audit policy event phát hiện cross-tenant/owner violation.
- Data-access instrumentation thấy row tenant khác authorization context.
- Gateway/backend identity mismatch.
- Cache projection mismatch.
- Incident response xác nhận.

Không tạo metric rồi luôn set zero mà không có detector. Cần định nghĩa invariant, event source, alert route và validation test.

## 34. Spring Boot Actuator và endpoint exposure

Ví dụ expose health/info/prometheus trong mạng nội bộ:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: when_authorized
```

Cấu hình chính xác tùy Spring Boot version và security chain. Actuator endpoints cần network boundary và authentication/authorization riêng. Không công khai dependency topology, AS internal URL, issuer list, caller registration, secret version hay cache contents.

Không tạo health indicator introspect token giả liên tục; dependency checks cần cadence/budget riêng.

## 35. Health checks không nên khuếch đại AS outage

Phân biệt:
- Liveness: process/JVM còn hoạt động, event loop/thread health.
- Readiness: pod có thể nhận traffic theo rollout policy.
- Dependency health: AS/Redis/DB reachability và latency, đo riêng.
- Synthetic authentication probe: job cadence thấp dùng test token/test caller.

Nếu liveness gọi AS mỗi giây, AS outage có thể khiến mọi RS pods restart, tạo thundering herd. Nếu readiness phụ thuộc AS, phải hiểu orchestration sẽ loại pod khỏi service khi AS down. Liveness không nên fail chỉ vì AS timeout.

Synthetic monitor không dùng production user token. Dùng token synthetic quyền tối thiểu, TTL ngắn, rotation và redaction.

## 36. Event log cho config/secret/policy changes

Các events nên có correlation với metrics:

```text
resource_server.started
resource_server.deployed
introspection_registration.changed
introspection_secret.rotated
introspection_endpoint.changed
cache_policy.changed
cache_namespace.changed
issuer_trust.changed
audience_policy.changed
tenant_registration.disabled
circuit_breaker.opened
circuit_breaker.closed
revocation_consumer.lagged
```

Log alias/version/actor/change ticket theo access policy, không ghi secret value. Khi AS caller 401 bắt đầu ngay sau rotation, event timeline giúp xác định nguyên nhân nhanh.

## 37. Theo dõi clock skew và expiry

Introspection response có thể chứa exp dạng NumericDate. Cache/RS cần clock đủ chính xác:

- NTP/chrony synchronization trên RS, AS, Redis và event consumers.
- Clock offset metrics/alerts.
- Safety margin trong expiry.
- Không cache quá exp.
- Test near-expiry token và timezone assumptions.
- Đo clock jump/VM suspend behavior.
- Log timestamps UTC, không so sánh local formatted strings.

RS clock chạy chậm có thể giữ cache active quá lâu; clock chạy nhanh có thể false reject. Dùng epoch seconds và clock policy nhất quán.

## 38. Protocol/schema failures cần metric riêng

AS HTTP 200 vẫn có thể sai protocol/schema:

```json
{"scope":"orders:read"}
```

Thiếu active không được tự hiểu là true. Các ca khác:
- JSON malformed/truncated.
- active sai type.
- scope/aud sai type theo contract.
- exp milliseconds bị hiểu nhầm seconds.
- Content-Type sai hoặc body quá lớn.
- Encoding bất thường.
- Duplicate/ambiguous JSON fields theo parser behavior.

Strictness phải phù hợp RFC 7662 và Spring Security version. Nếu cần strict JSON schema, kiểm ở custom response layer phù hợp. Metric AS_PROTOCOL_FAILURE tách khỏi TOKEN_INACTIVE.

## 39. Theo dõi cache age và stale reject

Metrics hữu ích:

```text
oauth_token_cache_entry_age_seconds
oauth_token_cache_remaining_ttl_seconds
oauth_token_cache_stale_rejections_total
oauth_token_cache_expired_reads_total
oauth_token_cache_invalidation_lag_seconds
```

Tuổi entry tính từ validatedAt đáng tin. Khi copy L2 entry lên L1, không reset validatedAt. Một hit age 0,5 giây và một hit age 4,9 giây trong budget 5 giây có risk khác nhau.

Không ghi raw token/cache key vào metric.

## 40. Theo dõi retry và circuit breaker state

Metric/event minh họa:

```text
introspection_retry_attempts_total{reason="timeout|transient_5xx"}
introspection_circuit_state{state="closed|open|half_open"}
introspection_bulkhead_rejections_total
introspection_pool_acquire_timeouts_total
introspection_deadline_exceeded_total
```

Circuit breaker OPEN nghĩa không có xác minh mới. Chỉ dùng cache fresh đã xác minh theo policy; nếu không, fail closed. Không tính mọi invalid tokens là breaker failure, vì attacker có thể bắn random tokens làm breaker OPEN.

Alert theo cả state duration và user impact.

## 41. Observability cũng tiêu tốn tài nguyên và có rủi ro

Ở hàng nghìn RPS:
- Histogram buckets × labels tạo quá nhiều time series.
- 100% tracing tăng CPU/collector traffic.
- Debug log request body introspection có thể ghi token.
- Stacktrace mỗi active:false tạo I/O và noise.
- Tenant ID/subject labels gây cardinality explosion.
- Async logging queue không bounded có thể giữ memory hoặc drop logs khi overload.

Đặt observability budget, benchmark với sampling production-like và ưu tiên signals có actionable value. Không tắt audit bắt buộc hoặc redaction để tiết kiệm CPU.

## 42. Runbook: mọi request opaque token bắt đầu trả 401

1. Xác minh Authorization header và route đúng SecurityFilterChain.
2. Xem outcome split: inactive, missing/malformed, AS caller 401/403, timeout, protocol failure.
3. Kiểm AS HTTP attempts/s và caller registration/issuer group.
4. So deploy/secret rotation/config change events.
5. Xác minh caller credentials qua quy trình hạn quyền, không in secret.
6. Nếu AS trả active:false, xem token/issuer/resource caller behavior.
7. Nếu AS HTTP 401, xử lý RS caller config; không refresh toàn bộ end-user tokens.
8. Nếu cache namespace/context sai, rollback/purge có kiểm soát; không dùng stale global cache.
9. Giữ fail closed; không tạo default principal.
10. Sau fix, chạy synthetic valid/inactive/AS-down tests và canary.

## 43. Runbook: API p99 tăng nhưng AS p99 bình thường

1. Tách L1 hit, L2 hit và AS miss requests.
2. Kiểm pool acquire wait, Redis RTT, L1 lock/contention.
3. Kiểm RS CPU throttling, GC pauses, thread starvation/event-loop lag.
4. Kiểm DB/ACL/tenant membership query latency.
5. Kiểm response serialization/payload size/network egress.
6. Kiểm gateway queue/rate limits.
7. Kiểm tracing/logging overhead và metric cardinality.
8. Đối chiếu same-request spans, không cộng p99 từng tầng.
9. Không tăng cache TTL nếu bottleneck là DB/serialization.
10. Canary từng tối ưu, giữ audience/scope/tenant/owner tests.

## 44. Runbook: AS p99/429/503 tăng

1. Kiểm AS caller QPS/attempts và retries per logical lookup.
2. Kiểm token cache hit/miss/eviction/cold-start.
3. Kiểm số RS replicas mới deploy và global AS concurrency.
4. Kiểm AS token store DB, thread/queue, autoscaling và rate quota.
5. Kiểm connection pool churn/TLS handshake/DNS.
6. Giảm retry amplification; backoff+jitter và bounded attempts.
7. Mở bulkhead/load shed theo documented policy.
8. Nếu failover AS, xác minh issuer/credential/audience/trust domain.
9. Cache fresh chỉ được dùng trong approved bound; expired/missing cache fail closed.
10. Sau recovery, xác nhận attempts/lookup và p99 về baseline.

## 45. Runbook: cache hit tăng đột ngột hoặc revocation chậm

1. So hit rate với AS HTTP attempts; xác định L1 hay L2.
2. Kiểm cache TTL/config/policy version changes.
3. Kiểm age/remaining TTL và exp.
4. Kiểm key namespace: issuer, RS caller, resource projection, tenant context.
5. Kiểm Redis snapshot restore/replication/invalidation lag.
6. Kiểm stale active response race ghi lại sau revoke.
7. Chạy controlled revoke-to-deny synthetic test.
8. Nếu nghi cache poisoning, rollback/purge theo procedure.
9. Không flush toàn bộ cache tùy tiện nếu gây AS stampede; ramp theo concurrency budget.
10. Ghi nhận security incident nếu token revoked/wrong audience được ALLOW.

Cache hit rate đẹp không phải lý do bỏ investigation.

## 46. Runbook: AS caller HTTP 401 sau secret rotation

1. Xác định caller registration/issuer group lỗi.
2. So deployment version và secret version trên từng RS pod.
3. Xác minh AS credential active, permission và endpoint.
4. Kiểm secret mount/reload semantics.
5. Kiểm proxy có strip/modify Basic Authorization header không.
6. Không dump Basic header vào logs/traces.
7. Dùng controlled test call với synthetic token.
8. Nếu rollback secret, theo dual-secret overlap/rotation procedure của AS.
9. Giữ fail closed trong lúc caller auth chưa hoạt động.
10. Thêm alert sau rotation và synthetic check.

Không yêu cầu user refresh token vì lỗi caller credential giữa RS và AS.

## 47. Multi-tenant/issuer monitoring và fairness

Một AS chung có thể phục vụ nhiều issuers/clients/RS registrations. Dashboard cần bounded grouping: issuer_group, resource_server, caller_registration (nếu số lượng bounded), tenant_tier, AS outcome và latency.

Theo dõi noisy neighbor: một caller/tenant tier tăng invalid-token flood hoặc cache miss có làm AS queue và p99 của tenants khác tăng không? Nếu cần drill-down tenant cụ thể, truy vấn restricted logs/audit, không gắn ID vào global metric labels.

Không để một tenant làm AS shared pool bão hòa toàn bộ service nếu có thể áp fairness/budget.

## 48. Theo dõi nhiều Resource Servers và per-caller projection

Cùng token có thể nhận response khác tùy protected-resource caller. Metrics nên tách theo bounded resource_server và caller_registration:
- Orders active ratio/latency.
- Billing active ratio/latency.
- Profile active ratio/latency.
- Per-caller 401/403 configuration failures.
- Cache hit/miss theo projection.
- Wrong audience/scope deny sau introspection.

Nếu Orders cache hit tăng trong khi Billing AS call giảm bất thường, điều tra shared cache key. Projection của một caller không được reuse sang caller khác chỉ để giảm AS QPS.

## 49. Ví dụ alert rule với Prometheus

Giả sử custom counter oauth_introspection_http_responses_total có outcome labels. Một alert minh họa:

```yaml
groups:
  - name: oauth-introspection
    rules:
      - alert: IntrospectionDependencyErrorsHigh
        expr: |
          (
            sum(rate(oauth_introspection_http_responses_total{
              outcome=~"caller_401|caller_403|rate_limited|server_error|timeout|protocol_error"
            }[5m]))
            /
            clamp_min(sum(rate(oauth_introspection_http_responses_total[5m])), 1)
          ) > 0.02
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "OAuth introspection dependency errors are elevated"
          description: "Check AS caller credentials, rate limits, latency and pool saturation."

      - alert: IntrospectionCallerAuthenticationFailed
        expr: |
          sum(rate(oauth_introspection_http_responses_total{
            outcome="caller_401"
          }[2m])) > 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "AS rejected Resource Server introspection credentials"

      - alert: IntrospectionRetryAmplification
        expr: |
          (
            sum(rate(oauth_introspection_retries_total[5m]))
            /
            clamp_min(sum(rate(oauth_introspection_lookups_total[5m])), 1)
          ) > 0.2
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Introspection retry amplification is elevated"
```

Đây là **Prometheus rule example**, không phải copy/paste production threshold. Metric names/labels phải tồn tại, counters phải cùng định nghĩa và scrape interval phù hợp. Alert caller 401 có thể cần minimum sample/rate threshold để tránh một request thử credential sai tạo page noise.

## 50. Alert active:false ratio thay đổi cần điều tra, không page tự động

Một query baseline:

```promql
sum(rate(oauth_introspection_http_responses_total{
  outcome="inactive"
}[5m]))
/
clamp_min(sum(rate(oauth_introspection_http_responses_total[5m])), 1)
```

Inactive ratio tăng có thể do user tokens hết hạn hàng loạt, logout/revocation campaign, issuer/tenant/caller projection thay đổi, client gửi sai audience/token type, bot gửi random tokens hoặc AS policy/replication thay đổi.

Nó không tự chứng minh AS unavailable. Đối chiếu issuer/caller groups, token issuance rate, client deploy, login/refresh metrics và controlled synthetic test.

## 51. Structured log và correlation ID: giữ traceability không giữ credential

Một event nội bộ đã redacted:

```json
{
  "event": "oauth_introspection_failed",
  "timestamp": "2026-12-05T10:15:30.120Z",
  "service": "orders-resource-server",
  "environment": "production",
  "issuer_group": "regional-a",
  "resource_server": "orders",
  "caller_registration": "orders-rs-prod",
  "outcome": "as_timeout",
  "upstream_status": null,
  "attempt": 1,
  "duration_ms": 180,
  "cache_layer": "miss",
  "trace_id": "access-controlled-correlation-id",
  "deployment_version": "2026.12.05.2"
}
```

Không có Authorization header, raw token, token hash, Basic secret, sub/email hoặc toàn bộ AS response. Trace/correlation ID không được dùng làm metric label.

Logs phải cho operator biết service/caller/issuer group, outcome, latency, attempt và version. Nếu cần điều tra token cụ thể, dùng audit flow riêng với access controls.

## 52. Không log exception message tùy tiện

Ví dụ nguy hiểm:

```java
log.error("Introspection failed for token {}", token);
log.error("AS error: {}", exception.getMessage());
```

Exception message có thể chứa URI, body, user input hoặc data do HTTP library đưa vào. Tốt hơn:

```java
log.warn("OAuth introspection failed: outcome={}, caller={}, traceId={}",
    outcome, callerRegistration, traceId);
```

Chỉ log exception class/category và sanitized diagnostic code. Stack traces có thể được giữ trong restricted telemetry theo policy, nhưng cần redaction và retention. Không biến logs thành nơi lưu credential.

## 53. Traces: một span cho introspection HTTP call

```text
HTTP GET /api/orders/{id}             SERVER
  oauth.bearer.resolve                INTERNAL
  oauth.introspection                 INTERNAL
    cache.lookup                      INTERNAL
    HTTP POST /oauth/introspect       CLIENT
  authz.scope                         INTERNAL
  authz.tenant_membership              INTERNAL
  db.orders.select                    CLIENT/DB
```

Gắn attributes bounded như issuer group, resource server, introspection outcome, cache layer, HTTP status code, normalized route. Không gắn raw token, sub, PII, request body hoặc Basic header. Không đặt token trong URL/query để trace tự thu thập.

Trace sampling phải giữ được slow/error traces nhưng vẫn có collector budget. Metrics vẫn là tín hiệu tổng thể; không dựa hoàn toàn vào sampled traces để tính exact AS QPS/availability.

## 54. Incident severity và ownership

| Sự cố | Owner chính | Người phối hợp |
| --- | --- | --- |
| AS 5xx/latency/429 | AS platform/on-call | RS platform, SRE |
| AS caller 401 sau rotation | Identity/credential owner | RS deploy owner |
| RS filter/config regression | RS application team | Security platform |
| Wrong audience/issuer acceptance | Security owner | AS + RS teams |
| Cache stale/revocation delay | RS cache owner + AS revocation owner | SRE |
| Tenant cross-access | Security incident lead | Product/data owners |
| Redis/DB pool saturation | Data/cache platform | RS team |
| Gateway strips Bearer challenge | Edge/gateway team | RS owner |

Wrong-tenant unauthorized success là **security incident candidate**, không xử lý như performance ticket thông thường. Bảo toàn evidence đã redacted và tuân thủ incident process.

## 55. Operational readiness trước production

- Có AS endpoint/caller registration và secret rotation owner.
- Có AS SLO, quota, rate-limit behavior và escalation path.
- Có RS timeouts, pool limits, retries và fail-closed policy.
- Có error taxonomy active:false vs AS errors vs RS authorization denial.
- Có dashboards cho latency, attempts, outcomes, cache freshness và pool.
- Có alerts với routing/severity/owner rõ.
- Có synthetic test token/route quyền tối thiểu.
- Có runbook AS outage, caller credential failure, cache stale và p99 regression.
- Có redaction tests trên logs/traces/APM.
- Có revocation visibility SLO và cách kiểm thực tế.
- Có capacity plan cho cold cache, pod scale, failover.
- Có canary/rollback và config versioning.

Không coi health endpoint xanh là bằng chứng introspection, cache và revoke semantics đang đúng.

## 56. Ma trận 48 tình huống kiểm thử observability

| # | Tình huống | Điều cần chứng minh |
| --- | --- | --- |
| 1 | AS trả active:true | Metric outcome accepted và trace đúng |
| 2 | AS trả active:false | Token inactive riêng, không tăng dependency error |
| 3 | AS HTTP 401 caller credential | Caller failure alert, không log secret |
| 4 | AS HTTP 403 caller policy | Dependency/policy failure tách riêng |
| 5 | AS HTTP 429 | Rate-limited metric và retry budget |
| 6 | AS HTTP 503 | Server error/availability alert |
| 7 | AS connect timeout | Timeout metric và fail closed |
| 8 | AS read timeout | Duration/timeout và no principal |
| 9 | AS malformed JSON | Protocol failure metric |
| 10 | Missing active field | No implicit active:true |
| 11 | Wrong active type | Strictness policy và protocol outcome |
| 12 | Cache L1 hit | Cache metric; không AS attempt |
| 13 | Cache L2 hit | L2 metric; no AS attempt |
| 14 | Cache miss | AS HTTP attempt count đúng |
| 15 | Retry transient failure | Logical lookup khác HTTP attempts |
| 16 | Retry active:false | No retry |
| 17 | Single-flight 100 callers | Logical lookup và actual HTTP call khác nhau |
| 18 | AS p99 tăng | AS span/histogram phản ánh |
| 19 | API p99 tăng, AS p99 ổn | Dashboard tìm DB/Redis/CPU |
| 20 | Pool acquire timeout | Pool pending/timeout metric |
| 21 | Circuit breaker opens | Event/gauge đúng, no fallback principal |
| 22 | Bulkhead rejects | Bounded reject metric |
| 23 | Cache hit ratio spike | AS attempts and cache age corroborate |
| 24 | Cache entry near expiry | Remaining TTL/age đúng |
| 25 | Cached token passes exp | Must be rejected/stale metric |
| 26 | Revoke event published | Event timestamp/correlation recorded |
| 27 | Revoke event delayed | Visibility lag alert |
| 28 | Inflight active response after revoke | No stale cache resurrection |
| 29 | Clock skew | Offset metric/alert |
| 30 | Caller secret rotated | Change event and per-pod version |
| 31 | One pod has old secret | Caller 401 localized to pod/version |
| 32 | AS endpoint migrated | Endpoint/config version event |
| 33 | Wrong audience token | RS authz denial metric, not AS outage |
| 34 | Insufficient scope | 403 classification and no side effect |
| 35 | Tenant mismatch | Security denial, no tenant ID metric label |
| 36 | Owner ACL deny | Domain authz signal, not token inactive |
| 37 | Orders/Billing same token projection | Caller-scoped cache metrics/results |
| 38 | Multi-tenant noisy neighbor | Bounded tier fairness visibility |
| 39 | Liveness probe while AS down | RS not restarted in loop |
| 40 | Readiness policy with AS outage | Documented rollout behavior |
| 41 | Synthetic valid token | Correct caller, scope, audience, latency |
| 42 | Synthetic inactive token | Denied with expected challenge |
| 43 | Synthetic AS outage | Fail-closed contract |
| 44 | Trace sampled out | Metrics still count exact attempts |
| 45 | Trace/log redaction | No raw bearer/Basic secret/PII |
| 46 | Metric label cardinality attack | Untrusted values not labels |
| 47 | Actuator endpoint public | Security/network exposure test fails |
| 48 | Unauthorized success canary | Critical alert reaches correct owner |

Ma trận gồm unit tests cho classifier, integration tests với HTTP AS stub, observability contract tests, synthetic probes và controlled fault injection. Không chỉ mock Timer rồi khẳng định production metrics hoạt động.

## 57. Checklist dashboard và alert review

### Dashboard
- [ ] Received/completed/useful API RPS tách biệt.
- [ ] Logical introspection lookups và outbound attempts tách biệt.
- [ ] Active/inactive/AS errors/RS authorization denies tách biệt.
- [ ] AS HTTP latency và full introspector duration tách biệt.
- [ ] API p95/p99 hiển thị theo normalized route.
- [ ] Cache L1/L2 hit/miss/age/remaining TTL.
- [ ] Pool active/pending/timeouts và retry amplification.
- [ ] Revocation visibility lag và invalidation consumer lag.
- [ ] Deployments, secret rotation, AS endpoint/policy changes có annotations.
- [ ] Labels bounded, không chứa token/PII/resource IDs.

### Alerts
- [ ] Dependency error ratio có minimum traffic và duration.
- [ ] AS caller 401 có owner/escalation riêng.
- [ ] AS 429/5xx/timeout cảnh báo theo user impact.
- [ ] Retry amplification có alert.
- [ ] AS p99/pool wait/cache stale có alert.
- [ ] Revocation visibility breach có security severity.
- [ ] Unauthorized success canary có critical route.
- [ ] Active:false ratio spike là investigation signal, không tự page như outage.
- [ ] Alert có runbook và dashboard link.
- [ ] Test notification/route trước production.

### Privacy/security
- [ ] Raw Bearer token không ở logs, traces, metrics.
- [ ] Basic introspection secret không ở logs/traces.
- [ ] AS response PII được minimize/redact.
- [ ] Actuator endpoints được bảo vệ.
- [ ] Audit/log access có RBAC và retention.
- [ ] Correlation IDs validated, không phải credential.
- [ ] Metric label cardinality bounded.

## 58. Câu hỏi tự kiểm tra

**1. Vì sao active:false không phải AS outage?**  
Vì HTTP 200 active:false là introspection response hợp lệ cho token không usable đối với caller.

**2. Vì sao cần tách logical lookup và HTTP attempts?**  
Một lookup có thể cache hit, single-flight hoặc nhiều retry; HTTP attempts mới là tải thật tới AS.

**3. Timer quanh OpaqueTokenIntrospector đo gì?**  
Toàn bộ delegate/wrapper trong phạm vi đặt timer, có thể gồm cache và HTTP call.

**4. Làm sao đo AS HTTP latency riêng?**  
Instrument HTTP client bên trong delegate, tách khỏi outer introspector timer.

**5. Metric labels có nên chứa sub hoặc raw token hash?**  
Không; cardinality/privacy risk. Dùng bounded labels và restricted audit nếu cần drill-down.

**6. Vì sao API p99 không bằng tổng p99 các tầng?**  
Percentile của tổng phụ thuộc phân phối và tương quan; đo end-to-end.

**7. AS caller HTTP 401 sau rotation nói điều gì?**  
Có thể RS-to-AS credential/config failure, chưa chứng minh user token invalid.

**8. Health probe có nên introspect token mỗi giây?**  
Không; dễ tạo AS load và restart storm. Dùng dependency telemetry/synthetic cadence riêng.

**9. Cache hit ratio tăng có luôn tốt không?**  
Không; có thể do token reuse, TTL thay đổi hoặc cache key sai/cross-caller projection.

**10. Revocation visibility lag đo từ đâu đến đâu?**  
Từ authoritative revoke timestamp/event tới RS denial theo policy; cần đồng bộ clock và xác định scope pods.

**11. OpenTelemetry HTTP client duration dùng đơn vị nào?**  
Giây theo semantic convention.

**12. Vì sao trace sampling không thay metrics?**  
Sampled traces không đếm đầy đủ requests/attempts; metrics là aggregate signal.

**13. Có nên alert ngay khi một token inactive?**  
Thông thường không; inactive là outcome bình thường. Alert theo pattern/baseline/attack indicators.

**14. AS 429 cần theo dõi thêm gì?**  
Caller QPS, attempts/lookup, cache misses, retry amplification và tenant fairness.

**15. Khi AS down, liveness probe fail có nên restart pod?**  
Không nên restart loop chỉ vì dependency unavailable; tách liveness khỏi dependency health.

**16. Vì sao cần log secret rotation event?**  
Để liên hệ thời điểm AS caller 401 với pod/secret version/config rollout.

**17. Có nên log toàn bộ introspection response để debug?**  
Không; response có thể chứa PII/scope/audience/subject nhạy cảm.

**18. Làm sao chứng minh unauthorized success detector hoạt động?**  
Tạo canary/negative tests dự kiến deny nhưng nếu ALLOW phải phát alert đến đúng owner.

**19. Khi p99 API tăng mà AS p99 ổn, kiểm gì?**  
Redis/cache, pool wait, JVM/GC, DB/ACL, gateway, payload và observability overhead.

**20. Nguyên tắc cốt lõi của theo dõi introspection?**  
Phân biệt token outcome với dependency health, đo đúng ranh giới và giữ privacy; không để AS outage/cache stale trở thành authenticated success.

## 59. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): introspection request/response, active state, caller authorization, cache and privacy.
- [RFC 7662 `2.1 — Introspection Request](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.1): POST form-urlencoded request.
- [RFC 7662 `2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): active, caller-specific metadata.
- [RFC 7662 `4 — Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): cache freshness, exp and revocation.
- [RFC 7662 `5 — Privacy Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-5): protect introspection metadata.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer challenges and error semantics.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): OpaqueTokenIntrospector and authentication behavior.
- [Spring Security — Servlet Resource Server Architecture](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): Bearer filter/provider flow.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer metrics and HTTP observations.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoint exposure and access.
- [OpenTelemetry — HTTP Metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/): HTTP server/client duration metric conventions.
- [OpenTelemetry — HTTP Spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/): server/client spans and attributes.
- [Prometheus — Recording Rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): aggregation and rule definitions.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert conditions, labels and annotations.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): percentile queries and bucket design.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive data redaction and log access.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and deny by default.
- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): golden signals and actionable monitoring.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): error budget and burn-rate alerting.

> **Ghi nhớ:** Theo dõi introspection phải phân biệt **token inactive** với **AS unavailable**, **authentication** với **authorization**, **logical lookup** với **HTTP attempts**, và **introspector duration** với **AS HTTP duration**. Dùng metrics để thấy xu hướng/SLI, logs đã redacted để điều tra sự kiện, traces để tìm bottleneck và events để nối deploy/rotation/revoke. Theo dõi cache age, exp và revoke-to-deny; cảnh báo AS 401/429/5xx, retry amplification, pool saturation và unauthorized success. **Không log bearer token/Basic secret/PII, không để health probes khuếch đại AS outage, và không dùng stale cache hoặc default principal để giữ availability.** Một hệ thống được quan sát tốt phải giúp operator chẩn đoán nhanh mà vẫn giữ nguyên fail-closed, audience/scope/tenant/ACL và privacy.



