# Client Credentials Grant và chủ thể không phải người dùng

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, các dịch vụ thường cần gọi API của dịch vụ khác mà không có người dùng cuối trực tiếp tham gia. Ví dụ, dịch vụ lập hóa đơn đọc dữ liệu đơn hàng, một workload đồng bộ kho hàng, hoặc tiến trình nền tổng hợp báo cáo. OAuth 2.0 cung cấp **Client Credentials Grant** cho tình huống này: client xác thực chính danh tính ứng dụng/workload của mình với authorization server và nhận access token đại diện cho client đó.

Điểm quan trọng là token được cấp theo quyền của client, không phải quyền được ủy quyền từ một người dùng đang đăng nhập. Không có bước redirect trình duyệt, không có người dùng nhập mật khẩu và không có ID token chỉ vì client đã nhận access token. Nếu dịch vụ cần hành động thay mặt một người dùng cụ thể, Client Credentials Grant đơn thuần không mang theo sự ủy quyền đó; cần một mô hình delegated authorization phù hợp.

OAuth 2.0 là framework ủy quyền; OpenID Connect bổ sung lớp xác thực người dùng. Client Credentials Grant thuộc OAuth 2.0 và phục vụ giao tiếp machine-to-machine. Bài học áp dụng cho backend, API, workload trên cloud, container, batch job và dịch vụ nói chung; không phụ thuộc Java hay Spring Security.

## 1. Machine-to-machine là gì?

Machine-to-machine (M2M) là giao tiếp giữa các thành phần phần mềm mà không có người dùng cuối trực tiếp tham gia vào mỗi lần gọi. Mỗi thành phần có thể chạy trên máy chủ, container, máy ảo, nền tảng cloud hoặc môi trường tự động hóa.

Một số tình huống điển hình:

- Dịch vụ đơn hàng gọi dịch vụ kho để kiểm tra tồn kho.
- Dịch vụ hóa đơn lấy dữ liệu đơn hàng để tạo hóa đơn.
- Tiến trình nền gửi báo cáo định kỳ đến API phân tích.
- Workload triển khai phần mềm gọi API quản lý hạ tầng.
- Dịch vụ đồng bộ dữ liệu giữa hai hệ thống của cùng tổ chức.

Trong các tình huống này, hệ thống cần biết **workload nào** đang gọi, workload được phép truy cập tài nguyên nào và quyền đó có hiệu lực trong phạm vi nào. Không nhất thiết có một người dùng để xác thực ở thời điểm gọi API.

Mỗi workload nên có một danh tính client riêng. Nếu mọi dịch vụ dùng chung một credential, hệ thống khó giới hạn quyền, truy vết hoạt động và thu hồi một thành phần bị xâm nhập mà không ảnh hưởng các thành phần khác.

## 2. Client Credentials Grant giải quyết vấn đề gì?

Client Credentials Grant cho phép confidential client đổi credential của chính mình lấy access token. Authorization server xác thực client, đánh giá quyền đã cấp cho client và phát hành token phù hợp với tài nguyên, scope và policy.

Luồng này phù hợp khi:

- Client là một ứng dụng hoặc workload có thể bảo vệ credential.
- Quyền truy cập thuộc về chính client hoặc workload.
- Không cần sự đồng ý trực tiếp của người dùng cuối tại mỗi lần cấp token.
- Authorization server có thể xác định rõ client được phép gọi API nào.

Luồng này không phù hợp khi dịch vụ cần đại diện cho người dùng cụ thể, cần consent của người dùng, hoặc cần chứng minh người dùng đã xác thực bằng OIDC. Khi đó, cần một grant hoặc token exchange có ngữ cảnh người dùng.

## 3. Chủ thể của access token là client/workload

Trong luồng người dùng, token thường gắn với một người dùng đã xác thực hoặc một quyền được ủy quyền từ người dùng. Trong Client Credentials Grant, token đại diện cho client đã xác thực.

Ví dụ, dịch vụ báo cáo có thể nhận token với quyền report.read. Resource server hiểu rằng request đến từ workload báo cáo được cấp quyền đọc báo cáo. Token đó không chứng minh nhân viên nào đã đăng nhập, cũng không chứng minh một người dùng cụ thể đã đồng ý cho hành động đó.

