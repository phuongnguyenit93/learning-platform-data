# Yêu cầu được miễn preflight và các điều kiện cần xem xét

Khi frontend tại `https://app.example.test` gọi API ở `https://api.example.test`, nhiều người nghĩ rằng browser **luôn phải gửi `OPTIONS` trước**. Điều đó không đúng. Một `GET` thông thường hoặc `POST` dùng bộ method và headers phù hợp có thể được gửi thẳng đến API, **không cần CORS preflight**. Nhưng điều này **không có nghĩa response được phép đọc**, cũng không có nghĩa request an toàn hay server đã cho phép thao tác nghiệp vụ.

Đây là điểm phân biệt quan trọng nhất:

> **Không preflight** = Browser **không cần hỏi trước bằng `OPTIONS`** trong tình huống đó. **Không preflight không đồng nghĩa với không cần CORS**. Sau khi response tới, browser vẫn có thể **chặn JavaScript đọc response** nếu CORS headers không hợp lệ.

Bài học thuộc chương **Nguồn gốc và CORS** của mô-đun **HTTP request–response fundamentals**. Mục tiêu là biết điều kiện thường khiến request được **miễn CORS preflight**, nhận diện những điểm làm nó **không còn thuộc tập được miễn**, và hiểu tác động trên toàn hành trình **URL → HTTP method → request headers/body → response status/headers/body → cache, redirect, kết nối và xử lý lỗi**.

Các ví dụ dùng miền `example.test` và các cổng localhost để minh họa, không phải API đang hoạt động. Chúng ta không dùng việc “né preflight” làm mục tiêu bảo mật hay tối ưu mù quáng; điều quan trọng là **gửi request đúng contract và cấu hình server an toàn**.

## 1. Trước hết: same-origin hay cross-origin?

CORS preflight là cơ chế của browser dành cho những **cross-origin requests trong ngữ cảnh Fetch/CORS phù hợp**. Trước khi phân loại method và headers, cần xác định origin của trang và URL đích.

Với URL HTTP(S), origin được nhận diện bằng:

> **Origin = (scheme, host, port hiệu dụng)**.

| URL trang | URL API | Same-origin? | Giải thích |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/b` | **Có** | Khác path không làm khác origin |
| `https://app.example.test` | `https://app.example.test:443/api` | **Có** | `443` là default port của HTTPS |
| `http://app.example.test` | `http://app.example.test:80/api` | **Có** | `80` là default port của HTTP |
| `https://app.example.test` | `http://app.example.test/api` | **Không** | Scheme khác |
| `https://app.example.test` | `https://api.example.test/api` | **Không** | Host/subdomain khác |
| `http://localhost:5173` | `http://localhost:8080/api` | **Không** | Port khác |
| `http://localhost:8080` | `http://127.0.0.1:8080/api` | **Không** | Host khác dù cùng máy |

**Request same-origin thông thường không cần CORS preflight**, ngay cả khi ứng dụng gửi `PUT` với `Content-Type: application/json`. Nhưng request vẫn cần tuân thủ authentication, authorization, CSRF và các quy tắc nghiệp vụ khác.

### Same-site không được dùng thay same-origin

`https://app.example.test` và `https://api.example.test` có thể là **same-site** theo mô hình *schemeful site*, nhưng vẫn là **cross-origin** vì host khác nhau. Same-site chủ yếu liên quan những quy tắc như cookie `SameSite`, không tự miễn CORS hoặc preflight.

## 2. Preflight dùng để giải quyết vấn đề gì?

**CORS preflight** là một HTTP request `OPTIONS` do browser tạo trước request chính khi quy tắc Fetch yêu cầu. Browser hỏi server liệu method và request headers dự định có được cho phép **trong cơ chế CORS** hay không.

Ví dụ một `PUT` JSON kèm `Authorization`:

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

Trình duyệt có thể phát:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

Server chấp thuận:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Sau đó browser mới gửi **`PUT` thực tế** nếu preflight thành công. Server vẫn phải xử lý authentication/authorization và trả **CORS headers phù hợp trên response của `PUT`**.

```mermaid
sequenceDiagram
    participant J as JavaScript
    participant B as Browser
    participant S as API
    J->>B: fetch PUT + JSON + Authorization
    B->>S: OPTIONS + Origin + Access-Control-Request-*
    S-->>B: 204 + Access-Control-Allow-*
    alt Preflight được chấp thuận
        B->>S: PUT + JSON + Authorization + Origin
        S-->>B: 200/4xx/5xx + ACAO phù hợp
        B-->>J: Cho đọc Response nếu CORS actual response hợp lệ
    else Preflight không được chấp thuận
        B-->>J: Fetch/CORS error
        Note over B,S: Không phát PUT chính theo luồng này
    end
```

**Preflight không phải lần thực hiện thử của request chính**; `OPTIONS` không nên tạo đơn hàng, ghi cơ sở dữ liệu hay thay thế endpoint nghiệp vụ.

## 3. “Simple request” nghĩa là gì?

Nhiều tài liệu gọi những request cross-origin **không cần preflight trong điều kiện thông thường** là **simple requests**. Thuật ngữ này hữu ích để học nhưng **không có nghĩa request đơn giản về nghiệp vụ, an toàn trước CSRF hoặc luôn được server chấp nhận**.

Theo mô hình Fetch/CORS, cần xét đồng thời:

1. **Method** có nằm trong tập **CORS-safelisted methods** không?
2. **Request headers do ứng dụng thiết lập** có thuộc tập **CORS-safelisted request headers**, với **giá trị cũng hợp lệ** không?
3. **`Content-Type`**, nếu gửi, có MIME essence phù hợp và đáp ứng các điều kiện giá trị không?
4. Có **cơ chế đặc biệt ép preflight** như upload event listeners trên `XMLHttpRequestUpload` hoặc body dạng `ReadableStream` không?
5. Có **chính sách/ngữ cảnh browser bổ sung** cần xem, ví dụ quy tắc mạng riêng, request mode, redirect, hoặc khác biệt triển khai không?
6. Preflight có thể **đã được cache** từ request trước đó, khiến Network hiện tại không xuất hiện `OPTIONS` dù request thuộc loại thường cần preflight.

### Mô hình quyết định

```mermaid
flowchart TD
    A["Browser thực hiện Fetch"] --> B{"URL đích same-origin?"}
    B -->|"Có"| C["Không cần CORS preflight thông thường"]
    B -->|"Không"| D{"Request ở CORS mode?"}
    D -->|"Không"| E["Áp dụng quy tắc mode riêng; no-cors không cấp quyền đọc"]
    D -->|"Có"| F{"Method là GET/HEAD/POST?"}
    F -->|"Không"| G["Thường cần CORS preflight"]
    F -->|"Có"| H{"Các author headers và giá trị CORS-safelisted?"}
    H -->|"Không"| G
    H -->|"Có"| I{"Có upload listeners/stream hoặc điều kiện ép preflight khác?"}
    I -->|"Có"| G
    I -->|"Không"| J["Thông thường gửi request chính trực tiếp"]
    G --> K["Browser có thể dùng preflight cache hợp lệ hoặc gửi OPTIONS"]
    K --> L["Nếu được phép: gửi request chính"]
    J --> L
    L --> M["Kiểm tra ACAO và các điều kiện CORS trên actual response"]
```

Sơ đồ là **quy trình khái niệm**, không mô tả toàn bộ thuật toán Fetch. Đặc biệt, **việc OPTIONS không xuất hiện trong DevTools không tự chứng minh request được miễn preflight**: kết quả preflight trước đó có thể vẫn còn trong cache.

## 4. Điều kiện đầu tiên: method phải thuộc tập CORS-safelisted

Các **CORS-safelisted methods** là:

| Method | Được safelist? | Ví dụ | Lưu ý |
|---|---|---|---|
| **`GET`** | **Có** | Lấy danh sách sản phẩm | Có thể preflight nếu thêm header không safelisted |
| **`HEAD`** | **Có** | Lấy metadata mà không nhận content body | Có thể preflight nếu thêm header không safelisted |
| **`POST`** | **Có** | Gửi form/đăng ký | Có thể preflight vì `Content-Type` hoặc headers |
| **`PUT`** | **Không** | Thay thế tài nguyên | Cross-origin CORS request thông thường cần preflight |
| **`PATCH`** | **Không** | Cập nhật một phần | Cross-origin CORS request thông thường cần preflight |
| **`DELETE`** | **Không** | Xóa tài nguyên | Cross-origin CORS request thông thường cần preflight |
| **`OPTIONS`** | Không thuộc ba method safelisted | Thăm dò capability | Browser có thể dùng làm preflight; đừng nhầm với OPTIONS do app chủ động gọi |

