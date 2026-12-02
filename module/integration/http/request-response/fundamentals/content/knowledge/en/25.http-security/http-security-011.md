# XSS, HttpOnly và giới hạn bảo vệ của từng cơ chế

## 1. Một cookie được bảo vệ không đồng nghĩa ứng dụng đã an toàn trước XSS

**Cross-Site Scripting (XSS)** xuất hiện khi dữ liệu không đáng tin được ứng dụng đưa vào vị trí khiến **trình duyệt diễn giải nó thành mã thực thi trong origin của ứng dụng**. Script không mong muốn khi đó có thể đọc dữ liệu trong trang, gọi API cùng origin, quan sát response và thực hiện thao tác với quyền mà phiên hiện tại được cấp.

`HttpOnly` là thuộc tính cookie hữu ích: nó ngăn JavaScript đọc trực tiếp cookie phiên qua `document.cookie` và các API đọc cookie trong trình duyệt. Nhưng browser vẫn **tự đính kèm cookie** khi gửi request thỏa chính sách cookie. Nếu XSS xảy ra, script bị chèn có thể gọi API cùng origin mà không cần biết giá trị cookie. Do đó:

> **HttpOnly giảm nguy cơ lộ trực tiếp session ID qua JavaScript; nó không ngăn XSS chạy và không ngăn script XSS dùng phiên đang hoạt động.**

Trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, vấn đề này gắn với hành trình HTTP request-response: URL, method, header và body đưa input đến ứng dụng; response có `Content-Type` và `Set-Cookie`; browser diễn giải body thành DOM; những request tiếp theo mang `Cookie` khi phù hợp.

Mục tiêu sau bài học:

- Phân biệt **reflected, stored và DOM-based XSS**.
- Nhận ra điểm dữ liệu biến thành cú pháp HTML/JavaScript và các DOM sink nguy hiểm.
- Giải thích chính xác `HttpOnly` bảo vệ gì và giới hạn ra sao với `Secure`, `SameSite`, `Domain`, `Path`.
- Phân biệt vai trò của output encoding, sanitizer, CSP, Trusted Types, CORS, SOP và CSRF token.
- Đọc request/response minh họa, thiết kế biện pháp phòng vệ và kiểm thử an toàn.

## 2. XSS hình thành ở đâu trong request-response?

Xét trang tìm kiếm:

```http
GET /search?q=network HTTP/1.1
Host: portal.example.test
Accept: text/html
```

Response có thể chứa từ khóa đã được render:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8

<!doctype html>
<html lang="vi">
<body>
  <h1>Kết quả tìm kiếm cho: network</h1>
</body>
</html>
```

Nếu ứng dụng ghép trực tiếp `q` không tin cậy vào HTML, browser có thể phân tích cú pháp HTML/thuộc tính/script nằm trong chuỗi đó. Khi mã lạ được chạy, browser thường coi nó có cùng origin với trang bị ảnh hưởng.

```text
Client gửi input không tin cậy
        |
        v
HTTP request: query, body, header
        |
        v
Server / database / API / frontend
        |
        v
Response HTML, JSON hoặc nội dung trong DOM
        |
        +---- Dữ liệu thành text thuần → an toàn tại ngữ cảnh đó
        |
        +---- Dữ liệu thành HTML/JS không kiểm soát
                       |
                       v
              Script chạy trong origin ứng dụng
                       |
                       v
              Đọc DOM, gọi API cùng origin,
              tương tác với phiên đăng nhập
```

Hai ranh giới phải phân biệt: **dữ liệu → mã thực thi** là nơi phát sinh XSS; **script → request có credential** là nơi HttpOnly và cookie policy tác động. Sửa sai ranh giới thứ hai không chữa được lỗi thứ nhất.

## 3. Ba dạng XSS và đường đi dữ liệu

### 3.1. Reflected XSS

Input của request được phản chiếu trực tiếp vào response hiện tại, chẳng hạn tham số tìm kiếm hoặc thông báo lỗi:

```text
GET /search?q=<input>
    → server tạo HTML từ q
    → browser render response
    → input trở thành markup/script nếu không xử lý đúng
```

Rủi ro phụ thuộc **ngữ cảnh render** và hành vi parser, không phải chỉ việc response có chứa chuỗi `q`.

### 3.2. Stored XSS

Input được lưu trong database, cache hoặc tài liệu rồi được hiển thị cho người khác. Điểm vào có thể là bình luận, tên người dùng, nội dung ticket, mô tả sản phẩm hoặc file import.

```text
POST /comments → lưu nội dung
       |
       v
GET /article/42 → lấy bình luận
       |
       v
