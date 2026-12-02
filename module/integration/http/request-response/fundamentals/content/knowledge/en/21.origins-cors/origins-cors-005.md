# Trường Origin và vai trò của máy chủ khi quyết định cho phép

Một trang web ở `https://app.example.test` gọi API tại `https://api.example.test`. Request có header:

```http
Origin: https://app.example.test
```

Header này giúp API biết **origin của ngữ cảnh khởi tạo request**, nhưng **không phải giấy chứng nhận danh tính**. Server có thể dùng nó để chọn chính sách CORS, song việc browser cho JavaScript đọc response còn phụ thuộc vào các response headers, credentials mode và quy tắc Fetch. Nếu client đã gửi dữ liệu gây tác dụng phụ, **thiếu CORS permission không có nghĩa thao tác chắc chắn chưa xảy ra**.

Trong bài này, ta tập trung vào câu hỏi: **Máy chủ nên đọc `Origin` như thế nào, quyết định cho phép điều gì, rồi phản hồi bằng những trường nào?** Đây là bài thuộc chương **Nguồn gốc và CORS** của mô-đun **HTTP request–response fundamentals**. Bên cạnh URL và status code, ta sẽ đi qua method, request/response headers, body, redirect, cache, phiên bản HTTP, kết nối và các tầng gateway để giao tiếp client–server đúng ngữ nghĩa.

> **Điểm then chốt:** `Origin` là **thông tin nguồn khởi tạo request**. `Access-Control-Allow-Origin` là **thông báo của server để browser kiểm tra quyền đọc response theo CORS**. **Authentication/authorization** mới quyết định người gọi được xem hoặc sửa tài nguyên nào; **CSRF protection** kiểm soát rủi ro request gây tác dụng phụ ngoài ý muốn.

## 1. Đọc đúng `Origin` trước khi quyết định

Với các URL HTTP(S) thông thường, **origin** là bộ ba:

> **Origin = (scheme, host, port hiệu dụng)**.

Ví dụ:

```text
URL:    https://app.example.test:8443/orders/42?view=full#details
        └─scheme─┘ └────host────┘ └port┘

Origin: https://app.example.test:8443
```

**Path**, **query** và **fragment** không thuộc origin. Fragment cũng không được gửi trong HTTP request-target.

| URL A | URL B | Same-origin? | Lý do |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/b?x=1` | **Có** | Chỉ khác path/query |
| `https://app.example.test` | `https://app.example.test:443` | **Có** | `443` là port mặc định HTTPS |
| `http://app.example.test` | `http://app.example.test:80` | **Có** | `80` là port mặc định HTTP |
| `https://app.example.test` | `http://app.example.test` | **Không** | Scheme khác |
| `https://app.example.test` | `https://app.example.test:8443` | **Không** | Port khác |
| `https://app.example.test` | `https://api.example.test` | **Không** | Host khác |
| `http://localhost:5173` | `http://localhost:8080` | **Không** | Port khác |
| `http://localhost:8080` | `http://127.0.0.1:8080` | **Không** | Host khác |

**Cùng công ty, cùng DNS zone, cùng địa chỉ IP hoặc cùng chứng chỉ TLS không tự động tạo same-origin.** Browser dựa trên các thành phần URL đã chuẩn hóa, không dựa trên quyền sở hữu doanh nghiệp.

### `Origin` được biểu diễn thế nào?

Giá trị thông thường là **serialized origin**:

```http
Origin: https://app.example.test
```

Hoặc với port không mặc định:

```http
Origin: https://app.example.test:8443
```

Với một **opaque origin**, giá trị thường được biểu diễn:

```http
Origin: null
```

**`Origin: null` không phải string rỗng, hostname `null` hay lời xác nhận nguồn đáng tin cậy.** Nó có thể đại diện các opaque origins khác nhau. Trong các request trình duyệt hiện đại, giá trị thường là **một serialized origin** hoặc `null`; RFC 6454 từng mô tả khả năng mang danh sách origins trong một số ngữ cảnh, vì vậy **không tự phân tách Origin thành danh sách origins được phép** để cấu hình ACAO.

## 2. `Origin` giúp trả lời câu hỏi gì — và không trả lời điều gì?

Giả sử người dùng đang mở `https://shop.example.test` và JavaScript gọi `https://api.example.test/v1/products`:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test
Accept: application/json

```

`Origin` cho server **thông tin mà browser gửi về ngữ cảnh tạo request**. Nó hữu ích khi server cần đưa ra quyết định CORS:

> “Ứng dụng tại `https://shop.example.test` có thuộc các origin mà API được cấu hình cho phép JavaScript đọc response không?”

Nhưng `Origin` **không chứng minh**:

- Người gọi đã đăng nhập hoặc sở hữu access token hợp lệ.
- Người gọi có quyền đọc `/v1/products` hoặc thao tác ghi với tài nguyên.
- Request chắc chắn do browser tạo; client ngoài browser có thể giả lập header.
- Website khởi tạo request không bị XSS hoặc không bị chiếm quyền.
- Request không phải CSRF hoặc không có tác dụng phụ.
- Browser chắc chắn sẽ cho script đọc response sau khi server xử lý.

Chính sách CORS chỉ là **một lớp** của quyết định cho phép; các lớp nghiệp vụ và bảo mật khác vẫn độc lập.

## 3. Phân biệt `Origin`, `Host`, `Referer` và `Sec-Fetch-Site`

Một request có thể chứa:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test
Referer: https://shop.example.test/cart
Sec-Fetch-Site: same-site
Content-Type: application/json

{"productId":42,"quantity":1}
```

| Trường | Vai trò | Có thể dùng thay authentication? |
|---|---|---|
| **`Host`** | Host/authority **đích** của request HTTP/1.1 | **Không** |
| **`Origin`** | Origin của **ngữ cảnh tạo request**, theo quy tắc browser/Fetch | **Không** |
| **`Referer`** | URL nguồn giới thiệu khi được gửi, chịu `Referrer-Policy` | **Không** |
| **`Sec-Fetch-Site`** | Browser cho biết quan hệ same-origin/same-site/cross-site/none | **Không** |
| **`Authorization`** | Credential do client đưa ra để server xác minh | Cần được **server xác minh**; riêng sự tồn tại chưa đủ |

**`Host: api.example.test` không mâu thuẫn với `Origin: https://shop.example.test`**: cái đầu là **đích**, cái sau là **nguồn khởi tạo**.

### Same-site không đồng nghĩa same-origin

```text
Trang: https://shop.example.test
API:   https://api.example.test

Host khác => cross-origin.
Scheme và registrable domain có thể giống => same-site.
```

Browser vẫn áp dụng CORS cho request Fetch cross-origin dù `Sec-Fetch-Site: same-site`. Server không nên biến mọi `same-site` thành “được quyền đọc dữ liệu” hoặc “được quyền POST” vì một subdomain cùng site có thể không đáng tin cậy.

### HTTP/2 và HTTP/3

Trong HTTP/2/3, các trường định tuyến được mô tả bằng pseudo-headers:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/products
origin: https://shop.example.test
```

Đây là **biểu diễn logic của các header fields**, không phải HTTP/1.1 request line trên đường truyền. **CORS và ý nghĩa `Origin` không thay đổi chỉ vì transport dùng HTTP/2 hoặc HTTP/3.**

## 4. `Origin` có xuất hiện trong mọi HTTP request không?

**Không.** Browser quyết định gửi `Origin` dựa trên ngữ cảnh Fetch, request mode, method, redirect và những quy tắc liên quan. Ví dụ:

- Một **cross-origin `fetch()` ở CORS mode** thường gửi `Origin`.
- Một số request **POST** hoặc request có liên quan đến thay đổi dữ liệu có thể mang `Origin` ngay cả khi same-origin.
- Một số navigation, request tài nguyên hoặc `GET` trong ngữ cảnh khác có thể **không có** `Origin`.
- Với tài liệu ở opaque origin, browser có thể gửi **`Origin: null`**.
- Một HTTP client ngoài browser như Java `HttpClient` hoặc `curl` có thể gửi request **không có `Origin`**, hoặc tự đặt header này tùy ý.

**Đừng suy ra “không có `Origin` ⇒ request same-origin”.** Sự vắng mặt có thể do loại client hoặc cơ chế request khác, không phải bằng chứng quyền truy cập.

### Browser JavaScript không tùy ý đặt `Origin`

Trong Fetch ở browser, `Origin` là một **forbidden request-header name** đối với JavaScript ứng dụng. Ví dụ sau **không phải** cách chọn một origin khác:

```js
// KHÔNG dùng đoạn này để kỳ vọng giả lập Origin bằng browser Fetch.
fetch('https://api.example.test/products', {
  headers: {
    Origin: 'https://trusted.example.test'
  }
});
```

Browser kiểm soát `Origin` trong ngữ cảnh tương ứng. **Nhưng server không được coi `Origin` là chữ ký chống giả mạo**, vì client không phải browser có thể tạo HTTP request trực tiếp với bất kỳ giá trị hợp lệ cú pháp nào.

## 5. CORS giải quyết việc “cho phép đọc response”, không tự cấp quyền xử lý

Ba nhóm hành vi cần tách:

| Hành vi | Ví dụ | Quy tắc quan trọng |
|---|---|---|
| **Cross-origin reads** | `fetch().json()`, đọc response headers | Browser áp dụng SOP/CORS |
| **Cross-origin writes** | HTML form POST, một số requests tạo tác dụng phụ | Có thể được gửi; server phải bảo vệ auth/CSRF |
| **Cross-origin embeds** | Ảnh, iframe, classic script, stylesheet | Có cơ chế nhúng riêng: SOP/CSP/CORP/COEP... |

Ví dụ một request cross-origin không cần preflight đã **đến API**:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test

```