**`POST` được safelist về method không làm nó safe hay idempotent theo HTTP.** `POST` có thể tạo đơn hàng, gửi thanh toán, bắt đầu job hoặc gây side effect. **“Miễn preflight” không phải bằng chứng “an toàn để retry”.**

### Vì sao `GET` vẫn có thể preflight?

```js
await fetch('https://api.example.test/v1/products', {
  method: 'GET',
  headers: {
    Authorization: 'Bearer <access-token>'
  }
});
```

`GET` là method safelisted nhưng `Authorization` không thuộc tập request headers safelisted, nên browser thông thường **gửi preflight** nếu không dùng được kết quả preflight cache.

### Vì sao `POST` không phải lúc nào cũng preflight?

```js
const params = new URLSearchParams({
  title: 'Bài học HTTP',
  category: 'network'
});

await fetch('https://api.example.test/v1/forms', {
  method: 'POST',
  body: params
});
```

Với `URLSearchParams` và không thêm header không safelisted, browser thường dùng `Content-Type: application/x-www-form-urlencoded;charset=UTF-8`. Request này có thể **không cần preflight** dù là `POST` cross-origin, nhưng response vẫn cần CORS hợp lệ để JavaScript đọc.

## 5. Điều kiện thứ hai: request headers phải thuộc tập safelisted

Không chỉ tên header, **giá trị header** cũng phải đáp ứng điều kiện của Fetch/CORS. Các request headers ứng dụng thường có thể dùng mà không gây preflight, nếu đúng giá trị, gồm:

| Header | Ví dụ thường phù hợp | Điểm cần cẩn trọng |
|---|---|---|
| **`Accept`** | `application/json` | Có giới hạn byte/ký tự và độ dài; giá trị lạ có thể không được safelist |
| **`Accept-Language`** | `vi-VN,vi;q=0.9` | Có quy tắc ký tự cho phép, không phải mọi chuỗi đều hợp lệ |
| **`Content-Language`** | `vi-VN` | Giá trị phải đáp ứng các điều kiện tương ứng |
| **`Content-Type`** | `text/plain;charset=UTF-8` | MIME essence chỉ được thuộc ba loại safelisted |
| **`Range`** | `bytes=0-499` | Phải là **một single-byte-range** hợp lệ theo quy tắc Fetch |

**`Origin`, `Host`, `User-Agent`, `Sec-Fetch-*` và nhiều headers do browser tự quản lý** không phải các headers tự do do ứng dụng đưa vào để quyết định tính “simple”. Browser có thuật toán riêng xác định **CORS-unsafe request-header names**, không chỉ đếm tất cả dòng headers đang thấy trong tab Network.

### Header phổ biến dễ kích hoạt preflight

| Request header do ứng dụng gửi | Safelisted? | Tác động thông thường |
|---|---|---|
| `Authorization: Bearer ...` | **Không** | Preflight |
| `X-Requested-With: XMLHttpRequest` | **Không** | Preflight |
| `X-Trace-Id: req-481` | **Không** | Preflight |
| `If-Match: "v7"` | **Không** | Preflight |
| `If-None-Match: "v7"` | **Không** | Preflight nếu script chủ động đặt |
| `X-CSRF-Token: ...` | **Không** | Preflight |
| `Content-Type: application/json` | **Không** | Preflight |
| `Content-Type: text/plain` | **Có thể có** | Không preflight nếu tất cả điều kiện khác thỏa |
| `Accept: application/json` | **Có thể có** | Không preflight nếu giá trị hợp lệ |
| `Range: bytes=0-499` | **Có thể có** | Một range hợp lệ có thể được safelist |
| `Range: bytes=0-99,200-299` | **Không** theo quy tắc single range | Preflight |

**Chỉ cần một request header không safelisted** là request thông thường không còn thuộc nhóm được miễn preflight, dù method là `GET` hoặc `POST`.

## 6. `Content-Type`: ba MIME essences được safelist

Với request cross-origin dùng body, `Content-Type` là nguyên nhân rất thường gặp khiến browser phải preflight.

Theo Fetch, các MIME **essences** được CORS-safelist thường là:

1. **`application/x-www-form-urlencoded`**
2. **`multipart/form-data`**
3. **`text/plain`**

Header cần thỏa thêm các hạn chế về **giá trị** chứ không chỉ bắt đầu bằng một trong ba chuỗi. Những tham số như `charset=UTF-8` hoặc `boundary=...` phải được xét trong cú pháp MIME/header; không kết luận một header bất kỳ chứa `text/plain` là luôn safelisted.

### Ví dụ form-urlencoded không preflight

```js
const form = new URLSearchParams({
  email: 'learner@example.test',
  plan: 'basic'
});

await fetch('https://api.example.test/subscribe', {
  method: 'POST',
  body: form
});
```

Request logic có thể là:

```http
POST /subscribe HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Content-Type: application/x-www-form-urlencoded;charset=UTF-8

email=learner%40example.test&plan=basic
```

Trình duyệt có thể gửi `POST` trực tiếp, rồi đánh giá CORS trên response. **Không có preflight không có nghĩa server nên chấp nhận request mà không kiểm tra CSRF.**

### Ví dụ text/plain

```js
await fetch('https://api.example.test/feedback', {
  method: 'POST',
  headers: { 'Content-Type': 'text/plain;charset=UTF-8' },
  body: 'Nội dung góp ý'
});
```

Tình huống này thường không preflight nếu không có yếu tố khác. Tuy nhiên server phải **hiểu `text/plain` theo hợp đồng**; không gửi JSON trá hình với `text/plain` chỉ để né preflight.

### Ví dụ multipart/form-data

```js
const form = new FormData();
form.append('title', 'Tài liệu');
form.append('file', new Blob(['example'], { type: 'text/plain' }), 'note.txt');

await fetch('https://api.example.test/upload', {
  method: 'POST',
  body: form
  // Không tự gán Content-Type: browser sẽ thêm multipart/form-data; boundary=...
});
```

Browser tự tạo `boundary` để phân tách các phần của multipart body. **Không tự đặt `Content-Type: multipart/form-data` mà thiếu boundary**, vì backend có thể không parse được upload. Một multipart request thuộc tập safelisted **vẫn có thể cần preflight vì các điều kiện khác** (custom header, upload listener, stream...).

## 7. `application/json` khác `Accept: application/json`

Đây là một lỗi phân loại cực kỳ phổ biến:

```js
// Accept: client mong muốn response là JSON.
await fetch('https://api.example.test/v1/products', {
  headers: {
    Accept: 'application/json'
  }
});
```

`Accept: application/json` với giá trị phù hợp **có thể safelisted** và không tự làm request `GET` phải preflight.

Ngược lại:

```js
// Content-Type: client đang GỬI một JSON request body.
await fetch('https://api.example.test/v1/products', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({ name: 'Bút mực' })
});
```

`Content-Type: application/json` **không thuộc ba MIME essences CORS-safelisted**, nên request `POST` cross-origin thông thường **cần preflight**.

| Header | Áp dụng cho | `application/json` có safelisted không? |
|---|---|---|
| **`Accept`** | Dạng response client mong muốn | **Có thể**, với giá trị tuân thủ các giới hạn |
| **`Content-Type`** | Media type của request body | **Không**, vì không thuộc ba MIME essences safelisted |

**Không phải “JSON tự gây preflight” ở mức body bytes.** CORS xét các điều kiện request, trong đó có header `Content-Type`. Dù vậy, **đổi tên media type thành text/plain để tránh OPTIONS là cách sai hợp đồng và có thể tạo rủi ro CSRF**.

## 8. Những điều kiện trên giá trị header dễ bị bỏ qua

CORS-safelisted headers **không được quyết định chỉ bằng tên header**. Fetch còn xét:

- **Giới hạn độ dài giá trị** của một số safelisted request headers (thông thường tối đa **128 byte** mỗi giá trị).
- **Các byte/ký tự không an toàn** trong `Accept` và `Content-Type`.
- **Tập ký tự hợp lệ** trong `Accept-Language` và `Content-Language`.
- `Content-Type` phải parse được như MIME type và có **essence** thuộc ba loại cho phép.
- `Range` phải có cú pháp **một byte range đơn lẻ** theo quy tắc safelisted.
- Fetch còn có quy tắc **tổng độ dài một số giá trị safelisted vượt ngưỡng** (ví dụ ngưỡng **1024 byte** trong thuật toán xử lý `CORS-unsafe request-header names`) khiến headers không còn được xem đơn giản như ban đầu.

Những chi tiết này được trình bày trong **WHATWG Fetch — CORS-safelisted request-header**, thay vì chỉ học thuộc tên headers.

### Ví dụ `Accept` có giá trị bất thường

```js
await fetch('https://api.example.test/v1/products', {
  headers: {
    Accept: 'application/json'
  }
});
```

Giá trị ở đây thông thường phù hợp. Nhưng **không suy ra mọi chuỗi dài tùy ý trong `Accept` đều safelisted**. Browser có thể xem header là CORS-unsafe nếu vi phạm các điều kiện byte/độ dài, làm phát sinh preflight.

### Browser còn có khác biệt triển khai

Một số phiên bản WebKit/Safari từng áp dụng thêm hạn chế đối với những giá trị “không chuẩn” của `Accept`, `Accept-Language` và `Content-Language`. Vì vậy **cùng code không nhất thiết có chuỗi preflight giống hệt trên mọi browser/version**.

**Điều nên làm:** Tuân theo Fetch Standard, dùng giá trị headers thông thường, kiểm tra browser mục tiêu và **không dựa vào việc chỉ một browser không phát `OPTIONS`** để suy ra quy tắc bất biến.

## 9. Header `Range`: một byte range có thể được miễn preflight

Một điểm ít người biết là **`Range` có thể là CORS-safelisted request header** trong điều kiện giá trị phù hợp.

Ví dụ:

```js
await fetch('https://media.example.test/files/video.bin', {
  method: 'GET',
  headers: { Range: 'bytes=0-499' }
});
```

Một **single-byte-range** hợp lệ như `bytes=0-499` thường không tự kích hoạt preflight nếu các điều kiện khác cũng thỏa.

Ngược lại:

```js
await fetch('https://media.example.test/files/video.bin', {
  method: 'GET',
  headers: { Range: 'bytes=0-99,200-299' }
});
```

Giá trị chứa **nhiều byte ranges** không thuộc trường hợp single-range safelisted; một request CORS như vậy thường cần preflight.

### Không preflight không có nghĩa nhận toàn bộ tệp

Server có thể trả:

```http
HTTP/1.1 206 Partial Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Content-Range, ETag
Content-Range: bytes 0-499/2000
ETag: "file-v7"
Content-Type: application/octet-stream
Content-Length: 500

[500 byte dữ liệu — ký hiệu minh họa]
```

Client xử lý tải từng phần phải kiểm tra `206`, `Content-Range`, validator, kích thước và phiên bản representation. **`Content-Range` không nằm trong CORS-safelisted response headers**, nên cần expose nếu JavaScript phải đọc nó.

**Đừng tự kết luận “`Range` luôn miễn preflight”**: cú pháp giá trị, byte length, nhiều ranges hoặc các custom headers khác đều có thể thay đổi kết quả.

## 10. Những yếu tố không phải method/header vẫn có thể ép preflight

Có các tình huống trong Fetch khiến browser dùng **CORS-preflight flag**, ngay cả khi method và các headers có vẻ safelisted.

### `XMLHttpRequestUpload` event listeners

Một ví dụ với `XMLHttpRequest`:

```js
const xhr = new XMLHttpRequest();
xhr.open('POST', 'https://api.example.test/upload');

// Đăng ký upload event listener có thể làm CORS-preflight flag được đặt.
xhr.upload.addEventListener('progress', event => {
  if (event.lengthComputable) {
    console.log('Uploaded', event.loaded, '/', event.total);
  }
});

const form = new FormData();
form.append('title', 'Tài liệu');
xhr.send(form);
```

Ngay cả khi `POST` và `FormData` khác các điều kiện vẫn safelisted, **upload event listeners** có thể khiến request phải preflight. Không nên dùng ví dụ `FormData` thông thường rồi khẳng định **mọi `FormData` đều miễn**.

### Streaming request body

Với Fetch và body dạng `ReadableStream`, browser có thể cần CORS preflight theo quy tắc `use-CORS-preflight flag`, ngoài yêu cầu cấu hình streaming upload (chẳng hạn `duplex` khi được hỗ trợ).

```js
// Chỉ minh họa ý tưởng, không phải snippet tương thích mọi browser:
const stream = new ReadableStream({
  start(controller) {
    controller.enqueue(new TextEncoder().encode('data'));
    controller.close();
  }
});

await fetch('https://api.example.test/upload-stream', {
  method: 'POST',
  body: stream,
  duplex: 'half'
});
```

**Đừng dựa vào ví dụ này để né preflight**. Streaming uploads có hỗ trợ/điều kiện browser riêng, có thể yêu cầu preflight dù method và media type đơn giản.

### Những yêu cầu từ môi trường browser

Các phiên bản browser có thể áp dụng **chính sách mạng riêng** (*Private Network Access/Local Network Access*) hoặc các cơ chế bảo mật bổ sung khi website public truy cập tài nguyên mạng cục bộ. Hành vi và mức triển khai có thể thay đổi theo browser/version. **Không dựa vào mỗi danh sách safelisted methods/headers để khẳng định mọi đường mạng chắc chắn không có request kiểm tra bổ sung**.

Đồng thời, **CSP `connect-src`, mixed content, TLS, DNS và quyền truy cập mạng** có thể chặn kết nối trước/ngoài cơ chế CORS; lỗi Fetch không tự có nghĩa browser đã gửi một preflight bị từ chối.

## 11. Bảng 23 tình huống: có thể miễn preflight hay không?

Giả định **trang `https://app.example.test` gọi API `https://api.example.test`** bằng browser Fetch ở CORS mode, không có preflight cache, không có yêu cầu browser đặc biệt và mọi headers không được nêu đều ở giá trị bình thường.

| # | Request | Preflight thông thường? | Lý do |
|---|---|---|---|
| 1 | `GET` không custom header | **Không** | Method và headers phù hợp |
| 2 | `HEAD` không custom header | **Không** | Method safelisted |
| 3 | `GET` với `Accept: application/json` | **Không** | `Accept` ở giá trị phù hợp |
| 4 | `GET` với `Accept-Language: vi-VN` | **Không** | Giá trị safelisted |
| 5 | `POST` + `URLSearchParams` | **Không** | Form URL-encoded, nếu không thêm headers khác |
| 6 | `POST` + `FormData` thông thường | **Không** | Multipart/form-data do browser tạo |
| 7 | `POST` + `Content-Type: text/plain` | **Không** | MIME essence safelisted |
| 8 | `POST` + `Content-Type: application/json` | **Có** | Media type không safelisted |
| 9 | `POST` + `Authorization` | **Có** | Header không safelisted |
| 10 | `GET` + `Authorization` | **Có** | Method safelisted nhưng header không |
| 11 | `GET` + `X-Requested-With` | **Có** | Header custom |
| 12 | `GET` + `X-Trace-Id` | **Có** | Header custom |
| 13 | `PUT` + `Content-Type: text/plain` | **Có** | Method `PUT` không safelisted |
| 14 | `PATCH` không body | **Có** | Method `PATCH` không safelisted |
| 15 | `DELETE` không custom header | **Có** | Method `DELETE` không safelisted |
| 16 | `GET` + `If-None-Match` do app đặt | **Có** | Header không safelisted |
| 17 | `PUT` + `If-Match` | **Có** | Method và precondition header |
| 18 | `GET` + `Range: bytes=0-499` | **Không** | Một byte range hợp lệ |
| 19 | `GET` + `Range: bytes=0-99,200-299` | **Có** | Không phải single byte range |
| 20 | `POST` + `FormData` + `xhr.upload progress` listener | **Có thể có** | Upload event listener có thể ép preflight |
| 21 | `POST` + streaming `ReadableStream` body | **Có/đòi hỏi điều kiện browser** | CORS-preflight flag và hỗ trợ streaming |
| 22 | `GET` + `credentials: 'include'`, không custom header | **Không** do credentials mode một mình | Cookie khác chính sách preflight |
| 23 | Same-origin `PUT` JSON | **Không** phải CORS preflight thông thường | Request same-origin không cần CORS |

