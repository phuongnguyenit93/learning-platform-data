# Access-Control-Allow-Origin, Allow-Methods và Allow-Headers

Một trang ở `https://app.example.test` muốn gửi `PUT` đến API `https://api.example.test/v1/products/42` với JSON và bearer token. Browser có thể gửi một request `OPTIONS` để hỏi trước, rồi mới gửi `PUT`. Trên đường đi, ba response headers CORS đóng vai trò khác nhau:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT, DELETE
Access-Control-Allow-Headers: Authorization, Content-Type
```

**`Access-Control-Allow-Origin` (ACAO)** trả lời **origin nào được phép đọc HTTP response theo CORS**. **`Access-Control-Allow-Methods` (ACAM)** trả lời **những methods nào được CORS policy chấp nhận trong preflight**. **`Access-Control-Allow-Headers` (ACAH)** trả lời **những tên request headers nào được preflight cho phép**. Cả ba **không phải credential, không phân quyền người dùng** và không thay thế việc backend kiểm tra method, body hay tài nguyên.

Bài học thuộc chương **Nguồn gốc và CORS** của mô-đun **HTTP request–response fundamentals**. Ta sẽ phân tích trọn vẹn URL, method, request/response headers, body, status code, cache, redirect và đường đi browser–gateway–Java API để hiểu đúng bộ ba này, không nhầm với authentication, CSRF hay lỗi kết nối.

> **Ghi nhớ:** **ACAO dùng trong cả response preflight và response thực tế khi CORS áp dụng**. **ACAM và ACAH chủ yếu phục vụ kiểm tra preflight `OPTIONS`**. Browser thực thi chính sách; việc một header có mặt không tự chứng minh request nghiệp vụ sẽ thành công.

## 1. Khởi đầu từ origin, không phải tên miền cha

Với các URL HTTP(S) thông thường:

> **Origin = (scheme, host, port hiệu dụng)**.

| Trang khởi tạo | URL API | Cross-origin? | Lý do |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/b` | Không | Khác path không tạo origin mới |
| `https://app.example.test` | `https://app.example.test:443/api` | Không | HTTPS có default port 443 |
| `http://app.example.test` | `http://app.example.test:80/api` | Không | HTTP có default port 80 |
| `https://app.example.test` | `http://app.example.test` | **Có** | Khác scheme |
| `https://app.example.test` | `https://api.example.test` | **Có** | Khác hostname |
| `https://app.example.test` | `https://app.example.test:8443` | **Có** | Khác port |
| `http://localhost:5173` | `http://localhost:8080` | **Có** | Khác port dù cùng máy |
| `http://localhost:8080` | `http://127.0.0.1:8080` | **Có** | Khác hostname dù đều loopback |

Path `/v1/products`, query `?sort=new` và fragment `#details` **không thuộc origin**. Fragment không được gửi trong HTTP request-target.

### Kiểm tra bằng URL parser

```js
const page = new URL('https://APP.example.test:443/dashboard');
const api = new URL('https://api.example.test/v1/products');
const same = new URL('https://app.example.test/orders');

console.log(page.origin);                 // https://app.example.test
console.log(api.origin);                  // https://api.example.test
console.log(page.origin === api.origin);  // false
console.log(page.origin === same.origin); // true
```

Browser chuẩn hóa hostname và default port. **Cùng registrable domain, cùng công ty hay cùng site không mặc nhiên là cùng origin.** Ví dụ `https://app.example.test` và `https://api.example.test` có thể *same-site* nhưng vẫn *cross-origin*. Một cross-origin Fetch ở CORS mode phải tuân thủ quy tắc CORS dù cùng site.

## 2. Ba header trả lời ba câu hỏi khác nhau

| Header **trong response** | Câu hỏi nó giải quyết | Thường xuất hiện ở đâu? |
|---|---|---|
| **`Access-Control-Allow-Origin`** | “Origin khởi tạo có được browser cho đọc response này không?” | Actual CORS response và preflight response |
| **`Access-Control-Allow-Methods`** | “Method mà browser dự kiến gửi có được CORS policy cho phép không?” | Chủ yếu preflight response |
| **`Access-Control-Allow-Headers`** | “Những request header **names** dự kiến có được policy cho phép không?” | Chủ yếu preflight response |

Ba response headers này tương ứng với thông tin browser đưa vào **preflight request**:

| Header **trong request** | Cung cấp thông tin gì? |
|---|---|
| **`Origin`** | Serialized origin của ngữ cảnh khởi tạo, ví dụ `https://app.example.test` |
| **`Access-Control-Request-Method`** | Method của **request chính dự kiến**, ví dụ `PUT` |
| **`Access-Control-Request-Headers`** | Tên headers **dự kiến** không safelisted, ví dụ `authorization, content-type` |

**Không tráo chiều request/response.** Browser gửi `Access-Control-Request-Method`; server trả `Access-Control-Allow-Methods`. Browser gửi `Origin`; server trả `Access-Control-Allow-Origin`.

```mermaid
flowchart LR
    B["Browser ở app.example.test"] -->| "OPTIONS: Origin + Request-Method + Request-Headers" | S["API ở api.example.test"]
    S -->| "204: Allow-Origin + Allow-Methods + Allow-Headers" | B
    B -->| "PUT + JSON + Authorization" | S
    S -->| "HTTP status/body + Allow-Origin" | B
```

Đây là luồng **preflight thành công**. Request chính vẫn cần authentication, authorization, validation và có thể bị backend từ chối dù preflight đã đạt.

## 3. ACAO: cú pháp và chính xác điều nó cho phép

Một CORS response có thể chứa:

```http
Access-Control-Allow-Origin: https://app.example.test
```

Giá trị này là **một serialized origin**. Với response được phép chia sẻ công khai trong điều kiện thích hợp, server có thể dùng:

```http
Access-Control-Allow-Origin: *
```

Hoặc trong trường hợp đặc biệt liên quan opaque origins, có thể xuất hiện:

```http
Access-Control-Allow-Origin: null
```

**Không dùng `null` như một origin đáng tin cậy theo mặc định**; nhiều ngữ cảnh opaque khác nhau, chẳng hạn `data:` documents hoặc iframe sandboxed, có thể cùng serialize thành `null`.

### ACAO không phải URL có path

```http
# ĐÚNG: serialized origin.
Access-Control-Allow-Origin: https://app.example.test
```

```http
# SAI: không phải serialized origin đúng của trang.
Access-Control-Allow-Origin: https://app.example.test/dashboard
```

ACAO không cấu hình whitelist theo `/dashboard` hoặc query string. Nếu chỉ muốn cấp quyền cho một số **API endpoints**, server phải kiểm soát **route/path** ở chính sách backend, còn header ACAO vẫn biểu thị origin, không phải URL đầy đủ.

### Không đặt dấu phẩy giữa nhiều origins

```http
# SAI: không phải danh sách ACAO hợp lệ cho browser lựa chọn.
Access-Control-Allow-Origin: https://app.example.test, https://admin.example.test
```

Nếu API muốn cho phép hai origins, nó cần kiểm tra request `Origin` với **allowlist**, rồi chỉ trả **một giá trị origin tương ứng** với request được phép. Không phát hai ACAO fields xung đột hoặc một ACAO chứa danh sách origins; điều này có thể làm browser từ chối.

### ACAO không cấp quyền DOM cross-origin

ACAO có thể cho JavaScript ở `app.example.test` **đọc HTTP response** của `api.example.test` qua Fetch, nhưng **không** cho script đó tự đọc `iframe.contentWindow.document` của một iframe cross-origin hoặc `localStorage` của origin khác. SOP còn bao gồm các ranh giới Web APIs khác ngoài CORS.

## 4. ACAO dùng trên actual response, kể cả khi không preflight

Frontend:

```js
const response = await fetch('https://api.example.test/v1/products', {
  method: 'GET',
  headers: { Accept: 'application/json' }
});
console.log(response.status);
console.log(await response.json());
```

Một `GET` đơn giản như vậy **thường không cần preflight**. Browser có thể gửi request trực tiếp:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: application/json

```

Server cho đọc:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json
Cache-Control: public, max-age=60

{"items":[{"id":42,"name":"Bút mực"}]}
```

**Không cần `Access-Control-Allow-Methods` và `Access-Control-Allow-Headers` trên actual response trong trường hợp này**, vì chúng không phải điều kiện đọc body cho một GET không preflight. ACAO mới là header CORS cốt lõi, cùng những điều kiện khác như credentials mode.

