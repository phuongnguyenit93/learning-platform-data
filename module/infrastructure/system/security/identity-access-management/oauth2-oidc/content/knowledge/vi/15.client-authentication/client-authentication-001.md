# Client authentication tại token endpoint

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, client OAuth 2.0/OIDC cần chứng minh danh tính của chính ứng dụng khi gọi token endpoint nếu client được đăng ký là loại có khả năng giữ bí mật. Cơ chế này gọi là **client authentication**. Authorization server dùng nó để xác định client đang yêu cầu đổi authorization code, làm mới token hoặc thực hiện một grant khác có yêu cầu xác thực client.

Client authentication là danh tính của ứng dụng, không phải danh tính người dùng. Người dùng được xác thực qua OP trong OIDC; client chứng minh danh tính của phần mềm hoặc workload đang giao tiếp với authorization server. Hai lớp này có thể xuất hiện trong cùng một luồng nhưng giải quyết hai câu hỏi khác nhau.

OAuth 2.0 là framework ủy quyền, còn OpenID Connect bổ sung xác thực danh tính người dùng. Bài học này tập trung vào xác thực client tại token endpoint, cách chọn và vận hành phương thức xác thực, và cách phân biệt nó với PKCE, access token cùng các cơ chế bảo vệ khác. Phạm vi áp dụng chung cho web, SPA, mobile và dịch vụ; không phụ thuộc Java hay Spring Security.

## 1. Client authentication là gì?

Client authentication là quá trình client chứng minh với authorization server rằng request tại token endpoint đến từ client registration tương ứng. Khi client được đăng ký với một phương thức xác thực cụ thể, token endpoint kiểm tra bằng chứng đó trước khi xử lý yêu cầu.

Ví dụ, một ứng dụng web backend đổi authorization code lấy token. Authorization server cần xác định:

- Client nào đã khởi tạo authorization request.
- Client có được phép đổi code đó không.
- Client có dùng đúng phương thức xác thực đã đăng ký không.
- Authorization code có được cấp cho client đó và redirect URI đó không.
- Grant, scope và policy có cho phép phát hành token không.

Client authentication giúp ràng buộc request với client registration. Nó không tự chứng minh người dùng là ai, không tự cấp quyền truy cập API và không thay thế việc kiểm tra authorization code, redirect URI, PKCE hoặc policy cấp token.

## 2. Client ID, client secret và loại client

Khi đăng ký ứng dụng, authorization server cấp một **client_id**. Đây là định danh công khai để phân biệt client trong authorization request và token request. Client ID không phải mật khẩu và không cần được giữ bí mật.

Một **client_secret** là credential bí mật được cấp cho client có khả năng bảo vệ bí mật. Client dùng nó theo phương thức đã đăng ký, ví dụ HTTP Basic hoặc request body. Secret phải được giữ trong môi trường tin cậy và không được nhúng vào ứng dụng phân phối cho người dùng.

OAuth 2.0 thường phân biệt hai loại client:

| Loại client | Khả năng giữ bí mật | Ví dụ | Hướng xử lý |
|---|---|---|---|
| Confidential client | Có môi trường server hoặc thiết bị được quản lý đủ tin cậy để bảo vệ credential | Web backend, API gateway, workload service | Có thể dùng client_secret, private_key_jwt hoặc mTLS theo policy |
| Public client | Không thể giữ credential tĩnh an toàn vì người dùng có thể trích xuất từ phần mềm phân phối | SPA chạy trong trình duyệt, ứng dụng mobile cài trên thiết bị người dùng, desktop app phân phối rộng | Không dựa vào client_secret; dùng Authorization Code + PKCE và các biện pháp phù hợp |

Một ứng dụng native có thể lưu dữ liệu trong secure storage của hệ điều hành, nhưng secret được đóng gói chung trong binary vẫn có thể bị trích xuất hoặc chia sẻ giữa mọi bản cài. Vì vậy, một secret dùng chung trong ứng dụng mobile không biến nó thành confidential client.

## 3. Client authentication diễn ra ở đâu trong Authorization Code Flow?

Trong Authorization Code Flow, browser chuyển người dùng đến authorization endpoint. Client gửi client_id trong authorization request; với nhiều loại client, client_id là thông tin công khai. Sau khi người dùng xác thực và cấp quyền, authorization server trả code về redirect URI.