Cần phân biệt:

| Khái niệm | Ý nghĩa trong Client Credentials |
|---|---|
| Client | Ứng dụng/workload đã đăng ký với authorization server |
| Client ID | Định danh của client registration |
| Client credential | Secret, private key, certificate hoặc bằng chứng workload identity |
| Subject của token | Principal mà token đại diện; với profile và policy phù hợp thường là client/workload |
| Resource server | API nhận và kiểm tra access token |
| Scope | Quyền mà authorization server cấp cho client |
| End user | Không tham gia trực tiếp vào grant này |

Với JWT access token theo một profile đã thống nhất, claim sub có thể đại diện cho principal là client trong grant này. Một số hệ thống còn có claim client_id hoặc claim riêng để biểu diễn ứng dụng. Với access token opaque, resource server không thể tự đọc subject mà cần introspection hoặc cơ chế xác minh được authorization server cung cấp. Không tự giả định tên claim hoặc cấu trúc token; phải theo hợp đồng của issuer.

## 4. Luồng Client Credentials Grant

Client gửi token request đến token endpoint bằng grant_type=client_credentials và xác thực theo phương thức đã đăng ký. Authorization server kiểm tra client, grant, scope, resource và policy trước khi phát hành access token.

~~~mermaid
sequenceDiagram
    participant S as Service Client
    participant V as Secret/Key Store
    participant AS as Authorization Server
    participant API as Resource Server
    S->>V: Lấy credential hoặc yêu cầu ký
    V-->>S: Credential/bằng chứng dùng được
    S->>AS: POST /token, grant_type=client_credentials
    Note over S,AS: Client authentication theo registration
    AS->>AS: Xác minh client và policy
    AS->>AS: Kiểm tra scope, resource và grant
    AS-->>S: Access token và expires_in
    S->>API: Request với Bearer access token
    API->>API: Xác minh token và quyền
    API-->>S: Kết quả API
~~~

Không có authorization endpoint, redirect URI, authorization code hoặc giao diện consent trong luồng chuẩn này. Client gọi trực tiếp token endpoint từ môi trường server hoặc workload tin cậy.

## 5. Ví dụ token request

Ví dụ dưới đây dùng client_secret_basic để minh họa. Client ID và secret phải được quản lý riêng; giá trị trong ví dụ chỉ là placeholder.

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_ENCODED_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
~~~

Authorization server xác thực client qua phương thức đã đăng ký, sau đó kiểm tra client có quyền yêu cầu inventory.read hay không. Nếu hệ thống hỗ trợ tham số resource theo RFC 8707, client có thể chỉ định tài nguyên đích để token được giới hạn audience phù hợp.

Không gửi client_secret trong URL hoặc query string. Không ghi Authorization header hay body chứa credential vào access log, trace hoặc công cụ giám sát.

## 6. Ví dụ token response

Nếu request hợp lệ, authorization server có thể trả về:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory.read"
}
~~~

Response minh họa cho biết token là Bearer token, có thời hạn 300 giây và scope được cấp là inventory.read. Token thực tế có thể là chuỗi opaque hoặc JWT tùy thiết kế authorization server.

Thông thường Client Credentials Grant không trả refresh token. Theo OAuth 2.0, authorization server không nên phát hành refresh token cho grant này trong luồng chuẩn; client thường xác thực lại tại token endpoint khi cần access token mới. Nếu một provider có cơ chế gia hạn riêng, cần hiểu rõ hợp đồng và vòng đời của nó, không tự giả định refresh token luôn có mặt.

## 7. Client authentication là nền tảng của grant

Client Credentials Grant dành cho confidential client. Client phải chứng minh danh tính bằng phương thức đã đăng ký, ví dụ:

- client_secret_basic: client gửi client ID và secret qua HTTP Basic trên TLS.
- private_key_jwt: client ký JWT assertion bằng private key; authorization server xác minh bằng public key đã đăng ký.
- tls_client_auth: client chứng minh quyền sở hữu certificate qua mutual TLS.
- self_signed_tls_client_auth: client dùng certificate tự ký đã được đăng ký theo policy.

