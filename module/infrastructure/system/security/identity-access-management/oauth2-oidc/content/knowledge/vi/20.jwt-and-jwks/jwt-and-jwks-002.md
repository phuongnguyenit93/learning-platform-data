# JWS khác JWE và mục đích của mã hóa token

## Mục tiêu bài học

Sau bài học, người học có thể phân biệt JSON Web Signature (JWS) với JSON Web Encryption (JWE); đọc cấu trúc compact của từng loại; giải thích chữ ký bảo vệ tính toàn vẹn và nguồn phát hành như thế nào, mã hóa bảo vệ tính bí mật ra sao; hiểu vì sao mã hóa token không tự chứng minh danh tính issuer; nhận biết JWT lồng nhau (nested JWT); và lựa chọn khi nào cần JWS, JWE hoặc cả hai trong kiến trúc OAuth 2.0/OpenID Connect (OIDC).

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OIDC dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, bỏ qua nội dung chỉ riêng Java, Spring hoặc Spring Security.

## JWT, JWS và JWE nằm ở những lớp khác nhau

JSON Web Token (JWT) là một định dạng biểu diễn tập claim dưới dạng JSON. JWT không đồng nghĩa với mã hóa. Một JWT có thể được biểu diễn bằng JWS để ký hoặc xác thực bằng MAC, bằng JWE để mã hóa, hoặc lồng nhau để vừa có chữ ký vừa có mã hóa.

Hai chuẩn JOSE quan trọng có mục đích khác nhau:

- **JWS (JSON Web Signature):** bảo vệ tính toàn vẹn của nội dung và cho phép bên nhận kiểm tra chữ ký/MAC theo khóa tin cậy. Payload JWS thông thường chỉ được Base64url encode, không được mã hóa nên người có token có thể đọc nội dung.
- **JWE (JSON Web Encryption):** mã hóa nội dung để chỉ bên có khóa giải mã phù hợp mới đọc được. JWE compact còn dùng cơ chế xác thực mật mã để phát hiện ciphertext hoặc dữ liệu liên quan bị sửa đổi.

| Tiêu chí | JWS | JWE |
|---|---|---|
| Mục tiêu chính | Tính toàn vẹn và xác minh chữ ký/MAC. | Tính bí mật của nội dung, cùng tính toàn vẹn/xác thực mật mã của ciphertext. |
| Nội dung payload | Có thể đọc sau khi Base64url decode. | Được mã hóa; cần khóa giải mã phù hợp. |
| Compact serialization | 3 phần, ngăn bằng dấu chấm. | 5 phần, ngăn bằng dấu chấm. |
| Khóa thường dùng | Khóa riêng để ký và khóa công khai để xác minh; hoặc khóa bí mật dùng chung với MAC. | Khóa để thiết lập/mã hóa khóa nội dung và khóa nội dung để mã hóa payload. |
| Câu hỏi được trả lời | Nội dung có bị sửa không và chữ ký có hợp lệ theo khóa tin cậy không? | Người không có khóa giải mã có đọc được nội dung không? |
| Có tự chứng minh issuer đáng tin cậy? | Chỉ khi khóa và thuật toán được liên kết đúng với issuer tin cậy và kiểm tra đầy đủ. | Không. Khả năng giải mã không tự chứng minh ai đã tạo nội dung. |

Vì vậy, không thể nói “JWT đã ký nên nội dung được giữ bí mật” hoặc “JWT đã mã hóa nên chắc chắn do issuer phát hành”. Chữ ký và mã hóa giải quyết hai nhu cầu bảo mật khác nhau.

## JWS: ký nội dung, không che giấu nội dung

JWS Compact Serialization có ba phần:

```text
BASE64URL(protected-header).
BASE64URL(payload).
BASE64URL(signature)
```

Ba phần được nối trên cùng một dòng bằng hai dấu chấm. Ví dụ minh họa:

```text
eyJhbGciOiJSUzI1NiIsImtpZCI6ImtleS0yMDI2In0.
eyJpc3MiOiJodHRwczovL2lkLmV4YW1wbGUuY29tIiwic3ViIjoidXNlci00MiIsImF1ZCI6ImFwaS5leGFtcGxlLmNvbSJ9.
SIGNATURE_BYTES_BASE64URL
```

