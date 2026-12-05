# Thêm observability cho hệ thống OAuth 2.0 opaque access token

**Thêm observability** là xây dựng khả năng nhìn thấy và giải thích hành vi của hệ thống xác thực: request được xác minh theo trust path nào, RS gọi Authorization Server (AS) bao nhiêu lần, cache giúp được bao nhiêu, introspection mất bao lâu, token bị từ chối vì lý do gì, revocation lan tới các RS nhanh ra sao và dependency failure ảnh hưởng người dùng thế nào. Với opaque access token, observability cần phản ánh cả luồng introspection lẫn các bước authorization sau đó.

Bài thực hành này xây dựng một bộ observability cho một Resource Server Spring Boot sử dụng opaque-token introspection. Ta instrument **logical token checks**, **remote introspection attempts**, **cache operations**, **authorization decisions**, **revocation propagation**, logs và distributed traces. Sau đó dựng dashboard, alert, SLO, synthetic probes và test pipeline.

Điểm quan trọng nhất là observability không được trở thành đường rò rỉ credential. Raw access token, refresh token, ID token, Authorization header, introspection form body và token fingerprint không được đưa vào log, trace, metric label hay baggage. Hệ thống phải đủ dữ liệu để điều tra mà không lưu bearer credential.

Bài này thuộc chương **Dự án thực hành**, đề mục **Thêm observability**, của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Module giúp hiểu cơ chế opaque access token trong OAuth 2.0, phân biệt với JWT và cách RS xác minh qua introspection; đồng thời quản lý scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi.

> **Kết quả mong đợi:** Sau khi hoàn thành project, đội vận hành có thể trả lời: authentication chậm ở cache, network hay AS; request bị deny do inactive token, insufficient scope, wrong audience hay domain ACL; cache có làm revoke chậm không; AS/cache outage có tạo unknown state không; và toàn bộ telemetry có sạch credential không.

**Phạm vi:** Một API Orders dùng Spring Boot/Spring Security Resource Server opaque token, một AS introspection endpoint, cache local hoặc distributed, Micrometer metrics và OpenTelemetry tracing. Các tên metric, code và cấu hình là ví dụ để triển khai theo phiên bản cụ thể; bài không giả định đã có hệ thống production hoặc benchmark chạy sẵn. SPECIAL_NOTE xác nhận bài trước đã qua YAML/Markdown readback và yêu cầu chỉ tiếp tục bài kế tiếp này.

## 1. Kịch bản dự án

Giả sử tổ chức có hệ thống:

- AS phát opaque access tokens cho web/BFF clients.
- Orders API là RS, xác minh token qua RFC 7662 introspection.
- Orders API có positive introspection cache với TTL ngắn.
- Một số API gọi downstream Billing service.
- AS hỗ trợ revoke access token và refresh-token family.
- Hệ thống chạy nhiều RS pods ở hai availability zones.
- Platform team dùng Prometheus-compatible metrics, Grafana, OpenTelemetry Collector và log aggregation.

Hiện tại API trả 401/503 nhưng đội vận hành không biết lỗi ở đâu. Không phân biệt được inactive token với AS timeout. Cache hit ratio không có, revoke event consumer lag không đo, HTTP client retry không rõ số lần, trace có thể chứa Authorization header và dashboard chỉ có request latency chung.

### Vấn đề cần giải quyết

1. Xác định một protected request đi qua cache hay remote introspection.
2. Tách một logical token check khỏi nhiều remote attempts do retry.
3. Phân biệt token inactive với trạng thái unknown do dependency.
4. Đo cache hit/miss/expired/error và hiệu quả TTL.
5. Đo AS latency, status class, retry, connection-pool pressure và circuit state.
6. Đo authorization deny theo bounded reason.
7. Đo revocation event propagation và end-to-end revoke-to-deny.
8. Trace request qua gateway, RS, AS và downstream mà không mang credential.
9. Tạo alert có hành động cụ thể.
10. Chứng minh telemetry không chứa raw tokens hoặc dữ liệu cá nhân không cần thiết.

## 2. Kiến trúc mục tiêu

```mermaid
flowchart LR
    C["Client / BFF"] --> GW["API Gateway"]
    GW --> RS["Orders Resource Server"]
    RS --> CACHE["L1 / L2 Introspection Cache"]
    CACHE -->|miss| AS["Authorization Server"]
    AS -->|RFC 7662 response| CACHE
    CACHE --> RS
    RS --> AUTHZ["Scope + tenant + object ACL"]
    AUTHZ --> DB["Orders DB"]
    RS --> BILL["Billing API"]
    AS --> EVT["Revocation Event"]
    EVT --> CACHE
    RS --> MET["Micrometer / Metrics"]
    RS --> TRACE["OpenTelemetry Traces"]
    RS --> LOG["Structured Logs"]
    AS --> ASMET["AS Metrics / Audit"]
    MET --> PROM["Prometheus"]
    TRACE --> OTEL["OTel Collector"]
    LOG --> COL["Log Collector"]
    PROM --> DASH["Grafana / Alerting"]
    OTEL --> DASH
    COL --> DASH
```

### Trust boundaries

- Client chỉ gửi Bearer token tới resource được cấp.
- Gateway không được log Authorization/Cookie hoặc tự tạo identity headers chưa xác thực.
- RS chọn introspection endpoint từ trusted configuration.
- RS xác thực caller với AS theo profile đã cấp.
- Cache key phân biệt AS/RS/resource context.
- AS là nguồn quyết định active state; cache chỉ giữ verdict trong freshness window.
- Domain authorization vẫn chạy sau authentication.
- Metrics/logs/traces không chứa raw credential.

## 3. Phân biệt các tín hiệu observability

Ba tín hiệu bổ trợ nhau:

| Signal | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Metrics | Hệ thống có khỏe không, xu hướng ra sao? | AS p95, cache hit ratio, unknown rate |
| Logs | Sự kiện cụ thể nào đã xảy ra? | Request bị deny vì wrong audience |
| Traces | Request đi qua những component nào và mất thời gian ở đâu? | Cache miss → AS introspection → ACL |
| Audit events | Ai/thành phần nào thực hiện hành động bảo mật? | Token family bị revoke, policy thay đổi |

Không dùng logs thay metrics cho mọi thứ; không dùng metric label để lưu từng token; không dùng trace span để lưu request/response body. Audit events cần integrity, retention và access controls riêng.

## 4. Nguyên tắc thiết kế telemetry an toàn

1. **Allowlist:** Chỉ emit fields có tên, type, cardinality và purpose rõ.
2. **No credential capture:** Không raw token, Authorization header, Cookie, client secret hoặc introspection body.
3. **Bounded labels:** Chỉ enum/profile/route templates đã được kiểm soát.
4. **Separate outcomes:** active, inactive, unknown, caller error và protocol error không gộp.
5. **Separate layers:** logical checks, cache operations và remote attempts là metric families khác nhau.
6. **No identity labels:** Không sub, email, phone, raw tenant ID, request ID hay token fingerprint làm metric labels.
7. **Server-side trust labels:** JWT legacy/opaque profile lấy từ cấu hình, không suy từ token shape.
8. **Monotonic timing:** Đo duration bằng monotonic clock/Timer.
9. **Trace propagation:** Propagate trace context, không propagate bearer token qua baggage.
10. **Redact at source:** Sanitize trước khi telemetry rời process.

## 5. Danh mục identifier được phép dùng

| Identifier | Dùng ở đâu | Điều kiện |
|---|---|---|
| request_id | Logs, response diagnostics | Random, bounded, không mang user input |
| trace_id/span_id | Traces, log correlation | Theo tracing SDK; không dùng metric label |
| rs_profile | Metrics/logs/traces | Bounded server config, ví dụ orders-api |
| as_profile | Metrics/logs/traces | Logical ID, không URL/secret |
| route_template | Metrics/traces/logs | Ví dụ GET /api/orders/{id} |
| auth_type | Metrics/logs | Enum opaque/jwt_legacy/mTLS |
| auth_outcome | Metrics/logs | Bounded enum |
| cache_tier/result | Metrics/logs | L1/L2; hit/miss/expired/error |
| event_id | Audit/revocation logs | Random/unique, retention policy |
| token_reference | Restricted audit only | AS-issued non-bearer reference; không phải raw token |
| tenant_id | Restricted business audit | Không dùng metric label; pseudonymize nếu cần |

