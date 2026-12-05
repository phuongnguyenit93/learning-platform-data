# Trường scope trong introspection response

**Chương:** Introspection response  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Khi một **Resource Server (RS)** nhận opaque access token từ OAuth Client, nó không thể tự giải mã chuỗi token để biết client được cấp quyền nào. Thông thường RS gửi token tới **introspection endpoint** của Authorization Server (AS) theo **RFC 7662**. Một trường quan trọng trong phản hồi là **`scope`**: danh sách các phạm vi truy cập gắn với token.

**`scope` trả lời câu hỏi “token được cấp những phạm vi quyền nào?”**, chứ không trả lời toàn bộ câu hỏi “request này có được phép không?”. RS vẫn phải xác minh `active`, audience, thời hạn, ràng buộc người gửi nếu áp dụng và quyền nghiệp vụ trên tài nguyên cụ thể.

Bài này tập trung vào **ý nghĩa, cú pháp, kiểm tra và sử dụng trường `scope` của introspection response**, cùng những lỗi thường gặp khi xây dựng API có xác thực opaque token.

## 1. `scope` xuất hiện ở đâu trong luồng OAuth 2.0?

Giả sử ứng dụng `orders-web` xin quyền đọc đơn hàng từ `orders-api`. Trên đường đi có ba chỗ dễ gặp từ `scope`:

1. **Yêu cầu cấp quyền:** Client đề xuất `scope=orders:read`. Đây là phạm vi **được yêu cầu**, không phải quyền tự động được cấp.
2. **Phản hồi phát hành token:** AS có thể trả `scope` để thông báo **phạm vi thực sự được cấp**, đặc biệt khi khác phạm vi Client yêu cầu.
3. **Phản hồi introspection:** AS có thể cung cấp `scope` gắn với access token để RS áp dụng chính sách API.

| Ngữ cảnh | Bên gửi → bên nhận | Trường `scope` biểu thị |
|---|---|---|
| Authorization request hoặc token request theo grant | Client → AS | Quyền mong muốn, chịu sự kiểm tra của AS. |
| Token response | AS → Client | Phạm vi quyền AS cấp cho token; có quy tắc trả trường theo OAuth 2.0. |
| **Introspection response** | **AS → RS** | **Phạm vi quyền liên kết với token mà RS đang kiểm tra.** |

Đừng cho RS đọc `scope` từ một header do Client tự gửi, chẳng hạn `X-Scopes: orders:write`, rồi xem nó tương đương với scope đã được AS cấp. **Nguồn có thẩm quyền là AS** thông qua một giao thức/kênh đã được bảo vệ.

### Sơ đồ đi từ scope yêu cầu đến scope kiểm tra

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client (orders-web)
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)
    C->>AS: Yêu cầu token với scope=orders:read orders:write
    AS->>AS: Kiểm tra client, grant và chính sách
    AS-->>C: opaque access token, scope=orders:read
    C->>RS: GET /orders + Bearer opaque token
    RS->>AS: POST /introspect + xác thực RS
    AS-->>RS: active=true, scope="orders:read", aud=["orders-api"]
    RS->>RS: Kiểm active, aud, scope và quyền dữ liệu
    RS-->>C: Kết quả đọc đơn hàng nếu được phép
