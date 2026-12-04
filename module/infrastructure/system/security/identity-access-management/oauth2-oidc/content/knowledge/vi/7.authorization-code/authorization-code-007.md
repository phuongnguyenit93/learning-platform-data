# Ràng buộc code với client, redirect URI và PKCE

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, sau đó tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này tập trung vào một yêu cầu cốt lõi của authorization code flow: **authorization code chỉ được đổi bởi đúng client, trong đúng giao dịch và với đúng redirect URI đã được dùng khi xin code**. PKCE bổ sung bằng chứng để bên đổi code chứng minh đang giữ code_verifier của giao dịch ban đầu. Các ràng buộc này giúp giảm nguy cơ code bị đánh cắp, chèn vào phiên khác hoặc đổi tại nhầm client.

Phạm vi là giao thức và kiến trúc bảo mật chung, không phụ thuộc Java hay Spring Security. Sau bài học, người học có thể:

- Giải thích vì sao authorization code phải ngắn hạn, dùng một lần và gắn với client.
- Mô tả cách authorization server ràng buộc code với client_id và redirect_uri.
- Tính và kiểm tra PKCE code_challenge từ code_verifier, ưu tiên S256.
- Phân biệt vai trò của PKCE, state, nonce và client authentication.
- Nhận diện code interception, code injection, redirect URI manipulation và authorization server mix-up.
- Thiết kế callback và token exchange an toàn cho web, SPA và ứng dụng native.

## 2. Authorization code là gì?

Authorization code là một mã ngắn hạn do authorization server phát hành sau khi xử lý yêu cầu ủy quyền. Client nhận code qua redirect URI rồi gửi code tới token endpoint để đổi lấy access token và, nếu có yêu cầu OIDC, ID token. Tùy chính sách, phản hồi token cũng có thể chứa refresh token.

Code không phải access token và không nên được dùng trực tiếp để gọi API. Nó là một credential tạm thời dành riêng cho bước đổi token. Một code an toàn có các đặc tính:

- **Ngắn hạn:** hết hiệu lực nhanh để giảm khoảng thời gian bị khai thác nếu code bị lộ.
- **Dùng một lần:** sau khi đổi thành công, code không được đổi lần thứ hai.
- **Gắn với client:** chỉ client mà authorization server đã cấp code mới được đổi code đó.
- **Gắn với redirect URI:** việc đổi code phải phù hợp với redirect URI của yêu cầu ban đầu theo quy tắc OAuth.
- **Gắn với PKCE khi được sử dụng:** token endpoint chỉ chấp nhận code nếu verifier khớp với challenge đã lưu cùng code.
- **Được bảo vệ khi truyền:** authorization request, callback và token request phải đi qua TLS trong môi trường production.

Authorization code thường được truyền qua front channel của trình duyệt. Vì vậy, nó có thể xuất hiện trong URL, lịch sử trình duyệt, log proxy hoặc hệ thống phân tích nếu callback không được thiết kế cẩn thận. Việc code chỉ dùng một lần và có thời hạn ngắn giảm rủi ro nhưng không thay thế PKCE và bảo vệ callback.

## 3. Ba ràng buộc chính của authorization code

Trong một authorization code flow, authorization server cần lưu thông tin giao dịch cùng code để có thể kiểm tra khi client đổi code.

| Ràng buộc | Ý nghĩa | Điều được ngăn chặn |
|---|---|---|
| Client binding | Code được cấp cho một client_id cụ thể | Client khác dùng code bị lấy cắp hoặc đoán được |
| Redirect URI binding | Code gắn với redirect URI đã được dùng trong authorization request | Đổi code bằng callback URI khác hoặc chuyển code sang client callback không mong đợi |
| PKCE binding | Code gắn với challenge; token endpoint yêu cầu verifier tương ứng | Kẻ chỉ chặn được code không thể đổi code nếu không có verifier |

