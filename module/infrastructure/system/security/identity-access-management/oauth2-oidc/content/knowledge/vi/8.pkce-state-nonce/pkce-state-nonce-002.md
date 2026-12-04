# Code verifier, code challenge và phương thức S256

Trong OAuth 2.0 Authorization Code Flow, client nhận một authorization code qua trình duyệt rồi đổi code tại token endpoint để lấy access token. Nếu kẻ tấn công chặn được code trong quá trình chuyển hướng, họ có thể thử đổi code đó lấy token. **PKCE (Proof Key for Code Exchange)** giảm nguy cơ này bằng cách ràng buộc authorization code với một bí mật ngẫu nhiên mà client tạo cho riêng giao dịch. Client gửi bản biến đổi của bí mật trong yêu cầu ủy quyền và chỉ gửi bí mật gốc khi đổi code.

Ba khái niệm cần nắm là:

- **`code_verifier`:** chuỗi ngẫu nhiên do client tạo và giữ lại cho đến khi đổi authorization code.
- **`code_challenge`:** giá trị được tính từ verifier và gửi trong authorization request.
- **`S256`:** phương thức tạo challenge bằng SHA-256 rồi mã hóa Base64 URL-safe không padding.

Authorization Server lưu challenge cùng authorization code. Khi client gửi verifier đến token endpoint, máy chủ tính lại challenge và chỉ cấp token nếu giá trị khớp. Người chỉ chặn được authorization code mà không có verifier sẽ không thể hoàn tất việc đổi code.

## 1. PKCE giải quyết rủi ro nào?

Authorization code được gửi qua user agent trong phản hồi redirect. Trong một số môi trường, code có thể bị lộ qua ứng dụng khác đăng ký cùng URI scheme, cấu hình callback không an toàn, log, lịch sử trình duyệt hoặc một kênh chuyển hướng bị quan sát. Nếu code bị đánh cắp và không có biện pháp ràng buộc bổ sung, kẻ tấn công có thể đổi code tại token endpoint.

PKCE thêm một bằng chứng chỉ client khởi tạo giao dịch mới có thể cung cấp. Trước khi chuyển người dùng đến Authorization Server, client tạo một `code_verifier` ngẫu nhiên. Client không gửi verifier trực tiếp trong authorization request; thay vào đó, nó tính `code_challenge` và gửi challenge. Khi nhận code, client gửi verifier ở token request. Authorization Server kiểm tra quan hệ giữa hai giá trị.

```mermaid
sequenceDiagram
    participant C as Client
    participant B as Trình duyệt
    participant AS as Authorization Server
    C->>C: Tạo code_verifier ngẫu nhiên
    C->>C: Tính code_challenge = S256(verifier)
    C->>B: Mở authorization request + challenge
    B->>AS: response_type=code, challenge, method=S256
    AS->>AS: Lưu challenge gắn với authorization code
    AS-->>B: Redirect callback + authorization code
    B-->>C: Trả callback và code
    C->>AS: Token request + code + code_verifier
    AS->>AS: Tính lại challenge và so khớp
    AS-->>C: Cấp token nếu hợp lệ
```

Nếu một bên khác lấy được code nhưng không có verifier, phép kiểm tra thất bại. Kẻ tấn công không thể suy ra verifier từ challenge S256 trong điều kiện verifier được tạo đủ ngẫu nhiên và không bị lộ ở nơi khác.

PKCE được chuẩn hóa trong RFC 7636. OAuth 2.0 Security Best Current Practice (RFC 9700) yêu cầu Authorization Server hỗ trợ PKCE và hỗ trợ phương thức S256; client nên dùng S256. Đây là cơ chế quan trọng cho public client như ứng dụng di động và ứng dụng chạy trong trình duyệt, đồng thời cũng nên dùng cho confidential client để tăng khả năng chống chèn hoặc đánh cắp authorization code.

## 2. Tạo code verifier an toàn

