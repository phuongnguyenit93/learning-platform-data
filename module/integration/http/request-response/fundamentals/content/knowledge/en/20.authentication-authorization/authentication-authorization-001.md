# Xác thực danh tính (authentication) và kiểm tra quyền (authorization)

Một API nhận request `GET /v1/orders/812` cần trả lời hai câu hỏi **khác nhau**:

1. **Ai đang gửi yêu cầu này?** Đây là bài toán **xác thực danh tính** (*authentication*, thường viết tắt *AuthN*).
2. **Chủ thể đó có được phép xem đơn hàng 812 không?** Đây là bài toán **kiểm tra quyền** (*authorization*, thường viết tắt *AuthZ*).

Biết người gọi là tài khoản `alice` **không có nghĩa** Alice được phép xem mọi đơn hàng. Tương tự, token có scope `orders:read` không tự động trao quyền đọc đơn hàng thuộc một người dùng hoặc tenant khác.

Trong HTTP, hai bước này liên quan đến **URL, method, headers, status code, body, TLS, cache và các thành phần trung gian**. Nếu nhầm lẫn, hệ thống có thể trả `200 OK` cho một request đáng lẽ phải bị từ chối, hoặc trả `401` khi thực tế người gọi đã xác thực nhưng không đủ quyền.

Bài thuộc chương **Xác thực và phân quyền** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Nội dung bám theo hành trình HTTP request–response: client gửi thông tin xác thực, server xác định chủ thể, thực thi chính sách truy cập, trả status/headers/body đúng ngữ nghĩa; đồng thời xem xét cache, redirect, content negotiation, phiên bản HTTP và lỗi truyền tải.

> **Nguyên tắc:** Authentication trả lời **“Bạn là ai và chứng minh điều đó thế nào?”**; authorization trả lời **“Với danh tính này, bạn có quyền thực hiện hành động này trên tài nguyên này, trong ngữ cảnh hiện tại không?”**

Các hostname `example.test`, mã tài khoản và token trong bài chỉ dùng để minh họa, không đại diện dịch vụ đang hoạt động. Không sao chép giá trị giả thành thông tin xác thực thật.

## 1. Phân biệt chính xác authentication và authorization

### 1.1. Authentication: thiết lập danh tính đáng tin cậy

**Authentication** là quá trình xác minh một **chủ thể** (*principal*): người dùng, ứng dụng, service account hoặc một hệ thống khác. Ví dụ:

- Người dùng đăng nhập bằng mật khẩu và yếu tố xác thực bổ sung.
- Ứng dụng gửi **session cookie** được server cấp sau đăng nhập.
- Client gửi **Bearer access token** trong header `Authorization`.
- Một service được xác thực bằng chứng chỉ client trong **mutual TLS (mTLS)**.
- Một API sử dụng chữ ký request hoặc khóa API theo contract riêng.

Sau khi xác thực thành công, server có thể xây dựng **security principal/context** chứa mã chủ thể, tenant, loại client, mức bảo đảm xác thực, thời hạn phiên hoặc thông tin tương ứng.

**Identifier chưa phải proof:** request có `userId=alice`, header `X-User-ID: alice` hoặc body `{"email":"alice@example.test"}` chỉ tự khai một danh tính; **không chứng minh** người gửi thực sự là Alice. Danh tính đáng tin phải được tạo ra từ cơ chế xác thực đã được kiểm tra.

### 1.2. Authorization: đánh giá yêu cầu trên tài nguyên cụ thể

**Authorization** quyết định có cho phép một **chủ thể** thực hiện một **hành động** với một **tài nguyên** trong **ngữ cảnh** hay không:

```text
allow = policy(subject, action, resource, context)

subject:  user=alice, tenant=shop-a
action:   orders:read
resource: order=812, owner=bob, tenant=shop-b
context:  thời điểm, trạng thái đơn, mức xác thực, quy tắc hệ thống

Kết quả: deny
```

Alice có thể đã được xác thực thành công, nhưng đơn hàng thuộc Bob ở tenant khác. **Từ chối vẫn là hành vi đúng**.

Một kiểm tra quyền có thể dựa trên:

- **Role**: `ADMIN`, `SUPPORT`, `CUSTOMER`.
- **Permission/scope**: `orders:read`, `orders:write`.
- **Ownership**: tài nguyên thuộc người gọi hay người khác.
- **Tenant/organization**: người gọi và tài nguyên có cùng phạm vi tổ chức không.
- **State**: chỉ sửa đơn đang ở `DRAFT`, không sửa đơn đã `SHIPPED`.
- **Context**: hành động nhạy cảm cần MFA gần đây hoặc chính sách truy cập bổ sung.

Mỗi cơ chế chỉ là một phần của **chính sách cuối cùng**. Role `SUPPORT` chẳng hạn không nên mặc nhiên đọc toàn bộ dữ liệu khách hàng của mọi tổ chức.

### 1.3. So sánh ngắn

| Tiêu chí | Authentication (AuthN) | Authorization (AuthZ) |
|---|---|---|
| Câu hỏi | Ai là chủ thể? | Chủ thể được làm gì? |
| Đầu vào chính | Credential, session, token, chứng chỉ, bằng chứng xác thực | Principal đáng tin, action, resource, context, policy |
| Kết quả | Principal được xác thực, hoặc không thể xác thực | Allow/deny theo chính sách |
| Lỗi HTTP điển hình | `401 Unauthorized` nếu resource yêu cầu authentication phù hợp | `403 Forbidden` hoặc `404` để không tiết lộ sự tồn tại của tài nguyên |
| Ví dụ | Kiểm tra Bearer token hợp lệ | Kiểm tra token/principal có được đọc đơn hàng 812 không |
| Thời điểm | Thường trước bước đánh giá quyền | Trước khi trả dữ liệu hoặc thực hiện thao tác được bảo vệ |

**`401 Unauthorized` có tên lịch sử dễ gây nhầm:** trong HTTP, mã này chủ yếu có nghĩa **yêu cầu thiếu hoặc chưa có thông tin xác thực hợp lệ cho tài nguyên đích**, không phải cách diễn đạt chung của mọi lỗi “không có quyền”.

