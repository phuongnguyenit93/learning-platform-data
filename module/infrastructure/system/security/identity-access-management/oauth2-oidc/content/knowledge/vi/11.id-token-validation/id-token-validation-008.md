# At_hash và c_hash khi luồng hoặc profile yêu cầu

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Xác minh ID token**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực; tìm hiểu authorization code, PKCE, scope, access token và ID token; xác minh token, quản lý phiên, consent, refresh và thu hồi; phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Trong OpenID Connect (OIDC), ID Token là JWT do OpenID Provider (OP) phát hành để RP xác minh kết quả xác thực. Một số luồng OIDC có thể trả ID Token cùng với authorization code hoặc access token ngay tại Authorization Endpoint. Khi đó, RP cần bảo đảm ID Token và giá trị đi kèm thuộc cùng một phản hồi, không bị tráo từ các giao dịch khác. OIDC định nghĩa hai claim hash phục vụ việc liên kết này: **`c_hash`** cho authorization code và **`at_hash`** cho access token.

Hai claim này là một phần của nội dung ID Token đã được ký. Chúng cho phép RP tính lại giá trị băm từ code hoặc access token nhận trong cùng response rồi so sánh với claim. Khi luồng hoặc profile bảo mật yêu cầu claim phải có, việc thiếu claim là lỗi xác minh; khi claim xuất hiện, RP phải kiểm tra nó theo quy tắc tương ứng. Không được coi sự hiện diện của claim là bằng chứng đủ để tin cậy token nếu chữ ký và các claim chuẩn khác chưa được xác minh.

Sau bài học, người học có thể:

- Giải thích `at_hash` và `c_hash` ràng buộc ID Token với access token hoặc authorization code như thế nào.
- Xác định trường hợp OIDC Core yêu cầu các claim này trong Authorization Endpoint response.
- Tính giá trị hash theo thuật toán băm tương ứng với JWS `alg` của ID Token.
- Xác minh claim khi bắt buộc hoặc khi claim xuất hiện trong token.
- Phân biệt vai trò của `at_hash`/`c_hash` với chữ ký JWT, `nonce`, `state` và PKCE.
- Xử lý an toàn trường hợp claim thiếu, không khớp hoặc không thể xác định thuật toán.

## Vì sao cần liên kết ID Token với code và access token?

ID Token, authorization code và access token có thể được truyền qua các kênh khác nhau. ID Token là JWT có chữ ký; code và access token là các giá trị riêng do OP/authorization server phát hành. Nếu một client nhận ID Token của giao dịch A nhưng vô tình ghép với code hoặc access token của giao dịch B, client có thể xử lý các thành phần không thuộc cùng một kết quả authorization.

`c_hash` và `at_hash` tạo ra một mối liên hệ mật mã giữa ID Token với giá trị tương ứng trong cùng authorization response:

- `c_hash` là giá trị hash của authorization code. RP dùng nó để xác minh code nhận được khớp với code mà ID Token đã ràng buộc.
- `at_hash` là giá trị hash của access token. RP dùng nó để xác minh access token nhận được khớp với token mà ID Token đã ràng buộc.

Vì các claim nằm trong payload được bảo vệ bởi chữ ký ID Token, một bên không thể thay code/access token rồi tự sửa claim hash mà vẫn giữ được chữ ký hợp lệ của OP. Cơ chế này giúp phát hiện việc tráo hoặc ghép nhầm các thành phần của authorization response.

Hai claim không mã hóa code hoặc access token, không thay thế việc kiểm tra chữ ký và không làm cho access token tự động hợp lệ với API. Chúng chỉ xác minh mối liên hệ giữa ID Token và giá trị đi kèm theo ngữ cảnh OIDC.

## `at_hash` và `c_hash` là gì?

| Claim | Giá trị được liên kết | Dùng để xác minh |
|---|---|---|
| `at_hash` | Access token | Access token trong cùng authorization response hoặc token response tương ứng với ID Token |
| `c_hash` | Authorization code | Code trong cùng authorization response tương ứng với ID Token |

