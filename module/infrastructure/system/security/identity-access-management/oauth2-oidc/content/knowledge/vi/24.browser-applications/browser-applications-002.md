# Authorization Code với PKCE cho public client

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, ta phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi áp dụng authorization code, PKCE, scope, access token và ID token cho ứng dụng web, mobile và dịch vụ. Bài này tập trung vào ứng dụng chạy trực tiếp trong trình duyệt, chẳng hạn Single Page Application (SPA), khi ứng dụng là một **public client** và không thể giữ bí mật thông tin xác thực được nhúng trong mã phía người dùng.

Các nguyên tắc và ví dụ trong bài áp dụng cho mọi ngôn ngữ, framework và nhà cung cấp. PKCE (Proof Key for Code Exchange) bổ sung bằng chứng cho quy trình Authorization Code để authorization server chỉ đổi được authorization code khi bên đổi cung cấp đúng verifier đã gắn với yêu cầu ban đầu.

## Vì sao ứng dụng trình duyệt là public client?

OAuth 2.0 phân biệt client dựa trên khả năng giữ bí mật thông tin xác thực:

- **Confidential client** chạy trong môi trường có thể bảo vệ credential, chẳng hạn dịch vụ backend giữ client secret trong kho bí mật.
- **Public client** chạy trong môi trường mà người dùng hoặc bên khác có thể xem và sao chép mã cùng cấu hình, chẳng hạn ứng dụng JavaScript được tải xuống trình duyệt hoặc ứng dụng native.

Mã JavaScript của SPA được gửi đến trình duyệt của người dùng. Bất kỳ giá trị tĩnh nào được nhúng trong bundle, kể cả chuỗi có tên `client_secret`, đều có thể bị trích xuất. Vì vậy không thể dùng một client secret nhúng trong SPA để chứng minh danh tính bí mật của ứng dụng. Public client thường đăng ký phương thức xác thực tại token endpoint là `none` và dựa vào các cơ chế như redirect URI chính xác, PKCE, giới hạn scope và kiểm soát phiên.

PKCE không biến public client thành confidential client. Nó bảo vệ bước đổi authorization code khỏi kẻ chỉ chặn được code mà không có verifier. Nó không ngăn mã độc đang chạy cùng origin đọc verifier, lấy token hoặc thực hiện thao tác dưới phiên người dùng.

## Các thành phần và dữ liệu trong PKCE

Trong Authorization Code với PKCE có các thành phần chính:

- **Browser client:** ứng dụng SPA khởi tạo yêu cầu, giữ dữ liệu giao dịch tạm thời và đổi code.
- **Authorization server:** xác thực người dùng, xử lý consent và phát hành authorization code cùng token.
- **Resource server:** API kiểm tra access token và quyền trước khi trả dữ liệu.
- **`code_verifier`:** chuỗi ngẫu nhiên do client tạo cho một lần đăng nhập. Client giữ verifier để dùng khi đổi code.
- **`code_challenge`:** giá trị dẫn xuất từ verifier được gửi trong authorization request. Với phương pháp `S256`, challenge là Base64URL không padding của SHA-256 trên verifier.
- **`state`:** giá trị ngẫu nhiên dùng liên kết phản hồi với giao dịch do client khởi tạo, hỗ trợ phòng chống CSRF và nhầm lẫn phản hồi.
- **`nonce`:** giá trị OIDC liên kết ID token nhận được với yêu cầu xác thực ban đầu. Nó dùng khi client thực hiện OIDC; OAuth thuần không yêu cầu nonce.

Verifier phải được tạo bằng bộ sinh số ngẫu nhiên mật mã. Theo đặc tả PKCE, verifier dài từ 43 đến 128 ký tự và chỉ dùng chữ cái ASCII, chữ số hoặc các ký tự `-`, `.`, `_`, `~`. Challenge `S256` được tính theo công thức:

```text
code_challenge = BASE64URL_NO_PADDING(SHA256(ASCII(code_verifier)))
```

Chọn `S256` trong triển khai thực tế. Phương pháp `plain` gửi verifier trực tiếp làm challenge và không cung cấp mức bảo vệ tương đương khi challenge có thể bị quan sát. Không tự viết thuật toán băm hoặc Base64URL; dùng API mật mã và thư viện chuẩn của nền tảng.

## Luồng Authorization Code với PKCE

