# Scope mặc định trong OAuth 2.0 và opaque access token

**Scope mặc định** (*default scope*) là phạm vi quyền mà **Authorization Server (AS)** có thể áp dụng khi OAuth client **không gửi tham số `scope` trong một yêu cầu mà tham số này được phép bỏ qua**. Đây là một quyết định chính sách cấp quyền của AS, **không phải một danh sách quyền cố định do OAuth 2.0 quy định** và cũng **không phải giấy phép tự động truy cập mọi API**.

Trong hệ thống cấp **opaque access token**, scope thực sự được cấp thường nằm ở metadata do AS quản lý thay vì nằm trong chuỗi token mà Resource Server (RS) có thể đọc. RS sử dụng **introspection** theo RFC 7662 hoặc nguồn kiểm tra đáng tin cậy tương đương để biết token đang hoạt động và scope nào được AS công bố, sau đó kiểm tra quyền phù hợp với endpoint.

Bài thuộc chương **Scope** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Trọng tâm là cơ chế xác định scope khi request **không yêu cầu scope tường minh**; phân biệt mặc định, yêu cầu và thực tế được cấp; thiết kế chính sách least privilege theo client, grant, tenant và resource; cùng các ảnh hưởng đến audience, thời hạn, thu hồi, caching và khả năng chịu lỗi.

> **Quy tắc quan trọng:** **Không gửi `scope` không có nghĩa được cấp tất cả scope.** Theo RFC 6749 mục 3.3, khi client bỏ qua `scope` ở những request liên quan, AS **phải áp dụng một giá trị mặc định được xác định trước hoặc từ chối request với lỗi `invalid_scope`**. Mặc định là chính sách phải được định nghĩa và công bố rõ, không phải suy luận tùy tiện tại RS.

## 1. Phân biệt scope được yêu cầu, scope mặc định và scope được cấp

Các thuật ngữ sau dễ bị dùng lẫn:

| Thuật ngữ | Ý nghĩa | Ai quyết định? |
|---|---|---|
| **Requested scopes** | Tập scope client **xin** trong request OAuth | Client yêu cầu, AS kiểm tra |
| **Default scopes** | Tập scope **AS chọn theo chính sách** khi request bỏ qua scope | AS, dựa trên cấu hình/chính sách |
| **Allowed scopes** | Tập scope tối đa client, grant, resource hoặc tenant **được phép xin/cấp** | AS và quản trị chính sách |
| **Granted scopes** | Tập scope **thực sự được cấp** sau đánh giá client, resource owner và chính sách | AS |
| **Required scopes** | Tập scope một **API endpoint đòi hỏi** để thực hiện thao tác | RS |
| **Effective authorization** | Quyết định cho phép request sau khi kiểm tra token, audience, scope và quyền nghiệp vụ | RS / policy engine |

Ví dụ: client `storefront-web` được phép xin `orders:read` và `orders:write`, nhưng cấu hình mặc định chỉ cấp `orders:read`.

```text
Client được phép yêu cầu:
    orders:read
    orders:write

Scope mặc định của AS cho client + Orders API:
    orders:read

Yêu cầu OAuth:
    không có tham số scope

Token được cấp:
    scope = "orders:read"

Orders API, GET /orders/42:
    yêu cầu orders:read -> có thể tiếp tục kiểm tra ACL

Orders API, PATCH /orders/42:
    yêu cầu orders:write -> từ chối do thiếu scope
```

**Allowed scopes là giới hạn trên, không phải scope mặc định.** Nếu AS lấy toàn bộ allowed scopes làm mặc định mà không xét ngữ cảnh, một client chỉ muốn đọc có thể nhận quyền ghi/xóa không cần thiết.

### Scope không phải audience

Scope mô tả **phạm vi hành động** được ủy quyền; **audience** (`aud`) mô tả **Resource Server mà token dành cho**.

Ví dụ:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "client_id": "storefront-web",
  "sub": "user-123"
}
```

Token trên có thể được xem xét ở Orders API. Nhưng nếu mang tới Billing API, nó phải bị từ chối vì không có audience thích hợp, **ngay cả khi Billing API cũng tình cờ định nghĩa một scope có tên `orders:read`**.

## 2. Tiêu chuẩn OAuth 2.0 nói gì về scope mặc định?

**RFC 6749, mục 3.3** quy định:

- `scope` là tham số tùy chọn ở những điểm mà giao thức cho phép yêu cầu scope.
- Scope là danh sách **chuỗi phân tách bởi ký tự space**; mỗi giá trị scope do AS định nghĩa theo chính sách.
- AS có thể chấp nhận, giới hạn hoặc từ chối phạm vi quyền client xin.
- **Nếu phạm vi được cấp khác phạm vi được yêu cầu**, AS phải thông báo bằng tham số `scope` trong token response theo quy tắc OAuth.
- **Nếu client bỏ qua tham số `scope`**, AS phải xử lý request bằng **giá trị mặc định xác định trước** hoặc **từ chối bằng `invalid_scope`**.
- AS nên công bố các yêu cầu và giá trị mặc định (nếu có) để client tích hợp đúng.

Các quy tắc này **không** định nghĩa một scope mặc định toàn cầu như `read`, `profile` hay `*`. Tên và ngữ nghĩa scope phải được quản lý theo từng hệ thống.

### Ba tình huống không nên đánh đồng

| Request | Ý nghĩa | Hướng xử lý |
|---|---|---|
| **Không có trường `scope`** | Client không chỉ rõ phạm vi trong request | AS dùng default được xác định hoặc trả `invalid_scope` |
| **Có `scope=orders:read`** | Client yêu cầu tường minh một scope | AS kiểm tra và quyết định cấp/giới hạn/từ chối |
| **Có `scope=` rỗng** | Client gửi tham số nhưng giá trị rỗng | Cần quy tắc parser/chính sách rõ: từ chối `invalid_scope` hoặc xử lý theo hợp đồng; không tự mặc định đây là toàn quyền |

Về mặt bảo mật và vận hành, nên **phân biệt “tham số vắng mặt” với “tham số hiện diện nhưng rỗng”** ngay ở lớp nhận request. Không âm thầm chuyển request chứa scope không hợp lệ thành cấp quyền rộng hơn; nếu hệ thống định nghĩa cách xử lý scope rỗng như một trường hợp mặc định thì phải công bố và kiểm thử chính xác hành vi đó.

**Lưu ý ngữ nghĩa:** Không gửi `scope` **không giống** gửi một scope tên `default`. `default` chỉ là một chuỗi scope thật nếu AS đã định nghĩa nó; thông thường “default scope” là chính sách chọn các scope khi tham số bị bỏ qua.

## 3. Scope mặc định được áp dụng ở bước nào của các grant?

Không phải mọi request OAuth đều có cùng thời điểm lựa chọn scope. Cần đọc đúng hợp đồng từng grant.

| Luồng hoặc request | Tham số `scope` trong quy trình | Thời điểm xác định quyền |
|---|---|---|
| **Authorization code grant** | `scope` có thể được yêu cầu ở **authorization request** | AS quyết định scope trong bước ủy quyền và gắn với authorization code |
| **Đổi authorization code lấy token** | Token request `grant_type=authorization_code` **không có tham số `scope` để tùy ý xin thêm quyền** theo cấu trúc chuẩn | AS cấp token từ ngữ cảnh quyền đã ràng buộc với code |
| **Client credentials grant** | `scope` là tham số tùy chọn của token request | AS áp default hoặc trả `invalid_scope` nếu client bỏ qua; còn phải kiểm tra chính sách client/resource |
| **Refresh token grant** | `scope` có thể được gửi để yêu cầu **thu hẹp** scope | Nếu bỏ qua, phạm vi được coi bằng scope ban đầu của grant; không dùng default rộng hơn |
| **Các grant khác/extension** | Tùy giao thức và profile áp dụng | Theo hợp đồng AS, nhưng không được tự mở rộng quyền trái phép |

**Chi tiết dễ sai:** Ở **refresh token grant**, RFC 6749 mục 6 nêu nếu client bỏ qua `scope` thì nó được coi bằng **scope đã được cấp ban đầu**, không phải một tập default mới của môi trường. Nếu có gửi `scope`, tập đó **không được chứa scope chưa được cấp ban đầu** và có thể là tập con. Đây là một trường hợp chuyên biệt quan trọng khi triển khai.

Một luồng thực tế:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant S as Policy / Token Store
    participant R as Orders API
    C->>A: Authorization request (không có scope)
    A->>S: Xác định default theo client, grant, resource
    S-->>A: orders:read
    A->>A: Xác thực/ủy quyền theo chính sách
    A-->>C: Authorization code qua redirect
    C->>A: Đổi code qua token endpoint + PKCE
    A->>S: Đọc phạm vi được gắn với code
    A-->>C: Opaque access token, scope được cấp
    C->>R: GET /orders/42 + Bearer token
    R->>A: Introspection nếu cần
    A-->>R: active:true, scope:orders:read, aud:Orders API
    R->>R: Kiểm tra scope + quyền trên đơn hàng
    R-->>C: Cho phép hoặc từ chối
```

