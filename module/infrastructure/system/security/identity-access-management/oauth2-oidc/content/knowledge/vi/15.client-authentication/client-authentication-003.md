# Private_key_jwt và client assertion

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, sau đó tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này giải thích cách một OAuth client chứng minh danh tính với authorization server bằng phương thức **private_key_jwt**. Client tạo một JWT assertion, ký bằng private key mà client kiểm soát, rồi gửi assertion tới token endpoint. Authorization server dùng public key đã đăng ký cho client để xác minh chữ ký và kiểm tra các claim bắt buộc.

Phương thức này thường phù hợp với confidential client có khả năng bảo vệ khóa ký, chẳng hạn backend của ứng dụng hoặc workload chạy trong môi trường được kiểm soát. Một private key được nhúng cố định trong SPA hoặc binary mobile không trở nên bí mật chỉ vì nó được gọi là private key. Public client không có nơi lưu khóa dùng chung đáng tin cậy chỉ bằng cách đóng gói khóa vào ứng dụng.

Sau bài học, người học có thể:

- Giải thích client authentication và vị trí của nó trong OAuth 2.0/OIDC.
- Mô tả private_key_jwt và cấu trúc của client assertion.
- Xác định ý nghĩa của iss, sub, aud, exp, iat và jti.
- Phân biệt client assertion với JWT bearer authorization grant.
- Thiết kế kiểm tra chữ ký, audience, thời hạn và chống replay.
- Quản lý public key, JWKS, kid và vòng đời khóa ký.
- Nhận diện các lỗi như dùng sai audience, chấp nhận thuật toán tùy ý, tái sử dụng assertion hoặc làm lộ private key.

Phạm vi là giao thức và kiến trúc bảo mật tổng quát; không phụ thuộc Java, Spring Security hay framework cụ thể.

## 2. Client authentication là gì?

OAuth 2.0 phân biệt client với resource owner. Client là ứng dụng yêu cầu authorization server cấp token để truy cập resource. Khi client cần chứng minh danh tính của chính nó, nó thực hiện **client authentication** theo phương thức đã đăng ký.

Client authentication không phải user authentication:

- **User authentication:** xác minh người dùng là ai, thường diễn ra tại authorization endpoint hoặc OpenID Provider.
- **Client authentication:** xác minh ứng dụng nào đang gửi yêu cầu tới authorization server.
- **Authorization:** quyết định client hoặc user được phép làm gì với resource.

Ví dụ, một backend đổi authorization code lấy token. Authorization code gắn với lần cấp quyền của người dùng; client authentication chứng minh backend nào đang thực hiện việc đổi code. Hai kiểm tra có mục đích khác nhau và không thay thế nhau.

Client authentication thường diễn ra tại token endpoint, tùy grant và chính sách của authorization server. Một số phương thức phổ biến:

| Phương thức | Cách client chứng minh danh tính | Điểm cần lưu ý |
|---|---|---|
| client_secret_basic | Gửi client ID và client secret qua HTTP Basic trên TLS | Secret dùng chung phải được bảo vệ và xoay vòng |
| client_secret_post | Gửi client ID và secret trong form body | Dễ lộ qua log/body capture; thường nên tránh nếu có phương thức phù hợp hơn |
| client_secret_jwt | Ký client assertion bằng secret đối xứng đã chia sẻ | Cả hai bên phải bảo vệ shared secret; thuật toán và cách dùng khóa phải được giới hạn |
| private_key_jwt | Ký client assertion bằng private key; server xác minh bằng public key đã đăng ký | Không cần gửi private key; cần bảo vệ và quản lý khóa ký |
| tls_client_auth / self_signed_tls_client_auth | Xác thực client bằng chứng thư TLS theo cấu hình | Cần quản lý chứng thư và binding với client |
| none | Client không xác thực bằng secret/key tại token endpoint | Thường dùng cho public client; phải dựa vào các biện pháp phù hợp như PKCE và redirect URI chính xác |

Authorization server và client phải thống nhất phương thức qua client registration hoặc cấu hình tin cậy. Client không được tự ý đổi phương thức chỉ bằng cách gửi một tham số khác trong request.

## 3. private_key_jwt hoạt động như thế nào?

private_key_jwt là phương thức client authentication trong đó client tạo JWT assertion và ký bằng private key. Authorization server có public key tương ứng đã được đăng ký hoặc lấy từ JWKS URI tin cậy của client.