Render bình luận → DOM/HTML sink nguy hiểm → XSS
```

Dữ liệu trong database không tự trở thành đáng tin. Dữ liệu có thể được tạo từ phiên bản ứng dụng cũ hoặc từ API/import khác, nên kiểm tra chỉ ở form nhập liệu không bảo đảm an toàn đầu ra.

### 3.3. DOM-based XSS

JavaScript của trang lấy dữ liệu từ `location.search`, `location.hash`, `postMessage`, `document.referrer` hoặc API rồi đưa vào **DOM sink** có thể parse HTML hoặc thực thi mã.

Ví dụ **không an toàn** khi `message` do caller điều khiển:

```js
const message = new URLSearchParams(location.search).get('message') ?? '';
document.querySelector('#message').innerHTML = message;
```

Phiên bản an toàn khi chỉ cần hiển thị text:

```js
const message = new URLSearchParams(location.search).get('message') ?? '';
document.querySelector('#message').textContent = message;
```

`textContent` tạo nội dung văn bản; các ký tự `<`, `>` không bị parse thành thẻ. Ngược lại, `innerHTML` coi chuỗi là HTML. Đó là khác biệt giữa **source** không tin cậy và **sink** có thể thực thi.

| Dạng | Source phổ biến | Nơi lỗi biểu hiện |
| --- | --- | --- |
| Reflected | Query/body/header hiện tại | Template trả HTML chứa input chưa escape |
| Stored | Database, cache, nội dung đã lưu | Template hoặc frontend hiển thị dữ liệu lưu sai ngữ cảnh |
| DOM-based | URL, DOM, message, API response | JavaScript chuyển input thành HTML hoặc code |

Một ứng dụng có thể vừa stored vừa DOM-based: API trả dữ liệu đã lưu dưới dạng JSON, frontend lại gán trường JSON vào `innerHTML`.

## 4. Không chỉ thẻ script: mỗi ngữ cảnh có cú pháp riêng

XSS không chỉ liên quan chuỗi `<script>`. Browser có nhiều vùng diễn giải mã hoặc markup:

- **HTML text:** dữ liệu giữa các phần tử cần HTML-escape.
- **HTML attribute:** ký tự nháy và cấu trúc thuộc tính có thể làm thay đổi DOM; tên thuộc tính sự kiện là bề mặt nguy hiểm.
- **JavaScript literal:** dữ liệu nhúng thẳng vào `<script>` có quy tắc escaping riêng.
- **URL:** `href`, `src`, `action` và điều hướng bằng JavaScript cần validate scheme, origin, destination.
- **CSS và các API DOM:** cần hiểu sink cụ thể, tránh đưa dữ liệu tùy ý tới API tạo mã hoặc markup.
- **Rich text/Markdown:** khi cho phép thẻ định dạng, cần sanitizer đáng tin sau chuyển đổi trước khi chèn HTML.

Ví dụ giữ input ở dạng text:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8

<p>Bạn đã nhập: &lt;strong&gt;Chào&lt;/strong&gt;</p>
```

Browser hiển thị `<strong>Chào</strong>` như văn bản. Cách encode phụ thuộc **vị trí chèn**: HTML text, attribute trong dấu nháy, URL component, JavaScript string và CSS không có một hàm escape chung an toàn cho mọi nơi.

## 5. `HttpOnly` được áp dụng như thế nào?

