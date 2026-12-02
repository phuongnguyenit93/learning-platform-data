# Expose-Headers và các trường phản hồi mà mã trình duyệt được đọc

Một API trả `200 OK`, JSON và header `ETag: "product-v7"`. Trong tab **Network** của trình duyệt, developer nhìn thấy ETag rất rõ. Tuy vậy, đoạn code sau có thể in ra `null`:

```js
const response = await fetch('https://api.example.test/v1/products/42');
console.log(response.status);              // 200
console.log(await response.json());        // Đọc được JSON nếu CORS hợp lệ
console.log(response.headers.get('ETag')); // null nếu ETag chưa được expose
```

Điều gì đã xảy ra? **Trình duyệt có thể đã nhận header trên mạng nhưng không cho JavaScript đọc header đó theo CORS**. Để công bố thêm một số **response header names** cho mã chạy ở origin khác, máy chủ sử dụng:

```http
Access-Control-Expose-Headers: ETag, X-Request-ID
```

Đây là cơ chế **mở rộng danh sách những response headers mà mã JavaScript được đọc sau khi response vượt qua CORS check**. Nó **không cấp phép gửi request header**, **không sửa HTTP status**, **không bỏ qua authentication**, **không mở quyền đọc cookie `Set-Cookie`**, và **không thay `Access-Control-Allow-Origin`**.

Bài thuộc chương **Nguồn gốc và CORS** của mô-đun **HTTP request–response fundamentals**. Ta sẽ đi từ URL, origin, HTTP method, status, header và body đến cache, redirect, content negotiation, lỗi truyền tải, thực hành Fetch/XHR, Java Spring và công cụ dòng lệnh.

> **Câu nhớ nhanh:** ACAO cho **origin được đọc response**; **`Access-Control-Expose-Headers` (ACEH)** cho biết **được đọc thêm tên response header nào**. `Access-Control-Allow-Headers` (ACAH) lại phục vụ **tên request headers dự kiến** trong preflight; ba việc này khác nhau.

## 1. Vì sao đọc được JSON nhưng không đọc được ETag?

Xét frontend:

```text
Trang: https://app.example.test/dashboard
API:   https://api.example.test/v1/products/42
```

Hai URL có **khác host**, nên **cross-origin**, mặc dù thường cùng schemeful site. Đối với các URL HTTP(S), origin là bộ ba **scheme, hostname, port hiệu dụng**; path và query không thuộc origin.

Browser gửi:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: application/json

```

Server trả:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Content-Type: application/json
ETag: "product-v7"
X-Request-ID: req-481
Cache-Control: public, max-age=60

{"id":42,"name":"Bút mực"}
```

Khi ACAO và các điều kiện CORS khác hợp lệ, browser cho frontend đọc **status**, **body JSON** và những response headers **được CORS-safelist**. Tuy nhiên **`ETag` và `X-Request-ID` không nằm trong danh sách response headers được đọc sẵn**, nên `response.headers.get(...)` có thể trả `null`.

Server bổ sung:

```http
Access-Control-Expose-Headers: ETag, X-Request-ID
```

thì JavaScript có thể đọc hai tên trường đó trong response được phép theo CORS.

**Header nhìn thấy ở DevTools không đồng nghĩa header đã được phép truy cập từ `Response.headers`.** DevTools quan sát HTTP trao đổi; JavaScript nhận **filtered response** theo quy tắc Fetch.

## 2. Ba tầng quyền khác nhau trên một response

Hãy phân biệt:

| Tầng | Câu hỏi | Cơ chế |
|---|---|---|
| **HTTP** | Server trả status, headers và body gì? | HTTP/1.1, HTTP/2, HTTP/3 semantics |
| **CORS response access** | Script của origin khác có được nhận/đọc response không? | `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials` và CORS check |
| **CORS header exposure** | Script được đọc những **response header names** nào? | Bảy CORS-safelisted response headers cộng `Access-Control-Expose-Headers` hợp lệ |

Ví dụ một CORS response hợp lệ:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag, X-Request-ID
Content-Type: application/json
ETag: "v7"
X-Request-ID: req-481

{"ok":true}
```

Frontend có thể đọc `response.status` và JSON body **không cần expose tên riêng cho status/body**. ACEH chỉ tác động đến **khả năng đọc response headers** qua các API như `Response.headers` hoặc `XMLHttpRequest.getResponseHeader()`.

### ACEH không tự cho phép origin

Nếu server chỉ trả:

```http
HTTP/1.1 200 OK
Access-Control-Expose-Headers: ETag
ETag: "v7"
Content-Type: application/json

{"ok":true}
```

mà **không có ACAO hợp lệ**, browser có thể không cho JavaScript đọc cả response. **ACEH không thay ACAO** và không biến một CORS failure thành response có thể truy cập.

## 3. Bảy CORS-safelisted response headers

Theo WHATWG Fetch, với **CORS-filtered response**, các tên response headers **được phép đọc sẵn** thường là:

| Tên header | Nội dung điển hình | Ví dụ |
|---|---|---|
| **`Cache-Control`** | Quy tắc cache representation | `private, no-store` |
| **`Content-Language`** | Ngôn ngữ nội dung | `vi` |
| **`Content-Length`** | Độ dài content theo semantics HTTP | `248` |
| **`Content-Type`** | Media type của representation | `application/json; charset=utf-8` |
| **`Expires`** | Thời điểm hết freshness | `Wed, 02 Dec 2026 10:00:00 GMT` |
| **`Last-Modified`** | Validator thời điểm chỉnh sửa | `Sun, 29 Nov 2026 09:00:00 GMT` |
| **`Pragma`** | Trường cache cũ/compatibility | `no-cache` |

**Đúng bảy tên trên** là danh sách cần nhớ; đừng tự thêm `ETag`, `Location` hoặc `Retry-After` vào safelist chỉ vì chúng rất phổ biến.

### Không cần expose riêng cho `Content-Type`

```js
const response = await fetch('https://api.example.test/v1/products');
console.log(response.headers.get('Content-Type')); // Có thể đọc nếu header tồn tại và CORS đạt
```

Điều này không đồng nghĩa server **bắt buộc** trả `Content-Type`. Nếu không có header trong response, kết quả vẫn có thể là `null`.

### Response header có trong safelist vẫn có thể không hiện

Có ít nhất ba lý do dẫn đến `null`:

1. Server/proxy **không phát** header đó.
2. Fetch trả **opaque/filtered response** không cho script nhìn header.
3. Với header ngoài safelist, server **chưa expose** tên đó.

Không dùng một lần `headers.get(name) === null` để kết luận chắc chắn “server không gửi header”.

## 4. Cú pháp `Access-Control-Expose-Headers`

Response header ACEH chứa **danh sách tên response fields**:

```http
Access-Control-Expose-Headers: ETag, X-Request-ID, Retry-After
```

Ví dụ cho API tải từng phần:

```http
Access-Control-Expose-Headers: Content-Range, Accept-Ranges, ETag
```

Ví dụ cho API phân trang:

```http
Access-Control-Expose-Headers: Link, X-Total-Count
```

Các điểm cú pháp:

- Mỗi mục là **tên response header**, không phải giá trị.
- Tên HTTP headers **không phân biệt hoa/thường**. `etag` và `ETag` là cùng tên trường.
- Có thể liệt kê nhiều tên phân tách bằng dấu phẩy theo cú pháp field list.
- **Không thêm dấu hai chấm/giá trị** vào từng mục trong ACEH.
- Một giá trị `*` có ý nghĩa wildcard **tùy credentials mode**; không phải lúc nào cũng tương đương “mọi headers”.
- Những headers **forbidden** đối với Fetch vẫn không được JS đọc dù liệt kê trong ACEH.

### Ví dụ sai và đúng

```http
# SAI: đây là nội dung header thật, không phải danh sách tên.
Access-Control-Expose-Headers: ETag: "v7", Retry-After: 30
```

```http
# ĐÚNG: chỉ liệt kê header names.
Access-Control-Expose-Headers: ETag, Retry-After
```

Server vẫn gửi `ETag: "v7"`, `Retry-After: 30` **ở các header fields riêng** nếu những dữ liệu đó cần thiết.

## 5. Thực hành cơ bản: đọc `ETag` và `X-Request-ID`

### Request

```js
async function loadProduct(id) {
  const response = await fetch(
    'https://api.example.test/v1/products/' + encodeURIComponent(id),
    { headers: { Accept: 'application/json' } }
  );
  if (!response.ok) {
    throw new Error('HTTP ' + response.status);
  }
  return {
    product: await response.json(),
    etag: response.headers.get('ETag'),
    requestId: response.headers.get('X-Request-ID')
  };
}
```

### Response

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag, X-Request-ID
Vary: Origin
Content-Type: application/json
ETag: "product-v7"
X-Request-ID: req-481
Cache-Control: private, no-store

{"id":42,"name":"Bút mực"}
```

