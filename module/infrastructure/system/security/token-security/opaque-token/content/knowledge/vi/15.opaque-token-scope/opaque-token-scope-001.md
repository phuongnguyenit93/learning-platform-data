# Scope là gì trong OAuth 2.0 và opaque access token?

## 1. Scope giải quyết bài toán nào?

Giả sử một ứng dụng quản lý đơn hàng cần gọi API của công ty. Ứng dụng chỉ cần **đọc đơn hàng**, nhưng API còn có chức năng **xóa đơn**, **hoàn tiền** và **quản trị tài khoản**. Nếu chỉ kiểm tra người dùng đã đăng nhập hay Client có access token hợp lệ, ứng dụng có thể được trao quyền rộng hơn nhu cầu thực tế.

Trong **OAuth 2.0**, **scope** là cách biểu diễn **phạm vi quyền truy cập** mà Client yêu cầu và Authorization Server (AS) có thể cấp thông qua access token. Một scope thường có tên mang ý nghĩa thao tác, ví dụ:

- `orders.read`: yêu cầu quyền đọc đơn hàng;
- `orders.write`: yêu cầu quyền tạo hoặc sửa đơn hàng theo định nghĩa API;
- `invoices.read`: yêu cầu quyền đọc hóa đơn;
- `reports.generate`: yêu cầu quyền tạo báo cáo.

**Scope không phải lời bảo đảm rằng mọi thao tác cùng tên luôn được phép.** Resource Server (RS) vẫn phải xác minh token, audience, thời hạn, chủ thể và **quyền trên dữ liệu cụ thể**. Scope chỉ là **một chiều của quyết định ủy quyền**.

Ví dụ Client giữ một token có `scope=orders.read`. Khi gọi `GET /orders/42`, RS kiểm tra token có scope đọc và liệu chủ thể được phép xem đơn hàng số 42. Khi gọi `DELETE /orders/42`, RS có thể yêu cầu scope riêng như `orders.delete` rồi tiếp tục kiểm tra chính sách nghiệp vụ.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, scope đặc biệt quan trọng vì **opaque access token** thường không để RS đọc trực tiếp quyền từ chuỗi token. RS hỏi AS qua **token introspection (RFC 7662)** để nhận metadata như `active`, `scope`, `aud` và `exp`, sau đó áp dụng kiểm tra scope đúng cách.

> **Định nghĩa dễ nhớ:** Scope trả lời **“Client được cấp phạm vi thao tác nào đối với resource được chỉ định?”** chứ không trả lời **“người dùng là ai?”** hoặc **“người dùng có được phép xem mọi bản ghi không?”**.

## 2. Scope xuất hiện ở đâu trong mô hình OAuth 2.0?

OAuth 2.0 có các vai trò logic:

| Vai trò | Liên hệ với scope | Ví dụ |
| --- | --- | --- |
| **Client** | Đề nghị phạm vi quyền để thực hiện nhu cầu của ứng dụng | Dashboard yêu cầu `orders.read` |
| **Authorization Server (AS)** | Đánh giá scope được yêu cầu dựa trên Client, grant, chủ thể và chính sách; cấp phạm vi cuối cùng | Chỉ cho phép `orders.read`, không cho `orders.delete` |
| **Resource Server (RS)** | Xác minh access token và đối chiếu scope với thao tác API | Route tạo đơn cần `orders.write` |
| **Resource Owner** (khi áp dụng) | Có thể cấp quyền truy cập tài nguyên qua một luồng có người dùng | Người dùng chấp thuận ứng dụng đọc đơn hàng |

Client **không tự cấp quyền cho chính mình** bằng cách viết một scope bất kỳ trong request. Việc Client gửi `scope=admin.full_access` chỉ là **yêu cầu**; AS phải xác minh Client/grant có được phép yêu cầu scope đó không.

AS có thể thực thi quyền tối thiểu bằng cách cấp **tập scope hẹp hơn tập Client yêu cầu** hoặc từ chối yêu cầu không hợp lệ theo chính sách. RS phải tin **phạm vi thực sự được AS cấp**, không tin danh sách scope Client đã từng xin.

### Scope gắn với access token chứ không phải tự động gắn với mọi phiên

Hai access token của cùng một Client hoặc cùng người dùng có thể có:

```text
Token A: scope = "orders.read";   audience = "orders-api"
Token B: scope = "orders.write";  audience = "orders-api"
Token C: scope = "invoices.read"; audience = "billing-api"
```

Đây là **ba phạm vi cấp quyền khác nhau**. RS không dùng scope từ token A để cho phép request mang token B hay C. Mỗi token cần được xác minh trong đúng ngữ cảnh.

## 3. Cú pháp `scope` theo OAuth 2.0

RFC 6749, mục 3.3, quy định tham số `scope` dùng **danh sách các scope token phân cách bằng ký tự khoảng trắng**. Tên scope là những chuỗi do AS và RS xác định ý nghĩa, có phân biệt chữ hoa/chữ thường.

```text
scope=orders.read
scope=orders.read orders.write
scope=orders.read invoices.read
```