Quy trình khái quát:

1. Khi đăng ký client, client cung cấp public key hoặc JWKS URI theo quy trình được authorization server chấp thuận.
2. Authorization server lưu liên kết giữa client ID và tập public key/thuộc tính khóa được phép.
3. Khi cần xác thực tại token endpoint, client tạo JWT assertion có các claim nhận diện client và ràng buộc assertion với authorization server.
4. Client ký JWT bằng private key tương ứng.
5. Client gửi assertion trong token request cùng client ID và client_assertion_type.
6. Authorization server tìm public key đã đăng ký cho client, xác minh chữ ký và kiểm tra claim, thời hạn, audience, replay.
7. Nếu mọi kiểm tra hợp lệ, authorization server tiếp tục xử lý grant request; nếu không, từ chối yêu cầu.

Sơ đồ luồng:

    Client backend                    Authorization server
         |                                      |
         |-- Tạo JWT assertion                  |
         |   iss = client_id                    |
         |   sub = client_id                    |
         |   aud = token endpoint                |
         |   exp, iat, jti                       |
         |                                      |
         |-- Ký bằng private key                |
         |                                      |
         |-- POST /token ---------------------->|
         |   client_id                           |
         |   client_assertion_type               |
         |   client_assertion                    |
         |                                      |
         |                         Lấy public key đã đăng ký
         |                         Xác minh chữ ký và claims
         |                         Kiểm tra replay và thời hạn
         |                                      |
         |<-- Token response hoặc lỗi ----------|

Private key không được gửi trong token request. Authorization server chỉ cần public key đã đăng ký để xác minh chữ ký. Việc client chứng minh đang giữ private key tương ứng là bằng chứng xác thực client theo phương thức này.

## 4. Client assertion là gì?

Client assertion là JWT được dùng như một bằng chứng xác thực client trong token request. Trong phương thức private_key_jwt, assertion được ký bằng private key của client. OAuth 2.0 JWT Profile (RFC 7523) quy định cách sử dụng JWT để client authentication; OIDC Core cũng mô tả private_key_jwt trong phần Client Authentication.

Client assertion không phải ID token, access token hay authorization code:

- ID token là assertion về kết quả xác thực người dùng, dành cho OIDC client.
- Access token là credential dành cho resource server.
- Authorization code là mã dùng một lần để đổi lấy token.
- Client assertion chứng minh client đang gửi yêu cầu tới authorization server.

Assertion nên có thời hạn ngắn, audience chính xác và định danh duy nhất để hạn chế khả năng bị phát lại. Tạo assertion mới cho từng token request thay vì tái sử dụng một JWT trong nhiều giao dịch.

## 5. Các claim trong client assertion

Các claim thường dùng theo profile:

| Claim | Ý nghĩa | Quy tắc xử lý |
|---|---|---|
| iss | Issuer của assertion | Với client authentication, thường là client_id |
| sub | Subject của assertion | Phải nhận diện đúng client; thường bằng client_id |
| aud | Audience của assertion | Phải khớp audience mà authorization server yêu cầu, thường là token endpoint URL |
| exp | Thời điểm assertion hết hạn | Phải nằm trong tương lai và có thời hạn ngắn |
| iat | Thời điểm assertion được tạo | Hỗ trợ kiểm tra độ mới nếu profile/policy yêu cầu |
| jti | JWT ID duy nhất | Nên duy nhất cho từng assertion; server có thể lưu để chống replay |
| nbf | Không hợp lệ trước thời điểm này | Chỉ dùng khi cần và phải xử lý clock skew có giới hạn |

### 5.1. iss và sub

Trong client authentication, iss và sub thường đều mang client_id. Chúng xác định client đang khẳng định danh tính nào. Authorization server phải đối chiếu chúng với client registration; không chấp nhận một client assertion có subject tùy ý.

Không lấy client_id từ một claim chưa xác minh để tự động tin assertion. Server xác định client record theo request/configuration, sau đó xác minh rằng iss và sub trong assertion khớp quy tắc của client đó.

### 5.2. aud

Audience ràng buộc assertion với bên nhận dự kiến. Trong OIDC private_key_jwt, audience thường là URL token endpoint. Một số profile hoặc triển khai có thể quy định audience là identifier khác của authorization server; client phải theo chính xác metadata và hợp đồng của server.

