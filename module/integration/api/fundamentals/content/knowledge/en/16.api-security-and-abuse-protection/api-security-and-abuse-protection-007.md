# CSRF trong API dùng cookie và các giả định về trình duyệt

> **Chương:** Bảo vệ API trước đầu vào và lưu lượng không tin cậy  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Một người dùng đã đăng nhập vào trang quản trị đơn hàng tại `https://app.shop.example`. Trình duyệt đang giữ session cookie của `https://api.shop.example`. Người dùng mở một website không đáng tin cậy trong tab khác. Website ấy có thể khiến trình duyệt gửi một yêu cầu HTTP tới Shipping API. **Nếu trình duyệt tự đính kèm cookie phiên và API chỉ dựa vào cookie để xác thực, thao tác có thể được thực hiện với quyền của người dùng dù người dùng không hề chủ động yêu cầu thao tác đó.**

Đó là bản chất của **Cross-Site Request Forgery (CSRF)**: lạm dụng việc trình duyệt tự gửi chứng cứ xác thực (*ambient credentials*) đến một dịch vụ để buộc dịch vụ thực hiện hành động ngoài ý muốn của chủ tài khoản. Đối với API tích hợp, lỗi này thường xuất hiện khi ứng dụng dùng **cookie phiên**, cookie chứa token, hoặc mô hình **Backend for Frontend (BFF)**, nhưng lại giả định rằng “API trả JSON” hoặc “đã cấu hình CORS” là đủ ngăn CSRF.

Bài học thuộc `INTEGRATION_API_FUNDAMENTALS`: thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, HTTP, dữ liệu trao đổi tới lỗi, phiên bản, độ tin cậy, bảo mật và hiệu năng. Với CSRF, hợp đồng phải nói rõ **cơ chế xác thực nào tự đi kèm request, origin nào được phép khởi tạo thao tác, cách chứng minh ý định của client hợp lệ, và cách từ chối request không có bằng chứng thích hợp**.

Sau bài này, bạn có thể:

1. Giải thích mô hình tấn công CSRF và điều kiện **trình duyệt tự đính kèm thông tin xác thực**.
2. Phân biệt **origin**, **site**, **same-origin**, **same-site** và **cross-site**; hiểu vì sao CORS và SameSite giải quyết những bài toán khác nhau.
3. Phân tích tác động của cookie `SameSite=Strict/Lax/None`, `Secure`, `HttpOnly`, `Domain`, `Path` và prefix `__Host-`.
4. Thiết kế bảo vệ CSRF theo nhiều lớp: **CSRF token**, kiểm tra `Origin`/`Referer`, **Fetch Metadata**, giới hạn content type và cấu hình CORS chính xác.
5. Phân biệt API dùng **session cookie**, API dùng **Bearer token trong Authorization**, các luồng **login/OAuth** và endpoint **refresh/logout**.
6. Xác định hành vi an toàn cho `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, các request HTML form và các request JSON có preflight.
7. Thiết kế error contract, log, giám sát và kiểm thử, không tiết lộ token hoặc vô tình gây tác dụng phụ trước khi kiểm tra CSRF.

## 1. CSRF là lỗi **nguồn khởi tạo yêu cầu**, không phải lỗi mật khẩu

Giả sử một API có thao tác đổi địa chỉ giao hàng:

```http
POST /v1/orders/ord_8245/shipping-address HTTP/1.1
Host: api.shop.example
Cookie: session=SESSION_SECRET_REDACTED
Content-Type: application/x-www-form-urlencoded

addressId=addr_new
```

Trong luồng hợp lệ, người dùng bấm nút cập nhật địa chỉ tại ứng dụng của mình. Nhưng một trang do kẻ tấn công kiểm soát cũng có thể tạo **form HTML** hướng tới endpoint này. Nếu trình duyệt gửi cookie phiên theo chính sách hiện hành và server không phân biệt nguồn khởi tạo, request giả mạo có thể được xử lý dưới danh tính người dùng.

Trong kịch bản cổ điển, kẻ tấn công **không nhất thiết đọc được cookie** và cũng **không cần xem được response**. Họ chỉ cần làm cho một request thay đổi trạng thái được gửi tới API cùng credential do trình duyệt gắn tự động.

**Mấu chốt:** việc API xác nhận “cookie hợp lệ, user đã đăng nhập” trả lời câu hỏi **ai có phiên**, chứ chưa trả lời được **người dùng có thực sự chủ động yêu cầu thay đổi này qua giao diện đáng tin hay không**.

### 1.1. Những điều kiện cần xem xét

| Điều kiện | Câu hỏi cần đặt ra |
| --- | --- |
| Có thể gửi request từ một trang khác? | HTML form, navigation, image hoặc script có thể khởi tạo loại request nào tới endpoint? |
| Trình duyệt có tự gắn credential? | Cookie có được gửi theo Domain/Path/Secure/SameSite? Có credential tự động khác không? |
| Endpoint có tác dụng phụ? | Request có tạo, sửa, xóa, thanh toán, gửi email hoặc đổi session không? |
| Server có xác minh nguồn/ý định? | Có CSRF token, Origin check hoặc biện pháp tương đương được thực thi đúng không? |
| Có đường đi vòng qua biện pháp? | Endpoint chấp nhận form content type, GET có side effect, CORS mở rộng, subdomain cùng site? |
| Kết quả thành công có cần đọc response? | Nhiều hành vi gây hại hoàn thành trước khi trang tấn công biết kết quả. |

Một request bất kỳ không tự là CSRF: cần có ranh giới tin cậy và thao tác bị lợi dụng. Tuy nhiên, **không được loại trừ CSRF chỉ vì API là REST hay chỉ trả JSON**.

### 1.2. Ví dụ trình duyệt gửi request từ form

Đây là ví dụ minh họa **cơ chế nguy cơ**, không phải hướng dẫn triển khai tính năng:

```html
<!-- Trang không đáng tin: trình duyệt có thể gửi một form cross-origin. -->
<form action="https://api.shop.example/v1/orders/ord_8245/shipping-address"
      method="POST">
  <input type="hidden" name="addressId" value="addr_new">
</form>
```

Việc form **có thể được gửi** không bảo đảm cookie **luôn** được gửi: điều đó còn phụ thuộc SameSite, phạm vi cookie, chính sách trình duyệt và ngữ cảnh navigation. Nếu cookie không được gửi hoặc server kiểm tra CSRF chính xác, thao tác sẽ không thành công.

## 2. Trình duyệt có những “quyền tự động” nào?

Một API có thể được truy cập bởi cả:
- Browser dùng cookie session;
- Mobile app gửi access token trong header;
- Backend service-to-service dùng OAuth client credentials;
- Công cụ gọi API dùng secret hoặc mutual TLS.

Mỗi loại client tạo ra **mô hình đe dọa khác nhau**.

### 2.1. Ambient credential

*Ambient credential* là chứng cứ xác thực mà môi trường có thể tự gắn vào request dựa trên đích/phiên, thay vì ứng dụng đáng tin phải chủ động đặt cho từng yêu cầu. Ví dụ có thể là **cookie**, HTTP authentication do trình duyệt quản lý hoặc một số cơ chế client certificate phụ thuộc triển khai.

Với session cookie:

```http
GET /v1/account HTTP/1.1
Host: api.shop.example
Cookie: __Host-session=SESSION_SECRET_REDACTED
```

Trình duyệt quyết định có gắn cookie dựa trên URL đích và chính sách cookie. Phần JavaScript tạo request **không nhất thiết phải biết giá trị cookie**. Vì vậy, thuộc tính `HttpOnly` giúp ngăn JavaScript đọc cookie **không tự ngăn cookie tham gia CSRF**.

### 2.2. Bearer token chủ động đưa vào Authorization

Ngược lại, một API chỉ chấp nhận:

```http
Authorization: Bearer ACCESS_TOKEN_REDACTED
```

và không dùng cookie/ambient credential cho endpoint đó thường **không có cùng cơ chế CSRF cookie cổ điển**, vì trang ngoài không tự được trình duyệt cấp access token trong bộ nhớ ứng dụng tin cậy để thêm vào header.

Nhưng điều này **không có nghĩa API đã an toàn trước mọi tấn công**:
- Token có thể bị đánh cắp qua XSS hoặc rò log;
- Cấu hình CORS sai có thể mở quyền cho origin ngoài tương tác với API;
- Endpoint refresh/session/login có dùng cookie vẫn cần xét CSRF;
- Nếu browser hoặc proxy còn tự gắn credential khác, mô hình CSRF vẫn phải được kiểm tra.

**Đánh giá theo cách xác thực thực tế của từng endpoint**, không theo nhãn “ứng dụng dùng OAuth” hay “ứng dụng là SPA”.

## 3. Origin và site là hai khái niệm khác nhau

### 3.1. Origin

Một **origin** trong trình duyệt được xác định chủ yếu bởi bộ ba:

\[
\text{Origin} = (\text{scheme},\text{host},\text{port})
\]

Ví dụ:
- `https://app.example.com` và `https://api.example.com` là **khác origin** vì host khác.
- `https://app.example.com` và `http://app.example.com` là **khác origin** vì scheme khác.
- `https://app.example.com:443` và `https://app.example.com` tương đương origin theo cổng HTTPS mặc định.
- `https://app.example.com:8443` là **origin khác** do port khác.

**Same-Origin Policy (SOP)** giới hạn việc một trang đọc hoặc tương tác với tài nguyên ở origin khác theo các quy tắc trình duyệt. Nhưng SOP **không đồng nghĩa cấm mọi request cross-origin**: một trang vẫn có thể thực hiện navigation, submit form hoặc tải một số tài nguyên từ origin khác.

### 3.2. Site