Trong HTTP form-urlencoded hoặc URL, dấu cách cần được encode đúng cách:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read%20orders.write
```

Trong ví dụ trên, AS sẽ **đánh giá** quyền của Client trước khi cấp token; request không bảo đảm được cấp cả hai scope.

Những đặc điểm quan trọng:

| Đặc điểm | Hệ quả khi thiết kế |
| --- | --- |
| **Chuỗi scope phân cách bằng dấu cách** | Không coi cả chuỗi `"orders.read orders.write"` là một quyền duy nhất |
| **Tên scope phân biệt hoa/thường** | `orders.read` và `Orders.Read` không mặc nhiên giống nhau |
| **Ý nghĩa do AS/RS thống nhất** | `orders.read` không phải scope bắt buộc có ý nghĩa chung trên toàn Internet |
| **Không có thứ tự ưu tiên chung** | Đừng dựa vào vị trí scope trong chuỗi để phân quyền |
| **Không có quan hệ phân cấp ngầm định** | `orders.write` không đương nhiên bao hàm `orders.read` |
| **Scope là một request parameter tùy chọn theo chuẩn** | Nếu Client không yêu cầu, AS phải xác định cách xử lý theo chính sách/default hợp lệ |

**Không so khớp scope bằng cách tìm chuỗi con.** `orders.read` không phải `orders.readonly`. **Không tự suy ra wildcard hoặc phân cấp** từ ký tự dấu chấm, dấu hai chấm hay tiền tố: `orders.*` chỉ có ý nghĩa wildcard nếu AS/RS đã thiết kế và đặc tả rõ điều đó.

### Scope không phải dữ liệu JSON bắt buộc ở mọi nơi

Trong introspection response của RFC 7662, `scope` nếu được trả là **chuỗi** danh sách scope cách nhau bởi dấu cách, nhưng **không phải trường bắt buộc trong mọi response**. Với access token profile khác, cách thể hiện có thể theo hợp đồng tương ứng. RS cần kiểm tra **schema đúng cho nguồn dữ liệu đang dùng**, không tự ép object/array lạ thành một tập quyền.

## 4. Từ scope được yêu cầu đến scope được cấp

Có ít nhất ba tập scope cần tách biệt:

1. **Requested scopes** — những quyền Client **đề nghị**;
2. **Allowed/granted scopes** — những quyền **AS cho phép** dựa trên Client, grant, resource owner và chính sách;
3. **Effective scopes của access token** — phạm vi quyền **thực tế gắn với token được phát hành**, có thể là tập con của requested scopes.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Authorization Server
    participant R as Resource Server
    C->>A: Yêu cầu scope=orders.read orders.write
    A->>A: Kiểm tra grant, Client, quyền người dùng và policy
    A-->>C: Access token với scope=orders.read
    C->>R: GET /orders + opaque access token
    R->>A: Introspection token
    A-->>R: active true, scope=orders.read, aud=orders-api
    R-->>C: Cho phép đọc sau khi kiểm tra quyền dữ liệu
    C->>R: POST /orders + cùng access token
    R-->>C: 403 nếu cần orders.write
```

Trong OAuth 2.0, nếu `scope` thực tế được cấp **khác** scope Client yêu cầu, token response cần chỉ rõ scope được cấp. Client không được bỏ qua phản hồi rồi giả định đã có toàn bộ quyền mình yêu cầu.

Ví dụ response thành công:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "otk_example_7f31",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

`otk_example_7f31` là placeholder, không phải cấu trúc opaque token được tiêu chuẩn hóa. **Không nhìn tiền tố token để đoán scope**; token nên là chuỗi khó đoán do AS tạo an toàn, với metadata phạm vi quyền được lưu và xác minh qua cơ chế tin cậy.

## 5. Scope hỗ trợ nguyên tắc đặc quyền tối thiểu

**Least privilege** nghĩa là Client chỉ được nhận những quyền cần thiết để hoàn thành nhiệm vụ. Scope giúp giới hạn khả năng sử dụng access token nếu Client có lỗi hoặc token bị lộ.

Ví dụ một ứng dụng chỉ hiển thị lịch sử đơn hàng:

| Thiết kế scope | Khả năng khi token bị lộ | Nhận xét |
| --- | --- | --- |
| `orders.read` | Có thể cố truy cập chức năng đọc nằm trong scope, nếu không có sender constraint | Phù hợp nhu cầu, giới hạn thao tác ghi |
| `orders.read orders.write orders.delete` | Kẻ tấn công có thể cố đọc, sửa, xóa tùy chính sách RS | Quyền vượt nhu cầu, tăng tác động sự cố |
| `admin.all` | Có nguy cơ mở nhiều thao tác nhạy cảm | Tránh cấp scope quá rộng cho ứng dụng chỉ cần xem dữ liệu |

Scope không ngăn người giữ bearer token bị đánh cắp **đọc dữ liệu trong phạm vi token**. Vì vậy cần kết hợp **TLS**, bảo vệ token, thời hạn ngắn hợp lý, hạn chế audience, thu hồi và sender-constrained token khi cần.

### Phân quyền theo chức năng, không theo toàn bộ hệ thống

Thay vì một scope `all`, có thể định nghĩa:

```text
orders.read
orders.create
orders.update
orders.cancel
payments.refund
reports.generate
```

Đây là ví dụ đặt tên, **không phải danh sách scope chuẩn của OAuth**. Không nhất thiết càng nhiều scope càng tốt: danh mục quá chi tiết có thể khó quản trị, khó xin quyền và dễ tạo lỗi chính sách. Cần cân bằng **khả năng diễn đạt quyền**, trải nghiệm và tính nhất quán giữa AS–RS.