Server có thể đặt cookie phiên:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: private, no-store
```

Khi browser hỗ trợ đúng, JavaScript không thể đọc trực tiếp cookie `__Host-session` qua `document.cookie`. Nhưng browser vẫn có thể gửi:

```http
GET /api/me HTTP/1.1
Host: portal.example.test
Cookie: __Host-session=opaque-session-id
Accept: application/json
```

Header request `Cookie` **chỉ mang cặp tên/giá trị**, không gửi lại các thuộc tính `HttpOnly`, `Secure` hoặc `SameSite`. Server sử dụng session ID để xác định user, session và quyền.

Script hợp lệ cùng origin có thể gọi API:

```js
// Ví dụ cho hệ thống/lab do bạn sở hữu.
const response = await fetch('/api/me', {
  method: 'GET',
  credentials: 'same-origin'
});
if (response.ok) {
  const profile = await response.json();
  console.log(profile.displayName);
}
```

Mã trên không đọc session cookie. Browser có thể đính cookie khi gửi request; response từ API cùng origin thường có thể được script đọc theo quyền của trang. Nếu XSS đã khiến mã không mong muốn chạy trong origin đó, mã cũng có thể gọi API tương tự.

**Hai kết luận khác nhau:**

1. Script có lấy được **giá trị session ID thô**? `HttpOnly` ngăn việc đọc trực tiếp bằng JavaScript thông thường khi cookie không bị lộ qua đường khác.
2. Script có **thực hiện thao tác bằng phiên hiện tại**? Có thể. Nó hoạt động trong origin và có thể dùng API/DOM mà ứng dụng đang cung cấp.

Vì vậy không được đồng nhất kết quả "`document.cookie` không chứa session" với "ứng dụng đã chống được XSS".

## 6. HttpOnly, Secure, SameSite: mỗi thuộc tính bảo vệ một điều khác nhau

| Thuộc tính | Bảo vệ chính | Giới hạn với XSS |
| --- | --- | --- |
| `HttpOnly` | Ngăn JavaScript đọc cookie qua API cookie. | Không cấm script bị chèn chạy, không ngăn request có phiên. |
| `Secure` | Hạn chế gửi cookie qua kênh không an toàn, thường yêu cầu HTTPS. | Không ngăn XSS trên trang HTTPS. |
| `SameSite=Strict` | Hạn chế cookie trên request cross-site. | Script XSS đã chạy cùng origin vẫn có thể gọi API cùng site. |
| `SameSite=Lax` | Hạn chế một số request cross-site, hỗ trợ điều hướng top-level an toàn. | Không ngăn XSS; GET thay đổi trạng thái có thể có rủi ro CSRF. |
| `SameSite=None; Secure` | Cho phép cookie trong ngữ cảnh cross-site khi browser cho phép. | Tăng nhu cầu chống CSRF; không ngăn XSS. |
| Host-only, không có `Domain` | Cookie chỉ thuộc hostname cụ thể. | Script tại chính hostname vẫn có thể dùng phiên. |
| `Path` | Hạn chế path request nhận cookie. | Không phải ranh giới cô lập JavaScript trong cùng origin. |
| `__Host-` prefix | Yêu cầu `Secure`, `Path=/`, không `Domain` ở browser hỗ trợ. | Không tự yêu cầu `HttpOnly` hoặc chống XSS. |

`SameSite` thường dựa trên **scheme + registrable domain** (site), còn same-origin dựa trên **scheme + host + port**. Hai subdomain có thể same-site nhưng cross-origin. XSS chạy trong chính origin ứng dụng không bị SameSite phân loại thành nguồn bên ngoài chỉ vì script đó do kẻ tấn công đưa vào.

HttpOnly vẫn rất đáng dùng: nó giảm bề mặt trích xuất **cookie thô** để tái sử dụng ở nơi khác. Nhưng **giảm một cách đánh cắp session** không tương đương với chống tất cả hành vi lạm dụng phiên.

## 7. XSS, CSRF, Same-Origin Policy và CORS khác nhau ra sao?

- **XSS:** Dữ liệu không tin cậy trở thành script thực thi trong origin ứng dụng.
- **CSRF:** Một trang hoặc nguồn khác khiến browser gửi request có credential được tự gắn mà user không chủ ý.
- **Same-Origin Policy (SOP):** Hạn chế script của origin A đọc tài nguyên thuộc origin B.
- **CORS:** Server định nghĩa khi nào script từ origin khác được phép đọc response và dùng một số loại request cross-origin.

XSS đã chạy trong `https://portal.example.test` sẽ được browser xem là script của origin portal. Vì vậy SOP không phân biệt được nó là script bị chèn; CORS không bảo vệ API cùng origin khỏi mã này.

CSRF token có tác dụng ngăn request giả mạo ngoài ý định, nhưng script XSS trong origin hợp lệ thường có thể đọc token được hiển thị trong DOM/form hoặc gọi API lấy token cùng origin. Do đó **CSRF token không thay thế chống XSS**. Ngược lại, `HttpOnly` không tự ngăn CSRF vì browser vẫn có thể gửi cookie theo chính sách SameSite.

| Biện pháp | Có ngăn script bị chèn chạy không? | Có ngăn đọc trực tiếp cookie HttpOnly không? | Có ngăn XSS gọi API cùng origin không? |
| --- | --- | --- | --- |
| HttpOnly | Không | Có, qua API cookie thường dùng | Không |
| SameSite | Không | Không phải mục tiêu | Thường không |
| SOP/CORS | Không nếu script chạy trong origin bị ảnh hưởng | Không phải mục tiêu | Không, với API cùng origin |
| CSRF token | Không | Không phải mục tiêu | Không bảo đảm khi XSS đọc token cùng origin |
| Output encoding đúng ngữ cảnh | Chặn đường chèn script ở vị trí đã bảo vệ | Không liên quan trực tiếp | Gián tiếp nhờ ngăn XSS |
| Sanitizer cho rich HTML | Có thể chặn markup nguy hiểm tại điểm render | Không liên quan trực tiếp | Gián tiếp |
| CSP chặt | Hạn chế nhiều dạng thực thi mã trái phép | Không thay thế HttpOnly | Giảm một số tác động nhưng không bảo đảm tuyệt đối |

