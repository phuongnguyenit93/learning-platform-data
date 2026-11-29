# Ranh giới giữa cơ chế truyền thông tin xác thực và kiểm tra nghiệp vụ

Một ứng dụng gửi HTTP request:

```http
POST /v1/orders/812/cancel HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Content-Type: application/json
Accept: application/json, application/problem+json
Idempotency-Key: "cancel-812-req-7f3e"

{"reason":"Customer request"}
```

Điều gì xảy ra nếu Bearer token hợp lệ, nhưng đơn hàng đã được giao nên **không còn được phép hủy theo quy tắc nghiệp vụ**? Hệ thống không thể trả lời chỉ bằng cách đọc `Authorization`. Một credential được vận chuyển đúng qua HTTP **không đồng nghĩa** người gọi là ai đã được xác minh, càng không đồng nghĩa người gọi được quyền thao tác hoặc thao tác đó hợp lệ trong trạng thái hiện tại.

Cần tách ít nhất bốn câu hỏi:

1. **Truyền credential:** thông tin xác thực đi theo đường nào — `Authorization`, `Cookie`, API key header, TLS client certificate hay kênh được thiết kế khác?
2. **Authentication (AuthN):** credential có thật, còn hiệu lực, đúng issuer/audience/purpose và được ánh xạ tới một principal đáng tin không?
3. **Authorization (AuthZ):** principal đó có quyền thực hiện **action này trên resource này trong tenant/context hiện tại** không?
4. **Business validation:** trạng thái đơn hàng, hạn mức, tính hợp lệ của dữ liệu, điều kiện tiên quyết và quy trình nghiệp vụ có cho phép thực hiện action lúc này không?

Ví dụ Orders API có thể xử lý request như sau:

```text
Bearer token được gửi đúng header?          Có
Token được xác minh hợp lệ?                  Có
Principal là Alice?                          Có
Alice được phép thao tác order 812?          Có
Order 812 đã SHIPPED, không được hủy?        Có
Kết quả: từ chối thao tác theo business rule
         (ví dụ 409 Conflict theo API contract),
         không coi credential là sai.
```

Ngược lại, một `POST /v1/orders/812/cancel` với **token không hợp lệ** phải bị chặn ở authentication **trước khi để lộ trạng thái nội bộ của đơn hàng**. Quy tắc nghiệp vụ chỉ được đánh giá trong ngữ cảnh identity/authorization phù hợp.

Bài **“Ranh giới giữa cơ chế truyền thông tin xác thực và kiểm tra nghiệp vụ”** thuộc chương **Xác thực và phân quyền**, trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Bài gắn ranh giới này với toàn bộ hành trình HTTP qua **URL, method, status code, header, body, phiên bản giao thức và kết nối**, cùng các tình huống cache, redirect, content negotiation, gateway và lỗi truyền tải.

Mọi hostname `example.test`, order ID, token, key và dữ liệu trong bài đều là **ví dụ giả định**, không phải endpoint hoặc credential thật.

> **Nguyên tắc cốt lõi:** HTTP cho phép **mang credential** và thể hiện **kết quả xử lý**; bản thân một header, cookie, JWT claim hay mã HTTP **không thay thế** kiểm tra identity, object/action permissions và business invariants phía server. Phân quyền nghiệp vụ không thể thực hiện bằng cách chỉ kiểm tra request “có token”.

## 1. Bốn lớp trách nhiệm: transport, identity, permission, nghiệp vụ

### 1.1. Bảng so sánh

| Lớp | Câu hỏi phải trả lời | Dữ liệu liên quan | Ví dụ thất bại |
|---|---|---|---|
| **Credential transport** | Client gửi credential qua đâu và có được bảo vệ khỏi rò rỉ không? | HTTPS, header, cookie, mTLS, proxy hop | Token đặt trong query URL và lọt vào log |
| **Authentication** | Có xác minh được danh tính/chủ thể đáng tin không? | Signature/introspection, issuer, audience, exp, session store | `401 Unauthorized` với Bearer `invalid_token` |
| **Authorization** | Chủ thể này có quyền đối với action/resource/tenant không? | Scope, role, ownership, ABAC policy | `403 Forbidden` hoặc masked `404` |
| **Business validation** | Thao tác có hợp lệ theo trạng thái và các quy tắc nghiệp vụ không? | Order status, tồn kho, hạn mức, chuyển trạng thái, dữ liệu | `409 Conflict`, `422 Unprocessable Content` hoặc lỗi nghiệp vụ theo contract |

**Credential transport** là cách thông điệp đi đến server. **Authentication** là quyết định tin ai. **Authorization** là quyết định ai được làm gì. **Business validation** là quyết định hành động đó có hợp lệ với hệ thống và dữ liệu hiện tại không.

### 1.2. Các lớp cần phối hợp nhưng không đánh đồng

```mermaid
flowchart TD
    A["HTTP request: URL, method, headers, body"] --> B["Transport / ingress checks: TLS, size, protocol"]
    B --> C{"Credential được chấp nhận?"}
    C -- "Không" --> D["401 + WWW-Authenticate / 407 tại proxy theo lớp"]
    C -- "Có" --> E["Trusted principal / authentication context"]
    E --> F{"Principal được phép action/resource/tenant?"}
    F -- "Không" --> G["403 hoặc masked 404"]
    F -- "Có" --> H["Parse / validate input + business state"]
    H --> I{"Điều kiện nghiệp vụ thỏa?"}
    I -- "Không" --> J["400/409/412/422/... theo contract"]
    I -- "Có" --> K["Thực hiện transaction / side effect"]
    K --> L["200/201/202/204 hoặc response phù hợp"]
```

Sơ đồ thể hiện **ranh giới trách nhiệm**, không bắt buộc mọi framework thực hiện theo đúng thứ tự tuyến tính. Ví dụ parsing tối thiểu để biết method/route và bảo vệ kích thước request có thể diễn ra trước authentication; một số hệ thống cần privacy policy để **không tiết lộ resource** trước khi kiểm tra quyền.

### 1.3. “Có credential” chỉ là quan sát định dạng

```http
Authorization: Bearer <UNTRUSTED_BYTES>
```

Header này chỉ nói client **đã gửi một giá trị** được trình bày theo scheme Bearer. Nó **không chứng minh**:

- Token chưa hết hạn hoặc chưa bị revoke.
- Chữ ký, issuer, audience và token purpose đúng.
- Người dùng đã đăng nhập với mức bảo đảm cần thiết.
- User thuộc tenant có quyền.
- Scope cho phép action trên order cụ thể.
- Đơn hàng còn được hủy.
- Body JSON hợp lệ.

Ngay cả khi library đã validate JWT, server vẫn phải ra quyết định **AuthZ và business**.

### 1.4. “Status 200” cũng không tự nói mọi nghiệp vụ đã hoàn tất

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"orderId":812,"paymentStatus":"PENDING"}
```

HTTP 200 có thể có nghĩa **request đọc trạng thái thành công**, còn payment vẫn **PENDING**. Tương tự, `202 Accepted` có thể nghĩa request đã được nhận để xử lý bất đồng bộ, **chưa có kết quả cuối**.

Không đánh đồng “authentication thành công” với “HTTP success”, hoặc “HTTP success” với “business process hoàn tất”.

## 2. Cơ chế truyền credential: nơi đặt thông tin không quyết định quyền

### 2.1. Bearer access token trong Authorization

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ORDERS_ACCESS_TOKEN>
Accept: application/json

```

Ở lớp HTTP, `Authorization` mang credential cho protected resource. Với OAuth 2.0 Bearer (RFC 6750), resource server phải **xác minh token theo contract**, rồi đánh giá scope, action, object và tenant.

Ví dụ token có `scope=orders:read`:

- Có thể cho phép GET order mà user sở hữu.
- Không mặc định cho PATCH/cancel order.
- Không cho đọc order của tenant khác chỉ vì token hợp lệ.
- Không bỏ qua policy “order đã archive không được sửa”.

### 2.2. Cookie chỉ cho biết client gửi một session identifier

```http
GET /v1/account HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<SESSION_ID>

```

Server phải tra session store/verify session token, xét idle/absolute expiry, logout/revocation, anti-CSRF policy cho các request ghi và xác định principal.

Browser có thể vẫn giữ cookie dù session server đã hết hạn. Một session hợp lệ cũng không tự cho phép thao tác trên mọi tài nguyên.

`Secure`, `HttpOnly` và `SameSite` là các thuộc tính **bảo vệ phạm vi/gửi/đọc cookie** theo browser policy; chúng **không thay thế authorization**.

### 2.3. API key không tự chứng minh end-user identity

```http
GET /v1/reports/monthly HTTP/1.1
Host: api.example.test
X-API-Key: <PROJECT_KEY>

```

Nếu provider dùng custom header `X-API-Key`, key có thể định danh **client/project/service** thay vì Alice/Bob. Không lấy project key làm bằng chứng người đang thao tác là user cụ thể.

Thậm chí một key có quyền đọc báo cáo vẫn cần **business constraints** như report đang ở trạng thái công bố, khách hàng có hợp đồng áp dụng và giới hạn thời gian.

### 2.4. mTLS client certificate

Trong mTLS, server có thể yêu cầu chứng chỉ phía client ở lớp TLS. Một certificate được xác minh có thể định danh **workload/device/service**, nhưng không nhất thiết định danh end-user đang dùng ứng dụng.

```text
TLS client certificate valid -> service identity known
Service calls /v1/orders/812/cancel
Still need action permission, tenant scope and business state.
```

Nếu TLS termination nằm ở gateway, origin cần cơ chế truyền identity context **được bảo vệ và ràng buộc tin cậy**; không tin header `X-Client-Cert` do Internet client tự khai.

### 2.5. 401 của origin và 407 của proxy là hai vùng xác thực

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corp"
Content-Length: 0

```

`407` yêu cầu client xác thực để **sử dụng forward proxy** qua `Proxy-Authorization`. Nó **không kiểm tra business rules** của Orders API. Sau CONNECT và TLS thành công, origin vẫn có thể gửi:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

```

Không copy proxy password vào `Authorization` hoặc origin access token vào `Proxy-Authorization`. Phân biệt đúng **bên nhận** là một phần của thiết kế ranh giới.

### 2.6. Tránh credential trong URL

**Không nên:**

```http
GET /v1/orders/812?access_token=<TOKEN> HTTP/1.1
Host: api.example.test

```

URL có thể xuất hiện trong browser history, access logs, tracing, analytics, redirect/referrer và cache diagnostics. Chuyển token sang header/cookie theo contract giúp tránh nhiều rủi ro của URL, **nhưng headers/cookie/body cũng phải được redact khi log**.

Một số protocol sử dụng tạm thời code/signed capability trong URL, ví dụ OAuth authorization code callback hoặc presigned URL. Đó là **ngoại lệ có mục đích, thời hạn và biện pháp bảo vệ riêng**, không phải mô hình mặc định cho Bearer API token.

### 2.7. Content-Type và Accept không xác thực người dùng

```http
POST /v1/orders/812/cancel HTTP/1.1
Content-Type: application/json
Accept: application/problem+json
Authorization: Bearer <ACCESS_TOKEN>

{"reason":"Customer request"}
```

`Content-Type` nói **body thuộc media type nào**. `Accept` nói những representation client chấp nhận. Không trường nào chứng minh user đã xác thực, có quyền hoặc trạng thái order cho phép hủy.

Ngay cả khi body là JSON hợp lệ, policy nghiệp vụ vẫn có thể từ chối. Ngược lại, `401` có thể trả body HTML hoặc `application/problem+json` tùy gateway/contract; client cần đọc **status và Content-Type thực nhận**.

## 3. Authentication: biến dữ liệu credential thành principal đáng tin

### 3.1. Nơi xác minh

Một request đi qua:

```text
Client -> CDN/WAF -> API Gateway -> Orders Service
```

Gateway có thể xác minh access token và truyền verified principal vào origin. Hoặc origin có thể tự xác minh. Dù mô hình nào, phải định nghĩa rõ:

- Thành phần nào **tin cậy** để xác minh credential.
- JWT được verify với **issuer/key/algorithm/audience** nào.
- Opaque access token được tra qua **introspection/token store** nào.
- Token expiration/revocation được xử lý thế nào.
- Principal được biểu diễn bằng gì và đi qua hop nào.
- Ai thực thi object-level permissions.
- Ai kiểm tra business invariants trước khi ghi dữ liệu.

### 3.2. JWT validation phải toàn diện

Ví dụ payload token **chưa được chứng thực**:

```json
{
  "iss": "https://identity.example.test/",
  "aud": "orders-api",
  "sub": "alice",
  "scope": "orders:read orders:cancel",
  "iat": 1796000000,
  "exp": 1796003600
}
```

Việc decode Base64URL chỉ cho thấy claims do người gửi cung cấp. Resource server cần verify chữ ký và allowed algorithm, trusted issuer/key source, audience, time, purpose và các điều kiện của token profile. **Không dùng payload decode làm identity đã xác thực**.