Khi đổi code tại token endpoint:

- Confidential client phải xác thực theo phương thức đã đăng ký.
- Public client không có secret để chứng minh; nó gửi code_verifier nếu đã dùng PKCE.
- Authorization server kiểm tra code thuộc client_id và redirect_uri phù hợp, đồng thời xác minh PKCE khi request có challenge.
- Nếu mọi điều kiện đạt, authorization server phát hành token theo grant và policy.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    U->>C: Bắt đầu đăng nhập
    C->>AS: Authorization Request với client_id, state, PKCE challenge
    AS->>U: Xác thực và xin consent
    U->>AS: Hoàn tất
    AS->>C: Redirect callback với authorization code
    C->>AS: Token Request với code và redirect_uri
    Note over C,AS: Confidential client còn xác thực client
    Note over C,AS: Public client chứng minh PKCE verifier
    AS->>AS: Kiểm tra client, code, redirect_uri và PKCE
    AS->>C: Access token và ID token nếu là OIDC
    C->>API: Gọi API bằng access token
~~~

Client authentication thường diễn ra ở token endpoint. Authorization endpoint chủ yếu nhận client_id, redirect_uri, response_type, scope và các tham số giao dịch; không gửi client_secret hoặc private key vào trình duyệt.

## 4. Phân biệt client authentication với PKCE

Client authentication và PKCE đều bảo vệ token request nhưng có mục tiêu khác nhau.

- **Client authentication:** chứng minh ứng dụng đang gọi token endpoint là client đã đăng ký, thường dành cho confidential client.
- **PKCE:** ràng buộc authorization code với giao dịch đã tạo code_challenge; khi đổi code, client gửi code_verifier tương ứng.
- **state:** liên kết authorization response với giao dịch client đã khởi tạo và giúp phòng CSRF.
- **nonce:** liên kết ID token với Authentication Request trong OIDC.

PKCE không phải client authentication. Public client vẫn cần PKCE vì không thể giữ client secret. Confidential client cũng nên dùng PKCE trong Authorization Code Flow để có thêm lớp bảo vệ code interception và code injection.

Ví dụ, nếu một authorization code bị lấy từ callback, PKCE khiến kẻ khác không thể đổi code nếu không có verifier. Nhưng PKCE không chứng minh client có quyền dùng một client registration confidential hoặc sở hữu private key của registration đó.

| Câu hỏi | Cơ chế trả lời |
|---|---|
| Ứng dụng nào đang gọi token endpoint? | Client authentication đối với confidential client |
| Request đổi code có verifier đúng giao dịch không? | PKCE |
| Callback có thuộc giao dịch đang chờ không? | state và transaction binding |
| ID token có thuộc Authentication Request này không? | nonce |

## 5. Các phương thức xác thực client phổ biến

OAuth 2.0 và các profile liên quan hỗ trợ nhiều cách xác thực client. Phương thức nào được dùng phụ thuộc loại client, mức bảo đảm, khả năng của authorization server và cấu hình đăng ký.

| Phương thức | Cơ chế | Phù hợp điển hình |
|---|---|---|
| client_secret_basic | Gửi client_id và client_secret trong HTTP Basic Authorization header | Confidential client có secret |
| client_secret_post | Gửi client_id và client_secret trong form body | Chỉ khi provider yêu cầu hoặc hệ thống cũ cần |
| private_key_jwt | Client ký JWT assertion bằng private key; server xác minh bằng public key đã đăng ký | Confidential client cần xác thực bằng khóa bất đối xứng |
| tls_client_auth | Client chứng minh quyền sở hữu chứng thư X.509 trong kết nối mutual TLS | Backend, workload và môi trường có PKI |
| self_signed_tls_client_auth | Client dùng chứng thư tự ký đã đăng ký public key/certificate với authorization server | Hệ thống có quy trình quản lý chứng thư riêng |
| none | Không xác thực client bằng secret/key tại token endpoint | Public client; thường kết hợp PKCE |

Không phải authorization server nào cũng hỗ trợ tất cả phương thức. Client cần đọc tài liệu provider và metadata phù hợp, đặc biệt thuộc tính token_endpoint_auth_methods_supported trong Authorization Server Metadata hoặc OpenID Provider Configuration.

## 6. client_secret_basic