Không tự đoán audience, không dùng issuer URL thay token endpoint URL nếu server yêu cầu token endpoint, và không chấp nhận mọi audience chỉ vì chữ ký đúng. So sánh audience theo quy tắc của profile, bao gồm dạng chuỗi hoặc mảng nếu được hỗ trợ.

### 5.3. exp và iat

exp giới hạn khoảng thời gian assertion được chấp nhận. Assertion nên sống trong thời gian ngắn đủ để hoàn thành request, thay vì dùng như credential dài hạn. iat giúp server đánh giá assertion có mới hay không.

Server cần áp dụng clock skew nhỏ, có giới hạn và đồng bộ đồng hồ. Không nên chấp nhận assertion hết hạn chỉ vì client và server có thời gian lệch lớn; cần vận hành NTP hoặc cơ chế đồng bộ thời gian phù hợp.

### 5.4. jti và chống replay

jti là định danh duy nhất của JWT. Authorization server có thể lưu dấu các jti đã dùng trong khoảng thời gian assertion còn hiệu lực. Nếu nhận lại cùng jti trong phạm vi chống replay, server từ chối request.

Chỉ thêm jti vào JWT mà server không kiểm tra hoặc không lưu trạng thái thì chưa tạo được replay prevention. Cần:

- Client sinh jti ngẫu nhiên, không tái sử dụng.
- Server kiểm tra jti chưa xuất hiện trong phạm vi issuer/client và cửa sổ thời gian.
- Việc kiểm tra và ghi nhận jti phải nguyên tử để ngăn hai request đồng thời cùng được chấp nhận.
- Dữ liệu chống replay được giữ ít nhất tới khi assertion chắc chắn hết hiệu lực, có tính đến clock skew.

## 6. Ví dụ client assertion

Ví dụ header và payload sau chỉ minh họa cấu trúc. Các giá trị thời gian, client ID, audience, thuật toán và key ID phải được thay bằng cấu hình thật đã đăng ký.

Header:

    {
      "alg": "PS256",
      "kid": "client-signing-key-2026-01"
    }

Payload:

    {
      "iss": "orders-backend",
      "sub": "orders-backend",
      "aud": "https://as.example.com/oauth2/token",
      "iat": 1796382000,
      "exp": 1796382060,
      "jti": "unique-random-assertion-id"
    }

Client ký phần header và payload bằng private key được quản lý an toàn. JWT hoàn chỉnh có dạng ba phần Base64url được phân tách bằng dấu chấm khi dùng JWS compact serialization.

Token request minh họa:

    POST /oauth2/token HTTP/1.1
    Host: as.example.com
    Content-Type: application/x-www-form-urlencoded

    grant_type=authorization_code
    &code=AUTHORIZATION_CODE
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
    &client_id=orders-backend
    &code_verifier=PKCE_CODE_VERIFIER
    &client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer
    &client_assertion=SIGNED_CLIENT_ASSERTION

Trong ví dụ:

- grant_type cho biết grant đang được xử lý.
- code là authorization code.
- code_verifier ràng buộc với PKCE transaction.
- client_assertion_type xác định assertion được dùng cho client authentication.
- client_assertion là JWT đã ký.

Các tham số này phục vụ những mục đích riêng. PKCE chứng minh bên đổi code có verifier tương ứng với code challenge; client assertion xác thực ứng dụng. Có thể cần cả hai trong cùng một request.

## 7. Phân biệt client assertion và JWT bearer authorization grant

Đây là hai cách dùng JWT dễ bị nhầm vì đều gửi một JWT tới token endpoint và cùng được mô tả trong RFC 7523.

| Tiêu chí | JWT client authentication | JWT bearer authorization grant |
|---|---|---|
| Mục đích | Xác thực ứng dụng đang gọi token endpoint | Dùng JWT như một authorization grant để yêu cầu token |
| Tham số | client_assertion_type và client_assertion | grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer và assertion |
| Câu hỏi được trả lời | Client nào đang gửi request? | JWT này đại diện cho grant/ủy quyền nào? |
| Vai trò | Xác thực client | Cung cấp căn cứ cấp quyền/token |
| Phần quy định trong RFC 7523 | Section 2.2 | Section 2.1 |