Server có thể xử lý bình thường và trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[{"id":42,"name":"Bút mực"}]}
```

**Thiếu `Access-Control-Allow-Origin`** có thể khiến browser **không cho JavaScript đọc body**, dù server đã xử lý và trả `200`. CORS check ở browser không hoàn tác request đã được xử lý.

**Vì thế, máy chủ phải có hai kiểu quyết định riêng:**

1. Có xử lý request này theo **auth, authorization, CSRF, validation, quota và method** không?
2. Có công bố **CORS permission** để browser ở origin khởi tạo **đọc response** không?

Hai quyết định có liên quan trong thiết kế hệ thống, nhưng **không đồng nhất**.

## 6. Mô hình server quyết định theo một request `Origin`

Với API hỗ trợ browser, có thể mô hình hóa luồng xử lý như sau:

```mermaid
flowchart TD
    A["Server nhận HTTP request"] --> B{"Có Origin header?"}
    B -->|"Không"| C["Không suy ra same-origin; áp dụng chính sách endpoint/client"]
    B -->|"Có"| D{"Origin nằm trong allowlist tin cậy?"}
    D -->|"Không"| E["Không cấp CORS read permission; có thể từ chối theo policy"]
    D -->|"Có"| F{"Đây là preflight OPTIONS hợp lệ?"}
    F -->|"Có"| G{"Method và headers được phép?"}
    G -->|"Không"| H["Không chấp nhận preflight"]
    G -->|"Có"| I["Trả preflight 2xx + các Access-Control-Allow-* phù hợp"]
    F -->|"Không"| J["Kiểm tra auth/authorization/CSRF và xử lý request"]
    J --> K["Trả status/body thật + ACAO phù hợp khi được phép"]
    C --> L["Xử lý request theo chính sách server"]
    E --> L
```

Sơ đồ là **mô hình minh họa**, không phải thứ tự middleware bắt buộc của mọi framework. Một server có thể **từ chối origin không được phép** ở tầng bảo vệ CSRF, hoặc vẫn xử lý request công khai nhưng **không phát CORS headers**. Điều quyết định hành vi ứng dụng phải dựa trên **policy được thiết kế rõ ràng**, không chỉ dựa vào sự hiện diện của header.

### Bảng quyết định giản lược

| Tình huống | Xử lý nghiệp vụ? | Response CORS nên thế nào? |
|---|---|---|
| `GET` công khai, `Origin` được phép | Có, nếu request hợp lệ | ACAO trùng origin hoặc wildcard phù hợp |
| `GET` công khai, `Origin` không cho phép | Có thể vẫn trả HTTP response | Không cấp ACAO cho origin đó |
| `POST` nhạy cảm, `Origin` không cho phép | Có thể cần từ chối theo CSRF/security policy | Không cấp CORS permission; trả lỗi theo policy |
| Preflight cho `PUT` và origin/method/headers được phép | Chưa thực hiện `PUT` nghiệp vụ | Trả preflight 2xx với ACAO/ACAM/ACAH |
| Preflight `OPTIONS` thiếu điều kiện cần | Không gửi request chính qua Fetch nếu fail | Không phát permission sai; có thể trả lỗi |
| `GET` same-origin | Xử lý theo auth/nghiệp vụ | CORS thường không cần để script same-origin đọc response |
| Request không có `Origin` | Phụ thuộc client và endpoint | Đừng mặc định phát ACAO hoặc khẳng định trusted |

## 7. Luồng đơn giản: cho phép frontend đọc một response `GET`

Trang:

```text
Frontend: https://app.example.test
Backend:  https://api.example.test
```

JavaScript:

```js
const response = await fetch('https://api.example.test/v1/products', {
  method: 'GET',
  headers: { Accept: 'application/json' }
});
const products = await response.json();
```

Browser gửi:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: application/json

```

API nhận ra origin đã có trong allowlist và trả:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json
Cache-Control: public, max-age=60

{"items":[{"id":42,"name":"Bút mực"}]}
```

Khi các điều kiện CORS khác phù hợp, browser cho script đọc `status`, `Content-Type` và body. **`Access-Control-Allow-Origin` (ACAO) phải được hiểu là response header**, không phải field client gửi để xin quyền.

### Nếu origin không được phép?

Giả sử request là:

```http
Origin: https://untrusted.example.org
```

Với một endpoint công khai, API có thể vẫn trả dữ liệu HTTP nhưng **không có ACAO**. Browser ở origin đó sẽ không cấp quyền đọc response qua CORS mode. Hoặc server có thể trả `403` do một **chính sách từ chối request riêng**. Không có quy tắc rằng “CORS thất bại = HTTP `403 Forbidden`”.

**Đừng tự gọi status `200` là “CORS đã thành công”** khi thiếu ACAO; trạng thái HTTP và kết quả browser CORS check là hai bước khác nhau.

## 8. `Access-Control-Allow-Origin` được phép chứa giá trị gì?

Với response CORS thông thường, ACAO có **một** serialized origin cụ thể:

```http
Access-Control-Allow-Origin: https://app.example.test
```

Hoặc wildcard:

```http
Access-Control-Allow-Origin: *
```

Giá trị `null` có ý nghĩa riêng cho opaque origins:

```http
Access-Control-Allow-Origin: null
```

Tuy nhiên, **không nên cho phép `null` một cách mặc định**, nhất là với credentials.

### Không liệt kê nhiều origin bằng dấu phẩy

Ví dụ **sai**:

```http
Access-Control-Allow-Origin: https://app.example.test, https://admin.example.test
```

ACAO không phải header nhận danh sách origins ngăn bởi dấu phẩy để browser chọn một phần tử. Nếu muốn cho phép nhiều origins, server phải:

1. Đọc `Origin` được gửi trong request.
2. So sánh với **allowlist**.
3. Nếu khớp, trả **một** ACAO tương ứng với origin được phép.
4. Nếu response biến đổi theo `Origin`, cấu hình **`Vary: Origin`** phù hợp.

Không lẫn ACAO với `Access-Control-Allow-Methods` hoặc `Access-Control-Allow-Headers`, vốn có dạng danh sách tên methods/headers theo quy tắc riêng.

## 9. Thiết kế allowlist an toàn ở phía máy chủ

Giả sử hệ thống chỉ tin ba frontend:

```text
https://app.example.test
https://admin.example.test
http://localhost:5173   (chỉ dùng trong môi trường dev)
```

**Cấu hình production không nên vô tình giữ localhost hoặc origins chỉ dành cho phát triển** nếu không có lý do và kiểm soát rõ ràng.

### Pseudo-code kiểm tra exact origin

```js
const allowedOrigins = new Set([
  'https://app.example.test',
  'https://admin.example.test'
]);

