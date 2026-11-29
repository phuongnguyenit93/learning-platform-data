# CSRF và mối liên hệ với cookie được trình duyệt tự gửi

## 1. Khi request có cookie hợp lệ nhưng hành động không do người dùng chủ ý

**Cross-Site Request Forgery (CSRF)** là tình huống một trang hoặc nguồn không đáng tin khiến trình duyệt của người đang đăng nhập gửi request đến ứng dụng khác. Nếu ứng dụng chỉ dựa vào thông tin xác thực được trình duyệt tự đính kèm mà không xác nhận tính hợp lệ của **nguồn và ý định thực hiện thao tác**, request giả mạo có thể làm thay đổi dữ liệu với quyền của người dùng.

Ví dụ người dùng có phiên tại `https://portal.example.test`. Một trang khác mở trong cùng trình duyệt khiến browser gửi `POST` tới `/account/preferences` trên portal. Nếu cookie phiên vẫn được browser gắn vào request và server không có cơ chế chống CSRF, server có thể hiểu đó là hành động hợp lệ của người dùng.

CSRF liên quan trực tiếp tới hành trình **HTTP request-response**:

1. Server xác thực người dùng và trả response có `Set-Cookie`.
2. Browser lưu cookie theo scope và thuộc tính của nó.
3. Khi gửi request tiếp theo tới một địa chỉ phù hợp, browser có thể tự thêm `Cookie` vào header.
4. Server nhìn cookie để liên kết request với phiên đã đăng nhập.
5. Nếu request thay đổi trạng thái mà không được kiểm tra nguồn/CSRF token, **cookie hợp lệ bị nhầm thành sự đồng ý của người dùng**.

Trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, bài này kết nối URL, method, status code, header, body, phiên giao thức và kết nối với bài toán bảo mật cookie: cùng một request HTTP có thể hợp lệ về cú pháp, được xác thực về phiên, nhưng **không hợp lệ về ý định thao tác**.

Sau bài học, bạn có thể:

- Giải thích vì sao cookie được trình duyệt tự gửi tạo điều kiện cho CSRF.
- Phân tích ảnh hưởng của `SameSite`, `Secure`, `HttpOnly`, `Domain` và `Path`.
- Phân biệt **same-origin**, **same-site** và **cross-site**; hiểu vì sao CORS không phải cơ chế chống CSRF đầy đủ.
- Thiết kế bảo vệ bằng CSRF token, kiểm tra `Origin`/`Referer`, Fetch Metadata và API contract đúng method.
- Đọc request/response, phát hiện rủi ro và kiểm thử trong môi trường cô lập.

## 2. Cookie là dữ liệu xác thực được browser tự đính kèm

HTTP ở mức giao thức không tự giữ phiên đăng nhập. Ứng dụng thường duy trì session bằng cookie. Một response sau khi đăng nhập có thể chứa:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Length: 0
```

Browser lưu cookie. Khi truy cập tài nguyên thỏa điều kiện cookie, browser tự thêm header:

```http
GET /dashboard HTTP/1.1
Host: portal.example.test
Cookie: __Host-session=opaque-session-id
Accept: text/html
```

Ứng dụng dùng giá trị session ID để tra phiên hiện hành, xác định user và quyền. **Header `Cookie` cho biết browser đang gửi credential**, nhưng bản thân nó không chứng minh ai đã khiến browser thực hiện thao tác.

Điểm khác biệt giữa hai việc:

- **Xác thực:** request gắn với phiên hoặc danh tính nào?
- **Chống CSRF:** request có xuất phát từ luồng tương tác được phép theo chính sách ứng dụng hay không?

Một endpoint có thể đạt xác thực, phân quyền nghiệp vụ và vẫn mắc CSRF nếu thiếu kiểm soát request mang credential tự động.

### Thuộc tính cookie và tác dụng thực tế

| Thuộc tính | Ý nghĩa chính | Liên quan CSRF |
| --- | --- | --- |
| `Secure` | Chỉ gửi cookie qua kết nối an toàn theo quy tắc browser, thường HTTPS. | Bảo vệ đường truyền cookie; không chứng minh request là do user chủ ý. |
| `HttpOnly` | JavaScript phía client không đọc cookie bằng `document.cookie`. | Hạn chế một số cách lấy cookie; browser vẫn có thể tự gửi cookie, nên **không ngăn CSRF**. |
| `SameSite=Strict` | Chỉ gửi cookie trong ngữ cảnh same-site theo quy tắc browser. | Giảm mạnh việc gắn cookie trong request từ site khác; có thể ảnh hưởng luồng điều hướng hợp lệ. |
| `SameSite=Lax` | Gửi trong ngữ cảnh same-site và một số điều hướng top-level cross-site dùng method an toàn. | Giảm CSRF qua form POST cross-site nhưng **không đủ** khi GET làm thay đổi trạng thái. |
| `SameSite=None` | Cho phép dùng cookie trong ngữ cảnh cross-site khi được browser cho phép; yêu cầu `Secure` trong browser hiện đại. | Cần biện pháp CSRF rõ ràng nếu ứng dụng dùng cookie xác thực. |
| `Domain` | Phạm vi domain nhận cookie; bỏ `Domain` tạo host-only cookie. | Cookie rộng cho subdomain làm tăng phạm vi tin cậy và nguy cơ bị ảnh hưởng bởi subdomain không tin cậy. |
| `Path` | Giới hạn đường dẫn đích mà cookie được gửi. | Giúp giới hạn phạm vi gửi, **không phải ranh giới bảo mật đáng tin cậy giữa các ứng dụng**. |
| `Max-Age` / `Expires` | Thời hạn tồn tại. | Hạn chế thời gian hiệu lực nhưng không xác minh ý định cho từng thao tác. |

Prefix `__Host-` yêu cầu cookie có `Secure`, `Path=/` và **không có `Domain`** ở browser hỗ trợ prefix; đây là cách giảm sai cấu hình scope. Prefix không tự bổ sung kiểm tra CSRF. Chú ý `HttpOnly` độc lập với `SameSite`: cookie không đọc được bằng JavaScript vẫn được trình duyệt đính kèm nếu điều kiện gửi cookie cho phép.

## 3. Luồng CSRF qua một form HTML

Giả sử ứng dụng thử nghiệm `portal.example.test` cung cấp endpoint đổi giao diện:

```http
POST /account/preferences HTTP/1.1
Host: portal.example.test
Content-Type: application/x-www-form-urlencoded
Cookie: __Host-session=opaque-session-id

