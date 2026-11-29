# 401 Unauthorized và 403 Forbidden: xác thực với quyền truy cập

Một HTTP request có thể đúng URL, đúng method và body hợp lệ nhưng vẫn bị server từ chối vì vấn đề **danh tính** hoặc **quyền truy cập**. Hai mã trạng thái thường gặp nhất là **`401 Unauthorized`** và **`403 Forbidden`**. Tên `Unauthorized` của `401` dễ gây nhầm: trong ngữ nghĩa HTTP, `401` chủ yếu liên quan đến **xác thực (*authentication*)**; còn `403` diễn đạt việc server **hiểu request nhưng từ chối thực hiện**, thường vì **phân quyền (*authorization*)** hoặc chính sách truy cập.

Đây là bài thuộc chương **Mã trạng thái** trong hành trình HTTP request–response. Khi phân tích `401` hay `403`, phải đọc đồng thời **URL, method, request headers, response headers, body, phiên bản HTTP, kết nối và các thành phần trung gian**. Chỉ nhìn giao diện “Không có quyền” là chưa đủ để biết vì sao request thất bại.

> **Cách nhớ nhanh:** **`401` thường hỏi “Bạn chứng minh danh tính bằng thông tin xác thực phù hợp chưa?”**; **`403` thường nói “Tôi hiểu request nhưng không cho phép thực hiện.”** Không được biến cách nhớ này thành quy tắc cứng rằng **mọi `403` đều chỉ xảy ra khi đã đăng nhập**.

## 1. Phân biệt xác thực và phân quyền

Hai bước kiểm tra có mục đích khác nhau:

1. **Authentication — xác thực:** Hệ thống xác định client đang đại diện cho ai hoặc thực thể nào. Ví dụ kiểm tra session cookie, token truy cập, chữ ký request hoặc thông tin Basic authentication.
2. **Authorization — phân quyền:** Hệ thống quyết định thực thể đã xác định **có được phép làm hành động cụ thể trên tài nguyên cụ thể** hay không. Ví dụ người dùng có được xem hóa đơn của khách hàng khác, xóa báo cáo hoặc thay đổi vai trò quản trị hay không.

### Ví dụ đời thường

Một nhân viên vào văn phòng:

- Không có thẻ hợp lệ: bộ phận kiểm tra danh tính chưa chấp nhận → tương tự trường hợp **`401`**.
- Có thẻ hợp lệ nhưng không thuộc nhóm được vào phòng máy chủ: đã biết người đó là ai, nhưng **không có quyền** → tương tự **`403`**.
- Hệ thống không muốn tiết lộ một phòng/tài nguyên bí mật có tồn tại: có thể chủ động trả **`404 Not Found`** cho người không được phép biết, nếu chính sách thiết kế như vậy.

Phép so sánh chỉ giúp hình dung, không thay thế quy tắc HTTP: **`403` cũng có thể do chính sách không gắn với danh tính** (ví dụ chặn theo vị trí mạng, cấu hình server hoặc chính sách bảo vệ tài nguyên).

| Câu hỏi | Xác thực (*authentication*) | Phân quyền (*authorization*) |
|---|---|---|
| Cần biết điều gì? | Client đang chứng minh danh tính nào? | Danh tính/ngữ cảnh ấy được làm gì trên tài nguyên này? |
| Dữ liệu có thể dùng | Token, session cookie, thông tin xác thực, chữ ký | Role, permission, scope, ownership, tenant, trạng thái tài nguyên |
| Lỗi HTTP thường gặp | **`401 Unauthorized`** | **`403 Forbidden`** |
| Hành động client | Cung cấp/thay thông tin xác thực, đăng nhập lại nếu cần | Dừng thao tác bị cấm, xin cấp quyền hoặc chọn tài nguyên phù hợp |
| Cần tránh | Gửi token vô hạn dù server tiếp tục từ chối | Cố làm lại request y nguyên hoặc tự sửa role phía client |

## 2. `401 Unauthorized`: request thiếu thông tin xác thực hợp lệ

Theo HTTP Semantics (RFC 9110), `401` chỉ ra rằng request **chưa được áp dụng** vì **thiếu thông tin xác thực hợp lệ cho tài nguyên đích**. Thông điệp có thể xuất hiện khi:

- Request không gửi credential đến một endpoint yêu cầu HTTP authentication.
- Client gửi access token đã hết hạn, bị thu hồi, hỏng hoặc không được chấp nhận.
- Credential có mặt nhưng không thể xác thực trong ngữ cảnh tài nguyên/realm hiện tại.

Một điểm rất quan trọng: **Server tạo response `401` bắt buộc gửi ít nhất một challenge trong header `WWW-Authenticate` áp dụng cho tài nguyên đích.** Đây là yêu cầu của HTTP authentication framework, không chỉ là thói quen của API.

### Ví dụ 1 — Không gửi token

Client:

```http
GET /api/profile/me HTTP/1.1
Host: api.example.test
Accept: application/json

```

Server:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="users"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "detail": "Cần thông tin xác thực hợp lệ để truy cập tài nguyên."
}
```

`401` là status của **response**. Header `WWW-Authenticate` của server cung cấp **challenge**: trong ví dụ, tài nguyên chấp nhận HTTP Bearer authentication với realm `users`. Body JSON là mô tả lỗi để client hiển thị hoặc ghi log an toàn; nó **không thay thế** `WWW-Authenticate`.

Client có credential phù hợp có thể gửi request mới:

```http
GET /api/profile/me HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token-hop-le>
Accept: application/json

```

Nếu token hợp lệ và người dùng có quyền đọc tài nguyên, server có thể phản hồi:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"id":7,"displayName":"An"}
```

**Không có cam kết rằng thêm token sẽ luôn dẫn đến `200`**. Server còn kiểm tra phân quyền, sự tồn tại của tài nguyên, request method và điều kiện của ứng dụng.

