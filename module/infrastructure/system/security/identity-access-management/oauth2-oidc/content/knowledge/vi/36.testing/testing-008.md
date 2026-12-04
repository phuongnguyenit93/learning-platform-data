# CSRF, XSS, open redirect và callback không mong đợi

Luồng OAuth 2.0 và OpenID Connect (OIDC) thường đi qua trình duyệt, redirect URI, cookie phiên và các endpoint callback. Vì vậy, ngoài việc xác minh token, ứng dụng phải chống các lỗi bảo mật ở lớp web. Cross-Site Request Forgery (CSRF) có thể khiến trình duyệt gửi request bằng phiên đăng nhập sẵn có; Cross-Site Scripting (XSS) có thể chạy mã trong origin của ứng dụng và lấy dữ liệu mà ứng dụng truy cập được; open redirect có thể chuyển người dùng hoặc authorization response tới đích không đáng tin; callback bất thường có thể làm client ghép nhầm response với giao dịch đang chờ.

Các lỗi này có thể kết hợp. Ví dụ, XSS có thể đọc token trong JavaScript storage; open redirect có thể tạo đường đưa authorization code tới endpoint attacker kiểm soát; callback không ràng buộc với browser transaction có thể dẫn tới login CSRF hoặc account/session swapping. Kiểm thử phải xem xét toàn bộ flow từ lúc bắt đầu đăng nhập đến khi tạo session và gọi API, đồng thời kiểm tra cả các trường hợp bị từ chối.

Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, bài học này tập trung vào kiểm thử CSRF, XSS, open redirect và callback không mong đợi trong ứng dụng web, mobile và dịch vụ có tích hợp OAuth/OIDC. Các nguyên tắc áp dụng ở mức giao thức và kiến trúc tổng quát, không phụ thuộc Java, Spring hoặc Spring Security.

## 1. Phạm vi kiểm thử và mục tiêu

Trước khi kiểm thử, liệt kê các điểm vào và luồng dữ liệu có liên quan:

- Endpoint bắt đầu authorization/login.
- Authorization endpoint của AS/OP và redirect trở lại client.
- Callback xử lý authorization code, error response hoặc JARM response.
- Token endpoint và bước đổi code có PKCE.
- Endpoint tạo/hủy session và logout.
- Các trang hiển thị dữ liệu do người dùng hoặc issuer cung cấp.
- Endpoint điều hướng sau login/logout.
- API và BFF nhận cookie hoặc access token.
- Deep link, universal link hoặc custom URI scheme của ứng dụng native.

Mục tiêu là chứng minh:

1. Một website bên ngoài không thể dùng phiên browser để thực hiện thao tác trái phép.
2. Một response đăng nhập không thể bị gắn vào browser transaction hoặc tài khoản khác.
3. Dữ liệu không tin cậy không thể chạy mã trong origin của client.
4. Redirect chỉ tới đích đã được ứng dụng cho phép.
5. Callback chỉ chấp nhận response đúng issuer, đúng transaction, đúng method và đúng định dạng.
6. Authorization code, token, state, nonce và PKCE verifier không bị lộ trong log, URL hoặc trang ngoài.

Kiểm thử nên chạy trên môi trường gần production với domain, cookie, proxy, TLS, response mode và cấu hình IdP tương đương. Một bài test đơn lẻ trên localhost có thể không tái hiện SameSite, third-party cookie, reverse proxy hoặc redirect behavior thực tế.

## 2. Mô hình luồng và các ranh giới tin cậy

```mermaid
flowchart LR
    U[Người dùng / Browser] --> C[OAuth/OIDC Client]
    C -->|Authorization request| OP[Authorization Server / OP]
    OP -->|Redirect response| CB[Callback endpoint]
    CB -->|Code + verifier| OP
    OP -->|Token response| C
    C --> S[Ứng dụng / Session]
    S --> API[API / Resource Server]
    U -->|Input, link, form| C
    X[Website hoặc nội dung không tin cậy] -->|Cross-site request / link| U
```

Các ranh giới cần đánh dấu:

- Origin của ứng dụng so với origin bên ngoài.
- Browser so với backend/BFF.
- Client so với AS/OP.
- Callback endpoint so với các trang điều hướng thông thường.
- Cookie phiên so với token được gửi trong Authorization header.
- Nội dung HTML do ứng dụng tạo so với dữ liệu do người dùng/IdP cung cấp.
- URL nội bộ đã allowlist so với URL do người dùng gửi.

Mỗi ranh giới cần có cơ chế xác minh cụ thể. Không dùng CORS, HTTPS hoặc việc callback nằm trên domain riêng làm bằng chứng duy nhất rằng CSRF, XSS hay open redirect đã được xử lý.

## 3. CSRF là gì và vì sao liên quan đến OAuth/OIDC?

CSRF xảy ra khi attacker khiến browser gửi request tới một website mà người dùng đã đăng nhập. Browser có thể tự đính kèm cookie phiên hợp lệ, khiến server nhầm request do attacker kích hoạt là hành động của người dùng.

Ví dụ, người dùng đang đăng nhập vào `app.example.com`. Một trang bên ngoài khiến browser gửi request thay đổi email hoặc tạo API key tới ứng dụng. Nếu endpoint chỉ kiểm tra cookie session mà không kiểm tra nguồn gốc request hoặc CSRF token, thao tác có thể được thực hiện bằng phiên của người dùng.