**Bảng không cho biết response có đọc được hay không.** Ngay cả các hàng ghi **“Không”**, browser vẫn có thể từ chối JavaScript đọc actual response nếu thiếu ACAO/ACAC phù hợp. Một preflight **được cache** cũng có thể khiến các hàng “Có” không hiện `OPTIONS` ở lần gọi hiện tại.

## 12. Luồng `GET` miễn preflight: server vẫn cần trả ACAO

Frontend:

```js
const response = await fetch('https://api.example.test/v1/products', {
  method: 'GET',
  headers: { Accept: 'application/json' }
});
const products = await response.json();
```

Browser gửi trực tiếp request chính:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: application/json

```

Server trả:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json
Cache-Control: public, max-age=60

{"items":[{"id":42,"name":"Bút mực"}]}
```

Browser kiểm tra CORS response, sau đó mới cho script đọc JSON khi đạt điều kiện. **Không có `OPTIONS` trong luồng này** không phải lý do bỏ `Access-Control-Allow-Origin`.

### Nếu response thiếu ACAO?

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[{"id":42,"name":"Bút mực"}]}
```

HTTP `200` vẫn có thể đến browser, nhưng JavaScript ở origin khác **không được phép đọc** theo CORS nếu response không đáp ứng check. `fetch()` có thể reject như một network error ở API script. **Không đồng nghĩa server tự trả `403`.**

## 13. Luồng `POST` miễn preflight có thể gây tác dụng phụ

Ví dụ một form đăng ký:

```js
const form = new URLSearchParams();
form.set('plan', 'basic');
form.set('email', 'learner@example.test');

await fetch('https://api.example.test/subscribe', {
  method: 'POST',
  body: form
});
```

Trong điều kiện thông thường, request `POST` có thể gửi thẳng:

```http
POST /subscribe HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Content-Type: application/x-www-form-urlencoded;charset=UTF-8

plan=basic&email=learner%40example.test
```

API có thể đã **tạo đăng ký thành công** rồi trả `201 Created`. Nếu response thiếu ACAO, browser có thể **chặn JavaScript đọc kết quả**, dù side effect đã xảy ra.

Đây là lý do không được coi **“simple request” = an toàn**, và cũng là lý do **CORS không thay thế CSRF protection**.

### Không dùng `text/plain` để lách contract JSON

Giả sử API chỉ nhận JSON với `Content-Type: application/json`. Developer đổi thành `text/plain` nhưng vẫn gửi chuỗi JSON chỉ để tránh preflight:

```js
// KHÔNG khuyến nghị: media type không phản ánh hợp đồng dữ liệu.
await fetch('https://api.example.test/orders', {
  method: 'POST',
  headers: { 'Content-Type': 'text/plain' },
  body: JSON.stringify({ productId: 42 })
});
```

Nếu backend vẫn parse chuỗi như JSON bất chấp MIME type, hệ thống có thể tạo **đường nhận dữ liệu không còn được preflight bảo vệ**, làm tăng rủi ro CSRF hoặc gây sai lệch validation. Cách đúng là **giữ contract và cấu hình CORS/preflight**.

## 14. `Origin`, credentials và browser-controlled headers

Một request không preflight **vẫn có thể mang cookies**, do browser tự quản lý khi credentials mode và cookie policy cho phép:

```js
await fetch('https://api.example.test/account/me', {
  method: 'GET',
  credentials: 'include'
});
```

`credentials: 'include'` **không tự kích hoạt CORS preflight**. Tuy nhiên, nếu browser cho phép gửi cookie, request có thể trông như:

```http
GET /account/me HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-cookie>

```

`Cookie` là header do browser quản lý theo quy tắc Fetch/cookie, không phải custom header mà JavaScript tùy ý thêm. **Có Cookie trên request không đồng nghĩa browser phải preflight.**

Server cần trả CORS credentials response thích hợp:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"id":7,"displayName":"Người dùng"}
```

### Điều kiện quan trọng

| Điều kiện | Kết quả |
|---|---|
| `credentials: 'include'`, không custom headers | Không tự gây preflight |
| ACAO trả `*` với credentials mode `include` | Browser không cho script đọc credentialed response |
| ACAO khớp origin và ACAC `true` | Có thể cho đọc nếu các điều kiện CORS khác thỏa |
| Cookie bị `SameSite`/`Secure`/`Domain`/privacy policy chặn | `credentials: include` không ép browser gửi cookie |
| Server trả `401` vì chưa đăng nhập | CORS có thể vẫn cho frontend đọc `401` nếu cấu hình đúng |

**Không nhầm điều kiện gửi cookie với điều kiện miễn preflight.** Chúng thuộc những cơ chế kiểm soát khác nhau.

## 15. Preflight không mang cookie như request chính

Giả sử một `PUT` có credentials:

```js
await fetch('https://api.example.test/account/settings', {
  method: 'PUT',
  credentials: 'include',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ theme: 'dark' })
});
```

Browser thường gửi `OPTIONS` preflight **không kèm credentials**, rồi mới gửi request chính có cookie khi preflight hợp lệ và cookie policy cho phép.

### Lỗi thường gặp

Một authentication middleware yêu cầu `Cookie: sid=...` trên **mọi request**, kể cả `OPTIONS`, khiến preflight nhận `401` trước khi CORS middleware chạy. Kết quả: browser **không gửi `PUT` thực tế**.

**Giải pháp không phải vô hiệu hóa authentication cho toàn API.** Cần xử lý **preflight riêng đúng thứ tự**, còn request chính phải trải qua authentication, authorization và CSRF protection.

Preflight response cho một credentialed request có thể cần ACAO origin cụ thể và `Access-Control-Allow-Credentials: true`, ngay cả khi **chính OPTIONS không mang cookie**.

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, PUT, OPTIONS
Access-Control-Allow-Headers: content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Không mặc định kết luận mọi preflight cần `Access-Control-Allow-Credentials`; nó phải phù hợp với credentials mode và chính sách API.

## 16. Preflight cache: tại sao lần này không thấy `OPTIONS`?

Browser có thể **lưu kết quả CORS preflight** để tái sử dụng cho những requests tương ứng trong khoảng thời gian cho phép.

```http
Access-Control-Max-Age: 600
```

Header này gợi ý cache kết quả preflight trong **600 giây**, nhưng browser có thể áp dụng **giới hạn thời gian riêng**. Không đảm bảo mỗi phiên bản browser đều giữ đúng 600 giây.

### Minh họa

```text
Lần 1:
  OPTIONS /products/42  -> 204, CORS allowed
  PUT /products/42      -> 200

Lần 2 gần đó:
  Preflight cache có thể còn hợp lệ
  PUT /products/42      -> 200
  (DevTools không thấy OPTIONS mới)
```

**Không thấy `OPTIONS` không đủ chứng minh request là CORS-safelisted.** Có thể request trước đã preflight thành công.

### Phân biệt preflight cache và HTTP cache

| Cơ chế | Dùng để lưu gì? |
|---|---|
| `Access-Control-Max-Age` | Kết quả cho phép **CORS preflight** của browser |
| `Cache-Control: max-age=60` | Freshness của **HTTP response representation** |
| `ETag` + `If-None-Match` | Revalidation một representation đã lưu |
| `Vary: Origin` | HTTP cache xét `Origin` khi lựa chọn response variant |

Chúng là những cơ chế khác nhau. Một response `304 Not Modified` do cache revalidation cũng **không phải preflight**.

### Phương pháp kiểm thử

Khi cần quan sát preflight, hãy dùng profile/browser context mới hoặc cơ chế reset phù hợp của browser test để hạn chế ảnh hưởng cache, đồng thời giữ nguyên URL/method/headers để so sánh. **Không suy đoán “Disable cache” trong Network luôn xóa mọi preflight cache**, vì cache preflight có cơ chế riêng.

## 17. Server xử lý gì trên `OPTIONS`?

Preflight hỏi **“cross-origin request chính có được dùng method và header names này không?”**. Server nên đưa ra quyết định dựa trên:

| Dữ liệu ở request preflight | Vai trò |
|---|---|
| `Origin` | Origin khởi tạo request |
| `Access-Control-Request-Method` | HTTP method của request chính dự kiến |
| `Access-Control-Request-Headers` | Tên các request headers ứng dụng dự kiến gửi |
| URL path | Xác định nhóm route/policy áp dụng |
| Credentials mode dự kiến | Không nằm nguyên vẹn trong một header của preflight; server phản hồi policy phù hợp |

