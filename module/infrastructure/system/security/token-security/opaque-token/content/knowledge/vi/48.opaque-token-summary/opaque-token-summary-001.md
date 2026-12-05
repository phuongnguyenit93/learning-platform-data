# Bản đồ khái niệm opaque token trong OAuth 2.0

## Mục tiêu học tập

Bài **“Bản đồ khái niệm”** thuộc chương **“Tổng kết opaque token”** tổng hợp các thành phần, luồng xử lý và quyết định thiết kế quan trọng khi xây dựng hệ thống OAuth 2.0 sử dụng opaque access token. Đây là bản đồ liên kết các khái niệm: token format, Authorization Server (AS), Resource Server (RS), introspection, scope, audience, client authentication, token lifecycle, storage, cache, revocation, resilience, replay protection, Spring Security, observability và operations.

Opaque token thường là một chuỗi định danh không mang claims có thể được Client hoặc RS tự giải mã. AS quản lý trạng thái token; RS xác minh bằng introspection hoặc một cơ chế resource-specific được AS bảo đảm. Từ đó, hệ thống cần phân biệt rõ **token có tồn tại/active**, **token dành cho resource nào**, **token cấp quyền gì**, và **request hiện tại có được phép thực hiện trên đối tượng dữ liệu cụ thể hay không**.

Sau bài này, người học có thể:

- Vẽ được kiến trúc OAuth AS–Client–RS và luồng cấp/dùng/introspect/revoke token.
- Giải thích opaque token khác JWT ở cách validation, trạng thái và chi phí vận hành.
- Xác định khi nào opaque token phù hợp hơn JWT và các trade-offs cần chấp nhận.
- Phân biệt issuer, subject, client, audience, scope, tenant, expiry và token state.
- Thiết kế AS issuance policy, introspection contract và RS validation pipeline.
- Quản lý vòng đời access token, refresh token, expiration, rotation và revocation.
- Chọn token storage, cache key, cache TTL và invalidation phù hợp với revoke SLO.
- Thiết kế client authentication, TLS, least privilege và sender constraints.
- Phân loại lỗi inactive token, invalid audience, insufficient scope và AS dependency failure.
- Tích hợp opaque introspection với Spring Security.
- Xác định threat model, observability, runbook, migration và test strategy.

## 1. Bức tranh tổng thể

### 1.1. Bốn vai trò cốt lõi

| Thành phần | Trách nhiệm | Điều không nên làm |
|---|---|---|
| Resource Owner / User | Cấp quyền/consent khi flow yêu cầu. | Không tự quyết định claims hoặc quyền ở RS. |
| OAuth Client | Xin token và gửi Bearer credential tới resource. | Không decode/parse opaque access token; không tự mở rộng scope/audience. |
| Authorization Server (AS) | Xác thực Client/grant, quyết định quyền, phát hành, lưu trạng thái, introspect và revoke token. | Không tin resource/scope do Client yêu cầu mà chưa authorize. |
| Resource Server (RS) | Nhận request, xác minh token, audience, scope, tenant và domain policy. | Không coi token active là quyền truy cập mọi API/record. |

### 1.2. Kiến trúc khái niệm

~~~mermaid
flowchart TB
    U["User / Resource Owner"] --> C["OAuth Client"]
    C -->|"Authorization / token request"| AS["Authorization Server"]
    AS -->|"Opaque access token"| C
    C -->|"Bearer token"| RS["Resource Server"]
    RS -->|"Authenticated introspection request"| AS
    AS -->|"active + trusted metadata"| RS
    RS -->|"Audience + scope + domain policy"| API["Protected resource"]
    C -.->|"Refresh / re-auth"| AS
    ADMIN["Admin / Security policy"] -->|"Revoke / disable / rotate"| AS
    AS -.->|"Revocation state / events"| RS
~~~

Client không cần biết token được lưu bằng database, distributed cache hay token store nào. RS không cần giải mã token; nó cần một kết quả introspection đáng tin và policy validation rõ ràng.

### 1.3. Ba luồng cần tách biệt

1. **Issuance:** Client xác thực với AS và xin token cho một grant/resource/scope cụ thể.
2. **Presentation and validation:** Client gửi token tới RS; RS introspects và quyết định request có qua authentication/authorization không.
3. **Lifecycle control:** AS expire/revoke/rotate token; RS cache/invalidation policy xác định thời gian thay đổi có hiệu lực tại resource.

Đừng gộp ba luồng thành một khái niệm “login thành công”. Token issuance success không chứng minh RS đã sẵn sàng; introspection active không chứng minh scope/tenant/object authorization pass; revoke commit không chứng minh mọi RS đã ngừng chấp nhận token.

## 2. Mô hình token: opaque và JWT

### 2.1. Opaque access token

Opaque token là credential mà Client/RS không dựa vào cấu trúc nội tại để đọc claims. Token có thể là random handle tham chiếu tới server-side state hoặc một format riêng của AS. Hình thức chuỗi không phải security proof; điều quan trọng là AS và RS có contract xác minh.

Ví dụ minh họa:

~~~text
7qN3...random-looking-token...vP9x
~~~

Client chỉ lưu và gửi token như Bearer credential. RS gửi token tới AS introspection endpoint bằng authenticated server-to-server request. AS trả `active` cùng metadata được phép chia sẻ cho RS.

### 2.2. JWT access token

JWT thường có cấu trúc header.payload.signature. RS có thể xác minh chữ ký, issuer, audience, expiry và claims bằng key/metadata phù hợp mà không gọi AS cho từng request. JWT có thể giảm network dependency nhưng thu hồi tức thời khó hơn nếu RS chỉ xác minh chữ ký cục bộ.

JWT không tự động an toàn hơn opaque; opaque không tự động riêng tư hơn. Cả hai đều cần audience, scope, lifetime, sender constraints, secure transport và authorization policy.

### 2.3. So sánh theo quyết định kiến trúc

