# Bearer token: ý nghĩa quyền truy cập theo token được cung cấp

Khi một ứng dụng gọi API bằng request:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <ACCESS_TOKEN>

```

header `Authorization: Bearer ...` có nghĩa **client đang trình bày một token truy cập theo cơ chế Bearer**. Về bản chất, một *bearer token* có thể được dùng bởi bên nào **nắm giữ** nó, nếu token còn hợp lệ và được tài nguyên đích chấp nhận. Chính vì thế, **ai lấy được token có thể giả làm bên có quyền dùng token trong phạm vi của nó**. Token phải được đối xử như một bí mật.

Tuy nhiên, **có token không đồng nghĩa có toàn quyền**. Chẳng hạn, một token được cấp để *đọc đơn hàng* không mặc nhiên được phép *xóa đơn hàng*, cũng không bảo đảm được đọc tất cả đơn của người dùng khác. Resource server còn phải xác minh token và đánh giá chính sách trên **method, tài nguyên, tenant, chủ thể và ngữ cảnh**.

Đây là bài **“Bearer token: ý nghĩa quyền truy cập theo token được cung cấp”** thuộc chương **Xác thực và phân quyền** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Nội dung kết nối hành trình HTTP request–response từ URL, method, headers, body và status, qua HTTP/1.1/2/3, cache, redirect, content negotiation, gateway và lỗi truyền tải. Trọng tâm là **đọc đúng thông điệp Bearer, hiểu quyền mà token đại diện và không nhầm credential với quyết định cấp phép cuối cùng**.

Các địa chỉ `example.test`, access token và mã đơn hàng trong bài chỉ minh họa; không có server hoặc token thật được cung cấp.

> **Nguyên tắc:** Bearer cho phép *trình bày quyền truy cập được cấp qua việc nắm giữ token*, nhưng quyền thực tế chỉ có hiệu lực khi **token được xác minh cho API đích** và **request phù hợp với mọi chính sách truy cập liên quan**.

## 1. Bearer là gì, và nó khác Basic như thế nào?

Trong **HTTP authentication framework (RFC 9110)**, `Authorization` là một request header chứa credentials theo một *authentication scheme*. Với **Bearer** (RFC 6750), phần sau tên scheme là một **access token**:

```http
Authorization: Bearer <ACCESS_TOKEN>
```

| Thành phần | Vai trò | Điều không được suy diễn |
|---|---|---|
| `Authorization` | Trường request gửi credential tới origin/resource server | Không phải thông báo “đã được phân quyền” |
| `Bearer` | Tên authentication scheme | Không nói token là JWT, không khẳng định token hợp lệ |
| `<ACCESS_TOKEN>` | Token mà client đang nắm giữ | Không tự trao quyền vượt scope, audience hoặc chính sách |
| HTTP method + URI | Hành động và tài nguyên mà client yêu cầu | Chưa quyết định được quyền chỉ từ token |
| `WWW-Authenticate` | Challenge/điều kiện xác thực mà server trả về khi thích hợp | Không chứa access token mới để client tự sử dụng |

### 1.1. Basic và Bearer đều đặt trong Authorization, nhưng credentials khác nhau

```http
Authorization: Basic ZGVtbzpwYXNzMTIz
```

`Basic` biểu diễn chuỗi `user-id:password` bằng Base64, có thể giải ngược. Ví dụ trên tương đương `demo:pass123`.

```http
Authorization: Bearer <ACCESS_TOKEN>
```

`Bearer` trình bày **một access token** do hệ thống cấp token hoặc contract khác xác định. Token có thể là chuỗi **opaque** không chứa claims đọc được, hoặc có thể được đóng gói dưới dạng **JWT**. Không tự coi nó là mật khẩu `user:password`, không áp dụng decoder của Basic, không cắt chuỗi tại dấu `:`.

Trong cả hai trường hợp, **việc có credential trong header chưa chứng minh xác thực thành công**. Server phải kiểm tra credential, sau đó kiểm tra quyền theo tài nguyên.

### 1.2. “Bearer” nói về bằng chứng sở hữu, không nói về mọi quyền của người giữ

Bearer là cơ chế mà một bên có thể yêu cầu truy cập bằng cách **trình bày token**. Nếu token bị lộ, kẻ có token thường có khả năng dùng lại (*replay*) cho tới khi token hết hạn/bị thu hồi, trừ khi có các ràng buộc bổ sung được server thực thi.

Ví dụ, cùng một token có thể bị từ chối trong các tình huống khác nhau:

```text
Token có scope: orders:read
Audience: orders-api
Subject: alice
Tenant: shop-a

GET /v1/orders/812 (shop-a, order của Alice): có thể 200
PATCH /v1/orders/812 (cần orders:write): có thể 403
GET /v1/orders/913 (shop-b): có thể 403 hoặc 404
GET /v1/payments/1 (API khác audience): phải từ chối token
```

Điểm cần lưu ý: **scope và các thuộc tính minh họa không tự sinh ra policy cho từng object**. Resource server cần quyết định quyền dựa trên cả token đã xác minh lẫn dữ liệu và chính sách có thẩm quyền của ứng dụng.

## 2. Các bên tham gia vòng đời access token

Với hệ sinh thái OAuth 2.0, thường có bốn vai trò logic:

| Vai trò | Chức năng |
|---|---|
| **Resource owner** | Bên sở hữu hoặc có thẩm quyền đối với tài nguyên (có thể là end user) |
| **Client** | Ứng dụng muốn gọi protected resource |
| **Authorization server** | Xác thực/đánh giá điều kiện theo flow rồi cấp access token phù hợp |
| **Resource server** | API nhận access token, xác minh nó và thực thi quyền truy cập |

Không nhất thiết mỗi vai trò là một máy chủ riêng. Hệ thống có thể gộp dịch vụ hoặc tách nhiều cụm. Vai trò của resource server cũng không biến mọi request thành tương tác trực tiếp với authorization server: việc xác minh có thể dùng key/signature, dữ liệu session hoặc token introspection tùy thiết kế.

### 2.1. Ví dụ hành trình HTTP

```mermaid
sequenceDiagram
    participant U as User / Resource owner
    participant C as HTTP client
    participant AS as Authorization server
    participant RS as Orders API / Resource server
    U->>C: Cho phép thao tác theo luồng phù hợp
    C->>AS: Yêu cầu token theo grant/protocol
    AS-->>C: Access token + metadata
    C->>RS: GET /v1/orders/812 + Authorization: Bearer token
    Note over RS: Kiểm tra token cho orders-api
    Note over RS: Kiểm tra orders:read, tenant, ownership
    RS-->>C: 200 / 401 / 403 / 404 theo kết quả
```

Sơ đồ chỉ mô tả **luồng khái niệm**. OAuth 2.0 có các grant/flow với nhiều bước cụ thể; không được hiểu rằng client luôn trực tiếp nhận mật khẩu từ người dùng để đổi token. Một service-to-service client dùng **client credentials** có thể nhận token **không đại diện cho người dùng cuối**.

### 2.2. Access token không đồng nghĩa “người dùng đã đăng nhập”

Một Bearer access token có thể được cấp cho:

- Ứng dụng hành động thay mặt người dùng sau một luồng ủy quyền hợp lệ.
- Service account hoặc workload không có người dùng đang tương tác.
- Tác vụ batch có quyền giới hạn theo hệ thống.

Vì vậy, nếu token có scope `orders:read`, API vẫn phải xác định nó được cấp cho **chủ thể nào, audience nào**, có đại diện cho user hay chỉ cho client, và policy có cho phép loại chủ thể đó truy cập tài nguyên này không.

**OAuth 2.0** là framework về ủy quyền và sử dụng access token. **OpenID Connect (OIDC)** bổ sung lớp chứng minh sự kiện đăng nhập/danh tính, thường phát **ID token** dành cho client. Không dùng ID token làm access token của API chỉ vì cả hai có thể là JWT.

## 3. Cấu trúc Authorization: Bearer theo RFC 6750

Bearer Token Usage (RFC 6750) quy định phương thức phổ biến là gửi token trong **HTTP Authorization request header**:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json

```