```

Ví dụ minh họa AS đã **giảm quyền** từ yêu cầu `orders:read orders:write` xuống `orders:read`. RS phải dùng phạm vi do AS thực sự xác nhận, không dùng những gì Client ban đầu muốn có.

## 2. Cú pháp `scope` theo RFC 7662 và RFC 6749

**RFC 7662, mục 2.2** định nghĩa `scope` trong introspection response là một **trường tùy chọn**, có giá trị là **chuỗi JSON** chứa **danh sách scope phân tách bằng dấu cách**, theo định dạng của RFC 6749, mục 3.3.

Ví dụ đúng về *kiểu dữ liệu* và *cách biểu diễn*:

```json
{
  "active": true,
  "scope": "orders:read orders:write"
}
```

Chú ý các đặc điểm:

- **Một chuỗi duy nhất**, không phải JSON array: `"scope": "orders:read orders:write"`.
- Từng mục là **scope token**; các mục được ngăn cách bằng **dấu cách ASCII `SP` (U+0020)**.
- **Phân biệt chữ hoa/chữ thường**: `orders:read` và `Orders:Read` là hai giá trị khác nhau.
- **Thứ tự không thể hiện quyền ưu tiên**: `orders:read orders:write` và `orders:write orders:read` biểu diễn cùng tập quyền nếu không có quy ước riêng.
- **Tên scope do AS và API định nghĩa**. Các dấu `:`, `.` hoặc `/` có thể dùng trong tên scope nhưng không có ngữ nghĩa phân cấp tự động trong OAuth.
- **Trường `scope` là tùy chọn** trong introspection response; phản hồi có `active: true` mà thiếu trường này vẫn có thể hợp lệ về mặt giao thức.

RFC 6749 xác định dạng gần với:

```abnf
scope       = scope-token *( SP scope-token )
scope-token = 1*( %x21 / %x23-5B / %x5D-7E )
```

Theo biểu thức này, **mỗi token phải có ít nhất một ký tự** thuộc tập ASCII được phép; dấu cách chỉ là ký tự phân tách, còn dấu nháy kép và dấu gạch chéo ngược không thuộc tập ký tự của scope-token. Tên có dấu cách bên trong không thể biểu diễn bằng cú pháp này nếu chưa có một cơ chế/profile riêng.

### Dạng đúng và dạng cần cảnh giác

| Dữ liệu nhận được | Đánh giá | Vì sao? |
|---|---|---|
| `"scope": "orders:read"` | Hợp lệ. | Một scope token. |
| `"scope": "orders:read orders:write"` | Hợp lệ. | Hai token phân tách bằng một dấu cách ASCII. |
| `"scope": "Orders:Read"` | Có thể hợp lệ về cú pháp. | Nhưng **không tương đương** `orders:read` về ngữ nghĩa. |
| `"scope": ["orders:read", "orders:write"]` | **Không đúng kiểu của RFC 7662.** | JSON array không phải chuỗi scope chuẩn. |
| `"scope": "orders:read,orders:write"` | Một token có dấu phẩy về cú pháp. | Không được tự tách dấu phẩy thành hai scope nếu không có profile riêng. |
| `"scope": " orders:read "` | Không đúng dạng scope chuẩn. | Có khoảng trắng đầu/cuối, tạo token rỗng nếu tách nghiêm ngặt. |
| `"scope": "orders:read  orders:write"` | Không đúng dạng scope chuẩn. | Hai dấu cách liên tiếp tạo phần tử rỗng. |
| `"scope": 123` hoặc `"scope": null` | Không đúng kiểu chuỗi. | Không được ép kiểu thành quyền truy cập. |
| Không có trường `scope` | **Có thể hợp lệ về giao thức.** | RS phải áp dụng chính sách của endpoint; không suy ra mọi quyền. |

**Lưu ý về tính tương thích:** hệ thống có thể gặp một AS tùy biến trả mảng JSON hoặc trường `permissions` bổ sung. Khi đó cần **hợp đồng và adapter đã kiểm soát rõ ràng**. Không âm thầm chấp nhận mọi biểu diễn để “làm cho API hoạt động”, vì việc diễn giải không nhất quán có thể tạo lỗi leo thang quyền.

## 3. Ví dụ introspection response có scope

Resource Server gửi opaque token đến AS bằng POST form qua HTTPS. `token_type_hint` là tùy chọn và chỉ mang ý nghĩa gợi ý cách tra cứu:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-resource-server-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_DEMO_RANDOM_VALUE&token_type_hint=access_token
```

