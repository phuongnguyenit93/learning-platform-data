# 403 và trường hợp đã xác định danh tính nhưng không đủ quyền

Một client đã gửi access token hợp lệ, server đã xác định được người gọi là Alice. Alice thử sửa đơn hàng:

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <VALID_READ_ONLY_TOKEN>
Content-Type: application/json
Accept: application/problem+json

{"note":"Giao buổi chiều"}
```

Nhưng quyền mà Alice đang có chỉ cho phép **xem**, không cho phép **sửa** đơn. Server có thể trả:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Forbidden",
  "status": 403,
  "code": "ORDER_UPDATE_DENIED"
}
```

Đây là một tình huống **authentication thành công nhưng authorization thất bại**: danh tính Alice đã được xác định bằng credential đáng tin, nhưng chính sách truy cập không cho phép Alice thực hiện hành động `PATCH` đối với đơn hàng 812.

Chủ đề này thuộc chương **Xác thực và phân quyền** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Bài kết nối ý nghĩa của `403 Forbidden` với hành trình HTTP request–response: URL/method xác định hành động và tài nguyên; header mang credentials; status/headers/body mô tả kết quả; cache, redirect, content negotiation, kết nối, HTTP version và gateway có thể ảnh hưởng tới cách client nhận và phân tích phản hồi.

> **Điểm cốt lõi:** **“Biết người gọi là ai” không phải “người gọi được làm mọi việc”.** HTTP `403 Forbidden` có thể diễn đạt việc server hiểu yêu cầu nhưng **từ chối thực hiện** theo chính sách. Với endpoint có authentication, trường hợp điển hình là người gọi đã xác thực nhưng không có quyền trên **action + resource + context**.

Tên miền `example.test`, tài khoản, token, role, ID và dữ liệu trong bài đều là ví dụ giả định. Không sử dụng những placeholder này làm credential thật.

## 1. Authentication khác authorization ở đâu?

**Authentication (AuthN)** trả lời: “Chủ thể nào đang gọi?”. **Authorization (AuthZ)** trả lời: “Chủ thể ấy có được thực hiện hành động yêu cầu trên tài nguyên cụ thể, trong bối cảnh hiện tại không?”.

Ví dụ:

```text
HTTP request:
  GET /v1/orders/913
  Authorization: Bearer <TOKEN_CUA_ALICE>

Authentication:
  verify token = hợp lệ
  principal    = alice
  tenant       = shop-a
  => PASS

Authorization:
  action       = orders:read
  resource     = order 913, owner=bob, tenant=shop-b
  policy       = chỉ xem đơn trong tenant được phép
  => DENY

Response:
  403 Forbidden, hoặc 404 khi API chọn che giấu sự tồn tại
```

Nếu server chỉ kiểm tra token tồn tại/hợp lệ rồi trả đơn hàng theo ID bất kỳ, nó có thể làm lộ dữ liệu của Bob dù **xác thực token hoạt động hoàn hảo**.

### 1.1. Principal là ai?

Một **principal** là chủ thể mà hệ thống đã thiết lập từ cơ chế xác thực đáng tin, ví dụ:

- Người dùng đăng nhập qua phiên cookie.
- Người dùng hoặc ứng dụng gửi Bearer access token được resource server chấp nhận.
- Service account dùng workload identity hoặc mTLS.
- Client sử dụng Basic credentials với HTTPS và thông tin tài khoản được xác minh.

Không coi các trường sau là nguồn principal đáng tin khi do client tự khai:

```http
X-User-ID: admin
X-Role: SUPER_ADMIN
X-Tenant-ID: shop-b
```

Chúng chỉ là văn bản trong request. Nếu một gateway tạo trusted identity headers sau khi xác minh credential, nó phải **xóa/ghi đè** các giá trị tương ứng do client gửi và origin chỉ chấp nhận chúng qua ranh giới tin cậy đã bảo vệ.

### 1.2. Quyền không chỉ là một role

Một quyết định phân quyền có dạng khái niệm:

```text
allow = policy(subject, action, resource, context)

subject:  alice, tenant=shop-a, roles=[CUSTOMER]
action:   orders:update
resource: order=812, owner=alice, tenant=shop-a, state=SHIPPED
context:  thời điểm, điều kiện MFA, trạng thái phiên

policy:   CUSTOMER chỉ sửa đơn của mình khi state=DRAFT
decision: DENY
```

Dù Alice sở hữu đơn, trạng thái `SHIPPED` có thể khiến việc chỉnh sửa bị cấm. Điều đó cho thấy **ownership** cũng chưa phải quyền tuyệt đối: trạng thái tài nguyên và chính sách nghiệp vụ có thể giới hạn thao tác.

## 2. HTTP 403 Forbidden thực sự nói gì?

Theo HTTP semantics (RFC 9110), `403 Forbidden` có nghĩa server **hiểu request nhưng từ chối thực hiện**. Nếu credentials đã được cung cấp, server có thể xem chúng là không đủ để cấp quyền truy cập. Khi đó client **không nên tự động gửi lại cùng request với cùng credentials** mà không có thay đổi phù hợp.

Điểm dễ bị hiểu sai: **403 không bắt buộc lúc nào cũng có người dùng đã đăng nhập**. Server có thể từ chối request vì một chính sách khác không phụ thuộc credentials, chẳng hạn nguồn mạng bị chặn, chính sách địa lý hoặc kiểm soát an ninh.

Trong phạm vi bài này, trọng tâm là trường hợp phổ biến:

1. Client gửi credential.
2. Server xác thực được danh tính hoặc chủ thể tin cậy.
3. Server xác định action/resource mà client yêu cầu.
4. Policy **không cho phép** chủ thể thực hiện action trên resource.
5. Server trả `403`, hoặc `404` nếu cần che giấu sự tồn tại của resource.

### 2.1. Trường hợp điển hình: GET được, PATCH bị cấm

Cùng chủ thể và cùng order nhưng **method thay đổi hành động**:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <READ_ONLY_TOKEN>

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"id":812,"owner":"alice","state":"DRAFT"}
```

Trong một request riêng:

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <READ_ONLY_TOKEN>
Content-Type: application/json

{"note":"Sửa địa chỉ nhận hàng"}

HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Forbidden","status":403}
```

Token **không bị coi là sai** chỉ vì PATCH bị từ chối. Nó có thể đủ quyền `orders:read` nhưng không có `orders:write`.

### 2.2. 403 không phải lỗi truyền tải

Một response HTTP 403 hoàn chỉnh nghĩa là client đã nhận được **status HTTP** từ một thành phần HTTP. Khác với:

- DNS lookup thất bại.
- TLS certificate verification thất bại.
- Connection timeout trước khi có headers.
- Kết nối reset trước khi biết status.

Những lỗi sau **có thể không có status HTTP nào**. Không tự map mọi exception mạng sang 403 hoặc cho rằng server đã kiểm tra quyền.

### 2.3. 403 cũng không phải “HTTP request malformed”

Nếu JSON body sai cú pháp, server có thể trả `400 Bad Request`. Nếu `Content-Type` không được hỗ trợ, có thể trả `415 Unsupported Media Type`. Nếu method không được tài nguyên hỗ trợ, có thể trả `405 Method Not Allowed` với `Allow` phù hợp.

**403 nói về từ chối thực hiện**, không phải tên thay thế cho mọi lỗi 4xx. Việc quyết định status cụ thể còn phụ thuộc thứ tự xử lý, yêu cầu không tiết lộ thông tin và contract API.

## 3. Phân biệt 401, 403 và 404 chính xác

| Status | Ý nghĩa chính | Ví dụ trong API được bảo vệ | Hành động client hợp lý |
|---|---|---|---|
| **`401 Unauthorized`** | Thiếu hoặc chưa có credential hợp lệ để xác thực cho protected resource | Không gửi token; token hết hạn/sai audience | Kiểm tra `WWW-Authenticate`, xin credential hợp lệ nếu được phép |
| **`403 Forbidden`** | Server từ chối thực hiện request dù hiểu yêu cầu | Token hợp lệ nhưng thiếu quyền PATCH; tài khoản bị chặn theo policy | Không retry mù cùng credential; kiểm tra policy/quyền |
| **`404 Not Found`** | Resource không có hoặc server không muốn tiết lộ resource bị cấm | Order không tồn tại; order thuộc tenant khác và API che giấu | Không suy ra resource chắc chắn tồn tại hay không |

### 3.1. Khi nào dùng 401?

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

Với một protected resource sử dụng HTTP authentication framework, **401 phải có ít nhất một `WWW-Authenticate` challenge phù hợp**. Nó không có nghĩa “người dùng đã được xác định nhưng không có quyền”; nó thể hiện **chưa có thông tin xác thực hợp lệ**.

Nếu token đã gửi nhưng hết hạn/sai:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Length: 0

