# Cookie phiên khác access token và ID token

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này giải thích ba khái niệm thường bị nhầm lẫn: **cookie phiên**, **access token** và **ID token**. Chúng có thể cùng xuất hiện sau một lần đăng nhập OIDC nhưng phục vụ các mục đích khác nhau. Cookie là cơ chế lưu và gửi dữ liệu HTTP; cookie phiên thường mang một session identifier để ứng dụng nhận ra phiên đã được xác thực. Access token là credential để gọi API. ID token là assertion xác thực do OpenID Provider phát hành cho OIDC client.

Phạm vi là giao thức và kiến trúc bảo mật tổng quát, áp dụng cho web app có backend, Backend for Frontend (BFF), SPA, mobile/native và dịch vụ. Không gắn bài học với Java, Spring hoặc một framework cụ thể.

Sau bài học, người học có thể:

- Phân biệt cookie, session identifier, phiên ứng dụng, access token và ID token.
- Mô tả cách OIDC client tạo phiên ứng dụng sau khi xác minh ID token.
- Giải thích vì sao trình duyệt tự động gửi cookie và điều đó tạo ra rủi ro CSRF.
- Chọn thuộc tính cookie phù hợp và quản lý vòng đời session an toàn.
- Phân biệt cách browser gửi cookie với cách client gửi access token trong Authorization header.
- Hiểu giới hạn của HttpOnly, Secure, SameSite và CORS.
- Thiết kế logout, session rotation, timeout và thu hồi token đúng phạm vi.

## 2. Ba khái niệm, ba vai trò

| Thành phần | Bản chất | Mục đích | Bên thường sử dụng |
|---|---|---|---|
| Cookie phiên | Dữ liệu HTTP được browser lưu và tự gửi theo quy tắc cookie | Mang session identifier hoặc dữ liệu phiên được bảo vệ để ứng dụng nhận diện browser session | Web application hoặc BFF |
| Access token | OAuth 2.0 credential, có thể là JWT hoặc opaque | Cho phép truy cập API/resource theo audience và quyền được cấp | Resource server/API |
| ID token | JWT theo OIDC, được OpenID Provider phát hành | Xác nhận kết quả xác thực và subject dành cho OIDC client | OIDC client/Relying Party |

Cookie không tự động là token. Cookie là một cơ chế vận chuyển và lưu trữ ở tầng HTTP. Giá trị cookie có thể là session ID ngẫu nhiên, một dữ liệu được ký, hoặc thậm chí một access token nếu hệ thống thiết kế như vậy. Dù giá trị cookie chứa gì, ý nghĩa bảo mật của credential vẫn do giao thức và hợp đồng của nó quyết định.

Tương tự, một chuỗi trông giống JWT không tự trở thành access token hoặc ID token. Bên nhận phải biết loại token mong đợi và xác minh theo đúng profile, issuer, audience, thời hạn và mục đích sử dụng.

## 3. Cookie phiên và session identifier

### 3.1. Cookie là gì?

Cookie là một cặp tên/giá trị cùng các thuộc tính do server gửi qua HTTP response bằng header Set-Cookie. Browser lưu cookie và tự động gửi lại trong các request phù hợp với domain, path, scheme, thời hạn và chính sách SameSite.

Ví dụ response:

    Set-Cookie: __Host-app_session=RANDOM_OPAQUE_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax

Trong ví dụ này:

- __Host-app_session là tên cookie.
- Giá trị là session identifier ngẫu nhiên, không phải access token hay ID token.
- Path=/ giới hạn cookie cho toàn bộ path của host.
- Secure yêu cầu browser chỉ gửi cookie qua HTTPS.
- HttpOnly ngăn JavaScript đọc trực tiếp cookie qua API document.cookie.
- SameSite=Lax hạn chế một số request cross-site mang cookie.

Tên cookie và chuỗi ví dụ chỉ mang tính minh họa. Ứng dụng cần chọn thuộc tính phù hợp với domain, callback response mode và luồng điều hướng thực tế.

### 3.2. Session identifier là gì?