Trong các chính sách cookie hiện đại, **site** thường dùng khái niệm *schemeful site*: scheme cộng với domain đăng ký được xác định theo Public Suffix List (và quy tắc riêng cho host như localhost/IP). Hai subdomain cùng domain đăng ký và cùng scheme thường được coi là **same-site**, dù là **cross-origin**.

Bảng minh họa, giả sử tất cả chạy HTTPS và `example.com` là domain đăng ký:

| Nguồn → đích | Same-origin? | Same-site? | Ghi chú |
| --- | --- | --- | --- |
| `https://app.example.com` → `https://app.example.com` | Có | Có | Cùng scheme, host, port mặc định. |
| `https://app.example.com` → `https://api.example.com` | Không | Có | Khác subdomain nên khác origin, vẫn same-site. |
| `https://evil.example.com` → `https://api.example.com` | Không | Có | Subdomain không đáng tin có thể là **same-site attacker**. |
| `https://attacker.test` → `https://api.example.com` | Không | Không | Cross-site. |
| `http://app.example.com` → `https://api.example.com` | Không | Không trong schemeful-site | Khác scheme. |

**Hệ quả:** cookie `SameSite=Strict` hoặc `Lax` không phải biện pháp toàn diện chống một trang độc hại ở **subdomain cùng site**. Tách origin bằng subdomain không tương đương tách site hoặc tách mức độ tin cậy.

### 3.3. Domain của cookie khác định nghĩa site

Cookie không có thuộc tính `Domain` là **host-only**: chỉ gửi tới host đã thiết lập nó (theo Path và các điều kiện khác). Cookie có `Domain=example.com` thường có phạm vi rộng hơn trên các subdomain thích hợp.

Một cookie host-only của `api.example.com` **không được trang `evil.example.com` đọc trực tiếp** chỉ vì same-site; tuy nhiên, khi trang đó làm request tới `api.example.com`, trình duyệt **có thể gửi cookie của đích** theo quy tắc SameSite. Vì vậy host-only giúp giảm việc chia sẻ/ghi đè cookie giữa subdomain nhưng **không thay CSRF protection**.

## 4. SOP và CORS không tự ngăn thao tác CSRF

Một hiểu lầm phổ biến: “Frontend của tôi không bật CORS cho website lạ, nên website đó không thể gọi API.”

Thực tế có hai câu hỏi:

1. **Trình duyệt có thể phát request hay không?**
2. **JavaScript của origin ngoài có được đọc response và thực hiện request có yêu cầu preflight hay không?**

CORS chủ yếu là cơ chế trình duyệt kiểm soát khả năng truy cập response cross-origin và việc gửi những request cross-origin không thuộc nhóm simple requests. **CORS không phải công cụ xác nhận ý định của người dùng.**

### 4.1. Simple requests vẫn có thể được gửi

Một form HTML sử dụng `POST` với content type thuộc nhóm được chấp nhận như `application/x-www-form-urlencoded`, `multipart/form-data` hoặc `text/plain` có thể gửi yêu cầu cross-origin mà **không phải qua một CORS preflight như request JavaScript mang custom header**.

API không trả `Access-Control-Allow-Origin` cho trang ngoài có thể khiến script không đọc được body, nhưng **side effect có thể đã xảy ra** nếu request được xử lý cùng cookie.

### 4.2. JSON và preflight chỉ giúp khi thiết kế nhất quán

Một request JavaScript cross-origin với `Content-Type: application/json` thường phải qua preflight. Nếu server từ chối preflight theo CORS, browser sẽ không gửi **actual request dạng đó**. Nhưng:
- Endpoint có thể vẫn nhận form URL-encoded hoặc text/plain;
- Framework có thể parse JSON từ content type không được phép nếu cấu hình lỏng;
- Kẻ tấn công có thể dùng navigation/form thay vì fetch JSON;
- CORS có thể vô tình cho phép một origin không đáng tin;
- Same-site subdomain có thể là nguồn tấn công dù policy cookie không chặn.

**Yêu cầu JSON-only + custom header + CORS allowlist** có thể là một lớp phòng vệ bổ sung có giá trị, nhưng không thay thế việc đánh giá **mọi đường gọi vào endpoint** và một chiến lược xác thực ý định phù hợp.

## 5. Tác dụng của cookie SameSite

`SameSite` điều khiển việc gửi cookie trong các ngữ cảnh cross-site, không thay thế xác thực hay kiểm quyền đối tượng.

| Cấu hình | Tác động tổng quát | Lưu ý CSRF |
| --- | --- | --- |
| `SameSite=Strict` | Cookie thường không gửi trong request cross-site, kể cả navigation top-level xuất phát từ site khác. | Bảo vệ mạnh hơn đối với cross-site, nhưng có thể ảnh hưởng UX và **không ngăn same-site subdomain attack**. |
| `SameSite=Lax` | Cookie được gửi trong nhiều ngữ cảnh same-site; với cross-site, thường được gửi trong top-level navigation bằng phương thức an toàn như GET. | Phải đảm bảo GET thật sự safe; không coi Lax là toàn bộ CSRF defense. |
| `SameSite=None; Secure` | Cho phép cookie trong các ngữ cảnh cross-site nếu browser/chính sách cho phép. | Rủi ro CSRF lớn hơn với request có thể tự gửi; cần biện pháp chủ động. |
| Không khai báo SameSite | Trình duyệt có chính sách mặc định khác nhau; nhiều browser hiện dùng Lax mặc định. | **Không dựa vào giá trị ngầm**; một số browser có ngoại lệ tạm cho cookie mới đặt. |

### 5.1. Lax và điều hướng GET

Giả sử API có endpoint sai thiết kế:

```http
GET /v1/account/disable-notifications HTTP/1.1
Host: api.example.test
Cookie: session=SESSION_SECRET_REDACTED
```

Nếu chỉ cần mở URL này để **thay đổi cài đặt**, người dùng có thể bị dẫn đến URL qua một liên kết. Với một số ngữ cảnh top-level navigation, cookie `SameSite=Lax` có thể được gửi, nên endpoint GET có side effect trở thành nguy cơ CSRF.

**HTTP GET/HEAD phải safe theo ngữ nghĩa giao thức:** không thiết kế chúng để thực hiện tác dụng phụ do người gọi chủ động yêu cầu như thu tiền, xóa dữ liệu hay đổi cấu hình. Việc hệ thống ghi log, metric hoặc cache nội bộ không làm GET trở thành thao tác cập nhật nghiệp vụ.

### 5.2. Lax không có cùng nghĩa với “chặn mọi POST cross-site”

Với `SameSite=Lax` được khai báo tường minh, cross-site form POST nói chung không được gửi cookie theo quy tắc Lax. Nhưng một số trình duyệt đã từng áp dụng chế độ mặc định Lax có **khoảng dung sai cho cookie vừa được tạo** đối với một số top-level POST, và cơ chế/phiên bản có thể thay đổi.

Không thiết kế bảo vệ dựa vào suy đoán “browser nào cũng hành xử giống browser tôi đang thử”. Nên thiết lập cookie rõ ràng và có lớp CSRF token/Origin kiểm tra phù hợp với mức rủi ro.

### 5.3. SameSite Strict không chặn same-site cross-origin

Một trang tại `https://untrusted.example.com` có thể khác origin với `https://api.example.com` nhưng vẫn same-site. Nếu subdomain không đáng tin hoặc bị chiếm quyền, cookie SameSite có thể được gửi tới API. Vì vậy **mọi subdomain trong cùng site không mặc nhiên đáng tin tương đương**.

### 5.4. Third-party cookie policies cũng không phải hợp đồng bảo mật của API

Trình duyệt và môi trường người dùng có thể chặn hoặc phân vùng cookie cross-site, khiến một số luồng tích hợp hỏng hoặc thay đổi hành vi. Không nên dựa vào việc “cookie hiện không được browser X gửi” làm **biện pháp chống CSRF duy nhất**; cũng không nên hứa cookie `SameSite=None` sẽ luôn được gửi trong mọi browser.

## 6. Các thuộc tính cookie khác và giới hạn của chúng

Ví dụ một cookie phiên phía server:

```http
Set-Cookie: __Host-session=SESSION_SECRET_REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
```

Các thuộc tính:

| Thuộc tính | Giải quyết | Không giải quyết |
| --- | --- | --- |
| `Secure` | Giới hạn việc gửi cookie qua kết nối an toàn theo quy tắc browser. | Không chứng minh request là ý định hợp lệ. |
| `HttpOnly` | Ngăn JavaScript thông thường đọc cookie qua `document.cookie`. | Không ngăn browser tự gửi cookie trong request giả mạo. |
| `SameSite` | Giảm cookie trong một số ngữ cảnh cross-site. | Không bảo vệ toàn diện same-site subdomain hoặc GET có side effect. |
| `Path` | Giới hạn đường dẫn gửi cookie. | Không phải ranh giới bảo mật cứng giữa những ứng dụng trên cùng host. |
| Không có `Domain` | Tạo host-only cookie trong điều kiện bình thường. | Không tự ngăn trang same-site khác khởi tạo request tới đúng host. |
| `__Host-` prefix | Trong browser tuân thủ, yêu cầu `Secure`, `Path=/`, không có `Domain` và đặt từ secure origin. | Không tự kiểm CSRF token hoặc Origin. |
| `Max-Age`/`Expires` | Xác định thời hạn sống của cookie ở browser. | Không tự hủy server session ngay khi cần thu hồi; cần quản lý session phía server. |

**Không dùng cookie scope để thay phân quyền tenant.** Cookie của người dùng thuộc tenant A không có nghĩa request chứa `?tenantId=B` được phép đọc B; API vẫn cần xác minh quyền trên đối tượng và hành động.

### 6.1. Cookie chứa JWT vẫn có CSRF risk

