# Header, payload, signature và biểu diễn base64url

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **JWT và JWKS**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

JSON Web Token (JWT) là định dạng gọn để biểu diễn một tập claim. Trong trường hợp phổ biến của OAuth/OIDC, JWT được ký theo JSON Web Signature (JWS) và dùng dạng compact gồm ba phần: **header**, **payload** và **signature**. Ba phần được mã hóa bằng Base64url và nối với nhau bằng hai dấu chấm (`.`).

Một JWT dạng JWS compact có cấu trúc tổng quát:

```text
BASE64URL(UTF8(header)) . BASE64URL(UTF8(payload)) . BASE64URL(signature)
```

Header mô tả thuật toán và thông tin xử lý chữ ký; payload chứa các claim; signature được tính trên phần header và payload đã mã hóa. Base64url chỉ là cách biểu diễn dữ liệu để truyền an toàn trong URL/header, không phải mã hóa bí mật. Người nhận có thể giải mã header và payload mà không cần khóa.

Sau bài học, người học có thể:

- Nhận diện ba phần của JWS compact JWT và vai trò của từng phần.
- Giải thích cách JSON được chuyển thành UTF-8 rồi Base64url.
- Phân biệt Base64url với mã hóa mật mã và chữ ký số.
- Mô tả chính xác dữ liệu đầu vào được ký (signing input).
- Nhận diện các trường thường gặp trong JOSE header và JWT claims set.
- Hiểu chữ ký xác minh tính toàn vẹn như thế nào và vì sao decode chưa phải verify.
- Nhận diện những kiểm tra cần thiết trước khi sử dụng JWT làm ID Token hoặc access token.

## JWT, JWS và JWE liên quan thế nào?

JWT là định dạng token mang claim. JWT có thể được bảo vệ bằng JWS (ký) hoặc JWE (mã hóa). Trong luồng phổ biến, một JWT có ba phần là JWS compact: nội dung có thể đọc được nhưng được bảo vệ bằng chữ ký. Một JWE compact thường có năm phần, dùng để bảo vệ tính bí mật của nội dung.

| Khái niệm | Vai trò | Đặc điểm cần nhớ |
|---|---|---|
| JWT | Định dạng biểu diễn claim | Không tự quy định rằng nội dung luôn được ký hoặc mã hóa. |
| JWS | Cấu trúc bảo vệ tính toàn vẹn bằng chữ ký/MAC | JWS compact thường có ba phần; payload không được che giấu. |
| JWE | Cấu trúc bảo vệ tính bí mật bằng mã hóa | JWE compact thường có năm phần. |
| Base64url | Cách mã hóa biểu diễn nhị phân thành chuỗi ký tự | Không phải mã hóa mật mã, không cần khóa để decode. |

Trong bài này, khi nói “JWT ba phần”, trọng tâm là JWT được biểu diễn dưới dạng JWS compact serialization. Không được suy luận rằng mọi JWT đều có đúng ba phần.

## Cấu trúc ba phần của JWS compact

Một JWS compact có dạng:

```text
encoded-header.encoded-payload.encoded-signature
```

Ví dụ minh họa với các đoạn rút gọn:

```text
eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9
.
eyJpc3MiOiJodHRwczovL2lkZW50aXR5LmV4YW1wbGUiLCJzdWIiOiJ1c2VyLTE4NDIiLCJhdWQiOiJhcGktY2xpZW50IiwiZXhwIjoxODkzNDU2MzAwfQ
.
<base64url-signature>
```

Trong token thực tế, ba đoạn nằm trên cùng một dòng, không có xuống dòng hoặc khoảng trắng xen giữa. Dấu chấm phân tách là ký tự cấu trúc.

### 1. Header: metadata bảo vệ

Header là một JSON object được UTF-8 encode rồi Base64url. Trong JWS, đây là protected header: các giá trị header tham gia vào signing input và được bảo vệ bởi chữ ký.