## 6. Scope khác audience, issuer và subject như thế nào?

Để tránh sử dụng token nhầm API, RS cần phân biệt các thuộc tính:

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **`scope`** | Được thực hiện nhóm hành động nào? | `orders.read` |
| **`aud` (audience)** | Token được phát hành cho API nào? | `https://orders-api.example.test` |
| **`iss` (issuer)** | AS tin cậy nào phát hành token? | `https://auth.example.test` |
| **`sub` (subject)** | Token liên quan đến chủ thể nào, nếu có? | `user-123` |
| **`client_id`** | Token được phát cho OAuth Client nào? | `orders-dashboard` |
| **`active`** | AS có coi token đang hoạt động tại thời điểm introspection không? | `true` |

**Cùng một scope không làm hai audience trở thành một.** Token `scope=read` chỉ dành cho `orders-api` không được đem sang `billing-api`, dù billing cũng có scope đặt tên `read`. Hợp đồng AS–RS phải quy định định danh audience được so khớp chính xác.

**Cùng một subject không làm token có quyền ở mọi nơi.** Người dùng `user-123` có thể được cấp token đọc đơn hàng nhưng không được hoàn tiền; RS vẫn phải kiểm tra scope, audience và chính sách nghiệp vụ.

Nếu hệ thống dùng **RFC 8707 Resource Indicators**, Client có thể đề nghị `resource` khi xin token; AS quyết định đối tượng nhận hợp lệ và có thể thể hiện nó bằng `aud`/ràng buộc tương đương. Tham số `resource` không tự cấp scope, và không phải tham số introspection bắt buộc trong RFC 7662.

## 7. Scope khác role, permission và quyền trên bản ghi

Các khái niệm liên quan nhưng phục vụ cấp độ khác nhau:

| Khái niệm | Ví dụ | Hỏi điều gì? |
| --- | --- | --- |
| **Scope OAuth** | `orders.read` | Access token có được cấp phạm vi đọc đơn hàng cho Client không? |
| **Role** | `sales-manager` | Chủ thể thuộc nhóm trách nhiệm nào? |
| **Permission nội bộ** | `can_approve_order` | Chính sách nghiệp vụ định nghĩa khả năng nào? |
| **Attribute/ABAC** | `department=sales`, `region=north` | Điều kiện ngữ cảnh nào đang đúng? |
| **Object-level authorization** | Chủ thể A là thành viên của tổ chức sở hữu đơn hàng 42 | Có được tác động **đúng bản ghi** không? |

AS có thể dùng role, entitlement, membership hoặc chính sách để **quyết định scope được cấp**. RS cũng có thể kết hợp những thuộc tính đó khi phân quyền. Nhưng một scope **không mặc nhiên tương đương** role; không thể suy ra từ `orders.read` rằng người gọi là quản trị viên, là chủ sở hữu dữ liệu hay đã vượt mọi điều kiện nghiệp vụ.

Ví dụ: token có `orders.read` và đúng audience. Nếu request `GET /orders/42` đến từ người dùng B, trong khi đơn hàng 42 thuộc tổ chức A, RS vẫn phải kiểm tra membership và từ chối B khi B không có quyền. Nếu chỉ kiểm tra scope, hệ thống có thể mắc lỗi **Broken Object Level Authorization (BOLA)**.

### Scope không phải xác thực danh tính người dùng

OAuth 2.0 tập trung vào **ủy quyền truy cập tài nguyên**. Scope `openid`, `profile`, `email` trong **OpenID Connect (OIDC)** có ý nghĩa theo profile OIDC, nhưng không được suy ra rằng mọi access token chứa một trong các scope này đều thay thế được **ID token** để đăng nhập. Nếu cần xác thực danh tính người dùng, áp dụng OIDC đúng cách, không xem scope như bằng chứng nhận dạng.

## 8. Scope trong các grant OAuth 2.0 khác nhau

Scope có thể xuất hiện trong những ngữ cảnh không giống nhau:

### 8.1. Authorization Code + PKCE

Client có người dùng tương tác đề nghị một hoặc vài scope tại authorization endpoint. AS kiểm tra Client, `redirect_uri`, grant, PKCE và chính sách, xác thực/nhận consent khi cần; sau đó phát access token có scope thực tế được chấp thuận.

Ví dụ Client xin `orders.read` và `orders.write` nhưng người dùng hoặc chính sách chỉ cho phép đọc, AS có thể từ chối hoặc cấp quyền hẹp theo cách được triển khai và truyền thông rõ cho Client.

### 8.2. Client Credentials

Một dịch vụ chạy định kỳ xin access token bằng `grant_type=client_credentials`. Không có người dùng trực tiếp cấp quyền trong grant này. Scope thể hiện quyền **của Client/dịch vụ** theo chính sách AS:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports.generate
```

RS không được tự gắn danh tính người dùng cho token này chỉ vì có scope `reports.generate`. Nếu route yêu cầu chủ thể người dùng, cần chính sách/tokentype phù hợp thay vì fallback `sub=client_id`.

### 8.3. Refresh Token Grant

Client có refresh token còn hiệu lực có thể xin access token mới bằng `grant_type=refresh_token`. Nếu request có `scope`, phạm vi xin lại **không được vượt quá phạm vi đã cấp ban đầu**; AS còn phải xét quyền/chính sách hiện hành.

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_example_1&scope=orders.read
```

