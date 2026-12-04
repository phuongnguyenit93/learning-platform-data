# CSRF khi dùng cookie và tương quan giao dịch OAuth

Trong ứng dụng trình duyệt, cookie phiên thường được gửi tự động theo quy tắc của browser. Đặc điểm này giúp ứng dụng duy trì đăng nhập, nhưng cũng tạo ra rủi ro Cross-Site Request Forgery (CSRF): một trang web khác có thể khiến browser của người dùng gửi request đến ứng dụng đang đăng nhập, và browser có thể tự đính kèm cookie phiên vào request đó.

OAuth 2.0 và OpenID Connect có một dạng rủi ro liên quan: kẻ tấn công có thể cố đưa authorization response của một giao dịch khác vào callback của ứng dụng, khiến phiên đăng nhập hoặc tài khoản được liên kết sai. Ứng dụng phải ràng buộc authorization request, callback, browser session và quyết định xác thực với cùng một giao dịch. Tham số state, PKCE và nonce giải quyết các phần khác nhau của bài toán này.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, nơi OAuth 2.0 được dùng cho ủy quyền và OIDC bổ sung xác thực người dùng. Nội dung tập trung vào bảo vệ cookie và tương quan giao dịch cho browser application, BFF và SPA; không phụ thuộc Java, Spring hoặc Spring Security.

## 1. CSRF là gì?

Cross-Site Request Forgery là kiểu tấn công trong đó attacker khiến browser của nạn nhân gửi request đến một ứng dụng mà nạn nhân đã đăng nhập. Browser có thể tự gửi cookie phiên hợp lệ cùng request, khiến server nhầm request do attacker khởi tạo là hành động của người dùng.

Ví dụ:

1. Người dùng đăng nhập vào portal ngân hàng tại app.example.
2. Browser lưu session cookie của portal.
3. Người dùng mở một trang độc hại ở attacker.example trong cùng browser.
4. Trang độc hại khiến browser gửi request đến endpoint chuyển tiền của app.example.
5. Nếu endpoint dựa vào cookie phiên mà không kiểm tra CSRF, server có thể xử lý request dưới phiên đăng nhập của nạn nhân.

Attacker thường không cần đọc response. Mục tiêu là khiến server thực hiện một hành động có side effect bằng quyền của nạn nhân.

CSRF khác với XSS. CSRF lợi dụng việc browser tự gửi credential; XSS thực thi mã không tin cậy trong origin của ứng dụng và có thể đọc dữ liệu hoặc thực hiện request như ứng dụng. Hai loại tấn công có thể kết hợp, vì vậy cần phòng vệ cả hai.

## 2. Vì sao cookie tạo ra rủi ro CSRF?

Cookie phiên thường được cấu hình theo domain, path, expiry và thuộc tính SameSite. Khi request phù hợp với các quy tắc đó, browser tự đính kèm cookie mà JavaScript của trang khởi tạo request không cần đọc được giá trị cookie.

Đây là cơ chế tiện lợi cho xác thực dựa trên phiên, nhưng server không thể chỉ dựa vào sự hiện diện của cookie để kết luận người dùng chủ động gửi request. Cookie chứng minh browser đang mang một phiên, không chứng minh ý định của người dùng đối với hành động cụ thể.

Các request dễ cần CSRF protection gồm:

- Chuyển tiền, tạo đơn hàng hoặc thanh toán.
- Thay đổi email, mật khẩu, MFA hoặc thông tin tài khoản.
- Mời người dùng, thay đổi role hoặc cấu hình tenant.
- Tạo API key, liên kết thiết bị hoặc cấp quyền OAuth.
- Đăng xuất, hủy liên kết tài khoản hoặc thay đổi consent.
- Thao tác quản trị và cập nhật dữ liệu.

Không tạo side effect bằng GET. Các thao tác thay đổi trạng thái nên dùng method phù hợp như POST, PUT, PATCH hoặc DELETE và được bảo vệ bằng CSRF controls.

## 3. Phân biệt CSRF cookie với Bearer token trong Authorization header

Trong mô hình cookie session, browser tự đính kèm cookie theo quy tắc domain/path/SameSite. Một website khác có thể kích hoạt request mà không biết giá trị cookie, nên server cần kiểm tra request có nguồn gốc và token chống CSRF phù hợp.