```

Trong Bearer Token Usage (RFC 6750), `invalid_token` liên quan credential không hợp lệ, **không phải** mã lỗi mặc định của thiếu scope.

### 3.2. Khi nào dùng 403?

Với token hợp lệ nhưng không đủ scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/insufficient-permission",
  "title": "Forbidden",
  "status": 403,
  "code": "ORDER_WRITE_DENIED"
}
```

`insufficient_scope` là mã lỗi được định nghĩa trong **RFC 6750**. `scope="orders:write"` là tên quyền **ví dụ theo contract**, không phải quyền mặc định toàn cầu của HTTP. API có thể không tiết lộ scope yêu cầu nếu đó là thông tin nhạy cảm.

Tuy nhiên, **không phải mọi 403 đều cần hoặc nên có WWW-Authenticate**. Một 403 do policy owner/tenant/state hay WAF có thể không gắn với một challenge Bearer cụ thể.

### 3.3. Khi nào che giấu tài nguyên bằng 404?

Giả sử Alice hỏi:

```http
GET /v1/orders/913 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_CUA_ALICE>

```

Order 913 thuộc Bob trong tenant khác. Nếu server trả:

```json
{
  "detail": "Đơn 913 của Bob đã tồn tại nhưng Alice không có quyền."
}
```

thì thông điệp có thể tiết lộ dữ liệu riêng. RFC 9110 cho phép origin server **trả 404 thay cho 403 để che giấu sự tồn tại của forbidden resource**.

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Not Found","status":404}
```

**404 che giấu** phải là kết quả của **authorization được thực thi**, không phải lý do bỏ kiểm tra quyền. Cần nhất quán về body, thông tin cache, độ trễ, logs, pagination, search và các tín hiệu phụ để giảm nguy cơ suy đoán resource tồn tại.

### 3.4. Đừng nhầm 403 và 407

`407 Proxy Authentication Required` liên quan **forward proxy** đòi credentials:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office-proxy"
Content-Length: 0

```

Proxy dùng `Proxy-Authenticate`/`Proxy-Authorization`; origin dùng `WWW-Authenticate`/`Authorization`. Nếu một proxy trả 407, nó **không nói gì chắc chắn** về quyền sửa order ở origin.

## 4. Điều gì làm quyền không đủ, dù token hoặc session hợp lệ?

Không có một định nghĩa toàn cầu cho permission `orders:read` hoặc role `ADMIN`. Hệ thống phải xác định chính sách theo nguồn dữ liệu và contract của mình.

| Loại ràng buộc | Principal đã xác thực | Vì sao vẫn bị 403? |
|---|---|---|
| **Scope** | Token có `orders:read` | Gửi `PATCH` cần `orders:write` |
| **Role (RBAC)** | Role `CUSTOMER` | Thao tác duyệt hoàn tiền chỉ role `FINANCE_APPROVER` |
| **Ownership** | Alice có token hợp lệ | Order của Bob, không được chia sẻ |
| **Tenant** | Alice thuộc `shop-a` | Order thuộc `shop-b` |
| **Attribute/state (ABAC)** | Alice là chủ đơn | Order đã giao, không còn ở trạng thái cho sửa |
| **Relationship (ReBAC)** | Người gọi là collaborator | Chỉ có quyền xem, không có quyền xóa |
| **Field-level permission** | Người gọi được xem order | Không được xem trường lương/định danh cá nhân hoặc sửa giá nội bộ |
| **Mức xác thực** | Session password còn hợp lệ | Hành động nhạy cảm yêu cầu MFA/step-up mới |
| **Trạng thái account/client** | Principal xác thực được | Tài khoản/tenant bị đình chỉ theo policy |
| **Thời gian/khu vực** | Principal thuộc nhóm được cấp | Thao tác ngoài cửa sổ được phép hoặc bị policy nguồn truy cập chặn |

Một số điều kiện tài nguyên như trạng thái workflow có thể được API biểu diễn thành **409 Conflict** hoặc một status khác theo contract thay vì 403. Cần phân biệt **policy từ chối quyền** với **business state conflict**; các ví dụ trên mô tả khi trạng thái thực sự là điều kiện authorization.

### 4.1. RBAC: role là một đầu vào, không phải câu trả lời đầy đủ

**Role-Based Access Control** giúp quản lý các nhóm quyền. Ví dụ:

```text
CUSTOMER       -> orders:read_own, orders:update_draft_own
TENANT_SUPPORT -> orders:read_tenant
FINANCE        -> refunds:approve_tenant
```

Lỗi thiết kế là chỉ kiểm tra `roles.contains("TENANT_SUPPORT")` rồi cho đọc order của **mọi tenant**. Role phải được kiểm tra cùng phạm vi tổ chức và tài nguyên, trừ khi chính sách định nghĩa ngoại lệ rõ ràng được kiểm soát.

### 4.2. ABAC: xét thuộc tính của principal và resource

Một quy tắc cập nhật minh họa:

```text
canUpdateOrder(principal, order) =
    principal.authenticated
    AND principal.permissions contains "orders:write"
    AND principal.tenantId == order.tenantId
    AND principal.id == order.ownerId
    AND order.state == "DRAFT"
```

Trong ví dụ, token `orders:write` hợp lệ **vẫn không cho phép** Alice cập nhật một đơn đã `SHIPPED`. Đó là một điều kiện policy được định nghĩa bởi ứng dụng.

### 4.3. ReBAC và quyền được chia sẻ

Một tài liệu có thể được chia sẻ cho Bob dưới vai trò **viewer**, nhưng không phải editor:

```text
document 62
  owner: alice
  viewer: bob
  editor: carol

Bob GET /documents/62        -> có thể 200
Bob PATCH /documents/62      -> có thể 403
Carol PATCH /documents/62    -> có thể 200/204
```

Hệ thống phải kiểm tra **quan hệ hiện tại** giữa chủ thể và object, không chỉ role chung `MEMBER`.

### 4.4. Trạng thái tài khoản và MFA

Một người dùng có thể đăng nhập thành công nhưng bị yêu cầu xác thực bổ sung để chuyển tiền hoặc duyệt khoản thanh toán. Tùy giao thức/API, response có thể dùng **403 với mã lỗi ổn định** hoặc một luồng challenge/step-up được thiết kế riêng. Không tự mặc định “MFA thiếu = luôn 403” cho mọi chuẩn.

Quan trọng: **không cho phép client tự khai** `X-MFA-Complete: true` để vượt qua policy. Mức xác thực phải đến từ security context đáng tin.

## 5. Quy trình quyết định: AuthN → AuthZ → response

```mermaid
flowchart TD
    A["Nhận method + URI + headers"] --> B{"Endpoint có yêu cầu authentication?"}
    B -- "Có" --> C{"Credential được chấp nhận?"}
    C -- "Không" --> D["401 + WWW-Authenticate phù hợp"]
    C -- "Có" --> E["Thiết lập principal tin cậy"]
    B -- "Không" --> F["Áp dụng policy cho public/anonymous"]
    E --> G["Xác định action và resource"]
    F --> G
    G --> H{"Permission + tenant + owner + context cho phép?"}
    H -- "Không" --> I["403 hoặc 404 theo disclosure policy"]
    H -- "Có" --> J["Thực hiện hành động"]
    J --> K["HTTP response theo kết quả"]
```

Sơ đồ là luồng logic. Trong ứng dụng thật, policy có thể cần query metadata của object, kiểm tra token ở gateway và quyền ở origin, hoặc áp dụng transaction để tránh quyền thay đổi giữa lúc kiểm tra và thực hiện.

### 5.1. Phân quyền đúng điểm, không chỉ ở frontend

Client có thể ẩn nút `Delete` khi người dùng không có quyền, nhưng đó chỉ là trải nghiệm giao diện. Bất kỳ HTTP client nào cũng có thể gọi:

```http
DELETE /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_CUA_ALICE>

```

Vì vậy server phải bảo vệ **mọi entry point**: GET, PATCH, DELETE, export, bulk, file download, webhook, search, endpoint nội bộ, GraphQL resolvers nếu có. Một endpoint phụ trả cùng dữ liệu nhưng không kiểm tra quyền vẫn tạo lỗ hổng.

### 5.2. Object-level authorization: tránh BOLA/IDOR

Lỗ hổng **Broken Object Level Authorization (BOLA)** hoặc **Insecure Direct Object Reference (IDOR)** xảy ra khi client thay ID và server trả object không thuộc quyền:

```text
Alice GET /orders/812 -> 200 (đơn Alice)
Alice GET /orders/913 -> 200 (đơn Bob)

Nguyên nhân:
  validate token = PASS
  validate scope orders:read = PASS
  validate owner/tenant of order 913 = BỎ QUA
```

Giải pháp: ràng buộc dữ liệu theo tenant/owner nơi phù hợp, kiểm tra policy ở cấp object và kiểm tra fields được phép trả. **Không dùng ID khó đoán làm thay thế authorization**.

### 5.3. Least privilege và deny by default

Một hệ thống dễ an toàn hơn khi:

1. Chỉ cấp quyền tối thiểu theo nhiệm vụ.
2. Từ chối mặc định nếu policy chưa cho phép.
3. Áp dụng quyền trên **từng hành động và object**, không dựa vào một check toàn cục.
4. Rà soát thay đổi role, tenant, trạng thái resource và việc thu hồi quyền.
5. Ghi audit metadata được phép mà không làm lộ secrets.

Nếu thông tin policy không tải được do lỗi hệ thống, **không tự đổi `DENY` thành `ALLOW`**. Response lúc đó có thể là lỗi server như `503` tùy nguyên nhân và contract; không nên báo sai rằng người dùng chắc chắn thiếu quyền.

## 6. Bearer token: 403 và insufficient_scope

Trong **OAuth 2.0 Bearer Token Usage (RFC 6750)**, resource server có thể dùng `WWW-Authenticate` cùng mã lỗi `insufficient_scope` khi token hợp lệ nhưng không có phạm vi quyền yêu cầu:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/insufficient-scope",
  "title": "Forbidden",
  "status": 403,
  "code": "ACCESS_SCOPE_INSUFFICIENT"
}
```

### 6.1. Đọc từng thành phần của challenge

| Thành phần | Ý nghĩa | Điều **không** được suy ra |
|---|---|---|
| `HTTP/1.1 403 Forbidden` | Server từ chối thực hiện request | Không nhất thiết token đã hết hạn |
| `WWW-Authenticate` | Header response mô tả challenge theo scheme | Không phải nơi server phát access token mới |
| `Bearer` | Scheme của access token | Không đồng nghĩa mọi token đều là JWT |
| `realm="orders"` | Protection space | Không phải role `orders` hay permission |
| `error="insufficient_scope"` | Bearer token thiếu scope theo quy tắc | Không phải mã lỗi cho mọi 403 |
| `scope="orders:write"` | Scope server mô tả là cần thiết trong ví dụ | Không buộc server tiết lộ mọi policy nội bộ |
| `application/problem+json` | Định dạng body lỗi có cấu trúc | Không thay thế status/challenge |

Trong RFC 6750, `insufficient_scope` có status HTTP **403** là lựa chọn được khuyến nghị. Các tham số lỗi như `error` có giá trị máy đọc được; không dựa trên việc tìm một câu tiếng Việt/tiếng Anh cố định trong `detail`.

### 6.2. 401 invalid_token khác 403 insufficient_scope

**Request A: token sai**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Length: 0

```

Token không được chấp nhận cho API này (có thể hết hạn, bị thu hồi, sai audience hoặc sai chữ ký). Client có thể thực hiện luồng lấy token hợp lệ nếu được hỗ trợ.

**Request B: token đúng, phạm vi quyền không đủ**

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
Content-Length: 0

```

Token được chấp nhận nhưng không được cấp phạm vi quyền cần thiết. **Đăng nhập lại bằng cùng tài khoản và xin lại đúng scope cũ** không tự bảo đảm được phép; thay đổi quyền phải qua chính sách cấp quyền hợp lệ.

### 6.3. JWT hợp lệ về chữ ký chưa chắc được phép

Giả sử một JWT access token có claims minh họa:

```json
{
  "iss": "https://identity.example.test/",
  "aud": "orders-api",
  "sub": "alice",
  "scope": "orders:read",
  "tenant": "shop-a"
}
```

Đây **không phải JWT thực**; chỉ minh họa payload. Resource server phải kiểm tra chữ ký, issuer, audience, thời hạn và profile token trước khi dùng claims. Sau xác minh, policy vẫn có thể từ chối vì:

- Action là `PATCH` nhưng scope chỉ có `orders:read`.
- Order ở tenant khác.
- Order không thuộc Alice.
- Tài khoản hoặc quyền vừa bị thu hồi.
- Trạng thái order không cho sửa.

Không biến claim `"scope":"orders:write"` thành bảo đảm truy cập mọi order chỉ vì nó đã qua xác minh mật mã.

### 6.4. Opaque token cũng có thể dẫn tới 403

Token **opaque** có thể không chứa claims đọc được. Resource server xác định trạng thái/token metadata thông qua hệ thống xác thực đáng tin hoặc **token introspection**. Khi có được principal/scope hợp lệ, nó áp dụng **cùng chính sách action/object**.

Đừng mặc định `403` chỉ xảy ra với JWT, hay cố Base64-decode opaque token để tìm permission. Phương pháp xác minh phụ thuộc contract của issuer/resource server.

### 6.5. Không dùng ID token hoặc refresh token thay access token

**OpenID Connect ID token** chủ yếu chứng minh sự kiện xác thực tới client theo OIDC, không mặc nhiên là access token dành cho resource API. **Refresh token** được dùng tại authorization server theo flow được hỗ trợ để xin access token mới, không phải credential gửi tới Orders API để “lấy thêm quyền”.

Resource server phải kiểm tra **token purpose/audience** và từ chối token dùng sai mục đích. Phản hồi của request dùng token không hợp lệ thường thuộc authentication failure (401 với challenge phù hợp), chứ không phải mặc nhiên 403.

## 7. 403 theo method, URI, body và trạng thái tài nguyên

HTTP request có ít nhất ba phần ảnh hưởng quyết định quyền:

```text
METHOD request-target HTTP-version
headers (đặc biệt Authorization, Cookie, Content-Type, ...)

optional request body
```

- **Method** gợi ý loại hành động, nhưng ánh xạ cuối cùng phải theo contract endpoint.
- **URI** chỉ ra object, collection, subresource hoặc thao tác.
- **Body** có thể đề nghị sửa một hoặc nhiều thuộc tính nhạy cảm.
- **Context** từ server (principal, tenant, resource state, time, policy) quyết định allow/deny.

### 7.1. Cùng endpoint, method khác có thể cần quyền khác

| Request | Permission ví dụ | Nếu principal chỉ có read |
|---|---|---|
| `GET /v1/orders/812` | `orders:read` + object policy | Có thể `200` |
| `HEAD /v1/orders/812` | Thường cùng chính sách truy cập representation với GET | Có thể `200`, **không có response body** |
| `PATCH /v1/orders/812` | `orders:write` + state policy | Có thể `403` |
| `DELETE /v1/orders/812` | `orders:delete` + state policy | Có thể `403` |
| `POST /v1/orders/812/refund` | `refunds:create` + approval policy | Có thể `403` |

Các tên permission chỉ là quy ước minh họa. Một API có thể yêu cầu một permission khác hoặc phối hợp nhiều chính sách.

### 7.2. 403 khác 405 Method Not Allowed

Nếu một resource **không hỗ trợ method**:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
Content-Length: 0

```

`405` nói về **method không được target resource hỗ trợ** và cần header `Allow`. Còn `403` nói server **từ chối** một request mà nó hiểu, ví dụ method PATCH có hỗ trợ nhưng user không được phép dùng.

Trường hợp API muốn che giấu khả năng endpoint vì lý do bảo mật có thể có policy phản hồi khác, nhưng đừng dùng 403/405 thay nhau tùy tiện: client, caching và giám sát dựa vào ngữ nghĩa status.

### 7.3. 403 khác 409, 412 và 428

Một API cho phép Alice sửa đơn nhưng phát hiện đơn đã đổi phiên bản:

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <VALID_WRITE_TOKEN>
If-Match: "order-812-v3"
Content-Type: application/json

{"note":"Thêm ghi chú"}
```

Nếu ETag hiện tại đã là `"order-812-v4"`, API có thể trả:

```http
HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

**412** liên quan điều kiện request không đạt, **không chứng minh principal thiếu quyền**. `428 Precondition Required` có thể yêu cầu client dùng precondition; `409 Conflict` thường phù hợp khi xung đột trạng thái nghiệp vụ, tùy contract.

Có thể cần **kiểm tra quyền trước khi tiết lộ ETag hoặc trạng thái object** để tránh leaking. Đừng dùng `412` hay `409` làm “đường vòng” trả metadata của tài nguyên mà client không được nhìn thấy.

### 7.4. Field-level authorization

Một user có thể được phép cập nhật `note` nhưng không được thay `price`:

```json
{
  "note": "Giao buổi chiều",
  "price": 0
}
```

Nếu server chỉ kiểm tra `orders:write` rồi deserialize toàn bộ body lên model, client có thể sửa field nhạy cảm (*mass assignment* / broken object property level authorization). Cần kiểm soát:

1. Field nào user được phép **đọc**.
2. Field nào user được phép **ghi**.
3. Giá trị/transition nào hợp lệ.
4. Vai trò/tenant/context nào được áp dụng.

API có thể từ chối cả request bằng `403` hoặc trả lỗi validation/contract phù hợp; không âm thầm chấp nhận các field trái phép. **Status cụ thể cần thống nhất với chính sách và tài liệu API.**

### 7.5. Quyền phụ thuộc trạng thái có thể thay đổi

Nếu policy nói `DRAFT` mới được sửa, hai request đồng thời có thể tạo race condition: kiểm tra thấy DRAFT, nhưng trước khi ghi, order đã được chuyển thành SHIPPED.