function applyCorsHeaders(res, requestOrigin) {
  if (!requestOrigin || !allowedOrigins.has(requestOrigin)) {
    return; // Không cấp quyền đọc cross-origin qua CORS.
  }

  res.setHeader('Access-Control-Allow-Origin', requestOrigin);
  res.setHeader('Vary', 'Origin');
}
```

Đây là **mã giả hướng dẫn**, chưa phải HTTP middleware hoàn chỉnh: còn phải xét preflight, cache, headers `Vary` có sẵn, credentials và response lỗi. Với một tập exact origins cố định đã được canonicalize, so khớp chuỗi có thể dễ kiểm soát hơn các quy tắc pattern phức tạp.

### Những kiểm tra nguy hiểm

**Không nên dùng**:

```js
// SAI: host bên ngoài có thể chứa chuỗi này.
origin.includes('example.test')

// SAI: hostname có thể là "evil-example.test" hoặc pattern không mong muốn.
origin.endsWith('example.test')

// SAI: không xét scheme/port cụ thể, và quá tin domain cha.
origin.includes('trusted')
```

Đặc biệt, `https://app.example.test` **khác** `http://app.example.test` và **khác** `https://app.example.test:8443`. Origin kiểm tra CORS phải xét đủ **scheme, host, port**.

Nếu cần cho phép subdomain động, phải có **cơ chế quản lý tenants/domains được xác minh**, URL parser chuẩn, quy tắc hostname boundary, scheme/port cho phép và Public Suffix List khi thích hợp. Không suy ra một tên có cùng hậu tố DNS là thuộc cùng mức độ tin cậy.

### Không coi `Origin` là chữ ký

Khi browser tạo header này, JavaScript ứng dụng không được tự ý đặt một `Origin` khác qua Fetch. Nhưng server-side clients vẫn có thể giả lập. Vì vậy allowlist Origin chỉ nói **origin mà browser được chỉ dẫn cho đọc**; nó không thay thế quyền của user hoặc xác minh request.

## 10. Preflight: server quyết định trước về method và request headers

Với request cross-origin dùng method hoặc headers không nằm trong tập CORS-safelisted, browser có thể gửi **preflight `OPTIONS`** trước khi gửi request chính.

Ví dụ JavaScript:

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

`PUT`, header `Authorization` và content type `application/json` khiến request này đi qua cơ chế preflight thông thường.

### Bước 1 — Browser hỏi server

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

`Origin` trả lời **ai muốn gọi**. `Access-Control-Request-Method` và `Access-Control-Request-Headers` trả lời **muốn dùng method/header nào** ở request chính.

### Bước 2 — Server đối chiếu policy

Server nên kiểm tra:

1. `Origin` có thuộc allowlist cho endpoint/nhóm API này không?
2. Method `PUT` có được policy CORS cho phép từ origin đó không?
3. Các request header names `authorization` và `content-type` có được cho phép không?
4. Request có hợp lệ theo những quy tắc preflight/route áp dụng không?
5. Nếu dự kiến dùng credentials, response có cần chính sách **ACAC** và ACAO cụ thể không?

Nếu được phép, server có thể trả:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

### Bước 3 — Browser gửi request chính

```http
PUT /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Content-Type: application/json
Authorization: Bearer <access-token>

{"name":"Bút xanh"}
```

API phải **thực hiện xác thực, phân quyền, validation và cập nhật** như với request thông thường, rồi trả response phù hợp:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

{"id":42,"name":"Bút xanh"}
```

**Preflight thành công không bảo đảm request chính thành công về nghiệp vụ**. Request `PUT` vẫn có thể trả `401`, `403`, `409`, `412` hoặc `500`; response thực tế cũng cần CORS headers phù hợp nếu muốn JavaScript đọc status/body.

### Sơ đồ hai request

```mermaid
sequenceDiagram
    participant J as Frontend JavaScript
    participant B as Browser Fetch
    participant S as API Server
    J->>B: fetch PUT + JSON + Authorization
    B->>S: OPTIONS + Origin + Access-Control-Request-*
    S-->>B: 204 + ACAO/ACAM/ACAH
    alt Preflight CORS hợp lệ
        B->>S: PUT + Origin + JSON + Authorization
        S-->>B: HTTP status/body + ACAO
        B-->>J: Response nếu CORS actual response hợp lệ
    else Preflight không hợp lệ
        B-->>J: Fetch/CORS error
        Note over B,S: Không gửi PUT chính
    end
```

## 11. Preflight không giống xác thực người dùng

Một lỗi triển khai phổ biến là middleware authentication **yêu cầu session cookie ngay trong preflight `OPTIONS`**, rồi từ chối trước khi bộ xử lý CORS kiểm tra `Origin`, method và request headers.

**CORS preflight thông thường không gửi cookies/credentials**, ngay cả khi request chính dự kiến dùng `credentials: 'include'`. Vì thế không nên yêu cầu một preflight `OPTIONS` phải có cookie đăng nhập mới được biết policy CORS. Browser có thể không gửi request chính nếu preflight không đạt.

Điều đó **không có nghĩa mở toàn bộ API cho người lạ**:

- Bộ xử lý preflight chỉ trả lời **CORS policy** trong phạm vi origin/method/headers được phép.
- Request chính **vẫn cần authentication, authorization, CSRF validation, quota và logic nghiệp vụ**.
- Server có thể giới hạn preflight theo route và policy để không công bố khả năng rộng hơn mức cần thiết.

### `204` không phải status duy nhất có thể dùng

`204 No Content` phổ biến vì preflight không cần body. Một preflight response có HTTP status **2xx thành công** khác cũng có thể phù hợp theo Fetch, miễn những CORS conditions khác được đáp ứng. **Không tạo JSON nghiệp vụ trong preflight để browser “parse kết quả”**: browser dùng headers và status để quyết định gửi request chính.

### `Access-Control-Max-Age`

```http
Access-Control-Max-Age: 600
```

Header cho browser biết có thể **cache kết quả preflight** theo giới hạn browser, chứ **không phải TTL của JSON, token hoặc quyền thao tác**. Preflight cache là cơ chế riêng, không đồng nghĩa với `Cache-Control: max-age=600` của actual response.

## 12. Khi nào cần preflight, khi nào không?

**Không phải mọi request cross-origin đều preflight**. Những yêu cầu nằm trong tập **CORS-safelisted methods/headers** có thể được gửi trực tiếp, rồi browser kiểm tra response.

| Request từ browser | Thường cần preflight? | Ghi chú |
|---|---|---|
| `GET` với `Accept: application/json` | **Không** trong tình huống thông thường | Response vẫn cần CORS hợp lệ để script đọc |
| `HEAD` với headers safelisted | **Không** trong tình huống thông thường | `HEAD` không có response body |
| `POST` với `Content-Type: application/x-www-form-urlencoded` và headers safelisted | **Không** trong tình huống thông thường | Có thể gây tác dụng phụ; cần CSRF policy |
| `POST` với `Content-Type: multipart/form-data` và headers safelisted | **Không** trong tình huống thông thường | Tùy thêm điều kiện về headers/body |
| `POST` với `Content-Type: text/plain` và headers safelisted | **Không** trong tình huống thông thường | Cũng có thể gây tác dụng phụ |
| `POST` với `Content-Type: application/json` | **Thường có** | JSON không thuộc ba media types safelisted thông dụng |
| `PUT` hoặc `DELETE` | **Có** trong luồng CORS thông thường | Method không safelisted |
| `GET` có `Authorization` | **Thường có** | Header `Authorization` không safelisted |
| Request có custom header `X-Trace-Id` | **Thường có** | Header tự tạo thường không safelisted |

Đây là bảng định hướng; tiêu chuẩn Fetch còn xét **giá trị/kích thước của headers và các điều kiện khác**. Không dùng quy tắc “GET không bao giờ preflight” hoặc “POST luôn preflight”.

**Không preflight không có nghĩa request được server chấp thuận.** Nó chỉ có nghĩa browser có thể gửi request chính ngay rồi xét response CORS.

## 13. `Access-Control-Allow-*`: mỗi header cho phép điều gì?

| Header response | Dùng khi nào? | Không được hiểu nhầm |
|---|---|---|
| **`Access-Control-Allow-Origin`** | Để browser biết origin nào được đọc CORS response | Không xác thực user |
| **`Access-Control-Allow-Credentials`** | Khi cho browser đọc credentialed CORS response | Không bảo đảm cookie thực sự được gửi |
| **`Access-Control-Allow-Methods`** | Preflight: những HTTP methods được policy CORS cho phép | Không cấp quyền nghiệp vụ |
| **`Access-Control-Allow-Headers`** | Preflight: tên request headers được phép | Không chứng minh token hợp lệ |
| **`Access-Control-Max-Age`** | Preflight caching | Không phải TTL nội dung API |
| **`Access-Control-Expose-Headers`** | Những response headers phụ mà JS được đọc | Không thể mở forbidden `Set-Cookie` |

### `Access-Control-Allow-Methods` khác `Allow`

```http
Access-Control-Allow-Methods: GET, POST, PUT, OPTIONS
```

Đây là header **phục vụ kiểm tra CORS preflight**. Còn response:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD

```