| Tiêu chí | Opaque access token | JWT access token |
|---|---|---|
| Client đọc claims | Không; coi là chuỗi opaque. | Có thể decode, nhưng decode không đồng nghĩa verify. |
| RS validation | Thường introspection tới AS hoặc trusted validation service. | Thường verify signature và claims cục bộ. |
| Revocation | AS có thể thay đổi active state; hiệu lực tại RS phụ thuộc cache/propagation. | Local signature validation không tự biết revoke nếu không có denylist/introspection/state check. |
| AS dependency | Có trên cache miss hoặc theo refresh policy. | Có thể ít hơn khi dùng local key validation; vẫn cần key discovery/rotation. |
| Latency | Có thêm network/cache cost. | Thường thấp hơn cho validation cục bộ. |
| Data exposure | Claims không nằm trong token string. | Claims có thể đọc được bởi người có token; payload thường không được mã hóa. |
| Cache design | Cần cache introspection state, audience, scope và freshness. | Cần JWKS/key cache và policy cho claim validation. |
| Phù hợp | Centralized state, revocation, policy change và server-side control. | Distributed validation, low latency, giảm dependency runtime. |
| Rủi ro chính | AS outage, introspection capacity, cache staleness. | Key/algorithm/config mistakes, stale claims, revoke propagation. |

### 2.4. Chọn opaque khi nào?

Cân nhắc opaque khi:

- AS cần kiểm soát token state tập trung.
- Revocation và policy changes cần được phản ánh tương đối nhanh tại RS.
- Không muốn đưa claims trực tiếp vào token.
- Có thể vận hành AS introspection capacity, network security và cache freshness.
- Resource Servers có thể dùng một contract introspection thống nhất.

Cân nhắc JWT khi:

- RS cần validation cục bộ với latency thấp.
- AS và RS có key distribution/rotation đáng tin cậy.
- Claims có thể chấp nhận stale tới expiry hoặc có revocation overlay.
- Hệ thống có thể vận hành issuer/audience/algorithm policy chặt chẽ.

Có thể coexist hai formats, nhưng routing phải deterministic và validator phải strict. Không thử JWT, thất bại thì fallback opaque hoặc ngược lại; fallback như vậy tạo format-confusion/downgrade surface.

## 3. Bản đồ danh tính và quyền

### 3.1. Các trường không được đánh đồng

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| `iss` | Authorization Server phát hành token. | `https://auth.example.test` |
| `sub` | Chủ thể được token đại diện. | `user-42` hoặc service identity |
| `client_id` | OAuth Client đã xin token. | `orders-worker` |
| `aud` | Resource Server dự kiến nhận token. | `orders-api` |
| `scope` | Nhóm hành động được cấp. | `orders:read` |
| `tenant` | Phạm vi dữ liệu/khách hàng. | `tenant-17` |
| `exp` | Thời điểm hết hạn. | Unix timestamp |
| `active` | Trạng thái token theo AS introspection profile. | Boolean |

Client identity không thay subject; subject không thay audience; audience không thay scope; scope không thay object-level authorization.

### 3.2. Bốn lớp kiểm soát

~~~mermaid
flowchart TB
    A["1. Token state<br/>active, expiry, revoke"] --> B["2. Resource binding<br/>issuer + audience"]
    B --> C["3. Permission<br/>scope + client/subject policy"]
    C --> D["4. Data authorization<br/>tenant + object + relationship"]
    D --> E["Allow operation"]
~~~

Một request chỉ được phép khi các lớp cần thiết đều pass. Một token active có thể sai audience; audience đúng có thể thiếu scope; scope đúng có thể vẫn không cho phép đọc object thuộc tenant khác.

### 3.3. Authentication và authorization

- **Authentication/token validation:** credential có được AS tin cậy xác minh và có được chấp nhận cho resource hiện tại không?
- **Authorization:** subject/client có được thực hiện action cụ thể trên resource object này không?

Không dùng một cờ `authenticated=true` làm quyết định cuối cho mọi route.

## 4. Luồng cấp opaque access token

### 4.1. Token request

Ví dụ Client Credentials với resource indicator:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=orders:read&
resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

AS cần xác thực Client, grant, resource, scope và policy. Tham số `resource` theo RFC 8707 là yêu cầu của Client, không phải bằng chứng Client có quyền.

### 4.2. AS issuance decision

~~~text
authenticate client
validate grant / subject / consent
validate requested resource against client and grant policy
intersect requested scopes with allowed scopes
apply tenant, risk, lifetime and sender-binding policy
persist token state
return opaque token only after successful commit
~~~

AS không nên cấp token chỉ vì request syntax hợp lệ. Resource, scope và expiry cần được authorize theo Client registration, subject/grant, tenant và risk policy.

### 4.3. Token response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<OPAQUE_ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

Client nhận `expires_in` từ token response và quản lý expiry theo metadata tin cậy. Client không decode access token để tìm `exp`, `aud`, role hoặc tenant.

### 4.4. Những điều Client cần làm

- Lưu token trong secure storage phù hợp với platform.
- Chỉ gửi qua `Authorization: Bearer` trên TLS cho HTTP API thông thường.
- Không đưa access/refresh token vào query, URL, fragment, logs, analytics hoặc ticket.
- Không tự mở rộng scope hoặc đổi audience.
- Xử lý 401/403 có bounded retry, không tạo refresh loop.
- Giữ OIDC ID token handling riêng với access token.
- Refresh token có lifecycle và rotation semantics độc lập.

## 5. Introspection: cầu nối giữa opaque token và RS

### 5.1. RFC 7662 request

RS gửi token tới introspection endpoint của AS qua TLS và xác thực chính RS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RESOURCE_SERVER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>
~~~

Introspection credential là credential của RS để gọi AS; nó khác access token của user/client. Không dùng browser/mobile Client secret làm introspection credential.

### 5.2. Introspection response

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://api.example.test/orders"],
  "client_id": "orders-worker",
  "sub": "service-orders",
  "scope": "orders:read",
  "exp": 1893492600
}
~~~

Ví dụ minh họa một AS profile. RFC 7662 định nghĩa `active`; các metadata bổ sung phụ thuộc AS/profile, caller permissions và contract. RS phải biết field nào bắt buộc cho security decision.

### 5.3. Introspection flow

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant A as Authorization Server
    participant DB as Token Store

    C->>R: Request + Authorization: Bearer token
    R->>R: Parse Bearer credential
    R->>A: Authenticated POST /introspect
    A->>DB: Lookup token and evaluate state
    DB-->>A: Token record / grant / expiry / revoke state
    A-->>R: active + permitted metadata
    R->>R: Validate issuer, audience, expiry, scope
    R->>R: Tenant and object authorization
    R-->>C: Protected response or denial
~~~

