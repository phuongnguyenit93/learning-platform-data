# Yêu cầu nonce và kiểm tra theo luồng sử dụng

OpenID Connect (OIDC) bổ sung lớp xác thực danh tính lên trên OAuth 2.0. Trong một giao dịch OIDC, **`nonce`** là giá trị do client tạo và gửi trong Authentication Request để liên kết ID token được phát hành với đúng yêu cầu đăng nhập đã khởi tạo. Khi nhận ID token, Relying Party (RP) kiểm tra claim `nonce` trong token có khớp chính xác với giá trị đã lưu của giao dịch hay không. Cơ chế này giúp phát hiện ID token bị phát lại hoặc bị đưa vào nhầm giao dịch.

Yêu cầu và cách kiểm tra nonce phụ thuộc luồng OIDC. Với Authorization Code Flow thuần (`response_type=code`), nonce là tùy chọn ở cấp giao thức; nếu RP gửi nonce thì OP phải đưa giá trị đó vào ID token và RP phải xác minh. Với Implicit Flow và Hybrid Flow, ID token được trả qua front-channel trong authorization response, vì vậy nonce là bắt buộc để ràng buộc token với yêu cầu xác thực. Dù dùng luồng nào, nonce cũng phải được tạo riêng cho từng giao dịch và kiểm tra cùng các bước xác minh chữ ký, issuer, audience và thời hạn.

Bài học này thuộc phạm vi bảo mật OAuth 2.0/OIDC tổng quát, áp dụng cho web server, SPA, native app và dịch vụ. OAuth 2.0 tập trung vào ủy quyền; OIDC xác nhận danh tính người dùng. `nonce`, `state` và PKCE bảo vệ các mối liên kết khác nhau trong luồng, nên không thể dùng một cơ chế thay cho tất cả.

## 1. Nonce là gì và giải quyết vấn đề nào?

`nonce` là một chuỗi ngẫu nhiên được RP tạo trước khi chuyển người dùng đến OP. RP gửi nonce trong Authentication Request. Nếu OP nhận nonce, OP phải đưa nguyên giá trị đó vào claim `nonce` của ID token được phát hành cho giao dịch. Khi nhận ID token, RP so sánh claim này với giá trị nonce đã lưu.

Ví dụ về một yêu cầu OIDC:

```http
GET /authorize?
  response_type=code&
  client_id=employee-portal&
  redirect_uri=https%3A%2F%2Fportal.example.com%2Foidc%2Fcallback&
  scope=openid%20profile&
  state=STATE_VALUE&
  nonce=NONCE_VALUE&
  code_challenge=CODE_CHALLENGE&
  code_challenge_method=S256
```

Các giá trị trong ví dụ chỉ minh họa tên tham số. Trong thực tế, `state`, `nonce` và PKCE verifier phải được tạo bằng bộ sinh số ngẫu nhiên mật mã an toàn (CSPRNG), có giá trị riêng cho từng giao dịch. RP lưu nonce trong bản ghi giao dịch đang chờ, cùng với state, verifier, issuer, client ID, redirect URI và thời hạn.

