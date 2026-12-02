# Authorization và cấu trúc theo cơ chế xác thực

Trong một HTTP request, client có thể gửi trường `Authorization` để trình bày **thông tin xác thực** (*credentials*) dành cho tài nguyên đích. Tuy cùng dùng tên trường `Authorization`, giá trị của nó **không có một định dạng token duy nhất**. Phần đầu thường xác định **cơ chế xác thực** (*authentication scheme*), sau đó mới đến phần credential theo quy tắc riêng của cơ chế đó:

```http
Authorization: Basic ZGVtbzpwYXNzMTIz
```

hoặc:

```http
Authorization: Bearer <ACCESS_TOKEN>
```

Hai ví dụ có cùng tên header nhưng cách hiểu hoàn toàn khác. Với `Basic`, phần sau là dữ liệu user-id và password được biểu diễn bằng Base64. Với `Bearer`, phần sau là access token mà server phải xác minh theo hệ thống phát hành token; **không được giả định token đó luôn là JWT hoặc chuỗi Base64 có thể giải để tin ngay**.

Chủ đề **“Authorization và cấu trúc theo cơ chế xác thực”** thuộc chương **Xác thực và phân quyền** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Bài tập trung vào cú pháp và ngữ nghĩa HTTP từ request tới response: URL, method, header `Authorization`, `WWW-Authenticate`, các status `401`/`403`/`407`, cách proxy và HTTP version xử lý credential, cùng các vấn đề cache, redirect, content negotiation và lỗi truyền tải.

> **Ý chính:** tên header `Authorization` chỉ ra *nơi gửi credentials tới origin*; phần **auth-scheme** quyết định *credentials được tạo và kiểm tra theo cơ chế nào*. Kể cả khi credentials hợp lệ, server vẫn phải đánh giá **quyền trên hành động và tài nguyên cụ thể**.

Các URI dưới domain `example.test`, token đặt trong dấu `<...>` và cặp username/password trong bài là **dữ liệu minh họa**, không phải thông tin xác thực để triển khai thực tế.

## 1. Vị trí của Authorization trong HTTP request–response

Xét một protected resource:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <ACCESS_TOKEN>

```

Các trường đảm nhiệm việc khác nhau:

| Thành phần | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Method | Client muốn làm gì? | `GET`, `POST`, `PATCH` |
| Target URI | Tác động vào resource nào? | `/v1/orders/812` |
| `Accept` | Client ưu tiên representation nào? | `application/json` |
| **`Authorization`** | Client trình bày credential theo scheme nào? | `Bearer <ACCESS_TOKEN>` |
| HTTP response status | Server xử lý request ra sao? | `200`, `401`, `403` |
| `WWW-Authenticate` trong response | Server thông báo challenge của cơ chế HTTP authentication nào? | `Bearer realm="orders"` |
| Response body | Representation hoặc chi tiết lỗi (nếu có) | JSON, Problem Details, HTML... |

Khi nhận Authorization, server **không chỉ kiểm tra header có tồn tại**. Nó cần biết scheme có được hỗ trợ không, credentials có hợp lệ không, chúng dành cho resource/audience nào, và principal có được phép thực hiện thao tác đã yêu cầu không.

### 1.1. Vì sao header tên Authorization nhưng chủ yếu mang credentials?

Trong HTTP authentication framework, `Authorization` là trường request dùng để trình bày credentials. Nó **không phải** trường tuyên bố “tôi đã được phân quyền” hoặc “quyền của tôi là admin”.

Ví dụ client có thể gửi một token hợp lệ nhưng chưa đủ scope hoặc không sở hữu đơn hàng 812. Khi đó:

- **Authentication:** token hợp lệ, thiết lập được principal.
- **Authorization:** principal không có quyền đọc/sửa đơn hàng cụ thể.
- **HTTP response:** có thể là `403 Forbidden` hoặc `404 Not Found` khi cần che giấu tài nguyên.

Ngược lại, client thiếu hoặc gửi credentials không hợp lệ tới protected resource thường được đáp bằng `401 Unauthorized` kèm challenge thích hợp.

### 1.2. Authorization là request header, không phải response header

Trong trao đổi thông thường:

```text
Client -> Origin:
    Authorization: <scheme> <credentials>

Origin -> Client:
    HTTP status: 200 / 401 / 403 / ...
    WWW-Authenticate: <challenge>     (khi cần)
    Content-Type: ...                 (nếu có body)
