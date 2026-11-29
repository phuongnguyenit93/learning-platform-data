# CORS là gì và bài toán cho phép đọc phản hồi liên nguồn

Một ứng dụng frontend ở `https://app.example.test` gọi API ở `https://api.example.test`. Trong tab **Network**, bạn thấy API đã trả `200 OK` kèm JSON hợp lệ; nhưng JavaScript vẫn gặp lỗi *“blocked by CORS policy”* và không đọc được JSON. Tại sao server báo thành công mà ứng dụng lại thất bại?

**CORS (Cross-Origin Resource Sharing)** là cơ chế của nền tảng web cho phép **server khai báo, thông qua các HTTP response headers, những origin nào được trình duyệt cho phép truy cập một HTTP response liên nguồn (cross-origin)**. Browser thực thi việc kiểm tra này trong khuôn khổ **Same-Origin Policy (SOP)** và Fetch. Nói ngắn gọn:

- **SOP:** Script của origin A không mặc nhiên được đọc dữ liệu riêng của origin B.
- **CORS:** Server ở origin B có thể thông báo cho browser rằng origin A **được phép đọc response trong những điều kiện cụ thể**.
- **Authentication và authorization:** Server vẫn phải kiểm tra danh tính và quyền; CORS **không cấp quyền nghiệp vụ** và **không phải biện pháp chống CSRF hoàn chỉnh**.

Bài thuộc chương **Nguồn gốc và CORS** của mô-đun **HTTP request–response fundamentals**. Mục tiêu là đọc một luồng **URL → method → request headers/body → response status/headers/body → cache/redirect/connection** để nhận diện đúng **CORS**, phân biệt **request được gửi** và **response được phép đọc**, và thiết kế giao tiếp client–server không hiểu sai các lỗi trình duyệt.

> **Ý chính:** **CORS không phải công tắc “cho phép hoặc cấm mọi request qua mạng”**. Một số request cross-origin đã đến server trước khi browser kiểm tra quyền đọc response. CORS cũng không biến hai origin khác nhau thành một origin.

## 1. Bài toán: tại sao trang web cần chia sẻ response liên nguồn?

Giả sử hệ thống có:

```text
Trang frontend: https://app.example.test
API backend:   https://api.example.test
CDN ảnh:       https://cdn.example.test
```

Một ứng dụng có thể cần lấy danh sách sản phẩm từ API, dùng ảnh CDN, đăng nhập hoặc gửi đơn hàng. Nếu browser cho JavaScript trên mọi website tùy ý đọc mọi response cross-origin, trang độc hại có thể tìm cách truy cập dữ liệu riêng mà user đang có session ở một website khác.

**SOP đặt ranh giới bảo mật**. Nhưng nếu hai origin thuộc cùng một hệ thống và backend chủ động muốn chia sẻ dữ liệu cho frontend, trình duyệt cần một giao thức cấp phép có kiểm soát. **CORS giải quyết phần cho phép đọc HTTP response cross-origin đó**.

### Hình dung ba vai trò

```mermaid
sequenceDiagram
    participant J as JavaScript ở app.example.test
    participant B as Browser
    participant A as API ở api.example.test
    J->>B: fetch("https://api.example.test/products")
    B->>A: GET /products + Origin: https://app.example.test
    A-->>B: 200 JSON + Access-Control-Allow-Origin
    alt CORS check hợp lệ
        B-->>J: Response có thể đọc
    else CORS check không hợp lệ
        B-->>J: Lỗi mạng theo giao diện Fetch
    end
```

Server API **không trực tiếp trao quyền cho một script bất kỳ**. Server phát chính sách qua headers; browser là thành phần đánh giá và áp dụng chính sách khi trả kết quả cho script.

## 2. Trước khi nói CORS, phải xác định đúng origin

Với URL HTTP(S) thông thường, **origin** được xác định bằng **scheme + host + port hiệu dụng**.

```text
https://app.example.test:8443/orders?sort=newest#top
  |          |             |
scheme     host          port

Origin = https://app.example.test:8443
```

**Path, query và fragment không tính vào origin.** Default port được chuẩn hóa: `http:80` và `https:443`.

| URL A | URL B | Same-origin? | Lý do |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/b` | **Có** | Khác path |
| `https://app.example.test` | `https://app.example.test:443/api` | **Có** | `443` là HTTPS default port |
| `http://app.example.test` | `https://app.example.test` | **Không** | Scheme khác |
| `https://app.example.test` | `https://api.example.test` | **Không** | Host/subdomain khác |
| `http://localhost:5173` | `http://localhost:8080` | **Không** | Port khác |
| `http://localhost:8080` | `http://127.0.0.1:8080` | **Không** | Host khác dù cùng máy |
| `https://app.example.test` | `https://app.example.test:8443` | **Không** | Port khác |

### So sánh bằng JavaScript

```js
const page = new URL('https://app.example.test/dashboard');
const api = new URL('https://api.example.test/v1/products');
const local = new URL('https://app.example.test:443/api');

console.log(page.origin); // https://app.example.test
console.log(api.origin);  // https://api.example.test
console.log(page.origin === api.origin);   // false
console.log(page.origin === local.origin); // true
```

**Cùng công ty, cùng IP, cùng chứng chỉ TLS hoặc cùng domain cha không đồng nghĩa same-origin**. Mỗi tổ hợp scheme–host–port là một ranh giới riêng, trừ các loại origin đặc biệt không dùng tuple HTTP(S).

### Same-origin khác same-site

`https://app.example.test` và `https://api.example.test` thường được coi là **same-site** theo mô hình *schemeful site* (cùng scheme và registrable domain) nhưng **cross-origin** vì host khác. Quy tắc **`SameSite` của cookie** không tự xóa quy tắc **SOP/CORS**.

## 3. “Gửi request” khác “đọc response”

Cần tách ba loại hành vi giữa các origin:

| Loại hành vi | Ví dụ | Điều cần hiểu |
|---|---|---|
| **Cross-origin writes** | HTML form gửi dữ liệu, navigation | Browser có thể cho phép gửi trong nhiều trường hợp; server phải chống CSRF và phân quyền |
| **Cross-origin embeds** | `<img>`, iframe, classic script, stylesheet | Nhiều tài nguyên có thể tải/hiển thị, theo CSP/CORP và quy tắc từng loại |
| **Cross-origin reads** | `fetch().json()`, đọc response/body | Browser hạn chế theo SOP; CORS có thể cho phép đọc HTTP response trong điều kiện cụ thể |

Ví dụ ảnh có thể được hiển thị:

```html
<img src="https://cdn.example.test/logo.png" alt="Logo">
```

Nhưng việc hiển thị ảnh không cho script quyền đọc mọi dữ liệu của `cdn.example.test`. Nếu dùng ảnh cross-origin trong canvas, việc đọc pixels còn có thể bị hạn chế khi canvas bị **tainted**.

Tương tự, trang ở `app.example.test` có thể nhúng iframe từ `accounts.example.test` khi chính sách embedding cho phép, nhưng SOP vẫn hạn chế đọc DOM bên trong iframe. **CORS không phải header “mở DOM iframe”.**

### Trường hợp server đã xử lý nhưng browser vẫn báo lỗi