Ví dụ:

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "op-signing-key-2026-01"
}
```

Các trường thường gặp:

| Trường | Ý nghĩa | Cách xử lý an toàn |
|---|---|---|
| `alg` | Thuật toán ký/MAC được khai báo cho JWS | Chỉ chấp nhận thuật toán nằm trong allowlist cấu hình sẵn cho issuer/token type; không để token tự chọn thuật toán tùy ý. |
| `typ` | Gợi ý loại nội dung/token | Dùng để phân biệt loại token khi profile quy định; không thay thế xác minh chữ ký và claim. |
| `kid` | Key ID giúp chọn khóa xác minh tương ứng | Chỉ dùng để tìm trong tập khóa tin cậy đã cấu hình cho issuer; không tải khóa từ nguồn tùy ý do token chỉ định. |
| `cty` | Content type của nội dung lồng bên trong | Có thể xuất hiện khi dùng nested JWT; chỉ xử lý khi profile hỗ trợ. |
| `crit` | Liệt kê extension header bắt buộc phải hiểu | Nếu có extension quan trọng mà thư viện không hỗ trợ, phải từ chối token. |

Header được decode trước khi xác minh chữ ký để chọn cách xử lý hoặc khóa phù hợp, nhưng nội dung này vẫn là dữ liệu chưa tin cậy. Ví dụ, `kid` chỉ là một gợi ý tìm khóa; nó không chứng minh khóa thuộc issuer. Không dùng `jku`, `x5u` hoặc URL trong header để tự động tải khóa nếu URL đó không thuộc cơ chế tin cậy đã cấu hình.

### 2. Payload: tập claim

Payload là JSON object chứa claim về issuer, subject, audience, thời gian hiệu lực, quyền hoặc dữ liệu khác theo profile token. Payload được UTF-8 encode rồi Base64url.

Ví dụ:

```json
{
  "iss": "https://identity.example",
  "sub": "user-1842",
  "aud": "project-api",
  "iat": 1893452700,
  "exp": 1893456300,
  "scope": "invoice.read invoice.write",
  "jti": "token-7f91"
}
```

Các claim thường gặp:

| Claim | Ý nghĩa khái quát | Lưu ý |
|---|---|---|
| `iss` | Issuer phát hành token | Phải khớp issuer được cấu hình và tin cậy. |
| `sub` | Subject mà token nói đến | Trong OIDC, subject được hiểu trong phạm vi issuer; không phải định danh toàn cầu nếu đứng riêng. |
| `aud` | Audience dự kiến nhận token | Resource server/RP phải kiểm tra token được phát hành cho đúng bên nhận. Có thể là chuỗi hoặc mảng chuỗi. |
| `exp` | Thời điểm token hết hạn | Sau thời điểm này token không còn hợp lệ theo profile. |
| `nbf` | Thời điểm token bắt đầu có hiệu lực | Không chấp nhận trước thời điểm này, có xét clock skew được policy cho phép. |
| `iat` | Thời điểm token được phát hành | Không đồng nghĩa với thời điểm người dùng vừa xác thực; OIDC dùng `auth_time` cho lần xác thực. |
| `jti` | Định danh duy nhất của JWT | Có thể hỗ trợ audit hoặc phát hiện replay nếu hệ thống có cơ chế tương ứng. |
| `nonce` | Giá trị ràng buộc ID Token với authentication request | RP kiểm tra khớp nonce đã lưu trong transaction OIDC. |
| `scope` | Phạm vi quyền trong một số access token profile | Cách biểu diễn phụ thuộc profile; API vẫn phải áp dụng authorization policy. |

JWT claims set có thể chứa registered claims, public claims hoặc private claims. Registered claim không nhất thiết bắt buộc xuất hiện trong mọi JWT; profile cụ thể (ví dụ OIDC ID Token hoặc JWT access token profile) quy định claim nào phải có và cách kiểm tra.

Không đưa mật khẩu, client secret, private key hoặc dữ liệu cá nhân nhạy cảm không cần thiết vào payload. Vì payload của JWS có thể được đọc bằng cách Base64url-decode, chữ ký không làm nội dung trở nên bí mật.

### 3. Signature: kiểm tra tính toàn vẹn

Với JWS compact, signing input được tạo bằng cách nối hai phần đã mã hóa, ngăn cách bởi đúng một dấu chấm:

```text
ASCII(
  BASE64URL(UTF8(protected-header))
  + "."
  + BASE64URL(payload)
)
```

Thuật toán trong `alg` được áp dụng lên signing input để tạo signature. Signature bytes sau đó được Base64url để tạo phần thứ ba của token.

Ví dụ khái niệm:

```text
header64  = BASE64URL(UTF8(headerJson))
payload64 = BASE64URL(UTF8(payloadJson))
signingInput = ASCII(header64 + "." + payload64)
signatureBytes = SIGN(privateKey, signingInput)
signature64 = BASE64URL(signatureBytes)