Với Bearer access token được JavaScript chủ động đặt vào Authorization header, browser không tự thêm token đó vào request cross-site. Attacker từ origin khác thường không đọc được token và không tự đặt header này nếu không có quyền thực thi trong origin của ứng dụng. Tuy nhiên, điều đó không loại bỏ mọi rủi ro:

- Nếu token nằm trong localStorage hoặc bị lộ qua XSS, attacker có thể sử dụng token.
- Nếu API chấp nhận đồng thời cookie và Bearer token, đường cookie vẫn có thể có CSRF.
- Nếu CORS cấu hình sai hoặc server chấp nhận credential theo cách không dự kiến, rủi ro có thể tăng.
- XSS trong origin của ứng dụng có thể thực hiện request với quyền của người dùng.
- Browser extension độc hại hoặc thiết bị bị xâm nhập nằm ngoài giả định bảo vệ thông thường.

Không áp dụng cùng một kết luận cho mọi cơ chế credential. Hãy xác định request được xác thực bằng cookie, Bearer header hay kết hợp nhiều nguồn trước khi chọn CSRF control.

## 4. Các dạng CSRF cần nhận diện trong browser application

| Dạng | Mục tiêu | Ví dụ |
|---|---|---|
| State-changing CSRF | Thay đổi dữ liệu dưới phiên của nạn nhân | Gửi request đổi email |
| Login CSRF / session swapping | Gắn browser của nạn nhân vào tài khoản do attacker kiểm soát | Nạn nhân vô tình đăng nhập vào tài khoản attacker |
| OAuth authorization response injection | Đưa code hoặc error từ giao dịch khác vào callback | Callback nhận code không thuộc giao dịch đã khởi tạo |
| Consent/connection CSRF | Làm nạn nhân liên kết hoặc cấp quyền cho client không mong muốn | Kết nối ứng dụng bên thứ ba |
| Logout CSRF | Ép người dùng đăng xuất hoặc làm gián đoạn phiên | Gọi endpoint logout từ trang ngoài |

Các dạng này có thể dùng cùng một số biện pháp, nhưng không nên cho rằng một CSRF token duy nhất tự động giải quyết mọi vấn đề tương quan OAuth.

## 5. Cookie attributes: Secure, HttpOnly và SameSite

Các thuộc tính cookie giúp giảm bề mặt tấn công:

| Thuộc tính | Tác dụng | Giới hạn |
|---|---|---|
| Secure | Browser chỉ gửi cookie qua HTTPS | Không ngăn CSRF nếu request vẫn đi qua HTTPS |
| HttpOnly | JavaScript không đọc cookie qua document.cookie | Không ngăn browser tự gửi cookie; không ngăn XSS thực hiện request |
| SameSite=Lax | Hạn chế cookie trong nhiều cross-site request; vẫn cho phép một số top-level safe navigation | Không thay thế CSRF token cho mọi luồng |
| SameSite=Strict | Hạn chế cookie mạnh hơn với điều hướng cross-site | Có thể làm mất cookie trong luồng quay về từ identity provider |
| SameSite=None; Secure | Cho phép cookie trong cross-site context theo chính sách browser | Cần bảo vệ CSRF khác; browser có thể hạn chế third-party cookie |

Ví dụ cookie phiên:

~~~http
Set-Cookie: __Host-app_session=SESSION_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Prefix __Host- yêu cầu cookie Secure, Path=/ và không có Domain attribute trong các browser hỗ trợ quy tắc này. Nó giúp giảm một số rủi ro cookie injection từ subdomain. Tên và thuộc tính cần được chọn theo kiến trúc thật.

SameSite là một lớp phòng vệ hữu ích, không phải bằng chứng duy nhất rằng request là same-origin hoặc người dùng có chủ ý.

## 6. Chọn SameSite theo luồng OAuth/OIDC

Ứng dụng thường chuyển browser từ relying party (RP/client) sang OpenID Provider (OP/authorization server), sau đó quay lại callback. Đây là top-level navigation cross-site.

- Với callback dùng response mode query, browser thường quay về RP bằng top-level GET. Cookie SameSite=Lax thường được gửi trong tình huống điều hướng top-level an toàn này.
- Với response mode form_post, OP gửi authorization response về RP bằng cross-site POST. Cookie Lax thường không được gửi trong cross-site POST, nên cơ chế tương quan phụ thuộc cookie Lax có thể thất bại.
- SameSite=Strict có thể không được gửi khi browser quay về RP từ OP, khiến ứng dụng không tìm thấy phiên đã khởi tạo giao dịch.
- SameSite=None; Secure có thể cần cho một số cross-site POST flow, nhưng mở rộng phạm vi gửi cookie và đòi hỏi CSRF token cùng kiểm soát origin chặt chẽ.

