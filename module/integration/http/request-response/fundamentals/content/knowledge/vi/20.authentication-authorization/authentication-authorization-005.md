# 401, WWW-Authenticate và thách thức xác thực

Client gửi yêu cầu đọc một tài nguyên được bảo vệ và nhận:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

Đây không chỉ là lời báo “truy cập bị lỗi”. **`401 Unauthorized`** cho biết request **chưa có thông tin xác thực hợp lệ** cho tài nguyên được yêu cầu. Header response **`WWW-Authenticate`** chứa một *authentication challenge* — lời thách thức cho biết client có thể sử dụng **cơ chế xác thực** nào để gửi credentials ở lần yêu cầu tiếp theo.

Tuy tên gọi `Unauthorized` có vẻ như nói về *quyền truy cập*, HTTP phân biệt rõ:

- **Authentication (xác thực):** client có chứng minh được một danh tính/chủ thể bằng credentials mà tài nguyên chấp nhận không?
- **Authorization (phân quyền):** chủ thể đã được xác thực **có được phép** thực hiện method này trên URI, object và tenant cụ thể không?

Một client chưa gửi access token có thể nhận `401`; một client có token hợp lệ nhưng không được sửa đơn hàng có thể nhận **`403 Forbidden`**. Không được gộp mọi lỗi xác thực, phân quyền, route, cache và kết nối thành một mã trạng thái chung.

Bài học thuộc chương **Xác thực và phân quyền** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Mục tiêu là hiểu trọn hành trình HTTP request–response từ URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành đọc thách thức xác thực, phân biệt cache/redirect/content negotiation, xử lý client và nhận biết các lỗi truyền tải qua gateway.

**Phạm vi chính:** ngữ nghĩa `401`, cấu trúc `WWW-Authenticate`, cách client đáp ứng challenge bằng `Authorization`, các trường hợp Basic/Bearer/Digest, mối quan hệ với `403`/`407` và các lưu ý bảo mật.

Các hostname thuộc miền `example.test`, mã tài nguyên, token và credentials minh họa trong bài **không phải hệ thống hoặc bí mật có thật**.

## 1. 401 là một phản hồi HTTP có ngữ nghĩa cụ thể

**HTTP 401 Unauthorized** thuộc nhóm **4xx Client Error**. Theo HTTP semantics (RFC 9110), nó chỉ ra rằng request **chưa được áp dụng vì thiếu thông tin xác thực hợp lệ đối với tài nguyên đích**.

Điểm cốt lõi của framework HTTP authentication: **server tạo response 401 phải gửi ít nhất một challenge trong trường `WWW-Authenticate` áp dụng cho tài nguyên đích**.

### 1.1. Một request ban đầu không có credentials

```http
GET /v1/profile HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="members", charset="UTF-8"
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401
}
```

Đọc theo thứ tự:

1. `GET /v1/profile` yêu cầu representation của hồ sơ.
2. Server yêu cầu xác thực nhưng không thấy credentials thích hợp.
3. Server gửi **`401`**, không phải `200 OK` với JSON lỗi.
4. `WWW-Authenticate: Basic ...` thông báo cơ chế Basic và phạm vi bảo vệ (*realm*).
5. `Content-Type: application/problem+json` mô tả **body lỗi**, không thay thế challenge.
6. Client phải quyết định có thể thu thập credential và gửi **request khác** hay không; không phải response 401 tự động cấp quyền.

Trong ví dụ, `Cache-Control: no-store` là **chính sách lựa chọn của API** để hạn chế lưu phản hồi nhạy cảm; không phải mọi response 401 bắt buộc phải dùng directive này.

### 1.2. 401 không khẳng định password sai

Một response 401 có thể xảy ra do:

- Request **không có `Authorization`** dù API yêu cầu cơ chế HTTP authentication.
- Credentials sai hoặc không được chấp nhận.
- Access token đã hết hạn hoặc bị thu hồi.
- Token có issuer, audience, mục đích sử dụng hoặc chữ ký không hợp lệ.
- Client đưa một scheme không được endpoint hỗ trợ.
- Proxy/gateway đã từ chối credential trước khi request tới ứng dụng.

Do đó, không suy ra “người dùng nhập sai mật khẩu” khi chưa xác định **có credential nào đã được gửi và ai tạo response**.

### 1.3. 401 không tự mở luồng đăng nhập

`401` và challenge giúp HTTP client **biết cơ chế xác thực cần dùng**. Chúng không tự tạo username/password, access token hay phiên đăng nhập. Các hành động có thể xảy ra sau đó tùy client:

- Trình duyệt có thể hiện hộp thoại HTTP Basic nếu chính sách browser cho phép.
- SDK đã có access token có thể xin token mới qua flow được phép, rồi gửi request mới.
- Client ứng dụng có thể hiển thị trạng thái “cần đăng nhập” mà không retry.
- Một service-to-service client có thể ghi nhận lỗi cấu hình identity và dừng request.

**Không phải mọi request 401 đều cần retry**. Retry cần có credential mới/hợp lệ và phải tôn trọng giới hạn số lần cùng chính sách tác dụng phụ.

## 2. WWW-Authenticate là response header chứa challenge

`WWW-Authenticate` là trường HTTP **response**, không phải request header client dùng để gửi token. Nó gồm **một hoặc nhiều challenges** theo HTTP authentication framework.

```text
Client --> Server:
    GET /resource
    [có thể có Authorization: <scheme> <credentials>]

Server --> Client:
    HTTP status: 401
    WWW-Authenticate: <scheme> <challenge-parameters>
    [có thể có Content-Type + response body]
```

### 2.1. Cú pháp tổng quát theo HTTP authentication framework

Một bản rút gọn của cú pháp ABNF trong RFC 9110:

```abnf
WWW-Authenticate = #challenge
challenge        = auth-scheme [ 1*SP ( token68 / #auth-param ) ]
Authorization    = credentials
credentials      = auth-scheme [ 1*SP ( token68 / #auth-param ) ]
```

Giải thích các khái niệm:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| **auth-scheme** | Tên cơ chế xác thực | `Basic`, `Bearer`, `Digest` |
| **token68** | Cách biểu diễn một chuỗi ký tự credentials/challenge theo grammar | Base64 credential của Basic |
| **auth-param** | Tham số dạng tên/giá trị, có thể là token hoặc quoted string | `realm="orders"`, `error="invalid_token"` |
| **challenge** | Đề nghị xác thực gắn với scheme và tham số của nó | `Bearer realm="orders"` |
| **credentials** | Dữ liệu client trình bày theo scheme | `Bearer <ACCESS_TOKEN>` |
| **#challenge** | Một danh sách từ một hoặc nhiều challenge theo cú pháp HTTP list | Nhiều lựa chọn Basic/Bearer |

Điều quan trọng là phần sau auth-scheme **không có cùng ý nghĩa cho mọi scheme**. `Basic` dùng credential biểu diễn `user-id:password`; `Bearer` dùng access token; `Digest` dùng challenge và các tham số riêng để tính đáp ứng.

Tên **authentication scheme không phân biệt hoa/thường** theo HTTP framework; tên các HTTP headers cũng không phân biệt hoa/thường. Tuy nhiên, **giá trị token/credential phải được giữ chính xác** theo contract; không tùy tiện đổi hoa/thường, bỏ dấu hoặc cắt chuỗi.

### 2.2. Realm là gì?

Ví dụ:

```http
WWW-Authenticate: Basic realm="reports"
```

`realm` là tham số giúp xác định **protection space** — phạm vi bảo vệ trong đó user agent có thể áp dụng thông tin xác thực theo cơ chế tương ứng.

Phân biệt rõ:

- `realm="reports"` **không phải role** `REPORT_ADMIN`.
- `realm="reports"` **không cấp permission** `reports:read`.
- Cùng realm không có nghĩa một client được phép gửi cùng credential tới mọi hostname.
- Realm là thành phần của cơ chế thách thức HTTP, **không thay thế phân quyền trên từng resource**.