Ở đây token là **một chuỗi credential**; không đặt nó trong dấu ngoặc kép JSON hay gán `token=...` sau `Bearer` nếu contract theo cú pháp header RFC 6750.

### 3.1. Tên scheme và giá trị token không được xử lý giống nhau

Tên auth-scheme theo HTTP framework **không phân biệt chữ hoa/chữ thường**; nhưng **giá trị token là dữ liệu** và phải được giữ nguyên:

```text
authorization: Bearer <ACCESS_TOKEN>   # header name lowercase ở HTTP/2
Authorization: Bearer <ACCESS_TOKEN>   # header name thường viết ở HTTP/1.1
```

Không lower-case token, không tự cắt khoảng trắng giữa các ký tự của token, không URL-decode tùy tiện hay áp dụng Base64 decoder của Basic.

RFC 6750 mô tả cú pháp Bearer token có dạng ký tự giới hạn (các chữ, số, dấu `-`, `.`, `_`, `~`, `+`, `/` và dấu `=` ở cuối khi dùng). Cú pháp này **không có nghĩa token luôn là Base64, JWT hoặc luôn tự giải mã được**. Một token ngoài cú pháp mà resource server hỗ trợ phải được xử lý là credential không hợp lệ theo chính sách.

### 3.2. Không gửi token ở nhiều chỗ cùng lúc

RFC 6750 còn mô tả cách truyền token trong **form-encoded request body** cho những bối cảnh hạn chế và phương thức qua URI query parameter. Tuy nhiên, đối với API thông thường:

- **Ưu tiên `Authorization: Bearer <token>`**.
- **Không đặt access token vào URL query** như `?access_token=...`: URL dễ vào browser history, proxy/CDN access logs, analytics, telemetry, bản sao và nơi chia sẻ.
- Không gửi cùng token đồng thời trong header và query/body; cách dùng nhiều phương thức trong một request có thể là lỗi giao thức, gây nhầm nguồn credential và tăng nguy cơ rò rỉ.
- Không giấu token trong JSON body tùy ý rồi cho rằng đó là cách dùng Bearer chuẩn, trừ khi API có một contract hoàn toàn khác.

### 3.3. Authorization là request header, WWW-Authenticate là response header

Client trình bày token trong request; resource server đưa ra challenge ở response nếu chưa có credentials hợp lệ:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

Một client đã có token cũng có thể gửi Authorization ngay ở **request đầu tiên**, không bắt buộc chờ 401. Nhưng nó phải chọn **đúng HTTPS origin và audience**, không tự gắn credential tới mọi host.

### 3.4. Realm không phải permission

Trong challenge:

```http
WWW-Authenticate: Bearer realm="orders"
```

`realm="orders"` mô tả **phạm vi bảo vệ** (*protection space*) theo HTTP authentication. Nó không tự cấp scope `orders:read`, không phải tên role trong database và không chứng minh access token hợp lệ.

## 4. Hiểu quyền từ token: scope, audience, subject, tenant và context

Một access token thường đại diện cho **quyền truy cập được ủy quyền có giới hạn**, nhưng cách giới hạn cụ thể do authorization server/resource server và contract xác định. Token không phải tờ giấy “mở mọi cửa” chỉ vì nó được cấp hợp lệ.

### 4.1. Scope: một giới hạn về hành động

Ví dụ một token có scope:

```text
orders:read
```

Theo contract API minh họa:

- `GET /v1/orders/812` có thể cần `orders:read`.
- `POST /v1/orders` có thể cần `orders:create`.
- `PATCH /v1/orders/812` có thể cần `orders:write`.
- `DELETE /v1/orders/812` có thể cần `orders:delete`.

**Scope names không được HTTP/RFC 6750 quy định sẵn**. Chuỗi `orders:read` là một quy ước do API/authorization server công bố. Không đoán `read` luôn bằng GET hoặc `write` luôn bằng POST trong mọi hệ thống; phải dùng contract cụ thể.

### 4.2. Audience: token phải dành cho API nhận nó

Nếu authorization server phát access token dành cho `payments-api`, `orders-api` **không được chấp nhận token chỉ vì chữ ký hợp lệ**. Khi định dạng/protocol sử dụng audience restriction, resource server phải kiểm tra đúng `aud` (hoặc thông tin audience tương đương qua introspection).

```text
Token A: audience = orders-api
Token B: audience = payments-api

Request: GET /v1/orders/812
Token A: có thể tiếp tục xét scope và policy
Token B: từ chối vì sai audience, dù token chưa hết hạn
```

Kiểm tra audience hạn chế nguy cơ **token được cấp cho dịch vụ A bị dùng ở dịch vụ B**. Trường hợp một hệ thống cho phép nhiều audiences phải được contract quy định rõ, không ngầm cho phép mọi API.

### 4.3. Issuer, thời hạn và thông tin định danh

Tùy định dạng token và hệ thống, resource server có thể cần xác minh:

| Thông tin | Vai trò | Rủi ro nếu bỏ qua |
|---|---|---|
| **Issuer** (ví dụ `iss` với JWT) | Token được phát bởi nơi đáng tin | Chấp nhận token từ bên giả mạo/sai môi trường |
| **Audience** (`aud`) | Token dành cho resource server nào | Dùng token của API khác |
| **Expiration** (`exp`) | Thời điểm token hết hiệu lực | Chấp nhận token đã hết hạn |
| **Not-before** (`nbf` nếu có) | Thời điểm token bắt đầu có hiệu lực | Chấp nhận token quá sớm |
| **Subject** (`sub` nếu có) | Chủ thể mà token mô tả trong contract | Đồng nhất nhầm người dùng với client/service |
| **Client ID / authorized party** | Client được cấp token, nếu có | Bỏ qua chính sách dành cho ứng dụng |
| **Scope/permissions** | Những hành động đã được cấp hoặc giới hạn | Truy cập ngoài quyền được ủy quyền |
| **Tenant/organization** | Phạm vi dữ liệu, nếu token/contract có nêu | Rò rỉ dữ liệu giữa tenants |
| **Revocation/state** | Token có bị thu hồi/vô hiệu hóa không | Dùng lại credential không còn được phép |

Không phải mọi token đều chứa các trường này. Ví dụ opaque token có thể chỉ là một ID không thể đọc; server xác minh qua introspection hoặc kho trạng thái. **Định dạng token và contract mới quyết định phương pháp kiểm tra**, không phải mong muốn của client.

### 4.4. Token có scope hợp lệ vẫn cần object-level authorization

Tình huống:

```text
Principal: alice
Scope đã xác minh: orders:read
Tenant principal: shop-a

Order 812: owner=alice, tenant=shop-a
Order 813: owner=bob, tenant=shop-b

GET /v1/orders/812 -> cho phép nếu các policy khác phù hợp
GET /v1/orders/813 -> từ chối
```

Nếu server chỉ kiểm tra `orders:read` rồi trả mọi order theo ID URL, nó có lỗi **Broken Object Level Authorization (BOLA)** hay **IDOR** trong ngữ cảnh liên quan.

### 4.5. JWT claims là dữ liệu chưa đáng tin trước khi verify

Một JWT access token có thể mang payload JSON trông như:

```json
{
  "iss": "https://identity.example.test/",
  "aud": "orders-api",
  "sub": "alice",
  "scope": "orders:read",
  "exp": 1796092800
}
```