Các ràng buộc bổ trợ cho nhau. Client ID là định danh công khai, không phải bí mật. Với public client, kẻ tấn công có thể biết client_id và redirect URI; vì vậy chỉ ràng buộc code với client và redirect URI là chưa đủ để chống code interception. PKCE bổ sung bằng chứng sở hữu theo từng giao dịch.

### 3.1. Ràng buộc với client_id

Khi client gửi authorization request, nó cung cấp client_id. Authorization server xác định cấu hình client, kiểm tra redirect URI và các grant/response type được phép. Nếu người dùng chấp thuận, authorization server phát hành code và lưu code đó thuộc về client đã yêu cầu.

Khi đổi code:

- Với confidential client, authorization server xác thực client bằng phương thức đã đăng ký, ví dụ client_secret_basic, private_key_jwt hoặc mutual TLS. Client đã xác thực phải là client được gắn với code.
- Với public client, không có client secret đáng tin cậy để chứng minh danh tính lâu dài. Client gửi client_id và phải cung cấp code_verifier phù hợp với code challenge đã gắn với code.

Authorization server phải từ chối nếu code được cấp cho client A nhưng yêu cầu đổi code đến từ client B. Không được xem client_id là secret hoặc dùng nó thay client authentication cho confidential client.

### 3.2. Ràng buộc với redirect_uri

Redirect URI là callback mà authorization server được phép chuyển user agent về sau khi xử lý authorization request. Khi client đăng ký, nó khai báo danh sách redirect URI được phép. Authorization server phải kiểm tra URI yêu cầu theo danh sách đó.

Với web client, so khớp redirect URI cần chính xác theo quy tắc của OAuth và cấu hình đăng ký. Tránh wildcard, callback dựa trên URL do người dùng tự nhập, redirect mở hoặc so khớp lỏng lẻo theo prefix. Ví dụ, nếu callback hợp lệ là:

    https://app.example.com/oauth/callback

thì các địa chỉ như sau không được mặc nhiên xem là tương đương:

    https://app.example.com.evil.example/oauth/callback
    https://app.example.com/redirect?to=https://attacker.example
    https://app.example.com/oauth/other

Nếu redirect_uri được gửi trong authorization request, client phải gửi cùng giá trị khi đổi code tại token endpoint; authorization server kiểm tra giá trị này phù hợp với URI đã dùng ban đầu. Nếu client không gửi redirect URI trong authorization request, client không được tự ý thêm một URI khác khi đổi code. Với một số loại native app có callback loopback, có ngoại lệ về cổng động được đặc tả riêng; ngoại lệ này không phải lý do để nới lỏng kiểm tra callback web.

Authorization server cũng cần gắn code với redirect URI của giao dịch. Chỉ kiểm tra URI ở thời điểm bắt đầu authorization request là chưa đủ nếu token endpoint không kiểm tra tính nhất quán khi đổi code.

### 3.3. Ràng buộc với PKCE

PKCE (Proof Key for Code Exchange, RFC 7636) bổ sung một cặp giá trị cho mỗi giao dịch:

- code_verifier: chuỗi ngẫu nhiên do client tạo và giữ bí mật trong giao dịch.
- code_challenge: giá trị dẫn xuất từ verifier mà client gửi trong authorization request.

Authorization server lưu challenge cùng authorization code. Khi đổi code, client gửi verifier; token endpoint tính lại challenge và so sánh. Chỉ bên giữ verifier phù hợp mới đổi được code.

PKCE đặc biệt quan trọng cho public client như SPA và ứng dụng native. Nó cũng nên được sử dụng với confidential client để tăng khả năng chống code interception và code injection.

## 4. PKCE hoạt động như thế nào?

### 4.1. Tạo code_verifier

Client tạo code_verifier mới cho mỗi authorization request bằng bộ sinh số ngẫu nhiên mật mã (CSPRNG). Theo RFC 7636, verifier có độ dài từ 43 đến 128 ký tự, dùng các ký tự chữ/số và dấu - . _ ~ trong tập unreserved được quy định.

