# Kiểm tra issuer, audience, thời hạn và kiểu token

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực; tìm hiểu authorization code, PKCE, scope, access token, ID token; xác minh token; quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này tập trung vào cách kiểm tra một JWT trước khi tin các claim bên trong. Một JWT có chữ ký hợp lệ vẫn có thể không phù hợp với API đang nhận nó: token có thể do issuer khác phát hành, dành cho audience khác, đã hết hạn hoặc thuộc loại token không được phép dùng ở vị trí đó.

Người xác minh phải biết trước mình đang chờ loại token nào và tin cậy issuer nào. Sau đó mới kiểm tra chữ ký bằng khóa công khai lấy từ nguồn tin cậy, kiểm tra issuer, audience, thời hạn và các ràng buộc riêng của loại token. Không có một hàm “JWT hợp lệ” dùng chung cho mọi mục đích.

Sau bài học, người học có thể:

- Giải thích issuer và audience ràng buộc token với nguồn phát hành và bên nhận như thế nào.
- Xác định các claim thời gian `exp`, `nbf`, `iat` và cách xử lý clock skew.
- Phân biệt access token, ID token, client assertion, refresh token và các JWT proof khác.
- Thiết kế validator riêng cho resource server và OIDC client.
- Sử dụng JWKS, `kid`, thuật toán cho phép và quy trình xoay vòng khóa an toàn.
- Nhận diện token substitution, token confusion, issuer mix-up và các lỗi xác minh thường gặp.
- Xây dựng bộ kiểm thử cho token hợp lệ, token sai ngữ cảnh và token bị sửa đổi.

Phạm vi là giao thức và kiến trúc bảo mật tổng quát, áp dụng cho web app, SPA, BFF, mobile/native và dịch vụ. Không sử dụng hướng dẫn riêng cho Java, Spring hoặc Spring Security.

## 2. JWT là gì và chữ ký chứng minh điều gì?

JWT (JSON Web Token) là định dạng biểu diễn một tập claim. JWT có thể được ký bằng JWS hoặc mã hóa bằng JWE. Trong OAuth 2.0/OIDC, JWT ký số thường được dùng cho ID token, JWT access token hoặc client assertion.

Một JWS compact thường có ba phần:

    BASE64URL(header).BASE64URL(payload).BASE64URL(signature)

Header mô tả thuật toán và thông tin khóa; payload chứa claims; signature bảo vệ tính toàn vẹn và xác thực nguồn phát hành theo khóa đã tin cậy.

**Base64url không phải mã hóa bí mật.** Người nhận có thể giải mã header và payload mà không cần khóa. Không đưa mật khẩu, secret, dữ liệu cá nhân không cần thiết hoặc thông tin nhạy cảm vào JWT chỉ vì payload được mã hóa dạng Base64url.

Chữ ký hợp lệ chỉ cho biết nội dung token không bị thay đổi kể từ khi được ký bởi bên giữ private key tương ứng. Nó không tự chứng minh:

- Token được phát hành bởi issuer mà ứng dụng đang tin cậy.
- Token dành cho API/client hiện tại.
- Token còn trong thời hạn.
- Token là đúng loại credential cho endpoint.
- Chủ thể có quyền thực hiện thao tác nghiệp vụ cụ thể.

Vì vậy, xác minh JWT luôn gồm nhiều bước. Xác minh chữ ký là một bước quan trọng, nhưng chưa đủ.

## 3. Bắt đầu từ trust configuration

Trước khi nhận token, ứng dụng cần cấu hình rõ:

- Issuer hoặc tập issuer được phép.
- Client ID hoặc resource identifier/audience mong đợi.
- JWKS URI hoặc public key được đăng ký qua kênh tin cậy.
- Danh sách thuật toán chữ ký được cho phép.
- Loại token và profile dự kiến tại endpoint.
- Các claim bắt buộc theo profile, chẳng hạn `iss`, `sub`, `aud`, `exp`, `iat`.
- Chính sách clock skew và giới hạn tuổi token.

