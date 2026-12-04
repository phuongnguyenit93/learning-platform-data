# Native app là public client

Ứng dụng di động native thường được cài trên thiết bị của người dùng và chạy trong môi trường mà người dùng hoặc phần mềm khác trên thiết bị có thể kiểm tra, sao chép và phân tích gói ứng dụng. Vì vậy, ứng dụng không thể giữ một bí mật dùng chung với authorization server theo cách đáng tin cậy như một dịch vụ backend được kiểm soát. Trong OAuth 2.0, native app được xem là **public client**.

Điều này ảnh hưởng trực tiếp đến cách thiết kế đăng nhập. Native app nên dùng Authorization Code Flow với Proof Key for Code Exchange (PKCE), mở trình duyệt hệ thống hoặc user-agent bên ngoài để người dùng xác thực, rồi nhận authorization response qua redirect URI đã đăng ký. Ứng dụng không nhúng client secret vào binary và không tự dựng một màn hình đăng nhập để thu thập mật khẩu của người dùng.

Trong phạm vi OAuth 2.0 và OpenID Connect (OIDC), bài học tập trung vào cách native app thực hiện ủy quyền và xác thực an toàn, quản lý token trên thiết bị, xử lý redirect và kết thúc phiên. Đây là hướng dẫn chung cho ứng dụng iOS, Android và các nền tảng native khác, không phụ thuộc Java, Spring hay một framework riêng.

Sau bài học, người học có thể:

- Giải thích vì sao native app là public client và vì sao client secret nhúng trong ứng dụng không thể được giữ bí mật.
- Mô tả Authorization Code Flow với PKCE và vai trò của từng tham số.
- Giải thích lý do dùng external user-agent thay cho embedded WebView.
- Chọn redirect URI phù hợp và phòng vệ trước việc ứng dụng khác chiếm redirect.
- Phân biệt access token, ID token và refresh token trong ứng dụng di động.
- Lưu, làm mới, thu hồi và xóa token theo vòng đời phiên an toàn.

## 1. Vì sao native app là public client?

OAuth phân loại client dựa trên khả năng giữ bí mật thông tin xác thực của chính client. Một confidential client có thể bảo vệ client secret trong môi trường server được kiểm soát. Một native app được phân phối tới nhiều thiết bị không có cùng đặc tính đó.

Người dùng có thể:

- Giải nén gói ứng dụng và tìm chuỗi được nhúng trong tài nguyên hoặc cấu hình.
- Phân tích binary, quan sát bộ nhớ khi ứng dụng chạy hoặc theo dõi giao tiếp mạng.
- Chạy ứng dụng trong môi trường đã can thiệp, giả lập hoặc thiết bị đã bị chiếm quyền.
- Sao chép một client secret từ một bản cài đặt rồi sử dụng bên ngoài ứng dụng gốc.

Obfuscation, mã hóa chuỗi hoặc kiểm tra integrity có thể làm tăng chi phí phân tích, nhưng không biến một bí mật nhúng trong ứng dụng thành bí mật phía server. Nếu tất cả bản cài đặt dùng chung một client secret, khi một bản bị phân tích thì secret đó có thể bị lạm dụng trên quy mô lớn.

Vì vậy, native app thường được đăng ký là public client. `client_id` là định danh công khai để authorization server nhận diện cấu hình client; nó không phải mật khẩu. Nếu giao thức hoặc thư viện yêu cầu một trường `client_secret` trong cấu hình, không được coi secret đóng gói trong ứng dụng là bằng chứng xác thực client đáng tin cậy.

PKCE giúp ràng buộc authorization code với giao dịch do ứng dụng khởi tạo. PKCE **không biến public client thành confidential client** và cũng không phải cơ chế xác thực danh tính của ứng dụng cài trên thiết bị.

## 2. Luồng đăng nhập nên dùng

Native app nên sử dụng Authorization Code Flow với PKCE. Luồng này tách phần nhập thông tin xác thực và consent sang user-agent bên ngoài, trong khi ứng dụng chỉ nhận authorization code qua redirect URI rồi đổi code lấy token.

Các thành phần chính:

- **Native app:** khởi tạo yêu cầu, tạo PKCE verifier, nhận redirect và quản lý token.
- **External user-agent:** thường là trình duyệt hệ thống hoặc phiên xác thực do nền tảng cung cấp, nơi người dùng tương tác với authorization server.
- **Authorization server / OpenID Provider:** xác thực người dùng, xử lý consent và phát hành authorization code hoặc token.
- **Resource server:** API nhận access token, xác minh token và quyết định quyền truy cập tài nguyên.