theme=dark
```

Endpoint thực hiện đổi sở thích dựa trên cookie session. Một trang ở site khác `other.example.test` có thể chứa form **minh họa trong môi trường thử nghiệm**:

```html
<form action="https://portal.example.test/account/preferences" method="post">
  <input type="hidden" name="theme" value="dark">
  <button type="submit">Xem ví dụ gửi form</button>
</form>
```

Khi user kích hoạt form, browser có thể gửi request tới portal. Trang ngoài không cần biết giá trị cookie; browser quyết định gửi cookie theo `Domain`/`Path`/`Secure`/`SameSite` và chính sách quyền riêng tư của nó.

Nếu session cookie có `SameSite=None; Secure` và browser cho phép cookie trong ngữ cảnh đó, request có thể tới server với cookie phiên hợp lệ. Khi endpoint không kiểm tra CSRF token hoặc nguồn request, sở thích của user bị thay đổi.

```text
Người dùng đã đăng nhập vào portal.example.test
    │
    │ browser đang giữ session cookie
    ▼
Người dùng mở trang ở site khác
    │
    │ trang khác tạo form POST tới portal.example.test
    ▼
Browser quyết định gắn Cookie theo cookie policy
    │
    │ POST /account/preferences
    │ Cookie: __Host-session=...
    ▼
Portal: xác thực session hợp lệ
    │
    ├─ Có bảo vệ CSRF → từ chối nguồn/token không hợp lệ
    │
    └─ Không bảo vệ → có thể đổi dữ liệu dù user không định làm
```

**Điều kiện cần nhấn mạnh:** không phải mọi cross-site request đều gửi cookie. `SameSite`, cấu hình `fetch`, cookie jar và các biện pháp chặn third-party cookie có thể ngăn việc đính kèm. Ví dụ trên mô tả một **kịch bản khi cookie thực sự được gửi**, không phải hành vi bắt buộc trong mọi trình duyệt.

### Vì sao trang ngoài không cần đọc response?

Same-Origin Policy (SOP) hạn chế JavaScript từ một origin đọc dữ liệu response của origin khác. Nhưng HTML form hoặc một số tài nguyên web vẫn có thể **khởi tạo request** tới origin khác. Nếu request làm thay đổi trạng thái, hậu quả xảy ra trên server **trước khi** vấn đề đọc response được đặt ra.

Một CSRF thành công có thể chỉ trả `303 See Other` hoặc `403` mà trang ngoài không đọc được body. CORS/SOP và CSRF bảo vệ các ranh giới khác nhau.

## 4. Phân biệt origin, site và nơi cookie được gửi

### Origin được xác định như thế nào?

Origin của URL thường là bộ ba:

```text
scheme + hostname + port
```

Ví dụ:

| URL A | URL B | Same-origin? | Ghi chú |
| --- | --- | --- | --- |
| `https://app.example.test/a` | `https://app.example.test/b` | Có | Cùng scheme, host và port mặc định. |
| `https://app.example.test` | `http://app.example.test` | Không | Khác scheme. |
| `https://app.example.test` | `https://api.example.test` | Không | Khác hostname. |
| `https://app.example.test:443` | `https://app.example.test:8443` | Không | Khác port. |

### Same-site là khái niệm khác

Cookie `SameSite` đánh giá **site**, trong browser hiện đại thường dựa trên **scheme cùng registrable domain** (schemeful same-site), chứ không yêu cầu host và port hoàn toàn giống. Ví dụ `https://app.example.test` và `https://api.example.test` có thể **same-site nhưng cross-origin** nếu cùng registrable domain `example.test`.

Điều đó tạo ra giới hạn quan trọng: một subdomain bị kiểm soát hoặc cấu hình thiếu tin cậy vẫn có thể sinh request **same-site** tới ứng dụng khác. Vì thế chỉ đặt `SameSite=Lax`/`Strict` chưa đủ nếu tổ chức có các subdomain không đáng tin cậy.

Sơ đồ tư duy:

```text
Same-origin:
  cùng scheme + hostname + port

Same-site:
  cùng scheme + registrable domain
  (có thể khác subdomain hoặc port)

Cross-site:
  khác site theo cách browser đánh giá
```

### Không nhầm với Domain của cookie

Cookie host-only cho `portal.example.test` không tự được gửi tới `other.example.test`. Nhưng trang khác **không cần nhận cookie** để tạo request tới `portal.example.test`; browser có thể gửi cookie tới **đích portal**. Đó chính là lý do mô hình CSRF khác với việc đánh cắp cookie.

## 5. SameSite hỗ trợ chống CSRF như thế nào?

### `SameSite=Strict`

Giảm việc đính kèm cookie ở request khởi nguồn cross-site, kể cả trường hợp người dùng nhấp link từ site khác đến ứng dụng. Có thể gây bất tiện cho các luồng đi từ email, trang tìm kiếm, hệ thống đối tác hoặc xác thực liên site nếu ứng dụng dựa vào cookie ngay trong request đầu tiên.

### `SameSite=Lax`

Thích hợp với nhiều session web vì thường cho phép cookie ở **điều hướng top-level dùng method an toàn**, đặc biệt GET, đồng thời hạn chế form POST cross-site. Tuy vậy:

- Nếu ứng dụng cho **GET thay đổi trạng thái**, một link top-level từ site khác vẫn có thể kích hoạt thao tác với cookie.
- Một số browser có chính sách mặc định đặc thù đối với cookie **không khai báo SameSite**, bao gồm giai đoạn nới lỏng cho một số POST top-level mới tạo. Vì thế nên khai báo `SameSite` tường minh và kiểm thử trên browser mục tiêu.
- Same-site **không đồng nghĩa same-origin**; subdomain cùng site có thể mang rủi ro riêng.

### `SameSite=None`

Dành cho trường hợp thực sự cần cookie trong ngữ cảnh cross-site, ví dụ một số thành phần nhúng hoặc tích hợp. Cookie phải có `Secure` theo yêu cầu của browser hiện đại. Các hạn chế third-party cookie của browser vẫn có thể làm cookie không được gửi. Đối với endpoint thay đổi trạng thái, cần **CSRF token và kiểm soát nguồn**, không lấy việc một browser hiện tại chặn third-party cookie làm biện pháp phòng thủ chính.

### Bảng quyết định minh họa

| Ngữ cảnh request | Strict | Lax khai báo tường minh | None + Secure |
| --- | --- | --- | --- |
| Điều hướng/request same-site | Thường gửi nếu các điều kiện cookie khác thỏa | Thường gửi | Thường gửi |
| Nhấp link top-level cross-site đến GET | Không gửi trong request cross-site đầu | Thường gửi | Có thể gửi |
| Form POST top-level cross-site | Không gửi | Thường không gửi | Có thể gửi |
| Request cross-site trong iframe/subresource | Không gửi | Không gửi | Có thể gửi, tùy hạn chế cookie của browser |

Bảng giản lược để học tư duy. Browser, chính sách cookie, redirect chain, bối cảnh điều hướng và phiên bản triển khai có thể tạo khác biệt. Kết luận bảo mật phải dựa trên **request thực tế browser gửi** và cấu hình ứng dụng.

## 6. HTTP method, body và sự nhầm lẫn về thao tác an toàn

Theo ngữ nghĩa HTTP, các method như `GET` và `HEAD` được xem là **safe**: caller không yêu cầu server thực hiện thay đổi trạng thái có chủ ý. `POST`, `PUT`, `PATCH`, `DELETE` thường gắn với thao tác thay đổi dữ liệu và cần kiểm soát nguồn/CSRF nếu xác thực bằng credential tự gửi.

### Anti-pattern: GET làm thay đổi trạng thái

```http
GET /account/notifications/disable HTTP/1.1
Host: portal.example.test
Cookie: __Host-session=opaque-session-id
```

Nếu request GET này tắt thông báo, trang bên ngoài có thể khiến browser truy cập URL bằng điều hướng hoặc cách nhúng tài nguyên; cookie `SameSite=Lax` có thể được gửi trong top-level navigation. Ngoài CSRF, GET có side effect còn tạo rủi ro với crawler, prefetch, cache và retry.

**Cách đúng:** dùng method phản ánh thao tác, ví dụ `POST /account/notifications/disable`, và xác minh CSRF token hoặc chính sách nguồn trước khi thay đổi dữ liệu.

### Anti-pattern: chỉ nhìn Content-Type để xác nhận "AJAX an toàn"

Một form HTML có thể gửi `application/x-www-form-urlencoded`, `multipart/form-data` hoặc `text/plain`. Các request này có thể được trình duyệt tạo mà không cần một bước CORS preflight kiểu request có header tùy biến. Nếu server xử lý biến thể content type quá rộng hoặc tự diễn giải body thiếu nhất quán, việc "endpoint chủ yếu nhận JSON" chưa đủ chứng minh an toàn.

Đối với JSON API có credential dạng cookie, hãy yêu cầu `Content-Type` đúng với hợp đồng API và vẫn dùng biện pháp chống CSRF. Đừng coi mỗi mình preflight/CORS là bằng chứng user đã đồng ý.

### Redirect sau POST

Một response hợp lệ có thể là:

```http
HTTP/1.1 303 See Other
Location: /account/preferences
Cache-Control: no-store
Content-Length: 0
```

`303` giúp thực hiện Post/Redirect/Get. Nhưng **redirect xảy ra sau request POST**, nên không thay thế việc xác minh CSRF **trước khi ghi thay đổi**.

## 7. Vì sao CORS và Same-Origin Policy không đủ chống CSRF?

CORS quyết định liệu JavaScript ở origin này có được **đọc response** hoặc thực hiện một số cross-origin request phức tạp theo chính sách server hay không. Các form HTML cross-origin truyền thống vẫn có thể gửi request với method và content type cho phép mà không cần CORS preflight.

So sánh:

| Cơ chế | Câu hỏi được giải quyết | Giới hạn đối với CSRF |
| --- | --- | --- |
| Same-Origin Policy | Script origin A có được truy cập dữ liệu/DOM của origin B không? | Không ngăn mọi cách browser tạo request đến origin B. |
| CORS | Server B cho phép script origin A đọc response và thực hiện request nhất định không? | Không đảm bảo request đơn giản không được gửi; không xác thực ý định user. |
| SameSite cookie | Cookie có được gửi ở ngữ cảnh same-site/cross-site tương ứng không? | Giảm bề mặt, nhưng không bảo vệ mọi luồng, đặc biệt same-site cross-origin hoặc GET side effect. |
| CSRF token | Request thay đổi trạng thái có bằng chứng thuộc luồng được server cấp phép không? | Cần triển khai và lưu token đúng, chống replay/tiêm token theo threat model. |
| Origin/Referer validation | Request có đến từ nguồn nằm trong policy không? | Có thể thiếu header ở một số client/bối cảnh; cần xử lý rõ ràng khi thiếu. |
| Fetch Metadata | Browser mô tả request bắt nguồn từ same-origin/same-site/cross-site không? | Hỗ trợ chặn request không tin cậy, nhưng tùy hỗ trợ browser và không tự bảo vệ trước subdomain cùng site. |

