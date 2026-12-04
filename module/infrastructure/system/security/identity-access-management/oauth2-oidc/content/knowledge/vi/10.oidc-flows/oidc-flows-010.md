# Trình tự xác minh ID token trước khi tạo phiên

Trong OpenID Connect (OIDC), **ID token** là bằng chứng do OpenID Provider (OP) phát hành để client xác nhận một chủ thể đã được xác thực trong một ngữ cảnh cụ thể. Client chỉ được tạo phiên đăng nhập sau khi xác minh ID token theo quy tắc OIDC. Việc giải mã JWT thành công, nhận được phản hồi HTTP 200 hoặc thấy claim `sub` trong payload chưa đủ để tin token.

Quy trình xác minh cần kiểm tra chữ ký hoặc cơ chế bảo vệ mật mã đã thỏa thuận, issuer, audience, thời hạn, nonce và các điều kiện liên quan đến yêu cầu ban đầu. Sau đó client mới liên kết danh tính, tạo session ID mới và áp dụng chính sách phiên. Nếu bất kỳ kiểm tra bắt buộc nào thất bại, client phải từ chối kết quả xác thực và không tạo phiên.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, bước này kết nối OIDC authentication với OAuth 2.0 authorization: ID token giúp client xác nhận đăng nhập; access token được dùng để gọi API; refresh token giúp xin token mới. Các token có mục đích và bên nhận khác nhau. Bài học trình bày theo nguyên tắc chung cho ứng dụng web, SPA, mobile và dịch vụ, không phụ thuộc Java, Spring hay một framework cụ thể.

## 1. ID token dùng để làm gì?

ID token là một security token theo OIDC, thường được biểu diễn dưới dạng JSON Web Token (JWT). Nó chứa các claim về issuer, subject, client nhận token và sự kiện xác thực. Client OIDC dùng ID token để xác nhận kết quả đăng nhập và thiết lập danh tính trong ứng dụng.

Các claim thường gặp:

| Claim | Ý nghĩa | Kiểm tra hoặc cách sử dụng |
|---|---|---|
| `iss` | Issuer đã phát hành ID token | Phải khớp chính xác issuer mà client đã tin cậy và dùng trong giao dịch |
| `sub` | Định danh chủ thể trong phạm vi issuer | Không rỗng; dùng cùng `iss` làm khóa định danh liên kết tài khoản |
| `aud` | Các bên nhận token | Phải chứa `client_id` của client OIDC |
| `azp` | Authorized party, thường là client được token dành cho | Nếu xuất hiện phải được kiểm tra; đặc biệt chú ý khi `aud` có nhiều giá trị |
| `exp` | Thời điểm token hết hạn | Thời gian hiện tại phải trước `exp`, có thể áp dụng clock skew nhỏ theo chính sách |
| `iat` | Thời điểm token được phát hành | Kiểm tra giá trị hợp lý, không nằm quá xa trong tương lai hoặc ngoài giới hạn chấp nhận |
| `nonce` | Giá trị liên kết ID token với yêu cầu xác thực | Nếu request đã gửi nonce, claim phải có và khớp chính xác |
| `auth_time` | Thời điểm người dùng được xác thực | Cần kiểm tra khi client yêu cầu `max_age` hoặc chính sách step-up |
| `acr` | Ngữ cảnh/mức độ xác thực | Chỉ dùng để quyết định khi đã thống nhất ý nghĩa với OP |
| `amr` | Phương thức xác thực đã sử dụng | Diễn giải theo hợp đồng provider; không tự suy diễn mức bảo đảm |
| `at_hash` | Hash liên kết access token với ID token trong các trường hợp quy định | Nếu có, kiểm tra theo quy tắc OIDC và thuật toán ký tương ứng |

Không phải mọi ID token đều có tất cả claim tùy chọn. Client cần xác định claim bắt buộc theo OIDC Core, flow đang dùng, tham số request và chính sách bảo mật của ứng dụng.

## 2. Phân biệt ID token và access token trước khi xác minh

ID token và access token có thể đều là JWT nhưng không thể dùng thay nhau.