AS kiểm tra danh tính/quyền của RS, tra cứu token và trả metadata được phép:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "scope": "orders:read orders:export",
  "client_id": "orders-web",
  "sub": "employee-123",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

**Ý nghĩa từng nhóm trường:**

| Trường | Ý nghĩa đối với việc kiểm quyền |
|---|---|
| `active` | AS có công nhận token đang hoạt động hay không; phải là Boolean `true` trước khi xét cấp quyền. |
| **`scope`** | Phạm vi quyền được gắn với token, ở đây là `orders:read` và `orders:export`. |
| `aud` | Token được dành cho tài nguyên `orders-api`; **khác với scope**. |
| `client_id` | Client được cấp token; không tự đồng nghĩa với người dùng. |
| `sub` | Chủ thể nếu AS cung cấp; cần đối chiếu chính sách nghiệp vụ, không tự coi là đủ quyền. |
| `iss` | Issuer/AS nếu cung cấp; có thể dùng để thực thi ràng buộc trust/tenant. |
| `exp` | Thời điểm hết hạn dạng Unix epoch giây; khác với `expires_in` của token endpoint. |

Theo RFC 7662, **chỉ `active` là trường bắt buộc** trong phản hồi introspection hợp lệ. Các trường khác, bao gồm `scope` và `aud`, là tùy chọn theo giao thức nhưng có thể được **hợp đồng giữa AS và RS yêu cầu** để bảo vệ API.

Nếu AS trả:

```json
{
  "active": false
}
```

thì RS **từ chối token**, không cần tìm một danh sách scope. Một phản hồi `active: false` thường không trả metadata bổ sung nhằm tránh tiết lộ thông tin về token không hoạt động.

### HTTP 200 không bảo đảm quyền truy cập

HTTP 200 từ endpoint introspection nói rằng **yêu cầu kiểm tra được xử lý thành công**. Quyết định của RS vẫn phải dựa vào JSON. `active: false` đi cùng HTTP 200 là một kết quả bình thường, không phải “token hợp lệ”; `active: true` kèm scope không đủ cũng vẫn bị từ chối.

## 4. Scope trong token response và trong introspection response

Một Client có thể xin hai scope nhưng chỉ được cấp một scope sau khi AS áp dụng chính sách. Ví dụ:

```text
Client requested: orders:read orders:write
AS granted:      orders:read
RS sees scope:   orders:read (trong introspection)
```

**RFC 6749, mục 5.1** quy định `scope` trong phản hồi token là **bắt buộc nếu phạm vi được cấp khác phạm vi đã yêu cầu**, và tùy chọn nếu giống nhau. Ngược lại, **RFC 7662** định nghĩa `scope` trong phản hồi introspection là **tùy chọn**, kể cả khi token đang `active: true`.

Hệ quả đối với RS:

1. **Không lấy request scope của Client làm nguồn quyền.** Client có thể xin `orders:write` nhưng AS từ chối hoặc giảm quyền.
2. **Không tin vào scope Client tự khai báo lại ở request API.** Một Client độc hại có thể tự gửi `scope=admin` nếu API nhận đầu vào này.
3. **Chỉ sử dụng metadata được AS xác nhận** và phù hợp hợp đồng bảo mật của RS.
4. **Khi introspection thiếu `scope`**, nếu API bắt buộc kiểm scope, RS không được tự cấp các quyền còn thiếu.

AS nên trả các scope chính xác mà token có quyền sử dụng, không phản ánh scope của toàn bộ tài khoản hay những quyền được xin nhưng chưa được phê duyệt.

### Scope gắn với token, không chỉ với chủ thể

Một người dùng có thể có quyền viết đơn hàng trong hệ thống, nhưng OAuth Client chỉ được cấp token `orders:read`. RS phải tôn trọng **giới hạn quyền của token**, dù chủ thể có quyền rộng hơn trong cơ sở dữ liệu người dùng.

