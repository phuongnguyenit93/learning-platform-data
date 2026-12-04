# Allowlist thuật toán và tránh algorithm confusion

JSON Web Token (JWT) thường được dùng để mang claim giữa OpenID Provider/Authorization Server và client hoặc resource server. Với JWT có chữ ký, bên nhận phải xác minh chữ ký trước khi tin payload. Một lỗi bảo mật nghiêm trọng xảy ra khi ứng dụng để trường `alg` trong JWT tự quyết định thuật toán hoặc cách diễn giải khóa mà không ràng buộc với chính sách tin cậy đã cấu hình. Kẻ tấn công có thể lợi dụng sự khác nhau giữa thuật toán đối xứng và bất đối xứng, hoặc cách thư viện xử lý khóa, để tạo token giả được chấp nhận. Nhóm lỗi này thường được gọi là **algorithm confusion**.

Biện pháp cốt lõi là cấu hình **allowlist thuật toán** theo issuer, loại token và mục đích sử dụng. Header JWT là dữ liệu do bên phát hành cung cấp và phải được xem là không tin cậy cho đến khi token được xác minh. Resource server không được để `alg`, `jku`, `x5u`, `kid` hoặc các header khác tự mở rộng tập thuật toán, khóa hay nguồn khóa mà nó tin cậy.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, thuật toán ký và cách chọn khóa là một phần của xác minh access token, ID token và cấu hình JWKS. Các ví dụ trong bài áp dụng cho mọi nền tảng, ngôn ngữ và thư viện; không phụ thuộc Java, Spring hay Spring Security.

## 1. JWT, JWS và vai trò của `alg`

JWT là định dạng biểu diễn claim. JWT có thể được bảo vệ bằng chữ ký/MAC theo JSON Web Signature (JWS), mã hóa theo JSON Web Encryption (JWE), hoặc kết hợp các cấu trúc theo profile. Một JWT dạng compact JWS thường có ba phần Base64URL ngăn bởi dấu chấm:

```text
BASE64URL(protected-header).
BASE64URL(payload).
BASE64URL(signature)
```

Protected header thường chứa metadata JOSE như `alg`, `kid` và có thể có `typ`. Ví dụ:

```json
{
  "alg": "RS256",
  "kid": "issuer-signing-key-2026-01",
  "typ": "at+jwt"
}
```

`alg` cho biết thuật toán được dùng để tạo chữ ký/MAC. Nó không phải lời chỉ dẫn đáng tin cậy cho bên nhận tự chọn một thuật toán bất kỳ. Bên nhận phải có chính sách riêng, ví dụ issuer `https://id.example.org` chỉ được phép dùng `RS256` cho access token. Nếu header ghi `HS256`, resource server phải từ chối dù thư viện có khả năng xác minh HS256.

### Không xác minh bằng cách chỉ giải mã JWT

Base64URL chỉ là encoding, không phải mã hóa hay bằng chứng toàn vẹn. Bất kỳ ai có token đều có thể đọc header/payload của JWS và tự tạo một payload khác. Chỉ sau khi xác minh chữ ký hoặc MAC bằng khóa đúng và thuật toán được phép, bên nhận mới được tin claim.

Không dùng các trường `sub`, `role`, `scope`, `aud`, `iss` hoặc `exp` từ payload chưa xác minh để cấp quyền, chọn tenant hay quyết định resource server. Việc parse JWT để đọc header nhằm tra cứu khóa chỉ là bước xử lý dữ liệu chưa tin cậy, không phải xác minh.

## 2. Allowlist thuật toán là gì?

Allowlist thuật toán là tập thuật toán đã được ứng dụng hoặc cấu hình issuer cho phép. Verifier chỉ chấp nhận token khi thuật toán trong header nằm trong tập được phép **và** phù hợp với loại token, issuer, loại khóa và profile bảo mật đang dùng.

Ví dụ chính sách:

| Issuer | Loại token | Thuật toán được phép | Loại khóa mong đợi |
|---|---|---|---|
| `https://id.example.org` | JWT access token | `RS256` | RSA public key từ JWKS của issuer |
| `https://login.example.net` | ID token | `ES256` | EC P-256 public key từ JWKS của OP |
| `https://workload.example.org` | JWT access token | `PS256` | RSA public key từ JWKS đã đăng ký |

Đây chỉ là ví dụ minh họa. Ứng dụng phải lấy chính sách thực tế từ cấu hình và hợp đồng với issuer. Không tạo allowlist quá rộng như “mọi thuật toán thư viện hỗ trợ” hoặc “mọi thuật toán bất đối xứng”.

### Allowlist phải gắn với issuer và token purpose

Một hệ thống có thể tin nhiều issuer, mỗi issuer có cấu hình ký khác nhau. Một issuer cũng có thể phát hành nhiều loại JWT với mục đích khác nhau. Vì vậy, không nên có một cấu hình chung chấp nhận mọi thuật toán cho mọi token.

Ví dụ, verifier của API đơn hàng có thể chấp nhận access token từ một issuer với `RS256`, trong khi OIDC client xác minh ID token từ OP khác với `ES256`. Hai chính sách này nên tách riêng. Không cho phép ID token được dùng như access token chỉ vì cùng có chữ ký hợp lệ.

## 3. Các nhóm thuật toán chữ ký phổ biến

Các thuật toán JOSE có cách dùng khóa khác nhau. Resource server cần hiểu nhóm thuật toán để tránh nhầm khóa và cấu hình.

| Thuật toán | Họ thuật toán | Khóa xác minh | Ghi chú |
|---|---|---|---|
| `HS256` | HMAC với SHA-256 | Shared secret | Bên ký và bên xác minh dùng cùng secret; mọi verifier có secret đều có thể tự ký token |
| `HS384`, `HS512` | HMAC với SHA-384/SHA-512 | Shared secret | Cũng là thuật toán đối xứng |
| `RS256` | RSASSA-PKCS1-v1_5 với SHA-256 | RSA public key | Private key ký, public key xác minh |
| `RS384`, `RS512` | RSA PKCS#1 v1.5 | RSA public key | Chọn theo profile đã thống nhất |
| `PS256`, `PS384`, `PS512` | RSA-PSS | RSA public key | Padding PSS; cần thư viện hỗ trợ đúng profile |
| `ES256` | ECDSA với P-256/SHA-256 | EC public key | Khóa EC; chữ ký JOSE có encoding riêng |
| `ES384`, `ES512` | ECDSA với curve tương ứng | EC public key | Curve và hash phải khớp thuật toán |
| `EdDSA` | EdDSA, thường Ed25519/Ed448 theo profile | OKP public key | Chỉ dùng khi issuer, thư viện và profile hỗ trợ |

Không phải thuật toán nào cũng phù hợp với mọi môi trường. Chọn một hoặc một số thuật toán mạnh, được thư viện hỗ trợ tốt và có thể vận hành an toàn. Không bật thêm thuật toán cũ chỉ để tương thích nếu chưa đánh giá rủi ro.

### Thuật toán đối xứng và bất đối xứng

Với HMAC như `HS256`, cùng một secret được dùng để ký và xác minh. Nếu nhiều API cùng giữ secret để xác minh, bất kỳ API nào bị xâm phạm cũng có thể tạo token giả mà các API khác chấp nhận.

Với RSA/ECDSA/EdDSA, issuer giữ private key để ký; resource server chỉ cần public key để xác minh. Public key không cho phép tạo chữ ký hợp lệ. Đây là mô hình thường phù hợp hơn khi nhiều resource server cần xác minh token từ cùng một authorization server.

## 4. Algorithm confusion là gì?