Server có thể trả:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, PUT, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**`204 No Content` là lựa chọn phổ biến, không bắt buộc**: một preflight response thành công có thể là status HTTP `2xx` phù hợp. Browser còn kiểm tra ACAO, ACAM, ACAH và các điều kiện khác.

### `Access-Control-Allow-Methods` không phải `Allow`

```http
Access-Control-Allow-Methods: GET, POST, PUT, OPTIONS
```

Header này phục vụ **kiểm tra CORS**. Trong response:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD

```

`Allow` có ý nghĩa HTTP khác: liệt kê methods mà target resource hiện hỗ trợ. **Preflight có thể thành công nhưng request chính vẫn bị `401`, `403`, `405`, `409`, `412` hoặc `422`** tùy endpoint và user.

## 18. Response của request chính vẫn phải vượt qua CORS check

Ngay cả khi **không cần preflight** hoặc **preflight đã thành công**, browser vẫn phải kiểm tra actual response.

### Một actual response thành công

```http
HTTP/1.1 201 Created
Access-Control-Allow-Origin: https://app.example.test
Location: /v1/orders/481
Content-Type: application/json

{"id":481,"state":"created"}
```

Browser cho script đọc response nếu CORS check hợp lệ. **`Location` ở `201` chỉ URI tài nguyên mới tạo, không tự là redirect**.

### Một response lỗi authentication

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: WWW-Authenticate
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Authentication required","status":401}
```

CORS cho frontend đọc `401` không có nghĩa authentication thành công. Nếu response `401` thiếu ACAO, JavaScript có thể không đọc được status thực tế dù Network/trace cho thấy status đó.

### HTTP status và Fetch rejection

```js
try {
  const response = await fetch('https://api.example.test/v1/products');
  if (!response.ok) {
    console.log('HTTP status:', response.status);
  }
} catch (error) {
  console.log('Không có Response mà JavaScript đọc được:', error);
}
```

`fetch()` **không tự reject vì HTTP `4xx`/`5xx`** nếu response được cung cấp cho JS. Promise có thể reject do **CORS check, DNS/TLS, CSP, mixed content, abort hoặc lỗi mạng**. Không tự gán `403` hay `500` khi chưa quan sát status.

## 19. `Access-Control-Allow-Origin: *` và dữ liệu công khai

Với endpoint công khai, không thiết kế cho credentialed access, server có thể dùng:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Content-Type: application/json
Cache-Control: public, max-age=300

{"catalog":"public"}
```

Wildcard `*` cho phép các origins khác nhau đọc response **trong những điều kiện CORS cho phép**. Nó không chứng nhận nội dung an toàn, cũng không tự cho phép mọi user sửa dữ liệu.

### Không kết hợp wildcard với credentialed Fetch

```js
await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
```

Nếu server trả:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Browser **không cấp quyền đọc credentialed response cho script**. Với credentials mode `include`, ACAO phải là một **origin cụ thể phù hợp**, cùng ACAC `true` khi yêu cầu.

### Exact allowlist tốt hơn phản chiếu mọi `Origin`

```js
const trustedOrigins = new Set([
  'https://app.example.test',
  'https://admin.example.test'
]);

function chooseAllowedOrigin(requestOrigin) {
  return trustedOrigins.has(requestOrigin) ? requestOrigin : null;
}
```

Đây là mã minh họa **đã giả định origins được canonicalize đúng**. Production server cần kiểm tra scheme/host/port đầy đủ, quản lý tenant và tránh phản chiếu các origins không tin cậy, đặc biệt khi bật credentials.

## 20. `Access-Control-Expose-Headers` sau một request miễn preflight

Không cần preflight không có nghĩa script sẽ tự đọc được **tất cả response headers**.

Ví dụ một `GET` lấy `ETag`:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag, X-Request-ID
ETag: "product-v7"
X-Request-ID: req-481
Content-Type: application/json

{"id":42,"name":"Bút mực"}
```

JavaScript:

```js
const response = await fetch('https://api.example.test/v1/products/42');
console.log(response.headers.get('ETag'));
console.log(response.headers.get('X-Request-ID'));
```

Các CORS-safelisted response headers thường được đọc sẵn gồm **`Cache-Control`, `Content-Language`, `Content-Length`, `Content-Type`, `Expires`, `Last-Modified` và `Pragma`**. Những headers như `ETag`, `Retry-After`, `Content-Range` hoặc request ID có thể cần được expose.

**`Set-Cookie` là forbidden response-header name** đối với browser Fetch; JavaScript không đọc được giá trị `Set-Cookie` chỉ nhờ thêm `Access-Control-Expose-Headers: Set-Cookie`.

## 21. CORS không ngăn mọi CSRF — nhất là request miễn preflight

Đây là lý do các điều kiện miễn preflight **không phải dấu hiệu an toàn**.

Một form cross-site:

```html
<form action="https://account.example.test/settings" method="post">
  <input name="setting" value="changed">
  <button type="submit">Gửi</button>
</form>
```

Browser có thể gửi form submission **mà không cần CORS preflight theo kiểu Fetch `PUT`/JSON**, tùy ngữ cảnh và cookie policy. Server phải bảo vệ thao tác có tác dụng phụ; SOP/CORS có thể chặn việc **đọc response** nhưng không bảo đảm chặn **việc gửi request**.

### Những lớp bảo vệ cần phối hợp

| Lớp | Vai trò |
|---|---|
| Authentication | Xác minh danh tính/session/token |
| Authorization | Xác minh quyền trên tài nguyên và thao tác |
| CSRF token | Bảo vệ thao tác dùng ambient credentials theo mô hình ứng dụng |
| `SameSite` cookies | Giảm một số trường hợp cookie gửi trong cross-site context |
| `Origin`/`Referer` checks | Tín hiệu hỗ trợ từ chối request không mong muốn |
| Fetch Metadata, ví dụ `Sec-Fetch-Site` | Tín hiệu browser về quan hệ site/request context |
| CORS | Quyết định browser được đọc HTTP response cross-origin trong CORS mode |

**CORS không thay thế CSRF protection**, và **CSRF protection không có nghĩa CORS phải chặn mọi request**. Với sibling subdomains cùng site, `SameSite=Strict` không tự bảo đảm mọi origin đều tin cậy.

### Nguy cơ từ việc lách preflight bằng MIME type

Nếu server nhận `text/plain` nhưng vẫn parse nội dung như JSON và thực hiện thay đổi nhạy cảm, một attacker có thể tận dụng đường nhận dữ liệu không preflight. Vì thế API nên thực thi **`Content-Type`, validation, auth/CSRF và quyền resource** đúng contract, không dựa vào “browser sẽ preflight JSON” như biện pháp bảo vệ duy nhất.

## 22. Redirects và request cuối có thể khác điều ban đầu

Giả sử:

```text
Trang: https://app.example.test
GET https://api.example.test/v1/products
  -> 302 Location: https://api-v2.example.test/v1/products
```

Request ban đầu có thể là `GET` safelisted, nhưng **redirect sang origin khác** có thể làm CORS evaluation/credentials/headers trở nên phức tạp hơn. Khi debug phải xem **redirect chain**, origin cuối và actual response headers, không chỉ request đầu.

### Không tự gửi lại dữ liệu nhạy cảm

Với `307 Temporary Redirect` hoặc `308 Permanent Redirect`, client khi tự theo **phải giữ method**, dẫn tới việc body `POST`/`PUT` có thể cần gửi lại. Không gửi body nhạy cảm sang đích redirect chưa được cho phép. Browser Fetch có chế độ:

```js
await fetch('https://api.example.test/v1/products', {
  redirect: 'error'
});
```

`redirect: 'error'` phù hợp khi muốn **từ chối redirect ngay**, thay vì kiểm tra `response.redirected` sau khi request tới đích đã xảy ra.

### Reverse proxy thay đổi URL browser nhìn thấy

Frontend chạy `http://localhost:5173` gọi `/api/products` và dev server proxy tới `http://localhost:8080`. Browser thấy request đích **same-origin `:5173`**, nên không có CORS preflight cho hop browser → frontend proxy. Hop proxy → API là **server–server HTTP**, không chịu SOP/CORS của browser theo cùng cách.

Đừng nhầm **server-side proxy** với HTTP `302` redirect browser trực tiếp sang `:8080`: trường hợp redirect lại trở thành cross-origin.