```

Không đặt `Authorization: Bearer ...` trong response để “trả lại token cho client” như một cách xử lý HTTP authentication mặc định. Nếu hệ thống cấp access token trong một response token endpoint, nó có contract và body phù hợp riêng; đó **không đồng nghĩa** HTTP origin gửi request header Authorization về phía client.

## 2. Cấu trúc tổng quát của Authorization theo auth-scheme

Trong RFC 9110, dạng cú pháp có thể tóm lược:

```abnf
Authorization = credentials
credentials   = auth-scheme [ 1*SP ( token68 / #auth-param ) ]
```

Nghĩa là:

1. **`auth-scheme`:** tên cơ chế, ví dụ `Basic`, `Bearer`, `Digest`.
2. **Một hoặc nhiều dấu cách** nếu có dữ liệu credential phía sau.
3. **Credentials** theo một trong các dạng được scheme quy định: một giá trị kiểu `token68` hoặc danh sách các `auth-param`.

Không phải client tự do chọn một cách parse chung cho mọi scheme. **Scheme định nghĩa chính xác cách tạo, xác minh và diễn giải phần credential**.

### 2.1. So sánh hai kiểu payload

**Minh họa ý tưởng:** các dòng sau không đại diện cho credential hợp lệ để dùng thật.

```http
Authorization: Basic ZGVtbzpwYXNzMTIz
Authorization: Bearer <OPAQUE_TOKEN_OR_JWT>
Authorization: Digest username="demo", realm="api", nonce="<NONCE>", uri="/v1/orders/812", response="<DIGEST>", qop=auth, nc=00000001, cnonce="<CLIENT_NONCE>"
```

Trong thực tế, **mỗi request dùng trường Authorization theo cơ chế phù hợp**, không gửi cả ba dòng trên đồng thời. Chúng được đặt gần nhau chỉ để so sánh định dạng:

| Scheme | Phần sau scheme thường có dạng | Cách hiểu |
|---|---|---|
| `Basic` | Chuỗi biểu diễn bằng Base64 kiểu `token68` | Mã hóa thông tin `user-id:password` để truyền theo cú pháp Basic |
| `Bearer` | Một bearer token (cú pháp token của RFC 6750) | Chứng minh quyền truy cập bằng việc trình bày token |
| `Digest` | Nhiều tham số `username`, `nonce`, `response`, `qop`... | Cơ chế challenge–response với giá trị đáp ứng được tính theo quy tắc Digest |

### 2.2. Cách viết tên scheme và giá trị credential

Tên **authentication scheme không phân biệt chữ hoa/chữ thường** theo HTTP authentication framework. Tuy nhiên, các thư viện và tài liệu API thường dùng cách viết chuẩn như `Basic` và `Bearer` để dễ đọc.

Phần **token/credential lại là dữ liệu có quy tắc riêng**, thường phân biệt chính xác từng ký tự. Không tự chuyển toàn bộ giá trị `Authorization` thành chữ thường, cắt mất dấu `=`, tự URL-decode hoặc chuyển đổi encoding ngoài quy tắc scheme.

Các tên header HTTP cũng không phân biệt hoa/thường:

```text
Authorization: Bearer <TOKEN>
authorization: Bearer <TOKEN>
AUTHORIZATION: Bearer <TOKEN>
```

Chúng chỉ là ba cách viết **tên field** tương đương về mặt HTTP; không phải ba headers nên gửi cùng lúc. Trong HTTP/2 và HTTP/3, header names được biểu diễn chữ thường ở tầng giao thức, nhưng ngữ nghĩa vẫn là HTTP Authorization.

### 2.3. token68 và auth-param không phải hai tên của cùng một token

`token68` là dạng ký tự giới hạn dành cho credentials, có thể chứa chữ/số và một số dấu như `-`, `.`, `_`, `~`, `+`, `/` và dấu `=` ở cuối theo cú pháp. **Tên token68 không có nghĩa dữ liệu luôn là Base64**.

Trong khi đó, `auth-param` thường có dạng:

```text
parameter-name = parameter-value
realm="orders"
qop=auth
```

Khi một scheme dùng nhiều auth-param, parser phải tuân thủ quy tắc quoted-string, escaping, dấu phẩy và định nghĩa riêng của scheme. **Không được tách bằng khoảng trắng đầu tiên rồi giả định toàn bộ phần còn lại là một JWT**.

### 2.4. Không gửi nhiều Authorization fields mâu thuẫn

`Authorization` **không phải list field tùy ý** để ghép nhiều credential không liên quan. Nếu client hoặc các lớp trung gian tạo những header trùng lặp hoặc đồng thời gửi các scheme khác nhau, server có thể gặp trạng thái mơ hồ khi diễn giải.

Thiết kế client nên phát **một credential thích hợp cho tài nguyên/challenge**. Server nên áp dụng chính sách rõ ràng với giá trị thiếu, trùng, sai cấu trúc hoặc scheme không hỗ trợ, thay vì chọn ngẫu nhiên “token đầu tiên” hoặc “token cuối cùng”.

## 3. HTTP authentication challenge–response

Nhiều cơ chế HTTP authentication bắt đầu bằng **challenge** do server gửi khi request chưa có credentials hợp lệ:

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as Origin Server
    C->>S: GET /v1/orders/812 (không có credentials)
    S-->>C: 401 Unauthorized + WWW-Authenticate: Bearer realm="orders"
    Note over C: Chọn scheme hỗ trợ và lấy credential an toàn
    C->>S: GET /v1/orders/812 + Authorization: Bearer token
    Note over S: Xác minh token, kiểm tra quyền trên order 812
    S-->>C: 200 OK hoặc 403/404 theo policy
```

Mỗi lượt GET trong sơ đồ là một HTTP request riêng. Việc có `401` ban đầu không có nghĩa transport lỗi, và việc gửi token lần hai **không bảo đảm** cuối cùng sẽ có `200`: server còn phải kiểm tra quyền.

### 3.1. WWW-Authenticate có cấu trúc khác Authorization

Trường **`WWW-Authenticate`** nằm trong response và có thể chứa **một hoặc nhiều challenge**. Dạng tóm lược:

```abnf
WWW-Authenticate = #challenge
challenge        = auth-scheme [ 1*SP ( token68 / #auth-param ) ]
```

Ví dụ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="reports", charset="UTF-8"
Cache-Control: no-store
Content-Length: 0

```

Đọc là: server hỗ trợ một challenge kiểu `Basic` trong protection space có `realm="reports"` và thông báo cách biểu diễn charset theo Basic. **Client không copy nguyên chuỗi challenge vào Authorization**. Nó phải **tạo credential theo scheme**, chẳng hạn encoding `user-id:password` đúng quy định.

### 3.2. Một response có nhiều challenge

Một server có thể cung cấp hơn một lựa chọn:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="legacy"
WWW-Authenticate: Bearer realm="api"
Cache-Control: no-store
Content-Length: 0

```

Client chọn một cơ chế **nó hỗ trợ và được phép sử dụng**, thay vì gửi cả Basic và Bearer. Việc `WWW-Authenticate` có thể xuất hiện nhiều lần hoặc chứa danh sách challenge khiến việc tự tách chuỗi đơn giản theo dấu phẩy **không an toàn về cú pháp**: dấu phẩy cũng xuất hiện giữa auth-params.

Chỉ dùng HTTP authentication parser tin cậy hoặc implementation theo đúng scheme, không dùng biểu thức tách “mọi dấu phẩy là challenge mới”.

### 3.3. Realm không phải role

`realm="reports"` hay `realm="orders"` giúp định danh phạm vi bảo vệ theo cơ chế HTTP authentication. Nó **không** chứng minh principal đã có role tên `reports`/`orders`, không cấp permission nào và không thay thế kiểm tra tenant/owner.

### 3.4. Có thể gửi Authorization ngay ở request đầu tiên

Trong API hiện đại, client thường đã có access token nên có thể gửi:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

```

mà không cần đợi request `401`. Đây là cách gửi credential **chủ động** (*preemptive authentication*) theo contract. Tính đúng đắn không phụ thuộc vào việc trước đó đã nhìn thấy challenge, nhưng server vẫn phải kiểm tra credential và resource.

## 4. Basic: Authorization dạng Base64 user-id:password

HTTP Basic authentication được mô tả trong **RFC 7617**. Client ghép:

```text
user-id ":" password
```

Sau đó biểu diễn chuỗi octet theo quy tắc encoding của cơ chế và đưa qua Base64:

```text
user-id:    demo
password:   pass123
kết hợp:    demo:pass123
Base64:     ZGVtbzpwYXNzMTIz
```

Request minh họa:

```http
GET /v1/reports/weekly HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpwYXNzMTIz

```

Nhờ biết scheme `Basic`, server có thể giải Base64 theo quy tắc của Basic, tách user-id/password tại dấu hai chấm đầu tiên, rồi xác thực chúng bằng hệ thống identity đã cấu hình. **Bản thân việc decode Base64 không phải kiểm tra đúng mật khẩu**.

### 4.1. Base64 không phải mã hóa bảo mật

Ai có giá trị Base64 đều có thể giải nó để khôi phục thông tin gốc. Không dùng Basic qua kết nối không có TLS phù hợp. Hạn chế ghi header vào log và tránh dùng tài khoản có quyền rộng hoặc mật khẩu thật trong bài tập công khai.

Ví dụ:

```text
Basic ZGVtbzpwYXNzMTIz
          |
          +-- Base64 decode --> demo:pass123
```

Đây là ví dụ đào tạo có credentials giả, **không phải khuyến nghị lưu mật khẩu dưới dạng Base64**. Server cần lưu thông tin kiểm tra mật khẩu bằng kỹ thuật password hashing phù hợp; không lưu plaintext hay dùng Base64 làm hashing.

### 4.2. Vị trí dấu hai chấm và vấn đề charset

Trong Basic, dấu `:` phân tách user-id và password. Vì vậy user-id không được chứa dấu hai chấm theo cách biểu diễn này; password có thể có dấu hai chấm. Không tự tách chuỗi theo **mọi** dấu hai chấm rồi làm mất phần password.

Với ký tự ngoài ASCII, encoding có thể gây khác biệt giữa client/server. Basic có tham số challenge `charset="UTF-8"` theo quy tắc RFC 7617; không tự mặc định mọi Basic credential dùng UTF-8 trong mọi môi trường cũ nếu server không công bố. Trong bài, cặp `demo:pass123` chỉ dùng ASCII để tránh nhập nhằng.

### 4.3. 401 khi Basic chưa hợp lệ

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="reports", charset="UTF-8"
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{"type":"about:blank","title":"Unauthorized","status":401}
```

Server nên dùng thông điệp công khai chung, không tiết lộ username nào tồn tại hay cơ chế kiểm tra mật khẩu bên trong. Client không nên retry liên tục cùng credential sai.

## 5. Bearer: Authorization mang access token

**Bearer Token Usage** trong OAuth 2.0 (RFC 6750) định nghĩa cách trình bày bearer token tới protected resource:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

```

Với scheme này:

- `Bearer` là tên authentication scheme.
- Phần phía sau là **access token**, không phải username/password Base64.
- Người giữ token có thể sử dụng token theo điều kiện mà hệ thống resource server chấp nhận: do đó phải bảo vệ token giống credential nhạy cảm.
- Token có thể là **opaque token** hoặc **JWT** hay định dạng khác được issuer/server thỏa thuận.
- Việc token hợp lệ chỉ là **một điều kiện**, không phải toàn bộ authorization trên từng tài nguyên.

### 5.1. Không mặc định Bearer = JWT

Ví dụ:

```text
Authorization: Bearer 7v9x0Gf4...                 # opaque token minh họa
Authorization: Bearer eyJ...eyJ...signature       # JWT dạng rút gọn minh họa
```

Hai chuỗi trên đều được đặt làm placeholder; định dạng thật có thể khác. **Không tách JWT claims cho mọi Bearer token**. Với JWT, server phải xác minh signature/thuật toán được phép, issuer, audience, thời hạn và chính sách theo security contract. Với opaque token, có thể tra cứu/introspection theo thiết kế.

Không chỉ đọc payload JWT rồi tin `"role":"admin"` hay `"scope":"orders:read"` nếu chưa xác minh đầy đủ. Việc decode dữ liệu **không tự chứng minh nguồn gốc hoặc hiệu lực**.

### 5.2. 401 khi token không hợp lệ

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{"type":"about:blank","title":"Unauthorized","status":401}
```

Mã `invalid_token` trong `WWW-Authenticate` là thông tin của **Bearer challenge**, không phải member chuẩn của Problem Details. Nó có thể thể hiện token hết hạn, bị thu hồi hoặc không đạt điều kiện xác minh; không cần công khai chi tiết nhạy cảm cho kẻ tấn công.

Nếu request **không gửi credential nào**, challenge có thể chỉ chứa `Bearer realm="orders"` mà không cung cấp mã lỗi chi tiết.

### 5.3. 403 khi token hợp lệ nhưng thiếu quyền

Giả sử token có scope `orders:read`, nhưng request `PATCH` cần `orders:write`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/insufficient-permission",
  "title": "Insufficient permission",
  "status": 403,
  "code": "ORDER_WRITE_DENIED"
}
```

`insufficient_scope` là mã lỗi được quy định cho Bearer trong tình huống phạm vi quyền token không đủ. Tham số `scope` có thể mô tả phạm vi cần thiết theo contract; **không phải mọi lỗi 403 đều phải tiết lộ quyền cần có**.

Đặc biệt, ngay cả khi token có `orders:write`, server vẫn phải kiểm tra **tenant, owner, trạng thái order và các policy khác**. Một scope không tự hợp thức hóa truy cập tới đơn hàng của người khác.

### 5.4. 401, 403 và 404 khi có Bearer token

| Request | Kết quả có thể phù hợp | Tại sao? |
|---|---|---|
| Không có token, endpoint yêu cầu xác thực | `401 + WWW-Authenticate` | Client chưa cung cấp thông tin xác thực hợp lệ |
| Token hết hạn hoặc sai issuer/audience | `401` với challenge phù hợp | Credential không hợp lệ đối với resource này |
| Token hợp lệ, thiếu scope cần thiết | `403`; có thể có Bearer `insufficient_scope` | Có danh tính/credential nhưng không đủ quyền |
| Token hợp lệ, resource ngoài tenant | `403` hoặc `404` nếu cần che giấu | Bảo vệ theo từng tài nguyên |
| Token hợp lệ, action/resource được phép | Phản hồi theo kết quả xử lý, ví dụ `200`/`201`/`204` | Authentication và authorization đã qua, còn nghiệp vụ |

`401 Unauthorized` **không có nghĩa** mọi trường hợp “từ chối” đều là lỗi password. Status này có tên lịch sử dễ gây nhầm; trong HTTP nó liên quan authentication challenge.

## 6. Digest: ví dụ scheme có nhiều tham số trong Authorization

Không phải authentication scheme nào cũng đặt một token duy nhất sau tên scheme. **Digest Access Authentication** (RFC 7616) minh họa dạng **auth-params**: client tính một giá trị đáp ứng từ thông tin challenge, phương thức và tài nguyên theo thuật toán đã thỏa thuận.

### 6.1. Server gửi challenge

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Digest realm="reports", nonce="<SERVER_NONCE>", algorithm=SHA-256, qop="auth"
Cache-Control: no-store
Content-Length: 0

```

Phân tích:

- `Digest`: tên scheme.
- `realm`: phạm vi bảo vệ.
- `nonce`: giá trị challenge do server cấp, giúp cơ chế ràng buộc lượt đáp ứng theo quy tắc Digest.
- `algorithm`: thuật toán được chọn/chấp nhận, ở đây minh họa SHA-256.
- `qop`: lựa chọn bảo vệ chất lượng xác thực theo Digest, chẳng hạn `auth`.

Sau đó client gửi Authorization có **nhiều tham số**:

```http
GET /v1/reports/weekly HTTP/1.1
Host: api.example.test
Authorization: Digest username="demo", realm="reports", nonce="<SERVER_NONCE>", uri="/v1/reports/weekly", algorithm=SHA-256, response="<CALCULATED_RESPONSE>", qop=auth, nc=00000001, cnonce="<CLIENT_NONCE>"

```

Những giá trị đặt trong dấu `<...>` **chỉ là placeholders**. Trên hệ thống thật, `response` phải được tính theo đúng công thức, encoding và thuật toán Digest đã thương lượng; copy ví dụ này không tạo một credential hợp lệ.

### 6.2. Khác Basic và Bearer ở đâu?

| Đặc điểm | Basic | Bearer | Digest |
|---|---|---|---|
| Phần sau scheme | Token68 chứa chuỗi Base64 của user-id:password | Access token | Danh sách auth-params |
| Cần challenge trước? | Có thể nhận challenge, nhưng có thể gửi chủ động | Có thể gửi chủ động khi đã có token | Thường cần nonce/challenge để tính response |
| Cách server xác minh | Đối chiếu credential theo hệ thống danh tính | Kiểm tra token, issuer/audience/quyền | Tính/kiểm tra Digest response theo các tham số |
| Có thể bỏ TLS vì cơ chế này không? | **Không** | **Không** | **Không** |

Digest được nêu để hiểu **sự đa dạng cấu trúc của HTTP Authorization**, không phải khuyến nghị tự triển khai thuật toán từ đầu. Tính tương thích, quản lý nonce, tránh replay và các yếu điểm của triển khai cần được đánh giá cẩn thận. Với API hiện đại, ưu tiên cơ chế được hệ sinh thái của bạn hỗ trợ tốt, dùng HTTPS và thư viện xác thực đã kiểm chứng.

### 6.3. Điều gì dễ sai khi tự parse Digest?

- Tách phần sau `Digest` như một token duy nhất: sai vì có nhiều cặp tên/giá trị.
- Tách dấu phẩy mà bỏ qua quoted-string/escaping: có thể parse sai.
- Tin `username` mà không kiểm tra response digest: chưa hề xác thực.
- Không xác minh nonce, `nc`, `cnonce` hoặc quy tắc được chọn: làm giảm khả năng chống replay.
- Tự chấp nhận thuật toán yếu hoặc chuyển thuật toán không được phép: phá chính sách an toàn.

**Bài học chung:** trước khi xây HTTP authentication middleware, phải xác định **scheme cụ thể** rồi dùng parser và validator tương ứng; không thể dùng một hàm “decode token” cho Basic, Bearer và Digest.

## 7. Khi authentication không nằm trong Authorization

HTTP không quy định rằng mọi hệ thống xác thực đều bắt buộc phải dùng Authorization field. Các cơ chế khác có vị trí và semantics riêng:

| Cơ chế | Dữ liệu nằm ở đâu? | Có dùng chung cú pháp `Authorization: scheme credentials` không? |
|---|---|---|
| Basic, Bearer, Digest | `Authorization` | Có, theo scheme tương ứng |
| Session-based web login | Thường `Cookie`; server phát `Set-Cookie` | Không mặc định |
| Mutual TLS | Chứng chỉ client trong TLS handshake | Không |
| API key đặt ở custom header | Ví dụ `X-API-Key` theo contract | Không, trừ khi API định nghĩa một auth-scheme riêng |
| Signed HTTP request | Có thể dùng scheme và nhiều headers chữ ký riêng | Phụ thuộc giao thức chữ ký |
| Proxy authentication | `Proxy-Authorization` | Cấu trúc scheme tương tự nhưng dành cho proxy |

Ví dụ một ứng dụng trình duyệt dùng cookie:

```http
GET /account HTTP/1.1
Host: app.example.test
Cookie: session=<OPAQUE_SESSION_ID>

```

Ở đây không có Authorization field nhưng **vẫn có một cơ chế xác thực**. Server có thể dùng session ID để tra session và thiết lập principal. Session hợp lệ vẫn **không tự bảo đảm** người dùng có quyền truy cập mọi tài nguyên.

### 7.1. Cookie là credential, nhưng có rủi ro trình duyệt riêng

Session cookie thường được bảo vệ bằng các thuộc tính như:

```http
Set-Cookie: session=<SESSION_ID>; Secure; HttpOnly; SameSite=Lax; Path=/
```

Chú ý đây là **response header `Set-Cookie`**, khác `Cookie` mà trình duyệt gửi trong request. `Secure` hạn chế truyền trên kết nối không an toàn; `HttpOnly` hạn chế JavaScript đọc cookie; `SameSite` giới hạn một số trường hợp cross-site.

Vì browser có thể tự gắn cookie, các endpoint thay đổi trạng thái phải xem xét **CSRF** và policy tương ứng. `HttpOnly` và `SameSite` không thay thế kiểm tra quyền theo từng tài nguyên.

### 7.2. API key có phải là Bearer token không?

Không nhất thiết. Nếu một API yêu cầu:

```http
X-API-Key: <API_KEY>
```

thì đó là **custom header của API**, không phải `Authorization: Bearer ...` theo RFC 6750 trừ khi contract công bố như vậy. Một key có thể nhận diện ứng dụng, xác định quota hoặc tham gia authentication tùy thiết kế.

Đừng âm thầm chuyển `X-API-Key` thành Bearer credential, hoặc gửi cùng lúc các key khác nhau rồi mong server tự biết thứ tự ưu tiên.

### 7.3. OAuth 2.0, OpenID Connect và loại token

**OAuth 2.0** là framework về authorization/cấp quyền truy cập, còn `Bearer` là một cách **sử dụng access token** với protected resource. **OpenID Connect** bổ sung lớp xác thực danh tính dựa trên OAuth 2.0.

Các điểm quan trọng:

- Access token dùng gọi resource API theo audience và scope phù hợp.
- ID token của OpenID Connect chủ yếu dành cho client xác thực thông tin đăng nhập; **không mặc định thay access token**.
- OAuth access token có thể đại diện cho **ứng dụng/service**, không nhất thiết một user cuối.
- Header Authorization vận chuyển credential, **không tự tạo hoặc cấp token**. Luồng phát token là chuyện của authorization server và protocol liên quan.

## 8. Proxy-Authorization: cùng ý tưởng scheme, nhưng khác bên nhận

Đừng nhầm **origin authentication** với **proxy authentication**.

| Khía cạnh | Origin/resource | Forward proxy |
|---|---|---|
| Request field | `Authorization` | `Proxy-Authorization` |
| Challenge response field | `WWW-Authenticate` | `Proxy-Authenticate` |
| Status khi cần xác thực | `401 Unauthorized` | `407 Proxy Authentication Required` |
| Credential thuộc về | Tài nguyên/protection space tại origin | Proxy trên chặng phù hợp |

Ví dụ forward proxy yêu cầu credential:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Length: 0

```

Client có thể gửi credential riêng tới proxy theo cơ chế được hỗ trợ:

```http
GET http://docs.example.test/manual HTTP/1.1
Host: docs.example.test
Proxy-Authorization: Basic <BASE64_PROXY_CREDENTIAL>

```

Trong ví dụ này, request-target dùng dạng URI tuyệt đối minh họa forward proxy HTTP/1.1. Với HTTPS qua CONNECT, quá trình thiết lập tunnel có chi tiết khác; không sao chép nguyên request này thành mẫu cho mọi kết nối HTTPS.

**Proxy-Authorization không dành cho origin.** Proxy không được tự đưa credential của mình vào header Authorization gửi tới backend như thể đó là người dùng cuối. Tương tự, client không tự gửi access token của origin dưới tên Proxy-Authorization chỉ để vượt qua 407.

### 8.1. Gateway có thể kiểm tra Authorization trước origin

Một API gateway có thể xác minh Bearer token, tạo principal context rồi chuyển request đến origin. Vì vậy `401` do **gateway** tạo có thể không có trong access log của ứng dụng.

Nguyên tắc trust boundary:

1. Gateway phải xác minh credential trước khi tạo user/tenant headers nội bộ.
2. Gateway phải loại bỏ hoặc ghi đè identity headers mà client tự đưa vào, ví dụ `X-User-ID`.
3. Origin chỉ tin context từ một kết nối/tầng trung gian được bảo vệ và kiểm soát.
4. Origin phải đánh giá **authorization ở cấp object/action/tenant**, trừ khi chính sách đã được thực thi tương đương ở một tầng có đủ dữ liệu đáng tin.
5. Không truyền token/credential tới các downstream service không cần nó.

### 8.2. Vì sao chỉ kiểm tra Authorization một lần ở gateway chưa đủ?

Gateway có thể biết token có scope `orders:read`, nhưng không biết đơn hàng 812 thuộc tenant nào. Nếu origin chỉ dựa vào thông báo “authenticated=true” rồi trả dữ liệu theo ID bất kỳ, lỗ hổng **Broken Object Level Authorization (BOLA/IDOR)** vẫn xảy ra.

Vì vậy:

```text
Bearer token hợp lệ            -> authentication PASS
Scope orders:read               -> permission sơ bộ PASS
Order 812 thuộc tenant khác     -> object-level authorization FAIL
Kết quả HTTP                   -> 403 hoặc masked 404 theo policy
```

Chỉ sử dụng `200 OK` khi request đã vượt qua các kiểm tra cần thiết và được xử lý theo contract.

## 9. Server xử lý Authorization theo từng bước

Một HTTP authentication middleware đáng tin phải tách **parse**, **verify** và **authorize**:

```mermaid
flowchart TD
    A["Nhận request + Authorization"] --> B{"Resource có yêu cầu authentication?"}
    B -- "Không" --> X["Áp dụng policy của endpoint công khai"]
    B -- "Có" --> C{"Có credentials theo scheme được hỗ trợ?"}
    C -- "Không" --> D["401 + WWW-Authenticate"]
    C -- "Có" --> E["Parse theo đúng auth-scheme"]
    E --> F{"Cấu trúc/giá trị credential hợp lệ?"}
    F -- "Không" --> D
    F -- "Có" --> G["Xác minh credential theo nguồn tin cậy"]
    G --> H{"Principal có được xác thực?"}
    H -- "Không" --> D
    H -- "Có" --> I["Kiểm tra permission, action, resource, tenant"]
    I --> J{"Policy cho phép?"}
    J -- "Không" --> K["403 hoặc masked 404"]
    J -- "Có" --> L["Thực thi request và trả response"]
```

**Mã giả minh họa** (không phụ thuộc framework cụ thể):

```text
handleProtectedRequest(request):
    rawAuthorization = request.headers.getSingle("Authorization")

    if rawAuthorization is absent:
        return response(
            status=401,
            headers={"WWW-Authenticate": "Bearer realm=\"orders\""}
        )

    parsed = httpAuthenticationParser.parse(rawAuthorization)
    if parsed is invalid or parsed.scheme is not "Bearer":
        return response(401, challenge="Bearer realm=\"orders\"")

    principal = tokenVerifier.verify(
        parsed.credentials,
        expectedIssuer=trustedIssuer,
        expectedAudience="orders-api"
    )
    if principal is invalid:
        return response(401, challenge="Bearer realm=\"orders\"")

    order = repository.findByIdWithinTenant(
        request.path.orderId, principal.tenantId
    )
    if order is absent:
        return response(404)

    if not accessPolicy.canPerform(principal, request.method, order):
        return response(403)   # hoặc masked 404 theo disclosure policy

    return processRequest(principal, order, request)
```

**Những điều mã giả cố ý không làm:**

- Không đọc `role` hoặc `tenantId` từ headers người gọi tự gửi để thay principal.
- Không chấp nhận “JWT parse được” như bằng chứng token hợp lệ.
- Không bỏ qua `aud`/issuer/expiry của token khi hợp đồng yêu cầu.
- Không cấp quyền chỉ vì `Authorization` có mặt.
- Không trả thông tin chi tiết về tài khoản hay tenant không thuộc quyền truy cập.

Ở bước cú pháp, một implementation có thể chọn `400 Bad Request` cho request malformed theo chính sách HTTP hoặc `401` theo quy tắc cơ chế xác thực; **không có một mã chung bắt buộc cho mọi dạng dữ liệu Authorization bị hỏng**. Với protected resource thiếu/sai credential, `401` kèm challenge là lựa chọn cốt lõi của framework.

### 9.1. Bảo vệ khỏi parsing mơ hồ

Middleware nên có hành vi rõ ràng khi:

- Field `Authorization` thiếu hoàn toàn.
- Scheme không được hỗ trợ hoặc viết hoa/thường khác nhau.
- Có scheme nhưng không có phần credential trong tình huống scheme yêu cầu.
- Token có dấu cách, ký tự không hợp lệ, bị cắt hoặc quá dài.
- Nhiều Authorization fields trùng lặp hoặc qua proxy đã bị ghép mơ hồ.
- Challenge chứa nhiều auth-params, dấu phẩy trong quoted-string hoặc nhiều scheme.
- Bearer token đúng cú pháp nhưng sai issuer/audience/hết hạn/không được phép.

Không viết parser bằng cách tìm substring `Bearer` ở bất cứ vị trí nào rồi coi toàn bộ chuỗi còn lại là token. Không dùng `split(",")` cho mọi `WWW-Authenticate` nếu không có parser đúng cú pháp. Có giới hạn kích thước header và hành vi từ chối an toàn với input bất thường.

### 9.2. Có cần kiểm tra quyền trước khi lấy dữ liệu?

Tùy policy. Một số quyền có thể quyết định theo role trước khi truy vấn object; nhiều quyền lại yêu cầu biết **owner/tenant/state của resource**, do đó cần dữ liệu để ra quyết định. Việc lấy dữ liệu nhằm kiểm tra quyền phải nằm trong trust boundary phù hợp và **không làm lộ representation** tới client trước khi authorization hoàn tất.

Nên dùng truy vấn scoped theo tenant/owner khi có thể và kiểm tra chính sách ở mỗi đường đi, kể cả download, export, bulk, search và API nội bộ. Không để quyền chỉ được kiểm tra ở frontend.

## 10. Authentication schemes và HTTP status cần đọc cùng nhau

| Status | Header liên quan | Cách diễn giải |
|---|---|---|
| `200 OK` | Có thể đã gửi Authorization ở request | Request thành công theo ngữ nghĩa HTTP; không có nghĩa token có toàn quyền |
| `201 Created` | `Location` có thể mô tả resource mới | Authentication/authorization phù hợp cho thao tác tạo; xem URI/resource theo contract |
| `204 No Content` | Không có response body | Thao tác thành công và không gửi content, không parse JSON lỗi |
| **`401 Unauthorized`** | **`WWW-Authenticate` bắt buộc có challenge thích hợp** | Thiếu hoặc chưa có credential hợp lệ cho protected resource |
| **`403 Forbidden`** | Có thể có Bearer `insufficient_scope` | Server từ chối cho phép; không chỉ là lỗi cú pháp token |
| `404 Not Found` | Không bắt buộc challenge | Resource không tồn tại hoặc server che giấu sự tồn tại |
| **`407 Proxy Authentication Required`** | **`Proxy-Authenticate`** | Yêu cầu credential cho proxy |
| `429 Too Many Requests` | `Retry-After` khi thích hợp | Rate limit không đồng nghĩa mật khẩu sai |
| `500`/`502`/`503`/`504` | Body/headers tùy origin/gateway | Có thể là lỗi hạ tầng, không tự suy thành sai credential |

Một `401` không có `WWW-Authenticate` là dấu hiệu server/proxy xử lý authentication chưa đúng ngữ nghĩa HTTP. Trường `WWW-Authenticate` có thể xuất hiện trên các response khác khi scheme thích hợp, nhưng nó **không biến một 403 thành 401**.

### 10.1. Response lỗi có thể dùng Problem Details

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/invalid-token",
  "title": "Authentication failed",
  "status": 401,
  "requestId": "req-72ac"
}
```

`application/problem+json` (RFC 9457) mô tả vấn đề dưới dạng JSON, nhưng **không thay thế WWW-Authenticate**. Các member `type`, `title`, `status` thuộc cấu trúc Problem Details; `requestId` trong ví dụ là **extension theo contract**, không phải một trường chuẩn bắt buộc.

Nếu API gateway trả HTML thay vì Problem Details khi chặn request, client vẫn phải xử lý **status HTTP thực nhận** và `Content-Type` thực nhận, không cố parse mọi `401`/`403` thành JSON.

## 11. Bảo vệ Authorization khi đi qua mạng, redirect và cache

Credentials là dữ liệu có giá trị bảo mật. **Một token hợp lệ bị rò rỉ có thể được sử dụng bởi bên khác**, nên việc đóng gói header đúng cú pháp chưa đủ để làm hệ thống an toàn.

### 11.1. Sử dụng HTTPS/TLS

Client nên gửi credentials qua TLS được xác minh đúng. HTTP Basic truyền dữ liệu Base64 có thể khôi phục user-id/password; Bearer token cũng dễ bị lạm dụng nếu bị quan sát hoặc đánh cắp.

Cần:

- Xác minh chứng chỉ và hostname của server, không bỏ qua TLS validation để “chạy được”.
- Không đưa tokens/password vào URL query string hoặc logs.
- Hạn chế thời hạn, scope và audience của access token; có cơ chế thu hồi/rotation thích hợp.
- Không giữ credentials trong bộ nhớ/clipboard lâu hơn cần thiết nếu môi trường có thể tránh được.
- Không ghi các trường nhạy cảm như `Authorization`, `Cookie`, `Proxy-Authorization` trong access log, log exception, trace hoặc thông báo công khai.

TLS bảo vệ dữ liệu trên một chặng kết nối; nếu có gateway chấm dứt TLS rồi chuyển tiếp request sang backend, **chặng mới vẫn cần trust boundary và transport an toàn**.

### 11.2. Redirect: không chuyển token sang origin khác một cách vô thức

Client gửi:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

```

Server/proxy trả:

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

Request tiếp theo tới `https://other.example.test` là một request **khác origin**. Client không được tự thêm cùng Bearer token vào đó chỉ vì nó được lấy từ request ban đầu.

Một số HTTP library có chính sách **loại bỏ Authorization khi đổi origin**, nhưng hành vi cụ thể phụ thuộc nền tảng và cấu hình. **Không tự giả định** mọi thư viện hoặc mọi chuỗi redirect đều bảo vệ token đúng như kỳ vọng.

Kiểm tra:

1. Scheme: không hạ cấp HTTPS thành HTTP khi mang dữ liệu nhạy cảm.
2. Host/port: đích redirect có nằm trong tập được phép không?
3. Method: `301`/`302`, `303`, `307`/`308` có quy tắc khác nhau về việc giữ hoặc đổi method.
4. Credentials: header `Authorization`, cookie và proxy credentials có được xử lý theo phạm vi đúng không?
5. Redirect loop/hops: giới hạn số lần follow và thời gian tổng.

Đối với SDK/API có thao tác ghi nhạy cảm, có thể **tắt tự động redirect** và xử lý từng Location theo chính sách rõ ràng.

### 11.3. Cache và requests có Authorization

Một response riêng tư:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Accept
Connection: close

{"orderId":812,"customer":"alice"}
```

Ở đây `no-store` yêu cầu cache không lưu phản hồi theo HTTP caching rules; `private` cũng chỉ ra response không dành cho shared cache. Đây là ví dụ bảo vệ dữ liệu riêng, không phải directive bắt buộc cho mọi API.

Theo RFC 9111, một **shared cache** không được sử dụng phản hồi đã lưu của một request chứa `Authorization` để trả lời request khác trừ khi đáp ứng những chỉ dẫn/điều kiện cho phép được quy định (chẳng hạn `public`, `s-maxage` hoặc `must-revalidate` trong ngữ cảnh phù hợp). Đừng tự cấu hình CDN để bỏ qua điều kiện đó.

**Không dùng `Vary: Authorization` như một lời hứa tự động rằng cache đã an toàn.** Việc có thể lưu/phục vụ dữ liệu còn phụ thuộc cache directives, định danh người dùng, cookie, token, vòng đời credential và chính sách ứng dụng.

### 11.4. Cache revalidation cũng cần giữ quy tắc quyền

`GET` kèm `Authorization` và `If-None-Match` có thể dùng để tái xác thực representation đã cache. Nhưng `304 Not Modified` **không phải bằng chứng người gọi được phép xem mọi bản cache**.

Nếu quyền bị thu hồi hoặc người dùng đổi tenant, cache và origin phải áp dụng các quy tắc authorization/caching thích hợp; không lấy `ETag` để bỏ qua kiểm tra quyền. Tương tự, một `200 OK` từ cache được cấu hình sai có thể làm rò dữ liệu dù origin đã triển khai authentication chính xác.

### 11.5. HTTP/1.1, HTTP/2 và HTTP/3

Tên và giá trị Authorization có cùng ngữ nghĩa ở các phiên bản:

| Khía cạnh | HTTP/1.1 | HTTP/2 / HTTP/3 |
|---|---|---|
| Nơi đặt request credential | Header field `Authorization` | Header field `authorization` được truyền qua header block |
| Status HTTP | Status line, ví dụ `HTTP/1.1 401 Unauthorized` | Pseudo-header `:status`, ví dụ `401` |
| Challenge | `WWW-Authenticate` | Cùng ngữ nghĩa header |
| Kết nối | Có thể tái sử dụng TCP/TLS giữa requests | Nhiều stream trên cùng kết nối HTTP/2 hoặc QUIC HTTP/3 |
| An toàn credential | Phụ thuộc TLS và trust boundary | Vẫn phụ thuộc TLS, triển khai header compression/logging và trust boundary |

HTTP/2/3 **không khiến Authorization trở thành an toàn nếu token bị log hoặc chuyển sai origin**. Với hệ thống dùng header compression, thư viện và proxy cần xử lý trường nhạy cảm đúng cách, tránh rò dữ liệu qua logging/indexing hoặc cấu hình sai.

## 12. Trình duyệt: Authorization, Cookie và CORS là ba khái niệm khác nhau

Trong JavaScript, client có thể **tự đặt** Authorization header cho request API:

```javascript
async function loadOrder(orderId, accessToken) {
  const response = await fetch(
    "/v1/orders/" + encodeURIComponent(orderId),
    {
      headers: {
        "Accept": "application/json, application/problem+json",
        "Authorization": "Bearer " + accessToken
      },
      redirect: "manual"
    }
  );

  if (response.status === 401) {
    // Thực hiện luồng authentication được phép; không tự retry vô hạn.
    throw new Error("Cần xác thực hợp lệ");
  }
  if (response.status === 403) {
    throw new Error("Không được phép thực hiện thao tác này");
  }
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }
  return await response.json();
}
```

Đây là minh họa HTTP client, không phải lời khuyên lưu access token ở localStorage hay JavaScript có quyền truy cập rộng. Thiết kế browser app cần quyết định **cách lưu token, thời hạn, chống XSS, refresh và loại frontend** trước khi triển khai.

### 12.1. CORS preflight liên quan đến Authorization header

Với cross-origin `fetch` gửi `Authorization`, trình duyệt thường gửi **CORS preflight** bằng `OPTIONS` do Authorization không phải request header nằm trong tập CORS-safelisted.

```http
OPTIONS /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

