# PKCE và giữ trạng thái giao dịch trên thiết bị

Ứng dụng di động thường là **public client**: mã ứng dụng được phân phối đến thiết bị người dùng nên không thể giữ một client secret dùng chung như bí mật. Trong Authorization Code Flow, ứng dụng mở trình duyệt hệ thống để người dùng xác thực tại authorization server, sau đó nhận authorization code qua redirect URI. Nếu một ứng dụng khác chặn được code, nó vẫn không thể đổi code thành token nếu không có PKCE verifier gắn với giao dịch ban đầu.

**PKCE (Proof Key for Code Exchange)** ràng buộc authorization code với một bí mật ngẫu nhiên do ứng dụng tạo trước khi chuyển người dùng sang trình duyệt. Ứng dụng giữ code verifier, gửi code challenge trong authorization request, rồi gửi verifier khi đổi code tại token endpoint. Authorization server chỉ chấp nhận code nếu verifier khớp challenge đã ghi nhận. Trên thiết bị, ứng dụng còn phải giữ trạng thái giao dịch như state, verifier, nonce, issuer và redirect URI một cách an toàn để xử lý callback chính xác, kể cả khi hệ điều hành tạm dừng hoặc khởi động lại tiến trình ứng dụng.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này áp dụng cho ứng dụng mobile nói chung. OAuth 2.0 đảm nhiệm ủy quyền; OIDC bổ sung xác thực danh tính. Nội dung tập trung vào Authorization Code Flow với PKCE, quản lý transaction state và bảo vệ callback trên thiết bị, không phụ thuộc Java, Spring hay Spring Security.

## Vì sao ứng dụng mobile cần PKCE?

Ứng dụng mobile được cài trên thiết bị do người dùng kiểm soát. Kẻ tấn công có thể phân tích package, quan sát tiến trình hoặc cài một ứng dụng khác có khả năng đăng ký cùng custom URI scheme. Vì vậy, một secret được nhúng trong binary không thể được xem là bí mật của client. Nếu ứng dụng dùng client secret chung để đổi authorization code, secret đó có thể bị trích xuất và dùng để mạo danh client.

PKCE giải quyết rủi ro code interception bằng cách tạo một bí mật riêng cho từng authorization transaction. Ứng dụng không gửi verifier qua trình duyệt và không đưa verifier vào redirect URI. Chỉ ứng dụng giữ verifier mới có thể hoàn tất việc đổi code.

Một giao dịch PKCE có ba thành phần:

- **Code verifier:** chuỗi ngẫu nhiên, bí mật tạm thời do ứng dụng tạo và giữ.
- **Code challenge:** giá trị dẫn xuất từ verifier, được gửi trong authorization request.
- **Code challenge method:** cách tạo challenge; ứng dụng hiện đại nên dùng `S256`.

Khi authorization server nhận authorization request, nó lưu challenge gắn với authorization code được phát hành. Khi client gửi code đến token endpoint, nó phải gửi verifier. Server tính lại challenge từ verifier và so sánh với giá trị đã lưu. Nếu không khớp, token request bị từ chối.

PKCE không thay thế xác thực người dùng, client registration, kiểm tra redirect URI, state hoặc nonce. Nó bảo vệ việc đổi authorization code. Các kiểm soát còn lại xử lý những rủi ro khác trong cùng giao dịch.

## Authorization Code Flow với PKCE

Luồng tổng quát trên thiết bị:

1. Người dùng chọn đăng nhập trong ứng dụng mobile.
2. Ứng dụng tạo transaction ID/state, code verifier và code challenge; nếu dùng OIDC, tạo thêm nonce.
3. Ứng dụng lưu transaction tạm thời trên thiết bị.
4. Ứng dụng mở authorization endpoint bằng trình duyệt hệ thống, gửi `response_type=code`, `client_id`, `redirect_uri`, `scope`, `state`, `code_challenge` và `code_challenge_method=S256`.
5. Người dùng xác thực và chấp thuận tại authorization server/OpenID Provider.
6. Authorization server chuyển trình duyệt về redirect URI đã đăng ký, kèm authorization code và state.
7. Ứng dụng nhận callback, tìm transaction theo state, xác minh state và tiêu thụ transaction một lần.
8. Ứng dụng gửi authorization code, redirect URI, client ID và code verifier đến token endpoint.
9. Authorization server kiểm tra code, client, redirect URI, thời hạn, trạng thái dùng một lần và PKCE verifier.
10. Nếu hợp lệ, server phát hành token response. Với OIDC, ứng dụng xác minh ID token theo issuer, chữ ký, audience, thời hạn và nonce.
11. Ứng dụng xóa transaction tạm thời và lưu token theo chính sách bảo vệ credential của nền tảng.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant App as Ứng dụng mobile
    participant Store as Transaction store trên thiết bị
    participant Browser as Trình duyệt hệ thống
    participant AS as Authorization server / OP
    App->>App: Tạo state, verifier, challenge S256, nonce
    App->>Store: Lưu transaction có thời hạn
    App->>Browser: Mở authorization request với code_challenge
    Browser->>AS: Authorization request
    AS->>U: Hiển thị đăng nhập và consent
    U->>AS: Xác thực và chấp thuận
    AS-->>Browser: Redirect URI + code + state
    Browser-->>App: Deep link / app link callback
    App->>Store: Tìm và consume transaction theo state
    App->>App: Kiểm tra state và issuer response
    App->>AS: Token request + code_verifier
    AS->>AS: Tính challenge và xác minh PKCE
    AS-->>App: Access token và ID token nếu OIDC
    App->>App: Xác minh ID token, xóa transaction