Không phải authorization server nào cũng hỗ trợ mọi phương thức. Cần cấu hình client registration rõ ràng và chọn phương thức phù hợp với môi trường vận hành.

Client ID là định danh công khai, không phải bí mật. Secret được đóng gói trong ứng dụng phân phối cho người dùng có thể bị trích xuất. Vì vậy, không dùng Client Credentials Grant trực tiếp từ SPA hoặc ứng dụng mobile như một cách giấu secret. Nếu frontend cần gọi API, hãy dùng luồng phù hợp với public client hoặc một backend tin cậy làm confidential client.

## 8. Chọn credential cho workload

Credential phải phù hợp với cách workload được triển khai và mức độ tin cậy của môi trường.

| Credential | Cách hoạt động | Lưu ý vận hành |
|---|---|---|
| Client secret | Bí mật đối xứng do authorization server cấp | Lưu trong secret manager, xoay vòng và thu hồi định kỳ |
| Private key | Client ký assertion hoặc proof bằng khóa riêng | Ưu tiên HSM/KMS hoặc workload key store, không export nếu có thể |
| Certificate mTLS | Client chứng minh sở hữu private key tương ứng certificate | Quản lý PKI, hạn dùng, trust chain và revocation |
| Workload identity federation | Workload chứng minh danh tính với nền tảng tin cậy để đổi lấy credential/token | Ràng buộc issuer, subject, audience và policy môi trường |

Với workload trên cloud hoặc nền tảng container, có thể dùng identity federation hoặc credential ngắn hạn thay cho secret tĩnh dài hạn. Cơ chế cụ thể tùy nền tảng, nhưng nguyên tắc là authorization server chỉ tin một issuer và workload identity đã cấu hình, không tin các giá trị do request tự khai báo.

### Web backend

Web backend có môi trường server-side để giữ credential và thường có thể là confidential client. Backend có thể dùng Client Credentials để gọi API nội bộ thay mặt chính dịch vụ. Nếu request bắt nguồn từ một người dùng đang đăng nhập, backend cần giữ riêng user/delegation context; không thay token người dùng bằng token client-only rồi coi hai loại quyền là tương đương.

### SPA và mobile

SPA chạy trong browser và ứng dụng mobile phân phối cho người dùng là public client trong phần lớn trường hợp. Không nhúng client secret hoặc private key dùng chung vào bundle hay binary để gọi Client Credentials. Nếu cần M2M, hãy đặt confidential client ở backend/BFF hoặc workload tin cậy; frontend dùng luồng public-client phù hợp để đại diện người dùng.

### Service-to-service và workload

Đây là môi trường điển hình cho Client Credentials: mỗi service hoặc workload có registration và credential riêng, audience rõ, scope tối thiểu và chính sách xoay vòng/thu hồi. Container, batch job và cloud workload nên ưu tiên danh tính workload ngắn hạn hoặc federation khi nền tảng hỗ trợ.

## 9. Scope và audience giới hạn quyền

Scope mô tả loại thao tác hoặc quyền mà client yêu cầu. Ví dụ:

~~~text
inventory.read
inventory.reserve
invoice.create
report.read
~~~

Authorization server quyết định scope nào được cấp dựa trên client registration, policy, resource và các ràng buộc khác. Client không thể tự mở rộng quyền chỉ bằng cách gửi thêm scope trong request.

Audience hoặc resource xác định API/tài nguyên mà token được phát hành để truy cập. Scope inventory.read không có nghĩa token có thể dùng ở mọi API. Resource server cần kiểm tra token được phát hành cho chính nó hoặc resource phù hợp.

Một token tốt nên giới hạn đồng thời:

- Client/workload được đại diện.
- Audience/resource đích.
- Scope cần thiết.
- Thời hạn sử dụng.
- Sender constraint nếu hệ thống hỗ trợ và cần thiết.

Không dùng một token quyền rộng cho mọi microservice. Tách scope và audience giúp giảm thiệt hại nếu token bị lộ.

## 10. Phân biệt client authentication và API authorization