## 2. Dòng xử lý một HTTP request được bảo vệ

Giả sử client muốn đọc đơn hàng của mình:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant A as Order API
    participant DB as Data Store
    C->>G: GET /v1/orders/812 + credential
    G->>A: Forward request theo trust boundary
    Note over A: Xác thực và thiết lập principal đáng tin
    A->>DB: Lấy order 812 trong phạm vi tenant phù hợp
    DB-->>A: order 812 + owner/tenant/state
    Note over A: Kiểm tra quyền đọc order cụ thể
    A-->>G: 200 / 401 / 403 / 404
    G-->>C: Response status + headers + body
```

Trình tự logic:

1. **Tiếp nhận request**: xác định method `GET`, target URI và các headers.
2. **Xác định yêu cầu xác thực**: endpoint là công khai hay được bảo vệ?
3. **Đọc credential theo cơ chế được hỗ trợ**: `Authorization`, cookie phiên, mTLS hoặc cơ chế khác.
4. **Xác thực credential**: kiểm tra hiệu lực, nguồn phát hành, thời hạn, chữ ký/session, mục đích sử dụng và các ràng buộc cần thiết.
5. **Tạo principal đáng tin**: không lấy danh tính từ trường do người gọi tự khai.
6. **Lấy hoặc nhận diện tài nguyên đích**: trong phạm vi tenant/organization tương ứng.
7. **Kiểm tra authorization trên hành động và tài nguyên cụ thể**: có được đọc, sửa, xóa hay phê duyệt không?
8. **Thực hiện xử lý và trả HTTP response**: giữ đúng status, headers và body; không làm rò rỉ dữ liệu khi bị từ chối.

Ứng dụng có thể triển khai các bước thông qua middleware, security filter, policy engine và business service. Sơ đồ là **trách nhiệm logic**, không ép buộc mọi hệ thống phải có một gateway riêng.

### 2.1. Decision flow ở endpoint được bảo vệ

```mermaid
flowchart TD
    A["Nhận HTTP request"] --> B{"Endpoint cần xác thực?"}
    B -- "Không" --> C["Áp dụng policy công khai và xử lý"]
    B -- "Có" --> D{"Có credential hợp lệ?"}
    D -- "Không" --> E["401 + WWW-Authenticate phù hợp"]
    D -- "Có" --> F["Tạo principal đáng tin"]
    F --> G{"Được phép với action + resource + context?"}
    G -- "Không" --> H["403 hoặc 404 theo chính sách tiết lộ"]
    G -- "Có" --> I["Thực hiện hành động"]
    I --> J["Trả response theo kết quả HTTP"]
    C --> J
```

Trong thực tế có thêm các nhánh như `400` cho request sai, `404` cho tài nguyên không tồn tại, `409` cho trạng thái xung đột, `429` cho rate limit, `5xx` cho lỗi server. **Authentication và authorization không thay thế** việc chọn status đúng cho các lỗi khác.

## 3. Credential trong HTTP: gửi gì và gửi qua đâu?

**Credential** là bằng chứng được dùng để xác thực hoặc chứng minh quyền truy cập theo một cơ chế đã thỏa thuận. Một số cách phổ biến:

| Cách | Request thường dùng | Điểm cần lưu ý |
|---|---|---|
| HTTP Basic | `Authorization: Basic ...` | Base64 **không phải mã hóa bí mật**; chỉ dùng qua TLS và chính sách phù hợp |
| Bearer access token | `Authorization: Bearer ...` | Ai sở hữu token thường có thể dùng nó; bảo vệ token, hạn chế thời hạn/phạm vi |
| Session cookie | `Cookie: session=...` | Browser có thể tự gửi cookie; cần xem CSRF, SameSite và chính sách phiên |
| mTLS | Chứng chỉ client trong TLS handshake | Xác minh danh tính của peer; vẫn cần kiểm tra quyền trên resource |
| API key | Header do API quy định | Hữu ích xác định client/quota, nhưng không mặc nhiên thay thế user authorization |
| Signed request | Header chữ ký + thông tin request | Cần quy tắc canonicalization, khóa, thời gian, chống replay và trust boundary |

Không nhúng credential vào URL query như `?access_token=...` chỉ để cho tiện: URL có thể lọt vào log, lịch sử trình duyệt, analytics và nơi khác. Không gửi credential qua kết nối HTTP không được bảo vệ khi cơ chế yêu cầu TLS.

### 3.1. Authorization và WWW-Authenticate

Đối với cơ chế HTTP authentication challenge–response:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

`WWW-Authenticate` là **response header** chứa ít nhất một challenge để client biết cơ chế xác thực có thể dùng cho tài nguyên đích. Client có thể gửi một request mới với credential phù hợp:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_DUOC_CAP>

```

Trong ví dụ, đoạn trong dấu ngoặc nhọn là **placeholder**, không phải token thật. Một HTTP resource không bắt buộc hỗ trợ mọi authentication scheme; client cần tuân theo challenge và API contract.

**Bảo mật:** không ghi giá trị `Authorization` vào log công khai, không gửi token qua URI lạ trong chuỗi redirect, không đưa token vào lỗi JSON hoặc thông báo hỗ trợ.

### 3.2. Basic khác Bearer

`Authorization: Basic ...` mang credential theo cơ chế Basic, trong đó tên đăng nhập/mật khẩu được mã hóa Base64 để biểu diễn, **không được mã hóa bí mật**. Nếu ai giải được Base64 thì có thể đọc giá trị gốc; HTTPS/TLS và chính sách credential là thiết yếu.

`Authorization: Bearer ...` mang một token mà việc **chiếm hữu** có thể đủ để sử dụng theo phạm vi token; không yêu cầu người nhận giải mã Base64 để lấy mật khẩu người dùng. Vì vậy token bị rò rỉ vẫn là sự cố nghiêm trọng: cần cơ chế hạn chế phạm vi, thời gian sống, thu hồi và lưu trữ an toàn.