Algorithm confusion xảy ra khi verifier để token hoặc một đầu vào không tin cậy làm thay đổi cách xác minh. Một dạng kinh điển là ứng dụng vốn mong đợi JWT ký bằng RSA, nhưng lại cho phép thư viện diễn giải token theo HMAC. Kẻ tấn công lấy public key RSA vốn công khai rồi dùng bytes của public key như HMAC secret để tạo chữ ký `HS256`. Nếu verifier nhầm public key thành secret HMAC, token giả có thể vượt qua xác minh.

Ví dụ tình huống sai:

1. Issuer ký access token bằng `RS256` với private key RSA.
2. Resource server tải RSA public key từ JWKS để xác minh.
3. Ứng dụng gọi verifier mà không cố định thuật toán; thư viện chọn thuật toán theo header `alg`.
4. Kẻ tấn công tạo JWT mới, đặt `alg=HS256` và ký bằng HMAC với bytes của public key RSA.
5. Nếu verifier dùng cùng public key như HMAC secret, chữ ký giả có thể được chấp nhận.

Biện pháp: cấu hình verifier chỉ chấp nhận `RS256` cho issuer/token đó, dùng đúng loại public key RSA, và từ chối mọi thuật toán không nằm trong allowlist. Không để thuật toán trong header chuyển đổi public key thành shared secret.

### Minh họa luồng tấn công và phòng vệ

```mermaid
flowchart TD
    A[API nhận JWT chưa tin cậy] --> B[Đọc protected header]
    B --> C{Verifier có allowlist theo issuer/token?}
    C -- Không --> D[Thư viện có thể chọn thuật toán theo alg]
    D --> E[Nguy cơ key/algorithm confusion]
    E --> F[Token giả có thể được chấp nhận]
    C -- Có --> G[Kiểm tra alg nằm trong allowlist]
    G --> H{alg đúng policy?}
    H -- Không --> I[Từ chối token]
    H -- Có --> J[Chọn đúng loại khóa và xác minh chữ ký]
    J --> K{Chữ ký hợp lệ?}
    K -- Không --> I
    K -- Có --> L[Kiểm tra iss, aud, exp, typ và policy]
```

## 5. `alg=none` và chữ ký bị bỏ qua

JOSE từng định nghĩa `alg=none` cho unsecured JWT trong một số ngữ cảnh đặc biệt. Với access token hoặc ID token cần xác minh chữ ký, resource server/client không được chấp nhận token không chữ ký trừ khi một profile chuyên biệt quy định rõ một cơ chế bảo vệ khác và ứng dụng đã thiết kế để dùng cơ chế đó.

Một lỗi triển khai là cho phép `none` hoặc coi token thiếu signature là hợp lệ. Kẻ tấn công có thể thay payload và bỏ phần chữ ký nếu verifier không bắt buộc chữ ký theo policy. Với JWT bearer access token thông thường, cấu hình phải yêu cầu thuật toán ký được allowlist cho phép và phải có chữ ký hợp lệ.

Không dùng cấu hình kiểu “verify signature nếu có”. Nếu profile yêu cầu JWS, chữ ký phải có và được xác minh. Nếu hệ thống dùng JWE hoặc nested JWT, phải xác minh đúng lớp mã hóa/chữ ký theo profile, không bỏ qua lớp bảo vệ vì token đã parse thành công.

## 6. Các dạng nhầm lẫn khóa khác

Algorithm confusion không chỉ giới hạn ở HS/RS. Verifier có thể bị lừa nếu chọn khóa sai loại, sai issuer hoặc sai mục đích.

### 6.1. Dùng public key sai cách

Public key là dữ liệu công khai nhưng chỉ được dùng đúng vai trò và thuật toán đã cấu hình. Không được lấy public key từ JWKS rồi dùng như HMAC secret. Không dùng một key object bất kỳ mà không kiểm tra `kty`, `use`, `key_ops`, `alg` và profile tương ứng.

### 6.2. Nhầm RSA và EC key

Token ghi `ES256` phải được xác minh bằng EC public key tương ứng, không phải RSA key. Token ghi `RS256` phải được xác minh bằng RSA public key phù hợp. Nếu thuật toán và loại khóa không khớp, từ chối token; không thử lần lượt tất cả key/algorithm cho đến khi một phép xác minh thành công.