Với client_secret_basic, client gửi client_id và client_secret qua HTTP Basic Authentication ở Authorization header. Theo OAuth 2.0, hai giá trị được mã hóa theo quy tắc application/x-www-form-urlencoded trước khi ghép và Base64 encode theo HTTP Basic.

Ví dụ minh họa:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic BASE64_ENCODED_CLIENT_CREDENTIALS

grant_type=authorization_code&
code=AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
code_verifier=PKCE_VERIFIER
~~~

Header Authorization chứa credential đã mã hóa Base64, không phải dữ liệu được mã hóa mật mã. Bất kỳ ai lấy được header đều có thể khôi phục client ID và secret. Vì vậy:

- Chỉ gửi qua HTTPS với xác minh chứng thư server.
- Không ghi Authorization header vào access log, trace, error report hoặc analytics.
- Không đặt secret trong URL hoặc query string.
- Dùng secret riêng cho từng client registration và môi trường.
- Có quy trình rotation và thu hồi secret.
- Không dùng cùng một secret cho development, staging và production.

client_secret_basic là phương thức phổ biến, nhưng secret tĩnh có thể bị rò rỉ qua cấu hình, log, image container hoặc quy trình triển khai. Với hệ thống có yêu cầu cao hơn, có thể cân nhắc private_key_jwt hoặc mTLS.

## 7. client_secret_post và giới hạn của nó

client_secret_post gửi client_id và client_secret trong body dạng application/x-www-form-urlencoded:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
client_id=service-client&
client_secret=CLIENT_SECRET
~~~

Phương thức này có thể cần thiết khi provider hoặc hệ thống tích hợp cũ yêu cầu, nhưng không nên chọn mặc định nếu client_secret_basic hoặc phương thức mạnh hơn được hỗ trợ. Body request cũng có thể bị ghi vào log, capture bởi proxy hoặc công cụ giám sát nếu cấu hình không đúng.

Nếu phải dùng client_secret_post:

- Bảo đảm request chỉ qua HTTPS.
- Tắt hoặc redaction logging cho trường client_secret.
- Không gửi secret trong URL.
- Không dùng secret chung cho nhiều ứng dụng.
- Giới hạn quyền và thời gian hiệu lực của credential.
- Lên kế hoạch chuyển sang phương thức phù hợp hơn khi có thể.

Không gửi đồng thời cùng một client credential trong cả Basic header và body. Client và server cần thống nhất một phương thức đã đăng ký để tránh xử lý mơ hồ.

## 8. private_key_jwt

Với private_key_jwt, client tạo một JWT assertion và ký bằng private key của mình. Authorization server dùng public key hoặc chứng thư đã đăng ký để xác minh chữ ký. Client không gửi private key qua mạng.

Một assertion thường có các claim:

| Claim | Vai trò |
|---|---|
| iss | Định danh client; thường là client_id |
| sub | Định danh client đang xác thực; thường là client_id |
| aud | Authorization server hoặc token endpoint được chỉ định trong hợp đồng |
| jti | ID duy nhất của assertion để chống phát lại |
| exp | Thời điểm hết hạn ngắn |
| iat | Thời điểm phát hành |

Ví dụ payload minh họa:

~~~json
{
  "iss": "service-client",
  "sub": "service-client",
  "aud": "https://identity.example.com/oauth2/token",
  "jti": "unique-random-assertion-id",
  "iat": 1800000000,
  "exp": 1800000060
}
~~~

Request gửi assertion:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
client_id=service-client&
client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer&
client_assertion=SIGNED_JWT_ASSERTION
~~~

Các nguyên tắc quan trọng:

- Chỉ dùng thuật toán ký được hai bên cho phép; từ chối thuật toán không an toàn hoặc không được cấu hình.
- Private key phải nằm trong secret manager, HSM hoặc hệ thống bảo vệ khóa phù hợp.
- Assertion có thời hạn ngắn và jti duy nhất.
- Authorization server nên có cơ chế phát hiện assertion replay trong khoảng thời gian hiệu lực.
- Kiểm tra audience theo chính xác endpoint hoặc định danh AS đã thống nhất.
- Quản lý key rotation, key ID và thời điểm ngừng tin public key cũ.
- Không dùng cùng một key cho mọi client nếu có thể tách biệt.

private_key_jwt là client authentication bằng chữ ký JWT. Nó không phải ID token và không phải access token. Assertion chỉ dùng để chứng minh client tại token endpoint; không gửi assertion này đến resource server.

