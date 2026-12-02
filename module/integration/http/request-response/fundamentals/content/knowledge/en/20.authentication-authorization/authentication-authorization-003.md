# Basic authentication: cách biểu diễn và lý do cần bảo vệ đường truyền

Giả sử một ứng dụng gọi `GET /v1/reports/weekly` và máy chủ yêu cầu tên đăng nhập, mật khẩu trước khi trả báo cáo. Một cơ chế HTTP lâu đời dành cho tình huống này là **Basic authentication** (*HTTP Basic*). Client đặt một chuỗi có dạng `user-id:password` vào header request `Authorization` sau khi chuyển chuỗi đó thành byte và biểu diễn dưới dạng **Base64**:

```http
GET /v1/reports/weekly HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpwYXNzMTIz
Accept: application/json

```

Giá trị `ZGVtbzpwYXNzMTIz` ở trên giải mã ra `demo:pass123`. Đây là **dữ liệu đào tạo công khai**, không phải credential thật. Bất kỳ ai đọc được header đều có thể khôi phục chuỗi gốc bằng thuật toán Base64; **Base64 không phải mã hóa bảo mật**.

Vì vậy câu hỏi quan trọng của bài không chỉ là “làm sao tạo header Basic”, mà còn là **“đường truyền, server, proxy, log và client phải bảo vệ credential như thế nào?”**.

Bài học thuộc chương **Xác thực và phân quyền** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Theo mục tiêu module, ta sẽ đi qua hành trình HTTP request–response từ URL, method, headers, status code và body đến phiên bản HTTP, kết nối, cache, redirect, content negotiation và lỗi truyền tải. Trọng tâm trực tiếp là **cách biểu diễn Basic theo RFC 7617, cơ chế challenge của HTTP, vì sao phải dùng TLS và những giới hạn của TLS**.

> **Ghi nhớ trước tiên:** Basic gửi một biểu diễn **có thể đảo ngược** của `user-id:password`. HTTPS/TLS được xác thực đúng là điều kiện bảo vệ quan trọng khi truyền credential, nhưng không thay thế kiểm tra quyền, không bảo vệ dữ liệu đã bị ghi ra log và không cho phép lưu mật khẩu thô tại server.

Các hostname `example.test`, tên tài khoản và mật khẩu trong bài đều là ví dụ giả định.

## 1. Basic nằm ở đâu trong hệ thống HTTP authentication?

HTTP có một **authentication framework** chung, được mô tả trong RFC 9110. Trong framework này, các **authentication schemes** như `Basic`, `Bearer` hoặc `Digest` định nghĩa cách client biểu diễn và server kiểm tra credentials.

| Khái niệm | Ý nghĩa | Với Basic |
|---|---|---|
| `Authorization` | Request header gửi credentials cho tài nguyên đích (*origin*) | `Authorization: Basic ...` |
| `auth-scheme` | Tên cơ chế xác thực | `Basic` |
| `credentials` | Phần dữ liệu theo định dạng của scheme | Base64 của chuỗi byte `user-id:password` |
| `WWW-Authenticate` | Response header cung cấp authentication challenge | `Basic realm="reports"` |
| `401 Unauthorized` | Request chưa có thông tin xác thực hợp lệ cho tài nguyên cần bảo vệ | Mời client cung cấp/đổi credentials |
| `403 Forbidden` | Server từ chối cho phép request | Credential có thể hợp lệ nhưng thiếu quyền |
| `407 Proxy Authentication Required` | Proxy yêu cầu xác thực | Dùng `Proxy-Authenticate` và `Proxy-Authorization` |

**Tên header `Authorization` không có nghĩa “client đã được cấp quyền”.** Nó chỉ là nơi client trình bày credential theo scheme được hỗ trợ. Server còn phải xác thực credential và đánh giá authorization đối với method, resource và ngữ cảnh cụ thể.

### 1.1. Authentication khác authorization

Giả sử:

```text
Request: GET /v1/orders/812
Authorization: Basic <BASE64_CREDENTIAL>

Server xác thực:
    user-id = alice
    password hợp lệ
    => principal = alice              (authentication PASS)

Server kiểm tra quyền:
    order 812 thuộc Bob ở tenant B
    alice thuộc tenant A
    => deny                           (authorization FAIL)
```

Trong tình huống này, Basic authentication **đã thành công**, nhưng server vẫn phải từ chối truy cập. Tùy chính sách tiết lộ dữ liệu, response thường là `403` hoặc `404` để không xác nhận sự tồn tại của tài nguyên riêng tư.

### 1.2. Basic là cơ chế cho origin, không phải quy tắc đăng nhập toàn ứng dụng

Basic thường xuất hiện khi bảo vệ tài nguyên HTTP cụ thể, một dịch vụ đơn giản hoặc môi trường tích hợp legacy. Nó không tự cung cấp hệ thống:

- Đăng ký tài khoản, đổi/quên mật khẩu, xác thực đa yếu tố (MFA).
- Phân quyền theo tenant, record, vai trò hay hành động.
- Thời hạn của credential giống access token ngắn hạn.
- Màn hình đăng xuất thống nhất giữa mọi browser/HTTP client.
- Quản lý phiên hoặc giới hạn số lần đăng nhập sai.

Những chức năng này do **hệ thống identity, chính sách ứng dụng và thành phần vận hành** thiết kế riêng. Basic chỉ định nghĩa cách đưa credentials vào request và liên hệ với HTTP challenge.

## 2. Biểu diễn Basic: từ `user-id:password` tới Authorization

RFC 7617 định nghĩa cách tạo Basic credentials. Với ví dụ chỉ dùng ký tự ASCII:

```text
user-id        = demo
password       = pass123
chuỗi kết hợp  = demo:pass123
bytes          = 64 65 6d 6f 3a 70 61 73 73 31 32 33   (hexadecimal)
Base64         = ZGVtbzpwYXNzMTIz
HTTP header    = Authorization: Basic ZGVtbzpwYXNzMTIz
```

Quy trình gồm **bốn bước**:

1. Nhận `user-id` và `password` theo hệ thống xác thực.
2. Ghép bằng **một dấu hai chấm phân tách**: `user-id + ":" + password`.
3. Chuyển chuỗi sang **octet sequence** theo encoding được cơ chế/challenge hỗ trợ.
4. Base64-encode dãy byte, đặt sau tên scheme `Basic` trong header `Authorization`.

Không URL-encode trước khi Base64 chỉ vì đây là request HTTP, cũng không thêm JSON quotes vào credentials. Đừng tự nối `?user=...&password=...` vào URL để thay thế Authorization.

### 2.1. Base64 mã hóa biểu diễn, không mã hóa bí mật