### Server trả 200 nhưng ACAO thiếu

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[{"id":42,"name":"Bút mực"}]}
```

Server đã trả **HTTP 200 OK**. Tuy nhiên, browser không cho JavaScript ở origin khác **đọc response** trong CORS mode nếu ACAO/điều kiện CORS không đạt. `fetch()` có thể reject như một lỗi mạng ở giao diện script; **đây không phải HTTP 403 do server trả**.

## 5. ACAO phải khớp đúng origin của request

Giả sử browser gửi:

```http
Origin: https://app.example.test
```

Khi trả ACAO cụ thể, server cần cho đúng origin:

| Giá trị ACAO | Kết quả cho request trên khi không có ràng buộc khác |
|---|---|
| `https://app.example.test` | **Khớp** |
| `https://api.example.test` | **Không khớp** |
| `https://example.test` | **Không khớp**, dù cùng domain cha |
| `http://app.example.test` | **Không khớp** do scheme |
| `https://app.example.test:8443` | **Không khớp** do port |
| `https://app.example.test/dashboard` | **Không hợp lệ như serialized origin cần khớp** |
| `https://app.example.test, https://admin.example.test` | **Không hợp lệ** như danh sách ACAO |
| `*` | Có thể hợp lệ nếu credentials mode và các điều kiện khác cho phép |
| `null` | **Không khớp** với origin HTTPS cụ thể này |

Server không được chỉ so hostname, chỉ so domain cha hoặc suy tin cậy dựa trên cùng DNS zone. Khi sử dụng allowlist, hãy xác định **scheme + host + port hiệu dụng** của origin cần hỗ trợ.

### Những port cần chú ý

`https://app.example.test` và `https://app.example.test:443` có cùng origin sau chuẩn hóa. Nhưng `https://app.example.test:8443` khác origin. Khi cấu hình production, đừng tự ghép chuỗi thủ công mà chưa hiểu URL normalization và các trường hợp IPv6/IDN.

## 6. Chọn giữa ACAO cụ thể và wildcard

| API/use case | ACAO gợi ý | Lưu ý |
|---|---|---|
| Dữ liệu công khai thật sự, không cần credentials | Có thể dùng `*` | Vẫn phải kiểm soát methods/quota và loại dữ liệu |
| Dữ liệu người dùng theo session cookie | Exact allowed origin | Thường cần ACAC `true` và cookie/CSRF policy |
| API của hai frontend đã biết | Trả đúng một trong hai exact origins | Kiểm tra request `Origin` theo allowlist, cân nhắc `Vary: Origin` |
| Frontend local `http://localhost:5173` | Exact origin local trong môi trường dev | Không vô tình mở local origin trong production |
| Opaque origins `Origin: null` | Không cho phép mặc định | Chỉ mở với thiết kế bảo mật riêng nếu thật sự cần |
| Không có `Origin` | Không suy đó là same-origin | Xử lý request theo auth, endpoint và chính sách client khác |

### CORS allowlist không phải authentication

Một client ngoài browser có thể gửi:

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  https://api.example.test/account
```

`curl` có thể giả lập `Origin` và đọc HTTP response dù server không phát ACAO. **`Origin` không phải mật khẩu hay bằng chứng request đến từ ứng dụng tin cậy.** Server cần authentication/authorization độc lập.

### Lỗi phản chiếu tùy ý

Pseudo-code **không nên dùng**:

```js
// NGUY HIỂM với dữ liệu riêng:
response.setHeader('Access-Control-Allow-Origin', request.headers.origin);
response.setHeader('Access-Control-Allow-Credentials', 'true');
```

Nếu phản chiếu mọi `Origin` và cho credentials, một website không mong muốn có thể được browser cho đọc response mang session trong những điều kiện phù hợp. Hãy **allowlist đúng origins** trước khi phát ACAO.

## 7. ACAO wildcard và credentials: giới hạn bắt buộc

Frontend có thể gọi:

```js
const response = await fetch('https://api.example.test/account/me', {
  credentials: 'include',
  headers: { Accept: 'application/json' }
});
```

Nếu server trả:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

thì browser **không cho JavaScript đọc credentialed CORS response**. Với **credentials mode `include`**, ACAO không được là `*`; phải dùng **origin cụ thể** phù hợp và ACAC `true` khi cần:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"id":7,"displayName":"Người dùng"}
```

**`credentials: 'include'` không bảo đảm cookie chắc chắn được gửi**. Cookie còn phải thỏa `Domain`, `Path`, `Secure`, `SameSite`, expiry, browser privacy policy và các cơ chế partitioning.

### Credentials mode và wildcard là hai việc khác với “cookie có gửi không”

| Client | Response ACAO | Browser đọc được nếu các điều kiện khác hợp lệ? |
|---|---|---|
| Fetch `credentials: 'omit'` | `*` | **Có thể** |
| Fetch `credentials: 'same-origin'` trong request cross-origin | `*` | **Có thể** theo quy tắc CORS cho non-include mode |
| Fetch `credentials: 'include'` | `*` | **Không** |
| Fetch `credentials: 'include'` | Origin cụ thể + ACAC `true` | **Có thể** |
| Fetch `credentials: 'include'` | Origin cụ thể nhưng thiếu ACAC `true` | **Không** |

Chính **credentials mode** ảnh hưởng CORS wildcard check, ngay cả khi một cookie cụ thể bị browser chặn và không xuất hiện trên mạng.

## 8. Preflight: nơi ACAM và ACAH thực sự phát huy tác dụng

Frontend muốn sửa sản phẩm:

```js
await fetch('https://api.example.test/v1/products/42', {
  method: 'PUT',
  headers: {
    'Content-Type': 'application/json',
    Authorization: 'Bearer <access-token>'
  },
  body: JSON.stringify({ name: 'Bút xanh' })
});
```

`PUT` không phải CORS-safelisted method, và `Authorization`/`Content-Type: application/json` không safelisted. Browser có thể gửi **OPTIONS preflight**:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

API đáp lại:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, PUT
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Browser kiểm tra **origin**, **method dự kiến** và **tên headers dự kiến**. Nếu đạt, nó mới gửi `PUT` thực tế. Response `PUT` **vẫn cần ACAO phù hợp** nếu JavaScript muốn đọc.

```mermaid
sequenceDiagram
    participant JS as JavaScript
    participant B as Browser
    participant A as API
    JS->>B: fetch PUT JSON + Authorization
    B->>A: OPTIONS + Origin + Request-Method + Request-Headers
    A-->>B: 204 + ACAO + ACAM + ACAH
    alt Tiền kiểm đạt
        B->>A: PUT + JSON + Authorization
        A-->>B: HTTP 200/4xx/5xx + ACAO
        B-->>JS: Response nếu actual CORS check đạt
    else Tiền kiểm không đạt
        B-->>JS: CORS/network-like error
        Note over B,A: Không gửi PUT chính
    end
```

### Lưu ý về status `204`

`204 No Content` thường dùng vì preflight không cần response body. Một **status HTTP thành công 2xx phù hợp** khác cũng có thể dùng nếu các yêu cầu Fetch/CORS còn lại được đáp ứng. **`204` một mình không đủ**: thiếu ACAO, ACAM hoặc ACAH cần thiết vẫn có thể làm preflight thất bại.

## 9. ACAM: cho phép HTTP method dự kiến, không phải method hiện tại

Request preflight:

```http
OPTIONS /v1/products/42 HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
```

Response:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PATCH, DELETE
```

**Method của preflight là `OPTIONS`**, nhưng **method dự kiến là `PATCH`**. Browser dùng `Access-Control-Request-Method` để kiểm tra danh sách ở ACAM.

### Bảng các methods

| Method dự kiến | CORS-safelisted method? | Khi nào thường cần preflight? |
|---|---|---|
| **`GET`** | Có | Nếu custom/request headers không safelisted hoặc có điều kiện khác |
| **`HEAD`** | Có | Nếu request headers/điều kiện khác gây preflight |
| **`POST`** | Có | Nếu dùng `Content-Type: application/json` hoặc header không safelisted |
| **`PUT`** | Không | Cross-origin CORS request thông thường cần preflight |
| **`PATCH`** | Không | Cross-origin CORS request thông thường cần preflight |
| **`DELETE`** | Không | Cross-origin CORS request thông thường cần preflight |

**Đừng nói “GET không bao giờ preflight” hoặc “POST luôn preflight”.** Xác định method **và** request headers/giá trị của chúng cùng những điều kiện Fetch khác.

### Có bắt buộc ghi `OPTIONS` trong ACAM?

**Không bắt buộc liệt kê `OPTIONS` chỉ vì preflight dùng OPTIONS.** Điều browser cần kiểm tra là **method của request chính dự kiến**, ví dụ `PUT` hoặc `PATCH`.

```http
Access-Control-Allow-Methods: GET, PUT
```

Header này có thể đủ cho preflight của `PUT` về mặt method. Server vẫn phải **tiếp nhận và xử lý `OPTIONS`** ở routing/middleware, nhưng đây là hai vấn đề khác nhau.

## 10. ACAM khác HTTP `Allow` và khác authorization

Không nhầm:

```http
Access-Control-Allow-Methods: GET, POST, PUT
```

với response:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
Content-Length: 0

```

