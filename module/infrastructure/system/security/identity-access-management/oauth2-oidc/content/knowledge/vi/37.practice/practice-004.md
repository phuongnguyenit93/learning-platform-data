# Xác minh ID token và liên kết tài khoản bằng issuer-subject

Trong OpenID Connect (OIDC), ID token cho biết một OpenID Provider (OP) đã xác thực một subject cho một client cụ thể. Ứng dụng đóng vai trò Relying Party (RP) phải xác minh ID token theo issuer, chữ ký, audience, thời hạn và các ràng buộc của authentication request trước khi tạo phiên đăng nhập. Khi lưu danh tính bên ngoài vào hệ thống, RP cần dùng cặp (iss, sub) làm khóa nhận diện, vì sub chỉ có ý nghĩa trong phạm vi issuer.

Bài thực hành này xây dựng một luồng đăng nhập và liên kết tài khoản cho một ứng dụng web giả định. Người học sẽ cấu hình một issuer tin cậy, thực hiện Authorization Code Flow với PKCE, xác minh ID token, tạo hoặc tìm principal nội bộ bằng (iss, sub), rồi triển khai thao tác liên kết một danh tính OIDC bổ sung vào tài khoản đã đăng nhập. Toàn bộ ví dụ áp dụng ở mức giao thức và kiến trúc, không phụ thuộc ngôn ngữ lập trình hay framework.

## 1. Kết quả cần đạt

Sau bài thực hành, có thể:

- Phân biệt ID token với access token và hiểu RP là bên tiêu thụ ID token.
- Thiết lập trust configuration cho issuer và metadata OIDC.
- Khởi tạo Authorization Code Flow với state, nonce và PKCE.
- Xác minh chữ ký và các claim bắt buộc của ID token theo OIDC Core.
- Phân biệt iss, sub, aud, azp, nonce và auth_time.
- Lưu external identity bằng khóa duy nhất (issuer, subject).
- Tạo phiên ứng dụng sau khi xác minh thành công.
- Thiết kế account linking yêu cầu xác thực lại và chống CSRF/account takeover.
- Kiểm thử các trường hợp sai issuer, sai audience, nonce mismatch, token hết hạn và subject trùng giữa các issuer.

## 2. Bối cảnh và kiến trúc

Giả sử ứng dụng customer-portal hỗ trợ người dùng đăng nhập bằng một OP đã được quản trị viên cấu hình. Một người dùng có thể đăng nhập bằng danh tính này và sau đó liên kết thêm một danh tính OIDC khác vào cùng tài khoản nội bộ.

Các thành phần:

| Thành phần | Trách nhiệm |
|---|---|
| Browser | Khởi tạo đăng nhập, chuyển hướng đến OP và nhận callback. |
| Customer Portal (RP) | Quản lý authorization transaction, xác minh ID token, tạo phiên và quản lý liên kết tài khoản. |
| OpenID Provider (OP) | Xác thực người dùng, phát authorization code và ID token. |
| Tenant/account directory | Lưu principal nội bộ, external identity và membership. |
| Session store | Lưu phiên ứng dụng sau khi đăng nhập thành công. |

Luồng tổng quát:

~~~text
Browser
  |
  | 1. Bắt đầu đăng nhập
  v
Customer Portal (RP)
  | 2. Tạo state, nonce, PKCE
  | 3. Lưu transaction server-side
  |
  | 4. Redirect Authorization Request
  v
OpenID Provider
  | 5. Xác thực người dùng
  | 6. Trả authorization code
  v
Browser -> RP callback
             |
             | 7. Kiểm tra state / issuer response
             | 8. Đổi code tại đúng token endpoint
             | 9. Xác minh ID token
             | 10. Tra cứu (iss, sub)
             v
       Account Directory
             |
             | 11. Tạo hoặc tìm principal
             v
       Application Session
~~~

ID token được dùng để xác minh kết quả đăng nhập tại RP. Access token, nếu có, là credential dành cho Resource Server và không được dùng thay ID token trong bước xác minh đăng nhập.

## 3. Chuẩn bị issuer trust configuration

RP cần có một issuer đã được tin cậy trước khi bắt đầu luồng đăng nhập. Không lấy issuer hoặc JWKS URL tùy ý từ query parameter, JWT chưa xác minh hoặc email người dùng.

Ví dụ cấu hình:

~~~yaml
issuer: https://identity.example.net
client_id: customer-portal
redirect_uri: https://portal.example.net/oidc/callback
authorization_endpoint: https://identity.example.net/authorize
token_endpoint: https://identity.example.net/token
jwks_uri: https://identity.example.net/.well-known/jwks.json
allowed_id_token_signing_algorithms:
  - RS256