Không dùng timestamp, số tăng dần, email, user ID, session ID, mật khẩu hoặc chuỗi cố định làm verifier. Không tái sử dụng verifier giữa các giao dịch. Verifier phải được lưu ở phía client theo cách gắn với đúng phiên/giao dịch và không đưa vào authorization URL.

### 4.2. Tạo code_challenge với S256

Phương thức khuyến nghị là S256. Công thức:

    code_challenge =
      BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))

Kết quả Base64URL được bỏ dấu padding = ở cuối. Client gửi challenge và tên phương thức trong authorization request:

    code_challenge=BASE64URL_CHALLENGE
    code_challenge_method=S256

Không gửi code_verifier ở bước authorization. Nếu gửi verifier qua front channel, kẻ chặn được request có thể lấy cả code và verifier, làm mất tác dụng PKCE.

### 4.3. Kiểm tra tại token endpoint

Sau khi nhận code, client gửi code_verifier cùng token request. Authorization server lấy challenge đã lưu với code, tính lại S256 từ verifier và so sánh theo quy tắc. Nếu không khớp, thiếu verifier trong giao dịch yêu cầu PKCE hoặc phương thức không hợp lệ, server từ chối đổi code.

Ví dụ request rút gọn:

    POST /token
    Content-Type: application/x-www-form-urlencoded

    grant_type=authorization_code
    &client_id=mobile-client
    &code=AUTHORIZATION_CODE
    &redirect_uri=com.example.app:/oauth2redirect
    &code_verifier=ORIGINAL_CODE_VERIFIER

Với confidential client, request còn phải có client authentication theo cấu hình. Với public client, client_id nhận diện client nhưng verifier là bằng chứng gắn code với giao dịch ban đầu.

### 4.4. Vì sao ưu tiên S256?

RFC 7636 định nghĩa plain và S256. Với plain, challenge chính là verifier; người quan sát authorization request có thể lấy được giá trị dùng để đổi code. S256 chỉ đưa giá trị băm vào front channel, trong khi verifier gốc vẫn được giữ ở client.

Trong triển khai mới, dùng S256. Không tự hạ xuống plain khi server không hỗ trợ S256; nên từ chối hoặc yêu cầu cấu hình authorization server hỗ trợ phương thức an toàn. Client và server cần công bố/kiểm tra phương thức PKCE được hỗ trợ.

## 5. Luồng authorization code có PKCE đầy đủ

Ví dụ một ứng dụng mobile đăng nhập bằng OIDC. Ứng dụng là public client, dùng trình duyệt hệ thống và có redirect URI gắn với ứng dụng.

**Bước 1 — Khởi tạo giao dịch.** Client tạo state, nonce, code_verifier bằng nguồn ngẫu nhiên an toàn; tính code_challenge với S256. Client lưu state, nonce và verifier theo cùng giao dịch.

**Bước 2 — Gửi authorization request.** Client điều hướng trình duyệt hệ thống tới authorization endpoint:

    GET /authorize?
      response_type=code
      &client_id=mobile-client
      &redirect_uri=com.example.app%3A%2Foauth2redirect
      &scope=openid%20profile%20orders.read
      &state=RANDOM_STATE
      &nonce=RANDOM_NONCE
      &code_challenge=BASE64URL_CHALLENGE
      &code_challenge_method=S256

**Bước 3 — Xác thực và consent.** Authorization server kiểm tra client, redirect URI, response type, PKCE parameters và chính sách. Người dùng đăng nhập nếu cần và chấp thuận quyền theo consent policy.

**Bước 4 — Trả authorization response.** Nếu được chấp thuận, authorization server chuyển trình duyệt về redirect URI cùng code và state. Client tìm giao dịch tương ứng và so sánh state nhận được với state đã lưu. Nếu không khớp, thiếu hoặc giao dịch đã hết hạn, client dừng xử lý.