Refresh thành công **không phải cách tự nâng cấp quyền**. Nếu muốn có thêm scope vượt grant, Client phải thực hiện luồng cấp quyền phù hợp. AS có thể từ chối refresh khi refresh token/grant hết hạn, bị thu hồi hoặc Client không còn được phép.

## 9. Opaque token lưu scope ở đâu?

Trong một thiết kế **opaque reference access token**, AS phát hành chuỗi ngẫu nhiên khó đoán và lưu metadata tương ứng. Ví dụ **bản ghi nội bộ giả định**, không phải schema OAuth bắt buộc:

```json
{
  "token_lookup_key": "protected-reference-key",
  "issuer": "https://auth.example.test",
  "client_id": "orders-dashboard",
  "subject_ref": "user-123",
  "scope": ["orders.read"],
  "audience": ["https://orders-api.example.test"],
  "expires_at": "2030-01-01T00:00:00Z",
  "revoked_at": null,
  "grant_ref": "grant-42"
}
```

Client chỉ nhìn thấy **access token** được AS cấp, không nhìn thấy bản ghi nội bộ này. Khi Client gọi `orders-api`, RS hỏi AS qua introspection hoặc cơ chế xác minh tin cậy khác để biết scope.

Một token opaque không nên mã hóa đơn giản `user_id` + `scope` + `exp` bằng Base64 rồi coi đó là reference token an toàn. **Base64 là encoding, không phải bảo mật**. Hơn nữa, bearer token vẫn phải được giữ bí mật ngay cả khi chuỗi không chứa thông tin người dùng có thể đọc.

Không được dùng tiền tố như `otk_orders_read_...` để suy ra quyền. Quyền là metadata do AS quản lý và RS xác minh; **tên chuỗi token không phải bằng chứng scope**.

## 10. Resource Server nhận scope qua introspection như thế nào?

Với **OAuth 2.0 Token Introspection (RFC 7662)**, RS gửi token tới introspection endpoint của AS đã cấu hình tin cậy. RS cần xác thực và được AS phân quyền để xem trạng thái/metadata token.

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_7f31&token_type_hint=access_token
```

Ví dụ response:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "orders-dashboard",
  "sub": "user-123",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

**`active` là trường bắt buộc của phản hồi introspection thành công theo RFC 7662. `scope` là trường tùy chọn**, cũng như nhiều metadata khác; ý nghĩa của việc thiếu scope phải được xác định trong hợp đồng RS–AS. Nếu route yêu cầu `orders.read` và không có nguồn tin cậy nào chứng minh token có scope đó, **RS phải từ chối**.

Khi token không hoạt động, AS có thể trả:

```json
{
  "active": false
}
```

**HTTP 200 với `active:false` không phải access token hợp lệ.** Ngược lại, HTTP `5xx` hoặc timeout là **không xác minh được**, không được tự diễn giải thành `active:true` hay dùng quyền từ một token khác.

AS có thể chỉ cung cấp scope mà **RS được phép biết**; introspection endpoint phải được bảo vệ để tránh lộ thông tin cấp quyền hoặc dữ liệu người dùng. RS không cần nhìn thấy toàn bộ chính sách nội bộ của AS để quyết định route cần `orders.read`.

## 11. Quy trình kiểm tra scope tại Resource Server

Một quy trình an toàn cho `GET /orders/42`:

```mermaid
flowchart TD
    A[Nhận request API] --> B{Có Bearer access token?}
    B -- Không --> X[401 - yêu cầu token]
    B -- Có --> C[Tra cache hợp lệ hoặc introspect]
    C --> D{Metadata đến từ nguồn tin cậy?}
    D -- Không --> Y[Không cấp quyền, xử lý lỗi xác minh]
    D -- Có --> E{active là boolean true?}
    E -- Không --> Z[401 - invalid token]
    E -- Có --> F{Issuer, audience, hạn hợp lệ?}
    F -- Không --> Z
    F -- Có --> G{Scope chứa chính xác orders.read?}
    G -- Không --> W[403 - insufficient scope]
    G -- Có --> H{Chủ thể có quyền với đơn hàng 42?}
    H -- Không --> V[403 hoặc 404 theo chính sách]
    H -- Có --> I[Trả dữ liệu được phép]
```

**Giả mã JavaScript** dưới đây minh họa cách so khớp scope; các hàm giao tiếp và chính sách là giao diện giả định:

```javascript
function parseScopeSet(rawScope) {
  if (typeof rawScope !== "string") return new Set();

  const normalized = rawScope.trim();
  if (normalized.length === 0) return new Set();

  // Mỗi scope là một token riêng, so khớp chính xác.
  return new Set(normalized.split(/ +/));
}

