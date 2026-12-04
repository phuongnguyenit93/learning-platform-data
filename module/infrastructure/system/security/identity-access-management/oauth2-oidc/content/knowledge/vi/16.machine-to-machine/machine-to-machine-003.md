# Xác thực client và nhận access token

Trong mô hình **machine-to-machine (M2M)**, một dịch vụ cần gọi API của dịch vụ khác mà không có người dùng trực tiếp đăng nhập. Ví dụ, dịch vụ lập hóa đơn gọi API đơn hàng để lấy dữ liệu, hoặc một worker nền gửi tác vụ đến dịch vụ lưu trữ. OAuth 2.0 cung cấp **Client Credentials Grant** để client chứng minh danh tính của chính nó với Authorization Server (AS) và xin access token đại diện cho quyền của client đó.

Ở luồng này, client authentication và authorization là hai bước khác nhau. Client authentication trả lời “dịch vụ nào đang yêu cầu token?”; authorization policy trả lời “dịch vụ đó được phép làm gì, trên API/tài nguyên nào?”. Xác thực client thành công không có nghĩa client được cấp mọi quyền. AS phải kiểm tra grant type, scope, resource, trạng thái client và chính sách trước khi phát hành access token.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, Client Credentials là cách áp dụng OAuth 2.0 cho dịch vụ nền và workload. Module tập trung phân biệt ủy quyền OAuth với xác thực người dùng OIDC, đồng thời xem xét access token, scope, xác minh token và phòng vệ trước tấn công. Bài này áp dụng cho mọi nền tảng và ngôn ngữ; các ví dụ không phụ thuộc Java, Spring hay Spring Security.

## 1. Khi nào dùng Client Credentials Grant?

Client Credentials Grant phù hợp khi một confidential client cần truy cập tài nguyên bằng danh tính và quyền của chính client, không phải danh tính người dùng.

Ví dụ:

- Worker xử lý hóa đơn gọi API thanh toán để tạo giao dịch theo quyền dịch vụ.
- Dịch vụ đồng bộ dữ liệu gọi API kho dữ liệu để ghi các bản ghi được phép.
- Scheduler gọi API báo cáo để tạo báo cáo định kỳ.
- Một workload trong môi trường cloud gọi API nội bộ của workload khác.
- Dịch vụ backend gọi API quản lý thiết bị bằng danh tính service account đã đăng ký.

Không dùng Client Credentials khi cần biết người dùng cuối là ai hoặc cần quyền được cấp thay mặt một người dùng cụ thể. Khi có người dùng tương tác, thường cần Authorization Code Flow với OIDC/OAuth và cơ chế ủy quyền phù hợp. Client Credentials không tạo phiên người dùng, không xác thực người dùng và không phát hành ID token.

### Các vai trò trong luồng

| Thành phần | Trách nhiệm |
|---|---|
| Client / workload | Giữ thông tin xác thực client, gửi token request và dùng access token gọi API |
| Authorization Server (AS) | Xác minh client, kiểm tra grant/scope/resource/policy và phát hành access token |
| Resource Server (API) | Xác minh access token, kiểm tra audience/scope/policy rồi xử lý request |
| Secret manager / KMS / HSM | Bảo vệ secret hoặc private key dùng để xác thực client |
| Workload identity platform (nếu có) | Cấp hoặc liên kết danh tính workload với credential ngắn hạn |

## 2. Client authentication khác gì user authentication?

Trong M2M, client xác thực bằng credential của workload, chẳng hạn client secret, chữ ký bằng private key hoặc chứng thư TLS. Credential đó chứng minh client đang gọi token endpoint. Nó không chứng minh có một người dùng cụ thể đang thao tác.