### Ví dụ 2 — Token hết hạn hoặc không hợp lệ

Nếu client đã gửi Bearer token nhưng server không chấp nhận, response có thể là:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="users", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "title": "Invalid access token",
  "status": 401,
  "detail": "Thông tin xác thực không còn hợp lệ."
}
```

Tham số `error="invalid_token"` có ngữ nghĩa được định nghĩa trong **RFC 6750** cho Bearer token, thường dùng khi token hết hạn, bị thu hồi, hỏng hoặc không hợp lệ vì lý do khác. Client có thể thực hiện luồng xin token mới **nếu ứng dụng hỗ trợ**, rồi thử lại theo chính sách. `401` **không có nghĩa server hứa rằng refresh token sẽ thành công**.

**Không công khai token, refresh token hoặc chi tiết kiểm tra chữ ký** trong body lỗi, URL, log hay thông báo giao diện. Thông tin cho client nên đủ để thực hiện bước tiếp theo nhưng không giúp kẻ tấn công xác định bí mật nào đúng/sai.

### `WWW-Authenticate` khác `Authorization`

| Header | Chiều truyền | Vai trò |
|---|---|---|
| **`WWW-Authenticate`** | **Response** từ server | Công bố challenge/yêu cầu xác thực cho tài nguyên |
| **`Authorization`** | **Request** từ client | Cung cấp credential để chứng minh danh tính/quyền truy cập |
| **`Proxy-Authenticate`** | **Response** từ proxy | Challenge xác thực với proxy, không phải origin server |
| **`Proxy-Authorization`** | **Request** từ client tới proxy | Credential dành cho proxy theo cơ chế tương ứng |

Đừng nhầm **`401 Unauthorized`** (xác thực với server đích) và **`407 Proxy Authentication Required`** (xác thực với proxy). Chúng có headers challenge khác nhau.

## 3. `403 Forbidden`: server hiểu request nhưng từ chối

`403 Forbidden` chỉ ra rằng server **hiểu request** nhưng **từ chối thực hiện**. Nếu request đã chứa credential và server xác định chúng không đủ quyền, `403` là lựa chọn phù hợp trong nhiều tình huống.

Ví dụ các nguyên nhân có thể dẫn đến `403`:

- Người dùng hợp lệ chỉ có role `viewer` nhưng gọi endpoint xóa tài nguyên dành cho `admin`.
- User A cố đọc tài nguyên thuộc User B, trong khi API không cho phép.
- Service token hợp lệ nhưng thiếu OAuth scope cần thiết.
- Một chính sách ở CDN/gateway chặn truy cập theo IP, mạng, vị trí hoặc quy định bảo vệ hệ thống.
- Server không muốn thực hiện request vì một lý do chính sách không được thông báo chi tiết.

**`403` không buộc phải đồng nghĩa “đăng nhập thành công”.** Server có thể từ chối request mà không dựa vào danh tính, chẳng hạn một đường dẫn bị cấm truy cập đối với mọi client. Nếu vấn đề thực tế là credential HTTP cần bổ sung/thay thế, `401` cùng challenge thường mô tả chính xác hơn.

### Ví dụ 1 — Đã xác thực nhưng không được xóa

Client gửi:

```http
DELETE /api/reports/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <token-cua-viewer>

```

Server biết người dùng thuộc role `viewer` và không cho phép xóa:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/permission-denied",
  "title": "Forbidden",
  "status": 403,
  "detail": "Tài khoản không có quyền xóa báo cáo."
}
```

Gửi lại **cùng request với cùng credential** thường không giải quyết được vấn đề. Client nên hiển thị trạng thái không có quyền, tránh tiếp tục gửi thao tác và hướng người dùng đến quy trình xin cấp quyền nếu sản phẩm có hỗ trợ.

### Ví dụ 2 — Token hợp lệ nhưng thiếu scope

Với OAuth 2.0 Bearer token, RFC 6750 mô tả `insufficient_scope`. Một resource server có thể phản hồi:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="reports", error="insufficient_scope", scope="reports:write"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "title": "Insufficient scope",
  "status": 403,
  "detail": "Token không được phép thực hiện thao tác này."
}
```

`WWW-Authenticate` **không phải header bắt buộc của mọi response `403`**. Tuy nhiên, với Bearer authentication, nó có thể mô tả lỗi và thông tin scope theo RFC 6750. Server chỉ nên nêu scope chi tiết nếu chính sách bảo mật cho phép, vì metadata phân quyền cũng có thể tiết lộ cấu trúc ứng dụng.

Client không nên tự sửa `scope` trong payload hoặc tự cấp quyền. **Phân quyền phải được kiểm tra ở server**; một token có scope bổ sung chỉ có thể được cấp thông qua luồng ủy quyền hợp lệ của hệ thống.

## 4. Bảng quyết định: khi nào chọn `401`, `403` hay `404`?

| Tình huống | Mã thường phù hợp | Vì sao? |
|---|---|---|
| Endpoint yêu cầu Bearer token, request **không gửi token** | **`401 Unauthorized`** | Chưa có thông tin xác thực hợp lệ; server gửi `WWW-Authenticate` |
| Request gửi access token **hết hạn/bị thu hồi** | **`401 Unauthorized`** | Credential không còn hợp lệ; có thể challenge với `invalid_token` |
| Credential hợp lệ, user **không có quyền xóa** | **`403 Forbidden`** | Đã xác định không được phép thực hiện hành động |
| Token hợp lệ nhưng **thiếu OAuth scope** | **`403 Forbidden`** | Thường dùng `insufficient_scope` theo Bearer token |
| Đường dẫn bị cấm bởi chính sách server đối với mọi người | **`403 Forbidden`** | Server từ chối thực hiện, không nhất thiết liên quan xác thực |
| Tài nguyên thật sự **không tồn tại** | **`404 Not Found`** | Không tìm thấy biểu diễn/tài nguyên mục tiêu theo ngữ nghĩa API |
| Tài nguyên tồn tại nhưng server **muốn che giấu sự tồn tại** với người không có quyền | **`404 Not Found`** có thể dùng | HTTP cho phép che giấu sự tồn tại của tài nguyên bị cấm |
| Request JSON sai cú pháp | **`400 Bad Request`** | Lỗi cấu trúc request, không phải vấn đề quyền |
| HTTP method không được hỗ trợ tại tài nguyên | **`405 Method Not Allowed`** | Server không hỗ trợ method đó cho target resource; `Allow` được dùng theo quy tắc |
| Proxy yêu cầu client xác thực với proxy | **`407 Proxy Authentication Required`** | Dùng `Proxy-Authenticate`, khác `401` |

Các dòng mô tả **hướng chọn mã theo ngữ nghĩa**, không phải lời khẳng định mọi hệ thống đều có chính sách giống nhau. Với tài nguyên nhạy cảm, server có thể cố ý không phân biệt “không tồn tại” và “không được xem” trong response để tránh lộ thông tin.

### Sơ đồ ra quyết định

```mermaid
flowchart TD
    A[Nhận HTTP request] --> B{Request có hợp lệ về cú pháp?}
    B -->|Không| C[400 hoặc lỗi request phù hợp]
    B -->|Có| D{Tài nguyên cần HTTP authentication?}
    D -->|Có| E{Credential hợp lệ?}
    E -->|Không| F[401 + WWW-Authenticate]
    E -->|Có| G{Được phép thực hiện hành động?}
    D -->|Không| G
    G -->|Không| H{Cần che giấu tài nguyên?}
    H -->|Có| I[404 theo chính sách]
    H -->|Không| J[403 Forbidden]
    G -->|Có| K[Xét tài nguyên, method, nội dung và kết quả]