async function authorizeOrderRead(request, orderId) {
  const token = parseBearerToken(request.headers.authorization);
  if (!token) return unauthorized();

  let metadata;
  try {
    metadata = await trustedIntrospectionOrValidCache(token);
  } catch (error) {
    reportOperationalErrorWithoutToken(error);
    return serviceUnavailable();
  }

  if (metadata?.active !== true) return invalidToken();
  if (!trustedIssuerAudienceAndLifetime(metadata)) return invalidToken();

  const scopes = parseScopeSet(metadata.scope);
  if (!scopes.has("orders.read")) {
    return insufficientScope("orders.read");
  }

  if (!(await canPrincipalReadOrder(metadata, orderId))) {
    return forbiddenByBusinessPolicy();
  }

  return loadAuthorizedOrder(orderId);
}
```

**Không dùng `rawScope.includes("orders.read")`**: `orders.readonly` chứa chuỗi con tương tự nhưng là scope khác. Không suy ra `orders.write` luôn bao gồm `orders.read`, hoặc `admin` mặc nhiên có mọi quyền, trừ khi **chính sách đã được thiết kế rõ và kiểm chứng**.

Trong môi trường thực tế, parser cần tuân thủ đúng cú pháp scope của nguồn tin cậy, giới hạn kích thước response, tránh lỗi kiểu dữ liệu bất thường và bảo đảm các trường bắt buộc theo hợp đồng đều có. Mã trên không thay thế kiểm tra quyền đối tượng, tenant hoặc ràng buộc người gửi (mTLS/DPoP nếu áp dụng).

## 12. Phân biệt lỗi token, thiếu scope và lỗi hạ tầng

Để Client và hệ thống vận hành xử lý đúng, RS không được coi mọi trường hợp là “token hết hạn”.

| Tình huống | Diễn giải | HTTP response thường phù hợp |
| --- | --- | --- |
| Không gửi access token | Chưa có credential | **401** + `WWW-Authenticate: Bearer` |
| Introspection trả `active:false` | Token không được chấp nhận | **401**, có thể `invalid_token` |
| Token sai issuer hoặc audience | Token không hợp lệ cho RS hiện tại | **401**, không xử lý API |
| Token active, đúng audience, nhưng thiếu scope | Đã xác minh token, nhưng không có quyền thao tác | **403**, có thể `insufficient_scope` |
| Token đủ scope, nhưng không được truy cập bản ghi | Quyền nghiệp vụ từ chối | **403** hoặc **404** theo chính sách |
| AS timeout/`5xx`, cache không hợp lệ | RS không thể xác minh token | **503** hoặc lỗi hạ tầng thích hợp, **không cho qua** |
| Introspection credential của RS bị AS từ chối | Lỗi giữa RS và AS, không phải bằng chứng Client sai | Báo lỗi vận hành, không tự trả `invalid_token` |

Theo RFC 6750, khi token thiếu scope, RS có thể báo:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

`scope` trong `WWW-Authenticate` mô tả phạm vi cần để truy cập resource theo cơ chế Bearer. RS không nên tiết lộ thông tin quyền hoặc tồn tại của tài nguyên quá mức chính sách bảo mật cho phép.

Đối với một số API nhạy cảm, RS có thể trả **404** thay cho **403** để không xác nhận bản ghi tồn tại. Nhưng **lựa chọn mã HTTP không thay thế quyết định phân quyền thực sự**.

## 13. Scope, cache introspection và thay đổi quyền

Nếu mỗi API request đều gọi introspection, hiệu năng có thể bị ảnh hưởng. RS thường cache metadata token hợp lệ trong một TTL ngắn. Tuy nhiên **scope trong cache là ảnh chụp ở một thời điểm**:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant K as Cache RS
    participant A as Authorization Server
    C->>R: GET /orders với opaque token
    R->>A: Introspect
    A-->>R: active true, scope=orders.read
    R->>K: Lưu metadata trong TTL
    Note over A: AS thu hồi grant hoặc token
    C->>R: Gọi API lần nữa
    R->>K: Cache hit còn hạn
    K-->>R: Snapshot active true, scope=orders.read
    R-->>C: Có thể chấp nhận nếu chính sách cache cho phép
    Note over K: Hết TTL hoặc nhận invalidation
    R->>A: Introspect lại
    A-->>R: active false hoặc metadata theo chính sách mới
    R-->>C: Từ chối khi không còn đủ quyền
```

Nếu AS thu hồi token lúc 10:00:05 nhưng RS vừa cache `active:true` đến 10:00:30, RS có thể còn chấp nhận token cũ trong khoảng đó. Cần xác định **ngân sách độ trễ thu hồi** và giới hạn TTL phù hợp; không mặc định thu hồi ở AS được mọi RS nhận ngay.

Một chính sách cache dương minh họa:

```text
if introspection.active is exactly boolean true:
    remaining_lifetime = introspection.exp - now
    ttl = min(
        configured_positive_ttl,
        remaining_lifetime,
        revocation_staleness_budget,
        other_security_limits
    )
    cache_only_if_ttl_positive_and_context_valid(ttl)
else:
    do_not_authorize()
```

`exp` có thể không được trả trong mọi introspection response; khi đó RS phải dựa trên hợp đồng AS–RS để quyết định cache bảo thủ hoặc không cache. Nếu `exp` là trường bắt buộc theo hợp đồng, thiếu `exp` nghĩa là **không đủ bằng chứng để chấp nhận**.

Cache key phải phân biệt **token, issuer, RS/audience, tenant và ngữ cảnh chính sách khi chúng ảnh hưởng kết quả**. Không dùng metadata token A để cấp quyền cho token B chỉ vì cùng `sub` hoặc `client_id`. Không kéo dài cache quá TTL khi AS gặp lỗi, và không biến timeout thành `active:true`.

### Thay đổi quyền có tác động đến token đã cấp không?