### 5.4. `active:true` không phải authorization đầy đủ

RS vẫn cần kiểm:

1. Response đến từ trusted AS và authenticated channel.
2. `active` là Boolean `true`.
3. Issuer/trust context hợp lệ.
4. Audience bao gồm chính RS/resource hiện tại.
5. Expiry còn hiệu lực theo clock policy.
6. Scope đủ cho action.
7. Token class và sender binding đúng nếu áp dụng.
8. Tenant/object/domain policy cho phép request.

### 5.5. Missing metadata

Nếu RS cần audience nhưng AS không trả `aud`, không suy từ Host header, Client ID hoặc request parameter. Cần AS–RS contract có metadata cần thiết hoặc một resource-specific introspection binding được AS enforce. Trong lúc không có bằng chứng resource binding, protected request phải fail closed.

## 6. Audience và scope: hai trục khác nhau

### 6.1. Audience xác định resource recipient

Audience trả lời: token được cấp cho Resource Server nào? Ví dụ:

~~~text
orders-api
payments-api
inventory-api
profile-api
~~~

RS cần có expected audience từ trusted configuration/catalog và kiểm exact match theo AS–RS contract. Không lấy expected audience từ Host header, query parameter, arbitrary request header hoặc token chưa xác minh.

### 6.2. Scope xác định permission

Scope trả lời: token cho phép hành động nào trong resource context?

~~~text
orders:read
orders:write
payments:read
payments:refund
inventory:read
inventory:adjust
~~~

Audience đúng nhưng thiếu scope vẫn phải deny action. Scope đúng nhưng audience sai vẫn phải reject token.

### 6.3. Tenant và object authorization là lớp tiếp theo

Token có thể có audience orders-api và scope orders:read, nhưng vẫn không được đọc mọi đơn hàng. RS cần xác minh tenant context, subject/client relationship, object ownership và business policy.

### 6.4. Single audience và multiple audiences

Single-audience token thường giảm cross-resource replay và đơn giản hóa cache/authorization. Multi-audience chỉ phù hợp khi các APIs thuộc cùng trust boundary, scope semantics rõ và có threat review. Không dùng wildcard như all-apis để thuận tiện.

### 6.5. Resource indicators

RFC 8707 định nghĩa resource để Client chỉ ra resource dự kiến. AS vẫn phải authorize Client/grant/resource/scope và bind token với resource được cấp. Client gửi resource không phải bằng chứng được cấp quyền.

### 6.6. Token exchange và downstream calls

Nếu Orders cần gọi Payments thay mặt user, không forward token có audience orders-api. Có thể dùng token exchange theo RFC 8693 nếu AS hỗ trợ và delegation policy cho phép; hoặc dùng workload identity/service credential. Exchanged token cần audience/scope dành cho downstream resource và không vượt quyền gốc.

## 7. Token lifecycle: từ issue tới revoke

### 7.1. Lifecycle tổng quát

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Issued: AS authorizes and commits
    Requested --> Denied: policy rejects
    Issued --> Active: token usable
    Active --> Cached: RS introspection result
    Cached --> Active: cache hit within freshness
    Active --> Expired: exp reached
    Active --> Revoked: AS revoke / grant disabled
    Cached --> Revoked: invalidation or TTL expiry + recheck
    Expired --> [*]
    Revoked --> [*]
    Denied --> [*]
~~~

Các state trong sơ đồ là mô hình tư duy. State machine thực tế của AS có thể thêm pending, rotated, suspended, compromised hoặc grant-family states.

### 7.2. Access token và refresh token

| Token | Mục đích | Cách sử dụng |
|---|---|---|
| Access token | Gọi Resource Server. | Bearer header hoặc sender-constrained presentation theo profile. |
| Refresh token | Xin access token mới. | Chỉ gửi tới AS token endpoint; không gửi tới RS. |
| ID token (OIDC) | Thông tin authentication cho OIDC Client. | Validate theo OIDC; không dùng thay access token. |
| One-time ticket | Handshake/use case hẹp nếu được thiết kế. | TTL rất ngắn, single-use, audience/path bound; không thay access token dài hạn. |

### 7.3. Expiration

AS đặt expiry theo risk, grant, resource, client type và session policy. Client lấy expiry từ token response metadata đáng tin như expires_in; RS kiểm expiry từ introspection metadata hoặc contract. Clock skew cần bounded và được vận hành thống nhất.

Không đặt TTL quá dài chỉ để giảm introspection traffic. Token lifetime là một phần blast-radius control, nhưng không thay revoke, audience, scope hoặc sender constraints.

### 7.4. Revocation

RFC 7009 định nghĩa token revocation endpoint. AS có thể revoke token hoặc grant/family theo policy. Tuy nhiên, hiệu lực tại RS còn phụ thuộc:

- Positive cache TTL.
- Cache invalidation event/propagation.
- Replica/read-after-write consistency.
- In-flight introspection responses.
- Multi-region lag.
- RS outage/failover behavior.

Đo revoke latency từ AS commit tới lần cuối cùng RS còn chấp nhận token, không chỉ đo HTTP 200 của revoke endpoint.

### 7.5. Rotation và refresh token reuse

Refresh token rotation thường phát token mới và vô hiệu hóa token cũ theo AS policy. Cần xử lý:

- Persist token mới atomically.
- Concurrent refresh từ nhiều threads/workers.
- Retry sau response timeout.
- Client crash giữa response và secure storage update.
- Reuse detection và token family revocation.
- Session logout/disable.
- Recovery không tạo refresh storm.

Không giả định retry refresh luôn idempotent; semantics phải được kiểm theo AS.

### 7.6. Replay protection

Bearer token có thể bị replay bởi bất kỳ bên nào sở hữu token còn hiệu lực. Controls gồm:

- TLS, secure storage và không log credential.
- Short lifetime, narrow audience và least-privilege scope.
- Revocation/rotation và anomaly detection.
- DPoP hoặc mTLS-bound tokens khi phù hợp.
- Nonce/jti/replay cache theo sender-constrained protocol.
- Không đưa token vào URL, query, referrer, logs hoặc ticket.

Opaque format không tự ngăn replay. Token không đọc được vẫn có thể được sử dụng như Bearer credential.

## 8. Token storage và transport

### 8.1. AS storage

AS cần lưu hoặc quản lý đủ dữ liệu để introspect và revoke. Một record logic có thể gắn:

~~~text
token_identifier / safe lookup key
token_hash_or_hmac
issuer
client_id
subject / grant reference
audience / resource
granted scopes
tenant context (if required)
issued_at
expires_at
revocation / status
sender binding (if used)
key or record version
~~~

Đây là schema khái niệm, không phải bắt buộc của RFC. Không lưu plaintext token nếu không cần; nếu dùng hash/HMAC, phải quản lý key rotation, lookup semantics, entropy và constant-time comparison phù hợp.

### 8.2. Token lookup

Opaque token cần lookup nhanh, chống enumeration và không làm lộ token existence. Thiết kế phải xét:

- High-entropy token generation.
- Hash/HMAC index và key versioning.
- DB/cache consistency.
- Atomic revoke/update.
- Rate limits cho invalid/random tokens.
- Timing/error behavior không tiết lộ state.
- Backup/restore không hồi sinh token đã revoke.

### 8.3. Client storage

Client lưu access/refresh token theo platform security model:

- Backend: secret manager hoặc protected server-side store.
- Mobile: OS secure storage/keystore/keychain theo khả năng platform.
- Browser: cân nhắc BFF session để token ở server-side; tránh persistent JS-readable storage nếu threat model không chấp nhận.
- Worker: workload identity/secret manager, rotation và restricted process access.

Không lưu token trong source code, local logs, crash reports, analytics hoặc shared files.

### 8.4. Transport

HTTP API thông thường dùng:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

Không dùng query parameter access_token. URL có thể xuất hiện trong browser history, Referer, proxy/CDN/WAF logs, APM, analytics và support tickets. EventSource/WebSocket cần BFF/session, fetch streaming hoặc one-time ticket được threat review; không đưa long-lived access token vào URL.

### 8.5. TLS và hop security

- TLS và hostname verification giữa Client–RS, RS–AS.
- Introspection caller credential riêng, least privilege.
- Internal service hops có mTLS khi phù hợp.
- Không forward Authorization header tới untrusted redirect origin.
- Redact headers, URL, bodies và exception context ở mọi observability layer.
- Không coi internal network là trust boundary duy nhất.

## 9. Client authentication và introspection authorization

### 9.1. Hai loại credential khác nhau

- OAuth Client authentication: Client chứng minh identity với AS khi xin token.
- Introspection caller authentication: RS chứng minh identity với AS khi introspect token.
- Access token: credential đại diện authorization tới RS.

Không dùng nhầm Client secret như access token, hoặc dùng browser/mobile secret để authenticate introspection.

### 9.2. Client authentication methods

AS có thể hỗ trợ client secret basic/post, private_key_jwt, mTLS hoặc phương thức khác theo profile. Chọn theo threat model, platform và AS capability. Secret phải unique per Client, least privilege, rotation và audit.

Không gửi client secret trong URL. Không chia sẻ một secret cho nhiều unrelated Clients vì làm mất khả năng cô lập/rotate.

### 9.3. Introspection endpoint protection

Introspection endpoint phải:

- Yêu cầu authenticated caller.
- Authorize caller chỉ được introspect tokens trong phạm vi phù hợp.
- Dùng TLS và trust configuration rõ.
- Rate-limit/bound request size và timeout.
- Không trả metadata quá mức cần thiết.
- Không log token/request body/response nhạy cảm.
- Có monitoring cho caller auth failures, latency, 429 và 5xx.

### 9.4. Credential rotation

RS introspection secret/certificate cần rotation có overlap window và rollback plan. Kiểm mọi RS instances/regions dùng credential revision mới trước khi retire credential cũ. Nếu AS caller trả 401/403, đây có thể là integration/config failure, không phải token inactive.

## 10. Cache và hiệu năng

### 10.1. Vì sao cần cache?

Introspection trên mỗi request có thể tạo AS load, network latency và dependency. Cache positive/negative result giảm traffic nhưng tạo freshness/revocation trade-off.

### 10.2. Cache key

Cache entry cần gắn với ít nhất:

- Trusted issuer/AS.
- Token identity an toàn (không log raw token).
- Resource/audience context.
- Introspection caller/policy context nếu ảnh hưởng visibility.
- Metadata/policy version.
- Expiry/freshness deadline.
- Revocation/invalidation generation khi có.

Không cache chỉ theo subject, client ID hoặc scope. Cùng subject có thể có nhiều tokens khác audience, scope và expiry.

### 10.3. Hard TTL

Positive cache TTL phải bị giới hạn:

~~~text
cache_deadline = min(
    introspection_time + configured_ttl,
    token_expiration,
    revocation_freshness_deadline
)
~~~

Không reset hard expiry theo sliding TTL mỗi lần cache hit. Cache TTL dài hơn revoke SLO làm tăng thời gian token đã revoke vẫn được chấp nhận.

### 10.4. Negative caching và lỗi kỹ thuật

- AS trả active:false: có thể negative-cache ngắn theo policy.
- Timeout, DNS/TLS, 429, 5xx: technical failure, không phải inactive.
- AS caller 401/403: caller credential/authorization failure.
- Malformed response/missing required metadata: contract failure.
- Không cache dependency error thành negative token result.

### 10.5. Load model

Nếu RS nhận N requests/s, opaque token share là P và cache hit ratio là H:

~~~text
introspection_misses_per_second
    = N * P * (1 - H)
~~~

AS store reads có thể thấp hơn introspection misses nếu AS có cache riêng; load thực tế còn phụ thuộc token churn, cold cache, concurrency, retry và multi-region routing.

### 10.6. Stampede và resilience

Dùng bounded concurrency, connection pool, timeout, circuit breaker, bulkhead, backoff/jitter và single-flight/cache coalescing khi phù hợp. Retry không được khuếch đại AS outage. Cache miss khi AS unavailable phải fail closed; chỉ dùng fresh cached result trong freshness budget đã duyệt.

### 10.7. Multi-region

Cache invalidation, replica lag, config drift và failover phải được kiểm thử. Region B không thể assume Region A đã revoke hoặc cập nhật audience policy. DR restore không được làm token revoked trở lại active.

## 11. Resilience và error semantics

### 11.1. Phân biệt các outcome

