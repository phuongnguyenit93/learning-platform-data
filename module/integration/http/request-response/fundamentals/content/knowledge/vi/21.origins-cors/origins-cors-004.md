# Phân biệt cùng origin, cùng site và cùng tên miền

Một frontend ở `https://app.example.com` gọi API ở `https://api.example.com`. Hai địa chỉ có cùng `example.com`, có thể cùng sở hữu một session cookie, và thậm chí được triển khai trên cùng máy chủ. Tuy nhiên, trình duyệt vẫn xem đây là một yêu cầu **cross-origin**, nên JavaScript cần một CORS response hợp lệ để đọc dữ liệu từ API. Trong khi đó, hai địa chỉ này thường được xem là **same-site** theo cơ chế *schemeful same-site* của web hiện đại.

Vì sao lại có sự khác biệt? Vì **origin**, **site** và **tên miền (domain name)** mô tả những mối quan hệ **không giống nhau**:

- **Same-origin (cùng nguồn):** Hai URL HTTP(S) có cùng **scheme, host và port hiệu dụng**.
- **Same-site (cùng site):** Với ngữ cảnh HTTP(S) thông thường, hai URL có cùng **scheme** và cùng **registrable domain**; cổng không quyết định site. Browser còn có các quy tắc đặc biệt cho IP, localhost và opaque origins.
- **Cùng tên miền:** Đây là cụm từ **mơ hồ nếu không nói rõ**. Nó có thể nghĩa là cùng **hostname đầy đủ**, cùng **domain đăng ký được** như `example.com`, hoặc cùng một **DNS zone/domain quản trị**. Không có phép kiểm tra “same-domain” duy nhất thay thế được hai khái niệm trên trong các tiêu chuẩn SOP/CORS/cookie.

Bài học nằm trong chương **Nguồn gốc và CORS** của mô-đun **HTTP request–response fundamentals**. Nắm đúng những ranh giới này giúp giải thích hành trình **URL → HTTP method → request/response headers → body → trình duyệt kiểm tra CORS, cookie, cache và kết nối**, thay vì đoán dựa trên việc hai URL “trông có vẻ cùng website”.

> **Ghi nhớ ngay:** `https://app.example.com` và `https://api.example.com` **khác origin**, thường **cùng site**, và **cùng registrable domain `example.com`**. Same-site **không miễn trừ CORS**; cùng domain cha **không bảo đảm chia sẻ `localStorage`**; cookie `SameSite` **không phải cơ chế xác thực hoặc bảo vệ CSRF toàn diện**.

## 1. Ba khái niệm trong một bảng

| Khái niệm | Định nghĩa thực hành | Có xét scheme? | Có xét host đầy đủ? | Có xét port? | Thường liên quan |
|---|---|---|---|---|---|
| **Same-origin** | Bộ ba `(scheme, host, port)` bằng nhau sau chuẩn hóa URL | **Có** | **Có** | **Có** | SOP, DOM access, Fetch/CORS, nhiều loại browser storage |
| **Schemeful same-site** | Scheme và registrable domain bằng nhau, có quy tắc fallback cho host đặc biệt | **Có** | **Không nhất thiết**: subdomain có thể khác | **Không** | Cookie `SameSite`, Fetch Metadata, ngữ cảnh first-party/third-party |
| **Cùng hostname** | Hostname của URL bằng nhau sau chuẩn hóa | **Không** | **Có** | **Không** | DNS, virtual host, định tuyến, kiểm tra cấu hình host |
| **Cùng registrable domain** | Cùng domain đăng ký được, xác định dựa trên Public Suffix List | **Không** | **Không**: subdomain có thể khác | **Không** | Nhận diện ranh giới site/cookie domain |
| **Cùng DNS zone** | Được quản trị trong cùng một vùng DNS theo cấu hình | **Không** | Không phải phép so sánh URL đơn giản | **Không** | Quản trị DNS; **không tự quyết định SOP/CORS** |

Đừng nói “cùng domain là an toàn” nếu chưa chỉ rõ **domain nào**, **theo tiêu chuẩn nào** và **cho thao tác nào**.

### Ví dụ nhanh

```text
Trang:    https://shop.example.com
API:      https://api.example.com

Scheme:   https = https
Host:     shop.example.com != api.example.com
Port:     443 = 443 (mặc định)

Same-origin?            KHÔNG
Same-site?              CÓ, cùng schemeful site https://example.com
Cùng hostname đầy đủ?   KHÔNG
Cùng registrable domain? CÓ, example.com
```

## 2. Đọc một URL để xác định origin

Lấy URL:

```text
https://api.example.com:8443/v1/products?page=2#detail
|---|   |-------------| |--| |----------| |-----| |----|
scheme        host      port     path      query fragment

Origin: https://api.example.com:8443
```

Với URL HTTP(S), origin chỉ dùng:

1. **Scheme**, ví dụ `http` hoặc `https`.
2. **Host** đã được URL parser chuẩn hóa, ví dụ `api.example.com`, IPv4 hoặc IPv6.
3. **Port hiệu dụng**, thường là cổng ghi trong URL hoặc mặc định theo scheme.

**Path, query và fragment không nằm trong origin.** Fragment còn không được gửi trong HTTP request-target tới server.

### Scheme khác: cross-origin dù hostname giống

```text
http://app.example.com
https://app.example.com
```

Hai URL này **khác origin**, vì `http` khác `https`. Việc cả hai cùng phục vụ nội dung từ một server hoặc một tổ chức không thay đổi phép so sánh.

### Port khác: cross-origin dù cùng máy

```text
http://localhost:5173
http://localhost:8080
```

Cả hai đều dùng `http`, host `localhost`, nhưng port khác; do đó **cross-origin**.

### Port mặc định được chuẩn hóa

| URL A | URL B | Same-origin? | Giải thích |
|---|---|---|---|
| `http://example.com` | `http://example.com:80` | **Có** | HTTP mặc định cổng 80 |
| `https://example.com` | `https://example.com:443` | **Có** | HTTPS mặc định cổng 443 |
| `https://example.com` | `https://example.com:8443` | **Không** | Port hiệu dụng khác |
| `http://example.com:443` | `https://example.com:443` | **Không** | Scheme khác, dù port cùng là 443 |
| `https://example.com/a` | `https://example.com/b?q=1` | **Có** | Chỉ path/query khác |

### Dùng `URL.origin` thay vì tự tách chuỗi

```js
const first = new URL('https://APP.example.com:443/products');
const second = new URL('https://app.example.com/orders?id=42');
const third = new URL('https://app.example.com:8443/orders');

console.log(first.origin);  // https://app.example.com
console.log(second.origin); // https://app.example.com
console.log(third.origin);  // https://app.example.com:8443

console.log(first.origin === second.origin); // true
console.log(first.origin === third.origin);  // false
```

`URL.port` có thể là chuỗi rỗng với port mặc định, nhưng điều đó **không có nghĩa port không được xét**. URL parser đã áp dụng quy tắc chuẩn hóa.

## 3. “Cùng tên miền” có ít nhất ba cách hiểu khác nhau

Thuật ngữ **domain name** mô tả tên trong DNS, nhưng trong hội thoại lập trình, “cùng domain” thường được dùng quá rộng.

### Nghĩa A — Cùng hostname đầy đủ

```text
https://api.example.com/v1
http://api.example.com:8080/v2

Hostname đều là api.example.com.
Origin khác vì scheme và port.
Schemeful site cũng khác vì scheme http/https khác nhau.
```