Khi OP trả ID token, payload đã xác minh có thể chứa:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-8f31a2",
  "aud": "employee-portal",
  "exp": 1796400000,
  "iat": 1796396400,
  "nonce": "NONCE_VALUE"
}
```

RP phải so sánh `nonce` trong ID token với giá trị của đúng giao dịch đã khởi tạo. Nếu thiếu claim khi RP đã gửi nonce, hoặc giá trị không khớp, RP từ chối ID token và không tạo phiên đăng nhập.

### 1.1. Nonce giúp chống replay như thế nào?

Giả sử kẻ tấn công lấy được một ID token hợp lệ từ lần đăng nhập trước. Chữ ký của token vẫn có thể hợp lệ và token có thể chưa hết hạn. Nếu RP chỉ kiểm tra chữ ký, issuer, audience và thời hạn, token cũ có thể được đưa vào một ngữ cảnh mới nếu các điều kiện khác vẫn trùng khớp.

Nonce riêng cho từng yêu cầu khiến token cũ mang nonce cũ. Khi token đó được đưa vào giao dịch mới, RP so sánh với nonce mới và phát hiện không khớp. Vì vậy, nonce giúp ràng buộc ID token với một lần xác thực cụ thể, thay vì chỉ xác nhận token do OP phát hành.

Nonce không làm ID token trở nên bí mật. Nó là giá trị liên kết giao dịch, có thể xuất hiện trong Authentication Request ở front-channel. Khả năng bảo vệ đến từ việc nonce khó đoán trước, duy nhất cho mỗi yêu cầu và được kiểm tra chính xác trong ID token.

## 2. Phân biệt nonce, state và PKCE

Ba cơ chế thường được dùng cùng nhau trong Authorization Code Flow với OIDC:

| Cơ chế | Liên kết | Nơi kiểm tra | Mục đích chính |
| --- | --- | --- | --- |
| `state` | Authorization Response với yêu cầu authorization mà client đã khởi tạo. | Callback của client/RP. | Chống CSRF và ngăn callback không mong đợi hoặc bị tráo giữa các giao dịch. |
| PKCE | Authorization Code với `code_verifier` của giao dịch. | Token endpoint kiểm tra verifier với challenge đã lưu. | Ngăn bên chặn được code tự đổi code nếu không có verifier. |
| `nonce` | ID token với Authentication Request OIDC cụ thể. | RP kiểm tra claim `nonce` sau khi xác minh token. | Phát hiện ID token bị phát lại hoặc đưa vào nhầm giao dịch. |

Ví dụ, một giao dịch có thể dùng `state_A`, `nonce_A`, `verifier_A` và giao dịch khác dùng `state_B`, `nonce_B`, `verifier_B`. Callback A phải được tra theo state A, code A phải được đổi bằng verifier A, và ID token A phải chứa nonce A. Không được lấy nonce hoặc verifier từ một giao dịch khác chỉ vì chúng đang là giá trị mới nhất trong bộ nhớ.

Một cơ chế không thay thế cơ chế khác:

- State khớp không chứng minh ID token thuộc đúng yêu cầu xác thực nếu RP bỏ qua nonce.
- Nonce khớp không chứng minh authorization code được đổi bằng đúng PKCE verifier.
- PKCE hợp lệ không tự ràng buộc callback với phiên trình duyệt đã khởi tạo yêu cầu.
- Cả ba đều không thay thế việc xác minh chữ ký, issuer, audience và thời hạn của ID token.

## 3. Yêu cầu nonce theo từng luồng OIDC

OIDC định nghĩa các luồng khác nhau dựa trên response type và vị trí token được trả về. Vị trí ID token ảnh hưởng mức độ cần thiết của nonce.

| Luồng | Response type thường gặp | ID token xuất hiện ở đâu? | Yêu cầu nonce |
| --- | --- | --- | --- |
| Authorization Code Flow | `code` | Token endpoint trả ID token trong Token Response sau khi đổi code. | Tùy chọn ở cấp giao thức; nếu gửi nonce, OP phải đưa claim nonce vào ID token và RP phải xác minh. Nên dùng nonce để tăng khả năng liên kết giao dịch. |
| Implicit Flow | `id_token` hoặc `id_token token` | Authorization Response trả ID token qua front-channel. | Bắt buộc. RP phải xác minh nonce trong ID token. |
| Hybrid Flow | Kết hợp `code` với `id_token` và/hoặc `token` | Authorization Response trả một phần kết quả, thường gồm ID token; token endpoint có thể trả thêm token sau khi đổi code. | Bắt buộc khi ID token được trả trong authorization response; RP phải xác minh nonce. |

Implicit Flow và Hybrid Flow có nhiều dữ liệu nhạy cảm đi qua front-channel, nên có thêm rủi ro lộ token hoặc replay. Với ứng dụng mới, nên ưu tiên Authorization Code Flow với PKCE thay vì thiết kế mới dựa trên Implicit Flow. Hybrid Flow chỉ nên dùng khi có nhu cầu giao thức cụ thể và hiểu rõ các ràng buộc bổ sung.

### 3.1. Authorization Code Flow (`response_type=code`)

Trong Code Flow thuần, authorization response thường chỉ chứa code và state. RP đổi code qua back-channel tại token endpoint và nhận ID token trong Token Response. OIDC cho phép nonce là tùy chọn ở cấp giao thức cho luồng này. Nếu RP gửi nonce, OP phải phản ánh chính xác giá trị đó vào ID token; RP phải so sánh trước khi tạo phiên.

Nên tạo nonce ngay cả trong Code Flow vì nó bổ sung ràng buộc giữa ID token và yêu cầu xác thực. PKCE vẫn cần được dùng để ràng buộc code với client. `state` vẫn cần được dùng để bảo vệ callback và liên kết response với giao dịch.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Browser
    participant RP as Relying Party
    participant OP as OpenID Provider

    U->>B: Bắt đầu đăng nhập
    B->>RP: Yêu cầu đăng nhập
    RP->>RP: Tạo state, nonce, code_verifier và code_challenge
    RP-->>B: Redirect đến authorization endpoint
    B->>OP: response_type=code, scope=openid, state, nonce, PKCE challenge
    OP->>U: Xác thực người dùng và consent nếu cần
    OP-->>B: Redirect callback với code và state
    B->>RP: Gửi callback
    RP->>RP: Kiểm tra state và lấy verifier/nonce của giao dịch
    RP->>OP: POST token endpoint với code và code_verifier
    OP-->>RP: ID token và access token (nếu được cấp)
    RP->>RP: Xác minh chữ ký, iss, aud, exp và nonce
    RP-->>B: Tạo phiên và chuyển đến trang đích
```

