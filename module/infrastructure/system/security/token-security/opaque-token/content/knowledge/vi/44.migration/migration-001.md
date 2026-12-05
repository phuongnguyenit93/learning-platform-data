# Chuyển từ JWT sang opaque access token: chiến lược migration OAuth 2.0 an toàn

**Chuyển từ JWT sang opaque access token** là thay đổi cách Resource Server (RS) xác minh access token: từ việc thường kiểm chữ ký và claims cục bộ sang việc hỏi **Authorization Server (AS) qua token introspection theo RFC 7662**, hoặc sử dụng metadata introspection đã được xác minh và cache trong giới hạn chính sách. Đây là thay đổi kiến trúc xác thực, vận hành, hiệu năng và hợp đồng giữa AS, RS, client, gateway và các hệ thống quan sát.

Mục tiêu của migration không phải thay chuỗi token có dấu chấm bằng chuỗi ngẫu nhiên. Mục tiêu là chọn một mô hình token phù hợp hơn với yêu cầu **thu hồi, bảo mật metadata, quản trị scope/audience, tập trung trạng thái và khả năng vận hành**, đồng thời giữ các API, client và workload hoạt động trong suốt quá trình chuyển đổi.

Bài này thuộc chương **Migration**, đề mục **Chuyển từ JWT sang opaque**, của module **`SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Module giúp hiểu cơ chế opaque access token trong OAuth 2.0, phân biệt với JWT, cách RS xác minh hiệu lực qua introspection, và cách quản lý scope, audience, thời hạn, thu hồi, caching, khả năng chịu lỗi để thiết kế hệ thống xác thực an toàn.

> **Nguyên tắc migration:** Mỗi access token được chấp nhận phải được xác minh bằng **một trust path được cấu hình rõ ràng**. Token unknown, introspection timeout hoặc lỗi AS không được tự chuyển sang authenticated principal. Không đoán loại token bằng cách parse chuỗi hoặc dựa vào header do caller tự khai; không fallback sang JWT decoder khi introspection lỗi; không bỏ qua issuer, audience, expiry, scope, tenant hay sender proof để migration “êm”.

**Phạm vi:** OAuth 2.0 access tokens, AS/RS, Spring Security Servlet Resource Server và rollout có giai đoạn. Các ví dụ cấu hình/Java là minh họa, cần điều chỉnh theo phiên bản Spring Security/Boot và hợp đồng AS thật. OIDC ID token, refresh token, session cookie và API key là những loại credential khác; không tự động đổi chúng cùng lúc chỉ vì access token đang migration.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa JWT access token và opaque access token trong cách RS xác minh.
2. Quyết định khi nào migration đem lại lợi ích, khi nào chi phí introspection lớn hơn lợi ích.
3. Lập inventory cho issuer, clients, APIs, gateways, token consumers, claims và integrations.
4. Thiết kế AS phát hành opaque token, xác thực RS caller và cung cấp RFC 7662 introspection.
5. Cho phép JWT cũ và opaque token mới cùng tồn tại trong giai đoạn chuyển tiếp mà không tạo đường bypass.
6. Cấu hình Spring Security cho opaque token và giữ đúng audience/scope/tenant authorization.
7. Lập kế hoạch cho token lifetime, refresh, revocation, cache TTL và propagation.
8. Triển khai canary, phased rollout, rollback và xử lý token đã phát hành trước cutover.
9. Theo dõi latency, AS QPS, cache hit, lỗi introspection, token acceptance và security freshness.
10. Kiểm thử positive/negative cases, outage, wrong audience, revoked token, cross-tenant access và side effects.
11. Phân biệt access token, refresh token, ID token và token exchange khi thay đổi định dạng.
12. Đưa ra tiêu chí hoàn thành migration và gỡ bỏ legacy JWT path có bằng chứng.

## 2. JWT access token và opaque access token khác nhau ở đâu?

**JWT** (thường là JWS-signed access token) mang một tập claims trong cấu trúc token. RS có thể xác minh chữ ký bằng trusted key/JWKS, rồi kiểm các claims như issuer, audience, expiration và scope theo profile.

**Opaque access token** là credential mà RS không dựa vào việc tự parse claims từ token string để xác minh. RS gửi token tới AS introspection endpoint hoặc dùng kết quả đã được xác minh/cache trong policy cho phép. AS trả metadata như `active`, `scope`, `client_id`, `sub`, `aud`, `exp` theo hợp đồng và quyền caller.

| Khía cạnh | JWT access token | Opaque access token |
|---|---|---|
| Hình thức | Thường có header.payload.signature | Chuỗi reference/identifier không cần cấu trúc claims công khai |
| Xác minh RS | Chữ ký + issuer/audience/expiry/claims | Introspection hoặc verified cache |
| AS dependency khi request | Thường không cần gọi AS cho mỗi token validation | Có khi cache miss/revalidation |
| Thu hồi sớm | Cần denylist/introspection/state check hoặc token lifetime ngắn | AS có thể trả inactive; hiệu lực phụ thuộc cache/propagation |
| Metadata privacy | Claims trong JWT có thể đọc được nếu không mã hóa; chữ ký không che nội dung | Token string không tự bộc lộ claims; metadata vẫn có thể lộ qua introspection/logs |
| Latency | Thường local crypto/claims validation | Cache lookup hoặc network + AS processing |
| AS outage | Có thể verify cục bộ bằng key đã cache, tùy key/trust state | Cache miss/expired thường không xác minh được |
| Revocation freshness | Tùy cơ chế state/invalidation | Tập trung hơn nhưng cache TTL tạo cửa sổ stale |
| Vận hành | Key rotation/JWKS, claims validation, clock skew | AS capacity, credentials, introspection, timeouts, caching |
| Token leakage | Bearer JWT vẫn là credential có thể replay | Opaque Bearer token cũng là credential có thể replay |

**Không có loại nào tự động an toàn hơn trong mọi tình huống.** JWT có thể bị lạm dụng nếu audience/issuer/scope không được kiểm; opaque token có thể gây AS dependency outage hoặc stale cache nếu thiết kế kém. Opaque không đồng nghĩa encrypted, không thể replay hoặc tự thu hồi tức thời.

## 3. Vì sao tổ chức cân nhắc chuyển sang opaque?

Các lý do có thể hợp lý:

- **Revocation tập trung:** AS có thể đánh dấu token inactive và RS nhận biết ở lần introspection tiếp theo sau khi cache hết hạn/invalidate.
- **Metadata minimization:** Không cần đặt mọi claim nội bộ vào bearer token có thể được nhiều thành phần đọc.
- **Thay đổi quyền tập trung:** AS có thể cập nhật scope/entitlement metadata mà không phụ thuộc claims đã ký từ thời điểm phát hành, theo semantics hệ thống.
- **Giảm logic JWT tại nhiều RS:** RS dùng chung introspection contract và resource policy.
- **Kiểm soát token theo resource/client:** AS trả metadata phù hợp cho RS caller được xác thực.
- **Hỗ trợ trạng thái token động:** Inactive, expiry, revoke, client/subject context có thể được đánh giá tập trung.

### Những chi phí mới

- Mỗi cache miss có thể tạo outbound AS call.
- AS trở thành dependency quan trọng của authentication path tại RS.
- Phải quản lý RS introspection credentials, TLS, timeouts, rate limits và availability.
- Cache TTL tạo trade-off giữa latency/AS load và revocation freshness.
- Multi-RS/multi-tenant cache key và audience binding phức tạp.
- Debugging phải phân biệt token inactive với AS caller 401, timeout, 5xx, malformed response.
- Capacity planning phải tính tổng introspection traffic từ mọi RS.

**Migration chỉ có ý nghĩa khi lợi ích giải quyết một yêu cầu đã xác định và tổ chức đủ khả năng vận hành AS introspection ở mức độ tin cậy cần thiết.**

## 4. Khi nào không nên migration ngay?

Cân nhắc giữ JWT hoặc chọn mô hình lai nếu:

- RS cần hoạt động offline trong thời gian dài và AS connectivity không đáng tin.
- Latency budget quá thấp, AS không thể đáp ứng QPS/p99 cần thiết và cache không đáp ứng revoke policy.
- Không có cơ chế AS HA, introspection caller authentication hoặc observability.
- Các consumer bên ngoài chỉ hỗ trợ JWT claims và không thể thay đổi trong thời gian phù hợp.
- API cần một trust model độc lập với AS runtime, ví dụ workload ở mạng bị phân vùng.
- Không thể định nghĩa audience/scope/issuer contract thống nhất.
- Chưa có inventory về services decode JWT trực tiếp.
- Business requirement về revocation không rõ; opaque token không tự giải quyết được khi RS cache positive state quá lâu.

Một phương án có thể là **JWT với access-token lifetime ngắn, audience restriction, key rotation và revocation strategy**; một phương án khác là **opaque cho APIs cần revocation tập trung, JWT cho workload offline**. Hãy ghi rõ từng profile và không chấp nhận credential cross-profile ngoài hợp đồng.

## 5. Phân biệt access token, refresh token và OIDC ID token

Migration thường thất bại khi nhóm thay mọi token trong hệ thống bằng một định dạng.

| Credential | Mục đích | Thay đổi khi access token migration? |
|---|---|---|
| OAuth 2.0 access token | Gọi Resource Server | **Đối tượng chính** của bài này |
| OAuth 2.0 refresh token | Xin access token mới từ AS | Có thể đã opaque; giữ lifecycle/rotation/reuse detection theo policy riêng |
| OpenID Connect ID token | Assertion về authentication cho client/RP | **Không tự động đổi** thành opaque; OIDC ID token thường là JWT theo OIDC contract |
| Authorization code | Trao đổi tại token endpoint | Không phải access token; dùng một lần, short-lived |
| Session cookie | Session giữa browser và BFF | Không tự thay đổi vì access token đổi định dạng |
| API key | Credential của API/client theo contract riêng | Migration riêng, không gọi nó là OAuth access token |
| Token exchange result | Access token mới cho downstream audience | Phải có audience/scope/delegation đúng; có thể là opaque theo AS policy |

**Không đưa opaque access token vào nơi đang đòi OIDC ID token**, hoặc ngược lại. Client application có thể cần ID token để xác định đăng nhập người dùng trong RP; API resource server cần access token để authorize request. Đây là hai trust contracts khác nhau.

### Refresh token

Nếu AS đã phát hành refresh token opaque, access token JWT→opaque **không nhất thiết yêu cầu thay đổi refresh token**. Tuy nhiên cần kiểm:

- Refresh response `token_type`, access token lifetime, scope và audience.
- Refresh token rotation, reuse detection, revocation family.
- Client lưu token an toàn và xử lý refresh concurrency.
- Không đưa refresh token vào API `Authorization` header.
- Không log token response body.
- Token refresh phải trả đúng audience/resource theo AS policy.
- Logout/revoke access token và refresh token có semantics riêng.

## 6. Inventory trước migration: tìm mọi nơi đang tiêu thụ JWT

Đây là bước quan trọng nhất. Không thể chuyển an toàn nếu không biết ai đang parse, verify, cache, log hoặc forward JWT.

### Inventory cần lập

| Thành phần | Câu hỏi phải trả lời |
|---|---|
| Authorization Server | Ai phát JWT hiện tại? Có thể phát opaque không? Có introspection RFC 7662 không? |
| OAuth clients | Client nào xin access token? Grant types? Có hard-code JWT parser? |
| Resource Servers | Service nào verify JWKS/local claims? Framework/library/version? |
| API gateway/ingress | Có JWT plugin/policy kiểm claims trước RS không? |
| BFF/mobile/web | Có đọc access token claims để hiển thị UI/tenant/role không? |
| Downstream services | Có forward raw access token? Có verify độc lập? |
| Batch/worker jobs | Có lưu JWT lâu dài trong queue/job payload? |
| Service mesh/sidecar | Có authorization policy decode JWT? |
| Audit/security tools | Có parse JWT để lấy subject/audience? Có log full token? |
| Cache/session | Có key theo subject, audience, expiration từ JWT payload? |
| Test fixtures | Có tests chỉ tạo signed JWT? Có contract mocks giả định JWT claims? |
| External partners | Có phụ thuộc định dạng JWT theo API contract? |

### Tìm kiếm có phương pháp

Dùng code search, config review, dependency inventory và runtime telemetry trong phạm vi được phép để tìm:

- JwtDecoder, JwtAuthenticationConverter, JWKS URI, JWK cache.
- Authorization header parsing, split theo dấu chấm, Base64URL decoding.
- claims, subject, audience, issuer, scope, expiration được đọc từ access token.
- Gateway policy kiểu jwt-auth, validate-jwt, JWT authorizer.
- Log patterns có prefix JWT thường gặp hoặc token payload.
- Custom Authentication/principal converter.
- Client-side access token parsing.
- Token cache key/claim-dependent routing.

**Không dùng regex tìm chuỗi JWT làm inventory duy nhất**: một consumer có thể dùng library và không chứa chữ jwt trong source. Cần xác minh cả runtime configuration và external integrations.

## 7. Lập bảng contract hiện tại và target

Trước khi sửa code, ghi một **migration contract** cho từng API/resource profile:

| Thuộc tính | JWT hiện tại | Opaque target | Compatibility decision |
|---|---|---|---|
| Issuer | Trusted AS issuer | Cùng hoặc issuer mới đã allowlist | Có giữ issuer không? |
| Audience | orders-api | orders-api | Giữ cùng resource identity nếu phù hợp |
| Subject | subject claim | Introspection subject | Mapping ổn định, không đổi identity semantics |
| Client | authorized party/client ID theo profile | Introspection client ID | Xác định field canonical |
| Scope | scope claim hoặc scp | Introspection scope | Chuẩn hóa mapping và case |
| Tenant | tenant_id claim/custom | Introspection attribute hoặc domain lookup | Trusted source, required/optional |
| Expiration | exp | exp metadata | Cùng time unit/clock policy |
| Roles/permissions | Custom claims | Scope/entitlement/permission lookup | Không tự map role thành scope |
| Sender binding | cnf/mTLS/DPoP | Introspection metadata + request proof | Verify request proof hiện tại |
| Revocation | Existing strategy | AS inactive/cache invalidation | Đặt freshness SLO |
| Cache | JWT/JWK cache | Introspection positive cache | TTL/exp/revoke policy |
| Error semantics | Invalid signature/claims | Inactive vs unknown AS failure | Public error mapping |
| Client auth | JWKS public key validation | RS authenticates to introspection endpoint | mTLS/private_key_jwt/Basic theo policy |

**Không giả định claims JWT và introspection response giống nhau.** RFC 7662 cho phép metadata phụ thuộc AS policy; audience, issuer, expiration, tenant metadata có thể không hiện diện nếu AS không phát/hỗ trợ. Nếu RS cần field để authorize, hợp đồng phải yêu cầu và validator phải kiểm; thiếu field required phải fail closed.

## 8. Target architecture: AS phát opaque, RS introspect

```mermaid
flowchart TD
    CLIENT["OAuth client / BFF"] --> TOKEN["AS token endpoint"]
    TOKEN --> OPAQUE["Opaque access token"]
    CLIENT --> API["Resource Server"]
    API --> FILTER["BearerTokenAuthenticationFilter"]
    FILTER --> CACHE{"Verified introspection cache"}
    CACHE -- "fresh hit" --> POLICY["Validate resource policy"]
    CACHE -- "miss/expired" --> INTROSPECT["Authenticated introspection request"]
    INTROSPECT --> AS["Trusted Authorization Server"]
    AS --> RESPONSE["active + scope + aud + exp + subject metadata"]
    RESPONSE --> VALIDATE["Strict issuer/audience/expiry/tenant checks"]
    VALIDATE --> AUTH["Authentication + SCOPE authorities"]
    AUTH --> ACL["Method security / object ACL"]
    ACL --> DATA["Business resource"]
    AS --> REVOKE["Revoke / expiry / token state"]
    REVOKE --> CACHE