Trong OAuth/OIDC, CSRF có thể xuất hiện ở nhiều vị trí:

- Endpoint bắt đầu login có thể bị gọi ngoài ý muốn và ghi đè transaction đang chờ.
- Callback có thể bị gắn response của attacker vào browser session của nạn nhân.
- Endpoint BFF dùng cookie có thể bị cross-site request để thực hiện hành động.
- Endpoint liên kết tài khoản hoặc chọn tenant có thể bị kích hoạt bằng phiên đang đăng nhập.
- Logout endpoint có thể bị gọi ngoài ý muốn, gây logout CSRF hoặc gián đoạn phiên.

Không phải mọi request OAuth redirect đều được bảo vệ bằng CSRF token dạng form. Authorization response thường dùng `state` để liên kết với authorization request; BFF/API dùng cookie cần cơ chế CSRF phù hợp với kiến trúc của nó.

## 4. Phân biệt CSRF ở callback và CSRF ở ứng dụng

Hai tình huống thường bị nhầm:

| Tình huống | Mục tiêu attacker | Kiểm soát chính |
| --- | --- | --- |
| Authorization response CSRF / login CSRF | Gắn authorization response do attacker khởi tạo vào phiên browser của nạn nhân, có thể khiến nạn nhân đăng nhập vào tài khoản attacker. | `state` ngẫu nhiên, transaction binding, PKCE, kiểm tra issuer và callback một lần. |
| CSRF trên endpoint ứng dụng/BFF | Dùng cookie phiên của nạn nhân để thực hiện thao tác thay đổi trạng thái. | CSRF token, SameSite cookie, Origin/Referer validation, custom request header và kiểm soát method/content type. |
| Logout CSRF | Buộc browser kết thúc phiên hoặc tạo gián đoạn đăng nhập. | POST cho thao tác logout nếu phù hợp, CSRF protection, kiểm tra nguồn request và UX xác nhận khi cần. |

`state` không tự động bảo vệ mọi endpoint của ứng dụng. CSRF token của form cũng không thay thế `state` trong authorization transaction. Mỗi cơ chế phải được đặt ở đúng ranh giới.

## 5. Kiểm thử `state` và transaction binding

Client nên tạo `state` ngẫu nhiên, khó đoán, gắn với một authorization transaction và kiểm tra chính xác khi callback trở về. Giá trị cần được lưu ở phía client hoặc session server-side sao cho browser transaction hiện tại có thể đối chiếu.

Kiểm thử các trường hợp:

| Test case | Kết quả mong đợi |
| --- | --- |
| Callback không có `state` khi request đã gửi state | Từ chối callback; không tạo session. |
| `state` không khớp transaction đang chờ | Từ chối; không đổi code. |
| `state` từ browser/session khác | Từ chối; không gắn tài khoản của browser khác. |
| `state` đã được sử dụng | Từ chối replay. |
| `state` hết hạn | Từ chối và yêu cầu bắt đầu flow mới. |
| Nhiều tab đăng nhập đồng thời | Mỗi callback được ghép với đúng transaction của tab đó. |
| Attacker tự khởi tạo login rồi gửi callback cho nạn nhân | Client không chấp nhận nếu state không thuộc transaction của nạn nhân. |

Không dùng một state tĩnh cho mọi request, không đưa thông tin bí mật hoặc dữ liệu cá nhân trực tiếp vào state và không chỉ kiểm tra state có tồn tại. State phải được so khớp với giá trị đã lưu và được tiêu thụ một lần.

### Nhiều transaction đồng thời

Ứng dụng có thể có nhiều tab, cửa sổ hoặc login request đồng thời. Nếu chỉ lưu một biến `state` toàn cục trong session, transaction mới có thể ghi đè transaction cũ. Hãy lưu mapping theo transaction ID hoặc state, đặt TTL, giới hạn số transaction đang chờ và xóa đúng entry sau khi xử lý.

Callback của tab A không được dùng state của tab B. Nếu callback không tìm thấy transaction tương ứng, client phải từ chối thay vì chọn transaction gần nhất hoặc dùng một state mặc định.

## 6. Vai trò của PKCE và OIDC nonce

PKCE ràng buộc authorization code với `code_verifier` mà client giữ. Client gửi `code_challenge` ở authorization request, sau đó gửi verifier ở token request. Với `S256`, AS xác minh verifier khớp challenge đã ghi nhận.

OIDC `nonce` ràng buộc ID Token với authentication request. Client lưu nonce trong transaction và kiểm tra claim `nonce` trong ID Token sau khi đổi code.

| Giá trị | Mục tiêu | Thời điểm kiểm tra |
| --- | --- | --- |
| `state` | Liên kết authorization response với transaction của client; chống CSRF/login CSRF. | Khi nhận callback. |
| PKCE `code_verifier` | Chứng minh bên đổi code giữ verifier tương ứng với challenge. | Tại token endpoint; client cũng phải giữ verifier đúng transaction. |
| OIDC `nonce` | Liên kết ID Token với authentication request, giảm replay/mix-up. | Khi xác minh ID Token. |

Các giá trị này không thay thế nhau. Một flow có PKCE vẫn cần state để liên kết browser transaction; OIDC vẫn cần xác minh nonce theo yêu cầu flow. Không gửi verifier hoặc nonce vào log và không tái sử dụng giữa các transaction.

## 7. Kiểm thử CSRF cho endpoint dùng cookie