Base64 có mục tiêu chuyển dữ liệu byte sang chuỗi ký tự có thể vận chuyển trong môi trường dạng text. Nó không dùng khóa bí mật và có thuật toán giải mã công khai.

```mermaid
flowchart LR
    A["user-id và password"] --> B["Ghép user-id:password"]
    B --> C["Chuyển thành bytes"]
    C --> D["Base64 encode"]
    D --> E["Authorization: Basic ..."]
    E -. "Bất kỳ ai thấy giá trị đều có thể Base64 decode" .-> F["Khôi phục user-id:password"]
```

| Cơ chế | Có thể khôi phục nguyên văn `user-id:password` chỉ từ giá trị gửi không? |
|---|---|
| Basic Base64 | **Có**, nếu quan sát được chuỗi credential |
| Mã hóa bảo mật bằng TLS ở tầng kết nối | Người quan sát mạng không có khóa phiên phù hợp không thể đơn giản giải mã như Base64 |
| Password hashing ở server | Dùng để kiểm tra mật khẩu mà không cần lưu plaintext; không phải nội dung Basic header |

Ba mục đích trên hoàn toàn khác nhau. Không phát biểu rằng “Basic đã mã hóa mật khẩu” theo nghĩa bảo mật. Cách diễn đạt chính xác là **Basic biểu diễn credentials dưới dạng Base64**.

### 2.2. Kiểm tra ví dụ mã hóa/giải mã

Một lệnh minh họa trên shell Unix:

```bash
# Dữ liệu giả định, không phải mật khẩu thật.
printf '%s' 'demo:pass123' | base64
# ZGVtbzpwYXNzMTIz

printf '%s' 'ZGVtbzpwYXNzMTIz' | base64 --decode
# demo:pass123
```

Lệnh này cho thấy **chiều đi và chiều ngược** của Base64 đều đơn giản. Không đưa mật khẩu thật vào lệnh có thể được ghi lịch sử, log terminal hoặc transcript.

### 2.3. Có phải phần sau `Basic` là access token không?

Không. Trong Basic:

```http
Authorization: Basic ZGVtbzpwYXNzMTIz
```

server hiểu phần credentials là biểu diễn của **user-id và password** theo cơ chế Basic.

Trong Bearer:

```http
Authorization: Bearer <ACCESS_TOKEN>
```

server hiểu phần đó là **access token** được cấp theo contract. Access token có thể là JWT hoặc opaque token, không tự đồng nghĩa với cặp username/password.

**Không** dùng một hàm `decodeBase64AndSplitColon()` cho mọi scheme. Phải xác định scheme rồi dùng parser/validator tương ứng.

## 3. Dấu hai chấm và charset: nơi dễ sai nhất khi tự tạo Basic

### 3.1. Dấu hai chấm đầu tiên là dấu phân tách

Vì `user-id:password` dùng dấu `:` làm ranh giới:

- `user-id` **không được có dấu hai chấm**.
- `password` **có thể chứa dấu hai chấm**.
- Server tách tại **dấu hai chấm đầu tiên**, không tách toàn bộ thành nhiều phần rồi bỏ bớt.

Ví dụ:

```text
user-id    = demo
password   = p:a:ss
user-pass  = demo:p:a:ss

Tách đúng:
    user-id  = demo
    password = p:a:ss
```

**Ký tự điều khiển** trong user-id hoặc password không hợp lệ theo Basic. Khi tự xây middleware, xử lý input không hợp lệ theo chính sách an toàn; đừng tạo tên header mới hoặc cách escape tự nghĩ ra.

### 3.2. Vì sao cần quan tâm encoding?

Với ASCII, quá trình chuyển `demo:pass123` sang byte không gây nhập nhằng. Nhưng user-id và password có thể chứa ký tự tiếng Việt, ký tự có dấu hoặc ký tự Unicode khác. Nếu client/server dùng encoding khác nhau, cùng chuỗi nhìn thấy có thể thành **dãy byte khác nhau**, khiến Basic validation thất bại.

RFC 7617 không áp đặt một charset mặc định cố định cho mọi trường hợp lịch sử, nhưng yêu cầu encoding tương thích US-ASCII. Challenge Basic có thể công bố:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="reports", charset="UTF-8"
Content-Length: 0

```

Tham số `charset="UTF-8"` trong **challenge** là một cách thông báo chính sách encoding; client xử lý user-id/password theo quy tắc UTF-8 của RFC 7617, bao gồm **Unicode Normalization Form C (NFC)** khi áp dụng. Không tự phát thêm `charset="UTF-8"` vào `Authorization: Basic ...` như thể đó là format thông thường của credential.

Ví dụ sơ đồ:

```text
Server:
    WWW-Authenticate: Basic realm="reports", charset="UTF-8"

Client:
    chuẩn hóa/encode user-id:password theo UTF-8 phù hợp
    Base64-encode bytes
    Authorization: Basic <BASE64_DUOC_TAO>
```

### 3.3. Khi nào nên tránh ký tự Unicode trong ví dụ?

Trong bài thực hành nền tảng, dùng cặp ASCII như `demo:pass123` để người học có thể kiểm tra Base64 độc lập với charset. Khi triển khai hệ thống thực, nếu cần username/password quốc tế hóa, phải kiểm tra compatibility giữa HTTP client, identity store và challenge theo chuẩn; đừng âm thầm chuyển Unicode sang ASCII bằng cách **làm mất dấu**.

## 4. Basic challenge–response: server yêu cầu, client đáp ứng

Basic có thể hoạt động theo một chu trình HTTP authentication thông thường:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Origin Server
    C->>S: GET /v1/reports/weekly (chưa có Authorization)
    S-->>C: 401 + WWW-Authenticate: Basic realm="reports"
    Note over C: Nhận credentials theo cách an toàn
    C->>S: GET + Authorization: Basic <BASE64_CREDENTIAL>
    Note over S: Decode Basic + xác thực + kiểm tra quyền
    S-->>C: 200 nếu được phép, hoặc 401/403/404 theo tình huống
```

Các bước:

1. Client yêu cầu tài nguyên được bảo vệ.
2. Server thấy chưa có credential hợp lệ và trả **`401 Unauthorized`**.
3. Response có header **`WWW-Authenticate`** với challenge Basic phù hợp, ví dụ `realm="reports"`.
4. Client hỗ trợ Basic thu thập/chuẩn bị credential và gửi **request mới** với `Authorization: Basic ...`.
5. Server xác minh credential với hệ thống danh tính và kiểm tra policy trên request/tài nguyên.
6. Server trả một response HTTP phản ánh kết quả, không nhất thiết là `200`.

### 4.1. Ví dụ request và response đầu tiên

