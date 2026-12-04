# Mutual TLS và certificate-bound access token

Bearer access token có thể được sử dụng bởi bất kỳ bên nào nắm giữ token. Nếu token bị sao chép từ log, bộ nhớ, thiết bị hoặc một kênh truyền không an toàn, kẻ lấy được token có thể thử gọi API cho đến khi token hết hạn hoặc bị thu hồi. Sender-constrained token giảm rủi ro này bằng cách ràng buộc token với một bằng chứng mật mã mà chỉ bên được cấp token mới có thể tạo ra.

Với OAuth 2.0 Mutual TLS (mTLS) theo RFC 8705, bằng chứng đó là chứng thư client được trình bày trong TLS handshake. Authorization server có thể dùng chứng thư để xác thực OAuth client và đồng thời phát hành access token gắn với chứng thư. Khi gọi resource server, client phải trình bày chứng thư tương ứng; resource server so sánh thumbprint chứng thư với thông tin ràng buộc trong token.

## 1. Bearer token và sender-constrained token

Với bearer token thông thường, quyền sử dụng token gắn với việc nắm giữ giá trị token. Resource server xác minh token và các claim, sau đó chấp nhận token được gửi trong `Authorization: Bearer`. Người gửi không cần chứng minh mình là client đã nhận token ban đầu.

Sender-constrained token thêm một điều kiện: người gửi phải chứng minh đang sở hữu khóa hoặc credential đã được liên kết với token. Trong mTLS, client chứng minh quyền kiểm soát private key tương ứng với chứng thư client trong quá trình thiết lập TLS. Resource server kiểm tra chứng thư được trình bày có đúng chứng thư mà token tham chiếu hay không.

| Đặc điểm | Bearer access token | Certificate-bound access token |
|---|---|---|
| Điều kiện sử dụng | Nắm giữ token hợp lệ | Nắm giữ token và chứng minh sở hữu private key của chứng thư đã ràng buộc |
| Bằng chứng gửi request | Token trong HTTP request | Token cùng chứng thư client trong TLS handshake |
| Token bị sao chép | Có thể bị dùng lại bởi bên lấy được token | Không đủ để gọi API nếu không có private key/chứng thư tương ứng |
| Phụ thuộc hạ tầng | TLS server-side và xác minh token | TLS hai chiều, quản lý chứng thư và kiểm tra ràng buộc ở resource server |

Ràng buộc chứng thư không biến token thành bí mật tuyệt đối. Nếu kẻ tấn công lấy được cả token và private key, hoặc chiếm được thiết bị có thể sử dụng private key, họ vẫn có thể mạo danh client. Vì vậy, mTLS cần đi cùng bảo vệ khóa, thời hạn token hợp lý, kiểm soát quyền và giám sát.

## 2. Mutual TLS hoạt động như thế nào?

Trong TLS thông thường, client xác minh chứng thư máy chủ để biết mình đang kết nối đến đúng server. Trong mutual TLS, server cũng yêu cầu client trình bày chứng thư. Client chứng minh quyền sở hữu private key bằng các bước xác thực của TLS handshake; private key không được gửi qua mạng.

```text
OAuth client                  Authorization Server / Resource Server
     |                                      |
     |------ bắt đầu TLS handshake -------->|
     |<----- chứng thư máy chủ --------------|
     |------ chứng thư client -------------->|
     |------ proof sở hữu private key ------>|
     |<----- TLS connection được xác thực ---|
     |                                      |
     |------ HTTP request + access token --->|
     |<------------- response ---------------|
```

Server kiểm tra chứng thư client theo trust configuration của nó, chẳng hạn chuỗi chứng thư, thời hạn, mục đích sử dụng và trạng thái thu hồi theo chính sách. TLS handshake xác nhận bên kết nối kiểm soát private key phù hợp với chứng thư được trình bày.

Chứng thư client chứa khóa công khai và thông tin định danh; private key tương ứng phải được giữ bí mật. Private key có thể nằm trong HSM, smart card, thiết bị phần cứng bảo mật hoặc kho khóa của hệ điều hành. Không nhúng private key dùng chung vào mã nguồn ứng dụng hoặc gói cài đặt có thể trích xuất.

TLS server authentication vẫn cần được thực hiện bình thường. mTLS không thay thế việc client xác minh chứng thư máy chủ, kiểm tra hostname và sử dụng TLS phiên bản/cấu hình an toàn.

## 3. Hai vai trò khác nhau của mTLS trong OAuth

RFC 8705 sử dụng mTLS cho hai mục đích có liên quan nhưng độc lập:

