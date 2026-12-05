# Introspection theo tenant cho opaque access token trong OAuth 2.0

## Mục tiêu học tập

Bài **“Introspection theo tenant”** thuộc chương **“Multi-tenant”** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** giải thích cách Resource Server (RS) xác minh **opaque access token** trong hệ thống phục vụ nhiều tổ chức/khách hàng (tenants). Sau bài này, bạn có thể:

- Phân biệt **tenant, issuer, Authorization Server, OAuth Client, Resource Server, audience, scope, subject** và **introspection caller**.
- Vẽ luồng xác minh **RFC 7662 Token Introspection** cho API đa tenant.
- Chọn giữa **AS chung** và **AS/realm riêng theo tenant**, với các giới hạn về trust, vận hành và metadata.
- Phân biệt **tenant routing hint** trong host/path với **tenant identity được AS xác minh**, chống truy cập chéo tenant.
- Chọn introspection endpoint/caller credential bằng **trusted registry**, không mở SSRF hoặc thử token ở mọi AS.
- Xác minh **active, tenant binding, issuer, audience, scope, expiry, token type, sender proof, membership và quyền dữ liệu**.
- Tích hợp **Spring Security OpaqueTokenIntrospector** và **AuthenticationManagerResolver** cho nhiều tenant.
- Thiết kế cache, revocation, offboarding, resilience và logs **tách theo ngữ cảnh tenant**.
- Xây test matrix, xử lý incident và checklist khi thêm một tenant mới.

> **Giả định:** `orders-api` phục vụ `tenant-a` và `tenant-b`; Client mang Bearer opaque access token do Authorization Server phát. Mọi host/token/issuer/subject/tenant trong bài là ví dụ giả lập. Trường `tenant_id`/`tenant_ids` trong introspection JSON là **extension theo hợp đồng AS–RS**, không phải field bắt buộc của RFC 7662. Code Spring Security minh họa Servlet stack và cần xác nhận API theo version sử dụng.

## 1. Tại sao multi-tenant làm token introspection khó hơn?

Một RS đơn tenant hỏi AS: “Token này có active và đủ quyền gọi API của tôi không?”. Một RS đa tenant còn phải hỏi:

1. Token thuộc **issuer/AS trust domain** nào?
2. Request được định tuyến tới **tenant nào**?
3. AS có xác nhận token ràng buộc với tenant đó không?
4. Token có đúng **audience/resource** và **scope** cho endpoint không?
5. Subject/Client hiện còn quyền trong tenant đó không?
6. Object/row đang đọc thực sự thuộc tenant nào?
7. Dữ liệu xác minh có còn hạn sau caching, revoke và đổi membership không?

### 1.1. Các định danh không được nhầm

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Tenant | `tenant-a` | Ranh giới tổ chức/dữ liệu mà request muốn truy cập. |
| Issuer | `https://auth.example.test` | Nguồn phát token được RS tin cậy. |
| RS/Audience | `orders-api` | Protected resource và đích của token. |
| OAuth Client | `shopping-web` | Client đã xin token. |
| Subject | `user-42` | Chủ thể theo grant. |
| Scope | `orders:read` | Quyền hành động được cấp. |
| Introspection caller | `orders-rs` | Định danh RS khi xác thực với AS. |
| Object tenant | `orders.tenant_id` | Tenant của bản ghi tại data layer. |

**Tenant ID không mặc nhiên là audience.** Một orders-api dùng chung audience `orders-api` cho nhiều tenant có thể cần thêm claim `tenant_id`. Có kiến trúc cấp audience riêng theo tenant, nhưng đó là quyết định AS–RS, không phải quy tắc OAuth bắt buộc.

### 1.2. Token active vẫn có thể sai tenant

Response AS:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "tenant_id": "tenant-a",
  "exp": 1893492600
}
~~~

Request:

~~~http
GET /t/tenant-b/api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <OPAQUE_TOKEN_TENANT_A>
~~~

Nếu RS chỉ kiểm tra `active:true` và `SCOPE_orders:read` thì token tenant-a có thể bị dùng để đọc tenant-b. **Phải đối chiếu tenant được yêu cầu, tenant đã được AS xác minh và tenant của object.**

### 1.3. Bất biến bảo mật

~~~text
allow(request) =
    trustedIntrospectionEvidence
    AND activeExactlyTrue
    AND trustedIssuerAndCaller
    AND audienceMatchesResourceServer
    AND verifiedTokenTenantAllowsRequestedTenant
    AND requiredRouteScopeGranted
    AND tokenTimeAndTypePolicySatisfied
    AND senderProofSatisfiedIfRequired
    AND currentTenantMembershipAllowsAction
    AND objectTenantAndDomainAuthorizationAllow
~~~

Một điều kiện sai phải dẫn tới deny. Tenant đúng không thay audience; audience đúng không thay quyền trên bản ghi.

## 2. Các mô hình AS/tenant

### 2.1. Mô hình A: một AS dùng chung

~~~mermaid
flowchart LR
    A["Client của tenant-a"] --> RS["orders-api đa tenant"]
    B["Client của tenant-b"] --> RS
    RS -->|"RFC 7662 introspection"| AS["Shared Authorization Server"]
    AS --> State[("Tenant-scoped token state")]
    RS --> DB[("Orders được phân vùng theo tenant")]
~~~

AS quản lý tokens/grants của nhiều tenants dưới một issuer hoặc một deployment chung. Khi RS nhận metadata, **tenant binding phải được kiểm chứng**: ví dụ `tenant_id` trong response AS, hoặc cơ chế ràng buộc tenant đáng tin tương đương.

Ưu điểm: ít endpoint và cơ sở hạ tầng chung. Rủi ro: token store/claim scoping, cache lẫn tenant và AS outage có thể ảnh hưởng rộng.

### 2.2. Mô hình B: AS hoặc realm riêng theo tenant

~~~mermaid
flowchart LR
    A["Request tenant-a"] --> RS["orders-api"]
    B["Request tenant-b"] --> RS
    RS -->|"Registry: tenant-a"| ASA["AS realm A"]
    RS -->|"Registry: tenant-b"| ASB["AS realm B"]
    ASA --> DA[("Token store A")]
    ASB --> DB[("Token store B")]
~~~

Mỗi tenant có thể có issuer, endpoint, caller credential, scope catalog và token state riêng. **Opaque token không tự cho RS biết nó thuộc AS nào**: RS phải chọn endpoint từ **ngữ cảnh định tuyến đã được kiểm soát** và trusted registry, không dò/giải mã chuỗi token.

Ưu điểm: cô lập trust/credential và outage theo tenant. Rủi ro: registry sai, cross-issuer probing, SSRF, tenant-specific credential drift và quá nhiều AS connections.

### 2.3. Mô hình C: hybrid / tenant groups

Một số tenants dùng AS chung, tenant enterprise dùng issuer riêng:

~~~text
tenant-a -> issuer=shared-prod -> https://auth.example.test/oauth2/introspect
tenant-b -> issuer=shared-prod -> https://auth.example.test/oauth2/introspect
tenant-c -> issuer=enterprise-c -> https://login.enterprise-c.example.test/oauth2/introspect
~~~

Một tenant registry phải lưu issuer identity, trusted URI, RS caller registration, expected audience, tenant binding contract, cache namespace, policy version và owner.

### 2.4. So sánh

| Tiêu chí | AS chung | AS/realm riêng | Hybrid |
|---|---|---|---|
| Endpoint | Thường chung | Theo tenant | Theo tenant group |
| Issuer | Có thể chung | Thường riêng | Nhiều issuer |
| Tenant binding | Bắt buộc ở policy RS bằng claim hoặc nguồn tin cậy tương đương | Cần kiểm tra route-to-AS và quyền tenant | Tùy contract |
| Credential caller | Một RS caller hoặc tách tenant | Thường theo realm | Theo registry |
| Caching | Tách tenant/caller/issuer | Tách realm/caller | Tách đủ context |
| Outage blast radius | Nhiều tenants | Có thể cô lập | Theo group |
| Thách thức | AS scoping và tenant claims | Routing và credential/issuer confusion | Kết hợp hai nhóm rủi ro |

Không mô hình nào tự thay **domain authorization** hoặc database tenant isolation.

## 3. Luồng xử lý request đa tenant

Ví dụ:

~~~http
GET /t/tenant-a/api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <OPAQUE_TOKEN_A>
~~~

Quy trình an toàn:

1. **Trusted ingress** parse route host/path theo cấu hình, xác lập `routeTenant=tenant-a` làm **routing hint**, chưa phải identity proof.
2. RS tra registry tin cậy để chọn issuer/introspection URI/caller credentials/expected tenant policy.
3. Bearer filter trích opaque token qua `Authorization: Bearer ...`; không tự suy tenant từ token string.
4. RS gọi AS theo RFC 7662 qua TLS, xác thực RS caller.
5. AS trả `active` và metadata; RS kiểm tra schema/issuer/audience/tenant/temporal claims.
6. RS kiểm tra scope, **membership hiện hành**, tenant role và quyền action.
7. Data layer chỉ đọc/sửa object thuộc tenant đã được xác minh.
8. Nếu bất kỳ điều kiện nào không đạt, request bị từ chối.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant G as Trusted Gateway
    participant RS as orders-api
    participant R as Tenant Registry
    participant AS as Authorization Server
    participant DB as Orders Database

    C->>G: GET /t/tenant-a/orders/123 + Bearer token
    G->>G: Normalize route, strip untrusted identity headers
    G->>RS: Request + trusted tenant routing context
    RS->>R: Resolve tenant-a
    R-->>RS: Trusted issuer, URI, caller credential policy
    RS->>AS: POST introspection(token) as registered RS caller
    AS-->>RS: active=true tenant_id=tenant-a aud=orders-api
    RS->>RS: Verify tenant binding, audience, expiry, scope
    RS->>RS: Verify current membership and domain role
    RS->>DB: Query order 123 constrained to tenant-a
    DB-->>RS: Authorized object or no match
    RS-->>C: Response
~~~

### 3.1. Tenant route là đầu vào, không tự là quyền

~~~text
requestedTenant (validated route): tenant-b
tokenTenant (verified AS metadata): tenant-a
decision: DENY
~~~

Không đổi route thành tenant-a “cho khớp” hoặc lấy tên tenant từ query/body Client gửi rồi coi nó đã được AS chứng minh.

### 3.2. API có thể cần quyền trên cả membership và object

Ngay cả khi `tenant_id=tenant-a`, user có thể bị loại khỏi tenant-a sau khi token cấp. Object order 123 có thể thuộc tenant-b hoặc chủ thể khác. Đừng dừng ở so sánh hai chuỗi tenant ID; cần policy membership/role/object hiện hành.

## 4. Introspection response và tenant extension

### 4.1. HTTP request

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CALLER_CREDENTIAL_GIA_LAP>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

RS caller credential **khác** Bearer access token do Client gửi API. Basic trong hop RS→AS có thể hợp lệ theo AS registration dù API Client→RS chỉ chấp nhận Bearer. Không đưa raw token lên query URL, không log form body hoặc caller Basic header.

### 4.2. JSON mở rộng theo hợp đồng

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "shopping-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893492600,
  "token_type": "Bearer",
  "tenant_id": "tenant-a"
}
~~~

| Field | Vai trò | Điều cần xác minh |
|---|---|---|
| `active` | Boolean **bắt buộc** theo RFC 7662. | Chỉ tin đúng `true`; false là inactive; sai kiểu là malformed. |
| `scope` | Chuỗi scope chuẩn, tùy chọn. | Check exact route authority. |
| `aud` | Audience chuẩn, tùy chọn. | Exact match theo AS–RS contract. |
| `iss` | Issuer chuẩn, tùy chọn. | Nếu AS profile yêu cầu, kiểm tra với trusted issuer. |
| `exp`/`nbf` | Timestamps chuẩn, tùy chọn. | Không chấp nhận ngoài thời hạn; cache bị chặn bởi exp. |
| `sub`/`client_id` | Chủ thể/Client, tùy chọn. | Dùng trong membership/role/domain policy. |
| `token_type` | Token type, tùy chọn. | Không dùng refresh token thay access token. |
| **`tenant_id`** | **Custom extension.** | Tenant token được ràng buộc; so với requested tenant. |
| **`tenant_ids`** | **Custom extension.** | Danh sách tenant được cho phép nếu AS profile định nghĩa. |

**RFC 7662 không bắt buộc trả `tenant_id`, `tenant_ids` hoặc cả `aud`.** Khi RS cần tenant/audience binding mà metadata không cung cấp, phải có hợp đồng cung cấp bằng chứng đáng tin khác hoặc **từ chối**; không tự tin `X-Tenant-ID` của Client.

### 4.3. Single-tenant và multi-membership token

Hai cách thiết kế khác nhau:

~~~json
{"tenant_id": "tenant-a"}
~~~

~~~json
{"tenant_ids": ["tenant-a", "tenant-b"]}
~~~

Nếu cho phép một token dùng nhiều tenants, phải kiểm tra **active tenant của request nằm trong tập được AS xác nhận**, cùng scope, membership hiện hành và resource object. Đừng hiểu `tenant_ids` là quyền cao nhất hoặc tự cấp `ROLE_ADMIN` ở mọi tenant.

### 4.4. Schema sai không phải inactive

~~~json
{"active": "true", "tenant_id": "tenant-a"}
~~~

`active` là String nên không phải một RFC 7662 Boolean đúng. Cần phân loại **invalid introspection response/unverifiable**, không ép chuỗi để cấp quyền. Trường `tenant_id` sai kiểu, thiếu theo policy hoặc là object lạ cũng **không được** cấp quyền.