### 2.1. Trình tự tổng quát

~~~mermaid
sequenceDiagram
    participant A as Native app
    participant B as System browser
    participant AS as Authorization server
    participant API as Resource API

    A->>A: Tạo code_verifier và code_challenge
    A->>B: Mở authorization request + state + PKCE
    B->>AS: Authorization request
    AS->>AS: Xác thực người dùng và consent
    AS-->>B: Redirect URI + authorization code + state
    B-->>A: Chuyển redirect về ứng dụng
    A->>A: Kiểm tra state
    A->>AS: Token request + code_verifier
    AS->>AS: Kiểm tra PKCE và authorization code
    AS-->>A: Access token, ID token (nếu OIDC), refresh token (nếu cấp)
    A->>API: Gọi API bằng access token
    API->>API: Xác minh token và authorization
    API-->>A: Kết quả API
~~~

### 2.2. Bước 1 — Tạo giao dịch và PKCE

Trước khi mở trình duyệt, ứng dụng tạo một giá trị `code_verifier` ngẫu nhiên, có entropy cao và đủ độ dài theo đặc tả PKCE. Ứng dụng giữ verifier cho riêng giao dịch đang thực hiện, không chia sẻ giữa các lần đăng nhập.

Từ verifier, ứng dụng tính:

\[
\text{code\_challenge} =
\operatorname{BASE64URL}(\operatorname{SHA256}(\text{code\_verifier}))
\]

Ứng dụng gửi `code_challenge` và `code_challenge_method=S256` trong authorization request. Không chọn phương thức `plain` khi có thể dùng S256.

Ví dụ các tham số chính:

~~~text
response_type=code
client_id=mobile-client-123
redirect_uri=https://login.example.com/mobile/callback
scope=openid profile orders:read
state=<random-transaction-value>
nonce=<random-oidc-value>
code_challenge=<base64url-sha256-of-verifier>
code_challenge_method=S256
~~~

Trong đó:

- `state` liên kết authorization response với yêu cầu đăng nhập mà ứng dụng đã khởi tạo, giúp phát hiện response không mong đợi hoặc bị chèn vào luồng.
- `nonce` được dùng trong OIDC để liên kết ID token nhận được với yêu cầu xác thực ban đầu và giảm nguy cơ phát lại ID token.
- `code_challenge` là giá trị dẫn xuất từ verifier, cho phép authorization server ràng buộc code với ứng dụng giữ verifier.
- `scope` xác định phạm vi được yêu cầu. `openid` cho biết client đang dùng OIDC; các scope khác cần được giới hạn theo nhu cầu.

Ứng dụng lưu trạng thái giao dịch gồm state, nonce và code_verifier ở nơi phù hợp trong bộ nhớ hoặc vùng lưu trữ tạm an toàn. Không ghi các giá trị này vào log. Nếu ứng dụng bị đóng giữa luồng, giao dịch có thể hết hiệu lực và người dùng cần bắt đầu lại thay vì khôi phục một giao dịch không còn được tin cậy.

### 2.3. Bước 2 — Mở external user-agent

Ứng dụng mở authorization URL bằng trình duyệt hệ thống hoặc API xác thực của nền tảng có sử dụng user-agent bên ngoài. Người dùng nhập thông tin xác thực trực tiếp tại authorization server, nơi có thể áp dụng MFA, passkey, quản lý phiên SSO và consent.

Không nên hiển thị trang đăng nhập của authorization server trong WebView do ứng dụng tự kiểm soát. Embedded user-agent tạo ra rủi ro:

- Ứng dụng có thể quan sát hoặc can thiệp vào nội dung đăng nhập.
- Người dùng khó nhận biết origin thật của trang xác thực.
- Cookie và trạng thái SSO không được chia sẻ theo cách nhất quán với trình duyệt hệ thống.
- Ứng dụng độc hại có thể giả lập giao diện đăng nhập hoặc thu thập thông tin xác thực.

External user-agent giúp người dùng nhìn thấy domain của authorization server trong giao diện trình duyệt quen thuộc và cho phép tận dụng phiên đăng nhập đã tồn tại. Việc dùng browser không loại bỏ mọi rủi ro, nhưng tạo ranh giới tin cậy rõ hơn giữa ứng dụng native và trang xác thực.