Khi response CORS hợp lệ, JavaScript có thể nhận:

```js
{
  product: { id: 42, name: 'Bút mực' },
  etag: '"product-v7"',
  requestId: 'req-481'
}
```

**ETag bao gồm dấu ngoặc kép** trong serialized entity tag. Không tự loại dấu ngoặc khi dùng lại trong `If-Match`; server cần nhận validator theo cú pháp HTTP.

> Trong ví dụ này, `Cache-Control: private, no-store` chỉ minh họa lựa chọn không lưu dữ liệu riêng vào cache; với dữ liệu catalog công khai, server có thể chọn chính sách cache khác. **ACEH không phải công tắc cache**.

## 6. ACEH khác `Access-Control-Allow-Headers` ở chiều dữ liệu

Đây là nhầm lẫn cần loại bỏ:

| Header | Nằm ở đâu? | Mục đích |
|---|---|---|
| **`Access-Control-Request-Headers`** | Preflight **request** | Browser nêu **tên request headers** sẽ gửi |
| **`Access-Control-Allow-Headers`** | Preflight **response** | Server cho phép **request header names** đó |
| **`Access-Control-Expose-Headers`** | **Actual CORS response** | Server cho phép JS đọc thêm **response header names** |

Ví dụ frontend muốn dùng ETag để tránh ghi đè dữ liệu:

1. `GET` trả `ETag: "product-v7"` và ACEH cho phép JS **đọc ETag từ response**.
2. Frontend gửi `PUT` với **request header** `If-Match: "product-v7"`.
3. Vì `PUT` và `If-Match` không CORS-safelisted, browser thường gửi preflight với `Access-Control-Request-Headers: if-match, content-type`.
4. Server dùng **`Access-Control-Allow-Headers: If-Match, Content-Type`** để cho phép **gửi hai tên request headers**.
5. Backend xử lý `If-Match` trên **actual PUT**, có thể trả `200` hoặc `412 Precondition Failed`.

**ACEH không cấp quyền gửi `If-Match`. ACAH không làm `ETag` đọc được.** Hai headers nằm ở hai hướng khác nhau của HTTP.

## 7. Full flow: `GET` nhận ETag, `PUT` gửi If-Match

```mermaid
sequenceDiagram
    participant F as Frontend JS
    participant B as Browser
    participant A as API
    F->>B: GET /products/42
    B->>A: GET + Origin
    A-->>B: 200 + ETag + ACAO + ACEH
    B-->>F: JSON và ETag đọc được
    F->>B: PUT JSON + If-Match
    B->>A: OPTIONS + Origin + ACRM/ACRH
    A-->>B: 204 + ACAO/ACAM/ACAH
    B->>A: PUT + If-Match + JSON
    alt ETag vẫn khớp
        A-->>B: 200 + ETag mới + ACAO/ACEH
        B-->>F: Cập nhật thành công
    else ETag đã cũ
        A-->>B: 412 + ACAO
        B-->>F: Precondition failed
    end
```

### Bước A — GET

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: application/json

```

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag
ETag: "product-v7"
Content-Type: application/json

{"id":42,"name":"Bút mực"}
```

### Bước B — Preflight cho PUT

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type, if-match

```

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Content-Type, If-Match
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

### Bước C — Actual PUT

```http
PUT /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
If-Match: "product-v7"
Content-Type: application/json

{"name":"Bút mực xanh"}
```

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag
ETag: "product-v8"
Content-Type: application/json

{"id":42,"name":"Bút mực xanh"}
```

**Điểm học thuật:** `If-Match` dùng validator mạnh theo quy tắc HTTP; không dùng weak ETag như một validator mạnh cho phép ghi. Actual PUT cần authentication/authorization và kiểm tra tài nguyên độc lập với CORS.

## 8. `ETag`, `Last-Modified` và conditional requests

`Last-Modified` là **CORS-safelisted response header**, nên có thể được JS đọc mà không cần ACEH nếu header thực sự có mặt và CORS đạt. Ngược lại, **`ETag` không safelisted** và thường phải expose.

| Validator | Response header | Được CORS-safelist? | Request tái kiểm tra |
|---|---|---|---|
| Entity tag | `ETag` | **Không** | `If-None-Match`, `If-Match` |
| Thời điểm sửa đổi | `Last-Modified` | **Có** | `If-Modified-Since`, `If-Unmodified-Since` |

Ví dụ:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag
ETag: "catalog-v17"
Last-Modified: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: private, max-age=60
Content-Type: application/json

{"items":[]}
```

JavaScript có thể đọc cả `ETag` và `Last-Modified` sau khi ACAO hợp lệ. Với request có điều kiện:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v17"

```

API có thể trả `304 Not Modified` nếu representation chưa đổi. Tuy nhiên **browser HTTP cache có thể tự thực hiện revalidation và trả một response đã ghép từ cache cho Fetch**, nên `response.status` mà ứng dụng thấy không nhất thiết luôn là `304`. Phân biệt *HTTP trao đổi trong Network* và *Response được Fetch cung cấp cho JS*.

Nếu script **tự đặt** `If-None-Match` trên cross-origin Fetch, header đó không CORS-safelisted và có thể kích hoạt preflight; đừng hiểu “đọc ETag bằng ACEH” sẽ tự cho phép gửi mọi conditional request header.

## 9. `Retry-After` khi API trả `429` hoặc `503`

Ứng dụng thường muốn đọc thời điểm retry sau rate limiting hoặc bảo trì. `Retry-After` **không** nằm trong bảy CORS-safelisted response headers.

```http
HTTP/1.1 429 Too Many Requests
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Retry-After, X-Request-ID
Retry-After: 30
X-Request-ID: req-429
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Rate limit reached","status":429}
```

Frontend:

```js
const response = await fetch('https://api.example.test/v1/search');

if (response.status === 429) {
  const retryAfter = response.headers.get('Retry-After');
  console.log('Retry-After:', retryAfter); // "30" nếu được expose
}
```

### Giá trị `Retry-After` có hai dạng

| Giá trị | Ý nghĩa |
|---|---|
| `Retry-After: 30` | Chờ khoảng **30 giây**, không phải 30 ms |
| `Retry-After: Wed, 02 Dec 2026 10:00:00 GMT` | Thời điểm HTTP-date để cân nhắc gửi lại |

Không tự retry mọi `POST` hoặc `PUT` khi thấy `429`/`503`: cần xét **idempotency, khả năng request đã gây side effect, chính sách backoff, jitter và giới hạn retry**. ACEH chỉ giúp **đọc header**, không quyết định retry có an toàn hay không.

### Ví dụ parser tối giản

```js
function secondsUntilRetry(value, nowMillis = Date.now()) {
  if (value == null) return null;
  const raw = value.trim();
  if (/^[0-9]+$/.test(raw)) {
    const seconds = Number(raw);
    return Number.isSafeInteger(seconds) ? seconds : null;
  }
  const time = Date.parse(raw);
  return Number.isNaN(time) ? null : Math.max(0, Math.ceil((time - nowMillis) / 1000));
}
```

Đây chỉ là parser hướng dẫn. Ứng dụng production còn cần giới hạn delay, xử lý clock skew và chiến lược retry an toàn.

## 10. `Content-Range` và `Accept-Ranges` trong tải từng phần

Với một `GET` mang `Range: bytes=0-499`, server có thể trả **`206 Partial Content`**:

```http
GET /files/video.bin HTTP/1.1
Host: media.example.test
Origin: https://app.example.test
Range: bytes=0-499

```

```http
HTTP/1.1 206 Partial Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Content-Range, Accept-Ranges, ETag
Accept-Ranges: bytes
Content-Range: bytes 0-499/2000
Content-Type: application/octet-stream
Content-Length: 500
ETag: "video-v4"

[500 byte nhị phân — ví dụ minh họa]
```

Browser có thể đọc `Content-Length` sẵn (vì safelisted). Nhưng `Content-Range`, `Accept-Ranges` và `ETag` cần ACEH nếu script cần lấy các giá trị đó.

```js
const response = await fetch('https://media.example.test/files/video.bin', {
  headers: { Range: 'bytes=0-499' }
});
console.log(response.status); // 206 nếu response được phép đọc
console.log(response.headers.get('Content-Length')); // "500" nếu tồn tại
console.log(response.headers.get('Content-Range'));  // "bytes 0-499/2000" nếu exposed
```

Một **single byte range** hợp lệ có thể là CORS-safelisted request header. Multi-range hoặc giá trị không safelisted có thể kích hoạt preflight. **Không suy “Range luôn miễn OPTIONS”**.