```mermaid
sequenceDiagram
    participant B as Browser client (public)
    participant AS as Authorization server
    participant RS as Resource server
    B->>B: Tạo verifier, challenge, state (và nonce cho OIDC)
    B->>AS: Redirect authorization request + challenge + state
    AS->>AS: Xác thực người dùng và xử lý consent
    AS-->>B: Redirect về callback với authorization code + state
    B->>B: Kiểm tra state và giao dịch đang chờ
    B->>AS: POST token request: code + verifier + redirect_uri
    AS->>AS: Tính challenge từ verifier và so khớp
    AS-->>B: Access token (và ID token nếu OIDC)
    B->>RS: Gọi API với access token
    RS->>RS: Xác minh token và kiểm tra quyền
    RS-->>B: Trả kết quả được phép
```

### 1. Đăng ký public client

Trên authorization server, đăng ký client như một public client và khai báo các redirect URI cần thiết. Với SPA, redirect URI thường là một trang callback thuộc origin của ứng dụng. Mỗi URI phải được đăng ký rõ ràng; authorization server nên so khớp chính xác với URI đã đăng ký, bao gồm scheme, host, port và path theo quy tắc của nhà cung cấp.

Không dùng wildcard rộng, redirect URI do người dùng tùy ý cung cấp hoặc endpoint chuyển hướng mở. Nếu kẻ tấn công điều khiển được đích redirect, authorization code có thể bị gửi đến nơi không đáng tin. Dùng HTTPS cho môi trường thực tế; ngoại lệ loopback cho môi trường phát triển phải theo đúng quy tắc của đặc tả và nhà cung cấp.

Đăng ký đúng loại client, grant `authorization_code`, hỗ trợ PKCE và phương thức xác thực token endpoint dành cho public client. Cấu hình issuer, endpoint authorization, endpoint token, scope và audience/API cần truy cập từ nguồn đáng tin cậy. Không đặt client secret trong bundle, biến môi trường được đóng gói vào frontend hay file cấu hình tải về trình duyệt.

### 2. Tạo giao dịch đăng nhập

Khi người dùng chọn đăng nhập, client tạo một bộ `code_verifier` mới cho giao dịch đó, tính `code_challenge` bằng `S256`, tạo `state` ngẫu nhiên và lưu các giá trị cần thiết trong vùng lưu trữ tạm thời phù hợp với vòng đời giao dịch. Nếu dùng OIDC, client tạo thêm `nonce`. Không tái sử dụng verifier hoặc state giữa các lần đăng nhập.

Lưu verifier và state gắn với đúng giao dịch, ví dụ trong bộ nhớ của ứng dụng hoặc một kho lưu trữ phiên có kiểm soát. Khi hỗ trợ nhiều tab hoặc nhiều yêu cầu đăng nhập đồng thời, cần có mã giao dịch để mỗi callback chỉ lấy đúng verifier và state của yêu cầu tương ứng. Không dùng một biến toàn cục bị ghi đè bởi lần đăng nhập mới.

### 3. Chuyển hướng đến authorization endpoint

Client điều hướng trình duyệt đến authorization endpoint qua một yêu cầu tương tự:

```http
GET /authorize?
  response_type=code&
  client_id=browser-app&
  redirect_uri=https%3A%2F%2Fapp.example.test%2Fauth%2Fcallback&
  scope=openid%20profile%20orders.read&
  state=<random-state>&
  code_challenge=<base64url-sha256-challenge>&
  code_challenge_method=S256&
  nonce=<random-nonce>
```

Ví dụ có `openid` và `nonce` vì minh họa một yêu cầu OIDC. Nếu chỉ dùng OAuth 2.0, bỏ các tham số OIDC và chọn scope theo API cần truy cập. Authorization server xác thực người dùng, áp dụng chính sách và consent, sau đó phát hành code gắn với client, redirect URI và code challenge.

Không đưa access token hoặc refresh token vào authorization request. Không tự thêm tham số tùy biến có thể thay đổi chính sách xác thực nếu chưa hiểu tác động của chúng.

### 4. Nhận callback và kiểm tra state

Sau khi hoàn tất, authorization server chuyển hướng trình duyệt về redirect URI đã đăng ký, thường mang `code` và `state`. Nếu người dùng từ chối hoặc yêu cầu gặp lỗi, callback có thể nhận `error` thay cho `code`.

Trước khi xử lý code, client phải tìm giao dịch đang chờ tương ứng và so sánh `state` nhận được với giá trị đã lưu bằng cách so sánh chính xác. Nếu thiếu state, sai state, giao dịch đã hết hạn hoặc đã được xử lý, dừng quy trình và không đổi code. Xóa giao dịch tạm thời sau khi hoàn tất hoặc thất bại để tránh callback cũ được xử lý lại.

`state` và PKCE giải quyết các vấn đề liên quan nhưng khác nhau. State xác nhận callback thuộc giao dịch mà client khởi tạo; PKCE chứng minh bên đổi code nắm verifier. Dùng cả hai theo thiết kế của ứng dụng. Với OIDC, `nonce` còn được kiểm tra trong ID token sau khi token được xác minh.

