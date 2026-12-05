# Mô hình nhiều API với opaque access token và nhiều Resource Server

Một ứng dụng doanh nghiệp hiếm khi chỉ có một API. Một hệ thống thương mại có thể tách **Orders API**, **Payments API**, **Inventory API** và **Profile API** thành các dịch vụ triển khai, scale và quản trị khác nhau. Cùng một người dùng có thể thao tác ở cả bốn, nhưng **một access token được chấp nhận tại Orders không có nghĩa tự động được chấp nhận tại Payments**. Nếu các API dùng **opaque access token**, mỗi Resource Server (RS) cần biết **Authorization Server (AS)** nào có thẩm quyền xác minh token, token dành cho **audience** nào, có **scope** gì, còn hạn hoặc bị thu hồi hay không, và caller có quyền với tài nguyên cụ thể không.

Bài **“Mô hình nhiều API”** thuộc chương **“Nhiều resource server”** của mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mục tiêu của mô-đun là hiểu opaque access token trong OAuth 2.0, so sánh với JWT, xác minh bằng token introspection, quản lý scope, audience, expiration, revocation, caching và khả năng chịu lỗi để thiết kế xác thực token an toàn. Bài này trình bày **kiến trúc tổng thể và hợp đồng tin cậy** khi nhiều API sử dụng một hoặc nhiều AS, đặc biệt là **định danh resource, phân tách access token, per-RS introspection, service-to-service delegation, chống confused deputy và vận hành đa cụm**.

> **Nguyên tắc nền tảng:** Một RS chỉ được chấp nhận access token khi **có kết quả xác minh đáng tin**, token **dành cho chính RS đó**, token có **đúng quyền**, và request đạt **kiểm soát object/tenant**. `active:true` từ AS **không thay thế** các kiểm tra này. Tuyệt đối không dùng một bearer token của Orders làm credential mặc định cho Payments chỉ vì hai API cùng sử dụng một Authorization Server.

**Phạm vi ví dụ:** Spring Boot 3.x, Spring Security 6.5+, Java 17 và Servlet Resource Server; WebFlux/Spring Security 7.x có API và context riêng, cần kiểm tra phiên bản đang triển khai. Các endpoint `*.example.test`, IDs và token trong bài là **dữ liệu minh họa**. Các chính sách audience/scope/TTL/HTTP status cụ thể có thể được tổ chức tùy biến nhưng phải tuân thủ những ràng buộc OAuth2/RFC liên quan.

## 1. “Nhiều API” có những mô hình nào?

Không nên nhầm **nhiều HTTP routes** với **nhiều Resource Servers độc lập**.

| Mô hình | Ví dụ | Ranh giới cần xác minh |
|---|---|---|
| **Một RS, nhiều routes** | `orders.example.test/api/orders` và `/api/returns` trong cùng service | Cùng authentication filter chain có thể đủ; route vẫn có scope/object policy khác |
| **Nhiều RS cùng AS** | Orders, Payments, Inventory cùng `auth.example.test` | Mỗi RS cần audience và introspection caller permissions riêng |
| **Một API gateway, nhiều RS** | Gateway nhận request, route vào nhiều backend | Gateway verification **không mặc nhiên thay** backend authentication/authorization |
| **Nhiều AS/issuer** | Khách hàng và nhân viên thuộc hai IdP khác nhau | Mỗi token phải gắn với issuer/trust configuration đúng |
| **Một RS phục vụ nhiều tenant** | Orders API chung hạ tầng, dữ liệu cách ly tenant | Tenant binding + object-level authorization bên cạnh audience |
| **Service-to-service chain** | Client → Orders → Payments → Inventory | Delegation/token exchange; không tự động relay Bearer AT |
| **Nhiều vùng/cluster** | Orders ở VN và SG, Payments ở EU | Consistency, revocation, clock, cache và AS availability |

**Số lượng container không phải số Resource Servers.** Năm replicas của Orders có thể đại diện cùng một resource identifier/policy; ngược lại một monolith có nhiều module bảo mật tách biệt có thể mô hình hóa nhiều logical resources nếu AS/RS contract yêu cầu.

## 2. Kiến trúc tham chiếu: một AS, nhiều API

```mermaid
flowchart LR
    U[Người dùng / OAuth Client]
    AS[Authorization Server]
    G[API Gateway]
    O[Orders Resource Server]
    P[Payments Resource Server]
    I[Inventory Resource Server]
    T[(Token and Grant Store)]
    OD[(Orders DB)]
    PD[(Payments DB)]
    ID[(Inventory DB)]
    U -->|Authorization flow / token request| AS
    AS --> T
    U -->|AT_orders| G
    G --> O
    U -->|AT_payments| G
    G --> P
    U -->|AT_inventory| G
    G --> I
    O -->|Introspection with orders-rs credential| AS
    P -->|Introspection with payments-rs credential| AS
    I -->|Introspection with inventory-rs credential| AS
    O --> OD
    P --> PD
    I --> ID
```

**Các mũi tên `AT_orders`, `AT_payments` và `AT_inventory` là các opaque access token khác nhau được minh họa để thể hiện token audience-bound.** Một OAuth client có thể xin token theo từng resource theo chính sách AS; không phải mọi authorization server/flow mặc định đều hỗ trợ cùng một bộ tham số.

### 2.1. Bốn vai trò và ranh giới tin cậy

- **OAuth Client:** ứng dụng web/mobile/service được ủy quyền để xin và trình bày AT; không phải RS.
- **Authorization Server:** xác thực/ủy quyền client/grant, phát hành và quản lý token, cung cấp introspection/revocation.
- **Resource Server:** bảo vệ dữ liệu/hành động, kiểm tra token và quyết định authorization cục bộ.
- **API Gateway:** kết thúc TLS/route/rate limit và có thể xác thực; **không tự động trở thành nguồn sự thật của mọi scope/audience/tenant**.

**Không đưa bí mật introspection client của RS cho OAuth client ở browser/mobile.** Client mang access token để gọi API; RS dùng **credential riêng** để hỏi AS về access token đó.

## 3. Thiết kế định danh cho từng API

Trước khi cấu hình code, hãy thống nhất **resource identifier** và **audience**. RFC 8707 định nghĩa tham số `resource` mà OAuth client có thể dùng khi xin token; tham số này nhận **absolute URI**, không chứa fragment, và thường nên đại diện cho API base URI cụ thể nhất phù hợp với policy.

Ví dụ hợp đồng:

| API | Resource indicator (RFC 8707) | Audience trong introspection (ví dụ) | Scope |
|---|---|---|---|
| Orders | `https://api.example.test/orders` | `https://api.example.test/orders` | `orders:read`, `orders:write` |
| Payments | `https://api.example.test/payments` | `https://api.example.test/payments` | `payments:read`, `payments:charge`, `payments:refund` |
| Inventory | `https://api.example.test/inventory` | `https://api.example.test/inventory` | `inventory:read`, `inventory:reserve` |
| Profile | `https://api.example.test/profile` | `https://api.example.test/profile` | `profile:read`, `profile:update` |

**`resource` và `aud` không bắt buộc giống nguyên văn:** RFC 8707 cho phép AS ánh xạ resource URI sang một identifier khái quát/abstract khác. Điều bắt buộc trong thực hành là **AS–RS đã thỏa thuận mapping một cách tường minh**, và RS kiểm tra **đúng audience được giao**, không tự tạo mapping từ prefix của URL request.

### 3.1. Quy ước identifier ổn định

Chọn identifier:

1. Có ý nghĩa cho **resource**, không đại diện OAuth client.
2. Ổn định qua pod/instance/IP/blue-green deployment.
3. Đủ tách biệt giữa các domain quyền, ví dụ Orders và Payments.
4. Được AS biết và giới hạn ở token issuance.
5. Có version/migration plan nếu cần đổi URI/đổi dịch vụ sở hữu.
6. Có chính sách tenant-specific resource URI nếu rủi ro cross-tenant yêu cầu.

**Không dùng tên DNS nội bộ có thể đổi theo pod** làm audience nếu không có cơ chế mapping đã thống nhất. `aud` là security identifier, không chỉ là một route string để hiển thị.

### 3.2. Mỗi API có thể có nhiều route nhưng một audience

```text
Resource audience: https://api.example.test/orders

GET    /orders/v1/orders/123       requires orders:read
POST   /orders/v1/orders           requires orders:write
POST   /orders/v1/orders/123/cancel
                                  requires orders:cancel
```

Audience xác định **API nào** được nhận AT; scope xác định **hành động nào** token được phép thực hiện. Object authorization xác định **đơn hàng nào** caller được thao tác.

## 4. RFC 8707: client xin token theo resource đích

Với token endpoint hỗ trợ Resource Indicators, một client có thể gửi:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <CLIENT-CREDENTIAL-FOR-TOKEN-ENDPOINT>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&resource=https%3A%2F%2Fapi.example.test%2Forders&scope=orders%3Aread
```

AS chỉ cấp token nếu **client/grant/policy** cho phép resource và scope. Request tham số `resource` **không buộc AS phải cấp token cho URI bất kỳ**.

### 4.1. User-facing authorization code flow

Trong Authorization Code flow, client có thể chỉ định `resource` khi bắt đầu ủy quyền (nếu AS hỗ trợ), và khi đổi authorization code lấy token theo quy tắc của RFC 8707/AS. Nếu có refresh token, yêu cầu token mới cho resource khác cũng bị ràng buộc vào **grant/policy đã phê duyệt**; không dùng refresh token để mở rộng quyền ngoài phạm vi ban đầu.

### 4.2. `invalid_target` không phải `invalid_token`

RFC 8707 quy định `invalid_target` cho requested resource(s) bị thiếu/sai/không được biết hoặc kết hợp resource–scope không chấp nhận được. Đây là lỗi **khi xin token**, khác với:

- `invalid_token`: RS không chấp nhận bearer access token đã trình bày.
- `insufficient_scope`: AT được xác minh nhưng thiếu quyền vào endpoint.
- `active:false`: AS không xác nhận token active khi introspection.

### 4.3. Request nhiều `resource`

RFC 8707 cho phép dùng nhiều giá trị `resource` trong token request, nhưng **khuyến khích một resource khi có thể**. Việc cho phép AS phát hành token nhiều audience làm tăng trust giữa các RS và nguy cơ một RS dùng token để gọi RS khác.

```http
POST /oauth2/token HTTP/1.1
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&resource=https%3A%2F%2Fapi.example.test%2Forders&resource=https%3A%2F%2Fapi.example.test%2Fpayments
```

Đoạn request trên minh họa tham số lặp; không phải mọi AS đều cho phép, và AS có thể từ chối theo policy. **Không thiết kế mặc định “một token cho mọi API” chỉ vì RFC cho phép chỉ định nhiều resource.**

## 5. Hai lựa chọn chính: token riêng mỗi API hay token nhiều audience?

### 5.1. Token riêng cho mỗi audience — thường ưu tiên

```text
AT_O:
  aud = https://api.example.test/orders
  scope = orders:read

AT_P:
  aud = https://api.example.test/payments
  scope = payments:charge

AT_I:
  aud = https://api.example.test/inventory
  scope = inventory:read
```

Với mỗi token:

- AS quản lý grant, TTL, client và revocation policy cụ thể.
- RS chỉ nhận audience của chính mình.
- Token bị lộ ở Orders **không tự hoạt động ở Payments**.
- Scope/permission của Payments không xuất hiện ở Orders trừ khi AS contract có lý do rõ.
- Telemetry/revocation có thể phân tách tốt theo resource.

### 5.2. Một token có nhiều audience — chỉ khi có lý do mạnh

```text
AT_SHARED:
  aud = [
    https://api.example.test/orders,
    https://api.example.test/payments
  ]
  scope = orders:read payments:charge
```

Nếu token là **bearer**, **bất cứ RS nào đang giữ chuỗi AT_SHARED** có thể trình bày nó với RS kia (trừ khi có sender constraint hoặc kiểm soát bổ sung). RFC 8707 cảnh báo rõ về việc các resource có thể dùng token nhiều audience lẫn nhau, do đó đòi hỏi **mức độ tin cậy cao giữa các bên**.

| Tiêu chí | Token riêng mỗi API | Token đa audience |
|---|---|---|
| Blast radius khi AT bị lộ | Thường giới hạn ở API có audience đúng | Có thể mở rộng sang nhiều API |
| Least privilege | Dễ tách scope | Cần policy chặt để không cộng quá nhiều quyền |
| Client quản lý token | Nhiều AT/grant tương ứng | Ít AT hơn |
| Cross-service delegation | Cần token exchange/service token đúng | Dễ relay, nhưng có nguy cơ confused deputy |
| Revocation | Có thể nhắm từng AT/resource | Revoke shared AT ảnh hưởng mọi audience |
| Cache/RS policy | Tách rõ theo audience | Cần xử lý multi-audience nhất quán |
| Khuyến nghị mặc định | **Phù hợp đa số hệ có ranh giới an ninh tách biệt** | Chỉ cho các RS **thật sự cùng trust domain** |

**Đừng dùng “ít token hơn” làm lý do đủ để chấp nhận multi-audience token.** Chi phí lưu/cấp AT là yếu tố kỹ thuật; rủi ro bị replay sang các API quyền cao là yếu tố bảo mật.

## 6. Token opaque không cho RS tự đọc audience từ chuỗi token

Một opaque AT điển hình có thể là:

```text
Authorization: Bearer DUMMY_RANDOM_OPAQUE_AT_FOR_ORDERS
```

Đây là **credential**, không phải JSON/JWT claims. RS phải dùng **trusted introspection** hoặc backing-store validation được AS quản lý.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <ORDERS_RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=DUMMY_RANDOM_OPAQUE_AT_FOR_ORDERS&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-123",
  "scope": "orders:read",
  "aud": "https://api.example.test/orders",
  "token_type": "Bearer",
  "exp": 1893456000
}
```

