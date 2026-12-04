# Chọn phương thức theo khả năng bảo vệ credential

OAuth 2.0 phân biệt **public client** và **confidential client** theo khả năng giữ bí mật credential của ứng dụng. Khi chọn phương thức xác thực client tại token endpoint, cần xem credential được lưu ở đâu, ai có thể truy cập, cách triển khai xoay vòng và thu hồi, cũng như mức độ tin cậy của môi trường chạy. Một secret được nhúng trong ứng dụng trình duyệt hoặc gói cài đặt mobile không trở thành bí mật chỉ vì đã mã hóa, obfuscate hoặc đóng gói khó đọc.

Với backend hoặc dịch vụ có kho lưu trữ bí mật được kiểm soát, có thể dùng `client_secret_basic`, `private_key_jwt` hoặc mutual TLS (mTLS) tùy khả năng vận hành. Với SPA và ứng dụng native, không thể bảo vệ một secret dùng chung khỏi người sử dụng thiết bị; chúng là public client và không được dựa vào client secret tĩnh. PKCE bảo vệ authorization code cho public client, nhưng không thay thế client authentication của confidential client.

## 1. Xác định public client hay confidential client

OAuth 2.0 phân loại client dựa trên việc nó có thể giữ credential bí mật hay không trong môi trường triển khai thực tế.

- **Confidential client:** có môi trường thực thi được kiểm soát và có thể bảo vệ credential khỏi người dùng cuối hoặc tác nhân không được phép. Ví dụ: ứng dụng web có backend, BFF, dịch vụ backend-to-backend chạy trong hạ tầng được quản trị.
- **Public client:** không thể bảo đảm giữ bí mật credential được nhúng trong ứng dụng. Ví dụ: JavaScript chạy trong trình duyệt, ứng dụng mobile hoặc desktop được cài trên thiết bị người dùng.

`client_id` là định danh công khai của client, không phải mật khẩu. Biết `client_id` không đủ để xác thực một confidential client. Ngược lại, không thể biến public client thành confidential client bằng cách nhúng một `client_secret` giống nhau vào mọi bản cài đặt.

| Loại ứng dụng | Phân loại thường gặp | Lý do |
|---|---|---|
| Website có backend | Confidential | Backend giữ credential phía máy chủ; trình duyệt chỉ dùng phiên ứng dụng. |
| Backend for Frontend (BFF) | Confidential | Token và credential được giữ ở backend, không đưa cho JavaScript. |
| SPA chạy trong trình duyệt | Public | Người dùng có thể xem mã và dữ liệu runtime, kể cả cấu hình được bundle. |
| Ứng dụng mobile native | Public | Người cài ứng dụng có thể phân tích gói cài đặt, bộ nhớ và lưu lượng trên thiết bị của họ. |
| Ứng dụng desktop phân phối rộng | Public | Không thể giữ một secret dùng chung trước người dùng có quyền kiểm soát máy. |
| Dịch vụ nội bộ hoặc workload | Confidential nếu có cơ chế bảo vệ credential | Có thể dùng secret manager, khóa phần cứng, workload identity hoặc chứng thư được quản trị. |

Phân loại phụ thuộc kiến trúc và môi trường vận hành, không chỉ tên nền tảng. Một ứng dụng mobile có backend riêng: mobile vẫn là public client, còn backend có thể là confidential client. Không nên coi việc kiểm soát được máy chủ là bằng chứng rằng mọi thành phần frontend cũng giữ được bí mật.

## 2. Các phương thức xác thực client phổ biến

Authorization server công bố hoặc cấu hình các phương thức được hỗ trợ tại token endpoint. Các phương thức thường gặp gồm:

| Phương thức | Credential / bằng chứng | Mô hình khóa | Phù hợp khi |
|---|---|---|---|
| `none` | Không có client authentication tại token endpoint. | Không dùng secret chung. | Public client, kết hợp PKCE trong Authorization Code Flow. |
| `client_secret_basic` | Client gửi client ID và secret qua HTTP Basic Authentication. | Secret đối xứng được chia sẻ giữa client và authorization server. | Confidential client có secret được lưu và xoay vòng an toàn. |
| `client_secret_post` | Client gửi ID và secret trong form body của token request. | Secret đối xứng. | Chỉ dùng khi nhà cung cấp yêu cầu và có kiểm soát; thường nên ưu tiên phương thức khác được hỗ trợ. |
| `private_key_jwt` | Client ký JWT assertion bằng private key; server xác minh bằng public key đã đăng ký. | Khóa bất đối xứng. | Backend/workload có thể bảo vệ private key và quản lý vòng đời khóa. |
| `tls_client_auth` | Client chứng minh sở hữu chứng thư X.509 qua TLS mutual authentication. | Khóa riêng gắn với chứng thư client. | Hạ tầng có PKI, quản lý chứng thư và TLS termination phù hợp. |
| `self_signed_tls_client_auth` | Client dùng chứng thư tự ký đã đăng ký để xác thực qua mTLS. | Khóa bất đối xứng và chứng thư được đăng ký trước. | Hệ thống có quy trình đăng ký, luân chuyển và thu hồi chứng thư đáng tin cậy. |