Authorization code là dữ liệu nhạy cảm trong thời gian ngắn. Trang callback nên tối giản, tránh tải script, pixel, analytics hoặc nội dung bên thứ ba trước khi xử lý code. Không ghi query string chứa code vào log. Sau khi lấy các tham số cần thiết và kiểm tra state, có thể loại bỏ chúng khỏi thanh địa chỉ bằng cơ chế thay thế lịch sử trình duyệt; áp dụng chính sách `Referrer-Policy` phù hợp để hạn chế rò rỉ URL.

### 5. Đổi code lấy token bằng verifier

Sau khi state hợp lệ, client gửi yêu cầu POST đến token endpoint qua HTTPS. Ví dụ minh họa:

```http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=browser-app&
code=<authorization-code>&
redirect_uri=https%3A%2F%2Fapp.example.test%2Fauth%2Fcallback&
code_verifier=<original-random-verifier>
```

Public client không gửi client secret. `redirect_uri` trong token request phải khớp URI đã dùng trong authorization request theo quy tắc của authorization server. Verifier là giá trị gốc, không phải challenge.

Authorization server lấy challenge đã lưu khi phát hành code, tính lại challenge từ verifier nhận được và so sánh. Nếu không khớp, code đã hết hạn, đã được dùng hoặc các ràng buộc client/redirect không hợp lệ, server từ chối yêu cầu. Code cần có thời hạn ngắn, chỉ dùng một lần và được ràng buộc với client, redirect URI cùng challenge.

Vì SPA gọi token endpoint trực tiếp từ origin của mình, trình duyệt có thể yêu cầu CORS cho request cross-origin. Authorization server phải cấu hình cho phép đúng origin của ứng dụng và các phương thức/header cần thiết. CORS chỉ là chính sách trình duyệt quyết định JavaScript nào được đọc phản hồi; nó không xác thực client, không thay thế PKCE và không nên dùng wildcard rộng cho endpoint trả token.

### 6. Kiểm tra kết quả và gọi API

Nếu yêu cầu thành công, client nhận access token và có thể nhận refresh token tùy chính sách; trong luồng OIDC, phản hồi còn có ID token. Client dùng access token gọi API theo cách API quy định, thường qua header `Authorization: Bearer`. Không gửi ID token đến resource server như access token.

Resource server phải xác minh access token theo chính sách của API: chữ ký nếu là JWT, issuer, audience, thời hạn và scope hoặc quyền cần thiết. Không dựa vào dữ liệu decode chưa xác minh. Nếu access token là opaque, resource server dùng introspection hoặc cơ chế do authorization server hỗ trợ.

Với OIDC, client xác minh ID token theo đặc tả: chữ ký và thuật toán được phép, issuer, audience chứa client ID, thời hạn và nonce đã gửi. Khi có nhiều audience, áp dụng quy tắc `azp` phù hợp. ID token là bằng chứng về kết quả xác thực dành cho client; nó không thay thế access token và không tự quyết định quyền truy cập API.

## Những biện pháp bảo vệ bổ sung trong trình duyệt

PKCE giải quyết rủi ro code bị chặn và đổi bởi một bên không có verifier. Nó không ngăn được mã JavaScript độc hại chạy trong origin hợp lệ. Nếu XSS xảy ra, script độc hại có thể đọc verifier, lấy token từ bộ nhớ hoặc gọi API dưới phiên người dùng. Vì vậy bảo vệ ứng dụng trình duyệt vẫn là phần thiết yếu của luồng OAuth/OIDC.

- Giảm nguy cơ XSS bằng cách encode đầu ra theo ngữ cảnh, tránh API chèn HTML không an toàn, làm sạch nội dung HTML khi buộc phải hiển thị và cập nhật thư viện phụ thuộc.
- Dùng Content Security Policy phù hợp, giới hạn script và nguồn tài nguyên; cân nhắc nonce hoặc hash cho script được phép. CSP là lớp phòng vệ bổ sung, không thay thế việc sửa lỗi XSS.
- Hạn chế script bên thứ ba trên trang callback và các trang có quyền truy cập token. Kiểm soát chuỗi cung ứng frontend, quyền của tiện ích mở rộng và pipeline phát hành.
- Tránh lưu access token hoặc refresh token dài hạn trong `localStorage` hay `sessionStorage` nếu có lựa chọn an toàn hơn. Các kho này có thể bị JavaScript cùng origin đọc khi XSS xảy ra. Giữ access token trong bộ nhớ giúp giảm thời gian tồn tại nhưng không ngăn script độc hại đang chạy đọc hoặc sử dụng token.
- Nếu kiến trúc cho phép, cân nhắc Backend for Frontend (BFF): backend thực hiện luồng OAuth/OIDC và giữ token; trình duyệt chỉ dùng cookie phiên được bảo vệ bằng `Secure`, `HttpOnly`, `SameSite` cùng biện pháp chống CSRF. Trong mô hình này, OAuth client nằm ở backend và có thể là confidential client. Nếu SPA vẫn tự gọi token endpoint thì SPA vẫn là public client.
- Nếu public client cần refresh token, áp dụng rotation và phát hiện reuse theo khả năng của authorization server. Bảo vệ refresh token nghiêm ngặt, giới hạn quyền và thời hạn, đồng thời có quy trình thu hồi khi thiết bị hoặc phiên bị xâm phạm.
- Dùng HTTPS toàn bộ đường đi, không đưa code/token vào URL ngoài redirect response cần thiết, không ghi token vào log, telemetry, crash report hoặc analytics.

