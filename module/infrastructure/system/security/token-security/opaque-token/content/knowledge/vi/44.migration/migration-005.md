# Chuyển client từng bước: migration sang opaque access token an toàn

## Mục tiêu học tập

Bài **“Chuyển client từng bước”** thuộc chương **“Migration”** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** hướng dẫn chuyển đổi OAuth 2.0 clients theo từng đợt từ mô hình access token JWT sang **opaque access token**, hoặc đưa một nhóm Client mới vào mô hình opaque, trong khi hệ thống vẫn phục vụ các Client và Resource Server đang hoạt động.

Opaque access token thường được Resource Server (RS) xác minh bằng **RFC 7662 Token Introspection** tại Authorization Server (AS). Vì vậy, migration không chỉ là thay chuỗi token AS trả về. Nó ảnh hưởng đến **Client behavior, token issuance policy, Resource Server validation, AS availability/capacity, revocation semantics, caching, audience/scope enforcement, observability và rollback**.

Sau bài này, người học có thể:

- Lập inventory OAuth clients, grants, audiences, scopes, Resource Servers và dependencies trước migration.
- Phân biệt **migration client-by-client** với việc đổi token format toàn hệ thống; hiểu vì sao per-client token format là capability phụ thuộc AS/vendor, không phải quy tắc được RFC 7662 bảo đảm.
- Thiết kế giai đoạn coexistence JWT + opaque token với trusted routing và validation policy rõ ràng.
- Chuẩn bị RS hỗ trợ cả JWT local validation và opaque introspection trước khi bật Client đầu tiên.
- Chuyển Client để coi access token là Bearer credential opaque, không decode/parse claims hoặc phụ thuộc cấu trúc JWT.
- Cấu hình AS client registration, token format, issuer, audience, scope, lifetime và introspection caller authorization theo từng cohort.
- Rollout canary, pilot và production waves với metrics, security gates, capacity limits và stop conditions.
- Quản lý token cũ đã phát hành, expiry/revocation, refresh-token rotation, logout và rollback không làm yếu xác thực.
- Kiểm thử Spring Security, AS introspection, cache, fail-closed behavior, wrong audience/scope, tenant isolation và mixed-token traffic.
- Lập runbook và kế hoạch hoàn tất migration, deprecate JWT path, rotate credentials và dọn cấu hình cũ.

> **Giả định của ví dụ:** Một AS hiện phát JWT access tokens cho các OAuth clients. Team muốn chuyển từng Client sang opaque access tokens; các RS có thể nhận traffic từ cả Client đã chuyển và Client chưa chuyển. Tên Client, issuer, endpoint, metrics và YAML dưới đây là dữ liệu giả lập hoặc cấu hình minh họa. Không phải AS nào cũng hỗ trợ chọn JWT/opaque theo từng Client registration; cần xác minh capability của AS thực tế trước khi dùng chiến lược này.

## 1. “Chuyển client từng bước” nghĩa là gì?

### 1.1. Đơn vị migration là OAuth Client

Một **OAuth Client** là application/service đã đăng ký với AS và sử dụng grant phù hợp để nhận access token. Ví dụ:

- `web-storefront` dùng Authorization Code + PKCE.
- `mobile-shop` dùng Authorization Code + PKCE qua native-app redirect.
- `orders-worker` dùng Client Credentials.
- `partner-portal` là confidential Client có audience riêng.
- `legacy-batch` dùng refresh token hoặc client credentials theo hệ thống cũ.

“Chuyển từng Client” nghĩa là mỗi Client được đánh giá, cấu hình, kiểm thử và chuyển token format theo một đợt có thể quan sát/rollback. Không mặc định mọi Client cùng thay SDK, issuer, scopes hay refresh-token policy trong một lần deploy.

### 1.2. Token format không phải OAuth grant type

| Thuộc tính | Ví dụ | Ý nghĩa |
|---|---|---|
| Grant type | Authorization Code + PKCE, Client Credentials | Cách Client nhận token. |
| Access token format | JWT, opaque | Cách AS biểu diễn access token. |
| Token type | Bearer | Cách gửi credential tới Resource Server. |
| Audience | `orders-api` | Resource/token intended recipient. |
| Scope | `orders:read` | Quyền được cấp trong token. |
| Lifetime | 10 phút | Thời hạn access token. |
| Client authentication | private_key_jwt, mTLS, client secret | Cách Client xác thực với AS. |
| RS validation | JWT signature/local claims, opaque introspection | Cách RS xác minh access token. |

Một Client có thể giữ nguyên grant type, redirect URI, PKCE, scopes, audience và Client authentication trong khi thay đổi access token format. Nhưng điều này phụ thuộc AS policy và contract; migration không nên vô tình thay nhiều thuộc tính cùng lúc.

### 1.3. Client thường không cần biết token có phải JWT không

OAuth Client chuẩn nên:

- Nhận access token từ token endpoint.
- Giữ token an toàn.
- Gửi token trong `Authorization: Bearer ...`.
- Dùng `expires_in` hoặc metadata được AS cung cấp để quản lý vòng đời.
- Refresh/reacquire token theo grant contract.
- Không parse access token để quyết định authorization.

Nếu Client đang decode JWT access token để đọc `sub`, `scope`, `aud`, `roles` hoặc `exp`, đó là **coupling cần loại bỏ**. Thông tin UI/business cần dùng nên đến từ OIDC ID token (đúng mục đích), UserInfo hoặc API đã được authorize, không phụ thuộc claims nội bộ của access token.

### 1.4. Các bên cần phối hợp

| Bên | Trách nhiệm |
|---|---|
| OAuth Client team | Không phụ thuộc token string format; token storage/refresh/rotation an toàn. |
| Authorization Server team | Issuance policy, token store, introspection endpoint, client registration, revoke. |
| Resource Server team | Hỗ trợ validation coexistence, introspection, audience/scope/tenant checks. |
| Platform/SRE | AS capacity, connection pool, cache, rollout, dashboards, alerts, rollback. |
| Security/IAM | Threat model, caller auth, token lifetime, revocation SLO, sign-off. |
| Product/partner owners | Test user journeys, partner integrations và migration windows. |

## 2. Kiến trúc trước, trong và sau migration

### 2.1. Trước migration: JWT local validation

~~~mermaid
flowchart LR
    C["OAuth Client"] --> AS["Authorization Server"]
    AS -->|"JWT access token"| C
    C -->|"Bearer JWT"| RS["Resource Server"]
    RS --> J["JWT decoder: signature, issuer, exp, aud"]
    J --> API["Protected API"]
~~~

RS có thể kiểm chữ ký JWT bằng public key/JWKS và kiểm các claims đã cấu hình. Không cần gọi AS cho mỗi request, nhưng việc revoke sớm có thể khó phản ánh nếu RS chỉ kiểm chữ ký/expiry và không có revocation mechanism khác.

### 2.2. Trong migration: coexistence

~~~mermaid
flowchart TD
    C1["Client cohort A: opaque"] --> AS["Authorization Server"]
    C2["Client cohort B: JWT"] --> AS
    AS --> C1
    AS --> C2
    C1 --> RS["Resource Server"]
    C2 --> RS
    RS --> R{"Trusted token validation policy"}
    R -->|"Configured JWT issuer/resource"| J["JWT validation"]
    R -->|"Configured opaque issuer/client context"| O["RFC 7662 introspection"]
    J --> P["Common issuer/audience/scope/tenant policy"]
    O --> P
    P --> API["Protected API"]
~~~

Sơ đồ mô tả **policy routing được cấu hình tin cậy**. Không được lấy một token chưa xác minh, decode tùy ý rồi coi nội dung `iss`/`aud` là nguồn tin để quyết định bỏ qua validator.

### 2.3. Sau migration: opaque path là chuẩn

~~~mermaid
flowchart LR
    C["Migrated OAuth Clients"] --> AS["Authorization Server"]
    AS -->|"Opaque access tokens"| C
    C -->|"Bearer opaque"| RS["Resource Server"]
    RS --> CACHE{"Approved introspection cache"}
    CACHE -->|"Fresh hit"| V["Token + resource policy"]
    CACHE -->|"Miss / expired"| I["RFC 7662 introspection"]
    I --> AS
    AS --> I
    I --> V
    V --> API["Protected API"]
~~~

JWT path chỉ được gỡ khi không còn legitimate JWT tokens/clients, mọi downstream consumer đã được chuyển, expiry/revocation window kết thúc và rollback plan không còn cần giữ path cũ.

## 3. Phạm vi chuẩn và những gì phụ thuộc Authorization Server

### 3.1. Những tiêu chuẩn liên quan

- **RFC 6749** định nghĩa OAuth 2.0 authorization framework và token endpoint/grants.
- **RFC 6750** mô tả cách sử dụng Bearer access token trong HTTP.
- **RFC 7662** định nghĩa token introspection protocol và Boolean `active` response.
- **RFC 7009** định nghĩa token revocation endpoint.
- **RFC 8414** mô tả AS metadata discovery.
- **RFC 8707** mô tả resource indicators cho audience/resource targeting.
- **RFC 8705** mô tả mutual TLS và certificate-bound access tokens.
- **RFC 9449** mô tả DPoP proof-of-possession.
- **RFC 9700** đưa ra OAuth 2.0 Security Best Current Practice.

Các RFC này **không** bảo đảm mọi AS có setting “JWT/opaque theo Client ID”, cũng không định nghĩa một API chung để đổi token format của từng Client. Đây thường là capability/configuration riêng của AS hoặc một kiến trúc dùng issuer/realm/authorization server tách biệt.

### 3.2. Câu hỏi bắt buộc với AS vendor/team

1. AS có hỗ trợ token format per client registration không?
2. Setting đó áp dụng cho access token, refresh token hay cả hai?
3. Có thể chọn per resource/audience/grant/client combination không?
4. Format được chọn tại thời điểm issue hay introspection?
5. Có thể chạy JWT và opaque cùng lúc trên một issuer không?
6. Introspection endpoint có hỗ trợ caller authentication method hiện dùng (mTLS/private_key_jwt/client secret)?
7. Introspection metadata có đủ `iss`/`aud`/`scope`/`exp`/tenant context theo RS contract không?
8. Token revocation có hiệu lực với token opaque và JWT đã phát hành như thế nào?
9. Có thể revoke token theo Client/grant/session/family không?
10. Có test/staging environment và capacity limit cho rollout?
11. AS có hỗ trợ key/versioned policy rollback không?
12. Việc đổi format có ảnh hưởng refresh token rotation hoặc existing sessions không?

Nếu AS không hỗ trợ per-client token format, **không tự giả định** có thể đổi một registration. Các lựa chọn kiến trúc có thể gồm tách issuer/realm/AS, dùng migration cohort qua Client registration mới hoặc chuyển toàn bộ một isolated resource boundary sau khi chuẩn bị; quyết định cần được AS/security owners phê duyệt.

## 4. Nguyên tắc migration an toàn

### 4.1. Resource Server sẵn sàng trước khi Client chuyển

Trình tự an toàn về phụ thuộc:

1. Xác minh AS opaque issuance/introspection capability.
2. Triển khai và test RS validator/cache/policy support.
3. Đo AS capacity và revoke SLO.
4. Triển khai Client changes (nếu Client có token parsing/storage coupling).
5. Chuyển một Client canary.
6. Quan sát security/performance gates.
7. Mở rộng cohort theo kế hoạch.

Nếu chuyển Client trước khi RS có opaque support, request có thể fail toàn bộ. Nếu bật opaque issuance trước khi AS introspection/capacity sẵn sàng, các RS có thể không xác minh được token.

### 4.2. Không thay nhiều biến cùng lúc

Mỗi Client wave nên giữ ổn định hoặc ghi rõ thay đổi riêng:

- Grant type.
- Scopes/consent.
- Audience/resource indicator.
- Access token lifetime.
- Refresh token lifetime/rotation.
- Client authentication method.
- Redirect URIs/CORS.
- RS route and tenant policy.
- Token format.

Nếu đồng thời đổi token format, audience, scope và refresh behavior, khi lỗi xảy ra sẽ khó phân biệt nguyên nhân.

### 4.3. Fail closed khi không xác minh được

- Opaque token introspection cache miss + AS unavailable: không tạo principal.
- Cached positive entry hết TTL hoặc quá `exp`: không dùng.
- AS HTTP 401 caller khác HTTP 200 `active:false`.
- Malformed response/timeout/5xx không được biến thành `active:true`.
- Không fallback sang JWT decoder chỉ vì opaque introspection lỗi.
- Không dùng `permitAll`, default principal hoặc stale authorization để cứu rollout.