Các phương thức và tên đăng ký cần được đối chiếu với metadata, tài liệu của authorization server và profile OAuth đang áp dụng. Không phải mọi nhà cung cấp đều hỗ trợ mọi phương thức.

## 3. Khi nào dùng client secret?

`client_secret_basic` là lựa chọn phổ biến cho confidential client có thể lưu secret an toàn. Client gửi thông tin xác thực trong header HTTP Basic khi gọi token endpoint qua TLS. Secret phải được tạo với entropy cao, lưu trong secret manager hoặc kho bí mật phù hợp, giới hạn quyền truy cập và có kế hoạch xoay vòng.

Ví dụ yêu cầu:

```http
POST /token HTTP/1.1
Host: id.example.com
Authorization: Basic BASE64(client_id:client_secret)
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback
```

Đây là ví dụ minh họa. Theo quy tắc `client_secret_basic` của OAuth, client ID và secret được form-url-encode riêng rồi ghép bằng dấu hai chấm trước khi Base64; Base64 chỉ là cách biểu diễn, không phải mã hóa mật mã. TLS là bắt buộc để bảo vệ thông tin trên đường truyền. Không ghi header Authorization vào log, không đưa secret vào URL, query string, mã nguồn frontend hoặc hệ thống analytics.

`client_secret_post` gửi secret trong body của token request. Cách này có thể được hỗ trợ vì lý do tương thích, nhưng dễ bị lộ qua logging body, tracing hoặc công cụ chẩn đoán nếu cấu hình không cẩn thận. Khi authorization server hỗ trợ `client_secret_basic` hoặc phương thức mạnh hơn, thường nên ưu tiên phương thức đó. Không gửi secret bằng query parameter.

### Điều kiện để secret có thể được coi là bí mật

- Secret chỉ tồn tại ở backend hoặc môi trường thực thi được kiểm soát.
- Được lấy từ secret manager hoặc cơ chế cấp phát an toàn; không commit vào repository.
- Quyền đọc secret giới hạn theo workload, người vận hành và môi trường.
- Có quy trình xoay vòng, thu hồi, xử lý lộ lọt và kiểm toán truy cập.
- Secret khác nhau giữa development, staging và production; không dùng chung giữa nhiều client không liên quan.
- Log, crash dump, tracing và bản sao lưu không vô tình lưu secret.

Nếu một secret được nhúng trong SPA hoặc mobile app, kẻ tấn công có thể trích xuất nó từ bundle, binary, memory hoặc thiết bị đã kiểm soát. Obfuscation và mã hóa bằng một khóa cũng nằm trong cùng ứng dụng chỉ làm tăng công sức phân tích, không tạo ranh giới bí mật đáng tin cậy.

## 4. Khi nào dùng `private_key_jwt`?

Với `private_key_jwt`, client tạo JWT assertion và ký bằng private key của mình. Authorization server đã biết public key tương ứng thông qua đăng ký client, JWKS hoặc cơ chế tin cậy được cấu hình. Cách này tránh phải chia sẻ một secret đối xứng giữa client và server.

JWT assertion thường có các claim:

| Claim | Ý nghĩa |
|---|---|
| `iss` | Client ID của client tạo assertion. |
| `sub` | Client ID mà assertion đang xác thực. |
| `aud` | Token endpoint hoặc audience được authorization server quy định. |
| `iat` | Thời điểm phát hành assertion. |
| `exp` | Thời điểm assertion hết hạn; nên đặt khoảng sống ngắn. |
| `jti` | ID duy nhất để hỗ trợ phát hiện phát lại. |

Ví dụ payload rút gọn:

```json
{
  "iss": "orders-backend",
  "sub": "orders-backend",
  "aud": "https://id.example.com/token",
  "iat": 1796396400,
  "exp": 1796396460,
  "jti": "a-random-unique-assertion-id"
}
```