| Outcome | Ý nghĩa | RS behavior |
|---|---|---|
| Introspection 200, active false | AS xác nhận token inactive theo profile. | Reject credential. |
| active true, wrong audience | Token active nhưng dành resource khác. | Reject credential. |
| active true, missing required audience | Không đủ evidence resource binding. | Fail closed/contract error. |
| Correct audience, insufficient scope | Authentication pass; permission thiếu. | Deny action. |
| AS caller 401/403 | RS credential/authorization sai. | Integration alert; không coi user token inactive. |
| AS 429 | Rate limited. | Bounded backoff; không fail open. |
| AS timeout/5xx/TLS/DNS | Dependency không xác minh được. | Fail closed khi không có fresh proof. |
| Malformed JSON/type | Contract/protocol error. | Reject và alert. |

### 11.2. Fail closed không có nghĩa gộp mọi lỗi

RS không cấp quyền khi không thể xác minh token. Nhưng cần giữ error class để vận hành:

- Invalid token: token inactive, expired, wrong issuer/audience hoặc malformed.
- Insufficient scope: token hợp lệ cho resource nhưng không đủ quyền action.
- Dependency failure: AS không khả dụng hoặc caller auth sai.
- Contract failure: metadata bắt buộc thiếu/sai type.
- Domain denial: tenant/object/business policy từ chối.

Không biến timeout thành active:false; không negative-cache lỗi kỹ thuật.

### 11.3. Timeouts và retries

- Đặt connect/read timeout phù hợp SLO.
- Giới hạn retry, có backoff và jitter.
- Không retry mọi 4xx.
- Không tạo retry storm từ mỗi RS instance.
- Dùng bulkhead/connection pool isolation.
- Circuit breaker mở khi dependency suy giảm.
- Phân biệt cache hit hợp lệ với cache miss cần AS.
- Khi cache miss và AS unavailable, fail closed.

### 11.4. Circuit breaker và cached state

Circuit breaker bảo vệ AS khỏi retry storm, không biến token thành trusted. Khi breaker open:

- Cache entry chỉ dùng nếu còn trong approved freshness/expiry budget.
- Không có fresh entry thì request protected phải fail closed.
- Không fallback sang JWT decoder nếu token không được định tuyến/validator cho phép.
- Emit dependency error metrics và alert.
- Recovery phải tránh cold-cache stampede.

### 11.5. Revocation trong lúc request đang chạy

Có thể có race giữa introspection active response, revoke event và cache write. Dùng generation/version/fencing hoặc invalidation semantics để stale response không ghi đè trạng thái mới hơn. Xác định rõ consistency boundary và request in-flight behavior trong revoke SLO.

## 12. Spring Security: ghép các lớp validation

### 12.1. Resource Server opaque-token support

Spring Security cung cấp opaque token support qua introspector. Cấu hình khái niệm:

~~~java
@Bean
SecurityFilterChain apiSecurity(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector) throws Exception {

    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque
                .introspector(introspector)));

    return http.build();
}
~~~

Cấu hình này minh họa authentication và scope authorization. Ứng dụng vẫn cần kiểm audience/issuer/tenant/domain policy nếu chưa được enforce trong introspector hoặc authorization layer.

### 12.2. OpaqueTokenIntrospector

Introspector là extension point nhận token và trả authenticated principal/attributes/authorities sau khi xác minh. Có thể wrap/decorate để thêm:

- Expected audience exact match.
- Required issuer/resource contract.
- Strict metadata type validation.
- Token class check.
- Tenant/sender binding.
- Metrics và safe reason codes.

Không để exception chứa raw token hoặc full introspection response.

### 12.3. Validation order

Một pipeline có thể là:

~~~text
1. Resolve Bearer token from Authorization header
2. Call trusted AS introspection (or approved cache)
3. Require active == true
4. Validate issuer and token class
5. Validate expected audience
6. Validate expiry and clock policy
7. Map scopes to authorities
8. Validate sender constraint if used
9. Apply tenant and domain/object authorization
10. Execute business action
~~~

Các bước có thể được thực thi ở nhiều components, nhưng order và trust boundaries phải rõ. Không để controller/business code tự decode opaque token.

### 12.4. Token resolver và transport

HTTP API thông thường chỉ nhận Bearer token trong Authorization header. Tắt URI query parameter và form body token transport nếu không có exception được review. Không chấp nhận nhiều credential transports đồng thời; không fallback query khi header malformed.

### 12.5. Filter chain và nhiều resources

Nếu một deployment phục vụ nhiều logical resources, expected audience phải được map theo trusted route/resource boundary. Có thể tách service/FilterChain hoặc dùng resolver/manager với policy mapping rõ. Không lấy expected audience từ caller-controlled header hoặc Host header chưa trust.

### 12.6. Unit và integration tests

- Valid active token, correct audience/scope.
- Inactive, expired, wrong issuer/audience.
- Missing/malformed audience.
- Insufficient scope.
- Tenant/object mismatch.
- AS timeout/caller 401/429/5xx.
- Cache hit/miss/revoke invalidation.
- Query token rejected.
- Exception/log redaction.
- Multiple Resource Servers cùng issuer nhưng audience khác nhau.

## 13. Threat model: các rủi ro cần nhớ

### 13.1. Credential theft và replay

Opaque token vẫn là Bearer credential. Kẻ có token có thể replay trong lifetime và audience/scope cho phép. Bảo vệ token ở mọi điểm: issuance response, Client storage, transport, logs, traces, cache, support workflows và backups.

### 13.2. Cross-resource replay / confused deputy

Nếu RS chỉ kiểm active hoặc audience wildcard, token dành cho một API có thể được chấp nhận ở API khác. Exact audience validation, least privilege, token exchange và downstream policy giúp giữ resource boundary.

### 13.3. Token leakage qua URL/logs

Không đưa access/refresh token vào query, path, fragment, redirect hoặc analytics. URL có thể xuất hiện trong browser history, Referer, proxy/CDN/WAF logs, APM và ticket. Dùng Authorization header qua TLS và redaction ở nguồn.

### 13.4. Introspection abuse

Nếu introspection endpoint không yêu cầu caller authentication hoặc trả metadata quá rộng, attacker có thể enumerate token state hoặc lấy PII/permission metadata. Dùng authenticated RS identity, authorization, rate limit, response minimization và monitoring.

### 13.5. Cache poisoning/staleness

Cache key thiếu issuer/resource context có thể gây privilege bleed. TTL quá dài làm revoke chậm; negative cache nhầm technical errors có thể gây outage. Bind cache với token/resource/policy và hard freshness deadline.