### `416 Range Not Satisfiable`

```http
HTTP/1.1 416 Range Not Satisfiable
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Content-Range
Content-Range: bytes */2000
Content-Length: 0

```

Nếu frontend cần biết kích thước representation để điều chỉnh yêu cầu tải, ACEH giúp nó đọc `Content-Range` của **response lỗi**. Điều kiện CORS của response `416` vẫn phải hợp lệ; ACEH không làm một HTTP `416` thành `206`.

## 11. Phân trang: `Link` và `X-Total-Count`

Một API có thể trả metadata phân trang:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Link, X-Total-Count
Link: </v1/products?page=3>; rel="next"
X-Total-Count: 245
Content-Type: application/json

{"items":[{"id":17,"name":"Sổ tay"}]}
```

Frontend:

```js
const response = await fetch('https://api.example.test/v1/products?page=2');
const items = await response.json();
const link = response.headers.get('Link');
const totalText = response.headers.get('X-Total-Count');
const total = totalText === null ? null : Number(totalText);
console.log({ items, link, total });
```

**`Link` và `X-Total-Count` không thuộc safelist**. Với `Link`, không nên viết parser chỉ tách chuỗi theo dấu phẩy mà không hiểu cú pháp của giá trị có thể chứa dấu phẩy hoặc tham số. Trong API thực tế, có thể chọn phân trang trong JSON body thay vì headers; việc chọn cách nào là vấn đề contract, không phải quyền CORS.

**Giá trị `X-Total-Count` không phải bằng chứng dữ liệu chính xác/tin cậy**: server có thể tính xấp xỉ, có phân quyền hoặc phân trang động. Mã client cần xử lý `null`, NaN và giá trị bất thường.

## 12. `Location` trên `201 Created` khác redirect

Server tạo một tài nguyên mới:

```http
HTTP/1.1 201 Created
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Location, ETag
Location: /v1/orders/481
ETag: "order-v1"
Content-Type: application/json

{"id":481,"status":"created"}
```

Frontend:

```js
const response = await fetch('https://api.example.test/v1/orders', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ productId: 42, quantity: 1 })
});

if (response.status === 201) {
  const location = response.headers.get('Location');
  console.log('New resource:', location);
}
```

`Location` trong `201` chỉ định tài nguyên mới tạo theo ngữ nghĩa HTTP; **không có nghĩa browser phải tự chuyển hướng**. Nếu muốn JavaScript đọc `Location` từ response CORS, cần expose tên đó.

### Khác với `3xx` redirect

```http
HTTP/1.1 302 Found
Location: https://api-v2.example.test/v1/orders
Content-Length: 0

```

Browser Fetch mặc định có thể **theo redirect tự động**, áp dụng các quy tắc CORS/credentials/redirect. `Access-Control-Expose-Headers: Location` ở một response trung gian **không bảo đảm JavaScript được quan sát Location của mỗi hop**. `Response.url` thông thường phản ánh URL cuối được cung cấp cho JS khi fetch thành công, không phải một API để đọc mọi `Location` trung gian.

Nếu ứng dụng cần kiểm soát redirect từ đầu, có thể dùng `redirect: 'error'` để **từ chối redirect**, thay vì chỉ kiểm tra `response.redirected` khi request đã có thể đến đích.

## 13. `Content-Disposition` và tên tệp tải xuống

API tải báo cáo:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Content-Disposition
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
Cache-Control: private, no-store

[nội dung PDF nhị phân — ví dụ minh họa]
```

JavaScript có thể đọc:

```js
const response = await fetch('https://api.example.test/reports/latest');
if (!response.ok) throw new Error('HTTP ' + response.status);
const disposition = response.headers.get('Content-Disposition');
const reportBlob = await response.blob();
console.log(disposition, reportBlob.size);
```

**`Content-Disposition` không safelisted** nên cần ACEH nếu script phải tự lấy tên tệp. Nếu chỉ muốn nhận blob với tên cố định do client đặt, không nhất thiết phải expose header này.

### Tránh những hiểu lầm khi xử lý filename

- `Content-Disposition` có thể có `filename` và `filename*`, với encoding/escaping cần parse đúng theo tiêu chuẩn; không luôn chỉ là một chuỗi sau dấu `=`.
- Tên tệp từ server là **dữ liệu không đáng tin cậy**: sanitize khi hiển thị/lưu, loại bỏ path traversal và ký tự nguy hiểm.
- Cho đọc `Content-Disposition` không tự cho phép nội dung được tải nếu **CORS body access** hoặc authentication không đạt.
- Response có `Content-Type: application/pdf` vẫn phải phù hợp với body thực; ACEH không làm body an toàn hay đúng định dạng.

## 14. `WWW-Authenticate` trên response `401`

API được bảo vệ có thể trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api", error="invalid_token"
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: WWW-Authenticate
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Authentication required","status":401}
```

Nếu CORS response hợp lệ:

```js
const response = await fetch('https://api.example.test/me', {
  headers: { Authorization: 'Bearer <access-token>' }
});

console.log(response.status); // 401
console.log(response.headers.get('WWW-Authenticate')); // Đọc được nếu exposed
```

`WWW-Authenticate` **không thuộc bảy headers safelisted**, nên expose nếu frontend thật sự cần đọc challenge. Nhưng nên tránh gửi **token, session secrets hoặc thông tin nội bộ** trong response headers hay lỗi chi tiết.

**Không nhầm HTTP `401 Unauthorized` với CORS failure.** Nếu ACAO hợp lệ, JavaScript đọc được `response.status === 401`. Nếu ACAO thiếu/sai, script có thể chỉ thấy Fetch rejection và không có `Response` để truy cập.

## 15. Rate-limit headers và request tracing

Một API có thể trả thêm các thông tin:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: RateLimit-Limit, RateLimit-Remaining, RateLimit-Reset, X-Request-ID
RateLimit-Limit: 100
RateLimit-Remaining: 73
RateLimit-Reset: 60
X-Request-ID: req-481
Content-Type: application/json

{"items":[]}
```

JavaScript:

```js
const response = await fetch('https://api.example.test/v1/products');
const remaining = response.headers.get('RateLimit-Remaining');
const requestId = response.headers.get('X-Request-ID');
console.log({ remaining, requestId });
```

Các tên `RateLimit-*` trong ví dụ cần được hiểu theo **hợp đồng/phiên bản chuẩn triển khai thực tế**; header do các hệ thống sử dụng có thể khác nhau (ví dụ `X-RateLimit-*`). Không suy rằng mọi server đều có các trường này.

**X-Request-ID chỉ là dữ liệu chẩn đoán**, không phải chứng thực hoặc mã token. Không đưa request ID chứa thông tin nhạy cảm hoặc cho phép dự đoán định danh nội bộ khi thiết kế public API.

### CORS expose có thể tăng khả năng quan sát

Expose headers hữu ích cho frontend và monitoring, nhưng hãy **chỉ expose những trường thật sự cần thiết**. Expose một response header chứa thông tin bí mật sẽ làm thông tin đó có thể được JS ở origin được cấp quyền đọc. **CORS permission không thay quyền truy cập vào nội dung nhạy cảm**.

## 16. ACEH wildcard `*`: khi nào có ý nghĩa “tất cả”?

Trong WHATWG Fetch, `Access-Control-Expose-Headers: *` có thể có **wildcard semantics** khi **credentials mode không phải `include`**:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Access-Control-Expose-Headers: *
Content-Type: application/json
ETag: "catalog-v1"
X-Request-ID: req-100

{"items":[]}
```

Với request non-credentialed thích hợp, wildcard có thể expose các response header names **ngoại trừ forbidden response-header names**.

### Khi `credentials: 'include'`

```js
const response = await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
```

Trong trường hợp này:

```http
Access-Control-Expose-Headers: *
```

**không được diễn giải là wildcard**; `*` được xử lý như **tên header literal** trong thuật toán tương ứng, chứ không mở mọi header. Muốn đọc ETag/Retry-After, liệt kê rõ:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: ETag, Retry-After
```

**Điều kiện xét là credentials mode**, không phải suy từ việc có nhìn thấy Cookie trên mạng hay không. Một request `credentials: 'include'` có thể bị browser chặn cookie do SameSite/privacy policy, nhưng wildcard ACEH vẫn không có nghĩa “mở tất cả”.

## 17. So sánh ACAO wildcard và ACEH wildcard

