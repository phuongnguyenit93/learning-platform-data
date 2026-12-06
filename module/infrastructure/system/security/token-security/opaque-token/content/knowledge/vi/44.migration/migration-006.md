# Chuyển resource server

## 1. Bài toán chuyển Resource Server trong hệ thống opaque token

**Resource Server (RS)** là API/service bảo vệ tài nguyên và quyết định một request có được phép truy cập hay không sau khi xác thực access token. Trong OAuth 2.0, Authorization Server (AS) cấp token và cung cấp thông tin kiểm tra; RS opaque-token thường gọi **introspection endpoint** (RFC 7662) để xác minh token có active hay không và lấy metadata cần thiết như issuer, subject, audience, scope, expiry.

**Chuyển resource server** là thay đổi có kiểm soát một API/resource workload từ RS cũ sang RS mới, hoặc chuyển cách RS xác thực token (ví dụ từ JWT self-validation sang opaque introspection), trong khi giữ đúng ranh giới tài nguyên, quyền truy cập, tenant isolation và hành vi revocation. Đây là thay đổi của **data plane** (nơi nhận request và phục vụ API) cùng **security contract** giữa clients, AS, gateway và RS.

Một cuộc migration không chỉ là deploy service mới rồi đổi DNS. Nếu RS mới dùng audience khác, client có thể gửi token cũ không còn dành cho resource đó. Nếu AS client registration mới thiếu quyền introspect, RS có thể không xác minh được token. Nếu cache mới quá dài, token đã revoke có thể còn được chấp nhận. Nếu route cũ vẫn mở, attacker có thể bypass policy mới bằng endpoint cũ.

### 1.1. Phạm vi bài học

Bài thuộc chương **Migration** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Trọng tâm là di chuyển một resource/API workload giữa các RS hoặc thay implementation xác thực sang opaque-token introspection. Bài cũng xử lý tình huống chuyển từ legacy JWT Resource Server sang opaque-token Resource Server, nhưng giữ rõ hai cách xác minh riêng biệt.

### 1.2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt AS, RS cũ, RS mới, API gateway, OAuth client và resource/audience identity.
2. Lập inventory các clients, issuers, token formats, audiences, scopes, endpoints và trust dependencies.
3. Thiết kế blue-green, strangler, canary hoặc dual-run migration theo risk.
4. Xác định token hiện tại còn dùng được ở RS mới hay cần AS cấp token mới.
5. Cấu hình introspection endpoint, RS caller credentials, TLS/mTLS và policy cho RS mới.
6. Kiểm soát cache freshness, revocation, error semantics và rollback.
7. Đo traffic, authentication/authorization decisions, side effects và coverage trong thời gian cutover.
8. Thực hiện migration có thể kiểm chứng bằng integration tests, probes, runbook và acceptance criteria.

### 1.3. Một kiến trúc trước và sau

~~~mermaid
flowchart LR
    C[OAuth clients] --> G[API Gateway]
    G --> OLD[Legacy Resource Server]
    OLD --> AS[Authorization Server]
    G -. target after migration .-> NEW[New Opaque Resource Server]
    NEW -->|RFC 7662 introspection| AS
    AS --> DB[(Token and grant state)]
~~~

Sơ đồ chỉ mô tả một logical API được chuyển từ RS cũ sang RS mới. Trong thời gian migration, hai RS có thể cùng tồn tại; điều đó **không** có nghĩa cả hai được phép thực thi bất kỳ policy nào. Cả hai phải cùng xác minh resource identity, audience, scope và tenant authorization theo contract đã phê duyệt.

## 2. Phân biệt các loại migration

Không phải thay đổi nào có chữ “resource server” cũng là cùng một migration. Trước khi chọn chiến lược, hãy xác định chính xác điều gì thay đổi.

| Loại migration | Ví dụ | Ảnh hưởng chính |
| --- | --- | --- |
| **Deployment migration** | Chuyển Orders API từ cluster A sang cluster B | Network, TLS, service identity, routing, availability |
| **Implementation migration** | RS JWT validation sang opaque introspection | Token verification, AS dependency, cache/revocation |
| **Resource identity migration** | Đổi resource identifier/audience | AS issuance, client token requests, authorization |
| **Issuer migration** | Chuyển sang AS/issuer mới | Trust, client registration, token state, introspection |
| **API ownership migration** | Chuyển API từ service A sang service B | Data ownership, authorization policy, audit |
| **Tenant topology migration** | Chuyển tenant sang RS/region khác | Tenant routing, audience, data residency, isolation |
| **Endpoint migration** | Đổi DNS/base path/gateway route | Client compatibility, redirects, network policies |
| **Token format migration** | JWT sang opaque hoặc ngược lại | Verifier, token issuance, coexistence and rollback |

Một project có thể đồng thời thay deployment và token format. Khi đó cần chia migration thành các thay đổi nhỏ có thể kiểm chứng; nếu gộp issuer, audience, route, database và token format trong một cutover, khi xảy ra lỗi sẽ khó biết lớp nào gây ra sự cố.

### 2.1. Các thành phần không nên đánh đồng

- **AS** cấp token, duy trì trạng thái token/grant và trả lời introspection/revocation theo quyền của caller.
- **RS cũ** là điểm thực thi hiện tại; có thể đang tự verify JWT hoặc gọi AS introspection.
- **RS mới** phải triển khai đúng security contract và có identity riêng.
- **API gateway** định tuyến request, có thể terminate TLS, enforce policy hoặc chỉ làm reverse proxy. Phải xác định chính xác trách nhiệm.
- **OAuth client** xin token và gửi token tới resource; nó không tự quyết định token có audience nào được RS chấp nhận.
- **Resource/audience** là định danh tài nguyên mà token được cấp cho. Nó không nhất thiết là hostname, IP hay deployment name.
- **Token** là credential; không phải bản ghi business data hoặc resource instance có thể copy sang server mới.

### 2.2. Chọn câu hỏi đúng trước khi làm

Migration cần trả lời bốn câu hỏi:

1. **Cùng một logical resource hay resource mới?** Nếu chỉ chuyển cluster nhưng API vẫn là Orders cùng security boundary, logical audience có thể giữ nguyên. Nếu Payments API trở thành một resource khác, phải đánh giá audience mới.
2. **Cùng issuer hay issuer mới?** Nếu giữ AS, token state và introspection authority có thể vẫn ở AS cũ. Nếu đổi AS, cần migration issuer/trust/token state riêng.
3. **Cùng token format hay khác?** JWT self-validation và opaque introspection có dependency, cache, error semantics khác nhau.
4. **Có overlap không?** Nếu RS cũ và mới cùng phục vụ traffic trong giai đoạn chuyển tiếp, cả hai phải có policy tương thích và audit riêng.

### 2.3. Phạm vi và điều không được suy diễn

- Chuyển DNS không tự chuyển audience.
- Chuyển pod không tự chuyển token issuer.
- Copy database user/session không tự làm opaque token active trong AS.
- Token `active:true` không đảm bảo scope/audience/tenant ACL cho phép hành động.
- RS mới có introspection credential hợp lệ không đồng nghĩa có quyền introspect mọi token.
- Deploy RS mới thành công không chứng minh route cũ đã bị đóng.

## 3. Lập inventory và baseline trước migration

### 3.1. Inventory của hệ thống hiện tại

Thu thập dữ liệu từ owners/configuration/observability đã được phê duyệt:

| Nhóm | Thông tin cần ghi |
| --- | --- |
| RS hiện tại | Service ID, deployment, owner, region, endpoints |
| API | Paths/methods, data ownership, critical actions |
| AS | Issuer, introspection/revocation endpoints, availability contract |
| Clients | Client ID, grant type, token request behavior |
| Token | Format, issuer, audience, scope, exp, sender binding |
| Verification | JWT verifier hay introspector, cache TTL, failure policy |
| Caller identity | RS client registration, Basic/mTLS credentials, privileges |
| Network | DNS, ingress, service mesh, egress, firewall, TLS trust |
| Authorization | Scope mapping, roles, tenant/object ACL |
| Revocation | Logout, grant revoke, event/cache invalidation |
| Observability | Request rates, error rates, p95/p99, traces, audit |
| Dependencies | DB, queues, downstream services, secrets, scheduled jobs |
| Compliance | Data residency, retention, audit and approval constraints |

Không lưu raw access token, refresh token, private key, client secret hoặc Authorization header trong inventory. Dùng references có phân quyền và synthetic fixtures.

### 3.2. Baseline traffic và business behavior

Đo trước khi cutover:

- Request volume theo endpoint, client class, region và tenant class.
- Success/error/latency, p95/p99 và saturation.
- Token authentication result: active/inactive/verification unavailable.
- Authorization result: insufficient scope, wrong audience, tenant/object deny.
- Introspection calls, cache hit/miss, upstream errors và AS latency.
- Revocation propagation lag và stale positive cache incidents.
- Side effects: orders, payments, exports, events, notifications.
- Scheduled/background jobs và asynchronous consumers dùng credential nào.

Một baseline chỉ đếm HTTP 2xx/4xx có thể che sự khác biệt giữa authentication fail, business authorization deny và dependency outage.

### 3.3. Chụp policy snapshot

Trước khi chuyển, lưu **phiên bản có kiểm soát** của các policy cần tương đương:

~~~text
issuer allowlist
resource/audience identifiers
accepted token profiles/formats
required scopes per route and method
tenant/object authorization rules
sender-constraining requirements
introspection caller permissions
cache freshness and fail-closed policy
error mapping and audit event contract
~~~

Snapshot giúp so sánh behavior cũ/mới và review thay đổi có chủ đích. Không copy secret values vào snapshot.

### 3.4. Chọn owner và migration boundary

Mỗi API route phải có:

- Owner của business/data.
- Owner của token/resource authorization.
- Owner của gateway/routing.
- Owner của AS registration/introspection.
- Owner của observability/incident response.
- Người phê duyệt rollback/traffic cutover.

Nếu một path vẫn được phục vụ bởi RS cũ nhưng data mutation do RS mới sở hữu, cần xác định rõ ai là enforcement point và chống double execution.

## 4. Security contract giữa client, AS và Resource Server mới

### 4.1. Issuer

RS mới phải chỉ chấp nhận issuer được cấu hình tin cậy. Không lấy issuer/introspection URL từ untrusted token input hoặc request header rồi gọi outbound tùy ý. Nếu hỗ trợ nhiều AS, map issuer → endpoint, trust material, caller identity và expected resource theo registry đáng tin.

### 4.2. Audience/resource

Token cần dành cho resource identity mà RS mới bảo vệ. Audience có thể là một logical identifier như:

~~~text
https://api.example.com/orders
~~~

Đây chỉ là giá trị minh họa. Nếu RS mới chỉ là deployment mới của cùng Orders resource, có thể giữ logical audience cũ sau khi review contract. Nếu RS mới bảo vệ resource khác hoặc tách security boundary, cần audience mới và AS phải cấp token tương ứng. Không tự thêm audience ở RS để “cho token cũ chạy”.

### 4.3. Scope

Mapping scope phải giữ semantic:

| Action | Scope minh họa | Enforcement |
| --- | --- | --- |
| Đọc order | orders.read | GET/read-only |
| Tạo order | orders.write | POST/create |
| Hủy order | orders.cancel | Cancel policy |
| Admin export | orders.export | Privileged route + additional ACL |