| Header | Mục đích |
|---|---|
| `Access-Control-Request-Method` | Browser hỏi **method dự kiến** |
| `Access-Control-Allow-Methods` | Server khai báo **methods theo CORS policy** |
| `Allow` | HTTP cho biết **methods hiện được target resource hỗ trợ**, đặc biệt với `405` |

ACAM **không** xác thực user, không bảo đảm route tồn tại và không cấp quyền thực hiện nghiệp vụ. Preflight `PUT` có thể thành công nhưng request `PUT` thật vẫn trả `401` vì chưa đăng nhập, `403` vì thiếu quyền, `405` do target resource không hỗ trợ method, `409` do xung đột, `412` do ETag precondition hoặc `415` do media type.

### Không mở ACAM như một danh sách “quyền user”

Các role khác nhau có thể đều đến từ cùng frontend origin. Server không thể dựa vào `Access-Control-Allow-Methods: DELETE` để kết luận người dùng đang gọi có role được phép xóa. **Authorization phải kiểm tra ở actual request**, trên danh tính và tài nguyên cụ thể.

## 11. ACAM wildcard `*`: xem credentials mode

Theo Fetch, ký tự `*` có thể mang nghĩa wildcard trong ACAM **khi credentials mode không phải `include`**, với các điều kiện khác thỏa:

```http
Access-Control-Allow-Methods: *
```

Khi credentials mode là `include`, **đừng trông chờ `*` thay cho danh sách methods rõ ràng**; nó không được diễn giải là wildcard ở trường hợp đó. Ví dụ cho request cookie/session nên khai báo cụ thể:

```http
Access-Control-Allow-Methods: GET, POST, PUT
```

Ngay cả khi wildcard hợp lệ về cú pháp CORS, **API cũng không buộc phải xử lý mọi method**. CORS method allowlist nên phản ánh những gì frontend thật sự cần; route và authorization ở server vẫn quyết định requests chính.

### Method names không phải header names

HTTP method tokens có ngữ nghĩa phân biệt hoa/thường; `PUT` và `put` không nên được coi là hai cách viết tùy ý của cùng method trong một policy bảo mật. Ngược lại, **HTTP field names** như `authorization` và `Authorization` so sánh không phân biệt hoa/thường.

## 12. ACAH: cho phép tên request headers dự kiến

Frontend muốn gửi:

```http
Authorization: Bearer <access-token>
Content-Type: application/json
If-Match: "product-v7"
```

Preflight thông báo **tên các headers không safelisted**:

```http
Access-Control-Request-Headers: authorization, content-type, if-match
```

Server trả:

```http
Access-Control-Allow-Headers: Authorization, Content-Type, If-Match
```

Những điều cần phân biệt:

- `Access-Control-Request-Headers` là **request header** do browser tạo.
- `Access-Control-Allow-Headers` là **response header** do server tạo.
- Hai bên nói về **header names**, không nói về **header values**.
- Tên headers so sánh **case-insensitive**.
- Việc cho phép tên `authorization` **không chứng minh token hợp lệ**.
- Việc cho phép tên `if-match` **không chứng minh ETag khớp**.

### Vì sao token không có trong preflight?

```http
Access-Control-Request-Headers: authorization
```

không mang giá trị `Bearer <access-token>`. Browser chỉ hỏi server có **cho phép dùng tên header** đó trong request chính không. Giá trị token sẽ được gửi trong **actual request**, nơi backend xác thực và phân quyền.

## 13. Những headers thường khiến browser cần ACAH

| Request header do ứng dụng thiết lập | Thường CORS-safelisted? | Cần xem trong ACAH khi preflight? |
|---|---|---|
| `Accept: application/json` | Có thể có, nếu giá trị hợp lệ | Thường không |
| `Accept-Language: vi-VN` | Có thể có, nếu giá trị hợp lệ | Thường không |
| `Content-Language: vi-VN` | Có thể có, nếu giá trị hợp lệ | Thường không |
| `Content-Type: text/plain` | Có thể có, nếu giá trị hợp lệ | Thường không |
| `Content-Type: application/x-www-form-urlencoded` | Có thể có | Thường không |
| `Content-Type: multipart/form-data` | Có thể có, khi giá trị đúng | Thường không |
| `Content-Type: application/json` | **Không** | **Có: content-type** |
| `Authorization: Bearer ...` | **Không** | **Có: authorization** |
| `X-Requested-With: XMLHttpRequest` | **Không** | **Có: x-requested-with** |
| `X-CSRF-Token: ...` | **Không** | **Có: x-csrf-token** |
| `X-Trace-Id: ...` | **Không** | **Có: x-trace-id** |
| `If-Match: "v7"` | **Không** | **Có: if-match** |
| `If-None-Match: "v7"` do script thiết lập | **Không** | **Có: if-none-match** |
| `Range: bytes=0-499` | Có thể có: single byte range | Thường không |
| `Range: bytes=0-99,200-299` | **Không** theo single-range rule | **Có: range** |

**Tên safelisted không có nghĩa mọi giá trị đều safelisted.** Fetch còn kiểm tra cú pháp, các bytes không an toàn và giới hạn độ dài. Ví dụ `Accept` có giá trị quá dài/không hợp lệ vẫn có thể làm request cần preflight.

### `Content-Type` thường bị hiểu sai nhất

Đối với CORS-safelisted request headers, những MIME essences thường được chấp nhận cho `Content-Type` là:

```text
application/x-www-form-urlencoded
multipart/form-data
text/plain
```

`application/json` không thuộc danh sách này. **`Accept: application/json`** mô tả kiểu response mong muốn và có thể safelisted; **`Content-Type: application/json`** mô tả request body và thường kích hoạt preflight.

## 14. ACAH wildcard `*` và ngoại lệ `Authorization`

ACAH có quy tắc wildcard trong một số điều kiện, nhưng **`Authorization` là trường hợp không được wildcard tự động bao phủ**. Nên khai báo tường minh:

```http
Access-Control-Allow-Headers: Authorization, Content-Type, If-Match
```

Đối với credentialed CORS requests, `*` cũng **không được hiểu là wildcard header names** theo cách đơn giản. Vì thế tránh:

```http
Access-Control-Allow-Headers: *
```

nếu API cần `Authorization` hoặc dùng credentials mode `include` và kỳ vọng browser cho phép tất cả headers.

**Quy tắc thực dụng:** Với API xác thực hoặc cập nhật tài nguyên, **dùng allowlist tên headers cụ thể** như `Authorization`, `Content-Type`, `If-Match`, `X-CSRF-Token` nếu nghiệp vụ thực sự yêu cầu. Điều này giúp contract minh bạch và dễ bảo trì.

### Có cần ACAH nếu không có tên header cần xin phép?

Ví dụ một cross-origin `DELETE` không custom headers:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: DELETE

```

Preflight vẫn cần do **method DELETE không safelisted**, nhưng có thể **không có `Access-Control-Request-Headers`**. Khi không có header names cần xin phép, **ACAH không nhất thiết phải xuất hiện**. Server vẫn phải cho phép method dự kiến trong ACAM và origin trong ACAO.

## 15. Các header bổ trợ không thể bỏ qua khi dùng bộ ba này

Ba header của bài học là trọng tâm, nhưng một CORS response có thể còn cần:

| Header | Vai trò |
|---|---|
| **`Access-Control-Allow-Credentials`** | Cho phép credentialed CORS response trong điều kiện phù hợp |
| **`Access-Control-Max-Age`** | Cho browser cache kết quả preflight, tính bằng giây, trong giới hạn browser |
| **`Access-Control-Expose-Headers`** | Cho JavaScript đọc một số response headers không nằm trong tập safelisted |
| **`Vary: Origin`** | HTTP cache xét `Origin` khi response phụ thuộc Origin |
| **`Vary: Access-Control-Request-Method, Access-Control-Request-Headers`** | Cân nhắc nếu preflight response thay đổi theo method/headers dự kiến |

### ACAC khi browser dùng `credentials: 'include'`

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
```