Không để token tự chọn bên mà ứng dụng sẽ tin. Ví dụ, không đọc `iss` từ một JWT chưa xác minh rồi tự động tải discovery document của issuer đó. Cách này có thể biến một token do attacker tạo thành đầu vào điều khiển trust configuration.

Với OIDC Discovery, issuer và `jwks_uri` phải đến từ metadata của issuer đã được cấu hình hoặc được tin cậy qua quy trình onboarding. Giá trị `issuer` trong metadata phải khớp chính xác với issuer mong đợi và claim `iss` trong token.

Nếu ứng dụng hỗ trợ nhiều issuer, cần một registry ánh xạ rõ issuer được phép tới client, endpoint, key set và policy tương ứng. Không dùng một cấu hình “tin mọi issuer” cho toàn bộ tenant hoặc API.

## 4. Kiểm tra issuer (iss)

`iss` xác định bên phát hành token. Resource server hoặc OIDC client phải kiểm tra claim này khớp với issuer được cấu hình cho giao dịch hoặc API hiện tại.

Ví dụ:

    Expected issuer:
      https://login.example.com

    Token claim:
      "iss": "https://login.example.com"

Nếu token có issuer khác, phải từ chối ngay cả khi chữ ký có thể được xác minh bằng một public key mà ứng dụng tình cờ biết.

### 4.1. So khớp chính xác

Không tùy tiện:

- Bỏ dấu / cuối URL.
- Thay HTTP bằng HTTPS hoặc ngược lại.
- Chuyển chữ hoa/thường trong path.
- Chuẩn hóa URL theo quy tắc tự đặt.
- Chấp nhận issuer chỉ vì cùng domain hoặc cùng tổ chức.

Issuer là một định danh trong giao thức; so sánh phải theo quy tắc của profile và metadata. Một issuer có path khác vẫn có thể là issuer khác.

### 4.2. Nhiều issuer và issuer mix-up

Nếu client hỗ trợ nhiều OpenID Provider, callback của một giao dịch phải được ràng buộc với issuer đã chọn lúc bắt đầu. Nếu không, authorization response hoặc code từ OP A có thể bị xử lý theo token endpoint/JWKS của OP B.

Biện pháp:

- Lưu issuer đã chọn trong transaction server-side.
- Dùng redirect URI riêng theo issuer nếu phù hợp.
- Kiểm tra authorization response issuer theo cơ chế được hỗ trợ, chẳng hạn `iss` response parameter theo RFC 9207.
- Đổi code tại token endpoint gắn với transaction, không nhận endpoint do callback tùy ý cung cấp.
- Xác minh `iss` trong ID token khớp issuer mong đợi.

Không dùng email domain hoặc nội dung token chưa xác minh để tự động chọn issuer.

## 5. Kiểm tra audience (aud)

`aud` xác định bên nhận dự kiến của token. Một token có thể được ký đúng và còn hạn nhưng vẫn không được phép dùng tại API hoặc client hiện tại nếu audience không khớp.

### 5.1. Audience của access token

Với access token, audience thường xác định resource server/API được phép nhận token. Ví dụ:

    "aud": "https://api.example.com/orders"

Orders API phải kiểm tra audience có bao gồm identifier mà API đã cấu hình hay không. Token dành cho `billing-api` không được chấp nhận tại `orders-api` chỉ vì cả hai cùng tin một issuer.

Nếu `aud` là mảng, API phải kiểm tra audience của chính nó nằm trong tập audience được phép. Không chấp nhận token chỉ vì mảng có một giá trị nào đó hợp lệ cho hệ thống khác.

### 5.2. Audience của ID token

Với ID token, `aud` phải bao gồm `client_id` của OIDC client nhận token. ID token được phát hành cho client A không được dùng để đăng nhập vào client B.

Nếu ID token có nhiều audience, OIDC client cần áp dụng quy tắc `azp` (authorized party) theo OIDC Core. Khi `azp` xuất hiện, nó phải khớp client ID mong đợi; với trường hợp nhiều audience, client cần kiểm tra `azp` theo yêu cầu của profile.

### 5.3. Không dùng audience rộng tùy tiện

