# Runbook Resource Server: vận hành xác thực opaque access token an toàn

Một **Resource Server (RS)** bảo vệ API bằng OAuth 2.0 Bearer access token. Khi token là **opaque**, RS không thể tự đọc và xác minh claims như một JWT access token theo profile tương ứng. RS thường gọi **Authorization Server (AS)** qua **Token Introspection (RFC 7662)**, hoặc sử dụng metadata đã xác minh và còn fresh theo chính sách cache/revocation.

Trong production, sự cố có thể biểu hiện thành API trả 401 hàng loạt; AS introspection chậm hoặc timeout; RS connection pool cạn; credential của RS bị AS từ chối sau rotation; cache còn trạng thái active sau khi token đã revoke; một tenant ảnh hưởng tenant khác; hoặc Spring Security map dependency error khiến client retry liên tục.

Bài **“Runbook Resource Server”** thuộc chương **Operations** của mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Tài liệu cung cấp quy trình điều tra và phục hồi cho đội vận hành, SRE, platform, security và application teams. Phạm vi gồm RFC 7662 introspection, token state, scope, audience, expiration, revocation, cache, AS caller authentication, TLS, connection pools, Spring Security Servlet/WebFlux, gateway, multi-tenant isolation, telemetry và incident response.

**Nguyên tắc xuyên suốt:** lỗi kết nối AS không chứng minh token invalid; HTTP 200 không chứng minh token active; token active không chứng minh audience/scope phù hợp; cache hit không chứng minh token chưa bị thu hồi. Khi RS không có bằng chứng xác minh đáng tin cậy theo policy, RS phải **fail closed**: không tạo principal, không cấp quyền và không chạy business operation.

> **Dùng runbook này trong môi trường được ủy quyền.** URL, token, client IDs, traces, commands và dữ liệu trong ví dụ đều synthetic. Không đưa bearer tokens, refresh tokens, client secrets hoặc raw introspection bodies vào terminal history, tickets, chat, logs, traces hay dashboards.

## 1. Phạm vi và mục tiêu vận hành

Runbook áp dụng khi:

- API được bảo vệ bằng OAuth 2.0 opaque access token.
- Spring Security Resource Server dùng OpaqueTokenIntrospector hoặc ReactiveOpaqueTokenIntrospector, hay implementation tương đương.
- RS gọi AS qua HTTPS introspection endpoint được cấu hình tin cậy.
- Có thể có positive/negative cache, trusted revocation deny overlay, event bus và nhiều RS/regions.
- API có policy scope, audience/resource, issuer, tenant, expiration, DPoP hoặc mTLS binding.

Mục tiêu incident response:

1. Khôi phục dịch vụ trong phạm vi security policy.
2. Phân biệt token invalid với AS/network/RS integration failures.
3. Không fail open khi không thể xác minh token.
4. Ngăn stale positive cache cho phép token đã revoke.
5. Giới hạn retries, concurrency và blast radius.
6. Bảo vệ credentials/PII trong toàn bộ quá trình điều tra.
7. Xác nhận hệ thống phục hồi bằng synthetic probes và metrics.
8. Ghi lại root cause, corrective actions và regression tests.

### 1.1. Các thành phần trong luồng

~~~mermaid
flowchart LR
    C["Client / BFF"] --> G["Gateway / Ingress"]
    G --> R["Resource Server<br/>Spring Security"]
    R --> K["L1/L2 token cache<br/>trusted deny overlay"]
    R -->|cache miss| H["HTTP client pool"]
    H --> A["Authorization Server<br/>RFC 7662 endpoint"]
    A --> DB["AS token state / database"]
    A --> BUS["Revocation event outbox"]
    BUS --> K
    R --> P["Scope / audience / tenant / ACL"]
    P --> API["Business API"]
    R -.-> O["Metrics / traces / audit"]
    A -.-> O
~~~

### 1.2. Phân định trách nhiệm

| Thành phần | Trách nhiệm chính | Dấu hiệu cần quan sát |
| --- | --- | --- |
| Client/BFF | Gửi Bearer token đúng resource, xử lý 401/403/503 | Header thiếu/sai, refresh loop |
| Gateway | Route, TLS, deadline, rate limit | 401/403/429/502/503/504, retries |
| Resource Server | Extract token, introspect, validate, authorize | Auth decisions, pool, cache |
| HTTP client | Gọi AS và quản lý connection/timeouts | DNS/TCP/TLS/read/pool |
| Authorization Server | Authenticate RS caller, kiểm tra token state, trả metadata | Caller errors, active/inactive, DB |
| Cache/deny store | Giữ verified metadata và revoke markers | Freshness, TTL, lag, eviction |
| Event bus | Phân phối trusted revocation events | Publish/consumer lag/gaps |
| Platform/SRE | Network, runtime, capacity, observability | Pod/region, DNS, CPU, saturation |
| Security/IAM | Token policy, caller permissions, rotation, revocation | Issuer/aud/scope, secret lifecycle |

### 1.3. Điều runbook không cho phép

- Không bỏ authentication hoặc đổi protected routes thành permitAll để phục hồi traffic.
- Không chấp nhận stale active:true ngoài chính sách được phê duyệt.
- Không coi timeout/HTTP 503 là active:false.
- Không tự tạo ROLE_ADMIN, SCOPE_* hoặc fallback principal.
- Không gửi raw token tới issuer/AS không được cấu hình tin cậy.
- Không tắt TLS certificate/hostname verification.
- Không chia sẻ principal/authorities giữa tokens khác nhau.
- Không xóa deny markers hay negative state chỉ để giảm 401 mà chưa xác định nguồn gốc.

## 2. Luồng xác thực chuẩn và error semantics

### 2.1. RFC 7662 request một token

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <SYNTHETIC_RS_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_SYNTHETIC_ACCESS_TOKEN&token_type_hint=access_token
~~~

RFC 7662 định nghĩa một token parameter cho token được introspect. token_type_hint là gợi ý; nó không thay việc kiểm tra token type và không phải cơ chế batch.

### 2.2. AS trả active