```http
GET /api/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test

```

Server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[{"id":42,"name":"Bút mực"}]}
```

Response HTTP **không có CORS header cho phép**, nên browser không trao body cho JavaScript nếu CORS check thất bại. **Trạng thái `200 OK` trên mạng không mâu thuẫn với lỗi CORS ở ứng dụng.**

## 4. Luồng CORS cơ bản: `Origin` và `Access-Control-Allow-Origin`

Giả sử JavaScript chạy trong trang `https://app.example.test`:

```js
const response = await fetch('https://api.example.test/v1/products', {
  headers: { Accept: 'application/json' }
});
const products = await response.json();
```

Vì API khác origin, browser thực hiện Fetch ở CORS mode và có thể gửi request:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: application/json

```

Server cho phép origin đó đọc response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json
Cache-Control: private, max-age=30

{"items":[{"id":42,"name":"Bút mực"}]}
```

**Giải nghĩa:**

- `Origin` trong **request** là origin của ngữ cảnh tạo request, không phải host đích API.
- `Access-Control-Allow-Origin` (**ACAO**) trong **response** là giá trị server cho phép đọc theo CORS.
- Nếu ACAO khớp đúng origin đã gửi và các điều kiện khác thỏa, browser có thể cung cấp response cho JavaScript.
- `Vary: Origin` cần xem xét khi ACAO được lựa chọn **dựa trên request `Origin`**, để cache không dùng sai response biến thể của origin khác.
- HTTP `200` mô tả **kết quả request ở server**; CORS check là **quyết định browser có cho script đọc hay không**.

### ACAO chỉ nhận một origin hoặc dấu `*`

Định dạng thông dụng hợp lệ:

```http
Access-Control-Allow-Origin: https://app.example.test
```

Hoặc, với nội dung công khai không dùng credentials:

```http
Access-Control-Allow-Origin: *
```

Không viết danh sách origin phân tách bằng dấu phẩy:

```http
Access-Control-Allow-Origin: https://app.example.test, https://admin.example.test
```

Đó **không phải cách liệt kê nhiều origins hợp lệ trong ACAO**. Để cho phép nhiều origin, server phải **kiểm tra `Origin` theo allowlist** và, khi phù hợp, phát **một ACAO giá trị cụ thể** cho origin đang gửi request.

## 5. CORS với request không preflight

Với những request cross-origin có **method/headers/content type nằm trong tập CORS-safelisted**, browser có thể gửi request thực tế mà không gửi `OPTIONS` trước.

Một `GET` chỉ yêu cầu JSON:

```js
await fetch('https://api.example.test/v1/products', {
  method: 'GET',
  headers: { Accept: 'application/json' }
});
```

Thường có luồng:

```text
1. Browser gửi GET cross-origin kèm Origin.
2. API trả 200 với hoặc không với ACAO.
3. Browser kiểm tra CORS response.
4. Nếu hợp lệ: JavaScript đọc được body.
5. Nếu không: JavaScript không được đọc; request có thể đã đến server.
```

Một request `POST` có method/headers/content type safelisted cũng **có thể không preflight**. Từ **simple request** là cách gọi phổ biến trong tài liệu học, không có nghĩa request “an toàn về nghiệp vụ”.

### Tập CORS-safelisted: đừng nhớ quá đơn giản

Các method thường được safelist: **`GET`, `HEAD`, `POST`**. Một số request headers có điều kiện safelisted, như `Accept`, `Accept-Language`, `Content-Language` và `Content-Type` với những giới hạn giá trị/cú pháp nhất định. Đối với `Content-Type`, các MIME types thường được safelist là:

- `application/x-www-form-urlencoded`
- `multipart/form-data`
- `text/plain`

**`Content-Type: application/json` không nằm trong danh sách ba loại trên**, nên một `POST` JSON cross-origin thường dẫn đến preflight khi dùng Fetch theo cách thông thường.

`Authorization` và các custom request headers thường **không safelisted**, nên có thể gây preflight ngay cả với `GET`. Quy tắc Fetch/CORS còn xét một số điều kiện chi tiết về giá trị, độ dài và tính an toàn của request, vì vậy không thể chỉ nhìn method để khẳng định có/không có preflight.

## 6. CORS preflight: browser hỏi trước khi gửi request chính

Preflight là một request **`OPTIONS` do browser tạo ra** để kiểm tra server có cho phép method và request headers dự kiến trong cross-origin request hay không.

Ví dụ frontend gửi cập nhật:

```js
await fetch('https://api.example.test/v1/products/42', {
  method: 'PUT',
  headers: {
    'Content-Type': 'application/json',
    Authorization: 'Bearer <access-token>'
  },
  body: JSON.stringify({ name: 'Bút mực xanh' })
});
```

**Bước 1 — Browser gửi preflight:**

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

**Bước 2 — API hoặc gateway cho phép preflight:**

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**Bước 3 — Nếu browser chấp nhận, nó mới gửi `PUT` thực tế:**

```http
PUT /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"name":"Bút mực xanh"}
```

**Bước 4 — Response của `PUT` vẫn cần CORS hợp lệ:**

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

{"id":42,"name":"Bút mực xanh"}
```

### Sơ đồ hai vòng trao đổi HTTP

```mermaid
sequenceDiagram
    participant J as JavaScript
    participant B as Browser
    participant A as API
    J->>B: fetch PUT + Authorization + JSON
    B->>A: OPTIONS + Origin + Access-Control-Request-*
    A-->>B: 204 + ACAO + ACAM + ACAH
    alt Preflight hợp lệ
        B->>A: PUT + Authorization + JSON + Origin
        A-->>B: 200/4xx/5xx + ACAO phù hợp
        B-->>J: Response nếu CORS check hợp lệ
    else Preflight bị từ chối
        B-->>J: Lỗi CORS; không gửi PUT chính
    end
```

**Preflight không phải thao tác nghiệp vụ cần người dùng tự gọi.** Browser tự tạo khi quy tắc Fetch yêu cầu. Preflight cũng **không cấp quyền cập nhật**: request `PUT` chính vẫn phải được backend xác thực, phân quyền, kiểm tra body và trạng thái tài nguyên.

### Status của preflight và body

Preflight thành công thường dùng `204 No Content` hoặc một response HTTP thành công khác theo tiêu chí của Fetch; **không bắt buộc phải luôn đúng `204`**. Với `204`, không gửi response content. Browser xét status và **các CORS headers**, không đọc JSON nghiệp vụ từ body preflight.

Nếu preflight thất bại, request chính **không được gửi theo luồng Fetch đó**. Đừng nhầm `OPTIONS` thất bại với `PUT` đã chạy trong controller ứng dụng.

## 7. Các CORS response headers quan trọng

| Header | Sử dụng chính | Điều client/server cần hiểu |
|---|---|---|
| **`Access-Control-Allow-Origin`** | Phản hồi CORS | Origin cụ thể được cho phép, hoặc `*` khi hợp lệ |
| **`Access-Control-Allow-Credentials`** | Credentialed CORS | Giá trị `true` cho phép browser đọc response với credentials mode thích hợp |
| **`Access-Control-Allow-Methods`** | Preflight response | Methods browser được phép dùng trong request chính |
| **`Access-Control-Allow-Headers`** | Preflight response | Request header names được phép gửi |
| **`Access-Control-Max-Age`** | Preflight response | Thời gian browser có thể cache kết quả preflight theo giới hạn browser |
| **`Access-Control-Expose-Headers`** | Actual response | Response headers bổ sung được cho JavaScript đọc |
| **`Vary`** | Cache metadata | Cho cache biết response có thể phụ thuộc `Origin` hoặc preflight request headers |

Hai request headers dành cho preflight:

```http
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type
```

**Phân biệt hai chiều:** `Access-Control-Request-*` mô tả điều browser **muốn làm**; `Access-Control-Allow-*` là điều server **chấp thuận trong cơ chế CORS**.

### `Access-Control-Allow-Methods` không phải `Allow`

```http
Access-Control-Allow-Methods: GET, PUT, OPTIONS
```

Header này phục vụ **preflight CORS**, khác với:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD

```