`code_verifier` là giá trị gốc chứng minh client đang giữ bí mật của giao dịch. Nó phải được tạo bằng bộ sinh số ngẫu nhiên mật mã (CSPRNG), không dùng thời gian hiện tại, số tăng dần, UUID yếu, tên người dùng, mật khẩu hoặc dữ liệu có thể đoán.

RFC 7636 quy định verifier là chuỗi từ **43 đến 128 ký tự**, chỉ gồm các ký tự không cần percent-encoding theo nhóm unreserved của URI: chữ cái ASCII, chữ số, dấu gạch ngang (`-`), dấu chấm (`.`), dấu gạch dưới (`_`) và dấu ngã (`~`). Một cách tạo thường dùng là sinh 32 byte ngẫu nhiên rồi mã hóa Base64 URL-safe và bỏ dấu `=` padding. Kết quả có 43 ký tự và cung cấp 256 bit entropy từ nguồn ngẫu nhiên.

Pseudocode minh họa:

```text
random_bytes = CSPRNG(32 bytes)
code_verifier = BASE64URL_ENCODE_WITHOUT_PADDING(random_bytes)
```

Các yêu cầu quan trọng:

- Tạo verifier mới cho mỗi authorization request; không tái sử dụng giữa các lần đăng nhập hoặc người dùng.
- Không tạo verifier từ dữ liệu dễ đoán hoặc từ một bộ sinh ngẫu nhiên không an toàn.
- Giữ verifier ở phía client cho đến khi đổi code xong hoặc giao dịch hết hạn.
- Không gửi verifier trong URL, authorization request, log, telemetry hay thông báo lỗi.
- Gắn verifier với đúng giao dịch, đúng phiên trình duyệt và đúng callback; tránh lưu một giá trị toàn cục dùng chung cho nhiều tab.
- Xóa verifier sau khi đổi code thành công, giao dịch bị hủy hoặc hết hạn.

Client phải có khả năng lấy lại đúng verifier sau khi người dùng đi qua trang đăng nhập và quay về callback. Cách lưu tùy kiến trúc: backend có thể lưu trong phiên giao dịch phía máy chủ; ứng dụng native có thể giữ trong bộ nhớ hoặc kho lưu trữ an toàn phù hợp với vòng đời ứng dụng; SPA cần cân nhắc XSS và có thể dùng BFF để giữ verifier ở backend. Không có một nơi lưu trữ phù hợp cho mọi loại client, nhưng verifier luôn cần được bảo vệ như bí mật ngắn hạn.

## 3. Tính code challenge bằng S256

Với phương thức `S256`, client thực hiện đúng hai bước:

1. Băm chuỗi ASCII của `code_verifier` bằng SHA-256.
2. Mã hóa kết quả băm bằng Base64 URL-safe và bỏ dấu padding `=`.

Công thức:

\[
\text{code\_challenge} = \operatorname{BASE64URL\_NOPAD}(\operatorname{SHA256}(\operatorname{ASCII}(\text{code\_verifier})))
\]

Pseudocode:

```text
digest = SHA256(ASCII(code_verifier))
code_challenge = BASE64URL_ENCODE_WITHOUT_PADDING(digest)
```

Với SHA-256, digest có 32 byte; biểu diễn Base64URL không padding thường dài 43 ký tự. Phải dùng Base64 URL-safe (`-` và `_` thay cho `+` và `/`) và bỏ padding. Nếu client dùng Base64 thông thường, giữ padding hoặc băm một biểu diễn verifier khác với quy định, Authorization Server sẽ tính ra giá trị khác và từ chối token request.

Trong authorization request, client gửi hai tham số:

```text
code_challenge=<challenge đã tính>
code_challenge_method=S256
```

Tên phương thức `S256` phân biệt chữ hoa/chữ thường. Không gửi `code_verifier` ở bước này, vì mục tiêu là giữ bí mật giá trị gốc cho đến khi đổi code.

### Vì sao dùng S256 thay cho plain?