Ví dụ được xuống dòng để dễ đọc; một compact JWS thực tế là một chuỗi không có xuống dòng giữa các phần.

### Protected header

Protected header là JSON được Base64url encode và được đưa vào dữ liệu ký. Header thường chứa:

- `alg`: thuật toán ký hoặc MAC, ví dụ `RS256`, `ES256` hoặc `EdDSA`.
- `kid`: định danh khóa giúp bên nhận chọn khóa phù hợp từ tập khóa đã tin cậy.
- `typ`: gợi ý loại nội dung, ví dụ `JWT` hoặc một loại token được profile quy định.

Giá trị trong header đến từ token nên phải được coi là dữ liệu không tin cậy cho đến khi xác minh xong. Không cho token tự quyết định thuật toán được phép, nguồn JWKS hoặc URL tải khóa. Ứng dụng phải cấu hình allowlist thuật toán và liên kết khóa với issuer đã tin cậy.

### Payload

Payload JWS thường chứa JWT Claims Set, ví dụ:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": "orders-api",
  "exp": 1796400000,
  "scope": "orders.read"
}
```

Đây chỉ là dữ liệu minh họa. Vì payload chỉ được Base64url encode, bất kỳ ai có token đều có thể decode và đọc các claim. Không đặt mật khẩu, client secret, refresh token hoặc dữ liệu cá nhân không cần thiết vào payload JWS với giả định rằng chữ ký sẽ che giấu chúng.

### Signature

Signature được tạo trên dữ liệu ký theo quy tắc JWS, về cơ bản bao gồm protected header đã encode và payload đã encode, nối bằng dấu chấm. Bên nhận dùng khóa và thuật toán tương ứng để xác minh chữ ký.

Với chữ ký bất đối xứng, issuer dùng private key để ký; resource server hoặc client dùng public key tương ứng để xác minh. Bên xác minh không cần giữ private key. Với MAC như `HS256`, các bên dùng cùng secret để tạo và kiểm tra MAC; mọi bên có secret đều có khả năng tạo token hợp lệ, nên mô hình tin cậy và phân phối khóa khác với chữ ký bất đối xứng.

Chữ ký hợp lệ cho biết nội dung không bị thay đổi kể từ khi được ký bởi bên nắm giữ khóa tương ứng. Để kết luận token đến từ issuer mong đợi, bên nhận còn phải lấy khóa từ nguồn tin cậy, kiểm tra `iss`, `aud`, thời hạn, loại token và các ràng buộc liên quan.

## JWE: mã hóa nội dung token

JWE Compact Serialization có năm phần:

```text
BASE64URL(protected-header).
BASE64URL(encrypted-key).
BASE64URL(initialization-vector).
BASE64URL(ciphertext).
BASE64URL(authentication-tag)
```

Một JWE compact thực tế cũng là một chuỗi duy nhất với bốn dấu chấm phân cách năm phần. Các phần có ý nghĩa:

| Phần | Ý nghĩa |
|---|---|
| Protected header | Mô tả thuật toán quản lý khóa và thuật toán mã hóa nội dung; header được bảo vệ như dữ liệu xác thực bổ sung. |
| Encrypted key | Khóa nội dung (CEK) đã được bảo vệ theo thuật toán quản lý khóa; có thể rỗng trong một số chế độ dùng khóa trực tiếp. |
| Initialization vector (IV) | Giá trị đầu vào cần thiết cho thuật toán mã hóa nội dung. |
| Ciphertext | Nội dung đã mã hóa, ví dụ JWT claims hoặc một JWS lồng bên trong. |
| Authentication tag | Tag xác thực của thuật toán mã hóa có xác thực, dùng phát hiện dữ liệu bị sửa. |

JWE thường dùng mã hóa lai (hybrid encryption): tạo một Content Encryption Key (CEK) để mã hóa nội dung; sau đó bảo vệ CEK cho bên nhận bằng cơ chế quản lý khóa. Ví dụ, CEK có thể được mã hóa bằng public key của recipient, hoặc được thiết lập qua key agreement, hoặc dùng khóa đối xứng đã chia sẻ.

Protected header có thể chứa:

- `alg`: thuật toán quản lý khóa hoặc thiết lập khóa, ví dụ `RSA-OAEP-256`, `ECDH-ES` hoặc `dir`.
- `enc`: thuật toán mã hóa nội dung, ví dụ `A256GCM`.
- `kid`: gợi ý định danh khóa của recipient để chọn khóa giải mã đã cấu hình.
- `cty`: thông tin loại nội dung bên trong, có thể là `JWT` trong trường hợp nested JWT.

`alg` và `enc` không thể thay thế nhau. `alg` quyết định cách tạo/bảo vệ CEK; `enc` quyết định cách mã hóa payload bằng CEK. Bên nhận phải chỉ cho phép các bộ thuật toán an toàn đã cấu hình và từ chối thuật toán không được hỗ trợ hoặc không được phép.

### JWE bảo vệ nội dung như thế nào?

Giả sử authorization server cần gửi một token chứa claim nhạy cảm đến một client. Server mã hóa nội dung cho public key của client. Bên trung gian có thể nhìn thấy chuỗi JWE nhưng không thể giải mã payload nếu không có private key tương ứng. Khi nhận, client dùng private key để giải mã CEK/nội dung, sau đó kiểm tra authentication tag.

Mã hóa không làm biến mất mọi metadata. Người quan sát vẫn có thể thấy độ dài token, thời điểm truyền, một số protected header và các thông tin mạng khác. JWE cũng không ngăn người sở hữu token hợp lệ phát lại token nếu hệ thống không có biện pháp kiểm soát replay.

## JWE không tự chứng minh ai đã tạo token

Đây là điểm cần nhớ khi thiết kế trust boundary. Nếu authorization server mã hóa dữ liệu bằng public key của client, bất kỳ bên nào biết public key đó cũng có thể tạo một JWE mà client giải mã được. Việc giải mã thành công chỉ cho thấy nội dung được mã hóa phù hợp với khóa recipient; nó không chứng minh nội dung do authorization server phát hành.

JWE có thể cung cấp tính toàn vẹn mật mã thông qua authentication tag, nhưng điều đó không tương đương với chữ ký số của issuer. Với public-key encryption, tag chứng minh ciphertext không bị sửa trong quá trình xử lý bởi người không có khóa thích hợp, nhưng không xác lập danh tính người tạo plaintext.

Nếu client cần cả hai thuộc tính:

- Xác minh token do issuer đáng tin cậy phát hành và không bị sửa đổi.
- Giữ kín claims khỏi người không phải recipient.

Thì cần kết hợp chữ ký và mã hóa, thường dùng **nested JWT**: tạo JWS bên trong trước, sau đó mã hóa toàn bộ JWS thành JWE bên ngoài.

## Nested JWT: ký rồi mã hóa

Trong mô hình sign-then-encrypt:

1. Issuer tạo JWT Claims Set.
2. Issuer ký claims thành JWS bằng khóa ký của issuer.
3. Issuer mã hóa toàn bộ compact JWS thành JWE dành cho recipient.
4. Recipient giải mã JWE bằng khóa phù hợp.
5. Recipient xác minh JWS bên trong bằng public key tin cậy của issuer.
6. Chỉ sau khi cả hai bước thành công, recipient mới sử dụng claims theo chính sách.

```mermaid
flowchart TD
    A[JWT Claims Set] --> B[Ký bằng khóa của issuer]
    B --> C[JWS: toàn vẹn và nguồn ký]
    C --> D[Mã hóa JWS cho recipient]
    D --> E[JWE: bảo mật nội dung]
    E --> F[Recipient giải mã JWE]
    F --> G[Recipient xác minh JWS]
    G --> H[Kiểm tra iss, aud, exp và loại token]
    H --> I[Sử dụng claims]