Không hạ toàn bộ cookie phiên xuống SameSite=None chỉ để sửa callback lỗi. Trước tiên hãy xác định response mode, cookie nào cần được gửi, và có thể dùng server-side transaction store hoặc callback GET phù hợp hay không. Cấu hình cookie cần được kiểm thử trên browser mục tiêu và trong điều kiện privacy controls thực tế.

## 7. CSRF token kiểu synchronizer token

Synchronizer token pattern tạo một token khó đoán gắn với session phía server. Ứng dụng đưa token vào form hoặc request header; khi nhận request thay đổi trạng thái, server so sánh token gửi lên với token gắn với phiên.

Ví dụ form:

~~~html
<form method="post" action="/profile/email">
  <input type="hidden" name="csrf_token" value="RANDOM_SESSION_BOUND_VALUE">
  <input type="email" name="email">
  <button type="submit">Cập nhật</button>
</form>
~~~

Ví dụ request dùng custom header:

~~~http
POST /api/profile/email HTTP/1.1
Cookie: __Host-app_session=SESSION_VALUE
Content-Type: application/json
X-CSRF-Token: RANDOM_SESSION_BOUND_VALUE

{"email":"new@example.com"}
~~~

Server cần:

- Sinh token bằng bộ sinh số ngẫu nhiên mật mã.
- Gắn token với session hoặc transaction phù hợp.
- Kiểm tra token ở mọi state-changing endpoint dùng cookie authentication.
- So sánh an toàn và từ chối token thiếu, sai hoặc hết hạn.
- Không ghi token vào log hoặc URL.
- Làm mới hoặc vô hiệu token theo vòng đời session.

Attacker từ origin khác không thể đọc token trong trang của ứng dụng do same-origin policy, nên khó đưa token đúng vào request. Nếu attacker có XSS trong origin ứng dụng, họ có thể đọc token; CSRF token không thay thế XSS defense.

## 8. Double-submit cookie pattern

Một mô hình khác là double-submit cookie: server đặt một CSRF cookie và client gửi lại cùng giá trị trong một request header hoặc body. Server kiểm tra hai giá trị trùng nhau.

Mô hình đơn giản có thể bị cookie injection hoặc cookie tossing nếu attacker kiểm soát subdomain có thể đặt cookie cùng tên. Vì vậy, không nên chỉ so sánh hai chuỗi tùy ý mà không ràng buộc với session.

Một cách chắc chắn hơn là signed double-submit token: token có chữ ký hoặc MAC, được ràng buộc với session identifier và có kiểm tra integrity. Cookie CSRF không cần HttpOnly nếu JavaScript phải đọc để gửi header, nhưng cookie phiên chính vẫn nên HttpOnly. Cần đánh giá rủi ro subdomain và cấu hình host-only cookie.

Synchronizer token thường dễ lý giải hơn khi server có session store. Double-submit có thể phù hợp với một số kiến trúc stateless, nhưng cần triển khai đúng và không được xem là tự an toàn chỉ vì có hai bản sao.

## 9. Kiểm tra Origin, Referer và Fetch Metadata

Server có thể dùng request metadata làm lớp phòng vệ bổ sung:

- Origin: kiểm tra origin của request đối với state-changing request.
- Referer: dùng như tín hiệu bổ sung khi Origin không có, tùy chính sách privacy.
- Sec-Fetch-Site: phân biệt same-origin, same-site, cross-site hoặc none.
- Sec-Fetch-Mode và Sec-Fetch-Dest: bổ sung ngữ cảnh về loại request.

Với endpoint nhạy cảm, có thể từ chối request cross-site nếu endpoint chỉ được gọi từ ứng dụng cùng origin. Cần xử lý rõ trường hợp header vắng mặt do browser, proxy hoặc client không gửi; không tự động coi thiếu metadata là an toàn.

Same-site không đồng nghĩa same-origin. Một subdomain bị chiếm quyền có thể được xem là same-site với ứng dụng chính trong một số tình huống cookie. Vì vậy, kiểm tra Origin chính xác thường có giá trị hơn chỉ dựa vào khái niệm site.