| Khía cạnh | Client authentication | User authentication |
|---|---|---|
| Chủ thể | Ứng dụng, dịch vụ hoặc workload | Người dùng cuối |
| Credential | Secret, private key/JWT assertion, chứng thư client hoặc danh tính workload | Mật khẩu, passkey, MFA, SSO hoặc phương thức người dùng khác |
| Endpoint thường gặp | Token endpoint | Authorization endpoint / OP |
| Kết quả | Access token với quyền của client | Kết quả xác thực OIDC, thường có ID token |
| Có consent tương tác không? | Thường không; quyền được quản trị qua client registration/policy | Có thể có consent người dùng hoặc administrator consent |
| Có session người dùng không? | Không | Có thể tạo phiên ứng dụng sau khi xác minh ID token |

Không đưa mật khẩu người dùng vào Client Credentials Grant. Không dùng một service credential chung để giả lập người dùng. Nếu API cần audit người dùng khởi tạo tác vụ, ứng dụng phải truyền ngữ cảnh người dùng qua một cơ chế được thiết kế và xác minh riêng; không tự thêm `user_id` do client tự khai rồi coi đó là danh tính đã xác thực.

## 3. Đăng ký confidential client

Trước khi xin token, client phải được đăng ký tại AS. Bản đăng ký xác định tối thiểu:

- `client_id` duy nhất trong phạm vi AS.
- Grant type được phép, bao gồm `client_credentials` nếu client cần dùng.
- Phương thức client authentication được chấp nhận.
- Scope tối đa client được phép yêu cầu.
- Resource/audience mà client được phép truy cập.
- Khóa công khai hoặc chứng thư được đăng ký nếu dùng phương thức bất đối xứng/mTLS.
- Chính sách token lifetime, sender constraint, rate limit và trạng thái client.
- Chủ sở hữu dịch vụ, môi trường, mục đích sử dụng và quy trình thu hồi.

Client Credentials dành cho **confidential client** có khả năng giữ credential an toàn. Không nhúng client secret vào ứng dụng mobile, SPA, mã JavaScript tải xuống trình duyệt, repository hoặc artifact phân phối cho người dùng. Các thành phần đó không thể bảo vệ secret lâu dài trước người có quyền kiểm soát thiết bị hoặc runtime.

Mỗi workload nên có client registration riêng theo ứng dụng, môi trường và mức quyền. Tránh dùng một client ID/secret chung cho mọi dịch vụ vì khó giới hạn quyền, truy vết và thu hồi khi một thành phần bị xâm phạm.

## 4. Các phương thức xác thực client

OAuth 2.0 hỗ trợ nhiều cách client chứng minh danh tính tại token endpoint. AS và client phải thống nhất phương thức trong client registration; client không được tự đổi phương thức chỉ bằng cách thay request.

| Phương thức | Cơ chế | Khi phù hợp | Điểm cần bảo vệ |
|---|---|---|---|
| `client_secret_basic` | Gửi `client_id` và `client_secret` qua HTTP Basic trên TLS | Tương thích rộng, triển khai đơn giản | Secret phải có entropy cao, lưu trong secret manager và xoay định kỳ |
| `client_secret_post` | Gửi `client_id` và `client_secret` trong form body | Chỉ dùng khi AS/client yêu cầu và không hỗ trợ lựa chọn tốt hơn | Dễ bị lộ qua log/body capture; không đưa credential vào URL |
| `private_key_jwt` | Client ký JWT assertion bằng private key; AS xác minh bằng public key đã đăng ký | Workload cần xác thực bất đối xứng và tránh chia sẻ secret đối xứng | Bảo vệ private key, giới hạn assertion lifetime, dùng `jti` chống replay |
| `client_secret_jwt` | Client ký JWT assertion bằng shared secret | Môi trường đã dùng secret và AS hỗ trợ phương thức này | Vẫn phải bảo vệ shared secret; assertion cần thời hạn ngắn và chống replay |
| `tls_client_auth` | Client chứng minh danh tính bằng chứng thư TLS do CA tin cậy cấp | Hệ thống có PKI/quản lý chứng thư | Quản lý cấp phát, gia hạn, thu hồi và ánh xạ chứng thư với client |
| `self_signed_tls_client_auth` | Client dùng chứng thư tự ký; public key/certificate được đăng ký trước | Môi trường có thể quản lý khóa công khai trực tiếp | Đăng ký và xoay chứng thư chặt chẽ; kiểm soát private key |