Khi kiểm tra và sửa thuộc tính trong database, cần transaction/locking/conditional update để bảo đảm **policy tại thời điểm thực thi**. Không dùng một kiểm tra `canUpdate` đã thực hiện từ nhiều phút trước làm bằng chứng quyền mãi mãi.

## 8. Thiết kế thông báo 403 có cấu trúc nhưng không lộ bí mật

Với API JSON, một response `403` có thể dùng **Problem Details (RFC 9457)**:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
Vary: Accept

{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Access denied",
  "status": 403,
  "detail": "Bạn không được phép thực hiện thao tác này.",
  "instance": "/v1/requests/req-82e9",
  "code": "ORDER_UPDATE_DENIED",
  "requestId": "req-82e9"
}
```

Các trường:

| Member | Vai trò |
|---|---|
| `type` | URI định danh **loại vấn đề**, nên ổn định và có tài liệu |
| `title` | Tên ngắn của loại vấn đề; có thể bản địa hóa phù hợp |
| `status` | Status code **advisory trong JSON**, không thay HTTP status thực nhận |
| `detail` | Diễn giải cho trường hợp này, không nên chứa dữ liệu nhạy cảm |
| `instance` | Tham chiếu tới trường hợp xảy ra lỗi, theo contract |
| `code` | Extension ví dụ của API, không phải member chuẩn bắt buộc |
| `requestId` | Extension ví dụ dùng đối chiếu logs; không phải credential |

`type` và `instance` **không nhất thiết là đường dẫn thật mà client được quyền gọi**; với mẫu này URI chỉ minh họa. Không biến request ID thành access token hoặc cung cấp liên kết debug nội bộ có dữ liệu nhạy cảm.

### 8.1. Những gì không nên trả

Không trả:

```json
{
  "title": "Forbidden",
  "detail": "Order 913 tồn tại và thuộc Bob, tenant shop-b.",
  "token": "<ACCESS_TOKEN>",
  "internalPolicy": "allow if serviceAdminKey=...",
  "stackTrace": "com.example.internal...."
}
```

Response từ chối có thể vô tình tiết lộ:

- Tài khoản/resource có tồn tại hay không.
- Chủ sở hữu, tenant và vai trò nội bộ.
- Tên permission hoặc đường dẫn service nội bộ không nên công bố.
- Token/cookie/password/hash và dữ liệu nhận dạng cá nhân.
- Stack trace, cấu hình policy engine hoặc secret.

**Thông điệp công khai** nên đủ giúp client hiểu không có quyền; thông tin điều tra sâu hơn nên ở logs/audit được phân quyền, có redaction.

### 8.2. Không phải mọi 403 đều có Problem Details

Một WAF có thể trả HTML:

```http
HTTP/1.1 403 Forbidden
Content-Type: text/html; charset=utf-8
Cache-Control: no-store

<html><body>Request denied</body></html>
```

Hoặc response có `Content-Length: 0`. Client phải đọc **status và Content-Type thực nhận**, không cố parse mọi 403 thành JSON, và không nhầm `Accept: application/json` của request với việc server chắc chắn trả JSON.

### 8.3. Đừng dùng body HTTP 200 để giấu 403

Tránh:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"error":"FORBIDDEN"}
```

trong các API thông thường khi request thực sự bị từ chối. HTTP 200 sẽ khiến monitoring, proxy, caching và HTTP clients dễ hiểu sai. Nếu không cho phép thao tác, nên trả **status lỗi phù hợp** và body mô tả lỗi nếu có.

### 8.4. Content negotiation của lỗi

Header `Accept` hoặc `Accept-Language` có thể ảnh hưởng định dạng/ngôn ngữ body lỗi theo contract, ví dụ:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <READ_TOKEN>
Accept: application/problem+json
Accept-Language: vi

```

Chúng **không trao thêm quyền**. Nếu server thay đổi representation theo một request header nào đó, cân nhắc `Vary` phù hợp; **mã lỗi máy đọc** như `type`/`code` nên ổn định, không phụ thuộc việc dịch `title`/`detail`.

## 9. 403 có thể đến từ gateway, WAF hoặc origin

Trong hệ thống thực tế, chuỗi xử lý có thể là:

```text
Browser / SDK
     |
     | HTTPS request
     v
CDN / WAF / Load Balancer
     |----> 403 do firewall/rule/IP/rate policy
     v
API Gateway
     |----> 401 do token không hợp lệ
     |----> 403 do API product/scope policy
     v
Application / Resource Server
     |----> 403 do thiếu quyền object/tenant/field
     v
Policy Engine / Database
```

**Nhận được 403 không chứng minh chính xác ai từ chối**. Nó có thể là:

- Authorization policy của ứng dụng: tài khoản Alice không được sửa order.
- API gateway: token đủ authentication nhưng thiếu scope gắn với route.
- WAF/bot protection: chính sách bảo mật từ chối một request đã hiểu.
- IP/network access policy: người gọi đến từ môi trường không được phép.
- Mô-đun kiểm soát upload/path, geo restriction hoặc security middleware.

Nếu gateway từ chối trước khi chuyển request, **origin sẽ không có log cho request đó**. Khi debug cần đối chiếu request ID và telemetry từng chặng thay vì chỉ xem controller Java.

### 9.1. Chỉ tin identity context qua trust boundary đã được bảo vệ

Một API gateway có thể xác thực Bearer token và chuyển metadata:

```http
X-Authenticated-User: alice
X-Tenant-ID: shop-a
```

Nhưng nếu Internet client tự gửi hai dòng này, không thể xem chúng là sự thật. Gateway phải strip/overwrite identity headers từ bên ngoài; origin chỉ tin các header được tạo bởi **thành phần có quyền** qua kết nối đã xác thực và bảo vệ.

Ngay cả khi gateway xác thực token hợp lệ, origin có thể cần kiểm tra quyền theo order thực tế:

```text
Gateway:
  token valid? yes
  scope orders:read? yes

Origin:
  order 913 belongs to tenant shop-b
  request principal belongs to shop-a
  => deny (403/masked 404)
```

### 9.2. Service-to-service authentication chưa đồng nghĩa đủ quyền

Một backend khác sử dụng **mTLS** hoặc workload identity có thể được xác thực là service `billing-worker`. Nhưng service đó vẫn chỉ được phép truy cập những API/resources được cấp cho nhiệm vụ của nó.

Quyền service account nên giới hạn theo audience, action và phạm vi dữ liệu; không cho rằng toàn bộ network nội bộ đều có quyền administrator.

### 9.3. Phân biệt 403 của WAF với 403 của nghiệp vụ

Một số tín hiệu hữu ích, nếu được hạ tầng cung cấp:

| Tín hiệu | Có thể giúp xác định |
|---|---|
| Request ID / trace ID | Đối chiếu đường đi qua từng tầng |
| Response `Content-Type` | WAF HTML hay API Problem Details |
| Response header do gateway thiết kế | Tầng phát response, nhưng không tin một header không được xác minh |
| Log chính sách có phân quyền | Rule nào đã deny, có phải thiếu scope/tenant không |
| Origin access logs | Request có tới service Java không |
| TLS termination/routing config | Chính xác service nào nhận request |

Không dựa chỉ vào câu “Access Denied” hay trang HTML để đoán tài khoản bị thiếu role. **Quy tắc bảo vệ và log có thể lỗi hoặc bị một proxy khác thay đổi**, nên phải kết hợp các bằng chứng.

## 10. Cache, redirect, CORS và browser behavior

### 10.1. 403 và caching

Không nên để shared cache lưu và tái sử dụng một response 403 dành riêng cho Alice rồi trả lại cho Bob theo cùng URL nếu chính sách quyền của hai người khác nhau.

Một response minh họa:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: private, no-store
Vary: Accept

{"type":"about:blank","title":"Forbidden","status":403}
```

`no-store` yêu cầu cache không lưu response; `private` chỉ rõ không dành cho shared cache. Đây là lựa chọn an toàn cho phản hồi nhạy cảm, **không phải mọi 403 đều bắt buộc có cả hai directive**.

Theo các quy tắc HTTP caching (RFC 9111):

- `403` **không nằm trong tập status mặc định có thể cache theo heuristic** chỉ vì có status đó; cacheability còn phụ thuộc cache directives và điều kiện cụ thể.
- `404` là một status có thể có heuristic caching trong những điều kiện cho phép. Nếu API dùng **404 để che giấu object**, càng cần kiểm tra chính sách cache phù hợp.
- Response của request có `Authorization` chịu các quy tắc đặc biệt đối với **shared cache**; không coi việc có header `Authorization` là lời bảo đảm mọi CDN tự xử lý đúng.
- Một `Vary` thiếu hoặc cache key sai có thể khiến nhiều principals nhận cùng một representation hoặc cùng 403 không còn đúng.

