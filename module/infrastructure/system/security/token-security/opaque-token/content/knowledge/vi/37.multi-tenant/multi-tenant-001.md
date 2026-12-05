# Tenant trong token: thiết kế phân quyền đa thuê bao với opaque access token

Trong hệ thống **multi-tenant**, nhiều tổ chức, doanh nghiệp hoặc khách hàng cùng sử dụng một nền tảng nhưng dữ liệu, quyền hạn và vòng đời tài khoản phải được **cách ly theo tenant**. Người dùng `user-123` có thể có quyền đọc đơn hàng ở tenant `blue` nhưng không có quyền ở tenant `red`. Ngay cả khi người này đăng nhập thành công và trình bày một **opaque access token** hợp lệ, Resource Server (RS) vẫn phải trả lời: **token đại diện cho tenant nào, quyền nào được cấp trong tenant ấy, và dữ liệu mà request nhắm tới thuộc tenant nào?**

Bài **“Tenant trong token”** thuộc chương **“Multi-tenant”** của mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mô-đun tập trung vào opaque access token trong OAuth 2.0, so sánh với JWT, cách Resource Server xác minh hiệu lực bằng RFC 7662 introspection, cùng các cơ chế scope, audience, expiration, revocation, caching và chịu lỗi. Trong phạm vi bài này, **tenant metadata là ràng buộc ủy quyền**, không phải một chuỗi để trang trí response: mọi quyết định về tenant phải xuất phát từ nguồn xác minh đáng tin và được đối chiếu ở tầng API lẫn dữ liệu.

> **Bất biến an ninh:** Một bearer token được AS xác nhận `active:true` **không có nghĩa** người giữ token được xem dữ liệu của mọi tenant. Quyết định cho phép phải đồng thời thỏa mãn **issuer/trust, token status, đúng audience, scope phù hợp, tenant được cấp quyền và object thuộc tenant đó**. Header, URL, query parameter hoặc JSON body do client tự gửi không được tự biến thành tenant đã được cấp quyền.

**Phạm vi kỹ thuật:** Các ví dụ chính sử dụng **Spring Boot 3.x / Spring Security 6.5+**, Java 17, Servlet Resource Server và RFC 7662. Với Spring Security 7/Boot 4, WebFlux và các AS có claims converter riêng cần đối chiếu version đang triển khai. `tenant_id` và `tenant_permissions` trong bài là **extension claims theo hợp đồng AS–RS, không phải các trường tenant chuẩn bắt buộc của RFC 7662**. Domain `example.test`, token và account ID đều là dữ liệu giả.

## 1. Tenant là gì, và điều gì không phải tenant?

**Tenant** là một miền cách ly dữ liệu và quyền truy cập, thường đại diện tổ chức hoặc khách hàng doanh nghiệp. Một tenant có thể có nhiều users, clients, workspaces, đơn hàng và resources.

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| **Tenant** | `tenant-blue` | Miền cách ly của dữ liệu và permissions |
| **User subject (`sub`)** | `user-123` | Danh tính principal trong namespace issuer |
| **OAuth client (`client_id`)** | `storefront-spa` | Ứng dụng đã xin token, không mặc nhiên là tenant |
| **Issuer (`iss`)** | `https://auth.example.test` | Đơn vị có thẩm quyền xác minh token/claims |
| **Audience (`aud`)** | `https://api.example.test/orders` | Resource Server được phép nhận access token |
| **Scope (`scope`)** | `orders:read` | Loại thao tác được AS cho phép trong context token |
| **Object owner / tenant** | `orders.tenant_id=tenant-blue` | Thuộc tính dữ liệu để kiểm tra quyền ở cấp object |
| **Active tenant context** | `tenant-blue` | Tenant mà thao tác hiện tại muốn thực hiện |
| **Membership/grant** | `user-123` thuộc `tenant-blue` với role `viewer` | Quyền tham gia tenant, có thể thay đổi/revoke |

**Một người có thể thuộc nhiều tenant; một tenant có thể có nhiều người.** Vì thế không đồng nhất `sub` với `tenant_id`, cũng không đồng nhất `client_id` với `tenant_id`. Ngay cả tenant được AS chứng nhận cũng **không thay** kiểm tra quyền trên đơn hàng hoặc tài nguyên cụ thể.

### 1.1. Hai cách hiểu “tenant trong token”

1. **Single-tenant token:** một access token ràng buộc với đúng **một tenant đang hoạt động**, ví dụ `tenant_id=tenant-blue`. Mọi scope/permission của token được hiểu trong context đó.
2. **Multi-tenant entitlement token:** một access token mang danh sách tenant mà caller có thể làm việc cùng một số quyền theo từng tenant. RS phải chọn context bằng request **rồi xác minh membership/scope cho đúng tenant**, không dùng danh sách như quyền toàn cục.

Không có quy tắc OAuth 2.0 bắt buộc mọi AS chọn một trong hai. Với API nhiều hành động nhạy cảm, **single-tenant token thường đơn giản hơn để kiểm soát ranh giới**; multi-tenant entitlements có thể phù hợp use case cụ thể nhưng yêu cầu policy/mapping cẩn thận hơn.

## 2. Vì sao opaque token không tự mang tenant cho Resource Server đọc?

Một opaque access token thường chỉ là **chuỗi tham chiếu hoặc bí mật ngẫu nhiên**:

```http
GET /api/tenants/tenant-blue/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer DUMMY_OPAQUE_AT_123
```

**Không được thử decode chuỗi token để rút tenant**, kể cả khi token trông giống một JWT. RS cần hỏi nguồn tin cậy, thường qua **RFC 7662 introspection**:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Orders Resource Server
    participant A as Authorization Server
    participant D as Orders Database
    C->>R: GET /tenants/blue/orders/123 + Bearer AT1
    R->>A: POST /introspect AT1 + RS credential
    A-->>R: active=true, sub, aud, scope, tenant_id=blue
    R->>R: Verify aud/scope/tenant binding
    R->>D: Query order 123 within tenant blue + owner policy
    D-->>R: Order only if authorized
    R-->>C: Authorized representation or safe denial
```

### 2.1. AS là nguồn tenant metadata, database là nguồn object ownership

AS có thể phát hành/biết:

- `tenant_id` được ủy quyền trong token.
- `sub`/`client_id` và grant/membership liên quan.
- Token active/inactive, `exp`, scopes/audience.
- `tenant_roles` hoặc `tenant_permissions` theo hợp đồng.

**Orders database** biết:

- Đơn hàng `order-123` thuộc tenant nào.
- Ai sở hữu hoặc được phép xem đơn.
- Trạng thái nghiệp vụ, giới hạn loại dữ liệu, quyền chia sẻ đặc thù.

Đặt tenant claim trong token **không khiến dữ liệu tự được cách ly**. RS phải đưa tenant binding vào domain authorization và query/transaction boundaries.

## 3. Introspection response có tenant metadata

Một AS có thể trả **extension claim** `tenant_id` sau khi xác minh token:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "storefront-spa",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.test/orders",
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "tenant_id": "tenant-blue",
  "tenant_role": "viewer"
}
```

**Phân biệt chuẩn và extension:**

- RFC 7662 yêu cầu response **có `active` kiểu boolean**.
- `scope`, `aud`, `iss`, `sub` và `exp` là các metadata được tiêu chuẩn mô tả nhưng **không đều bắt buộc trong mọi response**.
- `tenant_id` và `tenant_role` là **thuộc tính do AS profile/application định nghĩa**. RFC 7662 không cấp cho chúng một ngữ nghĩa đa tenant thống nhất.
- Orders API **có quyền đặt contract chặt hơn RFC**: ví dụ bắt buộc có `tenant_id`, `aud` và `exp` trước khi nhận token.

### 3.1. Không nhầm HTTP 200 với `active:true`

```json
{"active":false}
```

AS có thể trả `active:false` do token hết hạn, revoked, không tồn tại hoặc caller RS không được phép biết token đó. **Không dùng `tenant_id` từ một response inactive để tạo principal.**

### 3.2. Không nhầm lỗi của RS caller với token của user

| Kết quả introspection | Ý nghĩa | Hành vi RS |
|---|---|---|
| HTTP 200, `active:true`, metadata hợp contract | Token được xác minh | Tiếp tục aud/scope/tenant/object checks |
| HTTP 200, `active:false` | Token không được xác nhận active | Không tạo Authentication |
| HTTP 200, `active:"true"` | Sai kiểu so với RFC | Không chấp nhận response |
| HTTP 200, thiếu `tenant_id` | Không đủ metadata theo contract Orders | Fail closed |
| HTTP 401 của AS | Credential của **RS introspection caller** sai/bị chặn | Dependency/integration error, không suy token user revoked |
| HTTP 429/5xx/timeout | AS không trả verdict đáng tin | Fail closed; không tự chuyển sang tenant mặc định |
| Metadata `tenant_id` khác resource URL | Sai tenant context | Reject theo policy, không đổi tenant tự động |

## 4. Mô hình một token gắn với một tenant

Giả sử `user-123` thuộc **Blue** và **Red**, nhưng login phiên hiện tại chọn **Blue**:

```text
AT_BLUE:
  sub       = user-123
  tenant_id = tenant-blue
  aud       = https://api.example.test/orders
  scope     = orders:read
  exp       = 2030-01-01T01:00:00Z
```

### 4.1. Điều gì được phép?

| Request | Token | Kết quả |
|---|---|---|
| GET `/tenants/tenant-blue/orders/123` | `AT_BLUE` | Có thể được phép nếu order 123 thuộc Blue và subject có quyền |
| GET `/tenants/tenant-red/orders/456` | `AT_BLUE` | **Từ chối**: tenant request khác token |
| GET `/tenants/tenant-blue/orders/789` | `AT_BLUE` | **Từ chối** nếu order 789 không thuộc Blue/không được user xem |
| POST `/tenants/tenant-blue/orders` | `AT_BLUE` chỉ có `orders:read` | **Từ chối** vì thiếu `orders:write` |
| GET `/tenants/tenant-blue/payments` | `AT_BLUE` aud Orders | **Từ chối** nếu Payments yêu cầu audience riêng |

**Một tenant-bound token không đồng nghĩa được thao tác mọi object trong tenant đó.** Đa số hệ B2B còn có vai trò/khoản mục quyền riêng theo user/project/order.

### 4.2. Ưu điểm

- Dễ hiểu context: **một token ↔ một tenant** trong vòng đời AT.
- Scope dễ giải thích trong đúng tenant.
- Tránh gộp quyền Red và Blue khi một user có vai trò khác nhau.
- Dễ kiểm soát cache theo token/tenant/issuer/resource.
- Hạn chế blast radius khi token bị lộ.

### 4.3. Đánh đổi

- Client phải có luồng chọn/chuyển tenant rõ ràng và xin AT phù hợp.
- Người dùng thao tác đồng thời ở nhiều tenant có thể cần nhiều token.
- AS cần chính sách phát hành/refresh theo tenant, tránh token cũ tự mở rộng tenant mới.
- Việc chuyển tenant không được giả bằng cách đổi local storage/header nếu token vẫn ghi tenant cũ.

## 5. Mô hình token chứa nhiều tenant

Một AS có thể cung cấp response dạng extension:

```json
{
  "active": true,
  "sub": "user-123",
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "exp": 1893456000,
  "tenants": [
    {"id":"tenant-blue","roles":["viewer"]},
    {"id":"tenant-red","roles":["editor"]}
  ]
}
```

**Vấn đề:** `scope=orders:read` đang áp cho tenant nào? Role `editor` tại Red có quyền gì? Nếu client đặt `X-Tenant: red`, RS có biết chính xác `user-123` được đọc đối tượng nào trong Red không?

### 5.1. Hai thiết kế authorization có thể xảy ra

1. **Global scope + per-tenant membership:** AS định nghĩa `orders:read` là capability chung, còn role/membership phải được RS áp riêng từng tenant. Không suy role Red áp cho Blue.
2. **Per-tenant entitlements:** AS trả một cấu trúc đã version, ví dụ quyền cho từng tenant:

```json
{
  "active": true,
  "aud": "https://api.example.test/orders",
  "exp": 1893456000,
  "tenant_grants": [
    {"tenant_id":"tenant-blue","scopes":["orders:read"]},
    {"tenant_id":"tenant-red","scopes":["orders:read","orders:write"]}
  ]
}
```

Đây **không phải schema chuẩn RFC 7662**. RS phải có parser/validator với allowlist field, type, version và max-size rõ ràng. Không “union” toàn bộ tenant scopes thành một tập global, rồi áp `orders:write` của Red lên Blue.

### 5.2. Tenant selection từ request chỉ là yêu cầu, không phải cấp quyền

```http
POST /api/tenants/tenant-blue/orders HTTP/1.1
Authorization: Bearer <AT_WITH_TENANT_GRANTS>
Content-Type: application/json

{"item_id":"sku-123"}
```

RS có thể đọc `tenant-blue` từ **route**, nhưng phải đối chiếu:

```text
requestedTenant = tenant-blue       // client-controlled selection
verifiedGrants  = AS introspection // trusted

allow only if:
  requestedTenant in verifiedGrants
  AND requested operation is in scopes for requestedTenant
  AND target object belongs to requestedTenant
  AND ownership/other domain policy passes
```

**Header không tự có tính tin cậy, ngay cả khi tên là `X-Verified-Tenant`.** Với token multi-tenant, request tenant chỉ **chọn context**; quyền vẫn phải đến từ verified grants.

### 5.3. Vì sao mô hình nhiều tenant khó hơn?

| Khía cạnh | Single-tenant AT | Multi-tenant entitlements |
|---|---|---|
| Active tenant | Cố định trong AT | Cần chọn và xác minh per request |
| Scope/role | Gắn một tenant | Cần phân tách từng tenant |
| Token leakage blast radius | Chủ yếu tenant trong token | Có thể ảnh hưởng mọi tenant được liệt kê |
| Token size / introspection response | Thường nhỏ | Có thể tăng mạnh theo số tenant |
| Membership revoke | Có thể revoke AT của tenant | Cần thu hồi/cập nhật cả grant list và cache |
| CSRF/confused context | Ít phức tạp hơn | Dễ nhầm tenant giữa tabs/jobs |
| Kiểm thử | Mỗi token/tenant | Ma trận tenant × scope × object × API |