Ví dụ request có JWT bearer authorization grant:

    grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer
    &assertion=SIGNED_GRANT_ASSERTION

Ví dụ request dùng private_key_jwt để xác thực client:

    client_id=orders-backend
    &client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
    &client_assertion=SIGNED_CLIENT_ASSERTION

Một request có thể cần cả grant và client authentication, nếu authorization server hỗ trợ và chính sách yêu cầu. Khi đó mỗi assertion phải có mục đích, audience, subject và quy tắc xác minh riêng. Không dùng cùng một JWT cho cả hai vai trò chỉ vì nó có chữ ký hợp lệ.

## 8. Đăng ký public key và JWKS

Authorization server cần biết public key nào thuộc về client. Có hai cách triển khai phổ biến:

- Client cung cấp public key trong quy trình đăng ký được kiểm soát.
- Client đăng ký một jwks_uri HTTPS để authorization server lấy JWKS chứa public key.

JWKS là JSON Web Key Set, một tập các public JWK. Mỗi JWK có thể có kid để nhận diện khóa. kid là gợi ý chọn khóa trong tập khóa đã tin cậy; nó không phải bằng chứng rằng khóa hoặc issuer đáng tin.

Trong client metadata, phương thức xác thực token endpoint thường được khai báo bằng token_endpoint_auth_method với giá trị private_key_jwt. Nếu dùng JWKS URI, jwks_uri trỏ tới tập public key của client. Thuật toán ký được phép cần được thống nhất theo metadata và cấu hình mà authorization server hỗ trợ; không để client tự chọn thuật toán mới trong từng request.

### 8.1. Ràng buộc key với client

Authorization server phải liên kết tập public key với đúng client registration. Không tìm khóa theo kid toàn cục mà không giới hạn client, issuer hoặc trust domain. Nếu nhiều client vô tình dùng cùng kid, server vẫn phải chọn khóa từ đúng tập đã đăng ký cho client đang xác thực.

Không cho JWT tự chỉ định một URL khóa tùy ý qua jku hoặc x5u rồi server tự tải về để xác minh. Cách đó có thể biến xác minh JWT thành SSRF hoặc cho kẻ tấn công tự cung cấp khóa. Nguồn khóa phải đến từ registration/metadata đã được tin cậy.

### 8.2. Chọn thuật toán

Client và authorization server phải thống nhất danh sách thuật toán chữ ký được phép. Server cần:

- Dùng allowlist thuật toán theo client/profile.
- Từ chối alg=none và thuật toán không được cấu hình.
- Kiểm tra loại khóa và thuật toán tương thích.
- Không tự động đổi cách diễn giải public key thành shared secret.
- Không cho header JWT tự quyết định chính sách mật mã.

PS256, ES256 hoặc thuật toán khác có thể được dùng nếu cả client và server hỗ trợ và chính sách bảo mật cho phép. Ví dụ trong bài không phải yêu cầu mọi hệ thống phải chọn cùng một thuật toán.

### 8.3. Key usage và phân tách mục đích

Nên phân tách khóa ký client assertion khỏi khóa dùng cho các mục đích khác khi mô hình đe dọa hoặc chính sách vận hành yêu cầu. Ít nhất phải quản lý rõ thuật toán, key ID, client registration, thời gian hiệu lực và mục đích của từng khóa.

Không tái sử dụng private key ký client assertion làm khóa mã hóa dữ liệu hoặc ký artifact không liên quan nếu không có đánh giá rủi ro. Tách khóa giúp giảm ảnh hưởng khi một hệ thống hoặc quy trình bị xâm nhập.

## 9. Bảo vệ private key

Private key là bí mật cốt lõi của private_key_jwt. Nếu kẻ tấn công lấy được khóa, họ có thể tạo assertion giả mạo client cho tới khi khóa bị thu hồi hoặc registration được cập nhật.

Biện pháp bảo vệ:

- Ưu tiên HSM, KMS hoặc dịch vụ ký tập trung có kiểm soát quyền truy cập khi môi trường hỗ trợ.
- Nếu lưu trong file hoặc secret store, giới hạn quyền đọc, mã hóa khi lưu và kiểm soát backup.
- Không đưa private key vào source code, image/container layer, package client, repository, log hoặc biến cấu hình dễ bị lộ.
- Giới hạn workload/identity nào được phép gọi thao tác ký.
- Theo dõi việc sử dụng khóa và cảnh báo bất thường.
- Có quy trình xoay vòng, thu hồi và xử lý sự cố khi khóa bị lộ.
- Tránh tạo bản sao khóa không cần thiết trên nhiều máy hoặc môi trường.

