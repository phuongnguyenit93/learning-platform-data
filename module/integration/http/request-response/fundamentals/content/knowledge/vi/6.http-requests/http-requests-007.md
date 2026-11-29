# Thông tin nguồn gọi, loại dữ liệu mong muốn và thông tin xác thực

Khi một HTTP request đến server, không chỉ **method** và **URL** quyết định cách xử lý. Client còn có thể gửi thông tin về **ngữ cảnh bắt đầu yêu cầu**, **kiểu biểu diễn muốn nhận** và **thông tin chứng thực**. Đây là ba nhóm dữ liệu rất dễ bị lẫn lộn: `Origin` không phải danh tính người dùng; `Accept` không mô tả body client đang gửi; và `Authorization` không bảo đảm người dùng có quyền đối với mọi tài nguyên.

Trong chương **Yêu cầu HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, bài này nối cách đọc URL, method, header và body với những vấn đề thường gặp trong hành trình request–response: **content negotiation**, **CORS**, **authentication/authorization**, **cache**, **redirect**, khác biệt giữa phiên bản giao thức và lỗi khi request đi qua proxy. Mục đích là hiểu ngữ nghĩa thực sự của các HTTP fields và giới hạn tin cậy của chúng.

Sau bài học, bạn có thể:

- Xác định **máy chủ đích** và **ngữ cảnh nguồn gọi** mà không nhầm `Host` với `Origin`, `Referer` hoặc địa chỉ IP của kết nối.
- Đọc `Accept`, `Accept-Language`, `Accept-Encoding` và phân biệt chúng với `Content-Type`, `Content-Encoding`.
- Giải thích vai trò của `Authorization`, cookie phiên, các phản hồi `401`, `403`, `407` và trường thách thức xác thực.
- Phân tích một yêu cầu CORS có preflight, hiểu giới hạn của CORS và các header `Sec-Fetch-*`.
- Chẩn đoán những lỗi do proxy, cache, xác thực hoặc thương lượng nội dung bằng các ví dụ HTTP và `curl`.

## 1. Đọc tổng thể một request có ba nhóm thông tin

Giả sử một ứng dụng web tại `https://app.example.test` gọi API `https://api.example.test` để lấy báo cáo:

```http
GET /v1/reports/r-42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Referer: https://app.example.test/
Accept: application/json
Accept-Language: vi, en;q=0.7
Accept-Encoding: br, gzip
Authorization: Bearer TOKEN_REDACTED

```

Ví dụ này mô phỏng một request điển hình từ **trình duyệt có cấu hình cho phép gửi bearer token**; header thực tế phụ thuộc loại request, chính sách trình duyệt và ứng dụng. `TOKEN_REDACTED` chỉ là giá trị thay thế, không phải token dùng được.

| Nhóm | HTTP field | Ý nghĩa |
|---|---|---|
| Đích | `Host: api.example.test` | Request nhắm đến máy chủ logic nào; với HTTP/1.1, đây là trường bắt buộc. |
| Nguồn/ngữ cảnh | `Origin: https://app.example.test` | Origin của ngữ cảnh bắt đầu request, đặc biệt quan trọng với CORS. |
| Nguồn/ngữ cảnh | `Referer: https://app.example.test/` | URI hoặc phần URI của tài liệu trước đó theo chính sách referrer, nếu có. |
| Phản hồi mong muốn | `Accept: application/json` | Client thích nhận biểu diễn thuộc media type JSON. |
| Phản hồi mong muốn | `Accept-Language: vi, en;q=0.7` | Client ưu tiên tiếng Việt, sau đó tiếng Anh với mức ưu tiên thấp hơn. |
| Phản hồi mong muốn | `Accept-Encoding: br, gzip` | Client thông báo các content coding có thể giải mã. |
| Chứng thực | `Authorization: Bearer ...` | Client trình thông tin xác thực để server kiểm tra. |

**Method `GET` và path `/v1/reports/r-42`** vẫn cho biết thao tác và tài nguyên. Các trường bổ sung giúp server quyết định **có cho phép truy cập không**, **trả biểu diễn nào** và **trình duyệt gọi từ origin khác có được đọc phản hồi không**.

Một response thành công *có thể* trông như sau:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: no-store
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin, Accept, Accept-Language
Content-Length: 29

{"id":"r-42","name":"Report"}
```

Trong ví dụ, JSON ASCII ở body có 29 byte. `Cache-Control: no-store` là lựa chọn minh họa cho dữ liệu báo cáo riêng tư; không có nghĩa mọi response xác thực đều bắt buộc dùng `no-store`. Nếu server trả `Access-Control-Allow-Origin` khác nhau theo `Origin`, `Vary: Origin` giúp cache phân biệt các phiên bản header CORS. Nếu media type hoặc ngôn ngữ thay đổi theo request, `Vary` có thể cần liệt kê những request fields tương ứng.

> **Ba câu hỏi riêng biệt:** “Request đi tới đâu?” — target URI và `Host`; “Ngữ cảnh nào đã khởi tạo request?” — `Origin`/`Referer` và tín hiệu khác khi có; “Người gửi được phép làm gì?” — hệ thống xác thực, phân quyền và tài nguyên cụ thể. Không thay câu trả lời cho câu hỏi này bằng câu trả lời cho câu hỏi khác.

## 2. Thông tin nguồn gọi: đích không phải nguồn

### 2.1. `Host` hoặc `:authority` chỉ máy chủ **đích**

Với HTTP/1.1:

```http
GET /v1/profile HTTP/1.1
Host: api.example.test

```

`Host` là authority của target URI; nó **không** nói trang web nào đã khởi tạo yêu cầu. Với HTTP/2 và HTTP/3, request thông thường biểu diễn đích qua pseudo-header:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/profile
```