Client authentication chứng minh workload tại token endpoint. API authorization là quyết định của resource server về việc request cụ thể có được phép truy cập tài nguyên hay không.

Ví dụ, dịch vụ đồng bộ kho hàng xác thực thành công với authorization server. Điều đó không có nghĩa dịch vụ được phép đọc hóa đơn, sửa thông tin nhân viên hoặc xóa đơn hàng. Authorization server chỉ cấp những scope và audience được policy cho phép; resource server tiếp tục kiểm tra quyền trên endpoint, đối tượng và tenant cụ thể.

| Lớp | Câu hỏi |
|---|---|
| Client authentication | Workload nào đang xin token? |
| Token issuance policy | Workload được cấp scope/resource nào? |
| Token validation | Token có hợp lệ và dành cho API này không? |
| API authorization | Workload có được thực hiện hành động trên tài nguyên cụ thể không? |

Không bỏ qua kiểm tra quyền ở resource server chỉ vì client đã được xác thực tại token endpoint.

## 11. Xác minh access token tại resource server

Resource server phải xác minh access token theo định dạng và hợp đồng issuer.

Nếu token là JWT, các kiểm tra thường gồm:

- Chữ ký hợp lệ với khóa tin cậy của issuer.
- Issuer khớp chính xác cấu hình.
- Audience chứa resource server hoặc resource identifier phù hợp.
- Thời hạn exp chưa hết; xử lý nbf/iat theo profile.
- Thuật toán nằm trong allow-list; không chấp nhận thuật toán do token tự chọn ngoài policy.
- Scope đủ cho endpoint.
- Client/workload identity phù hợp với policy.
- Tenant, actor hoặc claim bổ sung được kiểm tra nếu ứng dụng có dùng.

Nếu token là opaque, resource server có thể dùng introspection endpoint hoặc cơ chế xác minh khác do authorization server hỗ trợ. Không giải mã một chuỗi opaque hoặc tự đoán claim. Introspection cần được gọi qua kênh bảo mật và cache theo policy để cân bằng hiệu năng với độ trễ thu hồi.

Không chấp nhận ID token làm access token. ID token chứng minh sự kiện xác thực cho OIDC client; API cần access token có audience và quyền dành cho resource server.

## 12. Token subject không phải người dùng cuối

Trong Client Credentials Grant, token đại diện cho client/workload. Resource server không được tự suy ra một người dùng cuối từ client ID hoặc subject của token.

Nếu API cần biết người dùng nào đã yêu cầu một hành động, cần có ngữ cảnh delegated identity riêng, chẳng hạn access token được cấp qua luồng người dùng hoặc token exchange theo profile được hệ thống hỗ trợ. Một dịch vụ có thể vừa có danh tính workload vừa chuyển tiếp danh tính người dùng, nhưng phải giữ rõ hai chủ thể.

Ví dụ:

- Workload principal: billing-worker.
- User principal: employee-482.
- Actor: billing-worker thực hiện thao tác thay mặt employee-482.

Mô hình actor/subject phải được thể hiện bằng token hoặc context đã được tin cậy, không tự thêm header X-User-ID do client gửi rồi coi đó là danh tính xác thực.

## 13. Khi nào Client Credentials không phù hợp?

Không dùng Client Credentials Grant nếu yêu cầu nghiệp vụ cần:

- Người dùng đăng nhập và được nhận diện.
- Consent của người dùng cho quyền truy cập dữ liệu cá nhân.
- Quyền thay mặt một người dùng cụ thể.
- MFA, auth_time hoặc assurance của người dùng làm điều kiện.
- Phân quyền theo vai trò của người dùng đang thao tác.

Các trường hợp đó cần một luồng có người dùng, ví dụ Authorization Code Flow với OIDC cho đăng nhập, OAuth delegated authorization cho quyền truy cập thay mặt người dùng, hoặc token exchange/on-behalf-of nếu hệ thống và authorization server hỗ trợ.

Client Credentials có thể được dùng cho một dịch vụ nền thực hiện công việc theo lịch hoặc xử lý tác vụ hệ thống, nhưng không tự chứng minh rằng người dùng đã đồng ý hoặc khởi tạo từng thao tác. Nếu công việc bắt nguồn từ yêu cầu người dùng, hệ thống phải giữ và kiểm tra delegated context theo policy.