`Allow` liệt kê các HTTP methods được tài nguyên đích hỗ trợ theo ngữ nghĩa `405`. Còn `Access-Control-Allow-Methods` không tự xác nhận người dùng có quyền sử dụng method đó. **CORS thành công không ngăn API trả `405`, `401` hay `403`.**

### `Access-Control-Max-Age` không phải cache body API

```http
Access-Control-Max-Age: 600
```

Browser có thể tái sử dụng **kết quả preflight** trong giới hạn và chính sách của nó, tránh gửi `OPTIONS` cho mọi request giống nhau. Giá trị này **không phải** `Cache-Control: max-age=600` cho JSON API, không cho biết token còn hiệu lực bao lâu và không bảo đảm request `PUT` sau này sẽ được server chấp nhận.

## 8. CORS cho dữ liệu công khai và wildcard `*`

Giả sử một API công khai không dựa vào cookie/session để trả dữ liệu:

```http
GET /public/catalog HTTP/1.1
Host: api.example.test
Origin: https://another.example.org

```

Response có thể dùng:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Content-Type: application/json
Cache-Control: public, max-age=300

{"items":[{"id":42,"name":"Bút mực"}]}
```

`*` nghĩa là cho phép những origin bất kỳ **đọc response trong trường hợp CORS không có credentials mode cần cấu hình riêng**. Đây không phải chứng nhận API vô hại, cũng không mặc nhiên khiến backend cho phép mọi thao tác ghi.

### Không được dùng wildcard khi browser gửi credentials

```js
const response = await fetch('https://api.example.test/account', {
  credentials: 'include'
});
```

Nếu response trả:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Browser **không cho JavaScript đọc credentialed CORS response**, vì wildcard ACAO không hợp lệ với credentials mode `include`. Việc có hay không có cookie thực tế trên đường truyền còn chịu cookie policy, nhưng **credentials mode đã ảnh hưởng quy tắc CORS**.

Để cho phép một frontend cụ thể đọc dữ liệu theo session:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

Server phải **kiểm tra allowlist** trước khi xuất giá trị origin này; không phản chiếu tùy ý mọi `Origin` nhận được.

## 9. Credentials: cookie, authentication và response có dữ liệu riêng

Trong Fetch, `credentials` điều khiển việc gửi credentials như cookies và cách xử lý một số credential liên quan:

| Fetch credentials mode | Ý nghĩa cơ bản |
|---|---|
| **`omit`** | Không gửi credentials theo cơ chế Fetch |
| **`same-origin`** (mặc định) | Chỉ gửi credentials trong điều kiện same-origin |
| **`include`** | Cho phép gửi credentials cả khi cross-origin, nhưng còn phụ thuộc chính sách cookie/browser và CORS |

Ví dụ:

```js
// Trang hiện tại: https://app.example.test
const response = await fetch('https://api.example.test/account/me', {
  credentials: 'include',
  headers: { Accept: 'application/json' }
});
```

Server có thể trả:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"id":7,"name":"Người dùng hiện tại"}
```

Ngoài CORS, cookie phải thỏa các thuộc tính **`Domain`, `Path`, `Secure`, `SameSite`**, thời hạn và các chính sách privacy/partitioning của browser. **`credentials: 'include'` không đảm bảo cookie chắc chắn được gửi.**

### Same-site không đồng nghĩa same-origin

`https://app.example.test` và `https://api.example.test` là **khác origin** nhưng có thể **cùng site** theo schemeful site. Một cookie có thể đủ điều kiện được gửi tới API theo quy tắc site/domain, nhưng `fetch` mặc định vẫn có credentials mode `same-origin`; gọi qua origin khác thường cần cấu hình rõ ràng.

### Preflight và credentials

**Preflight CORS thông thường không gửi cookie/credentials**, ngay cả khi request chính dự kiến dùng `credentials: 'include'`. Dù vậy, **preflight response cần thể hiện chính sách cho credentialed request** khi áp dụng, bao gồm `Access-Control-Allow-Credentials: true` và ACAO cụ thể; request chính vẫn cần vượt qua kiểm tra xác thực và CORS. Một số hành vi đặc biệt liên quan client TLS certificates phụ thuộc triển khai browser, không nên dựa vào chúng để thiết kế auth cho `OPTIONS`.

Không bắt buộc một preflight `OPTIONS` phải đi qua **luồng đăng nhập cần cookie** trước khi server trả CORS headers. Nếu authentication middleware chặn `OPTIONS` trước khi CORS xử lý, browser có thể không bao giờ gửi request chính.

### `Authorization`: hai điểm khác nhau

Header `Authorization` do ứng dụng đưa vào request thường **kích hoạt preflight** vì không safelisted. Browser không tự “tin” một token chỉ vì CORS trả thành công. Server luôn phải xác minh token và quyền.

Khi client cần gửi header `Authorization` trong preflighted request, server phải cho phép header này phù hợp qua `Access-Control-Allow-Headers` (thường **nêu tên `authorization` rõ ràng** thay vì trông chờ wildcard cho mọi chế độ).

## 10. Chỉ cho phép đọc những response headers nào?

Ngay cả khi browser đã cho JavaScript đọc body của một response CORS, **không phải mọi response header đều tự được expose**.

Các **CORS-safelisted response headers** thường có thể đọc mà không cần `Access-Control-Expose-Headers` gồm:

- `Cache-Control`
- `Content-Language`
- `Content-Length`
- `Content-Type`
- `Expires`
- `Last-Modified`
- `Pragma`

Những headers hữu ích khác như `ETag`, `Retry-After`, `Content-Range`, `X-Request-ID` **có thể cần được expose** khi code ứng dụng cross-origin phải đọc.

### Ví dụ: đọc ETag và Retry-After

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag, X-Request-ID
ETag: "product-v7"
X-Request-ID: req-481
Content-Type: application/json