`none` là phương thức dành cho public client trong các ngữ cảnh phù hợp, không phải lựa chọn để xác thực một workload confidential dùng Client Credentials. Với M2M, AS cần có cách xác minh client rõ ràng.

### 4.1. `client_secret_basic`

AS và client đăng ký một client ID cùng secret. Client gửi credential trong HTTP Authorization header dạng Basic qua HTTPS. Theo quy tắc OAuth, các giá trị được mã hóa form URL trước khi tạo thông tin Basic; không tự ghép chuỗi thô nếu giá trị có ký tự đặc biệt.

Ví dụ header minh họa:

```http
Authorization: Basic BASE64_OF_FORM_ENCODED_CLIENT_CREDENTIALS
```

Không ghi header này vào log, trace, APM hoặc thông báo lỗi. Base64 chỉ là encoding, không phải mã hóa bảo mật; TLS và việc bảo vệ secret vẫn bắt buộc.

### 4.2. `private_key_jwt`

Với `private_key_jwt`, client tạo một JWT assertion và ký bằng private key. AS dùng public key đã đăng ký để xác minh chữ ký. Request token endpoint chứa:

- `client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer`.
- `client_assertion` là JWT đã ký.
- `client_id` xác định client theo yêu cầu của AS.

JWT assertion thường có các claim:

| Claim | Mục đích |
|---|---|
| `iss` | Client ID của client phát hành assertion |
| `sub` | Client ID mà assertion đại diện |
| `aud` | Token endpoint hoặc audience do AS quy định trong đăng ký |
| `exp` | Thời điểm assertion hết hạn, cần rất ngắn |
| `iat` | Thời điểm tạo assertion |
| `jti` | ID duy nhất để phát hiện assertion bị phát lại |

Ví dụ payload khái niệm:

```json
{
  "iss": "billing-worker",
  "sub": "billing-worker",
  "aud": "https://id.example.org/oauth2/token",
  "iat": 1796374800,
  "exp": 1796374860,
  "jti": "one-time-random-assertion-id"
}
```

Đây chỉ là payload minh họa, không phải assertion dùng được. Assertion phải được ký bằng thuật toán và khóa được AS chấp nhận. `aud` cần khớp chính xác quy tắc của AS; không đoán audience hoặc dùng một audience chung cho nhiều authorization server. AS nên lưu/kiểm tra `jti` trong khoảng thời gian assertion có thể được chấp nhận để ngăn replay.

Private key không được lưu trong source code, container image hoặc biến cấu hình có thể đọc rộng. Nên dùng KMS/HSM hoặc workload identity có khả năng ký mà không xuất private key ra khỏi vùng bảo vệ. Nếu khóa bị lộ, thu hồi key registration và cấp khóa mới theo quy trình khẩn cấp.

### 4.3. Mutual TLS client authentication

Với mTLS, client trình chứng thư trong quá trình bắt tay TLS. AS kiểm tra chứng thư và ánh xạ nó đến client đã đăng ký. Chứng thư phải được quản lý vòng đời: cấp phát, gia hạn, xoay, thu hồi và phân phối đến đúng workload.

Chỉ xác thực client bằng mTLS tại token endpoint chưa tự động ràng buộc access token với chứng thư. Nếu cần bảo vệ bearer token khỏi bị dùng lại khi đánh cắp, AS có thể phát hành **certificate-bound access token** theo profile mTLS. Resource server phải kiểm tra bằng chứng chứng thư của kết nối API và đối chiếu thumbprint với claim `cnf` trong token. Nếu token không được ràng buộc theo cách này, ai có bearer token vẫn có thể sử dụng token theo phạm vi bearer của nó.

## 5. Client Credentials Grant hoạt động thế nào?

Luồng cơ bản:

1. Workload lấy credential từ secret manager, KMS/HSM hoặc nền tảng danh tính workload.
2. Client kết nối TLS đến token endpoint của AS.
3. Client xác thực bằng phương thức đã đăng ký.
4. Client gửi `grant_type=client_credentials` cùng scope và resource/audience nếu cần.
5. AS xác minh client, grant type, scope, resource và chính sách.
6. AS phát hành access token với quyền được cấp và thời hạn phù hợp.
7. Client gọi API bằng access token.
8. Resource server xác minh token và kiểm tra quyền trước khi thực hiện thao tác.
9. Khi token sắp hết hạn, client xin access token mới tại token endpoint bằng Client Credentials Grant.

```mermaid
sequenceDiagram
    participant W as Workload / Client
    participant AS as Authorization Server
    participant API as Resource Server
    W->>W: Lấy credential từ kho an toàn
    W->>AS: POST /token + client authentication + grant_type=client_credentials
    AS->>AS: Xác minh client và áp dụng scope/resource policy
    AS-->>W: access_token, token_type, expires_in, scope (nếu cần)
    W->>API: API request với access token
    API->>API: Xác minh token, audience, scope và policy
    API-->>W: Kết quả API
    Note over W,AS: Khi cần token mới, client thực hiện token request mới
```

Luồng này không có redirect URI, authorization code, `state`, `nonce`, ID token hoặc phiên người dùng. Nếu hệ thống yêu cầu một trong các thành phần đó để xác thực người dùng, cần xem lại việc chọn grant type.

## 6. Gửi token request

Ví dụ dưới đây dùng `client_secret_basic`. Client xác thực bằng HTTP Basic và gửi grant cùng scope trong form body:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Authorization: Basic BASE64_OF_FORM_ENCODED_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read%20inventory.read
```

Nếu AS hỗ trợ và client cần chỉ rõ resource, có thể gửi tham số `resource` theo RFC 8707:

```text
grant_type=client_credentials
scope=orders.read
resource=https://api.example.org/orders
```

`resource` xác định resource server mà client muốn nhận token cho nó; AS vẫn phải kiểm tra resource có nằm trong phạm vi client được phép hay không. Không dùng URL tùy ý để khiến AS cấp token cho API không được đăng ký.

### Request với `private_key_jwt`

Ví dụ form body rút gọn:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
client_id=billing-worker&
scope=invoices.write&
client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&
client_assertion=SIGNED_CLIENT_ASSERTION
```

Không đưa assertion vào URL hoặc log. Assertion phải được tạo mới theo từng request hoặc theo chính sách AS, có `jti` duy nhất, thời hạn ngắn và audience đúng token endpoint.

## 7. Token response và cách sử dụng