Nếu JWT được cất trong cookie và server tự đọc nó từ header `Cookie`, về phương diện CSRF, credential **vẫn được browser tự gắn**. Cách biểu diễn token là JWT hay session ID không thay đổi nguyên lý này.

### 6.2. Phân biệt mục tiêu CSRF và XSS

- `HttpOnly` giúp giảm việc JavaScript đọc session cookie, nhưng CSRF vẫn có thể tồn tại.
- **CSRF token** giúp chống request từ nguồn không có quyền truy cập token hợp lệ, nhưng **không phải công cụ chữa XSS**: script độc hại chạy trong origin tin cậy thường có thể đọc token được đưa vào trang hoặc gọi API theo quyền người dùng.
- **CSP, output encoding, kiểm soát dữ liệu nhập, hạn chế script bên thứ ba** và các biện pháp chống XSS phải triển khai song song.

## 7. Các loại endpoint phải rà soát CSRF

Không chỉ `POST /transfer` mới có nguy cơ. Hãy phân loại theo **tác dụng phụ và cách xác thực**, không chỉ method.

| Endpoint ví dụ | Có tác dụng phụ? | Cần xét CSRF khi dùng cookie? |
| --- | --- | --- |
| `GET /v1/orders` chỉ đọc | Không theo hợp đồng | Vẫn bảo vệ dữ liệu với auth/CORS, nhưng anti-CSRF cho thao tác ghi thường không cần nếu GET thật sự safe. |
| `POST /v1/orders` tạo đơn | Có | Có. |
| `PATCH /v1/profile` sửa hồ sơ | Có | Có. |
| `DELETE /v1/addresses/{id}` | Có | Có, kể cả browser form thông thường không gửi DELETE nếu có method override. |
| `POST /v1/payments` | Có, rủi ro cao | Có, và cần thêm idempotency, anti-fraud, confirmation phù hợp. |
| `POST /logout` | Đổi trạng thái session | Có thể có **logout CSRF**, cần chính sách rõ. |
| `POST /login` | Tạo/chuyển phiên đăng nhập | Có thể có **login CSRF/session confusion**. |
| `POST /oauth/callback` hoặc redirect callback | Thay trạng thái ủy quyền | Dùng state/nonce/PKCE và ràng buộc phiên đúng luồng; không chỉ dựa vào cookie SameSite. |
| `POST /refresh` với refresh cookie | Cấp/rotate token | Cần đánh giá CSRF và lạm dụng refresh, dù access token gọi API dùng header. |
| WebSocket handshake dựa vào cookie | Tạo kết nối có thể gửi lệnh | Cần kiểm `Origin` và xác thực/ủy quyền; CORS không bảo vệ WebSocket theo cách của fetch. |

### 7.1. Method override tạo đường vòng

Một ứng dụng chỉ kiểm CSRF cho `DELETE` nhưng vẫn cho form `POST` với `_method=DELETE` hoặc `X-HTTP-Method-Override` (nếu framework hỗ trợ) có thể bị vượt lớp kiểm tra nếu middleware xác định method sai thứ tự. Cần kiểm **hành động hiệu lực sau routing/override**, không chỉ chuỗi method trước khi xử lý.

### 7.2. State-changing GET là lỗi thiết kế giao thức

Không đặt “xóa đơn”, “đánh dấu đã duyệt”, “gửi email” vào GET chỉ vì người dùng muốn bấm link. Browser, crawler, prefetch, proxy, link preview hoặc trang ngoài có thể kích hoạt GET. Nếu cần một đường link trong email, hãy để GET mở trang xác nhận, còn thao tác thực hiện bằng request có xác minh phù hợp.

## 8. CSRF token: chứng minh request đến từ luồng được phép

CSRF token là một **giá trị khó đoán** do ứng dụng phát hành hoặc tính toán theo một cơ chế an toàn, để client tin cậy trình trong request có tác dụng phụ. Mục tiêu là kẻ tấn công ở origin khác **không thể biết hoặc tạo đúng token** bằng khả năng cross-site đơn thuần.

### 8.1. Synchronizer Token Pattern

Trong mô hình session server-side:

1. Server tạo CSRF token ngẫu nhiên bằng bộ sinh số ngẫu nhiên mật mã.
2. Liên kết token với **session** hoặc một ngữ cảnh bảo vệ tương đương.
3. Cấp token cho ứng dụng tin cậy qua HTML/form field hoặc API same-origin được bảo vệ thích hợp.
4. Client gửi token trong hidden form field hoặc một header như `X-CSRF-Token` khi thực hiện thao tác ghi.
5. Server kiểm tra token hợp lệ, đúng session và đúng điều kiện sử dụng **trước khi thay đổi trạng thái**.

Ví dụ request của ứng dụng tin cậy:

```http
PATCH /v1/orders/ord_8245 HTTP/1.1
Host: api.shop.example
Cookie: __Host-session=SESSION_SECRET_REDACTED
Content-Type: application/json
Origin: https://app.shop.example
X-CSRF-Token: CSRF_TOKEN_REDACTED

{
  "deliveryNote": "Gọi trước khi giao"
}
```

**Đây là ví dụ**, không phải giá trị token thật. Server cần ràng buộc phiên và token trong dữ liệu tin cậy. Kiểm tra token **không thay thế** việc xác thực session, phân quyền đối tượng hoặc validation JSON.

### 8.2. Cấp token ở đâu?

Có thể:
- Nhúng vào hidden field của HTML được render từ origin tin cậy.
- Trả trong metadata của phiên hoặc endpoint `GET /session/csrf` có xác thực, CORS và cache policy phù hợp.
- Gắn vào response được kiểm soát (không để cache công khai hoặc log).

Ví dụ:

```http
GET /v1/session/csrf HTTP/1.1
Host: api.shop.example
Cookie: __Host-session=SESSION_SECRET_REDACTED
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "csrfToken": "CSRF_TOKEN_REDACTED"
}
```

Nếu frontend khác origin nhưng cùng site, endpoint cấp token cần **CORS allowlist chính xác** để chỉ các origin tin cậy đọc được token. Không vô tình expose CSRF token cho bất kỳ origin nào bằng cấu hình CORS phản chiếu Origin không kiểm tra.

### 8.3. Token không nên nằm trong URL

Tránh:

```text
POST /v1/orders?csrfToken=SECRET_VALUE
```

URL có thể xuất hiện trong history, referrer, log reverse proxy hoặc monitoring. Nên gửi CSRF token trong **request body được cho phép** hoặc **custom header** qua TLS, và không ghi token nguyên văn vào log/ticket.

### 8.4. Token theo session hay theo request?

- **Token theo session**: dễ tích hợp, tránh làm hỏng nhiều tab, nhưng cần quản lý rotate/invalidate khi session đổi.
- **Token theo request**: có thể giảm replay trong một số mô hình nhưng phức tạp với multi-tab, retry và thao tác bất đồng bộ.
- **Token có thời hạn**: cần rõ expiry và cách client lấy token mới khi session còn hợp lệ.

Không coi **thay token sau mọi response** là biện pháp bắt buộc cho mọi API; dễ gây lỗi song song và trải nghiệm. Chọn theo threat model, chính sách session và khả năng kiểm tra của server.

## 9. Double Submit Cookie: phiên bản đơn giản và phiên bản an toàn

Một cơ chế khác là **double-submit cookie**:
- Một giá trị CSRF có trong cookie dành cho quy trình CSRF;
- Client tin cậy đọc/lấy và gửi lại trong header hoặc form field;
- Server kiểm tra mối quan hệ phù hợp giữa hai bản và session.

Điểm nguy hiểm là **naive double-submit** chỉ kiểm tra `cookieValue === headerValue` mà không ràng buộc giá trị với phiên/danh tính. Nếu kẻ tấn công có khả năng **cookie injection** từ một subdomain yếu hoặc một điều kiện khác, họ có thể đặt giá trị cookie do mình chọn và tìm cách khiến request gửi cặp tương ứng.

### 9.1. Signed double-submit gắn với session

Một thiết kế an toàn hơn dùng **chữ ký/MAC với secret phía server và định danh phiên được bảo vệ**. Về khái niệm:

```text
csrfNonce = random()
sessionBinding = server-side session identifier or protected session value
csrfMac = HMAC(serverSecret, encode(sessionBinding, csrfNonce))
csrfToken = encode(csrfNonce, csrfMac)

Khi nhận request:
- Xác thực session.
- Lấy nonce + MAC từ token.
- Tính lại MAC từ session hiện hành.
- Kiểm tra MAC bằng so sánh an toàn.
- Kiểm tra token trong header/form khớp chính sách cookie/token đã công bố.
- Chỉ cho thao tác tiếp tục sau khi các điều kiện được chứng minh.
```

Pseudocode trên **không phải triển khai hoàn chỉnh**. Cần định nghĩa format encode tránh nhập nhằng, key rotation, phiên hết hạn, kiểm tra kích thước, chống reuse theo nhu cầu, cookie scope và xử lý lỗi. Nếu tổ chức có framework CSRF đã được kiểm chứng, **ưu tiên dùng thay vì tự thiết kế mật mã**.

### 9.2. Cookie CSRF có phải HttpOnly?

Nếu ứng dụng cần JavaScript đọc **CSRF cookie** để đặt vào custom header, cookie đó có thể **không** mang HttpOnly theo thiết kế, trong khi **session cookie vẫn phải được bảo vệ riêng**. Điều này không có nghĩa CSRF token là access token; nó cũng không làm CSRF token vô hại. Cần bảo vệ token trước XSS, scope sai và CORS lỗi.

### 9.3. Không đánh đồng token đôi với “hai cookie”

Gửi hai cookie tự động trong cùng request **không chứng minh ý định người dùng**: cả hai đều có thể bị browser gắn theo cookie policy. Phải có yếu tố mà trang cross-origin không thể tự thu được/đưa vào request theo cơ chế tin cậy, cùng xác minh đúng trên server.