```

Sơ đồ là **mô hình học thuật** cho những tình huống phổ biến. Thứ tự kiểm tra thực tế có thể khác: server có thể xác thực trước khi phân tích body nhạy cảm, hoặc chặn IP ngay tại gateway. Quan trọng là **status trả về diễn đạt đúng quyết định**, không tiết lộ dữ liệu vượt quyền.

## 5. Luồng đầy đủ: thiếu token → có token → thiếu quyền → được phép

Giả sử API có endpoint `GET /api/documents/42`. Tài liệu `42` thuộc tổ chức A và được phép đọc bởi thành viên đã được cấp `documents:read`.

### Bước 1 — Chưa xác thực

```http
GET /api/documents/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents"
Cache-Control: no-store
Content-Length: 0

```

Server chưa nhận credential phù hợp, không trả nội dung tài liệu.

### Bước 2 — Đã xác thực nhưng thiếu quyền trên tài liệu

```http
GET /api/documents/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <token-hop-le-cua-user-khac>
Accept: application/json

```

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Forbidden","status":403}
```

Token đã được chấp nhận nhưng request **không được phép truy cập** tài liệu theo chính sách. Với hệ thống muốn che giấu ID tài liệu khỏi người không được xem, server có thể chọn `404` cho tình huống này.

### Bước 3 — Credential và quyền phù hợp

```http
GET /api/documents/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <token-hop-le-co-quyen>
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
ETag: "document-42-v5"

{"id":42,"title":"HTTP request-response","ownerId":7}
```

Request thành công vì **xác thực hợp lệ** và **phân quyền phù hợp**. Body và `ETag` chỉ được gửi khi chính sách tài nguyên cho phép. Nếu cùng tài nguyên có điều kiện cache như `If-None-Match`, server cần kiểm tra **quyền truy cập trước khi trả một response cho phép tái sử dụng dữ liệu**; `304 Not Modified` không phải cách bỏ qua phân quyền.

### Dòng thời gian minh họa

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant A as API server
    C->>A: GET /api/documents/42 (không token)
    A-->>C: 401 + WWW-Authenticate: Bearer
    Note over C: Người dùng đăng nhập / client lấy credential hợp lệ
    C->>A: GET /api/documents/42 (token nhưng thiếu quyền)
    A-->>C: 403 Forbidden
    Note over C: Không thử lại bằng cùng quyền vô hạn
    Note over C: Quyền có thể được cấp lại theo quy trình hợp lệ
    C->>A: GET /api/documents/42 (token có quyền)
    A-->>C: 200 OK + dữ liệu tài liệu
```

Sơ đồ không có nghĩa client **có thể tự nâng quyền**: đó là hành động chỉ được thực hiện bởi hệ thống xác thực/phân quyền hoặc người có thẩm quyền.

## 6. HTTP authentication: Basic, Bearer và session cookie

HTTP định nghĩa một framework cho **authentication challenges**. Ứng dụng có thể sử dụng các scheme khác nhau; việc hiểu scheme giúp đọc chính xác `401` và biết client cần làm gì.

### Basic authentication

Server có thể yêu cầu Basic authentication:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="admin-area", charset="UTF-8"
Content-Length: 0

```

Client phản hồi bằng header `Authorization: Basic ...` chứa tên người dùng và mật khẩu được mã hóa theo định dạng Basic. **Base64 không phải mã hóa bảo mật**; nó chỉ biểu diễn bytes thành ký tự để truyền. Vì vậy **không được dùng Basic authentication trên kết nối HTTP không mã hóa** khi thông tin xác thực cần bảo mật; hãy sử dụng HTTPS/TLS và cân nhắc các phương án xác thực mạnh hơn.

`realm` giúp xác định **vùng bảo vệ** của tài nguyên. `realm="admin-area"` không phải tên người dùng hoặc permission; nó là tham số trong challenge để phân biệt phạm vi xác thực.

### Bearer authentication

`Bearer` dùng token truy cập để gọi API:

```http
GET /api/reports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>

```

Bearer token có đặc tính quan trọng: **ai sở hữu token hợp lệ có thể sử dụng token theo quyền mà nó mang**, nếu server chấp nhận. Cần giữ token bí mật, dùng HTTPS, giới hạn phạm vi/quãng đời và xử lý thu hồi phù hợp. Không đưa token vào URL query, log hoặc thông báo lỗi.

Trong RFC 6750, hai tình huống thường được phân biệt:

| Vấn đề | Phản hồi điển hình | Ví dụ challenge |
|---|---|---|
| Token không hợp lệ/hết hạn | **`401`** | `WWW-Authenticate: Bearer realm="api", error="invalid_token"` |
| Token hợp lệ nhưng thiếu scope | **`403`** | `WWW-Authenticate: Bearer realm="api", error="insufficient_scope", scope="reports:write"` |

Với **request hoàn toàn không có thông tin xác thực**, Bearer server có thể trả challenge `Bearer realm="api"` **mà không kèm chi tiết `error`** để tránh tiết lộ không cần thiết.

### Session cookie và giao diện web

Một ứng dụng web có thể dùng session cookie thay vì client tự gửi `Authorization`. Ví dụ request có:

```http
GET /account HTTP/1.1
Host: app.example.test
Cookie: session=<session-id>

```

Server xác thực session và kiểm tra quyền. Khi session không hợp lệ, các ứng dụng có thể chọn **redirect đến trang đăng nhập** trong luồng giao diện hoặc trả một lỗi API thích hợp. Nhưng **nếu trả `401`**, server vẫn phải đáp ứng quy tắc **`WWW-Authenticate`** của HTTP.

**Không nhầm session không hợp lệ với thiếu permission.** Session hết hạn thường là vấn đề cần xác thực lại; thành viên đã đăng nhập nhưng bị cấm vào khu vực quản trị là vấn đề phân quyền. Chính sách cookie (`HttpOnly`, `Secure`, `SameSite`), HTTPS và bảo vệ CSRF vẫn cần được triển khai phù hợp khi dùng session.

## 7. Role, permission, scope, ownership và tenant

Xác thực có thể cho biết user ID, nhưng **không có nghĩa user được truy cập mọi tài nguyên có ID hợp lệ**. Phân quyền thường gồm nhiều lớp:

| Mô hình/yếu tố | Ví dụ | Câu hỏi khi kiểm tra |
|---|---|---|
| **Role-based (RBAC)** | `viewer`, `editor`, `admin` | Role có được phép gọi action này không? |
| **Permission** | `invoice:delete` | Danh tính có quyền thao tác cụ thể không? |
| **OAuth scope** | `reports:read` | Token này có phạm vi truy cập cần thiết không? |
| **Ownership** | `document.ownerId == currentUser.id` | Tài nguyên có thuộc người gọi hay được chia sẻ cho người gọi không? |
| **Tenant / organization** | `document.tenantId == currentTenant.id` | Dữ liệu có thuộc đúng tổ chức của client không? |
| **Attribute-based (ABAC)** | Báo cáo chỉ xem trong khoảng thời gian cho phép | Các thuộc tính người dùng/tài nguyên/ngữ cảnh có thỏa chính sách không? |

### Cạm bẫy nghiêm trọng: tin vào client

Không được chỉ ẩn nút `Delete` trên giao diện rồi coi việc xóa đã được bảo vệ. Client có thể tự gửi:

```http
DELETE /api/documents/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <token-viewer>

```

**Server phải kiểm tra quyền thực tế cho chính request này.** Tương tự, nếu API trả tài nguyên theo ID trong path như `GET /api/users/8/private`, kiểm tra “token hợp lệ” thôi là chưa đủ: cần xét liệu user hiện tại được đọc dữ liệu của user `8` hay không. Lỗi thiếu kiểm tra quyền theo đối tượng có thể dẫn đến truy cập trái phép dữ liệu người khác (*broken object-level authorization*).

### `403` hay `404` để tránh lộ tài nguyên?

RFC 9110 cho phép origin server muốn **che giấu sự tồn tại hiện tại của tài nguyên bị cấm** có thể trả `404 Not Found` thay vì `403 Forbidden`. Ví dụ:

```http
GET /api/tenants/alpha/secrets/99 HTTP/1.1
Host: api.example.test
Authorization: Bearer <token-cua-tenant-beta>

```