Một XSS còn có thể làm lộ dữ liệu qua việc browser gửi request ra ngoài origin; CORS hạn chế **đọc response** của cross-origin request, không phải lúc nào cũng chặn việc **phát request**. Kiểm soát egress qua CSP có thể hạn chế một số kênh nhưng không thay thế ngăn thực thi script.

## 8. Token trong cookie hay localStorage?

Một ứng dụng SPA có thể lưu access token ở `localStorage`, `sessionStorage`, biến JavaScript hoặc dùng session cookie `HttpOnly`. Mỗi cách có mô hình rủi ro khác nhau:

| Lựa chọn | Điểm có lợi | Giới hạn khi đã có XSS |
| --- | --- | --- |
| Cookie `HttpOnly` | JS không đọc trực tiếp session ID; browser quản lý scope. | Script vẫn có thể gọi API bằng phiên; cần chống CSRF phù hợp. |
| `localStorage` | Dễ sử dụng, lưu qua nhiều lần mở trang. | Script cùng origin có thể đọc token được lưu. |
| `sessionStorage` | Thường có vòng đời theo tab. | Script cùng origin trong tab vẫn có thể đọc. |
| Biến/bộ nhớ JS | Không tự lưu lâu dài. | Script có thể gọi code, quan sát request hoặc truy cập dữ liệu được phơi trong runtime. |
| Backend-for-Frontend (BFF) giữ token phía server | Giảm việc đưa access token trực tiếp vào frontend. | Script XSS vẫn có thể lạm dụng các API BFF mà browser được gọi. |

Không có một cơ chế lưu trữ token nào tự động làm XSS vô hại. Quyết định cần xét vòng đời token, quyền API, nhu cầu OAuth/OIDC, CSRF, XSS và kiến trúc frontend/backend.

## 9. Phòng vệ gốc: output encoding theo ngữ cảnh

Khi ứng dụng chỉ cần hiển thị input dưới dạng **text**, hãy encode/escape ký tự có ý nghĩa cú pháp theo **ngữ cảnh đầu ra**.

Ví dụ Java dùng **OWASP Java Encoder** (cần khai báo dependency thư viện):

```java
import org.owasp.encoder.Encode;

String input = request.getParameter("q");
String safeHtmlText = Encode.forHtml(input == null ? "" : input);

response.setContentType("text/html; charset=UTF-8");
response.getWriter().write("<p>Kết quả cho: " + safeHtmlText + "</p>");
```

`Encode.forHtml` phù hợp khi đưa dữ liệu vào **HTML text context**. Nếu chèn vào attribute, URL hoặc JavaScript, cần encoder phù hợp vị trí đó. Đừng dùng một chuỗi HTML-escaped trong JavaScript literal rồi coi là an toàn cho mọi trường hợp.

Template engine có cơ chế auto-escape thường bảo vệ nhiều vị trí phổ biến, nhưng các API như **raw HTML, unescaped output** hoặc các thao tác DOM sau render có thể phá vỡ bảo vệ. Với Thymeleaf, `th:text` thường hiển thị text đã escape; cần thận trọng khi dùng `th:utext`.

### JavaScript: dùng DOM API không parse HTML

```js
const name = new URLSearchParams(location.search).get('name') ?? '';
const element = document.querySelector('#displayName');

element.textContent = name;
```

Tránh `innerHTML`, `outerHTML`, `insertAdjacentHTML` và `document.write` với input chưa được bảo vệ. Tránh các API thực thi chuỗi mã như `eval` và `new Function`.

**Lưu ý:** `setAttribute` không làm mọi thuộc tính an toàn. Tên thuộc tính có thể là handler sự kiện; giá trị `href`/`src` có thể mang URL không mong muốn. Cần kiểm soát cả tên thuộc tính, scheme, host hoặc loại URL.

### Input validation không thay thế output encoding

Validate kiểu dữ liệu, độ dài, schema và ý nghĩa nghiệp vụ là cần thiết. Nhưng một tên hợp lệ vẫn có thể chứa ký tự `<` hoặc dấu nháy. Blacklist vài ký tự làm giảm chất lượng dữ liệu mà không bảo đảm an toàn. Nguyên tắc:

> **Validate input theo nghiệp vụ; encode hoặc sanitize tại điểm dữ liệu được render, theo đúng ngữ cảnh parser.**

## 10. Rich text/Markdown cần sanitizer đúng cách