Tương tự, Client sử dụng `client_credentials` có thể nhận token thuộc chính danh tính dịch vụ, không có chủ thể người dùng. `scope` của token vẫn hữu ích để kiểm soát chức năng API dịch vụ được phép gọi; không tự suy ra một `sub` người dùng.

## 5. Mapping scope vào endpoint và thao tác

Trong một API đơn hàng, nhóm phát triển có thể thiết kế chính sách như sau:

| Endpoint | Scope yêu cầu | Kiểm tra bổ sung |
|---|---|---|
| `GET /orders` | `orders:read` | Giới hạn danh sách theo tenant, đơn vị hoặc người dùng. |
| `GET /orders/{id}` | `orders:read` | Kiểm quyền xem **đơn hàng cụ thể**. |
| `POST /orders` | `orders:write` | Kiểm quyền tạo đơn trong tenant và giới hạn nghiệp vụ. |
| `PATCH /orders/{id}` | `orders:write` | Kiểm quyền sửa và trạng thái đơn hàng. |
| `POST /orders/{id}/export` | `orders:export` | Kiểm quyền xuất dữ liệu và chính sách bảo vệ thông tin. |

Tên các scope là **quy ước minh họa của hệ thống**, không phải những scope do OAuth 2.0 định nghĩa sẵn. Các tên `read`, `write`, `admin` không mang quan hệ phân cấp tự động chỉ vì nhìn có vẻ liên quan.

### Một quyền, nhiều quyền và quan hệ thay thế

Giả sử endpoint cần cả hai điều kiện:

```text
GET /tenant/orders
requires ALL: ["orders:read", "tenant:orders"]
```

RS phải kiểm **đủ cả hai** scope. Nếu chính sách quy định một trong hai scope được dùng:

```text
GET /reports
requires ANY: ["reports:read", "reports:admin"]
```

RS có thể cho phép khi có ít nhất một scope, **nhưng chỉ nếu quy tắc ANY đã được chính sách API định nghĩa**.

Không tự tạo các quy tắc như:

- Có `orders:write` thì đương nhiên có `orders:read`.
- Có `orders:admin` thì đương nhiên có mọi scope bắt đầu bằng `orders:`.
- Có scope `*` thì được phép mọi quyền.
- Có `orders:read-all` thì có `orders:read` vì cùng tiền tố.

Những quan hệ trên **chỉ được phép tồn tại khi AS/RS đã xác định và kiểm thử rõ ràng**. Bản thân RFC 6749 không áp đặt quan hệ kế thừa hoặc wildcard giữa các scope.

## 6. Phân tích và so khớp scope ở Resource Server

**Không dùng phép tìm chuỗi con** để kiểm scope:

```text
Sai:
if introspection.scope.includes("orders:read"):
    allow()

Vấn đề:
"orders:read-all" cũng chứa chuỗi "orders:read",
nhưng hai scope khác nhau và không mặc nhiên tương đương.
```

Thay vào đó, RS cần:

1. Kiểm `active` là Boolean `true` và phản hồi đến từ đúng AS qua kênh đáng tin cậy.
2. Kiểm `scope` có kiểu **string** nếu endpoint yêu cầu kiểm scope.
3. Tách chuỗi thành **các token theo dấu cách ASCII**, validate định dạng theo hợp đồng, chuẩn hóa thành tập hợp để so khớp.
4. So sánh từng scope **chính xác và phân biệt hoa/thường**.
5. Đồng thời kiểm audience, hạn sử dụng, sender constraint nếu có và quyền nghiệp vụ.

### Ví dụ TypeScript: parse theo cú pháp chuẩn

```typescript
// Theo cú pháp scope-token của RFC 6749 `3.3.
const SCOPE_TOKEN = /^[\x21\x23-\x5B\x5D-\x7E]+$/;