Không tạo correlation ID từ token prefix/suffix hoặc plain hash. Nếu cần liên kết event revoke với cache entry, ưu tiên AS internal token reference hoặc keyed fingerprint trong restricted control channel, không emit fingerprint ra metric labels/traces.

## 6. Định nghĩa outcome taxonomy

Để dashboard có ý nghĩa, chuẩn hóa outcome:

| Outcome | Ý nghĩa | Authentication |
|---|---|---|
| active | AS trả active true và metadata hợp lệ | Có thể tiếp tục authorization |
| inactive | AS trả active false hợp lệ hoặc token expired/revoked theo contract | Reject credential |
| missing_credential | Không có Bearer credential | Reject/challenge |
| malformed_credential | Bearer syntax không hợp lệ | Reject |
| wrong_issuer | Issuer/profile không được tin cậy | Deny |
| wrong_audience | Token không dành cho RS | Deny |
| insufficient_scope | Token active nhưng thiếu quyền action | 403 theo contract |
| tenant_denied | Tenant membership/context không đạt | Deny |
| object_acl_denied | Domain/object permission không đạt | Deny |
| unknown_timeout | AS/cache miss không trả kết quả trong deadline | No principal |
| as_caller_error | AS từ chối credential của RS hoặc RS config sai | No principal; alert operator |
| as_throttled | AS rate limit | No principal on cache miss |
| as_unavailable | AS 5xx/network unavailable | No principal on cache miss |
| cache_error | Cache backend lỗi | Bounded direct AS fallback hoặc unknown |
| protocol_error | Introspection response malformed/contract mismatch | No principal |

Không đếm inactive như availability failure của AS. Token không hợp lệ là kết quả nghiệp vụ bảo mật; timeout là dependency failure.


## 7. Metric taxonomy: đo từng lớp riêng

Không tạo một metric duy nhất tên auth_success để đại diện mọi thứ. Chia thành các lớp:

| Layer | Metric family | Ý nghĩa |
|---|---|---|
| Request | API requests/latency | User-facing service health |
| Logical authentication | Token checks/outcomes/duration | Mỗi lần RS cần một verdict |
| Cache | Lookup result/latency/entries/evictions | Cache effectiveness and health |
| Remote introspection | Attempts/status/latency/retries | AS dependency load and health |
| Authorization | Scope/tenant/object decisions | Policy behavior |
| Revocation | Event received/applied/lag | Invalidation propagation |
| Resilience | Circuit/bulkhead/pool/timeouts | Failure containment |
| Telemetry pipeline | Export failures/dropped spans/log events | Observability itself healthy? |

### Logical check và remote attempt khác nhau

Một protected request có thể hit cache và không gọi AS. Một cache miss có thể retry hai lần. Vì vậy:

- Logical token check: một lần RS cần xác minh token.
- Cache lookup: lần đọc L1/L2.
- Remote attempt: một HTTP request thực sự tới AS.
- Final outcome: kết quả cuối cùng của logical check.

Nếu gộp ba lớp, đội vận hành sẽ hiểu sai AS QPS hoặc token failure rate.

## 8. Metric naming và cardinality

Ví dụ tên metric theo convention của ứng dụng:

| Metric | Type | Đo |
|---|---|---|
| oauth_token_checks_total | Counter | Logical token checks |
| oauth_token_check_duration_seconds | Timer/Histogram | Thời gian logical check |
| oauth_introspection_attempts_total | Counter | Remote HTTP attempts |
| oauth_introspection_duration_seconds | Timer/Histogram | AS round-trip |
| oauth_introspection_responses_total | Counter | AS response categories |
| oauth_cache_lookups_total | Counter | Cache reads theo tier/result |
| oauth_cache_operation_duration_seconds | Timer | Cache operation latency |
| oauth_cache_entries | Gauge | Entry count nếu backend cung cấp |
| oauth_cache_evictions_total | Counter | Evictions |
| oauth_revocation_events_total | Counter | Event received/applied/rejected |
| oauth_revocation_event_lag_seconds | Gauge/Timer | Event delivery/apply lag |
| oauth_authz_decisions_total | Counter | Authorization decisions |
| oauth_authz_duration_seconds | Timer | Authorization processing |
| oauth_circuit_state | Gauge | Circuit state theo AS profile |
| oauth_inflight_introspection | Gauge | Concurrent remote attempts |

### Allowed labels

- rs_profile: orders-api, billing-api.
- as_profile: primary-as, partner-as.
- auth_type: opaque, jwt_legacy, mtls.
- outcome: active, inactive, unknown_timeout, as_unavailable, protocol_error.
- cache_tier: l1, l2.
- cache_result: hit, miss, expired, error.
- http_status_class: 2xx, 4xx, 5xx, none.
- route: bounded route template.
- error_type: bounded enum defined by application.

### Forbidden labels

- Raw access/refresh/ID token.
- HMAC token fingerprint.
- Subject, email, phone, username.
- Raw tenant ID when cardinality is unbounded.
- Request ID, trace ID, session ID.
- Full URL/query or exception message.
- Arbitrary AS response values or unknown client-supplied strings.

Cardinality grows as combinations of label values multiply. Một label token-per-request có thể tạo hàng triệu time series, tăng chi phí và làm backend metrics không ổn định. Dùng bounded enum; identity-level investigations thuộc audit store có access controls riêng.

## 9. Logical token checks

Đây là metric trả lời: “Mỗi lần RS cần xác minh một token thì kết quả cuối là gì?”

```text
oauth_token_checks_total{
  rs_profile="orders-api",
  auth_type="opaque",
  outcome="active"
}

oauth_token_checks_total{
  rs_profile="orders-api",
  auth_type="opaque",
  outcome="inactive"
}

oauth_token_checks_total{
  rs_profile="orders-api",
  auth_type="opaque",
  outcome="unknown_timeout"
}
```

### Diễn giải

- active: introspection metadata được xác minh và token hợp lệ cho bước authentication.
- inactive: AS trả inactive hợp lệ hoặc token hết hạn/revoked theo contract.
- unknown_timeout: không có verdict vì deadline hết.
- as_caller_error: lỗi credential/config của RS gọi AS.
- protocol_error: response không đáp ứng schema/security contract.

Không gộp wrong audience hoặc insufficient scope vào inactive nếu token vẫn active nhưng không được dùng cho resource/action đó. Ghi chúng ở resource-policy/authorization metrics.

## 10. Remote introspection attempts

Instrument tại HTTP client/delegate gọi AS, không chỉ ở wrapper ngoài cache. Nếu instrument ở outer logical layer, cache hit cũng bị tính nhầm là remote attempt.

```text
oauth_introspection_attempts_total{
  rs_profile="orders-api",
  as_profile="primary-as",
  http_status_class="2xx",
  outcome="response"
}

oauth_introspection_attempts_total{
  rs_profile="orders-api",
  as_profile="primary-as",
  http_status_class="none",
  outcome="connect_timeout"
}
```

### Những gì cần đo

- Attempts/s và attempts/logical check.
- HTTP status class.
- Connect/TLS/read/overall timeout stage.
- Retry number/budget exhausted.
- Connection pool acquire latency/pending.
- In-flight calls.
- AS response latency p50/p95/p99.
- Circuit open/half-open/closed.
- 429 rate và 5xx rate.

Không đưa response body hoặc form field token vào metric. Nếu HTTP client instrumentation tự capture headers/body, tắt hoặc sanitize trước khi export.

## 11. Cache metrics