**Bước 5 — Đổi code.** Client gửi code, redirect URI đã dùng và verifier tới token endpoint. Public client gửi client_id; confidential client còn xác thực theo phương thức đã đăng ký.

**Bước 6 — Kiểm tra và phát hành token.** Authorization server kiểm tra code còn hiệu lực, chưa dùng, đúng client, đúng redirect URI, verifier khớp challenge và các điều kiện grant/consent. Nếu hợp lệ, server đánh dấu code đã dùng và trả token.

**Bước 7 — Xác minh kết quả OIDC.** OIDC client xác minh ID token: chữ ký, issuer, audience, thời hạn và nonce. Access token được dùng để gọi API đúng audience; resource server tự xác minh access token và quyền.

Sơ đồ:

    Client                 Browser                 Authorization server
       |                       |                               |
       |-- tạo verifier ------>|                               |
       |   challenge, state, nonce                             |
       |                       |                               |
       |-- authorize + challenge ----------------------------->|
       |                       |<-- đăng nhập / consent ------->|
       |<-- code + state -------|<------------------------------|
       |                       |                               |
       |-- code + verifier ------------------------------------>|
       |   + redirect_uri + client authentication (nếu cần)   |
       |<-- access token, ID token (OIDC), refresh (nếu cấp) ---|
       |                       |                               |
       |-- access token tới API đúng audience ----------------> Resource server

## 6. State, nonce, PKCE và client authentication khác nhau thế nào?

Các giá trị này thường cùng xuất hiện trong một giao dịch nhưng bảo vệ những ranh giới khác nhau.

| Cơ chế | Tạo bởi | Kiểm tra ở đâu? | Mục đích |
|---|---|---|---|
| state | Client | Callback của client | Liên kết authorization response với giao dịch/trình duyệt đã khởi tạo; giảm CSRF và login CSRF |
| nonce | OIDC client | Claim trong ID token | Liên kết ID token với yêu cầu xác thực cụ thể; giảm nguy cơ replay hoặc ghép nhầm ID token |
| code_verifier / code_challenge | Client | Token endpoint | Chứng minh bên đổi code giữ verifier của giao dịch đã tạo challenge |
| Client authentication | Confidential client | Token endpoint | Chứng minh danh tính ứng dụng theo credential đã đăng ký |
| redirect_uri | Client, được đăng ký trước | Authorization endpoint và token endpoint | Giới hạn callback và ràng buộc code với URI của giao dịch |

### 6.1. State không thay thế PKCE

Client tạo state khó đoán và lưu nó theo phiên/giao dịch. Khi callback tới, client chỉ tiếp tục nếu state khớp với giao dịch đã lưu. Điều này ngăn phản hồi không thuộc phiên hiện tại bị gắn vào phiên người dùng.

PKCE bảo vệ bước đổi code. Nếu kẻ tấn công chặn được code nhưng không có verifier, token endpoint từ chối. State không phải bí mật dùng để đổi code và không chứng minh bên gọi token endpoint sở hữu giao dịch PKCE.

PKCE cũng có thể đóng góp vào bảo vệ CSRF khi client triển khai đúng và verifier được gắn với phiên người dùng; tuy nhiên, client vẫn cần quản lý state/giao dịch để đối chiếu callback và tránh nhầm lẫn giữa nhiều lần đăng nhập đồng thời. Không dùng một state hoặc verifier tĩnh cho mọi phiên.

### 6.2. Nonce dành cho OIDC

Nonce là tham số của yêu cầu xác thực OIDC. Client lưu nonce theo giao dịch và kiểm tra claim nonce trong ID token. Nonce không thay thế state, không thay PKCE và không được gửi như một credential tới token endpoint.

OAuth thuần không phát hành ID token nên không cần nonce theo OIDC. Khi có scope openid, client cần tuân thủ quy tắc OIDC và kiểm tra nonce nếu đã gửi trong yêu cầu.

### 6.3. Client authentication không thay PKCE