**`active:true` chưa đủ**: Orders vẫn cần kiểm tra `aud` và `scope`; sau đó còn kiểm tra `order-123` thuộc chính khách/tenant có quyền. Dữ liệu thời gian và IDs trên chỉ minh họa.

### 6.1. AS có thể trả `active:false` riêng cho từng RS

Theo RFC 7662, một RS được xác thực với introspection endpoint nhưng **không được phép introspect token cụ thể đó** phải nhận `200 {"active":false}`. AS còn có thể giới hạn metadata/`scope` trả cho từng protected resource.

| Người gọi introspection | Token gửi | AS response minh họa |
|---|---|---|
| `orders-rs` | `AT_O` | `active:true`, scope Orders, audience Orders |
| `payments-rs` | `AT_O` | `active:false` nếu AS cấm Payments biết token Orders |
| `payments-rs` | `AT_P` | `active:true`, scope Payments, audience Payments |
| `orders-rs` | `AT_P` | `active:false` nếu AS cấm Orders biết token Payments |

**Đây là một AS policy có thể triển khai**, không phải mọi AS đều mặc định trả `active:false` cho token sai audience. Nếu AS trả `active:true` với `aud=payments` cho caller Orders, **Orders vẫn phải tự từ chối audience không khớp**.

### 6.2. AS introspection 401 khác `active:false`

HTTP `401` từ AS introspection thường thể hiện **RS caller credential** bị từ chối; không có nghĩa access token user đã hết hạn. HTTP `429`/timeout/5xx là AS không cung cấp kết quả mới đáng tin, không được chuyển thành `active:false` hay `active:true`.

## 7. Scope dùng chung tên không đồng nghĩa dùng chung quyền

Trong nhiều API, scope nên có namespace hoặc một chính sách quy ước rõ để tránh nhầm:

```text
orders:read
orders:write
orders:cancel

payments:read
payments:charge
payments:refund

inventory:read
inventory:reserve
```

Không dùng scope tên chung `read` hoặc `admin` trên nhiều trust domain nếu không có nghĩa thống nhất và AS audience restriction rõ ràng. Cũng không có quan hệ ngầm `orders:write` ⇒ `orders:read`, hoặc `payments:read-all` ⇒ `payments:read`.

### 7.1. Authorization = audience + scope + object/tenant permission

```text
allow(request) =
    token_verified_active
    AND token_audience_contains(this_resource_identifier)
    AND token_scope_satisfies(route_policy)
    AND caller_authorized_for_target_object
    AND sender_binding_satisfied_if_required
```

**Thứ tự logic quan trọng:** scope nhận từ AS chỉ đáng tin sau introspection thành công; object authorization phải dựa subject/tenant đã xác minh và dữ liệu nghiệp vụ.

### 7.2. Một role ở Orders không phải role ở Payments

Không tự map `ROLE_ADMIN` từ Orders vào Payments. Nếu AS cấp custom `permissions`, cần scope/resource binding và allowlist mapping riêng mỗi RS. Tên permission giống nhau ở hai miền không tạo quyền qua lại.

## 8. Mỗi RS cần identity và quyền introspection riêng

Một AS dùng chung có thể cấu hình:

| RS identity / client credentials | Được introspect | Những metadata nên được thấy |
|---|---|---|
| `orders-rs` | Access token cho Orders theo AS policy | `sub`, `orders:*` scope, `aud`, `exp` và tenant cần thiết |
| `payments-rs` | Access token cho Payments | `sub`/`client_id`, payment scopes, `aud`, `exp`, `cnf` nếu dùng |
| `inventory-rs` | Access token cho Inventory | Inventory scopes/`aud`/expiration |

### 8.1. Vì sao không share một introspection secret giữa mọi API?

- Một RS bị xâm nhập có thể dùng secret chung hỏi metadata rộng hơn dự kiến.
- Khó rotate riêng khi một RS sự cố; thay secret chung có thể làm tất cả API mất xác thực.
- Audit không phân biệt ai thực hiện introspection.
- Rate limiting theo caller không thể cô lập một RS spam.
- AS không thể dễ thực thi quyền tối thiểu cho mỗi resource.

**Tách introspection caller credential là một biện pháp phòng thủ**. Nếu tổ chức đang dùng một technical client chung vì lý do legacy, cần có migration plan, mTLS/client identity bổ sung, policy metadata tối thiểu và khả năng revoke/rotate an toàn.

### 8.2. Introspection caller không giống OAuth user

Trong request từ Orders đến AS:

```text
HTTP Basic client_id = orders-rs
form token           = user's AT_O
```

**`orders-rs` là service đang introspect**, còn user/client gắn với `AT_O` nằm trong verified metadata. Không lấy `client_id` của RS caller làm user identity trong business API. AS kiểm tra cả caller identity **và** quyền hỏi token đó.

## 9. Sequence diagram: client gọi hai API với hai access token

```mermaid
sequenceDiagram
    autonumber
    participant U as OAuth Client
    participant AS as Authorization Server
    participant O as Orders API
    participant P as Payments API
    U->>AS: Xin AT cho resource Orders + orders:read
    AS-->>U: opaque AT_O
    U->>AS: Xin AT cho resource Payments + payments:read
    AS-->>U: opaque AT_P
    U->>O: GET /orders/123, Bearer AT_O
    O->>AS: introspect AT_O (orders-rs credential)
    AS-->>O: active=true, aud=orders, scope=orders:read
    O->>O: Kiểm tra aud, scope, owner/tenant
    O-->>U: Order summary
    U->>P: GET /payments/987, Bearer AT_P
    P->>AS: introspect AT_P (payments-rs credential)
    AS-->>P: active=true, aud=payments, scope=payments:read
    P->>P: Kiểm tra aud, scope, owner/tenant
    P-->>U: Payment summary
```

**Không giả định AS luôn phát hành một access token mới cho mỗi token request**: RFC/profiles có thể có cơ chế tái sử dụng token, grant-specific policies và caching. Mô hình minh họa giả định AS đã cấp **hai AT audience-bound khác nhau** để tách resource.

### 9.1. Negative scenario: dùng AT_O tại Payments

```mermaid
sequenceDiagram
    participant U as Client
    participant P as Payments Resource Server
    participant AS as Authorization Server
    U->>P: POST /payments/charge + Bearer AT_O
    P->>AS: introspect AT_O (payments-rs credential)
    alt AS hạn chế token theo caller
        AS-->>P: active=false
    else AS trả metadata token active
        AS-->>P: active=true, aud=orders, scope=orders:read
    end
    P->>P: Không có token hợp lệ cho audience Payments
    P-->>U: Reject (không charge)
```

AS và RS có thể **từ chối theo các lớp khác nhau**, nhưng kết quả bảo mật phải giống nhau: **không thực hiện charge**. Không dùng `client_id=storefront-web` hoặc `sub=customer-123` để thay kiểm tra audience.

## 10. Gateway chung có nên xác minh token thay toàn bộ API?

Một kiến trúc phổ biến:

```mermaid
flowchart LR
    C[Client] --> G[API Gateway]
    G -->|/orders| O[Orders RS]
    G -->|/payments| P[Payments RS]
    G -->|/inventory| I[Inventory RS]
    G -.->|optional introspection| AS[Authorization Server]
    O -.->|own validation| AS
    P -.->|own validation| AS
    I -.->|own validation| AS
```

### 10.1. Kiểu A: xác minh tại từng RS (mô hình mặc định dễ kiểm toán)

- Gateway làm TLS termination, routing, HTTP rate limiting và WAF.
- Mỗi RS nhận access token, tự gọi AS/introspection hoặc verified cache đúng context.
- Mỗi RS kiểm tra own audience/scope/object policy.
- Một lỗi cấu hình ở Gateway không tự làm backend chấp nhận mọi request.

**Tradeoff:** Có thể trùng introspection khi một request đi qua nhiều lớp; cần cache/coordination mà vẫn bảo toàn ranh giới tin cậy.

### 10.2. Kiểu B: Gateway là enforcement point tập trung

Gateway xác minh token rồi truyền **verified identity context** sang backend. Mô hình này có thể hợp lệ khi:

1. Backend **chỉ nhận traffic từ Gateway tin cậy** (mTLS, network policy, identity-aware proxy).
2. Gateway có policy **đúng resource đích**, không validate audience chung một lần cho mọi routes.
3. Claims/identity từ Gateway đến backend được **bảo vệ tính toàn vẹn**, chống spoof/replay.
4. Backend vẫn thực thi **authorization của object/tenant và business actions**.
5. Các backend **không thể bị gọi trực tiếp** hoặc có cách xác minh token/context độc lập khi bị bypass.
6. Gateway không cho client gửi header giả như `X-User-Id`/`X-Scope` rồi tin đó là claims đã xác minh.

**Không dùng header `X-Authenticated-User: customer-123` làm bảo mật duy nhất nếu client có thể tự đặt header này.** Gateway phải xóa/ghi đè header do client đặt và backend phải bảo đảm nguồn nhận là gateway đã được xác thực. Cân nhắc signed/short-lived assertion hoặc service-authenticated context theo threat model.

### 10.3. Kiểu C: Gateway và RS cùng xác minh

Hai lớp kiểm tra audience/scope có thể tăng defense in depth nhưng tăng số AS calls. Nếu Gateway kiểm tra token cho Orders và RS cũng introspect cùng token:

- Có thể tăng latency và tải AS.
- Cache của Gateway không tự cung cấp kết quả đúng cho Payments.
- Cần xác định **mỗi lớp bảo vệ gì** và đo remote-call amplification.
- Mọi lớp phải thống nhất clock/exp/revocation SLO.

**Không giữ nguyên bearer token trong log hoặc tracing của gateway.** Gateway là điểm có khả năng thấy token của tất cả API, nên rủi ro dữ liệu/credential tập trung rất lớn.

## 11. Luồng Orders gọi Payments: không tự động forward `Authorization`

Đây là tình huống dễ gây **confused deputy**. Client gọi Orders bằng `AT_O`; Orders cần thực hiện một khoản thanh toán qua Payments.

```mermaid
sequenceDiagram
    autonumber
    participant U as Client
    participant O as Orders API
    participant AS as Authorization Server
    participant P as Payments API
    U->>O: POST /orders, Bearer AT_O
    O->>AS: introspect AT_O as orders-rs
    AS-->>O: active=true, aud=orders, scope=orders:write
    O->>O: Validate cart/tenant/owner
    Note over O: Cần gọi Payments, không relay AT_O
    O->>AS: Xin credential/token cho Payments theo policy
    AS-->>O: AT_P_for_orders, aud=payments
    O->>P: POST /payments, Bearer AT_P_for_orders
    P->>AS: introspect AT_P_for_orders as payments-rs
    AS-->>P: active=true, aud=payments, scope=payments:charge
    P->>P: Authorization + idempotency / fraud policy
    P-->>O: Payment result
    O-->>U: Order confirmation
```

**AT_P_for_orders phải được AS phát hành theo một flow được hỗ trợ và có policy phù hợp.** Không phải Orders được phép gọi token endpoint tùy ý để xin `payments:charge`. Trong môi trường service-to-service, AS có thể phát hành token qua `client_credentials` cho service account; nếu thực sự hành động **thay mặt user**, cần cơ chế delegation/token exchange với consent/actor semantics theo profile được hỗ trợ.

### 11.1. Vì sao không forward AT_O?

Nếu AT_O có audience Orders, Payments phải từ chối nó. Nếu Payments vẫn chấp nhận, thường có một trong các vấn đề:

- Payments **không kiểm tra audience**.
- AS cấp token multi-audience quá rộng.
- Gateway/RS chấp nhận token vì `sub`/client ID hợp lệ dù sai resource.
- Backend tin header identity từ một service không đáng tin.

**Forward bearer không phải delegation.** Một service giữ access token có thể replay credential; nó không tự có quyền thực hiện hành động nhạy cảm ở service khác.

### 11.2. Một service token riêng hay on-behalf-of token?

| Trường hợp | Cách thiết kế |
|---|---|
| Orders gọi Inventory đọc stock thay mặt chính service | Dùng token `client_credentials` có `aud=inventory` và `inventory:read` |
| Orders gọi Payments charge với sự ủy quyền liên quan user | Dùng grant/delegation hoặc token exchange được AS cho phép, ràng buộc actor/subject/resource/consent |
| Scheduled reconciliation chạy không có user request | Workload identity/service credential, không mượn user access token cũ |
| Payments callback đến Orders | Dùng sender-authenticated callback/service identity riêng; không recycle AT từ client |

Không thay user identity bằng `client_id` của Orders để “đóng giả người dùng” nếu payment policy cần user consent, MFA/step-up hoặc transaction approval.

