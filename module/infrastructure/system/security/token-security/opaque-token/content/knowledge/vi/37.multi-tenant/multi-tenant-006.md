# Audience theo tenant trong OAuth 2.0 opaque token: ràng buộc đúng tài nguyên và ngăn truy cập chéo tenant

**Audience theo tenant** là cách ràng buộc một access token với **đúng tài nguyên thuộc tenant đích**, thay vì cho token đó sử dụng không phân biệt giữa các khách hàng/tổ chức cùng chạy trên một hạ tầng. Trong hệ thống SaaS multi-tenant, các endpoint của tenant A và tenant B có thể cùng nằm trên một Resource Server (RS), cùng sử dụng Authorization Server (AS), cùng cần scope `orders:read`, nhưng **không vì vậy mà token của A được phép đọc Orders của B**.

Bài học thuộc chương **Multi-tenant**, đề mục **Audience theo tenant**, của module **`SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`**. Mục tiêu module là hiểu opaque access token trong OAuth 2.0, khác biệt với JWT và cách Resource Server xác minh hiệu lực bằng **RFC 7662 introspection**, đồng thời thiết kế scope, audience, expiration, revocation, caching và khả năng chịu lỗi. Trọng tâm ở đây là **không nhầm audience của API với tenant authorization, và biết khi nào cần audience chi tiết tới tenant**.

> **Bất biến bảo mật:** Đối với request nhắm tenant B, hệ thống phải kiểm rằng **token thực sự được cấp cho tài nguyên/tenant B theo hợp đồng AS–RS**, và caller được phép thực hiện thao tác đối với đối tượng thuộc B. `active:true` cùng `scope=orders:read` **không đủ**. Nếu token chỉ dành cho A, B phải từ chối; nếu thiếu dữ liệu tin cậy để kiểm tenant binding bắt buộc, **fail closed**. Không dùng header `X-Tenant` hay path segment tự khai làm bằng chứng quyền.