| Tiêu chí | ID token | Access token |
|---|---|---|
| Mục đích | Xác nhận kết quả xác thực cho OIDC client | Cấp quyền truy cập resource server |
| Bên nhận | Client được nêu trong `aud` | API/resource server được token cấp cho |
| Claim tiêu biểu | `iss`, `sub`, `aud`, `exp`, `iat`, `nonce` | Tùy định dạng; có thể có `iss`, `aud`, `scope`, `client_id`, `sub`, `exp` |
| Nơi xác minh | Client OIDC trước khi tạo phiên đăng nhập | Resource server trước khi xử lý API request |
| Có tạo phiên người dùng? | Có thể là đầu vào để client tạo phiên sau khi xác minh | Không tự động tạo phiên đăng nhập tại client |
| Có gọi API? | Không dùng làm bearer token gọi API | Được gửi đến API đúng audience và quyền |

Client không được lấy access token rồi coi đó là ID token. Tương tự, API không được chấp nhận ID token chỉ vì nó có chữ ký hợp lệ. Audience và mục đích của token phải khớp với thành phần nhận.

## 3. Quy trình tổng thể: từ authorization request đến session

Với Authorization Code Flow, client thường nhận ID token tại token endpoint sau khi đổi authorization code. Trước đó, client đã tạo `state`, `nonce` và PKCE verifier/challenge cho giao dịch. Client phải gắn token response với đúng giao dịch, xác minh ID token rồi mới tạo phiên.

```mermaid
sequenceDiagram
    participant U as Người dùng / Trình duyệt
    participant C as OIDC Client
    participant OP as OpenID Provider
    participant API as Resource Server
    C->>C: Tạo state, nonce, PKCE verifier/challenge
    C->>U: Redirect authorization request
    U->>OP: Đăng nhập / consent
    OP->>U: Redirect về callback với code + state
    U->>C: Callback
    C->>C: Kiểm tra state và giao dịch
    C->>OP: Token request: code + code_verifier
    OP-->>C: ID token + access token (+ refresh token nếu cấp)
    C->>C: Xác minh ID token đầy đủ
    alt Tất cả kiểm tra hợp lệ
        C->>C: Liên kết (iss, sub), tạo session ID mới
        C-->>U: Set cookie phiên / hoàn tất đăng nhập
        C->>API: Gọi API bằng access token khi cần
        API->>API: Xác minh access token và quyền
        API-->>C: Kết quả API
    else Có kiểm tra thất bại
        C->>C: Từ chối token, không tạo phiên, ghi log đã làm sạch
        C-->>U: Trả lỗi đăng nhập an toàn
    end
```

Điểm quan trọng là client không tạo session trước rồi mới xác minh token. Nếu ứng dụng tạo phiên dựa trên payload chưa xác minh, kẻ tấn công có thể lợi dụng token giả, token sai issuer hoặc token được phát hành cho client khác.

## 4. Bước 1: gắn token response với giao dịch đã khởi tạo

Trước khi xác minh ID token, client cần xác định token response thuộc giao dịch nào. Với Authorization Code Flow, callback phải được kiểm tra trước:

1. Tìm giao dịch đang chờ bằng `state` trả về.
2. So sánh state chính xác với giá trị đã lưu; từ chối nếu thiếu hoặc sai.
3. Kiểm tra giao dịch chưa hết hạn, chưa bị tiêu thụ và thuộc đúng client/issuer.
4. Kiểm tra callback không chứa lỗi OAuth; nếu có lỗi, kết thúc giao dịch theo quy trình lỗi.
5. Dùng authorization code cùng `code_verifier` của đúng giao dịch để gọi token endpoint.
6. Đánh dấu giao dịch đã được tiêu thụ theo cách an toàn trước khi cho phép callback xử lý lặp.

AS kiểm tra code, client, redirect URI và PKCE. Client không nên tự coi code là bằng chứng xác thực cuối cùng; code chỉ là mã trung gian để đổi token.

### Kiểm tra token response

Token endpoint có thể trả `access_token`, `token_type`, `expires_in`, `id_token`, `refresh_token` và `scope` tùy flow/chính sách. Client OIDC phải yêu cầu và nhận ID token hợp lệ theo flow đã chọn. Client cũng cần kiểm tra phản hồi đúng định dạng, có các trường bắt buộc và không có kiểu dữ liệu bất thường.