Không nhầm việc mã hóa file khóa với việc bảo vệ toàn bộ quy trình. Nếu mật khẩu giải mã, quyền gọi KMS hoặc máy chạy client bị chiếm quyền, kẻ tấn công vẫn có thể sử dụng khóa.

## 10. Xoay vòng và thu hồi khóa

Khóa cần có vòng đời được quản lý. Một quy trình rotation thường gồm:

1. Tạo cặp khóa mới trong môi trường bảo vệ.
2. Đăng public key mới hoặc cập nhật JWKS của client.
3. Đợi authorization server nhận được key set mới theo quy trình refresh/cache của nó.
4. Client bắt đầu ký assertion bằng private key mới và kid mới.
5. Duy trì public key cũ trong khoảng chuyển tiếp ngắn nếu cần hỗ trợ request đang bay.
6. Xác nhận không còn request hợp lệ cần khóa cũ.
7. Gỡ public key cũ khỏi registration/JWKS và vô hiệu hóa private key cũ.
8. Ghi audit event và kiểm tra token request sau rotation.

Nếu private key bị lộ:

- Ngừng dùng khóa bị ảnh hưởng.
- Gỡ hoặc vô hiệu hóa public key tương ứng tại authorization server.
- Cấp key pair mới và cập nhật registration.
- Xem xét các token hoặc hoạt động được tạo trong khoảng thời gian bị xâm phạm.
- Thu hồi credential liên quan theo chính sách và thông báo cho bên vận hành.
- Điều tra log mà không sao chép private key hoặc assertion đầy đủ vào báo cáo.

Xóa private key ở một máy không đủ nếu public key vẫn được authorization server tin cậy và kẻ tấn công đã có bản sao private key.

## 11. Kiểm tra phía authorization server

Authorization server không nên chỉ xác minh chữ ký rồi chấp nhận assertion. Bộ kiểm tra cần xác nhận:

1. Client registration tồn tại và đang active.
2. Phương thức xác thực client của registration là private_key_jwt.
3. JWT có cấu trúc hợp lệ và dùng thuật toán nằm trong allowlist.
4. kid chọn được public key thuộc đúng client registration.
5. Chữ ký hợp lệ theo public key đó.
6. iss và sub nhận diện đúng client theo profile.
7. aud khớp audience được server yêu cầu.
8. exp chưa hết hạn; iat/nbf hợp lệ theo chính sách thời gian.
9. jti chưa được sử dụng trong cửa sổ chống replay nếu server triển khai kiểm tra này.
10. Assertion chưa được dùng cho một client hoặc mục đích khác.
11. Request grant, redirect URI, PKCE và các điều kiện khác vẫn hợp lệ độc lập với client authentication.

Nếu một bước thất bại, server từ chối client authentication và không tiếp tục cấp token. Phản hồi bên ngoài nên tuân thủ giao thức và tránh tiết lộ chi tiết giúp dò public key, client registration hoặc trạng thái nội bộ.

## 12. Chống replay và xử lý request đồng thời

Client assertion là bearer-like proof trong khoảng thời gian nó được chấp nhận. Nếu assertion bị lấy cắp từ log, proxy, trace hoặc memory dump, kẻ tấn công có thể thử gửi lại nó.

Giảm rủi ro:

- Dùng TLS cho mọi token request.
- Tạo assertion mới cho mỗi request.
- Dùng exp ngắn và iat hợp lý.
- Dùng jti ngẫu nhiên, không tái sử dụng.
- Server lưu dấu jti đã nhận và từ chối lần dùng lại.
- Gắn assertion với đúng client, audience và token endpoint.
- Không log assertion nguyên vẹn.
- Hạn chế quyền truy cập log, trace, crash dump và hệ thống quan sát.

Chống replay cần xử lý concurrency. Nếu hai request đồng thời gửi cùng assertion, thao tác “kiểm tra chưa tồn tại rồi mới ghi” phải nguyên tử. Nếu không, cả hai request có thể cùng vượt qua kiểm tra.