function parseScopes(value: unknown): Set<string> | null {
  if (typeof value !== "string") return null;

  // Giới hạn độ lớn do ứng dụng đặt để tránh đầu vào bất thường.
  if (value.length === 0 || value.length > 4096) return null;

  const parts = value.split(" "); // SP (U+0020), không dùng dấu phẩy.
  if (parts.some((part) => !SCOPE_TOKEN.test(part))) return null;

  return new Set(parts); // Phần tử trùng không mang thêm quyền.
}

function hasAllScopes(
  granted: Set<string>,
  required: readonly string[]
): boolean {
  return required.every((scope) => granted.has(scope));
}

// Ví dụ:
const granted = parseScopes("orders:read orders:export");
const canRead = granted !== null && granted.has("orders:read");   // true
const canWrite = granted !== null && granted.has("orders:write"); // false
```

Đây là **hàm xử lý trường scope**, chưa phải toàn bộ middleware bảo mật. Trong thực tế, chỉ gọi sau khi đã xác minh nguồn introspection và `active`; nếu một policy cần `scope` nhưng `parseScopes` trả `null`, không được cho qua. Giới hạn 4096 ký tự là **giới hạn vận hành ví dụ**, không phải kích thước tối đa do RFC quy định.

### Ví dụ kiểm tra toàn bộ yêu cầu

```text
function authorize_order_read(request, order_id):
    token = extract_single_bearer_token(request)
    if token missing or malformed:
        return 401

    introspection = trusted_introspection_or_valid_cache(token)
    if introspection unavailable:
        return 503                 # Không giả định token hợp lệ
    if introspection.active is not boolean_true:
        return 401
    if not expected_audience(introspection.aud, "orders-api"):
        return 401
    if expired_or_not_yet_valid(introspection):
        return 401
    if sender_constraint_required_and_invalid(request, introspection):
        return 401

    scopes = parse_scopes(introspection.scope)
    if scopes invalid or not has_all(scopes, ["orders:read"]):
        return 403                 # Không đủ bằng chứng quyền scope
    if not employee_may_read_order(introspection.sub, order_id):
        return 403                 # Phân quyền nghiệp vụ

    return 200