## 14. Cấp và cache access token an toàn

Không cần gọi token endpoint cho mọi API request. Client có thể cache access token cho đúng client, audience/resource và tập scope, đến gần thời điểm hết hạn. Cache phải được phân vùng để token của workload hoặc môi trường này không bị dùng cho workload khác.

Các nguyên tắc:

- Cache token trong bộ nhớ hoặc kho được bảo vệ phù hợp.
- Chỉ tái sử dụng token khi audience/resource và scope đáp ứng request.
- Không dùng token gần hết hạn nếu thời gian gọi API có thể vượt thời hạn còn lại.
- Làm mới token trước khi hết hạn một khoảng nhỏ có tính đến clock skew và độ trễ mạng.
- Dùng single-flight hoặc khóa đồng bộ để nhiều thread không đồng thời xin nhiều token giống nhau.
- Không cache vô thời hạn và không bỏ qua revocation policy.
- Không log token hoặc đưa token vào metrics label.

Với opaque token có introspection, resource server có thể cache kết quả introspection trong khoảng thời gian phù hợp. Cache quá lâu làm chậm hiệu lực thu hồi; cache quá ngắn tăng tải authorization server. Thời hạn cache cần dựa trên rủi ro và SLA.

## 15. Thời hạn token, rotation và revocation

Access token M2M nên có thời hạn phù hợp với rủi ro, độ nhạy cảm của API và khả năng xin token mới. Token quá dài làm tăng thời gian khai thác nếu bị lộ; token quá ngắn có thể tăng tải token endpoint và gây gián đoạn khi authorization server không sẵn sàng.

Khi credential của client bị xoay hoặc thu hồi:

- Credential mới cần được triển khai và xác minh trước khi credential cũ bị loại bỏ nếu rotation theo kế hoạch.
- Khi có dấu hiệu compromise, thu hồi credential cũ theo quy trình khẩn cấp.
- Đánh giá các grant và token đã phát hành từ client đó.
- Thu hồi refresh token/grant nếu hệ thống có cấp theo policy riêng.
- Hiểu rằng JWT access token tự chứa có thể vẫn được chấp nhận đến exp nếu resource server không kiểm tra trạng thái thu hồi.
- Dùng introspection, denylist, token lifetime ngắn hoặc sender-constrained token theo nhu cầu.

Đổi client secret không tự động làm mọi access token đã phát hành mất hiệu lực. Cần phối hợp authorization server và resource server để thực thi chiến lược thu hồi.

## 16. Sender-constrained token cho workload nhạy cảm

Bearer token có thể được sử dụng bởi bất kỳ bên nào sở hữu token. Nếu token bị đánh cắp, kẻ tấn công có thể sử dụng token trong thời gian còn hiệu lực nếu không có biện pháp bổ sung.

Với workload nhạy cảm, có thể cân nhắc:

- **mTLS certificate-bound access token:** token được ràng buộc với certificate; resource server yêu cầu client trình chứng thư phù hợp.
- **DPoP:** client tạo proof bằng private key theo cơ chế DPoP và resource server xác minh proof cùng token binding.
- **Network policy:** giới hạn đường gọi API theo vùng mạng hoặc workload identity; đây là lớp bổ sung, không thay thế token validation.
- **Short-lived token:** giảm cửa sổ khai thác khi token bị lộ.

Sender constraint cần được hỗ trợ xuyên suốt authorization server, client và resource server. Không tuyên bố token được ràng buộc chỉ vì client đã dùng mTLS để xác thực tại token endpoint; cần kiểm tra token có binding claim hoặc cơ chế tương ứng theo profile.

## 17. Bảo vệ workload credential và môi trường chạy

Credential M2M thường tồn tại lâu hơn một request, vì vậy cần bảo vệ ở cả nơi lưu, nơi phân phối và nơi sử dụng.