RP chỉ tạo phiên sau khi xác minh ID token. Nếu giao dịch đã gửi nonce mà ID token không có claim `nonce` hoặc giá trị khác, phải từ chối token. Không được bỏ qua lỗi nonce rồi tiếp tục đăng nhập chỉ vì token endpoint trả HTTP thành công.

### 3.2. Implicit Flow (`response_type=id_token` hoặc `id_token token`)

Trong Implicit Flow, ID token được trả trực tiếp qua authorization response. Token đi qua trình duyệt hoặc user-agent, nên RP cần xác minh rằng token thuộc đúng yêu cầu vừa khởi tạo. Nonce là bắt buộc trong luồng này.

RP cần:

- Tạo nonce riêng trước khi redirect.
- Gửi nonce trong Authentication Request.
- Nhận ID token từ authorization response.
- Xác minh chữ ký, issuer, audience, thời hạn và nonce.
- Khi có access token trong authorization response, áp dụng các kiểm tra hash claim theo quy tắc OIDC và kiểm tra access token theo hợp đồng của Resource Server.

Implicit Flow không phải lựa chọn nên dùng cho ứng dụng mới. Authorization Code Flow với PKCE giúp token được trả qua back-channel và giảm rủi ro token xuất hiện trong front-channel. Nếu duy trì một hệ thống cũ dùng Implicit Flow, cần kiểm tra nonce nghiêm ngặt và lập kế hoạch chuyển sang Code Flow.

### 3.3. Hybrid Flow

Hybrid Flow kết hợp response type chứa `code` với `id_token` và có thể cả `token`. Một phần kết quả được trả qua front-channel, phần còn lại được lấy qua token endpoint. Khi ID token xuất hiện trong authorization response, nonce là bắt buộc và phải được xác minh.

Ngoài nonce, RP phải kiểm tra các claim hash theo thành phần được trả qua front-channel:

- `c_hash` liên kết authorization code trong response với ID token khi code được trả cùng ID token theo quy tắc Hybrid Flow.
- `at_hash` liên kết access token trong response với ID token khi access token được trả cùng ID token theo quy tắc OIDC.

Các hash claim này không thay thế chữ ký, issuer, audience, thời hạn hoặc nonce. Chúng bảo đảm những giá trị đi cùng authorization response được ràng buộc với ID token. Chỉ triển khai Hybrid Flow khi client và OP hỗ trợ chính xác profile đã thống nhất; không tự bỏ qua claim hash khi luồng yêu cầu.

## 4. Tạo và lưu nonce an toàn