Đây là cách hiển thị logic của header block, không phải dạng byte truyền trên wire. `:authority` tương ứng với máy chủ **nhận** request; nó không thay thế `Origin` của **nguồn gọi**.

### 2.2. `Origin`: scheme, host, port của ngữ cảnh khởi tạo

Một **origin** trên web được xác định chủ yếu bằng bộ ba **scheme + host + port** sau chuẩn hóa. Vì thế:

| URL | Có cùng origin với `https://app.example.test`? |
|---|---|
| `https://app.example.test/dashboard` | Có — khác path không làm đổi origin. |
| `https://app.example.test:443/settings` | Có — cổng mặc định HTTPS được chuẩn hóa tương đương. |
| `http://app.example.test/dashboard` | Không — khác scheme. |
| `https://api.example.test/profile` | Không — khác hostname. |
| `https://app.example.test:8443/dashboard` | Không — khác port. |

Trình duyệt thường gửi `Origin` trong các yêu cầu CORS và nhiều yêu cầu có khả năng thay đổi trạng thái; nhưng **không phải mọi request đều bắt buộc có `Origin`**. Giá trị còn có thể là `null` trong những ngữ cảnh có opaque origin; đây không phải hostname có tên “null”.

Ví dụ:

```http
GET /v1/profile HTTP/1.1
Host: api.example.test
Origin: https://app.example.test

```

Request nhắm tới **`api.example.test`**, được khởi tạo từ **`app.example.test`**. Header `Origin` **không phải chứng cứ xác thực danh tính**: client ngoài trình duyệt có thể tự tạo/chỉnh header này. Server có thể dùng nó cho chính sách CORS hoặc bổ sung kiểm tra CSRF, nhưng **không được cấp quyền truy cập chỉ vì `Origin` khớp một domain cho phép**.

### 2.3. `Referer`: URI tham chiếu, không phải token xác thực

Tên field chuẩn được viết là **`Referer`** (lỗi chính tả lịch sử của “referrer”). Nó có thể cung cấp địa chỉ tài liệu khởi tạo điều hướng hoặc request, ví dụ:

```http
GET /assets/chart.svg HTTP/1.1
Host: cdn.example.test
Referer: https://app.example.test/dashboard

```

`Referer` có thể **bị lược bỏ hoặc rút gọn** do `Referrer-Policy`, chính sách riêng tư, loại request hoặc trình duyệt; không được mặc định có đường dẫn đầy đủ. Server nên tránh ghi/log hoặc suy diễn dữ liệu cá nhân không cần thiết từ field này. Client không phải trình duyệt cũng có thể tự đặt giá trị tùy ý.

**Phân biệt nhanh:** `Origin` chỉ mang **origin**, không mang path/query; `Referer` có thể mang **URI tham chiếu** hoặc chỉ origin theo chính sách; `Host` mang **authority đích**.

### 2.4. `User-Agent` và Fetch Metadata là thông tin ngữ cảnh

`User-Agent` mô tả phần mềm client theo cách tự công bố. Nó hữu ích cho khả năng tương thích và chẩn đoán nhưng có thể bị sửa, bị làm giả hoặc bị giảm thông tin bởi trình duyệt.

Trình duyệt hiện đại có thể gửi những **Fetch Metadata request headers** như:

```http
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: cors
Sec-Fetch-Dest: empty

```

`Sec-Fetch-Site` cho biết mối quan hệ giữa nguồn khởi tạo và đích theo khái niệm *site* (ví dụ `same-origin`, `same-site`, `cross-site` hoặc `none`); `Sec-Fetch-Mode` và `Sec-Fetch-Dest` cung cấp thêm ngữ cảnh request. **Same-site khác same-origin**: hai subdomain có thể cùng site nhưng khác origin. Header này hỗ trợ chính sách phòng vệ cho web server, nhưng không thay thế xác thực, phân quyền hay token chống CSRF.

Không phải client nào cũng gửi `Sec-Fetch-*`. Một client server-to-server hoặc `curl` có thể không gửi chúng; server không được mặc nhiên kết luận request thiếu những header ấy là request hợp lệ hay bất hợp lệ nếu chưa có chính sách cụ thể.

### 2.5. IP nguồn và header chuyển tiếp qua proxy

Kết nối TCP/QUIC có địa chỉ peer, nhưng nếu client đi qua CDN, reverse proxy hoặc load balancer thì **server ứng dụng thường thấy IP của proxy**, không trực tiếp là IP người dùng.

```mermaid
flowchart LR
    A[Browser / HTTP client] --> B[CDN / Load balancer]
    B --> C[Reverse proxy]
    C --> D[Application]
    B -. Thông tin nguồn được chuẩn hóa bởi proxy .-> C
    C -. Forwarded / X-Forwarded-For nếu được cấu hình .-> D
```

Các hệ thống có thể sử dụng:

- `Forwarded: for=192.0.2.10;proto=https;host=api.example.test` — field chuẩn hóa để mô tả một số thông tin của chặng trước.
- `X-Forwarded-For: 192.0.2.10, 198.51.100.20` — quy ước phổ biến có thể chứa một chuỗi địa chỉ qua nhiều proxy.
- `X-Forwarded-Proto`, `X-Forwarded-Host` — quy ước phổ biến về scheme và host phía client.

**Không được tin các giá trị này nếu client có thể tự đặt chúng**. Ứng dụng cần biết **những proxy tin cậy nào** được phép bổ sung/sửa header, cách loại bỏ giá trị giả tại ranh giới, và cách chọn đúng hop. IP nguồn còn có thể đại diện cho NAT/VPN hoặc người dùng chung mạng; chỉ IP không chứng minh danh tính hay quyền của một tài khoản.

