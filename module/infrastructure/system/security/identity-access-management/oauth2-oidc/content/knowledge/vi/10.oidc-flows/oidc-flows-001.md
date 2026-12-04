# Authorization Code Flow với scope openid

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này trình bày **OIDC Authorization Code Flow**: cách một ứng dụng chuyển người dùng tới OpenID Provider (OP), nhận authorization code, đổi code tại token endpoint và xác minh ID token để thiết lập phiên đăng nhập. Điểm khởi đầu để kích hoạt OIDC là scope **openid**. Client có thể yêu cầu thêm các scope chuẩn như **profile**, **email**, **address** hoặc **phone** để xin các nhóm claim tương ứng.

Phạm vi là giao thức và kiến trúc bảo mật chung, không phụ thuộc ngôn ngữ lập trình hoặc framework. Nội dung áp dụng cho web app có backend, SPA, ứng dụng mobile/native và các thành phần cần xác thực người dùng. Dịch vụ chạy nền không có tương tác người dùng thường dùng cơ chế workload phù hợp thay vì giả lập luồng đăng nhập OIDC.

Sau bài học, người học có thể:

- Giải thích vì sao scope openid làm cho authorization request trở thành yêu cầu xác thực OIDC.
- Mô tả đầy đủ authorization code flow từ authorization request đến token response.
- Phân biệt ID token, access token và UserInfo response.
- Hiểu ý nghĩa các scope OIDC chuẩn và quan hệ giữa scope với claim.
- Tạo và kiểm tra state, nonce và PKCE trong cùng một giao dịch.
- Xác minh ID token theo issuer, audience, chữ ký, thời hạn và nonce.
- Thiết lập phiên ứng dụng sau xác thực và bảo vệ token theo từng kiến trúc.

## 2. OAuth 2.0 và OIDC trong cùng một luồng

OAuth 2.0 cung cấp cơ chế ủy quyền để client nhận access token và gọi protected resource. OAuth 2.0 không định nghĩa một chuẩn chung để client xác định người dùng đã đăng nhập là ai. OIDC bổ sung lớp xác thực danh tính trên nền OAuth 2.0.

Khi client gửi scope **openid**, nó yêu cầu một giao dịch OIDC. Nếu authorization server hoạt động như OpenID Provider và chấp thuận yêu cầu, token response sẽ có ID token. Client dùng ID token để xác minh kết quả xác thực và subject; access token được dùng để gọi API.

| Thành phần | Vai trò trong OIDC Authorization Code Flow |
|---|---|
| Client / Relying Party (RP) | Ứng dụng khởi tạo yêu cầu đăng nhập và xác minh ID token |
| OpenID Provider (OP) | Authorization server thực hiện xác thực, consent và phát hành ID token |
| User agent | Thường là trình duyệt, hiển thị trang đăng nhập và consent |
| Authorization endpoint | Nhận yêu cầu OIDC và trả authorization response |
| Token endpoint | Đổi authorization code lấy token |
| UserInfo endpoint | Trả thêm claim về người dùng khi client gọi bằng access token |
| ID token | JWT chứa các claim xác thực dành cho client |
| Access token | Credential dành cho resource server/API hoặc UserInfo endpoint |

OIDC Authorization Code Flow dùng response type **code**. Authorization endpoint chỉ trả authorization code qua user agent; client đổi code tại token endpoint để nhận token. Đây là cách đưa access token và ID token qua back-channel, giảm việc token xuất hiện trực tiếp trong URL hoặc front-channel response.

Không phải mọi authorization code flow đều là OIDC. Nếu client không yêu cầu scope openid, luồng có thể chỉ là OAuth 2.0 authorization để truy cập API và không có cam kết phát hành ID token.

## 3. Scope openid và các scope OIDC chuẩn

### 3.1. Scope openid là điều kiện kích hoạt OIDC

Trong OIDC, scope **openid** là bắt buộc. Nó cho OP biết client muốn thực hiện xác thực theo OIDC và nhận ID token. Nếu thiếu openid, client không nên diễn giải access token hoặc một phản hồi OAuth thông thường thành bằng chứng đăng nhập OIDC.

Ví dụ yêu cầu chỉ xác thực:

    scope=openid

Yêu cầu xác thực và xin thêm thông tin hồ sơ:

    scope=openid profile email