### 2.4. Bước 3 — Nhận authorization response

Sau khi xác thực và consent thành công, authorization server chuyển hướng trình duyệt tới redirect URI đã đăng ký, kèm authorization code và state. Ứng dụng chỉ tiếp tục nếu state nhận được khớp chính xác với state của giao dịch đang chờ.

Ví dụ:

~~~text
https://login.example.com/mobile/callback
  ?code=<one-time-authorization-code>
  &state=<original-state>
~~~

Ứng dụng cần xử lý cả response lỗi, chẳng hạn `access_denied`, và xóa dữ liệu giao dịch tạm sau khi kết thúc. Không coi việc chỉ nhận được một URL callback là bằng chứng người dùng đã đăng nhập thành công.

Authorization code là thông tin nhạy cảm, dùng một lần và có thời hạn ngắn. Không ghi code vào log, analytics, clipboard hoặc thông báo. Nếu code bị gửi nhầm tới ứng dụng khác, PKCE vẫn yêu cầu bên đổi code phải có verifier tương ứng.

### 2.5. Bước 4 — Đổi code lấy token

Ứng dụng gửi token request trực tiếp tới token endpoint qua TLS:

~~~http
POST /token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=mobile-client-123&
code=<authorization-code>&
redirect_uri=https%3A%2F%2Flogin.example.com%2Fmobile%2Fcallback&
code_verifier=<original-code-verifier>
~~~

Authorization server kiểm tra code còn hiệu lực, chưa được sử dụng, thuộc client và redirect URI tương ứng, đồng thời xác minh `code_verifier` khớp với challenge đã nhận trước đó. Nếu các điều kiện hợp lệ, server phát token theo chính sách cấp quyền.

Public native client không gửi một client secret nhúng trong ứng dụng để chứng minh danh tính. Client ID được gửi như định danh client; PKCE cung cấp bằng chứng rằng bên đổi code giữ verifier của giao dịch.

## 3. PKCE bảo vệ điều gì?

PKCE được thiết kế để giảm nguy cơ authorization code bị một ứng dụng khác chặn lấy rồi đổi thành token. Trên thiết bị di động, nhiều ứng dụng có thể đăng ký xử lý cùng một custom URI scheme. Nếu một ứng dụng độc hại nhận được redirect chứa code, nó vẫn không thể đổi code thành token nếu không có `code_verifier` của giao dịch gốc.

Cơ chế hoạt động:

1. Ứng dụng A tạo verifier bí mật cho giao dịch.
2. A gửi challenge dẫn xuất từ verifier trong authorization request.
3. Authorization server gắn challenge với authorization code.
4. Ứng dụng nhận code và gửi verifier trong token request.
5. Authorization server tính lại challenge và chỉ đổi code nếu giá trị khớp.

Nếu ứng dụng B chặn được code nhưng không có verifier của A, token request của B sẽ thất bại.

PKCE không giải quyết tất cả vấn đề:

- Không bảo vệ token sau khi token đã được cấp và lưu không an toàn.
- Không ngăn XSS hoặc malware đọc token nếu môi trường ứng dụng bị chiếm quyền.
- Không thay thế `state`, nonce hoặc xác minh redirect URI.
- Không chứng minh người dùng đã đăng nhập đúng tài khoản.
- Không biến client ID hoặc ứng dụng native thành confidential client.

Do đó, cần kết hợp PKCE với external user-agent, redirect URI an toàn, xác minh response và bảo vệ token.

## 4. Chọn và bảo vệ redirect URI

Redirect URI là điểm nối giữa trình duyệt và ứng dụng native. Nếu ứng dụng khác có thể chiếm callback, authorization response có thể bị gửi sai nơi. Việc đăng ký redirect URI chính xác và chọn cơ chế deep link phù hợp rất quan trọng.

### 4.1. Claimed HTTPS redirect

Một lựa chọn mạnh là HTTPS URL được liên kết đã xác minh với ứng dụng:

- Trên iOS, Universal Links sử dụng liên kết giữa domain và ứng dụng đã được nền tảng xác minh.
- Trên Android, App Links dùng xác minh domain với ứng dụng được đăng ký.
- Authorization server chuyển hướng tới HTTPS URI đã đăng ký.
- Hệ điều hành định tuyến liên kết tới ứng dụng đã chứng minh quyền sở hữu domain theo cơ chế nền tảng.