~~~

Ứng dụng native nên dùng external user-agent (thường là trình duyệt hệ thống) theo hướng dẫn cho native apps. Không nhúng một web view do ứng dụng tự kiểm soát để thu thập mật khẩu của người dùng; external browser giữ ranh giới giữa ứng dụng và trang đăng nhập của provider.

## Tạo code verifier và code challenge

Theo RFC 7636, code verifier là chuỗi từ 43 đến 128 ký tự dùng các ký tự unreserved trong URI. Giá trị phải được tạo từ nguồn ngẫu nhiên mật mã đủ mạnh. Một cách phổ biến là sinh 32 byte ngẫu nhiên bằng CSPRNG rồi mã hóa Base64 URL-safe, bỏ padding; kết quả có 43 ký tự.

Với phương thức `S256`, challenge được tính như sau:

~~~text
code_challenge =
    BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
~~~

Base64 URL-safe sử dụng `-` và `_`, không có dấu `=` padding ở cuối. Ví dụ minh họa:

~~~text
code_verifier = "một_chuỗi_ngẫu_nhiên_riêng_cho_giao_dịch_này"
code_challenge = BASE64URL(SHA256(code_verifier))
code_challenge_method = "S256"
~~~

Chuỗi minh họa không phải verifier để dùng trong production. Ứng dụng phải sinh verifier mới cho từng authorization transaction. Không dùng timestamp, account ID, device ID, UUID không đủ entropy hoặc giá trị cố định làm verifier.

### Vì sao chọn S256?

Với S256, authorization server chỉ nhận challenge là giá trị băm một chiều. Nếu authorization code bị chặn, attacker không thể suy ra verifier thực tế từ challenge theo cách khả thi khi verifier đủ ngẫu nhiên. Khi token request đến, client gửi verifier qua TLS; server băm lại và so sánh.

Phương thức `plain` gửi nguyên verifier dưới dạng challenge. Nó không cung cấp mức bảo vệ tương đương khi authorization request bị quan sát. Ứng dụng mới nên dùng `S256`, không tự fallback sang `plain` nếu provider báo không hỗ trợ. Nếu provider không hỗ trợ phương thức an toàn mà client yêu cầu, giao dịch nên thất bại rõ ràng và cần xử lý cấu hình/provider.

## State, nonce và code verifier giải quyết vấn đề khác nhau

Ba giá trị này thường được tạo trong cùng một lần đăng nhập nhưng không thể thay thế lẫn nhau.

| Giá trị | Ai tạo? | Gửi ở bước nào? | Kiểm tra ở đâu? | Mục đích |
| --- | --- | --- | --- | --- |
| `state` | Client/ứng dụng mobile | Authorization request; authorization response trả lại giá trị tương ứng. | Ứng dụng khi nhận callback, kể cả callback lỗi. | Liên kết callback với giao dịch đang chờ, chống unsolicited response và CSRF trong luồng redirect. |
| `code_verifier` | Client/ứng dụng mobile | Chỉ gửi trong token request. | Authorization server tại token endpoint. | Chứng minh bên đổi code sở hữu bí mật gắn với authorization request. |
| `code_challenge` | Client tính từ verifier | Authorization request. | Authorization server lưu cùng authorization code và so với verifier khi đổi code. | Ràng buộc authorization code với verifier. |
| `nonce` | OIDC client | Authorization request khi dùng OIDC. | Client khi xác minh ID token. | Liên kết ID token với yêu cầu xác thực ban đầu và giảm nguy cơ replay ID token. |