### 4.4. Giữ semantics authorization nhất quán

JWT và opaque token cùng một Client phải có cùng intended authorization contract: issuer, audience, scopes, tenant, subject/client identity, expiry và sender constraints. Nếu format switch vô tình cấp thêm scope hoặc đổi audience, migration trở thành privilege change; cần security review riêng.

### 4.5. Mỗi Client wave phải có stop condition

Không mở cohort tiếp theo nếu:

- Authentication/authorization regressions vượt ngưỡng.
- Wrong audience/scope/tenant tests fail.
- AS introspection p95/error rate vượt budget.
- Revocation detection lag vi phạm SLO.
- Client refresh/login storm hoặc AS DB saturation.
- Token/secret bị lộ qua logs/traces.
- Rollback path chưa được test.

## 5. Inventory trước khi chuyển Client

### 5.1. Lập danh sách Client và dependency

| Thuộc tính | Cần thu thập | Tại sao |
|---|---|---|
| Client ID / owner | Stable ID và team sở hữu | Điều phối wave, alert và rollback. |
| App type | Browser/BFF/mobile/workload/partner | Token handling và deployment cadence. |
| Grant type | Authorization Code + PKCE, Client Credentials… | Luồng issue/refresh khác nhau. |
| Token consumer | RS/API/gateway/services | Tất cả consumers phải hỗ trợ format mới. |
| Audiences | Danh sách resources | Ngăn token cross-resource. |
| Scopes | Allowed/required scopes | Authorization parity. |
| Lifetime | Access/refresh token policy | Expiry/revoke/rollback windows. |
| Client auth | public/confidential, mTLS/private_key_jwt… | AS registration/introspection boundary. |
| JWT coupling | Decode claims, parse prefix, library assumptions | Cần refactor trước switch. |
| Traffic profile | Average/peak RPS, cacheability | AS capacity planning. |
| Risk tier | Read-only, PII, financial/admin | Chọn pilot và rollout speed. |
| Region/tenant | Deployment and data boundary | Coexistence routing/isolation. |
| Rollback owner | Named team/on-call | Khả năng phục hồi. |

### 5.2. Phân nhóm migration risk

| Cohort | Ví dụ | Khuyến nghị |
|---|---|---|
| Low risk | Internal read-only workload, một RS, low traffic | Pilot sớm sau tests. |
| Medium risk | BFF/browser app, nhiều APIs, refresh sessions | Pilot sau client compatibility và RS canary. |
| High risk | Payment/admin/PII, multi-tenant, partner APIs | Threat-model review, isolated canary, revoke/DR tests. |
| Unknown | Owner không rõ, undocumented token parsing | Không chuyển cho tới khi có inventory/owner. |

### 5.3. Phát hiện JWT coupling

Tìm trong Client code và shared libraries các patterns:

- Decode access token để lấy role/tenant/user.
- Split JWT theo dấu chấm hoặc base64-decode payload.
- Kiểm tra `alg`/header hoặc claim ở Client.
- Dựa vào `exp` lấy từ JWT thay vì `expires_in`/trusted metadata.
- So sánh token prefix/length/format.
- Dùng JWT parser để “validate” access token phía Client.
- Log token payload/claims.
- Chuyển access token vào analytics/URL.
- Giả định token format khi lưu trong DB/cookie/schema.

Refactor để Client coi access token là **opaque credential**. OIDC ID token vẫn là JWT trong nhiều hệ thống; không xóa logic xác minh ID token nhầm với access token.

### 5.4. Dependency graph phải bao gồm machine-to-machine clients

Một Client có thể được gọi gián tiếp bởi cron, queue consumer, batch workers, integration partner hoặc service-to-service jobs. Migration inventory không chỉ lấy từ browser app registrations. Dùng AS audit/registration catalog và telemetry tổng hợp có quyền; không tạo dashboard per-token.

## 6. Chuẩn bị Authorization Server cho per-client rollout

### 6.1. Client registration và format policy

Ví dụ cấu hình **giả lập**, không phải chuẩn YAML của OAuth/AS:

~~~yaml
clients:
  orders-worker:
    grant_types:
      - client_credentials
    access_token_format: opaque
    audiences:
      - orders-api
    scopes:
      - orders:read
      - orders:write
    access_token_ttl_seconds: 600

  legacy-reporting:
    grant_types:
      - client_credentials
    access_token_format: jwt
    audiences:
      - reporting-api
    scopes:
      - reports:read
    access_token_ttl_seconds: 600
~~~

Cấu hình trên chỉ hợp lệ nếu AS thực tế hỗ trợ per-client format selection. Không tự thêm field `access_token_format` vào một product config không hỗ trợ; cần mapping tới vendor-specific setting/extension được xác minh.

### 6.2. Per-client format selection có thể không tồn tại

Nếu AS chỉ hỗ trợ global token format:

- Không thể an toàn giả định registration A phát opaque trong khi B vẫn phát JWT.
- Có thể tách issuer/realm hoặc AS instance, nhưng phải quản lý signing keys, issuer trust, audience, discovery metadata, client registrations và revocation.
- Có thể chuyển theo resource boundary hoặc isolated API domain thay vì theo từng Client, nếu đó là đơn vị có thể coexist.
- Có thể dùng AS migration feature/tenant routing nếu vendor hỗ trợ rõ.
- Không tự xây token format switch bằng cách sửa token sau khi AS phát.

### 6.3. Introspection caller riêng với OAuth Client

RS là caller của introspection endpoint và cần credential phù hợp. **OAuth Client lấy access token không mặc định là introspection caller**. Thiết kế:

- Dedicated RS introspection client registration hoặc approved auth method.
- Least privilege: chỉ introspect tokens thuộc issuer/resource/policy scope cần thiết.
- mTLS/private_key_jwt hoặc client authentication method được AS hỗ trợ.
- Secret/cert rotation và expiry monitoring.
- Không gửi introspection caller secret tới browser/mobile app.
- Không dùng token của end-user làm credential để gọi introspection.
- Rate limit/bulkhead theo AS contract, không lộ token trong logs.

### 6.4. Metadata contract phải thống nhất

RS cần biết AS response profile có thể cung cấp:

~~~json
{
  "active": true,
  "iss": "https://issuer.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read orders:write",
  "client_id": "orders-worker",
  "exp": 1893492600
}
~~~

Ví dụ này có fields minh họa; RFC 7662 yêu cầu `active`, các metadata khác tùy AS/profile. Xác định kiểu dữ liệu, optionality, clock skew, multiple audiences, scope serialization, tenant binding, sender constraints và error semantics trước khi bật cohort.

### 6.5. Issuer separation và trust configuration

Nếu migration dùng issuer/realm mới, RS phải trust issuer chính xác qua cấu hình. Không chấp nhận issuer do Client tự gửi trong header; không tự động trust mọi issuer discovery URL. Pin/allowlist metadata endpoint, TLS, signing keys (với JWT path), introspection endpoint và caller auth theo security policy.

## 7. Chuẩn bị Resource Server hỗ trợ coexistence

### 7.1. RS cần hai validation paths có policy rõ

Trong giai đoạn coexistence, RS có thể cần:

- JWT decoder: kiểm chữ ký, trusted issuer, exp/nbf/iat theo policy, audience và các claims.
- Opaque introspector: gọi AS qua RFC 7662, kiểm Boolean active và metadata profile.
- Common authorization layer: áp dụng scope, audience/resource, tenant, sender binding và domain/object policy nhất quán.

Không copy policy riêng cho hai validator rồi để chúng dần khác nhau. Cần test **authorization parity**: cùng một permission set, JWT và opaque token phải cho quyết định tương đương trên cùng resource/action.

### 7.2. Routing JWT hay opaque: phải có tín hiệu đáng tin

Các lựa chọn ưu tiên:

1. **Tách issuer/realm/resource boundary:** cấu hình RS biết issuer nào phát format nào.
2. **Tách route/API boundary trong migration:** các endpoints/hostnames được cấu hình validator riêng khi sản phẩm cho phép.
3. **AS introspection cho cả token formats trong transition:** chỉ nếu AS hỗ trợ và policy được thiết kế; khi đó legacy JWT cũng có thể đi qua introspection trong giai đoạn này.
4. **Disjoint token syntax theo AS contract:** ví dụ opaque handles có grammar riêng và JWT có compact serialization. Dùng grammar chỉ để chọn validator, không coi đó là bằng chứng token hợp lệ; phải có contract đảm bảo không overlap.

Nếu JWT và opaque token cùng issuer/audience, cùng endpoint, không có trusted discriminator, **không có routing tự động phổ quát**. Thiết kế lại boundary/issuer hoặc dùng một validation path mà AS hỗ trợ cho cả hai.

### 7.3. Không fallback validator khi validation đầu tiên thất bại

Anti-pattern:

~~~text
try JWT signature validation
if it fails:
    try opaque introspection
if that fails:
    allow cached identity
~~~

Kẻ tấn công có thể lợi dụng format confusion, parser errors hoặc dependency failure để tìm validator yếu hơn. Một token được route vào JWT path mà signature sai phải **reject**, không thử opaque path như fallback; một token route opaque mà AS timeout cũng phải fail closed, không thử JWT decode để tạo principal.

### 7.4. JWT-looking bytes không phải trust signal

Có thể parse JWT header/payload mà chưa xác minh chữ ký. Claims `iss`, `aud`, `sub` từ payload chưa verify **không đáng tin** để cấp issuer/tenant/validator. Nếu dùng token shape như một routing hint, phải giới hạn nó ở việc chọn decoder; sau đó validator đầy đủ vẫn bắt buộc, không fallback.

### 7.5. Spring Security: hai chain theo route đã cấu hình

Ví dụ cấu hình khái niệm khi API boundary tách biệt:

~~~java
@Bean
@Order(1)
SecurityFilterChain opaqueApi(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector) throws Exception {

    http.securityMatcher("/opaque-api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/opaque-api/health").permitAll()
            .anyRequest().authenticated())
        .oauth2ResourceServer(resource -> resource
            .opaqueToken(opaque -> opaque.introspector(introspector)));

    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain legacyJwtApi(
        HttpSecurity http,
        JwtDecoder jwtDecoder) throws Exception {

    http.securityMatcher("/legacy-api/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .oauth2ResourceServer(resource -> resource
            .jwt(jwt -> jwt.decoder(jwtDecoder)));

    return http.build();
}
~~~

Đây là ví dụ **Servlet Spring Security** cho routes tách biệt; cần cấu hình CSRF/CORS, exception handling, stateless sessions, audience validator, request matchers và version APIs theo ứng dụng. Không thể copy hai chain này để giải quyết mixed clients trên cùng một endpoint nếu không có route discriminator đáng tin.

### 7.6. Same route, mixed formats

Nếu cùng endpoint nhận cả hai formats, một custom `AuthenticationManagerResolver<HttpServletRequest>` hoặc trusted gateway routing có thể chọn manager theo contract đã review. Resolver phải:

- Dùng thông tin trusted từ configuration/connection/route hoặc strict token grammar do AS cam kết.
- Không tin arbitrary request headers do Client tự khai.
- Không decode JWT unverified để cấp tenant/client identity.
- Không fallback sang manager thứ hai sau authentication failure.
- Emit metric `validation_path=jwt|opaque` và bounded failure classes.
- Test token confusion, malformed tokens, cross-issuer, wrong audience và outage.
- Có thể giữ một path introspection chung nếu AS introspects cả legacy JWT lẫn opaque.

### 7.7. Common authorization policy

Sau validator, map authority có cùng semantics. Ví dụ:

| Policy | JWT path | Opaque path |
|---|---|---|
| Issuer | Trusted `iss` + signature key | Trusted AS/issuer context + introspection |
| Audience | `aud` validator | AS response `aud` theo contract |
| Scope | `scope`/authorities mapping | Introspection `scope` mapping |
| Expiry | JWT `exp` | AS active state + exp freshness contract |
| Tenant | Validated claim/context | Introspection metadata hoặc trusted lookup |
| Sender constraint | DPoP/mTLS binding | DPoP/mTLS proof + token binding |
| Object access | Domain policy | Domain policy |