Không nhầm replay protection của client assertion với PKCE. PKCE ràng buộc authorization code với code_verifier của giao dịch; jti/replay cache bảo vệ assertion client khỏi bị dùng lại.

## 13. private_key_jwt có thay thế mTLS hoặc DPoP không?

private_key_jwt xác thực client tại token endpoint bằng chữ ký JWT. Nó không tự động ràng buộc access token với một private key của client và không tự bảo vệ mọi request tới resource server.

Phân biệt:

| Cơ chế | Bảo vệ chính | Phạm vi |
|---|---|---|
| private_key_jwt | Chứng minh client giữ private key đã đăng ký | Client authentication tại token endpoint |
| Mutual TLS (mTLS) | Chứng minh client có private key của chứng thư TLS khi thiết lập kết nối | Kết nối TLS và có thể dùng để ràng buộc access token theo profile |
| DPoP | Client tạo proof-of-possession theo từng request bằng khóa của client | Ràng buộc request/token theo cơ chế DPoP được hỗ trợ |
| PKCE | Chứng minh bên đổi authorization code có code_verifier phù hợp | Bảo vệ authorization code flow |

Một kiến trúc có thể kết hợp các cơ chế này nếu authorization server và resource server hỗ trợ. Không coi private_key_jwt là bằng chứng rằng mọi API request tiếp theo đều do cùng private key ký.

## 14. Chọn phương thức theo loại client

| Loại client | Khả năng bảo vệ private key | Hướng thiết kế |
|---|---|---|
| Backend web/confidential client | Có thể dùng KMS/HSM, secret manager và kiểm soát workload | private_key_jwt có thể phù hợp nếu authorization server hỗ trợ |
| Service-to-service | Có thể gắn quyền ký với workload identity và môi trường chạy | private_key_jwt hoặc mTLS tùy kiến trúc và chính sách |
| SPA chạy trong browser | Mã chạy ở browser có thể bị người dùng hoặc XSS kiểm tra; khóa tĩnh trong bundle không bí mật | Không nhúng private key dùng chung; dùng public-client flow với PKCE hoặc BFF |
| Mobile/native app | Có thể có secure hardware-backed storage nhưng thiết bị thuộc quyền kiểm soát người dùng và có nhiều bản cài đặt | Dùng public-client flow với PKCE theo mặc định; chỉ thiết kế client key riêng cho từng cài đặt khi có mô hình enrollment, bảo vệ và hỗ trợ rõ ràng |

Không biến public client thành confidential client chỉ bằng cách đặt một file private key trong ứng dụng. Bí mật được đóng gói trong phần mềm phân phối cho người dùng có thể bị trích xuất.

## 15. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Dùng ID token làm client assertion | Nhầm bằng chứng đăng nhập người dùng với xác thực ứng dụng | Tạo assertion riêng theo client authentication profile |
| Dùng access token làm assertion | Nhầm credential của resource server với bằng chứng client tại token endpoint | Dùng đúng loại assertion và audience |
| Dùng cùng JWT cho client auth và JWT bearer grant | Một assertion có thể bị chấp nhận sai mục đích | Tách claim, audience, validator và request parameter |
| Audience quá rộng hoặc không kiểm tra | Assertion bị dùng tại token endpoint khác | So khớp audience theo cấu hình của authorization server |
| Không kiểm tra exp/iat | Assertion cũ có thể tiếp tục được chấp nhận | Thời hạn ngắn và kiểm tra thời gian |
| Không chống replay | Assertion bị đánh cắp có thể bị gửi lại | jti duy nhất và replay cache nguyên tử |
| Chấp nhận alg do JWT tự khai báo | Kẻ tấn công có thể ép dùng thuật toán không an toàn | Allowlist thuật toán theo client registration |
| Tự tải jku/x5u từ header | Rủi ro SSRF hoặc dùng khóa do attacker kiểm soát | Chỉ lấy key từ registration/JWKS URI tin cậy |
| Nhúng private key vào SPA/mobile binary | Khóa có thể bị trích xuất và mạo danh client | Không nhúng khóa dùng chung; dùng public client hoặc BFF |
| Không rotation/thu hồi khóa | Khóa cũ bị lộ tiếp tục được tin cậy | Quy trình rotation, overlap và revoke rõ ràng |
| Ghi assertion hoặc private key vào log | Credential bị lộ qua hệ thống quan sát | Redact, không log credential và giới hạn quyền truy cập |