Nếu ứng dụng hoặc BFF xác thực request bằng cookie, các endpoint thay đổi trạng thái cần được bảo vệ khỏi cross-site request. Lập danh sách endpoint như đổi email, thay mật khẩu, thêm phương thức MFA, cấp API key, thay tenant, thay quyền, tạo thanh toán hoặc cập nhật thông tin thanh toán.

Các biện pháp thường kết hợp:

- CSRF token gắn với session hoặc request, được kiểm tra ở server.
- Cookie `SameSite` phù hợp (`Lax`, `Strict` hoặc `None` theo luồng thực tế); cookie `None` cần `Secure`.
- Kiểm tra `Origin` và/hoặc `Referer` theo allowlist origin cho request nhạy cảm.
- Dùng custom header cho API request và chỉ cho phép origin tin cậy qua CORS.
- Không thực hiện thay đổi trạng thái bằng GET.
- Kiểm tra content type và method; không nhận form cross-site cho API chỉ dành cho JSON nếu không cần.
- Re-authentication hoặc step-up cho thao tác nhạy cảm.

Không coi SameSite là giải pháp duy nhất. Chính sách cookie có thể khác nhau theo browser, subdomain và redirect flow; một số request cùng-site vẫn có thể không mong muốn. Cũng không coi CORS là CSRF protection đầy đủ: CORS chủ yếu kiểm soát việc browser cho JavaScript đọc response, không tự ngăn mọi request được gửi.

### Ma trận kiểm thử endpoint cookie

| Request | Kết quả mong đợi |
| --- | --- |
| POST hợp lệ cùng origin, có CSRF token | Được xử lý nếu user có quyền. |
| POST từ origin ngoài, thiếu CSRF token | Từ chối. |
| POST có CSRF token sai hoặc hết hạn | Từ chối. |
| GET cố thay đổi trạng thái | Từ chối hoặc không có side effect. |
| Origin không nằm trong allowlist | Từ chối với endpoint yêu cầu origin validation. |
| Cookie không được gửi trong cross-site context | Ứng dụng xử lý an toàn; không hạ kiểm soát để ép request chạy. |
| Request lặp lại sau khi CSRF token đã tiêu thụ (nếu one-time) | Từ chối hoặc yêu cầu token mới theo thiết kế. |

## 8. XSS là gì trong ứng dụng OAuth/OIDC?

XSS xảy ra khi dữ liệu không tin cậy được đưa vào trang mà không được encode hoặc sanitize phù hợp, khiến browser thực thi nội dung như mã của ứng dụng. Các dạng phổ biến:

- **Stored XSS:** dữ liệu độc hại được lưu rồi hiển thị cho người dùng khác.
- **Reflected XSS:** dữ liệu từ request được phản chiếu vào response.
- **DOM-based XSS:** JavaScript phía client đưa dữ liệu không tin cậy vào sink nguy hiểm.

Trong ứng dụng OAuth/OIDC, XSS đặc biệt nguy hiểm vì mã chạy cùng origin có thể thực hiện hành động dưới quyền phiên của người dùng. Nếu access token nằm trong local storage hoặc biến JavaScript có thể đọc, attacker có thể lấy token. Ngay cả khi token được giữ ở cookie `HttpOnly`, XSS vẫn có thể gửi request từ origin hợp lệ bằng session của người dùng và đọc những dữ liệu mà ứng dụng cho phép JavaScript truy cập.

Vì vậy, `HttpOnly` giảm khả năng JavaScript đọc cookie nhưng không làm XSS vô hại. Phòng chống XSS cần xử lý input/output, DOM, dependency và chính sách thực thi script.

## 9. Kiểm thử XSS ở các vị trí liên quan OAuth/OIDC

Tập trung kiểm tra nơi ứng dụng hiển thị dữ liệu có thể đến từ người dùng, IdP, URL hoặc API:

- `error_description` và `error_uri` trong authorization error response.
- Tên, email, display name, avatar URL hoặc claim trong ID Token/UserInfo.
- Tên tenant, tổ chức, workspace hoặc client hiển thị trong consent/result page.
- `return_to`, `continue`, `next` hoặc thông báo lỗi trên callback.
- Query parameter, fragment và dữ liệu form được đưa vào DOM.
- Trang debug, trang lỗi và màn hình hỗ trợ chứa request/response.
- Nội dung rich text, markdown hoặc HTML do người dùng tạo.

Kiểm thử bằng chuỗi đánh dấu vô hại trong môi trường được phép, sau đó xác minh browser hiển thị như văn bản và không tạo thực thi script/event handler. Không chỉ tìm chuỗi trong HTML response; cần kiểm tra DOM sau khi JavaScript chạy và các đường render bất đồng bộ.

| Vị trí | Cách kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| `error_description` | Trả về nội dung có ký tự HTML đặc biệt. | Hiển thị đã encode; không được diễn giải thành markup. |
| Display name/UserInfo | Dùng profile test có ký tự markup. | Render theo text context hoặc sanitizer allowlist. |
| Query `next`/`return_to` | Đưa ký tự đặc biệt và URL không tin cậy. | Không tạo HTML/JS và không điều hướng ngoài allowlist. |
| DOM update | Kiểm tra các nơi dùng HTML sink. | Dùng text API hoặc sanitizer được kiểm chứng; không đưa input thẳng vào sink. |
| Markdown/rich text | Dùng test content có link/markup bất thường. | Sanitizer loại bỏ cấu trúc nguy hiểm; link có scheme/domain phù hợp. |
| Error/debug page | Kích hoạt lỗi callback có dữ liệu ngoài. | Không phản chiếu token, code, HTML hoặc header chưa làm sạch. |

