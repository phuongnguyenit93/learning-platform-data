# Implicit Flow trong OIDC và các rủi ro cần hiểu

OpenID Connect (OIDC) định nghĩa nhiều cách để client nhận kết quả xác thực từ OpenID Provider (OP). **Implicit Flow** là luồng trong đó OP trả ID token trực tiếp qua phản hồi authorization đến user agent, thường đặt các tham số trong URL fragment. Nếu client yêu cầu cả access token, token này cũng được trả trực tiếp trong phản hồi đó. Client không nhận authorization code và không đổi code tại token endpoint.

Luồng này từng hữu ích cho ứng dụng chạy hoàn toàn trong trình duyệt khi việc gọi token endpoint từ backend không thuận tiện. Tuy nhiên, token được chuyển qua front-channel của trình duyệt, nơi JavaScript, tiện ích, lịch sử, mã theo dõi hoặc mã độc có thể quan sát. Access token dạng bearer bị lộ có thể bị phát lại. Vì các rủi ro này, OAuth 2.0 Security Best Current Practice (RFC 9700) khuyến nghị không dùng Implicit Grant cho ứng dụng mới; lựa chọn hiện đại là **Authorization Code Flow với PKCE**. OIDC Core vẫn mô tả Implicit Flow để hiểu và duy trì hệ thống cũ, nhưng sự tồn tại trong đặc tả không có nghĩa đây là lựa chọn nên dùng.

## 1. Implicit Flow là gì?

Implicit Flow là một OIDC authentication flow mà kết quả xác thực được trả trực tiếp từ authorization endpoint về client thông qua user agent. Phản hồi chứa ID token; tùy response type, có thể chứa thêm access token. Vì không có authorization code, client không thực hiện bước đổi code ở token endpoint.

Trong OIDC, các response type đặc trưng của Implicit Flow là:

| `response_type` | Kết quả trả về | Ý nghĩa |
|---|---|---|
| `id_token` | ID token | Client nhận bằng chứng xác thực người dùng. |
| `id_token token` | ID token và access token | Client nhận ID token để xác thực người dùng và access token để gọi resource server. |

`response_type=token` riêng lẻ thường là OAuth 2.0 Implicit Grant, không phải response type OIDC hoàn chỉnh vì không yêu cầu ID token. OIDC có thể dùng response type kết hợp khác trong Hybrid Flow, chẳng hạn `code id_token` hoặc `code id_token token`; các trường hợp đó có authorization code và không phải Implicit Flow thuần túy.

Implicit Flow thường dùng `response_mode=fragment`: OP chuyển trình duyệt đến redirect URI với các tham số nằm sau dấu `#`. Fragment không được gửi trong HTTP request đến web server, nhưng vẫn hiện diện trong môi trường trình duyệt và có thể được JavaScript trên trang callback đọc.

## 2. Các thành phần tham gia

- **End User:** người đang đăng nhập và có thể chấp thuận quyền truy cập.
- **Client / Relying Party (RP):** ứng dụng yêu cầu xác thực và nhận ID token. Với Implicit Flow, client thường là ứng dụng chạy trong user agent.
- **OpenID Provider (OP):** xác thực người dùng, áp dụng chính sách/consent và phát hành ID token; có thể phát hành access token nếu response type yêu cầu.
- **Resource Server:** API nhận access token và kiểm tra token/quyền nếu client được cấp access token.
- **User Agent:** thường là trình duyệt, nơi chuyển hướng đến OP và quay về callback.

OIDC dùng OAuth 2.0 làm nền tảng ủy quyền nhưng bổ sung lớp xác thực danh tính. Trong Implicit Flow, ID token là kết quả xác thực dành cho client; access token, nếu được trả, dành cho resource server. Hai token có đối tượng nhận và mục đích khác nhau. Không dùng ID token thay access token để gọi API.

## 3. Luồng hoạt động từng bước

Một ứng dụng yêu cầu `response_type=id_token token` có thể thực hiện như sau:

1. Client tạo `state` ngẫu nhiên để liên kết phản hồi với giao dịch đã khởi tạo. Vì đây là OIDC Implicit Flow, client phải tạo `nonce` ngẫu nhiên cho yêu cầu xác thực.
2. Client chuyển trình duyệt đến authorization endpoint của OP với `client_id`, `redirect_uri`, `response_type=id_token token`, scope có `openid`, `state`, `nonce` và các tham số cần thiết khác.
3. OP xác thực người dùng theo chính sách, có thể yêu cầu mật khẩu, passkey, MFA hoặc xác thực liên kết; OP xử lý consent nếu cần.
4. Nếu yêu cầu hợp lệ, OP chuyển trình duyệt về redirect URI. Phản hồi thường chứa ID token, access token, token type, thời hạn và state trong URL fragment.
5. Ứng dụng phía trình duyệt đọc fragment, kiểm tra state và xác minh ID token theo OIDC. Client phải so khớp nonce trong ID token với nonce đã lưu cho giao dịch.
6. Nếu access token được trả, client chỉ gửi nó đến resource server dự kiến. Resource server xác minh access token và quyền theo hợp đồng riêng.
7. Client loại bỏ dữ liệu nhạy cảm khỏi URL, không ghi token vào log và tạo phiên ứng dụng sau khi xác minh thành công.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Client trong trình duyệt
    participant OP as OpenID Provider
    participant API as Resource Server
    C->>C: Tạo state và nonce
    C->>OP: Authorization request, response_type=id_token token
    OP->>U: Xác thực và consent
    U->>OP: Hoàn tất xác thực
    OP-->>C: Redirect callback với ID token, access token và state trong fragment
    C->>C: Kiểm tra state, chữ ký, issuer, audience, exp và nonce
    C->>API: API request với access token (nếu được cấp)
    API->>API: Xác minh access token và quyền
    API-->>C: Dữ liệu được phép
```

Điểm khác biệt cốt lõi so với Authorization Code Flow là token được trả ngay trong authorization response. Không có authorization code, không có `code_verifier`, và không có lần trao đổi code tại token endpoint.

## 4. Ví dụ authorization request và response

Một yêu cầu OIDC Implicit Flow có thể trông như sau (các giá trị chỉ minh họa):

```text
GET /authorize?
  response_type=id_token%20token&
  client_id=browser-app&
  redirect_uri=https%3A%2F%2Fapp.example.net%2Fcallback&
  scope=openid%20profile%20tasks.read&
  state=st_7f2a...&
  nonce=no_91bc...
```

Sau khi người dùng xác thực, OP có thể chuyển trình duyệt về:

```text
https://app.example.net/callback#
  id_token=eyJ...&
  access_token=eyJ...&
  token_type=Bearer&
  expires_in=3600&
  state=st_7f2a...
```

Trong thực tế, URL được truyền trên một dòng và các giá trị được URL-encode phù hợp. Phản hồi cụ thể phụ thuộc response type, response mode và triển khai của OP. Client phải kiểm tra state, xác minh ID token và áp dụng đúng quy tắc cho access token trước khi sử dụng.

Với `response_type=id_token`, phản hồi có ID token nhưng không có access token. Ứng dụng có thể xác thực người dùng nhưng không thể lấy access token từ chính phản hồi đó để gọi API. Nếu cần truy cập API, client phải dùng một luồng OAuth phù hợp để lấy access token.

## 5. Vai trò của state và nonce

Implicit Flow cần bảo vệ cả giao dịch redirect lẫn phản hồi xác thực:

| Giá trị | Được gửi ở đâu? | Client kiểm tra ở đâu? | Mục đích |
|---|---|---|---|
| `state` | Authorization request; OP trả lại trong authorization response. | Callback trước khi xử lý phản hồi. | Liên kết callback với giao dịch đã khởi tạo, giảm CSRF và response injection. |
| `nonce` | Authentication request; OP đưa giá trị tương ứng vào ID token. | Trong ID token sau khi xác minh token. | Liên kết ID token với yêu cầu xác thực cụ thể, giảm nguy cơ phát lại hoặc tráo ID token. |

Client nên tạo state và nonce riêng cho mỗi lần đăng nhập bằng CSPRNG, lưu chúng gắn với đúng phiên/giao dịch và dùng một lần. State nhận về phải khớp chính xác với giá trị đang chờ. Nonce trong ID token phải khớp với nonce đã gửi trong authentication request. Thiếu hoặc sai một trong hai giá trị là lý do để từ chối phản hồi.

Nonce là tham số bắt buộc trong OIDC Implicit Flow theo OIDC Core. State là biện pháp bảo vệ giao dịch redirect và cần được sử dụng theo hướng dẫn bảo mật OAuth/OIDC. Hai giá trị không thay thế nhau: state liên kết callback; nonce liên kết ID token với yêu cầu xác thực.

State và nonce không làm access token trở nên an toàn nếu token bị lấy cắp sau khi client nhận phản hồi. Chúng cũng không thay thế xác minh chữ ký, issuer, audience hoặc thời hạn của ID token.

## 6. Xác minh ID token trong Implicit Flow

ID token được nhận trực tiếp từ authorization endpoint nên client phải xác minh đầy đủ trước khi tạo phiên đăng nhập. Không được chỉ decode payload rồi tin các claim. Các bước chính gồm:

1. **Kiểm tra định dạng và chữ ký.** Dùng khóa công khai từ JWKS URI của OP đã được tin cậy; chỉ chấp nhận thuật toán ký được cấu hình và cho phép.
2. **Kiểm tra issuer (`iss`).** Giá trị phải khớp chính xác issuer đã cấu hình cho OP.
3. **Kiểm tra audience (`aud`).** Audience phải chứa `client_id` của ứng dụng. Nếu có nhiều audience, kiểm tra `azp` theo quy tắc OIDC.
4. **Kiểm tra thời gian.** Xác minh `exp`, `iat` và các điều kiện thời gian liên quan; chỉ chấp nhận clock skew nhỏ trong giới hạn chính sách.
5. **Kiểm tra nonce.** So khớp nonce trong ID token với giá trị đã lưu cho đúng authorization request.
6. **Kiểm tra claim hash nếu có access token.** Khi access token được trả cùng ID token trong Implicit Flow, kiểm tra `at_hash` theo quy tắc OIDC để ràng buộc access token với ID token.
7. **Xác định người dùng.** Dùng cặp `iss` và `sub` làm định danh ổn định trong phạm vi issuer; không dựa riêng vào email hoặc tên hiển thị.

ID token chỉ xác nhận thông tin danh tính và ngữ cảnh xác thực cho client. Nếu phản hồi có access token, resource server phải xác minh access token riêng, bao gồm issuer, audience, thời hạn và scope/quyền. Chữ ký ID token hợp lệ không chứng minh access token hợp lệ và cũng không cấp quyền truy cập API.

## 7. Vì sao Implicit Flow có rủi ro cao?

### Token đi qua front-channel

Trong Implicit Flow, ID token và có thể cả access token được đưa vào phản hồi redirect qua user agent. Điều này khiến token đi qua môi trường có nhiều thành phần có thể quan sát hoặc thao tác: trình duyệt, JavaScript, tiện ích mở rộng, mã phân tích, hệ thống theo dõi lỗi và các trang được tải trong cùng ngữ cảnh.

Với fragment, trình duyệt không gửi phần sau dấu `#` trong HTTP request đến web server. Tuy nhiên, JavaScript trên trang callback vẫn đọc được fragment. XSS, script bên thứ ba hoặc mã độc trên thiết bị có thể lấy token. Vì vậy, việc fragment không xuất hiện trong access log URL của server không có nghĩa token được giữ bí mật.