Nếu `token_type` được trả về, client xử lý theo giá trị và profile đã thỏa thuận; không suy diễn mọi token đều là bearer nếu response hoặc hợp đồng quy định khác. `expires_in` mô tả thời hạn access token, không thay thế claim `exp` của ID token. Nếu token response thiếu ID token trong một flow yêu cầu ID token, client phải từ chối đăng nhập.

## 5. Bước 2: xác minh chữ ký và nguồn khóa

ID token thường là JWT được ký bằng khóa riêng của OP. Client cần xác minh chữ ký bằng khóa công khai tin cậy, thường lấy từ JWKS URI được công bố trong metadata Discovery đã xác minh.

### Lấy khóa đúng issuer

- Client bắt đầu từ issuer đã được cấu hình hoặc chọn qua một quy trình tin cậy.
- Discovery metadata phải có `issuer` khớp chính xác issuer đã cấu hình.
- `jwks_uri` phải lấy từ metadata đã xác minh, không lấy từ URL tùy ý trong token chưa xác minh.
- JWKS được cache theo issuer; không dùng lẫn khóa giữa các provider hoặc tenant.
- Khi header JWT có `kid`, chọn khóa phù hợp từ JWKS của đúng issuer.
- Nếu `kid` chưa có, refresh JWKS một lần theo cơ chế có rate limit/single-flight; nếu vẫn không tìm thấy khóa thì từ chối token.

### Kiểm tra thuật toán và khóa

Client phải có allowlist thuật toán ký phù hợp với cấu hình OP. Không chấp nhận thuật toán chỉ vì JWT header tự khai báo. Từ chối thuật toán `none` và các tổ hợp thuật toán/khóa không được cho phép; kiểm tra loại khóa, `use`, `key_ops`, `alg` và kích thước khóa theo profile đang dùng.

Không dùng một khóa HMAC bí mật của client để xác minh token bất đối xứng hoặc ngược lại. Tránh thuật toán confusion, key confusion và việc lấy khóa từ URL do token cung cấp. Thư viện JWT/OIDC đã được kiểm chứng giúp thực hiện các quy tắc này, nhưng cấu hình trust, issuer và thuật toán vẫn phải được ứng dụng kiểm soát.

### Xử lý token được mã hóa

OIDC có thể sử dụng ID token được ký và/hoặc mã hóa theo cấu hình. Nếu OP và client đã thỏa thuận ID token encryption, client cần giải mã bằng khóa riêng đúng client, sau đó xác minh chữ ký theo quy tắc đã đăng ký. Không coi việc giải mã thành công là bằng chứng token do OP phát hành; cũng không tự bật thuật toán mã hóa không được cấu hình.

## 6. Bước 3: kiểm tra issuer (`iss`)

Claim `iss` xác định OP phát hành ID token. Client phải so sánh chính xác giá trị `iss` với issuer đã tin cậy và gắn với authorization request. Không chỉ kiểm tra hostname hoặc domain con.

Ví dụ, các giá trị sau là issuer khác nhau:

```text
https://id.example.org
https://id.example.org/tenant-a
https://login.example.org
```

Không tự ý bỏ path, đổi scheme, bỏ dấu slash hoặc chuẩn hóa chuỗi theo quy tắc riêng để làm cho hai issuer có vẻ giống nhau. Nếu hệ thống hỗ trợ nhiều OP, mỗi giao dịch phải gắn với một issuer đã chọn trước; metadata, JWKS, token endpoint và client registration phải tương ứng với issuer đó.

Issuer sai phải khiến ID token bị từ chối. Đây là một biện pháp quan trọng chống token substitution và OAuth mix-up.

## 7. Bước 4: kiểm tra audience (`aud`) và authorized party (`azp`)

`aud` xác định đối tượng nhận ID token. Client phải kiểm tra `aud` chứa `client_id` của chính mình. Một ID token được phát hành cho ứng dụng khác không được chấp nhận, dù chữ ký và thời hạn hợp lệ.

Nếu `aud` có nhiều giá trị, OIDC yêu cầu xử lý `azp` theo quy tắc tương ứng; client nên kiểm tra `azp` nếu có và yêu cầu nó khớp `client_id` của mình khi cần. Khi `azp` xuất hiện trong bất kỳ trường hợp nào, giá trị phải được kiểm tra, không bỏ qua chỉ vì `aud` có vẻ hợp lệ.

Ví dụ:

```json
{
  "aud": ["learning-portal", "another-client"],
  "azp": "learning-portal"
}
```