Nếu quyền `orders.write` của một người dùng bị rút, hệ thống cần chính sách rõ ràng về các access token trước đó:

- **Thu hồi token/grant** để introspection mới trả không hoạt động;
- Hoặc **đánh giá lại quyền và trả metadata scope đã cập nhật** nếu kiến trúc opaque/stateful cho phép và hợp đồng xác định;
- Hoặc giới hạn bằng TTL token ngắn và kiểm tra quyền nghiệp vụ hiện hành ở RS, với đánh đổi về thời gian nhận biết.

Không có cơ chế nào tự động áp dụng cho mọi AS. **Token mới sau refresh** cũng không được phép mở rộng scope vượt grant ban đầu hoặc quyền hiện hành. Nếu RS có thêm cache quyền trên dữ liệu, cache đó phải được đồng bộ riêng.

## 14. Scope và OAuth consent

Trong luồng có người dùng, AS có thể hiển thị màn hình consent để Resource Owner hiểu ứng dụng xin quyền gì. Scope là một dữ liệu giúp AS trình bày yêu cầu cấp quyền, nhưng **không nên hiển thị trực tiếp chuỗi kỹ thuật khó hiểu** rồi coi đó là thông tin đầy đủ cho người dùng.

Ví dụ:

| Scope kỹ thuật | Cách mô tả dễ hiểu cho người dùng |
| --- | --- |
| `orders.read` | Xem các đơn hàng mà bạn được phép truy cập |
| `orders.write` | Tạo và chỉnh sửa đơn hàng trong phạm vi được cấp |
| `invoices.read` | Xem hóa đơn thuộc những tài khoản bạn có quyền |
| `reports.generate` | Tạo báo cáo được phép truy cập |

**Consent không thay thế chính sách AS**: người dùng không thể cấp cho Client một quyền bản thân họ không có, trừ khi một mô hình cấp quyền được thiết kế riêng cho phép điều đó. Có những grant, như `client_credentials`, không có bước consent của người dùng; AS dùng chính sách Client/service.

Một màn hình consent tốt cần tránh các mô tả mơ hồ kiểu “toàn quyền dữ liệu của bạn” khi ứng dụng chỉ cần một API hoặc tập thao tác nhỏ. Nhưng **scope của access token không nên được xem là bản ghi pháp lý đầy đủ về consent**; hệ thống có thể cần lưu trạng thái grant/consent và audit riêng.

## 15. Thiết kế danh mục scope thực tế

Khi thiết kế scope cho một nền tảng nhiều API, cần tránh cả hai cực đoan: một scope `all` quá rộng và hàng nghìn scope gắn từng bản ghi nhỏ.

### 15.1. Quy ước đặt tên

Có thể dùng `resource.action` để dễ đọc:

```text
orders.read
orders.create
orders.update
orders.cancel
invoices.read
invoices.export
payments.refund
```

Không có tiêu chuẩn OAuth yêu cầu dấu chấm trong tên scope. Quy ước phải ổn định và được tài liệu hóa để AS, Client, RS hiểu cùng một ý nghĩa. Nếu có phiên bản API, xác định việc scope có thay đổi theo phiên bản hay giữ ngữ nghĩa độc lập.

### 15.2. Scope không nên quá rộng hoặc chứa dữ liệu thay đổi liên tục

**Không nên** đặt `order-42.read` cho từng đơn hàng nếu danh sách bản ghi biến động lớn và RS đã có cơ chế phân quyền đối tượng. Một access token gắn hàng nghìn ID đơn hàng sẽ khó quản trị, dễ lộ danh sách dữ liệu và gây khó cập nhật quyền.

Thay vào đó, scope `orders.read` kiểm soát loại thao tác; RS dùng subject/Client cùng chính sách nghiệp vụ để xác định **đơn hàng nào** được đọc. Chỉ dùng scope gắn đối tượng hoặc tài nguyên cụ thể khi có yêu cầu kiến trúc rõ, giới hạn số lượng và cơ chế quản trị thích hợp.

### 15.3. Scope giao nhau hoặc phụ thuộc

Nếu tổ chức muốn `orders.manage` bao hàm `orders.read` và `orders.write`, AS–RS phải **khai báo và kiểm thử quan hệ đó**. Không dựa vào tên gọi hoặc dấu chấm để suy ra quyền. Một lỗi rất dễ mắc phải là triển khai mỗi RS hiểu `orders.manage` theo một cách khác nhau.

### 15.4. Thay đổi danh mục scope

Khi đổi tên `orders.view` thành `orders.read`, cần xác định thời gian chuyển đổi, Client nào còn yêu cầu tên cũ, token đã cấp có tiếp tục hợp lệ hay không, chính sách cache và cách RS nhận biết. Không mặc định có thể đổi scope mà không làm ảnh hưởng token đang tồn tại.

## 16. Các lỗi bảo mật liên quan đến scope