Đây chỉ là **minh họa nội dung claims**, không phải một JWT hợp lệ hay bằng chứng token từng được phát hành. Việc giải mã Base64URL phần payload **không xác minh** issuer, signature hoặc thông tin claims. **Không tin một claim như `"role":"admin"` chỉ vì parse được JSON**.

Giá trị `exp` là ví dụ của Unix timestamp, không dùng để minh họa thời gian hiện tại hay tạo token thực tế.

## 5. JWT access token và opaque access token khác nhau ở cách xác minh

| Loại token | Client thường thấy | Resource server thường làm gì? |
|---|---|---|
| **Opaque access token** | Chuỗi không có cấu trúc có ý nghĩa với client | Tra cứu token/introspection theo thiết kế, nhận trạng thái và metadata đáng tin |
| **JWT access token** | Chuỗi có cấu trúc JWT theo contract | Xác minh chữ ký/cơ chế bảo vệ, issuer, audience, thời hạn và policy |
| **Sender-constrained access token** (khi được dùng) | Token có cơ chế ràng buộc với khóa/chứng chỉ | Ngoài kiểm tra token, còn kiểm tra bằng chứng sở hữu khóa/chứng chỉ theo protocol |

### 5.1. Opaque token: đừng tự gán quyền từ chuỗi

Ví dụ chỉ minh họa:

```text
Authorization: Bearer qx8SyL4mA92... 
```

Client không nên thử “giải mã” đoạn opaque này để tìm scope. Resource server hoặc hệ thống xác thực có thẩm quyền phải cung cấp dữ liệu trạng thái/quyền, thường qua introspection hoặc kho token riêng, tùy mô hình.

Đối với introspection, resource server phải xác thực/ủy quyền đúng tới endpoint introspection, bảo vệ kết quả và lưu cache nếu có theo chính sách vòng đời. Một kết quả introspection cũ có thể không phản ánh token vừa bị thu hồi nếu cache quá lâu.

### 5.2. JWT: validate, không chỉ decode

Một resource server chấp nhận JWT access token cần:

1. **Xác minh chữ ký/token protection** bằng nguồn khóa tin cậy, với thuật toán và token type đã được cấu hình cho phép.
2. **Kiểm tra issuer** đúng môi trường và tổ chức được tin.
3. **Kiểm tra audience** dành cho API hiện tại; không nhận ID token của client như access token API.
4. **Kiểm tra thời gian** như `exp`, `nbf` nếu có; dùng clock skew nhỏ được kiểm soát.
5. **Kiểm tra quyền** qua scope, client identity, subject, tenant, policy trạng thái và đối tượng.
6. **Kiểm tra việc thu hồi/đình chỉ** nếu hệ thống yêu cầu; JWT tự xác minh cục bộ không tự cập nhật khi người dùng bị khóa.
7. **Từ chối token sai cấu trúc** hoặc không đúng profile contract thay vì chấp nhận mặc định.

Không chọn thuật toán xác minh từ header token một cách vô điều kiện, không chấp nhận `alg=none` khi contract yêu cầu chữ ký, không lấy khóa ký từ URL do token tự đề xuất mà không xác minh nguồn. Không sử dụng JWT library chỉ để parse claims rồi bỏ qua bước verify.

### 5.3. Vì sao access token khác ID token?

**ID token** trong OpenID Connect phục vụ việc client xác thực thông tin về phiên đăng nhập/user với issuer theo protocol; **access token** dành cho protected resource. Chúng có thể đều được biểu diễn bằng JWT nhưng **khác mục đích và audience**.

Không lấy ID token đã nhận từ login rồi gắn vào `Authorization: Bearer ...` khi gọi API nếu API yêu cầu access token. Việc resource server chấp nhận nhầm ID token là lỗi kiểm tra **token purpose/audience**, có thể mở ra đường dùng token sai mục đích.

### 5.4. Bearer khác proof-of-possession

Trong Bearer thuần túy, việc **sở hữu token** là bằng chứng cốt lõi để sử dụng token theo quyền và điều kiện server chấp nhận; kẻ đánh cắp token có thể replay.

Một số hệ thống muốn giảm rủi ro replay sử dụng **sender-constrained tokens**, ví dụ ràng buộc access token với chứng chỉ mTLS hoặc dùng cơ chế DPoP (Demonstrating Proof of Possession). Các giao thức này yêu cầu bằng chứng khóa/chứng chỉ bổ sung; **không được triển khai như thể một Bearer token thông thường tự nhiên đã có proof-of-possession**.

Ngay cả khi token bị ràng buộc, client và server vẫn phải kiểm tra quyền tài nguyên và giữ an toàn khóa.

## 6. Từ token đến quyết định cho phép: quy trình của resource server

Một API bảo vệ `GET /v1/orders/{id}` có thể xử lý theo thứ tự:

```mermaid
flowchart TD
    A["Nhận method, URI, headers"] --> B{"Endpoint cần xác thực?"}
    B -- "Không" --> P["Policy của public resource"]
    B -- "Có" --> C{"Có Bearer credential đúng dạng?"}
    C -- "Không" --> R["401 + WWW-Authenticate: Bearer"]
    C -- "Có" --> D["Verify token: issuer, audience, expiry, protection"]
    D --> E{"Token hợp lệ cho API?"}
    E -- "Không" --> R
    E -- "Có" --> F["Thiết lập principal và metadata đáng tin"]
    F --> G{"Scope/permission đủ cho action?"}
    G -- "Không" --> S["403; có thể Bearer insufficient_scope"]
    G -- "Có" --> H["Tìm resource trong phạm vi tenant"]
    H --> I{"Object tồn tại và truy cập được?"}
    I -- "Không" --> N["404 hoặc 403 theo disclosure policy"]
    I -- "Có" --> J["Kiểm tra owner/state/context/field policy"]
    J --> K{"Cho phép?"}
    K -- "Không" --> N
    K -- "Có" --> L["Thực hiện xử lý, trả HTTP response"]
    P --> L
```

Sơ đồ là *logic minh họa*, không cố định thứ tự mọi truy vấn. Ứng dụng có thể cần lấy metadata tài nguyên trước khi quyết định một quyền cụ thể, nhưng **không được gửi representation hay thực hiện thao tác trái phép trước khi kiểm tra quyền**.

### 6.1. Mã giả server

```text
handle GET /v1/orders/{orderId}:
    authorization = readSingleAuthorizationHeader(request)
    if absent or not valid Bearer syntax:
        return 401 + WWW-Authenticate: Bearer realm="orders"

    tokenResult = tokenVerifier.verify(
        authorization.token,
        acceptedIssuer = configuredIssuer,
        expectedAudience = "orders-api"
    )
    if tokenResult is invalid:
        return 401 + valid Bearer challenge

    principal = tokenResult.principal
    if not tokenResult.permissions.includes("orders:read"):
        return 403 + Bearer insufficient_scope

    order = repository.findWithinTenant(
        request.orderId, principal.tenantId
    )
    if order not visible:
        return 404       # theo chính sách che giấu

    if not policy.canRead(principal, order, request.context):
        return 403       # hoặc masked 404

    return 200 + serializeAllowedFields(order)
```

Mã giả chỉ mô tả cách tách ba trách nhiệm **parse header → verify credential → authorize action/resource**. Một hệ thống production cần định nghĩa rõ thứ tự xử lý các điều kiện, audit logs, race conditions, dữ liệu sở hữu, quyền ở mức field và xử lý trạng thái bị thu hồi.

## 7. Status và challenge: 401, 403, 404 không thay thế nhau

Khi xử lý Bearer access token, **HTTP status** biểu diễn kết quả ở tầng giao thức; các tham số của `WWW-Authenticate` có thể làm rõ vấn đề theo Bearer. Body JSON, nếu có, không thay status thực nhận.