### Điểm cần nhớ về `fetch`

Một lệnh JavaScript `fetch` tới **origin khác** thường dùng `credentials: "same-origin"` mặc định nên không tự gửi cookie của origin đích; `credentials: "include"` yêu cầu cho phép credentials nhưng vẫn chịu quy tắc SameSite và cookie policy. Trong khi đó, form HTML điều hướng có cơ chế gửi credential riêng theo cookie policy. Vì thế **không thể đánh đồng** mọi request cross-origin với nhau.

Ngoài ra, request có header tùy biến như `X-CSRF-Token` thường yêu cầu preflight trong cross-origin Fetch/XHR. Điều này bổ sung rào cản nhưng chỉ hữu ích khi server thực sự **kiểm tra giá trị token**, CORS không mở bừa và các tuyến xử lý khác không bỏ qua policy.

## 8. Lớp bảo vệ chính: CSRF token

Ý tưởng là server phát sinh một giá trị khó đoán gắn với phiên hoặc ngữ cảnh bảo mật; khi người dùng thực hiện thao tác thay đổi dữ liệu, client phải gửi lại token ở vị trí mà một trang ngoài không thể tùy ý biết/điền đúng theo chính sách same-origin. Server **xác minh token trước khi thay đổi trạng thái**.

### 8.1. Synchronizer token pattern

Khi session lưu phía server:

1. Server tạo token ngẫu nhiên mạnh, gắn token với session.
2. Server đưa token vào HTML form đã được cấp phép hoặc endpoint bootstrap same-origin.
3. Form/request tiếp theo gửi token trong body hoặc custom header.
4. Server kiểm tra token so với session và reject nếu thiếu/sai/hết hiệu lực.

Ví dụ render một form từ ứng dụng thật:

```html
<form action="/account/preferences" method="post">
  <input name="theme" value="dark">
  <input type="hidden" name="_csrf" value="random-token-bound-to-session">
  <button type="submit">Lưu thay đổi</button>
</form>
```

Request tiếp theo:

```http
POST /account/preferences HTTP/1.1
Host: portal.example.test
Origin: https://portal.example.test
Cookie: __Host-session=opaque-session-id
Content-Type: application/x-www-form-urlencoded

theme=dark&_csrf=random-token-bound-to-session
```

Về mặt ứng dụng, server phải tìm token kỳ vọng theo session trong `Cookie`, so sánh an toàn và **không** chấp nhận mọi giá trị không rỗng. Token trong ví dụ là placeholder; production phải sinh từ CSPRNG với độ dài phù hợp.

### 8.2. Double-submit cookie

Khi dùng kiến trúc stateless hoặc không muốn lưu token riêng trong session, một cách tiếp cận là phát token qua cookie và yêu cầu client gửi **cùng token** qua body hoặc custom header. Tuy nhiên so sánh hai giá trị một cách ngây thơ có thể bị ảnh hưởng nếu bên khác có khả năng tự đặt/tiêm cookie phù hợp.

Biến thể được khuyến nghị là **signed double-submit cookie**: token chứa nonce và chữ ký HMAC được tạo bằng bí mật server, đồng thời được **ràng buộc với phiên hoặc thông tin xác thực được server kiểm chứng**. Server xác minh chữ ký, liên kết phiên và tính hợp lệ trước khi xử lý.

```text
server_secret + session_binding + random_nonce
       |
       v
HMAC → csrf_token_đã_ký
       |
       +--> cookie CSRF / dữ liệu bootstrap
       +--> field hoặc header trong request thay đổi trạng thái
       |
       v
Server kiểm tra chữ ký + đúng session + đối chiếu giá trị
```

Nếu JavaScript cần đọc cookie CSRF để gửi trong header, cookie **đó** không được đặt `HttpOnly`; session cookie vẫn nên `HttpOnly`. Cần bảo vệ CSRF cookie khỏi subdomain injection bằng scope và prefix cookie phù hợp. Không đặt secret HMAC vào client. Không dùng một token toàn hệ thống dùng chung cho mọi người.

### 8.3. Chỗ đặt token và vòng đời

- Đặt token ở **request body** hoặc custom header cho thao tác thay đổi trạng thái; hạn chế đưa vào URL/query vì URL có thể lọt browser history, log, link hoặc Referer.
- Không ghi token vào access log, analytics hoặc exception message.
- Có thể dùng token theo session hoặc theo request tùy mức bảo vệ và nhu cầu UX; token theo request có thể gây vấn đề với back button hoặc nhiều tab nếu không thiết kế phù hợp.
- Tạo lại token/kết nối token khi phiên xác thực đổi theo chính sách, ví dụ sau login/session rotation.
- Khi token sai hoặc vắng mặt, trả lỗi và **không thực hiện tác dụng phụ**.

CSRF token không thay thế kiểm tra quyền nghiệp vụ. Người dùng hợp lệ với token hợp lệ vẫn không được phép truy cập tài nguyên của người khác.

## 9. Kiểm tra Origin, Referer và Fetch Metadata

Token thường là lớp chính cho ứng dụng web có session cookie. Các header do browser thêm có thể tăng độ tin cậy của quyết định.

### `Origin`

Với nhiều request thay đổi trạng thái, browser gửi `Origin`:

```http
POST /account/preferences HTTP/1.1
Host: portal.example.test
Origin: https://portal.example.test
Cookie: __Host-session=opaque-session-id
```

Server nên so origin theo **scheme + host + port** với danh sách origin được phê duyệt. Không chấp nhận kiểm tra kiểu `origin.endsWith("example.test")`; một chuỗi tương tự không bảo đảm đúng origin.

