# Không coi giải mã payload là xác minh hợp lệ

ID token của OpenID Connect (OIDC) thường có định dạng JWT. Một client có thể tách JWT thành header và payload rồi giải mã Base64URL để đọc các claim như `sub`, `email`, `iss` hoặc `exp`. Thao tác này chỉ giúp **đọc nội dung**. Nó không chứng minh token được phát hành bởi OpenID Provider đáng tin cậy, không chứng minh chữ ký hợp lệ, không chứng minh token được phát hành cho client hiện tại và cũng không chứng minh token còn hiệu lực.

Một kẻ tấn công có thể tự tạo JWT với payload `{"sub":"admin","role":"administrator"}` rồi mã hóa Base64URL thành một chuỗi có cấu trúc giống JWT. Nếu ứng dụng chỉ giải mã payload và tin claim, kẻ tấn công có thể giả mạo danh tính hoặc quyền. Ngay cả JWT có chữ ký cũng chỉ đáng tin sau khi client xác minh chữ ký bằng khóa thuộc issuer đã tin cậy và kiểm tra đầy đủ các claim theo OIDC.

Với OIDC Authorization Code Flow, ID token được trả về tại token endpoint sau khi client đổi authorization code. Client phải xác minh ID token trước khi dùng nó để thiết lập danh tính hoặc tạo phiên đăng nhập. Quy trình này áp dụng chung cho web, SPA, mobile và các dịch vụ; không phụ thuộc ngôn ngữ lập trình hay framework.

## Đọc JWT khác với xác minh JWT

Một JWT dạng JWS compact thường có ba phần, ngăn cách bằng dấu chấm:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

- **Header** mô tả loại token và thuật toán bảo vệ, thường có `alg` và có thể có `kid`.
- **Payload** chứa các claim như `iss`, `sub`, `aud`, `exp`, `iat`, `nonce`.
- **Signature** được tạo trên phần header và payload đã mã hóa theo thuật toán được chọn. Client xác minh chữ ký bằng khóa phù hợp.

Base64URL là phép mã hóa biểu diễn có thể đảo ngược, không phải mã hóa bí mật. Bất kỳ ai có JWT đều có thể đọc header và payload của JWS mà không cần khóa ký. Chữ ký số giúp phát hiện nội dung bị sửa và xác nhận token được tạo bởi bên nắm giữ khóa ký tương ứng; chữ ký không che nội dung.

| Thao tác | Điều có thể kết luận | Điều chưa thể kết luận |
| --- | --- | --- |
| Tách JWT thành ba phần | Chuỗi có cấu trúc giống JWS compact. | Token có chữ ký hợp lệ hoặc do issuer đáng tin cậy phát hành. |
| Giải mã header/payload | Có thể đọc các trường được mã hóa Base64URL. | Claim là đúng, không bị sửa hoặc dành cho ứng dụng hiện tại. |
| Kiểm tra JSON và kiểu dữ liệu | Payload có thể được phân tích theo cấu trúc dự kiến. | Token chưa hết hạn hoặc có quyền truy cập API. |
| Xác minh chữ ký bằng khóa tin cậy | Header/payload khớp chữ ký theo thuật toán và khóa đã xác minh. | Token tự động hợp lệ cho mọi ứng dụng, mọi API hoặc mọi mục đích. |
| Xác minh chữ ký và toàn bộ claim OIDC | Token đáp ứng các điều kiện xác thực đã cấu hình cho client. | Người dùng có quyền trên mọi tài nguyên nghiệp vụ. |

Vì vậy, không dùng `decode`, `parse` hoặc `base64url_decode` như một bước xác thực. Cần một thư viện JWT/OIDC có khả năng xác minh chữ ký và áp dụng đúng quy tắc OIDC, hoặc một triển khai tương đương đã được kiểm chứng. Tránh tự viết bộ xác minh JWT tối giản chỉ để đọc vài claim.

## ID token được xác minh trong ngữ cảnh nào?

ID token là thông điệp xác thực dành cho OIDC client. Nó cho client biết issuer đã xác thực subject nào và phát hành kết quả cho client nào. Do đó, tính hợp lệ luôn gắn với ngữ cảnh cụ thể:

- **Issuer:** client phải biết trước OpenID Provider nào được tin cậy. Không chọn issuer chỉ dựa vào claim `iss` chưa xác minh.
- **Client:** ID token phải có audience chứa `client_id` của client đang xác minh.
- **Giao dịch:** nếu authorization request gửi `nonce`, ID token phải chứa nonce khớp với giao dịch đó.
- **Thời gian:** token phải còn hạn và các yêu cầu về độ mới của lần xác thực phải được đáp ứng.
- **Thuật toán và khóa:** chữ ký phải hợp lệ theo thuật toán được cho phép và khóa thuộc issuer đã tin cậy.

Một ID token hợp lệ cho ứng dụng A không mặc nhiên hợp lệ cho ứng dụng B. Một token có chữ ký hợp lệ nhưng `aud` không chứa client hiện tại phải bị từ chối. Tương tự, token từ issuer khác, token đã hết hạn hoặc token có nonce sai không được dùng để đăng nhập.

## Quy trình xác minh ID token

Trong Authorization Code Flow, client nhận ID token từ token endpoint. Quy trình xác minh nên theo thứ tự có kiểm soát, kết hợp metadata issuer, khóa công khai và các giá trị của transaction đã lưu.

```mermaid
flowchart TD
    A[Nhận ID token từ token endpoint] --> B{Token có được mã hóa?}
    B -- Có --> C[Giải mã bằng khóa riêng đã cấu hình]
    B -- Không --> D[Đọc cấu trúc JWT an toàn]
    C --> D
    D --> E[Kiểm tra thuật toán và chọn khóa từ JWKS tin cậy]
    E --> F{Chữ ký hợp lệ?}
    F -- Không --> X[Từ chối token]
    F -- Có --> G[Kiểm tra iss và aud]
    G --> H[Kiểm tra exp, iat và điều kiện thời gian]
    H --> I[Kiểm tra nonce và điều kiện xác thực được yêu cầu]
    I --> J{Tất cả điều kiện đạt?}
    J -- Không --> X
    J -- Có --> K[Chấp nhận danh tính và tạo phiên ứng dụng]
```

Các bước chính:

1. **Lấy issuer từ cấu hình tin cậy.** Issuer nên được khai báo qua onboarding hoặc cấu hình quản trị. Nếu dùng OIDC Discovery, client tải metadata qua HTTPS từ issuer đã được xác minh và kiểm tra giá trị `issuer` trong tài liệu khớp chính xác với cấu hình.
2. **Xử lý mã hóa nếu có.** ID token có thể được mã hóa theo thuật toán đã đăng ký. Nếu nhận JWE, client giải mã bằng khóa riêng đã cấu hình; với token lồng JWS bên trong JWE, tiếp tục xác minh chữ ký của JWS. Giải mã JWE không thay thế xác minh chữ ký và claim.
3. **Phân tích token nghiêm ngặt.** Kiểm tra cấu trúc, số phần, kiểu dữ liệu và header theo định dạng được hỗ trợ. Từ chối cấu trúc không hợp lệ, trường bắt buộc vắng mặt hoặc giá trị không đúng kiểu.
4. **Chọn thuật toán được phép.** Dùng allowlist thuật toán đã cấu hình theo client/provider và profile. Không để token tự quyết định thuật toán ngoài allowlist; từ chối `alg=none` và các thuật toán không được chấp nhận.
5. **Lấy khóa từ JWKS của issuer tin cậy.** Dùng `jwks_uri` trong metadata đã xác minh. Chọn khóa phù hợp theo `kid`, loại khóa, mục đích sử dụng và thuật toán. Sau đó xác minh chữ ký trên đúng bytes header/payload theo JWS.
6. **Kiểm tra issuer và audience.** Claim `iss` phải khớp chính xác issuer đã cấu hình. Claim `aud` phải chứa `client_id` của ứng dụng hiện tại. Nếu có nhiều audience, xử lý `azp` theo quy tắc OIDC; nếu `azp` xuất hiện, kiểm tra nó khớp client hiện tại.
7. **Kiểm tra thời gian.** `exp` phải ở tương lai. `iat` phải hợp lý theo chính sách về độ mới và sai lệch đồng hồ. Nếu token có `nbf`, chỉ chấp nhận sau thời điểm hiệu lực. Clock skew chỉ nên nhỏ và được cấu hình rõ.
8. **Kiểm tra nonce và điều kiện xác thực.** Nếu authorization request đã gửi nonce, claim `nonce` phải khớp với giá trị được lưu cho transaction. Nếu có `max_age`, kiểm tra `auth_time`; nếu có yêu cầu mức xác thực, đánh giá `acr` theo profile đã thống nhất.
9. **Kiểm tra subject và claim phụ thuộc.** `sub` phải là định danh subject hợp lệ. Nếu gọi UserInfo, `sub` trả về phải khớp `sub` trong ID token. Chỉ sử dụng claim tùy chọn như email hoặc vai trò theo hợp đồng và trạng thái xác minh tương ứng.
10. **Chỉ tạo phiên sau khi tất cả kiểm tra bắt buộc thành công.** Nếu bất kỳ bước bắt buộc nào thất bại, từ chối ID token và không thiết lập phiên dựa trên token đó.