Client gửi assertion tại token endpoint bằng tham số `client_assertion` và chỉ định loại assertion theo RFC 7523:

```text
client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
client_assertion=SIGNED_JWT_ASSERTION
```

Authorization server xác minh chữ ký, issuer, subject, audience, thời gian và các điều kiện chống replay. Assertion phải có thời hạn ngắn; `jti` cần được xử lý theo chính sách chống phát lại của server. Client cần bảo vệ private key trong KMS/HSM hoặc kho khóa được kiểm soát, giới hạn quyền ký và có kế hoạch thay khóa. Public key phải được đăng ký/cập nhật trước khi client chuyển sang ký bằng khóa mới.

`private_key_jwt` phù hợp với backend hoặc workload có khả năng bảo vệ private key. Nó không phù hợp để nhúng private key dùng chung vào SPA hoặc ứng dụng mobile phân phối rộng, vì người cài ứng dụng có thể trích xuất khóa.

## 5. Khi nào dùng mutual TLS?

Mutual TLS (mTLS) yêu cầu cả client và server xác thực nhau bằng chứng thư trong quá trình bắt tay TLS. Với OAuth, `tls_client_auth` hoặc `self_signed_tls_client_auth` có thể dùng chứng thư client để xác thực tại token endpoint. RFC 8705 cũng định nghĩa certificate-bound access token, giúp ràng buộc token với chứng thư client khi resource server hỗ trợ.

mTLS phù hợp khi tổ chức đã có:

- PKI hoặc quy trình cấp chứng thư đáng tin cậy.
- Kho private key và thiết bị bảo vệ khóa phù hợp.
- Quy trình cấp mới, gia hạn, luân chuyển và thu hồi chứng thư.
- Khả năng cấu hình TLS end-to-end hoặc bảo toàn danh tính chứng thư qua proxy/gateway.
- Resource server có thể kiểm tra chứng thư ràng buộc với token nếu dùng certificate-bound access token.

Ví dụ kiến trúc:

```text
Client workload
  |-- client certificate + private key
  |
  |  TLS mutual authentication
  v
Authorization server / token endpoint
  |
  |  access token (có thể certificate-bound)
  v
Resource server
  |-- kiểm tra token và chứng thư phù hợp
```

Nếu TLS kết thúc tại reverse proxy, cần xác định proxy có xác minh chứng thư client hay không và cách chuyển danh tính chứng thư đến backend. Không tin header chứa subject/fingerprint chứng thư nếu client Internet có thể tự gửi hoặc proxy không ghi đè. Ranh giới tin cậy phải được thiết kế rõ.

mTLS có chi phí vận hành PKI và tích hợp hạ tầng cao hơn secret thông thường. Không nên chọn chỉ vì nó nghe có vẻ mạnh hơn; cần có năng lực quản lý chứng thư và hỗ trợ từ authorization server, gateway và resource server.

## 6. Public client: dùng `none` cùng PKCE

SPA, ứng dụng mobile và desktop được phân phối cho người dùng thường là public client. Chúng không xác thực tại token endpoint bằng một secret dùng chung. Với Authorization Code Flow, client dùng PKCE để ràng buộc authorization code với `code_verifier` do chính giao dịch tạo ra.

Luồng khái niệm:

1. Client tạo `code_verifier` ngẫu nhiên và tính `code_challenge` bằng `S256`.
2. Client gửi authorization request với `client_id`, redirect URI, `code_challenge` và `code_challenge_method=S256`.
3. Authorization server gắn challenge với authorization code.
4. Client nhận code qua redirect URI và gửi code cùng `code_verifier` đến token endpoint.
5. Authorization server kiểm tra verifier khớp challenge trước khi phát hành token.

PKCE không chứng minh ứng dụng là confidential client và không bảo vệ một client secret bị nhúng trong binary. Nó bảo vệ authorization code khỏi bị đánh cắp rồi đổi bởi bên không có verifier. Với OIDC, client vẫn phải xác minh ID token đầy đủ trước khi tạo phiên.

Ứng dụng native nên dùng external user-agent/system browser và redirect URI đã đăng ký; không thu thập credential người dùng qua embedded webview tự kiểm soát. SPA cần phòng XSS và bảo vệ token trong runtime. BFF là lựa chọn để chuyển phần giữ token và xác thực confidential client về backend.

## 7. Chọn phương thức theo khả năng bảo vệ credential