```http
GET /v1/reports/weekly HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="reports"
Cache-Control: no-store
Content-Length: 0

```

Ở đây:

- `401` nói rằng request chưa có credential hợp lệ cho tài nguyên này.
- `WWW-Authenticate` là **response header**, không phải nơi gửi password.
- `Basic` là scheme được challenge.
- `realm="reports"` cho biết phạm vi bảo vệ dùng bởi HTTP authentication, **không phải role/permission reports**.
- `Content-Length: 0` có nghĩa response này không có content.

**HTTP yêu cầu response 401 có ít nhất một WWW-Authenticate challenge thích hợp.** Nếu API trả `401` nhưng thiếu header đó, đây là dấu hiệu triển khai authentication framework chưa đúng.

### 4.2. Request tiếp theo đã có Basic credentials

```http
GET /v1/reports/weekly HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpwYXNzMTIz
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Connection: close

{"week":"2026-W48","total":42}
```

Server minh họa chấp nhận credential giả lập và cho phép principal đọc báo cáo. **Chỉ khi xác thực và phân quyền phù hợp** thì mới trả dữ liệu; decode Base64 thành công không đủ để kết luận `200`.

### 4.3. Có thể gửi Basic trước khi nhận 401 không?

Có. Khi đã biết một resource dùng Basic và client có credential phù hợp, client có thể gửi chủ động:

```http
GET /v1/reports/weekly HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpwYXNzMTIz

```

Điều này giảm một lượt round-trip 401/nhận challenge, nhưng **tăng trách nhiệm bảo mật**: client cần chắc chắn origin, scheme, TLS và phạm vi credential chính xác trước khi gửi.

Không thiết kế một HTTP client luôn tự gắn Basic credential lên **mọi URL hoặc mọi redirect** chỉ vì trước đó đã sử dụng nó với một endpoint.

### 4.4. Realm và protection space

Với HTTP authentication, một **protection space** giúp client giới hạn khu vực credentials áp dụng, xét scheme, URI, realm và các quy tắc tương ứng. `realm="reports"` là một nhãn server dùng để phân vùng tài nguyên được bảo vệ, **không phải tên quyền trong database**.

Ví dụ cùng một origin có thể có:

```http
WWW-Authenticate: Basic realm="reports"
WWW-Authenticate: Basic realm="administration"
```

Hai challenge ở đây chỉ là ví dụ cho **hai bối cảnh**; đừng hiểu rằng việc có cùng username/password tự động cấp quyền cả hai. Client phải hạn chế gửi credential vào đúng protection space và server vẫn kiểm tra quyền.

### 4.5. Nhiều authentication schemes trong một challenge

Một server có thể cung cấp các lựa chọn:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="legacy"
WWW-Authenticate: Bearer realm="api"
Content-Length: 0

```

Client nên chọn cơ chế phù hợp chính sách (thường ưu tiên cơ chế hiện đại và an toàn hơn nếu được hỗ trợ), không gửi **hai giá trị Authorization mâu thuẫn** trong cùng request. Danh sách challenge có cú pháp với dấu phẩy và quoted-string; tránh parse `WWW-Authenticate` bằng cách chỉ `split(",")`.

## 5. Phân biệt kết quả authentication và authorization qua status

Giả sử endpoint đã được bảo vệ bằng Basic:

| Tình huống | Status có thể phù hợp | Điều cần hiểu |
|---|---|---|
| Không có credentials | **`401 Unauthorized`** | Server gửi `WWW-Authenticate: Basic ...` |
| Base64 hỏng, thiếu dấu phân tách hoặc credential không hợp lệ | Thường **`401`** theo cơ chế xử lý credential | Không tiết lộ chi tiết kiểm tra password |
| User-id/password sai | **`401`** | Client có thể sửa credential; không retry vô hạn |
| Credential đúng nhưng role/scope không cho thao tác | **`403 Forbidden`** | Authentication có thể đã thành công, authorization bị từ chối |
| Credential đúng nhưng resource thuộc tenant khác | **`403`** hoặc **`404`** để che giấu | Kiểm tra quyền theo object |
| Credential đúng và được phép đọc | Ví dụ **`200 OK`** | Request thành công ở cấp HTTP; body theo contract |
| Credential đúng và cập nhật thành công, không cần body | Ví dụ **`204 No Content`** | Không đọc JSON sau 204 |
| Proxy yêu cầu credential của chính proxy | **`407 Proxy Authentication Required`** | Không nhầm với origin 401 |
| Kết nối TLS thất bại trước khi có response | **Không có HTTP status** | Không quy thành 401 hay 500 |

### 5.1. 401 không phải chỉ có nghĩa password sai

`401 Unauthorized` có tên lịch sử dễ gây nhầm. Trong HTTP authentication framework, nó nói rằng request **thiếu hoặc chưa có thông tin xác thực hợp lệ**, không khẳng định tài khoản không tồn tại hay người dùng vừa nhập sai password.

Ví dụ server có thể trả cùng một thông điệp cho “không có username”, “password sai”, “credential đã bị thu hồi” để hạn chế **username enumeration**.

### 5.2. 403 sau khi Basic hợp lệ

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/insufficient-permission",
  "title": "Insufficient permission",
  "status": 403,
  "detail": "Không có quyền sửa báo cáo này."
}
```

`application/problem+json` là một cách diễn giải lỗi có cấu trúc (RFC 9457). Nó **không thay thế** status HTTP; một client đọc `403` vẫn phải biết request bị từ chối dù không parse được JSON.

### 5.3. 404 để hạn chế tiết lộ tài nguyên

Server có thể trả `404 Not Found` khi principal không được biết một tài nguyên tồn tại. Với hệ thống nhiều tenant, policy này có thể giúp tránh thông báo “báo cáo của tenant khác tồn tại nhưng bạn không có quyền”. Tuy nhiên đây **không phải cách thay thế authorization**: server vẫn phải kiểm tra quyền trước khi gửi representation.

### 5.4. Response do gateway tạo

Một API gateway, reverse proxy hoặc WAF có thể tạo `401`/`403` **trước khi request đến origin**. Nếu không có dấu vết ở app log, hãy kiểm tra gateway routing/authentication logs theo request ID và trust boundary. Status không chứng minh thành phần nào phát response.

## 6. Vì sao phải bảo vệ đường truyền bằng HTTPS/TLS?

### 6.1. HTTP không mã hóa và Basic dễ bị quan sát

Nếu gửi:

```http
GET /v1/reports/weekly HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpwYXNzMTIz

```

qua HTTP plaintext, một bên có thể quan sát traffic trên đường đi có thể đọc header, giải Base64 và có được `demo:pass123`. Nếu đây là mật khẩu thật và được dùng lại ở dịch vụ khác, hậu quả có thể lan rộng.