Session identifier là một giá trị ngẫu nhiên, khó đoán, dùng làm khóa tra cứu phiên ở phía server. Nó thường không chứa email, user ID, role, access token hay thông tin cá nhân. Server dùng identifier để tìm session record chứa principal, thời điểm tạo, thời hạn, trạng thái xác thực và các dữ liệu phiên cần thiết.

Mô hình khái niệm:

    Browser
      Cookie: __Host-app_session = opaque-random-id
                    |
                    | HTTPS request
                    v
    Web application / BFF
      Session store
        opaque-random-id -> {
          principal_id,
          authenticated_at,
          created_at,
          last_activity_at,
          expires_at,
          authentication_context
        }

Cookie chỉ mang khóa tham chiếu. Quyền của người dùng được xác định từ session record và chính sách ứng dụng ở server.

### 3.3. Phiên ứng dụng không phải phiên của OpenID Provider

Trong OIDC, có thể tồn tại ít nhất hai phiên độc lập:

- **OP session:** phiên đăng nhập của người dùng tại OpenID Provider, thường được duy trì bằng cookie trên domain của OP.
- **Relying Party (RP) session:** phiên đăng nhập của người dùng tại ứng dụng đang sử dụng OIDC, thường được duy trì bằng cookie của domain ứng dụng.

Khi người dùng đăng nhập OP, RP nhận authorization code, đổi code và xác minh ID token. Sau đó RP tạo phiên ứng dụng riêng. Cookie của OP không phải cookie của RP và RP không được đọc cookie của OP.

Người dùng có thể đăng xuất khỏi ứng dụng RP nhưng vẫn còn phiên tại OP. Lần đăng nhập sau, OP có thể tái sử dụng phiên của mình và không yêu cầu người dùng nhập lại mật khẩu. Ngược lại, OP logout không nhất thiết xóa phiên cục bộ của mọi RP nếu không có cơ chế logout liên kết.

## 4. Access token

Access token là credential do authorization server cấp để client truy cập protected resource. Resource server kiểm tra token theo hợp đồng OAuth đã cấu hình trước khi cho phép thao tác.

Đặc điểm chính:

- Được cấp theo client, grant, scope, resource/audience và chính sách authorization.
- Có thể là JWT hoặc opaque string.
- Thường có thời hạn ngắn hơn refresh token.
- Được gửi tới API đích, thường trong HTTP header Authorization với scheme Bearer.
- Resource server xác minh issuer, audience, thời hạn, trạng thái và scope/quyền theo profile token.

Ví dụ request:

    GET /v1/orders
    Authorization: Bearer ACCESS_TOKEN

Access token trả lời câu hỏi: client có credential nào để truy cập API này và được cấp quyền gì? Nó không phải bằng chứng đăng nhập OIDC dành cho browser session.

Không gửi access token tới API khác chỉ vì API đó tin cùng issuer. Audience của token phải phù hợp resource server nhận token. Không dùng access token thay ID token để tạo phiên đăng nhập nếu ứng dụng cần xác thực theo OIDC.

## 5. ID token

ID token là JWT do OpenID Provider phát hành theo OIDC, chứa các claim về issuer, subject, audience và thời điểm xác thực. Nó dành cho OIDC client/RP để xác minh kết quả đăng nhập.

Các claim thường gặp:

| Claim | Ý nghĩa |
|---|---|
| iss | Issuer phát hành ID token |
| sub | Định danh subject trong phạm vi issuer |
| aud | Audience; phải bao gồm client_id của RP |
| exp | Thời điểm token hết hạn |
| iat | Thời điểm token được phát hành |
| nonce | Giá trị liên kết ID token với authorization request |
| auth_time | Thời điểm OP xác thực người dùng gần nhất, khi được yêu cầu/cung cấp |
| acr / amr | Ngữ cảnh hoặc phương thức xác thực nếu OP cung cấp |

RP phải xác minh chữ ký, thuật toán, issuer, audience, thời hạn và nonce trước khi tin ID token. Nếu request dùng max_age, RP cần kiểm tra auth_time. Nếu có nhiều audience, áp dụng quy tắc azp phù hợp.

ID token trả lời câu hỏi: OP đã xác thực subject nào cho client này trong giao dịch OIDC? Nó không phải credential để gọi API. Không gửi ID token trong Authorization header tới resource server thay access token.