`Allow` cho biết HTTP methods hiện được target resource hỗ trợ theo ngữ nghĩa `405`. Server có thể **cho phép preflight `PUT` về mặt CORS** nhưng sau đó từ chối `PUT` nghiệp vụ vì tài nguyên/role/điều kiện chưa phù hợp.

### `Access-Control-Allow-Headers` và `Authorization`

Khi request chính có `Authorization`, nên khai báo header này tường minh nếu policy cho phép:

```http
Access-Control-Allow-Headers: Authorization, Content-Type
```

Không dựa vào wildcard một cách mơ hồ cho mọi loại headers/credentials; theo Fetch, một số trường hợp và tên header nhạy cảm như `Authorization` có quy tắc riêng. So khớp header names theo quy tắc HTTP case-insensitive, không phụ thuộc cách viết hoa trong ví dụ.

## 14. Credentials: khác origin, cùng site và cookie

Ví dụ:

```text
Frontend: https://app.example.test
API:      https://api.example.test

Khác origin vì khác host.
Có thể cùng schemeful site vì cùng registrable domain.
```

Một cookie session có thể đủ điều kiện gửi tới API theo quy tắc cookie, nhưng `fetch()` mặc định có **credentials mode `same-origin`**:

```js
// Không tự mang cookies tới origin khác theo default mode.
await fetch('https://api.example.test/account/me');
```

Nếu API được thiết kế cho session cookie cross-origin:

```js
const response = await fetch('https://api.example.test/account/me', {
  credentials: 'include',
  headers: { Accept: 'application/json' }
});
```

Server cần trả credentialed CORS response phù hợp:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"id":7,"displayName":"Người dùng"}
```

### Wildcard ACAO không hợp lệ với credentials mode `include`

Ví dụ cấu hình không đúng cho credentialed Fetch:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Browser **không cho JavaScript đọc response theo CORS** nếu ACAO là `*` khi credentials mode là `include`. Điều này vẫn đúng theo quy tắc credentials mode, không phụ thuộc việc có cookie nào thực tế đã được gửi hay không.

### Cookie policies vẫn áp dụng độc lập

`credentials: 'include'` **không đảm bảo cookie được gửi**. Browser còn xét:

- `Domain` hoặc host-only cookie.
- `Path` và thời hạn `Expires`/`Max-Age`.
- `Secure` và kiểu kết nối.
- `SameSite=Lax`, `Strict` hoặc `None` theo ngữ cảnh site.
- Các cơ chế privacy/third-party-cookie blocking/partitioning.

**Same-site không miễn CORS**, và CORS thành công cũng không buộc browser gửi cookie trái các chính sách của nó.

## 15. `Origin: null` và những origin đặc biệt

Một request có thể được khởi tạo từ **opaque origin**, chẳng hạn một số tài liệu `data:` hoặc iframe sandboxed thiếu `allow-same-origin`.

```http
GET /private HTTP/1.1
Host: api.example.test
Origin: null

```

Không được hiểu `null` là “không có CORS”, “localhost”, “đến từ file của chính mình” hoặc “không cần xác thực”. Hai opaque origins riêng biệt **có thể cùng serialize thành `null`**, dù không same-origin với nhau.

### Vì sao không nên mặc định cho phép `null`?

Nếu API trả:

```http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
```

... thì những ngữ cảnh opaque được browser biểu diễn là `null` có thể nằm trong phạm vi CORS cho phép khi điều kiện khác thỏa. Điều này **rất dễ quá rộng** nếu server coi `null` là một origin đặc quyền. Chỉ cho phép sau khi có **mô hình rủi ro và nhu cầu cụ thể**; mặc định không nên coi `null` là trusted.

### `file:`, `about:blank` và `blob:`

- `file:` URLs chịu quy tắc origin đặc biệt/phụ thuộc triển khai browser; không suy ra mọi file local same-origin.
- `about:blank` trong một số ngữ cảnh **kế thừa origin** của tài liệu tạo ra nó; không luôn opaque.
- `blob:` URLs thường gắn với origin của môi trường tạo Blob URL theo những quy tắc riêng.

Với các trường hợp đặc biệt, **không tự phân tích chỉ một chuỗi `Origin` để xác nhận danh tính tài liệu**.

## 16. Missing `Origin` và giả mạo `Origin` bằng client ngoài browser

Tình huống server nhận:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Accept: application/json

```

Không có `Origin`. Điều đó có thể do:

- Client không phải browser.
- Kiểu request/navigation mà browser không gửi header này.
- Một ngữ cảnh proxy/client đặc biệt.

Không thể kết luận “request đến từ same-origin” hoặc “request an toàn”. Với API công khai, server vẫn có thể đáp ứng; với API nhạy cảm, vẫn phải kiểm tra auth/authorization, các quy tắc CSRF và nguồn gốc request theo policy phù hợp.

### So sánh với `Origin: null`

| Request header | Ý nghĩa |
|---|---|
| Không có `Origin` | Header **không xuất hiện**; không tự suy ngữ cảnh |
| `Origin: null` | Header có giá trị serialized opaque origin/`null` |
| `Origin: https://app.example.test` | Browser/client cung cấp một serialized origin cụ thể |

**Không xem thiếu header và giá trị `null` là tương đương.**

### Dùng curl có thể tự đặt `Origin`

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  https://api.example.test/v1/products
```

`curl` không thi hành SOP/CORS như browser; nó có thể đọc response dù API không cho origin đó bằng ACAO. Nó cũng có thể tự gửi `Origin` không phản ánh một trang web thực nào. Vì thế **`Origin` không thể là căn cứ duy nhất để cấp quyền dữ liệu**.

## 17. Khi server từ chối: không phải lúc nào cũng cần `403`

Có hai ý nghĩa “không cho phép” cần phân biệt:

1. **Không cho browser đọc response cross-origin:** Server không phát ACAO hợp lệ cho origin đó, nên CORS check của browser thất bại.
2. **Không cho request thực hiện nghiệp vụ:** Server áp dụng authentication, authorization, CSRF, method hoặc validation và có thể trả status như `401`, `403`, `405` hoặc `422`.

Ví dụ request `GET` công khai từ origin không được allowlist: server vẫn có thể trả `200` nhưng không ACAO. Browser sẽ không cho script đọc response ở CORS mode.

Với request `POST` nhạy cảm, server có thể **chủ động từ chối xử lý** nếu chính sách CSRF không chấp nhận nguồn khởi tạo, kể cả nếu request vẫn có cookie session. Điều này cần được thực thi **ở phía server**, không phải chỉ dựa vào việc browser chặn đọc response.

### `401`/`403` phải được hiểu độc lập với CORS

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Access-Control-Allow-Origin: https://app.example.test
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Authentication required","status":401}
```

Response này cho thấy **CORS có thể cho script đọc status `401`** nhưng authentication vẫn thất bại. Ngược lại, HTTP `403` thiếu ACAO có thể bị browser biểu hiện là CORS/network error, che mất thông tin hữu ích với frontend.

**Không cố gắng “sửa `401`” bằng cách thay ACAO**, hoặc “sửa CORS” bằng cách mở quyền của resource.

## 18. `Origin` và chống CSRF: có thể dùng làm tín hiệu, không thay mọi lớp bảo vệ

**CSRF (Cross-Site Request Forgery)** là rủi ro khi browser tự gửi ambient credentials như cookie và một website không mong muốn kích hoạt request gây tác dụng phụ.

SOP/CORS có thể hạn chế trang khởi tạo **đọc response**, nhưng một số request cross-origin như HTML form POST **vẫn có thể được gửi** trong những điều kiện web cho phép.

### Ví dụ form không cần đọc response

```html
<form action="https://account.example.test/settings" method="post">
  <input name="setting" value="changed">
  <button type="submit">Gửi</button>
</form>
```

Server không nên xử lý một thay đổi nhạy cảm **chỉ vì browser gửi cookie session hợp lệ** mà thiếu các biện pháp CSRF thích hợp.