PKCE định nghĩa phương thức `plain`, trong đó challenge chính là verifier. Nếu authorization request bị quan sát, người quan sát có thể lấy luôn verifier và hoàn tất việc đổi code khi chặn được code. `S256` chỉ công bố giá trị băm, nên người quan sát không nhận được verifier trực tiếp.

Với verifier ngẫu nhiên có entropy cao, SHA-256 tạo ra challenge không thực tế để đảo ngược bằng cách thử đoán. S256 không phải mã hóa và không cần khóa bí mật; tính bảo vệ đến từ entropy của verifier và tính chất một chiều của hàm băm.

| Thuộc tính | `plain` | `S256` |
|---|---|---|
| Challenge | Chính là verifier. | SHA-256 của verifier, mã hóa Base64URL không padding. |
| Người quan sát authorization request | Có thể thấy verifier. | Chỉ thấy challenge. |
| Khả năng chống lộ challenge | Không bảo vệ verifier nếu request bị quan sát. | Không tiết lộ verifier khi verifier đủ ngẫu nhiên. |
| Khuyến nghị | Tránh dùng cho triển khai mới. | Phương thức nên dùng. |

Client nên yêu cầu `S256` và không tự động hạ xuống `plain` nếu máy chủ không hỗ trợ. Authorization Server nên từ chối yêu cầu PKCE dùng phương thức không được phép hoặc thiếu phương thức theo chính sách bảo mật. Việc âm thầm bỏ PKCE hoặc hạ cấp phương thức tạo ra nguy cơ downgrade.

## 4. Authorization Server kiểm tra PKCE như thế nào?

Khi nhận authorization request có PKCE, Authorization Server kiểm tra client, redirect URI, response type, scope và các tham số liên quan. Máy chủ ghi nhận `code_challenge` cùng `code_challenge_method` và ràng buộc chúng với authorization code vừa phát hành. Thông tin này phải gắn với đúng code, client và giao dịch; không thể lấy challenge của một giao dịch khác để xác minh.

Khi client gửi token request, Authorization Server:

1. Tìm authorization code và xác nhận code tồn tại, còn hiệu lực, chưa được sử dụng.
2. Kiểm tra client ID và redirect URI khớp với giao dịch đã phát hành code; confidential client còn phải xác thực theo phương thức đã đăng ký.
3. Lấy challenge và phương thức đã lưu cùng code.
4. Tính lại challenge từ `code_verifier` nhận được theo đúng phương thức đã lưu.
5. So sánh giá trị tính lại với challenge ban đầu bằng phép so sánh an toàn phù hợp.
6. Chỉ khi mọi kiểm tra đều đạt mới đánh dấu code đã sử dụng và cấp token.

Nếu verifier sai, thiếu verifier trong một giao dịch yêu cầu PKCE hoặc code đã bị dùng, Authorization Server từ chối yêu cầu. Authorization code phải dùng một lần; client không được thử đổi code nhiều lần như một cơ chế retry tùy ý. Nếu token request thất bại do lỗi tạm thời sau khi code có thể đã bị tiêu thụ, client thường phải khởi tạo một authorization flow mới theo chính sách của nhà cung cấp.

### PKCE gắn với authorization code, không gắn trực tiếp với người dùng

PKCE chứng minh bên đổi code nắm giữ verifier tương ứng với authorization request. Nó không chứng minh người dùng là ai, không xác nhận người dùng đã chấp thuận quyền nào và không tự chứng minh danh tính pháp lý của ứng dụng. Việc xác thực người dùng do Authorization Server thực hiện; OIDC ID token cung cấp kết quả xác thực cho client; client authentication là một cơ chế riêng khi áp dụng.

PKCE cũng không thay thế việc kiểm tra redirect URI chính xác, TLS, `state`, `nonce`, xác minh ID token hoặc bảo vệ phiên ứng dụng. Các cơ chế này xử lý những rủi ro khác nhau và cần phối hợp.

## 5. Phân biệt code_verifier, code_challenge, state và nonce