## Xác minh chữ ký bằng JWKS đúng cách

OpenID Provider thường công bố khóa công khai qua JSON Web Key Set (JWKS). Discovery metadata cung cấp `jwks_uri`; client tải JWKS qua HTTPS và dùng khóa phù hợp để xác minh chữ ký ID token.

Ví dụ metadata rút gọn:

```json
{
  "issuer": "https://id.example.com",
  "authorization_endpoint": "https://id.example.com/authorize",
  "token_endpoint": "https://id.example.com/token",
  "jwks_uri": "https://id.example.com/.well-known/jwks.json"
}
```

Ví dụ một public JWK trong JWKS:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "key-2026-01",
      "alg": "RS256",
      "n": "PUBLIC_MODULUS_VALUE",
      "e": "AQAB"
    }
  ]
}
```

Các giá trị trên chỉ minh họa cấu trúc. JWKS chỉ đáng tin khi lấy từ `jwks_uri` gắn với issuer đã được xác minh. Trường `kid` trong JWT header chỉ giúp chọn một khóa trong tập khóa tin cậy; nó không tự chứng minh nguồn gốc token.

Các nguyên tắc chọn và sử dụng khóa:

- Chỉ tải JWKS từ URI trong metadata issuer đã xác minh hoặc từ cấu hình tin cậy được quản trị.
- Không tải khóa từ `jku`, `x5u` hoặc URL tùy ý trong JWT header nếu chưa có cơ chế tin cậy được định nghĩa rõ. Nếu client tự tải URL do token cung cấp, có thể tạo lỗ hổng SSRF hoặc xác minh bằng khóa của kẻ tấn công.
- Chọn khóa phù hợp với `kid`, `kty`, `use`, `key_ops` và `alg` nếu các trường này có mặt; không dùng nhầm khóa mã hóa làm khóa xác minh chữ ký.
- Chỉ cho phép thuật toán đã được cấu hình và tương thích với khóa. Không lấy thuật toán từ header rồi chấp nhận vô điều kiện.
- Cache JWKS có thời hạn. Khi gặp `kid` chưa biết, có thể tải lại JWKS một lần theo chính sách cache/rotation rồi xác minh lại; nếu vẫn không tìm thấy khóa phù hợp, từ chối token.
- Không chấp nhận chữ ký không hợp lệ chỉ vì endpoint JWKS tạm thời không truy cập được. Có thể dùng khóa cache còn hiệu lực theo chính sách; nếu không thể xác minh thì fail closed.
- Hỗ trợ key rotation: issuer có thể công bố đồng thời khóa cũ và khóa mới trong thời gian chuyển tiếp. Client không nên ghim cứng một `kid` duy nhất nếu provider có quy trình luân chuyển khóa.

Với hệ thống nhiều issuer hoặc tenant, cache metadata/JWKS phải tách theo issuer. Không sử dụng khóa đã tải từ issuer A để xác minh token của issuer B chỉ vì hai bên dùng cùng thuật toán hoặc cùng giá trị `kid`.

## Allowlist thuật toán và chống nhầm lẫn JWT

Header JWT là dữ liệu do bên phát hành token cung cấp. Client có thể đọc `alg`, `kid`, `typ` hoặc các trường khác trước khi xác minh, nhưng không được coi chúng là chỉ thị đáng tin cậy. Cấu hình của client mới là nguồn quyết định thuật toán nào được chấp nhận.

Một số lỗi thuật toán phổ biến:

- Chấp nhận `alg=none`, khiến token không có chữ ký nhưng vẫn được ứng dụng tin.
- Cho phép token tự chọn thuật toán mà client chưa cấu hình.
- Dùng nhầm khóa đối xứng và khóa bất đối xứng, dẫn đến algorithm confusion.
- Dùng cùng một validator cho ID token và access token dù audience, claim và mục đích khác nhau.
- Chấp nhận token có chữ ký hợp lệ nhưng không kiểm tra issuer hoặc audience.

Client nên cấu hình rõ thuật toán ký ID token đã thỏa thuận khi đăng ký client hoặc theo profile triển khai. Các thuật toán phổ biến có thể gồm RS256, PS256 hoặc ES256 tùy khả năng provider và chính sách. Không nên chọn thuật toán chỉ vì nó xuất hiện trong header. Nếu provider đổi thuật toán, thay đổi phải được kiểm soát qua metadata/cấu hình và allowlist.

`typ` có thể giúp phân biệt loại JWT khi profile quy định, nhưng không nên tự giả định mọi ID token đều phải có cùng một giá trị header nếu đặc tả không yêu cầu. Quan trọng hơn, dùng validator theo đúng ngữ cảnh OIDC: issuer, audience, claim bắt buộc, thời hạn, nonce và khóa của issuer. Không tái sử dụng validator của access token cho ID token hoặc ngược lại.

## Kiểm tra các claim OIDC

Chữ ký hợp lệ mới chỉ xác nhận nội dung token không bị sửa kể từ khi được ký bởi bên giữ khóa. Client còn phải kiểm tra các claim để xác định token có dành cho giao dịch hiện tại hay không.

| Claim | Kiểm tra |
| --- | --- |
| `iss` | Bắt buộc khớp chính xác issuer đã cấu hình và metadata tin cậy. Không tự bỏ path, đổi host alias hoặc chuẩn hóa chuỗi tùy ý. |
| `sub` | Định danh subject trong phạm vi issuer. Phải có giá trị hợp lệ; dùng cặp `(iss, sub)` để liên kết tài khoản. |
| `aud` | Phải chứa `client_id` của client hiện tại. Có thể là một chuỗi hoặc danh sách audience. |
| `exp` | Thời điểm hết hạn. Token không còn hợp lệ sau thời điểm này, có thể xét clock skew nhỏ theo policy. |
| `iat` | Thời điểm phát hành. Kiểm tra kiểu dữ liệu và độ hợp lý theo thời gian hiện tại, chính sách token age và sai lệch đồng hồ. |
| `nonce` | Nếu request có gửi nonce, token phải có nonce khớp chính xác với transaction đã lưu. |
| `azp` | Nếu có, phải khớp `client_id`. Khi có nhiều audience, client nên kiểm tra `azp` theo quy tắc OIDC. |
| `auth_time` | Kiểm tra khi client yêu cầu `max_age` hoặc cần bảo đảm lần xác thực đủ mới. |
| `acr` | Chỉ chấp nhận mức/ngữ cảnh xác thực đáp ứng profile hoặc policy đã thỏa thuận với provider. |
| `amr` | Có thể cung cấp phương thức xác thực, nhưng ý nghĩa và mức bảo đảm cần được xác định theo provider/profile. |
| `at_hash`, `c_hash` | Kiểm tra khi flow/profile có quy định và claim được phát hành; không áp dụng máy móc như điều kiện bắt buộc cho mọi Code Flow. |

Không phải claim nào cũng xuất hiện trong mọi ID token. `iss`, `sub`, `aud`, `exp` và `iat` là các claim cốt lõi của ID token. `nonce`, `auth_time`, `acr`, `amr`, `azp` và các claim hồ sơ có điều kiện hoặc phụ thuộc yêu cầu/profile. Client cần phân biệt điều kiện bắt buộc của OIDC với claim tùy chọn và policy của tổ chức.

### Issuer và subject

`sub` chỉ có ý nghĩa trong phạm vi `iss`. Hai provider có thể cùng phát hành `sub` là `12345` cho hai người khác nhau. Một provider cũng có thể dùng pairwise subject, khiến cùng một người có subject khác nhau ở các client hoặc sector. Vì vậy, khóa liên kết tài khoản nên là cặp `(iss, sub)`, không phải riêng `sub`, email hoặc tên hiển thị.

Không tự động gộp tài khoản chỉ vì email trong ID token trùng với email nội bộ. Email có thể chưa xác minh, thay đổi hoặc được tái sử dụng theo chính sách provider. Nếu cần dùng email, kiểm tra `email_verified` và áp dụng quy trình liên kết tài khoản có xác minh phù hợp.

### Audience và authorized party

`aud` xác định đối tượng nhận ID token. Client phải kiểm tra `aud` chứa đúng `client_id` của mình. Nếu token có nhiều audience, client nên kiểm tra `azp`; nếu `azp` xuất hiện, giá trị cần khớp client hiện tại. Không chấp nhận token chỉ vì `aud` có chứa một API hoặc một client khác.

Kiểm tra audience giúp chống token substitution và cross-client confusion. Token được phát hành cho ứng dụng A không được dùng để đăng nhập vào ứng dụng B chỉ vì cả hai ứng dụng tin cùng issuer.

### Thời gian và độ mới của xác thực

Client phải từ chối token đã hết hạn theo `exp`. `iat` giúp đánh giá token được phát hành vào thời điểm nào và có quá cũ theo policy hay không. Nếu `nbf` có mặt theo profile JWT được dùng, không chấp nhận token trước thời điểm bắt đầu hiệu lực.

Có thể cấu hình clock skew nhỏ để xử lý sai lệch đồng hồ giữa các hệ thống, nhưng không dùng khoảng sai lệch lớn để kéo dài thời hạn token. Đồng hồ của các máy chủ nên được đồng bộ bằng cơ chế thời gian tin cậy.

Nếu client gửi `max_age`, provider cần cung cấp `auth_time` để client xác minh lần xác thực có đủ mới. Nếu ứng dụng yêu cầu một mức xác thực thông qua `acr_values`, cần kiểm tra claim `acr` theo profile và quy ước với provider; không coi việc gửi tham số yêu cầu là bằng chứng mức đó đã được đáp ứng.

### Nonce và liên kết giao dịch

Client tạo nonce ngẫu nhiên cho từng authorization request OIDC, lưu nó gắn với transaction và so sánh với claim `nonce` trong ID token. Nếu request đã gửi nonce mà token thiếu hoặc có giá trị khác, phải từ chối token.

Nonce giúp phát hiện ID token bị phát lại hoặc bị gắn nhầm với giao dịch khác. Nó không thay thế `state`, PKCE hoặc chữ ký. Client vẫn phải kiểm tra state ở callback, code verifier ở token exchange và chữ ký/claim của ID token sau khi nhận token.

## ID token có chữ ký và ID token được mã hóa

OIDC ID token thường là JWT ký bằng JWS. Provider và client cũng có thể cấu hình mã hóa JWE theo khả năng đã đăng ký. JWS bảo vệ tính toàn vẹn và nguồn gốc theo khóa ký; JWE bảo vệ tính bí mật đối với bên không có khóa giải mã.

| Dạng token | Đặc điểm | Cách xử lý |
| --- | --- | --- |
| JWS compact | Thường có ba phần; payload có thể đọc được. | Xác minh chữ ký bằng khóa công khai tin cậy, rồi kiểm tra claim. |
| JWE compact | Có năm phần; nội dung được mã hóa. | Giải mã bằng khóa riêng đã cấu hình; tiếp tục xử lý nội dung bên trong theo profile. |
| Nested JWT (JWS bên trong JWE) | Token được ký rồi mã hóa. | Giải mã lớp ngoài, sau đó xác minh chữ ký JWS bên trong và kiểm tra claim. |

Không nhầm giải mã với xác minh. Giải mã JWE cho biết client có thể đọc nội dung; nếu token lồng có chữ ký, client vẫn cần xác minh chữ ký. Với ID token được ký rồi mã hóa theo OIDC, cả hai bước đều cần được thực hiện theo thuật toán đã đăng ký.

## Phân biệt xác minh ID token và kiểm tra access token

ID token và access token có mục đích khác nhau nên quy tắc xác minh cũng khác nhau.

| Tiêu chí | ID token | Access token |
| --- | --- | --- |
| Bên tiêu thụ | OIDC client | Resource server/API |
| Audience | `client_id` của OIDC client | Resource/API đích |
| Mục đích | Xác nhận kết quả xác thực và subject | Cấp quyền truy cập tài nguyên theo grant |
| Claim chính | `iss`, `sub`, `aud`, `exp`, `iat`, nonce nếu có | Theo profile access token/API; có thể gồm scope, client, subject, audience |
| Định dạng | JWT theo OIDC, có thể được mã hóa | Có thể opaque hoặc JWT; OAuth không bắt buộc JWT |
| Cách xác minh | Theo OIDC Core và profile đã đăng ký | Theo hợp đồng token của API, có thể dùng JWT validation hoặc introspection |

Không gửi ID token đến API thay access token. API không nên chấp nhận ID token chỉ vì chữ ký hợp lệ, bởi token có audience và mục đích dành cho client. Tương tự, OIDC client không được dùng một access token bất kỳ để kết luận người dùng đã đăng nhập. Access token có thể opaque, dành cho API khác hoặc đại diện cho workload trong Client Credentials Flow.

Ngay cả khi access token là JWT và có claim `sub`, resource server vẫn phải xác minh theo profile của API: issuer, audience, chữ ký, thời hạn, scope/entitlement và quyền trên tài nguyên. Quy tắc xác minh ID token không thể sao chép nguyên xi sang access token.

## Xử lý JWKS cache và key rotation

OpenID Provider có thể xoay khóa ký định kỳ hoặc khi khóa cũ bị nghi lộ. JWKS có thể chứa nhiều khóa trong giai đoạn chuyển tiếp. Client cần cache hợp lý để giảm tải, nhưng cũng phải nhận biết khóa mới.

Quy trình gợi ý khi gặp `kid` chưa có trong cache:

1. Kiểm tra token header có cấu trúc hợp lệ và thuật toán nằm trong allowlist.
2. Tải lại JWKS từ URI đã xác minh nếu cache đã cũ hoặc `kid` chưa được tìm thấy.
3. Chọn khóa phù hợp với `kid`, `kty`, `use`, `key_ops` và thuật toán.
4. Thử xác minh chữ ký bằng khóa phù hợp.
5. Nếu không có khóa phù hợp hoặc chữ ký sai, từ chối token và ghi nhận lỗi không nhạy cảm.

Không tải JWKS liên tục theo mỗi token sai vì có thể tạo DoS. Giới hạn tần suất refresh, dùng cache header/TTL, và tránh retry vô hạn. Nếu issuer thay đổi `jwks_uri`, thay đổi phải đến từ metadata của issuer đã xác minh và theo quy trình cache/rotation an toàn.

## Khi xác minh thất bại: fail closed

Một số lỗi phải khiến client từ chối ID token:

- JWT sai cấu trúc, sai kiểu dữ liệu hoặc thiếu claim bắt buộc.
- Thuật toán không nằm trong allowlist hoặc là `none`.
- Không tìm thấy khóa tin cậy phù hợp, chữ ký sai hoặc khóa không dành cho mục đích ký.
- `iss` không khớp issuer được cấu hình.
- `aud` không chứa client hiện tại hoặc `azp` không hợp lệ.
- `exp` đã qua, `iat` không hợp lý hoặc token chưa đến `nbf` nếu áp dụng.
- Nonce thiếu hoặc không khớp khi request đã gửi nonce.
- `auth_time` quá cũ khi client yêu cầu xác thực mới.
- `acr` không đạt mức yêu cầu theo policy đã thống nhất.
- UserInfo trả `sub` khác với ID token đã xác minh.

Fail closed nghĩa là không tạo phiên và không sử dụng claim từ token thất bại. Không hạ cấp sang giải mã payload, không bỏ qua issuer/audience, không chấp nhận chữ ký sai và không dùng khóa tùy ý chỉ để đăng nhập tiếp được.

Nếu lỗi do JWKS tạm thời không truy cập được, client có thể dùng khóa cache còn hiệu lực theo policy hoặc báo lỗi tạm thời. Nếu không có khóa tin cậy để xác minh, token vẫn phải bị từ chối. Nếu token hết hạn, yêu cầu đăng nhập lại hoặc thực hiện luồng xác thực mới theo chính sách; không kéo dài hiệu lực bằng cách tự sửa claim.

## Logging và bảo vệ dữ liệu token

ID token chứa thông tin xác thực và có thể chứa PII. Không ghi toàn bộ token hoặc payload vào log chỉ để tiện debug.

- Không log ID token, access token, refresh token, authorization code, code verifier, nonce hoặc cookie/session credential.
- Không đưa token vào URL, query string, analytics, crash report hoặc thông báo lỗi cho người dùng.
- Dùng correlation ID riêng để liên kết các bước đăng nhập; có thể log kết quả kiểm tra như `signature_valid=false`, `issuer_match=true` mà không ghi giá trị token.
- Hạn chế quyền đọc log và transaction store; đặt thời hạn lưu phù hợp.
- Khi cần điều tra, ghi issuer alias, client ID, thời điểm, `kid` không nhạy cảm, loại lỗi và correlation ID.
- Bảo vệ token ở nơi lưu trữ theo kiến trúc. Với web có backend, ưu tiên giữ token phía server và dùng cookie phiên bảo mật; với public client, giảm thời gian lưu token và hạn chế XSS.

## Ví dụ: vì sao chỉ decode payload là nguy hiểm?

Giả sử ứng dụng nhận một chuỗi có cấu trúc JWT và giải mã payload thành:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-123",
  "aud": "order-portal",
  "exp": 1999999999,
  "role": "administrator"
}
```

