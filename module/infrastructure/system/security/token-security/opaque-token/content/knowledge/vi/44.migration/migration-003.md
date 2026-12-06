# Dual validation: xác minh đồng thời JWT và opaque token trong migration

> **Chương:** Migration  
> **Bài học:** Dual validation  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Bối cảnh:** Di chuyển OAuth 2.0 Resource Server từ access token dạng JWT sang opaque access token qua introspection, trong khi một phần Client và token cũ vẫn cần được phục vụ có kiểm soát.  
> **Mục tiêu:** Thiết kế giai đoạn dual validation có thời hạn, xác minh JWT theo chữ ký và opaque token theo RFC 7662; chuẩn hóa issuer, audience, expiration, scope, tenant và token class; tránh token confusion, downgrade và fail-open; triển khai cohort/canary, quan sát migration, drain/revoke legacy tokens, rollback và kết thúc dual mode an toàn.

## 1. Dual validation là gì?

Trong migration, Authorization Server có thể chuyển dần từ phát hành JWT access tokens sang opaque access tokens. Một khoảng thời gian, Resource Server cần chấp nhận cả token cũ và token mới để không làm gián đoạn Client chưa được migrate.

- **JWT validation path:** RS xác minh chữ ký, thuật toán, key, issuer, audience, thời hạn và claims theo profile.
- **Opaque introspection path:** RS gửi token tới trusted AS introspection endpoint, kiểm active state và metadata theo RFC 7662.
- **Common authorization policy:** Sau khi authentication thành công ở một path, RS áp cùng tiêu chuẩn scope, tenant, ownership và business authorization.

Dual validation là một chế độ migration có thời hạn, không phải lý do duy trì hai trust models vĩnh viễn.

### 1.1. Ví dụ chuyển đổi

~~~text
Before:
  Authorization Server issues JWT access tokens.
  Resource Server validates JWT locally using JWKS.

Migration:
  Existing JWTs still accepted through legacy verifier.
  Newly issued opaque tokens are verified by AS introspection.

After:
  All Clients receive opaque access tokens.
  RS removes legacy JWT trust configuration after drain.
~~~

### 1.2. Hai token types, hai validation mechanisms

~~~mermaid
flowchart TD
    C["Client sends Authorization: Bearer"] --> R["Resource Server"]
    R --> K{"Trusted token classifier"}
    K -->|"Legacy JWT namespace"| J["JWT verifier"]
    K -->|"New opaque namespace"| O["Opaque introspector"]
    K -->|"Unknown/ambiguous"| X["Reject"]
    J --> P["Common verified principal policy"]
    O --> P
    P --> A["Scope + audience + tenant + object authorization"]
    A --> B["Business operation"]
~~~

Classifier chỉ chọn một trust path dựa trên **server-defined, unambiguous token namespace hoặc migration contract**. Nó không chứng minh token hợp lệ. Mọi token vẫn phải được validation đầy đủ trước khi tạo principal.

### 1.3. Không phải “thử JWT, lỗi thì thử introspection”

Một cách nguy hiểm là thử parse/verify JWT; nếu lỗi thì gửi token đó tới AS introspection, hoặc ngược lại. Cách này tạo fallback/downgrade path, mở rộng trust boundaries và biến malformed JWT thành opaque-token candidate. **Token đã được phân loại vào một path phải chỉ được xác minh bằng path đó; lỗi validation là reject, không thử path còn lại.**

### 1.4. Không làm yếu authorization trong migration

JWT hợp lệ không tự có quyền giống token opaque, và ngược lại. Hai validators phải ánh xạ metadata vào một authorization contract thống nhất, không union scopes để tạo quyền cao hơn.

## 2. Vì sao cần dual validation và khi nào không nên dùng?

### 2.1. Lý do migration

- Client không thể đổi token format cùng một thời điểm.
- Access tokens JWT cũ còn lifetime hợp lệ.
- Một số services đã nhận opaque tokens, một số chưa.
- API cần rollout từng cohort/tenant/Client.
- Cần quan sát compatibility và performance trước khi retire JWT.
- AS muốn giảm claims disclosure và hỗ trợ revoke state tập trung.

### 2.2. Dual validation không phải mục tiêu cuối

Nếu mọi Client đã chuyển sang opaque, giữ JWT verifier/JWKS trust lâu dài làm tăng attack surface và operational complexity. Cần sunset condition và owner có trách nhiệm remove legacy path.

### 2.3. Khi không thể phân biệt token an toàn

Nếu token format không có namespace phân biệt đáng tin, Client không thể khai một header do chính nó kiểm soát để ép RS chọn validator. Hãy thiết kế lại rollout với:
- Token prefix/namespace do AS kiểm soát và bảo đảm không collision.
- Issuer/AS-specific endpoint hoặc resource audience riêng.
- Separate API route/host với authentication policy cố định trong migration.
- Token broker/classifier dựa trên trusted registry/metadata.

Không có classification contract rõ thì **không bật dual acceptance mơ hồ**.

### 2.4. Khi nên hard cutover

- Legacy JWT key/signing algorithm bị compromise.
- Token có thể bị forged hoặc validator cũ có bypass.
- Không thể duy trì hai validators an toàn.
- Legacy token profile không có issuer/audience rõ.
- Không thể chứng minh route/token classification không nhầm lẫn.
- Compliance yêu cầu ngừng legacy trust ngay.

Khi đó cần revoke/shorten legacy tokens và migrate Clients bằng cutover plan rõ, thay vì giữ một đường validation nguy hiểm.

## 3. Thành phần và trust boundaries

~~~mermaid
flowchart LR
    C["Client cohorts"] --> G["Gateway"]
    G --> R["Resource Server"]
    R --> CL["Trusted classifier"]
    CL --> JV["Legacy JWT validator"]
    CL --> OI["Opaque introspection adapter"]
    JV --> N["Normalized principal"]
    OI --> N
    N --> Z["Shared authorization policy"]
    Z --> D["Domain service"]
    JV --> JW["Trusted legacy JWKS"]
    OI --> AS["Trusted AS introspection"]
    AS --> OI
    M["Migration control plane"] -.-> CL
    M -.-> JV
    M -.-> OI
    R -.-> T["Metrics / traces / audit"]
~~~

### 3.1. Trust responsibilities

| Component | Trách nhiệm |
|---|---|
| Client | Trình credential; không được chọn trust policy bằng untrusted header |
| Gateway | Routing/rate limit/transport; không thay RS validation nếu backend direct reachable |
| Classifier | Chọn đúng một validation path theo server-defined contract |
| JWT validator | Verify signature/key/issuer/audience/lifetime/token type |
| Opaque introspector | Authenticate RS caller, query trusted AS, parse active metadata |
| Normalizer | Tạo common principal chỉ từ verified metadata |
| Authorization policy | Apply scope, tenant, object and business rules |
| Migration control plane | Enable/disable cohorts qua reviewed config |
| Telemetry | Đo migration mà không lộ credentials |

### 3.2. Hai validators không được tự ý tin nhau

JWT validator không được lấy metadata từ opaque introspector nếu JWT verification thất bại. Opaque adapter không được tin JWT claims để bổ sung scopes cho opaque principal. Common principal chỉ là output sau khi **một path** đã xác minh thành công.

### 3.3. Hai trust roots

JWT JWKS issuer và opaque introspection AS có thể cùng tổ chức nhưng là hai trust operations. Key rotation, caller authentication, token status, availability và cache semantics khác nhau. Không dùng một config variable chung rồi thay endpoint/key mà không kiểm migration state.

### 3.4. Data flow phải auditable

Ghi migration cohort, validator type và policy version bằng low-cardinality enums/static IDs. Không ghi raw token, token hash/fingerprint hoặc full principal.

## 4. Migration contract trước khi bật dual mode

### 4.1. Contract cần thống nhất

| Hạng mục | Legacy JWT | New opaque token | Common policy |
|---|---|---|---|
| Issuer | Exact allowlist | Trusted AS identity/context | Approved issuer set |
| Audience | Required resource | Required resource | Exact resource match |
| Lifetime | exp/nbf/iat policy | exp/profile/freshness policy | No expired tokens |
| Token class | Access token profile | Access token profile | Reject ID/refresh token |
| Scope | Claim mapping | Introspection mapping | Exact required grants |
| Subject | Verified sub | Verified sub | Identity namespace |
| Client | Verified client_id | Verified client_id | Client policy |
| Tenant | Trusted claim/registry | AS profile metadata | Domain membership |
| Sender binding | JWT confirmation profile | Introspection confirmation metadata | Per-request proof |
| Revocation | Key/token denylist/lifetime | AS active/cache TTL | Documented max lag |
| Error handling | Signature/claim invalid | active=false vs AS unavailable | Fail closed |
| Cache | JWKS/key cache, optional claims cache | Positive introspection cache | Separate trust namespaces |

### 4.2. Common policy phải rõ nghĩa

Hai paths có thể có metadata khác nhau. JWT claim scope và introspection scope thường là strings nhưng audience, exp, client_id, tenant fields và token class có thể khác kiểu. Contract phải định nghĩa parsing, normalization và missing-field behavior.

### 4.3. Không union scopes

Nếu JWT có orders:read và opaque token có orders:cancel, không tạo một principal có cả read+cancel. Mỗi request chỉ dùng grants từ **credential đang được trình** và path đã xác minh.

### 4.4. Identity equivalence

Subject sub=user-42 ở hai issuers chỉ là cùng identity nếu issuer/profile quy định cùng namespace. Subject của hai issuers có thể collision. Common principal nên giữ issuer/identity namespace cùng subject.

### 4.5. Lifetime equivalence

Không giả định JWT exp và opaque exp có cùng lifetime, clock skew hoặc revoke semantics. Common policy có thể đặt max accepted lifetime/freshness thấp hơn; không nới legacy token để tương thích.

### 4.6. Version contract

Gắn migration_policy_version và versioned issuer/audience/scope mapping. Một change có thể làm token cũ hoặc mới bị reject; test trước rollout và rollback.

## 5. Phân loại token không tạo downgrade path

### 5.1. Token format chỉ là routing hint

JWT compact serialization thường có dấu chấm phân tách segments. Nhưng opaque token là implementation-defined string; không được khẳng định mọi chuỗi không có dấu chấm đều opaque hoặc mọi chuỗi có dấu chấm đều JWT hợp lệ.

### 5.2. Ưu tiên namespace do AS kiểm soát

Ví dụ AS phát hành:
- Legacy JWT namespace đã biết qua issuer/key profile hoặc API audience.
- Opaque tokens có prefix/namespace riêng, được AS cam kết không collision với JWT namespace.

Prefix chỉ giúp chọn validator; opaque token vẫn phải introspect, JWT vẫn phải verify signature và claims.

### 5.3. Structural JWT classifier

Nếu dùng cấu trúc JWT để phân loại, chỉ parse trong contract đã được kiểm soát; decode Base64 thành công **không phải verification**. Một credential trông như JWT nhưng signature sai phải reject trên JWT path, không fallback introspection. Parser cần size limits, strict parsing và reject ambiguous/malformed forms.

### 5.4. Không để Client chọn validator