Authorization server nên cấp token với audience hẹp nhất có thể. Resource server không nên chấp nhận token có audience chung hoặc quá rộng nếu token có thể được dùng ở nhiều API ngoài nhu cầu.

Audience không thay thế authorization. Sau khi token hợp lệ, API vẫn phải kiểm tra scope, role, tenant, quyền trên đối tượng và trạng thái nghiệp vụ.

## 6. Kiểm tra thời hạn và claim thời gian

JWT có thể có nhiều claim thời gian với ý nghĩa khác nhau:

| Claim | Ý nghĩa | Cách kiểm tra |
|---|---|---|
| `exp` | Thời điểm hết hạn | Từ chối nếu thời điểm hiện tại bằng hoặc sau `exp`, có áp dụng clock skew nhỏ theo policy |
| `nbf` | Token không hợp lệ trước thời điểm này | Từ chối nếu hiện tại còn trước `nbf` ngoài clock skew cho phép |
| `iat` | Thời điểm token được phát hành | Kiểm tra giá trị hợp lý, không nằm quá xa trong tương lai và đáp ứng giới hạn tuổi token nếu policy có |
| `auth_time` | Thời điểm OP xác thực người dùng | OIDC client kiểm tra khi request dùng `max_age` hoặc policy yêu cầu xác thực gần đây |

### 6.1. exp không phải thời điểm phát hành

`exp` là thời điểm token không còn được chấp nhận. Token được ký hợp lệ nhưng đã hết hạn phải bị từ chối. Không gia hạn token chỉ bằng cách thay đổi `exp` trong payload; việc đó làm chữ ký không còn hợp lệ.

### 6.2. nbf

`nbf` có thể được dùng để trì hoãn thời điểm token bắt đầu có hiệu lực. Nếu server chưa tới thời điểm đó, token chưa được chấp nhận. Không bỏ qua `nbf` chỉ vì chữ ký hợp lệ.

### 6.3. iat và giới hạn tuổi token

`iat` cho biết thời điểm phát hành, nhưng không tự tạo ra một giới hạn tuổi tối đa. Nếu hệ thống muốn chỉ chấp nhận token mới phát hành trong một khoảng nhất định, cần policy rõ ràng dựa trên `iat` hoặc claim/profile thích hợp.

Với ID token, nếu ứng dụng yêu cầu xác thực gần đây, dùng `max_age` trong authorization request và kiểm tra `auth_time` theo OIDC. Không suy luận người dùng vừa nhập mật khẩu chỉ từ việc ID token mới được phát hành.

### 6.4. Clock skew

Đồng hồ client, authorization server và resource server có thể lệch nhau. Có thể áp dụng một khoảng clock skew nhỏ, được cấu hình rõ ràng, khi kiểm tra `exp` và `nbf`.

Khoảng này không nên quá rộng vì sẽ kéo dài thời gian chấp nhận token hết hạn hoặc chưa có hiệu lực. Đồng bộ thời gian bằng cơ chế vận hành đáng tin cậy và giám sát clock drift.

## 7. Kiểm tra kiểu token và chống token confusion

Một hệ thống có thể nhận nhiều loại JWT: access token, ID token, client assertion, logout token, DPoP proof hoặc JWT dùng cho một giao thức nội bộ. Không được chấp nhận mọi JWT đã ký như cùng một loại credential.

**Token confusion** xảy ra khi một thành phần chấp nhận một token hợp lệ về mặt mật mã nhưng được phát hành cho mục đích khác. Ví dụ:

- API chấp nhận ID token thay cho access token.
- OIDC client dùng access token để tạo phiên đăng nhập.
- Token endpoint chấp nhận access token làm client assertion.
- API chấp nhận client assertion hoặc logout token như access token.
- Một service chấp nhận token của API khác vì chỉ kiểm tra chữ ký và issuer.

### 7.1. Dùng validator riêng theo ngữ cảnh

Thiết kế các entry point rõ ràng:

| Ngữ cảnh nhận | Loại credential mong đợi | Kiểm tra đặc trưng |
|---|---|---|
| Resource server/API | Access token | Audience là API; scope/authorization phù hợp; profile access token |
| OIDC callback/client | ID token | Audience chứa client ID; nonce và các claim OIDC liên quan |
| Token endpoint client authentication | Client assertion | Issuer/subject là client; audience là token endpoint; thời hạn ngắn; chống replay |
| OIDC back-channel logout endpoint | Logout token | Profile logout token, event claim, issuer/audience, sid/sub và các ràng buộc logout |
| Endpoint DPoP | DPoP proof | Proof-of-possession, htm, htu, iat, jti, ath và khóa phù hợp |

Không truyền một JWT qua validator tổng quát chỉ vì nó có cùng cấu trúc ba phần. Mỗi ngữ cảnh phải khai báo loại token mong đợi và các claim bắt buộc của profile.

### 7.2. Claim typ

Header `typ` có thể giúp nhận diện loại JWT. Ví dụ, JWT access token theo OAuth 2.0 JWT Access Token Profile (RFC 9068) sử dụng media type `at+jwt` trong header `typ`.

Tuy nhiên, không phải mọi loại JWT trong mọi profile đều có cùng quy tắc `typ`. OIDC ID token thường được xử lý theo OIDC ID Token validation rules; không áp đặt `at+jwt` cho ID token. Một số hệ thống còn có claim riêng như `token_use`, nhưng đây là quy ước của nhà cung cấp, không phải claim chuẩn dùng chung cho mọi issuer.

Quy tắc:

- Nếu profile token yêu cầu `typ`, hãy kiểm tra chính xác giá trị đó.
- Nếu profile không quy định `typ`, dùng validator theo loại token và các claim bắt buộc của profile.
- Không tin `typ` trước khi xác minh chữ ký; header cũng là dữ liệu do người tạo JWT cung cấp.
- `typ` không thay thế issuer, audience, thời hạn hoặc authorization checks.

### 7.3. Phân tách audience, key và claim

Để giảm nhầm lẫn giữa các loại JWT:

- Dùng audience khác nhau cho API, OIDC client và token endpoint.
- Dùng validator và policy riêng cho từng token type.
- Khi phù hợp, tách key set hoặc thuật toán theo mục đích.
- Yêu cầu tập claim đặc trưng cho profile.
- Không dùng một endpoint chấp nhận JWT bất kỳ cho nhiều chức năng nhạy cảm.

Việc phân tách này làm cho token của một ngữ cảnh khó bị tái sử dụng ở ngữ cảnh khác, ngay cả khi cùng issuer ký chúng.

## 8. Kiểm tra chữ ký và thuật toán

Trước khi đọc claim để ra quyết định, verifier phải xác minh chữ ký bằng public key tin cậy và thuật toán được cho phép.

Các nguyên tắc:

- Dùng allowlist thuật toán được cấu hình theo issuer/client/profile.
- Từ chối `alg=none` và thuật toán không được cấu hình.
- Không để header JWT tự chọn thuật toán ngoài allowlist.
- Kiểm tra thuật toán tương thích với loại khóa.
- Không nhầm thuật toán MAC dùng shared secret với thuật toán chữ ký bất đối xứng.
- Kiểm tra các header parameter quan trọng theo profile; xử lý `crit` đúng quy tắc.
- Giới hạn kích thước token và số lượng claim để tránh tài nguyên bị tiêu hao bất thường.

Không tự viết thuật toán xác minh chữ ký. Dùng thư viện JWT/OIDC được duy trì, cấu hình rõ thuật toán và profile, cập nhật phiên bản khi có bản vá bảo mật.

## 9. JWKS và chọn khóa theo kid

JWKS (JSON Web Key Set) là tập các public JWK được issuer hoặc client công bố theo một nguồn đã được tin cậy. Trong OIDC, `jwks_uri` thường được lấy từ discovery metadata của issuer đã cấu hình.

JWT có thể chứa `kid` trong header để verifier chọn khóa tương ứng trong JWKS:

    Header:
      {
        "alg": "RS256",
        "kid": "signing-key-2026-02",
        "typ": "at+jwt"
      }