Server/gateway có thể đáp ứng bằng policy CORS phù hợp:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Vary: Origin

```

**Preflight không đồng nghĩa request GET đã được xác thực.** Nó chỉ là bước trình duyệt hỏi chính sách cross-origin; request thực với credential vẫn phải trải qua authentication và authorization ở server. Preflight thường không mang credential của request chính.

CORS cũng **không chặn được cURL hoặc những client không phải trình duyệt** gửi request; nó không thay thế cơ chế authorization.

### 12.2. Cookies tự động gửi không giống Bearer được đặt chủ động

Khi dùng cookie-based session, trình duyệt có thể tự gửi cookie theo domain/path/SameSite/credentials mode phù hợp. Vì vậy endpoint ghi cần xem nguy cơ **CSRF**, dùng token/Origin check và cấu hình cookie phù hợp.

Ngược lại, header `Authorization: Bearer ...` thường được ứng dụng đặt chủ động trong request. **Không được** từ đó kết luận XSS vô hại hoặc có thể bỏ tất cả CSRF controls: an toàn phụ thuộc toàn bộ kiến trúc, cách lưu/token endpoint và các bề mặt tấn công khác.

## 13. Thực hành Java 11+: chọn đúng scheme, đọc status/challenge

Ví dụ này dùng **Bearer access token** được cung cấp từ biến môi trường `ACCESS_TOKEN` cho endpoint giả định. Mã **không in credential**, **không tự follow redirect** và chỉ kiểm tra status/headers; `BodyHandlers.discarding()` sẽ tiêu thụ content nhưng không giữ body.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;

public class InspectAuthorizationScheme {
    public static void main(String[] args) {
        String token = System.getenv("ACCESS_TOKEN");
        if (token == null || token.isBlank()) {
            System.err.println("Chưa có ACCESS_TOKEN của môi trường thử nghiệm.");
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
                System.out.println("Challenges: " + challenges);
                System.out.println("Cần kiểm tra authentication/token.");
            } else if (status == 403) {
                System.out.println("Bị từ chối quyền đối với request này.");
            } else if (status >= 300 && status < 400) {
                System.out.println("Có thể là redirect/cache; kiểm tra "
                        + "status và Location trước request tiếp theo.");
            } else if (status >= 200 && status < 300) {
                System.out.println("Request thành công ở cấp HTTP.");
            } else {
                System.out.println("Xử lý response theo HTTP/API contract.");
            }
        } catch (IOException e) {
            System.err.println("Lỗi mạng/đọc response: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("HTTP request bị ngắt.");
        }
    }
}
```