`scope` là quyền được issuer biểu diễn cho token, nhưng server vẫn phải kiểm tra **resource owner/tenant**, cũng như business state.

### 3.3. OAuth 2.0, OIDC và JWT phục vụ mục tiêu khác

- **OAuth 2.0:** framework ủy quyền truy cập tài nguyên bảo vệ; access token dùng với resource server.
- **OIDC:** bổ sung authentication cho client, dùng ID token để xác minh identity theo OIDC.
- **JWT:** một định dạng claims/token, không tự là quy trình login hoặc permission engine.

Không đưa **OIDC ID token** tới Orders API như access token chỉ vì nó có chữ ký hợp lệ. Không đưa refresh token tới resource API. Xác minh token purpose/audience đúng thành phần nhận.

### 3.4. Principal object nên được tạo sau khi verify

Ví dụ mô hình:

```text
rawAuthorizationHeader: "Bearer <UNTRUSTED_TOKEN>"
             |
             v
TrustedAuthenticationVerifier
             |
             +-- FAIL -> 401 challenge
             |
             +-- PASS -> AuthenticatedPrincipal:
                        subjectId="alice"
                        tenantId="tenant-7"
                        issuerId="trusted-idp"
                        scopes=["orders:read","orders:cancel"]
                        authenticationStrength="..."
```

Ở service layer, nên nhận **principal đã xác minh** chứ không tự parse lại token string hoặc nhận `sub` do request body cung cấp.

### 3.5. Authentication strength khác authorization

Một user có thể đăng nhập hợp lệ bằng password nhưng action “chuyển tiền lớn” yêu cầu **step-up authentication/MFA mới**. Đây là một yêu cầu về **mức đảm bảo authentication** gắn với policy của action, không đơn giản là body JSON thiếu field.

Không tự coi claim `amr` hoặc `acr` bất kỳ là đủ; cần giải thích/đối chiếu chúng theo issuer, OIDC policy và timestamp tương ứng. Sau step-up, server vẫn kiểm tra quyền sở hữu tài khoản và giới hạn nghiệp vụ.

### 3.6. Authentication thành công không cấp quyền vô hạn

Một principal Alice có session hợp lệ vẫn có thể:

- Đọc order của Alice nhưng không của Bob.
- Được cancel đơn chưa giao nhưng không được cancel đơn đã giao.
- Được xem hóa đơn nhưng không sửa số tiền đã đối soát.
- Chỉ truy cập dữ liệu trong tenant của mình.
- Không có quyền admin dù có email thuộc domain doanh nghiệp.

**Hệ thống kiểm soát quyền không được suy từ khả năng vận chuyển một header xác thực.**

## 4. Authorization: chủ thể, hành động, tài nguyên và ngữ cảnh

Một câu hỏi cấp quyền đầy đủ có dạng:

```text
Can(subject, action, resource, context) ?

subject:
  principal Alice thuộc tenant-7, authentication đã verify

action:
  orders.cancel

resource:
  order 812 thuộc tenant-7 và owner Alice

context:
  thời điểm, trạng thái xác thực, vai trò, delegation,
  chính sách tổ chức, kênh truy cập, risk score khi có
```

### 4.1. Scope không đủ xác định object permission

Giả sử token được cấp `orders:read`:

```http
GET /v1/orders/812 HTTP/1.1
Authorization: Bearer <ALICE_ACCESS_TOKEN>

```

Server phải kiểm tra **order 812 có thuộc phạm vi Alice được phép xem không**. Token có scope đọc order không phải một giấy phép đọc **mọi** order.

### 4.2. BOLA/IDOR: JWT hợp lệ nhưng thiếu object-level check

Một lỗi nguy hiểm:

```text
Alice -> GET /v1/orders/812 -> 200 (order của Alice)
Alice -> GET /v1/orders/913 -> 200 (order của Bob)

Gateway:
  access token signature OK
  scope orders:read OK

Orders Service:
  tìm order theo ID mà không kiểm tra owner/tenant
```

Đây là **Broken Object Level Authorization (BOLA)**, thường gắn với IDOR trong API. Thay JWT library, chuyển bearer token từ query vào header hoặc kiểm tra `exp` kỹ hơn **không sửa thiếu sót authorization này**.

### 4.3. RBAC, ABAC, ownership và policy

| Mô hình | Ví dụ | Rủi ro nếu dùng đơn độc |
|---|---|---|
| **RBAC** | Role `SUPPORT` có thể xem ticket | Role không tự xác định ticket của khách nào |
| **ABAC** | Policy xét tenant, sensitivity, time, region | Claims/context không đáng tin hoặc lỗi policy |
| **Ownership** | User chỉ sửa order do mình sở hữu | Không đủ cho delegated access/đồng sở hữu |
| **Scope-based** | Token có `orders:cancel` | Scope chưa nói order đã giao hay chưa |
| **Relationship-based** | Người được ủy quyền quản lý workspace | Phải quản lý quan hệ/expiry/revocation đúng |

Thông thường cần **kết hợp** nhiều tiêu chí, không phải chọn một mô hình thay tất cả mô hình còn lại.

### 4.4. Multi-tenant isolation

Nếu API dùng:

```http
GET /v1/tenants/tenant-8/orders/812 HTTP/1.1
Authorization: Bearer <ALICE_TENANT_7_TOKEN>

```

server không được tin `tenant-8` trong path chỉ vì user gửi nó. Tenant **phải được ràng buộc với principal đã xác thực và resource thực tế**, hoặc theo delegation policy được kiểm chứng.

Ngay cả khi user có role `ADMIN`, cần xác định **admin của tenant nào**.

### 4.5. Trả 403 hay masked 404?

Khi tài nguyên có thật nhưng người gọi không có quyền, server có thể trả:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Forbidden","status":403}
```

hoặc **404 Not Found** để không tiết lộ sự tồn tại của object:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Not Found","status":404}
```

Lựa chọn phụ thuộc API contract và threat model. **Masked 404 không thay việc kiểm tra quyền**; nó chỉ là cách diễn đạt kết quả cho caller.

### 4.6. Field-level authorization và response filtering

Alice có thể xem order tổng quan nhưng không được xem:

- Payment card details.
- Ghi chú nội bộ của bộ phận fraud.
- PII của người nhận nếu không liên quan đến vai trò.
- Internal risk score, hệ thống rule flags hoặc dữ liệu tenant khác.

Không vì GET được phép mà serialize toàn bộ entity vào JSON response. Có thể cần **projection/field-level policy** và data minimization.

### 4.7. AuthZ và business state có phần giao nhau

Ví dụ chính sách `orders.cancel` quy định:

- Alice có thể yêu cầu cancel order của mình.
- Support có thể cancel order khi có ủy quyền nội bộ.
- Order ở trạng thái SHIPPED không thể cancel.

Hai ý đầu liên quan **ai được hành động**; ý cuối liên quan **trạng thái nghiệp vụ**. Tùy thiết kế, policy engine có thể cùng xét cả hai, nhưng mã nguồn/kiểm thử phải giữ rõ **nguyên nhân từ chối** để không biến mọi trạng thái sai thành “user không có quyền”.

### 4.8. Kiểm tra quyền tại thời điểm thao tác

Lỗi thường gặp:

```text
10:00  API verify Alice được quyền và order ở trạng thái NEW.
10:01  Worker khác chuyển order thành SHIPPED.
10:02  API vẫn cancel order dựa trên dữ liệu đã đọc lúc 10:00.
```

Đây là nguy cơ **time-of-check/time-of-use (TOCTOU)**. Server cần kiểm tra lại business invariant trong transaction, optimistic locking/conditional update hoặc cơ chế concurrency khác. AuthZ ở đầu request **không thay** kiểm soát race condition khi ghi.

## 5. Business validation: JSON hợp lệ và user có quyền vẫn chưa đủ

Hãy phân biệt ít nhất ba nhóm kiểm tra:

1. **Cú pháp và representation:** body là JSON hợp lệ? Media type được hỗ trợ? Field có đúng kiểu?
2. **Dữ liệu và business semantics:** số tiền hợp lệ, currency được hỗ trợ, tồn kho đủ, order chưa giao, phương thức thanh toán còn hợp lệ?
3. **Tính nhất quán/concurrency:** resource version còn đúng, trạng thái không bị thay bởi request khác, idempotency key không bị dùng lại sai cách?

### 5.1. JSON có thể đúng cú pháp nhưng sai nghiệp vụ

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <PAYMENT_ACCESS_TOKEN>
Content-Type: application/json

{"orderId":812,"amount":-250000,"currency":"VND"}
```

Token có thể hợp lệ và principal có quyền tạo payment, nhưng **amount âm** vi phạm quy tắc nghiệp vụ/dữ liệu. Response có thể dùng `422 Unprocessable Content` khi media type và syntax được hiểu nhưng instructions không xử lý được theo semantics, hoặc một status khác theo API contract.

Đừng trả `401` chỉ vì body chứa số tiền không hợp lệ.

### 5.2. Trạng thái đơn hàng là một state machine

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> CONFIRMED: confirm
    NEW --> CANCELLED: cancel
    CONFIRMED --> SHIPPED: ship
    CONFIRMED --> CANCELLED: cancel (nếu chính sách cho phép)
    SHIPPED --> DELIVERED: deliver
    DELIVERED --> RETURN_REQUESTED: request return
    CANCELLED --> [*]
```

Nếu order đã SHIPPED, `cancel` không còn thuộc những transition hợp lệ. Đây là **business invariant**, ngay cả khi principal có `orders:cancel`.

Trạng thái SHIPPED có thể dẫn tới `409 Conflict` do xung đột với trạng thái hiện tại của resource (theo contract), không có nghĩa token bị thu hồi.

### 5.3. Business rule khác rule phân quyền

| Tình huống | AuthN | AuthZ | Business validation | Kết quả minh họa |
|---|---|---|---|---|
| Không có access token cho protected POST | Thất bại | Không đánh giá resource riêng tư | Không để lộ trạng thái order | 401 + challenge |
| Token giả mạo | Thất bại | Không tin claims | Không thực hiện action | 401 |
| Alice cancel order Bob | Thành công | Thất bại | Không tiết lộ trạng thái Bob | 403 hoặc masked 404 |
| Alice cancel order của mình đang NEW | Thành công | Thành công | Thành công | 200/204 hoặc status contract |
| Alice cancel order của mình đã SHIPPED | Thành công | Thành công | Thất bại | 409 theo contract |
| Alice tạo payment amount âm | Thành công | Thành công | Thất bại | 422 theo contract |
| Alice gửi malformed JSON | Có thể đã xác thực | Có thể đã xác thực | Không parse được | 400 theo contract |
| Alice PUT với stale If-Match | Thành công | Thành công | Concurrency precondition fail | 412 |
| API key hợp lệ nhưng quota vượt | Thành công ở key identity | Tùy API | Rate-limit policy | 429, có thể Retry-After |

### 5.4. Không để business logic tự decode Authorization header

**Không nên:**

```java
// PSEUDOCODE SAI:
String rawToken = request.header("Authorization");
String userId = decodeJwtWithoutVerify(rawToken).get("sub");
Order order = orderRepository.findById(id);
order.cancel(); // thiếu kiểm tra quyền và trạng thái
```

**Nên** tách boundary:

```text
HTTP security filter / gateway:
    parse credential -> verify -> trusted principal

Authorization layer:
    check principal/action/resource/tenant

Business application service:
    load current aggregate/version
    validate invariants
    execute atomic transition

HTTP adapter:
    map outcome -> status + safe response
```

Nếu cùng service phụ trách nhiều bước, **nó vẫn cần phân biệt logic và dữ liệu đầu vào đáng tin**.

### 5.5. “Client đã validate” không thay server validation

Frontend có thể disable nút Cancel nếu order đã SHIPPED, hoặc hiển thị cảnh báo hạn mức. Nhưng:

- HTTP client khác có thể gọi API trực tiếp.
- User có thể sửa request bằng DevTools.
- Trạng thái resource có thể đổi sau khi UI render.
- Mobile app cũ có thể chưa nhận business rule mới.
- Proxy/retry có thể gửi lại action ngoài dự kiến.

**Server phải enforce policy và invariants** bằng dữ liệu tin cậy tại thời điểm xử lý.

### 5.6. Không tin business fields do client tự khai

Ví dụ body:

```json
{
  "orderId": 812,
  "ownerId": "alice",
  "tenantId": "tenant-7",
  "status": "NEW",
  "amount": 250000
}
```

Không được tin `ownerId`/`tenantId`/`status` chỉ vì body ghi vậy. Server cần lấy owner/tenant/state **từ dữ liệu lưu trữ đã được bảo vệ**, kiểm tra identity và hợp đồng cập nhật. Với update/patch, tránh **mass assignment** khiến client tự sửa trường owner, role, price hoặc risk score.

### 5.7. Bảo vệ transaction khỏi race

Ví dụ optimistic locking:

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
If-Match: "order-v7"
Content-Type: application/json

{"shippingAddress":"..."}
```

Nếu order đã thay thành `order-v8`, server có thể trả:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Precondition Failed","status":412}
```