```

RS cần xử lý thêm issuer/tenant, loại token và các ràng buộc khác theo hợp đồng. Với trường `scope` thiếu/sai kiểu nhưng hợp đồng AS bắt buộc cung cấp, đó còn có thể là **lỗi tích hợp** cần cảnh báo; điều bất biến là **không cho phép truy cập khi quyền bắt buộc chưa được chứng minh**.

## 7. Scope khác audience, role và quyền trên dữ liệu

Đây là điểm dễ dẫn tới lỗi phân quyền nhất:

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **`scope`** | Token có phạm vi quyền thao tác nào? | `orders:read`. |
| **`aud` (audience)** | Token được cấp để dùng tại API/tài nguyên nào? | `orders-api`. |
| **Role** | Chủ thể thuộc nhóm vai trò nào theo hệ thống? | `warehouse-operator`, `finance-manager`. |
| **Quyền trên đối tượng (ABAC/RBAC)** | Chủ thể có được thao tác trên bản ghi này không? | Chỉ đọc đơn hàng thuộc `tenant=A`. |
| **`active`** | AS còn công nhận token đang hoạt động không? | `true` hoặc `false`. |

Nếu token có `scope=orders:read` nhưng `aud=payments-api`, `orders-api` **không được dùng token**. Audience hạn chế **nơi** token có thể dùng, còn scope hạn chế **loại hành động** được phép.

Ngay cả khi `scope=orders:read` và `aud=orders-api` đúng, người dùng `employee-123` có thể chỉ được đọc đơn hàng thuộc nhóm của mình. RS phải tra cứu hoặc xác minh quyền tại tầng dữ liệu. **Scope không phải giấy phép vượt qua kiểm tra tenant, ownership hoặc điều kiện nghiệp vụ.**

### Scope không phải thông tin định danh người dùng

Không dùng `scope` để nhận dạng người đang đăng nhập. Trong OpenID Connect, các scope như `openid`, `profile` hoặc `email` liên quan đến yêu cầu danh tính/thông tin người dùng theo OIDC; nhưng **ID token** và quy tắc xác minh danh tính là một cơ chế khác với access token dùng gọi API. RS không nên coi sự xuất hiện của `openid` là bảo đảm token có quyền đọc dữ liệu của API.

## 8. Nếu `scope` vắng mặt hoặc không khớp thì làm gì?

Introspection response có thể:

```json
{
  "active": true,
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

Đây **không mặc nhiên là phản hồi sai RFC 7662**, vì `scope` tùy chọn. Nhưng nếu `GET /orders` yêu cầu `orders:read`, RS **chưa có bằng chứng cần thiết để cho phép truy cập**.

Phương án thiết kế:

- **API có yêu cầu scope:** từ chối nếu `scope` vắng mặt, sai kiểu hoặc không chứa quyền yêu cầu; phát cảnh báo hợp đồng nếu AS được kỳ vọng phải trả scope.
- **API dùng một chính sách cấp quyền khác thay scope:** chỉ cho phép khi nguồn dữ liệu thay thế **có thẩm quyền, được bảo vệ và được tài liệu hóa rõ ràng**. Không tự hiểu thiếu scope là “mọi quyền”.
- **AS hạn chế metadata theo danh tính RS:** bảo đảm RS được cấp quyền introspect và được nhận **đủ thông tin để kiểm chính sách**. Nếu AS không trả scope do phân quyền introspection, cần sửa cấu hình/hợp đồng thay vì tắt kiểm tra.

### Phân biệt loại kết quả

| Kết quả từ AS | Kết luận | Hành vi RS |
|---|---|---|
| `active: false` | Token không đang hoạt động theo AS. | Từ chối token, thường HTTP 401. |
| `active: true`, `scope="orders:read"`, đủ audience/quyền | Có scope cần thiết. | Tiếp tục các kiểm tra còn lại, có thể cho phép. |
| `active: true`, `scope="orders:write"` | Thiếu `orders:read`. | Từ chối vì không đủ scope, thường HTTP 403. |
| `active: true`, không có `scope` | Phản hồi hợp lệ về schema RFC nhưng **thiếu bằng chứng scope** cho endpoint. | Không cấp quyền nếu endpoint yêu cầu scope; xử lý theo hợp đồng API. |
| `active: true`, `scope` là mảng JSON | Không đúng định dạng chuẩn của trường. | Không coi như scope hợp lệ; báo lỗi tích hợp nếu cần. |
| Timeout/HTTP 5xx/JSON thiếu `active` | **Không xác minh được token** hoặc lỗi giao thức. | Fail closed; không coi như chỉ “thiếu scope”, có thể trả 503. |

### 401 và 403: không đánh đồng

Nếu token không hoạt động, RS thường trả `401 Unauthorized` theo RFC 6750, ví dụ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Nếu token được xác nhận hoạt động nhưng không đủ scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:read"
```

RFC 6750 cho phép sử dụng lỗi `insufficient_scope` và trường `scope` trong `WWW-Authenticate` để thông báo phạm vi cần có. Tuy nhiên, RS cần cân nhắc **không tiết lộ thông tin quyền nhạy cảm không cần thiết** trong thông báo lỗi. Với lỗi hạ tầng introspection, HTTP 503 thường có ý nghĩa hơn 401/403 vì token của Client chưa được xác minh.

## 9. Độ mới của scope, thu hồi và cache introspection

Scope có thể được AS quyết định tại lúc phát hành token. Khi chính sách, vai trò hoặc quyền của người dùng thay đổi, **không tự giả định scope của token đang lưu sẽ đổi theo ngay**. Tùy kiến trúc, AS có thể:

1. Giữ phạm vi gốc cho đến khi token hết hạn.
2. Thu hồi token/grant liên quan khi quyền bị giảm.
3. Đánh giá lại chính sách khi introspect và trả token `active: false` hoặc metadata phù hợp, nếu được thiết kế như vậy.

RS phải hiểu hợp đồng trạng thái quyền của AS thay vì mặc định một chiến lược duy nhất.

### Cache có thể giữ scope cũ

Ví dụ lúc 10:00 RS nhận:

```json
{
  "active": true,
  "scope": "orders:read orders:export",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

RS cache kết quả trong 20 giây theo chính sách được AS cho phép. Lúc 10:00:05, AS thu hồi token do thay đổi quyền. Trong khoảng cache còn hạn, RS có thể vẫn sử dụng scope cũ và `active: true` cho đến khi kiểm tra lại, nếu không có cơ chế vô hiệu hóa cache.

Những nguyên tắc cần có:

- **Tuân thủ chỉ thị cache của AS**, nhất là `Cache-Control: no-store`; không tự cache khi bị cấm.
- Với cache dương, TTL **không vượt quá hạn token**; dùng thời hạn ngắn phù hợp yêu cầu thu hồi.
- Cache theo **token và ngữ cảnh tin cậy** (AS/issuer, tenant, RS/chính sách), tránh cache metadata token rồi dùng chéo sai audience.
- Không ghi **raw bearer token** vào tên khóa cache có thể xuất hiện trong log; có thể dùng HMAC/digest phù hợp.
- Khi AS/RS có sự kiện thu hồi hoặc cập nhật quyền, cân nhắc invalidation đáng tin cậy.
- **Không dùng cache scope để bỏ qua phân quyền đối tượng**; quyền trên đơn hàng có thể thay đổi độc lập với scope.

Một giới hạn TTL minh họa khi AS cho phép cache:

```text
cache_ttl = min(
    local_policy_ttl,
    AS_permitted_cache_ttl,
    max(0, token_exp - now)
)

if AS_response_has_no_store:
    do_not_cache()
```

Nếu thiếu `exp`, thời hạn cache phải dựa trên **hợp đồng tin cậy và giới hạn TTL rõ ràng**, không lưu vô hạn. Nếu AS không trả `scope` bắt buộc, cache không làm thiếu dữ liệu trở thành quyền hợp lệ.

## 10. Ví dụ kiểm thử scope cho `orders-api`

Giả sử `GET /orders/42` cần `orders:read` và token có audience `orders-api`. Một bài kiểm thử có thể dùng các trường hợp:

| Phản hồi/tình huống | Kỳ vọng |
|---|---|
| `active=true`, `scope="orders:read"`, audience đúng và người dùng sở hữu đơn hàng 42. | Cho phép truy cập. |
| `active=true`, `scope="orders:read orders:export"`. | Đủ quyền đọc; vẫn phải kiểm owner/tenant. |
| `active=true`, `scope="orders:read-all"`. | **Không** tự coi có `orders:read`. |
| `active=true`, `scope="Orders:Read"`. | **Không** trùng `orders:read` vì phân biệt chữ hoa/thường. |
| `active=true`, `scope="orders:write"`. | Không đủ scope đọc; thường 403. |
| `active=true`, `scope=["orders:read"]`. | Sai kiểu theo RFC 7662; không cấp quyền dựa trên dữ liệu này. |
| `active=true`, thiếu `scope`. | Không cấp quyền cho endpoint yêu cầu `orders:read`. |
| `active=true`, `scope="orders:read"`, `aud=["payments-api"]`. | Từ chối do audience sai. |
| `active=false` dù `scope="orders:read"`. | Từ chối vì token inactive; scope không cứu được token. |
| `active=true`, scope/audience đúng, người dùng không thuộc tenant của đơn hàng. | Từ chối theo quyền nghiệp vụ. |
| Introspection timeout, cache hết TTL. | Fail closed; không cấp quyền bằng scope cũ. |

### Tình huống thực hành

**Tình huống A — API kiểm bằng substring.** Nhà phát triển viết `scope.includes("orders:read")`. Một token chỉ có `orders:read-all` lại qua kiểm tra. **Nguyên nhân:** so khớp chuỗi con thay vì tách token và so sánh chính xác. **Khắc phục:** parse thành tập scope hợp lệ rồi so sánh toàn bộ token.

**Tình huống B — Client xin quyền rộng hơn thực tế.** Client yêu cầu `orders:read orders:write`; AS chỉ cấp `orders:read`. Client gửi request tạo đơn kèm token vừa nhận. **Kết quả đúng:** RS từ chối `POST /orders` vì không có `orders:write`.

**Tình huống C — Scope đúng nhưng API đích sai.** Token có `scope=orders:read` nhưng audience `reports-api`. RS `orders-api` có được dùng token không? **Không.** Scope không thay thế kiểm tra audience.

**Tình huống D — Scope thiếu trong introspection.** AS trả `active: true` nhưng không có `scope` vì RS chưa được cấu hình nhận metadata. **Khắc phục:** RS không bỏ kiểm scope; phối hợp AS để cấp quyền introspection/metadata phù hợp hoặc thiết kế một ràng buộc khác có thẩm quyền.

**Tình huống E — Quyền bị giảm nhưng cache còn sống.** Token từng có `orders:export`, sau đó AS thu hồi token. RS cache `active: true` trong 30 giây. **Bài học:** độ trễ thu hồi là một yêu cầu kiến trúc phải được lượng hóa, không chỉ là logic kiểm chuỗi.

## 11. Checklist triển khai và ghi nhớ

Trước khi đưa logic kiểm scope lên production, rà soát:

1. **Hợp đồng AS–RS** quy định scope nào được cấp, tên chính xác, API đích, định dạng introspection và mức độ tin cậy của metadata.
2. **Mỗi endpoint** xác định rõ yêu cầu scope theo quan hệ `ALL` hoặc `ANY`; không dựa vào các quy tắc kế thừa tự suy luận.
3. **RS parse `scope` như chuỗi chuẩn**, tách bằng dấu cách ASCII và so khớp nguyên token, có phân biệt hoa/thường.
4. **Thiếu/sai kiểu scope không cấp quyền mặc định**; có hướng chẩn đoán lỗi cấu hình nếu AS thiếu metadata bắt buộc.
5. **`active`, audience, thời hạn và quyền nghiệp vụ** được kiểm riêng; scope đúng không thay thế những điều kiện này.
6. **Cache introspection** chỉ dùng khi được phép, TTL có giới hạn, có chính sách thu hồi và bảo vệ token khỏi log.
7. **HTTP 401/403/503** được phân biệt theo token không hợp lệ, thiếu quyền và sự cố xác minh.

**Ghi nhớ cốt lõi:**

- `scope` trong **introspection response RFC 7662** là **trường tùy chọn dạng JSON string**, chứa các tên scope phân cách bằng **dấu cách ASCII**.
- Scope **phân biệt chữ hoa/thường** và **không có phân cấp hay wildcard tự động**; kiểm tra bằng phép so khớp nguyên token.
- Scope gắn với **quyền token được cấp**, không phải mọi quyền Client từng yêu cầu hoặc mọi quyền của người dùng.
- `active: true` và scope đúng **chưa đủ**: RS vẫn kiểm audience, hạn dùng, người gửi và phân quyền trên từng tài nguyên.
- Khi không có bằng chứng scope cần thiết, **không cấp quyền theo phỏng đoán**. Cache và lỗi AS không được biến trường bị thiếu thành quyền cho phép.

### Tài liệu tiêu chuẩn

- [RFC 7662 `2.2 — OAuth 2.0 Token Introspection Response](https://www.rfc-editor.org/rfc/rfc7662#section-2.2)
- [RFC 6749 `3.3 — Access Token Scope](https://www.rfc-editor.org/rfc/rfc6749#section-3.3)
- [RFC 6749 `5.1 — Successful Token Response](https://www.rfc-editor.org/rfc/rfc6749#section-5.1)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
