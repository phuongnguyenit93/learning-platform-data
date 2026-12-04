# Nonce trong OIDC và ràng buộc ID token với yêu cầu

Trong OpenID Connect (OIDC), `nonce` là một giá trị do client tạo cho từng yêu cầu xác thực và gửi đến OpenID Provider (OP) qua authorization request. OP đưa giá trị này vào ID token được phát hành. Khi nhận ID token, client so sánh claim `nonce` với giá trị đã lưu của giao dịch ban đầu. Việc đối chiếu giúp client xác định ID token có được tạo cho đúng yêu cầu đăng nhập đang xử lý hay không, đồng thời giảm nguy cơ phát lại hoặc gắn nhầm ID token vào một phiên đăng nhập khác.

`nonce` là một phần trong bộ cơ chế bảo vệ luồng OAuth 2.0/OIDC. Nó có quan hệ với `state` và PKCE nhưng mỗi giá trị giải quyết một vấn đề khác nhau: `state` liên kết phản hồi redirect với yêu cầu của client; PKCE ràng buộc authorization code với bên khởi tạo giao dịch; `nonce` liên kết ID token với yêu cầu xác thực OIDC. Không giá trị nào thay thế việc xác minh chữ ký, issuer, audience, thời hạn và quyền của token.

Trong phạm vi **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, nonce cần được hiểu cùng Authorization Code Flow, PKCE, ID token, quản lý phiên và phòng vệ trước tấn công. Các nguyên tắc dưới đây áp dụng cho ứng dụng web, SPA, mobile và dịch vụ nói chung, không phụ thuộc một framework hay ngôn ngữ lập trình cụ thể.

## 1. `nonce` giải quyết vấn đề gì?

Một ứng dụng OIDC cần biết ID token vừa nhận có thuộc về yêu cầu đăng nhập mà ứng dụng đã khởi tạo hay không. Chỉ kiểm tra chữ ký và thời hạn chưa đủ để liên kết một token với một giao dịch cụ thể. Một ID token có thể được phát hành hợp lệ cho cùng client nhưng bị phát lại hoặc bị gắn nhầm vào một quy trình đăng nhập khác nếu ứng dụng không ràng buộc phản hồi với yêu cầu ban đầu.

Nonce cung cấp giá trị tương quan ngẫu nhiên cho yêu cầu xác thực:

1. Client sinh nonce khó đoán trước khi chuyển người dùng đến OP.
2. Client lưu nonce cùng giao dịch đăng nhập đang chờ.
3. Client gửi nonce trong authorization request.
4. OP đưa nonce vào claim `nonce` của ID token nếu nonce được gửi trong request.
5. Client xác minh ID token và đối chiếu claim này với nonce đã lưu.
6. Nếu khớp, client tiếp tục hoàn tất đăng nhập; nếu thiếu hoặc không khớp, client từ chối ID token và không tạo phiên đăng nhập.

Giá trị nonce phải riêng cho từng giao dịch. Nếu dùng lại một nonce cho nhiều lần đăng nhập, client làm suy yếu khả năng phát hiện phản hồi cũ hoặc phản hồi thuộc giao dịch khác. Nonce không chứa thông tin cá nhân, mật khẩu, quyền hay dữ liệu nghiệp vụ; nó chỉ là giá trị ngẫu nhiên dùng để liên kết yêu cầu và phản hồi.

### Nonce không tự xác minh danh tính

Nonce không chứng minh người dùng là ai và cũng không cấp quyền truy cập API. Nó chỉ có ý nghĩa khi nằm trong ID token được xác minh theo OIDC. Client vẫn phải xác minh chữ ký, issuer, audience, thời hạn và các điều kiện khác trước khi tin claim `nonce`.

Nonce cũng không thay thế việc xác thực tại OP. Người dùng có thể được xác thực bằng mật khẩu, passkey, MFA hoặc phiên SSO; nonce chỉ ràng buộc kết quả ID token của lần xác thực đó với yêu cầu do client tạo.