## 16. Checklist triển khai private_key_jwt

- [ ] Client registration khai báo đúng phương thức private_key_jwt.
- [ ] Authorization server có public key/JWKS đã được liên kết với đúng client.
- [ ] Private key được giữ trong KMS/HSM hoặc secret storage có kiểm soát phù hợp.
- [ ] Không nhúng khóa dùng chung trong SPA, mobile binary, source code hoặc container image.
- [ ] Mỗi assertion được tạo mới cho một token request.
- [ ] iss và sub khớp client_id theo profile.
- [ ] aud khớp chính xác token endpoint/audience đã được server yêu cầu.
- [ ] exp ngắn; iat và nbf được kiểm tra theo clock policy.
- [ ] jti duy nhất và authorization server có chống replay thực sự.
- [ ] Thuật toán ký nằm trong allowlist; kid chỉ chọn khóa trong tập tin cậy của client.
- [ ] Server không tải jku/x5u tùy ý từ JWT header.
- [ ] Assertion không bị dùng nhầm làm ID token, access token hoặc JWT bearer grant.
- [ ] PKCE, redirect URI và grant validation vẫn được kiểm tra độc lập.
- [ ] Có quy trình key rotation, key revocation và ứng phó khi lộ khóa.
- [ ] Log/trace không chứa private key, assertion nguyên vẹn, authorization code hoặc token.
- [ ] Client authentication được phân biệt với user authentication và API authorization.

## 17. Bài tập thực hành

1. Một backend đổi authorization code tại token endpoint. Giải thích vì sao request có thể cần cả code_verifier và client_assertion.
2. Một client assertion có chữ ký hợp lệ nhưng aud trỏ tới token endpoint của authorization server khác. Server hiện tại nên xử lý thế nào?
3. Hai request đồng thời gửi cùng assertion có cùng jti. Mô tả cách replay cache phải hoạt động để chỉ một request được chấp nhận.
4. Một SPA đóng gói private key trong JavaScript bundle và dùng private_key_jwt. Phân tích vì sao cách này không tạo được bí mật client.
5. Một JWT có iss=sub=client_id, exp còn hiệu lực nhưng jti đã được dùng. Giải thích vì sao server vẫn phải từ chối.
6. Phân biệt request dùng client_assertion với request dùng grant_type JWT bearer. Hai JWT đại diện cho đối tượng nào?
7. Đề xuất quy trình rotation khi client có public key cũ trong JWKS và cần chuyển sang key mới mà không làm gián đoạn token request.
8. Một client assertion bị lộ trong trace. Liệt kê các hành động containment, key rotation và kiểm tra log cần thực hiện.

## 18. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Client authentication | Xác minh ứng dụng OAuth đang gửi request |
| private_key_jwt | Phương thức client authentication dùng JWT ký bằng private key |
| Client assertion | JWT được gửi để chứng minh danh tính client |
| iss | Issuer của assertion |
| sub | Subject của assertion |
| aud | Bên nhận assertion |
| exp | Thời điểm assertion hết hạn |
| iat | Thời điểm assertion được tạo |
| jti | Định danh JWT dùng hỗ trợ chống replay |
| JWKS | Tập public key của client hoặc issuer theo cấu hình tin cậy |
| kid | Key ID giúp chọn khóa trong tập khóa đã đăng ký |
| KMS/HSM | Hệ thống quản lý hoặc bảo vệ khóa mật mã |
| JWT bearer grant | Cách dùng JWT làm authorization grant theo RFC 7523 |
| PKCE | Cơ chế ràng buộc authorization code với code_verifier |
| mTLS | TLS xác thực hai chiều |
| DPoP | Cơ chế proof-of-possession cho request/token |

private_key_jwt giúp confidential client chứng minh danh tính với authorization server mà không gửi private key hoặc dùng shared secret trong mỗi request. An toàn của phương thức phụ thuộc vào việc ràng buộc assertion đúng client và token endpoint, kiểm tra đầy đủ claim, chống replay, bảo vệ private key và quản lý vòng đời public key. Chữ ký hợp lệ là điều kiện cần; audience, thời hạn, mục đích và trạng thái client cũng phải hợp lệ.