## 6. Luồng từ OIDC login đến cookie phiên

Một web application có backend thường thực hiện các bước:

1. Người dùng chọn đăng nhập. Backend tạo state, nonce và PKCE verifier riêng cho giao dịch; tính code challenge bằng S256.
2. Browser được điều hướng tới authorization endpoint với response_type=code, scope có openid, client_id, redirect_uri, state, nonce và code_challenge.
3. OpenID Provider xác thực người dùng và xử lý consent theo chính sách.
4. OP trả authorization code và state về callback của ứng dụng.
5. Backend đối chiếu state với transaction đang chờ, kiểm tra session/browser binding và đổi code tại token endpoint bằng PKCE verifier.
6. Backend xác minh ID token: chữ ký, iss, aud, exp, iat, nonce và các điều kiện bổ sung.
7. Backend xác định principal nội bộ từ issuer + subject đã xác minh.
8. Backend tạo session identifier mới, lưu session record và gửi cookie phiên qua Set-Cookie.
9. Browser gửi cookie phiên trong các request tiếp theo tới ứng dụng; backend tra session store và áp dụng authorization policy.
10. Khi cần gọi API khác, backend sử dụng access token đúng audience. Cookie phiên của RP không thay access token ở API đích.

Sơ đồ:

    Browser             Web app / BFF             OpenID Provider
       |                       |                          |
       |-- Login -------------->|                          |
       |                       |-- authorize request ----->|
       |                       |   state, nonce, PKCE      |
       |<---------------------- redirect ------------------|
       |-- authenticate/consent -------------------------->|
       |<-- callback: code + state ------------------------|
       |                       |                          |
       |                       |-- token request + verifier ->|
       |                       |<-- ID token + access token ---|
       |                       |                          |
       |                       |-- verify ID token        |
       |                       |-- create local session   |
       |<-- Set-Cookie: session ID ------------------------|
       |                       |                          |
       |-- app request + Cookie -------------------------->|
       |<-- application response --------------------------|

OP session và RP session có vòng đời riêng. RP không cần lưu ID token vào cookie để duy trì phiên. Thông thường cookie chỉ chứa một session identifier ngẫu nhiên; backend giữ thông tin phiên và token cần thiết trong kho được bảo vệ.

## 7. Vì sao cookie phiên khác access token?

### 7.1. Khác bên nhận và phạm vi

Cookie phiên thường được gửi tới domain của ứng dụng để nhận diện browser session. Access token được gửi tới resource server/API có audience tương ứng. Hai giá trị có thể cùng đại diện cho một người dùng nhưng không thể thay thế nhau.

Ví dụ:

- Browser gửi cookie phiên tới app.example.com để tải trang tài khoản.
- Backend dùng access token có audience orders-api để gọi Orders API.
- Orders API xác minh access token và scope orders.read.
- ID token được RP xác minh ở callback để thiết lập phiên; nó không được chuyển tiếp tới Orders API.

### 7.2. Khác cách browser gửi

Browser tự động gửi cookie khi request phù hợp quy tắc cookie. Vì vậy, một website độc hại có thể tìm cách khiến browser gửi request tới ứng dụng đang đăng nhập. Đây là nền tảng của các tấn công Cross-Site Request Forgery (CSRF).

Access token Bearer thường được client chủ động gắn vào Authorization header. Browser không tự động thêm header này chỉ vì đã từng nhận access token. Cách gửi này giảm một số rủi ro CSRF kiểu cookie tự động, nhưng không bảo vệ khỏi XSS hoặc việc token bị đánh cắp.

Nếu access token được đặt trong cookie, browser sẽ tự động gửi cookie theo quy tắc của nó. Khi đó cần xử lý CSRF như với credential cookie khác. Việc đổi vị trí lưu trữ không làm thay đổi bản chất access token.

### 7.3. Khác cách xác minh

| Thành phần | Bên xác minh | Kiểm tra |
|---|---|---|
| Cookie chứa session ID | RP/web application | Cookie scope, session ID tồn tại, session còn hạn, trạng thái và principal trong session store |
| Access token | Resource server | Chữ ký/introspection, issuer, audience, thời hạn, scope và quyền |
| ID token | OIDC client/RP | Chữ ký, issuer, audience=client_id, thời hạn, nonce và claim OIDC liên quan |

