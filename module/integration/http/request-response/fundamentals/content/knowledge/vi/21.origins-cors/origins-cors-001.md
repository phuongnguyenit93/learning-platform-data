# Origin là gì: scheme, host và port

Khi lập trình web, ta thường nghe các cụm từ **cùng origin** (*same-origin*), **khác origin** (*cross-origin*), **Same-Origin Policy (SOP)** và **CORS**. Muốn hiểu tại sao trang `http://localhost:5173` gọi API `http://localhost:8080` lại gặp lỗi CORS, hay tại sao hai subdomain của cùng công ty vẫn được xem là khác origin, trước hết cần nắm đúng cách trình duyệt xác định **origin từ một URL**.

**Origin (nguồn gốc)** của một URL HTTP(S) được xác định bởi bộ ba:

> **Origin = (scheme, host, port)**.

Ví dụ, URL `https://shop.example.test:8443/products?id=42` có origin là **`https://shop.example.test:8443`**. Đường dẫn `/products`, query `?id=42` và fragment nếu có **không thuộc origin**. Nếu thay **bất kỳ một thành phần nào** trong scheme, host hoặc port bằng giá trị khác sau khi chuẩn hóa, hai URL có thể trở thành **cross-origin**.

Bài thuộc chương **Nguồn gốc và CORS** của mô-đun **HTTP request–response fundamentals**. Khái niệm origin là nền tảng để đọc **URL, request headers, response headers, giao tiếp client–server, cookie, cache, CORS và lỗi truyền tải** một cách đúng ngữ nghĩa. Mục tiêu là nhận diện origin chính xác trước khi phân tích một request bị trình duyệt chặn.

## 1. Tách ba thành phần của origin trong một URL

Xét URL:

```text
https://api.example.test:8443/v1/orders/42?expand=items#details
|---|  |--------------| |--| |-----------| |----------| |------|
scheme          host    port    path         query      fragment

Origin = https://api.example.test:8443
```

Ba thành phần chính:

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| **Scheme** | `https` | Lược đồ của URL; với web thường là `http` hoặc `https` |
| **Host** | `api.example.test` | Tên host hoặc địa chỉ IP sau khi được URL parser chuẩn hóa |
| **Port** | `8443` | Cổng logic của dịch vụ; nếu không ghi rõ, URL dùng cổng mặc định của scheme phù hợp |

Những phần **không thuộc origin**:

- **Path:** `/v1/orders/42` — chỉ tài nguyên/đường dẫn được yêu cầu trên host.
- **Query:** `?expand=items` — các tham số truy vấn của URL.
- **Fragment:** `#details` — tham chiếu nội bộ tài liệu; fragment **không được gửi trong HTTP request-target**.
- **User info:** Nếu URL có `username:password@`, phần này **không nằm trong origin**; không nên nhúng thông tin xác thực nhạy cảm vào URL.

Một URL khác path/query/fragment nhưng giữ nguyên scheme, host và port vẫn là **same-origin**.

### Mô hình hình ảnh

```mermaid
flowchart LR
    U["https://api.example.test:8443/v1/orders?limit=10"] --> S["scheme: https"]
    U --> H["host: api.example.test"]
    U --> P["port: 8443"]
    S --> O["Origin: https://api.example.test:8443"]
    H --> O
    P --> O
    U --> X["path/query: không thuộc origin"]
```

Đừng nhầm `api.example.test` với toàn bộ origin: thiếu scheme hoặc port thì chưa thể so sánh chính xác hai origin.

## 2. Scheme: `http` và `https` là hai origin khác nhau

Scheme là phần đứng trước `://`. Với URL web thông dụng:

```text
http://app.example.test
https://app.example.test
```

Hai URL có cùng host nhưng **khác scheme**, do đó **cross-origin**.

| URL A | URL B | Cùng origin? | Lý do |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/b` | **Có** | Scheme, host, port hiệu dụng giống nhau |
| `http://app.example.test/a` | `https://app.example.test/a` | **Không** | Scheme `http` khác `https` |
| `https://app.example.test/a` | `https://app.example.test:443/b` | **Có** | `443` là cổng mặc định của HTTPS |
| `http://app.example.test/a` | `http://app.example.test:80/b` | **Có** | `80` là cổng mặc định của HTTP |
| `http://app.example.test:443/a` | `https://app.example.test/a` | **Không** | Scheme khác, dù hai cổng hiệu dụng đều là 443 |

**Chú ý:** `https` có thêm bảo vệ TLS so với `http`, nhưng **same-origin không phải một phép kiểm tra “cùng mức bảo mật”**. Hai URL khác scheme vẫn khác origin, kể cả khi chúng trỏ đến cùng máy chủ vật lý.

### URL chỉ ghi `//host` thì sao?

```js
const base = 'https://app.example.test/dashboard';
const target = new URL('//api.example.test/v1/items', base);
console.log(target.href);   // https://api.example.test/v1/items
console.log(target.origin); // https://api.example.test
```

Đây là **network-path reference**: nó lấy scheme từ base URL nhưng đổi host sang `api.example.test`. Dù URL mới cũng dùng HTTPS, nó vẫn **cross-origin** với `app.example.test` vì host khác.

## 3. Host: subdomain khác nhau vẫn là cross-origin

Host được so sánh như một thành phần đã chuẩn hóa của URL, không chỉ dựa trên việc các tên cùng thuộc một công ty hay cùng một domain cha.

```text
https://app.example.test
https://api.example.test
```

Hai URL có cùng scheme và port hiệu dụng `443`, nhưng **host khác nhau** (`app` và `api`), nên **cross-origin**.

| URL A | URL B | Cùng origin? | Giải thích |
|---|---|---|---|
| `https://example.test` | `https://www.example.test` | **Không** | `example.test` khác `www.example.test` |
| `https://app.example.test` | `https://api.example.test` | **Không** | Hai subdomain khác nhau |
| `https://APP.example.test/path` | `https://app.example.test/other` | **Có** | Host trong URL HTTP(S) được chuẩn hóa không phân biệt hoa/thường |
| `http://localhost:3000` | `http://127.0.0.1:3000` | **Không** | `localhost` và `127.0.0.1` là hai host khác nhau |
| `https://shop.example.test` | `https://shop.example.test/orders` | **Có** | Chỉ khác path |

