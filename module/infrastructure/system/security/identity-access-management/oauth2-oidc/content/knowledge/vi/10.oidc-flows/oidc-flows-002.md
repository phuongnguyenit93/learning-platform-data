# ID token được cấp tại token endpoint

Trong OpenID Connect (OIDC), **ID token** là bằng chứng do OpenID Provider phát hành để client biết rằng một issuer đã xác thực một subject theo một giao dịch đăng nhập cụ thể. Với Authorization Code Flow, client nhận authorization code qua redirect của trình duyệt, sau đó gửi code đến **token endpoint** để đổi token. Khi yêu cầu có scope `openid` và được chấp thuận, token response tại endpoint này chứa ID token cùng access token; refresh token có thể được cấp thêm tùy chính sách.

Điểm quan trọng là ID token trong Code Flow được trả về qua kênh back-channel giữa client và token endpoint. Trình duyệt chỉ mang authorization code trong callback. Client xác minh ID token rồi mới thiết lập danh tính và phiên đăng nhập của ứng dụng. Access token có mục đích khác: nó được gửi đến resource server để gọi API. Không dùng ID token thay access token, cũng không coi việc giải mã JWT là đủ để tin danh tính.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, nội dung này giúp phân biệt xác thực OIDC với ủy quyền OAuth 2.0, hiểu vị trí phát hành ID token trong luồng Authorization Code và kiểm tra các claim trước khi tạo phiên. Các nguyên tắc áp dụng chung cho ứng dụng web, SPA, mobile và dịch vụ, không phụ thuộc Java, Spring hoặc framework cụ thể.

## ID token là gì và được cấp ở đâu?

OIDC bổ sung một lớp xác thực danh tính trên OAuth 2.0. Khi client gửi authorization request có scope `openid`, client đang yêu cầu một giao dịch OIDC. Nếu giao dịch thành công, OpenID Provider có thể phát hành ID token theo các quy tắc OIDC.

Trong Authorization Code Flow, trình tự có hai chặng chính:

1. **Front-channel:** client chuyển user agent đến authorization endpoint. Sau khi người dùng xác thực và xử lý consent, authorization server chuyển hướng về callback với authorization code và `state`.
2. **Back-channel:** client kiểm tra `state`, sau đó gửi authorization code đến token endpoint cùng các tham số cần thiết. Token endpoint xác minh code, client authentication nếu có, PKCE và các ràng buộc khác. Nếu hợp lệ, nó trả token response có ID token.

ID token thường là JWT được ký bởi OpenID Provider. Token có thể được mã hóa nếu client và provider đã thương lượng hỗ trợ cơ chế mã hóa theo OIDC. Client cần xử lý đúng cấu hình thuật toán đã đăng ký và metadata của issuer. Một JWT có thể đọc được phần header và payload mà chưa cần khóa; điều đó không chứng minh chữ ký hợp lệ hoặc token đáng tin cậy.

ID token trả lời câu hỏi: **issuer nào đã xác thực subject nào, cho client nào, vào thời điểm nào và theo ngữ cảnh xác thực nào?** Nó không phải giấy phép tổng quát để truy cập API. Phạm vi sử dụng của token được giới hạn bởi issuer, audience, thời hạn và các quy tắc xác minh OIDC.

## Luồng Authorization Code nhận ID token tại token endpoint

Client thường bắt đầu bằng một authorization request có `response_type=code`, `client_id`, `redirect_uri` và scope chứa `openid`. Client cũng nên tạo `state`, dùng PKCE với `S256`; trong OIDC, nên tạo `nonce` để liên kết ID token với giao dịch đang thực hiện.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as OIDC client
    participant AS as OpenID Provider / Authorization Server
    participant API as Resource Server
    U->>C: Chọn đăng nhập
    C->>C: Tạo state, nonce, code_verifier
    C->>AS: /authorize response_type=code, scope=openid, code_challenge
    AS->>U: Xác thực và xử lý consent
    U->>AS: Hoàn tất xác thực
    AS-->>C: Redirect callback với code và state
    C->>C: Kiểm tra state và transaction
    C->>AS: /token với code, redirect_uri, code_verifier
    AS->>AS: Kiểm tra code, client, redirect URI và PKCE
    AS-->>C: Token response gồm ID token và access token
    C->>C: Xác minh ID token, kiểm tra nonce
    C->>C: Tạo phiên đăng nhập ứng dụng
    C->>API: Gọi API bằng access token
    API-->>C: Trả dữ liệu theo quyền được cấp