Nếu ứng dụng chỉ đọc `sub` và `role`, nó có thể tạo phiên quản trị cho một token giả. Các claim trông hợp lý không chứng minh token được issuer ký. Một kẻ tấn công có thể tự tạo payload như trên, thay đổi role, rồi mã hóa Base64URL để tạo chuỗi có hình dạng JWT.

Client đúng phải lấy khóa công khai từ JWKS của issuer đã tin cậy, xác minh chữ ký, kiểm tra `iss` chính xác, `aud` có chứa `client_id`, thời hạn `exp`, `iat` và nonce nếu có. Nếu token được ký bằng khóa không nằm trong JWKS tin cậy hoặc chữ ký không khớp, client từ chối dù payload có vẻ hợp lệ.

Claim `role` cũng không mặc nhiên là claim chuẩn OIDC. Nếu ứng dụng dùng claim riêng để quyết định vai trò, phải có hợp đồng rõ với provider, kiểm tra nguồn gốc và quy tắc cập nhật; đồng thời áp dụng authorization policy ở phía ứng dụng/API. Không coi một chuỗi `role=administrator` trong payload đã giải mã là quyền thực tế.

## Áp dụng cho web, SPA và mobile

| Loại ứng dụng | Nơi xác minh và lưu trữ | Điểm cần chú ý |
| --- | --- | --- |
| **Web có backend** | Backend đổi code, xác minh ID token và tạo phiên server-side. | Giữ token phía server khi có thể; cookie phiên `Secure`, `HttpOnly`, `SameSite` phù hợp; bảo vệ CSRF và không log token. |
| **SPA** | Client chạy trong trình duyệt, dùng thư viện OIDC đã được kiểm chứng; có thể dùng BFF để backend xử lý token. | Public client không có secret; dùng PKCE; giảm nguy cơ XSS; không coi việc decode JWT trong UI là xác minh cho API. |
| **Mobile native** | Ứng dụng dùng trình duyệt hệ thống và Authorization Code + PKCE; xác minh ID token bằng thư viện phù hợp. | Không nhúng client secret; lưu credential trong kho bảo mật của hệ điều hành; khóa/metadata phải gắn với issuer đã cấu hình. |
| **Dịch vụ/backend** | Thành phần đóng vai OIDC client xác minh ID token nếu thực sự thực hiện đăng nhập hoặc nhận kết quả OIDC. | Không nhầm ID token với access token workload; xác minh issuer, audience và transaction trước khi tin subject. |

