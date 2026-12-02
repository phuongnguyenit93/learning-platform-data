# Preflight bằng OPTIONS và thông tin phương thức, trường dự kiến

Một frontend ở `https://app.example.test` gửi `PUT` để sửa thông tin sản phẩm của API `https://api.example.test`. Trong Network tab, bạn thấy **hai HTTP requests**: trước tiên là `OPTIONS /v1/products/42`, sau đó mới là `PUT /v1/products/42`. Request `OPTIONS` không mang JSON cập nhật, cũng không mang giá trị bearer token; thay vào đó có:

```http
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type
```

Đây là **CORS preflight**: trình duyệt **hỏi trước** server liệu request cross-origin dự kiến có được phép gửi với **method** và **request header names** đó hay không. Server trả lời bằng những trường `Access-Control-Allow-*`; nếu browser chấp nhận, nó mới gửi **request nghiệp vụ thực tế**. Preflight thành công **không đồng nghĩa** cập nhật sản phẩm thành công, còn preflight thất bại thường khiến **`PUT` thực tế chưa được gửi**.

Bài học thuộc chương **Nguồn gốc và CORS**, trong mô-đun **HTTP request–response fundamentals**. Mục tiêu là hiểu chính xác luồng **URL → method → request headers/body → preflight OPTIONS → actual request → response status/headers/body → cache, redirect và lỗi kết nối**, đặc biệt cách đọc những trường *“phương thức và trường dự kiến”* trong preflight mà không nhầm chúng với quyền xác thực/phân quyền của API.

> **Thông điệp chính:** `Access-Control-Request-Method` mô tả **HTTP method sắp dùng**. `Access-Control-Request-Headers` mô tả **tên các request headers dự kiến** chứ **không chứa giá trị header**. Hai trường này không phải credential; chúng giúp server công bố **CORS policy**, không thay thế authentication, authorization hay CSRF protection.

## 1. Vì sao browser cần hỏi trước bằng `OPTIONS`?

**Same-Origin Policy (SOP)** hạn chế quyền JavaScript ở origin này đọc dữ liệu của origin khác. **CORS** cho server khai báo những origin có thể đọc response cross-origin trong browser. Đối với một số request không thuộc tập CORS-safelisted, browser còn làm một **preflight** để biết server có cho phép loại method và header names dự định hay không.

Tình huống điển hình:

```text
Frontend: https://app.example.test
Backend:  https://api.example.test

Origin frontend: https://app.example.test
Origin API:      https://api.example.test

=> Khác origin vì host khác.
=> Fetch cross-origin có thể chịu CORS và preflight.
```

Trình duyệt không nên tự cho rằng API muốn tiếp nhận mọi `PUT`, `DELETE` hoặc request mang `Authorization` từ bất kỳ website nào. Với những yêu cầu cần tiền kiểm, nó trao đổi **`OPTIONS` trước**, rồi mới gửi request chính nếu policy được chấp nhận.

### Preflight không phải lời hứa về kết quả nghiệp vụ

```mermaid
sequenceDiagram
    participant J as JavaScript frontend
    participant B as Browser Fetch
    participant S as API Server
    J->>B: fetch PUT /v1/products/42 + JSON + Authorization
    B->>S: OPTIONS + Origin + Access-Control-Request-*
    S-->>B: 204 + Access-Control-Allow-*
    alt Preflight hợp lệ
        B->>S: PUT /v1/products/42 + body + Authorization
        S-->>B: 200/401/403/409/500 + CORS headers
        B-->>J: Response nếu actual CORS check hợp lệ
    else Preflight thất bại
        B-->>J: Fetch/CORS error
        Note over B,S: Không gửi PUT nghiệp vụ theo luồng này
    end
```

**Preflight kiểm tra chính sách của browser**, còn request thực tế chịu **authentication, authorization, validation, trạng thái tài nguyên, quota, idempotency** và những điều kiện khác của server.

## 2. Xác định cross-origin trước khi tìm `OPTIONS`

Với URL HTTP(S) thông thường, **origin** gồm **scheme, host, port hiệu dụng**. Path, query và fragment **không** nằm trong origin.

| Trang | URL đích | Cross-origin? | Vì sao? |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/b` | **Không** | Chỉ khác path |
| `https://app.example.test` | `https://app.example.test:443/api` | **Không** | `443` là cổng HTTPS mặc định |
| `http://app.example.test` | `https://app.example.test` | **Có** | Scheme khác |
| `https://app.example.test` | `https://api.example.test` | **Có** | Host khác |
| `http://localhost:5173` | `http://localhost:8080` | **Có** | Port khác |
| `http://localhost:8080` | `http://127.0.0.1:8080` | **Có** | Host khác dù đều loopback |
| `https://app.example.test` | `https://app.example.test:8443` | **Có** | Port hiệu dụng khác |

**Same-origin request thông thường không cần CORS preflight**, kể cả nếu method là `PUT` và content type là JSON. Nhưng server vẫn có thể áp dụng các biện pháp bảo mật riêng.

**Same-site không đồng nghĩa same-origin.** `https://app.example.test` và `https://api.example.test` có thể cùng *schemeful site* nhưng vẫn cross-origin. Cookie `SameSite` và SOP/CORS sử dụng những ranh giới khác nhau.

### So sánh URL bằng parser

```js
const page = new URL('https://app.example.test/dashboard');
const api  = new URL('https://api.example.test/v1/products');

console.log(page.origin); // https://app.example.test
console.log(api.origin);  // https://api.example.test
console.log(page.origin === api.origin); // false
```

Không tự cắt URL theo dấu chấm hoặc dấu hai chấm để kiểm tra origin; còn có IPv6, default ports và URL normalization.

## 3. Request `OPTIONS` nào là CORS preflight?

**`OPTIONS` là một HTTP method bình thường**, có ngữ nghĩa truy vấn khả năng/tùy chọn giao tiếp của target resource. CORS preflight **sử dụng method `OPTIONS`** cùng các headers đặc trưng, nhưng **không phải mọi `OPTIONS` đều là preflight**.

Ví dụ **preflight do browser tạo**:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

Ví dụ một **OPTIONS thông thường** do HTTP client gửi để hỏi resource:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test