### 4.5. Privacy của inactive response

AS có thể trả:

~~~json
{"active": false}
~~~

cho token không tồn tại, expired, revoked, hoặc caller không được phép tra cứu. Không biến introspection API thành công cụ xác định token thuộc tenant nào bằng cách dò nhiều AS/tenants.


## 5. Nguồn tenant route: kiểm soát đầu vào trước khi xác minh quyền

Tenant có thể xuất hiện ở subdomain, path, header, session hoặc token metadata. **Không phải nguồn nào cũng có cùng mức tin cậy.**

| Nguồn | Ví dụ | Giá trị bảo mật |
|---|---|---|
| Path do Client chọn | `/t/tenant-a/orders` | **Routing hint**; user có thể đổi tenant ID. |
| Subdomain | `tenant-a.api.example.test` | Hint; phải kiểm soát Host/forwarded headers/tenant domain registry. |
| Client-provided header | `X-Tenant-ID: tenant-a` | Không đáng tin để cấp quyền. |
| Trusted gateway context | Protected request attribute hoặc signed internal assertion | Có thể dùng để **chọn cấu hình** nếu ingress bảo vệ nguồn gốc và integrity. |
| AS introspection claim | `tenant_id=tenant-a` | **Verified tenant binding** khi response AS/issuer/active/schema đáng tin. |
| Application membership service | User-42 là editor tại tenant-a | Quyền hiện hành, phải gắn subject/role/tenant. |
| Database row | `orders.tenant_id=tenant-a` | Object thuộc tenant-a; không chứng minh user có quyền. |

### 5.1. Host/forwarded header không tự xác thực

Một request có thể chứa:

~~~http
Host: tenant-b.api.example.test
X-Forwarded-Host: tenant-a.api.example.test
X-Tenant-ID: tenant-a
Authorization: Bearer <OPAQUE_TOKEN_B>
~~~

Nếu RS tin `X-Forwarded-Host` do Internet Client tự gửi, nó có thể định tuyến AS/tenant sai. Ingress nên:

1. Xóa các forwarded/identity headers không đáng tin rồi tái tạo trong trusted proxy.
2. Dùng **allowlist tenant domains** và mapping chuẩn hóa.
3. Chặn unknown host, ambiguous path, duplicate/conflicting headers.
4. Bảo vệ đường gateway→backend bằng network isolation/mTLS hoặc signed assertions.
5. Chặn gọi thẳng backend không qua điểm trusted ingress.
6. Kiểm tra cả route hint và token tenant binding; không lấy route hint làm quyền.

### 5.2. Mã tenant trong URL có thể bị đổi hợp pháp

User có membership ở hai tenants có thể muốn chuyển context từ tenant-a sang tenant-b. Thiết kế hợp lệ có thể yêu cầu access token **riêng cho tenant-b**, hoặc token có danh sách tenants đã được AS cấp theo policy.

Dù cùng `sub=user-42`, **không cho phép** truy cập tenant-b bằng token chỉ ràng buộc tenant-a. Nếu muốn chọn lại tenant, Client cần flow lấy hoặc đổi token phù hợp theo AS contract; không sửa `tenant_id` trong request để qua auth.

### 5.3. Tenant route parser phải chặt

Trường hợp cần test:

- `/t/tenant-a/..%2Ftenant-b/orders`, encoded slash, double encoding, dot segments.
- Host không nằm trong registry, hostname homoglyph/IDN, port và trailing dot.
- Hai tenant headers khác nhau qua gateway và backend.
- Một tenant ID chưa provisioned hoặc đã offboarded.
- Alias domain trỏ sai tenant.
- Proxy rewrite làm route identifier khác giữa các thành phần.

**Không tự xây URL introspection bằng cách ghép raw path segment**; chỉ dùng canonical tenant key đã được tra trong registry có kiểm soát.

### 5.4. Không suy tenant từ hình dạng opaque token

Opaque handle có thể là chuỗi ngẫu nhiên. Không giải mã prefix/base64 segment rồi tin đó là tenant. Nếu AS chủ động dùng prefix làm routing hint, đó là **protocol riêng phải được thiết kế chống spoofing**; tenant identity/authorization vẫn phải xác nhận bằng introspection.

## 6. Chọn AS theo tenant bằng trusted registry

### 6.1. Cấu hình minh họa

~~~yaml
tenants:
  tenant-a:
    issuer-id: shared-production
    introspection-uri: https://auth.example.test/oauth2/introspect
    introspection-caller-id: orders-rs
    expected-audience: orders-api
    tenant-claim: tenant_id
  tenant-c:
    issuer-id: enterprise-c-production
    introspection-uri: https://login.enterprise-c.example.test/oauth2/introspect
    introspection-caller-id: orders-rs-enterprise-c
    expected-audience: orders-api
    tenant-claim: tenant_id
~~~

Đây là **mô hình registry**, không phải Spring Boot tự hiểu cấu hình trên. Caller secrets/mTLS keys nên được tham chiếu qua secret manager, không chép vào YAML. Chỉ provisioning workflow có quyền mới được sửa registry.

### 6.2. Các ràng buộc của registry

Mỗi entry cần có:

- Canonical tenant ID, trạng thái `ACTIVE/SUSPENDED/OFFBOARDED`.
- Trusted issuer identifier và introspection endpoint.
- RS caller authentication method/credential reference.
- Expected RS audience, tenant binding claim profile, scope policy.
- TLS trust anchors/egress, redirect policy và timeout.
- Cache namespace, TTL, revocation SLO, policy version.
- Secret rotation owner và incident escalation.
- Cấu hình cho tenant-specific issuer mapping hoặc shared AS strategy.

Tại startup/config refresh cần xác nhận URI scheme HTTPS, host allowlist, issuer consistency, không có userinfo/query secret, không có cross-host redirects có thể chuyển raw tokens.

### 6.3. RFC 8414 metadata discovery

AS có thể công bố `introspection_endpoint` và `introspection_endpoint_auth_methods_supported` qua OAuth 2.0 Authorization Server Metadata (RFC 8414). Metadata discovery hữu ích nhưng phải dựa vào **issuer được phê duyệt trước**.

Không nhận `X-Issuer` từ request rồi gọi metadata URL đó. Không mặc định issuer root chính là introspection endpoint; đường dẫn có thể khác và mỗi realm có discovery URL riêng.

### 6.4. Chống SSRF và credential exfiltration

Sai:

~~~java
// ANTIPATTERN: attacker có thể khiến RS gửi raw token và caller secret ra host lạ.
String uri = request.getHeader("X-Introspection-URL");
restClient.post().uri(uri).body(form).retrieve();
~~~

Đúng về nguyên tắc:

~~~text
tenantRoute = verifiedRouteContext(request)
config = tenantRegistry.requireActive(tenantRoute) // allowlisted only
uri = config.trustedIntrospectionUri
credential = secretManager.resolve(config.callerSecretReference)
POST token as application/x-www-form-urlencoded over validated TLS
~~~

Không ghép URI bằng string do Client chỉ định, không tắt hostname verification, không gửi token/caller credential sang URL fallback chưa duyệt.

### 6.5. Không quét tất cả issuers tìm token

Cách sai:

~~~text
for each tenant in tenantRegistry:
    response = introspectAt(tenant.introspectionEndpoint, rawToken)
    if response.active:
        accept tenant
~~~

Vấn đề: rò Bearer token sang nhiều AS, probing oracle, fanout latency, denial of service và cross-issuer confusion. **Chọn AS trước từ trusted route/tenant contract rồi xác minh token tại đó**. Nếu không có định tuyến đủ tin cậy, fail closed hoặc yêu cầu một flow/route đúng.

### 6.6. Xử lý tenant đã bị khóa hoặc offboarded

Registry tenant `SUSPENDED` hoặc `OFFBOARDED` không được tự dùng một cached AS configuration cũ vô thời hạn. Dù AS vẫn trả `active:true` cho token chưa hết hạn, RS phải áp dụng **tenant lifecycle policy**: deny privileged operations, data access hoặc toàn bộ request tùy offboarding policy.

Đừng sử dụng cache positive token để bỏ qua trạng thái tenant đã đóng.

## 7. Introspection caller authentication theo tenant

### 7.1. Hai hop có hai credential

~~~text
Client -> orders-api:
    Authorization: Bearer <OPAQUE_TOKEN_A>

orders-api -> AS:
    Authorization: Basic <RS_INTROSPECTION_CALLER_SECRET>
    Form field: token=<OPAQUE_TOKEN_A>
~~~

Client access token **khác** RS introspection credential. HTTP Basic outbound RS→AS có thể là cách AS xác thực caller hợp lệ; inbound business API vẫn có thể chỉ nhận Bearer.

### 7.2. Shared caller vs per-tenant caller

| Phương án | Ưu điểm | Rủi ro/điều kiện |
|---|---|---|
| Một `orders-rs` caller cho shared AS | Ít credentials, vận hành đơn giản. | AS phải kiểm soát metadata tenant isolation, blast radius credential lớn. |
| Caller riêng cho mỗi tenant | Tách quyền introspect, rotate/revoke độc lập. | Số lượng registrations/secrets tăng, cần registry và lifecycle tốt. |
| Caller theo tenant group/realm | Cân bằng cô lập với vận hành. | Phải kiểm soát group boundaries và cache namespaces. |
| mTLS/private_key_jwt thay Basic | Giảm một số rủi ro shared secret, tùy AS capabilities. | Quản lý khóa/chứng chỉ/issuer/audience assertion, rotation. |

**RFC 7662 yêu cầu bảo vệ endpoint và caller authorization**, nhưng không bắt buộc mọi AS tự lọc metadata theo tenant/caller giống nhau. Cần thử và xác nhận **hợp đồng cụ thể** của sản phẩm AS.

### 7.3. AS có thể hạn chế metadata theo caller

Một token tenant-b khi được hỏi bởi caller chỉ có quyền tenant-a có thể khiến AS trả:

~~~json
{"active": false}
~~~

để tránh tiết lộ trạng thái token ngoài phạm vi. Trong deployment khác, AS có thể trả `active:true` với metadata tenant-b; **RS vẫn phải deny request tenant-a** nếu token không được phép dùng ở đó.

Không dùng response `active:false` làm oracle đoán token có tồn tại ở issuer/tenant khác.

### 7.4. Caller secret rotation không tự revoke user tokens

Khi secret `orders-rs-tenant-a` hết hạn, AS có thể trả HTTP 401 dù user token còn active. Đây là **caller authentication failure**, không phải bằng chứng token bị revoke.

Hành động đúng:

- Kiểm tra caller registration, secret/certificate version và AS region.
- Fail closed khi không có cached evidence còn TTL.
- Không đổi mọi lỗi AS 401 thành `invalid_token` làm Client refresh/login storm.
- Rotate secret theo change control, canary và audit.

### 7.5. Lỗi phổ biến: dùng chung credential sai trust domain

Không dùng secret tenant-a để gọi tenant-b AS chỉ vì hai endpoints đều hỗ trợ Basic. Một credential bị lộ có thể ảnh hưởng các tenants mà nó được cấp quyền; dùng least privilege và credential isolation khi có thể.

## 8. Tenant binding, audience, scope và object permission

### 8.1. Thứ tự kiểm tra

~~~text
1. Identify active tenant routing context from trusted route.
2. Resolve configured AS/issuer/client identity.
3. Introspect opaque token securely.
4. Require RFC7662 active exactly true.
5. Verify issuer/AS source, audience, token type and time policy.
6. Verify token's authorized tenant or tenant set.
7. Check exact scope for endpoint and user/client tenant role.
8. Check object tenant, owner and domain action policy.
9. Execute with tenant-scoped data context.
~~~

### 8.2. Audience và tenant binding là hai điều kiện độc lập

Token:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "tenant_id": "tenant-a",
  "scope": "orders:read"
}
~~~

Ở `/t/tenant-b/orders`: đúng audience, **sai tenant** → deny.

Token khác:

~~~json
{
  "active": true,
  "aud": ["payments-api"],
  "tenant_id": "tenant-b",
  "scope": "orders:read"
}
~~~

Ở orders-api tenant-b: đúng tenant, **sai audience** → deny.

### 8.3. Scope là hành động, không phải quyền trên mọi dữ liệu

`orders:read` không cho user đọc đơn thuộc mọi tenant. Phải kiểm tra:

- User/Client còn membership và role cần thiết ở tenant được chọn.
- Object thực sự có `tenant_id` giống tenant đã xác minh.
- Order owner/project/team ACL cho phép action.
- Phân biệt user-grant và client-credentials workload; đừng cho service principal quyền user tự động.

### 8.4. Trường thời hạn và binding

- `exp` khi AS trả phải được kiểm tra, cache TTL không vượt exp.
- `nbf`, `iat` nếu có dùng theo AS contract và clock-skew policy.
- `token_type` phải đúng loại API chấp nhận; refresh token không dùng để gọi API.
- Token sender-constrained theo **DPoP RFC 9449** hoặc **mTLS RFC 8705** vẫn cần kiểm tra proof, không chỉ đọc `cnf` trong introspection.
- Không biến signed claims hoặc gateway headers chưa xác thực thành quyền.

### 8.5. Thời điểm membership thay đổi

User-42 bị gỡ khỏi tenant-a lúc 10:00:05 trong khi access token còn sống tới 10:05:00. Nếu chỉ dựa vào `tenant_id=tenant-a` trong token, RS có thể tiếp tục cho phép trong cửa sổ đó.

Các chiến lược:

1. AS revoke/grant invalidation khi membership thay đổi, RS introspect lại sau cache TTL.
2. RS gọi tenant membership/authorization service có cache và invalidation riêng.
3. Token tenant-scoped lifetime ngắn đối với quyền nhạy cảm.
4. Event-driven cache invalidation theo tenant/subject/grant/policy version.
5. Với admin/finance action, yêu cầu freshness chặt hoặc transaction-time authorization.

Cần định nghĩa **SLO từ membership revoke đến quyền bị từ chối**; không coi token còn active là membership còn hợp lệ.


## 9. Spring Security: tenant-bound OpaqueTokenIntrospector

### 9.1. Hai tầng validation

Spring Security cung cấp interface **`OpaqueTokenIntrospector`** cho Servlet Resource Server. Một implementation chuẩn thường gọi RFC 7662 endpoint và trả **`OAuth2AuthenticatedPrincipal`** khi token được AS xác minh. Nhưng trong hệ đa tenant, policy RS còn cần kiểm tra tenant ràng buộc, expected audience và issuer.

Một decorator sau bước introspection giúp áp dụng tenant policy:

~~~text
Bearer token
    -> framework OpaqueTokenIntrospector (RFC 7662, active)
    -> TenantBoundOpaqueTokenIntrospector
         * exact issuer (nếu AS contract yêu cầu)
         * exact expected audience
         * token tenant_id == trusted route tenant
    -> principal/authorities
    -> route scope + current membership + object policy
~~~

### 9.2. Java decorator kiểm tra tenant, audience và issuer

Ví dụ dành cho AS contract **bắt buộc trả `iss`, `aud` và custom `tenant_id`**, đồng thời delegate đã xác minh trạng thái token. Nếu AS không trả `iss` theo profile, cần phương án **trusted endpoint binding khác được thiết kế tường minh**, không bỏ issuer validation một cách tùy tiện.

~~~java
package example.orders.security;

import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class TenantBoundOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedTenant;
    private final String expectedAudience;
    private final String expectedIssuer;

    public TenantBoundOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedTenant,
            String expectedAudience,
            String expectedIssuer) {

        this.delegate = Objects.requireNonNull(delegate);
        this.expectedTenant = requireNonBlank(expectedTenant);
        this.expectedAudience = requireNonBlank(expectedAudience);
        this.expectedIssuer = requireNonBlank(expectedIssuer);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        // Delegate must securely validate RFC 7662 active state.
        OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(rawToken);

        String tenant = requireString(principal, "tenant_id");
        String issuer = requireString(principal, "iss");

        if (!expectedTenant.equals(tenant)) {
            throw new BadOpaqueTokenException(
                    "Token not authorized for this tenant");
        }
        if (!expectedIssuer.equals(issuer)) {
            throw new BadOpaqueTokenException(
                    "Token issuer not trusted for this route");
        }
        if (!matchesAudience(principal.getAttribute("aud"))) {
            throw new BadOpaqueTokenException(
                    "Token audience not accepted");
        }

        // Additional route scope, current membership and object
        // authorization must still be enforced separately.
        return principal;
    }

    private boolean matchesAudience(Object aud) {
        if (aud instanceof String) {
            return expectedAudience.equals(aud);
        }
        if (aud instanceof Collection<?>) {
            Collection<?> values = (Collection<?>) aud;
            return !values.isEmpty()
                    && values.stream().allMatch(String.class::isInstance)
                    && values.contains(expectedAudience);
        }
        return false;
    }

    private static String requireString(
            OAuth2AuthenticatedPrincipal principal, String field) {
        Object raw = principal.getAttribute(field);
        if (!(raw instanceof String)
                || ((String) raw).isBlank()) {
            throw new BadOpaqueTokenException(
                    "Required token metadata is unavailable");
        }
        return (String) raw;
    }

    private static String requireNonBlank(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Tenant introspection configuration is incomplete");
        }
        return value;
    }
}
~~~

### 9.3. Code này đảm bảo và chưa đảm bảo điều gì?

**Đảm bảo theo hợp đồng mẫu:**

- Token phải qua delegate trước khi decorator kiểm tra metadata.
- Tenant ID phải là String khác rỗng và **khớp chính xác** tenant cấu hình.
- Issuer phải khớp issuer tin cậy được cấu hình.
- Audience phải đúng String hoặc List/Collection chỉ gồm Strings theo contract.
- Nếu sai, không trả authenticated principal.
- Không tự tạo role/scope mới.

**Chưa tự đảm bảo:**

- Delegate HTTP có timeout/TLS/caller authentication đúng và xử lý `active` Boolean chặt.
- `exp`, `nbf` và `token_type` phù hợp AS profile.
- DPoP/mTLS sender proof nếu token bị ràng buộc.
- Route scope và **current tenant membership**.
- Tenant object isolation trong database.
- AS errors được phân loại tách biệt token inactive và dependency outage.

Đây là **ví dụ học thuật**, cần kiểm thử với Spring Security implementation và AS metadata thực tế. Nếu AS trả `tenant_ids` thay `tenant_id`, phải viết policy riêng kiểm tra collection có schema và active tenant; không ép collection thành chuỗi.

### 9.4. Tránh decorator lấy tenant từ ThreadLocal tùy tiện

`OpaqueTokenIntrospector.introspect(String token)` **không nhận HttpServletRequest** làm tham số. Nếu decorator tự đọc một `ThreadLocalTenantContext` không được quản lý chặt, có nguy cơ:

- Context rò sang request khác khi Servlet thread được tái sử dụng.
- Một async dispatch thiếu context nhưng code fallback tenant mặc định.
- Test chỉ chạy đơn luồng không phát hiện cross-tenant leak.
- Token cache bị lưu dưới tenant sai.

Nên gắn expected tenant **bất biến vào introspector/AuthenticationManager đã được chọn cho request** bằng trusted resolver, hoặc xây một cơ chế request context có lifecycle/test chứng minh an toàn. Không dùng static global `currentTenant` thay đổi theo request.

## 10. AuthenticationManagerResolver chọn manager theo trusted tenant route

### 10.1. Tại sao cần resolver?

Khi mỗi tenant dùng **issuer/introspection URI/caller credentials khác nhau**, một Spring Security filter chain có thể cần chọn một **AuthenticationManager per tenant**. `AuthenticationManagerResolver<HttpServletRequest>` là abstraction cho phép chọn manager theo request (Servlet stack).

~~~mermaid
flowchart TD
    A["Bearer request"] --> B["Trusted route tenant selection"]
    B --> C{"Tenant key in approved registry?"}
    C -->|"Không"| X["Reject request (no auth manager)"]
    C -->|"Có"| D["Resolve preconfigured AuthenticationManager"]
    D --> E["Tenant-specific OpaqueTokenAuthenticationProvider"]
    E --> F["Trusted RFC 7662 introspector"]
    F --> G["TenantBoundOpaqueTokenIntrospector"]
    G --> H{"Issuer, tenant, audience, token policy valid?"}
    H -->|"Có"| I["Route scope + current membership + object rights"]
    H -->|"Không"| X
    I --> J["Allow or deny per authorization"]
~~~

### 10.2. Ý tưởng wiring qua một registry đã chuẩn bị sẵn

Ví dụ pseudocode gần Java (các interface `TenantRouteResolver`, `TenantRegistry` và `IntrospectionFactory` là **lớp do ứng dụng tự định nghĩa**, không phải API Spring có sẵn):

~~~java
// Pseudocode: build trusted tenant managers at startup/config refresh.
Map<String, AuthenticationManager> managers = new HashMap<>();

for (TenantSecurityConfig cfg : tenantRegistry.approvedActiveTenants()) {
    // Factory must use cfg.trustedUri and cfg.callerCredential,
    // never user-controlled raw URL, token prefix or arbitrary Host.
    OpaqueTokenIntrospector delegate =
            introspectionFactory.createTrustedDelegate(cfg);

    OpaqueTokenIntrospector bound =
            new TenantBoundOpaqueTokenIntrospector(
                delegate,
                cfg.tenantId(),
                cfg.expectedAudience(),
                cfg.expectedIssuer());

    OpaqueTokenAuthenticationProvider provider =
            new OpaqueTokenAuthenticationProvider(bound);

    managers.put(cfg.tenantId(), new ProviderManager(provider));
}

// TenantRouteResolver returns canonical tenant key from an ingress
// policy that validates host/path/proxy context. It is NOT a role proof.
AuthenticationManagerResolver<HttpServletRequest> tenantResolver =
        request -> {
            String routeTenant =
                    trustedRouteResolver.resolveTenantKey(request);
            AuthenticationManager manager = managers.get(routeTenant);
            if (manager == null) {
                throw new AuthenticationServiceException(
                        "Tenant route is not configured");
            }
            return manager;
        };
~~~

**Mã giả vì các lớp cấu hình/factory/route resolver là application-specific.** Imports cần khi hiện thực gồm `AuthenticationManager`, `AuthenticationManagerResolver`, `ProviderManager`, `OpaqueTokenAuthenticationProvider`, `HttpServletRequest` và collections. Nếu registry có hàng nghìn tenants, cần chiến lược lazy manager creation/eviction **có giới hạn**, không tạo HTTP client mới trên mỗi request hoặc từ tenant ID bất kỳ.

### 10.3. Gắn resolver vào SecurityFilterChain

**Vị trí trong pipeline:** Trên Spring Security Servlet stack, `BearerTokenAuthenticationFilter` sử dụng Bearer token resolver để lấy token từ HTTP `Authorization` và nhờ `AuthenticationManagerResolver<HttpServletRequest>` chọn manager cho request. Manager tenant-specific gọi `OpaqueTokenAuthenticationProvider` và introspector của tenant. Chọn đúng manager chỉ là **định tuyến xác minh**; token vẫn phải qua kiểm tra `tenant_id`, issuer, audience, scope và object rights. Tên filter/provider và API DSL phải được kiểm chứng theo Spring Security version.