Chỉ phát chính sách credentials khi API thực sự thiết kế cho việc đó. CORS không xác thực cookie; browser còn áp dụng cookie policy và server vẫn phải kiểm tra session/CSRF.

### Expose-Headers khác Allow-Headers

```http
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Expose-Headers: ETag, Retry-After
```

- **Allow-Headers:** cho phép **request headers** mà browser dự kiến gửi.
- **Expose-Headers:** cho phép JavaScript đọc **response headers** nhất định.

Không dùng `Access-Control-Allow-Headers: ETag` để kỳ vọng `response.headers.get('ETag')` đọc được response ETag. Trường hợp đó cần `Access-Control-Expose-Headers: ETag` trên response.

## 16. Preflight response và actual response không giống nhau

Một lần cập nhật có thể gồm **hai HTTP exchanges**:

### Exchange A — OPTIONS preflight

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

### Exchange B — PUT thực tế

```http
PUT /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"name":"Bút mực xanh"}
```

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

{"id":42,"name":"Bút mực xanh"}
```

Ở **exchange A**, server trả lời **policy**. Ở **exchange B**, backend thực hiện nghiệp vụ và trả **status/content thật**. Browser kiểm tra CORS ở các bước thích hợp; ACAO trên OPTIONS **không thay** ACAO trên actual response.

### Trường hợp OPTIONS đạt nhưng PUT vẫn `403`

Backend có thể trả:

```http
HTTP/1.1 403 Forbidden
Access-Control-Allow-Origin: https://app.example.test
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Access denied","status":403}
```

CORS vẫn có thể **thành công**, cho phép frontend đọc status `403`. Nguyên nhân ở đây là **authorization**, không phải CORS. **Đừng sửa `403` bằng cách mở ACAO/ACAM/ACAH**.

## 17. Các trường hợp ACAM/ACAH bị thiếu hoặc không khớp

### Case A — Thiếu method

Browser hỏi:

```http
Access-Control-Request-Method: DELETE
```

Server trả:

```http
Access-Control-Allow-Methods: GET, POST
```

**`DELETE` không được CORS policy cho phép**; browser không gửi actual DELETE theo luồng preflight thất bại.

### Case B — Thiếu request header name

Browser hỏi:

```http
Access-Control-Request-Headers: authorization, if-match
```

Server trả:

```http
Access-Control-Allow-Headers: authorization, content-type
```

**`if-match` không được cho phép**, nên preflight thất bại. Không sửa bằng cách loại bỏ `If-Match` khỏi API nếu precondition là một phần hợp đồng chống cập nhật ghi đè; hãy cấu hình chính sách đúng cho endpoint.

### Case C — Chỉ sai chữ hoa trong field name

Browser hỏi `authorization`, response cho `Authorization`. Đây **không phải** lỗi riêng vì HTTP header names không phân biệt chữ hoa/thường.

### Case D — Không có ACAH nhưng chỉ method gây preflight

Browser hỏi `DELETE`, không có `Access-Control-Request-Headers`. ACAH có thể không cần, vì không có unsafelisted header names phải xin phép. **Đừng coi mọi response preflight không có ACAH là sai.**

### Case E — Preflight có method safelisted nhưng header không safelisted

Browser hỏi `GET` với `authorization`. Khi preflight phát sinh vì header, điều quan trọng là **ACAO và ACAH cho phép header đó**. Theo thuật toán Fetch, với một **CORS-safelisted method** như GET, việc ACAM không liệt kê method không nhất thiết tự gây lỗi như với PUT/DELETE; tuy vậy **cấu hình ACAM tường minh theo route giúp chính sách dễ hiểu và nhất quán**.

## 18. Ưu tiên danh sách chính xác thay vì phản chiếu tùy ý

Pseudo-code minh họa một CORS policy:

```js
const allowedOrigins = new Set([
  'https://app.example.test',
  'https://admin.example.test'
]);
const allowedMethods = new Set(['GET', 'POST', 'PUT']);
const allowedHeaders = new Set([
  'authorization', 'content-type', 'if-match'
]);