```

Các bước cụ thể:

1. **Khởi tạo giao dịch.** Client tạo state ngẫu nhiên gắn với phiên hoặc transaction hiện tại. Với OIDC, client tạo nonce ngẫu nhiên và lưu lại để kiểm tra. Client tạo `code_verifier` đủ mạnh rồi tính `code_challenge` theo `S256`.
2. **Gửi authorization request.** Client yêu cầu `response_type=code`, `scope=openid` và các scope cần thiết khác. Request có `redirect_uri`, `state`, `nonce`, `code_challenge` và `code_challenge_method=S256`.
3. **Xác thực tại provider.** Người dùng đăng nhập bằng cơ chế do provider quản lý. Provider có thể áp dụng MFA, xác thực lại hoặc consent theo chính sách của tổ chức.
4. **Nhận callback.** Provider chuyển trình duyệt về redirect URI với authorization code và state, hoặc thông tin lỗi. Client kiểm tra state và transaction trước khi xử lý code.
5. **Đổi code tại token endpoint.** Client gửi `grant_type=authorization_code`, code, redirect URI phù hợp và code verifier. Confidential client xác thực theo phương thức đã đăng ký; public client không thể giữ một client secret dùng chung.
6. **Nhận token response.** Token endpoint trả access token và ID token; có thể kèm refresh token, thời hạn và scope. Nếu không yêu cầu OIDC bằng `openid`, client không được mặc định sẽ nhận ID token.
7. **Xác minh ID token.** Client kiểm tra chữ ký, issuer, audience, thời hạn, nonce nếu đã gửi và các điều kiện OIDC liên quan. Chỉ sau khi xác minh thành công, client mới sử dụng claim để thiết lập danh tính.
8. **Tạo phiên và gọi API.** Ứng dụng tạo phiên đăng nhập riêng. Khi gọi API, client gửi access token đến resource server đúng audience; không gửi ID token thay thế.

## Token response tại token endpoint

Một phản hồi thành công trong OIDC Code Flow có thể chứa các trường sau:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 900,
  "id_token": "SIGNED_ID_TOKEN_VALUE",
  "refresh_token": "OPTIONAL_REFRESH_TOKEN",
  "scope": "openid profile email orders.read"
}
```

Đây là ví dụ minh họa; không phải mọi response đều có refresh token hoặc trường scope. Thời hạn, scope và các trường bổ sung phụ thuộc grant, policy và profile của provider.

| Trường | Ý nghĩa |
| --- | --- |
| `access_token` | Credential để client gọi resource server trong phạm vi được cấp. |
| `token_type` | Loại token; với bearer token, client gửi token trong header Authorization theo RFC 6750. |
| `expires_in` | Thời gian sống của access token tính bằng giây nếu được trả về. |
| `id_token` | ID token OIDC chứa các claim về issuer, subject, audience và ngữ cảnh xác thực. |
| `refresh_token` | Token tùy chọn để xin access token mới theo grant đã cấp; phải được bảo vệ như credential có giá trị cao. |
| `scope` | Scope được cấp nếu response cần nêu rõ phạm vi khác với yêu cầu hoặc theo profile áp dụng. |

`id_token` chỉ xuất hiện khi client thực hiện một yêu cầu OIDC hợp lệ có scope `openid`. OAuth 2.0 thuần không định nghĩa ID token. Nếu ứng dụng chỉ dùng OAuth để truy cập API, token response có thể chỉ chứa access token và các trường OAuth liên quan.