Các điểm học:

1. HTTP client gửi **header Authorization với scheme Bearer**; nó không mặc nhiên biết token hợp lệ.
2. `HttpClient.send()` không tự báo exception chỉ vì server trả `401` hoặc `403`.
3. `WWW-Authenticate` thuộc response và có thể chứa **nhiều giá trị**. Muốn chọn challenge và tạo credential tự động cần parser/implementation theo từng scheme, không tự tách mù.
4. `BodyHandlers.discarding()` tiêu thụ body rồi bỏ qua; thích hợp với phản hồi nhỏ khi chỉ cần status/header, không phải lựa chọn cho stream vô hạn.
5. `Redirect.NEVER` giúp thấy status ban đầu và không tự chuyển Authorization đến Location chưa xét an toàn.

### 13.1. Tạo Basic credential khi endpoint thực sự hỗ trợ Basic

Đối với dữ liệu ASCII trong ví dụ:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public class BasicHeaderExample {
    public static void main(String[] args) {
        String user = "demo";
        String password = "pass123";  // Chỉ minh họa, không hard-code secret thật.

        byte[] bytes = (user + ":" + password)
                .getBytes(StandardCharsets.US_ASCII);
        String credential = Base64.getEncoder().encodeToString(bytes);
        String authorization = "Basic " + credential;

        System.out.println(authorization);
        // Basic ZGVtbzpwYXNzMTIz
        // Trong production: không log header chứa thông tin đăng nhập.
    }
}
```

Trong ứng dụng thật, không đưa password vào source code hoặc log. Tùy challenge `charset` và ký tự thực tế, chọn encoding đúng theo RFC 7617. Không dùng Base64 để *lưu trữ* mật khẩu.

### 13.2. Khi dùng Basic hoặc Digest, có thể cần Authenticator của client

Một số HTTP client có cơ chế challenge handling riêng (ví dụ cấu hình `Authenticator`) cho những scheme được hỗ trợ. Khi dùng cơ chế đó, phải hiểu **scheme nào thư viện hỗ trợ, khi nào gửi credential, phạm vi proxy/origin, số lần thử và chính sách redirect**. Không thêm một header Authorization thủ công rồi đồng thời cấu hình một authenticator khác nếu chưa hiểu cách chúng tương tác.

Không tự triển khai tính Digest response nếu đã có thư viện phù hợp và được bảo trì.

## 14. Thực hành cURL: quan sát scheme và challenge

Các URL dưới đây là endpoint giả định. Lệnh dành cho shell Unix; **không sử dụng credential thật trong command được ghi lại hoặc chia sẻ công khai**.

```bash
# Không gửi credential: xem HTTP status và WWW-Authenticate.
curl --http1.1 -i https://api.example.test/v1/orders/812