Một API nhận access token phải tự xác minh access token theo audience và profile của API. Việc frontend đã xác minh ID token không cho phép API bỏ qua xác minh access token. Mỗi ranh giới tin cậy phải kiểm tra credential mà nó được thiết kế để nhận.

## Bảng kiểm kiểm thử xác minh ID token

Trước khi đưa OIDC vào production, cần kiểm thử cả trường hợp hợp lệ và token giả mạo/sai ngữ cảnh:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| ID token hợp lệ, chữ ký và claim đúng | Chấp nhận sau khi hoàn tất toàn bộ kiểm tra OIDC. |
| Payload bị sửa nhưng giữ chữ ký cũ | Chữ ký thất bại; từ chối token. |
| JWT tự tạo với `alg=none` | Từ chối theo allowlist thuật toán. |
| Token ký bằng khóa không thuộc issuer | Không tìm thấy khóa tin cậy hoặc chữ ký sai; từ chối. |
| `kid` chưa có trong cache nhưng có trong JWKS mới | Refresh JWKS có kiểm soát rồi xác minh lại. |
| `kid` không tồn tại trong JWKS sau refresh | Từ chối token. |
| `iss` sai hoặc issuer gần giống | Từ chối vì issuer không khớp chính xác. |
| `aud` không chứa client_id | Từ chối token. |
| Có nhiều audience và `azp` không khớp | Từ chối theo quy tắc OIDC áp dụng. |
| `exp` đã qua | Từ chối token. |
| `iat` nằm ngoài giới hạn policy | Từ chối hoặc xử lý theo profile đã định nghĩa; không bỏ qua bất thường. |
| Nonce khác transaction | Từ chối token và không tạo phiên. |
| Có `max_age` nhưng `auth_time` quá cũ | Từ chối hoặc yêu cầu xác thực lại. |
| UserInfo `sub` khác ID token `sub` | Không ghép thông tin hồ sơ; báo lỗi an toàn. |
| ID token được gửi đến API thay access token | API từ chối do token type/audience/profile không phù hợp. |
| JWKS endpoint tạm thời không truy cập được và không có khóa cache hợp lệ | Không chấp nhận token chưa xác minh; trả lỗi tạm thời. |

