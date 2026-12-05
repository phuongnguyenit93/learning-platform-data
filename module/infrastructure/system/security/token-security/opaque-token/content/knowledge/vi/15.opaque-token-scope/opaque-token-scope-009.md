# Kiểm tra scope quyền của opaque access token trong OAuth 2.0

Trong OAuth 2.0, **scope** mô tả phạm vi quyền mà client được cấp để truy cập tài nguyên, ví dụ đọc đơn hàng hoặc ghi thông tin tồn kho. Một **opaque access token** thường chỉ là chuỗi bí mật khó đoán; Resource Server không thể đọc scope từ hình dạng chuỗi. Để quyết định một yêu cầu có được thực thi hay không, Resource Server cần xác minh token qua **introspection** của Authorization Server hoặc một cơ chế trạng thái tương đương được tin cậy, sau đó áp dụng **chính sách scope của từng API/endpoint**.

**Kiểm tra scope quyền không chỉ là tìm một chuỗi ký tự trong token.** Một request cần vượt qua nhiều lớp: token đang hoạt động, đúng issuer và audience, đúng cách sử dụng token, đủ scope yêu cầu và đủ quyền trên **đối tượng nghiệp vụ cụ thể**. Token có `scope=orders:read` không tự cho phép đọc tất cả đơn hàng của mọi tenant; token có `scope=orders:write` không tự cho phép chuyển tiền hay sửa thông tin khách hàng nếu các quyền đó không được định nghĩa.

Bài học này tập trung vào quy trình **kiểm tra scope quyền** trong chương *Scope* của hệ thống token security: ngữ nghĩa scope theo OAuth 2.0, cách Authorization Server cấp scope, cách Resource Server kiểm tra qua RFC 7662, lỗi `insufficient_scope`, phân biệt scope với audience và quyền nghiệp vụ, cùng chiến lược caching, thu hồi và fail-closed.

## 1. Scope là gì và không phải là gì?

Theo OAuth 2.0 (RFC 6749, mục 3.3), scope là một danh sách **các chuỗi quyền (scope token) phân tách bằng dấu cách ASCII**. Mỗi chuỗi là một định danh quyền do Authorization Server và Resource Server thống nhất ý nghĩa.

Ví dụ:

```text
orders:read
orders:write
inventory:read
customers:export
```

Client có thể yêu cầu nhiều scope:

```text
scope = "orders:read inventory:read"
```

Tuy nhiên, **scope client yêu cầu không mặc nhiên là scope client được cấp**. AS phải đánh giá authorization grant, client, consent, danh tính, resource và chính sách để quyết định quyền thực tế.

### 1.1. Những điều OAuth 2.0 quy định

- Scope được biểu diễn thành **chuỗi các scope token**, cách nhau bằng dấu cách (space-delimited).
- **Scope token có phân biệt chữ hoa/chữ thường.** `orders:read` và `Orders:Read` là hai giá trị khác nhau nếu hợp đồng không định nghĩa cách ánh xạ riêng.
- **Thứ tự trong scope string không quan trọng** đối với tập quyền; `orders:read orders:write` và `orders:write orders:read` có cùng hai tên scope.
- **Ý nghĩa của mỗi scope token do Authorization Server/Resource Server quy định.** OAuth 2.0 không đưa ra quyền mặc định cho `read`, `write` hay tên scope chứa dấu `:`.
- AS có thể từ chối hoặc cấp **phạm vi hẹp hơn** yêu cầu theo quy tắc chuẩn và chính sách; client phải đọc quyền thực sự được cấp.

Trong RFC 6749, scope token được định nghĩa bằng các ký tự ASCII được cho phép; token có thể chứa `:`, `/`, `.` và một số ký tự khác, nhưng không dùng dấu cách *bên trong* một scope token. Các dấu như dấu hai chấm không mang ngữ nghĩa phân cấp tự động.

### 1.2. Những điều scope không tự quyết định

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| **Scope** | Access token được phép thực hiện **loại hành động** nào? | `orders:read`, `orders:write` |
| **Audience/resource** | Token **dành cho API nào**? | `orders-api` |
| **Subject** | Token gắn với chủ thể nào theo grant? | `sub=user-123` hoặc service client |
| **Client ID** | Client nào đã nhận token? | `client_id=orders-portal` |
| **Tenant/organization** | Dữ liệu thuộc miền tổ chức nào? | `tenant=company-A` |
| **Vai trò / permission nội bộ** | Chủ thể có quyền nghiệp vụ gì? | Nhân viên kho chỉ sửa kho được giao |
| **Trạng thái token** | Token có còn dùng được không? | `active=true`, chưa revoke/hết hạn |

Một API an toàn thường cần kết hợp nhiều cột trên. **Scope là quyền cấp ở mức token, không phải toàn bộ mô hình ủy quyền nghiệp vụ.**

## 2. Scope được quyết định ở Authorization Server như thế nào?

Giả sử client `orders-portal` yêu cầu scope `orders:read orders:write` cho `Orders API`. Quá trình phát hành không nên sao chép nguyên chuỗi request vào token mà phải đánh giá các giới hạn:

1. **Client đăng ký hợp lệ:** client được phép yêu cầu những scope nào?
2. **Authorization grant hợp lệ:** yêu cầu dựa trên authorization code, refresh token, client credentials hay grant khác?
3. **Quyền và sự chấp thuận:** người dùng có consent hay chính sách tổ chức cho phép scope đó không?
4. **Audience/resource:** scope được cấp có ý nghĩa và được phép ở API đích không?
5. **Chính sách rủi ro:** client, tenant, phiên và thao tác có đáp ứng điều kiện bảo mật không?
6. **Phạm vi thực tế:** nếu không được cấp toàn bộ scope yêu cầu, AS phải giới hạn hoặc từ chối theo hợp đồng.

Một mô hình để hình dung là:

```text
effective_scopes =
    requested_scopes
    ∩ scopes_allowed_for_client
    ∩ scopes_authorized_by_grant_or_consent
    ∩ scopes_allowed_for_resource
    ∩ current_security_policy
```