| Tình huống | Status thường phù hợp | Header/ghi chú |
|---|---|---|
| Endpoint cần authentication, **không gửi token** | `401 Unauthorized` | `WWW-Authenticate: Bearer realm="orders"` |
| Bearer token hết hạn, bị thu hồi hoặc không hợp lệ | `401 Unauthorized` | Có thể thêm `error="invalid_token"` |
| Request Bearer sai cách/cú pháp hoặc dùng nhiều cách truyền token | Thường `400 Bad Request` cho Bearer `invalid_request` theo RFC 6750, tùy trường hợp | Không che lỗi cấu trúc thành lỗi quyền tài nguyên |
| Token hợp lệ, **thiếu scope** cần thiết | `403 Forbidden` | Có thể dùng `error="insufficient_scope"` cùng scope yêu cầu |
| Token có scope, **không được phép với object** | `403 Forbidden` hoặc `404 Not Found` | Chính sách che giấu sự tồn tại của tài nguyên |
| Token hợp lệ, action được phép, tài nguyên tồn tại | `200`/`201`/`204` hoặc status kết quả phù hợp | Authentication không tự quyết định status của nghiệp vụ |
| Client gọi qua forward proxy yêu cầu credential | `407 Proxy Authentication Required` | `Proxy-Authenticate`, không phải Bearer challenge của origin |
| API từ chối vì rate limit | `429 Too Many Requests` | Có thể có `Retry-After`; không đồng nghĩa token sai |
| Gateway không nhận upstream kịp | `504 Gateway Timeout` | Không biết chắc origin đã thực hiện thao tác chưa |

### 7.1. Không có token: 401 và WWW-Authenticate

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

Vì đây là một **protected resource**, server báo client cần authentication. Theo HTTP framework, response `401` **phải** có ít nhất một `WWW-Authenticate` challenge phù hợp.

Khi request chưa cung cấp thông tin xác thực, Bearer challenge có thể **không nêu mã lỗi**. Không đưa `invalid_token` chỉ vì client hoàn toàn chưa gửi token.

### 7.2. Token được gửi nhưng không hợp lệ: 401 invalid_token

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_DA_HET_HAN>

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/invalid-access-token",
  "title": "Invalid access token",
  "status": 401
}
```

`invalid_token` là **Bearer error code** ở header challenge. Nó có thể tương ứng token hết hạn, bị thu hồi, token không được chấp nhận, sai audience hoặc các lỗi xác minh khác. Không cần lộ chi tiết như tên khóa ký, thông tin nội bộ hay dữ liệu người dùng trong `error_description`.

`application/problem+json` là lựa chọn body lỗi có cấu trúc (RFC 9457). Dù response **không có body** hoặc gateway trả text/HTML, client vẫn phải hiểu `401` và challenge.

### 7.3. Token hợp lệ nhưng thiếu scope: 403 insufficient_scope

Client cố sửa một đơn bằng token chỉ có quyền đọc:

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_CHI_CO_ORDERS_READ>
Content-Type: application/json

{"note":"Giao buổi chiều"}
```

Server có thể trả:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
Content-Type: application/problem+json
Connection: close

{
  "type": "https://api.example.test/problems/permission-denied",
  "title": "Insufficient permission",
  "status": 403,
  "code": "ORDER_WRITE_DENIED"
}
```

Đây là **authorization failure** theo giả định token hợp lệ, không phải lỗi “đăng nhập lại sẽ tự được quyền cao hơn”. Client cần tôn trọng chính sách cấp quyền, không thử lại cùng token không đủ scope vô hạn.

`scope="orders:write"` là thông tin do API minh họa công bố, không phải danh sách scope được RFC 6750 định nghĩa cho mọi ứng dụng. Server có thể cần tránh công bố quyền chi tiết khi thông tin đó nhạy cảm.

### 7.4. Một loại Bearer error khác: invalid_request

Ví dụ một request có Bearer credential được cung cấp bằng nhiều cơ chế một lúc, hoặc có cấu trúc không hợp lệ, có thể dẫn tới Bearer `invalid_request`. Theo mô hình lỗi RFC 6750, `400 Bad Request` là status thường được đề xuất cho lỗi này.

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders", error="invalid_request"
Content-Length: 0

```

Không quy mọi lỗi parse Authorization thành `invalid_token` hoặc `insufficient_scope`. Lựa chọn status cụ thể phải dựa trên ngữ nghĩa lỗi và contract; luôn có fallback an toàn trong client.

### 7.5. 403 hay 404 khi tài nguyên ngoài tenant?

Giả sử Alice có token hợp lệ với `orders:read` nhưng order 913 thuộc Bob ở tenant khác. Server có thể trả:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Not Found","status":404}
```

HTTP cho phép server **che giấu sự tồn tại** của tài nguyên bị cấm bằng `404`. Đây là một chính sách tiết lộ, không phải lý do để bỏ qua authorization. Cần nhất quán về status/body/logging và chống rò rỉ qua dữ liệu khác.

### 7.6. Body có status khác response status

Nếu client nhận:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json

{"type":"about:blank","title":"Service Unavailable","status":500}
```

client xử lý theo **HTTP status thực nhận 503**, không dùng `"status":500` trong body để thay thế status giao thức. Sự khác biệt có thể do trung gian thay đổi response hoặc lỗi triển khai, nên ghi nhận để điều tra.

### 7.7. Không phải mọi 2xx đều có body và không phải mọi 401 có JSON

- `HEAD` không có response content, kể cả khi status là `401`.
- `204 No Content` và `304 Not Modified` không có content để parse.
- `200 OK` chỉ cho biết kết quả HTTP theo nghĩa của endpoint; dữ liệu `{"eligible":false}` có thể là kết quả nghiệp vụ hợp lệ.
- `401` có thể có body lỗi hoặc không; `WWW-Authenticate` quan trọng hơn việc đoán JSON.
- `403` từ WAF có thể là HTML; client phải đọc `Content-Type` thực nhận.

## 8. Vòng đời token: cấp, dùng, hết hạn, thu hồi và cấp lại

Một access token không nên được xem như “mật khẩu vĩnh viễn”. Các hệ thống thường giới hạn **scope, audience, thời hạn và cách cấp lại** token theo security contract.

### 8.1. Access token thường ngắn hạn hơn credential gốc

Một luồng minh họa:

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization server
    participant API as Resource server
    C->>AS: Yêu cầu access token hợp lệ theo OAuth flow
    AS-->>C: Access token với lifetime/scope/audience
    C->>API: GET + Bearer token
    API-->>C: 200 OK
    Note over C,API: Thời gian trôi qua, token hết hạn
    C->>API: GET + token cũ
    API-->>C: 401 + Bearer invalid_token
    Note over C: Có thể thực hiện refresh/grant hợp lệ nếu được hỗ trợ
    C->>AS: Yêu cầu token mới theo cơ chế được cấp phép
    AS-->>C: Token mới hoặc từ chối
    C->>API: GET + token mới (nếu được cấp)