Không lấy chuỗi token từ request rồi tin ngay các claim trong đó. Server phải thực hiện bước xác minh phù hợp với **định dạng và issuer** mà hệ thống sử dụng.

### 3.3. Session cookie khác Authorization Bearer

Sau khi người dùng đăng nhập, một server có thể phát session cookie:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: session=<OPAQUE_SESSION_ID>; HttpOnly; Secure; SameSite=Lax; Path=/

{"authenticated":true}
```

Các thuộc tính có ý nghĩa:

- `Secure`: cookie chỉ được gửi qua kết nối bảo mật phù hợp (thông thường HTTPS).
- `HttpOnly`: hạn chế JavaScript phía trang đọc cookie.
- `SameSite`: quy định một phần hành vi gửi cookie trong các ngữ cảnh same-site/cross-site; giúp giảm một số rủi ro CSRF nhưng **không phải cơ chế bảo vệ duy nhất**.
- `Path` và `Domain` (nếu có): xác định phạm vi gửi cookie; **không nên dùng thay cho authorization**.

Server phải quản lý vòng đời session: tạo ID khó đoán, đổi session khi cần (ví dụ sau đăng nhập), kiểm tra hết hạn/thu hồi, đăng xuất và chống session fixation. Cookie hợp lệ chứng minh một session theo cơ chế của ứng dụng, **không tự cho phép** session đó thao tác lên mọi tài nguyên.

## 4. HTTP status: 401, 403, 404 và 407

Một trong những lỗi thiết kế thường gặp là dùng chung `401` và `403`. Cần hiểu status trong ngữ cảnh HTTP:

| Status | Ý nghĩa trọng tâm | Ví dụ đúng |
|---|---|---|
| **`401 Unauthorized`** | Request chưa có thông tin xác thực hợp lệ cho tài nguyên; thường có thể thử xác thực | Thiếu Bearer token, token không hợp lệ/hết hạn |
| **`403 Forbidden`** | Server hiểu request nhưng từ chối cho phép thực hiện | Principal đã xác thực, nhưng không có quyền sửa đơn |
| **`404 Not Found`** | Không tìm thấy tài nguyên hoặc không muốn tiết lộ sự tồn tại | Tài nguyên không tồn tại hoặc API che giấu tài nguyên không thuộc tenant |
| **`407 Proxy Authentication Required`** | Cần xác thực với một **forward proxy** | Proxy công ty yêu cầu credential để đi ra mạng |

`401` có một quy tắc giao thức quan trọng: response **phải** gửi `WWW-Authenticate` với challenge thích hợp cho tài nguyên được yêu cầu. `403` không bắt buộc có challenge, dù với một số scheme có thể dùng header này để mô tả phạm vi quyền cần thiết.

**Không có luật tuyệt đối rằng 403 chỉ có thể xuất hiện sau khi xác thực thành công.** Server cũng có thể từ chối request vì chính sách truy cập không phụ thuộc danh tính. Nhưng với một endpoint cần authentication, sự phân biệt thực tế là: **credential thiếu/sai → 401; credential hợp lệ nhưng thiếu quyền → 403** (hoặc 404 nếu muốn che giấu).

### 4.1. Không gửi token: 401 và challenge

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "detail": "Yêu cầu cần được xác thực trước khi xem đơn hàng."
}
```

Ở đây `realm="orders"` là một tham số challenge giúp xác định **protection space** theo scheme; nó không phải role `orders` và không có nghĩa người gọi được cấp quyền truy cập đơn hàng.

Client không nên giải thích `401` là “mật khẩu chắc chắn sai” khi request thậm chí **không có credential**.

### 4.2. Bearer token hết hạn hoặc không hợp lệ

Với Bearer token theo OAuth 2.0 (RFC 6750), một phản hồi có thể là:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-access-token",
  "title": "Invalid access token",
  "status": 401
}
```

`error="invalid_token"` là mã lỗi của **Bearer challenge**, không phải JSON extension bắt buộc. Một token có thể không hợp lệ vì hết hạn, bị thu hồi, sai audience, sai chữ ký hoặc không được server chấp nhận theo contract. **Không công khai quá nhiều chi tiết xác minh token** nếu có thể hỗ trợ kẻ tấn công.

Với Bearer, khi request **không hề có thông tin xác thực**, challenge có thể chỉ cung cấp scheme/realm mà **không cần công bố mã lỗi chi tiết**.

### 4.3. Đã xác thực nhưng thiếu quyền: 403

Giả sử token hợp lệ cho subject `alice`, nhưng chỉ có quyền `orders:read`; request yêu cầu sửa:

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_DUOC_CAP>
Content-Type: application/json

{"note":"Giao buổi chiều"}
```

Phản hồi:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/insufficient-permission",
  "title": "Insufficient permission",
  "status": 403,
  "code": "ORDER_WRITE_DENIED"
}
```

Với Bearer, `error="insufficient_scope"` là một mã lỗi giao thức được định nghĩa cho trường hợp quyền token không đủ. Tham số `scope` có thể chỉ phạm vi cần thiết theo quy tắc API; không phải mọi `403` đều cần hoặc nên tiết lộ danh sách quyền chi tiết.

**Không tự retry cùng request với cùng token** nhiều lần khi server đã xác định quyền không đủ. Client cần đổi ngữ cảnh hợp lệ, thực hiện luồng xin quyền đã được hỗ trợ, hoặc thông báo từ chối.

### 4.4. Vì sao đôi khi trả 404 thay vì 403?

Giả sử Alice được xác thực, nhưng đơn hàng 812 thuộc tenant khác. Nếu response `403` nói rõ “Order 812 exists but belongs to Bob”, hệ thống có thể tiết lộ sự tồn tại của tài nguyên riêng tư. HTTP cho phép server chọn `404` khi muốn **che giấu tài nguyên bị cấm truy cập**.

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Not Found","status":404}
```