Server có thể chọn:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Not Found","status":404}
```

Mục tiêu là không xác nhận secret `99` có tồn tại với người không được phép. Nhưng `404` **không tự tạo bảo mật** nếu các endpoint khác vẫn làm lộ dữ liệu qua body, timing, status khác nhau hoặc thông báo quá chi tiết. Hãy thiết kế nhất quán và kiểm tra quyền phía server ở mọi đường truy cập.

## 8. Khi nào client nên thử lại sau `401` hoặc `403`?

### `401`: có thể thay credential, nhưng không retry vô hạn

Đối với request thiếu/hết hạn token, client có thể:

1. Đọc `WWW-Authenticate` để biết scheme và dấu hiệu lỗi phù hợp.
2. Nếu sản phẩm hỗ trợ refresh token/đăng nhập, thực hiện **luồng hợp lệ** để nhận credential mới.
3. Thử lại request **có giới hạn** nếu an toàn và body có thể được phát lại.
4. Nếu tiếp tục `401` hoặc không thể xác thực lại, dừng và yêu cầu người dùng đăng nhập, hoặc báo lỗi theo hợp đồng ứng dụng.

**Không tự động phát lại mọi request `POST` có tác dụng phụ** nếu kết quả request trước đó không chắc chắn do mất kết nối. Với request thực sự đã nhận response `401`, server tuyên bố chưa áp dụng request vì thiếu credential hợp lệ; nhưng khi **không nhận được HTTP response** thì client không được suy đoán server đã làm gì.

### `403`: không gửi lại cùng token chỉ vì hết thời gian chờ

`403` thường là quyết định từ chối có chủ đích. Retry nguyên request với cùng danh tính và quyền hiếm khi giúp ích. Hướng xử lý là:

- Hiển thị không có quyền, ngăn các thao tác tiếp theo.
- Kiểm tra người dùng có chọn đúng tổ chức/tài khoản/tài nguyên không.
- Nếu ứng dụng có quy trình phê duyệt, hướng người dùng xin quyền.
- Chỉ thử lại khi **bối cảnh quyền thực sự đã thay đổi** hoặc có tín hiệu rõ từ server.

Một `403` do gateway/WAF có thể liên quan chính sách mạng và cần liên hệ quản trị. Không nên coi mọi `403` là “token cần refresh”, vì điều đó tạo vòng lặp request và có thể gây khóa tài khoản hoặc tăng tải vô ích.

### Bảng hành động client

| HTTP result | Nguyên nhân thường gặp | Có nên tự thử lại? |
|---|---|---|
| `401` + Bearer challenge | Thiếu token hoặc token không hợp lệ | Có thể **sau khi lấy credential mới**, với giới hạn và hợp đồng rõ |
| `401` + `invalid_token` | Token đã hết hạn/bị thu hồi/không hợp lệ | Có thể refresh/đăng nhập lại nếu được hỗ trợ |
| `403` + `insufficient_scope` | Token chưa có scope cần thiết | **Không** bằng cùng token; cần quy trình cấp quyền hợp lệ |
| `403` không có auth challenge | Bị chính sách hoặc phân quyền từ chối | Không thử lại mù quáng; xác định nguyên nhân phù hợp |
| `404` với tài nguyên nhạy cảm | Không tồn tại **hoặc** server cố ý không tiết lộ | Không đoán rằng có tài nguyên bị ẩn |
| Lỗi DNS/TLS/timeout | Chưa chắc có HTTP response | Xử lý như lỗi vận chuyển; không suy ra `401` hay `403` |

## 9. Phản hồi lỗi có cấu trúc nhưng không làm lộ bí mật

API có thể dùng **Problem Details** theo RFC 9457, với media type `application/problem+json`, để diễn đạt lỗi ổn định cho client. Đây không phải yêu cầu bắt buộc của `401` hay `403`, nhưng giúp tách status code HTTP khỏi mô tả dành cho con người.

### Ví dụ `401`

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="accounts"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "detail": "Vui lòng xác thực trước khi truy cập."
}
```

### Ví dụ `403`

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Access denied",
  "status": 403,
  "detail": "Bạn không có quyền thực hiện hành động này.",
  "requestId": "req-d42a"
}
```

Trường `requestId` là **extension do API minh họa định nghĩa**, dùng để đối chiếu log; RFC 9457 không bắt buộc field này. `type` định danh loại vấn đề, `title` là tiêu đề ngắn và `detail` diễn giải trường hợp. Không trả trong response lỗi các chi tiết như **giá trị token, refresh token, hash mật khẩu, danh sách role nội bộ nhạy cảm, thông tin mật của tài nguyên hoặc stack trace**.

### Phản hồi nhất quán và phòng chống dò tài nguyên

Ví dụ với `GET /users/{id}/private`:

- `401` với challenge nếu API cần HTTP authentication và client chưa được xác thực.
- Sau khi xác thực, `403` nếu chính sách muốn công bố việc bị từ chối.
- `404` nếu chính sách muốn không tiết lộ tài nguyên có tồn tại hay không.

Đừng để body `403` ghi “Tài liệu 42 của khách hàng X chỉ được xem bởi Alice” với người ngoài tổ chức. Cần giới hạn **thông tin trong body**, không chỉ chọn đúng con số.

## 10. Cache, CORS và các thành phần trung gian

### Cache của response bảo vệ bằng xác thực

`401` và `403` **không phải hai mã tự động được cache theo heuristic freshness trong danh sách mặc định của RFC 9110**. Khả năng lưu và dùng lại vẫn phải xét phương thức, headers, cache directives, chính sách shared cache và các điều kiện HTTP caching.

Với các API nhạy cảm, ví dụ minh họa sử dụng:

```http
Cache-Control: no-store
```

... để tránh lưu response và thông tin liên quan trong HTTP cache theo quy tắc áp dụng. `Cache-Control: private` có nghĩa khác: cho phép cache cá nhân theo các điều kiện liên quan nhưng không cho cache dùng chung lưu. **Không coi `private` đồng nghĩa `no-store`**.

Các response cho request mang `Authorization` còn chịu giới hạn đặc biệt khi shared cache muốn dùng lại. Lưu sai dữ liệu người dùng hoặc response từ chối cho tài khoản khác có thể gây lộ thông tin hoặc từ chối truy cập giả. Phải xét **cache key, phiên đăng nhập, quyền và header `Vary`** nếu các biểu diễn thay đổi theo request; `Vary` không thay thế quy tắc không lưu thông tin nhạy cảm.

### CORS: JavaScript có thể không đọc được `401`/`403`

Với request từ browser đến **origin khác**, CORS quyết định JavaScript có được tiếp cận response hay không. Nếu server thật sự trả `401` nhưng **thiếu CORS response headers phù hợp**, browser có thể hiển thị lỗi CORS và `fetch()` reject; code JavaScript có thể không nhận được `response.status === 401`.

Đặc biệt, request dùng `Authorization` hoặc header không đơn giản có thể kích hoạt **CORS preflight `OPTIONS`**. Server/gateway cần xử lý preflight đúng chính sách; nếu preflight bị từ chối hoặc thiếu headers cho phép, **request chính có thể chưa được gửi**. Đừng kết luận server đã trả `403` cho `POST` khi thực tế browser dừng tại preflight.

Việc cho phép CORS **không cấp quyền truy cập tài nguyên**: server vẫn phải xác thực và phân quyền request thực tế. CORS là cơ chế của browser để kiểm soát khả năng đọc response từ origin khác, không phải thay thế auth.

### Gateway hoặc proxy có thể phát `403`

Một CDN, Web Application Firewall (WAF) hoặc reverse proxy có thể chặn request theo chính sách trước khi request đến ứng dụng. Khi debug, xem **response headers, request ID, access logs và đường đi qua các hop** để xác định nơi phát mã lỗi. `403` từ WAF có thể không dùng cùng JSON schema với `403` do ứng dụng tạo.

Trong HTTP/1.1, response có status line:

```http
HTTP/1.1 403 Forbidden
Content-Length: 0