Đây là **mô hình giao các tập quyền để hiểu thiết kế**, không phải thuật toán bắt buộc của mọi Authorization Server. Một triển khai có thể từ chối toàn bộ nếu yêu cầu vượt scope được phép, thay vì âm thầm cắt bớt. Điều cần bảo đảm: **không phát hành quyền vượt grant và chính sách được cho phép**.

### 2.1. Ví dụ: requested scope khác granted scope

Client gửi authorization request:

```http
GET /authorize?response_type=code&client_id=orders-portal&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread%20orders%3Awrite&state=<random-state>&code_challenge=<pkce-challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

Người dùng hoặc chính sách chỉ chấp thuận `orders:read`. Sau khi client đổi authorization code bằng PKCE hợp lệ, AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT-opaque-orders-read",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

Client **không được tiếp tục giả định** rằng `orders:write` đã được cấp chỉ vì ban đầu đã yêu cầu. Khi scope được cấp khác scope yêu cầu, quy tắc OAuth 2.0 yêu cầu AS phản ánh phạm vi thực tế qua trường `scope` trong token response. Nếu không có trường `scope`, client chỉ có thể suy ra theo ngữ nghĩa/hợp đồng token response được chuẩn và AS hỗ trợ; không tự suy ra một scope tùy tiện.

### 2.2. Phát hành opaque token có metadata scope

Một mô hình bản ghi **minh họa** ở Authorization Server:

```json
{
  "token_fingerprint": "<server-side-hmac>",
  "token_kind": "access_token",
  "client_id": "orders-portal",
  "grant_id": "grant-456",
  "subject_id": "user-123",
  "audience": ["orders-api"],
  "scopes": ["orders:read"],
  "status": "ACTIVE",
  "expires_at": 1796461800
}
```

Đây không phải schema bắt buộc của OAuth 2.0. AS có thể lưu scope dưới dạng tập, chuỗi hoặc cấu trúc phù hợp, nhưng khi xuất metadata theo RFC 7662, `scope` dùng chuỗi space-delimited. Một opaque token ngẫu nhiên **không cần chứa nguyên danh sách scope** để Resource Server có thể kiểm tra quyền qua introspection.

## 3. Luồng Resource Server kiểm tra scope qua introspection

Giả sử `Orders API` bảo vệ endpoint `GET /orders/123`, yêu cầu `orders:read`. Client gửi một opaque access token tới API.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Orders API / Resource Server
    participant A as Authorization Server
    participant S as Token State Store
    C->>R: GET /orders/123 + Bearer AT1
    R->>R: Xác định scope cần có: orders:read
    R->>A: POST /introspect token=AT1 (RS xác thực riêng)
    A->>S: Kiểm tra AT1, grant, TTL, revoke và metadata
    S-->>A: active, scope, aud, sub...
    A-->>R: active=true, scope="orders:read", aud="orders-api"
    R->>R: Kiểm tra active và audience trước scope
    R->>R: So scope được cấp với scope yêu cầu
    R->>R: Kiểm tra quyền user/tenant trên order 123
    R-->>C: 200 nếu đủ mọi điều kiện; không thì 401/403
```

### 3.1. Client gọi API bằng Bearer access token

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer AT1-opaque-value
```

Chỉ hình dạng hoặc chiều dài token **không** cho API biết token đã được cấp `orders:read` hay chưa. API cũng không được tin `scope` từ query string, request body hoặc header do client tự đính kèm làm bằng chứng quyền.

### 3.2. Resource Server gọi introspection

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=AT1-opaque-value&token_type_hint=access_token
```

Đây là request **Resource Server → Authorization Server** theo RFC 7662. Trường `token` là access token cần xác minh; `token_type_hint` chỉ là gợi ý tra cứu. Header Basic trong ví dụ là **credential của Resource Server**, không phải credential của client đang gọi nghiệp vụ. AS phải xác thực và phân quyền caller introspection; không cung cấp metadata mọi token cho bên bất kỳ.

### 3.3. Phản hồi với scope được cấp

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "orders-portal",
  "sub": "user-123",
  "token_type": "Bearer",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

Resource Server cần xác minh:

1. Phản hồi đến từ AS tin cậy qua kết nối TLS và đúng hợp đồng.
2. `active` là **boolean `true`**, không phải string `"true"`.
3. `aud` chứa `orders-api`; token không được cấp cho API khác.
4. `scope` chứa chính xác `orders:read`.
5. Token còn trong thời hạn và không vi phạm sender constraint nếu có.
6. Subject và tenant có quyền đọc **đơn hàng 123** trong hệ thống nghiệp vụ.

**HTTP 200 của introspection không đồng nghĩa access token hợp lệ.** Một phản hồi HTTP 200 có thể là `{"active":false}`. Ngay cả `active:true` cũng không có nghĩa token đủ scope hoặc đúng audience.

## 4. Cách đọc và so khớp scope đúng chuẩn

Scope string trong OAuth 2.0 là **danh sách các scope token phân tách bằng dấu cách**, không phải một đoạn văn để kiểm tra chuỗi con.

### 4.1. Kiểm tra bằng tập token, không dùng `contains()`

Sai:

```javascript
const granted = "orders:read-all";
const allowed = granted.includes("orders:read"); // true: cấp quyền sai!
```

Đúng: **tách các scope token rồi kiểm tra sự tồn tại chính xác**:

```javascript
function hasScope(grantedScopeString, requiredScope) {
  if (typeof grantedScopeString !== "string") return false;
  if (typeof requiredScope !== "string") return false;
  const granted = new Set(grantedScopeString.split(" "));
  return granted.has(requiredScope);
}

hasScope("orders:read orders:write", "orders:read"); // true
hasScope("orders:read-all", "orders:read");           // false
hasScope("Orders:Read", "orders:read");               // false
```

Đoạn mã trên minh họa **so khớp tên scope chính xác**; nó chưa làm nhiệm vụ xác thực token, kiểm tra cú pháp theo RFC, xử lý chuỗi rỗng/space thừa hoặc xác minh audience. Trong production cần **validate danh sách scope** trước khi đưa vào `Set`.