Nếu người nói “hai URL cùng host”, cần hiểu họ đang so sánh **`api.example.com`**, không phải toàn bộ origin.

### Nghĩa B — Cùng domain đăng ký được

```text
https://app.example.com
https://api.example.com

Hostname khác.
Registrable domain của cả hai: example.com.
```

Đây là khái niệm gần với việc xác định **site** (sau khi xét thêm scheme), nhưng không thay thế phép kiểm tra origin.

### Nghĩa C — Cùng tổ chức hoặc cùng vùng DNS quản trị

Một doanh nghiệp có thể vận hành `example.com`, `example.net` hoặc một host nằm trong dịch vụ cloud của bên thứ ba. Cùng tổ chức sở hữu **không tự tạo same-site hoặc same-origin**; tương tự, các subdomain dưới cùng một DNS zone không tự chia sẻ quyền bảo mật của browser.

**Khuyến nghị khi trao đổi kỹ thuật:** Hãy nói rõ “cùng hostname”, “cùng registrable domain”, “same-site” hoặc “same-origin”; tránh dùng “cùng domain” làm cơ sở quyết định CORS/CSRF.

## 4. Registrable domain và Public Suffix List

Để hiểu *site*, cần hiểu **public suffix** và **registrable domain**.

### Vì sao không thể lấy hai nhãn cuối của hostname?

Ví dụ:

```text
app.example.com
    example.com       -> registrable domain thông thường

api.example.co.uk
    example.co.uk     -> registrable domain
    co.uk             -> public suffix
```

Nếu chỉ lấy hai nhãn cuối từ `api.example.co.uk`, ta được `co.uk` — **sai**. `co.uk` là một public suffix; các tổ chức khác nhau có thể đăng ký những tên riêng dưới nó.

Trình duyệt và nhiều thư viện sử dụng **Public Suffix List (PSL)** cùng các thuật toán liên quan để xác định ranh giới đăng ký; thuật ngữ **eTLD+1** thường chỉ public suffix cộng thêm một nhãn liền trước để tạo registrable domain.

| Hostname | Public suffix minh họa | Registrable domain thường được xác định |
|---|---|---|
| `app.example.com` | `com` | `example.com` |
| `api.example.co.uk` | `co.uk` | `example.co.uk` |
| `store.example.org` | `org` | `example.org` |
| `alice.github.io` | `github.io` trong danh sách private PSL thường dùng | `alice.github.io` |
| `bob.github.io` | `github.io` | `bob.github.io` |

**Hai tài khoản `alice.github.io` và `bob.github.io` không nên bị coi là cùng một site** chỉ vì chung đuôi `github.io`: `github.io` được xử lý như public suffix trong những triển khai dùng phần private của PSL. Điều này phản ánh việc các chủ tài khoản độc lập không tự tin cậy nhau.

### Registrable domain không phải toàn bộ khái niệm sở hữu

PSL mô tả ranh giới đăng ký cho nhiều trường hợp, **không xác minh ai thực sự kiểm soát một server hay một ứng dụng**, cũng không chứng minh hai subdomain đều đáng tin cậy. Một subdomain bị chiếm quyền (*subdomain takeover*) vẫn có thể ở cùng registrable domain với ứng dụng của tổ chức.

**Đừng tự tính registrable domain bằng `hostname.split('.').slice(-2).join('.')`** trong code bảo mật, cookie hoặc phân loại site. Nó sai với các public suffix nhiều nhãn như `co.uk` và các hosting suffix.

## 5. Schemeful same-site: site có xét HTTPS không?

Trong mô hình **schemeful same-site** hiện đại, một site thông thường được biểu diễn bởi:

> **Site ≈ (scheme, registrable domain)**.

Khi không lấy được registrable domain, các quy tắc của nền tảng web sử dụng host/khái niệm origin phù hợp cho những trường hợp như IP hoặc localhost. Đây là mô hình khái quát cho các URL HTTP(S); **không áp dụng máy móc** cho mọi opaque origin hay scheme đặc biệt.

### Hai subdomain cùng HTTPS

```text
https://app.example.com
https://api.example.com:8443

Scheme: https = https
Registrable domain: example.com = example.com
Port: 443 vs 8443, KHÔNG quyết định site

=> Same-site: CÓ
=> Same-origin: KHÔNG
```

### Cùng registrable domain nhưng đổi HTTP sang HTTPS

```text
http://app.example.com
https://api.example.com

Registrable domain: example.com = example.com
Scheme: http != https

=> Schemeful same-site: KHÔNG
=> Same-origin: KHÔNG
```

Đây là điểm khác với cách hiểu *same-site* không xét scheme trong nhiều tài liệu cũ. Khi thiết kế cookie hoặc phân tích request trình duyệt hiện đại, phải biết **mô hình schemeful** đang được áp dụng.

### Cổng không quyết định same-site

```text
https://app.example.com:443
https://app.example.com:9443

Same-origin: KHÔNG (port khác)
Same-site: CÓ (scheme và registrable domain giống)
Same hostname: CÓ
```

Do đó **same-site là quan hệ rộng hơn same-origin** với các tuple HTTP(S) thông thường. Nhưng **nó không cấp thêm quyền đọc response cross-origin**.

## 6. Ma trận so sánh theo từng cặp URL

Lấy URL A và B ở mỗi hàng. Cột **“Cùng tên host?”** nghĩa là hostname bằng nhau, không phải cùng domain cha.

| URL A | URL B | Same-origin? | Schemeful same-site? | Cùng hostname? |
|---|---|---|---|---|
| `https://app.example.com/a` | `https://app.example.com/b` | **Có** | **Có** | **Có** |
| `https://app.example.com` | `https://app.example.com:443` | **Có** | **Có** | **Có** |
| `https://app.example.com` | `https://APP.example.com` | **Có** | **Có** | **Có** |
| `https://app.example.com` | `https://app.example.com:8443` | **Không** | **Có** | **Có** |
| `http://app.example.com` | `https://app.example.com` | **Không** | **Không** | **Có** |
| `http://app.example.com:443` | `https://app.example.com:443` | **Không** | **Không** | **Có** |
| `https://app.example.com` | `https://api.example.com` | **Không** | **Có** | **Không** |
| `https://example.com` | `https://www.example.com` | **Không** | **Có** | **Không** |
| `https://app.example.com` | `http://api.example.com` | **Không** | **Không** | **Không** |
| `https://app.example.com` | `https://shop.example.net` | **Không** | **Không** | **Không** |
| `https://a.example.co.uk` | `https://b.example.co.uk` | **Không** | **Có** | **Không** |
| `https://a.example.co.uk` | `https://b.other.co.uk` | **Không** | **Không** | **Không** |
| `https://alice.github.io` | `https://bob.github.io` | **Không** | **Không** | **Không** |
| `http://localhost:5173` | `http://localhost:8080` | **Không** | **Có** | **Có** |
| `http://localhost:8080` | `http://127.0.0.1:8080` | **Không** | **Không** | **Không** |
| `https://192.0.2.1:443` | `https://192.0.2.1:8443` | **Không** | **Có**, với site dựa trên IP | **Có** |
| `https://192.0.2.1` | `https://192.0.2.2` | **Không** | **Không** | **Không** |

Trong bảng, so sánh dùng URL HTTP(S) thông thường và mô hình schemeful site. Những trường hợp **opaque origin, sandbox, file URL hoặc browser policies đặc biệt** cần phân tích riêng. Hostnames/IP ví dụ không khẳng định các địa chỉ đó đang chạy dịch vụ thật.