## 12. RFC 8693: Token Exchange cho downstream API

**OAuth 2.0 Token Exchange (RFC 8693)** định nghĩa grant type `urn:ietf:params:oauth:grant-type:token-exchange` để một client có thể trình bày **subject token** và xin một token khác phù hợp với target resource/audience và policy AS. Đây là một lựa chọn phổ biến cho **on-behalf-of/delegation** trong mô hình nhiều API.

### 12.1. Request minh họa

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <ORDERS-SERVICE-CLIENT-CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange&
subject_token=<OPAQUE_AT_O>&
subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&
resource=https%3A%2F%2Fapi.example.test%2Fpayments&
scope=payments%3Acharge&
requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
```

**Các dấu xuống dòng ở form body để dễ đọc; request HTTP thực phải được encode đúng**. Ví dụ giả định AS hỗ trợ token exchange và Orders client được cho phép xin delegated token. AS có thể từ chối `invalid_target`, `invalid_scope` hoặc các lỗi OAuth khác theo policy.

### 12.2. Token exchange không phải “cấp lại toàn bộ quyền”

AS phải kiểm tra:

- Subject token còn hiệu lực và được phép exchange.
- Orders workload/caller được phép yêu cầu resource Payments.
- Requested scope/actor/subject hợp lệ trong delegation policy.
- Grant, user consent, transaction context và risk controls theo yêu cầu.
- Target Payments audience và TTL ngắn, sender binding nếu cần.
- Không đưa scope Orders sang Payments chỉ vì tên giống nhau.

**Token exchange không đảm bảo mọi AS triển khai cùng semantics delegation.** RFC 8693 là framework; cần contract rõ cho `act` (actor), `sub` (subject), permission narrowing, downstream cache và audit. Đừng nghĩ một `act` claim luôn được opaque introspection trả về; có thể cần extension theo AS profile.

### 12.3. AS trả delegated token

```json
{
  "access_token": "DUMMY_OPAQUE_AT_FOR_PAYMENTS",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 180,
  "scope": "payments:charge"
}
```

Trong ví dụ này token là **opaque** và Payments nhận diện quyền qua introspection. Không lấy giá trị `issued_token_type` làm bằng chứng audience; **Payments vẫn phải kiểm tra `aud` từ nguồn đã xác minh**.

## 13. Audience phải được kiểm tra tại chính RS

Đây là invariant quan trọng nhất trong mô hình nhiều API.

```text
Orders resource identifier   = https://api.example.test/orders
Payments resource identifier = https://api.example.test/payments

AT_P:
    active = true
    aud = https://api.example.test/payments
    scope = payments:charge

Orders receives AT_P:
    active = true
    aud != Orders
    => REJECT
```

### 13.1. Không dùng `scope` thay `aud`

Một token có `scope=orders:read` nhưng `aud=payments` **không được coi là token hợp lệ tại Orders**. AS có thể dùng generic scopes hoặc scope names không mang namespace; audience là **ranh giới độc lập**.

### 13.2. Không so audience bằng substring

Sai:

```java
String.valueOf(principal.getAttribute("aud")).contains("orders");
```

Hàm này có thể nhầm `https://attacker.example.test/orders-copy` hoặc `orders-backup` là Orders. Phải dùng **exact canonical identifier match** hoặc so membership trong collection được AS trả về theo contract.

### 13.3. Không tự suy từ `Host`/`X-Forwarded-Host`

Trong kiến trúc gateway, `Host` của HTTP request có thể bị rewrite, và `X-Forwarded-Host` có thể do attacker tự khai nếu proxy không loại bỏ. **Audience policy không được xây từ input request không đáng tin**. Cấu hình cố định expected audience cho mỗi logical resource hoặc chọn từ registry đã khóa cứng theo route bảo vệ.

## 14. Spring Security: Resource Server Orders kiểm tra audience

Với **Spring Boot 3.x / Spring Security 6.5+**, mỗi RS có thể chạy ứng dụng Spring Boot riêng và cấu hình introspection client identity riêng.

### 14.1. `application.yml` của Orders

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${ORDERS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    expected-audience: https://api.example.test/orders
```

**Không commit secret thật** và không dùng chung `ORDERS_INTROSPECTION_CLIENT_SECRET` với Payments/Inventory. AS phải giới hạn introspection caller identity/permissions, không chỉ kiểm tra secret đúng.

### 14.2. Decorator `OpaqueTokenIntrospector`

```java
package com.example.orders.security;

import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceBoundOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceBoundOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Trusted introspection MUST execute before any success is returned.
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);

        Object audiences = verified.getAttribute("aud");
        boolean allowed = expectedAudience.equals(audiences)
            || (audiences instanceof Collection<?> values
                && values.contains(expectedAudience));

        if (!allowed) {
            // Không ghi raw bearer token hoặc metadata nhạy cảm vào lỗi.
            throw new BadOpaqueTokenException("invalid_token");
        }
        return verified;
    }
}
```

**Vì sao delegate trước?** `aud` chỉ đáng tin sau khi AS đã xác minh token. **Nếu một token có `active:false`, delegate không được trả principal**; decorator không được bắt exception rồi bỏ qua.

### 14.3. Đăng ký introspector tại Orders

```java
package com.example.orders.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class OrdersIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector introspectorForOrders(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
            @Value("${app.security.expected-audience}")
            String expectedAudience) {

        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new AudienceBoundOpaqueTokenIntrospector(
            delegate, expectedAudience);
    }
}
```

Trong Spring Boot, một custom bean `OpaqueTokenIntrospector` có thể thay auto-configured bean. Phải **tự tạo verified delegate**; không được trả `DefaultOAuth2AuthenticatedPrincipal` từ raw input. Builder `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` có từ Spring Security 6.5; nếu dùng 6.0–6.4 cần API đúng phiên bản tương ứng. Không trộn Spring Security JAR/BOM khi nâng cấp.

### 14.4. SecurityFilterChain của Orders

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersSecurity {

    @Bean
    SecurityFilterChain ordersSecurityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

**Audience guard chạy trong introspector; scope policy chạy trong route authorization.** `OAuth2AuthenticatedPrincipal` và `BearerTokenAuthentication` không tự đảm bảo user được phép đọc **đơn hàng cụ thể**: service/domain layer vẫn phải kiểm tra `ownerId`, `tenantId`, trạng thái đơn và quyền nghiệp vụ.

**Lưu ý thiết kế HTTP:** Ví dụ chưa định nghĩa CSRF/CORS/session policy. Pure stateless Bearer API không dùng cookie-based authentication có thể dùng `SessionCreationPolicy.STATELESS` và CSRF policy được review; không tắt CSRF mù quáng khi ứng dụng còn cookie/session/browser-authenticated flows.

## 15. Payments và Inventory dùng cấu hình tương tự, không dùng chung bean

Đối với hai ứng dụng Spring Boot **triển khai độc lập**, giữ cùng class `AudienceBoundOpaqueTokenIntrospector` (library được review có thể tái sử dụng) nhưng inject **config riêng**:

| Trường | Orders RS | Payments RS | Inventory RS |
|---|---|---|---|
| `expectedAudience` | `https://api.example.test/orders` | `https://api.example.test/payments` | `https://api.example.test/inventory` |
| `client-id` | `orders-rs` | `payments-rs` | `inventory-rs` |
| `client-secret` | Secret Orders | Secret Payments | Secret Inventory |
| `scope prefix` | `orders:*` | `payments:*` | `inventory:*` |
| Độ nhạy ví dụ | Read/write orders | Charges/refunds | Stock reservations |

**Dùng một class chung không có nghĩa chia sẻ một bean hay một secret cho cả ba ứng dụng.** Các giá trị config phải được inject bởi deployment/secret manager riêng.

### 15.1. Một monolith chứa nhiều logical APIs

Nếu **một Spring Boot process** phục vụ `/orders/**` và `/payments/**` với **khác audience/credential**, đừng đặt một global introspector nhận mọi audience. Dùng **nhiều `SecurityFilterChain` có `securityMatcher` và `@Order`**, mỗi chain có own introspector/expected audience.

```java
package com.example.gatewayapi.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
public class LogicalResourcesSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain ordersChain(
            HttpSecurity http,
            @Qualifier("ordersIntrospector")
            OpaqueTokenIntrospector ordersIntrospector) throws Exception {
        return http
            .securityMatcher("/orders/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().hasAuthority("SCOPE_orders:read"))
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque ->
                    opaque.introspector(ordersIntrospector)))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain paymentsChain(
            HttpSecurity http,
            @Qualifier("paymentsIntrospector")
            OpaqueTokenIntrospector paymentsIntrospector) throws Exception {
        return http
            .securityMatcher("/payments/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().hasAuthority("SCOPE_payments:read"))
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque ->
                    opaque.introspector(paymentsIntrospector)))
            .build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain fallbackChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll())
            .build();
    }
}
```

**Đây là ví dụ bố cục filter chains, không phải hệ policy cuối cùng.** Phải cung cấp **hai bean có tên** `ordersIntrospector` và `paymentsIntrospector` (mỗi bean chứa verified delegate, expected audience và introspection credential riêng) theo `@Qualifier` trên; nếu chưa cung cấp, ứng dụng không thể chạy. Hai rule `hasAuthority(...)` blanket chỉ để minh họa phân biệt audience: trong production phải map mỗi HTTP method/route tới scopes đúng và có object permission.

**Không khai báo đồng thời security chain độc lập của Orders ở mục 14 và multi-chain ở mục 15 trong cùng một Spring context**; chúng là hai topology thay thế nhau.

## 16. Cần issuer validation ở đâu khi có nhiều AS?

`aud` trả lời “token dành cho resource nào”; `iss` trả lời “authority nào phát hành token” khi metadata/profile cung cấp. Trong một hệ đa AS, không được chấp nhận token từ bất kỳ endpoint nào client chỉ định.

```text
Trusted AS A = https://auth.customer.example.test
Trusted AS B = https://auth.staff.example.test

Orders RS supports both only if explicitly configured.
Token from unknown AS C => REJECT.
```

Một opaque token không có header `iss` đáng tin để RS tự route mà chưa xác minh. **Không decode raw token để chọn endpoint**. Các chiến lược đáng tin:

1. Sử dụng **resource/tenant routing đã được hạ tầng xác thực và khóa chặt** để chọn AS.
2. Có một **AS broker/central introspection endpoint** đáng tin chịu trách nhiệm định tuyến và xác minh nguồn token.
3. Nếu buộc phải thử nhiều trusted AS, giới hạn rõ endpoints/quota/attempts và tránh dò token ở nhiều issuer một cách tùy tiện (privacy, DoS, confused issuer); kiểm chứng metadata issuer/source sau khi xác minh.

### 16.1. Không chấp nhận `iss` chỉ từ untrusted HTTP header

Sai:

```text
POST /orders/123
Authorization: Bearer AT1
X-Issuer: https://some-host-attacker.example
RS introspects at X-Issuer
```

Đây là rủi ro SSRF và token disclosure: RS có thể gửi **raw bearer access token** tới URL do attacker sở hữu. Chỉ gọi allowlisted AS URLs từ configuration/registry đáng tin.

## 17. Nhiều tenant trên cùng API: audience và tenant phải phối hợp

Một RS có thể phục vụ nhiều tổ chức:

```text
Orders API:
  /tenants/blue/orders/123
  /tenants/red/orders/456

Token:
  aud       = https://api.example.test/orders
  sub       = customer-123
  tenant_id = blue
  scope     = orders:read
```

**Token đúng audience Orders chưa chắc được đọc dữ liệu tenant Red.** Có hai kiểu ràng buộc thường thấy:

1. **Audience chung + tenant claim/authorization:** `aud=orders`, token metadata có `tenant_id`/grant, business policy bảo vệ object.
2. **Audience riêng theo tenant/resource:** `aud=https://api.example.test/tenants/blue/orders` nếu AS/RS đã thiết kế resource indicators cụ thể theo tenant.

RFC 8707 lưu ý với resource chứa dữ liệu tenant, URI resource đủ cụ thể có thể giúp ngăn token được dùng sai tenant. Tuy nhiên **chỉ thêm tenant vào audience không thay kiểm tra quyền object**. Cách lựa chọn tùy multi-tenant threat model, số tenant, URI stability và AS policy.

### 17.1. Tenant từ token phải do nguồn tin cậy cấp

Không chấp nhận:

```text
X-Tenant-Id: red
Authorization: Bearer AT_blue
=> cho truy cập Red vì header ghi red
```

Nếu client gửi tenant ID ở URL/header để chọn dữ liệu, RS phải đối chiếu nó với **tenant membership/grant được AS xác minh** và object policy; không lấy giá trị client gửi thay verified tenant.

### 17.2. Subject collisions giữa AS/tenant

Hai hệ có thể cùng có `sub=123` nhưng đại diện hai người khác nhau. Audit/authorization nên định danh subject theo **issuer + tenant + subject**, theo contract; không lưu cache global chỉ bằng `sub`.

### 17.3. Tenant switch không đồng nghĩa giữ nguyên token