Với một application token, quyền còn phụ thuộc scope, audience, issuer, subject, tenant và chính sách của resource server; realm không chứa hết các điều đó.

### 2.3. Challenge có thể được gửi trước khi client biết phải xác thực thế nào

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as Protected Origin
    C->>S: GET /v1/reports/42, không có credentials
    S-->>C: 401 + WWW-Authenticate: Basic realm="reports"
    Note over C: Chọn cơ chế được hỗ trợ và chuẩn bị credentials
    C->>S: GET /v1/reports/42 + Authorization: Basic ...
    Note over S: Xác minh credential và quyền trên report 42
    S-->>C: 200, 403, 404 hoặc response phù hợp
```

Mỗi mũi tên request là một **HTTP request độc lập**. Lượt thứ hai không phải sự tiếp diễn body của response 401; client phải xử lý/giải phóng response đầu tiên trước khi dùng tiếp connection/stream theo hợp đồng thư viện.

### 2.4. Có thể gửi Authorization ngay lượt đầu không?

Có. Một client đã biết contract API và có access token dành cho API đó có thể gửi chủ động:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

```

Điều này không trái HTTP authentication framework. Server sẽ kiểm tra credential; nếu sai/hết hạn, nó có thể trả `401` kèm challenge phù hợp. Client không bắt buộc “đợi 401” trước mỗi lần gọi.

Nhưng **chủ động gửi credential** đòi hỏi chọn đúng **scheme, origin, audience, đường truyền TLS và resource**, tránh gửi nhầm bí mật tới dịch vụ khác.

## 3. Nhiều challenges: client được chọn, không gửi tất cả

Một protected resource có thể hỗ trợ nhiều schemes:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="legacy"
WWW-Authenticate: Bearer realm="api"
Cache-Control: no-store
Content-Length: 0

```

Một implementation khác có thể biểu diễn cùng ý tưởng bằng **danh sách challenges** trong trường header theo cú pháp HTTP. Client được chọn một cơ chế nó hỗ trợ và được phép dùng, theo chính sách bảo mật của ứng dụng.

### 3.1. Không hiểu dấu phẩy theo cách đơn giản

Phần khó của grammar:

```http
WWW-Authenticate: Bearer realm="orders", error="invalid_token", error_description="Token expired"
```

Các dấu phẩy trong ví dụ **phân tách auth-params của một challenge Bearer**, không phải ba challenge khác nhau. Trong một số cú pháp, dấu phẩy cũng xuất hiện giữa các challenges. Quoted-string có thể chứa ký tự và escaping theo quy tắc HTTP.

Vì vậy **không dùng `split(",")` để tách mọi challenge/param**. Dùng parser HTTP authentication hỗ trợ đúng cú pháp hoặc thư viện của scheme, nhất là khi xử lý nhiều challenges.

### 3.2. Scheme không được hỗ trợ

Server có thể đưa challenge của một scheme client không hỗ trợ. Client có thể:

1. Chọn challenge khác được hỗ trợ và phù hợp chính sách.
2. Yêu cầu người dùng/cấu hình cung cấp cơ chế tương ứng.
3. Báo một lỗi xác thực có thể hiểu được.

Nó **không** được tự đổi token Bearer thành Basic credentials hoặc gửi password vào header tùy ý để thử vận may. Nếu server chỉ hỗ trợ một scheme yếu không phù hợp security policy, client có thể từ chối thay vì hạ mức bảo mật.

### 3.3. Không tạo nhiều Authorization headers mâu thuẫn

Một request thông thường nên mang **một bộ credentials theo cơ chế được lựa chọn**:

```http
Authorization: Bearer <ACCESS_TOKEN>
```

Không tự gửi hai dòng `Authorization` cho Basic và Bearer trong cùng request rồi trông chờ server chọn đúng. `Authorization` không phải list field để ghép credentials tùy tiện; request trùng/mơ hồ phải được server xử lý an toàn.

### 3.4. WWW-Authenticate có xuất hiện ngoài 401 không?

Có thể có. HTTP cho phép gửi `WWW-Authenticate` trong response khác nếu thích hợp để báo rằng việc cung cấp credentials có thể ảnh hưởng đến response tương lai; ví dụ scheme Bearer có thể dùng `WWW-Authenticate` cùng `403` và `insufficient_scope`.

Tuy nhiên, **401 là trường hợp bắt buộc có challenge**. Đừng coi “có WWW-Authenticate” đồng nghĩa status chắc chắn là 401; phải đọc **status thực nhận trước**, rồi diễn giải challenge trong ngữ cảnh.

## 4. Basic challenge: yêu cầu user-id và password

**HTTP Basic** được mô tả trong RFC 7617. Server có thể thách thức:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="reports", charset="UTF-8"
Content-Length: 0

```

Client hỗ trợ Basic sẽ ghép `user-id:password`, chuyển thành dãy byte theo quy tắc encoding và biểu diễn bằng **Base64**:

```text
user-id       = demo
password      = pass123
user-pass     = demo:pass123
Base64        = ZGVtbzpwYXNzMTIz
```

Sau đó gửi:

```http
GET /v1/reports/42 HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpwYXNzMTIz

```

**Base64 không mã hóa bí mật.** Bất kỳ ai đọc được header có thể giải ngược `ZGVtbzpwYXNzMTIz` thành `demo:pass123`. Cần **HTTPS/TLS với xác minh hostname/certificate đúng**, không cho phép gửi Basic credential qua HTTP plaintext trong môi trường thật.

### 4.1. Ý nghĩa của charset

Tham số challenge `charset="UTF-8"` trong Basic cho biết server chấp nhận quy tắc encoding UTF-8 theo RFC 7617, bao gồm yêu cầu chuẩn hóa Unicode (NFC) khi áp dụng. Nó **không phải** một tham số thông thường client đính vào giá trị `Authorization: Basic ...`.

Với ví dụ ASCII `demo:pass123`, Base64 dễ đối chiếu. Với username/password có dấu, các bên phải thống nhất encoding theo challenge và quy tắc Basic; không tùy tiện bỏ dấu để chuyển sang ASCII.

### 4.2. Tách dấu hai chấm đúng cách

Trong chuỗi Basic `user-id:password`, dấu `:` đầu tiên tách hai thành phần. User-id không được chứa dấu hai chấm; password có thể có.

```text
user-id = demo
password = p:a:ss
user-pass = demo:p:a:ss

Khi giải mã: user-id = demo, password = p:a:ss
```

Không tách theo **mọi dấu hai chấm** rồi vô tình làm mất một phần password.

### 4.3. Basic hợp lệ chưa bảo đảm được quyền

Ngay cả khi server xác nhận `demo:pass123` hợp lệ, principal đó vẫn có thể **không được phép** truy cập báo cáo 42 vì thiếu permission hoặc khác tenant. Trong tình huống đó `403 Forbidden` hoặc `404` theo chính sách che giấu có thể phù hợp hơn `401`.

## 5. Bearer challenge: token thiếu, không hợp lệ hoặc thiếu phạm vi

**OAuth 2.0 Bearer Token Usage (RFC 6750)** xác định cách dùng Bearer access token để truy cập protected resources và một số thông tin lỗi trong `WWW-Authenticate`.

### 5.1. Không gửi Bearer token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

Resource server thông báo client cần credential theo Bearer scheme. Khi **hoàn toàn không có authentication information**, server thường **không thêm mã lỗi chi tiết** như `invalid_token` vì chưa có token nào để xác minh.