| Cấu hình | Credentials mode không phải `include` | Credentials mode `include` |
|---|---|---|
| `Access-Control-Allow-Origin: *` | Có thể cho đọc response nếu điều kiện khác đạt | **Không hợp lệ** cho credentialed CORS response |
| ACAO là exact origin phù hợp | Có thể cho đọc | Cần thêm ACAC `true` và các điều kiện khác |
| `Access-Control-Expose-Headers: *` | Wildcard cho response header names không forbidden | **Không phải wildcard**, chỉ literal `*` |
| `Access-Control-Expose-Headers: ETag` | Expose ETag | Expose ETag nếu toàn bộ CORS check đạt |
| `Access-Control-Expose-Headers: Set-Cookie` | Không cho đọc Set-Cookie | Không cho đọc Set-Cookie |

Không nhầm `Access-Control-Allow-Headers: *` với ACEH `*`: header đầu nói về **request names** trong preflight, header sau nói về **response names** JavaScript đọc được. `Authorization` còn có quy tắc đặc biệt trong Allow-Headers và thường cần khai báo tường minh.

### Exact origin phải khớp scheme, host, port

```http
Origin: https://app.example.test
```

phải được cho phép bằng ACAO phù hợp:

```http
Access-Control-Allow-Origin: https://app.example.test
```

Không dùng `https://example.test` hoặc `http://app.example.test` chỉ vì cùng tổ chức/tên miền. CORS không có quy tắc so “domain cha” thay cho exact origin.

## 18. `Set-Cookie`: vì sao expose vẫn không đọc được?

Đây là ngoại lệ bảo mật quan trọng. `Set-Cookie` là **forbidden response-header name** trong browser Fetch. Header này được browser xử lý qua cơ chế cookie, không được công bố cho JavaScript qua `Response.headers`.

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: Set-Cookie, ETag
Set-Cookie: sid=opaque-value; Path=/; Secure; HttpOnly; SameSite=None
ETag: "account-v3"
Content-Type: application/json

{"ok":true}
```

Frontend:

```js
const response = await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
console.log(response.headers.get('Set-Cookie')); // null
console.log(response.headers.get('ETag'));       // Có thể đọc nếu CORS hợp lệ
```

**Không có cách hợp lệ để “bật expose Set-Cookie” nhằm đọc cookie từ Fetch response headers**. Việc cookie có được browser chấp nhận/lưu/gửi hay không còn phụ thuộc credentials mode, `Domain`/`Path`/`Secure`/`SameSite`, expiry và third-party-cookie/partitioning policies.

### Các nhầm lẫn liên quan cookie

- `HttpOnly` hạn chế JavaScript đọc cookie qua `document.cookie`; không thay thế authentication/authorization.
- Cookie thuộc phạm vi host/domain/path, không phân chia theo port giống SOP.
- `SameSite=None; Secure` có thể cần cho một số cross-site cookie contexts, nhưng không bảo đảm third-party cookies luôn được browser cho phép.
- `credentials: 'include'` không buộc browser gửi cookie bất chấp policy.
- **`Access-Control-Expose-Headers` không thay thế `Access-Control-Allow-Credentials`**.

Với API cần xác thực cookie, phải phối hợp CORS với bảo vệ CSRF và phân quyền tài nguyên.

## 19. `Response.type` quyết định API script đang nhìn thấy dạng nào

Browser Fetch có khái niệm **filtered response**. Với JavaScript, điều này ảnh hưởng cả header access và khả năng đọc status/body.

| `response.type` | Ngữ cảnh thường gặp | Header access |
|---|---|---|
| **`basic`** | Same-origin response thông thường | Headers thường được đọc, ngoại trừ forbidden response-header names |
| **`cors`** | Cross-origin response đã vượt qua CORS | Chỉ safelisted và explicitly exposed headers (hoặc wildcard hợp lệ) |
| **`opaque`** | Một số request `mode: 'no-cors'` | Headers không hiện; status `0`; body không đọc được |
| **`opaqueredirect`** | Một số trường hợp `redirect: 'manual'` | Headers/status của redirect không được cung cấp như response thường |
| **`error`** | Một số response objects tổng hợp biểu diễn network error | Không phải HTTP response server đọc được |

### Ví dụ log đúng

```js
async function inspectResponse(url) {
  try {
    const response = await fetch(url);
    console.log('type:', response.type);
    console.log('status:', response.status);
    console.log('content-type:', response.headers.get('Content-Type'));
    console.log('etag:', response.headers.get('ETag'));
  } catch (error) {
    console.log('Fetch rejected; không có Response để đọc:', String(error));
  }
}
```

**CORS failure thường khiến Fetch Promise reject** thay vì cung cấp một `Response` có `status === 403`. Không suy HTTP status từ riêng `TypeError: Failed to fetch`; đó cũng có thể là DNS, TLS, CSP, mixed content, abort hoặc lỗi kết nối.

## 20. `mode: 'no-cors'` không phải cách đọc headers bị ẩn

Đôi khi developer thử:

```js
const response = await fetch('https://api.example.test/private', {
  mode: 'no-cors'
});
console.log(response.type); // Thường là 'opaque'
console.log(response.status); // 0 ở opaque filtered response
console.log(response.headers.get('ETag')); // null
```

**`no-cors` không cho phép JavaScript đọc thêm headers.** Nó thường trả **opaque response** không đọc được actual HTTP status, headers hoặc body theo cách CORS response hợp lệ. `status === 0` trong ví dụ **không phải HTTP status 0 của server**.

Đổi request mode còn có các giới hạn về methods và headers được phép thiết lập. Không dùng `no-cors` để “chữa” lỗi `Access-Control-Expose-Headers`; hãy sửa chính sách CORS phía server nếu origin được tin cậy và có nhu cầu đọc dữ liệu.

## 21. `XMLHttpRequest` cũng chịu CORS header filtering

Với XHR cross-origin:

```js
const xhr = new XMLHttpRequest();
xhr.open('GET', 'https://api.example.test/v1/products/42');

xhr.onload = () => {
  console.log('HTTP status:', xhr.status);
  console.log('Content-Type:', xhr.getResponseHeader('Content-Type'));
  console.log('ETag:', xhr.getResponseHeader('ETag'));
};

xhr.onerror = () => console.log('CORS/network failure');
xhr.send();
```

Nếu actual response có ACAO hợp lệ nhưng **không expose ETag**, `xhr.getResponseHeader('ETag')` có thể trả `null` dù DevTools thấy ETag. Khi server thêm `Access-Control-Expose-Headers: ETag`, XHR có thể đọc.

`getAllResponseHeaders()` cũng chịu các quy tắc không công bố header names bị filtered/forbidden. **Đừng kỳ vọng XHR là đường vượt qua hạn chế của Fetch**.

## 22. Response status và body không cần liệt kê trong ACEH

Những thứ mà mã browser được đọc khi CORS response hợp lệ:

```js
const response = await fetch('https://api.example.test/v1/products');

console.log(response.ok);         // true nếu HTTP status 2xx
console.log(response.status);     // Ví dụ 200, 401, 404, 500 nếu response đọc được
console.log(response.url);        // URL cuối của response được cung cấp
console.log(response.redirected); // Có theo redirect không?
console.log(response.headers.get('Content-Type'));
const body = await response.text();
```

Không cần `Access-Control-Expose-Headers: status, body` — **status/body không phải HTTP response header names**.

### `204 No Content` và `HEAD`

`204` không có content body; `HEAD` cũng không mang response content body theo HTTP semantics. ACEH có thể expose metadata headers trên những responses này, nhưng **không làm phát sinh body**.

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: X-Request-ID
X-Request-ID: req-204

```

JavaScript:

```js
const response = await fetch('https://api.example.test/operations/481', {
  method: 'DELETE'
});
if (response.status === 204) {
  console.log(response.headers.get('X-Request-ID'));
  // Không gọi response.json() khi không có JSON body.
}
```

`DELETE` cross-origin thường cần preflight nếu dùng CORS mode; đó là vấn đề **trước actual request**, khác với việc expose header trên `204` thực tế.

## 23. Preflight `OPTIONS` không dùng ACEH để cho request headers

Giả sử frontend gửi `PUT` với JSON và `If-Match`. Browser preflight:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type, if-match

```

Server trả:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Content-Type, If-Match
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**Bộ header cần ở preflight là ACAO, ACAM, ACAH và các điều kiện credentials tương ứng**. Không thêm ACEH chỉ để “cho request gửi Content-Type/If-Match”: ACEH kiểm soát **quyền đọc response headers**, không phải quyền gửi request headers.

Sau đó, actual `PUT` trả:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag
ETag: "product-v8"
Content-Type: application/json

{"id":42,"name":"Bút xanh"}
```

Lúc này ACEH cho frontend đọc **ETag mới**, ví dụ để dùng cho lần cập nhật tiếp theo.

### Preflight cache không phải ACEH cache