Hình minh họa authorization code grant; client vẫn phải dùng **PKCE**, kiểm tra `state`/giao dịch, `redirect_uri` và các biện pháp bảo mật thích hợp. **Scope mặc định không thay thế những kiểm tra này.**

## 4. Ví dụ authorization code grant khi client không gửi scope

Giả sử client `orders-web` đăng ký với AS:

```yaml
oauth_client:
  client_id: "orders-web"
  allowed_scopes: ["orders:read", "orders:write"]
  default_scopes: ["orders:read"]
  allowed_resources: ["https://api.example.com/orders"]
  redirect_uris:
    - "https://app.example.com/oauth/callback"
```

Đây là **cấu hình giả định** minh họa chính sách; không phải schema của bất kỳ sản phẩm AS cụ thể nào.

Client gửi request **không có `scope`**:

```http
GET /authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&state=st_h9R7mQ...&code_challenge=E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM&code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
```

AS có thể chọn `orders:read` theo cấu hình default, sau đó vẫn phải thực hiện xác thực, kiểm tra client và resource owner, cùng yêu cầu consent nếu chính sách đòi hỏi. AS **không được bỏ qua bước ủy quyền chỉ vì scope do default sinh ra**.

Khi client đổi authorization code tại token endpoint, AS phát hành một opaque access token với phạm vi đã được xác định trong grant. Token response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_V9n4aK7rQ...",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

**Lưu ý giao thức:** Việc AS **luôn trả trường `scope`** là lựa chọn làm hợp đồng rõ ràng và giúp client nhìn thấy quyền thực tế. Trong OAuth 2.0, quy tắc bắt buộc trả `scope` gắn với tình huống **scope được cấp khác scope được yêu cầu**; ngoài ra, hợp đồng sản phẩm cũng có thể chọn luôn công bố scope. Không nên giả định mọi AS luôn có trường này trong token response hoặc introspection response.

### Client phải làm gì?

- Không suy luận rằng mình được phép ghi vì client **được đăng ký** `orders:write`.
- Chỉ bật chức năng dựa trên quyền thực tế được cấp nếu có metadata và cách kiểm tra đáng tin cậy; nhưng **quyền ở UI không thay RS kiểm tra**.
- Nếu cần thêm quyền, thực hiện quy trình xin cấp quyền theo AS, có thể yêu cầu `scope=orders:read orders:write` và đáp ứng consent/policy mới.
- Không tự nối một scope vào bearer token, không đổi một opaque handle thành token có quyền rộng hơn bằng thao tác xử lý chuỗi.

## 5. Ví dụ client credentials với scope mặc định

Với **client credentials grant**, token thường đại diện cho **client/dịch vụ** chứ không tự động đại diện người dùng cuối. Request token minh họa:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-inventory-worker>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

Không có `scope` trong body. AS có thể:

1. Áp dụng chính sách default đã đăng ký, ví dụ `inventory:read`, nếu client và resource được phép.
2. Hoặc từ chối bằng `invalid_scope` nếu không có default hợp lệ trong ngữ cảnh.

Response thành công minh họa:

```json
{
  "access_token": "opq_D8m2A9q...",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory:read"
}
```

Nếu dịch vụ muốn sửa kho, nó có thể yêu cầu tường minh `inventory:write`, nhưng AS **chỉ được cấp** khi policy cho phép. Không dùng câu lệnh “scope rỗng tức là toàn bộ quyền của service account”.

### Vì sao default theo client là chưa đủ?

Cùng một `client_id` có thể tương tác nhiều resource:

```text
inventory-worker + Inventory API -> inventory:read
inventory-worker + Billing API   -> không có quyền mặc định
inventory-worker + Admin API     -> không có quyền
```

Nếu AS chỉ định `default_scopes=["read"]` chung cho mọi audience, tên `read` có thể trở nên **mơ hồ hoặc được giải thích quá rộng**. Nên thiết kế scope với ngữ nghĩa cụ thể và ràng buộc **đúng audience/resource**.

## 6. Thiết kế chính sách default theo nguyên tắc quyền tối thiểu

Một default scope an toàn nên được xác định từ **giao của những quyền được phép** theo nhiều chiều, chứ không phải lấy toàn bộ danh sách quyền của client:

- **Loại client:** public client, confidential web client, service-to-service.
- **Grant type:** authorization code, client credentials, refresh token theo ngữ nghĩa riêng.
- **Resource/audience:** API nào là đích của token.
- **Quyền client đã đăng ký:** client được phép yêu cầu những scope gì.
- **Quyền resource owner:** người dùng có quyền cấp hoặc dùng scope đó hay không.
- **Tenant và tổ chức:** chính sách dữ liệu của tenant có giới hạn scope?
- **Mức độ nhạy cảm:** quyền đọc, ghi, xóa, xuất dữ liệu, quản trị, chuyển tiền.
- **Context và policy version:** có điều kiện bổ sung như thiết bị, hình thức đăng nhập, mức xác thực hoặc sự chấp thuận đặc biệt không?

Một cách diễn giải chính sách:

```text
candidate_default_scopes =
    configured_defaults(client, grant_type, target_resource, tenant)

eligible_scopes =
    candidate_default_scopes
    INTERSECT client_allowed_scopes
    INTERSECT resource_supported_scopes
    INTERSECT authorization_policy_allowed_scopes

# Sau đó áp dụng yêu cầu xác thực, consent và chính sách cụ thể.
# Nếu không có default hợp lệ: từ chối invalid_scope khi phù hợp.
```

Đây là **pseudocode chính sách**, không phải thuật toán OAuth bắt buộc. Một AS có thể từ chối nếu giao rỗng, hoặc hỗ trợ token không có scope theo một hợp đồng chuyên biệt — nhưng không được biến thiếu scope thành cấp quyền không giới hạn.

### Các quy tắc thiết kế đáng ưu tiên

| Quy tắc | Vì sao quan trọng? |
|---|---|
| **Mặc định tối thiểu** | Client không vô tình nhận quyền ghi/xóa khi chỉ cần đọc |
| **Default theo resource** | Ngăn scope của API này bị hiểu thành quyền của API khác |
| **Không tự grant scope nhạy cảm** | Các quyền `admin:*`, `payments:write` thường cần yêu cầu/kiểm soát tường minh |
| **Hợp đồng rõ khi default không tồn tại** | Trả `invalid_scope` thay vì đoán quyền |
| **Không mở rộng scope từ refresh token** | Không được biến lần làm mới thành tăng quyền |
| **Phân biệt consent với default** | Mặc định chỉ là lựa chọn scope; không thay phép ủy quyền người dùng |
| **Versioning/giám sát thay đổi** | Đổi default có thể ảnh hưởng token được cấp cho mọi client không gửi `scope` |
| **Không dùng wildcard nếu chưa định nghĩa rõ** | `*` là tên scope do hệ thống tự định nghĩa nếu có, không tự biểu thị mọi quyền trong OAuth |

### Scope mặc định có bắt buộc khác rỗng?

**Không có một tập scope mặc định chung bắt buộc phải khác rỗng.** Nếu AS không có default khả dụng, nó có thể từ chối `invalid_scope` như RFC 6749 mô tả. Một ứng dụng có thể định nghĩa tập scope rỗng và token có quyền hạn chế theo hợp đồng riêng, nhưng RS **không được mặc định scope vắng mặt bằng “mọi quyền”** hoặc cho phép API bảo vệ chỉ vì token `active:true`.

Đặc biệt với các endpoint yêu cầu scope cụ thể, **thiếu scope được chứng minh tương đương với không đáp ứng điều kiện đó**, trừ khi có cơ chế ủy quyền tin cậy khác được định nghĩa rõ.

## 7. Request có scope tường minh, rỗng hoặc không được hỗ trợ

Các tình huống cần xử lý khác nhau:

### Trường hợp A — Client bỏ qua `scope`

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

**Kết quả:** AS áp default xác định trước hoặc từ chối `invalid_scope`; không tự cấp toàn bộ allowed scopes.

### Trường hợp B — Client yêu cầu tường minh

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread
```

**Kết quả:** AS kiểm tra scope được xin, quyền client, resource, tenant và chính sách. Nếu cấp, metadata token phản ánh scope thực tế.

### Trường hợp C — Client gửi scope không có quyền

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aadmin
```

Nếu client không có quyền xin scope này, AS từ chối với `invalid_scope` hoặc áp dụng cơ chế giảm phạm vi mà tiêu chuẩn và chính sách cho phép, đồng thời **thông báo scope thực tế** theo yêu cầu giao thức khi đã cấp khác yêu cầu. Không được thầm cấp `inventory:admin` vì đây là scope “gần giống” `inventory:read`.

Response lỗi token endpoint minh họa:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_scope"
}
```

### Trường hợp D — Client gửi `scope=` rỗng

Đây là trường hợp cần định nghĩa rõ khi triển khai. Một chính sách an toàn và dễ kiểm thử là **từ chối** với `invalid_scope`, hoặc phân biệt rõ và xử lý theo một default được công bố nếu giao thức/hợp đồng cụ thể của sản phẩm cho phép. Không tự động coi request lỗi thành yêu cầu quyền cao hơn.

**Lưu ý kỹ thuật:** `scope` trong `application/x-www-form-urlencoded` cần được parser xử lý đúng ký tự phân tách và encoding; không dùng split không kiểm soát, không chấp nhận các giá trị lạ rồi diễn giải như wildcard.

## 8. Resource Server biết scope mặc định bằng cách nào?

**Resource Server không nên tự hỏi “scope mặc định của client này là gì?” rồi coi đó là quyền của bearer token.** RS cần xác minh **granted scope của token cụ thể**, không lấy chính sách default hiện tại để suy ngược quyền đã cấp trong quá khứ.

Với opaque token, RS thường introspect token:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-orders-api>
Content-Type: application/x-www-form-urlencoded

token=opq_V9n4aK7rQ...&token_type_hint=access_token
```

AS trả ví dụ:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

Ở đây `scope` là **phạm vi đã được cấp**, không đơn giản là giá trị default hiện nay. Nếu default của AS được đổi từ `orders:read` thành `orders:read orders:write` sau khi token được phát hành, token cũ **không mặc nhiên được mở rộng quyền**.

### Vì sao metadata introspection có thể không có `scope`?

**RFC 7662** yêu cầu trường `active` kiểu boolean; các metadata khác bao gồm `scope`, `aud`, `sub`, `exp` và `iss` là tùy chọn theo hợp đồng AS–RS. Vì vậy AS có thể trả:

```json
{"active": true}
```

Response này **không chứng minh token có quyền `orders:read`**. Nếu Orders API yêu cầu `orders:read` mà không có `scope` hay một cơ chế quyền tương đương đã được xác minh, nó phải **không cấp quyền**. RS không được tự gán `scope=orders:read` chỉ vì đó là default của client/AS.

### Khi `scope` là chuỗi

Một chuỗi introspection thông thường:

```json
{
  "active": true,
  "scope": "orders:read orders:write"
}
```

RS tách chuỗi thành **tập scope rời nhau**, ví dụ:

```text
parse_space_delimited_scopes("orders:read orders:write")
  -> {"orders:read", "orders:write"}

require_scope("orders:read") -> đạt
require_scope("orders:delete") -> không đạt
```

