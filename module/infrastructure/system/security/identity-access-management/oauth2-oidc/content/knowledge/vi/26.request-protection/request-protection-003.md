# JWT-Secured Authorization Response Mode

Trong OAuth 2.0 Authorization Code Flow, authorization server (AS) thường trả authorization response qua trình duyệt về redirect URI của client. Response có thể chứa authorization code hoặc thông tin lỗi, cùng `state` nếu client đã gửi tham số này. Vì response đi qua user-agent, nó có thể chịu tác động của việc chèn tham số, sửa đổi dữ liệu, nhầm issuer hoặc phát lại response nếu client và AS không kiểm tra đầy đủ.

**JWT-Secured Authorization Response Mode (JARM)** bảo vệ authorization response bằng cách đóng gói response thành JWT do AS phát hành và ký. Theo cấu hình, AS có thể mã hóa JWT cho client để bảo vệ tính bí mật của nội dung. Client nhận tham số `response`, xác minh JWT theo metadata và khóa của đúng AS, kiểm tra các claim cùng `state`, rồi mới xử lý authorization code hoặc lỗi.

JARM bổ sung tính toàn vẹn và nguồn gốc xác thực cho authorization response. Nó không thay thế PKCE, redirect URI validation, client authentication tại token endpoint, OIDC nonce hoặc authorization policy. Các cơ chế này giải quyết những rủi ro khác nhau và cần được kết hợp đúng cách trong ứng dụng web, mobile và dịch vụ.

## 1. Vấn đề của authorization response truyền thống

Trong flow thông thường, AS có thể redirect trình duyệt về client với các tham số riêng lẻ:

```http
HTTP/1.1 302 Found
Location: https://app.example.com/callback?code=SplxlOBeZQQYbYS6WxSbIA&state=af0ifjsldkj
```

Client phải xử lý các tham số đến từ front-channel. Nếu kiểm tra không chặt, hệ thống có thể gặp:

- **Parameter injection/tampering:** tham số `code`, `state`, `error` hoặc issuer bị chèn, sửa hoặc trộn giữa các response.
- **Authorization response mix-up:** client nhầm response của một AS với response của issuer khác, đặc biệt khi hỗ trợ nhiều issuer.
- **Response replay:** một response cũ được gửi lại trong ngữ cảnh không phù hợp.
- **Lỗi xử lý không nhất quán:** success response và error response được xử lý qua các đường code khác nhau, dẫn đến bỏ sót kiểm tra.
- **Rò rỉ dữ liệu front-channel:** các tham số có thể xuất hiện trong URL, browser history, referrer hoặc log nếu cấu hình không cẩn thận.

`state`, PKCE, redirect URI chính xác và kiểm tra issuer đã giảm nhiều rủi ro. JARM bổ sung một lớp bảo vệ ở cấp response: thay vì tin từng tham số rời, client xác minh một JWT được AS ký và chứa nội dung response.

## 2. JARM là gì?

JARM là một response mode cho OAuth 2.0, trong đó AS trả authorization response dưới dạng JWT. JWT có thể được ký bằng JSON Web Signature (JWS); một số profile còn cho phép mã hóa bằng JSON Web Encryption (JWE) theo thuật toán đã đăng ký và thỏa thuận.

Thay vì nhận trực tiếp `code`, `state` hoặc `error` dưới dạng các tham số rời, client nhận một tham số `response` chứa JWT:

```http
HTTP/1.1 302 Found
Location: https://app.example.com/callback?response=<signed-jwt-authorization-response>
```

Client phải xác minh response JWT trước khi sử dụng các claim bên trong. Một JWT chỉ parse được hoặc có cấu trúc đúng chưa đủ để tin cậy; chữ ký, issuer, audience, thời hạn và các ràng buộc của giao dịch đều phải được kiểm tra.

JARM có thể bảo vệ cả authorization success response lẫn error response. Nhờ đó, client có thể áp dụng cùng một quy trình xác minh tính toàn vẹn trước khi quyết định đổi code hoặc hiển thị lỗi.

## 3. JARM response chứa những gì?

Authorization response JWT thường mang các claim xác định nguồn phát hành, client nhận response, thời hạn và nội dung OAuth response.