Scope là danh sách giá trị phân tách bằng dấu cách. Client chỉ nên yêu cầu các scope cần cho chức năng cụ thể.

### 3.2. Các scope chuẩn

| Scope | Nhóm claim có thể được yêu cầu | Ví dụ claim |
|---|---|---|
| **openid** | Bật OIDC và yêu cầu ID token | iss, sub, aud, exp, iat |
| **profile** | Thông tin hồ sơ cơ bản | name, given_name, family_name, preferred_username, picture, locale, zoneinfo |
| **email** | Thông tin email | email, email_verified |
| **address** | Địa chỉ bưu chính | address |
| **phone** | Số điện thoại | phone_number, phone_number_verified |
| **offline_access** | Xin quyền nhận refresh token để truy cập khi người dùng không hiện diện, theo chính sách OP | Không phải một nhóm claim hồ sơ |

Các scope profile, email, address và phone cho phép client yêu cầu những nhóm claim tương ứng. Việc OP trả claim nào còn phụ thuộc dữ liệu sẵn có, consent, chính sách riêng tư, yêu cầu claims và cấu hình của nhà cung cấp. Không giả định scope được chấp thuận đồng nghĩa mọi claim trong nhóm đều có giá trị hoặc đã được xác minh.

Scope **offline_access** liên quan tới việc xin refresh token và quyền truy cập khi người dùng không hiện diện. OP có thể yêu cầu consent rõ ràng hoặc điều kiện bổ sung; client phải tuân thủ chính sách cấp refresh token và bảo vệ refresh token như credential nhạy cảm.

### 3.3. Scope không phải claim

Scope mô tả nhóm thông tin hoặc quyền client yêu cầu. Claim là một thuộc tính thực tế được OP khẳng định trong ID token hoặc UserInfo response.

Ví dụ, scope **email** là yêu cầu nhóm email; claim **email** chứa địa chỉ email, còn **email_verified** cho biết OP đã xác minh địa chỉ theo chính sách của mình hay chưa. Không suy luận email đã được xác minh chỉ vì client nhận được claim email.

Scope cũng không phải role nghiệp vụ. Scope OIDC profile không cho phép client truy cập mọi dữ liệu hồ sơ trong API. Resource server vẫn cần access token đúng audience và kiểm tra quyền riêng của API.

## 4. Tổng quan Authorization Code Flow với openid

Một giao dịch OIDC Authorization Code Flow gồm các bước chính:

1. Client tạo state, nonce và PKCE verifier riêng cho giao dịch; tính code challenge bằng S256.
2. Client chuyển user agent tới authorization endpoint với response_type=code, scope có openid, client_id, redirect_uri và các tham số bảo vệ.
3. OP xác minh yêu cầu, xác thực người dùng nếu cần và xử lý consent.
4. OP chuyển user agent về redirect URI với authorization code và state, hoặc trả lỗi nếu yêu cầu thất bại.
5. Client kiểm tra state và giao dịch đang chờ trước khi xử lý code.
6. Client gửi code, redirect URI và PKCE verifier tới token endpoint; confidential client xác thực theo phương thức đã đăng ký.
7. OP kiểm tra code và các ràng buộc rồi trả ID token, access token và có thể có refresh token.
8. Client xác minh ID token theo OIDC. Nếu cần thêm claim, client có thể gọi UserInfo bằng access token.
9. Client tạo phiên ứng dụng an toàn và sử dụng access token đúng resource/audience.

Sơ đồ tương tác:

    Người dùng        Client / RP         Browser          OpenID Provider
        |                  |                 |                    |
        |-- Đăng nhập ---->|                 |                    |
        |                  |-- tạo state, nonce, PKCE ------------|
        |                  |                 |                    |
        |                  |-- authorize request ---------------->|
        |                  |   response_type=code                 |
        |                  |   scope=openid ...                   |
        |                  |                 |<-- đăng nhập/consent|
        |                  |<-- code + state ---------------------|
        |                  |                 |                    |
        |                  |-- code + verifier ------------------>|
        |                  |   token request                      |
        |                  |<-- ID token + access token -----------|
        |                  |                 |                    |
        |                  |-- xác minh ID token                  |
        |<-- phiên ứng dụng-|                 |                    |

Sơ đồ lược bỏ chi tiết HTTP, client authentication và các nhánh lỗi. Client cần thực hiện đầy đủ các bước xác minh trước khi coi người dùng đã đăng nhập.