Nếu client được xác thực và policy cho phép, AS trả token response. Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "REDACTED_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read inventory.read"
}
```

Các trường chính:

| Trường | Ý nghĩa |
|---|---|
| `access_token` | Credential client gửi đến resource server |
| `token_type` | Cách trình bày token khi gọi API; ví dụ `Bearer` |
| `expires_in` | Thời gian sống còn lại tính bằng giây theo response |
| `scope` | Scope thực tế được cấp nếu cần trả về theo quy tắc OAuth |

Client không được giả định access token là JWT. Token có thể là opaque string; client thường chỉ chuyển token đến API và không tự giải mã để quyết định quyền. Nếu token là JWT, resource server mới là bên xác minh token theo audience và chính sách của nó.

### Client Credentials không trả ID token

Client Credentials là grant OAuth 2.0 cho quyền của client, không phải luồng OIDC xác thực người dùng. Token response không cần ID token và client không nên yêu cầu scope `openid` để biến grant này thành user login. Nếu cần danh tính người dùng, phải dùng luồng xác thực người dùng phù hợp và giữ rõ ngữ cảnh user/service.

### Refresh token thường không được cấp

Theo OAuth 2.0, AS **không nên** cấp refresh token cho Client Credentials Grant. Khi access token sắp hết hạn, client thường gửi một token request mới bằng chính client authentication và grant `client_credentials`. Không xây dựng vòng refresh token như thể đây là yêu cầu bắt buộc của M2M. Nếu một provider có hành vi mở rộng khác, cần hiểu chính sách và rủi ro cụ thể của nó.

## 8. Scope và nguyên tắc quyền tối thiểu

Scope mô tả nhóm quyền client yêu cầu. AS có thể cấp toàn bộ, một tập con hoặc từ chối request theo client registration và policy. Scope nên cụ thể theo API và hành động.

Ví dụ:

| Scope | Ý nghĩa dự kiến |
|---|---|
| `orders.read` | Đọc đơn hàng được phép |
| `orders.create` | Tạo đơn hàng |
| `orders.cancel` | Hủy đơn hàng theo policy |
| `inventory.read` | Đọc tồn kho |
| `inventory.adjust` | Điều chỉnh tồn kho |
| `invoices.write` | Tạo hoặc cập nhật hóa đơn theo hợp đồng API |

Không cấp `admin`, `full_access` hoặc quyền quản trị rộng cho một worker chỉ vì dễ cấu hình. Tách client theo workload và quyền cần thiết. Nếu một dịch vụ chỉ đọc đơn hàng, không cấp quyền hủy đơn hoặc chỉnh tồn kho.

Scope không nhất thiết đủ để quyết định mọi thao tác. Resource server có thể cần kiểm tra thêm tenant, vùng dữ liệu, trạng thái tài nguyên, thời gian, quan hệ giữa các dịch vụ và chính sách nghiệp vụ. Token xác thực client không biến client thành chủ sở hữu mọi tài nguyên.

## 9. Access token được kiểm tra ở Resource Server

Client nhận token không tự quyết định token hợp lệ cho API. Resource server phải xác minh theo loại token và cấu hình AS.

### Nếu access token là JWT

Resource server cần kiểm tra tối thiểu:

- Chữ ký bằng khóa tin cậy của đúng issuer, với thuật toán nằm trong allowlist.
- `iss` khớp authorization server đã cấu hình.
- `aud` chứa định danh API/resource server đang nhận token.
- `exp` chưa hết hạn và các claim thời gian khác nếu profile yêu cầu.
- Scope/permission đủ cho endpoint và hành động.
- Claim client identity như `client_id` hoặc `azp` theo profile token được dùng.
- Ràng buộc sender nếu token là mTLS-bound hoặc DPoP-bound.

### Nếu access token là opaque

Resource server có thể dùng OAuth Token Introspection để hỏi AS về trạng thái token, client, scope, audience và thời hạn. Resource server phải xác thực với introspection endpoint theo cấu hình. Kết quả introspection có thể được cache trong giới hạn chính sách, nhưng cache làm chậm thời điểm nhận biết thu hồi.

Không chấp nhận token chỉ vì request đến từ mạng nội bộ hoặc địa chỉ IP quen thuộc. Mạng nội bộ không thay thế xác minh token và authorization.

## 10. Bảo vệ credential của workload

Credential client có giá trị cao vì nó có thể được dùng để xin access token mới. Bảo vệ credential quan trọng không kém bảo vệ access token.

### Với client secret

- Sinh secret ngẫu nhiên, đủ entropy và riêng cho từng client/môi trường.
- Lưu trong secret manager hoặc hệ thống quản lý credential chuyên dụng.
- Chỉ workload cần dùng mới được đọc; áp dụng quyền tối thiểu và audit.
- Không hard-code, commit vào Git, ghi vào log hoặc đưa vào container image.
- Không gửi qua query string hoặc URL.
- Xoay định kỳ và ngay khi nghi ngờ bị lộ; có giai đoạn chuyển tiếp nếu AS hỗ trợ hai credential đồng thời.
- Thu hồi secret cũ sau khi xác nhận workload đã dùng secret mới.

### Với private key

- Ưu tiên ký trong KMS/HSM khi phù hợp để private key không rời vùng bảo vệ.
- Giới hạn principal được gọi thao tác ký và scope của key.
- Đăng ký public key với đúng client và theo dõi `kid`/certificate.
- Xoay key có kế hoạch, hỗ trợ overlap và thu hồi khẩn cấp.
- Không dùng cùng một private key cho nhiều workload không liên quan.

### Với chứng thư mTLS

- Cấp chứng thư cho đúng workload và định danh client.
- Tự động hóa gia hạn trước khi hết hạn.
- Theo dõi thu hồi, thay thế và phân phối chứng thư.
- Bảo vệ private key của chứng thư khỏi truy cập trái phép.
- Kiểm tra proxy/load balancer có truyền bằng chứng client certificate an toàn hay không; không tin một header do client bên ngoài tự đặt.

## 11. Workload identity và credential ngắn hạn

Trong cloud hoặc nền tảng điều phối container, workload có thể nhận danh tính từ môi trường chạy thay vì giữ một secret tĩnh dài hạn. Một identity provider có thể cấp assertion ngắn hạn hoặc nền tảng có thể liên kết danh tính workload với AS để xin access token.

Lợi ích thường có:

- Giảm secret tĩnh nằm trong cấu hình và pipeline.
- Gắn credential với workload, service account, namespace hoặc cloud role.
- Có thể tự động cấp, gia hạn và thu hồi danh tính.
- Dễ audit workload nào đã xin token.

Nhưng workload identity không tự an toàn nếu metadata endpoint, service account token, node credential hoặc quyền workload bị lộ. Cần ràng buộc audience, subject, issuer, thời hạn và môi trường chạy; không chấp nhận assertion chỉ vì nó được phát hành bởi một hệ thống nội bộ.

## 12. Cache access token và xin token mới

Client Credentials thường tạo token mới bằng token request thay vì refresh token. Để giảm tải AS, client có thể cache access token trong bộ nhớ theo một khóa ngữ cảnh gồm:

- Client identity và issuer.
- Resource/audience cần truy cập.
- Tập scope thực tế được cấp.
- Kiểu sender constraint hoặc chứng thư/khóa gắn với token nếu có.
- Các yếu tố policy khác ảnh hưởng đến token.

Client chỉ tái sử dụng token cho request phù hợp với audience và scope. Không dùng token cấp cho API đơn hàng để gọi API thanh toán. Không dùng token của workload A cho workload B chỉ vì cả hai có thể đọc cùng một API.

Nên ngừng sử dụng token trước `expires_in` một khoảng đệm nhỏ để tránh lệch đồng hồ và độ trễ mạng. Khi nhiều request đồng thời cùng cần token mới, dùng single-flight/lock để tránh hàng loạt request cùng xin token. Khi AS lỗi tạm thời, áp dụng timeout, retry có backoff và jitter; không retry vô hạn hoặc gửi lại credential trong log.

Không cache token lâu hơn `exp` và không dùng token đã hết hạn vì API nội bộ “có vẻ vẫn chấp nhận”. Nếu token bị thu hồi hoặc client bị disable, cache cục bộ có thể chưa biết ngay; cần TTL ngắn và cơ chế cập nhật trạng thái theo mức rủi ro.

## 13. Sender-constrained token cho M2M

Bearer access token có thể được sử dụng bởi bất kỳ bên nào sở hữu token. Nếu token bị lấy cắp, kẻ tấn công có thể phát lại nó trong thời hạn còn hiệu lực. Với workload có rủi ro cao, cân nhắc sender-constrained token:

- **mTLS-bound access token:** token được ràng buộc với chứng thư client; resource server kiểm tra chứng thư của kết nối và claim `cnf` tương ứng.
- **DPoP-bound access token:** token gắn với public key của client; client tạo proof cho từng request và resource server xác minh proof theo DPoP profile.

Sender constraint làm giảm giá trị của token bị đánh cắp riêng lẻ, nhưng không ngăn kẻ tấn công chiếm luôn private key, chứng thư hoặc runtime của workload. Cần bảo vệ cả token và khóa/proof material.

## 14. Phân quyền service-to-service và audit

Resource server nên xác định rõ service principal nào đang gọi API và ghi lại hành động với client identity. Nếu API cần phân biệt người dùng khởi tạo một công việc với service thực thi công việc đó, cần giữ hai ngữ cảnh riêng:

- **Actor/workload:** dịch vụ trực tiếp gửi request và được xác thực bằng access token M2M.
- **Initiating user (nếu có):** người dùng khởi tạo tác vụ, được xác thực bằng một cơ chế tin cậy riêng và chỉ được truyền theo hợp đồng đã xác minh.

Không cho client tự gắn `X-User-Id` hoặc `X-Role` rồi API tin ngay. Nếu cần truyền actor context, dùng token exchange, delegated authorization hoặc cơ chế assertion được xác minh, có audience, issuer, thời hạn và chính sách rõ ràng. Access token Client Credentials mặc định đại diện cho client, không đại diện cho người dùng.

Audit log nên ghi client identity, audience/resource, scope, endpoint, kết quả, correlation ID và thời điểm. Không ghi secret, private key, assertion đầy đủ hoặc access token. Log phải đủ để truy vết nhưng không trở thành nơi lưu credential.

## 15. Lỗi thường gặp và cách xử lý

| Lỗi | Nguyên nhân/hậu quả | Cách xử lý |
|---|---|---|
| Dùng Client Credentials cho user login | Không có user identity/ID token; sai ngữ cảnh quyền | Dùng OIDC flow tương tác phù hợp khi cần người dùng |
| Dùng một client secret cho nhiều service | Một lần lộ credential ảnh hưởng nhiều workload | Tách client identity và credential theo workload/môi trường |
| Đặt secret trong source hoặc image | Credential có thể bị sao chép từ repository/artifact | Secret manager, KMS/HSM và quyền tối thiểu |
| Gửi secret trong URL | URL thường xuất hiện trong log, history và telemetry | Dùng phương thức client authentication tại token endpoint qua TLS |
| Coi client auth thành công là được toàn quyền | Client có thể nhận quyền vượt nhu cầu | AS kiểm tra scope/resource/policy; API kiểm tra từng request |
| Yêu cầu scope quá rộng | Tăng tác động khi credential/token bị lộ | Least privilege và scope tách theo hành động |
| Không kiểm tra audience tại API | Token dành cho API khác bị chấp nhận | Xác minh `aud` đúng resource server |
| Giải mã JWT rồi tin payload | Payload có thể bị sửa hoặc token chưa xác minh | Xác minh chữ ký/issuer/audience/thời hạn trước khi tin claim |
| Cho rằng mọi token là JWT | Client/API xử lý sai opaque token | Tuân theo token format và introspection policy của AS |
| Dùng refresh token mặc định cho Client Credentials | Tăng credential tồn tại và sai kỳ vọng grant | Xin access token mới bằng client authentication khi cần |
| Không xoay secret/key/certificate | Credential bị lộ có thể tồn tại lâu | Rotation có lịch, audit và emergency revoke |
| Không chống replay client assertion | Assertion bị chặn có thể được dùng lại | `jti` duy nhất, `exp` ngắn và replay detection |
| Dùng bearer token cho mọi workload | Token bị đánh cắp có thể bị phát lại | Cân nhắc mTLS/DPoP sender constraint |
| Không giới hạn retry token endpoint | Sự cố AS tạo tải dây chuyền | Timeout, backoff, jitter, circuit breaker và rate limit |
| Tin header user do service tự gửi | Giả mạo người dùng hoặc quyền | Xác minh actor context bằng cơ chế tin cậy riêng |

## 16. Ví dụ hoàn chỉnh: worker đọc dữ liệu đơn hàng

Một worker báo cáo cần đọc đơn hàng từ API. Worker có client registration `report-worker`, chỉ được phép dùng Client Credentials và scope `orders.read`. AS cấp token cho audience `https://api.example.org/orders`.