Quy tắc 404 che giấu cần thống nhất về body, status và các tín hiệu quan sát được để hạn chế tiết lộ dữ liệu. **Không dùng 404 để bỏ qua authorization**: server vẫn phải kiểm tra quyền và không trả dữ liệu của tenant khác.

### 4.5. 407 là proxy authentication, không phải origin authentication

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="company-proxy"
Content-Length: 0

```

`Proxy-Authenticate` và `Proxy-Authorization` liên quan đến **proxy**. Chúng khác `WWW-Authenticate` và `Authorization` của tài nguyên HTTP đích. Không tự chuyển tiếp proxy credential cho origin hoặc đổi `407` thành `401` trong log khi điều tra.

## 5. Permission không dừng ở role hoặc scope

Một người dùng có role `CUSTOMER` và một token `orders:read` vẫn chỉ nên đọc các đơn trong phạm vi chính sách của họ.

### 5.1. RBAC, ABAC và kiểm tra theo tài nguyên

| Cơ chế | Cách hỏi | Điểm mạnh | Giới hạn thường gặp |
|---|---|---|---|
| **RBAC** (*Role-Based Access Control*) | Role nào được thực hiện action nào? | Dễ tổ chức quyền chung theo vai trò | Role rộng không đủ để quyết định quyền trên một object cụ thể |
| **ABAC** (*Attribute-Based Access Control*) | Thuộc tính subject/resource/context có thỏa policy không? | Diễn đạt tenant, trạng thái, thời gian, mức xác thực | Cần chính sách được kiểm tra và quản trị tốt |
| **Ownership check** | Resource có thuộc hoặc được chia sẻ cho principal không? | Bảo vệ dữ liệu cá nhân/tổ chức | Chỉ ownership có thể chưa đủ cho admin, delegate hoặc policy khác |
| **Scope/permission** | Token/principal có quyền hành động được yêu cầu không? | Giới hạn quyền cấp cho client/service | Scope thường không chứng minh quyền sở hữu từng record |

Một rule minh họa:

```text
canReadOrder(principal, order) =
    principal.isAuthenticated
    AND principal.permissions.contains("orders:read")
    AND principal.tenantId == order.tenantId
    AND (
         principal.id == order.customerId
         OR principal.roles.contains("TENANT_SUPPORT")
    )