Nếu chức năng hỗ trợ chữ đậm, nghiêng, liên kết hoặc danh sách, không thể HTML-escape mọi nội dung mà vẫn giữ định dạng. Khi đó dùng **HTML sanitizer có thư viện bảo trì**, với danh sách thẻ và thuộc tính được phép.

Sanitizer cần xem xét:

- Tag và thuộc tính cho phép; loại bỏ event handler.
- Scheme hợp lệ cho link và tài nguyên (`https`, đường dẫn tương đối phù hợp).
- Markup SVG/MathML, iframe, style hoặc cấu trúc đặc biệt theo nhu cầu thực tế.
- Dữ liệu sau khi Markdown converter hoặc rich-text editor chuyển thành HTML.
- Khác biệt giữa parser sanitizer và parser browser; cập nhật thư viện khi có bản vá.

Không tự triển khai sanitizer bằng regex kiểu "xóa thẻ script" vì có nhiều cách viết, parser khác nhau và bối cảnh thực thi không nằm trong đúng một thẻ script.

**Quy tắc với DOM:** nội dung đã sanitize chỉ an toàn trong những ngữ cảnh và chính sách đã áp dụng. Nếu frontend nối thêm dữ liệu không tin cậy vào `innerHTML` sau bước sanitize, vẫn có nguy cơ XSS mới.

## 11. Response Content-Type, JSON và MIME sniffing

HTTP response có `Content-Type` để client biết cách xử lý body:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=UTF-8
X-Content-Type-Options: nosniff

{"displayName":"<strong>Lan</strong>"}
```

Trong JSON, chuỗi `"<strong>Lan</strong>"` là **dữ liệu**, chưa phải HTML. Tuy nhiên frontend có thể làm nó trở thành markup:

```js
const response = await fetch('/api/me');
const profile = await response.json();

// Không an toàn nếu displayName là dữ liệu không tin cậy:
document.querySelector('#displayName').innerHTML = profile.displayName;
```

Cách phù hợp khi chỉ hiển thị tên:

```js
const response = await fetch('/api/me');
const profile = await response.json();

document.querySelector('#displayName').textContent = profile.displayName;
```

`X-Content-Type-Options: nosniff` giúp hạn chế một số kiểu MIME sniffing, đặc biệt với script/style và một số tài nguyên cross-origin, nhưng **không sửa HTML chưa escape** nếu server vẫn trả `text/html`. Bảo vệ ở tầng Content-Type là hữu ích, chưa thay thế kiểm soát DOM sink.

### Cache cũng cần được xem xét

Nếu HTML cá nhân hóa hoặc token render trong trang bị cache cho người dùng khác, có thể phát sinh rò rỉ dữ liệu độc lập với XSS. Response nhạy cảm thường nên có chính sách cache như `Cache-Control: private, no-store` tùy thiết kế. Không coi header cache là bộ lọc XSS.

## 12. Content Security Policy (CSP): giảm khả năng thực thi mã trái phép

**CSP** giúp browser hạn chế nguồn script/style, khả năng tải tài nguyên, form action và một số hành vi khác. Với XSS, CSP chặt có thể hạn chế nhiều kiểu thực thi script bị chèn, nhưng phải kết hợp với xử lý dữ liệu đúng ở gốc.

Ví dụ minh họa về CSP dựa trên nonce:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Content-Security-Policy: script-src 'nonce-RANDOM_VALUE_PER_RESPONSE' 'strict-dynamic'; object-src 'none'; base-uri 'none'; form-action 'self'
```

Script được phép có nonce tương ứng:

```html
<script nonce="RANDOM_VALUE_PER_RESPONSE" src="/assets/app.js"></script>
```

**Trong production**, nonce phải được tạo bằng nguồn ngẫu nhiên đủ mạnh cho **từng response**, được gắn nhất quán vào CSP và script hợp lệ, không dùng giá trị tĩnh trong ví dụ.

Các giới hạn cần nhớ:

- `script-src` với nonce/hash phù hợp có thể hạn chế inline script không được cấp quyền.
- `'strict-dynamic'` thay đổi cơ chế tin cậy script được tải bởi script có nonce/hash trong browser hỗ trợ; cần review thư viện và đường nạp script.
- `object-src 'none'`, `base-uri 'none'` giảm bề mặt khác.
- `connect-src` hạn chế một số kênh Fetch/XHR/WebSocket/EventSource, nhưng không bao quát mọi hành vi gửi request.
- `'unsafe-inline'`, nguồn script quá rộng hoặc code hợp pháp bị lạm dụng có thể làm giảm hiệu quả.
- `Content-Security-Policy-Report-Only` chỉ **báo cáo** vi phạm; nó **không chặn**.
- Chính sách có thể khác theo browser; cần triển khai và kiểm thử có kiểm soát.