### 4.2. Case-sensitive là yêu cầu quan trọng

```text
orders:read  != Orders:Read
orders:read  != orders:Read
orders:read  != orders:read-all
orders:read  != orders:read:own
```

OAuth 2.0 định nghĩa scope token **case-sensitive**. Không dùng `toLowerCase()` để tự chuẩn hóa quyền của token trừ khi cả AS/Resource Server đã có một hợp đồng scope riêng rõ ràng; trong trường hợp chuẩn OAuth, việc đổi chữ hoa/thường có thể khiến token ngoài quyền được chấp nhận.

### 4.3. Dấu hai chấm không tạo phân cấp tự động

Những tên sau là **các scope độc lập** nếu hợp đồng không định nghĩa quan hệ:

```text
orders:read
orders:write
orders:read:own
orders:read:any
orders:*
```

Không được tự suy ra:

- `orders:write` mặc nhiên bao gồm `orders:read`.
- `orders:*` là wildcard bao phủ mọi scope bắt đầu bằng `orders:`.
- `orders:read:any` luôn cho phép truy cập mọi tenant.

Hệ thống có thể **chủ động định nghĩa** quy tắc kế thừa scope hoặc wildcard, nhưng phải triển khai thành **policy tường minh, đã được đánh giá bảo mật và kiểm thử đầy đủ**. Nếu không có quy tắc, nên so khớp exact token.

### 4.4. Thứ tự, trùng lặp, cú pháp không hợp lệ

Vì scope là tập quyền, hai chuỗi sau có cùng ngữ nghĩa khi các tên scope giống nhau:

```text
scope = "orders:read orders:write"
scope = "orders:write orders:read"
```

**Không so sánh nguyên văn toàn bộ chuỗi scope** để quyết định có đủ quyền hay không. Có thể biến danh sách thành tập để bỏ qua thứ tự. Nhưng phải phân biệt:

- **Dấu phân tách:** ASCII space `U+0020`, không mặc nhiên dùng dấu phẩy, dấu chấm phẩy hay mọi Unicode whitespace.
- **Scope token rỗng:** phát hiện chuỗi có nhiều dấu cách liên tiếp, dấu cách ở đầu/cuối hoặc ký tự không thuộc tập cho phép; xử lý theo parser/hợp đồng.
- **Trùng tên scope:** có thể được chuẩn hóa thành một phần tử của tập; báo log bất thường khi cần, nhưng không được nhân quyền vì token xuất hiện hai lần.
- **Tên scope không được biết:** không tự suy diễn tên gần giống; chỉ chấp nhận tên trong policy endpoint.

Lưu ý: cú pháp scope-token của RFC 6749 được giới hạn trong các khoảng ký tự ASCII cho phép; dấu cách chỉ là ký tự phân tách. API và AS cần thống nhất parser, nhất là khi có proxy hoặc thư viện tự động normalize.

## 5. Quy tắc ANY-of, ALL-of và điều kiện phức hợp

Một endpoint có thể yêu cầu một scope, nhiều scope **đồng thời** hoặc một trong nhiều scope. Đây là **chính sách API**, không phải đặc tính tự sinh ra từ OAuth 2.0.

### 5.1. ALL-of: phải có đủ mọi scope

Ví dụ `POST /orders/123/approve` yêu cầu:

```text
required_scopes = {"orders:write", "orders:approve"}
```

Nếu token chỉ có `orders:write`, API **phải từ chối** vì còn thiếu `orders:approve`.

```text
ALLOW_BY_SCOPE = all(required_scope in granted_scopes
                     for required_scope in required_scopes)
```

### 5.2. ANY-of: có ít nhất một scope phù hợp

Ví dụ API hỗ trợ hai loại quyền:

```text
required_any = {"reports:read:own", "reports:read:all"}
```

Token mang `reports:read:own` có thể vượt qua **bước scope**, nhưng API vẫn phải giới hạn báo cáo về **chính subject đang yêu cầu**. Token mang `reports:read:all` có thể được xét với chính sách dữ liệu rộng hơn, nhưng không tự bỏ qua tenant/organization.

```text
ALLOW_BY_SCOPE = any(required_scope in granted_scopes
                     for required_scope in required_any)
```

### 5.3. Kết hợp scope với ABAC/RBAC

Một biểu thức quyền thực tế có thể là:

```text
allow =
    token.active
    AND correct_issuer_and_audience(token)
    AND has_scope(token, "orders:write")
    AND subject.belongs_to_tenant(order.tenant_id)
    AND subject.can_edit_order(order.id)
    AND order.status in allowed_edit_states
```

**Scope là điều kiện cần trong các API đòi scope**, nhưng không nhất thiết là điều kiện đủ. Kiểm tra scope không thay thế phân quyền theo đối tượng (**object-level authorization**) và quyền theo thuộc tính (**ABAC**) hoặc vai trò (**RBAC**).

## 6. Scope và audience: hai cửa kiểm tra riêng

Một rủi ro phổ biến trong microservice là **token được cấp cho API A nhưng được API B chấp nhận** chỉ vì cả hai dùng một tên scope như `read`.

### 6.1. Ví dụ Orders API và Payments API