`412` liên quan điều kiện HTTP thất bại; nó **không** chứng minh token sai. `428 Precondition Required` có thể được API dùng khi yêu cầu caller cung cấp điều kiện như `If-Match` trước khi cập nhật.

### 5.8. Idempotency bảo vệ ý định nghiệp vụ

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <PAYMENTS_ACCESS_TOKEN>
Idempotency-Key: "pay-812-uuid-7a2b"
Content-Type: application/json

{"orderId":812,"amount":250000,"currency":"VND"}
```

Nếu request đã tới origin và server commit nhưng client mất response, retry POST có thể tạo trùng payment. **Idempotency key** theo API contract có thể giúp server nhận diện **cùng một logical operation**:

- Retry phải dùng **cùng key** và payload nhất quán.
- Key mới dùng cho operation mới.
- Server cần atomic dedup/operation fingerprint và retention policy.
- Dedupe không tự thay AuthN/AuthZ; phải kiểm tra credential/tenant thích hợp khi trả kết quả cũ.
- Gateway/proxy retry cũng cần tuân thủ budget/idempotency.

**Token refresh thành công không chứng minh payment POST trước chưa được xử lý**.

### 5.9. Không đánh đồng data validation và authorization error

Một lỗi như `{"reason":"too long"}` hoặc `amount < 0` không nên được giấu dưới thông điệp `"unauthorized"` chỉ vì ứng dụng chọn tiện trả một mã duy nhất cho mọi lỗi. Điều đó:

- Khiến client refresh token không cần thiết.
- Che mất business rule thực tế.
- Gây khó khăn cho monitoring và contract tests.
- Khiến SDK retry request không thể thành công nếu input không đổi.

Cần map lỗi ra **status và machine-readable code** phù hợp, nhưng không làm lộ thông tin riêng của resource hoặc policy nội bộ không cần thiết.

## 6. Chọn HTTP status: truyền thông, xác thực, phân quyền hay nghiệp vụ?

HTTP status là **kết quả của một request HTTP ở lớp giao thức**, không phải toàn bộ kết quả nghiệp vụ. Tuy vậy, chọn đúng status giúp client biết **có nên cấp lại credential, sửa request, giải quyết conflict hay retry**.

### 6.1. Bảng tình huống và cách diễn đạt

| Status | Bối cảnh phù hợp | Không nên diễn giải là |
|---|---|---|
| **`200 OK`** | GET dữ liệu thành công hoặc action trả representation thành công | Mọi quy trình bất đồng bộ đã hoàn tất |
| **`201 Created`** | Tạo resource thành công, có thể có `Location` | Credential đã được cấp cho mọi resource mới |
| **`202 Accepted`** | Đã chấp nhận request để xử lý nhưng chưa có kết quả cuối | Business process chắc chắn đã hoàn tất |
| **`204 No Content`** | Action thành công nhưng không có response content | Lỗi body bị thiếu cần retry |
| **`400 Bad Request`** | Malformed syntax/invalid request framing hoặc đầu vào không thể hiểu theo contract | Mọi lỗi đều do authentication |
| **`401 Unauthorized`** | Protected resource cần credential hợp lệ | User hợp lệ nhưng đơn hàng đã giao |
| **`403 Forbidden`** | Server hiểu request nhưng từ chối; thường vì authorization/policy | Chắc chắn token hết hạn |
| **`404 Not Found`** | Resource không có hoặc che giấu sự tồn tại vì quyền | Bằng chứng object chắc chắn chưa bao giờ tồn tại |
| **`405 Method Not Allowed`** | Resource không hỗ trợ method; response cần `Allow` | Request thiếu token |
| **`406 Not Acceptable`** | Không tạo representation phù hợp negotiation theo contract | Credential không hợp lệ |
| **`407 Proxy Authentication Required`** | Proxy cần authentication riêng | Orders API từ chối nghiệp vụ |
| **`408 Request Timeout`** | Server không nhận request hoàn chỉnh trong thời gian quy định | Token hết hạn |
| **`409 Conflict`** | Operation xung đột trạng thái hiện tại của tài nguyên | JSON syntax sai hoặc API key sai |
| **`412 Precondition Failed`** | `If-Match`/điều kiện request sai | Thiếu scope |
| **`415 Unsupported Media Type`** | Không hỗ trợ media type của request content | Lỗi business state |
| **`422 Unprocessable Content`** | Hiểu media type/syntax nhưng không xử lý được nội dung theo semantics | Không có credential |
| **`425 Too Early`** | Nguy cơ replay early-data theo HTTP semantics | Authorization error |
| **`428 Precondition Required`** | Server yêu cầu conditional request | 401 do thiếu Bearer |
| **`429 Too Many Requests`** | Rate limit/quota | Mọi vấn đề đều sửa bằng token mới |
| **`500 Internal Server Error`** | Lỗi server không xử lý được | Lỗi mà client chắc chắn sửa bằng dữ liệu khác |
| **`502 Bad Gateway` / `504 Gateway Timeout`** | Intermediary gặp lỗi/timeout upstream | Chắc chắn origin chưa thực hiện side effect |
| **`503 Service Unavailable`** | Dịch vụ tạm không sẵn sàng | Thiếu quyền của user |

Một API có thể chọn mapping khác cho từng lỗi ứng dụng. Cần **thống nhất contract** và tránh đánh tráo ý nghĩa căn bản của status. Ví dụ một resource không hỗ trợ `PUT` không nên trả `401` để che mọi lỗi method nếu không có lý do bảo mật phù hợp; cũng không đưa thông tin resource riêng ra trước khi AuthZ.

### 6.2. 401: authentication challenge của origin

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0
Cache-Control: no-store

```

Theo HTTP authentication framework, response 401 phải bao gồm **ít nhất một `WWW-Authenticate` challenge phù hợp**. Với Bearer, khi token đã gửi nhưng không được chấp nhận, có thể dùng:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Length: 0

```

`invalid_token` không nhất thiết là hết hạn; còn có thể do token bị revoke, sai audience/purpose hoặc không được xác minh.

### 6.3. 403: quyền không đủ

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:cancel"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Forbidden","status":403}
```

Một token hợp lệ nhưng thiếu scope là ví dụ về **authorization failure**. Tùy policy, có thể từ chối vì owner/tenant/role và không công khai mọi chi tiết. Đừng tự refresh token vô hạn hoặc thử admin credential để lách 403.

### 6.4. 409: principal được phép nhưng action xung đột state

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-9f31

{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Order cannot be cancelled in its current state",
  "status": 409,
  "code": "ORDER_STATE_CONFLICT",
  "requestId": "req-9f31"
}
```

Đây là **một lựa chọn contract minh họa**: order hiện tại không chấp nhận transition cancel. Không trả `401 invalid_token` cho lỗi này, vì client có thể đang dùng credential hoàn toàn hợp lệ.

### 6.5. 422: nội dung đúng cú pháp nhưng vi phạm business constraints

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-payment-amount",
  "title": "Invalid payment amount",
  "status": 422,
  "code": "INVALID_AMOUNT"
}
```

Giá trị `amount=-250000` là ví dụ kiểm tra semantics của dữ liệu. **`422` không phải lựa chọn bắt buộc cho mọi validation error**, nhưng khi dùng cần ý nghĩa rõ và không lộ chi tiết nội bộ nhạy cảm.

