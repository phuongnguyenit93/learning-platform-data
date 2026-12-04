# Implicit Grant trong hệ thống cũ và kế hoạch thay thế

Implicit Grant là một luồng OAuth 2.0 cũ, trong đó authorization server trả access token trực tiếp về ứng dụng qua redirect URI thay vì trả authorization code để ứng dụng đổi token tại token endpoint. Cách làm này từng được dùng cho ứng dụng chạy hoàn toàn trong trình duyệt, khi trình duyệt khó gọi token endpoint hoặc khi hệ thống chưa hỗ trợ Authorization Code với PKCE.

Ngày nay, việc đưa access token trực tiếp qua front-channel làm tăng nguy cơ token bị lộ và khó áp dụng các biện pháp bảo vệ hiện đại. OAuth 2.0 Security Best Current Practice (RFC 9700) quy định Implicit Grant (`response_type=token`) không được sử dụng. Với ứng dụng mới, lựa chọn thông thường là Authorization Code Flow kết hợp PKCE; với ứng dụng web cần giữ token ngoài trình duyệt, có thể cân nhắc mô hình Backend for Frontend (BFF). Bài học này giải thích cách nhận diện hệ thống cũ, đánh giá rủi ro và lập kế hoạch chuyển đổi an toàn.

## 1. Implicit Grant hoạt động như thế nào?

Trong Implicit Grant theo OAuth 2.0, client gửi authorization request với `response_type=token`. Sau khi người dùng xác thực và cấp quyền, authorization server chuyển trình duyệt về redirect URI và đặt access token trong URI fragment.

Luồng đơn giản:

```text
Browser / SPA                 Authorization Server
      |                                |
      |-- /authorize?response_type=token -->|
      |                                |
      |<----- trang đăng nhập ----------|
      |------ người dùng xác thực ------>|
      |<-- redirect_uri#access_token ---|
      |                                |
      |-- JavaScript đọc fragment       |
      |-- dùng access token gọi API     |
```

Ví dụ authorization request đã rút gọn:

```text
GET /authorize?
  response_type=token&
  client_id=legacy-spa&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
  scope=orders.read&
  state=RANDOM_STATE
```

Sau khi cấp quyền, trình duyệt có thể được chuyển đến URI dạng:

```text
https://app.example.com/callback#access_token=ACCESS_TOKEN_VALUE&token_type=Bearer&expires_in=3600&state=RANDOM_STATE
```

Ứng dụng phía trình duyệt đọc fragment để lấy token. Theo quy tắc URL/HTTP, phần fragment không được gửi trong HTTP request ban đầu đến web server. Tuy vậy, fragment vẫn hiện diện trong ngữ cảnh trình duyệt và có thể được JavaScript trên trang đọc. Mã bên thứ ba, script bị chèn, extension hoặc logic chuyển hướng xử lý URI thiếu an toàn có thể làm lộ token.

Điểm quan trọng của luồng này là access token được đưa thẳng về user-agent. Không có bước gửi authorization code cùng một bí mật riêng đến token endpoint để hoàn tất việc đổi token. Vì vậy, client không có cơ hội ràng buộc authorization code với một `code_verifier` như trong PKCE.

## 2. Vì sao Implicit Grant từng được dùng?

Khi OAuth 2.0 được chuẩn hóa, ứng dụng JavaScript chạy trong trình duyệt gặp một số giới hạn triển khai. Trình duyệt không thể giữ client secret an toàn; việc gọi token endpoint có thể vướng chính sách cross-origin; nhiều authorization server chưa hỗ trợ CORS hoặc PKCE theo cách các SPA hiện đại cần. Implicit Grant được thiết kế để trả token qua redirect mà không cần client secret hoặc yêu cầu token endpoint từ JavaScript.