Client `learning-portal` có thể tiếp tục nếu các quy tắc OIDC khác đều hợp lệ và `azp` đúng. Client khác không được dùng cùng ID token để đăng nhập. Không chấp nhận audience wildcard hoặc so sánh một phần chuỗi.

## 8. Bước 5: kiểm tra thời gian (`exp`, `iat`, `nbf`, `auth_time`)

### `exp`: hết hạn

Thời gian hiện tại phải trước `exp`. Nếu token đã hết hạn, client từ chối. Có thể cho phép clock skew nhỏ để xử lý sai lệch đồng hồ giữa các máy, nhưng giới hạn phải được cấu hình rõ ràng và không kéo dài hiệu lực token quá mức.

### `iat`: thời điểm phát hành

`iat` cho biết token được phát hành lúc nào. Client nên kiểm tra claim có giá trị hợp lý, không nằm quá xa trong tương lai và không vượt giới hạn tuổi token mà chính sách yêu cầu. `iat` không thay thế `exp`; một token có `iat` hợp lệ vẫn có thể đã hết hạn.

### `nbf`: chưa có hiệu lực

Nếu token có `nbf`, client phải đảm bảo thời gian hiện tại đã đạt thời điểm bắt đầu hiệu lực, có xét clock skew nhỏ theo chính sách. Không phải ID token nào cũng có claim này.

### `auth_time` và `max_age`

Nếu client gửi `max_age` trong authentication request, client cần kiểm tra `auth_time` trong ID token và xác nhận thời điểm xác thực đủ mới. Nếu không đáp ứng, client không được coi phiên cũ là xác thực mới. Điều này quan trọng cho step-up hoặc thao tác nhạy cảm.

Máy chủ cần đồng bộ đồng hồ bằng nguồn thời gian tin cậy. Sai lệch đồng hồ quá lớn có thể khiến token hợp lệ bị từ chối hoặc token hết hạn được chấp nhận lâu hơn dự kiến.

## 9. Bước 6: kiểm tra nonce và các claim xác thực

Nếu client gửi `nonce` trong OIDC authorization request, ID token phải chứa nonce tương ứng. Client so sánh chính xác claim với giá trị đã lưu cho đúng giao dịch. Thiếu nonce hoặc mismatch là lỗi xác minh; client không được bỏ qua để tiếp tục đăng nhập.

Nonce giúp liên kết ID token với request ban đầu và giảm nguy cơ replay/gắn nhầm token. Nó không thay thế state, PKCE, chữ ký, issuer, audience hay thời hạn.

Các claim khác cần được diễn giải theo chính sách:

- `sub`: định danh chủ thể; không rỗng và dùng cùng issuer.
- `auth_time`: thời điểm xác thực, cần kiểm tra khi request yêu cầu `max_age`.
- `acr`: mức/ngữ cảnh xác thực; chỉ dùng khi client và OP thống nhất semantics.
- `amr`: phương thức xác thực; không tự suy luận MFA hoặc mức bảo đảm chỉ từ tên phần tử nếu chưa có quy ước.
- `at_hash`: nếu có, xác minh theo quy tắc OIDC và thuật toán liên quan để liên kết access token với ID token trong flow áp dụng.

Không nên dùng `email`, `name` hoặc ảnh đại diện làm bằng chứng duy nhất để xác định tài khoản. Email có thể thay đổi hoặc được tái sử dụng; tài khoản nên được liên kết theo cặp (`iss`, `sub`) và chính sách quản lý danh tính.

## 10. Trình tự kiểm tra hoàn chỉnh

Thứ tự triển khai có thể được biểu diễn như sau. Một số bước có thể do thư viện giao thức thực hiện nội bộ, nhưng ứng dụng vẫn phải đảm bảo toàn bộ điều kiện đều được áp dụng.