### 6.6. 400 và 415: phải đọc body trước khi biết lỗi cú pháp?

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"items": [
```

Nếu JSON malformed, `400` có thể phù hợp. Nếu request tuyên bố media type không được hỗ trợ:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/xml

<order><item>1</item></order>
```

server có thể trả `415 Unsupported Media Type`. Những lỗi này thuộc **định dạng/representation**, không có nghĩa Bearer token thất bại.

**Thứ tự validate cần tránh side channel:** chỉ parse tối thiểu để bảo vệ HTTP framing/size và dispatch an toàn, không công khai business state/field-level errors cho principal chưa được phép. Một số endpoints yêu cầu auth trước khi kiểm tra chi tiết body để tránh tiết lộ schema.

### 6.7. 405 và header Allow

```http
POST /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH
Content-Length: 0

```

`Allow` mô tả những methods được hỗ trợ cho resource target theo HTTP semantics; nó **không phải danh sách những methods user hiện tại được phân quyền**. Việc method được cho phép ở cấp HTTP không chứng minh Alice được phép PATCH order của Bob.

### 6.8. 412/428: concurrency precondition

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json

{"type":"about:blank","title":"Precondition Required","status":428}
```

Server có thể yêu cầu update dựa trên `If-Match` để tránh ghi đè thay đổi của người khác. Khi có điều kiện nhưng ETag không khớp, `412` có thể thích hợp.

Điều kiện HTTP được đánh giá theo **precondition semantics** và authorization; `If-Match` không thay quyền. Một client có thể **được phép sửa** nhưng vẫn bị 412 vì bản dữ liệu đã stale.

### 6.9. 429/503 và Retry-After

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Length: 0

```

Đây là vấn đề **rate-limiting**, không phải “token đã hết hạn”. `Retry-After` có thể là số giây hoặc HTTP-date, chỉ dẫn khoảng chờ nhưng client vẫn cần retry budget/deadline và tính an toàn của method.

`503` là một tín hiệu dịch vụ tạm không sẵn sàng. Với `POST` payment đã được gửi rồi timeout/504, **không có response không chứng minh side effect chưa xảy ra**; cần idempotency và reconciliation.

### 6.10. 202 và kết quả business bất đồng bộ

```http
HTTP/1.1 202 Accepted
Location: /v1/jobs/job-102
Content-Type: application/json
Cache-Control: no-store

{"jobId":"job-102","state":"QUEUED"}
```

`202` có thể cho biết **request đã được chấp nhận nhưng chưa xử lý xong**. Client không nên ghi nhận payment/order là hoàn tất chỉ vì status 202.

Một thiết kế có thể cung cấp job/status endpoint, callback/webhook và idempotency/reconciliation. Authorization cho việc xem status job vẫn phải được kiểm tra.

## 7. Problem Details: tách trạng thái giao thức khỏi mã nghiệp vụ

**RFC 9457** định nghĩa `application/problem+json` để biểu diễn chi tiết lỗi HTTP. Body có thể kèm:

```json
{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "This operation is not available for the current state.",
  "instance": "/problems/occurrences/req-9f31",
  "code": "ORDER_NOT_CANCELLABLE",
  "requestId": "req-9f31"
}
```

**Lưu ý:**

- `type` định danh **loại vấn đề**, có thể dùng một URI tài liệu được phép truy cập.
- `title` là tên ngắn cho loại lỗi.
- `status` trong body mang tính **advisory**, không thay HTTP status thực.
- `detail` có thể thay đổi theo ngữ cảnh/ngôn ngữ; client không nên parse logic bằng so khớp văn bản tự do.
- `instance` có thể định danh lần xảy ra lỗi; không đặt URL chứa token hoặc dữ liệu riêng không cần thiết.
- `code` và `requestId` là **extension members theo API contract**, không phải thành phần bắt buộc của chuẩn.

### 7.1. Không dùng body lỗi để làm lộ authentication data

**Không nên:**

```json
{
  "title": "Unauthorized",
  "detail": "Submitted token eyJ... is invalid",
  "ownerEmail": "bob@example.test",
  "stackTrace": "AuthFilter.parse(AuthFilter.java:91)"
}
```

**Nên:** response ngắn, mã lỗi an toàn, request ID, challenge HTTP phù hợp. Log nội bộ theo **allowlist**, không ghi nguyên `Authorization`, `Cookie`, `Proxy-Authorization`, password, query có secret hoặc refresh token.

### 7.2. Không để client suy lỗi dựa vào thông báo có thể bản địa hóa

```text
HTTP status: 409
problem.type: /problems/order-state-conflict
problem.code: ORDER_NOT_CANCELLABLE
problem.title: "Không thể hủy đơn ở trạng thái hiện tại"
```

Nếu `title` đổi sang tiếng Anh, client vẫn xử lý theo **status/type/code** đã được contract hóa. Business decision không nên phụ thuộc câu tiếng Việt cố định.

### 7.3. AuthN/permission và business error có thể cùng dùng problem+json

`Content-Type: application/problem+json` **không** cho biết lỗi thuộc lớp nào. Một 401, 403, 409, 422, 500 đều có thể dùng Problem Details. Cần đọc **HTTP status + WWW-Authenticate nếu là auth challenge + type/code** theo contract.

### 7.4. Content negotiation không thay nghĩa của status

Client có thể gửi:

```http
Accept: application/json, application/problem+json
Accept-Language: vi
```

Server có thể chọn response format theo contract. Một gateway hoặc proxy có thể trả HTML/empty body dù client muốn JSON, nên client phải kiểm tra **Content-Type thực nhận**. `Accept` không gia hạn token, không nâng scope và không đổi business state.

### 7.5. Những response không có body

- `HEAD`: không có response content theo semantics của method.
- `204 No Content`: không có content.
- `304 Not Modified`: không có content, phục vụ revalidation.

Không bắt client parse JSON từ HEAD/204/304. **ETag khớp không cấp quyền truy cập**; việc cache dùng lại body phải tuân thủ chính sách authentication/authorization.

## 8. Kiến trúc Java: giữ ranh giới ở HTTP adapter, security layer và domain service

Một Java service có thể được tổ chức:

```text
HTTP request
  |
  +--> HTTP adapter:
  |      parse method, route, headers, body, content negotiation
  |
  +--> Authentication middleware:
  |      verify credential/session -> AuthenticatedPrincipal
  |
  +--> Authorization policy:
  |      action/resource/tenant/owner check
  |
  +--> Application service:
  |      validate business input and current state
  |      perform transaction / publish event via reliable pattern
  |
  +--> HTTP response adapter:
         map typed outcome to status + safe problem/representation
```

**Điểm quan trọng:** business application service **không tự tin raw HTTP header**. Nó được truyền **principal đã xác minh** và input đã parse, rồi kiểm tra thêm các điều kiện mà transport layer không thể biết.

### 8.1. Java 11: miền nghiệp vụ không đọc Authorization header

Ví dụ class Java độc lập minh họa policy và business transition. **`Principal` trong demo được tạo thủ công để thử quy tắc; ở production chỉ security layer tin cậy được tạo principal sau token/session verification.** Không dùng đoạn code này làm middleware xác thực thật.

```java
import java.util.Set;

public final class OrderAuthorizationAndBusinessDemo {
    enum OrderState {
        NEW, CONFIRMED, SHIPPED, DELIVERED, CANCELLED
    }

    enum Outcome {
        CANCELLED, UNAUTHENTICATED, FORBIDDEN,
        NOT_FOUND, INVALID_REASON, STATE_CONFLICT
    }

    // Security layer tin cậy chịu trách nhiệm tạo principal.
    // Demo không chứa code decode JWT hoặc giả vờ verify token.
    static final class Principal {
        final String subjectId;
        final String tenantId;
        final Set<String> scopes;

        Principal(String subjectId, String tenantId,
                  Set<String> scopes) {
            this.subjectId = subjectId;
            this.tenantId = tenantId;
            this.scopes = Set.copyOf(scopes);
        }
    }

    static final class Order {
        final long id;
        final String ownerId;
        final String tenantId;
        OrderState state;

        Order(long id, String ownerId, String tenantId,
              OrderState state) {
            this.id = id;
            this.ownerId = ownerId;
            this.tenantId = tenantId;
            this.state = state;
        }
    }

    static Outcome cancel(
            Principal principal, Order order, String reason) {

        // AuthN: caller phải có verified principal.
        if (principal == null) {
            return Outcome.UNAUTHENTICATED;
        }

        if (order == null) {
            return Outcome.NOT_FOUND;
        }

        // AuthZ: không tiết lộ order ngoài tenant/owner.
        if (!principal.tenantId.equals(order.tenantId)
                || !principal.subjectId.equals(order.ownerId)) {
            return Outcome.NOT_FOUND; // masked 404 theo policy demo
        }

        // AuthZ: action permission.
        if (!principal.scopes.contains("orders:cancel")) {
            return Outcome.FORBIDDEN;
        }

        // Validation: input đúng yêu cầu business.
        if (reason == null || reason.isBlank()
                || reason.length() > 200) {
            return Outcome.INVALID_REASON;
        }

        // Business invariant: trạng thái phải cancellable.
        if (order.state != OrderState.NEW
                && order.state != OrderState.CONFIRMED) {
            return Outcome.STATE_CONFLICT;
        }

        // Chỉ là mô phỏng in-memory. Trong production,
        // kiểm tra state + ghi phải được atomic/transactional.
        order.state = OrderState.CANCELLED;
        return Outcome.CANCELLED;
    }

    static int httpStatus(Outcome outcome) {
        switch (outcome) {
            case CANCELLED:
                return 204;
            case UNAUTHENTICATED:
                return 401;
            case FORBIDDEN:
                return 403;
            case NOT_FOUND:
                return 404;
            case INVALID_REASON:
                return 422;
            case STATE_CONFLICT:
                return 409;
            default:
                return 500;
        }
    }

    public static void main(String[] args) {
        Principal alice = new Principal(
                "alice", "tenant-7",
                Set.of("orders:read", "orders:cancel"));

        Order ownNew = new Order(
                812, "alice", "tenant-7", OrderState.NEW);
        Order ownShipped = new Order(
                813, "alice", "tenant-7", OrderState.SHIPPED);
        Order bobOrder = new Order(
                914, "bob", "tenant-8", OrderState.NEW);

        System.out.println(httpStatus(
                cancel(alice, ownNew, "Customer request"))); // 204
        System.out.println(httpStatus(
                cancel(alice, ownShipped, "Late request")));  // 409
        System.out.println(httpStatus(
                cancel(alice, bobOrder, "Not mine")));        // 404
        System.out.println(httpStatus(
                cancel(null, ownNew, "No principal")));      // 401
    }
}
```

Đoạn code biên dịch trên **Java 11+** với `Set.of` và `String.isBlank`. Nó cố ý không dùng framework HTTP hoặc DB để nhấn mạnh các bước nghiệp vụ **nhận principal đã tin cậy**, không đọc raw Bearer token.

### 8.2. Vì sao không trả 200 cho mọi Outcome?

Một API có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"error":"TOKEN_EXPIRED"}
```

Điều đó che đi HTTP authentication failure và phá kỳ vọng của HTTP clients, caching/retry/monitoring. Với protected resource, `401` và challenge phù hợp cho missing/invalid credentials, `403` khi không được phép, `409` cho state conflict theo contract.

Tuy nhiên **business status nằm trong representation** vẫn hợp lý khi một HTTP GET **thành công trong việc đọc dữ liệu**, ví dụ `{"paymentStatus":"PENDING"}`. Không phải mọi trường có tên `status` trong JSON là lỗi.

### 8.3. Thứ tự xử lý cần tránh lộ thông tin

Ở demo, check owner/tenant xảy ra **trước khi thông báo state conflict**. Nếu đảo ngược:

```java
// PSEUDOCODE CỐ Ý SAI
if (order.state == SHIPPED) return STATE_CONFLICT;
if (!isOwner(principal, order)) return FORBIDDEN;
```

Alice có thể phân biệt order của Bob đang SHIPPED hay NEW dựa trên HTTP response. Việc kiểm tra authorization trước khi trả **business detail** giúp hạn chế side channel.

**Lưu ý:** Hệ thống thật cần chọn policy che giấu cho resource, kiểm tra row-level tenant isolation và tránh timing/data discrepancies không phù hợp, chứ không chỉ sắp thứ tự if statements.

### 8.4. Transaction boundary không nằm ở HTTP header

Demo thay `order.state` trong memory, không xử lý nhiều threads/DB. Production cần:

- Load resource với tenant scoping tin cậy.
- Kiểm tra quyền và business state gần thời điểm cập nhật.
- Cập nhật atomically hoặc dùng optimistic locking/version.
- Tránh lost update; có unique constraints khi cần.
- Xử lý event/outbox nếu có downstream messages.
- Dedupe logical operation nếu có retry.
- Không tự coi bearer token/session là một transaction lock.

### 8.5. AuthenticatedPrincipal phải có nguồn gốc đáng tin

Một phương thức public nhận JSON:

```json
{"subjectId":"admin","tenantId":"tenant-1","scopes":["orders:cancel"]}
```

không được phép tạo principal tin cậy chỉ từ body này. Tương tự, header do client tự gửi:

```http
X-Authenticated-User: admin
X-Scopes: orders:cancel
```

không thay security middleware. Gateway cần **strip/overwrite identity headers**, và origin chỉ chấp nhận verified identity context đi qua kết nối/trust boundary đã bảo vệ.

### 8.6. Không để exception serializer làm lộ secret

Khi validation fail, tránh:

```text
Invalid order request:
Authorization: Bearer <TOKEN>
body: {... "password": "<PASSWORD>" ...}
stackTrace: internal.auth.SignatureVerifier.java:112
```

Trả Problem Details an toàn và log **request ID, route template, policy reason code** theo allowlist. Đừng ghi raw URI/query, Cookie, Authorization hoặc token endpoint payload.

## 9. Java 11 HTTP client: đọc status rồi quyết định hành động đúng lớp

Ví dụ sau minh họa client gửi GET, phân loại status và **không tự refresh token vì business conflict**. Endpoint và token đều giả định. Đây không phải một OAuth library; ứng dụng phải lấy token bằng luồng hợp lệ.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class HttpLayerAwareClient {
    public static void main(String[] args) {
        String token = System.getenv("ACCESS_TOKEN");
        if (token == null || token.isBlank()) {
            System.err.println("Missing sandbox ACCESS_TOKEN");
            return;
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://api.example.test/v1/orders/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Authorization", "Bearer " + token)
                .header("Accept",
                        "application/json, application/problem+json")
                .GET()
                .build();

        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            int status = response.statusCode();

            if (status == 401) {
                System.out.println("Authentication challenge: "
                        + "verify credential flow, don't retry forever");
            } else if (status == 403) {
                System.out.println("Authorization denied; not a token refresh fix");
            } else if (status == 404) {
                System.out.println("Not found or intentionally concealed");
            } else if (status == 409 || status == 412
                    || status == 422) {
                System.out.println("Business/data/precondition issue");
            } else if (status == 429 || status == 503) {
                System.out.println("Rate/server availability; use bounded policy");
            } else if (status >= 300 && status < 400) {
                System.out.println("Inspect redirect before forwarding token");
            } else if (status >= 200 && status < 300) {
                System.out.println("HTTP request succeeded");
            } else {
                System.out.println("Handle HTTP " + status
                        + " by API contract");
            }
        } catch (IOException ex) {
            System.err.println("Transport error: "
                    + ex.getClass().getSimpleName());
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            System.err.println("Interrupted; do not continue retry");
        }
    }
}
```

### 9.1. Những điểm ví dụ này cố ý làm rõ

1. `HttpResponse` có **HTTP status thực** khi request đã nhận response; `IOException` có thể xảy ra khi DNS/TLS/connect/stream thất bại, **không tự là HTTP 401**.
2. `401` liên quan credential authentication; `403` liên quan permission/policy; `409/412/422` liên quan business/data/preconditions theo contract.
3. `429/503` yêu cầu retry budget/deadline/backoff khi phù hợp; không thay credential để lách quota.
4. `Redirect.NEVER` cho phép kiểm tra `Location` trước khi gửi `Authorization` sang origin mới.
5. `BodyHandlers.discarding()` tiêu thụ response body hữu hạn; không giữ stream HTTP lỗi chưa đóng.
6. Không log nguyên Bearer token, raw request object hoặc body lỗi.
7. Code chỉ minh họa **GET**; không dùng nguyên chính sách retry cho POST/PATCH có side effects.

### 9.2. Muốn đọc Problem Details thì sao?

Một client có thể dùng `BodyHandlers.ofString()` với **response size limits và Content-Type checks** theo thư viện/contract, rồi parse `application/problem+json`. Body lỗi có thể là HTML từ gateway hoặc rỗng từ 401/403/HEAD; không parse JSON khi chưa kiểm tra.

`status` trong body Problem Details là advisory, **không được coi là status HTTP thực** nếu nó mâu thuẫn với `response.statusCode()`.

### 9.3. Đừng tự gọi token endpoint khi nhận mọi 4xx

Ví dụ:

```text
401 Bearer invalid_token:
  có thể refresh/reauth theo flow được cấp phép, giới hạn số lần

403 insufficient_scope / BOLA:
  kiểm tra quyền, không cố đổi token nhiều lần để lách

409 order state conflict:
  hiển thị trạng thái mới, không gọi /token

412 stale ETag:
  re-read resource/merge theo policy, không gọi /token

422 invalid amount:
  sửa input, không gọi /token

429 quota:
  chờ theo Retry-After/budget, không xoay token để tăng quota
```

Việc **bên nào chịu trách nhiệm** rõ ràng giúp client hành động đúng và tránh biến lỗi nghiệp vụ thành lỗi bảo mật/độ tin cậy.

## 10. Hành trình request hoàn chỉnh: HTTP → identity → policy → nghiệp vụ

Giả sử Alice muốn hủy order 812 thuộc chính Alice. Đây là một request `POST` có side effect; endpoint có thể dùng idempotency key theo contract để giảm nguy cơ thực hiện trùng.

### 10.1. Sequence từ client đến database

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant S as Orders Service
    participant P as AuthZ Policy
    participant DB as Database
    C->>G: POST /orders/812/cancel + Bearer + JSON
    G->>G: Check TLS, request routing, verify credential (nếu phụ trách)
    alt Credential không hợp lệ
        G-->>C: 401 + WWW-Authenticate
    else Principal đáng tin
        G->>S: Forward request + protected identity context
        S->>DB: Load order scoped by tenant
        DB-->>S: Owner, current state, version
        S->>P: Can(principal, cancel, order, context)?
        alt Không được quyền
            P-->>S: DENY
            S-->>C: 403 hoặc masked 404
        else Có quyền
            P-->>S: ALLOW
            S->>S: Validate reason, state transition
            alt Order đã SHIPPED
                S-->>C: 409 order-state-conflict
            else Order cancellable
                S->>DB: Atomic update + version/idempotency check
                DB-->>S: Commit success
                S-->>C: 204 No Content
            end
        end
    end