Token endpoint phải được gọi qua HTTPS. Token response chứa credential, nên client không lưu vào log, URL, analytics hoặc báo cáo lỗi. Các header `Cache-Control: no-store` và `Pragma: no-cache` thường được dùng để ngăn response nhạy cảm bị cache.

## Các claim quan trọng trong ID token

ID token là JWT, gồm header, payload và chữ ký. Payload chứa các claim. Một số claim tiêu chuẩn thường gặp:

| Claim | Ý nghĩa và cách sử dụng |
| --- | --- |
| `iss` | Issuer đã phát hành ID token. Client phải so khớp chính xác với issuer đáng tin cậy đã cấu hình. |
| `sub` | Subject identifier của người dùng trong phạm vi issuer. Cặp `iss` + `sub` là định danh liên kết đáng tin cậy hơn email. |
| `aud` | Audience, phải chứa `client_id` của OIDC client nhận token. |
| `exp` | Thời điểm hết hạn. Client không được chấp nhận ID token đã hết hạn. |
| `iat` | Thời điểm token được phát hành. Có thể dùng để phát hiện token phát hành bất thường hoặc quá cũ theo policy. |
| `nonce` | Giá trị client gửi trong authorization request; nếu request có nonce, client phải kiểm tra giá trị khớp. |
| `auth_time` | Thời điểm người dùng được xác thực, được dùng khi client yêu cầu hoặc policy cần kiểm tra độ mới của lần xác thực. |
| `azp` | Authorized party. Khi có nhiều audience, client cần xử lý theo quy tắc OIDC; nếu claim này có mặt, giá trị phải phù hợp với client_id. |
| `acr` | Authentication Context Class Reference, mô tả ngữ cảnh/mức xác thực theo quy ước provider và profile. |
| `amr` | Authentication Methods References, mô tả phương thức xác thực được sử dụng nếu provider phát hành. |
| `sid` | Session identifier của phiên provider nếu được hỗ trợ, có thể liên quan đến cơ chế logout/session management. |
| `email`, `email_verified` | Thông tin email và trạng thái xác minh nếu provider phát hành. Không mặc định email là định danh bất biến. |

Không phải ID token nào cũng chứa tất cả claim này. Client phải biết claim nào là bắt buộc theo OIDC Core, claim nào chỉ xuất hiện khi yêu cầu hoặc theo policy, và claim nào phụ thuộc provider. Ví dụ, `auth_time` có ý nghĩa đặc biệt khi client gửi `max_age`; `acr` và `amr` chỉ nên được dùng cho quyết định bảo mật nếu giá trị và mức bảo đảm đã được thống nhất với provider.

### Liên kết tài khoản bằng issuer và subject

`sub` là định danh subject trong phạm vi issuer. Hai provider có thể phát hành cùng một giá trị `sub` cho hai người khác nhau; một provider cũng có thể có subject identifier khác nhau giữa các client nếu dùng pairwise subject. Vì vậy, không nên dùng riêng `sub` làm khóa toàn cục.

Ứng dụng nên liên kết tài khoản theo cặp `(iss, sub)`. Email, tên hiển thị hoặc username có thể thay đổi, chưa xác minh hoặc bị tái sử dụng theo chính sách của provider. Nếu nghiệp vụ cần dùng email để tìm tài khoản, cần kiểm tra `email_verified` và quy tắc liên kết tài khoản an toàn, tránh tự động gộp hai tài khoản chỉ vì email giống nhau.

## Xác minh ID token trước khi tin claim

Giải mã JWT chỉ là đọc header và payload. Client phải xác minh chữ ký và các điều kiện OIDC trước khi dùng ID token để đăng nhập. Một token có cấu trúc hợp lệ vẫn có thể do issuer giả phát hành, dành cho client khác, đã hết hạn hoặc bị phát lại.

Các bước kiểm tra chính:

1. **Xác định issuer tin cậy.** Issuer phải đến từ cấu hình được quản trị hoặc onboarding đã xác minh. Không lấy issuer tùy ý từ nội dung token để tự động chọn provider.
2. **Lấy khóa công khai đúng issuer.** Dùng `jwks_uri` trong discovery metadata đã xác minh qua HTTPS. Chọn khóa phù hợp, thường theo `kid`, và kiểm tra khóa/thuật toán theo allowlist. Không tin URL khóa tùy ý do header token chỉ định.
3. **Xác minh chữ ký.** Kiểm tra JWS bằng khóa công khai của issuer và thuật toán được phép. Không chấp nhận thuật toán `none`, thuật toán yếu hoặc bỏ qua xác minh chữ ký.
4. **Kiểm tra `iss`.** Giá trị claim phải khớp chính xác issuer đã cấu hình và metadata được tin cậy.
5. **Kiểm tra `aud`.** Audience phải chứa `client_id` của ứng dụng. Nếu có nhiều audience, xử lý `azp` theo quy tắc OIDC; nếu `azp` xuất hiện, xác nhận nó khớp client hiện tại.
6. **Kiểm tra thời gian.** `exp` phải ở tương lai; kiểm tra các giới hạn thời gian khác nếu token/profile có quy định. Có thể cho phép clock skew nhỏ, được cấu hình rõ ràng, không kéo dài thời hạn tùy tiện.
7. **Kiểm tra nonce.** Nếu authorization request đã gửi nonce, claim nonce trong ID token phải khớp với giá trị được lưu cho đúng transaction. Sau khi dùng, transaction/nonce không được tái sử dụng.
8. **Kiểm tra điều kiện xác thực.** Nếu yêu cầu `max_age`, kiểm tra `auth_time`; nếu nghiệp vụ yêu cầu mức xác thực cụ thể, kiểm tra `acr`/`amr` theo profile và cam kết của provider.
9. **Kiểm tra subject.** Claim `sub` phải có giá trị hợp lệ và được dùng trong phạm vi issuer. Khi gọi UserInfo, claim `sub` trả về phải khớp `sub` trong ID token.

Nếu một bước bắt buộc thất bại, client phải từ chối ID token và không tạo phiên đăng nhập từ token đó. Không bỏ qua lỗi chữ ký, issuer hoặc audience để “thử tiếp”. Khi khóa không tìm thấy do provider vừa xoay JWKS, client có thể refresh JWKS theo cơ chế cache có kiểm soát rồi xác minh lại; không tự chấp nhận token chưa xác minh.

## Nonce, state và PKCE trong cùng một giao dịch

OIDC Code Flow thường dùng đồng thời state, nonce và PKCE. Mỗi cơ chế giải quyết một rủi ro riêng:

| Giá trị | Kiểm tra ở đâu | Vai trò |
| --- | --- | --- |
| `state` | Callback redirect trước token exchange | Liên kết phản hồi với authorization request và hỗ trợ chống CSRF/login CSRF. |
| `code_verifier` | Token endpoint khi đổi code | Chứng minh client đang đổi code có verifier tương ứng với challenge ban đầu. |
| `nonce` | Claim của ID token sau token exchange | Liên kết ID token với authorization request OIDC, hỗ trợ phát hiện token bị phát lại hoặc gắn nhầm giao dịch. |

Client tạo các giá trị ngẫu nhiên mới cho từng giao dịch, lưu chúng gắn với đúng session/transaction và xóa sau khi hoàn tất hoặc thất bại. `state` không thay thế nonce; PKCE cũng không thay thế xác minh ID token. Việc code đổi thành công chỉ cho biết token endpoint chấp nhận grant, client vẫn phải xác minh ID token.

## ID token khác access token như thế nào?

Hai token thường được trả trong cùng token response nhưng có audience và mục đích khác nhau.

| Tiêu chí | ID token | Access token |
| --- | --- | --- |
| Mục đích | Thông báo kết quả xác thực và danh tính subject cho OIDC client. | Cho phép client truy cập resource server/API trong phạm vi được cấp. |
| Audience | Client đã thực hiện yêu cầu OIDC. | API/resource đích. |
| Người tiêu thụ | OIDC client. | Resource server. |
| Nội dung | Claim về issuer, subject, audience và ngữ cảnh xác thực. | Quyền/scope, subject hoặc thông tin phục vụ API theo profile token. |
| Định dạng | JWT theo OIDC, có chữ ký và có thể được mã hóa. | Có thể opaque hoặc JWT; OAuth không bắt buộc một định dạng duy nhất. |
| Kiểm tra | Client xác minh theo quy tắc OIDC. | Resource server xác minh theo hợp đồng/profile access token của API. |