### 13.6. Client secret compromise

Secret dùng chung giữa nhiều Clients làm blast radius lớn. Mỗi Client/RS caller cần credential riêng, least privilege, rotation, audit và secret manager.

### 13.7. Multi-tenant isolation

Audience đúng không chứng minh tenant đúng. RS phải lấy tenant identity từ trusted context và kiểm tenant/object relationship; không tin header do caller tự chọn.

### 13.8. Sender-constrained tokens

DPoP hoặc mTLS có thể giảm replay bằng cách ràng buộc token với proof/certificate. Đây là control bổ sung; không thay audience, scope, expiry hoặc authorization. RS phải verify proof/binding đúng protocol.

### 13.9. Security controls theo lớp

| Lớp | Controls chính |
|---|---|
| AS issuance | Client/grant/resource authorization, least scope, expiry, sender binding. |
| Token store | High entropy, safe lookup, atomic revoke, encryption/access control. |
| Client | Secure storage, header transport, no logging, bounded refresh. |
| RS | Introspection, issuer/audience/scope/exp, tenant/object authorization. |
| Network | TLS, hostname verification, mTLS where appropriate. |
| Cache | Resource-bound key, hard TTL, invalidation/fencing. |
| Observability | Redaction, bounded labels, no raw tokens. |
| Operations | Rotation, revoke runbook, incident response, DR validation. |

## 14. Observability: đo đúng điều cần đo

### 14.1. Metrics gợi ý

| Metric | Type | Ý nghĩa |
|---|---|---|
| oauth_introspection_total | Counter | Số lần introspection theo bounded outcome. |
| oauth_introspection_duration_seconds | Histogram | Latency AS dependency. |
| oauth_introspection_errors_total | Counter | Timeout/caller-auth/429/5xx/malformed. |
| oauth_token_cache_total | Counter | Cache hit/miss/expired/invalidation. |
| oauth_audience_validation_total | Counter | Match/mismatch/missing/malformed. |
| oauth_scope_authorization_total | Counter | Allow/deny theo action class. |
| oauth_revocation_detection_seconds | Histogram | Revoke propagation tới RS. |
| oauth_token_issued_total | Counter | Issuance theo bounded grant/resource cohort. |

Tên metric là conventions minh họa; chọn naming theo telemetry platform. Labels phải bounded, không chứa raw token, subject, arbitrary tenant hoặc full URL.

### 14.2. Tách authentication và authorization metrics

Đừng gộp audience mismatch, inactive token, insufficient scope và business denial thành một authentication failure. Tách outcome giúp phân biệt security attack, Client misconfiguration, AS outage và domain policy.

### 14.3. PromQL ví dụ

~~~promql
sum by (resource_server) (
  rate(oauth_introspection_errors_total[5m])
)
~~~

Tỷ lệ audience mismatch:

~~~promql
sum by (resource_server) (
  rate(oauth_audience_validation_total{result="mismatch"}[5m])
)
/
clamp_min(
  sum by (resource_server) (
    rate(oauth_audience_validation_total[5m])
  ),
  0.000001
)
~~~

Chỉ dùng query khi metric ghi một outcome cuối cùng cho mỗi attempt, label cardinality được kiểm soát và scrape freshness được theo dõi.

### 14.4. Logs và traces

Chỉ ghi safe metadata: service/resource alias, bounded outcome, status class, duration, config revision và correlation ID. Không log raw token, Authorization header, introspection request body, full response hoặc stable token fingerprint.

Redaction nên diễn ra tại SDK/source trước export, sau đó có defense-in-depth ở collector/backend. Dashboard masking không đảm bảo raw data đã biến mất khỏi queues, archives và backups.

### 14.5. Synthetic probes

Dùng synthetic credentials/test identities để kiểm:

- Active token đúng audience được accept.
- Wrong audience bị reject.
- Missing/malformed audience bị reject.
- Revoked token bị reject trong SLO.
- AS outage/cache miss fail closed.
- Cache hit không cross-resource.
- No raw token trong logs/traces.
- Tất cả regions/instances dùng đúng config.

Không dùng production bearer token để kiểm telemetry redaction.

## 15. Operations và runbook

### 15.1. Trước production rollout

- AS introspection endpoint và caller authentication được test.
- Resource catalog/audience và scope mapping có owner.
- RS validation pipeline hoàn chỉnh.
- Cache TTL/revoke freshness budget được chốt.
- AS/DB/connection pool capacity có headroom.
- Timeout/retry/circuit breaker/bulkhead được cấu hình.
- Metrics/dashboard/alerts và on-call runbook sẵn sàng.
- Synthetic negative tests pass.
- Log/trace redaction được chứng minh.
- Rollback và DR recovery đã được diễn tập.

### 15.2. Khi RS trả 401 tăng

1. Phân biệt invalid token với AS dependency/caller-auth failure.
2. Kiểm token acquisition/expiry/refresh và Client transport.
3. Kiểm issuer, audience, scope, tenant và clock skew.
4. Kiểm AS introspection endpoint/credentials/TLS.
5. Kiểm cache staleness, negative cache và replica lag.
6. Kiểm config revision/filter chain.
7. Giữ fail closed; không tắt auth hoặc mở scope để chữa nhanh.
8. Chạy synthetic tests và xác minh mọi regions.

### 15.3. Khi revoke không có hiệu lực đúng hạn

- Xác nhận AS revoke commit và token/grant/family semantics.
- Kiểm positive cache TTL và invalidation event.
- Kiểm L1/L2 cache, replica lag và in-flight response.
- Kiểm multi-region propagation và stale cache restoration.
- Đo last RS acceptance và last rejection.
- Invalidate/fence theo policy; không reset TTL.
- Nếu SLO bị vi phạm, dừng rollout/high-risk usage và xử lý incident.

### 15.4. Khi AS outage

- Circuit breaker/bulkhead bảo vệ AS.
- Cache hit chỉ được dùng trong approved freshness/expiry budget.
- Cache miss/expired không có trusted proof thì fail closed.
- Không fallback sang JWT validator nếu token format/route không được phép.
- Không biến timeout thành active:false.
- Không retry storm.
- Theo dõi recovery và cold-cache load.

### 15.5. Khi token lộ