Không giải mã một chuỗi cookie rồi mặc định nó là access token. Cũng không chấp nhận JWT trong cookie như ID token nếu chưa thực hiện đầy đủ xác minh OIDC.

## 8. Thuộc tính cookie cần cấu hình

### 8.1. Secure

Secure yêu cầu browser chỉ gửi cookie qua kết nối HTTPS. Production phải dùng HTTPS trên toàn bộ luồng đăng nhập, callback và request ứng dụng. Nếu TLS kết thúc tại reverse proxy, cần cấu hình trust boundary chính xác để ứng dụng nhận biết request gốc là HTTPS.

Secure không mã hóa giá trị cookie ở phía server và không bảo vệ cookie nếu endpoint HTTP không an toàn vẫn được phục vụ qua cùng host theo cấu hình sai. Hãy dùng HTTPS mặc định và HSTS phù hợp.

### 8.2. HttpOnly

HttpOnly ngăn JavaScript phía trang đọc cookie qua document.cookie. Điều này giảm nguy cơ script độc hại lấy trực tiếp session ID qua XSS.

HttpOnly không ngăn browser gửi cookie trong request được tạo bởi script. Nếu trang có XSS, mã độc vẫn có thể thực hiện thao tác dưới phiên người dùng, đọc dữ liệu hiển thị và gửi request đã xác thực. Vì vậy vẫn cần phòng chống XSS bằng output encoding, CSP, kiểm soát dependency và giảm bề mặt script.

### 8.3. SameSite

SameSite điều khiển việc browser gửi cookie trong một số ngữ cảnh cross-site:

| Giá trị | Hành vi khái quát | Lưu ý |
|---|---|---|
| Strict | Hạn chế gửi cookie trong điều hướng/request cross-site | Có thể làm gián đoạn một số luồng quay lại từ OP hoặc liên kết bên ngoài |
| Lax | Cho phép cookie trong một số điều hướng top-level an toàn, thường là GET | Thường phù hợp với callback OIDC dùng query response mode, nhưng phải kiểm thử thực tế |
| None | Cho phép gửi trong ngữ cảnh cross-site | Bắt buộc kết hợp Secure; cần biện pháp CSRF riêng |

Không chọn SameSite chỉ theo thói quen. Callback OIDC có thể dùng query response mode hoặc form_post; hành vi cookie khác nhau. Nếu callback là cross-site POST, cookie Lax có thể không được gửi. Hãy thiết kế state và transaction binding đúng, chọn response mode phù hợp và bổ sung CSRF defense.

SameSite là lớp phòng vệ bổ sung, không thay thế state, CSRF token hoặc kiểm tra Origin/Referer khi phù hợp.

### 8.4. Domain, Path và tiền tố __Host-

- Bỏ thuộc tính Domain để tạo host-only cookie nếu không cần chia sẻ cookie giữa subdomain.
- Dùng Path=/ nếu cookie cần được gửi tới toàn bộ ứng dụng.
- Tránh chia sẻ session cookie cho nhiều subdomain không cùng mức tin cậy.
- Tiền tố __Host- yêu cầu Secure, Path=/ và không có Domain, giúp giới hạn cookie vào host tạo nó theo quy tắc browser hỗ trợ.

Cookie được chia sẻ rộng giữa các subdomain làm tăng phạm vi ảnh hưởng nếu một subdomain bị chiếm quyền. Chỉ mở rộng phạm vi khi có nhu cầu kiến trúc rõ ràng.

### 8.5. Max-Age và Expires

Max-Age hoặc Expires quyết định thời gian browser giữ cookie. Cookie không có thuộc tính thời hạn thường được xử lý như session cookie của browser, nhưng thời điểm đóng browser không phải cơ chế hết hạn session đáng tin cậy duy nhất.

Server phải tự kiểm tra idle timeout và absolute timeout trong session record. Xóa cookie ở browser không đảm bảo server session đã bị vô hiệu hóa; ngược lại, session server hết hạn thì cookie còn lưu cũng không nên khôi phục được phiên.

## 9. Vòng đời phiên ứng dụng

### 9.1. Tạo session sau xác thực