## 9. Mutual TLS client authentication

Mutual TLS (mTLS) yêu cầu cả server và client trình chứng thư trong quá trình TLS handshake. Server xác minh chứng thư client theo trust store, PKI hoặc quy tắc đăng ký đã cấu hình. Với OAuth, mTLS có thể được dùng làm phương thức client authentication tại token endpoint.

mTLS phù hợp với backend hoặc workload có khả năng quản lý chứng thư và private key. Nó có thể cung cấp bằng chứng sở hữu khóa gắn với kết nối TLS, nhưng cần vận hành PKI nghiêm túc.

Các thành phần cần quản lý:

- Cấp phát certificate cho từng client hoặc workload.
- Xác minh certificate chain, thời hạn, issuer và trạng thái thu hồi theo policy.
- Lưu private key trong vùng bảo vệ phù hợp.
- Xoay chứng thư trước khi hết hạn.
- Thu hồi chứng thư khi client bị xâm nhập hoặc ngừng hoạt động.
- Cấu hình proxy/load balancer chuyển tiếp thông tin certificate an toàn nếu TLS kết thúc ở lớp trung gian.
- Không tin header do client tự gửi để khai báo certificate identity nếu proxy chưa xác thực và ghi đè header đó.

Nếu authorization server hỗ trợ OAuth mTLS certificate-bound access tokens, access token có thể được ràng buộc với chứng thư client. Resource server khi đó yêu cầu client chứng minh sở hữu chứng thư tương ứng khi sử dụng token. Đây là cơ chế sender-constrained token, giảm khả năng dùng token bị đánh cắp từ một client khác.

## 10. Phân biệt client authentication và sender-constrained token

Client authentication xác định client khi gọi token endpoint. Sender-constrained token ràng buộc token đã cấp với bằng chứng sở hữu khóa hoặc chứng thư khi gọi resource server.

Hai khái niệm liên quan nhưng không đồng nhất:

| Cơ chế | Thời điểm | Mục tiêu |
|---|---|---|
| client_secret_basic | Token endpoint | Xác thực confidential client bằng secret |
| private_key_jwt | Token endpoint | Xác thực client bằng JWT assertion đã ký |
| mTLS client authentication | TLS/token endpoint | Xác thực client bằng certificate |
| mTLS certificate-bound token | Khi gọi resource server | Ràng buộc access token với certificate |
| DPoP | Token endpoint và resource request theo profile | Chứng minh sở hữu private key theo từng request |
| PKCE | Đổi authorization code | Ràng buộc code với client transaction |

DPoP là cơ chế proof-of-possession ở tầng ứng dụng; nó không mặc nhiên thay thế client authentication đã đăng ký cho confidential client. Một public client có thể dùng DPoP theo profile hỗ trợ, nhưng authorization server vẫn áp dụng quy tắc xác thực client phù hợp với loại client.

## 11. client authentication trong Client Credentials Grant

Trong Client Credentials Grant, client xin access token để đại diện cho chính workload hoặc ứng dụng, không có người dùng cuối tham gia vào grant. Vì grant này dựa trên danh tính client, authorization server thường yêu cầu client authentication.

Ví dụ:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_ENCODED_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=inventory.read%20inventory.update
~~~

Authorization server xác thực client, kiểm tra quyền được cấp cho client và policy resource, sau đó trả access token có scope/audience phù hợp. Không phát hành ID token chỉ vì client đã xác thực; Client Credentials Grant không phải OIDC user authentication flow.

Client không được tự yêu cầu scope vượt quá quyền đã đăng ký. Resource server vẫn phải xác minh access token và policy truy cập. Client authentication chỉ trả lời “workload nào đang gọi token endpoint”; scope và authorization policy trả lời “workload được phép làm gì”.

## 12. Client authentication khi refresh token

Khi confidential client dùng refresh token để xin access token mới, authorization server có thể yêu cầu client xác thực lại tại token endpoint bằng phương thức đã đăng ký. Việc này giúp ràng buộc refresh request với đúng client registration.

Ví dụ:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_ENCODED_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=REFRESH_TOKEN
~~~

Authorization server kiểm tra client authentication, refresh token còn hiệu lực, token thuộc đúng client, grant chưa bị thu hồi và các policy liên quan. Với public client, không có client secret; authorization server dựa vào các ràng buộc phù hợp như refresh token rotation, sender constraint hoặc biện pháp khác theo profile.