`state` không thay thế PKCE; PKCE không thay thế kiểm tra state. Với OIDC, nonce là một lớp ràng buộc riêng trong ID token. Một ứng dụng có thể dùng transaction record để lưu cả ba giá trị và metadata liên quan, nhưng cần kiểm tra từng giá trị ở đúng bước.

### Tạo state an toàn

State phải khó đoán, không thể bị attacker tự tạo để ghép callback giả vào phiên đang chờ. Dùng CSPRNG để tạo giá trị đủ entropy; không dùng chuỗi tuần tự, timestamp hoặc dữ liệu nhận diện người dùng. State nên là opaque random value, không nhúng access token, refresh token, email, thông tin cá nhân hoặc toàn bộ transaction object.

Ứng dụng có thể lưu state làm khóa tra cứu cho transaction record. Khi callback đến, ứng dụng phải tìm đúng record, xác minh thời hạn và consume record một lần. Nếu không tìm thấy state, state đã hết hạn hoặc đã được dùng, từ chối callback.

Không chỉ kiểm tra callback có tham số state hay không. Phải so sánh chính xác giá trị trả về với state đã lưu cho transaction tương ứng. Kiểm tra state cũng áp dụng khi authorization server trả lỗi như `access_denied`; không xử lý callback lỗi trước khi xác minh nó thuộc giao dịch nào.

### Tạo và kiểm tra nonce trong OIDC

Khi ứng dụng yêu cầu OIDC scope `openid`, nó có thể gửi nonce trong authorization request. OpenID Provider đưa nonce tương ứng vào ID token. Client phải so sánh nonce trong ID token với nonce của transaction ban đầu sau khi xác minh chữ ký và các claim bắt buộc khác.

Nonce cần được tạo ngẫu nhiên, gắn với một transaction và xóa sau khi xác minh. Không dùng cùng nonce cho nhiều lần đăng nhập hoặc lưu nonce như một credential dài hạn. Nếu ID token thiếu nonce trong khi client đã gửi nonce, hoặc nonce không khớp, từ chối kết quả xác thực.

Nonce không phải access token binding và không chứng minh access token dành cho API nào. API vẫn phải xác minh access token theo audience, issuer, scope và policy riêng.

## Lưu trạng thái transaction trên thiết bị

Một giao dịch đăng nhập có thể kéo dài qua nhiều ứng dụng: app mở trình duyệt, người dùng chuyển sang app quản lý mật khẩu, xác thực đa yếu tố, rồi quay lại app ban đầu. Trong thời gian đó, hệ điều hành có thể đưa ứng dụng vào background, thu hồi bộ nhớ hoặc kết thúc process. Nếu chỉ giữ verifier và state trong biến RAM, ứng dụng có thể không hoàn tất được callback sau khi được khởi chạy lại.

Ứng dụng cần một transaction store tạm thời, có thời hạn và được phân vùng theo account/issuer/client. Một record tham khảo:

~~~json
{
  "transaction_id": "txn-random-opaque-id",
  "state": "random-state-value",
  "code_verifier": "high-entropy-secret-verifier",
  "nonce": "random-oidc-nonce",
  "issuer": "https://id.example.com/",
  "authorization_endpoint": "https://id.example.com/authorize",
  "token_endpoint": "https://id.example.com/token",
  "client_id": "mobile-client",
  "redirect_uri": "com.example.app:/oauth2redirect",
  "created_at": "2026-12-04T10:00:00Z",
  "expires_at": "2026-12-04T10:10:00Z",
  "status": "pending"
}
~~~

Đây là cấu trúc minh họa. Không phải tất cả trường đều cần lưu nguyên dạng; token endpoint và issuer có thể được lấy từ metadata đã xác minh và cấu hình client. Nếu lưu endpoint trong record, cần ràng buộc nó với issuer tin cậy, không sử dụng URL callback hoặc dữ liệu chưa xác minh để chọn endpoint.

Transaction store nên có các đặc tính:

- **Riêng tư theo ứng dụng:** dùng sandbox và cơ chế secure storage phù hợp của hệ điều hành; không lưu verifier trong file dùng chung hoặc vùng dữ liệu công khai.
- **Thời hạn ngắn:** transaction hết hạn theo TTL của authorization request/code và policy của provider.
- **Một lần sử dụng:** callback hợp lệ phải atomically chuyển trạng thái từ pending sang consumed.
- **Phân vùng rõ:** gắn transaction với issuer, client ID, redirect URI và account context dự kiến.
- **Có giới hạn:** đặt giới hạn số transaction pending để tránh lạm dụng hoặc tích tụ dữ liệu.
- **Dọn dẹp:** xóa transaction hết hạn, bị hủy, thất bại hoặc đã hoàn tất.
- **Không ghi log:** không log verifier, nonce, state đầy đủ, authorization code hoặc token.
- **Chịu được app restart:** dữ liệu cần thiết để hoàn tất callback có thể tồn tại qua process death, nhưng chỉ trong khoảng thời gian giao dịch.

Không lưu verifier trong clipboard, notification, analytics event, crash report hoặc URL. Tránh ghi transaction record vào backup/sync không cần thiết. Nếu nền tảng có secure key-value storage hoặc OS credential store, dùng cơ chế phù hợp để bảo vệ dữ liệu nhạy cảm; state và metadata không nhạy cảm vẫn cần integrity và TTL.

## Vòng đời transaction trên mobile

Transaction nên có trạng thái hữu hạn và chuyển trạng thái một chiều:

~~~text
CREATED
   |
   v
PENDING_BROWSER
   |                 \
   | callback          \ timeout / cancel
   v                    v
CALLBACK_RECEIVED      EXPIRED_OR_CANCELLED
   |
   v
STATE_VALIDATED
   |
   v
CODE_EXCHANGE_PENDING
   |                 \
   | success           \ failure
   v                    v
COMPLETED             FAILED
~~~

Các trạng thái là mô hình nội bộ. Ứng dụng không được quay lại `PENDING_BROWSER` sau khi callback đã được consume. Nếu callback bị xử lý hai lần, lần thứ hai phải thất bại vì transaction đã ở trạng thái consumed/completed.

Khi người dùng hủy trình duyệt, ứng dụng có thể không nhận callback. Transaction vẫn cần hết hạn và được dọn dẹp. Nếu người dùng bắt đầu đăng nhập lần nữa, tạo state, verifier và nonce mới; không tái sử dụng dữ liệu của lần trước.

### App bị hệ điều hành kết thúc giữa luồng

Một tình huống phổ biến:

1. Ứng dụng tạo transaction và lưu verifier/state/nonce.
2. Ứng dụng mở trình duyệt hệ thống.
3. Người dùng đăng nhập và hoàn thành MFA.
4. Hệ điều hành kết thúc process ứng dụng để giải phóng bộ nhớ.
5. Browser redirect quay lại, hệ điều hành khởi chạy lại ứng dụng.
6. Ứng dụng đọc callback và transaction record còn hạn từ secure storage.
7. Ứng dụng kiểm tra state, consume transaction, đổi code bằng verifier đã lưu.
8. Sau khi hoàn tất, ứng dụng xóa transaction.

Nếu transaction record không còn, đã hết hạn hoặc không đọc được, ứng dụng phải từ chối callback và bắt đầu một authorization request mới. Không đoán verifier, không dùng verifier của transaction gần nhất và không lấy verifier từ callback.

## Nhận callback an toàn

Mobile có thể nhận redirect bằng claimed HTTPS link (Universal Links/App Links) hoặc private-use URI scheme đã đăng ký. Việc chọn loại redirect phụ thuộc nền tảng, provider và khả năng xác minh quyền sở hữu domain/app.

### Claimed HTTPS redirect

Claimed HTTPS redirect gắn domain với ứng dụng thông qua cơ chế xác minh của hệ điều hành. Khi cấu hình đúng, hệ điều hành có thể định tuyến URL đến ứng dụng đã được domain ủy quyền. Cách này giảm rủi ro ứng dụng khác chiếm cùng scheme, nhưng vẫn cần xác minh path/host chính xác và state trong callback.

### Private-use URI scheme

Nếu dùng custom scheme, nên dùng scheme có tính duy nhất theo reverse-domain của nhà phát hành, ví dụ:

~~~text
com.example.mobile:/oauth2redirect
~~~

Đây là ví dụ minh họa. Custom scheme có thể bị ứng dụng khác đăng ký trùng trên thiết bị. PKCE giảm tác động của việc attacker chặn authorization code vì attacker không có verifier, nhưng vẫn cần state và kiểm tra redirect. Không dùng scheme chung, dễ trùng như `myapp` nếu có lựa chọn an toàn hơn.

### Kiểm tra callback

Khi ứng dụng nhận deep link, không coi mọi URL được chuyển vào process là OAuth callback hợp lệ. Cần:

1. Kiểm tra scheme, host, port, path và các thành phần URI khớp redirect URI đã đăng ký cho transaction.
2. Từ chối URL có userinfo, fragment hoặc cấu trúc ngoài profile mà client hỗ trợ.
3. Đọc state và tìm đúng transaction pending.
4. Kiểm tra transaction chưa hết hạn, đúng issuer/client/redirect URI và chưa được consume.
5. Consume transaction một cách nguyên tử trước khi đổi code.
6. Nếu response có authorization response issuer (iss) theo RFC 9207, xác minh nó khớp issuer của transaction.
7. Nếu response chứa error, xác minh state/issuer trước khi hiển thị lỗi hoặc kết thúc transaction.
8. Chỉ sau đó mới dùng authorization code để gọi đúng token endpoint của issuer.

Không điều hướng người dùng đến URL bất kỳ được đính kèm trong callback. Không hiển thị authorization code hoặc các tham số nhạy cảm trong màn hình lỗi, analytics hay log.

## Chống authorization server mix-up

Một ứng dụng có thể hỗ trợ nhiều authorization server/issuer. Nếu ứng dụng gửi người dùng đến issuer A nhưng nhận callback từ issuer B hoặc gửi code đến token endpoint sai, có thể xảy ra authorization server mix-up.

Các biện pháp:

- Mỗi transaction phải lưu issuer đã chọn và token endpoint lấy từ metadata đã xác minh của issuer đó.
- Dùng redirect URI riêng cho từng issuer nếu kiến trúc/provider hỗ trợ, hoặc xác minh response issuer bằng tham số iss theo RFC 9207.
- Khi nhận callback, so sánh iss trong authorization response với issuer của transaction nếu tham số được hỗ trợ.
- Chỉ đổi code tại token endpoint thuộc issuer đã khởi tạo transaction.
- Không dùng claim iss chưa xác minh trong authorization code hoặc ID token để tự động chọn token endpoint.
- Tách transaction store theo issuer và client ID; không dùng chung state namespace mơ hồ giữa các provider.

PKCE ràng buộc code với verifier nhưng không tự giải quyết mọi vấn đề mix-up. State, issuer binding, redirect URI và metadata trust vẫn cần được kiểm tra.

## Đổi authorization code tại token endpoint

Sau khi callback được xác minh, ứng dụng gửi token request qua HTTPS. Ví dụ:

~~~http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=mobile-client&
code=AUTHORIZATION_CODE&
redirect_uri=com.example.app%3A%2Foauth2redirect&
code_verifier=ORIGINAL_CODE_VERIFIER
~~~

Với public native client, request dùng client_id và PKCE; không gửi một client secret nhúng trong ứng dụng như thể đó là bí mật. Token request phải dùng cùng redirect URI đã được dùng trong authorization request theo yêu cầu của provider/profile.

Authorization server kiểm tra code có tồn tại, chưa hết hạn, chưa được dùng, được phát hành cho đúng client/redirect URI và verifier khớp challenge đã ghi nhận. Code chỉ được dùng một lần. Nếu verifier không khớp, server từ chối request và không phát hành token.

Nếu token request timeout, client có thể không biết server đã tiêu thụ code hay chưa. Không retry vô hạn cùng code và verifier. Nếu không thể xác định kết quả, xử lý theo hướng an toàn: bỏ transaction, xóa dữ liệu tạm và khởi tạo authorization request mới khi người dùng thử lại. Không ghi code vào log để điều tra.

## Xác minh ID token và hoàn tất OIDC transaction

Nếu authorization request có scope `openid`, token response có thể chứa ID token. Sau khi đổi code thành công, OIDC client phải xác minh ID token trước khi coi người dùng đã đăng nhập.

Các kiểm tra chính gồm:

- Chữ ký hợp lệ theo thuật toán được cho phép và khóa lấy từ JWKS của issuer tin cậy.
- iss khớp chính xác issuer đã lưu trong transaction.
- aud chứa client ID của ứng dụng.
- azp được kiểm tra khi cần, đặc biệt khi ID token có nhiều audience.
- exp chưa hết hạn; kiểm tra iat và nbf nếu có theo profile.
- nonce khớp nonce đã lưu trong transaction nếu request đã gửi nonce.
- Các claim bắt buộc và quy tắc bổ sung của OIDC flow được thỏa mãn.

Không dùng ID token làm access token để gọi API. Access token được dùng tại resource server theo audience/scope của API. Nếu token response không có ID token trong khi ứng dụng yêu cầu OIDC theo cấu hình bắt buộc, xử lý như lỗi giao dịch thay vì tự coi access token là bằng chứng đăng nhập.