~~~

Đây là cấu hình minh họa. Trong triển khai thực tế, endpoint và thuật toán phải lấy từ metadata đã xác minh và policy của OP.

Quy trình chuẩn bị:

1. Đăng ký customer-portal tại OP.
2. Đăng ký chính xác redirect URI được phép.
3. Xác định issuer identifier theo cấu hình OP.
4. Lấy OIDC Discovery metadata từ nguồn tin cậy qua HTTPS.
5. Kiểm tra trường issuer trong metadata khớp chính xác issuer dự kiến.
6. Lưu authorization endpoint, token endpoint, JWKS URI và signing algorithms được hỗ trợ.
7. Cấu hình client authentication nếu RP là confidential client.
8. Giữ client secret hoặc private key trong secret manager; không đưa credential vào browser hoặc source code công khai.

Với public client, không thể dựa vào client secret để xác thực ứng dụng. Authorization Code Flow phải dùng PKCE; với ứng dụng web server-side confidential, PKCE vẫn là lớp bảo vệ hữu ích.

### Trust boundary

- Chỉ metadata của issuer đã được onboarding mới được dùng.
- Chỉ JWKS URI gắn với issuer đó mới được dùng để xác minh ID token.
- Không tự động thêm issuer mới chỉ vì token có claim iss khác.
- Không tải khóa từ jku hoặc x5u tùy ý trong JWT header.
- Không dùng chung trust configuration giữa development, staging và production nếu các môi trường có issuer/client khác nhau.

## 4. Tạo authorization transaction

Khi người dùng bấm đăng nhập, RP tạo một transaction riêng cho lần đăng nhập đó. Transaction cần ràng buộc callback với browser session và issuer đã chọn.

Các giá trị:

| Giá trị | Mục đích | Yêu cầu |
|---|---|---|
| state | Liên kết authorization response với request ban đầu và chống CSRF. | Sinh ngẫu nhiên, khó đoán, dùng một lần. |
| nonce | Ràng buộc ID token với authentication request. | Sinh ngẫu nhiên, lưu để so khớp khi nhận ID token. |
| code_verifier | Bí mật PKCE dùng khi đổi authorization code. | Sinh ngẫu nhiên, chỉ giữ ở RP. |
| code_challenge | Giá trị gửi đến OP để ràng buộc authorization code. | Tính bằng S256 từ code_verifier. |
| issuer | Ghi nhận OP dự kiến cho transaction. | Lấy từ trust configuration đã chọn. |
| redirect_uri | Callback được đăng ký. | Khớp chính xác với client registration. |

Ví dụ transaction lưu server-side:

~~~json
{
  "transaction_id": "tx-9c21",
  "state_hash": "<hash-of-random-state>",
  "nonce": "<random-nonce>",
  "code_verifier": "<pkce-verifier>",
  "issuer": "https://identity.example.net",
  "client_id": "customer-portal",
  "redirect_uri": "https://portal.example.net/oidc/callback",
  "created_at": "2026-12-04T10:00:00Z",
  "expires_at": "2026-12-04T10:05:00Z",
  "status": "PENDING"
}
~~~

Không lưu code_verifier trong browser URL hoặc log. Transaction phải có thời hạn ngắn, gắn với browser/session phù hợp và chỉ được tiêu thụ một lần. Có thể lưu hash của state để tra cứu thay vì lưu state dạng rõ.

### PKCE S256

RP sinh code_verifier ngẫu nhiên theo yêu cầu độ dài/charset của RFC 7636, sau đó tính:

~~~text
code_challenge =
  BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
~~~

Chỉ dùng S256; không chọn plain khi có thể dùng S256. code_verifier được gửi đến token endpoint cùng authorization code để OP kiểm tra.

## 5. Gửi Authorization Request

RP chuyển browser đến authorization endpoint với các tham số minh họa:

~~~http
GET /authorize?
  response_type=code&
  client_id=customer-portal&
  redirect_uri=https%3A%2F%2Fportal.example.net%2Foidc%2Fcallback&
  scope=openid%20profile%20email&
  state=<random-state>&
  nonce=<random-nonce>&
  code_challenge=<base64url-sha256>&
  code_challenge_method=S256
Host: identity.example.net
~~~

Các điểm cần kiểm tra:

- scope phải chứa openid để yêu cầu OIDC authentication.
- response_type=code dùng Authorization Code Flow.
- client_id và redirect_uri phải khớp registration.
- state, nonce và PKCE challenge phải thuộc transaction đang chờ.
- Không đưa dữ liệu nhạy cảm hoặc thông tin định danh tùy ý vào state nếu không cần thiết.
- Nếu hỗ trợ nhiều issuer, lưu issuer dự kiến trong transaction và dùng biện pháp chống issuer mix-up.

