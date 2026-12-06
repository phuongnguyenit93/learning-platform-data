# Checklist vận hành opaque access token

> **Chương:** Tổng kết opaque token  
> **Bài học:** Checklist vận hành  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Chuẩn hóa việc đưa OAuth 2.0 opaque access token vào production và vận hành an toàn trong suốt vòng đời. Checklist bao phủ Authorization Server, OAuth Client, Resource Server, introspection, scope, audience, expiration, revocation, caching, resilience, observability, incident response, deployment và kiểm tra định kỳ.

Opaque access token thường là reference tới trạng thái được Authorization Server quản lý. Resource Server xác minh token qua endpoint introspection, sau đó áp dụng policy audience, scope và domain authorization. Kiến trúc này tập trung trạng thái token nhưng đưa Authorization Server và network vào đường xác minh request.

Vận hành tốt phải giữ được ba thuộc tính cùng lúc:

1. **Đúng trust:** token được xác minh bởi đúng issuer/AS, đúng resource và đúng profile.
2. **Đúng freshness:** trạng thái active, expiration và revocation không cũ hơn giới hạn rủi ro đã chấp thuận.
3. **Đúng failure behavior:** khi không thể xác minh, hệ thống không tự tạo principal hoặc mở quyền.

Checklist dưới đây dùng để chuẩn bị go-live, kiểm tra sau thay đổi và rà soát định kỳ. Các ngưỡng latency, cache TTL, revoke lag, availability và capacity phải lấy từ SLO/threat model của hệ thống; không có một con số mặc định đúng cho mọi môi trường.

## 1. Nguyên tắc vận hành

~~~mermaid
flowchart TD
    C[OAuth Client] -->|Client authentication and token request| AS[Authorization Server]
    AS -->|Opaque access token| C
    C -->|Bearer over TLS| RS[Resource Server]
    RS -->|Authenticated introspection request| AS
    AS -->|Active state and profile metadata| RS
    RS --> V{Profile, audience, expiry, scope valid?}
    V -->|No| D[Deny request]
    V -->|Yes| A[Domain authorization]
    A -->|Allowed| OK[Execute API operation]
    A -->|Denied| D
~~~

- Opaque token không tự động an toàn hơn JWT. Security phụ thuộc token entropy, transport, storage, caller authentication, validation và authorization.
- Client coi mọi access token là credential opaque; không decode, log hoặc gửi token qua URL.
- Resource Server chỉ tin introspection response từ Authorization Server đã cấu hình và xác thực caller của chính nó.
- active=true là điều kiện cần, chưa đủ. RS còn phải kiểm audience, expiration, token profile, scope và domain permissions.
- Không fallback từ opaque introspection sang JWT validation hoặc ngược lại khi path đã chọn gặp lỗi.
- Không biến timeout/HTTP 5xx thành active=false. Đó là trạng thái không xác minh được.
- Cache chỉ được giữ verified state trong freshness budget được phê duyệt.
- Token bị revoke không có nghĩa mọi replica đã nhận trạng thái mới ngay lập tức; phải đo propagation và cache lag.
- Không log raw token, bearer token, refresh token, client secret hoặc raw introspection body.
- Mọi thay đổi token profile, scope, audience, caller credentials, cache policy và AS endpoint đều là security-relevant change.

## 2. Bản đồ hệ thống và người chịu trách nhiệm

Trước production, lập inventory có owner cho từng thành phần:

| Thành phần | Owner cần xác định | Trách nhiệm chính |
|---|---|---|
| Authorization Server | Identity/security platform | Issuer, token issuance, introspection, revocation, Client registry |
| Resource Server | API/service team | Bearer extraction, introspection, token validation, authorization |
| OAuth Client | Workload/application owner | Client credential, token acquisition/cache, rotation |
| Database | Data/platform operations | Authorization state, backup, restore, replication, retention |
| Secret manager/KMS | Security/platform operations | Secret, certificate, encryption key lifecycle |
| Network/TLS | Platform/network team | Routing, DNS, egress, trust roots, mTLS |
| Observability | SRE/platform | Metrics, logs, traces, alerts, dashboards |
| Risk/policy owner | Product/security owner | Scope, audience, revoke budget, degraded behavior |
| Incident commander | On-call rotation | Triage, containment, communication, recovery |

### 2.1. Tài liệu bắt buộc

- [ ] Sơ đồ AS, Clients, RS, gateways, databases, caches và network zones.
- [ ] Danh sách issuer, introspection URI, revocation URI và metadata endpoint.
- [ ] Danh sách OAuth Clients, owner, grant type, resource audience và scopes.
- [ ] Danh sách Resource Server callers được phép introspect.
- [ ] Token profile version và AS–RS contract version.
- [ ] Data classification cho claims/introspection metadata.
- [ ] SLO, error budget, revoke-lag budget và dependency budget.
- [ ] Runbook, escalation path, backup/restore và rollback plan.
- [ ] ADR ghi lý do dùng opaque token cùng các alternatives đã đánh giá.

Không lưu raw tokens trong inventory, ADR, ticket hoặc runbook.

## 3. Authorization Server readiness

AS là authority cho token issuance và active state. Nếu AS không sẵn sàng, RS có thể không xác minh được token mới hoặc cache miss.

### 3.1. Issuer và endpoint

- [ ] Issuer là canonical URL ổn định và dùng HTTPS trong production.
- [ ] Issuer không được suy ra từ untrusted Host hoặc forwarded headers.
- [ ] Token endpoint, introspection endpoint và revocation endpoint có URL chính xác.
- [ ] Discovery metadata, nếu bật, công bố đúng issuer và endpoint URLs.
- [ ] DNS, certificate, routing và failover đã được kiểm thử từ từng RS network zone.
- [ ] Endpoint management/health được expose theo policy riêng.
- [ ] Không cho Client tự chọn introspection URL hoặc issuer tùy ý.

### 3.2. Introspection endpoint

- [ ] Endpoint chỉ nhận request từ approved workloads/clients.
- [ ] Caller authentication bắt buộc và có least privilege.
- [ ] Caller identity của từng RS có owner và credential riêng.
- [ ] Request dùng HTTPS; kiểm certificate chain và hostname.
- [ ] Content type và request size được giới hạn.
- [ ] Rate limit/quota chống token probing và unique-token spray.
- [ ] Response chỉ chứa metadata RS thực sự cần.
- [ ] Unauthorized caller được phân biệt với token inactive.
- [ ] Introspection response không bị ghi vào access log hoặc APM body capture.