`kid` chỉ là gợi ý tìm khóa. Nó không phải bằng chứng khóa thuộc issuer nào. Verifier phải tìm `kid` trong JWKS gắn với issuer đã tin cậy, sau đó kiểm tra loại khóa, `use`, `key_ops`, `alg` và chữ ký theo cấu hình.

Không:

- Tải `jku` hoặc `x5u` tùy ý từ JWT header.
- Dùng `kid` để tìm khóa toàn cục mà không giới hạn issuer/client.
- Chấp nhận public key do người gửi token cung cấp trong chính token.
- Chuyển đổi cách hiểu khóa giữa HMAC và RSA/ECDSA theo dữ liệu header.

### 9.1. Khi không tìm thấy kid

Nếu `kid` không có trong JWKS cache:

1. Có thể làm mới JWKS từ `jwks_uri` đã tin cậy.
2. Giới hạn số lần refresh và rate limit để tránh attacker gửi nhiều `kid` ngẫu nhiên gây tải.
3. Tìm lại khóa sau khi cập nhật.
4. Nếu vẫn không có khóa phù hợp, từ chối token.

Không thử mọi khóa của mọi issuer. Không tải URL do token chỉ định để tìm khóa.

### 9.2. Xoay vòng khóa

Issuer có thể công bố khóa mới trước khi bắt đầu ký bằng khóa đó. Verifier cần cache JWKS có thời hạn hợp lý, hỗ trợ refresh khi gặp `kid` mới và chấp nhận giai đoạn overlap theo policy.

Khi issuer ngừng dùng khóa cũ, verifier cần cập nhật JWKS và không giữ public key cũ vô thời hạn. Cache quá lâu có thể làm verifier không nhận khóa mới hoặc tiếp tục tin khóa đã bị thu hồi.

## 10. Bộ kiểm tra access token

Resource server cần biết access token được phát hành theo profile nào. Nếu dùng JWT access token theo RFC 9068, áp dụng đầy đủ yêu cầu của profile đó; nếu dùng profile riêng, phải có hợp đồng rõ ràng với authorization server.

Một bộ kiểm tra access token thường bao gồm:

1. Token được gửi theo vị trí và scheme được API hỗ trợ, thường là `Authorization: Bearer`.
2. Cấu trúc JWT hợp lệ và kích thước nằm trong giới hạn.
3. Chữ ký hợp lệ bằng khóa thuộc issuer đã cấu hình.
4. Thuật toán nằm trong allowlist.
5. `iss` khớp issuer mong đợi.
6. `aud` chứa resource server hiện tại.
7. `exp` chưa hết hạn; `nbf` và `iat` hợp lệ theo profile và clock policy.
8. Kiểu token phù hợp profile access token; nếu dùng RFC 9068, kiểm tra `typ` theo profile.
9. Các claim bắt buộc khác của profile có mặt và hợp lệ, chẳng hạn `sub`, `client_id`, `jti`.
10. Scope/authorization claim đủ cho thao tác đang yêu cầu.
11. Tenant, resource ownership và object-level policy được kiểm tra riêng.

Ví dụ token access theo profile có thể có:

    {
      "iss": "https://as.example.com",
      "sub": "user-123",
      "aud": "https://api.example.com/orders",
      "client_id": "web-bff",
      "scope": "orders.read",
      "iat": 1796382000,
      "exp": 1796382300,
      "jti": "unique-token-id"
    }

Ví dụ này chỉ minh họa các claim thường gặp. Tập claim và quy tắc chính xác phải theo profile access token đã thỏa thuận. Không tự giả định mọi access token JWT đều có cùng định dạng.

Nếu token là opaque, resource server không giải mã như JWT. Nó dùng introspection endpoint hoặc cơ chế kiểm tra trạng thái được authorization server hỗ trợ, xác minh `active`, audience, scope, client và các thuộc tính cần thiết theo hợp đồng.

## 11. Bộ kiểm tra ID token

ID token được OIDC client/Relying Party xác minh để thiết lập danh tính đăng nhập. Nó không được dùng làm access token cho resource server.

OIDC client thường kiểm tra:

1. Chữ ký hợp lệ theo key set của issuer đã cấu hình.
2. `iss` khớp issuer đã chọn trong authorization transaction.
3. `aud` chứa `client_id` của RP.
4. Nếu có nhiều audience, kiểm tra `azp` theo OIDC Core.
5. `exp` còn hiệu lực và `iat` hợp lý.
6. `nonce` khớp giá trị đã tạo trong authorization request nếu request có nonce.
7. Nếu request có `max_age`, kiểm tra `auth_time` đáp ứng thời gian tối đa.
8. Kiểm tra các claim bổ sung theo flow và policy, chẳng hạn `c_hash` hoặc `at_hash` khi áp dụng.
9. `sub` có mặt và được dùng cùng `iss` làm định danh subject.

ID token có thể chứa `email`, `name` hoặc claim hồ sơ khác nếu được yêu cầu. Các claim này không thay thế kiểm tra chữ ký, issuer, audience, thời hạn và nonce; cũng không tự quyết định quyền truy cập tài nguyên.

Nếu ID token không hợp lệ, không tạo phiên đăng nhập. Nếu ID token hợp lệ nhưng user chưa được cấp quyền trong ứng dụng, vẫn phải áp dụng authorization policy sau xác thực.

## 12. Các loại JWT khác không được nhầm lẫn

| Loại | Mục đích | Ràng buộc cần chú ý |
|---|---|---|
| Client assertion | Client chứng minh danh tính tại token endpoint | `iss`/`sub` nhận diện client; `aud` là token endpoint; `exp` ngắn; `jti` chống replay |
| OIDC ID token | Assertion về xác thực người dùng dành cho RP | `aud` chứa client ID; `nonce` nếu được gửi; quy tắc OIDC |
| JWT access token | Credential cho resource server | `aud` là API/resource; scope/authorization; profile access token |
| OIDC logout token | Thông báo logout từ OP tới RP | Claim `events`, `iss`, `aud`, `iat`, `jti`, cùng `sid` hoặc `sub` theo profile; không dùng như access token |
| DPoP proof | Chứng minh possession cho một HTTP request | `typ`, `htm`, `htu`, `iat`, `jti`, `ath` và public key phù hợp |
| Refresh token | Credential dùng để lấy access token mới | Thường là opaque; không mặc định là JWT và không gửi tới resource API |

Mỗi loại token có recipient và semantics riêng. Không chỉ dựa vào việc token có ba phần hoặc có chữ ký để xác định mục đích.

## 13. Xác minh xong chưa có nghĩa là được phép

Authentication và token validation trả lời token có đáng tin trong ngữ cảnh hiện tại hay không. Authorization quyết định chủ thể/client được làm gì.

Sau khi access token hợp lệ, API vẫn cần kiểm tra:

- Scope có bao gồm hành động cần thiết không.
- Client có được phép gọi API này không.
- User subject có quyền trên đối tượng cụ thể không.
- Tenant context có đúng không.
- Tài nguyên có thuộc trạng thái cho phép thao tác không.
- Quyền có bị thay đổi hoặc thu hồi ở lớp ứng dụng không.

Ví dụ, token có scope `orders.read` và audience là Orders API vẫn không có nghĩa user được đọc mọi đơn hàng của mọi tenant. API phải kiểm tra ownership hoặc policy theo tenant và đối tượng.

Không coi claim `role=admin` là chân lý nếu issuer, audience, nguồn claim và quy tắc cập nhật role chưa được tin cậy. Quyền cần có nguồn phát hành và policy được xác định rõ.

## 14. Token validation pipeline tham khảo

Một pipeline rõ ràng giúp tránh việc code kiểm tra claim trước khi xác minh chữ ký:

    Request
      |
      v
    Xác định endpoint và token type mong đợi
      |
      v
    Đọc token từ vị trí được phép
      |
      v
    Parse có giới hạn kích thước
      |
      v
    Chọn issuer từ trust configuration
      |
      v
    Lấy public key từ JWKS tin cậy theo kid
      |
      v
    Kiểm tra thuật toán và chữ ký
      |
      v
    Kiểm tra iss, aud, exp, nbf, iat
      |
      v
    Kiểm tra token profile/type và claim đặc trưng
      |
      v
    Kiểm tra scope, tenant và object authorization
      |
      v
    Cho phép hoặc từ chối request