RP không nên cho callback tự quyết định token endpoint. Endpoint phải thuộc issuer đã gắn với transaction bắt đầu trước đó.

## 6. Xử lý authorization callback

OP chuyển browser về redirect URI với authorization code và state, hoặc trả lỗi:

~~~http
GET /oidc/callback?code=<authorization-code>&state=<random-state>
Host: portal.example.net
~~~

RP xử lý:

1. Tìm transaction tương ứng với state và browser session.
2. So khớp state theo cách an toàn; từ chối nếu thiếu, sai, hết hạn hoặc đã dùng.
3. Đánh dấu transaction đang được xử lý nguyên tử để chống callback replay.
4. Kiểm tra authorization response issuer (iss) nếu OP hỗ trợ RFC 9207 hoặc profile yêu cầu.
5. Nếu callback trả OAuth error, xử lý như lỗi authorization; không cố đổi code.
6. Gửi authorization code đến token endpoint thuộc đúng issuer.
7. Gửi đúng redirect URI, client authentication nếu có và PKCE code_verifier.
8. Không ghi authorization code, verifier hoặc token vào log.

Nếu state không khớp, dừng luồng. Không tạo session dựa trên một callback chỉ có code.

## 7. Đổi authorization code lấy token

RP gửi token request qua TLS:

~~~http
POST /token HTTP/1.1
Host: identity.example.net
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code
&code=<authorization-code>
&redirect_uri=https%3A%2F%2Fportal.example.net%2Foidc%2Fcallback
&client_id=customer-portal
&code_verifier=<original-pkce-verifier>
~~~

Confidential client còn phải xác thực tại token endpoint bằng phương thức đã đăng ký. Không gửi client secret trong URL.

Token response có thể chứa:

~~~json
{
  "token_type": "Bearer",
  "expires_in": 3600,
  "access_token": "<access-token>",
  "id_token": "<signed-id-token>"
}
~~~

RP dùng id_token để xác minh đăng nhập. Access token chỉ được dùng khi RP cần gọi UserInfo hoặc API tương ứng, theo audience và quyền được cấp. Không suy ra danh tính chỉ từ access token nếu profile của API không định nghĩa mục đích đó.

Nếu token response thiếu ID token trong một OIDC flow yêu cầu ID token, hoặc có lỗi token endpoint, không tạo application session.

## 8. Xác minh chữ ký ID token

ID token thường là JWT được OP ký. RP phải xác minh chữ ký bằng public key phù hợp lấy từ JWKS của issuer đã tin cậy.

Quy trình:

1. Đọc JWT header như dữ liệu chưa tin cậy.
2. Kiểm tra alg nằm trong allowlist đã cấu hình; từ chối none và thuật toán không được phép.
3. Dùng kid để tìm public key phù hợp trong JWKS của đúng issuer.
4. Nếu kid chưa có, refresh JWKS từ URI tin cậy với giới hạn; nếu vẫn không tìm thấy key thì từ chối.
5. Kiểm tra key type, use và thuật toán tương thích.
6. Xác minh chữ ký trên đúng signing input của JWT.
7. Chỉ sau khi chữ ký hợp lệ mới tin các claim trong payload.

Không lấy khóa từ URL tùy ý trong JWT header. Không chọn key chỉ theo kid mà bỏ qua issuer. Trong hệ thống nhiều issuer, cache JWKS phải được namespace theo issuer vì kid không duy nhất toàn cục.

## 9. Xác minh các claim bắt buộc của ID token

Sau chữ ký, RP kiểm tra các claim theo OIDC Core:

| Claim | Điều kiện kiểm tra |
|---|---|
| iss | Phải khớp chính xác issuer đã cấu hình và issuer của transaction. |
| sub | Phải có, là chuỗi định danh subject không rỗng. |
| aud | Phải chứa client_id của RP. |
| exp | Thời điểm hiện tại phải trước thời điểm hết hạn, có clock skew nhỏ theo policy. |
| iat | Thời điểm phát hành phải hợp lý; không chấp nhận giá trị tương lai ngoài clock skew cho phép. |
| nonce | Nếu request đã gửi nonce, giá trị trong ID token phải khớp transaction tương ứng. |
| azp | Nếu có, phải khớp client_id; nếu aud có nhiều giá trị, RP cần kiểm tra authorized party theo OIDC Core. |

