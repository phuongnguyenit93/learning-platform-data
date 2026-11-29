# Authorization, Cookie và Set-Cookie: các vai trò khác nhau

Trong một lần đăng nhập hoặc gọi API, bạn có thể nhìn thấy cả ba trường HTTP **`Authorization`**, **`Cookie`** và **`Set-Cookie`**. Chúng đều có thể liên quan đến danh tính hoặc phiên làm việc, nhưng **không có cùng chức năng, không đi cùng chiều và không có cùng quy tắc xử lý**. Nhầm lẫn các trường này dễ gây lỗi đăng nhập, sai cookie, rò rỉ token, cache nhầm dữ liệu người dùng hoặc lỗ hổng truy cập.

Bài thuộc chương **Trường HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình từ URL, method, header và body của request đến status, header và body của response, ta sẽ dùng ba trường này để phân tích một phiên đăng nhập, lời gọi API, proxy, redirect, cache và những giới hạn tin cậy giữa client–server.

Sau bài học, bạn có thể:

- Phân biệt vai trò, chiều gửi và cấu trúc giá trị của `Authorization`, `Cookie` và `Set-Cookie`.
- Giải thích mối quan hệ giữa `401 Unauthorized`, `WWW-Authenticate`, `Authorization`, `403 Forbidden` và xác thực qua proxy.
- Đọc đúng thuộc tính cookie: `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, `Expires` và `Max-Age`.
- Hiểu vì sao cookie có thể được browser gửi tự động, trong khi Bearer token trong `Authorization` thường cần client thiết lập rõ ràng.
- Tránh gộp các dòng `Set-Cookie` bằng dấu phẩy, phân biệt header name với cú pháp giá trị và tính đến HTTP/2–HTTP/3.
- Xây logic cache, CORS, redirect và bảo vệ phiên không dựa vào việc chỉ thấy một header.

## 1. Sơ đồ luồng: ai gửi trường nào và vào lúc nào?

Hãy xem luồng web đơn giản: client đăng nhập, server tạo phiên, client dùng phiên đó ở request sau.

~~~mermaid
sequenceDiagram
    participant C as Client/Browser
    participant S as Origin server
    C->>S: POST /login (credentials trong request body)
    S-->>C: 200 OK + Set-Cookie: sid=...; HttpOnly; Secure
    Note over C: Lưu cookie nếu chính sách cho phép
    C->>S: GET /account + Cookie: sid=...
    S-->>C: 200 OK + dữ liệu tài khoản
~~~

Một luồng API dùng Bearer token lại thường có dạng:

~~~http
GET /api/account HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN
Accept: application/json

~~~

**Ba trường không tạo thành một chuỗi bắt buộc**. Ứng dụng có thể dùng HTTP authentication, cookie session, hoặc cả hai theo chính sách. Cookie có thể lưu lựa chọn giao diện mà hoàn toàn không dùng để đăng nhập. Một Bearer token cũng có thể được lưu bên ngoài cookie.

### 1.1. Bảng phân biệt nhanh

| Trường | Chiều thường gặp | Nội dung chính | Bên nào thường tạo? | Bên nào xử lý? |
|---|---|---|---|---|
| `Authorization` | **Request** | Thông tin xác thực (*credentials*) theo một authentication scheme, chẳng hạn `Bearer` hoặc `Basic` | Client hoặc HTTP library được cấu hình | Server/resource cần xác thực |
| `Cookie` | **Request** | Danh sách cookie-pair như `sid=abc; theme=dark` | User agent/browser chọn từ kho cookie; client khác có thể tự dựng | Server nhận request |
| `Set-Cookie` | **Response** | Chỉ dẫn tạo/cập nhật/xóa **một cookie** cùng thuộc tính | Server gửi response | User agent xử lý và lưu khi phù hợp |

Một trường thuộc request không phải lúc nào cũng “đáng tin”, và một trường xuất hiện trong response không phải lúc nào cũng khiến browser lưu thành công. Phải xét **nguồn**, **đích**, **cơ chế xác thực**, **chính sách cookie**, **status/method** và **bối cảnh HTTPS/CORS**.

## 2. `Authorization`: thông tin xác thực mà request cung cấp

`Authorization` là **request field** chứa credentials cho cơ chế HTTP authentication áp dụng với tài nguyên đích. Dạng khái quát:

~~~http
Authorization: <scheme> <credentials>
~~~

Ví dụ:

~~~http
Authorization: Bearer REDACTED_TOKEN
~~~

`Bearer` là tên scheme; phần sau là token (đã che ở ví dụ). Server phải **xác thực và kiểm tra quyền** của token theo hệ thống mình dùng. Việc request có field `Authorization` **không tự chứng minh** credentials hợp lệ, còn hiệu lực hoặc có quyền truy cập tài nguyên.

### 2.1. Bearer token: ai có token thường có thể dùng token

Một request API:

~~~http
GET /orders/17 HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN
Accept: application/json

~~~

Server có thể kiểm tra token qua chữ ký/mã hóa, tra cứu phiên hoặc dịch vụ định danh, rồi kiểm tra *scope*, đối tượng, tenant và quyền trên `/orders/17`. **Không được nhầm xác thực token với ủy quyền đối với từng tài nguyên.**

Bearer token thường hoạt động theo nguyên tắc: ai nắm được token hợp lệ có thể dùng nó, trừ khi giao thức/triển khai có cơ chế ràng buộc bổ sung. Vì vậy:

- Dùng **HTTPS** cho luồng mang credentials và token; không gửi qua kênh không bảo vệ.
- Không ghi token nguyên vẹn vào log, URL, analytics hoặc thông báo lỗi.
- Có cơ chế hạn sử dụng, thu hồi/đổi token và giới hạn quyền phù hợp.
- Kiểm tra audience, issuer, scope, thời gian hiệu lực, chữ ký... **nếu loại token cụ thể yêu cầu**.
- Không cho rằng mọi Bearer token đều là JWT; token có thể là chuỗi opaque do server tự quản lý.

### 2.2. Basic authentication không mã hóa mật khẩu

~~~http
Authorization: Basic dXNlcjpwYXNz
~~~

Phần sau `Basic` là dữ liệu Base64 minh họa cho chuỗi `user:pass` (cú pháp chi tiết và character encoding theo Basic authentication). **Base64 chỉ là cách biểu diễn byte, không phải encryption**. Người đọc được header có thể giải mã nó để lấy dữ liệu. Basic authentication không nên dùng qua HTTP không bảo vệ; phải dựa vào TLS và chính sách bảo vệ credentials.

So sánh nhanh:

| Scheme | Credentials có nghĩa gì? | Điều cần tránh |
|---|---|---|
| `Basic` | Username/password được mã hóa Base64 theo quy tắc Basic | Nhầm Base64 là mã hóa bảo mật |
| `Bearer` | Token truy cập dạng bearer | Rò token và xem token như quyền vĩnh viễn |
| Scheme khác | Có cơ chế/định dạng do đặc tả scheme định nghĩa | Tự suy cú pháp mọi scheme giống Basic hoặc Bearer |

**Tên scheme** không phân biệt hoa–thường theo quy tắc HTTP authentication. Tuy vậy, **byte credentials** là dữ liệu có ngữ nghĩa riêng, không được tự đổi chữ hoa–thường hoặc chỉnh sửa khoảng trắng bên trong token.

### 2.3. `401`, `WWW-Authenticate` và `403`

Khi request chưa có credentials hoặc credentials không hợp lệ, server có thể trả:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="reports"
Content-Length: 0

~~~

`WWW-Authenticate` là **response field** chứa một hoặc nhiều challenge, cho biết cách client có thể xác thực với tài nguyên. `Authorization` là **request field** chứa credentials gửi lại sau đó, nếu client có/được phép dùng.

~~~http
GET /reports HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN

~~~

Nếu credentials được xác thực nhưng chủ thể không có quyền với tài nguyên, status thích hợp thường là **`403 Forbidden`**. Trong thực tế, lựa chọn 401/403 còn tùy chính sách che giấu tài nguyên và cơ chế auth; đừng chỉ nhìn một header để quyết định tình trạng người dùng.

| Trường/status | Chiều | Vai trò |
|---|---|---|
| `WWW-Authenticate` | Response | Challenge cho HTTP authentication |
| `Authorization` | Request | Credentials ứng với scheme |
| `401 Unauthorized` | Response status | Request chưa có credentials hợp lệ cho tài nguyên trong ngữ cảnh áp dụng |
| `403 Forbidden` | Response status | Server hiểu request nhưng từ chối thực hiện |

### 2.4. Xác thực với proxy là trường hợp khác

Khi một forward proxy cần xác thực, có thể gặp:

~~~http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Length: 0

~~~

Client sử dụng `Proxy-Authorization` theo yêu cầu của proxy. **`Proxy-Authorization` không phải `Authorization` dành cho origin**; credentials của proxy không nên được vô tình đưa tới origin hay một proxy ngoài ranh giới tin cậy.

Khi debug lỗi `401` và `407`, xác định **bên nào** yêu cầu credentials: server đích hay proxy trên đường đi.

## 3. `Cookie`: các cookie browser/client gửi trong request

`Cookie` là **request field** dùng để gửi các cookie-pair được user agent chọn phù hợp với URL và chính sách lưu trữ:

~~~http
GET /account HTTP/1.1
Host: shop.example
Cookie: sid=REDACTED; theme=dark

~~~

Trong ví dụ này, request gửi hai cookie:

- `sid` có thể là định danh phiên nếu ứng dụng server quy định như vậy.
- `theme` có thể chỉ là tùy chọn giao diện.

**Không phải cookie nào cũng là session hoặc credential**. Cookie chỉ là cơ chế mang dữ liệu tên–giá trị; ý nghĩa thực tế do ứng dụng định nghĩa.

### 3.1. Cookie request không chứa các thuộc tính Set-Cookie

`Cookie` mang những cặp `name=value` mà client gửi lại, thường ngăn cách bằng dấu chấm phẩy và khoảng trắng:

~~~http
Cookie: sid=REDACTED; theme=dark; lang=vi
~~~

Nó **không** gửi lại thông tin thuộc tính `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path` hay `Expires` ở dạng tương tự `Set-Cookie`. Các thuộc tính đó được user agent dùng để **quyết định cookie nào được lưu và khi nào được gửi**.

Ví dụ sau **không phải** cách đúng để client tự gắn ý nghĩa của `HttpOnly` bằng request:

~~~http
Cookie: sid=REDACTED; HttpOnly; Secure
~~~

Một server/parser nhìn giá trị đó không thể suy rằng user agent đang thực thi hai cờ bảo mật; vì `Cookie` chỉ cung cấp cookie-pair, các token sau dấu chấm phẩy có thể bị hiểu thành các cặp bất thường hoặc đầu vào sai. Cờ chỉ có ý nghĩa khi được thiết lập qua `Set-Cookie` và được user agent hỗ trợ.

### 3.2. Vì sao Cookie hay được gửi tự động?

Browser duy trì một **cookie store**. Khi tạo request phù hợp, browser chọn cookie dựa trên:

- Domain/host mà cookie áp dụng.
- Path của request.
- HTTPS và cờ `Secure`.
- Thời hạn sử dụng.
- Chính sách `SameSite`, ngữ cảnh điều hướng hoặc fetch, chính sách bên thứ ba và các giới hạn bảo mật khác.

Vì vậy, một lời gọi tới `https://shop.example/account` có thể tự kèm `Cookie: sid=...` dù JavaScript không trực tiếp đọc giá trị cookie `HttpOnly`. **Tự động gửi không đồng nghĩa tự động xác thực**: server vẫn phải kiểm tra định danh phiên, thời gian sống, trạng thái thu hồi và quyền truy cập.