{"id":42,"name":"Bút mực"}
```

Frontend:

```js
const response = await fetch('https://api.example.test/v1/products/42');
console.log(response.headers.get('ETag'));        // "product-v7" nếu được expose
console.log(response.headers.get('X-Request-ID')); // req-481 nếu được expose
```

Nếu API trả `429 Too Many Requests`, frontend có thể cần:

```http
HTTP/1.1 429 Too Many Requests
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Retry-After
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Rate limit exceeded","status":429}
```

**`Retry-After: 30`** là 30 **giây**, không phải mili-giây. Việc header được expose chỉ làm nó **đọc được từ JavaScript**, không tự làm quota thay đổi.

### `Set-Cookie` không phải header đọc được bằng Fetch JavaScript

`Set-Cookie` là **forbidden response-header name** đối với giao diện Fetch ở browser; JavaScript không thể đọc nó trực tiếp bằng `response.headers.get('Set-Cookie')` chỉ nhờ thêm `Access-Control-Expose-Headers`. Việc browser có chấp nhận cookie hay không là vấn đề **cookie policy, credentials mode và CORS**, không phải quyền cho JS đọc giá trị `Set-Cookie`.

## 11. CORS response có thể là `2xx`, `4xx` hoặc `5xx`

**CORS không biến response `401`/`403`/`500` thành `200`.** Browser có thể đọc một response lỗi HTTP **nếu CORS check hợp lệ**, ví dụ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: WWW-Authenticate
Vary: Origin
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Authentication required","status":401}
```

JavaScript khi đó có thể thấy:

```js
const response = await fetch('https://api.example.test/account/me');
console.log(response.status); // 401 nếu browser cho đọc response
console.log(response.ok);     // false
```

Ngược lại, nếu response HTTP `500` phát ra **không có ACAO phù hợp**, browser có thể chỉ báo CORS/network error ở Fetch. Khi ấy code **không có `Response` để đọc `status === 500`**, dù một công cụ khác thấy status ở Network hoặc gateway logs.

### `fetch()` không reject chỉ vì HTTP status là lỗi

```js
try {
  const response = await fetch('https://api.example.test/v1/products');
  if (!response.ok) {
    console.log('HTTP error:', response.status);
  }
} catch (error) {
  // Có thể do CORS, DNS/TLS, CSP, mixed content, abort hoặc lỗi mạng.
  // Không được tự kết luận status HTTP cụ thể.
  console.log('Không nhận được Response có thể đọc:', error);
}
```

Phân biệt rõ **HTTP error response** và **Fetch/network error**. CORS failure thường được biểu hiện như network error ở giao diện script, không có một mã HTTP riêng gọi là “CORS error status”.

## 12. `Vary: Origin` và caching: tránh chia sẻ sai biến thể

Giả sử một API cho phép hai origin:

```text
https://app.example.test
https://admin.example.test
```

Server phát ACAO **theo `Origin` của request** sau khi kiểm tra allowlist. Một response cho frontend có thể là:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Cache-Control: public, max-age=60
Content-Type: application/json

{"catalog":"public"}
```

Khi một request khác có `Origin: https://admin.example.test`, cache dùng chung **không được vô tình tái sử dụng** response có ACAO từ origin trước mà không xét `Vary`. `Vary: Origin` mô tả request header ảnh hưởng đến lựa chọn response.

### CORS không đủ để bảo vệ dữ liệu cá nhân khỏi cache

Nếu response phụ thuộc session/cookie/token, chỉ thêm `Vary: Origin` **không bảo đảm không có rò rỉ dữ liệu qua shared cache**. Cần tuân thủ quy tắc HTTP caching cho request có `Authorization`, đánh giá `Cache-Control: private` hoặc `no-store` và kiểm tra phân quyền ở server.

Một API public có `Access-Control-Allow-Origin: *` giống nhau cho mọi request có thể không cần vary theo `Origin` nếu response thực sự không thay đổi theo origin. Trái lại, dynamic allowlist/ACAO có thể cần `Vary`. **`Vary` chỉ liên quan cache, không phải cơ chế xác thực**.

### Preflight cache khác response cache

`Access-Control-Max-Age` cho browser cache kết quả preflight trong giới hạn riêng. `Cache-Control` cho HTTP caching xử lý representation response của API. Đừng dùng `Access-Control-Max-Age` để diễn đạt TTL của body JSON hoặc để hứa quota sẽ còn hiệu lực.

## 13. Redirect có thể thay đổi origin thực tế

Một request khởi đầu ở origin A có thể được redirect đến B:

```text
Trang: https://app.example.test
Fetch: https://api.example.test/v1/products
  -> 302 Location: https://api-v2.example.test/v1/products
```

Trong browser, Fetch xử lý redirect và CORS theo các quy tắc áp dụng. Các thay đổi origin, preflight, headers và credentials có thể khiến luồng bị chặn dù URL ban đầu có cấu hình CORS đúng. **Không kiểm tra chỉ response đầu mà bỏ qua redirect chain**.

### Ví dụ tránh redirect tự động nếu không được phép

```js
await fetch('https://api.example.test/v1/products', {
  redirect: 'error'
});
```

`redirect: 'error'` cho phép ứng dụng **từ chối việc theo redirect** thay vì chỉ kiểm tra `response.redirected` sau khi chuyển hướng đã xảy ra. Trong những ứng dụng có token hoặc body nhạy cảm, nên giới hạn URI/scheme/origin đích theo chính sách bảo mật.

### Reverse proxy không giống redirect

- **Reverse proxy same-origin:** Trang ở `http://localhost:5173` gọi `/api/products`; server `:5173` proxy nội bộ sang backend `:8080`. **Browser thấy URL same-origin**.
- **HTTP redirect:** Trang gọi `/api/products` rồi server trả `Location: http://localhost:8080/api/products`. Browser theo đích `:8080`, trở thành **cross-origin**.

Một reverse proxy có thể giúp cấu trúc URL đơn giản hơn, nhưng vẫn phải xử lý HTTPS, forwarding headers, cookies, authentication và an ninh server–server đúng cách.

## 14. `mode: 'no-cors'` không phải giải pháp để đọc API

Khi gặp CORS error, thêm `mode: 'no-cors'` thường **không giải quyết được nhu cầu đọc JSON**:

```js
const response = await fetch('https://api.example.test/private', {
  mode: 'no-cors'
});

console.log(response.type);   // Thường là 'opaque'
console.log(response.status); // 0 với opaque response
```

Với **opaque filtered response**, JavaScript không truy cập được status HTTP thật, body hay các headers như với một response CORS được cấp phép. `status === 0` **không phải mã trạng thái HTTP 0 do server gửi**.

`no-cors` còn giới hạn methods/headers, nên không thể dùng nó như một cách gửi tùy ý `PUT` JSON với `Authorization` rồi đọc response. **Nếu cần đọc API cross-origin, phải cấu hình CORS hợp lệ hoặc dùng same-origin proxy theo kiến trúc phù hợp.**

### CORS cũng không cấp quyền đọc iframe DOM

Một iframe ở `https://accounts.example.test` có thể trả `Access-Control-Allow-Origin: https://app.example.test`, nhưng điều đó **không tự cho script của trang cha đọc `iframe.contentWindow.document`**. Việc chia sẻ DOM khác với đọc một HTTP response qua Fetch; khi hai trang cần trao đổi dữ liệu, cân nhắc `postMessage` có kiểm tra origin.

## 15. CORS không phải authentication, authorization hay bảo vệ CSRF