```

Đây là **mã giả**, chưa mô tả toàn bộ chính sách thực tế. Role `TENANT_SUPPORT` vẫn bị ràng buộc bởi tenant; một chính sách khác còn có thể yêu cầu trạng thái tài khoản hoặc MFA.

### 5.2. Tránh BOLA/IDOR: không tin ID trong URL

Một lỗi điển hình là **Broken Object Level Authorization (BOLA)**, còn thường được gọi trong các bối cảnh là **IDOR**:

1. Alice đăng nhập hợp lệ.
2. Alice gọi `GET /v1/orders/812` và được trả đơn của mình.
3. Alice đổi URL thành `GET /v1/orders/813`, trong đó 813 là đơn của Bob.
4. Server chỉ kiểm tra token hợp lệ, **không kiểm tra owner/tenant**, rồi trả `200` chứa dữ liệu Bob.

Khi đó **authentication hoạt động đúng, authorization sai**.

Cách bảo vệ:

- Kiểm tra quyền **ở server** tại từng thao tác và từng object.
- Ràng buộc truy vấn dữ liệu theo tenant/owner khi phù hợp, tránh lấy object bất kỳ rồi quên kiểm tra.
- Không tin `userId`/`tenantId`/role gửi trong query, body hoặc header chưa được bảo vệ.
- Áp dụng cùng chính sách ở **GET, PATCH, DELETE, export, file download, bulk APIs** và các endpoint gián tiếp khác.
- Kiểm tra cả **quyền trên field/thuộc tính** khi dữ liệu nhạy cảm không thể trả toàn bộ.

Client ẩn nút “Xóa đơn hàng” chỉ là **trải nghiệm giao diện**, không phải kiểm soát quyền. Kẻ gọi API có thể gửi request trực tiếp bằng cURL hoặc script.

### 5.3. Quyền cần được xét lại khi trạng thái thay đổi

Ví dụ một người dùng được phép sửa đơn khi `state=DRAFT`, nhưng không được phép sau khi `state=SHIPPED`. Authorization có thể phụ thuộc **trạng thái hiện tại của resource**, không chỉ token ở thời điểm đăng nhập.

Nếu hai request cập nhật đồng thời, cần kết hợp policy với kiểm soát nhất quán dữ liệu như transaction/conditional request (ví dụ `If-Match` khi API hỗ trợ), tránh lỗi **time-of-check vs time-of-use**. Token hợp lệ không đảm bảo dữ liệu chưa thay đổi sau lần kiểm tra trước đó.

## 6. Access token, JWT, OAuth 2.0 và OpenID Connect

Các thuật ngữ này liên quan nhưng **không đồng nghĩa**:

| Khái niệm | Vai trò | Điều không nên suy ra |
|---|---|---|
| **Access token** | Credential mà client dùng để truy cập protected resource | Không tự khẳng định người dùng hiện diện hay token luôn là JWT |
| **Bearer token** | Token có thể sử dụng bằng quyền sở hữu theo cơ chế Bearer | Không tự cho biết danh tính hay phạm vi nếu chưa xác minh |
| **JWT** | Định dạng token chứa claims đã được biểu diễn theo chuẩn JWT | Không phải cứ parse được payload là token đáng tin |
| **OAuth 2.0** | Framework cho authorization và cấp quyền truy cập có giới hạn | Không phải giao thức chứng minh danh tính người dùng một cách đầy đủ nếu đứng một mình |
| **OpenID Connect (OIDC)** | Lớp identity trên OAuth 2.0 cho authentication | ID token không mặc định được dùng như access token gọi API |
| **Session ID** | Tham chiếu tới session do server quản lý | Không phải bằng chứng cấp quyền vô hạn trên mọi tài nguyên |

OAuth 2.0 có thể phát access token cho **ứng dụng/service** mà **không có người dùng tương tác**, ví dụ luồng client credentials. Vì vậy một access token hợp lệ không nhất thiết ánh xạ tới một người dùng cuối.

### 6.1. JWT là định dạng, không tự biến claims thành sự thật

Với JWT được dùng làm access token, server nhận token phải xác minh theo security contract, thông thường gồm:

1. **Chữ ký/token protection** và key từ nguồn phát hành đáng tin.
2. **Issuer** được phép (`iss`).
3. **Audience** đúng API đích (`aud`) khi quy định.
4. **Thời gian**: hết hạn `exp`, thời điểm chưa hiệu lực `nbf` nếu có, sai lệch đồng hồ cho phép có kiểm soát.
5. **Thuật toán/kiểu token** phù hợp và được cấu hình cho phép, không tin thuật toán do token tự tuyên bố để bỏ xác minh.
6. **Policy bổ sung**: scope, quyền, tenant, trạng thái bị thu hồi hoặc các điều kiện liên quan.

Với opaque token, server có thể kiểm tra bằng cơ chế tra cứu/introspection hoặc một giải pháp khác do hệ thống quy định. **Không mặc định mọi access token là JWT** để tự tách phần giữa hai dấu chấm rồi tin claims.

### 6.2. Scope không phải quyết định cuối cùng

Một token có scope `orders:read` có thể cho phép **client đề nghị** đọc đơn hàng, nhưng resource server vẫn phải kiểm tra **đơn hàng nào** người gọi được phép đọc. Scope có thể giới hạn token; policy tài nguyên mới quyết định quyền thực tế.

Không dùng **ID token** từ OIDC làm credential để gọi resource API chỉ vì nó cũng là JWT. ID token được phát cho mục đích chứng minh một sự kiện xác thực tới client dựa trên contract OIDC; resource API thường mong **access token** dành cho audience của chính API.

### 6.3. MFA và step-up

Một principal đã xác thực bằng mật khẩu có thể được phép xem hồ sơ nhưng **chưa đủ mức xác thực** để đổi số tài khoản ngân hàng. Hệ thống có thể yêu cầu MFA hoặc xác thực lại (*step-up*) theo policy.

Đây là ví dụ authorization phụ thuộc **authentication assurance**; không phải “đăng nhập thành công một lần thì mọi hành động đều được phép mãi mãi”. Mức xác thực, phiên, thời điểm xác thực và phương thức bổ sung cần được đánh giá theo giao thức/ứng dụng cụ thể, không suy luận từ một header tùy ý do client gửi.

## 7. Cookie, CSRF và CORS: những ranh giới dễ nhầm

### 7.1. Cookie tự động đi kèm request có thể tạo nguy cơ CSRF

Trong ứng dụng web dùng cookie phiên, trình duyệt có thể đính kèm cookie vào các request phù hợp theo chính sách cookie. Nếu endpoint thay đổi trạng thái chỉ kiểm tra session mà **không có bảo vệ CSRF thích hợp**, một trang không đáng tin có thể khiến trình duyệt của người dùng gửi một yêu cầu ngoài ý muốn.

Các biện pháp thường kết hợp:

- Dùng `SameSite` phù hợp với luồng đăng nhập và nhu cầu cross-site.
- Có **CSRF token** hoặc kiểm tra `Origin`/`Referer` theo thiết kế ứng dụng cho các request thay đổi trạng thái.
- Không sử dụng `GET` cho thao tác có tác dụng phụ như xóa/chuyển tiền.
- Không nới lỏng cấu hình CORS và cookie chỉ để một request từ mọi origin “chạy được”.

**SameSite không thay thế toàn bộ kiểm soát CSRF**, và `HttpOnly` ngăn đọc cookie trực tiếp qua JavaScript nhưng không tự ngăn một request mang cookie.

### 7.2. CORS không phải authorization

**CORS** là cơ chế của trình duyệt giới hạn JavaScript tại một origin truy cập tài nguyên cross-origin theo chính sách response headers. Nó **không phải** hệ thống xác thực hoặc phân quyền của API.

Ví dụ các header:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

Chúng có thể là một phần của cấu hình cho phép một frontend cụ thể đọc response với credential theo quy tắc trình duyệt, nhưng không khẳng định user được quyền đọc `/v1/orders/812`. API phải thực hiện AuthN/AuthZ **độc lập ở server**.

Không dùng `Access-Control-Allow-Origin: *` cùng credentialed browser requests; tổ hợp đó không được trình duyệt chấp nhận để đọc response theo cơ chế credentials. Việc chỉ hạn chế CORS cũng không ngăn client ngoài trình duyệt tự gửi request đến API.

### 7.3. Preflight OPTIONS không phải “user đăng nhập thất bại”

Trình duyệt có thể gửi **CORS preflight** bằng `OPTIONS`, chẳng hạn trước request `PATCH` có `Authorization`. Preflight hỏi server về cross-origin policy, **thường không mang credential của request chính**. Nếu gateway yêu cầu token cho mọi OPTIONS mà không xét cơ chế preflight, frontend có thể thấy lỗi CORS trước khi gửi request thực.

Cấu hình preflight phù hợp không có nghĩa “bỏ xác thực cho mọi OPTIONS endpoint nội bộ”; cần phân biệt loại request và policy của ứng dụng.

## 8. Trust boundary: proxy, gateway và xác thực nhiều chặng

Hệ thống thực tế thường có:

```text
Browser / SDK
    |
    | HTTPS + cookie hoặc Bearer token
    v
CDN / API Gateway  -----> xác thực token, rate limit, WAF
    |
    | yêu cầu nội bộ được bảo vệ, có thông tin principal đáng tin
    v
Application Origin -----> kiểm tra quyền action/resource/tenant
    |
    v