Header như X-Token-Type, X-Auth-Mode, query validator hoặc cookie do Client điều khiển không thể quyết định trust path. Nếu API route riêng được dùng cho migration, route policy phải cấu hình server-side và không cho Client truy cập path yếu hơn.

### 5.5. Classification matrix

| Credential classification | Action |
|---|---|
| Explicit legacy JWT namespace | Chỉ JWT validator |
| Explicit new opaque namespace | Chỉ opaque introspection |
| Unknown prefix/namespace | Reject |
| Ambiguous namespace | Reject |
| JWT-looking malformed token | Reject; no opaque fallback |
| JWT invalid signature | Reject; no introspection fallback |
| Opaque token AS active=false | Reject |
| Oversized/control-character token | Reject before downstream |
| Missing credential | 401 challenge |

### 5.6. Parser abuse protection

Giới hạn Bearer token length, header size và parser work. Token spray có thể khai thác CPU parsing/JWKS refresh/introspection QPS; rate limit trước expensive paths.

## 6. JWT legacy validator: giữ strict profile

Dual mode không được làm validator JWT cũ yếu đi để tiện tương thích.

### 6.1. Signature verification

- Chỉ allowlist algorithms theo issuer contract.
- Reject alg=none và algorithm confusion.
- Chọn key từ trusted JWKS/issuer config, không tin arbitrary jku/x5u URLs từ token header.
- Kiểm kid mapping và key type/algorithm compatibility.
- Reject invalid signature, malformed JWT và unsupported critical headers.
- Giới hạn JWKS refresh và unknown-kid behavior để chống key-fetch storm.

### 6.2. Claims

- Exact iss allowlist.
- aud chứa resource API hiện tại.
- exp còn hiệu lực; nbf/iat theo profile.
- sub và client_id theo semantics đã thống nhất.
- typ/token class nếu AS profile cung cấp.
- Scope claims parse đúng type và exact semantics.
- Tenant/custom claims đến từ trusted issuer, không từ request headers.

### 6.3. JWKS cache

Cache public keys theo issuer/key ID với bounded refresh. Unknown kid không được trigger remote JWKS fetch cho mọi attacker token; dùng refresh throttling và bounded stale-key policy.

### 6.4. JWT revocation

JWT offline signature validation không tự biết token bị revoke tức thời. Legacy path có thể dựa short lifetime, denylist/jti store, introspection overlay hoặc revocation event. Document **max legacy revocation lag**; không tuyên bố local signature validation equivalent AS active check.

### 6.5. Không thay validator behavior ngầm

Giữ legacy validator versioned, test trước/sau migration. Thay algorithm, issuer/audience, clock skew hoặc key cache là security policy change riêng.

## 7. Opaque introspection path

### 7.1. Remote verification

RS gửi token qua TLS tới trusted introspection endpoint, xác thực RS caller theo AS profile. AS trả active và metadata theo RFC 7662.

### 7.2. Caller authentication

Dùng client_secret_basic, private_key_jwt, mTLS hoặc phương thức AS hỗ trợ. Credential RS riêng với end-user Client, least privilege, secret manager và rotation có kiểm soát.

### 7.3. Strict response validation

- HTTP 200 không đồng nghĩa active=true.
- active=false → reject.
- active=true → kiểm aud/exp/token class/issuer/tenant theo profile.
- Scope mapping chính xác; missing scope không cấp default grants.
- JSON type sai/malformed/response quá lớn → reject.
- AS caller 401/403 là RS–AS integration failure, không phải user insufficient_scope.
- Timeout/TLS/429/5xx là validation unavailable, không active=false.

### 7.4. Freshness

Positive cache bounded bởi min(configured TTL, exp, revoke-lag budget). Không sliding TTL vô hạn. Nếu AS outage sau hard TTL, không trả stale principal mới.

### 7.5. Không parse opaque token để suy claims

Không decode Base64, split delimiter hoặc lấy prefix thành user ID/scope. Chỉ dùng token string để introspect/cache identity bằng HMAC nếu cần; không log raw token/fingerprint.

### 7.6. Sender binding

Nếu opaque token bound DPoP/mTLS, metadata confirmation phải được kiểm và proof/certificate vẫn xác minh mỗi request, kể cả cache hit. JWT legacy có sender binding khác phải có common semantics tương đương hoặc cohort riêng.

## 8. Chuẩn hóa principal từ hai validators

Mục tiêu là để authorization policy nhận cùng một shape đã xác minh, nhưng không mất issuer/trust context.

### 8.1. Normalized principal model

~~~java
package example.security.migration;

import java.time.Instant;
import java.util.Set;

public record VerifiedAccessPrincipal(
    String issuerId,
    String subject,
    String clientId,
    String resourceAudience,
    Set<String> scopes,
    String tenantId,
    Instant expiresAt,
    TokenValidationPath validationPath,
    String policyVersion
) {}

enum TokenValidationPath {
    LEGACY_JWT,
    OPAQUE_INTROSPECTION
}
~~~

Đây là model nội bộ minh họa. validationPath phục vụ migration metrics/diagnostics; không tự cấp thêm quyền dựa trên path. Tránh serialize toàn principal vào logs/traces.

### 8.2. Trust guarantee trước khi construct

JWT adapter chỉ tạo VerifiedAccessPrincipal sau signature/claims verification. Opaque adapter chỉ tạo sau AS active=true và profile validation. Không dùng constructor public như cách tạo principal từ arbitrary request attributes.

### 8.3. Immutable exact scopes

Normalize scope string thành exact set, reject invalid delimiter/type theo profile, duplicate không làm tăng quyền. Không prefix-match hoặc tự map wildcard.

### 8.4. Identity namespaced

Identity key nên gồm issuerId + subject, không chỉ subject. Nếu JWT issuer và opaque AS khác nhau, không merge users chỉ vì sub giống nhau.

### 8.5. Validation path không phải authority

~~~java
if (principal.validationPath() == TokenValidationPath.OPAQUE_INTROSPECTION) {
    // Do not add privileges based on validation path.
}
~~~

Token type không là privilege. Authorization chỉ phụ thuộc verified grants và domain policy.

### 8.6. Không che khác biệt revocation

JWT local validator và opaque introspection có freshness/revoke guarantees khác. Giữ validationPath/freshness class trong internal telemetry; common policy vẫn deny token hết hạn/sai audience.

## 9. Migration state machine và thời điểm dual validation

Dual mode nên được điều khiển bằng một trạng thái/version rõ ràng, không dựa vào các boolean rải rác khó đồng bộ.

### 9.1. Các trạng thái

~~~text
LEGACY_ONLY
  -> OPAQUE_CANARY
  -> DUAL_VALIDATION
  -> OPAQUE_PREFERRED
  -> OPAQUE_ONLY
  -> LEGACY_TRUST_RETIRED
~~~

| State | JWT legacy | Opaque new | Issuance behavior |
|---|---|---|---|
| LEGACY_ONLY | Accept | Reject/not issued | JWT |
| OPAQUE_CANARY | Accept | Accept selected cohort | Opaque only to canary cohort |
| DUAL_VALIDATION | Accept bounded legacy | Accept migrated clients | Per-client migration policy |
| OPAQUE_PREFERRED | Limited legacy drain | Accept | Opaque by default |
| OPAQUE_ONLY | Reject | Accept | Opaque |
| LEGACY_TRUST_RETIRED | Removed | Accept | Opaque |

Đây là state model minh họa. State nào được phép quay lại phải được review security; không tự rollback sang legacy nếu legacy key/token profile đã bị compromise.

### 9.2. State transition guardrails

- Mỗi transition có owner, entry criteria, exit criteria và rollback condition.
- State/config version được rollout nhất quán giữa RS replicas.
- AS issuance policy và RS acceptance policy được cập nhật theo compatibility plan.
- Không mở opaque acceptance cho cohort chưa có AS caller/client registration tương ứng.
- Không retire JWT keys trước khi legacy token lifetime/revoke/drain conditions được thỏa.
- Không giữ dual state quá sunset date nếu không có risk acceptance mới.

### 9.3. Monotonic migration khi có thể

Migration nên tiến dần về opaque-only. Một rollback có thể tạm trở lại DUAL nếu opaque path lỗi nhưng chỉ khi legacy trust vẫn an toàn, chưa hết sunset và được risk owner phê duyệt. Không khôi phục compromised signing key để đạt availability.

### 9.4. State consistency

Nếu một replica nhận config OPAQUE_ONLY và replica khác vẫn accept JWT, fleet behavior sẽ không đồng nhất. Dùng versioned configuration, readiness gates và rollout checks để bảo đảm policy state theo release/cohort.

## 10. Rollout phases: từng bước có bằng chứng

### 10.1. Phase 0 — inventory và baseline

- Liệt kê OAuth Clients, API resources, issuers, JWT signing keys, TTLs và scope grants.
- Xác định Client nào hỗ trợ nhận opaque tokens.
- Đo JWT request rate theo route/client cohort bằng low-cardinality dimensions.
- Kiểm legacy revoke model, denylist và key rotation.
- Chốt sunset date và owner.
- Xác định APIs nhạy cảm cần cutover riêng hoặc no dual mode.

### 10.2. Phase 1 — build opaque path ở shadow/staging

Cấu hình introspection URI, RS caller credentials, TLS, strict audience/exp profile, scope mapping và error handling. Dùng synthetic tokens/AS stub để kiểm:
- active=true và active=false.
- Wrong audience, expired, missing metadata.
- AS caller 401/403.
- Timeout/429/5xx/TLS error.
- No fallback principal và no credential leak.

Chưa cần cho production Clients dùng opaque tokens.

### 10.3. Phase 2 — deploy dual-capable RS, legacy-only traffic

Deploy classifier + cả hai validators nhưng chưa mở opaque issuance rộng. Kiểm production-like TLS/JWKS/AS connections, startup config, cache partitioning, telemetry, route security. Quan sát không có accidental acceptance từ unknown namespace.

### 10.4. Phase 3 — canary cohort

AS phát opaque token cho một Client/test cohort nhỏ. RS chỉ cho phép opaque namespace của cohort đã cấu hình. Kiểm:
- End-to-end token issuance và introspection.
- Audience/resource binding.
- Scope mapping và domain authorization.
- p95/p99, AS QPS/cache hit, caller auth errors.
- Revocation probe và outage fail-closed.
- Client refresh behavior và token storage.

### 10.5. Phase 4 — mở rộng cohort

Mở dần theo Client/service/tenant/region. Sau mỗi batch, chờ quan sát đủ cửa sổ traffic, expiry và refresh cycles; không tăng nhanh chỉ vì vài synthetic probes pass.

### 10.6. Phase 5 — opaque preferred, legacy drain

Ngừng cấp JWT mới cho cohort đã migrate; vẫn accept JWT legacy chỉ trong cửa sổ drain có thời hạn. Theo dõi số legacy tokens còn được dùng, expiry distribution và unexpected legacy traffic.

### 10.7. Phase 6 — opaque-only

Khi exit criteria thỏa:
- Không còn legacy JWT requests hợp lệ trong drain window.
- Old JWT tokens hết hạn/revoked theo policy.
- Tất cả Clients migrated và verified.
- Legacy trust/key removal approved.
- Negative tests chứng minh JWT bị reject.
- Rollback plan không phụ thuộc legacy acceptance.

