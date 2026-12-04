# JWT-Secured Authorization Request và request object

JWT-Secured Authorization Request (JAR), được chuẩn hóa trong RFC 9101, cho phép client đóng gói các tham số authorization request OAuth 2.0/OIDC vào một Request Object dưới dạng JWT đã ký. Thay vì để toàn bộ tham số quan trọng nằm rời rạc trong URL trình duyệt, client có thể gửi JWT bằng tham số `request` hoặc tham chiếu đến JWT bằng `request_uri`. Authorization server (AS) xác minh nguồn phát hành, chữ ký, thời hạn và các tham số trước khi xử lý yêu cầu.

JAR giúp bảo vệ tính toàn vẹn và nguồn gốc của authorization request, đặc biệt với các tham số ảnh hưởng đến luồng đăng nhập như `redirect_uri`, `scope`, `response_type`, `state`, `nonce`, `code_challenge` và `claims`. Tuy nhiên, JAR không tự thay thế PKCE, state, nonce, client authentication hay consent. JWT chỉ có tính bí mật khi được mã hóa; ký JWT không che nội dung khỏi người quan sát URL hoặc request.

## 1. Vấn đề của authorization request thông thường

Trong Authorization Code Flow, trình duyệt thường được điều hướng đến authorization endpoint với các tham số như:

```text
response_type=code
client_id=web-client
redirect_uri=https://app.example.com/callback
scope=openid profile orders.read
state=RANDOM_STATE
nonce=RANDOM_NONCE
code_challenge=PKCE_CHALLENGE
code_challenge_method=S256
```

Các tham số này thường được truyền qua query string hoặc form. Chúng có thể xuất hiện trong lịch sử trình duyệt, log proxy, hệ thống giám sát, ảnh chụp màn hình hoặc các thành phần trung gian. URL dài cũng gây khó khăn khi request có nhiều claim, resource hoặc chính sách xác thực.

Nếu tham số authorization bị sửa, bị trộn từ nhiều nguồn hoặc bị diễn giải không nhất quán, client có thể gặp các rủi ro như redirect sai, xin scope ngoài dự kiến, bỏ qua ràng buộc PKCE hoặc áp dụng mức xác thực không đúng. JAR gom các tham số vào một Request Object có chữ ký để AS kiểm tra nội dung như một đơn vị thống nhất.

## 2. Request Object là gì?

Request Object là một JWT chứa các tham số của authorization request. Nó được tạo bởi client và được AS xử lý theo quy tắc JAR. Request Object thường chứa các tham số OAuth/OIDC sau:

| Tham số | Ý nghĩa |
|---|---|
| `response_type` | Loại phản hồi được yêu cầu, ví dụ `code`. |
| `client_id` | Định danh client trong authorization request; AS đối chiếu với client đã đăng ký. |
| `redirect_uri` | URI nhận authorization response; phải phù hợp đăng ký client. |
| `scope` | Phạm vi quyền được yêu cầu, ví dụ `openid profile orders.read`. |
| `state` | Giá trị client dùng để liên kết callback với giao dịch đã khởi tạo. |
| `nonce` | Giá trị OIDC liên kết ID token với Authentication Request. |
| `code_challenge`, `code_challenge_method` | Thông tin PKCE ràng buộc authorization code với giao dịch ban đầu. |
| `prompt`, `max_age` | Yêu cầu cách tương tác hoặc độ mới của xác thực. |
| `claims` | Yêu cầu các claim cụ thể trong ID token hoặc UserInfo. |
| `resource` | Resource/audience được yêu cầu nếu AS hỗ trợ Resource Indicators. |

Request Object không phải access token, ID token hoặc client assertion. Nó chỉ mô tả authorization request. AS không được cấp token chỉ vì nhận được một JWT có chữ ký hợp lệ; AS vẫn phải kiểm tra client, redirect URI, consent, scope, policy và toàn bộ điều kiện của authorization flow.

Ví dụ payload rút gọn:

```json
{
  "iss": "web-client",
  "aud": "https://id.example.com",
  "iat": 1796396400,
  "exp": 1796396700,
  "jti": "req-unique-7b31",
  "response_type": "code",
  "client_id": "web-client",
  "redirect_uri": "https://app.example.com/callback",
  "scope": "openid profile orders.read",
  "state": "RANDOM_STATE",
  "nonce": "RANDOM_NONCE",
  "code_challenge": "PKCE_CHALLENGE",
  "code_challenge_method": "S256"
}
```