```

Trong **HTTP/2 và HTTP/3**, status là pseudo-header `:status` có giá trị `403` hoặc `401`, không có status line dạng văn bản `HTTP/1.1 403 Forbidden` trên đường truyền. **Ý nghĩa HTTP auth và authz không đổi**; còn lỗi TLS hoặc connection/stream không nhất thiết có HTTP status.

## 11. Xử lý `401` và `403` trong JavaScript

Browser `fetch()` **không reject Promise chỉ vì status HTTP là `401` hoặc `403`**. Client thường nhận `Response` và cần kiểm tra `status`/`ok`. Promise có thể reject vì lỗi mạng, CORS hoặc hủy request; đó là một tình huống khác.

Ví dụ gọi API với Bearer token:

```js
async function readReport(reportId, accessToken) {
  let response;

  try {
    response = await fetch('/api/reports/' + encodeURIComponent(reportId), {
      method: 'GET',
      headers: {
        'Accept': 'application/json',
        'Authorization': 'Bearer ' + accessToken
      },
      cache: 'no-store'
    });
  } catch (error) {
    // Chưa có Response mà JavaScript truy cập được: có thể là mạng/CORS.
    throw new Error('Không nhận được HTTP response: ' + error.message);
  }

  if (response.status === 401) {
    // Nếu sản phẩm có luồng lấy token mới, xử lý có giới hạn ở tầng auth.
    return { kind: 'authentication_required' };
  }

  if (response.status === 403) {
    // Không tự refresh token lặp đi lặp lại để hy vọng có thêm quyền.
    return { kind: 'access_denied' };
  }

  if (response.status === 404) {
    return { kind: 'not_found_or_hidden' };
  }

  if (!response.ok) {
    throw new Error('HTTP ' + response.status);
  }

  const contentType = response.headers.get('Content-Type') || '';
  if (!contentType.includes('application/json')) {
    throw new Error('Response không đúng media type JSON mong đợi');
  }

  return { kind: 'success', report: await response.json() };
}
```

**Lưu ý:** `accessToken` trong ví dụ là giá trị do hệ thống xác thực hợp lệ cấp; không ghi token thật vào source code hoặc log. Đoạn mã tập trung vào **phân biệt status**, không triển khai token refresh, storage, retry hoặc xử lý tất cả media types. Khi request cross-origin, server cần cấu hình CORS đúng để JavaScript đọc được response.

### Nếu dùng cookie/session

`fetch` với request cùng origin thường có cơ chế gửi credential theo thiết lập mặc định của browser. Khi gọi API khác origin bằng cookie, ứng dụng có thể cần `credentials: 'include'` và server phải cấu hình CORS cho credential một cách rõ ràng, **không dùng `Access-Control-Allow-Origin: *` trong response cho request dùng credential theo cơ chế CORS**.

```js
const response = await fetch('https://api.example.test/account', {
  credentials: 'include',
  headers: { Accept: 'application/json' }
});

if (response.status === 401) {
  // Có thể cần đăng nhập lại, tùy hợp đồng session.
} else if (response.status === 403) {
  // Đã bị từ chối theo chính sách/quyền.
}
```

CORS/cookie khác origin còn phụ thuộc `SameSite`, `Secure`, môi trường trình duyệt và chính sách theo dõi; thêm `credentials` **không tự đảm bảo cookie được gửi** và không vượt được các kiểm soát bảo mật.

## 12. Ví dụ Java `HttpClient`: kiểm tra mã và challenge

Trong Java 11+ có thể dùng `java.net.http.HttpClient` để thực hiện request và đọc status code. Ví dụ **không gửi token thật**; giá trị token được truyền qua biến môi trường hoặc cơ chế bảo mật ứng dụng trong triển khai thật:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class AuthorizationStatusExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        String token = System.getenv("API_ACCESS_TOKEN");

        HttpRequest.Builder builder = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/api/reports/42"))
            .header("Accept", "application/json")
            .GET();

        if (token != null && !token.isEmpty()) {
            builder.header("Authorization", "Bearer " + token);
        }

        HttpResponse<String> response = client.send(
            builder.build(), HttpResponse.BodyHandlers.ofString());

        int status = response.statusCode();
        if (status == 401) {
            System.out.println("Yêu cầu xác thực hợp lệ");
            response.headers()
                .allValues("WWW-Authenticate")
                .forEach(challenge -> System.out.println(
                    "Challenge: " + challenge));
        } else if (status == 403) {
            System.out.println("Server từ chối truy cập/quyền");
        } else if (status == 200) {
            System.out.println("Dữ liệu được phép truy xuất");
            // Chỉ parse response.body() khi phù hợp với Content-Type.
        } else {
            System.out.println("HTTP status: " + status);
        }
    }
}
```

Ví dụ chỉ **quan sát** challenge, không đưa token vào log. Khi xử lý `WWW-Authenticate` trong ứng dụng thật, cần parse theo cú pháp của authentication framework, vì header có thể chứa **nhiều challenges** hoặc nhiều field values; không nên dựa vào một phép `split(",")` đơn giản để tách chúng.

