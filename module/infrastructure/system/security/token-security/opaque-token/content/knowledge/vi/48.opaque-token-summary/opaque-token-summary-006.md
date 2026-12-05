# Bước học tiếp theo: tổng hợp và đưa opaque token security vào thực hành

**Chương:** Tổng kết opaque token  
**Bài học:** Bước học tiếp theo  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Ngôn ngữ:** Tiếng Việt

Bạn đã đi qua các thành phần cốt lõi của một hệ thống OAuth 2.0 dùng **opaque access token**: token là gì, vì sao khác JWT, Authorization Server (AS) phát hành và quản lý trạng thái ra sao, Resource Server (RS) introspect thế nào, scope và audience giới hạn quyền như thế nào, expiry/revocation tác động ra sao, cache ảnh hưởng đến freshness thế nào, và cách triển khai trong Spring Security. Bước tiếp theo là nối các kiến thức đó thành một thiết kế hoàn chỉnh, tự kiểm chứng bằng test và vận hành được khi một thành phần gặp sự cố.

Mục tiêu của bài cuối module là chuyển từ **biết từng cơ chế** sang **có khả năng lựa chọn, giải thích và chứng minh một thiết kế**. Một hệ thống token an toàn không chỉ có endpoint introspection hoạt động. Nó cần token entropy cao, state authoritative, audience/scope đúng, revocation có giới hạn trễ đo được, cache không làm sống lại quyền đã bị thu hồi, secret không rò vào logs, và mọi RS trong blast radius đều thực thi cùng policy.

Bài học thuộc module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**: hiểu cơ chế opaque access token trong OAuth 2.0, phân biệt với JWT, xác minh qua introspection, quản lý scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi. Nội dung dưới đây tổng hợp những quyết định quan trọng và đưa ra lộ trình thực hành tiếp theo.

## Mục tiêu sau bài học

Sau khi hoàn thành, bạn có thể:

1. Giải thích token opaque là reference credential và vì sao vẫn phải bảo vệ như bearer secret.
2. Mô tả luồng issuance, introspection, authorization và revocation giữa client, AS và RS.
3. Chọn opaque hoặc JWT dựa trên yêu cầu state, latency, privacy, availability và revoke freshness.
4. Thiết kế metadata token gồm issuer, subject/client, audience, scope, expiry, grant/family và sender binding khi cần.
5. Phân biệt AS authoritative state với cache ở RS.
6. Chọn revoke scope và chiến lược cache/invalidation phù hợp risk tier.
7. Thiết kế failure policy khi AS, Redis, event bus, KMS hoặc một region không khả dụng.
8. Triển khai và kiểm thử opaque token resource server trong Spring Security.
9. Xây dựng test evidence cho token lifecycle, revocation propagation, authorization và secret hygiene.
10. Đánh giá readiness trước khi đưa hệ thống vào production.

---

## 1. Bản đồ kiến thức của toàn module

Có thể xem toàn bộ module theo một luồng từ phát hành credential đến kiểm soát quyền ở resource.

```mermaid
flowchart TD
    A["Authorization request / client authentication"] --> B["Authorization Server issues opaque token"]
    B --> C["Store token state and protected verifier"]
    C --> D["Client sends Bearer token to Resource Server"]
    D --> E["RS authenticates caller to introspection endpoint"]
    E --> F["AS checks token, grant, expiry and status"]
    F --> G{"active and resource policy valid?"}
    G -->|Yes| H["RS checks audience, scope and sender proof"]
    H --> I["Authorize resource operation"]
    G -->|No| J["Reject request"]
    K["Logout / revoke / risk event"] --> L["AS commits revoked state"]
    L --> M["Push invalidation / tombstone"]
    M --> N["RS caches invalidated"]
    N --> J
```

### 1.1. Token model và Bearer semantics

Opaque access token thường là một chuỗi reference không chứa claims mà client/RS có thể tự diễn giải. RS cần hỏi AS hoặc dùng một cơ chế xác minh được thiết kế rõ. Tuy nhiên, opaque không có nghĩa token không nhạy cảm: với Bearer token, bên giữ token có thể sử dụng nó trong phạm vi policy cho phép.