Các giá trị này thường xuất hiện trong cùng một luồng đăng nhập nhưng không cùng mục đích. Nhầm lẫn chúng có thể khiến ứng dụng tưởng rằng đã có PKCE trong khi vẫn thiếu kiểm soát CSRF hoặc phát lại ID token.

| Giá trị | Ai tạo? | Gửi ở đâu? | Bên kiểm tra | Mục đích chính |
|---|---|---|---|---|
| `code_verifier` | Client. | Token request khi đổi authorization code. | Authorization Server. | Chứng minh bên đổi code giữ bí mật gắn với authorization request. |
| `code_challenge` | Client tính từ verifier. | Authorization request. | Authorization Server lưu cùng authorization code. | Ràng buộc code với verifier mà không tiết lộ verifier. |
| `state` | Client. | Authorization request; giá trị được trả lại trong callback. | Client. | Liên kết callback với giao dịch đã khởi tạo và chống CSRF/response injection. |
| `nonce` | Client OIDC. | Authentication request; được phản ánh trong ID token. | Client OIDC. | Liên kết ID token với yêu cầu xác thực cụ thể và chống phát lại/tráo token. |

### State bảo vệ giao dịch redirect

Client tạo `state` ngẫu nhiên, khó đoán cho mỗi giao dịch và lưu giá trị đó gắn với phiên/trình duyệt đã bắt đầu đăng nhập. Khi Authorization Server redirect về callback, client so khớp chính xác state nhận được với state đã lưu. Nếu thiếu, sai hoặc đã dùng, client từ chối phản hồi.

State giúp client nhận biết callback có thuộc giao dịch mà chính nó khởi tạo hay không. Nó đặc biệt quan trọng với CSRF và response injection. State phải được tạo bằng CSPRNG, gắn với phiên phù hợp, dùng một lần và không chứa dữ liệu nhạy cảm có thể bị lộ. Nếu cần mang thông tin điều hướng, nên dùng một mã tham chiếu ngẫu nhiên đến dữ liệu lưu phía client/server thay vì nhét URL tùy ý vào state.

PKCE và state có phần bảo vệ giao dịch giao nhau trong một số mô hình tấn công, nhưng không nên bỏ state chỉ vì đã có PKCE trừ khi triển khai tuân theo một profile và hướng dẫn bảo mật cho phép cách ràng buộc tương đương. Với OIDC, vẫn cần kiểm tra nonce trong ID token nếu request đã gửi nonce.

### Nonce bảo vệ phản hồi xác thực OIDC

Trong OIDC, client có thể tạo nonce ngẫu nhiên và gửi trong authentication request. OP đưa nonce tương ứng vào ID token. Client xác minh chữ ký và các claim ID token, sau đó so khớp nonce với giá trị đã lưu cho đúng giao dịch. Token có nonce không khớp hoặc nonce thuộc giao dịch khác phải bị từ chối.

Nonce giúp chống phát lại hoặc tráo ID token giữa các yêu cầu đăng nhập. Nó không thay thế PKCE vì nonce không ràng buộc authorization code với verifier tại token endpoint. Ngược lại, PKCE không thay thế kiểm tra nonce vì PKCE không xác nhận ID token thuộc yêu cầu xác thực nào.

## 6. Luồng triển khai PKCE đầy đủ

Một client sử dụng Authorization Code Flow với PKCE và OIDC có thể thực hiện theo trình tự sau:

1. Tạo `state`, `nonce` (nếu dùng OIDC) và `code_verifier` bằng CSPRNG. Tạo một bộ giá trị riêng cho từng giao dịch.
2. Tính `code_challenge` bằng S256 và lưu verifier/state/nonce ở nơi gắn với đúng phiên và giao dịch.
3. Chuyển user agent đến authorization endpoint với `response_type=code`, `client_id`, redirect URI chính xác, scope, state, nonce (nếu OIDC), challenge và `code_challenge_method=S256`.
4. Authorization Server xác thực người dùng, áp dụng chính sách và consent, sau đó phát hành authorization code đã gắn với challenge.
5. Trình duyệt quay về callback. Client kiểm tra state trước khi xử lý code và từ chối callback không khớp.
6. Client gửi code, redirect URI và verifier đến token endpoint. Confidential client xác thực thêm theo phương thức đã đăng ký.
7. Authorization Server tính lại S256 challenge, kiểm tra code và các ràng buộc khác. Nếu hợp lệ, máy chủ cấp token.
8. Nếu có ID token, client xác minh chữ ký, issuer, audience, thời hạn và nonce theo OIDC trước khi tạo phiên đăng nhập.
9. Client xóa dữ liệu giao dịch tạm thời sau khi thành công hoặc thất bại; không ghi verifier, code hay token vào log.

Yêu cầu authorization minh họa:

```text
GET /authorize?response_type=code
  &client_id=mobile-work-app
  &redirect_uri=https%3A%2F%2Fapp.example.net%2Fcallback
  &scope=openid%20profile%20tasks.read
  &state=<state_ngau_nhien>
  &nonce=<nonce_ngau_nhien>
  &code_challenge=<challenge_S256>
  &code_challenge_method=S256
```

Token request minh họa:

```http
POST /token
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=mobile-work-app&
code=<authorization_code>&
redirect_uri=https%3A%2F%2Fapp.example.net%2Fcallback&
code_verifier=<verifier_goc>
```

Các ví dụ chỉ minh họa tham số. Giá trị thật cần được URL-encode đúng cách; confidential client còn phải xác thực theo phương thức đã đăng ký. Không đưa client secret vào ứng dụng native hoặc SPA như thể đó là bí mật có thể giữ kín.

## 7. Áp dụng cho web, mobile và dịch vụ

| Loại client | Cách sử dụng PKCE | Điểm cần chú ý |
|---|---|---|
| Web app có backend | Backend tạo và giữ verifier trong phiên giao dịch phía máy chủ; callback được backend xử lý. | Ràng buộc state/verifier với cookie phiên; bảo vệ cookie và chống CSRF; confidential client vẫn xác thực tại token endpoint. |
| SPA chạy trong trình duyệt | Dùng Authorization Code + PKCE S256 vì SPA là public client. | XSS có thể đọc dữ liệu phía client; giữ verifier ngắn hạn, giới hạn nơi lưu và cân nhắc BFF. |
| Ứng dụng mobile | Mở trình duyệt hệ thống, dùng Authorization Code + PKCE S256. | Không nhúng client secret; lưu verifier theo giao dịch và bảo vệ callback/deep link hoặc universal link. |
| Ứng dụng desktop public | Dùng PKCE S256 và callback phù hợp với nền tảng. | Không coi secret đóng gói trong ứng dụng là bí mật; kiểm tra callback và giao dịch đồng thời. |
| Dịch vụ backend confidential | Dùng PKCE cùng xác thực client khi có luồng authorization code tương tác với người dùng. | PKCE bổ sung ràng buộc code; không thay client authentication. |
| Service-to-service không có người dùng | Thường dùng Client Credentials hoặc workload identity; không có authorization code nên không có PKCE trong luồng này. | Bảo vệ thông tin xác thực workload, audience và scope; không áp dụng PKCE cho một grant không có code. |

PKCE đặc biệt hữu ích cho mobile vì ứng dụng có thể bị cài đặt khác trên cùng thiết bị và callback custom scheme có thể bị ứng dụng khác chiếm. Kể cả khi kẻ tấn công nhận được authorization code qua callback, họ vẫn thiếu verifier được giữ trong giao dịch của ứng dụng ban đầu.

Với web app có backend, verifier nên được lưu phía máy chủ và liên kết với phiên trình duyệt. Nếu ứng dụng có nhiều tab hoặc nhiều lần đăng nhập đồng thời, mỗi giao dịch phải có state và verifier riêng. Một biến toàn cục dùng chung có thể bị giao dịch mới ghi đè và làm callback của giao dịch cũ thất bại hoặc ghép nhầm code với verifier.