Các claim là chuỗi Base64url không có padding, được tạo từ một nửa bên trái của kết quả hash. Thuật toán hash được chọn dựa trên thuật toán chữ ký JWS (`alg`) của ID Token theo quy tắc OIDC.

Ví dụ, với ID Token được ký bằng `RS256` hoặc `ES256`, thuật toán hash tương ứng là SHA-256. Kết quả SHA-256 có 32 byte; lấy 16 byte đầu, sau đó mã hóa Base64url và bỏ dấu padding `=`.

Hai claim có thể xuất hiện trong payload ID Token như sau:

```json
{
  "iss": "https://identity.example",
  "sub": "user-1842",
  "aud": "web-client-123",
  "exp": 1893456000,
  "iat": 1893452400,
  "nonce": "n-82f...",
  "at_hash": "H7v2...base64url...Q",
  "c_hash": "m4P9...base64url...w"
}
```

Đây là payload minh họa; các chuỗi hash không phải giá trị tính toán từ token thật. RP chỉ sử dụng claim sau khi đã xác minh chữ ký và các điều kiện tin cậy của ID Token.

## Khi nào các claim được yêu cầu?

Việc có cần `at_hash` hoặc `c_hash` hay không phụ thuộc vị trí ID Token được phát hành và các thành phần được trả cùng nó. Cần phân biệt Authorization Endpoint response với Token Endpoint response.

### ID Token trả từ Authorization Endpoint

Trong Implicit Flow và Hybrid Flow, OP có thể trả ID Token trực tiếp trong authorization response qua front-channel. Khi ID Token được trả cùng một access token hoặc authorization code, claim hash tương ứng có vai trò ràng buộc:

| Trường hợp | Claim theo OIDC Core |
|---|---|
| ID Token được trả từ Authorization Endpoint cùng access token | `at_hash` là bắt buộc trong ID Token. |
| ID Token được trả từ Authorization Endpoint cùng authorization code | `c_hash` là bắt buộc trong ID Token. |
| ID Token được trả cùng cả access token và authorization code | Cần cả `at_hash` và `c_hash`. |

Ví dụ Hybrid Flow:

- `response_type=code id_token`: authorization response chứa code và ID Token; RP kiểm tra `c_hash` trong ID Token với code nhận được.
- `response_type=code id_token token`: authorization response chứa code, access token và ID Token; RP kiểm tra cả `c_hash` và `at_hash`.
- `response_type=id_token token`: authorization response chứa ID Token và access token; RP kiểm tra `at_hash`.

Đây là các dạng response type được mô tả trong OIDC Core. Khi triển khai mới, nên ưu tiên Authorization Code Flow với PKCE theo thực hành bảo mật hiện đại; các response type trả token qua front-channel chủ yếu cần hiểu để xử lý hệ thống hiện hữu hoặc profile có yêu cầu cụ thể.

### ID Token trả từ Token Endpoint

Trong Authorization Code Flow thuần (`response_type=code`), authorization endpoint trả code. Client đổi code tại Token Endpoint và nhận ID Token cùng access token trong token response. Theo OIDC Core, `at_hash` không bắt buộc trong ID Token được trả từ Token Endpoint; tuy nhiên, nếu claim xuất hiện, RP phải xác minh nó với access token tương ứng trong cùng token response.

`c_hash` không phải yêu cầu mặc định cho ID Token trong token response của Authorization Code Flow thuần, vì code đã được gửi đến Token Endpoint để đổi và ID Token không được trả cùng code trong authorization response. Nếu một profile bảo mật hoặc hợp đồng triển khai cụ thể đặt yêu cầu bổ sung, RP phải tuân theo profile đó.

### Khi profile bảo mật đặt yêu cầu chặt hơn

Một profile OIDC hoặc hợp đồng triển khai có thể yêu cầu `at_hash`/`c_hash` trong các tình huống cụ thể ngoài yêu cầu tối thiểu của OIDC Core. RP phải đọc và áp dụng profile đã chọn. Không tự suy luận rằng claim luôn bắt buộc trong mọi flow, cũng không bỏ qua claim chỉ vì flow cơ bản không yêu cầu nó.