Ngoài ra, kiểm tra nbf nếu token/profile có claim này; kiểm tra auth_time nếu RP đã yêu cầu max_age; kiểm tra acr/amr nếu policy yêu cầu mức xác thực cụ thể. Các hash claim như c_hash hoặc at_hash cần được kiểm tra khi flow/profile và response có yêu cầu.

### Audience và authorized party

aud xác định bên nhận ID token. Với ID token, audience thường là OIDC client ID. Nếu có nhiều audience, RP cần xác minh azp theo quy tắc OIDC; không chấp nhận token chỉ vì client ID xuất hiện ở một vị trí không liên quan.

Không nhầm client_id trong access token với aud của ID token. ID token được phát hành để RP xác minh đăng nhập, không phải để gọi Resource Server.

### Nonce

nonce trong ID token phải khớp giá trị RP đã tạo và lưu trong transaction. Nonce giúp ràng buộc ID token với authentication request, giảm nguy cơ token cũ hoặc token từ transaction khác bị chèn vào callback.

Không dùng state thay nonce:

- state liên kết authorization response với browser transaction và chống CSRF.
- nonce liên kết ID token với authentication request.
- PKCE ràng buộc authorization code với client đã khởi tạo giao dịch.

Ba giá trị này giải quyết các rủi ro khác nhau.

## 10. Kiểm tra thời gian và các điều kiện xác thực

RP cần đồng bộ đồng hồ bằng nguồn đáng tin. Clock skew chỉ nên nhỏ và được cấu hình rõ.

Ví dụ ID token payload:

~~~json
{
  "iss": "https://identity.example.net",
  "sub": "00u7a91c",
  "aud": "customer-portal",
  "iat": 1796388000,
  "exp": 1796391600,
  "nonce": "<nonce-from-transaction>"
}
~~~

Không dùng ví dụ thời gian làm cấu hình production. Kiểm tra:

- exp chưa qua.
- iat không nằm quá xa trong tương lai.
- nbf nếu có đã đến thời điểm hiệu lực.
- auth_time đáp ứng max_age nếu đã yêu cầu.
- ID token thuộc transaction hiện tại, không phải callback cũ.

Nếu ID token hết hạn hoặc nonce sai, từ chối đăng nhập. Không tăng clock skew lớn để sửa lỗi đồng hồ; khắc phục đồng bộ thời gian.

## 11. Xác minh UserInfo nếu có sử dụng

RP có thể gọi UserInfo endpoint bằng access token để lấy thêm profile claims. Khi dùng UserInfo:

1. Gửi access token qua Authorization header theo token type được cấp.
2. Gọi UserInfo endpoint lấy từ metadata issuer đã tin cậy.
3. Kiểm tra TLS và response format.
4. So sánh sub trong UserInfo response với sub của ID token đã xác minh.
5. Nếu hai giá trị không khớp, không dùng UserInfo claims và xử lý response như lỗi bảo mật.

Không dùng email hoặc display name trong UserInfo để thay thế subject. sub là định danh giao thức để liên kết UserInfo với ID token.

## 12. Dùng cặp (iss, sub) làm external identity key

Trong OIDC, sub là định danh subject do issuer cấp. Giá trị này chỉ duy nhất trong phạm vi issuer. Hai issuer khác nhau có thể cấp cùng một chuỗi sub cho hai người khác nhau.

Ví dụ:

| Issuer (iss) | Subject (sub) | External identity |
|---|---|---|
| https://identity-a.example.net | user-17 | (issuer-A, user-17) |
| https://identity-b.example.net | user-17 | (issuer-B, user-17) |

Hai dòng trên là hai external identity khác nhau. Không dùng riêng sub làm khóa toàn cục.

Khóa logic:

~~~text
external_identity_key = (canonical_issuer, subject)
~~~

canonical_issuer là issuer identifier đã xác minh và được lưu nhất quán. Không tự ý lowercase, trim hoặc biến đổi issuer/subject để tạo khóa khác với giá trị giao thức. So sánh theo quy tắc chính xác của OIDC và URI issuer đã cấu hình.

### Vì sao không dùng email làm khóa?

Email có thể thay đổi, chưa được xác minh, được tái cấp cho người khác hoặc trùng giữa nhiều IdP. email_verified=true là một tín hiệu về trạng thái xác minh email theo OP, không biến email thành định danh bất biến và không chứng minh hai tài khoản cùng chủ thể.

Không tự động liên kết tài khoản chỉ vì:

- Email hai issuer giống nhau.
- Tên hiển thị giống nhau.
- Ảnh đại diện giống nhau.
- Người dùng khai rằng hai tài khoản thuộc cùng một người.