`Access-Control-Max-Age` điều khiển việc browser cache **kết quả preflight** trong giới hạn tương ứng. `Cache-Control`/`Vary` điều khiển **HTTP representation caching**. ACEH **không làm preflight được cache**, không định tuổi thọ JSON và không thay validator ETag.

## 24. CORS response lỗi cũng cần expose khi client đọc metadata lỗi

Frontend có thể muốn đọc `Retry-After` ở `429`, `WWW-Authenticate` ở `401` hoặc request ID ở `500`.

| HTTP status | Header cần đọc | Chính sách thường dùng |
|---|---|---|
| `200 OK` | `ETag` | `Access-Control-Expose-Headers: ETag` |
| `201 Created` | `Location` | `Access-Control-Expose-Headers: Location` |
| `206 Partial Content` | `Content-Range` | `Access-Control-Expose-Headers: Content-Range` |
| `401 Unauthorized` | `WWW-Authenticate` | `Access-Control-Expose-Headers: WWW-Authenticate` |
| `412 Precondition Failed` | `ETag` nếu server phát validator mới | `Access-Control-Expose-Headers: ETag` |
| `416 Range Not Satisfiable` | `Content-Range` | `Access-Control-Expose-Headers: Content-Range` |
| `429 Too Many Requests` | `Retry-After` | `Access-Control-Expose-Headers: Retry-After` |
| `503 Service Unavailable` | `Retry-After`, `X-Request-ID` | Expose hai tên này khi cần |

**ACEH chỉ hoạt động khi actual error response cũng thỏa CORS**. Một `500` do API gateway tạo mà thiếu ACAO có thể khiến JS không đọc được status/body/Retry-After, dù controller Java đã cấu hình exposed headers cho các response khác.

### Ví dụ lỗi gateway

```http
HTTP/1.1 503 Service Unavailable
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Retry-After, X-Request-ID
Retry-After: 30
X-Request-ID: edge-503-11
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Temporarily unavailable","status":503}
```

Response này cho phép frontend đọc HTTP `503` và metadata retry, **không có nghĩa retry tự động là an toàn**. Gateway cần giới hạn thông tin lộ ra cho origins được cho phép.

## 25. `Vary: Origin`, cache và response variants

Server có thể cho hai frontend:

```text
Origin: https://app.example.test
  -> ACAO: https://app.example.test

Origin: https://admin.example.test
  -> ACAO: https://admin.example.test
```

Nếu response được cache và ACAO thay đổi theo `Origin`, cần xem xét:

```http
Vary: Origin
```

để HTTP cache không phát nhầm variant dành cho một origin sang origin khác. Với response nhạy cảm tùy user, cần **HTTP cache controls** phù hợp như `Cache-Control: private` hoặc `no-store`; **`Vary: Origin` không thay authorization hay cách phân vùng dữ liệu theo người dùng**.

### ACEH không tạo quyền cache

```http
Access-Control-Expose-Headers: ETag
Cache-Control: private, max-age=60
ETag: "user-v7"
```

Headers này có ba việc khác nhau:

1. ACEH: JavaScript có thể **đọc ETag** nếu CORS hợp lệ.
2. Cache-Control: Cache xử lý freshness/đối tượng được lưu.
3. ETag: Validator cho revalidation/conditional requests.

**Không suy ETag được expose thì browser bắt buộc dùng ETag để cache**, hoặc mọi response sẽ được public cache lưu.

### CORS và `304 Not Modified`

Khi HTTP cache tự tái kiểm tra representation, network có thể hiển thị `304` nhưng Fetch có thể cung cấp representation đã lưu. Hãy kiểm tra **cache policy, Vary, response headers sau kết hợp và kết quả thực tế của Fetch**. ACEH trên response mà script đọc vẫn là điều kiện để expose `ETag` nếu nó hiện diện; không mặc định coi mọi `304` đều có thể được JS quan sát trực tiếp.

## 26. Security: expose đúng nhu cầu, không biến header thành kênh rò rỉ

Headers có thể chứa thông tin **kỹ thuật hoặc nhạy cảm**. Ví dụ không nên công bố cho frontend không cần:

- Internal server node IDs hoặc private topology.
- Debug stack traces/secret IDs trong custom response headers.
- Access tokens, session secrets hoặc mã nội bộ có tác dụng chứng thực.
- Thông tin về người dùng khác qua header metadata.

**`Access-Control-Expose-Headers` không làm một header nhạy cảm trở thành an toàn**. Nếu CORS cho phép một origin đọc response, mã chạy trong origin đó (bao gồm XSS) có thể tiếp cận những headers đã expose.

### CORS không phải authentication hoặc CSRF protection

CORS không quyết định user có quyền đọc/sửa tài nguyên. Một website khác có thể khiến browser gửi một số request có side effects như HTML form POST trong điều kiện cookie phù hợp, ngay cả khi không được phép đọc response.

API vẫn cần:

- Authentication và authorization ở server.
- CSRF protection cho mô hình session cookie và các thao tác có tác dụng phụ.
- Cookie attributes `Secure`, `HttpOnly` và `SameSite` thích hợp.
- Validation content type, request body và HTTP preconditions.
- Rate limiting, logging và error disclosure phù hợp.

**Không dùng việc thiếu ACEH như một cơ chế bảo vệ dữ liệu bí mật** nếu dữ liệu đó đã nằm trong body hoặc server vẫn cho phép client ngoài browser truy cập. ACAO/ACEH là browser visibility controls, không thay API access control.

## 27. JavaScript Fetch: xử lý header bị thiếu đúng cách

Một client không nên giả định mọi error đều là CORS, cũng không nên tự động parse header không tồn tại:

```js
async function fetchWithMetadata(url, options = {}) {
  let response;
  try {
    response = await fetch(url, options);
  } catch (error) {
    return {
      kind: 'no_readable_response',
      message: String(error),
      note: 'CORS/network/TLS/CSP/mixed content/abort có thể là nguyên nhân'
    };
  }

  const metadata = {
    status: response.status,
    contentType: response.headers.get('Content-Type'),
    etag: response.headers.get('ETag'),
    retryAfter: response.headers.get('Retry-After'),
    requestId: response.headers.get('X-Request-ID')
  };

  if (response.status === 204) {
    return { kind: 'no_content', metadata };
  }
  if (!response.ok) {
    let problem = null;
    if ((metadata.contentType || '').includes('application/problem+json')) {
      try { problem = await response.json(); } catch { /* body có thể trống/sai */ }
    }
    return { kind: 'http_error', metadata, problem };
  }

  const type = metadata.contentType || '';
  if (!type.includes('application/json')) {
    return { kind: 'unexpected_media_type', metadata };
  }
  try {
    return { kind: 'success', metadata, data: await response.json() };
  } catch {
    return { kind: 'invalid_json_response', metadata };
  }
}
```

### Lưu ý

- `response.status` là HTTP status **nếu Response đã được browser cung cấp**.
- `headers.get(name)` trả `null` khi không hiện tên trường đó; có thể do vắng mặt hoặc bị CORS filtering.
- Không coi một `null` ETag là “server hỏng”. Có API không dùng ETag; một API khác cần expose.
- Không retry mù quáng khi Fetch reject: request `POST` có thể đã được server xử lý trước khi response bị CORS/network lỗi.
- Kiểm tra `Content-Type` trước khi parse JSON; response `204` không có body.
- Trong browser, **không đọc được `Set-Cookie` qua `response.headers`**, kể cả khi ACEH có tên đó.

## 28. Java Spring MVC: cấu hình `exposedHeaders`

Giả sử frontend `https://app.example.test` và backend `https://api.example.test` chạy với Spring Web MVC.

### Cấu hình CORS tập trung

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class ApiCorsConfig implements WebMvcConfigurer {
    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins("https://app.example.test")
            .allowedMethods("GET", "POST", "PUT", "PATCH", "DELETE")
            .allowedHeaders("Authorization", "Content-Type", "If-Match")
            .exposedHeaders("ETag", "Location", "Retry-After",
                            "Content-Range", "X-Request-ID")
            .maxAge(600);
    }
}
```

Phân biệt các phương thức cấu hình:

| Spring MVC API | Response CORS liên quan | Mục đích |
|---|---|---|
| `allowedOrigins(...)` | `Access-Control-Allow-Origin` | Origin được CORS permission |
| `allowedMethods(...)` | `Access-Control-Allow-Methods` | Methods cho preflight |
| `allowedHeaders(...)` | `Access-Control-Allow-Headers` | Request header names cho preflight |
| **`exposedHeaders(...)`** | **`Access-Control-Expose-Headers`** | **Response header names JS được đọc** |
| `maxAge(...)` | `Access-Control-Max-Age` | Preflight cache |

**`exposedHeaders("ETag")` không làm Spring tự phát ETag**. Controller/filter/gateway vẫn phải tạo `ETag` thật; exposedHeaders chỉ cấu hình khả năng JS đọc nó khi hiện diện và CORS hợp lệ.

### Trên một controller

Nếu scope chỉ là một endpoint:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProductController {
    @CrossOrigin(
        origins = "https://app.example.test",
        exposedHeaders = {"ETag", "X-Request-ID"}
    )
    @GetMapping("/api/products/42")
    public ResponseEntity<String> getProduct() {
        return ResponseEntity.ok()
            .header(HttpHeaders.ETAG, "\"product-v7\"")
            .header("X-Request-ID", "req-481")
            .header(HttpHeaders.CONTENT_TYPE, "application/json")
            .body("{\"id\":42,\"name\":\"Pen\"}");
    }
}
```