Không kiểm tra bằng **tìm chuỗi con**. `orders:read` không tương đương `orders:read-all`. Và nếu token thực tế chứa `orders:read-all`, điều đó **không tự cấp `orders:read`** trừ khi AS/RS có chính sách scope hierarchy được định nghĩa rõ ràng.

### Định dạng opaque và JWT khác nhau ở đâu?

- **Opaque access token:** RS thường phải hỏi AS/introspection hoặc dùng kết quả cache còn hạn để biết granted scope.
- **JWT access token:** RS có thể đọc `scope` hoặc claim tương ứng sau khi **xác minh chữ ký, issuer, audience, thời hạn và profile**. Một JWT chưa xác minh không phải nguồn dữ liệu quyền.

**Cả hai:** RS vẫn kiểm tra granted scope và quyền nghiệp vụ; không tự suy scope từ việc request cấp token từng thiếu `scope`.

## 9. Scope mặc định không thay phân quyền theo tài nguyên

Giả sử client nhận opaque token có:

```json
{
  "active": true,
  "scope": "orders:read",
  "sub": "user-123",
  "aud": "https://api.example.com/orders"
}
```

Sau introspection hợp lệ, Orders API xử lý `GET /orders/42`:

1. Token `active: true` và issuer đúng AS tin cậy.
2. Audience cho phép Orders API.
3. Có `orders:read`.
4. **Đơn hàng 42 thuộc người dùng/tenant nào?**
5. `user-123` có quyền đọc đơn đó theo ownership/ACL/chính sách nghiệp vụ không?

Nếu đơn hàng thuộc `user-999` và user-123 không được chia sẻ, API phải từ chối. **Scope mặc định `orders:read` không phải quyền đọc tất cả đơn hàng.**

Một sơ đồ phân quyền:

```mermaid
flowchart TD
    A["Request với opaque access token"] --> B{"Có kết quả xác minh token tin cậy?"}
    B -- Không --> X["Không cấp quyền"]
    B -- Có --> C{"Token active, đúng issuer và audience?"}
    C -- Không --> Y["Từ chối token"]
    C -- Có --> D{"Granted scope thỏa endpoint?"}
    D -- Không --> Z["Từ chối insufficient_scope"]
    D -- Có --> E{"Chủ thể/client được phép trên tài nguyên?"}
    E -- Không --> W["Từ chối ACL/tenant/ownership"]
    E -- Có --> F["Thực hiện thao tác được phép"]
```

**Không kiểm tra default scope trực tiếp ở RS.** Chính sách chọn default thuộc AS; kiểm tra phạm vi **được cấp thực tế** và quyền trên bản ghi thuộc RS.

## 10. Thay đổi default scope sau khi token được phát hành

Giả sử lúc 09:00, AS có chính sách:

```text
default_scopes(orders-web, Orders API) = {"orders:read"}
```

AS phát token `T1` với `orders:read`. Đến 10:00, quản trị viên đổi default:

```text
default_scopes(orders-web, Orders API) = {"orders:read", "orders:write"}
```

Lúc 10:05, AS phát token mới `T2` cho request không chỉ rõ `scope`. Theo chính sách mới, token mới **có thể** được cấp cả hai quyền nếu client và người dùng được phép, consent hợp lệ và các kiểm soát đã được áp dụng.

**T1 không tự tăng scope** chỉ vì default của AS đổi. Token tham chiếu có thể tiếp tục chứa metadata scope cũ; một số hệ thống có thể cập nhật/thu hồi trạng thái động, nhưng đó là **chính sách đặc thù phải được thiết kế và kiểm thử**.

| Token | Thời điểm phát hành | Granted scope minh họa |
|---|---|---|
| `T1` | Trước khi đổi default | `orders:read` |
| `T2` | Sau khi đổi default, đủ điều kiện cấp | `orders:read orders:write` |

### Vì sao đổi default nguy hiểm hơn vẻ ngoài?

Một thay đổi cấu hình nhỏ có thể mở rộng phạm vi của hàng triệu token **được phát hành về sau** mà client không cần sửa code. Nếu default chứa quyền ghi/xóa, hệ thống có thể tạo hiệu ứng tăng quyền khó thấy ở frontend.

Vì vậy:

- Đổi default cần review như **thay đổi chính sách bảo mật**.
- Nên có versioning, canary, kiểm thử phạm vi trước/sau và giám sát token issuance.
- Các scope nhạy cảm nên yêu cầu tường minh và cơ chế consent/policy riêng.
- Cần đánh giá các client **không gửi `scope`**: chúng là nhóm chịu ảnh hưởng mạnh nhất.
- Nếu phải thu hẹp quyền ngay trên token đã phát hành, cần chính sách **thu hồi** và cách RS phát hiện thu hồi; đổi default chỉ ảnh hưởng việc cấp quyền mới theo thiết kế phổ biến.

## 11. Scope mặc định, refresh token và tăng quyền ngoài ý muốn

Refresh token grant có một quy tắc riêng rất quan trọng.

Giả sử người dùng đã cấp token với:

```text
original_granted_scopes = {"orders:read"}
```

Một thời gian sau, AS đổi default thành:

```text
new_default_scopes = {"orders:read", "orders:write"}
```

Client dùng refresh token và **không gửi `scope`**:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-client>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rft_X8n2...
```

Theo RFC 6749 mục 6, **scope bị bỏ qua được coi bằng scope đã cấp ban đầu**, không tự đọc default mới để thêm `orders:write`. Nếu AS có chính sách thu hẹp quyền hoặc thu hồi grant, nó có thể từ chối/làm giảm phạm vi theo quy tắc áp dụng; điều **không được** là tự mở rộng quyền thông qua refresh token của grant cũ.

Client có thể gửi tập scope nhỏ hơn nếu cần:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-client>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rft_X8n2...&scope=orders%3Aread
```

Nhưng nếu refresh token ban đầu chỉ có `orders:read` mà client cố xin `orders:write`, AS phải từ chối hoặc không cấp phạm vi vượt quá grant ban đầu theo hợp đồng.

### Refresh token khác access token

- **Access token** được gửi tới RS; có scope và audience cho API.
- **Refresh token** được client gửi tới token endpoint để xin access token mới; RS không dùng refresh token thay access token.
- **Default scope** khi phát hành grant ban đầu không có nghĩa refresh token về sau được phép nới quyền vô hạn.

Nếu có quyền mới, client cần quy trình ủy quyền hợp lệ cho quyền mới, không “đổi default” hay lợi dụng refresh token để cấp thêm.

## 12. Scope mặc định trong hệ thống nhiều audience và tenant

Scope là một chuỗi có ý nghĩa **trong ngữ cảnh AS/Resource Server**. Các scope mặc định cần được đặt theo mục đích cụ thể, không dựa vào những tên quá chung chung dễ gây sai lệch.