`HttpClient` có thể ném ngoại lệ nếu có lỗi DNS, TLS, timeout hoặc I/O; các trường hợp đó **không có `HttpResponse` để đọc status**. Hãy phân biệt ngoại lệ kết nối với HTTP response `401`/`403` trả về bình thường.

## 13. Kiểm thử bằng `curl` và DevTools

Các URL `example.test` là địa chỉ minh họa; cần thay bằng endpoint thật của môi trường thử nghiệm. Chỉ thử trên tài nguyên mà bạn được phép sử dụng.

```bash
# Không gửi thông tin xác thực: kiểm tra 401 và WWW-Authenticate.
curl -i https://api.example.test/api/profile/me

# Gửi token thử nghiệm có quyền đọc tài nguyên.
# Trong terminal thật, lấy token an toàn từ môi trường thay vì ghi ra tài liệu.
curl -i \
  -H "Authorization: Bearer $API_ACCESS_TOKEN" \
  -H 'Accept: application/json' \
  https://api.example.test/api/reports/42

# Dùng token thiếu scope ở môi trường test để quan sát 403.
curl -i \
  -H "Authorization: Bearer $READ_ONLY_TOKEN" \
  -X DELETE \
  https://api.example.test/api/reports/42

# Xem thêm request/response headers và kết nối (cẩn trọng log token).
curl -v https://api.example.test/api/profile/me
```

`curl -i` hiển thị response headers và body. Với `curl -v`, hãy tránh chia sẻ log chứa `Authorization`, `Cookie` hoặc URL có thông tin nhạy cảm. Mã quan sát được phụ thuộc API, cấu hình proxy và quyền của token đang dùng.

Trong **Developer Tools → Network**, xem cùng lúc:

- **Request URL và Method:** URL tài nguyên nào, đang đọc hay ghi?
- **Request Headers:** Có `Authorization` hoặc cookie theo đúng môi trường không?
- **Status và Response Headers:** `401` có `WWW-Authenticate` không; `403` có Bearer `insufficient_scope` hay lỗi do gateway không?
- **Response Body:** Nội dung `application/problem+json` có giải thích an toàn không?
- **Request initiator / CORS preflight:** Có request `OPTIONS` bị chặn trước request chính không?
- **Console/Network errors:** `fetch()` có nhận được response hay request hỏng vì DNS, TLS, CORS?

Với môi trường nhiều thành phần, nên dùng **request ID/correlation ID** để nối log gateway, identity provider và ứng dụng, đồng thời tuyệt đối không ghi giá trị credential thô.

## 14. Các nhầm lẫn và cách xử lý

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “`401` nghĩa là đã đăng nhập nhưng thiếu quyền.” | `401` chủ yếu liên quan **thiếu credential hợp lệ**; `403` thường dùng khi bị từ chối do quyền/chính sách. |
| “Tên `401 Unauthorized` nghĩa là authorization, không phải authentication.” | Tên lịch sử gây nhầm; HTTP `401` gắn với **HTTP authentication challenge**. |
| “`403` chứng minh client đã xác thực thành công.” | Không nhất thiết; server có thể cấm theo IP, policy hoặc cấu hình dù không xác thực. |
| “Response `401` không cần `WWW-Authenticate` nếu có JSON.” | Theo HTTP, **`401` phải có challenge `WWW-Authenticate` áp dụng cho tài nguyên**; body không thay thế header. |
| “`403` phải có `WWW-Authenticate`.” | Không bắt buộc; Bearer `insufficient_scope` có thể dùng header này theo RFC 6750. |
| “Token hết hạn và token thiếu scope luôn là cùng lỗi.” | Bearer `invalid_token` thường đi với **`401`**, còn `insufficient_scope` thường đi với **`403`**. |
| “Sau `403` chỉ cần refresh token.” | Nếu quyền không đổi, refresh không tự tạo permission mới; nên dừng và xử lý chính sách/cấp quyền. |
| “Ẩn nút Delete ở giao diện đủ để phân quyền.” | Server phải kiểm tra permission **cho từng request và đối tượng**. |
| “`404` luôn có nghĩa tài nguyên không tồn tại.” | Server có thể dùng `404` để **che giấu tài nguyên bị cấm**. |
| “`401` và `403` có thể được lưu chung cho mọi người dùng.” | Phải xét cache/credential và bảo mật; thường cần `no-store` cho API nhạy cảm. |
| “`fetch` reject khi server trả `403`.” | HTTP `403` thường là response bình thường; reject có thể do lỗi mạng/CORS. |
| “CORS chấp nhận thì đã có quyền API.” | CORS không thay thế xác thực và phân quyền. |
| “`401` từ API giống `407` từ proxy.” | `407` dùng cơ chế proxy authentication và `Proxy-Authenticate`. |

## 15. Tình huống thực hành

**Tình huống 1 — Không gửi token.** Client gọi `GET /api/me` mà thiếu credential, endpoint yêu cầu HTTP Bearer authentication. Nên trả `401` hay `403`? Header nào quan trọng?

**Giải thích:** **`401 Unauthorized`** và ít nhất một challenge `WWW-Authenticate` áp dụng, ví dụ `Bearer realm="users"`. Client có thể cung cấp credential hợp lệ.

**Tình huống 2 — Token hết hạn.** Client gửi Bearer token có chữ ký/hiệu lực không được server chấp nhận vì hết hạn. Cách diễn đạt chuẩn nào phù hợp?

**Giải thích:** Thường là **`401`** với `WWW-Authenticate: Bearer ..., error="invalid_token"` theo RFC 6750. Client có thể thực hiện luồng xác thực lại nếu hệ thống hỗ trợ.

**Tình huống 3 — Thiếu scope.** Một token hợp lệ chỉ có `reports:read`, nhưng gọi `DELETE /reports/42` cần `reports:write`. Chọn mã nào?