## 8. Những lỗi triển khai và cách phòng vệ

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Verifier dễ đoán hoặc tự tạo từ thời gian | Kẻ tấn công có thể đoán verifier và đổi code. | Dùng CSPRNG, tối thiểu 32 byte ngẫu nhiên, đáp ứng độ dài và tập ký tự RFC 7636. |
| Gửi verifier trong authorization request | Người quan sát request có thể lấy verifier cùng challenge. | Chỉ gửi challenge ở authorization request; gửi verifier tại token endpoint. |
| Dùng `plain` khi có thể dùng S256 | Verifier bị lộ trực tiếp qua challenge. | Dùng `code_challenge_method=S256`; không downgrade âm thầm. |
| Không ràng buộc challenge với authorization code | Challenge của giao dịch khác có thể bị dùng để xác minh sai code. | Lưu challenge/method gắn với đúng code, client và giao dịch. |
| Tái sử dụng verifier giữa nhiều lần đăng nhập | Một verifier bị lộ có thể ảnh hưởng nhiều giao dịch. | Tạo cặp verifier/challenge mới cho từng authorization request. |
| Lưu verifier trong log hoặc URL | Bí mật giao dịch có thể bị lấy từ hệ thống quan sát hoặc lịch sử. | Không log verifier; chỉ lưu tạm ở nơi phù hợp với loại client. |
| Không kiểm tra state | Callback có thể bị gắn vào phiên của người dùng khác. | Tạo state ngẫu nhiên, liên kết với phiên và xác minh trước khi xử lý code. |
| Không kiểm tra nonce trong OIDC | ID token có thể bị phát lại hoặc gắn với yêu cầu khác. | Lưu nonce theo giao dịch và so khớp sau khi xác minh ID token. |
| Callback không được kiểm soát | Code có thể bị chuyển đến ứng dụng hoặc endpoint không tin cậy. | Đăng ký redirect URI chính xác, dùng callback an toàn và TLS. |
| Coi PKCE thay thế client authentication | Confidential client có thể bỏ mất bằng chứng danh tính ứng dụng. | Dùng cả PKCE và phương thức client authentication đã đăng ký khi cần. |
| Dùng một state/verifier chung cho nhiều tab | Callback có thể ghép nhầm giao dịch hoặc bị từ chối. | Lưu giao dịch riêng, một lần dùng, gắn với phiên và callback. |
| Authorization Server cho phép bỏ qua PKCE khi request thiếu tham số | Kẻ tấn công có thể ép luồng chạy không có ràng buộc verifier. | Bắt buộc PKCE cho client yêu cầu/được đăng ký; từ chối request thiếu hoặc sai method theo chính sách. |

PKCE không bảo vệ được verifier nếu chính client bị xâm nhập. XSS có thể đọc dữ liệu trong môi trường JavaScript; malware trên thiết bị có thể quan sát bộ nhớ hoặc kho lưu trữ. Vì vậy, vẫn cần phòng vệ XSS, bảo vệ thiết bị, giới hạn vòng đời verifier, quản lý phiên và bảo vệ token sau khi cấp.

## 9. Kiểm tra và vận hành PKCE

Khi triển khai hoặc kiểm thử tích hợp, cần xác minh các điều kiện sau:

- Verifier được tạo ngẫu nhiên, mới cho mỗi giao dịch và có độ dài hợp lệ.
- Challenge được tính từ đúng chuỗi verifier bằng SHA-256, Base64URL không padding.
- Authorization request gửi đúng `code_challenge` và `code_challenge_method=S256`.
- Authorization Server lưu challenge/method và ràng buộc chúng với authorization code tương ứng.
- Token request dùng đúng verifier đã tạo ban đầu; verifier sai phải bị từ chối.
- Code hết hạn, code đã dùng hoặc code thuộc client/redirect URI khác phải bị từ chối.
- Callback phải kiểm tra state; OIDC client phải kiểm tra nonce nếu đã gửi nonce.
- Log và trace không chứa verifier, authorization code, access token, refresh token hoặc client secret.
- Lỗi PKCE không dẫn đến fallback tự động sang `plain` hoặc bỏ PKCE.