Nonce phải được tạo bằng CSPRNG, khó đoán và riêng cho từng Authentication Request. Hướng dẫn thực hành:

- Dùng giá trị ngẫu nhiên có entropy đủ lớn; 128 bit entropy trở lên là mức khuyến nghị thực tế phổ biến cho giá trị chống đoán.
- Tạo nonce mới cho mỗi lần đăng nhập, kể cả khi người dùng đăng nhập lại cùng OP hoặc cùng client.
- Không dùng email, user ID, timestamp, số tăng dần hoặc chuỗi tĩnh làm nonce.
- Không tái sử dụng nonce giữa nhiều tab, nhiều thiết bị hoặc nhiều giao dịch song song.
- Lưu nonce gắn với transaction record chứa state, PKCE verifier, issuer, client ID, redirect URI và thời hạn.
- Giới hạn vòng đời của transaction; xóa hoặc đánh dấu đã dùng sau khi thành công, thất bại hoặc hết hạn.
- Không đưa nonce vào log, URL quay lại, analytics event hoặc thông báo lỗi.

Nonce được gửi trong Authentication Request nên không cần giả định rằng nó vẫn bí mật sau khi request đã rời client. Tuy nhiên, nó phải không thể đoán trước trước khi giao dịch bắt đầu; nếu kẻ tấn công dự đoán được nonce, khả năng phát hiện token bị đưa vào giao dịch có thể suy giảm.

### 4.1. Lưu nonce theo kiến trúc client

| Kiểu client | Cách lưu gợi ý | Lưu ý |
| --- | --- | --- |
| Web server | Lưu server-side trong transaction store, gắn với cookie phiên trình duyệt và state. | Không dùng một nonce toàn cục; callback phải tra đúng giao dịch. |
| SPA | Lưu nonce theo từng giao dịch trong bộ nhớ hoặc transaction storage được bảo vệ. | Tránh ghi log; chống XSS và tránh ghi đè giữa nhiều tab. BFF có thể giữ trạng thái ở backend. |
| Native app | Lưu trong bộ nhớ hoặc kho trạng thái giao dịch cục bộ có bảo vệ, gắn với authorization request đang chờ. | Dùng external user-agent; callback chỉ nhận khi state và ngữ cảnh ứng dụng khớp. |
| Dịch vụ có luồng OIDC | Lưu trong transaction store theo từng phiên hoặc yêu cầu xác thực. | Workload machine-to-machine dùng Client Credentials thường không có ID token/nonce; chỉ dùng nonce khi thực sự thực hiện OIDC Authentication Request. |

## 5. Xác minh nonce trong ID token

Nonce chỉ được kiểm tra sau khi RP nhận được ID token. RP không được tin claim trong payload trước khi xác minh chữ ký. Một quy trình đầy đủ gồm:

1. Nhận authorization response và xác minh state để tìm đúng transaction record.
2. Xác nhận giao dịch chưa hết hạn, chưa được xử lý và thuộc đúng client, issuer, redirect URI cùng phiên trình duyệt.
3. Đổi code bằng PKCE verifier của giao dịch nếu dùng Code Flow.
4. Lấy ID token và xác minh chữ ký bằng khóa công khai từ JWKS của issuer đã cấu hình.
5. Kiểm tra thuật toán thuộc allowlist, `iss` khớp issuer, `aud` chứa client ID và `azp` theo quy tắc OIDC khi áp dụng.
6. Kiểm tra `exp`, `iat` và các điều kiện thời gian; nếu yêu cầu `max_age`, kiểm tra `auth_time` theo chính sách.
7. Nếu Authentication Request đã gửi nonce, yêu cầu ID token có claim `nonce` và so sánh chính xác với nonce lưu trong transaction record.
8. Nếu luồng Hybrid/Implicit yêu cầu `c_hash` hoặc `at_hash`, xác minh chúng theo quy tắc OIDC.
9. Chỉ tạo phiên ứng dụng sau khi tất cả kiểm tra cần thiết thành công; đánh dấu transaction đã hoàn tất và không dùng lại nonce.

### 5.1. So sánh nonce chính xác