Chỉ tạo phiên đã xác thực sau khi callback hợp lệ và ID token được xác minh. Session identifier phải được sinh bằng CSPRNG, đủ entropy, không đoán được và không chứa dữ liệu cá nhân.

Không nhận session ID do người dùng tự chọn trong URL hoặc form. Không dùng email, timestamp hoặc số tăng dần làm session ID.

### 9.2. Session rotation

Sau khi đăng nhập thành công, xác thực lại hoặc thay đổi đặc quyền, ứng dụng nên phát hành session ID mới và vô hiệu hóa ID cũ. Điều này giảm session fixation, trong đó kẻ tấn công cố gắng khiến nạn nhân sử dụng một session ID mà kẻ tấn công đã biết.

Quy trình:

1. Xác minh giao dịch đăng nhập.
2. Tạo session ID mới bằng CSPRNG.
3. Gắn session mới với principal và authentication context.
4. Vô hiệu hóa session ID trước đó hoặc chuyển dữ liệu cần thiết có kiểm soát.
5. Gửi Set-Cookie với giá trị mới và thuộc tính bảo mật phù hợp.

Không giữ session ID trước đăng nhập chỉ để tránh tạo phiên mới.

### 9.3. Idle timeout và absolute timeout

Session cần ít nhất hai giới hạn:

- **Idle timeout:** phiên hết hạn nếu không có hoạt động hợp lệ trong một khoảng thời gian.
- **Absolute timeout:** phiên hết hạn sau tổng thời gian tối đa kể từ khi tạo hoặc xác thực, kể cả khi liên tục có request.

Hoạt động nền hoặc request tự động không nhất thiết nên gia hạn idle timeout. Hãy xác định rõ loại hoạt động nào được xem là tương tác hợp lệ. Với thao tác nhạy cảm, có thể yêu cầu re-authentication hoặc step-up thay vì chỉ dựa vào session còn hiệu lực.

### 9.4. Session store

Session store có thể nằm trong bộ nhớ của một instance, cơ sở dữ liệu hoặc kho phân tán. Với hệ thống nhiều instance, cần đảm bảo các instance có cùng quan điểm về session status và revocation.

Session record nên tối thiểu có:

| Trường | Mục đích |
|---|---|
| session_id hoặc hash của session ID | Tra cứu phiên |
| principal_id | Tài khoản nội bộ đã xác thực |
| created_at | Thời điểm tạo |
| authenticated_at | Thời điểm xác thực |
| last_activity_at | Hoạt động gần nhất được chấp nhận |
| idle_expires_at | Hạn do không hoạt động |
| absolute_expires_at | Hạn tối đa của phiên |
| auth_context | Phương thức/mức xác thực cần thiết |
| revoked_at/status | Trạng thái thu hồi hoặc vô hiệu hóa |

Nếu session ID có entropy cao, lưu hash của ID trong store có thể giảm tác động khi dữ liệu store bị đọc. Dù chọn cách nào, phải bảo vệ store, giới hạn quyền truy cập và tránh log session ID.

## 10. Cookie phiên và CSRF

CSRF xảy ra khi browser đang giữ phiên hợp lệ và bị một trang khác dụ gửi request tới ứng dụng. Vì cookie được browser tự động gửi, server có thể nhầm request do người dùng chủ động tạo với request bị trang ngoài kích hoạt.

Biện pháp thường phối hợp:

- Dùng SameSite phù hợp nhưng không dựa vào nó như lớp duy nhất.
- Dùng CSRF token cho các request thay đổi trạng thái.
- Kiểm tra Origin và/hoặc Referer theo chính sách endpoint.
- Không thực hiện thay đổi trạng thái qua GET.
- Kiểm tra content type và phương thức HTTP phù hợp.
- Với API dùng cookie, áp dụng CSRF defense ngay cả khi API có CORS.

CORS chủ yếu kiểm soát việc JavaScript từ origin khác đọc response; nó không tự ngăn browser gửi mọi request cross-site. CORS không phải biện pháp thay thế CSRF token.

Trong OIDC callback, state gắn response với transaction đã khởi tạo. State giúp chống login CSRF và callback injection, nhưng không thay thế CSRF protection cho các thao tác nghiệp vụ sau khi người dùng đã đăng nhập.