Sau khi ID token được xác minh, ứng dụng có thể tạo session cục bộ và lưu token theo policy. Xóa state, verifier, nonce, authorization code và transaction metadata tạm thời sau khi không còn cần thiết.

## Nhiều giao dịch đăng nhập đồng thời

Người dùng có thể bắt đầu đăng nhập nhiều tài khoản hoặc nhiều issuer gần như cùng lúc. Nếu ứng dụng chỉ lưu một biến current_state và một current_verifier, giao dịch thứ hai có thể ghi đè giao dịch thứ nhất. Callback đầu tiên khi đó không còn verifier phù hợp hoặc có thể bị ghép nhầm tài khoản.

Mỗi transaction phải có record độc lập, liên kết bằng state ngẫu nhiên và ràng buộc với issuer/client/redirect URI. Không lưu một verifier toàn cục cho toàn ứng dụng.

Ví dụ:

| Transaction | State | Verifier | Issuer | Account intent | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| T1 | state-A | verifier-A | Provider A | Tài khoản cá nhân | Pending |
| T2 | state-B | verifier-B | Provider B | Tài khoản công việc | Pending |

Khi callback T2 đến trước, ứng dụng chỉ consume T2. T1 vẫn pending và tiếp tục được xử lý độc lập. Nếu người dùng hủy T1, chỉ xóa transaction T1; không xóa hoặc thay đổi verifier của T2.

Các biện pháp bổ sung:

- Giới hạn số transaction đồng thời theo ứng dụng/account.
- Dùng lock hoặc atomic compare-and-set khi consume transaction.
- Tách callback routing và transaction state theo issuer.
- Không dùng account email chưa xác minh để chọn transaction.
- Xóa transaction hết hạn định kỳ và khi người dùng hủy.
- Không cho callback đã consume chạy lại trong background hoặc deep-link handler thứ hai.

## Bảo vệ transaction store và dữ liệu nhạy cảm

Transaction state thường ngắn hạn nhưng có giá trị bảo mật cao. Verifier là bí mật cần thiết để đổi code; state và nonce là giá trị liên kết giao dịch; authorization code là credential dùng một lần. Cần bảo vệ chúng khỏi đọc, sửa, sao chép và rò rỉ.

| Dữ liệu | Yêu cầu bảo vệ |
| --- | --- |
| Code verifier | Lưu trong vùng riêng của ứng dụng/secure storage; không đưa vào URL, log, clipboard hoặc analytics. |
| State | Sinh ngẫu nhiên, gắn với một transaction, kiểm tra chính xác và consume một lần. |
| Nonce | Gắn với transaction OIDC, so khớp ID token và xóa sau xác minh. |
| Authorization code | Chỉ giữ tạm trong bộ nhớ sau callback; đổi ngay tại token endpoint qua HTTPS; không log. |
| Issuer/client/redirect URI | Ràng buộc với cấu hình tin cậy; không để callback thay đổi endpoint. |
| Transaction timestamp/status | Dùng để hết hạn và ngăn callback replay; cập nhật trạng thái nguyên tử. |
| Access/refresh token | Lưu theo chính sách credential riêng sau khi transaction hoàn tất; không để chung trong transaction log. |

Nếu ứng dụng dùng secure storage được mã hóa bằng khóa hệ điều hành, cần hiểu vòng đời khóa khi người dùng thay đổi passcode, gỡ ứng dụng, restore backup hoặc thiết bị bị khóa. Không nên giả định secure storage có cùng đặc tính trên mọi nền tảng. Đặt TTL ngắn cho transaction và xóa dữ liệu khi hoàn tất là lớp giảm rủi ro bổ sung.

## Hủy, timeout và dọn dẹp

Transaction không phải lúc nào cũng kết thúc thành công. Người dùng có thể bấm Cancel, browser không quay lại, app bị đóng, provider trả lỗi hoặc code hết hạn. Ứng dụng cần cleanup rõ ràng cho từng kết quả.