RS mới phải xác minh scope ở đúng route/method và business object. Không chỉ kiểm token có bất kỳ scope nào. Nếu đổi tên scope, cần mapping/version và client migration có phê duyệt; không âm thầm mở quyền rộng hơn.

### 4.4. Tenant và object authorization

Token có thể có tenant context, nhưng RS vẫn phải kiểm user/client có quyền với tenant/object thực tế. Không tin `X-Tenant-ID` do client tự gửi mà chưa authorize. Khi chuyển RS, phải bảo toàn ownership checks, row-level restrictions, data filtering và audit identity.

### 4.5. Sender constraint

Nếu token bound với mTLS certificate hoặc DPoP key, RS mới phải giữ đúng proof enforcement. Không biến certificate-bound token thành Bearer thuần trong migration. Gateway TLS termination cần delegated-proof contract đáng tin, không dựa vào forwarded header tự do.

### 4.6. Contract test giữa AS và RS mới

Với synthetic test tokens, kiểm:

- Correct issuer và audience trả `active:true` cùng metadata hợp lệ.
- Unknown/inactive/expired token không tạo principal.
- Wrong audience bị reject cho resource mới.
- Thiếu scope bị deny ở action tương ứng.
- AS caller không có quyền introspect token bị từ chối.
- AS timeout/TLS/401/403 được phân biệt với `active:false`.
- Certificate/DPoP proof vẫn được kiểm nếu token bound.
- Response thiếu/malformed `active` không được hiểu là active.

## 5. Thiết kế target Resource Server trước khi chuyển traffic

### 5.1. Target architecture

~~~text
API Gateway / trusted ingress
  -> Request authentication
       -> Bearer token extraction
       -> OpaqueTokenIntrospector
            -> approved AS introspection endpoint
            -> RS caller authentication (client credential or mTLS)
            -> bounded cache (if enabled)
       -> Authentication principal
  -> Authorization
       -> issuer/audience/time
       -> scope
       -> tenant/object ACL
       -> sender proof (if bound)
  -> Business service and data owner
  -> Audit/metrics/traces
~~~

Đừng đặt toàn bộ logic vào controller. Authentication phải được enforce trước business action, còn authorization cần context của route/object/tenant. Nếu gateway đã enforce token, RS cần explicit trusted delegation contract và bảo vệ direct-access path; không mặc định request đi qua gateway.

### 5.2. Resource identity bền vững

Tách logical resource ID khỏi physical deployment:
 
~~~text
Logical resource: orders-api
Audience:         https://api.example.com/orders
Old deployment:   orders-v1.cluster-a.internal
New deployment:   orders-v2.cluster-b.internal
Public route:     https://api.example.com/orders
~~~

Nếu security boundary và resource semantics không đổi, giữ audience có thể giúp client không phải xin token mới chỉ vì backend hostname đổi. Tuy nhiên cần xác nhận AS, clients và RS đều dùng cùng logical resource identifier. Không giữ audience cũ nếu RS mới thực sự bảo vệ resource khác.

### 5.3. Tách authentication và authorization

RS mới nên có các kết quả rõ:

~~~text
AUTHENTICATED:
  token active, issuer/time valid, required token profile satisfied

AUTHORIZED:
  audience/resource matches, scope permits action,
  tenant/object ACL and business policy pass

DENIED:
  invalid/inactive token, wrong audience, missing scope,
  invalid sender proof or business ACL failure

UNAVAILABLE:
  cannot obtain a trusted authentication decision from AS
~~~

Một token có active:true chỉ hỗ trợ authentication; nó không phải quyền truy cập mọi route. Một AS outage là trạng thái không thể xác minh, không được biến thành active:true.

### 5.4. Phân ranh data ownership

Khi chuyển API giữa services, xác định:

- RS nào là authoritative writer cho dữ liệu.
- RS cũ chỉ còn read-only hay vẫn có mutation route.
- Background jobs dùng principal/service credential nào.
- Events/outbox có được phát từ cả hai RS không.
- Idempotency keys có ngăn duplicate side effects không.
- Database permissions có giới hạn service cũ sau cutover không.

Hai RS cùng chấp nhận request không đồng nghĩa được phép cùng ghi một business transaction.

## 6. Chọn chiến lược migration

### 6.1. Blue-green

Triển khai RS mới (green) song song với RS cũ (blue). Test green qua internal route/canary, sau đó chuyển traffic theo từng phần và giữ rollback window có kiểm soát.

Phù hợp khi API contract tương thích, RS mới độc lập, có traffic splitting và data ownership không tạo double-writes. Cả blue và green cùng có thể chấp nhận token trong overlap; vì vậy security policies và cache freshness phải tương đương.

### 6.2. Strangler / route-by-route

Chuyển từng API path hoặc nhóm resource nhỏ sang RS mới, để phần còn lại ở RS cũ. Phù hợp monolith/API lớn, nhưng gateway route table và authorization ownership phải rõ. Một route không được vừa được enforce ở gateway cũ vừa bỏ qua ở RS mới.

### 6.3. Canary theo client/tenant/region

Bắt đầu với internal client, synthetic tenant hoặc tỷ lệ traffic nhỏ. Mở rộng chỉ khi:
 
- Authn/authorization outcomes phù hợp baseline.
- Introspection latency/error và cache metrics trong SLO.
- Không có cross-tenant access hoặc unexpected business side effects.
- Revocation behavior được kiểm trong overlap.
- Rollback path đã được thử.

Không chỉ chọn canary bằng random percentage nếu tenant/client có data residency hoặc compliance constraint riêng.

### 6.4. In-place replacement

Thay RS process/service sau cùng endpoint. Dễ về routing nhưng rollback khó hơn nếu schema/data contracts đổi cùng lúc. Dùng khi service stateless, deployment reversible, API/security contract không thay và health gates đủ rõ.

### 6.5. Dual-run / shadow traffic

Shadow request có thể so sánh response hoặc policy decision mà không trả response mới cho client. **Không chạy business side effects hai lần.** Cần:
 
- Không ghi DB/queue/email/payment.
- Dùng synthetic/readonly data hoặc dry-run policy.
- Không gửi raw production token sang hệ thống không được phép.
- Giới hạn PII trong shadow logs.
- Không để shadow RS thực thi privileged action.
- Định nghĩa cách so sánh 401/403/5xx mà không coi mọi khác biệt là lỗi.

### 6.6. Dual token format trong thời gian chuyển tiếp

Nếu RS cũ xác minh JWT còn RS mới dùng opaque token, có thể cần cả hai profiles trong một giai đoạn. Chỉ hỗ trợ dual format khi contract rõ:

| Token profile | Cách verify | Nơi áp dụng |
| --- | --- | --- |
| Legacy JWT | Signature, issuer, audience, time, key trust | Explicit legacy path/policy |
| New opaque | AS introspection, active, issuer/aud/scope/time | New opaque path/policy |

Không fallback từ JWT verification fail sang opaque introspection (hoặc ngược lại) chỉ để “thử cho qua”. Không route security policy bằng prefix/token shape không đáng tin. Ưu tiên endpoint/client profile tách biệt hoặc allowlist issuer/profile rõ; mỗi verifier phải fail closed. Khi dual support kết thúc, remove legacy verifier và credentials.

### 6.7. Chọn chiến lược theo điều kiện

| Điều kiện | Chiến lược thường phù hợp |
| --- | --- |
| Service stateless, route tương thích | Blue-green |
| Nhiều API/path và nhiều owners | Strangler |
| Multi-tenant/region cần rollout theo cohort | Canary |
| Chỉ thay implementation bên trong một service | In-place staged release |
| Cần so behavior không ảnh hưởng client | Shadow/dry-run |
| JWT→opaque cần client/AS thay đổi dần | Dual-profile theo policy, sau đó retire legacy |
| Resource/audience thay đổi | Token re-issuance và phased client migration |

## 7. Token có được “chuyển” từ RS cũ sang RS mới không?

### 7.1. Token không thuộc về một pod

Access token được AS phát cho một resource/audience và policy cụ thể. Chuyển deployment không có nghĩa copy token từ RS cũ sang RS mới. Với opaque token, authoritative state nằm ở AS; RS chỉ nhận chuỗi token từ request và hỏi AS qua introspection.

Nếu cùng AS, cùng issuer, cùng logical audience, token còn active, đúng scope và sender constraint, RS mới **có thể** chấp nhận token cũ theo contract. Không cần tạo token mới chỉ vì hostname/pod/cluster đổi.

### 7.2. Khi nào cần token mới?

| Thay đổi | Token cũ có thể tiếp tục dùng? |
| --- | --- |
| Cluster/pod đổi, logical resource giữ nguyên | Có thể, nếu issuer/audience/policy/route tương thích |
| DNS/base URL đổi nhưng audience logical không đổi | Có thể, nếu AS/clients/RS contract thống nhất |
| Audience/resource identifier đổi | Thường cần token mới dành cho audience mới |
| Issuer/AS đổi | Cần token từ issuer mới hoặc trusted migration contract; không tự copy state |
| Scope semantics đổi | Có thể cần token mới hoặc policy/version mapping rõ |
| Sender-bound certificate/DPoP key đổi | Thường cần token mới bound với key/cert mới |
| Token expired/revoked | Không được giữ alive bằng migration |
| Client registration/caller credential đổi | RS introspection caller auth có thể phải rotate, user token không tự đổi |
| AS token store không được migrate | RS mới không thể giả định opaque token active |

### 7.3. Audience là resource identity, không phải route string

Ví dụ cùng một Orders API chuyển từ cluster A sang B nhưng logical audience vẫn là https://api.example.com/orders. Token cũ có thể tiếp tục hợp lệ nếu mọi resource policy giữ nguyên.

Nếu chuyển endpoint /orders thành API mới /fulfillment với quyền/data boundary khác, không nên giữ audience cũ chỉ để client không phải xin token mới. Cấp token có audience mới qua AS và client yêu cầu resource đúng.

### 7.4. Không sửa opaque token ở RS

RS không được decode hoặc rewrite opaque token để thêm audience/scope/issuer. Nó cũng không được tự tạo introspection response active:true cho token chưa biết. Những thay đổi token metadata phải do AS phát hành theo grant/client authorization.

### 7.5. Chuyển AS/issuer là migration riêng

Nếu RS mới chuyển sang AS khác:
 
- Cấu hình issuer allowlist và endpoint mới theo trust registry.
- Thiết lập client registration và introspection authorization mới.
- Quyết định old/new token overlap, token lifetime và revocation handling.
- Nếu state migration được hỗ trợ, cần authoritative import/export, identifier mapping và audit; không copy raw opaque strings rồi coi state đồng bộ.
- Client xin token từ issuer mới theo contract.
- Retire old issuer only after token/refresh/grant overlap hết hoặc bị revoke theo policy.

Một opaque token của AS cũ không tự được AS mới nhận biết. Không gửi token cũ tới introspection endpoint mới nếu không có migration contract được thiết kế và bảo vệ.

## 8. Introspection contract và RS caller identity

### 8.1. AS client registration mới