Quyết định nên bắt đầu từ câu hỏi: client có thể bảo vệ credential ở đâu và ai có quyền kiểm soát môi trường đó?

| Khả năng và ràng buộc | Lựa chọn thường phù hợp | Lý do / lưu ý |
|---|---|---|
| Không thể giữ bí mật vì mã chạy trên thiết bị người dùng hoặc trong browser | `none` + Authorization Code Flow + PKCE `S256` | Không nhúng secret dùng chung; PKCE bảo vệ code. |
| Backend có thể giữ một secret trong secret manager, cần triển khai đơn giản | `client_secret_basic` | Dễ tích hợp; phải quản lý entropy, quyền đọc, rotation và log. |
| Backend có KMS/HSM hoặc kho khóa bất đối xứng, muốn tránh secret dùng chung | `private_key_jwt` | Private key ở client, public key đăng ký tại authorization server; cần vận hành key rotation và assertion replay protection. |
| Workload có PKI và yêu cầu xác thực bằng chứng thư | `tls_client_auth` hoặc `self_signed_tls_client_auth` | Xác thực qua TLS; cần quản lý certificate lifecycle và proxy path. |
| Hệ thống cũ chỉ hỗ trợ secret trong body | `client_secret_post` trong phạm vi tương thích | Chỉ dùng khi cần; bảo vệ body khỏi logging và ưu tiên nâng cấp khi có thể. |
| Backend-to-backend trong cloud có workload identity/federation | Cơ chế liên kết danh tính workload được authorization server hỗ trợ, có thể dẫn đến `private_key_jwt` hoặc mTLS | Tránh secret tĩnh dài hạn; ràng buộc identity với workload và môi trường. |

Ví dụ lựa chọn theo kiến trúc:

- **Website thương mại có backend:** backend là confidential client; có thể dùng `private_key_jwt` nếu có KMS hoặc `client_secret_basic` nếu secret manager và rotation được quản lý tốt. Trình duyệt chỉ giữ cookie phiên.
- **SPA quản lý hồ sơ:** public client, dùng Authorization Code Flow với PKCE; không có client secret.
- **Ứng dụng mobile:** public client, dùng trình duyệt hệ thống, PKCE và redirect URI đã đăng ký; không nhúng secret.
- **Dịch vụ thanh toán nội bộ:** confidential workload; chọn `private_key_jwt` hoặc mTLS nếu hạ tầng khóa/chứng thư được vận hành tốt.
- **Dịch vụ chạy trên cloud:** ưu tiên workload identity/federation nếu authorization server hỗ trợ thay vì phát một secret tĩnh tồn tại lâu dài.

Không có một phương thức tốt nhất trong mọi môi trường. Phương thức mạnh nhưng không thể vận hành đúng có thể tạo rủi ro lớn hơn một phương thức đơn giản được quản lý chặt. Đánh giá cả bảo vệ khóa, khả năng rotation, giám sát, khôi phục khi lộ credential và mức hỗ trợ của nhà cung cấp.

## 8. Quản lý credential, rotation và sự cố lộ lọt

Credential của client là mục tiêu có giá trị: kẻ tấn công có thể mạo danh confidential client tại token endpoint, xin token theo grant được cấp hoặc làm gián đoạn dịch vụ khi credential bị thu hồi. Mỗi client nên có credential riêng, giới hạn quyền và thời gian tồn tại phù hợp.

### Secret lifecycle

1. **Provisioning:** tạo secret bằng nguồn ngẫu nhiên an toàn hoặc hệ thống quản lý credential; tránh tự đặt secret dễ đoán.
2. **Storage:** lưu trong secret manager, vault hoặc hệ thống bảo vệ tương đương; không commit vào source code, image hay cấu hình công khai.
3. **Access control:** cấp quyền đọc tối thiểu cho đúng workload; audit ai hoặc thành phần nào truy cập.
4. **Rotation:** hỗ trợ giai đoạn chuyển tiếp nếu authorization server cho phép nhiều credential; cập nhật client, xác minh hoạt động rồi thu hồi credential cũ.
5. **Revocation:** khi nghi ngờ lộ lọt, vô hiệu hóa credential, rà soát token/grant liên quan, kiểm tra log và cấp credential mới.
6. **Decommissioning:** xóa credential khỏi secret manager, pipeline, bản sao lưu và môi trường không còn sử dụng theo chính sách lưu trữ.

### Private key và certificate lifecycle