| Tình huống | Xử lý |
| --- | --- |
| Người dùng hủy browser | Đánh dấu transaction cancelled và xóa verifier/state/nonce khi xác định được giao dịch. |
| Không có callback | Để transaction hết hạn theo TTL; dọn dẹp định kỳ. |
| Callback thiếu state | Từ chối; không đoán transaction dựa trên thời điểm gần nhất. |
| State không khớp | Từ chối callback và ghi sự kiện an toàn không chứa credential. |
| State đã consume | Từ chối callback lặp; không gửi lại authorization code. |
| Authorization server trả error | Xác minh state/issuer trước, sau đó hiển thị lỗi phù hợp và cleanup. |
| Code hết hạn hoặc đã dùng | Bỏ transaction và khởi tạo luồng mới khi người dùng thử lại. |
| Token request timeout | Không retry mù quáng code đã gửi; đánh dấu kết quả unknown và xử lý theo chính sách an toàn. |
| App process bị kill | Khôi phục transaction còn hạn từ secure store; nếu không có record hợp lệ, từ chối callback. |
| Secure store lỗi | Không dùng verifier dự phòng hoặc transaction khác; yêu cầu bắt đầu đăng nhập lại. |

Khi dọn dẹp, chỉ xóa transaction tương ứng. Không xóa toàn bộ token cache hoặc session của các tài khoản đã đăng nhập khác nếu người dùng chỉ hủy một lần đăng nhập đang chờ.

## Ví dụ pseudocode quản lý transaction

Pseudocode sau mô tả các thao tác logic. Tên hàm và cấu trúc là minh họa, không phải API của framework cụ thể.

~~~text
function begin_login(issuer, client_id, redirect_uri):
    verifier = secure_random_verifier()
    challenge = base64url_no_padding(sha256(verifier))
    state = secure_random_state()
    nonce = secure_random_nonce()

    transaction = {
        state: state,
        verifier: verifier,
        nonce: nonce,
        issuer: trusted_issuer(issuer),
        client_id: client_id,
        redirect_uri: registered_redirect_uri(redirect_uri),
        status: "pending",
        expires_at: now() + transaction_ttl
    }

    secure_transaction_store.insert(transaction)

    open_system_browser(
        authorization_endpoint(transaction.issuer),
        response_type = "code",
        client_id = client_id,
        redirect_uri = transaction.redirect_uri,
        scope = "openid profile",
        state = state,
        nonce = nonce,
        code_challenge = challenge,
        code_challenge_method = "S256"
    )


function handle_callback(callback):
    validate_redirect_uri(callback.uri)

    transaction = secure_transaction_store.consume_once(
        callback.state
    )

    if transaction is missing or expired:
        reject_callback()

    if callback.issuer exists
       and callback.issuer != transaction.issuer:
        reject_callback()

    if callback.error exists:
        finish_as_error(transaction, callback.error)
        cleanup(transaction)
        return

    token_response = exchange_code(
        endpoint = trusted_token_endpoint(transaction.issuer),
        code = callback.code,
        client_id = transaction.client_id,
        redirect_uri = transaction.redirect_uri,
        code_verifier = transaction.verifier
    )

    if transaction.uses_oidc:
        verify_id_token(
            token_response.id_token,
            issuer = transaction.issuer,
            audience = transaction.client_id,
            nonce = transaction.nonce
        )

    save_tokens_to_secure_store(token_response)
    cleanup(transaction)
~~~

Trong triển khai thật, cần đảm bảo consume transaction và chuyển trạng thái là thao tác nguyên tử. Nếu consume trước khi đổi code nhưng process bị kill, transaction có thể không được dùng lại; khi đó người dùng bắt đầu giao dịch mới. Đây là lựa chọn an toàn hơn việc cho phép callback replay và dùng lại authorization code.

## Những lỗi triển khai thường gặp

- **Nhúng client secret trong ứng dụng mobile.** Binary có thể bị phân tích; native app là public client và nên dùng Authorization Code Flow với PKCE.
- **Dùng PKCE plain hoặc fallback tự động.** Ưu tiên S256 và từ chối cấu hình không đạt yêu cầu bảo mật.
- **Tái sử dụng verifier giữa nhiều lần đăng nhập.** Sinh verifier mới cho từng transaction.
- **Lưu verifier trong URL hoặc log.** Chỉ gửi verifier trong token request qua HTTPS.
- **Coi state và PKCE là cùng một kiểm soát.** State liên kết callback; PKCE ràng buộc code với verifier.
- **Không xác minh state khi authorization server trả error.** Kiểm tra state/issuer trước khi xử lý cả success lẫn error response.
- **Chỉ giữ transaction trong RAM.** App process có thể bị kill trong lúc browser đang mở; dùng transaction store tạm có bảo vệ và TTL.
- **Dùng một biến verifier toàn cục.** Giao dịch đăng nhập đồng thời có thể ghi đè nhau; lưu transaction riêng theo state.
- **Chấp nhận mọi deep link gửi vào ứng dụng.** Kiểm tra scheme/host/path, redirect URI, state, issuer và transaction status.
- **Tin custom URI scheme là duy nhất.** Ưu tiên claimed HTTPS redirect khi có thể; nếu dùng private-use scheme, chọn scheme duy nhất và vẫn dùng PKCE.
- **Đổi code tại token endpoint do callback chỉ định.** Chỉ dùng endpoint gắn với issuer đã được xác minh trong transaction.
- **Không consume callback một lần.** Callback lặp có thể gây xử lý trùng; dùng atomic consume và từ chối state đã dùng.
- **Không kiểm tra nonce trong ID token.** Với OIDC transaction đã gửi nonce, phải xác minh giá trị khớp.
- **Retry authorization code sau timeout vô hạn.** Code dùng một lần; xử lý kết quả không xác định bằng cách kết thúc transaction và bắt đầu flow mới.
- **Xóa toàn bộ credential khi một transaction bị hủy.** Chỉ cleanup transaction đang chờ, giữ các account/session không liên quan.