### 5.2. Token sai hoặc hết hạn: invalid_token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/invalid-token",
  "title": "Invalid access token",
  "status": 401
}
```

Giá trị `error="invalid_token"` ở challenge cho biết token đã được gửi nhưng **không được resource server chấp nhận**, ví dụ hết hạn, sai audience/issuer, bị thu hồi hoặc sai định dạng/chữ ký theo contract.

**Không đồng nhất**:

- `WWW-Authenticate`: header mô tả authentication scheme và lỗi Bearer theo RFC 6750.
- `application/problem+json`: body mô tả vấn đề theo RFC 9457.
- `HTTP/1.1 401` hoặc `:status: 401`: status code thực của response.

Client phải dựa vào **status + headers**; không mặc định mọi `401` có body JSON, hoặc mọi gateway đều trả Problem Details.

### 5.3. Token hợp lệ nhưng thiếu scope: insufficient_scope

Client gọi:

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_CHI_CO_ORDERS_READ>
Content-Type: application/json

{"note":"Giao buổi chiều"}
```

API cần permission `orders:write` và có thể trả:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/insufficient-scope",
  "title": "Insufficient permission",
  "status": 403
}
```

Ý nghĩa:

- **`403`:** request bị từ chối quyền, không phải lỗi phải nhập lại password bằng mọi giá.
- **`insufficient_scope`:** theo Bearer scheme, scope token không đủ.
- **`scope="orders:write"`:** mô tả phạm vi quyền cần thiết theo contract, không phải một scope mặc định toàn cầu của HTTP.

Server có thể giới hạn chi tiết được tiết lộ trong challenge để không đưa thông tin permission nhạy cảm cho đối tượng không đáng tin. **Không tự retry cùng token không đủ scope vô hạn**.

### 5.4. Request không đúng cách dùng Bearer: invalid_request

Một request chứa Bearer token theo cấu trúc không hợp lệ hoặc đồng thời đưa credential bằng nhiều phương thức có thể thuộc lỗi `invalid_request`. Với RFC 6750, `400 Bad Request` là status được khuyến nghị cho trường hợp này:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders", error="invalid_request"
Content-Length: 0

```

Đừng dùng `401 invalid_token` để che mọi lỗi parser, hay `403 insufficient_scope` để mô tả token chưa từng được xác minh.

### 5.5. Bearer không đồng nghĩa JWT

Một Bearer access token có thể:

- Là **opaque token**, được tra cứu qua kho trạng thái hoặc introspection.
- Là **JWT access token**, cần xác minh chữ ký/algorithm, issuer, audience, expiry, token purpose và policy.
- Được ràng buộc thêm với bằng chứng sở hữu khóa/chứng chỉ trong một giao thức phù hợp, khi hệ thống có triển khai.

Không decode JWT payload rồi coi claims như `role=admin` là đáng tin nếu chưa verify token. Cũng không dùng **OpenID Connect ID token** thay access token gọi resource API khi audience và mục đích token không phù hợp.

## 6. Digest challenge: minh họa nhiều auth-params

**Digest authentication (RFC 7616)** giúp thấy challenge không phải luôn là một “tên scheme + một token” đơn giản.

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Digest realm="reports", nonce="<SERVER_NONCE>", algorithm=SHA-256, qop="auth"
Cache-Control: no-store
Content-Length: 0

```

Một request đáp ứng có thể mang những tham số theo quy tắc Digest:

```http
GET /v1/reports/42 HTTP/1.1
Host: api.example.test
Authorization: Digest username="demo", realm="reports", nonce="<SERVER_NONCE>", uri="/v1/reports/42", algorithm=SHA-256, response="<CALCULATED_DIGEST>", qop=auth, nc=00000001, cnonce="<CLIENT_NONCE>"

```

Các giá trị đặt giữa `<...>` chỉ là **placeholders**, không phải Digest credential hợp lệ. `response` phải được tính chính xác theo thuật toán, nonce, request và các tham số có liên quan; copy đoạn HTTP không tạo một phiên đăng nhập thật.

**Vì sao học Digest ở đây?** Để thấy `WWW-Authenticate` có thể chứa `realm`, `nonce`, `algorithm` và `qop`; client phải dùng **implementation theo scheme**. Không tự xây một parser cắt mọi dấu phẩy hoặc một hàm “giải Base64 mọi credentials”.

Không coi Digest là lý do để bỏ TLS: hệ thống còn có rủi ro do cấu hình, replay, proxy, logs và dữ liệu ứng dụng. Dùng HTTPS với phương pháp xác thực được hệ thống hỗ trợ và bảo trì.

## 7. Phân biệt 401, 403, 404, 407 và lỗi khác

Một bảng quyết định thực dụng:

| Điều server biết về request | Status gợi ý | Header đặc trưng | Bước tiếp theo thường hợp lý |
|---|---|---|---|
| Endpoint cần xác thực, **thiếu credential** | **`401 Unauthorized`** | **`WWW-Authenticate`** | Lấy credential hợp lệ theo challenge |
| Credential đã gửi nhưng **không hợp lệ** | **`401 Unauthorized`** | Challenge tương ứng; Bearer có thể `invalid_token` | Xem nguyên nhân hợp lệ, không retry vô hạn |
| Credential hợp lệ, **thiếu quyền** cho action | **`403 Forbidden`** | Bearer có thể `insufficient_scope` | Xin quyền theo luồng được phép hoặc dừng |
| Tài nguyên **không tồn tại**, hoặc server cần **che giấu** tài nguyên cấm | **`404 Not Found`** | Không bắt buộc challenge | Không tiết lộ resource ngoài phạm vi |
| **Forward proxy** yêu cầu xác thực với proxy | **`407 Proxy Authentication Required`** | **`Proxy-Authenticate`** | Cấu hình proxy credential, không gửi credential origin |
| Request sai cấu trúc, sai cách dùng Bearer | Có thể **`400 Bad Request`** | Bearer `invalid_request` khi phù hợp | Sửa request/cách truyền credential |
| Request vượt rate limit | **`429 Too Many Requests`** | `Retry-After` nếu có | Chờ/backoff theo policy |
| Gateway không liên lạc upstream đúng cách | **`502`/`504`** | Phụ thuộc gateway | Chẩn đoán chặng upstream, không đoán token sai |
| DNS/TLS/timeout trước response | **Không có HTTP status** | Không có HTTP headers để đọc | Xử lý lỗi transport riêng |

### 7.1. 401 có nghĩa chưa có credential hợp lệ, không phải không sở hữu resource

Một API cần **xác định principal hợp lệ** trước khi cho phép đọc order. Khi client không gửi token, việc trả `401 + WWW-Authenticate` thích hợp hơn việc cố đoán quyền sở hữu order.

Khi principal đã xác thực, policy mới đánh giá:

```text
subject = alice
action  = orders:read
object  = order 812, tenant shop-b
context = token audience/orders-api, trạng thái tài khoản, thời điểm

Kết quả policy: DENY
HTTP response: 403 hoặc 404 nếu cần che giấu
```

**Có credential hợp lệ không có nghĩa có quyền trên mọi object.** Nếu API chỉ kiểm tra Bearer token nhưng bỏ qua owner/tenant, có nguy cơ **Broken Object Level Authorization (BOLA/IDOR)**.

### 7.2. 403 không yêu cầu client xác thực lại bằng mọi giá

Một server **hiểu** request nhưng từ chối cho phép có thể trả `403`. Nếu token hợp lệ nhưng thiếu scope, gửi lại **cùng token** không tạo quyền mới.

Đôi khi server dùng `403` cho một policy không phụ thuộc việc người gọi đã xác thực hay chưa. Vì thế **không có quy tắc tuyệt đối “403 chỉ xuất hiện khi authentication thành công”**. Nhưng đối với một API được bảo vệ theo challenge–response, cách phân biệt thực hành thường là:

- **Thiếu/sai credential → 401.**
- **Credential chấp nhận được nhưng thiếu quyền → 403 hoặc masked 404.**

### 7.3. 404 có thể là chính sách không tiết lộ

Khi một bản ghi ngoài tenant có thể tồn tại, server đôi khi chọn `404 Not Found` để không tiết lộ:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Not Found","status":404}
```

Đây là **hành vi bảo mật có chủ đích**, không phải lý do bỏ qua authorization hoặc trả một bản ghi không thuộc quyền của người gọi. Cần thiết kế thông điệp lỗi và các đường đi phụ nhất quán để hạn chế thông tin bị lộ.