## 23. JavaScript Fetch: nhận diện yêu cầu có thể được miễn preflight

Đoạn ví dụ sau không thể thay browser Fetch Standard; nó chỉ giúp người học so sánh một số trường hợp:

```js
const endpoint = 'https://api.example.test/v1/products';

// A. GET với Accept safelisted: thông thường không preflight.
await fetch(endpoint, {
  method: 'GET',
  headers: { Accept: 'application/json' }
});

// B. GET với Authorization: thông thường preflight.
await fetch(endpoint, {
  method: 'GET',
  headers: { Authorization: 'Bearer <access-token>' }
});

// C. POST form: thông thường không preflight.
await fetch(endpoint, {
  method: 'POST',
  body: new URLSearchParams({ name: 'Bút mực' })
});

// D. POST JSON: thông thường preflight.
await fetch(endpoint, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ name: 'Bút mực' })
});

// E. DELETE: thông thường preflight.
await fetch(endpoint + '/42', {
  method: 'DELETE'
});
```

Những ví dụ này **có thể thay đổi dữ liệu** ở C/D/E. Chỉ chạy trên môi trường thử nghiệm được phép. Không gửi các requests này vào API production để “xem OPTIONS có xuất hiện hay không”.

### Không thể phân loại hoàn hảo bằng một helper tự viết

Một helper chỉ kiểm tra:

```js
const method = init.method || 'GET';
const looksSimple = ['GET', 'HEAD', 'POST'].includes(method);
```

... **không đủ**: còn Content-Type, custom headers, giá trị từng header, body streaming, XHR upload listeners, redirect, preflight cache và browser policies.

## 24. Xử lý response đúng: không gom CORS vào HTTP status

Một hàm client nên tách **HTTP response có thể đọc** khỏi **lỗi không có response mà JS đọc được**:

```js
async function requestCatalog() {
  let response;

  try {
    response = await fetch('https://api.example.test/v1/products', {
      method: 'GET',
      headers: { Accept: 'application/json' }
    });
  } catch (error) {
    return {
      kind: 'no_readable_response',
      possibleCauses: ['CORS', 'network', 'TLS', 'CSP', 'mixed content', 'abort'],
      message: String(error)
    };
  }

  const status = response.status;
  if (status === 204) {
    return { kind: 'completed_without_body', status };
  }
  if (status === 401) {
    return { kind: 'authentication_required', status };
  }
  if (status === 403) {
    return { kind: 'access_denied', status };
  }
  if (!response.ok) {
    return { kind: 'http_error', status };
  }

  const type = response.headers.get('Content-Type') || '';
  if (!type.includes('application/json')) {
    return { kind: 'unexpected_media_type', type, status };
  }

  return {
    kind: 'success',
    status,
    data: await response.json()
  };
}
```

**Hàm không tự retry**, vì còn phải xét method/idempotency, response status và API contract. `fetch()` có thể reject vì CORS hoặc network mà không cung cấp HTTP status để JS đọc; không tự gán `408` hoặc `504` cho một client timeout.

## 25. Java Spring MVC: cấu hình server thay vì cố né preflight

Với frontend tại `http://localhost:5173` và API Java ở `http://localhost:8080`, hai origin khác nhau vì port.

Giả sử backend dùng **Spring Web MVC**. Một cấu hình CORS tập trung minh họa:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class CorsPolicy implements WebMvcConfigurer {
    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins("http://localhost:5173")
            .allowedMethods("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS")
            .allowedHeaders("Content-Type", "Authorization", "If-Match")
            .exposedHeaders("ETag", "Retry-After", "Content-Range")
            .maxAge(600);
    }
}
```

Ví dụ không bật credentialed CORS. Nếu API dùng cookies/session cross-origin, cần thiết kế riêng chính sách `allowCredentials(true)` với **origin cụ thể**, cookie attributes và CSRF protection. Không mở `allowedOrigins("*")` với credentials.

### Khi dùng Spring Security

Security filters có thể xử lý request **trước controller**, khiến preflight `OPTIONS` bị chặn nếu tích hợp CORS không đúng thứ tự. Cần cấu hình tích hợp CORS cho security filter chain theo phiên bản framework và ứng dụng.

```java
// Ví dụ một phần cấu hình SecurityFilterChain với Spring Security 6:
http.cors(org.springframework.security.config.Customizer.withDefaults());

// Authentication, authorization và CSRF policy vẫn phải cấu hình riêng.
// Không tắt CSRF chỉ vì preflight lỗi.
```

**Không giả định annotation `@CrossOrigin` trên controller sẽ luôn sửa được lỗi ở gateway, WAF hoặc authentication filter**, vì response có thể được tạo trước khi tới controller.

### Tránh cấp CORS quá rộng

Cấu hình phương thức/headers nên phản ánh **API contract** và origins frontend thực sự cần. Nếu endpoint chỉ dùng `GET`, không tự thêm mọi methods vào CORS chỉ để preflight khỏi thất bại. Tuy nhiên, **cấp CORS không thay authorization**: mọi request chính vẫn phải qua kiểm tra method/resource/user.

## 26. Dùng `curl`: xem response nhưng không chứng minh browser đã miễn preflight

`curl` không thực thi Same-Origin Policy/CORS giống JavaScript browser. Nó có thể gửi một request thẳng vào API và đọc response dù CORS header thiếu.

### Mô phỏng GET safelisted

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  -H 'Accept: application/json' \
  https://api.example.test/v1/products
```

Response minh họa:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

{"items":[]}
```

### Mô phỏng preflight cho JSON

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type' \
  https://api.example.test/v1/products
```

Response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

### Mô phỏng preflight do `Authorization`

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: GET' \
  -H 'Access-Control-Request-Headers: authorization' \
  https://api.example.test/v1/private
```

**Đây là kiểm thử response preflight của server**, không chứng minh browser có tự phát OPTIONS cho tình huống cụ thể. Cần kiểm chứng với Fetch trong browser và xem DevTools.

### Java `HttpClient` cũng không chạy browser CORS

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class BasicHttpClientExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/v1/products"))
            .header("Accept", "application/json")
            .GET()
            .build();
        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
        System.out.println(response.statusCode());
        System.out.println(response.body());
    }
}
```

Java `HttpClient` không tự áp dụng browser SOP/CORS, nhưng vẫn chịu **DNS/TCP/TLS, HTTP semantics, authentication và authorization** của server. Do đó “Java gọi được” không có nghĩa “browser Fetch sẽ được đọc response”.

## 27. DevTools: phân biệt được miễn preflight với preflight cache

Mở **Network** và **Console** trong browser. Chú ý cả request chính và `OPTIONS` nếu có.

| Cần quan sát | Câu hỏi |
|---|---|
| **Page origin** | `window.location.origin` là gì? |
| **Request URL** | Sau redirect, scheme/host/port đích là gì? |
| **Request method** | `GET`/`HEAD`/`POST` hay `PUT`/`PATCH`/`DELETE`? |
| **Author request headers** | Có `Authorization`, `Content-Type` JSON, `X-*`, `If-Match`, `Range`? |
| **Request body** | `URLSearchParams`, `FormData`, JSON hay streaming? |
| **XHR upload listeners** | Có đăng ký `xhr.upload` progress/load events? |
| **Preflight `OPTIONS`** | Có `Access-Control-Request-Method` và `Access-Control-Request-Headers`? |
| **Preflight cache** | Có thể request trước đã lưu kết quả? |
| **Preflight response** | Status 2xx, ACAO/ACAM/ACAH/ACAC hợp lệ? |
| **Actual response** | ACAO/ACAC hợp lệ cho request chính không? |
| **Cookies** | `credentials`, Domain/Path/SameSite/Secure và privacy rules? |
| **Console errors** | CORS, CSP, mixed content, TLS, redirect hay network? |

### Trường hợp A — GET không OPTIONS, nhưng Fetch reject

`GET` với `Accept: application/json` có thể được gửi trực tiếp. Nếu server trả `200` **thiếu ACAO**, JavaScript vẫn gặp CORS error. **Miễn preflight không có nghĩa miễn CORS.**

### Trường hợp B — GET có OPTIONS

Kiểm tra **`Authorization`**, custom headers, `Range` bất thường hoặc các điều kiện khác. Một GET có custom request header không còn thuộc nhóm đơn giản.

### Trường hợp C — PUT lần đầu có OPTIONS, lần sau không