### Máy chủ có thể kiểm tra `Origin` theo policy chống CSRF

Với các HTTP methods có tác dụng phụ (`POST`/`PUT`/`PATCH`/`DELETE`), ứng dụng có thể:

1. Kiểm tra authentication và authorization.
2. Yêu cầu CSRF token hoặc biện pháp tương đương phù hợp.
3. Khi thích hợp, kiểm tra `Origin`/`Referer` với **origin tin cậy** và xử lý rõ trường hợp thiếu/null header.
4. Sử dụng `SameSite` cookies và Fetch Metadata (`Sec-Fetch-Site`) như **lớp bảo vệ bổ sung**.
5. Ràng buộc idempotency/outcome của những thao tác dễ tạo trùng khi timeout hoặc lỗi CORS.

**Không chỉ dựa vào `SameSite=Strict` để chống mọi request từ sibling subdomain.** Hai subdomain có thể là **same-site nhưng cross-origin**, và một subdomain bị chiếm quyền vẫn có thể khởi tạo request same-site.

### Khác biệt giữa Origin allowlist CORS và kiểm tra CSRF

| Quyết định | Mục tiêu | Có bảo đảm user được cấp quyền nghiệp vụ? |
|---|---|---|
| CORS allowlist dựa trên `Origin` | Cho browser **đọc HTTP response** | **Không** |
| Kiểm tra `Origin` trong CSRF policy | Từ chối một số request có tác dụng phụ từ nguồn không mong muốn | **Không**, vẫn cần auth/authorization |
| CSRF token | Ràng buộc request với session/luồng hợp lệ theo chính sách | **Không**, vẫn cần kiểm tra quyền resource |
| Authentication + authorization | Xác minh người gọi và khả năng truy cập tài nguyên | **Có vai trò trực tiếp**, nhưng còn các controls khác |

Sử dụng `Origin` trong **CSRF** là hợp lý khi được thiết kế đúng, nhưng không đồng nghĩa coi header này là credential.

## 19. CORS ở nhiều tầng: gateway, security filter và controller

Một HTTP request có thể đi theo đường:

```text
Browser
   |
   v
CDN / WAF
   |
   v
Reverse Proxy / API Gateway
   |
   v
Authentication / CSRF filter
   |
   v
Java Controller
   |
   v
Database / Upstream services
```

Nếu gateway **tạo response `502` hoặc `504`**, Java controller không hề có cơ hội thêm ACAO. Nếu authentication filter trả `401` trước controller, annotation CORS trong controller cũng có thể không được áp dụng theo cách mong muốn.

### Hợp đồng cấu hình liên tầng

| Tầng | Rủi ro | Điều cần kiểm tra |
|---|---|---|
| CDN/cache | Reuse ACAO của origin khác | `Vary: Origin` hoặc chính sách cache tương đương |
| API gateway | Tự phát `502`/`503`/`504` không có CORS | Error handling và CORS policy ở gateway |
| Security filter | Chặn `OPTIONS` preflight như request chưa đăng nhập | Thứ tự xử lý CORS và authentication |
| Controller | Chỉ khai báo CORS ở một route, bỏ route khác | Phạm vi API/path/method đã cấu hình |
| Origin server | Phản chiếu mọi `Origin` kèm credentials | Exact allowlist, CSRF, auth |

**Không nên phát ACAO xung đột nhiều lần ở gateway và backend.** Nếu hai tầng cùng thêm `Access-Control-Allow-Origin` khác nhau, browser có thể từ chối response. Xác định tầng **chịu trách nhiệm CORS** cho từng endpoint và đảm bảo error paths cũng nhất quán.

### CORS cho response lỗi có ý nghĩa gì?

Nếu frontend cần đọc lỗi `401`/`422`/`429`/`500`, tầng phát response phải công bố CORS phù hợp cho origin được phép. **Cho phép đọc thông tin lỗi** không có nghĩa nới quyền; body lỗi vẫn phải tránh lộ stack trace, token hoặc dữ liệu nhạy cảm.

## 20. Java Spring MVC: quyết định origins, methods và headers

Giả sử API Java ở `https://api.example.test`, frontend ở `https://app.example.test`. Với một dự án dùng **Spring Web MVC**, có thể cấu hình CORS tập trung:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class WebCorsConfig implements WebMvcConfigurer {
    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins("https://app.example.test",
                            "https://admin.example.test")
            .allowedMethods("GET", "POST", "PUT", "DELETE", "OPTIONS")
            .allowedHeaders("Content-Type", "Authorization", "If-Match")
            .exposedHeaders("ETag", "Retry-After", "X-Request-ID")
            .allowCredentials(true)
            .maxAge(600);
    }
}
```

Ví dụ chỉ có ý nghĩa khi framework/dependencies và routing phù hợp. Những cấu hình trong ví dụ:

- Chỉ cho phép **hai exact origins HTTPS**.
- Chỉ định methods và request headers có thể được browser dùng qua CORS.
- Cho JavaScript đọc thêm `ETag`, `Retry-After` và `X-Request-ID` nếu response được cấp CORS.
- Cho phép credentialed CORS bằng `allowCredentials(true)` và **không dùng ACAO wildcard**.
- Cung cấp thời gian cache preflight trong giới hạn browser.

**Cấu hình CORS không tự triển khai authentication, authorization hoặc CSRF protection**. Nếu endpoint dùng bearer tokens, vẫn phải xác minh token. Nếu dùng session cookie để thay đổi dữ liệu, phải đánh giá CSRF đầy đủ.

### Khi có Spring Security

Spring Security có thể xử lý requests **trước khi controller chạy**. Cần cấu hình tích hợp CORS vào security filter chain theo phiên bản sử dụng để preflight được xử lý phù hợp và không bị authentication middleware chặn sai tầng.

Ví dụ Spring Security 6/Spring Boot 3 với một nguồn cấu hình CORS rõ ràng:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
import org.springframework.web.cors.CorsConfigurationSource;

@Configuration
public class ApiCorsPolicy {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration policy = new CorsConfiguration();
        policy.setAllowedOrigins(List.of(
            "https://app.example.test",
            "https://admin.example.test"
        ));
        policy.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "DELETE", "OPTIONS"
        ));
        policy.setAllowedHeaders(List.of(
            "Content-Type", "Authorization", "If-Match"
        ));
        policy.setExposedHeaders(List.of(
            "ETag", "Retry-After", "X-Request-ID"
        ));
        policy.setAllowCredentials(true);
        policy.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", policy);
        return source;
    }
}
```

Security filter chain nên **bật tích hợp CORS phù hợp**, ví dụ với cấu hình dự án:

```java
// Minh họa một đoạn cấu hình trong SecurityFilterChain:
http.cors(org.springframework.security.config.Customizer.withDefaults());

// Không tắt CSRF hoặc mở tất cả routes chỉ để "hết lỗi CORS".
// Phải cấu hình authentication, authorization và CSRF theo mô hình API.
```

Hai ví dụ là **hai cách cấu hình trong những ngữ cảnh khác nhau**, không hướng dẫn copy cả hai vào một project để tạo policy trùng lặp. Chọn cấu hình thống nhất với cách Spring Security/MVC triển khai trong ứng dụng, kiểm tra gateway phía trước và test response thật.

## 21. JavaScript Fetch: đọc response khi được CORS cho phép

### API công khai dùng token? Không phải lúc nào cũng cần cookie

Ví dụ đọc một public endpoint không gửi credentials:

```js
async function fetchCatalog() {
  let response;
  try {
    response = await fetch('https://api.example.test/v1/products', {
      method: 'GET',
      credentials: 'omit',
      headers: { Accept: 'application/json' }
    });
  } catch (error) {
    // Có thể là CORS, DNS/TLS, CSP, mixed content, abort...
    // Không có Response HTTP cho JS đọc để kết luận status.
    return { kind: 'no_readable_response', detail: String(error) };
  }

  if (!response.ok) {
    return { kind: 'http_error', status: response.status };
  }

  const type = response.headers.get('Content-Type') || '';
  if (!type.includes('application/json')) {
    return { kind: 'unexpected_content_type', type };
  }

  return { kind: 'success', data: await response.json() };
}
```

Fetch **không tự reject Promise chỉ vì HTTP status là `401`, `403`, `500` hoặc `503`**; khi browser cho đọc response, code dùng `response.ok`/`response.status` để phân loại. Còn khi CORS check thất bại, ứng dụng có thể **không có `Response` để đọc status**.