Giả sử một nền tảng có:

| API | Audience | Scope đọc | Scope ghi |
|---|---|---|---|
| Orders API | `https://api.example.com/orders` | `orders:read` | `orders:write` |
| Billing API | `https://api.example.com/billing` | `invoices:read` | `invoices:write` |
| Admin API | `https://api.example.com/admin` | `admin:read` | `admin:write` |

Client `storefront-web` được phép dùng Orders API và Billing API. Một default chung `read` sẽ không nói rõ được đọc tài nguyên nào, trừ khi hệ thống có hợp đồng scope được quản lý nghiêm ngặt. Giải pháp rõ ràng hơn:

```yaml
scope_defaults:
  storefront-web:
    authorization_code:
      "https://api.example.com/orders":
        scopes: ["orders:read"]
      "https://api.example.com/billing":
        scopes: ["invoices:read"]
  inventory-worker:
    client_credentials:
      "https://api.example.com/orders":
        scopes: []
```

Đây là **cấu hình minh họa**, trong đó `[]` chỉ ra không có default scope cho nhánh đó. AS cần có quy tắc rõ liệu trường hợp không có default sẽ **bị từ chối `invalid_scope`** (thường an toàn và dễ hiểu) hay được cấp token không scope cho một loại tài nguyên/luồng đặc biệt. Không tự suy `[]` nghĩa là toàn quyền.

### Resource indicators và audience

**RFC 8707 — Resource Indicators for OAuth 2.0** cho phép client chỉ định tài nguyên mục tiêu bằng `resource` khi AS hỗ trợ. Ví dụ một authorization request có thể thêm:

```text
resource=https://api.example.com/orders
```

AS có thể dựa vào resource mục tiêu, client và chính sách để chọn **default scopes phù hợp**. Tuy nhiên, `resource` và `scope` là **hai tham số khác nhau**:

- `resource` chỉ ra **đích tài nguyên**.
- `scope` mô tả **quyền** xin tại đích đó.

Không mặc định suy audience từ tên scope hoặc scope từ audience nếu chính sách không định nghĩa rõ. Khi một token được cấp cho nhiều audience, phải đánh giá rủi ro phạm vi sử dụng rộng, không bỏ qua kiểm tra audience của từng RS.

### Default khác nhau theo tenant

Cùng một client có thể phục vụ nhiều tenant:

```text
tenant-a: default = {"reports:read"}
tenant-b: default = {"reports:read", "reports:export"}  # theo chính sách được phê duyệt
```

AS phải chọn tenant từ **ngữ cảnh ủy quyền đáng tin cậy**, không đơn giản tin trường `tenant_id` do client tự gửi. RS cũng cần kiểm tra quyền trên bản ghi thuộc đúng tenant; mặc định `reports:export` không chứng minh quyền export dữ liệu của tenant khác.

## 13. Hết hạn, thu hồi và caching khi default scope thay đổi

Scope đã được cấp có thể ảnh hưởng mức độ nguy hiểm nếu token bị lộ: token với `orders:read orders:write` có phạm vi tác động lớn hơn token chỉ có `orders:read`. Nhưng **giá trị default không trực tiếp quyết định thời gian sống hoặc hiệu lực token**. AS cần thiết kế TTL, thu hồi và phạm vi cấp quyền độc lập nhưng nhất quán.

### Tác động của việc tăng/giảm default

- **Tăng default:** chủ yếu thay đổi phạm vi token **được phát hành mới**; cần review và consent/policy thích hợp.
- **Giảm default:** không bảo đảm token đã phát hành mất scope ngay; cần thu hồi/cập nhật token và chính sách phù hợp.
- **Thu hồi access token:** AS có thể trả `active: false` ở lần introspection mới.
- **Cache tại RS:** nếu RS đang giữ metadata `active: true` và scope cũ, việc thay đổi/thu hồi chưa chắc được RS thấy trước khi TTL hết.

### Dòng thời gian ví dụ

```text
09:00:00  AS phát token T: scope="orders:read orders:write"
09:00:10  RS introspect T, cache metadata 30 giây
09:00:15  Quản trị viên giảm default xuống "orders:read"
09:00:20  RS vẫn có metadata cache scope write của T
09:00:30  AS chủ động thu hồi T (nếu chính sách yêu cầu)
09:00:40  Cache RS hết TTL
09:00:41  RS introspect lại -> active:false
```

Trong ví dụ, **chỉ đổi default lúc 09:00:15** không tự thu hồi quyền ghi của `T`. Tới lúc AS chủ động thu hồi và RS thấy trạng thái mới, request mới bị từ chối theo trạng thái token. Muốn thu hồi quyền nghiệp vụ nhạy cảm sớm hơn, RS phải thực hiện các chính sách quyền tương ứng (ví dụ kiểm tra ACL hiện hành) hoặc có invalidation đáng tin cậy.

### Quy tắc cache introspection

| Nguyên tắc | Vì sao |
|---|---|
| Cache **granted scope của token cụ thể**, không phải cấu hình default đang có | Tránh tự mở rộng hoặc tự thay quyền của token cũ |
| TTL giới hạn và không vượt `exp` khi đáng tin cậy | Tránh dùng trạng thái token quá hạn |
| Tách cache theo AS/issuer, tenant, RS/caller, audience và ngữ cảnh | Tránh chia sẻ metadata sai miền |
| Không cache lỗi AS/timeout thành `active:false` | Phân biệt lỗi phụ thuộc và trạng thái token |
| Không mặc định dùng cache quá TTL khi AS lỗi | Tránh chấp nhận token bị thu hồi |
| Cache quyền nghiệp vụ độc lập với cache introspection | Scope đủ chưa chắc có quyền trên bản ghi |

Hệ thống cần đo **độ trễ phát hiện thu hồi thực tế**, gồm thời gian cập nhật ở AS, replication giữa các vùng và thời gian cache RS còn hiệu lực. Scope mặc định nhỏ làm giảm tác động của sự cố nhưng không tự chống được replay bearer token bị đánh cắp.

## 14. Mã lỗi khi request scope hoặc quyền không hợp lệ

Cần phân biệt **lỗi cấp quyền từ AS** và **lỗi truy cập từ RS**:

| Tình huống | Ở đâu? | Hướng phản hồi |
|---|---|---|
| Client bỏ qua scope, AS không có default hợp lệ | Authorization/token endpoint tùy grant | `invalid_scope` theo RFC 6749 |
| Client yêu cầu một scope không tồn tại hoặc không được phép | AS | `invalid_scope` hoặc từ chối theo chính sách cụ thể |
| Client không được xác thực tại token endpoint | AS | `invalid_client` hoặc lỗi OAuth phù hợp |
| Client gửi token không hợp lệ tới API | RS | `401 Unauthorized` và `invalid_token` khi phù hợp |
| Token đang active nhưng không có `orders:write` để sửa đơn hàng | RS | `403 Forbidden` với `insufficient_scope` khi phù hợp |
| Token đủ scope nhưng không có quyền trên đơn cụ thể | RS | `403`/`404` theo chính sách nghiệp vụ |
| RS không introspect được vì AS timeout/5xx | RS | Fail closed; có thể trả `503`, không gán nhầm `invalid_token` |