**Mặc định hãy chọn cấu trúc dễ kiểm toán nhất mà use case đáp ứng được**; đừng gom toàn bộ tenant entitlement vào một bearer token chỉ để tiết kiệm lần gọi token endpoint.

## 6. Tenant, audience và resource indicators không đồng nghĩa

Trong một Orders API dùng chung cho nhiều tenant:

```text
aud       = https://api.example.test/orders
tenant_id = tenant-blue
scope     = orders:read
```

Ba thuộc tính giải quyết ba câu hỏi:

1. **Audience:** Token có dành cho **Orders Resource Server** không?
2. **Tenant:** Nó có đại diện cho **tenant Blue** hoặc cho phép thao tác trong Blue không?
3. **Scope:** Nó có cho phép **đọc orders** trong context đã xác minh không?

RFC 8707 cung cấp `resource` parameter để client chỉ định resource đích khi xin token, nhưng **không định nghĩa một chuẩn universal tên `tenant_id`**.

### 6.1. Audience chung cho nhiều tenant

Ví dụ:

```text
resource = https://api.example.test/orders
aud      = https://api.example.test/orders
tenant   = tenant-blue
```

Đây là mô hình dễ vận hành nếu Orders API có domain/tenant authorization đáng tin.

### 6.2. Audience riêng theo tenant

Trong môi trường có ranh giới tenant mạnh hoặc resource server thực sự tách per tenant:

```text
resource = https://api.example.test/tenants/tenant-blue/orders
aud      = https://api.example.test/tenants/tenant-blue/orders
```

AS và RS có thể dùng tenant-specific resource identifiers nếu cùng hợp đồng. **Không tự suy mọi đường dẫn `/tenants/{id}` trở thành audience**, và không lấy URL do client cung cấp làm arbitrary AS resource target. Cần allowlist/mapping rõ, URI canonicalization và migration khi đổi tenant ID.

### 6.3. Không mặc định `resource` và `aud` giống hệt chuỗi

AS có thể ánh xạ RFC 8707 `resource` URI sang audience nội bộ như `orders-api`. RS chỉ so theo identifier được thỏa thuận. Không dùng `String.contains("orders")` hoặc HTTP `Host`/`X-Forwarded-Host` để suy resource authorization.

## 7. Trust boundary: tenant từ đâu là đáng tin?

```mermaid
flowchart TD
    C[Client request] --> R[Resource Server]
    C --> Q[Route/header/body tenant selection]
    R --> A[Trusted AS introspection]
    A --> V[Verified principal, tenant grants]
    Q --> P[Tenant context comparison]
    V --> P
    P --> S{Tenant + scope + audience valid?}
    S -->|No| D[Deny]
    S -->|Yes| B[Domain object authorization]
    B -->|Allowed| E[Database query scoped to tenant]
    B -->|Denied| D
```

### 7.1. Nguồn được tin khi đã xác minh

- RFC 7662 introspection response từ AS đã xác thực/qua TLS và caller RS có quyền.
- Trusted signed assertion từ gateway có hợp đồng và chống spoofing, nếu mô hình được thiết kế cẩn thận.
- Membership service hoặc authorization data store đáng tin được gọi bằng service identity được cấp phép.
- Server-side tenant registry/object ownership trong database.

### 7.2. Nguồn **không tự đáng tin**

- `X-Tenant-ID`, `X-Organization`, `X-Account`, query `tenant=...` hoặc JSON body do client gửi.
- Host/subdomain nếu không có route-to-tenant mapping, DNS/TLS và proxy trust phù hợp.
- JWT-like string do client tự mã hóa hoặc trường `tenant_id` client tự tạo.
- Browser local storage, cookie không ký, hoặc SPA state nói “tenant đang chọn”.
- Một `tenant_id` trong log/tracing không có nguồn và thời hạn xác minh rõ.

**Có thể dùng request value để chọn tenant, nhưng phải kiểm tra nó nằm trong quyền đã được chứng thực.** Không được biến client-supplied tenant thành user-granted tenant.

## 8. Phát hành token: AS kiểm tra tenant membership và grant

Một AS đa tenant cần có source of truth cho membership:

```text
Member:
  issuer_id
  subject_id
  tenant_id
  membership_status
  roles / entitlements
  updated_at / version

Access token:
  token_id_hmac
  client_id
  subject_id
  tenant_id or tenant_grants
  scope, audience, exp
  grant_id / security_epoch
  status
```

Đây là mô hình **khái niệm**; RFC 7662 không bắt AS dùng những bảng hoặc các field này.

### 8.1. Thứ tự phát hành token tenant-bound

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant M as Tenant Membership Store
    participant R as Orders Resource Server
    C->>AS: Authorize/token request for tenant-blue
    AS->>AS: Verify OAuth client, grant and requested scope/resource
    AS->>M: Check user/client membership in tenant-blue
    M-->>AS: Active member with approved grants
    AS->>AS: Narrow scope, aud, tenant, TTL by policy
    AS-->>C: opaque AT_BLUE
    C->>R: GET Orders + Bearer AT_BLUE
    R->>AS: /introspect AT_BLUE with RS client credentials
    AS-->>R: active=true, aud/scope/tenant metadata
```

Trong bước introspection cuối, **caller của `/introspect` là Resource Server với credential riêng**, không phải public OAuth Client. AS cấp AT theo OAuth grant rồi RS dùng introspection để xác minh. Sơ đồ tập trung vào flow khái niệm; response introspection vẫn phải qua scope/audience/tenant/object authorization tại RS.

### 8.2. Không cấp tenant dựa trên request client đơn thuần

Sai:

```text
client sends tenant_id=tenant-red
AS writes token.tenant_id = tenant-red without membership/grant check
```

Đúng: AS phải kiểm tra subject/client/grant được phép truy cập tenant Red theo policy; nếu không, từ chối request và **không phát hành token Red**. Không giả định tenant chuyển đổi được chỉ bằng việc đổi query parameter.

### 8.3. Service principal và tenant

Với `client_credentials`, có thể không có người dùng `sub`. Service AT cần policy:

- Service `billing-worker` được phép xử lý tenant nào?
- Có cần tenant-specific AT, hay service-wide token và explicit allowlisted tenants?
- Service có quyền `payments:refund` trong toàn bộ tenant hay chỉ subset?
- Audit phải ghi **actor workload** riêng, không gán user `sub` giả.

**`client_id` có thể định danh một service multi-tenant nhưng không tự mang nghĩa được phép tất cả tenant.** AS phải ràng buộc grant và RS phải kiểm tra tenant context.

## 9. Tenant switching: không đổi header để “đổi quyền”

Người dùng có quyền trong Blue và Red muốn chuyển workspace trên UI:

```mermaid
sequenceDiagram
    participant U as User
    participant C as Browser Client
    participant AS as Authorization Server
    participant R as Orders API
    U->>C: Chọn tenant Red
    C->>AS: Xin token cho Red theo grant/policy
    AS->>AS: Verify membership + resource + requested scope
    AS-->>C: AT_RED
    C->>R: GET /tenants/red/orders, Bearer AT_RED
    R->>AS: Introspect AT_RED as Orders RS
    AS-->>R: active=true, tenant_id=red, aud=orders
    R->>R: Check tenant, scope, object policy
    R-->>C: Response của Red nếu hợp lệ
```

**Đây là một phương án khi AS hỗ trợ cấp token theo tenant.** Các AS không nhất thiết có parameter `tenant_id` chuẩn, và token switch có thể dùng custom extension, re-authorization, refresh grant hạn chế hoặc RFC 8693 token exchange khi profile hỗ trợ.

### 9.1. Trạng thái UI không phải security state

- Tab A có `AT_BLUE`, tab B có `AT_RED`; không dùng một global interceptor tự gắn “AT cuối cùng” cho mọi request.
- Khi logout khỏi tenant Blue hoặc revoke membership, cần xóa/đổi token tương ứng theo policy.
- Không để pending request của Blue lấy AT_RED khi UI vừa chuyển tenant.
- Cache data của client phải phân vùng theo tenant (query keys, IndexedDB, offline store).
- Khi user chọn tenant mới, **không tiếp tục hiển thị/ghi đè cache dữ liệu tenant cũ** do nhầm context.

### 9.2. Không dùng refresh token để tự mở rộng tenant

Một refresh token có thể được AS gắn grant/tenant/audience/scope. Client không được dùng RT để tự ý xin token có quyền tenant Red khi grant chỉ cho Blue. Việc một RT có được dùng cho tenant khác hay không là **AS policy**, không phải đặc quyền mặc định của OAuth.

## 10. Ràng buộc tenant và scope: không “union” quyền giữa các tenants

Một người dùng có thể:

```text
Tenant Blue:
  role   = viewer
  scopes = [orders:read]

Tenant Red:
  role   = editor
  scopes = [orders:read, orders:write]
```

**Sai lầm nguy hiểm:**

```text
global_authorities =
    union(scopes(Blue), scopes(Red))
  = [orders:read, orders:write]

request /tenants/Blue/orders POST:
    tenant Blue is a member
    has global orders:write
    => ALLOW  # SAI
```

**Đúng:** chính sách phải kiểm tra **quyền dành riêng cho tenant của request**.

```text
allowed =
  tenant Blue in verifiedTenantGrants
  AND orders:write in verifiedTenantGrants[Blue].scopes
  AND object/action constraints satisfied

=> DENY
```

### 10.1. Vai trò tenant không nên tự biến thành authority toàn cục

Nếu `role=admin` ở Blue, không tạo `ROLE_ADMIN` global rồi dùng nó để truy cập tenant Red. Có hai hướng:

- **Tenant-bound token:** authority `ROLE_TENANT_ADMIN` chỉ có nghĩa trong context tenant đã được AS ràng buộc, và RS luôn đối chiếu route tenant.
- **Multi-tenant grants:** lưu entitlements trong cấu trúc `tenant -> permissions` đã xác minh, dùng một **authorization service** nhận tenant ID của operation làm đầu vào và chọn đúng bộ quyền.

Các quyền global thực sự (platform operator, SRE support) phải có contract riêng, audit bắt buộc và thường cần MFA/step-up/Just-In-Time access. Không suy “admin của một tenant” thành “admin hệ thống”.

### 10.2. Scope là capability, role là logic ánh xạ

AS có thể cấp `scope=orders:read`, còn `tenant_role=viewer` thể hiện membership. Cách mapping role → scope/permission là **hợp đồng cấp quyền**, không thuộc RFC 7662. Nếu role đổi trong database nhưng AT/cache chưa refresh, có thể tồn tại **stale authority window**; cần revocation/epoch hoặc kiểm tra dynamic entitlements cho thao tác nhạy cảm.

## 11. Thiết kế identifier tenant tránh nhầm lẫn

`tenant_id` nên là một identifier **ổn định, bất biến về ngữ nghĩa và có namespace rõ**, không phải tên hiển thị có thể đổi.

| Trường | Ví dụ | Sử dụng |
|---|---|---|
| `tenant_id` | `tenant-blue` | Phân quyền, foreign key, token metadata |
| `display_name` | `Blue Corporation` | Hiển thị UI, có thể thay đổi |
| `slug` | `blue-corp` | Đường dẫn thân thiện, cần resolve sang ID đáng tin |
| `tenant_region` | `ap-southeast` | Phân vùng dữ liệu theo chính sách |
| `issuer_id` | `primary-as` | Namespace nguồn identity |

### 11.1. Không so các biểu diễn chưa chuẩn hóa

Ví dụ `TENANT-BLUE` vs `tenant-blue`, Unicode normalization, khoảng trắng, số với zero đầu, URL encoding hoặc các dạng ID có thể gây sai phân quyền. Chọn một **canonical representation** do AS/tenant registry thống nhất. RS nên reject giá trị sai định dạng thay vì tự sửa chuỗi đầu vào có thể làm hai tenants bị nhập nhầm.

### 11.2. Slug không phải tenant identity

Nếu tenant Blue đổi slug từ `blue` sang `blue-enterprise`, token `tenant_id=tenant-blue` vẫn nên trỏ cùng tenant nếu contract sử dụng ID bất biến. Khi route nhận slug, resolve slug→ID bằng registry được phân quyền rồi đối chiếu verified tenant ID. **Không so theo tên tổ chức nhập tự do**.

### 11.3. Tenant ID không phải bí mật

Không dựa vào việc khó đoán tenant IDs làm authorization. Ngay cả UUID ngẫu nhiên bị đoán không ra cũng không cho phép bỏ kiểm tra membership/object. Tránh tiết lộ thông tin tenant không cần thiết trong errors/logs, nhưng **obscurity không thay access control**.

## 12. Spring Security: vị trí cần kiểm tra tenant

Trong Spring Boot Resource Server sử dụng opaque token:

```mermaid
flowchart TD
    A[HTTP Bearer Token] --> B[BearerTokenAuthenticationFilter]
    B --> C[OpaqueTokenAuthenticationProvider]
    C --> D[SpringOpaqueTokenIntrospector]
    D --> E[Authorization Server /introspect]
    E --> F{Trusted active token?}
    F -->|No| X[Authentication failure]
    F -->|Yes| G[Tenant-bound decorator]
    G --> H{aud/exp/tenant claims satisfy contract?}
    H -->|No| X
    H -->|Yes| I[Verified OAuth2AuthenticatedPrincipal]
    I --> J[Spring AuthorizationFilter / method security]
    J --> K[Tenant and object authorization]
    K --> L[Data access scoped by tenant]