## 2. Vị trí của nonce trong Authorization Code Flow

Với ứng dụng web và di động hiện đại, nên dùng Authorization Code Flow kết hợp PKCE. OIDC cho phép client gửi tham số `nonce` trong authorization request. Trong Authorization Code Flow, nonce là tham số tùy chọn theo OIDC Core; khi client gửi nonce, OP phải trả giá trị tương ứng trong ID token và client phải kiểm tra. Trong triển khai thực tế, việc luôn tạo nonce cho mỗi yêu cầu đăng nhập là một biện pháp phòng vệ hữu ích, đặc biệt khi muốn liên kết rõ ID token với giao dịch.

```mermaid
sequenceDiagram
    participant U as Trình duyệt / User-agent
    participant C as OIDC Client
    participant OP as OpenID Provider
    C->>C: Tạo state, nonce và PKCE verifier/challenge
    C->>U: Redirect với state, nonce, code_challenge
    U->>OP: Authorization request
    OP->>U: Đăng nhập / MFA / consent nếu cần
    U->>OP: Hoàn tất xác thực
    OP->>U: Redirect về client với authorization code và state
    U->>C: Callback
    C->>C: Đối chiếu state, lấy verifier và nonce của giao dịch
    C->>OP: Gửi code + code_verifier đến token endpoint
    OP-->>C: ID token có claim nonce, access token
    C->>C: Xác minh chữ ký và claim của ID token
    C->>C: So sánh ID token nonce với nonce đã lưu
    C->>C: Tạo phiên nếu mọi kiểm tra đều thành công
```

Trong luồng này, trình duyệt chuyển authorization request và callback (front-channel). ID token được client nhận qua token endpoint khi đổi code (back-channel). Nonce đi trong authorization request và xuất hiện lại trong ID token; client không gửi nonce đến resource server để gọi API.

## 3. Sinh nonce đúng cách

Nonce cần được tạo bằng bộ sinh số ngẫu nhiên an toàn cho mục đích mật mã (CSPRNG). Không dùng giá trị dễ dự đoán như timestamp, số thứ tự, email, user ID, tên phiên, UUID không bảo đảm nguồn ngẫu nhiên hoặc chuỗi cố định.

Các nguyên tắc thực hành:

- Sinh nonce mới cho mỗi authorization request, kể cả khi người dùng thử đăng nhập lại.
- Dùng entropy đủ lớn; mức tối thiểu thực hành thường chọn từ 128 bit ngẫu nhiên trở lên.
- Biểu diễn bằng chuỗi an toàn cho URL, chẳng hạn Base64URL không padding hoặc hex.
- Không nhúng dữ liệu cá nhân hoặc quyền vào nonce.
- Lưu chính xác giá trị đã gửi để so sánh chính xác với claim trả về.
- Gắn nonce với đúng client, trình duyệt/phiên khởi tạo, issuer và giao dịch.
- Đặt thời hạn ngắn cho giao dịch; xóa nonce sau khi hoàn tất hoặc hết hạn.
- Không tái sử dụng nonce giữa các tab, thiết bị, client hoặc issuer.

Ví dụ tạo nonce ở mức khái niệm:

```text
random_bytes = CSPRNG(32 bytes)
nonce = BASE64URL_ENCODE_WITHOUT_PADDING(random_bytes)
```

32 byte tương đương 256 bit ngẫu nhiên. Đây là ví dụ về cách tạo giá trị có entropy cao, không phải định dạng bắt buộc của OIDC. Điều quan trọng là nguồn ngẫu nhiên an toàn, không dự đoán được, duy nhất theo giao dịch và được so sánh đúng giá trị.

Không dùng hash của email hoặc user ID làm nonce. Những dữ liệu này có cấu trúc và có thể đoán được; nonce cần được sinh độc lập với danh tính người dùng. Cũng không nên tự tạo nonce bằng cách ghép timestamp với số ngẫu nhiên ngắn vì timestamp không bổ sung entropy bảo mật đáng kể.