function isPreflightAllowed(origin, method, requestHeaders) {
  if (!allowedOrigins.has(origin)) return false;
  if (!allowedMethods.has(method)) return false;
  return requestHeaders.every(name =>
    allowedHeaders.has(name.toLowerCase())
  );
}
```

Đây là **pseudo-code hướng dẫn**, không phải CORS middleware hoàn chỉnh: production còn phải parse/canonicalize Origin và field names an toàn, xử lý missing/null Origin, credentials, OPTIONS response, cache Vary, lỗi gateway, HTTP header constraints và security policy.

### Phản chiếu `Access-Control-Request-Headers` có luôn an toàn?

Không nên tự động phát:

```js
// KHÔNG nên dùng như chính sách không kiểm tra.
res.setHeader(
  'Access-Control-Allow-Headers',
  req.headers['access-control-request-headers']
);
```

nếu không kiểm tra những tên request headers thực sự được phép. **Phản chiếu tùy ý** có thể làm chính sách rộng hơn thiết kế, đặc biệt khi kết hợp origin allowlist quá rộng và credentials. ACAM cũng nên dựa vào các methods endpoint có chủ ý hỗ trợ.

## 19. Preflight không gửi bearer token value và thường không gửi cookie

Khi JavaScript định gửi:

```js
await fetch('https://api.example.test/v1/orders', {
  method: 'POST',
  credentials: 'include',
  headers: {
    'Content-Type': 'application/json',
    Authorization: 'Bearer <access-token>'
  },
  body: JSON.stringify({ productId: 42, quantity: 1 })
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

**Preflight không mang JSON body, không mang giá trị bearer token và thông thường không mang cookie/credentials**, dù actual request có thể dùng chúng. Server phải trả lời **CORS policy**, không yêu cầu credential nghiệp vụ ngay từ OPTIONS.

Nếu middleware đòi session cookie trên OPTIONS và trả `401` trước khi CORS xử lý, browser có thể từ chối preflight và **không gửi POST chính**. Cần cấu hình CORS trước/đúng chỗ trong gateway và security filter; **không bỏ authentication của request chính** để giải quyết.

### Preflight credentials policy vẫn cần phù hợp actual request

Trong trường hợp `credentials: 'include'` với preflight, dù OPTIONS không mang cookie theo mô hình thông thường, response preflight vẫn cần ACAO cụ thể và ACAC `true` khi quy tắc CORS yêu cầu:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600

```

Backend tiếp tục kiểm tra auth/CSRF/authorization trên **POST thực tế**, không trên danh sách headers của preflight.

## 20. `Access-Control-Max-Age` và `Vary`: hai loại cache khác nhau

Server có thể phát:

```http
Access-Control-Max-Age: 600
```

Điều này cho browser biết có thể **cache kết quả CORS preflight** trong khoảng thời gian được hỗ trợ/giới hạn, không phải cache JSON trong 600 giây.

### Browser preflight cache

```text
Lần đầu:
  OPTIONS /v1/products/42 -> 204 + ACAO/ACAM/ACAH
  PUT /v1/products/42     -> 200

Lần tiếp theo gần đó:
  Browser có thể dùng preflight cache
  PUT /v1/products/42     -> 200
  Có thể không thấy OPTIONS mới
```

**Không thấy OPTIONS không chứng minh PUT được miễn preflight.** Cache preflight có cơ chế/khóa riêng theo Fetch và có thể bị giới hạn bởi browser.

### HTTP response cache và `Vary`

Nếu server thay ACAO theo request `Origin`:

```http
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
```

`Vary: Origin` giúp HTTP cache nhận diện response có thể phụ thuộc `Origin`. Với preflight response thay đổi theo method/headers dự kiến, có thể cân nhắc:

```http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

**`Access-Control-Max-Age` không tương đương `Cache-Control: max-age=600`**. `Vary` dùng trong HTTP caching; preflight cache của browser là cơ chế riêng.

### Bảo vệ cache đối với dữ liệu riêng

Đừng xem `Vary: Origin` là cơ chế phân quyền. Response phụ thuộc session/token phải tuân thủ quy tắc cache riêng, thường cần `Cache-Control: private` hoặc `no-store` theo yêu cầu. ACAO chỉ kiểm soát quyền đọc response trong browser CORS mode, không thể sửa lỗi backend trả nhầm tài khoản hay shared cache làm lộ dữ liệu.

## 21. Header nào cần `Access-Control-Expose-Headers`?

Những response headers như `Cache-Control`, `Content-Language`, `Content-Length`, `Content-Type`, `Expires`, `Last-Modified` và `Pragma` thường thuộc tập **CORS-safelisted response-header names**.

Nếu JavaScript cần đọc `ETag`, `Retry-After`, `Content-Range` hoặc `X-Request-ID`, server có thể expose:

```http
HTTP/1.1 206 Partial Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Content-Range, ETag, X-Request-ID
Content-Range: bytes 0-499/2000
ETag: "file-v7"
X-Request-ID: req-481
Content-Type: application/octet-stream
Content-Length: 500

[500 byte nhị phân — minh họa]
```

Browser Fetch:

```js
const response = await fetch('https://api.example.test/files/report.bin', {
  headers: { Range: 'bytes=0-499' }
});
console.log(response.status);                    // 206 nếu CORS hợp lệ
console.log(response.headers.get('Content-Range')); // Đọc được nếu exposed
```

**`Access-Control-Allow-Headers: Content-Range` không thay `Access-Control-Expose-Headers`**. Một header là request permission, header kia là response visibility.

**`Set-Cookie` không thể được JavaScript đọc qua Fetch chỉ vì thêm Expose-Headers**: đó là forbidden response-header name. Cookie được xử lý theo credentials mode và cookie policies của browser.

## 22. Lỗi và HTTP status: preflight thành công không phải HTTP 200 của API

| Quan sát | Ý nghĩa có thể xảy ra |
|---|---|
| `OPTIONS 204` + ACAO/ACAM/ACAH hợp lệ | Browser có thể gửi actual request |
| `OPTIONS 204` nhưng ACAO không khớp | Preflight thất bại dù HTTP status thành công |
| `OPTIONS 401` | Authentication filter có thể chặn preflight |
| `OPTIONS 404` / `405` | Gateway/route chưa xử lý preflight đúng |
| `OPTIONS 500` / `503` | Backend/gateway lỗi trong bước preflight |
| `PUT 401` sau OPTIONS pass | Actual authentication thất bại |
| `PUT 403` sau OPTIONS pass | Actual authorization thất bại |
| `PUT 409` / `412` | Actual resource state/preconditions không thỏa |
| `PUT 415` | Actual request media type không được chấp nhận |
| `PUT 200` nhưng thiếu ACAO | Browser có thể không cho JavaScript đọc response |

**Browser không có “HTTP status CORS error” cố định.** CORS failure thường biểu hiện như lỗi mạng trong giao diện Fetch; server có thể đã trả `200`, `401` hoặc `500` mà JS không có `Response` để đọc.

### Response lỗi vẫn có thể cần ACAO

```http
HTTP/1.1 422 Unprocessable Content
Access-Control-Allow-Origin: https://app.example.test
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Validation failed","status":422}
```

Nếu frontend thuộc origin được phép cần đọc và hiển thị lỗi validation, **error responses từ controller, security filter và gateway** cần được xử lý CORS nhất quán. Điều này không có nghĩa trả stack trace hoặc thông tin nhạy cảm ra ngoài.

## 23. CORS không thay authentication, authorization và CSRF

Các mức kiểm tra khác nhau:

| Cơ chế | Câu hỏi |
|---|---|
| **CORS ACAO** | “Browser ở origin nào được đọc response?” |
| **CORS ACAM/ACAH** | “Browser được thực hiện request chính với method/header names nào sau preflight?” |
| **Authentication** | “Người gọi là ai, credential có hợp lệ không?” |
| **Authorization** | “Người đó được đọc/sửa/xóa tài nguyên này không?” |
| **CSRF protection** | “Một website khác có đang kích hoạt thao tác qua ambient credentials trái ý người dùng không?” |
| **HTTP validation/concurrency** | “Body, media type, ETag, trạng thái tài nguyên có hợp lệ không?” |

### CORS không ngăn mọi cross-origin write

Một HTML form có thể gửi `POST` cross-origin trong những điều kiện browser/cookie cho phép:

```html
<form action="https://account.example.test/settings" method="post">
  <input name="theme" value="changed">
  <button type="submit">Gửi</button>
</form>
```

Browser có thể **cho gửi request mà không cần preflight**, rồi giới hạn quyền đọc response. Nếu server dựa vào session cookie và thiếu CSRF controls, side effect có thể xảy ra. **Thiếu ACAO không phải biện pháp chống CSRF đầy đủ.**

### Các biện pháp phối hợp

API nên sử dụng authentication, authorization, CSRF token hoặc kiểm tra `Origin`/`Referer` khi phù hợp, cookie `SameSite`/`Secure`/`HttpOnly`, Fetch Metadata như `Sec-Fetch-Site` và validation theo rủi ro. Không coi `Origin` là credential không thể giả mạo vì `curl`/Java client có thể tự tạo header đó.

**Cho phép `Authorization` trong ACAH không có nghĩa bearer token đã được xác minh.** Token thực sự được gửi ở actual request mới cần được kiểm tra.

## 24. Java Spring MVC: cấu hình ACAO, ACAM, ACAH tập trung

Giả sử:

```text
Frontend dev: http://localhost:5173
Java API dev: http://localhost:8080

=> Cross-origin do khác port.
```

Với ứng dụng **Spring Web MVC**, cấu hình tập trung minh họa:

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
            .allowedHeaders("Authorization", "Content-Type", "If-Match")
            .exposedHeaders("ETag", "Retry-After", "X-Request-ID")
            .maxAge(600);
    }
}
```

Ánh xạ với ba header:

- `allowedOrigins` quy định nguồn cấp **ACAO** khi request origin phù hợp.
- `allowedMethods` quy định các methods CORS được cho phép qua **ACAM**.
- `allowedHeaders` quy định tên request headers được cho phép qua **ACAH**.
- `exposedHeaders` tạo chính sách **Access-Control-Expose-Headers**, không thay ACAH.
- `maxAge` tương ứng cache preflight qua **Access-Control-Max-Age**.

Ví dụ chỉ dành cho tình huống frontend tại `:5173`; không tự bật credentialed CORS. **Nếu API dùng cookie/session và `credentials: 'include'`**, cần allow credentials với exact origin, cookie policies và CSRF controls riêng.

### Có phải ACAM cần liệt kê OPTIONS trong Spring?

Không cần thêm `OPTIONS` vào danh sách **methods của request chính** chỉ vì browser dùng OPTIONS để preflight, nếu framework xử lý CORS preflight đúng. Tuy nhiên security filter/gateway phải tiếp nhận request OPTIONS, không chặn trước bộ xử lý CORS.

## 25. Spring Security và gateway: thứ tự xử lý quyết định thành công

Trong ứng dụng Java, request có thể đi qua:

```text
Browser
   |
CDN / reverse proxy / API gateway
   |
Spring Security filter chain
   |
Spring MVC handler / controller
   |
Database / downstream services
```

Nếu security filter trả `401` cho OPTIONS trước khi bộ xử lý CORS đánh giá, preflight có thể thất bại. Nếu gateway trả `502` hoặc `504` mà không kèm ACAO, JavaScript có thể chỉ thấy CORS error thay vì HTTP status lỗi thực tế.

### Một cách cấu hình policy ở Spring Security 6

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class ApiSecurityCorsConfig {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration policy = new CorsConfiguration();
        policy.setAllowedOrigins(List.of(
            "https://app.example.test",
            "https://admin.example.test"
        ));
        policy.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "DELETE"
        ));
        policy.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "If-Match"
        ));
        policy.setExposedHeaders(List.of("ETag", "Retry-After"));
        policy.setAllowCredentials(true);
        policy.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", policy);
        return source;
    }
}
```

Trong `SecurityFilterChain`, tích hợp bộ xử lý CORS theo phiên bản/dự án:

```java
// Trích đoạn minh họa trong SecurityFilterChain:
http.cors(org.springframework.security.config.Customizer.withDefaults());

// Authentication, authorization và CSRF vẫn phải được cấu hình riêng.
// Không vô hiệu hóa bảo vệ nghiệp vụ chỉ để OPTIONS thành công.
```

Đây là **phương án thay thế/ngữ cảnh khác** với cấu hình MVC ở mục trước; không copy cả hai vào production rồi để nhiều nơi phát headers CORS mâu thuẫn. Xác định **một nguồn chính sách rõ ràng** xuyên gateway, security và controller; test response thực tế ở từng nhánh lỗi.