RP cần so sánh đúng giá trị nonce đã lưu với claim trong ID token. Không so sánh gần đúng, không bỏ ký tự, không chuyển chữ hoa/thường và không tự chuẩn hóa chuỗi theo quy tắc riêng. Giá trị nonce được OP phản ánh nguyên vẹn theo yêu cầu OIDC.

Các trường hợp phải từ chối:

- RP đã gửi nonce nhưng ID token không có claim `nonce`.
- Claim `nonce` khác giá trị đã lưu cho giao dịch hiện tại.
- Không tìm được transaction record để biết nonce kỳ vọng.
- Transaction đã hết hạn, đã dùng hoặc không thuộc phiên khởi tạo.
- ID token không vượt qua xác minh chữ ký, issuer, audience hoặc thời hạn, dù nonce có vẻ khớp.

Trong Code Flow mà RP không gửi nonce, nếu ID token lại chứa claim `nonce` thì RP không có giá trị kỳ vọng của giao dịch để đối chiếu. Hãy xử lý đây là phản hồi không phù hợp với cấu hình/giao dịch và từ chối thay vì tự chấp nhận claim không có giá trị kiểm chứng.

Không được tự tạo nonce kỳ vọng mới tại callback. Giá trị kỳ vọng phải là giá trị đã lưu trước khi chuyển hướng đến OP.

### 5.2. Pseudocode xác minh trong Code Flow

Đoạn giả mã dưới đây mô tả Code Flow thuần, trong đó RP đổi authorization code tại token endpoint. Implicit và Hybrid Flow nhận ID token trong authorization response nên cần xác minh token front-channel và các hash claim theo response type tương ứng.

```text
function completeOidcLogin(callback):
    transaction = findTransaction(callback.state)
    require transaction exists
    require transaction.status == PENDING
    require transaction.notExpired()
    require transaction.browserSession == currentBrowserSession

    tokenResponse = exchangeCode(
        code = callback.code,
        codeVerifier = transaction.codeVerifier,
        redirectUri = transaction.redirectUri,
        issuer = transaction.issuer
    )

    claims = verifyIdTokenSignatureAndClaims(
        tokenResponse.idToken,
        trustedIssuer = transaction.issuer,
        clientId = transaction.clientId
    )

    if transaction.nonceWasSent:
        require claims.nonce exists
        require constantTimeEqual(claims.nonce, transaction.nonce)

    verifyFlowSpecificHashClaims(claims, callback, transaction.responseType)
    createNewApplicationSession(claims.iss, claims.sub)
    markTransactionSucceeded(transaction)
```

Đây là giả mã mô tả thứ tự kiểm tra. Trong triển khai thực tế, dùng thư viện OIDC đã được kiểm chứng để xác minh token và các claim theo đúng profile; không tự viết bộ xác minh JWT hoặc thuật toán mật mã. So sánh constant-time có thể được dùng cho giá trị bí mật/nhạy cảm để tránh rò rỉ qua thời gian xử lý, nhưng không thay thế kiểm tra transaction binding.

## 6. Các lỗi nonce thường gặp

| Lỗi | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Không gửi nonce trong luồng có ID token front-channel | ID token có thể không được ràng buộc với yêu cầu xác thực hiện tại. | Bắt buộc nonce cho Implicit/Hybrid theo luồng sử dụng. |
| Gửi nonce nhưng không kiểm tra claim | RP bỏ qua cơ chế liên kết ID token với Authentication Request. | Từ chối token nếu nonce thiếu hoặc không khớp. |
| Dùng một nonce cố định | ID token cũ có thể được tái sử dụng trong giao dịch mới. | Tạo nonce ngẫu nhiên mới cho từng yêu cầu. |
| Dùng chung nonce giữa nhiều tab | ID token của tab này có thể bị đưa vào tab khác mà không bị phát hiện bởi nonce. | Lưu nonce riêng theo transaction record. |
| Tạo nonce tại callback | Không có giá trị kỳ vọng đã gắn với yêu cầu ban đầu. | Tạo và lưu nonce trước khi redirect đến OP. |
| Chỉ giải mã JWT để đọc nonce | Payload có thể bị sửa hoặc token giả có thể được tạo. | Xác minh chữ ký và claim trước khi tin nonce. |
| Dùng nonce thay state | Callback CSRF hoặc phản hồi không mong đợi có thể không được chặn đúng cách. | Kiểm tra state tại callback và nonce trong ID token. |
| Dùng nonce thay PKCE | Code bị chặn có thể vẫn bị đổi nếu verifier không được ràng buộc. | Dùng PKCE S256 riêng cho Authorization Code Flow. |
| Không xóa transaction sau khi hoàn tất | Nonce cũ có thể được chấp nhận lại hoặc dữ liệu giao dịch tồn tại quá lâu. | Đánh dấu một lần và hết hạn/xóa theo chính sách. |
| Bỏ qua `c_hash`/`at_hash` trong Hybrid Flow | Code hoặc access token ở front-channel không được ràng buộc đúng với ID token. | Xác minh hash claim khi response type yêu cầu. |