Người dùng chuyển từ tenant Blue sang Red trong UI. Client không thể lấy `AT_blue` rồi chỉ thay `X-Tenant`; cần token/grant tương ứng hoặc policy AS cho phép tenant Red, cùng kiểm tra tại RS. Nếu AS hỗ trợ token exchange hoặc token mới cho tenant, scope và audience phải được xác định lại.

## 18. Cache introspection không được chia sẻ mù quáng giữa các RS

Opaque introspection cho phép RS cache response trong thời gian có giới hạn để giảm latency và AS load, nhưng caching tạo **revocation window** và rủi ro **cross-resource confusion**.

### 18.1. Ví dụ sai khi dùng shared Redis

```text
Redis shared key = SHA256(raw_access_token)

Orders introspects AT1:
  AS (orders-rs caller) -> active=true, scope=orders:read, aud=orders
  Redis[hash(AT1)] = principal_orders

Payments receives AT1:
  Redis[hash(AT1)] -> principal_orders
  BAD: payment code checks only authenticated=true
```

**Hai sai lầm chồng lên nhau:**

- Cache không ràng buộc **caller/issuer/resource/policy context**.
- Payments không kiểm tra audience và scope của chính mình.

### 18.2. Cache key có ngữ cảnh

```text
verified_cache_namespace =
  trusted_AS_id
  + introspection_caller_id
  + expected_resource_audience
  + tenant/policy_version_when_required
  + HMAC_k("opaque-introspection:v1:" || raw_token)
```

Đây là **sơ đồ khái niệm**, không phải raw Redis key cụ thể. HMAC key phải được quản lý riêng, domain separation và rotation; không ghi raw bearer token làm Redis key hoặc log. Nếu AS trả metadata khác nhau theo caller, **introspection caller identity cũng phải đi vào cache context**.

### 18.3. Cái gì có thể cache?

| Đối tượng | Điều kiện |
|---|---|
| **Verified introspection result** | Active đã được AS xác minh, exp/audience/policy hợp lệ, TTL đúng |
| **Mapped principal/authorities** | Chỉ khi gắn issuer/resource/policy version và cần giữ dữ liệu tối thiểu |
| **Negative `active:false`** | TTL rất ngắn nếu policy cho phép; tránh token vừa cấp bị replica lag |
| **Raw access token** | Không lưu làm key/log; nếu bắt buộc trong protected memory, giới hạn lifetime và quyền truy cập |
| **OAuth Authentication object nguyên vẹn** | Không nên persist dài hạn vì có thể chứa credential và PII |
| **DPoP proof hoặc mTLS certificate validation verdict** | Không coi cached token metadata là proof hợp lệ cho request mới |

### 18.4. TTL không vượt expiration

```text
positive_ttl = min(configured_ttl, max(0, token_exp - now))
```

Ví dụ token còn 2 giây, cache policy 10 giây → **cache tối đa 2 giây**. RFC 7662 nêu rõ khi response có `exp` thì **không cache vượt `exp`**. Với token không có `exp`, không mặc định cache vĩnh viễn; cân nhắc yêu cầu AS cung cấp expiration theo RS contract hoặc cấu hình TTL cực ngắn theo policy.

### 18.5. Scope/audience có thể khác nhau theo RS caller

AS theo RFC 7662 có thể giới hạn metadata theo RS, ví dụ Orders chỉ thấy `orders:read`, Payments chỉ thấy `payments:charge` nếu token có multi-audience. Một shared cache trả full metadata cho tất cả RS có thể làm lộ quyền/dữ liệu không cần thiết. **Không cache và forward mọi claims của một token cho toàn hệ**, kể cả khi token active.

## 19. Revocation trong hệ nhiều API

AS có thể revoke:

- **Một access token cụ thể**.
- **Một refresh token/grant family** theo policy.
- **Toàn bộ grant của một client/user**.
- **Toàn bộ phiên/thiết bị hoặc security epoch** khi có sự cố.
- **RS introspection caller credential** khi chính service secret bị lộ.

Không nhầm **revoke bearer token** và **revoke quyền introspection caller**. Nếu secret `payments-rs` bị lộ, AS cần rotate/revoke secret đó mà không nhất thiết logout toàn bộ user của Orders.

### 19.1. Revocation đơn token ảnh hưởng API nào?

```text
AT_O revoked -> Orders phải chặn AT_O sau freshness bound
AT_P vẫn active -> Payments có thể tiếp tục nếu AS policy không revoke grant chung
```

Nếu dùng multi-audience `AT_SHARED`, revoke nó có thể ảnh hưởng **tất cả** resource nhận token đó; client sẽ cần token mới theo grant/policy. Thiết kế token riêng giúp giảm phạm vi ảnh hưởng khi cần xử lý sự cố.

### 19.2. Cửa sổ revoke-to-denial khác nhau giữa RS

```mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant O as Orders Cache
    participant P as Payments Cache
    participant I as Inventory Cache
    Note over AS: t0: revoke shared AT
    AS-->>O: Cache invalidation/event nếu có
    AS-->>P: Cache invalidation/event nếu có
    AS-->>I: Cache invalidation/event nếu có
    Note over O: TTL Orders = 3s
    Note over P: TTL Payments = 0s
    Note over I: TTL Inventory = 10s
    O->>AS: Introspect sau TTL / invalidation
    AS-->>O: active=false
    P->>AS: Introspect request tiếp
    AS-->>P: active=false
    I->>AS: Introspect sau TTL / invalidation
    AS-->>I: active=false
```

Đây là **kịch bản minh họa**: TTL khác nhau khiến các RS có thể từ chối ở thời điểm khác nhau nếu không có invalidation. Cần định nghĩa **revocation-to-denial SLO theo từng API và toàn bộ hệ**.

### 19.3. Không “serve stale” khi AS outage

Một cached `active:true` đã quá TTL không trở nên hợp lệ chỉ vì AS trả 503/timeout. Khi không thể xác minh bằng nguồn tin cậy, **fail closed**. Với Payments quyền cao, có thể giảm positive TTL và yêu cầu kiểm tra token state gần thời điểm action, chấp nhận đánh đổi latency/availability.

## 20. Vùng/cluster khác nhau: consistency và sự cố AS

Các RS thường chạy multi-region để đạt availability, còn token/grant store có thể có replica lag hoặc eventual consistency:

```text
AS region A: revoke AT1 at t0
AS region B: chưa nhận revocation tại t0 + delta
Orders RS region B: introspect qua AS-B
AS-B có thể tạm trả active=true nếu replication lag
```

**Không có công thức chung đảm bảo tức thời nếu state replication không đủ mạnh**. Thiết kế an ninh phải ghi rõ:

1. Source-of-truth token/grant status.
2. Consistency model của token store và index/cache.
3. Multi-region propagation budget.
4. Positive cache TTL của mỗi RS.
5. Failover và yêu cầu không resurrect token revoked khi restore backup.
6. Revocation-to-denial SLO end-to-end.

### 20.1. Tránh token resurrect sau restore

Nếu một Redis snapshot cũ còn trạng thái `ACTIVE` trong khi revoke vừa diễn ra, failover/restore có thể làm token từng bị chặn xuất hiện lại. Dùng durable revocation record/epoch/tombstone và kế hoạch reconciliation theo threat model. Không coi việc “Redis đang chạy” là bằng chứng trạng thái bảo mật mới nhất.

### 20.2. AS outage ảnh hưởng tất cả API hay chỉ một API?

Một shared AS là **shared dependency**; outage có thể làm Orders, Payments, Inventory không xác minh được token mới. Nhưng không nhất thiết mọi API có cùng mức tác động:

| API | Cache policy ví dụ | Kết quả khi AS mất kết nối |
|---|---|---|
| Orders | Positive cache ngắn | Cache hit còn hạn có thể phục vụ; miss fail closed |
| Payments | Không cache hoặc TTL cực ngắn | Hầu hết request cần AS, fail closed |
| Inventory read | Cache rất ngắn nếu policy cho phép | Cache hit còn hạn tiếp tục, miss bị từ chối |
| Public catalog không Bearer | Không dùng introspection | Có thể tiếp tục hoạt động nếu các dependency khác khỏe |

Không tuyên bố `opaque token` “không scale được” hay `JWT` “luôn tốt hơn”: mỗi mô hình có đánh đổi state consistency, privacy, revocation và availability. Thiết kế theo SLO và mức độ nhạy cảm của API.

## 21. Remote-call resilience khi nhiều RS cùng gọi một AS

Vấn đề không chỉ là **mỗi RS retry đúng**; nhiều RS retry đồng thời có thể tạo **retry storm tập trung**.

```mermaid
flowchart TD
    O[Orders pods] --> L[AS Introspection]
    P[Payments pods] --> L
    I[Inventory pods] --> L
    L --> T[(Token Store)]
    L --> E{AS overloaded?}
    E -->|429/5xx| R[RS retry budgets, jitter, fail closed]
    E -->|Healthy| V[Verified metadata]
```

### 21.1. Phân lớp bảo vệ

| Cấp | Cơ chế | Mục tiêu |
|---|---|---|
| Gateway/Ingress | Rate limit, WAF, token length limits | Chặn token spraying/abuse trước AS |
| RS egress | Token bucket, concurrency bulkhead, bounded queue | Không làm RS cạn threads/socket |
| RS introspection client | Timeout/deadline, retry budget, jitter, circuit breaker | Giảm retry amplification |
| AS ingress | Per-introspection-caller quota, global limits | Một RS không chiếm cả AS |
| Token store | Read quotas, TTL/index, replica consistency | Tránh hot keys và state corruption |
| Cache/single-flight | Coalesce same token/context, short TTL | Giảm duplicate calls mà giữ revoke window |

### 21.2. Không gộp `active:false` và AS HTTP 429

| AS result | Ý nghĩa | RS behavior |
|---|---|---|
| `200 active=true` | Token được AS chấp nhận | Kiểm tra aud/scope/object |
| `200 active=false` | Token không active / RS không được biết token | Auth failure, không tạo principal |
| `401` tại introspection endpoint | Credential RS caller sai/hết quyền | Alert integration, không coi AT user invalid |
| `429` | AS/caller vượt rate quota | Dependency busy, không cấp principal |
| `500/503/timeout` | Không có verified result mới | Fail closed, bounded retry nếu policy cho phép |
| Bad JSON / TLS failure | Không có kết quả tin cậy | Fail closed |

**HTTP 429 tại AS không đồng nhất HTTP 429 cho client public API**: AS có thể rate limit theo `payments-rs` service credential chung, không phải từng user. RS có thể trả lỗi dependency theo contract (ví dụ 503); status thực tế cần cấu hình Spring Security filter-layer handling.

### 21.3. Quota fairness theo RS

Một mô hình phân bổ công suất minh họa:

```text
AS total safe limit        = 1,000 introspections/s
Orders RS reserved quota   = 350/s
Payments RS reserved quota = 350/s
Inventory RS reserved      = 150/s
Shared spare budget        = 150/s
```

Không coi đây là thông số chuẩn. Khi thêm replicas, **tổng quota cluster không được nhân tùy ý theo số pods**. AS nên có per-caller/global limiter như hàng rào cuối, RS nên có egress admission để bảo vệ chính mình.

### 21.4. `Retry-After` không cấp quyền

AS trả `429 Retry-After: 2` không nghĩa token sẽ active sau 2 giây. Nếu deadline còn 100 ms, không giữ thread chờ 2 giây; trả service error phù hợp. Nếu retry trong budget, mỗi **HTTP attempt** phải tiêu quota, có backoff+jitter và không tạo principal khi không xác minh được.

## 22. Sender-constrained tokens: chống dùng chéo khi token bị lộ

Đối với opaque AT dùng **Bearer** (RFC 6750), ai có chuỗi token có thể trình bày lại nếu không có ràng buộc khác. Token riêng audience giảm rủi ro cross-resource nhưng không chống replay **trong cùng audience**.

### 22.1. DPoP (RFC 9449)

AS/RS có thể dùng DPoP-bound AT. Introspection metadata có thể chứa `cnf.jkt` — thumbprint của public key.

```json
{
  "active": true,
  "aud": "https://api.example.test/orders",
  "scope": "orders:write",
  "cnf": {
    "jkt": "<JWK-THUMBPRINT>"
  }
}
```

**RS vẫn phải kiểm tra proof của request hiện tại**: chữ ký/key binding, `htm`, `htu`, `iat`, `jti`/replay defense, `ath` và nonce khi áp dụng. Cấu hình Spring Security `opaqueToken()` đơn lẻ **không tự bảo đảm DPoP end-to-end**. Không tự hạ token DPoP thành bearer khi proof thiếu.

### 22.2. mTLS certificate-bound AT (RFC 8705)

Token có thể gắn `cnf["x5t#S256"]` với certificate; RS phải xác minh client certificate/connection identity và thumbprint. Nếu Gateway kết thúc TLS, cần **trustworthy certificate forwarding context** theo architecture; không tin header `X-Client-Cert` do client Internet tự đặt.

### 22.3. Audience và sender binding là hai lớp độc lập

```text
allow =
  token.active
  AND token.aud includes this RS
  AND token.scope permits operation
  AND proof/certificate matches cnf when constrained
  AND object/tenant policy permits
```

Một token multi-audience có DPoP giảm rủi ro khi chỉ chuỗi token bị lộ, nhưng **không biến multi-audience thành least privilege**. Nếu private key/actor bị compromise hoặc các RS cùng giữ credential, vẫn cần ranh giới quyền và audit.

