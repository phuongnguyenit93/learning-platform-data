# Chính sách cùng nguồn (same-origin policy) của trình duyệt

Một trang web đang chạy JavaScript ở `https://app.example.test` có thể mở liên kết đến `https://bank.example.test`, tải ảnh từ một CDN khác hoặc gửi một số loại request tới server khác. Vậy tại sao script trên trang đó **không được tự do đọc tài khoản ngân hàng, nội dung iframe hay dữ liệu trả về từ API của origin khác**?

Lý do nằm ở **Same-Origin Policy (SOP) — chính sách cùng nguồn của trình duyệt**. Đây là một tập quy tắc bảo mật của browser, giúp cách ly dữ liệu và quyền truy cập giữa các **origin** khác nhau. SOP không đơn giản là “cấm gửi mọi HTTP request khác domain”; nó chủ yếu **giới hạn những khả năng đọc và tương tác nhạy cảm** của tài liệu/script thuộc origin này với tài nguyên thuộc origin khác.

Bài này thuộc chương **Nguồn gốc và CORS** của mô-đun **HTTP request–response fundamentals**. Qua URL, method, request headers, response headers, body, phiên bản HTTP và kết nối, ta sẽ phân biệt rõ:

- **Same-origin** được xác định bằng bộ ba **scheme, host, port**.
- **SOP** bảo vệ những thao tác nào, và không bảo vệ những thao tác nào.
- **CORS** cho phép browser đọc một số HTTP response cross-origin theo chính sách của server.
- **`postMessage`**, cookie, `SameSite`, CSRF, iframe, storage, canvas và các security headers liên quan nhưng **không đồng nghĩa** với SOP.
- Cách đọc DevTools khi request vẫn đến server nhưng JavaScript không thể đọc response.

> **Ý chính:** **Cùng origin** không có nghĩa “cùng công ty”, “cùng máy chủ” hay “cùng domain cha”. Và **khác origin** không có nghĩa mọi request đều bị chặn trước khi gửi. Phải phân biệt **gửi request**, **nhúng tài nguyên** và **đọc dữ liệu bằng JavaScript**.

## 1. Tại sao browser cần Same-Origin Policy?

Giả sử bạn mở hai tab:

1. Tab A: tài khoản ngân hàng ở `https://bank.example.test`; browser có thể đang giữ session cookie hợp lệ.
2. Tab B: một trang không đáng tin cậy ở `https://news.example.org` chạy JavaScript do chủ trang kiểm soát.

Nếu JavaScript của tab B được đọc tùy ý phản hồi HTTP và DOM của tab A, kẻ tấn công có thể lấy dữ liệu nhạy cảm trong bối cảnh người dùng đã đăng nhập ngân hàng. Browser cần một **ranh giới bảo mật** để tránh một origin tùy ý truy cập toàn bộ dữ liệu của origin khác.

SOP hướng đến ranh giới đó: một script chạy dưới origin `https://news.example.org` không mặc nhiên được **đọc nội dung DOM** của tài liệu `https://bank.example.test` hoặc **đọc response của một yêu cầu Fetch cross-origin**. Tuy nhiên, chính sách này có nhiều ngoại lệ/cơ chế riêng: browser vẫn phải cho phép web liên kết, điều hướng, tải ảnh, stylesheet và giao tiếp được cấp phép.

### Sơ đồ ranh giới

```mermaid
flowchart LR
    A["Trang A: https://app.example.test"] -->|Truy cập DOM và dữ liệu cùng origin| B["Tài nguyên cùng origin"]
    A -->|Fetch cross-origin| C["API: https://api.example.test"]
    C -->|CORS response hợp lệ| D["JavaScript được đọc response"]
    C -->|Không có quyền CORS| E["JavaScript không đọc được response"]
    A -->|Nhúng cross-origin theo quy tắc| F["Ảnh / iframe / stylesheet"]
```

**SOP là chính sách của browser và các API môi trường web**, không phải một mã trạng thái HTTP như `403` hay `404`. Khi SOP/CORS chặn script đọc dữ liệu, server có thể đã trả `200 OK` nhưng JavaScript vẫn không được truy cập body.

## 2. “Cùng nguồn” nghĩa là gì?

Với các URL HTTP(S) thông thường, **origin = (scheme, host, port)**.

Xét URL:

```text
https://app.example.test:8443/account/profile?view=compact#settings
  |           |          |
scheme       host       port

Origin: https://app.example.test:8443
```

**Path**, **query** và **fragment** không tham gia phép so sánh origin. Hai URL khác nhau chỉ ở path vẫn có thể same-origin.

| URL A | URL B | Same-origin? | Nguyên nhân |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/b?x=1` | **Có** | Chỉ khác path/query |
| `https://app.example.test` | `https://app.example.test:443/a` | **Có** | `443` là cổng mặc định HTTPS |
| `http://app.example.test` | `http://app.example.test:80/a` | **Có** | `80` là cổng mặc định HTTP |
| `https://app.example.test` | `http://app.example.test` | **Không** | Scheme khác |
| `https://app.example.test` | `https://app.example.test:8443` | **Không** | Port khác |
| `https://app.example.test` | `https://api.example.test` | **Không** | Host khác |
| `http://localhost:5173` | `http://localhost:8080` | **Không** | Port khác |
| `http://localhost:8080` | `http://127.0.0.1:8080` | **Không** | Host khác dù đều loopback |

Một máy có nhiều cổng, nhiều hostname DNS cùng trỏ về một IP hoặc cùng chứng chỉ TLS **không làm cho các URL tự động chung origin**. Browser so sánh các thành phần URL đã được chuẩn hóa.

### Không so sánh URL bằng chuỗi thô

```js
const a = new URL('https://APP.example.test:443/a');
const b = new URL('https://app.example.test/b?x=1');

console.log(a.origin); // 'https://app.example.test'
console.log(b.origin); // 'https://app.example.test'
console.log(a.origin === b.origin); // true
```

Browser chuẩn hóa host và default port. Không nên tự dùng `split(':')` hoặc cắt phần path bằng regular expression: URL còn có IPv6, percent encoding, relative references và những trường hợp đặc biệt.

### Opaque origin là ngoại lệ quan trọng

Không phải mọi ngữ cảnh web đều có origin kiểu bộ ba HTTP(S). Chẳng hạn một tài liệu `data:` hoặc iframe sandboxed không có `allow-same-origin` có thể nhận **opaque origin**. Các opaque origins khác nhau có thể cùng được serialize thành chuỗi `"null"`, nhưng **không vì thế mà cùng origin**. Các ví dụ và phép so sánh `new URL(...).origin` trong bài dùng URL HTTP(S) thông thường, trừ khi có ghi chú khác.

## 3. SOP không chặn tất cả cross-origin: ba nhóm thao tác

Một cách học dễ nhớ là tách hoạt động cross-origin thành **ghi/gửi**, **nhúng** và **đọc**. Đây là phân nhóm hướng dẫn, không phải một danh sách quyền tuyệt đối; từng Web API còn có cơ chế bảo mật riêng.