# Gửi Bearer token từ biến môi trường đã có trong môi trường thử nghiệm.
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812

# Basic: curl có thể hỏi mật khẩu khi chỉ cung cấp username.
# Không đưa password thật thẳng vào lịch sử shell.
curl --http1.1 -i --basic --user demo \
  https://api.example.test/v1/reports/weekly

# Yêu cầu một hành động có thể đòi scope khác.
curl --http1.1 -i -X PATCH \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{"note":"Giao buổi chiều"}' \
  https://api.example.test/v1/orders/812

# Không follow redirect: kiểm tra Location trước khi gửi token sang URL mới.
curl --http1.1 -i https://api.example.test/old-path
```

Đọc kết quả theo thứ tự:

1. Xác định **status** thực nhận và request method.
2. Nếu `401`, xem `WWW-Authenticate` để biết những scheme/challenge được công bố.
3. Nếu `407`, xem `Proxy-Authenticate` và kiểm tra proxy thay vì mặc định origin yêu cầu token.
4. Nếu `403`, xem policy/scope; không tự refresh và retry cùng request vô hạn.
5. Nếu `3xx`, xem Location và chính sách bảo vệ credentials ở hop tiếp theo.
6. Nếu lỗi mạng trước headers, **có thể chưa có HTTP status**; phân biệt DNS/TLS/timeout với 401/403.

**Cảnh báo logging:** cURL `-v` hoặc trace chi tiết có thể ghi header Authorization/Cookie. Chỉ dùng khi thực sự cần và làm sạch dữ liệu trước khi chia sẻ log. Trên Windows PowerShell, cú pháp biến môi trường và xuống dòng khác shell Unix, ví dụ dùng `$env:ACCESS_TOKEN` thay vì `$ACCESS_TOKEN`.

## 15. Những lỗi triển khai dễ gặp

| Lỗi | Vì sao sai hoặc nguy hiểm? | Cách xử lý |
|---|---|---|
| Cứ thấy trường Authorization là cho phép request | Tồn tại header không chứng minh credential hợp lệ | Parse, verify, rồi authorize |
| Mọi Authorization value đều là JWT | Basic/Digest/opaque Bearer có cấu trúc khác | Dispatch theo auth-scheme |
| Giải Base64 Basic và coi là đã xác thực | Decode không kiểm tra mật khẩu | Kiểm tra credential bằng hệ thống identity |
| Tin claims của JWT chưa xác minh | Dữ liệu có thể giả mạo hoặc sai audience | Kiểm tra signature/issuer/audience/expiry |
| So sánh scheme phân biệt chữ hoa/thường | HTTP auth-scheme không phân biệt case | Parse case-insensitive cho tên scheme |
| Hạ chữ thường toàn bộ Bearer token | Làm hỏng credential và có thể tạo bug | Giữ nguyên giá trị token |
| Gửi đồng thời nhiều Authorization fields | Mơ hồ khi parser/proxy ghép header | Chọn một scheme hợp lệ theo contract |
| Tách mọi dấu phẩy của WWW-Authenticate | Auth-params cũng dùng dấu phẩy | Dùng parser theo HTTP authentication |
| Xem realm là role hoặc permission | Realm là phần của protection space | Quyền cần policy riêng |
| Dùng 401 cho mọi trường hợp thiếu quyền | 401 liên quan challenge, 403 khác | Phân biệt authentication và authorization |
| Thiếu WWW-Authenticate trong 401 | Không đúng HTTP authentication framework | Phát challenge phù hợp |
| Trả 200 kèm {"error":"invalid_token"} | Làm sai ngữ nghĩa HTTP, giám sát và client | Dùng status lỗi phù hợp |
| Dùng Proxy-Authorization thay Authorization | Credential tới sai bên nhận | Phân biệt proxy và origin |
| Auto-follow redirect mang credential đến host khác | Rủi ro lộ token | Giới hạn origin, scheme, redirect hops |
| Dùng CORS như kiểm soát quyền duy nhất | Client ngoài browser vẫn gửi được request | Kiểm tra quyền ở server |
| Cho shared cache dùng dữ liệu cá nhân | Rò rỉ representation giữa người dùng | Áp dụng cache directives/key hợp lệ |
| Ghi Authorization vào log hoặc exception | Lộ password/token | Redact sensitive headers |
| Retry mãi cùng token sai | Tăng tải mà không sửa vấn đề | Xử lý challenge và luồng cấp credential |

## 16. Bài tập phân tích cấu trúc và hành động tiếp theo

### A — Nhận biết scheme

```http
Authorization: Basic ZGVtbzpwYXNzMTIz
```

Hỏi: scheme là gì? Phần Base64 biểu diễn dữ liệu nào? Đã xác thực thành công chỉ vì decode được chưa?

### B — Token sai hoặc hết hạn

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Length: 0

```