## 23. Privacy: mỗi RS chỉ nên biết thông tin cần thiết

Opaque token giúp hạn chế việc nhúng claims đọc được trực tiếp vào credential trình bày cho API. Nhưng **introspection response vẫn có thể chứa dữ liệu cá nhân**:

```json
{
  "active": true,
  "sub": "customer-123",
  "client_id": "storefront-web",
  "scope": "orders:read",
  "aud": "https://api.example.test/orders",
  "exp": 1893456000,
  "tenant_id": "blue"
}
```

AS nên hỗ trợ **minimize metadata per RS caller**. Orders không cần payment-card identifiers/permissions; Inventory không nhất thiết cần customer email; Payments không cần full Orders history. Không trả toàn bộ `OAuth2AuthenticatedPrincipal#getAttributes()` từ controller hay log.

### 23.1. Không biến shared introspection thành “metadata oracle”

Nếu `orders-rs` có thể introspect mọi AT và nhận thông tin đầy đủ của users toàn hệ, một compromise ở Orders có thể gây rò rỉ dữ liệu dù attacker không truy cập trực tiếp Payments. AS cần:

- Authenticate caller.
- Authorize caller để introspect token/resource tương ứng.
- Giới hạn response claims.
- Rate limit và audit theo RS identity.
- Trả `active:false` cho token không được caller biết theo RFC 7662.

### 23.2. Telemetry không chứa raw Bearer

Không log:

```text
Authorization: Bearer <RAW_AT>
token=<RAW_AT>
client_secret=<RS_SECRET>
full_principal_attributes={...}
```

Log **event code, RS ID, issuer alias, audience alias, request ID, decision category, latency**, không dùng token/subject/email làm high-cardinality metrics labels. Nếu cần correlation token, có thể dùng HMAC fingerprint bí mật nội bộ có retention/access controls, không dùng raw token làm key.

## 24. Các nguyên tắc xử lý lỗi khi nhiều API có chung dependency

Một RS gọi introspection có hai loại thất bại cần phân biệt:

- **Token verdict:** AS xử lý request thành công và kết luận `active:false`; hoặc RS bác bỏ audience/scope theo policy.
- **Dependency failure:** RS không thể thu được kết quả xác minh tin cậy do AS 401 caller credential, 429 quota, 5xx, timeout, TLS hoặc malformed response.

### 24.1. Ma trận lỗi theo từng lớp

| Lớp | Lỗi | Cách hiểu | Kết quả an toàn |
|---|---|---|---|
| Bearer filter | Không có AT trên route private | Chưa xác thực | 401/challenge theo policy |
| Bearer filter | AT sai định dạng | Không có bearer hợp lệ | 401 với header phù hợp |
| AS introspection | `200 active:false` | Token không được AS chấp nhận/caller không được biết | Không tạo principal |
| AS introspection | `401` | RS caller không xác thực/không được phép | Integration error, fail closed |
| AS introspection | `429` | RS caller/AS vượt quota | Dependency busy, fail closed |
| AS introspection | `503`/timeout | Không nhận được verdict | Fail closed |
| AS introspection | Invalid JSON | Không thể tin claims | Fail closed |
| RS audience guard | Token active nhưng `aud` sai | Token dùng nhầm API | Reject authentication/policy |
| RS route scope | Token active đúng aud nhưng thiếu scope | Không đủ quyền | Thường 403 |
| Domain authorization | Token active đúng aud/scope nhưng sai tenant/order | Không có quyền trên object | 403/404 theo disclosure policy |
| Sender proof | Token bound nhưng proof/cert không khớp | Không chứng minh possession | Reject |
| Backend network | Gọi trực tiếp bypass gateway | Không đủ trusted context | Reject/deny route |

**Không gom mọi loại lỗi thành `BadOpaqueTokenException("invalid_token")` trong custom HTTP client.** AS 401/429/503 có ý nghĩa vận hành khác `active:false`. Tuy nhiên **HTTP response ra client** cần được thiết kế và test tại **security filter layer**: exception translation của từng phiên bản Spring có thể khác, không mặc định luôn trả `503` chỉ vì dependency bận.

### 24.2. Lỗi của một RS không được làm mất ranh giới của RS khác

Nếu credential introspection của `payments-rs` hết hạn, chỉ Payments có thể mất khả năng xác minh. Không được chuyển sang dùng `orders-rs` credential để lấy metadata Payments vì “Orders vẫn hoạt động”, trừ khi AS đã thiết kế một failover identity/authority cụ thể, có audit và quyền tối thiểu. Mục tiêu là **cô lập blast radius** chứ không cố cho mọi API chạy bằng một superuser credential.

## 25. Test unit cho audience-bound introspector

Tách **logic audience check** khỏi HTTP transport giúp kiểm thử nhanh và quyết đoán. Có thể dựng một `OpaqueTokenIntrospector` fake trong **unit test** để giả lập verified metadata.

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudienceBoundOpaqueTokenIntrospectorTest {

    private static final String ORDERS =
        "https://api.example.test/orders";
    private static final String PAYMENTS =
        "https://api.example.test/payments";

    @Test
    void acceptsOrdersTokenForOrdersAudience() {
        OAuth2AuthenticatedPrincipal verified = principal(
            List.of(ORDERS), "orders:read");
        OpaqueTokenIntrospector fakeVerified = token -> verified;

        var guard = new AudienceBoundOpaqueTokenIntrospector(
            fakeVerified, ORDERS);

        var result = guard.introspect("FAKE_AT_FOR_UNIT_TEST_ONLY");
        assertEquals("customer-123", result.getName());
    }

    @Test
    void rejectsPaymentsTokenAtOrdersEvenIfActive() {
        OAuth2AuthenticatedPrincipal verified = principal(
            List.of(PAYMENTS), "orders:read");
        OpaqueTokenIntrospector fakeVerified = token -> verified;

        var guard = new AudienceBoundOpaqueTokenIntrospector(
            fakeVerified, ORDERS);

        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("FAKE_PAYMENTS_AT"));
    }

    @Test
    void rejectsMissingAudience() {
        OpaqueTokenIntrospector fakeVerified = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "customer-123",
                Map.of("sub", "customer-123"),
                List.of());

        var guard = new AudienceBoundOpaqueTokenIntrospector(
            fakeVerified, ORDERS);

        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("FAKE_MISSING_AUD"));
    }

    private static OAuth2AuthenticatedPrincipal principal(
            List<String> audience, String scope) {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "customer-123",
            Map.of(
                "sub", "customer-123",
                "aud", audience,
                "scope", List.of(scope)),
            List.of(new SimpleGrantedAuthority("SCOPE_" + scope)));
    }
}
```

**Đây là unit test của decorator**, không chứng minh RFC 7662 đã chạy. `fakeVerified` tạo principal giả **chỉ để test**; production tuyệt đối phải dùng trusted AS introspector. Đặc biệt test `rejectsPaymentsTokenAtOrdersEvenIfActive` cố ý đặt `SCOPE_orders:read` trên principal có `aud=payments` để chứng minh **scope đúng không cứu audience sai**.

### 25.1. Những case audience cần test thêm

```text
aud = "https://api.example.test/orders"    => ACCEPT
aud = ["https://api.example.test/orders"]  => ACCEPT
aud = ["https://api.example.test/orders",
       "https://api.example.test/payments"] => Policy-specific; can ACCEPT
aud = "https://api.example.test/orders-v2" => REJECT
aud = "https://api.example.test/payments"  => REJECT
aud = null / absent                       => REJECT
aud = 123 / object                        => REJECT
```

**Một token có cả Orders và Payments trong `aud` có thể qua check `expectedAudience` ở cả hai RS nếu AS đã phát hành multi-audience token**. Test này minh họa đúng semantics của audience matching; nó **không tuyên bố multi-audience luôn nên được cấp**.

### 25.2. Test exception propagation

```java
@Test
void preservesDelegateAuthenticationFailure() {
    OpaqueTokenIntrospector fakeRejected = token -> {
        throw new BadOpaqueTokenException("invalid_token");
    };
    var guard = new AudienceBoundOpaqueTokenIntrospector(
        fakeRejected, "https://api.example.test/orders");

    assertThrows(BadOpaqueTokenException.class,
        () -> guard.introspect("FAKE_REVOKED_AT"));
}
```

Đoạn test này có thể đặt trong class JUnit phía trên; các import đã có. Mục tiêu là **không biến exception từ AS validation thành authenticated principal**.

## 26. Test controller và scope: `MockMvc opaqueToken()`

`spring-security-test` có request post-processor `opaqueToken()` để đưa test Authentication vào MVC request. Nó phù hợp test **authorization route/method**:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersRouteTest {

    @Autowired MockMvc mvc;

    @Test
    void readEndpointAllowsOrdersReadAuthority() throws Exception {
        mvc.perform(get("/api/orders/123").with(
            opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
          .andExpect(status().isOk());
    }

    @Test
    void readEndpointDeniesMissingScope() throws Exception {
        mvc.perform(get("/api/orders/123").with(
            opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_inventory:read"))))
          .andExpect(status().isForbidden());
    }
}
```

**Điều kiện:** Có controller/fixture `GET /api/orders/123` và test data cho phép truy cập object. Trong ứng dụng thật còn owner/tenant authorization; nếu fixture trả status khác theo business thì thay assertion tương ứng.

**Giới hạn quan trọng:** `opaqueToken()` dựng authenticated principal trong MockMvc, có thể **bỏ qua HTTP introspection và custom audience guard**. Vì vậy:

- Test này **không chứng minh** AS đã trả `active:true`.
- Không chứng minh Orders đang dùng `orders-rs` secret.
- Không chứng minh token Payments bị audience decorator từ chối.
- Không chứng minh status khi AS 429/timeout.

**Phải có HTTP integration test riêng** với Bearer header thực và AS stub để kiểm tra các điều trên.

## 27. HTTP integration test nhiều API với AS stub

Để chứng minh topology thực, chạy **Orders RS và Payments RS test apps** (hoặc hai independent filter chains trong một test app) và một **mock AS introspection endpoint**. Giữ các component sau thật:

```mermaid
sequenceDiagram
    autonumber
    participant T as Integration Test Client
    participant O as Orders RS
    participant P as Payments RS
    participant A as Mock AS /introspect
    T->>O: Bearer FAKE_AT_O
    O->>A: POST token=FAKE_AT_O as orders-rs
    A-->>O: active=true, aud=orders, scope=orders:read
    O-->>T: Allowed by scope/object fixture
    T->>P: Bearer FAKE_AT_O
    P->>A: POST token=FAKE_AT_O as payments-rs
    A-->>P: active=true, aud=orders, scope=orders:read
    P-->>T: Rejected: wrong audience
    T->>P: Bearer FAKE_AT_P
    P->>A: POST token=FAKE_AT_P as payments-rs
    A-->>P: active=true, aud=payments, scope=payments:read
    P-->>T: Allowed if scope/object fixture permits
```

### 27.1. Positive test của Orders

Mock AS trả:

```json
{
  "active": true,
  "sub": "customer-123",
  "client_id": "storefront-web",
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "exp": 1893456000
}
```

Assertions:

1. Orders nhận đúng một HTTP `Authorization: Bearer FAKE_AT_O`.
2. `orders-rs` gọi AS qua TLS/test transport cấu hình đúng.
3. Form có `token=FAKE_AT_O`, AS caller authentication dùng **credential riêng của Orders**.
4. Orders kiểm tra audience và `SCOPE_orders:read`.
5. Business fixture kiểm tra owner/tenant của order, không chỉ scope.
6. No raw token/secret xuất hiện trong log hay response.

### 27.2. Negative test: Payments nhận AT_O

Mock AS có thể trả `active:false` cho `payments-rs` hỏi AT_O, hoặc trả `active:true`/`aud=orders`. Test cả hai:

- **AS policy check:** `active:false` → không tạo principal.
- **RS defense in depth:** `active:true`, `aud=orders` → audience guard của Payments từ chối.

Đảm bảo Payments controller **không thực hiện giao dịch**. Không cho kết quả này bị “sửa” bằng cách thêm `orders:read` vào payments whitelist.

### 27.3. AS client credentials test

Stub kiểm tra:

```text
Orders introspection caller = orders-rs / secret-orders-test
Payments introspection caller = payments-rs / secret-payments-test
Inventory introspection caller = inventory-rs / secret-inventory-test
```

Nếu Payments bị cấu hình nhầm secret Orders, AS stub phải từ chối đúng policy. Không xây stub “chấp nhận mọi Basic credential” rồi kết luận phân tách RS identity an toàn.

### 27.4. AS lỗi không có credential thay thế

Mock AS trả HTTP `401` khi Payments dùng sai introspection secret: **không được** tự động chuyển sang `orders-rs` secret hoặc tạo principal cũ. Ghi `AS_CALLER_AUTH_FAILED`, fail closed, xử lý lỗi outward theo contract và alert vận hành.

### 27.5. Một API bị revoke không kéo theo toàn bộ hệ

Nếu AS revoke `AT_O` nhưng `AT_P` vẫn active theo policy:

- Orders từ chối `AT_O` sau TTL/invalidation.
- Payments vẫn có thể cho `AT_P` phù hợp đi tiếp.
- Không tự logout/revoke `AT_P` trừ khi AS thu hồi **grant family/session** liên quan.

Ngược lại khi revoke **grant chung**, AS có thể làm nhiều AT inactive; test cả trường hợp đó.

## 28. Kiểm thử service-to-service và token exchange

Đối với flow Client → Orders → Payments:

| Bước | Input | Kỳ vọng |
|---|---|---|
| Client gọi Orders | `AT_O` aud Orders | Orders introspect và check `orders:write` |
| Orders cố relay AT_O sang Payments | `AT_O` aud Orders | Payments từ chối |
| Orders xin delegated token | RFC 8693 request với target Payments | AS kiểm tra source grant, caller, target, scope |
| AS từ chối exchange | Không đủ grant/consent | Orders không tự tạo `AT_P` |
| AS cấp `AT_P` | Aud Payments, scope bị thu hẹp | Payments introspect, check scope/subject/actor |
| Token exchange trả multi-aud ngoài policy | Aud có resource khác | RS/token-broker policy từ chối hoặc yêu cầu AS sửa |
| Đúng token nhưng wrong tenant | Subject tenant không có quyền order | Business layer từ chối |
| User AT hết hạn trước exchange | `AT_O` inactive | AS không cấp delegated token |
| Delegated token hết hạn | `exp` đã qua | Payments từ chối; không extend tại RS |
| Service secret bị lộ | Orders client compromise | Revoke/rotate service credential, điều tra issued tokens |

**Không giả định token exchange được tất cả AS hỗ trợ hoặc mặc nhiên có “on-behalf-of” semantics giống nhau.** Hợp đồng AS phải mô tả rõ cách bảo toàn/thu hẹp quyền, `sub`/`act` mapping, đối tượng consent, actor identity và audit trail.

### 28.1. Token exchange và idempotency là hai vấn đề khác nhau

Một payment API có thể nhận delegated token hợp lệ nhưng client retry `POST /payments/charge` hai lần. OAuth authentication **không bảo đảm idempotency giao dịch**. Payments vẫn cần idempotency keys, transaction state, fraud/risk controls và audit để tránh charge trùng. Không gọi lại token exchange để “sửa” giao dịch đã bị duplicate.

## 29. Kiểm tra gateway và đường gọi trực tiếp

Các test phải chứng minh **không thể bỏ qua gateway**:

```text
Public gateway -> Orders  : allowed via mTLS/policy
Untrusted host -> Orders  : blocked by network policy and/or RS auth
Public gateway -> Payments: allowed via policy
Orders -> Payments       : must use appropriate service/delegated token
User -> Internal RS      : blocked unless explicitly exposed
```

### 29.1. Header spoofing

Đưa request giả:

```http
GET /orders/123 HTTP/1.1
X-Authenticated-User: admin
X-Tenant-ID: red
X-Scope: payments:refund
```

**Nếu API cho truy cập chỉ vì các header trên, kiến trúc đã hỏng ranh giới xác thực.** Header identity chỉ có thể được dùng nếu do một Gateway đã xác thực ghi và transport đến backend được bảo vệ, với quy tắc loại bỏ client-supplied values và backend không accessible bypass.

### 29.2. Path/route confusion

Kiểm thử `/orders`, `/orders/`, `/orders%2f...`, case-sensitivity, route rewriting và forwarded prefixes để chắc request **không khớp nhầm security chain**. Với nhiều `SecurityFilterChain`, thiếu catch-all deny policy có thể khiến một path không đi qua chain. Kiểm tra matcher order bằng integration test, không chỉ code review.

### 29.3. Không chấp nhận token bằng service mesh identity một mình

mTLS giữa microservices có thể chứng minh workload caller, nhưng **không tự ủy quyền nghiệp vụ thay user**. Nếu Payments cần user consent hoặc transaction-specific permission, phải có grant/delegation còn hạn; service mesh identity là một lớp bổ sung, không thay OAuth token policy.

## 30. Token store và introspection policy khi nhiều RS dùng chung AS

AS cần mô hình dữ liệu đủ để quyết định **token có còn active đối với caller/resource này không**. Dưới đây là **schema khái niệm**, không phải schema bắt buộc trong OAuth 2.0:

```json
{
  "token_key_hmac": "INTERNAL_HMAC_FINGERPRINT",
  "token_type": "access_token",
  "grant_id": "grant-123",
  "client_id": "storefront-web",
  "subject_id": "customer-123",
  "issuer_id": "trusted-as",
  "audiences": ["https://api.example.test/orders"],
  "scopes": ["orders:read"],
  "tenant_id": "blue",
  "issued_at_epoch_seconds": 1893451200,
  "expires_at_epoch_seconds": 1893456000,
  "state": "ACTIVE",
  "security_epoch": 42
}
```

**Không lưu raw bearer AT nếu không cần**; tra cứu bằng HMAC fingerprint được quản lý khóa và domain separation, xử lý conditional writes/token expiration/revocation theo datastore policy. Các dữ liệu `security_epoch`, `tenant_id`, `grant_id` chỉ là **extension/application design**, không phải fields bắt buộc của RFC 7662.

### 30.1. Introspection policy của AS

```text
introspect(raw_access_token, authenticated_rs_caller):

    require rs_caller is trusted and allowed to use introspection
    apply caller/global rate and concurrency limits

    record = lookup_access_token_with_secure_key(raw_access_token)

    if no_record:
        return {"active": false}
    if record.type != "access_token":
        return {"active": false}
    if record.state != "ACTIVE":
        return {"active": false}
    if now >= record.expires_at:
        return {"active": false}
    if grant/client/account policy is disabled or revoked:
        return {"active": false}
    if not rs_caller.allowed_for(record.audiences, token):
        return {"active": false}

    return minimum_metadata_allowed_for_this_rs_caller(
        active=true,
        aud=resource_audiences_allowed_by_policy,
        scope=scopes_visible_to_caller,
        sub=subject_if_needed,
        exp=record.expires_at,
        other_required_claims=...
    )
```

Pseudocode mô tả **một mô hình chính sách AS**; RFC 7662 không bắt buộc AS thực hiện tất cả validation fields này theo cùng thứ tự. Điều quan trọng là **không trả trạng thái active hoặc claims không phù hợp cho RS caller thiếu quyền**. Dữ liệu trả về phải đủ để RS thực thi policy đã thống nhất.

### 30.2. Index và revocation phải hỗ trợ từng nhóm token

| Nhu cầu | Index/state gợi ý | Rủi ro |
|---|---|---|
| Revoke một AT | `token_key_hmac → state` | Replication delay/restore resurrection |
| Revoke grant | `grant_id → grant_version/status` | Token cũ còn active nếu không check grant state |
| Disable client | `client_id → status/epoch` | AT phát hành trước vẫn sống nếu AS không áp policy |
| Disable subject/user | `subject_id → security_epoch` | Mất kết nối giữa user state và AT verification |
| Revoke RS caller secret | `rs_client_id → credential status` | Chỉ ảnh hưởng introspection availability của RS này |
| Resource-policy update | `audience/policy_version` | RS cache metadata cũ còn scope/permissions |

Không cần mỗi RS đọc trực tiếp token store. Thiết kế mặc định nên để AS cung cấp **introspection interface có kiểm soát**; quyền đọc datastore trực tiếp của RS làm tăng blast radius và khó kiểm toán.

### 30.3. Refresh token không phải access token dành cho API

RS Orders/Payments **không được nhận refresh token** thay Bearer access token. Refresh token chỉ được dùng với token endpoint theo client/grant policies; AS introspection/RS phải phân loại token type/profile. Cùng một token store có access và refresh records không đồng nghĩa cùng một Bearer credential được phép gọi mọi endpoint.

### 30.4. ID token không phải access token

Trong OpenID Connect, **ID token** phục vụ client xác minh kết quả authentication của người dùng; nó không phải token để RS chung nhận thay OAuth access token. Không chấp nhận token chỉ vì nó có `sub`/`email` hoặc trông như JWT. Mỗi RS phải nhận đúng **access token profile** được AS cấp cho chính resource đó.

## 31. Observability: theo dõi đúng từng RS và toàn hệ

Trong mô hình nhiều API, chỉ đo tổng số `401` của cả cluster sẽ khó xác định API nào lỗi. Cần telemetry có **RS identity + resource + AS/issuer alias + error class** mà không làm lộ token.

### 31.1. Metrics đề nghị

| Metric | Ý nghĩa |
|---|---|
| `introspection_http_attempts_total{rs,issuer,region}` | Lượng call thực đến AS của từng RS |
| `introspection_latency_p95_p99{rs,issuer}` | Độ trễ authentication |
| `introspection_active_false_total{rs}` | Token AS xác nhận inactive/RS không được hỏi |
| `introspection_as_caller_401_total{rs}` | Lỗi credential riêng từng RS |
| `introspection_as_429_total{rs}` | Hạn mức AS per caller |
| `introspection_transport_error_total{rs}` | Timeout/TLS/network |
| `authentication_success_total{rs}` | Verified principals được provider chấp nhận |
| `audience_mismatch_total{rs}` | Dùng token sai API |
| `scope_denied_total{rs,route}` | Đúng audience nhưng thiếu quyền |
| `tenant_object_denied_total{rs,route}` | Không có quyền đối tượng |
| `cache_positive_hit_ratio{rs}` | Hiệu quả cache introspection |
| `revocation_to_denial_seconds{rs}` | Freshness của revoke trên RS thật |
| `token_exchange_denied_total{caller,target}` | AS chặn delegated token trái policy |
| `unknown_issuer_rejected_total{rs}` | Token hoặc issuer không thuộc allowlist |
| `sender_proof_failure_total{rs}` | DPoP/mTLS binding lỗi khi áp dụng |

**Đây là tên metrics gợi ý**, không phải Spring/Micrometer tự tạo sẵn. Labels phải từ **allowlist cardinality thấp** như tên API, issuer alias và route template. Không đặt raw AT, `sub`, tenant ID không giới hạn, email hoặc token fingerprint vào Prometheus labels.

### 31.2. Event logging an toàn

```json
{
  "request_id": "req-123",
  "resource_server": "payments-api",
  "trusted_issuer_alias": "primary-as",
  "route_template": "/api/payments/:id",
  "authn_decision": "deny",
  "reason_code": "WRONG_AUDIENCE",
  "http_status": 401
}
```

**HTTP status và reason code là ví dụ theo contract của ứng dụng**, không phải cam kết Spring mặc định luôn trả 401 cho mọi audience mismatch. Trong log không có token, introspection client-secret, full principal attributes hoặc dữ liệu payment.

### 31.3. Định nghĩa SLO có thể đo

- **Authentication success SLO:** tỷ lệ request có AT hợp lệ được xử lý trong latency mục tiêu khi AS healthy.
- **Revocation-to-denial SLO:** thời gian từ AS revoke đến mọi RS từ chối AT.
- **AS caller isolation SLO:** lỗi secret của Payments không khiến Orders lỗi cùng nguyên nhân.
- **Audience isolation invariant:** AT chỉ có aud Orders **không bao giờ** được Payments cho qua.
- **AS protection:** retries/total attempts không vượt global budget khi một RS bị token spray.
- **PII/secret zero-leak objective:** không có raw AT/RT/AS client secret trong log/APM/traces.

SLO phải có owner, chỉ số và bài test xác nhận. Không ghi “revocation tức thì” nếu hệ có cache positive và multi-region lag.

## 32. Runbook: một API báo 401 hàng loạt

### 32.1. Triệu chứng

Payments báo tăng `401` nhưng Orders vẫn hoạt động. Một số khách nói “cùng một tài khoản, Orders xem được mà Payments không gọi được”.

**Đừng suy ngay AS đang down hoặc token user bị logout.** Thứ tự điều tra:

1. Kiểm tra request vào Payments có Bearer token **dành cho Payments hay là AT Orders** (xác nhận qua metadata test/ID an toàn, không log raw token).
2. Kiểm tra `audience_mismatch_total{rs=payments}` và scope deny.
3. Kiểm tra AS introspection HTTP response status: `200 active:false`, `401` caller auth, `429` hay `5xx`.
4. Nếu AS trả 401, xác minh Payments introspection client secret/rotation/permissions theo secret manager **không in secret**.
5. Nếu AS trả `active:true` có `aud=orders`, kiểm tra client/request routing hoặc token acquisition profile.
6. Nếu scope không đủ, so sánh **requested resource và scope** khi client xin token; không cấp scope bổ sung tự động.
7. Nếu response đúng nhưng controller vẫn 403/404, điều tra tenant/owner/object policy.
8. Kiểm tra gateway header rewriting, multiple `SecurityFilterChain` matcher order và direct backend access.
9. Kiểm tra cache per-RS/caller/policy, TTL, AS replica lag.
10. Chạy regression test với `AT_O` tại Payments và `AT_P` tại Payments trước khi sửa production config.

### 32.2. Biện pháp giảm tác động