## 10. Kiểm tra Origin: ngữ cảnh nguồn khởi tạo

Trình duyệt thường gửi header `Origin` đối với nhiều request, nhất là những request có tác dụng phụ hoặc CORS. Server có thể kiểm tra `Origin` của request đến có thuộc danh sách origin được phép thực hiện thao tác hay không.

Ví dụ:

```http
POST /v1/orders/ord_8245/cancel HTTP/1.1
Host: api.shop.example
Origin: https://app.shop.example
Cookie: __Host-session=SESSION_SECRET_REDACTED
X-CSRF-Token: CSRF_TOKEN_REDACTED
Content-Type: application/json

{"reason": "USER_REQUESTED"}
```

Cho phép **chính xác** `https://app.shop.example` (scheme, host và port theo quy tắc cấu hình), không chỉ so sánh substring như `Origin.endsWith("example.com")` vì dễ gặp host giả mạo và canonicalization sai.

### 10.1. Định nghĩa chính sách nguồn

Một chính sách có thể:
- Yêu cầu Origin thuộc **allowlist có cấu hình** của từng môi trường/tenant khi thao tác được phép từ browser.
- Không đồng nhất `same-site` với `trusted-origin`; subdomain do bên thứ ba vận hành có thể không đáng tin.
- Nếu Origin không có hoặc có `null`, **không tự coi là hợp lệ**; xét chính sách fallback đã công bố (CSRF token, Referer có thể xác thực, hoặc từ chối).
- Không suy ra origin đích từ `Host` hoặc `X-Forwarded-Host` do client tự gửi nếu reverse proxy chưa thiết lập nguồn tin cậy.

### 10.2. Origin có thể thiếu trong những ngữ cảnh hợp lệ

Không phải mọi client HTTP đều gửi Origin. Backend-to-backend thường không có ý niệm browser origin; một số browser/thiết lập riêng tư có thể bỏ hoặc trả Origin null trong trường hợp đặc biệt.

Vì vậy, **“Origin thiếu = Permit”** quá nguy hiểm cho cookie-authenticated state changes; **“Origin thiếu = Deny toàn bộ”** có thể làm hỏng những client không phải browser nếu hệ thống dùng chung endpoint. Giải pháp là tách **cơ chế xác thực và chính sách cho từng loại client**, hoặc dùng CSRF token/điều kiện xác minh độc lập.

## 11. Referer có thể là tín hiệu bổ trợ, không phải mặc định tin cậy

Header `Referer` (tên header HTTP được viết theo chính tả lịch sử) có thể cho biết URL trang nguồn khi Origin không có. Nhưng:
- Có thể vắng mặt do `Referrer-Policy`, chính sách riêng tư hoặc sản phẩm trung gian;
- Có thể chứa path/query với thông tin nhạy cảm, không nên ghi nguyên văn;
- Cần so sánh origin **sau parse URL chuẩn**, không tìm chuỗi con;
- HTTP client ngoài trình duyệt có thể tự giả header;
- Không nên coi một Referer thiếu/không hợp lệ là dấu hiệu tự động cho phép request.

Nếu dùng Referer fallback, cần quy tắc rõ: chỉ chấp nhận nguồn có scheme an toàn, đúng origin cho phép, không tin prefix như `https://app.example.com.attacker.test`, và đối với trường hợp không kiểm chứng được thì **không thực hiện thao tác** cho tới khi có bằng chứng khác.

**Origin/Referer check không thay authentication.** Chúng là thông tin về ngữ cảnh request của trình duyệt trong mô hình đe dọa đã xác định, không phải credential chung cho backend clients.

## 12. Fetch Metadata: dùng tín hiệu trình duyệt để phòng vệ nhiều lớp

Một số browser gửi **Fetch Metadata request headers** như:
- `Sec-Fetch-Site`: `same-origin`, `same-site`, `cross-site` hoặc `none`;
- `Sec-Fetch-Mode`: ví dụ `navigate`, `cors`, `no-cors`;
- `Sec-Fetch-Dest`: đích sử dụng như `document`, `image` hoặc `empty`;
- `Sec-Fetch-User`: có thể chỉ dấu một số navigation được người dùng kích hoạt.

Các header này do browser cung cấp để server nhận biết **ngữ cảnh khởi tạo request** trong những môi trường hỗ trợ.

### 12.1. Ví dụ policy khái niệm

```text
Nếu endpoint có side effect và dùng session cookie:
  - Nếu Sec-Fetch-Site = cross-site:
      Từ chối trừ khi endpoint có ngoại lệ được xem xét riêng.
  - Nếu Sec-Fetch-Site = same-site:
      Không tự coi đáng tin: cần xét subdomain và Origin/CSRF token.
  - Nếu Sec-Fetch-Site = same-origin:
      Có thể tiếp tục qua lớp kiểm tra khác.
  - Nếu header thiếu:
      Không tự cho phép; dùng cơ chế token/Origin/fallback.
  - Dù nhánh nào được tiếp tục:
      Vẫn kiểm session, CSRF chứng minh ý định, quyền tài nguyên và input.
```

Đây là **định hướng**, không phải chính sách duy nhất cho mọi app. Một số endpoint như đăng nhập theo flow đặc thù, callback từ payment provider hoặc webhook ngoài browser có yêu cầu khác, cần tách kênh và xác thực riêng.

### 12.2. Same-site không có nghĩa same-origin

`Sec-Fetch-Site: same-site` có thể đến từ `https://untrusted.example.com` tới `https://api.example.com`. Nếu những subdomain có trust level khác nhau, policy chỉ cho phép `same-site` có thể quá rộng. Kết hợp **Origin allowlist** và token ràng buộc phiên giúp phân biệt tốt hơn.

### 12.3. Header Fetch Metadata không luôn có

Các HTTP client ngoài browser, một số browser cũ hoặc các ngữ cảnh riêng có thể không gửi chúng. Nếu policy dựa duy nhất vào Fetch Metadata, cần định nghĩa fallback và giới hạn client được hỗ trợ. Không dựa vào các header do một client tùy ý gửi làm nguồn xác thực danh tính.

## 13. CORS đúng cách khi frontend và API khác origin

Ví dụ frontend `https://app.example.com` gọi API `https://api.example.com` bằng session cookie. Hai host này là **same-site** nếu cùng scheme và domain đăng ký, nhưng vẫn **cross-origin**, vì vậy browser cần CORS phù hợp để frontend JS đọc response.

### 13.1. Cấu hình credentialed CORS minh họa

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: X-Request-Id
Vary: Origin
Content-Type: application/json
Cache-Control: private, no-store

