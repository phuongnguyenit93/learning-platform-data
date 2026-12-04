# Đổi code tại token endpoint

Trong Authorization Code Flow, authorization server (AS) trả về một **authorization code** sau khi xử lý yêu cầu ủy quyền. Client gửi code đến **token endpoint** để đổi lấy access token và, nếu sử dụng OpenID Connect (OIDC), có thể nhận thêm ID Token. Nếu được AS cho phép, phản hồi cũng có thể chứa refresh token.

Đổi code là bước chuyển từ kết quả ủy quyền qua trình duyệt (front channel) sang token được cấp qua kết nối trực tiếp giữa client và AS (back channel). Bước này ràng buộc code với đúng client, redirect URI và PKCE verifier, nhờ đó hạn chế việc một bên khác đánh cắp code rồi sử dụng nó. Các nguyên tắc trong bài áp dụng cho ứng dụng web, mobile và dịch vụ, không phụ thuộc Java hay framework.

## 1. Vị trí của token endpoint trong luồng Authorization Code

Token endpoint là endpoint do AS công bố trong metadata, thường có tên `/token`. Client phải lấy địa chỉ từ cấu hình issuer tin cậy hoặc metadata đã xác minh, không tự ghép URL từ tên miền hoặc nhận endpoint tùy ý từ người dùng.

Luồng tổng quát:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as Trình duyệt / user agent
    participant C as Client
    participant AS as Authorization server
    participant RS as Resource server
    C->>C: Tạo code_verifier và code_challenge
    C->>B: Mở authorization request
    B->>AS: response_type=code, state, PKCE
    AS->>U: Xác thực và xử lý consent
    U-->>AS: Chấp thuận
    AS-->>B: Redirect đến callback với code và state
    B-->>C: Chuyển authorization response đến callback
    C->>C: Kiểm tra state và phản hồi
    C->>AS: POST token request (code, redirect_uri, code_verifier)
    Note over C,AS: Confidential client xác thực theo phương thức đã đăng ký
    AS->>AS: Kiểm tra code, client, redirect URI và PKCE
    AS-->>C: Access token, có thể kèm refresh token / ID Token
    C->>RS: Gọi API bằng access token
    RS->>RS: Xác minh token và kiểm tra quyền
    RS-->>C: Trả tài nguyên hoặc từ chối
```

Client chỉ đổi code sau khi nhận authorization response hợp lệ và kiểm tra `state` khớp với yêu cầu đã khởi tạo. Authorization code là thông tin dùng một lần, có thời hạn ngắn và phải được AS ràng buộc với client đã yêu cầu nó.

## 2. Token request gửi đến token endpoint

Theo OAuth 2.0, client gửi token request bằng HTTP `POST` qua TLS. Body thường có kiểu `application/x-www-form-urlencoded`. Với Authorization Code Grant, tham số cốt lõi gồm:

| Tham số | Ý nghĩa |
| --- | --- |
| `grant_type` | Phải có giá trị `authorization_code` để chỉ rõ client đang đổi authorization code. |
| `code` | Authorization code nhận được từ authorization response. |
| `redirect_uri` | Phải gửi nếu tham số này đã được đưa vào authorization request; giá trị phải giống hệt URI đã dùng trước đó. |
| `client_id` | Định danh client trong trường hợp client không xác thực tại token endpoint, chẳng hạn public client. |
| `code_verifier` | Giá trị PKCE bí mật tạm thời do client tạo trước authorization request; bắt buộc khi yêu cầu authorize đã dùng PKCE. |

Ví dụ token request cho public client:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=SplxlOBeZQQYbYS6WxSbIA&redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&client_id=web-public-client&code_verifier=Y3J5cHRvZ3JhcGhpYy1yYW5kb20tdmVyaWZpZXIuLi4
```

Giá trị code và verifier trong ví dụ chỉ minh họa định dạng. Trong hệ thống thật, client phải tạo verifier bằng bộ sinh số ngẫu nhiên mật mã, không dùng chuỗi cố định hoặc giá trị đoán được.