Email có thể dùng để hiển thị hoặc hỗ trợ tìm kiếm tài khoản, nhưng quyết định identity linking phải dựa trên external identity đã xác minh và quy trình liên kết có kiểm soát.

## 13. Mô hình dữ liệu cho external identity

Tách principal nội bộ khỏi danh tính do issuer quản lý. Một principal nội bộ có thể liên kết nhiều external identity; mỗi cặp (iss, sub) chỉ được liên kết với tối đa một principal.

Ví dụ cấu trúc logic:

~~~sql
CREATE TABLE external_identity (
  id                 VARCHAR(64) PRIMARY KEY,
  issuer             VARCHAR(512) NOT NULL,
  subject            VARCHAR(255) NOT NULL,
  local_user_id      VARCHAR(64) NOT NULL,
  linked_at          TIMESTAMP NOT NULL,
  linked_by          VARCHAR(64) NOT NULL,
  status             VARCHAR(16) NOT NULL,
  UNIQUE (issuer, subject)
);
~~~

Đây là mô hình minh họa; kiểu dữ liệu, độ dài và cú pháp phụ thuộc hệ quản trị dữ liệu. Điều quan trọng:

- Có unique constraint trên (issuer, subject).
- local_user_id tham chiếu principal nội bộ.
- Lưu thời điểm và actor đã thực hiện liên kết để audit.
- Có trạng thái active/disabled hoặc cơ chế unlink có kiểm soát.
- Không lưu access token/ID token như dữ liệu nhận diện lâu dài.
- Không lưu raw token vào log hoặc cột dùng để tra cứu danh tính.

Nếu issuer có thể dài hơn giới hạn cột hoặc hệ thống cần so khớp canonical URI, chọn schema đủ chứa giá trị hợp lệ và kiểm thử unique constraint theo collation/case sensitivity của database.

## 14. Đăng nhập lần đầu: tạo hoặc tìm principal

Sau khi ID token đã được xác minh đầy đủ:

1. Lấy iss và sub đã xác minh.
2. Tìm external identity theo cặp (iss, sub).
3. Nếu đã có bản ghi active, tải principal nội bộ tương ứng.
4. Nếu chưa có, áp dụng policy đăng ký người dùng mới.
5. Nếu cho phép tự đăng ký, tạo principal và external identity trong cùng transaction dữ liệu.
6. Nếu email đã tồn tại nhưng external identity chưa có, không tự động gộp tài khoản.
7. Tạo application session sau khi principal và policy đều hợp lệ.

Pseudocode:

~~~text
claims = validate_id_token(id_token, transaction)
issuer = claims.iss
subject = claims.sub

identity = find_external_identity(issuer, subject)

if identity exists and identity.status == ACTIVE:
    principal = load_local_user(identity.local_user_id)
else:
    principal = apply_registration_policy(claims)
    if registration_allowed:
        create_principal_and_external_identity_atomically(
            principal,
            issuer,
            subject
        )
    else:
        stop_and_require_account_recovery_or_invitation()

create_application_session(principal)
~~~

Không tạo session trước khi xác minh xong ID token. Nếu tạo principal và external identity, dùng transaction hoặc thao tác idempotent để tránh tạo bản ghi trùng khi callback được gửi lại.

## 15. Liên kết một danh tính OIDC vào tài khoản đang đăng nhập

Account linking khác đăng nhập lần đầu. Người dùng đã có principal nội bộ và muốn thêm một external identity để có thể đăng nhập bằng phương thức đó trong tương lai.

Luồng an toàn:

1. Người dùng đang đăng nhập vào tài khoản nội bộ hiện tại.
2. Ứng dụng yêu cầu re-authentication hoặc step-up authentication theo mức rủi ro.
3. Người dùng chọn Liên kết tài khoản đăng nhập.
4. RP tạo linking transaction mới với state, nonce, PKCE và issuer đích.
5. Người dùng xác thực tại OP thứ hai.
6. RP xử lý callback và xác minh ID token đầy đủ.
7. RP lấy (iss, sub) từ ID token đã xác minh.
8. Kiểm tra cặp này chưa được liên kết với principal khác.
9. Hiển thị rõ issuer/account đang được liên kết và yêu cầu xác nhận.
10. Ghi external identity vào principal hiện tại bằng transaction có unique constraint.
11. Ghi audit event và thông báo cho người dùng theo policy.

Việc liên kết phải được khởi tạo từ phiên đã xác thực và gắn với principal hiện tại ở server-side. Không nhận local_user_id từ query parameter/callback để quyết định tài khoản đích.

### Re-authentication và step-up