1. **OAuth client authentication:** client chứng minh danh tính với authorization server bằng chứng thư client tại token endpoint hoặc endpoint OAuth được bảo vệ.
2. **Certificate-bound access token:** authorization server gắn access token với thumbprint của chứng thư; resource server yêu cầu cùng chứng thư khi token được sử dụng.

Hai chức năng này không tự động đồng nghĩa. Một client có thể xác thực bằng mTLS nhưng nhận token bearer không bị ràng buộc với chứng thư nếu authorization server không áp dụng cơ chế certificate binding. Ngược lại, việc resource server nhận một chứng thư client không đủ để chấp nhận token nếu token không được phát hành cho chứng thư đó.

OAuth client registration có thể khai báo phương thức xác thực mTLS như `tls_client_auth` hoặc `self_signed_tls_client_auth`. Với `tls_client_auth`, chứng thư được xác minh theo trust anchor và quy tắc đăng ký của authorization server. Với `self_signed_tls_client_auth`, authorization server xác minh chứng thư tự ký theo thông tin chứng thư đã đăng ký cho client. Việc chọn phương thức phụ thuộc mô hình cấp phát và quản lý chứng thư.

Khi xác thực client tại token endpoint, authorization server phải xác định chứng thư thuộc đúng client đã đăng ký. Không nên chỉ chấp nhận bất kỳ chứng thư nào có chuỗi hợp lệ; cần liên kết chứng thư với client ID theo cấu hình và chính sách.

## 4. Certificate-bound access token theo RFC 8705

Khi authorization server phát hành certificate-bound access token, token chứa thông tin xác nhận (`confirmation`) chỉ ra chứng thư client được ràng buộc. Với JWT access token, thông tin này được biểu diễn bằng claim `cnf` và thành viên `x5t#S256`.

`x5t#S256` là thumbprint SHA-256 của chứng thư X.509 được mã hóa theo Base64URL không có padding. Cụ thể, giá trị được tính trên DER encoding của chứng thư:

```text
x5t#S256 = BASE64URL-NOPAD(SHA-256(DER(client_certificate)))
```

Ví dụ payload minh họa:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "service-order-api",
  "aud": "https://shipping.example.com/",
  "exp": 1796386600,
  "iat": 1796383000,
  "scope": "shipment:create",
  "cnf": {
    "x5t#S256": "W8zYpQe6p3X4Qm7r2nV5cA1bD9fG0hJkL2mN4oP6qRs"
  }
}
```

`cnf` là claim xác nhận phương thức sender constraint. Resource server phải hiểu `x5t#S256` theo RFC 8705 và kiểm tra thumbprint của chứng thư client thực sự được dùng trên kết nối. Không coi sự hiện diện của `cnf` là đủ; giá trị phải khớp với chứng thư đã được xác thực ở tầng TLS.

Với access token opaque, resource server có thể nhận thông tin `cnf` qua introspection response. Cơ chế tra cứu token phải được cấu hình tin cậy và response phải được xác thực qua kênh bảo vệ. Dù token là JWT hay opaque, resource server đều cần thực hiện bước so khớp chứng thư.

## 5. Luồng cấp và sử dụng token

Một luồng điển hình gồm các bước:

1. **Đăng ký client:** client đăng ký phương thức mTLS, chứng thư hoặc trust configuration với authorization server.
2. **Thiết lập kết nối mTLS đến token endpoint:** client trình bày chứng thư và chứng minh sở hữu private key.
3. **Xác thực client và kiểm tra yêu cầu:** authorization server xác định client, kiểm tra grant, subject, scope, audience/resource và các chính sách liên quan.
4. **Phát hành token:** authorization server tạo access token và gắn `cnf.x5t#S256` với chứng thư đã xác thực.
5. **Gọi resource server:** client mở kết nối mTLS đến API, trình bày chứng thư tương ứng và gửi access token.
6. **Xác minh ở API:** resource server xác thực TLS client certificate, xác minh access token, tính thumbprint chứng thư và so khớp với claim `cnf` hoặc dữ liệu introspection.
7. **Kiểm tra quyền:** sau khi xác minh token và sender binding, API kiểm tra audience, scope, thời hạn, issuer và chính sách nghiệp vụ.

Ví dụ request đến resource server vẫn có thể dùng Bearer authorization scheme:

```http
GET /v1/shipments HTTP/1.1
Host: shipping.example.com
Authorization: Bearer CERTIFICATE_BOUND_ACCESS_TOKEN
```