### 3.3. Availability và capacity

- [ ] AS có replicas/HA phù hợp SLO.
- [ ] Introspection workload được capacity-plan riêng với token issuance.
- [ ] Database connection pool và query latency được theo dõi.
- [ ] Autoscaling có metric phù hợp, không chỉ dựa CPU.
- [ ] Load test có warm cache, cold cache, burst và unique-token spray.
- [ ] AS overload trả lỗi có kiểm soát; không queue vô hạn.
- [ ] Circuit breaker/load shedding không làm sai token semantics.
- [ ] DR region và dependency failover đã diễn tập.

Token issuance thường xảy ra lúc login/refresh; introspection có thể xảy ra trên nhiều API requests. Không lấy token endpoint QPS làm đại diện cho introspection capacity.

## 4. OAuth Client registration và lifecycle

Mỗi Client là một security identity. Registration phải giới hạn rõ nó được phép làm gì.

### 4.1. Registration

- [ ] Client ID ổn định, không chứa PII.
- [ ] Owner, business purpose, environment và contact được ghi nhận.
- [ ] Grant types chỉ gồm loại Client thực sự cần.
- [ ] Allowed scopes là allowlist tối thiểu.
- [ ] Resource/audience được giới hạn theo API đích.
- [ ] Client authentication method phù hợp threat model.
- [ ] Redirect URI exact-match và PKCE được áp dụng nếu là Authorization Code public Client.
- [ ] Client bị disable khi workload nghỉ hoặc owner không còn xác nhận.
- [ ] Không dùng chung một Client ID/secret cho mọi microservices.

### 4.2. Client credentials

- [ ] Client secret có entropy cao và được tạo bằng nguồn ngẫu nhiên an toàn.
- [ ] Secret lưu trong secret manager hoặc workload identity provider.
- [ ] AS chỉ lưu verifier/hash theo cơ chế phù hợp.
- [ ] Secret không nằm trong source code, image, ConfigMap, command history hoặc CI output.
- [ ] Có ngày tạo, rotation deadline và owner.
- [ ] Có quy trình rotate credential với overlap có giới hạn nếu AS hỗ trợ.
- [ ] Credential cũ bị revoke sau khi rollout hoàn tất.
- [ ] Client authentication failures có metric/alert.

Với workload có khả năng dùng private_key_jwt hoặc mTLS, đánh giá phương thức đó thay cho shared client secret. Không coi private network là bằng chứng xác thực Client.

### 4.3. Token acquisition ở Client

- [ ] Client chỉ gọi token endpoint qua TLS.
- [ ] Client gửi đúng grant type và requested scopes.
- [ ] Client lưu access token trong memory/secure storage theo threat model.
- [ ] Client sử dụng expires_in hoặc metadata response được tin cậy để tính thời điểm refresh.
- [ ] Refresh/acquisition có safety margin và jitter.
- [ ] Concurrent refresh được coalesce để tránh token endpoint storm.
- [ ] Retry có giới hạn và phân biệt transient error với invalid_client/invalid_scope.
- [ ] Token không nằm trong URL, log, crash dump hoặc analytics.
- [ ] Access token chỉ được gửi tới resource/audience được cấp.
- [ ] Refresh token, nếu grant cấp, chỉ gửi tới AS token endpoint.

## 5. Token profile và policy

AS–RS contract phải định nghĩa metadata nào là bắt buộc, kiểu dữ liệu nào được chấp nhận và behavior khi thiếu field.

### 5.1. Profile tối thiểu

| Field/policy | Câu hỏi cần trả lời |
|---|---|
| active | AS xác nhận token còn active không? |
| iss/AS identity | Token được phát hành bởi authority nào? |
| aud | Token dành cho Resource Server/resource nào? |
| exp | Token hết hạn khi nào? |
| scope | Token được cấp những grants nào? |
| client_id | Client nào xin token? |
| sub | Subject đại diện user, workload hay principal nào? |
| token class | Access token hay một loại credential khác? |
| tenant/context | Có metadata tenant nào cần kiểm tra thêm không? |
| sender constraint | Có yêu cầu DPoP/mTLS proof không? |

RFC 7662 định nghĩa introspection response và active flag; không bắt buộc mọi AS trả mọi custom field cho mọi profile. Nếu RS cần aud, exp, tenant hoặc token class, hợp đồng AS–RS phải quy định explicit.

### 5.2. Profile acceptance

- [ ] Token class được xác định là access token.
- [ ] Missing active, active sai kiểu hoặc active=false bị reject.
- [ ] Required audience thiếu/sai kiểu bị reject.
- [ ] Wrong audience bị reject.
- [ ] Required exp thiếu/sai kiểu hoặc đã hết hạn bị reject.
- [ ] Scope được parse theo contract, không tự đoán delimiter.
- [ ] Subject/client semantics rõ cho từng grant.
- [ ] Unknown critical metadata không được diễn giải theo permissive default.
- [ ] Issuer/resource/profile version nằm trong trusted configuration.
- [ ] Token format chỉ là routing hint theo AS contract; Client không chọn validator.

### 5.3. Scope

- [ ] Scope có naming convention và owner.
- [ ] Mỗi scope gắn với action/resource cụ thể.
- [ ] Client chỉ xin scope đã đăng ký.
- [ ] RS dùng exact matching.
- [ ] AND/OR semantics của nhiều scopes được document.
- [ ] Scope read không tự bao gồm write/admin.
- [ ] Không dùng prefix matching tùy tiện.
- [ ] Không union authorities từ nhiều tokens hoặc cached principals.
- [ ] Scope changes có backward compatibility và regression tests.

### 5.4. Audience/resource

- [ ] Mỗi API kiểm đúng expected audience/resource.
- [ ] Audience không lấy từ request header/query do caller điều khiển.
- [ ] Token của payments-api không được dùng tại orders-api.
- [ ] Token broad audience được phê duyệt rõ và có blast-radius analysis.
- [ ] Resource-specific token/scopes được ưu tiên khi phù hợp.
- [ ] Cache partition theo AS, resource audience và policy version.
- [ ] Audience changes được rollout đồng bộ giữa AS/RS.