Nếu AS không trả audience, RS phải có binding được thiết kế rõ (ví dụ resource-specific introspection endpoint/caller policy); không giả định active:true nghĩa mọi resource server đều là audience hợp lệ.

## 8. Chuẩn bị OAuth Client: bỏ phụ thuộc cấu trúc JWT

### 8.1. Client access-token contract

Client nên xử lý access token như một chuỗi không có cấu trúc ứng dụng cần đọc:

~~~java
public final class AccessToken {
    private final String value;
    private final Instant expiresAt;

    public AccessToken(String value, Instant expiresAt) {
        this.value = value;
        this.expiresAt = expiresAt;
    }

    public String authorizationHeaderValue() {
        return "Bearer " + value;
    }

    public boolean isExpired(Clock clock) {
        return !clock.instant().isBefore(expiresAt);
    }
}
~~~

Đây là wrapper minh họa; access token phải được bảo vệ trong memory/storage, không gọi `toString()` token, không serialize ra logs và không expose vào analytics. `expiresAt` nên lấy từ `expires_in`/trusted token response metadata, không decode JWT access token.

### 8.2. Những việc cần sửa trong Client

- Xóa decode/parse access-token claims để render UI hoặc quyết định role.
- Xóa code kiểm tra số segments, prefix hoặc JWT header.
- Không tự xác minh chữ ký access token tại Client để quyết định API access.
- Giữ OIDC ID token processing theo OIDC contract; access token và ID token có mục đích khác nhau.
- Không gửi access token qua query parameters/URL; dùng Authorization header.
- Giữ token in secure storage phù hợp app type (BFF server-side, OS secure storage cho native).
- Refresh/reacquire theo AS response và refresh-token rotation semantics.
- Xử lý 401/invalid_token có bounded retry; tránh infinite refresh loop.
- Không tự đổi scopes/audience để “fix” 403 sau migration.
- Không log token trong crash reports, debug logs hoặc support bundles.

### 8.3. Refresh behavior cần kiểm tra riêng

Access token format switch không nhất thiết làm refresh token format đổi. AS có thể giữ refresh token opaque, rotate refresh token hoặc revoke family theo reuse detection. Test:

- Refresh token hiện tại còn hợp lệ khi Client chuyển sang nhận opaque access token?
- Refresh response có phát refresh token mới hay giữ nguyên?
- Client lưu atomically cặp access/refresh token mới thế nào?
- Hai requests đồng thời refresh có gây reuse detection/revoke family không?
- Client restart/crash giữa token response và secure storage update?
- Logout/revoke endpoint xử lý token mới và token cũ thế nào?
- Nếu rollback về JWT issuance, refresh token đã cấp trong opaque cohort có tiếp tục dùng được không?

Không giả định refresh token và access token luôn có cùng format.

### 8.4. Không dùng access token làm user profile

Nếu Client cần tên, avatar, locale hoặc user role để hiển thị, dùng OIDC ID token theo validation contract, UserInfo hoặc backend API. Không phụ thuộc việc access token trước đây là JWT có claims; access token dành cho authorization tới resource, không phải API user profile tự do.

### 8.5. Kiểm thử backward compatibility của Client

Client version cũ có thể còn chạy trên mobile devices hoặc partner environments. Nếu Client cũ decode access token, phát opaque token có thể làm app crash hoặc logout. Cần:

- Minimum supported app version và forced/soft upgrade policy.
- Server-side cohort mapping không dựa vào Client tự khai.
- Telemetry theo app version đã xác minh.
- Partner certification/test window.
- Session migration/reauth plan cho clients không update được.
- Sunset date và communication owner.

## 9. Chuẩn bị introspection capacity trước khi bật cohort

### 9.1. Tải AS thay đổi khi RS chuyển từ local JWT validation

JWT local validation có thể không gọi AS mỗi request. Opaque introspection có thể tạo thêm AS HTTP traffic, dù cache giảm số calls:

~~~text
RS requests/sec = 20,000
Positive cache hit ratio = 95%
Approx cache misses/sec = 1,000
AS local cache hit ratio = 60%
Approx token-store lookups/sec = 400
~~~

Đây là phép tính minh họa; miss patterns, token cardinality, TTL, pods/regions và cache key design làm tỷ lệ thực khác. Capacity planning phải đo cả **RS→AS calls** và **AS→token-store reads**.

### 9.2. Ước lượng load theo Client cohort

Một cohort có 100 requests/sec nhưng mỗi request dùng token mới có thể gây nhiều introspection hơn một cohort 10.000 requests/sec dùng một token stable với cache. Cần đo:

- Protected API requests/sec theo Client class/resource (low-cardinality).
- Distinct token churn estimate qua safe aggregate, không metric per-token.
- Cache hit/miss/expired/bypass.
- AS introspection attempts/operations và retries.
- Token-store lookup reads/sec.
- AS DB pool, p95/p99, error rate, replica lag.
- Revocation SLO và cache entry age.

### 9.3. Cache TTL là security/performance trade-off

- TTL dài: giảm AS/DB load nhưng có thể tăng revoke detection lag.
- TTL ngắn: tăng fresh checks, AS capacity/latency pressure.
- Token exp: absolute bound; cache không được kéo dài quá exp.
- Revoke events: có thể rút ngắn invalidation lag nếu propagation tin cậy.
- Negative cache: chỉ cache kết quả inactive hợp lệ với TTL bounded; không cache timeout/caller 401/5xx như inactive.
- Cache key: issuer, RS caller/trust context, resource/audience/tenant policy context theo contract.
- L1/L2 promotion: không reset absolute freshness.

Không chọn TTL chỉ để đạt hit ratio đẹp; phải đáp ứng revocation SLO.

### 9.4. Capacity gates trước rollout

Một ví dụ gates (threshold thực phải lấy từ baseline/SLO):

| Tín hiệu | Gate minh họa |
|---|---|
| AS introspection p95/p99 | Trong latency budget đã phê duyệt. |
| AS technical error ratio | Không tăng vượt error budget. |
| DB pool pending/timeouts | Không tăng liên tục, còn headroom. |
| Cache hit ratio | Đạt expected range nhưng không vượt security freshness. |
| Revocation detection | Trong SLO cho mọi RS/region. |
| AS CPU/DB IOPS/connection use | Có peak headroom cho next cohort. |
| RS authz denials | Không có bất thường sai audience/scope/tenant. |
| Client refresh/login errors | Không tạo refresh storm hoặc session loss. |

### 9.5. Load test phải phản ánh token reuse và burst

Chạy các profile:

- Nhiều requests cùng token (hot cache).
- Mỗi request token khác nhau (cold/high cardinality).
- Token rotation/expiry burst.
- RS pods restart (cold L1 caches).
- AS cache cold start.
- DB read replica failover.
- Revocation event burst.
- Negative token flood.
- AS 429/503/timeout và recovery stampede.
- Multi-region traffic shift.

Đo p95/p99, connection pool pending, queue, cache hit/miss, store reads và revoke latency. Không chỉ đo throughput ở happy path.

## 10. Lập kế hoạch rollout theo từng Client

### 10.1. Các phase đề xuất

~~~mermaid
flowchart TD
    A["0. Inventory and AS capability"] --> B["1. RS dual-validation ready"]
    B --> C["2. Non-production end-to-end"]
    C --> D["3. Internal low-risk canary"]
    D --> E{"Security and capacity gates pass?"}
    E -->|"No"| F["Stop, investigate, rollback cohort"]
    F --> D
    E -->|"Yes"| G["4. Small production cohort"]
    G --> H{"Stable through token lifetime?"}
    H -->|"No"| F
    H -->|"Yes"| I["5. Expand client waves"]
    I --> J["6. Freeze new JWT issuance"]
    J --> K["7. Drain old JWT tokens/sessions"]
    K --> L["8. Remove legacy JWT path"]
~~~

### 10.2. Phase 0 — inventory và AS capability

Deliverables:

- Client/resource inventory có owner.
- AS vendor capability per-client format được xác minh.
- Token issuance/introspection/revoke contract.
- Token lifetime và refresh semantics.
- RS list/traffic mapping.
- Security threat model, data classification và SLO.
- Rollback/stop criteria và communications plan.

Không bật flag opaque ở production chỉ dựa một demo token endpoint.

### 10.3. Phase 1 — RS dual-validation ready

- Triển khai opaque introspector với authenticated AS caller.
- Configure issuer/endpoint allowlist, TLS, timeouts, bounded retry.
- Audience/scope/tenant mapping và authorization parity.
- Cache policy TTL/exp/negative-cache.
- Technical error mapping và fail-closed.
- Metrics/traces redaction, dashboards và alerts.
- Test JWT path không bị ảnh hưởng; test opaque path từ AS stub tới protected endpoint.
- Canary RS pods/route trước khi đổi token issuance.

### 10.4. Phase 2 — non-production end-to-end

Dùng test Client riêng, test data không nhạy cảm:

1. AS phát opaque token cho đúng registration (nếu per-client capability có).
2. Client gửi Bearer tới RS.
3. RS introspects đúng AS/issuer.
4. RS xác minh audience/scope/tenant.
5. Test expired/revoked token.
6. Test AS caller 401, DB timeout, AS 503.
7. Test cache TTL/revoke lag.
8. Test JWT Client hiện hữu vẫn hoạt động.
9. Test no-Bearer/invalid token và absence of business side effects.
10. Test rollback về token issuance policy cũ.

### 10.5. Phase 3 — internal low-risk canary

Chọn Client nội bộ, read-only, owner sẵn sàng, traffic thấp và một RS đầu tiên. Tỷ lệ canary nên theo **Client registrations hoặc isolated traffic cohort**, không random flip token format cho cùng Client nếu điều đó làm refresh/session behavior không xác định.

Quan sát ít nhất qua chu kỳ token lifetime/refresh phù hợp, và có giờ cao điểm nếu traffic patterns khác. Không mở cohort tiếp theo chỉ vì smoke test 5 phút thành công.

### 10.6. Phase 4 — small production cohort

Chuyển một hoặc vài Client đã có rollback owner:

- Update AS registration/feature flag theo approved config.
- Client nhận opaque token mới khi token cũ hết/refresh/re-auth theo policy.
- Theo dõi mixed-token traffic trên RS.
- Giữ audience/scopes/lifetime ổn định để so sánh.
- Kiểm revocation, refresh rotation, logout và multi-region.
- Ghi wave start/end, Client config version và AS policy revision.

### 10.7. Phase 5 — mở rộng theo risk tiers

Mở wave kế tiếp chỉ khi wave trước qua gates. Một thứ tự tham khảo:

1. Internal read-only workloads.
2. Internal service-to-service Clients có owner rõ.
3. BFF/web applications.
4. Native/mobile applications sau update coverage.
5. Partner/external integrations.
6. High-risk payment/admin/PII Clients cuối cùng với threat review riêng.

Đây không phải thứ tự bắt buộc; traffic, data sensitivity, release cadence và AS support quyết định.

### 10.8. Phase 6–8 — freeze, drain và remove JWT

- Chặn **new JWT issuance** cho cohorts đã hoàn tất, theo AS policy.
- Xác định JWT access tokens đã phát hành còn hiệu lực bao lâu.
- Đợi hết lifetime/refresh session hoặc revoke theo approved plan.
- Xác minh không còn JWT traffic hợp lệ tại mọi RS/region/partner.
- Gỡ JWT decoder/JWKS dependency chỉ sau khi owner xác nhận không còn consumer.
- Xóa legacy secrets/keys/config sau change review; giữ audit evidence theo retention.
- Update runbooks, incident response và support docs.

### 10.9. Ví dụ rollout schedule

| Wave | Client class | Scope | Promotion gate |
|---|---|---|---|
| W0 | Internal test client | Non-production | Full integration suite. |
| W1 | Read-only worker | Một RS | Stable through expiry/revoke tests. |
| W2 | Internal BFF | Một region | AS capacity + user journey parity. |
| W3 | Mobile cohort | Versioned app cohort | Upgrade coverage + refresh success. |
| W4 | Partner client | Một partner | Contract test/sign-off. |
| W5 | High-risk service | Isolated canary | Security review + revoke/DR gates. |
| W6 | Remaining clients | Phased waves | No legacy JWT usage, rollback window closed. |

Không lấy tỷ lệ % traffic làm bằng chứng đủ nếu một Client low-volume nhưng high-privilege chưa chuyển.

## 11. Migration state machine và feature flags theo Client

### 11.1. Trạng thái migration rõ ràng

