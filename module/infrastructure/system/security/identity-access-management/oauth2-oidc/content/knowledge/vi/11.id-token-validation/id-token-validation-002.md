# Kiểm tra chữ ký và thuật toán được cho phép

Trong OpenID Connect (OIDC), ID token là bằng chứng xác thực do OpenID Provider (OP) phát hành cho client. Trước khi tin các claim như `sub`, `email` hoặc `auth_time`, client phải xác minh chữ ký của token bằng khóa công khai đáng tin cậy và chỉ chấp nhận thuật toán đã được cấu hình cho issuer đó. Việc chỉ giải mã payload JWT hoặc thấy `alg` trong header không chứng minh token hợp lệ.

Xác minh chữ ký giúp phát hiện token bị sửa đổi và kiểm tra token được ký bằng khóa tương ứng với OP. Tuy nhiên, chữ ký hợp lệ mới chỉ là một phần của quy trình: client vẫn phải kiểm tra issuer, audience, thời hạn, nonce và các điều kiện OIDC khác. Nội dung này áp dụng cho ứng dụng web, SPA, mobile, desktop và các client OIDC nói chung; cách gọi thư viện có thể khác nhau, nhưng các nguyên tắc xác minh không phụ thuộc Java hay framework cụ thể.

## 1. ID token được ký như thế nào?

ID token thường được biểu diễn dưới dạng JSON Web Token (JWT). Trong trường hợp phổ biến, token là JWS ký số với ba phần Base64URL được phân tách bằng dấu chấm:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

- **Header:** chứa thông tin JOSE như thuật toán ký `alg` và có thể có mã khóa `kid`.
- **Payload:** chứa các claim OIDC như `iss`, `sub`, `aud`, `exp`, `iat`, `nonce`.
- **Signature:** chữ ký trên signing input được tạo từ phần header và payload đã mã hóa.

Ví dụ header:

```json
{
  "alg": "RS256",
  "kid": "op-signing-key-2026-01",
  "typ": "JWT"
}
```

Ví dụ này chỉ minh họa một token dùng RSA với SHA-256. `kid` là gợi ý để chọn khóa trong bộ khóa của issuer; nó không phải bằng chứng rằng khóa hoặc token đáng tin. Toàn bộ header và payload đều là dữ liệu đầu vào chưa được xác minh cho đến khi chữ ký hợp lệ.

Đối với JWS, bên xác minh tính toán hoặc kiểm tra chữ ký trên đúng signing input theo thuật toán được chọn. Không giải mã JSON rồi tuần tự hóa lại header/payload để tự tạo dữ liệu ký mới, vì thứ được ký là chuỗi byte của hai phần Base64URL ban đầu. Thư viện JOSE/JWT đáng tin cậy phải thực hiện việc này.

### Chữ ký không phải mã hóa

JWS bảo vệ tính toàn vẹn và xác thực nguồn phát hành khi khóa được quản lý đúng; nó không che giấu payload. Người có token thường có thể Base64URL decode header và payload để đọc claim. Không đưa dữ liệu bí mật không cần thiết vào ID token chỉ vì token có chữ ký.

OIDC cũng cho phép ID token được mã hóa theo JSON Web Encryption (JWE). Khi ID token vừa được ký vừa được mã hóa, token có thể là JWT lồng nhau: client giải mã lớp JWE bằng khóa phù hợp, sau đó xác minh chữ ký của JWS bên trong. Việc giải mã thành công không thay thế xác minh chữ ký và claim. Metadata của OP và cấu hình client xác định thuật toán ký/mã hóa được sử dụng.

## 2. Nguồn khóa công khai: issuer metadata và JWKS

OP thường công bố tài liệu OpenID Provider Configuration tại địa chỉ discovery được xây dựng từ issuer đã biết. Metadata có trường `issuer` và `jwks_uri`; `jwks_uri` trỏ đến JSON Web Key Set (JWKS) chứa các khóa công khai mà OP dùng để xác minh chữ ký.

Ví dụ metadata rút gọn:

```json
{
  "issuer": "https://id.example.com",
  "jwks_uri": "https://id.example.com/.well-known/jwks.json",
  "id_token_signing_alg_values_supported": ["RS256", "ES256"]
}
```