### Tập trung vào ba trường hợp quan trọng nhất

```text
1) https://app.example.com  vs  https://api.example.com
   Khác origin; cùng site; khác hostname.

2) http://localhost:5173  vs  http://localhost:8080
   Khác origin; cùng site; cùng hostname.

3) http://app.example.com  vs  https://app.example.com
   Khác origin; khác schemeful site; cùng hostname.
```

Nếu nắm chắc ba trường hợp này, phần lớn tranh luận “cùng domain sao vẫn lỗi CORS?” sẽ được giải đáp.

## 7. Same-origin liên quan trực tiếp đến SOP và quyền đọc DOM

**Same-Origin Policy (SOP)** là một tập quy tắc của browser giới hạn việc script ở origin này đọc hoặc thao tác dữ liệu nhạy cảm từ origin khác.

Ví dụ trang:

```text
Trang cha: https://app.example.com
Iframe:   https://account.example.com

=> Same-site nhưng cross-origin
```

```html
<iframe id="account" src="https://account.example.com/profile"></iframe>
```

```js
const frame = document.getElementById('account');
frame.addEventListener('load', () => {
  try {
    console.log(frame.contentWindow.document.body.innerText);
  } catch (error) {
    console.log('Không được đọc DOM iframe cross-origin:', error.name);
  }
});
```

**Dù iframe cùng registrable domain và same-site, SOP vẫn không cho trang cha tùy ý đọc DOM nếu origin khác.** Tương tự, hai origin không mặc nhiên chia sẻ `localStorage` hoặc `IndexedDB` chỉ vì cùng domain cha.

### SOP không cấm mọi request cross-origin

Browser có thể gửi một số HTML form, tải ảnh, nhúng stylesheet hoặc điều hướng đến URL khác origin theo chính sách của từng loại tài nguyên. Tuy nhiên:

- **Gửi request** khác với **được phép đọc response**.
- **Nhúng tài nguyên** khác với **được phép đọc dữ liệu bên trong**.
- CORS có thể cấp quyền đọc **HTTP response** trong ngữ cảnh Fetch thích hợp, chứ không tự mở DOM iframe.

**Same-site không tự nới SOP.** Đây là lý do một hệ thống nhiều subdomain vẫn thường cần CORS.

## 8. CORS kiểm tra origin, không dùng “cùng site” làm ngoại lệ

Xét frontend:

```text
Document origin: https://app.example.com
API origin:      https://api.example.com
Schemeful site:  https://example.com (giống nhau)
```

JavaScript gọi:

```js
const response = await fetch('https://api.example.com/v1/products');
const data = await response.json();
```

Vì **origin khác**, browser áp dụng các quy tắc cross-origin Fetch/CORS. Ví dụ HTTP/1.1 logic:

```http
GET /v1/products HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Accept: */*

```

Để browser cho JavaScript đọc response, server có thể trả:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Content-Type: application/json
Cache-Control: no-store

{"items":[{"id":42,"name":"Bút mực"}]}
```

**`Origin` chứa origin của trang khởi tạo, không phải registrable domain.** Giá trị ACAO cần phù hợp với origin cụ thể theo quy tắc CORS, không được thay bằng `https://example.com` chỉ vì trang và API cùng site.

### Ví dụ sai

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://example.com
Content-Type: application/json

{"items":[]}
```

Nếu request mang `Origin: https://app.example.com`, ACAO `https://example.com` **không khớp** chỉ vì chúng cùng registrable domain. Browser sẽ không coi ACAO đó là cho phép origin thực tế.

### Dùng allowlist đầy đủ

Server có thể cho phép một tập origins cụ thể:

```text
https://app.example.com
https://admin.example.com
https://partner.example.org
```

Với mỗi request, server kiểm tra **origin trọn vẹn gồm scheme/host/port**, rồi trả đúng **một origin được phép** trong `Access-Control-Allow-Origin`. Không phát danh sách origins phân tách dấu phẩy vào ACAO và không tự động tin mọi subdomain.

## 9. Same-site chủ yếu giúp hiểu cookie `SameSite`, không phải CORS

Cookie HTTP có mô hình phạm vi riêng; thuộc tính **`SameSite`** ảnh hưởng việc browser **có gửi cookie trong bối cảnh site tương ứng hay không**.

Các giá trị phổ biến:

| Thuộc tính | Ý nghĩa khái quát |
|---|---|
| **`SameSite=Strict`** | Cookie chỉ được gửi trong các trường hợp same-site đủ điều kiện |
| **`SameSite=Lax`** | Cho phép cookie trong các trường hợp same-site và một số điều hướng top-level cross-site theo quy tắc áp dụng |
| **`SameSite=None`** | Không áp hạn chế same-site theo thuộc tính đó; thường phải có `Secure`, vẫn chịu browser privacy policies |

**Không diễn giải `SameSite=Lax` đơn giản là “cross-site luôn cấm”**: top-level navigation với các phương thức an toàn có ngoại lệ quan trọng. **`SameSite=None` không đảm bảo cookie được gửi**, vì cookie còn chịu domain/path/secure, hạn sử dụng, partitioning và chính sách chặn third-party cookies.

### Sibling subdomains: cross-origin nhưng same-site

```text
Trang: https://app.example.com
API:   https://api.example.com

Cookie request có thể được coi là same-site.
Fetch request vẫn cross-origin.
```

Giả sử API dùng session cookie. Hai điều kiện tách biệt:

1. Cookie có đủ điều kiện được gửi tới host API và trong ngữ cảnh site hay không?
2. JavaScript frontend có được đọc **response cross-origin** theo CORS hay không?

**Trả lời “có” cho điều 1 không tự trả lời “có” cho điều 2.**

## 10. Cookie `Domain` và host-only cookie không dùng cùng phép so sánh origin

Một cookie được phát bằng `Set-Cookie` có thể là **host-only** hoặc có phạm vi domain rộng hơn.

### Host-only: không có `Domain`

API ở `https://api.example.com` trả:

```http
HTTP/1.1 200 OK
Set-Cookie: sid=opaque-session-value; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Length: 0

```

Cookie **không có thuộc tính `Domain`** nên gắn với host đã thiết lập, ở đây là `api.example.com`; nó **không tự mở rộng** sang `app.example.com`. Cookie scope còn phụ thuộc Path, Secure, SameSite và các điều kiện khác.

### Domain cookie: có thể áp dụng cho subdomain

API có thể trả:

```http
HTTP/1.1 200 OK
Set-Cookie: sid=opaque-session-value; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Length: 0

```

Khi thuộc tính `Domain=example.com` được browser chấp nhận, cookie có thể được gửi tới **`example.com` và các subdomain phù hợp**, trong đó có `app.example.com` và `api.example.com`, nếu thỏa các điều kiện cookie khác. **Điều này không biến hai origin thành một.**

### Cookie không phân vùng theo port giống SOP

```text
https://api.example.com:443
https://api.example.com:8443

Origin: khác nhau.
Hostname: giống nhau.
Site: giống nhau.
Cookie: cơ chế Domain/Path không dùng port để phân tách như origin.
```

Vì cookie không được cách ly theo port giống origin, không dùng hai cổng khác nhau trên cùng host làm ranh giới bảo mật cho session cookie. Một số ngữ cảnh TLS/`Secure`/browser policy vẫn có thể ảnh hưởng việc gửi cookie.

