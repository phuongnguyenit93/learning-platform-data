# Phân biệt client authentication với xác thực người dùng

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Xác thực client**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực; tìm hiểu authorization code, PKCE, scope, access token và ID token; xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Trong OAuth 2.0 và OpenID Connect (OIDC), cụm từ **xác thực** có thể nói đến hai việc hoàn toàn khác nhau:

- **Client authentication** chứng minh ứng dụng/client đang gọi một endpoint back-channel là client nào. Ví dụ, backend của một ứng dụng web dùng credential đã đăng ký để xác thực với Authorization Server tại Token Endpoint.
- **End-User authentication** xác minh người đang sử dụng ứng dụng là ai. Việc này thường diễn ra tại OpenID Provider (OP), bằng mật khẩu, passkey, MFA hoặc phương thức khác theo chính sách của OP.

Hai việc có thể xuất hiện trong cùng một luồng đăng nhập nhưng chúng xác minh hai principal khác nhau. Client authentication không chứng minh người dùng đã đăng nhập; người dùng đăng nhập thành công cũng không chứng minh ứng dụng đang gọi Token Endpoint là confidential client hợp lệ.

Sau bài học, người học có thể:

- Phân biệt principal của client với principal của End-User.
- Xác định client authentication diễn ra ở đâu và xác thực người dùng diễn ra ở đâu trong Authorization Code Flow.
- Phân biệt public client và confidential client, hiểu vì sao `client_id` không phải bí mật.
- Nhận diện các phương thức client authentication và chọn phương thức phù hợp với nền tảng.
- Giải thích vì sao PKCE không phải client authentication và ID Token không phải credential của client.
- Tránh đưa client secret vào SPA/mobile, bảo vệ private key và chống replay/downgrade.

## Hai principal khác nhau

OAuth/OIDC có thể xử lý ít nhất hai danh tính độc lập:

| Chủ thể | Câu hỏi cần trả lời | Ví dụ định danh/credential |
|---|---|---|
| OAuth client | Ứng dụng nào đang yêu cầu token hoặc gọi back-channel endpoint? | `client_id`, client secret, private key, client certificate. |
| End-User | Ai đang đăng nhập và cấp quyền cho ứng dụng? | Tài khoản người dùng, passkey, mật khẩu, MFA; OIDC định danh người dùng bằng `iss` và `sub`. |

`client_id` là định danh công khai để Authorization Server biết yêu cầu thuộc client registration nào. Nó không phải mật khẩu và không chứng minh bên gửi đang sở hữu một bí mật. Một client secret hoặc private key được bảo vệ mới có thể chứng minh quyền kiểm soát credential của confidential client.

End-User có thể đăng nhập thành công vào OP trong khi client vẫn bị từ chối tại Token Endpoint vì client authentication sai. Ngược lại, confidential client có thể xác thực thành công với Token Endpoint nhưng authorization request vẫn cần người dùng đăng nhập và cấp quyền nếu flow yêu cầu tương tác người dùng.

## Xác thực người dùng diễn ra tại OP

Trong OIDC, RP chuyển user agent đến Authorization Endpoint của OP. OP thực hiện xác thực người dùng theo chính sách của mình: kiểm tra phiên SSO, yêu cầu mật khẩu, passkey, MFA hoặc xác thực tăng cường. Sau khi hoàn tất, OP phát hành authorization response.

Khi RP nhận ID Token, RP xác minh chữ ký và các claim OIDC như `iss`, `aud`, `exp`, `iat`, `nonce` và các điều kiện khác trước khi tin danh tính. `sub` xác định End-User trong phạm vi issuer. ID Token là bằng chứng về kết quả xác thực người dùng dành cho RP; nó không phải client secret và không thay thế client authentication tại Token Endpoint.

OAuth 2.0 thuần không định nghĩa ID Token hoặc giao thức xác thực người dùng. Một access token chỉ thể hiện quyền được cấp cho client đối với resource server theo hợp đồng của token. Không được mặc định access token chứng minh người dùng đã đăng nhập hoặc chứa một danh tính người dùng.

## Client authentication diễn ra tại back-channel

Client authentication thường được thực hiện khi confidential client gọi Token Endpoint để đổi authorization code, dùng refresh token hoặc yêu cầu token theo grant phù hợp. Authorization Server kiểm tra credential với client registration và chỉ tiếp tục nếu phương thức xác thực đúng.

Một số endpoint back-channel khác, như introspection hoặc revocation endpoint, cũng có thể yêu cầu client authentication theo cấu hình và chuẩn áp dụng. Client phải dùng đúng phương thức được đăng ký cho endpoint đó.