Database / downstream service
```

Gateway **có thể** xác thực một access token và chuyển identity context vào service phía sau. Tuy vậy:

- Origin chỉ tin identity headers **được tạo bởi gateway tin cậy**, trên đường truyền được bảo vệ.
- Gateway phải loại bỏ hoặc ghi đè các header identity do client tự gửi, ví dụ `X-User-ID`, nếu hệ thống sử dụng chúng nội bộ.
- Origin vẫn phải kiểm tra **quyền ở cấp tài nguyên**, vì gateway thường không biết owner/tenant/state của mọi order.
- Service-to-service có thể cần xác thực riêng (mTLS, workload identity hoặc token phù hợp) thay vì mặc định mạng nội bộ luôn an toàn.
- Nếu gateway tự sinh `401`/`403`, response có thể dùng HTML hoặc Problem Details khác origin; client phải đọc status và `Content-Type` thực nhận.

**Đừng nhầm `Authorization` với `Proxy-Authorization`.** Header thứ nhất là credential cho tài nguyên đích theo scheme phù hợp; header thứ hai dành cho quan hệ xác thực với proxy. Không tùy tiện chuyển tiếp credential sang upstream hoặc origin khác.

### 8.1. Redirect có thể làm credential rò rỉ

Giả sử client gọi `https://api.example.test/v1/orders/812` kèm Bearer token. Response `302 Found` có:

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

Client không được **mù quáng tái sử dụng credential** đến một origin mới. Cần kiểm tra scheme, host, port, redirect policy và thư viện HTTP. Trong API nhạy cảm, có thể tắt auto-follow redirect để ứng dụng quyết định có gửi request mới hay không.

### 8.2. Không mặc định mã lỗi nói lên tầng nào tạo response

Một `401` có thể do origin, API gateway hoặc lớp authentication phía trước tạo. Một `403` có thể do policy quyền của origin hoặc WAF. Một `404` có thể do route/proxy hoặc để che giấu tài nguyên.

Để điều tra, dùng request ID, trace và log được phân quyền ở từng chặng; **status một mình không chứng minh thành phần nào đã kiểm tra quyền**.

## 9. Cache, content negotiation và response xác thực

### 9.1. Tránh cache chung dữ liệu cá nhân

Một response đã xác thực có thể chứa dữ liệu riêng của một người dùng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Accept

{"id":812,"customerId":"alice","state":"PAID"}
```

Đây là chính sách minh họa **ngăn lưu trữ** với `no-store` (và đánh dấu dữ liệu dành cho cache riêng với `private`); thực tế chọn directives phù hợp loại dữ liệu và yêu cầu bảo mật. Không đặt `public, max-age=3600` cho dữ liệu nhạy cảm chỉ vì muốn giảm tải server.

Các response cho request có `Authorization` có quy tắc riêng đối với shared cache; không nên dựa vào một giả định đơn giản rằng “có token là mọi cache chắc chắn an toàn”. Hãy thiết kế cache key, `Cache-Control`, `Vary` và điều kiện tái sử dụng đúng HTTP caching semantics.

### 9.2. 304 không thay thế việc kiểm tra quyền

`304 Not Modified` chỉ có ý nghĩa với conditional request và representation đã cache. Nó **không phải status xác thực thành công** và không cho phép cache chuyển representation riêng của Alice cho Bob.

Nếu client gửi conditional GET có credential:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_DUOC_CAP>
If-None-Match: "order-812-v3"

```

Server/cache vẫn phải đáp ứng các quy tắc quyền truy cập và cache trước khi trả/áp dụng `304`. Nếu credentials không hợp lệ hoặc người gọi không đủ quyền, không dùng validator để bỏ qua AuthN/AuthZ.

### 9.3. Content negotiation không làm thay đổi security decision

Client có thể gửi `Accept: application/json` hoặc `Accept-Language: vi`, nhưng những headers này chỉ liên quan representation/định dạng/ngôn ngữ. Chúng **không cấp thêm quyền**.

Phản hồi lỗi có thể dùng `Content-Type: application/problem+json` (RFC 9457); nếu proxy trả HTML khi chặn request, client cần có nhánh fallback an toàn. Các mã lỗi và type dùng cho logic máy nên ổn định ngay cả khi `title`/`detail` được dịch.

## 10. Ví dụ Java 11+: client đọc 200/401/403 an toàn

Đoạn mã dưới đây dùng `java.net.http.HttpClient` để gọi API với token lấy từ biến môi trường giả định `ACCESS_TOKEN`. Đây là minh họa cú pháp và phân loại response; không phải hệ thống đăng nhập/token issuance.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class CallProtectedOrderApi {
    public static void main(String[] args) {
        String accessToken = System.getenv("ACCESS_TOKEN");
        if (accessToken == null || accessToken.isBlank()) {
            System.err.println("Chưa cấu hình ACCESS_TOKEN cho môi trường thử nghiệm.");
            return;
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/orders/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json, application/problem+json")
                .header("Authorization", "Bearer " + accessToken)
                .GET()
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            int status = response.statusCode();
            String contentType = response.headers()
                    .firstValue("Content-Type").orElse("");

            System.out.println("HTTP status: " + status);
            if (status == 200) {
                System.out.println("Được trả representation; kiểm tra "
                        + "Content-Type và schema trước khi sử dụng.");
                // Chỉ ví dụ: không in JSON có thể chứa dữ liệu nhạy cảm.
            } else if (status == 401) {
                System.out.println("Thiếu hoặc sai credential.");
                System.out.println("WWW-Authenticate: "
                        + response.headers().allValues("WWW-Authenticate"));
                // Theo cơ chế xác thực được hỗ trợ; không retry vô hạn.
            } else if (status == 403) {
                System.out.println("Request bị từ chối theo policy quyền.");
                // Không suy ra chỉ cần refresh token là đủ.
            } else if (status == 404) {
                System.out.println("Resource không tìm thấy hoặc bị che giấu.");
            } else if (status >= 300 && status < 400) {
                System.out.println("Redirect/cache status; không tự gửi token "
                        + "sang Location chưa được kiểm tra.");
            } else {
                System.out.println("Xử lý theo HTTP status và API contract.");
            }

            if (status >= 400) {
                System.out.println("Error media type: " + contentType);
                // Parse Problem Details khi Content-Type phù hợp, không
                // tự giả định body của gateway luôn là JSON.
            }
        } catch (IOException e) {
            System.err.println("Lỗi mạng/đọc response: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Tác vụ bị ngắt.");
        }
    }
}
```

Điều cần nhớ:

1. `HttpClient.send()` không tự ném ngoại lệ chỉ vì HTTP status là `401`/`403`/`404`; ứng dụng **phải đọc status**.
2. `WWW-Authenticate` có thể chứa nhiều challenge/giá trị; không parse bằng cách tách dấu phẩy tùy tiện nếu cần xử lý thực tế.
3. Không in token, cookie hoặc toàn bộ response body nhạy cảm ra console.
4. Với `401`, cơ chế xử lý có thể là xin credential/refresh qua một luồng được cấp phép; **không** thử lại vô hạn cùng token sai.
5. Với `403`, **thay token bằng token có quyền cao hơn** không phải giải pháp tự động; phải tuân thủ luồng cấp quyền và policy.
6. Nếu DNS/TLS/connection timeout xảy ra, có thể chưa hề nhận được HTTP response. Không gán exception mạng thành mã `401` hay `500`.

`BodyHandlers.ofString()` gom body vào bộ nhớ; ví dụ phù hợp với API response nhỏ. Với body lớn hoặc streaming, cần body handler/giới hạn đọc phù hợp và giải phóng tài nguyên đúng cách.

### 10.1. Mã giả cho phía server: xác thực trước, phân quyền theo object

```text
handle GET /v1/orders/{orderId}:
    credential = extractCredential(request)
    if credential is missing:
        return 401 + WWW-Authenticate challenge

    principal = authenticateAndValidate(credential)
    if principal is invalid:
        return 401 + WWW-Authenticate challenge

    order = repository.findInTenant(orderId, principal.tenantId)
    if order is absent:
        return 404                    # không để lộ cross-tenant existence

    if not policy.canReadOrder(principal, order):
        return 403 or masked 404      # theo disclosure policy

    representation = serializeAllowedFields(order, principal)
    return 200 + representation