**Điểm chuẩn quan trọng:** [RFC 8707, mục 3](https://www.rfc-editor.org/rfc/rfc8707#section-3) thảo luận trực tiếp multi-tenant và khuyến nghị URI của protected resource chứa phần nhận diện tenant khi cần ngăn token bị dùng giữa các tài nguyên của tenant khác nhau. [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700#section-2.3) yêu cầu Resource Server từ chối token không intended for that resource. Tuy nhiên **không phải mọi ứng dụng multi-tenant bắt buộc có một giá trị `aud` khác nhau cho từng tenant**: audience API chung + **tenant binding/ACL đáng tin cậy** là mô hình khác, có giới hạn và rủi ro riêng. Bài sẽ phân tích cả hai thay vì đơn giản hóa thành “`aud` luôn bằng `tenant_id`”.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt `aud`, `tenant_id`, `iss`, `sub`, `client_id`, `scope`, resource URI và tenant membership.
2. Đánh giá khi nào AS nên phát access token **audience riêng theo tenant**, khi nào một **shared API audience + tenant authorization** đáp ứng threat model.
3. Sử dụng **RFC 8707 Resource Indicators** để client xin token dành cho một resource URI có tenant identifier.
4. Giải thích vì sao `resource` mà client xin không tự chứng minh quyền: AS vẫn phải xác minh allowed tenants, resource và grants.
5. Hiểu `active:true` từ RFC 7662 không tự xác nhận token dùng được tại mọi tenant/RS.
6. Thiết kế exact-match audience, tenant claim, issuer/trust validation và object ACL khi RS nhận một request.
7. Xử lý một user thuộc nhiều tổ chức, client-credentials workload, tenant switching và token exchange mà không nâng quyền ngầm.
8. Triển khai **Spring Security opaque introspection** với validator ràng buộc audience/tenant và cấu hình tenant resolver an toàn.
9. Phân vùng cache, quản lý expiration/revocation, stale authorization, AS outage và multi-region consistency.
10. Xây dựng test matrix chống cross-tenant token replay, IDOR, host-header confusion, cache contamination và fail-open.

## 2. Mô hình: một ứng dụng SaaS, hai tenant, cùng Orders API

Giả sử nền tảng Orders phục vụ:

| Thành phần | Tenant A | Tenant B |
|---|---|---|
| Tenant key nội bộ | `tenant-a` | `tenant-b` |
| API URL minh họa | `https://api.example.com/tenants/tenant-a/orders` | `https://api.example.com/tenants/tenant-b/orders` |
| Client/BFF | `portal-a` | `portal-b` |
| AS | `https://auth.example.com` | Có thể chung AS hoặc AS khác |
| Scope cần đọc | `orders:read` | `orders:read` |
| Audience ràng buộc tenant, ví dụ | URI Orders của tenant A | URI Orders của tenant B |
| Domain policy | Membership/ACL A | Membership/ACL B |

**Tenant key** là định danh canonical do hệ thống quản lý. Đừng nhầm slug URL hiển thị với khóa định danh ổn định nếu slug có thể đổi, được tái sử dụng hoặc không duy nhất theo vùng.

### Sai lầm đầu tiên

```text
Both tenants use:
  scope = orders:read

Developer incorrectly concludes:
  If token is active AND has orders:read => can read any order.
```

Đây là **cross-tenant authorization bypass/IDOR**: token có scope loại thao tác đúng, nhưng chưa được xác minh **đúng tenant và đúng object**.

### Tách ba câu hỏi

- **Audience:** Token được phát cho API/resource nào? Có gắn tenant vào resource boundary không?
- **Tenant authorization:** Caller có được phép hoạt động trong tenant hiện tại không?
- **Object authorization:** Caller có được đọc Order 42 ở tenant đó không?

Một câu trả lời “có” ở tầng trước **không tự làm tầng sau đúng**.

## 3. Sáu định danh cần phân biệt

| Dữ liệu | Ví dụ | Vai trò | Không được suy |
|---|---|---|---|
| `aud` | `https://api.example.com/tenants/tenant-a/orders` | Intended recipient/resource | Không tự bằng subject/owner |
| `tenant_id` | `tenant-a` | Context tổ chức theo token/AS profile | Không tự cấp toàn bộ ACL |
| `iss` | `https://auth.example.com` | Issuer/trust domain | Không luôn ánh xạ 1:1 với tenant |
| `sub` | `user-842` | Subject identity theo AS profile | Không luôn là email hoặc tenant |
| `client_id` | `orders-bff` | OAuth client được AS nhận diện | Không phải resource audience |
| `scope` | `orders:read` | Loại thao tác đã được cấp | Không tự giới hạn tenant nếu chỉ là tên scope |

```text
sub       = who is represented by token?
client_id = which OAuth client obtained/uses token?
iss       = which trusted issuer made the assertion?
aud       = where may this token be redeemed?
scope     = which kind of action may be performed?
tenant_id = in which tenant context is this authorization valid?
objectACL = on which exact object is access permitted?
```

**Cảnh báo:** `tenant_id` **không phải một registered core introspection claim bắt buộc trong RFC 7662**; nó là extension metadata hoặc một phần của profile. `aud` và `iss` cũng là **OPTIONAL** trong RFC 7662 response. Nếu design đòi những thuộc tính ấy, phải có AS–RS contract rõ, không mặc định chúng luôn tồn tại.

## 4. Sơ đồ kiểm tra request theo tenant

```mermaid
flowchart TD
    REQ["GET /tenants/tenant-b/orders/42 + Bearer T"] --> ROUTE["Resolve requested tenant B from trusted route registry"]
    ROUTE --> AUTH["Trusted AS introspection or verified cache"]
    AUTH --> ACTIVE{"Verified active + required token metadata?"}
    ACTIVE -- "No / unknown" --> DENY["DENY / fail closed"]
    ACTIVE -- "Yes" --> AUD{"aud includes exact resource audience for tenant B?"}
    AUD -- "No" --> DENY
    AUD -- "Yes" --> TID{"Trusted tenant binding includes B?"}
    TID -- "No" --> DENY
    TID -- "Yes" --> SCOPE{"SCOPE_orders:read granted?"}
    SCOPE -- "No" --> NO_SCOPE["DENY insufficient permission"]
    SCOPE -- "Yes" --> ACL{"Subject/client authorized for Order 42 in B?"}
    ACL -- "No" --> NO_SCOPE
    ACL -- "Yes" --> OK["Return allowlisted data"]
```

Đây là **kiến trúc strict tenant-bound audience** để giảng giải. Với mô hình **shared API audience** (mục 7), kiểm `aud` vẫn phải xác minh Orders API, còn tenant binding dựa vào `tenant_id`/grant/membership/ACL; không được bỏ các bước chỉ vì `aud` chung.

## 5. RFC 8707: resource URI có tenant identifier

**Resource Indicators for OAuth 2.0 (RFC 8707)** định nghĩa tham số `resource` để client mô tả **protected resource đích** khi xin token.

Ví dụ (không kèm credentials):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <trusted-client-authentication>

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.com%2Ftenants%2Ftenant-a%2Forders
```

Ví dụ trên là **client credentials flow** để minh họa tham số; AS phải hỗ trợ `resource` với grant và xác minh client được cấp quyền tại tenant A.

### Chuẩn nói gì và không nói gì?

- `resource` là **absolute URI**; không có URI fragment và theo RFC 8707 có các điều kiện với query.
- Client **có thể** yêu cầu resource; **AS phải kiểm policy** trước khi phát access token.
- AS có thể chuyển resource URI thành `aud` cùng URI hoặc thành identifier theo hợp đồng.
- `resource` có thể được đưa vào authorization request và/hoặc token request theo flow/profile.
- Với multi-tenant, URI đủ cụ thể nên có **thành phần phân biệt tenant** nếu ranh giới audience cần theo tenant.
- AS không bắt buộc cấp token cho mọi `resource` được client gửi; AS có thể từ chối với `invalid_target` khi thích hợp.
- Một token có nhiều audiences có thể tồn tại, nhưng làm tăng trust/blast radius; không chọn mặc định.

**Không lấy `resource` từ request do client khai rồi coi nó là token đã được phép cho tenant đó.** Mọi cấp phát vẫn tuân client registration, allowed resource, subject/tenant membership, consent và grant policy.

## 6. Mô hình A: audience riêng từng tenant

AS phát token:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-842",
  "client_id": "orders-bff",
  "aud": [
    "https://api.example.com/tenants/tenant-a/orders"
  ],
  "tenant_id": "tenant-a",
  "scope": "orders:read",
  "exp": 1924992000
}
```

Khi request tới `/tenants/tenant-b/orders/42`, RS tìm **expected audience của tenant B** từ **registry đáng tin**:

```text
expected = https://api.example.com/tenants/tenant-b/orders
actual   = https://api.example.com/tenants/tenant-a/orders
RESULT   = DENY
```

**Đặc tính:**

- Giảm cơ hội replay token của A tại resource của B.
- Làm rõ intended tenant ở tầng access-token resource binding.
- Dễ kiểm soát khi mỗi tenant có endpoint/audience riêng.
- Khi client switch tenant, thường cần token dành cho tenant mới.
- Nếu một user hợp pháp thuộc cả A và B, không có nghĩa token A tự valid tại B.
- AS/RS phải đồng bộ canonical resource identifiers, tenant rename/migration và routing.
- Số resource identities có thể tăng nhiều theo số tenant, cần registry/lifecycle rõ.

### Khi phù hợp?

Multi-tenant SaaS có tenant-isolation strict, APIs chứa tenant trong host/path, rủi ro leak cao hoặc khách hàng yêu cầu không thể sử dụng credential của tenant này tại tenant khác. **Đây là mẫu đúng hướng với lưu ý multi-tenant trong RFC 8707 `3**, nhưng vẫn cần tenant membership và object ACL.

## 7. Mô hình B: audience API chung + tenant binding riêng

Một nền tảng có thể dùng chung audience:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-842",
  "client_id": "orders-bff",
  "aud": ["orders-api"],
  "tenant_id": "tenant-a",
  "scope": "orders:read",
  "exp": 1924992000
}
```

Ở đây `aud=orders-api` chỉ xác minh token dành cho **Orders API**, không xác định tenant.

### Điều kiện an toàn phải thêm

```text
Requested route tenant = tenant-b
Trusted token tenant   = tenant-a

audience matches Orders API?  YES
token tenant matches request? NO

RESULT = DENY
```

**Không đủ** nếu chỉ kiểm `aud=orders-api` và scope. Phải kiểm thêm một tenant binding **đáng tin**: `tenant_id` được AS xác thực, grant resource partition, tenant-scoped session/entitlement đã được xác minh hoặc một cơ chế tương đương. Sau đó kiểm tiếp ACL.

### Trade-off

| Tiêu chí | Tenant-specific audience | Shared API audience + tenant binding |
|---|---|---|
| Token dùng sai tenant | Chặn tại audience check | Chặn ở tenant authorization check |
| Resource URI per tenant | Có, dễ mapping tenant | Không bắt buộc |
| AS registration/scale | Nhiều resource identities | Ít hơn |
| Rủi ro code quên check tenant | Vẫn nguy hiểm, nhưng audience thêm lớp | Rất nguy hiểm |
| Tenant switch | Thường xin token audience mới | Có thể xin token tenant-bound mới |
| Multiple-tenant grants | Cần đặc tả rõ | Cần tenant membership/set constraints rõ |
| Object ACL | Vẫn bắt buộc | Vẫn bắt buộc |
| Phù hợp khi | Isolation strict/token boundary theo tenant | API chung và tenant policy cực chặt |

**Không tuyên bố mô hình B đáp ứng một tenant-specific audience requirement chỉ vì có tenant claim.** Nếu threat model/contract yêu cầu token chỉ có intended audience của tenant, phải thực hiện thật ở AS/resource boundary hoặc có cơ chế tương đương được phê duyệt.

## 8. Mô hình C: mỗi tenant một issuer / Authorization Server

Một SaaS phục vụ nhiều enterprise IdPs:

```text
tenant-a -> AS-A: https://login-a.example.org
tenant-b -> AS-B: https://login-b.example.org
tenant-c -> AS-C: https://login-c.example.org
```

Mỗi tenant có thể có **issuer riêng**, introspection endpoint và RS client credential riêng. Nhưng:

- **Issuer ≠ tenant** theo quy luật toàn cầu. Một issuer có thể cấp cho nhiều tenant; một tenant có thể liên kết nhiều issuers.
- Không được dùng `iss`/prefix lấy từ opaque token string chưa xác minh để tự động chọn nơi gửi token.
- Không tự tạo `OpaqueTokenIntrospector` tới URL/hostname do caller nhập; đó là SSRF, credential leak và trust substitution.
- Nếu chọn AS dựa trên **request tenant route**, selector chỉ quyết định **profile cần dùng**, không xác minh bearer. Profile phải nằm trong **allowlisted registry**.
- Sau introspection, bắt buộc so result issuer/trust anchor, audience, tenant binding và scopes.
- Không thử lần lượt token tại tất cả các AS cho tới khi gặp `active:true`; có thể làm lộ token giữa tenants.
- Nếu AS không trả `iss` trong response, trusted provenance có thể dựa vào **authenticated, preconfigured introspection endpoint/AS identity** theo contract; không tạo `iss` từ untrusted header.

### Minh họa

```text
Request /tenants/tenant-b/orders
   -> trusted route registry: tenant-b uses AS-B
   -> RS authenticates to AS-B as registered resource client
   -> AS-B introspects opaque token
   -> only if verified active + tenant-b + correct audience -> proceed
```

**Giá trị `tenant-b` trong URL không tạo quyền**; nó chỉ chọn **một tập điều kiện xác thực cần chứng minh**. Bearer token của A gửi tới B sẽ bị từ chối theo AS-B/profile B.

## 9. Cách xác định tenant từ request mà không bị spoof

Tenant có thể được chỉ định qua:

| Vị trí | Ví dụ | Vấn đề cần kiểm |
|---|---|---|
| Path | `/tenants/tenant-a/orders` | Canonicalization, route matching, tenant tồn tại |
| Host/subdomain | `tenant-a.api.example.com` | Host header trust, TLS/gateway routing |
| Custom header | `X-Tenant: tenant-a` | User-controlled; chỉ là yêu cầu chọn tenant |
| BFF session | Active tenant trong server-side session | Session binding/CSRF và membership |
| mTLS client identity | Workload/service registration gắn tenant | Certificate trust/client mapping |
| Token metadata | `tenant_id=tenant-a` | Chỉ tin sau khi AS verified token |

**Quan trọng:** Tenant selector từ path/host/header **có thể do client điều khiển**, nhưng vẫn có thể dùng để chọn **expected tenant**/profile nếu giá trị được canonicalize và tra **allowlisted tenant registry**. Điều không được làm là coi selector ấy **bằng chứng caller có quyền**.

### Guardrails

- Decode/canonicalize path theo web framework, tránh double encoding và prefix matching lỏng.
- Kiểm allowed tenant IDs chính xác, không nối trực tiếp vào AS URL.
- Không dựa vào raw `Host` hoặc `X-Forwarded-Host` nếu proxy chưa chặn/normalize untrusted headers.
- Với tenant aliases/slugs được đổi tên, map về tenant ID bất biến trong registry; không tái sử dụng slug cũ tạo cross-tenant confusion.
- Route tenant không được tự thay `tenant_id` trong principal.
- Nếu không xác định tenant/profile chính xác, **deny**, không fallback sang “default tenant”.
- Test path rewriting ở gateway và Servlet context path có thể khiến route resolver đọc sai tenant.

## 10. Canonical audience URI và exact-match policy

Ví dụ AS–RS đăng ký:

```text
tenant-a audience =
  https://api.example.com/tenants/tenant-a/orders

tenant-b audience =
  https://api.example.com/tenants/tenant-b/orders
```

**So khớp exact trên identifier canonical được đăng ký** (sau mapping tin cậy), không đoán:

```text
aud.contains("tenant-a")                   // KHÔNG đủ
aud.startsWith("https://api.example.com")  // KHÔNG phân biệt tenant
aud.endsWith("/orders")                    // KHÔNG phân biệt tenant
aud.regex(".*tenant.*")                    // Không có security semantics
```

### Vấn đề normalization

- URL có trailing slash hay không: AS/RS phải thống nhất một canonical form.
- Host case/IDNA, percent encoding, path case: **đừng tự normalize tùy tiện** khiến hai resource khác nhau bị đồng nhất.
- Query/fragment: với RFC 8707, resource URI không có fragment; query thường không nên dùng.
- Alias domains/vanity domains: mapping về canonical resource ID phải từ registry đáng tin.
- Tenant ID đã đổi: đăng ký version/audience migration có sunset, tránh accept mọi aliases vô hạn.
- Không so `aud` với raw request URL do client/gateway có thể rewrite Host/port/path.
- Nếu AS map `resource` URI thành `aud="orders:tenant-a"`, dùng exact mapping từ registry, không ép `resource==aud`.

**Một canonical resource registry là thành phần bảo mật**, không phải chỉ helper xử lý chuỗi.

## 11. Scope riêng và audience theo tenant

Một token của A có thể mang cùng scope `orders:read` như token của B:

```text
Token A: aud=.../tenant-a/orders, tenant_id=tenant-a, scope=orders:read
Token B: aud=.../tenant-b/orders, tenant_id=tenant-b, scope=orders:read
```

Scope `orders:read` chỉ mô tả **loại thao tác trên Orders API**. Không nhất thiết cần tạo scope `tenant-a:orders:read` cho mọi tenant, bởi như vậy có thể gây **scope explosion** và phức tạp khi lifecycle tenant thay đổi.

### Phân tầng quyền

1. **AS/client grant:** Ai được xin `orders:read` cho tenant A?
2. **Audience:** Token này dành cho resource Orders của A hay B?
3. **Token tenant context:** AS xác nhận caller đang đại diện A hay B?
4. **HTTP authority:** Caller có `SCOPE_orders:read`?
5. **Tenant membership:** Caller được phép hoạt động trong tenant đó lúc này?
6. **Object-level ACL:** Caller có quyền đọc Order cụ thể không?

**Không đánh đồng** `scope` với tenant ID hoặc `ROLE_ADMIN`. Một admin của tenant A không trở thành admin tenant B.

## 12. Authorization Server cấp token theo tenant như thế nào?

Giả sử user `user-842` thuộc tenant A và B. Client muốn lấy token cho A:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <confidential-client-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.com%2Ftenants%2Ftenant-a%2Forders
```

**Đây là ví dụ WORKLOAD client-credentials**, không đại diện `user-842`. Đối với user delegated token, sử dụng authorization code/PKCE/token exchange theo AS profile, kèm user consent/membership policy. Không giả rằng client-credentials grant tự đại diện user!

### AS phải kiểm

- Client `client_id` đã xác thực và được phép grant/resource/tenant đó?
- User (với delegated flow) có membership/consent tới tenant đích?
- M2M workload (với client-credentials flow) được allowed ở tenant đó?
- `resource` có nằm trong allowlisted registry đúng client/grant không?
- Scopes xin có được cấp cho resource đó không?
- Tenant đang active/không suspended không?
- Token lifetime, sender constraint, audience multiplicity, AS policy version hợp lệ?
- Metadata introspection có `aud`/`tenant_id` đầy đủ theo RS contract không?
- Revocation có thể chặn token của **một tenant** mà không vô hiệu nhầm tenant khác không?

**Client gửi `resource=...tenant-b` không phải quyền dùng tenant B.** Nếu không được phép, AS phải từ chối hoặc không cấp quyền tương ứng, không tin input đó.

## 13. Delegated user token và chuyển tenant

User thuộc nhiều tổ chức có thể switch tenant trong UI:

```text
User U belongs to:
  tenant-a: orders:read
  tenant-b: orders:read, orders:write

At 10:00 UI active tenant = tenant-a
  access token T_A:
    aud = https://api.example.com/tenants/tenant-a/orders
    tenant_id = tenant-a
    scope = orders:read

At 10:05 user switches active tenant = tenant-b
  obtain T_B according to authorized grant/profile:
    aud = https://api.example.com/tenants/tenant-b/orders
    tenant_id = tenant-b
    scope = orders:read orders:write
```

**Không đổi `X-Tenant` từ A sang B rồi giữ nguyên T_A**. Trong audience-per-tenant architecture, chuyển tenant cần token/resource binding mới được AS cho phép, và mọi service kiểm tenant hiện tại từ token đã xác minh.

### BFF-specific

Nếu browser dùng session cookie và BFF giữ access tokens server-side:

- BFF lưu token **theo session + tenant + resource audience + scope context**, không chỉ user ID.
- Khi user chuyển tenant, BFF chọn/đổi token đúng B; không dùng lại T_A.
- BFF không expose raw tokens ra browser nếu không cần.
- CSRF protection và membership check tại tenant switch endpoint.
- Có session fixation/invalidation controls, token refresh/revocation isolation theo tenant.
- Tenant menu hiển thị từ entitlement service, không từ danh sách tenant IDs client tự gửi.

## 14. Client credentials: workload có quyền theo tenant nào?

Một worker làm batch job có thể phục vụ nhiều khách hàng. Ví dụ:

```text
worker client-id = invoices-scheduler
allowed tenant set = {tenant-a, tenant-c}
scope allowed = invoices:write
```

AS không nên cấp token audience tenant B nếu worker chỉ được allowed A và C. Một token:

```json
{
  "active": true,
  "client_id": "invoices-scheduler",
  "aud": ["https://api.example.com/tenants/tenant-a/invoices"],
  "tenant_id": "tenant-a",
  "scope": "invoices:write",
  "exp": 1924992000
}
```

**Có thể không có `sub` của end-user.** Resource Server cần actor model phân biệt workload và user, kiểm client registration, tenant access và account-level permissions. Không tạo `sub=tenant-a` hay `sub=client_id` theo suy đoán để thuận tiện code.

### Không dùng một token admin toàn hệ thống mặc định

Nếu batch worker thực sự cần xử lý nhiều tenants, có thể dùng token audience rộng hơn với entitlement constraints, nhưng **blast radius** tăng mạnh. Ưu tiên token theo tenant/task khi khả thi, short lifetime, workload identity binding và audit theo tenant. Không để token tenant A lọt vào queue/job của tenant B.

## 15. Một token chứa nhiều tenant audiences: đánh đổi và giới hạn

Ví dụ:

```json
{
  "active": true,
  "aud": [
    "https://api.example.com/tenants/tenant-a/orders",
    "https://api.example.com/tenants/tenant-b/orders"
  ],
  "scope": "orders:read",
  "sub": "user-842"
}
```

AS có thể cấp nhiều audiences nếu policy cho phép, nhưng:

- Token bị đánh cắp tại tenant A có thể được sử dụng ở B nếu vẫn là Bearer và B chấp nhận.
- Một resource server/caller bị compromise có thể replay token sang audience khác.
- Không được suy membership chỉ từ cả hai audiences nếu tenant membership/ACL có thể thay đổi.
- Có thể cần user consent/privileged approval riêng cho từng resource.
- Cache/revocation behavior giữa tenants có thể khác nhau.
- Mọi tenant-specific resource phải kiểm audience tương ứng với route; **không chỉ kiểm có một audience bất kỳ trong danh sách**.
- Token exchange hoặc nhiều single-audience tokens thường dễ audit và hạn chế blast radius hơn.

**RFC 8707 khuyến khích single `resource` khi phù hợp; multi-audience bearer token cần trust cao giữa resource recipients.** Không “tiết kiệm số tokens” bằng cách bỏ tenant isolation yêu cầu.

## 16. Introspection RFC 7662 trong multi-tenant: `active` không có nghĩa mọi tenant

RFC 7662 định nghĩa introspection response có boolean `active`. AS có thể **trả khác nhau với các Resource Server/caller đang introspect cùng một token**, bao gồm lọc metadata hoặc trả inactive theo chính sách công bố. Khi RS phục vụ nhiều tenants, cần xem **định danh RS và tenant context đã được AS tin cậy**.

### Ví dụ tenant A

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-orders-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-token-for-tenant-a>
```

Response minh họa:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-842",
  "client_id": "orders-bff",
  "scope": "orders:read",
  "aud": ["https://api.example.com/tenants/tenant-a/orders"],
  "tenant_id": "tenant-a",
  "exp": 1924992000
}
```

**Phân loại:**

- `active:true`: AS kết luận token có hiệu lực theo bối cảnh trả lời.
- `aud`: resource recipients; trong strict model ràng buộc tenant A.
- `tenant_id`: extension claim xác nhận context tenant A theo contract.
- `scope`: quyền loại thao tác; Spring có thể map `orders:read` thành `SCOPE_orders:read`.
- `sub`: subject; identity key nên gồm issuer/trust domain và subject.
- `exp`: thời điểm hết hạn NumericDate epoch seconds trên wire.

**Nếu B introspect cùng T_A**, AS có thể trả `active:false` (không công bố token cho B), hoặc `active:true` với `aud` chỉ A. **B phải deny trong cả hai trường hợp**. Không giả định AS luôn tự filter token theo tenant; RS enforce luật của mình.

## 17. Khi RFC 7662 response không có `aud` hoặc `tenant_id`

RFC 7662 không yêu cầu `aud`/`iss`/`tenant_id` hiện diện ở mọi kết quả. Vì thế:

| Tình huống | Chính sách nếu strict tenant audience bắt buộc |
|---|---|
| `active:true`, đúng `aud`, đúng `tenant_id` | Tiếp tục scope/ACL |
| `active:true`, thiếu `aud` | Deny hoặc dùng **resource binding proof tương đương** đã đặc tả |
| `active:true`, `aud` sai tenant | Deny |
| `active:true`, thiếu `tenant_id` khi contract yêu cầu | Deny |
| `active:true`, chỉ có `tenant_id` mà audience chung | Áp mô hình shared audience + tenant checks, không coi là strict per-tenant audience |
| `active:false` | Deny; không khẳng định cụ thể expired/revoked |
| HTTP timeout/5xx/JSON malformed | **Unknown**, fail closed |
| `active:"true"` là string | Protocol/schema error, không coerce thành authenticated |

### Hai cách đúng khi AS không trả audience

1. **Nâng AS–RS contract** để introspection trả `aud`/resource restriction và cập nhật RS validator.
2. **AS-side resource-aware introspection**: AS xác thực RS identity và đảm bảo chỉ `active:true` khi token dành cho RS/tenant đó, có tài liệu kiểm chứng/equivalent binding proof.

**Không xây fallback:** “Nếu `aud` thiếu thì cho qua vì `tenant_id` có vẻ đúng”, khi hệ thống đã yêu cầu strict audience theo tenant. Đó là thay đổi bảo mật, không phải sửa lỗi parser.

## 18. AS có thể chung hoặc riêng, nhưng trust anchor phải rõ

Một RS có thể có:

```text
tenant-a -> AS shared, tenant context A
tenant-b -> AS shared, tenant context B
tenant-c -> enterprise AS-C
```

**Phân biệt:**

- Shared AS không có nghĩa mọi tenant dùng **một security policy giống nhau**.
- Một tenant có thể có nhiều identity providers nhưng cùng resource authorization domain.
- Hai AS có thể phát cùng chuỗi `sub=user-842` cho hai người khác nhau.
- Opaque token không có `iss` có thể đọc tin cậy từ bản thân token string; chỉ sau introspection mới biết nội dung từ AS.
- Không gửi opaque token của AS-A tới AS-B để “thử” nếu chưa có explicit trust/routing contract.

### AS identity theo profile

Một `TenantSecurityProfile` (dữ liệu cấu hình tin cậy) nên chứa:

```text
tenantId
canonicalResourceAudience
trustedAsId / issuer
introspectionUri (https, allowlisted)
introspectionClientIdentity (secret/cert reference)
requiredScopeNames / policyVersion
allowedGrantProfiles / client policy
maxPositiveCacheTtl / revocationSlo
```

Thành phần này được quản lý từ **control plane đã xác thực**, không nhập động từ client/request. Nếu tenant registry bị compromise, attacker có thể thay AS endpoint thành host nhận token và RS secret: bảo vệ registry là một security boundary cấp cao.

## 19. Java: validator strict audience + tenant + issuer sau introspection

Mẫu dưới đây dành cho một **trusted tenant profile** có yêu cầu cả `aud`, `tenant_id` và `iss` trong response. Nó có thể được dùng làm decorator của `OpaqueTokenIntrospector` sau khi delegate đã xác minh token với AS đáng tin.

```java
import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class StrictTenantAudienceIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector trustedDelegate;
    private final String expectedAudience;
    private final String expectedTenant;
    private final String expectedIssuer;

    public StrictTenantAudienceIntrospector(
            OpaqueTokenIntrospector trustedDelegate,
            String expectedAudience,
            String expectedTenant,
            String expectedIssuer
    ) {
        this.trustedDelegate = Objects.requireNonNull(trustedDelegate);
        this.expectedAudience = requireNonblank(expectedAudience);
        this.expectedTenant = requireNonblank(expectedTenant);
        this.expectedIssuer = requireNonblank(expectedIssuer);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        // The delegate calls a trusted AS using RS client authentication.
        // If delegate cannot verify active, it must throw; never fail open.
        OAuth2AuthenticatedPrincipal principal =
                trustedDelegate.introspect(rawToken);

        Object actualAudience = principal.getAttribute("aud");
        Object actualTenant = principal.getAttribute("tenant_id");
        Object actualIssuer = principal.getAttribute("iss");

        boolean audienceMatches =
                actualAudience instanceof String one
                    ? expectedAudience.equals(one)
                    : actualAudience instanceof Collection<?> many
                        && many.stream().anyMatch(expectedAudience::equals);

        if (!audienceMatches
                || !expectedTenant.equals(actualTenant)
                || !expectedIssuer.equals(actualIssuer)) {
            throw new BadOpaqueTokenException(
                    "Access token is not valid for this resource context");
        }
        return principal;
    }

    private static String requireNonblank(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Tenant security profile value missing");
        }
        return value;
    }
}
```

### Bảo đảm và giới hạn

- `trustedDelegate` **không** được trả `OAuth2AuthenticatedPrincipal` giả khi AS timeout hoặc `active:false`.
- Constructor nhận **expected values từ registry server-side**, không từ token/headers.
- `aud` được so **exact** với canonical identifier, không `startsWith` hay `contains`.
- `tenant_id` và `iss` phải khớp **chính xác** theo AS–RS contract.
- Mẫu trả principal gốc để Spring map authorities; không tự bổ sung `SCOPE_...`.
- Chưa kiểm `exp`/`nbf`, client allowlist, actor kind, sender proof hoặc object ACL; cần validator/framework controls bổ sung.
- Nếu AS của một tenant **không trả `iss`**, mẫu strict sẽ reject. Có thể thay issuer claim check bằng **trust provenance đã được AS endpoint/client authentication chứng thực** theo profile, nhưng phải thiết kế có kiểm toán, không tự lấy từ raw token.
- Với response có `aud` kiểu không phải String/Collection, mẫu từ chối an toàn. Production nên validate **toàn bộ schema**, cardinality và metadata freshness.
- Đoạn Java có thể dùng trên Spring Security có `OpaqueTokenIntrospector` và `BadOpaqueTokenException` tương ứng; cần test với version dự án.

**Vị trí decorator:** Sau khi remote introspection chứng minh token active và có nguồn đáng tin, **trước khi** Spring tạo authenticated principal dùng ở protected handler. Một cache nếu được thêm phải **cache kết quả đã qua strict validator trong đúng tenant namespace**.

## 20. Spring Boot: mỗi tenant có hồ sơ cấu hình đáng tin

Ví dụ YAML minh họa (ứng dụng tự định nghĩa `app.security.tenants`):

```yaml
app:
  security:
    tenants:
      tenant-a:
        issuer: https://auth.example.com
        introspection-uri: https://auth.example.com/oauth2/introspect
        introspection-client-id: orders-rs-a
        introspection-client-secret: ${TENANT_A_RS_SECRET}
        audience: https://api.example.com/tenants/tenant-a/orders
        policy-version: v3
      tenant-b:
        issuer: https://auth.example.com
        introspection-uri: https://auth.example.com/oauth2/introspect
        introspection-client-id: orders-rs-b
        introspection-client-secret: ${TENANT_B_RS_SECRET}
        audience: https://api.example.com/tenants/tenant-b/orders
        policy-version: v3