## Bảng kiểm triển khai mobile

| Nhóm | Câu hỏi cần xác nhận |
| --- | --- |
| Client type | Ứng dụng được đăng ký là public native client và không dựa vào client secret nhúng không? |
| User-agent | Authorization được mở bằng external user-agent theo hướng dẫn native app không? |
| PKCE | Verifier có ngẫu nhiên, đủ độ dài và challenge dùng S256 không? |
| Transaction | Mỗi lần đăng nhập có state, verifier và nonce riêng không? |
| Persistence | Transaction có thể tồn tại qua app switch/process death trong TTL mà vẫn được bảo vệ không? |
| Callback | Scheme/host/path có khớp redirect URI đã đăng ký không? |
| State | Callback success/error đều kiểm tra state và consume một lần không? |
| Issuer | Transaction có ràng buộc issuer/token endpoint; có kiểm tra response issuer khi hỗ trợ không? |
| Token exchange | Code, redirect URI, client ID và verifier có khớp transaction ban đầu không? |
| OIDC | ID token có được xác minh chữ ký, issuer, audience, thời hạn và nonce không? |
| Cleanup | Transaction hết hạn, bị hủy hoặc hoàn tất có được xóa không? |
| Concurrency | Nhiều transaction/account có được tách biệt và cập nhật nguyên tử không? |
| Logging | Code, verifier, state, nonce và token có bị loại khỏi log/analytics/crash report không? |
| Testing | Có kiểm thử callback giả, state replay, unknown issuer, app restart, timeout và callback đồng thời không? |

## Kịch bản kiểm thử bảo mật

Các ca kiểm thử cần xác nhận cả đường đi hợp lệ và các trường hợp callback bị giả mạo hoặc transaction bị mất:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Authorization code bị app khác chặn nhưng không có verifier | Token endpoint từ chối đổi code. |
| Verifier không khớp challenge | Từ chối token request. |
| Callback có state ngẫu nhiên không tồn tại | Từ chối, không gọi token endpoint. |
| Callback dùng lại state đã consume | Từ chối callback thứ hai. |
| Callback có scheme/path sai | Không xử lý như OAuth response. |
| Callback error thiếu hoặc sai state | Không tin error response; từ chối transaction. |
| Issuer response không khớp transaction | Từ chối để ngăn authorization server mix-up. |
| App bị kill rồi khởi chạy lại | Chỉ tiếp tục nếu transaction còn hạn và record hợp lệ được khôi phục. |
| Hai login transaction chạy đồng thời | Callback mỗi transaction dùng đúng verifier/nonce/issuer của nó. |
| ID token nonce không khớp | OIDC authentication thất bại. |
| Token endpoint timeout sau khi gửi code | Không retry vô hạn code; kết thúc transaction theo policy. |
| Provider không hỗ trợ S256 | Không tự fallback sang plain; báo lỗi cấu hình/provider. |
| Log/analytics được kiểm tra | Không có authorization code, verifier, token hoặc secret. |

PKCE bảo vệ authorization code khỏi bị đổi bởi ứng dụng không sở hữu verifier. State bảo đảm callback thuộc đúng giao dịch đang chờ; nonce liên kết ID token với yêu cầu OIDC; transaction store giữ các giá trị này qua vòng đời ứng dụng trên thiết bị. Khi kết hợp external user-agent, redirect URI được đăng ký, issuer binding, callback consume một lần và cleanup có thời hạn, ứng dụng mobile có thể hoàn tất Authorization Code Flow an toàn ngay cả khi người dùng chuyển ứng dụng hoặc hệ điều hành khởi động lại process.