Mỗi RS nên có caller identity rõ, ví dụ orders-rs-v2. Cấp quyền introspect đúng issuer/resource/token profile cần thiết; không reuse một credential toàn quyền cho mọi RS. Quyền revoke endpoint tách riêng; RS thường không cần quyền revoke user tokens chỉ để xác thực request.

### 8.2. Introspection endpoint cố định và được xác thực

RS mới phải:
 
- Gọi AS endpoint đã được cấu hình/allowlist.
- Dùng TLS với CA chain và hostname verification.
- Authenticate caller bằng phương thức AS đăng ký (client secret, private_key_jwt, mTLS hoặc profile phù hợp).
- Gửi token trong POST form body theo contract RFC 7662, không trong URL/query.
- Có connect/read/overall timeout và bounded retry.
- Không forward token/credentials qua redirect tới origin khác.
- Parse response đúng schema, fail closed khi malformed.
- Redact token, client secret và sensitive metadata khỏi logs/traces.

### 8.3. AS 401/403 khác token inactive

- AS trả HTTP 200 với active:false: token không active trong context/caller; RS từ chối.
- AS trả 401 do RS caller credentials sai: RS không xác minh được token; cần sửa caller registration/secret/cert.
- AS trả 403 vì RS không được introspect resource đó: policy/config issue.
- AS timeout/5xx/TLS error: verification unavailable.
- AS trả active:true nhưng audience/scope không phù hợp: RS từ chối theo policy.

Không map mọi lỗi upstream thành invalid_token; nếu client nhận sai status, họ có thể refresh/login storm khi lỗi thực chất là RS-AS dependency outage.

### 8.4. Introspection response là security contract

RS mới cần kiểm:

- active tồn tại và là Boolean.
- Issuer/resource metadata phù hợp profile.
- Audience có kiểu/giá trị hợp lệ.
- Scope parsing chính xác và không tăng quyền.
- Expiry/not-before được áp dụng theo contract.
- cnf/sender binding được enforce nếu token bound.
- Unknown attributes không làm bypass authorization.
- Sensitive metadata chỉ được expose cho caller có quyền.

### 8.5. Test bằng AS staging và synthetic tokens

Tạo test tokens theo profile:
 
- Active đúng audience/scope.
- Active sai audience.
- Active thiếu scope.
- Inactive/revoked.
- Expired.
- Sender-bound với certificate/key đúng và sai.
- Token do issuer khác phát.
- Caller RS không có quyền introspect.
- AS outage/timeout/malformed response.

Không dùng raw production access tokens để test route mới.

## 9. Cache, revocation và freshness khi RS cũ/mới cùng tồn tại

### 9.1. Hai RS có thể nhìn thấy hai trạng thái khác nhau

Trong overlap, RS cũ và RS mới có cache riêng:

~~~text
t0 AS commits T1 = REVOKED.
t1 RS-old cache still contains active=true.
t2 RS-new cache miss -> fresh introspection -> active=false.
t3 RS-old may still accept T1 until its freshness boundary.
~~~

Không thể kết luận migration an toàn chỉ vì RS mới từ chối token. RS cũ vẫn là enforcement point cho các route còn trỏ tới nó.

### 9.2. Cache key phải bao gồm security context

Cache key/entry nên phân biệt tối thiểu theo issuer và token identity, đồng thời bảo đảm không dùng nhầm kết quả giữa các resource/caller contexts nếu AS introspection visibility phụ thuộc caller. Cân nhắc:
 
- Issuer/AS identity.
- Token reference/key (không log raw token).
- Resource/audience context khi policy yêu cầu.
- RS caller/client context nếu response khác theo caller.
- Policy/config generation.
- Expiration và absolute hard TTL.
- Sender-binding confirmation nếu token profile có.

Không chia sẻ positive cache entry giữa RS khác nhau chỉ vì token string giống nhau. Một introspection result visible cho Orders caller có thể không đủ cho Payments caller.

### 9.3. Hard TTL không vượt token lifetime

Positive cache expiry phải là minimum của configured TTL và token time remaining:

\[
t_{\mathrm{cache-expiry}}=
\min(t_{\mathrm{now}}+\mathrm{positiveTTL},
t_{\mathrm{token-exp}}-\mathrm{safetyMargin})
\]

Nếu AS response không cung cấp exp trong profile, RS cần policy bounded TTL rõ; không tự kéo dài vô hạn. Không dùng sliding expiration làm token cũ tiếp tục active mãi khi cache hit liên tục.

### 9.4. Revocation trong giai đoạn dual-run

Khi AS revoke token:
 
- RS mới cần thấy inactive qua fresh introspection hoặc invalidation signal đáng tin.
- RS cũ cũng phải có cache invalidation/freshness policy tương đương.
- Gateway có thể có session/token cache riêng cần kiểm.
- Downstream service có thể tự cache authentication context.
- In-flight request trước revoke cần policy riêng.
- Background jobs/export jobs đã enqueue cần reauthorize theo domain policy.

Audit cần tách AS commit, event publish, cache apply và first observed deny; một ACK của RS mới không chứng minh RS cũ đã cập nhật.

### 9.5. Cache migration không mang theo stale decisions

Không export/import positive cache entries từ RS cũ sang RS mới nếu:
 
- Entry thiếu issuer/audience/client context.
- Không biết thời điểm introspection/freshness.
- Policy version khác.
- Cache key chứa raw token ở một store không được phép.
- Revocation events trong khoảng transfer có thể bị bỏ lỡ.

Nếu cần warm-up, RS mới nên introspect lại hoặc import entries có version/freshness/issuer binding và reconcile với AS theo contract.

### 9.6. AS outage và failure policy

- Cache miss + AS unavailable: fail closed.
- Cache hit còn hard TTL: chỉ dùng nếu outage policy/risk class cho phép.
- Cached inactive result: tiếp tục deny theo policy.
- AS HTTP 401 do RS caller credential: dependency/configuration error, không phải user token invalid.
- AS HTTP 200 active:false: token không active trong caller context.
- Malformed response: verification unavailable/fail closed.
- Không fallback sang legacy JWT verifier chỉ vì opaque introspection timeout, trừ khi token profile/issuer được định tuyến riêng từ trước và không downgrade trên verification failure.

### 9.7. Định nghĩa migration freshness SLO

Đặt mốc rõ:
 
- Bắt đầu: AS authoritative commit hoặc revoke response theo contract.
- Kết thúc: RS enforcement point đã apply invalidation hoặc fresh check deny.
- Phạm vi: mọi expected RS instances/regions/routes.
- Ngoại lệ: request đã qua authn trước commit, nếu policy cho phép.
- Coverage: expected consumers vs observed acknowledgments.
- Missing evidence: UNKNOWN/OVERDUE, không lag bằng 0.

Một p99 tốt của RS mới không che việc RS cũ hoặc một region vẫn chấp nhận token đã revoke.

## 10. Chuyển clients và token issuance theo resource mới

### 10.1. Khi endpoint đổi nhưng audience giữ nguyên

Nếu logical resource identity không đổi, client có thể chỉ cần đổi API base URL/DNS theo rollout. AS tiếp tục cấp token dành cho cùng audience; RS mới introspect qua cùng AS và enforce cùng scope. Phải xác minh gateway/RS route không biến token thành credential dùng cho resource khác.

### 10.2. Khi audience đổi

Nếu RS mới là resource khác, AS phải cấp token có audience/resource mới. Client cần thay đổi token request (ví dụ resource indicator theo AS hỗ trợ), lấy token mới và xử lý overlap:

~~~text
Client obtains T_old for aud=orders-api-v1.
Client obtains T_new for aud=orders-api-v2 after AS authorization.
Client canary sends T_new to new RS.
New RS verifies aud=orders-api-v2 and required scope.
Old route stops accepting T_old after migration window.
AS revokes T_old or lets it expire according to policy.
~~~

Không cho RS mới chấp nhận T_old chỉ bằng cách bỏ audience check. Không giả định client có thể xin bất kỳ audience nào; AS phải authorize client/grant cho resource đó.

### 10.3. Client rollout theo cohort

Chia clients theo owner/criticality:
 
- Internal services.
- Mobile/web applications.
- Partner integrations.
- Batch jobs/worker workloads.
- Admin/privileged clients.
- Legacy clients không còn được maintain.

Với mỗi cohort ghi token request profile, deploy lead time, rollback behavior, owner và deadline retire old endpoint. Không bật new RS cho mọi client cùng lúc nếu thiếu telemetry/rollback capacity.

### 10.4. Access token và refresh token khác nhau

Access token mới có thể được cấp theo audience/scope mới; refresh token/grant có policy riêng. Không copy refresh token vào client store khác hoặc dùng refresh credential của client khác. AS quyết định grant hiện tại có thể xin token resource mới hay cần consent/reauthorization.

### 10.5. Token format migration JWT→opaque

1. AS cấp opaque tokens cho client cohort đã chuyển.
2. RS mới dùng introspection cho opaque profile.
3. RS legacy tiếp tục verify JWT theo legacy issuer/key/audience policy trong overlap.
4. Client dần ngừng yêu cầu/sử dụng JWT.
5. Quan sát JWT traffic giảm về 0 theo cohort/region.
6. Thu hồi hoặc chờ hết hạn legacy tokens theo policy.
7. Xóa JWT verifier, signing-key dependencies và legacy route sau acceptance.

Không parse opaque token như JWT, không giả định JWT có thể introspect nếu AS không hỗ trợ profile đó, và không dùng format switch làm cớ accept token không xác minh được.

### 10.6. Token format migration opaque→JWT

Nếu target mới dùng JWT self-validation, cần chuẩn bị JWKS/key rotation/issuer/audience/signature policy và revocation trade-off khác. Không giữ opaque introspection assumptions cho JWT. JWT offline validation có thể không phản ánh revocation tức thì; cần policy TTL/revocation strategy phù hợp.

### 10.7. API contract compatibility

Nếu client đổi URL/path/version, kiểm:
 
- HTTP methods/status/error response contract.
- Bearer challenge và insufficient_scope semantics.
- Pagination/idempotency/rate limits.
- Correlation/request IDs và audit identity.
- CORS/cookies nếu có browser client.
- Retry behavior, timeout and duplicate mutation protection.
- Versioning/deprecation headers and support window.

Một security migration không nên âm thầm đổi business API response khiến clients retry mutation và tạo duplicate records.

## 11. Gateway, DNS và network cutover

### 11.1. Route migration là security boundary

Gateway có thể chuyển traffic, enforce authentication, terminate TLS, strip/forward headers, apply rate limits và route theo path/host/tenant/canary cohort. Nếu RS mới được thiết kế để tự introspect, gateway không nên bỏ Authorization header hoặc thay bằng identity header chưa được xác thực. Nếu gateway là enforcement point duy nhất, phải bảo vệ direct-access path tới RS mới và downstream.

### 11.2. Thứ tự deploy route

~~~text
1. Deploy new RS with route not publicly reachable.
2. Establish network policy and AS egress/TLS trust.
3. Configure new AS caller registration and credentials.
4. Validate new RS with synthetic tokens and direct protected tests.
5. Configure gateway route for internal/canary cohort.
6. Verify headers, peer identity, audience, scope and tenant ACL.
7. Expand traffic gradually.
8. Drain old route and monitor remaining calls.
9. Close old direct endpoint/network path.
~~~