Khác biệt nằm ở kết nối TLS: client phải trình bày chứng thư đã ràng buộc trong token. Nếu chỉ gửi giá trị bearer token qua một kết nối TLS không có chứng thư tương ứng, resource server phải từ chối.

## 6. Resource server xác minh certificate binding

Resource server cần kiểm tra cả token lẫn chứng thư. Một trình tự tổng quát:

1. Xác thực TLS client certificate theo trust configuration của API. Lấy chứng thư leaf thực sự được trình bày bởi client, không dùng một chứng thư do HTTP request tự khai báo.
2. Xác minh access token theo profile đã chọn: chữ ký hoặc introspection, issuer, audience, thời hạn và các claim bắt buộc.
3. Đọc `cnf.x5t#S256` từ JWT đã xác minh hoặc từ introspection response tin cậy.
4. Tính SHA-256 trên DER encoding của chứng thư leaf đã xác thực, chuyển sang Base64URL không padding.
5. So sánh hai thumbprint theo cách so sánh an toàn; nếu thiếu `cnf`, sai định dạng hoặc không khớp thì từ chối token.
6. Kiểm tra scope và quyền nghiệp vụ sau khi sender binding thành công.

Pseudocode minh họa:

```text
function authorizeRequest(request):
    clientCertificate = requireAuthenticatedTlsClientCertificate(request.connection)
    token = requireBearerToken(request.headers)
    claims = validateAccessToken(token)

    expectedThumbprint = claims.cnf["x5t#S256"]
    actualThumbprint = base64urlNoPadding(sha256(der(clientCertificate)))

    if expectedThumbprint is missing or not constantTimeEqual(expectedThumbprint, actualThumbprint):
        rejectUnauthorized()

    requireExpectedAudience(claims.aud)
    requireRequiredScope(claims.scope)
    allowRequest()
```

Đây là pseudocode, không phải mã triển khai hoàn chỉnh. `validateAccessToken` phải xác minh nguồn phát hành và tính hợp lệ trước khi sử dụng claim. `requireAuthenticatedTlsClientCertificate` phải lấy chứng thư từ trạng thái TLS đã được xác thực. So sánh thumbprint chỉ có ý nghĩa khi cả hai đầu vào đều đến từ nguồn tin cậy.

Nếu API dùng token opaque, thay bước đọc claim JWT bằng introspection và lấy `cnf` từ response. Resource server không được bỏ qua sender binding chỉ vì token opaque hoặc vì introspection trả `active: true`.

## 7. Khi TLS kết thúc tại reverse proxy hoặc gateway

Trong triển khai thực tế, TLS có thể kết thúc tại load balancer, API gateway hoặc reverse proxy trước khi request đến ứng dụng. Khi đó, ứng dụng phía sau có thể không nhìn thấy trực tiếp TLS client certificate ban đầu. Nếu gateway chỉ chuyển tiếp header do client tự gửi, kẻ tấn công có thể giả mạo thông tin chứng thư.

Có hai cách thiết kế phổ biến:

- **Gateway thực hiện sender binding:** gateway xác thực client certificate, xác minh token và so khớp `cnf` trước khi chuyển request đến backend. Backend chỉ nhận request đã qua kiểm tra từ gateway tin cậy.
- **Gateway chuyển tiếp danh tính chứng thư một cách an toàn:** gateway xóa mọi header chứng thư do client gửi, sau đó tự tạo metadata đã xác thực trên một kênh backend được bảo vệ. Backend chỉ tin header này khi request chắc chắn đến từ gateway được xác thực, ví dụ qua mTLS nội bộ hoặc cơ chế xác thực tương đương.

Không được tin các header phổ biến như `X-Client-Cert` hoặc `X-Forwarded-Client-Cert` nếu chưa kiểm soát nguồn tạo và đường truyền. Gateway phải ngăn client ghi đè header, giới hạn backend chỉ nhận traffic từ gateway và bảo vệ metadata khỏi sửa đổi trên đường truyền. Nếu backend có thể truy cập trực tiếp từ mạng không tin cậy, kẻ tấn công có thể bỏ qua lớp kiểm tra ở gateway.

Việc chuyển tiếp chứng thư cần giữ đúng DER certificate hoặc thumbprint được tính từ chứng thư đã xác thực. Không lấy tên subject, serial number hay một chuỗi do proxy cung cấp thay cho `x5t#S256` nếu chưa có quy trình xác minh tương đương.

## 8. Quản lý chứng thư và private key

Certificate-bound token phụ thuộc trực tiếp vào vòng đời chứng thư và private key. Nhóm vận hành cần có quy trình cấp phát, phân phối, luân chuyển, thu hồi và xử lý sự cố.

