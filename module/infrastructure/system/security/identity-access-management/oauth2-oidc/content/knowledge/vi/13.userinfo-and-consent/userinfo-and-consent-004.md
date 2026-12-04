# UserInfo response ký hoặc mã hóa khi được hỗ trợ

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **UserInfo và consent**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Trong OpenID Connect (OIDC), UserInfo Endpoint là một protected resource cung cấp các claim về End-User. Relying Party (RP) gọi endpoint bằng access token được cấp cho mục đích này. Phản hồi thường là JSON qua HTTPS. Khi OpenID Provider (OP) và client hỗ trợ, phản hồi có thể được phát hành dưới dạng JWT có chữ ký (signed), JWT được mã hóa (encrypted), hoặc JWT vừa ký vừa mã hóa.

Ký và mã hóa giải quyết hai mục tiêu khác nhau. Chữ ký giúp RP xác minh nguồn phát hành và tính toàn vẹn của nội dung. Mã hóa giúp chỉ bên nắm khóa giải mã phù hợp đọc được nội dung. Nếu cần cả tính xác thực nguồn phát hành lẫn tính bí mật của dữ liệu, OP có thể ký JWT trước rồi mã hóa JWT đã ký thành một JWE lồng nhau. RP phải thương lượng định dạng/thuật toán trước, xử lý đúng cấu trúc phản hồi và xác minh claim `sub` trùng với subject trong ID Token đã xác minh.

Sau bài học, người học có thể:

- Phân biệt UserInfo JSON response, signed JWT response và encrypted JWT response.
- Đọc metadata của OP và client registration để biết khả năng ký/mã hóa được hỗ trợ.
- Giải thích khác biệt giữa JWS signing, JWE encryption và nested signed-then-encrypted JWT.
- Xác minh chữ ký, issuer, audience và subject của UserInfo JWT response.
- Giải mã JWE bằng khóa riêng của RP và xác minh JWS bên trong khi response vừa ký vừa mã hóa.
- Thiết kế xử lý lỗi an toàn, quản lý khóa và ngăn downgrade khi OP không đáp ứng cấu hình đã thương lượng.

## UserInfo Endpoint và định dạng phản hồi

RP gửi access token đến UserInfo Endpoint của OP qua HTTPS, thường trong HTTP Authorization header theo Bearer Token Usage:

```http
GET /userinfo HTTP/1.1
Host: identity.example
Authorization: Bearer eyJhbGciOi...
Accept: application/json, application/jwt
```

Access token phải được cấp cho API/UserInfo Endpoint tương ứng và có scope cần thiết. Không gửi ID Token thay cho access token. Không đặt access token trong query string vì URL có thể bị lưu trong browser history, proxy log, analytics hoặc Referer.

Các dạng response thường gặp:

| Dạng phản hồi | Cấu trúc | Thuộc tính bảo mật |
|---|---|---|
| JSON thông thường | JSON object chứa các claim, tối thiểu có `sub` | HTTPS bảo vệ dữ liệu trên đường truyền; bản thân JSON không có chữ ký cấp thông điệp. |
| Signed JWT | JWT dạng JWS, thường có content type `application/jwt` | Chữ ký giúp kiểm tra nguồn phát hành và phát hiện nội dung bị sửa; payload vẫn có thể đọc được. |
| Encrypted JWT | JWT dạng JWE | Bảo vệ tính bí mật của nội dung đối với bên không có khóa giải mã; mã hóa không tự chứng minh ai là người phát hành. |
| Signed rồi encrypted | JWE bên ngoài chứa JWS bên trong | Mã hóa bảo vệ nội dung; chữ ký bên trong xác minh nguồn phát hành và tính toàn vẹn. |

JSON là dạng phổ biến nếu không có yêu cầu response JWT được thương lượng. Không được giả định mọi OP đều hỗ trợ signed/encrypted UserInfo response. RP cần dựa vào metadata discovery và cấu hình client registration của chính OP.

## Thương lượng khả năng với OP

OIDC Discovery metadata có thể công bố các thuật toán UserInfo mà OP hỗ trợ. Những trường thường cần xem gồm:

| Metadata của OP | Ý nghĩa |
|---|---|
| `userinfo_signing_alg_values_supported` | Các thuật toán JWS OP hỗ trợ để ký UserInfo response. |
| `userinfo_encryption_alg_values_supported` | Các thuật toán JWE `alg` OP hỗ trợ để mã hóa/đóng gói khóa nội dung. |
| `userinfo_encryption_enc_values_supported` | Các thuật toán JWE `enc` OP hỗ trợ để mã hóa nội dung. |