- Nếu client gửi token sai API: sửa token acquisition/routing; **không tắt audience guard** để giải quyết 401.
- Nếu Payments secret bị sai: khôi phục/rotate **Payments credential riêng**, không dùng secret Orders.
- Nếu AS overloaded: giảm retries, bật quota/circuit breaker có giới hạn, giữ fail closed.
- Nếu cache/replication lỗi: không kéo dài stale cache cho hành động nhạy cảm; giảm TTL hoặc invalidation theo policy.
- Nếu issue do rollout multi-chain: rollback đúng service/chains và test fallback deny-all.
- Nếu phát hiện token leak: revoke AT/grant, audit access, điều tra sender-bound controls và key management.

### 32.3. Những hành động nguy hiểm cần tránh

```text
BAD:
  Disable audience check for Payments.
  Set every API to accept all scopes.
  Share an introspection superuser secret across all RS.
  Trust user-supplied X-Tenant-ID / X-User-Id.
  Retry failed introspection infinitely.
  Accept stale active=true because AS is unavailable.
  Forward all user Bearer tokens to all downstream services.
```

Những cách này thường làm “hết lỗi” tạm thời nhưng phá hệ thống least privilege.

## 33. Lộ trình chuyển từ một API sang nhiều Resource Servers

Một hệ có thể bắt đầu với monolith `api.example.test` và một AT `aud=api`, sau đó tách Payments và Inventory. Không nên chỉ tách deployment rồi để mọi API vẫn nhận token audience chung mãi mãi.

### 33.1. Giai đoạn 1 — Kiểm kê trust boundary

- Liệt kê API routes, owner, data sensitivity, action permissions.
- Liệt kê token issuer/grant/client đang dùng, audience hiện tại và scope mapping.
- Kiểm kê những nơi API tự introspect, các gateway/sidecar thực hiện authn, các services forward AT.
- Đo AS capacity, cache TTL và revoke SLO hiện tại.
- Kiểm kê client SDK/mobile versions có thể cần update token acquisition.

### 33.2. Giai đoạn 2 — Thiết kế resource identifiers và AS policy

```text
Before:
  audience = https://api.example.test
  scopes = read write admin

After:
  Orders   audience = https://api.example.test/orders
  Payments audience = https://api.example.test/payments
  Inventory audience = https://api.example.test/inventory
```

Phân tách scope theo domain. Đăng ký resource indicators/mappings tại AS; cấu hình introspection caller credentials riêng và AS policy không tiết lộ cross-resource metadata.

### 33.3. Giai đoạn 3 — Server enforcement trước khi chuyển client

1. Chuẩn bị AS phát hành audience-bound AT theo flow hiện hành/hỗ trợ RFC 8707.
2. Deploy RS với **explicit audience validation** và tests cross-resource.
3. Triển khai error telemetry và safe rollout flags.
4. Nếu cần giai đoạn chuyển tiếp chấp nhận legacy audience chung, **giới hạn thời gian, client allowlist, scope và route**, có metrics, audit và expiry date; không giữ compatibility “tạm thời” vô hạn.
5. Thiết lập downstream service tokens/token exchange thay kiểu Bearer relay.

### 33.4. Giai đoạn 4 — Cập nhật client và gateway

Client xin `AT_O`/`AT_P`/`AT_I` với resource/scope đúng, lưu và chọn token theo target API, không lấy bất kỳ AT còn hạn nào rồi gắn lên mọi `fetch()`. Gateway routing không sửa audience bằng header giả. Test trên mobile/browser cũ và các dịch vụ batch, không chỉ happy path UI mới.

### 33.5. Giai đoạn 5 — Cutover và loại bỏ audience cũ

- Quan sát tỷ lệ request còn dùng legacy `aud=api` theo từng client/version mà không log token.
- Đưa deadline tương thích và thông báo client owners.
- Chặn legacy audience ở Payments trước nếu action nhạy cảm, theo kế hoạch giảm rủi ro.
- Revoke/expire legacy AT theo AS policy và đảm bảo refresh grant không tự phát hành audience quá rộng.
- Xóa security exceptions cũ, shared introspection secret và cache key scheme cũ.
- Chạy lại integration security tests sau cutover.

## 34. So sánh các kiểu triển khai để chọn kiến trúc

| Phương án | Ưu điểm | Rủi ro/chi phí | Khi cân nhắc |
|---|---|---|---|
| **Một AS + AT riêng cho từng RS** | Token policy tập trung, audience isolation rõ, dễ revoke tách resource | Shared AS availability dependency, nhiều token per client | **Mặc định tốt cho microservices cùng tổ chức** |
| Một AS + AT multi-audience | Client giữ ít AT, đơn giản flow ngắn | Replay cross-resource, quyền quá rộng, compromise blast radius | Chỉ trong trust domain chặt, có risk review |
| Nhiều AS riêng | Tách hạ tầng/tenant/đơn vị | Issuer routing, metadata contract, trust config, complexity | Multi-org/regulatory boundaries |
| API Gateway xác minh và gửi verified context | Centralized enforcement, giảm duplicate introspection | Gateway trở thành trust chokepoint; backend spoof/bypass | Khi có mTLS/network isolation và signed context |
| Từng RS introspect riêng | Defense in depth, tự enforce aud/scope | Nhiều AS calls, latency/cache consistency | Khi backend có nhiều routes và boundary riêng |
| Service mesh identity + OAuth token | Xác minh workload và user/resource grant | Hai lớp policy, binding phức tạp | Service-to-service cần zero-trust |
| Opaque introspection | Revocation/metadata server-side, tránh client-readable claims | AS remote dependency, caching tradeoffs | Khi cần AS-driven token state |
| JWT access token self-validation | Kiểm tra local, ít AS RTT | Revocation/state change cần thiết kế bổ sung | Khi scale/latency ưu tiên và token profile phù hợp |

**Không có lựa chọn “đúng tuyệt đối”**, nhưng có invariants nên giữ trong mọi topology: trusted issuer, correct audience, scope đúng, authorization object/tenant, expiration/revocation policy, sender constraint khi cần và fail closed khi không có verification đáng tin.

## 35. Ma trận kiểm thử end-to-end cho nhiều API

Khi một tổ chức tăng từ một lên nhiều Resource Servers, **đường tấn công quan trọng không nằm ở từng API độc lập, mà ở cách một token/context bị dùng sai giữa hai API**. Vì vậy test plan phải có positive, negative và fault injection cases **theo cặp API**.

| Test case | Dữ liệu / tác nhân | Kỳ vọng |
|---|---|---|
| Orders nhận AT_O hợp lệ | `aud=orders`, `scope=orders:read` | Đi qua authentication, rồi xét owner/tenant |
| Orders nhận AT_P | `aud=payments` | Reject dù token `active:true` |
| Payments nhận AT_O | `aud=orders` | Reject, không charge |
| Inventory nhận AT_P | `aud=payments` | Reject |
| Payments nhận AT_P hợp lệ | `aud=payments`, `scope=payments:read` | Qua authentication/scope phù hợp |
| Payments AT_P thiếu `payments:charge` | POST charge | 403/insufficient-scope theo policy |
| Orders AT_O thiếu `orders:write` | POST order | 403 |
| AT_O có scope `payments:charge` nhưng aud Orders | Payments API | Reject; scope không thay audience |
| AT_P có scope `orders:read` nhưng aud Payments | Orders API | Reject; scope không thay audience |
| Multi-audience AT, đúng audience Orders | Aud có Orders + Payments | Audience guard Orders match; tiếp tục scope/object và policy multi-aud |
| Multi-audience AT, đúng audience Payments | Aud có Orders + Payments | Payments có thể match nếu AS cho phép, phải test trust policy |
| Multi-audience AT bị lộ | Attacker thử cả hai RS | Đo blast radius; cân nhắc sender constraint/token riêng |
| `aud` thiếu | `active:true` | Reject ở RS có yêu cầu audience |
| `aud` sai kiểu | Object/number/null | Reject, không ép String để match |
| `aud` gần giống | `orders-copy` hoặc URL khác | Reject exact match |
| `aud` collection nhiều phần tử | Có/không có resource hiện tại | Membership đúng; không substring |
| `resource` client không được phép | Token request tới AS | AS từ chối theo RFC8707/profile |
| `resource` không hợp lệ | URI có fragment/không absolute | AS từ chối theo contract |
| Client xin sai `resource` nhưng đúng scope | `payments:charge` + resource Orders | AS không cấp trái policy |
| Client xin multi-resource trái AS policy | Hai `resource` parameters | AS có thể từ chối |
| User chuyển tenant Blue → Red | Dùng lại AT_Blue | Không truy cập Red chỉ bằng header |
| Token có tenant Blue, order thuộc Red | `orders:read` đúng | Object authorization deny |
| Hai issuer có cùng `sub` | `sub=123` ở A và B | Không gộp danh tính/cache |
| Không có user `sub` trong service token | `client_credentials` workload | Không tạo user identity giả |
| Orders introspection với orders-rs secret | AS caller đúng | AS trả metadata theo policy Orders |
| Payments dùng orders-rs secret | AS caller mismatch | AS từ chối/cảnh báo config |
| Orders introspect token Payments | AS policy resource-filtered | Có thể trả `active:false` hoặc RS audience guard reject |
| AS introspection HTTP 401 | Credential RS sai | Integration error, không kết luận AT user revoked |
| AS introspection HTTP 429 | Overload/caller quota | Fail closed, không cấp principal |
| AS introspection timeout | Không có cache còn hạn | Fail closed |
| AS introspection `active:false` | Token inactive | Không tạo Authentication |
| AS trả `active:true` nhưng sai aud | Cross-resource token | RS reject |
| AS trả `active:true` nhưng sai issuer/profile | Untrusted source | RS reject |
| ID token gửi vào RS | OIDC ID token, không phải AT | Reject |
| Refresh token gửi vào RS | RT thay AT | Reject |
| AT revoked | AS đã revoke | RS từ chối sau freshness bound |
| Revoke AT_O nhưng AT_P còn active | Hai token riêng | Orders deny, Payments không tự deny AT_P nếu grant không revoke |
| Revoke grant family | Token cùng grant bị ảnh hưởng | Cả RS áp AS grant policy |
| AT cache Orders bị đọc ở Payments | Shared Redis thiếu context | Integration test phải phát hiện và từ chối |
| Cached principal quá `exp` | Token đã expired | Không chấp nhận |
| Cached principal quá TTL khi AS timeout | Stale `active:true` | Không serve stale |
| AS trả scope khác theo caller | Orders/Payments | Không leak scope Payments ở Orders |
| Multi-region revoke propagation | Replica delay | Đo SLO, không khẳng định instant |
| Restore token-state backup cũ | Revoked AT xuất hiện ACTIVE | Test reconcile/tombstone/epoch |
| Bearer token do Orders forward sang Payments | AT_O downstream | Payments reject |
| Orders xin delegated AT_P đúng policy | RFC8693 Token Exchange | AS cấp narrow AT_P, Payments verify |
| Orders xin `payments:refund` trái quyền | Token exchange request | AS từ chối |
| AS token exchange unavailable | Service-to-service flow | Không tự mint AT_P |
| AS trả token exchange sai audience | AS/mapping lỗi | Payments reject |
| Service token mất user subject | `client_credentials` | Chỉ quyền workload, không giả user consent |
| Gateway route Orders nhưng token Payments | Header route khác `aud` | Reject |
| Direct backend bypass gateway | Untrusted source | mTLS/network/RS policy block |
| `X-User-Id` giả mạo | Client-supplied header | Không biến thành authenticated principal |
| `X-Tenant-ID` giả mạo | Tenant khác metadata | Reject |
| `X-Forwarded-Host` bị giả | Proxy header do attacker | Không ảnh hưởng expected audience |
| Route matcher không khớp | `/orders%2f...` | Fallback deny; không bỏ chain |
| Multiple `SecurityFilterChain` | Orders và Payments cùng process | Chọn đúng chain/introspector |
| Bean ambiguity | Hai introspectors cùng type | Có `@Qualifier`/explicit binding |
| AS URL do client khai | `X-Issuer: attacker` | Không gửi raw AT tới untrusted host |
| AS issuer trusted nhưng client không đúng audience | Multi-AS | Reject cross-issuer/resource confusion |
| Cache cold start | Deploy nhiều RS replicas | Không vượt AS global quota |
| Token spray | Nhiều AT random | Không tạo unlimited keys/AS traffic |
| AS retry storm | 429, 5xx | Bounded retry/jitter, không fail-open |
| DPoP bound AT không proof | Chỉ có token string | Reject, không downgrade |
| DPoP proof replay | Duplicate `jti` | Reject theo proof replay policy |
| mTLS bound AT sai certificate | `cnf` không match | Reject |
| Anonymous public route | Không Bearer | Không introspect không cần thiết |
| Bearer invalid trên public chain | Token bị gửi cố ý | Behavior được thiết kế và test, không âm thầm mở protected route |
| Logging | Request có fake raw AT sentinel | Không log token/RS secret |
| Metrics | Nhiều token IDs khác nhau | Không tạo high-cardinality token labels |

### 35.1. Phải test theo các cặp API, không chỉ từng API riêng

```text
Token issued for Orders:
    Orders    => ACCEPT only with valid scope/object
    Payments  => REJECT
    Inventory => REJECT

Token issued for Payments:
    Orders    => REJECT
    Payments  => ACCEPT only with valid scope/object
    Inventory => REJECT

Token issued for Inventory:
    Orders    => REJECT
    Payments  => REJECT
    Inventory => ACCEPT only with valid scope/object
```