Không kiểm thử XSS chỉ bằng cách nhìn thấy chuỗi đã xuất hiện trong source. Cần xác định context HTML, attribute, URL, JavaScript hoặc CSS và kiểm tra cách trình duyệt diễn giải nó.

## 10. Kiểm soát XSS và bảo vệ token

### Encode theo output context

Encode dữ liệu theo đúng context: HTML text, HTML attribute, URL component hoặc JavaScript string. Không dùng một hàm escape chung cho mọi vị trí. Khi không cần HTML, ưu tiên API gán text thay vì API gán HTML.

### Sanitize HTML khi cần nội dung rich text

Nếu sản phẩm cho phép nội dung HTML, dùng sanitizer được duy trì và cấu hình allowlist tag/attribute/protocol. Không tự viết sanitizer bằng regex. Xác định rõ có cho phép link, image, iframe hoặc embed không.

### Content Security Policy (CSP)

CSP giới hạn nguồn script/style và giảm tác động của một số XSS. Ưu tiên policy dựa trên nonce/hash, hạn chế `unsafe-inline` và `unsafe-eval`, giới hạn `connect-src`, `frame-src`, `form-action` và `base-uri` theo nhu cầu. CSP là defense in depth; không thay output encoding hoặc sanitizer.

### Trusted Types và DOM safety

Với ứng dụng hỗ trợ, Trusted Types có thể buộc các DOM sink nhạy cảm chỉ nhận dữ liệu qua policy đã định nghĩa. Kiểm kê các sink như `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` và các API thực thi mã. Loại bỏ sink không cần thiết.

### Giảm khả năng lấy token

- Tránh lưu access token trong local storage nếu kiến trúc có lựa chọn an toàn hơn.
- Với web có backend, cân nhắc Backend-for-Frontend (BFF) giữ token phía server và dùng session cookie bảo vệ.
- Giữ access token trong memory với thời gian ngắn nếu phù hợp; bảo vệ refresh token nghiêm ngặt hơn.
- Không đưa token vào URL, DOM, data attribute, analytics hoặc error report.
- Redact Authorization header và token body trong log/tracing.
- Giới hạn scope, audience và TTL để giảm thiệt hại khi token bị lộ.

BFF giảm việc JavaScript trực tiếp nắm access/refresh token, nhưng cookie session tạo ra yêu cầu CSRF. BFF vẫn cần CSRF token, SameSite, Origin validation và bảo vệ XSS.

## 11. Kiểm thử open redirect

Open redirect là endpoint nhận URL đích từ input rồi chuyển hướng mà không kiểm tra đầy đủ. Attacker có thể dùng domain tin cậy làm bước trung gian để lừa người dùng hoặc đưa authorization response tới đích không được phép.

Các tham số thường cần rà soát:

- `redirect`, `redirect_uri`, `return`, `return_to`, `next`, `continue`, `callback`.
- URL trong query, fragment, form body hoặc cấu hình deep link.
- Redirect sau login/logout và sau khi chấp nhận consent.
- URL được lấy từ header `Host`, `X-Forwarded-Host` hoặc `Referer`.
- Redirect qua nhiều bước hoặc endpoint rút gọn URL nội bộ.

### Quy tắc kiểm soát

- Với OAuth redirect URI, đăng ký URI cụ thể và so khớp chính xác theo profile; không dùng wildcard tùy tiện.
- Với điều hướng nội bộ sau login, ưu tiên route ID hoặc relative path đã kiểm tra.
- Nếu cần URL tuyệt đối, parse và canonicalize bằng thư viện URL chuẩn, sau đó so khớp scheme/host/port/path với allowlist.
- Từ chối userinfo trong URL, scheme nguy hiểm, protocol-relative URL và host lookalike.
- Không xây dựng allowlist bằng kiểm tra chuỗi kiểu `endsWith("example.com")` mà không phân tích hostname boundary.
- Không lấy đích redirect từ header do proxy/client có thể giả mạo nếu proxy trust chưa được cấu hình đúng.
- Không chuyển tiếp authorization code, token hoặc response parameter qua redirect phụ.

Ví dụ đích hợp lệ nội bộ có thể là route `/settings/profile`. Một giá trị tuyệt đối như `https://evil.example/` phải bị từ chối nếu không nằm trong allowlist. Không chỉ kiểm tra URL bắt đầu bằng `https://app.example.com`, vì URL có thể chứa userinfo hoặc hostname gây nhầm lẫn.

### Các test case open redirect

| Input | Kết quả mong đợi |
| --- | --- |
| Relative path hợp lệ như `/dashboard` | Cho phép nếu route nằm trong policy. |
| URL tuyệt đối thuộc allowlist chính xác | Cho phép nếu use case cần. |
| Domain ngoài allowlist | Từ chối hoặc chuyển tới trang mặc định an toàn. |
| Host lookalike hoặc subdomain không được phép | Từ chối. |
| URL dùng scheme khác HTTPS/route nội bộ được phép | Từ chối. |
| Protocol-relative URL bắt đầu bằng `//` | Từ chối nếu policy không cho phép. |
| URL có userinfo hoặc hostname parse bất thường | Từ chối. |
| URL chứa CR/LF hoặc ký tự điều khiển | Từ chối và không tạo header injection. |
| Redirect chain đi qua open redirect thứ hai | Từ chối hoặc kết thúc tại đích đã xác minh. |
| `post_logout_redirect_uri` chưa đăng ký | OP/client từ chối theo cấu hình. |