Client registration có thể khai báo lựa chọn mà RP muốn OP dùng:

| Metadata của client | Ý nghĩa |
|---|---|
| `userinfo_signed_response_alg` | Thuật toán JWS RP yêu cầu cho signed UserInfo response. |
| `userinfo_encrypted_response_alg` | Thuật toán JWE `alg` RP yêu cầu cho encrypted UserInfo response. |
| `userinfo_encrypted_response_enc` | Thuật toán JWE `enc` RP yêu cầu cho encrypted UserInfo response. |

Các giá trị phải nằm trong tập thuật toán được OP công bố và được RP chấp nhận. Với mã hóa, RP cần đăng ký hoặc cung cấp khóa công khai phù hợp để OP mã hóa cho đúng client; khóa riêng tương ứng phải được giữ an toàn tại RP. Cách trao đổi khóa cụ thể phụ thuộc client registration và profile triển khai.

Quy trình thương lượng:

1. RP lấy Discovery metadata từ issuer đã tin cậy qua HTTPS và xác minh issuer/endpoint theo cấu hình.
2. RP đọc danh sách thuật toán ký và mã hóa mà OP hỗ trợ.
3. RP chọn thuật toán từ allowlist của mình, ưu tiên thuật toán hiện đại và phù hợp chính sách mật mã.
4. RP đăng ký lựa chọn signed/encrypted response và khóa công khai mã hóa nếu cần.
5. OP xác nhận cấu hình client. RP lưu lại hợp đồng định dạng phản hồi cho đúng issuer/client.
6. Khi gọi UserInfo, RP kiểm tra response thực tế khớp với hợp đồng đã thương lượng.

Discovery metadata chỉ cho biết khả năng của OP; nó không có nghĩa RP tự động được dùng mọi thuật toán được liệt kê. Client registration và chính sách hai bên quyết định cấu hình cụ thể.

## JWS signing: chữ ký bảo vệ tính toàn vẹn và nguồn phát hành

Signed UserInfo response là JWT được ký theo JSON Web Signature (JWS). RP dùng khóa công khai đáng tin cậy của OP, thường lấy từ JWKS URI được công bố trong metadata của issuer, để xác minh chữ ký.

Khi UserInfo response được ký, JWT cần có các claim `iss` và `aud` theo OIDC Core:

- `iss` phải là issuer của OP đã được RP tin cậy.
- `aud` phải chứa `client_id` của RP nhận response.
- `sub` phải có mặt và phải khớp chính xác với `sub` trong ID Token đã xác minh của cùng transaction.

Ví dụ payload minh họa:

```json
{
  "iss": "https://identity.example",
  "aud": "project-web-client",
  "sub": "user-1842",
  "name": "Mai Nguyen",
  "email": "mai@example.net",
  "email_verified": true
}
```

RP cần xác minh chữ ký trước khi tin payload, sau đó kiểm tra `iss`, `aud`, `sub` và các yêu cầu bổ sung của profile đang dùng. Không chấp nhận thuật toán ngoài allowlist, thuật toán `none`, khóa không thuộc issuer hoặc `kid` không thể ánh xạ đến khóa hợp lệ. Khi OP xoay khóa, RP cần cập nhật JWKS theo cơ chế an toàn và không ghim cứng một khóa cũ vô thời hạn.

**Chữ ký không mã hóa payload.** JWS compact thường chỉ Base64url-encode header và payload; người có response vẫn có thể đọc claim. Nếu dữ liệu UserInfo nhạy cảm và cần bảo mật ở mức thông điệp ngoài TLS, cần dùng encryption theo cấu hình đã thương lượng.

## JWE encryption: bảo vệ tính bí mật của response

Encrypted UserInfo response là JWT dạng JSON Web Encryption (JWE). OP mã hóa nội dung cho RP bằng khóa công khai mã hóa của RP hoặc cơ chế khóa đã được cấu hình. RP dùng khóa riêng tương ứng để giải mã.

JWE có hai nhóm thuật toán:

- **`alg`**: thuật toán quản lý hoặc mã hóa khóa nội dung (key management), xác định cách khóa mã hóa nội dung được tạo/đóng gói cho bên nhận.
- **`enc`**: thuật toán mã hóa nội dung (content encryption), bảo vệ payload JWT.

