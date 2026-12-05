# Response introspection trong OAuth 2.0

## 1. Introspection response trả lời câu hỏi gì?

Trong OAuth 2.0, Client nhận **access token** từ **Authorization Server (AS)** rồi trình token cho **Resource Server (RS)** để truy cập API. Nếu AS phát hành **opaque access token**, chuỗi token không cung cấp định dạng mà RS có thể tự giải mã để xác định quyền hạn, thời điểm hết hạn hay trạng thái thu hồi. RS thường gọi **token introspection endpoint** của AS để hỏi về token đó.

**Introspection response** là phản hồi của AS theo **RFC 7662**, gồm một thuộc tính bắt buộc là `active` và có thể chứa metadata như `scope`, `aud`, `client_id`, `sub` và `exp`. Đây là dữ liệu để RS đánh giá token, không phải lời bảo đảm mọi request dùng token đều được phép.

Một ví dụ: API công việc nhận `Authorization: Bearer opq_72Q_demo`. AS xác nhận token đang hoạt động, được cấp cho API công việc với scope `tasks:read`. RS còn phải kiểm tra người dùng có quyền xem **công việc cụ thể** hay không.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, việc đọc đúng response introspection là điểm nối giữa các chủ đề: **opaque và JWT, scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi**. Một RS chỉ dựa vào `active=true` hoặc xem HTTP 200 như quyết định cho phép truy cập có thể tạo lỗi bảo mật nghiêm trọng.

> **Nguyên tắc:** `active=true` là điều kiện cần trong mô hình xác minh opaque token qua introspection. Để cho phép request, RS còn phải xác minh **nguồn phản hồi, audience, scope, thời hạn và chính sách truy cập tài nguyên** theo hợp đồng với AS.

## 2. Các vai trò và vị trí của response

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Client** | Nhận access token hợp lệ theo OAuth grant và gửi token tới RS. | Ứng dụng `tasks-web`. |
| **Authorization Server (AS)** | Phát token, quản lý trạng thái, xác định metadata trả về qua introspection. | `https://auth.example.com`. |
| **Resource Server (RS)** | Gọi introspection, diễn giải phản hồi và kiểm tra quyền ở API. | `https://tasks-api.example.com`. |
| **Introspection endpoint** | Giao diện AS nhận yêu cầu kiểm tra token từ bên được phép. | `POST https://auth.example.com/oauth2/introspect`. |
| **Opaque access token** | Giá trị bí mật mà Client trình RS; RS không tự suy luận claims từ chuỗi. | `opq_72Q_demo`. |
| **Introspection response** | Dữ liệu JSON được AS trả, gồm `active` và metadata tùy chọn. | `{"active":true,"scope":"tasks:read"}`. |

Sơ đồ minh họa:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: GET /v1/tasks + Bearer opaque token
    RS->>AS: POST introspect (RS được xác thực)
    AS->>AS: Kiểm tra token, hạn, thu hồi và quyền tiết lộ metadata
    AS-->>RS: JSON active, scope, aud, exp...
    RS->>RS: Đối chiếu issuer, audience, lifetime, scope, quyền trên task
    alt Hợp lệ và đủ quyền
        RS-->>C: 200 OK + dữ liệu được phép
    else Token không được chấp nhận
        RS-->>C: 401 Unauthorized
    else Token hợp lệ nhưng thiếu quyền
        RS-->>C: 403 Forbidden
    end
```

**Cần phân biệt hai kênh:** Client gọi API bằng bearer access token; RS gọi AS bằng **thông tin xác thực riêng của RS** theo phương thức AS hỗ trợ. Credentials của RS dùng cho introspection không phải access token của người dùng, và không được trao cho Client.

## 3. Cấu trúc response theo RFC 7662

RFC 7662 định nghĩa phản hồi JSON của token introspection. Thuộc tính duy nhất **bắt buộc** là:

- **`active`:** giá trị Boolean `true` hoặc `false`, do AS quyết định theo trạng thái token và chính sách áp dụng.

Các thuộc tính khác được AS trả **khi phù hợp** và có thể bị hạn chế để bảo vệ thông tin. Không được suy luận rằng RS sẽ luôn thấy tất cả claims được liệt kê trong RFC.

### 3.1. Response cho token đang hoạt động

Ví dụ **minh họa**, không phải token hoặc endpoint production:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "tasks:read tasks:write",
  "client_id": "tasks-web",
  "token_type": "Bearer",
  "exp": 1893456000,
  "iat": 1893452400,
  "nbf": 1893452400,
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "jti": "token-id-42"
}
```

Ở đây `Cache-Control: no-store` là **lựa chọn bảo vệ response qua HTTP** của ví dụ, không có nghĩa RS không thể lưu kết quả introspection trong một **cache nội bộ được bảo vệ và thiết kế theo chính sách**. Cache nội bộ phải có TTL và quyền truy cập riêng. AS có thể dùng header cache khác theo profile; RS phải hiểu cách phản hồi được phép lưu trong kiến trúc.

### 3.2. Response cho token không hoạt động

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": false
}
```

**HTTP 200 với `active=false` là phản hồi introspection hợp lệ**, không phải lỗi endpoint. RFC 7662 khuyến nghị không trả thêm thông tin về một token không hoạt động, nhằm giảm lộ thông tin. Trong ngữ cảnh cụ thể, `false` có thể phản ánh token hết hạn, đã thu hồi, không tồn tại, không phù hợp chính sách hoặc AS không cho phép bên introspect nhận thông tin. **RS không thể kết luận chính xác nguyên nhân chỉ từ `active=false`**.

### 3.3. Response khi chính endpoint bị lỗi

Nếu RS dùng sai credential hoặc không được phép gọi endpoint, AS có thể trả HTTP lỗi, ví dụ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
Content-Type: application/json

{
  "error": "invalid_client"
}
```

Đây là **ví dụ lỗi xác thực RS với AS**; mã HTTP, challenge và body cụ thể do giao thức/phương thức xác thực và nhà cung cấp quyết định. RS không được biến một HTTP 401 ở introspection endpoint thành kết luận “access token của người dùng đã bị thu hồi”.