```

Thứ tự kiểm tra rất quan trọng: trước hết phải giải mã được JWE; sau đó phải xác minh chữ ký JWS bên trong. Không sử dụng claims chỉ vì giải mã JWE thành công. Nếu chữ ký bên trong không hợp lệ, token phải bị từ chối.

JWS/JWE lồng nhau có thể được biểu diễn bằng JWT lồng nhau theo quy tắc JOSE. Header bên ngoài có thể dùng `cty: JWT` để chỉ ra nội dung bên trong là JWT. Client và issuer phải thống nhất cấu hình thuật toán, khóa và profile; không tự suy đoán cấu trúc lồng nhau từ dữ liệu chưa xác minh.

## Ví dụ: JWS đọc được, JWE cần giải mã

Giả sử token có claim:

```json
{
  "iss": "https://id.example.com",
  "sub": "customer-91",
  "aud": "claims-api",
  "scope": "claims.read",
  "customer_tier": "premium"
}
```

Nếu được biểu diễn bằng JWS, người có token có thể decode payload và nhìn thấy `customer_tier`. Chữ ký giúp API phát hiện token bị thay đổi và xác minh nó theo khóa issuer, nhưng không che giấu claim.

Nếu cùng nội dung được mã hóa thành JWE dành cho `claims-api`, bên không có khóa giải mã phù hợp không thể đọc payload. API giải mã rồi kiểm tra các thuộc tính theo profile token. Nếu yêu cầu xác minh issuer bằng chữ ký số, JWE có thể chứa JWS đã ký để API xác minh sau khi giải mã.

Không nên thêm claim nhạy cảm chỉ vì đã bật JWE. Hãy giảm dữ liệu trong token, tránh đưa thông tin không cần thiết vào access token/ID token và chỉ mã hóa khi có yêu cầu bảo mật cụ thể.

## Khi nào nên dùng JWS?

JWS phù hợp khi resource server hoặc OIDC client cần xác minh nội dung được issuer phát hành và không bị sửa đổi, đồng thời không yêu cầu che giấu payload trước người nắm giữ token.

Các trường hợp thường gặp:

- JWT access token được ký để resource server xác minh issuer và claims.
- OIDC ID token được ký để client xác minh kết quả xác thực.
- JWT assertion hoặc client assertion được ký để chứng minh bên tạo nắm giữ private key.
- Thông điệp cần bảo đảm toàn vẹn và nguồn ký trong hệ thống phân tán.

JWS không bảo vệ tính bí mật. Nếu payload chứa dữ liệu không nên tiết lộ cho người sở hữu token, hãy bỏ claim đó hoặc dùng cơ chế mã hóa phù hợp. TLS bảo vệ đường truyền nhưng không làm payload JWS trở thành bí mật sau khi token đến client hoặc bị ghi vào log.

## Khi nào nên dùng JWE?

JWE phù hợp khi nội dung token phải được giữ kín đối với các bên không phải recipient được chỉ định. Ví dụ:

- Token chứa claim nhạy cảm mà recipient cần đọc nhưng client/proxy trung gian không được phép đọc.
- Hệ thống cần mã hóa token ở tầng ứng dụng để bảo vệ nội dung ngay cả khi token đi qua một số thành phần trung gian được phép chuyển tiếp nhưng không được phép giải mã.
- OIDC client đã đăng ký hỗ trợ mã hóa ID token và issuer cần mã hóa ID token cho khóa của client.
- Một profile giao thức yêu cầu encrypted JWT hoặc encrypted response và các bên đã thống nhất thuật toán/khóa.

JWE không nên được bật chỉ vì “mã hóa luôn tốt hơn”. Mã hóa làm tăng yêu cầu quản lý khóa, rotation, khả năng tương thích, vận hành và xử lý lỗi. Nếu mọi recipient cần đọc claims, token chỉ đi qua các kết nối TLS được kiểm soát và không có yêu cầu bảo mật payload ở tầng token, JWS có thể đủ.

## TLS và JWE bảo vệ những gì?

TLS bảo vệ kênh truyền giữa hai đầu kết nối: mã hóa dữ liệu trên đường truyền, xác thực máy chủ theo chứng thư và bảo vệ tính toàn vẹn của phiên TLS. JWE bảo vệ nội dung token ở tầng thông điệp theo khóa recipient.

| Tình huống | TLS | JWE |
|---|---|---|
| Người nghe lén trên mạng đọc token đang truyền | Có thể ngăn nếu TLS được xác minh đúng. | Cũng che nội dung token, kể cả khi token được chuyển tiếp sau TLS termination. |
| Reverse proxy kết thúc TLS cần chuyển token nhưng không được đọc claims | TLS giữa client và proxy không che token khỏi proxy. | JWE có thể giữ kín payload với proxy nếu proxy không có khóa giải mã. |
| Token bị ghi vào log sau khi TLS kết thúc | TLS không bảo vệ dữ liệu đã ghi vào log. | JWE có thể giữ payload không đọc được nếu log chỉ chứa compact JWE và khóa giải mã không ở hệ thống log. |
| Kẻ tấn công lấy được bearer token | TLS/JWE không ngăn họ thử phát lại token hợp lệ. | Cần thêm bảo vệ token, ràng buộc sender, thời hạn và kiểm soát replay. |
| API cần xác minh token do issuer phát hành | TLS xác thực endpoint, không thay thế xác minh token. | JWE một mình không xác minh danh tính issuer; cần JWS/chữ ký hoặc cơ chế tin cậy khác. |

TLS vẫn bắt buộc cho token endpoint, UserInfo và resource API. JWE là lớp bổ sung cho tính bí mật của nội dung token, không phải giải pháp thay thế TLS.

## JWS/JWE trong OAuth 2.0 và OIDC

OAuth 2.0 không bắt buộc mọi access token phải là JWT hoặc phải dùng JWS/JWE. Access token có thể là opaque string, JWT hoặc một định dạng do authorization server và resource server thỏa thuận. Resource server phải xử lý token theo hợp đồng của issuer, không tự đoán định dạng.

OIDC ID token thường là JWT ký bằng JWS. OIDC cũng hỗ trợ mã hóa ID token khi client đăng ký và thương lượng các thuật toán mã hóa phù hợp. Trong trường hợp encrypted ID token, client phải có khóa giải mã tương ứng và vẫn xác minh chữ ký issuer nếu token được cấu trúc theo nested JWT.

Các vai trò:

| Token/dữ liệu | Mục đích | Quy tắc liên quan JWS/JWE |
|---|---|---|
| ID token | Bằng chứng xác thực dành cho OIDC client. | Thường là JWT ký; có thể mã hóa theo cấu hình client/provider. |
| JWT access token | Credential dành cho resource server. | Có thể được ký; có thể dùng profile mã hóa nếu issuer/resource server hỗ trợ. |
| Opaque access token | Chuỗi tham chiếu đến trạng thái token phía server. | Không nhất thiết là JWT, nên không có JWS/JWE để client tự xử lý. |
| Refresh token | Credential gửi đến token endpoint để lấy token mới. | Thường được quản lý như chuỗi opaque; không giả định nó là JWT. |

Không gửi ID token đến API thay access token. Không giải mã một JWT rồi dùng claims mà chưa xác minh chữ ký, issuer, audience, thời hạn và loại token. Không áp dụng quy trình xác minh ID token cho access token hoặc ngược lại nếu profile của chúng khác nhau.

## Các kiểm tra bảo mật khi xử lý JWS

Khi nhận JWS, bên xác minh cần:

1. Chọn issuer từ cấu hình tin cậy, không lấy issuer tùy ý từ token để tải khóa.
2. Lấy JWKS qua endpoint đã được gắn với issuer tin cậy và qua TLS.
3. Dùng `kid` như gợi ý chọn khóa trong tập JWKS đã tin cậy; xử lý key rotation có kiểm soát.
4. Chỉ chấp nhận thuật toán trong allowlist của ứng dụng và profile token.
5. Xác minh chữ ký bằng đúng loại khóa; không dùng public key như HMAC secret hoặc ngược lại.
6. Kiểm tra `iss`, `aud`, `exp`, `nbf` nếu có, `iat` theo chính sách, loại token và claim bắt buộc.
7. Áp dụng authorization theo scope/permission/policy sau khi token đã được xác minh.

Không chấp nhận `alg=none` cho token cần xác thực. Không tin `jku`, `x5u` hoặc URL tùy ý trong header để tải khóa. Nếu `kid` không khớp khóa đã tin cậy, từ chối hoặc thực hiện refresh JWKS theo cơ chế có giới hạn; không bỏ qua chữ ký.

## Các kiểm tra bảo mật khi xử lý JWE

Khi nhận JWE, recipient cần:

1. Chỉ xử lý token từ issuer/luồng đã cấu hình; không nhận JWE tùy ý rồi giải mã như một dịch vụ giải mã tổng quát.
2. Chọn khóa giải mã từ kho khóa của recipient và theo cấu hình đã đăng ký; không tải khóa từ URL không tin cậy trong header.
3. Chỉ cho phép `alg` và `enc` nằm trong allowlist an toàn.
4. Kiểm tra authentication tag; nếu giải mã hoặc xác thực tag thất bại, từ chối toàn bộ token.
5. Nếu payload là JWS lồng nhau, xác minh chữ ký bên trong và kiểm tra claims như `iss`, `aud`, `exp`, loại token.
6. Không tiết lộ chi tiết lỗi giải mã, khóa hoặc tag cho bên gửi; tránh tạo oracle giải mã.
7. Bảo vệ private key/secret giải mã, hỗ trợ rotation và giới hạn quyền sử dụng khóa.

Không chấp nhận thuật toán yếu hoặc cấu hình không mong đợi chỉ vì token có thể giải mã. Lỗi giải mã không nên làm ứng dụng thử nhiều khóa tùy tiện hoặc hạ cấp sang chế độ không mã hóa.

## Quản lý khóa và JWKS

JWS và JWE có thể dùng những bộ khóa khác nhau. Khóa ký của issuer và khóa giải mã của recipient phục vụ mục tiêu khác nhau, nên cần tách vai trò và quyền truy cập.

- Issuer quản lý private signing key, chỉ cho phép dịch vụ phát hành token sử dụng.
- Resource server/OIDC client lấy public verification key từ JWKS đã gắn với issuer tin cậy.
- Recipient quản lý private decryption key hoặc secret tương ứng để giải mã JWE.
- `kid` giúp chọn khóa nhưng không phải bằng chứng khóa đáng tin cậy.
- Khi rotation, cần công bố khóa mới, chuyển issuer sang ký/mã hóa bằng khóa mới, duy trì khóa cũ trong thời gian cần để xử lý token đang lưu hành rồi mới gỡ theo chính sách.
- Không dùng cùng một private key cho ký và giải mã nếu không có lý do, thiết kế và kiểm soát rõ ràng.

JWKS thường công bố public key dùng để xác minh chữ ký và có thể chứa thông tin khóa phù hợp cho các mục đích được hỗ trợ. Không công bố private decryption key hoặc symmetric secret trong JWKS công khai.

## Những lỗi thường gặp

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Coi Base64url của JWS là mã hóa | Người có token đọc được claims. | Giả định payload JWS là công khai; loại bỏ claim nhạy cảm hoặc dùng JWE khi cần. |
| Coi JWE là bằng chứng issuer đã ký token | Token có thể được mã hóa cho recipient mà không chứng minh ai tạo plaintext. | Dùng nested JWS/JWE hoặc cơ chế xác thực nguồn phát hành đã thống nhất. |
| Giải mã JWE nhưng không xác minh JWS bên trong | Claims có thể không đến từ issuer tin cậy. | Giải mã, xác minh chữ ký, rồi mới kiểm tra claims. |
| Chỉ kiểm tra chữ ký mà bỏ `iss`/`aud`/`exp` | Token từ issuer hoặc API khác có thể được chấp nhận. | Xác minh đầy đủ theo profile token. |
| Tin `alg`, `jku`, `x5u` do token tự khai báo | Có thể dẫn đến algorithm confusion hoặc tải khóa từ nguồn không tin cậy. | Dùng allowlist và nguồn khóa cấu hình sẵn. |
| Dùng chung signing key và encryption key tùy tiện | Mở rộng phạm vi ảnh hưởng khi một khóa bị lộ. | Tách mục đích khóa và giới hạn quyền truy cập. |
| Mã hóa token nhưng giữ nhiều dữ liệu cá nhân không cần thiết | Tăng chi phí quản lý khóa và hậu quả nếu khóa giải mã bị lộ. | Data minimization; chỉ mã hóa claim thực sự cần giữ kín. |
| Cho rằng JWE chống replay | Token bị đánh cắp vẫn có thể được phát lại. | Dùng TLS, thời hạn ngắn, sender-constrained token hoặc kiểm soát replay phù hợp. |
| Dùng JWE thay TLS | Credential có thể bị lộ ở các thành phần khác và kênh truyền không được xác thực. | Bắt buộc TLS; JWE chỉ là lớp bổ sung. |
| Không có kế hoạch rotation khóa | Token mới/cũ không thể xác minh hoặc giải mã ổn định. | Có quy trình rollover, overlap và gỡ khóa có kiểm soát. |

## Ví dụ lựa chọn kiến trúc

### API nội bộ nhận JWT access token

Một authorization server phát JWT access token có scope `orders.read` cho Orders API. API chỉ cần xác minh issuer, audience, chữ ký, thời hạn và scope. Nếu payload không chứa dữ liệu nhạy cảm và chỉ các thành phần được phép nhận token, JWS có thể phù hợp. Payload vẫn có thể đọc được nên chỉ đưa các claim cần thiết.

### ID token chứa claim cần giữ kín

Một OIDC client cần nhận claim nhạy cảm mà các proxy trung gian không được đọc. Client đăng ký khả năng mã hóa ID token và cung cấp khóa công khai phù hợp. Issuer ký JWT rồi mã hóa JWS cho client. Client giải mã JWE bằng private key, xác minh JWS bằng public key issuer, sau đó kiểm tra `iss`, `aud`, `exp`, `nonce` và các claim bắt buộc.

### Hệ thống chỉ cần token opaque

Nếu resource server có thể introspect token và không cần client tự đọc claims, opaque access token có thể giảm lượng thông tin lộ ra từ token và đơn giản hóa việc thay đổi cấu trúc claims. Việc chọn opaque hay JWT phụ thuộc kiến trúc, hiệu năng, khả năng introspection và yêu cầu vận hành; không phải cứ JWT/JWE là tốt hơn.

## Checklist lựa chọn JWS/JWE

- Có cần xác minh nội dung được issuer phát hành và không bị sửa không? Nếu có, cần JWS hoặc cơ chế chữ ký tương đương.
- Có cần che giấu claims khỏi người sở hữu token hoặc trung gian không? Nếu có, đánh giá JWE.
- Recipient nào được phép giải mã và ai quản lý private key/secret đó?
- Nếu dùng JWE, có cần nested JWS để xác minh issuer không?
- `alg` và `enc` có nằm trong allowlist và đã được hai bên thống nhất không?
- Token có đang chứa dữ liệu không cần thiết có thể loại bỏ thay vì mã hóa không?
- TLS có được dùng độc lập để bảo vệ mọi endpoint và đường truyền không?
- API có kiểm tra `iss`, `aud`, thời hạn, loại token và quyền sau khi xác minh mật mã không?
- JWKS có lấy từ issuer tin cậy và có kế hoạch rotation khóa không?
- Có bảo vệ khóa giải mã và tránh log token/claims không?
- Có đánh giá replay, lưu trữ token, thu hồi và xử lý lỗi không?

## Tự kiểm tra

1. JWS và JWE khác nhau ở mục tiêu bảo mật chính nào?
2. Vì sao payload JWS có thể đọc được dù chữ ký hợp lệ?
3. JWE Compact Serialization có năm phần nào và `alg` khác `enc` ra sao?
4. Vì sao giải mã JWE thành công không đủ để kết luận token do issuer đáng tin cậy phát hành?
5. Nested JWT theo thứ tự ký rồi mã hóa hoạt động như thế nào?
6. Sau khi giải mã JWE chứa JWS, recipient cần xác minh những gì trước khi sử dụng claims?
7. TLS và JWE bảo vệ những ranh giới nào khác nhau?
8. Khi nào JWS là đủ và khi nào có lý do cụ thể để dùng JWE?
9. Vì sao mã hóa token không ngăn được replay nếu bearer token bị đánh cắp?
10. `kid` và JWKS giúp chọn khóa ra sao, và vì sao vẫn phải tin cậy nguồn JWKS?

JWS và JWE không phải hai cách gọi khác nhau của cùng một thao tác: JWS bảo vệ tính toàn vẹn và cho phép xác minh chữ ký/MAC, còn JWE giữ kín nội dung cho recipient có khóa giải mã phù hợp. Khi cần cả xác minh issuer lẫn bí mật payload, hãy cân nhắc nested JWT ký trước rồi mã hóa; dù dùng định dạng nào, vẫn phải xác minh issuer, audience, thời hạn, loại token, quyền và bảo vệ khóa theo đúng ranh giới tin cậy.