Các giá trị chỉ mang tính minh họa. Trong JAR, `iss` phải xác định client đã tạo Request Object và được đối chiếu với `client_id`; `aud` phải xác định AS nhận request theo hợp đồng. AS cần kiểm tra thời hạn và các claim JWT cần thiết theo RFC 9101/profile áp dụng. `jti` có thể hỗ trợ phát hiện việc sử dụng lại request object khi chính sách triển khai yêu cầu.

## 3. Ký Request Object và xác minh chữ ký

JAR sử dụng JWT ký bằng JWS để AS có thể xác minh nội dung request không bị thay đổi và được tạo bởi client sở hữu khóa tương ứng. Client đăng ký khóa công khai hoặc phương thức xác minh với AS; private key được bảo vệ ở phía client.

Quy trình tổng quát:

1. Client xây dựng các tham số authorization request cần thiết.
2. Client tạo JWT Request Object, đặt issuer và audience theo hợp đồng JAR.
3. Client ký JWT bằng khóa và thuật toán đã đăng ký.
4. Client gửi Request Object bằng `request` hoặc tham chiếu qua `request_uri`.
5. AS xác định client từ cấu hình tin cậy, lấy khóa xác minh tương ứng và kiểm tra chữ ký.
6. AS kiểm tra issuer, audience, thời gian, thuật toán, client registration và các tham số request.
7. AS tiếp tục quy trình authorization thông thường: xác thực người dùng nếu cần, consent, policy và phát hành authorization response.

AS cần áp dụng allowlist thuật toán và kiểm tra loại khóa tương thích. Không chấp nhận `alg=none`, không dùng thuật toán do token chưa xác minh tự do lựa chọn và không lấy khóa từ URL tùy ý trong JOSE header. `kid` chỉ là gợi ý chọn khóa trong tập khóa đã đăng ký/tin cậy.

### JAR không tự xác thực confidential client trong mọi trường hợp

Chữ ký Request Object chứng minh khả năng tạo chữ ký bằng khóa tương ứng. Mức độ tin cậy phụ thuộc cách client registration và quản lý khóa. Với public client chạy trên thiết bị người dùng, private key được nhúng trong ứng dụng có thể bị trích xuất; không được coi chữ ký từ khóa nhúng đó là bằng chứng rằng client có thể giữ bí mật như confidential client.

JAR cũng không thay thế phương thức client authentication tại token endpoint. Khi đổi authorization code, confidential client vẫn phải xác thực theo phương thức đã đăng ký; public client vẫn dùng mô hình public client và PKCE.

## 4. Gửi Request Object bằng tham số `request`

Với cách truyền by value, client đặt toàn bộ JWT đã ký trong tham số `request` tại authorization endpoint. Request URL có thể chứa `client_id` cùng `request`:

```text
GET /authorize?
  client_id=web-client&
  request=SIGNED_REQUEST_OBJECT_JWT
```

Ví dụ HTTP rút gọn:

```http
GET /authorize?client_id=web-client&request=eyJhbGciOiJSUzI1NiJ9... HTTP/1.1
Host: id.example.com
```

AS xác minh Request Object rồi lấy các authorization parameter từ nội dung JWT. Nếu một tham số xuất hiện cả bên ngoài và bên trong Request Object, AS phải áp dụng quy tắc ưu tiên của JAR thay vì tùy tiện ghép hai giá trị; các tham số được bảo vệ trong Request Object là nguồn dữ liệu có tính toàn vẹn. Client không nên gửi các giá trị mâu thuẫn hoặc dựa vào cách xử lý khác nhau giữa các provider.

By value đơn giản và không cần AS tải request từ máy chủ client, nhưng JWT vẫn nằm trong front channel. Nếu Request Object không được mã hóa, payload có thể đọc được bởi thành phần quan sát URL. URL cũng có thể quá dài khi request chứa nhiều claim hoặc dữ liệu.

## 5. Gửi Request Object bằng `request_uri`

Với cách truyền by reference, client lưu Request Object tại một URI và gửi tham số `request_uri` trỏ đến tài nguyên đó:

```text
GET /authorize?
  client_id=web-client&
  request_uri=https%3A%2F%2Fapp.example.com%2Frequests%2Fobj-7b31.jwt
```