{"status":"OK"}
```

Nếu browser gửi credential và CORS cần cho phép frontend tin cậy, response phải có origin **cụ thể được cho phép**; không sử dụng `Access-Control-Allow-Origin: *` với credentialed CORS. Không phản chiếu bừa bất kỳ Origin nào mà không kiểm allowlist.

Đối với request có custom header `X-CSRF-Token`, preflight có thể yêu cầu:

```http
OPTIONS /v1/orders/ord_8245 HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type,x-csrf-token
```

Response cho phép **chỉ origin/header/method phù hợp** theo policy:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Đây là ví dụ cách **CORS preflight** hoạt động, không phải toàn bộ security config. `OPTIONS` preflight thường không có session credential như actual request theo hành vi browser áp dụng; cần xác định policy cho nó mà không vô tình mở endpoint cập nhật.

### 13.2. CORS cho phép JavaScript không đồng nghĩa cấp quyền nghiệp vụ

Ngay cả origin được phép:
- Request vẫn cần session/token hợp lệ;
- CSRF token phải đúng khi endpoint cần;
- Scope/tenant/resource authorization phải được kiểm;
- Không có `Access-Control-Allow-Origin` không chứng minh POST không đến server;
- Nếu same-site khác origin, SameSite có thể cho cookie tham gia nhưng CORS vẫn phải cho phép JavaScript đọc response.

### 13.3. Tại sao cấu hình wildcard subdomain có rủi ro?

Cấu hình “cho phép mọi `*.example.com`” có thể vô tình bao gồm:
- Dịch vụ do bên thứ ba quản lý;
- Subdomain thử nghiệm yếu bảo mật;
- Subdomain bị takeover;
- Ứng dụng cũ chứa XSS.

Khi các origin đó được đọc response chứa CSRF token/session metadata, ranh giới bảo vệ có thể bị phá. **Đánh giá từng origin theo mức tin cậy**, không chỉ theo hậu tố domain.

## 14. JSON-only, custom headers và preflight: lớp phòng vệ có điều kiện

Một số hệ thống chọn chỉ chấp nhận `Content-Type: application/json` cho thao tác ghi và yêu cầu `X-CSRF-Token`. Một trang ngoài khó thực hiện fetch cross-origin mang custom header nếu browser không cho qua preflight. Đây là lớp bảo vệ hữu ích khi:
- Endpoint **thực sự từ chối** `application/x-www-form-urlencoded`, `multipart/form-data` và `text/plain` nếu chưa có biện pháp CSRF tương đương;
- Không có đường `GET` hoặc method override cùng tác dụng phụ;
- CORS allowlist được kiểm soát chặt;
- API gateway và application đồng nhất cách xác định content type và method;
- CSRF token được kiểm bằng giá trị gắn đúng session, không chỉ kiểm sự hiện diện của tên header.

### 14.1. Kiểm tên header không đủ

Một endpoint chỉ kiểm:

```text
if request.headers.contains("X-CSRF-Token") then allow
```

không tự chứng minh token đúng hoặc bound to session. Kẻ tấn công có thể tìm đường gửi custom header qua một origin sai CORS, ứng dụng di động hoặc HTTP client ngoài browser. Nếu API chấp nhận client khác, **header là dữ liệu đầu vào**, không phải bằng chứng độc lập về quyền.

### 14.2. Coi content type là điều khoản hợp đồng

Nếu body yêu cầu JSON, server nên kiểm Content-Type và parse theo định dạng công bố. Không tự chấp nhận `text/plain` chứa JSON rồi xử lý như application/json chỉ vì tiện. Nếu muốn nhận form từ HTML, cần **một cơ chế anti-CSRF phù hợp cho form**, ví dụ hidden field ràng buộc session.

### 14.3. Tránh lệch parser giữa các tầng

Gateway và service có thể đánh giá khác về Content-Type, duplicate headers, method override, URL decoding và cấu trúc body. Nếu gateway cho rằng request safe nhưng service coi là thao tác ghi, đường kiểm tra CSRF có thể bị vòng qua. Cần kiểm thử end-to-end và đặt enforcement ở tầng thật sự biết hành động có side effect.

## 15. API dùng cookie khác API Bearer trong header như thế nào?

| Đặc điểm | Session cookie/BFF | Bearer access token được JS/backend chủ động thêm vào Authorization |
| --- | --- | --- |
| Browser có thể tự gắn credential tới đích? | Có, tùy cookie policy. | Không tự có access token do ứng dụng giữ để gửi trong cross-site form. |
| CSRF cổ điển cần đánh giá? | **Có**, đặc biệt với thao tác ghi. | Thường ít áp dụng cho endpoint chỉ nhận header Bearer và không có ambient auth; vẫn xét endpoint cookie khác. |
| XSS có còn nguy hiểm? | Có; script cùng origin có thể thực hiện hành động qua session. | Có; script có thể đánh cắp/sử dụng token tùy nơi lưu và kiến trúc. |
| SameSite có ích? | Có, như lớp bảo vệ cookie. | Không áp trực tiếp cho token chỉ nằm trong Authorization header. |
| CORS có thể ảnh hưởng? | Có, nếu browser frontend khác origin. | Có, nếu browser gửi request cross-origin. |
| Authorization từng tài nguyên có cần? | Luôn cần. | Luôn cần. |
| Login/refresh/logout cần thiết kế riêng? | Có. | Có nếu hệ thống vẫn dùng cookie ở các bước này. |

### 15.1. BFF không “miễn CSRF” chỉ vì token nằm ở server

Một kiến trúc BFF giữ OAuth access token phía server và cho browser dùng cookie phiên. Điều này **giảm việc token xuất hiện trong JavaScript**, nhưng browser vẫn tự gửi **BFF session cookie**. Nếu BFF có endpoint `POST /payments`, `PATCH /profile` hoặc `POST /connect-service`, CSRF vẫn cần kiểm soát.

### 15.2. OAuth và OIDC không thay thế anti-CSRF của API cookie

OAuth 2.0 là framework ủy quyền; OIDC cung cấp lớp danh tính. Chúng không đảm bảo rằng mọi endpoint session-based đã được chống CSRF. `state` trong OAuth callback giải quyết việc gắn phản hồi ủy quyền với đúng giao dịch/phiên, nhưng không tự che chắn một `POST /v1/orders` dùng cookie.

## 16. Login CSRF, logout CSRF và OAuth redirect

### 16.1. Login CSRF

Một kẻ tấn công có thể tìm cách khiến nạn nhân đăng nhập vào **tài khoản do kẻ tấn công kiểm soát** mà nạn nhân không biết. Sau đó nạn nhân nhập dữ liệu nhạy cảm vào phiên đang gắn nhầm tài khoản. Đây là **login CSRF/session swapping**, khác với ví dụ chuyển tiền từ tài khoản nạn nhân nhưng vẫn có hậu quả về quyền riêng tư và nhầm danh tính.

Cần bảo vệ quy trình login bằng ngữ cảnh phiên/giao dịch phù hợp, chính sách cookie, kiểm nguồn và anti-CSRF khi cần, không mặc định endpoint login “chưa có session nên không cần bảo vệ”.

### 16.2. Logout CSRF

Một site ngoài có thể ép trình duyệt gửi request tới endpoint logout, làm gián đoạn công việc hoặc gây nhầm lẫn. Dù logout ít rủi ro hơn chuyển tiền, đây vẫn là **thay đổi trạng thái session**. Không thiết kế logout thực thi chỉ bằng GET không xác nhận nếu policy cần chống request ngoài ý muốn; lựa chọn bảo vệ phải cân bằng UX, mục tiêu bảo mật và hành vi trình duyệt.

### 16.3. OAuth/OIDC callback cần state, PKCE và kiểm redirect đúng

Trong authorization code flow:
- Client tạo `state` ngẫu nhiên và **ràng buộc với lần bắt đầu ủy quyền/phiên**;
- Authorization server redirect về URI đã đăng ký;
- Client so khớp `state` trước khi chấp nhận code/kết quả;
- PKCE ràng buộc code với `code_verifier` trong bước đổi code;
- Với OIDC, các kiểm tra `nonce`/ID token cần theo luồng và profile áp dụng.

Đừng thay `state` bằng một cookie SameSite đơn thuần. Cũng đừng gắn generic CSRF middleware yêu cầu header `X-CSRF-Token` lên callback top-level navigation một cách máy móc rồi vô tình phá flow hợp lệ: callback phải được **bảo vệ bằng cơ chế phù hợp với loại giao thức**.

## 17. Token refresh, đổi session và thao tác nhiều bước

Một app SPA có thể dùng access token cho API chính, nhưng refresh token nằm trong **HttpOnly cookie** để backend cấp token mới. Endpoint `POST /auth/refresh` vì vậy có nguy cơ từ request ngoài ý muốn:
- Gây rotate refresh token ngoài dự kiến;
- Tạo tải lớn hoặc làm hỏng phiên khi ứng dụng thực hiện nhiều lần song song;
- Kích hoạt thay đổi state/session dù response không đọc được;
- Nếu CORS lỗi, có thể lộ dữ liệu/token response.

Bảo vệ có thể gồm CSRF token, Origin/Fetch Metadata, SameSite phù hợp, refresh token rotation, ràng buộc session và kiểm soát origin được phép đọc response.

### 17.1. Không áp refresh token làm CSRF token

Refresh token là **credential nhạy cảm** để xin token mới. CSRF token là **bằng chứng chống request giả mạo** theo chính sách session. Không dùng lại một credential nhạy cảm làm token anti-CSRF vì sẽ tạo thêm đường lộ credential và nhập nhằng quyền.

### 17.2. Tạo session sau login phải được chốt an toàn

Khi login/authorization thành công, hệ thống nên áp cơ chế session rotation/fixation defense phù hợp. CSRF token cũ gắn phiên trước có thể cần được làm mới theo policy. Client phải biết trường hợp token anti-CSRF hết hiệu lực và cách lấy token mới mà không bắt thực hiện lại side effect.

## 18. WebSocket và những ngữ cảnh không áp CORS giống fetch

Browser có thể khởi tạo WebSocket tới một endpoint khác origin. WebSocket handshake có thể mang cookie theo chính sách cookie, nhưng **CORS không được áp dụng theo cùng mô hình preflight/Access-Control-Allow-Origin của fetch**. Nếu server dựa hoàn toàn vào cookie và không kiểm `Origin`/quyền của kết nối, có nguy cơ **Cross-Site WebSocket Hijacking**.

Khi dùng WebSocket:
1. Xác thực phiên hoặc token theo cơ chế được hỗ trợ;
2. Kiểm tra `Origin` theo allowlist với browser clients;
3. Áp quyền theo kênh/room và từng message/action;
4. Giới hạn message size, rate và thời hạn phiên;
5. Không coi kết nối đã mở là quyền vĩnh viễn nếu user bị thu hồi;
6. Không đưa token nhạy cảm vào URL không cần thiết.

Không đồng nhất WebSocket với HTTP form POST; cơ chế bảo vệ phải được thiết kế theo protocol.

## 19. Kiến trúc phòng vệ nhiều lớp cho cookie-authenticated API

Một mô hình thực tế có thể gồm:

```mermaid
flowchart TD
    B[Browser frontend] --> G[API Gateway]
    G --> T{HTTPS + Session hợp lệ?}
    T -- Không --> X[401 / từ chối]
    T -- Có --> M{Method / action có side effect?}
    M -- Không --> A[Kiểm quyền đối tượng + dữ liệu]
    M -- Có --> O{Origin / Fetch Metadata phù hợp?}
    O -- Không --> F[403 / từ chối]
    O -- Có --> C{CSRF token / cơ chế chứng minh ý định hợp lệ?}
    C -- Không --> F
    C -- Có --> P[Parse + validate + authorization]
    P --> S[Thực hiện nghiệp vụ]
    A --> R[Response an toàn]
    S --> R
```

Sơ đồ là **mô hình khái niệm**: ở triển khai thực tế, thứ tự parse/truy cập identity/CSRF có thể khác để tránh đọc body đắt trước khi từ chối, hoặc có ngoại lệ theo từng flow. Bất biến quan trọng là **không side effect trước khi mọi điều kiện bảo vệ bắt buộc được đáp ứng**.

### 19.1. Gateway không nhất thiết biết toàn bộ route có side effect

Gateway có thể kiểm Origin/Fetch Metadata theo nhóm method, nhưng service hiểu action nghiệp vụ: `GET` vô tình có side effect, method override, upload, webhook, batch. Nếu chỉ dựa vào danh sách method tại edge, cần bảo đảm các service không có đường bypass. Phòng vệ nên được thực thi bằng **framework/middleware đáng tin** và test end-to-end trên mọi route có side effect.

### 19.2. Không dùng một middleware CSRF cho mọi client một cách thiếu phân biệt

Một webhook từ đối tác bên ngoài được xác thực bằng chữ ký/credential riêng **không có cookie trình duyệt** có thể không cần CSRF token như người dùng browser. Nhưng nếu endpoint chung vô tình chấp nhận cả session cookie và webhook signature, cần tách logic xác thực/ủy quyền rõ ràng để tránh đường vào yếu hơn. Nên tách browser session endpoints khỏi machine-to-machine endpoints khi có thể.

## 20. Pseudocode kiểm soát CSRF ở server

Đây là **pseudocode TypeScript/Express-like** mô tả thứ tự kiểm tra và các trường hợp từ chối; không sao chép nguyên văn như thư viện CSRF production:

```ts
type AuthContext = {
  kind: "browser-session" | "service-bearer";
  sessionId?: string;
  principalId: string;
};