CSP là **defense in depth**. Không được giữ lại `innerHTML` nguy hiểm chỉ vì một CSP đang chặn được payload trong một lần kiểm thử.

### Trusted Types

Browser hỗ trợ **Trusted Types** và CSP directive `require-trusted-types-for 'script'` có thể buộc một số DOM sink chỉ nhận giá trị thuộc kiểu được kiểm soát, giúp tập trung việc sanitize markup. Trusted Types không thay thế sanitizer và không có hỗ trợ đồng đều ở mọi browser; phải có phương án an toàn cho browser mục tiêu không hỗ trợ.

## 13. Những biện pháp nào thường bị đánh giá quá cao?

| Biện pháp | Hữu ích khi nào? | Giới hạn |
| --- | --- | --- |
| WAF | Chặn một số request có mẫu tấn công phổ biến, bổ sung giám sát. | Có thể bỏ sót input từ database, DOM-only path hoặc khác biệt parser. |
| Blacklist `<script>` | Nhận diện vài mẫu hiển nhiên. | Không bao quát mọi ngữ cảnh HTML/JS/CSS/URL và DOM sink. |
| Input validation | Giữ dữ liệu đúng kiểu/schema và giảm lỗi. | Không tự đảm bảo dữ liệu được render đúng ngữ cảnh. |
| HttpOnly | Bảo vệ session cookie khỏi việc đọc trực tiếp bằng JS. | Không ngăn script XSS gọi API. |
| SameSite | Giảm một số dạng CSRF từ site khác. | Không chống script đã chạy cùng origin. |
| CORS | Quy định khả năng đọc dữ liệu cross-origin. | Không ngăn mã cùng origin bị chèn đọc API. |
| CSRF token | Giảm request state-changing ngoài ý định. | Script XSS cùng origin thường có thể truy cập token. |
| CSP | Giới hạn nhiều kiểu thực thi và một số kênh dữ liệu. | Không thay thế sửa DOM/template sink. |
| Framework auto-escape | Bảo vệ vị trí render thông thường. | Raw HTML/escape hatch và thao tác DOM sau render có thể làm mất bảo vệ. |

Nên phân loại cơ chế theo **rủi ro cụ thể** nó giải quyết, không đếm số lớp phòng vệ để kết luận hệ thống không có XSS.

## 14. Ví dụ hoàn chỉnh: một trang hồ sơ có cookie HttpOnly

### 14.1. Server đặt session cookie

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: private, no-store
```

Browser lưu cookie và không cho JavaScript đọc giá trị này qua `document.cookie`.

### 14.2. Frontend gọi API cùng origin

```http
GET /api/me HTTP/1.1
Host: portal.example.test
Cookie: __Host-session=opaque-session-id
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=UTF-8
Cache-Control: private, no-store