Sau đó remove JWT validator/JWKS trust config, code, dependencies, secrets và dashboards liên quan.

## 11. Cohort selection và feature flags an toàn

### 11.1. Chọn cohort từ server-side registry

Cohort có thể dựa Client registration, tenant onboarding record, deployment ring hoặc API version. **Không** dựa vào untrusted request header X-Token-Type/X-Migration-Cohort do Client tự khai.

### 11.2. Feature flag schema minh họa

~~~yaml
migration:
  policy_version: "opaque-migration-v2"
  mode: "DUAL_VALIDATION"
  legacy_jwt:
    accept: true
    allowed_issuers:
      - "https://legacy-issuer.example.vn"
    resource_audience: "orders-api"
    sunset_at: "2027-03-01T00:00:00Z"
  opaque:
    accept: true
    introspection_profile: "orders-api-v1"
    allowed_as_id: "primary-as"
  cohorts:
    opaque_enabled_client_ids:
      - "orders-web-canary"
      - "mobile-app-canary"
~~~

Đây là config minh họa. Các IDs/URIs không phải credentials; vẫn cần validation schema, review, version control và exact issuer/client allowlist.

### 11.3. Không đặt token vào feature flag

Feature flag chọn policy cho Client/cohort đã biết, không lưu raw tokens, user IDs hoặc token fingerprints. Không cho Client tự điều khiển flag bằng query/header.

### 11.4. Feature flag changes là security changes

- Ai được bật/tắt?
- Có audit log/version?
- Có approval/dual control cho production?
- Thay đổi có atomic/consistent across replicas?
- Cache entries được phân vùng theo policy version?
- Có immediate kill switch cho compromised token path?

### 11.5. Kill switch theo path

Nếu opaque AS bị compromise hoặc response validation sai, có thể disable opaque acceptance; nhưng legacy fallback chỉ được bật nếu JWT path còn trusted và rollback đã được review. Nếu legacy signing key compromised, kill switch phải reject JWT, không fallback.

### 11.6. Client registration và audience mapping

Không dùng Client ID như audience. Client ID định danh caller/application; audience xác định resource token dành cho. Cấu hình cohort phải giữ hai khái niệm riêng.

## 12. Client migration: đổi issuance, storage và refresh behavior

### 12.1. Client không được decode opaque token

Opaque token không phải JWT; Client không nên decode claims, dựa vào token shape hoặc parse scope/exp từ chuỗi. Nếu Client cần biết thời gian refresh, dùng token response metadata được AS cung cấp theo OAuth contract và giữ server-side policy.

### 12.2. Token storage

- Browser: ưu tiên BFF/session architecture nếu phù hợp; không lưu token lâu trong localStorage khi có phương án an toàn hơn.
- Mobile: OS secure storage/Keychain/Keystore, bảo vệ backup/debug.
- Backend confidential Client: secret manager/secure token cache, access controls.
- CLI/desktop: OS credential store, short-lived credentials.
- Không ghi access/refresh token vào app logs, crash reports, analytics hoặc support tickets.

### 12.3. Refresh flow

Opaque access token hết hạn không tự refresh. Client dùng refresh token qua token endpoint theo grant/rotation policy; RS không nhận refresh token thay access token.

### 12.4. Token refresh race

Khi nhiều requests cùng dùng token gần hết hạn, Client có thể tạo refresh storm. Dùng single-flight/serialized refresh per session, handle invalid_grant theo policy và không retry vô hạn.

### 12.5. Client không được suy quyền từ JWT claims cũ

Sau migration, Client không còn decode scopes từ access token. API responses/authorization failures cần contract phù hợp; không để UI tin token cũ và cho rằng có quyền thao tác.

### 12.6. Clock và token response metadata

Nếu AS trả expires_in, Client dùng metadata này cho refresh scheduling với safety margin; không lấy exp bằng cách decode opaque string. Server-side RS vẫn là authority cho validation.

### 12.7. Backward compatibility

Client version cũ có thể assume JWT claims. Trước khi cohort nhận opaque tokens, xác nhận mọi Client code path không parse JWT-only fields và có test token refresh/logout/revoke.

## 13. Endpoint architecture cho dual validation

### 13.1. Một endpoint nhận cả hai formats

Có thể nếu classifier server-side unambiguous và cả hai validators đều strict. Common AuthorizationManager/domain policies áp sau cả hai.

### 13.2. Separate route/host trong migration

Một số hệ thống chọn:
- api-legacy.example.vn với JWT-only policy.
- api.example.vn với opaque-only policy.

Điều này giảm ambiguity nhưng tăng routing/client config burden. Không để legacy host tồn tại lâu hơn sunset; bảo vệ cả hosts bằng same domain policy.

### 13.3. Separate SecurityFilterChains

Spring Security có thể dùng nhiều SecurityFilterChains/ServerSecurityWebFilterChains với ordered matchers. Mỗi chain cần:
- Explicit path/host matcher.
- Đúng validator.
- Đúng required audience/scopes.
- Default deny cho path chưa định nghĩa.
- Negative tests đảm bảo request không rơi vào chain yếu hơn.

### 13.4. Tránh chain fallback mơ hồ

Nếu first chain không match, request có thể rơi vào chain tiếp theo. Kiểm matcher order, catch-all chain và actuator/admin routes. Một legacy chain rộng có thể vô tình nhận opaque token hoặc route mới.

### 13.5. Same Authorization header

JWT và opaque thường đều dùng Authorization: Bearer. Không thể dựa scheme name để phân biệt. Classifier phải dựa namespace contract được AS bảo đảm hoặc route/cohort server-side, không dựa user-provided flag.

### 13.6. Backend direct access

Nếu Gateway chọn auth path nhưng backend có thể gọi trực tiếp, backend phải tự enforce token classification/validation hoặc chỉ nhận authenticated identity qua cryptographically trusted proxy protocol. Network isolation alone không chứng minh identity.

## 14. Common authorization policy và migration parity

### 14.1. Normalize thành common principal

Sau khi một validator trả verified principal, áp một authorization layer chung:
- Exact issuer/resource identity.
- Exact scope set.
- Subject/client identity namespace.
- Tenant/delegation metadata.
- Token expiration/freshness.
- Sender binding.
- Domain object ownership.

### 14.2. Policy parity matrix

| Policy | JWT legacy | Opaque new | Required parity |
|---|---|---|---|
| orders:read | Verified claim | AS scope | Same endpoint permission |
| orders:cancel | Verified claim | AS scope | Same required grant |
| orders:export | Read AND export | Read AND export | Same AND logic |
| tenant Alpha | Trusted claim | Trusted AS metadata | Same tenant isolation |
| owner/delegation | Domain registry | Domain registry | Same object check |
| wrong audience | JWT aud reject | Introspection aud reject | Both reject |
| expired | JWT exp reject | AS/profile exp reject | Both reject |
| wrong token class | JWT typ/profile reject | AS token class/profile reject | Both reject |
| sender proof | JWT-bound profile | Opaque cnf/profile | Same proof strength or separate cohort |

### 14.3. Không hạ policy xuống path yếu hơn

Nếu JWT legacy thiếu tenant claim còn opaque profile có tenant_id, không tự bỏ tenant check cho tất cả để parity. Hãy define legacy-compatible domain lookup/registry, hoặc retire legacy route; common policy không thể thấp hơn risk baseline chỉ để cả hai pass.

### 14.4. Scope mapping

JWT claim có thể tên scp, scope hoặc authorities tùy issuer; introspection dùng scope metadata theo RFC/profile. Mỗi adapter phải map đúng sang normalized scope identifiers; không prefix wildcard, không lấy role tùy ý làm scope.

### 14.5. Error semantics

Token invalid/profile invalid → authentication failure (thường 401). Token hợp lệ nhưng thiếu required scope → 403 insufficient_scope. Tenant/object denial → 403 hoặc 404 concealment. AS unavailable → dependency error/fail closed. Giữ taxonomy chung nhưng reason source riêng.

### 14.6. Policy versioned, not duplicated

Không duy trì hai bản copy của domain authorization rules trong JWT/opaque adapters. Validators chỉ xác minh credential và normalize claims; một shared policy layer thực thi permission để tránh drift.

## 15. Cache isolation trong dual mode

### 15.1. Tách ba caches

- **JWT JWKS cache:** Public signing keys theo trusted issuer/kid.
- **JWT revocation/claims cache:** Nếu có, theo JWT profile và jti/issuer, TTL bounded.
- **Opaque positive introspection cache:** AS-verified active/metadata theo token-specific identity và trust context.

Không dùng một cache key namespace chung cho cả ba.

### 15.2. Opaque cache key

~~~text
opaqueKey = HMAC-SHA256(cacheSecret, rawOpaqueToken)

cacheNamespace = encode(
  trustedAS,
  introspectionCaller,
  resourceAudience,
  tokenProfileVersion,
  policyVersion,
  opaqueKey
)
~~~

HMAC fingerprint vẫn là sensitive correlation value; không log/export. Raw token không nên xuất hiện trong heap dump/diagnostic artifacts.

### 15.3. JWT cache key

JWT public key cache theo issuer + kid; không dùng token claims chưa verified làm cache identity. Nếu cache validated JWT claims, partition theo issuer/audience/policy and token identifier với privacy controls, hard expiration.

### 15.4. TTL semantics khác nhau

JWKS key TTL điều khiển key refresh/rotation, không phải token revocation TTL. Opaque positive TTL điều khiển revoke lag. Không dùng cùng TTL vì tiện cấu hình.

### 15.5. Cache invalidation khi policy thay đổi

Migration policy version, audience mapping hoặc scope mapping change có thể cần invalidate entries của path tương ứng. Opaque cache không được dùng lại dưới legacy namespace; JWT cache không được mang principal sang opaque.

### 15.6. Cache hit vẫn re-check common policy

Nếu common domain policy thay đổi tenant/owner, request vẫn phải kiểm. Sender-bound proof vẫn kiểm từng request. Token expiration phải được kiểm cả trên cache hit.

### 15.7. Cache outage

Nếu cache down, có thể bypass cache gọi trusted AS trong bounded budget, hoặc fail closed. Không fallback sang JWT validator chỉ vì opaque cache/AS lỗi; đó là token confusion/downgrade.

## 16. Revocation và drain legacy JWT

### 16.1. JWT local validation không đồng nghĩa token còn active

JWT có signature đúng và exp còn hạn vẫn có thể đã bị revoke ở AS. Legacy path cần cơ chế đã document:
- Short access-token lifetime và chấp nhận revoke lag.
- Denylist/jti lookup có TTL.
- Revocation event feed có consistency/ordering guarantees.
- Introspection overlay cho high-risk actions.
- Key-level emergency revoke khi signing key bị compromise.

### 16.2. Không giả định key rotation revoke một token cụ thể

JWKS rotation thay đổi signing keys. Nếu old public key vẫn được trust, JWT ký bằng key cũ có thể pass đến exp. Remove old key có thể revoke **toàn bộ tokens ký bằng key đó**, ảnh hưởng blast radius lớn. Cần overlap/retirement theo plan, không chỉ xóa key khi thấy JWT issuance dừng.

### 16.3. Legacy drain window

