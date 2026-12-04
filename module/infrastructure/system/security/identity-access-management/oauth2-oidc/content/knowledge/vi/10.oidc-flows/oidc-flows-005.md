# Hybrid Flow và cách nhận biết trong hệ thống hiện có

OpenID Connect (OIDC) định nghĩa ba nhóm luồng chính dựa trên cách client nhận authorization code và token: Authorization Code Flow, Implicit Flow và Hybrid Flow. **Hybrid Flow** kết hợp hai kênh trao đổi: authorization endpoint trả về authorization code cùng một hoặc nhiều token qua trình duyệt (front-channel), sau đó client đổi code tại token endpoint để nhận token qua kết nối trực tiếp (back-channel).

Hybrid Flow vẫn là một phần hợp lệ của OIDC, nhưng đưa một số token qua user-agent khiến việc lưu trữ, xử lý callback và xác minh phản hồi phức tạp hơn Authorization Code Flow. Khi xây dựng hệ thống mới, Authorization Code Flow với PKCE thường là lựa chọn đơn giản hơn vì token được lấy qua token endpoint. Khi vận hành hoặc bảo trì hệ thống đã có, cần nhận biết chính xác Hybrid Flow đang được cấu hình và sử dụng ra sao trước khi thay đổi.

## Hybrid Flow là gì?

Trong Hybrid Flow, client yêu cầu `response_type` có chứa `code` và ít nhất một trong hai giá trị `id_token` hoặc `token`. Authorization server trả authorization code cùng các giá trị được yêu cầu qua authorization response. Client dùng code tại token endpoint để hoàn tất việc lấy token.

Các response type Hybrid thường gặp:

| `response_type` | Authorization response qua front-channel | Vai trò của token endpoint |
|---|---|---|
| `code id_token` | Authorization code và ID token | Client đổi code để nhận token response, gồm access token và ID token theo OIDC |
| `code token` | Authorization code và access token | Client đổi code để nhận ID token theo OIDC và token response tương ứng |
| `code id_token token` | Authorization code, ID token và access token | Client vẫn đổi code tại token endpoint để hoàn tất luồng và nhận token response |

Thứ tự các giá trị trong `response_type` không làm thay đổi ý nghĩa của chúng. Client phải hỗ trợ đúng tổ hợp đã đăng ký và được OP công bố. Không nên suy ra luồng chỉ từ việc thấy một ID token hoặc access token ở đâu đó; cần xem `response_type`, `response_mode`, phản hồi thực tế và bước đổi code.

## Front-channel và back-channel

Hai kênh có đặc điểm bảo mật khác nhau:

| Kênh | Đường đi | Dữ liệu thường xuất hiện | Rủi ro chính |
|---|---|---|---|
| Front-channel | Authorization server → trình duyệt/user-agent → client callback | Code, ID token và/hoặc access token tùy response type | Dữ liệu có thể xuất hiện trong URL, lịch sử, log, script trình duyệt, extension hoặc telemetry |
| Back-channel | Client → token endpoint qua HTTPS trực tiếp | Authorization code, PKCE verifier và token response | Cần bảo vệ xác thực client, code, verifier và token trong giao tiếp server-to-server hoặc ứng dụng tới OP |

`response_mode` xác định cách authorization response được gửi qua user-agent, chẳng hạn query, fragment hoặc `form_post` nếu OP hỗ trợ. Client cần kiểm tra mode được cấu hình và xử lý đúng vị trí dữ liệu đến. Không được giả định mọi Hybrid Flow đều dùng cùng một mode hoặc token luôn nằm trong query string.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as OIDC Client
    participant OP as OpenID Provider
    U->>C: Bắt đầu đăng nhập
    C-->>U: Chuyển hướng với response_type Hybrid
    U->>OP: Authorization request
    OP->>U: Xác thực và consent khi cần
    OP-->>U: Authorization response: code + token theo response_type
    U-->>C: Callback qua front-channel
    C->>C: Kiểm tra state, nonce và hash claim phù hợp
    C->>OP: Đổi code tại token endpoint
    OP-->>C: Token response qua back-channel
    C->>C: Xác minh ID token và hoàn tất phiên