Đo riêng L1/L2:

- Lookups: hit, miss, expired, error.
- Read/write latency.
- Entry count/estimated bytes.
- Evictions and rejected writes.
- Invalidation received/applied.
- Event consumer lag.
- Singleflight leaders/followers/wait duration.
- Cold-start cache miss rate.
- Cache schema/deserialization failures.

### Hit ratio

\[
H = \frac{cache\_hits}{cache\_hits + cache\_misses}
\]

Tính theo từng tier và theo cửa sổ thời gian. Không gộp L1 hit với L2 hit nếu muốn biết L2 đang giúp được bao nhiêu.

Ví dụ:
- L1 hit: không cần L2/AS.
- L1 miss + L2 hit: không cần AS nhưng có cache network hop.
- L1 miss + L2 miss: remote introspection.
- Cache error: một outcome riêng, không tính như ordinary miss nếu nó thay đổi fallback path.

Hit ratio cao không tự chứng minh thiết kế tốt. Phải xem TTL, revoke lag, AS attempts và unauthorized-access tests cùng lúc.

## 12. Authorization decision metrics

Authentication và authorization là hai giai đoạn khác nhau.

| Decision | Metric outcome |
|---|---|
| Token active, scope đủ, ACL allow | allow |
| Token active, thiếu scope | insufficient_scope |
| Audience/resource không đúng | wrong_audience |
| Tenant membership không đạt | tenant_denied |
| Object owner/ACL deny | object_acl_denied |
| Principal thiếu actor/client policy | actor_policy_denied |

Đừng log object IDs hoặc user IDs làm metric labels. Nếu cần audit object-level decisions, dùng restricted audit event với resource reference/pseudonym và retention đã duyệt.

### Không đo permission bằng tên role tự do

Nếu AS có custom scopes/roles, map vào bounded categories theo application policy. Unknown scope không tự tạo label mới; đếm unknown_scope hoặc unmapped_authority bounded và alert nếu tăng bất thường.

## 13. Revocation observability

Có ít nhất hai tín hiệu:

1. **Event propagation lag:** từ lúc RS nhận event tới lúc cache tier áp dụng invalidation.
2. **End-to-end revoke-to-deny:** từ revoke effective time tại AS tới lúc mọi RS được thử nghiệm từ chối token.

Không đánh đồng consumer ack với token enforcement. Một event có thể đã được consume nhưng L1 cache vẫn stale.

### Synthetic revocation probe

- AS cấp một synthetic token cho probe client/resource.
- Probe xác minh token active tại các RS.
- AS revoke token.
- Probe ghi thời điểm revoke effective từ AS audit/control plane.
- Mỗi RS/region tiếp tục kiểm token theo chu kỳ đã định.
- Ghi nhận thời điểm RS deny.
- Tính max lag, alert nếu vượt SLO.
- Probe chỉ dùng synthetic credential, không dùng token người dùng.

Không log token probe; correlation dùng probe run ID và AS audit reference không phải bearer credential.

## 14. Logging schema cho auth events

Structured log nên ghi một event đã định nghĩa, ví dụ:

```json
{
  "event": "oauth_token_check",
  "timestamp": "2026-12-05T05:00:00Z",
  "request_id": "req-4d72c1",
  "trace_id": "2a1f...",
  "rs_profile": "orders-api",
  "as_profile": "primary-as",
  "auth_type": "opaque",
  "cache_result": "l1_hit",
  "outcome": "active",
  "duration_ms": 2
}
```

### Không ghi

- Authorization header hoặc raw token.
- Raw introspection request/response.
- Subject/email/phone.
- Raw tenant ID nếu không cần audit.
- Token fingerprint.
- Exception message tùy ý.
- Query/body hoặc full request object.

Event name, route, profile và outcome phải bounded. request_id/trace_id chỉ dùng để nối telemetry, không dùng metric label.

## 15. Logs theo mức độ: INFO, WARN và ERROR

| Level | Ví dụ | Tránh |
|---|---|---|
| INFO | Auth decision summary, cache result, bounded outcome | Mỗi request log quá nhiều ở high volume nếu không cần |
| WARN | AS latency vượt budget, circuit transition, event lag | Log raw response/header/body |
| ERROR | AS caller credential failure, schema mismatch, cache TLS error | Dump full exception chứa request |
| DEBUG | Local test diagnostics với synthetic tokens | Bật wiretap/raw body ở production |

Không log một stack trace cho mỗi invalid token; attacker có thể tạo log flood. Dùng counters, rate-limited logs và sampled diagnostic events. Security-relevant events như RS credential invalid hoặc revocation event signature failure cần alert/audit phù hợp.

## 16. Trace model: một request, nhiều span

Một trace protected request có thể có spans:

```text
HTTP GET /api/orders/{id}
  ├─ bearer_authentication
  │    ├─ introspection_cache_lookup (L1)
  │    ├─ introspection_cache_lookup (L2)
  │    └─ as_token_introspection (only on miss)
  ├─ authorization_scope_check
  ├─ tenant_membership_check
  ├─ order_object_acl
  └─ downstream_billing_call (if needed)
```

### Span attributes an toàn

- rs.profile, as.profile.
- auth.type, auth.outcome.
- cache.tier, cache.result.
- http.request.method, http.response.status_code.
- server.route (template).
- error.type (bounded enum).
- duration and retry count (bounded numeric).

### Không gắn vào span

- Authorization header.
- Raw token/form body.
- Full query string.
- Subject/email/tenant PII.
- Token fingerprint.
- Raw AS response.
- Arbitrary exception message có thể chứa credentials.

Một span có thể được export tới vendor hoặc retained lâu. Treat trace attributes như log fields nhạy cảm.

## 17. Context propagation: trace ID có, token không

W3C Trace Context dùng traceparent/tracestate để nối spans. OpenTelemetry baggage có thể propagate arbitrary key/value giữa services; vì vậy không đưa token hoặc PII vào baggage.

- Propagate trace context qua gateway/RS/downstream theo policy.
- Không copy Authorization header vào baggage.
- Không đặt token vào MDC.
- Không gắn token vào span name.
- Không đưa subject/email/raw tenant vào baggage.
- Nếu cần principal context downstream, dùng authenticated service identity hoặc contract đã bảo vệ; không biến trace context thành authorization context.
- Kiểm sampling/exporter không capture headers/body.


## 18. Dependencies cho Spring Boot

Một project Spring Boot có thể dùng các thành phần sau (chọn version theo Spring Boot BOM của ứng dụng):

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("io.micrometer:micrometer-registry-prometheus")
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    implementation("io.opentelemetry:opentelemetry-exporter-otlp")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.micrometer:micrometer-test")
}
```

Đây là dependency example; Spring Boot BOM/version có thể đã quản lý một số artifact. Không thêm version tùy tiện hoặc trộn OTel SDK/bridge/exporter không tương thích. Kiểm dependency tree và hướng dẫn của Spring Boot version cụ thể.

## 19. Cấu hình Actuator và metrics endpoint

Một cấu hình ví dụ:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  metrics:
    tags:
      application: orders-api
  observations:
    key-values:
      application: orders-api
```

Lưu ý:

- Chỉ expose Prometheus endpoint trong network/control plane được bảo vệ.
- Không expose env/config/beans/loggers hoặc diagnostic endpoints công khai.
- Static tags phải bounded; không thêm token, user, tenant hay request ID.
- Không bật percentiles cho mọi dimension nếu chi phí time series quá lớn.
- Health endpoint không được gọi introspection cho từng probe; liveness/readiness phải tránh tạo AS load storm.
- Readiness có thể kiểm dependency policy riêng, nhưng không biến AS outage thành restart loop của mọi RS pod.
- Metrics endpoint cần authentication/network policy phù hợp.

## 20. Instrument logical token checks bằng Micrometer

Instrument outer authentication/introspector boundary để đo kết quả cuối cùng sau cache/delegate. Ví dụ dưới đây là pseudocode Java; cần map exception classes theo adapter và Spring Security version thực tế.