### Confidential client và public client

AS cần xác định client đang đổi code là client nào. Cách xác thực phụ thuộc loại client và phương thức đã đăng ký:

- **Confidential client** có khả năng bảo vệ thông tin xác thực, ví dụ backend của ứng dụng web hoặc dịch vụ chạy trong môi trường do tổ chức kiểm soát. Client phải xác thực tại token endpoint bằng phương thức đã đăng ký, chẳng hạn `client_secret_basic`, `private_key_jwt` hoặc mutual TLS nếu AS hỗ trợ.
- **Public client** như SPA hoặc ứng dụng mobile không thể giữ một secret chung trong mã được phân phối cho người dùng. Client gửi `client_id` để nhận diện và dùng PKCE để ràng buộc code với phiên khởi tạo. Không nhúng `client_secret` vào JavaScript, ứng dụng mobile hay desktop rồi coi đó là bí mật.

Ví dụ với confidential client sử dụng HTTP Basic:

```http
POST /token HTTP/1.1
Host: identity.example.com
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=...&redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&code_verifier=...
```

`<client-credentials>` là phần thông tin xác thực được tạo theo quy tắc HTTP Basic và OAuth cho client đã đăng ký; không ghi giá trị thật vào tài liệu, log hoặc ví dụ chia sẻ. Nếu dùng `private_key_jwt` hoặc mutual TLS, request sẽ mang bằng chứng xác thực tương ứng thay cho Basic. Một request không nên trộn nhiều phương thức client authentication cùng lúc.

## 3. PKCE: chứng minh client giữ đúng verifier

Proof Key for Code Exchange (PKCE) bổ sung một cặp giá trị để AS kiểm tra rằng bên đổi code là bên đã tạo authorization request. Cơ chế này đặc biệt quan trọng với public client, nhưng cũng được khuyến nghị cho confidential client.

Trước khi chuyển người dùng đến AS, client tạo `code_verifier` ngẫu nhiên. Sau đó client tính `code_challenge` và gửi challenge cùng phương thức trong authorization request:

```text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
```

Khi nhận code, client gửi `code_verifier` gốc trong token request. AS tính lại challenge từ verifier và so sánh với challenge đã lưu khi cấp code. Nếu không khớp, AS từ chối đổi code.

Các nguyên tắc quan trọng:

- Verifier phải được tạo bằng bộ sinh ngẫu nhiên mật mã, có độ dài từ 43 đến 128 ký tự theo tập ký tự cho phép của PKCE.
- Ưu tiên `S256`; tránh `plain` khi có thể dùng `S256`.
- Giữ verifier gắn với đúng yêu cầu authorize đang chờ và chỉ dùng cho lần đổi code tương ứng.
- Không gửi verifier qua redirect URI, không ghi verifier vào log và không tái sử dụng verifier cho nhiều yêu cầu.
- Nếu AS không hỗ trợ PKCE cho luồng cần dùng, cần đánh giá lại cấu hình hoặc nhà cung cấp thay vì tự bỏ bước này trong một public client.

PKCE bảo vệ code khi code bị chặn hoặc rò rỉ qua front channel. Nó không thay thế việc kiểm tra `state`, đối sánh redirect URI, xác thực confidential client hoặc bảo vệ access token sau khi được phát hành.

## 4. Các kiểm tra AS phải thực hiện khi đổi code

Khi nhận token request, AS không chỉ kiểm tra code có tồn tại. AS cần xác minh code được phát hành trong đúng giao dịch và mọi điều kiện gắn với code vẫn còn hợp lệ.