### Access token bearer có thể bị phát lại

Nếu access token bị lộ, kẻ tấn công có thể gửi token đến API trong thời hạn và phạm vi quyền của token. `state` và `nonce` không ngăn được việc sử dụng lại access token sau khi nó đã bị lấy. Token có thể bị phát lại từ một thiết bị hoặc tiến trình khác nếu không có cơ chế ràng buộc người gửi.

### Không có PKCE ràng buộc authorization code

Implicit Flow không phát hành authorization code nên không có bước đổi code và không dùng PKCE theo mô hình chuẩn. `nonce` bảo vệ phản hồi ID token, nhưng không tạo ra cơ chế ràng buộc access token với một client đang giữ bí mật. Đây là khác biệt quan trọng: PKCE bảo vệ việc đổi code trong Authorization Code Flow; nonce bảo vệ mối liên hệ giữa yêu cầu OIDC và ID token.

### Không có xác thực client tại token endpoint

Vì không gọi token endpoint để đổi code, Implicit Flow không có bước xác thực confidential client tại token endpoint. Với ứng dụng cần giữ token ở backend và xác thực client bằng secret, khóa riêng hoặc chứng thư, Authorization Code Flow phù hợp hơn.

### Quản lý vòng đời token khó hơn

Implicit Flow thường không cấp refresh token theo mô hình sử dụng phổ biến. Khi access token hết hạn, ứng dụng có thể phải khởi tạo lại luồng hoặc dựa vào các cơ chế silent authentication cũ. Các cơ chế chạy trong iframe ẩn có thể gặp vấn đề khi trình duyệt chặn third-party cookies hoặc thay đổi chính sách theo dõi liên trang. Việc giữ token dài hạn trong trình duyệt cũng làm tăng hậu quả khi xảy ra XSS.

## 8. Các rủi ro cụ thể và cách giảm thiểu