## 4. Lưu nonce và liên kết với giao dịch

Client phải giữ nonce từ lúc khởi tạo authorization request đến khi xác minh ID token. Dữ liệu lưu nên gắn với một transaction ID hoặc state đã được tạo cho giao dịch, không dùng một biến toàn cục dùng chung cho mọi lần đăng nhập.

Một bản ghi giao dịch có thể gồm:

```json
{
  "transaction_id": "opaque-random-transaction-id",
  "issuer": "https://id.example.org",
  "client_id": "learning-portal",
  "state": "random-state-for-this-request",
  "nonce": "random-nonce-for-this-request",
  "code_verifier": "temporary-pkce-verifier",
  "created_at": "2026-12-04T09:00:00Z",
  "expires_at": "2026-12-04T09:05:00Z",
  "consumed": false
}
```

Đây là ví dụ minh họa cấu trúc dữ liệu; không dùng các giá trị mẫu trong môi trường thật và không ghi bản ghi giao dịch đầy đủ vào log. Client chỉ cần lưu những trường cần thiết để xác minh giao dịch. Với ứng dụng có backend, có thể giữ dữ liệu ở kho giao dịch phía server và liên kết với cookie phiên trình duyệt được bảo vệ. Với public client, giữ tạm trong bộ nhớ hoặc vùng lưu trữ theo phiên phù hợp, đồng thời giảm quyền truy cập từ script khác.

### Nhiều tab hoặc nhiều giao dịch đồng thời

Người dùng có thể mở hai tab và bắt đầu hai lần đăng nhập gần như cùng lúc. Nếu client chỉ lưu một nonce duy nhất, giao dịch thứ hai có thể ghi đè dữ liệu của giao dịch thứ nhất. Khi callback đầu tiên quay lại, client sẽ so sánh ID token với nonce của giao dịch thứ hai và xử lý sai.

Mỗi giao dịch phải có state/transaction ID và nonce riêng. Khi callback về, client dùng state đã kiểm tra để tìm đúng bản ghi giao dịch. Sau khi xác minh, đánh dấu giao dịch đã tiêu thụ một cách nguyên tử để callback bị phát lại không thể hoàn tất lần nữa. Bản ghi hết hạn phải được dọn dẹp.

Không nên chỉ dùng một cookie nonce toàn cục có thể bị thay đổi bởi tab khác. Nếu kiến trúc cần cookie để liên kết giao dịch, thiết kế phải hỗ trợ nhiều giao dịch đồng thời hoặc ràng buộc từng giao dịch bằng mã định danh riêng.

## 5. Gửi nonce trong authorization request

Client gửi tham số `nonce` đến authorization endpoint cùng các tham số OIDC/OAuth khác. Ví dụ dưới đây minh họa Authorization Code + PKCE:

```http
GET /authorize?
  response_type=code&
  client_id=learning-portal&
  redirect_uri=https%3A%2F%2Fportal.example.org%2Foidc%2Fcallback&
  scope=openid%20profile&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_CHALLENGE&
  code_challenge_method=S256 HTTP/1.1
Host: id.example.org
```

Các giá trị trong ví dụ là giả lập. Trong request thực tế, client cần mã hóa URL đúng cách và gửi qua HTTPS. Không đặt `code_verifier`, client secret, access token hoặc refresh token vào authorization URL. Nonce có thể xuất hiện trong URL và được OP trả lại trong ID token, vì vậy không nên nhúng thông tin nhạy cảm vào nó hoặc ghi toàn bộ URL vào analytics/log.

OP không được tự ý thay nonce. Nếu request có nonce hợp lệ, ID token được phát hành cho giao dịch đó phải chứa cùng giá trị nonce theo quy tắc OIDC. Nếu OP không hỗ trợ hoặc không trả claim cần thiết, client phải xử lý như một lỗi xác minh, không được âm thầm bỏ qua kiểm tra.

## 6. Xác minh nonce trong ID token