jws = header64 + "." + payload64 + "." + signature64
```

Với thuật toán MAC như HS256, bên phát hành và bên xác minh cùng dùng secret. Với thuật toán chữ ký bất đối xứng như RS256 hoặc ES256, bên phát hành ký bằng private key còn bên nhận xác minh bằng public key tương ứng.

Chữ ký hợp lệ cho biết dữ liệu ký không bị thay đổi kể từ khi được ký và phép kiểm tra phù hợp với khóa đã dùng. Việc quy kết token cho issuer đáng tin còn phụ thuộc vào việc RP/resource server đã lấy đúng khóa từ issuer được cấu hình hay chưa. Nếu nhiều bên cùng giữ secret HMAC, mỗi bên có thể tạo chữ ký hợp lệ; đây là khác biệt quan trọng so với xác minh bằng public key.

**Chữ ký không mã hóa payload.** Bất kỳ ai có token đều có thể đọc header và payload. Nếu cần giữ bí mật claim ở mức thông điệp, cần một cơ chế mã hóa như JWE theo profile và khóa đã thương lượng. HTTPS vẫn cần thiết để bảo vệ dữ liệu khi truyền.

## Base64url hoạt động như thế nào?

Base64url là biến thể Base64 phù hợp với URL và tên file, được định nghĩa trong RFC 4648. Nó dùng bảng ký tự khác ở hai vị trí để tránh các ký tự có ý nghĩa đặc biệt trong URL:

| Base64 thông thường | Base64url |
|---|---|
| `+` | `-` |
| `/` | `_` |
| Có thể thêm padding `=` ở cuối | JWT compact thường bỏ padding `=` |

Quy trình biểu diễn một phần JWT:

1. Tạo JSON header hoặc payload.
2. Chuyển JSON thành byte theo UTF-8.
3. Mã hóa các byte bằng Base64.
4. Thay `+` bằng `-`, thay `/` bằng `_`.
5. Bỏ padding `=` ở cuối theo quy tắc Base64url không padding thường dùng trong JOSE.
6. Với JWS compact, nối header64, payload64 và signature64 bằng dấu chấm.

Base64url là encoding có thể đảo ngược, không phải encryption. Không cần secret để decode. Đổi chuỗi từ Base64url sang JSON chỉ giúp đọc dữ liệu, không xác minh người phát hành, không kiểm tra chữ ký và không chứng minh token còn hiệu lực.

### Vì sao dùng Base64url?

JWT thường đi qua HTTP header, form, URI component hoặc các hệ thống xử lý chuỗi. Base64url tránh `+` và `/` vốn có thể cần escape hoặc bị diễn giải đặc biệt trong một số ngữ cảnh. Việc bỏ padding giúp chuỗi compact hơn và phù hợp với quy ước JOSE.

Không tự ý đổi một ký tự, thêm khoảng trắng hoặc tái mã hóa một segment rồi giữ nguyên signature. Chữ ký gắn với chính xác chuỗi signing input; thay đổi biểu diễn sẽ làm chữ ký không còn khớp.

## Ví dụ đọc một JWT ba phần

Giả sử nhận được token:

```text
eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJodHRwczovL2lkZW50aXR5LmV4YW1wbGUiLCJzdWIiOiJ1c2VyLTE4NDIiLCJhdWQiOiJwcm9qZWN0LWFwaSIsImV4cCI6MTg5MzQ1NjMwMH0.<signature>
```

Có thể decode hai segment đầu để xem nội dung:

**Header sau decode:**

```json
{
  "alg": "RS256",
  "typ": "JWT"
}
```

**Payload sau decode:**

```json
{
  "iss": "https://identity.example",
  "sub": "user-1842",
  "aud": "project-api",
  "exp": 1893456300
}
```

Ở bước này, người đọc mới biết token tự khai báo những gì. Chưa thể kết luận token do issuer đáng tin phát hành, chưa hết hạn hoặc có quyền gọi API. Cần xác minh chữ ký bằng khóa tin cậy và kiểm tra claim theo đúng token profile.

## Decode khác với verify và validate

Ba hoạt động cần được tách biệt:

| Hoạt động | Thực hiện gì? | Kết quả có thể tin đến đâu? |
|---|---|---|
| Decode | Chuyển Base64url thành header/payload có thể đọc | Chỉ là dữ liệu do token cung cấp; chưa được xác minh. |
| Verify signature | Kiểm tra signature trên đúng signing input bằng khóa/thuật toán được phép | Xác nhận tính toàn vẹn và quan hệ với khóa đã chọn. |
| Validate token | Kiểm tra chữ ký cùng issuer, audience, thời hạn, loại token, nonce/scope và policy | Xác định token có phù hợp để sử dụng trong ngữ cảnh cụ thể hay không. |

Một token có chữ ký hợp lệ vẫn có thể không được chấp nhận nếu:

- `iss` không phải issuer được tin cậy.
- `aud` không chứa API hoặc client hiện tại.
- Token đã hết hạn (`exp`) hoặc chưa có hiệu lực (`nbf`).
- Token thuộc loại khác với loại endpoint đang cần.
- ID Token có nonce sai hoặc không khớp transaction.
- Access token thiếu scope/permission hoặc bị thu hồi theo policy.

Chữ ký hợp lệ là điều kiện quan trọng, không phải điều kiện duy nhất.

## JWT được dùng trong OAuth 2.0 và OIDC như thế nào?

JWT là một định dạng; ý nghĩa của token phụ thuộc profile và nơi nhận:

| Token | Bên sử dụng | Kiểm tra chính |
|---|---|---|
| OIDC ID Token | RP/client nhận kết quả xác thực người dùng | Chữ ký, `iss`, `aud` là client ID, thời hạn, nonce và các yêu cầu OIDC khác. |
| JWT access token | Resource server nhận quyền truy cập API | Chữ ký/issuer, `aud` của resource server, thời hạn, scope/permission và profile access token. |
| JWT client assertion | Authorization Server tại Token Endpoint | Chữ ký theo client registration, `iss`/`sub`, `aud`, `exp`, `jti` và replay policy. |

Không dùng ID Token làm access token. Không dùng JWT client assertion để gọi resource server. Không giả định mọi access token đều là JWT; OAuth cũng có opaque access token cần xác minh qua introspection hoặc cơ chế được thống nhất.

Trong OIDC, `aud` của ID Token xác định RP/client được nhận kết quả xác thực. Với access token, audience phải chỉ resource server đích. Việc kiểm tra audience giúp ngăn token được phát hành cho một bên bị dùng nhầm ở bên khác.

## Lỗi bảo mật thường gặp

| Lỗi | Vì sao nguy hiểm? | Cách phòng vệ |
|---|---|---|
| Chỉ decode payload rồi tin claim | Attacker có thể tự tạo hoặc sửa JSON tùy ý | Verify signature và validate claim trước khi sử dụng. |
| Nghĩ Base64url là encryption | Dữ liệu cá nhân trong payload có thể bị đọc | Không đưa secret vào JWT; dùng JWE nếu cần confidentiality và luôn dùng HTTPS. |
| Chấp nhận `alg: none` hoặc thuật toán ngoài allowlist | Token có thể bỏ qua hoặc hạ cấp xác minh chữ ký | Cấu hình allowlist theo issuer/token type; từ chối thuật toán không được phép. |
| Dùng sai loại khóa/thuật toán | Có thể dẫn đến algorithm/key confusion | Ràng buộc thuật toán với loại khóa và issuer; dùng thư viện JOSE đáng tin cậy. |
| Tin `kid` hoặc URL khóa do token cung cấp | Có thể chọn khóa không tin cậy hoặc kích hoạt SSRF | Chỉ tìm `kid` trong JWKS của issuer được cấu hình; không tải URL tùy ý từ header. |
| Không kiểm tra `iss` và `aud` | Token hợp lệ ở hệ thống khác bị chấp nhận nhầm | Kiểm tra chính xác issuer và audience theo endpoint. |
| Không kiểm tra `exp`/`nbf` | Token ngoài thời hạn được chấp nhận | Kiểm tra NumericDate và clock skew giới hạn. |
| Ghi JWT vào log hoặc URL | Token có thể bị lộ qua log, history, proxy hoặc Referer | Truyền trong Authorization header, redaction log và bảo vệ storage. |
| Dùng cùng một quy tắc cho mọi JWT | ID Token, access token và client assertion có mục đích khác nhau | Áp dụng validation profile riêng theo loại token và endpoint. |

## Ví dụ luồng xác minh tại API

Một resource server nhận request:

```http
GET /invoices/INV-1024 HTTP/1.1
Host: api.example
Authorization: Bearer <access-token>
```

API không chỉ decode token để đọc `scope`. Nó cần:

1. Xác định loại token và profile mà API chấp nhận.
2. Chọn khóa từ JWKS của issuer đã cấu hình, dựa trên `kid` như một key selector không tin cậy.
3. Xác minh chữ ký bằng thuật toán trong allowlist.
4. Kiểm tra `iss`, `aud`, `exp`, `nbf` và các điều kiện bắt buộc.
5. Kiểm tra scope/permission cần thiết cho `GET /invoices/{id}`.
6. Áp dụng policy nghiệp vụ như tenant, quyền sở hữu invoice và trạng thái tài khoản.
7. Chỉ trả dữ liệu nếu tất cả kiểm tra đạt.

Ví dụ, token có chữ ký hợp lệ nhưng `aud=reporting-api` không được chấp nhận tại `invoice-api`. Tương tự, `scope=invoice.read` không tự cho phép đọc mọi hóa đơn; API còn cần kiểm tra invoice thuộc tenant hoặc principal phù hợp.

## Nguyên tắc ghi nhớ

- JWS compact JWT có ba phần: header, payload, signature; các phần được phân tách bằng dấu chấm.
- Header và payload là JSON UTF-8 được Base64url; signature là bytes chữ ký/MAC được Base64url.
- Signing input là chính xác `BASE64URL(header) + "." + BASE64URL(payload)`; không tái tạo JSON rồi ký trên chuỗi khác.
- Base64url là encoding, không phải encryption. JWS signature bảo vệ tính toàn vẹn nhưng không che payload.
- Header và payload có thể decode mà không có khóa; decode không phải verify và cũng không phải validate.
- `alg` phải được giới hạn bằng allowlist; `kid` chỉ dùng để chọn khóa trong nguồn JWKS tin cậy đã cấu hình.
- Sau khi verify chữ ký, vẫn phải validate issuer, audience, thời hạn, token type, nonce/scope và policy tương ứng.
- ID Token, access token và client assertion có mục đích/validation profile khác nhau; không dùng thay thế cho nhau.