```

Đây là **mã giả** để thể hiện ranh giới. Một API production cần xử lý lỗi dữ liệu, race condition, field-level permissions, policy dành cho support/admin, audit, kiểm tra tenant và mọi đường truy cập khác. Nếu request không cần xác thực vì là tài nguyên công khai, nhánh authentication có thể khác, nhưng policy truy cập vẫn phải được chủ động quyết định.

## 11. Thực hành với cURL

Các URL chỉ minh họa; thay bằng endpoint và credential thử nghiệm do bạn quản lý. Cú pháp dưới đây dành cho shell Unix, không lưu token trực tiếp trong file bài học.

```bash
# Không gửi credential: quan sát status và WWW-Authenticate.
curl --http1.1 -i https://api.example.test/v1/orders/812

# Gửi token lấy từ môi trường, chú ý bảo vệ giá trị biến.
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json, application/problem+json' \
  https://api.example.test/v1/orders/812

# Cùng credential nhưng yêu cầu một đơn không thuộc phạm vi quyền.
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/999

# Thử một hành động ghi trên endpoint thử nghiệm.
curl --http1.1 -i -X PATCH \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{"note":"Giao buổi chiều"}' \
  https://api.example.test/v1/orders/812

# Quan sát redirect nhưng không tự follow sang host lạ.
curl --http1.1 -i https://api.example.test/old-path
```

Khi kiểm tra:

- Dùng `-i` xem status, `WWW-Authenticate`, `Content-Type` và body lỗi thực tế.
- So sánh **cùng principal, nhiều object** để thấy authorization phụ thuộc tài nguyên.
- So sánh **cùng object, nhiều action/method** để thấy quyền read/write khác nhau.
- Không chia sẻ log chứa `Authorization`, cookie, token hoặc thông tin người dùng.
- Tránh bật `-L` khi có credential nhạy cảm nếu chưa hiểu quy tắc redirect/forward headers của cURL.
- Biến môi trường chỉ là cách minh họa cung cấp secret; trong hệ thống thật sử dụng quản lý bí mật phù hợp và kiểm tra nguy cơ lộ qua shell history/process/log.

## 12. Các sai lầm thực tế cần tránh

| Sai lầm | Vì sao nguy hiểm/sai | Nguyên tắc sửa |
|---|---|---|
| “Đã đăng nhập thì được xem mọi object.” | AuthN không tự cấp AuthZ | Kiểm tra action + object + tenant |
| “Có `orders:read` thì đọc mọi đơn.” | Scope chưa bao gồm ownership/context | Ràng buộc quyền ở cấp tài nguyên |
| Tin `userId`/role do request gửi | Người gọi có thể tự khai bất kỳ danh tính | Dùng principal được xác thực |
| Dùng `401` cho mọi lỗi thiếu quyền | 401 có nghĩa authentication challenge | Phân biệt 401/403/404 |
| Trả `403` kèm thông tin owner ngoài tenant | Lộ sự tồn tại và dữ liệu riêng | Dùng policy che giấu thích hợp |
| Bỏ `WWW-Authenticate` trên `401` | Không tuân thủ ngữ nghĩa HTTP authentication | Gửi challenge phù hợp |
| Cho rằng Base64 Basic là mã hóa an toàn | Có thể đảo ngược dễ dàng | TLS, secrets management, cơ chế phù hợp |
| Parse JWT rồi tin `role=admin` | Claim chưa được xác minh | Kiểm tra chữ ký, issuer, audience, expiry, policy |
| Dùng OIDC ID token gọi API thay access token | Sai mục đích token | Dùng access token dành cho resource server |
| Dùng CORS như cơ chế ngăn mọi client | CORS chủ yếu được trình duyệt thực thi | AuthN/AuthZ ở server |
| Cookie có `HttpOnly` nên không có CSRF | Cookie vẫn có thể tự gửi | Chính sách CSRF/SameSite/Origin phù hợp |
| Tin `X-User-ID` do client gửi qua gateway | Bỏ qua nguồn xác thực đáng tin | Strip/overwrite headers tại trust boundary |
| Cache response riêng tư như public | Có thể rò dữ liệu giữa người dùng | `Cache-Control` và cache key đúng |
| Auto-follow redirect kèm token đến host khác | Credential có thể bị rò | Kiểm tra Location/origin/redirect policy |
| Trả HTML login `200` cho API đã thiếu token | Client có thể coi request API thành công | Thiết kế rõ browser navigation vs API errors |

## 13. Bài tập phân tích HTTP status và quyền

**Tình huống A — Không có thông tin xác thực**

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

```