CORS thuộc **chính sách của browser về chia sẻ response**. Nó không ngăn các client ngoài browser gửi request. Một attacker có thể dùng server-side script/curl để gửi yêu cầu HTTP đến API nếu mạng cho phép; vì vậy:

1. **Authentication** phải xác định người gọi.
2. **Authorization** phải quyết định người gọi được truy cập/sửa tài nguyên nào.
3. **CSRF protection** phải xét khi ứng dụng dùng ambient credentials như session cookie để xử lý thao tác có side effects.
4. **Rate limiting** bảo vệ quota và năng lực xử lý.
5. **CORS** giới hạn những origin được browser cho đọc response trong CORS mode.

### Tại sao CORS không tự chống CSRF?

Một website không được CORS cho phép **có thể vẫn gây ra một số cross-site requests**, chẳng hạn HTML form POST, trong những điều kiện cookie và browser cho phép. Browser có thể chặn **đọc response**, nhưng request có thể đã gây side effect ở backend.

Vì thế server cần các biện pháp phù hợp như **CSRF token, kiểm tra `Origin`/`Referer` khi thích hợp, `SameSite` cookies, yêu cầu xác thực và chính sách nội dung request**. Không chỉ dựa vào ACAO hoặc suy nghĩ “không có CORS thì không ai gửi được request”.

### `Origin` không phải credential

Browser kiểm soát `Origin` theo quy tắc của Fetch; nhưng một HTTP client ngoài browser có thể tự tạo header:

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  https://api.example.test/v1/products
```

Điều này **không chứng minh request thực sự được gửi bởi JavaScript đáng tin cậy**. Backend không được dùng `Origin` thay cho login/token/authorization, dù có thể dùng nó như một tín hiệu trong chính sách CSRF/allowlist.

## 16. Allowlist CORS an toàn: tránh phản chiếu mọi origin

Một cách triển khai sai:

```text
Nhận Origin: https://any-site.example
Trả lại Access-Control-Allow-Origin: https://any-site.example
Đồng thời Access-Control-Allow-Credentials: true
```

Nếu server chỉ **phản chiếu mọi `Origin` mà không kiểm tra**, một website bất kỳ có thể được browser cho đọc response mang session credentials khi các điều kiện khác phù hợp. Đây là rủi ro bảo mật, nhất là với dữ liệu cá nhân.

### Cách đúng: kiểm tra origin đầy đủ

Ví dụ pseudo-code minh họa:

```js
const allowedOrigins = new Set([
  'https://app.example.test',
  'https://admin.example.test'
]);

function applyCors(response, requestOrigin) {
  if (!requestOrigin || !allowedOrigins.has(requestOrigin)) {
    return response; // Không phát ACAO cho origin không được phép.
  }
  response.setHeader('Access-Control-Allow-Origin', requestOrigin);
  response.setHeader('Vary', 'Origin');
  response.setHeader('Access-Control-Allow-Credentials', 'true');
  return response;
}
```

Đây là **pseudo-code**, không phải server hoàn chỉnh: còn cần xử lý `OPTIONS`, allowed methods/headers, cache, headers sẵn có và chính sách auth. **Chỉ bật `Access-Control-Allow-Credentials: true` nếu API thực sự thiết kế cho credentialed CORS**.

### Vì sao không chỉ kiểm tra chuỗi kết thúc bằng `example.test`?

Kiểm tra sơ sài kiểu `origin.includes('example.test')` hoặc `origin.endsWith('example.test')` có thể chấp nhận những hostname ngoài ý muốn, chẳng hạn tên chứa chuỗi đó nhưng không thuộc domain tin cậy. Nếu cần hỗ trợ subdomain động, phải **parse URL, kiểm tra scheme, hostname ranh giới subdomain, port, và danh sách tenant tin cậy** theo chính sách chính xác.

**Không mặc định cho phép `Origin: null`.** Nhiều opaque origins không đáng tin cậy có thể serialize thành `null`, ví dụ tài liệu `data:` hay iframe sandboxed. Cho phép `null` với credentials có thể tạo rủi ro nếu backend coi nó tương đương một nguồn tin cậy.

## 17. CORS cho API Java: ví dụ Spring Web MVC

Một backend Java dùng Spring MVC có thể công bố CORS cho frontend ở một origin cụ thể. Giả sử:

```text
Frontend: http://localhost:5173
Backend:  http://localhost:8080
```

Hai URL khác port, nên **cross-origin**.

### Ví dụ endpoint công khai chỉ đọc

```java
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import java.util.List;

@RestController
public class ProductController {

    @CrossOrigin(origins = "http://localhost:5173")
    @GetMapping("/api/products")
    public List<String> products() {
        return List.of("Pen", "Notebook");
    }
}
```

Nếu project có Spring Web MVC và không có lớp filter/security khác chặn CORS trước, annotation trên có thể khiến Spring xử lý những CORS requests phù hợp cho handler. **Không dùng `@CrossOrigin(origins = "*")` một cách máy móc cho API trả dữ liệu riêng**. Và **CORS không thay thế kiểm tra quyền**.

### Ví dụ cấu hình tập trung

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class WebCorsConfig implements WebMvcConfigurer {
    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins("http://localhost:5173")
            .allowedMethods("GET", "POST", "PUT", "DELETE", "OPTIONS")
            .allowedHeaders("Content-Type", "Authorization", "If-Match")
            .exposedHeaders("ETag", "Retry-After", "X-Request-ID")
            .maxAge(600);
    }
}
```

Đây là cấu hình **không chủ động bật credentials**. Nếu API dùng session cookies/cross-origin credentials, phải thiết kế riêng chính sách cho phép origin cụ thể và `allowCredentials(true)` trong bối cảnh cấu hình phù hợp, kèm bảo vệ CSRF/auth và cookie attributes. Không kết hợp wildcard origins với credentialed access.

### Khi có Spring Security

Nếu một **security filter chain** từ chối preflight trước khi CORS logic chạy, `OPTIONS` có thể nhận `401`/`403` và browser không gửi request chính. Khi dùng Spring Security, cần tích hợp **CORS processing đúng thứ tự** theo phiên bản framework/cấu hình ứng dụng và không vô hiệu hóa CSRF/auth tùy tiện.

**Không suy ra cấu hình Spring MVC một mình luôn đủ** nếu phía trước còn API gateway, reverse proxy, service mesh hoặc CDN. Thành phần thực sự phát response, kể cả response lỗi, cần có CORS policy phù hợp khi muốn browser đọc response đó.

## 18. JavaScript Fetch: xử lý status và CORS đúng cách

### API công khai, không gửi cookie

```js
async function loadProducts() {
  let response;
  try {
    response = await fetch('https://api.example.test/v1/products', {
      method: 'GET',
      credentials: 'omit',
      headers: { Accept: 'application/json' }
    });
  } catch (error) {
    // Có thể là CORS, network, TLS, CSP, mixed content hoặc bị hủy.
    return { kind: 'no_readable_response', reason: String(error) };
  }

  if (!response.ok) {
    return { kind: 'http_error', status: response.status };
  }

  const mediaType = response.headers.get('Content-Type') || '';
  if (!mediaType.includes('application/json')) {
    return { kind: 'unexpected_media_type', mediaType };
  }
  return { kind: 'success', data: await response.json() };
}
```