- **Cấp phát riêng cho client:** tránh dùng một chứng thư và private key chung cho nhiều dịch vụ. Chứng thư riêng giúp giới hạn tác động khi một workload bị xâm nhập và hỗ trợ audit.
- **Bảo vệ private key:** ưu tiên HSM, TPM, secure enclave hoặc kho khóa hệ điều hành khi phù hợp. Hạn chế quyền đọc và sử dụng khóa; không xuất private key nếu không cần.
- **Xác minh chuỗi và mục đích:** kiểm tra CA/trust anchor, thời hạn, key usage và extended key usage theo chính sách chứng thư client. Xác định rõ cách xử lý chứng thư tự ký nếu dùng `self_signed_tls_client_auth`.
- **Thu hồi:** xác định cách kiểm tra trạng thái chứng thư như CRL hoặc OCSP nếu hạ tầng áp dụng; đồng thời có thể vô hiệu hóa client hoặc token liên quan tại authorization server.
- **Luân chuyển:** cấp và đăng ký chứng thư mới trước khi chuyển workload; bảo đảm authorization server và resource server cùng tin cấu hình mới trong giai đoạn chuyển tiếp.
- **Xử lý token cũ:** token đã gắn thumbprint của chứng thư cũ sẽ không khớp với chứng thư mới. Client cần lấy token mới sau khi đổi chứng thư, trừ khi chính sách và cấu hình hỗ trợ rõ ràng nhiều chứng thư.
- **Ứng phó lộ khóa:** thu hồi chứng thư, dừng hoặc giới hạn workload, vô hiệu hóa token liên quan và rà soát log/audit để xác định phạm vi ảnh hưởng.

Thumbprint được tính trên toàn bộ chứng thư DER, không chỉ trên public key. Khi chứng thư được gia hạn hoặc cấp lại, thumbprint thường thay đổi ngay cả khi public key vẫn giữ nguyên. Vì vậy, luân chuyển chứng thư cần được phối hợp với việc cấp token mới và cập nhật trust configuration.

## 9. Lợi ích và giới hạn của certificate binding

Certificate-bound access token giúp giảm giá trị của token bị đánh cắp đơn lẻ. Kẻ tấn công có token nhưng không có private key tương ứng không thể thiết lập mTLS với danh tính đã ràng buộc. Cơ chế này phù hợp với giao tiếp service-to-service, workload trong môi trường được quản lý chứng thư và các API có yêu cầu bảo vệ cao.

Tuy nhiên, mTLS không giải quyết mọi rủi ro:

- Nếu endpoint hoặc tiến trình hợp lệ bị chiếm quyền, kẻ tấn công có thể yêu cầu sử dụng private key ngay cả khi khóa không thể xuất ra.
- Nếu token và private key cùng bị lộ, attacker có thể sử dụng cả hai.
- Nếu gateway bỏ qua xác minh hoặc chuyển tiếp danh tính chứng thư không an toàn, sender binding có thể bị vô hiệu hóa ở tầng kiến trúc.
- Nếu resource server chỉ kiểm tra chữ ký token mà không so khớp thumbprint, token vẫn bị sử dụng như bearer token.
- mTLS tăng chi phí quản lý chứng thư, cấu hình client, kết nối, proxy và vận hành trust store.
- Certificate binding không thay thế audience, scope, authorization policy, token expiration hoặc revocation.

Với ứng dụng mobile hoặc thiết bị người dùng, việc cấp và bảo vệ chứng thư client cần được cân nhắc theo khả năng của nền tảng. Có thể lưu khóa trong secure hardware khi có hỗ trợ, nhưng vẫn cần quy trình đăng ký thiết bị, thay đổi thiết bị và thu hồi. Không nên giả định mọi ứng dụng di động đều có thể dùng một chứng thư chung nhúng trong ứng dụng.

## 10. So sánh mTLS với DPoP

mTLS và Demonstrating Proof of Possession (DPoP, RFC 9449) đều có thể ràng buộc token với bằng chứng do client kiểm soát, nhưng cơ chế khác nhau:

| Tiêu chí | mTLS certificate-bound token | DPoP-bound token |
|---|---|---|
| Bằng chứng | Chứng thư client và private key trong TLS handshake | DPoP proof JWT được ký bằng private key của client cho request |
| Lớp giao thức | TLS connection | HTTP application layer |
| Hạ tầng cần có | Hỗ trợ mutual TLS và quản lý chứng thư | Hỗ trợ DPoP ở authorization server và resource server |
| Liên kết token | `cnf.x5t#S256` tham chiếu thumbprint chứng thư | `cnf.jkt` tham chiếu thumbprint public key JWK |
| Tình huống thường gặp | Workload/server có hạ tầng chứng thư được quản lý | Ứng dụng cần sender constraint mà không thể dựa vào mTLS end-to-end |