Kiểm thử cần xác nhận client không tạo session trước khi xác minh hoàn tất, không có fallback decode-only, và không ghi token vào log khi kiểm thử thất bại.

## Những lỗi thiết kế thường gặp

- **Chỉ giải mã Base64URL rồi tin claim.** Decode không xác minh chữ ký hoặc nguồn phát hành. Phải xác minh bằng khóa issuer tin cậy.
- **Chấp nhận mọi thuật toán trong header.** Cấu hình allowlist; từ chối `none` và thuật toán không được phê duyệt.
- **Tin `kid` hoặc `jku` do token cung cấp.** `kid` chỉ chọn khóa trong JWKS tin cậy; không tải khóa từ URL không xác minh.
- **Bỏ qua `iss` hoặc `aud`.** Token có chữ ký hợp lệ vẫn có thể đến từ issuer khác hoặc dành cho client khác.
- **Không kiểm tra nonce.** Nếu authorization request gửi nonce, ID token phải có nonce khớp với transaction.
- **Dùng validator access token cho ID token.** Hai token có audience, mục đích và claim khác nhau; cần validation rules riêng.
- **Dùng email hoặc role chưa xác minh làm định danh/quyền.** Dùng `(iss, sub)` để liên kết danh tính; claim riêng phải có hợp đồng và policy.
- **Chấp nhận token khi JWKS lỗi.** Nếu không có khóa tin cậy để xác minh, phải từ chối thay vì bỏ qua chữ ký.
- **Tạo phiên trước khi xác minh xong.** Chỉ tạo phiên sau khi chữ ký và mọi claim bắt buộc đều hợp lệ.
- **Ghi token/payload vào log.** Dùng correlation ID và kết quả kiểm tra không nhạy cảm.

Giải mã payload chỉ giúp đọc claim; xác minh ID token đòi hỏi kiểm tra chữ ký bằng khóa của issuer đã tin cậy, thuật toán được cho phép, issuer, audience, thời hạn, nonce và các điều kiện OIDC liên quan. Chỉ sau khi mọi kiểm tra bắt buộc thành công, client mới được sử dụng subject để thiết lập phiên. Cách tiếp cận này ngăn token giả, token dành cho client khác và token bị phát lại, đồng thời giữ ranh giới rõ ràng giữa xác thực OIDC và ủy quyền API của OAuth 2.0.