Thiết kế đó giảm số bước và có thể dễ tích hợp với một số hệ thống cũ. Tuy nhiên, nó cũng đặt bearer token vào front-channel và tăng số thành phần có thể nhìn thấy token. Các trình duyệt, thư viện OAuth, authorization server và mô hình triển khai ngày nay đã hỗ trợ Authorization Code với PKCE tốt hơn, nên lợi ích đơn giản hóa của Implicit Grant không còn bù được rủi ro.

Implicit Grant không phải bằng chứng rằng toàn bộ hệ thống cũ đều bị xâm nhập. Rủi ro thực tế phụ thuộc vào cách token được trả về, mã JavaScript trên trang, thời gian sống token, scope, chính sách CSP, cách lưu token và khả năng bảo vệ phiên. Tuy nhiên, việc tiếp tục phát hành token qua front-channel tạo ra một bề mặt rủi ro có thể loại bỏ bằng luồng mới.

## 3. Các rủi ro bảo mật chính

### Access token đi qua front-channel

Access token dạng Bearer là credential: bên nào nắm giữ token có thể thử sử dụng nó. Trong Implicit Grant, token nằm trong fragment của URL callback. Fragment không được gửi trong HTTP request ban đầu, nhưng vẫn có thể bị đọc bởi script chạy trong trang, extension trình duyệt hoặc mã ứng dụng xử lý URL. Token cũng có thể bị lưu lại trong lịch sử trình duyệt hoặc xuất hiện trong dữ liệu chẩn đoán nếu ứng dụng ghi nguyên URL.

Nếu trang callback tải analytics, widget, script bên thứ ba hoặc mã không được kiểm soát, các thành phần đó có thể có quyền truy cập vào cùng ngữ cảnh JavaScript. Một lỗ hổng XSS cũng có thể đọc token trong fragment hoặc token mà ứng dụng đã đưa vào bộ nhớ. Vì vậy, việc fragment không được gửi đến server không đồng nghĩa token được bảo vệ khỏi mọi bên trên trình duyệt.

### Không có ràng buộc PKCE cho authorization code

Implicit Grant không trả authorization code để đổi tại token endpoint, nên không dùng PKCE theo cơ chế chuẩn. Nếu token bị lấy từ callback, kẻ tấn công có thể sử dụng nó trực tiếp cho đến khi hết hạn hoặc bị thu hồi, tùy theo audience, scope và các biện pháp bảo vệ khác.

Authorization Code với PKCE thay đổi điểm rủi ro: callback mang authorization code, còn token chỉ được phát hành sau khi client gửi `code_verifier` phù hợp. Kẻ chỉ lấy được code sẽ thiếu verifier để đổi token. PKCE không ngăn XSS chiếm quyền chạy trong chính ứng dụng, nhưng giảm đáng kể giá trị của authorization code bị chặn trên đường callback.

### Khó giới hạn vòng đời và thu hồi

Các triển khai Implicit Grant thường dựa vào access token có thời hạn ngắn và yêu cầu người dùng xác thực lại khi hết hạn. Việc không có refresh token trong phản hồi Implicit Grant chuẩn khiến ứng dụng có thể tìm cách kéo dài phiên bằng cách xin token mới qua trình duyệt. Một số hệ thống cũ dùng cơ chế riêng để duy trì đăng nhập, làm tăng độ phức tạp và khó kiểm soát vòng đời.

Access token vẫn cần được giới hạn theo audience và scope. Nếu token có quyền rộng, tồn tại lâu hoặc được nhiều API chấp nhận, việc token bị lộ có thể gây tác động lớn. Chuyển sang Authorization Code không tự động giải quyết mọi vấn đề về TTL, refresh, revocation hoặc quyền; các chính sách này cần được rà soát riêng.

### Dễ nhầm lẫn giữa xác thực và ủy quyền

Implicit Grant là một grant OAuth để lấy access token. Khi dùng OpenID Connect, các response type như `id_token` hoặc `id_token token` cũng có thể xuất hiện trong các luồng implicit của OIDC. ID Token dùng để cung cấp thông tin xác thực cho OIDC client; access token dùng để truy cập resource server. Không được dùng ID Token thay access token để gọi API.