### API dùng cookie/session

```js
async function fetchAccount() {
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
  return { kind: 'success', account: await response.json() };
}
```

Đoạn code giả định endpoint trả JSON khi thành công, browser cho đọc response theo CORS và cookie policies phù hợp. Cần thêm `try/catch` ở caller để xử lý CORS/network errors vì `fetch` có thể reject trước khi có `response.status`.

### Không dùng `mode: 'no-cors'` để đọc JSON

```js
const response = await fetch('https://api.example.test/private', {
  mode: 'no-cors'
});

console.log(response.type);   // Thường là 'opaque'
console.log(response.status); // 0 với opaque response
```

**`status === 0` của opaque filtered response không phải HTTP status 0 từ server.** JavaScript không được đọc body/status/headers như response CORS được cấp phép. `no-cors` không phải công tắc vượt SOP.

## 22. Expose response headers: server quyết định JavaScript đọc được gì

Ngay cả khi CORS cho browser đọc response body, script **không mặc nhiên thấy mọi response header**.

Các CORS-safelisted response headers thông thường gồm `Cache-Control`, `Content-Language`, `Content-Length`, `Content-Type`, `Expires`, `Last-Modified` và `Pragma`.

Muốn đọc thêm `ETag`, `Retry-After` hoặc request ID, server có thể trả:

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
console.log(response.headers.get('ETag'));        // Đọc được nếu exposed
console.log(response.headers.get('X-Request-ID')); // Đọc được nếu exposed
```

Khi API trả `429` hoặc `503`:

```http
HTTP/1.1 503 Service Unavailable
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Retry-After
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Service temporarily unavailable","status":503}
```

`Retry-After: 30` nghĩa là **30 giây**, không phải 30 ms. Việc expose header không có nghĩa client được retry bất chấp method, idempotency hoặc tải server.

### `Set-Cookie` là trường hợp đặc biệt

Trong browser Fetch, `Set-Cookie` là **forbidden response-header name** và **không được JS đọc** chỉ bằng cách thêm `Access-Control-Expose-Headers: Set-Cookie`. Việc browser có chấp nhận cookie hay không phụ thuộc credentials mode, cookie policy và các điều kiện liên quan; **không phải quyền đọc giá trị `Set-Cookie` từ `response.headers`**.

## 23. Cache: `Vary: Origin` không phải cơ chế phân quyền

Giả sử server kiểm tra `Origin` và phản hồi một ACAO khác nhau cho hai frontend:

```text
Origin: https://app.example.test
  -> Access-Control-Allow-Origin: https://app.example.test

Origin: https://admin.example.test
  -> Access-Control-Allow-Origin: https://admin.example.test
```

Nếu response được HTTP cache lưu và **tái sử dụng mà không xét `Origin`**, client của một frontend có thể nhận biến thể với ACAO sai của frontend khác.

Server nên cân nhắc:

```http
Vary: Origin
```

Nếu preflight response còn thay đổi theo requested method/headers, có thể cân nhắc:

```http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

`Vary` giúp cache hiểu các request headers dùng để chọn response. Tuy vậy:

- **`Vary: Origin` không thay authentication/authorization**.
- Một API có dữ liệu cá nhân vẫn cần bảo vệ shared caches, ví dụ `Cache-Control: private` hoặc `no-store` theo hoàn cảnh.
- `Access-Control-Max-Age` cho preflight cache **khác** HTTP representation freshness.
- Response wildcard ACAO `*` giống nhau cho mọi Origin có thể không cần `Vary: Origin` nếu representation/chính sách không thay đổi theo Origin.

### CORS không ngăn server trả nhầm dữ liệu

Nếu backend có lỗi phân quyền, browser CORS chỉ là một lớp hạn chế đọc giữa web origins, **không khắc phục lỗi nghiệp vụ**. Client ngoài browser, một script chạy trong trusted origin bị XSS hoặc người dùng không được phân quyền vẫn có thể gây rủi ro. Đừng dùng `Vary`, ACAO hoặc `Sec-Fetch-Site` thay thế kiểm tra quyền resource.

## 24. Redirects, request body và những lần gửi lại

Giả sử `POST /api/orders` từ `https://app.example.test` đi đến gateway rồi nhận redirect:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api-v2.example.test/api/orders
Content-Length: 0

```

`307` yêu cầu giữ nguyên method khi client tự theo redirect; điều này có thể dẫn đến việc **phát lại `POST` và body** sang origin khác. Browser sẽ áp dụng các quy tắc redirect/CORS, và chính sách gửi credentials/authorization cũng phải được xét.

**Không nên dùng redirect đến host bất kỳ để di chuyển request có credential hoặc body nhạy cảm** nếu chưa kiểm tra đích. Với browser Fetch, `redirect: 'error'` có thể dùng khi ứng dụng muốn từ chối redirect thay vì đợi nó đã xảy ra rồi xem `response.redirected`.

### Timeout/CORS error không khẳng định thao tác chưa thực hiện

```text
Browser POST /orders --> Gateway --> Order Service
                                      |
                                      +--> Ghi đơn thành công
Gateway trả response thiếu ACAO hoặc hết timeout
Browser không đọc được response hoặc thấy 504
```

Client **không thể chắc chắn** trạng thái đơn hàng chỉ từ CORS error hoặc `504 Gateway Timeout`. Retry một `POST` có thể tạo đơn trùng. Hợp đồng API nên có idempotency key hoặc endpoint tra cứu outcome khi phù hợp.

## 25. Kiểm tra với `curl`: nhìn HTTP headers, không mô phỏng browser hoàn toàn

Các địa chỉ `example.test` sau đây là ví dụ, không phải endpoint có thể gọi thật. Chỉ thay bằng địa chỉ trong môi trường thử nghiệm bạn được phép sử dụng.

### Trường hợp origin nằm trong allowlist

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  -H 'Accept: application/json' \
  https://api.example.test/v1/products
```

Phản hồi minh họa:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

{"items":[]}
```

### Origin không có trong allowlist

```bash
curl -i \
  -H 'Origin: https://untrusted.example.org' \
  https://api.example.test/v1/products
```

Server có thể trả dữ liệu HTTP nhưng **không cấp ACAO** cho origin này, hoặc chủ động từ chối theo chính sách riêng. **Curl vẫn có thể hiển thị body dù browser Fetch không được phép đọc**.

### Mô phỏng preflight

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/v1/products/42
```

Trường mong đợi theo ví dụ:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**Không xem curl kiểm tra được toàn bộ chính sách CORS**: curl không áp dụng browser SOP/CORS preflight cache, credentials restrictions và JavaScript response filtering. Hãy kiểm chứng lại bằng DevTools.

## 26. Java `HttpClient`: đọc được response không chứng minh browser CORS đúng

Ví dụ Java 11+:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class OriginDiagnosticClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/v1/products"))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP status = " + response.statusCode());
        System.out.println("Body = " + response.body());
    }
}
```

`java.net.http.HttpClient` không thực thi browser SOP/CORS để chặn Java code đọc response theo cách của `fetch()`. Nhưng nó vẫn chịu DNS/TCP/TLS, HTTP semantics và authentication/authorization của API.

**Server không được cho phép truy cập dữ liệu chỉ vì request có `Origin` thuộc allowlist**, bởi client Java/curl có thể tự tạo header và đọc response ngay cả khi không có ACAO.

## 27. DevTools: chẩn đoán `Origin` và quyết định CORS từng bước

Khi browser báo *blocked by CORS policy*, mở **Network** và **Console**, rồi kiểm tra:

| Cần xem | Câu hỏi |
|---|---|
| **Trang khởi tạo** | `window.location.origin` là gì? Có iframe/sandbox/opaque origin không? |
| **Request URL** | Sau khi resolve/redirect, scheme, host, port đích là gì? |
| **Request `Origin`** | Browser gửi `https://app...`, `null` hay không có? |
| **`Host` / `:authority`** | Đích thực của request là gateway/backend nào? |
| **Preflight `OPTIONS`** | Có `Access-Control-Request-Method`/`Headers` không? |
| **Preflight response** | Status 2xx? ACAO/ACAM/ACAH/ACAC đúng không? |
| **Actual response** | Status/body thật? ACAO có đúng cho origin khởi tạo không? |
| **Credentials** | `credentials`, cookie Domain/Path/SameSite/Secure, ACAO/ACAC? |
| **Exposed headers** | `ETag`/`Retry-After`/`X-Request-ID` có được expose? |
| **Cache** | `Vary: Origin` và Cache-Control có hợp lý? |
| **Redirect chain** | Có đổi origin/HTTP scheme hoặc phát lại body không? |
| **Các lỗi khác** | CSP `connect-src`, mixed content, TLS, DNS, abort, timeout? |