Đặt drain window dựa trên maximum legacy token lifetime còn lại, refresh behavior, clock skew/leeway, denylist propagation, Client offline/mobile usage và emergency revocation requirements. Không chọn một thời hạn tùy ý rồi tuyên bố hết token cũ.

### 16.4. Ngừng issuance trước acceptance

1. AS ngừng cấp JWT mới cho migrated cohort.
2. Client đổi sang opaque tokens và refresh theo flow.
3. RS tiếp tục accept legacy JWT trong bounded drain window.
4. Theo dõi legacy request count đến zero hoặc residual đã giải thích.
5. Revoke hoặc chờ hết legacy token lifetime.
6. Disable JWT acceptance.
7. Remove legacy JWKS trust/key config sau approval.

### 16.5. Đo revocation lag

Dùng synthetic JWT và opaque token trong staging/test tenant để đo AS revoke đến RS deny, JWKS key removal, denylist/event propagation, positive cache expiry và multi-region consistency. Không dùng live user tokens trong test artifacts.

### 16.6. Key compromise là emergency, không phải migration bình thường

Nếu JWT signing key bị compromise, không đợi drain window. Kích hoạt emergency key revocation, chặn legacy path và force Client migration/reauth theo incident plan. Availability không biện minh giữ key đã compromise.

## 17. Migration observability: đo hai paths riêng biệt

### 17.1. Metrics tối thiểu

| Metric | Dimensions an toàn | Ý nghĩa |
|---|---|---|
| token_validation_total | path, outcome, service | JWT vs opaque usage/success |
| jwt_validation_failure_total | reason enum, issuer ID allowlist | Signature/issuer/aud/exp failures |
| opaque_introspection_total | AS ID, outcome | Introspection volume/availability |
| opaque_introspection_latency | AS ID, bounded outcome | Remote dependency latency |
| opaque_cache_hit_ratio | AS/resource class | Cache effectiveness |
| migration_client_cohort_requests | registered cohort ID if approved | Client migration progress |
| legacy_jwt_requests_total | route template, service | Remaining legacy traffic |
| opaque_requests_total | route template, service | Opaque adoption |
| authorization_denials_total | reason, policy version | Common policy behavior |
| token_profile_rejections_total | profile reason enum | aud/exp/type mismatches |
| validation_unavailable_total | path, dependency error class | Availability failures |

Metric names là đề xuất, không mặc định Spring/OTel. Không label theo raw token, fingerprint, subject, email, order ID hoặc arbitrary tenant ID.

### 17.2. Tỷ lệ migration

~~~text
opaque_share =
  opaque_authenticated_requests
  /
  (opaque_authenticated_requests + legacy_jwt_authenticated_requests)
~~~

Định nghĩa denominator rõ; loại public routes, unauthenticated requests và synthetic probes nếu không thuộc mục tiêu. Không dùng sampled trace count làm migration percentage.

### 17.3. Path failures cần tách

- JWT signature invalid.
- JWT issuer/audience/expiration invalid.
- Opaque active=false.
- Opaque AS unavailable/caller unauthorized.
- Unknown/ambiguous token classification.
- Common scope/tenant/owner denial.

Không gộp tất cả thành invalid_token vì remediation khác nhau.

### 17.4. Safe trace attributes

~~~text
token.validation.path = legacy_jwt | opaque
token.validation.outcome = valid | invalid | unavailable
migration.mode = DUAL_VALIDATION | OPAQUE_ONLY
migration.policy.version = opaque-migration-v2
authorization.reason = missing_scope | tenant_denied | owner_denied
~~~

Đây là custom low-cardinality attributes. Không ghi token, raw claims, user identity hoặc full AS response.

### 17.5. Không log Authorization header

JWT có thể chứa PII/claims, opaque token là bearer secret. Cả hai đều không được đưa vào logs/traces, kể cả prefix/hash. Auto-instrumentation phải tắt header/body capture cho auth endpoints.

### 17.6. Audit khác traces

Nếu cần audit subject/action, dùng secure audit pipeline với access controls/retention và privacy review. Sampled traces không thay thế audit trail bắt buộc.

### 17.7. Alerts migration

- Opaque adoption không tăng sau rollout → Client issuance/compatibility.
- Legacy JWT traffic không giảm trước sunset → Client inventory/refresh behavior.
- Unknown classifier outcomes tăng → namespace/config bug hoặc abuse.
- Opaque AS caller 401/403 → RS machine credentials/config.
- active=false tăng trong khi AS healthy → Client grants/revoke/token class.
- JWT invalid signature tăng → key rotation, wrong issuer hoặc attack.
- Common policy denial tăng → scope/tenant rule migration.
- Both paths unavailable → deployment/config/network incident.

## 18. Không để telemetry tạo credential leak

### 18.1. Không ghi các dữ liệu sau

- Raw Authorization Bearer header.
- JWT compact string, dù chữ ký có vẻ public; claims có thể nhạy cảm và token là bearer credential.
- Opaque token hoặc prefix/suffix.
- Refresh token, authorization code, PKCE verifier.
- RS introspection Client secret, Basic header/private key.
- Full introspection response, raw JWT claims set.
- Token hash/fingerprint như metrics label.
- DPoP proof/private key, mTLS private key.
- Arbitrary user/tenant/object IDs trong trace/metric dimensions.

### 18.2. Safe events

~~~json
{
  "event": "token_validation",
  "service": "orders-api",
  "validation_path": "opaque",
  "outcome": "valid",
  "policy_version": "opaque-migration-v2",
  "http_route": "/api/orders/{id}"
}
~~~

~~~json
{
  "event": "token_validation",
  "service": "orders-api",
  "validation_path": "legacy_jwt",
  "outcome": "invalid",
  "reason": "wrong_audience",
  "policy_version": "opaque-migration-v2"
}
~~~

### 18.3. Traceparent và baggage

W3C traceparent là correlation, không identity. Baggage/tracestate từ Client là untrusted; không propagate credentials, user claims, tenant grants qua trust boundary sang AS hoặc third-party vendors.

### 18.4. Synthetic canaries

Tạo fake markers cho JWT-like token, opaque token, refresh token và RS secret trong isolated test. Kiểm logs, spans, collector queues, APM raw export, CI artifacts; nếu canary xuất hiện thì release fail.

### 18.5. Leak response

Ngừng source capture, hạn chế sinks, xác định exposure window và secret/token class, revoke/rotate theo incident policy, purge theo data lineage, kiểm positive cache/revoke lag và bổ sung regression tests. Dashboard masking không xóa raw storage.

## 19. Failure taxonomy và response semantics trong dual mode

### 19.1. Decision table

| Classifier/validation | Result | HTTP behavior thường gặp |
|---|---|---|
| Missing Bearer | No path | 401 challenge |
| Unknown/ambiguous namespace | Reject | 401 invalid_token hoặc invalid_request theo profile |
| Legacy JWT signature invalid | JWT path failure | 401 invalid_token |
| JWT issuer/audience/exp invalid | JWT path failure | 401 invalid_token |
| Opaque AS active=false | Opaque path invalid | 401 invalid_token |
| Opaque aud/exp/type invalid | Opaque profile invalid | 401 invalid_token |
| Valid token, missing scope | Common authorization deny | 403 insufficient_scope |
| Valid scope, wrong tenant/owner | Domain deny | 403/404 |
| JWT JWKS unavailable | Validation unavailable | Fail closed, API dependency mapping |
| Opaque AS timeout/TLS/429/5xx | Validation unavailable | Fail closed, API dependency mapping |
| AS caller HTTP 401/403 | RS–AS integration failure | Fail closed, ops alert |
| Policy/config missing | Deployment/config error | Not ready or fail startup |

### 19.2. Không fallback giữa paths khi dependency lỗi

Opaque token được phân loại opaque nhưng AS timeout thì không thử JWT validator. JWT được phân loại legacy nhưng JWKS unavailable thì không gửi tới introspection. Hai paths có trust contracts riêng.

### 19.3. Không map validation unavailable thành invalid_token

Nếu Client nhận 401 invalid_token khi AS timeout, có thể refresh/re-login lặp vô ích. Có thể trả 503 theo API contract nhưng cần test entry point/handler; framework không tự đảm bảo mọi exception cùng mapping.

### 19.4. Không map mọi denial thành insufficient_scope

Wrong tenant/owner, CSRF, WAF hoặc Gateway deny có thể trả 403/404 nhưng không phải OAuth scope error. Typed reasons giữ support/Client behavior chính xác.

### 19.5. Default deny

Nếu migration mode/config không load được hoặc classifier không xác định path an toàn, không cho protected request đi tiếp. Không dùng permissive fallback.

## 20. Rollback strategy: không quay lại trust path đã retire

### 20.1. Rollback trước OPAQUE_ONLY

Trong DUAL_VALIDATION/OPAQUE_PREFERRED, nếu opaque path lỗi, có thể tạm ngừng issuance/acceptance opaque cho cohort cụ thể **chỉ khi** legacy JWT trust còn an toàn, chưa hết sunset và rollback được risk owner phê duyệt.

### 20.2. Rollback sau OPAQUE_ONLY

Nếu JWT validator/key đã remove hoặc signing key compromised, không bật lại legacy path tùy tiện. Roll forward fix opaque path, khôi phục AS HA/credentials hoặc controlled maintenance.

### 20.3. Rollback checklist

1. Xác định affected cohort/route/AS/path.
2. Phân biệt classifier, JWT validator, opaque introspection, common policy hay network.
3. Kiểm legacy trust còn trong sunset và signing keys không compromise.
4. Chọn known-good versioned config/artifact.
5. Canary rollback một replica/cohort.
6. Verify audience/scope/tenant/expiry vẫn enforced.
7. Verify no fallback và no side effects.
8. Monitor 401/403/validation unavailable, cache, JWKS/AS QPS.
9. Ghi decision/risk owner và sunset impact.
10. Nếu rollback không an toàn, giữ fail closed/maintenance và fix forward.

### 20.4. Không rollback bằng permit-all

Không thay validator bằng authenticated(), trust gateway headers không xác thực hoặc tắt audience checks để phục hồi nhanh. Đó là bypass, không phải rollback.

### 20.5. Rollback config atomicity

Một fleet không được có classifier policy versions khác nhau ngoài rollout design. Có readiness/version gates, non-secret config checksum và ability pin previous release.

## 21. Opaque-only cutover và retire JWT trust

### 21.1. Exit criteria

- Opaque adoption đạt 100% cohort đã scope, sau khi loại synthetic/non-app traffic theo định nghĩa.
- Legacy JWT request count bằng 0 trong drain window hoặc residual đã được giải thích.
- Old JWTs hết hạn/revoked; no accepted legacy credentials remain.
- All Clients migrated và refresh/session flows verified.
- Opaque introspection capacity, availability, revocation lag và cache budgets pass.
- Security tests reject JWT tokens trên opaque-only endpoint.
- Rollback path không yêu cầu re-enable compromised legacy keys.
- Security/operations owners approve retirement.

### 21.2. Retire in order