| Nhóm | Hành vi thường gặp | SOP/browser thường làm gì? |
|---|---|---|
| **Cross-origin writes** (gửi/yêu cầu tác động) | Gửi HTML form, điều hướng tới URL khác | Nhiều hành vi **được phép gửi**, nhưng server phải kiểm tra CSRF/quyền |
| **Cross-origin embeds** (nhúng) | `<img>`, `<script>` classic, stylesheet, `<iframe>` | Nhiều loại **có thể được tải/hiển thị**, tùy CORS/CSP/CORP/embedding policy |
| **Cross-origin reads** (đọc) | `fetch(...).json()`, đọc DOM iframe, đọc một số trạng thái/document | **Thường bị hạn chế** nếu không có cơ chế cho phép phù hợp |

### Cross-origin write: request có thể đã đến server

Ví dụ một HTML form:

```html
<form action="https://api.example.test/subscribe" method="post">
  <input name="email" value="reader@example.test">
  <button type="submit">Đăng ký</button>
</form>
```

Browser có thể gửi form đến origin khác và **điều hướng** theo response. Chuyện đó **không cho trang gửi form quyền đọc tùy ý dữ liệu nhạy cảm của origin đích**.

Nếu form gửi đến một endpoint thay đổi dữ liệu dựa vào session cookie, đây còn là lý do phải xem xét **CSRF**. Không được giả định SOP tự chặn mọi thao tác ghi cross-site.

### Cross-origin embed: nhìn thấy không đồng nghĩa đọc được

```html
<img src="https://cdn.example.test/images/logo.png" alt="Logo">
<iframe src="https://accounts.example.test/profile"></iframe>
```

Browser có thể tải ảnh hoặc iframe theo các chính sách hiện hành; nhưng script ở trang cha **không được tự do đọc DOM** của iframe khác origin. Các cơ chế như **`Content-Security-Policy`, `frame-ancestors`, `X-Frame-Options` và `Cross-Origin-Resource-Policy`** còn có thể chặn việc nhúng.

### Cross-origin read: giới hạn đặc trưng của SOP

```js
// Đang chạy tại https://app.example.test
const response = await fetch('https://api.example.test/private');
const data = await response.json();
```

Đoạn mã trên **chỉ đọc được body** nếu các yêu cầu của Fetch/CORS và các chính sách liên quan cho phép. Việc request HTTP được gửi đi **không đảm bảo** browser trao response cho JavaScript.

## 4. SOP bảo vệ DOM giữa các cửa sổ và iframe như thế nào?

Tình huống:

```text
Trang cha: https://shop.example.test
Iframe:    https://pay.example.test
```

Hai URL khác host nên **cross-origin**, dù cùng scheme và cùng domain cha.

```html
<iframe id="payment" src="https://pay.example.test/widget"></iframe>
```

```js
const iframe = document.getElementById('payment');

iframe.addEventListener('load', () => {
  try {
    const text = iframe.contentWindow.document.body.innerText;
    console.log(text);
  } catch (error) {
    console.log('Bị giới hạn truy cập DOM cross-origin:', error.name);
  }
});
```

Đọc `contentWindow.document` của một iframe cross-origin thường bị **SOP ngăn chặn**. Tuy vậy, trang cha vẫn có một `WindowProxy` tham chiếu đến iframe và có thể truy cập **một tập giới hạn** thuộc tính/phương thức được browser cho phép, ví dụ `postMessage`. Một số thao tác điều hướng cửa sổ còn tuân theo những hạn chế riêng.

**Không hiểu SOP là “không giữ được bất kỳ tham chiếu nào đến window khác”.** SOP phân biệt rõ **tham chiếu/điều hướng** và **quyền đọc nội dung DOM hay trạng thái riêng tư**.

### Cùng origin thì có toàn quyền tuyệt đối không?

Không hẳn. Nếu hai tài liệu same-origin, chúng thường có thể tương tác DOM theo các quyền thông thường của Web API, **nhưng vẫn có thể bị giới hạn bởi sandbox, permissions policy, cách ly ngữ cảnh hoặc những cơ chế bảo mật khác**. Same-origin là điều kiện quan trọng, không phải giấy phép bỏ qua mọi chính sách.

## 5. SOP và Fetch: một request `GET` thành công vẫn có thể “lỗi CORS”

Giả sử:

```text
Document origin: https://app.example.test
Request URL:     https://api.example.test/v1/products
```

JavaScript:

```js
try {
  const response = await fetch('https://api.example.test/v1/products');
  console.log(response.status);
  console.log(await response.json());
} catch (error) {
  console.error('Không thể đọc response trong ngữ cảnh Fetch:', error);
}
```

