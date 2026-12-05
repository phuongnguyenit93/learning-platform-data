# Audience và scope của opaque access token trong OAuth 2.0

## Mục tiêu bài học

Sau khi hoàn thành bài **“Audience và scope”** thuộc chương **Audience**, bạn có thể:

- Phân biệt **audience** (tài nguyên/API nào được phép nhận token) và **scope** (những hành động nào được token cho phép yêu cầu), không đánh đồng hai loại ràng buộc.
- Giải thích vì sao một **opaque access token** có thể đang `active: true` nhưng vẫn phải bị **Resource Server (RS)** từ chối do sai audience hoặc thiếu scope.
- Mô tả cách **Authorization Server (AS)** chọn audience và scope khi cấp token; cách Client yêu cầu resource theo **RFC 8707** và cách RS nhận metadata qua **RFC 7662 Token Introspection**.
- Thiết kế ma trận **API → audience → endpoint → scope → quyền nghiệp vụ** theo nguyên tắc ít quyền nhất.
- Xác minh scope-token **chính xác từng tên và phân biệt chữ hoa/chữ thường**; nhận biết nguy cơ dùng token của API A tại API B (*cross-resource token substitution*).
- Xử lý trường hợp **một token có nhiều audience**, kiến trúc gateway, service-to-service và yêu cầu quyền theo tenant/đối tượng.
- Phân biệt các kết quả **401 invalid_token**, **403 insufficient_scope** và **503 khi không xác minh được**, đồng thời kiểm soát cache, thời hạn và thu hồi quyền.

## 1. Cần cả audience lẫn scope để bảo vệ API

Giả sử có một ứng dụng **shopping-web** gọi ba API:

| Resource Server | Chức năng | Ví dụ scope |
|---|---|---|
| **orders-api** | Đọc, tạo và hủy đơn hàng. | `orders:read`, `orders:create`, `orders:cancel` |
| **payments-api** | Xem thanh toán và hoàn tiền. | `payments:read`, `payments:refund` |
| **inventory-api** | Tra cứu và điều chỉnh hàng tồn kho. | `inventory:read`, `inventory:adjust` |

Ứng dụng chỉ cần xem đơn hàng thì không nên nhận quyền hoàn tiền hay điều chỉnh kho. Đồng thời, token được cấp cho **orders-api** không nên được chấp nhận tại **payments-api**, ngay cả khi cả hai API cùng tin một AS.

Hai trường thông tin có nhiệm vụ khác nhau:

- **Audience (đối tượng nhận token):** “**Token này dành cho tài nguyên hoặc dịch vụ nào?**”
- **Scope (phạm vi quyền):** “**Đối với tài nguyên phù hợp, token được yêu cầu những thao tác nào?**”

Ví dụ phản hồi introspection minh họa:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

Token trên được AS xem là đang hoạt động, dành cho **orders-api**, với quyền đọc đơn hàng. Nó **không được phép** dùng cho `POST /payments/refunds`, cũng không đủ quyền `orders:cancel` để hủy đơn hàng.

**Audience không thay thế scope, scope không thay thế audience và cả hai không thay thế phân quyền trên từng đối tượng dữ liệu.**

### Bốn phép kiểm tra độc lập

Một quyết định truy cập có thể được mô hình hóa như sau:

~~~text
ALLOW(request) =
    token_is_trusted_and_active
    AND token_time_and_sender_constraints_are_valid
    AND token_audience_matches_receiving_resource_server
    AND token_scopes_satisfy_endpoint_policy
    AND principal_is_allowed_on_requested_resource
~~~

Đây là biểu thức chính sách minh họa, không phải một thuật toán cố định trong RFC. Với API nhạy cảm, còn có thể cần điều kiện tenant, giao dịch, hạn mức, phiên, mức xác thực hoặc bằng chứng ràng buộc bên gửi.

## 2. Audience là gì?

**Audience** mô tả **đích sử dụng dự kiến** của access token: các Resource Server hoặc tài nguyên mà token được phép trình tới. Nó giúp RS tránh nhận một token vốn được cấp cho hệ thống khác.

Một số cách đặt định danh audience theo hợp đồng hệ thống:

~~~text
orders-api
https://api.example.test/orders
https://resource.example.test/catalog
urn:example:resource:payments
~~~

Không có quy tắc chung rằng audience **bắt buộc** luôn là hostname, đường dẫn API hay một tên logic. AS và RS phải thỏa thuận về định danh **ổn định, không mơ hồ** và cách đối chiếu.

### 2.1. Audience không phải URL mà Client tùy ý chọn

Client có thể gọi:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_7Kp8sQ2mN4vX9tA5
~~~

**Host và path của request không tự thay đổi audience đã được AS cấp.** Nếu opaque token này được cấp cho **payments-api**, việc gửi nó tới `/orders/123` không biến nó thành token dành cho orders-api.

RS cần đối chiếu audience lấy từ **nguồn tin cậy** với audience **được cấu hình cho chính nó**, thay vì tin vào `X-Audience`, query parameter hay thông tin do Client tự khai.

### 2.2. Phân biệt audience, issuer và client_id

| Thuộc tính | Trả lời câu hỏi | Ví dụ | Không được suy ra |
|---|---|---|---|
| **Issuer / AS** | Ai phát hành hoặc quản lý token? | `https://auth.example.test` | Mọi API tin cùng AS đều được nhận token. |
| **Audience (`aud`)** | Token dành cho tài nguyên nào? | `orders-api` | Token có đủ scope cho mọi endpoint tại API. |
| **Client ID (`client_id`)** | Ứng dụng nào được cấp token? | `shopping-web` | Client có quyền thao tác mọi dữ liệu của API. |
| **Scope (`scope`)** | Token được cấp phạm vi thao tác nào? | `orders:read` | Token đúng audience hoặc còn active. |
| **Subject (`sub`)** | Chủ thể liên quan theo loại grant/profile nào? | `user-42` | Chủ thể sở hữu tất cả đơn hàng. |

Đặc biệt, **issuer trùng không có nghĩa audience trùng**. Đó là lý do RS phải chống tình huống *token substitution*: lấy token hợp lệ cho dịch vụ A rồi thử sử dụng ở dịch vụ B.

## 3. Scope là gì?