## 10. CORS không thay thế CSRF protection

CORS quy định browser có cho phép JavaScript ở origin khác đọc response hay không và trong một số trường hợp có cho gửi request với header/method không đơn giản hay không. CORS không phải cơ chế xác thực người dùng và không bảo đảm mọi request cross-site đều bị chặn.

HTML form có thể gửi một số request cross-origin đơn giản mà không cần preflight. Browser có thể gửi cookie phù hợp theo SameSite. Nếu endpoint chấp nhận form-urlencoded hoặc multipart và không có CSRF control, attacker có thể vẫn tạo request có side effect dù không đọc được response.

Cấu hình CORS an toàn vẫn quan trọng:

- Allowlist origin cụ thể.
- Không phản chiếu Origin tùy ý.
- Chỉ cho phép method/header cần thiết.
- Không dùng wildcard origin cùng credentialed request.
- Chỉ bật Access-Control-Allow-Credentials khi cần và hiểu phạm vi.
- Không coi CORS success là authorization.

## 11. OAuth state dùng để làm gì?

Tham số state liên kết authorization response với authorization request mà client đã khởi tạo. Client tạo giá trị ngẫu nhiên khó đoán, lưu transaction tương ứng và gửi state trong authorization request. Khi browser quay lại callback, client kiểm tra state có khớp giao dịch đang chờ hay không.

Ví dụ authorization request:

~~~http
GET /authorize?
  response_type=code&
  client_id=web-client&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&
  scope=openid%20profile&
  state=RANDOM_TRANSACTION_STATE&
  code_challenge=BASE64URL_CHALLENGE&
  code_challenge_method=S256
~~~

Khi callback đến:

~~~http
GET /oauth/callback?code=AUTHORIZATION_CODE&state=RANDOM_TRANSACTION_STATE
~~~

Client phải tìm transaction đã lưu, xác minh state chính xác và chỉ sau đó mới đổi code. Không xử lý code hoặc error response nếu state không hợp lệ.

State nên là giá trị opaque, không chứa thông tin nhạy cảm hoặc dữ liệu quyền có thể bị sửa. Nếu state chứa tham chiếu transaction, tham chiếu đó phải khó đoán và được xác minh phía server.

## 12. State phải gắn với browser session và transaction cụ thể

Chỉ tạo một chuỗi random rồi so sánh lại chưa đủ nếu ứng dụng không ràng buộc nó với browser đã bắt đầu đăng nhập. Attacker có thể tự khởi tạo flow trong browser của họ, lấy state/code rồi tìm cách đưa callback vào browser nạn nhân.

Transaction record phía RP có thể chứa:

| Trường | Vai trò |
|---|---|
| state_hash hoặc state reference | Định danh giao dịch, tránh lưu giá trị thô nếu thiết kế hỗ trợ |
| browser_session_id | Phiên browser đã khởi tạo giao dịch |
| issuer | OP/authorization server được chọn |
| client_id | Client registration |
| redirect_uri | Callback URI đã dùng |
| code_verifier | PKCE verifier riêng của giao dịch |
| nonce | Giá trị OIDC nonce nếu có |
| created_at / expires_at | Thời điểm tạo và hết hạn |
| status | pending, completed, failed, consumed |
| return_path | Đường quay lại đã được allowlist |

Khi callback đến, ứng dụng phải xác định được browser session ban đầu và transaction tương ứng. Nếu không thể chứng minh callback thuộc phiên đã khởi tạo, từ chối và yêu cầu bắt đầu lại.

Không dùng một state cố định cho mọi đăng nhập. Không dùng một biến global duy nhất bị ghi đè khi người dùng mở nhiều tab. Mỗi giao dịch cần state riêng, TTL riêng và chỉ được tiêu thụ một lần.

## 13. Login CSRF và session swapping

Login CSRF có thể xảy ra khi attacker tạo authorization flow bằng tài khoản của họ rồi khiến browser nạn nhân hoàn tất callback chứa code thuộc giao dịch đó. Nếu RP không ràng buộc response với browser transaction, nạn nhân có thể bị đăng nhập vào tài khoản của attacker.

Hậu quả có thể nghiêm trọng: nạn nhân tải dữ liệu cá nhân lên tài khoản attacker, liên kết dịch vụ hoặc lưu thông tin thanh toán vào sai tài khoản.

Biện pháp:

- State ngẫu nhiên, duy nhất và gắn với browser session ban đầu.
- Kiểm tra state trước khi đổi authorization code.
- Dùng PKCE S256 với verifier riêng cho từng transaction.
- Với OIDC, kiểm tra nonce trong ID token.
- Xoay session ID sau khi đăng nhập thành công để chống session fixation.
- Không tự động gắn tài khoản hoặc chấp nhận callback không có transaction đang chờ.
- Yêu cầu xác nhận lại khi liên kết tài khoản bên thứ ba hoặc thay đổi danh tính đang đăng nhập.

## 14. PKCE bổ sung gì cho tương quan giao dịch?

Proof Key for Code Exchange (PKCE) tạo một cặp code_verifier và code_challenge cho từng authorization transaction. Client gửi challenge trong authorization request và giữ verifier; khi đổi authorization code tại token endpoint, client gửi verifier để authorization server kiểm tra.

Với S256:

~~~text
code_challenge = BASE64URL(SHA256(code_verifier))
~~~

PKCE ngăn bên chỉ lấy được authorization code đổi code nếu không có verifier tương ứng. Nó đặc biệt quan trọng với public client, nhưng cũng hữu ích cho confidential client.

PKCE không nên bị xem là lý do bỏ qua state trong mọi kiến trúc. Một số profile và threat model cho phép PKCE cung cấp CSRF protection khi client bảo đảm verifier là bí mật, duy nhất và ràng buộc với đúng transaction. Tuy nhiên, state vẫn là cơ chế tương quan rõ ràng, hỗ trợ phát hiện response sai giao dịch và được dùng rộng rãi. Hãy tuân theo OAuth Security BCP và profile của provider.

Không tái sử dụng code_verifier giữa các transaction. Không lưu verifier ở nơi attacker cross-site có thể đọc. Với BFF, lưu verifier trong transaction store server-side; với SPA, dùng vùng lưu tạm phù hợp và bảo vệ trước XSS.

## 15. OIDC nonce khác state như thế nào?

OIDC nonce là giá trị client gửi trong Authentication Request và nhận lại trong ID token. Client so sánh nonce trong ID token với giá trị đã lưu cho transaction để phát hiện ID token bị phát lại hoặc không thuộc authentication request hiện tại.

| Tham số | Được gửi ở đâu | Kiểm tra ở đâu | Mục tiêu |
|---|---|---|---|
| state | Authorization Request, trả về trong authorization response | RP callback | Tương quan callback với browser transaction, phòng CSRF |
| code_verifier | Giữ tại client, gửi ở token request | Token endpoint | Ràng buộc authorization code với client transaction |
| nonce | Authentication Request, trả về trong ID token | OIDC client xác minh ID token | Ràng buộc ID token với authentication request |

Nonce không thay state. State không thay nonce. PKCE không thay việc xác minh ID token. Mỗi cơ chế bảo vệ một ranh giới khác nhau.

## 16. Kiểm tra issuer và mix-up defense

Nếu client hỗ trợ nhiều authorization server/issuer, callback cần được ràng buộc với issuer đã chọn khi bắt đầu giao dịch. Nếu không, attacker có thể tìm cách làm client xử lý authorization response từ issuer không đúng.

Các biện pháp:

- Lưu issuer dự kiến trong transaction record.
- Kiểm tra authorization response issuer identifier nếu provider hỗ trợ RFC 9207.
- Nếu không có issuer response parameter, dùng cơ chế phân biệt issuer/callback theo profile và cấu hình đã định.
- Khi đổi code, dùng đúng token endpoint và client configuration của issuer đã khởi tạo giao dịch.
- Xác minh ID token issuer, audience, signature và nonce theo OIDC.
- Không chọn issuer bằng cách tin tham số tùy ý trong callback.

Không lấy endpoint token/JWKS từ URL do callback hoặc token chưa xác minh cung cấp. Issuer và endpoint phải đến từ cấu hình hoặc discovery đã được tin cậy.

## 17. Callback GET và response mode form_post

Authorization response thường có thể quay về RP bằng query parameters trong top-level GET hoặc qua response mode form_post tùy provider.

### Callback GET

Ví dụ:

~~~http
GET /oauth/callback?code=AUTHORIZATION_CODE&state=STATE_VALUE HTTP/1.1
Host: app.example.com
Cookie: __Host-app_session=SESSION_VALUE
~~~