Không chia sẻ refresh token giữa các client registration. Nếu client bị đổi cấu hình hoặc credential bị thu hồi, các refresh request tiếp theo phải bị xử lý theo policy. Client cần quản lý lỗi invalid_client và invalid_grant riêng biệt để tránh vòng lặp retry vô hạn.

## 13. Public client và phương thức none

Public client không thể bảo vệ client_secret tĩnh trước người dùng sở hữu thiết bị hoặc trình duyệt. Vì vậy, client registration có thể dùng token_endpoint_auth_method=none, tức không có client authentication bằng secret hoặc key tại token endpoint.

Điều này không có nghĩa token endpoint bỏ qua mọi kiểm tra. Với Authorization Code Flow, public client vẫn phải:

- Gửi client_id đúng registration.
- Dùng redirect_uri đã đăng ký.
- Gửi code_verifier khớp với code_challenge.
- Đổi authorization code chưa dùng và chưa hết hạn.
- Xác minh state ở callback và nonce trong ID token nếu dùng OIDC.
- Tuân thủ scope, audience và policy đã được cấp.

Không nhúng client_secret vào JavaScript, mobile binary, desktop installer hoặc file cấu hình phân phối cho người dùng rồi xem nó là bí mật. Nếu một ứng dụng cần giữ credential thực sự bí mật, hãy đặt thao tác đó trong backend tin cậy và thiết kế một thành phần server-side làm confidential client.

## 14. Lấy phương thức được hỗ trợ từ metadata và đăng ký client

Authorization Server Metadata theo RFC 8414 và OpenID Provider Configuration có thể công bố các phương thức client authentication được hỗ trợ qua token_endpoint_auth_methods_supported. Client nên dùng metadata từ issuer tin cậy, đối chiếu với cấu hình đăng ký và không tự suy ra phương thức từ tên endpoint.

Ví dụ metadata minh họa:

~~~json
{
  "issuer": "https://identity.example.com",
  "token_endpoint": "https://identity.example.com/oauth2/token",
  "token_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "private_key_jwt",
    "tls_client_auth",
    "none"
  ]
}
~~~

Metadata cho biết khả năng chung của authorization server, không tự chứng minh client cụ thể được phép dùng tất cả phương thức. Client registration có thể được cấu hình một phương thức cụ thể và các tham số liên quan. Nếu metadata không công bố trường này, client cần theo tài liệu provider và cấu hình đã được quản trị, không tự giả định.

## 15. Quản lý secret, key và certificate

Client authentication chỉ mạnh khi credential được bảo vệ và vận hành đúng. Các credential có thể là secret, private key hoặc certificate; mỗi loại có rủi ro và quy trình vòng đời khác nhau.

### Với client secret

- Sinh secret đủ mạnh, không tự đặt theo tên ứng dụng hoặc môi trường.
- Lưu trong secret manager hoặc kho bí mật có kiểm soát truy cập.
- Không commit vào source control, container image, log hoặc file cấu hình công khai.
- Tách secret theo môi trường và theo client.
- Có rotation với khoảng thời gian chuyển tiếp được kiểm soát.
- Thu hồi secret cũ sau khi xác nhận client đã dùng credential mới.
- Giám sát việc dùng secret bất thường hoặc từ nguồn không mong đợi.

### Với private key

- Tạo khóa trong HSM, KMS hoặc vùng bảo vệ phù hợp nếu có thể.
- Giới hạn quyền ký theo workload.
- Không export private key nếu kiến trúc cho phép ký trực tiếp trong HSM/KMS.
- Quản lý public key, key ID, thuật toán và thời hạn tin cậy.
- Có quy trình khẩn cấp khi nghi ngờ key bị lộ.
- Xoay key mà không làm gián đoạn client đang chuyển đổi.

### Với certificate

- Theo dõi ngày hết hạn và chu kỳ cấp lại.
- Có inventory certificate theo client và môi trường.
- Xác minh certificate chain và trạng thái thu hồi.
- Thử nghiệm rotation trước khi certificate cũ hết hạn.
- Đồng bộ cấu hình trust giữa proxy, authorization server và client.

## 16. Rotation và thu hồi credential