Client không phải browser (ví dụ một HTTP library hoặc chương trình CLI) có thể **không có cookie store**, hoặc cần người dùng cấu hình `CookieHandler`/cookie jar. Không nên suy rằng mọi client sẽ nhận và gửi lại cookie tự động.

## 4. `Set-Cookie`: response yêu cầu lưu hoặc thay đổi cookie

`Set-Cookie` là **response field** dùng để yêu cầu user agent tạo, cập nhật hoặc loại bỏ một cookie:

~~~http
HTTP/1.1 200 OK
Set-Cookie: sid=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Length: 2

OK
~~~

Cookie `sid` ở ví dụ có các thuộc tính:

- `Path=/`: phạm vi path mà cookie có thể được gửi; **không phải ranh giới bảo mật đủ mạnh** giữa các ứng dụng cùng host.
- `Secure`: chỉ gửi cookie qua kênh được user agent coi là bảo mật, thông thường HTTPS.
- `HttpOnly`: ngăn truy cập cookie qua một số API phía client như `document.cookie`; **không** ngăn browser tự đính cookie vào HTTP request phù hợp.
- `SameSite=Lax`: giảm các trường hợp cookie được gửi trong những request cross-site, với ngoại lệ theo quy tắc Lax.

Server có thể gửi `Set-Cookie` ngay cả khi response là redirect hoặc error status nếu ngữ cảnh cho phép. Nhưng việc browser **thực sự chấp nhận** còn phụ thuộc chính sách cookie, origin, domain, các thuộc tính, chế độ fetch và những hạn chế của user agent.

### 4.1. Dạng giá trị và các thuộc tính quan trọng

Một giá trị `Set-Cookie` có dạng tổng quát:

~~~http
Set-Cookie: name=value; Attribute=Value; FlagAttribute
~~~