Ví dụ:

`https://login.example.com/mobile/callback`

Domain phải được cấu hình đúng cơ chế liên kết ứng dụng của nền tảng. Ứng dụng cần kiểm tra host, path và các tham số callback theo hợp đồng. Việc một URL có scheme HTTPS không tự động chứng minh nó đã được liên kết an toàn với ứng dụng.

### 4.2. Private-use URI scheme

Một số ứng dụng dùng custom scheme, chẳng hạn:

`com.example.product:/oauth2redirect`

Cách này cần đăng ký scheme với hệ điều hành và authorization server. Tuy nhiên, hệ điều hành có thể cho phép ứng dụng khác đăng ký cùng scheme. Khi có tranh chấp, ứng dụng không nên giả định callback chắc chắn tới đúng app.

Nếu phải dùng custom scheme:

- Chọn scheme có namespace gắn với tổ chức hoặc ứng dụng, theo quy ước của nền tảng.
- Đăng ký redirect URI chính xác với authorization server.
- Dùng PKCE để code bị chặn không thể được đổi nếu thiếu verifier.
- Kiểm tra state và các tham số response.
- Tránh đưa access token hoặc refresh token trực tiếp vào redirect URL.

Custom scheme cùng PKCE giảm tác động của việc chặn code, nhưng claimed HTTPS link đã xác minh thường cung cấp cơ chế định tuyến có bảo đảm tốt hơn.

### 4.3. Không dùng redirect URI tùy ý

Authorization server cần so khớp redirect URI với giá trị đã đăng ký theo quy tắc nghiêm ngặt. Không chấp nhận URL do client tự truyền chỉ vì URL có vẻ thuộc domain hợp lệ. Tránh wildcard quá rộng, redirect trung gian không được kiểm soát và endpoint có thể chuyển tiếp tới domain tùy ý.

Ứng dụng cũng phải kiểm tra callback đến đúng scheme/host/path dự kiến. Không phân tích callback bằng cách tìm chuỗi con trong URL; cần dùng bộ phân tích URL và so khớp từng thành phần.

## 5. Xác minh kết quả OIDC và dùng đúng token

OAuth 2.0 giải quyết ủy quyền truy cập. OIDC bổ sung lớp xác thực người dùng. Một native app dùng OIDC thường yêu cầu scope `openid` và nhận ID token cùng access token theo response của authorization server.

### 5.1. ID token

ID token là chứng thực về sự kiện xác thực người dùng dành cho client OIDC. Client cần xác minh ID token theo quy tắc OIDC, gồm:

- Chữ ký hợp lệ theo khóa và thuật toán được tin cậy của issuer.
- `iss` khớp chính xác issuer đã cấu hình.
- `aud` chứa client ID của ứng dụng.
- `exp` còn hiệu lực; kiểm tra các claim thời gian khác theo quy tắc giao thức.
- `nonce` khớp với giá trị đã gửi trong authorization request.
- Các điều kiện bổ sung theo profile, chẳng hạn `azp` khi có nhiều audience.

Không chỉ giải mã payload rồi tin claim. Nếu dùng thư viện OIDC đã được kiểm chứng, cấu hình issuer và client ID đúng, đồng thời không bỏ qua bước xác minh.

ID token giúp client xác định phiên đăng nhập theo OIDC. Nó không phải bearer credential dành cho API tài nguyên. Không gửi ID token thay access token khi gọi API.

### 5.2. Access token

Access token được cấp để gọi resource server. API phải xác minh token theo cơ chế mà authorization server quy định, kiểm tra audience, thời hạn, scope và các chính sách quyền trên tài nguyên.

Access token có thể là JWT hoặc opaque token. Client không nên tự suy đoán nội dung hoặc quyền từ token chỉ vì nó có dạng JWT. Client coi token là dữ liệu nhạy cảm và dùng đúng API, đúng mục đích đã được cấp.

### 5.3. Refresh token

Nếu authorization server cấp refresh token cho native app, ứng dụng dùng nó để xin access token mới mà không yêu cầu người dùng đăng nhập lại trong mọi lần hết hạn access token. Refresh token có giá trị cao vì có thể kéo dài phiên; phải lưu bảo mật và chỉ gửi tới token endpoint của issuer.