**Lưu ý:** Một `fetch` reject **không cho phép suy ra** chính xác server đã trả `403`, `500` hay không có response. Cần thêm Network/Console và logs ở tầng gateway/backend.

### API có session cookie

```js
async function loadCurrentAccount() {
  const response = await fetch('https://api.example.test/account/me', {
    credentials: 'include',
    headers: { Accept: 'application/json' }
  });

  if (response.status === 401) {
    return { kind: 'authentication_required' };
  }
  if (!response.ok) {
    throw new Error('HTTP ' + response.status);
  }
  return response.json();
}
```

Đoạn code giả định **browser đã được cấp quyền đọc response theo CORS**, API/cookie có cấu hình tương ứng và response thành công là JSON. Với lỗi CORS, `fetch` có thể reject **trước khi code kiểm tra `response.status`**; vì vậy caller còn cần `try/catch` ở lớp ứng dụng.

### Đọc `Retry-After` trên response lỗi

```js
const response = await fetch('https://api.example.test/reports');
if (response.status === 429 || response.status === 503) {
  const retryAfter = response.headers.get('Retry-After');
  console.log('Retry-After:', retryAfter);
  // Server phải expose Retry-After trong CORS nếu muốn JS đọc được.
}
```

Khi gửi lại request, còn phải xét method/idempotency, số lần retry, deadline và backoff. **CORS hợp lệ không có nghĩa `POST` tạo dữ liệu có thể retry vô điều kiện.**

## 19. Dùng `curl` để kiểm tra headers, không thay thế browser test

`curl` là HTTP client ngoài browser nên **không tự thực thi SOP/CORS như Fetch JavaScript**. Tuy vậy, có thể dùng để xem chính xác server phản hồi với header `Origin`.

### Thử request cơ bản

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  -H 'Accept: application/json' \
  https://api.example.test/v1/products
```

Trong response, quan sát ACAO và những trường cần thiết:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

{"items":[]}
```

### Thử preflight

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/v1/products/42
```

Kiểm tra response có:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Các host `example.test` là **miền minh họa**, cần thay bằng môi trường thử nghiệm được phép. **Curl nhận `200` không chứng minh browser cũng đọc được JSON**, và việc tự đặt `Origin` bằng curl không chứng minh user đã được browser cho phép truy cập.

### Java `HttpClient` cũng không thay browser CORS

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class CorsDiagnosticClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/v1/products"))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Body: " + response.body());
    }
}
```

`java.net.http.HttpClient` không tự chặn đọc HTTP response theo browser CORS, nhưng **vẫn chịu TLS/network, HTTP protocol và authentication/authorization** của server. Test browser vẫn cần thiết để xác minh luồng Fetch cross-origin.

## 20. DevTools: phân biệt lỗi CORS với lỗi HTTP và lỗi mạng

Trong Chrome/Firefox/Edge DevTools, mở **Network** và **Console**, rồi xác định:

| Quan sát | Cần hỏi gì? |
|---|---|
| **Page origin** | `window.location.origin` của tài liệu đang chạy là gì? |
| **Request URL** | URL đích sau khi resolve relative path và redirect thuộc origin nào? |
| **Request method** | `GET`, `POST`, `PUT` hay `OPTIONS` preflight? |
| **Request `Origin`** | Browser gửi origin nào, có `null` không? |
| **Preflight** | Có `OPTIONS` trước request chính? Status và CORS headers hợp lệ? |
| **Response `Access-Control-Allow-Origin`** | Origin cụ thể khớp hay dùng `*`? |
| **Credentials** | Fetch mode, cookie policy, ACAO cụ thể và ACAC có phù hợp? |
| **Allow-Methods/Allow-Headers** | Preflight có cho đúng method và header names? |
| **Expose-Headers** | Code có được đọc `ETag`/`Retry-After`/`Content-Range` không? |
| **HTTP status** | Server thật trả `200`/`401`/`403`/`500` hay Fetch không nhận response có thể đọc? |
| **Redirect chain** | Có chuyển sang host/scheme/port khác? |
| **CSP/mixed content/TLS** | Có lỗi khác CORS khiến request bị chặn/hủy? |

### Bốn lỗi dễ nhầm

**Trường hợp A — HTTP `401`, CORS hợp lệ**

Browser đọc được `response.status === 401`; cần xử lý authentication, không “sửa CORS”.

**Trường hợp B — HTTP `500` thiếu CORS**

Server/gateway trả lỗi, nhưng JavaScript chỉ nhận CORS error. Phải kiểm tra cấu hình CORS cho **error response**, ngoài việc sửa lỗi gốc của backend.

**Trường hợp C — Preflight `OPTIONS` thất bại**

Request `PUT` dự kiến **chưa được gửi** theo Fetch; cần xem server có đáp ứng `OPTIONS`, allow origin/method/headers và thứ tự security filters không.

**Trường hợp D — Không có HTTP response**

DNS, TLS handshake, TCP reset, CSP `connect-src`, HTTPS gọi HTTP bị mixed-content policy chặn, client abort hoặc timeout cũng có thể khiến Fetch reject. **Không tự kết luận là lỗi CORS hoặc status `504`** chỉ từ `TypeError: Failed to fetch`.

## 21. CORS và các security headers khác: đừng dùng nhầm

| Cơ chế | Chức năng chính | Không dùng để thay thế |
|---|---|---|
| **SOP** | Cách ly quyền truy cập theo origin | Auth, CSRF |
| **CORS** | Cho browser đọc HTTP response cross-origin theo chính sách | Authentication, authorization, bảo vệ CSRF hoàn chỉnh |
| **`Content-Security-Policy: connect-src`** | Giới hạn đích Fetch/WebSocket/kết nối theo CSP | CORS headers của API |
| **`Content-Security-Policy: frame-ancestors`** | Hạn chế website khác nhúng tài liệu vào iframe | ACAO hoặc `Access-Control-Allow-Methods` |
| **`X-Frame-Options`** | Hạn chế framing theo cơ chế cũ | CORS |
| **`Cross-Origin-Resource-Policy` (CORP)** | Hạn chế một số no-CORS cross-origin resource loads | CORS read permission |
| **`Cross-Origin-Opener-Policy` (COOP)** | Quản lý cách ly browsing context groups | CORS |
| **`Cross-Origin-Embedder-Policy` (COEP)** | Áp dụng yêu cầu đặc biệt cho embedded resources | CORS |
| **`SameSite` cookies** | Điều khiển cookie trong ngữ cảnh site | Origin comparison hoặc ACAO |

**Sửa CORS không tự gỡ lỗi CSP `connect-src`, TLS, DNS hoặc `frame-ancestors`**. Những lỗi này có thể hiển thị gần nhau trong Console nhưng nằm ở các bước kiểm soát khác nhau.

### HTTP version không làm thay đổi ý nghĩa CORS

Ví dụ HTTP/1.1 request line:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test

```

Trong HTTP/2/HTTP/3, thông tin URL/status được biểu diễn bằng pseudo-headers:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/products
origin: https://app.example.test
```

Ý nghĩa origin và CORS không đổi; chỉ cách biểu diễn/framing HTTP khác. Lỗi stream/connection **không tự trở thành một HTTP status CORS**.