Không chỉ kiểm tra URL trong callback. Hãy rà soát mọi endpoint có thể redirect trước hoặc sau OAuth/OIDC flow.

## 12. Callback không mong đợi là gì?

Callback là endpoint nhận authorization response từ AS/OP. Một callback không mong đợi có thể là:

- Request không có transaction login đang chờ.
- Response được khởi tạo từ browser hoặc client khác.
- Response từ issuer không đúng với issuer của transaction.
- Response tới sai redirect URI hoặc sai client registration.
- Response chứa tham số trùng, thiếu hoặc mâu thuẫn.
- Callback dùng HTTP method/content type không được đăng ký.
- Callback được gửi lại sau khi code/state đã tiêu thụ.
- Response đến sau khi transaction hết hạn hoặc user đã hủy.
- Một trang bên ngoài điều hướng browser tới callback với dữ liệu giả.
- Mobile deep link bị ứng dụng khác bắt giữ hoặc callback URI bị đăng ký trùng.

Callback endpoint không phải một trang nhận bất kỳ query parameter nào rồi tạo session. Nó phải tìm đúng transaction đang chờ và xác minh response theo giao thức trước khi tạo session.

## 13. Ràng buộc callback với authorization transaction

Khi bắt đầu login, client nên lưu một transaction record gồm các giá trị cần thiết:

```text
transaction_id: tx-unique-42
issuer:         https://identity.example.com
client_id:      web-client-01
redirect_uri:   https://app.example.com/oidc/callback
state_hash:     <stored-state-reference>
nonce:          <stored-nonce>
code_verifier:  <secret-held-by-client>
created_at:     <timestamp>
expires_at:     <short-expiry>
status:         pending
browser_binding:<session-or-secure-correlation>
```

Đây là cấu trúc minh họa. Không nhất thiết lưu state/nonce/verifier theo đúng định dạng trên, nhưng transaction cần có liên kết an toàn với browser/client hiện tại, issuer, redirect URI và thời hạn. PKCE verifier phải được giữ bí mật và chỉ dùng cho transaction tương ứng.

Khi callback đến:

1. Xác định transaction từ state hoặc correlation handle đã lưu.
2. Xác nhận transaction thuộc browser/session hiện tại theo thiết kế.
3. Kiểm tra transaction còn `pending`, chưa hết hạn và chưa bị tiêu thụ.
4. Xác minh issuer/authorization server của response.
5. Kiểm tra response mode, HTTP method, content type và cấu trúc tham số.
6. Kiểm tra state khớp chính xác.
7. Chỉ sau đó mới gửi code cùng PKCE verifier tới token endpoint đúng issuer.
8. Xác minh token response/ID Token theo profile.
9. Đánh dấu transaction hoàn tất và xóa dữ liệu dùng một lần.

Nếu thiếu transaction hoặc có bất kỳ mismatch nào, dừng flow, không tự tạo session và không thử đổi code ở issuer khác.

## 14. Kiểm thử tham số callback trùng hoặc mâu thuẫn

Callback có thể chứa các tham số bất thường do proxy, browser, attacker hoặc lỗi client:

| Tình huống | Hành vi mong đợi |
| --- | --- |
| Có hai tham số `state` khác nhau | Từ chối response mơ hồ. |
| Có hai tham số `code` | Từ chối; không chọn tùy tiện giá trị đầu/cuối. |
| Có cả `code` và `error` | Từ chối nếu response profile không cho phép cấu trúc đó. |
| Thiếu cả `code` và `error` | Từ chối response không đầy đủ. |
| Có `code` nhưng không có state khi state được yêu cầu | Từ chối. |
| Có tham số issuer khác issuer transaction | Từ chối mix-up. |
| Có query parameter ngoài dự kiến chứa URL/HTML | Không render hoặc redirect theo dữ liệu đó. |
| Callback đã được xử lý trước đó | Từ chối replay. |
| Response đến sai HTTP method/content type | Từ chối theo response mode đã đăng ký. |

Không dựa vào quy tắc parser “first wins” hoặc “last wins” khi tham số nhạy cảm bị lặp. Parser và callback cần có semantics rõ ràng, từ chối input mơ hồ.

## 15. Phòng chống authorization server mix-up

Client có thể hỗ trợ nhiều issuer. Nếu callback không ràng buộc với issuer dự kiến, response từ AS A có thể bị xử lý như response của AS B. Điều này có thể dẫn đến gửi authorization code tới token endpoint sai hoặc chấp nhận danh tính từ issuer ngoài ý muốn.

Kiểm soát:

- Lưu issuer dự kiến trong transaction ngay khi bắt đầu flow.
- Dùng metadata/JWKS gắn với issuer đã được cấu hình và phê duyệt.
- Xác minh issuer trong authorization response theo cơ chế được hỗ trợ, chẳng hạn issuer identification response parameter.
- Với OIDC, xác minh `iss` trong ID Token và các claim khác.
- Không chọn token endpoint từ URL trong callback hoặc token chưa xác minh.
- Có thể dùng redirect URI riêng cho từng issuer nếu kiến trúc cần giảm ambiguity.
- Không dùng một callback đa issuer mà không có issuer binding và transaction binding rõ ràng.