AS cấp opaque token:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders:read",
  "client_id": "orders-portal",
  "exp": 1796461800
}
```

Client gửi token này tới `Payments API`. Dù API có endpoint cũng yêu cầu quyền đọc, **Payments API phải từ chối vì audience không khớp**. Không thay thế `aud` bằng scope, và không tự gán tất cả token có scope `read` cho mọi Resource Server.

### 6.2. Tại sao nên thiết kế scope theo resource?

Việc đặt tên như `orders:read`, `payments:read` giúp giảm nhầm lẫn hơn so với chỉ `read` hoặc `write`. Tuy nhiên, **đặt tên tốt không thay thế xác minh audience**. Tài nguyên API khác nhau có thể chia sẻ một số scope theo chủ đích; khi đó hệ thống vẫn phải kiểm tra token được cấp cho tài nguyên nào.

RFC 8707 cung cấp tham số `resource` để chỉ định Resource Server trong authorization/token request, nếu AS hỗ trợ. AS cần kiểm tra scope trong **ngữ cảnh resource/audience được phép** và chỉ cấp token cho đích phù hợp.

### 6.3. Phân quyền đa tenant

Nếu token có `scope=orders:read` và `aud=orders-api`, vẫn còn câu hỏi: **đơn hàng thuộc tenant nào?**

- AS có thể gắn tenant vào metadata đáng tin và giới hạn scope/grant theo tenant.
- API có thể tra quyền subject/tenant trong hệ thống nghiệp vụ.
- Endpoint cần kiểm tra resource thuộc tenant mà subject/client được phép truy cập.

Không tin `tenant_id` từ query/body của client thay cho ràng buộc được xác minh. Không dùng scope có tên giống tenant làm bằng chứng duy nhất cho quyền truy cập toàn bộ dữ liệu tenant.

## 7. Thông tin scope trong RFC 7662: trường tùy chọn và `active:false`

Trong introspection response, **`active` là trường bắt buộc**. Trường **`scope` là tùy chọn**, mô tả phạm vi quyền của token nếu AS công bố.

### 7.1. Token active có scope

```json
{
  "active": true,
  "token_type": "Bearer",
  "scope": "orders:read",
  "aud": "orders-api",
  "exp": 1796461800
}
```

API đòi `orders:read` có thể tiếp tục kiểm tra các điều kiện khác.

### 7.2. Token active nhưng thiếu scope

```json
{
  "active": true,
  "aud": "orders-api",
  "exp": 1796461800
}
```

Phản hồi này **không tự vi phạm RFC 7662**, nhưng đối với endpoint yêu cầu `orders:read`, API **không có bằng chứng token chứa scope đó**. Lựa chọn an toàn là **từ chối**, trừ khi có nguồn quyền đáng tin hoặc hợp đồng AS/API cụ thể được thiết kế để thay thế thông tin scope.

Không tự mặc định rằng `scope` thiếu nghĩa là “được phép tất cả”. Cũng không mặc định đây là token của người dùng quản trị hay token không giới hạn.

### 7.3. Token inactive

```json
{
  "active": false
}
```

Đây là phản hồi chuẩn. Resource Server **từ chối token trước khi xét scope**; AS không bắt buộc tiết lộ scope cho token không còn hoạt động. Không giữ lại `scope` từ cache cũ rồi sử dụng để phủ định `active:false` đã nhận mới.

### 7.4. Scope sai kiểu hoặc giá trị bất thường

```json
{"active": true, "scope": ["orders:read"]}
```

```json
{"active": true, "scope": null}
```

```json
{"active": true, "scope": "orders:read,orders:write"}
```

Trong ngữ cảnh RFC 7662, `scope` được biểu diễn bằng **string space-delimited**, không phải JSON array. Những định dạng khác chỉ được dùng khi có **profile/hợp đồng mở rộng riêng**. Nếu parser chấp nhận cả array/CSV không kiểm soát, hai dịch vụ có thể hiểu quyền khác nhau và dẫn đến cấp quyền sai.

**Không ép kiểu tùy tiện** từ object/array/null sang string rồi kiểm tra substring. Với token metadata quan trọng cho bảo mật, lỗi schema phải dẫn tới từ chối an toàn và giám sát.

## 8. Xử lý HTTP 401 và 403: `invalid_token` so với `insufficient_scope`

Resource Server cần phân biệt **token không hợp lệ** với **token hợp lệ nhưng thiếu quyền**. RFC 6750 quy định cơ chế Bearer và định nghĩa lỗi `insufficient_scope`.

| Trường hợp | Ý nghĩa | HTTP điển hình từ API |
|---|---|---|
| Không có bearer token ở endpoint yêu cầu token | Chưa cung cấp thông tin xác thực | `401 Unauthorized` |
| Introspection trả `active:false` | Token không hoạt động | `401` với `invalid_token` khi phù hợp |
| Token hết hạn, sai issuer/audience hoặc không đúng cơ chế sử dụng | Token không được chấp nhận cho API này | Thường `401` |
| Token `active:true`, đúng audience nhưng thiếu scope | Token hợp lệ về mặt xác thực nhưng **không đủ quyền** | **`403 Forbidden`**, có thể `insufficient_scope` |
| Token đủ scope nhưng subject không được xem object | Quyền nghiệp vụ không đủ | `403` hoặc `404` theo chính sách bảo vệ thông tin |
| Introspection timeout/5xx, không có cache hợp lệ | Không thể xác minh trạng thái | Lỗi dịch vụ, ví dụ `503`, **không** mặc định `401` |
| Introspection HTTP 401 vì Resource Server xác thực sai với AS | Lỗi credential nội bộ của API | Lỗi tích hợp/hạ tầng, không kết luận token người dùng bị thu hồi |

### 8.1. Ví dụ thiếu token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

### 8.2. Ví dụ token không hợp lệ

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

### 8.3. Ví dụ token hợp lệ nhưng không đủ scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
```

Tham số `scope` trong header là **gợi ý về scope cần thiết** khi phù hợp. RFC 6750 cho phép Resource Server cung cấp thông tin về scope cần có; không nhất thiết lộ đầy đủ cấu trúc phân quyền nội bộ cho mọi caller. Nếu endpoint có các nhánh chính sách phức tạp, hạn chế thông tin trả về để không tiết lộ vai trò, tài nguyên hoặc trạng thái người dùng.

**Không để client tự sửa token hoặc thêm `scope=orders:write` vào API request để vượt qua lỗi `insufficient_scope`.** Client phải thực hiện luồng cấp quyền phù hợp nếu cần quyền mới; refresh grant đơn thuần không được mở rộng vượt quyền đã được grant.

## 9. Scope và refresh token: không nâng quyền qua refresh