```

Đây là **quy trình khái niệm**, không khẳng định mọi client có refresh token hoặc mọi `401` đều được tự động refresh. Authorization server có thể yêu cầu đăng nhập lại, từ chối grant, thu hồi phiên hoặc yêu cầu MFA.

### 8.2. Access token khác refresh token

| Tiêu chí | Access token | Refresh token |
|---|---|---|
| Mục đích | Truy cập protected resource | Xin access token mới tại authorization server khi được phép |
| Bên nhận chính | Resource server / API | Authorization server / token endpoint |
| Có thường gửi bằng `Authorization: Bearer` tới API nghiệp vụ? | Có, theo Bearer token usage | **Không** |
| Rủi ro rò rỉ | Bị dùng để gọi API trong phạm vi token | Có thể cấp thêm token, thường ảnh hưởng lâu hơn |

**Không gửi refresh token cho resource API** để “thử lại khi access token hết hạn”. Refresh token cần được bảo vệ và sử dụng theo protocol, rotation và chính sách riêng.

### 8.3. Thu hồi token không phải lúc nào cũng tức thì

Một opaque token có thể được kiểm tra trực tuyến qua kho trạng thái hoặc introspection, hỗ trợ quan sát việc bị vô hiệu hóa. Một JWT được xác minh cục bộ có thể vẫn vượt qua signature/expiry check nếu server không có cơ chế bổ sung kiểm tra revocation hoặc trạng thái principal.

Lựa chọn **token lifetime ngắn, cơ chế thu hồi, cache introspection, tần suất đồng bộ và quyền yêu cầu** là quyết định kiến trúc. Không tự hứa “bấm logout thì mọi JWT lập tức vô hiệu trên mọi resource server” nếu hệ thống chưa triển khai điều đó.

### 8.4. Khác biệt giữa token cũ và quyền hiện tại

Giả sử token được cấp scope `orders:write` khi Alice là nhân viên hỗ trợ. Sau đó quyền của Alice bị thu hồi. Nếu resource server dựa hoàn toàn vào claims cũ mà không kiểm tra trạng thái/quyền hiện tại theo nhu cầu bảo mật, request có thể được chấp nhận trong thời gian token còn hiệu lực.

Thiết kế cần quyết định rõ **độ trễ cho phép của việc thu hồi quyền**, có thể dùng token ngắn hạn, policy lookup hoặc cơ chế invalidation. **Token hợp lệ về mật mã không tự bảo đảm policy tại thời điểm gọi vẫn cho phép**.

### 8.5. Khi client nhận 401 sau request có tác dụng phụ

Nếu nhận **HTTP response 401 hoàn chỉnh** thì theo contract request bị từ chối vì authentication, nhưng vẫn không nên tự động lặp vô hạn thao tác ghi. Hãy giới hạn số lần lấy token mới và gửi lại, dựa trên idempotency/thiết kế endpoint.

Nếu client **không nhận được response** vì timeout hoặc kết nối mất sau khi gửi `POST`, tình huống khác hẳn: không thể kết luận server chưa thực hiện thao tác. Phải dùng **idempotency key** hoặc tra trạng thái theo API contract trước khi retry.

## 9. Bảo mật Bearer: sở hữu token là khả năng truy cập

Với token thuần Bearer, bảo vệ **bí mật token** là trọng tâm. Những rủi ro thường gặp không chỉ nằm ở mạng giữa client và server.

| Nguy cơ | Tình huống | Biện pháp nền tảng |
|---|---|---|
| **Nghe lén trên đường truyền** | Bearer token đi qua HTTP plaintext | HTTPS/TLS với hostname/certificate verification chính xác |
| **Rò log** | Ghi toàn bộ `Authorization` trong proxy/app/CI log | Redact hoặc bỏ header nhạy cảm |
| **Token trong URL** | `?access_token=...` lọt vào lịch sử, access log, telemetry | Dùng Authorization header |
| **XSS** | Script độc hại đọc token mà JavaScript có quyền truy cập | CSP, chống XSS, kiến trúc lưu token/phiên phù hợp |
| **Token quá rộng** | Token có quyền đọc/xóa trên nhiều API không cần thiết | Least privilege, scope/audience phù hợp |
| **Token quá dài hạn** | Credential bị đánh cắp dùng lâu | Lifetime hợp lý, rotation/revocation |
| **Replay** | Kẻ tấn công tái sử dụng token bị lộ | Bảo vệ secret; cân nhắc sender constraint khi cần |
| **Sai audience** | Token cho API A bị API B chấp nhận | Kiểm tra audience/purpose |
| **Identity header giả mạo** | Client gửi `X-User-ID: admin` và gateway/origin tin | Xóa/ghi đè context không đáng tin |
| **Lỗ hổng BOLA** | `orders:read` truy xuất order người khác | Kiểm tra owner, tenant và object-level policy |

### 9.1. TLS cần thiết, nhưng không xóa mọi rủi ro

TLS giúp bảo vệ tính **bí mật, toàn vẹn** của HTTP message trên chặng được bảo vệ và giúp xác thực server nếu certificate/hostname được kiểm tra đúng. Không tắt xác minh TLS vì muốn bỏ qua lỗi chứng chỉ.

Tuy nhiên, khi request đến một reverse proxy terminate TLS, proxy có thể đọc header Bearer. Nếu proxy chuyển request sang origin qua một chặng khác, cần bảo vệ **chặng đó** theo trust model. TLS cũng không bảo vệ token khi bị:

- Ghi trong log/trace sau giải mã.
- Đưa vào source repository hoặc cấu hình công khai.
- Lấy từ trình duyệt do XSS hoặc extension độc hại.
- Gửi qua redirect tới origin không tin cậy.
- Đánh cắp từ lưu trữ credential bị xâm nhập.

### 9.2. Chọn cách lưu token theo loại client

- **Backend/confidential client:** lưu token và client secrets trong hệ thống quản lý bí mật hoặc bộ nhớ được bảo vệ; tránh đưa vào frontend không cần thiết.
- **Mobile/native app:** dùng cơ chế secure storage của nền tảng khi phù hợp, không hard-code token trong binary.
- **Browser frontend:** đánh giá token ở memory, backend-for-frontend (BFF), cookie phiên HttpOnly/Secure/SameSite và chống XSS/CSRF theo kiến trúc. Không coi localStorage là kho bí mật an toàn trước script đang chạy trong origin.
- **CI/service workload:** ưu tiên credential ngắn hạn và quản lý workload identity khi được hỗ trợ; không đưa token vào build log hoặc artifacts.

Không có một cách lưu token đúng cho mọi ứng dụng. Điều quan trọng là **giảm số bên có thể đọc token và giảm hậu quả nếu bị lộ**.

### 9.3. Bearer trong browser và CORS

Nếu một trang ở `https://app.example.test` gọi cross-origin API `https://api.example.test` và tự đặt Authorization header, browser thường thực hiện **CORS preflight**:

```http
OPTIONS /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

Gateway/server có thể trả các header CORS phù hợp, ví dụ:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Vary: Origin

```

Preflight **chỉ hỏi chính sách cross-origin**, không xác thực user và không cấp quyền đọc order. Request GET thực, nếu được gửi, vẫn phải xác minh token và kiểm tra object-level authorization.

**CORS không phải authorization**: cURL và nhiều client ngoài browser không chịu cùng cơ chế CORS. Khi dùng cookie session thay vì header Bearer, cần xem CSRF vì browser có thể tự đính kèm cookie phù hợp; HttpOnly và SameSite là những lớp bảo vệ khác nhau, không thay thế policy.

### 9.4. Không đưa thông tin token vào thông báo lỗi

Response lỗi không nên chứa:

```json
{
  "detail": "JWT signature check failed with secret key from config-... ",
  "token": "<ACCESS_TOKEN>"
}
```

Body an toàn hơn có thể chỉ báo:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Unauthorized","status":401}
```

Log nội bộ có thể giữ mã sự cố hoặc lý do kỹ thuật được phân quyền, nhưng cần **redact credential**; không in token nguyên văn kể cả ở debug mode.

## 10. Bearer qua gateway, cache và redirect

### 10.1. Gateway có thể xác minh trước origin

```text
Client -- HTTPS + Bearer --> API Gateway --> Orders API --> Database
                  |
                  +-- 401 nếu credential không hợp lệ
                  +-- 429 nếu rate limit tại gateway
                  +-- forward principal/context đáng tin khi token hợp lệ