### Trường hợp A — HTTP `200` nhưng thiếu ACAO

Server trả response thành công, browser **không cho script đọc** theo CORS. Cần sửa cấu hình CORS cho origin được phép; **không đổi `200` thành `403` chỉ để chữa lỗi browser**.

### Trường hợp B — Preflight bị chặn bởi auth middleware

Network có `OPTIONS` trả `401`/`403` thiếu CORS permission, request `PUT` chính **chưa được gửi** theo luồng preflight thất bại. Kiểm tra thứ tự gateway/security/CORS và policy preflight.

### Trường hợp C — `401` có ACAO hợp lệ

JavaScript thấy `response.status === 401`; đây là **authentication failure**, không phải CORS failure. Xử lý `WWW-Authenticate`/quy trình đăng nhập theo hợp đồng.

### Trường hợp D — HTTP `500` không có ACAO

Tầng error handler/gateway có thể trả `500` nhưng frontend chỉ thấy Fetch/CORS error. Cần **điều tra lỗi server** và nếu muốn frontend đọc status/body, cấu hình ACAO phù hợp **cả trên error paths**.

### Trường hợp E — Fetch bị reject mà không có HTTP response

`TypeError: Failed to fetch` còn có thể do TLS/DNS, CSP, mixed content, request abort hoặc network failure. **Không suy ra status `500`, `502` hoặc `504` chỉ từ exception**. Kết hợp Network timing, gateway logs và trace IDs.

## 28. Những hiểu nhầm phổ biến

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “`Origin` là URL API đích.” | `Origin` mô tả nguồn khởi tạo; `Host`/`:authority` mô tả đích. |
| “`Origin` chứa đường dẫn trang.” | Serialized origin HTTP(S) gồm scheme, host, port; không có path/query. |
| “`Origin` chứng minh user đã đăng nhập.” | Không; cần authentication và authorization riêng. |
| “Request không có `Origin` chắc chắn same-origin.” | Thiếu header không cho phép suy kết luận đó. |
| “`Origin: null` nghĩa là localhost đáng tin cậy.” | Có thể là opaque origin; không nên mặc định cho phép. |
| “JavaScript browser tự đặt `Origin` bất kỳ.” | `Origin` là forbidden request-header name của Fetch trong browser. |
| “Không thể giả `Origin`.” | Client ngoài browser có thể tự phát header này. |
| “Máy chủ bắt buộc trả `403` khi CORS không cho phép.” | CORS check do browser áp dụng; server có thể không phát ACAO hoặc từ chối theo policy riêng. |
| “Thiếu ACAO thì server chưa xử lý request.” | Một số requests được gửi/xử lý trước khi browser chặn đọc. |
| “ACAO có thể là danh sách origins phân tách dấu phẩy.” | ACAO dùng một origin phù hợp hoặc wildcard theo quy tắc. |
| “CORS allowlist chỉ cần so hostname.” | Phải xét **scheme, host, port** của origin. |
| “Hai subdomain same-site thì CORS tự cho phép.” | CORS dựa vào origin, không vào việc cùng site. |
| “Preflight `OPTIONS` phải có cookie mới được cho phép.” | Preflight thông thường không mang credentials; auth của request chính vẫn riêng. |
| “Preflight `204` nghĩa là `PUT` sẽ thành công.” | Chỉ cho biết các điều kiện CORS tiền kiểm phù hợp. |
| “`Access-Control-Allow-Methods` cấp quyền sửa tài nguyên.” | Không; backend vẫn phải phân quyền. |
| “`Authorization` có token thì khỏi cần preflight.” | Header `Authorization` thường kích hoạt preflight, token cần server xác minh. |
| “GET không bao giờ preflight.” | `GET` có headers không safelisted có thể preflight. |
| “Mọi POST đều preflight.” | `POST` với safelisted headers/content type có thể gửi trực tiếp. |
| “`Access-Control-Allow-Origin: *` cho phép Fetch `credentials: include`.” | Browser không chấp nhận wildcard ACAO cho credentialed CORS response. |
| “`credentials: include` bảo đảm cookie đến API.” | Cookie policies/partitioning/third-party restrictions vẫn áp dụng. |
| “`Vary: Origin` thay phân quyền.” | `Vary` phục vụ cache, không phải auth. |
| “`Access-Control-Expose-Headers` đọc được `Set-Cookie`.” | `Set-Cookie` là forbidden response-header name. |
| “CORS chặn được mọi CSRF.” | Một số requests vẫn được gửi, có thể có side effects; cần CSRF controls. |
| “CORS có ở HTTP/1.1 nhưng không có HTTP/2.” | Ý nghĩa CORS không thay đổi theo phiên bản HTTP. |
| “`no-cors` giúp đọc JSON.” | Thường nhận opaque response không đọc được body/status thực. |
| “Curl đọc được body chứng minh browser CORS đúng.” | Curl không áp dụng SOP/CORS như browser. |
| “Chỉ cần cấu hình controller là đủ cho mọi response.” | Gateway/security/error handler cũng có thể phát response. |

## 29. Tình huống tự luyện và đáp án

**Tình huống 1 — Xác định header.** Browser ở `https://app.example.test` gọi `https://api.example.test/v1`. `Host` và `Origin` là gì trong request HTTP/1.1 điển hình?

**Đáp án:** `Host: api.example.test` là đích; `Origin: https://app.example.test` là nguồn khởi tạo.

**Tình huống 2 — Thiếu `Origin`.** Server nhận `GET` không có `Origin`. Có kết luận browser gọi same-origin được không?

**Đáp án:** **Không.** Có thể là client ngoài browser hoặc kiểu request không phát `Origin`.

**Tình huống 3 — Port khác.** `http://localhost:5173` gọi API `http://localhost:8080`. Origin có giống nhau không?

**Đáp án:** **Không**, khác port dù cùng host/máy.

**Tình huống 4 — Giá trị ACAO.** Browser gửi `Origin: https://app.example.test`; API trả `Access-Control-Allow-Origin: https://example.test`. Chấp nhận không?

**Đáp án:** **Không** chỉ vì cùng domain cha; ACAO cần khớp origin thực tế.

**Tình huống 5 — Danh sách ACAO.** Server trả `Access-Control-Allow-Origin: https://a.example.test, https://b.example.test`. Có hợp lệ để cho phép hai origins không?

**Đáp án:** **Không.** Kiểm tra allowlist và trả **một** serialized origin phù hợp.

**Tình huống 6 — GET công khai bị CORS block.** Server trả `200` JSON cho origin chưa được cho phép, không ACAO. Request đã đến server chưa?

**Đáp án:** **Có thể đã đến và được xử lý**; browser không cho JavaScript đọc response.

**Tình huống 7 — Không có preflight.** Một `POST` form safelisted có thể được gửi cross-origin trước khi browser kiểm tra CORS không?

**Đáp án:** **Có thể**, nếu đáp ứng điều kiện request; vì vậy cần CSRF protection cho thao tác ghi.

**Tình huống 8 — PUT JSON.** Browser gửi `PUT` với `Content-Type: application/json` và `Authorization`. Vì sao có `OPTIONS`?

**Đáp án:** Browser đang thực hiện **CORS preflight** để kiểm tra origin, method và request headers.

**Tình huống 9 — Preflight `204`.** Server chấp nhận preflight rồi request `PUT` nhận `403`. Có mâu thuẫn không?

**Đáp án:** **Không.** CORS cho phép browser thực hiện/request headers, backend vẫn từ chối theo authorization policy.

**Tình huống 10 — Middleware chặn OPTIONS.** `OPTIONS` trả `401` vì thiếu cookie. Tại sao đây là vấn đề?

**Đáp án:** Preflight thông thường không mang credentials; browser có thể không gửi request chính nếu preflight không qua.

**Tình huống 11 — Bearer token.** `Authorization` trong request chứng minh client có quyền sử dụng `PUT`?

**Đáp án:** **Không.** Server phải xác minh token, scope và quyền tài nguyên; CORS không thay thế điều đó.