## 26. JavaScript Fetch: phân biệt ba loại response

### Request đơn giản không preflight

```js
const publicData = await fetch('https://api.example.test/v1/products', {
  method: 'GET',
  headers: { Accept: 'application/json' }
});
console.log(publicData.status);
```

Nếu server cho phép origin, **ACAO** là header thiết yếu để đọc. Không đòi ACAM/ACAH chỉ vì client muốn nhận JSON.

### Request JSON cần preflight

```js
const edit = await fetch('https://api.example.test/v1/products/42', {
  method: 'PUT',
  headers: {
    'Content-Type': 'application/json',
    Authorization: 'Bearer <access-token>'
  },
  body: JSON.stringify({ name: 'Bút xanh' })
});
console.log(edit.status);
```

Nếu preflight được yêu cầu, server cần ACAO/ACAM/ACAH thích hợp; actual response cũng cần ACAO.

### Phân biệt HTTP error và Fetch rejection

```js
async function loadProducts() {
  let response;
  try {
    response = await fetch('https://api.example.test/v1/products');
  } catch (error) {
    return {
      kind: 'no_readable_response',
      possibleCauses: ['CORS', 'network', 'TLS', 'CSP', 'mixed content', 'abort'],
      message: String(error)
    };
  }

  if (response.status === 204) {
    return { kind: 'no_content', status: 204 };
  }
  if (!response.ok) {
    return { kind: 'http_error', status: response.status };
  }
  return { kind: 'success', body: await response.json() };
}
```

`fetch()` **không tự reject chỉ vì `401`/`403`/`500`** khi browser đã cho JS nhận response. Nhưng CORS check thất bại có thể khiến Promise reject **không có `Response` để đọc status**; không tự suy ra lỗi HTTP cụ thể.

### Không dùng `mode: 'no-cors'` để “sửa ACAO”

```js
const response = await fetch('https://api.example.test/v1/private', {
  mode: 'no-cors'
});
console.log(response.type);   // Thường là opaque
console.log(response.status); // 0 với opaque filtered response
```

Opaque response **không cho JavaScript đọc body hoặc HTTP status thật**. `status === 0` không phải status HTTP 0 do API gửi. `no-cors` không cấp quyền vượt SOP/CORS.

## 27. Test bằng `curl`: quan sát ba header trong HTTP thực

Ví dụ bên dưới dùng tên miền minh họa `example.test`. Chỉ chạy với endpoint thử nghiệm mà bạn được phép kiểm tra.

### Xem ACAO trên actual GET

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  -H 'Accept: application/json' \
  https://api.example.test/v1/products
```

Kỳ vọng:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

{"items":[]}
```

### Mô phỏng preflight cho PUT + Authorization + JSON

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/v1/products/42
```

Kỳ vọng:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

### Thử origin không được cấp phép

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://untrusted.example.org' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/v1/products/42
```

Server có thể không phát ACAO thích hợp, hoặc từ chối theo policy riêng. **Không có quy tắc CORS bắt server luôn trả 403**; browser là bên kiểm tra permission.

**Quan trọng:** `curl` không thực thi SOP/CORS như browser. Nó có thể đọc HTTP body kể cả khi browser JavaScript bị CORS chặn. Curl mô phỏng request/response, **không chứng minh browser chắc chắn sẽ preflight hay đọc được response**.

### Java `HttpClient` cũng không phải browser

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class CorsPreflightProbe {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/v1/products/42"))
            .method("OPTIONS", HttpRequest.BodyPublishers.noBody())
            .header("Origin", "https://app.example.test")
            .header("Access-Control-Request-Method", "PUT")
            .header("Access-Control-Request-Headers",
                    "authorization, content-type")
            .build();
        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
        System.out.println(response.statusCode());
        System.out.println(response.headers().map());
    }
}
```

Code này **gửi OPTIONS thủ công**, không phải Java tự kiểm tra browser CORS. Nó hữu ích để quan sát HTTP behavior, nhưng kiểm thử Fetch thật vẫn cần browser.

## 28. DevTools: quy trình gỡ lỗi theo từng header

Trong Network và Console, đọc lần lượt:

| Bước | Cần kiểm tra | Giải thích |
|---|---|---|
| 1 | **Page origin** | `window.location.origin` là gì? |
| 2 | **Request URL** | Sau redirect, scheme/host/port đích là gì? |
| 3 | **Request method** | GET/POST/PUT/DELETE? |
| 4 | **Request `Origin`** | Browser gửi origin nào, có `null` không? |
| 5 | **Preflight OPTIONS** | Có `Access-Control-Request-Method` và `Access-Control-Request-Headers` không? |
| 6 | **Preflight status** | Status 2xx? OPTIONS có bị gateway/auth filter chặn? |
| 7 | **ACAO** | Khớp origin hay wildcard không đúng credentials mode? |
| 8 | **ACAM** | Method dự kiến có được policy cho phép không? |
| 9 | **ACAH** | Header names cần xin phép đã được cho đủ chưa? |
| 10 | **ACAC** | Nếu credentials include, có `true` và ACAO cụ thể không? |
| 11 | **Actual response ACAO** | OPTIONS đạt nhưng PUT/GET response có bị thiếu ACAO không? |
| 12 | **Cache** | Có preflight cache, `Vary` hoặc response do CDN phát? |
| 13 | **Lỗi khác** | DNS/TLS, CSP `connect-src`, mixed content, redirect, timeout? |

### Triệu chứng 1 — `OPTIONS 204` nhưng `PUT` không được gửi

Kiểm tra:

- ACAO có khớp `Origin` không?
- ACAM có cho `PUT` không?
- ACAH có cho `authorization` và `content-type` không?
- Có ACAC phù hợp khi credentials mode là `include` không?

**Status 204 một mình không chứng minh CORS preflight đạt.**

### Triệu chứng 2 — `GET` thành công HTTP nhưng Fetch vẫn lỗi

Kiểm tra ACAO trên **actual response**. GET có thể không preflight; thiếu ACAO khiến browser chặn JS đọc dù API trả 200.

### Triệu chứng 3 — OPTIONS đạt, actual `401`/`403`

Xử lý authentication hoặc authorization của actual request. Nếu response lỗi có ACAO hợp lệ, frontend sẽ đọc được status lỗi. Không mở method/header policy để chữa một lỗi quyền.

### Triệu chứng 4 — `OPTIONS` bị `401` trước controller

Tìm gateway hoặc Spring Security filter đang yêu cầu credential trên preflight. Xử lý CORS đúng thứ tự, giữ auth cho actual request.

### Triệu chứng 5 — `PUT` không có OPTIONS lần này

Có thể browser dùng **preflight cache** từ lần trước, không phải PUT đã biến thành safelisted method.

### Triệu chứng 6 — Fetch reject nhưng không có HTTP response

Cần xem DNS/TLS, CSP, mixed content, HTTP/2 stream hoặc kết nối QUIC, client abort và network failure. **Không tự suy ra HTTP status 408/504 chỉ từ một TypeError**.

## 29. HTTP/1.1, HTTP/2 và HTTP/3 không thay đổi ý nghĩa ba header

Preflight HTTP/1.1:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

Trong HTTP/2 hoặc HTTP/3, các pseudo-headers biểu thị method và request target:

```text
:method: OPTIONS
:scheme: https
:authority: api.example.test
:path: /v1/products/42
origin: https://app.example.test
access-control-request-method: PUT
access-control-request-headers: authorization, content-type
```

Đây là **cách mô tả logic header fields**, không phải wire dump của HTTP/2/3 frames. `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods` và `Access-Control-Allow-Headers` vẫn có cùng ý nghĩa qua các phiên bản HTTP.

**Lỗi kết nối, TLS hoặc stream reset không phải CORS status code**. Khi không có HTTP response, JavaScript không thể lấy một HTTP status hợp lệ từ việc suy đoán.

## 30. Redirect, proxy và chính sách ở nhiều tầng

### Redirect có thể đổi origin

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api-v2.example.test/v1/products/42
Content-Length: 0

```

Nếu browser theo redirect, origin đích có thể khác; CORS/credentials/method/body theo redirect chịu quy tắc Fetch. Không chỉ kiểm tra ACAO ở URL đầu rồi giả định URL cuối cũng cho phép. Khi dùng `307` hoặc `308`, client giữ method khi theo redirect và phải xét rủi ro gửi lại body nhạy cảm.

### Reverse proxy khác redirect