```

**Đọc sơ đồ:** gateway có thể xác minh credential, nhưng **Orders Service vẫn phải kiểm soát resource ownership và business state**. Nếu gateway chuyển principal qua header nội bộ, origin phải biết đó là context tin cậy, không nhận một header giả do client tự đưa vào.

### 10.2. Cùng một request URL nhưng các kết quả khác nhau

| Request | Token/session | Quyền Alice | Order state | Response minh họa |
|---|---|---|---|---|
| POST cancel order 812 | Không có | Chưa biết | Không tiết lộ | 401 |
| POST cancel order 812 | Sai issuer/audience | Chưa được tin | Không tiết lộ | 401 |
| POST cancel order 812 | Hợp lệ | Thiếu `orders:cancel` | Không tiết lộ | 403 |
| POST cancel order 913 của Bob | Hợp lệ | Không sở hữu | Không tiết lộ | 404 masked |
| POST cancel order 812 của Alice | Hợp lệ | Có | SHIPPED | 409 |
| POST cancel order 812 của Alice | Hợp lệ | Có | NEW | 204 |
| POST cancel order 812 của Alice | Hợp lệ | Có | NEW nhưng malformed JSON | 400 theo contract |

Thứ tự check thực tế phải cân bằng hiệu năng, việc parse request, cơ chế framework và privacy. Không phát **business state error** cho user chưa có quyền biết tài nguyên.

### 10.3. Policy và business state thay đổi giữa hai attempts

Request đầu:

```text
10:00:00 Alice đã được cấp orders:cancel
10:00:01 Order 812 trạng thái NEW
10:00:02 Server commit CANCELLED, response bị mất trên mạng
```

Request lại:

```text
10:00:05 Client retry POST vì chưa thấy response
10:00:06 Server thấy order đã CANCELLED
```

Nếu endpoint có **idempotency key ổn định**, server có thể trả kết quả đã lưu theo contract mà không tạo thêm side effect. Nếu không có, retry có thể trả 409 hoặc thực hiện tác vụ khác ngoài ý muốn.

**Transport uncertainty và business operation outcome không giống nhau.** Client không tự khẳng định “thao tác thất bại” chỉ vì timeout, dù bearer token có còn hiệu lực.

## 11. Gateway, reverse proxy và trust boundaries

### 11.1. Gateway xác thực thay origin không làm mất trách nhiệm AuthZ

Một sơ đồ phổ biến:

```text
Public client
    |
    v
API Gateway
    |-- verify token, reject 401
    |-- rate limit 429 / WAF policy 403
    |-- strip untrusted identity headers
    v
Orders Service
    |-- read verified principal
    |-- enforce owner/tenant/action
    |-- validate order state / input
    v
Data store
```

**Sai lầm:** vì gateway đã verify JWT, Orders Service bỏ mọi owner/tenant check. Một token Alice hợp lệ có thể bị dùng để gọi resource Bob nếu service không kiểm tra object-level permission.

### 11.2. Trusted headers cần có nguồn tin cậy

Client ác ý có thể gửi:

```http
GET /v1/orders/913 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ALICE_TOKEN>
X-Verified-User: bob
X-Tenant-ID: tenant-8

```

Nếu origin tin `X-Verified-User` do client tự khai, attacker có thể bypass authorization. Gateway phải **loại bỏ/ghi đè những headers dành cho verified identity** ở trust boundary; origin chỉ tin chúng qua kênh đã bảo vệ, ví dụ mTLS nội bộ hoặc một signed context có validator đúng.

**Đừng dùng sự hiện diện của header thay cho verification.**

### 11.3. Forward proxy khác API gateway

Một forward proxy có thể yêu cầu:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corp"
Content-Length: 0

```

Đó là kiểm tra quyền dùng **proxy network path**, không phải chính sách Order cancel. Sau khi proxy chấp nhận CONNECT và client thiết lập TLS tới origin, Orders API vẫn cần xác thực/ủy quyền riêng.

Đặc biệt, một lỗi certificate/TLS trước khi có HTTP response **không phải 401 hoặc 407**, và không nên được sửa bằng cách tắt TLS validation.

### 11.4. Endpoint hoàn tất AuthN ở gateway nhưng lỗi do service

Một request có thể đi qua gateway thành công rồi nhận:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{"type":"about:blank","title":"Conflict","status":409}
```

Không log “JWT validation failed” cho 409, và không đổ lỗi cho gateway authentication nếu Orders Service quyết định state conflict.

Ngược lại, nếu client nhận 401 và service controller không có log request, gateway/WAF có thể đã chặn trước origin. **Request ID/trace theo từng chặng** hữu ích hơn suy diễn từ một status.

### 11.5. Identity ở downstream

Nếu Orders Service gọi Billing Service, nó cần xác định:

- Dùng **service identity** hay delegated user identity?
- Token có audience cho Billing Service không?
- Downstream có quyền riêng trên resource không?
- Dữ liệu order/payment được chuyển có thuộc đúng tenant không?
- Downstream có cần tự xác minh hoặc chỉ tin một protected channel có delegation policy?

Không tự forward browser cookie, access token của Orders API hoặc proxy password cho mọi downstream chỉ vì gọi nội bộ.

### 11.6. Đừng ghi raw credentials để điều tra lỗi nghiệp vụ

Một log đủ dùng:

```json
{
  "event": "order_cancel_rejected",
  "route": "POST /v1/orders/{orderId}/cancel",
  "status": 409,
  "code": "ORDER_STATE_CONFLICT",
  "requestId": "req-9f31",
  "durationMs": 24
}
```

Không cần `Authorization`, session ID, owner email của người khác, raw JSON body hoặc stack trace. Tách audit **AuthN failure / AuthZ deny / business validation reject** bằng mã sự kiện an toàn.

## 12. Browser, CORS và CSRF: giao thức browser không cấp quyền nghiệp vụ

### 12.1. CORS có nhiệm vụ riêng

Browser gửi request cross-origin:

```http
OPTIONS /v1/orders/812/cancel HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type

```

Preflight thành công có thể là:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Authorization, Content-Type
Vary: Origin

```

Điều này **chỉ cho phép browser thực hiện cross-origin request theo CORS policy**. Nó không chứng minh Alice được phép cancel order 812. POST thật vẫn phải AuthN/AuthZ/business validation.

### 12.2. CORS error không chứng minh token sai

Nếu gateway trả 401/403 nhưng không có CORS headers hợp lệ, frontend có thể chỉ thấy `TypeError: Failed to fetch` và không đọc được response status. Đó có thể là **browser policy exposure issue**, không phải một HTTP 401 được script quan sát trực tiếp.

Browser có thể cần `Access-Control-Expose-Headers: WWW-Authenticate` nếu ứng dụng được phép đọc challenge header. Nhưng **expose header không nâng quyền**.

### 12.3. Cookie session và CSRF

Với cookie-based authentication, browser có thể tự gửi cookie:

```http
POST /v1/orders/812/cancel HTTP/1.1
Cookie: __Host-session=<SESSION_ID>
Origin: https://app.example.test
Content-Type: application/json

{"reason":"Customer request"}
```

Server cần CSRF controls thích hợp cho cookie-authenticated state-changing requests (ví dụ anti-CSRF token/Origin validation, SameSite policy theo threat model).

**CSRF protection khác authentication và authorization:**

- Session hợp lệ xác định principal.
- CSRF control giúp bảo đảm request ghi không bị một site khác kích hoạt trái ý người dùng.
- AuthZ kiểm tra Alice có quyền cancel order.
- Business logic kiểm tra order chưa SHIPPED.

Không dùng CORS như cơ chế phòng CSRF duy nhất hoặc thay business state validation.

### 12.4. Frontend disable button không thực thi policy

```javascript
// Ví dụ UI giúp trải nghiệm, không phải security enforcement.
const canShowCancel =
  order.ownerId === currentUser.id &&
  ["NEW", "CONFIRMED"].includes(order.status);
```

Một user có thể gọi API trực tiếp qua cURL hoặc chỉnh client state. **Server phải xác minh** ownership, token và trạng thái từ dữ liệu tin cậy trong transaction. UI chỉ là gợi ý/trải nghiệm.

### 12.5. HTML login redirect không phải JSON API success

Nếu cookie session hết hạn, server có thể trả:

```http
HTTP/1.1 302 Found
Location: /login
Content-Length: 0

```

Nếu fetch/HTTP client tự follow và nhận `200 text/html` từ trang login, không nên coi đó là kết quả JSON của cancel order. Với APIs, cần contract rõ về 401/redirect và client phải kiểm tra **redirect chain/Content-Type**.

**Không tự phát lại POST có side effect** sau khi đăng nhập lại nếu không có idempotency/reconciliation và user intent phù hợp.

## 13. Cache và conditional requests: representation không thay quyền

### 13.1. Một response riêng không được share sai principal

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"orderId":812,"ownerId":"alice","status":"NEW"}
```

Các cache directives ví dụ giúp giảm nguy cơ lưu representation nhạy cảm. Với request có `Authorization`, shared cache chịu hạn chế đặc biệt theo **RFC 9111**. Với Cookie hoặc custom API key, cache policy cần xét rõ key/isolation, không mặc định cache đã biết user/tenant.

**Cache hit không thay AuthN/AuthZ.** Nếu CDN trả body order của Alice cho Bob chỉ vì cùng URL, đó là lỗi data isolation nghiêm trọng.

### 13.2. ETag không phải permission token

Client gửi:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ALICE_ACCESS_TOKEN>
If-None-Match: "order-v7"

```

Server có thể trả `304 Not Modified` khi điều kiện HTTP/cache phù hợp, nhưng **phải bảo đảm caller vẫn được phép nhận representation đã cache**. Nếu token bị revoke hoặc order chuyển owner/tenant, không được bypass authorization vì ETag khớp.

### 13.3. If-Match không cho phép sửa một object không sở hữu

```http
PATCH /v1/orders/913 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ALICE_ACCESS_TOKEN>
If-Match: "order-v7"

```

Một ETag đúng phiên bản order Bob **không làm Alice thành owner**. Chỉ sau AuthZ phù hợp, server mới xử lý preconditions và cập nhật business state theo contract/privacy policy.

### 13.4. Không cache lỗi 401/403 và business details sai cách

Một 401 có thể kèm:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

`no-store` giúp cache không lưu message theo HTTP cache rules, nhưng **không tự xóa gateway/access logs**. Nếu CDN cache 401 theo URL và phục vụ lại sau khi client có token mới, client có thể refresh liên tục vô ích. Tương tự, cache business conflict chứa state riêng của một order cũng phải theo privacy/isolation policy.

## 14. Redirect và HTTP version: giữ ranh giới qua nhiều hop

### 14.1. Redirect có thể chuyển credential sai origin

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

Một client đang dùng Bearer token của Orders API **không được mặc định forward token** sang origin khác. Kiểm tra scheme/hostname/port, token audience, redirect count, method và request body.

Đối với `307/308`, method và body được giữ theo semantics của redirect; việc tự follow một POST có password, refresh token hoặc payment body có thể đặc biệt nguy hiểm. Với API nhạy cảm, một HTTP client có thể tắt automatic redirect để quan sát từng hop.

### 14.2. HTTP/1.1, HTTP/2 và HTTP/3 giữ cùng trách nhiệm

| Thành phần | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Method | `POST /... HTTP/1.1` | `:method: POST` | `:method: POST` |
| Target | Request line/Host | `:path`, `:authority`, `:scheme` | Tương tự HTTP semantics qua QUIC |
| Credential | `Authorization: Bearer ...` | `authorization` header field | Cùng ý nghĩa |
| Status | `HTTP/1.1 403 Forbidden` | `:status: 403` | `:status: 403` |
| Body | Content-Length/chunked/close | DATA frames | HTTP/3 streams |
| Authorization | Server application/policy | Không thay | Không thay |
| Business invariants | Server application/DB | Không thay | Không thay |

HTTP/2 và HTTP/3 không có reason phrase trong wire response như HTTP/1.1. Một 401 vẫn là 401; một user có token hợp lệ vẫn không tự được quyền đọc order tenant khác.

### 14.3. Transport failure có thể không có status

Một DNS failure, TLS handshake failure, connection reset hay timeout **có thể xảy ra trước khi HTTP response hình thành**. Client không thể tự kết luận `401`, `403` hay business failure chỉ từ exception.

Đặc biệt với POST có side effect, nếu client đã gửi request rồi mất response, origin **có thể đã commit**. Cần idempotency key, status lookup hoặc reconciliation theo API contract trước khi retry.

### 14.4. 425 Too Early và request replay

HTTP 425 giúp server tránh xử lý request có nguy cơ replay do early data. Việc dùng TLS 0-RTT/early data không tự làm POST payment an toàn để phát lại. **Transport replay risk và business idempotency phải được thiết kế cùng nhau**.