Một Client không nên chỉ có Boolean `opaqueEnabled=true/false` nếu quy trình có nhiều gates. Có thể dùng state machine:

~~~mermaid
stateDiagram-v2
    [*] --> INVENTORIED
    INVENTORIED --> CLIENT_READY
    CLIENT_READY --> RS_READY
    RS_READY --> NONPROD_VERIFIED
    NONPROD_VERIFIED --> CANARY
    CANARY --> OPAQUE_ENABLED: Gates pass
    CANARY --> ROLLBACK: Gate fail
    OPAQUE_ENABLED --> STABLE
    STABLE --> JWT_ISSUANCE_DISABLED
    JWT_ISSUANCE_DISABLED --> DRAINING
    DRAINING --> COMPLETE
    OPAQUE_ENABLED --> ROLLBACK: Incident
    STABLE --> ROLLBACK: Incident
    ROLLBACK --> STABLE: Recovered and re-approved
~~~

State machine là **migration governance model**; không phải OAuth standard. Mỗi transition cần owner, evidence, timestamp, configuration version và approval phù hợp risk tier.

### 11.2. Migration ledger ví dụ

~~~yaml
migration:
  client_id: orders-worker
  owner: orders-platform
  wave: W1
  source_format: jwt
  target_format: opaque
  state: CANARY
  issuer_profile: auth-prod-primary
  resource_servers:
    - orders-api
  audience:
    - orders-api
  policy_version: 17
  started_at: "2026-12-05T08:00:00Z"
  rollback_owner: identity-oncall
~~~

Đây là schema **quản lý rollout minh họa**, không phải AS config chuẩn. Không lưu Client secret, token, HMAC key hoặc PII trong migration ledger.

### 11.3. Feature flag nên có scope rõ

Một feature flag có thể được xác định theo:

- AS environment/issuer.
- Client registration đã xác thực.
- Grant type nếu AS hỗ trợ.
- Audience/resource nếu AS hỗ trợ.
- Effective time/config revision.
- Allowed target format.
- Rollback/disable owner.

Không cho Client tự gửi header `X-Token-Format: opaque` rồi AS tin header đó để thay issuance policy. Policy thuộc AS registration/config đã được bảo vệ.

### 11.4. Config changes phải audit và versioned

Mỗi lần đổi:

1. Ghi Client ID/registration reference (không secret).
2. Ghi old/new token format và policy revision.
3. Ghi approver, change ticket, start/end.
4. Ghi AS nodes/regions đã nhận config.
5. Test issue + introspect trước khi mở traffic.
6. Ghi rollback revision và điều kiện kích hoạt.
7. Kiểm config drift giữa regions.

Một pod cũ dùng policy JWT, pod mới dùng opaque cho cùng Client có thể phát mixed tokens bất ngờ; RS cần hỗ trợ và observability phải nhận ra.

## 12. Quy trình chuyển một Client cụ thể

Ví dụ chuyển `orders-worker` từ JWT sang opaque, grant Client Credentials, audience `orders-api`.

### 12.1. Trước thay đổi

- Inventory mọi workload/cron/queue consumers dùng Client ID này.
- Xác nhận không decode JWT access token trong application/shared libraries.
- Xác nhận RS `orders-api` đã có opaque validation path.
- Test audience `orders-api` và scopes tối thiểu.
- Xác minh AS per-client format support.
- Xác minh RS introspection caller auth và AS endpoint.
- Đo baseline JWT request success, latency, token acquisition rate.
- Ghi lifetime/refresh policy và rollback owner.
- Xác nhận token cũ đã phát hành có expiry/revoke handling.

### 12.2. Chuyển AS registration

Thay format theo setting đã được AS vendor/team xác nhận. Ví dụ pseudo-operation:

~~~text
client_id = orders-worker
old access_token_format = jwt
new access_token_format = opaque
grant_type = client_credentials
audience = orders-api
scopes = orders:read, orders:write
lifetime = unchanged
effective rollout revision = 18
~~~

Không chạy câu lệnh vendor-specific chưa được xác minh. Nếu AS không hỗ trợ per-client, dùng architecture boundary đã được duyệt thay vì giả vờ đổi field registration.

### 12.3. Token mới và token đang còn hiệu lực

- Token JWT đã phát hành vẫn có thể được Client/RS dùng đến exp nếu RS còn chấp nhận JWT và token chưa revoke theo policy.
- Token opaque mới phải được AS store ghi nhận và RS introspect đúng.
- Trong cùng Client session/grant, có thể xuất hiện JWT và opaque access tokens ở các thời điểm khác nhau.
- Client phải không phụ thuộc format để gửi Bearer.
- RS phải route/validate theo trusted coexistence policy.
- Không thay đổi scope/audience/lifetime nếu mục tiêu wave chỉ là format.

### 12.4. Verify trước khi mở 100%

Chạy test:

1. Lấy token mới từ Client registration.
2. Xác minh không chứa dữ liệu Client cần parse; Client không decode.
3. RS gửi introspection tới đúng AS caller/issuer.
4. AS trả active:true với audience/scope đúng.
5. RS authorize một request được phép.
6. Wrong audience/scope bị từ chối.
7. Revoke token và đo thời gian RS ngừng accept.
8. AS timeout/503 trên cache miss phải fail closed.
9. Token JWT cũ vẫn hoạt động đúng trong coexistence window.
10. Metrics/alerts phân biệt JWT validation và opaque introspection.

### 12.5. Ghi nhận wave result

Không chỉ ghi “deploy thành công”. Migration ledger nên ghi:

- Số Client instances/workloads đã chuyển (aggregate).
- Version/region coverage.
- Token issuance outcomes.
- JWT vs opaque validation traffic.
- AS introspection/cache/store performance.
- 401/403 reason distribution.
- Revocation latency test result.
- Client refresh/login errors.
- Incident/rollback count.
- Owner sign-off.

## 13. Token lifecycle trong giai đoạn coexistence

### 13.1. Cùng một Client có thể có hai access tokens formats

Ví dụ:

~~~text
T0: orders-worker receives JWT access token J1.
T1: AS registration switches to opaque.
T2: refresh/reacquire issues opaque access token O1.
T3: old J1 still within exp and used by another worker instance.
T4: O1 is revoked; J1 may still be active under its own policy.
T5: J1 expires; only O1/opaque path remains.
~~~

Không giả định đổi setting làm các JWT đã phát hành biến thành opaque hoặc bị revoke tự động.

### 13.2. Refresh token format độc lập

Refresh token có thể tiếp tục là opaque credential dù access token thay đổi format. Khi refresh, AS có thể:

- Giữ refresh token và chỉ cấp access token mới.
- Rotate refresh token theo policy.
- Revoke refresh token family khi reuse detected.
- Thay access-token format theo registration/policy mới.
- Từ chối refresh token cũ nếu migration/revocation policy yêu cầu reauthentication.

Client phải xử lý response atomicity và rotation đúng contract. Không lưu cặp mới dở dang hoặc retry token cũ vô hạn.

### 13.3. JWT revocation trong coexistence

JWT local validation chỉ kiểm chữ ký/claims không tự biết token vừa bị revoke. Nếu legacy JWT cần revoke sớm, AS/RS phải có mechanism tương ứng: introspection, denylist, short lifetime, grant/session checks hoặc cách khác được thiết kế. Không nói “AS revoke thành công nên mọi RS JWT decoder sẽ reject ngay”.

### 13.4. Logout và session semantics

Logout có thể bao gồm:

- Xóa Client local token storage.
- Revoke refresh token/session/grant theo AS contract.
- Revoke access token nếu endpoint/policy hỗ trợ.
- Invalidate BFF/server-side session.
- RS cache invalidation nếu có event integration.
- End-session/OIDC logout nếu cần.

Không nhầm xóa token khỏi browser storage với revoke token tại AS; cũng không hứa logout đồng thời trên mọi RS khi cache chưa được invalidated.

### 13.5. Token lifetime trong migration

Giữ access token lifetime ổn định giúp so sánh. Nếu cần rút ngắn JWT lifetime trước drain, đây là một policy change có thể gây tăng refresh traffic; capacity plan và Client session behavior phải được test. Opaque token TTL cũng phải đáp ứng business UX và revocation freshness; lifetime dài không thể được bù bằng cache vô hạn.

## 14. Rollback: dừng issuance khác với vô hiệu hóa validation

### 14.1. Rollback không phải một nút duy nhất

Có ít nhất ba việc riêng:

1. **Stop new opaque issuance** cho Client cohort.
2. **Restore previous issuance policy** (nếu AS hỗ trợ JWT issuance).
3. **Continue accepting already-issued opaque tokens** cho tới khi hết exp/revoke hoặc có plan an toàn.

Nếu tắt opaque validator ngay sau khi rollback issuance, mọi opaque access tokens còn sống sẽ bị từ chối, có thể gây outage cho workers đang chạy.

### 14.2. Rollback decision tree

~~~mermaid
flowchart TD
    A["Opaque cohort incident"] --> B{"Security bypass or wrong authorization?"}
    B -->|"Yes"| C["Contain: stop cohort, deny affected tokens, revoke as needed"]
    B -->|"No"| D{"AS introspection dependency unhealthy?"}
    D -->|"Yes"| E["Stop new opaque issuance; protect AS; use only fresh approved cache"]
    D -->|"No"| F["Investigate Client compatibility/config"]
    E --> G["Restore prior issuance if supported"]
    F --> G
    C --> H["Keep validation strict; revoke affected credentials"]
    G --> I["Keep opaque validator until old opaque tokens expire/revoke"]
    I --> J["Verify JWT and opaque cohorts, then recover"]
    H --> J
~~~

### 14.3. Rollback checklist

- Stop new opaque issuance theo Client registration/policy đã audit.
- Restore JWT issuance chỉ khi AS và security owners xác nhận.
- Giữ RS dual-validation cho đến khi opaque tokens hết hạn/revoke.
- Không cho JWT decoder xử lý opaque tokens hoặc ngược lại qua fallback.
- Đảm bảo token cũ JWT vẫn theo policy hiện tại, bao gồm revoke semantics.
- Theo dõi Client refresh/session behavior và AS issuance load.
- Nếu AS outage là nguyên nhân, rollback issuance không tự khôi phục introspection cho tokens đang sống.
- Revoke compromised tokens nếu có security impact.
- Xác nhận cache invalidation, audience/scope/tenant policy.
- Ghi rollback revision, owner, timestamps và stop condition.

### 14.4. Khi nào rollback có thể gây thêm rủi ro?

- AS global format setting ảnh hưởng tất cả Clients, không chỉ cohort.
- Client refresh token rotation đã chuyển state.
- JWT signing key đã rotate/decommission.
- JWT lifetime ngắn nhưng Client offline chưa refresh.
- Opaque tokens còn active và RS path bị gỡ.
- Old JWT revocation chưa lan tới RS.
- Issuer/realm mới đang dùng cho những Clients khác.
- Rollback tạo mixed format không có trusted routing.

Nếu rollback không an toàn, có thể cần **contain/stop traffic của Client bị ảnh hưởng**, targeted revoke và reauthentication theo incident plan thay vì bật validator yếu.

### 14.5. Giữ compatibility window có chủ đích

Coexistence window cần có expiry/maximum date, owner và metric để biết khi nào kết thúc. Không giữ JWT path vô hạn “phòng khi cần” vì tăng attack surface, config complexity và key management. Nhưng cũng không gỡ sớm trước khi mọi legacy tokens/sessions đã drain.

## 15. Observability cho từng Client wave

### 15.1. Tách traffic theo validation path

Metrics gợi ý (custom names):

| Metric | Loại | Ý nghĩa |
|---|---|---|
| `oauth_migration_token_validation_total` | Counter | Validation outcomes theo `path=jwt|opaque`, result enum. |
| `oauth_migration_client_wave_requests_total` | Counter | Requests theo cohort label đã duyệt. |
| `oauth_opaque_introspection_operations_total` | Counter | Logical introspection operations. |
| `oauth_opaque_introspection_errors_total` | Counter | Caller auth, timeout, 429/5xx, malformed, store error. |
| `oauth_opaque_introspection_duration_seconds` | Histogram | AS introspection latency. |
| `oauth_opaque_cache_lookups_total` | Counter | Hit positive/negative, miss, expired, bypass. |
| `oauth_migration_authz_decisions_total` | Counter | Allowed/denied theo bounded reason class. |
| `oauth_migration_client_token_acquisition_total` | Counter | Token endpoint outcomes theo grant/client cohort. |
| `oauth_migration_refresh_failures_total` | Counter | Refresh/rotation failures. |
| `oauth_migration_revocation_latency_seconds` | Histogram | Revoke commit→last relevant RS reject, canary. |