| Claim | Vai trò | Kiểm tra tại client |
| --- | --- | --- |
| `iss` | Issuer đã phát hành response JWT. | Phải khớp chính xác AS/OP đang được dùng trong giao dịch. |
| `aud` | Client hoặc đối tượng nhận response. | Phải bao gồm `client_id` của client hiện tại theo profile đã đăng ký. |
| `exp` | Thời điểm response JWT hết hạn. | Từ chối response đã hết hạn; áp dụng clock skew nhỏ, có giới hạn. |
| `iat` | Thời điểm response JWT được phát hành. | Kiểm tra thời điểm hợp lý và response không quá cũ. |
| `jti` | Định danh duy nhất của JWT. | Có thể lưu trong replay cache để từ chối response đã xử lý. |
| `state` | Giá trị correlation do client gửi trong authorization request. | So khớp chính xác với state đang chờ và tiêu thụ một lần. |
| `code` | Authorization code trong success response. | Chỉ đổi code sau khi toàn bộ JARM validation thành công. |
| `error` | Mã lỗi trong error response. | Xử lý như lỗi chỉ sau khi response JWT được xác minh. |
| `error_description`, `error_uri` | Thông tin bổ sung về lỗi nếu có. | Xem là dữ liệu không tin cậy để hiển thị; không render HTML tùy ý hoặc tự mở URL. |

Response success thường có `code`; response error thường có `error`. Client không nên chấp nhận một JWT chứa đồng thời các trường success và error theo cách mơ hồ. Cấu trúc hợp lệ cần tuân theo JARM profile mà AS và client đã thỏa thuận.

Ví dụ payload minh họa:

```json
{
  "iss": "https://identity.example.com",
  "aud": "web-client-42",
  "iat": 1796382000,
  "exp": 1796382060,
  "jti": "response-unique-91c2",
  "state": "random-state-from-client",
  "code": "authorization-code-value"
}
```

Các giá trị trên chỉ là dữ liệu ví dụ. Authorization code vẫn là credential tạm thời và cần được bảo vệ như trong flow Authorization Code thông thường.

## 4. Ký và mã hóa authorization response

### Ký bằng JWS

Chữ ký JWS giúp client xác minh response JWT được phát hành bởi bên sở hữu khóa ký tương ứng và nội dung không bị sửa đổi sau khi ký. Client lấy public key từ JWKS của issuer tin cậy, chọn khóa theo `kid` và xác minh chữ ký với thuật toán đã được cho phép.

Chữ ký cung cấp:

- **Integrity:** phát hiện nội dung response bị thay đổi.
- **Authenticity:** xác minh response được ký bởi AS sở hữu private key tin cậy.
- **Issuer binding:** kết hợp `iss` và `aud` để ràng buộc response với đúng AS và client.

Chữ ký không che giấu nội dung JWT. Nếu response được gửi trong query string, người có thể quan sát URL vẫn có thể nhìn thấy compact JWS. Vì vậy, cần bảo vệ URL, log, browser history và referrer theo đúng response mode.

### Mã hóa bằng JWE

Nếu cấu hình hỗ trợ, AS có thể mã hóa response cho client bằng public key đã đăng ký của client. Client dùng private key tương ứng để giải mã. Mã hóa bảo vệ tính bí mật của nội dung response trên front-channel; nó không thay thế chữ ký xác thực nguồn gốc.

Khi dùng nested JWT, profile và cấu hình cần quy định rõ thứ tự ký/mã hóa, thuật toán JWE/JWS, khóa và cách xác minh. Client phải tuân thủ đúng cấu hình đã đăng ký, không tự thử nhiều thuật toán tùy ý cho đến khi một thuật toán thành công.

### Quy tắc chọn thuật toán

- Chỉ chấp nhận thuật toán ký đã cấu hình và được metadata/registration cho phép.
- Từ chối `alg: none` và các thuật toán ngoài allowlist.
- Không nhầm khóa ký của OP với khóa mã hóa public của client.
- Không tin `jku`, `x5u` hoặc URL khóa do JWT chưa xác minh cung cấp; chỉ lấy khóa từ metadata/JWKS đã gắn với issuer tin cậy.
- Kiểm tra `kid`, `kty`, `use`, `key_ops` và thuật toán có phù hợp với mục đích hay không.
- Có quy trình xoay khóa và cập nhật JWKS để client nhận khóa mới mà không chấp nhận nguồn khóa tùy ý.