```mermaid
flowchart TD
    A[Nhận ID token từ token response] --> B[Liên kết response với giao dịch đã kiểm tra state]
    B --> C{Đúng issuer và cấu hình tin cậy?}
    C -- Không --> X[Từ chối, không tạo phiên]
    C -- Có --> D[Phân tích JWT an toàn và chọn khóa JWKS]
    D --> E{Chữ ký/giải mã và thuật toán hợp lệ?}
    E -- Không --> X
    E -- Có --> F{iss và aud/azp hợp lệ?}
    F -- Không --> X
    F -- Có --> G{exp, iat, nbf và auth_time hợp lệ?}
    G -- Không --> X
    G -- Có --> H{nonce và claim bắt buộc khớp?}
    H -- Không --> X
    H -- Có --> I[Liên kết danh tính theo iss + sub]
    I --> J[Tiêu thụ giao dịch và tạo session ID mới]
    J --> K[Thiết lập cookie/phiên và chính sách timeout]
    X --> L[Hủy dữ liệu giao dịch, log đã làm sạch, trả lỗi]
```

Không nên đảo thứ tự theo cách tin claim trước khi xác minh chữ ký. Một parser JWT có thể đọc payload mà không xác minh; dữ liệu đọc được lúc đó chỉ là dữ liệu do bên gửi tự khai báo.

## 11. Tạo phiên sau khi xác minh thành công

Chỉ sau khi mọi kiểm tra bắt buộc thành công, client mới tạo phiên đăng nhập. Session là trạng thái của ứng dụng, không phải ID token. Ứng dụng có thể lưu `iss`, `sub`, thời điểm đăng nhập, mức xác thực đã được xác minh và các thuộc tính tối thiểu cần cho nghiệp vụ.

### Đổi session ID

Nếu ứng dụng đã có session trước đăng nhập, phải tạo session ID mới sau khi xác thực thành công để giảm nguy cơ session fixation. Không giữ nguyên session ID do người dùng hoặc trình duyệt gửi trước xác thực.

### Cookie phiên cho web app

Cookie session thường nên có:

- `Secure`: chỉ gửi qua HTTPS.
- `HttpOnly`: JavaScript không đọc trực tiếp cookie.
- `SameSite`: chọn `Lax`, `Strict` hoặc `None` theo luồng điều hướng và yêu cầu cross-site; nếu `None`, cần `Secure`.
- `Path` và `Domain`: giới hạn phạm vi cookie ở mức cần thiết; tránh domain rộng nếu không cần chia sẻ giữa subdomain.

Cookie được trình duyệt tự động gửi nên vẫn cần chống CSRF. `HttpOnly` không ngăn XSS thực hiện hành động thay mặt người dùng trong phiên đang hoạt động. Ứng dụng cần CSP, output encoding, bảo vệ CSRF và kiểm soát nội dung script.

### Thời hạn và trạng thái phiên

Áp dụng idle timeout và absolute timeout. Phiên cần có khả năng bị vô hiệu hóa phía server khi người dùng logout, tài khoản bị khóa, mức xác thực hết hiệu lực hoặc sự kiện rủi ro xảy ra. Với thao tác nhạy cảm, có thể yêu cầu xác thực lại hoặc step-up thay vì chỉ dựa vào phiên cũ.

Phiên ứng dụng không nhất thiết hết hạn cùng thời điểm với ID token hoặc access token. Client phải định nghĩa rõ chính sách: ID token được dùng để xác lập phiên tại thời điểm đăng nhập; access token có vòng đời truy cập API; session cookie có vòng đời của ứng dụng. Không tự kéo dài phiên vô hạn chỉ vì refresh token vẫn còn.

## 12. Liên kết tài khoản và xử lý claim người dùng

Sau khi ID token được xác minh, ứng dụng thường cần tìm hoặc tạo tài khoản cục bộ. Khóa định danh ổn định nên là cặp:

```text
(issuer, subject) = (iss, sub)
```

`sub` chỉ có ý nghĩa trong phạm vi issuer. Hai issuer khác nhau có thể phát hành cùng chuỗi `sub` cho hai người khác nhau. Với pairwise subject, cùng một người có thể có subject khác nhau giữa các client hoặc sector theo cấu hình OP; ứng dụng không nên giả định subject giống nhau ở mọi client.

Không tự động gộp tài khoản chỉ vì email giống nhau. Nếu cần liên kết một danh tính liên kết mới với tài khoản hiện có, yêu cầu người dùng chứng minh quyền kiểm soát cả hai tài khoản và áp dụng quy trình liên kết an toàn. Claim hồ sơ như email, tên và locale chỉ nên lưu khi cần, có chính sách cập nhật và quyền riêng tư rõ ràng.