Điểm cần nắm:

- Base64 không bảo mật credential.
- HTTP plaintext không cung cấp confidentiality/integrity phù hợp trước người quan sát hoặc kẻ sửa đổi trên đường đi.
- Cùng credential Basic có thể được client gửi lại cho nhiều request trong protection space, nên **một lần rò rỉ có thể tạo cơ hội dùng lại nhiều lần**.

### 6.2. TLS cung cấp những thuộc tính gì?

**HTTPS** là HTTP chạy qua một kết nối được bảo vệ bằng TLS với quy tắc xác thực server phù hợp. Khi client kiểm tra TLS đúng, TLS có thể bảo vệ:

| Thuộc tính | Ý nghĩa với Basic |
|---|---|
| **Confidentiality** | Người quan sát mạng không thể dễ đọc nội dung HTTP headers/body chứa Basic credential |
| **Integrity** | Phát hiện việc sửa trái phép dữ liệu trong phiên truyền thông được bảo vệ |
| **Server authentication** | Client xác minh đang kết nối tới server phù hợp với hostname/chứng chỉ thay vì gửi mật khẩu cho một endpoint giả |

TLS **không biến mật khẩu thành một access token ngắn hạn**, không hạn chế quyền tài khoản và không sửa lỗi authorization logic trên server. TLS cũng không bảo vệ credential sau khi một endpoint hợp lệ đã giải mã nó để xử lý.

### 6.3. TLS phải được xác minh, không chỉ “có biểu tượng ổ khóa”

Khi gọi `https://api.example.test`, client cần xác thực chứng chỉ/hostname theo trust store và chính sách bảo mật. Nếu ứng dụng tự tắt hostname verification, chấp nhận mọi certificate hoặc bật “trust all certificates”, kẻ tấn công ở giữa có thể giả mạo server và thu Basic credential.

Không dùng thủ thuật bỏ xác minh TLS để chữa lỗi certificate trong production. Hãy sửa cấu hình DNS, hostname, certificate chain hoặc trust store đúng cách.

### 6.4. HTTPS không che được tất cả metadata

Ngay cả khi TLS bảo vệ nội dung HTTP, một số metadata mạng (ví dụ địa chỉ IP đích, thời gian, lưu lượng) vẫn có thể quan sát được tùy giao thức/môi trường. Điều đó không làm TLS mất giá trị: điều cốt lõi là **giữ user-id/password không xuất hiện dưới dạng header có thể đọc bởi người quan sát mạng**.

TLS kết thúc ở proxy cũng có ý nghĩa: nếu một reverse proxy giải mã request rồi chuyển tiếp HTTP plaintext đến upstream, **chặng proxy–origin không còn được bảo vệ bởi phiên TLS client–proxy**. Cần đánh giá mối tin cậy mạng, bảo mật chặng nội bộ và chính sách chuyển tiếp.

### 6.5. Rủi ro downgrade và redirect

Một request HTTPS nhận redirect:

```http
HTTP/1.1 302 Found
Location: http://api.example.test/insecure
Content-Length: 0

```

Client **không được** mù quáng phát lại Basic credentials qua địa chỉ `http://` không bảo mật. Ngay cả khi redirect vẫn là HTTPS nhưng chuyển tới một origin khác, cũng phải kiểm tra quyền gửi credential đến origin đó.

Khuyến nghị thực hành:

- Bắt đầu request bằng HTTPS, cấu hình client chỉ chấp nhận schemes/hosts được phép.
- Không tự động gửi Basic credential cho redirect cross-origin nếu chưa có chính sách rõ.
- Giới hạn số redirect, kiểm tra `Location` và quy tắc method.
- Với trình duyệt, HSTS có thể giúp ngăn các lần truy cập HTTP không mong muốn sau khi chính sách HTTPS được áp dụng hợp lệ; **HSTS không thay thế việc kiểm tra TLS và credential scope**.

## 7. TLS là điều kiện cần, nhưng không đủ để bảo vệ mật khẩu

Một endpoint có TLS hợp lệ vẫn có thể làm lộ credentials nếu ứng dụng xử lý sai. Những con đường rò rỉ thường gặp:

| Bề mặt | Ví dụ lỗi | Biện pháp |
|---|---|---|
| **Server access log** | Ghi nguyên header `Authorization` | Redact/drop sensitive headers |
| **Reverse proxy/gateway log** | Ghi request headers đầy đủ trong debug mode | Giới hạn log và phân quyền truy cập |
| **HTTP client trace** | In Basic header ra console hoặc CI artifact | Không in secrets; làm sạch log trước khi chia sẻ |
| **Crash dump/telemetry** | Thu credentials vào exception/context | Giảm thời gian tồn tại secret; cấu hình scrubbing |
| **Source code** | Hard-code user-id/password trong repo | Secret manager hoặc nguồn cấu hình an toàn |
| **Command line/shell history** | Viết `curl -u demo:real-password` trong lệnh | Tránh password trên command line |
| **Server password database** | Lưu plaintext hoặc Base64 password | Password hashing chậm, salted, được bảo trì |
| **Browser/automation** | Caching credentials không chủ ý, đăng xuất không thực sự xóa auth state | Hiểu cơ chế của browser/client và session lifecycle |
| **Authorization bug** | AuthN đúng nhưng đọc record người khác | Kiểm tra quyền theo resource và tenant |

### 7.1. Không lưu mật khẩu server như giá trị Basic đã nhận

Server có thể giải mã Basic credential tại thời điểm request để xác minh, nhưng database **không nên lưu password plaintext hoặc Base64**. Mật khẩu cần được lưu bằng một thuật toán **password hashing phù hợp, có salt và tham số công việc an toàn**, chẳng hạn Argon2id hay lựa chọn được hệ thống phê duyệt, rồi xác minh an toàn khi người dùng đăng nhập.

**Không gửi password hash qua Authorization Basic** để “an toàn hơn”. Nếu dùng hash làm credential có thể dùng lại, nó trở thành một dạng password-equivalent: kẻ đánh cắp vẫn có thể replay nó. Basic contract thông thường xử lý user-id/password, không phải giao thức PAKE hoặc challenge–response.

### 7.2. Basic không tự có cơ chế logout/revocation như token ngắn hạn

HTTP Basic không định nghĩa một access token có `exp` hay một refresh token. Nếu client giữ user-id/password, nó có thể tiếp tục gửi chúng trên nhiều requests cho tới khi credential bị đổi/thu hồi hoặc client ngừng gửi.