```java
final class ObservedOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final MeterRegistry registry;
    private final String rsProfile;

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "unknown_error";

        try {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);
            outcome = "active";
            return principal;
        } catch (InvalidBearerTokenException ex) {
            outcome = "inactive";
            throw ex;
        } catch (IntrospectionDependencyException ex) {
            outcome = safeOutcome(ex);
            throw ex;
        } finally {
            Counter.builder("oauth.token.checks")
                .tag("rs_profile", rsProfile)
                .tag("auth_type", "opaque")
                .tag("outcome", outcome)
                .register(registry)
                .increment();

            sample.stop(Timer.builder("oauth.token.check.duration")
                .tag("rs_profile", rsProfile)
                .tag("auth_type", "opaque")
                .tag("outcome", outcome)
                .register(registry));
        }
    }
}
```

### Điểm cần điều chỉnh

- Tên exception ví dụ có thể khác; phân biệt invalid token với dependency failure bằng typed adapter errors.
- safeOutcome chỉ trả enum allowlist: timeout, as_unavailable, as_caller_error, protocol_error.
- Không gọi ex.getMessage() để tạo tag.
- Không log token argument.
- Đo logical check ở lớp ngoài cache; cache hit vẫn được tính một logical check.
- Nếu application hỗ trợ nhiều AS/RS profile, lấy profile từ server-side config.
- Counter/Timer registration nên dùng helper hoặc pre-register để tránh lookup/allocation không cần thiết trong hot path.

## 21. Instrument remote introspection attempts riêng

Đặt instrumentation quanh HTTP call thực sự tới AS, bên trong cache layer/delegate. Chỉ lớp này mới biết một remote attempt có xảy ra.

```java
Timer.Sample sample = Timer.start(registry);
String outcome = "response";
String statusClass = "none";

try {
    Response response = httpClient.post(introspectionRequest);
    statusClass = classifyStatus(response.statusCode());
    outcome = classifySafeResponse(response);
    return response;
} catch (ConnectTimeoutException ex) {
    outcome = "connect_timeout";
    throw ex;
} catch (ReadTimeoutException ex) {
    outcome = "read_timeout";
    throw ex;
} finally {
    Counter.builder("oauth.introspection.attempts")
        .tag("as_profile", "primary-as")
        .tag("rs_profile", "orders-api")
        .tag("http_status_class", statusClass)
        .tag("outcome", outcome)
        .register(registry)
        .increment();

    sample.stop(Timer.builder("oauth.introspection.duration")
        .tag("as_profile", "primary-as")
        .tag("rs_profile", "orders-api")
        .tag("outcome", outcome)
        .register(registry));
}
```

Pseudocode chỉ mô tả instrumentation boundary. Trong implementation thực, response status/body parsing và transport exception classification phải được tách rõ; mọi outcome đều bounded. Không log request object, form body, Authorization header hay raw response.

## 22. Instrument cache operations

Mỗi tier nên ghi lookup result và latency. Không cần tag bằng cache key.

```java
Timer.Sample sample = Timer.start(registry);
String result = "error";

try {
    CachedMetadata value = cache.get(key);
    result = value == null ? "miss" : "hit";
    return value;
} catch (CacheBackendException ex) {
    result = "error";
    throw ex;
} finally {
    Counter.builder("oauth.cache.lookups")
        .tag("rs_profile", "orders-api")
        .tag("cache_tier", "l1")
        .tag("result", result)
        .register(registry)
        .increment();

    sample.stop(Timer.builder("oauth.cache.lookup.duration")
        .tag("cache_tier", "l1")
        .tag("result", result)
        .register(registry));
}
```

Với L2, dùng cache_tier=l2. Expired entry có thể được đếm riêng trước khi evict. Cache write success/failure nên là metric khác, không trộn vào lookup result.

## 23. Instrument authorization decisions

Đo policy outcomes ở authorization boundary sau khi authentication thành công:

```java
void recordAuthorizationDecision(String outcome) {
    Counter.builder("oauth.authorization.decisions")
        .tag("rs_profile", "orders-api")
        .tag("outcome", safeAuthorizationOutcome(outcome))
        .register(registry)
        .increment();
}
```

safeAuthorizationOutcome chỉ map tới allow, insufficient_scope, wrong_audience, tenant_denied, object_acl_denied hoặc actor_policy_denied. Không đưa order ID, subject ID, tenant ID hoặc arbitrary permission string vào tag.

Không instrument mỗi repository row access thành một metric dimension. Chọn business boundary có ý nghĩa, tránh tạo quá nhiều events/series.

## 24. OpenTelemetry spans và context

Dùng OTel SDK/agent/bridge theo một cấu hình thống nhất. Có thể tạo custom spans cho cache và authorization khi auto-instrumentation không cung cấp đủ detail.

Ví dụ span attributes:

```text
rs.profile = "orders-api"
as.profile = "primary-as"
auth.type = "opaque"
auth.outcome = "active"
cache.tier = "l1"
cache.result = "hit"
server.route = "GET /api/orders/{id}"
```

### Span design

- Root span: inbound HTTP server request.
- Authentication span: logical token check.
- Cache span: L1/L2 lookup.
- AS span: outbound HTTP request chỉ khi miss.
- Authorization spans: scope, tenant và object ACL.
- Downstream span: Billing call nếu có.

### Error recording

- Ghi status/error.type bounded.
- Không ghi raw exception message nếu có thể chứa URL/header/body.
- Mark dependency span error khi AS transport/protocol failure.
- Token inactive là expected authentication rejection; không nhất thiết là AS server error.
- Wrong scope/audience là authorization denial, không phải AS outage.


## 25. Cấu hình OpenTelemetry Collector: defense-in-depth

Collector có thể lọc/sanitize telemetry trước khi export, nhưng **không thay thế redaction tại source**. Nếu raw token đã được ghi ra file hoặc gửi tới một exporter khác trước Collector, dữ liệu đã rò.

Ví dụ processor minh họa:

```yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: http.request.header.set_cookie
        action: delete
      - key: enduser.id
        action: delete

  batch:
    timeout: 5s
    send_batch_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/sanitize, batch]
      exporters: [otlp]
```

Đây là cấu hình minh họa, syntax/semantic conventions có thể khác theo OTel Collector version và instrumentation. Cần kiểm:
- Header attributes có thực sự được capture dưới key nào.
- Nested attributes/body/query không nằm ở key khác.
- Logs và metrics có pipeline riêng hay không.
- Collector có nhận raw event trước processor từ debug exporter không.
- Không log raw rejected telemetry hoặc processor error payload.
- Test output sau mọi processor/exporter.

Tốt nhất là tắt capture nhạy cảm tại instrumentation, sau đó collector tiếp tục xóa các field nhạy cảm theo defense-in-depth.

## 26. PromQL cho dashboard

Tên metric Micrometer có thể được normalize khi export Prometheus (dấu chấm thành dấu gạch dưới). Các truy vấn dưới đây giả định metric đã được expose với tên minh họa tương ứng.

### AS remote attempts/s

```promql
sum by (rs_profile, as_profile) (
  rate(oauth_introspection_attempts_total[5m])
)
```

### AS p95 latency

```promql
histogram_quantile(
  0.95,
  sum by (le, rs_profile, as_profile) (
    rate(oauth_introspection_duration_seconds_bucket[5m])
  )
)
```

### Cache hit ratio theo tier

```promql
sum by (rs_profile, cache_tier) (
  rate(oauth_cache_lookups_total{result="hit"}[5m])
)
/
clamp_min(
  sum by (rs_profile, cache_tier) (
    rate(oauth_cache_lookups_total[5m])
  ),
  1
)
```

### Unknown outcome ratio