### 5.5. Expiration và clock

- [ ] Access token lifetime theo risk và use case.
- [ ] RS kiểm expiration trên mỗi validation/cache hit.
- [ ] Clock synchronization/NTP được giám sát.
- [ ] Clock skew/leeway được định nghĩa rõ và giới hạn.
- [ ] Cache entry không vượt exp trừ safety margin.
- [ ] Client refresh sớm hơn expiry, không đợi token đã hết hạn.
- [ ] Expiration boundary tests dùng fake clock khi có thể.

## 6. Bearer token handling

Opaque access token vẫn là bearer credential nếu không có sender constraint. Ai nắm token có thể trình token đó trong thời hạn và phạm vi được cấp.

- [ ] Token chỉ được truyền trong Authorization: Bearer header.
- [ ] Không truyền token trong query string, URL path hoặc referrer.
- [ ] TLS bắt buộc từ Client tới Gateway/RS và RS tới AS.
- [ ] Proxy/gateway không ghi Authorization header.
- [ ] Token không được đưa vào exception messages.
- [ ] Token không xuất hiện trong metrics labels, trace attributes hoặc support ticket.
- [ ] Browser storage/Cookie design có threat model riêng.
- [ ] Nếu dùng cookie tự động gửi, CSRF protection được thiết kế phù hợp.
- [ ] Token theft/replay threat được đánh giá.
- [ ] DPoP hoặc certificate-bound access token được cân nhắc khi bearer replay risk cao.

DPoP/mTLS proof phải được kiểm trên request thực tại RS. mTLS dùng để RS xác thực với AS khi introspect không tự động ràng buộc access token với Client certificate.

## 7. Introspection contract và Resource Server validation

RS không được tạo authenticated principal chỉ vì AS endpoint trả HTTP 200. Nó phải xác minh nội dung response theo profile.

### 7.1. Request path

- [ ] RS gọi đúng trusted introspection endpoint.
- [ ] RS authenticates bằng credential riêng.
- [ ] Token gửi nguyên vẹn trong request body theo protocol.
- [ ] Không gửi refresh token tới Resource API.
- [ ] Không để caller bên ngoài điều khiển endpoint/credential.
- [ ] Không retry invalid token như transient error.

### 7.2. Response validation

- [ ] HTTP response được parse theo schema/profile.
- [ ] active phải là boolean true.
- [ ] Required audience phải match RS.
- [ ] exp phải hợp lệ và còn hiệu lực.
- [ ] Token class/profile phải đúng.
- [ ] Scopes được normalize theo contract.
- [ ] Subject/client identity được namespace theo issuer khi cần.
- [ ] Tenant, ownership và business policy được kiểm tại domain layer.
- [ ] Sender proof được kiểm nếu token bound.
- [ ] Chỉ sau tất cả validation mới tạo principal/authentication.

### 7.3. Không gộp các failure modes

| Failure | Ý nghĩa | Hướng xử lý |
|---|---|---|
| HTTP 200, active=false | AS xác nhận token inactive | Reject credential; thường 401 invalid_token |
| active=true, wrong audience | Token không dành cho RS | Reject credential |
| active=true, missing scope | Credential hợp lệ nhưng thiếu quyền | 403 insufficient_scope |
| RS caller 401/403 tại AS | RS-to-AS authentication/authorization lỗi | Dependency/security alert |
| Timeout, DNS, TLS, 429, AS 5xx | Không xác minh được trạng thái mới | Fail closed; dependency error theo API contract |
| Malformed response/missing required field | Contract hoặc AS response không hợp lệ | Reject; alert contract failure |

Timeout không chứng minh token inactive. Nếu API mapping dùng 503 cho dependency unavailable, giữ semantics ổn định để Client không refresh/re-login vô ích.

### 7.4. Một token đi một validation path

- [ ] Classifier nằm server-side.
- [ ] Unknown token reject.
- [ ] JWT invalid không fallback introspection.
- [ ] Opaque introspection unavailable không fallback JWT.
- [ ] JWKS failure không đổi token thành opaque.
- [ ] Không có permissive default principal.
- [ ] Tests có call counters chứng minh đúng một validator được gọi.

## 8. Authorization sau authentication

Introspection trả thông tin token; ứng dụng vẫn phải quyết định request cụ thể có được phép thực hiện hay không.

- [ ] Route/method có policy rõ.
- [ ] Scope exact-match cho operation.
- [ ] Client principal không bị coi là end-user khi dùng Client Credentials.
- [ ] Tenant membership được xác minh.
- [ ] Object ownership/relationship được xác minh ở domain layer.
- [ ] Query/repository có tenant filter, không chỉ kiểm ở controller.
- [ ] Admin actions cần quyền riêng.
- [ ] Default deny cho route/method chưa khai báo.
- [ ] 401, 403, 404 và dependency errors có semantics nhất quán.
- [ ] Rejected requests không tạo database writes, events hoặc downstream side effects.

## 9. Revocation operations

Revocation là thay đổi state tại AS; hiệu lực quan sát được ở RS còn phụ thuộc cache, replication và propagation.

### 9.1. Quy trình revoke

- [ ] Xác định token/session/grant/client cần revoke.
- [ ] Caller revoke được authenticate và authorize.
- [ ] Revoke đúng token/authorization scope, không xóa nhầm grant khác.
- [ ] Ghi audit event an toàn, không chứa raw token.
- [ ] AS persistence commit thành công.
- [ ] Invalidation event được phát nếu hệ thống dùng event.
- [ ] RS caches được purge hoặc chờ hard TTL theo policy.
- [ ] Synthetic probe xác nhận token bị deny.
- [ ] Kết quả và propagation time được ghi nhận.

RFC 7009 cho phép revocation endpoint phản hồi thành công để tránh token probing; HTTP 200 không phải bằng chứng duy nhất rằng mọi RS đã ngừng chấp nhận token.

### 9.2. Revocation budget

Định nghĩa rõ:

- Thời điểm revoke bắt đầu được ghi nhận.
- Thời gian AS commit.
- Thời gian event propagation.
- Cache hard TTL còn lại lớn nhất.
- Database/region replication lag.
- Thời gian đến khi mọi RS deny token.
- Behavior khi event delivery hoặc cache purge thất bại.