## 5. Response mode của JARM

JARM dùng `response_mode` để xác định cách JWT response được chuyển về client. Các biến thể thường gặp dùng hậu tố `.jwt`:

| Response mode | Cách chuyển response | Lưu ý |
| --- | --- | --- |
| `query.jwt` | JWT nằm trong query parameter `response` của redirect URI. | URL có thể xuất hiện trong browser history và log; cần tránh log query và kiểm soát referrer. |
| `fragment.jwt` | JWT nằm trong fragment của URL. | Fragment không được gửi trong HTTP request tới server callback; ứng dụng browser phải xử lý cẩn thận ở client side. |
| `form_post.jwt` | Browser gửi form POST tới redirect URI, body chứa `response`. | Giảm việc đưa response vào URL; cần xử lý POST callback và cookie/CSRF theo kiến trúc. |
| `jwt` | Response mode JWT tổng quát nếu AS/profile hỗ trợ. | Cách vận chuyển cụ thể phải theo metadata và thỏa thuận của AS. |

Không phải mọi AS đều hỗ trợ mọi response mode. Client cần kiểm tra khả năng hỗ trợ trong tài liệu/metadata và đăng ký đúng cấu hình. Không tự gửi một response mode chỉ vì tên có vẻ hợp lý.

Response mode không thay đổi mục đích của authorization code flow. Client vẫn phải nhận response, xác minh JARM và đổi code tại token endpoint. Chọn `form_post.jwt` có thể giảm dữ liệu nhạy cảm xuất hiện trong URL, nhưng không loại bỏ nhu cầu bảo vệ body, log, browser và callback endpoint.

## 6. Luồng Authorization Code kết hợp JARM và PKCE

JARM thường được kết hợp với Authorization Code Flow và PKCE. Client tạo các giá trị riêng cho mỗi giao dịch:

- `state`: liên kết response với authorization request và hỗ trợ chống CSRF.
- `nonce`: ràng buộc ID Token với OIDC authentication request nếu có yêu cầu OIDC.
- `code_verifier`: bí mật tạm thời dùng trong PKCE.
- `code_challenge`: giá trị dẫn xuất từ verifier, thường dùng `S256`.

Luồng khái quát:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as OAuth/OIDC Client
    participant AS as Authorization Server
    U->>C: Bắt đầu đăng nhập/ủy quyền
    C->>C: Tạo state, nonce và PKCE verifier/challenge
    C->>AS: Authorization request + response_mode=...jwt + challenge
    AS->>U: Xác thực và consent theo policy
    U->>AS: Hoàn tất xác thực/ủy quyền
    AS->>AS: Tạo authorization response JWT và ký
    AS-->>C: Redirect với response=<JARM JWT>
    C->>C: Xác minh JWS/JWE, iss, aud, exp, iat, jti, state
    C->>AS: Token request + code + code_verifier
    AS->>AS: Kiểm tra code, client, redirect_uri và PKCE
    AS-->>C: Token response
    C->>C: Xác minh ID Token nếu dùng OIDC