```

Một gateway xác minh token có thể sinh `401` trước khi ứng dụng nhận request. Ngược lại, origin có thể sinh `403` khi token hợp lệ nhưng order thuộc tenant khác. **Cùng một status có thể do nhiều tầng tạo**, nên dùng request ID và logs theo chặng khi chẩn đoán.

Nếu gateway đưa context như `X-Authenticated-User`/`X-Tenant-ID` sang service, nó phải **loại bỏ/ghi đè dữ liệu tương tự do client tự gửi**, và bảo vệ kết nối gateway–origin. Origin không được chấp nhận identity header từ mạng không tin cậy.

### 10.2. Caching của request có Authorization

Một response chứa dữ liệu cá nhân có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Accept
Connection: close

{"orderId":812,"customerId":"alice","state":"PAID"}
```

`private, no-store` là ví dụ chính sách chặt để tránh lưu/trả dữ liệu riêng cho cache chung. Việc dùng directive nào phụ thuộc yêu cầu ứng dụng.

Theo **HTTP caching (RFC 9111)**, shared caches chịu quy tắc đặc biệt với responses của requests có `Authorization`. Một số response chỉ có thể được tái sử dụng bởi shared cache khi có những cache directives cho phép đúng theo chuẩn. Không mặc định “gửi Authorization là mọi CDN luôn tự an toàn” hay “cứ Vary: Authorization là xong”.

Với `304 Not Modified`, cache vẫn phải áp dụng các điều kiện và chính sách quyền phù hợp; ETag không thay thế authentication hoặc ngăn cache phục vụ body của Alice cho Bob nếu cache key/policy sai.

### 10.3. Redirect không được làm rò Bearer token

Client đang gọi:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

Request tới `other.example.test` là **một origin khác**. Client không được tự động chuyển Bearer credential sang đó. Một số thư viện sẽ loại bỏ Authorization khi redirect khác origin, nhưng cách thực thi khác nhau; ứng dụng nhạy cảm nên có chính sách rõ và có thể **tắt auto-redirect**.

Khi follow `301`/`302`/`303`/`307`/`308`, còn phải xét giữ hay đổi method và khả năng phát lại body, nhất là với `POST`. Không tái gửi token và payload nhạy cảm tới scheme/host/port chưa được phép.

### 10.4. Proxy-Authorization không phải Authorization

Khi **forward proxy** yêu cầu credential của chính nó:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="company-proxy"
Content-Length: 0

```

Header client dùng cho proxy là `Proxy-Authorization` theo challenge thích hợp, **khác** `Authorization: Bearer ...` của resource API. Không chuyển access token của resource server cho proxy chỉ vì thấy `407`; cũng không để proxy credential đến origin sai đích.

## 11. Phiên bản HTTP, framing và lỗi truyền tải

Bearer có cùng ngữ nghĩa trên HTTP/1.1, HTTP/2 và HTTP/3 dù cách truyền headers/status khác nhau:

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Request credential | `Authorization: Bearer ...` | `authorization: Bearer ...` trong header block | Cùng ngữ nghĩa header trên QUIC |
| Response status | Status line, ví dụ `HTTP/1.1 401 Unauthorized` | `:status: 401` | `:status: 401` |
| Body framing | Content-Length/chunked/connection-close theo quy tắc | HTTP/2 DATA/END_STREAM | HTTP/3 stream completion |
| Có nghĩa token luôn an toàn? | Không | Không | Không |

HTTP/2/3 **không dùng HTTP/1.1 reason phrase trên wire**; client cần dựa vào status code. Việc chuyển đổi HTTP version qua proxy cũng không đổi ý nghĩa `Authorization`, `WWW-Authenticate` hoặc scope của token.

### 11.1. Lỗi transport khác lỗi token

| Client quan sát | Cách phân loại |
|---|---|
| Response hoàn chỉnh `401` + `WWW-Authenticate: Bearer` | HTTP authentication failure/challenge |
| Response hoàn chỉnh `403` + `insufficient_scope` | HTTP authorization failure theo Bearer |
| Timeout trước khi nhận headers | Lỗi truyền tải/timeout, **không có HTTP status chắc chắn** |
| TLS certificate không hợp lệ | Lỗi thiết lập kết nối an toàn, **không phải 401** |
| Status `200` đã đến nhưng body bị cắt | Response incomplete/stream error; chưa thể coi payload hoàn chỉnh |
| Response hoàn chỉnh `502` hoặc `504` từ gateway | Lỗi chặng upstream; không thể suy thành token hết hạn |

**Cần giải phóng response body** trong mọi nhánh thành công và lỗi, theo HTTP client được sử dụng. Với Java streaming handler, đóng hoặc đọc hết stream; với fetch, đọc/cancel stream phù hợp. Đừng đọc `401` và bỏ mặc body chưa đóng làm cạn connection pool.

### 11.2. Retry cần phân biệt authentication với idempotency

- **401 invalid_token:** có thể thực hiện luồng xin token mới nếu được phép và retry có giới hạn; không tự retry vô hạn cùng token.
- **403 insufficient_scope:** phải có quyền hợp lệ mới có thể tiếp tục, không tự dùng token của tài khoản mạnh hơn để lách policy.
- **429:** tôn trọng `Retry-After` nếu có, áp dụng backoff và giới hạn tổng số lần retry.
- **503:** có thể tạm thời; retry theo contract, không mặc định chắc chắn thành công.
- **504 hoặc timeout sau POST:** origin có thể đã thực hiện thao tác; cần idempotency key hoặc tra trạng thái trước khi retry.

**Token hợp lệ không giải quyết được lỗi mạng hoặc việc request trùng lặp.** Authentication và idempotency là hai trách nhiệm khác nhau.

## 12. Java 11+: gửi Bearer token và đọc status/challenge

Ví dụ sau dùng `java.net.http.HttpClient`, lấy access token **từ biến môi trường thử nghiệm**, không in token ra console, không tự follow redirect và tiêu thụ body qua `BodyHandlers.discarding()`. Bài tập tập trung vào **cách gửi header và diễn giải kết quả**, không minh họa quy trình cấp token thật.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;

public class CallApiWithBearerToken {
    public static void main(String[] args) {
        String token = System.getenv("ACCESS_TOKEN");
        if (token == null || token.isBlank()) {
            System.err.println("Chưa cấu hình ACCESS_TOKEN thử nghiệm.");
            return;
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/orders/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Authorization", "Bearer " + token)
                .header("Accept", "application/json, application/problem+json")
                .GET()
                .build();

        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            int status = response.statusCode();
            System.out.println("HTTP status: " + status);

            if (status == 401) {
                List<String> challenges = response.headers()
                        .allValues("WWW-Authenticate");
                System.out.println("Authentication challenge: " + challenges);
                System.out.println("Token thiếu, hết hạn hoặc không được chấp nhận.");
                // Chỉ xin token mới qua cơ chế được hỗ trợ; retry có giới hạn.
            } else if (status == 403) {
                System.out.println("Request không có quyền phù hợp.");
                // Có thể thiếu scope hoặc object-level permission.
            } else if (status == 404) {
                System.out.println("Resource không tồn tại hoặc bị che giấu.");
            } else if (status >= 300 && status < 400) {
                System.out.println("Kiểm tra Location/cache status.");
                // Không tự chuyển Bearer token sang host khác.
            } else if (status >= 200 && status < 300) {
                System.out.println("HTTP request thành công.");
            } else {
                System.out.println("Xử lý theo status và API contract.");
            }
        } catch (IOException e) {
            System.err.println("Lỗi kết nối/truyền tải: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Request bị ngắt.");
        }
        // Không in Authorization, không log toàn bộ request headers.
    }
}
```