Đối với thao tác thay đổi phương thức đăng nhập, yêu cầu người dùng chứng minh lại quyền kiểm soát tài khoản hiện tại. Tùy rủi ro, có thể yêu cầu:

- Xác thực lại bằng credential hiện tại.
- MFA hoặc phương thức mạnh hơn.
- max_age để yêu cầu OP xác thực gần đây.
- Kiểm tra auth_time trong ID token.
- Xác nhận bằng kênh thông báo đã đăng ký.

Không coi việc có một phiên cũ còn hoạt động là đủ cho thao tác liên kết danh tính có ảnh hưởng lớn.

## 16. Chống account takeover và link collision

Các tình huống phải từ chối:

| Tình huống | Hành vi |
|---|---|
| (iss, sub) đã liên kết với principal khác | Từ chối; không tự chuyển external identity sang tài khoản mới. |
| ID token có email trùng tài khoản hiện tại nhưng chưa có link proof | Không tự động liên kết. |
| Người dùng không có phiên nội bộ hợp lệ | Không cho phép thao tác link. |
| Linking transaction hết hạn hoặc state sai | Từ chối callback. |
| Nonce trong ID token không khớp | Từ chối ID token. |
| Issuer không thuộc allowlist của linking transaction | Từ chối. |
| Audience không chứa client_id | Từ chối ID token. |
| Subject rỗng hoặc thiếu | Từ chối. |
| Hai request đồng thời cùng link một external identity | Unique constraint chỉ cho một thao tác thành công. |

Nếu cặp (iss, sub) đã thuộc tài khoản khác, quy trình giải quyết phải là account recovery hoặc hỗ trợ có xác minh, không phải move link tự động. Điều này ngăn attacker chiếm danh tính đăng nhập bằng cách khởi tạo liên kết trước.

## 17. Pairwise subject identifiers

Một số OP dùng pairwise subject identifier: cùng một người có thể nhận sub khác nhau ở các sector/client khác nhau. Đây là cơ chế bảo vệ quyền riêng tư, giảm khả năng các RP khác nhau liên kết hoạt động của cùng người dùng.

Hệ quả:

- Không giả định một người có cùng sub ở mọi client.
- Không dùng sub để theo dõi người dùng xuyên các RP.
- Nếu ứng dụng có nhiều client ID hoặc sector identifier, hãy xác định policy liên kết identity trong phạm vi issuer/client phù hợp.
- Nếu OP cấp subject khác nhau theo client, account linking phải dùng quy trình chứng minh cả hai danh tính; không suy ra cùng người chỉ từ profile/email.

Trong một RP, (iss, sub) là khóa external identity theo issuer và subject mà RP nhận được. Nếu OP thay đổi subject theo sector, RP phải xử lý như external identity khác trừ khi có cơ chế account linking được xác minh.

## 18. Unlink và vòng đời external identity

Người dùng hoặc quản trị viên có thể cần gỡ một external identity. Unlink cần được bảo vệ tương tự link:

1. Xác định principal hiện tại từ phiên đã xác minh.
2. Yêu cầu re-authentication/step-up nếu thao tác có rủi ro.
3. Hiển thị danh tính sẽ gỡ, gồm issuer đã tin cậy và thông tin nhận diện tối thiểu.
4. Kiểm tra tài khoản còn phương thức đăng nhập hợp lệ khác không.
5. Gỡ liên kết bằng transaction và audit.
6. Thu hồi session/grant liên quan nếu policy yêu cầu.
7. Gửi thông báo bảo mật khi phù hợp.

Không cho phép người dùng gỡ phương thức đăng nhập cuối cùng nếu việc đó làm tài khoản không thể khôi phục, trừ khi có quy trình recovery thay thế đã xác minh.

Unlink ở ứng dụng không nhất thiết revoke consent/grant tại OP. Nếu cần thu hồi quyền đã cấp, thực hiện quy trình revocation tương ứng; xóa external identity mapping và revoke token là hai hành động khác nhau.

## 19. Xử lý nhiều issuer và issuer mix-up

Nếu RP hỗ trợ nhiều OP, mỗi linking transaction phải ghi rõ issuer dự kiến. Callback không được tự chọn issuer dựa trên iss chưa xác minh hoặc URL do browser gửi.

Kiểm soát:

- Chọn issuer từ registry/allowlist.
- Gắn issuer, metadata và token endpoint với transaction.
- Dùng state, nonce và PKCE riêng cho từng transaction.
- Kiểm tra authorization response issuer theo RFC 9207 nếu được hỗ trợ.
- Gửi code đến token endpoint đúng issuer.
- Xác minh iss trong ID token khớp issuer dự kiến.
- Namespace JWKS cache theo issuer.