```

**Ba tầng không nên đánh đồng:**

1. **Authentication/introspection:** xác minh token, lấy tenant metadata đáng tin.
2. **Route/method authorization:** kiểm tra scope/capability cho hành động cụ thể.
3. **Domain/data authorization:** đối chiếu requested tenant, object ownership, tenant membership rules và trạng thái nghiệp vụ.

Không nên nhét toàn bộ ACL của từng order vào introspection token; object state thay đổi theo thời gian và thuộc domain service. Ngược lại, cũng không nên để mọi controller tự parse raw Bearer token để lấy tenant.

## 13. Decorator `OpaqueTokenIntrospector` kiểm tra tenant-bound claims

Ví dụ sau sử dụng Spring Security 6.5+, Java 17. Orders API yêu cầu:

- AS thực sự xác minh token `active:true` qua verified delegate.
- Audience có identifier `https://api.example.test/orders`.
- `tenant_id` phải là String không rỗng với định dạng nội bộ đã thỏa thuận.
- `exp` bắt buộc, là `Instant` hoặc epoch seconds đã được typed converter chuẩn hóa; không được quá hạn.
- Subject phải tồn tại cho API **user-scoped** này.
- Không tự thêm authority hay nới scope; giữ authorities delegate đã xác minh.

```java
package com.example.orders.security;

import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.Objects;
import java.util.regex.Pattern;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class TenantBoundOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private static final Pattern TENANT_ID =
        Pattern.compile("[a-z][a-z0-9-]{2,63}");

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;
    private final Clock clock;

    public TenantBoundOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience,
            Clock clock) {
        this.delegate = Objects.requireNonNull(delegate);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // PHẢI xác minh với AS đáng tin; không tạo principal từ raw token.
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);

        Object aud = verified.getAttribute("aud");
        boolean rightAudience = expectedAudience.equals(aud)
            || (aud instanceof Collection<?> values
                && values.contains(expectedAudience));
        if (!rightAudience) {
            throw invalidToken();
        }

        Object tenantClaim = verified.getAttribute("tenant_id");
        if (!(tenantClaim instanceof String tenantId)
                || !TENANT_ID.matcher(tenantId).matches()) {
            throw invalidToken();
        }

        Object subjectClaim = verified.getAttribute("sub");
        if (!(subjectClaim instanceof String subject)
                || subject.isBlank()) {
            throw invalidToken();
        }

        Instant expiry = normalizeExpiry(verified.getAttribute("exp"));
        if (expiry == null || !expiry.isAfter(clock.instant())) {
            throw invalidToken();
        }

        // Metadata của delegate là nguồn tin đã xác minh.
        // Controller/service phải tiếp tục so tenantId với route/object.
        return verified;
    }

    private static Instant normalizeExpiry(Object raw) {
        if (raw instanceof Instant value) {
            return value;
        }
        if (raw instanceof Long seconds) {
            return safeEpochSecond(seconds);
        }
        if (raw instanceof Integer seconds) {
            return safeEpochSecond(seconds.longValue());
        }
        return null;
    }

    private static Instant safeEpochSecond(long seconds) {
        try {
            return Instant.ofEpochSecond(seconds);
        } catch (java.time.DateTimeException e) {
            return null;
        }
    }

    private static BadOpaqueTokenException invalidToken() {
        // Không tiết lộ tenant, raw token hoặc user ID trong exception.
        return new BadOpaqueTokenException("invalid_token");
    }
}
```

### 13.1. Những giả định trong code

- Regex `[a-z][a-z0-9-]{2,63}` là **quy ước nội bộ minh họa**; không phải cú pháp tenant ID của RFC. Nếu hệ sử dụng UUID hoặc case-sensitive ID khác, thay bằng validator phù hợp **mà không tự động gộp hai identifier khác nhau**.
- `exp` theo RFC 7662 không bắt buộc ở mọi AS, nhưng **Orders contract trong ví dụ bắt buộc**.
- Một số Spring claims converters có thể chuyển `exp` thành `Instant`; code nhận cả `Long`/`Integer`. Không tự diễn giải ISO string/epoch milliseconds như epoch seconds nếu AS contract không quy định.
- Ví dụ áp cho **user-based Orders API** yêu cầu `sub`. Với service token `client_credentials` có thể không có `sub`, cần policy/service-introspector khác dùng verified `client_id` và tenant authorization riêng.
- Decorator kiểm tra tenant tồn tại và đúng kiểu, **chưa xác minh nó bằng tenant ID trong HTTP request**. Bước đó nằm ở controller/domain authorization.
- Đừng thay `tenant_id` bằng default `public` hay một tenant duy nhất khi metadata không có hoặc sai type.

### 13.2. Vì sao không cấp `SCOPE_...` từ tenant role trong decorator?

Một `tenant_role=admin` không tự chứng minh `orders:write` nếu AS/authorization policy không xác định quan hệ đó. Nếu role-to-authority mapping được yêu cầu, phải theo allowlist, đúng tenant context, versioning và không tạo quyền global cho nhiều tenant. Mẫu trên **giữ nguyên `getAuthorities()` đã được delegate tạo**, tránh nâng quyền ngoài ý muốn.

### 13.3. Không bắt toàn bộ exception thành active=false

Khi delegate gặp HTTP 401 do RS client secret sai hoặc HTTP 429/503, **không được** catch rồi return principal có tenant mặc định. Error taxonomy cần phân biệt AS/token status với dependency failure và route-layer error; việc mapping HTTP 503 từ authentication filter phải được kiểm thử trên framework thực tế.

## 14. Spring Boot: cấu hình AS introspection và bean

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
}
```

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    orders-audience: https://api.example.test/orders
```

Đây là **credential introspection riêng của Resource Server** để gọi AS, không phải client credential của SPA/browser và không phải bearer AT của user. Lưu trong secret manager/runtime injection và áp quyền introspection tối thiểu.

```java
package com.example.orders.security;

import java.time.Clock;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class TenantIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector tenantIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
            @Value("${app.security.orders-audience}")
            String expectedAudience) {

        OpaqueTokenIntrospector trusted =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new TenantBoundOpaqueTokenIntrospector(
            trusted, expectedAudience, Clock.systemUTC());
    }
}
```

**Version note:** Builder `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` thuộc API Spring Security 6.5+; nếu dự án dùng Security 6.0–6.4, phải dùng constructor/builder tương thích phiên bản đó, không trộn JAR khác Spring Boot BOM. Custom bean `OpaqueTokenIntrospector` có thể thay auto-configured bean: **đừng bỏ bước gọi AS vì tưởng Spring tự thực hiện lần nữa**.

### 14.1. Đặt timeout/connection pool và xác minh TLS

Khi mọi request mang opaque AT có thể dẫn tới AS HTTP call, một RS multi-tenant dễ gặp `token spray` hoặc cache miss tăng đột biến. Cần:

- AS endpoint HTTPS cố định, certificate/hostname verification; không nhận URL AS tùy ý từ `tenant_id` do client khai.
- Connection/read timeout, per-request deadline và bounded HTTP connection pool.
- Rate limiting và bulkhead theo **trusted AS/RS caller**, không một Redis bucket mới cho mỗi raw AT.
- AS caller credentials riêng, TLS/mTLS nếu profile yêu cầu.
- Retry có budget/jitter cho transient AS error, không retry `active:false` hay RS client credential 401 mù quáng.
- Fail closed khi không có verified result còn hạn; không dùng tenant claim tự tạo lúc AS outage.

### 14.2. Cấu hình nhiều AS/tenant cần được review riêng

Một ứng dụng có thể hỗ trợ nhiều AS/issuers theo tenant, nhưng không dùng raw `tenant_id` hoặc `X-Issuer` từ client để ghép introspection URL. Phải có **trusted registry và routing context**; vấn đề này được phân tích kỹ ở mục nhiều issuer dưới đây.

## 15. SecurityFilterChain và method security

Route-level scope vẫn cần thiết ngay cả khi tenant metadata được kiểm tra:

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                    "/api/tenants/*/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST,
                    "/api/tenants/*/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

**Đây là cấu hình minh họa, chưa phải toàn bộ security policy của ứng dụng**: cần xét thêm các phương thức `PUT/PATCH/DELETE`, CSRF theo cookie/session threat model, CORS, error mapping, management endpoints và method/object permissions. `hasAuthority("SCOPE_orders:read")` không kiểm tra tenant từ URL.

### 15.1. Không dùng một matcher quá rộng

`requestMatchers("/api/**").authenticated()` chỉ yêu cầu principal đã được xác minh; nó không thay audience guard, scope/tenant/object checks. Ngược lại, để `anyRequest().permitAll()` chỉ nhằm tránh lỗi tenant sẽ mở nhầm private endpoints.

### 15.2. Route matcher không phải SQL row filter

Spring `AuthorizationFilter` có thể cho request đi tiếp vì đủ scope. Tuy nhiên việc đọc `order-123` phải được bảo vệ ở tầng dữ liệu. Các đường truy cập object bằng ID, search, export, batch và callback đều cần tenant-aware domain authorization, không chỉ controller của route chính.

## 16. Chặn truy cập chéo tenant tại controller và domain service

Ví dụ với token single-tenant có verified `tenant_id`:

```java
package com.example.orders.api;

import java.util.UUID;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/tenants/{tenantId}/orders")
public class OrderController {

    private final TenantOrderService orders;

    public OrderController(TenantOrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{orderId}")
    public OrderView getOrder(
            @PathVariable String tenantId,
            @PathVariable UUID orderId,
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {

        if (principal == null) {
            throw new AccessDeniedException("Not authenticated");
        }

        Object verifiedTenant = principal.getAttribute("tenant_id");
        if (!tenantId.equals(verifiedTenant)) {
            // Không nói tenant đúng hoặc membership tồn tại cho caller.
            throw new AccessDeniedException("Access denied");
        }

        return orders.readAuthorizedOrder(
            tenantId,
            orderId,
            principal.getAttribute("sub"));
    }
}
```

`OrderView` và `TenantOrderService` là các loại ứng dụng sẽ được định nghĩa theo domain thực; ví dụ controller cho thấy **vị trí so tenant route với verified tenant claim**. Spring `@AuthenticationPrincipal` với bearer Authentication hợp lệ thường trả `OAuth2AuthenticatedPrincipal`; với request anonymous cần xử lý null và không bypass.

### 16.1. Domain service phải query theo tenant và subject

Một thiết kế repository **không nên**:

```java
Order order = repository.findById(orderId).orElseThrow();
// Rồi trả DTO mà quên check order.tenantId / ownerId.
```

Thiết kế chặt hơn:

```java
Order order = repository
    .findByIdAndTenantIdAndOwnerSubjectId(
        orderId, verifiedTenantId, verifiedSubjectId)
    .orElseThrow(() -> new OrderNotFoundException());
```

Phương thức repository là **chữ ký gợi ý theo Spring Data naming convention**, phụ thuộc entity fields/index thật. Nếu tài nguyên dùng shared ownership/role-based access thay user owner trực tiếp, query/policy sẽ khác; invariant vẫn là **không tra cứu chỉ bằng global object ID rồi trả về trước khi kiểm tra tenant**.

### 16.2. Không dùng `principal.getName()` tùy tiện để thay issuer-qualified subject

Trong hệ một issuer, `sub` có thể đủ trong namespace đó; nhưng nếu có nhiều AS, cùng `sub=user-123` có thể chỉ hai danh tính khác nhau. Dùng **issuer + subject (+ tenant khi contract cần)** để đối chiếu owner, hoặc một mapping service identity đã được xác minh. Không lấy email làm khóa authorization ổn định.

### 16.3. 403 hay 404 khi sai tenant?

Tùy disclosure policy:

- **403 Forbidden** có thể phù hợp khi caller đã được xác thực nhưng không được phép.
- **404 Not Found** có thể phù hợp để không tiết lộ sự tồn tại của object tenant khác.

Chính sách phải **nhất quán**, kể cả timing/error details; không trả thông điệp “Order 123 thuộc tenant Red” cho người dùng Blue. Những status này là **API design**, không phải tất cả cases đều có cùng kết quả mặc định từ Spring.

## 17. Data access: tenant-scoped queries và Row-Level Security

Một ứng dụng có thể cô lập dữ liệu theo:

| Kiến trúc dữ liệu | Ví dụ | Nguy cơ chính |
|---|---|---|
| **Shared DB, shared schema** | Bảng `orders(tenant_id, id, ...)` | Quên `WHERE tenant_id = ?` hoặc join sai |
| **Shared DB, schema per tenant** | `blue.orders`, `red.orders` | Chọn schema từ untrusted input; connection pool state leak |
| **Database per tenant** | Separate databases | Dynamic connection routing sai tenant, secret/config rò rỉ |
| **Row-Level Security (RLS)** | DB policy lọc theo tenant context | Context leakage, privilege bypass, policy sai |
| **Sharded by tenant** | Tenant-to-shard registry | Wrong shard/replica, cross-region mix-up |

### 17.1. SQL query theo tenant

```sql
SELECT id, tenant_id, owner_subject_id, status
FROM orders
WHERE tenant_id = :verified_tenant_id
  AND id = :order_id
  AND owner_subject_id = :verified_subject_id;
```

Các tham số phải đi từ verified principal/domain context và **bind parameters**, không nối trực tiếp SQL từ request. Index thường cần tính đến `tenant_id` trong composite key/index, tùy workload.

### 17.2. PostgreSQL RLS làm lớp phòng thủ bổ sung

Mô hình minh họa:

```sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON orders
  USING (tenant_id = current_setting('app.tenant_id', true))
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
```

**Đây là một phần cấu hình, không đủ để copy vào production.** Phải bảo đảm application DB role **không có quyền bypass RLS** (ví dụ superuser hoặc `BYPASSRLS`), chính sách đối với table owner/`FORCE ROW LEVEL SECURITY`, hành vi khi setting không tồn tại, các bảng liên quan và tất cả command paths.

Đặt tenant context **trong transaction đúng vòng đời** thay vì session setting tồn tại qua connection pool:

```sql
BEGIN;
SELECT set_config('app.tenant_id', :verified_tenant_id, true);
SELECT * FROM orders WHERE id = :order_id;
COMMIT;
```