async function protectStateChangingRequest(req: RequestLike) {
  const auth = await authenticateRequest(req);
  if (!auth) throw new HttpError(401, "AUTH_REQUIRED");

  const action = routePolicy.resolveEffectiveAction(req);
  if (!action.isStateChanging) {
    return auth;
  }

  // API chỉ nhận Bearer và không dùng ambient credentials
  // có thể có mô hình CSRF khác; không bỏ authorization.
  if (auth.kind === "browser-session") {
    const origin = req.headers["origin"];
    const metadata = req.headers["sec-fetch-site"];

    // Origin và Fetch Metadata là tín hiệu bổ trợ.
    // Allowlist phải theo scheme/host/port, không theo substring.
    if (!originPolicy.isApproved(origin, req)) {
      throw new HttpError(403, "CSRF_ORIGIN_REJECTED");
    }
    if (metadata === "cross-site") {
      throw new HttpError(403, "CSRF_CROSS_SITE_REJECTED");
    }

    // Tải token từ header/body có ràng buộc với đúng session.
    const provided = req.headers["x-csrf-token"];
    if (!csrfVerifier.isValidForSession(provided, auth.sessionId)) {
      throw new HttpError(403, "CSRF_TOKEN_INVALID");
    }
  }

  // Không được quên resource-level authorization sau CSRF.
  await authorizeBusinessAction(auth, action, req);
  return auth;
}
```

**Giới hạn minh họa:** hàm giả định `originPolicy` có xử lý rõ cho Origin thiếu/null và từng loại browser request. API thực tế có thể cần hỗ trợ form token và OAuth callback, xử lý token rotate, CORS/preflight, SSRF/redirect, cookie flags và request body size. Không nên tự viết một CSRF framework nếu nền tảng có cơ chế đã được kiểm thử.

### 20.1. Kiểm soát trước side effect

Phải bảo đảm không:
- Ghi DB/đẩy event trước CSRF check;
- Cấp access token hoặc rotate refresh token trước khi kiểm nguồn bắt buộc;
- Trả lời 403 sau khi thanh toán đã xảy ra;
- Tạo background job rồi mới phát hiện Origin sai;
- Coi user đã xác thực là đủ bỏ CSRF.

CSRF check là một trong các điều kiện vào. Sau đó vẫn cần validation, authorization từng object, idempotency và concurrency control.

## 21. Thiết kế hợp đồng HTTP cho request bị từ chối

### 21.1. Ví dụ request thiếu CSRF token

```http
PATCH /v1/orders/ord_8245 HTTP/1.1
Host: api.shop.example
Origin: https://app.shop.example
Cookie: __Host-session=SESSION_SECRET_REDACTED
Content-Type: application/json

{"deliveryNote":"Giao tại quầy"}
```

Response minh họa:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_csrf_8245

{
  "type": "https://api.shop.example/problems/csrf-validation",
  "title": "Request could not be accepted",
  "status": 403,
  "code": "CSRF_VALIDATION_FAILED",
  "requestId": "req_csrf_8245"
}
```

`403` là lựa chọn phổ biến cho CSRF failure, nhưng API có thể chọn `400`/lỗi khác theo taxonomy. Quan trọng:
- **Không thực hiện tác dụng phụ**;
- Có mã lỗi ổn định và mã tương quan;
- Không tiết lộ CSRF token kỳ vọng, session ID, secret hay lý do nội bộ quá chi tiết;
- Phân biệt lỗi CSRF với `401` do thiếu session, `403` do thiếu quyền object và lỗi 5xx do dependency;
- Client biết cách lấy token/session mới **nếu hợp đồng cho phép**, không retry lặp vô hạn.

### 21.2. Không dùng 200 “success=false” để che chắn

Trả HTTP `200 OK` nhưng thực tế từ chối CSRF có thể khiến SDK hiểu sai, đặc biệt khi workflow retry/đối soát. Nên dùng status phù hợp và Problem Details hoặc lỗi contract nhất quán. Đừng để middleware catch-all biến lỗi CSRF thành `500` hoặc body HTML không parse được trong một API JSON nếu có thể kiểm soát.

### 21.3. Không tiết lộ sự khác biệt không cần thiết giữa các tenant

Một endpoint trả lỗi CSRF trước khi load resource có thể tránh tiết lộ resource tồn tại hay không. Nhưng không được lấy CSRF check làm lý do bỏ authorization khi request đã qua kiểm tra; ID ngoài tenant vẫn phải bị từ chối.

## 22. Quan sát, hỗ trợ tích hợp và vận hành

Một log hữu ích cho CSRF failure:

```json
{
  "timestamp": "2026-11-27T03:00:00Z",
  "requestId": "req_csrf_8245",
  "route": "PATCH /v1/orders/{id}",
  "httpStatus": 403,
  "errorCode": "CSRF_VALIDATION_FAILED",
  "authMechanism": "browser-session",
  "originDecision": "NOT_ALLOWED",
  "fetchSite": "cross-site",
  "csrfDecision": "REJECTED",
  "sideEffectCommitted": false
}
```

**Log giả định**, không phải trạng thái của hệ thống thật. Khi `sideEffectCommitted=false` được ghi, hệ thống chỉ nên công bố nếu thực sự biết có sự bảo đảm transactional và vị trí kiểm tra phù hợp; không tự suy luận từ việc đã trả 403.

### 22.1. Nên đo gì?

- Tỷ lệ request state-changing bị từ chối do **Origin**, **Fetch Metadata** hoặc **token**;
- Thống kê theo route template, method, cơ chế auth và môi trường;
- Tỷ lệ CSRF failure ngay sau deploy, cookie policy change hoặc thay đổi frontend origin;
- Latency của CSRF middleware và token issuance, tỷ lệ token rotate/expire;
- Các lỗi CORS/preflight ảnh hưởng người dùng hợp lệ;
- Session/auth errors để phân biệt với CSRF.

Không ghi raw session cookie, access token, CSRF token, email hoặc toàn bộ Referer có query nhạy cảm vào log. Tránh dùng request ID hoặc user ID làm metric label vì cardinality cao.

### 22.2. CSRF fail tăng không luôn nghĩa là đang bị tấn công

Có thể do:
- Frontend deploy sang origin mới chưa có trong allowlist;
- Session bị đổi nhưng client giữ CSRF token cũ;
- Load balancer xử lý session sai hoặc mất state;
- Browser/chính sách cookie thay đổi;
- CDN cache nhầm token trang;
- SameSite=Strict chặn luồng đăng nhập từ site ngoài;
- CORS credentials/preflight cấu hình sai.

Điều tra theo request ID, user/session ở mức được phép, origin quyết định, thời điểm, policy version và trạng thái nghiệp vụ. Không đơn giản tắt CSRF protection để xử lý sự cố.

### 22.3. Hiệu năng và availability

CSRF validation có thể rất rẻ nếu token gắn session và middleware tối ưu. Tuy vậy, phát token/phụ thuộc session store có thể gây tải hoặc lỗi:
- Giới hạn payload và token length trước khi parse/verify;
- Không tính HMAC trên input không giới hạn;
- Cache đúng scope và rotation policy;
- Nếu session/token store không có sẵn, **không mặc định Permit** với state-changing request;
- Tránh retry token endpoint/middleware vô hạn gây thêm sự cố.

## 23. Ma trận kiểm thử cần có

| Trường hợp | Cookie có thể được gửi? | Kết quả mong muốn |
| --- | --- | --- |
| Same-origin browser, session hợp lệ, CSRF token đúng | Có theo cookie policy | Cho tiếp tục **nếu** đủ authz và input hợp lệ. |
| Cross-origin không được tin, có cookie nhưng thiếu token | Phụ thuộc SameSite/ngữ cảnh | Không có side effect. |
| Cross-site form POST vào endpoint nhận URL-encoded | Phụ thuộc SameSite | Bị chặn bởi lớp CSRF cần thiết. |
| Cross-site top-level GET vào endpoint chỉ đọc | Lax có thể gửi cookie | Không có mutation nghiệp vụ, dữ liệu không bị đọc trái phép bởi origin ngoài. |
| Cross-site GET vào endpoint từng có tác dụng phụ | Lax có thể gửi cookie | Endpoint cần được sửa để GET safe; không chấp nhận mutation. |
| Same-site nhưng cross-origin từ subdomain không tin | SameSite có thể cho cookie | Bị Origin allowlist/CSRF token chặn. |
| Cross-origin frontend hợp lệ dùng cookie và custom CSRF header | Có nếu credentials/cookie policy cho phép | Preflight + actual request hoạt động, token được kiểm. |
| CORS cho phép tùy ý mọi Origin có credentials | Có thể | Test phát hiện **cấu hình không an toàn**. |
| Cookie session có HttpOnly nhưng không có CSRF token | Cookie vẫn có thể tự gửi | Không được coi HttpOnly là đủ bảo vệ. |
| Request không có Origin/Fetch Metadata | Tùy client/browser | Dùng policy fallback hoặc từ chối, không auto-Permit. |
| CSRF token của session A gửi cùng cookie session B | Cookie B hợp lệ | Token mismatch → không side effect. |
| Token bị sửa, hết hạn hoặc sai format | Có thể | Từ chối với lỗi ổn định, không log token. |
| Refresh cookie endpoint được gọi từ origin ngoài | Có thể | Không rotate/cấp token trái policy. |
| Login/OAuth callback thiếu state/không khớp | Cookie tùy flow | Không gắn phiên/tài khoản sai. |
| WebSocket handshake từ Origin không tin | Có thể | Không mở kênh có quyền chỉ vì cookie. |
| Backend dùng Bearer token, không dùng cookie | Không theo mô hình browser cookie | Không bắt CSRF token tùy tiện, vẫn authn/authz. |