```

Các bước ở client:

1. Tạo state ngẫu nhiên, nonce nếu dùng OIDC và PKCE verifier có entropy đủ mạnh.
2. Lưu giao dịch chờ theo browser/session hoặc transaction handle an toàn.
3. Gửi authorization request với `response_mode` JARM đã đăng ký.
4. Nhận `response` JWT qua callback theo mode đã chọn.
5. Nếu response được mã hóa, giải mã bằng private key client theo cấu hình; sau đó xác minh chữ ký theo profile.
6. Kiểm tra issuer, audience, thời gian, `jti`, state và cấu trúc success/error.
7. Nếu có `code`, đổi code tại token endpoint cùng `code_verifier` và redirect URI đúng.
8. Nếu dùng OIDC, xác minh ID Token riêng, bao gồm chữ ký, issuer, audience, thời hạn và nonce.

Nếu bất kỳ bước JARM validation nào thất bại, client phải dừng giao dịch và không gửi code đến token endpoint.

## 7. JARM không thay thế `state`, PKCE hoặc `nonce`

JARM bảo vệ tính toàn vẹn của authorization response, nhưng mỗi cơ chế vẫn có nhiệm vụ riêng:

| Cơ chế | Bảo vệ chính | Không thay thế |
| --- | --- | --- |
| JARM | Tính toàn vẹn, nguồn phát hành và ràng buộc audience của authorization response. | PKCE, xác minh redirect URI, client authentication, kiểm tra OIDC ID Token. |
| `state` | Liên kết response với request do client khởi tạo và giảm CSRF/mix-up theo thiết kế. | Chữ ký JARM hoặc PKCE. |
| PKCE | Ràng buộc authorization code với client giữ `code_verifier`, giảm nguy cơ code interception. | Xác minh issuer/audience của response. |
| OIDC `nonce` | Ràng buộc ID Token với authentication request và chống replay/mix-up ID Token theo flow. | State hoặc PKCE. |
| Redirect URI validation | Đảm bảo AS chỉ trả response về endpoint đã đăng ký. | JARM signature hoặc token validation. |

Ngay cả khi JARM đã ký `state` bên trong JWT, client vẫn phải so khớp giá trị đó với state đang chờ trong giao dịch cục bộ. Nếu không, response hợp lệ về mặt chữ ký có thể bị gắn vào nhầm browser transaction.

Tương tự, `nonce` thường nằm trong ID Token của OIDC chứ không thay thế state trong authorization response. Client phải xác minh nonce trong ID Token sau khi đổi code.

## 8. Xác minh JARM response theo thứ tự

Một quy trình xác minh có thể triển khai theo thứ tự sau:

1. **Chọn issuer dự kiến:** xác định AS từ transaction đã lưu, không lấy issuer từ response chưa xác minh làm nguồn tin cậy duy nhất.
2. **Chọn metadata và JWKS:** dùng metadata/JWKS đã gắn với issuer đó; không tải khóa từ URL tùy ý trong JWT.
3. **Kiểm tra định dạng:** response phải đúng loại JWT/JWE và cấu trúc được profile hỗ trợ.
4. **Giải mã JWE nếu có:** chỉ dùng private key và thuật toán đã đăng ký; xác minh cấu trúc nested JWT theo profile.
5. **Xác minh chữ ký:** kiểm tra JWS với allowlist thuật toán và public key phù hợp.
6. **Kiểm tra `iss`:** issuer khớp chính xác issuer của transaction.
7. **Kiểm tra `aud`:** audience chứa client ID của ứng dụng hiện tại.
8. **Kiểm tra thời gian:** `exp` còn hiệu lực; `iat` không nằm trong tương lai bất hợp lý và response không quá cũ.
9. **Chống replay:** kiểm tra `jti` chưa được xử lý; ghi nhận định danh sau khi response hợp lệ và transaction được tiêu thụ.
10. **Kiểm tra `state`:** giá trị phải khớp transaction đang chờ, chưa hết hạn và chưa được sử dụng.
11. **Kiểm tra nội dung:** success response có code hợp lệ; error response có error hợp lệ; từ chối cấu trúc mơ hồ.
12. **Tiếp tục flow:** chỉ sau khi tất cả kiểm tra đạt mới đổi code hoặc hiển thị lỗi.

`jti` cache cần được giới hạn theo issuer/client và thời hạn phù hợp. Nếu chỉ lưu `jti` toàn cục mà không gắn issuer, có thể gây xung đột giữa các AS; nếu không lưu hoặc không có cơ chế transaction một lần, response bị replay có thể được xử lý lại.

## 9. Xử lý error response

JARM cũng có thể đóng gói lỗi như `access_denied`, `login_required` hoặc `temporarily_unavailable` trong JWT. Client chỉ nên hiển thị hoặc xử lý lỗi sau khi xác minh response JWT.

Ví dụ payload lỗi:

```json
{
  "iss": "https://identity.example.com",
  "aud": "web-client-42",
  "iat": 1796382000,
  "exp": 1796382060,
  "jti": "error-response-7c2a",
  "state": "random-state-from-client",
  "error": "access_denied",
  "error_description": "The user did not approve the request"
}
```

Client cần:

- Xác minh chữ ký, issuer, audience, thời hạn, jti và state giống success response.
- Không xử lý một tham số `error` bên ngoài JWT nếu profile yêu cầu response được bảo vệ bằng JARM.
- Không coi `error_description` là HTML an toàn; escape trước khi hiển thị.
- Không tự mở `error_uri` nếu chưa có chính sách domain và điều hướng an toàn.
- Xóa transaction và các giá trị PKCE/nonce/state sau khi xử lý kết thúc.

Response lỗi không hợp lệ về chữ ký hoặc state phải được coi là response không tin cậy, không phải lỗi đăng nhập hợp lệ.

## 10. Bảo vệ callback và tránh trộn response

JARM response vẫn đi qua browser hoặc user-agent. Callback endpoint cần được cấu hình chặt:

- Chỉ chấp nhận response mode và HTTP method đã đăng ký.
- Với `form_post.jwt`, kiểm tra content type, kích thước body và chính sách cookie/CSRF phù hợp.
- Với query mode, tránh ghi query string vào access log, proxy log hoặc analytics.
- Không chấp nhận đồng thời JARM `response` và các tham số rời `code`, `error`, `state` nếu profile yêu cầu chỉ xử lý response JWT; từ chối request mơ hồ.
- Gắn transaction với đúng browser/session hoặc correlation handle.
- Xóa transaction sau khi xử lý; không cho callback được dùng lại.
- Kiểm soát redirect sau callback và không chuyển tiếp query/body chứa response sang trang khác.

Với client hỗ trợ nhiều issuer, mỗi transaction phải lưu issuer dự kiến và client configuration tương ứng. JARM `iss` phải khớp issuer của transaction đó. Không chọn issuer chỉ bằng cách đọc `iss` trong JWT chưa xác minh rồi tải khóa từ một địa chỉ tùy ý.

## 11. JARM và authorization response mix-up

Trong ứng dụng hỗ trợ nhiều AS, response của AS A có thể bị trộn vào giao dịch đang chờ của AS B nếu client không ràng buộc transaction với issuer. JARM giúp response mang chữ ký và `iss`, `aud`, nhờ đó client có thể xác minh nguồn và người nhận.

Client vẫn cần:

- Lưu issuer dự kiến, authorization endpoint và cấu hình khóa cùng transaction.
- Xác minh chữ ký bằng khóa của issuer dự kiến.
- So khớp `iss` trong JWT với issuer đã lưu.
- So khớp `aud` với đúng client ID.
- Kiểm tra state và PKCE verifier thuộc cùng transaction.
- Không đổi code tại token endpoint của issuer khác với issuer đã khởi tạo authorization request.

JARM không cứu được client nếu client chọn nhầm issuer/JWKS ngay từ đầu hoặc bỏ qua kiểm tra issuer sau khi xác minh chữ ký. Ranh giới tin cậy bắt đầu từ cấu hình issuer và metadata được quản trị.

## 12. JARM và các cơ chế bảo vệ OAuth/OIDC khác

JARM thường được dùng trong kiến trúc có yêu cầu bảo vệ authorization response mạnh, ví dụ hệ thống tài chính hoặc OpenID Connect profile nâng cao. Nó phối hợp với nhiều cơ chế khác:

| Cơ chế | Phần của flow được bảo vệ |
| --- | --- |
| PAR (Pushed Authorization Requests) | Gửi authorization parameters trực tiếp từ client tới AS qua back-channel, giảm dữ liệu nhạy cảm trong browser request và ràng buộc request. |
| JAR (JWT-Secured Authorization Request) | Đóng gói authorization request thành JWT được ký và/hoặc mã hóa. |
| JARM | Đóng gói authorization response thành JWT được ký và có thể mã hóa. |
| PKCE | Ràng buộc authorization code với client giữ verifier. |
| mTLS/DPoP | Ràng buộc token với client/key để giảm replay bearer token. |
| OIDC nonce | Ràng buộc ID Token với authentication request. |

JAR bảo vệ chiều request từ client đến AS; JARM bảo vệ chiều response từ AS về client. PAR là cách gửi request qua kênh trực tiếp. Các cơ chế này có thể được dùng cùng nhau trong profile hỗ trợ, nhưng không nên giả định một cơ chế tự động bật hoặc thay thế cơ chế còn lại.

## 13. Vận hành khóa và metadata

JARM phụ thuộc vào khả năng client và AS quản lý khóa, thuật toán và metadata nhất quán.

AS thường công bố các khả năng liên quan đến authorization response signing/encryption trong metadata hoặc tài liệu cấu hình. Client đăng ký thuật toán và khóa mã hóa theo cơ chế mà AS hỗ trợ. Tên metadata/client registration cụ thể phải được lấy từ profile JARM và nhà cung cấp đang triển khai; không tự đoán field hoặc ép một thuật toán chưa được hai bên hỗ trợ.

Thực hành quản lý khóa:

- Giữ private signing key của AS trong KMS/HSM hoặc hệ thống bảo vệ tương đương.
- Client chỉ dùng public key từ JWKS tin cậy của đúng issuer để xác minh chữ ký.
- Nếu AS mã hóa response cho client, client bảo vệ private decryption key trong kho an toàn.
- Dùng `kid` để lựa chọn khóa và có kế hoạch rotation với giai đoạn overlap.
- Không để một response được xác minh bằng khóa của issuer khác.
- Khi khóa bị compromise, cập nhật trust/JWKS, thu hồi cấu hình liên quan và đánh giá các response còn trong thời hạn.
- Giám sát lỗi chữ ký, `kid` không tìm thấy, response hết hạn và mismatch issuer/audience.

Không tắt xác minh chữ ký chỉ để khắc phục lỗi JWKS tạm thời. Khi không thể xác minh response, giao dịch phải thất bại an toàn và có thể được khởi tạo lại sau khi hệ thống phục hồi.

## 14. Bảo vệ dữ liệu response trên front-channel

JARM bảo vệ tính toàn vẹn và có thể bảo vệ tính bí mật nếu dùng JWE, nhưng cách vận chuyển response vẫn cần được thiết kế an toàn.

- Dùng HTTPS cho redirect URI và endpoint liên quan.
- Không ghi `response` JWT, authorization code hoặc ID Token vào log, trace, analytics và crash report.
- Cấu hình `Referrer-Policy` phù hợp trên callback và trang chứa dữ liệu nhạy cảm.
- Tránh tải tài nguyên bên thứ ba trước khi xử lý và loại bỏ response khỏi URL/navigation history theo khả năng ứng dụng.
- Ưu tiên response mode phù hợp với threat model; `form_post.jwt` có thể tránh đưa response vào query string.
- Nếu dùng JWE, vẫn phải xác minh chữ ký theo profile; mã hóa đơn thuần không chứng minh nguồn phát hành.
- Giới hạn thời gian response JWT và authorization code.

Không coi JARM là cơ chế chống mọi dạng rò rỉ. Nếu query URL bị ghi vào log, chữ ký không làm cho nội dung JWS trở nên bí mật. Nếu response được mã hóa JWE, metadata và timing vẫn có thể lộ một số thông tin về giao dịch.

## 15. Ví dụ: ứng dụng web dùng JARM

Một ứng dụng web `web-client-42` dùng OIDC Authorization Code Flow với AS `https://identity.example.com` và yêu cầu JARM.