Revocation lag thực tế phải nằm trong risk budget được phê duyệt. Nếu cache TTL dài hơn revoke requirement, kiến trúc không đạt yêu cầu dù dùng opaque token.

### 9.3. Các loại revoke khác nhau

- Token revoke: vô hiệu token cụ thể.
- Authorization/grant revoke: vô hiệu quyền hoặc grant liên quan.
- Client disable: ngăn Client tiếp tục xin token và áp dụng policy với token hiện có.
- User/session disable: tác động tới các authorizations gắn với identity/session.
- Client secret rotation: ngăn credential cũ được dùng để authenticate Client.

Không mặc định các thao tác trên có cùng semantics; AS phải định nghĩa phạm vi ảnh hưởng và tests.

## 10. Introspection cache operations

Cache giảm remote calls nhưng làm giảm freshness. Đây là security policy, không chỉ là performance setting.

### 10.1. Cache rules

- [ ] Chỉ cache verified response hợp lệ.
- [ ] Positive TTL có hard upper bound.
- [ ] TTL không vượt token exp trừ safety margin.
- [ ] TTL không vượt approved revoke-lag budget.
- [ ] Cache hit không reset hard freshness deadline.
- [ ] Negative cache TTL ngắn và được đánh giá theo token probing/issuance timing.
- [ ] Không cache malformed response hoặc dependency failure thành inactive.
- [ ] Cache entry có bounded size/eviction.
- [ ] Cold-cache và stampede behavior đã test.

### 10.2. Cache key

Cache key phải gắn với credential và trust context. Có thể dùng keyed HMAC fingerprint:

~~~text
cacheKey = HMAC(
  cacheKeySecret,
  trustedIssuer + resourceServerClient
  + expectedAudience + profileVersion
  + policyVersion + rawAccessToken
)
~~~

- Không dùng subject hoặc client_id làm cache key.
- Không dùng raw token làm cache key hiển thị trong logs/debug tools.
- Không log HMAC fingerprint hoặc đưa nó vào metric labels.
- Secret dùng cho cache-key HMAC có lifecycle riêng.
- Tách cache namespace giữa environment, issuer, RS và audience.

### 10.3. TTL calculation

~~~text
positiveTTL = min(
  configuredHardMaxTTL,
  tokenExpiration - now - safetyMargin,
  approvedRevocationLagBudget
)
~~~

Nếu profile yêu cầu exp nhưng field thiếu/sai kiểu, không tạo positive cache entry. Dùng monotonic time/Ticker cho elapsed TTL khi implementation hỗ trợ; dùng trusted wall clock để kiểm exp.

### 10.4. Cache invalidation

- [ ] Revoke event được authenticate và chống replay.
- [ ] Event có ordering/version hoặc idempotent handling.
- [ ] Purge target token/authorization ở mọi cache cần thiết.
- [ ] Event loss có recovery/reconciliation path.
- [ ] Multi-region cache invalidation được đo.
- [ ] Nếu không có event guarantee, hard TTL vẫn là upper bound của stale state.
- [ ] Cache outage không dẫn đến fail-open.

### 10.5. Cache khi AS unavailable

Chỉ dùng cache entry nếu nó vẫn nằm trong freshness budget đã duyệt và policy cho phép degraded operation. Cache miss hoặc entry hết freshness khi AS unavailable phải fail closed. Không kéo dài TTL để che outage.

## 11. Resilience và dependency protection

### 11.1. Network/HTTP client

- [ ] Connect timeout được cấu hình.
- [ ] Response/read timeout được cấu hình.
- [ ] Total deadline không vượt request budget.
- [ ] Connection pool và pending queue bounded.
- [ ] TLS trust/hostname verification bật.
- [ ] DNS resolution/failover được test.
- [ ] Cancellation được propagate khi request client đã disconnect.
- [ ] Response size và parsing limits được đặt.

### 11.2. Retry

- [ ] Retry chỉ cho transient failure đã phân loại.
- [ ] Số lần retry bounded.
- [ ] Backoff/jitter tránh đồng bộ retry.
- [ ] Retry không vượt API deadline.
- [ ] Không retry active=false, invalid client hoặc insufficient scope.
- [ ] Retry budget được tính vào AS capacity.
- [ ] Token endpoint retry không tạo refresh storm.

### 11.3. Circuit breaker và bulkhead

- [ ] Introspection dependency có bulkhead/concurrency limit.
- [ ] Circuit breaker có threshold và half-open behavior được test.
- [ ] Load shedding bảo vệ AS khi quá tải.
- [ ] Không dùng liveness để restart cả fleet vì AS outage.
- [ ] Readiness policy không làm toàn bộ RS unready ngoài ý muốn.
- [ ] Circuit open không được hiểu là token invalid.
- [ ] Khi không có verified state, request protected bị fail closed.

### 11.4. Timeout budget

Tổng budget phải nằm trong request deadline:

~~~text
requestDeadline =
  gatewayBudget
  + introspectionBudget
  + domainAndDatabaseBudget
  + responseBudget
~~~

Phân bổ thực tế cần có margin cho queueing, TLS handshake, retries và tail latency. Không cộng các p50 để suy ra p99.

## 12. Database, persistence và consistency

- [ ] Authorization state được persist nếu deployment yêu cầu.
- [ ] Registered Client records được version hóa và audit.
- [ ] Database schema khớp AS version.
- [ ] Migration chạy bằng role riêng.
- [ ] Runtime DB role least privilege.
- [ ] Connection pool, lock wait và query latency có dashboard.
- [ ] Backup được mã hóa và access-restricted.
- [ ] Restore được diễn tập.
- [ ] Replication lag được giám sát.
- [ ] Cleanup không xóa active/revocation records cần thiết.
- [ ] Retention phù hợp audit/legal requirements.
- [ ] Restore snapshot cũ không làm token đã revoke hoạt động lại mà không có reconciliation.

### 12.1. Restore và revoked state

Một rủi ro quan trọng là restore database snapshot từ trước thời điểm revoke. Nếu trạng thái active cũ được phục hồi, token đã revoke có thể được introspect active lại. DR procedure cần:
- Ghi nhận thời điểm snapshot và replication watermark.
- Reconcile revocation/tombstone events sau snapshot.
- Rotate/revoke token population nếu không chứng minh được state.
- Giữ hệ thống fail closed cho tới khi validation state đáng tin.
- Test kịch bản restore trong diễn tập DR.