| Rủi ro | Tác động | Kiểm soát cần có |
|---|---|---|
| XSS trên callback | Script độc hại đọc ID token/access token từ fragment. | Phòng vệ XSS, CSP phù hợp, callback tối giản, không tải script bên thứ ba. |
| Token bị lưu hoặc gửi đến telemetry | Token có thể xuất hiện trong lịch sử, báo cáo lỗi hoặc hệ thống phân tích. | Không log token, làm sạch URL sau xử lý, lọc dữ liệu nhạy cảm ở các tầng quan sát. |
| Bearer token bị đánh cắp | Kẻ khác có thể gọi API thay client trong phạm vi token. | Tránh front-channel token; nếu kiến trúc hỗ trợ, dùng sender-constrained token; giới hạn scope và thời hạn. |
| Response injection/CSRF | Phản hồi từ giao dịch khác có thể bị gắn vào phiên hiện tại. | State ngẫu nhiên, liên kết với phiên, kiểm tra một lần và từ chối state sai. |
| ID token bị phát lại | Token cũ có thể bị dùng trong giao dịch khác. | Nonce riêng cho từng request và xác minh nonce trong ID token. |
| Open redirect hoặc redirect URI rộng | Phản hồi có thể bị chuyển đến nơi không tin cậy. | Đăng ký và so khớp redirect URI chính xác; không chuyển hướng tùy ý. |
| Issuer mix-up | Client có thể chấp nhận phản hồi từ OP khác. | Gắn issuer dự kiến với giao dịch; xác minh `iss` và cấu hình OP tin cậy. |
| Audience sai | Client hoặc API chấp nhận token dành cho bên nhận khác. | Client kiểm tra `aud`/`azp` trong ID token; API kiểm tra audience của access token. |
| Silent authentication phụ thuộc cookie bên thứ ba | Đăng nhập nền thất bại hoặc trạng thái đăng nhập không nhất quán. | Không dựa vào iframe ẩn như giải pháp mặc định; dùng luồng code và phiên ứng dụng được thiết kế rõ ràng. |

Những biện pháp này giảm rủi ro nhưng không biến Implicit Flow thành lựa chọn tương đương Authorization Code + PKCE. Điểm yếu kiến trúc vẫn là token được trả qua front-channel.

## 9. So sánh Implicit Flow với Authorization Code Flow + PKCE

| Tiêu chí | OIDC Implicit Flow | Authorization Code + PKCE |
|---|---|---|
| Authorization response | Trả ID token và có thể access token trực tiếp. | Trả authorization code. |
| Token endpoint | Không đổi code tại token endpoint. | Client gửi code và verifier đến token endpoint để nhận token. |
| Vị trí token | Token có thể xuất hiện trong front-channel/fragment. | Token được trả ở bước token request sau khi đổi code. |
| PKCE | Không áp dụng theo mô hình implicit vì không có code. | Ràng buộc authorization code với verifier; dùng S256. |
| Xác thực client | Không có bước xác thực client tại token endpoint. | Confidential client có thể xác thực tại token endpoint; public client dùng PKCE và không nhúng secret. |
| Rủi ro lộ token | Cao hơn do token đi qua user agent. | Giảm việc đưa token vào authorization response; vẫn cần bảo vệ token ở client và API. |
| Khả năng vận hành | Thường khó quản lý refresh và silent authentication hiện đại. | Phù hợp hơn với quản lý refresh token, rotation và BFF. |
| Khuyến nghị | Duy trì tương thích hệ thống cũ khi chưa thể thay thế. | Lựa chọn ưu tiên cho ứng dụng mới. |

Authorization Code Flow không tự động an toàn nếu triển khai sai. Client vẫn cần redirect URI chính xác, state, PKCE S256, xác minh ID token, bảo vệ token và quản lý phiên. Tuy nhiên, việc chỉ chuyển authorization code qua front-channel rồi đổi token tại token endpoint giúp tránh đưa access token trực tiếp vào URL callback.

## 10. Lựa chọn theo loại ứng dụng

- **Web app có backend:** dùng OIDC Authorization Code Flow. Backend xử lý callback, đổi code tại token endpoint, xác minh ID token và giữ access/refresh token ở phía máy chủ. Trình duyệt nhận cookie phiên an toàn.
- **SPA:** dùng Authorization Code Flow với PKCE S256. Nếu có thể, cân nhắc Backend for Frontend (BFF) để token không phải lưu trong JavaScript; nếu SPA tự giữ token, cần phòng vệ XSS và giới hạn vòng đời/lưu trữ.
- **Mobile:** dùng trình duyệt hệ thống với Authorization Code + PKCE S256 và callback URI được bảo vệ. Không nhúng client secret vào gói ứng dụng.
- **Desktop:** dùng Authorization Code + PKCE, callback loopback hoặc URI được đăng ký và kiểm tra state cho từng giao dịch.
- **Service-to-service:** khi không có người dùng tương tác, dùng Client Credentials hoặc workload identity; không dùng Implicit Flow.