Nếu response đến từ issuer khác transaction, từ chối và ghi audit event. Không thử gửi cùng authorization code đến token endpoint của issuer khác.

## 20. Quản lý session sau đăng nhập

Chỉ sau khi ID token hợp lệ và principal đã được xác định, RP mới tạo application session.

Session nên:

- Được tạo mới sau đăng nhập để chống session fixation.
- Dùng cookie Secure, HttpOnly và SameSite phù hợp với luồng ứng dụng.
- Có thời hạn idle và absolute timeout.
- Có khả năng revoke khi người dùng logout, account link/unlink hoặc có sự cố.
- Không chứa raw ID token hoặc access token nếu không cần.
- Gắn với principal nội bộ, không dùng email làm session subject key.
- Có audit event cho login, link, unlink và recovery.

ID token có thời hạn riêng và không nhất thiết là session cookie. RP có thể tạo session ứng dụng riêng sau khi hoàn tất xác minh OIDC.

## 21. Bộ kiểm thử cho ID token validation

Tạo test fixture bằng issuer test và signing key không nhạy cảm. Không dùng token hoặc private key production.

| ID | Fixture | Kết quả mong đợi |
|---|---|---|
| IDV-01 | Chữ ký hợp lệ, issuer/audience/time/nonce đúng | Chấp nhận. |
| IDV-02 | Chữ ký sai | Từ chối. |
| IDV-03 | alg=none hoặc thuật toán ngoài allowlist | Từ chối. |
| IDV-04 | iss khác issuer của transaction | Từ chối. |
| IDV-05 | aud không chứa client_id | Từ chối. |
| IDV-06 | Nhiều audience nhưng azp không khớp client_id | Từ chối theo OIDC validation. |
| IDV-07 | exp đã qua | Từ chối. |
| IDV-08 | iat ở tương lai vượt clock skew | Từ chối. |
| IDV-09 | Nonce không khớp transaction | Từ chối. |
| IDV-10 | Thiếu sub hoặc sub rỗng | Từ chối. |
| IDV-11 | kid không có trong JWKS sau refresh | Từ chối. |
| IDV-12 | JWKS lấy từ issuer khác | Không dùng key đó; từ chối. |
| IDV-13 | auth_time quá cũ khi request có max_age | Từ chối hoặc yêu cầu xác thực lại theo policy. |
| IDV-14 | UserInfo sub khác ID token sub | Bỏ UserInfo claims và xử lý như lỗi. |

## 22. Bộ kiểm thử cho account linking

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| LINK-01 | External identity mới, user đã re-authenticate | Liên kết với principal hiện tại sau xác nhận. |
| LINK-02 | Cặp (iss, sub) đã thuộc principal hiện tại | Báo đã liên kết; thao tác idempotent theo policy. |
| LINK-03 | Cặp (iss, sub) thuộc principal khác | Từ chối, không tự chuyển link. |
| LINK-04 | Email trùng nhưng (iss, sub) chưa được link | Không tự động hợp nhất tài khoản. |
| LINK-05 | Linking callback không có session nội bộ | Từ chối. |
| LINK-06 | State sai/hết hạn/đã dùng | Từ chối callback. |
| LINK-07 | Nonce mismatch | Từ chối ID token. |
| LINK-08 | Issuer callback khác issuer đã chọn | Từ chối issuer mix-up. |
| LINK-09 | Hai request đồng thời link cùng (iss, sub) | Chỉ một transaction tạo được unique mapping. |
| LINK-10 | Unlink identity cuối cùng không có recovery | Chặn hoặc yêu cầu thiết lập phương thức recovery trước. |
| LINK-11 | Link thành công | Có audit event và thông báo theo policy. |
| LINK-12 | User cố truyền local_user_id khác qua callback | Bỏ qua giá trị caller; dùng principal gắn với session server-side. |

## 23. Log và audit an toàn

Nên ghi:

- Correlation ID và transaction ID.
- Issuer ID đã cấu hình.
- Kết quả validation dạng mã: signature, issuer, audience, nonce, expiry.
- External identity fingerprint hoặc internal external-identity ID.
- Principal ID nội bộ sau khi xác định.
- Hành động link/unlink và kết quả.
- Actor thực hiện, thời gian và trạng thái re-authentication.
- Lý do từ chối ở dạng mã không tiết lộ thông tin tài khoản khác.

Không ghi:

- Raw ID token, access token, refresh token hoặc authorization code.
- code_verifier, client secret hoặc private key.
- Toàn bộ UserInfo response nếu có PII không cần thiết.
- Email/subject đầy đủ vào metric label hoặc log công khai.