Top-level GET thường tương thích hơn với SameSite=Lax session cookie. Tuy nhiên, code và state trong URL có thể xuất hiện trong browser history, proxy log và monitoring. Callback cần redaction, Cache-Control: no-store, Referrer-Policy phù hợp và chuyển hướng sạch sau khi xử lý.

### Callback form_post

Ví dụ:

~~~http
POST /oauth/callback HTTP/1.1
Host: app.example.com
Content-Type: application/x-www-form-urlencoded

code=AUTHORIZATION_CODE&state=STATE_VALUE
~~~

Đây là cross-site POST từ OP về RP. Cookie SameSite=Lax thường không được gửi trong trường hợp này. Nếu callback phụ thuộc cookie phiên, cần thiết kế cơ chế correlation tương thích và an toàn, chẳng hạn cookie correlation có SameSite=None; Secure được giới hạn mục đích, hoặc một transaction mechanism khác được kiểm soát. Không nới lỏng cookie phiên toàn ứng dụng một cách tùy tiện.

Dù dùng response mode nào, RP vẫn phải xác minh state/transaction, issuer, PKCE và các kiểm tra OIDC cần thiết.

## 18. Xử lý callback an toàn

Callback là endpoint nhạy cảm vì nó nhận authorization response từ một origin khác. Quy trình xử lý:

1. Chỉ nhận response tại redirect URI đã đăng ký chính xác.
2. Xác định browser session/correlation context đã khởi tạo giao dịch.
3. Đọc state và tìm transaction đang pending.
4. Kiểm tra transaction chưa hết hạn, chưa được tiêu thụ và gắn với session hiện tại.
5. Kiểm tra issuer/authorization server đúng giao dịch.
6. Nếu response chứa error, vẫn kiểm tra state trước khi xử lý lỗi.
7. Nếu response chứa code, đổi code với đúng token endpoint và code_verifier.
8. Xác minh ID token nếu dùng OIDC, gồm signature, iss, aud, exp và nonce.
9. Tiêu thụ transaction một cách nguyên tử.
10. Xoay session ID và tạo phiên ứng dụng mới sau đăng nhập thành công.
11. Redirect đến một đường dẫn nội bộ đã allowlist, xóa code/state khỏi URL.

Không dùng callback để redirect đến URL tùy ý trong state hoặc query parameter. Đây có thể tạo open redirect. Không tải ảnh, script hoặc analytics bên thứ ba trên trang callback trước khi loại bỏ code/state khỏi URL.

## 19. Nhiều tab và nhiều giao dịch đồng thời

Người dùng có thể mở nhiều tab, đăng nhập nhiều tài khoản hoặc bắt đầu nhiều authorization flow song song. Nếu ứng dụng chỉ lưu một state, một nonce hoặc một code_verifier cho mỗi session, giao dịch mới có thể ghi đè giao dịch cũ.

Cần:

- Tạo transaction ID và state riêng cho mỗi lần bắt đầu.
- Lưu nhiều transaction pending trong cùng browser session.
- Ràng buộc từng verifier, nonce, issuer và redirect URI với đúng state.
- Chỉ tiêu thụ transaction tương ứng callback.
- Dùng thao tác atomic để ngăn callback replay hoặc hai request đồng thời cùng consume.
- Giới hạn số transaction pending và TTL để tránh lạm dụng.
- Khi logout hoặc đổi tài khoản, xử lý các transaction đang chờ theo policy.

Không dùng một state global hoặc một cookie chứa giá trị bị ghi đè giữa các tab. Có thể dùng server-side transaction store với khóa riêng cho từng giao dịch.

## 20. BFF và SPA: cookie vẫn cần CSRF protection

Backend-for-Frontend (BFF) giữ access token và refresh token ở server-side. Browser chỉ nhận session cookie HttpOnly; BFF gọi API phía sau bằng access token.

Mô hình này giảm việc JavaScript trực tiếp nắm giữ OAuth token, nhưng browser vẫn gửi cookie BFF tự động. Vì vậy, endpoint BFF thay đổi trạng thái vẫn cần CSRF protection.

Với SPA giữ token và chủ động gửi Bearer Authorization header, CSRF risk theo kiểu ambient cookie thường thấp hơn cho API token-only. Tuy nhiên, ứng dụng vẫn cần bảo vệ các endpoint cookie session như login, logout, account linking và BFF routes nếu có. XSS vẫn có thể đánh cắp token hoặc thực hiện request trong origin.