Không public RS mới trước khi authentication/authorization ready. Không đóng route cũ trước khi clients/background jobs chuyển xong nếu chưa có fallback được phê duyệt.

### 11.3. DNS TTL không phải cutover guarantee

DNS caching, connection pools, mobile clients, proxies và service discovery có thể giữ old endpoint lâu hơn TTL. Cần route telemetry theo backend identity, không chỉ DNS propagation status. Client hardcoded IP hoặc cached connection có thể tiếp tục gọi RS cũ.

### 11.4. Header forwarding

Nếu gateway terminate TLS, xác định:
 
- Gateway có verify original client certificate không?
- Forwarded headers có bị strip/overwrite không?
- RS chỉ tin gateway identity qua authenticated internal mTLS?
- Client có thể bypass gateway để gửi header giả không?
- Assertion có integrity, audience và freshness không?

Không tin X-Forwarded-User/X-Client-Cert/X-Tenant-ID nếu request không đến từ trusted proxy theo cấu hình.

### 11.5. Egress và firewall

RS mới cần egress tới đúng AS introspection endpoint, DNS, CA/secret manager nếu cần. Egress mở rộng quá mức có thể làm token bị gửi nhầm endpoint. Chỉ allowlist approved AS origins; không nhận introspection URL từ token/client input.

### 11.6. Close old route đúng lúc

Sau khi chuyển:
 
- Gateway route old disabled hoặc chuyển deprecation theo policy.
- Direct access old RS bị chặn ở network layer.
- Old RS caller credential/introspection registration được retire khi không còn workload.
- Legacy JWT verifier/token endpoint policy được retire khi cohort hoàn tất.
- Logs/metrics xác nhận không còn old traffic trong đủ observation window.
- Old pods/data access bị thu hồi theo change plan.

Không để old endpoint “tạm thời” mở vô hạn; đó là bypass path có thể giữ policy cũ yếu hơn.

## 12. Kế hoạch rollout theo giai đoạn

### 12.1. Phase 0 — Discovery và approval

Deliverables:
 
- Inventory clients/RS/AS/routes/token profiles.
- Logical resource/audience and scope contract.
- Data ownership and side-effect map.
- Threat model, failure policy, SLO.
- Owners, change approval, rollback authority.
- Synthetic test tokens and test environment.

### 12.2. Phase 1 — Build target RS

- Cấu hình AS issuer/introspection endpoint cố định.
- Tạo RS caller registration riêng, least privilege.
- Cấu hình TLS/mTLS và secret handling.
- Implement authentication, audience/scope, tenant/object ACL.
- Configure cache hard TTL/fail-closed.
- Add metrics, logs/traces redaction, audit.
- Build integration tests for AS errors and revocation.

### 12.3. Phase 2 — Validate without production traffic

- Unit/security tests.
- AS staging introspection with synthetic tokens.
- HTTPS/mTLS integration test.
- Gateway/network bypass test.
- Multi-tenant and wrong-audience tests.
- Load test introspection latency/cache hit behavior.
- Revocation test across RS old/new.
- Rollback rehearsal.

### 12.4. Phase 3 — Shadow/canary

- Shadow/dry-run first if safe; no duplicate side effects.
- Canary internal client/tenant/region.
- Compare authn/authorization decisions.
- Check p95/p99, AS saturation, cache and errors.
- Verify revocation/expiry and sender binding.
- Stop expansion automatically if hard security signals breach.

### 12.5. Phase 4 — Traffic expansion

Ví dụ rollout percentages (minh họa, tùy hệ thống):

~~~text
1% -> 5% -> 10% -> 25% -> 50% -> 100%
~~~

Tại mỗi bước cần đủ observation window và acceptance gates. Không tự động tăng percentage theo timer nếu metrics/security signals xấu.

### 12.6. Phase 5 — Drain and retire old RS

- Stop new requests to old RS.
- Allow in-flight requests to finish within bounded drain period.
- Stop old background consumers/cron.
- Verify no remaining traffic/side effects.
- Revoke old RS caller credentials when safe.
- Remove old gateway/direct routes.
- Remove old token verifier and stale config.
- Close data access and decommission deployment.
- Retain approved audit/change evidence.

### 12.7. Rollout gate

Mỗi phase chỉ đi tiếp khi:
 
- No unexplained authentication/authorization divergence.
- No cross-tenant or audience bypass.
- No revoked/expired token acceptance beyond policy.
- AS introspection error/latency within budget.
- No unauthorized business side effects or duplicate writes.
- Expected RS/region coverage and observability healthy.
- Rollback remains feasible for next stage.

## 13. Rollback plan: chuyển traffic về RS cũ mà không hạ security

### 13.1. Rollback trigger

Định nghĩa trước các điều kiện dừng/rollback:
 
- Unexpected allow: token sai audience/scope hoặc revoked vẫn được chấp nhận.
- Cross-tenant/object access hoặc authorization divergence nghiêm trọng.
- AS introspection error/latency vượt SLO và cache miss không thể verify.
- RS mới tạo duplicate/incorrect business side effects.
- Gateway route hoặc direct access bypass authentication.
- mTLS/sender-binding enforcement không hoạt động.
- Audit/metrics không đủ để xác định blast radius.
- Data consistency hoặc availability breach theo business SLO.

Một 401 spike do client rollout sai cũng cần triage; không tự rollback security controls để giảm số lỗi.

### 13.2. Rollback sequence

~~~text
1. Stop expanding new-RS traffic.
2. Preserve audit/trace evidence and operation IDs.
3. Verify old RS is still secure, healthy and authorized.
4. Route affected cohort back only if old policy is acceptable.
5. Keep issuer/audience/scope/time and sender constraints enabled.
6. Drain new-RS in-flight requests safely.
7. Reconcile DB writes, queues, payments and exports for duplicates.
8. Restore old routing/config, not old compromised credentials.
9. Observe old RS revocation/cache behavior.
10. Record root cause, affected tokens/clients/tenants and next gate.
~~~

Nếu RS cũ đang có lỗ hổng hoặc token policy đã bị thay đổi vì incident, rollback traffic về RS cũ có thể **tăng rủi ro**. Khi đó dừng protected route/fail closed hoặc forward-fix RS mới theo incident policy.

### 13.3. Rollback token format

Nếu new opaque path gặp lỗi, không tự chấp nhận opaque token như JWT hoặc dùng verifier legacy với token không đúng issuer/profile. Chỉ route legacy JWT traffic nếu token được cấp/đăng ký cho legacy profile và verifier cũ vẫn còn trust/valid. Nếu client đã nhận opaque token, fallback cần AS/client migration contract cụ thể; không parse chuỗi token để đoán.

### 13.4. Rollback database/schema

Nếu RS mới thay data model:
 
- Ưu tiên expand-contract schema migration.
- Giữ old RS đọc được schema trong overlap.
- Tránh dual-write không có idempotency/outbox.
- Reconcile business mutations trước khi route lại.
- Không rollback schema khi new RS đã ghi data mà old RS không hiểu.
- Tách rollback data plane và rollback schema; không phải lúc nào cũng cùng thời điểm.

### 13.5. Token revocation trong rollback

Nếu token đã revoke trong quá trình migration, không “unrevoke” chỉ để old RS nhận lại token. Nếu cần cấp lại quyền, AS thực hiện grant/issuance mới theo policy. Cache positive cũ ở RS cũ cần invalidate/expire theo contract; rollback không được khôi phục stale cache entries.

### 13.6. Rollback completion evidence

Cần xác nhận:
 
- Route đang trỏ đúng RS và direct endpoint không bypass gateway.
- RS active path kiểm issuer/audience/scope/time đúng.
- AS caller registration/credentials còn hợp lệ.
- Revocation freshness và cache TTL đáp ứng policy.
- Không có side effects trùng hoặc mất.
- Traffic/latency/error trở lại baseline.
- New RS còn isolated hoặc disabled theo change.
- Audit records và incident actions được lưu.

## 14. Spring Boot: cấu hình opaque Resource Server mới

### 14.1. Basic introspection configuration

Ví dụ Spring Boot properties cho RS mới dùng OAuth client authentication bằng client ID/secret theo AS registration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-v2
          client-secret: ${ORDERS_RS_V2_INTROSPECTION_SECRET}
~~~

Đây là ví dụ cho client credential method được AS hỗ trợ. Không commit secret thật vào Git. Secret nên đến từ secret manager/environment injection, có rotation và access audit.

### 14.2. SecurityFilterChain

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers(HttpMethod.GET, "/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults())
        )
        .build();
}
~~~

Đoạn code minh họa Servlet stack. Phải kiểm method/path matcher order, CSRF/CORS phù hợp API, tenant/object authorization ở business layer và version Spring Security đang dùng. Scope authority mapping phải tương ứng AS introspection response thực tế.

### 14.3. Custom introspector để thêm policy có kiểm soát

Một wrapper có thể validate additional claims hoặc instrument kết quả:

~~~java
@Bean
OpaqueTokenIntrospector observedIntrospector(
        OpaqueTokenIntrospector delegate,
        MeterRegistry registry) {
    return token -> {
        Timer.Sample sample = Timer.start(registry);
        try {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

            // Validate required metadata under this RS profile.
            Object issuer = principal.getAttribute("iss");
            if (!"https://auth.example.com".equals(issuer)) {
                throw new BadOpaqueTokenException("Unexpected issuer");
            }
            return principal;
        } finally {
            sample.stop(Timer.builder("orders.introspection")
                .register(registry));
        }
    };
}
~~~

Code là skeleton, cần import/exception types đúng version. Không log tham số token. Nếu delegate đã cache, metric ở wrapper đo result từ delegate, không chứng minh AS được gọi fresh ở mỗi request. Thêm metric riêng tại HTTP client/cache boundary nếu cần.

### 14.4. mTLS cho RS→AS introspection

Basic properties không tự chứng minh HTTP client trình mTLS certificate. Nếu AS yêu cầu RFC 8705 client auth, cần custom HTTP client/RestOperations với:
 
- KeyManager dùng đúng RS client certificate/private key.
- TrustManager chỉ trust approved AS CA chain.
- Hostname verification và SNI vẫn bật.
- Connection pool/SSLContext reload khi certificate rotate.
- AS client registration đúng SAN/subject.
- Bounded timeouts và không follow untrusted redirects.

Spring Security/Spring Boot API wiring khác nhau theo version và HTTP stack (JDK, Apache, Reactor Netty). Cấu hình custom introspection transport phải được integration test bằng HTTPS/mTLS thật trong test realm.

### 14.5. Cache configuration

Không bật cache chỉ vì AS latency cao. Nếu dùng cache:
 
- Positive TTL ngắn và không vượt token expiry.
- Cache key phân biệt issuer/resource/caller context.
- Cache không bỏ qua sender proof hoặc scope/tenant ACL.
- Invalidation/revocation path được test.
- AS outage + cache miss fail closed.
- Cache clear/rollout có generation/version và no stale resurrection.
- Metrics phân biệt fresh introspection với cache hit.

### 14.6. Separate security chains/issuer profiles

Nếu cùng app hỗ trợ nhiều issuers hoặc legacy JWT và new opaque, dùng trusted route/client configuration hoặc AuthenticationManagerResolver theo issuer/profile đã đăng ký. Không cho untrusted token tự chọn URL introspection, key source hoặc verifier. Verification failure của một profile không được fallback sang profile khác.