### 7.4. 407 là challenge cho proxy, không cho origin

Forward proxy có thể trả:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Length: 0

```

Phân biệt hai cặp trường:

| Bên cần xác thực | Request credential | Response challenge |
|---|---|---|
| Origin/resource server | `Authorization` | `WWW-Authenticate` |
| Forward proxy | `Proxy-Authorization` | `Proxy-Authenticate` |

`407` do proxy đưa ra không chứng minh API origin đã từ chối người dùng. Không gửi user password/API Bearer token của origin dưới tên `Proxy-Authorization` chỉ để vượt qua 407.

### 7.5. Redirect sang login page không phải lúc nào cũng giống 401

Một website hướng tới **browser navigation** có thể đưa người dùng chưa đăng nhập tới trang login bằng `302 Found`, kèm `Location: /login` theo thiết kế web. Nhưng nếu một API trả `302` đến trang HTML rồi SDK auto-follow, ứng dụng có thể nhận **`200 OK` với HTML login**, dù nó mong JSON.

Khi thiết kế API cho SDK:

- Ưu tiên **status authentication rõ ràng** (thường 401 với challenge khi dùng HTTP authentication).
- Đừng trả `200 OK` với body `{"error":"unauthorized"}` thay cho HTTP 401 chỉ để “dễ parse”.
- Nếu có redirect, client phải biết có đang follow không và **không chuyển credential sang origin không tin cậy**.
- Đọc `Content-Type` của response cuối; đừng mặc định 2xx có nghĩa JSON hợp lệ.

## 8. Challenge và quyền hạn của client: ai phải làm gì?

Một chu trình client bảo mật có thể được tách thành các nhiệm vụ:

```mermaid
flowchart TD
    A["Client nhận HTTP response"] --> B{"Có status HTTP hợp lệ?"}
    B -- "Không" --> T["Xử lý transport/TLS/timeout"]
    B -- "Có" --> C{"HTTP status?"}
    C -- "401" --> D["Đọc WWW-Authenticate"]
    D --> E{"Có scheme hỗ trợ và credential mới hợp lệ?"}
    E -- "Không" --> F["Báo cần authentication / dừng"]
    E -- "Có" --> G["Kiểm tra host/scheme/audience, số lần retry"]
    G --> H["Gửi request mới có Authorization đúng scheme"]
    C -- "403" --> I["Thiếu quyền / policy từ chối; không retry mù"]
    C -- "407" --> J["Xác thực với proxy theo Proxy-Authenticate"]
    C -- "3xx" --> K["Xét Location, method, credential forwarding"]
    C -- "Khác" --> L["Xử lý status/body theo contract"]
```

### 8.1. 401 không “dừng” request đã gửi mà là kết quả của request đó

Nếu client gửi `POST /v1/payments` và nhận response HTTP 401, nó đã nhận một **kết quả HTTP** cho request. Muốn thử lại với credential mới thì phải **phát một request mới**, có thể phát lại method/body nếu endpoint cho phép.

Không bật retry vô hạn. Với request có **tác dụng phụ**, cần kiểm tra contract về tính idempotent và khả năng phát lại body; với timeout/504 sau khi đã gửi request, server có thể đã thực hiện thao tác dù client chưa nhận response.

### 8.2. Có thể tự refresh access token sau 401 không?

Có thể, **nếu hệ thống có luồng cấp token mới hợp lệ** và client được phép dùng luồng đó. Ví dụ OAuth client có refresh token (nếu flow cấp) có thể gọi **authorization server/token endpoint**, không đem refresh token gửi thẳng cho resource API.

Cần giới hạn:

- **Điều kiện retry:** thường chỉ khi có dấu hiệu credential cần thay, không cho mọi 401.
- **Số lần:** tối đa một hoặc số rất nhỏ lần lấy token/kiểm tra lại theo chính sách.
- **Đồng thời:** tránh hàng trăm requests cùng refresh một token, gây “refresh storm”.
- **Đối tượng:** token mới phải có audience/scope phù hợp với resource.
- **Bảo mật:** không log token, không forward sang host khác.
- **Tác dụng phụ:** chỉ replay request khi API contract hỗ trợ và body có thể tái sử dụng an toàn.

Một 401 do gateway tạo có thể dùng HTML/Problem Details khác ứng dụng. Đừng dùng mỗi body text như “Unauthorized” để quyết định refresh; ưu tiên status, challenge và contract.

### 8.3. Các nhánh phải giải phóng response body

Một HTTP response 401 có thể có body JSON, HTML hoặc rỗng. Nếu client dùng streaming body handler, cần **đọc hết hoặc đóng/hủy stream** theo hợp đồng thư viện **trước khi bỏ response hoặc retry**.

Ví dụ lỗi:

```text
response = send(request)
if response.status == 401:
    return refreshAndRetry()    # quên release response body/connection
```

Nếu nhánh 401 xảy ra liên tục, nó có thể làm cạn connection pool dù xử lý authentication đúng. Sử dụng body handler discard phù hợp, bounded read hoặc try-with-resources/close ở mọi nhánh.

## 9. Bảo mật challenge, credentials và protection space

### 9.1. TLS là điều kiện quan trọng

Basic credentials là Base64 có thể giải ngược. Bearer token cũng có thể bị sử dụng bởi bên chiếm hữu. Bởi vậy:

- Chỉ gửi credentials trên **HTTPS/TLS** với kiểm tra certificate/hostname đúng theo chính sách.
- Không tắt TLS verification để “bỏ lỗi certificate”.
- Không ghi `Authorization`, `Proxy-Authorization`, cookie và secrets vào log/CI artifacts/trace công khai.
- Không đưa access token/password vào URL query hoặc fragment để chuyển từ trang này sang trang khác.
- Hạn chế quyền, audience, thời hạn và phạm vi của credentials.

TLS bảo vệ **chặng kết nối đã mã hóa**, không tự bảo vệ logs và downstream nội bộ sau khi TLS terminate ở gateway.

### 9.2. Realm không quyết định phạm vi chia sẻ credential giữa các hosts

Một client từng xác thực tại `https://api.example.test` **không được** gửi cùng credential tới `https://other.example.test` chỉ vì cả hai công bố `realm="orders"`. Phạm vi origin, scheme, protection space, token audience và trust boundary phải được kiểm tra theo auth scheme và thư viện.

Kẻ tấn công có thể tạo một dịch vụ khác cũng trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="orders"
Content-Length: 0

```

Challenge này **không chứng minh** dịch vụ đó được phép nhận credential của API chính. Đừng tự động điền password/token vào mọi challenge giống tên realm.

### 9.3. Không tin identity header người gọi tự khai

Một reverse proxy hoặc API gateway có thể xác thực token và gắn metadata nội bộ như `X-Authenticated-User`. Nhưng nếu client tự gửi:

```http
X-Authenticated-User: admin
```

thì đó **không phải bằng chứng authentication**. Gateway phải loại bỏ/ghi đè giá trị tự khai, origin chỉ tin headers từ kết nối/tầng trung gian được bảo vệ; cả gateway và origin phải áp dụng quyền ở mức cần thiết.

### 9.4. Hạn chế thông tin lỗi nhạy cảm

Response lỗi không nên mô tả:

```json
{
  "token": "<ACCESS_TOKEN>",
  "secretKey": "<SIGNING_KEY>",
  "detail": "User alice exists; password hash mismatched"
}
```

Nên dùng thông tin đủ để client xử lý mà không tiết lộ bí mật:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Unauthorized","status":401}
```

Request ID/trace ID có thể giúp điều tra trong hệ thống được phân quyền; **không in nguyên token để làm ID**.

### 9.5. Browser challenge và nguy cơ tạo prompt ngoài ý muốn

Một số browser có giao diện xác thực HTTP Basic tích hợp, và một response `401 + WWW-Authenticate: Basic` có thể kích hoạt prompt hoặc cơ chế lưu credentials của browser. Đây là **hành vi user agent**, không phải một modal chuẩn do HTTP tự định nghĩa.