Một số bước có thể được thư viện thực hiện theo thứ tự nội bộ khác nhau, nhưng không được sử dụng claim chưa xác minh để ra quyết định tin cậy. Header chưa xác minh chỉ có thể dùng như gợi ý hạn chế để chọn key trong một trust set đã xác định; mọi quyết định phải được xác nhận sau khi chữ ký hợp lệ.

## 15. Lỗi xác minh phổ biến

| Lỗi | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Chỉ decode JWT, không verify chữ ký | Attacker có thể sửa claim | Xác minh chữ ký bằng key tin cậy |
| Không kiểm tra `iss` | Token từ issuer khác có thể được chấp nhận | So khớp issuer chính xác |
| Không kiểm tra `aud` | Token dành cho API/client khác bị dùng lại | Kiểm tra audience theo endpoint |
| Bỏ qua `exp` hoặc `nbf` | Token ngoài thời hạn vẫn được chấp nhận | Kiểm tra claim thời gian và clock skew nhỏ |
| Chấp nhận mọi `alg` | Có thể dẫn đến thuật toán yếu hoặc confusion | Allowlist thuật toán theo profile |
| Lấy JWKS từ `jku` tùy ý | SSRF hoặc attacker tự cung cấp public key | Chỉ dùng JWKS URI đã tin cậy |
| Dùng ID token như access token | Assertion dành cho RP bị API chấp nhận sai mục đích | Validator riêng và audience riêng |
| Dùng access token để đăng nhập OIDC | Bỏ qua OIDC ID token validation | Xác minh ID token theo OIDC |
| Chỉ kiểm tra `typ` | Header do token cung cấp, không thay thế claim/profile validation | Xác minh chữ ký và toàn bộ profile |
| Chấp nhận token có audience chung | Token có thể đi qua nhiều API không liên quan | Audience hẹp và policy riêng |
| Tin claim role/email không rõ nguồn | Có thể cấp quyền sai | Xác minh issuer/profile và authorization policy |
| Cache JWKS vô thời hạn | Không nhận key mới hoặc tiếp tục tin key cũ | Cache có thời hạn và refresh an toàn |
| Log toàn bộ token khi lỗi | Credential có thể bị lộ | Redact token, chỉ log correlation/reference an toàn |

## 16. Xử lý lỗi và phản hồi

Resource server nên phân biệt lỗi xác thực token và lỗi authorization:

- Token thiếu, sai chữ ký, issuer/audience không khớp hoặc hết hạn: từ chối như invalid token theo giao thức.
- Token hợp lệ nhưng thiếu scope/quyền: từ chối như insufficient scope/authorization.
- Token hợp lệ nhưng resource không thuộc user/tenant: từ chối theo policy, tránh tiết lộ thông tin không cần thiết.
- Authorization server/JWKS endpoint tạm thời không truy cập được: áp dụng chính sách availability an toàn; không chấp nhận token chưa xác minh chỉ để duy trì dịch vụ.

Không trả cho caller thông tin nội bộ như public key cụ thể, cache state, chi tiết chữ ký hoặc issuer registry nếu không cần. Log nội bộ có thể ghi mã lỗi, issuer reference, kid và correlation ID đã được lọc; không ghi token nguyên vẹn.

Nếu JWKS endpoint tạm thời lỗi, verifier có thể dùng key đã cache còn trong thời hạn tin cậy theo policy. Khi không có key phù hợp hoặc cache đã quá hạn, cần từ chối thay vì tự bỏ qua xác minh.

## 17. Checklist kiểm tra token