## 22. Các hiểu nhầm phổ biến về CORS

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “CORS cho server biết có được xử lý request không.” | CORS chủ yếu cho browser quyết định truy cập response theo chính sách; auth/quyền do server kiểm tra. |
| “Khác subdomain nhưng cùng công ty thì không cần CORS.” | Host khác là cross-origin dù cùng domain cha. |
| “Frontend và backend cùng localhost nên same-origin.” | Khác port là cross-origin. |
| “Thấy `200` trong Network thì Fetch chắc chắn đọc được JSON.” | Thiếu ACAO phù hợp có thể khiến browser chặn đọc. |
| “Bị CORS block nghĩa là request không tới server.” | Với request không preflight, request có thể đã được gửi/xử lý. |
| “Mọi cross-origin request đều preflight.” | Không; phụ thuộc method, headers, content type và Fetch rules. |
| “GET không bao giờ preflight.” | `GET` có header `Authorization` có thể cần preflight. |
| “POST chắc chắn preflight.” | `POST` với safelisted headers/content type có thể không cần. |
| “Preflight `204` chứng minh PUT sẽ thành công.” | Chỉ xác nhận điều kiện CORS, không bảo đảm auth hay kết quả nghiệp vụ. |
| “`Access-Control-Allow-Methods` cấp quyền sử dụng PUT.” | Nó dành cho CORS; server vẫn phải xác thực, phân quyền, kiểm tra method của resource. |
| “ACAO nhận nhiều origin phân tách dấu phẩy.” | ACAO có một origin phù hợp hoặc `*` theo quy tắc; dùng allowlist/đáp ứng động. |
| “ACAO `*` dùng được cho Fetch với `credentials: 'include'`.” | Không được browser cho đọc credentialed CORS response với wildcard. |
| “`credentials: 'include'` bảo đảm cookie được gửi.” | Cookie policy, `Domain`, `SameSite`, `Secure` và browser privacy controls vẫn áp dụng. |
| “Preflight phải mang cookie để server quyết định CORS.” | Preflight thông thường không gửi credentials; server cấu hình chính sách CORS riêng. |
| “`Authorization` có token thì không cần CORS.” | Token không thay thế CORS check; header còn thường kích hoạt preflight. |
| “`Access-Control-Expose-Headers` cho JS đọc mọi header, kể cả Set-Cookie.” | `Set-Cookie` là forbidden response header trong Fetch; không expose kiểu đó. |
| “`Vary: Origin` thay thế kiểm tra quyền.” | `Vary` phục vụ cache; auth/quyền phải kiểm tra riêng. |
| “CORS ngăn mọi CSRF.” | Một số cross-site requests vẫn được gửi và có thể tạo side effects; cần chống CSRF. |
| “`Origin` là credential đáng tin.” | Curl/server-side clients có thể tự tạo; nó không chứng minh danh tính. |
| “Bật `mode: 'no-cors'` là đọc được dữ liệu.” | Opaque response giấu body/status thực tế. |
| “`response.status === 0` là HTTP 0 từ server.” | Trong Fetch có thể là opaque filtered response, không phải HTTP status. |
| “CORS mở quyền đọc DOM iframe.” | SOP DOM khác cơ chế CORS HTTP response. |
| “CORS được cấu hình đúng ở controller nên mọi lỗi đều đọc được.” | Error response do security filter/gateway phát cũng cần xem CORS headers. |
| “Curl đọc được API chứng minh browser CORS hoạt động.” | Curl không thực thi browser CORS như Fetch. |
| “Đổi HTTP/1.1 sang HTTP/2 sẽ hết CORS.” | CORS dựa trên origin và Fetch policy, không phụ thuộc status line dạng văn bản. |

## 23. Tình huống thực hành và đáp án

**Tình huống 1 — Hai origin địa phương.** Frontend chạy `http://localhost:5173`, backend ở `http://localhost:8080`. Vì sao một `fetch('/api')` và `fetch('http://localhost:8080/api')` có thể khác nhau?

**Đáp án:** `/api` được resolve dựa trên origin/base URL của trang (thường `:5173`), còn URL tuyệt đối `:8080` khác port nên cross-origin. Nếu có dev proxy ở `:5173`, lời gọi relative có thể được server proxy chuyển tiếp.

**Tình huống 2 — Server `200`, app lỗi.** API trả JSON `200` nhưng không có ACAO. Fetch ở một origin khác có đọc được body không?

**Đáp án:** Không, nếu browser CORS check thất bại. HTTP request có thể đã thành công, nhưng script không được đọc response.

**Tình huống 3 — CORS hợp lệ, status `401`.** API trả `Access-Control-Allow-Origin` đúng và `401 Unauthorized`. Frontend nhận gì?

**Đáp án:** Nếu các điều kiện CORS thỏa, JavaScript nhận `Response` có `status === 401`, rồi xử lý authentication. CORS không biến `401` thành `200`.

**Tình huống 4 — `GET` có `Authorization`.** Browser có thể gửi `OPTIONS` trước không?

**Đáp án:** Có. Header `Authorization` không thuộc tập CORS-safelisted thông thường, nên có thể kích hoạt preflight.

**Tình huống 5 — `POST` JSON.** Browser gửi `Content-Type: application/json` tới API khác origin. Tại sao có preflight?

**Đáp án:** `application/json` không thuộc ba media types thường được safelist cho `Content-Type` trong CORS; browser kiểm tra preflight khi cần.

**Tình huống 6 — Preflight thành công.** Server trả `204` cùng ACAO, ACAM và ACAH phù hợp cho `PUT`. Request chính có chắc trả `200`?

**Đáp án:** Không. Request chính vẫn có thể trả `401`, `403`, `409`, `500` hoặc kết quả khác vì logic API.

**Tình huống 7 — Preflight thất bại.** `OPTIONS` bị authentication middleware trả `401` không có CORS headers. Browser đã gửi `PUT` nghiệp vụ chưa?

**Đáp án:** Theo luồng Fetch preflight thất bại, browser **không gửi request `PUT` chính**. Cần xử lý CORS preflight đúng tầng.

**Tình huống 8 — Danh sách ACAO.** Backend trả `Access-Control-Allow-Origin: https://app.example.test, https://admin.example.test`. Có đúng cú pháp cho phép hai origins không?

**Đáp án:** Không. Phải kiểm tra allowlist và trả **một origin cụ thể** phù hợp với request, hoặc wildcard khi các điều kiện cho phép.

**Tình huống 9 — Public API.** Endpoint công khai không gửi credentials muốn cho nhiều websites đọc. Có thể dùng `Access-Control-Allow-Origin: *` không?

**Đáp án:** Có thể, nếu đáp ứng các yêu cầu CORS khác và không thiết kế cho credentialed response. Backend vẫn phải kiểm soát dữ liệu công khai và các methods được thực thi.

**Tình huống 10 — Session cookie.** Frontend dùng `credentials: 'include'`, API trả `Access-Control-Allow-Origin: *` và `Access-Control-Allow-Credentials: true`. JavaScript đọc được không?

**Đáp án:** Không; ACAO wildcard không hợp lệ cho credentialed CORS response.