## 4. Nhận diện Implicit Grant trong hệ thống đang chạy

Trước khi chuyển đổi, cần xác định ứng dụng nào thực sự dùng Implicit Grant và những thành phần phụ thuộc vào nó. Một số dấu hiệu có thể tìm trong cấu hình, mã nguồn và log đã được làm sạch:

- Authorization request có `response_type=token`.
- Ứng dụng đọc `access_token` từ `window.location.hash`, `location.hash` hoặc parser fragment callback.
- OIDC authorization request có response type như `id_token` hoặc `id_token token`.
- Ứng dụng xử lý callback bằng cách lấy token trực tiếp từ URL thay vì nhận `code`.
- Client registration tại authorization server bật implicit grant hoặc cho phép response type token.
- API gateway hoặc resource server nhận token được tạo từ các client cũ đó.

Không nên chỉ tìm chuỗi `token` trong mã nguồn rồi kết luận có Implicit Grant. Một ứng dụng có thể đọc fragment vì lý do khác, hoặc sử dụng Authorization Code Flow nhưng vẫn có callback parser cũ. Hãy xác nhận toàn bộ luồng: authorization request, redirect URI, cách xử lý callback, token endpoint và loại token thực tế.

Không ghi token thật vào báo cáo kiểm kê. Khi cần kiểm tra log, hãy lọc hoặc che giá trị credential và chỉ giữ thông tin cần thiết như client ID, response type, thời điểm, redirect URI đã chuẩn hóa và kết quả giao dịch.

## 5. Luồng thay thế: Authorization Code với PKCE

Với Authorization Code Flow, authorization server trả một authorization code qua redirect URI. Client gửi code đến token endpoint để đổi lấy access token và, trong OIDC, ID Token. PKCE bổ sung một ràng buộc giữa authorization request và token request.

Trước khi chuyển hướng trình duyệt, client tạo `code_verifier` ngẫu nhiên và tính `code_challenge` bằng phương thức `S256`:

```text
code_challenge = BASE64URL-NOPAD(SHA256(ASCII(code_verifier)))
```

Authorization request minh họa:

```text
GET /authorize?
  response_type=code&
  client_id=modern-spa&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
  scope=openid%20profile%20orders.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=CHALLENGE_VALUE&
  code_challenge_method=S256
```

Callback giờ chỉ mang code và state:

```text
https://app.example.com/callback?code=AUTHORIZATION_CODE&state=RANDOM_STATE
```