Nên kiểm thử cả trường hợp hợp lệ và không hợp lệ: verifier đúng, verifier sai một ký tự, verifier bị thiếu, challenge sai, method không hỗ trợ, code đã dùng, state không khớp, nonce không khớp và hai giao dịch đồng thời. Những kiểm tra này giúp phát hiện lỗi ghép nhầm giao dịch và cấu hình downgrade.

## 10. Ví dụ tổng hợp: ứng dụng mobile đăng nhập

Một nhân viên mở ứng dụng quản lý công việc trên điện thoại. Ứng dụng là public client nên không có client secret có thể giữ kín. Trước khi mở trình duyệt hệ thống, ứng dụng tạo verifier ngẫu nhiên mới, tính challenge bằng S256, tạo state và nonce, rồi lưu các giá trị theo một mã giao dịch tạm thời.

Ứng dụng chuyển trình duyệt đến OP với Authorization Code Flow. Người dùng xác thực và chấp thuận scope cần thiết. OP trả authorization code về callback đã đăng ký. Ứng dụng nhận callback, tìm giao dịch tương ứng và kiểm tra state. Nếu state không khớp, ứng dụng dừng giao dịch.

Nếu state hợp lệ, ứng dụng gửi authorization code cùng verifier đến token endpoint. OP tính lại challenge và so khớp với giá trị đã lưu khi cấp code. Verifier đúng thì OP cấp token; verifier sai thì từ chối. Ứng dụng xác minh ID token theo OIDC, bao gồm chữ ký, issuer, audience, thời hạn và nonce, rồi tạo phiên đăng nhập. Cuối cùng, ứng dụng xóa verifier/state/nonce tạm thời và bảo vệ token theo kho lưu trữ phù hợp.

Nếu một ứng dụng khác trên thiết bị chặn được authorization code, nó vẫn không có verifier của giao dịch gốc. Nếu kẻ tấn công cố gửi callback vào phiên khác, state không khớp. Nếu một ID token cũ bị phát lại, nonce không khớp với giao dịch hiện tại. Ba kiểm soát phối hợp để bảo vệ ba ranh giới khác nhau.

## 11. Nguyên tắc cần ghi nhớ

1. `code_verifier` là bí mật ngẫu nhiên của từng giao dịch; `code_challenge` là giá trị dẫn xuất được gửi trước.
2. Dùng CSPRNG để tạo verifier 43–128 ký tự; 32 byte ngẫu nhiên mã hóa Base64URL không padding là một lựa chọn phổ biến.
3. S256 được tính bằng SHA-256 trên ASCII verifier, sau đó Base64URL không padding.
4. Chỉ gửi verifier ở token request; không đưa verifier vào URL, log hoặc authorization request.
5. Authorization Server phải lưu challenge gắn với authorization code và xác minh lại trước khi cấp token.
6. Dùng PKCE S256 cho public client và cả confidential client khi có Authorization Code Flow; không âm thầm downgrade sang plain.
7. PKCE bảo vệ việc đổi authorization code; state liên kết callback với giao dịch để chống CSRF; nonce liên kết ID token với yêu cầu OIDC.
8. PKCE không thay thế TLS, redirect URI chính xác, client authentication, xác minh ID token hoặc phòng vệ XSS.
9. Tạo và lưu verifier/state/nonce riêng cho từng giao dịch; xóa dữ liệu tạm khi giao dịch kết thúc.

Khi triển khai Authorization Code Flow, hãy bảo đảm mỗi authorization code chỉ có thể đổi bằng verifier được tạo cùng giao dịch, callback chỉ được chấp nhận khi state hợp lệ và ID token chỉ được dùng sau khi nonce cùng các claim OIDC đã được xác minh. Đây là nền tảng để đăng nhập an toàn trên web, mobile và các ứng dụng có người dùng.