{"displayName":"<strong>Lan</strong>"}
```

`displayName` ở đây là **chuỗi JSON**. Nếu frontend gán vào `innerHTML`, nó chuyển thành markup trong DOM. Nếu dùng `textContent`, nó vẫn là dữ liệu hiển thị như text.

### 14.3. Vì sao HttpOnly chưa xử lý hết vấn đề?

Script đã chạy trong origin portal có thể gọi `/api/me` với phiên hiện tại, đọc kết quả trả về theo quyền của origin, hoặc gọi các API khác mà user được phép dùng. Nó không cần session ID thô. Cách khắc phục là **ngăn dữ liệu không tin cậy thành script**, giới hạn quyền và dữ liệu API, dùng CSP/Trusted Types hỗ trợ và bảo vệ session cookie đúng chuẩn.

Không được mô tả kết quả "script gọi được `/api/me`" thành "đã lấy được cookie". Hai loại bằng chứng khác nhau.

## 15. Kiểm thử hồi quy trong môi trường cô lập

Chỉ thử nghiệm với website, tài khoản và dữ liệu được phép. Nên dùng dữ liệu giả và quan sát cả server log, DOM cùng network của browser.

| Ca | Đường dữ liệu hoặc hành vi | Kết quả mong đợi |
| --- | --- | --- |
| HTML text | Tên chứa `<`, `>`, `&`, dấu nháy | Hiển thị như text; không tạo element lạ |
| HTML attribute | Dữ liệu đưa vào `title`/`data-*` | Encode đúng ngữ cảnh, không thoát giá trị |
| URL attribute | Link do người dùng cung cấp | Chặn scheme/đích không phù hợp |
| JavaScript string | Dữ liệu cần hiển thị trong ứng dụng | Không nhúng trực tiếp vào mã; dùng kênh dữ liệu và API an toàn |
| Query → DOM | `location.search` hiển thị vào một phần tử | Dùng `textContent`; không thực thi markup |
| Stored comment | Nội dung lưu rồi xem ở nhiều trang | Mọi điểm render đều được bảo vệ |
| Markdown/rich HTML | Converter xuất HTML | Chỉ markup thuộc allowlist tồn tại |
| JSON → DOM | API trả chuỗi trông như HTML | Frontend không parse thành HTML ngoài ý định |
| Session HttpOnly | Browser nhận `Set-Cookie` | `document.cookie` không đọc được cookie phiên |
| Cookie scope | `Secure`, `SameSite`, host-only | Browser gửi/không gửi đúng chính sách |
| API cùng origin | Script test gọi API khi có phiên | Hiểu rõ HttpOnly không cấm request cùng origin; authorization vẫn có hiệu lực |
| CSP enforce | Thử script không có nonce trong lab | Browser chặn theo chính sách được áp dụng |
| CSP report-only | Chỉ bật báo cáo | Có báo cáo nhưng không coi là chặn |
| Browser hỗ trợ | Kiểm tra các browser mục tiêu | Hành vi cookie/CSP/Trusted Types phù hợp sản phẩm |
| Cache trang cá nhân hóa | Response chứa dữ liệu phiên | Không phục vụ nhầm thông tin cho user khác |

Sau test, phải xác minh **DOM thực tế**, khả năng thực thi script, các HTTP request phát sinh, response API và việc cookie được gửi. Chỉ thấy cookie không lộ trong `document.cookie` chưa chứng minh ứng dụng an toàn trước XSS.

## 16. Chẩn đoán qua HTTP log và browser

Access log cho thấy request và response ở backend, nhưng **DOM-based XSS** có thể chỉ phát sinh sau khi frontend đọc URL hoặc JSON. Cần kết hợp browser devtools, kiểm thử client, cấu hình CSP và quan sát server.

Ví dụ log tổng hợp (các trường `render_context`, `frontend_sink` là instrumentation minh họa, không phải log tự có của HTTP server):

```text
trace=search-17 route=/search method=GET
response_type=text/html render_context=HTML_TEXT
encoding=APPLIED status=200

trace=profile-28 route=/api/me method=GET
auth=session response_type=application/json status=200
frontend_sink=textContent result=SAFE_RENDER

trace=csp-31 page=/settings
csp_mode=ENFORCE directive=script-src
event=VIOLATION resource=inline-script
```

Những hiểu lầm cần tránh:

- `200 OK` không chứng minh HTML trả về an toàn.
- `Content-Type: application/json` không bảo đảm frontend không dùng `innerHTML`.
- `403` từ WAF không chứng minh mọi nguồn XSS đều bị chặn.
- Không thấy session cookie trong `document.cookie` không đồng nghĩa script lạ không chạy.
- Không có CSP violation không chứng minh ứng dụng miễn nhiễm XSS.

Log không được ghi giá trị session ID, bearer token, body nhạy cảm, dữ liệu cá nhân hoặc URL chứa secret. Nếu ghi sự kiện CSP, cần tránh thu thập nguyên nội dung dễ lộ dữ liệu, đồng thời giới hạn khối lượng báo cáo.

## 17. Câu hỏi tình huống

### A. HttpOnly đã bật, vậy XSS còn nghiêm trọng không?

Ứng dụng đặt `HttpOnly` cho session cookie, nhưng query được đưa vào `innerHTML`.

**Đáp án:** Vẫn có nguy cơ nghiêm trọng. HttpOnly bảo vệ việc đọc trực tiếp cookie, nhưng không ngăn script trong origin thực hiện request bằng phiên hoặc đọc DOM/response. Phải sửa HTML sink và dùng các lớp bổ sung.

### B. API chỉ trả JSON, có XSS không?

API trả chuỗi `{"bio":"<em>Xin chào</em>"}`. SPA gán `bio` vào `innerHTML`.

**Đáp án:** Có thể. JSON an toàn ở trạng thái dữ liệu; frontend đã đưa nó vào HTML parser. Khi chỉ cần text, dùng `textContent`; khi cần rich HTML, sanitize đúng chính sách.

### C. Bật CSP Report-Only có chặn payload không?

Browser ghi báo cáo vi phạm nhưng vẫn thực thi mã.

**Đáp án:** Đó là hành vi của Report-Only. Cần chuyển chính sách đã kiểm thử sang **enforce**, đồng thời sửa lỗi render.

### D. Cookie SameSite=Strict có ngăn XSS không?

Script lạ đã chạy tại `https://portal.example.test`; session cookie là `SameSite=Strict`.

**Đáp án:** Không. SameSite chủ yếu kiểm soát cookie theo ngữ cảnh site; script trong origin portal vẫn có thể gọi API cùng origin. Cần ngăn script không tin cậy chạy.