Ví dụ header JWE minh họa:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "rp-encryption-key-2026"
}
```

Các giá trị trên chỉ là ví dụ, không phải lựa chọn bắt buộc cho mọi hệ thống. RP chỉ chấp nhận cặp `alg`/`enc` đã cấu hình và được hỗ trợ. Không tự động chấp nhận thuật toán yếu hơn nếu OP không thể dùng cấu hình đã thương lượng.

Mã hóa bảo vệ tính bí mật của payload trước bên không có khóa riêng. Tuy nhiên, mã hóa bằng khóa công khai của RP không tự chứng minh người tạo ciphertext là OP: bất kỳ ai có khóa công khai đó cũng có thể tạo một JWE hợp lệ về mặt mã hóa. Nếu RP cần xác thực nguồn phát hành ở cấp thông điệp, hãy yêu cầu response vừa ký vừa mã hóa hoặc dựa trên cơ chế xác thực nguồn đã được profile quy định.

Khóa riêng giải mã phải được bảo vệ khỏi truy cập trái phép, không ghi vào log, không gửi đến browser/mobile app public client và có quy trình xoay vòng. Nếu khóa riêng bị lộ, dữ liệu đã thu thập được trong thời gian khóa có hiệu lực có thể bị giải mã tùy mô hình lưu trữ và loại thuật toán.

## Nested JWT: ký trước, mã hóa sau

Khi RP yêu cầu cả signing và encryption, cấu trúc thông thường là OP tạo JWS trước, sau đó mã hóa toàn bộ JWS thành JWE. Đây là nested JWT:

```mermaid
flowchart TD
    A[UserInfo claims] --> B[Tạo JWS và ký bằng khóa của OP]
    B --> C[JWT đã ký: integrity và issuer authentication]
    C --> D[Mã hóa JWS thành JWE cho RP]
    D --> E[Trả encrypted response]
    E --> F[RP giải mã JWE bằng khóa riêng]
    F --> G[Nhận JWS bên trong]
    G --> H[RP xác minh chữ ký JWS bằng khóa OP]
    H --> I[Kiểm tra iss, aud và sub]
    I --> J[Sử dụng claims đã xác minh]
```

Trình tự ở RP phải theo chiều ngược lại:

1. Kiểm tra JWE header và thuật toán nằm trong allowlist.
2. Giải mã JWE bằng khóa riêng tương ứng với `kid`/key configuration.
3. Xác định plaintext là JWS theo định dạng đã thương lượng.
4. Xác minh chữ ký JWS bằng khóa OP đáng tin cậy.
5. Kiểm tra `iss`, `aud`, `sub` và các điều kiện OIDC/profile.
6. Chỉ sau khi toàn bộ bước thành công mới sử dụng claim.

Không được dừng sau bước giải mã rồi coi payload bên trong là dữ liệu đáng tin. JWE bảo vệ bí mật nhưng không thay thế chữ ký xác thực của OP. Cũng không được chỉ xác minh JWS nếu response đã được cấu hình bắt buộc mã hóa mà OP lại trả plaintext.

## Liên kết UserInfo với ID Token

Điều kiện quan trọng nhất khi kết hợp UserInfo với danh tính đã xác thực là `sub` phải khớp:

- RP xác minh ID Token trước, bao gồm chữ ký, issuer, audience, thời hạn, nonce và các claim bắt buộc.
- RP gọi UserInfo bằng access token phù hợp với cùng phiên/authorization grant.
- UserInfo response phải chứa `sub`.
- RP so sánh `sub` trong UserInfo với `sub` trong ID Token theo phép so sánh chính xác.
- Nếu hai giá trị khác nhau, RP từ chối response và không gắn các claim UserInfo vào tài khoản đang đăng nhập.

Quy tắc này áp dụng cho JSON response và JWT response, bất kể response có ký hay mã hóa. Chữ ký hợp lệ của OP không làm cho một response thuộc subject khác trở thành response đúng cho transaction hiện tại.

Ví dụ: ID Token đã xác minh có `sub=user-1842`, nhưng UserInfo JWT đã ký trả `sub=user-9910`. Dù chữ ký, issuer và audience đều hợp lệ, RP vẫn phải từ chối việc kết hợp hai tập claim vì chúng mô tả hai subject khác nhau.

## Quy trình xử lý response theo định dạng đã thương lượng

RP nên xác định trước kiểu response mong đợi theo client registration. Không chọn cách xử lý chỉ dựa vào dữ liệu không tin cậy trong response.

```mermaid
flowchart TD
    A[Gọi UserInfo qua HTTPS với Bearer access token] --> B[Kiểm tra HTTP status và Content-Type]
    B --> C{Định dạng đúng hợp đồng?}
    C -->|Không| X[Từ chối response]
    C -->|JSON| D[Parse JSON an toàn]
    C -->|JWE| E[Kiểm tra header và giải mã JWE]
    C -->|JWS/JWT| F[Xác minh chữ ký JWS]
    E --> G{Có JWS bên trong theo cấu hình?}
    G -->|Có| F
    G -->|Không| H[Kiểm tra claim theo encryption-only profile]
    D --> I[Kiểm tra sub]
    F --> J[Kiểm tra iss và aud]
    J --> I
    H --> I
    I --> K{sub khớp ID Token?}
    K -->|Không| X
    K -->|Có| L[Áp dụng chính sách claim và consent]