Đặc biệt, việc **quyền bị cấp thêm hoặc thu hồi** có thể khiến 403 trước đó trở nên cũ. Không để một 403 được cache sai làm API tiếp tục báo “không có quyền” mãi sau khi policy đã đổi.

### 10.2. Conditional request, ETag và 304

Client gửi:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <VALID_TOKEN>
If-None-Match: "order-812-v3"

```

Server/cache phải áp dụng quyền truy cập và điều kiện cache phù hợp trước khi trả/áp dụng `304 Not Modified`. **ETag khớp không chứng minh principal được quyền đọc resource**. Nếu token mới không còn quyền trên object, không sử dụng `304` để tái sử dụng body đã cache bất hợp pháp.

### 10.3. 403, redirect và credentials

`403` là phản hồi từ chối, không chỉ thị client tự chuyển hướng đến một URL khác. Một website có thể sử dụng redirect riêng trong luồng xác thực/ủy quyền, nhưng `302` không đồng nghĩa `403` hoặc `401`.

Nếu server trả:

```http
HTTP/1.1 302 Found
Location: https://other.example.test/request-access
Content-Length: 0

```

client phải xét host, scheme, port, method và cách thư viện chuyển credentials. **Không gửi Bearer token hoặc Basic password từ `api.example.test` đến `other.example.test` mà không có chính sách cho phép**. Khi cần debug một API được bảo vệ, có thể tắt auto-follow redirect để quan sát chính xác từng response.

### 10.4. CORS không cấp quyền, 403 không nhất thiết chỉ là CORS

Một browser tại `https://app.example.test` gọi cross-origin API `https://api.example.test` có Authorization header:

```http
OPTIONS /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization,content-type

```

Trình duyệt có thể gửi **preflight OPTIONS** trước request thực. Gateway có thể trả response preflight phù hợp:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: PATCH
Access-Control-Allow-Headers: Authorization, Content-Type
Vary: Origin

```

Preflight được phép chỉ có nghĩa browser policy cho phép gửi request cross-origin theo điều kiện, **không phải PATCH đã được authorization**. Request PATCH thực vẫn cần token/session hợp lệ và quyền cập nhật order.

Nếu preflight bị gateway trả `403`, JavaScript có thể chỉ nhận **CORS/network-style error** mà không đọc được status 403 của preflight. Kiểm tra cả gateway CORS policy và authorization filter order thay vì kết luận người dùng chắc chắn thiếu quyền sửa order.

### 10.5. CORS và việc đọc response 403

Nếu response thực 403 đã xảy ra nhưng **thiếu CORS headers hợp lệ**, browser script có thể không quan sát được status/body. Một response 403 dành cho frontend cross-origin cần cấu hình CORS phù hợp **ngay cả ở nhánh lỗi**, nếu ứng dụng cần đọc và xử lý nó.

Nếu frontend cần đọc `WWW-Authenticate` trong response 403 của Bearer, nó có thể cần:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: WWW-Authenticate
Vary: Origin

```

Chỉ expose headers theo chính sách, không đưa secrets vào challenge. Với cookies và credentialed requests, phải đáp ứng quy tắc CORS credentials và origin chính xác; **không coi `Access-Control-Allow-Origin: *` là giải pháp cho mọi trường hợp**.

### 10.6. Cookie, CSRF và 403

Một ứng dụng browser có session cookie có thể trả **403** khi request thay đổi trạng thái không vượt qua kiểm tra **CSRF token** hoặc `Origin`. Đây là ví dụ server hiểu request nhưng policy từ chối, **không nhất thiết session/login sai**.

Khi debug 403 tại web form, cần phân biệt:

- Credential session hết hạn → có thể 401, redirect login hoặc response contract khác.
- CSRF validation thất bại → thường có thể 403.
- Người dùng không có quyền sửa object → 403 hoặc masked 404.
- CORS/preflight policy chặn → JavaScript có thể thấy lỗi CORS thay vì status cụ thể.

Các thuộc tính cookie như `Secure`, `HttpOnly`, `SameSite` quan trọng, nhưng **không thay thế toàn bộ CSRF protection hoặc object-level authorization**.

## 11. 403 trên HTTP/1.1, HTTP/2, HTTP/3

Ngữ nghĩa `403 Forbidden` không đổi theo HTTP version. Chỉ cách đóng gói response khác:

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Status | Status line `HTTP/1.1 403 Forbidden` | Pseudo-header `:status: 403` | Pseudo-header `:status: 403` |
| Headers | Textual field lines | Header block nén HPACK | Header block nén QPACK |
| Body | Content-Length, chunked hoặc kết thúc kết nối theo quy tắc | DATA frames kết thúc stream | DATA/stream trên QUIC |
| Authentication/authorization | Cùng semantics HTTP | Cùng semantics HTTP | Cùng semantics HTTP |
| Không có body khi HEAD | Đúng | Đúng | Đúng |

HTTP/2/3 không có reason phrase `Forbidden` trên wire như HTTP/1.1. Khi ứng dụng Java nhận status code 403, không cần đoán chuỗi mô tả từ phiên bản HTTP.

### 11.1. HEAD và các response không có content

Nếu `HEAD /v1/orders/812` bị từ chối, server có thể trả `403` với headers và **không có response content**:

```http
HTTP/1.1 403 Forbidden
Cache-Control: no-store
Content-Length: 0

```

Tương tự, response `204 No Content` và `304 Not Modified` không có content body. Client phải dựa vào method/status để biết có được đọc body không, chứ không cố parse JSON vì một API thường trả JSON.

### 11.2. Hoàn tất response body quan trọng với kết nối

Một 403 có thể có body lỗi vài trăm byte, hoặc một HTML trang chặn do gateway tạo. Nếu client sử dụng streaming API và **không đọc hết/đóng/hủy stream**, nhiều request liên tiếp bị 403 có thể làm cạn connection pool.

Phân biệt:

1. **Đã nhận HTTP headers và status 403:** có thể phân loại là HTTP authorization/policy denial.
2. **Đã nhận đủ body:** có thể parse error details nếu Content-Type phù hợp.
3. **Body bị ngắt giữa chừng:** status có thể đã biết nhưng response content không hoàn chỉnh.
4. **Chưa nhận headers:** timeout/TLS error không phải một 403 đã xác nhận.

Trong HTTP/1.1, việc drain/close còn liên quan tái sử dụng connection; trong HTTP/2/3, việc cancel stream và flow control có ngữ nghĩa riêng. Hãy làm theo contract của HTTP client, **không bỏ mặc stream lỗi**.

### 11.3. Retry sau 403 thường không có ích

RFC 9110 khuyến nghị client **không tự động lặp lại** request với cùng credentials khi server đã từ chối chúng là không đủ. Thực tế:

- `403 insufficient_scope` → kiểm tra quyền cần có/luồng cấp quyền, **không retry cùng token vô hạn**.
- `403 object policy` → thông báo từ chối, không thử tăng ID hoặc đổi tenant để dò tài nguyên.
- `403 WAF/IP policy` → điều tra cấu hình/security rule, không coi đó là lỗi mạng nhất thời.
- Nếu người dùng vừa được **cấp quyền mới**, có thể thử lại một cách có kiểm soát sau khi xác nhận policy/token cập nhật.

Với request **POST/PATCH có tác dụng phụ**, chỉ retry khi biết kết quả trước và phù hợp idempotency/contract. Đặc biệt, nếu là **timeout hoặc 504** chứ không phải 403 hoàn chỉnh, server có thể đã thực hiện thao tác; cần idempotency key hoặc tra trạng thái.

## 12. Java 11+: xử lý 403 khác 401 trong HttpClient

Ví dụ sử dụng `java.net.http.HttpClient` của Java 11+, nhận Bearer token thử nghiệm từ biến môi trường `ACCESS_TOKEN`. Request `PATCH` được chọn để minh họa thao tác yêu cầu quyền ghi. Đoạn mã chỉ **quan sát status và một số headers**, không tự xin quyền cao hơn hay tự làm mới token khi 403.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;