```promql
sum by (rs_profile) (
  rate(oauth_token_checks_total{outcome=~"unknown_timeout|as_unavailable|as_caller_error|protocol_error"}[5m])
)
/
clamp_min(
  sum by (rs_profile) (rate(oauth_token_checks_total[5m])),
  1
)
```

### Authorization deny ratio

```promql
sum by (rs_profile, outcome) (
  rate(oauth_authorization_decisions_total{outcome!="allow"}[5m])
)
/
clamp_min(
  sum by (rs_profile) (rate(oauth_authorization_decisions_total[5m])),
  1
)
```

### Lưu ý query

- Nếu counter không có series cho một outcome chưa từng xảy ra, query cần clamp_min hoặc or vector(0) phù hợp.
- Deny ratio không phải AS availability; wrong scope/tenant có thể là expected policy.
- Cache hit ratio phải được xem cùng revoke lag và AS load.
- Histogram bucket phải được cấu hình và aggregate đúng.
- Tránh thêm label động để lọc từng user/token.

## 27. Dashboard layout

Một dashboard hữu ích nên có các hàng theo câu hỏi vận hành.

### Row A — API health

- Request rate, 4xx/5xx, p50/p95/p99.
- Valid-request success rate.
- Latency split: gateway, authentication, business logic, downstream.

### Row B — Authentication

- Logical checks/s theo outcome.
- Authn duration p50/p95/p99.
- Active/inactive/unknown ratio.
- JWT legacy vs opaque theo server-side profile.

### Row C — Cache

- L1/L2 hit ratio.
- Miss/expired/error rate.
- Lookup latency.
- Entries/memory/evictions.
- Singleflight leaders/followers.
- Invalidation event lag.

### Row D — AS introspection

- Remote attempts/s.
- HTTP status class và safe error categories.
- AS p95/p99.
- Retry amplification.
- Connection pool pending/in-flight.
- Circuit breaker state.
- AS 429/5xx/caller-auth failures.

### Row E — Authorization

- insufficient_scope.
- wrong_audience.
- tenant_denied.
- object_acl_denied.
- Actor/client policy denials.
- Không hiển thị raw principal/object identifiers.

### Row F — Revocation and security

- Revocation events received/applied/rejected.
- Event consumer lag.
- Synthetic revoke-to-deny by RS/region.
- Stale positive entries count/age.
- Canary leakage scan result.
- Unexpected high invalid-token rate.

### Row G — Telemetry pipeline

- Dropped spans/log records.
- Exporter queue/retry.
- Collector CPU/memory.
- Sampling rate.
- Sanitization processor failures.
- Log ingestion lag.

Dashboard nên có annotation cho deploy, config change, HMAC key rotation, cache schema rollout và AS maintenance.

## 28. SLO và error budget

Không tạo một SLO duy nhất “authentication success rate” vì nó có thể phạt hệ thống khi client gửi token invalid. Chia SLO theo loại traffic và trách nhiệm.

| SLO | Định nghĩa gợi ý | Owner |
|---|---|---|
| Valid-request availability | Request với credential hợp lệ + policy allow được phục vụ | RS/platform |
| Authentication latency | p95/p99 của logical check | RS |
| AS dependency availability | Remote introspection success với dependency errors tách riêng | AS/platform |
| Revocation freshness | Synthetic revoke-to-deny max/p99 | AS + RS |
| Cache correctness | Không accept stale/incorrect-context entry | RS |
| Telemetry safety | Không có synthetic canary trong sinks | Platform/security |
| Authorization correctness | No unauthorized success/side effect trong regression suite | Product/security |

### Ví dụ SLO giả định

- Valid request availability: 99.9% trong 30 ngày.
- Logical authentication p95: dưới 40 ms trong steady-state.
- Revocation probe: mọi RS deny trong tối đa 10 giây.
- Unknown outcome ratio do AS/cache dependency: dưới 0.1% theo cửa sổ đo.
- Synthetic credential leakage: zero occurrences.

Các số là ví dụ để minh họa cách viết SLO. Security owner, SRE và product owner phải chọn target theo risk, workload và AS contract.

## 29. Alert rules: cảnh báo phải có hành động

| Alert | Trigger minh họa | Hành động đầu tiên |
|---|---|---|
| AS introspection latency high | p95 vượt budget liên tục | Kiểm AS saturation, pool, network |
| AS caller auth failures | Bất kỳ tăng đột biến | Kiểm RS secret/cert rotation và AS client policy |
| AS 429/5xx elevated | Tỷ lệ vượt threshold | Giảm rollout, kiểm quota/capacity |
| Unknown auth outcomes high | Unknown ratio vượt SLO | Phân biệt timeout, cache, protocol |
| Cache hit ratio drop | Drop sau deploy/eviction | Kiểm cold start, key/schema/TTL |
| Cache backend unavailable | Read/write errors tăng | Direct AS fallback budget hoặc fail closed |
| Revocation lag breach | Synthetic probe vượt SLO | Kiểm event lag, L1 invalidation, stale entry |
| Circuit open | Open quá thời gian | Kiểm AS/cache dependency, tránh retry storm |
| Connection pool pending | Queue tăng kéo dài | Kiểm pool sizing và overall deadline |
| Canary secret detected | Canary xuất hiện ở bất kỳ sink | Security incident, contain/purge |
| Cardinality spike | Time series tăng đột biến | Kiểm labels động/token/user IDs |
| Collector export failures | Queue/drop tăng | Kiểm collector/exporter capacity |

Không alert chỉ vì inactive token count tăng nếu đó là traffic bình thường. Cần baseline theo route/client class và phân biệt attack/token spray với client misconfiguration.

## 30. Health checks và synthetic probes

Health checks phải tránh tự gây outage.

### Liveness

- Kiểm process/event loop cơ bản.
- Không gọi AS introspection cho mỗi liveness probe.
- Không restart pod chỉ vì AS tạm unavailable; điều này có thể tạo restart storm/cold cache.

### Readiness

- Kiểm app có thể nhận request theo policy.
- Có thể kiểm cache connectivity nhẹ, nhưng không biến cache outage thành restart loop.
- AS readiness policy phải phù hợp cache/fail-closed design; không probe AS với tần suất mỗi giây từ mọi pod.

### Synthetic token probe

- Dùng client/resource riêng.
- Token ngắn hạn, synthetic, scope tối thiểu.
- Không dùng dữ liệu người dùng thật.
- Probe định kỳ qua route canary được bảo vệ.
- Ghi status, latency, cache result và safe outcome.
- Không log token hoặc token fingerprint.
- Revoke probe token sau test nếu cần kiểm revocation.
- Rate limit và phân biệt synthetic traffic khỏi user traffic.


## 31. Instrument AS introspection endpoint

Observability phải có cả AS side. Nếu chỉ thấy RS outbound latency, không biết thời gian nằm ở load balancer, client authentication, token lookup hay datastore.

### AS metrics gợi ý

- introspection requests/s theo RS client profile.
- HTTP status class và authenticated/unauthorized caller outcomes.
- active/inactive response count.
- Token lookup duration p50/p95/p99.
- Datastore query latency, pool pending, connection errors.
- Rate-limit decisions và quota usage.
- Revocation writes, token-family revoke outcomes.
- Replication/consistency lag nếu token state multi-region.
- Event publish success/failure và outbox backlog.
- Invalid client credentials/certificate expiry.

### AS logs/audit

- RS client profile ID.
- Event ID/request ID.
- Result category: active/inactive/caller_denied/rate_limited.
- Token record reference chỉ trong restricted audit nếu cần.
- Timestamp, duration, policy revision.

Không log raw token received at introspection endpoint, raw Authorization header, client secret, client assertion, full request form hoặc full response metadata. AS-side audit phải tách operational logs và security audit store.

## 32. Project implementation plan

Thực hiện theo thứ tự sau để không tạo telemetry sai trước khi xác định semantics.

### Phase A — Contract and inventory