### 6.3. Chọn khóa từ nguồn do token chỉ định

Các JOSE header như `jku` hoặc `x5u` có thể chứa URL tới JWK Set hoặc certificate. Nếu ứng dụng tự truy cập URL này mà không có allowlist nguồn tin cậy, attacker có thể khiến verifier tải khóa do attacker kiểm soát. Không lấy URL khóa từ token chưa xác minh làm nguồn tin cậy.

Nguồn JWKS phải đến từ metadata/discovery hoặc cấu hình issuer đã được tin cậy, có HTTPS và chính sách network phù hợp. Nếu profile cho phép `jku`/`x5u`, cần quy tắc ràng buộc cụ thể; không mặc định tải URL bất kỳ từ header.

### 6.4. `kid` không phải bằng chứng tin cậy

`kid` chỉ là key identifier để tìm khóa trong tập khóa đã tin cậy. Nó không xác minh token, không chứng minh issuer và không cho phép client tải khóa từ nơi khác. Nếu `kid` không tồn tại trong JWKS tin cậy, verifier xử lý theo quy trình refresh JWKS có kiểm soát hoặc từ chối token.

### 6.5. Key confusion giữa issuer

Hai issuer có thể dùng cùng một `kid` hoặc thậm chí cùng thuật toán. Không tìm key chỉ bằng `kid` trên một cache toàn cục. Key lookup phải được phân vùng theo issuer và JWKS URI đã tin cậy. Luôn xác minh `iss` theo cấu hình issuer, không chọn issuer từ payload chưa xác minh rồi tin ngay issuer đó.

## 7. Xây dựng allowlist theo issuer và loại token

Một chính sách tốt nên xác định rõ:

| Thành phần policy | Câu hỏi phải trả lời |
|---|---|
| Issuer | Token được chấp nhận từ authorization server nào? |
| Token purpose | Đây là access token, ID token hay một JWT nội bộ? |
| Algorithm allowlist | Những thuật toán nào được chấp nhận cho token purpose này? |
| Key type | RSA, EC hay OKP? |
| Key source | JWKS URI/metadata nào đã được cấu hình tin cậy? |
| Audience | Resource server hoặc client nào là bên nhận? |
| Token profile/type | Có yêu cầu `typ=at+jwt` hoặc type riêng không? |
| Time policy | `exp`, `nbf`, `iat` và clock skew được xử lý ra sao? |
| Rotation policy | Cách xử lý `kid` mới và overlap key thế nào? |
| Failure behavior | Từ chối token khi metadata/key không truy cập được hay có cache hợp lệ? |

Ví dụ cấu hình khái niệm:

```yaml
issuers:
  - issuer: https://id.example.org
    token_type: access_token
    jwks_uri: https://id.example.org/.well-known/jwks.json
    allowed_algorithms:
      - RS256
    expected_key_type: RSA
    audience: https://api.example.org/orders
    required_typ: at+jwt

  - issuer: https://login.example.net
    token_type: id_token
    jwks_uri: https://login.example.net/keys
    allowed_algorithms:
      - ES256
    expected_key_type: EC
    audience: reporting-client
```

Đây là cấu hình minh họa, không phải schema chuẩn. Ý chính là mỗi issuer/token purpose có policy riêng; không dùng một allowlist quá rộng để xác minh mọi loại JWT trong hệ thống.

## 8. Cách xác minh JWT an toàn theo thứ tự

Quy trình xác minh nên dùng thư viện JOSE/JWT được duy trì và cấu hình rõ ràng. Một luồng khái niệm:

1. Nhận token từ đúng vị trí theo giao thức, ví dụ Bearer token trong Authorization header.
2. Kiểm tra giới hạn kích thước, số phần, encoding và cấu trúc; từ chối token sai định dạng.
3. Parse protected header ở chế độ chưa tin cậy chỉ để lấy metadata cần tra cứu, không dùng claim để cấp quyền.
4. Xác định issuer policy từ cấu hình tin cậy hoặc route/client đã gắn với issuer; không tin `iss` chưa xác minh để tự tải metadata.
5. Kiểm tra `alg` nằm trong allowlist của issuer và token purpose.
6. Chọn khóa từ JWKS/cache thuộc issuer đã tin cậy; kiểm tra loại khóa và metadata khóa.
7. Xác minh chữ ký theo đúng thuật toán; không thử fallback sang thuật toán khác.
8. Kiểm tra `iss`, `aud`, `exp`, `nbf`, `iat` và token type theo profile.
9. Với ID token, kiểm tra các quy tắc OIDC như `nonce`, `azp` khi áp dụng, `auth_time` nếu yêu cầu `max_age`.
10. Với access token, kiểm tra scope/permission, client identity, sender constraint và resource policy.
11. Chỉ sau khi xác minh hoàn tất mới dùng claim để ra quyết định.

### Không để parse thành công đồng nghĩa verify thành công

Nhiều thư viện có API tách riêng `decode/parse` và `verify`. Decode chỉ đọc cấu trúc. Chỉ hàm verify có cấu hình issuer, algorithm, key, audience và thời gian mới có thể tạo kết quả xác minh. Đặt tên biến/trạng thái rõ ràng như `unverifiedHeader` và `verifiedClaims` để tránh vô tình sử dụng payload trước bước xác minh.

## 9. Chọn khóa đúng từ JWKS

JWKS là tập hợp JWK public key được issuer công bố. Một JWK có thể chứa các trường như:

| Trường | Ý nghĩa | Cách kiểm tra |
|---|---|---|
| `kty` | Loại khóa, ví dụ `RSA`, `EC`, `OKP` | Phải tương thích với thuật toán allowlist |
| `kid` | Định danh khóa | Dùng tra cứu trong JWKS của đúng issuer |
| `use` | Mục đích sử dụng, thường `sig` hoặc `enc` | Chọn khóa ký khi xác minh JWS |
| `key_ops` | Các thao tác được phép với khóa | Phải phù hợp với verify |
| `alg` | Thuật toán gắn với khóa nếu có | Nếu hiện diện, phải khớp policy/algorithm đang xác minh |
| `n`, `e` | Thành phần public của RSA key | Dùng bởi thư viện JOSE; không tự xử lý toán học thủ công |
| `crv`, `x`, `y` | Curve và tọa độ public EC key | Phải khớp curve/alg như ES256 với P-256 |
| `crv`, `x` | Curve và public bytes của OKP key | Phải khớp profile EdDSA/curve được hỗ trợ |

Verifier không nên chọn khóa chỉ vì `kid` trùng. Cần kiểm tra key type, usage, operations, algorithm nếu được công bố và issuer/JWKS source. Nếu có nhiều khóa phù hợp, thư viện phải xử lý theo profile rõ ràng; không thử mọi khóa của mọi issuer.

### Xử lý `kid` không tìm thấy

Khi token có `kid` chưa có trong cache, verifier có thể thực hiện một lần refresh JWKS có kiểm soát từ JWKS URI tin cậy, rồi thử lại lookup. Cần giới hạn tần suất refresh để tránh attacker gửi vô số `kid` ngẫu nhiên gây tải hoặc SSRF. Nếu key vẫn không tồn tại, từ chối token. Không tự tải `jku` do token chỉ định.

## 10. Tách verifier cho ID token và access token

ID token và access token có audience, mục đích và quy tắc xác minh khác nhau. Không dùng chung verifier với cấu hình lỏng.

| Kiểm tra | ID token | JWT access token |
|---|---|---|
| Issuer | OP đã chọn trong OIDC transaction | AS tin cậy cho API |
| Audience | Phải bao gồm client ID | Phải bao gồm resource server/API |
| Nonce | Kiểm tra khi client gửi nonce | Không áp dụng theo cách của ID token |
| Token type | Theo OIDC ID token rules | Theo access token profile, ví dụ `at+jwt` nếu áp dụng |
| Scope | Không phải cơ chế quyền API chính | Kiểm tra scope/permission của API |
| Nơi xác minh | OIDC client | Resource server |