- Ngừng nguồn phát sinh leak.
- Xác định token/grant/resource/scope/lifetime và nơi đã lưu.
- Revoke token/grant/family theo incident scope.
- Rotate refresh token/client secret/key nếu liên quan.
- Xác minh mọi RS/regions từ chối.
- Lock down, redact và purge logs/exports/backups theo retention/legal policy.
- Kiểm replay và resource actions bằng safe correlation.
- Reissue credential/session và cập nhật regression tests.

## 16. Migration JWT sang opaque

### 16.1. Migration là thay đổi end-to-end

Migration liên quan:

- AS token issuance format và per-client/issuer capability.
- Client libraries/SDKs và mọi nơi parse access token.
- RS validation paths, introspection clients và authorization policy.
- API Gateway, service mesh và downstream consumers.
- Cache, DB, AS capacity và revocation.
- Observability, alerting, runbooks và incident response.
- Partner/mobile versions, rollout owners và rollback.

Không giả định AS hỗ trợ per-client format switch; capability này phụ thuộc implementation/vendor. Xác minh contract trước khi thiết kế cohort.

### 16.2. Các bước rollout

~~~mermaid
flowchart TD
    I["Inventory Clients and consumers"] --> A["Verify AS format capability"]
    A --> R["Deploy RS opaque validation"]
    R --> T["Test audience/scope/cache/revoke"]
    T --> C["Upgrade Client: opaque handling"]
    C --> K["Internal canary"]
    K --> G{"Security and SLO gates pass?"}
    G -->|No| B["Freeze / rollback issuance"]
    G -->|Yes| W["Promote next Client cohort"]
    W --> D{"All cohorts and token lifetimes drained?"}
    D -->|No| W
    D -->|Yes| L["Retire legacy path with review"]
~~~

### 16.3. Client inventory

Ghi nhận mọi Client, grant, owner, audience, scope, token lifetime, RS consumers, traffic, regions, JWT parsing, shared libraries, mobile/partner version và rollback owner. Client không có owner hoặc consumer chưa rõ không nên vào cohort.

### 16.4. Coexistence

RS phải hỗ trợ formats cần thiết trước khi AS phát format mới. Routing phải deterministic theo trusted issuer/route/config. Nếu validator fail, không fallback sang validator khác. Common authorization policy phải giữ audience/scope/tenant semantics tương đương.

### 16.5. Canary và promotion gates

Canary cần đi qua token issue, API calls, refresh, expiry và revoke. Theo dõi auth success/denial, audience/scope correctness, introspection latency/errors, cache hit/miss, AS/DB load, revoke SLO và Client crash/retry. Không promote khi thiếu traffic/sample, chưa qua lifecycle cycle hoặc telemetry không đáng tin.

### 16.6. Rollback

Rollback issuance không đồng nghĩa gỡ validator. Nếu opaque tokens đã được phát và còn active, RS vẫn cần validate chúng cho tới khi expire/revoke/drain. Giữ JWT path cho legacy tokens/ID tokens còn dùng. Gỡ validator/keys chỉ sau khi inventory, token lifetime, refresh sessions và consumer coverage chứng minh không còn dependency.

## 17. Anti-pattern cần tránh

| Anti-pattern | Vì sao nguy hiểm | Hướng đúng |
|---|---|---|
| Client decode opaque access token | Vi phạm opaque contract và tạo coupling. | Coi token là Bearer credential; dùng API/ID token đúng mục đích. |
| RS chỉ kiểm active | Bỏ audience/scope/tenant. | Full validation và domain authorization. |
| Không kiểm audience | Cross-resource replay/confused deputy. | Expected audience exact match. |
| Scope thay audience | Permission bị dùng sai resource. | Hai trục độc lập. |
| Wildcard audience | Blast radius quá rộng. | Resource identifiers hẹp. |
| Token query parameter | Browser/log/referrer leakage. | Authorization header qua TLS. |
| Forward token sai audience | Downstream nhận credential không dành cho nó. | Token exchange hoặc workload identity. |
| Fallback validator khi lỗi | Format confusion/downgrade. | Deterministic routing, fail closed. |
| Cache key theo subject | Cross-token/resource privilege bleed. | Bind token, issuer, resource, policy context. |
| Cache TTL quá dài | Revoke chậm. | Hard TTL theo exp/revoke SLO. |
| Cache timeout thành inactive | Nhầm dependency error với token state. | Error class riêng. |
| Introspection caller dùng chung secret | Blast radius/rotation khó. | Unique credential, least privilege. |
| Log raw token/introspection response | Credential/PII exposure. | Redaction tại source, safe metadata. |
| Client refresh loop | AS overload và token family revoke. | Bounded retry, concurrency coordination. |
| Rollback gỡ validator ngay | Token cũ còn sống bị reject hoặc fallback sai. | Drain/revoke trước khi retire. |
| Coi internal network là trust | Lateral movement và token forwarding. | TLS/mTLS, audience, least privilege. |

## 18. Quyết định kiến trúc: câu hỏi dẫn đường

### 18.1. Chọn token format

- AS có cần centralized token state/revocation không?
- RS có thể chịu introspection latency và dependency không?
- AS có đủ capacity, availability và multi-region consistency không?
- JWT local validation có chấp nhận stale claims tới expiry không?
- Có sender-constrained tokens hoặc policy update cần thiết không?

### 18.2. Thiết kế audience và scope

- Resource Server nào là intended recipient?
- Resource identifier canonical và owner là ai?
- AS có authorize resource indicator không?
- Introspection có trả audience hoặc enforce resource-specific binding không?
- Scope namespace và action mapping là gì?
- Tenant/object policy ở đâu?
- Multi-audience có thực sự cần thiết không?

### 18.3. Thiết kế lifecycle

- Access token lifetime bao lâu theo risk?
- Refresh token rotation/reuse semantics ra sao?
- Revoke token, grant hay family?
- Revoke freshness SLO là bao nhiêu?
- Cache TTL/invalidation có đáp ứng SLO không?
- Logout/disable/compromise ảnh hưởng các regions thế nào?

### 18.4. Thiết kế resilience

- Timeout/connection pool/retry/bulkhead/circuit breaker budgets?
- AS outage và cold-cache behavior?
- Cache miss có fail closed không?
- Replica lag/invalidation loss được phát hiện thế nào?
- DR restore giữ revoked state ra sao?
- On-call phân biệt inactive với dependency error như thế nào?