Nếu hệ thống cũ vẫn dùng Implicit Flow, cần lập kế hoạch chuyển đổi: xác định client và OP liên quan, kiểm tra khả năng hỗ trợ Authorization Code + PKCE, thay đổi response type, chuyển token handling sang token endpoint, cập nhật callback và kiểm thử state/nonce. Không nên chỉ đổi `response_type` mà bỏ qua việc sửa cách lưu verifier, xử lý callback và xác minh token.

## 11. Khi nào cần hiểu và duy trì Implicit Flow?

Implicit Flow vẫn có thể xuất hiện trong tài liệu cũ, ứng dụng SPA đời trước hoặc tích hợp với OP chỉ hỗ trợ các response type cũ. Người vận hành cần hiểu luồng để nhận diện token trong fragment, điều tra log, xác minh ID token và lập kế hoạch thay thế.

Nếu chưa thể loại bỏ ngay, hãy giới hạn client và scope, đặt access token có thời hạn ngắn, dùng state và nonce đúng cách, kiểm tra chữ ký/issuer/audience/exp/at_hash, giảm tối đa JavaScript bên thứ ba, phòng vệ XSS, không ghi token vào log và theo dõi việc sử dụng bất thường. Đây là biện pháp giảm thiểu trong giai đoạn chuyển tiếp, không phải lý do để chọn implicit cho ứng dụng mới.

## 12. Ví dụ tình huống

Một SPA cũ chuyển người dùng đến OP với `response_type=id_token token`. Sau khi đăng nhập, OP trả ID token và access token trong fragment. SPA đọc fragment, xác minh ID token và dùng access token gọi API. Trang callback đồng thời tải một thư viện phân tích bên thứ ba. Nếu thư viện hoặc một lỗ hổng XSS bị khai thác, script có thể đọc fragment trước khi ứng dụng làm sạch URL và gửi access token ra ngoài.

Kẻ tấn công có thể dùng access token bị đánh cắp để gọi API đến khi token hết hạn hoặc bị cơ chế thu hồi phát hiện. State hợp lệ và nonce hợp lệ ở lần đăng nhập ban đầu không ngăn được việc phát lại access token sau đó. Điều này cho thấy state/nonce bảo vệ tính liên kết của giao dịch và ID token, còn bảo vệ bearer access token cần các biện pháp khác.

Khi chuyển sang Authorization Code + PKCE, OP chỉ trả code qua callback. SPA giữ verifier cho giao dịch, kiểm tra state rồi gửi code cùng verifier đến token endpoint. Token được trả ở bước đổi code; client xác minh ID token và sử dụng access token. Với BFF, backend có thể giữ token và chỉ cấp cookie phiên cho trình duyệt, giảm lượng token mà JavaScript có thể đọc.

## 13. Nguyên tắc cần ghi nhớ

1. OIDC Implicit Flow trả ID token trực tiếp qua authorization response; có thể trả thêm access token nếu response type yêu cầu.
2. Response type đặc trưng là `id_token` và `id_token token`; `token` riêng lẻ là OAuth Implicit Grant, không phải OIDC authentication response hoàn chỉnh.
3. Phản hồi thường dùng fragment; fragment không được gửi trong HTTP request nhưng JavaScript trên trang vẫn có thể đọc.
4. Nonce là bắt buộc trong OIDC Implicit Flow; state liên kết callback với giao dịch và giúp chống CSRF/response injection.
5. Client phải xác minh chữ ký, issuer, audience, thời hạn và nonce của ID token; kiểm tra `at_hash` khi access token được trả cùng ID token theo quy tắc OIDC.
6. ID token dành cho client; access token dành cho resource server và phải được API xác minh riêng.
7. Token front-channel có nguy cơ bị lộ qua XSS, script bên thứ ba, tiện ích, log hoặc telemetry; bearer token bị lộ có thể bị phát lại.
8. Implicit Flow không có bước đổi authorization code và không có PKCE; state/nonce không thay thế khả năng ràng buộc code của PKCE.
9. Với ứng dụng mới, ưu tiên Authorization Code Flow với PKCE S256; dùng BFF khi cần giữ token khỏi môi trường JavaScript.

Hiểu Implicit Flow giúp nhận diện và bảo vệ hệ thống cũ, nhưng lựa chọn triển khai mới nên hướng đến Authorization Code + PKCE. Hãy giữ token ngoài front-channel khi có thể, xác minh mọi phản hồi theo OIDC và thiết kế vòng đời phiên/token phù hợp với web, mobile hoặc dịch vụ đang sử dụng.