Ví dụ JWKS rút gọn:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "op-signing-key-2026-01",
      "alg": "RS256",
      "n": "BASE64URL_MODULUS",
      "e": "AQAB"
    }
  ]
}
```

Các giá trị khóa trong ví dụ là placeholder. JWKS công khai chỉ nên chứa thành phần khóa cần cho xác minh; không được công bố private key. Một JWK có thể có các thuộc tính `kty` (loại khóa), `use` (mục đích), `key_ops` (các thao tác được phép), `kid` (mã khóa) và `alg` (thuật toán gắn với khóa) cùng các tham số khóa công khai.

Client phải lấy metadata từ issuer đã được cấu hình hoặc được tin cậy qua quy trình onboarding. Không lấy issuer tùy ý từ token chưa xác minh rồi tự động truy cập URL discovery. Tương tự, không dùng `jku` hoặc `x5u` do JWT header chưa xác minh cung cấp làm URL tải khóa. Làm như vậy có thể tạo SSRF hoặc khiến client xác minh bằng khóa do kẻ tấn công kiểm soát.

## 3. Chọn đúng khóa bằng `kid` và thuộc tính JWK

Khi nhận ID token, client có thể đọc header để lấy `kid` và `alg`, nhưng phải coi chúng là dữ liệu chưa tin cậy. Client dùng `kid` để tìm ứng viên khóa trong JWKS đã lấy từ issuer tin cậy; sau đó kiểm tra khóa có phù hợp với thuật toán và mục đích xác minh hay không.

Quy trình chọn khóa an toàn thường gồm:

1. Xác định issuer dự kiến từ cấu hình/giao dịch OIDC và lấy metadata của issuer đó qua HTTPS.
2. Lấy JWKS từ đúng `jwks_uri` trong metadata tin cậy; áp dụng cache và chính sách cập nhật khóa.
3. Đọc `kid` trong header nếu có và tìm JWK tương ứng. Không ghép `kid` thành đường dẫn file, tên host hoặc URL.
4. Kiểm tra `kty` phù hợp với thuật toán; ví dụ RSA dùng khóa RSA, ECDSA dùng khóa EC với curve phù hợp.
5. Nếu JWK có `use`, giá trị phải phù hợp mục đích chữ ký (`sig`); nếu có `key_ops`, thao tác xác minh (`verify`) phải được cho phép.
6. Nếu JWK có `alg`, giá trị phải tương thích với thuật toán được client cho phép và header của token.
7. Dùng thư viện JOSE để xác minh chữ ký trên signing input nguyên gốc.

Nếu không có `kid`, client phải áp dụng quy tắc chọn khóa theo chuẩn/thư viện và tập khóa phù hợp; không tùy tiện chọn khóa đầu tiên. Nếu có nhiều khóa cùng phù hợp và không thể xác định duy nhất khóa xác minh, từ chối token. Nếu `kid` không tìm thấy, client có thể làm mới JWKS một lần từ nguồn tin cậy để xử lý trường hợp OP vừa xoay khóa; sau đó từ chối nếu vẫn không tìm thấy khóa phù hợp.

Không được chấp nhận một JWK chỉ vì nó nằm trong JSON trả về. Khóa phải đến từ đúng issuer, đúng JWKS URI, có loại và mục đích phù hợp, và được dùng cùng thuật toán nằm trong chính sách cho phép.

## 4. Allowlist thuật toán ký

Header `alg` chỉ nói token tự khai báo rằng nó được ký bằng thuật toán nào. Client phải có chính sách riêng về các thuật toán được phép cho ID token của issuer/client. Không được để token tự quyết định thuật toán mà thư viện sẽ chấp nhận.

Một số thuật toán ký JWS có thể gặp:

| Họ thuật toán | Ví dụ | Loại khóa | Lưu ý |
|---|---|---|---|
| RSA PKCS#1 v1.5 | `RS256` | Khóa RSA | OIDC Core yêu cầu client hỗ trợ `RS256` để đảm bảo khả năng tương tác cơ bản. |
| RSA-PSS | `PS256` | Khóa RSA | Cần cả OP và client hỗ trợ đúng tham số PSS. |
| ECDSA | `ES256` | Khóa EC, curve phù hợp (P-256 với ES256) | Chọn đúng curve và xử lý chữ ký theo chuẩn JOSE. |
| HMAC | `HS256` | Bí mật dùng chung | Cả OP và client phải giữ cùng secret; cần cân nhắc ranh giới tin cậy và quản lý secret. |
| Edwards-curve | `EdDSA` | Khóa OKP phù hợp | Chỉ dùng khi thư viện, OP và chính sách của client hỗ trợ. |

Danh sách trên không có nghĩa mọi OP đều hỗ trợ mọi thuật toán. Metadata `id_token_signing_alg_values_supported` cho biết thuật toán ký được OP công bố hỗ trợ; client còn phải áp dụng allowlist của chính mình và các giới hạn của thư viện, nền tảng, đăng ký client. OIDC Core yêu cầu client hỗ trợ `RS256`, nhưng hệ thống có thể giới hạn cấu hình thực tế ở tập thuật toán nhỏ hơn khi OP và client đã thống nhất.

### Quy tắc xây dựng allowlist

- Chỉ chấp nhận thuật toán đã được cấu hình rõ cho issuer và loại token.
- Kiểm tra `alg` trong header thuộc allowlist trước khi xác minh; không chấp nhận `none` cho ID token.
- Ràng buộc thuật toán với loại khóa tương ứng; không dùng RSA public key như HMAC secret hoặc ngược lại.
- Không tự động hạ cấp sang thuật toán yếu hơn khi xác minh thất bại.
- Không dùng thuật toán chỉ vì thư viện mặc định cho phép; tắt những thuật toán không cần thiết.
- Cập nhật allowlist có kiểm soát khi OP thay đổi metadata hoặc chính sách mật mã.

## 5. Các lỗi algorithm confusion và key confusion

Một lỗi nghiêm trọng xảy ra khi ứng dụng lấy `alg` từ token rồi để thư viện xác minh theo bất kỳ thuật toán nào token yêu cầu. Kẻ tấn công có thể khai thác sự khác nhau giữa thuật toán bất đối xứng và đối xứng, hoặc cách ứng dụng sử dụng khóa, để làm cho chữ ký giả được chấp nhận.

### Nhầm RS256 với HS256

Với `RS256`, OP ký bằng private RSA key và client xác minh bằng public RSA key. Với `HS256`, cùng một secret được dùng để tạo và kiểm tra MAC. Nếu client vô tình lấy RSA public key làm HMAC secret khi token tự khai `HS256`, kẻ tấn công có thể tạo MAC bằng dữ liệu public đó trong một triển khai sai cấu hình.

Biện pháp phòng vệ là cố định thuật toán theo cấu hình tin cậy, ràng buộc thuật toán với loại khóa, không cho phép thư viện tự suy luận từ token và không dùng chung một cấu hình khóa cho các họ thuật toán không tương thích.

### Chấp nhận `alg: none`

`none` biểu thị JWS không có chữ ký. ID token OIDC phải được ký; client không được chấp nhận ID token không chữ ký. Từ chối rõ ràng `alg: none` ngay cả khi một thư viện tổng quát có hỗ trợ unsecured JWT cho mục đích khác.

### Tin khóa hoặc URL do token cung cấp

Không lấy khóa từ URL tùy ý trong header chưa xác minh như `jku` hoặc `x5u`, không chấp nhận khóa nhúng do bên gửi tự cung cấp làm trust anchor và không truy cập URL do `kid` tạo ra. Khóa xác minh phải được truy xuất từ JWKS gắn với issuer tin cậy hoặc được cấu hình ngoài băng theo mô hình triển khai.

## 6. Luân chuyển khóa và cache JWKS

OP cần thay khóa định kỳ hoặc khi khóa cũ có nguy cơ bị lộ. Client cần hỗ trợ luân chuyển khóa mà không chấp nhận khóa giả và không làm gián đoạn xác minh hợp lệ.

Một quy trình vận hành phổ biến:

1. OP công bố khóa công khai mới trong JWKS trước khi bắt đầu ký token bằng khóa mới.
2. Client tải và cache JWKS theo HTTP cache headers hoặc chính sách thời hạn được xác định.
3. OP chuyển sang ký bằng private key mới; trong giai đoạn chuyển tiếp, JWKS có thể chứa cả khóa cũ và khóa mới.
4. Khi client gặp `kid` chưa biết, client làm mới JWKS từ `jwks_uri` tin cậy một lần, có giới hạn tần suất.
5. Sau khi token ký bằng khóa mới được xác minh ổn định và thời hạn token cũ đã qua, OP có thể gỡ khóa cũ theo chính sách.

Client không nên tải JWKS lại cho mọi token vì gây tải không cần thiết. Ngược lại, cache vô thời hạn có thể khiến client không nhận ra khóa mới hoặc tiếp tục tin khóa đã bị thu hồi. Cần cân bằng TTL, cache headers, khả năng làm mới khi `kid` không tìm thấy và giới hạn chống DoS.

Khi `kid` không biết, chỉ thực hiện một lần refresh có kiểm soát; không cho phép mỗi token với `kid` ngẫu nhiên kích hoạt nhiều yêu cầu mạng. Nếu sau refresh vẫn không có khóa phù hợp, từ chối token và ghi nhận lỗi an toàn. Không bỏ qua xác minh hoặc dùng khóa cũ không phù hợp chỉ để tránh gián đoạn.

## 7. Xác minh chữ ký trong toàn bộ quy trình ID token

Chữ ký phải được kiểm tra trong bối cảnh OIDC đầy đủ. Một quy trình tổng quát:

1. Nhận ID token từ phản hồi token endpoint hoặc nơi được quy định trong OIDC flow.
2. Xác định issuer dự kiến từ cấu hình/giao dịch đã tin cậy; không lấy trust anchor từ token chưa xác minh.
3. Đọc header để biết `alg` và `kid`, sau đó kiểm tra thuật toán nằm trong allowlist.
4. Lấy khóa công khai phù hợp từ JWKS của issuer, kiểm tra thuộc tính khóa và xác minh JWS/JWE theo đúng profile.
5. Nếu chữ ký không hợp lệ, thuật toán không được phép, khóa không khớp hoặc giải mã thất bại, từ chối token.
6. Sau khi chữ ký hợp lệ, kiểm tra `iss` khớp chính xác issuer dự kiến.
7. Kiểm tra `aud` chứa client ID; kiểm tra `azp` theo quy tắc OIDC khi có nhiều audience hoặc claim này xuất hiện.
8. Kiểm tra `exp`, `iat`, `nonce` và các claim bắt buộc theo yêu cầu/luồng như `auth_time`, `at_hash` hoặc `c_hash` khi áp dụng.
9. Chỉ sau khi toàn bộ kiểm tra thành công mới sử dụng `sub` và các claim để tạo phiên hoặc ánh xạ tài khoản.

Thứ tự chi tiết giữa các kiểm tra có thể do thư viện OIDC thực hiện, nhưng không được sử dụng claim chưa xác minh để ra quyết định tin cậy. Có thể đọc header chưa xác minh để chọn ứng viên thuật toán/khóa trong một allowlist đã cấu hình; không được coi nội dung đó là bằng chứng xác thực.

### Vì sao chữ ký hợp lệ vẫn chưa đủ?

Một token có thể được ký hợp lệ bởi OP tin cậy nhưng phát hành cho client khác (`aud` không đúng), đã hết hạn (`exp`), đến từ issuer không mong đợi (`iss`) hoặc chứa nonce của một giao dịch khác. Chữ ký chỉ xác nhận token không bị thay đổi kể từ khi được ký bằng khóa tương ứng; các claim còn lại quyết định token có được dùng trong giao dịch hiện tại hay không.

ID token cũng không phải access token. Client xác minh ID token cho chính mình; resource server xác minh access token theo audience và chính sách API. Không gửi ID token đến API thay cho access token.

## 8. Ví dụ giả mã xác minh an toàn

Đoạn giả mã sau mô tả các ràng buộc quan trọng, không phụ thuộc thư viện hay ngôn ngữ cụ thể:

```text
verify_id_token(id_token, expected_issuer, client_id, transaction):
    metadata = trusted_metadata_for(expected_issuer)
    require metadata.issuer == expected_issuer

    header = parse_jose_header_without_trusting_it(id_token)
    require header.alg in configured_id_token_algorithm_allowlist
    require header.alg != "none"

    jwks = cached_jwks(metadata.jwks_uri)
    key = select_compatible_key(
        jwks,
        kid = header.kid,
        algorithm = header.alg,
        operation = "verify"
    )

    if key is missing:
        jwks = refresh_trusted_jwks_once(metadata.jwks_uri)
        key = select_compatible_key(jwks, header.kid, header.alg, "verify")

    require key is unique and compatible
    claims = jose_library_verify_signature(id_token, key, allowed_algorithms)

    require claims.iss == expected_issuer
    require client_id in claims.aud
    validate_azp_when_required(claims, client_id)
    require claims.exp is valid
    validate_iat_and_clock_skew(claims)
    validate_nonce_if_requested(claims, transaction.nonce)
    validate_other_oidc_claims_when_required(claims, transaction)

    return claims