Tên và dimensions là conventions minh họa, không phải metrics tiêu chuẩn của OAuth/Spring.

### 15.2. Labels và privacy

Có thể dùng dimensions hữu hạn như:

- `validation_path=jwt|opaque`.
- `client_cohort=internal_read|bff|mobile|partner|high_risk`.
- `resource_server=orders-api|payments-api` nếu catalog hữu hạn.
- `as_cluster=auth-primary|auth-region-b`.
- `outcome=accepted|rejected|dependency_error`.
- `reason=expired|wrong_audience|insufficient_scope|inactive|timeout`.

Không dùng raw access token, token fingerprint, subject/email, full client ID nếu cardinality/PII review chưa chấp thuận, dynamic tenant ID, raw exception message hoặc arbitrary issuer URL làm labels. Khi cần drill-down từng Client, dùng dashboard access-controlled hoặc migration ledger/audit query thay vì tạo series vô hạn.

### 15.3. Tỷ lệ validation path

Ví dụ PromQL nếu counter ghi một final validation outcome per request:

~~~promql
sum by (validation_path, client_cohort) (
  rate(oauth_migration_token_validation_total[5m])
)
~~~

Tỷ lệ opaque path:

~~~promql
sum by (client_cohort) (
  rate(oauth_migration_token_validation_total{validation_path="opaque"}[5m])
)
/
clamp_min(
  sum by (client_cohort) (
    rate(oauth_migration_token_validation_total[5m])
  ),
  0.000001
)
~~~

Không dùng query này để chứng minh tỷ lệ Client đã migrate nếu metric đếm **requests** chứ không phải unique Client registrations. Một Client low-traffic có thể chưa migrate dù opaque request share rất cao.

### 15.4. AS introspection active share

~~~promql
sum by (as_cluster) (
  rate(oauth_opaque_introspection_results_total{result="active"}[5m])
)
/
clamp_min(
  sum by (as_cluster) (
    rate(oauth_opaque_introspection_results_total{result=~"active|inactive"}[5m])
  ),
  0.000001
)
~~~

Đây là tỷ lệ active trong **classified AS introspection results**, không phải Client success rate, không phải opaque requests allowed rate và không phải active token inventory. HTTP caller 401/timeout/5xx không được tính là inactive.

### 15.5. Compare JWT vs opaque outcomes công bằng

Cần so cùng dimensions:

- Same Resource Server, route class và time window.
- Similar Client/grant/risk cohort.
- Same scope/audience/domain policy.
- JWT signature validation outcomes riêng.
- Opaque introspection outcomes và technical errors riêng.
- Authentication accepted/rejected chung sau validation.
- Business authorization outcomes chung sau route/domain policy.
- Latency p95/p99, dependency load và revoke freshness.

Không so “JWT validation errors” với “opaque inactive results” rồi kết luận path nào an toàn hơn; đó là outcome categories khác nhau.

### 15.6. Migration success metrics

Một Client wave chỉ được xem ổn định khi:

- Token issuance và refresh success nằm trong SLO.
- RS validation/authentication success phù hợp baseline.
- Không tăng wrong audience/scope/tenant acceptances.
- Opaque introspection technical error/latency nằm trong budget.
- DB pool/store capacity còn headroom.
- Revocation propagation đáp ứng SLO.
- Client logs/crash reports không lộ token.
- Legacy JWT traffic giảm theo expected drain curve.
- No unowned consumer/partner còn dùng format cũ.

### 15.7. Annotation và ledger correlation

Mỗi wave cần dashboard annotation với migration state, AS policy revision, Client app release, RS deployment, cache TTL, issuer/region changes. Migration ledger là nguồn quản trị tiến độ; metrics là aggregate behavior. Không suy một Client đã complete chỉ từ một label counter.

## 16. Security controls trong thời gian coexistence

### 16.1. Format confusion và downgrade

- Không fallback JWT→opaque hoặc opaque→JWT khi validation đầu tiên lỗi.
- Không tin unverified JWT claims để chọn issuer/tenant.
- Không tin Client-controlled token format header.
- Không tự động trust issuer mới chỉ vì nó xuất hiện trong token.
- Token grammar routing chỉ là hint theo AS contract, validator vẫn bắt buộc.
- Không có default principal hoặc `permitAll` khi AS timeout.
- Unknown/malformed format phải reject theo contract.

### 16.2. Audience isolation

Nếu `orders-worker` chỉ được cấp audience `orders-api`, token đó không được chấp nhận tại `payments-api`. Trong migration, không vì hai validator khác nhau mà bỏ audience check trên một path. Test cross-resource token trên cả JWT và opaque paths.

### 16.3. Scope parity và privilege drift

Một JWT token trước migration có thể chứa roles/claims do custom mapper; opaque introspection response có thể chỉ trả scopes. Mapping không tương đương nếu RS từng dựa custom role claim. Trước rollout:

1. Liệt kê quyền được cấp theo từng Client/resource.
2. Xác định claims/authorities cũ và nguồn truth.
3. Map sang AS scopes/authorities mới bằng policy được duyệt.
4. Test allow/deny parity theo route/action.
5. Security review nếu cần thêm scope để đạt behavior cũ.
6. Không cấp broad scope chỉ để tránh 403.

### 16.4. Tenant isolation

Tenant context có thể được biểu diễn trong validated claims, AS metadata hoặc trusted domain lookup. Không cho phép Client tự gửi `X-Tenant-ID` để thay tenant binding của token. Cache key/policy phải gắn tenant context; không reuse cached principal/role giữa tenants.

### 16.5. Token leakage

Opaque token vẫn là Bearer credential:

- Không log raw token tại Client, gateway, RS, AS, APM.
- Không ghi token vào query string, analytics hoặc support tickets.
- Giới hạn access tới token store, introspection logs và backups.
- HMAC fingerprint không được dùng như token-free public identifier.
- Nếu token bị lộ, revoke và đo propagation tới mọi RS.
- Kiểm refresh token rotation và client secure storage.

### 16.6. Sender-constrained tokens

Nếu dùng DPoP hoặc mTLS-bound tokens, chuyển format không được bỏ proof-of-possession validation. Introspection `active:true` một mình không chứng minh request hiện tại có đúng sender proof/certificate. Kiểm binding metadata và proof ở mỗi request theo profile.

### 16.7. Client registration và introspection caller credentials

- Không tái sử dụng Client secret của mobile/browser cho RS introspection.
- Dùng dedicated confidential RS caller identity.
- Least privilege theo issuer/resource.
- Secret/cert rotation trước migration wave.
- Rate limit/bulkhead theo AS capacity.
- Không cho Client tự chọn introspection URI/caller credentials.
- Audit config changes và disable abandoned registrations sau migration.

### 16.8. JWT key retirement sau migration

Không retire JWT signing keys chỉ vì issuance đã chuyển opaque. Cần xác minh:

- Không còn JWT access tokens còn hiệu lực cần validate.
- ID tokens/OIDC clients vẫn cần JWT signing keys.
- Other OAuth clients/realms có dùng cùng keys không.
- JWKS consumers/cache refresh behavior.
- Rollback window và disaster recovery.
- Key retirement/rotation theo key management policy.

Opaque migration **không** có nghĩa loại bỏ toàn bộ JWT trong hệ thống.

## 17. Test strategy: chứng minh coexistence và parity

### 17.1. Test layers

| Tầng | Nội dung |
|---|---|
| Client unit | Không decode access token; secure storage, refresh, bounded retry. |
| AS integration | Per-client format policy, issuance, introspection, revoke, expiry. |
| RS validator | JWT signature/JWKS path và opaque RFC 7662 path. |
| Policy parity | Same audience/scope/tenant/object decisions cho hai formats. |
| Cache/resilience | TTL, exp, invalidation, AS outage, negative cache, concurrency. |
| End-to-end | Browser/mobile/workload Client tới RS trong mixed cohort. |
| Rollout/rollback | Feature flag, token lifetimes, existing token drain, old config restore. |
| DR/security | Revoked token không revive; no fail-open/no token leakage. |

### 17.2. JWT path regression

- Valid signature + trusted issuer/audience/scope → expected allow.
- Wrong signature, alg, issuer, audience, exp/nbf → reject.
- JWKS key rotation/cache refresh works.
- Legacy Client remains operational during opaque cohort.
- JWT revoked early: behavior matches declared revocation mechanism; không giả định local signature validator tự biết revoke.

### 17.3. Opaque path integration

- AS returns HTTP 200 active:true with expected metadata.
- AS returns HTTP 200 active:false.
- AS caller 401/403, 429, 5xx, timeout, TLS/DNS failure.
- Missing/malformed Boolean active response.
- Wrong issuer/audience/scope/tenant.
- Expired/not-before conditions per AS contract.
- Cache positive/negative TTL, exp bound, revoke invalidation.
- AS outage cache miss fail closed.
- RS introspection caller secret rotation.

### 17.4. Authorization parity matrix

| Token permission | JWT path | Opaque path |
|---|---|---|
| Correct audience + `orders:read` + same tenant | Allow GET order if object policy passes. | Same. |
| Wrong audience | Reject. | Reject. |
| Missing `orders:write` | Deny POST/update. | Deny POST/update. |
| Revoked | Reject according to legacy JWT revocation design. | AS inactive/cache invalidated within SLO. |
| Expired | Reject. | AS inactive/exp freshness rejects. |
| Tenant mismatch | Deny. | Deny. |
| Wrong subject/object owner | Domain deny. | Domain deny. |
| Invalid DPoP/mTLS proof | Reject. | Reject. |
| AS outage | JWT local path may remain verifiable if policy allows; opaque miss fails closed. | No fallback to JWT. |

### 17.5. Client compatibility tests

- Client accepts opaque string length/characters without parsing.
- Client uses `expires_in`/trusted metadata.
- Authorization header format correct.
- Access token not exposed in logs/URLs/crash reports.
- Refresh rotation and concurrent refresh safe.
- OIDC ID token validation unaffected.
- Old app version handling and partner contract.
- 401 invalid_token refresh policy does not loop.
- 403 insufficient_scope does not trigger infinite refresh.
- Secure storage migration does not corrupt existing sessions.

### 17.6. Coexistence routing tests

- JWT-looking invalid token does not fallback to introspection.
- Opaque token cannot enter JWT decoder by accidental string shape.
- Unknown format rejected.
- Untrusted issuer/tenant headers cannot select a permissive validator.
- Route/host/issuer mapping uses trusted configuration.
- No mixed issuer/audience cache contamination.
- Both validation paths emit distinct low-cardinality metrics.
- Validator dependency error never becomes authenticated principal.

### 17.7. Load and revocation tests

- Cold cache after RS restart.
- 95% hot cache + high request load.
- Unique token churn and negative token flood.
- AS DB pool saturation and token-store read latency.
- Revoke while introspection request in flight.
- Revoke event delay/loss/duplicate.
- Read replica lag and failover.
- Client refresh storm after AS 503.
- Rollback while opaque tokens remain active.
- Revocation SLO measured through last relevant RS rejection.

## 18. Promotion gates cho từng wave

### 18.1. Gate matrix

| Gate | Evidence | Nếu không đạt |
|---|---|---|
| Client ready | No JWT access-token parsing, refresh/secure storage tests. | Dừng wave, sửa Client. |
| AS ready | Per-client issuance capability/issuer policy validated. | Dừng; không tự đổi global format. |
| RS ready | Opaque + JWT path, common authz tests. | Dừng issuance switch. |
| Metadata contract | active Boolean, issuer/aud/scope/exp profile. | Không cho RS suy đoán. |
| Capacity | AS/DB/connection/cache headroom. | Giảm cohort hoặc tăng capacity. |
| Revocation | End-to-end revoke SLO. | Không chuyển high-risk Client. |
| Security | No wrong audience/scope/tenant, no fallback. | Stop/rollback/incident. |
| Observability | Metrics, alerts, logs redaction, owner. | Không mở production wave. |
| Partner/user readiness | App version/contract/sign-off. | Chờ upgrade/certification. |
| Rollback | Tested issuance rollback and token drain. | Không bật cohort. |

### 18.2. Time window đủ dài