Hỏi: server đang yêu cầu bổ sung điều gì? Có thể suy ra user không đủ quyền sửa đơn không?

**Tình huống B — Token hợp lệ, quyền không đủ**

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_HOP_LE_NHUNG_THIEU_QUYEN>

HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Content-Length: 0

```

Hỏi: đây là authentication hay authorization failure? Có nên retry cùng token liên tục không?

**Tình huống C — Thay ID trong URL**

```text
Alice có token hợp lệ và scope orders:read.
GET /v1/orders/812: order thuộc Alice, 200 OK.
GET /v1/orders/813: order thuộc Bob, server cũng trả 200 và thông tin Bob.
```

Hỏi: lỗ hổng thuộc bước nào? Client ẩn link tới order 813 có giải quyết được không?

**Tình huống D — API web và cookie**

```http
POST /v1/profile/change-email HTTP/1.1
Host: app.example.test
Cookie: session=<SESSION_ID>
Content-Type: application/json

{"newEmail":"new@example.test"}
```

Hỏi: session hợp lệ đã đủ để bỏ qua CSRF protection chưa? CORS có thay thế quyền sửa hồ sơ không?

**Tình huống E — Cache và người dùng khác**

```text
Alice GET /v1/orders/812 -> 200 OK chứa dữ liệu riêng.
Một shared cache phục vụ body đó cho Bob ở cùng URI.
```

Hỏi: đây là vấn đề gì, và những kiểm soát nào cần xem?

**Tình huống F — Gateway trả 401**

```text
Client nhận 401 + WWW-Authenticate.
Application origin không ghi nhận request.
Gateway có module kiểm tra access token.
```

Hỏi: có thể lỗi phát sinh ở đâu? Cần điều tra thế nào?

**Đáp án và giải thích:**

1. **A:** Đây là **authentication challenge**: cần credential theo scheme Bearer. Chưa thể kết luận quyền sửa đơn vì request là `GET` chưa có principal hợp lệ.
2. **B:** Theo giả định token hợp lệ, đây là **authorization failure**. `403`/`insufficient_scope` gợi ý phạm vi quyền không đủ; không retry cùng token vô hạn.
3. **C:** **BOLA/IDOR**, do thiếu authorization ở cấp object/ownership/tenant. Ẩn link ở client không bảo vệ API.
4. **D:** Không. Session cookie vẫn có thể gắn với request ngoài ý muốn theo bối cảnh browser; cần CSRF controls thích hợp và server-side authorization. CORS không thay thế các bước đó.
5. **E:** Có thể là rò dữ liệu do **shared caching sai chính sách**. Kiểm tra `Cache-Control`, cache key, `Vary`, session/Authorization và chính sách tài nguyên.
6. **F:** Gateway có thể tạo `401` trước origin. Kiểm tra challenge, gateway authentication logs/trace/request ID, điều kiện token và route; không giả định origin đã từ chối.

## 14. Checklist từ request đến response

1. **Xác định loại tài nguyên:** public hay protected; yêu cầu người dùng hay service identity?
2. **Dùng kênh credential phù hợp:** Bearer/Basic/session/mTLS/API key theo contract và transport an toàn.
3. **Không tin identifier tự khai:** tên, email, userId, tenantId, role trong request chưa chứng minh identity.
4. **Xác thực credential đúng cách:** issuer, audience, hiệu lực, chữ ký/session, thu hồi và mục đích sử dụng khi phù hợp.
5. **Thiết lập principal đáng tin:** phân biệt end user, ứng dụng và service account.
6. **Kiểm tra quyền theo action + resource + context:** role/scope chỉ là một phần; tenant/owner/state vẫn quan trọng.
7. **Chọn status đúng:** `401` kèm `WWW-Authenticate` khi cần authentication; `403` khi từ chối; `404` khi không tìm thấy/che giấu; `407` cho proxy authentication.
8. **Không lộ dữ liệu trong phản hồi từ chối:** không tiết lộ owner, secret, token, stack trace hay chi tiết tài nguyên bị che.
9. **Bảo vệ cookie/browser:** SameSite, Secure, HttpOnly, CSRF, CORS theo đúng vai trò và chính sách.
10. **Tôn trọng ranh giới gateway–origin:** chỉ tin context đến từ thành phần được bảo vệ; kiểm tra quyền ở origin/service.
11. **Kiểm soát redirect và cache:** không gửi credential sang origin lạ, không dùng cache chung cho dữ liệu cá nhân.
12. **Đọc đủ status/headers/body và xử lý lỗi mạng:** `Content-Type` có thể khác dự kiến; timeout không phải `401` hay `403`.
13. **Kiểm tra cả đường đi từ chối:** status 401/403/404 có thể do gateway, WAF hoặc origin tạo; dùng telemetry có phân quyền.
14. **Viết test cho quyền:** cùng principal nhiều object, cùng object nhiều method, các tenant khác nhau, token thiếu/sai/hết hạn và resource không tồn tại.

**Kết luận:** **Authentication thiết lập một chủ thể đáng tin; authorization giới hạn những gì chủ thể đó được phép làm.** Một token hợp lệ không bảo đảm quyền trên từng bản ghi. HTTP giúp biểu diễn kết quả bằng `401`/`403`/`404`/`407` cùng các headers thích hợp, nhưng bảo mật thực tế đến từ **xác thực credential đúng**, **policy ở cấp action và tài nguyên**, **kiểm soát tenant/owner**, và **các ranh giới tin cậy** từ client qua proxy tới origin.