Confidential client có thể xác thực bằng secret, private key hoặc mutual TLS. Cơ chế đó chứng minh ứng dụng đang gọi token endpoint là client đã đăng ký. PKCE chứng minh client đang đổi code giữ verifier của giao dịch cụ thể.

Hai kiểm tra có mục đích khác nhau. Dùng client secret không phải lý do để bỏ PKCE. Public client không thể giữ secret nhưng vẫn có thể dùng authorization code an toàn khi có PKCE và các kiểm soát callback phù hợp.

## 7. Những tấn công nhắm vào authorization code

### 7.1. Authorization code interception

Kẻ tấn công lấy code từ callback, log, lịch sử trình duyệt, ứng dụng khác đã chiếm custom URI scheme hoặc một kênh front-channel. Nếu client không dùng PKCE và là public client, kẻ tấn công có thể thử đổi code bằng client_id và redirect URI đã biết.

Biện pháp:

- Bắt buộc PKCE với S256 cho authorization code flow.
- Dùng redirect URI chính xác, đã đăng ký.
- Với native app, ưu tiên claimed HTTPS links (Universal Links/App Links) hoặc loopback redirect phù hợp; nếu dùng private-use URI scheme, chọn scheme gắn với tên miền do tổ chức kiểm soát và đánh giá nguy cơ ứng dụng khác đăng ký cùng scheme.
- Không ghi code vào log, analytics hoặc crash report.
- Đổi code ngay sau callback và xóa tham số nhạy cảm khỏi URL sau khi xử lý.

### 7.2. Authorization code injection

Kẻ tấn công có thể tạo một authorization code trong phiên của chính họ rồi tìm cách đưa code đó vào callback của nạn nhân. Nếu client chỉ kiểm tra rằng callback có tham số code mà không gắn phản hồi với giao dịch đã khởi tạo, ứng dụng có thể đăng nhập nạn nhân vào tài khoản của kẻ tấn công hoặc gắn nhầm dữ liệu.

Biện pháp:

- Dùng state được sinh ngẫu nhiên và đối chiếu với giao dịch đã lưu.
- Dùng PKCE để code chỉ đổi được với verifier của giao dịch mà client khởi tạo.
- Với OIDC, kiểm tra nonce trong ID token.
- Không chấp nhận callback không có giao dịch đang chờ hoặc giao dịch đã hết hạn.

### 7.3. Redirect URI manipulation và open redirect

Nếu authorization server chấp nhận redirect URI quá rộng hoặc client callback chuyển hướng tiếp tới URL do người dùng chỉ định, code có thể bị gửi tới host của kẻ tấn công.

Biện pháp:

- Đăng ký redirect URI cụ thể và so khớp theo quy tắc giao thức.
- Không dùng wildcard hoặc prefix match tùy tiện.
- Không đặt callback trên endpoint có open redirect.
- Không chuyển tiếp code trong query string tới URL bên ngoài.
- Kiểm tra scheme, host và path của callback; tách callback theo môi trường.

### 7.4. Authorization server mix-up

Với client hỗ trợ nhiều issuer, phản hồi từ authorization server này có thể bị nhầm với giao dịch của issuer khác. Client có nguy cơ gửi code tới token endpoint không tương ứng.

Biện pháp:

- Lưu issuer đã chọn cùng state và thông tin giao dịch.
- Kiểm tra issuer trong authorization response theo RFC 9207 khi được hỗ trợ.
- Có thể dùng redirect URI riêng cho từng issuer để ràng buộc nguồn phản hồi.
- Chỉ đổi code tại token endpoint đã được gắn với issuer ban đầu.
- Xác minh issuer và audience của ID token sau khi đổi code.

### 7.5. Code replay

Kẻ tấn công hoặc một thành phần lỗi có thể gửi lại code đã đổi. Authorization server phải bảo đảm code dùng một lần và từ chối lần đổi tiếp theo. Client không nên retry cùng một code sau lỗi không rõ kết quả vì server có thể đã tiêu thụ code ở lần gọi đầu.