## 5. Authorization request

Client gửi yêu cầu tới authorization endpoint của OP đã được cấu hình hoặc khám phá từ issuer tin cậy. Ví dụ:

    GET /authorize?
      response_type=code
      &client_id=web-client
      &redirect_uri=https%3A%2F%2Fapp.example.com%2Foidc%2Fcallback
      &scope=openid%20profile%20email
      &state=RANDOM_STATE
      &nonce=RANDOM_NONCE
      &code_challenge=BASE64URL_CHALLENGE
      &code_challenge_method=S256

Ý nghĩa các tham số:

| Tham số | Ý nghĩa |
|---|---|
| response_type=code | Yêu cầu authorization code flow |
| client_id | Định danh client đã đăng ký với OP |
| redirect_uri | Callback đã đăng ký, nơi OP trả authorization response |
| scope | Có openid để kích hoạt OIDC; có thể thêm scope hồ sơ cần thiết |
| state | Liên kết callback với giao dịch do client khởi tạo và giảm CSRF/login CSRF |
| nonce | Liên kết ID token với yêu cầu xác thực cụ thể |
| code_challenge | Giá trị PKCE dẫn xuất từ verifier |
| code_challenge_method=S256 | Dùng SHA-256 và Base64URL để tạo challenge |

Client có thể dùng thêm các tham số như:

- **prompt**: gợi ý cách OP tương tác với người dùng. Ví dụ, prompt=login yêu cầu OP thực hiện lại xác thực; prompt=consent yêu cầu hiển thị consent theo quy tắc OIDC.
- **max_age**: giới hạn thời gian kể từ lần xác thực gần nhất mà client chấp nhận. Nếu yêu cầu max_age, client cần kiểm tra auth_time trong ID token.
- **login_hint**: gợi ý định danh đăng nhập, không phải bằng chứng xác thực.
- **acr_values**: yêu cầu mức hoặc ngữ cảnh xác thực theo các giá trị mà OP hỗ trợ.
- **claims**: yêu cầu cụ thể các claim trong ID token hoặc UserInfo theo cú pháp OIDC.

Không dùng login_hint hoặc tham số giao diện làm căn cứ xác định người dùng đã xác thực. Kết quả phải dựa trên ID token đã được xác minh.

## 6. Xác thực người dùng và consent tại OP

Khi nhận authorization request, OP kiểm tra client, redirect URI, response type, scope, PKCE và các chính sách. Nếu người dùng chưa có phiên đăng nhập phù hợp, OP hiển thị trang xác thực. Nếu OP đã có phiên, nó có thể tái sử dụng phiên đó theo chính sách và các tham số prompt/max_age.

Sau khi xác thực, OP quyết định có cần hiển thị consent. Consent có thể được ghi nhớ cho client và các scope đã cấp trước đó, nhưng OP có thể yêu cầu consent lại khi:

- Client yêu cầu scope mới hoặc quyền rộng hơn.
- Chính sách tổ chức yêu cầu xác nhận lại.
- Người dùng thu hồi consent trước đó.
- Yêu cầu prompt=consent hoặc điều kiện xác thực/riêng tư khác yêu cầu tương tác.

OP chỉ nên phát hành token theo scope và claim được cho phép. Client cần xử lý trường hợp chỉ một phần scope được cấp hoặc yêu cầu bị từ chối. Không giả định người dùng đã đăng nhập đồng nghĩa mọi quyền đã được chấp thuận.

## 7. Authorization response và callback

Khi yêu cầu được chấp thuận, OP chuyển user agent về redirect URI:

    https://app.example.com/oidc/callback
      ?code=AUTHORIZATION_CODE
      &state=RANDOM_STATE

Nếu thất bại, response có thể chứa error và state, ví dụ access_denied. Client phải đối chiếu state ngay cả trong nhánh lỗi để bảo đảm phản hồi thuộc giao dịch ban đầu.

Callback cần:

1. Đọc state và tìm transaction record đã tạo trước khi chuyển hướng.
2. Kiểm tra state khớp, transaction còn hạn và chưa được xử lý.
3. Kiểm tra browser/session binding nếu kiến trúc có ràng buộc này.
4. Kiểm tra issuer response khi hỗ trợ nhiều OP, ví dụ tham số iss theo RFC 9207 hoặc redirect URI riêng cho từng issuer.
5. Chỉ gửi code tới token endpoint của OP đã gắn với transaction.
6. Tiêu thụ transaction theo cách một lần để callback lặp không thể đổi code lần nữa.