Cần ghi nhớ:
- Token là credential; không đưa vào URL, logs, traces, metrics, ticket hoặc source code.
- Gửi token qua TLS và dùng Authorization header theo Bearer Token Usage.
- Token nên có entropy cao từ CSPRNG và không thể đoán.
- Không dùng Base64, prefix hay format khó đọc để thay thế bảo vệ credential.
- Sender-constrained token (DPoP/mTLS) có thể giảm replay, nhưng proof/certificate vẫn phải được kiểm theo protocol.

### 1.2. Opaque token và JWT

| Câu hỏi | Opaque token | JWT access token |
| --- | --- | --- |
| RS biết claims bằng cách nào? | Thường hỏi AS qua introspection | Đọc claims sau khi verify chữ ký |
| Trạng thái token | AS có thể giữ state tập trung | Có thể self-contained, offline validation |
| Revoke trước exp | Có thể thấy qua introspection khi state được propagate | Offline signature check không tự biết revoke mới |
| Runtime dependency | AS/network nếu introspect online | Có thể giảm network dependency |
| Cache | Introspection metadata/decision | JWKS/key và decision theo policy |
| Privacy | Nội dung token không tự bộc lộ claims | JWT ký nhưng không mã hóa vẫn đọc được payload |
| Đánh đổi chính | State tập trung, AS capacity, freshness | State revocation bổ sung hoặc TTL window |

Không có lựa chọn tốt cho mọi hệ thống. Opaque phù hợp khi centralized state và revoke visibility quan trọng, và tổ chức chấp nhận vận hành introspection. JWT phù hợp khi local validation và giảm network dependency quan trọng; nếu cần revoke nhanh thì phải thêm state/deny mechanism. Đừng chọn chỉ vì token ngắn hơn, dễ decode hơn hoặc framework có sẵn một starter.

### 1.3. Vai trò của AS và RS

- **Client:** nhận token và gửi đến resource đúng audience.
- **Authorization Server:** phát hành token, lưu trạng thái, kiểm tra grant/client/subject và cung cấp introspection/revocation theo contract.
- **Resource Server:** xác thực token bằng AS hoặc validator tin cậy, kiểm audience/scope và quyết định quyền trên resource.
- **Resource owner/user:** cấp hoặc rút consent và có thể yêu cầu logout/revoke.
- **Operations/security:** giám sát freshness, incident, keys, caches, event propagation và audit.

Không để client tự quyết định token active; không để RS suy ra active chỉ từ việc token string tồn tại.

## 2. Luồng end-to-end cần giải thích được

### 2.1. Issuance

Một issuance flow khái quát:

1. Client thực hiện OAuth grant flow phù hợp với loại client.
2. AS authenticate client và xác minh authorization/grant.
3. AS tạo opaque token ngẫu nhiên bằng CSPRNG.
4. AS gắn token với metadata: issuer, subject/client, audience, scope, expiry, grant/family và sender constraint nếu có.
5. AS lưu state/verifier cần thiết để lookup và revoke.
6. AS trả raw token qua TLS cho client một lần.
7. Client lưu token theo platform security policy và gửi đến resource đúng audience.

Nếu AS chỉ cần xác minh token, có thể lưu keyed verifier (ví dụ HMAC) thay raw token. Nếu workload thật sự cần khôi phục token để gọi downstream sau restart, cần vault/envelope encryption và decrypt permission tối thiểu. Hai use case này có storage model khác nhau.

### 2.2. Protected request và introspection

1. Client gửi Bearer token đến RS qua TLS.
2. RS kiểm input bounds và xác định issuer/config phù hợp.
3. RS gọi trusted introspection endpoint bằng caller identity được cấp quyền.
4. AS kiểm token state, expiry, grant/client/subject policy và caller visibility.
5. AS trả response theo RFC 7662, trong đó active là verdict chính.
6. RS kiểm schema, issuer, audience, expiry, scope và sender binding.
7. RS áp dụng authorization theo resource/tenant/action.
8. Chỉ khi mọi kiểm tra cần thiết đạt, RS mới thực hiện operation.

active:true không thay thế audience/scope/resource authorization. HTTP timeout/503 không đồng nghĩa active:false.

### 2.3. Revocation