`set_config(..., true)` là **transaction-local** trong PostgreSQL. Lỗi đáng tránh là đặt tenant context bằng session-level state rồi trả connection về pool mà không dọn sạch: request tenant Red sau đó có thể thừa hưởng context Blue. Nên có integration test với connection pool reuse, rollback, async tasks và background jobs.

### 17.3. RLS không thay OAuth authorization

RLS có thể chặn row khác tenant, nhưng nếu token thiếu `orders:write` mà DB role được phép insert, database vẫn không biết OAuth scope nếu không có application-level guard. Kết hợp **scope + trusted tenant context + object policy + DB isolation**.

## 18. Membership bị thay đổi khi access token vẫn còn hạn

Giả sử AS cấp `AT_BLUE` với `scope=orders:write` lúc 10:00, expiration lúc 10:15. Đến 10:02, tenant admin xóa `user-123` khỏi Blue hoặc hạ role từ editor xuống viewer.

```text
10:00:00  AS checks membership: writer in Blue
10:00:01  AS issues AT_BLUE, exp=10:15
10:02:00  Tenant admin removes write permission
10:02:01  User sends AT_BLUE to Orders API
```

**Nếu AS introspection chỉ dựa vào token record lúc cấp**, `active:true` và `orders:write` có thể vẫn được trả cho tới khi token expired/revoked. Tenant membership không được cập nhật trong token một cách kỳ diệu vì backend database đổi.

### 18.1. Ba cách kiểm soát freshness

| Chiến lược | Cách hoạt động | Đánh đổi |
|---|---|---|
| **AT ngắn hạn** | Giảm khoảng user giữ quyền cũ | Không revoke ngay, tăng token issuance |
| **AS kiểm tra membership/grant state khi introspect** | Nếu membership bị revoke thì `active:false`/scope thu hẹp theo policy | Tốn DB/cache read, cần consistency |
| **Security epoch/grant version + invalidation** | Revoke hoặc tăng version khi đổi quyền, RS cache phải hết hiệu lực | Phức tạp multi-region/event delivery |
| **RS dynamic authorization lookup** | API kiểm tra ACL ở nguồn tenant tại thời điểm thao tác nhạy cảm | Thêm remote dependency và consistency |

Một hệ thống có thể kết hợp các cơ chế, ví dụ **AT ngắn + AS membership check + cache TTL thấp** cho thao tác đọc và **dynamic verification** cho transfer/refund/admin privilege.

### 18.2. Không tự gia hạn token vì AS đang bận

Nếu RS có cache `active:true` còn TTL theo chính sách, nó có thể tiếp tục phục vụ trong **revocation window đã chấp nhận**. Nhưng khi cache hết TTL và AS trả timeout/429/503, **không dùng cached membership/quyền cũ quá hạn** để cho phép thao tác. Đó là fail-open.

### 18.3. Mỗi tenant có thể có lifecycle riêng

Một user bị xóa khỏi Blue nhưng vẫn thuộc Red. Không mặc định revoke mọi token của Red nếu policy chỉ thu hồi Blue. Ngược lại, khi user/account bị compromised hoặc AS revoke cả grant family, mọi tenant-bound token liên quan có thể phải bị vô hiệu. **Phạm vi thu hồi là quyết định AS/security policy**, cần được ghi rõ và kiểm thử.

## 19. Introspection caching trong môi trường nhiều tenant

Caching giúp giảm AS latency/load nhưng dễ làm **quyền chéo tenant bị tái sử dụng** nếu cache key quá đơn giản.

### 19.1. Cache key có ranh giới tin cậy

```text
trusted_cache_namespace =
  AS_identity
  + RS_introspection_caller_identity
  + expected_resource_audience
  + parser_policy_version
  + HMAC_k("introspection:v1:" || raw_access_token)
```

Với token single-tenant, `tenant_id` trong principal/cache value **phải được xác minh từ AS**. Nếu chọn thêm tenant vào cache key, không dùng tenant header do client khai làm **bằng chứng** để lấy principal khác. Cache hit phải đi qua **tenant matching của request và object authorization** như cache miss.

### 19.2. Những thiết kế cache nguy hiểm

| Thiết kế | Sai ở đâu |
|---|---|
| Key chỉ bằng `sub` | Một user có nhiều tenant và tokens/quyền khác nhau |
| Key bằng `sub + currentTenantHeader` | Header không được xác thực và không định danh token state |
| Key bằng raw bearer AT | Credential leak qua Redis/logs/metrics |
| Key chỉ bằng SHA-256 token | Có thể lộ correlation; thiếu caller/issuer/resource context |
| Một principal global cho mọi RS | AS có thể trả metadata khác nhau theo RS caller |
| Positive cache vô thời hạn | Token revoked/membership changed vẫn được chấp nhận |
| Cache `tenant_grants` rồi union authorities toàn cục | Privilege escalation giữa tenants |
| Cache `active:false` quá lâu | Replica lag làm AT mới bị từ chối dài hơn cần thiết |

HMAC fingerprint cần key management/rotation và namespace; nó không tự cho phép bỏ quota, TTL hay authorization.

### 19.3. TTL và `exp`

```text
positive_cache_ttl =
  min(configured_max_ttl, max(0, token_exp - now))
```

RFC 7662 quy định nếu introspection response chứa `exp`, cache không được tồn tại **qua thời điểm token expiration**. Trong hệ tenant nhạy cảm, TTL còn bị giới hạn bởi **tenant membership freshness SLO** và policy phiên/quyền.

Ví dụ:

| AT còn hạn | Policy TTL | TTL tối đa hợp lệ |
|---|---|---|
| 10 phút | 5 giây | 5 giây |
| 2 giây | 5 giây | 2 giây |
| Hết hạn | 5 giây | 0 giây |
| 10 phút nhưng membership freshness ≤1 giây | 5 giây | Không vượt 1 giây nếu policy yêu cầu |

**Những con số trên chỉ minh họa**. Nếu AS không trả `exp`, RS nên có contract rõ cho expiration và không cache vĩnh viễn.

### 19.4. AS có thể giới hạn metadata theo tenant/RS caller

Một AS có thể trả `active:false` nếu `orders-rs` không được phép introspect token, hoặc chỉ trả một tập claims đã giảm thiểu. **Không dùng cache của Payments trong Orders** hoặc response của tenant Blue để suy membership tenant Red. Nếu AS phân quyền metadata theo introspection caller, **caller identity là một phần context cache**.

### 19.5. Positive cache có đúng token nhưng sai policy version

Khi policy đổi từ `viewer`→`read-only` hoặc đổi định nghĩa `orders:export`, một cached principal cũ có thể không còn phù hợp. Sử dụng policy version/invalidation hoặc TTL phù hợp; rollout nhiều pods cần xử lý version coexistence. **Không cache Spring `Authentication` dài hạn kèm raw token/PII chỉ vì nó tiện cho code.**

## 20. Multi-issuer: tenant nào thuộc Authorization Server nào?

Nền tảng có thể dùng:

```text
AS A: https://auth.company-a.example.test
  Tenant Blue
  User sub = 123

AS B: https://auth.company-b.example.test
  Tenant Red
  User sub = 123
```

Hai `sub=123` khác nhau; hai người dùng **không trở thành một**. Một tenant ID `blue` của AS A cũng không được tự xem là cùng tenant `blue` của AS B nếu registry không nói vậy.

### 20.1. Không chọn endpoint introspection bằng header chưa xác thực

Sai:

```http
GET /api/tenants/blue/orders HTTP/1.1
Authorization: Bearer <OPAQUE_AT>
X-Issuer: https://attacker.example.test/introspect
```

Nếu RS gửi **raw AT** đến URL client khai, đó là **SSRF và token exfiltration**. Opaque token không chứa issuer metadata có thể tự parse an toàn trước verification. Chỉ gọi **allowlisted AS/issuer registry** theo tenant routing đã được hạ tầng xác thực, hoặc central AS/broker tin cậy.

### 20.2. Các mô hình định tuyến an toàn hơn

1. **Một central AS/broker:** RS chỉ introspect tại một endpoint được cấu hình; AS/broker tự xử lý issuer/tenant theo dữ liệu tin cậy.
2. **Tenant-bound hostname/route cấu hình trước:** Gateway kiểm soát host, mTLS/tenant mapping để chọn AS của tenant; RS kiểm tra token metadata sau đó.
3. **Nhiều AS được allowlist tường minh:** RS có logic chọn endpoint dựa trên trusted routing context; nếu thử nhiều issuer, cần giới hạn attempts/quota và rủi ro token disclosure/tracking giữa issuers.

**Không suy một issuer bằng cách giải mã base64 raw opaque token** hoặc nhìn tiền tố client tự đặt khi AS chưa công nhận token; nếu token có structured routing prefix thì đó phải là **AS-defined authenticated contract**, không mở URL tùy ý.

### 20.3. Identity key nên có namespace

```text
principal_key = trusted_issuer_id + ":" + subject_id
tenant_key    = trusted_issuer_id + ":" + tenant_id
```

Đây là một mô hình định danh dữ liệu; separator/encoding thực tế cần tránh collision nếu identifier chứa dấu phân tách. Tốt hơn dùng cột tách biệt hoặc internal canonical UUID mapping, không nối chuỗi thiếu escaping. Tenant-specific object permissions vẫn phải kiểm tra ở domain layer.

## 21. Resource Server credential và quyền đọc tenant metadata

Một Orders RS dùng chung nhiều tenant có thể có **một introspection client identity** với AS; điều đó **không đồng nghĩa** nó được introspect mọi token/tenant không giới hạn. AS cần chính sách caller:

- Caller `orders-rs` chỉ được introspect những access token mà nó có thẩm quyền phục vụ.
- AS không trả PII/tenant grants không cần thiết cho Orders.
- Caller `payments-rs` có metadata policy khác Orders.
- AS có per-caller/global rate limiting, audit và ability revoke secret riêng.
- Credential được giữ trong secret manager, không chia sẻ với browser/mobile.
- Nếu tenant cần isolation mạnh hơn, AS có thể dùng per-tenant RS caller/endpoint theo topology hợp đồng.

### 21.1. Introspection client ID không phải tenant ID

`client_id=orders-rs` ở HTTP Basic gửi đến AS là **caller RS**, còn `client_id` trong token metadata thường định danh OAuth client đã xin AT (ví dụ `storefront-spa`). Không nhầm hai giá trị, cũng không coi service caller Orders có quyền tất cả tenant vì nó sử dụng một technical credential hợp lệ.

### 21.2. Credential bị lộ ảnh hưởng nhiều tenant

Nếu AS introspection caller secret có quyền rộng và bị lộ, attacker có thể hỏi metadata của nhiều tenant/token nếu có raw AT. Biện pháp: caller authorization tối thiểu, sender-constrained caller auth (mTLS khi phù hợp), audit, throttling, rotation riêng và thiết kế revoke credential không vô hiệu toàn bộ user token không cần thiết.

## 22. Gateway và tenant headers: ranh giới giả mạo

Hệ thống B2B thường có ingress proxy hoặc API Gateway bổ sung:

```http
X-Tenant-ID: tenant-blue
X-User-ID: user-123
X-Verified-Scope: orders:read
```

**Nếu các header được nhận trực tiếp từ Internet thì chúng là dữ liệu do client tự khai**, không đáng tin. Một Gateway có thể tạo trusted identity context cho backend nếu tất cả điều kiện đúng:

1. Gateway xác minh token/tenant binding từ nguồn tin cậy.
2. Gateway **xóa/ghi đè** headers do client cung cấp trước khi thêm trusted context.
3. Backend **không có đường bypass** hoặc luôn xác minh mTLS/signed assertion của Gateway.
4. Claims được truyền có **integrity protection**, audience/expiry và replay protections khi thiết kế đòi hỏi.
5. Backend vẫn thực hiện **object authorization** và không chỉ nhìn “authenticated”.

### 22.1. Gateway xác thực không tự thay quyền của database

Gateway có thể quyết định `user-123` có `orders:read` trong Blue, nhưng nó không phải nguồn về `order-123` hiện đang thuộc tenant nào. Nếu dữ liệu di chuyển giữa tenants, backend phải đánh giá quyền trên trạng thái object hiện tại trong transaction.

### 22.2. Không dùng Host/subdomain làm quyền duy nhất

`blue.example.test` có thể giúp **route tenant**, nhưng vẫn cần đối chiếu verified token/grant và object tenant. Proxy phải quản lý `Host`, `Forwarded`/`X-Forwarded-Host` đáng tin, canonical URL và route rewrites để tránh attacker ép backend chọn tenant sai.

## 23. DPoP/mTLS: ràng buộc người trình bày token

Một opaque access token bearer bị lộ có thể được replay tại cùng audience/tenant cho đến khi AS revoke/expiry. **Tenant binding giảm phạm vi dữ liệu nhưng không loại bỏ replay trong cùng tenant**.

### 23.1. DPoP (RFC 9449)

AS có thể trả metadata:

```json
{
  "active": true,
  "tenant_id": "tenant-blue",
  "aud": "https://api.example.test/orders",
  "cnf": {"jkt": "<JWK-THUMBPRINT>"}
}
```

**`cnf.jkt` không đủ**. RS phải xác minh proof theo request (signature/key, `htm`, `htu`, `iat`, `jti` chống replay, `ath` và nonce nếu profile yêu cầu) và so key thumbprint. `Authorization: DPoP ...` không được tự coi như `Bearer` nếu không có đúng DPoP integration.

### 23.2. mTLS certificate-bound AT (RFC 8705)

AS có thể cấp AT ràng buộc certificate với `cnf["x5t#S256"]`. RS phải xác minh **client certificate thực tế** và thumbprint/transport identity. Nếu TLS kết thúc ở gateway, cần trust contract cho certificate context; **không tin `X-Client-Cert` do client tự khai**.

### 23.3. Chống nhầm lẫn giữa tenant binding và sender binding