Việc hai tên DNS **cùng phân giải đến một địa chỉ IP**, cùng nằm trên một server, dùng cùng chứng chỉ TLS hoặc cùng tổ chức **không khiến chúng tự động same-origin**. Trình duyệt phân biệt dựa trên **origin của URL**, không so sánh doanh nghiệp sở hữu hay IP sau phân giải DNS.

### Host là IP cũng tuân theo quy tắc origin

```text
http://192.0.2.10:8080
http://192.0.2.10:8081  -> cross-origin vì khác port
http://192.0.2.11:8080  -> cross-origin vì khác host
```

Địa chỉ IPv6 đặt trong dấu ngoặc vuông của URL:

```text
http://[::1]:3000
http://[::1]:8080  -> cross-origin vì khác port
```

Đây là lý do một frontend ở `http://localhost:5173` không tự động same-origin với backend ở `http://127.0.0.1:8080`, dù cả hai chạy trên máy của nhà phát triển.

## 4. Port: vì sao `localhost:5173` và `localhost:8080` khác origin?

Port là thành phần thứ ba và rất hay gây lỗi khi chạy dự án local.

```text
Frontend: http://localhost:5173
Backend:  http://localhost:8080

scheme: http = http     (giống)
host:   localhost       (giống)
port:   5173 != 8080    (khác)

Kết luận: cross-origin
```

Ví dụ request từ frontend:

```js
// Code đang chạy ở http://localhost:5173
const response = await fetch('http://localhost:8080/api/products');
```

Đây là **cross-origin fetch**. Khi browser áp dụng CORS, backend cần trả các CORS headers phù hợp để JavaScript đọc được response. Việc cả hai tiến trình chạy trên cùng laptop **không bỏ qua quy tắc origin**.

### Port mặc định và port hiệu dụng

Với URL HTTP(S), khi không khai báo port, parser sử dụng port mặc định:

| Scheme | Port mặc định | Hai URL có cùng origin? |
|---|---|---|
| HTTP | **80** | `http://example.test` và `http://example.test:80` → **Có** |
| HTTPS | **443** | `https://example.test` và `https://example.test:443` → **Có** |
| HTTPS | **443** | `https://example.test` và `https://example.test:8443` → **Không** |
| HTTP | **80** | `http://example.test` và `http://example.test:8080` → **Không** |

Không nên hiểu “URL không viết port” là “port bằng 0” hoặc “không có port trong origin”. Với URL HTTP(S), origin dùng **cổng hiệu dụng**; port mặc định được chuẩn hóa khi so sánh.

### Cùng port nhưng khác scheme/host vẫn không cùng origin

```text
http://app.example.test:443
https://app.example.test:443
-> KHÁC origin: scheme khác

https://app.example.test:8443
https://api.example.test:8443
-> KHÁC origin: host khác
```

Port không tự cung cấp quyền truy cập. Một web server có thể lắng nghe nhiều cổng, nhưng mỗi tổ hợp scheme–host–port vẫn tạo origin riêng.

## 5. Bảng 16 tình huống so sánh origin

Lấy URL gốc **`https://app.example.test/dashboard?tab=home#top`**. Origin của trang này là **`https://app.example.test`**.

| URL cần so sánh | Same-origin? | Thành phần quyết định |
|---|---|---|
| `https://app.example.test/profile` | **Có** | Chỉ khác path |
| `https://app.example.test/dashboard?tab=other` | **Có** | Chỉ khác query |
| `https://app.example.test/dashboard#bottom` | **Có** | Chỉ khác fragment |
| `https://app.example.test:443/api` | **Có** | Port `443` là mặc định của HTTPS |
| `https://APP.example.test/api` | **Có** | Host được chuẩn hóa không phân biệt hoa/thường |
| `https://app.example.test:8443/api` | **Không** | Port khác |
| `http://app.example.test/api` | **Không** | Scheme khác |
| `http://app.example.test:443/api` | **Không** | Scheme khác dù port hiệu dụng cùng 443 |
| `https://api.example.test/api` | **Không** | Subdomain/host khác |
| `https://example.test/api` | **Không** | Host cha khác host đầy đủ |
| `https://www.app.example.test/api` | **Không** | Host khác |
| `https://127.0.0.1/api` | **Không** | Host IP khác |
| `https://localhost/api` | **Không** | Host khác |
| `/api/products` | **Có**, khi resolve dựa trên trang gốc | Relative URL kế thừa origin base |
| `../settings` | **Có**, khi resolve dựa trên trang gốc | Relative URL đổi path |
| `//api.example.test/v1` | **Không**, khi resolve dựa trên trang gốc | Kế thừa `https` nhưng đổi host |

**Không thể so sánh trực tiếp một relative reference như `/api/products` khi chưa biết base URL.** Trình duyệt resolve nó theo `document.baseURI`/ngữ cảnh sử dụng trước khi xác định origin thực tế.

## 6. Kiểm tra origin bằng JavaScript chuẩn

Browser hỗ trợ `URL` và `location.origin` để phân tích URL đã chuẩn hóa. Đừng tự tách chuỗi bằng `split(':')` vì có thể nhầm scheme, IPv6, default port hoặc user info.

```js
const urls = [
  'https://app.example.test/dashboard',
  'https://app.example.test:443/orders',
  'https://app.example.test:8443/orders',
  'http://app.example.test/orders',
  'https://api.example.test/orders'
];

for (const input of urls) {
  const url = new URL(input);
  console.log({
    href: url.href,
    protocol: url.protocol, // 'https:'
    hostname: url.hostname, // 'app.example.test'
    port: url.port,         // '' nếu dùng port mặc định
    origin: url.origin
  });
}
```

Kết quả cần chú ý:

```text
new URL('https://app.example.test:443/orders').origin
  -> 'https://app.example.test'

new URL('https://app.example.test:8443/orders').origin
  -> 'https://app.example.test:8443'

new URL('http://app.example.test/orders').origin
  -> 'http://app.example.test'
```

**`URL.port === ''` không có nghĩa origin không xét port.** Giá trị rỗng ở đây cho biết URL không có **non-default port** được ghi trong dạng chuẩn hóa.

### Hàm so sánh hai URL

```js
function isSameOrigin(urlA, urlB, baseUrl) {
  const a = new URL(urlA, baseUrl);
  const b = new URL(urlB, baseUrl);
  return a.origin === b.origin;
}

const base = 'https://app.example.test/dashboard';

console.log(isSameOrigin('/api/products', '/api/orders', base)); // true
console.log(isSameOrigin('/api', 'https://api.example.test/v1', base)); // false
console.log(isSameOrigin('https://app.example.test:443/a',
                         'https://app.example.test/b', base)); // true
```