1. Client tạo `state`, `nonce`, PKCE verifier và challenge.
2. Client gửi authorization request với `response_type=code`, `scope=openid profile`, `code_challenge` và response mode JARM đã đăng ký.
3. OP xác thực người dùng và xử lý consent.
4. OP tạo JWT response có `iss`, `aud`, `iat`, `exp`, `jti`, `state` và `code`, rồi ký bằng private key của OP.
5. OP redirect trình duyệt về callback với `response=<JWT>`.
6. Client dùng metadata/JWKS tin cậy của issuer đã lưu trong transaction để xác minh chữ ký và claim.
7. Client so khớp state, kiểm tra jti chưa dùng và xác nhận response có code hợp lệ.
8. Client gửi code cùng PKCE verifier đến token endpoint đúng issuer.
9. OP xác minh code, redirect URI, client và PKCE rồi trả token response.
10. Client xác minh ID Token, bao gồm nonce, rồi tạo session ứng dụng.

Nếu attacker thay code hoặc state trong response JWT, chữ ký không còn hợp lệ. Nếu attacker phát lại JWT đã dùng, client từ chối theo transaction/state đã tiêu thụ và replay cache `jti`. Nếu response có chữ ký hợp lệ nhưng `aud` là client khác, client hiện tại cũng phải từ chối.