Trong Authorization Code Flow, hai bước tách biệt như sau:

```mermaid
sequenceDiagram
    participant U as End-User
    participant B as Browser / User Agent
    participant RP as OAuth Client / RP
    participant OP as OP / Authorization Server
    U->>B: Bắt đầu đăng nhập
    B->>OP: Authorization request với client_id
    OP->>U: Xác thực người dùng và xử lý consent
    U->>OP: Hoàn tất xác thực
    OP-->>B: Redirect về RP với authorization code
    B->>RP: Gửi code và state đến callback
    RP->>OP: Token request với code + PKCE verifier
    Note over RP,OP: Confidential client còn xác thực client tại đây
    OP->>OP: Kiểm tra client credential, code, redirect URI và PKCE
    OP-->>RP: Access token và ID Token (nếu OIDC)
    RP->>RP: Xác minh ID Token và tạo phiên người dùng
```

Người dùng được OP xác thực ở phần tương tác. Client được Authorization Server xác thực ở phần back-channel nếu client là confidential và phương thức đã đăng ký yêu cầu điều đó.

## Public client và confidential client

OAuth phân biệt client theo khả năng giữ credential bí mật:

| Loại client | Đặc điểm | Ví dụ | Client authentication bằng secret? |
|---|---|---|---|
| Confidential client | Có môi trường được kiểm soát để giữ credential khỏi End-User và các bên không được phép | Backend web, dịch vụ chạy trong hạ tầng server được quản lý | Có thể và thường phải xác thực tại Token Endpoint theo registration. |
| Public client | Không thể giữ bí mật một cách đáng tin cậy vì mã và cấu hình nằm trên thiết bị/browser của người dùng | SPA chạy trong browser, ứng dụng mobile/desktop phân phối cho người dùng | Không thể dựa vào client secret tĩnh để xác thực. Dùng Authorization Code + PKCE và các biện pháp phù hợp khác. |

### Vì sao `client_id` không phải secret?

`client_id` được gửi trong authorization request và thường xuất hiện trong cấu hình client-side. Nó giúp OP tra registration, redirect URI và chính sách của client. Vì giá trị này được thiết kế để công khai, biết `client_id` không chứng minh người gửi là ứng dụng hợp lệ.

### Vì sao không nhúng client secret vào SPA hoặc mobile app?

Secret được đóng gói trong JavaScript, bundle, ứng dụng mobile hoặc desktop có thể bị trích xuất bằng cách xem mã, phân tích binary, debug runtime hoặc kiểm tra traffic trên thiết bị do người dùng kiểm soát. Obfuscation không biến một secret phân phối rộng thành bí mật.

Nếu một SPA hoặc mobile app gửi cùng một client secret cho mọi bản cài đặt, bất kỳ người nào lấy được secret đều có thể giả mạo client. Khi đó secret không còn chứng minh được danh tính client. Hãy đăng ký ứng dụng là public client và dùng Authorization Code Flow với PKCE; nếu cần giữ token/secret phía server, cân nhắc kiến trúc Backend for Frontend (BFF).

## Các phương thức client authentication

Phương thức được dùng phải khớp với client registration và khả năng của Authorization Server. Không tự chọn một phương thức khác chỉ vì phương thức đã đăng ký tạm thời thất bại.

### `client_secret_basic`

Client gửi client ID và client secret trong HTTP Basic Authorization header. Theo OAuth, hai giá trị được form-URL-encode rồi ghép theo định dạng Basic và Base64-encode.

```http
POST /token HTTP/1.1
Host: identity.example
Authorization: Basic <base64-encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=SplxlOBeZQQYbYS6WxSbIA&redirect_uri=https%3A%2F%2Fapp.example%2Fcallback&code_verifier=<verifier>
```

Base64 không phải mã hóa và không bảo vệ bí mật nếu traffic bị đọc. Client chỉ gửi credential qua TLS và không ghi header vào log.

### `client_secret_post`

Client gửi `client_id` và `client_secret` trong form body của token request. Phương thức này được định nghĩa nhưng thường không được khuyến nghị vì body có thể bị ghi lại bởi proxy, middleware hoặc application logging. Chỉ sử dụng khi Authorization Server yêu cầu/hỗ trợ và có kiểm soát log nghiêm ngặt; ưu tiên phương thức phù hợp hơn như Basic hoặc phương thức bất đối xứng.

### `client_secret_jwt`

Client tạo JWT client assertion và ký bằng client secret dùng chung. Token Endpoint xác minh chữ ký và các claim của assertion theo cấu hình. Assertion thường có:

- `iss` và `sub` nhận diện client theo yêu cầu của profile.
- `aud` xác định Authorization Server hoặc Token Endpoint nhận assertion.
- `exp` đặt thời hạn rất ngắn.
- `jti` là định danh duy nhất giúp phát hiện và từ chối assertion bị phát lại nếu server triển khai replay detection.

Secret dùng để ký vẫn phải được bảo vệ như credential có quyền xác thực client. Không dùng một JWT assertion dài hạn hoặc tái sử dụng tùy tiện.

### `private_key_jwt`

Client ký JWT client assertion bằng private key riêng. Authorization Server xác minh chữ ký bằng public key đã đăng ký hoặc được công bố theo cơ chế tin cậy. Phương thức này tránh phải chia sẻ một client secret giữa client và OP.

Client phải bảo vệ private key trong secret store, HSM hoặc cơ chế quản lý khóa phù hợp; giới hạn quyền sử dụng khóa; đặt `exp` ngắn; tạo `jti` duy nhất; kiểm tra đúng `aud`; và có quy trình xoay vòng/revoke key. Không đặt private key trong SPA hoặc mobile app phân phối cho người dùng.

Ví dụ payload client assertion minh họa:

```json
{
  "iss": "project-backend-client",
  "sub": "project-backend-client",
  "aud": "https://identity.example/token",
  "iat": 1893452700,
  "exp": 1893452760,
  "jti": "assertion-unique-7f91"
}
```

Đây chỉ là ví dụ. Giá trị `aud`, thuật toán ký, claim bắt buộc và cách đăng ký public key phải theo profile mà Authorization Server hỗ trợ.

### Mutual TLS (mTLS)

Với mTLS, client chứng minh quyền kiểm soát private key của chứng thư X.509 trong quá trình TLS handshake. Authorization Server ánh xạ chứng thư hoặc subject/key identity đã đăng ký đến client tương ứng.

mTLS có thể được dùng để xác thực confidential client và, theo RFC 8705, để ràng buộc access token với chứng thư client. Khi token được certificate-bound, resource server kiểm tra request dùng chứng thư phù hợp, giảm giá trị của token bị đánh cắp nếu kẻ tấn công không có private key tương ứng.

Triển khai mTLS cần quản lý vòng đời chứng thư, CA/trust store, thu hồi chứng thư, proxy termination và cách chuyển tiếp danh tính TLS một cách tin cậy. Không tin header về client certificate do proxy không được kiểm soát tự gửi.

### Không có client authentication cho public client

Public client không thể giữ secret tĩnh. Client vẫn gửi `client_id` để xác định registration, nhưng Authorization Server không xem `client_id` là bằng chứng xác thực. Với Authorization Code Flow, public client phải dùng PKCE để ràng buộc code với lần khởi tạo giao dịch và bảo vệ code khỏi bị đánh cắp hoặc chèn vào.

## PKCE không phải client authentication

Proof Key for Code Exchange (PKCE) tạo một `code_verifier` ngẫu nhiên ở client và gửi `code_challenge` tương ứng trong authorization request. Khi đổi code, client gửi verifier; Authorization Server kiểm tra verifier khớp challenge đã lưu.

PKCE chứng minh bên đổi authorization code nắm verifier gắn với giao dịch đã khởi tạo. Nó bảo vệ authorization code trước một số tấn công interception/injection. PKCE **không chứng minh** ứng dụng là confidential client và không thay thế client authentication khi registration yêu cầu confidential client xác thực.

| Cơ chế | Chứng minh điều gì? | Không chứng minh điều gì? |
|---|---|---|
| `client_secret_basic` | Bên gọi nắm client secret đã đăng ký | Không chứng minh End-User đã đăng nhập. |
| `private_key_jwt` | Bên gọi nắm private key tương ứng public key client đã đăng ký | Không chứng minh người dùng cụ thể đang điều khiển client. |
| mTLS client authentication | Bên gọi nắm private key của chứng thư client được tin cậy | Không chứng minh người dùng đã hoàn tất OIDC authentication. |
| PKCE | Bên đổi code nắm verifier gắn với authorization request | Không xác thực confidential client bằng secret/key đã đăng ký. |
| ID Token | OP đã phát hành kết quả xác thực End-User cho RP theo claim trong token | Không phải credential để client xác thực với Token Endpoint. |

Với public client, PKCE là biện pháp bảo vệ thiết yếu trong Authorization Code Flow. Với confidential client, client authentication và PKCE giải quyết các rủi ro khác nhau và có thể được dùng đồng thời.

## Client authentication trong các grant phổ biến