Đặc biệt với browser, giao diện quản lý HTTP authentication có thể cache credentials theo protection space; “xóa cookie” không đảm bảo HTTP Basic credentials đã bị quên. Nếu ứng dụng cần login/logout rõ ràng, MFA, quản lý phiên và thu hồi theo thiết bị, có thể cân nhắc session hoặc cơ chế hiện đại hơn phù hợp với yêu cầu.

### 7.3. Giới hạn thiệt hại khi credential bị lộ

Ngoài TLS:

1. Tài khoản dùng Basic chỉ nên có **quyền tối thiểu** cần thiết.
2. Không dùng lại mật khẩu giữa nhiều dịch vụ/tài khoản.
3. Có rate limiting và cơ chế phòng chống credential stuffing/brute force thích hợp.
4. Giám sát số lần đăng nhập sai và hành vi bất thường mà không log plaintext credentials.
5. Có quy trình đổi mật khẩu/thu hồi credential khi nghi ngờ rò rỉ.
6. Dùng MFA hoặc cơ chế tăng mức xác thực cho thao tác nhạy cảm khi kiến trúc hỗ trợ.

TLS làm giảm nguy cơ **bị nghe lén trên đường truyền**, nhưng toàn bộ lifecycle của credentials còn phụ thuộc hệ thống vận hành.

## 8. Basic tại origin khác Basic tại forward proxy

HTTP còn có một cơ chế xác thực dành cho **proxy**. Cả hai đều có thể dùng scheme Basic, nhưng **bên nhận credential, tên header và response status khác nhau**.

| Ngữ cảnh | Client gửi | Server/proxy challenge | Status yêu cầu xác thực |
|---|---|---|---|
| Origin được bảo vệ | `Authorization: Basic ...` | `WWW-Authenticate: Basic realm="..."` | `401 Unauthorized` |
| Forward proxy được bảo vệ | `Proxy-Authorization: Basic ...` | `Proxy-Authenticate: Basic realm="..."` | `407 Proxy Authentication Required` |

Ví dụ client muốn đi qua một proxy công ty:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office-proxy"
Content-Length: 0

```

Client có thể gửi một request dành cho proxy với:

```http
GET http://docs.example.test/manual HTTP/1.1
Host: docs.example.test
Proxy-Authorization: Basic <BASE64_PROXY_USER_PASSWORD>

```

Ví dụ request-target ở dạng URI tuyệt đối là một dạng phổ biến của request HTTP/1.1 tới forward proxy; với HTTPS dùng `CONNECT`, trao đổi cụ thể khác và phụ thuộc cấu hình proxy. **Không sao chép credential của proxy sang `Authorization` gửi đến origin**, cũng không dùng mật khẩu origin như mật khẩu proxy.

### 8.1. Từng chặng có thể có TLS riêng

Khi một client kết nối qua proxy, vị trí terminate TLS và cách proxy chuyển tiếp traffic ảnh hưởng tới **bên nào có thể nhìn thấy HTTP Authorization header**. Ví dụ reverse proxy thực hiện TLS termination cho một API sẽ đọc được Basic credentials để định tuyến/kiểm tra khi cần; cần bảo vệ quyền truy cập và log tại proxy.

Nếu proxy forward một HTTP request đã giải mã sang upstream khác, chặng mới cần được bảo vệ theo trust model. **Không mặc định “client dùng HTTPS” nghĩa mọi kết nối nội bộ cũng đang dùng TLS.**

### 8.2. Cẩn trọng với headers chỉ tin cậy ở nội bộ

Một gateway có thể xác thực Basic rồi chuyển identity context như `X-Authenticated-User` đến origin. Khi đó gateway phải **xóa/ghi đè giá trị client tự gửi**, origin chỉ tin context từ gateway được xác thực và bảo vệ, và các service vẫn kiểm tra authorization.

Không dùng `X-User-ID: alice` do người gọi tùy ý đưa vào để bỏ qua việc xác thực mật khẩu. Header tự khai không phải credentials đáng tin.

## 9. Redirect, caching và content negotiation cùng Basic

### 9.1. Redirect có thể khiến credential đi nhầm origin

Ví dụ:

```http
GET /v1/reports/weekly HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpwYXNzMTIz

HTTP/1.1 302 Found
Location: https://other.example.test/redirect-target
Content-Length: 0

```

Request theo `Location` là một **request HTTP mới**. Client cần xét scheme, host, port, authentication scope và chính sách chuyển credential. Kể cả khi đích dùng HTTPS, việc gửi user-id/password sang **origin khác** có thể làm rò mật khẩu.

Không gọi mọi `3xx` là lỗi xác thực, và không tự theo redirect tới đích ngoài phạm vi được cho phép. Với Basic hoặc bất kỳ credential nhạy cảm nào, **tắt auto-follow redirect** là một lựa chọn an toàn trong client mẫu để xem Location rồi mới quyết định.

### 9.2. Một resource có Basic không mặc nhiên được cache công khai

Tưởng tượng response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Connection: close

{"reportId":42,"owner":"alice"}
```

`no-store` ngăn lưu representation theo quy tắc cache; `private` cũng chỉ ra dữ liệu không dành cho shared cache. Một response cá nhân có thể cần chính sách cache chặt hơn response public.

Theo các quy tắc HTTP caching, shared cache có hạn chế riêng khi request chứa `Authorization`; chỉ trong những điều kiện/cached directives được cho phép theo chuẩn mới được tái sử dụng. **Không tin rằng Base64 hoặc chỉ cần nhìn thấy tên header Authorization đã thay thế chính sách cache**.

Một `304 Not Modified` được tạo sau conditional GET cũng không cho phép cache gửi dữ liệu của Alice tới Bob. Authorization và tenant policy vẫn phải được xem xét khi phục vụ representation lưu trước đó.

### 9.3. Content negotiation không thay đổi ý nghĩa credential

Client có thể gửi:

```http
GET /v1/reports/weekly HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpwYXNzMTIz
Accept: application/json
Accept-Language: vi

```

Trong đó:

- `Authorization` cung cấp Basic credentials theo scheme.
- `Accept` cho biết client muốn một representation, không chứng minh quyền.
- `Accept-Language` đề nghị ngôn ngữ cho nội dung phản hồi.
- `Content-Type` và `Content-Language` ở response mô tả dữ liệu **thực sự được trả**.

Nếu yêu cầu bị từ chối, API có thể gửi `application/problem+json` theo RFC 9457, nhưng gateway/WAF cũng có thể trả HTML hoặc body rỗng. HTTP client phải dựa trên **status và Content-Type thực nhận**, không giả định luôn có JSON.

### 9.4. HEAD không có content nhưng vẫn cần authentication