Client xác minh `state`, lấy verifier đã lưu cho đúng giao dịch rồi gửi token request:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=modern-spa&
code=AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
code_verifier=ORIGINAL_RANDOM_VERIFIER
```

Authorization server kiểm tra code chưa được dùng, đúng client và redirect URI, chưa hết hạn, cùng verifier khớp với challenge. Sau đó server mới trả token. Với public client như SPA hoặc ứng dụng native, PKCE phải được sử dụng; client secret nhúng trong JavaScript hoặc gói cài đặt không thể được xem là bí mật.

Trong OIDC, client còn phải xác minh ID Token: chữ ký, `iss`, `aud`, thời hạn và `nonce` nếu đã gửi. `state` liên kết callback với giao dịch; `nonce` liên kết ID Token với yêu cầu xác thực; PKCE bảo vệ việc đổi authorization code. Ba cơ chế này có vai trò bổ sung cho nhau.

## 6. Chọn mô hình phù hợp cho từng loại ứng dụng

Authorization Code với PKCE là lựa chọn hiện đại phổ biến, nhưng vị trí lưu token và cách quản lý phiên phụ thuộc loại ứng dụng:

| Loại ứng dụng | Mô hình thay thế thường dùng | Lưu ý chính |
|---|---|---|
| Single-page application (SPA) | Authorization Code + PKCE | Dùng thư viện OIDC/OAuth đáng tin cậy; giảm thời gian token tồn tại trong bộ nhớ và hạn chế script bên thứ ba |
| Web app có backend | Authorization Code tại backend | Backend là confidential client, xác thực tại token endpoint và quản lý token phía server |
| Backend for Frontend (BFF) | Browser giữ cookie phiên; BFF giữ access/refresh token | Cookie cần `HttpOnly`, `Secure`, `SameSite` phù hợp và có bảo vệ CSRF; BFF gọi API thay trình duyệt |
| Ứng dụng native iOS/Android | Authorization Code + PKCE qua external user-agent | Dùng redirect URI phù hợp nền tảng; không nhúng client secret; bảo vệ verifier và token trên thiết bị |
| Dịch vụ service-to-service | Client Credentials hoặc Token Exchange theo kiến trúc | Không dùng Implicit Grant; định danh workload và quyền API cần được giới hạn riêng |

Với SPA, Authorization Code + PKCE không khiến XSS biến mất. JavaScript chạy trong origin của ứng dụng có thể thao tác với token mà ứng dụng có quyền truy cập. BFF có thể giảm việc để access token xuất hiện trong trình duyệt bằng cách giữ token ở backend, nhưng cần thiết kế cookie, CSRF, session management và kiểm soát API cẩn thận.

Với native app, cần mở trình duyệt hệ thống hoặc external user-agent và nhận callback bằng redirect URI đã đăng ký. Không dùng embedded WebView để thu thập thông tin đăng nhập. Với web app có backend, backend có thể giữ token và dùng client authentication phù hợp; PKCE vẫn là lớp bảo vệ hữu ích.

## 7. Kế hoạch chuyển đổi hệ thống cũ

Chuyển đổi an toàn cần phối hợp client, authorization server và resource server. Một kế hoạch có thể chia thành các giai đoạn sau.

### Giai đoạn 1: Kiểm kê và phân loại

Lập danh sách các client có thể đang dùng Implicit Grant. Với từng client, ghi nhận:

- client ID, chủ sở hữu nghiệp vụ và môi trường triển khai;
- loại ứng dụng: SPA, web có backend, native app hay thiết bị khác;
- response type đang dùng, redirect URI, scope và audience;
- thư viện OAuth/OIDC, phiên bản và khả năng hỗ trợ Authorization Code + PKCE;
- API đang nhận token, TTL, cách lưu token và cơ chế logout/refresh hiện có;
- hệ thống tích hợp bên ngoài hoặc nhà cung cấp chưa hỗ trợ luồng mới.

Phân loại mức độ ưu tiên theo độ nhạy cảm của dữ liệu, quyền của token, số người dùng, thời gian sống token và khả năng quan sát hoạt động. Không giả định mọi client cùng một phiên bản hoặc có thể chuyển đổi trong cùng một lần phát hành.

### Giai đoạn 2: Chuẩn bị authorization server

Kiểm tra authorization server hỗ trợ Authorization Code, PKCE S256, redirect URI so khớp chặt và token endpoint phù hợp với loại client. Với public client, yêu cầu PKCE và không dựa vào client secret nhúng trong ứng dụng. Với confidential client, cấu hình phương thức xác thực client an toàn.

Thiết lập chính sách scope, audience, TTL, refresh token và revocation theo nhu cầu. Chỉ cấp refresh token cho client và trường hợp được phép; với public client, cân nhắc refresh token rotation hoặc sender-constrained refresh token theo khả năng của authorization server. Kiểm tra CORS nếu SPA cần gọi token endpoint từ browser, nhưng CORS không phải cơ chế xác thực hoặc thay thế PKCE.

### Giai đoạn 3: Nâng cấp từng client

Triển khai Authorization Code + PKCE S256, callback nhận code, lưu verifier gắn với giao dịch, kiểm tra state và đổi code tại token endpoint. Với OIDC, thêm nonce và xác minh ID Token đầy đủ. Dùng redirect URI cụ thể, đã đăng ký và không cho phép callback tùy ý.

Loại bỏ đoạn mã đọc `access_token` từ fragment sau khi luồng mới hoạt động. Xử lý an toàn trường hợp callback lỗi, người dùng hủy, code hết hạn, state sai, verifier không khớp và mạng gián đoạn. Không duy trì cả hai luồng lâu hơn thời gian cần thiết.

### Giai đoạn 4: Chạy thử có kiểm soát

Chọn một nhóm client hoặc một môi trường thử nghiệm có chủ sở hữu rõ ràng. Theo dõi tỷ lệ authorization thành công, lỗi token exchange, lỗi redirect URI, lỗi PKCE, thời gian hoàn tất đăng nhập và lỗi xác minh ID Token. Kiểm tra API vẫn nhận đúng audience/scope và phiên cục bộ được tạo/hủy đúng.

Trong giai đoạn chuyển tiếp, có thể duy trì ngoại lệ tạm thời cho client chưa sẵn sàng nếu rủi ro được chấp nhận và có người chịu trách nhiệm. Ngoại lệ cần giới hạn client, scope, thời gian và ngày kết thúc; không mở lại Implicit Grant cho client mới.

### Giai đoạn 5: Tắt Implicit Grant

Khi client đã chuyển đổi và có số liệu xác nhận, tắt `response_type=token` hoặc implicit grant tại authorization server cho các client đã hoàn tất. Tắt các response type OIDC implicit cũ nếu không còn cần. Thu hồi hoặc để hết hạn token cũ theo chính sách; nếu có khả năng token bị lộ, dùng cơ chế revocation phù hợp và rà soát phiên liên quan.

Tiếp tục giám sát các request còn dùng response type cũ. Nếu phát hiện client chưa chuyển đổi, định tuyến yêu cầu về chủ sở hữu đã xác định và xử lý theo ngoại lệ có thời hạn. Không giữ chế độ cũ vô thời hạn chỉ để tránh sửa một tích hợp không còn người chịu trách nhiệm.

## 8. Bảo vệ ứng dụng trong và sau chuyển đổi

Việc thay grant type cần đi cùng việc cải thiện bảo vệ trình duyệt và token:

- Dùng thư viện OAuth/OIDC được duy trì, tuân thủ Authorization Code + PKCE và xử lý callback theo chuẩn.
- Dùng CSP phù hợp, giảm script bên thứ ba, kiểm soát dependency và xử lý XSS vì mã chạy trong origin có thể tiếp cận dữ liệu phiên.
- Không ghi authorization code, access token, refresh token, ID Token hoặc verifier vào log, analytics, URL theo dõi hay thông báo lỗi.
- Dùng bộ nhớ phiên phù hợp với mô hình ứng dụng; tránh lưu token dài hạn trong nơi JavaScript không cần thiết có thể đọc.
- Kiểm tra issuer, audience, thời hạn và scope ở resource server; không coi việc đăng nhập thành công là quyền truy cập mọi API.
- Giới hạn thời hạn token, áp dụng refresh rotation hoặc sender constraint khi phù hợp, và xác định quy trình thu hồi khi logout hoặc phát hiện lộ credential.
- Bảo vệ callback và redirect URI khỏi open redirect, tham số trùng lặp và state không hợp lệ.

Với BFF, cookie phiên nên có `HttpOnly` để JavaScript không đọc trực tiếp, `Secure` để chỉ gửi qua HTTPS và `SameSite` phù hợp với luồng ứng dụng. Vì cookie được trình duyệt tự động gửi, BFF vẫn phải chống CSRF bằng chiến lược phù hợp như token CSRF, kiểm tra Origin/Referer theo chính sách và thiết kế phương thức HTTP an toàn.

## 9. Các lỗi chuyển đổi thường gặp

- **Chỉ đổi `response_type` từ `token` sang `code`:** nếu không thêm PKCE và xử lý token endpoint đúng, ứng dụng chưa triển khai đầy đủ luồng mới.
- **Tái sử dụng state hoặc verifier:** có thể làm lẫn giao dịch hoặc tạo điều kiện phát lại. Tạo giá trị ngẫu nhiên mới cho từng lần đăng nhập và chỉ dùng một lần.
- **Đưa client secret vào SPA:** mã frontend có thể được người dùng tải xuống. SPA là public client và phải dùng PKCE thay vì dựa vào secret nhúng.
- **Không xác minh ID Token:** token được giải mã không đồng nghĩa đã xác minh chữ ký hoặc issuer. Thực hiện đầy đủ kiểm tra OIDC.
- **Cho phép redirect URI wildcard:** có thể chuyển code đến endpoint do bên khác kiểm soát. Đăng ký và so khớp redirect URI chặt chẽ.
- **Cho rằng PKCE tự chống XSS:** script độc hại trong origin ứng dụng vẫn có thể thao tác với phiên và token sau khi đăng nhập. Cần CSP, giảm script và xử lý XSS.
- **Tắt Implicit Grant trước khi client sẵn sàng:** có thể gây gián đoạn đăng nhập. Kiểm kê, thử nghiệm và chuyển đổi theo từng nhóm có kiểm soát.
- **Giữ ngoại lệ không có thời hạn:** hệ thống tiếp tục duy trì bề mặt rủi ro và chi phí vận hành. Gắn chủ sở hữu và ngày kết thúc cho từng ngoại lệ.
- **Không rà soát token đã phát hành:** token cũ có thể tiếp tục hoạt động đến khi hết hạn hoặc bị thu hồi. Đánh giá TTL, scope và nhu cầu revocation khi cutover.

## 10. Checklist hoàn tất migration

- [ ] Đã xác định tất cả client dùng `response_type=token` hoặc OIDC implicit response type.
- [ ] Đã phân loại ứng dụng, chủ sở hữu, API đích, scope và redirect URI.
- [ ] Authorization server hỗ trợ Authorization Code + PKCE S256 và so khớp redirect URI chặt chẽ.
- [ ] Public client không phụ thuộc client secret nhúng trong ứng dụng.
- [ ] Client tạo verifier và challenge mới cho mỗi giao dịch, kiểm tra state và đổi code tại token endpoint.
- [ ] OIDC client xác minh chữ ký, issuer, audience, thời hạn và nonce của ID Token.
- [ ] Resource server kiểm tra issuer, audience, scope và thời hạn của access token.
- [ ] Cách lưu token, refresh token, logout và revocation đã được rà soát theo từng loại ứng dụng.
- [ ] BFF (nếu dùng) có cookie an toàn và biện pháp chống CSRF.
- [ ] Đã kiểm thử callback sai state, code bị dùng lại, verifier sai, redirect URI không khớp và lỗi mạng.
- [ ] Đã có số liệu vận hành chứng minh client chuyển đổi thành công.
- [ ] Implicit Grant và các response type cũ đã được tắt sau khi hoàn tất cutover; ngoại lệ còn lại có chủ sở hữu và thời hạn.

Implicit Grant từng giúp ứng dụng trình duyệt lấy access token qua một luồng ngắn, nhưng việc đưa token trực tiếp về user-agent khiến credential dễ tiếp cận hơn với mã chạy trong trình duyệt. Authorization Code với PKCE chuyển token exchange về token endpoint và ràng buộc code với verifier. Một kế hoạch migration có kiểm kê, nâng cấp từng client, chạy thử và tắt response type cũ giúp giảm rủi ro mà vẫn duy trì được hoạt động của các ứng dụng đang phục vụ người dùng.