1. Client hoặc control plane gửi revoke request theo quyền được cấp.
2. AS kiểm caller và cập nhật authoritative state.
3. AS ghi audit/outbox event trong transaction phù hợp.
4. Event được publish tới RS/cache consumers.
5. RS ghi tombstone hoặc invalidation marker trước khi xóa positive cache.
6. Các request mới bị reject; in-flight jobs/streams được xử lý theo revocation boundary.
7. Operations probe mọi RS/audience/region và đo commit-to-deny.

HTTP 200 từ RFC 7009 không tự chứng minh token đã được nhìn thấy là inactive ở mọi RS. Cần verification.

## 3. Những quyết định thiết kế phải có câu trả lời

| Quyết định | Câu hỏi cần trả lời | Bằng chứng mong đợi |
| --- | --- | --- |
| Token profile | Token opaque có entropy/format/lifetime ra sao? | Spec, generator tests |
| Storage | AS lưu raw token, verifier hay encrypted secret? | Data model, key policy |
| Introspection | Caller nào được hỏi token nào? | RFC 7662 contract, ACL |
| Audience | Token dành cho resource nào? | Issuance policy, RS validation |
| Scope | Scope map tới quyền nào? | Permission matrix, authorization tests |
| Expiry | TTL phù hợp risk và refresh flow? | Token lifetime policy |
| Revocation | Revoke token, family, grant, subject hay client? | RFC 7009/AS contract |
| Cache | Positive max age và absolute deadline? | Cache policy, tests |
| Invalidation | Push event, tombstone, TTL fallback? | Event contract, propagation tests |
| Failure | AS/cache/event/KMS outage thì route nào reject? | Failure matrix, chaos tests |
| Sender binding | Bearer hay DPoP/mTLS? | Threat model, proof tests |
| Observability | Đo freshness mà không log secret ra sao? | Metrics/audit schema |
| Operations | Ai revoke, ai verify, ai declare contained? | Runbook, ownership |

### 3.1. Decision record ngắn

Một thiết kế không nên chỉ ghi “dùng opaque token + Redis”. Hãy ghi rõ:
- vì sao opaque phù hợp;
- ai là authoritative state owner;
- cache max age theo risk tier;
- revoke enforcement SLO;
- event loss/region partition behavior;
- cách kiểm audience/scope;
- cách xử lý AS outage;
- cách xác minh all-RS deny;
- owner và rollback.

### 3.2. Ví dụ risk tier

Các giá trị dưới đây chỉ minh họa; policy thực tế phải được Security và Product/Data owner phê duyệt.

| Risk tier | Ví dụ | Validation freshness | Khi AS unavailable |
| --- | --- | --- | --- |
| Thấp | Public/non-sensitive read | Positive cache ngắn có TTL rõ | Chỉ dùng fresh evidence nếu policy cho phép |
| Trung bình | User profile/order read | Cache ngắn + push invalidation | Fail closed khi evidence hết hạn |
| Cao | Billing/PII/export | Freshness chặt, invalidation bắt buộc | Reject nếu không có fresh evidence |
| Rất cao | Payout/admin/credential change | Authoritative check/step-up/sender binding | Fail closed |

Không phân loại chỉ dựa vào GET/POST. GET có thể trả PII; POST có thể không tạo side effect nhạy cảm.

## 4. Lộ trình học tiếp theo

Học theo từng chặng. Mỗi chặng có một sản phẩm đầu ra để chứng minh hiểu biết, thay vì chỉ đọc thêm khái niệm.

### Chặng 1 — Củng cố OAuth và token model

Ôn:
- OAuth roles, grants, client types và trust boundaries.
- Access token vs refresh token vs ID token.
- Bearer semantics và token disclosure.
- Opaque reference vs signed JWT.
- Issuer, subject, client, audience, scope, exp, nbf và token type.

**Đầu ra:** vẽ được sequence diagram từ authorization đến protected API và giải thích mỗi thành phần tin ai.

### Chặng 2 — Xây Authorization Server tối thiểu

Thực hành trên local/test environment:
- phát token bằng CSPRNG;
- gắn audience/scope/expiry;
- lưu verifier hoặc state phù hợp;
- triển khai introspection endpoint có caller authentication;
- trả active:false cho token inactive theo contract;
- không log raw token.

**Đầu ra:** một AS test harness có issuance, introspection và state transition rõ ràng.