Với ứng dụng hiện đại:

- Không dùng Basic challenge tùy tiện chỉ vì muốn hiển thị thông điệp “đăng nhập lại” trong SPA.
- Thiết kế luồng đăng nhập web theo cơ chế identity/session được chọn, phân biệt request navigation và API fetch.
- Nếu một API không hỗ trợ Basic, không đưa challenge Basic khiến client hiểu sai và gửi password.
- Không tự động gửi credentials sang origin khác hoặc lặp prompt nhiều lần khi server liên tục trả 401.

## 10. 401 qua proxy, gateway, CDN và HTTP cache

Status `401` không tự xác định **thành phần tạo response**:

```text
Browser / SDK
    |
    v
CDN / WAF / API Gateway
    |-- Có thể trả 401/403 trước khi origin nhận request
    |
    v
Origin Application
    |-- Có thể trả 401 khi credential không hợp lệ
    |-- Có thể trả 403/404 khi không đủ quyền tài nguyên
    v
Database / Policy engine
```

Một gateway có thể dùng xác thực token ở edge, trong khi origin phụ trách object-level authorization. Nếu không thấy request trong origin log nhưng client nhận `401`, hãy tìm request ID/trace ở gateway thay vì kết luận endpoint không được gọi vì bug Java.

### 10.1. 401 trong cache có an toàn không?

Không tự coi tất cả phản hồi 401 là được phép cache công khai hoặc mặc định bị cấm lưu mãi mãi. HTTP caching có quy tắc về status, freshness, directives và **request có Authorization**. Dữ liệu riêng có nguy cơ rò rỉ nếu shared cache phục vụ sai principal.

Một API có thể chọn:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

`no-store` là directive bảo vệ nội dung/metadata phù hợp khi không muốn cache lưu response. Không giả định có `Vary: Authorization` là đủ để biến mọi shared cache thành an toàn.

Nếu cache phục vụ `401` cũ sau khi client đã cung cấp token hợp lệ, cần điều tra **cache key, request Authorization forwarding, freshness/revalidation, gateway policy và error caching**, không chỉ kiểm tra ứng dụng origin.

### 10.2. Authorization và 304 Not Modified

Khi client gửi conditional GET:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
If-None-Match: "order-812-v3"

```

resource server vẫn phải thực thi các quy tắc authentication/authorization và cache liên quan. **`304 Not Modified` không có body mới và không phải bằng chứng cấp quyền**. ETag không được dùng để bỏ qua kiểm tra quyền trên order hoặc cho phép tái sử dụng dữ liệu của người dùng khác.

### 10.3. Redirect trước hoặc sau challenge

```http
HTTP/1.1 302 Found
Location: https://login.example.test/start
Content-Length: 0

```

Redirect là một **response 3xx riêng**, không phải 401. Client phải quyết định có follow hay không, xét method, body và **credentials ở request kế tiếp**. Một SDK Bearer không được lấy access token của `api.example.test` rồi gửi tới `login.example.test` chỉ vì server chỉ định Location.

Chuỗi nhiều lần redirect rồi 401 có thể khiến người dùng chỉ thấy lỗi cuối cùng nếu bật auto-follow; muốn chẩn đoán phải xem **từng hop** và header/status của hop đó.

### 10.4. Content negotiation của response lỗi

Một request gửi:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi

```

không có nghĩa server phải trả một **JSON thành công**. Nếu chưa xác thực, status 401 vẫn là 401. Server có thể cung cấp body `application/problem+json`, HTML, plain text hoặc không có body tùy contract, trong khi `WWW-Authenticate` vẫn giữ vai trò challenge.

**`Accept` và `Accept-Language` chỉ thương lượng representation**, không cấp scope/permission. Với `Vary` và response lỗi cache, cần giữ đúng variant và chính sách cache. Client phải đọc `Content-Type` thực nhận trước khi parse body, không parse mọi 401 như JSON.

## 11. HTTP/1.1, HTTP/2, HTTP/3 và lỗi truyền tải

`401` và `WWW-Authenticate` giữ **cùng ngữ nghĩa HTTP** trong các phiên bản, dù wire format khác:

| Khía cạnh | HTTP/1.1 | HTTP/2 / HTTP/3 |
|---|---|---|
| Status code | Status line: `HTTP/1.1 401 Unauthorized` | Pseudo-header `:status: 401` |
| Challenge | Header `WWW-Authenticate` | Header field `www-authenticate` trong header block |
| Credentials gửi lại | `Authorization` | `authorization` cùng ngữ nghĩa |
| Message framing | Content-Length/chunked/close theo trường hợp | Stream kết thúc theo frames/QUIC, không dùng HTTP/1.1 chunked |
| Giải phóng response | Đọc/đóng body để tránh giữ kết nối | Đọc/hủy stream đúng cách, không chặn flow control |

HTTP/2/3 không mang HTTP/1.1 reason phrase trên wire. Chỉ nhìn chuỗi `Unauthorized` trong log không đủ; cần xác định status code thật.

### 11.1. HTTP 401 khác lỗi DNS/TLS

Nếu client nhận:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

```

thì ít nhất chặng gửi response đã cung cấp một **HTTP message**. Nhưng nếu client bị:

- DNS lookup failure.
- TLS certificate/hostname verification failure.
- Connection reset trước headers.
- Connect timeout.
- Stream reset trước khi có status.

thì **có thể chưa nhận được HTTP response nào**. Không tự gán những exception đó thành status 401, 403 hoặc 500.

### 11.2. Trả 200 rồi body bị cắt không phải xác thực thành công toàn diện

Một response `200 OK` có thể có body chưa nhận hết khi connection mất. Khi đó cần phân biệt:

1. **HTTP status:** server đã phát `200`.
2. **Body completion:** content đã được đọc đủ theo framing chưa?
3. **Business outcome:** API đã xử lý đúng nghiệp vụ chưa?

Tương tự, client nhận `401` rồi không đóng body streaming có thể làm tắc connection pool khi retry. Xử lý body/lỗi I/O đúng cách là một phần vòng đời HTTP, **không chỉ riêng authentication**.

## 12. Java 11+: đọc status và challenge bằng HttpClient

Ví dụ sử dụng `java.net.http.HttpClient` để **quan sát một response 401** và thử request với token đã được cấp sẵn cho **đúng API đích**. Chương trình **không tự chọn scheme chỉ bằng parse chuỗi**, không tự follow redirect, không log access token. Chỉ thực hiện bước có token vì contract giả định API đích dùng Bearer.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;

public class InspectAuthenticationChallenge {
    private static final URI API =
            URI.create("https://api.example.test/v1/orders/812");

    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        try {
            // Bước 1: request chưa có Authorization.
            HttpRequest firstRequest = HttpRequest.newBuilder()
                    .uri(API)
                    .timeout(Duration.ofSeconds(10))
                    .header("Accept", "application/json")
                    .GET()
                    .build();

            HttpResponse<Void> first = client.send(
                    firstRequest, HttpResponse.BodyHandlers.discarding());

            System.out.println("First HTTP status: " + first.statusCode());
            if (first.statusCode() == 401) {
                List<String> challenges = first.headers()
                        .allValues("WWW-Authenticate");
                System.out.println("WWW-Authenticate values: " + challenges);
                // Muốn tự xử lý nhiều challenge thật sự:
                // dùng parser HTTP authentication / library theo scheme.
            } else {
                System.out.println("Không có challenge 401 ở lượt đầu.");
            }

            // Bước 2: minh họa riêng, chỉ khi contract của API
            // đã xác nhận chấp nhận Bearer token cho origin này.
            String token = System.getenv("ACCESS_TOKEN");
            if (token == null || token.isBlank()) {
                System.out.println("Không có ACCESS_TOKEN; dừng sau lượt đầu.");
                return;
            }

            HttpRequest authenticated = HttpRequest.newBuilder()
                    .uri(API)
                    .timeout(Duration.ofSeconds(10))
                    .header("Authorization", "Bearer " + token)
                    .header("Accept", "application/json, application/problem+json")
                    .GET()
                    .build();

            HttpResponse<Void> second = client.send(
                    authenticated, HttpResponse.BodyHandlers.discarding());

            int status = second.statusCode();
            System.out.println("Authenticated HTTP status: " + status);
            if (status == 401) {
                System.out.println("Token không được API chấp nhận.");
                System.out.println("Challenge: "
                        + second.headers().allValues("WWW-Authenticate"));
            } else if (status == 403) {
                System.out.println("Request không được cấp quyền thích hợp.");
            } else if (status == 404) {
                System.out.println("Resource không có hoặc bị che giấu.");
            } else if (status >= 300 && status < 400) {
                System.out.println("Có redirect; kiểm tra Location trước.");
            } else if (status >= 200 && status < 300) {
                System.out.println("HTTP success; không chứng minh toàn quyền.");
            } else {
                System.out.println("Xử lý status khác theo API contract.");
            }
        } catch (IOException e) {
            System.err.println("Lỗi mạng/đọc body, chưa chắc có status: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Request bị ngắt.");
        }
    }
}
```