Authorization server có thể áp dụng refresh token rotation: mỗi lần sử dụng refresh token, server cấp token mới và vô hiệu hóa token cũ. Nếu token cũ bị dùng lại, server có thể phát hiện khả năng token đã bị đánh cắp và thu hồi chuỗi token hoặc phiên liên quan.

Không phải client nào cũng được cấp refresh token. Việc cấp phụ thuộc chính sách của authorization server, mức độ tin cậy và khả năng bảo vệ token trên thiết bị.

## 6. Lưu token an toàn trên thiết bị

Token là bearer credential trong nhiều cấu hình OAuth: ai có token có thể sử dụng nó trong phạm vi token cho phép. Vì vậy, cách lưu token có ảnh hưởng lớn đến bảo mật phiên.

### 6.1. Dùng kho lưu trữ bảo mật của hệ điều hành

Ưu tiên cơ chế lưu trữ bí mật được hệ điều hành bảo vệ:

- iOS: Keychain với thuộc tính accessibility phù hợp và chính sách đồng bộ/backup có chủ đích.
- Android: Android Keystore để bảo vệ khóa mã hóa; ứng dụng có thể mã hóa dữ liệu token rồi lưu ciphertext trong vùng lưu trữ riêng.
- Nền tảng khác: dùng secure storage được hệ điều hành cung cấp và đánh giá chính sách bảo vệ, backup, đồng bộ.

Không lưu token dạng rõ trong file thông thường, SharedPreferences không mã hóa, cơ sở dữ liệu không bảo vệ, log, analytics hoặc clipboard. Không nhúng token cố định vào mã nguồn hoặc tài nguyên ứng dụng.

Cần chọn chính sách lưu trữ phù hợp với trải nghiệm và mức rủi ro. Ví dụ, dữ liệu nhạy cảm có thể chỉ cho phép truy cập khi thiết bị đã mở khóa. Nếu dùng sinh trắc học hoặc mã khóa thiết bị để bảo vệ thao tác truy cập token, hãy xác định rõ khi nào yêu cầu xác thực lại.

### 6.2. Giảm thời gian token tồn tại trong bộ nhớ

Ứng dụng nên giữ token trong bộ nhớ khi có thể, giới hạn phạm vi nơi token được sử dụng và xóa tham chiếu khi đăng xuất hoặc phiên bị thu hồi. Không đưa token vào URL, deep link, crash report hay thông báo.

Không ghi toàn bộ authorization response hoặc token response trong log debug. Khi cần điều tra lỗi, chỉ ghi mã giao dịch không nhạy cảm, loại lỗi và thời điểm; che hoặc loại bỏ code, verifier, access token, ID token và refresh token.

### 6.3. Hiểu giới hạn của thiết bị bị chiếm quyền

Secure storage làm tăng khả năng bảo vệ token khi ứng dụng không chạy, nhưng không thể đảm bảo an toàn tuyệt đối khi thiết bị đã bị root/jailbreak, malware có quyền cao hoặc tiến trình ứng dụng bị kiểm soát. Khi ứng dụng đang sử dụng token, dữ liệu có thể xuất hiện trong bộ nhớ.

Có thể dùng device integrity hoặc app attestation như tín hiệu rủi ro để quyết định mức truy cập, nhưng không nên coi chúng là bằng chứng tuyệt đối rằng thiết bị an toàn hoặc người dùng hợp lệ. Authorization server và API vẫn cần kiểm tra token, quyền và hành vi theo chính sách.

## 7. Làm mới, hết hạn và thu hồi phiên

Ứng dụng di động thường chạy lâu dài, chuyển nền, bị hệ điều hành tạm dừng và có thể mất kết nối. Quản lý phiên cần xử lý các trạng thái này mà không làm lộ refresh token hoặc tạo nhiều giao dịch đổi token đồng thời.

### 7.1. Làm mới access token

Khi access token sắp hết hạn hoặc API trả lỗi token hết hạn theo hợp đồng, ứng dụng có thể dùng refresh token để gọi token endpoint. Nên:

- Chỉ gửi refresh token qua TLS tới token endpoint đã cấu hình.
- Tuân thủ refresh token rotation nếu authorization server hỗ trợ hoặc yêu cầu.
- Lưu token mới vào secure storage trước khi bỏ token cũ theo thứ tự an toàn.
- Đồng bộ các yêu cầu refresh để nhiều request đồng thời không dùng lại một refresh token đã bị xoay vòng.
- Nếu refresh thất bại do token hết hạn, bị thu hồi hoặc không còn hợp lệ, xóa trạng thái phiên cục bộ và yêu cầu đăng nhập lại.