## 7. Kiểm thử nonce theo từng luồng

Kiểm thử phải xác nhận cả luồng thành công và các trường hợp sai. Dùng OP giả lập hoặc môi trường thử nghiệm được kiểm soát để tạo ID token có nonce đúng, sai, thiếu hoặc được phát lại.

| # | Luồng/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 1 | Code Flow gửi nonce và ID token trả đúng nonce. | Xác minh token và tiếp tục tạo phiên. |
| 2 | Code Flow gửi nonce nhưng ID token thiếu claim nonce. | Từ chối đăng nhập. |
| 3 | Code Flow gửi nonce nhưng ID token có nonce khác. | Từ chối đăng nhập; không tạo phiên. |
| 4 | Code Flow không gửi nonce và OP không trả claim nonce. | Có thể xử lý theo cấu hình OIDC; các kiểm tra token khác vẫn bắt buộc. |
| 5 | Implicit Flow không gửi nonce. | Từ chối yêu cầu/response vì thiếu nonce bắt buộc của luồng. |
| 6 | Implicit Flow có nonce đúng. | Tiếp tục sau khi xác minh đầy đủ ID token và các ràng buộc front-channel. |
| 7 | Hybrid Flow có ID token front-channel và nonce đúng. | Xác minh nonce và các hash claim cần thiết như `c_hash`/`at_hash`. |
| 8 | Hybrid Flow thiếu nonce. | Từ chối response. |
| 9 | ID token cũ được phát lại trong giao dịch mới. | Từ chối vì nonce không khớp. |
| 10 | Hai tab tạo nonce A và nonce B, callback hoàn tất đảo thứ tự. | Mỗi ID token chỉ được ghép với nonce của giao dịch tương ứng. |
| 11 | Nonce bị tráo giữa hai transaction record. | Từ chối giao dịch có giá trị không khớp. |
| 12 | Chữ ký ID token sai nhưng nonce đúng. | Từ chối; nonce không thay thế xác minh chữ ký. |
| 13 | Issuer hoặc audience sai nhưng nonce đúng. | Từ chối; không tạo phiên. |
| 14 | ID token đã hết hạn nhưng nonce đúng. | Từ chối theo kiểm tra thời gian. |
| 15 | Token endpoint timeout và callback được gửi lại. | Không tái sử dụng giao dịch/nonce đã xử lý; yêu cầu luồng mới khi trạng thái không xác định. |

### 7.1. Kiểm thử nhiều giao dịch song song

1. Khởi tạo hai giao dịch OIDC độc lập A và B.
2. Tạo và lưu `state_A`, `nonce_A`, `verifier_A` cùng một transaction record; làm tương tự cho B.
3. Hoàn tất B trước A để bảo đảm ứng dụng không phụ thuộc thứ tự bắt đầu.
4. Xác minh ID token B chỉ khớp nonce B và ID token A chỉ khớp nonce A.
5. Tráo ID token hoặc nonce giữa hai giao dịch và xác nhận RP từ chối.
6. Gửi callback lặp hoặc callback đến từ browser session khác; xác nhận không tạo phiên lần hai.

### 7.2. Kiểm thử ID token replay