Nếu token request gặp lỗi mạng và client không biết server đã xử lý code hay chưa, cách an toàn thường là bắt đầu authorization request mới thay vì tiếp tục phát lại code. Quy trình khôi phục cần tránh tạo nhiều phiên hoặc phát hành token không rõ trạng thái.

## 8. Kiểm tra bắt buộc tại token endpoint

Khi nhận yêu cầu grant_type=authorization_code, authorization server cần xác minh đầy đủ:

1. Code tồn tại, chưa hết hạn, chưa bị sử dụng và được phát hành bởi chính server.
2. Code thuộc về client đang yêu cầu đổi code.
3. Confidential client đã xác thực thành công theo phương thức đăng ký; public client được nhận diện bằng client_id và các ràng buộc khác.
4. Redirect URI trong token request khớp với URI đã dùng ở authorization request nếu URI đã được gửi ở bước đó.
5. PKCE verifier khớp challenge đã lưu với code; không bỏ qua kiểm tra khi giao dịch đã yêu cầu PKCE.
6. Grant type, scope, resource, consent và các điều kiện cấp quyền vẫn hợp lệ theo chính sách.
7. Khi tất cả điều kiện hợp lệ, code được đánh dấu đã dùng một cách nguyên tử trước hoặc cùng lúc với việc hoàn tất phát hành token, tránh hai yêu cầu đồng thời cùng đổi thành công.

Nếu một điều kiện không đạt, server từ chối yêu cầu, thường bằng lỗi OAuth như invalid_grant hoặc invalid_client tùy trường hợp. Phản hồi lỗi không nên tiết lộ code có tồn tại, thuộc client nào hoặc verifier nào gần đúng.

### 8.1. Vì sao phải đánh dấu code đã dùng nguyên tử?

Giả sử hai request gửi cùng một code gần như đồng thời. Nếu server kiểm tra trạng thái “chưa dùng” rồi phát hành token trước khi ghi nhận code đã tiêu thụ, cả hai request có thể vượt qua kiểm tra. Cần thao tác đồng bộ/atomic để chỉ một request đổi thành công.

Authorization code nên có thời hạn ngắn. RFC 6749 khuyến nghị thời gian sống tối đa 10 phút; nhiều hệ thống đặt thời hạn ngắn hơn theo nhu cầu. Không kéo dài code lifetime để bù cho callback hoặc client xử lý chậm.

## 9. Thiết kế redirect URI theo loại ứng dụng

| Loại client | Redirect URI thường dùng | Kiểm soát |
|---|---|---|
| Web app có backend | HTTPS callback trên domain do tổ chức kiểm soát | So khớp chính xác, TLS, không open redirect, callback không ghi code vào log |
| SPA | HTTPS callback cùng origin ứng dụng hoặc callback được đăng ký | Public client, PKCE S256, state, bảo vệ XSS và lịch sử URL |
| Mobile/native | Claimed HTTPS app link, Universal Links/App Links hoặc loopback URI phù hợp | Dùng trình duyệt hệ thống, PKCE, ràng buộc app link; tránh scheme bị ứng dụng khác chiếm |
| Desktop native | Loopback IP redirect hoặc claimed HTTPS link | Listener chỉ bind loopback, dùng cổng động theo quy tắc native app, PKCE |

### 9.1. Web app có backend

Backend thường là confidential client. Backend tạo state, nonce và verifier, lưu chúng trong phiên giao dịch phía server rồi chuyển browser tới authorization endpoint. Callback nhận code và state; backend đối chiếu state, sau đó đổi code bằng verifier cùng client authentication.

Không đưa verifier hoặc client secret vào browser. Cookie phiên cần được bảo vệ bằng thuộc tính phù hợp như Secure, HttpOnly và SameSite; thao tác callback phải gắn với đúng phiên trình duyệt.