Giải thích:

1. `BodyHandlers.discarding()` tiêu thụ content và không giữ body; đủ khi mục tiêu chỉ là status/header. Không dùng cho response body cực lớn hoặc stream vô hạn nếu muốn hủy sớm.
2. `HttpClient.send()` **không tự ném exception chỉ vì status là 401**; chương trình cần kiểm tra `statusCode()`.
3. `first.headers().allValues("WWW-Authenticate")` trả danh sách các field values; **không tự tách các challenges phức tạp**. Parser đúng chuẩn phải xử lý danh sách challenges và auth-params.
4. `Redirect.NEVER` bảo đảm code có cơ hội kiểm tra status 3xx/Location thay vì tự phát lại credential sang URL chưa xét an toàn.
5. Bước thứ hai là **ví dụ về client đã có token từ trước**, không phải lời khuyên “sau mọi 401 hãy gửi Bearer token”. Không gửi token của API này cho một realm/host không đáng tin.
6. Nếu gặp `401` liên tục, dừng/giới hạn retry; kiểm tra issuer, audience, expiry và trạng thái token qua cơ chế được cấp phép.
7. Đoạn code không in header Authorization, token hoặc response body chứa dữ liệu cá nhân. Biến môi trường chỉ là minh họa cấp token, không thay thế secret management phù hợp trong production.

### 12.1. Đọc body lỗi khi cần Problem Details

Nếu API hợp đồng sử dụng `application/problem+json`, có thể chọn `BodyHandlers.ofString()` **cho response nhỏ** rồi kiểm tra:

- Status HTTP trước khi parse.
- `Content-Type` thực nhận, không tin `Accept` của request là sự bảo đảm.
- Cú pháp JSON và các member `type`, `title`, `status`, `detail`, `instance` theo trường hợp.
- Member extension ổn định do API contract định nghĩa.
- Giới hạn kích thước body và dữ liệu nhạy cảm.

Với streaming response, đọc có giới hạn rồi **đóng/hủy hoặc tiêu thụ** body trong nhánh lỗi. Đừng bắt ứng dụng parse HTML gateway như JSON chỉ vì status 401.

## 13. Browser và JavaScript: 401, CORS, preflight

Một web app chạy ở `https://app.example.test` có thể gọi API tại `https://api.example.test`. Nếu JavaScript chủ động gửi header `Authorization` cross-origin, browser thường gửi **CORS preflight** trước:

```http
OPTIONS /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

Đó là request hỏi **chính sách cross-origin**, không phải một request có Bearer token của người dùng để đọc order. Một response preflight minh họa:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Vary: Origin

```

Sau preflight phù hợp, browser có thể gửi **GET thực** với Authorization. GET vẫn phải vượt qua authentication và object-level authorization.

**Không yêu cầu Bearer token cho một preflight OPTIONS rồi kết luận frontend sai mật khẩu khi trình duyệt báo CORS error.** Cần thiết kế gateway CORS policy phù hợp, không đồng nghĩa mở mọi OPTIONS endpoint không kiểm soát.

### 13.1. JavaScript fetch không tự reject khi status 401

```javascript
async function getOrder(orderId, accessToken) {
  const response = await fetch(
    "https://api.example.test/v1/orders/" + encodeURIComponent(orderId),
    {
      headers: {
        "Accept": "application/json, application/problem+json",
        "Authorization": "Bearer " + accessToken
      },
      redirect: "error"
    }
  );

  if (response.status === 401) {
    // Trong cross-origin fetch, header này có thể không đọc được
    // nếu server không expose WWW-Authenticate theo CORS.
    const challenge = response.headers.get("www-authenticate");
    console.log("Cần authentication; có challenge đọc được:",
                challenge !== null);
    throw new Error("Yêu cầu credential hợp lệ");
  }
  if (response.status === 403) {
    throw new Error("Không được cấp quyền truy cập tài nguyên");
  }
  if (response.status === 204) return null;
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const mediaType = (response.headers.get("content-type") ?? "")
    .split(";", 1)[0].trim().toLowerCase();
  if (mediaType !== "application/json") {
    throw new Error("Không nhận được JSON theo contract");
  }
  return await response.json();
}
```

Với `fetch`, HTTP `401`/`403` thường tạo một `Response` chứ **không phải Promise rejection**. Các lỗi network, TLS, CORS policy hoặc redirect bị chặn có thể reject trước khi JavaScript có status để đọc.

### 13.2. Vì sao response có WWW-Authenticate mà JavaScript không thấy?

Trong **cross-origin** fetch, browser có thể cho JavaScript đọc status/body nếu response được CORS cho phép, nhưng nhiều response headers **không tự động được expose**, trong đó có `WWW-Authenticate`. Nếu chính sách cho phép, API có thể bổ sung:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: WWW-Authenticate
Vary: Origin
```

Chỉ dùng khi phù hợp CORS policy; không để lộ thông tin nhạy cảm trong challenge. Một response `401` từ gateway cần **cùng chính sách CORS phù hợp** nếu frontend cần quan sát nó. Khi dùng cookie/credentials mode, còn phải kiểm tra những quy tắc `Access-Control-Allow-Credentials` và origin chính xác; không dùng wildcard một cách sai phạm vi.

**CORS không phải authorization:** ngoài browser, cURL và các HTTP SDK không phụ thuộc vào CORS để quyết định quyền. Authorization vẫn phải được thực thi tại server.

### 13.3. Cookie login và WWW-Authenticate là các cơ chế khác nhau

Web app dùng session cookie có thể có luồng login riêng mà không dùng `Authorization` Bearer/Basic. Request chứa `Cookie: session=...` được server xác thực qua session store, sau đó thực thi quyền.

Nếu browser tự gửi cookie, endpoint ghi cần bảo vệ **CSRF** theo chính sách. `SameSite` và `HttpOnly` giảm các loại rủi ro khác nhau, không thay thế mọi kiểm soát CSRF, và cũng không thay thế quyền trên từng object.

## 14. Thực hành cURL: quan sát 401 và chọn scheme

Các lệnh dưới đây chỉ dùng URI giả định `example.test`. Chạy với endpoint thử nghiệm mà bạn được phép truy cập; cú pháp là shell Unix.

```bash
# 1. Không gửi credentials: xem status và challenges.
curl --http1.1 -i \
  https://api.example.test/v1/orders/812

# 2. Bearer token lấy từ biến môi trường thử nghiệm.
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json, application/problem+json' \
  https://api.example.test/v1/orders/812

# 3. Basic đối với endpoint được cấu hình hỗ trợ Basic.
#    curl có thể hỏi password khi chỉ cung cấp username.
curl --http1.1 --basic --user demo -i \
  https://api.example.test/v1/reports/42