```

Sơ đồ khái quát luồng Hybrid. Trong triển khai thực tế, client phải tuân theo response type, response mode và quy tắc xác minh tương ứng; các token được trả từ front-channel và token endpoint không được xem là cùng một phản hồi.

## Các giá trị ràng buộc trong Hybrid Flow

Hybrid Flow cần nhiều lớp bảo vệ vì một phần kết quả được gửi qua trình duyệt:

- `state`: do client tạo, gắn với giao dịch đăng nhập và được trả lại trong authorization response. Client kiểm tra state tại callback để liên kết phản hồi với yêu cầu ban đầu và giảm nguy cơ CSRF hoặc callback bị chèn.
- `nonce`: do OIDC client tạo và gửi trong authorization request. Nếu ID token được phát hành cho giao dịch đó, client xác minh claim `nonce` trong ID token khớp giá trị đã lưu.
- `code_challenge` và `code_verifier`: PKCE ràng buộc authorization code với client đã khởi tạo giao dịch. Client gửi challenge ở authorization request và verifier ở token request; ưu tiên `S256`.
- `c_hash`: claim trong ID token dùng để ràng buộc authorization code được trả cùng authorization response với ID token. Client xác minh claim này theo quy tắc OIDC cho response type tương ứng.
- `at_hash`: claim dùng để ràng buộc access token được trả qua authorization response với ID token khi quy tắc OIDC yêu cầu. Client không bỏ qua việc kiểm tra chỉ vì chữ ký ID token hợp lệ.

`c_hash` và `at_hash` được tính từ giá trị code hoặc access token tương ứng bằng hàm băm gắn với thuật toán ký của ID token, sau đó lấy nửa trái của kết quả và mã hóa Base64url. Client nên dùng thư viện OIDC đã được kiểm chứng để xử lý đúng thuật toán, padding và các điều kiện xác minh thay vì tự viết phép kiểm tra rời rạc.

Ngoài các giá trị trên, client cần xác minh chữ ký ID token bằng khóa tin cậy của issuer và kiểm tra `iss`, `aud`, `exp`, `iat`, `azp` khi áp dụng cùng các quy tắc OIDC khác. Nếu OP hỗ trợ tham số issuer trong authorization response theo RFC 9207, client nên xác minh giá trị issuer phản hồi để giảm nguy cơ authorization server mix-up. Client cũng phải xác thực confidential client tại token endpoint theo phương thức đã đăng ký; PKCE không thay thế bước đó.

## Khác biệt giữa Code Flow, Hybrid Flow và Implicit Flow

| Đặc điểm | Authorization Code Flow | Hybrid Flow | Implicit Flow |
|---|---|---|---|
| Authorization response có code | Có | Có | Không |
| Token được trả qua front-channel | Không; token được lấy tại token endpoint | Có thể có ID token và/hoặc access token | Có ID token và/hoặc access token theo response type |
| Token endpoint được dùng để đổi code | Có | Có | Không có code để đổi |
| PKCE | Nên dùng và được khuyến nghị cho public client | Có thể và nên dùng để bảo vệ code | Không giải quyết được rủi ro của token trả trực tiếp theo Implicit |
| Độ phức tạp callback | Thấp hơn | Cao hơn do phải xác minh nhiều dữ liệu front-channel | Có xử lý token front-channel nhưng không có bước đổi code |

Ví dụ, `response_type=code` là Authorization Code Flow. `response_type=code id_token` là Hybrid Flow. `response_type=id_token token` là Implicit Flow vì không có authorization code. Việc một hệ thống có hỗ trợ Implicit trong metadata không chứng minh client đang dùng nó; cần kiểm tra request thực tế.

## Cách nhận biết Hybrid Flow trong hệ thống hiện có

Khi khảo sát một hệ thống đang chạy, cần kết hợp metadata của OP, cấu hình đăng ký client và dấu vết giao dịch đã được làm sạch. Không nên chỉ nhìn vào tên thư viện hoặc một URL callback đơn lẻ.

### 1. Kiểm tra OIDC Discovery metadata

Tài liệu discovery của OP thường công bố các trường:

- `issuer`: định danh OP mà client tin cậy.
- `authorization_endpoint`: nơi client gửi authorization request.
- `token_endpoint`: nơi client đổi code.
- `response_types_supported`: các response type OP hỗ trợ, có thể bao gồm `code id_token`, `code token` hoặc `code id_token token`.
- `response_modes_supported`: các response mode được hỗ trợ, ví dụ `query`, `fragment` hoặc `form_post`.
- `grant_types_supported`: các grant type được OP hỗ trợ nếu trường này được công bố.

Ví dụ metadata rút gọn:

```json
{
  "issuer": "https://identity.example.com/",
  "authorization_endpoint": "https://identity.example.com/authorize",
  "token_endpoint": "https://identity.example.com/token",
  "response_types_supported": [
    "code",
    "code id_token",
    "code token",
    "code id_token token"
  ],
  "response_modes_supported": ["query", "fragment", "form_post"]
}
```

Metadata cho biết khả năng của OP, không cho biết từng client đang dùng response type nào. Một OP có thể hỗ trợ Hybrid Flow nhưng tất cả client hiện tại đều chỉ dùng `code`.

### 2. Kiểm tra client registration

Trong cấu hình client tại OP hoặc kho quản trị định danh, xem các thuộc tính tương ứng:

- `client_id` và loại client (public hay confidential).
- `redirect_uris` đã đăng ký.
- `response_types` được phép cho client.
- `grant_types` được phép, thường có `authorization_code` khi dùng Hybrid.
- Phương thức xác thực client tại token endpoint.
- PKCE có bắt buộc không và phương thức challenge nào được phép.

Tên trường có thể khác nhau giữa các nhà cung cấp, nhưng cần xác định rõ response type nào được đăng ký cho client. Nếu registration chỉ cho phép `code`, client không thể hợp lệ chuyển sang `code id_token` chỉ bằng cách thay URL.

### 3. Kiểm tra authorization request thực tế

Quan sát request đến authorization endpoint trong môi trường thử nghiệm hoặc qua log đã được làm sạch. Trường quan trọng nhất là `response_type`:

```text
response_type=code%20id_token
```

Giá trị trên biểu thị `code id_token`, tức Hybrid Flow. Cũng cần xem `scope` có chứa `openid`, `response_mode`, `state`, `nonce`, `code_challenge` và `code_challenge_method` hay không. Không lưu nguyên request URL nếu nó chứa dữ liệu nhạy cảm; chỉ ghi các tên tham số và giá trị cấu hình không bí mật cần cho chẩn đoán.

### 4. Kiểm tra callback và bước đổi code

Trong một giao dịch Hybrid, callback có thể nhận code cùng ID token hoặc access token theo response type. Với `form_post`, dữ liệu có thể nằm trong body của POST thay vì URL. Sau callback, client vẫn gửi authorization code đến token endpoint để đổi lấy token response. Dấu hiệu mạnh để nhận biết Hybrid là tổ hợp:

1. Authorization request dùng response type chứa `code` và `id_token` hoặc `token`.
2. Authorization response trả code cùng ít nhất một token qua front-channel.
3. Client tiếp tục đổi code tại token endpoint.

Nếu callback chỉ nhận code rồi token chỉ xuất hiện trong phản hồi token endpoint, đó thường là Authorization Code Flow thuần. Nếu không có code và token được trả trực tiếp từ authorization endpoint, đó là dấu hiệu của Implicit Flow, không phải Hybrid.

### 5. Kiểm tra an toàn mà không thu thập credential

Khi điều tra hệ thống hiện có, không copy hoặc chia sẻ giá trị thực của `code`, `access_token`, `id_token`, `refresh_token`, `code_verifier` hay cookie phiên. Dùng log đã che giá trị, bản ghi tên trường, response type, response mode và kết quả xác minh. Nếu cần kiểm tra một callback, hãy dùng môi trường test với tài khoản và dữ liệu thử nghiệm; xóa credential sau khi hoàn tất.

## Rủi ro và biện pháp bảo vệ

Token đi qua front-channel làm tăng bề mặt rủi ro:

- Token có thể bị lộ qua URL, browser history, extension, script bên thứ ba, log reverse proxy hoặc telemetry.
- ID token có thể bị phát lại hoặc chèn nếu client bỏ qua nonce, hash claim hoặc xác minh chữ ký.
- Authorization code có thể bị đánh cắp hoặc chèn nếu thiếu PKCE, state và kiểm tra callback.
- Client có thể nhầm ID token với access token và gửi nhầm token đến API.
- Cấu hình redirect URI hoặc response mode yếu có thể làm dữ liệu đến sai nơi hoặc bị ghi nhận ngoài ý muốn.

Các biện pháp nên áp dụng:

- Ưu tiên Authorization Code Flow với PKCE cho client mới nếu không có yêu cầu cụ thể cần Hybrid.
- Nếu phải duy trì Hybrid, giới hạn response type và response mode ở mức cần thiết; tắt các response type không dùng.
- Dùng PKCE S256, state ngẫu nhiên theo giao dịch và nonce cho OIDC; kiểm tra `c_hash`/`at_hash` theo response type.
- So khớp chính xác redirect URI; không cho phép open redirect hoặc callback chuyển tiếp đến URL tùy ý.
- Xác minh ID token đầy đủ: chữ ký, issuer, audience, thời hạn, nonce và các hash claim cần thiết.
- Không ghi token/code/verifier vào log; làm sạch URL callback sớm và hạn chế tài nguyên bên thứ ba tại callback.
- Chỉ gửi access token đến resource server đúng audience qua TLS; resource server vẫn phải xác minh token và quyền trên tài nguyên.
- Bảo vệ refresh token và phiên ứng dụng độc lập với PKCE; đăng xuất và thu hồi token theo đúng vòng đời của từng trạng thái.

## Ví dụ: nhận biết một client đang dùng Hybrid

Một ứng dụng web cũ đăng ký tại OP với response type `code id_token`. Khi người dùng đăng nhập, client chuyển hướng đến authorization endpoint với `scope=openid profile`, state, nonce và PKCE challenge. Callback nhận `code` cùng `id_token` qua response mode đã cấu hình. Client xác minh ID token, bao gồm chữ ký, issuer, audience, nonce và `c_hash` ràng buộc code. Sau đó backend đổi code tại token endpoint với PKCE verifier và xác thực client theo registration để nhận token response.

Khi kiểm tra cấu hình, chỉ thấy `code id_token` trong metadata chưa đủ kết luận client đang dùng Hybrid. Cần xác nhận response type trong registration và request thực tế; sau đó đối chiếu callback có nhận token front-channel và client có đổi code tại token endpoint hay không. Nếu ứng dụng chỉ cần đăng nhập và gọi API, nhóm vận hành có thể đánh giá chuyển sang Authorization Code Flow với PKCE để giảm số token đi qua trình duyệt, nhưng cần kiểm tra tương thích và kế hoạch chuyển đổi trước khi thay đổi cấu hình.

## Tự kiểm tra

1. Vì sao `response_type=code id_token` được xếp vào Hybrid Flow?
2. Dữ liệu nào đi qua front-channel và dữ liệu nào được lấy qua token endpoint?
3. `c_hash` và `at_hash` ràng buộc những giá trị nào trong Hybrid Flow?
4. Metadata `response_types_supported` chứng minh điều gì và không chứng minh điều gì về một client cụ thể?
5. Làm thế nào phân biệt Authorization Code Flow, Hybrid Flow và Implicit Flow từ authorization request và callback?
6. Vì sao một hệ thống mới thường nên ưu tiên Authorization Code Flow với PKCE nếu không có nhu cầu cụ thể về Hybrid?

Người học nắm vững bài này khi có thể nhận diện Hybrid Flow từ response type và dấu vết front-channel/back-channel, giải thích được các kiểm tra hash claim và chỉ ra cách khảo sát cấu hình hiện có mà không làm lộ credential.