### 14.5. Streaming body và cleanup

Một HTTP client nhận 401/403 hoặc 409 với body lớn có thể cần đọc hết hoặc đóng/hủy response stream để giải phóng connection pool/flow control. Nhưng không được dump body chứa token hoặc PII ra logs chỉ để “consume”.

Với `HEAD`, `204` và `304` không có response content theo semantics; client không được đợi JSON body để kết luận request hoàn tất.

## 15. cURL: quan sát từng lớp thất bại bằng HTTP request thực hành

Những URL và credential sau là **placeholder**. Chỉ thực hiện trên sandbox/endpoint được cấp phép và không dùng payment/cancel thật để thử retry.

### 15.1. Không có credential: quan sát 401

```bash
curl --http1.1 --max-time 10 -i \
  https://api.example.test/v1/orders/812
```

Protected API có thể trả 401 với `WWW-Authenticate: Bearer`. Đây là **authentication**; chưa cần giả định order có tồn tại hay đang ở trạng thái nào.

### 15.2. Có Bearer token: GET resource

```bash
curl --http1.1 --max-time 10 \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json, application/problem+json' \
  -o /dev/null \
  -w 'HTTP=%{http_code}\n' \
  https://api.example.test/v1/orders/812
```

Đọc kết quả:

- `200`: request GET thành công theo semantics; body có thể mang status nghiệp vụ.
- `401`: credential không được chấp nhận; xem challenge theo contract.
- `403`: principal không được quyền; không tự refresh token vô hạn.
- `404`: không tồn tại hoặc bị che giấu.
- `429`: quota/rate limit, cân nhắc Retry-After.
- `HTTP=000` trong cURL write-out khi không có HTTP response không phải status HTTP từ server.

**Cảnh báo:** biến shell `$ACCESS_TOKEN` vẫn có thể bị mở rộng thành process arguments; không log command line, dùng secret manager/credential provider thích hợp cho production.

### 15.3. Gửi POST cancel minh họa có idempotency key

```bash
# Chỉ gửi trong sandbox có operation/idempotency contract rõ.
curl --http1.1 --max-time 10 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/problem+json' \
  -H 'Idempotency-Key: "cancel-812-demo-uuid"' \
  --data '{"reason":"Customer request"}' \
  https://api.example.test/v1/orders/812/cancel
```

Nếu nhận:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{"type":"about:blank","title":"Conflict","status":409}
```

thì lỗi có thể do order đã SHIPPED, **không phải thiếu Authorization header**. Idempotency key demo phải được thay bằng key khó đoán/duy nhất cho **mỗi logical operation** trong môi trường thật, đồng thời retry cùng operation giữ nguyên key.

### 15.4. Thử malformed JSON trong môi trường kiểm thử

```bash
curl --http1.1 --max-time 10 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{"reason":' \
  https://api.example.test/v1/orders/812/cancel
```

Nếu service cho phép người gọi đi qua AuthN/AuthZ, JSON sai syntax có thể nhận 400. Trong môi trường production, không dùng request giả gây side effect hoặc spam validation errors; chỉ test endpoint sandbox/mocked.

### 15.5. Thử media type không được hỗ trợ

```bash
curl --http1.1 --max-time 10 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Content-Type: application/xml' \
  --data '<cancel><reason>Customer request</reason></cancel>' \
  https://api.example.test/v1/orders/812/cancel
```

Một API chỉ hỗ trợ JSON có thể trả 415. Đây là **representation contract**, không phải token expiry. Không cố sửa bằng cách làm mới OAuth token.

### 15.6. HEAD không có response content

```bash
curl --http1.1 --max-time 10 -I \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812
```

`-I` gửi HEAD. Nếu response không có JSON body, đó là điều bình thường với HEAD, không phải một business validation error.

### 15.7. So sánh method được phép và quyền user

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH
Content-Length: 0

```

`Allow: PATCH` nghĩa resource hỗ trợ PATCH về mặt HTTP semantics, **không có nghĩa Alice có quyền PATCH order 812**. Sau khi gửi method được hỗ trợ, server còn kiểm tra authentication, action permission và business invariants.

### 15.8. Không chia sẻ cURL verbose output có secret

`curl -v`/trace có thể ghi request headers, URL, cookies hoặc body. Nếu cần phân tích:

1. Dùng sandbox credential giả.
2. Hạn chế full payload capture.
3. Redact `Authorization`, `Cookie`, `Proxy-Authorization`, API key, token endpoint body và signed URLs trước khi chia sẻ.
4. Không tắt TLS certificate verification bằng `-k`/`--insecure`.
5. Không bật `--retry-all-errors` trên POST có side effect.

**Các ví dụ dùng cú pháp shell Unix**. Với PowerShell, cú pháp environment variable và quoting khác; đừng đưa token vào URL để né lỗi shell.

## 16. JavaScript browser client: auth status khác business status

Một frontend có thể nhận `401`, `403`, `409` và `422` cho cùng một form. Người dùng cần thông báo và hành động **khác nhau**.

### 16.1. Xử lý response theo status, không parse lỗi bằng chuỗi

```javascript
async function cancelOrder(orderId, reason, accessToken, operationKey) {
  const route = "/v1/orders/" + encodeURIComponent(orderId)
    + "/cancel";

  const response = await fetch(route, {
    method: "POST",
    headers: {
      "Authorization": "Bearer " + accessToken,
      "Content-Type": "application/json",
      "Accept": "application/json, application/problem+json",
      "Idempotency-Key": operationKey
    },
    body: JSON.stringify({ reason }),
    redirect: "error"
  });

  if (response.status === 204) {
    return { kind: "cancelled" };
  }
  if (response.status === 401) {
    return { kind: "authentication_required" };
  }
  if (response.status === 403) {
    return { kind: "permission_denied" };
  }
  if (response.status === 404) {
    return { kind: "not_found_or_concealed" };
  }
  if (response.status === 409) {
    return { kind: "state_conflict" };
  }
  if (response.status === 412) {
    return { kind: "stale_resource_version" };
  }
  if (response.status === 422) {
    return { kind: "invalid_business_input" };
  }
  if (response.status === 429 || response.status === 503) {
    return { kind: "temporarily_unavailable", status: response.status };
  }
  return { kind: "other_http_result", status: response.status };
}
```

**Giới hạn:**

- Ví dụ không tự refresh token và **không tự retry POST**. Muốn retry phải có idempotency contract, deadline và bảo vệ transaction.
- Một `409` không phải credential failure; UI có thể tải lại state order rồi giải thích vì sao không hủy được.
- `412` có thể cần re-fetch resource/ETag; không tự ghi đè thay đổi của user khác.
- `422` có thể yêu cầu sửa form field.
- CORS/network failure có thể khiến `fetch()` reject **không có Response**, không được tự gán thành 401.
- Header `Idempotency-Key` phải đúng syntax/behavior của API; không mặc định mọi server hỗ trợ.
- Không log token hoặc toàn bộ error response body nếu có nguy cơ dữ liệu riêng.

### 16.2. Cùng một thông báo “yêu cầu thất bại” không đủ

| HTTP result | Hành động UI/SDK phù hợp |
|---|---|
| 401 | Hướng user tới login/reauth hoặc refresh có giới hạn theo flow |
| 403 | Hiển thị không có quyền, không tự retry để lách |
| 404 masked | Không tiết lộ object ẩn, điều hướng phù hợp |
| 409 | Refresh order state, giải thích transition không còn khả dụng |
| 412 | Hỗ trợ resolve stale state/merge, không force overwrite |
| 422 | Đánh dấu input fields sai theo API contract |
| 429 | Chờ có giới hạn, không đổi account/token để lách quota |
| 503 | Có thể retry theo Retry-After/budget nếu operation an toàn |
| Network timeout sau POST | Trạng thái thao tác có thể **chưa xác định**, cần status check/idempotency |

### 16.3. Không để thông báo lỗi lộ thông tin của người khác

Đối với resource Bob, frontend không cần biết:

```json
{"detail":"Order exists; owner is bob@example.test; state is SHIPPED"}
```

Server nên trả generic forbidden/not found theo privacy policy. UI có thể hiển thị “Không tìm thấy hoặc không thể truy cập”, nhưng không nên suy diễn ownership/tenant từ message riêng.

### 16.4. Nếu dùng cookie thay Bearer

Với session cookie, `fetch("/v1/orders/812/cancel", {credentials: "same-origin", ...})` có thể gửi cookie tự động. Server cần CSRF controls cho state-changing requests theo threat model, đồng thời AuthN/AuthZ/business validations y như khi dùng Bearer header.

Cookie `HttpOnly` hạn chế script đọc session ID, **không** ngăn một request ngoài ý muốn được browser gửi trong mọi trường hợp. Không coi “cookie đã gửi” là business consent.

## 17. Ma trận kiểm thử ranh giới giữa authentication và nghiệp vụ

Một bài test integration tốt không chỉ kiểm tra “Bearer token hợp lệ thì 200”. Cần xác nhận **không rò dữ liệu, không bypass authorization và không bỏ qua invariant khi state thay đổi**.

| Tình huống | Lớp phải nhận diện | Kết quả mong đợi |
|---|---|---|
| Thiếu Bearer token | Authentication | 401 + challenge theo contract |
| Token hết hạn | Authentication | 401; không trả business details |
| JWT sai issuer/audience | Authentication | Từ chối; không tin claims |
| OIDC ID token gửi tới Orders API | Authentication/token purpose | Từ chối token sai purpose/audience |
| Token hợp lệ `orders:read` dùng cancel | Authorization | 403 hoặc policy response phù hợp |
| Alice xem order Bob cùng tenant | Object authorization | 403/masked 404; không rò data |
| Alice xem order tenant khác | Tenant isolation | 403/masked 404 |
| Client khai `X-Verified-User: admin` | Trust boundary | Gateway strip/overwrite; không nâng quyền |
| Alice cancel order NEW của mình | AuthN+AuthZ+business | Thành công; state thay đổi đúng một lần |
| Alice cancel order SHIPPED của mình | Business state | 409 theo contract |
| Alice cancel order Bob đang SHIPPED | AuthZ/privacy | Không trả 409 để lộ state của Bob |
| Amount âm với token và scope hợp lệ | Business input | 422 hoặc validation status đã định |
| Malformed JSON | Representation parsing | 400 theo contract; không thực hiện action |
| XML gửi tới endpoint chỉ nhận JSON | Content negotiation/media | 415, không đổi credential |
| Method PUT không hỗ trợ | HTTP routing | 405 + Allow theo HTTP semantics, với privacy policy |
| `If-Match` stale | Precondition/concurrency | 412, không tự force overwrite |
| Thiếu precondition bắt buộc | HTTP precondition policy | Có thể 428 |
| Hai requests cancel đồng thời | Concurrency/business | Atomic update, không double side effect |
| POST payment timeout sau commit | Transport/business | Outcome không chắc; dùng idempotency/status lookup |
| Retry với idempotency key mới | Business operation identity | Phát hiện rủi ro tạo operation thứ hai |
| Key cũ nhưng body khác | Idempotency contract | Không silently trộn hai intents |
| Token hợp lệ nhưng quota hết | Rate-limit | 429; không cấp thêm quyền/đổi token để lách |
| Gateway 401, origin không thấy request | Ingress/AuthN | Chẩn đoán đúng tầng, không đổ lỗi controller |
| Forward proxy trả 407 | Proxy authentication | Không gửi origin Bearer token tới proxy |
| TLS certificate failure | Transport | Không có HTTP status đáng tin; không tắt validation |
| Preflight OPTIONS 204 | CORS | POST thật vẫn AuthN/AuthZ/business |
| Cookie session hợp lệ nhưng thiếu CSRF | CSRF | Chặn theo CSRF policy, không coi cookie đủ bảo vệ |
| Redirect cross-origin | Credential forwarding | Không leak token/body sang host lạ |
| Cache có order của Alice, Bob GET cùng URI | Cache isolation | Bob không nhận body riêng của Alice |
| ETag khớp nhưng user đã bị revoke | AuthN/AuthZ + cache | Không bypass permission bằng 304 |
| HEAD response không có content | HTTP message semantics | Không parse JSON body |
| 204 response không có content | HTTP message semantics | Success action có thể không cần body |
| 202 job queued | Async business workflow | Không tuyên bố tác vụ đã hoàn tất |
| Service trả 409 problem+json | Business conflict | Client giữ status và machine-readable code |
| Framework trả HTML 403 | Representation handling | Đọc Content-Type thực, không ép JSON |
| HTTP/2 `:status: 401` | Protocol version | AuthN semantics không đổi |
| HTTP/3 connection reset | Transport | Không tự biến thành 401/403/409 |
| Auth middleware log raw token | Logging/security | Redact credential, giữ request ID và reason code an toàn |

### 17.1. Kiểm thử phân biệt 401 → 403 → 409

Một suite có thể mô phỏng cùng endpoint:

```text
POST /v1/orders/812/cancel

Case 1:
  Authorization absent
  -> 401 + WWW-Authenticate
  -> no business state disclosed

Case 2:
  valid Alice token, scope orders:read only
  -> 403
  -> state unchanged

Case 3:
  valid Alice token, scope orders:cancel
  order.state = SHIPPED
  -> 409 ORDER_STATE_CONFLICT
  -> state unchanged

Case 4:
  valid Alice token, scope orders:cancel
  order.state = NEW
  -> 204
  -> state becomes CANCELLED exactly once
```

Chỉ sau khi kiểm tra **cả quyền và trạng thái**, endpoint mới được thay order. Test từng case phải xác nhận **side effects không xảy ra** khi request bị từ chối.

### 17.2. Kiểm thử không lộ business state của resource người khác

```text
Bob order 913: state = NEW
Alice GET /orders/913 -> masked 404

Bob order 913: state = SHIPPED
Alice GET /orders/913 -> masked 404

Expected:
  same externally safe response contract
  no owner email, internal status, price or tenant in error
```

Lưu ý rằng timing/cache differences cũng có thể trở thành kênh rò rỉ; mức cần kiểm soát phụ thuộc threat model và tính nhạy cảm của tài nguyên.

### 17.3. Kiểm thử race giữa quyền và trạng thái

```text
Thread A reads order NEW; checks Alice can cancel.
Thread B ships the same order and commits SHIPPED.
Thread A attempts to cancel based on old state.

Expected:
  transactional condition/version check prevents invalid transition
  no SHIPPED -> CANCELLED transition unless policy explicitly allows
```

Không chỉ test phương thức đơn luồng. Database transactions, conditional update và idempotency phải giữ invariant khi nhiều requests hợp lệ chạy đồng thời.

### 17.4. Kiểm thử response content và headers

| Test | Điều cần xác nhận |
|---|---|
| 401 | Có `WWW-Authenticate` challenge áp dụng, không lộ raw token |
| 403 | Không lộ owner/tenant fields, đúng policy |
| 409 | Có business code ổn định, không nhầm `invalid_token` |
| 422 | Thông báo input lỗi đủ dùng nhưng không lộ private data |
| 405 | `Allow` phù hợp; không coi supported method là quyền user |
| 202 | Có cách tra trạng thái job theo contract; status job cần auth |
| 204/HEAD/304 | Không ép parse response body không tồn tại |
| 429 | Có thể `Retry-After` hợp lệ, không leak API key |
| 503/504 | Không tự tuyên bố side effect chưa xảy ra |

### 17.5. Kiểm thử metadata giữa các tầng

Gateway có thể cung cấp:

```text
requestId=req-9f31
authenticatedPrincipalId=internal-safe-id
tenantId=tenant-7
authResult=accepted
```

Orders Service phải xác định những fields đó **do trusted component cung cấp**, không do Internet client tự khai. Audit nên ghi **policy decision, route template, status, request ID** chứ không ghi raw Authorization/Cookie.

## 18. Bài tập tình huống: lớp nào thực sự chịu trách nhiệm?

### A — Có header Bearer nhưng chưa verify

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ARBITRARY_BYTES>

```

**Hỏi:** Chỉ vì header đúng cấu trúc, client đã được xác thực và có quyền đọc order chưa?

### B — Token hợp lệ nhưng order người khác

```text
JWT Alice có signature/issuer/audience/exp hợp lệ.
Scope = orders:read.
GET /v1/orders/913 thuộc Bob -> 200, trả JSON của Bob.
```

**Hỏi:** Hệ thống đang thiếu kiểm tra lớp nào?

### C — Đủ quyền cancel nhưng order đã giao

```text
Alice có orders:cancel và sở hữu order 812.
Order 812 ở trạng thái SHIPPED.
Client gửi POST /orders/812/cancel.
```

**Hỏi:** Có nên trả 401 vì không thể hủy không? Response nào có thể phù hợp?

### D — Thiếu scope cancel

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
Content-Length: 0

```

**Hỏi:** Refresh cùng token/scope có tự làm order cancellable không?

### E — JSON sai cú pháp

```http
POST /v1/orders/812/cancel HTTP/1.1
Content-Type: application/json

{"reason":
```

**Hỏi:** Đây là lỗi authentication, permission, syntax hay business state?

### F — Amount âm nhưng credential hợp lệ

```http
POST /v1/payments HTTP/1.1
Authorization: Bearer <VALID_TOKEN>
Content-Type: application/json

{"orderId":812,"amount":-1000,"currency":"VND"}
```

**Hỏi:** Lỗi thuộc kiểm tra nào? Vì sao không nên trả `401`?

### G — JSON hợp lệ nhưng Content-Type sai

```http
POST /v1/orders HTTP/1.1
Content-Type: application/xml

{"items":[1,2]}
```

**Hỏi:** Một API chỉ hỗ trợ JSON nên nhìn vào lớp gì, có thể trả mã nào?

### H — User tự khai tenant

```json
{"tenantId":"tenant-8","ownerId":"bob","status":"NEW"}
```

**Hỏi:** Server có thể tin các trường này để cho Alice hủy order Bob không?

### I — Gateway xác minh JWT rồi bỏ check owner

```text
API Gateway verifies token Alice -> PASS.
Orders Service reads order 913 by ID, skips tenant/owner check.
```

**Hỏi:** Việc JWT được xác minh ở gateway có đủ không?

### J — Reverse proxy tin X-Verified-User

```http
X-Verified-User: admin
X-Tenant-ID: tenant-8
```

**Hỏi:** Điều gì nguy hiểm nếu client công khai có thể tự gửi các headers này?

### K — HTTP 405 với Allow: PATCH

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH
Content-Length: 0

```

**Hỏi:** `Allow: PATCH` có nghĩa mọi user đều được quyền PATCH resource không?

### L — ETag đúng nhưng Alice không sở hữu object

```http
PATCH /v1/orders/913 HTTP/1.1
Authorization: Bearer <ALICE_TOKEN>
If-Match: "order-v7"

```

**Hỏi:** ETag đúng có thay authorization không?

### M — If-Match sai sau update của user khác

```http
HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

**Hỏi:** Có phải vì token hết hạn? Cần giải quyết điều gì?

### N — Token đúng, job chưa hoàn tất

```http
HTTP/1.1 202 Accepted
Location: /v1/jobs/job-102
Content-Type: application/json

{"jobId":"job-102","state":"QUEUED"}
```

**Hỏi:** Có được kết luận payment đã được xử lý thành công cuối cùng không?

### O — GET trả 200 với PENDING

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"paymentStatus":"PENDING"}
```

**Hỏi:** 200 có nghĩa payment đã SETTLED không?

### P — Client gửi lại POST sau timeout

```text
POST /payments đã tới origin.
Origin có thể đã commit.
Client không nhận response vì 504 gateway timeout.
```

**Hỏi:** Lấy access token mới có đảm bảo retry POST không tạo trùng không?

### Q — Idempotency key đổi mỗi attempt

```text
Attempt 1: Idempotency-Key K1
Attempt 2: Idempotency-Key K2
Same payment payload
```

**Hỏi:** Retry có còn là cùng logical operation với server không?

### R — CORS preflight thành công

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Authorization

```