```

**Đây không phải built-in Spring Boot properties schema**: phải triển khai `@ConfigurationProperties`/binding với type validation và secrets từ secret manager. Không lưu literal secret trong Git.

### Credential per tenant có bắt buộc không?

Không phải mọi AS yêu cầu một RS introspection client riêng cho mỗi tenant; có thể một credential đáng tin chung cho Orders API và AS trả tenant-specific audience. Tuy nhiên **credential tách tenant** có thể giới hạn vùng ảnh hưởng khi bị lộ và cho phép AS response filtering. Quyết định dựa vào AS capabilities, tenant isolation contract và threat model.

### Các trường phải validate lúc onboarding tenant

- `tenantId` canonical, unique, non-reusable.
- `audience` là exact identifier đã đăng ký.
- `introspection-uri` HTTPS, thuộc allowlisted AS trust endpoints; không cho redirect tùy ý.
- `issuer`/trust domain được pin và quản lý.
- `introspection-client-id`/secret/cert có permission đúng resource.
- Scope registry và client grant policy phù hợp.
- Token `exp` và cache TTL/revoke SLO.
- Không có fallback profile yếu hơn hoặc default tenant vô tình được bật.

## 21. Spring Security: cấu hình một tenant cố định

Với mỗi tenant được triển khai trong **một service/deployment riêng**, có thể dùng:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class TenantOrdersSecurity {

    @Bean
    OpaqueTokenIntrospector tenantBoundIntrospector(
            TenantSecuritySettings settings
    ) {
        OpaqueTokenIntrospector remote =
                SpringOpaqueTokenIntrospector
                    .withIntrospectionUri(settings.introspectionUri())
                    .clientId(settings.rsClientId())
                    .clientSecret(settings.rsClientSecret())
                    .build();

        return new StrictTenantAudienceIntrospector(
            remote,
            settings.audience(),
            settings.tenantId(),
            settings.issuer()
        );
    }

    @Bean
    SecurityFilterChain apiSecurity(
            HttpSecurity http,
            OpaqueTokenIntrospector tenantBoundIntrospector
    ) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(
                    org.springframework.http.HttpMethod.GET,
                    "/api/orders/**"
                ).hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(tenantBoundIntrospector)
                )
            )
            .build();
    }
}
```

**`TenantSecuritySettings` là application-specific typed configuration cần implement**. Các builder APIs của `SpringOpaqueTokenIntrospector` thay đổi theo major version; có thể dùng `RestClientOpaqueTokenIntrospector`/`RestOperations` phù hợp với BOM. Phải có timeout/TLS/AS credentials và test thật.

### Khi một deployment đã dành riêng cho A

`settings.tenantId()` và `settings.audience()` là giá trị **server-side fixed**, không cho client đổi. Nếu một route trong deployment vô tình chứa tenant B, phải có route matcher/tenant filter deny hoặc domain service kiểm mismatch, **không chỉ kiểm audience A rồi xử lý Order B**.