ID token là JWT do OP phát hành. Claim `nonce` nằm trong payload và được bảo vệ bởi chữ ký của ID token. Client chỉ nên kiểm tra nonce sau khi đã xác minh token theo quy tắc OIDC; không đọc payload JWT chưa xác minh rồi tin claim.

### Trình tự xác minh

1. Lấy đúng giao dịch đang chờ bằng state đã kiểm tra ở callback.
2. Xác minh chữ ký ID token bằng khóa công khai tin cậy của đúng issuer, lấy từ cấu hình/metadata đã xác minh và JWKS tương ứng.
3. Kiểm tra `iss` khớp chính xác issuer được dùng trong giao dịch.
4. Kiểm tra `aud` chứa `client_id` của client; xử lý `azp` theo yêu cầu OIDC, đặc biệt khi có nhiều audience.
5. Kiểm tra `exp`, `iat` và các giới hạn thời gian liên quan; kiểm tra `nbf` nếu có.
6. Kiểm tra `sub` và các claim bắt buộc theo profile OIDC.
7. Nếu request có gửi nonce, yêu cầu ID token có claim `nonce` và so sánh chính xác với nonce của giao dịch.
8. Nếu có yêu cầu `max_age`, kiểm tra `auth_time` và điều kiện thời gian tương ứng.
9. Chỉ khi mọi kiểm tra đều thành công mới chấp nhận kết quả xác thực và tạo phiên ứng dụng.

Việc so sánh nonce là so sánh chính xác chuỗi theo giá trị đã gửi, có phân biệt chữ hoa/chữ thường. Không tự trim, chuyển chữ hoa/thường, decode hoặc chuẩn hóa theo quy tắc riêng trước khi so sánh, vì thay đổi giá trị có thể che giấu lỗi giao dịch.

Ví dụ payload minh họa của một ID token đã ký:

```json
{
  "iss": "https://id.example.org",
  "sub": "user-2481",
  "aud": "learning-portal",
  "exp": 1796375100,
  "iat": 1796374800,
  "nonce": "RANDOM_NONCE"
}
```

Payload này chỉ minh họa vị trí claim. Không được chấp nhận ID token chỉ vì payload có nonce khớp; chữ ký, issuer, audience và thời hạn vẫn phải hợp lệ. Trong ứng dụng thực tế, ID token còn có thể chứa `azp`, `auth_time`, `acr`, `amr` hoặc claim khác theo yêu cầu và cấu hình provider.

### Khi nonce thiếu hoặc không khớp

Nếu client đã gửi nonce nhưng ID token không có claim `nonce`, hoặc giá trị trả về khác với nonce đã lưu, client phải từ chối ID token. Không tạo phiên đăng nhập, không dùng `sub` hoặc email từ token đó để liên kết tài khoản và không gửi token đến API.

Client nên:

- Đánh dấu giao dịch thất bại và không cho phép callback đó hoàn tất lại.
- Xóa dữ liệu giao dịch tạm sau khi lưu thông tin điều tra tối thiểu.
- Ghi nhận loại lỗi, issuer, client ID, correlation ID và thời điểm; không ghi toàn bộ ID token hoặc nonce nếu không cần.
- Kiểm tra nguyên nhân có thể là callback bị phát lại, nhầm giao dịch, lỗi lưu trữ đa tab, sai issuer/client hoặc provider cấu hình sai.
- Yêu cầu người dùng bắt đầu một giao dịch đăng nhập mới sau khi xử lý lỗi.

Không nên tự động thử lại bằng cách bỏ qua nonce. Việc bỏ kiểm tra sẽ biến một lỗi liên kết giao dịch thành một đường chấp nhận ID token không được ràng buộc.

## 7. Phân biệt nonce, state và PKCE

Ba cơ chế này thường được gửi trong cùng authorization request, nhưng vị trí kiểm tra và mục tiêu khác nhau.