Nếu hệ thống ở sau reverse proxy, phải xác định origin đích từ **cấu hình tin cậy** hoặc header proxy đã được xử lý chuẩn, không từ `Host`/`X-Forwarded-Host` do caller ngoài tự gán. Một số request có thể thiếu `Origin` hoặc có giá trị `null`, vì vậy chính sách phải quy định rõ phương án xử lý (thường từ chối các thao tác nhạy cảm khi không xác thực nguồn được).

### `Referer`

Nếu `Origin` vắng mặt, ứng dụng có thể cân nhắc kiểm tra `Referer` từ nguồn đáng tin theo chính sách. Nhưng `Referer` có thể bị lược bỏ do `Referrer-Policy`, privacy extension hoặc tình huống browser. Khi dùng, cần parse URL và so **origin chính xác**, không dùng phép kiểm tra chuỗi tùy tiện. Không nên yêu cầu người dùng bật gửi URL nhạy cảm chỉ để hệ thống kiểm tra CSRF.

### Fetch Metadata

Browser hiện đại có thể thêm các trường:

```http
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: navigate
Sec-Fetch-Dest: document
```

Server có thể áp dụng chính sách: với method thay đổi trạng thái, reject request có `Sec-Fetch-Site: cross-site` nếu không thuộc ngoại lệ nghiệp vụ được thiết kế, rồi vẫn xác minh CSRF token. Đối với `same-site`, cần xét niềm tin vào các subdomain. Với client không gửi Fetch Metadata, fallback sang token và Origin/Referer; không mặc định chấp nhận tất cả chỉ vì thiếu header.

**Giới hạn quan trọng:** các header này đáng tin trong mô hình browser thông thường nhưng client không phải browser có thể tự tạo header. Chúng không thay thế authorization hoặc xác thực API.

## 10. Những tình huống CSRF vượt ra ngoài form đổi dữ liệu

### Đăng xuất bằng GET

Một endpoint `GET /logout` thay đổi phiên (hủy phiên, đổi trạng thái) có thể bị kích hoạt qua điều hướng top-level với cookie `SameSite=Lax`. Nên dùng endpoint thay đổi trạng thái với method phù hợp và bảo vệ CSRF khi threat model yêu cầu.

### Login CSRF

Một request đăng nhập bị tạo bởi nguồn khác có thể khiến browser thiết lập phiên của **tài khoản không đúng ý định**, dù người dùng chưa có session đăng nhập trước đó. Điều này dẫn tới session confusion hoặc gắn hoạt động với tài khoản không mong muốn. Cần bảo vệ luồng login theo framework và kiến trúc xác thực; chỉ dựa trên "chưa đăng nhập nên không có CSRF" là chưa đủ.

### OAuth/OIDC callback

Trong luồng xác thực chuyển qua authorization server, `state` giúp liên kết response với request bắt đầu từ client, giảm nguy cơ login CSRF và nhầm phiên. Đối với authorization code flow, `PKCE` bảo vệ quá trình đổi code trong các điều kiện liên quan. Tuy nhiên `state` không tự thay thế CSRF token cho các form nghiệp vụ khác của ứng dụng.

### SPA hoặc API xác thực bằng cookie

Một SPA dùng `fetch` cùng session cookie vẫn cần bảo vệ các API POST/PUT/PATCH/DELETE. Giao diện không có HTML form không có nghĩa CSRF biến mất: nếu endpoint chấp nhận simple request hoặc cấu hình CORS lỏng lẻo, nguồn ngoài có thể tác động. Backend nên yêu cầu token và kiểm tra nguồn như một phần API contract.

### API chỉ dùng bearer token

Nếu một API **chỉ** nhận `Authorization: Bearer ...` do frontend chủ động gắn bằng mã chạy trong ứng dụng và browser không tự gắn credential đó cho request từ site khác, CSRF kiểu cookie phiên thường ít liên quan. Nhưng nếu cùng API vẫn chấp nhận session cookie, HTTP authentication tự động, client certificate hoặc nguồn credential tự gửi khác, phải đánh giá lại. XSS và đánh cắp token là các rủi ro khác, không được đánh đồng với CSRF.

## 11. Phòng vệ theo từng lớp của HTTP request-response

| Lớp | Cần kiểm soát | Ví dụ thực hành |
| --- | --- | --- |
| URL/route | Endpoint có side effect phải phân loại rõ; không thay đổi dữ liệu qua GET | `GET /settings` chỉ đọc, `POST /settings` mới ghi |
| Method/body | Validate method, Content-Type, schema, hạn mức và CSRF token | Từ chối form hoặc JSON không đúng contract |
| Cookie | Session cookie tối thiểu `Secure`, `HttpOnly`, `SameSite` phù hợp và scope hẹp | `__Host-session` không có Domain |
| Nguồn request | Kiểm tra token, Origin; hỗ trợ Fetch Metadata | Reject request có token sai trước khi ghi |
| Authentication/authorization | Xác thực session và quyền trên tài nguyên | Token đúng vẫn không thể sửa dữ liệu người khác |
| Response | Đưa lỗi rõ ràng, không rò rỉ token; tránh cache dữ liệu nhạy cảm | `403 Forbidden`, `Cache-Control: no-store` |
| Redirect | Không coi `303`/`302` là bằng chứng bảo mật | Chỉ redirect sau khi thao tác đã được xác minh |
| Vận hành | Log quyết định bảo vệ, cấu hình proxy và thống kê lỗi | Trace ID, route, lý do từ chối, không log secret |

### Thứ tự xử lý nên áp dụng

```text
Nhận request
    |
    v
Kiểm tra route + method + input hợp lệ
    |
    v
Khôi phục session / xác thực người dùng
    |
    v
Xác minh CSRF token và/hoặc chính sách nguồn
    |
    v
Kiểm tra authorization nghiệp vụ
    |
    v
Thực hiện thay đổi dữ liệu
    |
    v
Trả response thích hợp (200/204/303...)
```