Ma trận phân biệt **khả năng cookie được gửi** và **quyết định server**: hành vi browser phụ thuộc version, SameSite, ngữ cảnh request, cookie partitioning, domain và third-party cookie policy. Bộ test cần dùng browser tự động thực tế trong môi trường có **hai origin hoặc hai site rõ ràng**; test unit middleware không thay thế được kiểm thử request browser thực.

## 24. Tiêu chí chấp nhận Given–When–Then

### AC-01 — Cross-site form không thể thay đổi địa chỉ

```gherkin
Given người dùng đã đăng nhập vào Shipping API bằng session cookie
And endpoint đổi địa chỉ yêu cầu chứng cứ CSRF hợp lệ
When trang không đáng tin khởi tạo form POST cross-site tới endpoint
Then API không thay đổi địa chỉ chỉ vì cookie được browser đính kèm
And request thiếu/không hợp lệ CSRF token bị từ chối theo hợp đồng
```

### AC-02 — Cookie HttpOnly không thay thế CSRF token

```gherkin
Given session cookie có Secure và HttpOnly
And browser có thể gửi cookie khi request phù hợp phạm vi
When một request state-changing không có CSRF proof hợp lệ
Then server từ chối thao tác
And không coi HttpOnly là bằng chứng request có ý định hợp lệ
```

### AC-03 — SameSite Lax không cho phép GET có side effect

```gherkin
Given ứng dụng dùng session cookie SameSite=Lax
When browser thực hiện top-level navigation cross-site tới một GET endpoint
Then endpoint GET không làm thay đổi cài đặt, thanh toán hoặc xóa dữ liệu
And các thao tác ghi chỉ qua method và cơ chế bảo vệ thích hợp
```

### AC-04 — Same-site subdomain không mặc nhiên đáng tin

```gherkin
Given https://untrusted.example.com và https://api.example.com là same-site nhưng khác origin
And chỉ https://app.example.com được phép thực hiện thao tác cookie-authenticated
When trang untrusted gửi request ghi tới API
Then server không cấp quyền chỉ vì Sec-Fetch-Site là same-site
And Origin/CSRF proof theo chính sách phải được kiểm trước side effect
```

### AC-05 — Token phải gắn đúng session

```gherkin
Given CSRF token T được cấp cho session A
And browser có session cookie hợp lệ của session B
When client gửi thao tác ghi với cookie B và token T
Then API từ chối request vì token không hợp lệ với session B
And không commit tác dụng phụ
```

### AC-06 — Origin thiếu không được tự động Permit

```gherkin
Given một endpoint browser-session yêu cầu kiểm nguồn hoặc CSRF proof
When request ghi không có Origin và không có bằng chứng thay thế được chấp nhận
Then API không cho thao tác đi qua bằng một mặc định cho phép
And trả lỗi theo chính sách đã công bố
```

### AC-07 — CORS không thay thế kiểm tra CSRF

```gherkin
Given API không cho origin ngoài đọc response bằng CORS
When origin ngoài submit form HTML có thể tới endpoint ghi
Then server vẫn kiểm tra CSRF trước khi thay đổi dữ liệu
And không coi browser không đọc được response là chứng cứ an toàn
```

### AC-08 — Frontend hợp lệ khác origin vẫn hoạt động

```gherkin
Given frontend tin cậy tại https://app.example.com
And API tại https://api.example.com cho phép credentialed CORS đúng origin
When frontend gửi PATCH với session hợp lệ và X-CSRF-Token đúng
Then browser có thể hoàn tất preflight và actual request theo CORS
And server kiểm tra token, quyền đối tượng và dữ liệu trước khi ghi
```

### AC-09 — CORS wildcard không được dùng với credentialed response

```gherkin
Given API phục vụ session-authenticated frontend
When deployment cấu hình Access-Control-Allow-Credentials true
Then policy không cấu hình Access-Control-Allow-Origin * cho credentialed access
And chỉ origin đáng tin trong allowlist được expose response
```

### AC-10 — JSON-only endpoint từ chối đường form không có bảo vệ

```gherkin
Given endpoint thay đổi trạng thái chỉ chấp nhận application/json
And client cần CSRF token theo hợp đồng
When request được gửi với Content-Type application/x-www-form-urlencoded không có token
Then API không parse request thành thao tác ghi trái quy tắc
And không dựa vào việc CORS preflight vắng mặt để cho phép
```

### AC-11 — Login callback chống nhầm phiên

```gherkin
Given client tạo OAuth authorization request với state S gắn phiên
When callback mang state khác S
Then client từ chối gắn kết quả ủy quyền vào phiên hiện tại
And không coi SameSite cookie là thay thế của state validation
```

### AC-12 — Refresh cookie không bị lạm dụng từ nguồn ngoài

```gherkin
Given endpoint refresh token nhận refresh credential qua cookie
When trang không được tin kích hoạt refresh request ngoài chính sách
Then endpoint không rotate hoặc cấp token cho request không đủ bằng chứng nguồn
And không expose token response cho origin không được phép
```

### AC-13 — Backend Bearer không bị bắt giả lập browser

```gherkin
Given một endpoint machine-to-machine chỉ nhận Bearer access token trong Authorization
And không dùng ambient cookie credentials cho endpoint này
When backend được xác thực gọi API không có Origin hoặc CSRF token
Then API đánh giá theo bearer authentication và authorization contract
And không từ chối vô điều kiện chỉ vì thiếu browser CSRF header
```

### AC-14 — Session đổi làm token cũ mất hiệu lực theo policy

```gherkin
Given CSRF token T gắn với session trước đăng nhập
And ứng dụng rotate session sau login
When client gửi thao tác ghi dùng token T cũ
Then API xử lý theo quy tắc invalidation đã công bố
And không coi token cũ tự hợp lệ với session mới khi policy yêu cầu ràng buộc
```

### AC-15 — WebSocket không tự tin Origin vì có cookie

```gherkin
Given WebSocket endpoint sử dụng session cookie để xác thực
When browser từ một Origin không được phép mở kết nối
Then server từ chối kết nối có quyền theo chính sách Origin
And không dựa vào CORS cho fetch để bảo vệ WebSocket
```

### AC-16 — Lỗi CSRF không tạo side effect trước khi trả lỗi

```gherkin
Given request tạo vận đơn thiếu CSRF token hợp lệ
When API trả 403 với code CSRF_VALIDATION_FAILED
Then không có vận đơn, event hoặc background job nào được tạo từ request đó
And log không chứa raw session/CSRF token
And requestId hỗ trợ điều tra trong phạm vi quyền
```

## 25. Bài thực hành: quản trị đơn hàng bằng cookie phiên

**Bối cảnh:** Nền tảng thương mại có kiến trúc:
- Frontend quản trị tại `https://admin.shop.example`.
- BFF/API tại `https://api.shop.example`.
- Người dùng đăng nhập qua session cookie `__Host-session`.
- Một subdomain `https://help.shop.example` do đội hỗ trợ quản lý, trong đó có nội dung HTML do khách hàng gửi và có thể bị chèn script.
- API machine-to-machine dành cho hãng giao hàng tại `https://api.shop.example/v1/integrations/*`, dùng Bearer token riêng, không dùng session cookie của browser.

Một số endpoint:

```text
GET   /v1/orders?limit=20
GET   /v1/orders/{id}
POST  /v1/orders
PATCH /v1/orders/{id}
POST  /v1/orders/{id}/refund
POST  /auth/login
POST  /auth/logout
POST  /auth/refresh
GET   /auth/csrf
POST  /v1/integrations/carrier-status
```

### 25.1. Yêu cầu thực hành

1. Xác định endpoint **có side effect** và nhóm endpoint sử dụng browser session cookie.
2. Vẽ threat model cho website `https://attacker.test` và subdomain `https://help.shop.example`, giải thích vì sao SameSite không đối xử hai nguồn như nhau.
3. Đề xuất cookie session gồm `Secure`, `HttpOnly`, `SameSite`, `Path` và khả năng dùng prefix `__Host-`; giải thích đánh đổi với login cross-site.
4. Chọn chiến lược anti-CSRF cho BFF: synchronizer token hoặc signed double-submit ràng buộc session; chỉ rõ nơi cấp, cách client gửi và cách server kiểm.
5. Viết cấu hình Origin allowlist cho `https://admin.shop.example`; không mặc định tin toàn bộ `*.shop.example`.
6. Định nghĩa Fetch Metadata policy cho endpoint ghi; xử lý header thiếu/null bằng quy tắc fallback, không tự Permit.
7. Viết preflight và actual response CORS cho frontend khác origin có credential, giải thích khi nào browser không gửi actual request.
8. Chỉ ra lỗ hổng nếu `GET /v1/orders/{id}/refund` thực hiện hoàn tiền và nếu API chấp nhận `text/plain` chứa JSON.
9. Thiết kế bảo vệ riêng cho `/auth/login`, `/auth/logout` và `/auth/refresh`; liên kết với OAuth state nếu đăng nhập liên kết.
10. Giải thích vì sao endpoint machine-to-machine dùng Bearer token **không cần giả lập CSRF token của trình duyệt**, nhưng vẫn cần authentication, authorization, rate limit và validation.
11. Viết ba bài test bằng browser automation với nguồn same-origin, cross-site, same-site cross-origin.
12. Thiết kế log và Problem Details cho lỗi CSRF mà không lộ credential hoặc thông tin tài khoản khác.