| Cơ chế | Giá trị được gửi ở đâu? | Giá trị được trả/kiểm tra ở đâu? | Mối đe dọa chính được giảm thiểu |
|---|---|---|---|
| `state` | Authorization request | AS trả state trong redirect response; client so sánh ở callback | CSRF, login CSRF và phản hồi không thuộc giao dịch đang chờ |
| `nonce` | Authorization request OIDC | OP đưa nonce vào ID token; client so sánh sau khi xác minh ID token | ID token replay hoặc ID token bị gắn nhầm vào yêu cầu xác thực khác |
| PKCE `code_challenge` | Authorization request | Client gửi `code_verifier` ở token endpoint; AS kiểm tra khớp challenge | Kẻ chặn authorization code nhưng không có verifier đổi code lấy token |

Một cách ghi nhớ:

- `state`: “Callback này có thuộc yêu cầu tôi vừa khởi tạo không?”
- PKCE: “Bên đổi code có giữ verifier của giao dịch ban đầu không?”
- `nonce`: “ID token này có được phát hành cho yêu cầu xác thực mà tôi đang kiểm tra không?”

Không nên chỉ triển khai một trong ba rồi cho rằng hai cơ chế còn lại đã được bao phủ. Với Authorization Code + PKCE và OIDC, nên dùng state, PKCE và nonce cùng nhau; mỗi giá trị phải được tạo và xác minh đúng mục đích.

## 8. Nonce liên quan thế nào đến ID token replay?

ID token là bằng chứng xác thực được ký. Nếu token bị đánh cắp hoặc phát lại, chữ ký vẫn có thể hợp lệ trong thời hạn token. Nonce giúp client phát hiện token không gắn với yêu cầu đăng nhập hiện tại, vì mỗi request có một nonce riêng và client chỉ chấp nhận ID token chứa nonce tương ứng.

Ví dụ:

1. Client tạo yêu cầu A với nonce `N_A`.
2. OP xác thực và phát hành ID token A chứa `N_A`.
3. Sau đó client bắt đầu yêu cầu B với nonce mới `N_B`.
4. Kẻ tấn công cố đưa ID token A vào quy trình B.
5. Client xác minh chữ ký và claim của token, nhưng khi so sánh nonce sẽ thấy `N_A` khác `N_B` và từ chối token.

Nonce làm cho việc gắn token cũ vào giao dịch mới khó thành công. Tuy nhiên, nonce không bảo vệ token sau khi client đã chấp nhận và tạo phiên. Nếu kẻ tấn công chiếm session cookie hoặc chiếm quyền chạy mã trong origin của ứng dụng, nonce không tự ngăn việc sử dụng phiên đó. Vì vậy, cần bảo vệ session ID, cookie, token storage, XSS, CSRF và logout/revocation.

Nonce cũng không thay thế kiểm tra `exp`. ID token có nonce khớp nhưng đã hết hạn vẫn phải bị từ chối. Tương tự, ID token có chữ ký hợp lệ nhưng `iss` hoặc `aud` không đúng cũng phải bị từ chối.

## 9. Lưu trữ và vòng đời nonce theo loại ứng dụng

### Web app có backend

Backend thường là confidential client. Khi bắt đầu đăng nhập, backend tạo state, nonce và PKCE verifier, rồi lưu trong kho giao dịch phía server với TTL ngắn. Cookie trình duyệt chỉ cần liên kết người dùng với phiên/giao dịch; không cần gửi verifier xuống trình duyệt. Khi callback về, backend tìm giao dịch bằng state, kiểm tra phiên trình duyệt, đổi code, xác minh ID token và so sánh nonce.

Sau khi giao dịch thành công hoặc thất bại, backend đánh dấu giao dịch đã tiêu thụ và xóa nonce/verifier. Nếu dùng kho phân tán, thao tác tiêu thụ phải an toàn khi nhiều instance nhận callback gần như đồng thời.

### SPA