Có thể browser đang tái sử dụng **preflight cache**. Đừng sửa server chỉ vì số lượng OPTIONS thay đổi.

### Trường hợp D — OPTIONS `401`, request POST/PUT chưa gửi

Preflight bị authentication filter/gateway chặn. Kiểm tra xử lý CORS trước middleware và không yêu cầu cookie trong preflight thông thường.

### Trường hợp E — Không có OPTIONS, response `500`

API có thể đã xử lý một request safelisted rồi trả `500`; frontend đọc được status nếu CORS hợp lệ, hoặc chỉ thấy CORS error nếu response lỗi thiếu ACAO. **Không lẫn HTTP error với CORS error**.

### Trường hợp F — Fetch reject, không thấy HTTP response

Cần kiểm tra DNS, TCP/TLS, CSP `connect-src`, mixed content, browser permissions, abort hoặc timeout. Không gán lỗi này thành status HTTP `408` hoặc `504` khi không có response.

## 28. Các nhầm lẫn thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Mọi cross-origin request đều có OPTIONS.” | Những request CORS-safelisted có thể gửi trực tiếp. |
| “Không có OPTIONS nghĩa là không cần CORS.” | Actual response vẫn phải vượt qua CORS check để JS đọc. |
| “Không thấy OPTIONS nghĩa là request safelisted.” | Có thể preflight cache còn hiệu lực. |
| “GET luôn miễn preflight.” | GET có `Authorization`/custom headers/giá trị không safelisted có thể cần. |
| “POST luôn preflight.” | POST với form-urlencoded/multipart/text/plain phù hợp có thể không cần. |
| “GET là safe nên không preflight.” | Safe theo HTTP khác với CORS-safelisted method/headers. |
| “POST là method safelisted nên không có tác dụng phụ.” | POST có thể tạo đơn/thanh toán; cần CSRF và retry policy. |
| “`Accept: application/json` khiến preflight.” | Accept có thể safelisted nếu giá trị hợp lệ. |
| “`Content-Type: application/json` thuộc nhóm miễn.” | Không, JSON không nằm trong ba MIME essences safelisted. |
| “Đổi Content-Type sang text/plain luôn là cách tối ưu.” | Có thể sai API contract và tạo rủi ro CSRF. |
| “Chỉ cần tên header safelisted, giá trị tùy ý.” | Giá trị còn có giới hạn byte/ký tự/độ dài/cú pháp. |
| “`Authorization` có token sẽ bỏ qua CORS.” | Authorization thường kích hoạt preflight; token vẫn cần server xác minh. |
| “`Range` luôn gây preflight.” | Một single-byte-range hợp lệ có thể safelisted. |
| “`Range` luôn được miễn.” | Multi-range/giá trị không hợp lệ có thể cần preflight. |
| “FormData luôn miễn preflight dù dùng XHR upload listeners.” | Upload event listeners có thể ép preflight. |
| “Streaming POST luôn tương tự POST text/plain.” | ReadableStream body có quy tắc preflight/hỗ trợ riêng. |
| “`Cookie` xuất hiện thì browser bắt buộc preflight.” | Browser-controlled cookies không tự là custom author header gây preflight. |
| “`credentials: include` tự làm OPTIONS.” | Credentials mode một mình không tự gây preflight. |
| “ACAO `*` dùng được với cookie credentials.” | Không hợp lệ cho credentialed CORS response. |
| “Preflight 204 nghĩa request chính thành công.” | Request chính vẫn cần auth/quyền/validation. |
| “Preflight phải có cookie để xác thực.” | CORS preflight thông thường không gửi credentials. |
| “`Access-Control-Allow-Methods` cấp quyền PUT.” | Header chỉ phục vụ CORS; server kiểm tra quyền resource. |
| “`Access-Control-Max-Age` là thời hạn body API.” | Nó cache kết quả preflight, khác HTTP representation cache. |
| “CORS ngăn mọi CSRF vì request khác origin bị chặn.” | Một số requests vẫn đến server, có thể gây side effects. |
| “`no-cors` sửa lỗi và cho JS đọc JSON.” | Response opaque không cung cấp body/status thực tế. |
| “Curl không có OPTIONS nên browser cũng vậy.” | Curl không thực thi browser CORS, không tự preflight. |
| “HTTP/2/3 không cần preflight.” | CORS hoạt động độc lập với cách HTTP frames được biểu diễn. |

## 29. Tình huống tự luyện và đáp án

**Tình huống 1 — Same-origin PUT.** Trang `https://app.example.test` gọi `PUT /api/products/42` cùng origin với body JSON. Browser có cần **CORS** preflight không?

**Đáp án:** **Không**, vì request same-origin. Server vẫn phải kiểm tra authorization/CSRF theo API.

**Tình huống 2 — Cross-origin GET.** Trang `https://app.example.test` gọi `https://api.example.test/v1/products` bằng GET không custom header. Có preflight không?

**Đáp án:** **Thông thường không**. Nhưng actual response vẫn cần ACAO phù hợp để JavaScript đọc.

**Tình huống 3 — GET với Accept.** Thêm `Accept: application/json` vào GET có tự tạo preflight không?

**Đáp án:** **Không trong trường hợp giá trị safelisted thông thường**; `Accept` không đồng nghĩa `Content-Type`.

**Tình huống 4 — GET với Authorization.** Thêm `Authorization: Bearer ...` vào GET cross-origin thì sao?

**Đáp án:** Thường **cần preflight** vì `Authorization` không phải CORS-safelisted author header.

**Tình huống 5 — POST URLSearchParams.** `POST` body từ `new URLSearchParams(...)`, không custom header. Có preflight không?

**Đáp án:** **Thông thường không** nếu các điều kiện khác phù hợp. Request vẫn có thể gây side effects.

**Tình huống 6 — POST JSON.** `POST` với `Content-Type: application/json` nhưng không Authorization. Vì sao có OPTIONS?

**Đáp án:** `application/json` không thuộc các MIME essences CORS-safelisted, nên request thường cần preflight.

**Tình huống 7 — POST text/plain.** Client gửi `Content-Type: text/plain` với string body. Có được kết luận API phải chấp nhận JSON trong string không?

**Đáp án:** **Không.** CORS safelist không thay API contract/media type validation.

**Tình huống 8 — FormData.** Browser gửi FormData bình thường, developer tự thêm `Content-Type: multipart/form-data` không có boundary. Sai ở đâu?

**Đáp án:** Multipart body cần boundary đúng; nên để browser tạo header. Request có thể lỗi parse dù không preflight.

**Tình huống 9 — POST không preflight nhưng CORS lỗi.** Server trả `201` với body JSON nhưng không ACAO. Đơn hàng đã tạo chưa?

**Đáp án:** **Có thể đã tạo**. JavaScript không đọc được response không chứng minh request chưa thực hiện; cần kiểm tra outcome.

**Tình huống 10 — DELETE.** `DELETE` không body, không custom header, cross-origin. Có preflight không?

**Đáp án:** **Có** trong luồng CORS thông thường, vì DELETE không là safelisted method.

**Tình huống 11 — PATCH.** `PATCH` với `text/plain` có được miễn không?

**Đáp án:** **Không** theo điều kiện method, vì PATCH không safelisted.

**Tình huống 12 — X-Requested-With.** GET có `X-Requested-With: XMLHttpRequest`. Browser có thể preflight không?

**Đáp án:** **Có**, vì custom header này không safelisted.

**Tình huống 13 — If-Match.** GET hoặc PUT cross-origin do script thêm `If-Match`. Có preflight không?

**Đáp án:** **Có** trong trường hợp thông thường vì `If-Match` không safelisted; PUT còn không safelisted theo method.

**Tình huống 14 — Single Range.** GET với `Range: bytes=0-499`, không header khác. Tại sao có thể không preflight?

**Đáp án:** Giá trị là một **single-byte-range** thuộc điều kiện safelisted cho `Range`.

**Tình huống 15 — Multi Range.** GET với `Range: bytes=0-99,200-299`. Kết quả?

**Đáp án:** Không phải một single byte range; thông thường **cần preflight**.

**Tình huống 16 — Value quá dài.** Một header `Accept` có giá trị rất dài hoặc chứa byte bị cấm. Có mặc định miễn preflight không?

**Đáp án:** **Không.** Safelisted headers còn có giới hạn độ dài, ký tự/byte và cú pháp.