### 14.7. Deploy config an toàn

Tách config:
 
~~~text
application.yml            -> non-secret defaults
environment/secret store   -> client secret / key references
deployment config          -> endpoint identity and resource profile
trust bundle               -> approved CA anchors
migration config           -> old/new route cohort and feature flags
~~~

Không dùng feature flag để tắt authentication/scope/audience check. Flag chỉ điều khiển route/rollout khi cả old/new path đều giữ security invariants.

## 15. Data plane, control plane và ownership khi chuyển API

### 15.1. Control plane

Control plane bao gồm:
 
- AS client registrations và allowed resources.
- Issuer/audience/scope policy.
- Token issuance profile và grant/consent.
- Gateway route configuration.
- Service identity/network policy.
- Secrets, certificates, truststores.
- Migration cohort/feature flags.
- Observability/audit schema and SLO.

Control plane thay đổi cần approval/version/rollback. Một RS mới có thể chạy nhưng không được nhận traffic cho tới khi control plane đã cấp đúng authority.

### 15.2. Data plane

Data plane gồm:
 
- Incoming request routing.
- Bearer extraction and introspection.
- Authentication/authorization enforcement.
- Business service/database mutation.
- Event/queue/job execution.
- Cache/revocation decisions.
- Response and audit.

Một cutover chỉ hoàn chỉnh khi control plane và data plane đồng bộ. Gateway route trỏ new RS nhưng AS registration thiếu caller permission là migration chưa ready.

### 15.3. Database ownership

Khi chuyển data ownership, xác định:
 
- Có dùng chung database hay migrate sang database mới?
- Old RS có còn quyền write sau cutover?
- New RS có thể đọc dữ liệu nhất quán không?
- Schema compatibility trong overlap?
- Outbox/event consumers có duplicate không?
- Có idempotency cho retries?
- Rollback cần reverse replication hay chỉ route lại?
- Audit lưu actor/client/issuer để truy nguyên request?

Không để hai RS cùng authoritative write cùng resource chỉ vì migration cần blue-green.

### 15.4. Background jobs và asynchronous operations

Một API request có thể enqueue job trước cutover rồi job worker thực thi sau. Phải quyết định:
 
- Worker chạy dưới service principal nào?
- Token user có được propagate hay cần delegated credential?
- Job có revalidate quyền trước side effect không?
- Resource audience/scope nào áp dụng cho worker?
- Job retry có idempotent không?
- Khi user/grant bị revoke, job đang pending được xử lý theo policy nào?

Không lưu raw access token lâu dài trong queue chỉ để job có thể chạy sau migration. Dùng delegation/credential pattern được thiết kế cho asynchronous processing.

### 15.5. Audit continuity

Duy trì correlation giữa old/new RS:
 
- Request/correlation ID không đổi qua gateway khi có thể.
- Issuer/client identity namespace rõ.
- Record RS deployment/version và policy version.
- Ghi authn decision, authz decision và side effect result riêng.
- Không ghi raw token; dùng restricted token reference nếu có.
- Tách old/new metrics để biết traffic đã chuyển bao nhiêu.

Một event AUTHN_ALLOWED ở old RS và AUTHN_DENIED ở new RS có thể là policy divergence hoặc context khác nhau; phải đối chiếu issuer/audience/scope/route chứ không kết luận từ counts tổng.

## 16. Observability và acceptance gates trong migration

### 16.1. Metrics tối thiểu

| Metric gợi ý | Ý nghĩa |
| --- | --- |
| rs_requests_total{rs,route,result} | Traffic old/new |
| rs_authentication_decisions_total{rs,result} | Authn allow/deny/unavailable |
| rs_authorization_denials_total{rs,reason} | Scope/audience/tenant/object deny |
| rs_introspection_requests_total{rs,result} | Fresh AS calls |
| rs_introspection_latency_seconds{rs} | AS round-trip |
| rs_introspection_cache_hits_total{rs,result} | Cache behavior |
| rs_introspection_failures_total{rs,reason} | Timeout/TLS/401/5xx/schema |
| rs_revocation_propagation_seconds{rs,region} | AS commit to RS apply/deny |
| rs_active_instances{rs,region} | Expected enforcement population |
| rs_route_traffic_ratio{route,backend} | Gateway cutover |
| rs_business_side_effects_total{rs,operation,result} | Mutation outcome |
| rs_duplicate_idempotency_total{rs} | Duplicate attempts/blocked writes |

Metric names là đề xuất; phải instrument. Labels low-cardinality: không dùng raw token, tokenRef, user email, tenant-per-request hay request ID.

### 16.2. Compare old/new decisions

So sánh theo cohort:
 
- Token profile/issuer.
- Resource/audience.
- Route/method.
- Scope requirement.
- Sender-binding requirement.
- Tenant policy version.
- Region/RS version.
- Fresh introspection vs cache result.

Không compare tổng 401/403 mà không phân biệt lý do. RS mới có thể từ chối đúng hơn do old RS từng thiếu audience check; đó không phải lý do tự nới policy để giống baseline cũ.

### 16.3. Tracing

Trace nên có:
 
- Gateway route/backend and deployment version.
- RS name/version.
- Authn outcome and verifier profile.
- Introspection result class/latency (không raw token/response).
- Authorization decision class.
- Business operation/idempotency result.
- Correlation IDs và policy version.

Không đưa Authorization header, opaque token, refresh token, client secret hoặc full principal claims vào spans/baggage. Trace sampling không thay durable security audit.

### 16.4. Cutover gates

Ví dụ gates (threshold do service SLO quyết định):
 
- Authentication divergence đã giải thích.
- No unexpected allow for wrong audience/expired/revoked token.
- No cross-tenant/object authorization regression.
- AS introspection latency/error trong budget.
- Revocation freshness trong security SLO ở cả old/new RS.
- New RS healthy trên expected regions.
- No duplicate business side effects.
- Rollback route and owner verified.
- No remaining unapproved direct access to old/new RS.
- Audit and alert coverage đủ để điều tra.

### 16.5. Missing telemetry không phải zero failures

Nếu RS mới chưa emit metrics do instrumentation lỗi, không thể kết luận no auth failures. Dashboard cần phân biệt:

~~~text
observed_zero_failures
no_traffic
telemetry_missing
unknown_due_to_dependency
~~~

Chỉ coi gate đạt khi có traffic/probe evidence và telemetry health hợp lệ.

## 17. Case study: chuyển Orders API từ RS cũ sang RS opaque-token mới

### 17.1. Bối cảnh

Một hệ thống giả lập Commerce có:
 
~~~text
Authorization Server:
  issuer = https://auth.example.com
  token store = authoritative
  introspection = /oauth2/introspect
  revoke = /oauth2/revoke

Old Orders RS:
  deployment = orders-v1
  token profile = legacy JWT
  audience = https://api.example.com/orders
  scope = orders.read, orders.write
  gateway route = /orders -> orders-v1

New Orders RS:
  deployment = orders-v2
  token profile = opaque introspection
  same logical resource initially
  new AS caller registration = orders-rs-v2
  gateway route = canary /orders -> orders-v2
~~~

Mục tiêu là chuyển implementation sang opaque-token verification và sau đó retire orders-v1. Các token/URL/client names là synthetic.

### A. New RS deploy nhưng không có egress tới AS

Orders-v2 chạy healthy nhưng introspection timeout. Cache miss phải fail closed. Không mở route production cho tới khi network policy/DNS/TLS/AS endpoint hoạt động.

### B. RS caller registration thiếu introspection permission

TLS tới AS thành công nhưng AS trả 403. Đây là authorization của orders-rs-v2, không phải user token inactive. Cấp đúng caller permissions theo resource, không reuse admin credential.

### C. RS mới dùng wrong audience

AS trả active=true cho token dành Payments. Orders-v2 phải từ chối token do audience mismatch. Không sửa RS để accept mọi aud chỉ nhằm giảm canary 401.

### D. Same logical Orders audience khi đổi cluster

Orders-v2 chuyển sang cluster B nhưng vẫn là cùng Orders resource/security boundary. Nếu AS issuance contract giữ audience cũ, token cũ có thể tiếp tục dùng sau khi introspection và scope/ACL được xác minh. Không bắt client reissue token chỉ vì pod/cluster đổi.

### E. New resource identifier cần audience mới

Orders-v2 thực tế tách thành Fulfillment resource có quyền riêng. AS phải cấp token dành Fulfillment và clients xin audience/resource mới. Không giữ Orders audience cũ để tránh cập nhật client.

### F. RS mới chấp nhận active token nhưng bỏ scope check

Một token chỉ có orders.read gọi POST /orders. Orders-v2 phải deny. Canary chỉ kiểm 200 GET không đủ; cần route/method authorization tests.

### G. Tenant header bị giả mạo

Client gửi X-Tenant-ID của tenant khác. RS-v2 phải derive/authorize tenant context theo verified principal và business ACL, không tin header tự do. So sánh old/new policy để phát hiện regression.

### H. JWT verifier lỗi và fallback opaque

Legacy JWT signature invalid, code thử introspection như opaque token. Đây là unsafe fallback; profile selection phải explicit, verification failure không đổi verifier. Reject token và audit reason đúng.

### I. Opaque token bị parse như JWT

RS mới cố split token theo dấu chấm và decode claims. Opaque token không có public structure contract; dùng introspection. Không suy subject/scope từ chuỗi token.

### J. RS mới cache active quá lâu

AS revoke T1 nhưng Orders-v2 positive cache còn TTL dài; token vẫn được chấp nhận sau freshness SLO. Giảm TTL/invalidate, test propagation; không coi cache hit là AS fresh result.

### K. RS cũ và mới có cache khác nhau

Orders-v2 nhận revoke event, orders-v1 không. Traffic 10% vẫn trỏ v1 và accept T1. Migration chưa hoàn tất; phải đo expected RS/route coverage và xử lý old cache.

### L. Gateway canary gửi cùng mutation tới cả hai RS

Shadow POST tạo hai orders. Shadow phải readonly/dry-run hoặc dùng idempotency sandbox; không duplicate payment/order side effects.

### M. New RS trả 503 do AS outage

Client retry POST và tạo duplicate nếu mutation không idempotent. API cần error/retry contract, idempotency key và business reconciliation. 503 không được map thành user token revoked.

### N. Client refresh storm sau AS caller 401

Orders-v2 sai client secret/mTLS certificate nhưng trả invalid_token. Clients liên tục refresh. Fix RS caller credentials/error mapping; phân biệt upstream dependency với user token.

### O. Issuer mới không biết opaque token cũ

RS-v2 trỏ sang AS-B trong khi token T1 do AS-A cấp. AS-B trả inactive/unknown. Không coi token string là portable; client cần token từ issuer mới hoặc migration contract authority mapping.

### P. Client chưa được phép xin audience mới

Client thử resource indicator mới nhưng AS từ chối grant. Đây là expected policy denial; không cấp scope/audience rộng ở AS để “migration xanh”. Cập nhật authorization/consent hợp lệ.

### Q. Gateway route mới nhưng direct RS cũ vẫn public