**Tình huống 12 — Credentialed CORS.** `credentials: 'include'` với ACAO `*` và ACAC `true` có đọc body được không?

**Đáp án:** **Không.** Wildcard ACAO không hợp lệ cho credentialed Fetch.

**Tình huống 13 — Cookie không tới.** API có ACAO/ACAC hợp lệ nhưng không thấy cookie. Bước tiếp?

**Đáp án:** Kiểm tra `credentials`, Domain/Path, Secure, SameSite, expiry và browser privacy/partitioning policies.

**Tình huống 14 — `Origin: null`.** Hai sandboxed iframes khác nhau cùng gửi `Origin: null`. Có chứng minh chúng cùng origin?

**Đáp án:** **Không.** Opaque origins có thể khác nhau nhưng serialize giống `null`.

**Tình huống 15 — Java client.** Một `curl` gửi `Origin: https://app.example.test` và đọc response. Header có chứng minh request từ browser của app không?

**Đáp án:** **Không.** Client ngoài browser có thể tự gắn `Origin`; server vẫn phải auth và phân quyền.

**Tình huống 16 — CSRF từ subdomain.** `https://promo.example.test` và `https://account.example.test` có thể cùng site. Có nên bỏ CSRF check vì `Sec-Fetch-Site: same-site`?

**Đáp án:** **Không.** Same-site không đồng nghĩa trusted; một subdomain bị chiếm quyền có thể gây request nguy hiểm.

**Tình huống 17 — CORS response lỗi.** Java controller trả `422` với thông tin validation nhưng gateway không phát ACAO. Frontend có thể đọc body lỗi?

**Đáp án:** **Không chắc.** Browser có thể chặn response vì CORS; kiểm tra tầng phát lỗi và chính sách headers.

**Tình huống 18 — `Retry-After`.** API trả `429` với ACAO đúng và `Retry-After` nhưng JavaScript đọc header ra `null`. Vì sao?

**Đáp án:** Có thể thiếu `Access-Control-Expose-Headers: Retry-After`; header đó không thuộc CORS-safelisted response headers.

**Tình huống 19 — `Set-Cookie`.** Thêm `Access-Control-Expose-Headers: Set-Cookie` có giúp browser JS đọc cookie từ response headers?

**Đáp án:** **Không.** `Set-Cookie` là forbidden response-header name trong Fetch.

**Tình huống 20 — Cache.** Hai origins được allowlist nhận ACAO khác nhau, CDN chỉ cache theo URL. Rủi ro và xử lý?

**Đáp án:** Có thể reuse biến thể ACAO sai; cần `Vary: Origin`/cache policy đúng, và bảo vệ dữ liệu cá nhân riêng.

**Tình huống 21 — Response gateway.** Gateway tạo `504` thiếu ACAO, frontend chỉ thấy Fetch/CORS error. Có chắc backend chưa chạy `POST` không?

**Đáp án:** **Không.** Upstream có thể đã thực hiện nghiệp vụ. Cần kiểm tra logs, idempotency/outcome.

**Tình huống 22 — `no-cors`.** Script dùng `mode: 'no-cors'` và thấy `response.status === 0`. Server có trả status HTTP 0 không?

**Đáp án:** **Không.** Đây có thể là opaque filtered response, không cung cấp HTTP status thực tế cho JS.

**Tình huống 23 — Same-origin request.** Trang và API cùng `https://app.example.test:443` sau chuẩn hóa. Có nhất thiết phải trả ACAO để browser đọc `fetch('/api')` không?

**Đáp án:** **Không**, same-origin Fetch thông thường không cần CORS permission để đọc response.

**Tình huống 24 — CORS policy khác auth policy.** Server cho ACAO với `https://app.example.test`, user bị thiếu quyền xóa dữ liệu. Phản ứng đúng?

**Đáp án:** Server vẫn trả lỗi phù hợp như `403 Forbidden`; CORS chỉ có thể giúp frontend đọc lỗi, không nâng quyền user.

## 30. Checklist cho người triển khai và vận hành API

1. **Xác định origin của trang và URL đích.** So scheme, host, port sau chuẩn hóa; khác port/subdomain là cross-origin.
2. **Hiểu `Origin` đang nói về nguồn tạo request**, không phải host đích; đừng nhầm với `Host` hoặc `Referer`.
3. **Đừng dùng sự tồn tại/vắng mặt của `Origin` làm authentication.** Client ngoài browser có thể giả header hoặc không gửi.
4. **Chỉ cho phép exact origins tin cậy**, trừ khi có mô hình cấp quyền subdomain/tenant chặt chẽ.
5. **Không phản chiếu mọi `Origin` tùy ý**, đặc biệt khi bật credentials.
6. **Đáp ứng ACAO đúng một serialized origin hoặc wildcard hợp lệ**, không phát danh sách origins ngăn bằng dấu phẩy.
7. **Không cấp ACAO wildcard cho credentialed Fetch.** Khi cần cookie/session, dùng origin cụ thể và ACAC `true` trong chính sách phù hợp.
8. **Đối với preflight**, xác minh `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`.
9. **Không yêu cầu session cookie trong preflight thông thường.** Tích hợp CORS trước tầng auth thích hợp, còn request chính vẫn cần auth/CSRF.
10. **Không cho rằng preflight thành công là thao tác đã được phép về nghiệp vụ.**
11. **Kiểm tra CORS trên actual response**, kể cả response lỗi do gateway/security filter tạo.
12. **Expose response headers cần thiết** như ETag/Retry-After/request ID; không cố expose Set-Cookie.
13. **Cấu hình `Vary: Origin` và cache thích hợp** khi ACAO động; ngăn dữ liệu riêng tư lọt shared cache.
14. **Đừng coi CORS là CSRF protection.** Request có thể gây tác dụng phụ trước khi browser kiểm tra quyền đọc.
15. **Dùng `SameSite`, CSRF tokens, Origin/Referer và Fetch Metadata** như các controls phối hợp theo rủi ro.
16. **Không mặc định tin `Origin: null`.** Xử lý opaque origins và missing Origin minh bạch.
17. **Phân biệt status HTTP, CORS failure và network/TLS/CSP timeout.** Fetch reject không cung cấp một HTTP status cụ thể.
18. **Kiểm tra redirect chain và khả năng phát lại request body**, đặc biệt với POST/PUT nhạy cảm.
19. **Nếu dùng Java Spring**, xác định một nguồn CORS policy thống nhất với Spring Security/gateway.
20. **Dùng curl/Java để quan sát HTTP, rồi xác minh trong browser** qua Network/Console và logs theo request ID.

**Kết luận:** `Origin` giúp server nhận diện **nguồn khởi tạo request theo giao thức web** và chọn **CORS policy phù hợp**. Server có thể cho browser đọc response bằng **`Access-Control-Allow-Origin`**, quyết định preflight với methods/headers và hỗ trợ credentials khi cấu hình đúng. Tuy nhiên, **CORS chỉ kiểm soát quyền đọc response trong browser**; server vẫn phải tự quyết định **có xử lý request và có cấp quyền truy cập dữ liệu/nghiệp vụ hay không** bằng authentication, authorization, CSRF protection, validation và các chính sách độc lập. Hiểu đúng từng bước sẽ giúp tránh mở quyền quá rộng, chẩn đoán lỗi chính xác và xây dựng HTTP client–server an toàn.

### Tài liệu tham khảo

- [WHATWG Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): `Origin`, CORS preflight, credentials, header checks và response filtering.
- [WHATWG Fetch Standard — Forbidden request-header name](https://fetch.spec.whatwg.org/#forbidden-header-name): giới hạn browser JavaScript với `Origin` và một số headers.
- [RFC 6454 — The Web Origin Concept](https://www.rfc-editor.org/rfc/rfc6454.html): định nghĩa origin và request header `Origin`.
- [WHATWG URL Standard — Origin](https://url.spec.whatwg.org/#origin): serialization/canonicalization của URL origin.
- [WHATWG HTML Standard — Origin](https://html.spec.whatwg.org/multipage/browsers.html#origin): tuple/opaque origins và ngữ cảnh tài liệu.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): method, request headers, status và response semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Vary`, freshness, private cache và response reuse.
- [MDN — Origin header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Origin): ý nghĩa và các tình huống browser gửi `Origin`.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): ACAO, credentials, preflight và debug.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): phân biệt cross-origin reads, writes và embeds.
- [Spring Security — CORS Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): phối hợp CORS với security filter chain ở ứng dụng Java.