Không đặt một thời lượng cố định cho mọi Client. Pilot nên bao phủ:

- Peak và off-peak traffic.
- Ít nhất một access-token expiry/refresh cycle phù hợp.
- Revocation/logout test.
- Restart/cold cache và một lần AS/RS dependency degradation.
- App/worker deployment/restart nếu có.
- Region failover nếu hệ thống multi-region và risk yêu cầu.

High-risk Client có thể cần canary kéo dài hơn, security review và sign-off riêng.

### 18.3. Stop conditions ngay lập tức

Dừng wave và đánh giá incident nếu:

- Opaque token được accept trên wrong audience/tenant.
- AS timeout dẫn đến fallback hoặc principal default.
- Revoked token còn được chấp nhận vượt security SLO.
- Introspection caller credentials bị lộ.
- RS cache key cross-client/cross-issuer contamination.
- Refresh token family bị revoke ngoài dự kiến.
- AS/DB overload làm ảnh hưởng clients chưa migrate.
- Metrics/logs ghi raw token.

### 18.4. Không promotion dựa một metric duy nhất

Hit ratio tốt, active share cao hoặc API HTTP 200 ổn định không đủ. Promotion cần kết hợp **Client correctness + RS security decisions + AS capacity + revoke freshness + privacy**.

## 19. Runbook vận hành từng Client wave

### 19.1. Trước khi bật feature

- Xác nhận Client ID/owner đúng registration.
- Xác nhận AS per-client format capability hoặc issuer boundary đã được phê duyệt.
- Kiểm tra config revision trên tất cả AS nodes/regions.
- Xác nhận RS route/issuer mapping và opaque introspector đang hoạt động.
- Test token active/inactive, wrong audience/scope và AS caller auth.
- Kiểm cache TTL, token exp, revoke invalidation và AS capacity.
- Kiểm Client không decode access token.
- Xác nhận rollback owner/on-call và stop conditions.
- Ghi baseline và deployment annotations.

### 19.2. Trong canary

Theo dõi liên tục:

- Token endpoint issue/refresh success/failure.
- JWT vs opaque validation path volume.
- RS authentication accepted/rejected reason.
- Route/domain authorization denied.
- AS introspection active/inactive và technical errors.
- AS latency p95/p99, retry, DB pool/store read load.
- RS/AS cache hit/miss/expired/entry age.
- Revoke commit→last RS reject.
- Client app version/worker deployment/restart.
- Log/trace redaction và suspicious token parsing.

Không promotion nếu không có đủ traffic/sample, không qua expiry/revoke cycle hoặc chưa test AS dependency degradation.

### 19.3. Dấu hiệu cần dừng ngay

| Dấu hiệu | Hành động |
|---|---|
| Token opaque wrong audience được accept | Stop wave, contain resource exposure, revoke/incident. |
| AS timeout nhưng RS fallback JWT decoder | Stop traffic path, fix resolver and regression test. |
| AS caller 401 tăng do secret mismatch | Stop wave, fix caller registration/secret rollout. |
| Store/AS p99 vượt budget, DB pool pending tăng | Freeze cohort, protect AS capacity, reduce retry. |
| Revoke SLO vi phạm | Stop high-risk waves, investigate replica/cache propagation. |
| Client refresh storm | Stop wave, inspect rotation/retry and session handling. |
| Token/secret lộ trong telemetry | Security incident response, revoke/rotate, remove source capture. |
| Legacy JWT consumers không rõ owner | Do not remove JWT validation path. |

### 19.4. Nếu opaque Client nhận 401 sau migration

1. Phân biệt RS trả `invalid_token` vì AS active:false hay AS dependency/caller error.
2. Kiểm AS introspection caller credential và issuer endpoint.
3. Kiểm token mới được commit trong store trước khi Client dùng.
4. Kiểm token type, exp, audience, scopes, tenant và issuer metadata.
5. Kiểm Client có gửi đúng Bearer header, không truncate/trim/URL encode.
6. Kiểm cache key namespace/negative cache stale.
7. Kiểm AS replica read-after-write lag.
8. Kiểm RS filter chain đã dùng đúng opaque introspector.
9. Không tắt authentication hoặc cấp scope rộng để “sửa nhanh”.
10. Nếu không xác minh được, giữ fail closed và trả dependency error contract phù hợp.

### 19.5. Nếu JWT Client cũ lỗi trong coexistence

- Kiểm JWT decoder/JWKS path và signing key rotation.
- Kiểm RS resolver không route JWT vào opaque path.
- Kiểm old JWT issuer/audience/exp/nbf policy không đổi ngoài ý muốn.
- Kiểm AS đã vô tình tắt JWT issuance cho toàn issuer thay vì cohort.
- Kiểm token cũ còn lifetime hay đã revoke/expire.
- Không chuyển Client cũ sang opaque tự động khi nó còn phụ thuộc claims.
- Khôi phục config version đã duyệt nếu lỗi do global AS setting.

### 19.6. Nếu rollback đang diễn ra

- Dừng cấp token format mới cho cohort theo AS policy.
- Giữ RS support cho cả formats đang còn token active.
- Khôi phục issuance policy cũ chỉ khi tested/approved.
- Theo dõi opaque token drain/revoke; không gỡ introspector sớm.
- Kiểm JWT signing keys/JWKS và legacy audience/scopes.
- Kiểm refresh token rotation/family state.
- Ghi rõ Client nào đã rollback, token nào vẫn còn sống, owner nào chịu trách nhiệm.
- Chỉ kết thúc rollback khi authz correctness, AS capacity và Client journeys ổn định.

## 20. Case study A: chuyển Client có JWT parsing ở shared library

### 20.1. Bối cảnh

Một worker `orders-worker` dùng Client Credentials. Application code không decode JWT trực tiếp, nhưng shared library đọc `roles` và `tenant_id` từ JWT access token để tạo internal principal. AS phát opaque token sau khi registration đổi format; Client vẫn lấy token thành công nhưng library ném parse exception trước khi gọi API.

### 20.2. Triệu chứng

- Token endpoint success bình thường.
- Client không gửi request đến RS hoặc request count giảm.
- Application logs có JWT parser/invalid segment error.
- RS opaque introspection metrics không tăng.
- Client retry token acquisition hoặc restart liên tục.

### 20.3. Root cause

JWT coupling nằm trong dependency dùng chung, không phải code chính. Client đã vi phạm nguyên tắc coi access token là opaque Bearer credential. Các role/tenant values trước đây lấy từ access token cần được chuyển sang API/authorization contract đã xác thực.

### 20.4. Cách xử lý

1. Dừng cohort và giữ issuance/RS compatibility state an toàn.
2. Refactor shared library để không decode access token.
3. Lấy service identity/permissions từ trusted API/config/AS metadata theo design.
4. Giữ OIDC ID token handling riêng nếu có.
5. Test token opaque qua secure storage, header và RS.
6. Canary lại với cùng scopes/audience/lifetime để cô lập thay đổi.
7. Theo dõi Client app version và RS introspection traffic.

### 20.5. Bài học

**Token endpoint trả opaque thành công không chứng minh Client tương thích.** Inventory phải bao gồm shared libraries, SDKs, gateways và background consumers.

## 21. Case study B: RS dùng fallback JWT sau introspection timeout

### 21.1. Bối cảnh

RS đã triển khai dual validation. Developer viết resolver: token trông như JWT thì thử JWT; nếu signature fail hoặc decoder timeout thì gọi opaque introspection. Khi AS chậm, một token format lạ có thể đi vào path không được thiết kế.

### 21.2. Rủi ro

- Validation path phụ thuộc parser/format confusion.
- JWT invalid token có thể được gửi sang AS và trả active theo một policy khác.
- Opaque token có thể vô tình được coi như JWT claims.
- Dependency failure trở thành cơ hội downgrade.
- Metrics không còn nói rõ token được validate theo contract nào.

### 21.3. Sửa thiết kế

- Ưu tiên issuer/route/resource boundary tách biệt, hoặc AS introspection path chung nếu AS hỗ trợ cả formats.
- Nếu token grammar dùng làm routing hint, chỉ chọn validator; không fallback khi validator thất bại.
- Unknown/malformed format reject.
- Không cho resolver đọc arbitrary headers để trust Client-supplied format.
- Emit validation path/reason metrics.
- Test JWT signature invalid, opaque token, AS timeout và forged format hints.

### 21.4. Bài học

**Coexistence cần routing deterministic và validator strict.** “Thử cả hai cho tới khi một cái pass” là một downgrade surface.

## 22. Case study C: rollback issuance nhưng gỡ opaque validator quá sớm

### 22.1. Bối cảnh

Một cohort opaque bị lỗi AS introspection. On-call bật lại JWT issuance cho Client, đồng thời gỡ opaque validator khỏi RS để “khôi phục nhanh”. Nhưng worker instances đã nhận opaque token 8 phút trước và access token còn lifetime 10 phút.

### 22.2. Hậu quả

- New token acquisition trở lại JWT.
- Existing opaque access tokens không còn được RS validate.
- Workers đang chạy nhận 401/invalid_token, job queue retry.
- Refresh-token rotation có thể làm state khác nhau giữa instances.
- DB/AS outage có thể chưa được khắc phục dù issuance đã rollback.

### 22.3. Rollback đúng

1. Stop new opaque issuance cho Client cohort.
2. Restore JWT issuance policy nếu AS hỗ trợ.
3. Giữ RS opaque validator trong thời gian opaque tokens còn active.
4. Cho old opaque tokens hết hạn hoặc revoke theo incident plan.
5. Duy trì JWT validator cho JWT tokens mới/cũ.
6. Theo dõi queue retries, refresh rotation và AS capacity.
7. Gỡ opaque path chỉ sau xác minh không còn token/consumer cần nó.

### 22.4. Bài học

**Rollback issuance ≠ rollback validation support.** Token đã phát hành vẫn có vòng đời riêng; phải drain hoặc revoke có kiểm soát trước khi gỡ validator.

## 23. Ma trận kiểm thử migration theo từng Client

**Quy ước:** Dùng AS/RS staging, Client fixtures và synthetic tokens. Không dùng bearer credentials của người dùng thật trong test/log. Các case phải kiểm đúng issuer/audience/scope/tenant và semantics của grant; không chỉ assert token endpoint trả HTTP 200.

### 23.1. AS capability, registration và issuance

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **MG001** | AS hỗ trợ per-client access token format. | Capability được xác minh bằng config/test chính thức. |
| **MG002** | AS chỉ hỗ trợ global format. | Không giả định switch từng Client; chọn boundary khác. |
| **MG003** | Client A chọn opaque, Client B chọn JWT. | Chỉ hoạt động nếu AS contract hỗ trợ và policy isolated. |
| **MG004** | Format setting áp dụng nhầm refresh token. | Test phát hiện, không rollout. |
| **MG005** | Client registration thiếu owner. | Không đưa vào cohort. |
| **MG006** | Token issuance commit thất bại. | Không trả uncommitted token. |
| **MG007** | DB commit xong nhưng response timeout. | Retry/idempotency theo grant policy. |
| **MG008** | Token mới active với đúng issuer/aud/scope. | Introspection trả đúng metadata profile. |
| **MG009** | Token mới thiếu audience theo contract. | RS deny/malformed policy, không suy audience. |
| **MG010** | Client bị disable sau issuance. | Active predicate theo AS policy, không default active. |
| **MG011** | Grant revoked trong lúc migration. | Tokens bị xử lý theo grant semantics. |
| **MG012** | HMAC key version đổi giữa AS nodes. | Không false-not-found/wrong-token mapping. |
| **MG013** | AS node cũ vẫn phát JWT sau config switch. | Drift detected, wave stopped until consistent. |
| **MG014** | AS issuer/realm mới. | RS trust metadata/key/endpoint đúng, không trust arbitrary issuer. |
| **MG015** | AS introspection caller không được phép. | Caller error/visibility policy; không leak token metadata. |
| **MG016** | Token format policy đổi nhưng scopes/audience giữ nguyên. | Authorization contract parity. |

