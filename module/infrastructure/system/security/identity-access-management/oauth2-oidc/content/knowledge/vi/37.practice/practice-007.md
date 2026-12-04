# Thực hiện Client Credentials cho tác vụ máy-máy

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, các dịch vụ thường cần gọi API của nhau mà không có người dùng trực tiếp tham gia. Ví dụ, dịch vụ tổng hợp báo cáo gọi API lưu trữ để lấy dữ liệu, hoặc một job nền gửi thông tin sang dịch vụ hóa đơn. Với trường hợp workload hành động bằng danh tính của chính nó, OAuth 2.0 cung cấp **Client Credentials Grant**.

Client Credentials Grant được định nghĩa trong RFC 6749, mục 4.4. Client xác thực với authorization server (AS) bằng credential của chính client và yêu cầu access token. AS áp dụng policy cho client, scope và resource rồi phát hành token đại diện cho client/workload. Client dùng token đó gọi resource server (RS).

Luồng này dành cho **confidential client** có khả năng bảo vệ credential, chẳng hạn backend service, daemon hoặc job chạy trong môi trường được quản trị. Nó không phải luồng đăng nhập người dùng: không có browser redirect, authorization code, consent screen tương tác hoặc ID token. Nếu dịch vụ cần hành động thay mặt người dùng, phải dùng một mô hình delegation phù hợp, không giả vờ client identity là user identity.

Bài học đặt Client Credentials trong bức tranh OAuth 2.0 dùng cho ủy quyền và OpenID Connect dùng cho xác thực, liên hệ với authorization code, PKCE, scope, access token, ID token, xác minh token, phiên, consent, refresh và revocation. Các ví dụ tập trung vào workload, ứng dụng web, mobile và dịch vụ ở cấp giao thức; không yêu cầu Java, Spring hoặc Spring Security.

## 1. Khi nào dùng Client Credentials?

Dùng Client Credentials khi dịch vụ gọi API bằng quyền của chính workload:

- Job nền đồng bộ dữ liệu giữa hai hệ thống.
- Backend service gọi API nội bộ để xử lý một tác vụ.
- Dịch vụ lập lịch yêu cầu API tạo báo cáo.
- Một workload gửi metric hoặc sự kiện đến collector.
- Service account gọi API quản trị trong phạm vi hẹp được phê duyệt.

Không dùng flow này để đăng nhập người dùng, lấy quyền của người dùng đang mở ứng dụng hoặc thay thế Authorization Code Flow với PKCE. Token được cấp theo client policy và biểu diễn workload/client principal, không tự chứng minh một người dùng đã xác thực hay đồng ý hành động.

## 2. Thành phần và luồng tổng thể

| Thành phần | Vai trò |
|---|---|
| Workload / OAuth client | Khởi tạo token request và gọi API |
| Client registration | Cấu hình client_id, phương thức xác thực, grant được phép và scope |
| Authorization server | Xác thực client, đánh giá policy và phát hành access token |
| JWKS hoặc introspection endpoint | Cung cấp cách xác minh token tùy định dạng |
| Resource server | Xác minh token và kiểm tra quyền trước khi thực hiện thao tác |
| Secret manager / KMS | Bảo vệ client secret, private key hoặc certificate |

~~~mermaid
sequenceDiagram
    participant W as Workload / Client
    participant S as Secret Manager
    participant AS as Authorization Server
    participant RS as Resource Server
    W->>S: Lấy credential hoặc quyền ký
    S-->>W: Credential được cấp có kiểm soát
    W->>AS: POST token endpoint, grant_type=client_credentials
    AS->>AS: Xác thực client và áp dụng policy
    AS-->>W: Access token + expires_in + scope
    W->>RS: API request với access token
    RS->>RS: Xác minh token và authorization
    RS-->>W: Kết quả API
~~~

Credential chỉ được dùng để xác thực client tại token endpoint. Access token được dùng ở resource server. Không gửi client secret tới API đích và không dùng access token để xác thực client tại token endpoint.

## 3. Điều kiện: confidential client

Client Credentials chỉ phù hợp khi client có thể bảo vệ credential. Một backend service trong môi trường được quản trị có thể dùng secret manager, HSM/KMS hoặc workload identity để giữ credential.