### Chặng 3 — Xây Resource Server và policy

- Cấu hình Spring Security opaque token resource server.
- Kiểm audience và scope.
- Map scope thành authorities theo policy rõ.
- Tách 401 authentication failure và 403 authorization denial theo semantics ứng dụng.
- Giữ principal tối thiểu, không persist raw bearer credential.

**Đầu ra:** Orders API chỉ cho phép orders:read trên audience orders-api; token Billing không thể truy cập Orders.

### Chặng 4 — Lifecycle, refresh và revoke

- Định nghĩa access-token TTL.
- Thực hiện refresh-token rotation và reuse detection.
- Revoke access token, refresh token, family và grant theo contract.
- Kiểm concurrent refresh/revoke.
- Định nghĩa logout per-device và account-wide response.

**Đầu ra:** test chứng minh token mới bị chặn sau revoke và không có refresh race mint token sau family revoke.

### Chặng 5 — Cache và resilience

- Thêm positive introspection cache với absolute deadline.
- Namespaced cache key theo issuer/caller/audience.
- Thêm authenticated push invalidation và tombstone.
- Chống stale-fill race bằng version/fencing.
- Thiết kế fail-closed cho cache miss khi AS unavailable.
- Đo commit-to-deny theo region.

**Đầu ra:** revocation SLO có metric và test evidence, bao gồm event delay/loss.

### Chặng 6 — Security hardening

- Audit raw token ở DB, Redis, logs, traces, metrics, URL, queue, backups và CI artifacts.
- Bảo vệ HMAC/KMS/client credentials bằng secret manager và least privilege.
- Browser dùng BFF/session cookie khi phù hợp; kiểm HttpOnly, Secure, SameSite và CSRF.
- Native app dùng Keychain/Keystore.
- Backend dùng workload identity và short-lived token.
- DPoP/mTLS proof được kiểm từng request khi áp dụng.

**Đầu ra:** threat model, data-flow map và security review findings có owner.

### Chặng 7 — Production readiness

- Load test introspection QPS, cache hit ratio và AS DB capacity.
- Chaos test AS, Redis, event bus, KMS và regional failover.
- Drill token compromise/revoke family.
- Restore backup và reconcile tombstone.
- Verify long-running jobs/WebSocket/SSE behavior.
- Hoàn thành ADR, runbook, dashboards, alerts và ownership.

**Đầu ra:** release evidence và operational sign-off.

## 5. Capstone: thiết kế một hệ thống opaque token hoàn chỉnh

Dự án cuối module là một hệ thống nhỏ gồm:
- một Authorization Server;
- một browser client hoặc service client;
- một Orders Resource Server;
- một Billing Resource Server;
- một Reports worker;
- một metadata database;
- một introspection cache;
- một event channel cho revocation;
- một secrets/KMS boundary;
- telemetry và test harness.

### 5.1. Kiến trúc mục tiêu

```mermaid
flowchart TB
    C["Client / BFF"] -->|"Authorization flow"| AS["Authorization Server"]
    AS --> DB[("Token / grant state DB")]
    AS -->|"RFC 7009"| RV["Revocation service"]
    C -->|"Bearer token"| O["Orders RS"]
    C -->|"Bearer token"| B["Billing RS"]
    O -->|"RFC 7662"| AS
    B -->|"RFC 7662"| AS
    AS --> OUT["Transactional outbox"]
    OUT --> BUS["Authenticated event channel"]
    BUS --> OC["Orders cache / tombstone"]
    BUS --> BC["Billing cache / tombstone"]
    AS --> KMS["KMS / secret manager"]
    O --> OBS["Metrics / audit / traces"]
    B --> OBS
    RV --> OBS
```

### 5.2. Audience và scope design

Ví dụ permission matrix:

| Client/resource | Audience | Scope | Hành động |
| --- | --- | --- | --- |
| Web BFF → Orders | orders-api | orders:read | Đọc order thuộc user/tenant |
| Web BFF → Orders | orders-api | orders:write | Tạo/cập nhật order theo policy |
| Web BFF → Billing | billing-api | billing:read | Đọc statement của user/tenant |
| Payment operator → Billing | billing-api | payments:approve | Approve payment sau step-up |
| Reports worker → Reports | reports-api | reports:generate | Tạo report theo workload identity |