Ví dụ RS thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Content-Type: application/json

{"error": "insufficient_scope"}
```

**Không dùng `invalid_scope` của token endpoint như một cách thay thế tùy tiện cho `insufficient_scope` của Resource Server.** Hai lỗi phát sinh ở hai giai đoạn và giải thích hai tình huống khác nhau.

### Scope không hợp lệ có thể bị giảm thay vì từ chối không?

OAuth cho phép AS cấp tập quyền hẹp hơn yêu cầu theo chính sách và thông báo phạm vi thực tế; nhưng khi phạm vi yêu cầu không thể xử lý hợp lệ, AS trả `invalid_scope`. Một triển khai cần công bố **chính xác** hành vi, thay vì im lặng cấp quyền rộng hơn hoặc khác hoàn toàn với ý định của client.

Đặc biệt, AS **không được dùng lỗi `scope` làm cớ tự thêm scope nhạy cảm**.

## 15. Cấu trúc policy và pseudocode lựa chọn scope mặc định

Dưới đây là một mô hình tham khảo. Nó giả định AS **yêu cầu có default hợp lệ khi request bỏ scope**, không hỗ trợ tự cấp token no-scope trong nhánh này.

```text
resolve_requested_scopes(request, client, grant_type, resource, tenant):
    if request.scope_parameter_is_present:
        if request.scope_is_empty_or_malformed:
            reject(invalid_scope)
        candidate = parse_exact_scope_set(request.scope)
    else:
        default_entry = policy.lookup_default(
            client_id=client.id,
            grant_type=grant_type,
            trusted_resource=resource,
            trusted_tenant=tenant
        )

        if default_entry is missing or default_entry has no scopes:
            reject(invalid_scope)

        candidate = default_entry.scopes

    if candidate is not subset_of client.allowed_scopes:
        reject(invalid_scope)

    if candidate is not subset_of resource.supported_scopes:
        reject(invalid_scope)

    granted = evaluate_authorization_policy(
        client, resource_owner_or_service_principal,
        tenant, resource, candidate
    )

    if authorization_required_and_not_granted(granted):
        reject(authorization_denied_or_invalid_scope_as_applicable)

    if granted is empty and policy_disallows_empty_scope:
        reject(invalid_scope)

    return granted
```

**Đây không phải thuật toán bắt buộc của RFC**, chỉ là một lựa chọn thiết kế an toàn minh họa. Hợp đồng thật cần xác định việc giảm scope, quyền client, consent, tenant và những API chấp nhận token no-scope.

**Chuyên biệt cho refresh token grant:** không dùng hàm resolve default ở trên để tăng quyền. Phải lấy **granted scopes của grant ban đầu** làm giới hạn, và chỉ cho phép tập bằng hoặc hẹp hơn.

### Pseudocode RS khi xác minh opaque token

```text
authorize_order_update(request, order_id):
    token = require_valid_bearer_header(request)

    info = get_valid_cached_introspection(token, trusted_context)
    if info missing:
        info = call_trusted_introspection_endpoint(token)

    if info is unavailable or protocol_invalid:
        return SERVICE_DEPENDENCY_ERROR_WITHOUT_PROTECTED_DATA

    if info.active is not boolean true:
        return DENY_INVALID_TOKEN

    require_trusted_issuer_and_tenant(info)
    require_expected_audience(info, "https://api.example.com/orders")
    require_valid_time_constraints(info)

    scopes = parse_exact_scope_set(info.scope)
    if "orders:write" not in scopes:
        return DENY_INSUFFICIENT_SCOPE

    principal = resolve_trusted_principal(info)
    if not principal_can_update_order(principal, order_id):
        return DENY_RESOURCE_POLICY

    return PERFORM_AUTHORIZED_UPDATE