Credential của client cần vòng đời rõ ràng: cấp phát, phân phối, sử dụng, xoay vòng, thu hồi và kiểm toán. Không nên chờ đến khi secret hoặc certificate bị lộ mới thiết kế quy trình thay thế.

Một quy trình rotation an toàn thường gồm:

1. Tạo credential mới cho cùng client registration hoặc registration thay thế theo policy.
2. Cập nhật secret manager, key store hoặc certificate store của client.
3. Kiểm tra token request bằng credential mới ở môi trường kiểm thử.
4. Triển khai client theo từng giai đoạn nếu có nhiều instance.
5. Theo dõi lỗi invalid_client và xác nhận các instance đã chuyển đổi.
6. Thu hồi credential cũ.
7. Ghi nhận thời điểm, người thực hiện và kết quả.

Nếu credential bị nghi ngờ lộ, cần thu hồi ngay theo quy trình incident response. Sau đó đánh giá token/grant đã phát hành từ client đó, thu hồi refresh token hoặc grant khi phù hợp, vô hiệu hóa workload bị xâm nhập và xem xét các request bất thường. Việc đổi client secret không tự động vô hiệu hóa mọi access token đã phát hành; cần có chiến lược token revocation và resource server enforcement riêng.

## 17. Xử lý lỗi client authentication

Token endpoint có thể trả lỗi khi client authentication thất bại. Client cần xử lý lỗi rõ ràng, tránh tiết lộ credential hoặc tạo vòng lặp thử lại.

| Lỗi | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| invalid_client | Client ID/secret sai, assertion không hợp lệ, certificate không được tin cậy hoặc phương thức không khớp | Kiểm tra registration, credential, audience, key/certificate và auth method |
| invalid_grant | Authorization code/refresh token hết hạn, đã dùng, không thuộc client hoặc grant không còn hợp lệ | Khởi tạo lại flow hoặc yêu cầu đăng nhập theo policy |
| invalid_request | Thiếu tham số, gửi sai định dạng hoặc kết hợp phương thức không hợp lệ | Kiểm tra request theo đặc tả |
| unauthorized_client | Client không được phép dùng grant hoặc response type đã yêu cầu | Kiểm tra cấu hình grant và policy |
| unsupported_grant_type | Authorization server không hỗ trợ grant được gửi | Dùng grant đã được provider hỗ trợ |

Không log client_secret, assertion đầy đủ, private key, access token hoặc refresh token khi điều tra lỗi. Có thể ghi client_id, correlation ID, mã lỗi, thời điểm và thông tin cấu hình không nhạy cảm. Không tự động thử mọi phương thức xác thực cho đến khi một phương thức thành công; việc fallback mơ hồ có thể che giấu lỗi cấu hình hoặc mở rộng bề mặt tấn công.

## 18. Áp dụng theo loại ứng dụng

### Web backend

Web backend là confidential client điển hình vì credential có thể được lưu ở server. Có thể dùng client_secret_basic, private_key_jwt hoặc mTLS tùy policy. Secret/key không được gửi xuống browser. Backend dùng Authorization Code Flow, PKCE và xác thực client tại token endpoint khi registration yêu cầu.

### SPA

SPA chạy trong browser là public client. Không nhúng client_secret hoặc private key tĩnh vào bundle. Dùng Authorization Code + PKCE; nếu cần giữ access/refresh token an toàn hơn, cân nhắc BFF để chuyển phần quản lý credential và token sang server.

### Mobile và desktop

Ứng dụng phân phối cho người dùng thường là public client. Dùng trình duyệt hệ thống, Authorization Code + PKCE và redirect URI/app link được đăng ký. Không coi secret đóng gói trong binary là bí mật dùng chung. Secure storage có thể bảo vệ token riêng trên thiết bị nhưng không biến một secret tĩnh được phân phối cho mọi thiết bị thành credential confidential.

### Service-to-service và workload

Workload backend thường là confidential client. Có thể dùng private_key_jwt hoặc mTLS để giảm phụ thuộc vào secret tĩnh. Cấp scope tối thiểu, audience cụ thể, token lifetime phù hợp và credential riêng cho từng workload. Không dùng cùng một client credential cho nhiều service không liên quan.

## 19. Ví dụ tổng hợp: dịch vụ kho hàng gọi token endpoint