public class HandleForbiddenResponse {
    public static void main(String[] args) {
        String token = System.getenv("ACCESS_TOKEN");
        if (token == null || token.isBlank()) {
            System.err.println("Cần ACCESS_TOKEN của môi trường thử nghiệm.");
            return;
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        String payload = "{\"note\":\"Giao buổi chiều\"}";
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/orders/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Authorization", "Bearer " + token)
                .header("Content-Type", "application/json")
                .header("Accept", "application/json, application/problem+json")
                .method("PATCH", HttpRequest.BodyPublishers.ofString(payload))
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

            int status = response.statusCode();
            String contentType = response.headers()
                    .firstValue("Content-Type").orElse("");
            System.out.println("HTTP status: " + status);
            System.out.println("Media type: " + contentType);

            if (status == 401) {
                System.out.println("Cần authentication hợp lệ.");
                List<String> challenges = response.headers()
                        .allValues("WWW-Authenticate");
                System.out.println("Auth challenges: " + challenges);
                // Chỉ xem xét xin token mới theo flow được hỗ trợ.
            } else if (status == 403) {
                System.out.println("Bị từ chối thực hiện thao tác.");
                List<String> challenges = response.headers()
                        .allValues("WWW-Authenticate");
                if (!challenges.isEmpty()) {
                    System.out.println("Auth scheme hints: " + challenges);
                }
                // Không tự retry cùng token hoặc chuyển sang tài khoản admin.
            } else if (status == 404) {
                System.out.println("Object không tồn tại hoặc bị che giấu.");
            } else if (status == 409 || status == 412) {
                System.out.println("Xung đột trạng thái/precondition.");
            } else if (status >= 300 && status < 400) {
                System.out.println("Có redirect; kiểm tra Location trước.");
            } else if (status >= 200 && status < 300) {
                System.out.println("HTTP success; kiểm tra contract nghiệp vụ.");
            } else {
                System.out.println("Xử lý lỗi theo status và API contract.");
            }

            // Có thể parse Problem Details nếu Content-Type phù hợp;
            // không log nguyên body/token vì có thể chứa dữ liệu nhạy cảm.
        } catch (IOException e) {
            System.err.println("Lỗi truyền tải/đọc response: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Request bị ngắt.");
        }
    }
}
```

**Điểm cần nhớ:**

1. Java `HttpClient.send()` có thể trả `HttpResponse` với status `403`; nó **không ném IOException chỉ vì HTTP status là 4xx/5xx**.
2. `401` và `403` cần phân nhánh khác: authentication challenge khác authorization denial.
3. Bearer `insufficient_scope` có thể nằm trong `WWW-Authenticate` ngay cả ở response **403**. Nhưng không phải mọi 403 có header này.
4. `BodyHandlers.ofString()` **thu thập body trong bộ nhớ**; chỉ dùng cho response nhỏ, có giới hạn trong môi trường tin cậy. Với response lớn hoặc streaming, dùng handler/giới hạn/đóng stream phù hợp.
5. `Redirect.NEVER` giúp tránh tự chuyển credential sang Location chưa được kiểm tra.
6. Token từ environment vẫn là secret; không hard-code, không in ra log và không tắt TLS verification.
7. Ví dụ dùng endpoint giả định; không thể dựa vào nó để kiểm tra chính sách của một API thật nếu chưa có môi trường thử nghiệm và contract tương ứng.

### 12.1. Tại sao không tự parse WWW-Authenticate bằng dấu phẩy?

Một response Bearer có:

```http
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
```

Đây là **một challenge với nhiều auth-params**. Nếu server hỗ trợ nhiều authentication schemes, `WWW-Authenticate` còn có thể chứa **nhiều challenges** trong cùng hoặc nhiều header fields. Vì dấu phẩy có nhiều vai trò theo HTTP grammar, không nên chỉ gọi `String.split(",")` rồi coi mỗi phần là một challenge khác nhau.

Client đơn giản có thể chỉ hiển thị thông tin chẩn đoán đã được lọc; client cần tự chọn authentication scheme phải dùng parser/library theo chuẩn.

### 12.2. JavaScript fetch: HTTP 403 không phải ngoại lệ network

```javascript
async function updateOrderNote(orderId, accessToken, note) {
  const response = await fetch(
    "/v1/orders/" + encodeURIComponent(orderId),
    {
      method: "PATCH",
      headers: {
        "Authorization": "Bearer " + accessToken,
        "Content-Type": "application/json",
        "Accept": "application/json, application/problem+json"
      },
      body: JSON.stringify({ note }),
      redirect: "error"
    }
  );

  if (response.status === 401) {
    throw new Error("Cần xác thực lại theo luồng được hỗ trợ");
  }
  if (response.status === 403) {
    throw new Error("Không có quyền sửa đơn hàng này");
  }
  if (response.status === 404) {
    throw new Error("Không tìm thấy hoặc không thể truy cập đơn hàng");
  }
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }
  if (response.status === 204) return null;

  const mediaType = (response.headers.get("content-type") ?? "")
    .split(";", 1)[0].trim().toLowerCase();
  if (mediaType !== "application/json") {
    throw new Error("Response không phải JSON theo contract");
  }
  return response.json();
}
```

`fetch` thường **resolve một Response** cho status `403`; Promise reject thường là lỗi mạng/CORS hoặc redirect bị chặn, không tự đồng nghĩa với status 403. Code ở đây **không trình bày cách cấp/lưu access token**. Khi sử dụng trong browser, cần đánh giá XSS, CSRF và token storage theo kiến trúc.

## 13. Mã giả và Java policy: chặn ở phía server

### 13.1. Mã giả HTTP endpoint

```text
PATCH /v1/orders/{orderId}:
    credential = extractSupportedCredential(request)
    if missing or invalid:
        return 401 + WWW-Authenticate challenge

    principal = trustedSecurityContext(credential)
    if principal lacks "orders:write":
        return 403 + optional Bearer insufficient_scope

    order = repository.findWithinTenant(
        orderId, principal.tenantId
    )
    if order is not visible:
        return 404              # hạn chế lộ cross-tenant object

    if not accessPolicy.canUpdate(principal, order):
        return 403              # hoặc masked 404 theo policy

    if request precondition is not met:
        return 412              # ví dụ If-Match không còn khớp

    applyValidatedAllowedFields(request.body, order)
    persistAtomicallyIfPolicyStillApplies(order)
    return 204
```

Mã giả giả định đã có authentication framework đáng tin. Không tự nhận một object `principal` được dựng từ `X-User-ID` của request là principal hợp lệ. Không lấy field từ JSON body rồi cập nhật toàn bộ entity mà chưa có field-level authorization.

### 13.2. Policy Java thuần để hiểu object-level authorization

Đoạn sau là **logic phân quyền** riêng biệt, không phải một HTTP server hoàn chỉnh. Nó phù hợp với Java 11, minh họa tại sao `scope=orders:write` là **điều kiện cần chứ chưa đủ**:

```java
import java.util.Set;

public final class OrderAccessPolicy {
    static final class Principal {
        final String userId;
        final String tenantId;
        final Set<String> permissions;
        final boolean authenticated;

        Principal(String userId, String tenantId,
                  Set<String> permissions, boolean authenticated) {
            this.userId = userId;
            this.tenantId = tenantId;
            this.permissions = permissions;
            this.authenticated = authenticated;
        }
    }

    static final class Order {
        final String ownerId;
        final String tenantId;
        final String state;

        Order(String ownerId, String tenantId, String state) {
            this.ownerId = ownerId;
            this.tenantId = tenantId;
            this.state = state;
        }
    }

    static boolean canUpdate(Principal principal, Order order) {
        return principal != null
                && principal.authenticated
                && principal.permissions != null
                && principal.permissions.contains("orders:write")
                && order != null
                && principal.tenantId != null
                && principal.tenantId.equals(order.tenantId)
                && principal.userId != null
                && principal.userId.equals(order.ownerId)
                && "DRAFT".equals(order.state);
    }

    public static void main(String[] args) {
        Principal alice = new Principal(
                "alice", "shop-a", Set.of("orders:write"), true);

        Order ownDraft =
                new Order("alice", "shop-a", "DRAFT");
        Order bobOrder =
                new Order("bob", "shop-b", "DRAFT");
        Order ownShipped =
                new Order("alice", "shop-a", "SHIPPED");

        System.out.println(canUpdate(alice, ownDraft));   // true
        System.out.println(canUpdate(alice, bobOrder));    // false
        System.out.println(canUpdate(alice, ownShipped)); // false
    }
}
```

Giải thích:

- `alice` có permission `orders:write` trong cả ba lần kiểm tra.
- Với `ownDraft`, tenant, owner và state đều phù hợp → allow.
- Với `bobOrder`, tenant/owner khác → deny dù permission hợp lệ.
- Với `ownShipped`, chính sách chỉ cho sửa khi DRAFT → deny.

**Giới hạn quan trọng:** ở production, `Principal` phải do authentication component đáng tin tạo ra; `Order` phải từ dữ liệu được truy xuất có phạm vi đúng; policy còn có thể xét role đặc biệt, sharing, field-level permission, MFA hoặc thời gian. Giá trị `authenticated=true` trong mã minh họa **không phải một cơ chế xác thực**. Đừng cho client tự quyết định boolean này.

### 13.3. Tránh TOCTOU khi policy phụ thuộc trạng thái

Nếu `canUpdate` được gọi bên ngoài transaction, order có thể đổi từ DRAFT thành SHIPPED trước khi ghi. Trong hệ thống thật, cập nhật có thể cần **conditional UPDATE** cùng tenant, owner và state:

```sql
UPDATE orders
SET note = :new_note
WHERE id = :order_id
  AND tenant_id = :trusted_tenant_id
  AND owner_id = :trusted_user_id
  AND state = 'DRAFT'
  AND version = :expected_version;