`HEAD /v1/reports/weekly` có thể yêu cầu Basic giống `GET`, song response HEAD **không có response body** kể cả khi status là `401`. Các headers như `WWW-Authenticate` vẫn có thể hiện diện.

Tương tự, `204 No Content` và `304 Not Modified` không mang content. Client đừng cố đọc JSON sau các status này chỉ vì đã gửi Authorization.

## 10. HTTP/1.1, HTTP/2 và HTTP/3 có cùng ngữ nghĩa Basic

Basic là cơ chế của HTTP authentication, không phải một mẹo chỉ áp dụng cho HTTP/1.1:

| Thuộc tính | HTTP/1.1 | HTTP/2 / HTTP/3 |
|---|---|---|
| Header request | `Authorization: Basic ...` trong header block dạng dòng văn bản | `authorization: Basic ...` trong header block được mã hóa theo phiên bản |
| Cách mang status | `HTTP/1.1 401 Unauthorized` trong status line | `:status: 401` (pseudo-header) |
| `WWW-Authenticate` | Challenge ở response header | Vẫn cùng ngữ nghĩa |
| Vòng đời kết nối | TCP/TLS có thể tái sử dụng | HTTP/2 multiplexed streams; HTTP/3 chạy trên QUIC |
| Bảo mật credential | TLS được xác minh và handling an toàn | Vẫn cần bảo vệ TLS, logs và trust boundaries |

Tên header HTTP không phân biệt chữ hoa/chữ thường; tên scheme `Basic` cũng không phân biệt case theo authentication framework. Nhưng **Base64 credential là dữ liệu**, không được tự ý chuyển chữ hoa/thường hoặc sửa dấu `=`.

Không suy ra HTTP/2/3 luôn làm Basic an toàn hơn ở cấp ứng dụng: rò rỉ qua server log, proxy, redirect, secret storage và quyền tài nguyên vẫn xảy ra nếu triển khai sai. Chuyển phiên bản giao thức không thay thế authn/authz.

## 11. Ví dụ Java 11+: tạo Basic header mà không log password

Ví dụ sau dùng `java.net.http.HttpClient` (Java 11+). Chương trình lấy tên đăng nhập và password từ biến môi trường **của môi trường thử nghiệm** thay vì hard-code; chỉ chấp nhận ASCII trong ví dụ để tránh hiểu nhầm về charset của Basic. Nếu server challenge công bố `charset="UTF-8"`, cần xử lý encoding theo RFC 7617.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;

public class CallBasicProtectedApi {
    public static void main(String[] args) {
        String user = System.getenv("BASIC_USER");
        String password = System.getenv("BASIC_PASSWORD");
        if (user == null || password == null
                || user.isEmpty() || user.indexOf(':') >= 0) {
            System.err.println("Cấu hình BASIC_USER/BASIC_PASSWORD không hợp lệ.");
            return;
        }

        String userPass = user + ":" + password;
        if (!StandardCharsets.US_ASCII.newEncoder().canEncode(userPass)) {
            System.err.println("Ví dụ chỉ hỗ trợ credential ASCII.");
            return;
        }

        String encoded = Base64.getEncoder().encodeToString(
                userPass.getBytes(StandardCharsets.US_ASCII));

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/reports/weekly"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .header("Authorization", "Basic " + encoded)
                .GET()
                .build();

        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            int status = response.statusCode();
            System.out.println("HTTP status: " + status);

            if (status == 401) {
                System.out.println("Server yêu cầu/không chấp nhận "
                        + "credentials Basic.");
                System.out.println("WWW-Authenticate: "
                        + response.headers().allValues("WWW-Authenticate"));
            } else if (status == 403) {
                System.out.println("Credential có thể hợp lệ, "
                        + "nhưng thao tác bị từ chối quyền.");
            } else if (status >= 300 && status < 400) {
                System.out.println("Kiểm tra redirect Location; không "
                        + "tự phát lại Basic sang origin lạ.");
            } else if (status >= 200 && status < 300) {
                System.out.println("Request thành công ở cấp HTTP.");
            } else {
                System.out.println("Xử lý theo HTTP status và API contract.");
            }
        } catch (IOException e) {
            System.err.println("Lỗi mạng/đọc response: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Request HTTP bị ngắt.");
        }
        // Không in userPass, encoded hay request Authorization.
    }
}
```

**Điểm cần quan sát:**

1. `Base64.getEncoder()` chỉ tạo **biểu diễn byte**, không tự xác thực mật khẩu.
2. URI có scheme `https`; Java HttpClient thực hiện xác minh TLS theo cấu hình hợp lệ. Không cài một trust manager “accept all”.
3. `Redirect.NEVER` tránh tự follow sang URI chưa được kiểm tra.
4. `BodyHandlers.discarding()` tiêu thụ và loại bỏ body; phù hợp ví dụ chỉ quan sát status/headers, nhưng không nên dùng để cố drain một stream rất lớn/vô hạn.
5. `HttpClient.send()` không tự ném ngoại lệ vì status `401` hoặc `403`. Phải đọc `statusCode()` và response headers.
6. Chương trình không in credentials; **đọc từ environment vẫn không thay thế secret manager hoặc an toàn process memory** trong production.

Lưu ý `String userPass` và `encoded` vẫn tồn tại trong bộ nhớ Java một khoảng thời gian; Java không cho phép chủ động xóa nội dung bất biến của `String` theo cách bảo đảm. Với yêu cầu bảo mật cao hơn, cân nhắc API/kiến trúc credential phù hợp, hạn chế phạm vi sống của secret, tránh heap dumps và logging.

### 11.1. Phía server xác minh Basic như thế nào?

Một bộ xử lý server có thể thực hiện các bước khái niệm:

```text
handle(request):
    require HTTPS and correct trust boundary
    raw = getSingleHeader(request, "Authorization")
    if raw missing:
        return 401 + WWW-Authenticate: Basic realm="reports"

    scheme, value = parseHttpAuthorization(raw)
    if scheme != "Basic" (case-insensitive):
        return 401 + suitable challenge

    octets = strictBase64Decode(value)
    userId, password = splitAtFirstColon(octets, agreedEncoding)
    if malformed or contains forbidden control chars:
        return 401 + suitable challenge

    account = findAccountByUserId(userId)
    if account missing or !verifyPasswordHash(password, account.passwordHash):
        return 401 + suitable challenge

    principal = authenticatedAccount(account)
    resource = findResourceWithinTenant(request.target, principal.tenantId)
    if resource not visible:
        return 404
    if !policyAllows(principal, request.method, resource):
        return 403 (or masked 404)

    return handleAuthorizedRequest(principal, resource)