## 3. Loại dữ liệu mong muốn: content negotiation

**Content negotiation** là cơ chế client mô tả đặc điểm biểu diễn mà nó chấp nhận, còn server lựa chọn biểu diễn phù hợp cho response. Các header quan trọng gồm:

| Request field | Mô tả điều gì? | Ví dụ |
|---|---|---|
| `Accept` | Media type của **response** được chấp nhận. | `application/json`, `text/html` |
| `Accept-Language` | Ngôn ngữ ưu tiên của biểu diễn. | `vi, en;q=0.7` |
| `Accept-Encoding` | Content coding client có thể giải mã. | `br, gzip` |
| `Content-Type` | Media type của **request content** nếu client gửi body. | `application/json` |
| `Content-Encoding` | Content coding được áp dụng cho content client gửi. | `gzip` |

Hai dòng cuối mô tả **dữ liệu gửi lên**, không phải sự lựa chọn response. Đừng nhầm `Accept: application/json` với `Content-Type: application/json`.

### 3.1. `Accept` và media ranges

```http
GET /v1/reports/r-42 HTTP/1.1
Host: api.example.test
Accept: application/json, text/html;q=0.8, */*;q=0.1

```

Giải nghĩa:

- `application/json`: được chấp nhận, mức ưu tiên mặc định `q=1`.
- `text/html;q=0.8`: cũng chấp nhận HTML, với trọng số thấp hơn.
- `*/*;q=0.1`: có thể chấp nhận media type khác với mức ưu tiên thấp.

Giá trị `q` thường từ **0 đến 1**, với `q=0` có nghĩa **không chấp nhận** lựa chọn tương ứng. Server phải xét độ cụ thể của media range và các quy tắc so khớp, không đơn thuần sắp xếp chuỗi theo thứ tự chữ. Nếu `Accept` vắng mặt, client không nêu giới hạn media type trong field này; server có thể lựa chọn theo mặc định hoặc quy tắc endpoint.

Ví dụ hai client có thể yêu cầu **cùng target URI** nhưng thích hai biểu diễn:

```http
GET /v1/reports/r-42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
GET /v1/reports/r-42 HTTP/1.1
Host: api.example.test
Accept: text/csv

```

Nếu endpoint hỗ trợ cả JSON và CSV, server có thể trả media type tương ứng. Nếu không thể cung cấp loại biểu diễn đáp ứng ràng buộc, server có thể trả **`406 Not Acceptable`**. Theo ngữ nghĩa HTTP, server cũng có thể không tuân theo sở thích của client và trả một biểu diễn khác; hành vi cụ thể cần được tài liệu hóa và kiểm thử.

### 3.2. `Accept-Language` và sở thích ngôn ngữ

```http
GET /docs/getting-started HTTP/1.1
Host: docs.example.test
Accept-Language: vi-VN, vi;q=0.9, en;q=0.5

```

Client ưu tiên tiếng Việt vùng Việt Nam, sau đó tiếng Việt nói chung, rồi tiếng Anh. Đây là **sở thích thương lượng**, không phải cam kết server bắt buộc có bản dịch. Response có thể mang:

```http
HTTP/1.1 200 OK
Content-Language: vi
Content-Type: text/html; charset=utf-8
Vary: Accept-Language

```

Khối trên chỉ minh họa **các response headers**, chưa hiển thị body và framing đầy đủ. `Content-Language` mô tả ngôn ngữ dự kiến của biểu diễn; `Vary: Accept-Language` hướng dẫn cache phân biệt response khi server chọn bản ngôn ngữ dựa trên field này.

### 3.3. `Accept-Encoding` và nén nội dung

```http
GET /assets/app.js HTTP/1.1
Host: cdn.example.test
Accept-Encoding: br, gzip

```

Server có thể chọn `Content-Encoding: br` (Brotli), `gzip` hoặc trả không nén tùy khả năng và quy tắc thương lượng. `Accept-Encoding` **không phải TLS**, và `Content-Encoding` là cách mã hóa **biểu diễn**, khác với `Transfer-Encoding: chunked` dùng cho **framing của HTTP/1.1**.

Nếu content coding được dùng để chọn biến thể có thể cache, response thường cần thông tin `Vary: Accept-Encoding` phù hợp. Với các công cụ dòng lệnh, hãy dùng khả năng giải nén của client thay vì coi body nén là văn bản có thể đọc trực tiếp.

### 3.4. `Content-Type` của request và lỗi `415`

Giả sử endpoint nhận JSON để tạo báo cáo:

```http
POST /v1/reports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/pdf
Content-Length: 16

{"query":"http"}
```

`Content-Type: application/json` nói về **body đang gửi lên**; `Accept: application/pdf` nói về **response mong nhận**. Body JSON ASCII có 16 byte.

Nếu API không hỗ trợ JSON làm request content, server có thể trả **`415 Unsupported Media Type`**. Nếu server hỗ trợ request content nhưng không tạo được response PDF theo ràng buộc client, có thể trả **`406 Not Acceptable`**. Hai tình huống không thể chẩn đoán chỉ bằng cách nhìn `Content-Type` hoặc `Accept` riêng rẽ.

## 4. Content negotiation ảnh hưởng thế nào đến cache?

Khi response thay đổi dựa trên request headers, cache cần biết các trường nào đã tham gia lựa chọn biểu diễn. `Vary` là **response field** giúp phân biệt các response được thương lượng:

```http
GET /docs/start HTTP/1.1
Host: docs.example.test
Accept: text/html
Accept-Language: vi

```

Response có thể chứa:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Cache-Control: public, max-age=300
Vary: Accept-Language, Accept