### Authorization Code Flow

OP xác thực End-User tại Authorization Endpoint. Khi client đổi code tại Token Endpoint:

- Confidential client xác thực bằng phương thức đã đăng ký, đồng thời gửi code, redirect URI và PKCE verifier nếu flow dùng PKCE.
- Public client gửi `client_id` cùng code và PKCE verifier; không gửi một secret giả định là bí mật.

Authorization Server phải kiểm tra code còn hiệu lực, chưa dùng, gắn với client/redirect URI đúng và PKCE verifier hợp lệ. Client authentication không thay thế các kiểm tra này.

### Client Credentials Grant

Client Credentials Grant dành cho client truy cập tài nguyên bằng quyền của chính client, không có End-User tham gia trong grant này. Confidential client xác thực với Token Endpoint, rồi nhận access token đại diện cho client/service theo scope và policy được cấp.

Trong luồng này, việc client authentication chính là bước xác minh principal của yêu cầu. Không được diễn giải access token Client Credentials như bằng chứng rằng một người dùng đã đăng nhập; thường không có ID Token vì không có OIDC End-User authentication trong grant.

### Refresh Token Grant

Khi confidential client gửi refresh token đến Token Endpoint, Authorization Server có thể yêu cầu client authentication theo registration. Refresh token xác định grant/authorization được làm mới; client authentication xác định client đang yêu cầu thao tác. Hai kiểm tra này độc lập.

Public client không thể dùng client secret tĩnh để xác thực. Authorization Server phải áp dụng chính sách refresh token phù hợp với public client, ví dụ refresh token rotation và phát hiện reuse khi được hỗ trợ. Không thêm secret vào ứng dụng client-side để né giới hạn này.

## Phân biệt credential và token

| Giá trị | Mục đích | Có phải client authentication không? |
|---|---|---|
| `client_id` | Định danh client registration | Không; đây là định danh công khai. |
| `client_secret` | Bí mật dùng chung để xác thực confidential client hoặc ký client assertion | Có, nếu dùng theo phương thức đã đăng ký. |
| Private key | Ký assertion hoặc chứng minh quyền kiểm soát chứng thư | Có, trong phương thức như `private_key_jwt` hoặc mTLS. |
| `code_verifier` | Hoàn tất PKCE cho authorization code | Không; nó chứng minh quyền sở hữu giao dịch PKCE. |
| Authorization code | Artifact ngắn hạn để đổi token | Không; code phải được kiểm tra cùng client, redirect URI và PKCE. |
| Access token | Cấp quyền truy cập resource | Không phải credential để xác thực client tại Token Endpoint. |
| ID Token | Mang kết quả xác thực End-User cho RP | Không; nó không phải client credential. |
| Refresh token | Yêu cầu cấp access token mới theo grant đã được cấp | Không tự xác thực client; có thể cần kết hợp client authentication. |

Không gửi client secret, private key hoặc refresh token vào URL, browser history, analytics hay log. Không chuyển token của người dùng thành credential xác thực client.

## Chọn phương thức theo nền tảng

| Nền tảng | Kiểu client thường gặp | Hướng triển khai |
|---|---|---|
| Web có backend | Confidential client | Giữ secret/private key ở server; dùng client authentication tại Token Endpoint; browser chỉ nhận cookie phiên hoặc dữ liệu cần thiết. |
| SPA chạy trong browser | Public client | Authorization Code + PKCE; không nhúng client secret; cân nhắc BFF để giữ token và credential ở backend. |
| Mobile native | Public client | Dùng system browser và Authorization Code + PKCE; không nhúng secret dùng chung trong binary. |
| Desktop app phân phối cho người dùng | Public client trong trường hợp không thể bảo vệ credential | Dùng Authorization Code + PKCE, callback đã đăng ký và lưu token trong secure storage của hệ điều hành. |
| Service-to-service | Confidential client/workload | Dùng `private_key_jwt`, mTLS hoặc phương thức được nền tảng hỗ trợ; quản lý khóa/chứng thư và quyền tối thiểu. |

Một backend không tự động là confidential chỉ vì nó chạy trên server. Cần đánh giá ai có thể truy cập môi trường, cách triển khai, quyền đọc secret, khả năng cô lập tenant và vận hành key. Ngược lại, một native app có secure enclave vẫn không nên phân phối một client secret tĩnh dùng chung cho tất cả bản cài đặt; khóa thiết bị riêng có thể hỗ trợ sender-constrained hoặc cơ chế đăng ký riêng, nhưng đó là mô hình credential khác.

## Bảo vệ credential và chống replay