| Kiểm tra | Mục đích |
| --- | --- |
| Code tồn tại, chưa hết hạn và chưa bị sử dụng | Ngăn code giả, code cũ hoặc phát lại code đã đổi. |
| Code được phát hành cho đúng client | Ngăn client khác sử dụng code bị đánh cắp. |
| Client authentication hợp lệ, nếu client là confidential | Xác minh danh tính client theo phương thức đăng ký. |
| Redirect URI trùng với giá trị gắn với code | Ngăn đổi code tại một callback khác với callback đã nhận code. |
| PKCE verifier khớp challenge đã lưu | Chứng minh bên đổi code giữ verifier của yêu cầu ban đầu. |
| Các điều kiện cấp quyền vẫn còn hiệu lực | Áp dụng chính sách, grant và trạng thái consent hiện hành. |

Authorization code cần được tiêu thụ theo cách nguyên tử: nếu hai token request đồng thời gửi cùng code, chỉ một request được phép thành công. AS phải đánh dấu code đã sử dụng ngay khi giao dịch đổi code được chấp nhận để ngăn replay trong điều kiện tranh chấp.

Code thường có thời hạn ngắn. OAuth 2.0 yêu cầu code hết hạn sau một thời gian ngắn và khuyến nghị tối đa 10 phút; nhà cung cấp thường chọn khoảng thời gian ngắn hơn. Code cũng phải bị vô hiệu hóa sau khi sử dụng thành công.

### Đối sánh redirect URI

Nếu `redirect_uri` có trong authorization request, token request phải gửi lại cùng giá trị. AS so sánh với URI đã gắn vào authorization code. Không tự bỏ dấu `/` cuối, đổi scheme, host, port, path hoặc chuẩn hóa theo cách làm thay đổi giá trị đã đăng ký.

Ví dụ, nếu code được cấp cho:

```text
https://app.example.com/oauth/callback
```

thì token request không được thay bằng:

```text
https://app.example.com/oauth/callback/
```

Sự khác nhau nhỏ này vẫn có thể làm yêu cầu bị từ chối. Việc kiểm tra redirect URI tại token endpoint bổ sung cho kiểm tra đã thực hiện ở authorization endpoint.

## 5. Token response khi đổi code thành công