```

Ví dụ chỉ hiển thị response headers. Một client khác yêu cầu `Accept-Language: en` có thể nhận nội dung khác nếu server có bản dịch tiếng Anh. **`Vary` không thay đổi target URI**; nó mô tả những request fields cần xét khi quyết định một response đã lưu có thể tái sử dụng hay không.

Nếu server trả `Access-Control-Allow-Origin` phụ thuộc `Origin`, có thể cần thêm **`Vary: Origin`** để tránh phục vụ nhầm response headers CORS qua shared cache. Khi response cá nhân hóa theo token/cookie, phải áp dụng **chính sách cache riêng tư phù hợp**; không cho rằng chỉ cần `Vary: Authorization` là dữ liệu người dùng đã được bảo vệ. Có thể chọn `Cache-Control: private` hoặc `no-store` theo yêu cầu nghiệp vụ và chính sách HTTP.

## 5. Thông tin xác thực: ai đang gọi và có quyền gì?

**Authentication (xác thực)** trả lời “người gửi hoặc thực thể được nhận diện là ai?”. **Authorization (phân quyền)** trả lời “thực thể đó được phép thực hiện thao tác nào đối với tài nguyên nào?”.

Ví dụ: một token hợp lệ cho user A không đồng nghĩa user A được đọc `/users/B/transactions`. Server phải kiểm tra quyền **trên từng tài nguyên và thao tác**, kể cả khi request đã vượt qua bước authentication.

### 5.1. `Authorization` mang credentials của client

Thông thường:

```http
GET /v1/me HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Accept: application/json

```

`Authorization` truyền thông tin chứng thực cho origin server theo một **authentication scheme**. Hai scheme thường gặp:

| Scheme | Hình thức | Lưu ý |
|---|---|---|
| **Bearer** | `Authorization: Bearer <token>` | Ai sở hữu token hợp lệ có thể sử dụng quyền gắn với token trong phạm vi hệ thống; phải bảo vệ token như bí mật. |
| **Basic** | `Authorization: Basic <base64-credentials>` | Base64 **không phải mã hóa bảo mật**; chỉ dùng trên kết nối được bảo vệ thích hợp, thường là HTTPS. |

Không phải mọi access token đều là JWT: token có thể là chuỗi opaque hoặc có định dạng khác. Chỉ đọc chuỗi token hoặc decode payload JWT **không xác minh được chữ ký, hiệu lực, issuer, audience hay quyền**. Server phải xác thực token theo giao thức/hợp đồng của hệ thống, kiểm tra hạn dùng và quy tắc phân quyền.

**Tránh đưa bearer token vào path, query hoặc body chỉ vì tiện truyền.** URL dễ xuất hiện trong lịch sử, proxy access log hoặc liên kết được chia sẻ. Header cũng có thể bị log nếu cấu hình sai, nên cần HTTPS, redaction, giới hạn thời hạn token và cách thu hồi/đổi token phù hợp.

### 5.2. Phản hồi `401` là một authentication challenge

Nếu tài nguyên yêu cầu credentials và request chưa có hoặc credentials không hợp lệ, server thường trả **`401 Unauthorized`** với một hoặc nhiều challenge trong `WWW-Authenticate`:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Content-Length: 0

```

`401` có tên lịch sử “Unauthorized” nhưng về ngữ nghĩa nói rằng request **thiếu credentials hợp lệ để xác thực** cho tài nguyên đích. Server trả `401` phải kèm một `WWW-Authenticate` challenge áp dụng cho tài nguyên. Với bearer token, response có thể kèm thêm chi tiết lỗi phù hợp cơ chế Bearer, nhưng tránh tiết lộ thông tin nhạy cảm.

**`403 Forbidden`** có nghĩa server hiểu request nhưng **từ chối thực hiện**. Nó thường được dùng khi client đã được nhận diện nhưng không đủ quyền, hoặc bị chính sách từ chối; không có yêu cầu rằng mọi `403` đều phải đi sau xác thực thành công.

| Tình huống | Status thường gặp | Client nên làm gì? |
|---|---|---|
| Không có credentials khi endpoint yêu cầu Bearer | `401` + `WWW-Authenticate` | Thực hiện quy trình đăng nhập/lấy token thích hợp. |
| Token đã hết hạn hoặc không hợp lệ | `401` (có thể kèm mô tả Bearer challenge) | Làm mới/đăng nhập lại theo hợp đồng, tránh retry vô hạn. |
| Token hợp lệ nhưng không được đọc tài nguyên | `403` hoặc `404` theo chính sách ẩn tài nguyên | Kiểm tra quyền và đối tượng đích; không tự đổi Host/Origin để vượt quyền. |
| HTTP forward proxy yêu cầu xác thực riêng | `407 Proxy Authentication Required` | Dùng challenge `Proxy-Authenticate` và credentials cho proxy theo chính sách. |

### 5.3. Xác thực proxy khác xác thực origin server

Khi client đi qua HTTP forward proxy cần xác thực, proxy có thể phản hồi:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corp-proxy"
Content-Length: 0

```

Client sử dụng **`Proxy-Authorization`** để trình credentials cho proxy, khác với `Authorization` dành cho origin server. Không trộn lẫn hai phạm vi; đặc biệt khi dùng HTTPS qua `CONNECT`, proxy và origin là hai bên có trách nhiệm khác nhau. Proxy phải xử lý credentials của mình an toàn và không tùy tiện chuyển chúng thành credentials cho origin.

### 5.4. Cookie phiên và CSRF

Nhiều ứng dụng web không gửi Bearer token bằng JavaScript mà sử dụng **cookie phiên**:

```http
GET /account HTTP/1.1
Host: app.example.test
Cookie: session=SESSION_REDACTED