Hỏi: đây là request hay response header? Client nên coi là lỗi authentication hay thiếu quyền trên một order cụ thể?

### C — Token hợp lệ, thiếu phạm vi

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Content-Length: 0

```

Hỏi: vì sao không thể chỉ gửi lại cùng token nhiều lần?

### D — Chọn cơ chế từ hai challenges

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="legacy"
WWW-Authenticate: Bearer realm="api"
Content-Length: 0

```

Hỏi: client có cần gửi đồng thời Basic và Bearer không? Có thể parse hai challenge chỉ bằng cách tìm dấu phẩy không?

### E — Digest và nhiều auth-params

```http
Authorization: Digest username="demo", realm="reports", nonce="<N>", uri="/v1/reports/weekly", response="<R>", qop=auth, nc=00000001, cnonce="<C>"
```

Hỏi: vì sao không được xem phần sau `Digest` là một bearer token?

### F — Proxy yêu cầu credential

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office-proxy"
Content-Length: 0

```

Hỏi: client cần phân biệt những headers nào với `401` do origin phát?

### G — Bản ghi ngoài tenant

```text
Alice có Bearer token hợp lệ và scope orders:read.
GET /v1/orders/812 thuộc Alice -> 200.
GET /v1/orders/813 thuộc Bob ở tenant khác -> API cũng trả 200 cùng dữ liệu Bob.
```

Hỏi: lỗi nằm ở phần parse token hay phần kiểm tra quyền? Cần kiểm tra bổ sung điều gì?

### H — Header Authorization trong cross-origin fetch

```text
Frontend tại https://app.example.test gửi GET có Authorization
đến https://api.example.test.
Browser gửi OPTIONS preflight trước GET.
```

Hỏi: preflight chứng minh user đã đăng nhập chưa? API có thể bỏ object-level authorization nếu preflight thành công không?

**Đáp án và giải thích:**

1. **A:** Scheme là Basic. Phần Base64 biểu diễn chuỗi `demo:pass123`. Decode chỉ đọc lại dữ liệu; server vẫn cần xác thực credential và kiểm tra quyền.
2. **B:** `WWW-Authenticate` là **response header** trên `401`. Với Bearer `invalid_token`, đây là vấn đề credential không hợp lệ; chưa chứng minh quyền trên object đã được đánh giá.
3. **C:** `403`/`insufficient_scope` chỉ quyền token không đủ theo contract. Retry cùng token không tạo quyền mới; cần luồng cấp quyền hợp lệ hoặc thông báo từ chối.
4. **D:** Không. Server đưa ra các lựa chọn challenge; client chọn scheme phù hợp. Auth-params có thể chứa dấu phẩy, nên parser phải hiểu cú pháp.
5. **E:** Digest mang **nhiều auth-params** và cần quy tắc challenge/response riêng; không dùng Bearer token parser.
6. **F:** `407` dùng `Proxy-Authenticate` và `Proxy-Authorization` cho proxy; `401` dùng `WWW-Authenticate` và `Authorization` cho tài nguyên đích.
7. **G:** Token có thể đã được xác minh đúng, nhưng **object-level authorization/BOLA** bị bỏ qua. Kiểm tra owner, tenant, permission, action và policy trên resource cụ thể.
8. **H:** Không. CORS preflight chỉ hỏi cross-origin policy; GET thực vẫn phải xác thực và phân quyền ở server. CORS không thay thế authentication.

## 17. Checklist thiết kế và kiểm tra Authorization

1. **Đọc request method và URL** để hiểu action, target resource và protection space.
2. **Xác định cơ chế xác thực của endpoint:** Basic, Bearer, Digest, cookie/mTLS hoặc phương án khác theo contract.
3. **Nếu dùng Authorization, parse theo scheme:** không áp một decoder duy nhất lên mọi credentials.
4. **Phân biệt header name và field value:** tên header/scheme không phân biệt case; token và tham số theo quy tắc scheme.
5. **Phân biệt WWW-Authenticate với Authorization:** challenge ở response, credentials ở request.
6. **Xác thực trước khi phân quyền:** verify token/password/challenge response, thiết lập principal đáng tin.
7. **Phân quyền theo action + resource + tenant + context:** token/scope hợp lệ chưa đủ.
8. **Trả status đúng:** `401` kèm challenge, `403` khi từ chối, `404` khi che giấu, `407` cho proxy.
9. **Không coi mã lỗi body thay status HTTP:** đọc status thực nhận và Content-Type trước khi parse JSON/Problem Details.
10. **Giữ an toàn credentials:** HTTPS/TLS, secret management, redaction, giới hạn token, không đưa vào URL.
11. **Kiểm tra redirect:** Location khác origin hoặc scheme không được phép thì không phát lại credential mù quáng.
12. **Kiểm soát caching:** tránh dùng shared cache sai cho dữ liệu Authorization/cookie, xem Cache-Control và Vary.
13. **Đánh giá browser behavior:** CORS preflight, cookies, CSRF, token storage và chính sách frontend.
14. **Phân biệt chặng proxy:** `Proxy-Authorization`/`Proxy-Authenticate` không giống `Authorization`/`WWW-Authenticate`.
15. **Kiểm tra khác biệt HTTP version:** HTTP/1.1/2/3 có cùng semantics Authorization nhưng khác cách truyền headers/status.
16. **Thử nghiệm tình huống lỗi:** không token, token sai/hết hạn, scheme không hỗ trợ, thiếu scope, khác tenant, redirect, gateway và lỗi mạng.

**Kết luận:** `Authorization` là một **request header chứa credentials theo authentication scheme**, không phải một “trường token chung” và cũng không tự chứng minh người gọi được phép truy cập. Basic, Bearer và Digest có cấu trúc/thuật toán khác nhau; `WWW-Authenticate` cho client biết challenge, còn `Proxy-Authorization` phục vụ proxy. Đọc đúng **scheme + credential + status HTTP + challenge**, rồi thực thi **authorization ở cấp tài nguyên**, sẽ giúp hệ thống client–server vừa đúng ngữ nghĩa HTTP vừa an toàn trước lỗi phân quyền, redirect, cache và rò rỉ token.