### 23.2. Client compatibility và refresh

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **MG017** | Client nhận opaque access token. | Không decode/parse, gửi Bearer đúng. |
| **MG018** | Shared library đọc JWT role claim. | Refactor trước khi chuyển. |
| **MG019** | Client kiểm tra JWT segment count. | Xóa format coupling. |
| **MG020** | Client lấy expiry từ `expires_in`. | Hết hạn theo trusted token response. |
| **MG021** | Client decode access-token exp. | Không dùng như source of truth. |
| **MG022** | OIDC ID token vẫn là JWT. | ID token validation giữ nguyên. |
| **MG023** | Refresh token vẫn opaque sau access token switch. | Client xử lý độc lập formats. |
| **MG024** | Refresh rotation trả token mới. | Persist atomically, old token handling đúng. |
| **MG025** | Hai workers refresh đồng thời. | Không vô tình trigger reuse detection/family revoke. |
| **MG026** | Client crash giữa response và secure storage update. | Recovery không mất token family hoặc leak. |
| **MG027** | Client cũ chưa upgrade. | Cohort policy/forced upgrade rõ; không gửi opaque bất ngờ. |
| **MG028** | Partner app parse JWT. | Contract test/sign-off trước migration. |
| **MG029** | Client 401 invalid_token. | Bounded refresh/re-auth, không infinite loop. |
| **MG030** | Client 403 insufficient_scope. | Không refresh loop hoặc tự yêu cầu broad scope. |
| **MG031** | Token trong logs/crash reports. | Privacy test FAIL; source redaction. |
| **MG032** | Access token đặt trong URL. | Security test FAIL; Authorization header only. |

### 23.3. RS coexistence và authorization parity

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **MG033** | JWT valid signature, issuer, aud, exp. | JWT path accepts authentication. |
| **MG034** | JWT signature invalid. | Reject, không fallback opaque. |
| **MG035** | JWT issuer untrusted. | Reject, không dynamic discovery trust. |
| **MG036** | JWT wrong audience. | Reject. |
| **MG037** | JWT expired/nbf future. | Reject theo clock policy. |
| **MG038** | Opaque token active:true. | Introspector trả principal đúng metadata. |
| **MG039** | Opaque active:false. | Reject invalid token, không authorization. |
| **MG040** | Opaque introspection HTTP 401 caller. | Dependency/config error; không coi user token inactive. |
| **MG041** | Opaque introspection timeout/503. | Fail closed khi cache miss. |
| **MG042** | Opaque malformed active Boolean. | Reject; không coerce string. |
| **MG043** | Wrong issuer/realm. | Reject. |
| **MG044** | Wrong audience trên opaque path. | Reject. |
| **MG045** | Missing scope trên opaque path. | Deny action. |
| **MG046** | Tenant mismatch. | Deny, no cross-tenant data. |
| **MG047** | Object owner mismatch. | Domain deny. |
| **MG048** | Invalid DPoP/mTLS sender proof. | Reject dù active:true. |
| **MG049** | JWT/opaque cùng quyền. | Same authorization outcome for same resource/action. |
| **MG050** | JWT/opaque scope mapping lệch. | Test fail, mapping review. |
| **MG051** | Same route receives mixed formats. | Trusted deterministic routing, no fallback. |
| **MG052** | Untrusted format header sent by Client. | Ignored/rejected; cannot select permissive validator. |

### 23.4. Cache, load, revoke và resilience

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **MG053** | Opaque cache cold miss. | AS call bounded, metadata verified. |
| **MG054** | Positive cache hit. | No new AS response count; policy checks still run. |
| **MG055** | Negative cache hit. | Deny, no active result. |
| **MG056** | Cache entry expired. | Revalidate; không stale accept. |
| **MG057** | Cache TTL vượt token exp. | Test FAIL; cap TTL. |
| **MG058** | AS timeout + cache miss. | Fail closed, technical error class. |
| **MG059** | AS timeout + fresh cache hit. | Reuse only within approved TTL/exp/policy. |
| **MG060** | AS caller 401. | Không negative-cache thành inactive. |
| **MG061** | AS 429/5xx. | Bounded retry/backoff; breaker technical. |
| **MG062** | 100 concurrent misses cùng token. | Single-flight/capacity bounded theo design. |
| **MG063** | 10k random tokens. | Rate/negative-cache/cardinality budgets. |
| **MG064** | Token revoked khi request in-flight. | Stale response không repopulate after fence. |
| **MG065** | Revoke event duplicate/out-of-order. | Idempotent versioned invalidation. |
| **MG066** | AS read replica stale. | Strong-read/fail-closed policy khi lag vượt bound. |
| **MG067** | RS L1/L2 promotion reset TTL. | Test FAIL; preserve absolute freshness. |
| **MG068** | RS restart cold cache. | AS capacity không bị stampede. |
| **MG069** | Revoke token opaque. | RS deny trong approved SLO. |
| **MG070** | Revoke legacy JWT. | Behavior đúng declared JWT revocation mechanism. |
| **MG071** | AS circuit breaker opens. | Không tạo principal; no JWT fallback. |
| **MG072** | DB pool exhausted. | AS technical error, RS fail closed. |

### 23.5. Rollout, rollback và observability

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **MG073** | Internal canary stable. | Promotion chỉ sau gates. |
| **MG074** | High-risk Client chưa có owner. | Không mở cohort. |
| **MG075** | JWT issuance switch global ngoài dự kiến. | Stop; restore config revision. |
| **MG076** | Một AS region dùng config cũ. | Config drift alert, không tiếp tục wave. |
| **MG077** | Opaque issue rate tăng làm DB saturation. | Freeze next cohort, scale/limit traffic. |
| **MG078** | Wrong audience accepted. | Immediate stop/security incident. |
| **MG079** | Refresh/login failures tăng. | Stop wave, inspect Client/rotation. |
| **MG080** | Opaque introspection p99 vượt budget. | Freeze cohort, capacity remediation. |
| **MG081** | Revoke latency vượt SLO. | Stop high-risk migration. |
| **MG082** | Raw token xuất hiện trong metrics/traces. | Security incident, source remediation. |
| **MG083** | Rollback stop opaque issuance. | RS vẫn validate already-issued opaque tokens. |
| **MG084** | Opaque token còn active sau issuance rollback. | Keep opaque validator until drain/revoke. |
| **MG085** | JWT signing key đã retire trước drain. | Rollback readiness FAIL. |
| **MG086** | Legacy JWT traffic còn ở một partner. | Không gỡ JWT path; contact owner. |
| **MG087** | Metrics chỉ đếm requests, không unique Clients. | Không dùng để báo % Client migrated. |
| **MG088** | Prometheus no samples trong canary. | No data/telemetry alert, không coi 0% error. |
| **MG089** | AS active share tăng/giảm sau TTL change. | Correlate cache metrics; không suy token population. |
| **MG090** | Feature flag đổi không có audit. | Governance test FAIL. |
| **MG091** | Rollback config không restore refresh semantics. | Stop rollback completion, test token family. |
| **MG092** | Remove opaque validator trước expiry. | Regression test FAIL. |
| **MG093** | Remove JWT decoder khi ID token vẫn dùng JWT. | Test FAIL; retain OIDC signing validation. |
| **MG094** | Old JWT tokens still within exp. | Keep legacy validation/revocation path. |
| **MG095** | Disaster restore làm revoked token active. | Security recovery FAIL. |
| **MG096** | Final migration wave has no JWT traffic. | Validate all issuers/regions/partners before decommission. |

### 23.6. Điều kiện nghiệm thu

- Không có Client access-token parsing/decode dependency còn sót.
- RS xác minh đúng hai paths và không có fallback downgrade.
- Authorization parity đạt trên issuer/audience/scope/tenant/object.
- AS/DB/cache capacity và revocation SLO đạt.
- Client refresh/rotation/session behavior ổn định.
- Rollback giữ validation cho mọi tokens đã phát hành còn sống.
- Metrics/logs/traces không lộ token hoặc secrets.
- Tất cả consumers/partners có owner và trạng thái migration.
- Legacy path chỉ được gỡ sau khi expiry/refresh/revoke/drain hoàn tất.

## 24. Checklist triển khai migration client-by-client

### 24.1. Inventory và ownership

- [ ] Có inventory mọi OAuth Client, grant type, audience, scopes, regions và token consumers.
- [ ] Có owner/on-call cho từng Client và Resource Server.
- [ ] Có phân loại risk: read-only, PII, financial, admin, partner, multi-tenant.
- [ ] Có phát hiện JWT parsing trong Client/shared SDK/gateway/background workers.
- [ ] Có minimum supported app versions và partner upgrade plan.
- [ ] Có migration ledger, state machine, config revision và rollback owner.
- [ ] Không có Client không owner được đưa vào rollout.

### 24.2. AS capability và registration

- [ ] Per-client token format capability đã được AS team/vendor xác minh.
- [ ] Nếu AS chỉ có global format, kiến trúc issuer/realm/resource boundary đã được phê duyệt.
- [ ] Client registration và token format policy được version/audit.
- [ ] Issuer, audience/resource, scopes, grant và lifetime được giữ đúng.
- [ ] Refresh token format/rotation/family semantics được kiểm tra riêng.
- [ ] Introspection endpoint metadata/active Boolean contract được thống nhất.
- [ ] RS introspection caller auth dùng credential riêng, least privilege.
- [ ] Secret/cert rotation, rate limit, timeout/retry/bulkhead có owner.
- [ ] AS store commit/read-after-write/revocation consistency được test.

### 24.3. Client readiness

- [ ] Access token được coi như opaque Bearer credential.
- [ ] Không decode JWT access token, đọc roles/tenant/exp hoặc check segment count.
- [ ] OIDC ID token validation vẫn tách biệt và chính xác.
- [ ] Client lấy expiry từ token response metadata đã tin cậy.
- [ ] Authorization header đúng; không query-string token.
- [ ] Secure storage/refresh rotation/concurrent refresh được test.
- [ ] 401/403 handling có bounded retry, không infinite refresh loop.
- [ ] Logs, crash reports, analytics không lộ access/refresh token.
- [ ] App cũ/partner chưa upgrade có migration/sunset strategy.

### 24.4. Resource Server readiness

- [ ] JWT validator và opaque introspector được triển khai trước Client switch.
- [ ] Coexistence routing dùng issuer/route/trusted contract rõ.
- [ ] Không fallback validator khi signature/introspection failure.
- [ ] Common audience/scope/tenant/object policy được tái sử dụng/test parity.
- [ ] Token expiry, nbf/clock skew và issuer validation đúng.
- [ ] DPoP/mTLS sender proof vẫn được enforce.
- [ ] Cache key/TTL/exp/negative caching/invalidation được review.
- [ ] AS timeout/cache miss fail closed.
- [ ] HTTP error mapping phân biệt inactive với dependency outage.
- [ ] Spring Security filter chain/resolver đã integration-test bằng Bearer header thật.

### 24.5. Capacity và observability

- [ ] Load model có RS requests, cache misses, AS calls và DB reads.
- [ ] Load tests có hot/cold cache, token churn, burst, failover và negative flood.
- [ ] AS/DB pool, store p95/p99, IOPS, replica lag còn headroom.
- [ ] Cache hit ratio không vượt revocation freshness SLO.
- [ ] Metrics tách JWT validation, opaque introspection, authentication và business authorization.
- [ ] Active share denominator chỉ gồm valid AS active/inactive results.
- [ ] Error classes tách AS caller 401, timeout, 429/5xx và malformed.
- [ ] Client cohort labels bounded; không label raw token/subject/tenant.
- [ ] Dashboards có deployment/AS policy/TTL annotations.
- [ ] Alert owners, thresholds, min samples và runbooks được xác nhận.
- [ ] No-data và scrape failure không bị hiểu là zero errors.

### 24.6. Rollout, rollback và completion

- [ ] Non-production end-to-end pass trước canary.
- [ ] Canary Client/RS có risk thấp, owner sẵn sàng và stop conditions.
- [ ] Mỗi wave được theo dõi qua expiry/refresh/revoke cycle phù hợp.
- [ ] Wrong audience/scope/tenant tests không có false allow.
- [ ] AS technical errors/latency/revoke lag nằm trong SLO.
- [ ] Rollback issuance đã test với token opaque còn sống.
- [ ] RS giữ opaque validator tới khi tokens expire/revoke/drain.
- [ ] JWT keys không retire khi còn access tokens, ID tokens hoặc consumers.
- [ ] Tất cả partners/regions/clients được xác nhận trước decommission.
- [ ] Legacy JWT path được gỡ có change review, audit và rollback plan.
- [ ] Migration ledger/ownership/docs được cập nhật trạng thái cuối.

## 25. Những hiểu nhầm và anti-pattern thường gặp