```

### Trách nhiệm

**AS:**

- Phát token đủ entropy, không mang claims cần giữ kín trong token string.
- Lưu/tra token state an toàn; bảo vệ token at rest theo implementation.
- Authenticate RS introspection caller.
- Chỉ trả metadata cần thiết theo resource-server contract.
- Trả `active:false` khi token không active/không available cho caller context.
- Có capacity, rate limiting, availability và revoke semantics phù hợp.

**RS:**

- Chỉ gọi trusted AS endpoint đã cấu hình.
- Authenticate RS caller (ví dụ mTLS, private_key_jwt, hoặc client auth theo deployment).
- Kiểm response type/schema và resource binding.
- Map scope thành `SCOPE_...` theo converter đã thống nhất.
- Cache verified metadata theo context/TTL policy.
- Fail closed khi state unknown.
- Thực hiện authorization ở API/method/domain/object layer.

**Client:**

- Xem access token là opaque credential; không decode claims để quyết định quyền.
- Gửi Bearer token đến đúng resource server.
- Không log, persist hoặc expose token không cần thiết.
- Xử lý refresh, logout và error semantics theo OAuth contract.

## 9. RFC 7662 introspection: hợp đồng RS–AS phải rõ

RS gửi token tới endpoint đã được cấu hình:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <test-resource-server-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<synthetic-opaque-token>
```

Response active minh họa:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-842",
  "client_id": "web-bff",
  "scope": "orders:read orders:write",
  "aud": ["orders-api"],
  "tenant_id": "tenant-a",
  "exp": 1956528000
}
```

Response inactive tối giản:

```json
{
  "active": false
}
```

**Các giá trị chỉ là synthetic examples.** RFC 7662 định nghĩa active là required response member; các metadata khác tùy AS và token/profile. active=true không tự chứng minh token hợp lệ cho mọi RS. RS phải kiểm audience/resource, issuer, expiration, scope, tenant, client/subject và sender constraint theo contract.

### AS HTTP 401 khác active:false

- HTTP 200 với active=false: AS đã trả kết luận token không active/không available trong caller context.
- HTTP 401 do RS introspection credential sai: AS từ chối **RS caller**, không chứng minh user token expired/revoked.
- HTTP 429/5xx, DNS/TLS/connect/read timeout: trạng thái token **unknown**.
- JSON sai schema hoặc active không phải boolean: protocol error; không tạo principal.

## 10. Xác thực RS caller tới introspection endpoint

Opaque migration biến AS thành một dependency runtime của RS. Introspection endpoint **không phải public unauthenticated token lookup**.

Các lựa chọn xác thực client phụ thuộc AS deployment:

- Mutual TLS client authentication (và có thể certificate-bound token profile).
- private_key_jwt client authentication.
- Client secret Basic hoặc POST theo AS registration khi được phép; secret phải được quản lý/rotate an toàn.
- Workload identity/service credentials theo platform contract.

### Yêu cầu

1. Mỗi RS có identity riêng hoặc security boundary phù hợp.
2. AS chỉ cho introspect tokens trong phạm vi caller được phép.
3. Endpoint HTTPS, certificate/trust chain được quản lý.
4. Không lấy introspection URI từ access token, issuer chưa tin cậy, query hoặc header caller.
5. Credential rotation có overlap/rollout plan và kiểm tra lỗi HTTP 401.
6. Rate limit/quota theo RS profile; chống một RS làm cạn AS.
7. Audit ai introspect, với mục đích và resource scope phù hợp; không log raw token.
8. Secret/certificate/private key không nằm trong source, container image hoặc logs.

**Không chuyển token unknown tới nhiều AS endpoints để “thử xem ai nhận”.** Điều đó có thể làm lộ Bearer credential và biến RS thành confused deputy/SSRF vector.

## 11. Chiến lược coexistence: JWT cũ và opaque mới cùng tồn tại an toàn

Migration hiếm khi đổi toàn bộ clients, AS và RS trong một thời điểm. Thường cần một **compatibility window** trong đó:

- AS vẫn xác minh/duy trì JWT đã phát hành trước cutover cho tới expiry/revocation policy.
- AS bắt đầu phát opaque access token cho client hoặc resource profile được chọn.
- RS hỗ trợ đúng các trust paths đã cấu hình.
- Gateway, BFF, downstream services và test fixtures được nâng cấp theo lịch.
- Metrics tách traffic JWT legacy và opaque mới để biết tiến độ.

### Bốn chiến lược coexistence

| Chiến lược | Mô tả | Khi phù hợp | Rủi ro/điều kiện |
|---|---|---|---|
| **API version split** | /api/v1 dùng JWT legacy, /api/v2 dùng opaque | Có thể thay đổi route/client contract | Route phải là trusted config; không để caller chọn verifier tùy ý |
| **Separate RS/resource profile** | Legacy RS và new RS có trust policy riêng | Có thể deploy song song/blue-green | Duplicate infrastructure, downstream routing và migration data |
| **Trusted AS introspection for both** | RS gọi một AS introspection endpoint đã được cấu hình; AS có thể introspect cả JWT legacy và opaque mới | AS hỗ trợ và muốn một validation boundary | Phải hiểu semantics AS và capacity; không phải mọi AS đều hỗ trợ |
| **Explicit token/issuer profile routing** | Server-side policy chọn authentication manager theo resource/client profile đã tin cậy | Nhiều issuer/grant/resource profiles | Không route dựa trên header/query/claims chưa xác minh |

### Tránh format sniffing

Không viết logic:

```java
// Anti-pattern: token shape is not a trust decision.
if (token.split("\\.").length == 3) {
    return jwtDecoder.decode(token);
}
return opaqueIntrospector.introspect(token);
```

Đoạn này có nhiều vấn đề: định dạng hình thức do caller gửi, JWT shape không chứng minh signature/issuer/audience hợp lệ, opaque token có thể có ký tự/dạng bất kỳ, và logic routing dễ bị mở rộng ngoài trust profile.

**Nếu cần coexistence, hãy chọn trust path bằng cấu hình phía server**: API version/resource profile, client registration/grant policy được AS quản lý, hoặc introspection endpoint duy nhất có contract rõ. Mọi JWT legacy vẫn phải verify signature + issuer + audience + expiry + claims; mọi opaque token phải introspect và validate response. Không được dùng “thử JWT trước, nếu lỗi thì introspect” hoặc “introspection timeout thì decode JWT” như fallback.

## 12. Thiết kế rollout theo API/resource profile, không theo chuỗi token

Một rollout đơn giản và an toàn có thể chia các resource profile:

```mermaid
flowchart TD
    REQ["Incoming protected request"] --> ROUTE["Trusted API/resource profile"]
    ROUTE --> OLD["Legacy profile: JWT validator"]
    ROUTE --> NEW["New profile: opaque introspector"]
    OLD --> J["Signature + issuer + aud + exp + scope checks"]
    NEW --> I["AS introspection + issuer/aud/exp/scope checks"]
    J --> ACL["Same domain authorization + tenant ACL"]
    I --> ACL
    ACL --> DATA["Business resource"]
```

**Route/resource profile là cấu hình server-side**, không phải client tự gửi header X-Token-Type để ép verifier. Ví dụ:

- /api/v1/** là API legacy, chỉ nhận JWT theo issuer/audience profile cụ thể.
- /api/v2/** là API mới, chỉ nhận opaque token từ AS profile đã đăng ký.
- Một gateway internal route map tới đúng RS/chain.
- Khi client chuyển phiên bản API, nó xin access token audience đúng target resource.

Nếu buộc phải cùng một endpoint nhận cả hai dạng token, hãy dùng một **explicit server-side authentication manager strategy** có profile/issuer binding rõ và tests exhaustive; không viết parser heuristic. Một lựa chọn là AS introspection hỗ trợ cả hai token families, RS chỉ dùng một introspection trust path; lựa chọn khác cần thiết kế riêng với security review.

### Không thay đổi business authorization

Dù JWT hay opaque, cùng một API resource phải giữ:

- Same required scope/authority semantics.
- Same tenant binding, owner/ACL and domain rules.
- Same method-security policy.
- Same error confidentiality and audit semantics.
- Same idempotency and side-effect behavior for writes.

Nếu opaque response thiếu claim mà legacy JWT có, **không tự động cấp default role**. Phải quyết định rõ claim đó chuyển thành scope, domain lookup, AS metadata hoặc bị loại bỏ sau security review.

## 13. Spring Security: cấu hình opaque Resource Server

Trong Spring Security Servlet, có thể cấu hình opaque token với introspection URI và RS client credentials:

```java
@Configuration
@EnableWebSecurity
class SecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(resourceServer -> resourceServer
                .opaqueToken(opaque -> opaque
                    .introspectionUri(
                        "https://auth.example.test/oauth2/introspect"
                    )
                    .introspectionClientCredentials(
                        settings.clientId(),
                        settings.clientSecret()
                    )
                )
            );

        return http.build();
    }
}
```

**Lưu ý:** API DSL và overload có thể thay đổi theo Spring Security version. Nếu cấu hình qua Spring Boot properties, các thuộc tính opaque token thường đặt dưới resource-server opaquetoken namespace. Secret phải được resolve từ secret manager/environment binding, **không lưu literal vào repository**. Đoạn trên minh họa cấu trúc, không phải một config paste-and-run cho mọi version.

### Scope mapping

Spring Security Resource Server thường map OAuth scopes thành authorities có prefix SCOPE_, ví dụ:

```text
scope: "orders:read orders:write"
  -> SCOPE_orders:read
  -> SCOPE_orders:write