Private key nên được tạo/lưu trong KMS, HSM hoặc secure enclave phù hợp để giảm khả năng xuất khóa. Chỉ cấp quyền ký cho workload cần thiết. Với chứng thư mTLS, theo dõi ngày hết hạn, issuer, serial number, fingerprint và trạng thái thu hồi; triển khai gia hạn trước hạn để tránh gián đoạn.

Rotation cần phối hợp giữa client và authorization server. Với `private_key_jwt`, đăng ký public key mới trước khi client bắt đầu ký bằng private key mới. Với mTLS, cập nhật trust store hoặc đăng ký chứng thư mới trước khi chuyển kết nối. Không xóa khóa cũ quá sớm nếu vẫn còn assertion hoặc token cần được xác minh theo chính sách, nhưng cũng không giữ khóa đã bị lộ chỉ để duy trì tương thích.

## 9. Phân biệt client authentication với các cơ chế lân cận

Một số cơ chế thường bị nhầm với xác thực client:

| Cơ chế | Chứng minh điều gì? | Có thay thế client authentication không? |
|---|---|---|
| PKCE | Bên đổi authorization code giữ verifier gắn với yêu cầu ban đầu. | Không. Nó bảo vệ code exchange, không xác thực confidential client. |
| `state` | Callback liên kết với giao dịch do client khởi tạo. | Không. Nó giúp chống giả mạo callback/CSRF. |
| OIDC `nonce` | ID token gắn với Authentication Request cụ thể. | Không. Nó bảo vệ ràng buộc ID token, không xác thực client tại token endpoint. |
| DPoP | Bên gửi request có private key tương ứng với proof và token binding theo profile. | Không phải phương thức client authentication tại token endpoint theo cách thông thường; nó sender-constrain token ở các điểm được hỗ trợ. |
| User authentication | Người dùng đã chứng minh danh tính với OP. | Không. Xác thực người dùng khác xác thực ứng dụng. |
| API key | Một chuỗi credential được API/nhà cung cấp dùng để nhận diện ứng dụng hoặc tài khoản. | Chỉ khi được tích hợp như phương thức xác thực client theo profile/đăng ký phù hợp; không mặc định là OAuth client authentication. |

Client authentication cũng khác authorization. Xác thực client xác định ứng dụng nào đang gọi token endpoint; authorization server vẫn phải kiểm tra grant, scope, audience, consent và chính sách trước khi cấp token. Một client đã xác thực không được tự động nhận mọi quyền.

## 10. Checklist chọn và vận hành phương thức

Trước khi đăng ký client hoặc triển khai token endpoint, hãy xác nhận:

1. Đã phân loại client dựa trên khả năng bảo vệ credential thực tế, không dựa vào việc mã nguồn có bị obfuscate hay không.
2. Public client không chứa secret dùng chung; Authorization Code Flow dùng PKCE `S256`.
3. Confidential client chọn phương thức được authorization server hỗ trợ và phù hợp năng lực bảo vệ secret/private key/certificate.
4. `client_id` được coi là định danh công khai, không phải credential bí mật.
5. Secret, private key và certificate có nơi lưu an toàn, quyền truy cập tối thiểu, rotation, revocation và audit.
6. Token endpoint chỉ được gọi qua TLS; credential không xuất hiện trong URL, log, tracing hoặc telemetry.
7. `private_key_jwt` kiểm tra chữ ký, issuer, subject, audience, thời hạn và chống replay assertion.
8. mTLS có PKI, quy trình certificate lifecycle và trust boundary rõ qua reverse proxy/gateway.
9. Không nhầm PKCE, state, nonce, DPoP hoặc xác thực người dùng với client authentication.
10. Authorization server chỉ cấp scope/audience theo grant, consent và chính sách sau khi client được xác thực phù hợp.
11. Có quy trình xử lý credential lộ lọt, thu hồi, thay khóa và khôi phục dịch vụ.
12. Kiểm thử credential sai, credential hết hạn/thu hồi, thuật toán/chứng thư không hợp lệ, replay assertion và client public cố gửi secret.

Chọn phương thức xác thực client là quyết định dựa trên ranh giới bảo vệ credential. Public client không thể giữ secret dùng chung nên dùng PKCE để bảo vệ Authorization Code Flow; confidential client có thể dùng secret, private key hoặc chứng thư nếu có năng lực vận hành tương ứng. Khi credential được lưu, giới hạn, xoay vòng và thu hồi đúng cách, authorization server có thể nhận diện client đáng tin cậy trước khi đánh giá grant và cấp token.