| Thuộc tính | Chức năng | Lỗi dễ gặp |
|---|---|---|
| `Domain` | Phạm vi host mà cookie áp dụng; nếu vắng thì thường là **host-only** | Đặt phạm vi quá rộng, làm cookie dùng chung ngoài ý muốn |
| `Path` | Giới hạn các path gửi cookie theo thuật toán path-match | Nhầm Path là cơ chế cách ly bảo mật hoàn chỉnh |
| `Secure` | Giới hạn việc gửi cookie qua kết nối bảo mật | Quên Secure trên session cookie HTTPS |
| `HttpOnly` | Hạn chế script truy cập giá trị qua một số API phía client | Tưởng cờ này ngăn CSRF hoặc mọi dạng XSS |
| `SameSite` | Điều chỉnh việc gửi cookie trong ngữ cảnh same-site/cross-site | Nhầm site với origin; chọn None mà thiếu Secure |
| `Max-Age` | Thời hạn sống tính bằng giây kể từ thời điểm user agent xử lý | Tính sai thời gian hoặc không hiểu ưu tiên so với Expires |
| `Expires` | Mốc thời gian hết hạn dạng HTTP date | Parse/sinh sai ngày, quên độ lệch đồng hồ |

**Lưu ý quan trọng:** Tên cookie thường được xử lý phân biệt hoa–thường theo cú pháp; header field name `Set-Cookie` thì không phân biệt hoa–thường. Đừng coi `sid` và `SID` luôn là một cookie, và đừng tự hạ chữ tất cả giá trị cookie.

### 4.2. Host-only, Domain và subdomain

Server ở `login.example` gửi:

~~~http
Set-Cookie: sid=REDACTED; Path=/; Secure; HttpOnly
~~~

Không có `Domain` nên đây là cookie host-only; nó được gắn với host tạo cookie theo quy tắc user agent. Nó không mặc nhiên được gửi đến `other.example`.

Trường hợp:

~~~http
Set-Cookie: preference=dark; Domain=example.com; Path=/; Secure
~~~

cho phép phạm vi domain phù hợp với `example.com` và các subdomain được phép theo quy tắc cookie. Nhưng server không thể hợp lệ đặt cookie cho **một domain hoàn toàn không liên quan**; user agent phải kiểm tra domain-match và các quy tắc như public suffix.

**Nguyên tắc:** Với cookie phiên nhạy cảm, tránh mở rộng `Domain` khi không thực sự cần. Subdomain bị xâm nhập hoặc có cấu hình yếu có thể làm tăng rủi ro liên quan cookie chung.

### 4.3. Path không phải biện pháp cách ly tài khoản

~~~http
Set-Cookie: adminSid=REDACTED; Path=/admin; Secure; HttpOnly
~~~

`Path=/admin` làm cookie chủ yếu được gửi cho các request có path phù hợp, nhưng **không tạo ranh giới bảo mật độc lập giữa các ứng dụng cùng host**. Các cơ chế cookie và path có thể bị ứng dụng cùng host tác động trong những tình huống nhất định; thiết kế hệ thống cần dùng domain/origin, phiên, quyền và cấu hình ứng dụng đúng thay vì coi `Path` là “tường lửa”.

### 4.4. `Max-Age`, `Expires` và cookie phiên

~~~http
Set-Cookie: sid=REDACTED; Max-Age=1800; Path=/; Secure; HttpOnly
~~~

`Max-Age=1800` yêu cầu tuổi thọ tối đa khoảng 1.800 giây. Nếu cùng có `Max-Age` và `Expires`, theo quy tắc cookie, `Max-Age` được ưu tiên khi được hỗ trợ.

~~~http
Set-Cookie: preference=dark; Expires=Tue, 01 Jan 2030 00:00:00 GMT; Path=/
~~~

`Expires` dùng thời điểm tuyệt đối. Nếu **cả hai** thuộc tính thời hạn đều vắng, cookie thường là **session cookie** theo quy tắc user agent, nhưng không thể suy chắc lúc nào dữ liệu sẽ mất: browser có thể phục hồi session và chính sách thực tế khác nhau.

Không nên dùng thời hạn cookie làm cơ chế hết hạn phiên duy nhất. Server cần có **hạn sử dụng và cơ chế thu hồi session/token độc lập**.

### 4.5. Xóa cookie đúng phạm vi

Một cách yêu cầu xóa:

~~~http
Set-Cookie: sid=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Cookie sẽ được loại theo quy tắc user agent khi **name và phạm vi nhận dạng cookie** (đặc biệt host/domain và path, cùng các thuộc tính liên quan của mô hình cookie) phù hợp với cookie cần xóa. Nếu lúc tạo cookie có `Path=/app` nhưng lúc xóa chỉ dùng `Path=/`, có thể không xóa cookie như mong đợi.

Đăng xuất đáng tin cậy nên **vô hiệu hóa phiên ở server** rồi gửi `Set-Cookie` hết hạn cho cookie đúng phạm vi, thay vì chỉ cố xóa cookie phía browser.

## 5. Vì sao không được gộp các dòng `Set-Cookie`?

Response có thể đặt nhiều cookie:

~~~http
HTTP/1.1 200 OK
Set-Cookie: sid=REDACTED; Secure; HttpOnly; Path=/
set-cookie: theme=dark; Path=/; SameSite=Lax
Content-Length: 0

~~~

Hai dòng `Set-Cookie` cùng tên (tên header không phân biệt hoa–thường) nhưng **phải được xử lý riêng**. Không đổi chúng thành:

~~~http
Set-Cookie: sid=REDACTED; Secure; HttpOnly; Path=/, theme=dark; Path=/; SameSite=Lax
~~~

`Set-Cookie` là ngoại lệ nổi bật đối với quy tắc kết hợp các trường dạng danh sách của HTTP. Gộp bằng dấu phẩy có thể khiến user agent chỉ nhận một cookie hoặc phân tích sai thuộc tính.

### 5.1. Dấu phẩy còn xuất hiện trong ngày Expires

~~~http
Set-Cookie: sid=REDACTED; Expires=Tue, 01 Jan 2030 00:00:00 GMT; Path=/
~~~

Dấu phẩy trong `Tue, 01 Jan ...` thuộc cú pháp ngày, **không** phân cách hai cookie. Do đó, hàm `value.split(",")` không phải parser `Set-Cookie` hợp lệ.

### 5.2. Cookie request có thể gộp bằng dấu chấm phẩy trong ngữ cảnh riêng

Request:

~~~http
Cookie: sid=REDACTED; theme=dark
~~~

`Cookie` có cú pháp các cookie-pair được tách bởi dấu chấm phẩy. HTTP/2 có ngoại lệ cho phép chia `cookie` thành nhiều field line để tăng hiệu quả nén; trước khi đưa sang ngữ cảnh không phải HTTP/2 như HTTP/1.1, các giá trị đó phải được nối bằng chuỗi `; `, **không phải dấu phẩy**.

Ví dụ field block logic của HTTP/2:

~~~text
:method: GET
:scheme: https
:authority: shop.example
:path: /account
cookie: sid=REDACTED
cookie: theme=dark
~~~

Khi chuyển phù hợp sang biểu diễn HTTP/1.1, cookie request có thể là:

~~~http
Cookie: sid=REDACTED; theme=dark
~~~

Đây là quy tắc **riêng của `Cookie` trong HTTP/2**. Không suy ra rằng proxy được phép gộp `Set-Cookie` của response hoặc các trường đơn trị khác theo cùng cách.

## 6. Một phiên đăng nhập: request, response và request tiếp theo

### 6.1. Bước 1 — Client gửi thông tin đăng nhập

~~~http
POST /login HTTP/1.1
Host: shop.example
Content-Type: application/json
Accept: application/json
Content-Length: 2

{}
~~~

Body `{}` dài 2 byte ASCII; đây chỉ là **payload minh họa** để tập trung vào header, **không phải thông tin đăng nhập hợp lệ**. Trong ứng dụng thật, credentials phải được truyền theo hợp đồng API qua TLS và bảo vệ khỏi log không cần thiết.

Ở bước này có thể **chưa có `Cookie` và `Authorization`**. Đăng nhập không bắt buộc phải được thực hiện bằng HTTP authentication; nhiều ứng dụng có endpoint riêng.

### 6.2. Bước 2 — Server xác thực và thiết lập session

~~~http
HTTP/1.1 200 OK
Set-Cookie: sid=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json
Content-Length: 11

{"ok":true}
~~~

`{"ok":true}` dài 11 byte ASCII. `Set-Cookie` yêu cầu user agent lưu cookie nếu được phép; `Cache-Control: no-store` hướng tới việc không lưu response theo ngữ nghĩa HTTP caching. Server sẽ cần quản lý session thực tế gắn với `sid` hoặc nội dung bảo vệ bằng cơ chế khác.

### 6.3. Bước 3 — Browser chọn cookie khi vào khu vực được bảo vệ

~~~http
GET /account HTTP/1.1
Host: shop.example
Cookie: sid=REDACTED
Accept: text/html

~~~

Server đọc `sid`, tra cứu/kiểm chứng session, kiểm tra quyền trên tài nguyên và tạo response. **Chỉ thấy cookie name/value không đủ để chứng minh người dùng đã đăng nhập**. Session có thể hết hạn, bị thu hồi, không khớp tenant hoặc thiếu quyền.

### 6.4. Bước 4 — Đăng xuất và vô hiệu hóa

~~~http
HTTP/1.1 204 No Content
Set-Cookie: sid=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

~~~

Server nên vô hiệu hóa session tương ứng. Response `204` không mang body; đừng kèm body JSON hoặc `Content-Length` như một response thông thường. Việc cookie không còn trên client **không phải bằng chứng** token/phiên đã bị thu hồi ở tất cả nơi khác.

## 7. Cookie session và Bearer token: khác cách mang thông tin, không mặc định khác quyền

Hai request có thể đều đại diện một người dùng, nhưng đường đi của credentials khác nhau.

**Cách A — Bearer token ở Authorization:**

~~~http
GET /profile HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN

~~~

**Cách B — Session ID trong Cookie:**

~~~http
GET /profile HTTP/1.1
Host: web.example
Cookie: sid=REDACTED

~~~

| Tiêu chí | `Authorization: Bearer ...` | `Cookie: sid=...` |
|---|---|---|
| Cách gửi phổ biến | HTTP client thêm rõ ràng từ token store/cấu hình | Browser chọn và gửi tự động theo cookie policy |
| Nơi quản lý dữ liệu | Có thể là memory, secure store, ứng dụng, hệ thống cấp token | Cookie jar của user agent; server quản lý session nếu là session ID |
| Khi nào được gửi? | Theo logic của client và chính sách HTTP library | Theo host/domain/path/scheme/SameSite/credentials policy |
| Rủi ro chính | Rò Bearer token, chuyển tiếp token sai origin/audience, lưu trữ thiếu an toàn | CSRF do ambient cookies, phạm vi cookie quá rộng, session hijacking/fixation |
| Kiểm tra tại server | Kiểm tra credentials, hiệu lực, scope/quyền | Kiểm tra cookie/session, hiệu lực, CSRF/authorization |
| Có thể dùng JWT? | Có, nhưng **không bắt buộc** | Có thể lưu một token ở cookie, nhưng **không bắt buộc** |

**Phân biệt cơ chế vận chuyển và dạng credential:** JWT, session ID và Bearer token là các khái niệm có thể giao nhau nhưng không đồng nghĩa. Một cookie có thể chứa token, và một header Authorization có thể chứa token opaque. Chọn cách nào phải dựa trên mô hình client, độ nhạy cảm, yêu cầu bảo mật và khả năng quản lý phiên.

### 7.1. Nếu cả hai cùng xuất hiện?

~~~http
GET /me HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN_A
Cookie: sid=REDACTED_B

~~~

HTTP không tự quyết định **credential nào được ưu tiên** hoặc **người dùng nào được nhận diện** trong chính sách ứng dụng của bạn. Server cần quy định rõ:

- Dùng Bearer hay cookie session cho endpoint này?
- Nếu hai credentials nhận diện hai chủ thể khác nhau, từ chối hay áp dụng một chính sách cố định?
- Có cho phép nâng quyền chỉ vì một trong hai credentials quyền cao hơn không?
- Lỗi xác thực sẽ phản hồi bằng 401, 403, redirect login hay cơ chế khác theo contract?

Không lấy credential “nào cũng được” rồi ghép quyền từ hai chủ thể khác nhau. Sự bất nhất giữa gateway, middleware xác thực và ứng dụng là nguồn gây lỗi nghiêm trọng.

## 8. `Secure`, `HttpOnly` và `SameSite`: bảo vệ những gì, không bảo vệ những gì?

Một cookie session dùng ở web browser thường được thiết lập như:

~~~http
Set-Cookie: sid=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

### 8.1. Secure: giới hạn truyền qua kênh bảo mật

`Secure` yêu cầu user agent chỉ gửi cookie qua các kết nối được coi là an toàn, điển hình HTTPS. Nó giúp tránh để cookie session đi theo HTTP không mã hóa. Nhưng `Secure` **không làm nội dung cookie có chữ ký**, không thay thế xác thực TLS và không ngăn script trong một ứng dụng bị XSS gây ra request khi browser được phép gửi cookie.

Đừng coi `Secure` là lý do có thể lưu token vào log hoặc đặt cookie phạm vi domain quá rộng.

### 8.2. HttpOnly: giảm nguy cơ đọc cookie từ JavaScript

`HttpOnly` ngăn JavaScript truy cập cookie qua một số API như `document.cookie`. Tuy nhiên:

- Browser vẫn có thể tự gửi cookie trong request phù hợp.
- JavaScript độc hại chạy trong một origin bị XSS vẫn có thể **thực hiện hành động từ browser** trong những điều kiện nhất định, dù không đọc được giá trị cookie.
- `HttpOnly` không thay thế escape output, CSP, kiểm soát quyền hoặc bảo vệ CSRF.