Audit log phải cho phép điều tra ai đã liên kết danh tính nào vào principal nào, nhưng cần hạn chế quyền truy cập và retention theo chính sách dữ liệu.

## 24. Tiêu chí nghiệm thu

Bài thực hành được xem là đạt khi:

- RP chỉ sử dụng issuer đã được cấu hình và xác minh metadata.
- Authorization Code Flow dùng PKCE S256, state và nonce.
- Callback được ràng buộc với transaction và issuer đã bắt đầu.
- ID token được xác minh chữ ký bằng JWKS đúng issuer.
- Các claim iss, sub, aud, exp, iat, nonce và azp được kiểm tra theo OIDC Core.
- ID token không bị dùng làm access token để gọi API.
- External identity được lưu bằng cặp (iss, sub) với unique constraint.
- Đăng nhập lần đầu không tự động hợp nhất tài khoản chỉ vì email trùng.
- Account linking yêu cầu phiên nội bộ hợp lệ, re-authentication và xác nhận.
- Cặp external identity đã thuộc principal khác bị từ chối.
- Callback replay, nonce mismatch và issuer mix-up đều bị chặn.
- Unlink có audit và không làm mất phương thức recovery cuối cùng.
- Log không chứa token, authorization code, verifier hoặc secret.
- Bộ kiểm thử IDV và LINK chạy qua cả trường hợp hợp lệ lẫn từ chối.

## 25. Lỗi thường gặp và cách tránh

| Lỗi | Hậu quả | Cách tránh |
|---|---|---|
| Chỉ decode ID token | Claim chưa được xác minh có thể bị giả mạo. | Xác minh chữ ký và claim theo OIDC Core. |
| Chỉ kiểm tra chữ ký | Token có thể dành cho client/issuer khác. | Kiểm tra iss, aud, thời hạn, nonce và các điều kiện liên quan. |
| Dùng ID token gọi API | Nhầm authentication với authorization. | API chỉ nhận access token đúng audience. |
| Dùng sub đơn lẻ | Hai issuer có thể cấp cùng subject. | Dùng cặp (iss, sub). |
| Dùng email làm unique identity | Email đổi, trùng hoặc chưa xác minh. | Dùng external identity key và account-linking flow. |
| Tự động link theo email giống nhau | Account takeover hoặc gộp nhầm. | Yêu cầu xác thực cả tài khoản hiện tại và identity mới. |
| Không kiểm tra nonce | ID token từ transaction khác có thể bị chèn. | Lưu và so khớp nonce theo transaction. |
| Dùng state thay nonce | Bỏ sót ràng buộc ID token. | Dùng state, nonce và PKCE đúng vai trò riêng. |
| Cho callback chọn token endpoint | Authorization code có thể gửi nhầm issuer. | Gắn endpoint với transaction server-side. |
| Không có unique constraint | Hai request đồng thời có thể link cùng identity vào hai tài khoản. | Unique constraint (iss, sub) và xử lý conflict. |
| Link không cần re-authentication | Kẻ chiếm phiên cũ có thể thêm phương thức đăng nhập của họ. | Step-up/re-authentication trước link/unlink. |

## 26. Nguyên tắc cần ghi nhớ

1. ID token chứng minh kết quả xác thực cho OIDC client; nó không phải access token.
2. RP phải xác minh chữ ký bằng khóa từ JWKS của issuer đã tin cậy.
3. iss phải khớp issuer dự kiến; aud phải chứa client_id.
4. nonce ràng buộc ID token với authentication request; state chống CSRF và liên kết callback; PKCE bảo vệ authorization code.
5. sub chỉ duy nhất trong phạm vi issuer; external identity key là (iss, sub).
6. Email, tên hiển thị và avatar không phải khóa định danh an toàn để tự động hợp nhất tài khoản.
7. Account linking cần phiên hiện tại hợp lệ, re-authentication/step-up và xác nhận rõ ràng.
8. Một external identity đã thuộc principal khác phải được xử lý qua recovery có xác minh, không tự chuyển link.
9. Pairwise subject có thể khác giữa các client/sector; không giả định subject giống nhau xuyên RP.
10. Tạo application session chỉ sau khi ID token và account mapping đã được xác minh.

Xác minh ID token và liên kết tài khoản là hai bước liên quan nhưng có quyết định bảo mật riêng. OIDC validation chứng minh issuer đã phát hành token cho đúng client và subject; account linking quyết định subject đó được gắn với principal nội bộ nào. Dùng (iss, sub) làm khóa, áp dụng xác thực lại và kiểm soát unique mapping giúp tránh nhầm danh tính và chiếm quyền tài khoản.