Trong OAuth 2.0, một refresh token có thể giúp client xin access token mới mà không phải bắt người dùng cấp quyền lại mỗi lần token hết hạn. Nhưng **refresh token không cho phép client tự tăng phạm vi quyền**.

### 9.1. Minh họa refresh grant

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<opaque-refresh-token>&scope=orders%3Aread
```

AS kiểm tra client, trạng thái RT, grant, thời hạn, rotation/sender constraint theo chính sách và **phạm vi scope đã được cấp**. Theo RFC 6749, scope client yêu cầu trong refresh grant **không được vượt phạm vi đã grant ban đầu**; nếu client không gửi scope, ngữ nghĩa mặc định dựa trên phạm vi ban đầu đã cấp, nhưng AS vẫn có thể áp dụng chính sách hiện hành để từ chối hoặc giới hạn quyền.

Ví dụ:

```text
Grant ban đầu:          orders:read
Refresh xin:            orders:read
Kết quả được phép:      cấp AT mới với orders:read nếu grant còn hợp lệ

Grant ban đầu:          orders:read
Refresh xin:            orders:read orders:write
Kết quả:                TỪ CHỐI yêu cầu nâng quyền
```

Nếu người dùng cần `orders:write`, ứng dụng phải có **authorization grant mới hoặc cập nhật grant hợp lệ** theo mô hình của AS, không âm thầm mở rộng scope bằng RT cũ.

### 9.2. Quyền bị thu hẹp sau khi grant đã cấp

Giả sử quản trị viên thu hồi quyền ghi của nhân viên. Dù refresh token cũ còn hạn, AS có thể kiểm tra chính sách hiện tại và:

- Cấp access token mới với scope hẹp hơn, nếu hợp đồng cho phép.
- Từ chối làm mới hoặc yêu cầu cấp quyền lại.
- Thu hồi grant/RT/AT liên quan nếu chính sách cần khóa quyền.

**Các access token đã phát hành trước khi giảm scope không tự mất quyền chỉ vì token mới bị downscope.** Muốn thu hẹp quyền đang được chấp nhận, cần trạng thái revocation/introspection hoặc kiểm tra quyền nghiệp vụ động phù hợp; cache API có thể tạo độ trễ.

## 10. Pseudocode kiểm tra scope ở Resource Server

Đoạn sau là **giả mã kiến trúc**. Trong sản phẩm thật, phần gọi introspection, TLS, client authentication, sender proof, parsing scope và quyền nghiệp vụ phải được triển khai bằng thư viện và policy đáng tin cậy.

```text
authorize_request(http_request, required_scope, object_id):
    token = extract_single_bearer_token(http_request)
    if token missing_or_malformed:
        return HTTP_401

    result = introspect_or_reuse_current_verified_cache(
        token,
        configured_authorization_server,
        resource_server_credentials
    )

    if result.network_error or result.http_5xx or result.http_429:
        return HTTP_503
    if result.introspection_client_auth_failed:
        audit_internal_credential_failure()
        return HTTP_503
    if result.http_status != 200 or malformed_json(result.body):
        return HTTP_503

    meta = result.body
    if type(meta.active) != BOOLEAN:
        return HTTP_503
    if meta.active == false:
        return HTTP_401

    if not trusted_issuer_and_expected_audience(meta, "orders-api"):
        return HTTP_401
    if not valid_expiry_and_token_type(meta):
        return HTTP_401
    if sender_binding_required(meta) and not verify_current_proof(http_request, meta):
        return HTTP_401

    if type(meta.scope) != STRING:
        return DENY_MISSING_OR_INVALID_SCOPE
    granted = parse_and_validate_oauth_scope_tokens(meta.scope)
    if granted malformed:
        return DENY_INVALID_SCOPE_METADATA

    if not granted.contains_exact(required_scope):
        return HTTP_403_INSUFFICIENT_SCOPE

    if not principal_can_access_object(meta.subject, object_id):
        return HTTP_403_OR_404_BY_POLICY

    return ALLOW
```

Ở đây, `active:true` là **điều kiện cần**, nhưng API còn phải kiểm tra audience và scope. Giả mã yêu cầu scope vì đây là endpoint có `required_scope`; endpoint khác không đòi scope có thể có hợp đồng xác minh khác. Không biến `DENY_MISSING_OR_INVALID_SCOPE` thành một mã lỗi duy nhất bắt buộc của RFC: API có thể phân biệt lỗi token/contract theo tình huống.

### 10.1. Ví dụ Java: parse scope thành tập quyền

Ví dụ sau tập trung vào **cú pháp và so khớp chính xác**, không gồm xác thực token. Nó chỉ cho phép các ký tự ASCII hợp lệ với scope-token của RFC 6749, không dùng Unicode normalization hay dấu phẩy làm delimiter.

```java
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;

public final class OAuthScopes {
    private OAuthScopes() {}

    public static Set<String> parse(String input) {
        if (input == null) {
            throw new IllegalArgumentException("Missing scope");
        }
        if (input.isEmpty()) {
            return Collections.emptySet();
        }
        String[] tokens = input.split(" ", -1);
        Set<String> result = new HashSet<>();
        for (String value : tokens) {
            if (value.isEmpty() || !isValidScopeToken(value)) {
                throw new IllegalArgumentException("Malformed scope string");
            }
            result.add(value); // exact case-sensitive equality
        }
        return Collections.unmodifiableSet(result);
    }

    private static boolean isValidScopeToken(String token) {
        for (int i = 0; i < token.length(); i++) {
            char c = token.charAt(i);
            boolean valid = c == '!' ||
                    (c >= '#' && c <= '[') ||
                    (c >= ']' && c <= '~');
            if (!valid) return false;
        }
        return true;
    }

    public static boolean hasAll(Set<String> granted, Set<String> needed) {
        return granted.containsAll(needed);
    }

    public static boolean hasAny(Set<String> granted, Set<String> alternatives) {
        return alternatives.stream().anyMatch(granted::contains);
    }