## 13. TLS, workload identity và sender constraint

### 13.1. TLS

- [ ] Client→Gateway/RS dùng TLS.
- [ ] RS→AS introspection dùng TLS.
- [ ] Certificate chain/hostname được kiểm.
- [ ] Trust store được cập nhật có kiểm soát.
- [ ] Certificate expiry alerts tồn tại.
- [ ] Không disable TLS verification để xử lý incident.
- [ ] Internal traffic không được coi là trusted chỉ vì private IP.

### 13.2. Resource Server caller identity

- [ ] Mỗi RS có identity riêng.
- [ ] Credential có least privilege.
- [ ] Credential rotation có overlap và rollback.
- [ ] AS phân quyền RS theo resource/profile.
- [ ] Caller auth failures có alert riêng.
- [ ] Nếu dùng mTLS, kiểm client certificate và certificate lifecycle.

### 13.3. Sender-constrained access token

Nếu bearer replay risk cao, đánh giá:
- mTLS-bound access token: RS xác minh certificate binding theo profile.
- DPoP: RS kiểm proof signature, method, target URI, timestamp, nonce/replay identifier theo profile.

Proof phải được kiểm ở mỗi request phù hợp. Chỉ dùng mTLS để authenticate RS với AS không làm access token phía Client trở thành sender-constrained.

## 14. Token entropy, storage và data privacy

- [ ] Token được sinh bằng CSPRNG.
- [ ] Entropy đủ theo threat model và token lifetime.
- [ ] Không dùng sequential ID, timestamp, username hoặc UUID không phù hợp làm bearer secret.
- [ ] Token lookup/storage scheme được review theo breach model.
- [ ] Database access được giới hạn và audit.
- [ ] Encryption-at-rest và backup protection được bật theo policy.
- [ ] Token không chứa PII hoặc internal metadata không cần thiết.
- [ ] Introspection response chỉ trả metadata cần thiết cho RS.
- [ ] Raw token không xuất hiện trong logs, traces, metrics, analytics, crash dumps hoặc tickets.
- [ ] APM/HTTP debug capture được cấu hình redact Authorization và request body.

Opaque token giảm claims đọc trực tiếp từ token string; nó không tự xóa dữ liệu khỏi AS database, introspection response hoặc downstream systems.

## 15. Observability và dashboard

### 15.1. Metrics tối thiểu

| Metric | Dùng để theo dõi |
|---|---|
| token_issuance_requests_total | Token endpoint volume |
| token_issuance_failures_total | invalid_client/grant/scope |
| introspection_requests_total | Introspection volume |
| introspection_duration_seconds | p50/p95/p99 latency |
| introspection_outcomes_total | active/inactive/unavailable |
| introspection_caller_auth_failures_total | RS-to-AS credential errors |
| revocation_requests_total | Revoke activity |
| revocation_propagation_seconds | Time until RS deny |
| introspection_cache_hits_total | Cache hits |
| introspection_cache_misses_total | Cache misses |
| validation_unavailable_total | AS/network/DB unavailable |
| authorization_denials_total | Scope/audience/domain denials |
| oauth_client_secret_rotation_due | Credential lifecycle |

Dùng low-cardinality labels như service, environment, outcome class và client registration ID được phê duyệt. Không label token, subject, email, tenant ID có cardinality cao hoặc fingerprint.

### 15.2. Dashboard

- [ ] AS token endpoint QPS/error/latency.
- [ ] AS introspection QPS/error/latency.
- [ ] RS introspection latency theo region/service.
- [ ] active=false và unavailable tách riêng.
- [ ] RS caller authentication failures.
- [ ] Cache hit/miss/eviction/entry age.
- [ ] Revocation propagation distribution.
- [ ] 401 invalid_token và 403 insufficient_scope.
- [ ] DB connection pool, replication lag và query latency.
- [ ] TLS/certificate expiry.
- [ ] Secret rotation status.
- [ ] AS saturation và circuit breaker state.

### 15.3. Logs và traces

Safe attributes có thể gồm:
- request/correlation ID.
- service/route template.
- token validation path.
- validation outcome enum.
- AS dependency status class.
- expected resource audience đã cấu hình.
- authorization denial reason enum.
- duration/cache result.

Không log raw token, Authorization header, client secret, refresh token, authorization code hoặc full introspection response. Subject/tenant chỉ log nếu data policy cho phép và có masking/retention phù hợp.

## 16. Capacity planning và performance

### 16.1. Ước lượng introspection QPS

\[
Q_{AS} \approx \sum_{i=1}^{n} R_i \times (1-H_i) + Q_{retry}
\]

Trong đó:
- \(R_i\): authenticated request rate ở Resource Server i.
- \(H_i\): cache hit ratio của RS i.
- \(Q_{retry}\): additional calls do retries, stampede và recovery.

Công thức chỉ là ước lượng. Unique-token spray, cold start và deploy đồng thời có thể làm hit ratio giảm mạnh.

### 16.2. Load scenarios

- [ ] Warm cache với traffic baseline.
- [ ] Cold cache sau rolling restart.
- [ ] Burst token issuance.
- [ ] Burst introspection.
- [ ] Unique-token spray.
- [ ] AS latency tăng dần.
- [ ] AS 429/5xx/timeout.
- [ ] Database slowdown/outage.
- [ ] Cache outage/eviction.
- [ ] Multi-region failover.
- [ ] Secret/certificate rotation trong traffic.
- [ ] Client retry/refresh storm.

### 16.3. Chỉ số cần đo

- API p50/p95/p99 và throughput.
- AS introspection p50/p95/p99 và QPS.
- Cache hit ratio và entry age.
- Pool wait, active connections, pending requests.
- RS thread/CPU/heap hoặc reactive pending work.
- Error taxonomy và recovery time.
- Revocation lag distribution.
- AS database query/lock/replication metrics.

### 16.4. So sánh với JWT công bằng

Nếu đánh giá token architecture, benchmark JWT và opaque trên cùng traffic, security policy, audience/scope checks, region, cache state và API workload. Không so JWT đã bật audience validation với opaque chỉ kiểm active.