SPA là public client; không thể giữ client secret. SPA dùng Authorization Code + PKCE. Nonce và state cần được giữ trong bộ nhớ hoặc kho theo phiên phù hợp, gắn với từng giao dịch và tránh để script bên thứ ba đọc được. Nếu dùng `sessionStorage`, cần nhớ XSS cùng origin vẫn có thể đọc dữ liệu; `localStorage` tồn tại lâu hơn và thường làm tăng thời gian phơi nhiễm.

Một kiến trúc BFF có thể giữ giao dịch và nonce ở phía server, để trình duyệt chỉ giữ cookie phiên. Dù chọn cách nào, client vẫn phải đối chiếu nonce trong ID token trước khi tạo trạng thái đăng nhập.

### Ứng dụng di động

Ứng dụng di động dùng trình duyệt hệ thống hoặc user-agent phù hợp, Authorization Code + PKCE và redirect URI được xác minh. Nonce được tạo và giữ tạm theo giao dịch trong ứng dụng; callback deep link/universal link phải được liên kết với đúng giao dịch đang chờ. Không dùng nonce cố định giữa các lần đăng nhập. Sau khi xác minh ID token, xóa nonce và dữ liệu giao dịch; token/refresh token có vòng đời lưu trữ riêng trong kho an toàn của nền tảng.

### Dịch vụ và máy-với-máy

Luồng Client Credentials thuần OAuth 2.0 cấp access token cho client/dịch vụ và không có người dùng đăng nhập qua OIDC. Vì không có ID token xác thực người dùng trong luồng này, nonce OIDC thường không được sử dụng. Nếu một dịch vụ đóng vai trò OIDC client và thực hiện yêu cầu xác thực người dùng, nó vẫn cần tạo, lưu và kiểm tra nonce như các client OIDC khác.

## 10. Các lỗi triển khai thường gặp

| Lỗi | Vì sao nguy hiểm hoặc sai | Cách xử lý |
|---|---|---|
| Không gửi nonce trong yêu cầu OIDC | Client mất cơ chế ràng buộc ID token với giao dịch | Tạo nonce mới cho từng request và gửi trong authorization request |
| Gửi nonce nhưng không kiểm tra claim | Không phát hiện ID token thiếu hoặc thuộc giao dịch khác | Xác minh chữ ký/claim rồi so sánh nonce chính xác |
| Dùng nonce cố định | Token từ giao dịch khác có thể mang cùng giá trị | Sinh nonce ngẫu nhiên riêng cho mỗi lần đăng nhập |
| Dùng timestamp hoặc email làm nonce | Giá trị dễ dự đoán hoặc tiết lộ dữ liệu cá nhân | Dùng CSPRNG với entropy cao |
| Lưu một nonce toàn cục cho mọi tab | Giao dịch đồng thời ghi đè hoặc dùng nhầm nonce | Lưu theo state/transaction ID và tiêu thụ từng giao dịch |
| Tin claim nonce trước khi xác minh chữ ký | Kẻ tấn công có thể sửa payload JWT | Xác minh chữ ký và claim bảo mật trước khi tin nonce |
| Chấp nhận ID token thiếu nonce dù request có gửi | Bỏ qua ràng buộc mà client đã yêu cầu | Từ chối token và điều tra provider/cấu hình |
| Bỏ qua mismatch để tránh lỗi đăng nhập | Có thể chấp nhận token replay hoặc nhầm giao dịch | Dừng giao dịch, xóa dữ liệu tạm và yêu cầu đăng nhập lại |
| Dùng nonce thay cho state | Không kiểm tra được callback response theo giao dịch | Kiểm tra state ở callback và nonce trong ID token |
| Dùng nonce thay cho PKCE | Không bảo vệ authorization code bị chặn | Dùng PKCE S256 và gửi verifier ở token endpoint |
| Ghi nonce/ID token vào log không kiểm soát | Tăng dữ liệu có thể hỗ trợ phát lại hoặc lộ thông tin | Redact dữ liệu nhạy cảm, chỉ log mã giao dịch và loại lỗi |