Hàm này phù hợp để **minh họa/so sánh các URL HTTP(S) thông thường**. Với opaque origins hoặc những scheme đặc biệt, chỉ so sánh chuỗi `URL.origin` là **không đủ** để chứng minh hai origin opaque có cùng định danh nội bộ; chúng có thể cùng được serialize thành `"null"` nhưng vẫn là các origin khác nhau.

### Kiểm tra origin của trang hiện tại

```js
console.log(window.location.origin);
// Ví dụ: 'http://localhost:5173'

const endpoint = new URL('/api/products', document.baseURI);
console.log(endpoint.origin);
// Origin phụ thuộc base URL đã được resolve.
```

Đối với trang có HTML `<base href="...">`, `document.baseURI` có thể khác origin của document nếu base trỏ đến URL khác. Vì vậy khi muốn so sánh **với origin của trang đang thực thi**, dùng `window.location.origin` hoặc `document.location.origin`; khi muốn biết đích thật của relative URL, resolve theo base phù hợp.

## 7. Same-origin khác same-site như thế nào?

Hai khái niệm **origin** và **site** khác nhau, dù cùng liên quan trình duyệt và bảo mật web.

- **Origin** xét **scheme + host + port**.
- **Site** theo cách hiểu hiện đại thường dựa trên **scheme + registrable domain** (*schemeful site*), với quy tắc đặc biệt cho IP/localhost và các origin đặc biệt. Registrable domain được xác định dựa trên **Public Suffix List**, không chỉ cắt chuỗi ở dấu chấm cuối cùng.

Ví dụ:

```text
https://app.example.test:443
https://api.example.test:8443

origin khác nhau (host và port khác)
site cùng schemeful site https://example.test
```

| URL A | URL B | Same-origin? | Same-site theo schemeful site? |
|---|---|---|---|
| `https://app.example.test` | `https://app.example.test/path` | **Có** | **Có** |
| `https://app.example.test` | `https://api.example.test` | **Không** | **Có**, cùng registrable domain và scheme |
| `https://app.example.test` | `https://api.example.test:8443` | **Không** | **Có**, port không làm đổi site |
| `http://app.example.test` | `https://app.example.test` | **Không** | **Không** theo schemeful site |
| `https://app.example.test` | `https://other.example.org` | **Không** | **Không** |

**Same-site không tự làm cho request same-origin.** Đây là lỗi suy luận thường gặp khi một hệ thống có nhiều subdomain: cookie có thể được xử lý theo tiêu chí site, nhưng JavaScript vẫn chịu **Same-Origin Policy/CORS** khi gọi host khác.

### Vì sao cần biết “site” khi học origin?

Các thuộc tính cookie như **`SameSite=Lax`, `SameSite=Strict` và `SameSite=None`** liên quan hành vi cookie trong ngữ cảnh **cross-site**, không phải chỉ so sánh `location.origin`. Trong khi đó `fetch` mặc định gửi credentials theo **same-origin**, dù hai host khác nhau có thể thuộc cùng site.

**Không nhầm:**

```text
Cùng site không đủ => CORS tự động cho phép.
Khác origin không luôn => khác site.
Cookie cùng site không luôn => fetch tự gửi cookie theo mặc định.
```

## 8. Same-Origin Policy bảo vệ những điều gì?

**Same-Origin Policy (SOP)** là một tập quy tắc bảo mật của browser, dùng origin để hạn chế một tài liệu/script đọc hoặc thao tác dữ liệu của origin khác theo những cách nhạy cảm.

Ví dụ trang `https://app.example.test` nhúng iframe:

```html
<iframe src="https://accounts.example.test/profile"></iframe>
```

Trang mẹ và iframe **cross-origin** vì host khác. Script ở trang mẹ không được tự do truy cập DOM riêng tư của iframe:

```js
const frame = document.querySelector('iframe');

// Khi iframe là cross-origin, việc đọc DOM bên trong bị SOP hạn chế.
try {
  console.log(frame.contentWindow.document.body.innerText);
} catch (error) {
  console.log('Không được phép đọc DOM cross-origin:', error.name);
}
```

Điều quan trọng là **SOP không cấm mọi tương tác cross-origin**:

- Browser có thể tải ảnh, stylesheet, script hoặc nhúng tài nguyên cross-origin tùy loại tài nguyên và chính sách liên quan.
- Browser có thể gửi một số request cross-origin, ví dụ form submission hoặc request `fetch` theo quy tắc áp dụng.
- **Đọc response bằng JavaScript** hoặc truy cập DOM cross-origin có những hạn chế bảo mật riêng.
- Cơ chế tiêu chuẩn như **CORS** hoặc **`postMessage`** cho phép một số tương tác có kiểm soát; chúng không tự vô hiệu hóa toàn bộ SOP.

### Ví dụ: ảnh tải được không có nghĩa đọc được mọi dữ liệu

```html
<img src="https://cdn.example.test/logo.png" alt="Logo">
```

Trình duyệt có thể hiển thị ảnh cross-origin. Nhưng không thể suy ra script có quyền đọc tùy ý mọi response từ `cdn.example.test`. Ví dụ, việc đưa ảnh cross-origin vào canvas rồi cố đọc pixels có thể làm canvas bị **tainted**, trừ khi cơ chế CORS và điều kiện thích hợp cho phép.

**Kết luận:** *Có thể tải/hiển thị* và *có thể đọc bằng JavaScript* là hai quyền khác nhau.

## 9. CORS liên quan origin ra sao?

**CORS (Cross-Origin Resource Sharing)** là cơ chế dựa trên HTTP headers để một server cho browser biết những origin nào được phép **truy cập response cross-origin theo mô hình CORS**.

Giả sử:

```text
Frontend: https://app.example.test
API:      https://api.example.test

Hai origin khác nhau vì host khác.
```

Frontend gọi:

```js
const response = await fetch('https://api.example.test/v1/products');
const products = await response.json();
```