## 17. Multi-region và disaster recovery

- [ ] Issuer strategy ổn định khi failover.
- [ ] RS biết trusted AS endpoints/regions.
- [ ] Database replication consistency được document.
- [ ] Revocation propagation giữa regions được đo.
- [ ] Cache invalidation có region scope rõ.
- [ ] DNS/failover TTL không vượt recovery objective.
- [ ] Backup/restore có runbook.
- [ ] Snapshot rollback không làm token revoked active lại.
- [ ] Regional isolation/failure được diễn tập.
- [ ] Khi không xác định được authorization state, hệ thống fail closed.
- [ ] DR exercise kiểm token issue, introspection, revoke và API authorization sau recovery.

Không giả định hai regions có cùng state chỉ vì cùng database product. Replication mode, lag và failover semantics phải được xác nhận.

## 18. Deployment và change management

### 18.1. Thay đổi AS

- [ ] Contract/schema changes có version và compatibility plan.
- [ ] Token format/issuer/audience/scope changes được review.
- [ ] Client registrations được migrate có kiểm soát.
- [ ] DB migration backward-compatible trong rollout window.
- [ ] Introspection response không bỏ required fields của RS cũ.
- [ ] Token generator/customizer changes có regression tests.
- [ ] Canary và rollback có owner.

### 18.2. Thay đổi RS

- [ ] Validator strictness được test với positive/negative fixtures.
- [ ] Không thêm fallback path.
- [ ] Audience/scope changes có route matrix.
- [ ] Timeout/cache settings được so với SLO/revoke budget.
- [ ] Mixed-version replicas được test.
- [ ] Metrics/error mapping không thay đổi bất ngờ.
- [ ] Rollback không hạ security policy ngoài risk acceptance.

### 18.3. Release gates

- [ ] Contract tests pass.
- [ ] Raw Bearer integration tests pass.
- [ ] Revocation/freshness tests pass.
- [ ] AS outage/timeout tests pass.
- [ ] No token/secret leak tests pass.
- [ ] Load/cold-cache tests pass.
- [ ] Mixed-version tests pass.
- [ ] Dashboards/alerts/runbooks sẵn sàng.
- [ ] Security and service owners approve.
- [ ] Rollback/sunset conditions documented.

## 19. Error semantics và Client behavior

| API outcome | Ý nghĩa | Client behavior |
|---|---|---|
| 401 invalid_token | Token invalid/inactive/expired hoặc profile reject | Có thể xin token mới theo policy; không retry request vô hạn |
| 403 insufficient_scope | Token active nhưng thiếu grant | Không refresh liên tục; xin grant/scope phù hợp qua approved flow |
| 403 domain denial | Scope có nhưng tenant/object/business policy từ chối | Không đổi token để bypass |
| 503 dependency unavailable | RS không có verified state mới do AS/network dependency | Retry có backoff theo contract; không coi token chắc chắn invalid |
| 429 rate limited | AS/RS quota exceeded | Respect Retry-After/backoff nếu được cung cấp |
| 5xx internal/dependency | Lỗi service | Bounded retry, correlation ID, không lộ token |

Mapping status cuối cùng phụ thuộc API contract. Điều bắt buộc là phân biệt token invalid với inability to validate và không để Client tạo refresh storm khi AS outage.

## 20. Incident response: nghi ngờ token bị lộ

### 20.1. Containment

1. Xác định token type, issuer, Client, resource audience và thời gian nghi lộ bằng safe metadata.
2. Không yêu cầu người báo incident gửi raw token qua ticket/chat.
3. Revoke token hoặc authorization liên quan theo AS capability.
4. Nếu Client credential bị lộ, disable/rotate credential và đánh giá các token đã cấp.
5. Purge/invalidate positive caches hoặc chờ hard TTL theo policy.
6. Chặn abuse patterns/rate limit nếu đang bị replay.
7. Giữ hệ thống fail closed nếu không xác minh được state.

### 20.2. Investigation

- [ ] Xác định nguồn lộ: logs, traces, browser storage, CI, crash dump, support ticket hay endpoint.
- [ ] Xác định token có bị replay ở resource nào.
- [ ] Xác định scopes/audiences và data/actions có thể truy cập.
- [ ] Kiểm introspection/audit logs bằng safe request IDs.
- [ ] Xác định cache/revocation lag thực tế.
- [ ] Xác định client secret có bị lộ cùng token không.
- [ ] Bảo toàn audit evidence theo retention policy.
- [ ] Không copy token vào incident report.

### 20.3. Recovery

- [ ] Credential/token population được rotate/revoke đúng phạm vi.
- [ ] Mọi RS replicas/regions đã nhận policy/cache invalidation.
- [ ] Synthetic probes xác nhận token bị deny.
- [ ] Client được cấp token mới qua trusted flow.
- [ ] Secret source, log redaction và access policy đã được khắc phục.
- [ ] Regression test/canary được thêm.
- [ ] Incident report ghi impact, root cause, revoke lag và remediation mà không chứa secrets.

## 21. Incident response: AS introspection outage

### 21.1. Triage

Thu thập service/version/region, time window, introspection status class, latency, circuit state, pool saturation và DB health. Dùng correlation IDs và synthetic requests; không lấy raw bearer tokens từ user requests.

### 21.2. Decision table

| Trạng thái | Hành động |
|---|---|
| AS chậm nhưng còn trong deadline | Giữ bounded concurrency; theo dõi tail latency |
| AS 429 | Tôn trọng quota/backoff; load shed nếu cần |
| AS 5xx/timeout | Fail closed cho request không có fresh verified state |
| RS caller 401/403 | Kiểm credential/policy; không rotate user tokens |
| DB unavailable | Khôi phục AS persistence; không trả active=true mặc định |
| Cache entry còn freshness | Chỉ dùng nếu degraded policy đã phê duyệt |
| Cache miss/hết TTL | Reject/dependency error theo API contract |
| Recovery | Verify active/inactive/revoked state và revoke probes trước khi mở full traffic |

### 21.3. Tránh outage amplifier