Nếu issuer không khớp, client phải từ chối. Không fallback sang issuer “gần giống” hoặc issuer mặc định chỉ để hoàn tất login.

## 16. Kiểm thử login CSRF và account/session swapping

Login CSRF có thể xảy ra khi attacker khởi tạo một authorization flow cho chính tài khoản của họ rồi khiến browser nạn nhân hoàn tất callback đó. Nếu client không liên kết callback với transaction mà browser nạn nhân đã khởi tạo, nạn nhân có thể bị đăng nhập vào tài khoản attacker.

Hậu quả có thể gồm:

- Nạn nhân tải dữ liệu lên tài khoản attacker mà không biết.
- Nạn nhân nhập thông tin thanh toán hoặc dữ liệu cá nhân vào session không thuộc họ.
- Các thao tác tiếp theo được gắn với sai subject.
- Người dùng nhầm lẫn trạng thái tài khoản và mất khả năng truy vết hành động.

Test case:

1. Tạo authorization transaction trong browser A.
2. Tạo transaction khác trong browser B bằng tài khoản test khác.
3. Thử đưa callback/response của B sang A.
4. Xác minh A từ chối do state/transaction/browser binding không khớp.
5. Xác minh không có session mới hoặc tài khoản bị thay đổi ngoài ý muốn.

Không dùng cùng một browser profile cho cả hai bên nếu điều đó làm test không mô phỏng đúng ranh giới session. Ghi nhận session identifier/correlation ID đã được redacted để chứng minh kết quả.

## 17. Kiểm thử callback trong OIDC và xác minh ID Token

Sau khi đổi code, OIDC client phải xác minh ID Token theo OIDC Core. Callback thành công không đồng nghĩa ID Token hợp lệ.

Kiểm tra tối thiểu theo flow/profile:

- Chữ ký được xác minh bằng khóa của issuer tin cậy.
- `iss` khớp issuer của transaction.
- `aud` chứa client ID; kiểm tra `azp` khi điều kiện đặc tả yêu cầu.
- `exp` còn hiệu lực và `iat` hợp lý.
- `nonce` khớp transaction nếu request đã gửi nonce.
- Các kiểm tra bổ sung theo flow như `c_hash`/`at_hash` nếu profile yêu cầu.
- Không chấp nhận token có thuật toán hoặc key source ngoài policy.

Test các trường hợp sai chữ ký, sai issuer, sai audience, hết hạn, nonce mismatch và token được phát hành cho client khác. Client phải từ chối tạo authenticated session.

Không dùng ID Token làm access token gọi API. Không tạo session chỉ dựa trên việc callback có tham số `code` hoặc trang OP redirect về thành công.

## 18. Callback cho `form_post`, query và fragment

Response mode ảnh hưởng đến method, nơi dữ liệu xuất hiện và cookie behavior:

| Response mode | Cách callback nhận dữ liệu | Điểm cần kiểm thử |
| --- | --- | --- |
| `query` | Tham số trong URL query, thường qua GET. | URL/log/history/referrer, duplicate parameter, cookie SameSite khi redirect. |
| `form_post` | Browser POST form tới callback. | Content type, CSRF/transaction binding, cookie policy và không log body nhạy cảm. |
| `fragment` | Dữ liệu nằm trong fragment, được xử lý ở client-side. | JavaScript exposure, XSS, không gửi fragment tới server và transaction binding. |
| JARM response mode | JWT response được chuyển theo mode đã đăng ký. | Xác minh JWT, issuer/audience/time/state/jti và không trộn với tham số rời. |

Không thay đổi response mode ở client mà không kiểm tra AS registration và callback handler. Nếu `form_post` làm cookie session không được gửi do SameSite, không nên tắt cookie security một cách rộng rãi; cần thiết kế correlation/transaction binding phù hợp với browser flow và kiểm thử các browser mục tiêu.

## 19. Callback và deep link trên mobile/native app

Ứng dụng native có thể nhận authorization response qua claimed HTTPS link, universal link/app link hoặc custom URI scheme. Rủi ro gồm:

- Một ứng dụng khác đăng ký cùng custom scheme và bắt callback.
- Deep link handler chấp nhận host/path không mong đợi.
- Callback được chuyển tiếp tới màn hình hoặc route không an toàn.
- State/PKCE verifier được chia sẻ không đúng giữa app instance hoặc transaction.
- Log hệ điều hành, analytics hoặc crash report ghi lại code/token.
- Một deep link cũ được replay sau khi transaction hết hạn.

Kiểm soát:

- Ưu tiên claimed HTTPS/universal/app links đã được xác minh association khi nền tảng hỗ trợ.
- Nếu dùng custom scheme, đăng ký scheme đặc thù và áp dụng PKCE `S256`.
- Kiểm tra chính xác scheme, host, path và tham số callback.
- Gắn callback với transaction đang chờ và state; chỉ dùng một lần.
- Không lưu token/code vào clipboard, notification hoặc log.
- Kiểm thử app chưa cài, nhiều app cùng scheme, app process restart và callback đến trễ.

## 20. Kiểm thử redirect sau login/logout

Sau callback, ứng dụng thường chuyển người dùng tới trang ban đầu hoặc dashboard. Tham số `return_to`/`next` có thể tạo open redirect nếu được tin trực tiếp.

Kiểm thử:

- Đích nội bộ hợp lệ được xử lý đúng.
- Domain ngoài allowlist bị từ chối.
- URL có userinfo, hostname lookalike, scheme lạ hoặc protocol-relative bị từ chối.
- Redirect chain không đi qua endpoint open redirect khác.
- Giá trị redirect không thể chứa authorization code, access token, ID Token hoặc error response.
- `post_logout_redirect_uri` được kiểm tra theo danh sách URI đã đăng ký tại OP.
- Trạng thái lỗi callback không tự động điều hướng tới URL từ `error_uri` chưa xác minh.

Một lựa chọn an toàn là lưu route đích dưới dạng mã nội bộ trong transaction, ví dụ `destination_id=dashboard`, rồi map server-side tới route đã biết. Cách này tránh phải tin một URL tuyệt đối do client gửi.

## 21. Kiểm soát cookie và session

Cookie phiên cần được cấu hình theo vai trò và luồng:

- `Secure`: chỉ gửi qua HTTPS.
- `HttpOnly`: ngăn JavaScript đọc cookie.
- `SameSite`: giảm cookie gửi trong cross-site context; chọn giá trị theo callback/SSO flow.
- `Path` và `Domain`: giới hạn phạm vi cookie cần thiết; tránh domain quá rộng.
- Session ID: đủ entropy, rotate sau xác thực/đổi quyền và invalidate server-side khi logout.
- Idle timeout và absolute timeout: giới hạn thời gian phiên tồn tại.

Kiểm thử session fixation: session identifier trước login không được giữ nguyên làm authenticated session nếu kiến trúc yêu cầu rotate. Kiểm thử logout: cookie cũ không thể tiếp tục dùng để truy cập API, kể cả khi browser vẫn giữ bản sao cookie.

SameSite có thể ảnh hưởng đến callback qua cross-site POST hoặc iframe. Không chọn `SameSite=None` cho mọi cookie chỉ để callback hoạt động; hãy xác định cookie nào cần cross-site, đặt `Secure`, giới hạn domain/path và giữ các kiểm soát CSRF khác.

## 22. Những kiểm soát không nên nhầm lẫn

| Kiểm soát | Giúp bảo vệ | Không thay thế |
| --- | --- | --- |
| HTTPS/TLS | Bí mật và toàn vẹn dữ liệu trên kết nối. | CSRF, XSS, callback transaction binding hoặc token storage. |
| CORS | Quyền JavaScript đọc response cross-origin theo policy browser. | CSRF protection hoặc server-side authorization. |
| SameSite cookie | Giảm cookie được gửi trong một số cross-site context. | CSRF token, Origin validation hoặc authorization. |
| `state` | Liên kết OAuth authorization response với transaction. | CSRF token cho mọi endpoint dùng cookie. |
| PKCE | Ràng buộc authorization code với verifier. | State, XSS prevention hoặc redirect allowlist. |
| OIDC `nonce` | Liên kết ID Token với authentication request. | State hoặc PKCE. |
| CSP | Hạn chế nguồn thực thi script và giảm tác động XSS. | Output encoding, sanitizer và sửa DOM sink. |
| `HttpOnly` | Ngăn JavaScript đọc cookie. | Ngăn XSS gửi request dưới quyền phiên. |
| Redirect URI exact match | Ngăn response được gửi tới URI không đăng ký. | Open redirect trong trang nội bộ hoặc transaction binding. |

Một hệ thống an toàn dùng các kiểm soát bổ sung cho nhau. Không bỏ một lớp chỉ vì lớp khác đang bật.

## 23. Ma trận kiểm thử tổng hợp

| Nhóm | Test case | Kết quả mong đợi |
| --- | --- | --- |
| CSRF | Cross-site POST tới endpoint thay đổi trạng thái | Bị từ chối nếu thiếu CSRF/origin proof hợp lệ. |
| CSRF | State thiếu/sai hoặc từ transaction khác | Callback bị từ chối, không tạo session. |
| CSRF | Login response của attacker gửi sang browser nạn nhân | Bị từ chối do transaction/browser binding. |
| CSRF | GET cố thay đổi dữ liệu | Không có side effect. |
| XSS | Claim/profile chứa markup test | Render như dữ liệu, không thực thi. |
| XSS | `error_description` chứa HTML đặc biệt | Encode hoặc sanitize đúng context. |
| XSS | DOM sink nhận query parameter | Không đưa dữ liệu không tin cậy vào sink thực thi. |
| XSS | CSP report và browser enforcement | Policy hoạt động; không dựa vào report-only như kiểm soát cuối. |
| Open redirect | `next` trỏ tới domain ngoài | Từ chối hoặc dùng route mặc định an toàn. |
| Open redirect | Host lookalike/userinfo/protocol-relative | Từ chối. |
| Open redirect | Redirect chain qua endpoint thứ hai | Không thoát allowlist. |
| Callback | Code/state duplicate hoặc code+error cùng tồn tại | Từ chối input mơ hồ. |
| Callback | Callback không có transaction chờ | Từ chối, không tạo session. |
| Callback | Issuer sai hoặc response từ AS khác | Từ chối mix-up. |
| Callback | Callback replay sau khi transaction hoàn tất | Từ chối. |
| Callback | Method/content type không đúng response mode | Từ chối. |
| OIDC | ID Token sai signature/iss/aud/exp/nonce | Từ chối xác thực. |
| Mobile | Deep link từ app/host không tin cậy | Không hoàn tất authorization transaction. |
| Session | Session ID cũ sau login/logout | Không thể dùng lại theo policy. |
| Logging | URL/header/body có code/token/verifier | Secret được redacted, không ghi thô. |