**Các điểm học:**

1. `"Bearer " + token` tạo header theo scheme, **không** xác minh token tại client. API chịu trách nhiệm verify.
2. `send()` thường trả `HttpResponse` với status `401`/`403`, không tự ném ngoại lệ chỉ vì mã HTTP không phải 2xx.
3. `WWW-Authenticate` có thể có nhiều challenge; thư viện xử lý authentication thực tế cần parser đúng chuẩn, không tách chuỗi tùy tiện theo dấu phẩy.
4. `BodyHandlers.discarding()` tiêu thụ body rồi bỏ nội dung. Nó phù hợp khi chỉ cần status/header với response hữu hạn, **không phù hợp để drain một stream vô hạn**.
5. `Redirect.NEVER` giúp ứng dụng quan sát phản hồi 3xx thay vì vô thức gửi credential tới URI tiếp theo.
6. Token môi trường vẫn là một **secret**; production cần cơ chế lưu trữ/lấy token phù hợp, không hard-code token thật.

### 12.1. Khi cần parse Problem Details

Nếu cần đọc `title`, `type` hoặc extension của lỗi, dùng body handler đọc **có giới hạn**, sau đó kiểm tra:

1. HTTP status thực nhận.
2. `Content-Type: application/problem+json` đúng contract.
3. Body hoàn chỉnh và JSON hợp lệ.
4. Các member chuẩn và extension đã được API công bố.

Không log nguyên `detail` hoặc `requestId` cùng token nếu dữ liệu có thể chứa thông tin nhạy cảm. Không phụ thuộc vào `detail` là câu chữ cố định: trường này có thể dịch/ngắn gọn; logic nghiệp vụ nên dựa vào **status, problem type và mã lỗi ổn định**.

### 12.2. Ví dụ JavaScript fetch

Một frontend đã được cấp token theo cơ chế thích hợp có thể gọi:

```javascript
async function fetchOrder(orderId, accessToken) {
  const response = await fetch(
    "/v1/orders/" + encodeURIComponent(orderId),
    {
      headers: {
        "Accept": "application/json, application/problem+json",
        "Authorization": "Bearer " + accessToken
      },
      redirect: "error"
    }
  );

  if (response.status === 401) {
    throw new Error("Cần cung cấp access token hợp lệ");
  }
  if (response.status === 403) {
    throw new Error("Token hoặc principal không có quyền truy cập");
  }
  if (response.status === 204) return null;
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const type = (response.headers.get("content-type") ?? "")
    .split(";", 1)[0].trim().toLowerCase();
  if (type !== "application/json") {
    throw new Error("Response không phải JSON theo contract");
  }
  return await response.json();
}
```

`fetch` thông thường **không reject chỉ vì status `401`/`403`/`500`**; nó cung cấp response để ứng dụng tự phân nhánh. Ngược lại, khi DNS/TLS/network thất bại hoặc redirect bị chặn theo `redirect:"error"`, fetch có thể reject mà không có một HTTP response cho ứng dụng đọc. Không gán tất cả exception đó thành `401`.

Đây chỉ là ví dụ cú pháp. Browser có thể bị XSS lấy token mà JavaScript có quyền truy cập; **cách lưu và cấp token trong browser** phải được lựa chọn theo threat model, không copy code ví dụ rồi đưa token thật vào localStorage mặc định.

## 13. Thực hành cURL: quan sát Bearer và WWW-Authenticate

Các URL với `example.test` là giả định, không tự động hoạt động. Chỉ thử với một API/môi trường mà bạn được phép kiểm soát, dùng credential thử nghiệm.

```bash
# Không có token: xem status và WWW-Authenticate.
curl --http1.1 -i \
  https://api.example.test/v1/orders/812

# Gửi token từ biến môi trường thử nghiệm.
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json, application/problem+json' \
  https://api.example.test/v1/orders/812

# Cùng token nhưng request PATCH có thể đòi quyền cao hơn.
curl --http1.1 -i -X PATCH \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{"note":"Giao buổi chiều"}' \
  https://api.example.test/v1/orders/812

# Chỉ in HTTP status; body vẫn được nhận rồi bỏ trên hệ Unix.
curl --http1.1 -sS -o /dev/null \
  -w 'HTTP=%{http_code}\n' \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812

# Xem HEAD: không có content body, có thể vẫn cần authentication.
curl --http1.1 -I \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812
```

Khi xem kết quả:

- Không có token: có thể nhận `401` và challenge Bearer.
- Token hết hạn/sai audience: có thể nhận `401` với `invalid_token`.
- Token hợp lệ nhưng thiếu scope: có thể nhận `403` với `insufficient_scope`.
- Token có scope nhưng object khác tenant: API có thể trả `403` hoặc `404` theo disclosure policy.
- Token đúng và đủ quyền: request có thể nhận `2xx`, tùy method và kết quả nghiệp vụ.
- Timeout hoặc TLS error: cURL có thể thất bại mà **không nhận HTTP status**, không tự coi là token sai.

**Lưu ý:** `-v` hoặc trace của cURL có thể làm lộ Authorization header, nên không chia sẻ log thô. Đừng đặt token thật trong shell command được lưu lịch sử. Cú pháp `$ACCESS_TOKEN` và `/dev/null` là kiểu Unix; trên Windows PowerShell cần dùng cú pháp biến môi trường/đường dẫn tương ứng.

### 13.1. Tại sao không dùng query string?

Tránh:

```http
GET /v1/orders/812?access_token=<ACCESS_TOKEN> HTTP/1.1
Host: api.example.test

```

Token trong URL có thể bị ghi ở nhiều lớp log/cache/lịch sử hoặc chia sẻ khi copy link. Đây không phải giải pháp tương đương an toàn với Authorization header. RFC 6750 có mô tả phương thức này với cảnh báo nghiêm ngặt, nhưng **không nên dùng trong thiết kế API thông thường**.

## 14. Các sai lầm dễ gặp

| Nhầm lẫn/sai lầm | Vì sao sai hoặc nguy hiểm | Hướng sửa |
|---|---|---|
| Có `Authorization: Bearer` là đã được phép | Header chỉ mang credential, có thể sai/hết hạn | Verify token rồi kiểm tra quyền |
| Mọi Bearer token đều là JWT | Nhiều token opaque | Xử lý theo profile/issuer contract |
| Decode JWT là verify JWT | Payload chưa được xác minh | Kiểm tra signature/issuer/audience/expiry/type |
| Access token là ID token của OIDC | Khác mục đích và audience | Dùng đúng token cho API |
| Scope `orders:read` cho xem mọi order | Scope chưa kiểm tra owner/tenant | Object-level authorization |
| Chỉ kiểm tra chữ ký mà bỏ audience | Token API khác có thể được chấp nhận | Resource server kiểm tra audience |
| Token chưa hết hạn tức chưa bị thu hồi | Có thể bị revoke/disable | Thiết kế lifecycle/revocation policy |
| Gửi refresh token tới business API | Sai vai trò token | Refresh tại authorization server theo protocol |
| Gửi token trong query URL | Dễ rò qua logs/history/analytics | Dùng Authorization header |
| Gửi cùng token ở query và header | Mơ hồ và sai cách dùng Bearer | Một phương thức đúng contract |
| Giả định token trong localStorage an toàn trước XSS | Script trong origin có thể đọc | Xem threat model, BFF/cookie/memory và chống XSS |
| Dùng CORS như kiểm tra quyền | Client ngoài browser không bị CORS giới hạn | AuthN/AuthZ ở server |
| Tin identity headers từ client | Header có thể giả mạo | Gateway strip/overwrite; origin kiểm tra trust |
| Auto-forward Authorization qua redirect khác host | Rò token sang bên lạ | Kiểm tra Location/origin, cấu hình redirect |
| Cache response riêng tư như public | Rò dữ liệu giữa người dùng | Cache-Control, cache key và policy đúng |
| Lỗi `401` mà thiếu WWW-Authenticate | Trái semantics của HTTP authentication framework | Trả challenge phù hợp |
| Coi mọi `403` là phải đăng nhập lại | Có thể thiếu permission, không thiếu identity | Phân biệt authorization với authentication |
| Coi `504` sau POST là chưa xử lý | Origin có thể đã thực hiện | Idempotency/tra trạng thái |
| Retry vô hạn sau `401`/`429` | Dễ tăng tải, không sửa nguyên nhân | Retry có điều kiện, giới hạn và backoff |