Nếu một token có chữ ký hợp lệ nhưng audience dành cho client, API phải từ chối. Nếu access token có audience API nhưng được gửi đến OIDC client như ID token, client cũng phải từ chối. Tách verifier giúp ngăn token substitution giữa các ngữ cảnh.

## 11. Các cấu hình nguy hiểm cần tránh

### Chấp nhận thuật toán từ header

Không cấu hình kiểu “đọc `alg` rồi dùng thuật toán tương ứng” mà không có allowlist. Header do bên gửi token cung cấp.

### Cho phép mọi thuật toán thư viện hỗ trợ

Việc thư viện hỗ trợ một thuật toán không có nghĩa ứng dụng nên tin issuer dùng thuật toán đó. Allowlist phải hẹp và có lý do vận hành.

### Tự động fallback từ bất đối xứng sang đối xứng

Nếu xác minh `RS256` thất bại, không thử `HS256` với cùng bytes khóa. Fallback như vậy tạo ra đường algorithm confusion.

### Cho phép `none`

Không cho access token/ID token thông thường bỏ chữ ký. Nếu profile yêu cầu chữ ký, thiếu chữ ký là lỗi xác minh.

### Tin URL khóa từ `jku`/`x5u`

Không truy cập URL tùy ý trong header. Nguồn khóa phải đến từ issuer metadata/JWKS URI đã được cấu hình và kiểm soát.

### Dùng một cache key toàn cục chỉ theo `kid`

`kid` không duy nhất giữa các issuer. Phân vùng cache theo issuer/JWKS URI và key identifier.

### Bỏ kiểm tra `typ`, `aud` hoặc `iss`

Chữ ký hợp lệ chỉ chứng minh token được ký bởi khóa tương ứng; nó không chứng minh token dành cho API hiện tại hoặc đúng loại token. Kiểm tra profile, issuer, audience và type.

## 12. Ví dụ pseudocode cấu hình verifier

Ví dụ dưới đây mô tả nguyên tắc, không phải API của một thư viện cụ thể:

```text
policy = trustedIssuerConfig[
    expectedIssuerForThisApi
]

unverifiedHeader = parseProtectedHeader(token)

if unverifiedHeader.alg not in policy.allowedAlgorithms:
    reject("unsupported_alg")

if unverifiedHeader.alg == "none":
    reject("unsigned_token_not_allowed")

key = trustedJwksCache[
    policy.issuer,
    unverifiedHeader.kid
]

if key is missing:
    refreshJwksOnceFromConfiguredUri(policy.jwksUri)
    key = trustedJwksCache[policy.issuer, unverifiedHeader.kid]

if key is missing or key.kty != policy.expectedKeyType:
    reject("key_not_acceptable")

verifiedClaims = verifyJws(
    token,
    key,
    algorithms = policy.allowedAlgorithms
)

requireExactIssuer(verifiedClaims.iss, policy.issuer)
requireAudience(verifiedClaims.aud, policy.audience)
requireNotExpired(verifiedClaims.exp)
requireValidNotBeforeIfPresent(verifiedClaims.nbf)
requireExpectedTokenType(unverifiedHeader.typ, policy.requiredTyp)

authorizeUsingVerifiedClaims(verifiedClaims)
```

Pseudocode nhấn mạnh rằng issuer policy và allowlist đến từ cấu hình tin cậy. `alg` và `kid` từ header chỉ giúp kiểm tra/tra cứu trong phạm vi đã giới hạn. Hàm xác minh phải nhận rõ danh sách thuật toán được phép; không để thư viện tự chọn thuật toán bất kỳ từ token.

## 13. Xử lý lỗi và quan sát vận hành