Không thể thay thế hai cơ chế cho nhau chỉ bằng cách đổi claim. Resource server phải xác minh đúng loại bằng chứng tương ứng. DPoP proof còn ràng buộc với HTTP method và URI, có thời điểm phát hành, mã định danh proof và có thể dùng nonce theo chính sách; mTLS dựa vào chứng thư client trên kết nối TLS.

## 11. Lỗi triển khai thường gặp

- **Chỉ bật mTLS tại token endpoint:** client được xác thực bằng chứng thư nhưng token đầu ra không được ràng buộc. Hãy kiểm tra authorization server thực sự phát hành `cnf` khi yêu cầu certificate binding.
- **Không kiểm tra `cnf` tại resource server:** API chấp nhận token mà không so khớp chứng thư. Sender constraint phải được kiểm tra ở nơi token được sử dụng.
- **So sánh sai dữ liệu:** tính thumbprint từ public key, subject DN hoặc PEM text thay vì DER certificate theo RFC 8705.
- **Tin header chứng thư từ client:** attacker có thể tự đặt header giả. Chỉ dùng chứng thư được xác thực trong TLS hoặc metadata được gateway tin cậy tạo ra.
- **Dùng chung private key:** một workload bị xâm nhập có thể ảnh hưởng nhiều client. Cấp chứng thư riêng và giới hạn quyền khóa.
- **Luân chuyển chứng thư nhưng giữ token cũ:** thumbprint không còn khớp. Phối hợp cấp chứng thư mới và lấy token mới.
- **Bỏ qua kiểm tra audience/scope:** sender binding chỉ chứng minh bên gửi giữ credential đúng; nó không chứng minh token dành cho API hay thao tác đang gọi.
- **Không có kế hoạch khi proxy kết thúc TLS:** backend có thể không xác minh được chứng thư thật. Thiết kế trust boundary và kênh chuyển tiếp metadata rõ ràng.
- **Không xử lý thu hồi chứng thư:** chứng thư bị lộ vẫn có thể được chấp nhận trong một khoảng thời gian nếu trust store và trạng thái thu hồi không được cập nhật.

## 12. Checklist thiết kế và vận hành

Trước khi triển khai certificate-bound access token, nhóm phát triển nên xác nhận:

- [ ] Client được đăng ký đúng phương thức mTLS client authentication nếu dùng mTLS để xác thực tại authorization server.
- [ ] Authorization server phát hành token có `cnf.x5t#S256` gắn với chứng thư dự kiến.
- [ ] Private key được bảo vệ và chứng thư được cấp riêng cho từng client/workload theo chính sách.
- [ ] Token endpoint và resource server đều thiết lập TLS phù hợp; resource server xác thực chứng thư client.
- [ ] Resource server xác minh token, đọc `cnf` và so sánh thumbprint với chứng thư leaf thực sự được xác thực.
- [ ] Với token opaque, introspection response được xác thực và cung cấp đúng `cnf`.
- [ ] Gateway/proxy không cho client giả mạo header chứng thư; backend chỉ tin metadata từ nguồn đã xác thực.
- [ ] Audience, scope, issuer, thời hạn và chính sách nghiệp vụ vẫn được kiểm tra.
- [ ] Có quy trình cấp phát, luân chuyển, thu hồi chứng thư và cấp lại token khi thumbprint thay đổi.
- [ ] Có phương án xử lý khi chứng thư hết hạn, bị thu hồi, private key lộ hoặc trust service gián đoạn.
- [ ] Log và telemetry không lưu access token, private key hoặc dữ liệu chứng thư nhạy cảm ngoài nhu cầu vận hành.
- [ ] Đã kiểm thử token bị sao chép nhưng dùng sai chứng thư, chứng thư hết hạn, thumbprint sai và request đi qua proxy.

mTLS và certificate-bound access token tạo thêm bằng chứng về bên gửi request. Authorization server ràng buộc token với chứng thư bằng `cnf.x5t#S256`, còn resource server xác minh chứng thư trên kết nối và so khớp thumbprint trước khi cấp quyền. Khi kết hợp với quản lý khóa, audience, scope và thu hồi phù hợp, cơ chế này làm giảm nguy cơ access token bị đánh cắp rồi sử dụng từ một client khác.