### E. Chặn ký tự `<` có đủ chống XSS?

Ứng dụng chặn dấu `<` nhưng chèn input vào một HTML attribute chưa đặt trong dấu nháy.

**Đáp án:** Không. Cần quote giá trị, encode theo attribute context, và kiểm soát tên thuộc tính/URL. Blacklist ký tự đơn lẻ không thay thế output encoding.

### F. Tester nói đã "đánh cắp cookie" vì gọi được `/api/me`

`document.cookie` không chứa session ID, nhưng script chạy cùng origin đọc được response từ API.

**Đáp án:** Bằng chứng cho thấy **sử dụng quyền phiên và đọc dữ liệu qua API**, chưa chứng minh lấy được session cookie thô. Mô tả tác động đúng sẽ giúp ưu tiên biện pháp khắc phục.

### G. Sanitizer chạy ở backend, frontend vẫn nối chuỗi vào HTML

Backend sanitize rich text, frontend nối thêm một giá trị từ URL vào `innerHTML` sau đó.

**Đáp án:** Vẫn có thể XSS. Sanitizer chỉ bảo vệ phần dữ liệu mà nó đã xử lý đúng cách. Đường dữ liệu mới cần được kiểm soát tại sink.

## 18. Checklist áp dụng

1. Vẽ đường đi của input từ URL, body, header, database, API đến template, DOM và script.
2. Xác định ngữ cảnh output và dùng encoder/sanitizer phù hợp ở **mọi điểm render**.
3. Ưu tiên auto-escape của framework, `textContent` và DOM API tạo node an toàn.
4. Chỉ dùng raw HTML khi nghiệp vụ cần và có sanitizer đáng tin.
5. Không đưa dữ liệu chưa tin cậy vào `eval`, `new Function`, event handler hoặc URL scheme nguy hiểm.
6. Đặt session cookie với `Secure`, `HttpOnly`, `SameSite` và scope tối thiểu; quản lý session rotation.
7. Xem xét rủi ro khi access token nằm trong `localStorage`/`sessionStorage`, không giả định HttpOnly chữa XSS.
8. Áp dụng CSP nonce/hash phù hợp, kiểm thử hiệu lực và cân nhắc Trusted Types khi môi trường hỗ trợ.
9. Kiểm tra authorization ở backend cho mọi API, vì script cùng origin có thể gọi API với phiên hợp lệ.
10. Viết test reflected/stored/DOM XSS, JSON-to-DOM, cookie flags, CSP và rich text.
11. Ghi log quyết định bảo mật nhưng không lưu session cookie, token hay input nhạy cảm.
12. Báo cáo rõ **script execution**, **đọc dữ liệu**, **sử dụng phiên** và **lấy session ID thô** là những kết quả khác nhau.

## 19. Ghi nhớ và tài liệu tham khảo

`Set-Cookie` giúp server thiết lập phiên; browser tự gửi `Cookie` khi request phù hợp. `HttpOnly` làm session cookie khó bị đọc trực tiếp qua JavaScript, nhưng **XSS là vấn đề mã không đáng tin chạy trong origin của ứng dụng**. Khi điều đó xảy ra, script có thể dùng những API và dữ liệu vốn dành cho trang hợp lệ.

Phòng vệ cốt lõi là **giữ dữ liệu ở đúng ngữ cảnh khi render**: output encoding, DOM API an toàn, sanitizer cho rich text. Kết hợp cookie flags, CSP, Trusted Types, session management, authorization và kiểm thử hồi quy để giảm tác động nếu một lớp thất bại.

Tài liệu nền:

- **OWASP Cross Site Scripting Prevention Cheat Sheet:** output encoding theo ngữ cảnh, DOM sink và cơ chế phòng vệ.
- **OWASP DOM based XSS Prevention Cheat Sheet:** nguồn dữ liệu DOM và cách xử lý sink nguy hiểm.
- **OWASP HTML Sanitization Cheat Sheet:** sanitizer có thư viện và chính sách markup.
- **OWASP Session Management Cheat Sheet:** HttpOnly, Secure, SameSite và vòng đời session.
- **MDN — Set-Cookie, Content Security Policy, Trusted Types và Same-Origin Policy:** hành vi browser và giới hạn từng cơ chế.
- **RFC 6265 và bản cập nhật RFC6265bis** cùng **RFC 9110:** cookie và ngữ nghĩa HTTP request-response.

**Câu hỏi chốt bài:** Nếu `document.cookie` không đọc được session ID, đã loại bỏ mọi tác động XSS chưa? **Chưa.** Bạn mới chặn được một con đường đọc cookie thô; cần ngăn script bị chèn thực thi và hạn chế những gì phiên cho phép.