## Lỗi triển khai thường gặp

| Lỗi | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Nhúng `client_secret` vào JavaScript | Người dùng có thể tải và đọc bundle. | Đăng ký client là public; không dựa vào secret phía trình duyệt. |
| Dùng Implicit Flow cho SPA mới | Token được trả trực tiếp qua front channel và có rủi ro rò rỉ cao hơn. | Dùng Authorization Code với PKCE theo thực hành OAuth hiện đại. |
| Bỏ PKCE hoặc dùng `plain` | Kẻ chặn được code có thể có cơ hội đổi code nếu không có ràng buộc verifier đủ mạnh. | Bắt buộc PKCE và dùng `S256`. |
| Tái sử dụng verifier hoặc state | Giao dịch có thể bị ghép nhầm hoặc phát lại. | Tạo giá trị mới cho mỗi giao dịch và ràng buộc với callback tương ứng. |
| Không kiểm tra state | Callback giả hoặc phản hồi ngoài luồng có thể bị chấp nhận. | So khớp state trước khi đổi code; từ chối giao dịch không khớp. |
| Dùng redirect URI rộng hoặc chuyển hướng mở | Code có thể bị gửi đến endpoint do kẻ tấn công kiểm soát. | Đăng ký và so khớp redirect URI chính xác; loại bỏ open redirect. |
| Dùng challenge thay cho verifier ở token request | Authorization server không thể xác minh bằng chứng đúng theo PKCE. | Gửi verifier gốc và giữ nguyên trong phạm vi giao dịch. |
| Nghĩ PKCE ngăn được XSS | Script độc hại cùng origin có thể đọc verifier hoặc token. | Bảo vệ frontend, hạn chế script, bảo vệ token và cân nhắc BFF. |
| Coi CORS là cơ chế xác thực | CORS không chứng minh danh tính client và không chặn mọi kiểu truy cập ngoài trình duyệt. | Dùng PKCE, redirect URI và xác minh token; cấu hình CORS đúng origin. |
| Dùng ID token gọi API | Nhầm assertion xác thực với credential ủy quyền. | Dùng access token dành cho audience của API. |

## Checklist kiểm thử trước khi đưa vào sử dụng

- Client được đăng ký là public client; không có secret nhúng trong bundle hoặc cấu hình frontend.
- Authorization request có `response_type=code`, redirect URI chính xác, `code_challenge` và `code_challenge_method=S256`.
- Mỗi giao dịch tạo verifier, challenge và state mới; OIDC tạo nonce mới.
- Authorization server từ chối yêu cầu thiếu PKCE nếu client yêu cầu PKCE bắt buộc, verifier sai, code hết hạn hoặc code đã được dùng.
- Callback từ chối state sai, thiếu state, giao dịch cũ và phản hồi lỗi không hợp lệ; code không bị đổi trước khi kiểm tra state.
- Token request gửi verifier gốc, đúng client ID và redirect URI, không gửi client secret.
- CORS chỉ cho phép origin cần thiết; token endpoint không dựa vào CORS để xác thực client.
- ID token được xác minh theo OIDC; access token được resource server xác minh theo audience và quyền của API.
- Trang callback không tải script bên thứ ba trước khi xử lý code; code không xuất hiện trong log hoặc telemetry.
- Kiểm thử XSS, chính sách CSP, vị trí lưu token, refresh token rotation và quy trình kết thúc phiên.

Authorization Code với PKCE là nền tảng phù hợp cho public client chạy trong trình duyệt vì authorization code không trực tiếp mang token qua front channel và việc đổi code đòi hỏi verifier gắn với giao dịch ban đầu. Mức bảo vệ thực tế còn phụ thuộc cách client quản lý state, redirect URI, token, script và phiên người dùng trong toàn bộ vòng đời ứng dụng.