Không đổi code khi state sai, thiếu hoặc không tìm thấy transaction. Không lấy token endpoint, issuer, redirect URI hoặc PKCE verifier từ query parameter không tin cậy.

## 8. Đổi code tại token endpoint

Sau khi callback hợp lệ, client gửi yêu cầu back-channel tới token endpoint:

    POST /token
    Content-Type: application/x-www-form-urlencoded

    grant_type=authorization_code
    &client_id=web-client
    &code=AUTHORIZATION_CODE
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Foidc%2Fcallback
    &code_verifier=ORIGINAL_CODE_VERIFIER

Confidential client phải xác thực theo phương thức đã đăng ký, ví dụ client_secret_basic, private_key_jwt hoặc mutual TLS. Public client không thể giữ client secret và dựa vào client_id cùng PKCE để ràng buộc code với giao dịch ban đầu.

OP kiểm tra:

- Authorization code tồn tại, còn hạn và chưa được sử dụng.
- Code được cấp cho đúng client.
- Client authentication hợp lệ nếu client thuộc loại confidential.
- Redirect URI khớp với URI đã dùng trong authorization request theo quy tắc OAuth.
- PKCE verifier khớp code challenge đã gắn với code.
- Grant, scope, consent và các điều kiện cấp token còn hợp lệ.

Nếu hợp lệ, OP tiêu thụ code một lần và trả token response. Ví dụ cấu trúc:

    {
      "access_token": "ACCESS_TOKEN",
      "token_type": "Bearer",
      "expires_in": 3600,
      "id_token": "SIGNED_ID_TOKEN",
      "scope": "openid profile email",
      "refresh_token": "REFRESH_TOKEN_IF_GRANTED"
    }

Đây là ví dụ minh họa; trường thực tế phụ thuộc grant, scope, cấu hình OP và chính sách cấp refresh token. Không giả định refresh token luôn được trả về.

## 9. ID token: bằng chứng xác thực dành cho client

ID token là JWT do OP phát hành, chứa các claim về issuer, subject, audience, thời hạn và ngữ cảnh xác thực. Client dùng nó để xác minh kết quả OIDC và xác định subject trong phạm vi issuer.

Các claim quan trọng:

| Claim | Ý nghĩa |
|---|---|
| iss | Issuer đã phát hành ID token |
| sub | Định danh chủ thể tại issuer; ổn định trong phạm vi issuer và chính sách subject |
| aud | Audience; phải bao gồm client_id của RP |
| exp | Thời điểm ID token hết hạn |
| iat | Thời điểm ID token được phát hành |
| auth_time | Thời điểm OP xác thực người dùng gần nhất, khi được yêu cầu/cung cấp |
| nonce | Giá trị liên kết ID token với authorization request |
| acr | Ngữ cảnh hoặc mức xác thực theo quy ước OP |
| amr | Phương thức xác thực được sử dụng, nếu được OP cung cấp |
| azp | Authorized party; cần kiểm tra theo quy tắc OIDC khi có nhiều audience |
| name, email, email_verified | Các claim hồ sơ nếu được yêu cầu và OP cung cấp |

### 9.1. Các bước xác minh ID token

Client phải xác minh ID token trước khi tạo phiên đăng nhập:

1. **Xác định issuer mong đợi.** Issuer phải đến từ cấu hình hoặc discovery đã được tin cậy, không lấy từ token chưa xác minh để tự chọn nhà cung cấp.
2. **Lấy khóa xác minh đáng tin cậy.** Dùng JWKS URI được công bố trong metadata của issuer đã xác minh. Không tự động tải khóa từ jku hoặc x5u tùy ý trong JWT header.
3. **Kiểm tra chữ ký.** Chỉ chấp nhận thuật toán trong allowlist đã cấu hình. Từ chối thuật toán không hỗ trợ hoặc none.
4. **Kiểm tra iss.** Giá trị issuer phải khớp chính xác issuer mong đợi.
5. **Kiểm tra aud.** Audience phải chứa client_id của ứng dụng.
6. **Kiểm tra azp.** Nếu có nhiều audience, xác minh authorized party theo quy tắc OIDC; nếu azp xuất hiện, kiểm tra giá trị phù hợp với client.
7. **Kiểm tra exp và iat.** Token chưa hết hạn; thời điểm phát hành hợp lý và không nằm ngoài giới hạn clock skew được chấp nhận.
8. **Kiểm tra nonce.** Nếu authorization request gửi nonce, claim nonce trong ID token phải khớp giá trị đã lưu theo transaction.
9. **Kiểm tra auth_time.** Nếu yêu cầu max_age, kiểm tra auth_time và bảo đảm thời gian xác thực đáp ứng giới hạn.
10. **Áp dụng điều kiện bổ sung.** Kiểm tra acr/amr nếu ứng dụng yêu cầu mức xác thực cụ thể; không tự diễn giải giá trị không nằm trong hợp đồng với OP.