1. AS ngừng issuance JWT cho cohort.
2. Chặn JWT path trên RS bằng versioned policy.
3. Theo dõi unexpected legacy traffic và reject.
4. Remove JWT validators/configuration.
5. Remove JWKS trust anchors nếu không còn consumers khác.
6. Revoke/retire old signing credentials theo AS lifecycle.
7. Xóa legacy caches/denylist integrations khi an toàn.
8. Xóa dependencies, dashboards, alerts, runbooks không còn dùng.
9. Update Client/API docs và architecture inventory.
10. Ghi closure/sunset evidence.

### 21.3. Không xóa JWKS nếu còn consumer khác

Issuer có thể phục vụ nhiều APIs/Clients. Chỉ retire trust material migration này sở hữu sau khi xác nhận không còn consumers khác; không phá hệ thống chung.

### 21.4. Opaque-only tests

- JWT legacy namespace → reject.
- Unknown/ambiguous token → reject.
- Valid opaque → pass profile then policy.
- Opaque active=false/expired/wrong audience → reject.
- AS unavailable → fail closed.
- No JWT JWKS fetch occurs.
- No fallback to legacy validator.
- New routes remain deny-by-default.

### 21.5. Theo dõi sau sunset

Giữ metric legacy rejection và unexpected traffic ở aggregate level trong khoảng giám sát phù hợp. Không giữ legacy validator chỉ để tạo metric; classifier có thể đếm namespace rejected trước khi drop credential, không log token.

## 22. Implement classifier và dispatch: chọn một path duy nhất

### 22.1. Contract của classifier

Classifier nhận raw Bearer value sau khi HTTP layer đã kiểm credential syntax, trả một enum:
- LEGACY_JWT: route tới legacy JWT validator.
- OPAQUE: route tới AS introspector.
- UNKNOWN: reject.

Classifier **không xác minh chữ ký, active state, issuer, audience hoặc quyền**.

### 22.2. Ví dụ namespace contract

Giả sử AS bảo đảm opaque tokens mới luôn có prefix ot1_ và legacy token là compact JWS đúng cấu trúc ba segments. Đây chỉ là ví dụ nếu AS contract đảm bảo hai namespaces không collision.

~~~java
package example.security.migration;

public enum TokenKind {
    LEGACY_JWT,
    OPAQUE,
    UNKNOWN
}

public final class MigrationTokenClassifier {

    public TokenKind classify(String token) {
        if (token == null || token.isBlank()
                || token.length() > 8192) {
            return TokenKind.UNKNOWN;
        }

        if (token.startsWith("ot1_")) {
            return TokenKind.OPAQUE;
        }

        if (looksLikeCompactJws(token)) {
            return TokenKind.LEGACY_JWT;
        }

        return TokenKind.UNKNOWN;
    }

    private boolean looksLikeCompactJws(String token) {
        int first = token.indexOf('.');
        if (first <= 0) {
            return false;
        }
        int second = token.indexOf('.', first + 1);
        return second > first + 1
            && second < token.length() - 1
            && token.indexOf('.', second + 1) < 0;
    }
}
~~~

Đoạn code chỉ minh họa routing. Compact JWS shape không phải verification; validator vẫn phải verify signature/claims. Nếu legacy format không có cấu trúc namespace đủ rõ, hãy dùng route/cohort server-side hoặc một classifier contract khác, không đoán từ chuỗi.

### 22.3. Dispatch pseudocode

~~~java
public VerifiedAccessPrincipal authenticate(String rawToken) {
    return switch (classifier.classify(rawToken)) {
        case LEGACY_JWT -> legacyJwtValidator.validate(rawToken);
        case OPAQUE -> opaqueTokenValidator.validate(rawToken);
        case UNKNOWN -> throw invalidCredential();
    };
}
~~~

Nếu JWT validator throw invalid signature, request bị reject. Nếu opaque validator timeout, request bị validation unavailable. Không gọi validator thứ hai trong catch block.

### 22.4. Prefix không phải secret hay authorization

Prefix ot1_ chỉ phân biệt namespace; attacker có thể tự tạo chuỗi mang prefix. AS introspection vẫn phải trả active=true và profile đúng. Tương tự một chuỗi trông như JWT không được tin trước khi verify.

### 22.5. Parser limits

Giới hạn token/header size, number of segments, Base64 decode sizes, nesting/depth và CPU. Reject control characters/whitespace bất thường theo Bearer/token profile. Không copy raw token vào exception message.

### 22.6. Unknown token metrics

Ghi classifier outcome=unknown và rate-limited counters. Không log token prefix/value. Một spike có thể là Client chưa migrate, wrong route hoặc token spray; phân tích cohort/route aggregates.

## 23. Tích hợp Spring Security: kiến trúc lựa chọn

Spring Security cung cấp các building blocks cho JWT Resource Server và opaque-token Resource Server, nhưng dual-format routing phải được thiết kế rõ ràng.

### 23.1. Option A — separate endpoint/host

- Legacy API path/host có JWT-only SecurityFilterChain.
- New API path/host có opaque-only SecurityFilterChain.
- Mỗi chain có exact matcher, audience và authorization rules.
- Default catch-all chain deny protected unknown paths.

Ưu điểm là classifier đơn giản, trust boundary rõ. Nhược điểm là Client phải chuyển endpoint, Gateway/routing và docs cần quản lý hai hosts trong drain window.

### 23.2. Option B — custom authentication dispatch

Một Bearer authentication entry path trích token một lần, classifier chọn JWT hoặc opaque AuthenticationProvider/AuthenticationManager. Cả hai provider trả một verified principal model chung.

Yêu cầu:
- Resolver/provider dispatch server-side.
- Mỗi token chỉ đi đúng một provider.
- Typed exceptions giữ invalid vs unavailable.
- No fallback giữa providers.
- Common authorization layer chạy sau authentication.
- Spring API/version đúng Servlet hoặc WebFlux.
- Raw Bearer integration tests chứng minh path selection.

### 23.3. Option C — trusted edge token exchange/broker

Gateway hoặc token broker có thể xác minh legacy credential và đổi sang một internal token format. Khi đó RS tin broker-issued identity/token theo một trust contract riêng, bao gồm signing keys, audience, expiry và network/authenticated-hop. Đây là kiến trúc khác, không phải tự nhiên được an toàn hơn.

### 23.4. Không cấu hình hai validators theo kiểu “ai pass thì pass”

Một Bearer token chỉ có một validation path xác định. Nếu hai independent filters/providers cùng cố authenticate và chain order quyết định validator, một malformed token có thể vô tình pass qua validator yếu hơn. Test explicitly unknown/ambiguous/invalid JWT and inactive opaque tokens.

### 23.5. Servlet vs WebFlux

Servlet thường dùng SecurityFilterChain, HttpSecurity, JwtDecoder và OpaqueTokenIntrospector. WebFlux dùng SecurityWebFilterChain, ServerHttpSecurity, ReactiveJwtDecoder và ReactiveOpaqueTokenIntrospector. Không gọi synchronous introspection trong reactive event loop.

### 23.6. Method security và domain policy

Sau normalized principal, dùng method security hoặc domain service chung. Method security không thay tenant/object lookup filter; controller/route guard và repository authorization đều cần được kiểm.

### 23.7. Version-specific implementation

Tên builder, AuthenticationManagerResolver/provider composition và exception mapping thay đổi theo Spring Security versions. Không copy code Servlet sang WebFlux; pin Boot BOM và test thực với raw Authorization header.

## 24. Migration configuration: versioned, reviewed và fail closed

### 24.1. Ví dụ config không chứa secrets

~~~yaml
migration:
  mode: DUAL_VALIDATION
  policy-version: opaque-migration-v2
  legacy-jwt:
    enabled: true
    issuer-id: legacy-issuer
    issuer-uri: https://legacy-issuer.example.vn
    jwk-set-uri: https://legacy-issuer.example.vn/.well-known/jwks.json
    audience: orders-api
    accepted-algorithms:
      - RS256
    sunset-at: "2027-03-01T00:00:00Z"
  opaque:
    enabled: true
    as-id: primary-as
    introspection-uri: https://auth.internal.example.vn/oauth2/introspect
    audience: orders-api
    require-expiration: true
    positive-cache-max-ttl: 5s
    revocation-lag-budget: 5s
  classifier:
    opaque-prefix: "ot1_"
    legacy-format: "compact-jws"
    reject-unknown: true
    fallback-between-paths: false
~~~

Đây là minh họa, không phải schema Spring Boot built-in. Tất cả fields cần typed configuration class, startup validation, schema tests và review.

### 24.2. Secret configuration tách riêng

~~~text
OAUTH_RS_CLIENT_ID = orders-resource-server
OAUTH_RS_CLIENT_SECRET = injected from approved secret manager
JWT_JWKS_URI = configured trusted endpoint
JWT_TRUST_ANCHORS = managed via platform config
~~~

Không đưa actual secrets vào Git, Helm values, ConfigMap, image hoặc test fixture. JWT JWKS public keys không phải signing private keys; signing private keys chỉ nằm ở AS.

### 24.3. Startup validation

- Mode nằm trong enum allowlist.
- Legacy issuer/JWKS endpoint exact trusted configuration.
- Opaque introspection endpoint HTTPS/allowlisted.
- RS caller credentials present và đúng method.
- Audience và token namespace non-empty.
- Prefix không collision theo AS issuance contract.
- Sunset date có giá trị tương lai trong rollout phase.
- Fallback-between-paths luôn false.
- TTL không vượt exp/revocation budget.
- Unknown mode/config không mở permitAll.

### 24.4. Change control

Production mode/prefix/issuer/audience/sunset changes là security-sensitive config. Cần code/config review, approval, audit, staged rollout và rollback. Không cho operator tùy tiện thay endpoint thành URL do ticket/request cung cấp.

### 24.5. Config drift

Mỗi replica expose non-secret migration policy version trong info/metrics; readiness gate có thể yêu cầu expected version. Không expose secrets hoặc raw config endpoints ra Internet.

## 25. Cohort rollout và client compatibility

### 25.1. Chọn cohort từ registry

Cohort dựa trên registered Client, service, deployment ring hoặc tenant onboarding record. Không dựa vào untrusted X-Migration-Cohort do caller gửi.

### 25.2. Phân nhóm

- Internal synthetic Client.
- Employee/test Client có dữ liệu cô lập.
- Một confidential backend Client.
- Một mobile/web cohort có release version được biết.
- Tenant/region batches theo capacity và compliance.

Không mở rộng cho cohort chưa xác minh Client storage/refresh behavior.

### 25.3. Canary gates

Mỗi cohort chỉ tăng khi:
- Opaque issuance và introspection pass.
- Audience/scope/domain policy parity pass.
- AS caller auth/TLS không lỗi.
- 401/403 distribution phù hợp baseline.
- p95/p99, AS QPS, cache hit, connection pools ổn định.
- Revocation lag probe pass.
- No token leak/side effects.

### 25.4. Wait for refresh cycles

Một Client có thể tiếp tục dùng JWT access token đến exp dù đã cập nhật config. Chờ refresh cycles và maximum old-token lifetime trước khi kết luận cohort migrated.

### 25.5. Mobile/offline clients

App có thể offline nhiều ngày và quay lại với legacy token/session. Contract phải xử lý old app versions, minimum supported version, forced upgrade/re-auth và sunset communications; không giữ legacy validation vô hạn.

### 25.6. Rollout order