**Ba trạng thái cần tách bạch:**

1. **HTTP thành công + JSON `active=true`:** AS xác nhận token đang hoạt động; RS tiếp tục các kiểm tra quyền.
2. **HTTP thành công + JSON `active=false`:** AS xác nhận token **không được chấp nhận** theo đánh giá của AS; RS từ chối.
3. **HTTP lỗi, timeout, TLS lỗi, JSON lỗi hoặc response không tin cậy:** RS **chưa có kết quả xác minh hợp lệ**; phải fail closed, xử lý sự cố hạ tầng/cấu hình và chỉ dùng cache còn hợp lệ nếu chính sách cho phép.

## 4. Ý nghĩa và kiểu dữ liệu của các trường

| Trường | Kiểu dữ liệu điển hình | Ý nghĩa | Quy tắc diễn giải |
|---|---|---|---|
| **`active`** | **Boolean**, bắt buộc | AS đánh giá token đang hoạt động. | Chỉ `true` kiểu Boolean mới là active; không chấp nhận chuỗi `"true"`, số `1` hoặc null thay thế. |
| **`scope`** | String | Danh sách scope, cách nhau bằng dấu cách. | Parse thành **tập scope chính xác**; tên scope do AS/RS thống nhất. |
| **`client_id`** | String | OAuth Client được cấp token. | Không đồng nhất `client_id` với người dùng cuối hoặc subject. |
| **`username`** | String | Tên/định danh dễ đọc của resource owner trong ngữ cảnh phù hợp. | Không dùng làm khóa định danh bảo mật nếu không có hợp đồng ràng buộc. |
| **`token_type`** | String | Kiểu token, ví dụ `Bearer`. | RS chỉ xử lý kiểu token đã cấu hình hỗ trợ. |
| **`exp`** | NumericDate | Thời điểm token hết hạn. | Unix epoch **giây**, không phải mili-giây. |
| **`iat`** | NumericDate | Thời điểm phát hành token. | Không đủ để tự xác định token còn hiệu lực nếu thiếu `exp`/chính sách. |
| **`nbf`** | NumericDate | Thời điểm trước đó token không được chấp nhận. | Chỉ áp dụng nếu được cung cấp và thuộc hợp đồng của AS. |
| **`sub`** | String | Subject được AS gắn với token. | Có thể là người dùng, service hoặc chủ thể khác; phụ thuộc grant. |
| **`aud`** | String hoặc danh sách string | Audience/tài nguyên đích của token. | Đối chiếu **định danh chính xác** với expected audience của RS. |
| **`iss`** | String | Issuer/token AS. | So với issuer đã được cấu hình tin cậy, nếu hợp đồng yêu cầu trường này. |
| **`jti`** | String | Định danh riêng của token khi AS cung cấp. | Không mặc định là chuỗi bearer token; không thay cho kiểm `active`. |

**Lưu ý về tính bắt buộc:** Ngoài `active`, các trường trên là **tùy chọn theo RFC 7662**. “Tùy chọn theo RFC” không có nghĩa RS phải bỏ kiểm tra. **Hợp đồng bảo mật giữa RS và AS có thể yêu cầu `aud`, `scope`, `exp`, `iss` hoặc các metadata khác**; nếu trường bắt buộc theo hợp đồng không có hoặc sai kiểu, RS phải từ chối và ghi nhận lỗi tích hợp.

### 4.1. Các trường mở rộng

AS có thể trả trường tùy biến theo profile, chẳng hạn:

```json
{
  "active": true,
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "tenant_id": "tenant-17",
  "permissions_version": 8
}
```

`tenant_id` và `permissions_version` ở đây là **trường mở rộng minh họa, không phải trường chuẩn bắt buộc của RFC 7662**. RS chỉ được sử dụng khi AS và RS có hợp đồng rõ ràng về tên, kiểu, ý nghĩa, cách cập nhật và quyền tiết lộ.

Với access token bị ràng buộc người gửi (sender-constrained) như mTLS hoặc DPoP, hệ thống có thể truyền metadata xác nhận khóa/chứng chỉ, ví dụ một thông tin `cnf` theo profile hỗ trợ. Chỉ đọc metadata ràng buộc **không đủ**: RS còn phải xác minh **bằng chứng người gửi đang sở hữu khóa** theo giao thức liên quan.

## 5. `active` là quyết định gì, và không quyết định gì?

RFC 7662 mô tả trạng thái `active` do AS đánh giá; AS có thể xét nhiều điều kiện hơn thời hạn:

- Token có được AS nhận diện và chấp nhận không?
- Token đã tới thời điểm bắt đầu và chưa quá thời hạn chưa?
- Token có bị thu hồi hoặc grant/client liên quan bị vô hiệu không?
- Token có đáp ứng các chính sách AS hiện hành không?
- Bên gọi introspection có được phép biết trạng thái/metadata đó không?

**`active=true` không có nghĩa token được dùng ở mọi resource server.** Một token có thể active và có `scope=tasks:read` nhưng `aud` là `https://billing-api.example.com`. Tasks API vẫn phải từ chối vì sai audience.

**`active=true` không cấp quyền trên mọi bản ghi.** Người dùng `user-42` chỉ được đọc các task thuộc dự án mình được phép. RS cần kiểm quyền ở lớp dữ liệu/nghiệp vụ, không dựa duy nhất vào scope.

**`active=false` không nói tại sao.** Không trả cho Client thông điệp suy đoán như “token thuộc người dùng bị khóa” chỉ từ giá trị này. API có thể trả lỗi Bearer `invalid_token` phù hợp mà không lộ nội bộ.

### 5.1. Chú ý trạng thái khi token bị thu hồi

Với opaque reference token, AS có thể cập nhật bản ghi thành revoked và những lần introspection mới trả `active=false`. Tuy vậy, RS có thể vẫn có **cache response `active=true` cũ**, nên tác động thu hồi tại RS có thể trễ. Hiệu lực trong thực tế = **trạng thái tại AS + độ tươi của kết quả RS đang dùng**.

### 5.2. Token còn `exp` nhưng không hoạt động

Ví dụ:

```text
AS issued_at:  10:00
AS expires_at: 10:10
AS revoked_at: 10:02
RS introspect: 10:03 -> active=false
```

Mặc dù token chưa hết hạn tự nhiên, revocation khiến AS đánh giá không hoạt động. Không dùng `exp > now` để “sửa” kết luận `active=false` thành active.

## 6. `scope` trong response và cách kiểm đúng quyền

`scope` cho biết **phạm vi đã cấp**, không phải toàn bộ quyền Client đã yêu cầu. RFC 7662 mô tả scope dưới dạng chuỗi các tên scope phân cách bằng dấu cách, ví dụ:

```json
{
  "active": true,
  "scope": "tasks:read tasks:write"
}
```

RS cần tách thành các phần tử độc lập rồi kiểm đúng phần tử yêu cầu, ví dụ:

```text
grantedScopes = {"tasks:read", "tasks:write"}

GET    /v1/tasks       -> require "tasks:read"
POST   /v1/tasks       -> require "tasks:write"
DELETE /v1/tasks/{id}  -> require "tasks:delete"
```

Lỗi thường gặp là `scope.includes("tasks:read")`, vốn có thể **chấp nhận nhầm** `tasks:read-all` hoặc một chuỗi dài hơn. Không diễn giải `tasks:write` bao hàm `tasks:read` trừ khi chính sách đã quy định và được kiểm thử tường minh.

| Token scope thực cấp | API yêu cầu | Kết quả về scope |
|---|---|---|
| `tasks:read` | `GET /tasks` cần `tasks:read` | Đạt. |
| `tasks:read` | `POST /tasks` cần `tasks:write` | Thiếu, thường `403`. |
| `tasks:read-all` | `GET /tasks` cần `tasks:read` | Không đạt nếu không có quan hệ scope được khai báo rõ. |
| Không có `scope` | `GET /tasks` bắt buộc scope | Không đạt. |
| `tasks:read tasks:write` | `DELETE /tasks` cần `tasks:delete` | Không đạt. |

Nếu AS trả scope tùy chọn mà RS **cần scope để bảo vệ endpoint**, việc thiếu scope phải làm kết quả kiểm tra **thất bại**, không được coi là “full access”. Với Client Credentials, `sub` có thể không đại diện cho người dùng; RS cần kiểm chính sách dành cho dịch vụ thay vì gán mặc định quyền người dùng.

## 7. `aud` và `iss`: token đến từ ai và dành cho API nào?

**Issuer** nhận diện nguồn phát hành token; **audience** nhận diện đích được phép sử dụng. Một issuer có thể phát token cho nhiều Resource Server.

Giả sử:

```text
trusted_issuer = https://auth.example.com
tasks_expected_audience = https://tasks-api.example.com
billing_expected_audience = https://billing-api.example.com
```

AS trả response:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": "https://billing-api.example.com",
  "scope": "tasks:read"
}
```

Tasks API phải từ chối do **`aud` sai**, dù issuer đáng tin, token đang hoạt động và tên scope phù hợp thao tác đọc. Không dùng `Host`, `Origin` hay header Client tự gửi làm **expected audience**; đó phải là cấu hình RS/route tin cậy.

### 7.1. Audience chuỗi hoặc mảng

Introspection metadata có thể dùng:

```json
{
  "active": true,
  "aud": [
    "https://tasks-api.example.com",
    "https://reports-api.example.com"
  ]
}
```

Nếu RS cho phép token **đa audience**, kiểm xem tập `aud` chứa định danh audience đã được phê duyệt cho API. Nếu chính sách yêu cầu token dành riêng một audience, RS có thể từ chối token đa audience dù có phần tử khớp. Việc so khớp phụ thuộc hợp đồng nhưng **không được kiểm bằng substring/prefix**.

Ví dụ `https://tasks-api.example.com.evil.test` không được xem như `https://tasks-api.example.com`.

### 7.2. Khi AS không trả `aud` hoặc `iss`

Các trường này không bắt buộc theo RFC 7662, nên một số AS có thể không trả. Nếu RS yêu cầu kiểm tra audience/issuer theo metadata mà response không đáp ứng, **fail closed** và xử lý bằng hợp đồng tích hợp: cấu hình AS để trả metadata, tạo token theo resource phù hợp hoặc dùng cơ chế ràng buộc tin cậy khác đã thiết kế rõ.

Không hạ chính sách thành “không có audience thì dùng được mọi API”. Khi nhiều issuer hoặc tenant cùng dùng endpoint gateway, cần phân vùng theo issuer và ngữ cảnh tenant đã xác minh để tránh nhận nhầm token từ miền tin cậy khác.

## 8. `exp`, `iat` và `nbf` trong response

Các trường thời gian này được biểu diễn dạng **NumericDate**, tức số giây theo Unix epoch, không phải mili-giây. Ví dụ:

```json
{
  "active": true,
  "iat": 1893455700,
  "nbf": 1893455700,
  "exp": 1893456000
}
```

Trong ví dụ, `exp - iat = 300` giây. Đây không phải công thức luôn đúng để suy ra lifetime; AS có thể sử dụng thời điểm bắt đầu khác, thu hồi trước hạn hoặc không trả `iat`/`nbf`.

**RS xử lý thế nào?**

1. Nếu AS cung cấp `exp`, so với thời gian hiện tại bằng cùng đơn vị; không cho cache metadata dương vượt quá hạn token.
2. Nếu AS cung cấp `nbf`, kiểm tra token không được chấp nhận trước thời điểm bắt đầu theo hợp đồng và dung sai đồng hồ có giới hạn.
3. Nếu `exp` bị thiếu trong khi hợp đồng yêu cầu, từ chối và ghi nhận lỗi tích hợp; nếu được phép thiếu, áp dụng TTL cache thận trọng độc lập.
4. Nếu `active=true` nhưng `exp` đã quá hạn rõ ràng, hoặc `nbf` ở tương lai trái chính sách, xem response **không đáp ứng tính nhất quán cần thiết**; fail closed và báo bất thường AS/clock.
5. Không suy ra `exp` từ `iat + TTL` do Client tự nêu. **AS là nguồn tin cậy của thời hạn token**.

### 8.1. Ví dụ sai đơn vị giây và mili-giây