Trên thực tế framework có thể sắp xếp middleware khác nhau. Điều không được vi phạm là **tất cả kiểm tra cần thiết phải hoàn tất trước khi thao tác có side effect**. Không thực hiện ghi dữ liệu rồi mới kiểm tra CSRF token hoặc trả lỗi sau đó.

### Pseudocode của endpoint có session cookie

```text
handle_update_preferences(request):
    require_method(POST)
    require_supported_content_type(request)
    body = parse_and_validate_body(request)

    session = authenticate_cookie_session(request.cookies)
    if session is missing:
        reject(401, "authentication required")

    require_allowed_request_origin(request)
    require_valid_csrf_token(
        request.body["_csrf"] or request.header["X-CSRF-Token"],
        session
    )

    authorize(session.user, "update_preferences", session.user)
    save_preferences(session.user, body)

    return response(
        status=303,
        Location="/account/preferences",
        Cache-Control="no-store"
    )
```

Đây là mô hình tư duy. Trong production, dùng cơ chế CSRF chuẩn của framework hoặc thư viện được bảo trì, xử lý token ngẫu nhiên/HMAC và session binding an toàn; đồng thời hỗ trợ nhiều client theo policy của hệ thống. Không tự xây parser cookie, URL hay mã xác thực từ pseudocode.

## 12. Ví dụ hoàn chỉnh: request bị từ chối và request hợp lệ

### 12.1. Request không có CSRF token

Trong lab, server nhận:

```http
POST /account/preferences HTTP/1.1
Host: portal.example.test
Origin: https://other.example.test
Cookie: __Host-session=opaque-session-id
Content-Type: application/x-www-form-urlencoded

theme=dark
```

Server xác thực cookie nhưng token vắng mặt và nguồn không nằm trong policy; server trả:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Forbidden","detail":"Request rejected"}
```

Quan trọng: **không cập nhật sở thích** trước khi phản hồi. Trả 403 là một lựa chọn thường gặp; framework có thể có convention khác. Không tiết lộ token kỳ vọng, chi tiết session hoặc dữ liệu riêng trong body lỗi.

### 12.2. Request từ trang hợp lệ có token

```http
POST /account/preferences HTTP/1.1
Host: portal.example.test
Origin: https://portal.example.test
Cookie: __Host-session=opaque-session-id
Content-Type: application/x-www-form-urlencoded

theme=dark&_csrf=valid-session-bound-token
```

Sau khi xác thực người dùng, kiểm tra token và quyền, server có thể trả:

```http
HTTP/1.1 303 See Other
Location: /account/preferences
Cache-Control: no-store
Content-Length: 0
```

Browser thực hiện `GET /account/preferences` tiếp theo. `303` ở đây là lựa chọn UX sau POST thành công, không phải biện pháp CSRF. Nếu client API mong đợi JSON, endpoint có thể dùng `200 OK` hoặc `204 No Content` thay vì redirect.

## 13. Đặc thù khi làm việc với ứng dụng Java

Trong hệ sinh thái Java, bảo vệ CSRF thường nằm ở lớp security filter hoặc framework HTTP, vì request có thể đi qua controller, servlet filter, reverse proxy và middleware xác thực khác nhau.

Khi review một ứng dụng Java dùng session cookie:

1. Xác định **thành phần thực sự khôi phục phiên** từ `Cookie` và gắn principal vào request.
2. Xác định CSRF filter có được bật trên tất cả route thay đổi trạng thái hay không; cẩn thận với cấu hình `ignore`/exclude.
3. Kiểm tra token được tạo, cung cấp và xác minh qua HTML form hoặc SPA như thế nào.
4. Kiểm tra các API route do `fetch` gọi có cùng policy hay bị miễn trừ chỉ vì có đường dẫn `/api`.
5. Đánh giá CORS và reverse proxy: origin tin cậy có dựa trên scheme/host cấu hình hay bị giả mạo qua `X-Forwarded-*` không?
6. Kiểm thử cả login/logout, thay đổi mật khẩu/email, cập nhật cài đặt, thao tác tài chính và endpoint admin.
7. Chỉ tắt CSRF cho một nhóm endpoint khi có bằng chứng rõ rằng **nhóm này không sử dụng credential được browser tự gửi**, và cơ chế xác thực khác đã thay thế.

### Ví dụ trả token cho JavaScript cùng origin

Nếu một SPA dùng session cookie và request có thể thay đổi dữ liệu, server có thể cấp một token gắn với session qua HTML/bootstrap endpoint **cùng origin**:

```html
<meta name="csrf-token" content="server-generated-session-bound-token">
```

JavaScript của ứng dụng gửi:

```js
const token = document.querySelector('meta[name="csrf-token"]').content;