Quy tắc vận hành an toàn:

- Nếu flow/profile yêu cầu claim, claim thiếu thì từ chối xác minh.
- Nếu claim xuất hiện trong ID Token, xác minh claim theo đúng giá trị đi kèm.
- Nếu flow/profile không yêu cầu và claim không xuất hiện, không tự tạo lỗi chỉ vì thiếu claim.
- Nếu không xác định được flow, nguồn phát hành ID Token hoặc profile áp dụng, không tự bỏ qua kiểm tra; cần xác định hợp đồng OIDC trước khi tin cậy kết quả.

## Cách tính `at_hash` và `c_hash`

Quy tắc tính hai claim giống nhau; chỉ khác dữ liệu đầu vào. Với `at_hash`, đầu vào là chuỗi access token. Với `c_hash`, đầu vào là chuỗi authorization code.

Quy trình khái quát:

1. Xác minh ID Token là JWS hợp lệ và xác định thuật toán ký `alg` được phép.
2. Chọn hàm hash tương ứng với thuật toán JWS theo quy tắc OIDC.
3. Lấy biểu diễn byte ASCII của access token hoặc authorization code đúng như giá trị nhận được trong response.
4. Tính hash trên các byte đó.
5. Lấy nửa bên trái của kết quả hash (left-most half).
6. Mã hóa phần byte đã lấy bằng Base64url, bỏ padding `=`.
7. So sánh kết quả với claim trong ID Token.

Có thể biểu diễn bằng công thức:

\[
\text{at\_hash} = \text{BASE64URL} (\text{LEFT\_HALF} (H(\text{ASCII}(\text{access\_token}))))
\]

\[
\text{c\_hash} = \text{BASE64URL} (\text{LEFT\_HALF} (H(\text{ASCII}(\text{authorization\_code}))))
\]

Trong đó `H` là hàm hash tương ứng với JWS `alg` của ID Token. `LEFT_HALF` lấy nửa số byte đầu của kết quả hash. Base64url dùng bảng ký tự URL-safe và bỏ padding.

### Bảng ánh xạ thuật toán minh họa

| JWS `alg` | Hàm hash dùng cho claim hash |
|---|---|
| `RS256`, `PS256`, `ES256`, `HS256` | SHA-256 |
| `RS384`, `PS384`, `ES384`, `HS384` | SHA-384 |
| `RS512`, `PS512`, `ES512`, `HS512` | SHA-512 |

Bảng trên minh họa các nhóm thuật toán phổ biến. Hệ thống phải dùng đúng ánh xạ được OIDC quy định cho thuật toán đang hỗ trợ; không tự đoán hash từ tên thuật toán hoặc chấp nhận thuật toán ngoài allowlist. Với thuật toán mới hoặc profile đặc biệt, dùng thư viện OIDC/JWT cập nhật và cấu hình rõ ràng.

Ví dụ kích thước với SHA-256:

```text
SHA-256(access_token)     -> 32 byte
Lấy 16 byte đầu          -> 16 byte
Base64url không padding  -> chuỗi at_hash
```

Không hash toàn bộ chuỗi JWT ID Token để tạo `at_hash`; đầu vào là giá trị access token. Tương tự, `c_hash` được tính từ authorization code, không phải URL callback hay toàn bộ authorization response. Không dùng HMAC, không hash chuỗi đã URL-encode, và không thêm khoảng trắng hoặc ký tự xuống dòng vào đầu vào.

## Quy trình xác minh claim

RP cần xác minh `at_hash`/`c_hash` trong ngữ cảnh của đúng response và đúng transaction. Một trình tự xử lý có thể gồm:

1. **Xác định response và flow.** Biết ID Token đến từ Authorization Endpoint hay Token Endpoint; xác định code/access token nào được trả cùng response; xác định OIDC flow và profile áp dụng.
2. **Xác định issuer tin cậy.** Chỉ xử lý ID Token từ OP đã cấu hình hoặc được khám phá qua metadata đáng tin cậy.
3. **Kiểm tra cấu trúc và thuật toán.** Parse JWT an toàn; chỉ chấp nhận loại token và thuật toán JWS nằm trong allowlist. Không dùng giá trị `alg` tùy ý để cho phép thuật toán yếu hoặc `none`.
4. **Xác minh chữ ký.** Lấy khóa phù hợp từ JWKS của issuer đã tin cậy; kiểm tra chữ ký trước khi tin payload và các claim hash.
5. **Xác minh claim OIDC chuẩn.** Kiểm tra `iss`, `aud`, `azp` khi áp dụng, `exp`, `iat`, `nonce` và các điều kiện xác thực khác theo yêu cầu của RP.
6. **Xác định claim hash bắt buộc.** Dựa trên nguồn ID Token, response type và profile. Nếu bắt buộc mà thiếu `at_hash` hoặc `c_hash`, từ chối.
7. **Tính và so sánh.** Dùng access token/code đúng từ cùng response, chọn hash theo JWS `alg`, lấy nửa trái và Base64url không padding. So sánh toàn bộ giá trị với claim.
8. **Chỉ tiếp tục khi mọi kiểm tra đạt.** Nếu mismatch hoặc claim thiếu trong trường hợp bắt buộc, không dùng ID Token để tạo phiên và không sử dụng code/access token đi kèm như thể response hợp lệ.

```mermaid
flowchart TD
    A[Nhận ID Token và response artifacts] --> B[Xác định flow, endpoint và profile]
    B --> C[Kiểm tra alg allowlist và xác minh chữ ký]
    C --> D{Chữ ký hợp lệ?}
    D -->|Không| X[Từ chối response]
    D -->|Có| E[Kiểm tra iss, aud, exp, nonce và claim chuẩn]
    E --> F{Claim hash có bắt buộc?}
    F -->|Có| G{Claim tương ứng tồn tại?}
    G -->|Không| X
    G -->|Có| H[Tính hash từ code/access token cùng response]
    F -->|Không| I{Claim hash có xuất hiện?}
    I -->|Không| J[Không cần kiểm tra claim vắng mặt]
    I -->|Có| H
    H --> K{Giá trị khớp?}
    K -->|Không| X
    K -->|Có| L[Chấp nhận ràng buộc token-response]
    J --> L
    L --> M[Tiếp tục theo flow và xác minh còn lại]
```

Thứ tự chi tiết có thể khác trong thư viện chuẩn, nhưng không được tin claim trước khi xác minh chữ ký và ngữ cảnh issuer. Cần dùng thư viện OIDC đã được kiểm chứng thay vì tự triển khai parser JWT hoặc hàm hash cho production.

## Ví dụ theo từng luồng

### Hybrid Flow trả code và ID Token

Client gửi `response_type=code id_token`. Authorization response chứa code và ID Token. RP xác minh chữ ký/claim chuẩn của ID Token, sau đó tính `c_hash` từ authorization code nhận cùng response và so sánh. Nếu `c_hash` bắt buộc mà thiếu hoặc không khớp, RP từ chối toàn bộ response.

```text
Authorization response:
  code = C123...
  id_token = JWT(... c_hash = HASH(C123...) ...)

RP:
  expected = BASE64URL(LEFT_HALF(H(ASCII("C123..."))))
  compare(expected, id_token.c_hash)
```

### Hybrid Flow trả code, access token và ID Token

Với `response_type=code id_token token`, authorization response có cả code, access token và ID Token. RP kiểm tra `c_hash` với code và `at_hash` với access token. Hai giá trị phải được lấy từ đúng response/transaction; không dùng access token của một lần refresh hoặc code của một tab khác để kiểm tra.

### Implicit Flow trả access token và ID Token