## 15. Bài tập tự kiểm tra

**Tình huống A — Không có access token**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

```

Hỏi: server yêu cầu gì? Vì sao chưa thể suy ra user không đủ quyền sửa order?

**Tình huống B — Token hết hạn**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Length: 0

```

Hỏi: nên xử lý ở lớp authentication hay tự gửi lại y nguyên vô hạn?

**Tình huống C — Token đúng nhưng thiếu scope**

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Content-Length: 0

```

Hỏi: có phải lỗi cú pháp Authorization hay policy quyền không đủ?

**Tình huống D — Audience không đúng**

```text
JWT có signature hợp lệ, chưa hết hạn, scope=orders:read.
aud=payments-api.
Request tới orders-api: GET /v1/orders/812.
```

Hỏi: orders-api có thể tin token vì signature hợp lệ không?

**Tình huống E — Scope hợp lệ nhưng order thuộc tenant khác**

```text
Alice có access token hợp lệ với orders:read.
GET /v1/orders/812 thuộc tenant shop-a -> 200.
GET /v1/orders/913 thuộc tenant shop-b -> server trả 200 chứa thông tin Bob.
```

Hỏi: bước nào đã thất bại? Token có cần giả mạo để lộ dữ liệu không?

**Tình huống F — Token bị đặt trong URL**

```http
GET /v1/orders/812?access_token=TOKEN_TEST HTTP/1.1
Host: api.example.test

```

Hỏi: vì sao đây là một rủi ro bảo mật, dù request chạy qua HTTPS?

**Tình huống G — POST thanh toán bị timeout**

```text
Client gửi POST /v1/payments với Bearer token hợp lệ.
Gateway trả 504 sau khi forward request tới origin.
```

Hỏi: có thể kết luận payment chưa xảy ra không? Token có vai trò gì khi retry?

**Tình huống H — Preflight thành công**

```text
Browser gửi OPTIONS có Access-Control-Request-Headers: authorization.
Gateway trả 204 và Access-Control-Allow-Headers: Authorization.
```

Hỏi: đã chứng minh request GET tiếp theo được phép đọc order chưa?

**Tình huống I — Client có một OIDC ID token**

```text
App đăng nhập OIDC, nhận ID token có aud là client ứng dụng.
App gửi ID token bằng Authorization: Bearer tới API orders.
```

Hỏi: vì sao resource API không nên chấp nhận token đó như access token?

**Đáp án và giải thích:**

1. **A:** Đây là authentication challenge cho protected resource. Chưa có principal/token để quyết định quyền trên một order cụ thể.
2. **B:** `invalid_token` cho biết credential không được chấp nhận. Chỉ xin token mới bằng flow hợp lệ nếu hỗ trợ; giới hạn retry.
3. **C:** `403`/`insufficient_scope` mô tả quyền token không đủ theo contract. Không chỉ sửa cú pháp header hoặc gửi lại token cũ.
4. **D:** Không. Token sai audience phải bị từ chối dù signature đúng, vì không được cấp cho orders-api.
5. **E:** **Object-level authorization/BOLA** đã thất bại. Không cần giả mạo token nếu backend bỏ qua kiểm tra tenant/ownership.
6. **F:** URL dễ được ghi trong access logs, lịch sử, analytics và nơi khác; TLS không bảo vệ token sau khi URL đã được ghi lại. Ưu tiên Authorization header.
7. **G:** Không biết chắc payment đã thực hiện chưa. Bearer phục vụ xác thực/quyền; **idempotency key và tra trạng thái** giải quyết retry an toàn.
8. **H:** Không. CORS preflight chỉ là chính sách cross-origin, không phải quyết định AuthN/AuthZ của request GET.
9. **I:** ID token có mục đích/audience dành cho client xác thực đăng nhập, không mặc nhiên là access token cho orders-api.

## 16. Checklist khi sử dụng Bearer token

1. **Xác định protected resource và action:** method/URL, loại principal và policy được yêu cầu.
2. **Dùng đúng credential:** access token dành cho resource server, không dùng password Basic, ID token hoặc refresh token thay thế.
3. **Gửi theo đúng scheme:** `Authorization: Bearer <ACCESS_TOKEN>` trên kết nối bảo mật, không đưa token vào query URL.
4. **Verify trước khi tin:** chữ ký/token state, issuer, audience, thời hạn, purpose/type và ràng buộc cần thiết.
5. **Không tin JWT chỉ vì đọc được JSON:** claims chưa verify không phải nguồn quyền đáng tin.
6. **Đánh giá scope và object policy:** tenant, owner, trạng thái, permission theo action và field.
7. **Chọn đúng status:** `401` kèm `WWW-Authenticate`, `403` khi thiếu quyền, `404` khi cần che giấu resource.
8. **Đọc challenge đúng cơ chế:** `invalid_token` khác `insufficient_scope`; không parse bằng cách tách dấu phẩy tùy ý.
9. **Giới hạn vòng đời token:** lifetime, refresh/revocation, lưu trữ bí mật, least privilege, audience restriction.
10. **Bảo vệ token khỏi rò rỉ:** TLS verification, không ghi Authorization trong log, không hard-code, chống XSS và các nguy cơ của client.
11. **Giữ trust boundary qua gateway/proxy:** xóa/ghi đè identity headers tự khai; tách origin Authorization khỏi Proxy-Authorization.
12. **Kiểm soát redirect:** không gửi token sang origin mới hoặc hạ cấp HTTPS một cách mù quáng.
13. **Thiết kế cache đúng:** response dữ liệu riêng không được phục vụ sai người dùng; tuân thủ cache directives và rules cho Authorization.
14. **Hiểu CORS/preflight:** cross-origin policy không thay thế kiểm tra quyền resource.
15. **Phân biệt HTTP failure với transport failure:** timeout/TLS error có thể chưa có status; 502/504 không chứng minh token sai.
16. **Retry có giới hạn và an toàn:** token mới theo flow được phép, Retry-After khi phù hợp, idempotency cho request ghi.
17. **Xử lý body hợp lệ:** `HEAD`/`204`/`304` không có content, error body có thể là JSON/HTML/rỗng; giải phóng response stream đúng cách.
18. **Viết test phân quyền:** token thiếu/sai/hết hạn/sai audience, scope thiếu, cùng token khác tenant/object, gateway/redirect/cache và token bị thu hồi.

**Kết luận:** Bearer token là **credential được trình bày bằng quyền sở hữu token**, thường qua `Authorization: Bearer ...` theo RFC 6750. Token hợp lệ không cấp quyền vô hạn: resource server phải kiểm tra **issuer, audience, thời hạn, scope và chính sách của tài nguyên**. Quyết định cuối cùng phụ thuộc vào **chủ thể + hành động + object + tenant + ngữ cảnh**, còn HTTP status/challenge thông báo kết quả cho client. Bảo vệ token trên TLS, trong lưu trữ/log, qua gateway, cache và redirect là thiết yếu vì **ai chiếm được một Bearer token có thể sử dụng quyền trong phạm vi token đó**.