### 8.3. SameSite: tính chất của site, không đơn thuần là origin

| Giá trị | Tác dụng khái quát | Điều phải nhớ |
|---|---|---|
| `Strict` | Giới hạn gửi cookie trong các ngữ cảnh cross-site nghiêm ngặt nhất | Có thể ảnh hưởng luồng điều hướng từ site ngoài |
| `Lax` | Hạn chế các request cross-site, có ngoại lệ cho một số **top-level navigation** với method an toàn | Không phải hàng rào CSRF tuyệt đối |
| `None` | Cho phép gửi cookie trong ngữ cảnh cross-site khi chính sách user agent cho phép | Browser hiện đại yêu cầu kèm `Secure` |

**Same-site không đồng nghĩa same-origin.** Hai origin khác subdomain hoặc port có thể vẫn thuộc cùng một site theo cách browser định nghĩa. Bên cạnh đó, chính sách chặn third-party cookie hoặc phân vùng cookie có thể giới hạn việc gửi ngay cả với `SameSite=None; Secure`.

CSRF (*Cross-Site Request Forgery*) xảy ra khi request không mong muốn được gửi từ ngữ cảnh khác nhưng browser tự kèm cookie xác thực. Để bảo vệ endpoint thay đổi trạng thái, cần phối hợp `SameSite`, **CSRF token**, kiểm tra `Origin`/`Referer` khi phù hợp và dùng HTTP method đúng ngữ nghĩa. Không coi `SameSite=Lax` là bảo vệ đầy đủ nếu ứng dụng có endpoint GET làm thay đổi dữ liệu.

### 8.4. Cookie prefix để hạn chế phạm vi cấu hình

Các browser hỗ trợ cookie name prefix có thể áp dụng ràng buộc cho:

~~~http
Set-Cookie: __Secure-sid=REDACTED; Secure; Path=/
Set-Cookie: __Host-sid=REDACTED; Secure; Path=/; HttpOnly
~~~

- Prefix `__Secure-` yêu cầu cookie được thiết lập từ origin an toàn và có thuộc tính `Secure`.
- Prefix `__Host-` có yêu cầu chặt hơn: thiết lập từ origin an toàn, có `Secure`, `Path=/` và **không có `Domain`**, giúp giới hạn cookie ở host.

Đó là các quy tắc user agent hỗ trợ khi nhận cookie; **không** thay thế kiểm tra session hoặc thiết kế domain/tenant hợp lý. Cookie có tên `__Host-sid` vẫn có thể bị đánh cắp theo cách khác nếu hạ tầng yếu.

## 9. CORS và browser: gửi credentials khác với đọc response

Một trang `https://app.example` gọi API `https://api.example` là **cross-origin** vì host khác. Nếu dùng browser fetch, việc gửi cookie và đọc kết quả còn phụ thuộc **credentials mode**, chính sách cookie và **CORS**.

Ví dụ JavaScript minh họa:

~~~javascript
const response = await fetch("https://api.example/me", {
  method: "GET",
  credentials: "include"
});
console.log(response.status);
~~~

`credentials: "include"` cho phép browser xem xét gửi credentials thích hợp kể cả trong request cross-origin theo chính sách hiện hành. **Nó không ép browser gửi cookie** nếu cookie không phù hợp Domain/Path/SameSite/Secure hoặc bị chặn bởi chính sách khác.

### 9.1. Các trường CORS với response có credentials

Một response cho phép một origin cụ thể đọc kết quả có thể khai báo:

~~~http
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Credentials: true
Vary: Origin
Set-Cookie: sid=REDACTED; Secure; HttpOnly; SameSite=None; Path=/
~~~

Đây là **các header minh họa**, không phải cam kết browser sẽ lưu cookie trong mọi trường hợp. Với request credentialed qua CORS, server không thể dùng `Access-Control-Allow-Origin: *` để cấp phép JavaScript đọc response theo quy tắc credentialed CORS; origin cần được cho phép rõ ràng.

**CORS điều chỉnh khả năng JavaScript truy cập response từ origin khác**, không phải một cơ chế xác thực truy cập tài nguyên trên server. Các HTTP client không phải browser có thể bỏ qua CORS; server vẫn phải xác thực và phân quyền độc lập.

### 9.2. JavaScript không đọc trực tiếp Set-Cookie

`Set-Cookie` là *forbidden response-header name* đối với các API web như Fetch: browser không phơi bày giá trị này cho mã JavaScript qua `response.headers.get("set-cookie")`. Browser có thể xử lý cookie theo chính sách riêng, nhưng JS không được dùng header đó để tự lấy session ID.

Với request browser, `Cookie` cũng là header do user agent quản lý; mã JS không được tự đặt nó như header tùy ý bằng `fetch`. Ngược lại, một số HTTP client phía server có thể chủ động tạo `Cookie` theo API và chính sách của chúng.

### 9.3. Authorization trong fetch

JavaScript có thể chủ động đặt:

~~~javascript
const response = await fetch("https://api.example/me", {
  headers: {
    Authorization: "Bearer REDACTED_TOKEN",
    Accept: "application/json"
  }
});
~~~

Trong bối cảnh cross-origin, `Authorization` có thể khiến request cần **CORS preflight** vì không phải header safelisted. Điều này khác với `Cookie`, vốn do browser chọn theo cookie policy. Nếu có redirect sang origin khác, đừng thiết kế client chuyển tiếp Bearer token tới đích không được tin cậy; áp dụng chính sách chuyển hướng và phạm vi token chặt chẽ.

## 10. Cache, redirect và các thành phần trung gian

### 10.1. Response có Authorization không đồng nghĩa “cache luôn bị cấm”

Một request:

~~~http
GET /account HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN

~~~

Cache chia sẻ (**shared cache**) chịu quy tắc đặc biệt khi request có `Authorization`. Theo HTTP Caching, shared cache không được tùy tiện dùng response của request có Authorization để phục vụ request sau trừ khi response có chỉ thị cho phép theo quy định, ví dụ các directive phù hợp như `public`, `s-maxage` hoặc `must-revalidate` trong những điều kiện của chuẩn.

**Không kết luận đơn giản** “có Authorization thì tuyệt đối không cache được”, nhưng với dữ liệu cá nhân nhạy cảm, ứng dụng nên đặt chính sách rõ ràng:

~~~http
Cache-Control: private, no-store
~~~

`no-store` yêu cầu không lưu request/response theo phạm vi mà chuẩn quy định; `private` giới hạn shared cache, và việc kết hợp cả hai ở đây làm rõ ý định bảo vệ dữ liệu. Chúng không thay thế kiểm soát truy cập tại origin.

### 10.2. Cookie không tự động chặn shared cache

Một request có `Cookie` hoặc response có `Set-Cookie` **không mặc nhiên buộc mọi HTTP cache không được lưu**. Nếu response khác theo tài khoản, cần chính sách cache chính xác và thiết kế chống trộn dữ liệu giữa người dùng.