Attacker gọi trực tiếp orders-v1 bỏ qua gateway policy mới. Close direct ingress/network path, hoặc bảo đảm RS cũ vẫn enforce đầy đủ cho tới khi retire.

### R. Background worker tiếp tục dùng RS cũ

Cron/export worker không đi qua gateway, tiếp tục gọi orders-v1 với token profile cũ. Inventory jobs/service principals và chuyển worker theo cohort riêng.

### S. Data schema không backward-compatible

Orders-v2 ghi schema mà orders-v1 không đọc được; rollback route không còn an toàn. Dùng expand-contract, kiểm compatibility và tách schema rollout khỏi traffic cutover.

### T. New RS và old RS cùng authoritative write

Blue-green cả hai nhận POST và cùng cập nhật database. Dùng single-writer boundary, route ownership hoặc idempotency/outbox; không chỉ dựa vào load balancer để ngăn duplicate.

### U. Revoked token vẫn tồn tại trong in-flight request

T1 qua authn trước AS revoke và transaction hoàn tất sau đó. Phân biệt in-flight policy; với refund/admin mutation có thể cần revalidate trước commit. Không kết luận chỉ từ HTTP response timestamp.

### V. New RS bỏ mTLS sender proof

T1 bound với certificate C1 nhưng RS-v2 chỉ check active:true. Stolen token có thể bị replay. Bảo toàn request-aware certificate/DPoP enforcement.

### W. Cache warm-up nhập entries cũ

Orders-v2 import positive cache từ v1 thiếu issuer/audience/time metadata. Re-introspect hoặc import theo versioned trusted contract; không nhận stale decisions.

### X. New RS thiếu observability

Traffic đã chuyển nhưng không có metrics/traces. Không thể chứng minh authn/authorization/revocation behavior. Dừng rollout và instrument trước khi mở rộng.

### Y. Canary pass nhưng tenant nhỏ bị bỏ sót

Random canary không bao gồm tenant có special policy/data residency. Chọn cohort có coverage rõ, test representative tenant classes và maintain expected inventory.

### Z. Retire old RS quá sớm

Batch job hoặc partner client vẫn gọi orders-v1 sau khi endpoint/credentials bị remove. Drain theo observed traffic, communicate deprecation, verify no callers, then disable and retire. Không giữ endpoint cũ mở vô thời hạn.

### 17.2. Bài học từ case study

- Một logical resource có thể giữ audience dù deployment đổi; security boundary mới cần audience/policy mới.
- AS caller permission và user token permission là hai lớp.
- Token format dual-run không được có downgrade fallback.
- Cache/revocation phải được kiểm ở cả RS cũ, RS mới và gateway.
- Data-plane migration phải tính cả background jobs, queues và side effects.
- Rollback chỉ an toàn nếu old RS vẫn là enforcement point đáng tin.
- Observability thiếu là lý do dừng rollout, không phải bằng chứng migration không có lỗi.

## 18. Ma trận kiểm thử migration Resource Server

Mọi token/tenant/client trong tests nên là synthetic. Mỗi test phải xác định expected security outcome và side-effect behavior; một HTTP status riêng lẻ không đủ.

| ID | Nhóm | Tình huống | Kỳ vọng |
| --- | --- | --- | --- |
| M001 | Inventory | RS old owner/route thiếu | Discovery gate fail |
| M002 | Inventory | Client không có owner | Migration chưa approve |
| M003 | Inventory | Audience không rõ logical ID | Không suy từ hostname |
| M004 | Inventory | Token format không xác định | Không enable dual mode |
| M005 | Inventory | Background jobs bị bỏ sót | Inventory gate fail |
| M006 | Inventory | Direct endpoint old vẫn public | Cutover gate fail |
| M007 | Contract | Correct issuer, audience, scope | New RS accepts |
| M008 | Contract | Wrong issuer | Reject |
| M009 | Contract | Wrong audience | Reject |
| M010 | Contract | Missing scope | Deny action |
| M011 | Contract | Expired token | Reject |
| M012 | Contract | Revoked token | Reject after freshness boundary |
| M013 | Contract | AS caller forbidden | Verification unavailable |
| M014 | Contract | AS active=false | Reject token |
| M015 | Contract | Malformed active response | Fail closed |
| M016 | Contract | Missing required cnf | Reject bound profile |
| M017 | Contract | Wrong DPoP/mTLS proof | Reject |
| M018 | Contract | Tenant header spoof | Reject unauthorized tenant |
| M019 | Contract | Object owner mismatch | Deny |
| M020 | Contract | Legacy route lacks equivalent policy | No overlap |
| M021 | Introspection | AS HTTP 401 caller auth | Classify RS caller failure |
| M022 | Introspection | AS HTTP 403 caller scope | Classify caller authorization |
| M023 | Introspection | AS timeout | Fail closed on cache miss |
| M024 | Introspection | AS 429 | Bounded retry/backoff |
| M025 | Introspection | AS 5xx | Verification unavailable |
| M026 | Introspection | TLS hostname mismatch | Reject, no trust bypass |
| M027 | Introspection | Redirect to untrusted origin | No token/secret forwarding |
| M028 | Introspection | Slow response beyond deadline | Fail closed |
| M029 | Introspection | Duplicate concurrent cache miss | Controlled request coalescing |
| M030 | Introspection | Response active as string | Schema reject |
| M031 | Cache | Positive TTL exceeds token exp | Test fail |
| M032 | Cache | Sliding TTL extends token indefinitely | Test fail |
| M033 | Cache | Same token across different issuer | Cache isolation |
| M034 | Cache | Same token across resource contexts | Cache context isolation |
| M035 | Cache | RS old revoked cache not invalidated | Migration gate fail |
| M036 | Cache | RS new cache warm-up stale | Re-introspect/fence |
| M037 | Cache | AS outage + cache miss | Fail closed |
| M038 | Cache | AS outage + approved positive hit | Only within hard TTL policy |
| M039 | Cache | Revocation during old/new overlap | Both RS enforce freshness |
| M040 | Cache | Stale loader after invalidation | No positive resurrection |
| M041 | Token format | Valid legacy JWT on legacy profile | Legacy verifier only |
| M042 | Token format | Invalid JWT signature | Reject, no opaque fallback |
| M043 | Token format | Opaque token on opaque profile | Introspection |
| M044 | Token format | Opaque token sent to JWT-only route | Reject |
| M045 | Token format | Unknown token profile | Reject |
| M046 | Token format | New RS fallback to legacy verifier | Test fail |
| M047 | Token format | Old JWT traffic after retirement | Reject/deprecation behavior |
| M048 | Token format | New opaque traffic reaches old RS | Only if explicit support exists |
| M049 | Audience | Same logical Orders audience, new cluster | Reuse only under contract |
| M050 | Audience | New Fulfillment resource | New audience required |
| M051 | Audience | AS issues wrong aud | New RS reject |
| M052 | Audience | Client requests unauthorized resource | AS deny |
| M053 | Issuer | AS-A token sent to AS-B | Reject absent migration contract |
| M054 | Issuer | New issuer allowlist missing | Readiness/cutover fail |
| M055 | Issuer | Two issuers share same subject | Namespace separate |
| M056 | Scope | Scope renamed without mapping | Explicit migration required |
| M057 | Scope | Legacy broader scope accepted by new RS | Least privilege review |
| M058 | Scope | Route method scope mismatch | Deny |
| M059 | Client | Old client not upgraded | Keep cohort on supported route or deny per deadline |
| M060 | Client | Refresh token used by wrong client | AS reject |
| M061 | Client | New audience requested without grant | AS deny |
| M062 | Client | Client retry after 503 mutation | Idempotency prevents duplicate |
| M063 | Client | Partner still uses old URL | Deprecation/traffic observed |
| M064 | Client | Mobile client caches old endpoint | Compatibility window verified |
| M065 | Gateway | Canary route to new RS | Only selected cohort |
| M066 | Gateway | Direct old RS access | Block or enforce same policy |
| M067 | Gateway | Direct new RS access bypasses auth | Block |
| M068 | Gateway | X-User/X-Tenant header spoof | Strip/ignore unless trusted |
| M069 | Gateway | TLS termination hides client cert | Trusted proof delegation tested |
| M070 | Gateway | DNS old backend persists | Route telemetry catches |
| M071 | Gateway | Route config rollback | Correct backend and security |
| M072 | Gateway | Redirect changes host | No credential forwarding |
| M073 | Data | Old/new both process POST | Single writer/idempotency |
| M074 | Data | Shadow request writes database | Test fail |
| M075 | Data | Queue job executes after cutover | New principal/policy correct |
| M076 | Data | Old background consumer remains | Inventory/drain gate |
| M077 | Data | Schema incompatible with old RS | Rollback plan tested |
| M078 | Data | Duplicate event/outbox | Idempotent processing |
| M079 | Data | Payment action after authn deny | No side effect |
| M080 | Data | Export job runs after revoke | Reauthorize according to policy |
| M081 | Revocation | AS revoke before canary | New RS rejects |
| M082 | Revocation | AS revoke during dual-run | Old and new freshness enforced |
| M083 | Revocation | Gateway session cache stale | Invalidate/expire |
| M084 | Revocation | Missing RS ack | Unknown/overdue, not success |
| M085 | Revocation | In-flight request before commit | Apply documented policy |
| M086 | Revocation | Rollback after revoke | Never resurrect token |
| M087 | Sender proof | T1 bound C1, request C1 | Accept if all policy pass |
| M088 | Sender proof | T1 bound C1, request C2 | Reject |
| M089 | Sender proof | Cache hit but no proof | Reject |
| M090 | Sender proof | Gateway forwarded header spoof | Reject |
| M091 | Observability | Old/new metrics missing | Stop rollout |
| M092 | Observability | 401/403 reasons conflated | Test fail |
| M093 | Observability | Raw token in logs | Redaction test fail |
| M094 | Observability | TokenRef in metric labels | Privacy/cardinality fail |
| M095 | Observability | No region inventory | Coverage gate fail |
| M096 | Observability | p99 excludes missing RS | SLO not green |
| M097 | Observability | Trace sampled only | No claim of no unauthorized allow |
| M098 | Observability | Old traffic persists | Do not retire old RS |
| M099 | Observability | Business side effects uncorrelated | Audit gate fail |
| M100 | Positive control | Valid T2 on new RS and old unrelated token remains valid | Correct behavior, no blanket deny |

### 18.1. Các nhóm kiểm thử theo tầng

| Tier | Nội dung |
| --- | --- |
| Unit | Scope/audience mapper, issuer registry, token profile selection, error mapping |
| AS integration | RFC 7662, client registration, caller privileges, synthetic token profiles |
| Spring security integration | Bearer filter, opaque introspector, authorization rules, 401/403 |
| HTTPS/mTLS integration | Truststore, hostname, client auth, sender-binding |
| Gateway integration | Route, header stripping, direct access, canary and rollback |
| Data integration | Single writer, schema compatibility, idempotency, queues |
| Multi-region | AS replica, cache, revocation freshness, route/telemetry coverage |
| Security regression | No downgrade, no fail-open, no cross-tenant access |
| Load/chaos | AS latency/outage, cache stampede, pool saturation, broker failure |

### 18.2. Positive và negative controls

~~~text
Before migration:
  Valid old-profile token -> old RS allows according to policy.