```text
Client registration:
  client_id: report-worker
  grant_types: client_credentials
  token_endpoint_auth_method: private_key_jwt
  allowed_scopes: orders.read
  allowed_resources: https://api.example.org/orders

Token request:
  grant_type=client_credentials
  scope=orders.read
  resource=https://api.example.org/orders
  client_assertion_type=...
  client_assertion=SIGNED_ASSERTION

API request:
  Authorization: Bearer ACCESS_TOKEN

Resource Server checks:
  signature / introspection result
  issuer = trusted AS
  audience = https://api.example.org/orders
  scope contains orders.read
  client identity = report-worker (according to token profile)
  token is not expired or revoked under the configured policy
```

Nếu worker thử gọi API thanh toán, audience không khớp và API phải từ chối. Nếu worker thử dùng `orders.cancel`, scope không đủ và API phải từ chối. Nếu private key bị lộ, đội vận hành thu hồi key registration, dừng cấp token cho client và đánh giá token/hoạt động đã phát sinh.

## 17. Danh sách kiểm tra triển khai M2M

- Client có thực sự cần danh tính service thay vì danh tính người dùng không?
- Client có phải confidential client và có thể giữ credential an toàn không?
- Mỗi workload/môi trường có client registration riêng không?
- Grant type có giới hạn đúng `client_credentials` không?
- Phương thức xác thực client có được đăng ký rõ và dùng qua TLS không?
- Secret/private key/chứng thư có được lưu trong kho an toàn, giới hạn quyền và audit không?
- Có lịch xoay credential và quy trình thu hồi khẩn cấp không?
- Scope có tối thiểu và tách theo hành động không?
- Resource/audience có được giới hạn theo API đích không?
- AS có cấp đúng tập scope và thời hạn token không?
- Client có xử lý token opaque/JWT theo hợp đồng mà không giả định sai định dạng không?
- Resource server có xác minh issuer, audience, chữ ký/trạng thái, thời hạn, scope và sender constraint không?
- Token có được cache theo client/resource/scope, có thời gian đệm và chống stampede không?
- Client có xin token mới thay vì mặc định dùng refresh token trong Client Credentials không?
- Có timeout, backoff, rate limit và xử lý lỗi AS không?
- Audit log có nhận diện workload nhưng không ghi credential/token không?
- Nếu có user context, nó có được truyền và xác minh riêng thay vì giả mạo qua header không?
- Đã kiểm thử secret sai, client bị disable, scope vượt quyền, audience sai, token hết hạn, assertion replay và key rotation chưa?