### Vì sao không nên chia sẻ cookie domain vô điều kiện?

Mở `Domain=example.com` có thể khiến cookie được gửi tới nhiều subdomain hơn mức cần thiết. Nếu một subdomain bị khai thác/chiếm quyền, bề mặt rủi ro có thể tăng. Với cookie nhạy cảm, cân nhắc **host-only cookie** và prefix **`__Host-`** khi phù hợp: cookie có prefix này cần `Secure`, `Path=/` và **không có `Domain`** theo quy tắc browser.

**`HttpOnly` hạn chế JavaScript đọc cookie**, không thay thế kiểm tra authorization. Và JavaScript không thể lấy `Set-Cookie` thông qua `response.headers.get('Set-Cookie')` chỉ bằng CORS expose vì đây là forbidden response-header name trong Fetch.

## 11. Fetch credentials: cùng site nhưng browser có thể không gửi cookie

Trong browser, `fetch()` có credentials mode, với mặc định **`same-origin`**.

Trang `https://app.example.com` gọi API:

```js
const response = await fetch('https://api.example.com/account/me');
```

Dù hai URL **same-site**, chúng vẫn **cross-origin**. Do đó, cookie/session credential **không được Fetch tự động gửi chỉ vì same-site** với credentials mode mặc định.

Nếu API thực sự dựa vào session cookie:

```js
const response = await fetch('https://api.example.com/account/me', {
  method: 'GET',
  credentials: 'include',
  headers: { Accept: 'application/json' }
});
```

Server cần trả response CORS phù hợp cho credentialed request:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"id":7,"displayName":"Người dùng"}
```

### Không dùng ACAO wildcard với credentialed Fetch

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Với Fetch **`credentials: 'include'`**, browser không cho JavaScript đọc response khi ACAO dùng `*`. Phải dùng **origin cụ thể được phép** cùng các CORS conditions thích hợp.

`credentials: 'include'` **không đảm bảo** cookie chắc chắn được gửi: thuộc tính `Domain`, `Path`, `Secure`, `SameSite`, partitioning và các chính sách privacy của browser vẫn áp dụng.

### Cùng site không cho phép bỏ qua xác thực

Một ứng dụng có thể bật CORS cho `https://app.example.com` nhưng API vẫn phải xác minh session/token, quyền user, scope và tài nguyên được phép truy cập. CORS cho phép **browser đọc response**, không tự xác nhận người gọi đáng tin cậy.

## 12. Cookie `SameSite` không bảo vệ toàn diện trước CSRF từ subdomain

**CSRF** là rủi ro khi một trang không mong muốn kích hoạt request có tác dụng phụ dựa trên ambient credentials như session cookie. SOP/CORS có thể chặn script **đọc response** nhưng không nhất thiết chặn request được **gửi đến server**.

### Tình huống sibling subdomain không đáng tin cậy

```text
Ứng dụng:  https://bank.example.com
Subdomain: https://promo.example.com

=> Khác origin.
=> Same-site theo schemeful site https://example.com.
```

Nếu subdomain `promo` bị xâm nhập, một script trên đó có thể tạo request đến `bank`. Cookie `SameSite=Strict` hoặc `Lax` **không tự ngăn mọi request same-site**, bởi quan hệ site vẫn có thể là same-site dù hai origin khác nhau.

Vì vậy **không nên dựa duy nhất vào `SameSite`** để bảo vệ các hành động nhạy cảm trong hệ sinh thái nhiều subdomain. Cần cân nhắc CSRF tokens, kiểm tra `Origin`/`Referer` theo chính sách, Fetch Metadata, xác thực/phân quyền, và thiết kế endpoint an toàn.

### CORS không ngăn mọi cross-site write

Một form HTML có thể gửi `POST` tới origin khác trong một số điều kiện:

```html
<form action="https://bank.example.com/settings" method="post">
  <input name="email" value="changed@example.com">
  <button type="submit">Gửi</button>
</form>
```

Browser có thể **cho gửi request**, dù trang gửi form không được đọc response do SOP. Server phải bảo vệ thao tác ghi; đừng coi việc thiếu ACAO như một cơ chế chống CSRF.

**Cùng site không có nghĩa cùng mức độ tin cậy**, nhất là với hosting đa tenant, subdomain do đối tác vận hành hoặc một subdomain đã bị chiếm quyền.

## 13. Same-origin storage khác cookie domain

Một số dữ liệu phía browser được chia theo **origin**, không chỉ theo cookie domain:

| Cơ chế | Ranh giới chính cần nhớ |
|---|---|
| **`localStorage`** | Chủ yếu theo origin, còn có các quy tắc partitioning/privacy hiện đại |
| **`sessionStorage`** | Gắn với origin và ngữ cảnh tab/top-level browsing context |
| **IndexedDB** | Chủ yếu theo origin/storage key theo các quy tắc browser |
| **Cookie không có `Domain`** | Host-only và Path; **không dùng port để tách như origin** |
| **Cookie có `Domain`** | Có thể gửi đến domain cha và các subdomain phù hợp |
| **Cache HTTP** | Theo URL/cache key, `Vary`, freshness, auth và chính sách cache; không chỉ “cùng site” |

Ví dụ:

```js
// Chạy ở https://app.example.com
localStorage.setItem('theme', 'dark');

// Script chạy ở https://api.example.com không tự đọc được
// localStorage của app.example.com chỉ vì cùng example.com.
```

Không dùng `document.domain` để cố cho các subdomain dùng chung storage: cơ chế nới origin cũ này **đã deprecated**, không nới toàn bộ Fetch/storage checks và không được khuyến nghị cho thiết kế mới.

### Same-origin còn có chính sách bổ sung

Ngay cả khi hai tài liệu same-origin, sandboxed iframe, storage partitioning, permissions policy hoặc cơ chế cô lập ngữ cảnh vẫn có thể giới hạn một số quyền. Same-origin là **một điều kiện quan trọng**, không phải cam kết mọi Web API đều cho quyền tuyệt đối.

## 14. Browser Fetch Metadata: `Sec-Fetch-Site` nói về quan hệ site

Một browser có thể gửi các **Fetch Metadata request headers**, trong đó có **`Sec-Fetch-Site`**, để server hiểu request được khởi tạo trong quan hệ nào.

Các giá trị thường gặp:

| Giá trị | Diễn giải thực hành |
|---|---|
| **`same-origin`** | Request có quan hệ cùng origin theo Fetch Metadata |
| **`same-site`** | Không same-origin nhưng cùng site theo các quy tắc liên quan |
| **`cross-site`** | Request có quan hệ cross-site |
| **`none`** | Một số request không có site khởi tạo, ví dụ điều hướng trực tiếp do user |

Ví dụ, trang `https://app.example.com` gọi `https://api.example.com`:

```http
GET /v1/products HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Sec-Fetch-Site: same-site
Sec-Fetch-Mode: cors

```

Ở đây `Sec-Fetch-Site: same-site` **không có nghĩa request là same-origin** và **không làm CORS trở nên không cần thiết**.

### Fetch Metadata hỗ trợ phòng thủ nhưng không thay thế auth

Server có thể sử dụng `Sec-Fetch-Site` cùng method, route, CSRF policy và các tín hiệu khác để chặn những request cross-site không mong muốn. Tuy nhiên:

- Không phải mọi browser/client đều gửi Fetch Metadata headers.
- Client ngoài browser có thể giả lập headers; chúng không phải chữ ký xác thực.
- Redirects và các ngữ cảnh khởi tạo khác nhau ảnh hưởng cách browser phân loại request.
- **Same-site** có thể bao gồm subdomain không đáng tin cậy, nên không cho phép mọi `same-site` request mà bỏ qua CSRF.

Đừng biến `Sec-Fetch-Site` thành quy tắc “nếu same-site thì cho sửa dữ liệu” thiếu kiểm soát.

## 15. Ngữ cảnh top-level site, third-party cookies và phân vùng storage

Trong browser hiện đại, một iframe hoặc tài nguyên cross-site có thể chịu chính sách **third-party cookies**, **storage partitioning** và bảo vệ tracking, ngoài phép so sánh origin/site cơ bản.

Ví dụ:

```text
Top-level page: https://news.example.net
Iframe:         https://shop.example.com

Hai địa chỉ cross-site.
```

Cookie của `shop.example.com` có `SameSite=None; Secure` **vẫn không được đảm bảo sẽ gửi** trong mọi browser, vì người dùng hoặc trình duyệt có thể giới hạn third-party cookies hay áp dụng partitioning.

Ngược lại, tài nguyên `https://api.example.com` trong trang `https://app.example.com` thường thuộc **same-site context**, nhưng vẫn là **cross-origin Fetch** và cần kiểm tra CORS khi script muốn đọc body.

### First-party và third-party không thay thế origin

“First-party”/“third-party” thường được đánh giá theo **top-level site và ngữ cảnh sử dụng**, chứ không trực tiếp trả lời câu hỏi “hai URL same-origin không?”. Một API có thể:

- Khác origin với frontend.
- Cùng site với frontend.
- Cần CORS để JavaScript đọc response.
- Đồng thời chịu cookie và storage policies theo ngữ cảnh browser cụ thể.

Đây không phải các nhận định mâu thuẫn; chúng đang nói về **những lớp kiểm soát khác nhau**.

## 16. Public suffix và nhiều tenant: trường hợp dễ tạo lỗ hổng

Giả sử một dịch vụ hosting cho mỗi người dùng một subdomain:

```text
https://alice.github.io
https://bob.github.io
```

Trong các browser/libraries sử dụng phần private của Public Suffix List, `github.io` được xem như một public suffix, nên:

```text
Registrable domain A: alice.github.io
Registrable domain B: bob.github.io

=> Cross-site, không phải same-site chỉ vì chung github.io.
```

**Không cho phép CORS credentials** chỉ dựa trên phép kiểm tra `hostname.endsWith('github.io')`. Các subdomain ở dịch vụ hosting có thể thuộc những người dùng hoàn toàn khác nhau.

### Lỗi kiểm tra chuỗi hời hợt

Ví dụ **không an toàn**:

```js
function isAllowedOrigin(origin) {
  return origin.includes('example.com');
}
```

Những URL có host chứa chuỗi `example.com` nhưng không thuộc domain được tin cậy có thể lọt qua. Tương tự, kiểm tra suffix mà không xác minh ranh giới dấu chấm, scheme và port có thể nhận sai.

Cách triển khai an toàn hơn với tập nhỏ ổn định là **allowlist exact origins**:

```js
const allowedOrigins = new Set([
  'https://app.example.com',
  'https://admin.example.com'
]);

function isAllowedOrigin(origin) {
  return allowedOrigins.has(origin);
}
```

Trong ứng dụng thật cần parse/canonicalize origin theo quy tắc URL, quản lý cấu hình tin cậy và xử lý `Origin: null` riêng; không tin dữ liệu header như một credential.

## 17. Các trường hợp đặc biệt: localhost, IP, IDN và opaque origins

### Localhost và IP

```text
http://localhost:5173
http://localhost:8080
=> Khác origin, thường cùng site.

http://localhost:8080
http://127.0.0.1:8080
=> Khác hostname, khác origin; không coi là cùng site.

http://127.0.0.1:8080
http://127.0.0.1:9090
=> Khác origin; cùng site theo scheme/host IP.
```

Mỗi địa chỉ IPv4/IPv6 là một host riêng; URL có địa chỉ IPv6 thường dùng dạng ngoặc vuông như `http://[::1]:8080`. Dù cùng máy vật lý, browser không biến `localhost` thành `127.0.0.1` khi so sánh origin.

### Hostnames quốc tế (IDN)

URL parser chuẩn hóa nhiều hostnames quốc tế sang dạng mã hóa phù hợp (chẳng hạn Punycode) để so sánh. **Đừng dùng so sánh chuỗi Unicode thô** hay giả định hai chữ trông giống nhau có nghĩa cùng host/domain. Với code bảo mật, dùng URL parser và công cụ Public Suffix List đáng tin cậy.

### Opaque origins

`data:` URLs hoặc iframe sandboxed không có `allow-same-origin` có thể tạo **opaque origin**; khi serialize origin vào header, browser có thể gửi:

```http
Origin: null
```

Hai opaque origins khác nhau có thể cùng serialize thành `"null"` mà **không same-origin**. Không dùng phép kiểm tra chuỗi `URL.origin === 'null'` để khẳng định hai tài liệu chia sẻ nguồn. `about:blank` trong một số ngữ cảnh có thể kế thừa origin; `blob:` có quy tắc origin riêng; `file:` phụ thuộc nhiều quy tắc triển khai.

**Không mặc định cho phép `Access-Control-Allow-Origin: null` với credentials**, vì một số ngữ cảnh opaque không đáng tin cậy có thể được browser nhận diện bằng giá trị serialize giống nhau.

## 18. Relative URL, redirects và reverse proxy thay đổi điều ta đang so sánh

### Relative URL cần base URL

Trang đang ở `https://app.example.com/dashboard`:

```js
const a = new URL('/api/products', 'https://app.example.com/dashboard');
const b = new URL('//api.example.com/products', 'https://app.example.com/dashboard');

console.log(a.href);   // https://app.example.com/api/products
console.log(a.origin); // https://app.example.com
console.log(b.href);   // https://api.example.com/products
console.log(b.origin); // https://api.example.com
```

`/api/products` và `//api.example.com/products` đều là relative references theo ngữ cảnh, nhưng **URL sau khi resolve khác origin**. Khi code chạy trong document có thẻ `<base href>`, relative URLs còn có thể được resolve theo document base; đừng suy origin đích chỉ từ chuỗi raw.

### Redirect đổi origin

```http
HTTP/1.1 302 Found
Location: https://api-v2.example.com/products
Content-Length: 0

```

Browser có thể theo redirect sang một host mới. Khi debug, cần xét **origin của URL cuối**, chính sách CORS ở các bước phù hợp, credentials và việc phát lại method/body nếu có. **“Cùng site” với URL ban đầu không đảm bảo redirect được browser đọc thành công.**

### Reverse proxy giữ URL trình duyệt same-origin

```mermaid
sequenceDiagram
    participant B as Browser tại localhost:5173
    participant F as Frontend proxy :5173
    participant A as API server :8080
    B->>F: GET /api/products
    Note over B,F: URL browser gọi là same-origin
    F->>A: Proxy GET /api/products
    A-->>F: 200 JSON
    F-->>B: 200 JSON
```

Nếu frontend `http://localhost:5173` gọi `/api/products` và máy chủ ở `:5173` **proxy ở phía server** tới `:8080`, browser nhìn thấy request **same-origin**, không phải cross-origin `fetch` trực tiếp tới port `8080`.