### 18.5. Thiết kế Client và operations

- Client có parse/decode access token không?
- Token được lưu ở đâu, ai có thể đọc?
- Token có xuất hiện trong URL/logs/traces/analytics không?
- Client refresh có concurrency/idempotency handling không?
- Có inventory, owner, migration state, runbook và rollback plan không?
- Synthetic tests chứng minh wrong audience/revoke/AS outage behavior chưa?

## 19. Bài tập tổng hợp và câu hỏi tự kiểm tra

### 19.1. Câu hỏi khái niệm

1. Opaque access token là gì và Client cần xử lý nó ra sao?
2. Opaque khác JWT về validation, revocation và data exposure thế nào?
3. Bốn vai trò Resource Owner, Client, AS và RS khác nhau ra sao?
4. Issuer, subject, client ID, audience, scope, tenant, expiry và active khác nhau thế nào?
5. Vì sao active true không đồng nghĩa request được phép?
6. Introspection endpoint khác audience của access token thế nào?
7. RFC 7662 cung cấp thông tin gì và field nào phụ thuộc AS profile?
8. RFC 8707 resource indicator giúp điều gì?
9. Vì sao Client yêu cầu resource không có nghĩa AS phải cấp?
10. Vì sao refresh token và ID token không thể dùng thay access token?

### 19.2. Câu hỏi security và lifecycle

11. Vì sao audience và scope phải được kiểm độc lập?
12. Khi nào multi-audience có thể chấp nhận?
13. Vì sao không forward token của Orders sang Payments?
14. Token exchange giải quyết vấn đề gì?
15. Refresh token rotation có thể tạo race condition nào?
16. Revoke commit khác last RS rejection thế nào?
17. Vì sao opaque token vẫn có replay risk?
18. DPoP/mTLS giúp giảm replay ra sao và không thay control nào?
19. Vì sao không truyền token qua query string?
20. Vì sao AS introspection caller cần credential riêng?

### 19.3. Câu hỏi vận hành

21. Cache key cần gắn những context nào?
22. Vì sao không cache theo subject/client ID?
23. Hard TTL phải bị giới hạn bởi các deadline nào?
24. Phân biệt active false, caller 401, timeout, 429 và 5xx.
25. AS outage/cache miss cần behavior nào?
26. Làm sao tránh retry storm/cold-cache stampede?
27. Metrics nào cho biết introspection dependency đang suy giảm?
28. Vì sao zero audience mismatch chưa chứng minh validator hoạt động?
29. Khi token lộ, các bước containment/revoke/purge nào cần thực hiện?
30. Vì sao rollback issuance khác rollback validation?

### 19.4. Bài thực hành A — vẽ bản đồ hệ thống

Một hệ thống có browser BFF, mobile Client, Orders API, Payments API, AS và hai regions. Vẽ token issuance, introspection, audience, scope, refresh, revoke, cache và downstream calls. Chỉ rõ trust boundaries, secrets và nơi token có thể bị lưu.

### 19.5. Bài thực hành B — phân loại request outcomes

Cho token introspection response active true, audience payments-api, scope payments:read. Phân loại kết quả khi:
- Gọi Payments GET.
- Gọi Payments refund.
- Gọi Orders GET.
- Gọi Payments GET nhưng tenant mismatch.
- Gọi Payments GET khi AS cache entry đã quá freshness deadline.

Giải thích riêng authentication, audience, scope, tenant và dependency behavior.

### 19.6. Bài thực hành C — capacity và cache

RS nhận 8.000 requests/s, 25% requests dùng opaque token, cache hit ratio 92%. Tính introspection misses/s theo mô hình đơn giản. Sau đó đánh giá cold start, token churn, concurrent misses, retries và multi-region load.

### 19.7. Bài thực hành D — sự cố revocation

Một token đã revoke ở AS nhưng một region vẫn accept trong cache. Xác định cache TTL, invalidation, replica lag, in-flight writes, config generation và cách đo last RS rejection. Viết runbook và regression tests.

### 19.8. Bài thực hành E — migration

Một Client cũ decode JWT để lấy role và tenant; AS có thể phát opaque token. Lập inventory, refactor Client, triển khai RS coexistence, test audience/scope parity, canary, rollback issuance và drain tokens. Nêu điều kiện trước khi gỡ JWT path.

## 20. Tóm tắt bản đồ khái niệm

~~~mermaid
flowchart TB
    FORMAT["Token format<br/>Opaque vs JWT"] --> ISSUE["AS issuance<br/>client + grant + resource + scope"]
    ISSUE --> STATE["Token state<br/>store + exp + revoke + rotation"]
    STATE --> PRESENT["Client presentation<br/>secure storage + Bearer transport"]
    PRESENT --> VALIDATE["RS validation<br/>introspection + issuer + audience"]
    VALIDATE --> PERMISSION["Authorization<br/>scope + tenant + object policy"]
    PERMISSION --> API["Business operation"]
    VALIDATE --> CACHE["Cache / resilience<br/>key + TTL + invalidation"]
    CACHE --> VALIDATE
    STATE --> OBS["Observability / operations"]
    VALIDATE --> OBS
    PERMISSION --> OBS
    OBS --> MIGRATE["Incident / migration / rollback"]
~~~

Một hệ thống opaque token an toàn dựa trên các nguyên tắc xuyên suốt:

1. AS quyết định và lưu trạng thái token; Client coi access token là opaque credential.
2. RS introspect qua authenticated channel và kiểm active cùng issuer/resource metadata.
3. Audience và scope là hai trục riêng; tenant/object policy tiếp tục được enforce.
4. Expiry, revoke, rotation và replay protection phải có semantics/SLO rõ.
5. Cache giảm load nhưng phải giữ resource context và hard freshness deadline.
6. AS dependency failure không được biến thành active false hoặc fail open.
7. Token, secrets và introspection metadata không được lộ trong URL/logs/traces.
8. Gateway/microservices không forward token sai audience; dùng token exchange hoặc workload identity.
9. Spring Security là framework enforcement point; business authorization vẫn thuộc domain layer.
10. Migration/rollback phải tính cả tokens đã phát hành, refresh sessions và validation paths còn hoạt động.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
- [Prometheus — Metric Types](https://prometheus.io/docs/concepts/metric_types/)
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/)