**Hỏi:** Điều này có cấp quyền cancel order cho Alice chưa?

### S — Cookie hợp lệ nhưng thiếu CSRF control

```text
Browser tự gửi __Host-session cookie trên state-changing request.
Server chỉ kiểm tra session còn hạn, không có CSRF protection.
```

**Hỏi:** Có rủi ro gì? Điều đó khác ownership check như thế nào?

### T — Proxy trả 407 trước origin

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corp"
Content-Length: 0

```

**Hỏi:** Có nên đổi Orders API Bearer token để khắc phục không?

### U — Proxy thành công, origin trả 401

```text
CONNECT -> 200 Connection Established
TLS to Orders API -> success
GET /orders/812 -> 401 + WWW-Authenticate: Bearer
```

**Hỏi:** Credential nào cần kiểm tra ở giai đoạn cuối?

### V — Shared cache lộ order Alice

```text
Alice GET /orders/812 -> cache lưu body.
Bob GET cùng URI -> nhận JSON của Alice do CDN cache sai.
```

**Hỏi:** Đây là lỗi business state hay authorization/cache isolation?

### W — ETag khớp nhưng token đã revoke

```http
GET /v1/orders/812 HTTP/1.1
Authorization: Bearer <REVOKED_TOKEN>
If-None-Match: "order-v7"

```

**Hỏi:** Có thể trả 304 và dùng body cache mà không xét token không?

### X — API trả 200 cho mọi failure

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"error":"AUTH_REQUIRED"}
```

**Hỏi:** Vì sao cách biểu diễn này dễ gây sai trong HTTP clients/monitoring?

### Y — Body có trường status: 401 nhưng HTTP 409

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{"title":"Conflict","status":401}
```

**Hỏi:** Client nên lấy nguồn status nào làm chính?

### Z — HTML error dù Accept JSON

```http
HTTP/1.1 403 Forbidden
Content-Type: text/html

<html><body>Denied by gateway</body></html>
```

**Hỏi:** Có nên parse body như Problem Details không?

### AA — Header Authorization bị log khi business error

```text
WARN order cancel conflict status=409
Authorization: Bearer <TOKEN>
```

**Hỏi:** Những metadata nào đủ để audit mà không làm lộ credential?

### AB — Step-up authentication

```text
Alice có token hợp lệ và sở hữu tài khoản.
Action đổi thông tin ngân hàng cần MFA gần đây.
MFA requirement chưa thỏa.
```

**Hỏi:** Authentication thành công ban đầu có đồng nghĩa đủ mức đảm bảo cho action không?

### AC — HTTP/2 báo :status 403

```text
:method: PATCH
:path: /v1/orders/812
:status: 403
```

**Hỏi:** HTTP/2 có thay ý nghĩa authorization của 403 không?

### AD — TLS handshake thất bại

```text
Client gặp SSLHandshakeException trước khi nhận headers.
Không có HTTP response từ origin.
```

**Hỏi:** Có thể gán đây là HTTP 401 hay business 409 không?

### AE — Frontend đã disable nút Cancel

```javascript
const disabled = order.status === "SHIPPED";
```

**Hỏi:** Điều này có khiến server không cần kiểm tra lại business state không?

### AF — Concurrent state change

```text
Request A đọc order NEW.
Request B ship order và commit SHIPPED.
Request A cancel dựa trên state cũ.
```

**Hỏi:** Cần cơ chế nào ngoài auth middleware?

### AG — 403 khi resource owner khác

```json
{
  "detail": "This order is owned by bob@example.test"
}
```

**Hỏi:** Vì sao response này có thể không an toàn dù status 403 đúng?

### AH — User gửi role trong JSON body

```json
{
  "userId": "alice",
  "role": "ADMIN",
  "action": "orders.cancel"
}
```

**Hỏi:** Các fields này có đủ chứng minh quyền không?

### AI — GET được quyền nhưng trả field quá mức

```json
{
  "orderId": 812,
  "status": "NEW",
  "internalRiskScore": 93,
  "paymentCardInfo": "..."
}
```

**Hỏi:** Lớp policy nào phải bảo vệ các trường chỉ dành cho hệ thống nội bộ?

### AJ — Business conflict sau token refresh

```text
GET /orders/812 -> 401 do access token expired.
Client refresh hợp lệ, GET -> 200.
POST /orders/812/cancel -> 409 do order đã SHIPPED.
```

**Hỏi:** Có nên tiếp tục refresh token tới khi cancel trả 204 không?

### AK — Server yêu cầu If-Match

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json

{"type":"about:blank","title":"Precondition Required","status":428}
```

**Hỏi:** Client nên xử lý bằng cách đổi credential hay gửi conditional request hợp lệ?

### AL — 429 do quota

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 60
Content-Length: 0

```

**Hỏi:** Có nên chuyển sang token của tài khoản khác để tiếp tục gọi ngay không?

### AM — 405 có header Allow

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
Content-Length: 0

```

**Hỏi:** Một client nhận `405` khi gửi POST có nên tự gửi GET và coi thao tác ghi thành công không?

### AN — API trả Location sau 201

```http
HTTP/1.1 201 Created
Location: /v1/orders/813
Content-Type: application/json

{"orderId":813,"status":"NEW"}
```

**Hỏi:** Client có thể dùng Location để truy cập order mới mà bỏ xác thực/authorization không?