**Redirect sang `http://localhost:8080/api/products` thì khác**: browser đi tới port mới, tạo cross-origin request. Reverse proxy vẫn phải bảo đảm routing, forwarding, cookie và authentication an toàn.

## 19. Phân biệt `Host`, `Origin` và `Sec-Fetch-Site` trong một request

Xét browser đang ở `https://app.example.com` gọi API `https://api.example.com`:

```http
GET /v1/products HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Sec-Fetch-Site: same-site
Sec-Fetch-Mode: cors
Accept: application/json

```

| Trường | Giá trị | Diễn giải |
|---|---|---|
| **`Host`** | `api.example.com` | Host đích của HTTP/1.1 request |
| **`Origin`** | `https://app.example.com` | Origin của ngữ cảnh tạo request |
| **`Sec-Fetch-Site`** | `same-site` | Quan hệ site do browser phân loại trong tình huống này |
| **`Sec-Fetch-Mode`** | `cors` | Fetch request mode ở ngữ cảnh minh họa |

Ba trường **không đồng nghĩa**. Một request có thể **`Sec-Fetch-Site: same-site` nhưng vẫn cần CORS** vì `Origin` khác origin đích.

### HTTP/2 và HTTP/3

Trong HTTP/2/3, request target sử dụng các pseudo-headers:

```text
:method: GET
:scheme: https
:authority: api.example.com
:path: /v1/products
origin: https://app.example.com
sec-fetch-site: same-site
```

Đây là biểu diễn **logic** của các trường, không phải HTTP/1.1 request line trên đường truyền. HTTP version và stream framing **không thay đổi tiêu chí so sánh same-origin/same-site của browser**.

### Header không phải thông tin danh tính đáng tin cậy

`Origin` và `Sec-Fetch-Site` được browser tạo theo quy tắc của nó, nhưng các client ngoài browser có thể **tự gửi các header giả lập**. Backend không dùng chúng thay authentication/authorization; chỉ dùng như tín hiệu hỗ trợ khi áp dụng bảo vệ CSRF/Fetch Metadata phù hợp.

## 20. JavaScript: cách so sánh origin và giới hạn khi tính site

### So sánh HTTP(S) origin đúng

```js
function sameHttpOrigin(urlA, urlB, baseUrl) {
  const a = new URL(urlA, baseUrl);
  const b = new URL(urlB, baseUrl);
  if (!['http:', 'https:'].includes(a.protocol) ||
      !['http:', 'https:'].includes(b.protocol)) {
    throw new Error('Ví dụ này chỉ hỗ trợ HTTP(S) tuple origins');
  }
  return a.origin === b.origin;
}

const base = 'https://app.example.com/dashboard';

console.log(sameHttpOrigin('/products', '/orders', base)); // true
console.log(sameHttpOrigin('/api', 'https://api.example.com/v1', base)); // false
console.log(sameHttpOrigin('https://app.example.com:443/a',
                           'https://app.example.com/b', base)); // true
```

Với URL HTTP(S) thông thường, `URL.origin` do parser chuẩn hóa phản ánh đúng origin serialized. **Không áp dụng phép so sánh string này để chứng minh hai opaque origins bằng nhau**, vì nhiều opaque origins khác nhau cùng có thể được serialize là `null`.

### Không có phép “lấy site chuẩn” chỉ bằng `hostname.split('.')`

Ví dụ không nên dùng để ra quyết định bảo mật:

```js
// SAI với co.uk, github.io, các public suffix khác và trường hợp đặc biệt:
function naiveDomain(hostname) {
  return hostname.split('.').slice(-2).join('.');
}

console.log(naiveDomain('api.example.co.uk')); // "co.uk" => sai
```

Nếu ứng dụng **thực sự cần** tính registrable domain/schemeful site, sử dụng thư viện Public Suffix List được duy trì và tuân thủ quy tắc URL/browser, đồng thời xét các trường hợp IP, localhost và opaque origins. **Không có thuộc tính chuẩn phổ quát `window.location.site` tương đương trực tiếp `window.location.origin`** để thay thế toàn bộ thuật toán site.

### Bảng thực nghiệm hữu ích

```js
const candidates = [
  'https://app.example.com/a',
  'https://api.example.com/v1',
  'https://app.example.com:8443/a',
  'http://app.example.com/a',
  'http://localhost:5173/a',
  'http://localhost:8080/a'
];

for (const input of candidates) {
  const u = new URL(input);
  console.log({
    href: u.href,
    origin: u.origin,
    protocol: u.protocol,
    hostname: u.hostname,
    port: u.port
  });
}
```

Đây là cách thực hành rất tốt để phân biệt **scheme**, **host**, **port** trước khi suy luận về CORS và cookies.

## 21. API Java Spring: CORS cần cho đúng origin, không phải domain cha

Giả sử:

```text
Frontend: https://app.example.com
Backend:  https://api.example.com

Same-site: CÓ.
Same-origin: KHÔNG.
```

Nếu backend Spring Web MVC muốn cho frontend đọc JSON qua browser Fetch, có thể cấu hình origin cụ thể.

### Ví dụ endpoint công khai

```java
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import java.util.List;

@RestController
public class ProductController {

    @CrossOrigin(origins = "https://app.example.com")
    @GetMapping("/api/products")
    public List<String> products() {
        return List.of("Pen", "Notebook");
    }
}
```

Đây chỉ là **ví dụ Spring Web MVC** khi ứng dụng có dependencies/cấu hình phù hợp. Các security filters, reverse proxies và gateways có thể xử lý CORS trước controller, nên phải kiểm tra response thực tế.

**Không dùng `@CrossOrigin(origins = "https://example.com")` và kỳ vọng nó tự cấp phép cho `https://app.example.com`.** Origin khác nhau; phải khai báo chính xác origin frontend được phép.

### Với session cookie, chính sách phức tạp hơn

API có thể cần `Access-Control-Allow-Credentials: true` và ACAO origin cụ thể, đồng thời cấu hình cookie an toàn, CSRF protection và auth. **Không mở wildcard origins với credentials**, không tin mọi subdomain vì cùng registrable domain và không vô hiệu hóa bảo vệ CSRF để “hết lỗi CORS”.

## 22. Kiểm tra bằng `curl`, DevTools và log gateway

### Dùng curl mô phỏng request Origin

```bash
# Mô phỏng request cross-origin của frontend.
curl -i \
  -H 'Origin: https://app.example.com' \
  https://api.example.com/api/products

# Kiểm tra preflight khi dùng PUT với Authorization + JSON.
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.com/api/products/42
```

Curl giúp xem **HTTP status và CORS headers server phát**, nhưng **không tự thực thi SOP/CORS của browser**. Curl trả `200 OK` không chứng minh JavaScript của trang `app.example.com` sẽ đọc được body.

### Phân tích bằng DevTools

| Cần xem | Câu hỏi |
|---|---|
| **Page URL** | Scheme, host, port của trang thực sự chạy? |
| **Request URL** | URL đích sau resolve/redirect có same-origin? |
| **Request `Origin`** | Browser phát origin nào? |
| **`Sec-Fetch-Site`** | Browser xem request same-origin, same-site, cross-site hay none? |
| **Preflight `OPTIONS`** | Request chính có cần preflight, và preflight có qua không? |
| **Response ACAO/ACAC** | CORS có cho đúng origin và credentials mode? |
| **Cookie headers** | Cookie có đến request không? Phạm vi Domain/Path/SameSite/Secure thế nào? |
| **Response status/body** | Có `401`/`403`/`500` thật hay browser không cho script đọc? |
| **Redirects** | Có chuyển từ HTTPS sang HTTP hoặc sang host/cổng khác? |
| **Cache** | `Vary: Origin` và private/no-store có phù hợp dữ liệu user? |