```mermaid
sequenceDiagram
    participant B as Browser localhost:5173
    participant F as Dev reverse proxy :5173
    participant A as Java API :8080
    B->>F: PUT /api/products/42
    Note over B,F: Same-origin với browser
    F->>A: Proxy PUT /api/products/42
    A-->>F: HTTP response
    F-->>B: HTTP response
```

Nếu browser gọi `http://localhost:5173/api/products/42` rồi dev server **proxy ở phía server** đến `:8080`, hop browser → proxy là **same-origin**. Không cần CORS preflight ở hop đó. Nếu server trả redirect khiến browser tự đi tới `http://localhost:8080`, request lại **cross-origin**.

### CORS policy cần nhất quán ở gateway/security/controller

Một gateway có thể trả `502` trước khi controller Java chạy. Một security filter có thể trả `401` trước khi CORS middleware được áp dụng. Nếu mỗi tầng tự thêm ACAO/ACAM/ACAH, có nguy cơ tạo header trùng hoặc xung đột. **Xác định tầng chịu trách nhiệm CORS và kiểm thử mọi error paths**, thay vì chỉ kiểm tra response `200` của controller.

## 31. Những ngộ nhận phổ biến

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “ACAO và ACAM là hai tên cho cùng một chính sách.” | ACAO cho origin; ACAM cho methods trong preflight. |
| “ACAH liệt kê những response headers JS được đọc.” | ACAH cho **request header names**; Expose-Headers cho **response headers**. |
| “ACAO dùng URL đầy đủ có path.” | ACAO dùng serialized origin, không có path/query. |
| “ACAO nhận nhiều origin ngăn bằng dấu phẩy.” | Không; trả một origin cụ thể hoặc `*` khi hợp lệ. |
| “Cùng domain cha thì ACAO của domain cha được chấp nhận.” | CORS xét exact origin, gồm scheme/host/port. |
| “Có ACAO là JS đọc được DOM iframe cross-origin.” | Không; SOP DOM khác cơ chế CORS Fetch. |
| “Wildcard ACAO hoạt động với credentials include.” | Không; dùng exact origin + ACAC true khi phù hợp. |
| “ACAC true làm cookie chắc chắn đi kèm request.” | Cookie vẫn chịu SameSite, Secure, Domain, privacy policy. |
| “GET không cần ACAO vì không preflight.” | GET cross-origin CORS mode vẫn cần actual ACAO để JS đọc. |
| “Preflight 204 một mình đủ.” | Phải đạt ACAO/ACAM/ACAH và điều kiện credentials tương ứng. |
| “OPTIONS là method cần xuất hiện trong ACAM.” | Quan trọng là **method dự kiến**, không phải luôn OPTIONS. |
| “ACAM cho phép user xóa sản phẩm.” | ACAM không phân quyền user; authorization ở actual request. |
| “Allow trong 405 giống ACAM.” | `Allow` nói methods của resource; ACAM nói CORS policy. |
| “ACAH dùng giá trị bearer token trong preflight.” | Chỉ tên `authorization` được gửi, không có token value. |
| “Header names khác chữ hoa nghĩa là không khớp.” | Field names so sánh case-insensitive. |
| “ACAH luôn bắt buộc trên mọi OPTIONS preflight.” | Có thể không cần nếu không có request header names phải xin phép. |
| “GET không bao giờ preflight.” | GET có Authorization/custom headers có thể preflight. |
| “POST luôn preflight.” | POST form với headers safelisted có thể gửi trực tiếp. |
| “ACAH `*` luôn cho phép Authorization.” | Authorization cần xử lý tường minh, wildcard có hạn chế. |
| “ACAM `*` luôn cho phép mọi method với cookie.” | Wildcard không hoạt động như wildcard khi credentials include. |
| “Preflight thành công chứng minh bearer token hợp lệ.” | Preflight không kiểm tra token value/role. |
| “Không thấy OPTIONS nghĩa là không cần preflight.” | Có thể dùng preflight cache. |
| “`Access-Control-Max-Age` là TTL của body JSON.” | Đây là cache kết quả preflight, không phải HTTP response cache. |
| “`Vary: Origin` thay authentication.” | Vary là cache metadata, không phải bảo vệ quyền. |
| “CORS thay thế CSRF.” | Form/request có thể gây side effects mà không preflight. |
| “`Origin: null` luôn an toàn.” | Có thể là opaque origin không đáng tin. |
| “CORS error là HTTP 403.” | CORS failure thường không có HTTP status riêng cho JS đọc. |
| “Curl đọc được API chứng minh CORS đúng.” | Curl không áp dụng browser SOP/CORS. |
| “HTTP/2 bỏ các header CORS.” | CORS semantics không đổi theo HTTP version. |

## 32. Bài tập tình huống và đáp án

**Tình huống 1 — ACAO và URL.** Trang `https://app.example.test/dashboard` gọi API. Server trả `Access-Control-Allow-Origin: https://app.example.test`. Giá trị này có chứa path không?

**Đáp án:** **Không**, đó là serialized origin, không có path/query. Nó có thể khớp source origin của trang.

**Tình huống 2 — ACAO sai subdomain.** Browser gửi `Origin: https://app.example.test` nhưng response ACAO là `https://api.example.test`. Browser được đọc không?

**Đáp án:** **Không** do ACAO không khớp source origin, dù đều dưới `example.test`.

**Tình huống 3 — ACAO nhiều origin.** Server trả `Access-Control-Allow-Origin: https://a.example.test, https://b.example.test`. Có cho phép cả hai không?

**Đáp án:** **Không**. Cần allowlist và trả **một** serialized origin tương ứng, hoặc wildcard khi hợp lệ.

**Tình huống 4 — GET đơn giản.** GET cross-origin không preflight. Server có cần ACAO để JavaScript đọc JSON không?

**Đáp án:** **Có**, trong CORS mode actual response vẫn cần ACAO phù hợp.

**Tình huống 5 — OPTIONS hỏi PUT.** Preflight có `Access-Control-Request-Method: PUT`. ACAM trả `GET, POST`. Browser gửi PUT thực tế không?

**Đáp án:** **Không** trong luồng preflight không đạt, vì method PUT không được cho phép.

**Tình huống 6 — Không ghi OPTIONS trong ACAM.** Browser hỏi PUT. Response ACAM chỉ là `GET, PUT`. Có sai chỉ vì không liệt kê OPTIONS?

**Đáp án:** **Không**. Quan trọng là method dự kiến PUT được cho phép và server đã xử lý OPTIONS preflight.

**Tình huống 7 — HTTP `Allow`.** Server trả `405 Method Not Allowed` kèm `Allow: GET, HEAD`. Có thể dùng giá trị đó thay ACAM không?

**Đáp án:** **Không**. `Allow` mô tả methods của target resource; ACAM là CORS response header cho preflight.

**Tình huống 8 — Authorization.** Browser hỏi `Access-Control-Request-Headers: authorization`, server trả `Access-Control-Allow-Headers: Content-Type`. Kết quả?

**Đáp án:** **Không đạt** vì thiếu cho phép `authorization`.

**Tình huống 9 — Chữ hoa/thường.** Browser hỏi `authorization`, server cho `Authorization`. Có lỗi riêng vì case không?

**Đáp án:** **Không**, HTTP field names so sánh case-insensitive.

**Tình huống 10 — Token.** Server cho ACAH `Authorization`. Có nghĩa bearer token hợp lệ và người dùng có quyền PUT?

**Đáp án:** **Không**. ACAH chỉ cho phép tên header; actual request phải xác minh token và authorization.

**Tình huống 11 — POST JSON.** Browser muốn POST JSON, không dùng Authorization. Vì sao có ACRH `content-type`?

**Đáp án:** `Content-Type: application/json` không CORS-safelisted, nên header name `content-type` phải được xét trong preflight.

**Tình huống 12 — GET Authorization.** GET là method safelisted nhưng vẫn có OPTIONS. Vì sao?

**Đáp án:** Header `Authorization` không safelisted, nên có thể kích hoạt preflight.

**Tình huống 13 — DELETE không headers.** Preflight hỏi DELETE nhưng không có `Access-Control-Request-Headers`. Phải trả ACAH không?

**Đáp án:** **Không nhất thiết**, nếu không có tên unsafelisted headers cần xin phép; vẫn cần method/origin phù hợp.

**Tình huống 14 — Wildcard credentials.** Fetch dùng `credentials: 'include'`, server trả ACAO `*` và ACAC `true`. Script đọc response được không?