Browser có thể gửi:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: */*

```

Giả sử API trả response HTTP hợp lệ **nhưng không có `Access-Control-Allow-Origin` thích hợp**:

```http
HTTP/1.1 200 OK
Content-Type: application/json

[{"id":42,"name":"Bút mực"}]
```

Ở tầng HTTP, origin server đã trả **`200 OK`**. Tuy nhiên, Fetch áp dụng CORS cho request cross-origin và **không cho JavaScript đọc response** nếu CORS check thất bại; Promise có thể bị reject như một lỗi mạng ở mức API. **Đừng ghi “API trả `403`” chỉ từ việc console hiển thị lỗi CORS.**

### Khi server chủ động cho phép browser đọc

Server có thể gửi:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

[{"id":42,"name":"Bút mực"}]
```

Khi các điều kiện CORS khác cũng phù hợp, JavaScript ở `https://app.example.test` được đọc body response. Header `Vary: Origin` hữu ích nếu server **lựa chọn giá trị `Access-Control-Allow-Origin` theo request `Origin`**, để HTTP cache không dùng sai biến thể.

**CORS bổ sung cơ chế chia sẻ có kiểm soát cho browser; nó không xóa mọi ranh giới SOP.** CORS cho phép đọc một HTTP response trong điều kiện cụ thể, **không** tự cho script đọc DOM của iframe cross-origin, đọc storage của origin khác hoặc chiếm session của người dùng.

## 6. SOP và CORS khác nhau ra sao?

| Tiêu chí | Same-Origin Policy | CORS |
|---|---|---|
| Bản chất | Ranh giới quyền truy cập giữa các origin trong browser | Giao thức/chính sách dựa trên HTTP headers để cho phép một số cross-origin requests/responses |
| Ai áp dụng? | Browser/Web APIs | Browser thực hiện kiểm tra theo response của server |
| Mục tiêu | Ngăn tài liệu/script của origin này tự do đọc/tương tác dữ liệu origin khác | Cho phép **truy cập response cross-origin có kiểm soát** |
| Đơn vị cơ bản | Scheme + host + port (với tuple origins) | `Origin` của request và CORS response headers |
| Có xác thực người dùng không? | **Không** | **Không** |
| Có thay thế bảo vệ CSRF không? | **Không** | **Không** |
| Áp dụng cho Java server-side HTTP client như browser không? | Không theo cơ chế SOP browser | Java `HttpClient` không tự thực thi browser CORS policy |

### Những header cần nhận diện

| Header | Chiều truyền | Ý nghĩa |
|---|---|---|
| `Origin` | Request | Origin của ngữ cảnh tạo request theo quy tắc Fetch/browser |
| `Access-Control-Allow-Origin` | Response | Origin được phép đọc response theo CORS hoặc wildcard khi thích hợp |
| `Access-Control-Allow-Credentials` | Response | Cho phép credentialed CORS response khi giá trị phù hợp |
| `Access-Control-Allow-Methods` | Preflight response | Các methods được cho phép trong ngữ cảnh CORS |
| `Access-Control-Allow-Headers` | Preflight response | Các request headers được cho phép |
| `Access-Control-Max-Age` | Preflight response | Khoảng thời gian browser có thể cache kết quả preflight trong giới hạn áp dụng |
| `Access-Control-Expose-Headers` | Response | Các response headers bổ sung được phép cho JavaScript đọc |
| `Vary` | Response | Chỉ request headers ảnh hưởng đến lựa chọn response/biến thể |

**`Access-Control-Allow-Methods` không cấp quyền sửa dữ liệu.** Nếu browser cho phép một `DELETE` cross-origin, backend vẫn phải xác thực và phân quyền request thực tế.

## 7. “Simple request” và CORS preflight

Không phải mọi request cross-origin đều trải qua preflight. Với request có method/headers/content type nằm trong tập **CORS-safelisted** và đáp ứng các điều kiện khác, browser có thể gửi request chính trực tiếp, rồi kiểm tra response.

Ví dụ một `GET` thông thường:

```js
await fetch('https://api.example.test/public/products');
```

Tình huống này thường **không cần preflight**, nhưng response **vẫn phải đạt CORS check** để JavaScript đọc nếu request ở CORS mode.

### Request cần preflight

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

Browser có thể gửi trước:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

Server trả response preflight:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin

```

Nếu browser chấp nhận preflight, nó mới tiến hành **`PUT` thực tế**. Nếu preflight thất bại, request chính có thể **chưa đến API**. Cần phân biệt rõ `OPTIONS` trong Network tab với request `PUT` mà người dùng định gửi.

### Hai ngộ nhận phổ biến

- **“GET chắc chắn không preflight.”** Sai: nếu request `GET` có header không safelisted như `Authorization`, browser có thể preflight.
- **“POST chắc chắn preflight.”** Sai: một số `POST` với headers/content type safelisted có thể được gửi trực tiếp. `application/json` không thuộc bộ ba content types safelisted thông thường và thường khiến preflight trong trường hợp CORS.

Preflight cache theo `Access-Control-Max-Age` **khác HTTP response cache** của tài nguyên đích; không được coi khoảng thời gian này là thời hạn session hay bảo đảm request chính được cấp quyền.

## 8. Credentials, cookie và `SameSite`: phân biệt origin và site

**Origin** xét scheme–host–port. **Site** theo mô hình *schemeful site* thường xét scheme và registrable domain, với các quy tắc đặc biệt cho host/IP. Hai subdomain khác nhau có thể **cross-origin nhưng same-site**:

```text
Trang: https://app.example.test
API:   https://api.example.test

Cross-origin: host khác nhau
Same-site:    cùng schemeful site https://example.test
```

Tuy cùng site, browser Fetch mặc định dùng `credentials: 'same-origin'`:

```js
// Chạy ở https://app.example.test
await fetch('https://api.example.test/account');
// Không mặc định gửi cookie/session credential tới origin khác.
```

Nếu API dùng cookie và cho phép cross-origin credentials:

```js
const response = await fetch('https://api.example.test/account', {
  credentials: 'include',
  headers: { Accept: 'application/json' }
});
```

Server cần CORS response tương ứng:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json
Cache-Control: private, no-store

{"id":7,"displayName":"An"}
```

**Không dùng `Access-Control-Allow-Origin: *` cho credentialed CORS response.** Browser không cho JavaScript đọc response trong trường hợp wildcard kết hợp credentials mode `include`. Cần cho phép origin cụ thể và các điều kiện CORS khác cũng phải phù hợp.

**`credentials: 'include'` không đảm bảo cookie thực tế sẽ được gửi.** Cookie còn phải hợp lệ về `Domain`, `Path`, `Secure`, `SameSite`, expiry, các chính sách chặn cookie của browser và ngữ cảnh request.

### Cookie không được cách ly giống `localStorage`

- Cookie có thể được thiết lập cho một host hoặc domain phù hợp và áp dụng cho nhiều đường dẫn/subdomain theo quy tắc cookie.
- **`localStorage`/`IndexedDB` thường được phân tách theo origin** và còn chịu các cơ chế partitioning/privacy khác.
- Hai subdomain **không mặc nhiên chia sẻ `localStorage`** chỉ vì một cookie có thể dùng chung domain.
- `SameSite` là thuộc tính cookie gắn với site, **không phải** một cách thay đổi origin hay cấp quyền đọc DOM cross-origin.

## 9. SOP không thay thế bảo vệ CSRF

**CSRF (Cross-Site Request Forgery)** lợi dụng khả năng browser gửi request trong ngữ cảnh người dùng có session. Nếu server chấp nhận thao tác thay đổi dữ liệu chỉ vì cookie hợp lệ mà không có biện pháp bảo vệ phù hợp, một website khác có thể cố tạo request gây tác dụng phụ.

### Ví dụ tư duy

```html
<!-- Ví dụ minh họa để phân tích rủi ro, không dùng để gửi dữ liệu thật. -->
<form action="https://bank.example.test/profile/change-setting"
      method="post">
  <input name="setting" value="changed">
  <button type="submit">Gửi</button>
</form>
```

SOP có thể ngăn trang gửi form **đọc nội dung response** của ngân hàng. Nhưng việc **gửi form/điều hướng** vẫn có thể xảy ra trong những điều kiện web cho phép. Server phải kiểm tra quyền và áp dụng các biện pháp CSRF tương ứng với mô hình authentication.

### Các biện pháp cần tách biệt

| Biện pháp | Bảo vệ chính |
|---|---|
| **Authentication** | Xác định danh tính/session/token hợp lệ |
| **Authorization** | Xác định người gọi được thực hiện thao tác trên tài nguyên không |
| **CSRF token / Origin checking / SameSite cookie** | Giảm rủi ro request có tác dụng phụ được kích hoạt từ ngữ cảnh không mong muốn |
| **SOP** | Hạn chế cross-origin reads và một số tương tác của script |
| **CORS** | Cho phép một số cross-origin HTTP reads theo chính sách server |

**CORS không phải bộ lọc chống CSRF hoàn chỉnh.** Một request không đọc được response vẫn có thể gây side effect nếu đã được gửi. Ngược lại, **`Origin` là tín hiệu hữu ích nhưng không phải credential**: client ngoài browser có thể tự tạo header này, và browser không luôn gửi `Origin` ở mọi loại request.

## 10. SOP và `localStorage`, `sessionStorage`, `IndexedDB`

Các Web Storage APIs và IndexedDB sử dụng origin làm một phần quan trọng của ranh giới truy cập. Ví dụ:

```js
// Đoạn mã chạy tại https://app.example.test
localStorage.setItem('theme', 'dark');

// Script tại https://api.example.test
// không có quyền truy cập cùng kho localStorage chỉ vì là subdomain.
```

Trên một trang ở origin khác, việc truy cập `window.localStorage` của trang ban đầu qua cross-origin iframe không được tự do:

```js
const iframe = document.querySelector('iframe');

try {
  // Nếu iframe cross-origin, quyền đọc thuộc tính DOM của iframe bị giới hạn.
  console.log(iframe.contentWindow.localStorage);
} catch (error) {
  console.log('Không thể đọc storage của iframe cross-origin:', error.name);
}
```

**Không nên lưu token nhạy cảm trong `localStorage` mà cho rằng SOP đủ chống mọi nguy cơ.** Nếu chính trang có XSS, script độc hại chạy **dưới cùng origin** có thể truy cập dữ liệu mà ứng dụng vốn truy cập được. Bảo vệ chống XSS, CSP, hạn chế dữ liệu lưu phía browser và quản lý session vẫn rất quan trọng.

### `sessionStorage` có thêm điều kiện ngữ cảnh tab

`sessionStorage` không phải một “cookie theo origin”: nó còn gắn với top-level browsing context và các quy tắc sao chép/ngữ cảnh cụ thể. `IndexedDB` có các quy tắc phân vùng/lưu trữ riêng. Đừng suy ra mọi storage API sẽ chia sẻ dữ liệu giống nhau chỉ từ việc cùng origin.

## 11. Canvas và tài nguyên hình ảnh cross-origin

Trình duyệt có thể **hiển thị** ảnh cross-origin:

```html
<img id="logo" src="https://cdn.example.test/logo.png" alt="Logo">
```

Nhưng nếu script vẽ ảnh không được CORS cho phép vào canvas, canvas có thể trở thành **tainted**. Khi đó những thao tác cần đọc pixels hoặc xuất dữ liệu canvas bị chặn để bảo vệ dữ liệu cross-origin:

```js
const img = document.getElementById('logo');
img.addEventListener('load', () => {
  const canvas = document.createElement('canvas');
  canvas.width = img.naturalWidth;
  canvas.height = img.naturalHeight;
  const ctx = canvas.getContext('2d');

  ctx.drawImage(img, 0, 0);
  try {
    console.log(ctx.getImageData(0, 0, 1, 1));
  } catch (error) {
    console.log('Không được đọc pixels của canvas:', error.name);
  }
});
```

Nếu cần dùng ảnh cross-origin trong canvas mà vẫn đọc pixels, cần **cấu hình CORS hợp lệ** từ server ảnh và tải ảnh ở CORS mode thích hợp, ví dụ đặt `img.crossOrigin = 'anonymous'` **trước khi gán `src`**. Đừng dùng `mode: 'no-cors'` như cách lấy quyền đọc pixels.

### Nhúng ảnh không phải cấp quyền HTTP API

Một tài nguyên ảnh công khai có thể được nhúng từ origin khác, nhưng điều đó không có nghĩa origin ấy cho phép mọi script đọc response JSON riêng tư hoặc truy cập DOM của các trang khác.

## 12. Classic scripts, ES modules, stylesheets và fonts

**Khác biệt giữa tải tài nguyên và đọc dữ liệu** còn xuất hiện với nhiều loại subresource:

| Tài nguyên | Điều cần nhớ |
|---|---|
| **Classic `<script src>`** | Có thể tải script cross-origin trong nhiều trường hợp; code chạy trong ngữ cảnh của trang nhúng, nên phải tin cậy nguồn |
| **JavaScript module scripts** | Cross-origin module fetching cần tuân theo CORS và MIME-type rules phù hợp |
| **Stylesheet `<link rel="stylesheet">`** | Có thể tải/áp dụng cross-origin theo quy tắc liên quan, nhưng đọc cssRules qua CSSOM có thể bị hạn chế |
| **Web fonts** | Font loading cross-origin thường yêu cầu CORS theo quy tắc Fetch/CSS |
| **Image/audio/video** | Nhiều loại có thể nhúng; quyền truy cập dữ liệu cho canvas/Web APIs có kiểm soát riêng |
| **Iframe** | Có thể nhúng nếu không bị policy chặn; DOM khác origin vẫn bị SOP giới hạn |

### Ví dụ classic script

```html
<script src="https://cdn.example.test/widget.js"></script>
```

Nếu script được tải và thực thi, nó chạy với **quyền của document đang nhúng**, không tự động bị “cách ly an toàn” chỉ vì mã nguồn đến từ CDN. Vì vậy phải kiểm soát nguồn script, integrity khi phù hợp, CSP và rủi ro chuỗi cung ứng.

**Đừng suy luận “SOP cho phép tải script cross-origin nên script đó không thể đọc dữ liệu trang”.** Một classic script độc hại chạy trong document có thể có quyền truy cập như mã ứng dụng của document ấy.

### CSSOM và stylesheet

```js
for (const sheet of document.styleSheets) {
  try {
    console.log(sheet.cssRules.length);
  } catch (error) {
    console.log('Không thể đọc CSS rules của stylesheet này:', error.name);
  }
}
```

Đọc `cssRules` có thể bị hạn chế với stylesheet cross-origin, ngay cả khi browser đã áp dụng CSS thành công. Đây là thêm một ví dụ rằng **khả năng dùng/hiển thị** không đồng nghĩa **quyền đọc cấu trúc dữ liệu**.

## 13. `postMessage`: giao tiếp chủ động giữa các origin

SOP ngăn script đọc DOM cross-origin tùy ý, nhưng các trang đôi khi **cần trao đổi dữ liệu có chủ đích**, ví dụ trang checkout và iframe thanh toán. Web cung cấp **`window.postMessage`** để gửi message sang cửa sổ khác.

Trang cha `https://shop.example.test`:

```html
<iframe id="payment" src="https://pay.example.test/widget"></iframe>
```

```js
const frame = document.getElementById('payment');

frame.addEventListener('load', () => {
  frame.contentWindow.postMessage(
    { type: 'CHECKOUT_START', orderId: 481 },
    'https://pay.example.test'
  );
});
```

Phía iframe `https://pay.example.test`:

```js
window.addEventListener('message', event => {
  if (event.origin !== 'https://shop.example.test') return;
  if (!event.data || event.data.type !== 'CHECKOUT_START') return;

  // Chỉ dùng dữ liệu sau khi xác minh cả schema và quyền nghiệp vụ.
  console.log('Received checkout request', event.data.orderId);
});
```

### Quy tắc dùng `postMessage` an toàn

1. **Đặt `targetOrigin` cụ thể** nếu gửi dữ liệu nhạy cảm; đừng dùng `'*'` tùy tiện.
2. Bên nhận **kiểm tra `event.origin`**, và `event.source` nếu giao thức cần ràng buộc đúng frame/window.
3. **Kiểm tra schema và loại message**; không tin mọi nội dung chỉ vì origin được cho phép.
4. **Kiểm tra authentication/authorization ở server** trước khi thực hiện tác vụ nghiệp vụ.
5. Cân nhắc việc iframe có thể điều hướng sang document khác; ràng buộc origin và vòng đời message rõ ràng.

**`postMessage` không phải cách “tắt SOP”.** Đây là một kênh giao tiếp tường minh, với dữ liệu được bên gửi chủ động chia sẻ.

## 14. Những ngoại lệ/biến thể origin: `data:`, `blob:`, `about:blank` và sandbox

Không phải mọi tài liệu đều có origin lấy trực tiếp từ một URL `https://host:port`.

### Opaque origin

Một số tài liệu `data:` và iframe sandboxed không có `allow-same-origin` có **opaque origin**. Khi serializing header `Origin`, những origin đó có thể xuất hiện là:

```http
Origin: null
```

**`null` không phải dấu hiệu “đáng tin cậy”, “không có bảo mật” hay “cùng localhost”.** Nhiều opaque origins khác nhau có thể cùng hiển thị `null`.

Một CORS response kiểu:

```http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
```

... có thể gây rủi ro nếu ứng dụng cho rằng mọi ngữ cảnh `null` đều tin cậy. Không bật chính sách như vậy chỉ để khắc phục lỗi trong browser mà chưa đánh giá quyền truy cập.

### `about:blank` và `blob:` có ngữ nghĩa riêng

- `about:blank` được tạo trong những ngữ cảnh nhất định có thể **kế thừa origin** từ tài liệu tạo ra nó.
- `blob:` URLs thường mang origin của môi trường tạo Blob URL, tùy quy tắc URL/browsing context.
- `file:` URLs có chính sách origin phụ thuộc triển khai/browser; không xây dựng logic bảo mật dựa trên giả định mọi file local đều same-origin.
- Sandboxed iframe có thể được cấp một **opaque origin** dù URL bên trong trông là HTTPS thông thường.

Vì vậy khi nghiên cứu origin đặc biệt, đừng chỉ lấy chuỗi `URL.origin` của một URL bất kỳ rồi tự tuyên bố hai tài liệu same-origin.

## 15. `document.domain` không phải cách nên dùng để nới SOP

Trong lịch sử, một số tài liệu ở các subdomain cùng domain cha có thể dùng `document.domain` để làm lỏng một số kiểm tra same-origin cho DOM theo quy tắc cũ. Cơ chế này **đã bị deprecated** và bị nhiều môi trường/hệ thống hạn chế vì các vấn đề bảo mật và tương thích.

**Không thiết kế tính năng mới bằng cách đặt `document.domain = 'example.test'` để hai subdomain tự chia sẻ quyền.** Nó không thay đổi mọi kiểm tra origin của Fetch, storage hoặc các Web API hiện đại, và có thể bị chặn bởi các chính sách cách ly.

Thay thế thường phù hợp hơn:

- Dùng **`postMessage`** nếu cần giao tiếp giữa hai cửa sổ/iframe.
- Dùng **CORS** nếu cần cho browser đọc một API HTTP cross-origin.
- Dùng **same-origin reverse proxy** nếu sản phẩm muốn thống nhất origin cho frontend và API.
- Thiết kế authentication/authorization theo từng dịch vụ, không coi cùng domain cha là đủ tin cậy.

## 16. SOP khác các header chặn nhúng và cơ chế cross-origin isolation

Một iframe **có thể được gửi request để tải** nhưng sau đó bị từ chối nhúng bởi policy, hoặc được hiển thị nhưng vẫn không cho trang cha đọc DOM. Phân biệt các cơ chế này giúp chẩn đoán đúng:

| Cơ chế | Vai trò chính | Có thay SOP không? |
|---|---|---|
| **SOP** | Giới hạn truy cập dữ liệu/tương tác giữa origins | Là ranh giới cơ bản |
| **CORS** | Cho phép một số HTTP cross-origin reads theo policy | Không thay thế toàn bộ SOP |
| **`Content-Security-Policy: frame-ancestors`** | Quy định những trang nào được phép nhúng tài liệu vào frame | Không cho truy cập DOM cross-origin |
| **`X-Frame-Options`** | Cơ chế cũ hạn chế framing | Không cấp quyền đọc DOM |
| **CSP `connect-src`** | Giới hạn các đích kết nối mà tài liệu được phép dùng, ví dụ Fetch | Bổ sung kiểm soát, không phải CORS |
| **`Cross-Origin-Resource-Policy` (CORP)** | Cho resource server hạn chế một số kiểu cross-origin no-CORS loads | Không tự cấp CORS |
| **`Cross-Origin-Opener-Policy` (COOP)** | Điều khiển cách ly nhóm browsing context/top-level window | Không đồng nghĩa với ACAO |
| **`Cross-Origin-Embedder-Policy` (COEP)** | Áp dụng yêu cầu đối với tài nguyên cross-origin được nhúng | Không bỏ qua quyền CORS |

### Ví dụ ngăn website khác nhúng trang nhạy cảm

```http
HTTP/1.1 200 OK
Content-Security-Policy: frame-ancestors 'self'
Content-Type: text/html; charset=utf-8

<!doctype html><title>Account</title>
```

`frame-ancestors 'self'` giới hạn ai được **nhúng tài liệu này trong frame** theo CSP. Nó **khác** với `Access-Control-Allow-Origin`: ACAO chủ yếu cho browser quyết định có cho script đọc HTTP response trong CORS mode hay không, **không phải header kiểm soát việc nhúng iframe**.

### Cross-origin isolation không phải “chung origin”

COOP và COEP có thể phối hợp để tạo ngữ cảnh **cross-origin isolated** khi các yêu cầu được đáp ứng. Trạng thái này có ý nghĩa cho một số tính năng và bảo vệ bổ sung. Nó **không biến `https://app.example.test` và `https://api.example.test` thành cùng origin**, cũng không thay thế quy tắc CORS/cookie.

## 17. `Host`, `Origin`, `Referer` và `:authority` khác nhau

Đọc một request:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test
Referer: https://shop.example.test/catalog
Accept: application/json

```

| Trường | Nói về điều gì? |
|---|---|
| **`Host`** | Host/authority đích của request HTTP/1.1 |
| **`Origin`** | Origin của ngữ cảnh tạo request theo Fetch/browser |
| **`Referer`** | URL nguồn giới thiệu nếu được gửi, chịu chính sách Referrer-Policy |
| **`Access-Control-Allow-Origin`** | Response header để browser đánh giá CORS |

**`Host` không phải `Origin`**: API ở `api.example.test` có thể nhận request được khởi tạo từ trang `shop.example.test`. **`Referer` không thay thế authentication**, vì nó có thể bị lược bỏ hoặc rút gọn theo chính sách.

### HTTP/2 và HTTP/3

HTTP/2/HTTP/3 sử dụng pseudo-headers để biểu diễn request target và status, ví dụ:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/products
origin: https://shop.example.test
```

Đây là cách hiển thị **giá trị logic** của header fields, không phải status/request line HTTP/1.1 trên đường truyền. Việc dùng HTTP/2 hay HTTP/3 **không thay đổi phép so sánh origin và SOP trong browser**.

### `Origin` không phải thông tin xác thực

Browser có quy tắc phát header `Origin`, nhưng các HTTP clients bên ngoài browser như `curl` hoặc `java.net.http.HttpClient` có thể tạo request trực tiếp mà không có cơ chế SOP giống browser. Vì vậy server **không được dùng `Origin` một mình thay cho credential/authorization**, dù có thể dùng nó như một tín hiệu trong chống CSRF khi phù hợp.

## 18. `mode: 'no-cors'` không vô hiệu hóa SOP

Một đề xuất sai phổ biến khi gặp lỗi CORS là thêm `mode: 'no-cors'`:

```js
const response = await fetch('https://api.example.test/private', {
  mode: 'no-cors'
});

console.log(response.type);   // Thường là 'opaque'
console.log(response.status); // 0 với opaque response
```

Với response opaque, JavaScript **không được đọc body, nhiều headers hoặc HTTP status thực tế**. `status === 0` trong Fetch API **không phải mã trạng thái HTTP 0 do server gửi**. `no-cors` còn giới hạn các methods/headers mà request có thể sử dụng.

**Đừng dùng `no-cors` để “sửa” API JSON.** Nếu muốn browser đọc dữ liệu, hãy:

1. Cấu hình CORS đúng trên backend cho origin được phép.
2. Hoặc dùng cùng origin thông qua reverse proxy/gateway có cấu hình đúng.
3. Vẫn giữ các kiểm tra authentication, authorization và CSRF phù hợp.

## 19. Môi trường local: SOP không miễn trừ cho `localhost`

Một ứng dụng phát triển thường có:

```text
Frontend Vite/React: http://localhost:5173
Backend Java API:   http://localhost:8080
```

Browser nhìn thấy:

```js
console.log(window.location.origin);
// http://localhost:5173

const api = new URL('http://localhost:8080/api/products');
console.log(api.origin);
// http://localhost:8080
```

Hai origin **khác port**, nên request Fetch là cross-origin. Backend cần CORS hợp lệ nếu browser trực tiếp gọi API ở `:8080`.

### Phương án 1 — Cấu hình CORS ở Java backend

Nếu dùng Spring Web MVC, có thể cấu hình cho đúng origin frontend trên endpoint, ví dụ minh họa:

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

Đoạn mã giả định project đã có **Spring Web MVC** phù hợp. Đây chỉ là ví dụ **cho phép CORS đọc endpoint công khai**, chưa thiết lập credentialed requests hay Spring Security; một security filter hoặc gateway có thể cần xử lý CORS/preflight riêng. **Không dùng wildcard credentials** để tránh cấu hình nguy hiểm.

### Phương án 2 — Same-origin development proxy

Browser gọi đường dẫn tương đối:

```js
// Trang đang ở http://localhost:5173
const response = await fetch('/api/products');
// Browser gửi tới http://localhost:5173/api/products
```

Frontend dev server proxy sang backend:

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Frontend :5173
    participant A as Java API :8080
    B->>F: GET /api/products
    Note over B,F: Same-origin với trang frontend
    F->>A: Forward GET /api/products
    A-->>F: 200 + JSON
    F-->>B: 200 + JSON
```

SOP áp dụng đối với **URL mà browser trực tiếp gọi**; hop giữa hai server không chịu CORS theo kiểu Fetch/browser. Phương án proxy vẫn cần routing, header forwarding, cookie, TLS và bảo mật đúng. Không mở một proxy tùy ý cho mọi URL.

### Redirect không giống proxy

Nếu `http://localhost:5173/api/products` trả `302 Location: http://localhost:8080/api/products`, browser có thể tự theo tới URL `:8080` và lại thành **cross-origin**. Reverse proxy và HTTP redirect không có tác động origin giống nhau.

## 20. Java `HttpClient` và `curl`: truy cập được API không chứng minh CORS đúng

Browser thực thi SOP/CORS; HTTP client không phải browser có thể gửi request trực tiếp:

```bash
# Kiểm tra response qua curl.
curl -i https://api.example.test/v1/products

# Mô phỏng Origin header để quan sát cấu hình CORS.
curl -i \
  -H 'Origin: https://app.example.test' \
  https://api.example.test/v1/products

# Mô phỏng preflight; curl không quyết định cho chạy request chính như browser.
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/v1/products/42
```

**Curl trả `200` không có nghĩa CORS đã hợp lệ.** Curl không áp dụng cơ chế chặn đọc response như JavaScript trong browser. Nó chỉ giúp kiểm tra status và headers mà server trả.

Java:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class HttpOriginExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/v1/products"))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Status: " + response.statusCode());
        System.out.println("Body: " + response.body());
    }
}
```

`HttpClient` không kiểm tra browser SOP/CORS theo cách của `fetch`. Nhưng nó **vẫn chịu TLS, network, HTTP semantics, authentication và authorization của server**. SOP không phải lý do server bỏ qua bảo vệ API khi client là Java/curl.

## 21. Quy trình gỡ lỗi SOP/CORS trong DevTools

Khi một `fetch` hoặc iframe không hoạt động, hãy xác định **loại quyền bị chặn** thay vì chỉ nói “bị CORS”.

### Bước 1 — Ghi lại hai origin

```js
console.log('Page origin:', window.location.origin);
console.log('API origin:', new URL('http://localhost:8080/api/products').origin);
```

Nếu hai origin khác, xác định thêm **mục tiêu giao tiếp**: đọc Fetch response, đọc DOM iframe, dùng canvas hay gửi form? Mỗi mục tiêu có chính sách riêng.

### Bước 2 — Xem Network và Console

| Quan sát | Điều cần kiểm tra |
|---|---|
| **Request URL** | URL cuối sau redirect, scheme, host, port |
| **Request method** | `GET`, `POST`, `PUT`, `OPTIONS`? |
| **Request `Origin`** | Origin khởi tạo request là gì? Có `null` không? |
| **Preflight `OPTIONS`** | Có `Access-Control-Request-Method`/`Headers`? Response được chấp nhận? |
| **Response ACAO/ACAC** | Có cho đúng origin và credentials mode không? |
| **Response status** | Server thực sự trả `200`/`401`/`500` hay browser chưa cho đọc? |
| **Redirect chain** | Đích redirect có đổi origin không? |
| **CSP/iframe** | Console báo `frame-ancestors`, CSP `connect-src` hay SOP DOM? |
| **Cookies** | Domain/Path/Secure/SameSite và `credentials` có hợp lệ? |
| **Response type** | CORS, basic, opaque hay opaqueredirect theo Fetch? |

### Bước 3 — Phân biệt các dạng lỗi

**Lỗi 1: HTTP `401` thực sự**

Server có thể trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Access-Control-Allow-Origin: https://app.example.test
Content-Length: 0

```

Nếu CORS response hợp lệ và browser cho phép đọc, ứng dụng thấy `response.status === 401`. **CORS thành công không làm cho `401` biến thành `200`**.

**Lỗi 2: HTTP `500` nhưng response thiếu CORS**

Server có thể trả `500`, nhưng JavaScript chỉ nhận lỗi CORS. Middleware/gateway nên áp dụng cấu hình CORS phù hợp **cả với error responses** nếu sản phẩm yêu cầu frontend đọc được mã/body lỗi.

**Lỗi 3: Preflight thất bại**

Browser gửi `OPTIONS` nhưng server không chấp nhận requested method/header. Request chính **có thể chưa được gửi**. Đừng ghi log rằng `PUT` đã thất bại trong controller nếu nó chưa đến controller.

**Lỗi 4: DOM iframe cross-origin**

Không có response header ACAO nào tự cho trang cha đọc toàn bộ `iframe.contentWindow.document`. Nếu hai bên cần chia sẻ trạng thái, dùng `postMessage` có kiểm tra origin hoặc thiết kế cùng origin hợp lệ.

**Lỗi 5: Network/TLS/CSP**

Fetch reject cũng có thể do DNS, TLS, mixed content, CSP `connect-src`, timeout hay user hủy request. **Không kết luận mọi `TypeError: Failed to fetch` là do CORS** nếu chưa xem chi tiết.

## 22. Các nhầm lẫn thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “SOP nghĩa là cấm mọi HTTP request đến host khác.” | SOP hạn chế quyền đọc/tương tác; một số cross-origin writes và embeds vẫn được phép. |
| “Cùng tên miền cha là cùng origin.” | Origin HTTP(S) so sánh scheme + host + port; subdomain khác vẫn cross-origin. |
| “`localhost:5173` và `localhost:8080` cùng origin vì cùng máy.” | Port khác → cross-origin. |
| “HTTPS và HTTP cùng host là cùng origin.” | Scheme khác → cross-origin. |
| “Nếu request cross-origin đã gửi thì JavaScript chắc chắn đọc được body.” | Browser có thể chặn quyền đọc response do CORS/SOP. |
| “CORS chính là SOP.” | CORS là cơ chế chia sẻ có kiểm soát, còn SOP là ranh giới truy cập cơ bản. |
| “CORS là authentication/authorization.” | Không; server vẫn phải kiểm tra credential, quyền và tài nguyên. |
| “`GET` không bao giờ preflight.” | `GET` với header không safelisted có thể cần preflight. |
| “Cứ cross-origin là browser luôn gửi preflight.” | Không; tùy method, headers, content type và các quy tắc Fetch. |
| “Có ACAO thì mọi iframe DOM đều đọc được.” | ACAO không cấp quyền đọc DOM cross-origin. |
| “`Access-Control-Allow-Origin: *` dùng được với cookie credentials.” | Không hợp lệ để đọc credentialed CORS response. |
| “SameSite cookie làm hai subdomain thành same-origin.” | Same-site và same-origin là hai tiêu chí khác nhau. |
| “SOP tự ngăn mọi CSRF.” | Browser có thể gửi form/request cross-site; cần bảo vệ CSRF phù hợp. |
| “`mode: 'no-cors'` giúp đọc JSON cross-origin.” | Response opaque, JS không được đọc body/status như API CORS hợp lệ. |
| “Response `status === 0` là status do server phát.” | Có thể là filtered opaque response của Fetch, không phải mã HTTP trên mạng. |
| “Ảnh cross-origin hiển thị được thì canvas đọc pixels được.” | Canvas có thể bị tainted nếu không được CORS cho phép. |
| “Classic script cross-origin sẽ không có quyền đọc dữ liệu trang nhúng.” | Script thực thi trong ngữ cảnh trang nhúng; cần tin cậy nguồn script. |
| “`postMessage('*')` an toàn cho dữ liệu riêng tư.” | Nên dùng target origin cụ thể và xác minh event.origin/source/schema. |
| “Hai opaque origins có `Origin: null` là cùng origin.” | Các opaque origins khác nhau có thể cùng serialize thành `null`. |
| “`document.domain` là cách chuẩn hiện đại để bỏ SOP.” | Cơ chế cũ đã deprecated, không nên dùng cho thiết kế mới. |
| “CSP `frame-ancestors` và CORS có cùng mục đích.” | `frame-ancestors` hạn chế framing; CORS cho phép đọc một số HTTP responses. |
| “Java `HttpClient` gọi được API nghĩa là browser chắc chắn gọi được.” | Java không thực thi SOP/CORS browser, dù server auth vẫn áp dụng. |
| “Lỗi `fetch()` reject chắc chắn là HTTP `403`.” | Có thể do CORS, mạng, TLS, CSP hoặc chưa có HTTP response đọc được. |

## 23. Tình huống tự luyện có đáp án

**Tình huống 1 — Cùng host, khác port.** Trang `http://localhost:3000` fetch API `http://localhost:8080/data`. Same-origin hay cross-origin?

**Đáp án:** **Cross-origin** vì port khác nhau. Cần CORS hợp lệ nếu browser muốn JavaScript đọc response, hoặc dùng reverse proxy same-origin.

**Tình huống 2 — Cùng HTTPS, khác subdomain.** `https://app.example.test` gọi `https://api.example.test`. Có được đọc body tự do vì cùng domain cha?

**Đáp án:** **Không.** Host khác nên cross-origin; API cần cho phép đọc qua CORS khi áp dụng.

**Tình huống 3 — Server trả `200` nhưng JavaScript lỗi.** Network hiển thị `200 OK` từ API cross-origin, response không có ACAO. Kết luận?

**Đáp án:** Request HTTP có thể đã thành công ở server, nhưng browser không cho JavaScript đọc response. Không phải server tự trả `403`.

**Tình huống 4 — Browser gửi `OPTIONS`.** `PUT` với `Authorization` được gửi cross-origin. Tại sao thấy `OPTIONS` trước?

**Đáp án:** Đó là **CORS preflight**, hỏi server có cho method và request headers tương ứng không. Nếu preflight thất bại, `PUT` có thể chưa được gửi.

**Tình huống 5 — Dùng cookie.** Frontend và API khác subdomain nhưng same-site; `fetch` không đặt `credentials`. Có chắc cookie đi cùng không?

**Đáp án:** **Không.** Fetch mặc định `same-origin`; cookie cross-origin cần xét `credentials: 'include'`, cookie attributes và CORS credentials policy.

**Tình huống 6 — Wildcard.** Server trả `Access-Control-Allow-Origin: *` cho một request Fetch dùng `credentials: 'include'`. JavaScript có được đọc credentialed response không?

**Đáp án:** **Không** theo CORS. Phải cấu hình origin cụ thể, `Access-Control-Allow-Credentials: true` và các điều kiện khác phù hợp.

**Tình huống 7 — Iframe chứa ngân hàng.** Trang không đáng tin nhúng một iframe ngân hàng. Nó có thể đọc `iframe.contentWindow.document.body` không?

**Đáp án:** **Không** khi iframe cross-origin; SOP chặn truy cập DOM nhạy cảm.

**Tình huống 8 — Gửi message giữa hai trang.** Cần iframe thanh toán gửi kết quả tới trang chính. Nên chọn cơ chế gì?

**Đáp án:** `postMessage` với `targetOrigin` cụ thể, phía nhận kiểm tra `event.origin`/`event.source` và xác minh dữ liệu/quyền.

**Tình huống 9 — Ảnh cross-origin.** Ảnh từ CDN hiện bình thường nhưng `canvas.getImageData` ném lỗi. Vì sao?

**Đáp án:** Canvas có thể bị **tainted** vì ảnh cross-origin chưa được phép đọc pixels qua cơ chế CORS phù hợp.

**Tình huống 10 — `no-cors`.** Developer bật `mode: 'no-cors'`, nhận `response.type === 'opaque'`. Có đọc JSON được không?

**Đáp án:** **Không.** Opaque response che body, headers và status HTTP thực tế.

**Tình huống 11 — Form submit cross-site.** Người dùng đã đăng nhập, trang khác gửi form tới endpoint thay đổi cài đặt. SOP có tự chặn request trước server không?

**Đáp án:** **Không nhất thiết.** SOP không thay thế bảo vệ CSRF; việc gửi form có thể xảy ra theo chính sách web hiện hành, cookie và server policy.

**Tình huống 12 — `Origin: null`.** Hai sandboxed iframes khác nhau đều tạo header `Origin: null`. Chúng có phải same-origin không?

**Đáp án:** **Không thể kết luận như vậy.** Các opaque origins riêng biệt có thể cùng serialize thành `null`.

**Tình huống 13 — API báo `401`.** Server trả `401` có `WWW-Authenticate` và ACAO hợp lệ. Frontend đọc status `401`. Đây là lỗi CORS không?

**Đáp án:** **Không.** CORS đã cho phép đọc response; vấn đề hiện tại là authentication.

**Tình huống 14 — `curl` thành công.** Curl đọc JSON API nhưng trình duyệt bị CORS. Server có hỏng HTTP không?

**Đáp án:** **Không nhất thiết.** Curl không thực thi CORS browser; cần kiểm tra `Origin`/ACAO/preflight bằng DevTools.

**Tình huống 15 — Dùng proxy local.** Frontend `:5173` fetch `/api/data`, dev proxy chuyển request đến backend `:8080`. Browser thấy same-origin hay cross-origin?

**Đáp án:** **Same-origin** theo URL browser gửi tới `:5173`. Hop proxy–backend là giao tiếp giữa server.

**Tình huống 16 — Redirect thay proxy.** Frontend `:5173` trả `302 Location: http://localhost:8080/api/data`. Browser tự theo. Có giữ same-origin không?

**Đáp án:** **Không.** URL redirect đích khác port, nên request tới đích là cross-origin.

**Tình huống 17 — Đọc storage.** `https://api.example.test` muốn đọc `localStorage` của `https://app.example.test` vì cùng công ty. Có được không?

**Đáp án:** **Không mặc nhiên.** Storage bị phân tách theo origin cùng những quy tắc partition/privacy khác. Cần giao thức chia sẻ dữ liệu tường minh và an toàn.

**Tình huống 18 — Nhúng bị CSP từ chối.** Iframe báo `frame-ancestors 'self'` trong console. Bật ACAO liệu có cho nhúng không?

**Đáp án:** **Không.** `frame-ancestors` là chính sách framing; CORS không thay thế nó.

**Tình huống 19 — HTTP/2.** Header request có `:authority: api.example.test` và `origin: https://app.example.test`. Đây có phải hai origin của cùng URL không?

**Đáp án:** **Không.** `:authority` xác định authority đích, còn `Origin` chỉ origin khởi tạo request theo quy tắc browser.

**Tình huống 20 — Script CDN.** Trang tải classic script từ CDN khác origin. Nếu script thực thi, nó có bị SOP “khóa” khỏi dữ liệu của trang đang nhúng chỉ vì nguồn tải khác origin?

**Đáp án:** **Không.** Classic script chạy trong ngữ cảnh trang nhúng. Đây là lý do cần tin tưởng và kiểm soát nguồn script.

## 24. Checklist cuối: kiểm tra SOP trước khi kết luận “lỗi CORS”

1. **Xác định origin của document.** Với URL HTTP(S), lấy đúng scheme, host và port hiệu dụng.
2. **Xác định URL đích thực tế.** Resolve relative URL, kiểm tra redirect và origin cuối.
3. **Phân loại thao tác.** Đang gửi request, nhúng tài nguyên, đọc Fetch body, đọc DOM iframe hay truy cập canvas/storage?
4. **So sánh same-origin.** Khác scheme, host hoặc port là cross-origin dù cùng IP/domain cha.
5. **Đừng thay same-origin bằng same-site.** Cookie `SameSite` và Fetch credentials dùng quy tắc khác nhau.
6. **Nếu Fetch cross-origin, kiểm tra CORS.** `Origin`, `Access-Control-Allow-Origin` và các điều kiện của request.
7. **Nếu có preflight, kiểm tra `OPTIONS` trước.** Không suy đoán request chính đã được gửi khi preflight thất bại.
8. **Nếu có cookie/credentials, xem ACAC và thuộc tính cookie.** Wildcard ACAO không hợp lệ cho credentialed response.
9. **Nếu lỗi iframe, phân biệt SOP DOM với CSP/frame policy.** Không dùng ACAO để mở quyền đọc DOM.
10. **Nếu cần trao đổi giữa windows, dùng `postMessage` có kiểm tra origin/source/schema.**
11. **Nếu thao tác có side effects, áp dụng auth, authorization và CSRF riêng.** SOP/CORS không thay thế chúng.
12. **Nếu lỗi Fetch bị reject, xem Network/Console.** Có HTTP response thật, CORS block, CSP, TLS, redirect hay timeout?
13. **Nếu thử bằng curl/Java, nhớ rằng đó không phải browser.** Thành công ở curl không xác nhận cấu hình CORS.
14. **Đừng dùng `no-cors` để đọc dữ liệu.** Opaque response không cung cấp body JSON cho JavaScript.
15. **Nếu có opaque origin/`Origin: null`, tránh coi nó là trusted origin.**
16. **Giữ thông tin lỗi an toàn.** Response lỗi cũng cần policy CORS phù hợp khi JS cần đọc, nhưng không được làm lộ dữ liệu vượt quyền.

**Kết luận:** **Same-Origin Policy là ranh giới bảo mật quan trọng của trình duyệt**, giúp script thuộc một origin không mặc nhiên đọc được DOM, storage và HTTP response của origin khác. SOP **không cấm mọi cross-origin request**, bởi web còn cần form, navigation, images, scripts và các cơ chế chia sẻ hợp lệ. Hiểu rõ sự khác biệt giữa **gửi**, **nhúng** và **đọc** giúp thiết kế CORS đúng, chống nhầm lẫn với auth/CSRF và gỡ lỗi giao tiếp client–server hiệu quả.

### Tài liệu tham khảo

- [WHATWG HTML — Origin](https://html.spec.whatwg.org/multipage/browsers.html#origin): origin, opaque origin và các ngữ cảnh duyệt web.
- [WHATWG URL — Origin](https://url.spec.whatwg.org/#origin): URL parsing, serialization và định nghĩa origin.
- [WHATWG Fetch — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): CORS checks, preflight, credential mode và filtered responses.
- [RFC 6454 — The Web Origin Concept](https://www.rfc-editor.org/rfc/rfc6454.html): khái niệm web origin và request header `Origin`.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): URL target, methods, response statuses, headers và kết nối.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): phân biệt cross-origin writes, embeds, reads và truy cập Window/DOM.
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): CORS response headers, preflight và credentials.
- [MDN — Window.postMessage](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage): giao tiếp giữa các cửa sổ với kiểm tra origin.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP): `connect-src`, `frame-ancestors` và bảo vệ bổ sung.