Ví dụ không nên để shared cache phục vụ `GET /account` có nội dung cá nhân cho mọi client chỉ vì status là `200`. Có thể sử dụng `Cache-Control: private, no-store` cho trường hợp nhạy cảm, cùng các kiểm soát cache key/authorization phù hợp.

`Vary: Cookie` có thể tham gia cơ chế lựa chọn biến thể khi field đó thực sự ảnh hưởng response, nhưng **không phải thay thế an toàn** cho xác thực, phân quyền hoặc policy không lưu dữ liệu nhạy cảm. Cookie có thể rất dài, biến thiên và không thể coi toàn bộ request cookie là “khóa người dùng” đáng tin.

### 10.3. Redirect không cấp quyền gửi credentials sang mọi đích

~~~http
HTTP/1.1 302 Found
Location: https://other.example/login
Content-Length: 0

~~~

Client có thể đi theo redirect nếu chính sách cho phép, nhưng cần đánh giá lại **đích mới**:

- Browser chọn cookie theo URI mới và các thuộc tính cookie; không đơn giản sao chép toàn bộ `Cookie` của URI cũ.
- Client không được rò `Authorization` chứa Bearer token của origin cũ sang origin mới chỉ vì `Location` xuất hiện.
- Redirect giữa các origin có thể thay đổi ngữ cảnh CORS, cookie và chính sách credentials.
- HTTP status redirect có thể ảnh hưởng method và việc gửi lại body; xử lý theo ngữ nghĩa status, đặc biệt với request có tác dụng thay đổi dữ liệu.

### 10.4. Reverse proxy cần bảo vệ ranh giới xác thực

~~~mermaid
flowchart LR
    A[Client] --> B[Edge / reverse proxy]
    B --> C[API / application]
    C --> B
    B --> A
~~~

Proxy có thể kết thúc TLS, xử lý xác thực, chuyển tiếp cookie, thay `Set-Cookie` hoặc áp dụng chính sách cache. Hãy xác định rõ trách nhiệm:

- Nếu proxy xác thực token và truyền danh tính xuống ứng dụng, ứng dụng chỉ được tin metadata xác thực do **proxy được cấu hình tin cậy** phát sinh, không tin header do client tự gắn.
- Không ghi nguyên `Authorization`, `Cookie`, `Set-Cookie` trong access log, trace hay error report.
- Không gộp `Set-Cookie` bằng dấu phẩy khi forward response; giữ các dòng riêng.
- Không để cache vô tình dùng response cá nhân hóa cho các principal khác nhau.

## 11. HTTP/1.1, HTTP/2 và HTTP/3: tên khác cách hiển thị, ngữ nghĩa vẫn phải đúng

Trong HTTP/1.1, ba field được hiển thị dạng dòng văn bản:

~~~http
GET /account HTTP/1.1
Host: shop.example
Authorization: Bearer REDACTED_TOKEN
Cookie: theme=dark

~~~

Trong HTTP/2 hoặc HTTP/3, một field block logic có thể được công cụ hiển thị là:

~~~text
:method: GET
:scheme: https
:authority: shop.example
:path: /account
authorization: Bearer REDACTED_TOKEN
cookie: theme=dark
~~~

- Tên field của HTTP/2/3 truyền bằng **chữ thường**; ý nghĩa của `authorization` và `cookie` vẫn là request fields tương ứng.
- `:method`, `:scheme`, `:authority`, `:path` là pseudo-header theo giao thức, không phải các trường cookie/authentication.
- `Set-Cookie` trong response vẫn có thể xuất hiện **nhiều lần**; phải giữ đúng ranh giới các giá trị, không áp quy tắc list dấu phẩy.
- HTTP/2 cho phép cách chia `cookie` đặc biệt như đã nêu; gateway đổi phiên bản phải nối bằng `; ` khi cần.
- Các trường connection-specific của HTTP/1.1 như `Connection` không được chuyển nguyên vào HTTP/2/3; điều này không làm `Authorization` hay `Cookie` trở thành connection-specific.

### 11.1. Thứ tự và trường lặp

Những dòng sau **không đại diện hai kiểu `Set-Cookie` khác nhau**:

~~~http
Set-Cookie: sid=REDACTED; Path=/
set-cookie: theme=dark; Path=/
~~~

Tên field HTTP không phân biệt hoa–thường. Nhưng parser/HTTP library phải giữ từng giá trị `Set-Cookie` riêng, bởi cú pháp nó không phải danh sách comma-separated. Trong khi đó, giá trị `Cookie` có cú pháp riêng và thường gồm nhiều cặp tách bằng `; `.

## 12. Java 11+: phân biệt đọc Authorization, Cookie và Set-Cookie

Ví dụ sau chỉ tạo request/headers **trong bộ nhớ**, không gửi token tới máy chủ thật:

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.util.List;
import java.util.Map;