**Tình huống 17 — XHR upload.** POST FormData có `xhr.upload.addEventListener('progress', ...)`. Có chắc không OPTIONS?

**Đáp án:** **Không.** Upload event listener có thể đặt CORS-preflight flag.

**Tình huống 18 — Streaming body.** POST với `ReadableStream` body là dạng text; chỉ vì POST và text là safelisted có kết luận không preflight?

**Đáp án:** **Không.** Streaming upload có quy tắc preflight và hỗ trợ browser riêng.

**Tình huống 19 — Credentials.** GET cross-origin với `credentials: 'include'`, không custom headers. Credentials có tự kích hoạt OPTIONS?

**Đáp án:** **Không**, credentials mode một mình không tự gây CORS preflight; vẫn cần ACAO/ACAC hợp lệ và cookie policy.

**Tình huống 20 — Wildcard credentials.** Request ở tình huống 19 nhận ACAO `*` và ACAC `true`. Script đọc JSON được không?

**Đáp án:** **Không**, wildcard ACAO không hợp lệ với credentialed Fetch.

**Tình huống 21 — Preflight đã cache.** Một PUT lần thứ nhất có OPTIONS, lần thứ hai không có OPTIONS. PUT thứ hai bỗng trở thành safelisted?

**Đáp án:** **Không.** Có thể browser đang dùng preflight cache; method vẫn không safelisted.

**Tình huống 22 — Preflight 204.** API trả `204` cho OPTIONS rồi `403` cho PUT. Đây có phải CORS sai?

**Đáp án:** **Không nhất thiết.** Preflight chỉ cho phép request về mặt CORS; authorization của PUT có thể từ chối.

**Tình huống 23 — OPTIONS bị 401.** Authentication filter yêu cầu session cookie trên preflight. Vì sao browser không gửi request chính?

**Đáp án:** Preflight thông thường không mang credentials, nên bị chặn; cần cấu hình CORS/filters đúng thứ tự mà vẫn bảo vệ request chính.

**Tình huống 24 — CORS error khác HTTP error.** GET không preflight, DevTools cho thấy HTTP `500` nhưng Fetch reject. Tại sao?

**Đáp án:** Response lỗi có thể thiếu ACAO nên browser chặn đọc; cần xem error handler/gateway và lỗi backend.

**Tình huống 25 — Curl.** `curl -i` tới API không có OPTIONS và đọc được body. Điều đó chứng minh browser không preflight?

**Đáp án:** **Không.** Curl không tự thực thi SOP/CORS như browser Fetch.

**Tình huống 26 — no-cors.** Developer thêm `mode: 'no-cors'`, nhận `status === 0`. Đó có phải HTTP status do server trả?

**Đáp án:** **Không.** Đây có thể là opaque filtered response, không phải một status HTTP 0 trên mạng.

**Tình huống 27 — CSRF.** Một POST form không preflight được gửi tới endpoint thay đổi session. SOP/CORS đã bảo vệ mọi side effect chưa?

**Đáp án:** **Chưa.** Backend cần auth, authorization, CSRF token/Origin checks/SameSite hoặc các biện pháp phù hợp.

**Tình huống 28 — Redirect.** GET safelisted bị redirect sang host khác. Có chỉ cần ACAO ở host ban đầu?

**Đáp án:** **Không.** Phải xét toàn bộ redirect/CORS flow và origin đích theo quy tắc browser.

**Tình huống 29 — localhost.** Frontend `localhost:5173` gọi backend `localhost:8080` bằng GET đơn giản. Browser có thể bỏ OPTIONS nhưng vẫn bị CORS không?

**Đáp án:** **Có.** Khác port là cross-origin; không preflight không miễn actual response CORS check.

**Tình huống 30 — Server cần ETag.** GET không preflight trả `ETag` nhưng JS đọc `response.headers.get('ETag')` ra `null`. Vì sao?

**Đáp án:** Response có thể thiếu `Access-Control-Expose-Headers: ETag`, dù body được phép đọc.

## 30. Checklist: phân loại request đúng trước khi kết luận

1. **So sánh origin trước:** Scheme, host, port có giống nhau không? Nếu same-origin, không cần CORS preflight thông thường.
2. **Nếu cross-origin, xác định request mode** và những chính sách browser liên quan.
3. **Kiểm tra method:** Có thuộc `GET`, `HEAD`, `POST` không?
4. **Kiểm tra tất cả author request headers**, không chỉ `Content-Type`.
5. **Đừng quên `Authorization`, `If-Match`, `X-Requested-With`, custom `X-*`** — chúng thường kích hoạt preflight.
6. **Kiểm tra giá trị safelisted headers:** Cú pháp, byte/ký tự, độ dài và quy tắc tổng độ dài.
7. **Với `Content-Type`**, kiểm tra MIME essence: form-urlencoded, multipart/form-data, text/plain.
8. **Với `Accept`**, nhớ nó mô tả response mong muốn, không phải media type của body gửi lên.
9. **Với `Range`**, xét một byte range hợp lệ hay multi-range.
10. **Với upload**, xét `XMLHttpRequestUpload` listeners, streaming `ReadableStream` và hỗ trợ browser.
11. **Nếu không thấy OPTIONS**, cân nhắc **preflight cache** thay vì kết luận request safelisted.
12. **Nếu có OPTIONS**, kiểm tra `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`.
13. **Kiểm tra preflight response 2xx và ACAO/ACAM/ACAH/ACAC** theo request.
14. **Đừng yêu cầu session cookie trong preflight thông thường**; auth/quyền của request chính phải được bảo vệ riêng.
15. **Với actual response**, kiểm tra ACAO và ACAC nếu credentials mode yêu cầu.
16. **Nếu đọc response headers phụ**, cấu hình `Access-Control-Expose-Headers` phù hợp.
17. **Không dùng `mode: 'no-cors'` để mong đọc JSON**; opaque response không cho quyền đó.
18. **Không lách preflight bằng MIME type sai**, hoặc coi preflight như cơ chế chống CSRF.
19. **Giữ auth, authorization, CSRF và validation** trên mọi endpoint có dữ liệu hoặc tác dụng phụ.
20. **Kiểm tra redirect, cache, gateway và error paths**: HTTP status thành công không bảo đảm CORS thành công.
21. **Dùng DevTools để quan sát browser**, dùng curl/Java để kiểm tra HTTP nhưng không lấy chúng làm bằng chứng browser CORS hoạt động.
22. **Không suy HTTP status từ Fetch rejection** nếu không có `Response` để đọc.

**Kết luận:** Một request cross-origin có thể **miễn preflight** nếu method là `GET`/`HEAD`/`POST`, các request headers và giá trị của chúng đều CORS-safelisted, không có điều kiện ép preflight và không vướng chính sách browser bổ sung. **`POST` form và `GET` có thể được gửi thẳng**, còn **`PUT`, `DELETE`, `Authorization`, custom headers hoặc JSON `Content-Type` thường yêu cầu preflight**. Dù có hay không có `OPTIONS`, browser vẫn cần **quyền đọc actual response theo CORS**, còn server vẫn phải thực hiện **authentication, authorization, CSRF protection và xử lý HTTP request đúng hợp đồng**.

### Tài liệu tham khảo

- [WHATWG Fetch — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): cách browser kiểm tra CORS, preflight, credentials và response filtering.
- [WHATWG Fetch — CORS-safelisted request-header](https://fetch.spec.whatwg.org/#cors-safelisted-request-header): những headers, giới hạn giá trị và single-range được safelist.
- [WHATWG Fetch — CORS-safelisted method](https://fetch.spec.whatwg.org/#cors-safelisted-method): ba methods `GET`, `HEAD` và `POST`.
- [WHATWG Fetch — CORS-preflight cache](https://fetch.spec.whatwg.org/#cors-preflight-cache): cơ chế cache kết quả preflight.
- [WHATWG URL — Origin](https://url.spec.whatwg.org/#origin): xác định origin từ URL.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, headers, content types, status codes và range requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, `Vary` và HTTP representation caching.
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): hướng dẫn preflight, simple requests và credentials.
- [MDN — HTTP Access-Control-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin): response header ACAO và wildcard.
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API): request modes, credentials và cách xử lý `Response`.
- [MDN — XMLHttpRequestUpload](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequestUpload): tác động của upload event listeners với CORS preflight.
- [Spring Security — CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): tích hợp CORS với security filter chain của ứng dụng Java.