### AO — HTTP 200 nhưng payment pending

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"paymentId":"p-102","paymentStatus":"PENDING"}
```

**Hỏi:** Business process đã hoàn tất chưa, và client nên làm gì?

### Đáp án và giải thích

1. **A:** Chưa. Header chỉ là nơi **truyền credential**; server phải xác minh token signature/issuer/audience/time/purpose và sau đó AuthZ resource.
2. **B:** Thiếu **object-level authorization/BOLA/IDOR**. JWT hợp lệ với scope `orders:read` không cho Alice đọc order của Bob.
3. **C:** Không nên trả 401 khi token hợp lệ và Alice có quyền. Đây là **business state conflict**; API có thể dùng 409 theo contract.
4. **D:** Không. `403 insufficient_scope` là **authorization failure**. Refresh cùng scope không tự cấp quyền; phải qua policy/authorization flow được phép.
5. **E:** Body **JSON malformed** nên thuộc parsing/representation, có thể 400. Không đánh đồng với thiếu credential hoặc order state.
6. **F:** Vi phạm business input rule `amount>0`; có thể 422 theo contract. Trả 401 sẽ khiến client cố làm mới token vô ích.
7. **G:** Media type không khớp contract; có thể **415 Unsupported Media Type**. Cần sửa Content-Type/representation thực.
8. **H:** Không. `tenantId`, `ownerId` và `status` từ body do client kiểm soát; server phải lấy từ storage/trusted identity và xác minh quyền.
9. **I:** Không. Gateway AuthN chỉ tạo principal đáng tin; Orders Service vẫn cần owner/tenant/action policy và business validation.
10. **J:** Client có thể giả identity nếu gateway không strip/overwrite; origin chỉ được tin verified context qua protected trust boundary.
11. **K:** Không. `Allow` liệt kê methods được resource hỗ trợ, không phải methods user nào cũng được quyền gọi.
12. **L:** Không. ETag là điều kiện phiên bản representation, không cấp quyền. Alice phải được authorize đối với order 913 trước khi sửa.
13. **M:** Không nhất thiết. `412` là precondition failure, có thể do ETag stale. Re-read/resolve conflict theo contract, không refresh token vô hạn.
14. **N:** Chưa. `202 Accepted` nghĩa request đã được nhận để xử lý, có thể chưa hoàn tất. Theo dõi job/status theo contract và kiểm soát quyền đọc job.
15. **O:** Không. HTTP GET thành công trong **việc đọc representation**; trường `paymentStatus=PENDING` nói quy trình vẫn chờ.
16. **P:** Không. Access token mới chỉ giải quyết AuthN; POST trước **có thể đã commit**. Cần stable idempotency key, status lookup/reconciliation.
17. **Q:** Với provider hỗ trợ idempotency, key khác có thể được xem là **operation mới**. Retry logical operation cần cùng key và payload theo contract.
18. **R:** Không. 204 của CORS preflight chỉ cho phép browser gửi POST cross-origin, không cấp quyền trên order; POST thật vẫn cần AuthN/AuthZ/business.
19. **S:** Có CSRF risk với cookie được gửi tự động. CSRF kiểm tra request ghi có chủ ý, ownership kiểm tra user có quyền với order; cả hai cần được thực thi.
20. **T:** Không. `407` là proxy authentication; dùng đúng proxy credential qua `Proxy-Authorization`, không gửi Orders API access token cho proxy.
21. **U:** Cần kiểm tra **origin access token/session** theo `WWW-Authenticate`; CONNECT 200 chứng minh proxy tunnel đã mở, không xác thực API.
22. **V:** Đây là lỗi **authorization-aware cache/data isolation**. Cache không được phục vụ body Alice cho Bob chỉ vì cùng URI.
23. **W:** Không. `If-None-Match`/ETag không bypass authentication/authorization; token revoke phải bị từ chối trước khi cho dùng private cache.
24. **X:** Dễ phá HTTP semantics, khiến SDK không nhận challenge, metrics báo success và cache/retry xử lý sai. Protected resource thiếu credential nên dùng 401/challenge đúng.
25. **Y:** **HTTP status 409** là authoritative cho response nhận được; `status` trong Problem Details là advisory và body đang không nhất quán, cần xử lý theo contract.
26. **Z:** Không. Content-Type thực là `text/html`, có thể do gateway tạo. Đọc status/Content-Type trước khi parse, không ép thành Problem Details.
27. **AA:** Ghi route template, status 409, business reason code an toàn, request ID/duration, không ghi Bearer token, cookie, raw query hay body nhạy cảm.
28. **AB:** Không. Step-up/MFA là điều kiện assurance của action; phải xác minh mức độ/thời điểm authentication theo issuer policy, rồi vẫn xét ownership và business.
29. **AC:** Không. HTTP/2 biểu diễn status qua `:status: 403`, giữ nguyên semantics; không có reason phrase HTTP/1.1 trên wire.
30. **AD:** Không. TLS handshake failure là lỗi transport trước HTTP response; không gán status chưa từng nhận hoặc tắt certificate validation.
31. **AE:** Không. UI chỉ cải thiện trải nghiệm. Server phải enforce state và quyền từ dữ liệu tin cậy, vì client/đối tượng có thể thay đổi.
32. **AF:** Cần transaction/optimistic locking/conditional update hoặc cơ chế concurrency phù hợp để giữ business invariant tại lúc ghi, không chỉ check ở đầu request.
33. **AG:** Có thể lộ chủ sở hữu, email và sự tồn tại của order ngoài quyền Alice. Trả generic 403 hoặc masked 404 theo threat model.
34. **AH:** Không. Role/action/userId từ body là dữ liệu client tự khai; cần principal đã verify và authorization policy tại server.
35. **AI:** **Field-level authorization/data minimization** cần bảo vệ các fields nhạy cảm, không tự serialize toàn bộ entity chỉ vì user được GET order.
36. **AJ:** Không. `409` cho biết business state conflict; token mới không làm order SHIPPED trở lại NEW. Dừng refresh và xử lý đúng rule.
37. **AK:** Client nên lấy version/ETag và gửi conditional request hợp lệ theo policy; 428 không phải credential expiry.
38. **AL:** Không đổi tài khoản/token để lách quota. Áp dụng rate policy, Retry-After, backoff/deadline và kiểm soát số attempts.
39. **AM:** Không. 405 nói POST không được resource hỗ trợ; chuyển sang GET không thực hiện một action ghi. Sửa API usage/contract.
40. **AN:** Không. `201 Created` và `Location` chỉ giúp định vị resource; GET tiếp theo vẫn phải AuthN/AuthZ nếu resource bảo vệ.
41. **AO:** Chưa chắc. `200` xác nhận đọc representation thành công, còn payment PENDING. Client theo dõi trạng thái theo workflow/event/status endpoint được phép.

## 19. Checklist thiết kế ranh giới xác thực và nghiệp vụ

### 19.1. Định nghĩa đúng bốn lớp

1. **Phân biệt credential transport, authentication, authorization và business validation** trong tài liệu kiến trúc.
2. **Không coi sự hiện diện của header/cookie là identity đã xác minh.**
3. **Chỉ tạo trusted principal sau khi token/session/certificate được verify** theo đúng issuer/audience/time/purpose.
4. **Không dùng raw JWT decoded payload làm nguồn cấp quyền.**
5. **Không dùng OIDC ID token hoặc refresh token làm access token của resource API.**
6. **Không coi API key/service identity tự chứng minh end-user identity.**
7. **Bảo vệ credential trên transport** bằng TLS, host/port/audience policy và log redaction.
8. **Không đưa credential nghiệp vụ vào URL query/path**; bảo vệ các ngoại lệ protocol có contract.

### 19.2. Authorization theo principal/action/resource/context

9. **Kiểm tra resource owner và tenant** bên cạnh token scope/role.
10. **Có object-level authorization** chống BOLA/IDOR.
11. **Có field-level authorization** cho các trường dữ liệu nhạy cảm.
12. **Không tin owner/tenant/role từ body hoặc request headers tự khai.**
13. **Gateway phải strip/overwrite trusted identity headers do client gửi** và bảo vệ hop đến origin.
14. **Xác định rõ nơi AuthN/AuthZ được thực thi** khi có gateway, service mesh, reverse proxy.
15. **Không dùng HTTP `Allow`/CORS/ETag làm bằng chứng permission.**
16. **Không tiết lộ business state của object ngoài quyền**, cân nhắc 403/masked 404 theo policy.
17. **Kiểm tra quyền trên downstream delegation**, không forward token tới mọi service.
18. **Đối với step-up/MFA**, xác minh assurance theo policy, rồi vẫn kiểm tra resource permission.

### 19.3. Business rules, data và concurrency

19. **Phân biệt malformed syntax, unsupported media type và semantic validation**.
20. **Không trả 401 cho amount âm, stale ETag hoặc state transition không hợp lệ** chỉ vì request thất bại.
21. **Đặt business invariants ở server**, không chỉ UI validation.
22. **Lấy trạng thái thực từ dữ liệu được bảo vệ**, không tin `status` trong body.
23. **Kiểm tra state transition hợp lệ** trước side effect.
24. **Giữ invariant dưới concurrency**, bằng transaction/locking/version phù hợp.
25. **Tách idempotency khỏi credential refresh**, nhất là với POST/PATCH.
26. **Stable idempotency key** cho cùng logical operation, atomic dedup và operation fingerprint.
27. **Xác minh AuthN/AuthZ ngay cả khi trả kết quả đã dedupe** theo contract.
28. **Với timeout sau POST, không giả định chưa commit**, dùng status lookup/reconciliation nếu outcome chưa rõ.

### 19.4. Chọn HTTP response theo semantics

29. **401 + WWW-Authenticate** khi protected resource cần credential hợp lệ.
30. **403 hoặc masked 404** cho authorization denial theo threat model.
31. **409** cho state conflict khi phù hợp API contract.
32. **412/428** cho conditional update/precondition semantics.
33. **422** cho semantic content errors khi API chọn, **400** cho malformed request theo contract.
34. **415/406/405** cho media type/negotiation/method semantics; `405` có `Allow`.
35. **429/503/Retry-After** là vấn đề rate/capacity, không tự là credential expiry.
36. **202 Accepted không bảo đảm tác vụ đã hoàn tất**; có cách theo dõi trạng thái bảo mật.
37. **200/201/204** diễn đạt kết quả HTTP phù hợp; business status trong JSON có thể còn PENDING.
38. **Dùng Problem Details an toàn**: type/title/status, extension code/requestId theo contract, không raw credential hoặc dữ liệu riêng.
39. **Đọc HTTP status thực trước body**, không để JSON `status` advisory thay thế.
40. **Không ép parse JSON trên HEAD/204/304 hoặc HTML error gateway.**

### 19.5. Hành trình HTTP, browser và vận hành

41. **Không dùng CORS thay AuthN/AuthZ**, preflight không cấp business permission.
42. **Dùng CSRF controls phù hợp khi state-changing request dùng cookie**, ngoài session verification.
43. **Cache phải cô lập principal/tenant**, ETag/304 không vượt quyền.
44. **Redirect không được tự forward Authorization/Cookie/body secret sang origin khác**, đặc biệt POST 307/308.
45. **Phân biệt 401 origin và 407 proxy**, không gửi credential sai bên.
46. **Phân biệt HTTP response với DNS/TLS/connect/timeout**, transport failure có thể không có status.
47. **Giới hạn retry và hiểu idempotency theo HTTP method/operation**, không nhân đôi giao dịch.
48. **Dọn response streams** để bảo vệ connection pool khi gặp 401/403/409/5xx.
49. **Ghi audit theo lớp lỗi**: authn deny, authz deny, business reject, transport failure.
50. **Không log token/cookie/password/secret trong lỗi hoặc traces**, dùng route template và request ID.
51. **Kiểm thử cùng endpoint với credential sai, thiếu quyền, resource của người khác, state conflict và success**.
52. **Kiểm thử race conditions, cache isolation, idempotency và cross-origin/proxy failures**, không chỉ happy path.

### 19.6. Bảng quyết định ghi nhớ

```text
HTTP request mang Authorization/Cookie:
    credential đã được vận chuyển
    != đã xác thực

Token/session đã verify:
    principal đáng tin
    != được phép với mọi object/action

Principal có scope và owner permission:
    được phép thử hành động
    != business state đang cho phép

Business rule thỏa và transaction commit:
    action thành công theo contract
    != mọi workflow bất đồng bộ đã hoàn tất

HTTP 401:
    credential challenge của origin

HTTP 403 / masked 404:
    authorization policy hoặc che giấu resource

HTTP 409 / 412 / 422:
    business state / precondition / content semantics theo contract

HTTP 429 / 503 / transport timeout:
    tải/hạ tầng/kết nối, cần retry policy phù hợp
```

**Kết luận:** **Cơ chế HTTP truyền thông tin xác thực** chỉ xác định **credential đến được đúng bên nhận qua header, cookie hoặc kênh bảo vệ**. **Authentication** xác minh credential và tạo principal đáng tin; **authorization** quyết định principal có quyền trên action/resource/tenant; **kiểm tra nghiệp vụ** xác định input, state transition, concurrency và các ràng buộc dữ liệu có cho phép thực hiện thao tác hay không. Một access token hợp lệ không làm order đã giao trở thành cancellable, cũng không cho phép Alice đọc tài nguyên của Bob. Khi từng lớp có trách nhiệm, status và kiểm thử riêng, client có thể xử lý đúng `401`, `403`, `409`, `412`, `422`, `429`, lỗi proxy/transport và business workflow, trong khi gateway/cache/redirect/HTTP/1.1–3 vẫn bảo toàn **trust boundaries và ý nghĩa request–response**.