`tenant_id` ràng buộc **phạm vi ủy quyền dữ liệu**; `cnf` ràng buộc **bằng chứng possession của token**. Chúng độc lập:

```text
allow =
  active AND audience_correct
  AND tenant_grant_valid
  AND scope_correct
  AND sender_binding_satisfied_if_required
  AND object_authorization_passes
```

Không hạ cấp sender-constrained AT thành bearer thuần khi DPoP proof/mTLS certificate bị thiếu.

## 24. Tenant context qua asynchronous jobs và message queues

Một request hợp lệ của Blue có thể tạo job:

```text
Client (Blue) -> Orders API -> event "GenerateInvoice"
                              -> worker -> Billing service
```

**Không nên để worker tin trường `tenant_id` trong một message tùy ý do bên thứ ba có thể publish.** Thiết kế:

- Chỉ trusted producer được tạo event/action qua mTLS/service identity, authorization và message integrity.
- Payload có **tenant ID, object ID, initiating actor ID và policy/audit context** theo schema/version đáng tin.
- Worker resolve tenant/object state và kiểm tra quyền tại thời điểm xử lý nếu hành động nhạy cảm.
- Dùng **service token** hoặc delegated token cho downstream resource, không gửi raw user AT đến queue/log.
- Có idempotency key, dead-letter retry policy và tenant-aware isolation cho message consumption.
- Tenant context trong thread-local/reactive context được tạo và dọn đúng scope mỗi job; tránh “tenant bleed” khi thread/connection tái sử dụng.

### 24.1. Không serialize nguyên `SecurityContext` sang queue

Spring `SecurityContext`/`BearerTokenAuthentication` có thể chứa raw token và claims. Đưa nguyên object vào Kafka/Rabbit/Redis stream tạo rủi ro credential leak, replay và stale privileges. Thay bằng **minimum secure event context** và service-authenticated reauthorization khi cần.

### 24.2. Reports/exports đặc biệt nguy hiểm

Một job “Export all invoices” chạy lâu hơn AT lifetime. Nếu worker giữ tenant context từ user token cũ mà không xác minh quyền export và trạng thái job, có thể xuất dữ liệu sai tenant. Cần lưu authorization decision/audit tại enqueue, theo policy thực hiện **reauthorization** khi execute, kiểm tra tenant filter ở mọi query và ký/giới hạn tải xuống kết quả.

## 25. Privacy: tenant metadata không phải dữ liệu công khai mặc định

Introspection response có thể chứa `tenant_id`, tenant membership, business role, user identifier, permissions và account/security context. Dù tenant ID không phải secret như AT, nó có thể **tiết lộ khách hàng/tổ chức nào dùng hệ thống**.

| Dữ liệu | Rủi ro khi lộ | Giảm thiểu |
|---|---|---|
| Raw opaque AT | Replay bearer credential | Không log, không đưa URL/queue/caches không an toàn |
| AS introspection client secret | Caller compromise, metadata oracle | Secret manager, mTLS khi phù hợp, rotate/audit |
| `tenant_id` | Tiết lộ tổ chức và correlation | Không trả cho caller không có quyền, retention controls |
| `tenant_grants`/roles | Lộ cấu trúc ủy quyền giữa tổ chức | Minimize metadata per RS |
| `sub`/email | PII hoặc identity correlation | Namespace rõ, không đưa metric label |
| Full principal JSON | Lộ claims/permissions và token context | Never serialize raw Authentication vào public API |
| Token HMAC fingerprint | Có thể dùng correlation | Key management, quyền truy cập, retention |

### 25.1. Không phản chiếu introspection response

Sai:

```java
@GetMapping("/debug/me")
Object me(@AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    return principal.getAttributes();
}
```

Đoạn code trên có thể trả cả `tenant_grants`, `client_id`, policy version, `cnf` và extension PII. Public API nên có **DTO tối thiểu theo quyền**, ví dụ tên tenant được phép hiển thị và capability đã được policy lọc; không trả raw metadata vì “đã authenticated”.

### 25.2. Audit phải có cả tenant và actor đúng namespace

Một event an toàn có thể chứa tenant **internal canonical ID** hoặc pseudonym được kiểm soát, actor ID đã xác minh, action, resource, time, decision và request ID. Kiểm soát quyền đọc logs theo tenant/operator, tránh tenant A đọc audit của tenant B. Đừng lấy IP hoặc user-agent làm principal identity.

## 26. Một bộ authorization policy riêng cho token có nhiều tenant grants

Nếu AS cấp danh sách `tenant_grants`, không nên chuyển mọi quyền thành `SCOPE_orders:write` global. Một policy dùng từng tenant có thể kiểm tra cấu trúc:

```java
package com.example.orders.security;

import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public final class TenantGrantAuthorizer {

    private static final int MAX_TENANTS = 100;
    private static final int MAX_SCOPES_PER_TENANT = 32;

    public void requirePermission(
            OAuth2AuthenticatedPrincipal verifiedPrincipal,
            String requestedTenant,
            String requiredScope) {

        // verifiedPrincipal PHẢI đến từ AS introspection thành công
        // (hoặc trusted principal mapping tương đương).
        if (verifiedPrincipal == null) {
            throw denied();
        }

        Object rawGrants = verifiedPrincipal.getAttribute("tenant_grants");
        if (!(rawGrants instanceof List<?> grants)
                || grants.size() > MAX_TENANTS) {
            throw denied();
        }

        Set<String> seenTenantIds = new HashSet<>();
        boolean allowed = false;
        for (Object rawGrant : grants) {
            if (!(rawGrant instanceof Map<?, ?> grant)) {
                throw denied();
            }
            Object id = grant.get("tenant_id");
            Object rawScopes = grant.get("scopes");
            if (!(id instanceof String tenantId) || tenantId.isBlank()
                    || !seenTenantIds.add(tenantId)) {
                throw denied();
            }
            if (!(rawScopes instanceof List<?> scopes)
                    || scopes.size() > MAX_SCOPES_PER_TENANT) {
                throw denied();
            }
            for (Object scope : scopes) {
                if (!(scope instanceof String value) || value.isBlank()) {
                    throw denied();
                }
            }

            if (tenantId.equals(requestedTenant)
                    && scopes.contains(requiredScope)) {
                allowed = true;
            }
        }
        if (!allowed) {
            throw denied();
        }
    }

    private static AccessDeniedException denied() {
        return new AccessDeniedException("Access denied");
    }
}
```

### 26.1. Điều code bảo vệ

- **Không union scopes** giữa Blue và Red.
- Không dùng quyền từ tenant A để truy cập tenant B.
- Danh sách bất thường/sai type/duplicate tenant ID bị từ chối, tránh parser ambiguity.
- Không tự nhận authority cho tenant chưa có trong token.
- Có giới hạn **số tenant và số scopes** để giảm response-based memory/CPU abuse.
- Yêu cầu caller truyền `requestedTenant` được resolve/canonicalize từ request và **đối chiếu với trusted registry/object policy**.

**Điều code chưa tự thực hiện:** xác minh `active`, issuer, audience, `exp`, sender binding hoặc object ownership. Nó nhận **verified principal từ trusted introspector**. Nếu dùng token multi-tenant trong Spring Security, route authorization cần gọi policy này theo tenant và operation; không dựa duy nhất vào global `hasAuthority("SCOPE_orders:write")` vì nó mất ngữ cảnh tenant.

### 26.2. Không biến quyền multi-tenant thành tùy chọn fail-open

Nếu `tenant_grants` thiếu hoặc sai schema, không tự hiểu “được quyền tất cả tenant” hay “chỉ cần `SCOPE_orders:read` global”. Hệ thống có thể hỗ trợ **hai token profiles** single-tenant và multi-tenant, nhưng phải phân biệt bởi **AS-issued verified profile/version**, không đoán dựa trên field nào tình cờ có mặt.

### 26.3. Tránh cấp quyền theo `role` không được quy định

`role=owner` của Blue có thể cho phép mọi operation tại Blue, nhưng không có nghĩa `orders:refund` hay `payments:charge` nếu các scope/resource thuộc miền khác. Một role mapping table phải rõ **issuer, tenant, resource, action, version** và có test cho privilege escalation.

## 27. Tình huống thực tế 1: đổi tenant header khi có AT Blue

**Bối cảnh:** API nhận:

```http
GET /api/tenants/tenant-red/orders/987 HTTP/1.1
Authorization: Bearer AT_BLUE
X-Tenant-ID: tenant-red
```

AS introspection:

```json
{
  "active": true,
  "sub": "user-123",
  "tenant_id": "tenant-blue",
  "scope": "orders:read",
  "aud": "https://api.example.test/orders",
  "exp": 1893456000
}
```

Nếu controller lấy tenant từ `X-Tenant-ID` và query `orderId=987` không lọc tenant, user Blue có thể xem dữ liệu Red (**Broken Object Level Authorization/BOLA hoặc IDOR**).

**Hướng đúng:**

1. RS xác minh AT qua trusted introspection.
2. Route tenant được canonicalize theo tenant registry và **phải bằng verified `tenant_id`**.
3. Business query chứa `tenant_id` và object ownership (hoặc policy tương đương).
4. Nếu mismatch, **deny trước khi đọc dữ liệu**; không trả owner/tenant thật trong lỗi.
5. Test cả `GET`, `POST`, export/search/batch/callback, không chỉ endpoint chính.

## 28. Tình huống thực tế 2: admin Blue dùng nhầm quyền ở Red

Token multi-tenant:

```json
{
  "active": true,
  "sub": "user-123",
  "tenant_grants": [
    {"tenant_id": "tenant-blue", "scopes": ["orders:read","orders:write"]},
    {"tenant_id": "tenant-red", "scopes": ["orders:read"]}
  ],
  "aud": "https://api.example.test/orders"
}
```

Sai:

```text
allScopes = union all tenant_grants.scopes
hasAuthority("SCOPE_orders:write") == true
POST /tenants/tenant-red/orders => ALLOW  // cross-tenant elevation
```

Đúng: `TenantGrantAuthorizer.requirePermission(principal, "tenant-red", "orders:write")` phải **từ chối**. Đây là lý do AS profile multi-tenant cần giữ **mapping scope per tenant**, không flatten global role/scope. Nên tránh token rộng nếu không có nhu cầu rõ ràng.

## 29. Tình huống thực tế 3: user bị xóa khỏi tenant nhưng token vẫn active

```text
10:00  AS issues AT_BLUE, exp 10:20, scope orders:write
10:03  Tenant admin revokes user's membership in Blue
10:04  RS cache has active=true, TTL 60 seconds
10:04  User tries POST /tenants/Blue/orders
```

Nếu policy yêu cầu revoke-to-denial trong 5 giây, **TTL 60 giây không tương thích** trừ khi có reliable invalidation và mọi AS replicas đều thấy revocation. Những biện pháp:

- AS introspection phải xét membership/grant state mới nhất theo consistency contract.
- Cache TTL dương ≤ freshness budget, không vượt `exp`.
- Revoke grant/AT hoặc tăng membership/security epoch khi cần.
- Truyền invalidation đáng tin tới RS caches; định nghĩa recovery nếu event bị mất.
- Với high-risk operation, kiểm tra entitlement trực tiếp theo policy/transaction.
- Đo **revocation-to-denial** trên mọi RS instances, không chỉ AS DB.

**Không kéo dài cache đã hết hạn chỉ vì AS timeout.** Lỗi dependency không cấp quyền.

## 30. Tình huống thực tế 4: connection pool tái sử dụng tenant DB context

Ứng dụng dùng PostgreSQL RLS, nhưng set tenant session-level:

```sql
SET app.tenant_id = 'tenant-blue';
-- Sau request, connection trả về pool.
-- Request sau dùng lại connection mà không set tenant đúng:
SELECT * FROM orders;
```

Nếu session variable còn Blue, request tenant Red có thể bị áp policy Blue. Khi query còn các lỗ hổng khác, dữ liệu bị lộ hoặc bị ghi nhầm tenant.

**Phương án an toàn:** dùng context theo **transaction** qua `SET LOCAL`/`set_config(..., true)` theo trusted tenant; bắt buộc transaction boundary và reset/connection hygiene. Test pool reuse, exception, rollback, async context, data-source routing, table owner RLS bypass và backup/admin code paths.

RLS còn phải có **`WITH CHECK`** cho insert/update để không ghi row của tenant khác, không chỉ `USING` để lọc SELECT.

## 31. Tình huống thực tế 5: tenant switch race trong SPA

Người dùng mở hai tab:

```text
Tab A selects Blue, intends GET /tenants/Blue/orders
Tab B selects Red, refreshes global browser token storage to AT_RED
Tab A interceptor reads the "current" global token -> sends AT_RED
```

Khi RS kiểm tra tenant đúng, request Tab A sẽ bị **từ chối**; đó là hành vi bảo mật cần có. Client nên:

- Lưu token theo tenant + audience + account/session key, không theo một biến global đơn giản.
- Gắn token đúng resource vào từng request bất biến, tránh callback/race.
- Hủy hoặc bỏ qua response cũ khi UI chuyển tenant.
- Phân vùng React Query/SWR cache, Redux state, IndexedDB/offline data theo tenant.
- Xóa per-tenant token/cached data khi logout/revoke hoặc membership đổi.
- Không “chữa 403” bằng cách retry cùng request với token tenant khác.

## 32. Tình huống thực tế 6: background export gửi file nhầm khách hàng

Một job `ExportInvoices` được tạo dưới tenant Blue, rồi hệ thống chuyển task sang worker chạy chung Blue/Red. Event thiếu tenant ID tin cậy; worker truy vấn:

```sql
SELECT * FROM invoices WHERE created_at >= :from;
```

Thay vì:

```sql
SELECT * FROM invoices
WHERE tenant_id = :verified_tenant
  AND created_at >= :from;
```

File xuất có thể chứa hóa đơn toàn hệ, dù user ban đầu có AT Blue hợp lệ.