await fetch('/api/preferences', {
  method: 'POST',
  credentials: 'same-origin',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': token
  },
  body: JSON.stringify({ theme: 'dark' })
});
```

Backend phải kiểm tra token; việc JavaScript gắn header **không tự làm token hợp lệ**. Cần tránh nhúng token vào nơi bị cache công khai và chống XSS, vì script bị chèn chạy cùng origin có thể đọc token. Nếu SPA dùng API cross-origin có cookie, cần thiết kế cụ thể cho cookie/CORS/Origin; ví dụ trên dành cho **same-origin**.

## 14. CSRF không đồng nghĩa với XSS, CORS hay clickjacking

| Vấn đề | Cơ chế chính | Biện pháp trọng tâm |
| --- | --- | --- |
| **CSRF** | Browser phát request có credential tự gửi theo tác động ngoài ý định | Token, Origin/Fetch Metadata, SameSite, method đúng |
| **XSS** | JavaScript không tin cậy chạy trong origin của ứng dụng | Encode/escape output, sanitizer phù hợp, CSP, thiết kế không đưa dữ liệu vào sink nguy hiểm |
| **CORS sai cấu hình** | Origin ngoài được quyền đọc dữ liệu hoặc gửi một số request vượt giới hạn mong muốn | Chính sách CORS chính xác, không mở credential cho origin tùy ý |
| **Clickjacking** | Trang ngoài che/phủ UI để user bấm thao tác không mong muốn | CSP `frame-ancestors`, `X-Frame-Options` khi thích hợp |
| **Session fixation/hijacking** | Kiểm soát hoặc chiếm session identifier | Session rotation, scope và bảo vệ credential |

**XSS có thể làm suy yếu CSRF token**: script chạy trong origin hợp lệ có thể đọc token hiện diện trong DOM hoặc gọi endpoint như người dùng. Vì thế phải bảo vệ cả hai lớp; không thể kết luận "đã có CSRF token thì XSS không còn nguy hiểm".

CSRF cũng không nhất thiết là việc đọc response. Ví dụ một trang ngoài có thể không đọc được `200 OK` từ portal, nhưng nếu portal đã cập nhật dữ liệu do request giả mạo thì vẫn có sự cố.

## 15. Kiểm thử hồi quy trong môi trường có quyền

Tạo hai origin thử nghiệm độc lập, ví dụ `https://portal.example.test` và `https://other.example.test`. Dùng browser test hoặc browser automation và server log của lab để xác nhận **request thực gửi đi**, vì công cụ `curl` tự đặt `Cookie` không mô phỏng đầy đủ SameSite/third-party-cookie policy của browser.

| Ca kiểm thử | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| POST hợp lệ same-origin có token | Session hợp lệ, token đúng, quyền đủ | Thay đổi thành công |
| POST có cookie nhưng thiếu token | Trình duyệt có phiên, form không gửi token | Từ chối, không có side effect |
| POST có token khác session | Session A, token của session B | Từ chối |
| POST với token sai/giả | Cookie hợp lệ, token bất kỳ | Từ chối |
| POST cross-site qua HTML form | Trang thử nghiệm gửi form tới portal | Không có side effect; xác nhận cookie có/không được browser gửi |
| GET thay đổi trạng thái | Truy cập link top-level từ site khác | Không tồn tại side effect qua GET |
| Cookie SameSite Lax/Strict/None | Đổi thuộc tính cookie trên lab | Browser gắn cookie đúng theo chính sách dự kiến |
| Cross-origin Fetch có credentials | `fetch` từ origin khác và có cấu hình credentials | CORS đúng policy; API vẫn kiểm tra CSRF |
| Same-site khác subdomain | Subdomain cùng site gọi app origin khác | Server vẫn bảo vệ thao tác bằng token/Origin policy |
| Origin/Referer thiếu hoặc `null` | Client/bối cảnh hỗ trợ kiểm thử | Chính sách fallback rõ ràng; không mặc định cho qua |
| Fetch Metadata cross-site | Browser gửi `Sec-Fetch-Site: cross-site` | Chặn unsafe action theo policy |
| Login CSRF | Request login khởi từ origin khác trong lab | Không tạo phiên ngoài ý định |
| Logout và đổi mật khẩu | Các endpoint nhạy cảm | CSRF check có hiệu lực, không bị exclude vô tình |
| Cấu hình proxy | Thay `Host`/`X-Forwarded-Host` ở lab | Không làm server tin origin giả |
| CSRF token trong URL/log | Kiểm tra history, URL, proxy logs | Không ghi/chuyển token qua query hoặc log |
| Redirect sau POST | Server trả 303 khi POST được chấp nhận | Chỉ redirect sau khi xác minh CSRF và quyền |

### Phân tích test thất bại

Nếu browser thực sự không gửi cookie khi cross-site POST, đó có thể là tác dụng của `SameSite=Lax`. Nhưng **không chứng minh** backend có CSRF token validation; cần có test riêng với cookie được browser gửi trong điều kiện được phép hoặc với request mô phỏng đúng đường nhập, và khẳng định server reject token sai.

Nếu backend trả `403` nhưng đã ghi DB trước khi trả lỗi, test vẫn thất bại về bảo mật. Hãy xác minh cả **trạng thái dữ liệu trước/sau** và log quyết định.

Nếu một route bị exclude khỏi CSRF filter vì "API không có form", cần test xem API đó có nhận session cookie hay không. Nếu có, miễn trừ cần được xem xét lại.

## 16. Quan sát sự cố và thông tin nên ghi log

Để điều tra CSRF hoặc kiểm tra policy, log nên có thông tin định danh **mức request**, không chứa giá trị credential:

```text
trace=req-1001 method=POST route=/account/preferences
auth=session user_ref=user-42
origin=https://portal.example.test fetch_site=same-origin
csrf=PASS authorization=PASS result=303 mutation=COMMITTED

trace=req-1002 method=POST route=/account/preferences
auth=session user_ref=user-42
origin=https://other.example.test fetch_site=cross-site
csrf=MISSING authorization=NOT_RUN result=403 mutation=NOT_APPLIED
```

Nên quan sát: tỷ lệ CSRF reject theo route, nguồn request, method, origin có/không khớp, lỗi token sau session rotation, các trường hợp redirect/login/logout và sự thay đổi sau rollout cookie SameSite. Không log giá trị session ID, CSRF token, `Authorization`, request body nhạy cảm hoặc toàn bộ URL chứa secret.

Khi phát hiện nhiều `403`, trước tiên phân biệt:

- **CSRF reject** do thiếu/sai token hoặc nguồn request không đúng.
- **Authorization reject** do user thiếu quyền.
- **Authentication reject** do phiên hết hạn hoặc cookie không được gửi.
- **Transport/cookie policy issue** do HTTP/HTTPS, CORS, SameSite hoặc third-party-cookie restriction khiến browser không gắn cookie.
- **Cache issue** do HTML chứa token bị cache sai giữa người dùng hoặc qua phiên.