## 11. Ví dụ xử lý nonce thành công và thất bại

Giả sử client tạo giao dịch đăng nhập với state `S_1`, nonce `N_1` và PKCE verifier `V_1`. Client gửi challenge tính từ `V_1` đến OP. Sau khi người dùng xác thực, OP redirect về client với code và state `S_1`. Client kiểm tra state, đổi code cùng `V_1` và nhận ID token.

Nếu ID token đã được xác minh và chứa `nonce=N_1`, client đánh dấu giao dịch hoàn tất, xóa nonce/verifier tạm và tạo phiên ứng dụng. Nếu token chứa `nonce=N_2`, thiếu nonce hoặc chữ ký/issuer/audience/thời hạn không hợp lệ, client từ chối toàn bộ kết quả. Không sử dụng một phần claim trong token bị từ chối để đăng nhập hoặc liên kết tài khoản.

```text
Giao dịch đã lưu:
  state = S_1
  nonce = N_1
  code_verifier = V_1

Callback:
  state = S_1  -> khớp

Token response:
  ID token signature = hợp lệ
  iss = issuer tin cậy
  aud = client_id
  exp = chưa hết hạn
  nonce = N_1  -> khớp

Kết quả: chấp nhận kết quả xác thực, tiêu thụ giao dịch, tạo phiên.
```

Trường hợp sai nonce:

```text
Giao dịch đã lưu:
  nonce = N_1

ID token đã xác minh chữ ký:
  nonce = N_2

Kết quả: từ chối ID token, không tạo phiên, ghi nhận lỗi đã làm sạch.
```

## 12. Danh sách kiểm tra bảo mật nonce

- Client có sinh nonce mới bằng CSPRNG cho từng OIDC authorization request không?
- Nonce có đủ entropy, không dự đoán được và không chứa dữ liệu cá nhân không?
- Nonce có được lưu cùng state/transaction ID, issuer và client ID của đúng giao dịch không?
- Nhiều tab hoặc nhiều yêu cầu đồng thời có được xử lý độc lập không?
- Giao dịch có TTL ngắn và cơ chế tiêu thụ một lần không?
- Client có gửi nonce trong authorization request không?
- Client có xác minh chữ ký, issuer, audience, thời hạn và các claim cần thiết trước khi tin nonce không?
- Nếu request có nonce, ID token thiếu hoặc sai nonce có bị từ chối hoàn toàn không?
- Nonce/verifier có được xóa sau callback, lỗi hoặc hết hạn không?
- Log, analytics, crash report và URL có tránh lưu token/nonce/giao dịch nhạy cảm không?
- Client có dùng state để kiểm tra callback và PKCE để ràng buộc code, thay vì kỳ vọng nonce làm thay tất cả không?
- Session cookie và token sau đăng nhập có được bảo vệ riêng không?

## 13. Tài liệu chuẩn nên tham khảo

- **OpenID Connect Core 1.0:** định nghĩa tham số `nonce`, claim nonce trong ID token và quy tắc xác minh ID token.
- **OAuth 2.0 – RFC 6749:** mô tả authorization request/response và Authorization Code Grant.
- **Proof Key for Code Exchange – RFC 7636:** cơ chế PKCE ràng buộc authorization code với client.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị giảm rủi ro replay, CSRF và đánh cắp code/token.
- **OpenID Connect Discovery 1.0:** cách client tìm metadata và khóa công khai của OpenID Provider.

Nonce là một giá trị nhỏ nhưng có vai trò quan trọng trong việc liên kết ID token với đúng yêu cầu xác thực. Khi client sinh nonce riêng, lưu đúng giao dịch, kiểm tra claim sau khi xác minh token và từ chối mọi mismatch, ứng dụng có thể giảm nguy cơ replay và nhầm lẫn giữa các phiên đăng nhập. Hiệu quả đó chỉ đầy đủ khi state, PKCE, kiểm tra token và quản lý phiên cũng được triển khai đúng mục đích.