**Cách bảo vệ:** event schema có verified tenant/actor/source, service-authenticated producer, tenant-scoped query/RLS, signed/expiring download links theo tenant, audit và reauthorization theo policy khi job chạy. Không đưa raw AT vào queue để worker dùng sau khi token hết hạn.

## 33. Tình huống thực tế 7: chọn issuer bằng `X-Issuer` gây SSRF

Một RS được thiết kế hỗ trợ nhiều AS và đọc:

```http
Authorization: Bearer SECRET_AT
X-Issuer: https://attacker.example.test/introspection
```

Nếu RS gửi form `token=SECRET_AT` đến URL attacker cung cấp, bearer secret bị lộ. **Không gửi opaque token tới AS endpoint tự do từ client**. Dùng allowlisted issuer/tenant registry, trusted host routing và validate metadata sau introspection. Hạn chế cross-AS probes và không log raw Bearer token.

## 34. Tình huống thực tế 8: AS 429 và service tự gán tenant mặc định

Code nguy hiểm:

```java
try {
    return trusted.introspect(token);
} catch (Exception e) {
    return principalForTenant("default"); // FAIL-OPEN
}
```

Khi AS quá tải, **tất cả tokens chưa xác minh** có thể được gán tenant default và đi vào API. Phải **fail closed**, phân loại `AS_RATE_LIMITED`/`AS_UNAVAILABLE` riêng với `invalid_token`, áp bounded retry/circuit breaker và tránh use stale cache quá TTL. Không báo “token user đã revoke” chỉ vì RS caller bị AS từ chối HTTP 401.

## 35. Kiểm thử unit cho decorator tenant-bound

Khi parser/validator dựa trên verified introspector, test unit có thể dùng fake principal **chỉ để kiểm tra policy code**.

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class TenantBoundOpaqueTokenIntrospectorTest {

    private static final Clock CLOCK = Clock.fixed(
        Instant.parse("2030-01-01T00:00:00Z"), ZoneOffset.UTC);
    private static final String AUD = "https://api.example.test/orders";

    private static OAuth2AuthenticatedPrincipal principal(
            String tenant, String audience, Instant expiry) {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "user-123",
            Map.of(
                "sub", "user-123",
                "tenant_id", tenant,
                "aud", List.of(audience),
                "exp", expiry),
            List.of());
    }

    @Test
    void acceptsVerifiedTenantAndOrdersAudience() {
        OpaqueTokenIntrospector fakeVerified = token ->
            principal("tenant-blue", AUD,
                Instant.parse("2030-01-01T00:01:00Z"));
        var guard = new TenantBoundOpaqueTokenIntrospector(
            fakeVerified, AUD, CLOCK);
        assertDoesNotThrow(() -> guard.introspect("FAKE_AT"));
    }

    @Test
    void rejectsWrongAudienceAlthoughTenantExists() {
        OpaqueTokenIntrospector fakeVerified = token ->
            principal("tenant-blue", "https://api.example.test/payments",
                Instant.parse("2030-01-01T00:01:00Z"));
        var guard = new TenantBoundOpaqueTokenIntrospector(
            fakeVerified, AUD, CLOCK);
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("FAKE_AT"));
    }

    @Test
    void rejectsExpirationExactlyAtNow() {
        OpaqueTokenIntrospector fakeVerified = token ->
            principal("tenant-blue", AUD, CLOCK.instant());
        var guard = new TenantBoundOpaqueTokenIntrospector(
            fakeVerified, AUD, CLOCK);
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("FAKE_AT"));
    }
}
```

**Test chỉ kiểm tra decorator.** `fakeVerified` không gọi AS, không chứng minh token active, TLS/RS caller secret đúng hay introspection response RFC 7662 hợp lệ. Bổ sung test wrong/missing `tenant_id`, wrong type, blank, invalid regex, `exp` missing/overflow, `aud` collection/string, duplicate audience behavior và delegate ném exception.

### 35.1. Test policy token multi-tenant

```java
@Test
void blueWriteDoesNotGrantRedWrite() {
    var principal = new DefaultOAuth2AuthenticatedPrincipal(
        "user-123",
        Map.of("tenant_grants", List.of(
            Map.of("tenant_id", "tenant-blue",
                   "scopes", List.of("orders:read", "orders:write")),
            Map.of("tenant_id", "tenant-red",
                   "scopes", List.of("orders:read")))),
        List.of());

    var authorizer = new TenantGrantAuthorizer();
    assertThrows(AccessDeniedException.class,
        () -> authorizer.requirePermission(
            principal, "tenant-red", "orders:write"));
    assertDoesNotThrow(() -> authorizer.requirePermission(
        principal, "tenant-blue", "orders:write"));
}
```

Đây là **method minh họa** đặt trong class JUnit có các imports `Map`, `List`, `DefaultOAuth2AuthenticatedPrincipal`, `AccessDeniedException` và JUnit assertions tương ứng. **Không ghép nó vào class test single-tenant như một profile trộn** nếu production chỉ nhận `tenant_id`; cần test contract version rõ.

### 35.2. Test duplicate/malformed grants

Không chỉ test hai tenant Blue/Red đúng kiểu; thêm:

- `tenant_grants` thiếu, null hoặc map thay list.
- Một item thiếu `tenant_id`.
- Hai items trùng `tenant_id` nhưng có quyền khác nhau.
- `scopes` chứa số hoặc object thay String.
- `tenant_id` giống nhau sau normalization nhưng raw khác nhau.
- Tenant count vượt giới hạn; scope count hoặc string length vượt hạn.
- `tenant_id` đúng nhưng `aud` sai API.
- Role/global scope xuất hiện nhưng permission của requested tenant thiếu.

Mục tiêu là chứng minh **parser không nhập nhằng và không fail-open**.

## 36. HTTP integration test với Authorization Server stub

Unit test ở mục trước chưa chứng minh:

- Resource Server có thật sự gọi AS qua HTTP hay không.
- Credential của **RS caller** có đúng và được AS cho phép introspection không.
- AS trả `active:false`/`429`/`401` thì Spring Security filter/provider xử lý thế nào.
- Token được AS xác minh có `tenant_id` đúng kiểu và principal đi vào controller với scope/audience đúng không.

Để kiểm chứng, dùng **WireMock, MockWebServer hoặc AS test stub**; giữ Spring Boot `SecurityFilterChain`, `OpaqueTokenAuthenticationProvider` và HTTP `SpringOpaqueTokenIntrospector` thật, chỉ thay **AS endpoint bằng stub**.

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP Integration Test
    participant R as Orders Resource Server
    participant I as Real Spring Opaque Introspector
    participant A as Mock Authorization Server
    participant D as Test Order Store
    T->>R: GET /tenants/blue/orders/123 + Bearer FAKE_BLUE_AT
    R->>I: introspect(FAKE_BLUE_AT)
    I->>A: POST /introspect + RS test credential
    A-->>I: HTTP 200 active=true, tenant_id=blue, aud=orders, scope=orders:read
    I-->>R: Verified principal
    R->>D: Query order 123 + tenant Blue + authorized owner
    D-->>R: Order if policy passes
    R-->>T: 200 only with correct tenant and object
```

### 36.1. Stub các kết quả bắt buộc

| AS response / tình huống | RS expectation |
|---|---|
| HTTP 200 `active:true`, tenant Blue, aud Orders, scope read | Chỉ cho đọc Blue khi owner/object policy đạt |
| HTTP 200 `active:false` | Không tạo principal, private controller không chạy |
| HTTP 200 thiếu `tenant_id` | Tenant-bound decorator từ chối |
| HTTP 200 `tenant_id` là array/map/number | Từ chối sai type |
| HTTP 200 `tenant_id=red` khi URL Blue | Tenant authorization từ chối |
| HTTP 200 `aud=payments` | Audience decorator từ chối dù tenant Blue đúng |
| HTTP 200 `exp` bằng thời điểm hiện tại | Từ chối token hết hạn |
| HTTP 200 `scope=orders:read` nhưng POST | Từ chối thiếu `orders:write` |
| HTTP 401 từ AS | Báo RS caller credential failure, không quy thành user token revoke |
| HTTP 429 từ AS | Không tạo principal, dependency-busy policy |
| HTTP 5xx / timeout | Fail closed, không serve stale |
| Malformed JSON hoặc `active:"true"` | Không tự ép thành verified principal |
| AS URL bị client cung cấp | Không gửi raw AT đến URL ngoài allowlist |
| Hai tokens Blue/Red cùng `sub` | Không gộp tenant authorization/cache |

### 36.2. Phân biệt test helper và HTTP introspection thật

Trong `spring-security-test`, `MockMvcRequestPostProcessors.opaqueToken()` cho phép dựng authenticated principal để test route authorization. **Helper này không chứng minh AS đã được gọi**; một request dùng `.with(opaqueToken())` có thể bỏ qua custom audience/tenant introspector.

Vì vậy phải có hai nhóm test:

1. **Authorization unit/MVC:** test controller/service nhận principal đã được xác minh, route tenant khớp/sai, owner/object đúng/sai.
2. **HTTP integration:** gửi Bearer token giả qua thật filter chain, mock AS trả response và assert outbound `POST /introspect`, RS client authentication, parser/validator và HTTP error mapping.

### 36.3. Không chỉ assert status

Nếu test sai tenant nhận HTTP 403, vẫn cần kiểm tra **business method không chạy và không có data mutation**. Một controller có thể thực hiện lệnh ghi trước rồi handler ném `AccessDeniedException` sau đó — response 403 không chứng minh data-safe. Dùng spy/repository fixture và transaction assertions để kiểm tra điều này.

## 37. Kiểm thử chéo tenant tại API và database

### 37.1. Ma trận Blue/Red

```text
AT_BLUE:
  verified tenant_id = tenant-blue
  scope = orders:read

AT_RED:
  verified tenant_id = tenant-red
  scope = orders:read

Fixtures:
  order-123 belongs tenant-blue, owner user-123
  order-987 belongs tenant-red,  owner user-123

With AT_BLUE:
  GET /tenants/tenant-blue/orders/order-123 => allowed by policy
  GET /tenants/tenant-red/orders/order-987  => denied

With AT_RED:
  GET /tenants/tenant-red/orders/order-987  => allowed by policy
  GET /tenants/tenant-blue/orders/order-123 => denied
```

**Cùng subject `user-123` ở hai tenants không thay đổi kết quả.** Subject identity có thể giống nhau nhưng **tenant-grant context của token** khác.

### 37.2. Test object ID cross-tenant

Gửi token Blue và URL Blue nhưng `orderId` thực sự thuộc Red:

```text
AT_BLUE + /tenants/tenant-blue/orders/order-987
  tenant route = blue, verified tenant = blue
  actual order 987 tenant = red
  => NOT FOUND / FORBIDDEN by disclosure policy
```

Kiểm thử này quan trọng vì một ứng dụng chỉ so route tenant với token tenant vẫn có thể **BOLA** nếu repository tìm `id` toàn cục mà không lọc `tenant_id`.

### 37.3. Cross-tenant write test

POST/PUT/PATCH/DELETE/exports/bulk APIs phải bảo đảm:

- Không update/delete row của tenant khác.
- Không gắn `tenant_id` của client body để chuyển object giữa tenants trái phép.
- Không write cross-tenant foreign key, reference, attachment hoặc notification.
- SQL transaction/ORM hooks có tenant context đúng.
- Audit ghi actor/tenant thực và không ghi sai tenant khi rollback.

### 37.4. Test PostgreSQL RLS/connection pool reuse

```text
Transaction 1: set tenant=blue, read blue rows, commit
Transaction 2: reuse same DB connection, set tenant=red
               ensure only red rows visible
Transaction 3: missing tenant context -> no sensitive rows visible
Transaction 4: rollback after error -> no tenant context leakage
Transaction 5: INSERT/UPDATE attempts against other tenant -> blocked
```

Chạy với **DB role thực tế của ứng dụng**; test bằng database superuser có thể bypass RLS nên không chứng minh production isolation. RLS test không thay API auth tests.

## 38. HTTP status và error taxonomy khi sai tenant

| Tình huống | Loại lỗi | Hành vi mong muốn |
|---|---|---|
| Không gửi Bearer vào API private | Chưa xác thực | Thường HTTP 401/challenge |
| Bearer inactive/revoked | Token authentication failure | 401 theo RFC 6750 profile |
| Bearer active nhưng sai audience | Token không dành resource | Authentication/authorization reject theo handler |
| Bearer active đúng aud nhưng thiếu scope | Insufficient scope | Thường 403 với Bearer challenge phù hợp |
| Bearer active có tenant Blue nhưng URL Red | Tenant authorization denied | 403/404 tùy information disclosure policy |
| URL Blue nhưng order thuộc Red | Object/tenant isolation | 404/403 nhất quán, không tiết lộ owner |
| `tenant_id` thiếu/sai type trong contract | Không đủ verified metadata | Reject; không default tenant |
| AS HTTP 401 | Credential **RS caller** sai | Dependency/config error, fail closed |
| AS HTTP 429/5xx/timeout | Không có verdict mới | Fail closed; status như 503 nếu đã cài error contract |

**Không hứa Spring mặc định trả 503 cho mọi lỗi introspection.** Authentication failure xảy ra trong **security filter chain trước controller**, vì vậy `@RestControllerAdvice` có thể không bắt được. Khi muốn chuẩn hóa JSON/status/`WWW-Authenticate`, cấu hình và test `AuthenticationEntryPoint`/failure handling ở security layer.

### 38.1. Tránh thông báo lộ tenant

Không trả:

```json
{
  "error": "forbidden",
  "detail": "Order 987 belongs to tenant-red, but your token is tenant-blue"
}
```

Response gọn và nhất quán hơn:

```json
{"code":"RESOURCE_NOT_AVAILABLE","request_id":"req-123"}
```

Khi dùng 404 để ẩn object existence, cần tránh các endpoint list/search/export phụ tiết lộ tài nguyên và tránh khác biệt timing quá rõ giữa “không có” và “có ở tenant khác”.

## 39. Observability đa tenant có kiểm soát quyền riêng tư