Các loại client thường không thể giữ bí mật dùng chung:

- SPA chạy trong browser.
- Ứng dụng mobile phân phối cho người dùng.
- Desktop app mà người dùng có thể trích xuất binary/configuration.
- JavaScript hoặc mã nguồn được tải xuống máy khách.

Không nhúng client secret vào source code, image public, app bundle, file cấu hình phân phối hoặc biến frontend. Nếu ứng dụng là public client, hãy chọn flow phù hợp như Authorization Code với PKCE cho tương tác người dùng.

## 4. Client registration cần cấu hình gì?

Trước khi gọi token endpoint, AS phải có registration cho client. Một registration nên xác định:

- client_id duy nhất trong phạm vi issuer.
- Grant type được phép, ở đây là client_credentials.
- Phương thức client authentication.
- Scope được phép yêu cầu.
- Resource hoặc audience mà client được phép truy cập.
- Trạng thái client và thời hạn credential.
- Policy về token lifetime, sender constraint, rate limit và audit.
- Owner nghiệp vụ và người chịu trách nhiệm vận hành.

Mỗi workload nên có client registration riêng hoặc một cơ chế identity riêng theo kiến trúc. Không chia sẻ cùng client_id/secret cho nhiều service không liên quan vì sẽ làm mất khả năng thu hồi và truy vết theo workload.

## 5. Các phương thức xác thực client

OAuth cho phép nhiều phương thức client authentication. Chọn phương thức phù hợp với khả năng quản lý credential và profile của AS.

| Phương thức | Cách hoạt động | Khi cân nhắc |
|---|---|---|
| client_secret_basic | Client gửi client_id và secret qua HTTP Basic trên TLS | Tích hợp đơn giản, secret được quản lý tốt |
| client_secret_post | Client gửi secret trong form body | Chỉ dùng khi provider yêu cầu; dễ bị lộ qua log/body capture hơn |
| private_key_jwt | Client ký client assertion bằng private key; AS xác minh public key đã đăng ký | Phù hợp khi có PKI/key management |
| mTLS | Client chứng minh sở hữu certificate trong TLS handshake | Phù hợp với workload có certificate lifecycle và hạ tầng TLS được quản trị |

Không coi client_id là bí mật. Không gửi client secret qua URL/query string. Với client_secret_basic, phải tuân thủ cách mã hóa credential theo OAuth, không tự nối chuỗi tùy tiện nếu có ký tự đặc biệt.

Không bật đồng thời mọi phương thức chỉ để “dự phòng”. Registration và token endpoint phải thống nhất phương thức được phép; verifier không được tự hạ cấp sang phương thức yếu khi phương thức mạnh thất bại.

## 6. Bảo vệ client secret, private key và certificate

Credential là quyền truy cập vào token endpoint, vì vậy cần quản lý như bí mật sản xuất:

- Lưu trong secret manager, KMS/HSM hoặc workload identity platform.
- Giới hạn quyền đọc/sử dụng theo service identity.
- Không đưa vào repository, container layer, image public hoặc log.
- Xoay vòng theo lịch và khi có dấu hiệu compromise.
- Có owner, ngày tạo, thời hạn và trạng thái thu hồi.
- Tách credential giữa development, staging và production.
- Không dùng credential production trong máy cá nhân hoặc môi trường thử nghiệm.
- Giám sát lần xác thực thất bại và vị trí sử dụng bất thường.

Nếu dùng private_key_jwt, private key không rời khỏi vùng bảo vệ nếu kiến trúc cho phép ký qua KMS/HSM. Nếu dùng mTLS, certificate và private key cần lifecycle riêng: issuance, renewal, revocation, trust chain và mapping đến client registration.

## 7. Token request theo Client Credentials

Client gửi POST đến token endpoint qua HTTPS với content type application/x-www-form-urlencoded. Ví dụ dùng client authentication kiểu HTTP Basic:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=reports.read
~~~

Trong đó:

- grant_type bắt buộc có giá trị urn:ietf:params:oauth:grant-type:client-credentials.
- scope là tập quyền client yêu cầu, nếu cần.
- Client authentication được gửi theo phương thức đăng ký.
- Client không gửi username/password của người dùng.
- Không gửi redirect_uri hoặc authorization code trong flow này.