1. Ghi AS profile, RS profile và introspection caller identity.
2. Chốt outcome taxonomy và error mapping.
3. Liệt kê cache tiers, TTL policy và revocation event path.
4. Liệt kê sensitive fields cần loại khỏi logs/traces.
5. Chốt bounded labels và metric naming.
6. Chọn synthetic probe client/resource.

### Phase B — Instrument RS

1. Thêm logical token-check counter/timer ngoài cache.
2. Thêm cache lookup metrics cho L1/L2.
3. Thêm remote attempt counter/timer tại HTTP delegate.
4. Thêm authorization decision metrics.
5. Thêm structured auth event logger theo allowlist.
6. Thêm custom spans nếu auto instrumentation chưa tách cache/AS/ACL.
7. Kiểm không có token trong MDC, baggage hoặc span attributes.

### Phase C — Instrument AS

1. Đo introspection requests và active/inactive.
2. Đo client authentication failures và throttling.
3. Đo token lookup/store latency.
4. Đo revocation update và event publish.
5. Đo event consumer lag/replication lag.
6. Bảo đảm AS logs không ghi request token body.

### Phase D — Dashboards and alerts

1. Tạo dashboard theo các hàng API/auth/cache/AS/authz/revocation/telemetry.
2. Định nghĩa SLO và error budget.
3. Tạo alerts theo action/owner.
4. Tạo annotation cho deployment/config/key rotation.
5. Kiểm alert bằng synthetic fault injection.

### Phase E — Verify and release

1. Unit tests cho metrics/log schema.
2. Integration tests qua gateway, RS, cache và AS stub.
3. Canary scan toàn telemetry pipeline.
4. Load/soak/cold-cache tests.
5. Revocation probe across all RS/regions.
6. Progressive rollout và rollback plan.
7. Chốt dashboard/runbook ownership.

## 33. Test fixture và synthetic credential

Tạo fixture chỉ dùng trong test:

```text
ACCESS_TOKEN_CANARY_OPAQUE_010_A
REFRESH_TOKEN_CANARY_010_B
CLIENT_SECRET_CANARY_010_C
COOKIE_CANARY_010_D
AUTH_CODE_CANARY_010_E
```

Không dùng token production hoặc token người dùng thật trong tests. AS stub cần trả các response:

- active true với issuer/audience/scope/exp hợp lệ.
- active false hợp lệ.
- 401 khi RS caller credential sai.
- 429 throttling.
- 500/503.
- connect/read timeout.
- malformed JSON/schema.
- active true nhưng thiếu audience/issuer/exp bắt buộc.
- delayed response để test revoke race.

Mọi synthetic credential phải được expire/revoke sau test; không đưa marker thật vào source code production hoặc dashboard screenshot.

## 34. Unit test: metrics phân biệt active, inactive và unknown

Ví dụ minh họa với Micrometer SimpleMeterRegistry:

```java
@Test
void recordsActiveOutcomeWithoutTokenTag() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    OpaqueTokenIntrospector delegate = token -> principalWithValidScope();

    OpaqueTokenIntrospector observed =
        new ObservedOpaqueTokenIntrospector(
            delegate, registry, "orders-api");

    observed.introspect("ACCESS_TOKEN_CANARY_OPAQUE_010_A");

    Counter active = registry.get("oauth.token.checks")
        .tag("rs_profile", "orders-api")
        .tag("auth_type", "opaque")
        .tag("outcome", "active")
        .counter();

    assertThat(active.count()).isEqualTo(1.0);
    assertThat(registry.getMeters()).allSatisfy(meter ->
        assertThat(meter.getId().getTags())
            .noneMatch(tag -> tag.getKey().contains("token")));
}
```

Đây là test skeleton; cần tạo principal fixture và assertion theo project test stack. Bổ sung ca inactive và dependency unknown. Kiểm tag set bằng allowlist, không chỉ tìm tag name chứa từ token.

## 35. Unit test: không log raw credential

Một test appender có thể capture output trong test:

```java
@Test
void authenticationLogNeverContainsCredential() {
    String canary = "ACCESS_TOKEN_CANARY_OPAQUE_010_A";
    ListAppender<ILoggingEvent> appender = attachTestAppender();

    OpaqueTokenIntrospector delegate = token -> principalWithValidScope();
    OpaqueTokenIntrospector observed =
        new ObservedOpaqueTokenIntrospector(
            delegate, meterRegistry(), "orders-api");
    observed.introspect(canary);

    recordAuthenticationDecision(
        "req-test-010",
        "GET /api/orders/{id}",
        "opaque",
        "active",
        true
    );

    String output = appender.list.stream()
        .map(ILoggingEvent::getFormattedMessage)
        .collect(Collectors.joining("\n"));

    assertThat(output).doesNotContain(canary);
    assertThat(output).doesNotContain("Authorization");
}
```

Test này minh họa logger boundary. Trong test suite thật, truyền canary qua mọi layer có thể quan sát; không chỉ gọi logger trực tiếp. Không ghi canary vào failure message nếu assertion fail trong môi trường log công khai.

## 36. Integration test: một request qua cache và AS

Các ca chính:

1. Cold cache + active response: một remote attempt, một logical active check.
2. Warm cache: logical active check tăng, remote attempt không tăng.
3. Expired cache: re-introspection xảy ra.
4. Inactive response: deny, không business handler.
5. AS timeout + miss: unknown, no principal, no side effect.
6. Cache read failure: bounded AS direct fallback hoặc fail closed.
7. Cache write failure sau active response: request hiện tại xử lý theo policy, cache write error được ghi riêng.
8. Wrong audience: authentication metadata có thể active nhưng request bị deny.
9. Insufficient scope: 403 theo contract.
10. Tenant/object ACL deny: không đọc/ghi dữ liệu ngoài quyền.

Assert thêm status, principal, authorities, cache state, AS call count và DB/event side effects.

## 37. Integration test: revocation và stale response race

### Scenario A — Event invalidation

- Introspect synthetic token active.
- Xác nhận L1/L2 entry tồn tại.
- AS revoke token và phát event.
- Xác nhận event được authenticate và apply.
- Request tiếp theo phải deny.
- Đo thời gian từ revoke effective tới deny.

### Scenario B — Delayed active response

- Bắt đầu introspection call và giữ response active chưa trả.
- Phát revoke event có version mới.
- RS ghi tombstone/version.
- Trả delayed active response.
- Assert response cũ không ghi đè tombstone.
- Request tiếp theo vẫn deny.

### Scenario C — Missed event

- Ngắt consumer/invalidation channel trong test.
- Revoke token.
- Xác nhận hard TTL vẫn giới hạn stale active state.
- Alert event lag/disconnect phải fire.
- Reconnect/replay/reconcile theo contract.

Không dùng sleep dài cố định nếu test framework hỗ trợ controllable clock/latches. Kiểm cả concurrency và event ordering.

## 38. End-to-end canary scan

Chạy synthetic credential qua:

- API gateway access logging.
- Spring Security authentication filter.
- Opaque introspector và HTTP client.
- AS introspection stub.
- Cache diagnostics/slowlog nếu test environment cho phép.
- OpenTelemetry spans/exporter/collector.
- Structured logs/log collector/SIEM.
- Metrics exporter.
- Error handling/retry/circuit path.
- Support diagnostic export nếu có.

Sau khi pipeline ingest xong, scan mọi sink được bật. **Không được tìm thấy raw canary** trong logs, traces, metrics, exception, response, attachments hoặc dashboard exports. Đồng thời kiểm safe metadata vẫn đủ để điều tra.

## 39. Load và soak test

### Workload profiles

| Profile | Mục tiêu |
|---|---|
| Warm-cache hot token | Hit latency và AS offload |
| Cold-cache unique token | AS capacity và connection pool |
| Mixed hot/cold | Đại diện production reuse |
| Expiry burst | Stampede behavior |
| Cache restart | Cold-start recovery |
| AS slow/timeout | Deadline, bulkhead, circuit |
| AS 429/5xx | Retry budget và backoff |
| Revocation burst | Event consumer capacity |
| Multi-RS aggregate | AS total QPS |
| Token spray synthetic | Admission control và bounded memory |