```

Đây là **mã giả**, không phải implementation an toàn để copy ngay. Một hệ thống production còn cần chống brute-force, giới hạn kích thước header, kiểm soát log, xử lý lỗi xác thực thống nhất, kiểm tra encoding/NFC, giám sát bất thường và cơ chế password hashing được bảo trì.

### 11.2. Kiểm tra quyền trên mỗi resource vẫn bắt buộc

Server không được coi xác thực Basic thành công là “tài khoản được phép đọc mọi record”. Ví dụ cùng user-id:

```text
GET /v1/reports/42  -> tài nguyên thuộc tenant của principal -> có thể 200
GET /v1/reports/43  -> tài nguyên thuộc tenant khác          -> 403/404
```

Không chỉ dùng kiểm tra frontend ẩn đường dẫn, và không tin `tenantId` tự khai từ query/body. Cần xác minh chủ thể rồi áp dụng chính sách tài nguyên tại server.

## 12. Thực hành cURL: để cURL xử lý Basic đúng cách

Các lệnh dùng hostname giả định, chưa có server thật. Cú pháp trình bày cho shell Unix; hãy thay bằng endpoint **do bạn kiểm soát**.

```bash
# Xem response 401 và WWW-Authenticate trước khi có credential.
curl --http1.1 -i \
  https://api.example.test/v1/reports/weekly

# Dùng Basic và chỉ đưa user-id trên command line.
# curl có thể hỏi password một cách tương tác.
curl --http1.1 --basic --user demo -i \
  https://api.example.test/v1/reports/weekly

# Chỉ nhận status; body được tiêu thụ rồi ghi ra /dev/null trên Unix.
curl --http1.1 --basic --user demo \
  -sS -o /dev/null -w 'HTTP=%{http_code}\n' \
  https://api.example.test/v1/reports/weekly

# Xem response metadata bằng method HEAD (không có response body).
curl --http1.1 --basic --user demo -I \
  https://api.example.test/v1/reports/weekly

# Không tự thêm -L để follow redirect mang credentials đến host chưa kiểm tra.
```

Lưu ý:

- `curl --basic --user demo` yêu cầu hoặc thu thập password theo hành vi của cURL. **Không viết password thật trực tiếp vào lịch sử shell** bằng `--user demo:real-password`.
- Cú pháp `-i` hiển thị response headers và body; phù hợp debug response nhỏ, nhưng body có thể chứa dữ liệu riêng.
- `-I` gửi HEAD, không phải GET. Không thể dùng nó để xác định nội dung body của GET.
- `curl -v` hay trace có thể hiển thị Authorization hoặc thông tin nhạy cảm. Nếu cần debug, phải **redact** trước khi chia sẻ.
- cURL có nhiều tùy chọn liên quan redirect, credentials và TLS; **không** thêm các tùy chọn tắt xác minh TLS hoặc gửi credential tới host không tin cậy.
- Trên Windows, cú pháp xuống dòng, biến môi trường và `-o NUL` khác với Unix; cần điều chỉnh theo shell.

### 12.1. Kiểm tra trao đổi hai bước

Để xác định một endpoint thực sự hỗ trợ Basic, hãy quan sát:

1. Request chưa có Authorization trả status gì? Nếu `401`, có `WWW-Authenticate: Basic ...` không?
2. Với credential thử nghiệm đúng, client gửi `Authorization: Basic ...` tới đúng HTTPS origin chưa?
3. Status sau đó là `200`/`204`, `403` hay vẫn `401`?
4. Nếu vẫn `401`, challenge có `realm`/`charset` gì, credential có được thu thập đúng không?
5. Nếu `403`, principal có permission và tenant/owner đúng cho method/resource không?
6. Có proxy/gateway tạo response trước khi request tới ứng dụng không?

Không kết luận “Basic server bị lỗi” chỉ vì một request trả `403`; đó có thể là kết quả **phân quyền đúng**.

## 13. Những sai lầm phổ biến khi triển khai Basic

| Sai lầm | Vì sao sai/nguy hiểm? | Cách đúng |
|---|---|---|
| Gọi Base64 là mã hóa bí mật | Có thể decode ngay thành user-id/password | Bảo vệ kết nối bằng TLS và xử lý credentials như secret |
| Cho phép Basic qua HTTP plaintext | Credential dễ bị nghe lén | Dùng HTTPS với TLS verification đúng |
| Tắt certificate validation để debug | Dễ bị MITM lấy mật khẩu | Sửa chứng chỉ/hostname/trust store |
| Gửi password trong URL/query | URL bị log, lưu lịch sử, chia sẻ | Dùng Authorization theo scheme, không nhét vào URI |
| Hard-code credentials trong source | Rò khi đẩy code hoặc build artifacts | Dùng secret management/config an toàn |
| Ghi Authorization vào access log | Kẻ đọc log có thể decode password | Redact/drop header nhạy cảm |
| Coi decode Base64 là xác thực | Bất kỳ chuỗi hợp lệ nào cũng decode được | Xác minh password bằng identity store |
| Tách mọi dấu `:` trong user-pass | Làm hỏng password có dấu `:` | Tách tại dấu hai chấm đầu |
| Mặc định mọi Basic credential đều UTF-8 | Encoding chưa chắc đã được thương lượng | Tuân thủ RFC 7617 và challenge charset |
| Đưa `charset` vào Authorization như tham số riêng | Không đúng định dạng credential Basic | Charset được công bố ở challenge |
| Dùng `401` cho mọi lỗi thiếu quyền | 401 là authentication challenge | Phân biệt 401 và 403/404 |
| Bỏ `WWW-Authenticate` khi trả 401 | Thiếu challenge theo HTTP authentication | Gửi `WWW-Authenticate: Basic realm="..."` |
| Tin role/tenant trong request header | Người gọi có thể tự khai | Thiết lập principal từ xác thực đáng tin |
| Gửi credential Basic tới redirect khác origin | Rò user-id/password sang hệ thống khác | Kiểm tra Location, host/scheme, auth scope |
| Dùng `Proxy-Authorization` thay `Authorization` | Credential tới sai bên nhận | Phân biệt origin 401 và proxy 407 |
| Cache công khai representation riêng tư | Có thể rò dữ liệu giữa users | Chọn cache directives và cache key phù hợp |
| Dùng Basic như một hệ thống phiên có logout | Basic không có vòng đời token ngắn hạn | Thiết kế identity/session phù hợp nếu cần |
| Chỉ bảo vệ GET mà không bảo vệ PATCH/DELETE | Cho phép thao tác trái phép | Kiểm tra policy cho mọi method/action |

## 14. Bài tập tự kiểm tra

### A — Giải mã không có nghĩa bảo mật

```http
Authorization: Basic ZGVtbzpwYXNzMTIz
```

**Câu hỏi:** Phần sau `Basic` giải ra chuỗi nào? Vì sao người nhìn thấy header có thể biết password? Có thể gọi đây là “mật khẩu đã được mã hóa an toàn” không?

### B — 401 đầu tiên

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="reports", charset="UTF-8"
Content-Length: 0

```