```

Browser tự gửi cookie phù hợp theo domain, path, bảo mật và chính sách `SameSite`/credentials. Server dùng cookie để tra cứu hoặc xác minh phiên, sau đó kiểm tra quyền. Phần lớn ứng dụng nên dùng thuộc tính cookie như **`Secure`**, **`HttpOnly`**, **`SameSite`** theo nhu cầu, nhưng chúng phục vụ các cơ chế khác nhau:

- `Secure` hạn chế cookie gửi qua kết nối không bảo vệ theo chính sách trình duyệt.
- `HttpOnly` hạn chế JavaScript truy cập cookie; không ngăn việc browser gửi cookie trong HTTP request.
- `SameSite` giúp giới hạn cookie trong một số ngữ cảnh cross-site; phải hiểu cách hoạt động của `Lax`, `Strict`, `None` và hành vi trình duyệt.

Với xác thực dựa trên cookie, cần thiết kế phòng vệ **CSRF** cho các thao tác thay đổi trạng thái (ví dụ CSRF token, kiểm tra Origin/Referer đáng tin cậy và SameSite tùy mô hình). **CORS không phải cơ chế xác thực và không thay thế CSRF protection**: chặn JavaScript đọc response không đồng nghĩa đã ngăn browser gửi request gây tác động.

## 6. CORS: server có cho phép JavaScript từ một origin khác đọc response?

Giả sử frontend tại `https://app.example.test` gọi API `https://api.example.test`. Hai URL khác **origin** vì hostname khác, dù có thể cùng **site** theo quy tắc đăng ký miền.

**CORS (Cross-Origin Resource Sharing)** là giao thức phối hợp giữa browser và server để quyết định **script chạy từ origin này có được truy cập response của origin khác hay không**. CORS **không kiểm tra quyền người dùng**, và client ngoài browser như `curl` không tự động bị browser CORS policy giới hạn.

### 6.1. Một request CORS đơn giản

Browser có thể gửi:

```http
GET /v1/public-catalog HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: application/json

```

Server cho phép frontend đọc response bằng header như:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json
Content-Length: 11

{"ok":true}
```

Nếu response thiếu header CORS phù hợp, browser có thể **không cho JavaScript đọc response**, dù server đã xử lý request và trả status ở tầng mạng. Vì vậy một thông báo “CORS error” trong DevTools **không tự chứng minh request chưa đến backend**.

Nếu response CORS dùng `Access-Control-Allow-Origin: *`, nó phù hợp với một số tài nguyên công khai **không có credentialed CORS access**. Với request dùng cookies hoặc cơ chế browser credentials cần cho phép đọc response, **không được kết hợp wildcard `*` với credentials**. Server cần chỉ định origin cụ thể và `Access-Control-Allow-Credentials: true` khi sử dụng credentials theo quy tắc CORS.

### 6.2. Preflight với `OPTIONS`

Một cross-origin request gửi JSON với `Authorization` có thể cần **preflight**. Browser gửi `OPTIONS` trước:

```http
OPTIONS /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type

```

Server có thể cho phép bằng:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin

```

Sau khi browser xác định preflight hợp lệ, nó mới gửi request thực tế:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer TOKEN_REDACTED
Content-Type: application/json
Content-Length: 13

{"name":"An"}
```

Preflight hỏi **method/header có được dùng cho cross-origin request hay không**, không chứng minh user có quyền tạo đơn. Server vẫn phải kiểm tra Bearer token và quyền đối với request POST. Preflight thường **không mang credentials của request thực tế** theo quy tắc browser; API gateway phải xử lý OPTIONS theo chính sách CORS mà không đòi cùng credentials từ preflight.

**Đừng nhầm `OPTIONS` trong CORS preflight với mọi request OPTIONS khác**: đây là một trường hợp dùng `OPTIONS` với `Origin` và `Access-Control-Request-*` do browser tạo. `OPTIONS *` trong HTTP/1.1 lại là yêu cầu ở cấp server nói chung, không phải preflight cho một API path.

### 6.3. CORS và cookie

Nếu JavaScript dùng `fetch` với `credentials: "include"` để gửi cookie tới API khác origin, server phải cho phép credentialed cross-origin access bằng cách trả **`Access-Control-Allow-Credentials: true`** và **`Access-Control-Allow-Origin` là origin cụ thể**, không phải wildcard. Cookie còn phải phù hợp với `SameSite`, `Secure`, domain/path và chính sách browser; chỉ thêm header CORS chưa đủ làm cookie được gửi.

Trường hợp API dùng Bearer token trong `Authorization`, request thường cần preflight do header này không thuộc danh sách CORS-safelisted request headers. Server phải cho phép header tương ứng bằng `Access-Control-Allow-Headers`; **không nên suy luận mọi yêu cầu Bearer token luôn cần cookie credentials**.

## 7. Một luồng xử lý request tổng hợp

```mermaid
sequenceDiagram
    participant B as Browser tại app.example.test
    participant P as CDN / Gateway
    participant A as API tại api.example.test
    B->>P: GET /v1/reports/r-42, Origin, Accept, Authorization
    P->>A: Chuyển request hợp lệ đến API
    Note over A: Xác định target URI và route
    Note over A: Xác thực credentials, kiểm tra quyền tài nguyên
    Note over A: Chọn media type/ngôn ngữ được hỗ trợ
    A-->>P: HTTP status + response fields + content
    P-->>B: Response có/không có CORS headers phù hợp
    Note over B: Browser áp dụng CORS trước khi script truy cập response