Không thử refresh vô hạn khi server trả lỗi xác thực. Phân biệt lỗi mạng tạm thời với lỗi token bị thu hồi để tránh vòng lặp và tránh tiếp tục dùng credential không còn hợp lệ.

### 7.2. Đăng xuất

Đăng xuất trên mobile có thể gồm nhiều lớp:

1. Xóa access token, ID token và refresh token khỏi secure storage và bộ nhớ ứng dụng.
2. Gọi token revocation endpoint nếu authorization server cung cấp và chính sách yêu cầu thu hồi refresh token.
3. Nếu cần đăng xuất cả phiên SSO tại nhà cung cấp danh tính, thực hiện luồng OIDC logout phù hợp qua external user-agent.
4. Xóa trạng thái đăng nhập cục bộ, dữ liệu người dùng nhạy cảm được cache và các tác vụ nền còn gắn với phiên.

Xóa token ở thiết bị chỉ kết thúc khả năng ứng dụng dùng credential đã lưu tại thiết bị đó. Nó không nhất thiết kết thúc phiên SSO trong trình duyệt hoặc thu hồi token đã bị sao chép trước đó. Thu hồi token và đăng xuất nhà cung cấp danh tính là các thao tác riêng, cần được thiết kế theo yêu cầu sản phẩm.

### 7.3. Mất thiết bị hoặc nghi ngờ token bị lộ

Nếu thiết bị bị mất hoặc nghi ngờ refresh token bị lộ:

- Dùng cơ chế quản trị tài khoản hoặc authorization server để thu hồi phiên/refresh token liên quan.
- Nếu hệ thống hỗ trợ, yêu cầu đăng xuất các phiên hoặc thiết bị cụ thể.
- Theo dõi sự kiện refresh token reuse và các dấu hiệu sử dụng bất thường.
- Đánh giá thời hạn access token và khả năng thu hồi của API.
- Hướng dẫn người dùng đăng nhập lại trên thiết bị tin cậy và thay đổi thông tin xác thực khi cần.

Không thể bảo đảm thu hồi tức thời mọi access token JWT đã phát hành nếu resource server chỉ xác minh chữ ký cục bộ và không có cơ chế kiểm tra trạng thái bổ sung. Cần thiết kế thời hạn token, introspection, denylist hoặc cơ chế thu hồi phù hợp với mức rủi ro.

## 8. Những lỗi thường gặp trong native OAuth/OIDC

### Nhúng client secret trong ứng dụng

**Lỗi:** Đưa một client secret chung vào binary rồi dùng nó trong token request.

**Rủi ro:** Secret có thể bị trích xuất và dùng để giả mạo client trên các thiết bị khác.

**Cách sửa:** Đăng ký native app là public client. Dùng Authorization Code Flow với PKCE và không dựa vào secret nhúng để xác thực client.

### Dùng WebView nhúng để đăng nhập

**Lỗi:** Tự mở trang đăng nhập trong WebView do ứng dụng kiểm soát.

**Rủi ro:** Ứng dụng có thể quan sát thông tin xác thực, làm suy yếu nhận diện origin và phá vỡ ranh giới tin cậy của external user-agent.

**Cách sửa:** Dùng trình duyệt hệ thống hoặc API xác thực của nền tảng dựa trên external user-agent.

### Dùng Implicit Flow cho ứng dụng native

**Lỗi:** Yêu cầu access token trực tiếp trong redirect response.

**Rủi ro:** Token đi qua URI callback và có thể lộ trong lịch sử, log hoặc thành phần xử lý deep link.

**Cách sửa:** Dùng Authorization Code Flow với PKCE. Authorization code có thời hạn ngắn và chỉ đổi được khi có verifier.

### Bỏ PKCE hoặc dùng verifier cố định

**Lỗi:** Không gửi code challenge, dùng `plain` khi có thể dùng S256, hoặc tái sử dụng verifier giữa nhiều giao dịch.

**Rủi ro:** Authorization code dễ bị chiếm và đổi hơn; các giao dịch không được ràng buộc độc lập.