# 4. HEAD thật sự: status/headers, không có response body.
curl --http1.1 -I \
  https://api.example.test/v1/orders/812

# 5. Chỉ hiện status, bỏ content body trên Unix.
curl --http1.1 -sS \
  -o /dev/null \
  -w 'status=%{http_code}\n' \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812

# 6. Quan sát redirect mà không auto-follow sang host lạ.
curl --http1.1 -i \
  https://api.example.test/old-resource
```

### 14.1. Lưu ý khi debug

- `-i` hiển thị response headers và body; nhạy cảm nếu response có dữ liệu riêng.
- `-I` gửi method **HEAD**, không phải một GET rồi tự động bỏ JSON. HEAD không có response body.
- `-o /dev/null` vẫn nhận content rồi bỏ đi, không tương đương HEAD. Trên Windows có thể dùng `-o NUL` khi phù hợp.
- `curl -v` hoặc trace có thể in header `Authorization`, `Cookie`, token, proxy credentials hoặc URL riêng tư. **Không chia sẻ log chưa được làm sạch**.
- Không dùng `curl -k`/`--insecure` để bỏ xác minh chứng chỉ khi gửi credential.
- Không đặt mật khẩu thật trực tiếp trong lệnh shell được lưu lịch sử, kể cả khi sử dụng `-u`.
- Không thêm `-L` theo redirect khi đang gửi credential nhạy cảm nếu chưa hiểu phạm vi chuyển tiếp và chính sách của client.
- `$ACCESS_TOKEN` và dấu `\` xuống dòng phù hợp shell Unix; PowerShell dùng cú pháp khác.

### 14.2. Quy trình ghi nhận một response bất thường

Một bản ghi kiểm tra hữu ích nên có:

1. **Method, URL và thời điểm** đã loại bỏ query chứa secret.
2. **HTTP version**, status, response headers quan trọng, đặc biệt `WWW-Authenticate` hoặc `Proxy-Authenticate`.
3. **Ai có thể tạo 401**: origin, gateway, CDN/WAF hay proxy.
4. **Credential đã gửi theo scheme nào**, nhưng **không ghi lại giá trị secret**.
5. **Số hop redirect** và Location có khác host/scheme không.
6. **Body hoàn chỉnh hay lỗi stream**; media type thực nhận.
7. **Request ID/trace ID** nếu có; đối chiếu log có phân quyền.
8. **Kết quả lần thử có token hợp lệ**, có chuyển từ 401 sang 403 hoặc 2xx không.

Đừng đưa access token vào ticket hỗ trợ chỉ vì muốn bên nhận “tái hiện lỗi”.

## 15. Ví dụ phía server: đặt ranh giới authentication và authorization

Đây là **mã giả độc lập framework**, minh họa cách resource server xử lý 401 và WWW-Authenticate, đồng thời không coi token hợp lệ là toàn quyền:

```text
handle GET /v1/orders/{orderId}:
    if endpoint requires Bearer:
        authorization = getSingleAuthorizationHeader(request)

        if authorization missing:
            return 401
                WWW-Authenticate: Bearer realm="orders"

        if malformed authorization or unsupported scheme:
            return response according to HTTP/Bearer error contract

        token = parseBearerCredential(authorization)
        tokenState = verifier.verify(
            token,
            trustedIssuer = configuredIssuer,
            audience = "orders-api"
        )
        if not tokenState.valid:
            return 401
                WWW-Authenticate: Bearer realm="orders",
                    error="invalid_token"

        principal = tokenState.principal

        if not tokenState.scope.includes("orders:read"):
            return 403
                WWW-Authenticate: Bearer realm="orders",
                    error="insufficient_scope", scope="orders:read"

        order = repository.findWithinTenant(
            orderId, principal.tenantId
        )
        if order not visible:
            return 404         # theo chính sách che giấu

        if not policy.canReadOrder(principal, order):
            return 403 or masked 404

        return 200 + serializeAllowedFields(order)
```

Hệ thống thực còn cần xử lý concurrency, revocation, user disable, audit, rate limit, tất cả routes, field-level security và phân quyền khi trạng thái tài nguyên thay đổi. **Không được tin** `X-User-ID`, `tenantId`, role trong query/body hoặc header do client tự khai.

### 15.1. Không công khai user enumeration

Khi một server dùng Basic để xác thực username/password, hãy tránh thông điệp khác biệt quá chi tiết:

```text
401 user-does-not-exist
401 password-is-wrong
```

Nếu những thông điệp khác biệt giúp phân biệt tài khoản tồn tại, hệ thống có thể tạo cơ hội **username enumeration**. Có thể dùng thông báo công khai thống nhất “credential không hợp lệ”, trong khi lưu nguyên nhân chi tiết hơn ở log nội bộ **đã redact secrets**.

### 15.2. Kết hợp rate limit nhưng không thay 401 bằng 429 cho mọi trường hợp

Nhiều lần thử mật khẩu sai có thể cần rate limiting, lockout có kiểm soát hoặc tín hiệu chống brute force. `429 Too Many Requests` là status cho giới hạn request, **không phải định nghĩa của authentication failure**. Chính sách phải tách:

- Credential không hợp lệ → authentication challenge thích hợp.
- Client gửi quá nhiều request → rate-limit response theo chính sách.
- Hành động không được cấp quyền → 403/masked 404.

Không trả lại số lần thử còn lại hoặc thông tin nội bộ quá chi tiết nếu điều đó làm tăng khả năng khai thác.

### 15.3. Thiết kế kiểm thử cho response 401

Không chỉ test “không token thì 401”. Một bộ test có ích còn bao gồm:

| Trường hợp | Điều cần xác minh |
|---|---|
| Không có Authorization | 401 với WWW-Authenticate phù hợp |
| Authorization scheme không hỗ trợ | Không chấp nhận credentials sai scheme; response theo contract |
| Token sai/hết hạn/sai audience | 401, Bearer `invalid_token` khi thích hợp |
| Token hợp lệ, thiếu scope | 403, Bearer `insufficient_scope` nếu chọn công bố |
| Token hợp lệ, order khác tenant | 403/masked 404 và **không lộ dữ liệu** |
| Multiple challenges | HTTP client hiểu danh sách đúng, không tách nhầm auth-params |
| Header có dấu phẩy, quoted-string | Parser không chọn sai challenge |
| 401 qua gateway | Chẩn đoán được request ID, challenge và Content-Type |
| Redirect cross-origin | Không làm lộ token/password |
| CORS fetch | OPTIONS preflight đúng, GET thực vẫn kiểm tra quyền |
| Cache có Authorization | Không phục vụ sai response giữa các users |
| Response body lớn hoặc bị cắt | Không giữ connection/stream và không coi body hoàn chỉnh |

## 16. Bài tập tình huống

### A — 401 không có credential

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

```

**Hỏi:** Header nào là challenge? Server đã chứng minh người dùng không đủ quyền sửa order chưa?

### B — 401 nhưng thiếu WWW-Authenticate

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store

{"error":"authentication_required"}
```

**Hỏi:** Có vấn đề gì về HTTP authentication framework? Body JSON có thay được challenge không?

### C — Basic credential dưới dạng Base64

```http
WWW-Authenticate: Basic realm="reports", charset="UTF-8"
```

Client chuẩn bị `Authorization: Basic ZGVtbzpwYXNzMTIz`. **Hỏi:** Giá trị Base64 giải ra gì? Việc decode có tự chứng minh password đúng không? Vì sao phải dùng TLS?

### D — Bearer token đã hết hạn

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Length: 0

```

**Hỏi:** Client nên retry cùng token vô hạn hay thực hiện cơ chế xin token mới được phép?

### E — Token hợp lệ nhưng thiếu scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Content-Length: 0