## 11. Cookie phiên và XSS

XSS cho phép script không mong muốn chạy trong origin ứng dụng. Nếu session cookie có HttpOnly, script không thể đọc trực tiếp giá trị cookie qua document.cookie, nhưng browser vẫn tự gửi cookie khi script tạo request cùng origin.

Do đó:

- HttpOnly giảm nguy cơ đánh cắp cookie qua JavaScript, không ngăn hành động trái phép qua phiên.
- Secure bảo vệ cookie khỏi bị gửi qua HTTP, không ngăn XSS trên HTTPS.
- SameSite chủ yếu giảm một số request cross-site, không chặn script độc hại chạy cùng origin.
- CSP, output encoding, sanitization đúng ngữ cảnh và kiểm soát dependency vẫn cần thiết.
- Không đưa token hoặc session ID vào DOM, URL, log hoặc thông tin lỗi.

Nếu attacker có khả năng chạy script trong origin ứng dụng, họ có thể thực hiện nhiều hành động như người dùng. Cần phòng XSS và giới hạn quyền phiên theo nguyên tắc least privilege.

## 12. Access token trong kiến trúc web và BFF

### 12.1. Web app có backend/BFF

Với BFF, browser chỉ cần cookie phiên của ứng dụng. Backend giữ access token và refresh token trong vùng lưu trữ được bảo vệ, rồi dùng access token để gọi API. Browser không cần biết token của các API.

Luồng request:

    Browser -- Cookie: app_session --> BFF
    BFF -- Authorization: Bearer access_token --> Orders API
    Orders API -- response --> BFF
    BFF -- application response --> Browser

BFF cần bảo vệ cookie bằng Secure, HttpOnly, SameSite; áp dụng CSRF defense; bảo vệ kho token; và kiểm tra quyền người dùng trước khi backend gọi API. Cookie phiên không tự cấp quyền truy cập mọi API.

### 12.2. SPA gọi API trực tiếp

SPA là public client, không thể giữ client secret. Nếu SPA gọi API trực tiếp, nó có thể dùng authorization code với PKCE và gửi access token trong Authorization header tới API đúng audience.

Access token trong JavaScript chịu rủi ro XSS. Lưu token trong localStorage làm token tồn tại lâu và có thể bị script cùng origin đọc. Lưu trong memory giảm thời gian tồn tại sau reload nhưng không ngăn XSS đang hoạt động sử dụng token. Hãy cân nhắc BFF nếu muốn browser không trực tiếp giữ token.

Nếu SPA chọn đặt access token trong cookie, browser sẽ tự động gửi cookie và hệ thống phải xử lý CSRF. Không được giả định rằng access token đặt trong cookie sẽ có cùng đặc tính gửi như Authorization header.

## 13. Mobile/native và ứng dụng không dùng browser cookie như web app

Ứng dụng mobile/native thường dùng external user-agent để đăng nhập OIDC và authorization code với PKCE. Phiên đăng nhập cục bộ của ứng dụng được quản lý theo nền tảng:

- Ứng dụng có thể giữ token trong secure storage do hệ điều hành cung cấp nếu kiến trúc cần token phía client.
- Không dựa vào cookie của browser hệ thống để làm session store của ứng dụng native; cookie jar của browser và vùng lưu trữ riêng của app có ranh giới khác nhau.
- Nếu ứng dụng có backend, có thể dùng phiên server-side và credential phiên riêng của app.
- Mỗi lần đăng nhập hoặc liên kết tài khoản phải có state, nonce và verifier riêng.
- Khi logout, xóa phiên local và xử lý token theo chính sách; không giả định đóng browser đồng nghĩa đã logout khỏi OP.

Không nhúng client secret vào binary mobile vì người dùng có thể trích xuất nó. Native app là public client và phải dùng cơ chế phù hợp.

## 14. Logout, session invalidation và token revocation

Logout có nhiều phạm vi:

| Hành động | Tác động |
|---|---|
| Xóa cookie ở browser | Browser ngừng gửi cookie đó trong các request tiếp theo |
| Invalidate RP session | Server từ chối session ID cũ và xóa/đánh dấu session record |
| OP logout | Kết thúc hoặc thay đổi phiên tại OpenID Provider theo cơ chế OP hỗ trợ |
| Revoke refresh token | Authorization server vô hiệu hóa refresh token theo chính sách |
| Revoke access token | Authorization server/resource server xử lý thu hồi access token nếu hỗ trợ |
| OIDC logout notification | OP thông báo cho RP theo cơ chế front-channel/back-channel logout được cấu hình |

Xóa cookie không đồng nghĩa server session đã bị vô hiệu hóa. Invalidate RP session cũng không tự động thu hồi access token hoặc refresh token. Access token JWT đã phát hành có thể tiếp tục được chấp nhận đến khi hết hạn nếu resource server không có cơ chế kiểm tra trạng thái hoặc denylist.

Một quy trình logout web an toàn thường:

1. Xác định session hiện tại từ cookie.
2. Invalidate session record phía server.
3. Xóa cookie bằng Set-Cookie với cùng tên, Domain/Path và thuộc tính phù hợp.
4. Thu hồi refresh token hoặc token liên quan nếu chính sách yêu cầu.
5. Xử lý OP logout nếu người dùng yêu cầu đăng xuất khỏi nhà cung cấp.
6. Ghi audit event không chứa credential.

Nếu hệ thống hỗ trợ nhiều thiết bị/phiên, cần có cách liệt kê và thu hồi từng phiên hoặc tất cả phiên của tài khoản.

## 15. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Xem cookie như access token | Nhầm credential của phiên ứng dụng với quyền gọi API | Phân biệt session ID và access token; API kiểm tra access token |
| Gửi ID token tới API | API nhận assertion dành cho client thay vì credential resource | Chỉ dùng access token đúng audience |
| Lưu ID token trong cookie để duy trì session mà không có thiết kế rõ | Tăng nguy cơ lộ/replay và nhầm lẫn mục đích token | Xác minh ID token rồi tạo RP session riêng |
| Cookie không có Secure | Có thể bị gửi qua HTTP | Bắt buộc HTTPS và Secure |
| Cookie không có HttpOnly | Script có thể đọc trực tiếp session cookie khi có XSS | Dùng HttpOnly cùng phòng chống XSS |
| Chọn SameSite tùy tiện | Callback OIDC hoặc luồng đăng nhập bị lỗi; hoặc giảm phòng vệ CSRF | Kiểm tra response mode và dùng CSRF defense bổ sung |
| Không rotate session ID sau login | Tăng nguy cơ session fixation | Phát hành ID mới và vô hiệu hóa ID cũ |
| Chỉ dựa vào cookie expiry | Server có thể vẫn chấp nhận session cũ | Enforce idle/absolute timeout tại server |
| Chỉ xóa cookie khi logout | Session record hoặc token vẫn còn hiệu lực | Invalidate server session và xử lý token lifecycle |
| Dùng CORS thay CSRF defense | Browser vẫn có thể gửi request cross-site | CSRF token, Origin validation và SameSite |
| Cho nhiều subdomain dùng chung cookie quá rộng | Một subdomain bị xâm nhập có thể ảnh hưởng phiên toàn domain | Host-only cookie hoặc __Host- prefix nếu phù hợp |
| Đặt access token trong cookie nhưng không chống CSRF | Browser tự động gửi bearer credential trong request | Thêm CSRF defense hoặc dùng Authorization header/BFF design phù hợp |

## 16. Checklist thiết kế cookie phiên và token