**Cách sửa:** Tạo verifier ngẫu nhiên mới cho mỗi giao dịch, gửi challenge S256 và giữ verifier riêng cho giao dịch đó.

### Không kiểm tra state hoặc nonce

**Lỗi:** Ứng dụng chấp nhận callback bất kỳ hoặc ID token không gắn với giao dịch hiện tại.

**Rủi ro:** Response có thể bị chèn vào giao dịch khác hoặc token cũ bị phát lại theo ngữ cảnh không mong đợi.

**Cách sửa:** So khớp state trong authorization response; với OIDC, kiểm tra nonce trong ID token và thực hiện đầy đủ xác minh token.

### Redirect URI quá rộng hoặc dễ bị chiếm

**Lỗi:** Đăng ký wildcard hoặc custom scheme chung chung và không kiểm tra callback.

**Rủi ro:** Ứng dụng khác có thể nhận authorization response.

**Cách sửa:** Ưu tiên claimed HTTPS redirect đã xác minh; đăng ký URI chính xác, kiểm tra callback và luôn dùng PKCE.

### Lưu token dạng rõ

**Lỗi:** Ghi refresh token vào file, preferences hoặc log.

**Rủi ro:** Token có thể bị lấy qua backup, malware, log hoặc công cụ chẩn đoán.

**Cách sửa:** Dùng secure storage của hệ điều hành, hạn chế token trong bộ nhớ và không ghi credential vào log.

### Dùng ID token để gọi API

**Lỗi:** Gửi ID token làm bearer token tới resource server.

**Rủi ro:** Token có audience và mục đích dành cho client OIDC, không phải API tài nguyên.

**Cách sửa:** Gửi access token dành cho audience của API; resource server xác minh token và scope.

### Bỏ qua refresh token rotation và thu hồi

**Lỗi:** Lưu một refresh token dài hạn và tiếp tục dùng ngay cả sau khi có dấu hiệu bị lộ.

**Rủi ro:** Người chiếm token có thể duy trì quyền truy cập lâu dài.

**Cách sửa:** Tuân thủ rotation, phát hiện reuse, thu hồi phiên khi cần và giới hạn thời gian token.

## 9. Checklist triển khai

Trước khi phát hành ứng dụng native dùng OAuth/OIDC, nhóm phát triển nên xác nhận:

| Khu vực | Câu hỏi kiểm tra |
|---|---|
| Client registration | Native app được đăng ký là public client? Client ID được coi là định danh công khai? |
| Grant | Dùng Authorization Code Flow với PKCE S256? |
| User-agent | Đăng nhập qua external user-agent hoặc API xác thực của nền tảng? |
| Request | Mỗi giao dịch có verifier, state và nonce riêng khi dùng OIDC? |
| Redirect | Redirect URI chính xác và được liên kết với ứng dụng bằng cơ chế nền tảng phù hợp? |
| Callback | Kiểm tra state, xử lý lỗi, giới hạn tham số và không ghi code vào log? |
| Token validation | ID token được xác minh theo OIDC; API xác minh access token theo audience và issuer? |
| Storage | Token được bảo vệ bằng secure storage, không nằm trong log hoặc backup không mong muốn? |
| Refresh | Có xử lý rotation, đồng bộ refresh và lỗi token bị thu hồi? |
| Logout | Xóa token cục bộ, thu hồi refresh token khi phù hợp và xử lý SSO logout theo yêu cầu? |
| Incident | Có quy trình thu hồi phiên khi mất thiết bị hoặc nghi ngờ token bị lộ? |

Các kiểm thử bảo mật nên bao gồm:

1. Authorization code bị ứng dụng khác chặn nhưng không có verifier.
2. Callback có state không khớp hoặc thiếu state.
3. ID token có issuer, audience, thời hạn hoặc nonce sai.
4. Redirect URI khác giá trị đã đăng ký.
5. Custom scheme bị ứng dụng khác đăng ký trùng.
6. Authorization server xoay vòng khóa ký.
7. Refresh token cũ bị dùng lại sau rotation.
8. Token không xuất hiện trong log, crash report, URL hoặc backup không được bảo vệ.
9. Access token hết hạn và refresh token đã bị thu hồi.
10. API từ chối ID token được gửi thay access token.

## 10. Tình huống thực tế