| Lỗi | Ví dụ | Cách tránh |
| --- | --- | --- |
| **Cấp quyền vượt nhu cầu** | Dashboard đọc đơn hàng nhưng nhận `orders.delete` | AS thực thi least privilege và kiểm tra đăng ký Client |
| **Tin scope Client yêu cầu** | Client gửi `scope=admin.all` rồi RS xem là đã được cấp | RS chỉ tin metadata token từ AS |
| **So khớp chuỗi con** | `orders.readonly` bị coi là `orders.read` | So khớp phần tử chính xác |
| **Tin `active:true` nhưng bỏ scope** | Token đọc dùng để tạo đơn | Route có required scopes rõ ràng |
| **Bỏ qua audience** | Token `billing.read` gửi sang orders-api | Kiểm tra đúng resource/audience |
| **Coi scope là role** | `orders.read` tự biến thành quản trị viên | Tách quyền API, role và chính sách nghiệp vụ |
| **Bỏ qua quyền bản ghi** | User A xem đơn của user B | Object-level authorization |
| **Cache scope sai token/RS** | Cache dùng chung giữa issuer hoặc tenant | Cache key theo trust context và TTL |
| **Dùng stale scope sau revoke** | RS vẫn tin `orders.write` cũ | Giới hạn cache và đồng bộ revocation |
| **Bỏ qua lỗi AS** | Introspection timeout → cho qua | Fail closed, phân loại lỗi hạ tầng |
| **Log toàn bộ token/metadata** | Header Bearer và introspection body xuất hiện trong tracing | Redact token, hạn chế dữ liệu nhạy cảm |

### Rủi ro đặc biệt: scope “đúng tên” nhưng sai ngữ cảnh

Giả sử hai API đều dùng scope `read`. Token từ AS tin cậy có `scope=read`, nhưng audience là `billing-api`. Nếu `orders-api` chỉ kiểm tra scope `read`, nó có thể cho phép truy cập sai resource. **Scope phải đi cùng issuer và audience** trong quyết định validation, không được kiểm tra tách rời.

## 17. Checklist kiểm thử scope cho opaque access token

| Kịch bản | Input/trạng thái | Kết quả mong đợi |
| --- | --- | --- |
| Đúng scope | `active:true`, `orders.read`, đúng issuer/audience | RS tiếp tục kiểm tra quyền dữ liệu |
| Thiếu scope | Chỉ có `orders.write`, route yêu cầu `orders.read` | Không tự suy ra quyền; từ chối |
| So khớp prefix | Có `orders.readonly` nhưng không có `orders.read` | Không được coi là cùng scope |
| Sai chữ hoa/thường | `Orders.Read` thay cho `orders.read` | Không khớp nếu hợp đồng phân biệt |
| Trả scope rỗng | `scope=""` | Route cần scope phải từ chối |
| Không có `scope` | Introspection không cung cấp quyền bắt buộc | Không tự mặc định quyền |
| Scope sai kiểu | `scope` là JSON array/object ngoài schema | Không ép kiểu tùy tiện; xử lý lỗi hợp đồng |
| Yêu cầu scope vượt quyền | Client xin `orders.delete` không được phép | AS không phát quyền vượt chính sách |
| Scope cấp hẹp hơn request | Xin `orders.read orders.write`, chỉ được cấp `orders.read` | Client nhận biết scope thực tế; RS từ chối thao tác ghi |
| Refresh xin mở rộng scope | Grant ban đầu chỉ có `orders.read` | AS không nâng quyền qua refresh |
| Đúng scope nhưng sai audience | Token dành cho `billing-api` | RS từ chối |
| Đúng scope nhưng sai chủ sở hữu | User A gọi đơn hàng của B | RS từ chối theo chính sách đối tượng |
| Token đã bị revoke | Introspection trả `active:false` | RS từ chối kể cả metadata cũ có đủ scope |
| AS lỗi và không có cache hợp lệ | Timeout/`5xx` | RS không cấp quyền |
| Cache scope lỗi thời | Quyền bị rút trong khi cache còn hạn | Đo thời gian RS ngừng chấp nhận, không vượt ngân sách |
| Nhiều issuer/tenant | Token/scopes trùng tên nhưng khác trust domain | Không dùng chéo metadata |
| Token sau refresh | Access token mới có tập scope khác token cũ | RS xác minh độc lập, không tái dùng scope cũ |

Kiểm thử nên dùng **mock introspection** để tạo các biến thể `active`, `scope`, `aud`, schema và lỗi mạng; đồng thời cần **test tích hợp** với AS thật để kiểm tra chính sách cấp scope, response và thu hồi. Đừng chỉ kiểm thử một endpoint đọc thành công rồi suy ra toàn bộ quyền API đã được bảo vệ.

## 18. Bài tập thiết kế: ứng dụng xem đơn hàng và xuất hóa đơn

Một ứng dụng cần thực hiện hai nghiệp vụ:

1. Hiển thị đơn hàng của người dùng qua `orders-api`;
2. Cho phép xuất hóa đơn qua `billing-api` khi người dùng có quyền xuất.

Thiết kế scope có thể là:

```text
orders-api:
    GET /orders       -> orders.read
    GET /orders/{id}  -> orders.read
    POST /orders      -> orders.create

billing-api:
    GET /invoices/{id}       -> invoices.read
    POST /invoices/{id}/export -> invoices.export
```

AS có thể cấp token O cho `orders-api` với `orders.read` và token B cho `billing-api` với `invoices.read invoices.export` nếu grant/chính sách cho phép. Nếu Client chỉ được quyền xem đơn hàng, AS không được cấp thêm `invoices.export` chỉ vì tính năng đó có trong giao diện ứng dụng.

Ở `GET /orders/42`, RS phải kiểm tra token O **đúng issuer, audience, active, thời hạn và scope**, rồi kiểm tra người dùng có quyền xem đơn hàng 42. Ở `POST /invoices/7/export`, RS billing kiểm tra token B cùng các điều kiện và quyền xuất hóa đơn 7.