Canary:
  Valid new opaque token -> new RS allows.
  Wrong audience/expired/revoked token -> new RS denies.
  Unrelated valid token -> still succeeds at its intended RS.

After cutover:
  New route -> new RS only.
  Old route -> drained/blocked.
  Direct old/new endpoint -> cannot bypass security.
~~~

Nếu mọi request đều 503 do AS mock down, negative tests có thể pass giả. Phải có valid positive controls, expected side effects và actual HTTPS/introspection integration.

### 18.3. Release gate

Không chuyển phase khi:
 
- Có unexplained old/new authz divergence.
- New RS chấp nhận token sai audience/issuer/scope.
- Revocation lag vượt SLO ở bất kỳ eligible RS/region nào.
- Direct endpoint bypass hoặc old route còn traffic không xác định.
- Duplicate business side effects.
- AS caller credentials hoặc TLS trust chưa ổn định.
- Observability không có traffic/coverage evidence.

## 19. Incident runbook khi migration Resource Server gặp lỗi

### 19.1. Kích hoạt incident

- New RS chấp nhận token sai issuer/audience/scope hoặc revoked.
- AS introspection timeout/401/403/5xx vượt SLO.
- Old RS và new RS có authorization decisions khác nhau chưa giải thích.
- Direct endpoint cũ/mới có thể bypass gateway.
- Cross-tenant/object access hoặc business side effects trùng.
- Revocation/cache freshness không đạt ở một region.
- Client/worker vẫn gọi old RS sau deprecation deadline.
- Token format fallback/downgrade được phát hiện.
- Logs/traces chứa raw token, secret hoặc PII.
- Rollback không thể thực hiện vì schema/data ownership đã thay đổi.

### 19.2. Triage sequence

~~~text
1. Freeze traffic expansion; preserve current routing and audit evidence.
2. Identify client cohort, tenant, region, route and RS version.
3. Classify authentication vs authorization vs AS dependency failure.
4. Check issuer, audience, scope, token profile and sender proof.
5. Inspect AS caller registration/credentials and introspection health.
6. Compare old/new policy version and decisions for synthetic test cases.
7. Inspect cache TTL, revocation state, invalidation and AS replicas.
8. Check gateway route, direct ingress and forwarded headers.
9. Identify business side effects, queue jobs and duplicate mutations.
10. Decide safe rollback or fail-closed containment.
11. Reconcile database/events/jobs before changing route.
12. Validate using synthetic positive/negative controls.
13. Resume canary only after owners approve and gates pass.
14. Record impacted clients/tenants/tokens and remaining evidence gaps.
~~~

### 19.3. Phân loại triệu chứng

| Triệu chứng | Hướng điều tra đầu tiên |
| --- | --- |
| AS HTTP 401 | RS caller credentials/certificate |
| AS HTTP 403 | RS caller introspection permissions |
| AS active=false | Token inactive/unknown in caller context |
| AS active=true, RS deny | Audience/scope/time/sender/tenant policy |
| RS allow, AS says inactive | Stale cache, wrong issuer, race, wrong token correlation |
| Old RS allows, new RS denies | Compare policy/freshness; do not assume new RS wrong |
| New RS allows, old RS denies | Check new RS bypass/missing enforcement |
| All new RS 503 | AS dependency, network, TLS, caller credentials |
| Only one region fails | Trust/config/cache/AS replica/route drift |
| POST duplicated | Dual routing, retries, shadow side effects, idempotency |
| No old traffic metric | Telemetry missing vs truly drained |
| User gets 401 after AS caller secret rotation | RS-AS caller config, not necessarily user token |

### 19.4. Containment

Tùy severity và owner approval:
 
- Stop canary/traffic expansion.
- Disable unsafe route or direct endpoint.
- Keep authentication/authorization fail closed.
- Temporarily disable high-risk mutation routes if enforcement uncertain.
- Revoke affected tokens/grants via AS if compromise requires.
- Invalidate old/new positive caches and verify propagation.
- Restore old RS only if its policy/data state remains safe.
- Disable duplicate workers/consumers and reconcile side effects.
- Rotate leaked RS caller credentials/keys.
- Do not relax audience/scope/tenant checks to reduce errors.

### 19.5. Không làm khi chữa cháy

- Map AS timeout/401 caller failure thành active token.
- Fallback từ JWT fail sang opaque introspection.
- Bỏ audience/scope checks để canary pass.
- Re-enable revoked token/cache entry.
- Mở direct old RS path không qua authentication.
- Gửi raw production token vào chat/log/ticket.
- Cho shadow request ghi business data.
- Route same mutation tới old và new RS mà không có idempotency.
- Rollback sang RS cũ nếu RS cũ đã có known security vulnerability.
- Bỏ TLS hostname validation hoặc dùng trust-all.

### 19.6. Tiêu chí đóng incident

1. Root cause và affected scope được xác định.
2. Old/new RS policies đúng và không có bypass route.
3. AS caller authentication/authorization hoạt động.
4. Token issuer/audience/scope/sender proof được enforce.
5. Revocation freshness/coverage đạt SLO.
6. Database/queue/payment/export side effects được reconcile.
7. Client cohorts và background jobs có route/credential đúng.
8. Logs/metrics/traces đã scrub sensitive data.
9. Tests/alerts/runbook có regression coverage.
10. Owner và deadline cho mọi remediation còn lại.

## 20. Checklist production cho chuyển Resource Server

### 20.1. Discovery và contract

1. **Scope:** Đã xác định chính xác deployment/implementation/resource/issuer/token migration?
2. **Owners:** Có owner AS, old RS, new RS, gateway, data và client?
3. **Inventory:** Liệt kê mọi routes, clients, jobs, partners, regions?
4. **Logical resource:** Audience là resource ID bền vững, không phải hostname tạm?
5. **Issuer:** Trusted issuer allowlist và endpoint mapping?
6. **Token profile:** Legacy JWT/opaque/mTLS/DPoP profiles được phân biệt?
7. **Scope:** Mọi route/method có required scope rõ?
8. **Tenant:** Tenant/object ACL đã được snapshot/test?
9. **Data ownership:** Single writer và side-effect owner?
10. **Baseline:** Traffic, latency, authz, cache, revocation và errors được đo?
11. **Threat model:** Downgrade, direct route, stale cache, token leakage được review?
12. **Approval:** Change, rollback owner và acceptance criteria được ký duyệt?

### 20.2. New Resource Server readiness

13. **AS registration:** RS caller identity riêng/least privilege?
14. **Introspection:** Endpoint fixed/trusted, đúng issuer?
15. **TLS:** CA/hostname verification, egress và secret handling?
16. **mTLS:** Nếu required, caller cert/registration được test?
17. **Schema:** active Boolean, audience/scope/expiry/cnf parse an toàn?
18. **Errors:** 401/403/429/5xx/timeout/TLS/schema phân biệt?
19. **Fail closed:** Cache miss + AS outage không tạo principal?
20. **Cache:** Hard TTL, cache key context, invalidation, no stale resurrection?
21. **Revocation:** Old/new RS cùng đạt freshness contract?
22. **Sender proof:** DPoP/mTLS checks được giữ?
23. **Authorization:** Tenant/object/business ACL không phụ thuộc controller omission?
24. **Logging:** Raw token/client secret không được log?
25. **Observability:** Metrics, traces, audit và alerts có trước canary?
26. **Capacity:** AS load, connection pools, rate limit/load test?
27. **Readiness:** RS không nhận traffic trước khi security dependencies ready?

### 20.3. Client/token migration

28. **Cohorts:** Clients phân loại theo owner/criticality?
29. **Audience reuse:** Chỉ giữ audience khi logical resource/security boundary không đổi?
30. **Audience change:** AS authorized token issuance và client re-request?
31. **Issuer change:** Có issuer/token overlap/reissue plan?
32. **Format:** JWT/opaque dual profile không fallback on validation failure?
33. **Refresh:** Refresh token/grant policy được giữ đúng?
34. **Partner:** External clients có notice/support window?
35. **Mobile/web:** DNS/base URL/cache behavior được test?
36. **Background:** Batch jobs/cron/queues đã chuyển?
37. **Legacy deadline:** Old tokens/route/verifier có deprecation date?
38. **Positive control:** Token hợp lệ vẫn hoạt động ở resource dự kiến?
39. **Negative control:** Wrong audience/expired/revoked token bị deny?

### 20.4. Routing và data plane

40. **New route:** New RS private/internal trước khi security ready?
41. **Canary:** Cohort/tenant/region được xác định?
42. **Direct access:** Old/new direct endpoints được chặn hoặc enforce tương đương?
43. **Gateway:** Header stripping/forwarding trust đúng?
44. **DNS:** Connection pools/proxies/clients old endpoint được tính?
45. **Shadow:** Không có duplicate business side effects?
46. **Single writer:** Không có hai authoritative mutation paths?
47. **Idempotency:** Retries/dual delivery không duplicate?
48. **Schema:** Expand-contract/backward compatibility?
49. **Queue:** Job authorization/revalidation sau cutover?
50. **Drain:** In-flight requests được drain có giới hạn?
51. **Retirement:** Old routes, credentials, verifiers và deployment có decommission plan?

### 20.5. Rollout, rollback và observability

52. **Phase gates:** Discovery/build/test/canary/expand/drain được định nghĩa?
53. **Traffic ramp:** Tỷ lệ tăng theo signals, không chỉ timer?
54. **Divergence:** Old/new authn/authz decisions được so theo cohort?
55. **SLO:** Introspection latency/errors/revocation freshness trong budget?
56. **Coverage:** Expected RS instances/regions có telemetry?
57. **Missing data:** Telemetry missing không bị tính zero failure?
58. **Business:** Side effects/duplicate writes được monitor?
59. **Rollback:** Old RS còn secure/healthy và schema compatible?
60. **Token state:** Rollback không resurrect revoked tokens?
61. **Audit:** Policy version, RS version, operation/correlation ID?
62. **Incident:** Runbook/owners/on-call ready?
63. **Privacy:** No raw token/PII/secrets in logs/traces/metrics?
64. **Close old route:** No residual callers/traffic evidence?
65. **Acceptance:** Final sign-off sau observation window?

### 20.6. Maturity levels

| Mức | Bằng chứng |
| --- | --- |
| Chưa đủ | New RS chạy được nhưng chưa có contract/inventory |
| Cơ bản | Issuer/audience/scope/introspection và gateway route đúng |
| Khá | Canary/rollback/cache/revocation tests, clients cohort migration |
| Tốt | Multi-region coverage, side-effect/idempotency, audit and SLO |
| Vận hành được | Old RS retired, secrets/verifiers/routes cleaned, incident readiness and evidence complete |

Checklist là khung review học tập; tổ chức cần bổ sung threshold/approval theo risk và compliance.

## 21. Lab: chuyển Orders Resource Server từ JWT sang opaque token

### 21.1. Mục tiêu lab

Trong môi trường staging/test độc lập, chuyển một logical Orders API từ RS cũ verify JWT sang RS mới dùng opaque-token introspection. Giữ cùng logical audience trong lab đầu tiên để cô lập thay đổi implementation; lab mở rộng sẽ thay audience/issuer để kiểm tra re-issuance.

Môi trường gồm:
 