- [ ] Endpoint xác định trước loại token mong đợi.
- [ ] Issuer được chọn từ trust configuration, không do token chưa xác minh quyết định.
- [ ] Chữ ký được xác minh bằng key thuộc JWKS/public key đã tin cậy.
- [ ] Thuật toán nằm trong allowlist và tương thích với key.
- [ ] `iss` khớp chính xác issuer mong đợi.
- [ ] `aud` phù hợp API/resource hoặc OIDC client hiện tại.
- [ ] `exp` chưa hết hạn; `nbf` và `iat` hợp lệ.
- [ ] Clock skew nhỏ, có cấu hình và đồng hồ được đồng bộ.
- [ ] `typ` được kiểm tra khi profile yêu cầu; không dùng `typ` làm kiểm tra duy nhất.
- [ ] Access token và ID token có validator riêng.
- [ ] Client assertion, logout token, DPoP proof và refresh token không bị chấp nhận nhầm.
- [ ] OIDC client kiểm tra `nonce`, `azp`, `auth_time` và claim liên quan theo flow.
- [ ] Resource server kiểm tra scope, tenant, ownership và object-level authorization.
- [ ] JWKS cache có TTL, xử lý unknown kid có rate limit và hỗ trợ key rotation.
- [ ] Không tải `jku`/`x5u` tùy ý từ JWT header.
- [ ] Token và credential không xuất hiện trong log, trace, URL hoặc metric label.
- [ ] Lỗi invalid token và insufficient scope được xử lý riêng.
- [ ] Có kiểm thử token sai issuer, sai audience, hết hạn, sai loại, sai chữ ký và key rotation.

## 18. Bài tập thực hành

1. Một JWT có chữ ký hợp lệ, `iss` đúng nhưng `aud` là `billing-api`; request được gửi tới `orders-api`. Giải thích vì sao phải từ chối.
2. Một ID token có `aud` là client A được gửi tới client B. Xác định kiểm tra nào phát hiện lỗi.
3. Một access token đã hết hạn một phút nhưng verifier cho phép clock skew mười phút. Phân tích tác động bảo mật và đề xuất policy.
4. Một JWT có `kid` lạ và header `jku` trỏ tới server do attacker kiểm soát. Mô tả cách verifier an toàn xử lý.
5. Một API chấp nhận mọi JWT có chữ ký đúng từ issuer nội bộ. Đề xuất cách tách validator cho access token, ID token và client assertion.
6. Một JWT access token theo RFC 9068 không có `typ=at+jwt`. Nêu cách xử lý theo profile đã chọn và vì sao không thể áp dụng quy tắc `typ` giống nhau cho mọi JWT.
7. Một OIDC request có `nonce` nhưng ID token trả nonce khác. Client phải xử lý thế nào?
8. Thiết kế test matrix cho issuer mismatch, audience mismatch, `exp`, `nbf`, `iat`, unknown `kid`, key rotation và token substitution.

## 19. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| JWT | Định dạng biểu diễn claims |
| JWS | JSON Web Signature, bảo vệ tính toàn vẹn và nguồn phát hành |
| JWE | JSON Web Encryption, mã hóa nội dung JWT |
| `iss` | Issuer phát hành token |
| `aud` | Audience/bên nhận dự kiến |
| `exp` | Thời điểm token hết hạn |
| `nbf` | Thời điểm token bắt đầu có hiệu lực |
| `iat` | Thời điểm token được phát hành |
| `auth_time` | Thời điểm OP xác thực người dùng |
| `azp` | Authorized party trong ID token khi áp dụng |
| `typ` | Loại nội dung JWT trong JOSE header |
| JWKS | Tập JSON Web Key |
| `kid` | Key ID giúp chọn khóa trong tập tin cậy |
| Token confusion | Chấp nhận token hợp lệ nhưng sai mục đích/ngữ cảnh |
| Issuer mix-up | Xử lý response/token theo nhầm issuer |
| Clock skew | Độ lệch đồng hồ giữa các thành phần |
| Introspection | Cơ chế hỏi authorization server về trạng thái token |

Một token chỉ được chấp nhận khi chữ ký và toàn bộ ràng buộc của đúng profile đều hợp lệ. Issuer xác định nguồn tin cậy, audience xác định bên nhận, claim thời gian giới hạn thời điểm sử dụng, còn token type xác định mục đích. Sau đó API vẫn phải thực hiện authorization theo scope, tenant và tài nguyên cụ thể. Tách validator theo ngữ cảnh và cấu hình trust từ trước giúp ngăn token của hệ thống hoặc mục đích khác bị dùng nhầm.