public class AuthCookieFieldsDemo {
    public static void main(String[] args) {
        // Token ở request header, do ứng dụng chủ động thiết lập.
        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example/account"))
            .header("Authorization", "Bearer REDACTED_TOKEN")
            .header("Accept", "application/json")
            .GET()
            .build();

        System.out.println(request.headers()
            .firstValue("authorization").isPresent());

        // CookieManager minh họa cơ chế cookie jar của HTTP client Java.
        // Đây là bộ nhớ trong tiến trình, không phải browser cookie store.
        CookieManager jar = new CookieManager(
            null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
        HttpClient client = HttpClient.newBuilder()
            .cookieHandler(jar)
            .build();
        // Chưa gọi client.send(); chưa có request mạng nào được thực hiện.

        // Server có thể gửi nhiều Set-Cookie riêng biệt.
        HttpHeaders responseHeaders = HttpHeaders.of(
            Map.of(
                "Set-Cookie", List.of(
                    "sid=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax",
                    "theme=dark; Path=/; SameSite=Lax"),
                "Cache-Control", List.of("private, no-store")
            ),
            (name, value) -> true
        );

        // Lấy tất cả Set-Cookie; không dùng firstValue hoặc nối dấu phẩy.
        List<String> setCookies = responseHeaders.allValues("set-cookie");
        for (String value : setCookies) {
            System.out.println("Set-Cookie: " + value);
        }
        System.out.println("Number of Set-Cookie values: " + setCookies.size());
    }
}
~~~

Các điều cần lưu ý:

1. `HttpRequest.header("Authorization", ...)` là **credentials request**. Đừng hard-code token thật vào source code hoặc log; dùng cơ chế cấp/lưu secrets thích hợp.
2. `CookieManager` quản lý cookie khi được tích hợp với `HttpClient`, nhưng **chính sách cookie và hỗ trợ thuộc tính bảo mật của Java library không mặc nhiên giống browser hiện đại**. Không suy rằng `SameSite` hay các chính sách third-party cookie được thực thi y hệt.
3. `responseHeaders.allValues("set-cookie")` bảo toàn **nhiều giá trị**. Dùng `firstValue` có thể mất cookie; dùng `String.join(", ", ...)` có thể làm sai.
4. `HttpHeaders.of` trong ví dụ **không tự thực hiện lưu cookie**. Nếu gọi `client.send()` thật, cookie jar mới có thể nhận `Set-Cookie` từ response phù hợp và chọn cookie cho request tiếp theo theo chính sách client.
5. Dù HTTP library giúp xử lý field name không phân biệt hoa–thường, server vẫn phải thực hiện **xác thực credentials, chống CSRF và phân quyền** ở các tầng tương ứng.

### 12.1. Java HTTP client và chuyển hướng

Khi bật tự động redirect, hãy cân nhắc **phạm vi credentials**, scheme/host thay đổi và khả năng library gửi lại các header theo chính sách của nó. Đừng mặc định Bearer token dành cho `api.example` sẽ an toàn nếu forward sang `other.example`. Với cookie jar, cookie được chọn theo quy tắc scope; với Bearer token tự thêm bằng header, cần chính sách chặt về endpoint/audience.

Trong ví dụ này không chạy redirect, không gửi request mạng và không tạo cookie thực. Mục tiêu là tách bạch **trách nhiệm của HTTP client** và **trách nhiệm xác thực của server**.

## 13. Debug nhanh những lỗi xác thực và phiên

| Triệu chứng | Header/status liên quan | Nguyên nhân có thể có | Cách kiểm tra |
|---|---|---|---|
| Gọi API bị `401` | `Authorization`, `WWW-Authenticate` | Thiếu token, token sai/hết hạn, sai scheme hoặc audience | Kiểm tra challenge và kết quả xác thực server, không log token thô |
| Đã đăng nhập nhưng `403` | Credentials và policy endpoint | Có danh tính nhưng thiếu quyền tài nguyên | Kiểm tra authorization theo principal/tenant |
| Browser không lưu cookie sau login | `Set-Cookie`, `Domain`, `Secure`, `SameSite`, CORS credentials | Sai phạm vi, không đủ điều kiện Secure, cookie bị chặn | Xem developer tools cookie issues và chính sách fetch |
| Cookie được lưu nhưng không gửi | `Cookie` của request sau, URL mới | Domain/Path/SameSite/Secure/expiry/third-party policy | So host, path, scheme, loại request, thời hạn |
| Chỉ còn một trong hai cookie | Nhiều `Set-Cookie` | Proxy/framework gộp dấu phẩy hoặc API chỉ lấy giá trị đầu | Đọc raw headers tại từng hop; dùng API nhiều giá trị |
| Logout nhưng tài khoản vẫn dùng được | `Set-Cookie` xóa, server session store | Xóa sai scope hoặc session chưa bị thu hồi | Kiểm tra Path/Domain và vô hiệu hóa server |
| API trả 200 cho người dùng khác | `Cookie`/`Authorization`, `Cache-Control`, `Vary` | Shared cache lưu nhầm response cá nhân | Kiểm tra cache policy, cache key và danh tính |
| Browser bị CSRF ở endpoint thay đổi dữ liệu | `Cookie` tự gửi, `SameSite`, `Origin`, CSRF token | Dựa chỉ vào cookie session để cho phép thao tác | Kiểm tra token/Origin/method và bảo vệ CSRF |
| Đặt `HttpOnly` rồi vẫn bị thao tác trái phép | `Set-Cookie` và code phía client | XSS có thể thực hiện request mà không đọc cookie | Vá XSS, CSP, kiểm tra authorization và CSRF |
| `407` khi truy cập qua mạng công ty | `Proxy-Authenticate`/`Proxy-Authorization` | Proxy yêu cầu credentials khác origin | Phân biệt cấu hình proxy và origin authentication |
| Chuyển hướng bị mất login | `Location`, `Cookie`, `Authorization` | Đổi scheme/host/path hoặc credentials không được chuyển tiếp | So URI gốc và mới, cookie scope, chính sách redirect |

### 13.1. Thứ tự điều tra nên theo

1. **Đọc URL, method và status**: `401`, `403`, `407`, `302` hay `200`? Đích thực sự là host nào?
2. **Kiểm tra chiều**: `Authorization`/`Cookie` phải xét ở request; `Set-Cookie` phải xét ở response.
3. **Xác định ai quản lý credentials**: browser cookie jar, HTTP client library, ứng dụng tự chèn Bearer hay proxy xác thực?
4. **Đối chiếu cookie scope và thuộc tính**: Domain/Path/Secure/HttpOnly/SameSite/Max-Age/Expires; request là same-site hay cross-site?
5. **Kiểm tra ứng dụng server**: session/token có hợp lệ, còn hiệu lực, đúng tenant/scope/role và có CSRF protection không?
6. **Xem cache, CORS, proxy và redirect**: các tầng có thay đổi host, cookie, `Set-Cookie` hay policy không?
7. **Che thông tin nhạy cảm trong log**: không sao chép token, session ID hoặc mã xác thực thực vào báo cáo sự cố.

## 14. Bài tập có lời giải

### Bài A — Ai tạo và ai gửi cookie?

Response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: sid=REDACTED; Secure; HttpOnly; Path=/
Content-Length: 0

~~~

**Hỏi:** Server đã gửi `Cookie` cho client hay gửi `Set-Cookie`?

**Lời giải:** Server gửi **`Set-Cookie`** trong response để đề nghị user agent lưu cookie. Ở request sau, browser có thể gửi **`Cookie: sid=REDACTED`** nếu URL và cookie policy phù hợp. Server không “gửi `Cookie`” như một response field trong luồng chuẩn này.

### Bài B — Authorization thay cho Cookie?

~~~http
GET /data HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN

~~~

**Hỏi:** Request có bắt buộc phải thêm `Cookie` để được xác thực?

**Lời giải:** Không. Nếu endpoint chấp nhận và xác thực Bearer token, request có thể được xử lý mà không cần cookie. Cơ chế nào dùng là do hợp đồng và chính sách của API quy định.

### Bài C — Hai cookie từ response

~~~http
Set-Cookie: sid=REDACTED; Secure; HttpOnly
Set-Cookie: theme=dark; Path=/
~~~

**Hỏi:** Có thể gộp thành một `Set-Cookie` bằng dấu phẩy không?

**Lời giải:** Không. Phải giữ **hai field line** riêng. `Set-Cookie` không phải field có danh sách dấu phẩy thông thường; thuộc tính `Expires` thậm chí có thể chứa dấu phẩy bên trong giá trị ngày.

### Bài D — Cookie request có mang HttpOnly không?

~~~http
Cookie: sid=REDACTED
~~~

**Hỏi:** Vì sao không thấy `HttpOnly` trong request?

**Lời giải:** `HttpOnly` là thuộc tính từ `Set-Cookie` mà user agent dùng khi quản lý cookie. Request `Cookie` chỉ gửi các cặp tên–giá trị đã được chọn; không gửi lại thuộc tính này.

### Bài E — Cross-site và SameSite

Một cookie session được tạo với `SameSite=Strict`. Một trang ở site không liên quan tạo request đến server có cookie đó.

**Hỏi:** Browser có chắc chắn gửi cookie không?

**Lời giải:** Không. `SameSite=Strict` hạn chế việc gửi cookie trong ngữ cảnh cross-site theo quy tắc user agent. Cần phân tích site context, URL, Secure, Domain/Path và các chính sách khác; không chỉ nhìn `credentials: "include"`.

### Bài F — HttpOnly đã ngăn CSRF chưa?

~~~http
Set-Cookie: sid=REDACTED; HttpOnly; Secure; SameSite=Lax; Path=/
~~~

**Hỏi:** Có thể bỏ hoàn toàn CSRF protection vì đã có `HttpOnly`?

**Lời giải:** Không. `HttpOnly` giảm khả năng JS đọc cookie, nhưng browser vẫn tự gửi cookie với request phù hợp. `SameSite=Lax` giúp giảm một số tình huống CSRF, không thay thế mọi cơ chế CSRF; server còn cần kiểm tra method, token và nguồn request khi phù hợp.

### Bài G — Logout còn hiệu lực sau khi xóa cookie

Server trả `Set-Cookie: sid=; Max-Age=0; Path=/`, nhưng token phiên cũ vẫn được server chấp nhận.

**Hỏi:** Session đã được chấm dứt an toàn chưa?

**Lời giải:** Chưa. Cần thu hồi/vô hiệu hóa phiên ở server và kiểm tra cookie xóa đúng phạm vi. Xóa cookie phía client không đủ nếu credentials vẫn còn hợp lệ tại backend.

### Bài H — `401` hay `407`?

**Tình huống 1:** Origin API trả `401` với `WWW-Authenticate: Bearer ...`.

**Tình huống 2:** Forward proxy trả `407` với `Proxy-Authenticate: Basic ...`.

**Lời giải:** Tình huống 1 liên quan `Authorization` với origin. Tình huống 2 liên quan `Proxy-Authorization` với proxy. Không gửi proxy credentials nhầm sang server đích.

### Bài I — Cache dữ liệu tài khoản

Một endpoint `GET /account` trả dữ liệu cá nhân dựa trên cookie `sid`. Reverse proxy lại cache response công khai mà không phân biệt người dùng.

**Hỏi:** Có thể chỉ thêm `Vary: Cookie` rồi coi như hoàn toàn an toàn?

**Lời giải:** Không. Với dữ liệu cá nhân nhạy cảm, cần cache policy như `private`/`no-store` phù hợp, xác thực/ủy quyền tại origin và thiết kế cache key thật sự đúng. `Vary: Cookie` không thay thế các cơ chế này.

### Bài J — Cookie qua HTTP/2

~~~text
cookie: sid=REDACTED
cookie: theme=dark
~~~

**Hỏi:** Nếu đổi thành request HTTP/1.1, nối hai giá trị bằng `, ` được không?

**Lời giải:** Không. Với ngoại lệ `Cookie` của HTTP/2, cần ghép bằng `; ` theo quy tắc giao thức để có `Cookie: sid=REDACTED; theme=dark`. Không nhầm với `Set-Cookie` của response.

### Bài K — Bearer token và redirect

Client gọi `https://api.example/profile` với Bearer token, nhận `302 Location: https://other.example/profile`.

**Hỏi:** Có nên tự sao chép token sang origin mới?

**Lời giải:** Không. Cần kiểm tra origin mới, audience/phạm vi token và chính sách redirect. Không chuyển tiếp credentials nhạy cảm sang đích không tin cậy chỉ vì có `Location`.

### Bài L — JWT có bắt buộc nằm ở Authorization?

Một ứng dụng lưu một JWT trong cookie `sid`; ứng dụng khác gửi opaque token trong `Authorization: Bearer ...`.

**Hỏi:** Luồng nào “đúng HTTP”?

**Lời giải:** Cả hai có thể phù hợp nếu được thiết kế và triển khai an toàn. JWT là **định dạng token**, Bearer là một **cách sử dụng token**, còn cookie là **cơ chế lưu/chuyển dữ liệu qua request–response**. Không đồng nhất ba khái niệm.

## 15. Tổng kết và tài liệu tham khảo

| Câu hỏi | Câu trả lời trọng tâm |
|---|---|
| Client gửi credentials cho tài nguyên bằng field nào? | `Authorization`, khi endpoint dùng HTTP authentication |
| Server đề nghị browser lưu/cập nhật cookie bằng field nào? | `Set-Cookie` của **response** |
| Browser gửi cookie đã chọn bằng field nào? | `Cookie` của **request** |
| Nhiều Set-Cookie có được nối dấu phẩy không? | **Không**, giữ từng giá trị riêng |
| `HttpOnly` có ngăn cookie gửi trong request không? | Không, nó giới hạn truy cập qua một số API phía client |
| `SameSite` có thay thế CSRF protection không? | Không, cần phòng vệ nhiều lớp |
| Có Authorization thì response chắc chắn không thể cache? | Không tuyệt đối; shared cache bị giới hạn bởi quy tắc HTTP Caching |
| Cookie session và JWT có phải cùng khái niệm? | Không: cookie là cơ chế, session là mô hình trạng thái, JWT là một định dạng token |

**Tư duy cần nhớ:** `Authorization` là *credentials client gửi trong request*; `Set-Cookie` là *chỉ dẫn từ server trong response*; `Cookie` là *cookie-pairs client gửi lại khi phù hợp*. Ba field có thể tham gia cùng một hệ thống đăng nhập, nhưng không trường nào tự thay thế việc **xác thực**, **phân quyền**, **bảo vệ phiên**, **kiểm soát CSRF**, **bảo mật TLS** và **quản lý cache**.

### Tiêu chuẩn nên tra cứu khi triển khai

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): `Authorization`, `WWW-Authenticate`, `401`, `403`, `407`, request/response fields và ngữ nghĩa status.
- [RFC 9110 — mục 11: HTTP Authentication](https://www.rfc-editor.org/rfc/rfc9110.html#section-11): authentication challenges và credentials.
- [RFC 7617 — The Basic HTTP Authentication Scheme](https://www.rfc-editor.org/rfc/rfc7617.html): cách biểu diễn và giới hạn của Basic.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer token trong HTTP và các cân nhắc bảo mật.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): `Cookie`, `Set-Cookie`, Domain, Path, Secure, HttpOnly, Expires và Max-Age. Khi triển khai browser hiện đại, đối chiếu thêm các cập nhật về `SameSite`, cookie prefixes và chính sách của user agent.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Authorization`, shared cache, `Cache-Control` và `Vary`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): field blocks, quy tắc tên field, chuyển đổi phiên bản và ngoại lệ liên quan `Cookie`.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie), [MDN — Request credentials](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials): giải thích hành vi browser, thuộc tính cookie và fetch.