~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.security.authentication.AuthenticationManagerResolver;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain tenantApi(
        HttpSecurity http,
        AuthenticationManagerResolver<HttpServletRequest> tenantResolver)
        throws Exception {

    http
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .httpBasic(AbstractHttpConfigurer::disable)
        .formLogin(AbstractHttpConfigurer::disable)
        .csrf(AbstractHttpConfigurer::disable) // API thuần Bearer, không cookie
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/t/*/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.authenticationManagerResolver(tenantResolver));

    return http.build();
}
~~~

Đây là ví dụ Spring Security **Servlet**, không phải cấu hình WebFlux. API DSL/constructor cần kiểm tra theo version. `csrf.disable()` chỉ phù hợp nếu protected API **không dựa vào cookie/session credential do browser tự gửi**. Route ví dụ chỉ cho `orders:read`; các write/cancel endpoints phải có matchers và authority riêng thay vì dùng cùng read scope.

### 10.4. Resolver chỉ chọn security configuration, không làm tenant authorization

Dù manager tenant-a đã được chọn, token có `tenant_id=tenant-b` vẫn phải bị decorator từ chối. Nếu manager chỉ chọn endpoint theo route mà không kiểm tra metadata, một AS dùng chung có thể trả active cho token tenant-b tại tenant-a.

**Bất biến:** Resolve tenant → choose allowed AS → introspect → compare **verified tenant binding** with selected tenant → check current rights.

### 10.5. Một shared AS có cần nhiều AuthenticationManager không?

Không bắt buộc. Với một AS chung, có thể dùng một delegate HTTP introspector và nhiều tenant-bound wrappers/managers, hoặc kiến trúc gắn request tenant vào **trusted policy evaluation** sau introspection.

Chọn cách nào cũng phải chứng minh:

- Không lấy tenant từ untrusted header như role proof.
- Không dùng static global mutable tenant context.
- Không trộn cache kết quả của tenant A và B.
- Request async/concurrent không làm leak tenant.
- Token cùng subject nhưng tenant khác vẫn được phân tách.

### 10.6. Multiple SecurityFilterChain

Nếu ứng dụng có admin/cookie routes bên cạnh Bearer API, test filter matcher order và fallback. Một route Bearer-only không được tự đi qua chain `httpBasic()` hoặc session được enable ngoài ý muốn.

Gateway pre-authentication là một thiết kế khác: nếu backend không tự introspect thì phải xác minh trusted internal assertion, audience, expiry và anti-spoofing, không tin plain `X-Tenant-ID` Client gửi.

## 11. Multi-tenant scope, roles và domain authorization

### 11.1. Scope có thể giống nhau giữa tenants

AS có thể cấp cho hai tokens:

~~~text
Token A: tenant_id=tenant-a, scope=orders:read, aud=orders-api
Token B: tenant_id=tenant-b, scope=orders:read, aud=orders-api
~~~

Điều đó không tạo quyền truy cập chéo, **nếu** RS luôn kiểm tra tenant binding và object ownership. Scope `orders:read` chỉ xác nhận quyền hành động trong **ngữ cảnh tenant được phép**.

### 11.2. Role phải gắn tenant

Một user có thể có:

~~~text
user-42 @ tenant-a -> ORDER_VIEWER
user-42 @ tenant-b -> NO_MEMBERSHIP
user-42 @ tenant-c -> ORDER_ADMIN
~~~

Không nên lấy role cao nhất của user rồi dùng nó cho tất cả tenants. Domain authorization cần lookup theo **subject/client + tenant + action + object** và policy version.

### 11.3. Tenant membership thay đổi giữa token lifetime

Token được phát khi user có membership, nhưng user bị gỡ khỏi tenant sau đó. Các cách kiểm soát freshness:

- AS revoke token/grant/session khi membership đổi.
- RS membership service dùng cache TTL/ngữ cảnh riêng và invalidation.
- Policy version/tenant epoch ràng buộc vào token/cache nếu AS hỗ trợ.
- Short-lived tenant-scoped access token, đặc biệt với admin actions.
- Recheck quyền ngay tại giao dịch nhạy cảm.

**Token active không đủ chứng minh membership hiện hành** nếu AS không cập nhật trạng thái token khi membership thay đổi.

### 11.4. Tenant-switch flows

Client muốn từ tenant-a sang tenant-b:

1. Xác nhận user có membership/entitlement tenant-b theo AS/app policy.
2. Xin access token tenant-b hoặc dùng multi-tenant token được AS cấp theo contract.
3. RS vẫn so tenant được yêu cầu với tenant claim/allowed tenant set.
4. Object query phải khóa tenant context đúng tenant-b.
5. Audit switch event không chứa raw token.

Không đổi tenant chỉ bằng hidden field, cookie/plain header chưa được xác minh, hoặc lấy tenant mới từ URL rồi tự cấp role.

## 12. Gateway và backend: tenant identity phải được bảo vệ end-to-end

### 12.1. Mô hình mỗi RS tự xác minh token

~~~text
Client -> Gateway -> orders-api
                     |
                     +-> Tenant route policy
                     +-> Tenant-aware AS introspection
                     +-> Tenant membership/object authorization
~~~

Ưu điểm: backend có chứng cứ token/binding của chính mình. Rủi ro: thêm AS HTTP calls và quản lý nhiều AS clients.

### 12.2. Mô hình gateway xác minh rồi chuyển trusted context

~~~text
Client -> Gateway (validates token, tenant and audience)
             -> signed internal identity assertion / protected mTLS channel
             -> orders-api (validates assertion and object tenant)
~~~

Nếu backend tin `X-User`/`X-Tenant` do Client trực tiếp gửi hoặc có direct-backend path không bảo vệ, attacker có thể giả subject và tenant. Ingress cần strip headers, ký/ràng buộc context với backend audience, kiểm tra expiry/replay và khóa đường bypass.

### 12.3. Service mesh mTLS không thay user/tenant authorization

mTLS có thể xác thực workload `gateway` hoặc `orders-service`, nhưng **không tự chứng minh** user-42 thuộc tenant-a. Cần verified OAuth tenant evidence và domain policy bên cạnh workload identity.

### 12.4. Header ambiguity và proxy normalization

Nếu proxy/backend xử lý duplicate Authorization, X-Tenant hoặc forwarded headers khác nhau, một tầng có thể chọn tenant-a còn tầng khác chọn tenant-b. Dùng **một canonical route contract**, reject duplicate/conflicting headers, và test request thực qua gateway/service mesh.


## 13. Cache introspection đa tenant: nguồn rò quyền âm thầm

Một RS có thể cache metadata từ RFC 7662 để giảm độ trễ. Trong multi-tenant, một cache key hoặc namespace sai có thể **dùng kết quả đã xác minh của tenant-a để chấp nhận request tenant-b**.

### 13.1. Phân biệt metadata cache và authorization cache

| Lớp cache | Lưu gì? | Điều phải phân tách |
|---|---|---|
| **Introspection positive cache** | Token metadata `active:true` đã được AS xác minh. | Issuer, AS caller, resource/audience context, tenant, token, policy version. |
| **Introspection negative cache** | `active:false` đã được AS trả hợp lệ. | Issuer, caller, tenant; TTL âm ngắn theo contract. |
| **Tenant membership cache** | Membership, role, tenant status. | Subject/client, tenant, policy version, expiry, revoke/invalidation. |
| **Domain authorization cache** | Quyền trên object/action. | Subject, tenant, object ID, action, policy version. |
| **Business data cache** | Orders/payments/records. | Tenant ID, object ID, data classification và permission model. |

Cache `active:true` **không thay thế** current membership và object checks. Cache kết quả deny do sai tenant cũng không được lưu như token globally inactive nếu token đó vẫn có thể hợp lệ ở tenant khác.

### 13.2. Cache key phải bao gồm trust context

Một mô hình:

~~~text
namespace = {
    issuerId,
    resourceServerId,
    introspectionCallerId,
    requestedTenantId,
    tokenTypePolicy,
    validationPolicyVersion
}

key = HMAC_SHA256(secret, encodeUnambiguously(namespace, rawOpaqueToken))

value = {
    verifiedMetadata,
    verifiedAt,
    expiresAt,
    sourceIssuer,
    sourceCaller
}
~~~

Vì AS có thể trả metadata khác nhau theo caller, **không dùng kết quả của caller tenant-a như metadata của caller tenant-b**. Nếu dùng shared AS/caller, vẫn phải giữ tenant routing và policy namespace để tránh phân quyền lẫn.

HMAC secret cần được bảo vệ; không để raw token xuất hiện trong cache key/log/metrics. `encodeUnambiguously` phải phân tách/độ dài các field tránh collision do ghép chuỗi đơn giản.

### 13.3. Positive TTL không vượt exp

\[
TTL_{effective}=\max(0,\min(TTL_{approved},\;exp-now))
\]

Nếu AS không trả `exp` (field tùy chọn theo RFC 7662), cache chỉ được dùng TTL hữu hạn đã được phê duyệt theo AS/RS threat model.

Ví dụ:

~~~text
10:00:00  Introspection Token A: active=true, tenant_id=tenant-a.
10:00:00  RS cache 30 giây.
10:00:05  AS revoke Token A.
10:00:10  RS có thể còn dùng positive cache cho tenant-a.
10:00:30  Cache hết TTL; RS phải introspect lại hoặc fail closed.
~~~

Đó là **revocation lag**, không phải bằng chứng token tiếp tục hợp lệ. AS replica lag và caches ở gateway/RS khác có thể kéo dài tổng thời gian phát hiện, cần đo end-to-end.

### 13.4. Không stale-if-error vô hạn khi AS tenant down

Nếu tenant-b AS unavailable, **không** tự lấy stale active entry hoặc cache metadata của tenant-a để phục vụ tenant-b. Khi cache miss/hết hạn phải fail closed.

Một chính sách grace ngoài TTL (nếu tổ chức có) là **risk exception cần phê duyệt rõ ràng, có giới hạn và audit**, không phải hành vi RFC 7662/Spring Security mặc định. Với PII, thanh toán và tenant admin, không nên mở rộng quyền theo timeout.

### 13.5. Negative cache phải cùng issuer/caller

AS có thể trả `active:false` vì caller tenant-a không được phép tra token tenant-b. Lưu kết quả này thành negative cache **global theo raw token** có thể làm token bị deny sai tại tenant-b.

Mặt khác, **HTTP 401 caller, 429/5xx, TLS/timeout không phải `active:false`**; không được cache chúng thành trạng thái token inactive.

### 13.6. Chuyển tenant và cache poisoning

Một user nhiều membership đổi từ tenant-a sang tenant-b. Nếu cache key chỉ là `sub=user-42` hoặc access token mà không bao gồm tenant/policy, API có thể reuse role `ADMIN` của tenant-a trong tenant-b.

Test: cùng subject, cùng scope, nhưng hai tenant roles khác nhau phải dẫn tới **hai authorization decisions**. Không dùng identity một mình làm khóa cho quyền tenant.

## 14. Revocation, membership change và tenant lifecycle

### 14.1. Bốn lớp trạng thái có thể thay đổi độc lập

1. **Token state tại AS:** issued/expired/revoked/active.
2. **Tenant lifecycle:** active/suspended/offboarded.
3. **Membership/role:** user/client có quyền tenant nào, role nào.
4. **Object ownership/ACL:** order thuộc tenant/owner nào, action nào hợp lệ.

Một token còn active không có nghĩa tenant chưa suspend; một token tenant-a đúng không có nghĩa user còn là approver ở tenant-a.

### 14.2. Sự kiện thu hồi cần định nghĩa

| Sự kiện | Mục tiêu của policy | Cần invalidate/kiểm tra |
|---|---|---|
| Revoke access token | Token không còn được RS chấp nhận sau SLO. | AS state, RS introspection caches. |
| User bị gỡ khỏi tenant | Không còn quyền tenant đó. | AS grant/session nếu liên kết, membership cache, domain policy. |
| Role giảm từ ADMIN xuống VIEWER | Không còn thao tác admin. | Role cache, policy version, token/grant nếu role được nhúng. |
| Tenant suspended | Chặn request theo lifecycle policy. | Tenant registry/cache, business data access. |
| Tenant offboarded | Không cho truy cập và xử lý retention theo hợp đồng. | Token issuance, introspection caller rights, caches, keys, storage. |
| RS caller credential bị revoke | RS không còn introspect được bằng credential cũ. | Secret manager, caller registration, HA/rotation; **không suy user tokens inactive**. |
| AS issuer chuyển region | Tiếp tục chính sách trust và revoke nhất quán. | Endpoint registry, token state replication, caller credential. |

### 14.3. Revocation propagation SLO

~~~text
t0: Membership/revoke/tenant suspend được commit.
t1: AS và membership service đã cập nhật.
t2: RS/gateway caches được invalidated hoặc hết TTL.
t3: Mọi protected API thích hợp bắt đầu từ chối request.
~~~

Quan tâm **t3 − t0** cho từng hành động nhạy cảm và tenant. Không tuyên bố revoke tức thời chỉ vì DB AS đã cập nhật lúc t0.

### 14.4. Offboarding tenant không phải chỉ xóa bản ghi registry

Một flow offboarding an toàn có thể gồm:

- Dừng phát token mới cho tenant.
- Revoke/disable grants và active sessions theo AS contract.
- Đưa tenant registry sang SUSPENDED/OFFBOARDED để mọi RS từ chối theo policy.
- Invalidate tenant-related introspection/membership/authorization caches.
- Rotate/revoke tenant-specific RS caller credentials nếu không còn dùng.
- Chặn jobs, events, websockets và downstream access ngoài HTTP.
- Thực thi chính sách retention/export/delete dữ liệu theo hợp đồng.
- Audit mọi outstanding delegated tokens và token exchange descendants.

Không “fall back” tenant đã offboarded sang default tenant nếu routing key không còn tồn tại.

### 14.5. User có nhiều tenant memberships

Ví dụ:

~~~text
user-42 -> tenant-a: ORDER_VIEWER
user-42 -> tenant-b: ORDER_APPROVER
user-42 -> tenant-c: no membership
~~~

Token multi-tenant nếu được AS cấp phải được kiểm tra theo **requested tenant**, không map quyền role cao nhất của subject vào mọi tenant. Những thao tác nhạy cảm có thể yêu cầu đổi token/consent hoặc kiểm tra quyền lại.

## 15. Khi AS của một tenant down: không fail over sang tenant khác

### 15.1. Inactive khác unverifiable

| Kết quả | Ý nghĩa | Quyết định |
|---|---|---|
| HTTP 200, `active:true` đúng schema | Token active theo AS, còn phải xác minh tenant/audience/quyền. | Policy tiếp tục. |
| HTTP 200, `active:false` | AS xác nhận inactive cho caller. | Reject, thường 401 invalid_token. |
| HTTP 401/403 caller | RS credentials/permissions với AS sai. | **Unverifiable**, fail closed. |
| HTTP 429/5xx | AS rate-limit/outage. | **Unverifiable**, bounded retry nếu phù hợp. |
| Connect/read timeout, DNS, TLS | Không có response tin cậy. | **Unverifiable**, fail closed. |
| HTTP 200, thiếu/sai kiểu `active` | Schema contract sai. | Reject, dependency/contract error. |
| Token active đúng issuer nhưng sai tenant | Token **không hợp lệ cho tenant được yêu cầu**. | Deny cross-tenant access. |

### 15.2. Timeout, retry và circuit breaker

- Timeout connect/read/pool acquisition và overall deadline **hữu hạn**.
- Retry chỉ với transient failures nếu còn budget, có exponential backoff/jitter; không retry `active:false`.
- Circuit breaker đếm **technical failures**, không coi token inactive hợp lệ là AS down.
- Bulkhead/concurrency limits tránh một AS tenant down chiếm tất cả Servlet threads.
- Registry/HTTP connection pool tách theo AS cluster/tenant group để cô lập blast radius.
- Khi breaker open và cache miss/expired, **không trả principal**.
- Half-open probes giới hạn để tránh recovery stampede.

### 15.3. Không dùng issuer B làm AS dự phòng cho issuer A

~~~text
tenant-a AS timeout
   -> thử raw Token A tại tenant-b AS   // NGUY HIỂM
   -> nếu có active:true thì accept
~~~

Đây là token exfiltration và trust-domain confusion. Failover chỉ nên xảy ra giữa các **trusted instances/regions có cùng token authority/issuer semantics** và revoke consistency đã được kiểm thử.

### 15.4. Failure isolation

Nếu AS tenant-c down, tenant-a và tenant-b **có thể tiếp tục** nếu dùng AS/connection pool/breaker khác và hạ tầng không chia sẻ điểm lỗi. Với AS chung, outage có thể ảnh hưởng mọi tenants; cache còn TTL chỉ giảm tác động trong ràng buộc đã xác minh.

Không hứa “per-tenant isolation” khi tất cả tenants chia chung AS token DB và một global concurrency pool.

### 15.5. Phản hồi HTTP của Resource Server

- Thiếu Bearer hoặc token inactive → thường 401 Bearer challenge/invalid_token.
- Token sai issuer/audience/tenant binding → từ chối credential; thường 401 invalid_token theo API contract, hạn chế leak reason chi tiết.
- Token active đúng context nhưng thiếu scope → 403 insufficient_scope.
- Token có scope nhưng thiếu quyền trên order/tenant → 403/404 tùy domain/privacy policy.
- AS không xác minh được, không có cache còn hạn → fail closed; **có thể** trả 503 dependency unavailable với custom exception translation.

**503 không được Spring Security tự bảo đảm** chỉ bằng cách ném một custom RuntimeException. Kiểm tra filter chain/exception handler theo version, và tuyệt đối không đưa token, AS URI bí mật hay caller credential vào response.

## 16. Data-layer isolation: bảo vệ hàng cuối cùng

Ngay cả khi OAuth token tenant-a đã được xác minh, repository query vẫn có thể sai:

~~~sql
-- ANTIPATTERN: không ràng buộc tenant
SELECT * FROM orders WHERE id = :orderId;
~~~

Nếu `id` không toàn cục duy nhất theo tenant hoặc attacker đoán được ID tenant khác, query trên có thể trả dữ liệu chéo tenant.

### 16.1. Truy vấn luôn dùng verified tenant context

~~~sql
SELECT id, tenant_id, owner_id, total
FROM orders
WHERE tenant_id = :verifiedTenantId
  AND id = :orderId;
~~~

`:verifiedTenantId` phải đến từ context đã **xác minh bằng token + trusted route + membership**, không lấy trực tiếp từ query/body Client để xây DB context. Với thao tác update/delete, giữ tenant predicate và bảo đảm object/action authorization.

### 16.2. PostgreSQL Row-Level Security (RLS) là phòng tuyến bổ sung

Ví dụ nếu `orders.tenant_id` là TEXT:

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_isolation
ON orders
USING (
    tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
    tenant_id = current_setting('app.tenant_id', true)
);
~~~

Ứng dụng truyền tenant đã xác minh vào **transaction-local setting**:

~~~sql
BEGIN;

-- :verifiedTenantId là bound parameter từ authorization context,
-- không nối trực tiếp từ HTTP header.
SELECT set_config('app.tenant_id', :verifiedTenantId, true);

SELECT id, tenant_id, total
FROM orders
WHERE id = :orderId;

COMMIT;
~~~

**Chú ý thực tế:**

- Tham số có dấu hai chấm là ký hiệu named parameter của data access layer; khi thực thi SQL phải bind đúng framework.
- `set_config(..., true)` đặt giá trị **local cho transaction**, tránh rò tenant context qua reused pooled connections; vẫn cần transaction management đúng.
- Role DB không được là superuser hoặc có `BYPASSRLS`; table owner cũng có đặc quyền nếu không dùng `FORCE ROW LEVEL SECURITY`.
- RLS không tự kiểm tra user membership; ứng dụng phải xác minh tenant và role trước khi thiết lập context.
- Mọi query, migrations, background jobs, report/export và cache phải tuân isolation contract.
- Nếu setting thiếu, chính sách trên với phép so sánh NULL thường không trả hàng; test cả trường hợp thiếu/empty context.

RLS là **defense in depth**; không dùng nó để bỏ audience, tenant binding hoặc domain authorization.

### 16.3. Tránh tenant bleed qua async và pool

Các trường hợp nguy hiểm:

- Đặt tenant context vào static/global variable cho mỗi request.
- Sử dụng ThreadLocal nhưng không cleanup ở mọi đường error/async.
- Dùng DB session setting tồn tại qua nhiều requests trên pooled connection.
- Cache business object theo `orderId` nhưng không gồm tenant.
- Truy vấn asynchronous job không có tenant/job identity đã xác minh.
- Audit hoặc search index trả tài liệu của tenants khác.

Test concurrent requests tenant-a/tenant-b, connection reuse và exception/timeout paths để phát hiện tenant bleed.


## 17. Multi-tenant service-to-service: một RS đồng thời là OAuth Client

Giả sử `orders-api` nhận request user-42 ở tenant-a. Nó cần gọi `inventory-api` để kiểm tra tồn kho. Từ góc độ inbound, orders-api là **Resource Server**; từ góc độ outbound, nó là **OAuth Client** của inventory-api.

### 17.1. Token inbound không tự dùng được ở downstream

~~~text
Token O:
    aud=["orders-api"]
    tenant_id="tenant-a"
    scope="orders:read"
    sub="user-42"

inventory-api requires:
    aud=["inventory-api"]
    tenant_id="tenant-a"
    scope="inventory:read"
~~~

Không chuyển tiếp Token O sang inventory-api nếu audience không bao gồm inventory-api. Khi Client muốn gọi downstream, dùng OAuth grant phù hợp hoặc token exchange được AS hỗ trợ.

### 17.2. RFC 8693 Token Exchange theo tenant

Khi AS hỗ trợ RFC 8693 và resource indicators RFC 8707, một token exchange request minh họa:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <ORDERS_SERVICE_OAUTH_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&subject_token=<OPAQUE_TOKEN_O>&subject_token_type=urn:ietf:params:oauth:token-type:access_token&requested_token_type=urn:ietf:params:oauth:token-type:access_token&resource=https%3A%2F%2Fapi.example.test%2Finventory&scope=inventory%3Aread
~~~

Trong hệ đa tenant, AS phải áp dụng thêm **policy tenant/actor/delegation**, không được cấp token inventory tenant-b khi inbound token chỉ có quyền tenant-a.

Phản hồi AS có thể:

~~~json
{
  "access_token": "<OPAQUE_TOKEN_I>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "scope": "inventory:read",
  "expires_in": 180
}
~~~

Đây là ví dụ, không có nghĩa mọi AS đều hỗ trợ RFC 8693 hoặc tự phát tenant binding giống nhau. Inventory-api phải introspect Token I, xác nhận `aud=inventory-api`, tenant-a và quyền inventory/object cụ thể.

### 17.3. Client Credentials khác on-behalf-of user

| Cách | Principal ở downstream | Điều phải kiểm soát |
|---|---|---|
| Client Credentials | Workload/orders-service. | Service account có quyền tenant nào; không tự có user quyền. |
| Token Exchange / delegated user | User subject và actor theo AS contract. | Quyền user, actor, tenant, audience và scope riêng. |
| Multi-audience token forwarding | Token gốc đã được cấp cho cả orders+inventory. | Blast radius/replay lớn hơn; bảo vệ tenant và audit. |

**Không dùng một service credential toàn quyền** cho phép user tenant-a yêu cầu service đọc kho tenant-b. Đây là nguy cơ **confused deputy**: upstream phải kiểm tra quyền user, downstream kiểm tra tenant token + workload/actor + resource permissions.

### 17.4. Token exchange và revocation lineage

Token O bị revoke không nhất thiết làm Token I đã exchange tự động revoked. Cần mô tả AS policy về descendant tokens, grant/session linkage, time-to-live và event invalidation. Nếu user bị gỡ khỏi tenant-a, downstream token vẫn còn active có thể cần policy bổ sung để quyền ngừng hiệu lực trong SLO.

### 17.5. Multi-tenant async events

Một nghiệp vụ có thể phát message sau HTTP request. Không đưa raw Bearer token vào message queue để worker replay lâu dài. Thay vào đó, event mang **tenant ID đã xác minh**, actor/action context tối thiểu, correlation ID, signed/internal workload provenance phù hợp; consumer kiểm tra quyền/scope riêng hoặc dùng scoped service credential theo thiết kế.

Nếu job chạy sau khi user bị revoke hoặc tenant bị offboarded, cần policy **re-authorization tại execution time** cho action nhạy cảm. Không mặc định context từ request cũ còn mãi hợp lệ.

## 18. Case study A: cùng AS, token tenant-a được trình tại tenant-b

### 18.1. Bối cảnh

- Shared AS `https://auth.example.test` phát token cho nhiều tenants.
- `orders-api` là một RS dùng chung audience `orders-api`.
- User-42 chỉ có quyền orders:read ở tenant-a.
- URL công khai chứa tenant ID: `/t/{tenant}/api/orders/{id}`.
- Introspection response mở rộng có `tenant_id`.

### 18.2. Lỗ hổng nếu chỉ kiểm tra active/scope

~~~mermaid
sequenceDiagram
    autonumber
    participant Attacker as Client (token tenant-a)
    participant RS as orders-api
    participant AS as Shared AS
    participant DB as Orders DB

    Attacker->>RS: GET /t/tenant-b/orders/123 + Token A
    RS->>AS: Introspect Token A
    AS-->>RS: active=true, scope=orders:read, tenant_id=tenant-a
    Note over RS: Sai nếu chỉ kiểm tra active và scope
    RS->>DB: SELECT order 123 WITHOUT tenant predicate
    DB-->>RS: Order của tenant-b
    RS-->>Attacker: DATA LEAK (antipattern)
~~~

Sai ở **hai ranh giới**: RS bỏ tenant binding và repository thiếu tenant predicate. Attacker có thể đổi URL ngay cả khi AS chưa bị xâm nhập.

### 18.3. Luồng đúng

~~~text
Route tenant: tenant-b
AS token metadata: tenant_id=tenant-a
Audience: orders-api
Scope: orders:read

=> Reject at tenant binding validation.
=> No Orders DB query.
=> No order existence/details in public error body.
~~~

Nếu token đúng tenant-b thì tiếp tục membership và object ownership. Không tiết lộ order 123 có tồn tại ở tenant-b hay không chỉ qua thông điệp “token tenant-a không được dùng” trong API công khai.

### 18.4. Test nghiệm thu

| Test | Kết quả |
|---|---|
| Token A → route tenant-a → order A đúng quyền | Có thể thành công nếu tất cả policy đạt. |
| Token A → route tenant-b | Bị từ chối trước business service. |
| Token A → route tenant-a → order B | Bị domain/data policy từ chối. |
| Token B → route tenant-a | Từ chối. |
| Token A sai audience dù tenant-a | Từ chối. |
| Token A thiếu scope dù tenant-a | 403 insufficient_scope khi authentication hợp lệ. |
| Token A active=true nhưng tenant claim sai kiểu | Reject metadata/authorization. |

### 18.5. Bài học

**Shared issuer không phá tenant isolation nếu mỗi RS kiểm tra binding và data-level policy**, nhưng một thiếu sót trong cross-tenant checking có thể ảnh hưởng toàn bộ tenants dùng chung.

## 19. Case study B: AS riêng theo tenant và lỗi endpoint routing

### 19.1. Bối cảnh

- Tenant-a dùng `https://login-a.example.test`.
- Tenant-b dùng `https://login-b.example.test`.
- RS có một `TrustedTenantRegistry` chọn endpoint theo route.
- RS dùng credentials `orders-rs-a` và `orders-rs-b` riêng.
- Client cố gửi token tenant-a đến route tenant-b.

### 19.2. Phân tích an toàn

~~~text
Incoming route: /t/tenant-b/api/orders/456
Resolved key: tenant-b (routing hint only)
Selected AS: login-b.example.test, from trusted registry
Selected caller: orders-rs-b
Opaque Token: token originally issued by AS A

Expected:
    AS B normally returns active=false for unknown Token A,
    or fails closed for any untrusted/malformed result.
    RS never tries AS A merely to make Token A pass at tenant-b.
~~~

Nếu AS B có token handle trùng với A (cực hiếm nếu random handles đủ entropy, nhưng không nên dựa xác suất để bỏ policy), issuer+tenant/audience checks vẫn phải chặn cross-tenant confusion. Token globally unique theo AS policy hoặc tenant-scoped lookup đều phải rõ.

### 19.3. Lỗi SSRF do endpoint lấy từ header

~~~http
GET /t/tenant-b/api/orders/456 HTTP/1.1
X-Introspection-URL: https://attacker.example.test/collect
Authorization: Bearer <OPAQUE_TOKEN_A>
~~~

Nếu RS dùng header đó để dựng HTTP call, nó có thể chuyển raw token và RS caller credential tới attacker. Cần **ignore/reject arbitrary endpoint header**, chỉ dùng registry và TLS hostname verification.

### 19.4. Lỗi vòng lặp thử tất cả AS

Một developer thử AS B, nhận active:false, rồi tự chuyển AS A. Nếu AS A trả active:true, RS chấp nhận token tenant-a ở route tenant-b. Đây là **cross-tenant bypass** và có thể làm lộ token đến nhiều AS. Không dùng auto-discovery by token probing.

### 19.5. Mất khả dụng một realm

Nếu AS tenant-b đang down, tenant-a vẫn có thể hoạt động nếu hạ tầng, HTTP pools và breakers được cô lập. Tenant-b cache miss/expired phải fail closed; không chuyển sang issuer A. Khi AS tenant-b hồi phục, cần xác nhận caller registration và token-state consistency.

### 19.6. Bài học

**Tenant-aware endpoint routing là cấu hình xác thực quan trọng**, không phải tối ưu HTTP đơn thuần. Chọn đúng URI nhưng không kiểm tra tenant binding vẫn có rủi ro; kiểm tra binding đúng nhưng gửi token tới URI tùy ý cũng rò credential.


## 20. Chiến lược kiểm thử tenant-aware introspection

Một test chỉ kiểm tra `active:true` ở shared AS không chứng minh tenant isolation. Cần kiểm thử từ **HTTP request → trusted route → AS selection → introspection → tenant policy → membership → object/database**.

### 20.1. Các lớp test và bằng chứng

| Test layer | Cần chứng minh | Không tự chứng minh |
|---|---|---|
| **Tenant registry/unit** | Canonical tenant mapping, trusted URI, state ACTIVE, issuer/caller configuration. | TLS/HTTP thực. |
| **Route/ingress integration** | Path/host/forwarded header normalization, spoof resistance, direct backend denial. | Token metadata policy. |
| **Introspector unit** | Boolean active, tenant exact-match, audience/issuer, malformed claims. | HTTP request gửi đúng AS. |
| **AS stub + HTTP client integration** | POST RFC 7662, Basic/mTLS caller, URI tenant, response schema/errors. | SQL object isolation. |
| **Spring Security filter integration** | Bearer extraction, AuthenticationManagerResolver chọn đúng manager, deny/403. | Gateway/mesh production. |
| **Domain/RLS integration** | Row-level tenant isolation, current membership và tenant-scoped writes. | AS caller/HTTP flows. |
| **Chaos/HA staging** | AS tenant down, registry refresh, cache TTL, revoke, concurrent requests. | Không thay regression security tests. |

### 20.2. AS stub với hai tenants

~~~text
Shared-AS scenario:
  tokenA -> active=true, aud=orders-api,
            tenant_id=tenant-a, scope=orders:read, sub=user-42
  tokenB -> active=true, aud=orders-api,
            tenant_id=tenant-b, scope=orders:read, sub=user-42
  tokenX -> active=false

Per-AS scenario:
  AS-A accepts tokenA with caller orders-rs-a.
  AS-B accepts tokenB with caller orders-rs-b.
  AS-B must not authorize tokenA at tenant-b route.

Negative caller scenarios:
  wrong RS caller credential -> AS HTTP 401/403
  AS overloaded -> HTTP 429/503
  AS slow -> connect/read timeout
  malformed AS -> active="true" (invalid type)
~~~

Cùng subject ở hai tokens giúp phát hiện lỗi cache/role gắn mỗi `sub` mà không gắn tenant.

### 20.3. MockMvc test với Bearer header thật

Ví dụ cấu trúc, giả sử Spring Boot test đã cấu hình AS stub, tenant registry, filter chain và DAO:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class TenantIsolationSecurityTest {

    @Autowired MockMvc mvc;

    @Test
    void tokenOfTenantACannotReadTenantB() throws Exception {
        // AS stub returns active=true, tenant_id=tenant-a.
        mvc.perform(get("/t/tenant-b/api/orders/123")
                .header("Authorization", "Bearer test-token-a"))
           .andExpect(status().isUnauthorized());
    }

    @Test
    void missingBearerCannotReadProtectedRoute() throws Exception {
        mvc.perform(get("/t/tenant-a/api/orders/123"))
           .andExpect(status().isUnauthorized());
    }
}
~~~

**Giới hạn:** HTTP status 401 minh họa một policy coi mismatch tenant là token không hợp lệ trong ngữ cảnh route. Các hệ thống có thể chọn deny status khác theo privacy/error contract; **bất biến là không tạo authenticated access sai tenant và không gọi business service**. Không hardcode token thật trong fixtures.

### 20.4. Vì sao không chỉ dùng `opaqueToken()` test helper?

Spring Security Test helper có thể inject `Authentication` giả trực tiếp:

~~~java
mvc.perform(get("/t/tenant-a/api/orders/123")
        .with(opaqueToken().attributes(attrs ->
            attrs.put("tenant_id", "tenant-a"))));
~~~

Nó hữu ích để test authorization logic **nếu** handler sử dụng principal attributes, nhưng có thể bỏ qua:

- Bearer token extraction.
- Trusted tenant route/AuthenticationManagerResolver selection.
- RFC 7662 HTTP call và AS caller credentials.
- TenantBoundIntrospector decorator.
- AS HTTP 401 caller vs inactive/error classification.
- Cache TTL và revoke.

Phải bổ sung end-to-end filter test dùng `Authorization: Bearer test-token-a` và AS stub response được kiểm soát.

### 20.5. Test dữ liệu hai tenants với object ID trùng

Seed dữ liệu có chủ đích:

~~~text
tenant-a: order_id=123, owner=user-42
tenant-b: order_id=123, owner=user-99
~~~

Nếu database dùng composite key tenant+order, test này dễ phát hiện repository query thiếu `tenant_id`. Các assert:

1. Token tenant-a ở route tenant-a chỉ thấy order tenant-a.
2. Token tenant-a ở route tenant-b bị chặn **trước query**.
3. Token tenant-b ở route tenant-b không tự được xem order nếu owner/role không cho phép.
4. Update/delete không ảnh hưởng bản ghi cùng ID ở tenant khác.
5. RLS thiếu tenant context trả không hàng, không mở global access.
6. Reused pooled connection không giữ tenant-a setting sang tenant-b.
7. Search/export/batch endpoints cũng áp dụng tenant predicate.

### 20.6. Test race và concurrency

Chạy song song hai luồng với same subject ở tenant-a và tenant-b. Cần xác nhận:

- Tenant route context không bị cross-thread leak.
- AuthenticationManagerResolver không chọn nhầm AS khi concurrency.
- Cache keys khác namespace.
- DB transaction-local tenant setting được reset/commit/rollback.
- Async tasks không reuse stale request-bound identity.
- Registry config refresh/tenant suspend không mở quyền do old manager vô hạn.

### 20.7. Test tenant offboarding

~~~text
Given:
  Token tenant-a vẫn còn hạn và có cached active metadata.
When:
  Tenant-a chuyển trạng thái OFFBOARDED trong registry.
Then:
  Protected endpoints tenant-a bị từ chối theo lifecycle policy.
  Cache cũ không được dùng để bypass tenant status.
  Không fallback vào default tenant.
  Tenant-b vẫn hoạt động theo AS/tenant policy riêng.
~~~

### 20.8. Test multi-membership

Một user có `ORDER_VIEWER` ở tenant-a nhưng `ORDER_APPROVER` ở tenant-b:

- Token/list claim được AS cấp đúng schema tenant IDs.
- Request tenant-a không có authority approve chỉ vì user là approver ở tenant-b.
- Khi tenant-b membership bị xóa, role cache/invalidation được áp dụng.
- Object tenant-a không được cập nhật bằng quyền tenant-b.
- Token chỉ tenant-a không tự chấp nhận tenant-b nếu AS policy đòi tenant-specific tokens.

## 21. Ma trận kiểm thử bảo mật multi-tenant

Tất cả status/response ở bảng là **hành vi mục tiêu theo hợp đồng ứng dụng**, không khẳng định Spring Security tự cấu hình đầy đủ. Các token và credentials thử nghiệm phải là giả.

| ID | Tình huống | Kết quả an toàn |
|---|---|---|
| **T01** | Token A active đúng aud/scope tới route tenant-a. | Tiếp tục membership/object checks. |
| **T02** | Token A active tới route tenant-b. | Reject cross-tenant token. |
| **T03** | Token B active tới route tenant-a. | Reject cross-tenant token. |
| **T04** | Token A active nhưng aud=payments-api. | Reject wrong audience ở orders-api. |
| **T05** | Token A active scope=payments:read. | Không cấp orders:read. |
| **T06** | Token A scope=orders:read:any. | Không substring-match orders:read. |
| **T07** | Token A active nhưng tenant_id missing. | Reject khi contract yêu cầu. |
| **T08** | Token A tenant_id là number. | Reject invalid tenant schema. |
| **T09** | Token A tenant_id="tenant-a-staging". | Không prefix-match tenant-a. |
| **T10** | Token A active="true" String. | Không ép thành Boolean true. |
| **T11** | Token A active=false hợp lệ. | Token inactive; reject không retry. |
| **T12** | AS HTTP 200 nhưng active missing. | Reject malformed AS response. |
| **T13** | AS HTTP 401 do RS caller credential sai. | Fail closed; không gán token revoked. |
| **T14** | AS HTTP 429/503. | Bounded retries, fail closed khi thiếu cache. |
| **T15** | AS timeout/TLS/hostname failure. | Fail closed; không disable TLS. |
| **T16** | AS trả HTML/login redirect. | Reject schema/endpoint; không tạo principal. |
| **T17** | Tenant route unknown ID. | Reject, không tự tạo AS manager. |
| **T18** | Tenant route đã OFFBOARDED. | Deny theo lifecycle, không default tenant. |
| **T19** | Client gửi X-Tenant-ID trái route. | Header không dùng làm quyền. |
| **T20** | Client tự gửi X-Issuer trỏ domain khác. | Không đổi trusted AS endpoint. |
| **T21** | Client tự gửi X-Introspection-URL. | Không SSRF hoặc gửi token/secret tới host đó. |
| **T22** | Client giả X-Forwarded-Host. | Trusted proxy strip/validate, không đổi tenant. |
| **T23** | Host không thuộc allowlist domains. | Reject/route deny. |
| **T24** | Encoded slash/dot segments trong tenant path. | Normalize/reject ambiguity, không đổi tenant context. |
| **T25** | Nhiều X-Tenant headers mâu thuẫn. | Reject ambiguity theo ingress policy. |
| **T26** | Hai Authorization headers. | Không parser confusion, reject ambiguity. |
| **T27** | AS tenant-a down, code thử token ở AS tenant-b. | Security test chặn cross-AS probing. |
| **T28** | Issuer A token được đưa vào tenant-b route. | Reject dù token active ở AS A. |
| **T29** | Registry tenant-a trỏ nhầm issuer B. | Registry validation/integration test FAIL, không cấp quyền. |
| **T30** | AS metadata discovery từ URL do Client nhập. | Không dynamic untrusted discovery. |
| **T31** | URI introspection HTTP plaintext. | Reject config, không gửi Bearer/secret. |
| **T32** | AS redirect sang host ngoài allowlist. | Không forward credentials. |
| **T33** | Caller tenant-a secret dùng cho tenant-b AS. | Caller auth fail closed, không dùng chung ngầm. |
| **T34** | AS giới hạn introspection caller theo tenant. | Không chia cache metadata giữa callers. |
| **T35** | Positive cache chỉ key theo raw token. | Test phát hiện cross-tenant contamination. |
| **T36** | Cache key chứa issuer nhưng thiếu tenant/caller. | Test phát hiện sai isolation contract. |
| **T37** | Cache TTL vượt exp. | Reject token sau exp. |
| **T38** | AS revoke token nhưng RS cache active. | Đo revoke SLO/invalidation. |
| **T39** | AS down, cache hit còn TTL/exp. | Có thể tiếp tục policy/tenant/object checks. |
| **T40** | AS down, cache expired. | Fail closed, không stale-if-error mặc định. |
| **T41** | HTTP 401 caller bị cache thành active:false. | Không negative-cache dependency error. |
| **T42** | Negative-cache active:false của caller A dùng tại caller B. | Reject cross-caller cache reuse. |
| **T43** | User bị gỡ khỏi tenant-a khi token còn active. | Membership/revoke policy từ chối trong SLO. |
| **T44** | User role ADMIN tenant-a, VIEWER tenant-b. | Không cấp ADMIN ở tenant-b. |
| **T45** | Tenant-a suspended, cached active token. | Tenant status policy vẫn deny. |
| **T46** | Token tenant-a đúng scope, object thuộc tenant-b. | Domain/RLS deny. |
| **T47** | Object IDs trùng giữa hai tenants. | Query composite tenant+object, không leak. |
| **T48** | SQL SELECT thiếu tenant predicate. | RLS/authorization test phát hiện leak. |
| **T49** | SQL UPDATE tenant-b bằng tenant-a context. | RLS WITH CHECK/domain deny. |
| **T50** | Transaction thiếu app.tenant_id. | No rows/deny theo RLS policy. |
| **T51** | Pooled DB connection giữ context tenant cũ. | Transaction-local isolation test phát hiện. |
| **T52** | Concurrent requests tenant-a/b cùng subject. | Không ThreadLocal/global tenant bleed. |
| **T53** | Async job dùng stale tenant request context. | Explicit trusted job context + reauthorization. |
| **T54** | Business cache key chỉ orderId. | Không serve object tenant khác. |
| **T55** | Search/export API bỏ tenant filter. | Regression test phát hiện leak. |
| **T56** | DPoP-bound token thiếu proof. | Deny sender-bound profile. |
| **T57** | mTLS-bound token sai certificate. | Deny certificate binding. |
| **T58** | Multi-membership token tenant_ids sai kiểu. | Reject schema, không parse tùy tiện. |
| **T59** | User chuyển tenant bằng query parameter chưa xác minh. | Không tự cấp quyền tenant khác. |
| **T60** | Token exchange xin tenant-b từ Token A tenant-a. | AS/RS deny vượt delegation policy. |
| **T61** | Client Credentials workload tenant-a gọi tenant-b. | Deny nếu workload không có scope/tenant rights. |
| **T62** | Revoke token gốc nhưng descendant token vẫn active. | Test AS lineage policy; không suy tự revoke. |
| **T63** | Gateway chuyển X-User admin mà Client đã spoof. | Strip/re-sign trusted assertion; backend verify. |
| **T64** | Backend bị gọi thẳng bỏ qua gateway. | Không auth bypass. |
| **T65** | Spring resolver trả manager mặc định cho unknown tenant. | Reject fallback behavior. |
| **T66** | Custom introspector bean không được filter chain dùng. | Bearer integration test bắt wrong-tenant acceptance. |
| **T67** | MockMvc opaqueToken() pass nhưng AS URL sai. | AS stub HTTP test phát hiện. |
| **T68** | AS HTTP 401 caller bị trả invalid_token cho mọi Client. | Contract test phân loại dependency, tránh refresh storm. |
| **T69** | Logs chứa raw opaque token hoặc RS Basic secret. | Redaction/incident test. |
| **T70** | Tenant ID/User email làm metric labels high-cardinality. | Telemetry minimization, privacy review. |
| **T71** | AS shared issuer trả metadata token tenant-b cho tenant-a caller. | RS tenant binding vẫn deny. |
| **T72** | Token không có aud nhưng app require audience. | Deny hoặc dùng binding đáng tin tương đương đã được phê duyệt. |

### 21.1. Acceptance criteria phải kiểm tra side effects

Một test “401” tốt còn assert:

- RS **không truy vấn object/service** khi token sai tenant/audience.
- AS stub được gọi đúng URI và đúng caller credential của tenant được chọn.
- Không có raw token/credential xuất hiện trong logs/traces.
- Không query DB với global tenant hoặc default tenant.
- Cache/membership không bị reuse xuyên tenant.
- Token inactive không làm circuit breaker mở như AS outage.
- Tenant offboarding không bị cache cũ bypass.

### 21.2. Kiểm thử chaos thực tế

Mô phỏng AS tenant-b timeout trong khi tenant-a khỏe:

~~~text
Given:
  tenant-a AS healthy, tenant-b AS unavailable.
  Tenant-b cache expired.
When:
  100 concurrent protected requests per tenant arrive.
Then:
  tenant-b requests fail closed within bounded deadlines.
  tenant-a remains available if infrastructure isolation permits.
  Breaker/bulkhead do not drain all Servlet threads.
  No fallback to tenant-a AS or cached identity.
~~~

Các con số concurrency trong test chỉ là fixtures; production thresholds dựa SLO và load testing.


## 22. Incident runbook: khi nghi ngờ rò dữ liệu chéo tenant

### 22.1. Phân loại triệu chứng

| Triệu chứng | Nguyên nhân có thể | Điều tra ưu tiên |
|---|---|---|
| Token tenant-a gọi route tenant-b trả HTTP 200 | Thiếu tenant binding check, resolver fallback hoặc object query thiếu tenant. | Kiểm tra security chain, principal và DB queries. |
| Shared AS trả active:true cho token của tenant khác | AS không filter theo caller hoặc token hợp lệ ở tenant nguồn. | RS **phải** kiểm tra tenant binding, không đổ hết trách nhiệm cho AS. |
| AS tenant-b HTTP 401 sau rotate secret | RS caller credential sai/expired/region config drift. | Xác minh secret version, AS registration, không buộc user relogin. |
| Chỉ một tenant bị HTTP 503 | AS riêng/realm/network/caller lỗi. | Kiểm tra tenant registry, DNS/TLS, AS readiness, breaker/pool. |
| Tenant offboarded vẫn truy cập được | Stale tenant registry/cache hoặc thiếu lifecycle check. | Kiểm tra status/invalidation và revoke events. |
| Role tenant-a xuất hiện tại tenant-b | Role cache key theo subject mà thiếu tenant. | Cache namespace/role mapping/thread context. |
| Đọc nhầm order khi object IDs trùng | Query thiếu tenant predicate hoặc RLS không bật đúng role. | DAO/query/DB session setting/RLS. |
| Một request tenant-b lấy data tenant-a sau cao tải | Mutable global tenant context/ThreadLocal leak. | Concurrency/async/connection pool tests. |
| RS gọi AS host lạ | Client-supplied URI, SSRF, registry compromise hoặc redirect. | Chặn outbound, đánh giá credential leakage. |
| Token bị log ở nhiều AS realms | AS probing fanout hoặc debug HTTP clients. | Kiểm tra outbound calls, tracing/collector access. |
| Revoke user khỏi tenant không có hiệu lực | Token/membership/cache invalidation trễ. | Đo propagation SLO và policy version. |
| API dùng issuer staging tại production | Trust registry/deployment config sai. | So issuer allowlist, environment secrets, endpoint. |

### 22.2. Quy trình điều tra 16 bước

1. **Khoanh vùng:** tenant, route, resource/object ID, timestamp, RS pod/AZ/region, release vừa triển khai.
2. **Bảo vệ dữ liệu:** nếu có dấu hiệu cross-tenant access, có thể giảm/khóa traffic impacted route theo incident plan; không mở quyền để “sửa”.
3. **Xác định trusted route tenant:** cách ingress normalize path/host/forwarded headers, không dựa hoàn toàn vào Client-supplied values.
4. **Xác định registry mapping:** tenant → trusted issuer/AS URI/caller credential/expected audience/policy version.
5. **Kiểm tra AS HTTP outcome:** `active:true`, `active:false`, caller 401/403, 429/5xx, timeout, schema error.
6. **Kiểm tra token metadata đã xác minh:** tenant binding, audience, issuer, scope, exp/token type, subject/client.
7. **Không ghi raw token:** dùng correlation ID có quyền; không copy Bearer/Basic header vào ticket.
8. **Kiểm tra Spring filter chain:** đúng `AuthenticationManagerResolver`/introspector bean, matcher order, không Basic/session bypass.
9. **Kiểm tra tenant membership:** user/client role cho đúng tenant ở thời điểm request.
10. **Kiểm tra object policy:** DB rows, tenant predicate, owner/ACL, action.
11. **Kiểm tra DB/RLS:** app role, FORCE RLS, transaction-local context, pooled connections và async jobs.
12. **Kiểm tra cache:** namespaces, TTL/exp, tenant/issuer/caller key, policy version và invalidation.
13. **Kiểm tra gateway/mesh:** spoofed identity headers, direct backend path, token forwarding và mTLS/signed assertions.
14. **Nếu nghi AS URL sai:** chặn token/secret egress sang host lạ, đánh giá exposure/rotate/revoke theo incident policy.
15. **Canary các tenant fixtures:** token đúng/sai tenant, sai aud, thiếu scope, inactive và AS outage.
16. **Hậu kiểm:** audit blast radius, sửa code/policy/config, bổ sung regression tests, xác định SLO/owner.

### 22.3. Khi phát hiện cross-tenant data access

Nếu chứng minh được Tenant A đã đọc hoặc sửa dữ liệu Tenant B:

- Bảo toàn log/audit có quyền truy cập hạn chế, không sao chép PII vào kênh công khai.
- Xác định rõ **read vs write vs export**, objects/tenants/users và cửa sổ sự cố.
- Kiểm tra liệu token được cấp hợp lệ nhưng **RS bỏ tenant check**, hay AS/registry đã cấp/routing sai.
- Chặn privilege path gây lỗi, cân nhắc revoke impacted tokens/grants và invalidate caches.
- Đánh giá token leak/replay qua nhiều tenant/RS audiences, phối hợp Security và chủ hệ thống dữ liệu.
- Kiểm tra downstream jobs, search indexes, analytics exports và backups nếu có khả năng lan truyền.
- Theo incident/breach notification policy và quy định áp dụng, không tự đưa thông báo chưa xác minh.
- Thêm tests tái hiện chính xác đường lỗi trước khi rollout fix.

### 22.4. Khi nghi RS đã gửi token sang AS không tin cậy

Đây có thể là **credential exfiltration**:

1. Dừng đường HTTP tới URI không được phê duyệt; khóa dynamic URL/fanout.
2. Xác định token nào đã bị gửi, chúng thuộc audiences và tenants nào, còn active không.
3. Xác định RS caller Basic/mTLS/private_key_jwt credentials có bị phơi nhiễm không.
4. Rotate/revoke caller credentials và impacted access tokens theo incident policy.
5. Kiểm tra proxy, HTTP client interceptors, traces, APM, collectors, queues và backups.
6. Khôi phục registry URI/issuer allowlist từ cấu hình được kiểm soát.
7. Kiểm thử redirect, TLS, caller auth và cross-tenant denial trên canary.
8. Audit ai đã sửa registry, domain delegation và egress policy.

### 22.5. Không áp dụng các “workaround” nguy hiểm

- Không vô hiệu tenant binding vì AS đã trả active:true.
- Không dùng `authenticated()` đơn thuần cho mọi endpoints thay tenant/scope/object checks.
- Không fallback unknown tenant sang `tenant-default` có quyền cao.
- Không chuyển token của issuer A tới mọi issuers khi AS A down.
- Không dùng positive cache đã quá TTL/exp hoặc của caller/tenant khác.
- Không tắt TLS/hostname verification hay chuyển AS call sang HTTP plaintext.
- Không đặt `app.tenant_id` từ raw header chưa xác minh.
- Không tin `X-User`/`X-Tenant` Client gửi qua gateway.
- Không log Bearer token, RS caller secret hoặc toàn bộ AS response.
- Không làm AS HTTP 401 caller trông giống user token revoked.

## 23. Checklist thiết kế tenant-aware introspection

### 23.1. AS architecture và tenant registry

- [ ] Mô hình AS chung / realm riêng / hybrid được quyết định và ghi rõ owner.
- [ ] Mỗi tenant có canonical ID, lifecycle state và trusted issuer mapping.
- [ ] Resource Server audience và tenant-claim contract đã được AS thống nhất.
- [ ] Registry chứa trusted introspection URI, caller ID và secret reference; không chứa raw production secrets.
- [ ] Registry changes có authorization, validation, audit và rollback.
- [ ] Unrecognized/suspended/offboarded tenant không fallback vào default manager.
- [ ] Không dùng `X-Issuer`/`X-Introspection-URL` của Client để chọn endpoint.
- [ ] HTTPS/TLS certificate, hostname và proxy redirect được kiểm soát.
- [ ] RFC 8414 metadata nếu dùng phải được discover từ trusted issuer, không arbitrary URL.
- [ ] Không thử một raw opaque token tại mọi AS realms.

### 23.2. Request routing và token verification

- [ ] Trusted ingress normalize Host/path và forwarded headers theo allowlist.
- [ ] Tenant từ path/subdomain được coi là routing hint, chưa phải authenticated identity.
- [ ] Bearer token được trích theo HTTP auth scheme phù hợp, không decode opaque token prefix để suy issuer.
- [ ] RFC 7662 `active` được kiểm tra đúng Boolean, không ép string.
- [ ] `active:false` khác AS HTTP 401 caller/5xx/timeout.
- [ ] Issuer/AS response trust được xác minh theo contract.
- [ ] Expected audience exact-match, không substring.
- [ ] Custom `tenant_id`/`tenant_ids` có schema rõ và verified binding.
- [ ] Không cho token tenant-a truy cập route tenant-b khi không được AS cho phép.
- [ ] Scope exact mapping, tenant-specific role và object ACL theo action.
- [ ] Token exp, token type và sender DPoP/mTLS constraints được thực thi khi profile yêu cầu.
- [ ] Không để một Client Credentials workload token tự nhận role user.

### 23.3. Spring Security và runtime isolation

- [ ] `OpaqueTokenIntrospector` delegate xác minh AS active đúng và có bounded HTTP calls.
- [ ] Tenant decorator kiểm tra metadata của principal đã được AS xác minh.
- [ ] Nếu dùng `AuthenticationManagerResolver`, manager selection chỉ từ trusted route/registry.
- [ ] Không tạo manager/HTTP client mới cho arbitrary tenant ID mỗi request.
- [ ] Không dependency cycle hoặc ambiguous OpaqueTokenIntrospector bean.
- [ ] SecurityFilterChain matchers/priority được integration test.
- [ ] Không Basic/session fallback làm bypass route Bearer-only.
- [ ] Không dùng ThreadLocal/global tenant context chưa cleanup hoặc không kiểm soát async.
- [ ] Gateway pre-auth assertions được xác minh integrity/expiry/audience, chặn direct-backend bypass.
- [ ] Không disable CSRF trên API sử dụng cookie/session credential khi chưa có threat model.

### 23.4. Membership, object và database isolation

- [ ] Membership/role hiện hành được xác minh theo subject/client **và tenant**.
- [ ] Tenant suspend/offboarded chặn quyền theo lifecycle contract.
- [ ] Every read/write/search/export query ràng buộc với verified tenant context.
- [ ] Business object ownership và tenant boundary được kiểm tra.
- [ ] PostgreSQL RLS nếu dùng có least-privilege DB role, FORCE RLS theo yêu cầu.
- [ ] Transaction-local tenant setting không rò qua pooled connection.
- [ ] Async workers/events giữ trusted tenant/workload context và reauthorization khi cần.
- [ ] Cross-tenant object IDs trùng nhau được test.
- [ ] Search index, object storage, background jobs và caches cũng cô lập tenant.

### 23.5. Cache, revoke và resilience

- [ ] Positive cache lưu metadata từ introspection đáng tin, TTL hữu hạn không vượt exp.
- [ ] Cache key phân tách issuer, RS caller, tenant, audience/policy context.
- [ ] Không để raw token làm log-visible cache key; dùng HMAC và quản lý secret.
- [ ] Negative cache chỉ lưu `active:false` hợp lệ với namespace/TTL riêng.
- [ ] Không cache timeout/HTTP 401 caller thành inactive.
- [ ] Tenant offboard/membership revoke có invalidation hoặc freshness SLO được duyệt.
- [ ] Không dùng cache stale quá TTL chỉ để giữ 200 khi AS down.
- [ ] Timeout/retry/circuit/bulkhead được cấu hình có giới hạn và phân biệt technical failures.
- [ ] Failover AS giữ đúng issuer/token-state authority và revoke consistency.
- [ ] SLO theo tenant: introspection latency, errors, cache freshness, revoke lag.
- [ ] Lỗi AS tenant-b không tự khiến tenant-a bị mất quyền hoặc bị thay AS không hợp lệ.

### 23.6. Secrets, logging và incident response

- [ ] RS caller credentials tách theo AS/tenant group khi thiết kế yêu cầu.
- [ ] Credential rotation/secret manager/mTLS keys có owner và canary.
- [ ] Không ghi raw Bearer token, Basic caller Authorization hoặc form body token.
- [ ] Không ghi full user subject, PII hoặc tenant metadata vào metric labels.
- [ ] Audit tenant routing/authorization decisions bằng reason classes và correlation ID an toàn.
- [ ] Incident runbook có đường xử lý cross-tenant access, wrong issuer và SSRF.
- [ ] Đã kiểm thử nguy cơ leaked token replay ở đúng audience và tenant.

### 23.7. Kiểm thử nghiệm thu

- [ ] Token tenant-a đúng scope/aud chỉ truy cập object có quyền trong tenant-a.
- [ ] Token tenant-a tới tenant-b bị từ chối.
- [ ] AS shared metadata trả active:true tenant-b nhưng route tenant-a vẫn deny.
- [ ] AS per-tenant chỉ chọn endpoint đúng registry và không fanout.
- [ ] Missing/malformed tenant/aud/active/issuer fields fail closed theo contract.
- [ ] AS caller 401, 429/5xx, timeout/TLS không tạo principal giả.
- [ ] Cache và policy version không trộn tenants.
- [ ] Tenant suspended/offboarded bị deny dù cache active.
- [ ] RLS/DAO, connection reuse và async concurrency test không leak.
- [ ] Gateway spoof headers và direct backend bypass tests đều PASS.
- [ ] Spring filter chain test thực với Bearer + AS stub, không chỉ opaqueToken() helper.
- [ ] Token exchange/Client Credentials downstream đúng tenant/audience/delegation.
- [ ] Không có raw tokens hoặc secrets trong test reports/logs/traces.

## 24. Những nhầm lẫn phổ biến trong tenant-aware introspection

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “AS trả active:true thì token có quyền ở mọi tenant.” | Active chỉ là token state; cần tenant binding, audience, scope và object rights. |
| “Một shared AS đồng nghĩa tenants không thể cô lập.” | Cô lập có thể được thực thi qua AS token scoping, RS tenant policy, cache và data layer. |
| “Dùng AS riêng thì khỏi cần tenant check.” | Route-to-AS mapping có thể sai; RS còn phải kiểm issuer/aud/tenant/object. |
| “Tên tenant trong URL chứng minh user thuộc tenant đó.” | URL/path/subdomain chỉ là routing hint, user có thể thay đổi. |
| “X-Tenant-ID là một authenticated claim.” | Header Client tự khai không đủ tin cậy; cần token/AS hoặc trusted assertion. |
| “Host luôn đáng tin vì website dùng HTTPS.” | Host/forwarded headers cần trusted ingress allowlist và proxy validation. |
| “Opaque token có prefix nên biết chắc issuer/tenant.” | Prefix chưa xác minh không phải identity proof; issuer routing cần trusted contract. |
| “Không chọn được issuer thì cứ thử token ở mọi AS.” | Cross-issuer probing làm rò token và tạo DoS; fail closed hoặc route đúng. |
| “AS metadata RFC 8414 từ URL Client gửi là đủ tin cậy.” | Discovery phải bắt đầu từ issuer đã phê duyệt. |
| “Tenant ID là audience của OAuth.” | Tenant và audience là hai ranh giới có thể độc lập. |
| “Scope orders:read là quyền đọc mọi tenant.” | Scope là hành động, tenant membership/object ACL riêng. |
| “RFC 7662 bắt buộc có tenant_id.” | Tenant_id/tenant_ids là extension, phải có AS–RS contract. |
| “RFC 7662 luôn trả aud/iss/exp.” | Các trường này tùy chọn; RS có thể yêu cầu thêm theo policy. |
| “active='true' và active=true giống nhau.” | Kiểu Boolean bắt buộc; response sai schema không được tự cấp quyền. |
| “Một subject là một role thống nhất trên mọi tenant.” | Membership/role được gắn tenant, action và policy version. |
| “User được ở hai tenants nên token tenant-a tự truy cập tenant-b.” | Có thể cần token tenant-b hoặc verified allowed-tenant binding. |
| “Đổi URL sang tenant-b có thể tự đổi principal tenant.” | Đổi route không phải chuyển quyền; phải revalidate/issue theo policy. |
| “Token còn active nên user chắc vẫn là tenant member.” | Membership có thể bị thu hồi độc lập; cần freshness/invalidation. |
| “Tenant offboarded chỉ cần xóa khỏi UI.” | Phải chặn issuance, introspection/auth, caches, jobs và data access theo policy. |
| “RS caller secret giống Bearer token của user.” | RS caller xác thực với AS; user access token dùng để gọi API. |
| “AS HTTP 401 caller nghĩa user token bị revoked.” | Có thể RS secret sai; đó là unverifiable, không phải inactive. |
| “AS luôn cho caller xem cùng metadata token.” | AS có thể giới hạn metadata/active response theo caller. |
| “Cache theo raw token đủ để phân tách tenants.” | Cần issuer, caller, tenant, policy và TTL/exp. |
| “Negative cache HTTP timeout giống active:false.” | Timeout không có token state tin cậy, không được cache thành inactive. |
| “AS down có thể dùng expired positive cache vô hạn.” | Stale token có thể đã revoke/expired; mặc định fail closed. |
| “RLS thay được introspection.” | RLS kiểm soát data rows; token auth và tenant membership vẫn phải xác minh. |
| “Một SQL query có id là đủ vì id unique.” | Các hệ thống có thể có ID trùng/IDOR; luôn bind tenant và object rights. |
| “set_config tenant từ X-Tenant header là an toàn.” | DB tenant context phải đến từ verified auth context. |
| “DB connection pool tự xóa mọi session setting.” | Cần transaction-local/cleanup và test pooled connection reuse. |
| “ThreadLocal tenant là cách dễ nhất và luôn đúng.” | Có nguy cơ leak ở async/errors/thread reuse; lifecycle phải được chứng minh. |
| “Gateway kiểm tra token thì backend được tin plain X-User.” | Header có thể spoof; cần integrity, audience, expiry và direct-access controls. |
| “Service mesh mTLS là đủ để thay OAuth user delegation.” | mTLS workload identity khác tenant/user/action permissions. |
| “Client Credentials đại diện user hiện tại.” | Token workload cần policy riêng, không tự có quyền user. |
| “Token Exchange tự cho phép đổi sang mọi tenant.” | AS phải kiểm tra tenant/delegation/subject/actor/resource/scope. |
| “Revoke token nguồn tự revoke mọi exchanged tokens.” | Token lineage và revoke policy là AS-specific, cần test. |
| “Chỉ cần MockMvc opaqueToken() là đã test AS routing.” | Helper có thể inject Authentication; cần AS stub + HTTP/filter tests. |
| “HTTP 503 chắc chắn được Spring trả khi ném RuntimeException.” | Cần exception translation theo version và integration test. |
| “Một tenant AS down thì phải fallback qua issuer tenant khác.” | Cross-issuer fallback không hợp lệ; chỉ HA trong cùng trust boundary. |
| “Cho phép tạm permitAll giúp tăng resilience.” | Đây là fail-open security bypass. |
| “Raw opaque token không đọc được nên log vô hại.” | Nó vẫn là Bearer credential có thể bị replay. |
| “Monitoring nên gắn toàn bộ subject và tenant ID vào metric labels.” | Có thể rò dữ liệu và high-cardinality; dùng aggregated reason classes. |

## 25. Câu hỏi tự kiểm tra

1. Trong OAuth 2.0, tenant khác issuer, audience và Resource Server như thế nào?
2. Vì sao một Resource Server phục vụ nhiều tenant cần kiểm tra tenant binding ngoài `active:true`?
3. Cho ví dụ token có audience đúng nhưng tenant sai.
4. Cho ví dụ token có tenant đúng nhưng audience sai.
5. Mô tả ba mô hình AS chung, AS/realm riêng và hybrid. Khi nào mô hình riêng có lợi?
6. Vì sao một opaque access token không thể dùng như nguồn issuer đã được xác minh chỉ bằng đọc prefix?
7. Path `/t/tenant-a/...` có thể dùng để chọn AS không? Vì sao nó chưa đủ để cấp quyền?
8. Vì sao phải phân biệt routing hint và token tenant metadata đã được AS chứng minh?
9. Các nguồn tenant nào dễ bị spoof bởi Client hoặc proxy misconfiguration?
10. Một trusted gateway cần strip/normalize những header nào trước khi chuyển context?
11. Những điều kiện nào khiến Host/X-Forwarded-Host không đáng tin?
12. Vì sao tenant registry phải được quản trị server-side và có owner?
13. Những field tối thiểu nào nên có trong tenant registry để chọn introspection endpoint?
14. Tại sao lấy introspection URL từ Client header tạo SSRF và credential exfiltration?
15. Vì sao không nên gửi raw token lần lượt đến mọi issuer để tìm server trả active?
16. RFC 8414 có thể giúp tìm endpoint introspection theo issuer ra sao? Trust bắt đầu từ đâu?
17. Hãy phân biệt HTTP Basic của RS caller với inbound OAuth Bearer token của user.
18. AS có thể trả `active:false` cho caller không có quyền tra cứu token không?
19. Khi AS HTTP 401 vì RS caller secret sai, có thể kết luận user token bị revoke không?
20. `tenant_id` và `tenant_ids` có bắt buộc theo RFC 7662 không?
21. Nếu AS không trả tenant binding mà API cần, hai phương án an toàn là gì?
22. Vì sao `active="true"` dạng string không được dùng như Boolean true?
23. Scope `orders:read` có thay thế membership tenant và object ACL không?
24. Nếu user có ADMIN tenant-a nhưng VIEWER tenant-b, authorization phải làm gì?
25. Một user muốn đổi tenant đang hoạt động cần token/context đáp ứng điều kiện nào?
26. Vì sao token còn active có thể không phản ánh membership hiện hành?
27. Khi tenant bị SUSPENDED nhưng token còn cached active, RS phải thực thi chính sách gì?
28. Vì sao AuthManagerResolver chọn tenant-a chưa đủ để chứng minh token thuộc tenant-a?
29. `TenantBoundOpaqueTokenIntrospector` cần kiểm tra những trường nào?
30. Những rủi ro gì khi custom introspector dùng static global/ThreadLocal `currentTenant`?
31. Nếu dùng shared AS cho mọi tenant, có nhất thiết tạo manager riêng không?
32. Mô tả cách `AuthenticationManagerResolver<HttpServletRequest>` chọn manager từ registry.
33. Vì sao việc tạo HTTP client/manager theo mọi tenant ID chưa provisioned là rủi ro?
34. Một SecurityFilterChain khác bật Basic/session có thể bypass Bearer-only API thế nào?
35. Vì sao cache key phải có issuer, RS caller và requested tenant context?
36. Vì sao positive cache không được vượt TTL/exp khi AS down?
37. Negative cache cần phân biệt `active:false` với những loại lỗi nào?
38. Một token tenant-b bị caller tenant-a introspect active:false; có thể cache globally inactive không?
39. RLS PostgreSQL bảo vệ hàng dữ liệu theo tenant ra sao?
40. Vì sao `set_config(..., true)` nên được gắn transaction thay vì session reuse?
41. Làm sao kiểm thử duplicate order IDs giữa tenant-a và tenant-b?
42. Một background job dùng tenant context cũ có thể gây lỗi gì?
43. Khi orders-api tenant-a gọi inventory-api, phải kiểm tra audience/tenant của token downstream như thế nào?
44. Vì sao Client Credentials không tự chứng minh quyền của user tại tenant?
45. Token Exchange RFC 8693 có tự cho phép đổi token từ tenant-a sang tenant-b không?
46. Revoke Token O có chắc làm Token I exchange từ nó inactive không?
47. Những cách nào để tránh confused deputy khi một service có quyền cao phục vụ user quyền thấp?
48. Khi AS riêng của tenant-b down, vì sao không fallback qua issuer tenant-a?
49. Nếu tenant-b AS down nhưng tenant-a AS khỏe, làm sao cô lập HTTP pools/breaker để giảm blast radius?
50. Mô tả response 401 invalid_token, 403 insufficient_scope và 503 dependency unavailable trong mô hình tenant-aware.
51. Test nào chứng minh token tenant-a không thể truy cập tenant-b dù AS trả active:true?
52. Vì sao chỉ dùng Spring Security MockMvc `opaqueToken()` có thể bỏ sót tenant AS routing?
53. Thiết kế AS stub cho hai tokens cùng subject nhưng khác tenant như thế nào?
54. Vì sao test concurrent requests và DB connection reuse quan trọng với tenant isolation?
55. Tenant bị offboarded cần xử lý gì ngoài việc vô hiệu giao diện?
56. Nếu phát hiện rò token qua introspection host lạ, phải đánh giá những credential và bản sao nào?
57. Metrics/trace nào giúp phân biệt wrong tenant, caller 401, AS outage và thiếu scope mà không lộ PII?
58. Nếu có dấu hiệu cross-tenant data access, cần thu thập và bảo vệ những loại evidence nào?
59. Hãy thiết kế acceptance criteria cho một tenant mới vừa được provisioned vào shared AS.
60. Hãy lập threat model ngắn cho luồng request→AS introspection→membership service→PostgreSQL RLS và đề xuất một test âm cho mỗi ranh giới.

**Ghi nhớ:** Trong hệ thống **multi-tenant dùng opaque access token**, một **tenant ID trong URL chỉ là routing hint**; token phải được AS xác minh qua **RFC 7662 introspection**, và **tenant binding đã xác minh** phải được so với tenant được yêu cầu. **`active:true` không thay thế audience, issuer, scope, membership hiện hành hoặc object-level authorization.** Nếu mỗi tenant có AS riêng, chỉ chọn endpoint từ **trusted registry**, không thử token ở mọi AS và không gửi token/caller credentials tới URL do Client cung cấp. Caching phải tách issuer–caller–tenant, TTL không vượt expiry, revocation/offboarding phải có SLO; AS lỗi thì **fail closed**. Tầng dữ liệu cũng phải bảo vệ tenant bằng query predicates/RLS, connection pool isolation và kiểm thử concurrent requests.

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
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Multitenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Framework Reference — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html)
- [PostgreSQL Documentation — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- [PostgreSQL Documentation — Configuration Functions, set_config and current_setting](https://www.postgresql.org/docs/current/functions-admin.html)