Migrate Clients/AS issuance policy theo từng cohort và deploy RS dual-capable trước. Khi Client bắt đầu nhận opaque tokens, RS phải đã có opaque validator, AS caller credentials và monitoring. Không bật opaque issuance trước khi RS path sẵn sàng.

### 25.7. Do not infer adoption from issuance alone

AS phát opaque token không chứng minh Client thực sự gửi token đó tới APIs. Đo authenticated request path theo cohort, phân biệt issuance, refresh và Resource API usage.

### 25.8. Stop/hold conditions

Giữ rollout nếu AS caller unauthorized, unknown classifier tăng, wrong audience, policy denial bất thường, p99 vượt SLO, cache/revocation lag vượt budget hoặc leak canary xuất hiện. Không tăng cohort để “lấy thêm sample” khi security invariant fail.

## 26. Test strategy cho dual validation

Một test suite phải chứng minh **mỗi credential chỉ đi đúng một path**, hai paths cùng enforce policy và migration có thể kết thúc.

### 26.1. Unit tests cho classifier

- Explicit legacy JWT namespace → LEGACY_JWT.
- Explicit opaque prefix → OPAQUE.
- Missing/empty/oversized → UNKNOWN/reject.
- Ambiguous namespace → reject.
- JWT compact structure nhưng signature invalid → vẫn JWT path rồi reject.
- Opaque prefix nhưng AS active=false → opaque path rồi reject.
- Unknown token không gọi validator nào.
- Không log token value.

### 26.2. Unit tests cho từng validator

JWT:
- Signature valid/invalid, unsupported alg, wrong kid, JWKS outage.
- Wrong issuer/audience, expired/nbf future, wrong token class.
- Scope wrong type, missing tenant profile, malformed claims.

Opaque:
- AS active=true/false, wrong audience, expired, missing required metadata.
- RS caller HTTP 401/403, timeout/TLS/429/5xx.
- Scope string conversion, wrong JSON type, oversized response.
- Positive cache hard TTL, exp boundary, revoke lag.

### 26.3. Common policy tests

Dùng cùng fixtures normalized principal từ hai paths:
- Same grants → same route decision.
- Read-only không cancel.
- Export cần read AND export.
- Wrong tenant/owner bị deny.
- Same subject từ khác issuers không tự merge.
- Unknown scopes/roles không tự nâng quyền.
- Denied writes không side effects.

### 26.4. Test không được mock quá sâu

Mock principal injection hữu ích cho common authorization unit tests, nhưng không chứng minh JWT signature/JWKS, raw Bearer classifier, AS introspection HTTP, response conversion hoặc filter chain selection. Cần integration tests cho các boundaries đó.

### 26.5. Positive và negative controls

Một negative test 403 phải có valid authentication, correct CSRF setup nếu cần và domain fixture cho phép operation để chứng minh đúng scope guard đang deny. Một test 401 phải assert no controller/domain invocation.

## 27. Integration tests: raw Bearer qua đúng validation path

### 27.1. Test harness

Dùng WebTestClient cho WebFlux hoặc MockMvc/TestRestTemplate phù hợp Servlet, gắn security filter chain thật. AS HTTP stub và JWKS test server phải có endpoints/certificates cô lập, synthetic tokens và test credentials.

### 27.2. Path assertion

Một raw Bearer request gửi token JWT hợp lệ:
- JWT validator được gọi.
- Opaque introspector không được gọi.
- JWKS/key cache được dùng đúng issuer.
- Common policy nhận normalized principal path=LEGACY_JWT.

Một opaque token:
- Opaque introspector được gọi đúng một logical operation.
- JWT validator không được gọi.
- AS request đúng URI/form/caller authentication.
- Common policy nhận path=OPAQUE_INTROSPECTION.

### 27.3. No fallback assertions

- JWT malformed/signature invalid → reject; opaque introspector call count vẫn 0.
- Opaque active=false → reject; JWT validator call count vẫn 0.
- Opaque AS timeout → validation unavailable; JWT validator call count vẫn 0.
- JWKS unavailable → validation unavailable; opaque introspector call count vẫn 0.
- Unknown classifier → cả hai call counts bằng 0.

### 27.4. AS HTTP contract

Kiểm POST form-encoded token, caller auth, response active, scope mapping, aud/exp/custom profile fields. Không capture form body hoặc Basic credentials vào test logs/trace exporter.

### 27.5. JWT/JWKS contract

Dùng test keypair và JWKS stub, không dùng production signing private keys. Kiểm kid rotation, unknown kid throttling, issuer/audience và signature invalid. Test key private material chỉ tồn tại trong test fixture restricted.

### 27.6. Filter chain/route selection

Với nhiều SecurityFilterChains, kiểm từng route/host/method match đúng chain và không rơi vào legacy permissive chain. Có negative test cho unknown routes, actuator/admin endpoints và direct backend path.

### 27.7. No side effects

Authentication/authorization fail phải xảy ra trước business mutation; kiểm DB state, event publisher, downstream calls và file exports. Không chỉ assert HTTP status.

## 28. Resilience, cache và load tests trong migration

### 28.1. Dual path capacity

Đo JWT verification CPU/JWKS refresh và opaque introspection QPS/latency riêng. Khi rollout, AS load có thể tăng ngay cả khi tổng API request rate không đổi do opaque cache cold starts.

### 28.2. Cache stampede

Nhiều requests cùng opaque token miss có thể coalesce per key trên một instance. Nhiều unique tokens vẫn tạo unique introspection calls; single-flight không giải quyết token spray.

### 28.3. Chaos scenarios

- AS timeout/429/5xx.
- JWKS endpoint timeout/unknown kid.
- TLS CA/certificate rotation failure.
- Secret manager unavailable.
- Cache backend outage/eviction.
- Rolling deployment với empty local caches.
- Policy version mismatch giữa replicas.
- AS failover giữa regions.
- Client refresh storm.
- Token spray bằng random opaque/JWT-like strings.

### 28.4. Expected safe behavior

Không có principal từ dependency unavailable; không cross-path fallback; không mở default allow; retries bounded; cache không vượt hard TTL; metrics phân biệt path; business side effects bằng zero cho denied requests.

### 28.5. Load test metrics

- API throughput/p95/p99.
- JWT verifier CPU and JWKS refresh count.
- Opaque AS QPS/latency/429.
- Cache hit/miss/expired ratio.
- HTTP connection pool queue/concurrency.
- Retry/circuit/Bulkhead counters.
- Heap, thread/event-loop saturation.
- Validation failure vs unavailable rates.
- Per-cohort adoption.
- Trace exporter queue and dropped telemetry.

### 28.6. Không dùng production tokens trong load test

Dùng synthetic token corpus với token namespaces và test AS/JWKS. Không copy live tokens từ logs/cache để replay.

## 29. Runbook: tăng 401 trong dual mode

### 29.1. Phân loại trước khi thay đổi config

1. Xem migration mode/policy version/cohort/route.
2. Xác định classifier outcomes: legacy, opaque, unknown.
3. Với JWT path: signature, issuer, audience, exp, kid/JWKS.
4. Với opaque path: AS HTTP status, active result, caller auth, aud/exp/profile.
5. Phân biệt dependency unavailable với authoritative invalid token.
6. Kiểm Client issuance/refresh version và token class.
7. So rollout cohort với baseline và previous version.

### 29.2. Một số signatures

~~~text
JWT signature failures up + JWKS unknown-kid:
  Possible signing key rotation/issuer misconfiguration.

Opaque AS caller HTTP 401:
  RS machine credential/configuration problem.

Opaque AS HTTP 200 active=false:
  Token inactive/revoked/wrong token context.

Unknown classifier outcome:
  Token namespace or Client migration mismatch.
~~~

### 29.3. Remediation

- Wrong key/issuer config: fix trusted configuration and verify canary.
- AS caller credential: rotate using secret-manager playbook.
- Active=false: inspect AS grant/revoke/client token flow using synthetic test.
- Unknown namespace: validate AS prefix/route contract; do not add permissive fallback.
- Expired legacy JWT: allow normal Client refresh/re-auth; don't extend acceptance arbitrarily.

### 29.4. Không dùng 401 rate đơn độc làm AS outage

Random invalid tokens có thể làm 401 tăng trong khi AS hoạt động. SLO cần tách invalid credential traffic với validation-unavailable server failures.

## 30. Runbook: 403 tăng sau scope/policy migration

### 30.1. Xác định layer

- Authentication path có valid principal không?
- Scope mapping JWT vs opaque có cùng semantics?
- Route matcher có đúng order?
- AND/OR requirements có đổi?
- Method security có bật và đi qua Spring proxy?
- Tenant/owner data source có thay?
- Client registration/granted scopes có được migrate?
- Cache có giữ policy mapping version cũ?

### 30.2. So sánh cohort

Nếu JWT cohort pass còn opaque cohort deny:
- Kiểm AS scope response format.
- Kiểm custom claim/scope conversion.
- Kiểm missing-field policy.
- Kiểm opaque profile version/audience.
- Kiểm AS issuance grant vs Client request.
- Không union scope từ JWT cũ với opaque token mới.

### 30.3. Remediation

Roll forward common mapping hoặc sửa AS grant migration; rollback policy chỉ khi security review xác nhận safe. Không thay required scope thành authenticated hoặc bỏ tenant check để giảm 403.

### 30.4. Positive/negative verification

Token đủ scope từ mỗi path phải pass same policy. Token thiếu scope phải deny; wrong tenant/owner phải deny; no side effects. Kiểm error challenge nếu contract cần phân biệt insufficient_scope.

## 31. Runbook: opaque AS/JWKS outage khi đang dual validation

### 31.1. Không tự động fallback sang path khác

Opaque token đã phân loại opaque mà AS timeout thì không thử JWT. JWT đã phân loại legacy mà JWKS unavailable thì không introspect. Fallback có thể biến một credential của namespace này thành credential của trust path khác.

### 31.2. Khi một path lỗi

- Xác định cohort bị ảnh hưởng.
- Giữ fail closed cho tokens không verify được.
- Kiểm AS/JWKS health, DNS, TLS, caller credentials, quotas.
- Kiểm cache entries còn hard TTL và exp.
- Hạn chế retries, circuit breaker, Bulkhead.
- Nếu path còn lại được dùng cho một cohort riêng, không chuyển Client/token sang đó nếu không có migration contract.
- Cân nhắc maintenance/degraded response thay vì bypass.

### 31.3. Khi cả hai paths lỗi

Không có token nào mới được verify từ hai trust roots. Chỉ cache verified state còn freshness budget có thể được sử dụng theo policy. Requests còn lại fail closed; bảo vệ service capacity và phục hồi dependencies.

### 31.4. Sau recovery

Test valid/invalid tokens từng path, revoke lag, unknown classifier, cache expiry, no cross-path fallback, policy version và Client refresh. Đừng mở traffic toàn bộ chỉ vì health endpoint trả 200.

## 32. Runbook: signing key compromise hoặc token leak

### 32.1. JWT signing key compromise