## 22. Một RS xử lý nhiều tenants: tenant resolver chỉ chọn chính sách

Spring Security hỗ trợ multi-tenancy với `AuthenticationManagerResolver<HttpServletRequest>`. Ý tưởng:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant P as Tenant path / registry
    participant F as Bearer security filter
    participant M as Registered tenant AuthenticationManager
    participant AS as Trusted AS
    participant H as Orders handler
    C->>P: GET /tenants/tenant-b/orders/42
    P->>P: Canonical tenant-b -> profile B
    P->>F: Request + expected profile B
    F->>M: Resolve manager B (NOT authenticated yet)
    M->>AS: Introspect Bearer T using profile B
    AS-->>M: active=true + aud + tenant_id + iss
    M->>M: Verify aud for B AND tenant_id=B AND issuer
    alt Verified and scoped
        M->>H: Authenticated caller context B
        H->>H: Check Order 42 tenant/owner ACL
        H-->>C: Allowed data
    else Wrong tenant / unknown / AS failure
        M-->>C: Denied, no domain side effects
    end
```

**Tenant selector** là input của routing, có thể do caller cung cấp. **Không được đồng nhất** “route chọn manager B” với “user đã có quyền B”. Chỉ sau manager B xác thực token + audience/tenant checks mới có principal.

### Registry pattern

```java
// Application-defined registry; managers created only from trusted
// tenant configurations during onboarding / secure control-plane update.
public interface TrustedTenantManagerRegistry {
    AuthenticationManager getRegisteredManager(String canonicalTenantId);
}
```

`getRegisteredManager` phải trả manager **đã cấu hình** hoặc null nếu không có tenant; không tự nối `tenantId` vào URL AS và tạo HTTP client. Ưu tiên immutable snapshot/copy-on-write registry để không lẫn trạng thái khi cập nhật tenant.

## 23. Ví dụ resolver có whitelist và route chính xác

Một ví dụ Servlet request path fixed pattern:

```java
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import jakarta.servlet.http.HttpServletRequest;

import org.springframework.security.authentication.AuthenticationManagerResolver;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.AuthenticationManager;

public final class PathTenantAuthenticationManagerResolver
        implements AuthenticationManagerResolver<HttpServletRequest> {

    private static final Pattern ROUTE =
        Pattern.compile("^/tenants/([a-z0-9-]+)/orders(?:/.*)?$");

    private final TrustedTenantManagerRegistry registry;

    public PathTenantAuthenticationManagerResolver(
        TrustedTenantManagerRegistry registry
    ) {
        this.registry = registry;
    }

    @Override
    public AuthenticationManager resolve(HttpServletRequest request) {
        String contextPath = request.getContextPath();
        String uri = request.getRequestURI();

        if (!uri.startsWith(contextPath)) {
            return deny();
        }
        String path = uri.substring(contextPath.length());
        Matcher match = ROUTE.matcher(path);

        if (!match.matches()) {
            return deny();
        }

        String tenantId = match.group(1);
        AuthenticationManager selected =
            registry.getRegisteredManager(tenantId);

        return selected != null ? selected : deny();
    }

    private static AuthenticationManager deny() {
        return authentication -> {
            throw new BadCredentialsException(
                "Unregistered or unsupported tenant context");
        };
    }
}
```

### Không copy pattern mà bỏ kiểm tra HTTP stack

- `request.getRequestURI()` và `getContextPath()` có semantics Servlet; gateway rewriting, encoded slash, double-encoding, case và normalization **phải test**.
- Pattern minh họa chỉ hỗ trợ tenant slug `[a-z0-9-]+`; registry phải ánh xạ slug vào tenant ID bất biến và kiểm slug non-reuse.
- Route matcher Spring có thể xử lý path khác regex raw URI; **mismatch phải bị chặn**.
- Tenant ID không được dùng tạo outbound introspection URL; chỉ lookup registry allowlist.
- Không có “default tenant manager” khi path unknown.
- Đảm bảo Spring filter chain phù hợp không bỏ sót routes lạ.
- Test proxies không cho client giả `X-Forwarded-Prefix`/`X-Forwarded-Host` làm thay path semantics.
- Manager từ registry phải gồm **đúng introspector của tenant và strict audience validator**, không chỉ bearer parsing.
- Một manager khác (session/Basic) không được fallback và làm Bearer-only route cho qua ngoài policy.

## 24. Gắn resolver vào Resource Server filter chain

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.authentication.AuthenticationManagerResolver;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(1)
SecurityFilterChain tenantOrdersApi(
        HttpSecurity http,
        AuthenticationManagerResolver<HttpServletRequest> tenantResolver
) throws Exception {
    return http
        .securityMatcher("/tenants/**")
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers(HttpMethod.GET,
                "/tenants/*/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST,
                "/tenants/*/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.authenticationManagerResolver(tenantResolver)
        )
        .build();
}

@Bean
@Order(2)
SecurityFilterChain denyEverythingElse(HttpSecurity http)
        throws Exception {
    return http
        .authorizeHttpRequests(authorize ->
            authorize.anyRequest().denyAll())
        .build();
}
```

**Đây là skeleton security configuration**; còn phải tạo bean `tenantResolver` từ registry và cấu hình đủ client authentication, CORS/CSRF nếu có cookie-mode, SessionCreationPolicy, exception mapping, Actuator. `@Order` và `securityMatcher` điều phối **chain đầu tiên match**, không tự chạy cả hai chains.

### Tạo các managers trước từ cấu hình đáng tin

```java
// PSEUDOCODE wiring: entry is from secure tenant registry,
// not from untrusted request input.
for (TenantSecurityProfile profile : trustedProfiles) {
    OpaqueTokenIntrospector remote =
        createAuthenticatedHttpsIntrospector(profile);
    OpaqueTokenIntrospector strict =
        new StrictTenantAudienceIntrospector(
            remote,
            profile.audience(),
            profile.id(),
            profile.issuer()
        );
    AuthenticationManager manager =
        new ProviderManager(
            new OpaqueTokenAuthenticationProvider(strict)
        );

    registerTrustedProfile(profile.id(), manager);
}
```

`TenantSecurityProfile`, `createAuthenticatedHttpsIntrospector` và `registerTrustedProfile` là app-specific placeholders; `OpaqueTokenAuthenticationProvider`/`ProviderManager` là Spring Security APIs, cần imports/bean lifecycle đúng. Đây **không phải một configuration runnable nguyên khối**. Đối với một shared AS và cùng RS credential, vẫn cần **per-tenant audience/tenant enforcement**, có thể sử dụng cached trusted remote client với decorator riêng.

## 25. Controller phải kiểm route tenant với caller context

**Dù AuthenticationManagerResolver đã chọn profile B**, domain service vẫn cần caller context/ACL để tránh query sai tenant:

```java
@GetMapping("/tenants/{tenantId}/orders/{orderId}")
public OrderDto getOrder(
    @PathVariable String tenantId,
    @PathVariable String orderId,
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    String verifiedTenant =
        (String) principal.getAttribute("tenant_id");

    if (!tenantId.equals(verifiedTenant)) {
        throw new AccessDeniedException("Wrong tenant");
    }

    return orderService.findVisibleOrder(
        verifiedTenant,
        principal.getName(),
        orderId
    );
}
```

### Giới hạn snippet

- Controller sử dụng `principal.getName()` chỉ để đơn giản hóa. **Identity key an toàn** có thể cần issuer + subject + actor kind; client credentials token có thể không có user `sub`.
- `findVisibleOrder` phải áp tenant + owner/ACL predicate ở repository/database, không chỉ kiểm `tenantId.equals(...)` rồi query bằng ID.
- `tenantId` path là **target resource**, không phải credential.
- Khi tenant có alias slug, compare canonical tenant ID từ registry, không so chuỗi URL với UUID/slug khác format.
- `@AuthenticationPrincipal` có thể null trên public/anonymous route; protected route phải đúng chain.
- Cần response DTO giới hạn, không trả nguyên principal/introspection map.

**Đừng chỉ kiểm một chỗ rồi bỏ hoàn toàn domain isolation**: tenant in token/resource binding khác quyền với từng Order.

## 26. Shared audience profile: code và policy khác strict audience

Nếu ứng dụng sử dụng `aud=orders-api` cho mọi tenant, validator chỉ check API audience và yêu cầu `tenant_id` đáng tin tương ứng với route đã canonicalize:

```text
expectedAud = orders-api            (fixed in Orders RS)
expectedTenant = tenant-b           (from trusted tenant registry)
introspectionAud = orders-api
introspectionTenant = tenant-a

Audience match? yes
Tenant match?   no
Decision:       DENY
```

**Không dùng strict audience per-tenant validator của mục 19 nếu AS chỉ trả shared audience**, rồi “sửa” bằng cách bỏ tenant check. Hai mô hình khác **hợp đồng phát token**, cần configuration, threat model và integration tests riêng.

### Shared audience nên kiểm nhiều hơn

- User/client đang active trong tenant và được phép tại request hiện tại.
- Scopes gắn với đúng tenant resource grants, không quá rộng.
- Tenant membership/role revision có TTL ngắn/invalidation.
- Domain row-level security hoặc query predicates.
- Default tenant không được tự gán khi token thiếu tenant context.
- Token multi-tenant có allowed-tenant-set chỉ khi AS contract cho phép, không dựa vào client input.
- Có kiểm thử cross-tenant token reuse dù scope đúng.

## 27. Multi-tenant issuer/subject identity collision

`sub=user-123` ở AS-A và AS-B **có thể đại diện hai principal khác nhau**:

```text
(issuer=AS-A, sub=user-123, tenant=tenant-a) !=
(issuer=AS-B, sub=user-123, tenant=tenant-b)
```

Không dùng `sub` duy nhất làm khóa user xuyên nhiều AS nếu không có federation mapping đáng tin.

### Model gợi ý

```java
public record CallerContext(
    String trustDomain,
    String issuer,
    String actorKind,
    String subjectOrClientId,
    String tenantId,
    String audience
) {}
```

`CallerContext` do app định nghĩa, chỉ được tạo sau token validation; không lấy `issuer` từ header. Tùy domain, identity key có thể `(issuer, sub)`, còn tenant membership là permission relation riêng. **Không mặc định mọi user cần identity key có tenant**: một user có thể thuộc nhiều tenants; cần tách global identity và tenant membership để tránh duplicate identities.

### Account linking

Nếu user sử dụng hai enterprise IdPs, mọi liên kết account giữa AS-A và AS-B phải qua quy trình federation/link có xác minh, **không** bằng email equality hoặc `sub` trùng ngẫu nhiên.

## 28. Tenant membership và object-level authorization

Giả sử:

```text
Verified T:
  aud=https://api.example.com/tenants/tenant-a/orders
  tenant_id=tenant-a
  scope=orders:read
  sub=user-842

Target Order #42:
  tenant_id=tenant-a
  owner_sub=user-901
  visibility=private

Decision:
  DENY without explicit sharing/delegation
```

**Audience và tenant claim đều đúng** vẫn không cho phép đọc Order #42 của người khác nếu ACL nói private.

### SQL minh họa

```sql
SELECT id, status, created_at
FROM orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id
  AND (
     owner_subject = :verified_subject
     OR EXISTS (
        SELECT 1 FROM order_acl a
        WHERE a.order_id = orders.id
          AND a.grantee_subject = :verified_subject
          AND a.tenant_id = :verified_tenant_id
          AND a.permission = 'READ'
     )
  );
```

Đây là **query minh họa**; production cần identity key có issuer nếu database federated, statement parameter binding, index, policy on deletion/suspension, row-level security nếu dùng và transaction semantics. **Không thay `:verified_tenant_id` bằng giá trị `?tenant_id` do client tự gửi**.

### Theo chiều ngược lại

Một admin tenant A có `ROLE_TENANT_ADMIN` **không** là admin tenant B. Scope `orders:read` **không** cho phép bỏ tenant predicate để liệt kê mọi order của tất cả customers.

## 29. API gateway, subdomains và trust boundary

Với endpoint `tenant-a.api.example.com`:

```text
Internet client
   -> TLS / edge gateway
   -> validated Host + route tenant-a
   -> backend header/metadata with trusted gateway identity
   -> token introspection / tenant-specific audience validation
   -> domain tenant ACL
```

Các nguồn sai:

- Host header tự khai có thể không khớp TLS SNI/destination routing.
- `X-Forwarded-Host`/`Forwarded` có thể do client giả nếu gateway không strip.
- Reverse proxy rewrite path `/t/tenant-a` thành `/tenant-b` do config.
- Vanity domain tenant A bị tái gán sai cho tenant B.
- Wildcard subdomain regex cho phép slug có dấu chấm/percent encoding bất ngờ.
- Backend bỏ AS check vì “gateway đã xác thực” trong khi gateway chỉ route.

### Chọn một nguồn tenant canonical

Gateway có thể ánh xạ Host/path thành **tenant ID registry** rồi chuyển một asserted attribute đã được xác minh trên kênh nội bộ tin cậy; backend phải xác thực gateway identity/mTLS, strip headers ngoài biên và kiểm assertion có audience/lifetime. Hoặc backend tự resolve theo route được nhận với allowlist. **Không tin trộn tùy ý nhiều nguồn** rồi chọn cái nào giúp request thành công.

## 30. Introspection cache phải gắn đúng tenant, AS và resource audience

Một shared introspection cache sẽ nguy hiểm nếu chỉ có:

```text
cache[SHA256(token)] = { active: true, scope: orders:read }
```

Token T đã được kiểm ở tenant A có thể bị truy cập tại B bằng một code path lấy cache entry mà **không đối chiếu audience/tenant**.

### Cache key theo context

```text
CacheKey = (
  trustedAsId,
  rsIntrospectionClientId,
  canonicalResourceAudience,
  canonicalTenantId,
  securityPolicyRevision,
  HMAC_SHA256(cacheSecret, rawAccessToken)
)
```

Không phải triển khai nào cũng cần mọi thành phần, nhưng **bất kỳ yếu tố nào làm thay đổi kết quả xác thực hoặc quyền** đều phải được ràng buộc trước khi reuse metadata. Trong nhiều trường hợp, chỉ **một entry per token + immutable validated metadata** với kiểm lại audience/tenant mỗi request cũng có thể an toàn, nhưng phải chứng minh không reuse vượt trust boundary.

### Quy trình an toàn

1. Resolve tenant/profile từ **trusted registry**; đừng để client tự chọn AS URL.
2. Tính HMAC fingerprint token bằng secret cache riêng.
3. Tra cache trong **AS/RS/resource/tenant/policy namespace**.
4. Cache hit phải chưa `exp`, chưa cache deadline, policy version khớp.
5. Chỉ dùng metadata đã qua strict audience/tenant/issuer validator.
6. Kiểm sender proof trên request hiện tại nếu token bound.
7. Kiểm tenant membership/ACL với freshness policy độc lập.
8. Cache miss gọi đúng AS bằng đúng RS credential, có timeout và fail closed.
9. AS `active:false` → deny; error/timeout không tự tạo positive/negative kết luận OAuth.
10. Không log raw token hoặc fingerprint toàn phần.

### Tránh cache session identity

Cache `OAuth2AuthenticatedPrincipal` metadata đã xác minh **không tương đương** được cache `SecurityContext` của request A cho request B. Không để một singleton `lastAuthentication` hay thread-local rò giữa tenants.

## 31. TTL introspection và giới hạn phát hiện revocation

RFC 7662 cho phép cache introspection response với trade-off latency/freshness, nhưng **nếu response có `exp` thì không được cache quá thời điểm `exp`**.

Giả sử:

```text
10:00:00 RS caches T_A, aud tenant-a, active:true, TTL 45s
10:00:05 AS revokes T_A after tenant A disables user
10:00:15 RS cache hit may still accept T_A for tenant A
10:00:45 cache expires
10:00:46 RS re-introspects, AS active:false -> deny
```

Nếu yêu cầu **user disable được enforce trong 10 giây**, TTL 45 giây không đủ chỉ vì token expiry còn 5 phút. Cần:

- Shorter positive TTL theo risk tier.
- Event invalidation đáng tin từ AS/IAM có revision/tombstone.
- AS state replication consistency across regions.
- Denylist/revocation state nếu cần immediate suspension.
- Domain membership check không cache quá freshness SLO.
- Test timestamp race: kết quả `active:true` đến **sau** event revoke không được reinsert stale entry.
- Không dùng stale-while-error kéo dài cache trong outage.
- Đo revoke→all-RS-deny elapsed time, không chỉ có event delivery.

### Không gom TTL của mọi tenant

Tenant enterprise có compliance requirement khác tenant thử nghiệm; cần **policy version và TTL ceiling** đúng với profile. Tuy nhiên không được cho tenant tự đặt TTL qua request parameter để kéo dài authorization.

## 32. Tenant suspension và offboarding là bài toán rộng hơn token revoke

Một SaaS có thể **suspend tenant-a** vì chưa thanh toán, fraud hoặc offboarding. Có nhiều trạng thái khác nhau:

```text
Tenant ACTIVE:
  registered and allowed to access resources

Tenant SUSPENDED:
  block new grants and resource access according to contract

Tenant OFFBOARDED:
  revoke grants/RTs/ATs, remove client registrations and data access
  invalidate caches, disable routing/domain aliases
```

### Chính sách offboarding

1. Mark tenant suspended ở **trusted tenant registry** với epoch/revision mới.
2. AS ngừng cấp token mới cho tenant đó.
3. Thu hồi active access tokens/refresh grants theo AS capabilities.
4. Resource Server chặn tenant ở **registry/domain policy**, không chờ mọi token `exp`.
5. Invalidate introspection cache và membership/role cache của tenant.
6. Vô hiệu BFF sessions/service credentials, revoke certificates/secrets nếu cần.
7. Ngăn lookup từ aliases/vanity domains cũ trỏ sang tenant khác.
8. Xử lý asynchronous jobs/queues của tenant đó theo contract.
9. Giữ audit và compliance/data-retention policy, không log tokens.
10. Test rằng token tenant A không được “sống lại” khi A được tái kích hoạt hoặc slug tái sử dụng.

**Resource audience A là một identifier**, không bảo đảm account A còn active. Tenant state là authorization predicate độc lập; không chỉ dựa trên `aud` match.

## 33. Client credentials workload và tenant task queues

Một worker có thể nhận message:

```json
{
  "job_id": "job-814",
  "tenant_id": "tenant-b",
  "action": "invoice.create"
}
```

**Không coi `tenant_id` trong message là authorization**. Worker cần workload identity có quyền B, và khi gọi Billing B phải có token audience B + `invoices:write` và account policy.

### Anti-pattern

```text
Worker has one global token with:
  aud=all-tenants, scope=invoices:write

For every job:
  use message.tenant_id directly in SQL WHERE
```

Nếu job queue bị injection hoặc một service có quyền gửi message của tenant A tạo job B, worker sẽ thao tác sai tenant.

### Thiết kế tốt hơn

- Queue subscription/producer identity và message signature/authentication được xác minh.
- Tenant được phép của worker đến từ trusted service policy/AS registration.
- Token audience/tenant theo từng task, lifetime ngắn và cache key theo tenant.
- Bảo vệ idempotency key và transaction scope per tenant.
- Không đặt raw token trong message body.
- Có audit `who/what delegated task/tenant`.
- Background job sống lâu hơn HTTP token phải dùng **workload authorization lifecycle riêng**, không tái sử dụng principal request cũ vô hạn.

## 34. Token exchange RFC 8693 để chuyển tài nguyên hoặc tenant

Một API Orders A cần gọi Billing A, hoặc một administrator hợp pháp chuyển công việc từ tenant A sang B. Không nên tự forward T_A tới Billing B.

**RFC 8693 Token Exchange** có thể giúp client/service xin **token mới** từ AS cho resource/audience khác theo delegation policy.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-service-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&subject_token=<current-token>&subject_token_type=urn:ietf:params:oauth:token-type:access_token&resource=https%3A%2F%2Fapi.example.com%2Ftenants%2Ftenant-a%2Finvoices&scope=invoices%3Aread
```

**Đây là request minh họa**, AS phải hỗ trợ grant/resource indicator và chính sách delegation rõ; không có quyền tự động đổi `orders:read` thành `invoices:read` chỉ vì subject token hợp lệ.

### AS phải quyết định

- Subject token có active và thuộc AS/trust domain được phép không?
- Client có quyền token exchange không?
- Requested target audience/tenant có nằm trong allowed delegation set không?
- User consent/actor context có được duy trì?
- Có yêu cầu tenant admin approval hoặc step-up không?
- Scope mới có phải privilege amplification ngoài policy không?
- Token mới `exp`, actor `act`/delegation claims, `tenant_id` có đúng contract không?
- Revoke subject token có kéo token trao đổi vào tình trạng không hợp lệ không?
- Audit delegated actor và tenant mà không lộ bearer.

**Đặc biệt:** Token exchange **không phải phép chuyển tenant tùy ý**. Nếu user chỉ thuộc tenant A, AS không được cấp token audience tenant B chỉ vì caller đưa `resource=...tenant-b`.

## 35. Service-to-service: audience của downstream khác audience ingress

Ví dụ:

```mermaid
sequenceDiagram
    autonumber
    participant BFF as BFF / Client
    participant O as Orders tenant A
    participant AS as Authorization Server
    participant P as Payments tenant A
    BFF->>O: Bearer T_orders_A, aud Orders/A
    O->>O: Introspect + verify tenant-A + orders:read
    O->>AS: Get delegated/service token for Payments/A
    AS-->>O: T_payments_A, aud Payments/A, scoped
    O->>P: Bearer T_payments_A
    P->>AS: Introspect using Payments resource identity
    AS-->>P: active:true, aud Payments/A
    P->>P: Scope + account tenant ACL + risk controls
    P-->>O: Scoped response
```

**Không forward Authorization header nguyên từ Orders A sang Payments B.**

### Hai mô hình hợp lệ

- **Service identity:** Orders service có quyền riêng để gọi Payments cho tenant A, nhận client-credentials token audience Payments A.
- **Delegated identity:** AS cấp token thay mặt subject/user theo token-exchange/OBO policy, có actor/tenant provenance.

**Không gán `X-User-Id`/`X-Tenant` tự khai** vào downstream request để thay authorization. Internal network không tự tin cậy.

## 36. BFF và session khi user thuộc nhiều tenants

Với user U thuộc A và B, BFF có thể cần giữ một collection token:

```text
session S:
  tenant-a:
    Orders audience -> T_orders_A
    Billing audience -> T_billing_A
  tenant-b:
    Orders audience -> T_orders_B
```

### Key tối thiểu theo context

```text
(session_id, canonical_tenant_id, resource_audience, scope_set/profile)
```

- Không lưu token chỉ theo `user_id` rồi dùng lại khi UI switch tenant.
- Kiểm tenant membership ở server khi user chọn tenant; anti-CSRF cho cookie-based switch.
- Refresh token/grant cũng phải có tenant/resource access policy; refresh không được tạo token cho tenant mới ngoài grant.
- Không cho browser quyết định audience từ input tùy ý mà không có allowlist.
- Khi user bị remove khỏi tenant A, clear BFF tokens/cache/sessions liên quan A theo freshness policy.
- Do not log raw access/refresh tokens; dùng secret storage, cookie attributes và session lifecycle phù hợp.

**BFF có thể giảm rủi ro lưu token trong browser, nhưng không thay kiểm tra audience/tenant ở downstream Resource Server**.

## 37. Multi-tenant authorization và JWT vs opaque

| Thuộc tính | Opaque token + RFC 7662 | JWT access token validated locally |
|---|---|---|
| Nguồn token metadata | Trusted AS introspection response | Validated JWT signature/claims |
| Audience theo tenant | `aud`/AS resource-aware introspection | `aud` claim theo token profile |
| Tenant binding | AS extension metadata/profile | Signed tenant claim/profile |
| Verify issuer | AS trust endpoint/client + `iss` nếu contract | Signature issuer trust/JWKs/`iss` |
| Revocation gần real-time | Có thể hỏi AS mỗi request, cache giới hạn | Thường cần additional state/invalidation |
| AS outage | Cache valid theo TTL hoặc fail closed | Có thể validate offline theo keys còn tin cậy |
| Token structure | Không tự decode claims | JWT self-contained nhưng phải verify signature |
| Kết quả tại RS | Principal/authorities theo AS + policy | Principal/authorities theo decoder + policy |

**Chọn opaque token không tự động giải quyết multi-tenant audience**: nếu AS trả `active:true` cho mọi tenant và RS không enforce binding, lỗi vẫn tồn tại. Chọn JWT cũng không tự giải quyết: token signed nhưng có `aud` quá rộng vẫn có thể bị replay chéo tenant nếu RS kiểm sai.

### Spring Security multi-tenancy

Spring Security có hướng dẫn `AuthenticationManagerResolver` cho nhiều strategies. Với opaque token, cần routing tới **trusted introspectors/managers**, khác với `JwtIssuerAuthenticationManagerResolver` dùng JWT issuer claims sau validation/allowlist. **Không áp `JwtIssuerAuthenticationManagerResolver` trực tiếp lên opaque token string**.

## 38. Sender-constrained tokens: giảm replay nhưng không sửa quyền tenant sai

mTLS certificate-bound access token (RFC 8705) và DPoP (RFC 9449) có thể ràng buộc token với certificate hoặc public key.

### Khi kiểm một request tenant B

1. Verify token với AS B/appropriate profile.
2. Verify tenant-specific audience/tenant binding.
3. Verify scope và domain ACL.
4. Nếu token bound, kiểm sender certificate/DPoP proof **của request hiện tại**.
5. Kiểm expiry, nonce/replay protections nếu profile yêu cầu.

Sender proof không tự trả lời caller có quyền tenant B. Một công ty dùng cùng mTLS client cert cho hai tenants vẫn phải có tenant-specific grants/audience. Ngược lại token audience A mà thiếu proof phải bị deny dù resource match.

**Không đặt proof verification thành positive cache per token mà bỏ qua request-specific DPoP `htu`, `htm`, `jti`/nonce**.

## 39. Role, group, scope và ABAC thay đổi theo tenant

User U có thể:

```text
tenant-a:
  role=viewer
  scopes=orders:read