- Không restart toàn bộ RS theo liveness probe gắn AS.
- Không retry vô hạn.
- Không tăng cache TTL trong incident nếu chưa có risk approval.
- Không fallback sang JWT validator.
- Không map dependency outage thành invalid_token cho mọi request.
- Không mở introspection endpoint công khai để “debug nhanh”.

## 22. Daily, weekly và monthly operations

### 22.1. Daily checks

- [ ] AS/RS error rate và latency trong SLO.
- [ ] Introspection caller authentication failures không bất thường.
- [ ] Cache hit/miss/entry age nằm trong baseline.
- [ ] Revocation synthetic probes pass.
- [ ] Không có token/secret canary trong logs/traces.
- [ ] Database/connection pools không saturation.
- [ ] Không có certificate/secret expiry sắp đến hạn ngoài kế hoạch.
- [ ] Alerts có owner và không bị mute ngoài change window.

### 22.2. Weekly checks

- [ ] Review top Client registrations theo usage/failure.
- [ ] Review scope/audience changes.
- [ ] Review token issuance/introspection QPS trends.
- [ ] Review 401/403/503 taxonomy.
- [ ] Kiểm sample audit trail và redaction.
- [ ] Kiểm cache/revoke lag distribution.
- [ ] Review pending credential rotations.
- [ ] Review unusual token spray/client auth failures.

### 22.3. Monthly checks

- [ ] Re-certify Client owners và purpose.
- [ ] Disable stale registrations.
- [ ] Review scopes theo least privilege.
- [ ] Review token lifetime và revoke budget.
- [ ] Test secret/certificate rotation.
- [ ] Test database backup/restore hoặc kiểm DR evidence.
- [ ] Review AS capacity và growth forecast.
- [ ] Review multi-region consistency.
- [ ] Re-run threat model khi có resource/grant changes.
- [ ] Review incidents, near misses và regression coverage.

### 22.4. Quarterly exercises

- [ ] AS outage/region failover.
- [ ] Client secret compromise drill.
- [ ] Token leakage/revocation drill.
- [ ] Restore snapshot có revocation tombstones.
- [ ] Unique-token spray/load test.
- [ ] Security review scope/audience/client inventory.
- [ ] Certificate trust rotation.
- [ ] Validate runbook và escalation contacts.

## 23. Go-live checklist

### 23.1. Identity và trust

- [ ] Issuer canonical và được trust.
- [ ] AS/RS/Client identities tách biệt.
- [ ] Introspection caller authentication và authorization.
- [ ] TLS/hostname verification.
- [ ] Token entropy/storage reviewed.
- [ ] Unknown/malformed tokens reject.
- [ ] Không có fallback giữa validation paths.

### 23.2. Token policy

- [ ] Token class/profile explicit.
- [ ] Audience bắt buộc theo resource.
- [ ] Expiration bắt buộc theo profile.
- [ ] Scope allowlist/least privilege.
- [ ] Tenant/object authorization.
- [ ] Sender constraint nếu threat model yêu cầu.
- [ ] Token lifetime và refresh cadence được review.

### 23.3. Revocation/cache

- [ ] Revoke-lag budget được risk owner duyệt.
- [ ] Positive cache hard TTL được bounded.
- [ ] Cache hit không kéo dài hard TTL.
- [ ] Cache key không dựa subject/client ID.
- [ ] Invalidation/reconciliation được test.
- [ ] AS outage sau TTL fail closed.
- [ ] Synthetic revoke probes pass trên mọi region.

### 23.4. Reliability/operations

- [ ] AS capacity/HA đạt target.
- [ ] Timeout/retry/bulkhead/circuit configured.
- [ ] DB persistence/backup/restore verified.
- [ ] Metrics/dashboards/alerts ready.
- [ ] Logs/traces redact token/secret.
- [ ] Incident/runbook/on-call owner rõ.
- [ ] Load, cold-cache, outage và DR tests pass.
- [ ] Rollback and release gates approved.

**Go/no-go:** Không mở production traffic nếu còn thiếu bất kỳ security invariant bắt buộc nào, nếu revoke budget không đạt, nếu AS caller chưa được authenticate, hoặc nếu không chứng minh được behavior khi AS unavailable.

## 24. Operational SLO và ngưỡng

Không copy các con số mẫu từ môi trường khác. Xác định SLO từ request criticality, AS topology và business risk.

| SLO/threshold | Cách xác định |
|---|---|
| AS availability | Dependency SLO và business criticality |
| Introspection p95/p99 | API latency budget trừ domain/DB/gateway budget |
| Revocation lag | Risk of continued access after revoke |
| Positive cache TTL | Minimum of exp margin and revoke budget |
| AS QPS capacity | Aggregate RS miss rate + retries/bursts |
| Recovery time | RTO và degraded-mode policy |
| Secret rotation interval | Credential risk, platform capability, compliance |
| Clock skew | Runtime clock discipline and exp safety margin |
| Log retention | Audit needs and data minimization policy |

Mỗi ngưỡng có owner, source/baseline, alert threshold, action và review date. SLO không có runbook hoặc owner sẽ khó điều hành khi vi phạm.

## 25. Mẫu báo cáo kiểm tra vận hành

Có thể dùng template sau trong review nội bộ; điền metadata an toàn, không đưa raw token:

~~~text
Service / Resource Server:
Environment / Region:
AS issuer:
Token profile version:
AS-Client / RS caller registration:
Expected audience:
Required scopes:
Access-token lifetime policy:
Approved revocation-lag budget:
Positive cache hard TTL:
Introspection timeout / retry budget:
AS availability / capacity evidence:
Last revocation probe:
Last AS outage exercise:
Secret / certificate rotation status:
Log and trace redaction status:
Open risks / exceptions:
Risk owner:
On-call owner:
Review date:
Go / No-go:
~~~

## 26. Những anti-pattern vận hành cần phát hiện