- Xác định issuer/key ID/time window.
- AS rotate signing key và ngừng ký bằng compromised key.
- RS chặn compromised key theo emergency policy, cân nhắc impact trên toàn tokens.
- Không giữ old JWKS key vì compatibility nếu key đã compromised.
- Force affected Clients re-auth/refresh theo incident plan.
- Kiểm log/telemetry không chứa JWT compact strings.
- Verify all replicas cập nhật key/deny policy.

### 32.2. Opaque token leak

- Xác định token class/issuer/cohort, không in raw token trong ticket.
- AS revoke token hoặc session/grant liên quan.
- Kiểm positive cache hard TTL và targeted invalidation nếu có.
- Kiểm replay/access events bằng controlled audit.
- Đánh giá Client refresh token leak riêng.
- Verify RS deny sau revoke budget trên mọi replicas/regions.

### 32.3. RS introspection caller secret leak

Rotate/revoke machine credential, hạn chế AS introspection caller permissions, kiểm AS logs và access scope. Không nhầm với end-user token revocation.

### 32.4. Dual mode làm blast radius lớn hơn

Incident response phải chỉ rõ validator path, issuer, cohort và resources bị ảnh hưởng. Nếu chỉ một trust path compromised, disable path đó; không tự động route credential sang path còn lại.

## 33. Case study 1: malformed JWT bị fallback sang introspection

### 33.1. Bối cảnh

Một implementation thử JWT verifier. Nếu verifier throw bất kỳ exception nào, code gọi opaque introspector để “tương thích”:

~~~java
try {
    return jwtValidator.validate(token);
} catch (Exception invalidJwt) {
    return opaqueIntrospector.introspect(token);
}
~~~

### 33.2. Rủi ro

- Signature invalid JWT có thể được đưa sang một trust path khác.
- Opaque AS endpoint có thể không được thiết kế để nhận legacy malformed credentials.
- Error classification mất chính xác.
- Attacker có thể tìm cách khai thác namespace/parser differences.
- Opaque introspection QPS tăng do attacker gửi JWT-like garbage.
- Nếu AS có acceptance rule rộng, có thể tạo token confusion.

### 33.3. Khắc phục

Classifier phải route token theo server-defined namespace trước validation. JWT signature invalid thì reject; opaque token inactive/AS unavailable thì giữ opaque outcome. Không fallback giữa validators.

### 33.4. Test regression

Gửi JWT-shaped token có invalid signature:
- JWT validator được gọi đúng một lần.
- Opaque introspector không được gọi.
- Response invalid credential.
- Không có business side effect.
- Raw token không xuất hiện logs/traces.

**Bài học:** Compatibility không được tạo ra một đường xác minh dự phòng làm thay đổi trust contract.

## 34. Case study 2: hai validators union scopes và nâng quyền

### 34.1. Bối cảnh

Một Client trình token opaque mới chỉ có orders:read, nhưng application lưu JWT principal cũ trong session/cache cùng subject. Developer merge authorities để “không mất quyền khi chuyển đổi”.

~~~text
Legacy JWT principal:
  sub=user-42
  scope=orders:read orders:cancel

New opaque token:
  sub=user-42
  scope=orders:read

Bad merged principal:
  scope=orders:read orders:cancel
~~~

### 34.2. Vì sao sai?

Authorization phải gắn với **credential hiện tại**. Subject giống nhau không có nghĩa token/grant giống nhau. Một token mới bị downgrade/revoke scope không được kế thừa cancel permission từ token cũ.

### 34.3. Khắc phục

- Không merge Authentication/authorities giữa requests hoặc token generations.
- Cache per token/trust context, không theo subject.
- Clear old sessions/principals khi migration policy yêu cầu.
- Refresh flow cấp token mới theo AS grant.
- Shared policy chỉ đọc scopes từ verified principal của request hiện tại.

### 34.4. Regression tests

T1 JWT có cancel, T2 opaque chỉ read, cùng subject:
- T1 cancel pass nếu còn hợp lệ.
- T2 cancel deny 403.
- T2 không gọi JWT validator và không lấy cached T1 principal.
- Concurrent requests không share SecurityContext.

**Bài học:** Common principal normalization không có nghĩa hợp nhất grants giữa credentials.

## 35. Case study 3: rollout opaque trước khi RS sẵn sàng

### 35.1. Bối cảnh

AS bật opaque issuance cho mobile cohort, nhưng một số RS replicas chưa có introspection Client credentials hoặc chưa trust đúng AS CA. Một phần requests trả 503/401; một phần requests vẫn dùng JWT path.

### 35.2. Root cause

- AS issuance và RS acceptance rollout không đồng bộ.
- Deployment config versions không nhất quán.
- Secret manager propagation/Pod restart chưa hoàn tất.
- Canary chỉ kiểm một replica và không kiểm tất cả regions.
- Readiness không xác minh config version.

### 35.3. Khắc phục

Deploy dual-capable RS trước; canary AS opaque issuance trên test cohort; xác nhận tất cả replicas/regions có policy version, TLS trust, caller credentials và strict validator. Chỉ sau đó mở cohort.

### 35.4. Rollback

Tạm ngừng opaque issuance cho cohort bị ảnh hưởng nếu legacy trust còn safe; không đổi token classifier thành “unknown → JWT”. Khôi phục last-known-good version và tiếp tục fail closed với token không xác minh được.

**Bài học:** Rollout ordering là một security control, không chỉ là release management.

## 36. Anti-patterns trong dual validation

| Anti-pattern | Hậu quả | Cách đúng |
|---|---|---|
| Thử JWT, lỗi thì introspect | Downgrade/token confusion | Classify một path rồi reject on failure |
| Thử introspection, lỗi thì verify JWT | Trust fallback | No cross-path fallback |
| Client header chọn validator | Attacker điều khiển trust path | Server-defined namespace/route |
| Decode JWT nhưng không verify signature | Fake principal | Full JWT verification |
| Opaque prefix được coi là token valid | Forgery | AS introspection vẫn bắt buộc |
| Hai validators union scopes | Privilege escalation | One credential, one principal |
| Cache principal theo sub | Mượn authorities token khác | Per-token + trust context cache |
| Dùng JWT issuer làm opaque AS mặc định | Wrong trust root | Explicit issuer/AS mapping |
| active=true là allow all | Thiếu aud/exp/type/scope | Strict profile + authorization |
| JWT signature valid là không thể revoke | Revoke lag bị bỏ qua | Lifetime/denylist/introspection policy |
| JWT old key giữ vô hạn vì compatibility | Compromised key trust | Bounded key overlap/drain |
| JWKS TTL dùng như token revoke TTL | Sai semantics | Separate key cache and token state |
| Opaque cache dùng chung JWT cache | Cross-path bleed | Namespaced caches |
| Cache key theo Client ID | Scope/tenant bleed | Token-specific key |
| Cache hit bỏ qua exp | Expired token pass | Check hard TTL/exp on every hit |
| AS timeout trả fallback JWT principal | Authentication bypass | Fail closed |
| JWT JWKS timeout gửi token sang AS | Cross-path fallback | Validation unavailable |
| Opaque AS timeout trả 401 invalid_token | Sai semantics/retry loop | Dependency error mapping |
| AS caller 401/403 thành user scope deny | Sai trust boundary | RS–AS integration error |
| Missing scopes được map admin | Privilege escalation | No default grants |
| Prefix scope matching | Scope confusion | Exact authorities |
| Same sub từ hai issuers tự merge | Identity collision | issuer + subject namespace |
| Client parse opaque token | Client coupling/credential exposure | Treat as opaque |
| Migration feature flag do Client gửi | Policy manipulation | Trusted cohort registry |
| Dual mode không sunset | Attack surface vĩnh viễn | Explicit exit criteria |
| Retire JWT trước khi drain | Client outage | Bounded drain and expiry |
| Giữ JWT path sau key compromise | Continued attacker access | Emergency disable |
| Rollback sau opaque-only bật JWT tùy tiện | Reintroduce legacy trust | Fix forward or controlled maintenance |
| Unknown token namespace permitAll | Auth bypass | Reject unknown |
| Classifier dựa solely dấu chấm | Ambiguous routing | Contract-guaranteed namespace |
| Dual filters cùng chạy không test order | Wrong validator may win | Explicit resolver/provider dispatch |
| Separate chains thiếu catch-all deny | Route bypass | Ordered matchers + default deny |
| Telemetry log token prefix | Credential correlation/leak | Safe enums only |
| Sampled traces dùng tính adoption | Sai KPI | Aggregate metrics |
| Không test path call counts | Hidden fallback | Verify each validator invoked/not invoked |
| Không kiểm no side effects | Business mutation after deny | Domain/DB/event assertions |

## 37. Ma trận kiểm thử dual validation và migration

| Test case | Expected result |
|---|---|
| Valid legacy JWT namespace | JWT validator only |
| Valid opaque namespace | Opaque introspector only |
| Unknown token namespace | Reject; no validator call |
| Ambiguous namespace | Reject |
| JWT-looking malformed | JWT path reject; no opaque fallback |
| JWT invalid signature | Reject; no opaque fallback |
| JWT alg none/unsupported | Reject |
| JWT wrong issuer | Reject |
| JWT wrong audience | Reject |
| JWT expired/nbf future | Reject |
| JWT wrong token class | Reject |
| JWT unknown kid/JWKS unavailable | Typed unavailable; no opaque fallback |
| Opaque prefix but active=false | Reject; no JWT fallback |
| Opaque active=true correct profile | Normalize principal |
| Opaque wrong audience | Reject |
| Opaque expired/missing required exp | Reject |
| Opaque scope JSON malformed | Reject profile |
| Opaque AS timeout/TLS/429/5xx | Unavailable; no JWT fallback |
| AS caller 401/403 | RS–AS integration error |
| JWT and opaque same common scopes | Same authorization decision |
| Same subject but different issuer | Namespaced identity |
| Same subject JWT has cancel, opaque only read | Opaque cancel denied |
| Export read-only | Deny if AND(read,export) |
| Export export-only | Deny if AND(read,export) |
| Export read+export | Pass scope policy |
| Wrong tenant/owner | 403/404, no data |
| X-Token-Type header says opaque for JWT | Ignored/rejected |
| X-Tenant-ID says privileged tenant | No authority change |
| Prefix classifier collision | Startup/config contract fail |
| Oversized token | Reject before remote call |
| Random token spray | Bounded parsing/introspection |
| Opaque cache hit | No AS call if valid; still profile/domain checks |
| Opaque cache expired | Fresh AS validation |
| AS outage after cache TTL | Fail closed |
| JWT key rotation overlap | Only approved issuers/keys pass |
| Old JWT key retired | Old token reject |
| Signing key compromised | Emergency legacy disable |
| Policy version changes | Cache invalidation/remap |
| Dual feature flag mismatch across replicas | Readiness/release gate detects |
| Opaque issuance before RS rollout | Release gate blocks |
| Mobile old Client refresh | Documented drain/sunset behavior |
| Client assumes JWT claims | Client compatibility test fails |
| Raw Bearer through Spring filter | Correct resolver/provider path |
| Unknown route/security chain | Default deny |
| Direct backend path | Same authz or trusted proxy guarantee |
| AS HTTP body capture | Canary leak test fails |
| JWT token in logs/traces | Canary leak test fails |
| Two concurrent users | No SecurityContext bleed |
| Denied mutation | No DB update/event |
| Opaque-only state with JWT token | Reject, no JWKS fetch |
| Post-sunset legacy traffic | Aggregate rejection metric/alert |
| Rollback after key compromise | Legacy path remains disabled |