AS truy xuất URI, nhận JWT và xác minh giống như trường hợp by value. Cách này giảm kích thước authorization URL, nhưng tạo thêm một bước truy xuất mạng từ AS đến URI do client cung cấp hoặc đăng ký.

Client phải bảo đảm Request Object sẵn sàng tại URI trong thời gian cần thiết và không thay nội dung sau khi tạo giao dịch. URI nên có thời hạn ngắn, không chứa secret hoặc token nhạy cảm trong path/query và không được tái sử dụng ngoài phạm vi chính sách. AS cần giới hạn kích thước response, timeout, số redirect và các điều kiện truy xuất.

### Rủi ro SSRF khi AS truy xuất `request_uri`

Nếu AS tải một URI tùy ý do request bên ngoài cung cấp, kẻ tấn công có thể tìm cách khiến AS truy cập tài nguyên nội bộ hoặc endpoint metadata nhạy cảm. Đây là dạng Server-Side Request Forgery (SSRF).

Biện pháp phòng vệ:

- Chỉ chấp nhận `request_uri` thuộc URI hoặc mẫu URI đã đăng ký cho client, theo chính sách của AS.
- Yêu cầu HTTPS và xác minh TLS; không cho phép scheme như `file:`, `ftp:` hoặc scheme nội bộ không được phê duyệt.
- Chặn địa chỉ loopback, link-local, private network và endpoint metadata cloud nếu không nằm trong allowlist có chủ đích.
- Kiểm tra DNS resolution và chống DNS rebinding; không chỉ kiểm tra chuỗi hostname ban đầu.
- Giới hạn redirect, hoặc từ chối redirect; nếu cho phép thì xác minh từng đích đến theo cùng policy.
- Đặt timeout, giới hạn kích thước nội dung và giới hạn số lần truy xuất.
- Không gửi cookie, Authorization header hoặc credential nội bộ của AS đến host bên ngoài.
- Không ghi URL có mã giao dịch hoặc dữ liệu nhạy cảm vào log công khai.

AS không được xem `request_uri` là nguồn tin cậy chỉ vì URL trông giống domain của client. Việc xác minh chữ ký Request Object vẫn bắt buộc sau khi tải được nội dung.

## 6. JAR và Pushed Authorization Requests (PAR)

JAR và PAR đều giúp bảo vệ authorization request, nhưng giải quyết các phần khác nhau:

- **JAR (RFC 9101):** đóng gói tham số authorization trong JWT Request Object đã ký, có thể mã hóa, và gửi bằng `request` hoặc `request_uri`.
- **PAR (RFC 9126):** client gửi authorization request trực tiếp đến PAR endpoint của AS qua back channel; AS trả về một `request_uri` ngắn hạn để trình duyệt dùng ở authorization endpoint.

Trong PAR, request được chuyển đến AS trước khi browser redirect. AS lưu request và trả một URI tham chiếu do chính AS phát hành. Trình duyệt sau đó chỉ cần mang `client_id` và `request_uri` đến authorization endpoint. Điều này giảm việc lộ tham số qua URL, giảm rủi ro sửa đổi front-channel và tránh URL quá dài.

JAR và PAR có thể kết hợp: client gửi Request Object đã ký trong PAR request; AS xác minh và lưu request; sau đó AS trả PAR `request_uri`. Không nên nhầm `request_uri` của JAR by reference với `request_uri` do PAR endpoint phát hành:

| Đặc điểm | JAR `request_uri` | PAR `request_uri` |
|---|---|---|
| Nguồn URI | Client cung cấp/đăng ký URI chứa Request Object. | Authorization server trả về sau khi nhận PAR request. |
| Ai truy xuất nội dung? | AS truy xuất Request Object tại URI của client. | AS đã nhận request qua back channel; browser gửi URI tham chiếu lại AS. |
| Rủi ro chính | SSRF và truy xuất URI bên ngoài nếu AS không giới hạn. | Bảo vệ endpoint PAR, xác thực client, thời hạn và tính một lần của URI tham chiếu. |
| Quan hệ với JWT | Nội dung tại URI là Request Object JWT. | Request được lưu tại AS; có thể chứa JAR nhưng không bắt buộc chỉ vì dùng PAR. |

PAR không tự thay thế PKCE, state hoặc nonce. Client vẫn phải ràng buộc authorization code, callback và ID token theo đúng flow.

## 7. Ký và mã hóa Request Object