Không gửi ID token trong header `Authorization: Bearer` đến API thay access token. API không nên chấp nhận ID token chỉ vì chữ ký hợp lệ; audience của ID token thường là client, không phải API. Ngược lại, client không nên dùng access token để tự kết luận người dùng đã đăng nhập theo OIDC, vì access token có thể opaque hoặc đại diện cho workload thay vì người dùng.

Trong Code Flow thuần, ID token được phát hành tại token endpoint cùng token response. Các claim hash như `c_hash` hoặc `at_hash` thường gắn với các flow có code/access token được trả qua front-channel; chúng không phải lý do để bỏ qua các bước xác minh ID token trong Code Flow. Nếu provider/profile có yêu cầu claim bổ sung, client phải áp dụng đúng đặc tả của profile đó.

## UserInfo endpoint bổ sung thông tin hồ sơ

ID token thường chỉ chứa một tập claim cần thiết để xác định subject và kết quả xác thực. Nếu client cần thêm thông tin hồ sơ, OIDC định nghĩa UserInfo endpoint. Client gửi access token phù hợp đến endpoint này; provider trả các claim người dùng được phép chia sẻ.

Ví dụ phản hồi UserInfo có thể gồm:

```json
{
  "sub": "user-83a1",
  "name": "Nguyen An",
  "preferred_username": "an.nguyen",
  "email": "an@example.com",
  "email_verified": true
}
```

Client phải xác nhận `sub` trong UserInfo response khớp `sub` của ID token đã xác minh. Nếu không khớp, không được ghép thông tin hồ sơ này vào phiên người dùng hiện tại. UserInfo không thay thế ID token và cũng không tự cấp quyền nghiệp vụ cho API.

## Sau khi xác minh ID token: tạo phiên ứng dụng

ID token chứng minh kết quả xác thực trong phạm vi OIDC; ứng dụng thường tạo phiên đăng nhập riêng để duy trì trạng thái người dùng. Với web có backend, server có thể tạo session cookie `Secure`, `HttpOnly` và `SameSite` phù hợp. Với SPA hoặc mobile, cách quản lý phiên và lưu token phụ thuộc kiến trúc, khả năng bảo vệ của nền tảng và việc có BFF hay không.

Một số nguyên tắc:

- Chỉ tạo phiên sau khi ID token được xác minh đầy đủ.
- Dùng `(iss, sub)` làm khóa liên kết danh tính với provider.
- Đổi session identifier sau khi đăng nhập hoặc nâng quyền để giảm session fixation.
- Đặt thời hạn phiên ứng dụng và chính sách không hoạt động; không mặc định phiên ứng dụng phải sống bằng thời hạn ID token.
- Không coi ID token là session cookie hoặc dùng nó làm token truy cập API.
- Khi đăng xuất, xử lý phiên cục bộ và refresh token theo chính sách; logout tại provider là một cơ chế riêng.
- Nếu cần cập nhật claim hoặc xác thực lại, thực hiện luồng OIDC phù hợp thay vì tin một ID token cũ vô thời hạn.

ID token có thời hạn riêng. Sau khi ứng dụng đã xác minh và tạo phiên, không nhất thiết phải gửi ID token cho mọi request của ứng dụng. Nếu cần xác thực lại theo thời gian hoặc mức độ, ứng dụng có thể yêu cầu provider thực hiện xác thực mới bằng các tham số OIDC phù hợp và kiểm tra claim kết quả.

## Lỗi thường gặp khi nhận ID token