tenant-b:
  role=operator
  scopes=orders:read orders:write
```

Không thể lưu toàn cục:

```text
roles[user-842] = [operator]
```

rồi áp cho cả A và B. Role/entitlement data cần tenant dimension, source và revision.

### Quy tắc

- `SCOPE_orders:read` cho biết token được cấp loại thao tác, không chủ thể thuộc tenant nào.
- `ROLE_TENANT_ADMIN` có thể hữu ích, nhưng phải được **bound to tenant context**.
- Không đưa role tên `admin` từ profile A vào principal dùng với B nếu chưa kiểm tenant.
- Domain ACL/ABAC đánh giá object owner, tenant, trạng thái, delegation và purpose.
- Đổi role ngay trong lúc token cached cần policy reauthorization/invalidation.
- Không cho `X-Role` header được tin dù gateway đã route đúng tenant nếu chưa xác thực provenance.

### Kiểm soát dữ liệu trong DB

Dùng tenant predicate trên queries, row-level security nếu phù hợp, và schema/db-per-tenant isolation cho rủi ro cao. **DB schema per tenant không thay audience checks**, vì application có thể route nhầm datasource nếu tenant input bị spoof.

## 40. Dịch chuyển tenant ID / custom domain và chu kỳ sống audience

Tenant có thể đổi tên:

```text
Old URL: https://api.example.com/tenants/acme-old/orders
New URL: https://api.example.com/tenants/acme-new/orders
Internal immutable tenant ID: tnt_8x12
```

Nếu audience được thiết kế bằng mutable slug, đổi tên tạo migration risk:

- AS vẫn có thể cấp token cho URL cũ.
- RS có thể chấp nhận cả old/new audience quá lâu, tăng blast radius.
- Old slug bị một tenant khác đăng ký lại, gây identity confusion.
- Cache có entry theo audience old nhưng registry trỏ new.
- BFF đã giữ token old và tự retry qua new URL.
- Gateway/custom-domain SNI/Host mapping có thể trỏ sai.

### Thiết kế giảm rủi ro

- Registry sử dụng **immutable canonical tenant ID** hoặc resource URIs có ID ổn định.
- Domain/slug chỉ là alias được verify và có lifecycle riêng.
- Audience alias migration có explicit window, allowlist, không wildcard.
- Không reuse/reassign old identifiers khi còn token/TTL/grants sống.
- Khi tenant offboard, vô hiệu registry/resource audiences/AS client grants, clear caches.
- Test aliases, rollback, tenant transfer và các request replay sau change.
- Ghi audit mapping change mà không chứa token.

## 41. Observability: phân loại lỗi audience, tenant và dependency

Một dashboard chỉ có “401 count” không đủ phân biệt token sai tenant, token expired, bị revoke hay AS down. Cần đo riêng:

| Metric/event đề xuất | Điều cần trả lời |
|---|---|
| `oauth.tenant_audience_mismatch_total` | Bao nhiêu token bị dùng tại tài nguyên của tenant khác? |
| `oauth.tenant_binding_mismatch_total` | `tenant_id` đã xác minh không khớp route? |
| `oauth.unknown_tenant_route_total` | Có path/host dùng tenant không đăng ký? |
| `oauth.issuer_trust_mismatch_total` | Token/provenance không thuộc AS profile? |
| `oauth.introspection_inactive_total` | AS xác minh token không active? |
| `oauth.introspection_dependency_failure_total` | AS HTTP/network/protocol không cho kết luận? |
| `oauth.scope_insufficient_total` | Token active nhưng thiếu `SCOPE_`? |
| `oauth.tenant_acl_denied_total` | Scope/audience đúng nhưng domain permission deny? |
| `oauth.cache_cross_context_blocked_total` | Cache entry không cùng tenant/audience/policy? |
| `oauth.revocation_enforcement_lag_seconds` | Sau revoke/suspend bao lâu tất cả RS từ chối? |
| `oauth.tenant_registry_version_mismatch_total` | RS đang dùng config stale so control plane? |
| `oauth.multi_audience_token_total` | Token cấp nhiều tenant audiences ngoài dự kiến? |
| `oauth.tenant_switch_token_mismatch_total` | BFF dùng token của active tenant cũ? |
| `oauth.tenant_security_profile_reload_total` | Registry/AS config refresh có an toàn không? |

**Metric names chỉ minh họa**, không phải built-in Spring. Tags nên là **bounded logical profile IDs/route template/error class**, không raw tokens, toàn bộ `sub`, email, custom domains tự do hoặc unbounded tenant IDs nếu cardinality/privacy không cho phép.

### Audit event minh họa

```json
{
  "event": "oauth.resource_access.denied",
  "resource_server": "orders-api",
  "tenant_ref": "tenant-b",
  "reason": "audience_mismatch",
  "as_profile": "trusted-shared-as",
  "policy_revision": "v5",
  "request_id": "req-2ba1",
  "raw_token_logged": false
}
```

- `tenant_ref` cũng có thể là business-sensitive data; áp ACL, retention và pseudonymization khi cần.
- Không ghi `Authorization: Bearer ...`, AS Basic credentials, token introspection form body, nguyên principal map.
- Không trả cụ thể allowed tenant audiences trong public error response nếu dễ lộ thông tin.
- Alert các đột biến mismatch, replay và tenant-suspension lag, nhưng tránh log payload token để “chứng minh”.

## 42. Runbook khi tenant B chấp nhận hoặc từ chối token sai

### Trường hợp 1 — Token tenant A lại đọc được dữ liệu B

Đây là **security incident tiềm tàng**, không chỉ bug giao diện. Cần:

1. Xác nhận request route/Host từ logs đã redaction và mapping canonical tenant IDs.
2. Xác định AS profile/registry revision được chọn thực tế.
3. Kiểm introspection response ở môi trường kiểm soát bằng synthetic token, không copy production secret.
4. Audit `aud` expected vs actual, trusted `tenant_id`, issuer và scope.
5. Kiểm `AuthenticationManagerResolver`/`SecurityFilterChain` route selection.
6. Kiểm cache key có tenant/audience/RS context; tìm reuse cross-tenant.
7. Kiểm domain query/row-level security có tenant predicate bắt buộc.
8. Cô lập ảnh hưởng, revoke implicated grants/tokens, invalidate caches theo incident process.
9. Kiểm thông tin đã rò và audit các tenant bị ảnh hưởng.
10. Thêm regression tests cho route A→B và các aliases/multi-audience.

### Trường hợp 2 — Token tenant B bị 401 sau đổi custom domain

Có thể là:

- AS vẫn phát old audience, RS mong new audience.
- Gateway path rewrite chọn tenant A profile.
- Registry mapping alias mới sai.
- AS không hỗ trợ resource URI mới.
- RS credentials bị rotate mà bean vẫn dùng secret cũ.
- Token expired/revoked, hoặc AS đang timeout.

**Không “sửa” bằng bỏ kiểm `aud`**. Dùng migration mapping có allowlist/time limit và phát lại token đúng target resource. Không tự nhận `active:false` là token expired nếu AS đang dùng context khác.

### Trường hợp 3 — AS outage

- Nếu cache verified **còn TTL** và policy cho phép, có thể reuse đúng tenant context.
- Nếu miss/expired, fail closed; không thử AS bất kỳ khác.
- Theo dõi AS readiness/network, introspection client secret và timeout budgets.
- Giảm retry storm qua bulkhead/circuit breaker.
- Không tạo `temporaryAdminPrincipal`, không `permitAll()`.
- Khi phục hồi, đo lại revoke/suspend enforcement của từng tenant.

## 43. Hai case study chuyên sâu

### Case study A — Cross-tenant IDOR dù token active và scope đúng

**Bối cảnh giả định:** User U thuộc tenant A. Token opaque của U được AS xác minh:

```json
{
  "active": true,
  "aud": ["https://api.example.com/tenants/tenant-a/orders"],
  "tenant_id": "tenant-a",
  "scope": "orders:read",
  "sub": "user-842"
}
```

BFF gọi:

```http
GET /tenants/tenant-b/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <tenant-a-opaque-token>
```

**Phiên bản dễ lỗi:**

```java
// SAI: chỉ kiểm scope từ authentication đã map và trả Order theo ID.
@GetMapping("/tenants/{tenant}/orders/{orderId}")
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto read(
    @PathVariable String tenant,
    @PathVariable String orderId
) {
    return ordersRepository.findById(orderId).orElseThrow();
}
```

Nếu authentication chưa kiểm audience/tenant, user A có thể gọi `tenant-b`. `orders:read` không ngăn được.

**Thiết kế cần đạt:**

- Request B chọn **profile B** từ trusted registry.
- AS introspection/validator yêu cầu `aud` của B + `tenant_id=B`.
- T_A sai audience/tenant → deny **trước controller**.
- Nếu T_B hợp lệ, controller/service vẫn kiểm user B membership và Order 42 ACL.
- Repository chỉ truy vấn với tenant-bound predicate.
- Error/log không rò token, record B hoặc valid tenant names không cần thiết.
- Test cả biến thể `aud=orders-api` chung: tenant claim/ACL phải chặn.

**Bài học:** Scope correct không đồng nghĩa tenant access; **audience-per-tenant đưa thêm một chốt xác minh trước domain access**, nhưng không thể bỏ ACL.

### Case study B — User hợp pháp thuộc hai tenants nhưng BFF giữ nhầm token

**Bối cảnh giả định:** Consultant U được đọc Orders ở A và ghi Orders ở B.

```text
Session S active tenant A:
  T_A: aud Orders/A, scope orders:read

Switch UI to B:
  BFF incorrectly reuses T_A
  Request: POST /tenants/B/orders