Scope chỉ là coarse-grained permission. RS vẫn phải kiểm resource ownership, tenant boundary và business policy. Không cấp token có mọi audience/scope chỉ để giảm số lần phát hành.

### 5.3. Capstone acceptance criteria

Capstone đạt khi:
- Token được tạo bằng CSPRNG và có expiry rõ.
- AS chỉ lưu state/verifier cần thiết; không persist raw token nếu không cần retrieval.
- Introspection caller được authenticate và authorize.
- RS kiểm active, issuer, audience, expiry, scope và sender binding.
- Token sai audience bị reject dù active:true.
- Token revoke làm introspection inactive sau visibility bound.
- Cache positive có absolute deadline không vượt expiry.
- Push invalidation authenticated, idempotent, version-aware.
- Stale-fill race không làm token revoked active trở lại.
- AS outage + cache miss không tạo authenticated principal.
- Logs/traces/metrics/CI artifacts không chứa raw token.
- Mọi RS/region trong blast radius có revoke probe.
- Background job kiểm quyền lại trước side effect quan trọng.
- Có test evidence, ADR và runbook.

## 6. Các lab thực hành đề xuất

| Lab | Bài tập | Điều kiện hoàn thành |
| --- | --- | --- |
| 1. Token issue | Tạo token opaque synthetic với entropy cao | Token unique, khó đoán, có expiry |
| 2. Introspection | RS gọi AS bằng caller credential | active và metadata đúng contract |
| 3. Audience/scope | Dùng token sai audience hoặc thiếu scope | RS reject đúng |
| 4. Revocation | Revoke token rồi introspect | active false sau state visibility |
| 5. Refresh family | Rotate và mô phỏng reuse | Family revoke theo policy |
| 6. Cache | Thêm positive cache absolute TTL | Cache không kéo dài freshness |
| 7. Event invalidation | Gửi duplicate/out-of-order event | Tombstone/version giữ deny |
| 8. Stale-fill race | Làm chậm response active trước revoke | Cache write cũ bị fence |
| 9. Failure | Tắt AS/Redis/event bus từng thành phần | Protected route fail theo policy |
| 10. Multi-region | Mô phỏng event lag ở một region | Degraded state và probe hoạt động |
| 11. Secret hygiene | Quét logs/traces/CI với synthetic marker | Không có raw marker ở sink cấm |
| 12. Incident drill | Revoke family và xác minh tất cả RS | Containment evidence đạt SLO |

Không dùng production token hoặc dữ liệu user thật trong lab. Test fixture phải synthetic và không được đưa raw secret vào report.

## 7. Bộ câu hỏi để tự đánh giá năng lực

Bạn nên có thể trả lời rõ ràng các câu hỏi sau mà không cần nhìn code:

1. Opaque token khác JWT ở đâu?
2. Vì sao opaque token vẫn là bearer credential?
3. Khi nào RS cần introspection?
4. active:true có đủ để authorize không?
5. active:false có thể có những nguyên nhân nào?
6. HTTP 503 khác inactive như thế nào?
7. Vì sao introspection endpoint cần authenticate caller?
8. Audience và scope khác nhau thế nào?
9. Vì sao token cần TTL?
10. Expiry khác revocation ra sao?
11. RFC 7009 và RFC 7662 phục vụ hai vai trò nào?
12. Vì sao HTTP 200 revoke không chứng minh mọi RS đã deny?
13. Revoke access token khác revoke refresh-token family thế nào?
14. Khi nào cần revoke grant/client/account?
15. Vì sao refresh-token rotation cần reuse detection?
16. Positive cache tạo stale window thế nào?
17. Vì sao absolute TTL quan trọng?
18. Push invalidation cần authentication/version/idempotency nào?
19. Tombstone ngăn stale-fill race ra sao?
20. Vì sao cache key phải có issuer/caller/audience context?
21. Bloom filter có false positive nghĩa là gì?
22. AS outage + cache miss nên xử lý thế nào?
23. Fail-closed có nghĩa mọi endpoint đều phải sập không?
24. Opaque token có bảo đảm instant revoke không?
25. JWT có thể revoke bằng denylist/version/online check thế nào?
26. DPoP/mTLS proof có thể cache giữa request không?
27. Vì sao không lưu raw token trong principal/logs?
28. Khi nào cần encrypted token vault thay verifier?
29. BFF giúp giảm token exposure trong browser ra sao?
30. HttpOnly có loại bỏ mọi rủi ro XSS không?
31. Vì sao native app cần Keychain/Keystore?
32. Workload identity giảm static secret thế nào?
33. Transactional outbox giải quyết failure nào?
34. Vì sao event bus không tự bảo đảm exactly-once?
35. Stale-fill race xảy ra trong trình tự nào?
36. Multi-region revoke phải probe những gì?
37. In-flight transaction/job có tự dừng sau revoke không?
38. Introspection QPS phụ thuộc protected QPS và cache hit ratio ra sao?
39. Retry storm gây ảnh hưởng gì đến AS?
40. Metric nào đo commit-to-deny?
41. Làm sao chứng minh cache restore không resurrect token?
42. Test nào xác minh wrong audience?
43. Test nào chứng minh no raw token in telemetry?
44. Khi nào incident được coi là contained?
45. Những bằng chứng nào cần có trước production release?