```

Đây là **SQL minh họa**; các tham số có dấu `:` phải được bind bằng prepared statement/ORM, không ghép chuỗi từ input. Kiểm tra số hàng được cập nhật và map kết quả sang status phù hợp. Giá trị `trusted_*` phải lấy từ principal đáng tin, **không lấy từ query do client tự khai**.

Quy tắc triển khai còn tùy nhu cầu kiểm soát concurrency và không tiết lộ dữ liệu: cập nhật 0 hàng có thể do không tồn tại, khác tenant, không đúng trạng thái hoặc version conflict. Không vội tiết lộ lý do cụ thể cho người gọi chưa có quyền trên object.

## 14. Thực hành cURL: phân biệt token sai và token thiếu quyền

Các endpoint `example.test` chỉ minh họa. Dùng môi trường kiểm thử do bạn kiểm soát, token dành cho API và quyền được cấp hợp lệ.

```bash
# A. Không gửi token: tìm 401 và WWW-Authenticate.
curl --http1.1 -i \
  https://api.example.test/v1/orders/812

# B. Có token, thử đọc order thuộc quyền.
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json' \
  https://api.example.test/v1/orders/812

# C. Cùng token nhưng yêu cầu sửa, có thể bị 403.
curl --http1.1 -i -X PATCH \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/problem+json' \
  --data '{"note":"Giao buổi chiều"}' \
  https://api.example.test/v1/orders/812

# D. Một object ngoài phạm vi tenant (chỉ trong dữ liệu test).
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/913

# E. Chỉ quan sát status, tránh in body nhạy cảm.
curl --http1.1 -sS -o /dev/null \
  -w 'HTTP=%{http_code}\n' \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812
```

Khi phân tích:

1. **Không token**: endpoint protected có thể trả `401` với challenge.
2. **Token không hợp lệ/hết hạn**: có thể trả `401` và `invalid_token`.
3. **Token hợp lệ nhưng thiếu scope**: có thể trả `403` và `insufficient_scope`.
4. **Scope có nhưng object ngoài tenant**: có thể trả `403` hoặc masked `404`.
5. **Token đủ quyền và thao tác thành công**: status tùy contract, ví dụ `200` hoặc `204`.
6. **TLS/timeout**: có thể không có response status; không giả định đó là `403`.

Không dùng request `PATCH` trên môi trường production chỉ để kiểm thử nếu bạn không có quyền và dữ liệu an toàn. Trong hệ thống thật, chọn dữ liệu test có thể thay đổi hoặc endpoint sandbox.

### 14.1. An toàn khi dùng cURL

- `-i` hiển thị response headers/body; body có thể chứa dữ liệu riêng.
- `-v` hoặc trace có thể in `Authorization`/cookie. Không chia sẻ log thô.
- Không ghi token thật trực tiếp vào history hoặc source control.
- Không dùng `-k`/`--insecure` để bỏ xác minh TLS.
- Không bật `-L` khi có credentials nhạy cảm mà chưa hiểu redirect và credential forwarding.
- Ví dụ `$ACCESS_TOKEN` và `/dev/null` dùng cú pháp shell Unix. PowerShell có cú pháp biến môi trường/đường dẫn riêng.

### 14.2. Đọc status chứ không chỉ tìm chữ “forbidden”

Không suy ra status khi body ghi:

```json
{"message":"Forbidden"}
```

Một server/proxy triển khai sai có thể trả `200` kèm thông báo đó. Ngược lại, `403` có thể trả body HTML, Problem Details hoặc body rỗng. Kiểm tra **HTTP status thực nhận, media type, challenge và tầng tạo response** trước khi kết luận.

## 15. Kiểm thử chính sách 403 có hệ thống

Một test chỉ kiểm tra “khi user thường gọi admin API thì trả 403” là chưa đủ. Quyền thường phụ thuộc **chủ thể, phương thức, resource, tenant, trạng thái và field**; cần một ma trận tình huống.

| Dữ liệu kiểm thử | Request | Kỳ vọng điển hình |
|---|---|---|
| Không có credential trên protected API | `GET /orders/812` | 401 + challenge phù hợp |
| Bearer token hết hạn | `GET /orders/812` | 401, có thể `invalid_token` |
| Token hợp lệ, chỉ có read | `GET /orders/812` thuộc user | Có thể 200 |
| Cùng token read-only | `PATCH /orders/812` | 403, có thể `insufficient_scope` |
| Token có write, object của người khác | `PATCH /orders/913` | 403 hoặc masked 404, không đổi dữ liệu |
| Token có write, object tenant khác | `DELETE /orders/913` | 403/404, không tiết lộ owner |
| Có write, đúng owner, order DRAFT | `PATCH /orders/812` | Có thể 200/204 nếu payload hợp lệ |
| Có write, đúng owner, order SHIPPED | `PATCH /orders/812` | Deny theo policy; 403 hoặc status nghiệp vụ đã định nghĩa |
| Được sửa note, không được sửa price | `PATCH` gồm `price` | Bị từ chối/validation phù hợp, không sửa price |
| User bị thu hồi role/permission | `PATCH /orders/812` | Policy mới được áp dụng trong giới hạn thời gian đã thiết kế |
| Client tự khai `X-Role: ADMIN` | `PATCH /orders/812` | Không được nâng quyền |
| Browser preflight hợp lệ | `OPTIONS` với CORS headers | CORS có thể cho phép, nhưng PATCH thực vẫn phải AuthN/AuthZ |
| API gateway/WAF chặn request | Request có token hợp lệ | Phân biệt 403 tầng gateway với 403 origin |
| Request `If-Match` sai sau khi qua quyền | `PATCH` với stale ETag | Có thể 412 theo contract, không lộ metadata ngoài quyền |
| GET conditional, user đã bị thu hồi quyền | `If-None-Match` khớp | Không dùng 304 để bỏ qua authorization |
| Response 403 có body stream | Client nhận lỗi | Body được tiêu thụ/đóng/hủy đúng cách |

### 15.1. Test cả “không được làm”, không chỉ status

Khi một `PATCH` bị từ chối, kiểm thử cần xác nhận:

1. **Status phù hợp** (ví dụ 403).
2. **Dữ liệu không bị sửa** trong database, cache, event stream hoặc downstream.
3. Không có side effect phụ như gửi email, thanh toán, phát webhook.
4. Response không lộ bí mật, thông tin object ngoài tenant hay policy nội bộ.
5. Audit log có dấu vết cần thiết mà **không chứa token/password**.
6. Những endpoint khác dẫn đến cùng hành động cũng bị kiểm soát.

Nếu server trả 403 **sau khi đã thực hiện cập nhật**, đó là lỗi nghiêm trọng: HTTP status từ chối không thể sửa việc dữ liệu đã bị thay đổi.

### 15.2. Kiểm tra quyền tại điểm thực thi

Phân quyền ở middleware giúp loại sớm request thiếu scope, nhưng **middleware chưa chắc biết trạng thái object**. Resource service hoặc domain policy có thể cần kiểm tra ở nơi có dữ liệu đủ chính xác.

Đối với hành động quan trọng, gắn policy với transaction/atomic update và thông tin principal đã xác minh. Không tính quyền của người dùng dựa trên dữ liệu stale rồi dùng kết quả đó cho mọi thao tác tiếp theo.

## 16. Bài tập tình huống có đáp án

### A — Token hợp lệ, không được sửa

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_CO_ORDERS_READ>
Content-Type: application/json

{"note":"Giao sớm"}

HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Content-Length: 0

```

**Hỏi:** Đây là authentication failure hay authorization failure? Có nên refresh rồi gửi lại **cùng token/quyền** vô hạn không?

### B — Credential không hợp lệ

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Length: 0

```

**Hỏi:** Vì sao đây là 401 thay vì 403? Có thể kết luận owner của order 812 là ai không?

### C — Quyền theo tenant

```text
Alice có orders:read và token đúng audience.
Alice ở tenant shop-a.
Order 913 thuộc Bob tại tenant shop-b.
Backend trả 200 và dữ liệu của Bob khi Alice đổi URL sang /orders/913.
```

**Hỏi:** Lỗi nằm ở verification token hay kiểm tra quyền cấp object? Nên kiểm tra điều gì?

### D — Role hợp lệ, state không phù hợp

```text
Alice có role CUSTOMER và sở hữu order 812.
Policy cho phép sửa đơn khi state=DRAFT.
Order đã chuyển sang state=SHIPPED.
Alice PATCH /orders/812.
```

**Hỏi:** Vì sao role và ownership chưa đủ? 403 có phải lựa chọn duy nhất không?

### E — Header role tự khai

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_CUA_ALICE>
X-Role: ADMIN
X-Tenant-ID: shop-b

```

**Hỏi:** Server có được tin hai header trên để nâng quyền không?

### F — 403 và body HTML

```http
HTTP/1.1 403 Forbidden
Content-Type: text/html
Cache-Control: no-store

<html><body>Request blocked</body></html>
```

**Hỏi:** Client yêu cầu `Accept: application/json` có được parse HTML như Problem Details không? 403 có chắc do controller Java không?