Ví dụ request có resource indicator theo RFC 8707 khi AS hỗ trợ:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=reports.read&
resource=https%3A%2F%2Freports-api.example.com
~~~

Tham số resource giúp client chỉ định resource đích theo RFC 8707. Một số provider hỗ trợ thêm tham số audience riêng; đó là phần mở rộng theo provider, không phải tham số phổ quát của Client Credentials trong RFC 6749. Client chỉ dùng tham số mà issuer đã công bố và cấu hình.

## 8. Token response

Nếu client authentication và policy thành công, AS trả access token:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "reports.read"
}
~~~

Các trường thường gặp:

- access_token: credential dùng gọi resource server.
- token_type: loại token, ví dụ Bearer hoặc loại sender-constrained theo profile hỗ trợ.
- expires_in: thời gian sống còn lại tính bằng giây.
- scope: scope thực tế được cấp; có thể khác tập scope yêu cầu nếu AS áp dụng downscoping.

Client phải dựa vào scope thực tế trong response và policy đã thống nhất. Không mặc định AS cấp toàn bộ quyền đã yêu cầu. Không ghi access token vào log, trace hoặc metric label.

Với Client Credentials, thông thường không cần refresh token. Khi access token hết hạn, client xác thực lại với AS và yêu cầu access token mới. Nếu provider có hành vi khác, phải hiểu rõ profile và vòng đời credential; không mặc định refresh token được phát hành cho flow này.

## 9. Ví dụ gọi API bằng access token

Sau khi nhận token, client gửi token đến resource server trong Authorization header:

~~~http
GET /v1/reports/daily HTTP/1.1
Host: reports-api.example.com
Authorization: Bearer ACCESS_TOKEN_VALUE
Accept: application/json
~~~

Client không gửi client secret tới reports-api. API chỉ nhận access token dành cho chính resource của nó.

Không đưa access token vào query string, URL, cookie không cần thiết hoặc log. Dùng HTTPS để bảo vệ token trên đường truyền và cấu hình redirect policy để không chuyển Authorization header sang host không tin cậy.

## 10. Scope và least privilege

Scope biểu diễn nhóm quyền mà client có thể yêu cầu. Ví dụ:

| Scope | Ý nghĩa ví dụ |
|---|---|
| reports.read | Đọc báo cáo |
| reports.generate | Khởi tạo tác vụ tạo báo cáo |
| invoices.read | Đọc hóa đơn |
| events.publish | Gửi sự kiện vào một kênh được phép |

Scope phải gắn với hành động và resource cụ thể. Tránh cấp admin, wildcard hoặc quyền ghi/xóa nếu workload chỉ cần đọc.

AS có thể giới hạn scope theo client registration, resource, môi trường, tenant hoặc policy khác. Client nên yêu cầu tập scope tối thiểu cho tác vụ; RS phải kiểm tra scope và authorization trên từng tài nguyên. Scope hợp lệ không tự động cho phép client đọc mọi object hoặc vượt tenant boundary.

## 11. Audience và resource restriction

Một access token dành cho reports API không nên được chấp nhận bởi billing API. AS và RS cần ràng buộc token với resource đích:

- Dùng resource indicator theo RFC 8707 nếu được hỗ trợ.
- Hoặc dùng cơ chế audience của provider theo hợp đồng đã cấu hình.
- RS kiểm tra claim aud hoặc token metadata tương đương.
- Token không đúng audience phải bị từ chối.
- Không chuyển token sang API khác chỉ vì cả hai API cùng tin một issuer.

Audience restriction làm giảm tác động khi token bị lộ. Một token có scope reports.read nhưng audience billing-api vẫn phải bị từ chối bởi reports-api nếu không khớp resource policy.

## 12. Token đại diện workload, không đại diện người dùng

Trong Client Credentials, AS xác thực client và phát hành token theo quyền của client. Nếu access token có claim sub, ý nghĩa của claim phụ thuộc token profile/issuer; không tự coi đó là user ID.

Resource server nên nhận diện workload/client principal theo profile token đã thỏa thuận. Không suy diễn rằng một người dùng cụ thể đã đăng nhập hoặc đã chấp thuận hành động chỉ từ client_credentials token.