    public static void main(String[] args) {
        Set<String> granted = parse("orders:read inventory:read");
        System.out.println(granted.contains("orders:read")); // true
        System.out.println(granted.contains("orders:write")); // false
        System.out.println(granted.contains("Orders:Read"));  // false
        System.out.println(hasAll(granted, Set.of("orders:read"))); // true
    }
}
```

**Cần lưu ý:**

- `Set.contains` kiểm tra chính xác tên scope, không kiểm tra substring.
- `String.split(" ", -1)` giúp phát hiện các phần rỗng do dấu cách thừa; ví dụ cố ý **từ chối** dữ liệu không chuẩn thay vì âm thầm sửa.
- Quy tắc ký tự đang dùng là các khoảng ASCII trong định nghĩa `scope-token`; hệ thống có thể có quy tắc tên scope riêng **hẹp hơn**.
- `Set.of(...)` yêu cầu Java 9 trở lên; nếu chạy Java 8, thay bằng cơ chế tạo set tương đương.
- Ví dụ chưa kiểm tra `active`, audience, expiry, client/grant state hoặc quyền nghiệp vụ — tất cả vẫn bắt buộc theo policy API.

## 11. Cache kết quả introspection có scope: lợi ích và rủi ro

Với opaque token, mỗi lần API gọi AS để introspect sẽ có thêm network round-trip. Resource Server có thể cache kết quả `active:true` cùng `scope` và `aud` nhằm giảm tải, nhưng **cache scope là cache quyết định quyền có thời hạn**, không phải lưu vĩnh viễn danh sách quyền.

### 11.1. Cache dương

Ví dụ AS trả:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

TTL dương có thể được giới hạn:

```text
cache_ttl = min(policy_cache_ttl, max(0, token_exp - now))
```

Giả sử policy cache là **15 giây**, token chỉ còn **4 giây**: không cache kết quả dương quá 4 giây. Nếu `exp` vắng mặt, cần TTL giới hạn độc lập hoặc từ chối theo hợp đồng bắt buộc biết thời hạn.

Cache key nên liên kết **token + issuer AS đáng tin + Resource Server/điều kiện policy thích hợp**. Có thể dùng fingerprint/HMAC để không lưu raw bearer token trong key dễ quan sát. Không chia sẻ tùy tiện một kết quả introspection của Payments API cho Orders API nếu thông tin caller/audience được AS giới hạn theo Resource Server.

### 11.2. Cache cũ sau khi thay đổi quyền

Ví dụ:

```text
09:00:00  AS introspect AT1: active=true, scope="orders:read orders:write"
09:00:01  Orders API cache kết quả trong 30 giây
09:00:05  Quản trị viên thu hồi quyền ghi
09:00:06  API vẫn còn cache active=true với orders:write
09:00:31  Cache hết hạn, introspection mới phản ánh policy/revoke
```

Nếu hệ thống cần vô hiệu `orders:write` trong tối đa **5 giây**, cache 30 giây như ví dụ là **không phù hợp** trừ khi có invalidation đáng tin hoặc API kiểm tra lại tại thời điểm thao tác nhạy cảm.

Để hạn chế độ trễ thu hồi, có thể giảm TTL, phát sự kiện xóa cache hoặc kiểm tra quyền động. Việc AS thu hồi grant **không tự sửa mọi kết quả `active:true` mà API đã cache**.

### 11.3. Lỗi introspection: không tự cho phép bằng scope cũ đã hết TTL

Nếu AS timeout, trả `5xx` hoặc không thể xác minh token:

- Chỉ dùng cache dương **còn hạn** nếu policy cho phép.
- Không kéo dài TTL vì muốn bảo toàn availability.
- Không coi lỗi AS là `active:false` có căn cứ; đó là **lỗi xác minh**, cần xử lý riêng.
- Nếu không có kết quả còn hạn, **fail closed** và trả lỗi dịch vụ thích hợp, ví dụ `503`.

Quy tắc này đặc biệt quan trọng với scope nhạy cảm như `payments:create` hoặc `admin:manage`. Một token có scope đã được cache từ lâu không phải bằng chứng vĩnh viễn.

## 12. Thu hồi, khóa client và scope đã cấp

### 12.1. Thu hồi access token

AS có thể đánh dấu opaque access token `REVOKED` và introspection tiếp theo trả:

```json
{"active": false}
```

Resource Server phải từ chối **trước khi kiểm tra scope**. Việc token trước đó từng có `scope=orders:read` không giúp nó vượt qua `active:false`.

### 12.2. Thu hồi refresh token hoặc grant

Thu hồi refresh token ngăn client dùng RT đó xin AT mới. Nhưng **access token đã phát hành có thể vẫn còn hiệu lực** nếu chính sách AS không liên kết hành vi revoke RT với AT cũ. Nếu yêu cầu khóa quyền nhanh, cần chính sách revoke AT, grant-state gating hoặc invalidation phù hợp.

### 12.3. Client disabled

Nếu `client_id=orders-portal` bị disable, AS nên chặn token issuance mới theo chính sách. Còn các access token đã phát hành có bị `active:false` ngay hay không phụ thuộc vào **cơ chế token-state** mà sản phẩm chọn: revoke trực tiếp, gating theo client state hoặc chỉ chặn issuance. Resource Server không nên tự suy luận trạng thái client từ `client_id` đơn thuần.

### 12.4. Không dựa vào scope của client thay cho scope của token

Một client có thể được cấu hình **cho phép yêu cầu** `orders:read` và `orders:write`, nhưng token cụ thể chỉ được grant `orders:read`. Resource Server phải kiểm tra **scope gắn với token đó**, không lấy danh sách `allowed_scopes` tối đa của client rồi coi toàn bộ là quyền token.

## 13. Scope và mô hình token opaque/JWT

| Khía cạnh | Opaque access token | JWT access token được ký |
|---|---|---|
| Vị trí metadata scope | Thường lưu ở AS/token store | Có thể nằm trong claims của JWT |
| API lấy scope bằng cách nào? | Introspection/nguồn trạng thái tin cậy | Chỉ đọc sau khi kiểm tra chữ ký, thuật toán, issuer, audience, expiry và profile |
| Phạm vi quyền | Phải được cấp theo grant và chính sách | Tương tự |
| Cần kiểm tra audience? | Có | Có |
| Cần kiểm tra quyền trên object? | Có | Có |
| Thay đổi scope sau phát hành | AS có thể revoke/đổi trạng thái; API chịu ảnh hưởng cache | Thường cần TTL ngắn hoặc cơ chế tra trạng thái/revoke bổ sung |

Đừng nhầm **token có ba phần phân tách bằng dấu chấm** với bằng chứng có scope hợp lệ: JWT phải được xác minh đầy đủ trước khi tin claims. Ngược lại, opaque token có thể có `scope` chính xác ở metadata AS nhưng API vẫn phải introspect để biết token còn active.

**Không dùng ID token trong OIDC để gọi API** chỉ vì ID token chứa một thuộc tính trông giống scope. ID token dùng cho kết quả xác thực với client, còn API yêu cầu access token theo hợp đồng OAuth.

## 14. Tình huống thực tế: API nhiều quyền, nhiều tenant

Một nền tảng có `Orders API`, `Payments API` và ba nhóm người dùng:

- **Nhân viên bán hàng:** được đọc đơn hàng của tenant mình.
- **Trưởng nhóm:** có thể phê duyệt đơn hàng trong phạm vi phân công.
- **Tài chính:** có quyền xử lý thanh toán qua Payments API khi đủ chính sách.

Giả định hợp đồng:

```text
GET  /orders/{id}          -> scope orders:read
POST /orders/{id}/approve  -> scope orders:approve
POST /payments             -> scope payments:create