```

Trình tự chi tiết:

1. Gửi request đến UserInfo Endpoint được OP công bố, qua HTTPS, với access token trong `Authorization: Bearer`.
2. Kiểm tra HTTP status, Content-Type và kích thước response. Không parse nội dung lỗi như UserInfo claims.
3. So định dạng nhận được với định dạng đã thương lượng. Nếu RP yêu cầu JWT mà nhận JSON thuần, hoặc yêu cầu encryption mà nhận plaintext, từ chối theo chính sách.
4. Nếu là JWE, kiểm tra header, thuật toán, `kid` và giải mã bằng khóa riêng phù hợp.
5. Nếu là JWS, xác minh chữ ký bằng khóa của issuer và allowlist thuật toán.
6. Với signed response, kiểm tra `iss` là issuer tin cậy và `aud` chứa đúng client ID.
7. Kiểm tra `sub` tồn tại và trùng chính xác với ID Token đã xác minh.
8. Áp dụng chính sách về claim được yêu cầu, scope/consent, dữ liệu nhạy cảm và thời điểm cập nhật.
9. Chỉ lưu hoặc sử dụng các claim cần thiết; không ghi toàn bộ response vào log.

## Xử lý lỗi và chống downgrade

Nếu RP yêu cầu ký hoặc mã hóa, nhưng OP không trả đúng cấu hình đã thương lượng, RP không nên tự động hạ cấp sang JSON hoặc JWT không ký. Việc fallback có thể biến một yêu cầu bảo vệ dữ liệu thành response ít bảo đảm hơn mà ứng dụng không nhận biết.

| Tình huống | Cách xử lý an toàn |
|---|---|
| OP không hỗ trợ thuật toán RP yêu cầu khi đăng ký | Không hoàn tất cấu hình theo chế độ bảo mật đó; thương lượng thuật toán khác được cả hai bên chấp nhận hoặc dừng. |
| RP yêu cầu signed JWT nhưng nhận JSON thuần | Từ chối nếu chữ ký là yêu cầu của policy/registration; ghi nhận lỗi giao thức. |
| RP yêu cầu encrypted response nhưng nhận plaintext hoặc JWS không mã hóa | Từ chối nếu encryption là yêu cầu bắt buộc; không tự hạ cấp. |
| JWE không giải mã được hoặc `kid` không ánh xạ khóa hợp lệ | Từ chối; kiểm tra cấu hình/rotation mà không thử khóa tùy tiện. |
| JWS có chữ ký không hợp lệ hoặc thuật toán không được phép | Từ chối; không dùng payload. |
| `iss` hoặc `aud` sai | Từ chối vì response không dành cho issuer/client hiện tại. |
| `sub` thiếu hoặc khác ID Token | Từ chối việc kết hợp UserInfo với danh tính hiện tại. |
| OP trả lỗi HTTP hoặc token hết hạn/không đủ scope | Xử lý theo mã lỗi OAuth/HTTP; không coi body lỗi là claims. |

Không cho phép response tự khai báo thuật toán rồi buộc RP chấp nhận thuật toán đó. Cấu hình thuật toán phải được quyết định từ metadata/registration tin cậy và allowlist của RP. Cần có cảnh báo vận hành khi provider thay đổi khả năng hoặc response format bất thường.

## Quản lý khóa và dữ liệu cá nhân

### Khóa ký của OP

RP lấy khóa công khai xác minh từ JWKS URI gắn với issuer đã tin cậy. Cần xử lý `kid`, cache JWKS hợp lý, làm mới khóa khi gặp key ID mới và hỗ trợ rotation. Không tải khóa từ URL tùy ý trong JWT header; `jku` hoặc `x5u` không được tự động tin nếu không nằm trong cơ chế đã cấu hình.

### Khóa mã hóa của RP

RP đăng ký khóa công khai dùng để OP mã hóa response. Khóa riêng tương ứng phải được lưu trong kho bí mật hoặc phần cứng bảo vệ phù hợp với mức rủi ro. Cần có key ID, thời hạn, quy trình xoay vòng và khả năng giải mã trong giai đoạn chuyển tiếp nếu có response đang lưu trữ cần xử lý.

### Giảm thiểu dữ liệu

Ký hoặc mã hóa không thay thế nguyên tắc thu thập tối thiểu. RP chỉ yêu cầu scope/claim cần cho chức năng; không lưu toàn bộ UserInfo nếu chỉ cần một vài thuộc tính. Giới hạn quyền truy cập vào hồ sơ, mã hóa dữ liệu lưu trữ theo chính sách, thiết lập thời hạn lưu và ghi audit ở mức cần thiết.

Không log access token, toàn bộ JWT, khóa riêng hoặc dữ liệu cá nhân nhạy cảm. Log nên có correlation ID, issuer/client reference và loại lỗi đã được làm sạch để hỗ trợ điều tra.

## Ví dụ tổng hợp

Một ứng dụng nhân sự cần đọc tên và email đã xác minh từ OP của tổ chức. Chính sách yêu cầu UserInfo response phải được ký và mã hóa vì response có dữ liệu cá nhân.

1. RP lấy metadata của issuer và xác nhận OP hỗ trợ thuật toán ký, JWE `alg` và `enc` phù hợp với allowlist.
2. RP đăng ký `userinfo_signed_response_alg`, `userinfo_encrypted_response_alg` và `userinfo_encrypted_response_enc`; cung cấp khóa công khai mã hóa. Khóa riêng tương ứng được giữ tại backend.
3. Người dùng hoàn tất OIDC Authorization Code Flow. RP xác minh ID Token và tạo phiên ứng dụng.
4. RP gửi access token qua Authorization header đến UserInfo Endpoint bằng HTTPS.
5. OP tạo UserInfo claims, ký thành JWS bằng khóa của OP, rồi mã hóa JWS thành JWE dành cho RP.
6. RP nhận JWE, kiểm tra header và giải mã bằng khóa riêng. RP lấy JWS bên trong và xác minh chữ ký bằng JWKS của issuer.
7. RP kiểm tra `iss`, `aud` chứa client ID và `sub` trùng với ID Token đã xác minh. Nếu `sub` không khớp, response bị từ chối dù chữ ký hợp lệ.
8. RP chỉ lấy tên và email cần thiết, áp dụng chính sách lưu trữ và không ghi token/response đầy đủ vào log.

Nếu OP không thể trả signed-and-encrypted response theo cấu hình, RP báo lỗi tích hợp hoặc chuyển sang một cấu hình đã được hai bên phê duyệt trước. RP không tự nhận JSON plaintext trong im lặng.

## Nguyên tắc ghi nhớ

- UserInfo là protected resource; RP gọi bằng access token phù hợp qua HTTPS, không dùng ID Token thay thế access token.
- JSON là dạng phản hồi thông thường; signed/encrypted JWT chỉ dùng khi OP hỗ trợ và hai bên đã thương lượng qua metadata/registration.
- JWS cung cấp tính toàn vẹn và xác thực nguồn phát hành; JWE bảo vệ tính bí mật. JWS không che payload và JWE encryption đơn lẻ không tự chứng minh nguồn phát hành.
- Khi cần cả hai, OP ký JWS trước rồi mã hóa thành JWE; RP giải mã JWE rồi xác minh JWS bên trong.
- Signed UserInfo JWT cần kiểm tra chữ ký, `iss`, `aud` chứa client ID và `sub`; `sub` luôn phải khớp với ID Token đã xác minh.
- Không chấp nhận thuật toán ngoài allowlist, khóa không tin cậy, response sai định dạng hoặc fallback plaintext trái với policy.
- Quản lý JWKS/khóa mã hóa có rotation, bảo vệ khóa riêng và chỉ lưu claim cần thiết; không log token hoặc toàn bộ dữ liệu cá nhân.