**Giải thích:** **`403 Forbidden`**. Nếu dùng OAuth Bearer, server có thể trả challenge với `error="insufficient_scope"` và scope cần thiết theo chính sách.

**Tình huống 4 — Tài nguyên của tổ chức khác.** User thuộc tenant B gửi `GET` đến tài liệu bí mật của tenant A. Server muốn không tiết lộ tài liệu đó có tồn tại. Có thể trả `404` thay `403` không?

**Giải thích:** **Có.** HTTP cho phép trả `404` để che giấu sự tồn tại của tài nguyên bị cấm. Hệ thống vẫn phải kiểm tra quyền thực sự và tránh rò rỉ từ các kênh khác.

**Tình huống 5 — Bị chặn theo IP.** API công khai một trang nhưng gateway từ chối request từ IP bị chặn. Có thể là `403` dù người dùng chưa đăng nhập không?

**Giải thích:** **Có.** `403` có thể thể hiện chính sách từ chối không phụ thuộc việc đã xác thực danh tính.

**Tình huống 6 — Browser báo CORS.** Một API khác origin có thể đã phản hồi `401` nhưng không trả CORS headers phù hợp; JavaScript chỉ nhận lỗi `fetch()`. Có được kết luận `response.status === 401` không?

**Giải thích:** **Không.** JavaScript có thể không truy cập được response. Cần kiểm tra Network/preflight và cấu hình CORS trước khi phân loại.

**Tình huống 7 — Khóa URL ID khác.** User đã đăng nhập và dùng DevTools đổi path `/api/invoices/17` thành `/api/invoices/18`. Server chỉ kiểm tra token, không kiểm tra chủ sở hữu hóa đơn. Có an toàn không?

**Giải thích:** **Không.** Đây là lỗi phân quyền theo đối tượng. Server phải kiểm tra quyền trên từng hóa đơn, không chỉ trạng thái đăng nhập.

**Tình huống 8 — Không nhận HTTP response.** Client gửi `POST` rồi bị timeout trước khi biết server có nhận hay không. Có nên coi đó là `401` và gửi lại `POST` vô điều kiện?

**Giải thích:** **Không.** Timeout không xác nhận đã nhận response `401`, cũng không chứng minh request chưa chạy. Phải xét idempotency, khả năng phát lại body và cơ chế kiểm tra kết quả của API.

**Tình huống 9 — API trả `401` kèm JSON nhưng thiếu `WWW-Authenticate`.** Response này đã tuân thủ quy tắc HTTP authentication chưa?

**Giải thích:** **Chưa.** Server tạo `401` bắt buộc gửi ít nhất một challenge trong `WWW-Authenticate` phù hợp với tài nguyên.

**Tình huống 10 — Token hợp lệ, tài nguyên không tồn tại.** Client có `documents:read` nhưng `GET /documents/99999` trỏ đến ID không tồn tại. Có nên trả `403` chỉ vì tài khoản không phải chủ tài liệu?

**Giải thích:** **Không nhất thiết.** `404 Not Found` phù hợp với tài nguyên không tồn tại. Server cần chính sách nhất quán cho trường hợp không tồn tại và tài nguyên bị che giấu.

## 16. Checklist đọc một trace `401`/`403`

Khi gặp hai mã này trong log hoặc DevTools, hãy kiểm tra theo thứ tự:

1. **URL và method:** Tài nguyên nào, thao tác đọc hay ghi? Có tác dụng phụ không?
2. **Thông tin xác thực của request:** Client có gửi `Authorization`/session theo đúng chính sách không? Đừng copy token thật vào báo cáo.
3. **Mã trạng thái:** `401` gợi đến credential chưa hợp lệ; `403` đến quyết định từ chối. Xác định liệu mã do origin, gateway hay proxy phát ra.
4. **Response headers:** Với `401`, đọc `WWW-Authenticate`; với Bearer, nhận diện `invalid_token` hay `insufficient_scope` khi có.
5. **Quyền của tài nguyên:** Role, scope, ownership, tenant và chính sách có được kiểm tra **ở server** không?
6. **Body lỗi:** Có Problem Details hoặc mã lỗi ổn định không? Có lộ dữ liệu bí mật không?
7. **Hành vi client:** Với `401`, xác thực lại có giới hạn nếu được hỗ trợ; với `403`, không retry vô hạn bằng cùng credential.
8. **Lỗi truyền tải/cache/CORS:** Nếu không đọc được response, phân biệt lỗi HTTP với DNS/TLS/CORS; xét cache và chính sách bảo vệ dữ liệu.

**`401 Unauthorized` và `403 Forbidden` không phải hai tên cho cùng một lỗi.** Phân biệt đúng xác thực với phân quyền giúp client phản ứng phù hợp, server không tiết lộ dữ liệu vượt quyền và toàn bộ hành trình HTTP request–response có ngữ nghĩa rõ ràng.

### Tài liệu tham khảo

- [RFC 9110 — `401 Unauthorized](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.2): request thiếu credential hợp lệ và yêu cầu challenge `WWW-Authenticate`.
- [RFC 9110 — `403 Forbidden](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.4): từ chối thực hiện request và khả năng thay bằng `404` để che giấu tài nguyên.
- [RFC 9110 — HTTP Authentication](https://www.rfc-editor.org/rfc/rfc9110.html#section-11) và [`WWW-Authenticate](https://www.rfc-editor.org/rfc/rfc9110.html#section-11.6.1): framework xác thực, challenges và credentials.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html#section-3): scheme Bearer, các giá trị `invalid_token` và `insufficient_scope`.
- [RFC 7617 — The Basic HTTP Authentication Scheme](https://www.rfc-editor.org/rfc/rfc7617.html): Basic authentication và yêu cầu dùng kênh bảo mật.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): cách biểu diễn response lỗi có cấu trúc.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): giới hạn lưu và dùng lại response có `Authorization` và thông tin nhạy cảm.