**Câu hỏi:** `realm` có phải role/permission không? `charset="UTF-8"` có ý nghĩa tại bước nào? Server yêu cầu điều gì?

### C — Mật khẩu có dấu hai chấm

```text
user-id: demo
password: p:a:ss
user-pass: demo:p:a:ss
```

**Câu hỏi:** Khi decode chuỗi Basic, server tách ở đâu để không làm sai password?

### D — Đúng mật khẩu nhưng thiếu quyền

```text
User alice đã xác thực Basic thành công.
GET /v1/reports/812: báo cáo thuộc tenant khác.
API trả 403 Forbidden.
```

**Câu hỏi:** Authentication thất bại hay authorization thất bại? Có nên trả 200 chỉ vì password đúng không?

### E — Basic qua HTTP plaintext

```http
GET /admin HTTP/1.1
Host: legacy.example.test
Authorization: Basic ZGVtbzpwYXNzMTIz

```

**Câu hỏi:** Điều gì xảy ra nếu request được gửi qua kết nối HTTP không có TLS? Có cách nào cứu bằng việc Base64 thêm một lần nữa không?

### F — Chuyển hướng sang host khác

```http
HTTP/1.1 302 Found
Location: https://other.example.test/download
Content-Length: 0

```

**Câu hỏi:** Client có nên gửi lại Basic credential đang dùng cho `api.example.test` tới host mới mà không kiểm tra không?

### G — Proxy authentication

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="company-proxy"
Content-Length: 0

```

**Câu hỏi:** Header credentials nào dành cho proxy? Khác với response `401` ở điểm nào?

### H — Chạy trên HTTP/2

```text
Client -> origin: HTTP/2 stream
authorization: Basic ZGVtbzpwYXNzMTIz

Origin -> client:
:status: 401
www-authenticate: Basic realm="reports"
```

**Câu hỏi:** Basic có thay đổi cấu trúc vì dùng HTTP/2 không? Vì sao vẫn phải bảo vệ TLS và logs?

**Đáp án:**

1. **A:** Base64 giải ra `demo:pass123`. Không có khóa bí mật; ai thấy chuỗi đều có thể decode. Không được gọi đây là mã hóa mật khẩu an toàn.
2. **B:** `realm` là phần của protection space, không phải quyền trong ứng dụng. `charset="UTF-8"` thông báo cách xử lý encoding Basic phù hợp; client cần tạo credentials cho request mới theo challenge.
3. **C:** Tách tại **dấu hai chấm đầu tiên**: user-id `demo`, password `p:a:ss`.
4. **D:** Authentication có thể đã thành công; authorization ở cấp resource/tenant thất bại. Không được trả dữ liệu `200`.
5. **E:** Người quan sát mạng có thể đọc header và decode mật khẩu. Base64 thêm lần nữa vẫn có thể đảo ngược; cần HTTPS/TLS đúng, không phải nhiều lớp Base64.
6. **F:** Không. Kiểm tra origin, scheme, chính sách redirect và giới hạn credentials; tránh gửi user-id/password cho host lạ.
7. **G:** Dùng `Proxy-Authorization` cho proxy theo challenge `Proxy-Authenticate` và status `407`. Origin authentication dùng `Authorization`, `WWW-Authenticate` và `401`.
8. **H:** Basic giữ cùng ngữ nghĩa; chỉ cách mã hóa header/status của HTTP/2 khác HTTP/1.1. TLS, proxy, logs và authorization ở server vẫn là trách nhiệm bảo mật.

## 15. Checklist triển khai Basic an toàn hơn

1. **Đọc đúng request target:** method và URL quyết định tài nguyên/hành động; Basic credential không mặc định cấp quyền.
2. **Tạo Basic đúng cú pháp:** `user-id:password`, chuyển bytes theo encoding hợp lệ, Base64, rồi `Authorization: Basic ...`.
3. **Tôn trọng dấu phân tách:** username không chứa `:`, password có thể có; không chấp nhận control characters.
4. **Xử lý charset rõ ràng:** ASCII cho ví dụ đơn giản; dùng `charset="UTF-8"` trong challenge khi được hỗ trợ theo RFC 7617.
5. **Chỉ truyền qua HTTPS an toàn:** xác minh certificate, hostname và trust chain; không tắt TLS validation.
6. **Không ghi hoặc công khai credentials:** source code, URL, logs, CI artifacts, monitoring, crash dumps đều cần kiểm soát.
7. **Đáp ứng challenge đúng:** `401` có `WWW-Authenticate: Basic realm="..."`; không nhầm với `407` của proxy.
8. **Xác minh server-side:** Base64 decode chưa phải authentication; kiểm tra password bằng kho dữ liệu được bảo vệ và password hashing.
9. **Phân quyền sau khi xác thực:** kiểm tra resource, action, tenant, owner và policy; dùng `403`/`404` khi phù hợp.
10. **Giới hạn tấn công vào credential:** rate limiting, giám sát thất bại, đổi/thu hồi credential và nguyên tắc ít quyền.
11. **Không auto-forward qua redirect:** scheme, host, port và protection space phải đúng.
12. **Xem cache riêng tư:** `Cache-Control` và policy shared cache cho request có Authorization.
13. **Tôn trọng HTTP status/body:** `204`/`304`/HEAD không có content; `401` có thể có JSON lỗi hoặc body rỗng; đọc Content-Type thực tế.
14. **Chẩn đoán theo từng chặng:** gateway có thể tạo 401/403, TLS có thể lỗi trước khi xuất hiện HTTP response.
15. **Cân nhắc cơ chế khác khi cần:** nếu có yêu cầu MFA, session/logout rõ ràng, token scope ngắn hạn, tránh coi Basic là giải pháp hoàn chỉnh.

**Kết luận:** HTTP Basic diễn đạt credentials dưới dạng **`Authorization: Basic BASE64(user-id:password)`**, không mã hóa bảo mật chúng. `401` và `WWW-Authenticate` tạo ra chu trình challenge–response; server phải xác minh credentials rồi kiểm tra quyền trên từng tài nguyên. **HTTPS/TLS với kiểm tra server đúng** bảo vệ credential khi truyền, còn **secret storage, redaction, redirect policy, cache policy, password hashing và authorization** bảo vệ chúng trước và sau đường truyền. Đừng nhầm Base64 với encryption hoặc authentication thành công với quyền truy cập vô hạn.