### 39.1. Các chỉ số nên theo dõi

| Metric/event | Mục đích |
|---|---|
| `tenant_claim_missing_total` | AS contract hoặc client/token profile sai |
| `tenant_claim_type_invalid_total` | JSON/claim converter drift |
| `tenant_route_mismatch_total` | Client switch lỗi hoặc cross-tenant abuse |
| `tenant_object_denied_total` | BOLA/IDOR attempts hoặc policy deny |
| `cross_tenant_write_rejected_total` | Xác nhận ghi sai tenant bị chặn |
| `introspection_active_false_total` | AS xác nhận token inactive |
| `introspection_as_caller_401_total` | RS client credential bị từ chối |
| `introspection_429_total` | Rate-limit/dependency busy |
| `introspection_cache_hit_ratio` | Hiệu quả cache verified |
| `tenant_membership_revocation_to_denial_seconds` | Freshness sau khi membership bị revoke |
| `tenant_switch_errors_total` | Client sử dụng token tenant cũ |
| `tenant_grants_schema_invalid_total` | Multi-tenant grants parser lỗi |
| `rls_denied_rows_total` | Data access policy violations theo nguồn DB telemetry nếu có |
| `untrusted_issuer_rejected_total` | Chống issuer confusion/SSRF |

**Tên metrics là gợi ý**, không phải Spring Security tự sinh sẵn. Dùng labels **ít cardinality** như `resource_server`, `issuer_alias`, `route_template`, `reason_code`, `deployment_version`. Tránh sử dụng raw AT, email, `sub`, tenant ID không giới hạn hoặc token fingerprint như Prometheus label.

### 39.2. Safe structured audit

```json
{
  "request_id": "req-123",
  "resource_server": "orders-api",
  "trusted_issuer_alias": "primary-as",
  "route_template": "/api/tenants/:tenantId/orders/:orderId",
  "authn_result": "verified",
  "authorization_result": "deny",
  "reason_code": "TENANT_CONTEXT_MISMATCH",
  "http_status": 403
}
```

Trong production, thêm audit actor/tenant canonical IDs **chỉ ở hệ thống bảo mật được quyền truy cập phù hợp**, không in full principal/headers. Dùng request ID cho support thay vì dán token vào ticket.

### 39.3. Các alert cần tách biệt

- `TENANT_CONTEXT_MISMATCH` tăng sau client release: có thể là token-switch race.
- `TENANT_OBJECT_DENIED` tăng cho một source: có thể là BOLA probing.
- `AS_CALLER_401` tăng ở một deployment: có thể là secret rotation lỗi.
- `MEMBERSHIP_REVOKE_FRESHNESS` vượt SLO: cache TTL/invalidation/AS replication lag.
- `RLS_CONTEXT_MISSING` hoặc `TENANT_CONTEXT_LEAK`: rủi ro sự cố dữ liệu, cần điều tra ngay.

Không tự động coi mọi mismatch là tấn công vì có lỗi client hợp lệ; nhưng cũng không bỏ qua vì **tenant isolation là boundary nhạy cảm**.

## 40. Ma trận kiểm thử bảo mật “tenant trong token”

Ma trận này dùng cho **single-tenant token profile** trừ khi ghi chú khác. Mục tiêu là chứng minh **không có đường đi nào cho phép dùng metadata chưa xác minh hoặc quyền tenant A để truy cập tenant B**.

| Ca kiểm thử | Đầu vào/hoàn cảnh | Kỳ vọng |
|---|---|---|
| Single-tenant Blue token | `active:true`, `tenant_id=blue`, `aud=orders`, scope read | Chỉ đi tiếp cho request Blue, còn phải kiểm tra object |
| Single-tenant Red token | `tenant_id=red` | Chỉ đi tiếp cho Red |
| Blue token trên URL Red | `AT_BLUE` + `/tenants/red` | Deny |
| Red token trên URL Blue | `AT_RED` + `/tenants/blue` | Deny |
| Blue token, Blue URL, Red object ID | Global object ID của Red | Deny/404; không query trả Red row |
| Blue token, Blue URL, Blue object đúng owner | Verified user/grant hợp lệ | Allowed theo business state |
| Blue token, Blue URL, Blue object khác owner | Cùng tenant nhưng owner khác | Deny nếu owner policy yêu cầu |
| Tenant scope mismatch | `orders:read` gọi POST | Deny thiếu `orders:write` |
| Audience mismatch | `aud=payments-api` gọi Orders | Deny dù tenant Blue đúng |
| Issuer mismatch | Token từ AS ngoài allowlist | Deny; không gửi token đến untrusted URL |
| Active missing | RFC 7662 response không có `active` | Reject |
| Active string/number | `"active":"true"` hoặc `1` | Reject, không ép kiểu |
| Inactive | `active:false` | Không tạo verified principal |
| Tenant claim missing | Không `tenant_id` trong single-tenant contract | Reject, không mặc định tenant |
| Tenant claim null | `tenant_id:null` | Reject |
| Tenant claim number | `tenant_id:42` | Reject type |
| Tenant claim object/list | `tenant_id:{}` hoặc `[]` | Reject type |
| Tenant claim blank | `tenant_id:""` hoặc whitespace | Reject |
| Tenant regex invalid | Unicode/case/format trái contract | Reject/canonical validation |
| Tenant similar names | `tenant-blue` vs `tenant-blue-copy` | Exact match, không substring |
| Tenant slug đổi tên | Slug cũ/mới cùng canonical ID | Resolve registry, không cấp quyền nhầm |
| Token `exp` missing | Orders policy yêu cầu `exp` | Reject |
| Token `exp` equals now | Expiry boundary | Reject |
| Token `exp` past | Hết hạn | Reject |
| Token `exp` overflow | Epoch ngoài phạm vi | Reject an toàn, không crash |
| Token `exp` milliseconds | AS trả nhầm đơn vị | Reject contract drift/range policy |
| Client_id hợp lệ nhưng tenant sai | OAuth client được AS biết | Không suy tenant membership |
| Subject trùng giữa issuers | `sub=123` ở AS A và AS B | Không gộp danh tính |
| Membership bị disable | Token phát hành trước khi disable | AS/RS revoke theo freshness SLO |
| Tenant role bị hạ | Writer → viewer | `orders:write` không sống quá window cho phép |
| Refresh token dùng đổi tenant | RT Blue xin AT Red | AS từ chối nếu grant không cho |
| Multi-tenant grants thiếu | Token profile multi-tenant | Deny |
| Multi-tenant grants duplicate IDs | Hai entries Blue khác quyền | Deny/schema conflict |
| Multi-tenant grants wrong type | Object thay list | Deny |
| Multi-tenant scopes wrong type | List chứa Number/map | Deny |
| Multi-tenant scope union | Blue write, Red read | Red POST bị từ chối |
| Tenant roles globalized | Admin Blue, viewer Red | Red không nhận admin Blue |
| Request tenant không có grants | URL Green | Deny |
| Grant count limit | Hàng nghìn tenant entries | Reject/quota |
| Grant policy version lạ | Unknown schema version | Reject/explicit migration |
| Client `X-Tenant-ID` giả | Token Blue, header Red | Header không cấp quyền |
| Client `X-User-ID` giả | Header admin | Không cấp Authentication |
| Client `X-Issuer` giả | Untrusted URL | Không gửi bearer tới attacker |
| Tenant subdomain giả | Host/proxy rewrite | Không bypass registry/token binding |
| Header canonicalization | Encoded path, duplicate tenant header | Validate/reject ambiguity |
| API Gateway trusted identity | mTLS/verified assertion | Backend kiểm tra integrity + tenant/object |
| API Gateway bypass | Direct backend request | Bị network/security chain chặn |
| Service token không có sub | `client_credentials` | Không tự tạo user principal |
| Service token có tenant allowlist | Worker xử lý Blue | Không xử lý Red ngoài grant |
| DPoP token thiếu proof | Sender-constrained | Reject; không downgrade bearer |
| DPoP replay | Duplicate `jti` | Reject theo profile |
| mTLS token sai certificate | `cnf` mismatch | Reject |
| DB query thiếu tenant predicate | `findById(id)` global | Test phát hiện nguy cơ BOLA |
| DB query có tenant filter | `findByIdAndTenantId(...)` | Không trả cross-tenant row |
| RLS DB role bypass | Superuser/BYPASSRLS | Test cấu hình phải từ chối triển khai |
| RLS transaction-local state | Blue request rồi Red trên pooled connection | Context không leak |
| RLS missing context | Không set tenant | Deny rows/writes theo policy |
| RLS UPDATE/INSERT | Vi phạm `WITH CHECK` | Database chặn |
| Foreign key cross tenant | Order Blue link object Red | Domain/DB constraints chặn |
| Async queue forged event | Message tenant tự khai | Worker không thực hiện nếu nguồn chưa verify |
| Async worker reuse | Blue job rồi Red job | Không leak thread/DB context |
| Export job tenant Blue | Truy vấn invoices | Không xuất Red rows |
| Client cache switched tenant | Blue/Red tabs | Không hiển thị chéo dữ liệu |
| HTTP introspection AS 401 | RS caller secret sai | Không coi token user inactive |
| HTTP introspection AS 429 | Shared caller quota hết | Fail closed, không auto default tenant |
| HTTP introspection AS 503/timeout | AS unavailable | Không chấp nhận token chưa được xác minh |
| Introspection `active:false` sau revoke | AT đã revoke | Deny |
| Positive cache within TTL | Verified Blue principal | Chỉ dùng cho Blue và đúng audience/context |
| Positive cache TTL expired | AS timeout | Không serve stale |
| Cache key chỉ bằng `sub` | User ở hai tenants | Test phát hiện incorrect cross-tenant reuse |
| Cache result từ AS khác | Cùng opaque token string | Không gộp issuer/caller contexts |
| Token cache quá `exp` | TTL cấu hình lớn | Không vượt expiration |
| AS replication lag | Revoke chưa tới region khác | Đo revocation-to-denial SLO |
| Logging bearer token | Sentinel fake AT | Không xuất hiện ở logs/traces/alerts |
| Logging tenant claims | PII/tenant data | Không trả/ghi tràn dữ liệu |
| Error 404 masking | Object Red từ Blue | Không lộ tenant thật qua body |
| Method security | Controller được gọi từ job/internal path | Không bypass domain policy |
| App upgrade | Spring Security 6.x → 7.x | Parser/filter behavior regression tests |

### 40.1. Tiêu chí pass mang tính hệ thống

```text
Authn invariant:
  No trusted active token -> no authenticated principal.

Tenant invariant:
  Verified token tenant != requested canonical tenant -> deny.

Authorization invariant:
  Verified scope/tenant role does not bypass object-level policy.

Storage invariant:
  A tenant-scoped request never reads/writes a row of another tenant.

Failure invariant:
  AS unavailable / cache stale -> no fail-open.

Observability invariant:
  No raw AT, RS credentials or unrestricted PII in telemetry.
```

## 41. Runbook: nghi ngờ lộ dữ liệu chéo tenant

### 41.1. Phát hiện và xác nhận

Một khách hàng Blue báo có thể nhìn thấy đơn của Red, hoặc monitor phát hiện `tenant_object_denied_total` tăng đột biến. Đây có thể là lỗi client, lỗi data partition, hoặc lỗ hổng authorization thật sự. Quy trình xử lý:

1. **Xác định route, HTTP method và mã phiên bản deploy** gây sự cố; thu request ID, không sao chép raw AT.
2. Xác nhận **token `tenant_id` đã được AS xác minh** theo introspection contract hay bị lấy từ untrusted header.
3. Đối chiếu **requested tenant** và verified tenant; kiểm tra Unicode/canonical ID, slug routing và URL rewriting.
4. Kiểm tra scope/role có bị union giữa nhiều tenant không.
5. Kiểm tra repository query có tenant predicate, object owner policy và DB RLS.
6. Kiểm tra cache principal/data có key theo issuer/resource/tenant/policy hay không.
7. Kiểm tra những đường xuất dữ liệu gián tiếp: export, background jobs, webhooks, search, attachments, CDN.
8. Kiểm tra AS membership/role change và revocation-to-denial window.
9. Xác định tenant bị ảnh hưởng bằng công cụ audit được phân quyền và retention policy; không phát tán PII để debug.
10. Nếu xác nhận lộ dữ liệu, kích hoạt incident-response/privacy process, cô lập chức năng lỗi và bảo toàn audit evidence theo quy định.

### 41.2. Giảm tác động an toàn

- Khóa endpoint/query/export lỗi hoặc rollback bản deploy gây bypass.
- Khôi phục strict tenant/object authorization và DB isolation; không mở `permitAll` để “giảm 403”.
- Revoke AT/grants bị ảnh hưởng theo **scope tối thiểu đủ để chặn rủi ro**, đồng thời đánh giá compromise có cần rộng hơn không.
- Invalidate cache principals/data theo tenant/policy/issuer khi cần.
- Giảm positive TTL hoặc yêu cầu dynamic reauthorization cho actions nhạy cảm.
- Không dựa vào một token switch/re-login của user để khắc phục lỗi server-side tenant filter.
- Xác minh rollback/patch bằng **cross-tenant negative tests và production-safe canary**.

### 41.3. Hậu kiểm

Đo thời gian từ báo cáo đến khi không còn request cross-tenant thành công, tài nguyên đã bị lộ, policy/DB/lifecycle gây lỗi và gaps trong test coverage. Thêm invariant vào CI (tenant Blue token + Red object must deny) và ownership rõ cho tenant schema, AS contract, authorization code, cache và RLS migration.

## 42. Lộ trình đưa tenant claim vào hệ thống đang chạy

Giả sử API cũ chỉ có:

```json
{"active":true,"sub":"user-123","scope":"orders:read"}
```

Sau chuyển đổi, AS/RS muốn ràng buộc:

```json
{
  "active": true,
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.test/orders",
  "exp": 1893456000,
  "tenant_id": "tenant-blue"
}
```

### 42.1. Giai đoạn 1 — Kiểm kê quyền và dữ liệu