```

Nếu RS validate strict, kết quả **deny** — đúng bảo mật nhưng lỗi UX. Developer có thể bị cám dỗ “nếu user có membership B thì cho T_A vào B”. **Đó là bỏ resource restriction của T_A**.

**Sửa đúng:**

1. BFF lấy T_B từ AS theo grant/profile hợp lệ, không tự sửa token metadata.
2. AS xác minh U membership và allowed write scope ở B.
3. T_B có audience Orders/B, `tenant_id=B`, `orders:write`.
4. BFF lưu token theo session + tenant + resource + scope.
5. On switch, invalidate/ignore token A cho B, không để concurrent requests dùng stale active-tenant.
6. RS yêu cầu audience/tenant/scope B trước domain handler.
7. Domain service kiểm user được tạo order trong B và actor audit.
8. Test tab A/B mở đồng thời để tránh race `activeTenant` global mutable.
9. Khi B membership bị revoke, BFF clear token B và RS enforce freshness.
10. Tránh đưa token user của tenant A vào logs, analytics hoặc network call của tenant B.

**Bài học:** Multi-membership **không phải** multi-audience grant tự động. Token vẫn ràng buộc một resource context đã được AS cấp.

## 44. Ma trận 96 test cases cho Audience theo tenant

Các test gồm unit, Spring MVC, AS HTTP contract, cache/consistency và security integration. Trạng thái HTTP cụ thể tùy app policy; với ca âm phải kiểm **không có principal đã xác thực sai, không side effect và không leak data**.

| # | Tình huống | Kỳ vọng |
|---:|---|---|
| 1 | T_A aud Orders/A gọi Orders/A | Qua audience; còn scope/ACL |
| 2 | T_A aud Orders/A gọi Orders/B | Deny wrong audience |
| 3 | T_B aud Orders/B gọi Orders/A | Deny |
| 4 | T_A active=true, scope orders:read, route B | Deny dù scope đúng |
| 5 | T_B aud B, scope orders:read, GET Orders/B | Qua scope; còn ACL |
| 6 | T_B aud B, chỉ read, POST Orders/B | Deny missing write scope |
| 7 | T_B aud B, write, POST Orders/B | Qua scope; còn domain policy |
| 8 | T_B aud B, write, GET Orders/B | Deny nếu thiếu read |
| 9 | T_A có audiences A và B, chỉ read | Chỉ read trong từng tenant với ACL |
| 10 | Token multi-audience A+B bị lộ | Kiểm blast radius/sender constraint |
| 11 | Active=true, thiếu aud trên strict profile | Deny |
| 12 | Active=true, aud sai case/trailing slash | Exact match reject trừ trusted mapping |
| 13 | aud là array chứa B | B match đúng |
| 14 | aud là String chứa B | B match đúng |
| 15 | aud là number/map | Reject wrong type |
| 16 | aud chứa chuỗi URL với tenant như substring | Không dùng contains/prefix |
| 17 | aud=Orders/API chung và strict profile A | Reject không coi là A |
| 18 | aud=Orders/API chung + trusted tenant_id=A, route A theo shared model | Qua tenant binding; còn ACL |
| 19 | aud=Orders/API chung + tenant_id=A, route B | Deny |
| 20 | tenant_id thiếu trong strict profile | Deny |
| 21 | tenant_id là number/map | Reject schema |
| 22 | tenant_id=A, aud resource B | Deny mismatch |
| 23 | tenant_id=B, aud resource A | Deny mismatch |
| 24 | active=false từ AS | Deny; không suy cụ thể revoked |
| 25 | active="true" sai JSON type | Reject |
| 26 | AS HTTP 401 do RS credential sai | Unknown dependency, không user expired |
| 27 | AS timeout khi không có cache | Fail closed |
| 28 | AS HTTP 5xx | Fail closed |
| 29 | AS malformed response | Không tạo principal |
| 30 | AS trả expired exp | Deny |
| 31 | Token có nbf ở tương lai | Deny theo profile |
| 32 | Token thiếu exp khi contract requires | Deny |
| 33 | Trusted issuer A khác expected issuer B | Deny |
| 34 | Same sub user-123 ở AS-A và AS-B | Không nhập identity |
| 35 | Opaque token có tiền tố trông giống AS-B | Không chọn AS dựa vào token string |
| 36 | Route B chọn đúng manager B từ registry | Manager B được gọi |
| 37 | Route tenant không tồn tại | Deny, không default manager |
| 38 | Tenant slug uppercase ngoài canonical set | Deny hoặc map qua trusted registry |
| 39 | Encoded slash trong path tenant | Reject ambiguity |
| 40 | Double-encoded tenant path | Reject ambiguity |
| 41 | Context path và proxy rewrite khác nhau | Matcher/resolver nhất quán |
| 42 | Host header giả tenant B | Không tạo quyền B |
| 43 | X-Forwarded-Host spoof | Không đổi trusted resource context |
| 44 | X-Tenant: B trên route A | Không đổi principal/expected audience |
| 45 | X-Audience: Orders/B | Không mở quyền B |
| 46 | X-User: admin | Không tạo identity |
| 47 | AS introspection URI tạo từ user path | Security test chặn SSRF |
| 48 | AS-A token gửi AS-B do trial-and-error resolver | Security test chặn token leakage |
| 49 | AS-B endpoint redirect host lạ | Không forward token/secret |
| 50 | TLS certificate/hostname không tin | Deny |
| 51 | Tenant registry profile B sai AS ID | Startup/contract test fail |
| 52 | Registry version update đang diễn ra | Không nửa old/nửa new policy |
| 53 | Offboard tenant A, route A vẫn có token valid | Tenant policy deny |
| 54 | Suspend tenant B, revoke không lan hết | Deny theo tenant state |
| 55 | Reuse tenant slug sau offboard | Không nhận token cũ của owner trước |
| 56 | Tenant A đổi custom domain | Registry mapping đúng, no wildcard accept |
| 57 | BFF user switch A→B dùng T_A | B bị deny, BFF phải lấy T_B |
| 58 | BFF user mở hai tabs A/B | Không dùng mutable global current token sai tenant |
| 59 | User thuộc A+B có T_B hợp lệ | B vẫn kiểm scope/ACL |
| 60 | User chỉ thuộc A xin resource B | AS deny |
| 61 | Workload chỉ allowed A xin token B | AS deny |
| 62 | Client credentials token không có sub người dùng | Không tạo fake user |
| 63 | User token sub=user-842 và client credentials token client-id | Actor policy phân biệt |
| 64 | Token exchange A Orders → B Billing không grant | AS deny |
| 65 | Token exchange hợp lệ sang B | New token aud B, scope/delegation đúng |
| 66 | Bearer T_A forward nguyên sang Payments B | Deny |
| 67 | Scoped token B dùng API khác Inventory | Deny wrong API audience |
| 68 | Scope read nhưng Order private khác owner | Domain ACL deny |
| 69 | Tenant membership revoked khi token còn active | Membership freshness policy deny |
| 70 | Role admin chỉ ở tenant A, action B | Deny |
| 71 | Database query bỏ tenant predicate | Test phát hiện data leak |
| 72 | Pagination/count trả thống kê tenant khác | Privacy/ACL test fail |
| 73 | Cache T_A verified rồi B lookup cùng token | Không dùng entry A cho B |
| 74 | Cache key thiếu AS context | Test phát hiện cross-AS reuse |
| 75 | Cache key thiếu policy revision | Reject stale policy |
| 76 | Cached entry hết exp | Deny, không reuse |
| 77 | Cached entry vượt positive TTL | Deny/re-introspect |
| 78 | AS outage nhưng cache entry T_B còn TTL | Chỉ dùng theo policy |
| 79 | AS outage, cache entry hết TTL | Fail closed |
| 80 | Revocation A event đến trễ | Đo enforcement lag |
| 81 | In-flight active response đến sau invalidate | Không reinsert stale |
| 82 | Multi-region AS replica có trạng thái revoke chậm | Không phóng đại guarantee |
| 83 | Negative cache active:false từ AS-A dùng tại AS-B | Không cross-context |
| 84 | mTLS-bound token A có cert sai | Deny |
| 85 | DPoP-bound token B với proof sai | Deny |
| 86 | Cache hit DPoP token nhưng proof request mới sai | Deny |
| 87 | CORS preflight không Bearer | CORS xử lý riêng, không auto authorize |
| 88 | Cookie-backed BFF POST switch tenant thiếu CSRF proof | CSRF defense theo session policy |
| 89 | Missing Bearer trên protected tenant path | 401, không introspection |
| 90 | Malformed Bearer token | Deny, không principal |
| 91 | Spring `opaqueToken()` MockMvc pass nhưng validator chưa wired | Raw Bearer integration bắt lỗi |
| 92 | `AuthenticationManagerResolver` chọn nhầm manager | Integration test detect |
| 93 | SecurityFilterChain catch-all permitAll trước tenant chain | Security test fail |
| 94 | Metrics label chứa raw token/tenant PII high-cardinality | Privacy test fail |
| 95 | Log nguyên Authorization/introspection form body | Redaction/security test fail |
| 96 | Production profile bật allow-all introspector | Startup/security regression chặn |

### Minimum test assertions

```text
For each protected request:
  selectedTenantProfile == expectedRouteTenantProfile
  trustedAs == configuredAsForTenant
  active response verified, or valid scoped cache hit
  audience matches target resource policy
  tenant metadata/membership matches target tenant
  scope matches requested operation
  object ACL checks the requested record
  sender proof verified if constrained
  unknown/invalid result never grants principal
  raw token never logged or exposed
```

**Kiểm thử không chỉ HTTP status**. Với ca deny, assert zero business handler calls/DB writes, đúng AS client/route selection, không lộ tenant B metadata, và test không nhận Authorization từ request trước.

## 45. Spring Security tests: phân biệt mock principal và kiểm audience thật

Spring Security Test hỗ trợ `opaqueToken()` để tạo một `Authentication` giả lập. Điều này thuận tiện để test **scope và domain ACL**, nhưng **bỏ qua AS HTTP introspection và `StrictTenantAudienceIntrospector` thật**.

### Test 1 — scope/ACL controller với mock principal

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

class TenantOrderScopeTests {

    @Autowired MockMvc mockMvc;

    @Test
    void verifiedTenantAWithReadScopeCanPassHttpScopeRule()
            throws Exception {
        mockMvc.perform(get("/tenants/tenant-a/orders/42")
                .with(opaqueToken()
                    .attributes(attrs -> attrs.put(
                        "tenant_id", "tenant-a"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:read"))))
            .andExpect(status().isOk());
    }

    @Test
    void writeOnlyScopeDoesNotGrantOrdersRead()
            throws Exception {
        mockMvc.perform(get("/tenants/tenant-a/orders/42")
                .with(opaqueToken()
                    .attributes(attrs -> attrs.put(
                        "tenant_id", "tenant-a"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:write"))))
            .andExpect(status().isForbidden());
    }
}
```

**Giả định:** Test context (chẳng hạn SpringBootTest/AutoConfigureMockMvc hoặc WebMvcTest với security setup) có controller `GET /tenants/tenant-a/orders/42`, Order 42 tồn tại, domain ACL cho mock caller phép đọc. Nếu không có fixture, kết quả 404 có thể đúng; không gán việc đó là lỗi scope. Cũng cần test principal identity `sub`/issuer khi service thực sự dùng chúng.

**Bài test trên không chứng minh audience-per-tenant**. `opaqueToken()` tự tạo security context và có thể bypass remote introspector. Không báo đây là end-to-end audience validation.

### Test 2 — raw Bearer đi qua AuthenticationManagerResolver và AS stub

Để kiểm **đúng token audience/tenant**:

```http
GET /tenants/tenant-b/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer synthetic-token-for-tenant-a
```