## 16. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ decode JWT, không verify chữ ký | Kẻ tấn công có thể tự tạo response. | Xác minh JWS/JWE theo metadata và key tin cậy. |
| Không kiểm tra `iss` | Response từ AS khác có thể bị chấp nhận. | Ràng buộc issuer với transaction và xác minh chính xác. |
| Không kiểm tra `aud` | Response dành cho client khác có thể bị dùng. | So khớp client ID hiện tại. |
| Bỏ qua `exp`/`iat` | Response cũ hoặc phát lại có thể được xử lý. | Kiểm tra thời gian và giới hạn tuổi response. |
| Không so khớp state | Response có thể bị gắn vào giao dịch/browser khác. | So khớp state ngẫu nhiên, một lần. |
| Nghĩ JARM thay PKCE | Authorization code bị đánh cắp vẫn có thể bị khai thác trong một số tình huống. | Tiếp tục dùng PKCE `S256`. |
| Dùng ID Token thay JARM response | Nhầm mục đích và audience của hai JWT. | Xử lý JARM response và ID Token theo hai profile riêng. |
| Tin URL khóa từ JWT chưa xác minh | Có thể tải khóa attacker kiểm soát. | Chỉ dùng JWKS gắn với issuer đã cấu hình. |
| Chấp nhận cả `response` lẫn tham số rời | Có thể tạo ambiguity và parameter injection. | Chỉ chấp nhận định dạng response mode đã đăng ký. |
| Log response JWT hoặc code | Credential và dữ liệu phiên có thể bị lộ. | Redact query/body/header và không log token. |
| Khi JWKS lỗi thì bỏ qua chữ ký | Tạo đường fail-open. | Từ chối giao dịch và phục hồi trust/key distribution. |