**Đáp án:** **Không**, ACAO wildcard không hợp lệ cho credentials mode include.

**Tình huống 15 — Wildcard ACAH.** API dùng `Authorization` nhưng chỉ trả ACAH `*`. Có bảo đảm preflight thành công không?

**Đáp án:** **Không**. `Authorization` cần được cho phép tường minh theo quy tắc Fetch.

**Tình huống 16 — Wildcard ACAM.** Request credentialed muốn PUT, ACAM chỉ là `*`. Có nên trông chờ browser coi đây là mọi methods?

**Đáp án:** **Không**. Wildcard không có tác dụng wildcard cho credentials mode include; nên liệt kê `PUT` cụ thể.

**Tình huống 17 — OPTIONS 204, sai ACAO.** Preflight trả `204` nhưng ACAO là origin khác. Browser gửi actual request không?

**Đáp án:** **Không**, preflight CORS check không đạt dù status 204.

**Tình huống 18 — OPTIONS pass, PUT 403.** Đây có phải lỗi method list ACAM?

**Đáp án:** Không nhất thiết. Có thể **authorization từ chối PUT thực tế**; xem actual status và response.

**Tình huống 19 — Preflight cache.** PUT lần đầu có OPTIONS, lần sau không thấy. Tại sao?

**Đáp án:** Có thể browser đang dùng **preflight cache**; PUT vẫn không CORS-safelisted method.

**Tình huống 20 — Vary.** ACAO thay đổi theo `Origin` nhưng CDN cache chỉ theo URL. Cần xem gì?

**Đáp án:** `Vary: Origin` và toàn bộ cache policy; riêng dữ liệu cá nhân cần private/no-store phù hợp.

**Tình huống 21 — Expose ETag.** API trả ETag nhưng `response.headers.get('ETag')` là null. Có thể thêm ACAH ETag để sửa?

**Đáp án:** **Không**; cần `Access-Control-Expose-Headers: ETag` cho response header.

**Tình huống 22 — Set-Cookie.** Có thể cho JS đọc `Set-Cookie` bằng Expose-Headers không?

**Đáp án:** **Không**. `Set-Cookie` là forbidden response-header name trong Fetch.

**Tình huống 23 — Origin null.** Preflight gửi `Origin: null`. Có nên coi đó là localhost và cho credentials?

**Đáp án:** **Không**. Có thể là opaque origin không đáng tin cậy; cần chính sách rõ ràng.

**Tình huống 24 — CSRF.** Trang ngoài origin gửi form POST, API thiếu ACAO. Có chắc server chưa thay đổi dữ liệu không?

**Đáp án:** **Không**. Form có thể đã được gửi; backend cần auth/authorization và CSRF protection độc lập.

**Tình huống 25 — Gateway lỗi.** Gateway trả HTTP 502 thiếu ACAO. Frontend chỉ thấy Fetch/CORS error. Có thể kết luận controller Java trả 502 không?

**Đáp án:** **Không**. Gateway có thể tạo response mà controller chưa chạy; cần trace/log đúng tầng.

**Tình huống 26 — Curl.** Curl với Origin giả nhận JSON, browser bị CORS. Có mâu thuẫn không?

**Đáp án:** **Không**. Curl không thực thi browser SOP/CORS; cần xem request/response trong DevTools.

**Tình huống 27 — HTTP/2.** Preflight ở HTTP/2 có `:method: OPTIONS` và `access-control-request-method: PUT`. Method hiện tại là gì?

**Đáp án:** **OPTIONS**. PUT là method request chính dự kiến; framing không làm thay ngữ nghĩa.

**Tình huống 28 — Same-origin.** Trang `http://localhost:8080` gọi `PUT http://localhost:8080/api/products`. Có cần CORS preflight?

**Đáp án:** **Không** trong trường hợp same-origin thông thường, nhưng actual PUT vẫn phải đáp ứng auth/validation/CSRF của server.

## 33. Checklist cấu hình và kiểm tra

1. **Xác định origin** của trang và URL API: scheme, host, port hiệu dụng.
2. **Phân biệt same-site và same-origin**; cùng domain cha không tự miễn CORS.
3. **Xem `Origin` ở request**, không nhầm với `Host`/`:authority`.
4. **Kiểm tra ACAO trên actual response**, kể cả GET không preflight.
5. **Nếu ACAO là origin cụ thể**, yêu cầu khớp source origin đầy đủ; không thêm path/query.
6. **Nếu ACAO là `*`**, kiểm tra credentials mode và bản chất dữ liệu công khai.
7. **Với credentials include**, dùng exact allowed origin và ACAC `true` khi cần.
8. **Nếu có preflight**, đọc `Access-Control-Request-Method` và `Access-Control-Request-Headers`.
9. **ACAM cần cho method dự kiến**, không nhầm với method OPTIONS hoặc HTTP `Allow`.
10. **ACAH cần cho tên request headers dự kiến**, không chứa token/body/ETag values.
11. **Đặc biệt cho phép `Authorization` tường minh** khi API thực sự cần; không dựa vào wildcard.
12. **Không tự phản chiếu mọi Origin, method hoặc headers** khi chưa kiểm tra allowlist.
13. **Preflight status 2xx chưa đủ** nếu ACAO/ACAM/ACAH không hợp lệ.
14. **Actual response còn phải vượt qua CORS check**, ngay cả sau OPTIONS đạt.
15. **Không yêu cầu session cookie trong preflight thông thường**; auth/CSRF ở actual request.
16. **Khi đọc response headers không safelisted**, thêm Expose-Headers, không nhầm với ACAH.
17. **Kiểm tra `Access-Control-Max-Age` và preflight cache** trước khi suy OPTIONS biến mất là lỗi.
18. **Dùng `Vary: Origin` khi ACAO thay đổi theo Origin**, cùng chính sách HTTP cache phù hợp.
19. **Giữ riêng authentication, authorization, CSRF và rate limiting** khỏi CORS.
20. **Xem error responses từ gateway/security/controller**, không chỉ controller `200`.
21. **Xem redirect chain, proxy và scheme/port cuối**, nhất là khi request chứa credentials.
22. **Kiểm tra bằng DevTools và đối chiếu curl/Java**, nhớ chúng không thực thi CORS giống browser.
23. **Không dùng `mode: 'no-cors'` để mong đọc JSON**; opaque response không cho quyền đó.
24. **Không quy mọi Fetch reject về HTTP `403` hay `504`** nếu không có Response/status thật.

**Kết luận:** **`Access-Control-Allow-Origin`** là trung tâm của quyền **đọc HTTP response cross-origin trong browser**; **`Access-Control-Allow-Methods`** và **`Access-Control-Allow-Headers`** là câu trả lời của server về **method và tên request headers dự kiến** trong một CORS preflight. Browser quyết định dựa trên các điều kiện của Fetch, bao gồm credentials và preflight cache. **Không header nào trong bộ ba tự xác thực user, phân quyền tài nguyên hoặc chống mọi CSRF**. Nắm được sự khác nhau giữa **Origin – Method – Header names**, cũng như **OPTIONS preflight – actual request**, là nền tảng để cấu hình API Java và chẩn đoán lỗi HTTP client–server một cách chính xác.

### Tài liệu tham khảo

- [WHATWG Fetch — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): CORS check, ACAO, ACAM, ACAH, credentials và response filtering.
- [WHATWG Fetch — CORS-preflight fetch](https://fetch.spec.whatwg.org/#cors-preflight-fetch): các điều kiện kiểm tra preflight OPTIONS.
- [WHATWG Fetch — CORS-safelisted request-header](https://fetch.spec.whatwg.org/#cors-safelisted-request-header): danh sách và điều kiện safelisted headers.
- [WHATWG Fetch — CORS-preflight cache](https://fetch.spec.whatwg.org/#cors-preflight-cache): cách browser lưu và dùng kết quả preflight.
- [WHATWG URL — Origin](https://url.spec.whatwg.org/#origin): origin normalization và serialization.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): OPTIONS, Allow, HTTP methods/status, field semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Vary, Cache-Control và quản lý cache representation.
- [MDN — Access-Control-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin): cú pháp và trường hợp wildcard.
- [MDN — Access-Control-Allow-Methods](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Methods): methods trong preflight.
- [MDN — Access-Control-Allow-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Headers): tên request headers được cho phép.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): giải thích toàn bộ luồng preflight, actual response và credentials.
- [Spring Security — CORS Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): phối hợp CORS với filter chain trong ứng dụng Java.