Nếu bất kỳ điều kiện bắt buộc nào không đạt, client phải từ chối ID token và không tạo phiên đăng nhập. Không chỉ giải mã payload rồi tin các claim.

### 9.2. Subject và định danh người dùng

Claim **sub** là định danh chủ thể trong phạm vi issuer. Không nên dùng email hoặc display name làm khóa định danh tài khoản vì các giá trị đó có thể thay đổi hoặc được tái sử dụng. Khóa liên kết tài khoản thường là cặp issuer và subject.

OIDC hỗ trợ public subject identifier và pairwise subject identifier. Với pairwise subject, cùng một người có thể có giá trị sub khác nhau ở các client/sector khác nhau để giảm khả năng liên kết hoạt động giữa các ứng dụng. Ứng dụng không nên giả định sub giống nhau giữa mọi client.

## 10. Access token và UserInfo

ID token và access token phục vụ hai bên nhận khác nhau:

| Thuộc tính | ID token | Access token |
|---|---|---|
| Dành cho | OIDC client / RP | Resource server hoặc endpoint được cấp quyền |
| Mục đích | Chứng minh kết quả xác thực và subject | Cho phép truy cập API trong phạm vi được cấp |
| Audience | Client ID | API/resource đích |
| Cách dùng | Xác minh rồi thiết lập phiên ứng dụng | Gửi tới API đúng audience, thường qua Authorization: Bearer |
| Không dùng để | Gọi API thay access token | Thay thế ID token để xác lập đăng nhập OIDC |

Không gửi ID token tới API để thay access token. Không dùng access token làm bằng chứng đăng nhập chỉ vì token có claim sub. Resource server phải xác minh access token theo chính sách API; OIDC client phải xác minh ID token theo OIDC.

### 10.1. Gọi UserInfo endpoint

Nếu cần claim ngoài những gì ID token chứa, client có thể gọi UserInfo endpoint bằng access token:

    GET /userinfo
    Authorization: Bearer ACCESS_TOKEN

UserInfo response chứa claim về người dùng theo scope và chính sách OP. Client cần bảo đảm response thuộc đúng subject của phiên đăng nhập. Claim **sub** trong UserInfo response phải khớp sub trong ID token đã xác minh; nếu không khớp, client không được ghép dữ liệu UserInfo vào tài khoản hiện tại.

Không gửi access token tới UserInfo endpoint tùy ý. Endpoint phải được lấy từ metadata của issuer đã xác minh, dùng TLS và được kiểm tra theo chính sách endpoint.

## 11. Từ xác thực OIDC đến phiên ứng dụng

OIDC hoàn tất khi client xác minh được ID token. Ứng dụng sau đó có thể tạo phiên riêng để phục vụ các request tiếp theo.

Với web app có backend:

- Backend tạo session identifier mới sau khi xác thực thành công để giảm session fixation.
- Cookie phiên nên dùng Secure, HttpOnly và SameSite phù hợp với response mode và luồng ứng dụng.
- Không đưa ID token, access token, refresh token hoặc client secret vào cookie không được bảo vệ hay URL.
- Lưu token ở phía server nếu kiến trúc yêu cầu backend gọi API; giới hạn quyền truy cập kho token.
- Xoay session khi thay đổi mức đặc quyền hoặc thực hiện account switch.

Với SPA:

- SPA là public client, không có client secret.
- Dùng authorization code với PKCE.
- Giảm thời gian token tồn tại trong JavaScript; đánh giá BFF nếu cần giữ token phía server.
- Bảo vệ XSS, dependency và callback vì script cùng origin có thể sử dụng dữ liệu phiên.