| Hiểu nhầm/anti-pattern | Cách hiểu đúng |
|---|---|
| “Chỉ cần đổi Client token parser sang opaque.” | RS, AS, cache, revoke, observability và downstream consumers đều cần sẵn sàng. |
| “OAuth grant type đổi khi token format đổi.” | Grant type và access-token format là hai thuộc tính khác nhau. |
| “RFC 7662 bắt buộc AS hỗ trợ format theo Client ID.” | Per-client selection là capability implementation-specific. |
| “Mọi AS đều có field access_token_format.” | Không có YAML/setting chuẩn chung; xác minh vendor/config thực tế. |
| “Client cần decode opaque token để biết user.” | Client nên coi access token là Bearer; dùng ID token/UserInfo/API đúng mục đích. |
| “OIDC ID token cũng phải đổi sang opaque.” | ID token có contract OIDC riêng, thường là JWT; không nhầm với access token. |
| “Opaque token có thể dùng chung cho mọi API.” | Audience/resource isolation vẫn bắt buộc. |
| “AS active:true nghĩa request được phép.” | RS vẫn check aud/scope/tenant/sender/object policy. |
| “Token có scope read có thể gọi write khi cache hit.” | Scope checks vẫn chạy trên mỗi action. |
| “RS có thể tự decode JWT để chọn issuer rồi tin payload.” | Unverified claims không phải trust source. |
| “Thử JWT trước, lỗi thì thử opaque.” | Fallback validation tạo format-confusion/downgrade risk. |
| “AS timeout thì dùng JWT decoder thay thế.” | Không fallback validator vì dependency failure; fail closed. |
| “Cùng issuer/audience thì luôn tự route được hai formats.” | Cần trusted discriminator hoặc một path chung được AS hỗ trợ. |
| “Token prefix là security proof.” | Token grammar chỉ có thể là routing hint theo AS contract. |
| “Bật opaque issuance rồi mới deploy RS.” | RS opaque path phải sẵn sàng và test trước. |
| “Chuyển Client bằng random 10% requests.” | Rollout nên có cohort/registration/session semantics xác định. |
| “Một Client đã chuyển nghĩa mọi worker instance đã chuyển.” | Old processes/queues/mobile/partner consumers có thể còn token/logic cũ. |
| “Token endpoint trả 200 nghĩa Client tương thích.” | Shared library có thể crash khi parse token. |
| “Refresh token cũng đổi format cùng access token.” | Hai token types có lifecycle/format độc lập theo AS. |
| “Refresh retry luôn an toàn.” | Rotation/reuse detection có thể revoke token family. |
| “JWT revoke tại AS làm mọi RS local decoder biết ngay.” | Local signature validation không tự có revocation state. |
| “Opaque revoke làm RS reject tức thì.” | Cache/replica/event lag quyết định propagation. |
| “Tăng cache TTL luôn tốt cho AS capacity.” | Có thể vi phạm revoke freshness. |
| “Negative cache mọi lỗi để giảm AS load.” | Timeout/caller 401/5xx không phải active:false. |
| “Active response share cao chứng minh migration thành công.” | Phải xem authz correctness, technical errors, cache, refresh, revoke và capacity. |
| “Opaque path có p95 thấp thì đã sẵn sàng.” | Phải test cold cache, token churn, burst và failover. |
| “Rollback issuance là gỡ opaque validator.” | Existing opaque tokens còn sống cần validator hoặc revoke/drain. |
| “JWT key có thể retire ngay sau wave.” | ID tokens/clients khác/legacy access tokens có thể còn dùng. |
| “Tất cả JWT đều là access tokens.” | ID token và access token có mục đích khác nhau. |
| “Client ID trong token/header có thể tự quyết định cohort.” | Dùng trusted AS registration/config, không Client-controlled hints. |
| “Tăng scope để tránh 403 trong migration.” | Scope expansion là privilege change, cần security approval. |
| “Migrate mobile app là hoàn tất sau một store release.” | App cũ có thể tồn tại lâu; cần version coverage/sunset. |
| “Có thể xóa JWT decoder khi opaque traffic chiếm 99%.” | Một partner/high-privilege client còn JWT cũng cần path. |
| “Migration complete là mọi Client gọi opaque một lần.” | Cần drain tokens, refresh sessions, partners, regions và remove dependencies. |
| “Không thấy JWT traffic trong một giờ nghĩa đã hết.” | Cần window qua token lifetime/refresh và full inventory. |
| “Metric theo raw client ID/token dễ debug hơn.” | Cardinality/privacy; dùng cohort/controlled audit. |
| “RS 401 sau migration luôn do token inactive.” | Có thể caller auth, wrong aud/scope, resolver, AS outage hoặc clock. |
| “AS HTTP 401 là Client access token sai.” | Có thể RS introspection caller credential sai. |
| “Có thể dùng production bearer trong canary logs.” | Chỉ synthetic/test credentials, redaction tại nguồn. |
| “Rollback config không cần ghi revision.” | Cần audit old/new config, owner và state transitions. |
| “Một AS node đã đổi config là toàn cụm đã đổi.” | Phải kiểm config drift/replica/region consistency. |
| “Opaque migration loại bỏ toàn bộ JWT.” | ID tokens và các OAuth clients khác có thể vẫn dùng JWT. |

## 26. Câu hỏi tự kiểm tra và bài thực hành

### 26.1. Câu hỏi về khái niệm và AS capability

1. Phân biệt OAuth grant type, token type, access-token format, audience và scope.
2. “Chuyển client từng bước” khác global token format switch như thế nào?
3. Vì sao per-client JWT/opaque setting không được RFC 7662 bảo đảm?
4. Nếu AS chỉ hỗ trợ global format, có những kiến trúc rollout nào có thể cân nhắc?
5. Tại sao Client không nên decode access token để đọc role/tenant?
6. OIDC ID token khác access token ở mục đích sử dụng ra sao?
7. Những bên nào phải tham gia migration và trách nhiệm của từng bên?
8. Tại sao RS phải hỗ trợ opaque path trước khi AS phát opaque cho Client?
9. Tại sao migration nên giữ grant, audience, scope và lifetime ổn định ở wave đầu?
10. Những câu hỏi nào phải xác minh với AS vendor trước khi bật per-client format?

### 26.2. Câu hỏi về coexistence và validation

11. Vì sao JWT và opaque path cần common authorization layer?
12. Những cách trusted routing JWT/opaque nào phù hợp?
13. Vì sao unverified JWT `iss`/`aud` không thể làm trust source?
14. Nếu JWT signature fail, tại sao không fallback opaque introspection?
15. Nếu opaque introspection timeout, tại sao không thử JWT decoder?
16. Khi same issuer/audience và same route nhận mixed formats, cần discriminator gì?
17. Khi nào tách issuer/realm/resource boundary là phương án tốt?
18. Hai Spring Security FilterChains theo route có giới hạn gì khi Client cohorts dùng chung endpoint?
19. Opaque introspection response thiếu audience thì RS cần contract nào?
20. Làm sao kiểm authorization parity cho JWT và opaque?

### 26.3. Câu hỏi về Client và token lifecycle

21. Những dấu hiệu nào cho thấy Client/shared library đang phụ thuộc JWT format?
22. Client nên tính expiry từ nguồn metadata nào?
23. Refresh token có bắt buộc đổi format cùng access token không?
24. Refresh token rotation có thể tạo race condition nào?
25. OIDC ID token validation có cần bị loại bỏ khi access token chuyển opaque không?
26. Client 401 invalid_token và 403 insufficient_scope nên được xử lý khác nhau ra sao?
27. Tại sao không nên dùng broad scopes để chữa lỗi migration?
28. JWT đã phát hành trước khi chuyển Client còn hiệu lực thế nào?
29. Opaque token đã phát hành sau rollback issuance còn cần validator không?
30. Logout Client local khác revoke tại AS như thế nào?

### 26.4. Câu hỏi rollout, capacity và rollback

31. Những phase nào cần có trong một Client wave?
32. Vì sao canary theo Client registration/session cohort tốt hơn random flip requests?
33. Một canary nên bao phủ những lifecycle events nào?
34. Những metrics nào giúp tính AS load khi chuyển từ JWT local validation sang opaque?
35. Cache TTL ảnh hưởng AS capacity và revoke freshness thế nào?
36. Vì sao token churn/high-cardinality clients có thể tạo nhiều introspection calls?
37. Những điều kiện nào ngăn promotion sang wave tiếp theo?
38. Làm sao xác định mobile app/partner upgrade coverage đủ?
39. Phân biệt stop new opaque issuance và remove opaque validation path.
40. Những điều kiện nào phải đạt trước khi decommission JWT path?

### 26.5. Câu hỏi bảo mật và vận hành

41. Những rủi ro format confusion/downgrade thường gặp là gì?
42. Vì sao token format header do Client gửi không được dùng làm trusted policy?
43. Audience và tenant isolation cần được test trên cả hai validator thế nào?
44. DPoP/mTLS sender binding có thể bị bỏ qua chỉ vì AS trả active:true không?
45. Vì sao RS introspection caller credential phải riêng với browser/mobile Client?
46. Khi AS caller trả HTTP 401, cần điều tra khác thế nào so với active:false?
47. Vì sao JWT key không thể retire ngay khi access token issuance chuyển opaque?
48. Làm sao bảo vệ access token khỏi logs, crash reports và traces?
49. Vì sao metrics active share không chứng minh migration thành công?
50. Nếu revocation lag vượt SLO, wave nào cần dừng trước?

### 26.6. Bài thực hành A — lập Client inventory

Một hệ thống có 8 OAuth Clients: 2 browser/BFF, 2 mobile, 2 internal workers, 1 partner, 1 payment admin. Hãy lập inventory gồm owner, grant, RS consumers, audience, scopes, token lifetime, JWT parsing, traffic, risk tier, upgrade path và rollback owner. Chọn thứ tự pilot và giải thích.

### 26.7. Bài thực hành B — chọn kiến trúc coexistence

AS không hỗ trợ per-client token format trên cùng issuer. RS hiện phục vụ cùng route cho tất cả Clients. Hãy đề xuất ít nhất hai kiến trúc migration có thể triển khai, phân tích issuer trust, route/resource boundary, token consumers, observability và rollback. Nêu vì sao không nên chỉ decode JWT unverified để quyết định validator.

### 26.8. Bài thực hành C — tính capacity

~~~text
RS requests = 12,000 / second
Opaque cohort share = 20%
Cache hit ratio = 90%
AS local cache hit ratio = 50%
~~~

Ước lượng RS opaque introspection misses/sec và AS token-store lookups/sec. Đáp án đơn giản: opaque requests khoảng 2.400/s; RS cache misses khoảng 240/s; AS store lookups khoảng 120/s. Giải thích vì sao peak/cold cache/restarts và token churn có thể làm con số thực cao hơn.

### 26.9. Bài thực hành D — rollback

Một Client đã nhận opaque tokens còn 8 phút lifetime; AS introspection gặp outage. Team muốn đổi issuance về JWT và gỡ opaque validator. Hãy mô tả đúng trình tự rollback, RS validation, token drain/revoke, Client refresh behavior và điều kiện đóng incident.

### 26.10. Bài thực hành E — authorization parity

Với cùng một Client, tạo JWT và opaque token fixtures có:

- Đúng issuer/audience/scope/tenant.
- Wrong audience.
- Missing scope.
- Expired/revoked.
- Wrong tenant/object owner.
- Invalid DPoP/mTLS proof.

Xây ma trận expected allow/deny trên cả hai paths; xác định những khác biệt hợp lệ do JWT revocation mechanism và opaque introspection freshness.

**Ghi nhớ:** **Chuyển client từng bước** là một migration có kiểm soát giữa AS issuance, Client compatibility và RS validation. Resource Server phải sẵn sàng trước; Client phải coi access token là opaque Bearer credential; AS phải có capability/issuer policy rõ; coexistence routing không được fallback khi validation lỗi; audience/scope/tenant semantics phải giữ nguyên. Mỗi wave cần owner, metrics, capacity/revocation gates và rollback đã thử. **Rollback issuance không đồng nghĩa gỡ validator**: các opaque tokens đã phát hành vẫn cần được xác minh cho tới khi hết hạn hoặc bị revoke. Không mở rộng wave khi security correctness, AS capacity, refresh behavior hay revocation SLO chưa đạt.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Boot Reference — Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
- [Prometheus — Metric Types](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus — Querying Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html)
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/)
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/)