### 25.2. Gợi ý kiến trúc

```mermaid
sequenceDiagram
    autonumber
    participant F as Browser admin.shop.example
    participant B as BFF api.shop.example
    participant S as Session / CSRF store
    participant O as Order Service
    F->>B: GET /auth/csrf với session cookie
    B->>S: Xác minh session và cấp CSRF token gắn session
    S-->>B: Token bảo vệ
    B-->>F: 200 + token, Cache-Control no-store, CORS allowlist
    F->>B: PATCH /v1/orders/{id} + cookie + Origin + X-CSRF-Token
    B->>B: Kiểm Origin, Fetch Metadata, token và session
    B->>O: Thao tác đã xác thực và phân quyền
    O-->>B: Kết quả
    B-->>F: 200/204 hoặc lỗi contract
```

Nếu BFF không thể xác minh CSRF token, **không phát thao tác cập nhật sang Order Service**. Nếu browser nhận lỗi do token hết hạn, app có thể lấy token mới rồi yêu cầu người dùng thực hiện lại theo contract; với lệnh có tác dụng phụ, không tự replay mù quáng khi kết quả trước đó chưa xác định. **CSRF protection không thay thế idempotency hay trạng thái nghiệp vụ có thẩm quyền.**

### 25.3. Câu hỏi mở rộng

Khi đội hỗ trợ yêu cầu tích hợp portal trên một domain hoàn toàn khác, có nên đổi session cookie thành `SameSite=None` để mọi iframe/request hoạt động? Trước khi quyết định, hãy xem:
- Third-party cookie restrictions và khả năng sử dụng session;
- Origin allowlist và khả năng rò CSRF token;
- Cơ chế kết nối/ủy quyền độc lập thay vì chia sẻ browser session rộng;
- Clickjacking/`frame-ancestors` nếu nhúng giao diện;
- CORS, CSRF, session fixation và logout;
- Phạm vi tenant/quyền riêng tư;
- Mức độ tương thích trên các browser được hỗ trợ.

Không thay đổi một cookie flag chỉ vì “trình duyệt chặn request” mà chưa xác định **vấn đề CORS, SameSite, auth hay CSRF**.

## 26. Những hiểu lầm thường gặp

| Hiểu lầm | Điều có thể sai | Cách hiểu đúng |
| --- | --- | --- |
| “CSRF là lấy cắp cookie.” | Kẻ tấn công có thể không biết cookie vẫn gây side effect. | CSRF lạm dụng việc browser tự gửi credential. |
| “Cookie có HttpOnly nên hết CSRF.” | Browser vẫn tự gửi cookie. | HttpOnly chống đọc cookie từ JS, không xác minh ý định request. |
| “CORS đã chặn mọi request từ origin ngoài.” | Form simple request vẫn có thể được gửi. | CORS không thay anti-CSRF; việc đọc response khác việc gửi request. |
| “API chỉ trả JSON nên không có CSRF.” | Endpoint vẫn có thể nhận form hoặc request cross-origin hợp lệ. | Kiểm content type, CSRF, Origin và đường xử lý thực tế. |
| “SameSite=Lax ngăn mọi CSRF.” | Top-level GET, browser defaults và same-site subdomain vẫn là rủi ro. | Dùng nhiều lớp, GET phải safe. |
| “SameSite=Strict chặn subdomain độc hại.” | Subdomain cùng scheme/site thường là same-site. | Kiểm **origin đáng tin**, không chỉ site. |
| “Same-origin và same-site giống nhau.” | Hai subdomain khác origin nhưng thường cùng site. | Phân biệt scheme/host/port với schemeful registrable domain. |
| “Có X-CSRF-Token header là đủ.” | Header có thể sai, cố định hoặc không gắn session. | Xác minh token thực và session binding. |
| “Double-submit so hai chuỗi bằng nhau luôn an toàn.” | Cookie injection/không ràng buộc session có thể bị lợi dụng. | Ưu tiên signed/session-bound token hoặc synchronizer pattern. |
| “CSRF token đặt trong URL cho dễ debug.” | URL/log/referrer có thể lộ token. | Dùng body/header và redaction. |
| “Origin thiếu thì tự cho qua.” | Client/browser request không kiểm chứng nguồn được Permit. | Chính sách fallback rõ hoặc từ chối cho thao tác nhạy cảm. |
| “Referer luôn có và luôn đúng.” | Có thể bị lược bỏ/cắt, chứa PII. | Dùng như tín hiệu bổ sung và parse/allowlist chuẩn. |
| “Sec-Fetch-Site same-site tức tin cậy.” | Subdomain không đáng tin vẫn same-site. | Phối hợp Origin/token, phân biệt trust domain. |
| “Bearer token trong cookie không có CSRF.” | Credential vẫn tự đi với browser request. | Kiểm theo vị trí lưu và cơ chế gửi, không theo tên token. |
| “OAuth state bảo vệ mọi PATCH dùng cookie.” | State bảo vệ luồng authorization callback, không phải mọi API. | Dùng CSRF protection riêng cho endpoint state-changing. |
| “BFF giấu access token thì miễn CSRF.” | Browser vẫn gửi session cookie tới BFF. | BFF endpoint ghi cần CSRF protection. |
| “GET được dùng để xóa vì dễ link.” | Browser/navigation/crawler có thể kích hoạt. | GET safe; ghi bằng method và xác minh phù hợp. |
| “Lỗi CSRF cứ trả 500.” | Client hiểu nhầm server malfunction. | Mã 4xx phù hợp, Problem Details và request ID. |
| “Chặn CSRF có nghĩa không cần authorization.” | User có thể sửa object tenant khác với request hợp lệ. | CSRF và object-level authorization là các lớp độc lập. |
| “Thấy nhiều 403 thì tắt CSRF middleware.” | Làm mất ranh giới chống giả mạo. | Chẩn đoán cookie/Origin/rotation/CORS trước khi thay đổi policy. |

## 27. Checklist trước khi công bố API sử dụng cookie

- [ ] Đã phân loại endpoint nhận **ambient credentials** và endpoint chỉ nhận Bearer token chủ động.
- [ ] Đã xác định mọi action **có side effect**, kể cả login, logout, refresh, method override và job bất đồng bộ.
- [ ] GET/HEAD safe theo ngữ nghĩa; không ẩn mutation trong navigation.
- [ ] Cookie session có phạm vi host, Path, Secure, HttpOnly, SameSite phù hợp và expiry/rotation được quản lý.
- [ ] Không phụ thuộc vào SameSite mặc định của browser; hiểu giới hạn Lax/Strict/None và third-party cookie.
- [ ] Phân biệt **same-origin** với **same-site**, không mặc định tin mọi subdomain.
- [ ] Với browser cookie-authenticated writes, có **anti-CSRF proof** phù hợp và được kiểm trước side effect.
- [ ] CSRF token đủ entropy, không dự đoán được, gắn session/context đúng, không xuất hiện trong URL/log.
- [ ] Nếu dùng double-submit, có session binding/MAC đáng tin hoặc mô hình bảo vệ tương đương; tránh naive equality.
- [ ] Origin allowlist dùng scheme/host/port chính xác; không so substring/hậu tố sai.
- [ ] Origin/Referer thiếu hoặc null có policy rõ; không auto-Permit cho thao tác nhạy cảm.
- [ ] Fetch Metadata được dùng như tín hiệu bổ sung; kiểm same-site subdomain và fallback khi header vắng.
- [ ] CORS allowlist chính xác với credentials; không reflection tùy tiện hay wildcard credentialed response.
- [ ] Preflight/custom headers chỉ được coi là lớp hỗ trợ khi endpoint không có đường form/content type bypass.
- [ ] Gateway và service thống nhất method hiệu lực, parser, content type và chỗ enforcement.
- [ ] Cookie-authenticated BFF có bảo vệ CSRF dù OAuth token nằm phía server.
- [ ] Login/logout/refresh và OAuth/OIDC callback có cơ chế bảo vệ đúng luồng.
- [ ] WebSocket dùng cookie được kiểm Origin và quyền theo message/kênh.
- [ ] Session auth, CSRF, validation, tenant/object authorization và idempotency được thực thi độc lập.
- [ ] Mọi CSRF failure chặn side effect và trả lỗi contract ổn định; không tiết lộ token/secret.
- [ ] Có log request ID, route template và category lỗi; không log raw session cookie, access/refresh/CSRF token.
- [ ] Có browser tests qua nguồn same-origin, same-site cross-origin, cross-site, với SameSite và CORS thực tế.
- [ ] Kiểm thử token sai session, rỗng, hết hạn, Origin null, preflight, GET unsafe, login callback và WebSocket.
- [ ] Đã đánh giá độ trễ, session store availability, token rotation và tác động khi browser/cookie policy thay đổi.
- [ ] Thay đổi origin, cookie flags, CSRF header hoặc login flow được quản trị như thay đổi hợp đồng tích hợp.

**Ghi nhớ:** CSRF xảy ra khi một request không đáng tin **mượn được credential mà trình duyệt tự gửi** để gây tác dụng phụ. **SameSite**, **SOP**, **CORS**, **Origin/Referer**, **Fetch Metadata** và **CSRF token** không có cùng chức năng; chúng cần được kết hợp theo threat model, nhất là khi frontend và API khác origin nhưng cùng site. Một API dùng cookie phải đảm bảo rằng **request ghi chỉ được thực hiện sau khi chứng minh phiên, nguồn/ý định và quyền trên tài nguyên đều hợp lệ**; đồng thời xử lý khác biệt giữa browser, backend, login và xử lý bất đồng bộ để giữ bảo mật, độ tin cậy, hiệu năng và khả năng tương thích.