```

**Hỏi:** Đây có phải là 401 không? Vì sao cùng một token không tự nhiên có quyền `orders:write`?

### F — Challenge có dấu phẩy

```http
WWW-Authenticate: Bearer realm="orders", error="invalid_token", error_description="Token expired"
```

**Hỏi:** Có bao nhiêu Bearer challenges trong dòng minh họa? Vì sao không thể cắt mọi dấu phẩy để tìm challenge?

### G — Proxy đòi authentication

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office-proxy"
Content-Length: 0

```

**Hỏi:** Header request nào dùng cho credentials của proxy? Có nên gửi access token của Orders API đến proxy không?

### H — Redirect sau request có Bearer

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

**Hỏi:** Có nên tự động gửi lại `Authorization: Bearer` của `api.example.test` sang host mới không?

### I — API gateway trả 401

```text
Client nhận 401 + WWW-Authenticate: Bearer.
Origin application không có access log của request đó.
Gateway có module kiểm tra token.
```

**Hỏi:** Có thể 401 do ai tạo? Nên tìm request ID/log ở đâu trước?

### J — CORS preflight bị chặn

```text
Browser gửi OPTIONS preflight:
    Access-Control-Request-Headers: authorization
Gateway yêu cầu Bearer token trên mọi OPTIONS và trả 401.
Frontend báo CORS error.
```

**Hỏi:** Preflight có phải request GET đã xác thực không? Cần sửa ở tầng nào?

### K — Request có token hợp lệ nhưng không đủ quyền object

```text
Alice có token hợp lệ với scope orders:read.
GET /v1/orders/812 (của Alice) -> 200.
GET /v1/orders/913 (của Bob ở tenant khác) -> 200 kèm dữ liệu Bob.
```

**Hỏi:** Bước authentication hay object-level authorization đã thất bại?

### L — Lỗi TLS trước HTTP headers

```text
Client nhận lỗi certificate verification failure khi kết nối.
Không nhận được HTTP status line / :status.
```

**Hỏi:** Có thể nói server trả 401 không? Có nên tắt TLS verification để kiểm tra Bearer/Basic token không?

### M — Response 401 có body HTML

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="members"
Content-Type: text/html; charset=utf-8
Connection: close

<html><body>Authentication required</body></html>
```

**Hỏi:** HTTP client dự kiến Problem Details có nên parse body thành JSON không? Thông tin nào cần đọc trước?

### N — GET có ETag và Bearer

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
If-None-Match: "order-812-v3"

```

**Hỏi:** Nếu ETag khớp, có được bỏ qua authorization và trả `304` cho mọi principal không?

### Đáp án và giải thích

1. **A:** `WWW-Authenticate: Bearer realm="orders"` là challenge. Chưa có principal hợp lệ nên chưa thể kết luận về permission trên object; cần authentication trước.
2. **B:** `401` phải có ít nhất một `WWW-Authenticate` challenge phù hợp. JSON body không thay thế header bắt buộc.
3. **C:** Giải thành `demo:pass123`. Decode Base64 chưa hề xác minh password. TLS với xác minh server đúng giúp tránh lộ chuỗi có thể giải ngược trên đường truyền.
4. **D:** Đây là `invalid_token`; chỉ sử dụng cơ chế cấp/refresh token được phép nếu có, với số lần retry giới hạn. Không gửi mãi token cũ.
5. **E:** Đây là response **`403`**, có thể mang Bearer `insufficient_scope`. Quyền không tăng chỉ bằng cách gửi lại cùng credential.
6. **F:** Một Bearer challenge có các auth-params `realm`, `error` và `error_description`. Tách dấu phẩy đơn giản làm nhầm tham số thành challenges.
7. **G:** Dùng `Proxy-Authorization` theo `Proxy-Authenticate`, không gửi access token origin của Orders API tới proxy tùy tiện.
8. **H:** Không. URI mới khác origin; phải kiểm tra trust/redirect policy trước khi gửi credentials.
9. **I:** Gateway có thể tự tạo 401 trước origin. Kiểm tra gateway logs/traces/request ID và token validation policy ở tầng đó.
10. **J:** Preflight hỏi CORS policy, không phải GET đã xác thực. Cần xem gateway CORS/preflight handling; GET thực vẫn bắt buộc AuthN/AuthZ.
11. **K:** Authentication và scope có thể đúng, nhưng **object-level authorization/BOLA** sai, dẫn đến rò dữ liệu ngoài tenant.
12. **L:** Chưa có HTTP response nên không thể gọi là HTTP 401. Không tắt TLS verification; sửa certificate/hostname/trust chain.
13. **M:** Không. Đọc status và `Content-Type` thực nhận, xử lý body HTML hoặc fallback phù hợp; `WWW-Authenticate` vẫn diễn đạt challenge.
14. **N:** Không. Cache/conditional GET vẫn chịu các quy tắc authentication/authorization và cache. ETag không phải bằng chứng quyền truy cập.

## 17. Checklist khi triển khai hoặc xử lý 401

1. **Nhận diện đúng request:** method, URI, HTTP version và tài nguyên nào yêu cầu authentication.
2. **Không đồng nhất authentication với authorization:** token/password hợp lệ chưa cho phép mọi method, object hay tenant.
3. **Trả 401 đúng framework:** kèm ít nhất một `WWW-Authenticate` challenge phù hợp với tài nguyên đích.
4. **Phân tích challenge theo scheme:** Basic, Bearer, Digest có cấu trúc và cách đáp ứng khác nhau.
5. **Xử lý nhiều challenge đúng grammar:** không tách mọi dấu phẩy một cách máy móc.
6. **Đừng nhầm realm với role/scope:** realm chỉ góp phần xác định protection space.
7. **Phân biệt 401/403/404/407:** thiếu credential, thiếu quyền, che giấu tài nguyên, proxy authentication.
8. **Với Bearer:** phân biệt `invalid_request`, `invalid_token` và `insufficient_scope` đúng ngữ nghĩa.
9. **Với Basic:** Base64 không phải encryption; dùng TLS và không lưu mật khẩu plaintext/Base64.
10. **Dùng token đúng mục đích:** access token dành cho API, không tráo ID token hoặc refresh token vào Bearer header.
11. **Xác minh token đầy đủ:** issuer, audience, expiry, signature/introspection, revocation và quyền theo contract.
12. **Giới hạn retry:** chỉ lấy credential mới bằng flow được phép; tránh retry storm và duplicate side effects.
13. **Bảo vệ credentials:** không log token/password, không đặt trong URL, không tắt TLS verification.
14. **Kiểm soát redirect:** không tự gửi credential sang origin mới hoặc downgrade HTTPS.
15. **Kiểm soát gateway và cache:** xác định tầng tạo 401; không cache/serve sai representation giữa principals.
16. **Browser/CORS:** preflight không có nghĩa authentication thành công; expose challenge header nếu frontend cần và được phép.
17. **Đọc status và Content-Type thực nhận:** body lỗi có thể là JSON, HTML hoặc rỗng; Problem Details không thay WWW-Authenticate.
18. **Dọn tài nguyên client:** tiêu thụ/đóng response body 401 trước khi bỏ hoặc retry, không giữ connection pool.
19. **Không tự gán lỗi mạng thành 401:** DNS, TLS, timeout có thể xảy ra trước khi có HTTP response.
20. **Kiểm thử mọi nhánh:** không token, token sai/hết hạn, thiếu scope, khác tenant, Basic/Digest/proxy, redirect, cache và CORS.

**Kết luận:** `401 Unauthorized` là phản hồi cho biết **request chưa có thông tin xác thực hợp lệ đối với tài nguyên**, và `WWW-Authenticate` là **challenge bắt buộc trong response 401** để client biết cơ chế HTTP authentication thích hợp. Client có thể đáp ứng bằng `Authorization` theo đúng scheme, nhưng việc gửi credential **không tự cấp quyền**: server vẫn phải kiểm tra action, object, tenant và policy. Hiểu đúng `401`/`403`/`407`, cú pháp nhiều challenges, Bearer/Basic/Digest, bảo mật TLS, cache, redirect và vòng đời response giúp xử lý HTTP request–response chính xác mà không làm lộ credentials.