## 18. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 – RFC 6749:** Client Credentials Grant, client authentication và token endpoint.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị bảo vệ client, token và grant trong triển khai hiện đại.
- **OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens – RFC 8705:** xác thực client bằng mTLS và token ràng buộc chứng thư.
- **OAuth 2.0 JWT Profile for Client Authentication – RFC 7523:** JWT bearer assertion và JWT client authentication.
- **Resource Indicators for OAuth 2.0 – RFC 8707:** tham số `resource` để chỉ rõ resource server.
- **OAuth 2.0 Token Introspection – RFC 7662:** kiểm tra trạng thái opaque access token.
- **OAuth 2.0 Token Revocation – RFC 7009:** thu hồi token tại authorization server.
- **OAuth 2.0 Demonstrating Proof of Possession (DPoP) – RFC 9449:** ràng buộc token với khóa của client bằng proof cho request.

Client Credentials Grant cho phép workload chứng minh danh tính của chính nó và nhận access token có quyền giới hạn. Thiết kế an toàn cần đăng ký client riêng, chọn phương thức xác thực phù hợp, bảo vệ credential, xin scope/resource tối thiểu và để resource server xác minh token trước khi thực hiện hành động. Khi cần danh tính người dùng, phải dùng một cơ chế ủy quyền/xác thực có ngữ cảnh người dùng rõ ràng thay vì gán nhầm quyền service thành quyền user.