Với response type có `id_token token`, OP trả ID Token cùng access token từ Authorization Endpoint. RP kiểm tra `at_hash` theo access token được trả cùng response. `c_hash` không được yêu cầu nếu response không chứa authorization code.

Implicit Flow đưa token qua front-channel và có rủi ro lộ token trong trình duyệt/URL. Với ứng dụng mới, nên ưu tiên Authorization Code Flow với PKCE và tránh lựa chọn flow chỉ để có `at_hash`/`c_hash`.

### Authorization Code Flow thuần

Với `response_type=code`, authorization endpoint chỉ trả code. Client kiểm tra state, đổi code tại Token Endpoint bằng PKCE verifier (và xác thực client nếu là confidential client). Token Endpoint trả ID Token và access token. `at_hash` không bắt buộc theo OIDC Core trong ID Token được trả từ Token Endpoint, nhưng nếu claim có mặt thì RP phải xác minh với access token trong cùng token response. `c_hash` không phải yêu cầu mặc định của code-only flow.

## Phân biệt với các cơ chế bảo vệ khác

`at_hash` và `c_hash` không thay thế những cơ chế bảo vệ khác trong OAuth/OIDC:

| Cơ chế | Ràng buộc | Điểm kiểm tra |
|---|---|---|
| Chữ ký JWS của ID Token | ID Token được phát hành bởi issuer sở hữu khóa ký tương ứng và payload không bị sửa | RP xác minh chữ ký bằng khóa tin cậy |
| `at_hash` | ID Token liên kết với access token đi kèm | RP so sánh hash với access token trong response tương ứng |
| `c_hash` | ID Token liên kết với authorization code đi kèm | RP so sánh hash với code trong authorization response |
| `nonce` | ID Token liên kết với yêu cầu xác thực của RP | RP so sánh claim nonce với nonce đã lưu trong transaction |
| `state` | Authorization response liên kết với yêu cầu và phiên đã khởi tạo | Client kiểm tra callback với transaction/browser session |
| PKCE | Authorization code liên kết với client nắm `code_verifier` | Authorization server kiểm tra verifier tại Token Endpoint |

Ngay cả khi `at_hash` hợp lệ, resource server vẫn phải xác minh access token theo hợp đồng của API: issuer, audience, chữ ký hoặc introspection, thời hạn, scope và quyền nghiệp vụ. `at_hash` chỉ chứng minh access token khớp với ID Token trong response, không chứng minh token còn hiệu lực hoặc có quyền gọi một API cụ thể.

Tương tự, `c_hash` hợp lệ không thay thế việc kiểm tra state, redirect URI, PKCE hoặc việc đổi code tại Token Endpoint. Code vẫn cần ngắn hạn, dùng một lần và gắn với client/redirect URI.

## Lỗi thường gặp và cách xử lý

| Lỗi | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Thiếu `c_hash` trong Hybrid response có code và ID Token | OP không tuân thủ yêu cầu của flow/profile hoặc response bị xử lý sai | Từ chối response khi claim là bắt buộc; ghi nhận lỗi giao thức và kiểm tra cấu hình OP. |
| Thiếu `at_hash` khi ID Token được trả cùng access token từ Authorization Endpoint | Response không đáp ứng quy tắc OIDC/profile áp dụng | Từ chối response khi claim bắt buộc. |
| Hash không khớp | Code/access token bị tráo, response bị ghép nhầm, dùng sai thuật toán hoặc xử lý sai byte/encoding | Không tiếp tục đăng nhập hoặc gọi API; kiểm tra correlation ID, flow, `alg` và nguồn token mà không log bí mật. |
| Dùng SHA-256 cho mọi `alg` | Bỏ qua ánh xạ hash theo thuật toán JWS | Chọn hàm hash theo OIDC mapping và thư viện đã được kiểm chứng. |
| Hash cả JWT hoặc URL callback | Chọn sai dữ liệu đầu vào | Hash đúng chuỗi access token hoặc authorization code nhận trong response. |
| Base64 thường hoặc giữ padding | Mã hóa sai định dạng so với claim | Dùng Base64url và bỏ padding `=`. |
| So sánh một phần hoặc bỏ qua mismatch | Có thể chấp nhận response bị tráo | So sánh đầy đủ, dùng phép so sánh constant-time khi phù hợp. |
| Tin claim hash trước chữ ký ID Token | Kẻ tấn công có thể tự tạo payload giả | Xác minh chữ ký và issuer trước khi tin claim. |
| Từ chối mọi ID Token thiếu `at_hash` | Áp dụng sai yêu cầu của flow | Xác định ID Token đến từ endpoint nào và profile có bắt buộc claim không; nếu claim xuất hiện thì vẫn xác minh. |
| Bỏ qua claim vì Authorization Code Flow không bắt buộc | Có thể bỏ qua profile yêu cầu hoặc claim đã được OP phát hành | Nếu claim có mặt, xác minh theo token response; áp dụng profile cụ thể. |