```javascript
// Chỉ minh họa cách thống nhất đơn vị, không thay OAuth validator.
const expSeconds = 1893456000;
const nowSeconds = Math.floor(Date.now() / 1000);

if (nowSeconds >= expSeconds) {
  // Kết quả introspection dương này không còn được tin.
}
```

Không so trực tiếp `expSeconds` với `Date.now()` vì `Date.now()` trả mili-giây. Khi đã có thư viện xử lý introspection/JWT đáng tin, ưu tiên thư viện đó thay vì tự viết logic thời gian rải rác.

## 9. Kết nối request, response và quyết định HTTP ở API

Một luồng đầy đủ:

### 9.1. Client trình token

```http
GET /v1/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_72Q_demo
```

### 9.2. RS gọi introspection

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_72Q_demo&token_type_hint=access_token
```

`token_type_hint` là **gợi ý** loại token, không phải chứng cứ xác minh; AS có thể xác định loại token theo cách riêng. RS phải được phép gọi endpoint, gửi qua TLS và bảo vệ credential lẫn chuỗi token.

### 9.3. AS trả response

```json
{
  "active": true,
  "scope": "tasks:read",
  "client_id": "tasks-web",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

### 9.4. RS kiểm tra nhiều điều kiện

```mermaid
flowchart TD
    A[Nhận Bearer token] --> B[Tra cache còn hợp lệ hoặc introspect]
    B --> C{HTTP/TLS/JSON đáng tin?}
    C -->|Không| Z[Fail closed, lỗi dịch vụ phù hợp]
    C -->|Có| D{active là Boolean true?}
    D -->|Không| X[401 invalid_token]
    D -->|Có| E{Issuer, audience, thời gian, loại token đúng?}
    E -->|Không| X
    E -->|Có| F{Scope đủ cho API?}
    F -->|Không| Y[403 insufficient_scope]
    F -->|Có| G{Quyền trên object/tenant?}
    G -->|Không| Y
    G -->|Có| H[Cho xử lý request]
```

**Chính sách truy cập trên dữ liệu** nằm ở RS; ví dụ token có `tasks:read` chưa đủ cho phép xem công việc của dự án khác. Khi thiếu quyền trên tài nguyên, API có thể chọn `403` hoặc `404` theo chính sách tránh tiết lộ tài nguyên.

### 9.5. Mã lỗi không được đánh đồng

| Tình huống | Ý nghĩa | Phản ứng thường gặp ở RS |
|---|---|---|
| Client không gửi token | Chưa có bằng chứng truy cập. | `401` với Bearer challenge thích hợp. |
| Introspection `active=false` | AS không chấp nhận token. | `401 invalid_token`. |
| `active=true` nhưng sai issuer/audience/expiry | Token không hợp lệ **cho RS này**. | `401 invalid_token`. |
| Token hợp lệ cho RS nhưng thiếu `scope` | Đã xác minh, thiếu quyền hành động. | `403 insufficient_scope`. |
| Token hợp lệ nhưng không có quyền trên bản ghi | Thiếu quyền nghiệp vụ. | `403` hoặc `404` theo chính sách. |
| Introspection timeout/`5xx`/TLS lỗi | Không có bằng chứng xác minh mới. | Fail closed; lỗi dịch vụ như `503` khi phù hợp. |
| RS dùng sai credential introspection | Lỗi cấu hình/xác thực RS với AS. | Fail closed; cảnh báo vận hành, không kết luận token bị thu hồi. |

Ví dụ token không được chấp nhận:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Ví dụ token được chấp nhận nhưng thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="tasks:write"
Cache-Control: no-store
```

Không phản hồi cho Client các thông tin nhạy cảm như “token thuộc người dùng nào” hoặc nguyên nhân chính xác của `active=false` nếu không có căn cứ và quyền tiết lộ.

## 10. Xây parser/validator response vững chắc

RS phải coi response như **dữ liệu từ một hệ thống bên ngoài có hợp đồng tin cậy**, chứ không phải object nội bộ luôn đúng kiểu. Ngay cả khi AS được tin cậy, lỗi phiên bản phần mềm hoặc sai cấu hình vẫn có thể tạo response thiếu field, sai kiểu hoặc tự mâu thuẫn.

### 10.1. Quy tắc parse tối thiểu

- Chỉ nhận response từ **đúng endpoint introspection đã cấu hình**, qua TLS được xác minh; bảo đảm RS xác thực với AS và được quyền nhận metadata.
- Kiểm HTTP status, `Content-Type` và JSON hợp lệ trước khi dùng nội dung.
- Giới hạn kích thước response, thời gian đọc và độ sâu cấu trúc để tránh làm cạn tài nguyên RS.
- Yêu cầu top-level object JSON và **`active` đúng kiểu Boolean**, không ép `"true"` thành `true`.
- Đối với `active=false`, từ chối token mà không tận dụng các claims khác để cấp quyền.
- Đối với `active=true`, kiểm tất cả metadata **bắt buộc theo hợp đồng RS**: `scope`, `aud`, `iss`, `exp`, type và ràng buộc riêng nếu có.
- Từ chối giá trị sai kiểu/định dạng trong các trường bắt buộc; không tự dùng default audience hay default scope rộng.
- Sau xác minh metadata, kiểm **scope và quyền nghiệp vụ** trên mỗi request.

### 10.2. Pseudocode minh họa

```text
function verifyOpaqueAccessToken(token, routePolicy):
    cached = lookupTrustedIntrospectionCache(token, routePolicy.asContext)

    if cached is fresh and meets cachePolicy:
        response = cached.verifiedResponse
    else:
        result = introspectOverTLSWithRsAuthentication(
            routePolicy.trustedAsEndpoint, token
        )

        if result.timeout or result.tlsError or result.httpError:
            return SERVICE_UNAVAILABLE   // fail closed

        if not isSuccessfulJsonResponse(result):
            return SERVICE_UNAVAILABLE   // response lỗi, không xác minh được

        response = parseBoundedJsonObject(result.body)

        if response parse failed or not isBoolean(response.active):
            return SERVICE_UNAVAILABLE   // lỗi hợp đồng AS

        if response.active:
            cachePositiveForBoundedTtl(token, routePolicy.asContext, response)

    if response.active != true:
        return INVALID_TOKEN

    if not trustedIssuerMatchesContract(response.iss, routePolicy):
        return INVALID_TOKEN

    if not exactAudienceMatches(response.aud, routePolicy.expectedAudience):
        return INVALID_TOKEN

    if not timeAndTokenTypeChecksPass(response, routePolicy):
        return INVALID_TOKEN

    scopes = parseExactScopeSet(response.scope)
    if not scopesContainRequiredAction(scopes, routePolicy):
        return INSUFFICIENT_SCOPE

    return VERIFIED_SECURITY_CONTEXT(response)
```

Pseudocode chỉ mô tả thứ tự điều kiện. Trong ứng dụng thật, mã HTTP trả ra và khả năng cache dựa trên thư viện tích hợp, AS contract và policy được phê duyệt. **Quan trọng:** “lỗi parse” phải thuộc trạng thái **không xác minh được**, chứ không bị biến thành `active=true` để giữ hệ thống hoạt động.

### 10.3. Khi JSON có trường thừa

RS có thể bỏ qua trường mở rộng chưa biết nếu hợp đồng cho phép và trường đó không làm thay đổi nghĩa của metadata quan trọng. Ngược lại, với trường bắt buộc nhưng sai kiểu (ví dụ `aud` là object, `exp` là chuỗi không hợp lệ hoặc `scope` không phải string), **không được cố ép kiểu để tiếp tục cấp quyền**.

Nếu AS cung cấp metadata tenant/policy version, RS cần kiểm đúng schema và nguồn tin cậy; không mặc định mọi `sub` là người dùng cuối hoặc mọi claim `permissions` có cùng ngữ nghĩa.

## 11. Caching response introspection

Một RS introspect **mọi request** sẽ có độ trễ mạng và phụ thuộc AS. Cache response `active=true` trong thời gian ngắn là lựa chọn vận hành phổ biến, nhưng mang theo một **cửa sổ chậm phát hiện thu hồi/thay đổi quyền**.

### 11.1. TTL dương

Nếu AS trả `exp` đáng tin, có thể áp dụng giới hạn minh họa:

```text
positive_cache_ttl = max(
  0,
  min(policy_cache_max_seconds, token_exp - now_seconds - safety_margin_seconds)
)
```

Nếu `exp` không có nhưng AS contract vẫn cho phép dùng `active`, RS cần TTL tối đa thận trọng riêng, không bao giờ cache vô hạn. Cũng phải giới hạn bởi yêu cầu phản ánh revocation/quyền và các cơ chế invalidation phù hợp.

**Ví dụ:** RS introspect lúc 10:00:00, nhận `active=true` và cache tối đa 15 giây. AS thu hồi token lúc 10:00:05. Nếu không có sự kiện invalidation, RS có thể tiếp tục tin cache đến khoảng 10:00:15. Đó là **độ trễ thu hồi** do cache, dù AS đã đánh dấu revoked.

### 11.2. Cache âm

Cache `active=false` có thể giảm tải từ token sai hoặc tấn công gửi nhiều token không hợp lệ. Tuy nhiên, cần:

- TTL riêng, thường thận trọng và giới hạn, vì quyết định âm không phải luôn có cùng nguyên nhân.
- Chống attacker tạo vô số khóa cache ngẫu nhiên gây memory exhaustion.
- Phân biệt response âm hợp lệ với **HTTP lỗi/timeout**: không tạo cache “token invalid” từ lỗi hạ tầng.
- Bảo đảm không cache dữ liệu theo token thô ở một hệ thống có thể đọc công khai.

### 11.3. Cache key và chống nhầm ngữ cảnh

**Không** cache kết luận `token → allowed=true` rồi tái sử dụng cho mọi API. Cần giữ metadata tin cậy và kiểm audience/scope của từng route.

```text
cache_key:
    secure_digest(token)
    + trusted_as_partition
    + introspection_client_or_visibility_context

cache_value:
    active
    verified_scope_set
    verified_audience_set
    issuer
    token_type
    exp
    fetched_at
    valid_until

on_each_request:
    if entry fresh:
        verify expected API audience
        verify required scope
        verify object/tenant permission
```

Một AS có thể trả metadata khác nhau tùy RS nào gọi introspection. Nếu chia sẻ cache, phải tách theo quyền **introspection client** và tenant/issuer để tránh một RS dùng metadata không được phép thấy.

### 11.4. Race giữa cache và sự kiện revocation

Nếu AS phát sự kiện invalidation, RS phải tính trường hợp:

1. Introspection request bắt đầu khi token còn active.
2. AS thu hồi token và gửi sự kiện invalidation.
3. RS xóa cache, rồi response `active=true` cũ đến muộn.
4. RS ghi lại response cũ vào cache nếu không có cơ chế chống race.

Có thể dùng generation/version hoặc đồng bộ cập nhật cache để tránh đưa dữ liệu cũ trở lại, cộng TTL ngắn làm hàng rào cuối. Sự kiện bị mất, node tạm offline và nhiều region cũng phải được đưa vào SLO thu hồi.

## 12. Bảo vệ endpoint và response khỏi lộ thông tin

Introspection có thể tiết lộ ai đang dùng ứng dụng, scope, subject, client ID, audience, thời gian sống và quyền đã cấp. **Bảo vệ response quan trọng không kém bảo vệ token**.

### 12.1. Từ phía Authorization Server

- Cung cấp endpoint qua **HTTPS** và áp dụng cơ chế xác thực Client/RS được hỗ trợ, chẳng hạn client secret với HTTP Basic trong môi trường phù hợp, mTLS hoặc private-key JWT.
- Áp dụng **authorization**: RS chỉ được biết metadata token theo chính sách. RS A không mặc nhiên có quyền tra cứu token cho RS B.
- Hạn chế fields nhạy cảm và lượng thông tin phản hồi; response `active=false` không nên tiết lộ danh tính hoặc nguyên nhân cụ thể.
- Rate limit, đo độ trễ, bảo vệ trước các token ngẫu nhiên/kích thước lớn và kiểm soát chi phí tra cứu.
- Giữ nhất quán giữa token store, revocation, expiration và introspection để tránh trả `active=true` cho token đã bị vô hiệu hóa theo nguồn sự thật.

### 12.2. Từ phía Resource Server

- Cấu hình **introspection endpoint tin cậy**, không lấy endpoint URL từ input Client hoặc header token chưa xác minh; tránh SSRF và nhầm issuer.
- Giữ credential introspection trong secret manager/cấu hình an toàn, không gửi credential về frontend.
- Sử dụng TLS và xác minh server identity; đặt timeout và giới hạn retry để không khiến AS quá tải.
- Không log `Authorization` header, raw access token, refresh token hay toàn bộ response chứa metadata nhạy cảm.
- Chỉ cho người vận hành đủ quyền xem telemetry/tình trạng xác minh; nếu cần liên kết request, dùng ID hoặc digest an toàn có thời hạn.
- Không truyền toàn bộ introspection response qua các microservice mà không có cơ chế xác thực và bảo vệ tính toàn vẹn của security context.

**Token được mã hóa?** Opaque chỉ có nghĩa bên nhận không có cấu trúc để tự diễn giải. Token opaque bearer bị đánh cắp vẫn có thể được dùng lại. Hệ thống nên giảm quyền và TTL, tránh lộ token; nếu cần chống replay mạnh hơn, xem xét sender-constrained token theo hạ tầng hỗ trợ.

## 13. Introspection response với JWT và hệ thống chuyển tiếp

Mặc dù thường dùng với opaque token, **introspection có thể được AS hỗ trợ cho những token khác**, gồm JWT access token nếu AS cho phép. Điểm khác biệt là:

| Khía cạnh | Opaque + introspection | JWT access token được RS xác minh cục bộ |
|---|---|---|
| Cách lấy metadata | RS gọi AS và nhận response `active`, scope, aud, exp... | RS xác minh chữ ký, issuer, audience, thời hạn rồi tin claims theo profile. |
| Thu hồi trước hạn | Introspection mới có thể trả `active=false`; cache vẫn trễ. | JWT còn chữ ký/`exp` không tự thay đổi khi AS revoke; cần trạng thái bổ sung để thu hồi sớm. |
| Phụ thuộc hạ tầng | RS phụ thuộc introspection, có thể cache ngắn. | RS cần khóa tin cậy/JWKS, chính sách xoay khóa và có thể kiểm offline. |
| Quyền API | Luôn kiểm scope, audience và quyền trên tài nguyên. | Luôn kiểm scope, audience và quyền trên tài nguyên. |

Nếu RS đang hỗ trợ song song opaque và JWT, mỗi token phải đi qua **bộ xác minh phù hợp được cấu hình rõ**. Không xem chuỗi có dấu chấm là JWT access token hợp lệ; không bỏ qua chữ ký JWT rồi lấy claims từ payload chưa xác minh. Nếu JWT validator thất bại, không tự động fallback qua một đường introspection dễ dãi để lách chính sách.

**ID token không phải access token:** ID token của OpenID Connect phục vụ Client trong ngữ cảnh xác thực. RS không chấp nhận ID token chỉ vì có `sub` hoặc vì AS phát hành từ cùng issuer. Mọi loại token phải thỏa profile/type và audience dành cho RS.

## 14. Xử lý lỗi và khả năng chịu lỗi

### 14.1. Timeout và circuit breaker

Introspection thêm một phụ thuộc runtime: nếu AS chậm hoặc quá tải, RS có thể chậm theo. Một hệ thống thực tế nên có **timeout**, retry với giới hạn, circuit breaker, giới hạn số kết nối đồng thời và cache dương với TTL phù hợp.

**Fail closed** có nghĩa request được bảo vệ không được phục vụ khi RS chưa xác minh token qua nguồn đáng tin cậy và không có cache còn hiệu lực. Không có nghĩa mọi lỗi đều phải trả `401`: một AS timeout có thể được biểu thị là **`503 Service Unavailable`** để phân biệt lỗi hệ thống với token không hợp lệ.

### 14.2. State machine xử lý response

```mermaid
stateDiagram-v2
    [*] --> RequestReceived
    RequestReceived --> IntrospectOrCache
    IntrospectOrCache --> TransportError: Timeout / TLS / HTTP lỗi
    IntrospectOrCache --> InvalidResponse: JSON / schema sai
    IntrospectOrCache --> Inactive: active=false
    IntrospectOrCache --> Active: active=true
    TransportError --> FailClosed
    InvalidResponse --> FailClosed
    Inactive --> RejectToken
    Active --> PolicyCheck
    PolicyCheck --> RejectToken: Sai issuer / audience / lifetime
    PolicyCheck --> RejectPermission: Thiếu scope / quyền
    PolicyCheck --> Allow: Tất cả điều kiện đạt
    FailClosed --> [*]
    RejectToken --> [*]
    RejectPermission --> [*]
    Allow --> [*]
```

Không retry vô hạn trên response `active=false`: đó là quyết định hợp lệ của AS. Không coi lỗi `500`/`503` của introspection là token hết hạn; hai tình trạng có ý nghĩa vận hành và trải nghiệm Client khác nhau.

## 15. Ma trận kiểm thử response introspection

Một hệ thống nên kiểm bằng **token thử nghiệm được AS phát hợp lệ**, các response giả lập lỗi có kiểm soát và tình huống cache/thu hồi. Không dùng raw token production trong fixtures.

| Kịch bản | Response/điều kiện | Kết quả kỳ vọng tại RS |
|---|---|---|
| Token hợp lệ | `active=true`, đúng issuer/audience/scope/thời hạn. | Cho phép nếu quyền trên bản ghi đạt. |
| Token hết hạn | `active=false` hoặc `exp` quá hạn. | `401 invalid_token`. |
| Token đã revoke | AS trả `active=false` ở lần introspection mới. | `401`; đo độ trễ khi có cache. |
| Token không biết | `{"active":false}`. | `401`, không hiển thị “token không tồn tại” một cách suy đoán. |
| `active` dạng chuỗi | `{"active":"true"}`. | Từ chối response sai schema; không ép kiểu thành true. |
| Thiếu `active` | `{"scope":"tasks:read"}`. | Từ chối response lỗi hợp đồng. |
| `active=null` | `{"active":null}`. | Từ chối response lỗi hợp đồng. |
| Response không phải object | Mảng, string hoặc JSON lỗi. | Fail closed, ghi nhận lỗi tích hợp AS. |
| Sai issuer | `active=true`, `iss` không được tin cậy. | `401` nếu hợp đồng kiểm issuer. |
| Sai audience | `active=true`, `aud=billing-api` nhưng RS là Tasks API. | `401 invalid_token`. |
| Thiếu audience bắt buộc | `active=true`, không có `aud`. | Từ chối theo policy; cảnh báo sai hợp đồng. |
| Audience sai kiểu | `aud` là object/null/mảng hỗn hợp. | Từ chối, không tự ép kiểu. |
| Scope thiếu | Có đúng audience nhưng không có `tasks:write` cho POST. | `403 insufficient_scope`. |
| Substring scope | Có `tasks:read-all` nhưng API cần `tasks:read`. | Không chấp nhận như cùng scope. |
| `exp` trong quá khứ | `active=true` nhưng `exp` rõ ràng quá hạn. | Từ chối, báo bất thường state/clock. |
| `nbf` tương lai | `active=true` nhưng chưa tới `nbf`. | Từ chối theo hợp đồng. |
| Introspection HTTP 401 | RS credential sai. | Fail closed, điều tra xác thực RS; không kết luận bearer token bị revoke. |
| Introspection timeout | Không có cache còn hợp lệ. | Fail closed, lỗi dịch vụ phù hợp; có cảnh báo. |
| Response rỗng hoặc HTML | HTTP 200 nhưng body không phải JSON hợp lệ. | Fail closed, không cho quyền. |
| Lộ metadata | RS không được phép introspect token của RS khác. | AS thực thi giới hạn thông tin và không tiết lộ vượt quyền. |
| Cache trước revoke | RS cache `active=true`, AS vừa revoke. | Chặn trong thời gian thu hồi đã cam kết; không cache vô hạn. |
| Cache nhầm RS | Cache token cho Tasks API được dùng ở Billing API. | Billing vẫn kiểm audience của chính nó và từ chối. |
| Đồng hồ lệch | AS/RS có lệch thời gian nhỏ. | Kiểm TTL và time claims với dung sai có giới hạn. |
| Client Credentials | Token của service, không có người dùng cuối. | Không mặc định `sub` là người dùng; áp dụng service policy. |
| Token ràng buộc người gửi | Response có metadata binding; request thiếu bằng chứng. | Từ chối dù `active=true` và đúng audience. |

Trong test tích hợp, nên phân biệt **tín hiệu do AS trả** với **quyết định mà RS đưa ra**: response active có thể vẫn dẫn đến `403` do permission, còn lỗi TLS có thể dẫn đến `503` dù token đang hoạt động tại AS.

## 16. Quan sát vận hành và bảo vệ dữ liệu

Một số chỉ số hữu ích:

- Phần trăm introspection response `active=true` và `active=false` theo AS, client/service và môi trường; tránh nhãn metric có số lượng giá trị quá lớn.
- Tỷ lệ response **thiếu `active`**, sai kiểu `aud`/`scope`/`exp`, thiếu field mà RS bắt buộc.
- Số lỗi xác thực introspection client, lỗi TLS, timeout, 4xx/5xx, p95/p99 latency.
- Cache hit/miss, tuổi entry dương, TTL thực tế và số sự kiện vô hiệu hóa cache.
- Thời gian từ revoke tại AS đến khi RS từ chối token trong bài kiểm thử kiểm soát.
- Tỷ lệ `401` do token inactive/sai issuer/audience và `403` do thiếu scope/quyền nghiệp vụ.
- Chênh lệch trạng thái khi triển khai theo region hoặc chuyển đổi version của AS/RS.

**Tránh ghi log** raw Bearer token, credential introspection, refresh token hoặc toàn bộ JSON response với chủ thể/claim nhạy cảm. Log dạng **request ID, service/route, loại lỗi, độ trễ và mã kết quả đã chuẩn hóa**; định danh dùng để đối chiếu phải được thiết kế để hạn chế rò dữ liệu.

Khi quan sát có nhiều `active=false`, không thể tự kết luận có một đợt “token bị thu hồi”: đó có thể là token hết hạn, token rác, sai AS hoặc policy hạn chế tiết lộ. Cần dùng các nguồn vận hành **được phép và bảo mật** ở AS để phân tích sâu hơn.

## 17. Bài toán thực hành: hai API dùng chung Authorization Server

### 17.1. Bối cảnh giả định

- AS: `https://auth.example.com`.
- Tasks RS: `https://tasks-api.example.com`.
- Billing RS: `https://billing-api.example.com`.
- Client: `portal-web`.
- AS phát opaque token; RS gọi introspection hoặc dùng cache hợp lệ.
- Tasks API yêu cầu `tasks:read`; Billing API yêu cầu `billing:read`.

AS cấp một token cho Tasks API và trả response:

```json
{
  "active": true,
  "scope": "tasks:read",
  "client_id": "portal-web",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
```

### 17.2. Các quyết định tại Resource Server

**Tình huống A: Client gọi Tasks API để đọc task của dự án được phép.** RS kiểm token active, đúng issuer, audience, scope, thời hạn; sau đó kiểm quyền trên dự án. Nếu tất cả đạt, trả `200`.

**Tình huống B: Client tái sử dụng token này để đọc hóa đơn.** Billing API có thể introspect được `active=true`. Nhưng `aud` vẫn là Tasks API. Billing API trả `401 invalid_token` vì token không dành cho Billing API, ngay cả khi hệ thống muốn đơn giản hóa các quyền đọc.

**Tình huống C: Client gọi Tasks API để sửa task.** Token đúng audience nhưng chỉ có `tasks:read`. RS trả `403 insufficient_scope` nếu endpoint cần `tasks:write`.

**Tình huống D: AS thu hồi token, RS còn cache dương.** RS có thể tiếp tục tin token trong phần TTL còn lại nếu không có invalidation. Cần đo thời gian chặn token và điều chỉnh cache theo cam kết thu hồi.

**Tình huống E: AS introspection timeout khi RS chưa có cache.** RS không thể tự suy từ chuỗi opaque ra quyền hoặc thời hạn. RS fail closed và trả lỗi dịch vụ phù hợp, không cho dữ liệu đi qua.

### 17.3. Từ response đến security context chung

Một hệ thống có nhiều API có thể chuẩn hóa response đã xác minh thành security context nội bộ:

```text
VerifiedTokenContext {
    trusted_issuer
    approved_audiences
    granted_scopes
    subject_or_service
    client_id
    token_expires_at
    token_type
    verified_at
}
```

Context này **phải được tạo từ response introspection đã qua kiểm tra** và được bảo vệ khi truyền giữa các lớp/gateway; không nhận nguyên một object `VerifiedTokenContext` do Client tự gửi. Mỗi RS hoặc route vẫn cần kiểm **audience, scope và quyền nghiệp vụ của chính mình**.

## 18. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| “Introspection trả HTTP 200 nên token hợp lệ.” | HTTP 200 có thể chứa `active=false`. Phải kiểm Boolean `active`. |
| “`active=true` có nghĩa cho mọi API.” | Cần kiểm audience, scope, thời hạn và policy. |
| “`active=false` nghĩa token chắc chắn đã revoke.” | Có thể hết hạn, không biết, không được phép tiết lộ hoặc không đạt chính sách AS. |
| “HTTP 401 từ introspection endpoint nghĩa bearer token bị thu hồi.” | Có thể là **credential RS sai**; đây là lỗi gọi AS, không phải quyết định về token. |
| “Opaque token không chứa scope/audience.” | AS có thể liên kết scope/audience và công bố qua metadata introspection. |
| “Không có `aud` trong response thì token dùng được mọi nơi.” | Khi audience bắt buộc theo policy, thiếu trường phải bị từ chối. |
| “Có `scope=tasks:read-all` thì cũng có `tasks:read`.” | Chỉ đúng nếu có chính sách quan hệ scope cụ thể; không so substring. |
| “`exp` là mili-giây giống `Date.now()`.” | Thường là NumericDate tính bằng **giây**. |
| “Cứ cache response `active=true` đến hết lifetime token.” | Cache dài làm chậm revocation và cập nhật quyền; TTL phải theo chính sách. |
| “Nếu AS lỗi thì cứ cho qua để giữ API hoạt động.” | Khi không có xác minh/cached result hợp lệ, phải fail closed. |
| “RS có `sub` nên biết chắc đó là người dùng.” | Với một số grant, token đại diện service; ngữ nghĩa subject phụ thuộc AS/profile. |
| “Đổi sang JWT thì không cần kiểm audience.” | JWT cũng phải qua kiểm chữ ký, issuer, audience, lifetime và policy. |

## 19. Câu hỏi tự kiểm tra

**1.** Introspection trả HTTP 200 với `{"active":false}`. API có được tiếp tục xử lý không?  
**Trả lời:** Không. HTTP thành công chỉ cho biết endpoint trả phản hồi hợp lệ; `active=false` nghĩa token không được chấp nhận.

**2.** Introspection trả `{"active":"true"}`. Có thể ép sang Boolean rồi cho phép không?  
**Trả lời:** Không. `active` phải là Boolean theo schema; phản hồi sai kiểu phải bị xử lý như lỗi hợp đồng/xác minh.

**3.** AS trả `active=true`, `scope=tasks:read` và `aud=billing-api`. Tasks API có được cho đọc task không?  
**Trả lời:** Không, vì token sai audience. Scope đúng không thay thế audience.

**4.** Token active, đúng issuer/audience/scope, nhưng người dùng không có quyền xem task thuộc dự án khác. API có được trả task không?  
**Trả lời:** Không. RS còn phải kiểm quyền nghiệp vụ/ownership/tenant.

**5.** RS gọi introspection bị timeout, không có cache hợp lệ. Có được suy ra token không còn hoạt động và trả `401 invalid_token` không?  
**Trả lời:** Không nên kết luận token không hợp lệ từ timeout. Phải fail closed, ghi nhận lỗi hạ tầng và trả lỗi dịch vụ phù hợp, chẳng hạn `503`.

**6.** AS thu hồi một token lúc 10:00:05; RS cache `active=true` từ 10:00:00 với TTL 30 giây. API có thể vẫn chấp nhận token sau 10:00:05 không?  
**Trả lời:** Có thể, nếu không có invalidation và cache còn hợp lệ. Thiết kế phải tính độ trễ thu hồi đó vào SLO bảo mật.

**7.** AS introspection không trả `exp`. RS phải làm gì?  
**Trả lời:** Phụ thuộc hợp đồng: nếu `exp` bắt buộc thì từ chối; nếu AS được phép không trả, RS vẫn phải kiểm `active` và đặt TTL cache giới hạn, thận trọng.

## 20. Tài liệu chuẩn để tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): **chuẩn chính** cho cấu trúc response, `active` và metadata.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): các vai trò, cấp access token, scope và authorization grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): gửi Bearer access token, `invalid_token` và `insufficient_scope`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token và tác động đến trạng thái ở AS.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): ngữ nghĩa `exp`, `iat`, `nbf`, `aud`, `iss`, `sub`, `jti`.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): đối chiếu việc kiểm claims JWT với response introspection.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn access token theo tài nguyên/audience.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các nguyên tắc bảo vệ token và luồng OAuth 2.0.

**Ghi nhớ:** Response introspection là **dữ liệu trạng thái và metadata do Authorization Server công bố cho Resource Server được phép**. Chỉ `active` là trường bắt buộc theo RFC 7662; những trường khác phải được xử lý theo hợp đồng xác minh. RS phải phân biệt **`active=false` với lỗi endpoint**, kiểm **issuer, audience, scope, thời hạn và quyền trên dữ liệu**, giới hạn caching để phản ánh revocation đúng mục tiêu và **fail closed** khi không có bằng chứng xác minh còn hiệu lực.