```

Đây là logic khái niệm. Trong triển khai thật, nên dùng thư viện OIDC/JWT đã được kiểm chứng để xác minh JOSE, xử lý JWK, claim thời gian và các quy tắc đặc tả. Không tự viết hàm mật mã hoặc tự triển khai parser JWT nếu không có lý do chuyên môn và kiểm thử phù hợp.

## 9. Lỗi thường gặp và checklist

Các lỗi cần tránh:

- Chỉ Base64URL decode payload rồi tin claim mà không xác minh chữ ký.
- Cho phép thuật toán bất kỳ dựa trên `alg` trong header.
- Chấp nhận `alg: none` hoặc tự động hạ cấp khi chữ ký thất bại.
- Nhầm public key RSA với HMAC secret hoặc không ràng buộc thuật toán với loại khóa.
- Lấy JWKS từ URL do token chưa xác minh cung cấp.
- Dùng `kid` như một phần của đường dẫn hoặc truy vấn URL mà không kiểm soát.
- Không cập nhật JWKS khi OP luân chuyển khóa, hoặc tải JWKS liên tục khi gặp `kid` lạ.
- Xem chữ ký hợp lệ là đủ mà bỏ qua issuer, audience, thời hạn và nonce.
- Dùng ID token thay access token khi gọi API.

Trước khi đưa client OIDC vào môi trường thật, hãy xác nhận:

1. Issuer được cấu hình hoặc discovery từ nguồn tin cậy; `issuer` trong metadata khớp chính xác.
2. `jwks_uri` được lấy từ metadata tin cậy qua HTTPS và không bị thay bằng URL từ JWT header.
3. Thuật toán ký ID token có allowlist rõ; `alg: none` và thuật toán không được hỗ trợ bị từ chối.
4. Thuật toán và loại khóa tương thích; `kid`, `use`, `key_ops` và `alg` của JWK được kiểm tra khi có mặt.
5. Chữ ký được xác minh trên signing input nguyên gốc bằng thư viện JOSE đáng tin cậy.
6. JWKS có cache và quy trình refresh khi `kid` mới xuất hiện; refresh có giới hạn tần suất.
7. Khóa cũ/mới được xử lý theo quy trình rotation có giai đoạn chuyển tiếp.
8. Sau chữ ký, client kiểm tra `iss`, `aud`, `azp` khi cần, `exp`, `iat`, `nonce` và các claim OIDC theo yêu cầu.
9. ID token ký và mã hóa được xử lý đúng thứ tự; giải mã không thay thế xác minh chữ ký.
10. Kiểm thử token sai chữ ký, `alg: none`, thuật toán ngoài allowlist, sai loại khóa, `kid` lạ, issuer sai, audience sai, nonce sai và token hết hạn.

Chữ ký ID token chỉ đáng tin khi thuật toán được giới hạn rõ ràng và khóa xác minh đến từ issuer đã tin cậy. Kết hợp allowlist thuật toán, chọn khóa đúng từ JWKS, xác minh chữ ký và kiểm tra claim OIDC giúp client tránh token giả, thuật toán nhầm lẫn và việc sử dụng token hợp lệ sai ngữ cảnh trên mọi nền tảng.