```

RS **không cần biết client đã bỏ qua `scope` hay không** trong request OAuth ban đầu. Quyết định tại RS dựa trên **scope đã được cấp cho token hiện tại** cùng các điều kiện bảo mật khác.

## 16. Khả năng chịu lỗi và giám sát chính sách default

Một chính sách default scope có thể tạo ra **phụ thuộc vận hành**: nếu policy store hoặc hệ thống quản lý quyền bị lỗi, AS có thể không xác định được default hợp lệ. Cách an toàn là **không tự chọn default mở rộng hơn để cứu tỷ lệ phát hành token**.

### Khi chính sách default không đọc được

| Tình huống | Hành động an toàn |
|---|---|
| AS không có default được định nghĩa cho client/grant/resource | Trả `invalid_scope` nếu client bỏ scope |
| Policy service timeout, không biết default hiện hành | Không tự cấp scope rộng; xử lý lỗi dịch vụ/cấu hình thích hợp |
| Default có scope không thuộc allowed scopes của client | Chặn phát hành, cảnh báo cấu hình |
| Default trỏ sang audience/resource khác | Chặn hoặc yêu cầu resource đúng; không tự ghép quyền |
| Một tenant có default vượt quyền tenant | Không phát hành với scope vượt quyền; sửa policy |
| Client cố gửi `scope=*` nhưng `*` không được AS định nghĩa/cho phép | Từ chối `invalid_scope` |
| RS nhận token active nhưng metadata thiếu scope cần thiết | Không cho phép endpoint yêu cầu scope; kiểm tra hợp đồng introspection |

**Phân biệt lỗi cấu hình với kết quả scope không được cấp.** Ví dụ policy database timeout là lỗi phụ thuộc; nó không chứng minh client chỉ có scope rỗng hay mặc định được `admin:write`.

### Những metric hữu ích

- **`oauth_scope_omitted_total`**: số request OAuth bỏ qua `scope`.
- **`oauth_default_scope_applied_total`**: số lần AS áp dụng default có cấu hình.
- **`oauth_invalid_scope_total`**: số request bị từ chối với `invalid_scope`.
- **`oauth_granted_scopes_distribution`**: phân bố các nhóm scope đã cấp, tránh label quá nhiều biến thể.
- **`oauth_sensitive_scope_granted_total`**: cảnh báo scope nhạy cảm được cấp bất thường.
- **`oauth_scope_policy_version`**: phiên bản cấu hình đang có hiệu lực khi phát hành.
- **`resource_server_insufficient_scope_total`**: số request API bị thiếu scope.
- **`introspection_scope_missing_total`**: response active nhưng thiếu metadata scope mà RS yêu cầu.
- **`introspection_cache_hit_ratio`**, **`revocation_detection_delay`**: theo dõi hiệu quả và ảnh hưởng của cache.

Log nên chứa **request ID, client ID nếu được phép ghi, resource, policy version và kết quả cấp quyền**, nhưng không ghi raw access token, refresh token, client secret hoặc thông tin cá nhân không cần thiết.

## 17. Kiểm thử scope mặc định end-to-end

Kiểm thử chỉ xem token endpoint cấp HTTP 200 là **chưa đủ**. Cần kiểm tra scope thực tế trong token/introspection và cách RS xử lý.

| # | Tình huống | Kết quả mong đợi |
|---:|---|---|
| 1 | Client bỏ `scope`, có default `orders:read` hợp lệ | AS có thể phát token với granted scope `orders:read` sau kiểm tra quyền |
| 2 | Client bỏ `scope`, AS không có default | Từ chối `invalid_scope` theo chính sách |
| 3 | Client gửi `scope=` rỗng, policy từ chối rỗng | Từ chối `invalid_scope`; không tự cấp mọi quyền |
| 4 | Client xin `orders:read` tường minh, được phép | AS đánh giá và cấp quyền tương ứng |
| 5 | Client xin `orders:write` nhưng chỉ được phép `orders:read` | AS không cấp quyền vượt chính sách; trả lỗi hoặc giới hạn đúng chuẩn |
| 6 | Default bao gồm scope không nằm trong allowed_scopes | AS không phát token với scope đó |
| 7 | Default của Orders API được dùng ở Billing API | Không cấp/không chấp nhận sai resource/audience |
| 8 | Client credentials bỏ scope và có default theo service | AS áp đúng quyền client/service principal, không tự gán user |
| 9 | Client credentials bỏ scope nhưng không có default | Từ chối `invalid_scope` |
| 10 | Authorization code flow bỏ scope | Default được gắn vào grant/code, không thêm scope ở lần đổi code |
| 11 | Authorization code grant có PKCE và scope mặc định | Vẫn kiểm tra PKCE, redirect URI, client, state/transaction |
| 12 | Refresh token bỏ `scope` sau khi default tăng | Không tăng scope so với grant ban đầu |
| 13 | Refresh token xin tập con scope gốc | Chỉ cấp quyền trong tập đã được cấp ban đầu |
| 14 | Refresh token xin scope chưa từng được cấp | Không cấp thêm quyền |
| 15 | Default giảm từ read+write xuống read | Token cũ không tự giảm quyền nếu không có cơ chế thu hồi/cập nhật |
| 16 | Token active, scope `orders:read` dùng cho GET orders | RS kiểm tra tiếp quyền trên order |
| 17 | Token active, scope `orders:read` dùng cho PATCH orders | RS từ chối thiếu `orders:write` |
| 18 | Introspection active nhưng thiếu `scope` cần thiết | RS không tự gán default để cho phép |
| 19 | Token có `orders:read-all`, endpoint đòi `orders:read` | Không so khớp chuỗi con trừ khi hierarchy được định nghĩa rõ |
| 20 | Token active, scope đúng, audience sai | RS từ chối |
| 21 | Token active, aud/scope đúng, resource thuộc tenant khác | RS từ chối theo ACL/tenant |
| 22 | AS thu hồi token, RS còn cache dương | Đo độ trễ phát hiện; không mặc định thu hồi tức thì |
| 23 | RS cache hết TTL và AS timeout | Fail closed, không dùng metadata quá hạn |
| 24 | Policy store của AS timeout khi cần default | Không tự phát token với quyền rộng; xử lý lỗi phụ thuộc |
| 25 | Hai tenant có cấu hình default khác nhau | Không trộn scope mặc định giữa tenant |
| 26 | Một client có nhiều resource/audience | Default không cấp quyền sai API |
| 27 | Client gửi `scope=*` khi wildcard không được định nghĩa | Không hiểu `*` là quyền toàn cục |
| 28 | AS cấp scope khác requested, client nhận response | Token response thông báo scope thực tế theo quy tắc RFC 6749 |
| 29 | RS cache introspection dùng chung giữa hai issuer/client caller | Không tái sử dụng metadata sai ngữ cảnh |
| 30 | Token bị lộ có default scope đọc nhỏ | RS vẫn kiểm tra token và bảo vệ bearer; default nhỏ chỉ giới hạn mức tác động |

### Một test tích hợp minh họa

```text
Given:
  AS default for orders-web + Orders API is {"orders:read"}
  client allowed scopes are {"orders:read", "orders:write"}
  PATCH /orders/{id} requires "orders:write"

When:
  orders-web performs authorization code grant without scope
  and receives an opaque access token
  and calls PATCH /orders/42 with that token

Then:
  token metadata reflects granted scope "orders:read"
  resource server rejects PATCH for insufficient scope
  resource server does not modify order 42
  no raw bearer token appears in logs