Nếu tác vụ cần vừa có user context vừa có service identity, hãy thiết kế delegation rõ ràng, chẳng hạn dùng Token Exchange theo policy của AS. Không tự thêm header X-User-Id do caller gửi rồi tin đó là danh tính đã xác minh.

## 13. Resource server xác minh access token

RS phải xác minh token trước khi xử lý request. Với JWT access token, kiểm tra theo profile issuer và cấu hình tin cậy:

1. Chữ ký hợp lệ bằng public key từ JWKS của issuer tin cậy.
2. Thuật toán nằm trong allow-list; không làm theo alg tùy ý từ token.
3. Issuer khớp issuer đã cấu hình.
4. Audience/resource khớp API hiện tại.
5. exp chưa hết hạn và nbf đã có hiệu lực nếu claim xuất hiện.
6. Token type/profile phù hợp với access token API.
7. Scope đủ cho endpoint/action.
8. Client/workload principal được phép truy cập resource và tenant cụ thể.

Với opaque token, RS có thể dùng introspection theo RFC 7662 nếu AS hỗ trợ. Dù token là JWT hay opaque, việc xác minh token không thay thế authorization trên object, tenant hoặc hành động nghiệp vụ.

## 14. Phân biệt lỗi token và lỗi quyền

| Trường hợp | Phản hồi thường dùng | Ý nghĩa |
|---|---|---|
| Thiếu token hoặc token không hợp lệ | 401 | Client cần token hợp lệ |
| Token hết hạn | 401 | Lấy access token mới |
| Sai issuer/audience/chữ ký | 401 | Không chấp nhận token |
| Token hợp lệ nhưng thiếu scope | 403 | Client không được cấp quyền cần thiết |
| Client không được phép với object/tenant | 403 hoặc 404 theo policy | Authorization nghiệp vụ từ chối |
| Resource tạm không khả dụng | 5xx phù hợp | Xử lý lỗi dịch vụ, không đổi credential tùy tiện |

Client không nên xin scope rộng hơn hoặc tạo credential mới khi RS trả 403 do object-level policy. Chỉ điều chỉnh scope khi use case thực sự yêu cầu quyền bổ sung và AS policy cho phép.

## 15. Cache access token ở workload

Không cần xin token cho mỗi API request. Client có thể cache access token trong bộ nhớ theo thời hạn và phạm vi sử dụng:

- Cache theo issuer, client identity, resource/audience, scope và sender constraint.
- Dùng token cho đến gần hết hạn; lấy token mới trước một khoảng đệm phù hợp.
- Đồng bộ refresh bằng single-flight/mutex để tránh nhiều request cùng xin token.
- Không dùng chung token giữa workload hoặc tenant không liên quan.
- Xóa token khỏi memory/cache khi client bị disable hoặc credential bị compromise.
- Không persist token vào file plaintext nếu không có yêu cầu và bảo vệ tương ứng.

Khoảng đệm làm mới cần tính clock skew và độ trễ mạng. Không xin token mới quá sớm ở mọi request vì sẽ tạo tải cho AS và tăng số lượng credential đang tồn tại.

## 16. Retry và xử lý lỗi token endpoint

Một số lỗi thường gặp:

| Error | Ý nghĩa | Hướng xử lý |
|---|---|---|
| invalid_client | Client authentication không hợp lệ | Kiểm tra secret/key/certificate và registration |
| unauthorized_client | Client không được phép dùng grant | Kiểm tra grant type policy |
| unsupported_grant_type | AS không hỗ trợ grant | Kiểm tra endpoint/profile |
| invalid_scope | Scope không hợp lệ hoặc không được phép | Yêu cầu scope đúng registration |
| invalid_request | Thiếu hoặc sai tham số | Sửa request, không retry nguyên trạng |
| temporarily_unavailable / server_error | AS tạm lỗi | Backoff, jitter và giới hạn retry |

Không retry liên tục với invalid_client hoặc invalid_scope; đó thường là lỗi cấu hình. Với timeout hoặc 5xx, có thể retry có giới hạn và backoff. Token request có thể tạo thêm token nếu response trước đã được xử lý nhưng bị mất, vì vậy cần cache token và tránh retry storm.