Với mobile/native:

- Dùng trình duyệt hệ thống và authorization code với PKCE.
- Lưu token trong vùng lưu trữ bảo mật phù hợp của hệ điều hành.
- Ràng buộc callback với ứng dụng và transaction; không dùng embedded webview để thu thập mật khẩu.

Đăng xuất ứng dụng, đăng xuất OP và thu hồi token là các thao tác khác nhau. Xóa cookie phiên ứng dụng không tự động thu hồi refresh token hoặc mọi access token đã phát hành. Thiết kế cần nêu rõ phạm vi logout, thời hạn token và cách thu hồi.

## 12. Các tham số xác thực và yêu cầu phiên

OIDC cung cấp các tham số để client mô tả yêu cầu xác thực:

| Tham số | Mục đích | Lưu ý |
|---|---|---|
| prompt=login | Yêu cầu OP xác thực lại người dùng | Không tự chứng minh xác thực mạnh hơn |
| prompt=none | Yêu cầu xử lý không tương tác | OP có thể trả login_required hoặc interaction_required |
| prompt=consent | Yêu cầu consent theo quy tắc OP | Người dùng vẫn có thể từ chối |
| max_age | Giới hạn tuổi của lần xác thực | Kiểm tra auth_time trong ID token |
| login_hint | Gợi ý tài khoản | Không phải bằng chứng danh tính |
| acr_values | Yêu cầu Authentication Context Class Reference | Chỉ dùng giá trị OP hỗ trợ và xác minh kết quả |
| claims | Yêu cầu claim cụ thể hoặc mức yêu cầu claim | Phải xử lý trường hợp claim không được cấp |

Nếu client cần xác thực lại cho thao tác nhạy cảm, nên xác định chính sách rõ ràng: max_age, mức acr cần thiết, cách xử lý khi OP không đáp ứng và cách thông báo cho người dùng. Không chỉ dựa vào việc người dùng vừa quay lại từ OP để kết luận lần xác thực mới đạt mức mong muốn.

## 13. Lỗi và rủi ro thường gặp

| Lỗi/rủi ro | Hậu quả | Biện pháp |
|---|---|---|
| Thiếu scope openid | Luồng chỉ là OAuth; không có bảo đảm OIDC/ID token | Gửi scope openid và kiểm tra ID token |
| Dùng access token làm ID token | API credential bị diễn giải sai thành danh tính | Phân biệt audience và mục đích; xác minh ID token |
| Không kiểm tra chữ ký ID token | Token giả có thể tạo phiên đăng nhập | Xác minh chữ ký bằng JWKS của issuer tin cậy |
| Không kiểm tra iss/aud | Chấp nhận token từ issuer hoặc client khác | So khớp issuer và audience chính xác |
| Bỏ qua nonce | ID token từ giao dịch khác có thể bị replay/ghép nhầm | Sinh nonce riêng và kiểm tra trong ID token |
| Bỏ state | Callback giả mạo hoặc login CSRF | Sinh state ngẫu nhiên và kiểm tra theo transaction |
| Không dùng PKCE | Code bị chặn có thể bị đổi | Authorization code với PKCE S256 |
| Redirect URI quá rộng | Code có thể bị chuyển tới host ngoài dự kiến | Đăng ký callback chính xác, tránh open redirect |
| Không kiểm tra sub ở UserInfo | Ghép dữ liệu của subject khác vào phiên hiện tại | UserInfo sub phải khớp ID token sub |
| Tin email là định danh duy nhất | Liên kết nhầm hoặc chiếm tài khoản khi email thay đổi/tái sử dụng | Dùng issuer + sub; xem email_verified theo chính sách |
| Không xử lý partial scope/consent | Ứng dụng giả định có claim hoặc quyền không được cấp | Kiểm tra scope thực tế và claim hiện diện |
| Lộ token trong URL/log | Credential bị thu thập và phát lại | Không ghi token; dùng back-channel và lưu trữ an toàn |
| Logout chỉ xóa cookie | Token phía server vẫn có thể còn hiệu lực | Xác định logout, revocation và token expiry riêng |

## 14. Checklist triển khai OIDC Authorization Code Flow