Không coi BFF là cách loại bỏ CSRF. BFF thay đổi nơi lưu token và trust boundary; nó không thay thế CSRF token, SameSite, Origin validation hoặc authorization.

## 21. Logout và các thao tác nhạy cảm cũng cần CSRF protection

Logout có thể bị lợi dụng để ép người dùng đăng xuất, làm gián đoạn phiên hoặc tạo điều kiện cho một luồng đăng nhập khác. Không nên thực hiện logout bằng GET chỉ vì tiện lợi.

Các thao tác nhạy cảm khác gồm:

- Liên kết hoặc hủy liên kết tài khoản bên thứ ba.
- Cấp hoặc thu hồi consent.
- Thay đổi email, password hoặc MFA.
- Thêm thiết bị tin cậy.
- Tạo hoặc xóa API key.
- Thay đổi tenant, role hoặc quyền.

Các endpoint này cần method state-changing, CSRF token và kiểm tra Origin/Fetch Metadata theo policy. Với OAuth account linking, phải xác nhận người dùng hiện tại, state của transaction và issuer/account được liên kết; không tự động gắn identity chỉ vì callback hợp lệ về mặt chữ ký.

## 22. Session fixation và xoay session sau đăng nhập

Attacker có thể tìm cách khiến nạn nhân dùng một session identifier mà attacker đã biết hoặc kiểm soát. Nếu ứng dụng giữ nguyên session ID trước và sau khi đăng nhập, attacker có thể tận dụng session fixation.

Sau khi authentication thành công:

- Sinh session ID mới.
- Vô hiệu session ID cũ.
- Chuyển dữ liệu session cần thiết theo cách có kiểm soát.
- Gắn principal đã xác minh với session mới.
- Tiêu thụ OAuth transaction.
- Thiết lập cookie mới với Secure, HttpOnly và SameSite phù hợp.

Không chỉ thay giá trị cookie ở browser mà để session cũ còn hoạt động trên server. Cần vô hiệu session identifier cũ tại session store.

## 23. Error handling và failure mode

Nếu state sai, transaction không tồn tại, session không khớp hoặc nonce không đúng, ứng dụng phải từ chối callback. Không cố tiếp tục xử lý code “để thử xem có đăng nhập được không”.

| Tình huống | Xử lý |
|---|---|
| Thiếu state | Từ chối callback |
| State không khớp | Từ chối và ghi security event |
| State hết hạn/đã dùng | Từ chối, yêu cầu bắt đầu lại |
| Browser session không khớp | Từ chối callback |
| Issuer không đúng transaction | Từ chối, không đổi code với endpoint sai |
| PKCE verifier sai | Token endpoint từ chối code exchange |
| OIDC nonce sai | Không chấp nhận ID token/session |
| Authorization server trả error | Chỉ xử lý sau khi state được xác minh |
| CSRF token thiếu/sai | Từ chối state-changing request |

Không tiết lộ chi tiết transaction hoặc tài khoản của người khác trong error page. Có thể cung cấp request ID và hướng dẫn bắt đầu lại. Log reason code nhưng không log code, verifier, token hoặc cookie.

## 24. Kiểm thử CSRF và OAuth transaction correlation

Kiểm thử cần xác nhận cả request hợp lệ lẫn request tấn công bị từ chối.

| Ca kiểm thử | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Cookie CSRF cơ bản | Trang ngoài gửi form POST đến endpoint cập nhật | Bị từ chối khi thiếu CSRF token |
| CSRF token sai | Request có cookie hợp lệ nhưng token CSRF không khớp | 403 hoặc từ chối theo policy |
| Origin ngoài | State-changing request có Origin không nằm allowlist | Từ chối |
| SameSite | Thử top-level GET, cross-site POST và form_post | Cookie được gửi đúng như policy dự kiến; flow không phụ thuộc giả định sai |
| State thiếu/sai | Callback không có state hoặc state khác transaction | Không đổi code |
| Login CSRF | Code của tài khoản attacker được đưa vào browser nạn nhân | Từ chối vì không có transaction gắn với browser session |
| PKCE mismatch | Code verifier không thuộc giao dịch | Token endpoint từ chối |
| Nonce mismatch | ID token chứa nonce khác transaction | Không tạo session |
| Callback replay | Gửi lại callback đã tiêu thụ | Từ chối |
| Multi-tab | Hai flow song song trong cùng browser | Mỗi callback chỉ hoàn tất transaction của nó |
| Issuer mix-up | Response từ issuer khác transaction | Từ chối |
| Logout CSRF | Trang ngoài gọi logout bằng GET/POST | GET không làm side effect; POST cần CSRF protection |