Ký JWS bảo vệ tính toàn vẹn và nguồn gốc theo khóa đã đăng ký; nó không che nội dung payload. Nếu request chứa dữ liệu cần bảo mật khỏi front channel hoặc bên quan sát, hệ thống có thể dùng JWE để mã hóa Request Object cho AS.

| Cơ chế | Bảo vệ | Không bảo vệ |
|---|---|---|
| JWS signature | Phát hiện thay đổi và xác minh chữ ký bằng khóa tin cậy. | Không che payload; người có JWT vẫn có thể đọc nội dung nếu chỉ ký. |
| JWE encryption | Che nội dung với bên không có khóa giải mã. | Không tự chứng minh ai đã tạo nội dung nếu không có chữ ký xác thực phù hợp. |
| JWS kết hợp JWE | Có thể bảo vệ cả nguồn gốc và tính bí mật theo thứ tự JOSE phù hợp. | Không thay thế xác minh client, redirect URI, PKCE hoặc consent. |

Khi vừa ký vừa mã hóa, áp dụng thứ tự và profile JOSE đã thống nhất: thông thường ký nội dung trước rồi mã hóa kết quả cho AS. AS giải mã, sau đó xác minh chữ ký của client. Thuật toán ký/mã hóa phải nằm trong allowlist; khóa mã hóa của AS và khóa ký của client có vòng đời riêng.

Không đưa mật khẩu, access token, refresh token hoặc dữ liệu không cần thiết vào Request Object. Dù đã mã hóa, vẫn nên tối thiểu hóa dữ liệu và bảo vệ log, bản sao lưu, endpoint và khóa.

## 8. Các tham số cần được bảo vệ và kiểm tra

JAR đặc biệt hữu ích để bảo vệ các tham số ảnh hưởng đến bảo mật và trải nghiệm authorization:

| Tham số | Kiểm tra tại AS/RP | Rủi ro nếu bị thay đổi hoặc xử lý sai |
|---|---|---|
| `redirect_uri` | So khớp với URI đăng ký cho client; không dùng wildcard tùy tiện. | Authorization response bị gửi đến endpoint của kẻ tấn công. |
| `scope` | Kiểm tra client được phép yêu cầu và áp dụng consent/policy. | Xin quyền vượt nhu cầu hoặc vượt chính sách. |
| `response_type` | Chỉ chấp nhận flow đã đăng ký/hỗ trợ. | Hạ cấp hoặc chuyển sang flow không mong muốn. |
| `state` | Giá trị ngẫu nhiên, gắn giao dịch và kiểm tra ở callback. | CSRF hoặc callback không gắn với yêu cầu ban đầu. |
| `nonce` | Kiểm tra trong ID token khi OIDC flow yêu cầu. | Replay hoặc ghép ID token vào phiên sai. |
| `code_challenge` | Dùng PKCE `S256`, verifier được giữ ở client. | Authorization code bị đánh cắp và đổi ở client khác. |
| `prompt`, `max_age` | Áp dụng đúng policy tương tác và độ mới xác thực. | Bỏ qua yêu cầu xác thực lại hoặc tương tác. |
| `claims` | Chỉ yêu cầu claim cần thiết và kiểm tra khả năng provider. | Thu thập quá nhiều dữ liệu hoặc tạo kỳ vọng claim không được cấp. |
| `resource` | Kiểm tra resource/audience được phép. | Token được cấp cho resource ngoài dự kiến. |

AS phải kiểm tra `client_id` trong authorization request và ràng buộc với `iss` của Request Object theo JAR. `aud` phải hướng đến AS nhận request. Các claim thời gian như `exp` và `iat` cần được kiểm tra theo profile và policy; Request Object nên có thời hạn ngắn để giảm nguy cơ replay.

## 9. JAR không thay thế các biện pháp bảo vệ khác

JAR bảo vệ nội dung authorization request, nhưng mỗi cơ chế khác giải quyết một rủi ro riêng:

| Cơ chế | Mục đích | Quan hệ với JAR |
|---|---|---|
| PKCE | Ràng buộc authorization code với client instance đã tạo verifier. | Vẫn cần cho public client và nên dùng trong Authorization Code Flow. |
| `state` | Liên kết callback với giao dịch do RP khởi tạo và chống CSRF. | Vẫn phải tạo, lưu và kiểm tra. |
| OIDC `nonce` | Ràng buộc ID token với Authentication Request. | Vẫn phải kiểm tra trong ID token khi được sử dụng. |
| Client authentication | Xác định confidential client tại endpoint cần xác thực. | JAR signature không tự thay thế authentication tại token endpoint. |
| Consent và authorization policy | Quyết định người dùng/client có được cấp quyền không. | Request Object chỉ mang yêu cầu; AS vẫn quyết định cấp hay từ chối. |
| Redirect URI validation | Giới hạn nơi authorization response được gửi đến. | Dù URI nằm trong JWT đã ký, AS vẫn phải so khớp đăng ký. |
| PAR | Đưa request đến AS qua back channel và trả URI tham chiếu ngắn hạn. | Có thể kết hợp với JAR để tăng bảo vệ front-channel. |

Nếu client ký một Request Object có `redirect_uri` sai hoặc scope quá rộng, chữ ký hợp lệ không làm yêu cầu đó trở nên hợp lệ. AS vẫn phải kiểm tra đăng ký client, consent, policy và resource. Tương tự, JAR không ngăn kẻ tấn công đánh cắp authorization code nếu client bỏ qua PKCE.

## 10. Lỗi thường gặp và checklist triển khai

Các lỗi thường gặp:

- Coi Request Object là access token hoặc ID token.
- Nghĩ rằng Base64URL hoặc JWS signature làm payload bí mật.
- Tin `iss`, `aud`, `kid` hoặc `alg` mà không đối chiếu client registration và issuer metadata.
- Không kiểm tra chữ ký, thời hạn hoặc audience của Request Object.
- Chấp nhận `request_uri` tùy ý và tạo SSRF từ AS đến mạng nội bộ.
- Không giới hạn redirect, timeout hoặc kích thước khi AS tải request object.
- Cho phép tham số ngoài JWT ghi đè hoặc xung đột với tham số đã được bảo vệ trong Request Object.
- Nhầm JAR `request_uri` do client cung cấp với PAR `request_uri` do AS phát hành.
- Cho rằng JAR thay thế PKCE, state, nonce, client authentication hoặc consent.
- Nhúng private key dùng chung vào public client rồi coi client là confidential.

Checklist trước khi triển khai:

1. Request Object được ký bằng khóa đã đăng ký; AS chỉ chấp nhận thuật toán trong allowlist.
2. AS kiểm tra `iss` khớp client ID, `aud` hướng đến AS, thời hạn và các claim theo JAR/profile.
3. `client_id` bên ngoài và thông tin client trong Request Object được ràng buộc; không cho phép trộn yêu cầu từ client khác.
4. Các tham số quan trọng như `redirect_uri`, `scope`, `state`, `nonce` và PKCE được bảo vệ trong Request Object và được kiểm tra theo policy.
5. Nếu truyền bằng `request`, URL length, logging và tính bí mật payload được đánh giá.
6. Nếu truyền bằng `request_uri`, URI được đăng ký/allowlist, HTTPS, chống SSRF, DNS rebinding và redirect abuse.
7. Request Object có thời hạn ngắn và chính sách chống replay phù hợp; không tái sử dụng request ngoài giao dịch dự kiến.
8. Nếu cần bí mật, dùng JWE theo profile; không nhầm ký với mã hóa.
9. PAR và JAR được phân biệt đúng; nếu kết hợp, xác minh cả request push và URI tham chiếu ngắn hạn.
10. Authorization Code Flow vẫn dùng PKCE `S256`; callback vẫn kiểm tra `state`; OIDC client vẫn kiểm tra `nonce`.
11. AS tiếp tục kiểm tra consent, scope, redirect URI, resource và policy trước khi cấp code/token.
12. Có kiểm thử chữ ký sai, issuer/audience sai, token hết hạn, `request_uri` nội bộ, redirect, replay và tham số xung đột.

JAR biến authorization request thành một đối tượng JWT có thể xác minh, giúp AS nhận biết chính xác client nào tạo yêu cầu và nội dung nào đã được ký. Truyền bằng `request` tránh bước tải từ client; truyền bằng `request_uri` giảm URL nhưng yêu cầu kiểm soát truy xuất nghiêm ngặt. PAR có thể bổ sung bằng cách chuyển request qua back channel. Khi JAR được triển khai cùng PKCE, state, nonce, redirect URI validation và consent, nó tăng tính toàn vẹn của authorization flow mà không làm mất các lớp bảo vệ cần thiết khác.