| Tình huống | Cách xử lý |
| --- | --- |
| Token response không có `id_token` dù client yêu cầu OIDC | Kiểm tra scope `openid`, grant, response và cấu hình provider; không tự tạo danh tính từ access token. |
| Chữ ký không hợp lệ hoặc không tìm thấy khóa | Từ chối token; refresh JWKS có kiểm soát khi phù hợp, sau đó xác minh lại. |
| `iss` không khớp | Từ chối token và điều tra issuer/tenant mix-up. |
| `aud` không chứa client_id | Từ chối vì token không được phát hành cho client này. |
| `exp` đã qua | Từ chối token; khởi tạo xác thực mới theo chính sách. |
| Nonce không khớp | Từ chối token và transaction; không tạo phiên. |
| UserInfo `sub` khác ID token `sub` | Từ chối ghép dữ liệu hồ sơ và ghi nhận lỗi an toàn. |
| Claim email chưa xác minh | Không dùng email làm bằng chứng liên kết tài khoản nếu policy yêu cầu email đã xác minh. |
| ID token được gửi đến API | API từ chối nếu token không phải access token đúng audience/profile. |

Client nên phân loại lỗi cấu hình provider, lỗi token và lỗi giao dịch để hỗ trợ vận hành. Không ghi toàn bộ ID token, access token, authorization code hoặc refresh token vào log. Dùng correlation ID và các mã lỗi không nhạy cảm để điều tra.

## Bảo vệ ID token và khóa xác minh

ID token là dữ liệu xác thực có giá trị cao. Nếu bị đánh cắp, nó có thể bị sử dụng trong một số kịch bản replay trong thời hạn hiệu lực nếu hệ thống chấp nhận token mà không có biện pháp ràng buộc bổ sung. Client cần bảo vệ token và kênh xác minh:

- Chỉ trao đổi token qua HTTPS và xác minh chứng thư TLS.
- Không đưa ID token vào URL, query string, log, analytics hoặc thông báo lỗi.
- Lưu token ở nơi phù hợp với kiến trúc; với web có backend, ưu tiên giữ token phía server khi có thể. Cookie phiên cần thuộc tính bảo mật và cơ chế chống CSRF phù hợp.
- Với SPA/mobile public client, không nhúng client secret; dùng Authorization Code + PKCE và kho lưu trữ phù hợp với nền tảng. Hạn chế token tồn tại lâu trong vùng JavaScript có thể đọc.
- Lấy JWKS từ issuer đã được xác minh, cache có thời hạn và hỗ trợ key rotation. Không lấy khóa từ URL không tin cậy trong header token.
- Chỉ cho phép thuật toán đã đánh giá; không hạ cấp hoặc bỏ qua chữ ký khi gặp lỗi.
- Giới hạn scope và thời hạn access token theo nhu cầu API; refresh token phải có rotation/reuse detection nếu provider hỗ trợ và được lưu an toàn.
- Kiểm tra `nonce`, `state` và PKCE theo đúng vai trò; không xem một cơ chế là thay thế cho cơ chế khác.

## Ví dụ tổng hợp: đăng nhập vào cổng đơn hàng

Một nhân viên mở cổng đơn hàng và chọn đăng nhập bằng OpenID Provider của tổ chức. Cổng ứng dụng là OIDC client, còn API đơn hàng là resource server.

1. Client tạo state, nonce và PKCE verifier; lưu transaction gắn với browser session.
2. Client chuyển trình duyệt đến authorization endpoint với `response_type=code`, `scope=openid profile orders.read`, `state`, `nonce` và PKCE challenge.
3. Provider xác thực nhân viên và xử lý consent/policy, rồi redirect callback với code và state.
4. Client xác minh state, consume transaction và gửi code cùng verifier đến token endpoint. Nếu client là confidential, nó xác thực theo phương thức đã đăng ký.
5. Token endpoint trả ID token và access token. Client xác minh chữ ký ID token, issuer, audience, thời hạn và nonce. Cặp `(iss, sub)` được dùng để liên kết tài khoản nhân viên.
6. Client tạo phiên ứng dụng riêng. Khi cần xem đơn hàng, nó gửi access token đến API orders; API xác minh audience, scope `orders.read` và quyền truy cập dữ liệu theo tenant/ownership.
7. Nếu client cần tên hoặc email, nó có thể gọi UserInfo bằng access token và xác nhận `sub` trả về khớp ID token.