- Dùng secret manager, KMS, HSM hoặc workload identity platform.
- Cấp credential riêng cho từng workload, tenant và môi trường.
- Hạn chế quyền đọc secret và quyền sử dụng private key.
- Không commit credential vào repository hoặc image container.
- Không đưa secret vào biến môi trường có thể bị lộ qua process inspection nếu có lựa chọn an toàn hơn.
- Xoay credential định kỳ và có quy trình thu hồi khẩn cấp.
- Giới hạn network egress đến token endpoint và API cần thiết.
- Theo dõi client nào xin token, scope/resource nào được yêu cầu và tần suất bất thường.
- Không chia sẻ credential giữa môi trường development, test và production.

Workload identity federation có thể giảm nhu cầu lưu secret dài hạn. Tuy nhiên, trust policy cần giới hạn chính xác issuer, subject, audience, namespace, service account, repository hoặc thuộc tính môi trường tương ứng. Không cấp quyền chỉ dựa trên tên workload do request tự khai báo.

## 18. Multi-tenant và phân quyền workload

Trong hệ thống nhiều tenant, client identity và tenant context cần được kiểm tra rõ. Một client có thể được phép hoạt động cho một tenant, nhiều tenant hoặc chỉ một tập resource. Không tin tenant ID do caller gửi trong header nếu không được ràng buộc với credential và policy đã xác minh.

Một mô hình có thể gồm:

- Client registration xác định workload.
- Tenant authorization mapping xác định tenant mà workload được phép phục vụ.
- Audience xác định API đích.
- Scope xác định thao tác được phép.
- Resource server kiểm tra tenant ownership của tài nguyên trước khi trả dữ liệu.

Token có claim tenant nếu được authorization server phát hành theo hợp đồng đáng tin cậy; resource server vẫn phải kiểm tra tài nguyên thực tế thuộc tenant đó. Không coi scope rộng là quyền truy cập mọi tenant.

## 19. Xử lý lỗi và khả năng phục hồi

Token endpoint có thể tạm thời không khả dụng, client authentication có thể thất bại hoặc client có thể yêu cầu scope không được cấp.

| Lỗi | Ý nghĩa thường gặp | Hướng xử lý |
|---|---|---|
| invalid_client | Client authentication sai hoặc client registration không hợp lệ | Kiểm tra credential, auth method, certificate, assertion và registration |
| invalid_scope | Scope yêu cầu không hợp lệ hoặc không được phép | Kiểm tra scope policy và xin đúng quyền |
| invalid_target | Resource/audience không được chấp nhận nếu provider dùng tham số resource | Kiểm tra resource identifier đã đăng ký |
| temporarily_unavailable | Authorization server tạm thời không xử lý được | Retry có backoff và jitter trong giới hạn |
| server_error | Lỗi nội bộ authorization server | Ghi correlation ID, theo dõi và retry có giới hạn |
| 401 tại API | Token thiếu, sai hoặc hết hạn | Xác minh token; xin token mới nếu phù hợp |
| 403 tại API | Token hợp lệ nhưng không đủ quyền | Không retry vô hạn; yêu cầu cấp quyền hoặc sửa policy |

Không retry liên tục khi invalid_client hoặc invalid_scope vì lỗi thường không tự hết. Với lỗi tạm thời, dùng exponential backoff, jitter, circuit breaker và giới hạn tổng thời gian. Client nên có token cache đủ để tránh mọi request phụ thuộc đồng thời vào token endpoint.

## 20. Ví dụ tổng hợp: dịch vụ hóa đơn đọc dữ liệu đơn hàng

Một hệ thống có hai workload: order-service quản lý đơn hàng và invoice-worker tạo hóa đơn theo lịch. Invoice-worker cần đọc đơn hàng nhưng không cần quyền sửa hoặc xóa đơn.

Tổ chức đăng ký invoice-worker là confidential client. Authorization server cho phép client dùng private_key_jwt và cấp scope orders.read cho audience order-api. Private key được giữ trong KMS; workload chỉ được quyền ký assertion cho client registration của mình.

Khi chạy, invoice-worker tạo JWT assertion ngắn hạn với client_id trong iss/sub, audience là token endpoint theo hợp đồng, jti duy nhất, iat và exp ngắn. Workload gửi Client Credentials token request với scope orders.read. Authorization server xác minh assertion, client registration và policy, sau đó trả access token ngắn hạn.