Trả mã lỗi HTTP thích hợp và mô tả ngắn gọn cho client, nhưng chi tiết nhạy cảm chỉ nên ở log nội bộ. Với HTML/JSON chứa token, cấu hình cache phù hợp để không phục vụ token của session này cho session khác.

## 17. Bài tập tình huống

### A. Cookie HttpOnly có ngăn CSRF không?

Session cookie được đặt `HttpOnly; JavaScript trên trang ngoài không thể đọc cookie. Một form từ trang ngoài vẫn tạo POST đến ứng dụng.

**Trả lời:** `HttpOnly` không ngăn browser tự đính cookie khi các điều kiện gửi cookie thỏa. Nếu request state-changing thiếu token/kiểm soát nguồn, vẫn có nguy cơ CSRF.

### B. Cookie SameSite=Lax nhưng GET xóa dữ liệu

API `GET /items/delete?id=42` thực hiện xóa và chỉ xác thực session cookie. User nhấp link từ site ngoài trong tab chính.

**Trả lời:** Điều hướng top-level GET cross-site có thể mang cookie Lax. API đã vi phạm ngữ nghĩa safe method và có nguy cơ CSRF. Chuyển thao tác sang method thích hợp, yêu cầu token và authorization.

### C. Trang ngoài không đọc được response do CORS

Một tester thấy browser báo CORS error sau khi form/Fetch gửi request cross-origin và kết luận request không thể thay đổi dữ liệu.

**Trả lời:** CORS error về việc đọc response không đủ chứng minh request chưa tới server. Phải xem network log, access log và trạng thái dữ liệu. Server cần kiểm tra CSRF trước side effect.

### D. SPA gửi Authorization header, không dùng cookie

Một API chỉ chấp nhận bearer token do code same-origin chủ động thêm vào header. Server không nhận session cookie hoặc credential tự gửi.

**Trả lời:** CSRF cookie-based thường không phải nguy cơ chính cho route này, nhưng vẫn cần chứng minh mọi đường xác thực đều như vậy; tiếp tục bảo vệ token khỏi XSS, CORS sai và rò rỉ credential. Không tắt CSRF đồng loạt cho các route cookie-authenticated khác.

### E. Từ subdomain cùng site gọi sang subdomain khác

`https://news.example.test` có thể gửi request tới `https://portal.example.test`. Session cookie của portal là `SameSite=Strict`.

**Trả lời:** Hai URL có thể same-site dù cross-origin. `SameSite=Strict` không nhất thiết chặn request; cần kiểm tra token và nguồn đáng tin, nhất là khi subdomain khác không cùng mức tin cậy.

### F. POST có CSRF token hợp lệ nhưng user không có quyền

User đã đăng nhập và đưa token hợp lệ để cập nhật thông tin của một tài khoản khác.

**Trả lời:** CSRF token xác minh nguồn/lưu thông hợp lệ của request, **không cấp thêm quyền**. Authorization theo tài nguyên phải từ chối thao tác không được phép.

## 18. Checklist áp dụng vào hệ thống

Trước khi công bố một endpoint state-changing dựa trên session cookie, hãy xác nhận:

1. Endpoint dùng method đúng; GET/HEAD không thực hiện thay đổi trạng thái theo chủ ý.
2. Session cookie đặt `Secure`, `HttpOnly`, `SameSite` phù hợp và scope domain/path tối thiểu.
3. CSRF token đủ entropy, được bind với phiên hoặc ký an toàn; server bắt buộc kiểm tra trước khi ghi.
4. Origin/Referer và Fetch Metadata được dùng như biện pháp bổ sung với chính sách rõ khi thiếu header.
5. CORS không mở quyền đọc/credential cho origin không được phép; API không coi CORS là CSRF check.
6. Tất cả route web/SPA/API dùng cookie đều nằm trong CSRF policy, gồm login/logout nếu threat model yêu cầu.
7. Authorization được thực thi độc lập với CSRF token.
8. Redirect, cache và trang bootstrap không làm lộ token hoặc cấp token nhầm session.
9. Test dùng browser thật để quan sát cookie SameSite và test backend để xác nhận reject trước side effect.
10. Log đủ để phân biệt CSRF reject, cookie không được gửi, quyền thiếu và phiên hết hạn, nhưng không ghi giá trị secret.

## 19. Ghi nhớ và tài liệu chuẩn

**Cookie là credential được browser tự quản lý và có thể tự gửi khi request tới đích phù hợp.** Đây là cơ chế hữu ích để duy trì phiên HTTP, đồng thời tạo ranh giới bảo mật cho CSRF: **xác thực session không đồng nghĩa xác nhận ý định thực hiện một hành động**.

Để phòng vệ thực tế, hãy kết hợp **method đúng ngữ nghĩa**, **CSRF token gắn với phiên**, **Origin/Fetch Metadata**, **SameSite cookie**, **authorization** và kiểm thử trên browser mục tiêu. Không dùng một thuộc tính cookie hoặc một lỗi CORS để kết luận rằng endpoint đã an toàn.

Đọc thêm:

- **RFC 9110 — HTTP Semantics:** method an toàn, ngữ nghĩa request/response và status code.
- **RFC 6265 — HTTP State Management Mechanism** và **draft cập nhật RFC6265bis:** cookie, scope và `SameSite`.
- **OWASP Cross-Site Request Forgery Prevention Cheat Sheet:** các mẫu synchronizer token, signed double-submit, Origin/Referer và Fetch Metadata.
- **MDN — SameSite cookies, Fetch API, CORS và Fetch Metadata:** hành vi browser, tùy chọn credentials và các giới hạn cùng khác origin.
- **OWASP Session Management Cheat Sheet:** vòng đời session, thuộc tính cookie, rotation và bảo vệ credential.