Một dịch vụ kho hàng cần gọi API quản lý tồn kho. Tổ chức đăng ký workload là confidential client và chọn private_key_jwt. Public key của workload được đăng ký với authorization server; private key nằm trong KMS.

Khi cần access token, workload tạo assertion ngắn hạn với iss và sub là client_id, aud trỏ đến token endpoint theo hợp đồng, jti duy nhất, iat và exp ngắn. Workload ký assertion trong KMS rồi gửi token request với grant_type=client_credentials, scope inventory.read và assertion.

Authorization server xác minh chữ ký, issuer/client registration, audience, thời hạn, jti và policy. Nếu hợp lệ, server phát hành access token giới hạn audience và scope. Workload dùng access token gọi resource server; API xác minh token và kiểm tra quyền inventory.read.

Nếu private key có dấu hiệu bị lộ, quản trị viên thu hồi public key tương ứng khỏi client registration, triển khai key mới và đánh giá token/grant liên quan. Thay key không tự động bảo đảm mọi access token cũ mất hiệu lực; resource server và authorization server cần áp dụng policy thu hồi riêng.

## 20. Checklist thiết kế client authentication

Trước khi triển khai token endpoint authentication, hãy xác nhận:

- [ ] Client được phân loại đúng là confidential hay public.
- [ ] Client ID được coi là định danh công khai, không phải secret.
- [ ] Phương thức xác thực khớp chính xác với client registration.
- [ ] Không nhúng secret hoặc private key tĩnh vào SPA/mobile/desktop binary.
- [ ] Confidential client dùng phương thức phù hợp như client_secret_basic, private_key_jwt hoặc mTLS.
- [ ] Public client dùng Authorization Code + PKCE và không giả vờ xác thực bằng secret dùng chung.
- [ ] PKCE không bị xem là thay thế client authentication.
- [ ] Client secret, private key và certificate được lưu trong vùng bảo vệ phù hợp.
- [ ] Token request chỉ gửi qua HTTPS và không lộ credential trong URL/log.
- [ ] Assertion JWT có iss, sub, aud, exp, iat và jti đúng hợp đồng; có chống replay.
- [ ] Certificate và key có inventory, rotation, revocation và giám sát.
- [ ] Metadata và tài liệu provider được dùng để xác định phương thức hỗ trợ; registration cụ thể vẫn được kiểm tra riêng.
- [ ] Client authentication được phân biệt với người dùng authentication, scope và API authorization.
- [ ] Xử lý invalid_client, invalid_grant và lỗi cấu hình mà không retry vô hạn hoặc log bí mật.
- [ ] Có kiểm thử rotation, credential compromise, key/certificate hết hạn và nhiều instance cùng triển khai.

## 21. Những điểm cần ghi nhớ

- Client authentication chứng minh danh tính ứng dụng tại token endpoint; nó không chứng minh danh tính người dùng.
- client_id là định danh công khai; client_secret là credential bí mật của confidential client.
- Public client không thể giữ secret tĩnh an toàn; không nhúng secret vào SPA, mobile hoặc desktop app.
- client_secret_basic, client_secret_post, private_key_jwt và mTLS là các phương thức khác nhau, cần được đăng ký và hỗ trợ rõ ràng.
- private_key_jwt dùng assertion được client ký; private key không được gửi qua mạng và assertion cần audience, thời hạn ngắn, jti chống replay.
- mTLS có thể xác thực client tại token endpoint và, nếu triển khai certificate-bound token, ràng buộc access token với certificate.
- PKCE bảo vệ authorization code; nó bổ sung chứ không thay thế client authentication.
- DPoP và sender-constrained token bảo vệ việc sử dụng token bằng proof-of-possession; không mặc nhiên thay thế phương thức xác thực client đã đăng ký.
- Client Credentials Grant đại diện cho workload, không phải đăng nhập người dùng.
- Rotation hoặc thu hồi client credential không tự động vô hiệu hóa mọi access token đã phát hành; cần phối hợp token revocation và resource server policy.

Khi thiết kế client authentication, hãy xác định loại client, credential nào có thể được bảo vệ, token endpoint hỗ trợ phương thức nào và cách credential được xoay vòng hoặc thu hồi. Phân biệt rõ danh tính client, danh tính người dùng, PKCE và quyền API giúp luồng OAuth 2.0/OIDC có ranh giới tin cậy rõ ràng trên web, mobile và dịch vụ.