Khi phát hiện mismatch, client nên từ chối response, không tạo phiên ứng dụng, không sử dụng các artifact liên quan và yêu cầu bắt đầu một giao dịch authorization mới nếu phù hợp. Log chỉ nên chứa mã lỗi nội bộ, issuer/client reference và correlation ID; không ghi nguyên access token, authorization code hoặc ID Token.

## Ví dụ tổng hợp

Một ứng dụng web dùng OIDC Hybrid Flow trong hệ thống cũ. OP trả authorization code, access token và ID Token từ Authorization Endpoint.

1. RP tạo state, nonce và PKCE verifier/challenge; lưu transaction trước khi redirect.
2. OP xác thực người dùng rồi trả code `C1`, access token `AT1` và ID Token `ID1`.
3. RP tìm transaction theo state, xác minh session và issuer, sau đó xác minh chữ ký ID Token cùng các claim chuẩn như `iss`, `aud`, `exp` và `nonce`.
4. Vì ID Token được trả cùng code và access token từ Authorization Endpoint, RP yêu cầu cả `c_hash` và `at_hash` theo OIDC Core.
5. RP tính `c_hash` từ chính code C1 và `at_hash` từ chính access token AT1, dùng hash tương ứng với JWS `alg` của ID1. RP lấy nửa trái, mã hóa Base64url không padding và so sánh đầy đủ.
6. Nếu cả hai khớp, RP tiếp tục xử lý code theo flow và sử dụng access token đúng mục đích. Resource server vẫn tự xác minh access token trước khi phục vụ API.
7. Nếu một giá trị không khớp, RP từ chối response, không tạo phiên và ghi nhận lỗi mà không lưu token/code vào log.

Trong hệ thống mới, nhóm có thể chuyển sang Authorization Code Flow với PKCE để tránh trả access token qua front-channel. Khi đó cần áp dụng quy tắc `at_hash`/`c_hash` theo nguồn phát hành ID Token và profile thực tế, không sao chép máy móc yêu cầu của Hybrid Flow sang code-only flow.

## Nguyên tắc ghi nhớ

- `at_hash` liên kết ID Token với access token; `c_hash` liên kết ID Token với authorization code.
- Với ID Token trả từ Authorization Endpoint cùng access token, OIDC Core yêu cầu `at_hash`; cùng code thì yêu cầu `c_hash`; cùng cả hai thì cần cả hai claim.
- Với Authorization Code Flow thuần, ID Token thường được trả từ Token Endpoint; `at_hash` không bắt buộc theo OIDC Core nhưng phải xác minh nếu xuất hiện. `c_hash` không phải yêu cầu mặc định của code-only flow.
- Hash được chọn theo JWS `alg`, tính trên byte ASCII của đúng access token/code, lấy nửa trái rồi Base64url không padding.
- Xác minh chữ ký và issuer trước khi tin claim; nếu flow/profile bắt buộc mà claim thiếu hoặc hash mismatch, từ chối response.
- `at_hash`/`c_hash` không thay thế chữ ký, `nonce`, `state`, PKCE hoặc xác minh access token tại API.