**Nếu token O bị đánh cắp**, kẻ tấn công không được sử dụng nó tại billing-api, và không được dùng nó để gọi `POST /orders` khi không có `orders.create`. Đó là lợi ích của **scope hẹp cộng audience đúng**. Tuy nhiên, kẻ tấn công vẫn có thể cố sử dụng token O để đọc dữ liệu trong phạm vi đã được cấp nếu chưa có biện pháp chống đánh cắp hoặc ràng buộc bên gửi bổ sung.

Các câu hỏi cần trả lời khi triển khai:

- Scope cho phép “xem dữ liệu” có nên đồng nghĩa “xuất toàn bộ dữ liệu” không? Vì sao?
- Token B chỉ có `invoices.read` thì `POST /invoices/7/export` phải xử lý thế nào?
- Nếu chủ thể có scope `invoices.export` nhưng không có quyền với hóa đơn 7, ai chịu trách nhiệm từ chối?
- Khi AS thu hồi `invoices.export`, cache introspection và cache quyền nghiệp vụ cần thay đổi ra sao?
- Nếu RS không nhận được metadata scope vì AS đang timeout, có thể dùng một scope mặc định không?

## 19. Các hiểu lầm thường gặp

1. **“Scope là role của người dùng.”** Không. Scope thể hiện phạm vi quyền token; role là một khái niệm chính sách khác.
2. **“Client xin scope nào cũng được cấp scope đó.”** Không. AS đánh giá yêu cầu theo grant, Client và chính sách.
3. **“`orders.write` tự động bao gồm `orders.read`.”** Không nếu hợp đồng không định nghĩa quan hệ này.
4. **“Scope có thứ tự nên quyền đứng đầu mạnh hơn.”** Không. Danh sách scope không có thứ bậc ngầm định.
5. **“`active:true` là đủ.”** Không. RS vẫn kiểm tra scope, audience, thời hạn và quyền dữ liệu.
6. **“Token mang `orders.read` có thể đọc đơn hàng của mọi người.”** Không. Cần quyền trên từng đối tượng.
7. **“Opaque token không cần scope vì không chứa claim.”** Sai. Metadata phạm vi quyền có thể được AS quản lý và trả qua introspection.
8. **“RS được tin scope do Client gửi trong header phụ.”** Không. Chỉ tin metadata từ nguồn xác minh phù hợp.
9. **“Refresh token grant có thể nâng scope tùy ý.”** Không. Refresh không vượt quyền grant đã cấp.
10. **“AS thu hồi quyền thì mọi RS nhận ngay.”** Không nếu có cache hoặc trễ đồng bộ.
11. **“Scope trong introspection luôn có mặt.”** Không theo RFC 7662; RS phải có hợp đồng và từ chối khi thiếu quyền bắt buộc.
12. **“Chỉ cần thêm scope admin.all để đơn giản hóa.”** Quyền quá rộng tăng tác động khi token rò rỉ và khó kiểm toán.

## 20. Câu hỏi tự kiểm tra

1. Scope giải quyết bài toán gì trong OAuth 2.0? Nó có thay thế kiểm tra quyền trên bản ghi không?
2. Phân biệt scope **requested**, **granted** và **effective scope** của access token.
3. Vì sao `scope=orders.readonly` không đáp ứng yêu cầu `orders.read`?
4. Scope có quan hệ phân cấp tự động không? Ai chịu trách nhiệm định nghĩa nếu cần?
5. AS và RS có trách nhiệm khác nhau thế nào đối với scope?
6. Vì sao cần kiểm tra audience cùng scope ở hệ thống nhiều API?
7. Trong opaque access token, RS lấy phạm vi quyền đã được cấp từ đâu?
8. Theo RFC 7662, nếu introspection không có `scope`, RS nên xử lý ra sao khi route bắt buộc `orders.write`?
9. Tại sao Client Credentials Flow không nhất thiết đại diện một người dùng mặc dù có scope?
10. Refresh token grant có được xin thêm scope chưa từng được cấp không?
11. Nếu AS revoke token nhưng RS giữ cache `active:true`, việc kiểm tra scope có thể gặp rủi ro nào?
12. Phân biệt `401 invalid_token` và `403 insufficient_scope` khi RS trả lỗi cho Client.
13. Khi thiết kế scope cho việc xuất hóa đơn, tại sao `invoices.read` và `invoices.export` có thể cần tách biệt?
14. Cách kiểm thử nào chứng minh RS không nhận scope sai kiểu, sai chữ hoa/thường hoặc sai audience?

**Ghi nhớ:** Trong OAuth 2.0, **scope là phạm vi thao tác được AS cấp cho access token**, không phải danh tính người dùng, không phải audience và không mặc nhiên thay thế phân quyền dữ liệu. Với **opaque access token**, Resource Server thường xác minh scope qua **introspection đáng tin cậy**, đồng thời kiểm tra **`active`, issuer, audience, thời hạn, thu hồi và quyền trên đối tượng cụ thể**. Thiết kế tốt phải dùng **least privilege**, so khớp scope chính xác, không tin quyền do Client tự khai, và giới hạn cache để không tiếp tục dùng metadata quá hạn hoặc đã bị thu hồi.