Mỗi request còn phải đúng audience, tenant và object-level policy.
```

AS cấp cho `sales-portal` một opaque token:

```json
{
  "active": true,
  "sub": "employee-100",
  "client_id": "sales-portal",
  "aud": "orders-api",
  "scope": "orders:read orders:approve",
  "exp": 1796461800
}
```

| Request | Kiểm tra scope | Kiểm tra bổ sung | Kết quả |
|---|---|---|---|
| `GET /orders/123` thuộc tenant của subject | Có `orders:read` | Đúng audience, tenant, quyền đọc | Cho phép |
| `GET /orders/999` thuộc tenant khác | Có `orders:read` | **Sai tenant** | Từ chối dù scope đủ |
| `POST /orders/123/approve` trong hạn mức | Có `orders:approve` | Subject được phê duyệt đơn này? | Cho phép nếu đủ điều kiện |
| `POST /orders/555/approve` ngoài phạm vi phân công | Có `orders:approve` | **Không đủ quyền nghiệp vụ** | Từ chối |
| `POST /orders/123` cần `orders:write` | **Thiếu scope** | Không cần cấp quyền ghi | 403 / `insufficient_scope` |
| `POST /payments` bằng token Orders | Scope không có `payments:create` | **Sai audience** | Từ chối tại Payments API |
| Gọi Orders API sau khi AT bị revoke | Không cần xét scope | `active:false` | 401 / `invalid_token` |
| AS outage và cache đã hết TTL | Không có scope mới đáng tin | Không xác minh được token | Fail closed / lỗi dịch vụ |

Tình huống cho thấy **scope là hàng rào phân quyền ở mức token**, nhưng không đủ để quyết định một request nhiều tenant hoặc một hành động có quy tắc phê duyệt.

## 15. Ma trận kiểm thử kiểm tra scope

Một bộ test nên bao gồm cả đường **AS phát hành token** và đường **Resource Server sử dụng token**:

| Ca kiểm thử | Đầu vào | Kỳ vọng |
|---|---|---|
| Scope đúng | `scope="orders:read"`, request cần `orders:read` | Qua bước scope |
| Thiếu scope | `scope="orders:read"`, cần `orders:write` | Từ chối, thường `403 insufficient_scope` |
| Chuỗi con giả | `scope="orders:read-all"`, cần `orders:read` | Từ chối |
| Khác case | `scope="Orders:Read"`, cần `orders:read` | Từ chối |
| Đảo thứ tự | `scope="orders:write orders:read"` | Không làm thay đổi tập scope |
| Scope lặp | `scope="orders:read orders:read"` | Chuẩn hóa hoặc xử lý theo parser, không tự tăng quyền |
| Space thừa/Unicode whitespace | `scope="orders:read  orders:write"` hoặc tab | Parser xử lý chặt theo contract, không suy diễn quyền |
| Chuỗi scope dùng comma | `scope="orders:read,orders:write"` | Không tự xem là hai scope |
| Scope wildcard | `scope="orders:*"` | Không mặc định bao phủ `orders:write` |
| API yêu cầu hai scope | Granted chỉ có một trong hai | Từ chối khi chính sách ALL-of |
| API cho phép hai lựa chọn | Granted có một tên trong ANY-of | Qua bước scope, còn phải xét quyền nghiệp vụ |
| Sai audience | Token có scope đúng nhưng `aud=payments-api` | Orders API từ chối |
| Sai tenant | Scope đúng, object ở tenant khác | Từ chối |
| Introspection `active:false` | Response không có scope | Từ chối token |
| Introspection thiếu `scope` | Active nhưng endpoint đòi scope | Từ chối khi không có hợp đồng thay thế đáng tin |
| `scope` array/null | Sai kiểu RFC 7662 | Từ chối/lỗi schema |
| Introspection timeout | Không có cache dương còn hạn | Fail closed, trả lỗi dịch vụ |
| Cache có scope đã bị thu hồi | AS revoke/grant giảm quyền | Đo trễ; hết cache TTL hoặc invalidation phải từ chối |
| Client chỉ xin read nhưng AS cấp cả write | Vượt grant | Phải bị kiểm soát ở Authorization Server |
| Refresh xin scope rộng hơn grant | RT grant chỉ có `orders:read` | AS từ chối nâng quyền |

Nên chạy các kiểm thử với **nhiều AS instance và nhiều Resource Server**; kiểm tra cả tầng gateway/sidecar để tránh tình trạng chính sách scope không nhất quán theo đường truy cập. Khi thay đổi tên scope, cần migration rõ ràng để tránh một API diễn giải tên cũ theo quyền mới.

## 16. Các lỗi triển khai thường gặp

**“`active:true` là đủ để vào API.”** Sai. Token còn hoạt động nhưng có thể sai audience, thiếu scope hoặc không có quyền trên đối tượng cụ thể.

**“Dùng `String.contains("orders:read")` là cách kiểm tra scope.”** Sai. Scope `orders:read-all` chứa chuỗi con nhưng không phải cùng tên scope.

**“`orders:write` mặc nhiên chứa `orders:read`.”** Sai nếu AS/API chưa định nghĩa và kiểm thử quan hệ này. OAuth 2.0 không tự áp dụng phân cấp theo tên.

**“`orders:*` là wildcard theo chuẩn OAuth.”** Sai. Đây chỉ là một tên scope; wildcard chỉ tồn tại khi triển khai định nghĩa.

**“`scope` là role của người dùng.”** Sai. Scope là quyền cấp cho token/client trong ngữ cảnh grant; vai trò và quyền nghiệp vụ của subject có thể khác.

**“Token có `orders:read` đọc được đơn hàng của mọi tenant.”** Sai. API phải kiểm tra tenant và quyền object-level.

**“Scope đã khai báo trong client registration chính là scope token được cấp.”** Sai. Client có thể yêu cầu nhiều quyền tối đa, nhưng token cụ thể chỉ có tập scope đã grant.

**“Refresh token có thể xin bất kỳ scope mới nào.”** Sai. Refresh grant không được nâng quyền vượt authorization grant ban đầu.

**“Khi API không nhận được `scope` từ introspection, cứ coi là full access.”** Sai. Endpoint có scope bắt buộc cần bằng chứng đáng tin về quyền; thiếu trường không đồng nghĩa wildcard.

**“Thu hồi scope ở AS làm mọi cache API đổi ngay.”** Sai. Cache introspection dương có thể tiếp tục giữ metadata trước khi hết TTL hoặc nhận invalidation.

**“Bearer token dài, khó đoán là đủ an toàn để bỏ qua scope.”** Sai. Entropy chống đoán token, không giới hạn thao tác được phép.

**“Introspection timeout tức là scope trống, cứ trả 403 cho client.”** Sai. Timeout là **không thể xác minh**, khác với token hoạt động nhưng thiếu quyền. Nếu không có cache tin cậy còn hạn, fail closed và trả lỗi dịch vụ phù hợp.

## 17. Checklist triển khai

1. **Định nghĩa scope catalog** theo từng Resource Server/endpoint và phạm vi grant; quy tắc tên scope được mô tả rõ.
2. **Authorization Server giới hạn scope** theo client, grant, consent, resource/audience và chính sách hiện hành.
3. **Token response phản ánh scope thực tế** khi khác scope client yêu cầu; client không suy đoán đã được cấp toàn bộ.
4. **Opaque token có metadata scope đáng tin** ở AS/token store, được quản lý cùng TTL, audience, client và trạng thái thu hồi.
5. **Resource Server nhận đúng access token**, không dùng refresh token hoặc ID token làm credential API.
6. **Introspection endpoint đáng tin**, có TLS, caller authentication/authorization và không log raw token.
7. **Kiểm tra `active` trước scope**, rồi kiểm tra đúng issuer, audience, hạn và loại token/sender proof nếu có.
8. **Parse scope đúng định dạng**, so khớp exact và case-sensitive; không dùng substring hoặc suy ra wildcard/hierarchy.
9. **Xác định ALL-of/ANY-of rõ ràng** cho endpoint; không tạo quyền mặc định từ tên scope.
10. **Kiểm tra quyền nghiệp vụ và tenant/object** sau bước scope; tránh BOLA/IDOR.
11. **Xử lý thiếu scope theo hợp đồng**: endpoint cần scope mà không có dữ kiện đáng tin thì từ chối.
12. **Phân biệt 401 và 403**, sử dụng `insufficient_scope` khi phù hợp và không tiết lộ metadata nhạy cảm.
13. **Refresh không tăng scope ngoài grant**; các quyền bị thu hồi cần được phản ánh qua AS/token policy.
14. **Cache introspection có TTL giới hạn**, không vượt `exp` và mục tiêu thu hồi; hỗ trợ invalidation khi cần.
15. **Lỗi AS không dẫn tới quyền mặc định**; fail closed khi không có kết quả xác minh còn hạn.
16. **Kiểm thử âm tính** cho scope giả, khác case, wildcard, sai audience, thiếu quyền dữ liệu và token revoke.

## 18. Kết luận

**Kiểm tra scope quyền** trong OAuth 2.0 là quá trình đối chiếu **tập scope thực sự được cấp cho access token** với **quyền mà Resource Server yêu cầu tại từng endpoint**. Với opaque token, tập quyền này thường được Authorization Server quản lý và công bố qua introspection; Resource Server phải so khớp scope **chính xác, có phân biệt chữ hoa/chữ thường**, không dùng substring hoặc tự suy diễn phân cấp từ tên token.

Một quyết định truy cập an toàn cần kết hợp **token `active`, audience đúng, scope đủ, thời hạn hợp lệ, ràng buộc người giữ token nếu có, tenant và quyền nghiệp vụ trên đối tượng cụ thể**. Khi quyền hoặc trạng thái thay đổi, hệ thống còn phải xử lý **thu hồi, cache introspection và sự cố AS** theo hướng fail closed. Scope giúp thực thi **least privilege**, nhưng chỉ là một lớp trong cơ chế ủy quyền tổng thể.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0, mục 3.3 về scope, mục 5.1 về token response và mục 6 về refresh token), RFC 6750 (Bearer Token Usage, `insufficient_scope`), RFC 7009 (Token Revocation), RFC 7662 (OAuth 2.0 Token Introspection), RFC 8707 (Resource Indicators), RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens), RFC 9449 (DPoP), RFC 9700 (OAuth 2.0 Security Best Current Practice).