Một công ty phát hành ứng dụng di động cho phép nhân viên xem báo cáo và phê duyệt yêu cầu. Phiên bản đầu tiên nhúng client secret dùng chung vào ứng dụng, mở trang đăng nhập trong WebView và lưu refresh token trong vùng preferences thông thường. Nhóm cho rằng secret đã được obfuscate nên không thể lấy ra.

Trong một đợt đánh giá, nhóm nhận ra binary có thể bị phân tích và WebView làm ứng dụng trở thành một phần của bề mặt thu thập thông tin xác thực. Refresh token cũng không được bảo vệ ở mức phù hợp với dữ liệu nhạy cảm. Nếu một thiết bị bị chiếm quyền, token có thể bị lấy và dùng để duy trì phiên.

Nhóm thiết kế lại luồng:

- Đăng ký ứng dụng là public client và loại bỏ client secret nhúng.
- Dùng Authorization Code Flow với PKCE S256, tạo verifier riêng cho mỗi lần đăng nhập.
- Mở authorization URL trong trình duyệt hệ thống.
- Dùng claimed HTTPS app link đã xác minh làm redirect URI.
- Kiểm tra state và xác minh ID token theo issuer, audience, thời hạn và nonce.
- Lưu refresh token trong secure storage của hệ điều hành; access token có thời hạn ngắn và chỉ dùng cho API tương ứng.
- Tuân thủ refresh token rotation, xử lý reuse và cung cấp khả năng thu hồi phiên khi thiết bị mất.

Khi nhân viên phê duyệt yêu cầu, ứng dụng gửi access token tới API. API tự xác minh token, kiểm tra scope và quyền của nhân viên trên yêu cầu cụ thể. Ứng dụng không tự quyết định quyền chỉ từ một claim chưa được xác minh hoặc từ trạng thái giao diện.

## 11. Tự kiểm tra

**Tình huống 1:** Có thể nhúng client secret vào ứng dụng Android hoặc iOS nếu đã obfuscate binary không?

Không. Người dùng hoặc phần mềm có quyền kiểm tra ứng dụng có thể phân tích binary hoặc bộ nhớ để trích xuất secret. Native app là public client; obfuscation không biến secret nhúng thành bí mật phía server.

**Tình huống 2:** Một ứng dụng khác chặn được authorization code từ custom URI scheme. Ứng dụng đó có đổi code lấy token được không?

Không nếu luồng được triển khai đúng với PKCE và ứng dụng chặn code không có code_verifier của giao dịch ban đầu. Authorization server sẽ từ chối token request không chứng minh được verifier tương ứng.

**Tình huống 3:** Vì sao native app nên mở trình duyệt hệ thống thay cho WebView nhúng?

External user-agent giữ trang xác thực trong ranh giới trình duyệt do hệ điều hành quản lý, giúp người dùng nhận biết domain và tận dụng phiên SSO. WebView do ứng dụng kiểm soát có thể quan sát hoặc can thiệp vào nội dung đăng nhập.

**Tình huống 4:** API có thể nhận ID token vì ID token đã được ký hợp lệ không?

Không. ID token dành cho client OIDC và có audience tương ứng với client. API tài nguyên cần access token được phát hành cho audience của API và tự xác minh token.

**Tình huống 5:** Người dùng xóa ứng dụng khỏi thiết bị. Điều đó có bảo đảm refresh token đã bị thu hồi không?

Không. Xóa ứng dụng có thể xóa dữ liệu cục bộ theo cơ chế hệ điều hành, nhưng authorization server không nhất thiết nhận được yêu cầu thu hồi. Muốn kết thúc phiên phía server cần dùng cơ chế revocation hoặc quản trị phiên phù hợp.

## 12. Nguyên tắc cần ghi nhớ

- Native app là public client vì không thể giữ bí mật dùng chung trong binary được phân phối tới thiết bị người dùng.
- Dùng Authorization Code Flow với PKCE S256 và external user-agent.
- Tạo verifier, state và nonce riêng cho từng giao dịch; xác minh callback và ID token.
- Ưu tiên redirect URI HTTPS được liên kết và xác minh với ứng dụng; đăng ký URI chính xác.
- Dùng ID token cho xác thực client OIDC và access token cho API tài nguyên.
- Bảo vệ refresh token bằng secure storage của hệ điều hành, hạn chế log và tuân thủ rotation/revocation.
- Xác minh token và phân quyền ở API cho mọi request; trạng thái giao diện không phải bằng chứng quyền.