### Một response có thể hợp lệ nhưng JavaScript không đọc được

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"accountBalance":125000}
```

Nếu server **không trả ACAO phù hợp**, browser có thể không cho script ở origin khác đọc body. **CORS failure không có nghĩa backend chưa xử lý request**. Với các thao tác `POST`/`PUT` có tác dụng phụ, cần idempotency/outcome checking để tránh retry mù quáng khi response bị che.

## 23. Các nhầm lẫn phổ biến

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Cùng domain cha là cùng origin.” | Host đầy đủ khác ⇒ cross-origin, dù registrable domain trùng. |
| “Same-origin chỉ cần hostname giống.” | Phải cùng cả **scheme, host, port**. |
| “Same-site cũng xét port như SOP.” | Schemeful site không dùng port như origin. |
| “HTTP và HTTPS cùng hostname là same-site.” | Không theo **schemeful same-site** hiện đại. |
| “`:443` và không ghi cổng HTTPS tạo origin khác.” | `443` là default port HTTPS, cùng origin. |
| “localhost các port khác nhau same-origin.” | Khác port ⇒ cross-origin, dù same-site. |
| “localhost và 127.0.0.1 là cùng origin.” | Khác host ⇒ khác origin, không coi cùng site. |
| “Chỉ lấy hai nhãn hostname cuối là eTLD+1.” | Sai với `co.uk`, `github.io` và nhiều public suffix. |
| “Mọi tên dưới github.io là same-site.” | `github.io` có ranh giới private PSL cho từng subdomain được cấp. |
| “Cùng tổ chức quản trị là browser tự tin cậy nhau.” | Quyền browser dựa trên tiêu chuẩn origin/site, không dựa sở hữu doanh nghiệp. |
| “Cùng site thì CORS tự động qua.” | CORS so sánh origin; same-site cross-origin vẫn cần cấu hình đúng. |
| “ACAO chỉ cần trả domain cha.” | ACAO phải khớp đúng origin khởi tạo, không phải một domain liên quan. |
| “`Origin` và `Host` đều là server đích.” | `Origin` nói nguồn khởi tạo; `Host` nói host đích HTTP/1.1. |
| “Cookie và localStorage đều chia sẻ theo Domain.” | Cookie Domain có thể rộng; `localStorage` chủ yếu theo origin. |
| “Cookie bị tách theo port y như SOP.” | Cookie Domain/Path không dùng port làm ranh giới như origin. |
| “`SameSite=Strict` đủ chống mọi CSRF từ subdomain.” | Subdomain khác origin có thể vẫn same-site; cần bảo vệ CSRF riêng. |
| “Fetch mặc định gửi cookie tới API same-site khác origin.” | Credentials mode mặc định `same-origin`; cần cấu hình phù hợp. |
| “`credentials: 'include'` luôn làm cookie được gửi.” | Cookie policy, expiry, Secure, SameSite và privacy controls vẫn quyết định. |
| “ACAO wildcard với ACAC true cho cookie là đủ.” | Wildcard không hợp lệ với credentialed Fetch. |
| “`Sec-Fetch-Site: same-site` nghĩa request chắc chắn an toàn.” | Same-site không tương đương trusted; header không phải auth. |
| “CORS là cơ chế chống CSRF.” | CORS chủ yếu điều khiển quyền đọc HTTP response; request có thể đã gửi. |
| “Redirect và reverse proxy đều giữ nguyên origin.” | Redirect có thể đổi URL browser; proxy giữ URL browser khi dùng same-origin path. |
| “`Origin: null` nghĩa là trusted local file.” | Có thể là opaque origin, không mặc định tin cậy. |
| “`document.domain` là cách hiện đại chia sẻ dữ liệu giữa subdomains.” | Cơ chế đã deprecated và không nới mọi kiểm tra Fetch/storage. |
| “CORS chỉ có ở HTTP/1.1.” | Ngữ nghĩa origin/CORS không đổi giữa HTTP/1.1, HTTP/2 và HTTP/3. |

## 24. Tình huống thực hành và đáp án

**Tình huống 1 — Hai đường dẫn.** `https://app.example.com/a` và `https://app.example.com/b?x=1` có same-origin không?

**Đáp án:** **Có.** Cùng scheme/host/port; path và query không thuộc origin.

**Tình huống 2 — Port mặc định.** `https://app.example.com` so với `https://app.example.com:443`?

**Đáp án:** **Same-origin**, vì `443` là default port HTTPS.

**Tình huống 3 — Port khác.** `https://app.example.com` và `https://app.example.com:8443`?

**Đáp án:** **Cross-origin nhưng same-site**, hostname đầy đủ vẫn giống.

**Tình huống 4 — Scheme khác.** `http://app.example.com` và `https://app.example.com`?

**Đáp án:** **Khác origin và khác schemeful site**, dù cùng hostname.

**Tình huống 5 — Hai subdomain.** `https://app.example.com` và `https://api.example.com`?

**Đáp án:** **Cross-origin, same-site**, cùng registrable domain `example.com`.

**Tình huống 6 — Apex và www.** `https://example.com` với `https://www.example.com`?

**Đáp án:** **Cross-origin nhưng same-site**, vì hostname khác, registrable domain giống.

**Tình huống 7 — Hai cổng localhost.** `http://localhost:5173` và `http://localhost:8080`?

**Đáp án:** **Cross-origin, same-site** theo scheme/host localhost; port khác.

**Tình huống 8 — Localhost so với loopback IP.** `http://localhost:8080` và `http://127.0.0.1:8080`?

**Đáp án:** **Khác origin và không coi là same-site**; host khác dù có thể tới cùng máy.

**Tình huống 9 — Public suffix nhiều cấp.** `https://a.example.co.uk` và `https://b.example.co.uk`?

**Đáp án:** **Same-site** theo registrable domain `example.co.uk`, nhưng **cross-origin** vì host khác. Không tính site từ hai nhãn cuối `co.uk`.

**Tình huống 10 — Hosting độc lập.** `https://alice.github.io` và `https://bob.github.io`?

**Đáp án:** **Cross-site** khi sử dụng private PSL với `github.io` là public suffix. Không coi hai chủ tài khoản độc lập là cùng site.

**Tình huống 11 — CORS giữa subdomains.** `https://app.example.com` fetch `https://api.example.com`. ACAO `https://example.com` có đủ không?

**Đáp án:** **Không.** ACAO cần cho phép origin thực tế `https://app.example.com`, không phải chỉ registrable domain.

**Tình huống 12 — Cookie host-only.** API ở `api.example.com` đặt cookie không có `Domain`. Cookie có tự áp dụng cho `app.example.com`?

**Đáp án:** **Không.** Host-only cookie chỉ áp dụng cho host đã thiết lập và các điều kiện cookie liên quan.

**Tình huống 13 — Cookie Domain.** API đặt `Domain=example.com`. Cookie có thể gửi tới cả `app` và `api` không?

**Đáp án:** **Có thể**, nếu domain attribute hợp lệ và các điều kiện Path/Secure/SameSite/credentials/browser policy đều cho phép. Không làm hai origin thành một.