### 9.2. SPA

SPA là public client vì JavaScript được phân phối tới trình duyệt. SPA không thể giữ client secret. Dùng authorization code với PKCE; giữ verifier theo giao dịch và bảo vệ callback. XSS có thể chạy trong origin ứng dụng và sử dụng dữ liệu mà JavaScript truy cập, vì vậy PKCE không thay thế phòng chống XSS.

Nếu hệ thống dùng Backend for Frontend (BFF), backend có thể giữ verifier và token, còn browser dùng cookie phiên. BFF vẫn cần state, callback validation, CSRF protection và quản lý phiên an toàn.

### 9.3. Mobile/native

Ứng dụng native nên dùng external user-agent (thường là trình duyệt hệ thống) để người dùng xác thực. Không dùng embedded webview do ứng dụng kiểm soát để thu thập mật khẩu. Dùng authorization code với PKCE, redirect URI gắn với ứng dụng và lưu verifier trong vùng lưu trữ riêng theo giao dịch.

Claimed HTTPS links giúp hệ điều hành xác minh mối liên kết giữa domain và ứng dụng. Custom URI scheme có nguy cơ bị ứng dụng khác đăng ký cùng scheme; nếu buộc dùng, cần scheme riêng theo quy ước reverse-domain và vẫn phải dùng PKCE.

### 9.4. Dịch vụ và workload

Authorization code flow phù hợp với client có tương tác người dùng. Dịch vụ chạy nền không có user agent thường không nên giả lập callback để dùng authorization code. Với workload, cân nhắc client credentials hoặc workload identity; nếu cần mang ngữ cảnh người dùng qua service-to-service, dùng cơ chế delegation/token exchange phù hợp và audience đúng dịch vụ đích.

## 10. Lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Không dùng PKCE cho public client | Code bị chặn có thể bị đổi bằng client_id công khai | Bắt buộc PKCE S256 |
| Dùng verifier cố định hoặc dễ đoán | Kẻ tấn công có thể tính challenge hoặc biết verifier | Sinh verifier mới bằng CSPRNG cho mỗi giao dịch |
| Gửi verifier trong authorization request | Kẻ quan sát front channel lấy được cả code và verifier | Chỉ gửi challenge ở authorization request; verifier chỉ gửi tại token endpoint |
| Không kiểm tra redirect URI khi đổi code | Code có thể bị dùng trong ngữ cảnh callback khác | Lưu và so khớp URI ban đầu |
| Wildcard redirect URI | Code có thể bị chuyển tới host/path ngoài dự kiến | Đăng ký URI cụ thể; dùng ngoại lệ native đúng đặc tả |
| Không kiểm tra state | Callback giả mạo hoặc code injection có thể gắn vào phiên khác | State ngẫu nhiên, lưu theo phiên và kiểm tra một lần |
| Dùng nonce thay state hoặc PKCE | Nhầm lẫn mục đích kiểm soát | Kiểm tra từng giá trị đúng vị trí |
| Cho rằng client secret thay PKCE | Confidential client vẫn có rủi ro code interception/injection | Dùng PKCE cho cả confidential client |
| Cho phép đổi code nhiều lần | Code bị replay và có thể tạo nhiều token | Dùng một lần, cập nhật trạng thái nguyên tử |
| Ghi code vào log hoặc analytics | Credential tạm thời bị lộ | Che query/body nhạy cảm, giảm log callback |
| Retry code sau lỗi không rõ kết quả | Phát lại code đã tiêu thụ hoặc tạo trạng thái không nhất quán | Khởi tạo giao dịch mới khi không thể xác định kết quả |
| Xử lý mọi callback chỉ theo query code | Có thể nhận code từ giao dịch/issuer khác | Gắn callback với state, issuer và giao dịch đang chờ |

## 11. Checklist kiểm thử authorization code flow