- AS test realm hỗ trợ JWT legacy và opaque tokens theo profile.
- Old RS (orders-v1) verify JWT theo issuer/audience/key policy.
- New RS (orders-v2) introspect opaque tokens.
- Gateway có canary routing.
- Synthetic clients/Tenants và fake/sandbox business data.
- Metrics/audit cho route, authentication, authorization, side effects và revocation.
 
Không dùng production credentials/tokens/PII. Bản lab là hướng dẫn thực hành; không chạy deploy/test thay người học.

### 21.2. Fixtures

~~~text
Issuer: https://auth.test.local
Logical audience: https://api.test.local/orders
Legacy token: JWT-L1, signed by test issuer, active in test profile
New token: OPAQUE-O1, active in AS token store
Scopes: orders.read, orders.write
Old RS: orders-v1, JWT verifier
New RS: orders-v2, OpaqueTokenIntrospector
AS caller: orders-rs-v2, least-privilege introspection permission
Gateway: 0% canary initially
Cache: positive TTL 2 seconds for deterministic lab only
~~~

TTL 2 giây là giá trị test, không phải production recommendation. Dùng fake clock/ticker và controlled test fixtures.

### 21.3. Phase A — Baseline

1. Gọi GET Orders với JWT-L1 tới orders-v1, xác minh 200.
2. Gọi POST với token chỉ có orders.read, xác minh deny.
3. Gọi resource bằng token sai audience, xác minh reject.
4. Ghi baseline route, latency, authn/authz outcomes.
5. Xác nhận business side effects chỉ xảy ra một lần.
6. Ghi old RS version/policy version và AS issuer/audience.

### 21.4. Phase B — Build và validate new RS

1. Deploy orders-v2 không public.
2. Configure trusted AS issuer/introspection endpoint.
3. Register orders-rs-v2 với quyền introspect Orders token.
4. Configure TLS/mTLS/secret handling đúng AS profile.
5. Add issuer/audience/scope/tenant authorization.
6. Add cache hard TTL, revocation handling và fail-closed policy.
7. Add metrics/audit redaction.
8. Test OPAQUE-O1 positive và inactive/wrong-aud/missing-scope negative.
9. Test AS timeout/401/403/TLS/schema errors.
10. Test sender-binding nếu token profile yêu cầu.

### 21.5. Phase C — Dual-profile và canary

~~~text
Legacy JWT-L1 -> explicit legacy verifier -> orders-v1
Opaque O1     -> introspection -> orders-v2
Gateway canary cohort -> orders-v2
Other traffic          -> orders-v1
~~~

Mỗi token profile có verifier riêng và fail closed. Không thử verifier khác sau khi một profile verification thất bại. Không gửi production JWT/token sang shadow environment không được phép.

### 21.6. Phase D — Compare behavior

So sánh theo synthetic client/cohort:
 
- Correct issuer/audience/scope.
- Expired/revoked token.
- Wrong audience.
- Missing scope.
- Tenant/object ACL.
- Sender-bound proof.
- AS dependency outage.
- Cache hit/miss and revocation lag.
- Business side effects/idempotency.
 
Nếu new RS deny nhiều hơn old RS, xác định đó là bug hay policy enforcement được cải thiện. Không tự nới policy để làm số 401/403 giống baseline.

### 21.7. Phase E — Revoke token trong overlap

1. Gửi OPAQUE-O1 tới orders-v2, xác minh positive.
2. AS revoke O1.
3. Quan sát AS state/outbox/event nếu dùng event-driven invalidation.
4. Kiểm cache/deny ở orders-v2.
5. Nếu old RS còn có token profile tương ứng, kiểm old path theo contract.
6. Probe gateway và direct endpoints có quyền.
7. Ghi AS commit, RS cache apply, first observed deny và coverage.
8. Xác nhận không có business mutation trái phép sau freshness boundary.

### 21.8. Phase F — Mở rộng và retire old RS

1. Tăng canary theo gate đã định.
2. Chuyển clients sang opaque token profile.
3. Xác nhận legacy JWT traffic giảm theo từng cohort.
4. Stop new requests vào orders-v1.
5. Drain in-flight/background jobs.
6. Reconcile queues/DB writes/idempotency.
7. Close old route/direct endpoint.
8. Retire legacy verifier, signing-key dependencies và old caller credentials.
9. Verify no old traffic trong observation window.
10. Giữ audit/change evidence theo retention policy.

### 21.9. Lab mở rộng: audience mới

Thay logical resource thành Fulfillment:
 
~~~text
Old token: JWT-L1 aud=Orders
New token: OPAQUE-O2 aud=Fulfillment
Client requests new resource under AS authorization.
Fulfillment RS accepts O2 with required scope.
Orders RS rejects O2 unless separately authorized.
~~~

Không chỉ đổi audience string trong RS config. AS phải phát token đúng resource, client phải được quyền yêu cầu token đó, và API/data boundary phải khớp.

### 21.10. Lab mở rộng: issuer mới

Nếu chuyển sang AS-B:
 
- Configure trusted issuer B, TLS and introspection endpoint.
- Register RS caller with AS-B.
- Client obtains token from AS-B.
- Validate old/new issuer overlap policy.
- Revoke/expire old tokens via AS-A as appropriate.
- Do not assume AS-B knows opaque token from AS-A.
- Test old issuer rejected after retirement.
 
Nếu không có token-state migration contract, không copy raw token strings giữa AS-A/AS-B.

### 21.11. Lab acceptance rubric

| Tiêu chí | Pass khi |
| --- | --- |
| Inventory | Old/new RS, routes, clients, audiences, jobs documented |
| Security contract | Issuer/audience/scope/tenant rules correct |
| Introspection | AS caller identity and TLS correct |
| Token profile | JWT/opaque verifier paths explicit, no fallback |
| Cache/revocation | Hard TTL and deny freshness meet lab policy |
| Routing | Canary/rollback and direct-access controls |
| Data | No duplicate side effects, single writer/idempotency |
| Observability | Old/new traffic and decisions distinguishable |
| Privacy | No raw tokens/secrets in telemetry |
| Retirement | Old route/verifier/credentials removed safely |

### 21.12. Câu hỏi tự đánh giá

- Khi chỉ chuyển cluster nhưng logical resource giữ nguyên, tại sao có thể giữ audience?
- Khi security boundary đổi, tại sao cần AS cấp token mới?
- Opaque token có thể được copy từ RS cũ sang RS mới không?
- Vì sao JWT verification fail không được fallback sang opaque introspection?
- RS caller 401 với AS khác user token inactive thế nào?
- Nếu RS mới cache positive token nhưng AS đã revoke, đâu là freshness boundary?
- Vì sao gateway route 100% không chứng minh direct endpoint đã đóng?
- Khi dual-run, làm sao ngăn hai RS cùng tạo order/payment?
- Nếu rollback, vì sao không được un-revoke token?
- Điều gì chứng minh old RS thực sự đã retire?

## 22. Kết luận: chuyển điểm thực thi nhưng giữ nguyên security contract

Chuyển Resource Server là thay đổi điểm thực thi và đôi khi thay đổi cả token verification model. Với opaque access token, RS mới phụ thuộc AS introspection, caller identity, TLS/network, cache freshness và revocation behavior. Migration cần xử lý cả token contract lẫn gateway/data ownership, clients và background workloads.

Những nguyên tắc cốt lõi:

1. **Xác định đúng thứ đang chuyển:** deployment, API ownership, resource/audience, issuer hay token format; không gộp các thay đổi khác nhau thành một cutover mơ hồ.
2. **Giữ logical resource identity khi thực sự không đổi:** đổi pod/cluster không tự yêu cầu token mới; đổi resource/security boundary thường đòi audience và issuance mới.
3. **Không copy opaque token giữa AS:** token state thuộc authoritative issuer; không tự sửa metadata hoặc giả định AS mới biết token cũ.
4. **Cấu hình RS caller riêng:** introspection permission, TLS/mTLS, endpoint allowlist và secret rotation theo least privilege.
5. **Không có verifier downgrade:** JWT và opaque có cách xác minh riêng; verification failure không được thử profile khác để cho qua.
6. **Giữ đầy đủ authorization:** issuer, audience, expiry, scope, sender proof, tenant/object ACL và business policy vẫn cần enforce.
7. **Kiểm cache/revocation ở cả old và new RS:** overlap là hai enforcement points, không phải một; đo coverage và missing evidence.
8. **Chuyển client theo cohort:** audience/issuer/token format/refresh policy có thể yêu cầu client reissue token hoặc consent.
9. **Bảo vệ gateway và direct route:** không để old endpoint trở thành bypass sau cutover; không dual-run business mutation không idempotent.
10. **Rollout và rollback có gate:** blue-green/strangler/canary, side-effect reconciliation, schema compatibility và old RS security readiness.
11. **Observability trước traffic:** metrics, traces, audit, probes, revocation SLO và missing telemetry phải sẵn sàng.
12. **Retire thực sự:** drain routes/jobs, revoke old credentials, remove legacy verifier/config và chứng minh không còn traffic.

Một luồng migration có thể kiểm chứng:

~~~text
Discover old RS, clients, AS and logical resource
  -> Define issuer/audience/scope/token-profile contract
  -> Build new RS with trusted introspection caller
  -> Validate TLS, active/inactive, authorization and cache behavior
  -> Canary with explicit client/tenant/region cohort
  -> Compare decisions, revocation and business side effects
  -> Expand traffic behind acceptance gates
  -> Drain old routes and background jobs
  -> Retire old verifier, credentials and deployment
  -> Verify no residual traffic and preserve audit evidence
~~~

**Câu hỏi quan trọng không phải chỉ là “RS mới đã chạy chưa?”, mà là “mọi request đang đi tới điểm thực thi nào, điểm đó xác minh đúng issuer/resource/token profile và quyền nào, và ta có bằng chứng old path đã được rút an toàn hay chưa?”**

## Tiêu chuẩn và tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): AS introspection, active flag, caller permissions and response metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke endpoint and token/grant revocation behavior.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, client, resource owner, grants and token issuance.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer credential handling and error semantics.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security recommendations and token theft mitigation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource targeting and audience-related token requests.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS caller authentication and sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP-bound tokens and request proof.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque-token configuration and introspector behavior.
- [Spring Security — JWT Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): legacy JWT validation configuration for coexistence/migration.
- [Spring Security — Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/index.html): request authorization and authority mapping.
- [Spring Boot — OAuth2 Resource Server](https://docs.spring.io/spring-boot/reference/security/oauth2.html): Boot security configuration.
- [Spring Framework — HTTP Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient/WebClient and HTTP integration.
- [Micrometer — Reference Documentation](https://docs.micrometer.io/micrometer/reference/): counters, timers, histograms and tag cardinality.
- [OpenTelemetry — Concepts](https://opentelemetry.io/docs/concepts/): traces, spans, links and sampling.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): object-level authorization remains necessary after authentication.
- [OWASP API Security — Broken Authentication](https://owasp.org/API-Security/editions/2023/en/0xa2-broken-authentication/): API authentication design and risks.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive-data exclusion and secure event logging.
- [Google SRE Book — Release Engineering](https://sre.google/sre-book/release-engineering/): staged releases, rollout safety and operational practices.
- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): service monitoring, signals and alert design.