Nếu client dùng UserInfo endpoint để lấy thêm claim, phải gửi access token phù hợp và xác minh claim `sub` trong UserInfo response khớp với `sub` của ID token. Không dùng UserInfo để thay thế việc xác minh ID token.

## 13. Xử lý lỗi xác minh

Khi một kiểm tra thất bại, client không được tạo phiên một phần hoặc chấp nhận một số claim còn lại. Phải dừng quy trình xác thực, hủy giao dịch và thông báo lỗi phù hợp.

| Lỗi | Nguyên nhân có thể | Hành động |
|---|---|---|
| Chữ ký không hợp lệ | Token bị sửa, khóa sai, thuật toán không phù hợp | Từ chối token; kiểm tra issuer/JWKS/thuật toán và log an toàn |
| `kid` không tìm thấy | Khóa mới chưa được cache hoặc token giả dùng `kid` lạ | Refresh JWKS có giới hạn; nếu không có khóa phù hợp thì từ chối |
| `iss` không khớp | Token từ provider khác hoặc cấu hình issuer sai | Từ chối; không tự thêm issuer vào allowlist |
| `aud` không chứa client ID | Token được cấp cho ứng dụng khác | Từ chối token |
| `azp` sai | Authorized party không phải client hiện tại | Từ chối và điều tra flow/provider |
| Token hết hạn hoặc thời gian bất thường | Token cũ, đồng hồ lệch hoặc provider lỗi | Từ chối; kiểm tra đồng hồ và thời hạn |
| Nonce thiếu/mismatch | Replay, nhầm giao dịch hoặc lỗi cấu hình | Từ chối; hủy transaction và yêu cầu đăng nhập lại |
| `auth_time` quá cũ | Không đáp ứng `max_age`/step-up | Yêu cầu xác thực lại theo flow tương tác |
| Thiếu ID token | Token response không đáp ứng OIDC flow | Không tạo phiên; kiểm tra scope `openid` và cấu hình provider |
| UserInfo `sub` không khớp | Phản hồi không thuộc cùng chủ thể | Từ chối dữ liệu UserInfo và điều tra |

Không log toàn bộ ID token, access token, refresh token, authorization code, cookie hoặc client secret. Có thể ghi issuer đã cấu hình, client ID, mã lỗi, `kid`, correlation ID và thời điểm sau khi loại bỏ dữ liệu nhạy cảm.

## 14. Các tình huống tấn công và phòng vệ

### Token substitution

Kẻ tấn công cố đưa một ID token hợp lệ nhưng được phát hành cho client hoặc issuer khác. Kiểm tra `iss`, `aud`, `azp`, chữ ký và giao dịch ban đầu giúp ngăn token bị dùng sai ngữ cảnh.

### Replay ID token

Kẻ tấn công phát lại ID token cũ trong giao dịch mới. Nonce riêng cho từng request, kiểm tra thời hạn, state và tiêu thụ giao dịch một lần giúp phát hiện hoặc hạn chế việc gắn token cũ vào request mới. Session cookie sau khi tạo vẫn cần được bảo vệ riêng.

### Algorithm confusion

Kẻ tấn công thay header thuật toán hoặc khai thác cách thư viện chọn khóa để làm token giả được chấp nhận. Client phải cấu hình allowlist thuật toán, dùng khóa đúng loại và issuer, từ chối `none` cùng tổ hợp không được phép.

### OAuth/OIDC mix-up

Client hỗ trợ nhiều OP nhưng gửi code đến token endpoint sai hoặc xác minh token bằng khóa sai. Gắn issuer với từng transaction, kiểm tra authorization response issuer khi hỗ trợ và dùng metadata/JWKS của đúng issuer.

### Session fixation và session theft

Kẻ tấn công cố giữ session ID trước đăng nhập hoặc lấy cookie sau đăng nhập. Tạo session ID mới sau xác minh, cookie bảo mật, timeout, CSRF/XSS protection và khả năng thu hồi phiên giúp giảm rủi ro.

## 15. Kiểm thử trình tự xác minh

Nên kiểm thử cả trường hợp hợp lệ và trường hợp bị sửa. Mỗi test cần xác định rõ kỳ vọng: chấp nhận token và tạo phiên, hoặc từ chối token và không tạo phiên.