- [ ] Cookie phiên chỉ mang session identifier ngẫu nhiên, không chứa dữ liệu nhạy cảm không cần thiết.
- [ ] Session ID được sinh bằng CSPRNG, không đoán được và không do client tự chọn.
- [ ] Cookie production có Secure, HttpOnly và SameSite phù hợp với luồng thực tế.
- [ ] Domain được bỏ nếu không cần chia sẻ subdomain; cân nhắc __Host- prefix và Path=/.
- [ ] Cookie expiry và server-side idle/absolute timeout được cấu hình riêng, nhất quán.
- [ ] Server session được tạo sau khi ID token đã xác minh thành công.
- [ ] Session ID được rotate sau login, re-authentication và thay đổi đặc quyền.
- [ ] Session store có thể invalidate phiên và đồng bộ trạng thái giữa các instance.
- [ ] CSRF defense có token/origin validation phù hợp; không dựa riêng vào SameSite hoặc CORS.
- [ ] HttpOnly được hiểu đúng: ngăn JavaScript đọc cookie nhưng không ngăn script thực hiện request có phiên.
- [ ] ID token chỉ được RP xác minh; không dùng thay access token.
- [ ] Access token chỉ được gửi tới resource server có audience phù hợp.
- [ ] Nếu access token được đặt trong cookie, hệ thống có CSRF defense tương ứng.
- [ ] BFF giữ token phía server nếu kiến trúc yêu cầu browser không nắm access/refresh token.
- [ ] Logout invalidate RP session ở server và xóa cookie bằng đúng thuộc tính.
- [ ] Token revocation và OP logout được xử lý riêng theo chính sách.
- [ ] Log không chứa cookie, session ID, authorization code, ID token, access token hoặc refresh token.

## 17. Bài tập thực hành

1. Một browser gửi cookie app_session tới web application. Giải thích server dùng giá trị đó để tìm session record như thế nào và vì sao cookie không tự chứng minh quyền gọi Orders API.
2. Một API nhận ID token trong Authorization header. Xác định sai lầm về audience và mục đích token.
3. Một BFF nhận cookie phiên từ browser rồi dùng access token gọi API. Vẽ lại hai ranh giới xác thực và giải thích bên nào xác minh từng credential.
4. Một cookie có HttpOnly nhưng ứng dụng bị XSS. Kẻ tấn công còn có thể làm gì và HttpOnly đã ngăn được điều gì?
5. Một callback OIDC dùng form_post nhưng session cookie có SameSite=Lax. Phân tích khả năng cookie không được gửi và đề xuất cách thiết kế callback/CSRF phù hợp.
6. Một web app chỉ xóa cookie khi logout. Liệt kê trạng thái server-side và token nào có thể vẫn còn hiệu lực.
7. Một SPA lưu access token trong cookie để gọi API. Phân tích khác biệt giữa gửi cookie tự động và gửi Authorization header, sau đó đề xuất CSRF defense.
8. Một ứng dụng native đăng nhập bằng browser hệ thống. Giải thích vì sao cookie phiên của OP không phải phiên cục bộ của ứng dụng.

## 18. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Cookie | Cơ chế browser lưu và gửi dữ liệu HTTP theo domain/path/attributes |
| Session | Trạng thái đăng nhập hoặc tương tác được ứng dụng duy trì |
| Session identifier | Giá trị ngẫu nhiên dùng tra cứu session record |
| RP session | Phiên của ứng dụng client sử dụng OIDC |
| OP session | Phiên đăng nhập tại OpenID Provider |
| Access token | Credential truy cập API/resource |
| ID token | JWT xác nhận kết quả xác thực dành cho OIDC client |
| Secure | Chỉ gửi cookie qua HTTPS |
| HttpOnly | Ngăn JavaScript đọc trực tiếp cookie |
| SameSite | Kiểm soát gửi cookie trong một số ngữ cảnh cross-site |
| CSRF | Tấn công khiến browser gửi request ngoài ý muốn bằng credential tự động đính kèm |
| XSS | Script độc hại chạy trong origin của ứng dụng |
| Session fixation | Ép nạn nhân sử dụng session identifier mà kẻ tấn công đã biết |
| Session rotation | Thay session identifier sau sự kiện xác thực hoặc thay đổi đặc quyền |
| Idle timeout | Hết hạn phiên sau một khoảng không hoạt động |
| Absolute timeout | Hết hạn phiên sau tổng thời gian tối đa |
| BFF | Backend for Frontend, giữ token phía server và cung cấp phiên ứng dụng cho browser |

Cookie phiên, access token và ID token có thể cùng tham gia một lần đăng nhập nhưng không cùng vai trò. RP xác minh ID token để biết OP đã xác thực subject nào, tạo phiên ứng dụng riêng bằng session identifier, rồi dùng access token đúng audience khi gọi API. Bảo vệ đúng từng ranh giới giúp tránh nhầm credential, giảm CSRF và kiểm soát logout/session lifecycle chính xác.