Client authentication chỉ có giá trị nếu credential được bảo vệ và Authorization Server xác minh đúng ngữ cảnh.

- Lưu client secret/private key trong secret manager, HSM hoặc kho bí mật được kiểm soát; giới hạn quyền đọc và sử dụng.
- Không hard-code credential trong source code, container image công khai, CI log, mobile binary, JavaScript bundle hoặc file cấu hình client-side.
- Dùng TLS cho mọi kết nối back-channel; Basic chỉ Base64-encode, không thay thế TLS.
- Ưu tiên phương thức bất đối xứng khi phù hợp để tránh chia sẻ secret giữa nhiều hệ thống.
- Với JWT client assertion, kiểm tra chữ ký, issuer/client, audience, `exp`, `jti` và từ chối assertion đã dùng lại trong cửa sổ replay detection.
- Với mTLS, xác minh certificate chain/identity và quản lý thu hồi, rotation, proxy boundary.
- Xoay vòng secret/key/certificate theo quy trình; hỗ trợ chuyển tiếp an toàn và thu hồi credential bị lộ.
- Cấu hình một phương thức xác thực rõ ràng cho mỗi client/endpoint; không tự động fallback sang phương thức yếu hơn khi phương thức mạnh thất bại.
- Trả lỗi xác thực theo cách không tiết lộ secret, chữ ký hoặc chi tiết nội bộ; ghi audit event không chứa credential.

### Tránh client authentication downgrade

Giả sử client đã đăng ký `private_key_jwt`, nhưng một request bị lỗi chữ ký. Client không nên thử lại bằng cách gửi client secret trong body nếu đó không phải phương thức đã được phê duyệt. Authorization Server cũng không nên chấp nhận nhiều phương thức tùy tiện mà không ràng buộc với registration. Một lỗi cấu hình cần được xử lý như lỗi, không phải lý do hạ cấp cơ chế bảo vệ.

## Ví dụ tổng hợp

Một công ty có ứng dụng web quản lý nhân sự. Backend web là confidential client; giao diện browser là user agent. Người dùng đăng nhập bằng OP của công ty.

1. Browser mở authorization request với `client_id`, redirect URI, scope `openid profile`, state, nonce và PKCE challenge.
2. OP xác thực nhân viên bằng passkey/MFA theo policy và xử lý consent. Đây là End-User authentication.
3. OP redirect authorization code về callback của backend.
4. Backend gửi code, redirect URI và PKCE verifier đến Token Endpoint, đồng thời xác thực client bằng `private_key_jwt`.
5. Authorization Server xác minh client assertion, kiểm tra code, redirect URI và PKCE verifier. Nếu mọi điều kiện đạt, server trả access token và ID Token.
6. Backend xác minh ID Token (`iss`, `aud`, chữ ký, `exp`, `nonce` và claim cần thiết) để tạo phiên cho nhân viên. Client authentication thành công không thay thế bước xác minh ID Token.
7. Khi backend gọi API nhân sự, resource server xác minh access token và quyền/scope. API không dựa vào ID Token để cấp quyền truy cập.

Nếu cùng sản phẩm được triển khai dưới dạng SPA thuần, ứng dụng là public client: không có client secret đáng tin cậy. SPA vẫn dùng `client_id`, state, nonce và PKCE; OP xác thực người dùng; Token Endpoint không coi PKCE là bằng chứng client secret. Kiến trúc BFF có thể chuyển phần giữ credential/token sang backend confidential client.

## Nguyên tắc ghi nhớ

- Client authentication xác minh ứng dụng/client; End-User authentication xác minh người đang đăng nhập. Đây là hai principal khác nhau.
- OIDC xác thực người dùng tại OP và cung cấp ID Token cho RP; confidential client có thể xác thực riêng tại Token Endpoint.
- `client_id` là định danh công khai, không phải secret. SPA/mobile/desktop public client không thể giữ một client secret dùng chung an toàn.
- `client_secret_basic`, `client_secret_jwt`, `private_key_jwt` và mTLS là các phương thức cho confidential client theo registration; `client_secret_post` có rủi ro log và thường không được ưu tiên.
- PKCE ràng buộc authorization code với verifier của transaction; nó không thay thế client authentication.
- ID Token xác nhận kết quả xác thực End-User; access token cấp quyền đến resource; refresh token yêu cầu làm mới grant. Không dùng chúng thay client credential.
- Client Credentials Grant xác thực principal là client/service, không phải người dùng.
- Bảo vệ secret/private key/certificate, kiểm tra assertion replay, dùng TLS và không tự hạ cấp phương thức xác thực.