Invoice-worker gọi order-api bằng access token. Resource server xác minh chữ ký/issuer/audience/thời hạn và scope orders.read, sau đó kiểm tra tenant và quyền trên từng đơn hàng. Token không đại diện cho nhân viên nào; nó đại diện cho invoice-worker. Nếu cần ghi nhận người yêu cầu tạo hóa đơn, hệ thống phải truyền một user/delegation context đã được xác minh qua cơ chế riêng.

Nếu invoice-worker bị xâm nhập, tổ chức thu hồi credential, chặn workload identity, đánh giá token đã cấp và áp dụng revocation policy. Các dịch vụ khác có credential riêng nên không cần bị vô hiệu hóa hàng loạt.

## 21. Checklist triển khai Client Credentials Grant

Trước khi đưa M2M integration vào production, hãy xác nhận:

- [ ] Client đại diện cho workload và không giả định có người dùng cuối.
- [ ] Client được đăng ký là confidential client và dùng phương thức authentication phù hợp.
- [ ] Credential riêng cho từng workload, môi trường và phạm vi cần thiết.
- [ ] Secret/private key/certificate được lưu trong vùng bảo vệ phù hợp.
- [ ] Token request chỉ dùng grant_type=client_credentials và gửi qua HTTPS.
- [ ] Scope được cấp theo least privilege; audience/resource được giới hạn.
- [ ] Resource server xác minh token và kiểm tra quyền trên từng API/tài nguyên.
- [ ] Không dùng ID token thay access token.
- [ ] Không dùng Client Credentials để giả lập delegated user authorization.
- [ ] Có quy trình token cache, expiry, retry, backoff và circuit breaker.
- [ ] Hiểu rõ refresh token có được cấp hay không; không giả định grant này luôn có refresh token.
- [ ] Có credential rotation, emergency revocation và xử lý token đã phát hành.
- [ ] Cân nhắc mTLS/DPoP sender constraint cho API và workload nhạy cảm.
- [ ] Có ranh giới tenant, resource và workload identity rõ ràng.
- [ ] Log audit không chứa secret, assertion đầy đủ hoặc access token.
- [ ] Có kiểm thử invalid_client, invalid_scope, token hết hạn, audience sai, credential bị thu hồi và authorization server gián đoạn.

## 22. Những điểm cần ghi nhớ

- Client Credentials Grant cho phép confidential client xin access token bằng danh tính của chính ứng dụng/workload.
- Không có người dùng cuối trực tiếp tham gia; token đại diện cho client principal theo hợp đồng của authorization server.
- Client authentication chứng minh workload tại token endpoint; resource server vẫn phải xác minh token và authorization policy.
- Scope giới hạn thao tác; audience/resource giới hạn API đích. Cần áp dụng least privilege cho cả hai.
- Không dùng Client Credentials Grant để đăng nhập người dùng hoặc thay thế delegated authorization.
- Client Credentials Grant thông thường không phát hành refresh token; client xác thực lại để xin access token mới theo policy.
- Public client như SPA/mobile không thể giữ secret tĩnh an toàn; không nhúng credential dùng chung vào ứng dụng phân phối.
- Credential cần được lưu, xoay vòng, thu hồi và giám sát theo vòng đời workload.
- Bearer token có thể bị sử dụng nếu bị đánh cắp; cân nhắc token ngắn hạn và sender constraint khi phù hợp.
- Token revocation và credential revocation không tự động làm mọi JWT access token cũ mất hiệu lực nếu resource server không kiểm tra trạng thái.

Khi thiết kế giao tiếp machine-to-machine, hãy xác định workload nào đang gọi, nó đại diện cho chủ thể nào, API nào là audience, scope nào là tối thiểu và credential sẽ được bảo vệ/thu hồi ra sao. Tách biệt danh tính workload khỏi danh tính người dùng giúp hệ thống tự động hóa có quyền rõ ràng, kiểm toán được và giới hạn thiệt hại khi một dịch vụ bị xâm nhập.