Không log request body chứa client secret hoặc token response. Ghi correlation ID, client reference, grant type, error code và latency.

## 17. Xoay vòng credential

Client secret, private key và certificate đều có vòng đời. Một quy trình rotation an toàn cần:

1. Tạo credential mới.
2. Đăng ký public key/certificate hoặc secret version mới với AS.
3. Triển khai credential mới đến workload qua secret manager/KMS.
4. Kiểm tra token request thành công bằng credential mới.
5. Chuyển toàn bộ instance sang credential mới.
6. Theo dõi lỗi xác thực và instance còn dùng credential cũ.
7. Thu hồi credential cũ sau thời gian chuyển đổi đã định.
8. Lưu audit record và cập nhật inventory.

Không thay credential ở AS trước khi workload có thể sử dụng credential mới, trừ khi đang ứng phó compromise. Khi secret/key bị lộ, cần disable ngay theo incident plan, phát hành credential mới, revoke token/grant liên quan nếu khả thi và điều tra API usage.

## 18. mTLS và private_key_jwt

Hai phương thức này giúp giảm phụ thuộc vào shared secret:

**private_key_jwt**

- Client tạo JWT assertion và ký bằng private key.
- Assertion có issuer/subject gắn với client, audience là token endpoint hoặc identifier theo profile, thời hạn ngắn và jti duy nhất.
- AS xác minh chữ ký bằng public key đã đăng ký.
- Assertion không được tái sử dụng; AS cần kiểm soát replay theo profile.

**Mutual TLS**

- Client trình certificate khi thiết lập TLS.
- AS xác minh certificate chain và ánh xạ certificate đến client registration.
- Với certificate-bound access token, RS cũng kiểm tra binding phù hợp để token bị đánh cắp khó sử dụng từ nơi khác.
- Cần quản lý renewal, revocation, trust store và hostname/peer verification.

Không chỉ bật mTLS ở load balancer rồi mặc định token đã bị ràng buộc với certificate. AS phải phát hành token theo profile binding và RS phải thực thi kiểm tra tương ứng.

## 19. Workload identity và credential ngắn hạn

Trong cloud hoặc nền tảng điều phối container, có thể dùng workload identity federation để workload chứng minh danh tính với AS mà không lưu một client secret tĩnh lâu dài. Ví dụ, workload nhận identity assertion từ môi trường chạy, rồi dùng cơ chế federation đã cấu hình để lấy token OAuth.

Nguyên tắc:

- Trust chỉ issuer/workload identity đã cấu hình.
- Ràng buộc audience của assertion với AS hoặc exchange endpoint.
- Giới hạn subject/namespace/service account được phép.
- Thời hạn assertion ngắn và chống replay.
- Không tin metadata hoặc token do workload khác gửi.
- Cấp scope/resource tối thiểu cho token đích.

Tên gọi và giao thức federation khác nhau theo nền tảng. Hãy dùng profile đã công bố và kiểm tra issuer/audience/subject; không tự coi bất kỳ JWT từ cluster/cloud nào là credential hợp lệ.

## 20. Tenant và phân quyền cho workload

Một workload có thể hoạt động trong một hoặc nhiều tenant. Cần xác định tenant context từ nguồn tin cậy và policy phía server:

- Nếu client registration gắn với một tenant, AS/RS có thể ràng buộc token với tenant đó theo profile.
- Nếu một workload phục vụ nhiều tenant, RS phải kiểm tra tenant trên từng request và object.
- Không tin tenant_id do caller tùy ý gửi.
- Không cấp một scope chung có thể truy cập mọi tenant nếu không cần.
- Audit phải ghi workload identity, tenant context, resource và decision.
- Khi tenant ngừng tích hợp, revoke hoặc disable quyền tương ứng mà không ảnh hưởng tenant khác.

Client Credentials chỉ xác thực workload. Nó không tự tạo tenant membership hoặc quyền truy cập dữ liệu. Tenant authorization cần được định nghĩa riêng.

## 21. Ví dụ end-to-end: job nền tạo báo cáo

Giả sử report-worker chạy mỗi giờ và cần gọi reports-api:

1. Operator đăng ký report-worker với AS, chỉ cho phép client_credentials.
2. Registration cấp scope reports.generate và resource reports-api.
3. Credential được lưu trong secret manager.
4. Worker lấy credential hoặc quyền ký từ secret manager.
5. Worker POST token endpoint với grant_type=client_credentials, scope=reports.generate và resource đích nếu được hỗ trợ.
6. AS xác thực client, áp dụng policy và phát access token ngắn hạn.
7. Worker cache token trong memory.
8. Worker gọi reports-api bằng Authorization: Bearer.
9. RS xác minh issuer, audience, expiry, token profile và scope.
10. RS kiểm tra worker có quyền tạo báo cáo cho tenant/job cụ thể.
11. RS trả kết quả; worker ghi audit/correlation ID nhưng không ghi token.
12. Gần hết hạn, worker lấy token mới theo cache policy.

Nếu worker cần tạo báo cáo thay mặt một người dùng, flow này không đủ. Cần một thiết kế delegation được phê duyệt để giữ rõ user subject và workload actor.

## 22. Checklist triển khai Client Credentials

- [ ] Use case thực sự là workload-to-workload và không cần user interaction.
- [ ] Client là confidential client có khả năng bảo vệ credential.
- [ ] Mỗi workload có identity/registration và owner rõ.
- [ ] Chỉ bật client_credentials grant cho client cần dùng.
- [ ] Phương thức client authentication được đăng ký và cấu hình nhất quán.
- [ ] Secret/private key/certificate nằm trong secret manager hoặc vùng bảo vệ.
- [ ] Không nhúng credential vào source, image, browser hoặc mobile bundle.
- [ ] Token request dùng HTTPS và form encoding đúng.
- [ ] Scope và resource/audience được giới hạn tối thiểu.
- [ ] Token response được cache theo client/resource/scope và expires_in.
- [ ] Client không phụ thuộc refresh token mặc định của flow.
- [ ] Access token chỉ gửi đến resource server đúng audience qua Authorization header.
- [ ] RS xác minh issuer, signature/introspection, audience, expiry, token profile và scope.
- [ ] RS kiểm tra tenant, object và action riêng.
- [ ] Có retry/backoff cho lỗi tạm thời; không retry mù lỗi credential/policy.
- [ ] Có rotation/revocation credential và incident response.
- [ ] Có audit, correlation ID và redaction token/secret.
- [ ] Có negative tests cho invalid_client, invalid_scope, sai audience, token hết hạn và tenant mismatch.
- [ ] Nếu cần user context, dùng delegation/token exchange phù hợp thay vì giả mạo user bằng client identity.

## 23. Những điểm cần ghi nhớ

- Client Credentials Grant là OAuth 2.0 grant cho confidential client gọi API bằng danh tính workload.
- Client xác thực với AS bằng credential của chính nó; client_id không phải bí mật.
- Token đại diện client/workload, không tự đại diện người dùng cuối.
- Flow không dùng authorization code, redirect URI, consent screen tương tác hoặc ID token.
- Scope và audience/resource phải giới hạn theo API và tác vụ.
- Access token được gửi tới RS; client secret chỉ dùng ở token endpoint.
- RS xác minh token và kiểm tra quyền trên tenant/object/action.
- Thường lấy access token mới khi hết hạn; không mặc định có refresh token.
- Cache token, đồng bộ yêu cầu cấp token và tránh retry storm.
- Bảo vệ credential, xoay vòng và thu hồi có kế hoạch.
- private_key_jwt, mTLS và workload identity có thể giảm rủi ro shared secret khi được cấu hình đúng.
- Khi cần hành động thay mặt người dùng, phải dùng delegation rõ ràng.

Client Credentials đơn giản về số bước nhưng vẫn là một ranh giới bảo mật quan trọng: credential xác định workload nào đang gọi, token giới hạn API và hành động được phép, còn resource server chịu trách nhiệm kiểm tra quyền trên dữ liệu thực tế. Khi ba phần này được quản lý riêng và có thể thu hồi, tác vụ máy-máy có thể vận hành tự động mà vẫn truy vết và giới hạn được phạm vi truy cập.