```

Sơ đồ là **luồng khái niệm**; thứ tự kiểm tra thực tế có thể thay đổi theo framework/gateway. Một API có thể từ chối request không có quyền **trước** khi thương lượng media type; nó cũng có thể trả lỗi CORS vì response lỗi thiếu header cần thiết. Khi debug, phải kiểm tra **đường đi mạng, server status và giới hạn đọc response của browser** riêng biệt.

| Câu hỏi | Nơi thường tìm câu trả lời |
|---|---|
| Request đang đến server nào? | Target URI, `Host`/`:authority`, cấu hình proxy/TLS. |
| Request được khởi tạo từ trang nào? | `Origin`, `Referer` khi có, `Sec-Fetch-*`. |
| Nguồn IP thực ở đâu? | Địa chỉ peer, log proxy, `Forwarded` đáng tin cậy. |
| Client thích định dạng nào? | `Accept`, `Accept-Language`, `Accept-Encoding`. |
| Request body là loại gì? | `Content-Type`, `Content-Encoding` và schema API. |
| Người gửi đã được xác thực chưa? | `Authorization`, cookie/phiên hoặc phương thức xác thực được hệ thống hỗ trợ. |
| Người gửi có được đọc/sửa tài nguyên không? | Chính sách phân quyền ở API; header tự gửi không đủ. |
| JavaScript có được đọc response cross-origin không? | `Origin` và các `Access-Control-Allow-*` trong response, cùng browser policy. |

## 8. Thực hành với `curl`

Các ví dụ dùng API thử nghiệm do bạn kiểm soát tại `http://localhost:8080`. Không có server sẵn đồng nghĩa lệnh sẽ không thành công; đây là các mẫu để đọc cách client tạo request. Không dùng token thật trong lệnh ví dụ hoặc đầu ra được chia sẻ.

### 8.1. Thương lượng response

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json, text/plain;q=0.5' \
  -H 'Accept-Language: vi, en;q=0.7' \
  'http://localhost:8080/v1/reports/r-42'
```

Quan sát request headers và response `Content-Type`, `Content-Language`, `Vary`. Nếu server luôn trả JSON, có thể endpoint chỉ hỗ trợ JSON chứ không thực hiện thương lượng nhiều media type.

### 8.2. Truyền Bearer credentials qua header

```bash
curl --http1.1 -i \
  -H 'Accept: application/json' \
  -H 'Authorization: Bearer TEST_TOKEN_ONLY' \
  'http://localhost:8080/v1/me'
```

Token `TEST_TOKEN_ONLY` là placeholder, nên kết quả có thể là `401` nếu backend đang yêu cầu xác thực thật. Khi kiểm tra hệ thống thực tế, không đưa token vào lịch sử shell, tài liệu, ảnh chụp hoặc log vô tình; ưu tiên cách cung cấp secrets an toàn của môi trường.

### 8.3. Minh họa Origin/CORS và giới hạn của curl

```bash
curl --http1.1 -i -v \
  -H 'Origin: https://app.example.test' \
  -H 'Accept: application/json' \
  'http://localhost:8080/v1/public-catalog'
```

Bạn có thể quan sát `Access-Control-Allow-Origin` nếu server được cấu hình CORS. **`curl` không thực thi chính sách CORS giống browser**: dù thiếu header cho phép, curl vẫn có thể đọc response bình thường. Muốn kiểm tra đầy đủ CORS cần kiểm tra thêm luồng browser.

### 8.4. Mô phỏng preflight

```bash
curl --http1.1 -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  'http://localhost:8080/v1/orders'
```

Đọc các field `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, `Access-Control-Allow-Origin` trong response. `curl` chỉ **mô phỏng** preflight; nó không tự thực hiện bước gửi POST tiếp theo sau khi phân tích CORS.

### 8.5. Xem chi tiết một response `401`

```bash
curl --http1.1 -i \
  -H 'Accept: application/json' \
  'http://localhost:8080/v1/me'
```

Với endpoint bảo vệ bằng Bearer, server có thể trả `401` và `WWW-Authenticate: Bearer ...`. Nếu server trả `403` hoặc `404`, cần đối chiếu chính sách bảo mật và định tuyến; không suy đoán ngay đó là lỗi CORS hay sai `Accept`.

## 9. Java Spring Boot: trách nhiệm của từng lớp

Trong một dịch vụ Spring Boot, các yêu cầu liên quan bài này thường được xử lý ở **các lớp khác nhau**:

| Chức năng | Thành phần ứng dụng thường dùng |
|---|---|
| Chọn route và media type response | Spring MVC `@GetMapping` với `produces`, message converters. |
| Đọc sở thích ngôn ngữ | `Accept-Language`, locale resolver hoặc `Locale` theo cấu hình. |
| Xác thực Bearer/cookie và kiểm tra quyền | Spring Security filter chain, authentication provider, authorization rules. |
| Áp dụng CORS | CORS configuration tích hợp với Spring Security và MVC. |
| Tin các header proxy | Cấu hình forwarding và danh sách trusted proxies ở gateway/ứng dụng. |
| Cache biến thể response | Cache-Control, Vary và cấu hình các tầng CDN/proxy. |

Ví dụ controller minh họa việc **đọc ngôn ngữ** và **chọn media type response**:

```java
@RestController
@RequestMapping("/v1/reports")
class ReportController {
    private final ReportService service;

    ReportController(ReportService service) {
        this.service = service;
    }

    @GetMapping(path = "/{reportId}", produces = "application/json")
    ReportView get(
            @PathVariable String reportId,
            @RequestHeader(name = "Accept-Language", required = false)
            String acceptLanguage) {
        return service.loadVisibleReport(reportId, acceptLanguage);
    }
}
```

`ReportService` và `ReportView` là các kiểu ứng dụng giả định. Cách chọn locale chỉ từ một chuỗi header cần được triển khai theo parser/policy phù hợp, không nên tự tách `Accept-Language` bằng phép cắt chuỗi đơn giản. **`produces = "application/json"` không tự thêm bản dịch**, và controller **không thực hiện xác thực/phân quyền** chỉ nhờ đọc header. Một ứng dụng thật cần Spring Security hoặc cơ chế tương đương, kiểm tra user/token trong service, cấu hình CORS và cache tương thích.