**Chọn cấu hình tập trung hoặc theo controller dựa trên kiến trúc**, tránh để nhiều tầng phát ACAO/ACEH không nhất quán. Ví dụ trả JSON string chỉ để minh họa headers, không phải cách xây dựng serialization production.

## 29. Spring Security: CORS đi qua filter chain trước controller

Với Spring Security, preflight và actual requests có thể được xử lý **trước controller**. Một cách cấu hình chính sách khác qua `CorsConfigurationSource`:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class SecurityCorsConfig {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.test"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        cors.setAllowedHeaders(List.of("Authorization", "Content-Type", "If-Match"));
        cors.setExposedHeaders(List.of("ETag", "Retry-After", "X-Request-ID"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
```

Tại `SecurityFilterChain`, bật CORS integration theo phiên bản Spring Security sử dụng:

```java
// Trích đoạn minh họa trong cấu hình HttpSecurity:
http.cors(org.springframework.security.config.Customizer.withDefaults());

// Authentication, authorization và CSRF protection vẫn cấu hình riêng.
// Không tắt security chỉ để expose được header.
```

**Hai cấu hình MVC và Security ở trên là các cách minh họa khác nhau**, không phải hướng dẫn copy đồng thời vô điều kiện. Cần xác định **một nguồn CORS policy** phù hợp, kiểm tra security filter, error handler và gateway có thể trả response trước controller.

Nếu server dùng session cookie, **`allowCredentials(true)` cần exact allowed origins**, cookie policy và CSRF protection. Bật expose headers **không xác nhận cookie/session hợp lệ**.

## 30. Kiểm tra bằng `curl`: thấy header không chứng minh browser đọc được

Các URL `example.test` chỉ mang tính minh họa; thay bằng endpoint kiểm thử được phép sử dụng.

### API trả ETag nhưng thiếu ACEH

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  https://api.example.test/v1/products/42
```

Response có thể là:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
ETag: "product-v7"
Content-Type: application/json

{"id":42}
```

`curl` in được ETag. Nhưng JavaScript cross-origin Fetch sẽ **không nhất thiết được đọc ETag**, vì **chưa có ACEH**.

### Server bổ sung ACEH

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag
ETag: "product-v7"
Content-Type: application/json

{"id":42}
```

Lúc này browser có thể cung cấp ETag cho JS khi tất cả điều kiện CORS khác hợp lệ.

### Kiểm tra request credentialed

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  https://api.example.test/account/me
```

`curl` **không áp dụng browser credentials mode, CORS check, opaque response hay forbidden header filtering theo cách Fetch**. Nó có thể đọc nhiều headers mà JS không được đọc, và có thể tự đặt `Origin`. Dùng DevTools và code Fetch thật để xác nhận.

## 31. Java `HttpClient`: server-side client không cần ACEH

Java 11+ `java.net.http.HttpClient` là HTTP client **không chịu SOP/CORS như browser Fetch**:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class ResponseHeadersProbe {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/v1/products/42"))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Status: " + response.statusCode());
        System.out.println("ETag: " +
            response.headers().firstValue("ETag").orElse("(missing)"));
        System.out.println("Content-Type: " +
            response.headers().firstValue("Content-Type").orElse("(missing)"));
    }
}
```

Java HttpClient có thể đọc ETag **dù server không gửi `Access-Control-Expose-Headers`**, vì ACEH là quy tắc visibility của browser CORS, không phải lệnh bắt mọi HTTP client phải lọc header.

**Điều này không phải lỗ hổng CORS:** backend phải tự bảo vệ tài nguyên bằng authentication/authorization; một server-side client hoặc curl có thể gọi API trực tiếp nếu mạng và quyền truy cập cho phép.

## 32. DevTools: quy trình tìm nguyên nhân header bị `null`

Mở **Network** và **Console** trong browser, theo dõi:

| Kiểm tra | Câu hỏi chẩn đoán |
|---|---|
| **Page origin** | Trang thực sự chạy ở scheme/host/port nào? |
| **Request URL** | API có cross-origin không? Redirect đến origin khác không? |
| **Request mode** | Fetch ở CORS mode, no-cors hay ngữ cảnh đặc biệt? |
| **HTTP status** | Network cho thấy `200`/`206`/`401`/`429`/`503` hay lỗi mạng? |
| **ACAO** | Actual response có ACAO khớp source origin không? |
| **ACAC** | Nếu credentials include, có `true` và ACAO cụ thể không? |
| **Raw response header** | `ETag`/`Retry-After`/`Location` có thật trên response không? |
| **ACEH** | Header name cần đọc đã được liệt kê hoặc wildcard hợp lệ chưa? |
| **`Set-Cookie`** | Có đang cố đọc forbidden response header không? |
| **Preflight** | Có OPTIONS vì method/author headers không safelisted không? |
| **Cache** | Browser/CDN có dùng variant cũ, Vary Origin hoặc HTTP cache revalidation không? |
| **Gateway/error path** | Response lỗi có phải từ gateway/Security filter không? |
| **Other errors** | CSP, mixed content, DNS/TLS, abort hoặc browser extensions? |

### Ca A — Body JSON đọc được, ETag null

Nhiều khả năng ACAO đã hợp lệ nhưng **ETag chưa được expose**, hoặc server thực sự không có ETag. Kiểm tra raw header trong Network rồi so với ACEH.

### Ca B — Content-Type đọc được, ETag null

Không mâu thuẫn. **Content-Type thuộc bảy response headers safelisted**, ETag thì không.

### Ca C — OPTIONS thành công, GET/PUT response thiếu ACEH

Preflight không tự mở response headers trên actual response. Đặt **ACEH trên actual response** nơi cần đọc ETag/metadata.

### Ca D — ACEH `*` nhưng ETag vẫn null khi dùng cookies

Kiểm tra **credentials mode `include`**. Wildcard ACEH không hoạt động như wildcard khi credentials mode đó; liệt kê ETag tường minh.

### Ca E — ACEH có Set-Cookie nhưng đọc vẫn null

Đây là **hành vi đúng của Fetch**: Set-Cookie là forbidden response-header name. Không cố bypass bằng đổi tên ACEH.

### Ca F — Status 429 nhưng Retry-After null

Kiểm tra raw Retry-After có thực sự được gửi không và response có `Access-Control-Expose-Headers: Retry-After` không. Nếu API gateway phát lỗi, cấu hình controller có thể không áp dụng.

### Ca G — Fetch reject; không có Response

Không có `Response.headers` để gọi. Ưu tiên tìm **ACAO/ACAC/CORS failure hoặc network/TLS/CSP/mixed content/abort**, thay vì chỉ tập trung ACEH.

## 33. HTTP/2, HTTP/3, redirect và proxy

CORS response headers là **HTTP field semantics**, không phụ thuộc cách framing.

Trong HTTP/1.1:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag
ETag: "v7"

```

Trong HTTP/2/3, field names thường hiển thị dạng chữ thường:

```text
:status: 200
access-control-allow-origin: https://app.example.test
access-control-expose-headers: etag
etag: "v7"
```

**Tên HTTP fields case-insensitive**, nên khác chữ hoa trong DevTools không làm ETag hết được expose. Đây là biểu diễn logic, không phải raw HTTP/2/3 frame dump.

### Redirect

Response `301`/`302`/`307`/`308` có thể có `Location`, nhưng Fetch mặc định có thể tự theo redirect. **Không đảm bảo ACEH trên redirect trung gian khiến JS đọc được Location của hop đó**. Quan sát redirect chain trong DevTools và áp dụng redirect/CORS policy phù hợp cho URL cuối.

### Reverse proxy

Nếu frontend gọi `/api` ở **cùng origin** rồi server-side proxy sang API khác, browser nhìn thấy hop đến frontend proxy là **same-origin**, thường không cần CORS header exposure rules cho hop đó. Nếu browser trực tiếp gọi `https://api.example.test` thì vẫn cross-origin và chịu CORS.

### Gateway và CDN

Gateway có thể trả `401`, `429`, `502` hoặc `503` trước Java controller. Các response đó cũng phải có ACAO/ACEH phù hợp **nếu ứng dụng frontend đã được phép và cần đọc metadata lỗi**. Tránh nhiều tầng tự thêm ACEH/ACAO mâu thuẫn; xác định rõ nơi cấu hình và test cả success/error paths.

## 34. Những nhầm lẫn thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Network thấy ETag thì Fetch đọc được ETag.” | CORS-filtered response chỉ expose safelisted và declared header names. |
| “ACEH cấp quyền đọc toàn bộ response.” | ACEH chỉ mở **response header names**; ACAO/ACAC quyết định response access. |
| “Không có ACEH thì không đọc được Content-Type.” | Content-Type là CORS-safelisted response header. |
| “ETag cũng được safelist vì rất thông dụng.” | ETag không nằm trong bảy safelisted response headers. |
| “`Access-Control-Allow-Headers` expose ETag.” | ACAH cho **request headers** trong preflight; ACEH cho **response headers**. |
| “`Access-Control-Request-Headers` chứa các response headers.” | Nó mô tả request header names dự kiến. |
| “ACEH chứa tên header kèm giá trị.” | ACEH liệt kê tên field, không kèm giá trị. |
| “Header names khác chữ hoa là khác tên.” | HTTP field names không phân biệt hoa/thường. |
| “`Access-Control-Expose-Headers: *` luôn mở tất cả.” | Wildcard chỉ khi credentials mode không phải include. |
| “Wildcard ACEH mở cả Set-Cookie.” | Forbidden response-header names vẫn bị lọc. |
| “Expose Set-Cookie giúp JS đọc session.” | `Set-Cookie` vẫn bị browser Fetch ẩn. |
| “ACAO `*` hợp lệ với credentials include.” | Không; credentialed CORS response cần ACAO cụ thể/ACAC phù hợp. |
| “ACAC true làm cookie chắc chắn được gửi.” | Cookie policy vẫn xét Domain/Path/SameSite/Secure/privacy controls. |
| “Response status phải được liệt kê trong ACEH.” | `status` không phải response header. |
| “`response.headers.get('ETag') === null` chứng minh server không phát ETag.” | Có thể do CORS filtering hoặc header thật sự vắng mặt. |
| “Đọc được body nghĩa là đọc được mọi headers.” | CORS-filtered headers có danh sách exposure riêng. |
| “Preflight thành công tự expose ETag.” | Actual response vẫn cần ACEH thích hợp. |
| “ACEH sẽ tự phát ETag/Retry-After.” | ACEH không tạo những header values đó. |
| “Expose Retry-After nghĩa client nên retry mọi POST.” | Retry cần xét idempotency và kết quả request trước. |
| “Expose Location của 302 cho phép xem tất cả redirect hops.” | Redirect response có filtering/handling riêng trong Fetch. |
| “Location 201 là redirect.” | Location trong 201 chỉ URI tài nguyên mới tạo, không tự redirect. |
| “`Content-Length` luôn có ở mọi response.” | Có thể vắng mặt hoặc không phù hợp theo transfer semantics. |
| “`Access-Control-Max-Age` là thời hạn ETag cache.” | Đó là preflight cache, không phải representation cache. |
| “`Vary: Origin` bảo vệ tài khoản người dùng.” | Vary phục vụ cache variants, không thay auth/authorization. |
| “CORS không cấp body thì server chưa xử lý request.” | Server có thể đã thực hiện side effect trước khi browser chặn đọc. |
| “no-cors giúp xem headers đầy đủ.” | Opaque response thường ẩn headers/status/body. |
| “XHR có thể vượt qua filtered headers.” | XHR cũng chịu CORS restrictions trong browser. |
| “Curl/Java HttpClient đọc được headers chứng minh Fetch cũng đọc được.” | Server-side clients không áp dụng browser SOP/CORS. |
| “HTTP/3 bỏ CORS expose.” | HTTP semantics giữ nguyên; framing không đổi quyền browser. |
| “Thêm ACEH sửa mọi lỗi 401/403/500.” | ACEH không sửa authentication, authorization, server error hay CORS ACAO. |

## 35. Bài tập tình huống có đáp án

**Tình huống 1 — JSON đọc được, ETag null.** Server có ACAO và ETag, frontend đọc body nhưng không thấy ETag. Thiếu gì?

**Đáp án:** Có thể thiếu **`Access-Control-Expose-Headers: ETag`** trên actual response, hoặc ETag bị loại ở tầng khác. Kiểm tra Network.

**Tình huống 2 — Content-Type.** CORS response hợp lệ có `Content-Type: application/json`, không ACEH. JS đọc được không?

**Đáp án:** **Có thể**, vì Content-Type thuộc bảy CORS-safelisted response header names, miễn header thực sự tồn tại.

**Tình huống 3 — Last-Modified.** API có Last-Modified, ETag và không ACEH. Header nào JS có thể đọc sẵn?

**Đáp án:** **Last-Modified** được safelist. **ETag** thì không.

**Tình huống 4 — Set-Cookie.** Server thêm `Access-Control-Expose-Headers: Set-Cookie`. Fetch có đọc được giá trị cookie không?

**Đáp án:** **Không**. Set-Cookie là forbidden response-header name.

**Tình huống 5 — Body/status.** Muốn đọc `response.status` và JSON, có cần `Expose-Headers: status, body`?

**Đáp án:** **Không**; status/body không phải response header names. Cần CORS response access hợp lệ.

**Tình huống 6 — ACEH thiếu ACAO.** Server gửi ACEH ETag nhưng không ACAO, frontend cross-origin ở CORS mode. Có đọc được ETag không?

**Đáp án:** **Không** nếu CORS check thất bại; ACEH không thay ACAO.

**Tình huống 7 — Credential include và wildcard.** Server có ACAO cụ thể, ACAC true, ACEH `*`. Fetch dùng `credentials: 'include'` có đọc được ETag nhờ wildcard không?

**Đáp án:** **Không**. ACEH `*` không có wildcard semantics với credentials mode include; liệt kê ETag tường minh.

**Tình huống 8 — Non-include wildcard.** Fetch `credentials: 'omit'`, ACAO `*`, ACEH `*`. Có thể đọc X-Request-ID không?

**Đáp án:** **Có thể** nếu header tồn tại và CORS thành công; Set-Cookie vẫn bị lọc.

**Tình huống 9 — ETag → If-Match.** Để đọc ETag từ GET cần ACEH. Để gửi If-Match trên PUT cross-origin cần gì?

**Đáp án:** Preflight có thể yêu cầu **`Access-Control-Allow-Headers: If-Match`** và **`Access-Control-Allow-Methods: PUT`**, cùng ACAO/điều kiện khác. ACEH không cho phép gửi request header.

**Tình huống 10 — ETag đã cũ.** PUT dùng If-Match, API trả `412`. Thêm ACEH có biến response thành `200` không?

**Đáp án:** **Không**. `412 Precondition Failed` do validator không khớp; cần xử lý xung đột dữ liệu.

**Tình huống 11 — Retry-After.** API trả 429 với `Retry-After: 30`, frontend đọc ra null. Cần xem gì?

**Đáp án:** Header có tồn tại thật không và server có **`Access-Control-Expose-Headers: Retry-After`** không.

**Tình huống 12 — Retry seconds.** `Retry-After: 30` có nghĩa chờ bao lâu?

**Đáp án:** **30 giây**, không phải 30 mili-giây.

**Tình huống 13 — Partial content.** API trả 206 với Content-Range, nhưng JS chỉ đọc được Content-Length. Vì sao?

**Đáp án:** Content-Length được safelist; **Content-Range không**. Cần expose Content-Range.

**Tình huống 14 — Range 416.** API trả 416 có `Content-Range: bytes */2000`. Frontend cần đọc kích thước, phải làm gì?

**Đáp án:** Đảm bảo error response ACAO hợp lệ và **expose Content-Range**.

**Tình huống 15 — Phân trang Link.** `Link` có trên response HTTP nhưng `headers.get('Link')` null. Điều chỉnh gì?

**Đáp án:** Expose Link nếu frontend cần đọc; hoặc thiết kế pagination metadata trong body.

**Tình huống 16 — X-Total-Count.** Expose X-Total-Count có làm tổng bản ghi trở nên chính xác hơn không?

**Đáp án:** **Không**. ACEH chỉ cho đọc; logic tính count và quyền dữ liệu thuộc API.

**Tình huống 17 — Location 201.** Backend trả `201 Created`, `Location: /orders/42`. Có phải browser redirect?

**Đáp án:** **Không**. Location chỉ URI tài nguyên mới; expose để JS đọc nếu cần.

**Tình huống 18 — Location 302.** Server expose Location ở redirect trung gian. Fetch tự động theo redirect có luôn cho JS đọc Location cũ?

**Đáp án:** **Không**. Fetch redirect/filtered response có quy tắc riêng, không tự cung cấp mọi intermediate headers.

**Tình huống 19 — Tải file.** API trả `Content-Disposition` nhưng JS không đọc được filename. Cần gì?

**Đáp án:** Expose Content-Disposition nếu cần đọc; parse/sanitize filename đúng chuẩn.

**Tình huống 20 — HTTP 401.** Frontend thấy status 401 nhưng không đọc được WWW-Authenticate. Có thể sửa gì?

**Đáp án:** Expose **WWW-Authenticate** nếu API cần frontend đọc challenge; kiểm tra security policy và tránh lộ bí mật.

**Tình huống 21 — HTTP 500.** Controller có ACEH nhưng gateway tạo 500 không ACAO. JS đọc được metadata lỗi không?

**Đáp án:** **Không chắc/không nếu CORS fail**. Cần xử lý CORS nhất quán cả ở gateway/error response.

**Tình huống 22 — Preflight.** Server thêm `Access-Control-Allow-Headers: ETag` để JS đọc response ETag. Có đúng không?

**Đáp án:** **Không**. Cần ACEH cho ETag response header; ACAH chỉ cho phép request header names.

**Tình huống 23 — Case-sensitive.** Server trả `Access-Control-Expose-Headers: etag`, actual response có `ETag`. Có khớp không?

**Đáp án:** **Có**; HTTP header names không phân biệt chữ hoa/thường.

**Tình huống 24 — no-cors.** JS đặt `mode: 'no-cors'`, nhận `status === 0` và headers trống. Đây là status 0 do API trả?

**Đáp án:** **Không**. Có thể là opaque filtered response.

**Tình huống 25 — XHR.** `xhr.getResponseHeader('ETag')` trả null dù Network thấy ETag. XHR có bỏ qua CORS không?

**Đáp án:** **Không**. XHR cũng chịu lọc CORS response headers.

**Tình huống 26 — Curl.** Curl đọc ETag từ API không ACEH. Có chứng minh browser Fetch cũng đọc được?

**Đáp án:** **Không**. Curl không áp dụng CORS header exposure giống browser.

**Tình huống 27 — Cache.** ACAO thay đổi theo Origin nhưng CDN chỉ cache theo URL. Cần làm gì?

**Đáp án:** Cấu hình **Vary: Origin** và cache policy phù hợp; không dùng Vary thay phân quyền.

**Tình huống 28 — Same-origin.** JavaScript ở cùng origin API đọc ETag, có bắt buộc cần ACEH không?

**Đáp án:** **Không** với same-origin basic response thông thường; CORS exposure restrictions chủ yếu áp dụng CORS-filtered responses.

**Tình huống 29 — HTTP/2.** Header hiển thị `access-control-expose-headers: etag` chữ thường. Đây có phải lỗi?

**Đáp án:** **Không**. HTTP field names case-insensitive, HTTP/2/3 dùng lowercase field names.

**Tình huống 30 — Request có tác dụng phụ.** Fetch POST không đọc được response vì CORS failure. Có chắc backend chưa tạo đơn hàng không?

**Đáp án:** **Không**. Request có thể đã được xử lý; cần kiểm tra outcome/idempotency trước khi retry.

## 36. Checklist thiết kế và gỡ lỗi

1. **Xác định origin** của trang và API theo scheme, hostname, port; đừng so domain cha.
2. **Kiểm tra ACAO trước ACEH**: script phải được phép đọc response.
3. **Với credentials include**, cần exact origin/ACAC đúng, không dùng ACAO wildcard.
4. **Phân biệt bảy CORS-safelisted response headers** với các headers ngoài safelist.
5. **Chỉ expose những tên headers frontend thật sự cần**: ETag, Retry-After, Location, Content-Range, v.v.
6. **Không ghi giá trị field trong ACEH**, chỉ ghi danh sách tên.
7. **Không nhầm ACEH với ACAH**; response names khác request names.
8. **Nếu dùng ETag cho If-Match**, expose ETag khi đọc và cho phép If-Match trong preflight khi gửi.
9. **Với wildcard ACEH**, xét credentials mode; `include` không nhận wildcard semantics.
10. **Không bao giờ kỳ vọng JS đọc Set-Cookie bằng ACEH**, kể cả `*`.
11. **Không dùng no-cors** để chữa lỗi bị ẩn headers.
12. **Phân biệt `Response.type` basic/cors/opaque/opaqueredirect**, tránh suy status từ opaque response.
13. **Nếu `headers.get(...)` là null**, kiểm tra header có thật, CORS filtering, ACEH và gateway.
14. **Đọc status HTTP độc lập với header access**, và không parse body JSON khi status 204/HEAD.
15. **Với 429/503**, expose Retry-After nếu cần; vẫn kiểm tra retry safety.
16. **Với 206/416**, expose Content-Range khi client cần xử lý range boundaries.
17. **Với 201**, expose Location nếu frontend cần URI tài nguyên vừa tạo.
18. **Với file download**, expose Content-Disposition và parse/sanitize filename đúng chuẩn.
19. **Với 401/4xx**, chỉ expose WWW-Authenticate/request IDs khi có nhu cầu và không lộ bí mật.
20. **Kiểm tra ACEH trên success và error paths** của controller, security filter và gateway.
21. **Kiểm tra Vary: Origin và Cache-Control** khi ACAO phụ thuộc Origin hoặc dữ liệu riêng.
22. **Phân biệt preflight cache với HTTP cache**, ACEH không thay Max-Age/ETag/Vary.
23. **Kiểm tra redirect chain**; ACEH trên hop trung gian không bảo đảm JS nhìn được intermediate Location.
24. **Nhớ HTTP/2/3 không đổi CORS semantics**, dù header names lowercase và framing khác.
25. **Dùng DevTools để quan sát response thật**, curl/Java để chẩn đoán HTTP nhưng không làm bằng chứng browser CORS.
26. **Giữ authentication, authorization, CSRF và validation độc lập**; ACEH không phải lớp cấp quyền truy cập.
27. **Không retry POST/PUT mù quáng sau CORS/network failure**, vì side effect có thể đã xảy ra.
28. **Xác định một nguồn CORS policy** ở Spring/gateway, tránh headers trùng hoặc sai ở error handler.

**Kết luận:** `Access-Control-Expose-Headers` mở rộng **những response header names mà JavaScript cross-origin được đọc** sau khi browser đã cho phép response theo CORS. Bảy headers cơ bản — **Cache-Control, Content-Language, Content-Length, Content-Type, Expires, Last-Modified và Pragma** — thường được đọc sẵn; những headers hữu ích như **ETag, Retry-After, Content-Range, Location, Link, Content-Disposition và WWW-Authenticate** cần được expose khi ứng dụng cần. **`Set-Cookie` vẫn forbidden**, còn wildcard `*` phụ thuộc credentials mode. Hiểu đúng ranh giới giữa **HTTP response thực tế**, **CORS filtered response**, **preflight request headers** và **quyền đọc response headers** giúp frontend xử lý cache, retry, download, redirect và lỗi API đúng ngữ nghĩa.

### Tài liệu tham khảo

- [WHATWG Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): quy tắc ACAO, ACEH, credentials và CORS check.
- [WHATWG Fetch Standard — CORS-safelisted response-header name](https://fetch.spec.whatwg.org/#cors-safelisted-response-header-name): chính xác bảy response header names được safelist.
- [WHATWG Fetch Standard — CORS-exposed header-name list](https://fetch.spec.whatwg.org/#cors-exposed-header-name-list): explicit exposure và wildcard semantics.
- [WHATWG Fetch Standard — Forbidden response-header name](https://fetch.spec.whatwg.org/#forbidden-response-header-name): giới hạn `Set-Cookie` và các tên trường bị cấm.
- [WHATWG URL Standard — Origin](https://url.spec.whatwg.org/#origin): serialized origin.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): status codes, validators, range requests, Location, Retry-After và content semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): freshness, validators, cache behavior và `Vary`.
- [MDN — Access-Control-Expose-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Expose-Headers): response-header exposure và ví dụ wildcard.
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): actual/preflight response, credentials và troubleshooting.
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API): `Response`, `Headers`, filtered responses và error handling.
- [MDN — Response.type](https://developer.mozilla.org/en-US/docs/Web/API/Response/type): basic, cors, opaque, opaqueredirect.
- [Spring Security — CORS Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): phối hợp CORS với Java security filters.