- Lưu một ID token thử nghiệm hợp lệ từ giao dịch A.
- Bắt đầu giao dịch B với nonce mới.
- Đưa ID token A vào vị trí kết quả của B trong môi trường test.
- Xác nhận chữ ký có thể vẫn hợp lệ nhưng nonce mismatch khiến RP từ chối.
- Xác nhận không có cookie/session mới hoặc hành động nghiệp vụ nào được tạo từ token bị replay.

Không sử dụng token của người dùng thật trong bộ kiểm thử. Token thử nghiệm phải dùng issuer, client và dữ liệu giả lập riêng.

## 8. Yêu cầu kiểm tra bổ sung theo luồng

Nonce là một bước trong quy trình xác minh ID token. Mỗi luồng còn có các ràng buộc riêng:

| Kiểm tra | Code Flow | Implicit Flow | Hybrid Flow |
| --- | --- | --- | --- |
| `state` | Kiểm tra authorization response với yêu cầu đã khởi tạo. | Kiểm tra authorization response. | Kiểm tra authorization response. |
| PKCE | Nên dùng `S256` để ràng buộc code; là biện pháp bảo vệ quan trọng cho public client và cũng nên dùng cho confidential client. | Không có code để đổi trong luồng thuần implicit. | Dùng để bảo vệ code được trả trong response type hybrid. |
| `nonce` | Tùy chọn ở cấp giao thức; nếu gửi thì bắt buộc kiểm tra. | Bắt buộc. | Bắt buộc khi ID token được trả trong authorization response. |
| Chữ ký ID token | Xác minh ID token từ token endpoint. | Xác minh ID token từ front-channel. | Xác minh ID token từ front-channel và token response nếu có. |
| `iss`, `aud`, `exp` | Kiểm tra đầy đủ. | Kiểm tra đầy đủ. | Kiểm tra đầy đủ. |
| `c_hash` | Không phải kiểm tra thông thường của Code Flow thuần. | Không có code trong response type thuần `id_token`. | Kiểm tra khi code được trả cùng ID token theo quy tắc Hybrid Flow. |
| `at_hash` | Không phải kiểm tra thông thường của Code Flow thuần. | Kiểm tra khi access token được trả cùng ID token theo quy tắc OIDC. | Kiểm tra khi access token được trả cùng ID token theo quy tắc OIDC. |

Các quy tắc hash claim phụ thuộc response type chính xác và thành phần được trả trong front-channel. Hãy dùng thư viện OIDC có hỗ trợ luồng tương ứng và không tự bỏ qua claim bắt buộc chỉ vì token đã có chữ ký hợp lệ.

## 9. Nonce trong các loại ứng dụng

Nonce là khái niệm giao thức, không phụ thuộc framework. Khác biệt giữa các nền tảng nằm ở nơi lưu transaction record và cách nhận callback.

### 9.1. Web server

Backend tạo nonce, lưu cùng state và PKCE verifier trong transaction store, gắn với browser session. Callback phải khớp state và cookie phiên đã khởi tạo yêu cầu. Sau khi đổi code, backend xác minh ID token và nonce trước khi tạo session identifier mới. Không dùng một nonce lưu trong biến dùng chung cho mọi phiên.

### 9.2. SPA

SPA tạo nonce riêng cho mỗi lần đăng nhập và lưu theo transaction. Sau callback, SPA xác minh state, đổi code với PKCE và xác minh ID token theo thư viện OIDC phù hợp. Vì JavaScript cùng origin có thể truy cập trạng thái ứng dụng, cần giảm XSS bằng CSP, mã hóa đầu ra và kiểm soát dependency; cân nhắc BFF nếu muốn backend giữ token và trạng thái xác thực.

### 9.3. Native app

Native app dùng external user-agent, Authorization Code Flow với PKCE và redirect URI phù hợp. Nonce được lưu cùng giao dịch trên thiết bị, gắn với state và verifier. Callback từ deep link chỉ được chấp nhận nếu giao dịch còn hiệu lực và thuộc yêu cầu đang chờ. Không nhúng client secret trong ứng dụng native.

### 9.4. Workload và service-to-service