**Tình huống 11 — Credentialed preflight.** Browser dự kiến gửi cookie ở request chính. Có thể dựa vào cookie trong `OPTIONS` preflight để xác thực không?

**Đáp án:** Không nên. Preflight CORS thông thường **không gửi credentials**; server phải xử lý policy CORS độc lập và kiểm tra quyền khi request chính đến.

**Tình huống 12 — Đọc ETag.** API trả ETag trong response CORS nhưng `response.headers.get('ETag')` trả `null`. Một khả năng là gì?

**Đáp án:** Header chưa được expose bằng `Access-Control-Expose-Headers: ETag`, dù body đã được phép đọc.

**Tình huống 13 — Set-Cookie.** Có thể thêm `Access-Control-Expose-Headers: Set-Cookie` để JavaScript lấy giá trị cookie qua `response.headers` không?

**Đáp án:** Không. `Set-Cookie` là forbidden response-header name trong Fetch, không được expose theo cách đó.

**Tình huống 14 — Cache dùng chung.** Server phản chiếu origin hợp lệ vào ACAO mà không có `Vary: Origin`. Có rủi ro gì?

**Đáp án:** Cache có thể dùng response mang ACAO của một origin cho request có origin khác. Phải cấu hình vary/cache đúng khi response phụ thuộc `Origin`, đồng thời bảo vệ dữ liệu cá nhân độc lập.

**Tình huống 15 — `no-cors`.** Frontend thêm `mode: 'no-cors'` và thấy `status === 0`. Server đã trả HTTP status 0 chưa?

**Đáp án:** Không. Đây có thể là response `opaque` của Fetch; JavaScript không đọc được HTTP status/body thật.

**Tình huống 16 — Form POST.** Trang ngoài origin gửi HTML form đến API có cookie/session. CORS có tự ngăn tác dụng phụ không?

**Đáp án:** Không bảo đảm. CORS không thay thế kiểm tra auth/authorization và các biện pháp chống CSRF.

**Tình huống 17 — Redirect.** API ban đầu có ACAO hợp lệ nhưng redirect sang host khác. Tại sao browser vẫn lỗi?

**Đáp án:** URL đích redirect có origin/chính sách khác và toàn bộ luồng Fetch cần tuân thủ CORS/redirect rules. Hãy xem request cuối cùng và redirect chain.

**Tình huống 18 — Backend Java.** Spring MVC đã có `@CrossOrigin` nhưng preflight vẫn trả `401` ở gateway. Chỉ sửa controller là đủ chưa?

**Đáp án:** Chưa chắc. Gateway/security filter có thể chặn trước khi vào controller; cần xử lý CORS ở đúng tầng phát response/preflight.

**Tình huống 19 — Curl thành công.** `curl -i` đọc JSON API bình thường, còn browser báo CORS. Điều gì khác nhau?

**Đáp án:** Curl không thực thi browser SOP/CORS check. Cần xem request `Origin`, response ACAO, preflight và credentials trên browser.

**Tình huống 20 — Lỗi `500` bị che.** API trả `500` nhưng response lỗi thiếu ACAO; ứng dụng chỉ nhận TypeError. Có được kết luận đây là HTTP `500` từ code JavaScript không?

**Đáp án:** Không chỉ từ exception Fetch. Cần Network/gateway logs để xác minh HTTP response thực tế rồi sửa cả lỗi backend và cấu hình CORS cho error responses khi phù hợp.

## 24. Checklist thiết kế và gỡ lỗi CORS

Trước khi triển khai hoặc khắc phục CORS:

1. **Xác định đúng origin** của trang và API: scheme, host, port hiệu dụng.
2. **Xác định mục tiêu**: đọc HTTP response bằng Fetch, nhúng ảnh, thao tác DOM iframe hay gửi form?
3. **Xác định request mode và credentials mode** của browser; đừng thay bằng `no-cors` để tránh kiểm tra.
4. **Xác định có preflight không** dựa trên method, headers và content type.
5. **Kiểm tra `Origin` của request** và allowlist server; so sánh đầy đủ, không dùng kiểm tra chuỗi hời hợt.
6. **Trả một ACAO hợp lệ**: origin cụ thể được cho phép hoặc wildcard khi đúng điều kiện.
7. **Với credentials**, dùng ACAO cụ thể và `Access-Control-Allow-Credentials: true` khi cần, đồng thời kiểm tra cookie/auth/CSRF.
8. **Với preflight**, đáp ứng đúng `Access-Control-Allow-Methods` và `Access-Control-Allow-Headers`, đồng thời không để filter chặn `OPTIONS` sai cách.
9. **Với response thực tế**, kể cả `401`/`403`/`500`, áp dụng CORS khi cần cho frontend đọc status và body.
10. **Nếu script cần headers phụ**, expose `ETag`, `Retry-After`, `Content-Range` hay request ID đúng nhu cầu; không cố expose `Set-Cookie`.
11. **Cấu hình cache**, `Vary: Origin` khi ACAO thay đổi theo origin; đừng dùng `Vary` thay auth hoặc privacy controls.
12. **Kiểm tra redirect chain** và origin đích cuối; so sánh reverse proxy với redirect.
13. **Dùng DevTools**, phân biệt lỗi HTTP với CORS failure và lỗi DNS/TLS/CSP/mixed content.
14. **Dùng curl/Java để quan sát HTTP**, nhưng phải xác minh lại bằng browser vì các client đó không thực thi SOP/CORS giống Fetch.
15. **Không phản chiếu mọi origin** khi bật credentials; không tự cho phép `Origin: null`.
16. **Không gán kết quả nghiệp vụ dựa vào CORS**: request có thể đã chạy, kể cả khi JavaScript không đọc được response.

**Kết luận:** **CORS là giao thức chia sẻ HTTP response liên nguồn có kiểm soát trong trình duyệt**, đặt trên nền tảng Same-Origin Policy. Khi phân tích một lỗi CORS, điều quan trọng không chỉ là status `200`, `401` hay `500`, mà là **browser có gửi request hay không, có preflight hay không, server trả headers nào và script có quyền đọc response hay không**. Phân biệt rõ các bước đó giúp API Java và frontend hoạt động đúng, tránh mở quyền quá rộng và bảo đảm authentication, authorization, cache và CSRF vẫn được xử lý tại tầng thích hợp.

### Tài liệu tham khảo

- [WHATWG Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): quy tắc kiểm tra CORS, preflight, credentials và filtered responses.
- [WHATWG URL Standard — Origin](https://url.spec.whatwg.org/#origin): xác định origin từ URL đã chuẩn hóa.
- [WHATWG HTML Standard — Origin](https://html.spec.whatwg.org/multipage/browsers.html#origin): mô hình origin và SOP ở ngữ cảnh tài liệu.
- [RFC 6454 — The Web Origin Concept](https://www.rfc-editor.org/rfc/rfc6454.html): định nghĩa web origin và request header `Origin`.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, status codes, headers, HTTP requests/responses.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Vary`, freshness và sử dụng response qua cache.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): hướng dẫn preflight, credentials, response headers và gỡ lỗi.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): phân biệt gửi, nhúng và đọc liên nguồn.
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API): sử dụng Fetch, modes, credentials và xử lý response.