## 24. Quy trình thực hiện một vòng kiểm thử

1. **Chuẩn bị:** xác định client, issuer, test account, redirect URI, response mode, browser/device và môi trường.
2. **Ghi baseline:** lưu request/response đã redacted, transaction ID và kết quả login hợp lệ.
3. **Thay đổi một điều kiện:** ví dụ state sai, issuer sai, URL ngoài allowlist hoặc input HTML test.
4. **Quan sát cả client và server:** callback response, session state, token endpoint, API access và audit log.
5. **Xác minh side effect:** request bị từ chối có tạo session, đổi dữ liệu, phát token hoặc redirect ra ngoài không?
6. **Kiểm tra hồi quy:** luồng login hợp lệ vẫn hoạt động với cấu hình bảo mật đã sửa.
7. **Lưu bằng chứng:** test ID, thời điểm, phiên bản cấu hình, kết quả và log đã loại bỏ credential.
8. **Tạo finding:** mô tả điều kiện, tác động, exploit path ở mức cần thiết, kiểm soát thiếu, owner và thời hạn.

Không chỉ dựa vào HTTP status code. Một callback có thể trả 200 nhưng vẫn tạo session sai; một request có thể trả 302 nhưng đã rò rỉ dữ liệu qua Location header. Hãy kiểm tra side effect và trạng thái cuối.

## 25. Ví dụ: kiểm thử callback bất thường

Giả sử web client dùng Authorization Code + PKCE và lưu transaction theo session browser. Một test an toàn có thể thực hiện:

1. Mở browser test và bắt đầu login; ghi lại transaction ID và state ở môi trường test mà không đưa secret vào báo cáo.
2. Hoàn tất một login hợp lệ để xác nhận baseline.
3. Tạo một transaction mới rồi gửi callback test thiếu state.
4. Xác minh callback bị từ chối, không gọi token endpoint và không tạo session.
5. Gửi callback với state của transaction cũ đã hoàn tất.
6. Xác minh replay bị từ chối.
7. Gửi callback có state của browser/session khác.
8. Xác minh client không gắn response vào session hiện tại.
9. Kiểm tra log và trace không có code, access token, refresh token hoặc PKCE verifier.

Test này chứng minh callback có transaction binding và one-time processing. Nó không thay thế các test riêng cho chữ ký/issuer/audience của ID Token, PKCE enforcement tại AS hoặc redirect URI registration.

## 26. Checklist trước khi đưa vào sử dụng

- [ ] Liệt kê mọi login, callback, logout, redirect và endpoint thay đổi trạng thái.
- [ ] Phân biệt CSRF của authorization callback với CSRF trên BFF/application endpoint.
- [ ] Tạo state ngẫu nhiên theo từng transaction và ràng buộc với browser/session.
- [ ] Dùng PKCE `S256`; giữ verifier bí mật và đúng transaction.
- [ ] Với OIDC, dùng và xác minh nonce trong ID Token.
- [ ] Từ chối state thiếu, sai, hết hạn, replay hoặc thuộc browser khác.
- [ ] Bảo vệ endpoint cookie bằng CSRF token, SameSite và Origin/Referer validation phù hợp.
- [ ] Không dùng GET cho thao tác thay đổi trạng thái.
- [ ] Encode output theo context và sanitize HTML bằng thư viện phù hợp.
- [ ] Áp dụng CSP và Trusted Types khi nền tảng hỗ trợ; không coi chúng là biện pháp duy nhất.
- [ ] Giảm token exposure: BFF/secure storage, không lưu token vào URL, DOM hoặc log.
- [ ] Allowlist redirect destination; không tin `next`/`return_to` tùy ý.
- [ ] Đăng ký exact redirect URI và kiểm tra `post_logout_redirect_uri`.
- [ ] Callback xác minh transaction, issuer, state, response mode, method và content type.
- [ ] Từ chối duplicate parameter, code+error mâu thuẫn, callback không có transaction và replay.
- [ ] Chống issuer mix-up với nhiều AS/OP.
- [ ] Xác minh ID Token theo OIDC Core trước khi tạo authenticated session.
- [ ] Kiểm thử deep link/universal link và custom scheme trên mobile.
- [ ] Kiểm tra cookie flags, session rotation, timeout và logout invalidation.
- [ ] Kiểm tra log/tracing/analytics không chứa authorization code, token, state hoặc verifier.
- [ ] Chạy positive và negative test trên cấu hình gần production; lưu bằng chứng đã redacted.

CSRF, XSS, open redirect và callback không mong đợi nằm ở các ranh giới khác nhau nhưng có thể kết hợp để chiếm session hoặc làm lộ token. `state`, PKCE và nonce bảo vệ các phần khác nhau của authorization transaction; CSRF token và cookie policy bảo vệ endpoint dùng session; output encoding, sanitizer và CSP giảm XSS; redirect allowlist cùng callback transaction binding ngăn điều hướng và response ngoài ý muốn. Trước go-live, cần kiểm tra cả hành vi bị từ chối lẫn side effect để chứng minh các lớp bảo vệ hoạt động cùng nhau.

## Tài liệu tham khảo

- [RFC 6749 – The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7636 – Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 9207 – OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html)
- [OWASP Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html)