```

Kiểm đúng mapping và behavior khi AS response không có scope. **Không tự map toàn bộ roles từ JWT sang mọi scope**; role và scope có semantics khác nhau. Nếu cần custom converter, viết test cho empty, duplicate, unknown, case mismatch và separator format.

### Cấu hình JWT legacy trong compatibility window

Một filter chain riêng có thể giữ JWT validator cho API legacy, với trusted issuer/JWK và audience validator rõ ràng. Chỉ route/profile đã cấu hình mới vào chain này. Ví dụ cấu trúc minh họa:

```java
@Bean
@Order(1)
SecurityFilterChain legacyJwtApi(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/v1/**")
        .authorizeHttpRequests(a -> a.anyRequest().authenticated())
        .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()));
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain opaqueApi(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/v2/**")
        .authorizeHttpRequests(a -> a.anyRequest().authenticated())
        .oauth2ResourceServer(o -> o.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
```

**Đây là skeleton**: cần cấu hình decoder/introspector, issuer/audience validator, method security, CSRF/CORS/session policy và fallback chain cho app thật. Kiểm @Order, securityMatcher và route coverage; một request không match chain dự kiến có thể rơi vào chain khác. Thêm test đảm bảo /api/v1 không nhận opaque và /api/v2 không nhận JWT legacy, trừ khi contract explicitly cho phép.

## 14. Spring Boot properties cho opaque token

Một dạng cấu hình property phổ biến:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: <injected-from-secret-manager>
          client-secret: <injected-from-secret-manager>
```

Đây là **property minh họa**; xác minh tên property, prefix, secret binding và behavior của Spring Boot version trong dự án. Không commit secret thật vào YAML. Nếu dùng custom HTTP client để cấu hình connect/read/pool timeout, TLS, mTLS hoặc observation, hãy đảm bảo custom introspector thực sự được gắn vào SecurityFilterChain.

### Cấu hình cần có ngoài property

- Trusted AS URL/issuer/resource profile.
- RS client authentication và credential rotation.
- Strict introspection response validation.
- Required audience/resource identifier.
- Clock and expiration policy.
- Scope converter và method authorization.
- Positive cache TTL/max size/key context.
- Timeouts, retry budget, circuit breaker/bulkhead.
- Metrics/log redaction.
- Fail-closed error mapping.

## 15. Chuyển từ JWT claims sang introspection metadata

JWT có thể có claims custom được các service đọc trực tiếp. Khi chuyển opaque, không đảm bảo AS introspection trả mọi claim ấy.

### Mapping example

| JWT claim hiện tại | Target opaque introspection/domain | Quyết định |
|---|---|---|
| iss | iss hoặc trusted AS profile | Kiểm đúng issuer |
| sub | sub | Giữ subject identity ổn định |
| aud | aud hoặc resource binding từ AS profile | Required nếu RS dùng audience validation |
| exp | exp | Không chấp nhận quá hạn; cache không vượt exp |
| scope | scope | Map thành SCOPE_... |
| client_id / azp | client_id | Phân biệt client với user |
| tenant_id | Introspection attribute hoặc authoritative domain lookup | Không lấy từ caller header |
| roles | Domain entitlement/permission service hoặc explicit scope policy | Không map role rộng thành scope tự động |
| groups | Domain lookup/AS metadata nếu cần | Đánh giá privacy/cardinality |
| email | Thường không cần ở API authorization | Minimize PII |
| cnf | Sender binding metadata | Verify mTLS/DPoP proof mỗi request |
| jti | Token reference/internal identifier nếu contract cần | Không log raw value làm label |

### Cách chuyển đúng

1. Xác định mỗi claim được dùng ở đâu và vì sao.
2. Phân loại claim phục vụ **identity**, **authorization**, **routing**, **display** hay **audit**.
3. Claim identity như subject phải có mapping ổn định.
4. Claim authorization chuyển thành scope/entitlement hoặc domain policy có test.
5. Claim routing không được dùng trước khi xác minh trust context.
6. Claim display/UI có thể chuyển sang UserInfo/profile API nếu cần; không bắt API authorization phụ thuộc email.
7. PII chỉ trả cho RS thực sự cần, theo least privilege.
8. Kiểm missing/unknown claim fail behavior; không default allow.

**Không cố tái tạo nguyên JWT payload trong introspection response** nếu các claims không cần cho authorization. Opaque token migration là cơ hội giảm dữ liệu phát tán.

## 16. Audience/resource binding phải được giữ qua migration

Một JWT legacy có audience orders-api không có nghĩa opaque target chỉ cần active=true. AS introspection phải cung cấp resource context hoặc một contract đáng tin tương đương để RS xác định token được cấp cho mình.

### Test matrix

| Token | RS nhận | Expected |
|---|---|---|
| aud=orders-api | Orders | Có thể allow nếu active/scope/ACL đúng |
| aud=billing-api | Orders | Deny |
| aud=orders-api | Billing | Deny |
| Multi-audience được AS policy cho phép | Một RS trong audience | Chỉ allow theo scope/resource policy |
| Missing audience nhưng RS contract requires | Orders | Fail closed |
| Unknown issuer | Orders | Deny, không thử introspect AS tùy ý |
| Correct audience, wrong tenant | Orders tenant A | Deny theo tenant binding/ACL |

Nếu AS dùng resource indicators (RFC 8707), client có thể yêu cầu token cho resource cụ thể; RS vẫn phải kiểm resource binding theo profile. **Audience không thay thế scope**, và scope không thay thế object ACL.

## 17. Scope migration: không nâng quyền khi chuyển converter

Một lỗi thường gặp là JWT converter cũ đọc roles=[ADMIN] và cấp ROLE_ADMIN, trong khi opaque response chỉ có scope=orders:read. Nếu nhóm muốn giữ quyền admin, cần xác định rõ semantics thay vì map ngầm.

### Quy tắc

- Scope biểu diễn quyền được cấp cho client/resource/action theo AS contract.
- Role thường là grouping/organizational assignment; không mặc nhiên tương đương scope.
- SCOPE_orders:read không bao gồm SCOPE_orders:write trừ policy explicit.
- ROLE_ADMIN không tự vượt tenant boundary.
- M2M client scope không đồng nghĩa delegated user permission.
- Missing scope phải deny action cần scope.
- Unknown scope không được cấp quyền chỉ vì parser không hiểu.
- Normalization (case, whitespace, separator) cần contract và tests.
- API method security phải giữ nguyên hoặc được review khi migration.

### Bảng compatibility

| JWT legacy authority | Opaque target authority | Có thể giữ nguyên? |
|---|---|---|
| SCOPE_orders:read | SCOPE_orders:read | Có nếu semantics giống |
| SCOPE_orders:write | SCOPE_orders:write | Có nếu AS cấp đúng resource |
| ROLE_ADMIN | ROLE_ADMIN từ domain identity | Chỉ khi policy explicit |
| Custom permissions claim | Explicit permission lookup/scope | Cần mapping + tests |
| Tenant admin claim | Tenant-scoped entitlement | Không được globalize |


## 18. Xử lý token JWT đã phát hành trước cutover

Một cutover không làm các JWT đang tồn tại tự biến mất. Cần xác định **thời điểm ngừng phát hành**, **thời điểm ngừng chấp nhận** và **thời điểm xóa legacy validation path**; ba mốc này có thể khác nhau.

### Kế hoạch token overlap

1. AS bắt đầu phát opaque cho client/profile canary.
2. AS tiếp tục xác minh/duy trì JWT legacy đã phát hành trong compatibility window.
3. RS chấp nhận JWT legacy chỉ ở profile được cấu hình và kiểm đầy đủ signature, issuer, audience, expiry, algorithm/key policy.
4. Client refresh/authorize lại để nhận opaque access token theo AS policy.
5. Theo dõi lượng JWT legacy còn được dùng, theo bounded client/resource class; không ghi raw token.
6. Khi token JWT cuối cùng hết hạn/revoke và consumer đã chuyển, tắt legacy issuance.
7. Sau grace period đã phê duyệt, gỡ legacy acceptance path.
8. Xóa JWKS/key configuration cũ chỉ khi không còn consumer khác phụ thuộc và rotation/retention policy cho phép.

### Token lifetime và grace period

Nếu JWT legacy có lifetime tối đa 30 phút, việc ngừng phát hành lúc T0 **không đồng nghĩa** có thể tắt validation ở T0. Cần tính:

- Max access-token lifetime thực tế (không chỉ giá trị config).
- Clock skew/leeway được cho phép.
- Refresh-token lifetime và client refresh behavior.
- Batch/job/deferred requests có thể giữ token lâu.
- Mobile/BFF clients không cập nhật đồng thời.
- Revocation/blacklist semantics legacy.
- Gateway/mesh caches và rollout propagation.

**Không kéo dài JWT lifetime chỉ để giảm số lần refresh khi migration.** Nếu phải giữ legacy acceptance thêm, ghi rõ risk window và deadline loại bỏ.

## 19. Token đã phát hành opaque trong lúc rollback thì sao?

Rollback phức tạp hơn việc bật lại JWT decoder. Trong thời gian canary, client có thể đã nhận opaque tokens và lưu/refresh chúng. Nếu RS quay về JWT-only, các opaque tokens đang hợp lệ sẽ bị từ chối.

### Rollback options cần thiết kế trước

- Giữ AS phát hành opaque và RS introspection path trong khi rollback business deployment, nếu lỗi nằm ở service code chứ không ở trust architecture.
- Roll back RS release nhưng **vẫn duy trì compatible authn configuration** nếu bản trước hỗ trợ; kiểm trước.
- AS có thể tạm dừng cấp opaque cho client canary, nhưng token opaque đã phát hành vẫn cần được xử lý đến expiry/revoke theo policy.
- Có thể dùng AS introspection endpoint để validate cả legacy JWT và opaque nếu AS hỗ trợ, qua một RS version tương thích.
- Chỉ chuyển client sang JWT issuance nếu AS vẫn hỗ trợ JWT profile và client có thể refresh/reauth an toàn; **không thể biến opaque token đã cấp thành JWT bằng cách đổi config**.
- Nếu cần thu hồi opaque tokens, dùng AS revocation/state policy; không cho RS tự suy token invalid do không parse được.
- Nếu không còn đường tương thích, có thể cần user/client reauthentication và refresh token handling theo incident plan.

### Rollback decision tree

```mermaid
flowchart TD
    ISSUE["Opaque migration issue detected"] --> TYPE{"Issue category?"}
    TYPE -- "Business release bug" --> KEEP["Keep trusted opaque auth path; rollback business code"]
    TYPE -- "RS introspection adapter bug" --> COMPAT["Deploy last known compatible RS introspection version"]
    TYPE -- "AS issuance/config issue" --> PAUSE["Pause new opaque issuance; retain state for already-issued tokens"]
    TYPE -- "AS outage" --> RES["Use verified cache only within approved TTL; cache miss fails closed"]
    TYPE -- "Security compromise" --> REVOKE["Revoke affected token/client family; deny compromised credentials"]
    KEEP --> VERIFY["Re-test active/inactive/audience/expiry and side effects"]
    COMPAT --> VERIFY
    PAUSE --> VERIFY
    RES --> VERIFY
    REVOKE --> VERIFY
    VERIFY --> DONE["Resume only after explicit release gate"]
```

**Không dùng rollback để hạ security controls**: không fallback sang unauthenticated, không chấp nhận token opaque như API key, không tin subject/tenant từ header và không skip audience.

## 20. Client migration: ngừng decode access token ở client

Một client có thể đang decode JWT payload để:

- Hiển thị tên/email/user ID.
- Đọc tenant hoặc roles để bật/tắt nút UI.
- Tự tính thời điểm hết hạn.
- Chọn API endpoint theo audience.
- Lưu profile vào local storage.
- Quyết định user có quyền admin hay không.

Opaque access token không cung cấp claims tự đọc được; nhưng **client không nên là nơi quyết định authorization ngay cả khi token cũ là JWT**.

### Thay đổi client

- Xem access token như chuỗi credential không thể diễn giải.
- Dùng response từ login/UserInfo/profile API để hiển thị user identity, theo OIDC/application contract.
- Dùng server-side API response/feature policy cho UI; server vẫn enforce permission.
- Lưu token theo secure storage appropriate cho platform; không đưa token vào analytics/crash reports.
- Dùng expires_in/token response metadata cho client scheduling nếu AS cung cấp; không decode access token.
- Refresh theo token endpoint và rotation policy; xử lý refresh concurrency.
- Gửi token chỉ tới resource/audience được cấp.
- Xử lý 401/403/dependency error theo semantics; không refresh vô hạn khi thiếu scope.
- Không truyền access token qua URL/query string.
- Không dùng opaque token làm user ID/session ID.

### Mobile clients và offline behavior

Nếu mobile app cần offline profile/permissions, cung cấp dữ liệu offline riêng có expiry/version/signature semantics rõ; **không biến access token thành dữ liệu UI**. Khi offline, UI có thể hiển thị dữ liệu cache nhưng server-side authorization vẫn quyết định các thao tác online. Opaque token introspection không làm AS online availability trở thành tùy chọn cho RS cache misses.


## 21. Quy trình migration theo từng phase

Một rollout an toàn có các phase độc lập, mỗi phase có entry criteria, exit criteria, telemetry và rollback plan. **Không bật opaque cho toàn bộ clients trước khi RS và AS đã sẵn sàng.**

| Phase | Công việc | Exit criteria |
|---|---|---|
| 0. Discovery | Inventory consumers, JWT claims, API/gateway rules, issuers, grants, clients | Không còn unknown token consumers quan trọng; contract map được duyệt |
| 1. AS readiness | Opaque issuance, token storage/state, RFC 7662, RS client auth, revocation | AS contract/integration tests pass; capacity and HA envelope known |
| 2. RS readiness | Introspector, response validation, scope/aud mapping, cache, timeouts | RS tests pass; no fail-open; observability and runbook ready |
| 3. Compatibility | JWT legacy + opaque target paths cùng hoạt động theo trusted profile | Route/profile isolation và negative tests pass |
| 4. Client canary | Chọn client/resource group nhỏ để nhận opaque | Canary success, no security regression, AS load within envelope |
| 5. Progressive rollout | Mở rộng theo client/tenant/resource cohorts | Mỗi cohort đạt SLO và authorization correctness |
| 6. Stop legacy issuance | AS không phát JWT mới cho migrated profiles | Issuance metrics xác nhận không có legacy token mới |
| 7. Drain legacy acceptance | Chờ JWT legacy hết hạn/revoke, xử lý consumers còn sót | Không còn valid legacy traffic trong grace window |
| 8. Remove legacy | Gỡ decoder/JWKS/config/dependencies theo ownership | Tests xác nhận legacy path không còn; rollback window kết thúc |

### Phase 0 — Discovery

- Lập owner cho AS, mỗi RS, client/BFF, gateway và downstream consumer.
- Phân loại JWT access token theo issuer, audience, signing algorithm, client/grant và lifetime.
- Xác định nơi dùng custom claims, roles, tenant, subject và client ID.
- Xác định có partner hoặc service mesh verify JWT ngoài code app không.
- Ghi traffic baseline và token issuance/validation volumes.
- Xác định security requirements: revoke freshness, offline, p95/p99, AS availability.
- Chọn API/resource profiles phù hợp migration; ghi ngoại lệ JWT giữ lại.

### Phase 1 — AS readiness

- Cấu hình opaque token issuance theo server-side client/resource policy.
- Đảm bảo token entropy, uniqueness, lifecycle, expiration, revoke và secure storage.
- Bật authenticated introspection với per-RS client identity.
- Xác định response metadata contract: active, issuer, audience, scope, expiry, client, subject, tenant/sender binding khi cần.
- Kiểm active false, malformed token, caller auth failure, rate limit và outage.
- Capacity test AS và datastore với synthetic tokens.
- Thiết lập audit/metrics và secret/certificate rotation.
- Không phát token opaque cho cohort nếu AS chưa đáp ứng introspection/availability requirements.

### Phase 2 — RS readiness

- Thêm OpaqueTokenIntrospector hoặc adapter đã validate response.
- Cấu hình trusted endpoint, RS caller auth, finite connect/read/overall deadlines.
- Kiểm audience/issuer/expiry/tenant và scope mapping.
- Thiết kế cache TTL theo expiration và revoke SLO.
- Cấu hình circuit/bulkhead/retry theo fail-closed.
- Instrument remote attempts, logical verification, cache, errors và latency.
- Kiểm method security/object ACL và side effects.
- Test raw Bearer qua filter tới AS stub, không chỉ mock Authentication.
- Chuẩn bị dashboard/runbook/rollback.

## 22. Chọn cohort canary và feature flag đúng cách

Một canary tốt phải **nhỏ, đại diện và có thể cô lập**. Ví dụ chọn một internal BFF client, một API resource và một nhóm synthetic/test tenants trước; sau đó mở cho một nhóm client nội bộ có owner rõ.

### Tiêu chí cohort

- Có thể nhận diện bằng **server-side client registration/profile**.
- Có test coverage cho grant type và scopes của cohort.
- Có owner/rollback contact.
- Không chứa các external partners chưa nâng cấp.
- AS có capacity riêng hoặc quota rõ.
- Có thể dừng issuance opaque cho cohort mà không làm hỏng các cohort khác.
- Có dữ liệu/telemetry đủ phân biệt JWT legacy và opaque target.

### Feature flag

- Flag chỉ nằm trong trusted server/AS configuration hoặc deployment control plane.
- Không lấy flag từ request parameter/header không tin cậy.
- Flag quyết định **token issuance policy/profile**, không tự cấp quyền.
- Flag có owner, audit trail, effective time, rollback procedure.
- Không bật đồng loạt cho tất cả clients chỉ bằng một config không có canary.

### Có chuẩn OAuth cho tham số chọn định dạng token không?

OAuth 2.0 core không định nghĩa một tham số phổ quát bắt buộc để client yêu cầu “JWT” hay “opaque” access token. AS có thể có extension/vendor parameter, nhưng phải document và security-review. Thường nên chọn format qua **AS-side client/resource registration policy** để caller không tùy tiện ép một trust model khác.

## 23. Dual-run/shadow validation: hữu ích nhưng phải giới hạn

Có thể muốn so sánh JWT legacy decision và opaque introspection decision trước khi cutover. Điều này chỉ có ích nếu **AS có thể introspect JWT legacy** hoặc có một shadow verifier đáng tin, và nếu shadow traffic được phép.

### Nguyên tắc shadow

1. Primary authentication path vẫn là legacy JWT validator trong phase shadow.
2. Shadow introspection chỉ tạo telemetry/decision comparison; **không thay Authentication, không cấp quyền, không ghi side effects**.
3. Chỉ gửi token tới AS introspection endpoint được cấu hình và được phép nhận token ấy.
4. Không gọi shadow trên mọi request nếu AS chưa có capacity; sample theo bounded policy.
5. Không log token, raw introspection response hoặc principal PII.
6. So sánh các thuộc tính cần thiết: active/inactive, audience, scope, expiry, subject/client identity, tenant.
7. Phân loại mismatch: contract gap, converter difference, clock skew, AS policy, stale state.
8. Dừng shadow khi mismatch chưa hiểu hoặc AS load vượt budget.
9. Shadow result không được dùng để “bù” cho primary path khi lỗi.
10. Sau khi đủ bằng chứng, chuyển canary cohort sang opaque primary path và test trực tiếp.

### Không làm kiểu này

- Gửi JWT/opaque token đến nhiều AS không được phép.
- Nếu JWT validation fail thì introspection “thử lại” không rõ issuer/resource.
- Nếu introspection fail thì JWT decoder “thử lại” với token unknown.
- Chọn JWT/opaque verifier bằng cách đếm dấu chấm.
- Cho shadow decision thay đổi authorization mà không có release gate.

## 24. Client canary: chuyển issuance mà không thay semantics ngoài dự kiến

AS có thể phát opaque access token cho một client registration/resource profile. Client thường vẫn nhận token response theo OAuth contract, nhưng access token string không còn decode được.

### Checklist canary client

- Client dùng token như Bearer credential, không parse payload.
- Token endpoint response giữ các fields hợp đồng cần thiết như token_type, expires_in, scope khi AS trả.
- Resource/audience request đúng target API.
- Refresh token lifecycle/rotation không đổi ngoài scope đã duyệt.
- Client không lưu access token trong analytics/crash logs.
- Client xử lý 401 invalid_token, 403 insufficient_scope và dependency error đúng cách.
- Client không refresh-loop khi AS introspection caller credential sai.
- Client không gửi token sang API khác audience.
- BFF/downstream không forward access token sai resource.
- UI identity/profile lấy từ OIDC/UserInfo hoặc app API contract, không decode access token.

### Canary acceptance

Một cohort chỉ được mở rộng khi:

- Valid request success/latency đạt mục tiêu.
- Expected invalid/inactive/wrong audience/scope đều bị deny.
- AS introspection QPS/latency/error rate trong capacity envelope.
- Cache/revocation freshness đạt SLO.
- Không cross-tenant data/side effect.
- Không có credential/PII leak trong logs/metrics/traces.
- Không có unknown consumers gây incident.
- Rollback đã thử được trong test environment.

## 25. Progressive rollout: tăng cohort có điều kiện

Không cần canary chỉ có một lần. Tăng theo từng cohort có thể rollback độc lập:

```text
Cohort 0: internal synthetic/test client
Cohort 1: internal BFF + one API resource
Cohort 2: small internal user group
Cohort 3: selected low-risk tenants
Cohort 4: broader tenant/client population
Cohort 5: all eligible clients for resource profile
```

Các tỷ lệ phần trăm nếu dùng cần dựa trên số client/traffic và khả năng cô lập. **Không random theo request** khiến cùng một client/token luân phiên nhận hai token format nếu client và RS state không hỗ trợ; ưu tiên pin theo client/resource cohort để behavior ổn định.

### Gate giữa các cohort

| Gate | Điều kiện tiếp tục |
|---|---|
| Token issuance | Opaque được phát đúng cohort, đúng audience |
| RS validation | Introspection active/inactive/unknown được phân loại đúng |
| Authorization | Scope/tenant/ACL không đổi ngoài contract |
| Performance | AS QPS, p95/p99, cache hit, pool trong capacity |
| Revocation | Revoke-to-deny trong SLO |
| Resilience | AS outage/cache miss fail closed |
| Privacy | Không token/secret/PII leak |
| Support | Client errors/support tickets trong ngưỡng |
| Rollback | Đường lui đã được thử và không làm opaque tokens bị orphan |

Nếu một gate fail, **giữ cohort hiện tại hoặc rollback đúng profile**; không mở rộng để “lấy thêm dữ liệu” khi đang có lỗi bảo mật.


## 26. Gateway, service mesh và policy engine cũng phải migration

Một hệ thống có thể đã chuyển RS code sang opaque nhưng gateway vẫn verify JWT trước khi request đến RS. Khi đó token opaque bị reject tại edge, hoặc một gateway legacy vô tình tiếp tục chấp nhận JWT ngoài kế hoạch.

### Thành phần cần kiểm

- API gateway authentication plugin/policy.
- Ingress controller và WAF rules.
- Service mesh authorization policies/sidecars.
- API management platform.
- Edge token cache/introspection integration.
- Internal service-to-service authn.
- Rate limiter keyed theo subject/client.
- Audit and fraud systems đọc JWT claims.

### Các lựa chọn

1. **Gateway introspection:** Gateway gọi AS introspection; cần cache, caller auth, timeout, capacity, revocation freshness tương đương RS.
2. **Gateway pass-through:** Gateway chỉ bảo vệ transport/rate limit; RS xác minh opaque token. Cần bảo đảm gateway không tin headers identity do client tự khai.
3. **Dedicated auth service:** Một internal service introspects/validates; cần thiết kế trust giữa gateway và auth service, signed/secured internal context, replay and audience constraints.
4. **Separate legacy/new routes:** JWT gateway policy chỉ áp dụng legacy profile; opaque route đi đúng RS/auth path.

**Không để gateway chấp nhận opaque token chỉ vì nó không parse được JWT.** Không xóa JWT verification ở edge nếu RS chưa thực sự bảo vệ; cũng không để cả gateway lẫn RS gọi introspection mỗi request mà không tính tải/cache.

### Identity headers

Nếu gateway inject headers như subject, client ID, tenant hoặc scope sau khi authn, các header đó phải được bảo vệ bằng network trust/mTLS, overwrite mọi giá trị client gửi, và RS phải chỉ tin nguồn đã xác thực. Với opaque migration, không được cho client gửi header giả thay thế metadata introspection.

## 27. Downstream service calls và token exchange

Một JWT cũ có thể được forward qua nhiều services. Sau migration, việc forward opaque token **không tự nhiên đúng**: token có thể chỉ có audience của API đầu tiên.

### Kiểm từng call graph

```text
Client -> Orders API -> Billing API -> Ledger API
        T_orders      ?              ?
```

Nếu T_orders có audience Orders, không forward nó sang Billing hoặc Ledger chỉ vì trước đây JWT có claims aud rộng. Hãy xác định:

- API nào là resource audience của token.
- Service nào là OAuth client khi gọi downstream.
- Có delegation/on-behalf-of requirement không.
- Có dùng RFC 8693 Token Exchange không.
- Scope/resource có được giảm thiểu theo least privilege không.
- Downstream token lifetime/revocation/actor chain.
- Không chuyển user token thành client-credentials token mà làm mất actor semantics.
- Không log raw token trong distributed traces.

### Token exchange

Một service có thể trao đổi token đầu vào lấy token mới cho downstream resource, nếu AS hỗ trợ và policy cho phép. Token mới cần audience đúng Billing/Ledger, scope hẹp, subject/actor delegation rõ. Token exchange là **authorization protocol**, không phải copy/rename opaque string.

**Không tự introspect token của một AS khác bằng credential của Orders RS** trừ khi trust federation và authorization contract cho phép. Mỗi trust domain/resource phải có profile được cấu hình.

## 28. Refresh token và client concurrency trong migration

Khi nhiều requests cùng lúc nhận 401 hoặc access token sắp hết hạn, BFF/mobile có thể gửi nhiều refresh requests đồng thời. Opaque access token không tự giải quyết race này.

### Cần thiết kế

- Single-flight refresh per session/client/token family.
- Refresh token rotation và reuse detection theo AS policy.
- Atomic persistence: chỉ một refresh response mới được ghi.
- Xử lý response cũ đến sau response mới.
- Client retry request gốc có giới hạn và idempotency.
- Không refresh khi 403 insufficient_scope; user/client cần consent/authorization policy khác.
- Không refresh vô hạn khi RS AS introspection endpoint đang unavailable.
- Không ghi refresh/access token vào app logs/crash telemetry.
- Logout/revoke family và multi-device semantics rõ.
- Nếu refresh token opaque, giữ separate storage/expiry/revocation rules.

### Migration compatibility

Nếu refresh response chuyển từ JWT access token sang opaque access token nhưng client vẫn decode token, phải deploy client support trước hoặc theo thứ tự được kiểm soát. Với mobile app cũ không thể update nhanh, có thể giữ JWT issuance cho profile đó trong compatibility window; không ép opaque rồi để app crash hoặc tự fallback sang unsafe auth.

## 29. Cache design trong thời gian JWT và opaque cùng tồn tại

Trong coexistence, RS có thể có hai cache độc lập:

| Cache | Key/data | Freshness |
|---|---|---|
| JWT/JWK cache | Signing keys, issuer metadata | Key rotation/refresh policy |
| JWT revocation/state cache (nếu có) | Denylist/revocation state | Legacy revocation SLO |
| Opaque positive introspection cache | Verified metadata | min(config TTL, exp, revoke/policy deadline) |
| Opaque negative cache | Verified inactive result | TTL ngắn, bounded; không cache unknown timeout |
| Client/profile config cache | Trusted issuer/AS/resource profile | Config revision/rollout policy |
| Domain entitlement/ACL cache | Membership/owner/policy | Domain freshness contract |

### Bất biến cache

- Không cache active=true trước khi validate issuer/audience/expiry/required attributes.
- Không cache AS timeout/HTTP 401/429/5xx thành inactive.
- Không dùng opaque cache entry cho JWT path hoặc ngược lại nếu key/context khác.
- Cache key phải phân biệt AS profile, RS/audience, tenant/policy context khi ảnh hưởng verdict.
- Positive TTL không vượt token expiration hoặc revoke freshness SLO.
- Cache invalidation/revision phải xử lý race với delayed active response.
- Không để cache outage làm fallback sang parser JWT.
- Bounded size/eviction và cardinality phải được đo.
- Sender proof mTLS/DPoP được xác minh theo request hiện tại.
- Domain ACL/membership có thể cần re-check dù token introspection còn cached.

### Negative caching

Chỉ cache **verified inactive** theo AS response hợp lệ và policy cho phép. Timeout là unknown, không được lưu vào negative cache như token invalid; nếu làm vậy, AS recovery không khôi phục được token active trong TTL giả. Cũng không cache inactive vô hạn; có thể làm token mới/refresh vừa phát bị từ chối.

## 30. Revocation, expiry và policy freshness phải được định nghĩa trước cutover

Opaque token cho phép AS đưa ra trạng thái động, nhưng RS có thể không biết ngay khi cache positive vẫn còn hiệu lực.

### Ba mốc khác nhau

- **Token expiration:** thời điểm token không còn hiệu lực theo exp/AS contract.
- **Revocation effective time:** thời điểm AS xem token/family bị revoke.
- **RS enforcement time:** thời điểm từng RS bắt đầu từ chối token.

Security freshness thường quan tâm khoảng cách từ revocation effective time tới enforcement ở tất cả RS mục tiêu.

### Cách thiết kế

1. Chọn max positive cache TTL phù hợp revoke SLO.
2. TTL không vượt exp.
3. Nếu có revocation event push, xác thực event source, ordering, idempotency và replay protection.
4. Dùng revision/fencing để stale active response không ghi đè revoke event mới.
5. Test multi-region propagation và disconnected RS.
6. Xác định policy khi event bus lag/outage: cache TTL vẫn là hard ceiling.
7. Test refresh token family revoke và access tokens liên quan.
8. Xác định session logout có revoke access token không hay chỉ refresh family.
9. Đo max revoke-to-deny lag, không chỉ average.
10. Không quảng bá “immediate revocation” nếu hệ thống thực tế chỉ revalidate sau TTL.

## 31. AS outage và error semantics trong giai đoạn migration

RS cần phân biệt **token verdict** với **dependency failure**:

| Kết quả | Ý nghĩa | RS xử lý |
|---|---|---|
| AS 200, active=true, metadata hợp lệ | Token active theo contract | Tiếp tục resource/authorization checks |
| AS 200, active=false | Token inactive/not available to caller | Reject credential |
| AS HTTP 401 vì RS credential sai | RS caller authentication/config lỗi | No principal; alert operator |
| AS 429 | Throttling | No principal trên cache miss; bounded retry theo policy |
| AS 5xx | AS dependency error | No principal trên cache miss |
| Connect/read/overall timeout | Token state unknown | No principal trên cache miss |
| Malformed response | Protocol/adapter error | No principal |
| Wrong issuer/audience/tenant | Resource policy rejection | Deny |
| Missing required scope | Authorization denial | 403/appropriate policy |
| Object ACL deny | Authenticated nhưng không có object permission | Deny; no side effect |

### HTTP 401 hay 503?

Spring Security mặc định có thể map authentication failure tới 401 qua entry point; ứng dụng có thể có custom mapping để phân biệt dependency unavailable thành 503. **Không giả định 503 là mặc định**. Chốt public contract với API clients, gateway và retry policy:

- invalid_token chỉ khi có bằng chứng token invalid/inactive theo trust path.
- insufficient_scope khi token hợp lệ nhưng thiếu quyền.
- Dependency unknown không nên bị mô tả sai như token expired; có thể map safe 503 hoặc handler-specific response.
- Không echo AS response, client secret, introspection URI nội bộ hoặc raw token.
- Client retry phải bounded, jitter và idempotency-aware.

## 32. Observability để theo dõi tiến độ migration

Metrics nên phân biệt legacy JWT và opaque path bằng bounded profile labels, không token/subject labels.

| Metric | Câu hỏi |
|---|---|
| Token issuance by format/profile | AS còn phát JWT cho cohort nào? |
| RS accepted tokens by trust path | JWT legacy vs opaque traffic đang ở đâu? |
| Legacy JWT validation outcome | Signature/issuer/audience/expiry failures? |
| Introspection remote attempts/s | AS chịu tải thực bao nhiêu? |
| Logical opaque verification outcomes | active/inactive/unknown timeout? |
| Cache hit/miss/expired | AS load và freshness trade-off? |
| AS p95/p99, 401/429/5xx | Dependency capacity/caller auth? |
| RS authn p95/p99 | User-facing authentication cost? |
| Revocation-to-deny lag | Security freshness đạt chưa? |
| Scope/audience/tenant denial | Mapping/consumer migration có mismatch? |
| Client error/support rate | Consumer compatibility? |
| Raw token/PII leakage scans | Privacy/security regression? |

### Không dùng raw format heuristic làm metric

Đừng phân loại token bằng prefix/độ dài/số dấu chấm để đo migration. Hãy đo **trust path đã chọn bởi server config** và issuer/resource profile. Labels nên là jwt_legacy, opaque_canary, opaque_general do deployment/AS configuration quản lý.

### Dashboard tối thiểu

- Issuance trend: legacy vs opaque theo client/resource cohort.
- Validation trend: JWT success/deny vs opaque active/inactive/unknown.
- Introspection latency/attempts/error/cache hit.
- AS saturation/connection pool/circuit state.
- Revoke freshness và stale cache.
- API valid-request SLO và expected negative-test outcomes.
- Tenant/audience mismatch, unauthorized side effects.
- Migration cohort rollout timeline và deployment annotations.

## 33. Capacity planning trước khi mở rộng

Opaque migration chuyển một phần chi phí xác thực từ RS CPU/JWKS sang RS network/cache/AS compute/storage. Không thể lấy API RPS làm AS introspection QPS.

Ước lượng:

\[
\lambda_{AS} \approx \lambda_{API} \times k \times (1-H) \times A
\]

Trong đó:

- lambda API: protected API requests/s.
- k: logical verifications trung bình/request.
- H: verified introspection cache hit ratio.
- A: remote attempts bình quân trên một cache miss, bao gồm retries.

Ví dụ giả định: 1.000 API requests/s, 1,05 checks/request, 92% cache hit, 1,1 attempts/miss:

\[
1000 \times 1.05 \times 0.08 \times 1.1 = 92.4
\]

Khoảng 92 remote attempts/s là **ước lượng**, cần đo thực qua RS client và AS inbound metrics. Khi cold start, token spray hoặc TTL expiry burst, hit ratio có thể thấp hơn nhiều.

### Kiểm capacity

- AS token lookup/storage QPS và latency.
- RS HTTP connection pool/queue/in-flight.
- AS client auth validation cost (mTLS/private_key_jwt/secret).
- Cache memory, eviction, stampede/singleflight.
- Aggregate traffic từ mọi RS/regions.
- Retry amplification và 429/5xx.
- AS database/index/replication.
- Network RTT/TLS handshake.
- Failover/region capacity headroom.
- Cold cache after deployment and rolling restart.

**Không tăng cache TTL vô hạn để giảm AS QPS** nếu điều đó vi phạm revoke freshness. Capacity cần giải quyết bằng AS scale, indexing, cache topology, pool/rate limiting và workload design.

## 34. Migration performance test: so sánh tương đương và giữ security gates

So sánh JWT vs opaque nên dùng **cùng API, payload, authorization policy, network topology, data, client concurrency và request mix**. Nếu JWT test chỉ local validation còn opaque test cold-cache remote AS, hai con số không cùng boundary; điều đó vẫn cho thấy chi phí thực tế nhưng không phải benchmark algorithm thuần.

### Các profile test

1. JWT legacy warm JWK cache.
2. Opaque warm introspection cache.
3. Opaque cold cache/unique token.
4. Opaque cache expiry/revalidation.
5. Opaque AS slow/timeout/5xx/429.
6. Mixed JWT legacy + opaque canary traffic.
7. Multi-RS aggregate AS load.
8. Revocation under sustained load.
9. High-cardinality inactive-token workload trong môi trường được phép.
10. Spike after rolling deployment/cache cold start.

### Điều kiện so sánh

- Cùng valid request success requirement.
- Cùng issuer/audience/scope/tenant/object ACL.
- Cùng p50/p95/p99 boundary (API end-to-end hoặc authn logical).
- Cùng token lifetime/revoke freshness target.
- Tính AS QPS, retries, cache hit, memory và CPU.
- Tách expected 401/403 của negative tests khỏi service availability failures.
- Zero unauthorized access/side effects.
- No token/secret/PII leakage.
- Báo rõ cold vs warm, cache TTL, AS region and topology.


## 35. Giai đoạn ngừng phát hành JWT legacy

Khi cohort opaque đã ổn định, AS có thể dừng phát hành JWT cho các client/resource profiles đã chuyển. **Stop issuance không đồng nghĩa stop acceptance ngay lập tức.**

### Điều kiện stop issuance

- Tất cả clients trong cohort đã hỗ trợ opaque.
- Tất cả RS/gateway/downstream consumers đã xác minh opaque trust path.
- Không còn consumer parse JWT access token ngoài inventory đã chấp thuận.
- AS introspection availability/capacity và RS failure handling đạt SLO.
- Token refresh/rotation và user reauthentication đã được thử.
- Client support/operations có thông báo cutover.
- Rollback plan còn khả thi với opaque tokens đã phát hành.

### Sau stop issuance

- Theo dõi legacy JWT acceptance theo resource profile.
- Theo dõi token lifetime tối đa và các refresh sessions còn active.
- Xử lý client offline/long-running jobs có policy rõ.
- Không gia hạn JWT chỉ vì một client cũ chưa migrate; xử lý exception với owner/deadline.
- Khi legacy traffic về zero trong grace window, chuẩn bị remove path.
- Nếu xuất hiện legacy JWT traffic bất ngờ, dừng removal và điều tra consumer bị bỏ sót.

## 36. Gỡ bỏ JWT legacy acceptance có kiểm soát

Gỡ legacy path là một release độc lập, cần bằng chứng:

1. AS không phát JWT cho profile đã chuyển.
2. JWT legacy còn hiệu lực đã hết hạn/revoke theo contract.
3. Không có consumer/gateway/sidecar còn cần JWT path.
4. Runtime telemetry không ghi nhận legacy traffic trong thời gian đủ dài.
5. External partners đã ký nhận migration hoặc có exception policy.
6. Tests xác nhận JWT legacy bị reject ở profile opaque-only.
7. JWKS/key configuration chỉ được decommission khi không còn service nào khác dùng.
8. Dependencies, configs, secrets, alert rules và runbooks cũ được dọn đúng ownership.
9. Không xóa keys có thể cần để verify audit artifacts hoặc token evidence theo retention/legal policy.
10. Có rollback/recovery record nếu removal gây phát hiện consumer bị sót.

### Không gỡ nhầm key dùng chung

Một signing key có thể được dùng cho nhiều client/resource hoặc OIDC ID tokens. **Không xóa signing keys chỉ vì access token đã chuyển opaque** nếu ID token, partner integration, service khác hoặc audit verification còn dùng. Key lifecycle phải dựa trên inventory của toàn trust domain.

## 37. Migration dữ liệu và cache không chỉ là đổi token string

JWT có thể không có server-side token record, trong khi opaque token thường tham chiếu tới state do AS quản lý. Cần xem xét:

- Token records đã cấp, expiration, client/subject/resource metadata.
- Revocation lists/families và refresh token relationships.
- Token lookup index và hashed/HMAC reference storage.
- Session-to-token mapping.
- Audit events và correlation records.
- Cache entries ở RS/gateway/mesh.
- Job queues, scheduled tasks, retry payloads.
- Client persisted credentials.
- Data retention/deletion policy.

### Token migration có cần chuyển record không?

Tùy AS implementation. Một số AS có thể giữ JWT legacy trong state/revocation store và tạo opaque records mới; một số không thể “convert” token đang có. Không giả định có thể lấy JWT claims rồi tạo opaque token tương đương mà giữ nguyên grant/consent/revocation semantics.

**Không lưu raw access token plaintext trong database chỉ để migration dễ hơn.** AS cần thiết kế token reference, storage protection, lookup và rotation theo threat model. Nếu phải revoke legacy JWT, dùng cơ chế legacy đã được hỗ trợ; không cố introspect token nếu AS không có mapping.


## 38. Security pitfalls thường gặp khi migration

| Pitfall | Vì sao nguy hiểm | Cách phòng vệ |
|---|---|---|
| Format sniffing | Caller kiểm soát token shape; heuristic không phải trust | Explicit server-side profile |
| Introspection timeout → JWT decode fallback | Token unknown được chấp nhận bằng path khác | No fallback; fail closed |
| active=true không check audience | Token có thể dùng ở resource khác | Strict audience/resource validation |
| Scope default khi thiếu | Privilege escalation | Missing required scope = deny |
| Map ROLE_ADMIN thành mọi scope | Role và scope semantics khác | Explicit permission contract |
| Tenant lấy từ request header | Caller tự chọn tenant | Trusted AS/domain context |
| Cache key chỉ token string | Cross-RS/tenant/policy reuse | Context-bound cache key |
| Positive TTL quá dài | Revoked token tiếp tục được dùng | TTL/revoke SLO/invalidation |
| Timeout cache thành inactive | AS recovery không khôi phục state đúng | Cache only verified outcomes |
| RS credential dùng chung mọi nơi | Blast radius/attribution kém | Per-RS identity and rotation |
| Public introspection không auth | Token existence/state enumeration | Authenticate RS caller |
| Client decode opaque | UI/flows crash hoặc quyền suy diễn sai | Client treats token as opaque |
| ID token đổi thành opaque | OIDC client contract bị phá | Migrate access token only |
| Gateway vẫn JWT-only | Opaque requests bị reject hoặc bypass | Inventory and route policy |
| Downstream forward wrong audience | Confused deputy/lateral movement | Token exchange/resource-bound token |
| Logs chứa raw token | Bearer credential replay | Redaction and canary scans |
| Shadow introspection decision dùng để authorize | Unreviewed secondary path | Shadow is telemetry only |
| Rollback JWT-only sau opaque issuance | Token mới không parse được | Preserve compatible auth path/reauth plan |
| Stale active response sau revoke | Cache reinsert stale grant | Version/fencing/invalidation |
| AS fail-open fake principal | Authentication bypass | Typed unknown + no principal |

## 39. Test strategy: kiểm đúng migration chứ không chỉ config

Migration cần test ở nhiều tầng.

### A. AS contract tests

- Opaque issuance cho đúng client/resource profile.
- Token uniqueness/entropy và token response contract.
- RFC 7662 active true/false schema.
- RS caller authentication and authorization.
- Required metadata: issuer/audience/scope/expiry/tenant/sender binding.
- Revocation and expiration.
- Refresh token rotation/reuse behavior.
- AS 401/429/5xx/timeout/malformed responses.

### B. RS unit/integration tests

- Scope converter và authority semantics.
- Issuer/audience/expiry/tenant validation.
- Cache TTL, context key, invalidation and race.
- Timeout, retry, circuit breaker, bulkhead fail-closed.
- Spring Security filter chain actually uses configured introspector.
- Method security and object ACL.
- Negative cases have no database/event/payment side effects.
- Legacy JWT path validates signature/issuer/audience/expiry correctly.

### C. Compatibility tests

- /api/v1 legacy JWT path accepts only allowed JWT profile.
- /api/v2 opaque path accepts only introspected opaque profile.
- Wrong-format tokens are denied.
- No route falls into an unintended default chain.
- No token-format header/query can choose the trust path.
- Mixed clients do not cross audience/resource boundary.
- Gateway, mesh, BFF and downstream propagation consistent.
- Existing JWT tokens remain valid only until policy says stop.
- Opaque tokens issued during canary remain supported during rollback.

### D. End-to-end and load tests

- Warm/cold cache, unique tokens, retry amplification.
- Multi-RS aggregate AS QPS.
- Revocation under load and multi-region.
- AS outage and recovery.
- Expiration boundary.
- Token spray and rate limits in isolated environment.
- DPoP/mTLS proof under cache hit/miss.
- Latency, throughput, p95/p99, error budget.
- No unauthorized 2xx/write and no token leakage.

### E. Security regression

- Introspection URI SSRF/redirect protection.
- RS client credential rotation and least privilege.
- No AS fail-open or JWT fallback.
- Cross-tenant/resource isolation.
- Error response privacy and telemetry redaction.
- Cache poisoning and stale-result race.
- No bearer token in URL/query/logs.
- No privilege expansion from missing/unknown claims.

## 40. Kịch bản kiểm thử coexistence JWT/opaque

Trong compatibility window, có thể dùng matrix:

| Request route/profile | Credential | Expected |
|---|---|---|
| Legacy API profile | Valid legacy JWT đúng issuer/aud/exp | Allow theo scope/ACL |
| Legacy API profile | Expired JWT | Deny |
| Legacy API profile | Opaque token | Deny, trừ khi contract explicitly dual |
| Opaque API profile | Active opaque, correct audience/scope | Allow theo ACL |
| Opaque API profile | JWT legacy | Deny, trừ khi introspection dual contract được phê duyệt |
| Opaque API profile | Opaque active, wrong audience | Deny |
| Opaque API profile | Opaque inactive | Deny |
| Opaque API profile | Introspection timeout | Unknown, no principal |
| Either profile | Token from unknown issuer/profile | Deny without arbitrary AS routing |
| Either profile | Missing scope | Deny action |
| Either profile | Correct scope, wrong tenant/owner | Deny object |
| Either profile | Caller-supplied X-Token-Type header | Header ignored for trust selection |

### Token confusion tests

- Một JWT giả có payload giống token active nhưng signature sai.
- Một opaque string có hình thức giống JWT nhưng không thuộc JWT issuer/profile.
- Một token đúng signature nhưng sai audience.
- Một token active từ AS nhưng client/resource không được phép.
- Một AS response active true thiếu required metadata.
- Một timeout sau khi JWT legacy decoder đã fail.
- Một token được route nhầm tới AS profile khác.
- Một opaque token được dùng ở API legacy route.
- Một JWT legacy được dùng ở opaque-only route.
- Một response stale active đến sau revoke event.

**Mỗi test phải chứng minh verifier được chọn theo profile đã cấu hình và không có fallback path ngoài dự kiến.**


## 41. Runbook khi migration gặp lỗi

### Tình huống A — Client nhận 401 ngay sau khi đổi opaque

1. Xác nhận token request được AS cấp theo đúng client/resource profile.
2. Kiểm token type response và client có còn decode JWT không.
3. Xác định RS/gateway đã route request vào opaque profile chưa.
4. Kiểm introspection caller HTTP status: AS 401 có thể do RS credential sai.
5. Kiểm AS trả active false hay transport/protocol failure.
6. Kiểm audience, issuer, expiry và required metadata.
7. Kiểm scope converter và expected authorities.
8. Kiểm cache stale/negative entries và policy revision.
9. Không log raw token hoặc introspection form body.
10. Không tạm bật JWT fallback để “sửa nhanh”.

### Tình huống B — AS QPS tăng đột biến sau canary

- So logical verifications với remote attempts.
- Kiểm cache hit/miss/expired, cold start và eviction.
- Kiểm token uniqueness/reuse distribution của cohort.
- Kiểm retries ở HTTP client, mesh và application có bị lồng không.
- Kiểm singleflight/coalescing và connection pool.
- Kiểm multi-RS aggregate traffic.
- Kiểm BFF/client refresh storm.
- Giảm tốc độ mở cohort hoặc pause issuance theo plan.
- Không tăng TTL vượt revoke SLO chỉ để giảm QPS.
- Đảm bảo cache miss/AS failure vẫn fail closed.

### Tình huống C — Wrong audience hoặc scope denial tăng

1. Kiểm client xin token cho đúng resource/audience.
2. Kiểm AS profile/resource indicator mapping.
3. So sánh legacy JWT claim semantics với introspection response.
4. Kiểm scope separator/case/authority converter.
5. Kiểm API route/resource profile được chọn.
6. Kiểm client credentials vs delegated user actor.
7. Kiểm tenant/resource ACL không bị map thành global role.
8. Phân biệt expected negative tests với valid-client failures.
9. Không bỏ audience/scope validator để giảm 403.
10. Cập nhật contract/test trước khi mở rộng cohort.

### Tình huống D — Revoked token vẫn được chấp nhận

- Xác định revoke effective time và từng RS enforcement time.
- Kiểm positive cache TTL/exp và cache key context.
- Kiểm revocation event delivery, ordering, retries và consumer lag.
- Kiểm stale active response có reinsert sau invalidation không.
- Kiểm gateway/mesh có cache riêng ngoài RS không.
- Kiểm domain membership/role cache freshness.
- Kiểm multi-region AS replica propagation.
- Kiểm DPoP/mTLS binding không bị cache bỏ qua.
- Giữ hoặc giảm cohort, dừng rollout nếu security SLO fail.
- Không tuyên bố immediate revoke nếu chỉ chờ TTL.

### Tình huống E — Rollback sau khi đã phát opaque tokens

- Xác định client nào đã nhận opaque và refresh token family liên quan.
- Xác nhận AS còn introspection state/endpoint cho tokens đó.
- Giữ compatible RS authentication path trong rollback release.
- Nếu pause opaque issuance, không xóa token records đang active.
- Nếu cần reauthenticate clients, thông báo và xử lý refresh/revoke theo policy.
- Không ép RS JWT-only trong khi opaque tokens còn được client gửi.
- Test rollback trong staging trước khi dùng production runbook.
- Ghi lại token cohorts, expiration, revoke status và cleanup deadline.

## 42. Case study A — Client mobile decode JWT và crash sau cutover

**Bối cảnh giả định:** AS chuyển access token của một mobile client sang opaque. API hoạt động, nhưng ứng dụng crash khi chạy code Base64URL decode payload để đọc email và tenant.

### Nguyên nhân

Client đã coi access token là profile document. Điều đó phụ thuộc định dạng JWT, không phải OAuth access-token contract. Đồng thời, việc UI đọc role từ JWT có thể đã tạo cảm giác client-side authorization.

### Cách xử lý

1. Dừng rollout cohort mobile, không rollback toàn bộ API nếu RS opaque path đang đúng.
2. Sửa client để xem access token là opaque credential.
3. Lấy identity/profile từ OIDC ID token/UserInfo/app profile API theo contract.
4. Bỏ client-side role check khỏi security boundary; server enforce scope/ACL.
5. Kiểm refresh token response và secure storage.
6. Test app version cũ/mới, offline behavior và refresh concurrency.
7. Giữ JWT issuance cho client cũ trong compatibility window nếu chưa thể cập nhật an toàn.
8. Không đưa ID token vào API Authorization header để thay access token.

**Bài học:** Migration phải inventory client-side consumers; opaque token không nên bị dùng làm dữ liệu UI ngay từ trước.

## 43. Case study B — JWT fallback khi introspection timeout tạo bypass

**Bối cảnh giả định:** Một RS dùng thử JWT decoder trước; nếu parse lỗi hoặc introspection timeout thì fallback sang legacy decoder. Một opaque token random được gửi tới endpoint, exception bị catch chung và code tạo principal mặc định.

### Nguyên nhân

Hai trust paths không được tách theo server-side profile. Exception handling đã biến trạng thái unknown thành allow. Token format và failure mode được dùng để chọn verifier.

### Cách xử lý

- Chọn profile bằng route/resource/client config đã tin cậy.
- JWT legacy path chỉ chấp nhận JWT có signature/issuer/audience/expiry hợp lệ.
- Opaque path chỉ chấp nhận introspection active true và resource checks đạt.
- Timeout, AS 401, 429/5xx, malformed response đều không tạo principal.
- Test random token + AS outage + no cache; business handler count phải bằng zero.
- Test JWT signature sai ở legacy path không được chuyển sang opaque để tìm một AS khác.
- Test opaque token ở JWT-only path phải bị reject.
- Xóa catch-all fallback và thêm regression tests.

**Bài học:** Coexistence là hai trust contracts được quản lý, không phải chuỗi fallback thử từng parser.

## 44. Case study C — Gateway đã chuyển, service mesh vẫn JWT-only

**Bối cảnh giả định:** API gateway pass opaque Bearer tới RS, nhưng sidecar policy vẫn parse JWT. Một số requests bị 401 trước khi đến application; team app thấy không có introspection metric.

### Điều tra

- So gateway accepted requests với sidecar upstream authorization denials.
- Kiểm service mesh JWT issuer/JWKS configuration.
- Kiểm traffic path và mTLS identity giữa gateway, sidecar, RS.
- Phân biệt sidecar deny với Spring Security entry point.
- Xác nhận raw Bearer không bị log tại proxy.
- Kiểm policy rollout/version của sidecars theo deployment.

### Cách sửa

1. Thêm policy cho opaque path theo trust boundary được thiết kế.
2. Nếu sidecar không hỗ trợ introspection, cho pass-through tới RS đã xác minh hoặc dùng dedicated auth integration có security review.
3. Không tắt toàn bộ mesh authorization mà không có replacement controls.
4. Test gateway→sidecar→RS raw Bearer end-to-end.
5. Theo dõi metrics ở từng hop và rollout theo service cohort.

**Bài học:** Inventory phải bao gồm infrastructure ngoài application code.

## 45. Case study D — Opaque token đúng scope nhưng sai tenant sau cache hit

**Bối cảnh giả định:** RS cache introspection theo raw token string. Một token hợp lệ cho tenant A được dùng trong request route tenant B; cache trả principal đã xác minh, nhưng tenant context không được ràng buộc lại.

### Nguyên nhân

Cache key và validation contract không gắn kết resource/tenant/policy context phù hợp; scope được coi như đủ quyền truy cập object.

### Cách sửa

- Cache key phân vùng theo AS profile/resource/audience/tenant/policy revision khi ảnh hưởng verdict.
- Tenant context lấy từ verified AS metadata hoặc authoritative domain policy.
- Route tenant ID chỉ là requested resource, không phải caller identity.
- Method security/object ACL và repository predicate phải enforce tenant/owner.
- Test cùng token T_A ở tenant A và tenant B cả cache miss lẫn cache hit.
- Assert no unauthorized data and no side effects.
- Không dùng raw tenant ID làm metrics label không giới hạn.

**Bài học:** Cache correctness là một phần của authorization correctness.


## 46. Ma trận 100 test cases cho migration JWT sang opaque

Đây là **test plan** cần hiện thực theo môi trường và phiên bản cụ thể, không phải khẳng định các ca đã chạy. Một số test là AS contract/unit, một số là RS integration, gateway, client, load, revocation và security regression. Mỗi ca cần có fixture, expected outcome và bằng chứng.

| # | Tình huống | Kỳ vọng |
|---:|---|---|
| 1 | AS phát opaque cho client canary | Token response đúng contract |
| 2 | Client chưa được canary | Vẫn nhận legacy format theo policy |
| 3 | Client request resource Orders | Token audience/resource đúng Orders |
| 4 | Client request Billing resource | Không nhận token chỉ dành cho Orders |
| 5 | Token opaque entropy/uniqueness | Không predictable/collision theo AS design |
| 6 | Token response thiếu token_type | Contract test phát hiện |
| 7 | Client cũ decode access token | Compatibility test fail/hold cohort |
| 8 | Client mới treats token opaque | Không parse payload |
| 9 | Refresh token rotation | Family/reuse semantics giữ nguyên |
| 10 | Concurrent refresh requests | Không ghi đè token state cũ |
| 11 | OIDC ID token consumer | ID token contract vẫn hoạt động |
| 12 | Refresh token gửi tới API | Deny; không coi là access token |
| 13 | Authorization code gửi tới API | Deny |
| 14 | API key gửi vào Bearer route | Deny trừ contract riêng |
| 15 | JWT legacy có signature hợp lệ | Chỉ được nhận ở legacy profile |
| 16 | JWT legacy signature sai | Deny |
| 17 | JWT legacy issuer sai | Deny |
| 18 | JWT legacy audience sai | Deny |
| 19 | JWT legacy hết hạn | Deny |
| 20 | JWT legacy algorithm/key policy sai | Deny |
| 21 | JWT legacy còn active sau stop issuance | Chấp nhận chỉ trong grace policy |
| 22 | JWT legacy sau legacy acceptance deadline | Deny |
| 23 | Opaque token vào JWT-only route | Deny |
| 24 | JWT vào opaque-only route | Deny |
| 25 | Caller gửi X-Token-Type header | Header không quyết định trust path |
| 26 | Token shape có ba segments nhưng không phải JWT tin cậy | Không parse/fallback theo shape |
| 27 | Opaque token có dấu chấm | Không bị format heuristic phân loại nhầm |
| 28 | Unknown issuer token | Deny; không introspect AS tùy ý |
| 29 | JWT validator fail rồi AS timeout | Không fallback để cấp principal |
| 30 | Introspection timeout | Unknown, no principal khi cache miss |
| 31 | AS trả active true và metadata hợp lệ | Có thể authenticate rồi tiếp tục ACL |
| 32 | AS trả active false | Reject; không tính là network timeout |
| 33 | AS HTTP 401 do RS credential sai | Dependency/caller error; no principal |
| 34 | AS HTTP 429 | Throttling; no principal trên cache miss |
| 35 | AS HTTP 500/503 | Fail closed |
| 36 | AS response active string thay boolean | Protocol reject |
| 37 | AS response thiếu active | Protocol reject |
| 38 | AS response thiếu required aud | Fail closed |
| 39 | AS response issuer không trusted | Deny |
| 40 | AS response exp đã qua | Deny |
| 41 | AS response scope thiếu | Không cấp authority mặc định |
| 42 | AS response tenant thiếu khi required | Deny |
| 43 | RS introspection caller credential rotation | Overlap/rollout không gây fail-open |
| 44 | RS caller không được phép introspect token | AS deny |
| 45 | Introspection URI từ request header | Bị bỏ qua; chỉ trusted config |
| 46 | Redirect introspection tới host lạ | Chặn theo transport/allowlist policy |
| 47 | AS TLS certificate không trusted | Fail closed |
| 48 | Raw token trong introspection request log | Privacy scan fail |
| 49 | Scope orders:read mapping | SCOPE_orders:read đúng |
| 50 | Scope billing:read gọi Orders | Deny |
| 51 | Read-only token gọi write | Deny, no side effect |
| 52 | Write-only token gọi read | Deny nếu read không được cấp |
| 53 | ROLE_ADMIN từ legacy converter | Không tự map mọi scope |
| 54 | Missing role/scope | Deny protected action |
| 55 | Unknown scope | Không privilege escalation |
| 56 | M2M scope dùng user-only operation | Deny theo actor policy |
| 57 | Delegated user gọi M2M-only operation | Deny theo actor policy |
| 58 | Same subject từ hai issuers | Identity không bị merge |
| 59 | Tenant A token gọi tenant B route | Deny |
| 60 | Correct tenant, wrong object owner | Object ACL deny |
| 61 | Cache hit cho Orders token tại Billing | Deny wrong audience |
| 62 | Cache hit tenant A dùng tenant B | Deny |
| 63 | Cache TTL vượt exp | Không dùng stale entry |
| 64 | AS timeout cached như inactive | Test fail; unknown không negative-cache |
| 65 | AS timeout cached như active | Critical fail-open |
| 66 | Delayed active response sau revoke | Không reinsert stale result |
| 67 | Revocation event mất/lag | Freshness alert/policy ceiling |
| 68 | Multi-region revoke propagation | Max revoke-to-deny trong SLO |
| 69 | Refresh family revoked | Token descendants theo policy bị deny |
| 70 | Sender-bound token proof sai | Deny kể cả cache hit |
| 71 | mTLS cert mismatch | Deny |
| 72 | DPoP replay | Deny theo replay policy |
| 73 | Gateway vẫn JWT-only | Integration test phát hiện opaque request bị chặn |
| 74 | Sidecar/mesh JWT-only | End-to-end path phát hiện |
| 75 | Gateway inject subject header | Client-supplied header bị overwrite/ignore |
| 76 | Downstream Orders token forward sang Billing | Deny wrong audience |
| 77 | RFC 8693 token exchange | Downstream token đúng audience/scope/actor |
| 78 | BFF tenant A/B tabs | Không reuse token/cache cross-tenant |
| 79 | Client offline profile | Không dùng access token làm UI claims |
| 80 | Client refresh concurrency | Single-flight/atomic persistence |
| 81 | Opaque cache cold start | AS QPS trong capacity envelope |
| 82 | Hot-token warm cache | Hit ratio và latency đo riêng |
| 83 | Unique-token workload | AS capacity được đo |
| 84 | AS slow/read timeout | Logical unknown, no principal |
| 85 | Circuit breaker open | No remote attempt; logical failure được đo |
| 86 | Retry amplification | Remote attempts đúng; deadline không vượt |
| 87 | AS 401 retry storm | Không retry vô hạn |
| 88 | Multi-RS aggregate traffic | AS capacity/quota không vượt envelope |
| 89 | High-cardinality invalid token spray | Rate limit/bounded memory |
| 90 | Positive cache TTL tăng | Revoke SLO vẫn đạt |
| 91 | Shadow introspection | Không ảnh hưởng authorization/side effects |
| 92 | Shadow mismatch | Alert/hold canary; không silent fallback |
| 93 | Canary client rollout | Per-cohort gate pass |
| 94 | Stop legacy issuance | Không còn JWT mới cho cohort |
| 95 | Legacy token vẫn active | Chấp nhận đến deadline policy |
| 96 | Remove JWT decoder | Không còn consumers; regression pass |
| 97 | Rollback sau opaque issuance | Opaque tokens đã phát hành vẫn có path |
| 98 | AS outage trong rollback | Verified cache only; miss fail closed |
| 99 | Cross-tenant request trả 200 | Critical security fail |
| 100 | Migration report p99 tốt nhưng revoke lag fail | Overall migration gate FAIL |

### Điều kiện nghiệm thu chung

- Valid request chỉ thành công nếu token được xác minh theo trust path đúng và domain ACL cho phép.
- Invalid/inactive/wrong audience/wrong tenant/insufficient scope phải bị từ chối đúng contract.
- Timeout/unknown không tạo principal.
- Denied write không tạo DB, queue, payment hoặc notification side effects.
- Cache hit không bỏ qua expiry, audience, tenant policy hay sender proof.
- JWT legacy chỉ tồn tại trong compatibility window đã phê duyệt.
- Không raw token, refresh token, RS secret, PII trong response/log/metric/trace.
- Mọi mismatch và exception đều có owner, severity và rollout gate.

## 47. Checklist production cho migration

### Discovery và contract

- [ ] Có inventory AS, RS, OAuth clients, gateway, mesh, BFF, mobile, workers, partners và telemetry.
- [ ] Biết mọi nơi parse JWT access token hoặc phụ thuộc claims.
- [ ] Phân biệt access token, refresh token, OIDC ID token, session và API key.
- [ ] Có migration contract cho issuer, audience, subject, client, scope, tenant, exp, sender binding.
- [ ] Required introspection metadata đã được AS xác nhận.
- [ ] Đã định nghĩa revoke freshness, AS availability, latency và offline requirements.
- [ ] Có owner/security reviewer cho từng resource profile.

### AS và RS readiness

- [ ] AS phát opaque token cho đúng client/resource policy.
- [ ] AS có RFC 7662 endpoint và response schema đúng.
- [ ] RS introspection caller authentication được bật, per-RS identity/least privilege.
- [ ] Trusted endpoint/TLS/cert/secret rotation có kế hoạch.
- [ ] RS validate active, issuer, audience, expiry, scope, tenant và sender binding.
- [ ] Scope converter và method/domain ACL đã test.
- [ ] Timeout/retry/circuit/bulkhead và fail-closed đã cấu hình.
- [ ] Cache key/context/TTL/size/invalidation được review.
- [ ] Observability, dashboard, alert và runbook sẵn sàng.
- [ ] Không có token-format sniffing, arbitrary AS routing hoặc fallback khi lỗi.

### Compatibility và rollout

- [ ] Legacy JWT path và opaque path được tách theo trusted server-side profile.
- [ ] Không dùng caller-supplied token-format header/query để chọn verifier.
- [ ] Không thử JWT rồi introspection hoặc introspection rồi JWT như fallback.
- [ ] API/gateway/mesh routes được kiểm tra end-to-end.
- [ ] Client canary đã bỏ decode access token.
- [ ] ID token và refresh token contracts được giữ riêng.
- [ ] Existing JWT expiry/grace/revocation window đã được xác định.
- [ ] Opaque token rollback compatibility đã được thử.
- [ ] Cohort rollout có gate và stop condition.
- [ ] Stop issuance và stop acceptance là hai mốc riêng.

### Cache, revocation và resilience

- [ ] Positive cache chỉ lưu verified metadata.
- [ ] Cache TTL không vượt exp hoặc revoke freshness policy.
- [ ] Timeout/AS error không negative-cache như inactive.
- [ ] Cache context phân biệt AS/RS/audience/tenant/policy.
- [ ] Revocation event ordering/fencing/replay được test.
- [ ] Multi-region revoke-to-deny được đo.
- [ ] AS outage/cache miss fail closed.
- [ ] Circuit open/bulkhead rejection được quan sát riêng.
- [ ] mTLS/DPoP proof được kiểm theo request.
- [ ] AS capacity đủ cho cold cache, retries và aggregate RS load.

### Security và release

- [ ] Không cross-tenant/resource access.
- [ ] Không privilege expansion khi mapping claims/roles/scopes.
- [ ] Không unauthorized write/queue/payment side effects.
- [ ] No token/secret/PII leak trong response/log/metric/trace.
- [ ] Wrong audience, expired, revoked, unknown issuer và AS outage có negative tests.
- [ ] Gateway/mesh/BFF/downstream token propagation đúng audience.
- [ ] Rollback được thực hiện trong test environment.
- [ ] Legacy consumers đã được xác nhận hết hoặc có exception owner/deadline.
- [ ] Removal JWT keys chỉ sau khi kiểm các consumer khác/ID token/audit.
- [ ] Kết quả được phân loại PASS/FAIL/INCONCLUSIVE theo từng gate; không chỉ theo p99.

## 48. 30 câu hỏi tự kiểm tra

**1. JWT access token và opaque access token khác nhau cốt lõi ở đâu?**

JWT thường được RS xác minh cục bộ bằng signature/claims; opaque token được RS xác minh qua introspection hoặc verified cache.

**2. Opaque token có luôn an toàn hơn JWT không?**

Không. Opaque giúp central state/metadata minimization nhưng thêm AS dependency, latency, cache/revocation và availability risks.

**3. Vì sao cần inventory trước migration?**

Vì client, gateway, mesh, downstream, jobs, logs và tools có thể parse/verify JWT ngoài RS code chính.

**4. Có nên đổi OIDC ID token thành opaque cùng access token không?**

Không tự động. ID token có OIDC contract riêng và thường là JWT; bài này chỉ migration OAuth access token.

**5. RFC 7662 active true có tự cấp quyền vào mọi API không?**

Không. RS vẫn kiểm audience/resource, issuer, expiry, scope, tenant, sender binding và object ACL theo contract.

**6. AS HTTP 401 vì RS credential sai có nghĩa user token invalid không?**

Không. Đây là lỗi RS introspection caller; token state unknown và cần operator xử lý.

**7. AS timeout có được fallback sang JWT decoder không?**

Không. Timeout là unknown; không tạo principal và không đổi verifier theo lỗi.

**8. Có nên chọn verifier bằng cách đếm dấu chấm trong token không?**

Không. Token shape do caller gửi không phải trust signal. Dùng server-side resource/client profile.

**9. Vì sao cần giữ JWT legacy trong một compatibility window?**

Các JWT đã phát hành có thể còn hiệu lực; client và consumer chưa cùng cutover. Stop issuance không đồng nghĩa stop acceptance.

**10. Coexistence an toàn có thể làm bằng cách nào?**

API/resource profile split, separate RS hoặc một AS introspection endpoint có contract hỗ trợ cả hai, với server-side trust routing rõ.

**11. Có OAuth parameter chuẩn phổ quát để client chọn JWT hay opaque không?**

OAuth core không định nghĩa một tham số phổ quát như vậy; AS có thể có extension nhưng nên chọn qua server-side registration policy.

**12. Vì sao phải giữ audience khi chuyển format?**

Audience xác định resource intended recipient; token đúng scope nhưng sai resource vẫn phải bị từ chối.

**13. Scope có thay thế tenant/object ACL không?**

Không. Scope biểu diễn action permission; tenant membership/owner/object ACL quyết định quyền trên dữ liệu cụ thể.

**14. Role có tự tương đương scope không?**

Không. ROLE_ADMIN và SCOPE_orders:write có semantics khác; mapping cần explicit policy và tests.

**15. Opaque introspection cần xác thực RS caller không?**

Có. Endpoint không phải public token lookup; AS cần xác thực và authorize resource-server client.

**16. AS introspection response có luôn chứa aud, iss, exp và tenant_id không?**

Không. Các field ngoài active phụ thuộc AS contract/profile; RS phải yêu cầu và validate metadata cần thiết.

**17. Cache positive response phải giới hạn bởi gì?**

Configured TTL, token exp và revoke/policy freshness deadline; cache key phải gắn đúng AS/resource/tenant/policy context.

**18. Có cache timeout thành inactive được không?**

Không. Timeout là unknown, không phải verified inactive; negative cache chỉ áp dụng cho kết quả inactive đã xác minh theo policy.

**19. Rollback sau khi client nhận opaque token có đơn giản bật JWT decoder lại không?**

Không. Opaque token không parse thành JWT; cần giữ compatible introspection path hoặc có reauth/issuance plan.

**20. Có nên forward Orders token sang Billing không?**

Chỉ nếu audience/resource/delegation contract cho phép; thường cần token exchange hoặc token đúng downstream audience.

**21. Client có nên decode opaque access token để lấy user profile không?**

Không. Dùng ID token/UserInfo/profile API theo OIDC/application contract; server vẫn quyết định authorization.

**22. Gateway và service mesh có cần migration không?**

Có nếu chúng đang verify JWT hoặc đọc claims. Inventory toàn đường request, không chỉ application RS.

**23. Shadow introspection có được thay Authentication không?**

Không. Shadow chỉ telemetry/comparison; không authorize và không tạo side effects.

**24. Nếu introspection active true nhưng audience sai?**

Deny ở resource policy; không tính là token hợp lệ cho RS đó.

**25. Khi nào dừng phát JWT legacy?**

Sau khi AS/RS/clients/consumers sẵn sàng, canary gates đạt, rollback đã thử và contract được phê duyệt.

**26. Khi nào gỡ JWT decoder/JWKS?**

Sau khi không còn valid legacy JWT hoặc consumer nào cần; kiểm key dùng chung cho ID token/partner/service khác.

**27. Revocation freshness đo bằng gì?**

Khoảng từ revoke effective time đến lúc từng RS mục tiêu bắt đầu deny; nên kiểm max lag theo SLO.

**28. AS outage và cache miss phải xử lý thế nào?**

Không tạo authenticated principal; fail closed, báo dependency outcome an toàn, không giả token inactive hoặc active.

**29. Vì sao load test opaque cần cold-cache và multi-RS scenarios?**

Vì AS QPS phụ thuộc cache miss, token diversity, retry và traffic aggregate; hot-cache một RS không đại diện capacity.

**30. Điều kiện migration hoàn tất là gì?**

Opaque path đúng contract, all consumers migrated, legacy issuance/acceptance được gỡ theo bằng chứng, revocation/SLO/authorization đạt, không fail-open/leak, rollback window đóng và owners xác nhận.

## Ghi nhớ

**Chuyển từ JWT sang opaque là migration trust architecture, không chỉ là thay định dạng token.** Trước tiên hãy inventory mọi consumer và claim dependency; định nghĩa issuer, audience, subject, client, scope, tenant, expiry, sender binding và revocation contract; chuẩn bị AS introspection cùng RS caller authentication; sau đó triển khai từng cohort có telemetry và rollback rõ ràng.

**JWT cũ và opaque mới có thể cùng tồn tại**, nhưng mỗi token phải đi qua trust path được cấu hình phía server. Không sniff token shape, không để client header chọn verifier, không fallback khi introspection timeout và không bỏ audience/scope/tenant/ACL. Token JWT đã phát hành có thể cần grace period; opaque token đã phát hành trong canary phải vẫn được hỗ trợ khi rollback.

**Opaque token chỉ đem lại lợi ích revocation khi cache và propagation đáp ứng security freshness.** AS active false khác HTTP 401 của RS caller, timeout/5xx/429 và malformed response. Cache chỉ chứa verified outcomes, TTL không vượt exp/revoke policy, sender proof kiểm theo request và AS outage/cache miss fail closed. Gỡ legacy path chỉ sau khi mọi consumer, gateway, mesh, partner, ID token và audit key dependency đã được xác minh.

### Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, authorization grants, refresh tokens và token endpoint.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection endpoint, active metadata, resource-server caller authorization và caching.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token transmission và error semantics.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): audience restriction, replay/token handling và security recommendations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint semantics.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access-token profile.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience selection.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegated/downstream token exchange.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-bound token requests and replay prevention.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token and UserInfo contracts.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque introspection configuration and authorities.
- [Spring Security — JWT Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT decoder, issuer/JWK and validation.
- [Spring Security — Multiple HttpSecurity Instances](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): ordered SecurityFilterChain and request matchers.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): method-level authorization and ACL policy.
- [Spring Boot — OAuth2 Resource Server Configuration](https://docs.spring.io/spring-boot/reference/security/oauth2.html): application properties and auto-configuration.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth threat mitigations and implementation guidance.

**Ghi chú kỹ thuật:** Các route, YAML properties, Java DSL, response claims và migration phases trong bài là ví dụ. Xác minh chính xác theo phiên bản Spring Security/Boot, AS implementation, OAuth client SDK, gateway/mesh và resource contract. Không có codebase-specific build/load test được chạy trong bước soạn nội dung này. Bài hoàn tất **STEP 4**; chưa thay thế **Content QA chuyên môn STEP 6**.