- [ ] Authorization server chỉ phát code cho client đã đăng ký và response type được phép.
- [ ] Redirect URI không khớp danh sách đăng ký bị từ chối.
- [ ] Client dùng verifier mới, ngẫu nhiên và đủ độ dài cho mỗi giao dịch.
- [ ] Authorization request gửi challenge S256, không gửi verifier.
- [ ] Token request có verifier đúng; verifier sai hoặc thiếu bị từ chối.
- [ ] Code của client A không thể đổi bởi client B.
- [ ] Code không thể đổi với redirect URI khác URI đã dùng trong authorization request.
- [ ] Code hết hạn hoặc đã dùng bị từ chối.
- [ ] Hai yêu cầu đồng thời dùng cùng code chỉ có tối đa một yêu cầu thành công.
- [ ] State không khớp, callback không có giao dịch chờ hoặc state đã dùng bị từ chối.
- [ ] Với OIDC, nonce trong ID token phải khớp giao dịch.
- [ ] Confidential client phải xác thực; public client không dựa vào secret nhúng trong ứng dụng.
- [ ] Không có code, verifier, token hoặc client secret trong log/analytics.
- [ ] Ứng dụng đa issuer ràng buộc callback với issuer và token endpoint ban đầu.
- [ ] Token sau khi phát hành được xác minh đúng issuer, audience, thời hạn và scope ở thành phần nhận.

## 12. Bài tập thực hành

1. Một public client nhận authorization code trong callback. Kẻ tấn công biết client_id và redirect URI nhưng không biết verifier. Giải thích vì sao PKCE ngăn kẻ tấn công đổi code.
2. Một client gửi redirect_uri ở authorization request nhưng bỏ qua hoặc thay đổi URI ở token request. Xác định kiểm tra nào phải thất bại.
3. Một SPA dùng chung một code_verifier cho mọi lần đăng nhập. Phân tích rủi ro và đề xuất cách tạo/lưu verifier theo giao dịch.
4. Một callback nhận code nhưng state không khớp. Xác định cách xử lý và giải thích vì sao không nên tiếp tục đổi code.
5. Một ứng dụng mobile dùng custom URI scheme và có khả năng một ứng dụng khác đăng ký cùng scheme. Đề xuất redirect URI an toàn hơn và giải thích vai trò PKCE.
6. Hai request đồng thời đổi cùng một code. Mô tả cách authorization server bảo đảm chỉ một request thành công.
7. Một confidential client dùng private_key_jwt nhưng không bật PKCE. Phân biệt điều mà client authentication chứng minh với điều mà PKCE chứng minh.

## 13. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Authorization code | Mã ngắn hạn, dùng một lần để đổi lấy token |
| Client binding | Ràng buộc code với client_id đã yêu cầu |
| Redirect URI binding | Ràng buộc code với callback URI của giao dịch |
| PKCE | Cơ chế chứng minh bên đổi code giữ verifier ban đầu |
| Code verifier | Chuỗi ngẫu nhiên chỉ client giữ trong giao dịch |
| Code challenge | Giá trị dẫn xuất gửi trong authorization request |
| S256 | Phương thức tạo challenge bằng SHA-256 và Base64URL |
| State | Giá trị đối chiếu callback với giao dịch của client |
| Nonce | Giá trị OIDC được đối chiếu trong ID token |
| Code interception | Kẻ tấn công lấy authorization code trên front channel |
| Code injection | Kẻ tấn công đưa code của giao dịch khác vào callback |
| Code replay | Phát lại authorization code đã dùng |
| Confidential client | Client có môi trường được bảo vệ để giữ credential |
| Public client | Client không thể giữ bí mật dài hạn |

Authorization code flow an toàn dựa trên nhiều ràng buộc phối hợp: code thuộc đúng client, callback đúng redirect URI, verifier đúng với challenge và phản hồi thuộc đúng giao dịch. Khi triển khai, hãy kiểm tra từng ràng buộc ở đúng bước; không dùng một cơ chế để thay thế các cơ chế còn lại.