```

**Không nên chỉ nhìn method `OPTIONS` để tuyên bố request là CORS preflight.** Với CORS preflight, các trường `Origin` và `Access-Control-Request-Method` là dấu hiệu quan trọng của cơ chế hỏi trước.

### `Access-Control-Request-Method` không phải method của request hiện tại

Trong request preflight:

```http
OPTIONS /v1/products/42 HTTP/1.1
Access-Control-Request-Method: PUT
```

- HTTP method **đang được gửi** là **`OPTIONS`**.
- HTTP method **dự kiến gửi ở request chính** là **`PUT`**.

Nếu backend log mọi request `OPTIONS` như đã cập nhật sản phẩm hoặc định tuyến chúng vào một controller `PUT`, đó là sai luồng xử lý.

## 4. Cấu trúc một preflight request đầy đủ

Một preflight có thể trông như sau:

```http
OPTIONS /v1/orders/481 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type, if-match
Accept: */*

```

| Thành phần | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| **Request line** | `OPTIONS /v1/orders/481` | Browser đang hỏi policy của URL đích |
| **`Host`** | `api.example.test` | Host đích trong HTTP/1.1 |
| **`Origin`** | `https://app.example.test` | Origin của ngữ cảnh khởi tạo request |
| **`Access-Control-Request-Method`** | `PATCH` | Method mà browser **muốn gửi tiếp** |
| **`Access-Control-Request-Headers`** | `authorization, content-type, if-match` | **Tên headers** không safelisted mà request chính muốn sử dụng |
| **Body** | Thông thường không có | Preflight không mang body nghiệp vụ |

Thực tế browser có thể thêm các trường điều khiển kết nối hoặc Fetch Metadata. Không phải chúng đều là headers ứng dụng “xin phép” trong `Access-Control-Request-Headers`.

### Header names, không phải header values

Preflight:

```http
Access-Control-Request-Headers: authorization, content-type
```

**Không truyền**:

```text
authorization: Bearer eyJhbGci...
content-type: application/json
```

trong giá trị của `Access-Control-Request-Headers`. Header này chứa **danh sách tên**, không chứa bearer token hay giá trị JSON content type.

**Request chính mới có thể gửi các giá trị thật**, sau khi browser chấp nhận preflight và các cơ chế mạng/bảo mật khác cho phép.

## 5. `Access-Control-Request-Method`: đọc một method dự kiến

Header:

```http
Access-Control-Request-Method: PUT
```

cho server biết rằng browser muốn gửi **một request chính dùng `PUT`**. Đây không phải lệnh yêu cầu server thực hiện `PUT` ngay.

| Preflight request | Ý nghĩa |
|---|---|
| `OPTIONS` + `Access-Control-Request-Method: PUT` | Muốn gửi `PUT` |
| `OPTIONS` + `Access-Control-Request-Method: PATCH` | Muốn gửi `PATCH` |
| `OPTIONS` + `Access-Control-Request-Method: DELETE` | Muốn gửi `DELETE` |
| `OPTIONS` + `Access-Control-Request-Method: POST` | Muốn gửi `POST` có điều kiện khác gây preflight |
| `OPTIONS` + `Access-Control-Request-Method: GET` | Muốn gửi `GET` có header/điều kiện khác gây preflight |

**`GET` và `POST` vẫn có thể cần preflight** dù chúng nằm trong tập CORS-safelisted methods, chẳng hạn vì `Authorization` hoặc `Content-Type: application/json`.

### HTTP method names cần được phân biệt chính xác

HTTP method là một token **phân biệt chữ hoa/chữ thường** theo ngữ nghĩa HTTP. `GET` là method chuẩn; đừng tự chuẩn hóa mọi tên method tùy tiện để cấp quyền cho các methods không nằm trong policy.

Trong hoạt động thực tế, browser gửi method token cụ thể qua `Access-Control-Request-Method`; server so sánh nó với **danh sách methods đã cho phép** theo quy tắc CORS/framework tương ứng.

### Phân biệt với `Access-Control-Allow-Methods`

Request browser:

```http
Access-Control-Request-Method: PATCH
```

Response server:

```http
Access-Control-Allow-Methods: GET, PATCH, OPTIONS
```

Một bên là **method dự kiến**, bên kia là **danh sách methods CORS policy cho phép**. Dấu `OPTIONS` xuất hiện trong allow-list không phải điều kiện chính khiến `PATCH` hợp lệ; điều quan trọng là **method dự kiến `PATCH` được cho phép**.

## 6. `Access-Control-Request-Headers`: danh sách tên headers dự kiến

Ví dụ frontend muốn gửi:

```http
Authorization: Bearer <access-token>
Content-Type: application/json
If-Match: "order-v3"
```

Preflight thường chỉ công bố **tên các headers không safelisted**:

```http
Access-Control-Request-Headers: authorization, content-type, if-match
```

**Không có bearer token, ETag value hoặc JSON body** trong preflight. Điều này cho server quyết định policy của tên trường, không phải kiểm tra giá trị nghiệp vụ.

### Dấu phẩy và chữ hoa/chữ thường

- `Access-Control-Request-Headers` là danh sách **header names**, phân tách bằng dấu phẩy.
- Browser thường phát các tên **chữ thường** và sắp xếp trong biểu diễn header này.
- **Tên HTTP fields không phân biệt hoa/thường** khi đối chiếu: `authorization` và `Authorization` là cùng tên.
- **Không đồng nhất field names với field values**: method `PUT`, content type `application/json`, bearer token và `If-Match` validator có những ý nghĩa riêng.

### Có thể không có `Access-Control-Request-Headers`

Một `DELETE` cross-origin chỉ có các headers thông thường có thể gây preflight **do method**, dù request không có author header không safelisted. Khi đó preflight có thể chỉ cần:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: DELETE

```

**`Access-Control-Request-Headers` không bắt buộc hiện diện trong mọi preflight.** Không viết server logic cho rằng thiếu nó tức là request không hợp lệ.

## 7. Khi nào browser tạo preflight?

Một cross-origin request được gửi ở CORS mode thường cần preflight nếu **method hoặc request headers không thuộc tập CORS-safelisted**, hoặc có điều kiện ép preflight theo Fetch.

### Các methods thường không tự gây preflight

Tập **CORS-safelisted methods** là:

```text
GET
HEAD
POST
```

Các methods **`PUT`, `PATCH` và `DELETE`** không thuộc tập này, nên trong luồng browser CORS thông thường **cần preflight** nếu không tận dụng được preflight cache.

### Các headers thường safelisted, với điều kiện về giá trị

| Header | Giá trị minh họa | Ghi chú |
|---|---|---|
| `Accept` | `application/json` | Giá trị phải đáp ứng giới hạn của Fetch |
| `Accept-Language` | `vi-VN,vi;q=0.9` | Có quy tắc ký tự hợp lệ |
| `Content-Language` | `vi-VN` | Có quy tắc ký tự hợp lệ |
| `Content-Type` | `text/plain;charset=UTF-8` | Chỉ một số MIME essences được safelist |
| `Range` | `bytes=0-499` | Phải là một single-byte-range hợp lệ |

**Tên thuộc tập safelisted chưa đủ**: Fetch còn xét giá trị, cú pháp, các bytes không an toàn và giới hạn độ dài. Một header `Accept` dài hoặc chứa ký tự không phù hợp vẫn có thể kích hoạt preflight.

### Các MIME essences thường được safelist cho `Content-Type`

```text
application/x-www-form-urlencoded
multipart/form-data
text/plain
```

`Content-Type: application/json` **không thuộc ba MIME essences này**, nên `POST` JSON cross-origin thường cần preflight.

### Các custom headers thường gây preflight

| Header | Vì sao đáng chú ý? |
|---|---|
| `Authorization` | Không phải CORS-safelisted request header |
| `X-Requested-With` | Custom header, không safelisted |
| `X-CSRF-Token` | Custom header, không safelisted |
| `X-Request-ID` | Custom header, không safelisted |
| `If-Match` | HTTP conditional request header, không safelisted |
| `If-None-Match` | Không safelisted khi script tự đặt |
| `Content-Type: application/json` | Media type không safelisted |

**Preflight có thể phát sinh dù method là `GET`.** Tập safelisted có nghĩa là thỏa **toàn bộ các điều kiện liên quan**, không chỉ method.

## 8. Bảng quyết định 20 request: preflight có xuất hiện không?

Giả định frontend `https://app.example.test` gọi API `https://api.example.test` trong browser Fetch CORS mode; chưa có preflight cache, không có chính sách browser bổ sung, các headers không ghi ra đều bình thường.

| # | Request chính dự kiến | Preflight thông thường? | Nguyên nhân |
|---|---|---|---|
| 1 | `GET` không custom headers | **Không** | Method và headers safelisted |
| 2 | `HEAD` không custom headers | **Không** | Method safelisted |
| 3 | `GET` + `Accept: application/json` | **Không** | `Accept` với giá trị thông thường |
| 4 | `GET` + `Accept-Language: vi-VN` | **Không** | Header và giá trị phù hợp |
| 5 | `POST` + `URLSearchParams` | **Không** | `application/x-www-form-urlencoded` |
| 6 | `POST` + `FormData` thông thường | **Không** | `multipart/form-data` do browser thiết lập |
| 7 | `POST` + `Content-Type: text/plain` | **Không** | Media type được safelist |
| 8 | `POST` + `Content-Type: application/json` | **Có** | Content-Type không safelisted |
| 9 | `GET` + `Authorization` | **Có** | Header không safelisted |
| 10 | `POST` form + `X-CSRF-Token` | **Có** | Custom header không safelisted |
| 11 | `GET` + `X-Requested-With` | **Có** | Custom header không safelisted |
| 12 | `PUT` + `Content-Type: text/plain` | **Có** | Method không safelisted |
| 13 | `PATCH` + `Content-Type: application/json` | **Có** | Method và Content-Type |
| 14 | `DELETE` không custom header | **Có** | Method không safelisted |
| 15 | `GET` + `Range: bytes=0-499` | **Không** | Single byte range hợp lệ |
| 16 | `GET` + `Range: bytes=0-99,200-299` | **Có** | Multi-range không safelisted |
| 17 | `GET` + `If-None-Match` do JS đặt | **Có** | Conditional header không safelisted |
| 18 | `PUT` + `If-Match` | **Có** | Method và precondition header |
| 19 | `POST` + FormData + upload event listener | **Có thể có** | CORS-preflight flag |
| 20 | `GET` + `credentials: 'include'` không custom header | **Không chỉ vì credentials** | Credentials mode một mình không bắt buộc preflight |

**Không thấy `OPTIONS` không chứng minh request thuộc tập safelisted.** Browser có thể dùng **preflight cache** còn hiệu lực. Và một request không cần preflight **vẫn phải vượt qua CORS check của actual response** nếu JavaScript muốn đọc dữ liệu.

## 9. Ví dụ 1: `PUT` chỉ vì method đã cần preflight

Request ứng dụng:

```js
await fetch('https://api.example.test/v1/products/42', {
  method: 'PUT',
  headers: { 'Content-Type': 'text/plain' },
  body: 'Bút mực xanh'
});
```

Tuy `text/plain` thuộc nhóm media type safelisted, **`PUT` không phải method safelisted**.

Preflight có thể là:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT

```

Server cho phép:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT
Access-Control-Max-Age: 300
Vary: Origin, Access-Control-Request-Method

```

**Không bắt buộc phải có `Access-Control-Request-Headers`** nếu browser không có tên header không safelisted cần xin phép. Trong trường hợp này `PUT` là lý do đủ để hỏi trước.

Khi preflight hợp lệ, browser mới gửi:

```http
PUT /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Content-Type: text/plain

Bút mực xanh
```

Server có thể trả `200`, `204`, `400`, `401`, `403`, `409` hoặc `415` tùy API. **CORS cho phép method không đồng nghĩa endpoint chấp nhận mọi media type, user hoặc body**.

## 10. Ví dụ 2: `GET` với `Authorization` cũng phải hỏi trước

Frontend:

```js
const response = await fetch('https://api.example.test/v1/private/profile', {
  method: 'GET',
  headers: {
    Authorization: 'Bearer <access-token>',
    Accept: 'application/json'
  }
});
```

`GET` được safelist, `Accept: application/json` thường cũng safelisted, nhưng `Authorization` **không**. Browser có thể tạo:

```http
OPTIONS /v1/private/profile HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

Server đáp:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: authorization
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**Bearer token không xuất hiện trong preflight**. Token được gửi trong `GET` thực tế, nơi server kiểm tra chữ ký, thời hạn, scope và quyền.

Nếu token hết hạn, actual response có thể là:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Access-Control-Allow-Origin: https://app.example.test
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Authentication required","status":401}
```

Preflight thành công và authentication thất bại **không mâu thuẫn**: đó là hai quyết định khác nhau.

## 11. Ví dụ 3: `POST` JSON và request headers dự kiến

Frontend:

```js
await fetch('https://api.example.test/v1/orders', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'X-Request-ID': 'req-481'
  },
  body: JSON.stringify({ productId: 42, quantity: 1 })
});
```

`POST` nằm trong danh sách safelisted methods, nhưng `Content-Type: application/json` và `X-Request-ID` không safelisted. Preflight:

```http
OPTIONS /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type, x-request-id

```

Response policy:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: content-type, x-request-id
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Request thực tế:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Content-Type: application/json
X-Request-ID: req-481

{"productId":42,"quantity":1}
```

Actual response có thể là:

```http
HTTP/1.1 201 Created
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Location, X-Request-ID
Location: /v1/orders/481
X-Request-ID: req-481
Content-Type: application/json

{"id":481,"status":"created"}
```

**`Location` trong `201 Created` không có nghĩa redirect**, và **`Access-Control-Expose-Headers` thuộc actual response**, không phải cơ chế xin phép tên request header ở preflight.

## 12. Server quyết định như thế nào từ preflight?

Một mô hình policy rõ ràng:

1. **Xác định route/URL đích** và nhóm API đang được hỏi.
2. **Đọc `Origin`** và so khớp với danh sách **exact origins** được cho phép.
3. **Đọc `Access-Control-Request-Method`** và kiểm tra method đó có được chính sách CORS cho phép với route/origin này không.
4. **Đọc `Access-Control-Request-Headers` nếu có** và kiểm tra những tên headers mà browser muốn dùng.
5. **Xác định chính sách credentials** mà frontend/server cần; nếu có credentialed request, cấu hình ACAO/ACAC phù hợp.
6. **Trả status HTTP 2xx và CORS response headers** khi chấp thuận, hoặc response từ chối phù hợp nếu không.
7. **Không thực hiện thao tác nghiệp vụ tại preflight**; chỉ sau khi request chính đến server mới chạy auth/authorization/validation và logic ứng dụng.

```mermaid
flowchart TD
    A["OPTIONS + Origin + Access-Control-Request-Method"] --> B{"Origin trong allowlist?"}
    B -->|"Không"| X["Không cấp CORS permission"]
    B -->|"Có"| C{"Method dự kiến được policy cho phép?"}
    C -->|"Không"| X
    C -->|"Có"| D{"Tên headers dự kiến được phép?"}
    D -->|"Không"| X
    D -->|"Có"| E["Preflight 2xx + ACAO/ACAM/ACAH thích hợp"]
    E --> F["Browser đánh giá response"]
    F --> G{"Đạt CORS preflight check?"}
    G -->|"Không"| H["Không gửi request chính"]
    G -->|"Có"| I["Gửi request chính"]
    I --> J["Backend xác thực, phân quyền, xử lý"]
    J --> K["Actual response + CORS check"]
```

**Cách server xử lý origin không cho phép không chỉ có một lựa chọn status.** Server có thể không phát CORS permission, hoặc áp dụng chính sách từ chối request riêng. Browser là nơi thực hiện **CORS check**; “CORS error” không phải một HTTP status cố định như `403`.

### Bảng quyết định của server

| `Origin` | Method dự kiến | Headers dự kiến | Quyết định CORS |
|---|---|---|---|
| `https://app.example.test` | `GET` | `authorization` | Cho nếu route cho GET và authorization header |
| `https://app.example.test` | `PUT` | `content-type` | Cho nếu route cho PUT và content-type header |
| `https://app.example.test` | `DELETE` | Không có | Chỉ cho nếu route cho DELETE |
| `https://untrusted.example.org` | `PUT` | `authorization` | Không cấp permission nếu origin không có trong allowlist |
| `https://app.example.test` | `PATCH` | `x-secret-internal` | Không cấp permission nếu header này không cho phép |
| `null` | `GET` | `authorization` | Không tự tin cậy; cần policy riêng cho opaque origins |

**Cho method/header ở CORS không tự cấp quyền trên tài nguyên.** Một user không có quyền vẫn phải bị từ chối tại request chính, kể cả khi policy CORS cho frontend gửi method đó.

## 13. Các headers phản hồi preflight và mục đích

| Response header | Ví dụ | Vai trò |
|---|---|---|
| **`Access-Control-Allow-Origin`** | `https://app.example.test` | Origin được browser cho phép trong CORS check |
| **`Access-Control-Allow-Methods`** | `GET, PUT, PATCH` | Các methods được phép theo CORS policy |
| **`Access-Control-Allow-Headers`** | `authorization, content-type, if-match` | Những **request header names** được phép |
| **`Access-Control-Allow-Credentials`** | `true` | Cho phép credentialed CORS request/response khi điều kiện khác thỏa |
| **`Access-Control-Max-Age`** | `600` | Thời gian gợi ý cache kết quả preflight, đơn vị giây |
| **`Vary`** | `Origin, Access-Control-Request-Method, Access-Control-Request-Headers` | Hướng dẫn HTTP cache khi policy response thay đổi theo request headers |

Một response thành công điển hình:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, PUT
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**`204 No Content` là lựa chọn thường dùng, không phải status thành công duy nhất.** Fetch đánh giá status preflight và CORS headers. Preflight không cần response body; `204` không nên mang content.

### Một số headers không dùng ở vị trí giống nhau

`Access-Control-Expose-Headers` dùng khi cần cho JavaScript đọc **response headers của actual response**, không phải để cho phép **request header names** ở preflight.

`Allow` trong HTTP `405 Method Not Allowed` cũng khác `Access-Control-Allow-Methods`. Học viên cần hiểu **HTTP semantics** và **CORS semantics** là hai lớp kiểm tra.

## 14. `Access-Control-Allow-Methods` khác `Allow` như thế nào?

Browser muốn gửi:

```http
Access-Control-Request-Method: PUT
```

Server cho CORS:

```http
Access-Control-Allow-Methods: GET, PUT, OPTIONS
```

Trong một tình huống khác, target resource thực sự không cho `PUT`:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
Content-Length: 0

```

| Header | Ngữ cảnh | Câu hỏi được trả lời |
|---|---|---|
| `Access-Control-Request-Method` | Browser preflight request | “Tôi muốn gửi **method nào** tiếp theo?” |
| `Access-Control-Allow-Methods` | Server preflight response | “CORS policy cho phép **method nào**?” |
| `Allow` | HTTP response, đặc biệt `405` | “Target resource hỗ trợ **HTTP methods nào**?” |

**Preflight không được dùng thay cho endpoint authorization.** Nếu policy CORS rộng hơn khả năng thực của tài nguyên, actual request có thể được gửi rồi mới trả `405`. Ngược lại, endpoint hỗ trợ `PUT` cũng không có nghĩa frontend bất kỳ được cho đọc response cross-origin.

## 15. `Access-Control-Allow-Headers` và các trường nhạy cảm

Ví dụ browser gửi:

```http
Access-Control-Request-Headers: authorization, content-type, if-match
```

Server có thể cho:

```http
Access-Control-Allow-Headers: Authorization, Content-Type, If-Match
```

Tên fields được so sánh theo quy tắc HTTP, không phân biệt hoa/thường. **Không nên hiểu rằng server đã kiểm tra giá trị bearer token hoặc ETag** trong preflight: chúng chưa được gửi.

### Wildcard và trường `Authorization`

Một số headers `Access-Control-Allow-*` hỗ trợ `*` theo điều kiện của Fetch, nhưng **đừng dựa vào wildcard để cho phép `Authorization`**. `Authorization` là tên header có quy tắc **không được wildcard tự động bao phủ** trong các trường hợp quan trọng; an toàn và rõ ràng nhất là **khai báo `Authorization` cụ thể** khi endpoint thực sự cho phép.

```http
Access-Control-Allow-Headers: Authorization, Content-Type, If-Match
```

Với credentialed requests, các quy tắc wildcard càng có những hạn chế riêng. **Không dùng `Access-Control-Allow-Headers: *` như một cách thay kiểm soát header names và origin đáng tin cậy**.

### Không để client tùy tiện thêm sensitive headers

Việc server cho phép `Authorization` hoặc `X-CSRF-Token` ở CORS preflight **không xác minh giá trị header**. Request chính mới là nơi kiểm tra credential/CSRF token; header do client gửi vẫn là đầu vào không tin cậy cần validation và authorization.

## 16. Preflight không mang body hoặc credential nghiệp vụ như request chính

Với `POST` JSON:

```js
await fetch('https://api.example.test/v1/orders', {
  method: 'POST',
  headers: {
    Authorization: 'Bearer <access-token>',
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({ productId: 42, quantity: 2 })
});
```

Preflight thông thường:

```http
OPTIONS /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type

```

Không gửi **request body JSON**, không gửi **bearer token value**. CORS preflight **thông thường không kèm credentials**, kể cả khi request chính dự kiến dùng cookie/session.

### Khi preflight bị authentication middleware trả `401`

Nếu security filter yêu cầu session cookie cho mọi request `OPTIONS` và trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Content-Length: 0

```

browser có thể từ chối preflight và **không gửi request `POST` hoặc `PUT` thực tế**. Cần tách xử lý **CORS preflight** khỏi xác thực **actual request** theo framework và mô hình API; **không tắt authentication toàn hệ thống** chỉ để làm OPTIONS thành công.

### Ngoại lệ triển khai hiếm gặp

Một số browser đã từng có khác biệt liên quan **TLS client certificates** trên preflight. Không xây dựng cơ chế xác thực cho preflight dựa trên những hành vi không đồng nhất này. Theo mô hình tiêu chuẩn, preflight được thiết kế để xác minh CORS policy **không cần ambient credentials** của request nghiệp vụ.

## 17. Credentials và response `Access-Control-Allow-Credentials`

Frontend gọi API khác origin với cookie/session:

```js
const response = await fetch('https://api.example.test/account/me', {
  credentials: 'include',
  headers: {
    Accept: 'application/json'
  }
});
```

**`credentials: 'include'` tự nó không tạo preflight**. Nếu method và headers được safelist, browser có thể gửi `GET` trực tiếp mà không cần `OPTIONS`. Nhưng để JavaScript đọc một **credentialed CORS response**, server cần trả policy thích hợp:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"id":7,"displayName":"Người dùng"}
```

### Với preflight của credentialed request

Nếu method/header vẫn khiến request chính cần preflight, response preflight cần chính sách phù hợp, bao gồm ACAO cụ thể và `Access-Control-Allow-Credentials: true` trong tình huống credentials mode yêu cầu:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: PUT
Access-Control-Allow-Headers: content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Preflight **không mang cookie/session** theo luồng thông thường, nhưng policy trả lời phải phù hợp với credentials mode của **request chính**.

### Wildcard ACAO không hợp lệ với credentials mode `include`

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Khi browser Fetch dùng `credentials: 'include'`, ACAO `*` **không cho phép JavaScript đọc credentialed response**. Dùng **exact allowed origin** khi API chủ động hỗ trợ credentials.

**Cookie có được gửi hay không còn phụ thuộc `Domain`, `Path`, `Secure`, `SameSite`, expiry và browser privacy/partitioning policy**. ACAO/ACAC hợp lệ không tự bảo đảm cookie hợp lệ hoặc user có quyền.

## 18. Preflight cache: lần sau có thể không thấy `OPTIONS`

Server có thể trả:

```http
Access-Control-Max-Age: 600
```

Browser được phép cache kết quả CORS preflight trong những điều kiện và giới hạn riêng, nên request có thể sử dụng **preflight cache** thay vì gửi `OPTIONS` mới.

```text
Lần 1:
    OPTIONS /v1/products/42  -> 204, policy cho PUT
    PUT /v1/products/42      -> 200

Lần 2 gần đó:
    (Dùng preflight cache hợp lệ nếu browser cho phép)
    PUT /v1/products/42      -> 200
    Không nhất thiết có OPTIONS mới
```

**Không nhìn thấy OPTIONS không đồng nghĩa method/header đã thành safelisted.** Việc sử dụng cache còn phụ thuộc origin, URL, method, request headers, network partition và các điều kiện triển khai của browser; không nên tự đoán key cache chính xác theo một trường duy nhất.

### So sánh các cơ chế cache

| Cơ chế | Lưu/kiểm soát điều gì? |
|---|---|
| `Access-Control-Max-Age` | Kết quả **preflight** của browser |
| `Cache-Control: max-age=60` | Freshness của **HTTP response** |
| `ETag` và `If-None-Match` | Conditional request để revalidate cached representation |
| `Vary: Origin` | Cách HTTP cache lựa chọn response variant theo request `Origin` |

**`Access-Control-Max-Age` không phải TTL của dữ liệu API, bearer token hay quyền sửa tài nguyên.** Browser có thể giới hạn thời gian cache thấp hơn giá trị server gửi.

### Cách kiểm tra khi debug

Một request `PUT` không phát OPTIONS ngay lúc này có thể do cache từ lần trước. Kiểm thử trong browser context mới hoặc cấu hình test phù hợp, đồng thời so sánh headers và URL. **Đừng giả định chỉ bật “Disable cache” ở Network là đã xóa chắc chắn mọi preflight cache**, vì cache preflight khác HTTP cache thông thường.

## 19. `Vary` và cache trung gian khi response preflight thay đổi

Nếu server phản hồi CORS policy **tùy `Origin`**, có thể cần:

```http
Vary: Origin
```

Nếu preflight policy/response còn thay đổi theo requested method và headers, server có thể dùng:

```http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Điều này giúp **HTTP caches trung gian** không vô tình tái sử dụng response CORS biến thể của một origin/request khác. **Browser preflight cache** vẫn là cơ chế riêng; không đánh đồng `Vary` với `Access-Control-Max-Age`.

### Không dùng CORS headers để bảo vệ dữ liệu riêng trong cache

Với response phụ thuộc tài khoản người dùng, cần tuân thủ HTTP cache semantics và cân nhắc `Cache-Control: private` hoặc `no-store`. `Vary: Origin` **không thay authentication hoặc authorization**, và không tự ngăn shared cache phát dữ liệu cá nhân nếu cấu hình sai.

## 20. Preflight thất bại: những loại lỗi thường gặp

| Dấu hiệu | Khả năng | Tác động |
|---|---|---|
| `OPTIONS` trả `401` | Auth filter yêu cầu cookie/token quá sớm | Browser không gửi request chính |
| `OPTIONS` trả `404` | Route/gateway không xử lý preflight | Browser từ chối luồng CORS |
| `OPTIONS` trả `405` | Server không chấp nhận OPTIONS ở route/policy | Request chính không được gửi |
| `OPTIONS` trả `301`/`302` | Redirect preflight hoặc định tuyến không như mong đợi | Có thể gây lỗi/khác biệt browser; nên tránh dựa vào |
| `OPTIONS` trả `204` nhưng thiếu ACAO | Thiếu cho phép origin | Browser không chấp nhận preflight |
| ACAO không khớp `Origin` | Allowlist sai origin/port/scheme | Preflight thất bại |
| ACAM không chứa method dự kiến | Method không được CORS policy cho phép | Request chính không được gửi |
| ACAH thiếu tên request header cần xin phép | Cấu hình headers không đủ | Request chính không được gửi |
| ACAC thiếu/sai với credentials mode phù hợp | Credentialed CORS không được cho phép | Browser từ chối theo CORS |
| `OPTIONS` trả `500`/`502`/`503` | Lỗi ứng dụng, gateway hoặc upstream | Preflight không thành công |

**`204 No Content` một mình không đủ**. Browser còn kiểm tra ACAO/ACAM/ACAH và các điều kiện CORS khác.

### Phân biệt CORS failure với lỗi HTTP của actual request

Nếu preflight thành công, server mới nhận request chính. Request thực tế có thể trả `401 Unauthorized`, `403 Forbidden`, `405 Method Not Allowed`, `409 Conflict`, `412 Precondition Failed`, `422 Unprocessable Content` hoặc `500 Internal Server Error`.

**HTTP error response vẫn có thể được JavaScript đọc khi actual response CORS hợp lệ**. Nếu response lỗi thiếu ACAO, script có thể chỉ thấy network-like CORS error dù server đã trả một status thật.

## 21. CORS preflight không bảo đảm chống CSRF

Một sai lầm nguy hiểm là nghĩ: **“Website bên ngoài không gửi được request gây tác dụng phụ, vì browser phải preflight và preflight của họ sẽ thất bại.”**

Không đúng cho mọi HTTP request:

- Một số **cross-origin `POST` dạng HTML form** thuộc loại có thể được gửi **không cần CORS preflight**.
- Browser có thể **đã gửi request** rồi mới chặn JavaScript đọc response.
- Một server-side client không thực thi SOP/CORS như browser.
- Một subdomain cùng site nhưng khác origin có thể không đáng tin cậy.

### Ví dụ form gửi trực tiếp

```html
<form action="https://account.example.test/settings" method="post">
  <input name="theme" value="changed">
  <button type="submit">Gửi</button>
</form>
```

Nếu endpoint dựa vào session cookie để sửa dữ liệu và thiếu biện pháp bảo vệ thích hợp, request có thể gây side effect trong những điều kiện browser/cookie cho phép — **dù website khởi tạo không được đọc response bằng CORS**.

### Các lớp bảo vệ phía server

| Lớp bảo vệ | Chức năng |
|---|---|
| Authentication | Xác minh session hoặc token |
| Authorization | Kiểm tra user có quyền trên tài nguyên |
| CSRF token / kiểm tra `Origin`/`Referer` phù hợp | Bảo vệ các thao tác có side effects |
| Cookie `SameSite` / `Secure` / `HttpOnly` | Điều khiển một số điều kiện gửi/đọc cookie |
| Fetch Metadata như `Sec-Fetch-Site` | Tín hiệu hỗ trợ về ngữ cảnh site/request |
| CORS preflight | Tiền kiểm policy method và request headers cho browser |
| Actual CORS check | Quyết định script có được đọc response |

**Preflight không thay thế CSRF validation, và CSRF validation không thay authentication hoặc authorization.**

### Không né preflight bằng cách đổi sai `Content-Type`

Nếu server mong đợi `application/json`, không đổi request thành `text/plain` rồi parse JSON trá hình chỉ để bỏ OPTIONS. Cách làm đó làm sai API contract, có thể mở đường cho các request dạng safelisted gây side effect và khiến kiểm soát CSRF khó hơn.

## 22. `Origin` không phải credential, và preflight không phải kênh xin quyền user

Preflight mang:

```http
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type
```

Server dùng những thông tin này để quyết định **CORS policy**, không phải để xác nhận user đã đăng nhập.

**Browser** kiểm soát `Origin` và các trường `Access-Control-Request-*` theo quy tắc Fetch, nhưng **client ngoài browser** như `curl` hoặc Java `HttpClient` có thể tạo HTTP requests tùy ý. Do đó server **không dùng Origin allowlist thay chứng thực user**.

### `Origin: null` và thiếu `Origin`

| Tình huống | Ý nghĩa |
|---|---|
| `Origin: https://app.example.test` | Có serialized origin cụ thể |
| `Origin: null` | Có thể bắt nguồn từ opaque origin; không mặc định trusted |
| Không có `Origin` | Không thể suy chắc same-origin hay không; có thể là client/kiểu request khác |

Nếu server phản hồi:

```http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
```

thì có thể cho những opaque origins khác nhau được serialize thành `null` tiếp cận response nếu điều kiện CORS/credentials khác phù hợp. **Đừng mặc định cho phép `null`** trong một API có dữ liệu riêng.

## 23. Preflight liên quan redirect, reverse proxy và HTTP version thế nào?

### Redirect

Một request ban đầu có thể redirect:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api-v2.example.test/v1/products/42
Content-Length: 0

```

Preflight và actual request có thể gặp redirect hoặc thay đổi origin; cách browser xử lý chịu quy tắc Fetch, lịch sử tương thích và bảo mật. **Không thiết kế API dựa vào việc preflight tự redirect qua nhiều host**; nên để endpoint CORS phù hợp trực tiếp tại URL mà browser gọi khi có thể.

`307`/`308` còn mang ý nghĩa **giữ nguyên method** khi client tự theo redirect, nên với request có body cần xét nguồn đích và thông tin xác thực.

### Reverse proxy không giống redirect

```mermaid
sequenceDiagram
    participant B as Browser http://localhost:5173
    participant F as Frontend proxy :5173
    participant A as Backend :8080
    B->>F: PUT /api/products/42
    Note over B,F: Same-origin đối với browser
    F->>A: Proxy PUT /api/products/42
    A-->>F: HTTP response
    F-->>B: HTTP response
```

Khi browser gọi `/api/products/42` ở chính origin frontend rồi **server-side proxy** chuyển tới backend, hop browser → proxy là **same-origin**; không cần CORS preflight cho hop đó. Nếu server trả `302 Location: http://localhost:8080/api/products/42` khiến browser tự theo sang port khác, request mới lại là **cross-origin**.

### HTTP/2 và HTTP/3

HTTP/1.1 dùng request line:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT

```

Trong HTTP/2/HTTP/3, request target được biểu diễn bằng pseudo-headers:

```text
:method: OPTIONS
:scheme: https
:authority: api.example.test
:path: /v1/products/42
origin: https://app.example.test
access-control-request-method: PUT
access-control-request-headers: authorization, content-type
```

Đây là biểu diễn **logic**, không phải dump HTTP frames. **Ý nghĩa preflight/CORS không thay đổi** giữa HTTP/1.1, HTTP/2 và HTTP/3; vấn đề kết nối, TLS hay QUIC là lớp khác, có thể khiến Fetch thất bại trước khi có HTTP response.

## 24. Java Spring Web MVC: cấu hình policy cho OPTIONS preflight

Giả sử:

```text
Frontend: http://localhost:5173
Java API: http://localhost:8080
```

Hai URL **khác origin vì port khác nhau**. Với một ứng dụng dùng **Spring Web MVC**, có thể định nghĩa chính sách CORS cho API:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class ApiCorsConfig implements WebMvcConfigurer {
    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins("http://localhost:5173")
            .allowedMethods("GET", "POST", "PUT", "PATCH", "DELETE")
            .allowedHeaders("Content-Type", "Authorization", "If-Match")
            .exposedHeaders("ETag", "Retry-After", "X-Request-ID")
            .maxAge(600);
    }
}
```

Chú ý:

- Cấu hình cho **origin đầy đủ**, không phải chỉ `localhost` hoặc domain cha.
- Các methods trong `allowedMethods` là **methods của request chính dự kiến**, không nhất thiết phải thêm `OPTIONS` vào allowlist thì browser mới được hỏi preflight.
- `allowedHeaders` tương ứng với **request header names** được xét ở `Access-Control-Request-Headers`.
- `exposedHeaders` áp dụng cho **response headers JavaScript cần đọc**, không phải headers xin phép khi gửi.
- Ví dụ này **không chủ động bật credentials**; API dùng session cookie cần chính sách riêng và bảo vệ CSRF phù hợp.

**Không chỉ cấu hình CORS vì muốn hết lỗi:** API vẫn phải chấp nhận đúng method/body, kiểm tra token/session, phân quyền và validation.

## 25. Spring Security: xử lý preflight trước authentication phù hợp

Khi có Spring Security, `OPTIONS` có thể đi qua security filter trước controller. Nếu filter đòi cookie/login để xử lý preflight, request có thể bị chặn.

Một cách minh họa sử dụng **Spring Security 6** với `CorsConfigurationSource`:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class ApiCorsPolicy {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.test"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "If-Match"
        ));
        cors.setExposedHeaders(List.of("ETag", "Retry-After"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
```

Trong security filter chain, cần bật tích hợp CORS theo cách phù hợp với phiên bản dự án, ví dụ:

```java
// Trích đoạn minh họa trong cấu hình HttpSecurity:
http.cors(org.springframework.security.config.Customizer.withDefaults());

// Authentication, authorization và CSRF vẫn cấu hình riêng.
// Không vô hiệu hóa CSRF trên toàn hệ thống chỉ để OPTIONS thành công.
```

**Không copy hai cách cấu hình MVC và Security cùng lúc mà không phân tích thứ tự/nguồn policy.** Chọn một nguồn chính sách rõ ràng, test toàn bộ gateway/security/controller và các error responses.

### Kiểm tra thực tế với một route cần bearer token

1. `OPTIONS` chỉ hỏi policy, thường **không có bearer token value**.
2. Server trả `204` cùng ACAO/ACAM/ACAH nếu origin/method/headers được phép.
3. Browser gửi `PUT` với `Authorization`.
4. Security filter kiểm tra token, role, scope và quyền tài nguyên.
5. Controller xử lý request, trả HTTP status thật.
6. Response do filter/controller/gateway phát phải có CORS headers phù hợp nếu frontend cần đọc status/body.

**Preflight pass không đồng nghĩa token hợp lệ hoặc controller đã chạy.**

## 26. JavaScript Fetch: so sánh ba request thực tế

Giả sử frontend chạy ở `https://app.example.test`:

```js
const base = 'https://api.example.test/v1/products';

// A. GET với Accept hợp lệ: thường KHÔNG preflight.
const list = await fetch(base, {
  method: 'GET',
  headers: { Accept: 'application/json' }
});

// B. GET với Authorization: thường CÓ preflight.
const privateList = await fetch(base + '/private', {
  method: 'GET',
  headers: { Authorization: 'Bearer <access-token>' }
});

// C. PATCH JSON + If-Match: thường CÓ preflight.
const edit = await fetch(base + '/42', {
  method: 'PATCH',
  headers: {
    'Content-Type': 'application/json',
    'If-Match': '"product-v7"'
  },
  body: JSON.stringify({ name: 'Bút xanh' })
});

console.log(list.status, privateList.status, edit.status);
```

Các lời gọi có thể throw **trước khi có `Response`**, ví dụ do CORS/network/TLS/CSP. Chỉ chạy các ví dụ có side effect trong môi trường kiểm thử được phép.

### Xử lý HTTP status khác lỗi không đọc được response

```js
async function readProduct(url) {
  let response;
  try {
    response = await fetch(url, {
      headers: { Accept: 'application/json' }
    });
  } catch (error) {
    return {
      kind: 'no_readable_response',
      possibleCauses: ['CORS', 'network', 'TLS', 'CSP', 'mixed content', 'abort'],
      detail: String(error)
    };
  }

  if (!response.ok) {
    return { kind: 'http_error', status: response.status };
  }
  return { kind: 'success', data: await response.json() };
}
```

**`fetch()` không tự reject vì HTTP `401`/`403`/`500`** khi browser đã cho script đọc response. Ngược lại, CORS failure thường biểu hiện như network error ở API JavaScript, **không có mã HTTP “CORS status” riêng**.

## 27. Dùng `curl` mô phỏng OPTIONS mà không nhầm là browser

Các host `example.test` là **địa chỉ minh họa**; khi thực hành, thay bằng môi trường được phép và kiểm tra tính an toàn trước khi gửi request có tác dụng phụ.

### Preflight cho `PUT` + JSON + token

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/v1/products/42
```

Response mong đợi trong ví dụ:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

### Preflight khi chỉ method `DELETE` gây tiền kiểm

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: DELETE' \
  https://api.example.test/v1/products/42
```

Không có `Access-Control-Request-Headers` trong ví dụ vì không có application headers không safelisted cần liệt kê.

### Preflight cho `GET` + bearer token

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: GET' \
  -H 'Access-Control-Request-Headers: authorization' \
  https://api.example.test/v1/private/profile
```

**Curl không thực thi CORS như browser.** Nó chỉ mô phỏng HTTP request/response; việc curl in được JSON khi thiếu ACAO **không chứng minh JavaScript trong browser cũng đọc được**.

### Java `HttpClient` là client HTTP, không phải browser

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class PreflightDiagnosticClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/v1/products/42"))
            .method("OPTIONS", HttpRequest.BodyPublishers.noBody())
            .header("Origin", "https://app.example.test")
            .header("Access-Control-Request-Method", "PUT")
            .header("Access-Control-Request-Headers", "authorization, content-type")
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
        System.out.println(response.statusCode());
        System.out.println(response.headers().map());
    }
}
```

Đây là **mô phỏng thủ công**, không phải browser tự gửi preflight. Java client có thể gửi `OPTIONS` bất cứ lúc nào theo code, không tự động kiểm tra CORS policy theo cách Fetch browser và vẫn cần TLS/network hoạt động.

## 28. DevTools: xác định lý do OPTIONS xuất hiện

Mở **Network** và **Console** trong browser. Kiểm tra request `OPTIONS` và request chính **cùng URL/route liên quan**, sau đó đọc từng trường:

| Dấu hiệu trong DevTools | Câu hỏi cần trả lời |
|---|---|
| **Page origin** | `window.location.origin` của trang hiện tại là gì? |
| **Request URL** | URL đích sau resolve/redirect thuộc origin nào? |
| **Request method của OPTIONS** | Đây là preflight hay OPTIONS do ứng dụng gọi? |
| **`Origin`** | Browser gửi source origin nào? Có `null` không? |
| **`Access-Control-Request-Method`** | Method chính dự kiến là gì? |
| **`Access-Control-Request-Headers`** | Những tên request headers nào được xin phép? |
| **`Access-Control-Allow-Origin`** | Có khớp đúng source origin không? |
| **`Access-Control-Allow-Methods`** | Có bao gồm method dự kiến không? |
| **`Access-Control-Allow-Headers`** | Có đủ tên headers dự kiến không? |
| **`Access-Control-Allow-Credentials`** | Có phù hợp credentials mode không? |
| **Preflight status** | HTTP 2xx và các CORS checks có thành công không? |
| **Actual request** | Đã xuất hiện sau OPTIONS hay chưa? |
| **Actual response** | Có ACAO phù hợp để JS đọc status/body không? |
| **Cache** | `Access-Control-Max-Age`/preflight cache có ảnh hưởng không? |
| **Các lỗi khác** | Có TLS, DNS, CSP `connect-src`, mixed content, gateway timeout không? |

### Kịch bản A — `OPTIONS` thành công, `PUT` vẫn `403`

Đây có thể là **authorization failure của request chính**, không phải lỗi CORS preflight. Nếu response `403` có ACAO thích hợp, frontend có thể đọc status và thông báo quyền.

### Kịch bản B — `OPTIONS` bị `401` và `PUT` không xuất hiện

Khả năng cao là auth filter/gateway đã chặn preflight. Xem thứ tự middleware và policy CORS; không gửi token trong `Access-Control-Request-Headers`.

### Kịch bản C — `OPTIONS` trả `204` nhưng frontend vẫn báo CORS

Kiểm tra ACAO có trùng `Origin`, ACAM có chứa method, ACAH có đủ header names, ACAC phù hợp credentials mode; hoặc actual response thiếu ACAO.

### Kịch bản D — Có `PUT` nhưng không thấy `OPTIONS`

Có thể browser tái sử dụng **preflight cache**. Không kết luận `PUT` đột nhiên thành safelisted.

### Kịch bản E — `GET` cũng có `OPTIONS`

Hãy xem `Authorization`, `If-None-Match`, custom `X-*` headers, `Range` giá trị không safelisted, streaming hoặc những điều kiện browser khác.

### Kịch bản F — Không có HTTP response đọc được

Lỗi Fetch có thể bắt nguồn từ DNS/TLS, CSP, mixed content, abort hoặc kết nối, chứ không chỉ CORS. Không tự quy đổi JavaScript `TypeError` thành HTTP `408` hoặc `504` khi chưa có status thật.

## 29. Những ngộ nhận cần tránh

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Mọi `OPTIONS` đều là CORS preflight.” | OPTIONS còn là method HTTP bình thường; xem `Origin` và `Access-Control-Request-Method`. |
| “Method của preflight là PUT vì có ACRM: PUT.” | Request hiện tại là **OPTIONS**; PUT là request chính **dự kiến**. |
| “`Access-Control-Request-Headers` chứa bearer token.” | Nó chỉ chứa **tên header**, không chứa giá trị. |
| “Preflight gửi body JSON để server validate.” | Preflight không mang body nghiệp vụ; request chính mới gửi. |
| “`Access-Control-Request-Headers` phải xuất hiện trong mọi preflight.” | Có thể vắng mặt nếu chỉ method gây preflight. |
| “GET không bao giờ preflight.” | GET có `Authorization`/custom headers vẫn có thể cần. |
| “POST luôn preflight.” | POST với safelisted headers/media type có thể không cần. |
| “`Content-Type: application/json` là safelisted.” | Không; ba MIME essences thông dụng là form-urlencoded, multipart, text/plain. |
| “`Accept: application/json` và `Content-Type: application/json` giống nhau.” | `Accept` mô tả response mong muốn; `Content-Type` mô tả request body. |
| “`Access-Control-Allow-Methods` phải luôn chứa OPTIONS.” | Quan trọng là **method dự kiến** được policy cho phép; OPTIONS trong danh sách không phải luôn bắt buộc. |
| “`Access-Control-Allow-Methods` cấp quyền PUT trên resource.” | Không; auth/quyền/ngữ nghĩa resource được kiểm tra ở request chính. |
| “`Access-Control-Allow-Headers` chứa giá trị token/ETag.” | Nó liệt kê **tên** được phép, không kiểm tra giá trị. |
| “Wildcard ACAH luôn cho phép Authorization.” | `Authorization` có quy tắc riêng, nên khai báo tường minh. |
| “`204` một mình chứng minh preflight thành công.” | CORS còn xét ACAO/ACAM/ACAH và các điều kiện khác. |
| “Preflight thành công nghĩa là cập nhật DB thành công.” | Request chính còn chưa được gửi tại thời điểm preflight hoàn tất. |
| “Preflight phải có cookie để auth.” | Preflight thông thường không kèm credentials, request chính mới cần auth. |
| “`credentials: include` tự bắt browser preflight.” | Credentials mode một mình không làm request phải preflight. |
| “ACAO `*` hợp lệ với `credentials: include`.” | Browser không cho đọc credentialed CORS response có wildcard ACAO. |
| “Không thấy OPTIONS nghĩa là request safelisted.” | Có thể dùng preflight cache. |
| “`Access-Control-Max-Age` là TTL cho JSON.” | Nó dùng cho preflight cache, không phải HTTP representation cache. |
| “CORS preflight chống mọi CSRF.” | Form hoặc một số requests có thể được gửi không preflight; cần CSRF policy riêng. |
| “Header Origin là credential không thể giả.” | Client ngoài browser có thể tự tạo request và header. |
| “`Origin: null` là localhost đáng tin.” | Có thể là opaque origin; không tự tin cậy. |
| “CORS error luôn là HTTP `403`.” | CORS check của browser không có status HTTP riêng cố định. |
| “`curl -X OPTIONS` chứng minh browser sẽ preflight.” | Curl chỉ mô phỏng request, không quyết định hành vi Fetch browser. |
| “HTTP/2 và HTTP/3 không có preflight.” | CORS hoạt động độc lập với framing của HTTP version. |

## 30. Bài tập tình huống và đáp án

**Tình huống 1 — Nhận diện preflight.** Network có `OPTIONS` tới `/v1/products/42` với `Origin` và `Access-Control-Request-Method: PUT`. Có nghĩa `PUT` đã chạy chưa?

**Đáp án:** **Chưa thể kết luận.** Đó là preflight xin phép method `PUT`. Chỉ sau khi preflight đạt, browser mới gửi request PUT thực tế.

**Tình huống 2 — Header names.** Preflight có `Access-Control-Request-Headers: authorization, content-type`. Bearer token nằm ở đâu?

**Đáp án:** **Không có trong preflight**. Header đó chỉ liệt kê tên; token có thể được gửi ở request chính.

**Tình huống 3 — Không có ACRH.** Browser preflight cho `DELETE` nhưng không thấy `Access-Control-Request-Headers`. Có phải browser gửi sai?

**Đáp án:** **Không.** DELETE tự gây preflight vì method không safelisted; không nhất thiết có request headers cần liệt kê.

**Tình huống 4 — GET + Authorization.** Tại sao GET cross-origin vẫn có OPTIONS?

**Đáp án:** `Authorization` không thuộc tập request headers safelisted, nên có thể kích hoạt preflight.

**Tình huống 5 — POST JSON.** `POST` được safelist về method; vậy tại sao `Content-Type: application/json` lại gây OPTIONS?

**Đáp án:** Media type JSON không thuộc ba MIME essences safelisted. Method safelisted **chưa đủ**.

**Tình huống 6 — POST form.** `POST` với body `URLSearchParams` và không custom headers có thường cần preflight không?

**Đáp án:** **Thông thường không**, vì method và content type có thể safelisted; actual response vẫn cần CORS hợp lệ để đọc.

**Tình huống 7 — ACRM GET.** Preflight chứa `Access-Control-Request-Method: GET`. Đây có phải yêu cầu browser gửi OPTIONS để đọc danh sách methods không?

**Đáp án:** **Không.** Nó có nghĩa request chính dự kiến dùng GET; lý do preflight thường nằm ở headers hoặc điều kiện khác.

**Tình huống 8 — Method không được cho phép.** Browser muốn PATCH nhưng ACAM chỉ có `GET, POST`. Request PATCH chính có gửi không?

**Đáp án:** **Không** theo luồng preflight bị từ chối; browser không chấp nhận method dự kiến.

**Tình huống 9 — Header thiếu.** Browser yêu cầu `authorization, if-match` nhưng ACAH chỉ có `content-type, authorization`. Đủ chưa?

**Đáp án:** **Chưa**, vì `if-match` cần được policy cho phép phù hợp.

**Tình huống 10 — Phân biệt tên và giá trị.** Preflight có `if-match` trong ACRH. Server đã kiểm tra validator `"v7"` chưa?

**Đáp án:** **Chưa** qua preflight; giá trị thật được gửi ở actual request và server mới áp dụng HTTP preconditions.

**Tình huống 11 — ACAO sai origin.** Request từ `https://app.example.test` nhưng preflight response trả ACAO `https://example.test`. Có đủ không?

**Đáp án:** **Không** chỉ vì cùng domain cha. ACAO phải phù hợp origin được gửi.

**Tình huống 12 — Status `204` thiếu ACAO.** OPTIONS trả 204, không có ACAO. Browser có thể gửi PUT không?

**Đáp án:** **Không** theo CORS preflight check thông thường, vì thiếu chính sách cho phép origin.

**Tình huống 13 — Không cần OPTIONS trong ACAM?** Browser muốn PUT, response có `Access-Control-Allow-Methods: PUT`. Có nhất thiết phải liệt kê thêm OPTIONS?

**Đáp án:** **Không nhất thiết.** Preflight cần method dự kiến được cho phép; OPTIONS là method của thao tác hỏi trước.

**Tình huống 14 — ACAM ≠ Allow.** CORS preflight cho PUT, nhưng actual response trả `405 Allow: GET, HEAD`. Có mâu thuẫn với HTTP không?

**Đáp án:** **Không bắt buộc là mâu thuẫn giao thức.** CORS permission và methods target resource hiện chấp nhận là hai phép kiểm tra khác nhau; nên cấu hình policy nhất quán.

**Tình huống 15 — Cookie trên preflight.** API yêu cầu session cookie ngay trên OPTIONS, browser không gửi. Hệ quả?

**Đáp án:** Preflight có thể bị chặn, actual request không được gửi. Cần xử lý CORS trước/riêng với auth theo framework.

**Tình huống 16 — Credentialed CORS.** Frontend dùng `credentials: 'include'`, ACAO `*`. Browser có cho đọc response không?

**Đáp án:** **Không.** Với credentials mode include, ACAO wildcard không hợp lệ.

**Tình huống 17 — Preflight 204 rồi 403.** OPTIONS pass, actual PUT trả 403. Nguyên nhân CORS?

**Đáp án:** Không nhất thiết; `403` có thể do **authorization**. Cần actual response ACAO phù hợp nếu frontend muốn đọc lỗi.

**Tình huống 18 — OPTIONS 401.** Network có OPTIONS 401 nhưng không có PUT. Nên sửa ở đâu?

**Đáp án:** Kiểm tra policy/gateway/security filter xử lý preflight; không vô hiệu hóa toàn bộ authentication.

**Tình huống 19 — Preflight cache.** PUT lần đầu có OPTIONS, lần sau không. PUT đã trở thành method safelisted?

**Đáp án:** **Không.** Browser có thể đã cache kết quả preflight.

**Tình huống 20 — Max-Age.** `Access-Control-Max-Age: 600` có nghĩa bearer token còn hạn 10 phút?

**Đáp án:** **Không.** Nó chỉ gợi ý cache preflight trong 600 giây, chịu giới hạn browser.

**Tình huống 21 — Vary.** API trả ACAO khác nhau theo Origin mà cache dùng chung bỏ qua Origin. Rủi ro?

**Đáp án:** Có thể dùng nhầm biến thể CORS response. Cần xem `Vary: Origin` và HTTP cache policy.

**Tình huống 22 — Cross-site POST form.** Một HTML form có thể gửi POST mà không qua preflight. Vì sao CORS không đủ để chống CSRF?

**Đáp án:** Browser có thể gửi request gây side effect nhưng chặn đọc response. Cần CSRF controls và auth/authorization.

**Tình huống 23 — `Origin: null`.** Server có nên mặc định trả `Access-Control-Allow-Origin: null` cho mọi request?

**Đáp án:** **Không.** Nhiều opaque origins khác nhau serialize thành null; phải có policy tin cậy rất cụ thể.

**Tình huống 24 — Curl.** Curl mô phỏng OPTIONS thành công. Có khẳng định browser tự gửi OPTIONS trong mọi trường hợp không?

**Đáp án:** **Không.** Browser quyết định preflight theo Fetch; curl chỉ gửi thủ công.

**Tình huống 25 — GET không có OPTIONS, Fetch lỗi.** Browser thấy HTTP 200 nhưng frontend nhận TypeError. Một nguyên nhân?

**Đáp án:** Actual response không có ACAO hợp lệ, khiến CORS check chặn JavaScript đọc response.

**Tình huống 26 — Redirect.** Preflight nhận 302 tới host khác. Có nên phụ thuộc cơ chế này để API hoạt động mọi browser?

**Đáp án:** **Không nên.** Redirect trong preflight có quy tắc tương thích/Fetch riêng, dễ gây lỗi; ưu tiên endpoint xử lý CORS trực tiếp.

**Tình huống 27 — HTTP/2.** Request preflight có pseudo-header `:method: OPTIONS` và `access-control-request-method: PATCH`. Method của request hiện tại là gì?

**Đáp án:** **OPTIONS**. PATCH là method request chính dự kiến; HTTP/2 không đổi ngữ nghĩa này.

**Tình huống 28 — Request header case.** Browser gửi `access-control-request-headers: authorization`, server cho `Access-Control-Allow-Headers: Authorization`. Có khác nhau chỉ vì chữ hoa không?

**Đáp án:** **Không.** HTTP header names được so sánh case-insensitive.

**Tình huống 29 — Range.** GET với `Range: bytes=0-499` có nhất thiết preflight không?

**Đáp án:** **Không nhất thiết**; một single-byte-range hợp lệ có thể CORS-safelisted nếu các điều kiện khác phù hợp.

**Tình huống 30 — Kết nối hỏng.** Fetch lỗi do TLS handshake thất bại. Có thể kết luận OPTIONS đã nhận `504` không?

**Đáp án:** **Không.** Khi không có HTTP response, không tự gán HTTP status; cần phân tích network/TLS và DevTools.

## 31. Checklist thực hành trước khi sửa lỗi preflight

1. **Xác định origin của trang và API.** Scheme, host, port đầy đủ; same-site không tự miễn CORS.
2. **Phân biệt OPTIONS preflight với OPTIONS bình thường.** Xem `Origin` và `Access-Control-Request-Method`.
3. **Đọc method dự kiến từ ACRM**, không từ method OPTIONS của preflight.
4. **Đọc tên headers từ ACRH**, không suy rằng giá trị token/Content-Type/ETag đã được gửi.
5. **Nhớ ACRH có thể vắng mặt** nếu chỉ method hoặc điều kiện khác gây preflight.
6. **Xem lý do preflight:** PUT/PATCH/DELETE, Authorization, JSON Content-Type, custom headers, Range bất thường, upload listeners hoặc streaming.
7. **Kiểm tra ACAO** có cho đúng origin, không chỉ cùng domain cha.
8. **Kiểm tra ACAM** cho đúng method dự kiến; đừng nhầm với `Allow` của `405`.
9. **Kiểm tra ACAH** cho đầy đủ request header names và xử lý `Authorization` tường minh.
10. **Kiểm tra status preflight 2xx**, nhưng không xem `204` một mình là đủ.
11. **Với credentials**, xem ACAO origin cụ thể, ACAC và cookie policies; wildcard ACAO không hợp lệ với credentials mode include.
12. **Đừng yêu cầu session cookie/token trong preflight thông thường.** Request chính vẫn phải qua auth/authorization/CSRF.
13. **Nếu OPTIONS thành công nhưng request chính lỗi**, xem HTTP status và API contract.
14. **Actual response cũng phải có CORS headers phù hợp**, kể cả response `401`/`403`/`422`/`500` từ gateway/security layer.
15. **Nếu không thấy OPTIONS**, cân nhắc preflight cache thay vì tuyên bố method/header đã safelisted.
16. **Xem `Access-Control-Max-Age` và `Vary`**, nhưng phân biệt với HTTP representation cache.
17. **Không dùng `no-cors` hoặc đổi sai Content-Type để né preflight** và mong vẫn đọc được JSON.
18. **Không coi preflight là biện pháp chống mọi CSRF**; giữ CSRF controls và auth/authorization.
19. **Kiểm tra redirect chain, reverse proxy và HTTP version** khi lỗi chỉ xuất hiện trong một môi trường.
20. **Dùng DevTools để quan sát browser**, curl/Java để kiểm tra headers, không đồng nhất hai loại client.
21. **Không suy HTTP status từ lỗi Fetch/network** khi JavaScript chưa nhận được `Response`.
22. **Quy định một nơi chịu trách nhiệm CORS** trong gateway/Spring Security/MVC, tránh headers mâu thuẫn hoặc bỏ sót error paths.

**Kết luận:** CORS preflight là **một request `OPTIONS` hỏi trước**, mang `Origin`, **`Access-Control-Request-Method`** và, khi cần, **`Access-Control-Request-Headers`**. Browser dùng response **`Access-Control-Allow-Origin`**, **`Access-Control-Allow-Methods`**, **`Access-Control-Allow-Headers`** cùng điều kiện credentials/cache khác để quyết định có gửi **request chính** hay không. **Preflight không mang body hay giá trị token của nghiệp vụ, không chứng minh request chính sẽ thành công và không thay thế bảo mật server.** Đọc đúng sự khác biệt giữa **method hiện tại OPTIONS**, **method dự kiến PUT/POST/GET** và **tên headers dự kiến** sẽ giúp gỡ lỗi client–server chính xác, an toàn và nhất quán trên HTTP/1.1, HTTP/2 và HTTP/3.

### Tài liệu tham khảo

- [WHATWG Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): CORS check, preflight và các Access-Control headers.
- [WHATWG Fetch Standard — CORS preflight fetch](https://fetch.spec.whatwg.org/#cors-preflight-fetch): thuật toán gửi OPTIONS và xét preflight response.
- [WHATWG Fetch Standard — CORS-safelisted request-header](https://fetch.spec.whatwg.org/#cors-safelisted-request-header): những headers/giá trị không cần tiền kiểm trong điều kiện phù hợp.
- [WHATWG Fetch Standard — CORS preflight cache](https://fetch.spec.whatwg.org/#cors-preflight-cache): cách browser có thể tái sử dụng kết quả preflight.
- [WHATWG URL Standard — Origin](https://url.spec.whatwg.org/#origin): scheme, host, port và serialized origin.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): OPTIONS, Allow, status codes, content và conditional requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Vary` và HTTP cache semantics.
- [MDN — CORS preflight request](https://developer.mozilla.org/en-US/docs/Glossary/Preflight_request): giải thích OPTIONS/Origin/Access-Control-Request-*.
- [MDN — Access-Control-Request-Method](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Request-Method): phương thức dự kiến.
- [MDN — Access-Control-Request-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Request-Headers): danh sách tên request headers dự kiến.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): preflight, credentials và gỡ lỗi.
- [Spring Security — CORS Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): xử lý CORS với security filter chain trong Java.