Theo [RFC 6749, mục 3.3](https://www.rfc-editor.org/rfc/rfc6749#section-3.3), scope là danh sách các **scope-token** cách nhau bằng dấu cách ASCII; **mỗi token phân biệt chữ hoa/chữ thường**. AS định nghĩa tên scope và ý nghĩa quyền ứng với hệ thống.

Ví dụ:

~~~text
scope = "orders:read orders:create"
~~~

Đây là **hai** scope riêng:

~~~text
orders:read
orders:create
~~~

Không có “bộ scope OAuth chung” bắt buộc cho mọi ứng dụng. Các tên `orders:read`, `payments:refund`, `inventory:adjust` là **quy ước minh họa của từng API**.

### 3.1. Scope mô tả hành động, không mô tả sở hữu đối tượng

Ví dụ user-42 có token `orders:read` và gọi:

~~~text
GET /orders/123
~~~

Ngay cả khi token còn active và đúng audience, **orders-api vẫn phải kiểm tra user-42 có quyền xem đơn hàng 123 không**. Nếu đơn đó thuộc user-99 và chưa được chia sẻ hợp lệ, RS phải từ chối.

Vì vậy:

- Scope ở cấp API: **được phép thử thao tác đọc đơn**.
- Quyền nghiệp vụ: **được đọc đơn nào**, thuộc tenant nào, ở trạng thái nào.
- Scope không tự động thay thế ACL, ABAC, RBAC, quy tắc chủ sở hữu hoặc kiểm tra đối tượng.

### 3.2. Scope không có phân cấp ngầm định

| Scope được cấp | Scope endpoint yêu cầu | Kết quả nếu so khớp chính xác |
|---|---|---|
| `orders:read` | `orders:read` | Đạt. |
| `orders:write` | `orders:read` | **Không mặc định đạt**. |
| `orders:read:any` | `orders:read` | Không đạt nếu không có policy ánh xạ riêng. |
| `Orders:Read` | `orders:read` | Không đạt vì khác chữ hoa/chữ thường. |
| `orders:*` | `orders:cancel` | Không mặc định đạt: OAuth không quy định wildcard. |
| `payments:read` | `orders:read` | Không đạt. |

Nếu tổ chức muốn `orders:admin` có thể thay thế `orders:read`, hãy cấu hình **quan hệ quyền tường minh**, ví dụ `has("orders:read") OR has("orders:admin")`, và quản lý ai được cấp quyền admin. Không suy ra quyền từ tiền tố/hậu tố tên scope.

## 4. Ma trận audience × scope: hiểu hai chiều kiểm soát

Một token có thể **đúng audience nhưng sai scope**, hoặc **đúng scope theo tên nhưng sai audience**. Hai trường hợp đều phải bị chặn.

Giả sử `GET /orders/123` yêu cầu audience `orders-api` và scope `orders:read`.

| Audience token | Scope token | Token active? | Kết luận về audience và scope |
|---|---|---|---|
| `orders-api` | `orders:read` | Có | Đạt **hai ràng buộc**, còn kiểm tra quyền đối tượng. |
| `orders-api` | `orders:cancel` | Có | **Thiếu scope `orders:read`**. |
| `payments-api` | `orders:read` | Có | **Sai audience**, dù tên scope có vẻ đúng. |
| `payments-api` | `payments:read` | Có | Sai cả audience lẫn scope. |
| `orders-api` | `orders:read` | **Không** | Token inactive; mọi scope/audience không còn giúp được. |
| Không có thông tin audience tin cậy | `orders:read` | Có | Không đủ bằng chứng ràng buộc audience nếu policy bắt buộc. |
| `orders-api` | Không có scope được xác minh | Có | Không đủ bằng chứng scope cho endpoint yêu cầu `orders:read`. |

**Tính chất quan trọng:** Audience và scope là hai phép kiểm tra **AND**. Nếu một điều kiện không đạt, không được sử dụng điều kiện còn lại để bù trừ.

~~~mermaid
flowchart TD
    A["RS nhận Bearer access token"] --> B["Introspection hoặc cache còn hạn"]
    B --> C{"Kết quả tin cậy?"}
    C -->|"Không"| X["Không cấp quyền<br/>Lỗi phụ thuộc, ví dụ 503"]
    C -->|"Có"| D{"active === true?"}
    D -->|"Không"| E["401 invalid_token"]
    D -->|"Có"| F{"Token dành cho<br/>RS hiện tại?"}
    F -->|"Không"| E
    F -->|"Có"| G{"Thời hạn và binding hợp lệ?"}
    G -->|"Không"| E
    G -->|"Có"| H{"Scope đáp ứng<br/>policy endpoint?"}
    H -->|"Không"| I["403 insufficient_scope"]
    H -->|"Có"| J{"Chủ thể đủ quyền<br/>trên tài nguyên?"}
    J -->|"Không"| K["403/404 theo policy"]
    J -->|"Có"| L["Xử lý request"]
~~~

## 5. Authorization Server cấp audience và scope như thế nào?

Ở thời điểm xin token, Client có thể **yêu cầu** phạm vi hành động và resource đích; AS mới là bên **quyết định cấp** quyền dựa vào grant, cấu hình Client, chủ thể và chính sách tổ chức.

### 5.1. Client yêu cầu scope

Ví dụ một confidential client gửi yêu cầu theo client credentials grant:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-authentication>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=orders%3Aread
~~~

Trong đó `scope=orders:read` chỉ là **đề nghị**. AS phải kiểm tra Client có quyền xin scope này hay không.

### 5.2. Client chỉ định resource theo RFC 8707

[RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707) định nghĩa tham số **`resource`** để yêu cầu token cho tài nguyên đích khi AS hỗ trợ.

Ví dụ:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-authentication>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

Ý nghĩa:

- `grant_type`: luồng cấp quyền đang sử dụng.
- `scope`: quyền thao tác Client **đề nghị**.
- `resource`: tài nguyên đích Client **đề nghị**, trong trường hợp này là URI orders-api.
- AS: xác thực Client, kiểm tra các ràng buộc và phát token theo **chính sách đã phê duyệt**.

**Không có quy tắc chung rằng cứ gửi `resource` là AS tự cấp đúng mọi quyền yêu cầu.** Resource Indicators không phải cơ chế bỏ qua đăng ký Client, phân quyền, consent hoặc chính sách scope.

Cũng không nên giả định mọi AS hỗ trợ tham số `resource`. Một số sản phẩm có cơ chế hoặc tham số audience riêng. Cần thống nhất hợp đồng AS–Client–RS; không âm thầm dùng một tham số tự đặt rồi coi đó là hành vi chuẩn.

### 5.3. Scope được cấp có thể hẹp hơn scope được xin

Client gửi:

~~~text
requestedScopes = "orders:read orders:cancel"
resource = "https://api.example.test/orders"
~~~

AS có thể chỉ cấp `orders:read` nếu Client không được phép hủy đơn:

~~~json
{
  "access_token": "opq_6Rk2mQ9xT4zN8sP1",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

Token response **không nhất thiết phải có trường `aud`**. AS có thể gắn audience vào trạng thái token và chỉ trả lại trong introspection nếu được phép. Theo RFC 6749, nếu scope cấp khác scope xin, AS phải thông báo scope được cấp trong token response.

**Client không được dựa vào scope đã xin để giả định token có đầy đủ quyền.** Tương tự, Resource Server không được tin bản sao `requestedScopes` Client chuyển tiếp trong API request.

### 5.4. Một token có thể được dùng ở nhiều resource không?

Trong một số mô hình, AS cho phép một token có **nhiều audience**. RFC 8707 có thể cho phép Client chỉ định nhiều resource theo quy tắc giao thức và chính sách AS. Nhưng đây không nên là lựa chọn mặc định:

- Mở rộng audience nghĩa là **nhiều RS có thể chấp nhận cùng một Bearer credential**.
- Khi token bị lộ, phạm vi phát lại có thể rộng hơn.
- Các scope có thể **không có cùng ý nghĩa trên mọi resource**; cần hợp đồng rõ ràng cho từng RS.
- AS phải kiểm tra Client có quyền đối với **mọi resource** được yêu cầu.
- Mỗi RS vẫn phải xác minh audience, scope, thời hạn và quyền nghiệp vụ của **chính API đó**.

Khi các API có mức nhạy cảm khác nhau như orders-api và payments-api, **token riêng theo resource** thường đơn giản hơn để đạt least privilege.

## 6. Resource Server thấy audience và scope ở đâu với opaque token?

**Opaque access token** là giá trị mà RS không được suy luận quyền từ hình thức chuỗi. Nó thường là token handle do AS cấp, gắn với trạng thái và metadata phía máy chủ.

Client gửi:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_6Rk2mQ9xT4zN8sP1
Accept: application/json
~~~

RS thường dùng **RFC 7662 OAuth 2.0 Token Introspection**:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_6Rk2mQ9xT4zN8sP1&token_type_hint=access_token
~~~

Lưu ý:

- `token` là tham số bắt buộc, trong request thật phải được form-encode đúng.
- `token_type_hint` chỉ là gợi ý tùy chọn.
- RS xác thực/ủy quyền với AS theo cơ chế đã cấu hình; ví dụ dùng HTTP Basic, không phải phương thức duy nhất.
- Kết nối phải dùng TLS, RS xác minh máy chủ AS, URL introspection lấy từ **cấu hình tin cậy**.
- Không đưa credential introspection hoặc Bearer token vào log, thông báo lỗi hay URL.

### 6.1. Phản hồi introspection minh họa

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

Theo RFC 7662:

- **`active`** là trường **bắt buộc**, có kiểu **Boolean**.
- **`scope`** là trường **tùy chọn**, nếu có thì biểu diễn bằng **chuỗi** các scope phân cách bằng dấu cách.
- **`aud`** là metadata **tùy chọn** nhận diện các audience dự kiến của token; định dạng/giá trị cần theo hợp đồng AS/RS và semantics trong RFC.
- **`iss`, `client_id`, `sub`, `exp`** là metadata tùy chọn.
- **`active: true`** chỉ là trạng thái token, không phải phán quyết `ALLOW` cho request API.

Nếu token không được công nhận, hết hạn, bị thu hồi hoặc AS không tiết lộ trạng thái cho bên hỏi, phản hồi hợp lệ có thể là:

~~~json
{"active": false}
~~~

**HTTP 200 của introspection không có nghĩa token được dùng API.** RS phải kiểm tra `active` đúng kiểu và tiếp tục đối chiếu audience/scope.

### 6.2. Khi introspection không trả audience hoặc scope

RFC 7662 **không bắt buộc** AS trả `aud` hoặc `scope`. Một RS cần các ràng buộc đó có ba hướng thiết kế:

1. **Thỏa thuận metadata bắt buộc với AS**: AS trả `aud` và `scope` tin cậy cho các token/RS phù hợp.
2. **Sử dụng ràng buộc tin cậy khác được cấu hình trước**: ví dụ một endpoint introspection dành riêng cho resource trong một kiến trúc xác minh có chứng minh audience rõ ràng.
3. **Từ chối request** nếu không có đủ bằng chứng cần thiết.

**Không tự mặc định thiếu `aud` nghĩa là mọi RS được phép nhận, hoặc thiếu `scope` nghĩa là mọi thao tác được phép.**

### 6.3. AS có thể trả `active: false` khi RS không đúng đối tượng

Để tránh tiết lộ thông tin nhạy cảm, một AS có thể trả `active: false` cho token mà RS hiện tại không được phép biết hoặc tra cứu. Vì thế, token được chấp nhận tại orders-api có thể bị AS biểu diễn là inactive khi payments-api hỏi, tùy cấu hình.

RS không nên dựa vào việc AS **luôn trả `aud` đầy đủ cho mọi bên hỏi**. Quy tắc an toàn là: chỉ cấp quyền khi có **bằng chứng hợp lệ rằng token dành cho RS hiện tại**.

## 7. Luồng xác minh end-to-end cho hai API

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client (shopping-web)
    participant AS as Authorization Server
    participant O as Resource Server (orders-api)
    participant P as Resource Server (payments-api)

    C->>AS: Xin token cho orders resource + orders:read
    AS->>AS: Kiểm tra quyền, cấp token audience orders-api
    AS-->>C: Opaque Token O
    C->>O: GET /orders/123 + Bearer Token O
    O->>AS: POST /introspect + RS authentication
    AS-->>O: active: true, aud: orders-api, scope: orders:read
    O->>O: Kiểm tra active, aud, scope, quyền đơn 123
    O-->>C: 200 nếu đủ điều kiện
    C->>P: GET /payments/456 + Bearer Token O
    P->>AS: Introspection của Token O
    AS-->>P: Metadata có giới hạn hoặc active: false
    P->>P: Không có audience/ủy quyền hợp lệ cho payments-api
    P-->>C: Từ chối request
~~~

**Token O không trở thành token của payments-api chỉ vì Client mang nó sang API đó.** Ngay cả nếu AS vẫn trả `active: true` cho payments-api, RS này phải tự kiểm tra `aud` và từ chối do sai audience.

Đối với một request hợp lệ, RS chỉ cho phép xử lý sau khi vượt qua cả: **token active → đúng audience → đủ scope → đúng quyền đối tượng**.

## 8. Thiết kế ma trận audience → API → endpoint → scope

Một thiết kế tốt bắt đầu từ **Resource Server sở hữu dữ liệu** và **hành vi nghiệp vụ**, không bắt đầu từ việc Client muốn dùng một token cho tất cả API.

### 8.1. Danh mục audience

| Audience trong hợp đồng AS–RS | Resource Server | Mức độ rủi ro gợi ý |
|---|---|---|
| `orders-api` | API xử lý đơn hàng. | Trung bình, một số thao tác nhạy cảm. |
| `payments-api` | API xử lý thanh toán. | Cao với charge/refund. |
| `inventory-api` | API quản lý tồn kho. | Trung bình/cao với điều chỉnh số lượng. |

Đây là **ví dụ phân loại**, không phải phân hạng chuẩn của OAuth. Định danh audience phải được thỏa thuận và đối chiếu một cách xác định, tránh so khớp gần đúng theo chuỗi con.

### 8.2. Ma trận scope theo endpoint

| Resource Server | Endpoint | Scope bắt buộc | Kiểm tra nghiệp vụ sau scope |
|---|---|---|---|
| orders-api | `GET /orders/{id}` | `orders:read` | Được xem đơn cụ thể. |
| orders-api | `POST /orders` | `orders:create` | Được đặt hàng trong tenant và hạn mức. |
| orders-api | `POST /orders/{id}/cancel` | `orders:cancel` | Được hủy và trạng thái đơn cho phép. |
| payments-api | `GET /payments/{id}` | `payments:read` | Được xem thanh toán cụ thể. |
| payments-api | `POST /payments/{id}/refunds` | `payments:refund` | Có quyền hoàn tiền, hạn mức và phê duyệt. |
| inventory-api | `GET /stocks/{sku}` | `inventory:read` | Được xem kho/tenant tương ứng. |
| inventory-api | `PATCH /stocks/{sku}` | `inventory:adjust` | Được điều chỉnh kho và giá trị thay đổi hợp lệ. |

Đây là danh mục giả định cho bài học. Tại hệ thống thật, các nhóm sở hữu API cần quản lý danh mục scope, chính sách cấp quyền ở AS, cách gateway và RS kiểm tra, cùng quy trình thay đổi quyền.

### 8.3. Khi endpoint cần nhiều scope

Một endpoint báo cáo có thể cần **cả hai** quyền:

~~~text
GET /orders/export
requiredAll = ["orders:read", "reports:export"]
~~~

Trong khi một endpoint khác cho phép một trong hai cách cấp quyền:

~~~text
GET /orders/{id}
requiredAny = ["orders:read", "orders:read:all"]
~~~

Các quan hệ **AND/OR phải khai báo rõ**. Không tự suy ra `orders:read:all` chứa `orders:read` hoặc `orders:admin` có mọi quyền nếu policy không định nghĩa điều đó.

## 9. So khớp audience và scope trong code

Một số lỗi phổ biến là dùng `includes()` trên toàn bộ chuỗi scope hoặc so khớp audience theo tiền tố.

### 9.1. Không kiểm tra scope bằng substring

Ví dụ nguy hiểm:

~~~javascript
const scope = "orders:read:any";
if (scope.includes("orders:read")) {
  // SAI: "orders:read" không hề là scope-token được cấp.
}
~~~

Theo RFC 6749, scope-token phân biệt chữ hoa/chữ thường. Cần parse chuỗi scope thành **tập các token**, sau đó so khớp **exact match**.

### 9.2. Không kiểm tra audience bằng substring

Ví dụ nguy hiểm:

~~~text
Expected audience = orders-api
Token audience    = orders-api-test

if tokenAudience startsWith "orders-api":
    allow  // SAI: audience của môi trường test không phải production.
~~~

Nên dùng **định danh audience chính xác** hoặc một ánh xạ tin cậy đã khai báo giữa URI và tên logic; không chấp nhận tên trông tương tự.

### 9.3. Mã TypeScript tham khảo

Đoạn mã dưới đây chỉ xử lý metadata **đã được nhận từ AS tin cậy và xác minh schema introspection**; nó không thực hiện HTTP introspection hay xử lý tất cả trường hợp production:

~~~typescript
type Introspection = {
  active: boolean;
  scope?: string;
  aud?: string | string[];
  exp?: number;
  sub?: string;
  client_id?: string;
};

const SCOPE_TOKEN = /^[\x21\x23-\x5B\x5D-\x7E]+$/;

function parseScopeSet(raw: unknown): Set<string> {
  if (typeof raw !== "string") {
    throw new Error("scope_missing_or_not_string");
  }
  if (raw === "") return new Set();

  const parts = raw.split(" ");
  if (parts.some((s) => s === "" || !SCOPE_TOKEN.test(s))) {
    throw new Error("malformed_scope");
  }
  return new Set(parts); // Các tên scope phân biệt chữ hoa/thường.
}

function parseAudiences(raw: unknown): Set<string> {
  if (typeof raw === "string" && raw.length > 0) {
    return new Set([raw]);
  }
  if (Array.isArray(raw) &&
      raw.every((v) => typeof v === "string" && v.length > 0)) {
    return new Set(raw);
  }
  throw new Error("audience_missing_or_invalid");
}

function hasRequiredScopes(
  granted: ReadonlySet<string>,
  allOf: readonly string[],
  anyOf: readonly string[] = []
): boolean {
  return allOf.every((s) => granted.has(s)) &&
    (anyOf.length === 0 || anyOf.some((s) => granted.has(s)));
}

function validateForOrdersRead(meta: Introspection, nowSeconds: number) {
  if (meta.active !== true) return { allow: false, reason: "invalid_token" };

  const audiences = parseAudiences(meta.aud);
  if (!audiences.has("orders-api")) {
    return { allow: false, reason: "wrong_audience" };
  }

  if (meta.exp !== undefined && nowSeconds >= meta.exp) {
    return { allow: false, reason: "expired" };
  }

  const granted = parseScopeSet(meta.scope);
  if (!hasRequiredScopes(granted, ["orders:read"])) {
    return { allow: false, reason: "insufficient_scope" };
  }

  return { allow: true, reason: "scope_and_audience_ok" };
}
~~~

**Lưu ý về đoạn mã:**

- Hàm ném lỗi khi thiếu hoặc sai metadata. **Caller phải fail closed**, không bắt lỗi rồi mặc định `allow: true`.
- Tên audience `orders-api` là **định danh logic của hệ thống ví dụ**, cần ánh xạ thống nhất với AS.
- Parser chưa triển khai các kiểm tra về **issuer, `nbf`, ràng buộc bên gửi, giới hạn kích thước**, phân quyền dữ liệu và toàn bộ giao thức; đây là trách nhiệm của middleware xác minh đầy đủ.
- Dù `validateForOrdersRead()` trả `allow: true` trong ví dụ, nó chỉ đạt **điều kiện audience/scope/thời hạn**. Để phục vụ đơn hàng, RS vẫn phải kiểm tra chủ thể có quyền đọc đơn cụ thể.
- Không tin dữ liệu `meta` nếu nó đến từ header JSON do Client tự gửi, từ cache khác ngữ cảnh hoặc từ endpoint AS không xác thực.

## 10. Scope và audience trong kiến trúc gateway, microservices

### 10.1. Gateway không được cấp quyền vượt Resource Server

Một API gateway có thể xử lý xác thực trước backend:

~~~mermaid
flowchart LR
    C["Client"] -->|"Bearer token"| G["API Gateway"]
    G -->|"Đường đi orders"| O["orders-api"]
    G -->|"Đường đi payments"| P["payments-api"]
    G -->|"Introspection nếu được giao nhiệm vụ"| AS["Authorization Server"]
    O -->|"Xác minh tin cậy hoặc nhận context bảo vệ"| AS
    P -->|"Xác minh tin cậy hoặc nhận context bảo vệ"| AS
~~~

Hai mô hình có thể triển khai:

- **RS tự introspect:** gateway bảo vệ kết nối và chuyển token cho backend; mỗi RS kiểm tra audience, scope và quyền đối tượng.
- **Gateway introspect/xác minh:** gateway áp dụng chính sách phù hợp cho từng route rồi chuyển **ngữ cảnh đã xác minh** tới RS qua kênh tin cậy. RS chỉ tin metadata từ gateway có xác thực, không tin `X-Scopes` hay `X-User` do Client tự đặt.

Dù theo mô hình nào, không được chỉ kiểm tra audience của **gateway** rồi mặc định mọi backend phía sau đều được phép. Phải có hợp đồng audience **thực sự ràng buộc token với tài nguyên được bảo vệ**.

### 10.2. Service A gọi Service B: không forward tùy tiện

Xét chuỗi:

~~~text
shopping-web -> orders-api -> payments-api
~~~

Client có token audience `orders-api`, scope `orders:read`. **orders-api không nên chuyển tiếp nguyên Bearer token này sang payments-api** và mong payments-api chấp nhận. Token đó được cấp cho orders-api, không phải payments-api.

Các lựa chọn tùy nghiệp vụ:

1. **Client credentials:** nếu orders-api gọi payments-api theo quyền của chính workload, AS có thể cấp token riêng có audience `payments-api` và scope phù hợp.
2. **OAuth 2.0 Token Exchange (RFC 8693):** khi cần truyền ngữ cảnh ủy quyền đã được kiểm soát sang API khác, AS có thể hỗ trợ đổi token, xem xét Client, actor, chủ thể, resource và quyền để cấp token mới đúng đích.
3. **Mô hình ủy quyền riêng:** nếu cần phép toán nghiệp vụ đặc biệt, dùng một dịch vụ/policy tin cậy có kiểm tra danh tính và hành động theo hợp đồng chặt chẽ.

**Token exchange không được tự động nâng scope** và không phải AS nào cũng hỗ trợ. Những token mới phải được AS quyết định phạm vi và audience theo chính sách.

### 10.3. Tenant và đối tượng vẫn là giới hạn độc lập

Một token có:

~~~text
active = true
aud    = inventory-api
scope  = inventory:read
client = inventory-sync-A
~~~

không cho phép Client đọc mọi kho của tenant B nếu workload chỉ được phép đọc **tenant A**. RS phải dùng tenant context và thông tin phân quyền **đáng tin**, thay vì chỉ lấy tenant ID do Client đặt trong URL.

Phân quyền tại lớp dữ liệu cần nhất quán với scope/audience ở lớp API để tránh các lỗ hổng kiểu **Broken Object Level Authorization (BOLA)**.

## 11. Một token có nhiều audience: lợi ích và nguy cơ

Một token có thể được AS cấp cho nhiều RS, ví dụ minh họa:

~~~json
{
  "active": true,
  "aud": ["orders-api", "inventory-api"],
  "scope": "orders:read inventory:read"
}
~~~

Đây **không** tự có nghĩa `inventory:read` dùng được tại orders-api, hoặc mọi RS có cùng ý nghĩa cho mỗi tên scope. Mỗi RS cần **bảng chính sách của chính mình**.

| Khía cạnh | Token audience riêng | Token nhiều audience |
|---|---|---|
| Phạm vi nơi token được chấp nhận | Một RS hoặc resource đã quy định. | Nhiều RS đã được phê duyệt. |
| Kiểm soát lộ Bearer token | Phạm vi phát lại thường hẹp hơn. | Phạm vi phát lại có thể rộng hơn. |
| Quản lý scope | Dễ gắn scope với một API. | Cần xác định rõ scope nào áp dụng cho mỗi resource. |
| Quản lý Client | Nhiều token, phải cache đúng theo resource. | Ít token hơn nhưng cần kiểm soát quyền tổng hợp. |
| Thu hồi có chọn lọc | Dễ tách phạm vi theo API nếu AS hỗ trợ. | Thu hồi toàn token có thể ảnh hưởng nhiều API. |
| Cấu hình RS | Đối chiếu audience đơn giản. | Mỗi RS phải thực thi chính sách resource-specific đầy đủ. |

**Khuyến nghị thiết kế:** Đối với API có rủi ro/owner khác nhau, ưu tiên access token có audience hẹp và scope tối thiểu. Chỉ dùng multi-audience khi nhu cầu thực sự rõ, AS kiểm tra quyền theo từng resource và RS áp dụng giới hạn nhất quán.

### Không suy đoán scope theo audience

Nếu AS cấp token multi-audience nhưng không nói scope nào dành cho API nào, đừng tự chế quy tắc “mỗi scope bắt đầu bằng tên API là đủ” cho trường hợp có thể xảy ra xung đột. Hợp đồng AS/RS cần quy định:

- Ý nghĩa chính xác của từng scope;
- Resource nào được phép chấp nhận scope đó;
- Cách thu hẹp, thu hồi hoặc điều chỉnh scope;
- Cách RS nhận biết metadata đáng tin qua introspection;
- Quy tắc xử lý khi thiếu metadata hoặc có ambiguity.

## 12. Token active nhưng bị từ chối: lỗi HTTP và hành vi Client

Theo **RFC 6750 Bearer Token Usage**, nên phân biệt nguyên nhân thay vì trả cùng một lỗi cho mọi tình huống.

| Điều kiện tại RS | Phản hồi thường phù hợp | Client nên làm gì |
|---|---|---|
| Không có Bearer credential | **401** với Bearer challenge. | Lấy token qua grant phù hợp. |
| AS trả introspection `active: false` | **401 invalid_token**. | Ngừng dùng token cũ; xin token khác nếu được phép. |
| Token active nhưng **sai audience** | Thường **401 invalid_token** đối với RS hiện tại. | Xin token dành cho API đúng, không gửi token của API khác. |
| Token active, đúng audience nhưng **thiếu scope** | **403 insufficient_scope**. | Cần quyền bổ sung qua quy trình; refresh với cùng scope không tự khắc phục. |
| Token đủ audience/scope nhưng không có quyền với dữ liệu | **403/404** theo chính sách. | Không thử đổi ID hoặc đoán quyền. |
| Introspection timeout/HTTP 5xx/schema sai | Có thể **503**, lỗi phụ thuộc. | Retry có giới hạn/backoff; không mặc định token đã bị thu hồi. |
| AS từ chối credential introspection của RS | Lỗi cấu hình/phụ thuộc, không phải trạng thái token. | RS/nhóm vận hành khắc phục; không bắt Client đăng nhập lại hàng loạt. |

Ví dụ token sai audience hoặc không được chấp nhận:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Ví dụ đủ audience nhưng thiếu scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

Ví dụ lỗi introspection:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"temporarily_unavailable"}
~~~

JSON 503 là **quy ước minh họa của API**, không phải body bắt buộc của RFC 7662. Không đưa token, Client secret, credential introspection, chi tiết issuer nội bộ nhạy cảm vào `error_description`, log hay response.

**Phân biệt quan trọng:** HTTP 401 **từ RS trả Client** khi token không được chấp nhận khác với HTTP 401 **từ AS trả RS** vì RS xác thực sai tại introspection endpoint.

## 13. Audience/scope thay đổi thế nào trong vòng đời token?

Một token có thể từng được cấp đúng audience/scope nhưng về sau mất hiệu lực do hết hạn, bị thu hồi hoặc thay đổi chính sách quyền.

### 13.1. Scope được cố định hay được tính lại?

Hai mô hình AS phổ biến:

| Mô hình | Điều AS có thể trả khi quyền thay đổi | Ý nghĩa với RS |
|---|---|---|
| **Scope snapshot lúc phát hành** | Scope đã cấp ban đầu vẫn gắn token đến khi hết hạn/thu hồi. | Nếu quyền bị gỡ, cần cơ chế revoke hoặc kiểm tra quyền hiện hành ở RS. |
| **Scope đánh giá lại khi introspection** | AS có thể trả scope hẹp hơn hoặc `active: false`. | RS nhận biết sau lần kiểm tra mới, tùy cache và đồng bộ AS. |

RFC 7662 **không bắt buộc mọi AS đều tính lại quyền nghiệp vụ tại mỗi introspection**. Vì vậy, không thể chỉ nói “dùng opaque token thì xóa scope lập tức có hiệu lực”. Phải xác định hợp đồng và đo độ trễ.

### 13.2. Audience thường là ràng buộc cấp token

Một token ban đầu có `aud=["orders-api"]` **không được Client sửa** để thêm `payments-api`. Muốn gọi API mới, Client thường phải xin token khác đúng resource; AS có thể áp dụng quyền của Client/chủ thể và từ chối nếu không được phép.

Nếu AS cho phép thay đổi metadata audience của một token đang hoạt động, đây là chính sách đặc biệt phải được thiết kế kỹ, kiểm soát cache/consistency và đảm bảo không làm mở rộng quyền ngoài ý muốn. Cách an toàn dễ kiểm toán là **cấp token mới** cho audience mới theo grant hợp lệ.

### 13.3. Thu hồi token và hiệu lực quan sát tại RS

AS có thể thu hồi token theo cơ chế của mình, ví dụ hỗ trợ **RFC 7009 Token Revocation**. Nhưng RS có thể đang cache introspection `active:true` và scope/audience cũ.

Ví dụ:

| Thời điểm | AS | RS |
|---|---|---|
| 10:00:00 | Token active, `orders:read`, đúng audience. | Introspect và cache metadata 30 giây. |
| 10:00:05 | AS thu hồi token. | Chưa thấy thay đổi vì cache còn hạn. |
| 10:00:10 | AS trả inactive nếu được hỏi lại. | Có thể vẫn chấp nhận theo cache đã phê duyệt. |
| 10:00:30 | Token inactive. | Cache hết hạn; hỏi lại và từ chối. |

Với mô hình này, **độ trễ nhìn thấy thu hồi** tại một RS có thể gần 25 giây kể từ khi AS thu hồi, cộng thêm trễ đồng bộ AS nếu có. Audience và scope đúng **không làm token bị thu hồi trở lại hợp lệ**.

## 14. Cache introspection phải bảo vệ cả audience lẫn scope

Introspection cache là đánh đổi giữa **độ trễ/tải AS** và **thời gian áp dụng trạng thái/quyền mới**. Nếu cache chỉ lưu `active=true` mà không lưu hoặc không kiểm tra audience/scope đúng ngữ cảnh, RS có thể cấp quyền nhầm.

### 14.1. Dữ liệu và khóa cache

Một cache an toàn cần gắn với:

- Token hoặc định danh dẫn xuất từ token dùng trong môi trường bảo vệ;
- **AS/issuer** thực sự có thẩm quyền;
- **Ngữ cảnh RS/audience** vì AS có thể tiết lộ metadata khác nhau cho từng RS;
- **Tenant và phạm vi xác thực introspection** nếu có thể ảnh hưởng kết quả;
- Thời điểm kiểm tra, TTL và metadata dùng cho quyết định.

Không để token thô xuất hiện trong cache key được log, trace hay dùng làm nhãn metric.

### 14.2. TTL không vượt quá thời hạn token

Nếu introspection trả `exp` đáng tin:

~~~text
remainingLifetime = max(0, exp - nowSeconds)
positiveCacheTTL = min(configuredMaxTTL, remainingLifetime)
~~~

Nếu không có `exp`, phải có TTL hữu hạn được thống nhất theo hợp đồng AS–RS. **Không cache `active:true` vô thời hạn** chỉ vì scope/audience không thay đổi.

Khi policy của RS đổi từ yêu cầu `orders:read` sang `orders:cancel`, **không dùng lại một quyết định `ALLOW` cache theo policy cũ**. Chỉ dùng metadata còn hạn rồi đánh giá theo policy mới, hoặc invalidate cache quyết định.

### 14.3. Khi AS không thể introspect

Nếu AS timeout, trả 5xx hoặc JSON sai schema:

- Không tự chuyển thành `active:false` hay `active:true`.
- Nếu có cache còn hạn, đúng ngữ cảnh và được chính sách cho phép dùng, RS có thể tiếp tục đánh giá audience, scope và quyền đối tượng.
- Nếu không có kết quả còn hạn/tin cậy, **fail closed**, có thể trả **503**.
- **Cache quá hạn** là ngoại lệ cần phê duyệt rủi ro riêng; nó có thể tiếp tục cho phép token đã bị thu hồi hoặc quyền đã bị gỡ.
- Dùng timeout hữu hạn, retry hạn chế/backoff, circuit breaker và giám sát AS để giảm tác động hạ tầng.

### 14.4. Cả AS và RS có thể có đồng bộ chậm

Trong hệ thống nhiều vùng, AS có nhiều replica và RS có nhiều instance. Một token đã bị thu hồi ở vùng A có thể còn được xác nhận active ở vùng B trong cửa sổ đồng bộ. TTL cache không phải nguồn trễ duy nhất.

Khi cam kết “thu hồi quyền trong tối đa N giây”, cần xét **AS state propagation, cache gateway, cache từng RS và đường xử lý request đã cho phép**. Dùng đo lường thực tế, không coi RFC introspection tự bảo đảm độ trễ bằng 0.

## 15. Checklist bảo mật khi thiết kế audience và scope

| Nguy cơ | Lỗi thiết kế | Biện pháp |
|---|---|---|
| **Token substitution** | RS chỉ kiểm tra `active`, không kiểm tra audience. | Bắt buộc đối chiếu audience với định danh RS tin cậy. |
| **Excessive privilege** | Token có scope `admin` chung hoặc mọi quyền. | Least privilege; phân tách scope theo API và hành động. |
| **Scope confusion** | Dùng `string.includes()`, so khớp tiền tố hoặc bỏ qua chữ hoa/thường. | Parse scope-token, exact match và policy tường minh. |
| **Audience confusion** | Dùng `startsWith()` hoặc cho phép audience thiếu. | So khớp định danh chính xác/ánh xạ đã duyệt; thiếu metadata thì từ chối nếu bắt buộc. |
| **Cross-tenant access** | Có scope đọc là đọc được mọi bản ghi. | Kiểm tra tenant/đối tượng và nguồn danh tính tin cậy. |
| **Token relay tới downstream** | Service A forward token audience A cho service B. | Xin token riêng hoặc token exchange có kiểm tra quyền. |
| **Gateway spoofing** | Backend tin `X-Scopes` do Client tự đưa. | Gateway–RS xác thực, chặn header giả mạo, kiểm tra policy backend. |
| **Bearer token leakage** | Token trong URL, log, tracing, analytics. | TLS, Authorization header, redaction và giới hạn truy cập. |
| **Revocation lag** | Cache `active:true` quá lâu. | TTL giới hạn, invalidate theo sự kiện, đo trễ nút chậm nhất. |
| **AS outage bypass** | Không introspect được thì cho qua. | Fail closed khi không có bằng chứng còn hạn. |
| **Overbroad multi-audience** | Một token có thể gọi API nhạy cảm khác. | Ưu tiên token riêng từng resource; kiểm soát AS và RS theo từng audience. |
| **Metadata inconsistency** | AS trả scope/audience khác hợp đồng. | Validate schema, version chính sách, cảnh báo và từ chối an toàn. |

## 16. Case study: shopping-web dùng hai opaque token

### Bối cảnh

Ứng dụng có hai chức năng:

1. Xem lịch sử đơn hàng tại **orders-api**.
2. Xem tình trạng thanh toán tại **payments-api**.

AS cấp hai opaque access token riêng:

| Token | Audience | Scope | Kết quả mong đợi |
|---|---|---|---|
| **Token O** | `orders-api` | `orders:read` | Gọi API đọc đơn hàng được phép. |
| **Token P** | `payments-api` | `payments:read` | Gọi API đọc thanh toán được phép. |

Client cache token theo **AS, Client, resource/audience, scope và ngữ cảnh liên quan**, không lấy Token O dùng cho payments-api vì cả hai cùng một issuer.

### Request A: đúng audience, đúng scope, đúng quyền đối tượng

~~~text
GET /orders/123
Bearer Token O

Introspection:
active = true
aud    = ["orders-api"]
scope  = "orders:read"
sub    = "user-42"

Đơn hàng 123 thuộc user-42
=> RS có thể trả 200 sau mọi kiểm tra.
~~~

### Request B: đúng audience nhưng thiếu scope

~~~text
POST /orders/123/cancel
Bearer Token O

Introspection:
active = true
aud    = ["orders-api"]
scope  = "orders:read"

Endpoint cần orders:cancel
=> 403 insufficient_scope.
~~~

### Request C: sai audience dù scope trông tương tự

~~~text
GET /payments/456
Bearer Token O

Token O chỉ dành cho orders-api.
=> payments-api từ chối (thường 401 invalid_token).
~~~

### Request D: đúng audience và scope nhưng sai đối tượng

~~~text
GET /payments/456
Bearer Token P

Introspection:
active = true
aud    = ["payments-api"]
scope  = "payments:read"
sub    = "user-42"

Thanh toán 456 thuộc user-99, không được chia sẻ.
=> 403/404 theo policy nghiệp vụ.
~~~

### Request E: không thể xác minh vì AS lỗi

~~~text
GET /orders/123
Bearer Token O

Introspection: timeout
Cache: không có kết quả còn hạn
=> Không cấp quyền, có thể trả 503.
~~~

Đây là **sự cố xác minh**, không phải bằng chứng Token O bị thu hồi. Client nên retry an toàn có giới hạn, tránh đồng loạt refresh token khi AS đang lỗi.

## 17. Ma trận kiểm thử cần có

| Kịch bản | Phán quyết kỳ vọng |
|---|---|
| Token active, đúng audience, đủ scope, đúng object | Cho phép request. |
| Token active, sai audience nhưng scope giống tên endpoint yêu cầu | Từ chối do audience. |
| Token active, đúng audience, thiếu scope | 403 insufficient_scope. |
| Token active, `scope="orders:read:any"`, cần `orders:read` | Không exact match; từ chối nếu không có policy thay thế. |
| Token active, `scope="Orders:Read"`, cần `orders:read` | Không khớp do case-sensitive. |
| Token active, audience `orders-api-test`, RS là `orders-api` | Không khớp, từ chối. |
| Token active, không có `aud` nhưng RS bắt buộc audience | Không mặc định cho qua; thiếu ràng buộc tin cậy. |
| Token active, không có `scope` nhưng endpoint cần scope | Không mặc định cho qua. |
| Introspection trả `active:false` | Từ chối token, thường 401. |
| Introspection HTTP 200 với `active:"true"` chuỗi | Phản hồi sai schema; không cấp quyền. |
| Token đúng audience/scope nhưng chủ thể không được truy cập object | Từ chối theo ACL/tenant. |
| Token multi-audience nhưng không có scope của RS hiện tại | Từ chối theo scope. |
| Gateway xác minh nhưng backend nhận header `X-Scopes` giả mạo | Không tin input Client; bảo vệ trust boundary. |
| Service A dùng token audience A gọi service B | B phải từ chối, trừ khi token thực sự có audience B hợp lệ. |
| AS thay đổi scope nhưng RS còn cache metadata cũ | Độ trễ nhận biết quyền bị gỡ nằm trong cam kết. |
| AS thu hồi token, RS cache active đã hết hạn | Introspect lại và từ chối; không tiếp tục dùng token. |
| AS timeout, cache không có/cũ quá TTL | Fail closed, lỗi phụ thuộc phù hợp. |
| AS timeout, cache còn hạn đúng ngữ cảnh | Chỉ xử lý theo dữ liệu cache được phê duyệt và các kiểm tra mới. |
| Audience được ánh xạ từ URI sang tên logic | Ánh xạ phải được cấu hình cố định/tin cậy, không do Client điều khiển. |
| Client yêu cầu scope vượt quyền đã đăng ký | AS từ chối hoặc thu hẹp theo chính sách, không tự cấp đủ mọi scope. |

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Có scope `orders:read` thì token chắc chắn dành cho orders-api.” | Vẫn phải **kiểm tra audience** từ metadata tin cậy. |
| “Token active tại API A thì chắc chắn active và hợp lệ ở API B.” | AS có thể hạn chế introspection theo RS; B cần ràng buộc audience riêng. |
| “Audience là danh sách quyền thao tác.” | Audience xác định **tài nguyên đích**; scope xác định **hành động được cấp**. |
| “Scope là danh sách URL mà token truy cập được.” | Scope là **định danh quyền** do hệ thống định nghĩa, không nhất thiết là URL. |
| “Cùng issuer nghĩa là cùng audience.” | Một AS có thể cấp token cho nhiều RS độc lập. |
| “Client gửi `resource` thì đã được cấp quyền đối với resource đó.” | AS vẫn phải xác thực và phê duyệt tài nguyên/scope. |
| “`aud` và `scope` luôn xuất hiện trong introspection.” | Theo RFC 7662, đây là **các trường tùy chọn**. |
| “`orders:write` luôn bao hàm `orders:read`.” | Không có phân cấp quyền mặc định; cần policy riêng. |
| “`scope.includes('read')` đủ kiểm tra quyền.” | Dễ cấp quyền sai do so khớp chuỗi con. |
| “Token audience orders-api có thể forward sang payments-api.” | Cần token dành cho B hoặc cơ chế trao đổi token đã được phép. |
| “Scope đúng nghĩa là được đọc mọi object.” | Cần phân quyền chủ thể/tenant/đối tượng. |
| “Thu hồi ở AS tức thì được mọi RS nhận biết.” | Cache, replica và thời gian đồng bộ có thể gây trễ. |
| “AS timeout nghĩa token không hợp lệ.” | Đó là lỗi không thể xác minh, cần fail closed và phản hồi phụ thuộc phù hợp. |
| “Chuyển sang JWT làm mất yêu cầu audience.” | JWT vẫn phải kiểm tra issuer, audience, scope, hạn và quyền nghiệp vụ. |

## 19. Câu hỏi tự kiểm tra

1. Hãy dùng hai câu ngắn để giải thích khác biệt giữa **audience** và **scope**.
2. Vì sao `scope=orders:read` không bảo đảm token được dùng tại `orders-api`?
3. `aud=["payments-api"]`, `scope="orders:read"`, `active:true`. `orders-api` phải quyết định thế nào?
4. `aud=["orders-api"]`, `scope="orders:read"`, `active:true`; endpoint yêu cầu `orders:cancel`. RS trả lỗi gì?
5. Token đúng audience/scope nhưng user-42 gọi đơn hàng của user-99. Còn lớp phân quyền nào cần kiểm tra?
6. `resource` theo RFC 8707 dùng để biểu đạt điều gì và khác `scope` ở điểm nào?
7. Vì sao nên xin **hai token audience riêng** cho orders-api và payments-api khi chúng có mức rủi ro khác nhau?
8. Một token có `aud=["orders-api","inventory-api"]`. Vì sao inventory-api vẫn phải kiểm tra scope riêng?
9. Làm sao để tránh lỗi so khớp `orders:read` với `orders:read:any`?
10. Vì sao `aud` và `scope` có thể vắng mặt trong phản hồi introspection hợp lệ? RS cần làm gì khi thiếu dữ liệu bắt buộc theo policy?
11. Trong luồng `shopping-web → orders-api → payments-api`, tại sao không nên forward Bearer token dành cho orders-api?
12. Phân biệt lỗi **401 token sai audience** với **403 token thiếu scope** và **503 introspection không khả dụng**.
13. Nếu AS gỡ `payments:refund` nhưng RS cache introspection trong 60 giây, nguy cơ về “scope hiệu lực” là gì?
14. Các bước nào ngoài scope/audience phải có để bảo vệ API hoàn tiền?
15. Hãy đề xuất một danh mục audience và scope cho hệ thống đặt vé gồm ticket-api, booking-api và payment-api; chỉ rõ policy cho endpoint hủy vé và hoàn tiền.
16. Muốn thu hồi quyền trên mọi RS trong tối đa 10 giây, cần đo và giới hạn những nguồn trễ nào?
17. Khi Resource Server nhận token opaque nhưng AS trả metadata có `active:true` và không có audience, tại sao việc “tin cùng issuer” là chưa đủ?

**Ghi nhớ:** **Audience ràng buộc token với Resource Server được phép nhận; scope ràng buộc những hành động mà token được cấp quyền yêu cầu.** Trong mô hình **opaque access token**, Resource Server cần nguồn xác minh tin cậy như **RFC 7662 introspection** để lấy trạng thái và metadata, sau đó kiểm tra **active, audience, scope, thời hạn và quyền nghiệp vụ**. Phân tách token theo resource, cấp scope tối thiểu, bảo vệ cache và xử lý sự cố AS theo nguyên tắc không cấp quyền khi thiếu bằng chứng là nền tảng để tránh token substitution và cấp quyền quá rộng.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework, mục 3.3 Scope](https://www.rfc-editor.org/rfc/rfc6749#section-3.3)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