### G — 403 từ WAF

```text
Client nhận 403.
Origin application không có request đó trong access log.
WAF có rule chặn mẫu request.
```

**Hỏi:** Nên điều tra thành phần nào? Có nên nâng role trong database ngay không?

### H — Sai method

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
Content-Length: 0

```

**Hỏi:** Status này nói method chưa được hỗ trợ hay người dùng thiếu permission PATCH? Vì sao không tự thay thành 403?

### I — Token có write nhưng sai ETag

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <VALID_WRITE_TOKEN>
If-Match: "old-etag"
Content-Type: application/json

{"note":"Đổi ghi chú"}

HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

**Hỏi:** Đây có phải lỗi không đủ permission không? Điều kiện nào cần xử lý trước khi quyết định lộ metadata của object?

### J — Che giấu resource

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Not Found","status":404}
```

**Hỏi:** Có thể khẳng định resource không tồn tại không? Vì sao API có thể chọn 404 thay 403?

### K — CORS preflight được phép

```text
Browser được phép preflight OPTIONS cho PATCH + Authorization.
Request PATCH thực có token hợp lệ nhưng không có orders:write.
```

**Hỏi:** PATCH có được thực hiện không? Preflight đã cấp quyền chưa?

### L — Cross-origin 403 nhưng JavaScript báo CORS

```text
Origin gửi HTTP 403.
Response thiếu Access-Control-Allow-Origin theo policy mong đợi.
Browser không expose response cho frontend.
```

**Hỏi:** Lỗi user nhìn thấy là gì? Nên kiểm tra chặng nào?

### M — Shared cache trả response sai

```text
Alice GET /orders/812 -> 403 (chưa có quyền).
Admin cấp quyền đọc cho Alice.
Shared cache tiếp tục trả 403 đã lưu cho Alice.
```

**Hỏi:** Cần điều tra điều kiện gì? Có phải cứ refresh token là xong?

### N — 403 sau khi body đã được trả một phần

```text
Server trả 200 và phát một phần JSON nhạy cảm.
Sau đó ứng dụng mới phát hiện user thiếu quyền
và muốn đổi status thành 403.
```

**Hỏi:** Vì sao đây là lỗi thiết kế? Authorization phải thực hiện khi nào?

### O — Quyền trên field

```json
{
  "note": "Giao buổi chiều",
  "price": 0
}
```

**Hỏi:** Alice có quyền sửa note nhưng không sửa price. Nếu API kiểm tra `orders:write` rồi update cả hai field, vấn đề là gì?

### P — Request timeout sau thao tác ghi

```text
Client gửi POST /v1/payments với token hợp lệ.
Không nhận HTTP response do timeout.
Client tự gán đó là 403 và dừng xử lý.
```

**Hỏi:** Client có thực sự nhận 403 không? Có thể biết payment đã xảy ra chưa?

### Đáp án và giải thích

1. **A:** Authorization failure: scope token không đủ; `403 insufficient_scope` là tình huống điển hình. Không retry cùng token vô hạn.
2. **B:** Authentication không hợp lệ (token sai/hết hạn) → `401` với challenge. Chưa suy ra thông tin owner/resource từ lỗi này.
3. **C:** **BOLA/IDOR** do thiếu kiểm tra object/tenant. JWT verify đúng không chữa được thiếu resource-level policy.
4. **D:** State là một thuộc tính policy, nên ownership/role chưa đủ. API có thể dùng `403` khi policy deny hoặc status khác phù hợp nếu đây là workflow conflict, theo contract.
5. **E:** Không. Header do client tự khai không phải principal/role đáng tin. Gateway phải strip/overwrite và origin kiểm tra ranh giới tin cậy.
6. **F:** Không parse HTML như JSON. 403 có thể do gateway/WAF; xem Content-Type, request ID và logs theo chặng.
7. **G:** Ưu tiên kiểm tra WAF/gateway rule và telemetry; thay role database có thể hoàn toàn không liên quan và nguy hiểm.
8. **H:** `405` nói method không được target hỗ trợ và có `Allow`. `403` là từ chối thực hiện theo chính sách.
9. **I:** `412` nói precondition sai, không đồng nghĩa thiếu permission. Phải đảm bảo không lộ ETag/resource state cho principal chưa có quyền.
10. **J:** Không. 404 có thể là tài nguyên không tồn tại hoặc bị che giấu để tránh tiết lộ rằng nó tồn tại ngoài phạm vi quyền.
11. **K:** Không. CORS preflight không cấp object-level authorization; PATCH thực vẫn cần `orders:write`.
12. **L:** Frontend có thể thấy CORS/network error, không đọc được status 403. Kiểm tra response CORS headers ở origin/gateway và policy chặn.
13. **M:** Kiểm tra cache key, freshness, `Cache-Control`, Authorization forwarding, revalidation và policy cập nhật. Refresh token không sửa một shared cache sai cấu hình.
14. **N:** Khi headers/body đã gửi, không thể tùy tiện “rút lại” dữ liệu hoặc đổi status của response thành 403. Phải kiểm tra quyền **trước khi thực hiện hoặc phát dữ liệu nhạy cảm**.
15. **O:** **Broken object property level authorization/mass assignment**: token có quyền ghi một phần nhưng backend cập nhật field ngoài phạm vi cho phép. Cần whitelist/field policy theo principal.
16. **P:** Không có HTTP response thì không thể nói là 403. Payment có thể đã được xử lý; dùng idempotency key hoặc tra trạng thái theo contract trước khi retry.

## 17. Checklist thực hành khi gặp hoặc triển khai 403

1. **Xác định request thật:** method, URI, headers, principal, target object và environment.
2. **Phân biệt authentication với authorization:** credential hợp lệ không mặc nhiên cấp toàn quyền.
3. **Phân loại HTTP status:** `401` với challenge cho thiếu/sai credential; `403` cho policy từ chối; `404` khi không có hoặc che giấu; `407` cho proxy.
4. **Hiểu giới hạn 403:** server có thể từ chối vì policy không dựa trên credential; không tự kết luận mọi 403 là do role.
5. **Với Bearer:** `invalid_token` của 401 khác `insufficient_scope` của 403; không retry vô hạn cùng token.
6. **Xác minh token đúng:** issuer, audience, expiry, signature/introspection, revocation và token purpose theo contract.
7. **Kiểm tra quyền tại server:** scope, role, owner, tenant, state, relationship, action và context.
8. **Chống BOLA:** truy vấn và kiểm tra object/tenant đúng; không tin ID khó đoán thay authorization.
9. **Kiểm soát field-level permissions:** chỉ trả và cập nhật thuộc tính được cấp quyền.
10. **Chặn trước side effect:** authorization phải có hiệu lực trước update, event, email và response dữ liệu nhạy cảm.
11. **Dùng transaction/conditional updates khi cần:** ngăn trạng thái đổi giữa lúc check và write.
12. **Phản hồi lỗi an toàn:** Problem Details có type/code ổn định, không tiết lộ owner, tenant, secret, token, stack trace.
13. **Không coi WWW-Authenticate bắt buộc trên mọi 403:** chỉ gửi khi scheme/contract phù hợp, ví dụ Bearer `insufficient_scope`.
14. **Xác định tầng tạo 403:** origin, gateway, WAF, CORS preflight, policy engine hoặc network restrictions.
15. **Bảo vệ trust boundary:** không tin identity headers tự khai, đảm bảo truyền context nội bộ an toàn.
16. **Kiểm soát cache:** tránh shared caching sai cho response riêng, đặc biệt masked 404 và quyền vừa thay đổi.
17. **Kiểm soát redirect:** không chuyển Basic/Bearer credentials sang origin mới mà chưa xét policy.
18. **Đọc HTTP response đúng:** status, Content-Type, body (nếu được phép), method HEAD và tình trạng hoàn tất stream.
19. **Phân biệt HTTP với transport:** TLS/DNS/timeout trước headers không phải 403.
20. **Kiểm thử ma trận quyền:** cùng user khác method/object, nhiều tenants, role, state, field, token thiếu/sai và policy bị thu hồi.

**Kết luận:** HTTP **`403 Forbidden`** diễn đạt việc server **hiểu nhưng từ chối thực hiện request**. Trong trường hợp trọng tâm của bài, server đã xác định được danh tính người gọi nhưng **quyền của chủ thể không đủ đối với action/resource/context cụ thể**. Đó là sự khác biệt quan trọng với **`401 Unauthorized`** (thiếu hoặc chưa có credential hợp lệ), và đôi khi có thể được diễn đạt bằng **`404` để che giấu tài nguyên**. Muốn xử lý đúng, hãy kết hợp **xác minh credential, scope/role, kiểm tra object/tenant/field/state, HTTP status/challenge, thông điệp lỗi an toàn**, và kiểm soát gateway, cache, redirect, trình duyệt, kết nối. **Đã đăng nhập không có nghĩa được phép thực hiện mọi thao tác.**