- [ ] Issuer/OP đến từ cấu hình hoặc discovery đã được xác minh.
- [ ] Client đã đăng ký redirect URI chính xác và response type code.
- [ ] Authorization request có scope openid.
- [ ] Chỉ yêu cầu profile, email, address, phone hoặc offline_access khi chức năng cần.
- [ ] State, nonce và PKCE verifier được tạo riêng cho mỗi giao dịch bằng CSPRNG.
- [ ] PKCE dùng S256; verifier không xuất hiện trong authorization URL.
- [ ] Callback kiểm tra state và transaction trước khi đổi code.
- [ ] Callback được gắn với issuer đã chọn; có biện pháp chống mix-up khi nhiều OP.
- [ ] Token request dùng đúng code, redirect URI và verifier; confidential client xác thực theo phương thức đã đăng ký.
- [ ] Authorization code được dùng một lần và token endpoint từ chối code sai client/redirect/verifier.
- [ ] ID token được xác minh chữ ký, thuật toán, iss, aud, azp, exp, iat, nonce và auth_time khi cần.
- [ ] Dùng issuer + sub làm định danh liên kết; không dùng email làm khóa tài khoản duy nhất.
- [ ] UserInfo được gọi bằng access token tới endpoint tin cậy; sub phải khớp ID token.
- [ ] Access token chỉ gửi tới API đúng audience; ID token không dùng thay access token.
- [ ] Phiên ứng dụng được tạo và xoay an toàn; token được bảo vệ khi lưu và truyền.
- [ ] Refresh token chỉ được cấp/lưu khi cần và có chính sách rotation, reuse detection, revocation.
- [ ] Có xử lý lỗi access_denied, login_required, consent_required, invalid_grant và token validation failure.

## 15. Bài tập thực hành

1. Một ứng dụng gửi scope profile email nhưng thiếu openid. Giải thích vì sao yêu cầu đó chưa phải OIDC Authentication Code Flow và sửa authorization request.
2. Một client yêu cầu openid profile email. Xác định scope nào kích hoạt OIDC và các claim nào có thể được trả về.
3. Một ID token có chữ ký hợp lệ nhưng aud chỉ chứa client_id của ứng dụng khác. Giải thích vì sao RP hiện tại phải từ chối.
4. Client đã gửi nonce A nhưng nhận ID token chứa nonce B. Xác định bước kiểm tra thất bại và hành động an toàn.
5. UserInfo trả sub khác với ID token. Phân tích rủi ro và cách xử lý.
6. Người dùng đã đăng nhập OP từ trước. So sánh hành vi của prompt=none, prompt=login và max_age.
7. Một SPA muốn giữ refresh token lâu dài trong localStorage. Đánh giá rủi ro XSS và đề xuất cách lưu trữ hoặc kiến trúc BFF phù hợp.
8. Một web app xóa cookie khi logout nhưng không thu hồi refresh token. Giải thích vì sao logout có thể chưa kết thúc toàn bộ credential lifecycle.

## 16. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| OpenID Connect (OIDC) | Lớp xác thực danh tính trên nền OAuth 2.0 |
| OpenID Provider (OP) | Authorization server cung cấp xác thực OIDC |
| Relying Party (RP) | Client sử dụng kết quả xác thực từ OP |
| scope openid | Scope bắt buộc để kích hoạt OIDC |
| Authorization Code Flow | Luồng trả code qua browser rồi đổi token tại token endpoint |
| ID token | JWT mang claim xác thực dành cho client |
| Access token | Credential dành cho resource server/API |
| UserInfo | Endpoint trả thêm claim người dùng bằng access token |
| sub | Định danh subject trong phạm vi issuer |
| nonce | Giá trị liên kết ID token với yêu cầu xác thực |
| auth_time | Thời điểm OP xác thực người dùng |
| acr / amr | Thông tin ngữ cảnh và phương thức xác thực |
| prompt | Gợi ý cách OP tương tác với người dùng |
| offline_access | Scope liên quan tới yêu cầu refresh token và truy cập khi người dùng không hiện diện |

OIDC Authorization Code Flow bắt đầu bằng scope openid, nhưng việc đăng nhập chỉ được chấp nhận sau khi client nhận và xác minh ID token đúng issuer, audience, chữ ký, thời hạn và nonce. Sau đó ứng dụng mới thiết lập phiên riêng; access token tiếp tục được dùng cho API theo audience và quyền được cấp.