### Soak acceptance

- Memory/cache entries bounded.
- No thread/connection leak.
- Retry amplification nằm trong budget.
- AS p95/p99 không vượt capacity target.
- Revocation lag đạt SLO.
- Unknown outcomes không tăng liên tục.
- Telemetry exporter không drop data bất thường.
- Canary scanner không tìm raw credential.
- Không có unauthorized 2xx hoặc write side effect.

## 40. Security tests cho observability

- Token/secret không xuất hiện trong metric names/labels.
- Token/secret không xuất hiện trong span attributes/baggage.
- Token/secret không xuất hiện trong logs/exception/cause.
- Authorization/Cookie không được capture ở proxy/APM.
- Introspection form body không được export.
- Query string không ghi raw sensitive parameter.
- Log injection CR/LF bị sanitize.
- Arbitrary client strings không tạo metric label mới.
- Trace baggage không chứa principal PII.
- Canary scan chạy sau dependency/agent/config upgrades.
- Access tới log/audit stores có RBAC và audit.
- Telemetry endpoint không public ngoài control plane.


## 41. Progressive rollout observability

Bật instrumentation trước khi bật opaque token cho cohort lớn. Ban đầu telemetry chỉ quan sát, sau đó dùng làm release gate.

### Rollout sequence

1. Deploy metric/log/trace instrumentation ở staging.
2. Chạy synthetic active/inactive/timeout/revoke probes.
3. Bật canary trong production với synthetic client/resource riêng.
4. Kiểm dashboard và alert trong một khoảng quan sát đủ dài.
5. Chọn một client/resource cohort nhỏ để nhận opaque token.
6. So sánh logical checks, cache hit, AS attempts, latency và denial outcomes.
7. Mở rộng từng cohort khi SLO và security gates đạt.
8. Dừng rollout nếu unknown outcomes, revoke lag hoặc telemetry leak vượt ngưỡng.
9. Giữ rollback path đã thử cho opaque tokens đã phát hành.
10. Sau khi ổn định, đưa dashboard/runbook vào ownership vận hành.

### Không dùng telemetry làm cơ chế authorization

Metrics/traces là quan sát, không phải nguồn cấp quyền. Không để một alert hoặc dashboard flag tự bật bypass, tăng TTL hoặc thay verifier. Những thay đổi policy phải qua config/release control có audit.

## 42. Runbook: AS latency hoặc timeout tăng

1. Kiểm logical token-check duration và remote introspection duration riêng.
2. Kiểm cache hit/miss/expired/error để biết AS calls tăng vì đâu.
3. Kiểm connection pool pending/acquire latency và in-flight attempts.
4. Kiểm AS status classes, 429/5xx, server-side lookup latency.
5. Kiểm retry amplification và deadline tổng.
6. Kiểm DNS/TLS/network/zone latency.
7. Kiểm deployment/cold start/key rotation gần thời điểm bắt đầu.
8. Giảm tốc độ rollout hoặc traffic cohort nếu AS vượt capacity.
9. Không tăng TTL vượt revoke SLO hoặc fail-open.
10. Nếu cache miss và AS không xác minh được, giữ no-principal behavior.

## 43. Runbook: unknown authentication outcomes tăng

- Tách unknown_timeout, as_unavailable, as_caller_error, cache_error và protocol_error.
- Nếu AS caller error: kiểm secret/certificate rotation, client registration và authorization của RS.
- Nếu timeout: kiểm pool, network, AS saturation và retry.
- Nếu 429: kiểm quota, retry amplification và rollout.
- Nếu malformed: kiểm schema/version/response contract.
- Nếu cache error: kiểm Redis/L1 process health, TLS/ACL và serializer.
- Kiểm unknown chỉ xảy ra trên cache miss hay cả fresh cache hit.
- Đối chiếu AS inbound request count với RS remote attempt count.
- Không map unknown thành inactive để giảm lỗi hiển thị.
- Không map unknown thành active để giữ availability.

## 44. Runbook: revocation lag vượt SLO

1. Kiểm thời điểm revoke effective từ AS audit/control plane.
2. Kiểm event publish success/outbox backlog.
3. Kiểm consumer lag, duplicate, rejected signature và replay.
4. Kiểm L2 invalidation applied.
5. Kiểm L1 invalidation trên từng pod/region.
6. Kiểm delayed active response và fencing/tombstone.
7. Kiểm gateway/mesh cache ngoài RS.
8. Chạy synthetic revoke-to-deny probe cho mọi resource region.
9. Nếu high-risk routes vượt SLO, giảm/tạm dừng cohort hoặc yêu cầu revalidation.
10. Lưu evidence bằng event IDs/request IDs, không lưu raw token.

## 45. Runbook: phát hiện credential trong telemetry

- Coi là security incident; ghi incident reference, không paste raw token vào ticket.
- Xác định signal/sink/source: application log, proxy, trace, metric, collector hay vendor.
- Contain source capture và hạn chế quyền đọc/export sink.
- Phân loại credential: access, refresh, ID token, code, cookie, client secret hay key.
- Revoke/rotate credential phù hợp; đánh giá token family/session descendants.
- Review usage trong exposure window.
- Xác định copies trong replicas, backups, SIEM, APM và support exports.
- Purge/expire theo incident/data policy; ghi lại bản immutable không thể xóa.
- Chạy lại synthetic canary scan sau fix.
- Chỉ đóng incident khi source và downstream sinks sạch, credential containment xác nhận và regression test được thêm.

## 46. Anti-pattern observability cần tránh

| Anti-pattern | Vì sao sai | Cách làm đúng |
|---|---|---|
| Một auth_success metric cho tất cả | Gộp inactive và dependency failure | Outcome taxonomy |
| Đếm cache hit thành AS attempt | Sai capacity | Instrument remote call riêng |
| Token làm metric label | Secret + cardinality explosion | Bounded labels |
| Subject/tenant làm label | PII và cardinality | Restricted audit reference |
| Log raw Authorization | Credential replay | Allowlist, redaction at source |
| Trace chứa introspection body | Credential/data leak | Disable body capture |
| Timeout thành inactive | False negative | Unknown outcome |
| Timeout thành active | Authentication bypass | No principal |
| Inactive bị tính AS outage | Sai SLO | Tách verdict/dependency |
| Chỉ nhìn hit ratio | Bỏ qua revoke freshness | Đo revoke lag cùng hit ratio |
| Liveness gọi AS mỗi probe | AS load/restart storm | Liveness local |
| Readiness restart mọi pod khi AS down | Cold-cache storm | Dependency policy có budget |
| Event ack được coi là revoke-to-deny | L1 có thể stale | End-to-end synthetic probe |
| Sampled traces được coi là safe | Span sampled vẫn có secret | Redact trước export |
| Debug/wiretap production | Dump headers/body | Synthetic debug trong test |
| Alert mỗi inactive token | Alert fatigue | Baseline/rate-limit |
| Error message tùy ý làm label | Cardinality và data leak | Safe error enum |
| Telemetry exporter lỗi bị bỏ qua | Mất khả năng quan sát | Monitor telemetry pipeline |
| Dashboard auto-adjust TTL | Policy bypass | Manual reviewed config release |
| Không test dependency upgrade | Capture behavior có thể đổi | Canary scan trong CI/release |

## 47. Tiêu chí nghiệm thu và deliverables

### Deliverables

- Metric catalog có tên, type, label allowlist và owner.
- Structured log schema cho auth/cache/revocation events.
- Trace span model cho request, cache, AS và authorization.
- Spring Boot/Micrometer instrumentation.
- OTel Collector sanitize pipeline và source redaction.
- Dashboard API/auth/cache/AS/authz/revocation/telemetry.
- SLO definitions và alert rules.
- Synthetic active/inactive/revoke probes.
- Unit/integration/load/security test results.
- Runbooks cho AS timeout, unknown outcomes, revoke lag và telemetry leak.
- Data classification/retention/access policy cho logs và audit.