**Không tự phân quyền dựa trên `Origin`, `Referer` hoặc `User-Agent`**. Đối với Spring Security, hãy cấu hình thứ tự xử lý CORS phù hợp để browser preflight được tiếp nhận đúng; các request thực tế vẫn phải đi qua authentication và authorization.

## 10. Chẩn đoán lỗi theo nhóm thông tin

| Triệu chứng | Nguyên nhân cần kiểm tra | Lưu ý |
|---|---|---|
| Browser báo “CORS error” nhưng curl đọc được response | Thiếu/sai `Access-Control-Allow-Origin`, preflight thất bại, credentials policy. | Server có thể **đã xử lý request**; kiểm tra DevTools Network và response thực. |
| Request gửi POST JSON bị `415` | `Content-Type` sai hoặc server không hỗ trợ kiểu request content. | `Accept` không thay thế `Content-Type`. |
| Request nhận `406` | `Accept` không phù hợp các media type endpoint có thể trả. | Server cũng có thể chọn trả biểu diễn khác theo policy. |
| Endpoint trả `401` | Thiếu/sai/hết hạn credentials; kiểm tra `WWW-Authenticate`. | Không sửa bằng cách thay `Origin`. |
| Endpoint trả `403` | Bị chính sách từ chối hoặc thiếu quyền trên tài nguyên. | Token hợp lệ không bảo đảm quyền với mọi object. |
| Proxy trả `407` | Proxy yêu cầu chứng thực qua `Proxy-Authenticate`. | Phân biệt với `401` của origin server. |
| Hai người dùng thấy sai dữ liệu từ cache | Cache key, `Vary`, chính sách `private`/`no-store`, Authorization/cookie. | Không cache nhầm dữ liệu riêng tư trong shared cache. |
| Server ghi IP của load balancer thay vì client | Cấu hình `Forwarded`/`X-Forwarded-For` và trusted proxy. | Không tin IP từ header tùy ý của client. |
| Chỉ một số ngôn ngữ được hiển thị | `Accept-Language`, `Content-Language`, bản dịch có sẵn và `Vary`. | Language preference không buộc server có mọi bản dịch. |
| Không nhận được HTTP status | DNS, TLS, timeout hoặc lỗi truyền tải. | Lỗi xảy ra trước response không phải lúc nào cũng là auth/CORS. |

Một quy trình debug thực tế:

1. Xác định **target URI, method và authority**; kiểm tra client có gọi đúng API và proxy route không.
2. Xác định **nguồn/ngữ cảnh**: browser hay server-to-server, `Origin` có được gửi hay không, có preflight không.
3. Xem **`Accept`/`Content-Type`/`Content-Encoding`**, đối chiếu với loại request body và response được hỗ trợ.
4. Kiểm tra **authentication/authorization**: `Authorization` hoặc cookie, response `401`/`403`/`407` và các challenge.
5. Kiểm tra **status thực từ mạng**, CORS response headers và khả năng browser truy cập response như hai bước riêng.
6. Nếu request qua CDN/proxy, xem **`Vary`, cache directives, trusted forwarding headers**; che token, cookie và dữ liệu riêng tư trước khi chia sẻ trace.

## 11. Bài tập áp dụng và đáp án

### Bài 1 — Phân biệt nguồn và đích

```http
GET /v1/me HTTP/1.1
Host: api.example.test
Origin: https://portal.example.test
Referer: https://portal.example.test/home

```

Đâu là đích HTTP? Đâu là nguồn ngữ cảnh? Có thể từ đây xác thực người dùng không?

**Đáp án:** Đích là `api.example.test`; nguồn ngữ cảnh được khai báo là origin `https://portal.example.test`, còn `Referer` cho biết URI tham chiếu theo policy. Không đủ để xác thực hay phân quyền; đó là các HTTP fields có thể thiếu hoặc bị client ngoài browser giả mạo.

### Bài 2 — Gửi JSON nhưng muốn nhận PDF

Client gửi JSON yêu cầu tạo báo cáo và muốn nhận PDF. Đặt media type nào vào `Accept` và media type nào vào `Content-Type`?

**Đáp án:** `Content-Type: application/json` mô tả request body; `Accept: application/pdf` mô tả response client mong muốn. `415` thường liên quan media type của request không được hỗ trợ; `406` thường liên quan response không phù hợp thương lượng.

### Bài 3 — Language negotiation và cache

Hai người dùng gọi cùng `GET /docs/start` nhưng một người gửi `Accept-Language: vi`, người kia gửi `Accept-Language: en`. Server trả hai ngôn ngữ khác nhau. Cần kiểm tra response field nào để cache không trộn hai bản?

**Đáp án:** `Vary: Accept-Language` khi biểu diễn phụ thuộc field này. `Content-Language` giúp mô tả ngôn ngữ response nhưng **không thay thế `Vary`**.

### Bài 4 — `401` khác `403` và `407`

Hãy ghép ba tình huống: token chưa được cung cấp cho API, token hợp lệ nhưng thiếu quyền đọc báo cáo, proxy yêu cầu client xác thực trước khi chuyển request.

**Đáp án:** Thiếu credentials API thường nhận `401` và `WWW-Authenticate`; không đủ quyền thường nhận `403` theo policy; proxy cần credentials riêng thường trả `407` và `Proxy-Authenticate`.

### Bài 5 — CORS có phải xác thực không?

Server trả `Access-Control-Allow-Origin: https://app.example.test`. JavaScript trên origin này gọi `GET /v1/admin`. Chỉ header CORS đó có đủ cho phép đọc dữ liệu admin không?