Nếu mọi kiểm tra thành công, AS trả JSON token response. Ví dụ OAuth 2.0:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<access-token>",
  "token_type": "Bearer",
  "expires_in": 3600,
  "refresh_token": "<refresh-token>",
  "scope": "orders.read"
}
```

Các trường thường gặp:

| Trường | Ý nghĩa |
| --- | --- |
| `access_token` | Token client dùng để gọi resource server. Đây là trường cốt lõi trong token response OAuth thành công. |
| `token_type` | Loại token, thường là `Bearer`; client gửi theo cách tương ứng khi gọi API. |
| `expires_in` | Thời gian sống của access token tính bằng giây nếu AS cung cấp. |
| `refresh_token` | Token tùy chọn để xin access token mới khi được AS cấp. Cần bảo vệ cẩn thận vì có thể sống lâu hơn access token. |
| `scope` | Scope thực tế được cấp nếu khác với scope yêu cầu hoặc nếu AS trả trường này. |
| `id_token` | Có trong OIDC token response khi client đã thực hiện yêu cầu xác thực OIDC hợp lệ. |

Token response cần có header chống lưu cache như `Cache-Control: no-store` và `Pragma: no-cache`. Client và hạ tầng trung gian không được cache hoặc ghi token response vào log thông thường.

### Xử lý ID Token trong OIDC

Khi yêu cầu OIDC có scope `openid`, token response của Authorization Code Flow có thể chứa ID Token. Client cần xác minh ID Token trước khi sử dụng thông tin danh tính, tối thiểu gồm:

- Chữ ký hợp lệ theo khóa tin cậy của issuer và thuật toán được cho phép.
- `iss` khớp chính xác issuer mà client đã cấu hình.
- `aud` chứa `client_id` của ứng dụng; kiểm tra `azp` khi quy tắc OIDC yêu cầu, đặc biệt khi có nhiều audience.
- Token chưa hết hạn theo `exp` và các điều kiện thời gian liên quan.
- `nonce` khớp với giá trị client đã gửi trong authorization request nếu có sử dụng nonce.

ID Token là thông tin xác thực dành cho client. Client không gửi ID Token đến API thay cho access token. Resource server phải nhận access token có audience dành cho chính API và tự xác minh token theo hợp đồng của issuer.

## 6. Xử lý lỗi tại token endpoint

Nếu AS không thể đổi code, token endpoint trả lỗi theo định dạng OAuth. Một số lỗi thường gặp:

| Mã lỗi | Nguyên nhân thường gặp | Hành động phù hợp của client |
| --- | --- | --- |
| `invalid_request` | Thiếu tham số bắt buộc, lặp tham số hoặc request không đúng định dạng. | Kiểm tra cách tạo form body và các tham số. Không lặp lại nguyên request lỗi mà chưa sửa. |
| `invalid_client` | Client authentication thất bại hoặc client không hợp lệ. | Kiểm tra client ID, secret, chữ ký assertion, chứng thư và phương thức đã đăng ký. Không log credential. |
| `invalid_grant` | Code không hợp lệ, hết hạn, đã dùng, không gắn với client/redirect URI hoặc PKCE verifier sai. | Bắt đầu một authorization request mới; không thử dùng lại code cũ. |
| `unauthorized_client` | Client không được phép sử dụng grant này. | Kiểm tra cấu hình grant của client với AS. |
| `unsupported_grant_type` | AS không hỗ trợ giá trị `grant_type` gửi lên. | Xác nhận metadata và cấu hình client; không đổi sang grant khác một cách tùy tiện. |
| `invalid_scope` | Scope được yêu cầu không hợp lệ hoặc không được phép. | Xin scope tối thiểu đã được đăng ký và được chính sách cho phép. |

`invalid_grant` thường gặp khi code bị dùng lại hoặc PKCE verifier không khớp. Vì authorization code là dùng một lần, client không nên tự động retry cùng một code sau timeout không rõ kết quả: AS có thể đã tiêu thụ code nhưng phản hồi bị mất trên đường truyền. Khi không xác định được kết quả, client nên khởi tạo lại luồng authorize theo chính sách và không gửi lại code cũ.

Client cần xử lý lỗi mà không tiết lộ code, verifier, client secret hoặc token cho người dùng cuối. Log chẩn đoán nên dùng correlation ID và thông tin lỗi đã loại bỏ bí mật. Không đưa toàn bộ query string của callback hoặc body token request vào log.

## 7. Bảo vệ code và token trong suốt quá trình đổi

Authorization code tồn tại trong thời gian ngắn nhưng vẫn là dữ liệu nhạy cảm. Access token và refresh token còn nhạy cảm hơn vì có thể dùng để truy cập tài nguyên sau khi được cấp.

Các biện pháp quan trọng:

- **Dùng TLS:** authorization endpoint, token endpoint và resource server phải được gọi qua kênh bảo mật; client kiểm tra chứng thư máy chủ.
- **Giữ callback gọn và an toàn:** callback xử lý code/state, không chuyển tiếp query chứa code đến bên thứ ba, không tải nội dung ngoài tin cậy trước khi xóa dữ liệu nhạy cảm khỏi URL nếu kiến trúc cho phép.
- **Bảo vệ verifier:** giữ `code_verifier` trong bộ nhớ hoặc vùng lưu tạm an toàn gắn với giao dịch đang chờ; xóa sau khi đổi code hoặc khi giao dịch hết hạn.
- **Không log bí mật:** che code, verifier, client secret, access token, refresh token và ID Token trong log, tracing, crash report và công cụ giám sát.
- **Lưu token phù hợp với loại client:** backend web nên giữ token phía máy chủ và tạo phiên ứng dụng an toàn; ứng dụng mobile dùng kho lưu trữ an toàn của hệ điều hành; ứng dụng chạy trong trình duyệt cần giảm tối đa khả năng token bị truy cập bởi mã không tin cậy.
- **Giới hạn quyền và thời hạn:** chỉ yêu cầu scope cần thiết, đặt access token có thời hạn phù hợp và áp dụng refresh token rotation hoặc ràng buộc người gửi nếu hệ thống hỗ trợ.
- **Ngăn phát lại:** AS tiêu thụ code một lần; client không tái sử dụng code hoặc verifier và xử lý timeout theo hướng an toàn.

## 8. Ví dụ thực tế: ứng dụng mobile nhận token để gọi API

Một ứng dụng mobile cần đăng nhập người dùng và đọc đơn hàng. Ứng dụng đăng ký là public client, dùng Authorization Code + PKCE và scope `openid orders.read`.

1. Ứng dụng tạo verifier ngẫu nhiên, tính challenge bằng `S256`, lưu verifier gắn với giao dịch đăng nhập và mở trình duyệt hệ thống.
2. Ứng dụng chuyển người dùng đến authorization endpoint với `response_type=code`, `client_id`, `redirect_uri`, `scope`, `state`, `code_challenge` và `code_challenge_method=S256`.
3. Sau khi người dùng đăng nhập và chấp thuận, AS chuyển authorization code về URI đã đăng ký cùng state.
4. Ứng dụng kiểm tra state, xác nhận callback thuộc giao dịch đang chờ và gửi POST đến token endpoint với `grant_type=authorization_code`, code, redirect URI, client ID và code verifier.
5. AS xác minh code chưa hết hạn/chưa dùng, đúng client và redirect URI, đồng thời PKCE verifier khớp challenge. Nếu hợp lệ, AS trả access token và ID Token theo yêu cầu OIDC.
6. Ứng dụng xác minh ID Token để hoàn tất đăng nhập, bảo vệ token theo khả năng lưu trữ của nền tảng và gửi access token đến API đơn hàng.
7. API xác minh access token, kiểm tra scope `orders.read` và kiểm tra người dùng có quyền xem từng đơn hàng trước khi trả dữ liệu.

Nếu ứng dụng bị gián đoạn sau khi gửi token request, nó không nên mặc định code vẫn dùng được. AS có thể đã đổi code thành công. Ứng dụng cần xử lý phiên chưa rõ kết quả bằng cách khởi tạo lại luồng authorize hoặc dùng cơ chế phục hồi phiên đã thiết kế, thay vì retry mù quáng cùng code.

## 9. Checklist khi triển khai token exchange

- [ ] Token endpoint được lấy từ issuer/metadata tin cậy và được gọi qua TLS.
- [ ] Token request dùng HTTP POST và `application/x-www-form-urlencoded`.
- [ ] `grant_type` là `authorization_code`; code và redirect URI thuộc cùng giao dịch authorize.
- [ ] Public client gửi `client_id`, không nhúng client secret; confidential client xác thực theo phương thức đã đăng ký.
- [ ] PKCE verifier được tạo ngẫu nhiên, gắn với giao dịch và gửi đúng một lần; ưu tiên `S256`.
- [ ] AS kiểm tra code còn hạn, chưa sử dụng, đúng client, redirect URI và PKCE.
- [ ] AS tiêu thụ code nguyên tử để chỉ một lần đổi thành công.
- [ ] Token response không bị cache hoặc ghi log; client bảo vệ access token, refresh token và ID Token.
- [ ] Client xác minh ID Token theo OIDC trước khi dùng danh tính và chỉ gửi access token đến API.
- [ ] Lỗi `invalid_grant`, timeout và lỗi xác thực client được xử lý mà không retry code cũ một cách mù quáng.

Đổi code tại token endpoint là bước hoàn tất Authorization Code Flow. AS phải xác minh code, client, redirect URI và PKCE trước khi phát hành token; client phải bảo vệ token và xác minh ID Token nếu dùng OIDC. Khi các kiểm tra này được thực hiện đúng, authorization code trở thành cầu nối dùng một lần giữa bước ủy quyền và quyền truy cập API.