### 37.1. Evidence required

Không chỉ assert HTTP status. Cần:
- Validator call counts/path outcome.
- Normalized principal fields và source.
- Authorization decision/rule version.
- No fallback and no side effects.
- AS/JWKS request/response contract.
- Safe telemetry, no credential marker.
- Cache freshness and revocation behavior.

## 38. Checklist trước khi bật dual validation

### 38.1. Token classification và trust

- [ ] Có server-defined, non-ambiguous token namespace hoặc endpoint/route separation.
- [ ] Unknown/ambiguous token bị reject.
- [ ] Client không chọn validator qua header/query.
- [ ] Mỗi token chỉ đi một validation path.
- [ ] Validation failure không fallback sang path còn lại.
- [ ] JWT alg/issuer/audience/kid/exp/nbf/typ strict.
- [ ] Opaque AS caller auth/TLS/active/aud/exp/type strict.
- [ ] AS/JWKS trust roots được versioned.
- [ ] Common principal chỉ được tạo sau verification.
- [ ] Subject được namespaced bởi issuer.
- [ ] Không union authorities giữa tokens.

### 38.2. Authorization và domain

- [ ] Scope mapping JWT và opaque có contract/parity tests.
- [ ] Exact scope matching, AND/OR explicit.
- [ ] Default deny trên unknown routes/methods.
- [ ] Tenant/object ownership kiểm ở domain layer.
- [ ] Sender binding DPoP/mTLS được kiểm mỗi request nếu áp dụng.
- [ ] Denied write không có side effects.
- [ ] 401/403/404/dependency errors phân biệt đúng.

### 38.3. Migration operations

- [ ] State machine có owner, phase và sunset date.
- [ ] AS ngừng JWT issuance trước khi drain/retire legacy.
- [ ] Cohort selection dựa trusted registry.
- [ ] Canary có synthetic tests và production guardrails.
- [ ] Opaque AS capacity và cache budgets được đo.
- [ ] Legacy JWT revoke/key retirement semantics rõ.
- [ ] Opaque positive TTL không vượt exp/revoke lag.
- [ ] JWT JWKS cache tách opaque introspection cache.
- [ ] Secret rotation/rollback plan được diễn tập.
- [ ] Rollback không re-enable compromised trust.
- [ ] Opaque-only exit criteria được phê duyệt.
- [ ] Legacy validator/code/keys có removal owner.

### 38.4. Observability và release

- [ ] Metrics path/outcome/cohort low-cardinality.
- [ ] 401 invalid tách AS/JWKS unavailable.
- [ ] Không log JWT/opaque/refresh token hoặc secrets.
- [ ] Traces không capture Authorization/body/full claims.
- [ ] Synthetic canary leak tests qua toàn telemetry pipeline.
- [ ] Raw Bearer integration tests verify dispatch/no fallback.
- [ ] Cache/revocation/chaos/load tests pass.
- [ ] Config versions nhất quán giữa replicas.
- [ ] Runbooks 401/403/outage/key compromise được review.
- [ ] Security owner ký duyệt sunset và residual risk.
- [ ] Không release nếu unknown token path được permit hoặc fallback.

## 39. Câu hỏi tự kiểm tra và bài tập

### 39.1. Câu hỏi lý thuyết

1. Dual validation trong migration JWT sang opaque token giải quyết vấn đề gì?
2. Vì sao dual mode cần sunset date?
3. JWT signature validation và opaque introspection khác nhau thế nào?
4. Vì sao active=true chưa đủ để cấp quyền?
5. Vì sao không thử JWT rồi fallback sang introspection?
6. Token format/prefix có chứng minh credential hợp lệ không?
7. Vì sao Client không được chọn validator qua request header?
8. Nếu JWT-looking token signature invalid, path nào phải xử lý?
9. AS opaque token prefix hợp lệ nhưng active=false thì sao?
10. Issuer namespace liên quan subject identity collision thế nào?
11. Vì sao không union scopes giữa JWT và opaque principals?
12. Common principal model cần fields nào để không mất trust context?
13. JWT offline validation có thể nhận biết revocation tức thời không?
14. JWKS key rotation khác token revocation TTL thế nào?
15. Vì sao opaque cache và JWKS cache phải tách namespace?
16. Hard TTL và sliding TTL khác nhau thế nào?
17. Nếu AS timeout trên opaque path, có được thử JWT không?
18. Nếu JWKS timeout trên JWT path, có được introspect không?
19. Khi nào hard cutover tốt hơn dual mode?
20. Rollback sau khi JWT signing key compromise có an toàn không?
21. Vì sao token prefix classifier cần contract không collision?
22. Vì sao structural JWT parsing chỉ là routing hint?
23. Cách kiểm AS caller 401 khác end-user invalid token?
24. Tại sao common policy cần exact scope matching?
25. Vì sao scope không thay tenant/object authorization?
26. Client nên refresh opaque token dựa metadata nào?
27. Vì sao Client không decode opaque access token?
28. Tại sao mobile offline clients làm drain window phức tạp?
29. Migration adoption metric nên dùng dữ liệu nào?
30. Vì sao sampled trace count không phải adoption KPI?
31. Cách test path dispatch qua raw Bearer header?
32. Vì sao unknown token phải reject trước remote call?
33. Khi nào có thể dùng separate SecurityFilterChains?
34. Security risk của two chains thiếu catch-all deny?
35. Cache hit có bỏ qua DPoP proof được không?
36. Vì sao issuer + subject tốt hơn subject đơn lẻ?
37. Khi nào JWKS old key removal có blast radius lớn?
38. Opaque-only exit criteria gồm những gì?
39. Khi nào phải emergency disable legacy JWT path?
40. Một migration release test cần chứng minh điều gì ngoài HTTP status?

### 39.2. Bài tập 1 — thiết kế token classifier

AS cam kết:
- Legacy JWT là compact JWS.
- Opaque token mới luôn có prefix ot1_.
- Không có opaque token nào bắt đầu bằng prefix ot1_ nhưng lại là legacy JWT.

Viết classifier có size limits và UNKNOWN state. Thiết kế tests cho valid JWT shape, invalid signature, opaque inactive, unknown, ambiguous, oversized và no fallback. Giải thích vì sao prefix/structure chỉ định tuyến.

### 39.3. Bài tập 2 — common authorization parity

Hai principals đã verified:
~~~text
JWT:
  issuer=legacy-issuer
  subject=user-42
  scopes=orders:read orders:cancel
  tenant=alpha

Opaque:
  issuer=primary-as
  subject=user-42
  scopes=orders:read
  tenant=alpha
~~~

Thiết kế tests chứng minh GET read được phép theo cả hai; POST cancel chỉ JWT credential được phép nếu legacy còn valid; opaque token không thừa hưởng cancel. Nêu vì sao cùng subject không được union grants.

### 39.4. Bài tập 3 — migration state machine

Đề xuất phase/state, owner, entry/exit criteria, canary cohort, sunset date và rollback rules. Xử lý tình huống mobile Client offline 30 ngày nhưng legacy JWT max lifetime 15 phút và refresh session còn tồn tại; phân biệt access token drain với refresh/session migration.

### 39.5. Bài tập 4 — AS outage và no fallback

Opaque token được classifier route opaque; AS timeout 800ms. Viết test chứng minh:
- Opaque introspector call đúng một lần theo retry policy.
- JWT validator không được gọi.
- No principal/no domain side effect.
- Typed validation unavailable.
- Cache entry hết hard TTL không được kéo dài.
- API error response đúng application contract.

### 39.6. Bài tập 5 — rollout key rotation

Legacy JWT signing key K1 sắp retire, K2 đã phát hành. Xây timeline JWKS overlap, AS stop-signing K1, RS trust K1/K2, drain JWTs ký K1, remove K1. Nêu emergency behavior nếu K1 bị compromise trước sunset và cách đo affected cohort mà không log tokens.

### 39.7. Bài tập 6 — rollout dashboard

Đề xuất dashboard cho opaque share, legacy JWT share, unknown classifier, JWT invalid signature, opaque active=false, AS unavailable, common scope denial, policy version, AS QPS/cache hit và revoke lag. Giải thích denominator và cardinality.

### 39.8. Bài tập 7 — rollback decision

Opaque path lỗi sau khi 70% Clients migrated. Legacy JWT key còn trusted, không compromise, drain window còn 5 ngày. Xây rollback an toàn cho cohort lỗi. Sau đó thay điều kiện: key K1 bị compromise. Giải thích tại sao cùng một rollback không còn được phép.

### 39.9. Bài tập 8 — opaque-only retirement

Viết exit checklist để remove JWT verifier, JWKS trust, key cache, old Client docs, alerts và dependencies. Test JWT legacy namespace bị reject và không có fallback. Nêu cách kiểm còn consumer JWKS khác trước khi xóa trust anchor dùng chung.

## 40. Kết luận và tài liệu tham khảo

**Dual validation** giúp chuyển dần JWT sang opaque token mà không buộc mọi Client đổi đồng thời. Nó an toàn khi hai validation paths có trust contracts độc lập, classifier server-defined chọn đúng một path, cả hai tạo normalized principal chỉ sau verification, và shared authorization policy áp cùng audience/scope/tenant/ownership rules. **Không fallback giữa validators, không union scopes, không kéo dài cache vượt expiration/revocation budget.**

Migration phải đi qua inventory, staging, dual-capable RS, canary cohorts, opaque preferred, legacy drain và opaque-only retirement. Quan sát path-specific metrics, test raw Bearer dispatch/no fallback, bảo vệ telemetry, có rollback không tái bật compromised trust và một sunset date thực thi được.

### Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client, access token, scope và grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer header, invalid_token và insufficient_scope.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and token structure.
- [RFC 7515 — JSON Web Signature](https://www.rfc-editor.org/rfc/rfc7515): JWS signing and compact serialization.
- [RFC 7517 — JSON Web Key](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS key representation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active state and introspection metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint and propagation implications.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource audience restrictions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS caller auth and certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449): DPoP sender constraint and replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security guidance.
- [Spring Security — Servlet OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT validation.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque token introspection.
- [Spring Security — Reactive Resource Server JWT](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html): WebFlux JWT validation.
- [Spring Security — Reactive Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): WebFlux introspection.
- [Spring Security — Multiple HttpSecurity Instances](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): ordered filter chains and matchers.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): trace/span design.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): distributed trace propagation.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default and least privilege.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): credential storage and rotation.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): object-level authorization risks.

**Lưu ý phiên bản và phạm vi:** Ví dụ classifier, normalized principal và migration config là mô hình học thuật; API composition cho AuthenticationManagerResolver/providers/FilterChains phụ thuộc Spring Security version và Servlet/WebFlux stack. Token prefix chỉ dùng nếu AS contract bảo đảm namespace không collision. Số TTL/drain windows không phải giá trị mặc định; phải suy ra từ token lifetime, refresh behavior, revoke guarantees và SLO thực. Nội dung được viết tại **STEP 4**; Content QA/refactor chuyên môn thuộc STEP 6 chưa được thực hiện.