~~~json
{
  "active": true,
  "sub": "synthetic-user",
  "client_id": "orders-client",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
~~~

active=true là điều kiện cần, không phải toàn bộ authorization decision. RS còn phải kiểm tra metadata theo AS–RS contract và policy: issuer, audience/resource, expiration, scopes, tenant, sender constraint, route và domain ACL.

### 2.3. AS trả inactive

~~~json
{"active": false}
~~~

HTTP 200 với active:false là introspection response hợp lệ cho token inactive/unrecognized/not visible theo policy. RS thường từ chối Bearer token với 401 invalid_token. Không coi đây là AS outage.

### 2.4. Không có kết luận từ AS

Ví dụ:

- DNS/connect/TLS/read timeout.
- HTTP 429 hoặc 5xx.
- RS caller credential sai (AS HTTP 401/403).
- JSON malformed/truncated.
- Redis deny lookup không truy cập được.
- Circuit breaker OPEN và không có fresh trusted cache.

Đây là trạng thái **unknown/dependency failure**. RS phải fail closed, nhưng HTTP response có thể được map thành 503/504 theo API contract và Spring Security exception handling. Không tự biến thành active:false hay insufficient_scope.

### 2.5. Bảng phân loại nhanh

| Quan sát | Ý nghĩa | Client-facing decision thường gặp |
| --- | --- | --- |
| AS HTTP 200 + active:true, metadata đúng | Token active theo AS | Tiếp tục scope/domain checks |
| AS HTTP 200 + active:false | Token inactive | 401 invalid_token |
| AS active nhưng thiếu scope | Token valid, quyền không đủ | 403 insufficient_scope |
| AS active nhưng sai audience | Token không dành cho RS | Deny, thường 401/403 theo contract |
| AS active nhưng expired | Token hết hạn | 401 invalid_token |
| AS HTTP 401/403 vì RS caller | RS→AS integration/credential failure | Dependency failure; không phải user token invalid |
| AS HTTP 429 | AS rate limit | Bounded retry/fail closed |
| AS HTTP 5xx/timeout | Không có kết luận token | Fail closed, thường 503/504 |
| JSON thiếu/sai active | Protocol error | Fail closed |
| Trusted deny marker | Token revoked | Deny ngay |

## 3. Quy trình phản ứng ban đầu: 5–15 phút đầu

### 3.1. Bước 1 — Xác định phạm vi ảnh hưởng

Thu thập thông tin **không nhạy cảm**:

- API/service alias và route template.
- Environment, region, cluster, pod/instance.
- Thời điểm bắt đầu và thay đổi gần nhất (deploy, AS config, secret rotation, network policy).
- HTTP status distribution 401/403/429/503/504.
- Auth decision metrics: verified, invalid, dependency_unknown.
- AS attempt latency/status, cache hit/miss, retry count.
- Issuer alias/resource alias, không raw issuer URL do client gửi.
- Số tenants/services bị ảnh hưởng theo trusted bounded tier.

Không yêu cầu người dùng paste Bearer token vào ticket/chat. Nếu cần xác định request, dùng trace ID/request ID đã được phép chia sẻ.

### 3.2. Bước 2 — Tìm boundary lỗi

~~~mermaid
flowchart TD
    A["Auth failures reported"] --> B{"AS active:false increased?"}
    B -->|Yes| C["Check token lifecycle / expiry / revocation / wrong resource"]
    B -->|No| D{"AS 401/403 caller errors?"}
    D -->|Yes| E["Check RS credentials / caller permissions / rotation"]
    D -->|No| F{"AS 429/5xx/timeouts?"}
    F -->|Yes| G["Check AS health, network, pool, retry and deadlines"]
    F -->|No| H{"Cache/deny/event store errors?"}
    H -->|Yes| I["Check cache freshness and revocation propagation"]
    H -->|No| J["Check RS validator, scope mapping, gateway and domain ACL"]
~~~

### 3.3. Bước 3 — Xác nhận fail-closed

Dùng synthetic probes hoặc integration checks được ủy quyền:

- AS unavailable + cache miss → không có authenticated principal.
- Token inactive → bị deny.
- Token active nhưng sai audience → bị deny.
- Token active thiếu scope → bị deny với scope semantics.
- Revoked token + trusted deny marker → bị deny.
- Controller/service/repository không được chạy khi authentication chưa thành công.

Nếu phát hiện request được phép khi không có trusted token state, xử lý như **security incident**, không chỉ performance incident.

### 3.4. Bước 4 — Mở incident và chỉ định owner

Chỉ định Incident Commander (IC), RS owner, AS/IAM owner, platform/network owner và security representative tùy severity. Một người điều phối; mỗi owner đưa bằng chứng ở boundary của mình. Tránh nhiều nhóm cùng sửa config đồng thời mà không có rollback record.

### 3.5. Bước 5 — Giữ evidence an toàn

Lưu trace IDs, metric snapshots, timestamps, pod/region, status classes, deployment versions và safe error enums. Redact Authorization headers, form bodies, client secrets, raw AS response và PII trước khi chia sẻ.

## 4. Severity và tiêu chí escalation

| Mức | Ví dụ | Phản ứng |
| --- | --- | --- |
| SEV-1 Security | Revoked token được ALLOW; wrong audience/tenant được cấp quyền; fail-open | Security incident ngay, khoanh vùng, preserve evidence |
| SEV-1 Availability | Auth dependency unavailable diện rộng, protected APIs không dùng được | IC + AS/Platform/RS owners, mitigation fail-closed |
| SEV-2 | Một region/tenant tier lỗi, p99 vượt SLO, AS 429/503 tăng sustained | Regional mitigation, capacity/network/AS investigation |
| SEV-3 | Caller credential lỗi ở một service hoặc cache degradation có fallback an toàn | Service owner + IAM, theo dõi blast radius |
| SEV-4 | Metrics/alert/dashboard issue không ảnh hưởng auth correctness | Observability owner, xử lý theo backlog |

### 4.1. Escalate ngay khi

- Có evidence stale active:true được dùng sau revoke bound.
- Deny marker bị mất hoặc event consumer gap làm cache namespace untrusted.
- Token/audience/tenant/scope isolation bị bypass.
- Raw bearer tokens/client secrets xuất hiện trong logs, traces, metrics, tickets hoặc chat.
- TLS trust bị bypass hoặc token được gửi sang AS không tin cậy.
- RS tạo fallback principal hoặc fail-open behavior.

### 4.2. Không escalate nhầm

active:false tăng không tự chứng minh AS down. Một đợt token expiration/revocation, client refresh bug hoặc token spraying có thể làm inactive ratio tăng trong khi AS khỏe. Phân biệt security signal với dependency health.

## 5. Telemetry tối thiểu phải kiểm tra

### 5.1. Metrics quan trọng

| Metric | Câu hỏi |
| --- | --- |
| oauth_token_verification_requests_total | Bao nhiêu inbound auth attempts? |
| oauth_token_verification_decisions_total | Verified/invalid/dependency_unknown? |
| oauth_introspection_http_attempts_total | Bao nhiêu outbound attempts, kể cả retries? |
| oauth_introspection_http_duration_seconds | AS attempt latency p95/p99? |
| oauth_introspection_response_total | Active/inactive/protocol error? |
| oauth_introspection_transport_failures_total | Pool/DNS/connect/TLS/read/overall timeout? |
| oauth_introspection_retry_attempts_total | Retry amplification? |
| oauth_introspection_inflight | AS calls đang pending? |
| oauth_introspection_pool_pending | Pool queue có tăng? |
| oauth_introspection_cache_lookup_total | Fresh positive/negative/deny/miss/expired/error? |
| oauth_revocation_consumer_lag_seconds | Event channel có stale? |
| oauth_revocation_stale_write_blocked_total | Late active result bị fencing? |
| oauth_revocation_stale_allow_violations_total | Có revoked token nào được ALLOW? |
| oauth_revocation_stable_deny_seconds | AS commit tới stable deny bao lâu? |
| http_server_requests_seconds | Public route status/latency? |

Đây là tên custom minh họa; verify metric names thực trong registry/exporter. Không giả định Spring Security tự tạo tất cả metrics RFC 7662.

### 5.2. Labels an toàn

Dùng bounded values: issuer_alias, resource_alias, region, environment, outcome, phase, status_class, route_template, cache_result. Không dùng raw token, refresh token, HMAC fingerprint per token, email, sub, object ID, client secret hoặc arbitrary X-Tenant-Id.

### 5.3. PromQL kiểm tra nhanh

Outbound attempts:

~~~promql
sum by (issuer_alias, resource_alias) (
  rate(oauth_introspection_http_attempts_total[5m])
)
~~~

Auth dependency unknown ratio:

~~~promql
sum(rate(oauth_token_verification_decisions_total{
  decision="dependency_unknown"
}[5m]))
/
clamp_min(
  sum(rate(oauth_token_verification_decisions_total[5m])),
  1
)
~~~

P99 AS attempt latency (nếu histogram được bật):

~~~promql
histogram_quantile(
  0.99,
  sum by (le, issuer_alias, region) (
    rate(oauth_introspection_http_duration_seconds_bucket[5m])
  )
)
~~~

Các truy vấn chỉ chạy nếu app đã instrument đúng metric names/labels/buckets. Không lấy trung bình p99 từng pod; aggregate histogram buckets trước.

### 5.4. Tracing

Span attributes an toàn có thể gồm issuer.alias, resource.alias, outcome, phase, attempt, cache.result, region và trace ID. Không capture Authorization header, POST form body, raw introspection JSON, Basic secret hoặc token fingerprints. Trace sampling không thay thế counters cho tổng số events.

## 6. Runbook: AS introspection timeout hoặc unavailable

### 6.1. Triệu chứng

- AS response/read timeout hoặc connect timeout tăng.
- RS final dependency_unknown tăng.
- HTTP 503/504 tăng ở protected API.
- Pool pending/inflight tăng, cache miss không thể online verify.
- AS HTTP QPS có thể tăng (retry storm) hoặc giảm (circuit breaker OPEN).

### 6.2. Triage

1. Xác định timeout ở pool acquire, DNS, TCP connect, TLS handshake, write, response headers, response body hay total operation.
2. Kiểm tra AS HTTP status thực tế: 429/500/502/503/504 khác socket timeout.
3. So RS outbound latency với AS handler latency bằng paired traces; không trừ p99 aggregates để suy network latency.
4. Kiểm tra DNS resolution, egress policy, proxy route, TLS cert chain và hostname verification.
5. Kiểm tra pool active/idle/pending, acquire timeout, leaked connections.
6. Kiểm tra AS DB/token-store/KMS pools và rate limiting.
7. Kiểm tra gateway/service mesh retries có nhân số AS attempts không.
8. Kiểm tra circuit breaker/bulkhead state và global retry budget.
9. Kiểm tra cache freshness và deny store availability.
10. Xác minh không có stale positive được chấp nhận trái policy.

### 6.3. Mitigation an toàn

- Giữ fail closed cho cache miss/expired entries khi không có trusted active result.
- Dùng fresh verified cache chỉ khi issuer/audience/exp còn hợp lệ và deny/revocation channel đủ trustworthy theo policy.
- Giảm concurrency hoặc áp bounded bulkhead/rate limit để bảo vệ AS.
- Dừng retry không hữu ích; giữ total deadline và backoff.
- Nếu một region mất cả AS và revoke channel, áp degraded-mode policy đã phê duyệt; có thể bypass cache/fail closed cho routes nhạy cảm.
- Khôi phục AS capacity/network bằng owner phù hợp; không tự đổi AS URL.
- Không tăng TTL positive hoặc cho phép stale-if-error chỉ để giảm 503 nếu chưa có security approval.

### 6.4. Không làm

- Không chuyển AS timeout thành active:false.
- Không negative-cache timeout/503 thành revoked token.
- Không tự chọn AS replica/issuer dựa trên token prefix.
- Không tắt TLS verification.
- Không tạo admin principal/fallback scope.
- Không gửi token sang public endpoint để thử xem có trả lời không.
- Không retry POST vô hạn ở cả app, gateway và service mesh.

### 6.5. Xác nhận phục hồi

- AS probe hợp lệ phản hồi trong budget.
- HTTP attempts/status và p95/p99 trở lại baseline.
- Pool pending/inflight giải phóng.
- Breaker HALF_OPEN chuyển CLOSED theo policy.
- Valid synthetic token qua; inactive/expired/wrong audience vẫn bị từ chối.
- Timeout không còn trong negative cache.
- Revoked synthetic token vẫn bị deny trên các RS/regions.
- Business side effects chỉ xảy ra sau successful authentication/authorization.

## 7. Runbook: 401 tăng đột ngột

### 7.1. Phân loại trước

Client-facing 401 có thể do:

- Không có Bearer header.
- Malformed Authorization header.
- AS trả active:false.
- Token expired/revoked/unknown.
- Wrong issuer/audience/token kind.
- Gateway tự reject.
- RS caller authentication error bị map nhầm thành user invalid token.

### 7.2. Các bước điều tra

1. So http 401 với oauth_introspection_response token_state=inactive.
2. So AS HTTP 401/403 ở outbound boundary với client HTTP 401 ở inbound boundary.
3. Kiểm tra issuer/resource aliases và rollout config.
4. Kiểm tra token expiry/clock skew và AS token lifecycle changes.
5. Kiểm tra client gửi access token đúng resource; không dùng ID token/refresh token làm Bearer access token.
6. Kiểm tra secret rotation nếu AS caller 401 tăng.
7. Kiểm tra audience validation và custom principal/authority mapper.
8. Kiểm tra gateway auth plugin/filter có chạy trước RS không.
9. Dùng synthetic known-valid/known-invalid tokens để xác định đúng/sai.
10. Không nới scope/issuer/audience checks để giảm tỷ lệ 401.

### 7.3. Khi inactive tăng nhưng AS healthy

Có thể là revoke/expiry event, client refresh loop, token spraying hoặc client sử dụng nhầm token. Điều tra client lifecycle và AS audit trong quyền truy cập được phép. Không suy đoán token nào bị revoke chỉ từ aggregate metrics.

## 8. Runbook: 403 tăng đột ngột

### 8.1. Tách scope denial khỏi domain denial

- **403 insufficient_scope:** token active nhưng không có scope yêu cầu.
- **Domain/tenant/object ACL denial:** token có scope nhưng user/client không có quyền với resource.
- **AS caller HTTP 403:** RS caller không được phép introspect token theo AS policy.
- **Gateway 403:** WAF/network/policy layer có thể chặn trước RS.

### 8.2. Điều tra

1. Kiểm tra origin của response bằng trace/route logs an toàn.
2. Kiểm tra required scope của route và mapping SCOPE_*.
3. Kiểm tra AS metadata scope delimiter/mapping contract.
4. Kiểm tra audience/resource và tenant context.
5. Kiểm tra domain ACL/policy deployment.
6. Kiểm tra private mapper có union authorities từ tokens khác nhau hay không.
7. Kiểm tra AS caller permissions tách khỏi user token authorization.
8. Dùng test token synthetic cho read/write scopes.
9. Không thêm ROLE_ADMIN hoặc quyền rộng hơn để workaround.

## 9. Runbook: AS HTTP 401/403 do RS caller credentials

Đây là lỗi tích hợp thường gặp sau secret rotation, client migration hoặc AS permission changes.

### 9.1. Triệu chứng

- Outbound introspection HTTP 401/403 tăng.
- Nhiều user tokens khác nhau đều fail trong cùng RS.
- AS logs nhận caller không hợp lệ/không có quyền.
- RS inbound 401/503 tăng tùy exception mapping.

### 9.2. Kiểm tra

1. Xác định service/resource alias và deployment version bị ảnh hưởng.
2. Kiểm tra credential version/secret reference qua secret manager metadata, không đọc/ghi raw secret vào ticket.
3. Xác minh client_id đúng AS registration và introspection permission.
4. Kiểm tra Basic auth encoding/form hoặc mTLS client identity.
5. Kiểm tra secret rotation overlap/grace period và pod rollout consistency.
6. Kiểm tra AS caller authorization theo resource/tenant.
7. Xác minh DNS/TLS/endpoint đúng AS.
8. Thử synthetic integration credential trong environment được phép.
9. Phối hợp IAM/AS owner cập nhật/rollback credential theo quy trình.
10. Theo dõi metrics để xác nhận caller errors về baseline.

### 9.3. Không làm

- Không paste client secret vào shell command history, chat hoặc logs.
- Không chia sẻ admin client credential giữa mọi RS nếu policy yêu cầu per-resource identity.
- Không retry vô hạn cùng credential sai.
- Không cache mọi user token thành inactive.
- Không bỏ introspection caller authentication.

### 9.4. Sau rotation

- Xác minh mọi pods dùng secret version dự kiến.
- Xác minh AS accept new credential và old credential được retire theo policy.
- Kiểm tra không có pods cũ giữ credential hết hạn.
- Kiểm tra traces/logs không in Authorization Basic header.
- Xác minh active và inactive token controls.
- Cập nhật secret rotation audit và ownership metadata.

## 10. Runbook: HTTP 429/5xx và retry storm

### 10.1. Phân biệt nguyên nhân

| Response | Khả năng | Hành động |
| --- | --- | --- |
| 429 | AS rate limit/quota | Kiểm tra Retry-After, caller/tenant budget |
| 500 | AS internal failure | AS logs/DB/KMS |
| 502 | Proxy/upstream connection | Gateway/network/AS |
| 503 | AS overload/maintenance/dependency | Capacity, breaker, bounded retry |
| 504 | Proxy/upstream timeout | Identify which hop timed out |

### 10.2. Triage retry amplification

1. So inbound auth requests/s và outbound AS attempts/s.
2. Đếm retries từ RS application, HTTP client, gateway và service mesh.
3. Kiểm tra retries có lặp requests đã trả active:false hay không.
4. Kiểm tra backoff/jitter và total deadline.
5. Kiểm tra retry budget/global concurrency.
6. Kiểm tra AS rate-limit identity; một caller shared secret có thể dồn quota.
7. Giảm retry amplification bằng config đã phê duyệt, không bằng fail open.

### 10.3. Retry classifier

| Kết quả | Retry? |
| --- | --- |
| HTTP 200 active:false | Không |
| HTTP 200 active:true hợp lệ | Không cần |
| Token thiếu scope/wrong audience/issuer/exp | Không |
| AS caller 401/403 | Không retry cùng credential |
| TLS certificate verification failure | Không retry mù |
| AS HTTP 429/502/503/504 | Có thể bounded/backoff/Retry-After |
| TCP connect/read timeout | Có thể bounded nếu policy cho phép |
| AS JSON malformed | Không retry mù; protocol incident |

### 10.4. Giới hạn deadline

Nếu authentication budget là 800ms, tổng pool wait + connect/TLS + attempts + backoffs + parse/validation phải nằm trong budget. Per-attempt timeout 800ms cộng ba retries không phải total deadline 800ms. Dừng retry khi inbound request hết thời gian; không để late response tạo principal sau timeout.

## 11. Runbook: connection pool, DNS, TLS và network

### 11.1. Pool acquire timeout

Triệu chứng: AS healthy nhưng RS không lấy được connection; pool_pending và acquire timeouts tăng.

Kiểm tra:

- Max connections, pending queue limit và acquire timeout.
- Requests có giữ response body/connection không?
- Retry có bắt đầu khi pool đã saturated không?
- Blocking calls có chiếm worker threads không?
- Có connection leak sau cancellation không?
- Pool có bị chia sẻ giữa AS issuers/resources không phù hợp?

Mitigation: giảm inflight concurrency, sửa resource leaks, tách bulkheads nếu cần, đặt bounded pending queue. Không chỉ tăng pool size mà không đánh giá AS capacity.

### 11.2. DNS/connection timeout

- Kiểm tra DNS resolver, TTL, service discovery, egress/network policy.
- Phân biệt NXDOMAIN/connection refused với TCP blackhole timeout.
- Kiểm tra AS hostname có đổi sau deployment không.
- Không dùng AS URL do request header/client truyền.
- Không fallback sang IP/HTTP endpoint chưa được xác thực và phê duyệt.

### 11.3. TLS failures

- Kiểm tra certificate chain, SAN/hostname, truststore, expiry, clock.
- Kiểm tra mTLS client certificate nếu RS caller dùng certificate auth.
- Xác minh certificate rotation overlap.
- Không tắt hostname verification hoặc trust-all.
- Không chuyển sang HTTP cleartext để test tạm trong production.

### 11.4. Response body/read timeout

HTTP 200 headers chưa đủ. RS phải nhận body hoàn chỉnh, parse JSON đúng schema và kiểm tra active Boolean. Partial JSON, content-type sai, body quá lớn hoặc connection close giữa chừng phải fail closed. Đặt response/body/overall deadlines phù hợp.

### 11.5. HTTP client cancellation

Khi client disconnect/outer deadline hết, transport nên giải phóng resource theo client contract. Kiểm tra pool metrics sau nhiều chu kỳ timeout/cancel. Không gọi subscribe fire-and-forget để xác thực rồi cho controller chạy trước khi có kết quả.

## 12. Runbook: cache freshness và stale positive

### 12.1. Các loại cache state

| State | Ý nghĩa | Quyết định |
| --- | --- | --- |
| Fresh positive | Metadata active:true được AS xác minh, TTL còn | Dùng theo policy, vẫn check request authorization |
| Fresh negative | AS đã xác nhận inactive | Deny theo policy |
| Trusted deny marker | Revocation state có ưu tiên | Deny |
| Expired positive | Freshness deadline đã qua | Không dùng làm bằng chứng active |
| Cache miss | Chưa có entry | Introspect AS |
| Cache error | Không đọc được cache | Online AS hoặc fail closed |
| Dependency timeout | Không có trusted kết luận mới | Không negative-cache |
| Stale write blocked | Active response cũ bị fence | Safety success |

### 12.2. Positive TTL

Nếu AS cung cấp exp đáng tin:

\[
TTL_{\mathrm{positive}}=
\max(0,\min(TTL_{\max},exp-now-skew)).
\]

Nếu metadata không có exp, dùng TTL hữu hạn theo AS–RS contract hoặc không positive-cache. Không refresh absolute TTL mỗi cache hit; attacker replay liên tục không được kéo dài token lifetime.

### 12.3. Khi AS down nhưng cache còn fresh

Chỉ dùng fresh positive entry nếu:

- Issuer/resource/tenant/caller context khớp.
- TTL chưa hết và không vượt exp.
- Trusted deny overlay hoạt động và đủ fresh.
- Revocation event channel không vượt lag/gap threshold.
- Không có policy yêu cầu online revalidation cho route nhạy cảm.
- Metadata scope/audience/holder binding đúng contract.

Nếu một trong các điều kiện này không đảm bảo, bypass cache/revalidate hoặc fail closed theo degraded-mode policy.

### 12.4. Khi cache stale hoặc event channel lag

Không chấp nhận stale positive để giữ availability. Cần đo consumer_lag, deny store availability, expired positive rejects, stale writes blocked và synthetic stable-deny. Cache hit ratio cao không chứng minh revocation correctness.

### 12.5. Timeout không phải negative cache

Sai:

~~~text
catch TimeoutException:
    cache[token] = active:false
~~~

Đúng: lưu dependency failure riêng nếu cần circuit/short-lived operational backoff, nhưng không thay đổi authoritative token state. Sau AS recovery, token hợp lệ phải có cơ hội được introspect lại.

## 13. Runbook: revocation không lan truyền hoặc revoked token vẫn được ALLOW

Đây là **security incident** nếu vượt revoke-to-deny requirement.

### 13.1. Triage

1. Xác minh AS đã commit revoke authoritative hay chưa.
2. Ghi thời điểm commit bằng nguồn clock tin cậy.
3. Kiểm tra outbox publish, event bus offsets, consumer group lag và gaps.
4. Kiểm tra deny marker được durably apply chưa.
5. Kiểm tra L1/L2 cache và gateway/CDN/service caches.
6. Kiểm tra in-flight introspection trả active:true cũ sau revoke.
7. Kiểm tra conditional cache write/generation fence.
8. Probe từng RS/region/route được bảo vệ bằng synthetic revoked token.
9. Xác định first deny và stable deny; first deny không đồng nghĩa stable deny.
10. Preserve audit/traces an toàn; không copy raw token.

### 13.2. Deny-wins invariant

~~~mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant AS as Authorization Server
    participant EV as Revocation Consumer
    participant K as Cache

    RS->>AS: Introspect T (in-flight)
    Note over AS: Commit revoke(T)
    AS->>EV: Publish trusted revoke event
    EV->>K: Apply deny marker/generation
    AS-->>RS: Old active=true response arrives
    RS->>K: Conditional cache write
    K-->>RS: Rejected: newer deny generation
    RS-->>RS: Do not authenticate T
~~~

Chỉ evict cache không đủ nếu old response có thể write lại. Cần deny marker/version/generation và atomic conditional writes theo kiến trúc.

### 13.3. Mitigation

- Khoanh vùng RS/region/route có stale allow.
- Bypass unsafe positive cache hoặc disable cache path theo change đã phê duyệt.
- Fail closed khi deny store/event channel không đáng tin.
- Khôi phục event consumers/Redis consistency.
- Không xóa revoke events hoặc reset offsets tùy tiện.
- Không hạ TTL/deny policy mà không hiểu impact; TTL thấp hơn có thể giúp nhưng không thay thế authoritative revoke path.
- Nếu token leak, phối hợp AS/security revoke token/grant và incident response theo chính sách.

### 13.4. Recovery validation

- Synthetic revoked token bị deny ở mọi RS path/region.
- Token mới hợp lệ vẫn hoạt động.
- Old active responses không tái tạo cache entry.
- Consumer lag/gap về baseline.
- Deny marker tồn tại theo required retention.
- Stable deny latency đáp ứng security SLO.
- Không có business side effect sau revoke.

## 14. Runbook: issuer, audience, scope và tenant mismatch

### 14.1. Wrong issuer

Opaque token không tự cung cấp issuer claim đáng tin để RS parse từ token string. Issuer/AS endpoint phải đến từ trusted configuration/route context. Không fan-out token tới nhiều AS để tìm nơi nhận.

### 14.2. Wrong audience/resource

AS có thể trả active:true cho token hợp lệ của Billing. Orders RS không được chấp nhận chỉ vì active true. Kiểm tra aud/resource indicator theo AS–RS contract. Không union audiences.

### 14.3. Scope mapping

Spring thường ánh xạ scopes thành authorities như SCOPE_orders.read tùy introspector/config. Kiểm tra:

- AS trả scope metadata theo contract.
- Custom authorities converter parse đúng delimiter.
- Route yêu cầu đúng scope và HTTP method.
- Scope read không tự bao gồm write/admin.
- Không lấy authorities từ token khác trong batch/single-flight.

### 14.4. Tenant isolation

- Tenant context lấy từ verified identity/registry, không raw client header.
- Cache keys tách tenant/resource/issuer/caller context.
- Không reuse cached principal của tenant Alpha cho Beta.
- Object-level ACL vẫn cần sau scope gate.
- Per-tenant rate limiting dùng trusted identity/tier.
- Cross-tenant synthetic tests là bắt buộc khi có multi-tenant.

### 14.5. Khi policy deployment gây deny spike

So sánh version/policy rollout, synthetic known-good/known-bad tokens và route-level decisions. Rollback policy có thể hợp lý nếu deployment sai, nhưng phải giữ audience/tenant/least-privilege invariants.

## 15. Runbook: Spring Security Servlet / MVC

### 15.1. Kiểm tra filter chain

Opaque bearer authentication diễn ra trong Spring Security filter chain trước controller. Vì vậy lỗi introspection thường không đi qua @ControllerAdvice như business exceptions. Xác minh đúng SecurityFilterChain, AuthenticationEntryPoint, AccessDeniedHandler và exception translation.

### 15.2. Kiểm tra bean wiring

- OpaqueTokenIntrospector đúng AS endpoint.
- RS caller authentication đúng (Basic/mTLS/custom client auth).
- Custom RestOperations/HTTP client timeout và TLS trust đúng.
- Cache decorator không biến dependency error thành inactive.
- Authority converter map scopes đúng.
- Audience/issuer validator được gắn đúng nơi.
- Không circular bean injection hoặc double instrumentation/retry.

### 15.3. Test thật qua filter chain

MockMvc/WebTestClient cần gửi Bearer token synthetic qua actual security filter chain và mock AS HTTP endpoint. Spring Security Test helper opaqueToken() tạo authentication giả cho authorization tests; nó **không chứng minh** outbound introspection, AS caller auth hay timeout behavior.

### 15.4. Mapping 401 vs 503

Một invalid Bearer token thường là 401. AS dependency timeout có thể cần 503/504 theo API contract, nhưng Spring default handling không tự bảo đảm mapping đó. Nếu cần phân biệt, custom typed exception + entry point/filter-chain handler và integration tests là cần thiết. Dù status nào, không tạo principal khi chưa verify.

### 15.5. Controller/service boundaries

Controller nhận Authentication/principal đã được Spring xác minh. Business service thực hiện tenant/object ACL riêng. Không truyền raw bearer token qua nhiều service nếu không cần.

## 16. Runbook: Spring WebFlux

### 16.1. Kiểm tra reactive introspector

- ReactiveOpaqueTokenIntrospector có đúng issuer/endpoint/caller credentials?
- WebClient connector có pool/connect/response/body/total timeouts?
- Mono.timeout có outer deadline không?
- Retry operator có per-attempt và total budget đúng thứ tự?
- Cancellation có propagate và giải phóng resource?
- Không block() trên Netty event loop.
- Không dùng Mono.cache() vô hạn cho positive auth results.
- Mono.empty() không được coi là active principal.

### 16.2. Reactive error classification

Outer timeout có thể khiến upstream thấy cancellation; đừng phân loại mọi SignalType.CANCEL là client disconnect. Phải ghi timeout ở boundary biết nguyên nhân. doFinally timer nên đo mỗi subscription, không đo thời điểm tạo Mono.

### 16.3. Diagnostics

Dùng StepVerifier virtual time cho retry/timeout operators, và mock HTTP server cho transport behavior. Virtual time không chứng minh TCP/TLS/connection pool timeout. Cần real HTTP integration/network fault test trong môi trường kiểm soát.

## 17. Runbook: Gateway và client behavior

### 17.1. Status mapping

| Status | Ý nghĩa client nên hiểu |
| --- | --- |
| 401 + invalid_token | Bearer credential thiếu/invalid/inactive/expired theo contract |
| 403 + insufficient_scope | Token authenticated nhưng scope không đủ |
| 403/404 domain | Không có quyền với object/tenant hoặc resource không được tiết lộ |
| 429 | Rate limit; xử lý retry theo contract |
| 503/504 | Dependency/service deadline; retry có điều kiện và idempotency |
| 502 | Gateway/upstream path failure |

Đừng để AS caller 401 bị proxy thành user invalid_token mà không có diagnostics. Cũng không redirect mọi API dependency error về login page.

### 17.2. Client retry loop

- 401 invalid token: client có thể refresh/re-auth theo lifecycle; tránh loop khi refresh không giúp.
- 403 insufficient scope: không retry cùng token liên tục.
- 429: tôn trọng rate limit/Retry-After.
- 503/504: retry có bounded exponential backoff/jitter và idempotency cho write operations.
- Không retry unsafe POST vô hạn khi outcome chưa rõ.
- Không gửi refresh token đến Resource Server.

### 17.3. Gateway deadlines

Gateway deadline nên dài hơn RS auth budget + business work + network margin. Nếu gateway timeout trước RS, client có thể nhận 504 trong khi RS còn xử lý; trace correlation giúp tìm boundary. Cancel downstream work khi request đã hết hạn nếu transport hỗ trợ.

## 18. Runbook: suspected token leakage hoặc bearer misuse

### 18.1. Dấu hiệu

- Cùng token reference (chỉ trong protected incident system) xuất hiện từ nhiều client/network locations bất thường.
- Token spray hoặc replay spikes.
- Raw token phát hiện trong logs/traces/CI artifacts.
- AS audit có client/scope/resource không phù hợp.
- Sender-constrained proof replay/mismatch.
- Unexpected tenant/object access.

### 18.2. Phản ứng

1. Xác nhận evidence qua authorized security telemetry; không paste token vào chat.
2. Xác định token/grant/client và resources bị ảnh hưởng bằng safe AS-managed reference.
3. Phối hợp AS/IAM owner revoke token hoặc grant theo policy.
4. Đánh giá refresh token/client secret exposure riêng.
5. Kiểm tra log/trace/exporter/proxy sources và retention/ACL.
6. Chặn đường leak và rotate affected secrets/keys theo incident plan.
7. Probe revocation propagation/stable deny.
8. Kiểm tra sender binding/replay controls nếu DPoP/mTLS.
9. Xác định data access/side effects trong incident window.
10. Preserve evidence và follow privacy/legal notification requirements của tổ chức.

### 18.3. Không làm

- Không in token để xác định token nào.
- Không gửi token đến jwt.io/online decoder/public sites.
- Không lưu token vào ticket, screenshot, terminal transcript hoặc Prometheus label.
- Không giả định opaque token không nhạy cảm vì không đọc được claims.

## 19. Capacity và performance operations

### 19.1. Các số đo cần ghép

- Inbound auth requests/s.
- AS HTTP attempts/s (kể cả retries).
- Cache miss/hit/fresh-positive/deny ratio.
- AS tokens examined/s và token store DB lookups/s nếu AS cung cấp.
- Auth gate p50/p95/p99.
- AS HTTP attempt p50/p95/p99.
- Pool pending/inflight/connection counts.
- Retry attempts, exhausted budgets và breaker state.
- Revocation event lag và stable deny p95/p99.
- CPU, memory, GC, thread/event-loop saturation.

### 19.2. Capacity triage

Nếu AS HTTP attempts tăng:

1. Kiểm tra token reuse/cache hit ratio.
2. Kiểm tra cache key/TTL changes hoặc deployment cache flush.
3. Kiểm tra N+1 introspection trong business loops.
4. Kiểm tra retries ở app/gateway/mesh.
5. Kiểm tra single-flight có đúng key/context không.
6. Kiểm tra token churn/client refresh behavior.
7. So AS DB lookups; HTTP QPS giảm không nhất thiết giảm token-store work.

### 19.3. Capacity mitigation

- Bounded concurrency/bulkhead.
- Keep-alive/connection reuse và HTTP/2 khi hỗ trợ.
- Single-flight cho cùng token/context.
- Cache positive fresh với TTL ≤ exp và revoke policy.
- Negative-cache chỉ trusted inactive theo policy.
- Rate limits cho invalid-token spraying.
- Tách issuer/resource pools nếu cần.
- Tune AS DB/token store index/shards theo owner.
- Giữ total deadline và retry budget.

Không dùng unlimited pool, unlimited queue, stale positive cache hoặc fail-open để tăng capacity.

## 20. Các lệnh kiểm tra vận hành — chỉ dùng dữ liệu synthetic

Các lệnh dưới đây là mẫu minh họa; thay alias/namespace theo môi trường được ủy quyền. Không paste live token/secret vào shell history. Ưu tiên dashboards và metrics endpoint được bảo vệ.

### 20.1. Kiểm tra pod/service health (Kubernetes ví dụ)

~~~bash
kubectl get pods -n synthetic-orders -l app=orders-api
kubectl get endpoints -n synthetic-orders orders-api
kubectl describe deployment -n synthetic-orders orders-api
~~~

Không dump toàn bộ environment variables hoặc Secrets vào output/ticket.

### 20.2. Kiểm tra metrics endpoint được bảo vệ

~~~bash
curl --fail --silent --show-error \
  https://orders-metrics.internal.example/actuator/prometheus \
  -o /tmp/orders-metrics.txt
~~~

Ví dụ giả lập; endpoint phải nằm sau network/identity controls. File output có thể chứa topology/operational data, không tự động public hoặc upload vào chat. Xóa artifact theo retention policy sau điều tra.

### 20.3. Kiểm tra DNS/TLS

~~~bash
nslookup auth.example
openssl s_client -connect auth.example:443 -servername auth.example -verify_return_error
~~~

Chỉ kiểm tra hostname AS đã được cấu hình tin cậy. Không dùng lệnh này để chấp nhận certificate không hợp lệ; verify_return_error giúp báo lỗi verification. Output certificate chain/hostname có thể chia sẻ nếu đã kiểm tra không chứa sensitive details.

### 20.4. Kiểm tra Prometheus series

~~~promql
sum by (issuer_alias, region, outcome) (
  rate(oauth_introspection_http_attempts_total[5m])
)
~~~

~~~promql
sum by (resource_alias, decision) (
  rate(oauth_token_verification_decisions_total[5m])
)
~~~

~~~promql
max by (issuer_alias, region) (
  oauth_revocation_consumer_lag_seconds
)
~~~

Chỉ hoạt động nếu custom meters được đăng ký đúng; metric absence có thể là instrumentation/scrape issue, không phải zero errors.

## 21. Kế hoạch recovery và exit criteria

Một incident chỉ được chuyển sang monitoring/recovery khi:

### 21.1. Functional validation

- Known-valid synthetic token: active, issuer/audience/scope/exp đúng → route có thể thành công.
- Known-inactive synthetic token → 401 invalid token theo contract.
- Wrong audience → deny.
- Expired token → deny.
- Insufficient scope → 403 insufficient_scope.
- Wrong tenant/object ACL → deny.
- AS caller credential error được phân loại riêng.
- AS timeout + cache miss → fail closed.
- No principal/business side effect khi authentication chưa thành công.

### 21.2. Revocation validation

- Synthetic token T được AS revoke.
- Trusted event/deny marker được áp.
- Mọi RS/region/path liên quan deny trong security SLO.
- Late active:true response không tái cache.
- Cache namespace/consumer lag đáng tin.
- Không có stale allow violations.

### 21.3. Resilience validation

- AS p95/p99 trở lại budget.
- HTTP pool pending/inflight giảm về baseline.
- Retry amplification trở lại bình thường.
- Circuit breaker CLOSED theo policy.
- Redis/event channel phục hồi.
- Không còn orphaned futures/connections.
- Client không còn refresh/retry loop.

### 21.4. Operational validation

- Alerts được clear theo evidence, không silence chỉ để dashboard xanh.
- Logs/traces/metrics không chứa raw credentials.
- Runbook và owners được cập nhật nếu root cause mới.
- Regression tests được giao/đính kèm ticket.
- Change/rollback record được lưu.
- Incident Commander xác nhận kết thúc.

## 22. Mẫu incident timeline và evidence

### 22.1. Timeline

| Thời điểm | Sự kiện | Evidence |
| --- | --- | --- |
| T0 | Alert fired | Metric/alert name, region |
| T1 | Incident declared | Severity, IC, owners |
| T2 | Boundary identified | RS/AS/network/cache |
| T3 | Mitigation applied | Change ID, approver |
| T4 | Synthetic validation | Safe test IDs, outcomes |
| T5 | Recovery observed | p95/p99, errors, deny lag |
| T6 | Incident closed | IC decision, follow-up owners |

### 22.2. Evidence nên giữ

- Trace IDs/request IDs đã redacted.
- Deployment/secret version aliases (không secret values).
- AS status class và timeout phase.
- Auth decision categories.
- Pool/cache/event lag metrics.
- Synthetic probe results.
- Change/rollback references.
- Timeline và scope/blast radius.

### 22.3. Evidence không được giữ trong ticket thường

- Raw Authorization headers.
- Access/refresh tokens.
- Basic auth client secret.
- Full introspection JSON có subject/PII.
- Token HMAC fingerprints không có ACL/retention policy.
- Private keys/cert private material.
- Dump tất cả environment variables.

## 23. Mẫu thông báo incident an toàn

### 23.1. Internal status update

~~~text
Service: Orders Resource Server
Impact: Protected API authentication failures in region-b
Observed: AS introspection response timeouts and elevated fail-closed decisions
Security posture: Requests without trusted token state are denied
Mitigation: Bounded concurrency applied; AS/network investigation ongoing
Next update: <time>
Sensitive credentials/tokens: Not included
~~~

### 23.2. Recovery update

~~~text
Service: Orders Resource Server
Status: Recovery validation in progress
Verified: Known-valid and known-invalid synthetic token controls
Revocation: Synthetic revoked token denied across intended paths
Dependency: AS latency and connection pool returned within operating budget
Remaining: Monitor error budget and complete post-incident review
~~~

Đây là mẫu nội bộ synthetic; điều chỉnh theo communications policy. Không công bố topology/issuer details ra ngoài nếu không cần.

## 24. Post-incident review

Một review tốt trả lời:

1. Trigger đầu tiên là gì?
2. Boundary nào thực sự lỗi?
3. Vì sao alert/dashboard không định vị được nhanh hơn?
4. Có nhầm active:false với AS error hay ngược lại không?
5. Fail closed có hoạt động?
6. Có principal hoặc side effect nào được tạo khi chưa verified?
7. Cache freshness/deny overlay có đáp ứng revocation SLO?
8. Có retry amplification/circuit/pool issue?
9. Có issuer/audience/tenant/scope isolation regression?
10. Có credential/token leakage trong telemetry?
11. Mitigation có tạo risk khác không?
12. Regression tests/owners/deadlines là gì?

### 24.1. Corrective action examples

- Thêm metric phân biệt AS caller 401 với client invalid_token 401.
- Thêm pool acquire timeout/phase classification.
- Thêm deny-wins fencing cho late introspection response.
- Thêm synthetic revoke-to-stable-deny probes.
- Sửa custom authorities converter/scope mapping.
- Bounded retries/global deadline.
- Sửa cache key issuer/resource/tenant context.
- Thêm secret rotation overlap/test.
- Redact HTTP body/headers ở proxy/OTel.
- Thêm gateway-to-RS deadline alignment.
- Loại N+1 introspection trong business loops.
- Thêm per-tenant bulkheads theo trusted identity.

## 25. Checklist vận hành Resource Server

### Trước incident

- [ ] Biết AS endpoint và issuer alias từ trusted config.
- [ ] Biết RS caller identity/auth method.
- [ ] Có owner AS/IAM/RS/Platform/Security.
- [ ] Có dashboard inbound decisions và outbound AS attempts.
- [ ] Có p95/p99 auth gate và AS HTTP metrics.
- [ ] Có pool/DNS/TLS/read timeout telemetry.
- [ ] Có retry/breaker/bulkhead metrics.
- [ ] Có cache freshness/deny marker metrics.
- [ ] Có revocation lag và stable-deny probes.
- [ ] Có synthetic valid/inactive/wrong-audience/expired/scope test tokens.
- [ ] Có documented 401/403/503/504 contract.
- [ ] Có secret rotation runbook.
- [ ] Có credential/token redaction tests.
- [ ] Có rollback/change approvals và on-call owners.

### Khi incident

- [ ] Xác định scope, region, route, deployment và time window.
- [ ] Phân biệt inbound client 401 với outbound AS caller 401.
- [ ] Phân biệt active:false với timeout/5xx.
- [ ] Phân biệt insufficient_scope với domain ACL 403.
- [ ] Xác định pool/DNS/TCP/TLS/read/total deadline phase.
- [ ] Kiểm tra retry amplification và breaker state.
- [ ] Kiểm tra cache freshness, Redis và revocation event lag.
- [ ] Xác nhận fail closed khi không có trusted result.
- [ ] Không paste raw tokens/secrets vào incident artifacts.
- [ ] Chỉ áp mitigation đã được owner/IC phê duyệt.
- [ ] Không disable TLS/auth/audience/scope checks.
- [ ] Kiểm tra side effects không xảy ra trước authorization.

### Trước khi đóng incident

- [ ] Known-valid synthetic token được chấp nhận đúng policy.
- [ ] Known-invalid/inactive token bị deny.
- [ ] Wrong audience/expired token bị deny.
- [ ] Scope thiếu trả đúng authorization semantics.
- [ ] Tenant/object ACL vẫn hoạt động.
- [ ] AS outage/cache miss vẫn fail closed.
- [ ] Revoked synthetic token bị deny trên mọi RS/region.
- [ ] Late active response không tái cache.
- [ ] AS/Redis/event bus và connection pool phục hồi.
- [ ] Retry/breaker/dependency unknown về baseline.
- [ ] Telemetry không lộ token/secret/PII.
- [ ] Regression actions có owner và deadline.
- [ ] IC xác nhận recovery và monitoring handoff.

## 26. Kết luận

**Runbook Resource Server** phải giúp đội vận hành phân biệt **token invalid**, **authorization denied** và **không thể xác minh do dependency failure**. Với opaque access token, RFC 7662 introspection là một trust boundary quan trọng; AS HTTP 200 active:false, AS caller HTTP 401, read timeout, wrong audience và insufficient scope có ý nghĩa khác nhau và cần quy trình xử lý riêng.

Trong sự cố, giữ nguyên các bất biến: **không có trusted token state thì không tạo principal; không có đúng audience/scope/tenant thì không cho truy cập; deny marker/revocation thắng stale positive; retries/deadlines/queues có giới hạn; raw tokens và secrets không xuất hiện trong telemetry**. Khôi phục chỉ được coi là hoàn tất sau khi synthetic valid/invalid controls, revoke-to-stable-deny, pool/AS health và business side-effect checks đều đạt.

### Tài liệu tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth roles, clients, scopes and access tokens.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer authentication, invalid_token, insufficient_scope.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token and grant revocation.
- **RFC 7662 — OAuth 2.0 Token Introspection:** protected endpoint, active and optional token metadata.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience targeting.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegated/downstream tokens.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS-bound tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender proof and replay prevention.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth security hardening.
- **RFC 9110 — HTTP Semantics:** HTTP status codes, retry and timeout behavior.
- **Spring Security Reference — OAuth 2.0 Resource Server Opaque Tokens:** OpaqueTokenIntrospector, authentication and authorities.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** ReactiveOpaqueTokenIntrospector.
- **Spring Security Test Reference — MockMvc/WebTestClient and opaqueToken():** test authentication vs real introspection.
- **Spring Boot Reference — Actuator and Micrometer:** metrics and protected operational endpoints.
- **Micrometer Reference — Counters, Timers, Gauges and Histograms:** application telemetry.
- **Prometheus Documentation — Instrumentation, PromQL and Alerting:** counters, histograms and alerts.
- **OpenTelemetry Specification — Traces, Metrics, Context Propagation:** distributed diagnostics and safe attributes.
- **Project Reactor Reference — Timeout, Retry and Cancellation:** reactive request lifecycle.
- **Redis Documentation — Expiration, Eviction and Replication:** cache freshness and deny markers.
- **Apache Kafka Documentation — Consumer Groups and Offsets:** revocation event delivery/lag.
- **OWASP API Security Top 10:** authentication, authorization and resource consumption.
- **OWASP Logging Cheat Sheet:** prevent credential/PII leakage.
- **OWASP Secrets Management Cheat Sheet:** caller credentials and key rotation.