Nên kiểm thử trên browser thật với cookie policy và privacy setting khác nhau. Test unit có thể xác minh policy logic, nhưng không thay thế kiểm thử browser navigation, cookie SameSite và form_post.

## 25. Checklist triển khai browser OAuth/OIDC an toàn

Trước khi đưa browser application vào production, hãy xác nhận:

- [ ] Xác định rõ endpoint nào dùng cookie session và endpoint nào dùng Bearer header.
- [ ] Mọi state-changing cookie-authenticated request đều có CSRF protection.
- [ ] Cookie session dùng Secure, HttpOnly và SameSite phù hợp; không xem SameSite là biện pháp duy nhất.
- [ ] Không thực hiện side effect bằng GET.
- [ ] Có synchronizer token hoặc signed double-submit token được ràng buộc đúng session.
- [ ] Kiểm tra Origin/Referer và Fetch Metadata theo policy phù hợp.
- [ ] CORS không bị coi là CSRF protection.
- [ ] Mỗi OAuth authorization transaction có state ngẫu nhiên, duy nhất, TTL và one-time use.
- [ ] State gắn với browser session đã khởi tạo flow.
- [ ] Mỗi transaction có PKCE verifier riêng và dùng S256.
- [ ] OIDC nonce được tạo và xác minh riêng với state.
- [ ] Issuer, redirect URI, token endpoint và JWKS được ràng buộc với transaction/configuration tin cậy.
- [ ] Callback query và form_post được kiểm thử cùng cookie SameSite behavior.
- [ ] Callback error cũng phải kiểm tra state.
- [ ] Nhiều tab có thể giữ nhiều transaction mà không ghi đè nhau.
- [ ] Callback replay, login CSRF, code injection và issuer mix-up bị từ chối.
- [ ] Session ID được xoay sau đăng nhập; session cũ bị vô hiệu.
- [ ] BFF endpoint vẫn có CSRF protection dù token được giữ server-side.
- [ ] Logout, account linking, consent và thao tác nhạy cảm đều được bảo vệ.
- [ ] Log/trace không chứa cookie, authorization code, state, verifier, access token hoặc refresh token.
- [ ] Có kiểm thử âm trên browser thật và quy trình giám sát lỗi tương quan giao dịch.

## 26. Những điểm cần ghi nhớ

- CSRF lợi dụng việc browser tự gửi cookie phiên; cookie hợp lệ không chứng minh người dùng chủ động tạo request.
- Secure bảo vệ truyền cookie qua HTTPS; HttpOnly hạn chế JavaScript đọc cookie; SameSite giảm một số cross-site request nhưng không thay mọi CSRF control.
- state ràng buộc authorization response với browser transaction đã khởi tạo.
- PKCE ràng buộc authorization code với code_verifier riêng của transaction.
- nonce ràng buộc ID token với OIDC Authentication Request.
- state, PKCE và nonce giải quyết các mục tiêu liên quan nhưng không thể thay thế nhau một cách tùy tiện.
- Callback form_post là cross-site POST; cookie Lax thường không được gửi, nên phải thiết kế correlation context phù hợp.
- CORS kiểm soát khả năng browser đọc response và một số request có preflight; nó không thay thế CSRF protection.
- BFF giữ token phía server nhưng cookie session của BFF vẫn có CSRF risk.
- Login CSRF có thể khiến nạn nhân đăng nhập nhầm vào tài khoản của attacker nếu callback không được gắn với browser transaction.
- Mỗi transaction cần state/verifier/nonce riêng, TTL và one-time consumption; hỗ trợ nhiều tab an toàn.
- Xoay session ID sau login và bảo vệ callback, logout, account linking cùng mọi state-changing endpoint.

Khi bảo vệ browser application, hãy coi cookie là credential được browser tự động mang theo và coi mỗi OAuth callback là một giao dịch cần tương quan. Kết hợp CSRF token, SameSite, Origin checks với state, PKCE và nonce đúng vai trò sẽ giúp request và authorization response chỉ được chấp nhận khi chúng thuộc đúng browser session và đúng giao dịch mà người dùng đã khởi tạo.