Client Credentials thường cấp access token đại diện cho workload và không thực hiện OIDC Authentication Request cho người dùng, do đó không có nonce OIDC trong luồng thông thường. Nếu workload hoặc một dịch vụ có thực hiện OIDC flow để xác thực người dùng hay chủ thể khác, phải áp dụng quy tắc nonce của response type được dùng. Không thêm nonce một cách hình thức vào luồng máy-máy không có ID token.

## 10. Những điều nonce không làm

- Nonce không mã hóa ID token và không che giấu claim khỏi người có token.
- Nonce không thay thế chữ ký số hoặc kiểm tra issuer.
- Nonce không giới hạn API nào được phép nhận access token; audience đảm nhiệm vai trò đó.
- Nonce không mô tả quyền truy cập; scope và chính sách Resource Server đảm nhiệm.
- Nonce không thay thế `state` để bảo vệ authorization response khỏi CSRF.
- Nonce không thay thế PKCE để ràng buộc authorization code với client.
- Nonce không thu hồi ID token hoặc kết thúc phiên sau khi người dùng đăng xuất.

Một ID token có nonce đúng vẫn phải bị từ chối nếu chữ ký sai, issuer không tin cậy, audience không dành cho RP, token hết hạn hoặc các điều kiện OIDC khác không đạt.

## 11. Checklist triển khai và rà soát

**Tạo và lưu nonce**

- [ ] Tạo nonce bằng CSPRNG và có entropy đủ lớn.
- [ ] Mỗi Authentication Request có nonce mới; không tái sử dụng giữa các tab hoặc lần đăng nhập.
- [ ] Lưu nonce cùng transaction record chứa state, verifier, issuer, client ID, redirect URI và thời hạn.
- [ ] Không dùng dữ liệu cá nhân, timestamp hoặc giá trị tĩnh làm nonce.
- [ ] Đánh dấu giao dịch đã dùng và xóa/expire dữ liệu theo chính sách.

**Áp dụng theo luồng**

- [ ] Code Flow: nếu gửi nonce, kiểm tra claim nonce trong ID token; khuyến nghị dùng nonce cùng PKCE `S256`.
- [ ] Implicit Flow: yêu cầu nonce và kiểm tra chính xác.
- [ ] Hybrid Flow: yêu cầu nonce khi ID token được trả trong authorization response; kiểm tra `c_hash`/`at_hash` khi response type yêu cầu.
- [ ] Ưu tiên Code Flow với PKCE cho ứng dụng mới.

**Xác minh ID token**

- [ ] Xác minh chữ ký bằng JWKS thuộc issuer tin cậy trước khi tin claim.
- [ ] Kiểm tra thuật toán, `iss`, `aud`, `azp` khi áp dụng và thời hạn.
- [ ] Nếu request đã gửi nonce, yêu cầu claim tồn tại và khớp chính xác với nonce của đúng giao dịch.
- [ ] Không tạo phiên khi nonce thiếu/sai hoặc bất kỳ kiểm tra token nào thất bại.
- [ ] Nếu gọi UserInfo, kiểm tra `sub` của UserInfo khớp `sub` trong ID token.

**Kiểm thử**

- [ ] Có test nonce đúng, thiếu, sai, hết hạn và bị phát lại.
- [ ] Có test hai giao dịch song song và callback đảo thứ tự.
- [ ] Có test tráo nonce/ID token giữa các giao dịch.
- [ ] Có test chữ ký, issuer, audience hoặc thời hạn sai dù nonce đúng.
- [ ] Có test callback lặp và token endpoint timeout.
- [ ] Log không chứa ID token, nonce, verifier hoặc dữ liệu phiên nhạy cảm.

Nonce là một liên kết giữa yêu cầu xác thực và ID token được phát hành cho yêu cầu đó. Hãy tạo nonce riêng trước khi redirect, lưu nó cùng trạng thái giao dịch và xác minh đúng giá trị sau khi kiểm tra chữ ký ID token. Khi chọn luồng, áp dụng yêu cầu nonce tương ứng: tùy chọn nhưng phải kiểm tra nếu đã gửi trong Code Flow; bắt buộc trong Implicit và Hybrid khi ID token được trả qua authorization response.