AS HTTP test stub cho profile B trả:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/tenants/tenant-a/orders"],
  "tenant_id": "tenant-a",
  "scope": "orders:read",
  "exp": 1924992000
}
```

**Expected:**

- Resolver chọn đúng **registered B manager**, không default A.
- Remote introspection B được gọi đúng một lần (nếu không có cache hit).
- `StrictTenantAudienceIntrospector` của B từ chối vì `aud` và `tenant_id` không khớp B.
- Domain Orders handler không gọi.
- Không dữ liệu tenant B, không token/RS secret trong logs.
- Tình huống AS trả `active:false` cũng deny, nhưng có nguyên nhân khác.

### Pseudocode test wiring với Mockito

```java
// PSEUDOCODE ONLY: requires test application context,
// mock remote delegate bound into manager B, orderService spy,
// helper principalA() returns proper OAuth2AuthenticatedPrincipal.
@Test
void tokenAIsRejectedAtTenantB() throws Exception {
    when(remoteIntrospectorForB.introspect("synthetic-token-a"))
        .thenReturn(principalA());

    mockMvc.perform(get("/tenants/tenant-b/orders/42")
            .header("Authorization", "Bearer synthetic-token-a"))
        .andExpect(status().isUnauthorized());

    verify(remoteIntrospectorForB).introspect("synthetic-token-a");
    verify(orderService, never()).readOrder(any(), any());
}
```

**Chú thích:** `status().isUnauthorized()` chỉ phù hợp với configured Bearer-entry-point semantics đã chốt; custom handlers có thể map một số errors khác. `principalA()`/`remoteIntrospectorForB`/`orderService` là test helpers/fixtures **không phải Spring APIs có sẵn**. Không mock cả strict wrapper cùng lúc, vì sẽ che mất bug.

### Test 3 — AS HTTP transport contract thật

Khi AS HTTP stub hoạt động:

1. Trả `active:true`/`active:false`/malformed `active`.
2. Trả `aud` dạng String vs Array.
3. Trả `tenant_id` thiếu/sai kiểu, issuer sai và `exp` expired.
4. Ghi nhận đúng RS client credentials được dùng (chỉ assert ở test, không log secret).
5. Mô phỏng connection/read timeout, 429/5xx và AS credential failure.
6. Kiểm Caffeine/Redis cache TTL, không dùng entry A tại B.
7. Nếu có tenant-specific AS, assert token không bị gửi sang foreign AS.
8. Chạy qua gateway thật trong staging để kiểm Host/path rewrites.

## 46. Checklist triển khai Audience theo tenant

### AS / cấp token

- [ ] Chọn rõ strict tenant audience hay shared API audience + tenant binding; có security owner phê duyệt.
- [ ] Tenant resource identifiers là canonical, ổn định, unique.
- [ ] `resource` RFC 8707 có chứa tenant portion nếu thiết kế strict audience theo tenant.
- [ ] AS kiểm client/grant/resource allowlist, user consent/membership hoặc workload tenant entitlements.
- [ ] AS không phát token multi-tenant audiences mặc định không cần thiết.
- [ ] AS–RS contract có `aud`/`tenant_id`/`iss`/`exp` required metadata hoặc equivalent binding proof đáng tin.
- [ ] Tenant switching cấp token đúng target tenant, không sửa header là xong.
- [ ] Client-credentials không tự gán user `sub`.
- [ ] Token exchange sang tenant khác chỉ qua delegation policy, không nâng scope tự động.
- [ ] AS client secret, cert, grant/consent registry có rotate/revoke lifecycle.

### Resource Server / Spring Security

- [ ] Tenant selector (path/host/session) chỉ chọn expected policy; **không chứng minh quyền**.
- [ ] Resolver tra allowlisted tenant registry; không nối tenant input vào AS URL.
- [ ] Unknown/suspended tenant không có default permissive manager.
- [ ] `AuthenticationManagerResolver` được wire vào đúng Bearer-only chain.
- [ ] Route matcher, context path, normalization, proxies, `@Order` và deny fallback được test.
- [ ] Remote introspector chỉ gọi AS trusted với RS client authentication và TLS.
- [ ] `active:true` phải được xác minh qua AS/cache còn hạn, không do exception fallback.
- [ ] Required issuer/audience/tenant policy được kiểm chính xác trước khi tạo principal.
- [ ] `aud` không dùng `contains`, partial URI, wildcard không được duyệt.
- [ ] `tenant_id`/issuer metadata sai type hoặc vắng thì fail closed theo strict contract.
- [ ] Scope `SCOPE_...` kiểm đúng action và method.
- [ ] `tenant_id` route và principal được canonicalize/tương ứng đúng.
- [ ] Membership, role, owner/ACL được thực thi trong domain/DB, không chỉ HTTP rule.
- [ ] Phân biệt end-user và M2M actor; không dùng `getName()` như global identity trong mọi profile.
- [ ] Custom AS/multi-issuer integration không introspect token ở mọi AS thử vận may.

### Hạ tầng và dữ liệu

- [ ] Gateway strip/verify Host forwarded headers và canonical tenant route.
- [ ] Vanity domain mapping/tenant rename có lifecycle và no unsafe reuse.
- [ ] Cache key/context phân vùng AS/RS/tenant/audience/policy; không raw token.
- [ ] Cache positive TTL ≤ `exp` và đáp ứng revoke/suspend SLA.
- [ ] Invalidation event có auth/revision/fencing, chống stale-response reinsert.
- [ ] Redis/multi-region replica lag đã được test khi revoke/suspend.
- [ ] Sender-bound token mTLS/DPoP verify proof trên request hiện tại.
- [ ] Tenant state ACTIVE/SUSPENDED/OFFBOARDED được phản ánh tại RS.
- [ ] Long-running jobs/messaging có workload auth và tenant context riêng.
- [ ] BFF giữ tokens theo session + tenant + audience, CSRF trên tenant switch.
- [ ] Không log tokens, RS secrets hoặc nguyên introspection/PII trong metrics.

### Kiểm thử và vận hành

- [ ] Test T_A→A allow theo ACL; T_A→B deny; T_B→A deny.
- [ ] Test shared audience + tenant binding và strict audience là hai contract khác nhau.
- [ ] Test user cùng sub ở hai issuers không bị merge.
- [ ] Test tenant missing/unknown/suspended/offboarded.
- [ ] Test Host/path forged, encoding ambiguity, forwarded headers.
- [ ] Test AS HTTP errors, timeouts, inactive, wrong claims và unknown.
- [ ] Test multi-tenant cache isolation, TTL, revocation/role changes.
- [ ] Test token exchange/workload tenant allowlist.
- [ ] Test database query tenant predicate và pagination/count leaks.
- [ ] Test Spring MockMvc mock auth riêng với **raw Bearer → AS stub**.
- [ ] Test no handler side effect và redaction trên mọi negative cases.
- [ ] Có metrics mismatch/unknown/revoke lag với labels thấp cardinality.
- [ ] Có incident runbook, rollback deny-safe và security owner review.

## 47. 24 câu hỏi tự kiểm tra

**1. Audience theo tenant giải quyết vấn đề gì?**

Ràng buộc token với đúng resource chứa dữ liệu của tenant đích, giảm khả năng dùng token của tenant A tại B.

**2. Có phải `aud` luôn bằng `tenant_id` không?**

Không. Audience thường là resource identifier (có thể URI bao gồm tenant), còn `tenant_id` là tenant context claim/extension theo AS profile.

**3. RFC 8707 nói gì đặc biệt cho multi-tenant?**

Nó nêu việc dùng resource URI **đủ cụ thể có phần nhận diện tenant** để AS có thể audience-restrict token, chống dùng ở tài nguyên tenant khác.

**4. `resource=tenant-b` do client xin có chứng minh client được phép B không?**

Không. AS phải kiểm allowed resource, client/grant, membership/consent/workload policy trước khi phát token.

**5. Audience API chung `orders-api` có tự chặn token A tại B không?**

Không. Phải có **tenant binding đáng tin** và domain ACL; đây là kiến trúc khác strict tenant audience.

**6. Một user thuộc A và B có thể dùng T_A tại B mặc định không?**

Không trong strict per-tenant audience model. Cần token/resource authorization cho B theo AS profile.

**7. Token `active:true` có nghĩa được phép ở mọi tenant không?**

Không. RS còn kiểm issuer/trust, audience, tenant claim, scope, membership và object ACL.

**8. `aud` có bắt buộc trong RFC 7662 introspection response không?**

Không; là OPTIONAL. Nếu policy yêu cầu, phải có contract hoặc equivalent binding proof, không bỏ check.

**9. Nếu `aud` vắng nhưng `tenant_id` đúng, có phải đã thực hiện strict audience chưa?**

Chưa. Có thể là shared audience + tenant binding, nếu contract chấp nhận; không được gọi đó là strict audience ràng buộc tenant.

**10. Request path `/tenants/B` có chứng minh user có quyền B không?**

Không. Nó chỉ có thể chọn **expected profile**, sau đó token và domain policy phải xác minh quyền.

**11. Vì sao không lấy AS URL từ tenant header?**

Caller có thể điều khiển endpoint rồi khiến RS gửi token/RS secret tới host ác ý (SSRF/credential leak).

**12. Mỗi tenant cần một Authorization Server riêng không?**

Không. Có thể dùng shared AS với resource/tenant policy riêng hoặc các AS khác nhau; issuer và tenant không 1:1 mặc định.

**13. Vì sao không introspect opaque token lần lượt qua mọi AS?**

Nó có thể rò Bearer token giữa trust domains, tăng tải và tạo issuer confusion. Chọn AS bằng registry đáng tin.

**14. `SCOPE_orders:read` có đủ đọc Order của mọi tenant không?**

Không. Scope chỉ là quyền loại thao tác; vẫn cần tenant/ACL.

**15. Tenant admin ở A có phải admin B không?**

Không. Role/membership phải được bind với tenant context, không toàn cục nếu AS/domain policy không cấp.

**16. Introspection cache nên phân vùng theo gì?**

Theo những context làm thay đổi kết quả: AS/trust, RS identity, audience, tenant, policy revision và token fingerprint HMAC.

**17. Vì sao cache token active có thể làm revoke chậm?**

Entry `active:true` còn TTL có thể được reuse sau revoke; cần TTL ngắn/invalidation và enforcement SLO.

**18. AS timeout có phải token inactive không?**

Không. State là unknown. Nếu không có verified cache còn hạn, fail closed.

**19. Khi tenant bị suspended, chỉ thu hồi access tokens có đủ không?**

Chưa chắc. Còn refresh grants, sessions, jobs, membership/cache, routing và AS replicas; RS cần enforce tenant state theo policy.

**20. mTLS/DPoP sender proof có thay audience check không?**

Không. Proof kiểm caller sở hữu key/cert, không xác minh được phép resource/tenant/action nào.

**21. `AuthenticationManagerResolver` chọn manager B có nghĩa user đã login vào B không?**

Không. Resolver chọn **cơ chế xác minh**; manager B phải introspect và kiểm audience/tenant/issuer trước khi tạo authentication.

**22. Vì sao không dùng `MockMvc.opaqueToken()` để chứng minh tenant audience validation?**

Nó dựng mock Authentication, bỏ qua network introspector; cần raw Bearer + strict wrapper/AS stub integration.

**23. Tenant slug đổi tên có thể gây lỗi bảo mật gì?**

Token/alias cache cũ có thể trỏ sang tenant mới, URL/registry mapping sai hoặc identifier cũ bị tái sử dụng. Cần canonical IDs và migration rõ.

**24. Điều kiện cuối cùng để trả Order 42 là gì?**

Token đã được verified cho **đúng AS/resource/tenant**, có scope thao tác, caller có tenant membership và object ACL trên Order 42; sender proof nếu cần, state/time/cache còn hợp lệ.

## Ghi nhớ

**Audience theo tenant là ràng buộc nơi access token được phép sử dụng tới tài nguyên của một tenant cụ thể**. Trong kiến trúc strict, token audience của tenant A **không** được dùng tại tenant B dù cùng API, cùng scope và cùng user. RFC 8707 khuyến nghị resource URI cụ thể có tenant identifier khi cần chặn truy cập chéo tenant. Với kiến trúc shared audience, phải có **tenant binding đáng tin + ACL** và hiểu rằng đó là hợp đồng khác.

Opaque token được Resource Server xác minh qua **RFC 7662 introspection** hoặc cache đã xác minh còn thời hạn. `active:true`, `SCOPE_orders:read`, `tenant_id` và `aud` là các yếu tố **khác vai trò**, cần cùng kiểm theo trust contract; issuer và tenant không đồng nghĩa. Spring Security có thể dùng strict `OpaqueTokenIntrospector` và `AuthenticationManagerResolver` với registry được allowlist, không kết nối AS từ input tùy ý. **Bất kỳ trường hợp thiếu bằng chứng, AS outage, token sai tenant hoặc schema malformed đều không được tạo principal có quyền**.

**Đúng audience không thay domain authorization.** Tenant suspension, user role, object ownership, token exchange, BFF tenant switch, multi-region revocation, cache partition và sender-constrained token vẫn cần kiểm soát. Một hệ thống an toàn phải test cross-tenant replay, Host/path spoofing, AS trust, cache key context và ACL bằng **raw Bearer integration tests**, không chỉ happy-path hoặc mock principal.

### Tài liệu tham khảo chính thức

- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): `resource` parameter, audience mapping và mục 3 về multi-tenant resource identifiers.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `aud`/`iss` optional, response context và cache security.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): access token audience restriction và chống misuse.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): grants, client registration, scopes.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer protection/challenge.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegated resources và actor policy.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revoke.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Tokens](https://www.rfc-editor.org/rfc/rfc8705).
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449).
- [Spring Security — OAuth 2.0 Resource Server Multi-tenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html): tenant resolving và `AuthenticationManagerResolver`.
- [Spring Security — OAuth 2.0 Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, `OpaqueTokenIntrospector` và principal.
- [Spring Security — HTTP Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): route/matcher authorization.
- [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` và giới hạn mock authentication.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@PreAuthorize` và domain permissions.

**Ghi chú thực thi:** Cần đối chiếu API/bean lifecycle Spring Security–Boot–Servlet thực tế; `TenantSecuritySettings`, `TrustedTenantManagerRegistry`, `TenantSecurityProfile`, domain methods và một số test helpers là application-specific interfaces/pseudocode có đánh dấu, không phải đầy đủ mã chạy production. Cần bổ sung explicit issuer/exp validation, TLS+AS credentials, proxy route normalization, cache invalidation, sender proof và integration tests trước triển khai. Đây là bài Markdown kiến thức của **STEP 4**, chưa phải vòng **Content QA chuyên môn STEP 6**.