| Trường hợp kiểm thử | Kết quả mong đợi |
|---|---|
| Chữ ký đúng, issuer/audience/thời hạn/nonce đều hợp lệ | Chấp nhận ID token và tạo phiên mới |
| Payload bị sửa nhưng chữ ký không còn hợp lệ | Từ chối, không tạo phiên |
| Token có `iss` của provider khác | Từ chối |
| `aud` không chứa client ID | Từ chối |
| `azp` có nhưng không khớp client ID | Từ chối |
| `exp` đã qua | Từ chối |
| `iat` nằm quá xa trong tương lai | Từ chối theo chính sách thời gian |
| Request gửi nonce nhưng token thiếu nonce | Từ chối |
| Nonce không khớp giao dịch đang chờ | Từ chối và tiêu thụ/hủy giao dịch |
| `max_age` yêu cầu mới nhưng `auth_time` quá cũ | Yêu cầu xác thực lại hoặc từ chối kết quả hiện tại |
| JWKS có `kid` mới hợp lệ | Refresh cache có kiểm soát rồi xác minh |
| `kid` lạ không có trong JWKS sau refresh | Từ chối |
| Callback state sai hoặc đã dùng | Không gọi token endpoint, không tạo phiên |
| UserInfo `sub` khác ID token | Từ chối UserInfo response |
| Xác minh thành công nhưng session ID cũ được giữ lại | Test thất bại; phải tạo session ID mới |

Ngoài kiểm thử đơn lẻ, cần kiểm tra nhiều tab, callback lặp, refresh đồng thời, provider timeout, khóa xoay và logout. Không chỉ kiểm tra phản hồi 200; cần xác nhận không có session hoặc token bị tạo khi bất kỳ bước bắt buộc nào thất bại.

## 16. Danh sách kiểm tra trước khi tạo phiên

- Token response thuộc đúng giao dịch đã kiểm tra `state` và PKCE không?
- Client nhận ID token trong flow OIDC có scope `openid` không?
- Token được phân tích bằng thư viện phù hợp và chữ ký/giải mã được xác minh bằng khóa tin cậy không?
- Thuật toán ký có nằm trong allowlist; khóa có đúng issuer, `kid`, loại và mục đích không?
- `iss` có khớp chính xác issuer đã chọn cho giao dịch không?
- `aud` có chứa client ID; `azp` có hợp lệ nếu xuất hiện không?
- `exp`, `iat`, `nbf` và clock skew có được kiểm tra không?
- Nonce có khớp chính xác nếu client đã gửi không?
- `auth_time` có đáp ứng `max_age`/step-up khi được yêu cầu không?
- Claim `sub` có hợp lệ và tài khoản được liên kết theo `(iss, sub)` không?
- Claim tùy chọn như `acr`, `amr`, `at_hash` có được kiểm tra theo profile đã thỏa thuận không?
- Nếu gọi UserInfo, `sub` có khớp ID token không?
- Giao dịch đã được tiêu thụ và dữ liệu state/nonce/verifier tạm đã được xóa chưa?
- Session ID mới có được tạo sau xác minh; cookie có cấu hình an toàn và timeout không?
- Có log đủ điều tra nhưng đã loại bỏ token, code, cookie và credential không?

## 17. Tài liệu chuẩn nên tham khảo

- **OpenID Connect Core 1.0:** quy tắc xác minh ID token, issuer, audience, nonce, thời gian và UserInfo.
- **JSON Web Token (JWT) – RFC 7519:** cấu trúc token và các claim chuẩn như `iss`, `sub`, `aud`, `exp`, `iat`, `nbf`.
- **JSON Web Signature (JWS) – RFC 7515:** định dạng chữ ký và xác minh thông điệp đã ký.
- **JSON Web Key (JWK) – RFC 7517:** biểu diễn khóa và JWKS.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị bảo vệ authorization flow và token.
- **Proof Key for Code Exchange – RFC 7636:** PKCE bảo vệ authorization code.

ID token chỉ trở thành căn cứ đăng nhập khi client xác minh đúng nguồn phát hành, bên nhận, chữ ký, thời hạn và ràng buộc giao dịch. Sau đó ứng dụng mới liên kết chủ thể theo `(iss, sub)` và tạo session ID mới. Giữ đúng thứ tự này giúp tránh biến một token chưa được xác minh thành phiên đăng nhập có quyền truy cập hệ thống.