Verifier cần từ chối token không hợp lệ một cách nhất quán nhưng log đủ thông tin để đội vận hành điều tra. Có thể ghi:

- Mã lỗi đã chuẩn hóa, ví dụ `unsupported_alg`, `unknown_kid`, `invalid_signature`, `issuer_mismatch`, `audience_mismatch`.
- Issuer đã cấu hình và endpoint API nhận token.
- Key ID đã được làm sạch nếu không chứa dữ liệu nhạy cảm.
- Correlation ID, thời điểm và phiên bản policy.
- Kết quả refresh JWKS hoặc tình trạng cache ở mức không tiết lộ credential.

Không ghi toàn bộ JWT, access token, ID token, refresh token hoặc secret vào log. Không trả chi tiết nội bộ như public key cache path, JWKS topology hoặc cấu hình issuer cho client không tin cậy. Phản hồi API có thể dùng `401 invalid_token` cho token không hợp lệ theo Bearer Token Usage.

### JWKS endpoint tạm thời không sẵn sàng

Nếu JWKS endpoint không truy cập được, verifier có thể tiếp tục dùng khóa đã cache nếu khóa còn nằm trong chính sách tin cậy và cache policy cho phép. Không chấp nhận token mới có `kid` chưa biết bằng cách bỏ xác minh. Khi không có khóa đáng tin cậy để xác minh, fail closed: từ chối token hoặc trả lỗi dịch vụ phù hợp, không tắt kiểm tra chữ ký để duy trì availability.

## 14. Kiểm thử chống algorithm confusion

Test suite nên có token hợp lệ và token được chế tạo để kiểm tra từng ranh giới policy. Không chỉ kiểm tra happy path.

| Trường hợp | Token/header | Kết quả mong đợi |
|---|---|---|
| Thuật toán được phép, key đúng | `alg=RS256`, RSA key của issuer | Chấp nhận nếu mọi claim khác hợp lệ |
| Thuật toán không nằm allowlist | `alg=HS256` khi policy chỉ cho `RS256` | Từ chối trước khi xác minh bằng key |
| `alg=none` | Token không chữ ký | Từ chối |
| HS/RS confusion | Token HS256 dùng public key RSA làm secret | Từ chối |
| Sai loại khóa | `ES256` nhưng key là RSA | Từ chối |
| Sai issuer | Chữ ký hợp lệ bằng key của issuer khác | Từ chối |
| Sai audience | Token hợp lệ cho API khác | Từ chối |
| Unknown `kid` | `kid` không có trong JWKS sau refresh có kiểm soát | Từ chối |
| Header `jku` lạ | URL do attacker kiểm soát | Không truy cập URL; từ chối nếu policy/profile không cho phép |
| Key có `use=enc` | Dùng encryption key để xác minh JWS | Từ chối |
| `key_ops` không có verify | Key không cho phép verify | Từ chối |
| Token type sai | ID token gửi vào API yêu cầu access token | Từ chối |
| Chữ ký bị sửa | Thay một byte trong payload/signature | Từ chối |
| JWKS endpoint lỗi | Không có key cache hợp lệ cho `kid` | Không bỏ verify; từ chối hoặc lỗi dịch vụ an toàn |

Ngoài test đơn vị, cần kiểm thử tích hợp với issuer thật hoặc môi trường thử nghiệm: key rotation, JWKS cache, issuer discovery, nhiều issuer, nhiều token purpose và hành vi khi AS thay thuật toán theo kế hoạch.

## 15. Quy trình thay đổi thuật toán an toàn

Thay đổi thuật toán ký có thể ảnh hưởng toàn bộ resource server. Cần lập kế hoạch tương thích:

1. Xác định issuer, loại token và client/resource server đang sử dụng thuật toán cũ.
2. Chọn thuật toán mới, key type và thư viện hỗ trợ; xác định yêu cầu vận hành/KMS/HSM.
3. Cập nhật verifier để chấp nhận tập thuật toán mới trong phạm vi issuer/token cụ thể trước khi issuer bắt đầu ký bằng key mới.
4. Công bố public key mới trong JWKS; giữ key cũ trong thời gian overlap cần thiết.
5. Chuyển issuer sang ký token mới bằng thuật toán/key mới.
6. Theo dõi tỷ lệ token theo `kid`/algorithm và lỗi xác minh; không log token thô.
7. Chờ token cũ hết hạn và xác nhận không còn client hợp lệ phụ thuộc key cũ.
8. Loại bỏ thuật toán cũ khỏi allowlist và public key cũ khỏi JWKS theo lịch.
9. Nếu phát hiện key compromise, dùng quy trình khẩn cấp để thu hồi key/family và giảm overlap theo mức rủi ro.

Không thêm thuật toán yếu hoặc nới allowlist toàn hệ thống chỉ để giải quyết lỗi của một client. Xác định đúng issuer và token purpose bị ảnh hưởng rồi thay đổi policy tối thiểu.

## 16. Checklist cấu hình an toàn

- Có allowlist thuật toán rõ ràng cho từng issuer và token purpose không?
- Verifier có từ chối `alg=none` và mọi thuật toán không được cho phép không?
- Có ngăn fallback giữa thuật toán đối xứng và bất đối xứng không?
- Key type có được kiểm tra khớp thuật toán không?
- Key có được lấy từ JWKS/metadata của issuer đã cấu hình tin cậy không?
- `kid` có chỉ được dùng tra cứu trong JWKS của đúng issuer không?
- Có từ chối hoặc bỏ qua URL `jku`/`x5u` không tin cậy không?
- JWK có được kiểm tra `kty`, `use`, `key_ops` và `alg` nếu hiện diện không?
- Cache JWKS có phân vùng theo issuer và có refresh rate limit không?
- Unknown `kid` có refresh JWKS có kiểm soát rồi từ chối nếu vẫn không tìm thấy không?
- Chữ ký có được xác minh trước khi tin bất kỳ claim nào không?
- Có kiểm tra issuer, audience, thời hạn và token type không?
- ID token và access token có verifier/policy riêng không?
- Có fail closed khi không có khóa tin cậy để xác minh không?
- Log có tránh ghi token và secret không?
- Có test HS/RS confusion, `none`, sai key type, sai issuer/audience, `jku` độc hại và JWKS outage không?
- Quy trình xoay thuật toán/khóa có overlap, giám sát và rollback không?

## 17. Tài liệu chuẩn nên tham khảo

- **JSON Web Signature (JWS) – RFC 7515:** protected header, chữ ký và thuật toán JOSE.
- **JSON Web Algorithms (JWA) – RFC 7518:** tên thuật toán và cách sử dụng khóa trong JOSE.
- **JSON Web Token (JWT) – RFC 7519:** cấu trúc JWT và claim.
- **JSON Web Key (JWK) – RFC 7517:** biểu diễn khóa và các thuộc tính `kty`, `kid`, `use`, `key_ops`.
- **JSON Web Key Set (JWKS):** tập khóa công khai mà issuer công bố để bên nhận xác minh token.
- **JWT Profile for OAuth 2.0 Access Tokens – RFC 9068:** quy tắc token type, claim và xác minh JWT access token.
- **OpenID Connect Core 1.0:** xác minh ID token, issuer, audience, nonce và các quy tắc OIDC.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị bảo vệ OAuth token và cấu hình triển khai.

Allowlist thuật toán biến việc xác minh JWT thành một chính sách được kiểm soát thay vì để token tự quyết định cách verifier hoạt động. Kết hợp allowlist theo issuer/token purpose, chọn đúng loại khóa từ JWKS tin cậy, xác minh chữ ký rồi kiểm tra issuer/audience/type sẽ ngăn các dạng algorithm confusion và token substitution phổ biến. Khi không thể xác minh bằng cấu hình tin cậy, resource server phải từ chối token thay vì nới lỏng kiểm tra.