| Anti-pattern | Hậu quả | Kiểm soát |
|---|---|---|
| active=true là allow | Sai audience/scope vẫn qua | Validate full token profile |
| Timeout thành active=false | Sai taxonomy, refresh storm | Dependency outcome riêng |
| Fail-open khi AS down | Principal không có verified state | Fail closed |
| Cache theo sub | Authority bleed giữa tokens | HMAC token + trust context |
| Sliding TTL | Stale active state kéo dài | Hard TTL |
| Cache dài hơn revoke budget | Revoke chậm | Risk-based TTL |
| Một RS secret cho toàn fleet | Blast radius lớn | Per-workload identity |
| Introspection public | Token probing | Caller auth/rate limit |
| Log raw token | Credential disclosure | Redaction/canary |
| AS token QPS dùng thay introspection QPS | Capacity undersized | Load model theo RS misses |
| Liveness phụ thuộc AS | Restart storm | Separate process/dependency health |
| Restore snapshot cũ không reconcile revoke | Token revoked có thể active lại | Tombstone/revoke reconciliation |
| Client chọn validator | Token confusion | Server-side classifier |
| Prefix scope matching | Privilege escalation | Exact scope |
| Unknown route authenticated-only | Authorization gap | Default deny |

## 27. Câu hỏi tự kiểm tra

1. Opaque access token khác JWT local validation ở điểm vận hành nào?
2. Vì sao active=true chưa đủ để authorize request?
3. RFC 7662 yêu cầu AS trả những metadata nào và profile cần quy định gì?
4. Vì sao introspection endpoint phải authenticate RS caller?
5. Vì sao token issuance QPS không đại diện introspection QPS?
6. Token invalid khác validation unavailable thế nào?
7. Khi nào RS có thể dùng positive cache khi AS unavailable?
8. Vì sao sliding TTL làm sai revoke budget?
9. Cache key theo subject có thể gây authority bleed ra sao?
10. Vì sao cache key cần trust context/resource audience?
11. Revocation endpoint HTTP 200 có chứng minh mọi RS đã deny token không?
12. Những loại revoke nào cần phân biệt?
13. Vì sao Client Credentials subject không nhất thiết là end-user?
14. Audience và scope giải quyết hai câu hỏi khác nhau nào?
15. Vì sao domain authorization vẫn cần sau introspection?
16. DPoP/mTLS proof cần kiểm ở đâu?
17. mTLS RS→AS khác certificate-bound access token thế nào?
18. Restore database snapshot cũ có thể gây rủi ro gì cho revoked token?
19. Vì sao không restart toàn bộ RS khi AS outage?
20. Những metric nào giúp phân biệt AS outage với token invalid?
21. Unique-token spray ảnh hưởng cache hit ratio và AS capacity ra sao?
22. Vì sao không log HMAC token fingerprint?
23. Khi nào cần disable Client thay vì chỉ revoke một token?
24. Những bằng chứng nào cần có trước go-live?
25. Daily, weekly và monthly operations khác nhau thế nào?

## 28. Bài tập thực hành

### 28.1. Bài tập 1 — hoàn thiện go-live review

Chọn một API có opaque token. Điền checklist mục 23, chỉ rõ evidence cho từng checkbox. Những mục chưa có evidence phải được ghi thành blocker/owner/date.

### 28.2. Bài tập 2 — đo revocation lag

Tạo synthetic token và probe định kỳ từ ít nhất hai RS replicas/regions. Revoke tại AS, đo thời điểm mỗi RS bắt đầu deny. So sánh worst-case với approved budget; lặp lại khi cache warm, cold và event bus unavailable.

### 28.3. Bài tập 3 — diễn tập AS outage

Inject timeout, DNS failure, TLS failure, 429 và 5xx. Kiểm cache còn freshness, cache miss, circuit breaker, API status mapping, Client retry behavior và recovery. Chứng minh không có fail-open/fallback.

### 28.4. Bài tập 4 — phát hiện telemetry leak

Dùng synthetic marker token không có quyền thật. Gửi qua token endpoint, introspection và API flow. Scan logs/traces/APM/exporters để chứng minh marker không xuất hiện; thêm regression test.

### 28.5. Bài tập 5 — DR restore

Tạo snapshot trước một revoke event, revoke token sau snapshot rồi restore trong môi trường test. Kiểm AS/RS behavior và thiết kế tombstone reconciliation/credential rotation để token không bị active lại ngoài policy.

### 28.6. Bài tập 6 — capacity và unique-token spray

Tạo traffic profile với nhiều token lặp lại và profile toàn token mới. Đo AS QPS, cache hit, pool wait, p99, CPU/heap và rate-limit behavior. Đề xuất quota/load shedding.

### 28.7. Bài tập 7 — Client credential rotation

Mô phỏng RS caller secret sắp hết hạn. Thực hiện overlap, rolling deployment, kiểm toàn replicas, revoke secret cũ và xác nhận không có authentication failures. Không log secret trong test output.

## 29. Kết luận và tài liệu tham khảo

Vận hành opaque access token là vận hành một trust relationship giữa OAuth Client, Authorization Server và Resource Server. Token chỉ được chấp nhận khi AS xác nhận active, RS xác minh đúng audience/expiration/profile, scope phù hợp và domain policy cho phép. Revocation và caching phải được điều hành theo freshness budget; resilience phải phân biệt invalid token với inability to validate; telemetry phải cung cấp đủ evidence mà không làm lộ credential.

Một hệ thống sẵn sàng production cần có owner, contract, SLO, caller authentication, least privilege, persistent authorization state, cache hard TTL, revoke probes, fail-closed behavior, safe telemetry, capacity tests, DR exercises và runbooks. Checklist cần được chạy trước go-live, sau mỗi thay đổi security-relevant và theo lịch vận hành. **Opaque token không loại bỏ trách nhiệm vận hành; nó làm trạng thái token tập trung hơn và biến introspection thành dependency cần được quản lý như một dịch vụ quan trọng.**

### Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, grants, scopes and token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer credential transport and error semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint behavior.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection request, active state and response metadata.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource targeting and audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): workload authentication and sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof and replay prevention.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security practices.
- [Spring Security — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque token introspection.
- [Spring Authorization Server Reference](https://docs.spring.io/spring-authorization-server/reference/): AS endpoints, Client registration and token configuration.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and deny by default.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret storage and rotation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive data minimization and safe logging.
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): API authorization and object-level risks.

**Lưu ý phạm vi:** Đây là checklist vận hành tổng hợp cho OAuth 2.0 opaque access token. Các ngưỡng SLO, TTL, revoke lag, timeout, capacity và retention phải được xác định theo hệ thống thật. RFC 7662 không bắt buộc mọi custom metadata field; AS–RS profile phải xác định field bắt buộc và kiểu dữ liệu.