```

Kiểm thử nên có assertion **không có side effect** khi quyền thiếu, không chỉ kiểm tra mã HTTP cuối cùng.

## 18. Các hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Không có `scope` nghĩa là toàn quyền.” | AS áp default đã định nghĩa hoặc trả `invalid_scope`; không tự cấp tất cả |
| “Default scope chính là allowed scopes.” | Allowed scopes là tập có thể xin; default thường là tập nhỏ hơn theo ngữ cảnh |
| “Một default cố định phù hợp mọi client và API.” | Default nên gắn với client, grant, resource, tenant và chính sách |
| “Scope mặc định là field chuẩn bắt buộc trong token.” | Default là chính sách cấp quyền; token mang **granted scope** theo hợp đồng |
| “Request có `scope=` rỗng chắc chắn giống bỏ `scope`.” | Cần phân biệt absent/empty và xử lý theo hợp đồng/parser |
| “Default scope thay được consent của người dùng.” | Default chỉ chọn phạm vi xin/cấp; ủy quyền vẫn cần diễn ra đúng |
| “Scope hiện tại trong cấu hình AS là quyền của mọi token cũ.” | Token cũ có metadata/quyền khi được cấp, trừ chính sách cập nhật/thu hồi riêng |
| “Refresh token không gửi scope nên dùng default mới.” | Theo RFC 6749 mục 6, bỏ scope khi refresh được hiểu là phạm vi grant ban đầu |
| “`active:true` chứng minh API đủ scope.” | RFC 7662 có thể không trả `scope`; RS phải có bằng chứng thực tế |
| “Có `orders:read` nghĩa là xem mọi order.” | Vẫn phải kiểm tra tenant, ownership, ACL và quy tắc nghiệp vụ |
| “Scope và audience là cùng một thứ.” | Scope là quyền; audience là tài nguyên nhận token |
| “Token opaque không đọc được nên scope không thể xác minh.” | RS có thể lấy granted scope qua introspection tin cậy |
| “Đổi default xuống read sẽ thu hồi ngay token write cũ.” | Cần xử lý thu hồi/cập nhật token và cache riêng |
| “JWT có scope trong payload nên không cần xác minh.” | Claim JWT chỉ đáng tin sau khi kiểm tra chữ ký và chính sách |
| “AS lỗi thì RS cứ dùng default để phân quyền.” | Default là quy tắc phát hành, không thay bằng chứng về token hiện tại |

## 19. Checklist triển khai

- [ ] Đã định nghĩa và công bố chính sách **scope mặc định** cho từng client/grant/resource hoặc chủ động trả `invalid_scope` khi bỏ scope.
- [ ] Request có `scope` bị bỏ qua được phân biệt với `scope=` rỗng và `scope` sai cú pháp.
- [ ] Mặc định không bao gồm quyền ghi/xóa/admin nhạy cảm trừ khi có chính sách ủy quyền rõ.
- [ ] Default luôn bị giới hạn bởi allowed scopes của client, quyền resource owner/service principal và resource supported scopes.
- [ ] Không lấy tập allowed scopes làm default chỉ để tiện triển khai.
- [ ] Authorization code grant xác định scope ở bước ủy quyền; token exchange không tăng scope từ code.
- [ ] Client credentials áp default đúng service principal và audience.
- [ ] Refresh token grant không tự thêm scope khi default của AS thay đổi; chỉ bằng hoặc hẹp hơn phạm vi ban đầu theo RFC.
- [ ] Token được cấp lưu/công bố granted scope đúng hợp đồng, không nhầm với default hiện hành.
- [ ] Resource Server kiểm tra scope đã được xác minh, audience, issuer/tenant, thời hạn và quyền nghiệp vụ.
- [ ] RS không dùng default AS để điền scope thiếu trong introspection response.
- [ ] Không dùng tìm chuỗi con để so khớp scope; scope hierarchy nếu có phải được quy định rõ.
- [ ] Có TTL cache introspection, không dùng metadata quá `exp` hoặc sai issuer/audience.
- [ ] Đổi default được review/rollout như thay đổi chính sách bảo mật; có version, audit và test hồi quy.
- [ ] Thu hồi token cũ được xử lý riêng nếu cần chấm dứt quyền ngay; đo độ trễ RS phát hiện.
- [ ] Lỗi AS/policy store không dẫn tới phát token có quyền rộng hơn hoặc cấp quyền ở RS khi thiếu xác minh.
- [ ] Có kiểm thử end-to-end cho scope absent/empty/invalid/changed/refresh/multi-resource và denied side effect.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Một client không gửi `scope`. OAuth 2.0 có quy định hệ thống phải cấp `read` làm scope mặc định không?

**Đáp án:** Không. RFC 6749 không định nghĩa tên scope mặc định toàn cầu. AS phải sử dụng default đã định nghĩa trước hoặc từ chối request với `invalid_scope`.

**Câu 2.** Client có `allowed_scopes = [orders:read, orders:write]` nhưng default chỉ `orders:read`. Nếu client bỏ `scope`, nó có được `orders:write` không?

**Đáp án:** Không tự động. Allowed scopes là mức quyền được phép xin; AS có thể cấp default `orders:read` sau khi kiểm tra chính sách và ủy quyền.

**Câu 3.** AS trả introspection `{"active":true}` không có `scope`. RS yêu cầu `orders:read`. Có thể thay bằng default của client để cho phép không?

**Đáp án:** Không. RS phải dựa trên granted scope đã được xác minh cho token cụ thể hoặc bằng chứng quyền tương đương theo hợp đồng tin cậy; cấu hình default hiện tại không chứng minh quyền của token.

**Câu 4.** Default scope tăng sau khi AS đã cấp token cho người dùng. Quyền của token cũ có tự tăng không?

**Đáp án:** Không theo mô hình cấp token phổ biến. Phải dựa trên metadata/grant thực tế và chính sách cập nhật token; việc đổi default chủ yếu tác động tới các lần cấp token tiếp theo.

**Câu 5.** Một refresh token được cấp cho grant chỉ có `orders:read`. AS sau đó đổi default thành `orders:read orders:write`. Client refresh không gửi scope. Token mới có `orders:write` không?

**Đáp án:** Không được mở rộng từ default mới. RFC 6749 mục 6 coi scope bị bỏ qua ở refresh bằng scope đã cấp ban đầu; không tăng quyền ngoài grant đó.

**Câu 6.** Token có `orders:read`, audience Orders API, `active:true`. User cố đọc đơn hàng của tenant khác. Kết quả?

**Đáp án:** RS phải từ chối do thiếu quyền trên tài nguyên/tenant. Scope hợp lệ chỉ là một điều kiện cấp quyền.

**Câu 7.** AS không có default cho client credentials grant và client bỏ `scope`. AS nên làm gì?

**Đáp án:** Theo RFC 6749, nếu không có default hợp lệ, AS từ chối bằng `invalid_scope`; không tự phát token với mọi allowed scope.

**Câu 8.** Để giảm độ trễ, RS muốn dùng cùng kết quả introspection cache cho Orders và Billing API. Có an toàn không?

**Đáp án:** Không mặc định. Cache phải xét ngữ cảnh issuer, RS/caller, audience và quyền công bố metadata; mỗi API kiểm tra scope và audience riêng.

**Câu 9.** AS bị lỗi policy store, không biết default hiện hành. Có nên lấy `*` làm scope tạm để token issuance không dừng?

**Đáp án:** Không. Không có bằng chứng về chính sách không được biến thành cấp quyền rộng hơn. Phải xử lý lỗi phụ thuộc phù hợp hoặc từ chối cấp quyền.

## Ghi nhớ

**Scope mặc định là chính sách do Authorization Server xác định khi client không gửi scope trong những request được phép bỏ qua tham số này.** RFC 6749 yêu cầu AS **dùng default được xác định trước hoặc trả `invalid_scope`**. Default phải được giới hạn theo client, grant, resource, tenant và nguyên tắc least privilege; **không đồng nghĩa allowed scopes, wildcard hay quyền toàn hệ thống**.

Trong kiến trúc **opaque access token**, RS không suy scope từ chuỗi token hoặc cấu hình default hiện tại; nó xác minh **granted scope của token cụ thể** qua introspection đáng tin cậy, rồi kiểm tra audience, issuer, thời hạn và quyền nghiệp vụ. Đổi default không tự thu hồi hoặc tăng quyền của token đã cấp; refresh token không được mở rộng grant cũ. Cache, thu hồi và sự cố AS/policy store phải được thiết kế để **không cấp quyền khi thiếu bằng chứng xác minh**.

**Tài liệu tham khảo:** [RFC 6749 mục 3.3 — Access Token Scope](https://www.rfc-editor.org/rfc/rfc6749#section-3.3); [RFC 6749 mục 6 — Refreshing an Access Token](https://www.rfc-editor.org/rfc/rfc6749#section-6); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068).