- Định nghĩa tenant canonical ID, membership/role source và chính sách subject–issuer.
- Phân loại APIs chứa tenant data, admin functions, public routes, shared resources.
- Kiểm kê query/search/export/batch/queue không có tenant predicate.
- Ghi nhận hiện trạng AS token claims, issuer/audience và flow đổi tenant.
- Đo AS introspection capacity, token lifetime, revoke SLA, cache TTL.

### 42.2. Giai đoạn 2 — Thiết kế contract AS–RS

- AS phát hành `tenant_id` cho profile single-tenant và giới hạn scope/audience.
- Nếu hỗ trợ nhiều tenant grants, tạo **schema_version chính thức**, không tự ép vai trò global.
- RS yêu cầu field đúng type, không cho `tenant_id` null/blank.
- AS quyết định hành vi khi tenant membership bị revoke.
- Tách service-account AT và user AT profiles nếu cần.

### 42.3. Giai đoạn 3 — Đặt guard trước khi bắt buộc token mới

Triển khai tenant-aware domain repository/object policy và DB isolation trước, thêm telemetry về token thiếu tenant theo safe event codes. Với legacy AT thiếu `tenant_id`, có thể cần **compatibility window có giới hạn** do security review phê duyệt: chỉ cho exact allowlisted clients/routes, xác minh tenant tại membership service đáng tin và không fallback tự động sang arbitrary default tenant.

**Không giữ compatibility “tạm thời” vĩnh viễn**; đặt deadline và migration metrics không chứa raw token/PII.

### 42.4. Giai đoạn 4 — Cập nhật clients và gateway

- Client xin đúng tenant-bound AT theo AS profile; không gắn token cũ cho tenant mới.
- Gateway xóa spoofed tenant/user headers.
- SPA phân vùng cache dữ liệu theo tenant; xử lý request race trong nhiều tabs.
- Background jobs chuyển sang event/service identity an toàn, không serialize raw AT.
- Test multi-issuer registry và shared DB query/RLS.

### 42.5. Giai đoạn 5 — Cutover

Sau khi client adoption đạt yêu cầu:

1. RS bắt buộc `tenant_id` đúng contract cho protected routes.
2. Loại bỏ legacy “default tenant”/client header fallback.
3. Thu hồi/expire AT/grants legacy theo policy.
4. Xóa cache principal cũ không có tenant/issuer context.
5. Chạy cross-tenant negative tests trong CI và canary/monitor sau rollout.

## 43. Những hiểu lầm cần tránh

**“Tenant nằm trong opaque token nên RS có thể decode token để đọc.”** Sai. RS phải dùng AS introspection hoặc nguồn validation đã được tin cậy.

**“RFC 7662 bắt buộc claim `tenant_id`.”** Sai. Đó là extension AS–RS profile, không phải field tenant chuẩn của RFC.

**“`active:true` có nghĩa user được xem tất cả tenants.”** Sai. Chỉ xác minh token active; còn tenant, audience, scope, object policy.

**“`sub`, `client_id` và `tenant_id` là một.”** Sai. User identity, client identity và miền dữ liệu khác nhau.

**“Tenant ở URL luôn đáng tin.”** Sai. URL/header/body do client chọn, phải đối chiếu verified grants và object ownership.

**“`scope=orders:read` đủ để đọc mọi order của tenant.”** Không mặc nhiên. Object/owner/role/domain policy vẫn cần.

**“Nếu tenant ID khó đoán thì không cần authorization.”** Sai. Obscurity không thay quyền truy cập.

**“Có quyền admin ở Blue thì cũng admin Red.”** Sai. Tenant roles/permissions không có phạm vi global trừ khi AS/policy nói rõ.

**“Một token chứa nhiều tenant grants thì union toàn bộ scopes là đúng.”** Sai. Nó tạo cross-tenant privilege escalation.

**“Tenant switch chỉ là đổi `X-Tenant-ID`.”** Không với tenant-bound AT; cần AS-approved token/grant cho tenant mới.

**“Refresh token có thể tự cấp token cho tenant khác.”** Chỉ nếu AS grant/policy cho phép; không phải quyền mặc định.

**“Token có tenant Blue là được đọc mọi object Blue.”** Sai. Phải kiểm tra owner, project, row state và ACL.

**“RLS là đủ, không cần Spring scope authorization.”** Sai. RLS không biết OAuth permissions nếu không có integration riêng.

**“Scope authorization là đủ, không cần tenant predicate trong SQL.”** Sai. Dễ bị BOLA/IDOR.

**“RLS context tồn tại qua pooled connections là tiện, không sao.”** Nguy hiểm. Nó có thể rò tenant state giữa requests.

**“PostgreSQL RLS luôn chặn database superuser.”** Sai. Superuser/roles có quyền bypass có thể vượt RLS; cần review DB roles.

**“Các thao tác INSERT chỉ cần `USING`.”** Không đủ cho nhiều policy; cần `WITH CHECK` để kiểm soát row mới/updated.

**“`tenant_id` từ AS không cần kiểm tra kiểu.”** Sai. Sai schema hoặc mixed types có thể phá authorization.

**“Bỏ qua `exp` vì AS đã nói active.”** Nếu hợp đồng ứng dụng yêu cầu expiration, RS phải kiểm tra; nhất là cache.

**“AS trả HTTP 401 nghĩa tenant membership đã revoked.”** Không nhất thiết; thường là credential RS caller sai.

**“AS 429/timeout thì gán tenant default để giữ availability.”** Đây là fail-open.

**“Cache chỉ bằng `sub` được vì user không đổi.”** Sai. Một user có nhiều tokens/tenants/issuers/permissions.

**“Cache `active:true` quá hạn được dùng khi AS outage.”** Không. Có thể bỏ qua revocation.

**“Tenant membership revoke làm mọi RS biết ngay.”** Không chắc nếu AS replica lag/positive cache TTL; cần SLO.

**“Chọn AS endpoint từ `X-Issuer` giúp multi-tenant linh hoạt hơn.”** Nguy hiểm nếu untrusted; có thể SSRF/token leakage.

**“Hai issuers cùng `sub=123` là cùng một người.”** Không. Subject có issuer namespace.

**“Gateway gửi `X-Verified-Tenant` là đủ, dù backend public.”** Không. Client có thể spoof/bypass; cần trusted transport/assertion.

**“DPoP chỉ cần parser đọc `cnf.jkt`.”** Không. Phải kiểm tra proof của request hiện tại.

**“mTLS giữa microservices có thể thay business tenant authorization.”** Không. Workload identity khác tenant/user grant.

**“Async worker có thể reuse `SecurityContext` của HTTP request trong queue.”** Rủi ro raw AT/PII và stale permissions.

**“Export job không cần tenant authorization vì người enqueue đã login.”** Sai. Phải bảo vệ tenant/data khi execute, theo risk policy.

**“Unit test dùng `opaqueToken()` chứng minh AS introspection.”** Không. Nó giả lập authenticated principal, cần HTTP AS stub.

**“API trả 403 là chắc chắn không có data leak.”** Chưa đủ. Phải kiểm tra dữ liệu/side effects đã xảy ra trước khi exception ném.

**“Nhìn lỗi 404 là đủ che existence.”** Chưa chắc; search/list/timing/attachments vẫn có thể lộ.

**“Tenant ID không phải secret nên công khai mọi membership là an toàn.”** Không. Có thể lộ khách hàng, cấu trúc quyền, mối quan hệ kinh doanh.

## 44. Checklist triển khai tenant-aware opaque token

1. **Định nghĩa tenant canonical ID** bất biến, có namespace đúng issuer/registry.
2. Xác định **single-tenant AT hay multi-tenant grants** và lý do kiến trúc.
3. Với single-tenant AT, **mỗi AT ràng buộc một tenant**; client switch không đổi header để nới quyền.
4. Với multi-tenant grants, **giữ quyền theo tenant**, không union global scopes.
5. AS xác minh **membership/grant/client/scope/audience** trước khi cấp tenant-bound AT.
6. Không mặc định tenant là user `sub` hoặc OAuth `client_id`.
7. Dùng RFC 7662 introspection từ trusted AS; `active` phải là JSON boolean.
8. **`tenant_id` là extension claim** theo contract, có schema/type/version validation.
9. RS kiểm tra `aud` riêng ngoài tenant và `scope`.
10. Nếu `exp` bắt buộc theo policy, reject khi thiếu/sai/hết hạn.
11. Chỉ tạo `OAuth2AuthenticatedPrincipal` sau verified introspection.
12. Không return principal giả/default tenant khi AS timeout/429/401 caller credential lỗi.
13. Kiểm tra tenant route/header selector với **verified tenant/grants**.
14. **Object ownership, tenant membership và business ACL** phải được kiểm tra ở domain service.
15. Query database theo tenant; không đọc bằng ID toàn cục rồi bỏ lọt filter.
16. Áp composite key/index và cross-tenant foreign-key constraints theo data model.
17. Với PostgreSQL RLS, cấu hình `USING` + `WITH CHECK` và đúng application role.
18. Dùng transaction-local tenant context, test pooled connection reuse và rollback.
19. Không tự trust `Host`, `X-Tenant-ID`, `X-Issuer` hay gateway identity header của client.
20. Nếu Gateway thực hiện auth, bảo vệ transport/context integrity và chống direct-backend bypass.
21. Multi-issuer phải dùng allowlisted AS registry; không gửi raw AT tới untrusted URL.
22. Dùng issuer-qualified subject/tenant IDs, tránh identity collision giữa IdP.
23. Với service tokens, định nghĩa workload-to-tenant entitlements riêng, không bịa user subject.
24. Không gửi raw bearer AT vào message queues, logs, URLs hoặc browser analytics.
25. Jobs/exports phải mang tenant context đáng tin và reauthorize theo policy khi cần.
26. Với DPoP/mTLS-bound AT, kiểm tra proof/certificate của từng request.
27. Caching cần issuer/RS caller/audience/policy context và HMAC fingerprint nếu phù hợp.
28. TTL dương **không vượt `exp`**; còn chịu membership/revoke freshness budget.
29. Membership revoke phải cập nhật AS token state/epoch/invalidation theo SLO.
30. Không serve-stale positive cache khi AS unavailable.
31. Negative-cache `active:false` thận trọng với AS replica lag/AT vừa phát hành.
32. Test tenant switching giữa tabs và per-tenant client data cache.
33. Test Blue token ở Red và ngược lại, bao gồm GET/POST/UPDATE/DELETE.
34. Test order thuộc Red nhưng URL/token đều Blue, chống BOLA.
35. Test multi-tenant role union/duplicate grants/unknown schema/sai type.
36. Test Spring `SecurityFilterChain` scope và decorator tenant/audience.
37. HTTP integration test với AS stub, xác thực RS caller credential và error taxonomy.
38. Test PostgreSQL RLS với **DB role thực tế** và pooled connection reuse.
39. Test async jobs, exports, notifications và storage signed download links.
40. Có telemetry tenant-context mismatch và object-denied mà không lộ PII/token.
41. Theo dõi revocation-to-denial SLO trên tất cả RS/regions.
42. Có runbook cross-tenant incident, owner và cách rollback an toàn.
43. Khi migration, có compatibility window hữu hạn và loại bỏ default-tenant bypass.
44. Kiểm tra Spring Boot/Security version và BOM trước khi copy builder/custom handlers.
45. Rà soát security model khi thêm tenant mới, AS mới, hoặc API domain mới.

## 45. Kết luận

**Tenant trong token** không phải một claim có khả năng bảo mật tự động. Trong kiến trúc opaque access token, tenant metadata phải được Authorization Server phát hành/kiểm soát theo **membership và grant đáng tin**, rồi Resource Server lấy qua **introspection đã xác minh**. Trường `tenant_id` thường là extension của profile AS–RS, khác với `sub`, `client_id`, `aud` và `scope`. Một token active, đúng audience và scope vẫn **không được phép** truy cập object của tenant khác nếu domain policy không cho.

Kiến trúc dễ kiểm toán thường sử dụng **một tenant đang hoạt động cho mỗi access token**, trong khi token có nhiều tenant grants cần kiểm tra quyền **theo đúng tenant request**, không union scopes/roles. Bảo mật phải đi qua nhiều lớp: **verified principal → tenant context matching → scope/role permission → object/row authorization → database tenant isolation**, cộng với sender constraints, AS caller permissions, cache TTL/revocation freshness, multi-issuer trust và bảo vệ các luồng async.

Tiêu chí thành công không chỉ là “user Blue đọc được Orders Blue”, mà quan trọng hơn là **Blue không bao giờ đọc/ghi được dữ liệu Red**, kể cả khi biết object ID, sửa header, chuyển tab, cache còn stale, AS gặp lỗi hay worker chạy nền. Những bất biến đó phải được chứng minh bằng **negative tests, HTTP introspection tests và dữ liệu thật trong môi trường staging**, rồi giám sát thường xuyên qua audit/metrics có kiểm soát quyền riêng tư.

## 46. Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): vai trò Client/AS/RS, grant và scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer presentation, `invalid_token` và `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, metadata tùy chọn/extension, AS caller authentication/authorization, cache và privacy.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): định danh resource, `resource` và audience restriction.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): token exchange/delegation, dùng khi AS hỗ trợ và policy cho phép.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revoke và grant revocation.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): sender-constrained tokens qua mTLS.
- [RFC 9449 — Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): `cnf.jkt`, signed proofs và replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth security, audience restriction, token handling.
- [Spring Security 6.5 — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): default introspection và custom `OpaqueTokenIntrospector`.
- [Spring Security 6.5 — Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/authorize-http-requests.html): route authorization.
- [Spring Security — OpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): interface trả `OAuth2AuthenticatedPrincipal`.
- [Spring Security — Reactive OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): WebFlux với `ReactiveOpaqueTokenIntrospector`.
- [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html): `USING`, `WITH CHECK`, RLS bypass và policy semantics.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): nguy cơ truy cập object sai tenant.