Một token **multi-audience** cần ma trận riêng theo policy; không trộn vào giả định “mỗi AT chỉ được một RS”.

### 35.2. Khi một HTTP test trả 401/403 có đủ chưa?

Không. Assert thêm:

- Backend controller **không thực hiện mutation** khi token sai resource.
- AS introspection stub **thấy đúng RS caller credentials**.
- Introspection response body có đúng scope/aud/exp fields.
- Audience guard **được gọi**; không bị bypass bởi another security chain.
- Error mapping không đánh nhầm AS 401/429 thành user token invalid.
- Raw token/client secret không được log.
- Business object policy vẫn chạy khi `aud` và `scope` đúng.

## 36. Các hiểu lầm thường gặp khi mở rộng sang nhiều RS

**“Cùng một Authorization Server thì mọi API tin cùng một token.”** Sai. Cùng AS không xóa audience restriction và least privilege.

**“`active:true` có nghĩa token dùng được với mọi resource của AS.”** Sai. AS có thể xác nhận token active, nhưng RS vẫn phải kiểm tra đúng `aud`.

**“`scope=orders:read` tự chứng minh `aud=orders`.”** Sai. Scope và audience có chức năng khác nhau.

**“Tách mỗi API ra một deployment tự sinh audience riêng.”** Không. Audience phải được thiết kế trong token issuance/introspection/RS policy.

**“Có `resource` parameter thì AS bắt buộc cấp token cho URI đó.”** Sai. AS được áp client/grant/resource policy và có thể từ chối.

**“`resource` phải giống hệt `aud` string trong mọi AS.”** Không. RFC 8707 cho phép ánh xạ resource indicator thành identifier khác.

**“RFC 8707 cấm request nhiều resource.”** Không. Có thể request nhiều resource nhưng một resource được khuyến khích khi khả thi.

**“Multi-audience token chỉ nguy hiểm khi token hết hạn.”** Sai. Khi còn hiệu lực, RS nào có token bearer có thể thử dùng tại RS khác cùng audience.

**“Chỉ cần API Gateway check audience một lần.”** Chưa đủ khi backend có thể bị bypass, context bị spoof hoặc Gateway check sai resource.

**“Header `X-Authenticated-User` từ client là xác thực thành công.”** Sai nếu không có nguồn proxy/gateway đáng tin và chống giả mạo.

**“Mọi RS có thể chia sẻ cùng introspection client-secret cho tiện.”** Có thể vận hành legacy nhưng làm tăng blast radius, giảm khả năng rate-limit/audit/rotate độc lập.

**“HTTP 401 từ AS introspection là token user đã revoke.”** Không nhất thiết; thường là RS caller không được xác thực.

**“AS trả `active:false` cho Payments nghĩa AT_O không tồn tại.”** Không. Theo RFC 7662, AS có thể trả inactive nếu caller không được biết token đó.

**“Nếu AS không chặn token khác audience, RS có thể chấp nhận.”** Sai. RS phải có own audience guard.

**“`client_id` của OAuth client chính là `aud` của API.”** Sai. Client identity và resource identifier khác nhau.

**“Một user subject hợp lệ đủ cho Payments charge.”** Sai. Còn aud, scope, consent, risk, object và transaction policy.

**“Một `ROLE_ADMIN` của Orders tương đương role admin Payments.”** Không mặc định; roles thuộc security domain cụ thể.

**“Token đổi audience bằng cách sửa claim hoặc header.”** Không. Client cần token được AS cấp hợp lệ cho resource mới.

**“Forward nguyên Bearer AT_O vào Payments là delegation.”** Không. Token exchange/delegated grant phải do AS policy cấp.

**“Token exchange luôn cho phép xin nhiều quyền hơn subject token.”** Không. AS phải áp authorization và delegation policy, thường thu hẹp quyền.

**“RFC 8693 support là mặc định ở mọi Spring Boot AS.”** Không. Tùy AS và phiên bản/implementation, phải kiểm tra capability thực tế.

**“Có mTLS giữa services là không cần token scopes.”** Không nếu business action yêu cầu OAuth user/resource authorization.

**“Opaque token tự vô hiệu ngay trên mọi RS khi AS revoke.”** Không chắc: cache TTL/replication lag có thể tạo cửa sổ stale.

**“Shared Redis cache chỉ cần hash token, không cần issuer/audience.”** Sai. Kết quả introspection có thể khác theo RS caller/resource và policy.

**“Cache `active:true` hết hạn có thể dùng khi AS 503.”** Không. Đó là fail-open bằng dữ liệu stale.

**“Cache token của Payments ở Orders giúp tiết kiệm calls.”** Chỉ nếu có hợp đồng trust/context đúng, nhưng thường không nên chia sẻ principal cross-RS.

**“Client có thể đặt `X-Issuer` để RS chọn AS.”** Không. Token disclosure/SSRF rủi ro nếu không allowlist.

**“ID token có `sub` nên dùng được làm access token.”** Sai. OIDC ID token dành cho client, không thay access token audience-bound.

**“Refresh token nhận ở Orders sẽ có scope và lifetime đúng.”** Sai. RT không dành để trình bày ở resource API.

**“`aud` đúng thì user được đọc mọi object.”** Sai. Còn tenant/owner/domain policy.

**“Khi UI đổi tenant, chỉ cần đổi URL/header.”** Không nếu token/grant không được cấp cho tenant mới.

**“Token nhiều audience với DPoP chắc chắn an toàn như token riêng.”** Không. Sender constraint không thay least privilege; compromised key/caller vẫn có rủi ro.

**“Chỉ cần test `opaqueToken()` để khẳng định AS introspection hoạt động.”** Không. Helper bỏ qua AS HTTP call và có thể bỏ custom audience guard.

**“Lỗi ở một RS có thể dùng secret của RS khác để chữa nhanh.”** Nguy hiểm. Có thể phá least privilege và audit.

**“Mọi 403 đều do thiếu scope.”** Không. Có thể do object/tenant/anonymous-only policies hoặc access-denied handlers.

**“Tất cả claims introspection nên được forward vào mọi service downstream.”** Không. Hạn chế PII, dùng đúng token/assertion và protected context theo nhu cầu.

**“Một AS là single point of failure nên buộc phải chuyển sang JWT.”** Không bắt buộc. Có thể thiết kế HA, quota, cache TTL có rủi ro được chấp nhận, token exchange và regional consistency; mỗi lựa chọn có tradeoff.

## 37. Checklist triển khai nhiều Resource Servers

1. **Phân biệt logical RS với deployment replicas** trước khi đặt resource identifiers.
2. Xác định **owner và data/action domain** của Orders, Payments, Inventory, Profile.
3. Đăng ký resource indicators/audience mapping tại AS theo RFC 8707 nếu được hỗ trợ.
4. **Ưu tiên AT riêng cho mỗi audience**, chỉ cấp multi-audience khi có trust/risk rationale.
5. Định nghĩa **scope namespace** theo từng API và mô hình ALL-of/ANY-of đúng.
6. Không tự suy audience từ scope, client ID, HTTP Host hoặc `X-Forwarded-Host`.
7. Mỗi RS phải kiểm tra **`active`, audience, scope, exp và domain authorization** theo contract.
8. **Định danh subject theo issuer/tenant namespace**, không gộp `sub` giữa IdP.
9. Cấu hình mỗi RS với **introspection caller identity và secret riêng** khi có thể.
10. AS phải kiểm tra RS caller authentication và authorization của từng introspection request.
11. Giới hạn metadata trả cho RS theo least privilege/privacy.
12. Không cho RS gọi AS endpoint do client chỉ định hoặc gửi raw AT đến untrusted issuer.
13. **Dùng verified `OpaqueTokenIntrospector` delegate** trước khi custom audience/mapping.
14. Đăng ký đúng `OpaqueTokenIntrospector` bean cho mỗi Spring Boot RS.
15. Với nhiều logical APIs trong cùng process, dùng `@Order`/`securityMatcher`/`@Qualifier` rõ ràng.
16. Luôn có **fallback deny-all security chain** cho path không nằm trong protected matcher.
17. Test request path rewrite/encoded slash/forwarded headers không bypass chain.
18. Gateway không được tin `X-User`/`X-Tenant` header do client tự khai.
19. Backend phải có mTLS/network isolation hoặc token/authenticated assertion verification khi gateway làm auth.
20. **Không relay user AT cross-resource**; dùng service token hoặc AS-approved token exchange/delegation.
21. Nếu dùng RFC 8693, kiểm tra AS hỗ trợ và hợp đồng `sub`/`act`/aud/scope/consent.
22. **Không dùng client_credentials token để giả mạo user consent** cho API quyền cao.
23. Mỗi API vẫn cần object/tenant authorization sau scope.
24. Phân biệt user AT, service AT, refresh token và OIDC ID token.
25. Dùng TLS/secret manager, rotate introspection credentials độc lập.
26. Có rate limit và concurrency guard ở RS egress và AS ingress theo caller.
27. Retry 429/5xx có deadline, budget và jitter; không retry `active:false`/AS caller 401 mù quáng.
28. Không fail-open khi AS/Redis/cache không cung cấp trạng thái token đáng tin.
29. Caching introspection phải bind **issuer/resource/caller/policy** và TTL không vượt `exp`.
30. Có revocation-to-denial SLO riêng cho từng RS, thử multi-region replication lag.
31. Không phục hồi token revoked từ snapshot cũ khi token/grant store failover.
32. Sender-constrained token phải kiểm tra DPoP proof/mTLS certificate của từng request.
33. Không serialize nguyên `Authentication`, raw AT hay introspection metadata ra log/response.
34. Dùng metrics theo RS/issuer/resource với low-cardinality labels.
35. Test **AT_O tại Payments**, **AT_P tại Orders**, token thiếu/sai audience.
36. Test đúng 401/403/429/5xx/timeout của introspection và filter-layer error handling.
37. Unit test audience decorator nhưng **HTTP integration test** phải dùng AS stub với real Bearer header.
38. Test mỗi RS dùng đúng **introspection caller secret và AS policy**.
39. Test backend direct access, gateway header spoofing và route matcher canonicalization.
40. Test token exchange đúng/sai target, scope, user consent, actor và expiration.
41. Test tenant-switch, cross-tenant object access và subject collision giữa issuers.
42. Load test AS cold cache, token spray, autoscaling và retry storm.
43. Có runbook cho lỗi credential riêng từng RS, token audience mismatch và AS outage.
44. Khi migrate, có **compatibility window hữu hạn** cho legacy broad-audience AT.
45. Xóa legacy shared secret, permissive scopes và cross-resource bearer relay sau cutover.
46. Có review định kỳ audience/scope/AS client permissions theo service ownership.

## 38. Kết luận

**Mô hình nhiều API** với opaque access token không đơn thuần là đặt một API Gateway trước nhiều microservices. Đây là kiến trúc nhiều **ranh giới bảo mật**: **Authorization Server phát hành token có resource/audience cụ thể**, mỗi **Resource Server xác minh token với AS bằng identity riêng**, kiểm tra **`aud` và `scope` đúng API**, rồi áp **quyền đối tượng/tenant**. Một token active tại Orders không tự trở thành credential hợp lệ tại Payments.

Đối với các ứng dụng chia sẻ AS, **mỗi API có audience và scope riêng** thường là lựa chọn dễ giữ nguyên tắc least privilege. RFC 8707 cung cấp cách client chỉ định resource đích; RFC 7662 cho phép AS xác minh và **giới hạn introspection metadata theo RS caller**. Khi Orders cần gọi Payments, dùng **service identity/delegated token được AS cho phép** — token exchange RFC 8693 là một lựa chọn nếu AS hỗ trợ — thay vì forward Bearer token của client. Gateway, service mesh/mTLS, DPoP, caching và rate limiting đều là **lớp bổ sung**, không được dùng để bỏ qua audience và object authorization.

Thiết kế còn phải chịu được **token bị lộ, revoke, AS outage, cache stale, multi-region lag và nhiều RS cùng retry** mà không phát sinh fail-open. Điều kiện chứng minh thành công không phải chỉ là “tất cả API trả 200 với token hợp lệ”, mà là **token sai API bị từ chối, quyền sai bị từ chối, downstream không relay credential trái phép, AS caller quyền hạn tối thiểu và hệ thống đo được thời gian revoke-to-denial**.

## 39. Tài liệu tham khảo

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): vai trò client/AS/RS, grant và scope.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): cách trình bày Bearer token và lỗi `invalid_token`/`insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, optional claims, phân quyền introspection caller, khác biệt metadata giữa protected resources, caching.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): `resource` parameter, `invalid_target`, audience restriction, cảnh báo token nhiều audiences.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): subject token, resource/audience, issued token, actor/delegation patterns.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revocation endpoint và grant considerations.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound token.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): key binding, proof validation, replay protections.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): audience restriction, sender-constrained tokens và các threat models.
- [Spring Security 6.5 — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): mặc định introspection, `OpaqueTokenIntrospector`, custom principal/authority mapping.
- [Spring Security 6.5 — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/authorize-http-requests.html): route/matcher authorization.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): contract trả `OAuth2AuthenticatedPrincipal`.
- [Spring Security — Reactive Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): WebFlux/`ReactiveOpaqueTokenIntrospector`.