Nếu có câu hỏi chưa trả lời được, quay lại đúng phần liên quan và xây một lab nhỏ để kiểm chứng. Đừng học thuộc tên RFC mà không thể giải thích state transition và failure behavior.

## 8. Checklist production readiness

### Authorization Server

- [ ] Token generation dùng CSPRNG và entropy policy rõ.
- [ ] Token profile, issuer, audience, scope và expiry được định nghĩa.
- [ ] Raw token chỉ được trả qua TLS; không persist/log nếu không cần retrieval.
- [ ] Token verifier/key version và key lifecycle được bảo vệ.
- [ ] Introspection endpoint xác thực và phân quyền caller.
- [ ] RFC 7662 response schema được validate và documented.
- [ ] RFC 7009 revoke behavior được kiểm thử.
- [ ] Refresh rotation/reuse detection và family revoke được định nghĩa.
- [ ] Grant/client/subject disablement semantics rõ.
- [ ] Audit/outbox không chứa credential.

### Resource Server

- [ ] Chỉ tin issuer/introspection endpoint đã cấu hình.
- [ ] Kiểm active, issuer, audience, expiry và scope.
- [ ] Resource/tenant authorization vẫn được thực thi.
- [ ] DPoP/mTLS binding được kiểm từng request nếu áp dụng.
- [ ] Principal/SecurityContext không lưu raw token.
- [ ] Timeout/circuit breaker/retry có giới hạn.
- [ ] Dependency failure không biến thành active/inactive verdict giả.
- [ ] High-risk routes có freshness policy riêng.

### Cache và revocation

- [ ] Cache key namespaced theo issuer/caller/audience/policy.
- [ ] Positive TTL là absolute deadline và bị chặn bởi exp.
- [ ] Cache timeout/503 không bị coi là token verdict.
- [ ] Push event authenticated, idempotent và version-aware.
- [ ] Tombstone có precedence và retention đủ dài.
- [ ] Stale-fill race được ngăn bằng fencing.
- [ ] Event loss có TTL fallback hoặc emergency mode.
- [ ] All RS/regions có probe và revoke enforcement SLO.

### Operations và privacy

- [ ] Logs, traces, metrics, URLs, queues, backups và CI artifacts không có raw token.
- [ ] Secret manager/KMS IAM theo least privilege.
- [ ] Dashboard có AS latency/error, cache age, event lag và revoke lag.
- [ ] Alert có owner/runbook.
- [ ] Restore/replay không làm positive state cũ sống lại.
- [ ] Background jobs/streams có revoke boundary.
- [ ] Incident drill có all-RS verification và no-side-effect evidence.
- [ ] ADR và risk owner chấp nhận tradeoff freshness/availability.

## 9. Chủ đề nâng cao sau module

Sau khi capstone hoàn thành, có thể tiếp tục theo những hướng sau:

- **OAuth Security Best Current Practice:** củng cố threat model, redirect URI, client authentication, PKCE và grant security theo RFC 9700.
- **DPoP và mTLS-bound access tokens:** giảm khả năng sử dụng bearer token bị đánh cắp bằng sender constraint.
- **Token exchange và delegated authorization:** cấp token có audience/scope phù hợp cho downstream service thay vì forward token tùy tiện.
- **Multi-tenant authorization:** tenant isolation, resource ownership, scope mapping và policy versioning.
- **Continuous access evaluation:** phản ứng với thay đổi risk/session/account state sau khi token được phát hành.
- **Workload identity:** giảm static client secrets cho service-to-service.
- **Secrets và key management:** HSM/KMS, rotation, envelope encryption, break-glass và audit.
- **Distributed systems consistency:** outbox, event replay, monotonic version, fencing, cache coherence và disaster recovery.
- **API security:** object-level authorization, rate limiting, abuse detection, idempotency và audit.
- **Formal threat modeling:** attack tree, trust boundary, replay, token theft, confused deputy và blast-radius analysis.

Đây là các hướng mở rộng sau khi nắm vững opaque token lifecycle; không cần triển khai tất cả trong một lần. Chọn theo threat model và sản phẩm thực tế.

## 10. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| AS | Authorization Server, nơi phát hành/quản lý token |
| RS | Resource Server, nơi bảo vệ API/resource |
| Opaque token | Token reference không tự bộc lộ claims cho client/RS |
| Bearer token | Credential mà bên sở hữu có thể dùng theo phạm vi được cấp |
| Introspection | Hỏi AS về trạng thái và metadata token |
| Revocation | Thu hồi hiệu lực token trước expiry |
| Grant | Quyền/authorization context làm cơ sở phát hành token |
| Token family | Nhóm refresh token liên quan qua rotation/lineage |
| Audience | Resource server mà token được phát hành cho |
| Scope | Permission/authority được cấp trong token |
| Positive cache | Cache verdict token active |
| Tombstone | Marker deny có precedence trên positive cache |
| Stale-fill race | Kết quả active cũ ghi cache sau khi revoke đã xảy ra |
| Sender constraint | Ràng buộc token với certificate/key của sender |
| Fail closed | Từ chối protected operation khi không chứng minh được quyền hợp lệ |
| Outbox | Bảng/event record được commit cùng state change để publish đáng tin cậy |
| Revocation SLO | Mục tiêu thời gian từ revoke commit đến enforcement deny |

## 11. Kết luận

Opaque access token là một lựa chọn kiến trúc có giá trị khi hệ thống cần giữ token state tập trung, giảm metadata lộ ra từ token và kiểm tra trạng thái qua introspection. Đổi lại, hệ thống phải vận hành AS như một dependency quan trọng và thiết kế cache/revocation sao cho freshness có giới hạn, đo được và phù hợp risk.

Năng lực cốt lõi sau module không phải là nhớ cấu hình opaquetoken trong Spring. Đó là khả năng giải thích toàn bộ vòng đời credential, xác định trust boundary, giới hạn audience/scope, lựa chọn revoke scope, xử lý cache/event race, fail closed đúng nơi và chứng minh mọi RS ngừng chấp nhận token sau thời gian đã cam kết.

**Bước tiếp theo thực tế:** hoàn thành capstone nhỏ với một AS, hai RS có audience riêng, positive cache ngắn, revoke event và test stale-fill race. Khi có thể đo commit-to-deny, kiểm chứng wrong-audience rejection và chứng minh không rò token vào telemetry, bạn đã chuyển được kiến thức trong module thành một thiết kế có thể review và vận hành.

### Tài liệu chuẩn và tham khảo

**OAuth và token security:**

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, grants, access token và refresh token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token handling và disclosure risk.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke endpoint và token lifecycle.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active status và token metadata.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security best current practice.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS sender constraint.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange và delegation.

**Framework và security engineering:**

- [Spring Security — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque token introspection integration.
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): principal và SecurityContext.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth security controls.
- [OWASP API Security Top 10](https://owasp.org/www-project-api-security/): API authorization threats.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle và access control.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive data in logs.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): telemetry attribute guidance.

*Các token, client, issuer, audience, endpoint, TTL, scope và hệ thống trong bài là ví dụ tổng hợp. Đối chiếu implementation/contract của AS, phiên bản Spring Security và threat model của sản phẩm trước khi áp dụng. Đây là bài tổng kết/lộ trình học; các lab và test nêu ra là đề xuất thực hành, không phải tuyên bố đã được chạy.*