## 17. Checklist triển khai JARM

- [ ] Xác nhận AS hỗ trợ JARM và response mode được chọn.
- [ ] Đăng ký thuật toán ký và mã hóa theo profile AS hỗ trợ.
- [ ] Lấy metadata/JWKS từ issuer tin cậy và xác minh issuer metadata.
- [ ] Chỉ chấp nhận `response` JWT theo mode đã đăng ký.
- [ ] Giải mã JWE nếu có và xác minh chữ ký theo cấu hình đã thỏa thuận.
- [ ] Allowlist thuật toán; từ chối `none` và algorithm ngoài policy.
- [ ] Kiểm tra `iss`, `aud`, `exp`, `iat`, `jti` và cấu trúc success/error.
- [ ] So khớp `state` với transaction đang chờ và tiêu thụ một lần.
- [ ] Chống replay response bằng transaction lifecycle và `jti` tracking.
- [ ] Chỉ đổi authorization code sau khi JARM validation thành công.
- [ ] Tiếp tục dùng PKCE và xác minh redirect URI tại token exchange.
- [ ] Với OIDC, xác minh ID Token và nonce riêng sau token exchange.
- [ ] Không trộn JARM response với tham số authorization response rời.
- [ ] Không log JWT response, code, token hoặc URL chứa dữ liệu nhạy cảm.
- [ ] Có quy trình JWKS rotation, key compromise và fail-closed khi không xác minh được.
- [ ] Kiểm thử response sai chữ ký, sai issuer/audience, hết hạn, replay, state mismatch và error response.

JARM bảo vệ authorization response bằng JWT do AS ký và có thể mã hóa cho client. Cơ chế này giúp client xác minh nguồn phát hành, tính toàn vẹn, audience và thời hạn của response trước khi dùng authorization code hoặc xử lý lỗi. Khi kết hợp JARM với state, PKCE, redirect URI validation và OIDC nonce, ứng dụng có thể giảm nguy cơ response injection, mix-up và replay trong luồng OAuth/OIDC.