**Đáp án:** Không. Header CORS quyết định điều kiện browser cho script truy cập response cross-origin; server vẫn phải xác thực người dùng và kiểm tra quyền đối với `/v1/admin`. Origin được phép không đồng nghĩa user được phép.

### Bài 6 — CORS preflight

Browser chuẩn bị gửi cross-origin `POST` với `Content-Type: application/json` và `Authorization: Bearer ...`. Browser có thể gửi request nào trước? Request đó chứng minh token hợp lệ chưa?

**Đáp án:** Có thể gửi `OPTIONS` preflight với `Origin`, `Access-Control-Request-Method: POST` và `Access-Control-Request-Headers: authorization, content-type`. Preflight chỉ xin phép dùng method/headers qua CORS; nó không xác thực token của request thực tế.

### Bài 7 — Địa chỉ IP qua proxy

Ứng dụng thấy `X-Forwarded-For: 192.0.2.10` và dùng ngay để quyết định người dùng có ở mạng nội bộ không. Rủi ro là gì?

**Đáp án:** Nếu header không do proxy tin cậy kiểm soát, client có thể làm giả IP. Cần định nghĩa trusted proxy hops, loại bỏ header đầu vào không đáng tin và kiểm soát quyền bằng xác thực phù hợp thay vì dựa vào IP tự khai.

### Bài 8 — Bearer token trong query

Một client gửi `GET /v1/me?token=secret123` để tiện test. Có nên chuyển token vào `Origin` hoặc `Referer` để tránh URL không?

**Đáp án:** Không. `Origin` và `Referer` phục vụ ngữ cảnh nguồn gọi, không dùng để mang credentials. Với API sử dụng Bearer, gửi token trong `Authorization` qua HTTPS và che dữ liệu nhạy cảm trong log. Tránh lưu token thật trong URL hoặc lệnh test được chia sẻ.

### Bài 9 — Cookie, CORS và CSRF

Một SPA dùng cookie phiên và gọi cross-origin API bằng `fetch` với `credentials: "include"`. Có chỉ cần `Access-Control-Allow-Origin: *` để đọc dữ liệu và chống CSRF?

**Đáp án:** Không. Credentialed CORS access cần origin được cho phép cụ thể, `Access-Control-Allow-Credentials: true` và cookie phù hợp với chính sách browser. Bảo vệ CSRF cần biện pháp riêng phù hợp cho thao tác thay đổi trạng thái; CORS không tự ngăn request gây tác động.

## 12. Checklist khi thiết kế và đọc HTTP request

| Câu hỏi | Kỳ vọng đúng |
|---|---|
| Có phân biệt **đích** với **nguồn** không? | `Host`/`:authority` là đích; `Origin`/`Referer` cung cấp ngữ cảnh nguồn nếu có. |
| Có xem các header nguồn là chứng cứ danh tính không? | Không; authentication và authorization được kiểm tra riêng. |
| Có tin IP chuyển tiếp từ bất kỳ client nào không? | Không; chỉ tin metadata được quản lý bởi proxy đã xác định. |
| Có dùng đúng media type field? | `Accept` cho response mong muốn; `Content-Type` cho request content gửi lên. |
| Cache có phân biệt các biến thể thương lượng không? | `Vary` và cache policy phản ánh `Accept`/language/encoding/Origin khi có ảnh hưởng. |
| Credentials được gửi bằng cơ chế phù hợp không? | Bearer/Basic/cookie theo chính sách, dùng TLS và không log secrets. |
| Có phân biệt `401`, `403` và `407` không? | Có; challenge origin/proxy và chính sách phân quyền không bị lẫn. |
| Browser CORS có được kiểm tra ở cả preflight lẫn actual response không? | Có; yêu cầu thực tế vẫn được xác thực và phân quyền. |
| Có bảo vệ CSRF khi xác thực qua cookie không? | Có; CORS một mình không thay thế phòng vệ CSRF. |
| HTTP/1.1 và HTTP/2/3 có cùng ngữ nghĩa header không? | Có, dù request-line, pseudo-header và framing khác nhau. |

## Ghi nhớ

**Thông tin nguồn gọi** (`Origin`, `Referer`, `Sec-Fetch-*`, metadata proxy) giúp nhận diện ngữ cảnh; nó **không thay thế xác thực**. **Thông tin loại dữ liệu mong muốn** (`Accept`, `Accept-Language`, `Accept-Encoding`) là cơ sở thương lượng response; `Content-Type` lại mô tả request content. **Thông tin xác thực** (`Authorization` hoặc cookie phiên) giúp server nhận diện người gọi, nhưng **phân quyền vẫn phải được kiểm tra trên từng tài nguyên**.

Đọc các nhóm thông tin này cùng **method, target URI, response status, cache policy và ngữ cảnh browser/proxy** mới có thể giải thích đầy đủ hành trình HTTP request–response. Khi có vấn đề, hãy tách **HTTP status từ server**, **chính sách CORS của browser**, **lựa chọn biểu diễn** và **kiểm tra quyền** thành những nguyên nhân độc lập để chẩn đoán chính xác.

**Tài liệu chuẩn tham khảo:** RFC 9110 (*HTTP Semantics*: fields, content negotiation, authentication và status codes); RFC 9111 (*HTTP Caching*); RFC 9112 (*HTTP/1.1*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 6454 (*The Web Origin Concept*); RFC 7239 (*Forwarded HTTP Extension*); RFC 6750 (*OAuth 2.0 Bearer Token Usage*); RFC 7617 (*Basic HTTP Authentication*); RFC 6265 (*HTTP State Management Mechanism*). Với CORS và Fetch Metadata, xem thêm đặc tả Fetch của WHATWG.