Trong tình huống này, ID token giúp client xác nhận người dùng đã đăng nhập tại provider; access token cho phép gọi API theo quyền đã cấp; API vẫn quyết định nhân viên có được xem từng đơn hàng hay không.

## Bảng kiểm triển khai

Trước khi đưa OIDC Code Flow vào vận hành, cần kiểm tra:

| Nhóm | Điều cần xác nhận |
| --- | --- |
| Authorization request | Có `response_type=code`, scope `openid`, redirect URI đã đăng ký, state và PKCE `S256`; nonce được tạo và lưu nếu sử dụng. |
| Token exchange | Dùng token endpoint của issuer đã tin cậy; gửi code, redirect URI phù hợp và code verifier; xác thực confidential client đúng phương thức. |
| Token response | Nhận ID token khi dùng OIDC; không cache/log response chứa credential. |
| Chữ ký và khóa | Xác minh chữ ký bằng JWKS đúng issuer, thuật toán nằm trong allowlist và hỗ trợ xoay khóa. |
| Claim | Kiểm tra `iss`, `sub`, `aud`, `exp`, `iat`, nonce và `azp` khi áp dụng; kiểm tra `auth_time` nếu đã yêu cầu. |
| UserInfo | Dùng access token phù hợp và so khớp `sub` với ID token. |
| Phiên | Chỉ tạo phiên sau xác minh; dùng `(iss, sub)`; bảo vệ cookie/token và quản lý logout riêng. |
| API | Chỉ gửi access token đến resource server đúng audience; API tự xác minh token và quyền tài nguyên. |
| Lỗi | Từ chối token sai chữ ký/issuer/audience/nonce/thời hạn; không fallback sang giải mã JWT đơn thuần. |

## Những lỗi thiết kế thường gặp

- **Nghĩ ID token được trả về từ authorization endpoint trong Code Flow.** Với Code Flow, client nhận code qua redirect rồi đổi code tại token endpoint để nhận ID token.
- **Dùng access token thay ID token để đăng nhập.** Access token dành cho resource server và có thể opaque hoặc đại diện cho workload. Dùng OIDC ID token để xác minh danh tính client-side.
- **Dùng ID token để gọi API.** Audience của ID token thường là client. API cần access token dành cho chính resource server.
- **Chỉ giải mã JWT mà không xác minh chữ ký.** Phải xác minh khóa, thuật toán, issuer, audience, thời hạn và nonce trước khi tin claim.
- **Chỉ kiểm tra `sub` mà bỏ qua `iss`.** Subject chỉ có ý nghĩa trong phạm vi issuer; liên kết tài khoản bằng cặp `(iss, sub)`.
- **Bỏ qua nonce dù đã gửi trong request.** Nonce phải khớp ID token của đúng transaction; nếu không, từ chối token.
- **Coi email là định danh bất biến.** Email có thể thay đổi hoặc chưa xác minh; dùng subject theo issuer và kiểm tra `email_verified` khi cần.
- **Cho rằng mọi claim đều luôn có mặt.** Phân biệt claim bắt buộc, claim theo yêu cầu và claim phụ thuộc provider/profile.
- **Không phân biệt phiên ứng dụng với phiên provider và token.** Quản lý thời hạn, refresh và logout theo từng vòng đời.

Trong Authorization Code Flow của OIDC, ID token được cấp tại token endpoint sau khi client đổi authorization code. Client phải xác minh token và các claim theo issuer, audience, thời hạn và nonce trước khi tạo phiên đăng nhập. Access token tiếp tục được dùng cho API theo audience và scope tương ứng. Giữ đúng ranh giới này giúp ứng dụng xác thực người dùng chính xác, tránh nhầm token và triển khai OIDC an toàn trên web, mobile và các dịch vụ.