### Acceptance criteria

- Có thể phân biệt cache hit, cache miss, remote attempt và logical check.
- active, inactive, wrong audience, insufficient scope và unknown là outcome riêng.
- AS caller error không bị quy thành invalid user token.
- AS/cache miss failure không tạo principal.
- Cache hit vẫn chạy scope/tenant/object ACL và sender proof.
- Revocation-to-deny đo được ở mọi RS/region và đạt SLO đã duyệt.
- Metrics labels bounded, không token/fingerprint/PII.
- Logs/traces không có Authorization header hoặc introspection body.
- Synthetic canary không xuất hiện ở bất kỳ telemetry sink nào.
- Dashboard/alerts có owner và hành động.
- Load/soak tests không gây AS overload, memory leak hoặc exporter drops.
- Rollback và incident runbooks đã được diễn tập.

### Definition of Done

Project chỉ được đánh dấu hoàn tất khi tất cả acceptance criteria có bằng chứng, security owner/SRE review dashboard và alert, và không còn canary leak. Một dashboard đẹp hoặc metric hit ratio cao không đủ để nghiệm thu.

## 48. 25 câu hỏi tự kiểm tra

**1. Observability cho opaque token cần đo những lớp nào?**

API request, logical authentication, cache, remote introspection, authorization, revocation, resilience và telemetry pipeline.

**2. Logical token check khác remote attempt thế nào?**

Logical check là một lần RS cần verdict; remote attempt là một HTTP call thực tế tới AS, có thể nhiều lần do retry hoặc bằng zero khi cache hit.

**3. Vì sao phải tách active false khỏi timeout?**

active false là verdict hợp lệ; timeout là unknown dependency state. Gộp chúng làm sai availability và client behavior.

**4. Cache hit có cần ghi logical check không?**

Có. Mỗi request vẫn cần một token verdict; chỉ remote attempt không tăng.

**5. Remote attempt nên instrument ở đâu?**

Tại HTTP client/delegate gọi AS bên trong cache layer, không chỉ ở wrapper ngoài cache.

**6. Có thể dùng raw token làm metric label không?**

Không. Nó vừa là credential vừa gây cardinality explosion.

**7. Có nên dùng subject hoặc tenant ID làm Prometheus label?**

Không nếu không bounded và được phê duyệt; thường nên giữ identity detail trong restricted audit store.

**8. Metric nào cho biết cache có giúp giảm AS load?**

Cache hits/misses theo tier, remote introspection attempts và logical checks; xem cùng token reuse distribution.

**9. Hit ratio cao có chứng minh cache an toàn không?**

Không. Cần đo TTL, revoke-to-deny, stale entry, cross-context tests và authorization correctness.

**10. Revocation event consumer ack có chứng minh token đã bị deny không?**

Không. L1/gateway/mesh có thể còn stale; cần end-to-end probe qua từng RS/region.

**11. Vì sao dùng synthetic revoke probe?**

Đo được revoke effective time tới enforcement mà không dùng token người dùng thật hoặc lưu raw credential trong telemetry.

**12. Span authentication nên có attributes gì?**

RS/AS profile, auth type/outcome, cache tier/result, route template, status và bounded error type.

**13. Có nên đưa Authorization header vào baggage?**

Không. Baggage được propagate và export; không phải secret store.

**14. Sampling có thay redaction không?**

Không. Span được giữ vẫn có thể chứa secret; sanitize tại source trước export.

**15. AS HTTP 401 do RS client secret sai nên đếm là gì?**

as_caller_error hoặc config/credential failure, không phải inactive user token.

**16. Vì sao health probe không nên gọi AS ở mỗi liveness check?**

Nó tạo traffic và có thể restart storm khi AS outage; liveness nên kiểm process cục bộ.

**17. Dashboard nên tách những hàng nào?**

API health, authentication, cache, AS introspection, authorization, revocation/security và telemetry pipeline.

**18. SLO authentication success có thể gây hiểu lầm ra sao?**

Client gửi invalid token có thể làm tỷ lệ success giảm dù hệ thống hoạt động đúng; cần valid-request availability và dependency SLO riêng.

**19. Alert cache hit ratio drop nên kiểm gì?**

Cold start, eviction, key/schema/HMAC rotation, TTL, cache errors và AS attempts.

**20. Alert revocation lag breach nên kiểm gì?**

Event publish/consumer lag, L1/L2 invalidation, delayed active response, fencing và các cache gateway/mesh.

**21. Vì sao phải monitor telemetry pipeline?**

Collector/exporter drop data có thể khiến dashboard thiếu dữ liệu và tạo cảm giác hệ thống khỏe giả.

**22. Canary test phải đi qua những đâu?**

App, Spring Security, HTTP client, AS stub, gateway/proxy, cache diagnostics, OTel, logs, metrics và support exports.

**23. Khi nào project được nghiệm thu?**

Khi signals đúng, không leak credential, revoke SLO đạt, failure semantics fail closed, dashboard/alerts/runbooks có owner và tests chứng minh.

**24. Có nên tự động tăng cache TTL khi AS latency cao?**

Không. TTL là security freshness policy; thay đổi phải qua risk review, không tự động vượt revoke SLO.

**25. Một dashboard tốt phải giúp trả lời điều gì?**

Authentication chậm ở đâu, AS có khỏe không, cache có hiệu quả không, token bị deny vì sao, revoke đã lan tới mọi RS chưa và telemetry có an toàn không.

## Ghi nhớ

**Observability cho opaque token phải tách rõ logical checks, cache operations, remote introspection attempts và authorization decisions.** Nếu gộp các lớp, đội vận hành không biết AS đang chịu tải bao nhiêu, cache có thực sự giúp không hoặc request bị từ chối vì credential hay dependency.

**Metrics, logs và traces phải an toàn ngay từ nguồn.** Chỉ dùng profile/route/outcome labels bounded; không đưa raw token, token fingerprint, subject, tenant, Authorization header hoặc introspection body vào telemetry. Trace context có thể propagate, bearer credential không được đưa vào baggage. Instrument AS và RS để nhìn cả hai đầu của introspection.

**Dashboard và alert phải đo cả hiệu năng lẫn security freshness.** Hit ratio cao không đủ nếu revoked token còn được chấp nhận. Hãy đo revoke-to-deny end-to-end bằng synthetic probes, phân biệt inactive với unknown, theo dõi event lag, AS capacity và cache errors. Khi AS/cache miss không thể xác minh, fail closed. Nghiệm thu chỉ khi canary sạch, SLO đạt, test pass và runbook có owner.

### Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection endpoint, active metadata và caller authorization.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credential handling.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint semantics.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): OAuth token security recommendations.
- [Spring Boot Actuator — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer integration and metrics endpoint.
- [Spring Boot Actuator — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): observations, tracing and context propagation.
- [Spring Security — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): OpaqueTokenIntrospector integration.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counters and rate measurement.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): duration and histogram instrumentation.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): instrumentation model.
- [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): spans and attributes.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): trace context and baggage.
- [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/): processors, pipelines and exporters.
- [Prometheus — Instrumentation Practices](https://prometheus.io/docs/practices/instrumentation/): metric naming, labels and cardinality.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert rule design.
- [Google SRE — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): SLOs and error budgets.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive data exclusion and logging controls.

**Ghi chú kỹ thuật:** Metric names trong code là tên logic Micrometer; tên Prometheus có thể normalize theo naming convention. Cấu hình OTel Collector và semantic attributes phụ thuộc version/instrumentation. Các code là skeleton minh họa, cần map exception classes, bean wiring, registry và test stack của ứng dụng. Không có build, benchmark hay production deployment được chạy trong bước soạn nội dung này. Bài hoàn tất **soạn nội dung STEP 4**; chưa thay thế **Content QA chuyên môn STEP 6**.