**Tình huống 14 — Cookie và port.** Hai API cùng host nhưng cổng `443` và `8443`. Cookie có tự phân tách theo port giống localStorage không?

**Đáp án:** **Không** theo cùng cách. Cookie scope không phân vùng theo port như origin; phải xét host/domain/path và các policy khác.

**Tình huống 15 — Fetch same-site cross-origin.** Trang `app.example.com` gọi API `api.example.com` không đặt `credentials`. Cookie API có tự gửi chỉ vì same-site không?

**Đáp án:** **Không mặc định.** Fetch credentials mode mặc định `same-origin`; cross-origin request cần chính sách phù hợp nếu dùng cookie.

**Tình huống 16 — Credentialed CORS.** Fetch dùng `credentials: 'include'`, server trả ACAO `*` cùng ACAC `true`. JavaScript đọc được không?

**Đáp án:** **Không.** Với credentialed Fetch, ACAO wildcard không hợp lệ; cần origin cụ thể.

**Tình huống 17 — LocalStorage.** Script ở `https://api.example.com` muốn đọc localStorage của `https://app.example.com`. Same-site có giúp được không?

**Đáp án:** **Không.** Browser storage áp dụng ranh giới origin/storage key, không tự chia sẻ theo registrable domain.

**Tình huống 18 — CSRF giữa subdomain.** Một subdomain cùng site bị chiếm quyền. `SameSite=Strict` có chứng minh mọi request từ đó an toàn không?

**Đáp án:** **Không.** Same-site không đồng nghĩa same-origin hoặc trusted; cần chống CSRF và kiểm tra quyền.

**Tình huống 19 — Fetch Metadata.** Request có `Sec-Fetch-Site: same-site` nhưng `Origin` khác host đích. Có được bỏ CORS không?

**Đáp án:** **Không.** Browser vẫn kiểm tra CORS cho cross-origin Fetch khi áp dụng.

**Tình huống 20 — Reverse proxy.** Trang `http://localhost:5173` gọi `/api/products`, dev server proxy sang `:8080`. Browser đang gọi same-origin?

**Đáp án:** **Có**, nếu URL browser gửi thực sự là `http://localhost:5173/api/products` và server `:5173` proxy nội bộ.

**Tình huống 21 — Redirect.** Trang `:5173` nhận `302 Location: http://localhost:8080/api/products` rồi browser theo. Còn same-origin không?

**Đáp án:** **Không.** URL đích dùng port `8080` khác origin trang; redirect không phải proxy.

**Tình huống 22 — Opaque origin.** Hai sandboxed iframes đều có `Origin: null`. Chúng có cùng origin không?

**Đáp án:** **Không thể kết luận**; opaque origins riêng biệt có thể cùng serialize thành `null`.

**Tình huống 23 — Public API trả 200.** Server `api.example.com` trả `200` nhưng không có ACAO khi frontend `app.example.com` fetch. Browser có thể chặn đọc response không?

**Đáp án:** **Có.** Same-site không miễn CORS; status `200` của server không đảm bảo script được đọc body.

**Tình huống 24 — Host và Origin.** Request có `Host: api.example.com` và `Origin: https://app.example.com`. Trường nào là URL đích?

**Đáp án:** `Host` là host đích HTTP/1.1; `Origin` là origin khởi tạo, không phải đích.

## 25. Checklist quyết định đúng theo mục tiêu

Khi thấy hai URL “có vẻ cùng tên miền”, hãy kiểm tra theo thứ tự:

1. **Xác định hai URL đầy đủ.** Scheme, host, port, path và redirect cuối.
2. **So sánh same-origin.** Cùng scheme, host và port hiệu dụng sau chuẩn hóa?
3. **Nếu cần same-site, xác định registrable domain bằng PSL.** Không cắt hostname theo hai nhãn cuối.
4. **So sánh schemeful site.** Cùng scheme và cùng registrable domain/định danh host phù hợp?
5. **Nói rõ “cùng tên miền” nghĩa là gì.** Cùng hostname đầy đủ, domain đăng ký được hay DNS zone?
6. **Nếu muốn JavaScript đọc API**, kiểm tra SOP/CORS dựa trên origin, không dựa trên same-site.
7. **Nếu muốn gửi cookie**, kiểm tra `Domain`/host-only, Path, Secure, SameSite, credentials mode và privacy policies.
8. **Nếu muốn chia sẻ storage/DOM**, kiểm tra origin và các chính sách Web API; same-site không đủ.
9. **Nếu muốn chống CSRF**, không dựa chỉ vào SameSite hoặc ACAO; xét sibling subdomains và request có tác dụng phụ.
10. **Nếu dùng Fetch Metadata**, đọc `Sec-Fetch-Site` như tín hiệu quan hệ site, không phải chứng minh danh tính.
11. **Nếu có CDN/proxy/redirect**, xác định URL browser thực sự gọi, origin cuối, cookies và cache headers.
12. **Nếu có opaque origin/`Origin: null`**, không dùng so sánh chuỗi đơn giản để cấp quyền.
13. **Nếu lỗi chỉ xảy ra trên browser**, so sánh với `curl` và xem DevTools Network/Console; CORS khác lỗi HTTP/transport.
14. **Nếu triển khai API Java**, allowlist chính xác origin frontend, giữ nguyên auth/authorization/CSRF và xử lý CORS ở đúng gateway/security layer.

**Kết luận:** **Same-origin** là so sánh chặt **scheme + host + port**, dùng nhiều trong SOP và quyền đọc dữ liệu giữa các tài liệu. **Same-site** (theo mô hình schemeful) dùng **scheme + registrable domain**, không xét port và có thể bao gồm nhiều subdomain/cổng khác origin. **“Cùng tên miền”** chỉ có ý nghĩa khi xác định rõ đang nói về hostname đầy đủ, domain đăng ký hay vùng DNS. Chọn đúng khái niệm giúp tránh những lỗi phổ biến nhất: **cùng site nhưng vẫn bị CORS**, **cookie dùng chung nhưng storage không dùng chung**, hoặc **SameSite cookie không chặn được rủi ro từ subdomain không đáng tin cậy**.

### Tài liệu tham khảo

- [WHATWG HTML — Origin](https://html.spec.whatwg.org/multipage/browsers.html#origin): tuple origin, opaque origin và chính sách truy cập tài liệu.
- [WHATWG URL — Origin](https://url.spec.whatwg.org/#origin): URL parsing, normalization và serialized origin.
- [WHATWG Fetch — CORS Protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): kiểm tra `Origin`, ACAO, preflight và credentials.
- [RFC 6265bis — HTTP State Management Mechanism (IETF draft)](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/): cookie Domain, SameSite và các quy tắc cookie hiện đại; cần xem phiên bản draft/chuẩn hiện hành khi triển khai.
- [Public Suffix List](https://publicsuffix.org/): ranh giới public suffix, bao gồm các suffix nhiều nhãn và dịch vụ hosting.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): SOP, truy cập cross-origin DOM và các ngoại lệ.
- [MDN — SameSite cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): cookie scope, thuộc tính SameSite và thực hành an toàn.
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): response headers, credentials và gỡ lỗi.
- [MDN — Fetch metadata request headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Fetch_metadata_request_headers): `Sec-Fetch-Site` và các tín hiệu hỗ trợ kiểm soát request.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): URL target, request/response headers và semantics xuyên HTTP versions.