Browser có thể gửi request có header:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: */*

```

API cho phép JavaScript từ origin của frontend đọc response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json
Cache-Control: no-store

[{"id":42,"name":"Bút mực"}]
```

Ở đây:

- `Origin: https://app.example.test` là **origin của ngữ cảnh gửi request**, không phải host của API.
- `Host: api.example.test` là **host đích** của request HTTP/1.1.
- `Access-Control-Allow-Origin` là **response header** do server trả để browser kiểm tra quyền truy cập response theo CORS.
- `Vary: Origin` giúp cache xử lý chính xác khi response header CORS **thay đổi theo request Origin**.

**CORS không cấp quyền gọi API về nghiệp vụ.** Một response có `Access-Control-Allow-Origin` đúng vẫn có thể trả `401 Unauthorized` hoặc `403 Forbidden` nếu user thiếu credential/quyền.

### CORS không đồng nghĩa “request không được gửi”

Với một số request cross-origin **không cần preflight**, browser có thể **đã gửi request đến server** trước khi kiểm tra response có CORS headers cho phép đọc hay không. Nếu response không được phép, JavaScript có thể thấy **network-like error** dù server đã nhận và xử lý request.

Với các request **cần preflight**, browser gửi `OPTIONS` trước. Nếu preflight không được chấp nhận, request chính có thể **chưa được gửi**. Vì vậy không thể kết luận có hay không có side effect chỉ từ dòng lỗi CORS trong console.

## 10. Preflight xảy ra khi nào?

Một request cross-origin có method hoặc headers **không thuộc tập CORS-safelisted** có thể kích hoạt **preflight**. Ví dụ một `PUT` mang `Content-Type: application/json` và `Authorization`:

```js
await fetch('https://api.example.test/v1/products/42', {
  method: 'PUT',
  headers: {
    'Content-Type': 'application/json',
    'Authorization': 'Bearer <access-token>'
  },
  body: JSON.stringify({ name: 'Bút mực xanh' })
});
```

Browser có thể gửi:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

Server phản hồi preflight phù hợp:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin

```

Nếu browser chấp nhận các điều kiện CORS, nó mới tiếp tục request `PUT` thực tế, vốn **vẫn phải được server xác thực/phân quyền**. `Access-Control-Max-Age` là gợi ý thời gian cache kết quả preflight trong giới hạn của browser, **không phải quota hay thời gian sống token**.

### Không phải mọi cross-origin request đều preflight

Ví dụ một `GET` thông thường hoặc request `POST` sử dụng headers và content type thuộc tập safelisted có thể **không cần preflight**, mặc dù vẫn cross-origin và vẫn cần CORS hợp lệ để JavaScript đọc response.

Ngược lại, chỉ cần thêm một request header không safelisted như `Authorization` là request có thể cần preflight dù method là `GET`. Tập điều kiện safelisted của Fetch/CORS có quy tắc chi tiết về **method, headers, giá trị header và content type**; không nên giản lược thành “cứ `GET` là không preflight” hoặc “cứ `POST` là preflight”.

## 11. `Host`, `Origin` và `Access-Control-Allow-Origin` là ba thứ khác nhau

Một tình huống đọc HTTP cần phân biệt:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test
Content-Type: application/json

{"productId":42,"quantity":1}
```

| Trường | Vai trò | Trong ví dụ |
|---|---|---|
| **Request target/URL** | Điểm đến mà client yêu cầu | `https://api.example.test/v1/orders` |
| **`Host`** | Authority/host đích trong HTTP/1.1 | `api.example.test` |
| **`Origin`** | Origin của ngữ cảnh tạo request theo quy tắc browser | `https://shop.example.test` |
| **`Access-Control-Allow-Origin`** | Response header cho browser đánh giá CORS | Ví dụ `https://shop.example.test` |
| **`Referer`** | Có thể cho biết URL trang giới thiệu, theo chính sách referrer | Không thay thế `Origin` hoặc xác thực |

`Host`/`:authority` không đồng nghĩa `Origin`. Một HTTP request tới API có thể mang **host đích khác origin của trang khởi tạo**, và chính đó là tình huống cross-origin.

### Trong HTTP/2 và HTTP/3

HTTP/2/HTTP/3 không truyền request line dạng văn bản `GET /v1/orders HTTP/1.1`. Các thông tin URL được biểu diễn qua pseudo-headers:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/orders
origin: https://shop.example.test
```

Đây là bản **minh họa nội dung header fields**, không phải dump frames trên đường truyền. Origin của **đích** vẫn được xác định từ scheme, host và port của URL. Header `Origin` khi có vẫn chỉ ngữ cảnh tạo request; **cách biểu diễn HTTP/2/3 không thay đổi định nghĩa same-origin**.

### Header `Origin` không xuất hiện trong mọi request

Browser phát `Origin` theo các quy tắc của Fetch và ngữ cảnh request, **không phải tất cả `GET` đều có `Origin`**. Header cũng có thể mang giá trị **`null`** cho opaque origin. Không nên kết luận “thiếu `Origin` nghĩa là same-origin” trong mọi tình huống, hoặc “giá trị `Origin` chứng minh client đã đăng nhập”.

Với các HTTP client ngoài browser như `curl`, code có thể tự gắn header `Origin`. Bởi vậy **`Origin` không phải credential hay chữ ký chống giả mạo**; server vẫn phải kiểm tra authentication, authorization và bảo vệ CSRF nếu ứng dụng dùng cookie/session.

## 12. Cookie, `SameSite` và `fetch(credentials)`: khác origin chưa chắc khác site

Ví dụ:

```text
Trang: https://app.example.test
API:   https://api.example.test

=> Khác origin (host khác)
=> Cùng schemeful site (https + example.test)
```

Nếu ứng dụng dùng session cookie, cần xét đồng thời:

1. Cookie có thuộc host/domain/path và các thuộc tính thích hợp để gửi đến API không?
2. `SameSite` có cho phép gửi trong **ngữ cảnh site** hiện tại không?
3. `fetch` đang dùng **credentials mode** nào?
4. Response CORS có cho phép origin đó **với credentials** không?
5. Trình duyệt/chính sách quyền riêng tư có chặn cookie trong ngữ cảnh ấy không?

### `fetch` mặc định không gửi cookie cho một origin khác

```js
// Chạy trên https://app.example.test
await fetch('https://api.example.test/me');
// Credentials mode mặc định của fetch là "same-origin":
// không tự gửi cookie cho api.example.test vì đây là cross-origin.
```

Nếu hợp đồng API cho phép cookie/session cross-origin, client có thể dùng:

```js
const response = await fetch('https://api.example.test/me', {
  credentials: 'include',
  headers: { Accept: 'application/json' }
});
```

Với credentialed CORS response, server phải cấu hình CORS thích hợp:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json
Cache-Control: private, no-store

{"id":7,"displayName":"An"}
```

Khi gửi credentials, **không được dùng `Access-Control-Allow-Origin: *` để cho phép JavaScript đọc credentialed response**. Giá trị `Access-Control-Allow-Credentials` cần là `true` theo cú pháp quy định; server nên chỉ cho phép những origins cụ thể nằm trong chính sách tin cậy.

**`credentials: 'include'` không tự bảo đảm cookie được gửi**: host/domain, `Secure`, `SameSite`, third-party-cookie policies và các điều kiện browser vẫn có hiệu lực. Tương tự, CORS hợp lệ **không chứng minh user có quyền đọc `/me`** — backend vẫn cần session hợp lệ.

### CORS không thay thế bảo vệ CSRF

Một trang ác ý có thể tìm cách gây ra request cross-site, chẳng hạn bằng HTML form, mà **không cần đọc response bằng JavaScript**. Vì thế chỉ kiểm tra `Access-Control-Allow-Origin` **không phải bảo vệ toàn diện khỏi Cross-Site Request Forgery (CSRF)**.

Với session cookie và các thao tác có tác dụng phụ, ứng dụng cần cân nhắc **CSRF tokens, SameSite, kiểm tra Origin/Referer theo chính sách, nội dung request và các biện pháp phía server phù hợp**. Đừng coi `Origin` là bằng chứng xác thực vì client ngoài browser có thể tự tạo header này.

## 13. `Access-Control-Allow-Origin: *`: khi nào dùng và khi nào không?

Với tài nguyên **công khai và không sử dụng credentials**, server có thể cho phép nhiều origins đọc:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Content-Type: application/json

{"service":"public-catalog","version":"1"}
```

Với dữ liệu cá nhân hoặc request dùng credentials, server thường phải dùng **origin được cho phép cụ thể**, kèm `Access-Control-Allow-Credentials: true` nếu muốn browser đọc credentialed response.

| Response CORS | Fetch có `credentials: 'include'` | Browser cho phép đọc theo CORS? |
|---|---|---|
| `Access-Control-Allow-Origin: *` | **Có** | **Không**, wildcard không hợp lệ cho credentialed response |
| `Access-Control-Allow-Origin: https://app.example.test` và `Access-Control-Allow-Credentials: true` | **Có**, từ origin được phép | **Có thể**, nếu các điều kiện CORS khác cũng thỏa |
| `Access-Control-Allow-Origin: https://app.example.test` nhưng thiếu `Access-Control-Allow-Credentials` | **Có** | **Không** đối với credentialed response |
| `Access-Control-Allow-Origin: *` | **Không** | **Có thể**, với request/response phù hợp |

Nếu server phản chiếu giá trị `Origin` vào `Access-Control-Allow-Origin`, nó cần **kiểm tra allowlist trước**. Phản chiếu mọi origin tùy ý và bật credentials có thể làm lộ dữ liệu người dùng cho website không đáng tin cậy. Với response thay đổi theo request `Origin`, cần xem `Vary: Origin` để các cache dùng chung không tái sử dụng sai biến thể.

## 14. Opaque origin: tại sao đôi khi origin hiển thị `null`?

Không phải mọi URL có origin dạng bộ ba scheme–host–port. Theo mô hình bảo mật web hiện đại, một số ngữ cảnh sử dụng **opaque origin** — origin có định danh nội bộ riêng, **không so sánh bằng bộ ba HTTP(S) thông thường**.

Ví dụ các trường hợp cần chú ý:

- **`data:` URLs** thường tạo tài liệu với **opaque origin mới**.
- **Sandboxed iframe** không được cấp `allow-same-origin` thường có **opaque origin**.
- **`file:` URLs** có cách xử lý origin phụ thuộc triển khai/browser và những quy tắc bảo mật đặc biệt; không nên giả định mọi file cùng thư mục là same-origin.
- **`about:blank`** và `srcdoc` trong nhiều ngữ cảnh có thể **kế thừa origin từ tài liệu tạo ra chúng**; không được mặc định mọi trang trống là opaque.
- **`blob:` URLs** trong những trường hợp thông thường gắn với origin của môi trường tạo Blob URL, nhưng phải tuân theo các quy tắc URL/browser tương ứng, không đơn giản suy từ phần text hiển thị.

Một opaque origin khi serialize có thể trở thành chuỗi **`"null"`**:

```http
Origin: null
```

**`Origin: null` không có nghĩa request chắc chắn đến từ localhost, không có origin, hoặc có thể tin cậy.** Hai opaque origins khác nhau có thể cùng serialize thành `"null"` mà **không same-origin** với nhau.

### Nguy hiểm khi cấp CORS cho `null`

Một server trả:

```http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
```

... có thể vô tình cho phép các ngữ cảnh opaque không đáng tin cậy tiếp cận dữ liệu nếu điều kiện CORS/credentials khác phù hợp. **Không mặc định coi `null` là một origin tin cậy**. Chỉ cho phép theo chính sách bảo mật đã phân tích rõ rủi ro.

## 15. Cross-origin iframe và cách giao tiếp đúng bằng `postMessage`

Nếu trang cha và iframe khác origin, SOP không cho phép trang cha đọc tùy ý DOM của iframe. Khi hai bên thực sự cần trao đổi thông tin, có thể dùng **`window.postMessage`** với kiểm soát origin rõ ràng.

Trang cha `https://app.example.test`:

```html
<iframe id="payment-frame" src="https://pay.example.test/widget"></iframe>
```

```js
const iframe = document.getElementById('payment-frame');

iframe.addEventListener('load', () => {
  iframe.contentWindow.postMessage(
    { type: 'START_CHECKOUT', orderId: 481 },
    'https://pay.example.test'
  );
});
```

Phía iframe `https://pay.example.test`:

```js
window.addEventListener('message', event => {
  if (event.origin !== 'https://app.example.test') return;

  if (event.data && event.data.type === 'START_CHECKOUT') {
    // Tiếp tục xác minh dữ liệu và quyền ở tầng ứng dụng.
    console.log('Checkout request:', event.data.orderId);
  }
});
```

**Hai yêu cầu quan trọng:**

1. Khi gửi dữ liệu nhạy cảm, dùng **`targetOrigin` cụ thể** thay vì `'*'`.
2. Khi nhận, kiểm tra **`event.origin`**, và nếu cần cả **`event.source`**, định dạng message và quyền ứng dụng. `postMessage` là kênh trao đổi có kiểm soát, không phải cách bỏ qua mọi yêu cầu xác thực.

## 16. Chẩn đoán lỗi CORS: một quy trình dựa trên origin

Giả sử browser console hiển thị lỗi:

```text
Access to fetch at 'http://localhost:8080/api/products'
from origin 'http://localhost:5173'
has been blocked by CORS policy ...
```

Hãy lần lượt:

1. **Xác định origin của trang:** `window.location.origin`, ví dụ `http://localhost:5173`.
2. **Xác định URL đích sau khi resolve:** `http://localhost:8080/api/products`.
3. **So sánh bộ ba:** Scheme và host giống, **port khác**, nên cross-origin.
4. **Kiểm tra method và request headers:** `GET` thông thường hay `POST` JSON/`PUT`/`Authorization`?
5. **Xem Network:** Có preflight `OPTIONS` không, và request chính có được gửi không?
6. **Xem response CORS headers:** `Access-Control-Allow-Origin` khớp origin trang chưa? Nếu dùng credentials, có `Access-Control-Allow-Credentials: true` không?
7. **Nếu cần đọc headers phụ:** `Access-Control-Expose-Headers` đã liệt kê các trường cần thiết chưa?
8. **Xác định tầng trả lỗi:** API, reverse proxy, CDN hay authentication middleware? Response `401`/`500` cũng cần CORS cấu hình phù hợp nếu JS phải đọc.
9. **Kiểm tra các cơ chế khác:** Mixed content (HTTPS gọi HTTP), CSP `connect-src`, cookie policies, DNS/TLS, redirect tới origin khác.
10. **Không suy đoán request chưa xử lý:** Với request không preflight, server có thể đã nhận request dù JS không đọc được response.

### Ma trận chẩn đoán nhanh

| Triệu chứng | Điều cần kiểm tra | Không nên kết luận |
|---|---|---|
| Frontend `localhost:5173` gọi API `localhost:8080` bị chặn | Port khác → cross-origin; ACAO của backend | “Cùng máy nên SOP không áp dụng” |
| Frontend `https://app.example.test` gọi `https://api.example.test` | Host khác dù cùng parent domain | “Cùng domain cha nên same-origin” |
| `GET` không đọc được response | Response ACAO, CORS mode, redirect, credentials | “GET chắc chắn không cần CORS” |
| `PUT` bị báo CORS trước khi gửi | Preflight `OPTIONS`, ACAM/ACAH, ACAO | “Server đã xử lý PUT rồi trả 403” |
| JavaScript `fetch` reject | Network, CORS, CSP, TLS, mixed content | “Server chắc chắn trả HTTP 500” |
| Cookie không đi cùng cross-origin fetch | `credentials`, Domain/Path/SameSite/Secure, browser policy | “Thiếu ACAO là nguyên nhân duy nhất” |
| `no-cors` fetch có `status === 0` | Response opaque, body không đọc được | “Status 0 là mã HTTP do server trả” |
| Curl gọi API thành công nhưng browser lỗi | Browser thực thi CORS, curl thì không | “API có thể dùng curl nên CORS đã đúng” |

## 17. Vì sao `mode: 'no-cors'` không phải cách sửa lỗi?

Trong browser:

```js
const response = await fetch('https://api.example.test/private', {
  mode: 'no-cors'
});

console.log(response.type);   // Thường là 'opaque'
console.log(response.status); // 0 với opaque response
```

`no-cors` **không cho JavaScript đọc tự do response cross-origin**. Response bị hạn chế có kiểu **opaque**, nên code không thể lấy body/headers/status HTTP thực tế như một response CORS được cấp phép. Fetch `no-cors` còn đặt giới hạn cho method và request headers.

**`status === 0` của opaque response không phải HTTP status 0 trên đường truyền.** Đây là trạng thái của giao diện Fetch đối với response bị lọc. Không dùng `mode: 'no-cors'` để xử lý lỗi CORS của API JSON.

Nếu frontend và backend do cùng đội vận hành, cách đúng là:

- Cấu hình backend trả CORS headers chính xác, bao gồm response lỗi và preflight.
- Hoặc phục vụ frontend và API sau **cùng một origin** thông qua reverse proxy có cấu hình đúng.
- Duy trì kiểm tra xác thực, phân quyền và CSRF tương ứng, không tắt bảo mật để “cho chạy được”.

## 18. Dùng cùng origin thông qua reverse proxy trong môi trường phát triển

Giả sử frontend chạy ở `http://localhost:5173`, backend thực sự ở `http://localhost:8080`. Một dev proxy có thể cho browser gọi:

```js
// Trang chạy trên http://localhost:5173
const response = await fetch('/api/products');
// Browser gửi request tới http://localhost:5173/api/products
```

Dev server proxy request `/api/products` sang backend `http://localhost:8080` **ở phía server**:

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Frontend Server :5173
    participant A as Backend API :8080
    B->>F: GET /api/products
    Note over B,F: Same-origin theo URL browser thấy
    F->>A: Proxy GET /api/products
    A-->>F: 200 JSON
    F-->>B: 200 JSON
```

Từ góc nhìn của browser, request đích là `http://localhost:5173/api/products`, nên không cần CORS cho một lời gọi fetch same-origin thông thường. Hop từ frontend server tới backend là **giao tiếp server–server**, không chịu chính sách CORS của browser theo cách tương tự.

**Đây không có nghĩa backend tự biến thành cùng origin.** Reverse proxy thay đổi **URL mà browser trực tiếp yêu cầu**, và cần cấu hình routing, cookies, headers, TLS và kiểm soát an ninh đúng. Không dùng proxy mở cho bất kỳ đích nào hoặc tin tưởng tùy ý các headers chuyển tiếp do client cung cấp.

### Phân biệt reverse proxy với redirect

- **Reverse proxy:** Browser gọi `http://localhost:5173/api/products`; frontend server chuyển tiếp nội bộ tới `:8080`. Browser vẫn thấy origin `:5173`.
- **HTTP redirect:** Server trả `3xx` + `Location: http://localhost:8080/api/products`; browser tự gửi request tới origin `:8080`, lúc này **cross-origin**.

Đừng coi redirect sang backend là cách thay thế tương đương một reverse proxy same-origin.

## 19. Thử nghiệm bằng `curl` và Developer Tools

`curl` có thể mô phỏng header `Origin` và quan sát response, nhưng **curl không thực thi CORS như browser**. Hãy dùng curl để kiểm tra HTTP headers, rồi dùng browser để xác minh chính sách thực tế.

### Request cross-origin không preflight trong tình huống minh họa

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  -H 'Accept: application/json' \
  https://api.example.test/v1/products
```

Quan sát các trường như:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

[{"id":42,"name":"Bút mực"}]
```

### Mô phỏng preflight

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/v1/products/42
```

Trong response, kiểm tra:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin

```

**Các kết quả minh họa không phải lời hứa rằng URL `example.test` hoạt động.** Với ứng dụng thật, cần đối chiếu allowlist, method, headers và credential policy.

### Đọc Network tab

| Mục | Giá trị cần quan sát |
|---|---|
| **Page URL** | Scheme, host, port của trang khởi tạo |
| **Request URL** | Scheme, host, port của endpoint sau khi resolve/redirect |
| **Request Method** | `GET`, `POST`, `PUT`, `OPTIONS`? |
| **Request Headers** | Có `Origin`, `Content-Type`, `Authorization`, `Access-Control-Request-Method` không? |
| **Response Headers** | `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, `Vary` có phù hợp? |
| **Preflight** | Có request `OPTIONS` trước request chính không? Nó thành công và được chấp nhận không? |
| **Status/Console** | Có status HTTP thật hay chỉ network/CORS error không? |
| **Redirect chain** | Request cuối có đi sang origin khác không? |
| **Cookies** | Cookie có được gửi theo Domain/Path/SameSite/Secure/credentials mode không? |

**Lưu ý:** `Origin` là header do browser kiểm soát trong những ngữ cảnh tương ứng; JavaScript `fetch` không thể tùy ý đặt nó như một request header ứng dụng bình thường. Curl hoặc các client ngoài browser có thể phát request thủ công khác với browser.

## 20. Các hiểu nhầm thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Origin là domain.” | Origin HTTP(S) gồm **scheme + host + port**. |
| “Hai URL cùng host luôn same-origin.” | Scheme hoặc port khác vẫn cross-origin. |
| “Path/query khác thì origin khác.” | Path/query/fragment **không thuộc origin**. |
| “`https://host` khác `https://host:443`.” | Cùng origin vì `443` là port HTTPS mặc định. |
| “`localhost:3000` và `localhost:8080` cùng origin vì cùng máy.” | Port khác nên cross-origin. |
| “`localhost` và `127.0.0.1` là cùng origin.” | Host khác, dù cả hai có thể tới loopback. |
| “Subdomain cùng công ty sẽ same-origin.” | `app.example.test` và `api.example.test` khác host. |
| “Same-site và same-origin là một.” | Same-site thường xét registrable domain và scheme, không xét host/port như origin. |
| “CORS là cơ chế xác thực.” | CORS điều khiển browser đọc/chia sẻ response; **không xác thực user**. |
| “Request bị CORS block chắc chắn chưa đến server.” | Một số request được gửi rồi mới bị browser chặn đọc response. |
| “Mọi cross-origin request đều cần preflight.” | Chỉ các request thỏa điều kiện preflight theo Fetch/CORS mới cần. |
| “`Access-Control-Allow-Origin: *` dùng được với cookie credentials.” | Không hợp lệ để JS đọc credentialed CORS response. |
| “`credentials: 'include'` đảm bảo cookie luôn được gửi.” | Cookie policy, SameSite/Secure/Domain và browser controls vẫn áp dụng. |
| “`mode: 'no-cors'` giải quyết lỗi CORS.” | Nó làm response opaque và JavaScript **không đọc được dữ liệu**. |
| “`response.status === 0` là HTTP status server gửi.” | Có thể là opaque filtered response của Fetch, không phải HTTP status trên mạng. |
| “`Origin: null` là một origin tin cậy.” | Có thể đại diện opaque origins khác nhau; không tự cho phép. |
| “Có CORS thì không cần bảo vệ CSRF.” | CORS không bảo vệ toàn bộ tác dụng phụ của cross-site requests. |
| “Dùng cùng IP/cùng TLS certificate nghĩa là cùng origin.” | Origin so sánh URL components, không dựa vào DNS/backend/certificate. |
| “Reverse proxy và redirect đều giúp browser giữ nguyên origin.” | Proxy có thể giữ URL same-origin; redirect tới host/port khác là cross-origin. |

## 21. Tình huống tự luyện và đáp án

**Tình huống 1 — Khác path.** Trang `https://app.example.test/home` gọi `https://app.example.test/api/orders`. Có cross-origin không?

**Đáp án:** **Không.** Scheme, host, port hiệu dụng đều giống; path khác không tính vào origin.

**Tình huống 2 — Khác scheme.** Trang `http://app.example.test` gọi `https://app.example.test/api`. Có same-origin không?

**Đáp án:** **Không.** `http` và `https` là hai schemes khác nhau.

**Tình huống 3 — Port mặc định.** Trang `https://app.example.test` gọi `https://app.example.test:443/api`. Có khác origin không?

**Đáp án:** **Không.** `443` là port mặc định của HTTPS nên sau chuẩn hóa hai origin bằng nhau.

**Tình huống 4 — Port local.** Frontend `http://localhost:5173` gọi backend `http://localhost:8080`. Vì sao gặp CORS?

**Đáp án:** Hai port khác nhau tạo **cross-origin**. Browser cần CORS policy phù hợp để đọc response, hoặc có thể dùng same-origin reverse proxy.

**Tình huống 5 — Subdomain.** `https://app.example.test` gọi `https://api.example.test`. Hai URL same-site nhưng có same-origin không?

**Đáp án:** **Không** same-origin vì host khác. Chúng có thể same-site theo schemeful site `https://example.test`.

**Tình huống 6 — Cùng IP.** Hai host `app.example.test` và `api.example.test` phân giải tới cùng IP. Điều này có làm hai origin giống nhau?

**Đáp án:** **Không.** Origin phụ thuộc scheme, host và port của URL, không phụ thuộc kết quả DNS.

**Tình huống 7 — GET bị chặn đọc.** `fetch` cross-origin gửi `GET`, server trả `200` nhưng không có ACAO. JavaScript đọc JSON được không?

**Đáp án:** Thường **không** theo CORS. Browser có thể đã gửi request nhưng không cho JavaScript truy cập response.

**Tình huống 8 — PUT kèm Authorization.** `PUT` cross-origin có `Content-Type: application/json` và `Authorization`. Browser có thể làm gì trước `PUT`?

**Đáp án:** Gửi **CORS preflight `OPTIONS`** với `Origin`, `Access-Control-Request-Method` và `Access-Control-Request-Headers`. Nếu không được phép, `PUT` có thể không được gửi.

**Tình huống 9 — Dùng wildcard và credentials.** API trả `Access-Control-Allow-Origin: *`, frontend fetch dùng `credentials: 'include'`. Browser có cho JS đọc credentialed response không?

**Đáp án:** **Không.** Cần origin cụ thể được cho phép và `Access-Control-Allow-Credentials: true` cùng các điều kiện CORS khác.

**Tình huống 10 — Cookie same-site.** Trang và API ở hai subdomain cùng site, nhưng `fetch` không có `credentials: 'include'`. Cookie có tự gửi chỉ vì same-site không?

**Đáp án:** **Không mặc định** với Fetch cross-origin; credentials mode mặc định là `same-origin`. Cần xét thêm cookie policies.

**Tình huống 11 — `no-cors`.** Developer thêm `mode: 'no-cors'`, nhận `response.type === 'opaque'` và `status === 0`. API có trả HTTP 0 không?

**Đáp án:** **Không.** Opaque response che status và body thực tế; số 0 không phải HTTP status được server gửi.

**Tình huống 12 — Opaque origin.** Hai iframe sandboxed khác nhau đều gửi `Origin: null`. Có chứng minh chúng same-origin không?

**Đáp án:** **Không.** Các opaque origins khác nhau có thể cùng serialize thành `"null"`.

**Tình huống 13 — Host vs Origin.** Request có `Host: api.example.test` và `Origin: https://app.example.test`. Host nào là API đích?

**Đáp án:** `api.example.test` là host đích theo request HTTP/1.1; `Origin` là origin ngữ cảnh gửi request.

**Tình huống 14 — HTML form và CSRF.** Site không được CORS cho phép vẫn có thể tìm cách gửi form gây thay đổi dữ liệu nếu backend không bảo vệ. Vì sao?

**Đáp án:** CORS chủ yếu kiểm soát truy cập response của browser trong cơ chế CORS, **không thay thế kiểm tra authorization và bảo vệ CSRF**.

**Tình huống 15 — Reverse proxy.** Frontend ở `http://localhost:5173` gọi `/api/products`, dev proxy chuyển tới `http://localhost:8080`. Browser nhìn thấy request same-origin hay cross-origin?

**Đáp án:** **Same-origin** với `http://localhost:5173`, vì URL mà browser gửi là `/api/products` tại host/port frontend; server proxy giao tiếp nội bộ với backend.

**Tình huống 16 — Redirect sang API port khác.** Request `/api/products` trả `302 Location: http://localhost:8080/api/products`. Browser tự theo redirect. Có còn same-origin như request ban đầu không?

**Đáp án:** **Không.** Đích redirect dùng port `8080`, khác origin `:5173` của trang ban đầu; cần xét CORS và các chính sách redirect.

## 22. Checklist ghi nhớ khi phân tích origin

Khi thấy một request hoặc lỗi CORS:

1. **Viết đủ URL của trang và API:** Scheme? Host? Port?
2. **Chuẩn hóa port mặc định:** `http:80`, `https:443`; không so sánh chuỗi thô một cách máy móc.
3. **Bỏ path/query/fragment khỏi phép so sánh origin.**
4. **Xác định có same-origin không:** So sánh bộ ba `(scheme, host, port)`.
5. **Nếu cần cookie, xác định thêm same-site:** Đừng lấy same-site thay same-origin.
6. **Nếu cross-origin trong browser, xem CORS:** `Origin` của request và `Access-Control-Allow-Origin` của response.
7. **Kiểm tra preflight:** Method/header/content type có khiến browser gửi `OPTIONS` không?
8. **Nếu dùng credentials, xem đầy đủ chính sách:** `credentials`, `Access-Control-Allow-Credentials`, ACAO cụ thể, cookie `SameSite/Secure`.
9. **Không dùng `no-cors` để tìm cách đọc JSON cross-origin.**
10. **Kiểm tra response lỗi:** `401`, `403`, `429`, `500` cũng có thể cần CORS headers để JavaScript đọc được status/body.
11. **Đừng nhầm CORS với auth/CSRF:** Backend luôn phải kiểm tra quyền và bảo vệ thao tác có tác dụng phụ.
12. **Phân biệt browser và HTTP client thuần:** Curl/Java server-side có thể gửi request cross-origin theo nghĩa URL nhưng không chịu CORS browser theo cùng cách.
13. **Nếu thấy `Origin: null`, cân nhắc opaque origin:** Không tự cho phép như một nguồn tin cậy.
14. **Nếu URL được redirect hoặc proxy, xác định URL đích browser thực sự truy cập.**

**Kết luận:** Origin của URL HTTP(S) là **scheme + host + port**. Đây là đơn vị nhận diện bảo mật cốt lõi để browser áp dụng Same-Origin Policy và các quy tắc liên quan. Hiểu đúng bộ ba này giúp giải thích vì sao khác subdomain hoặc khác cổng local lại gây cross-origin, vì sao same-site/cookie không đồng nghĩa same-origin, và vì sao **CORS là chính sách cho phép truy cập response trong browser chứ không phải cơ chế xác thực API**.

### Tài liệu tham khảo

- [WHATWG URL Standard — Origin](https://url.spec.whatwg.org/#origin): cách URL được chuẩn hóa và xác định origin.
- [WHATWG HTML Standard — Origin](https://html.spec.whatwg.org/multipage/browsers.html#origin): mô hình origin, opaque origin và các ngữ cảnh duyệt web.
- [WHATWG Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): cơ chế kiểm tra CORS, preflight, credentials và headers liên quan.
- [RFC 6454 — The Web Origin Concept](https://www.rfc-editor.org/rfc/rfc6454.html): khái niệm origin trên web và header `Origin`.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): URL target, HTTP methods, status và ngữ nghĩa headers.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): các giới hạn truy cập tài liệu và khả năng chia sẻ cross-origin.
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): ví dụ preflight, headers, credentials và debug trong browser.
