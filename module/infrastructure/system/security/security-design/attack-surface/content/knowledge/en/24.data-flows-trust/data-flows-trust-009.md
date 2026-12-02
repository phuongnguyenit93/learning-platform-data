# Token flow: kiểm soát vòng đời và luồng tin cậy của token

Token là dữ liệu đại diện cho một phiên, danh tính, quyền hoặc bằng chứng xác thực trong một khoảng thời gian và phạm vi nhất định. Ứng dụng dùng token để duy trì phiên đăng nhập, cấp quyền gọi API, xác nhận danh tính qua OpenID Connect, ủy quyền giữa các dịch vụ hoặc truy cập tài nguyên bên ngoài. Token thường đi qua nhiều thành phần: client, trình duyệt, hệ thống định danh, authorization server, API gateway, resource server, service mesh, cache, log và hệ thống giám sát.

Token flow là toàn bộ đường đi của token từ lúc được tạo hoặc cấp, chuyển đến nơi tiêu thụ, được xác minh, làm mới, trao đổi, thu hồi và hết hạn. Mỗi lần token đi qua một trust boundary đều có nguy cơ bị đánh cắp, sửa đổi, phát lại, dùng sai audience, dùng quá quyền hoặc lưu lại ngoài thời hạn dự kiến. Một token hợp lệ về chữ ký vẫn có thể bị sử dụng sai nếu được cấp quá rộng, tồn tại quá lâu hoặc được chấp nhận ở nhầm dịch vụ.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, cần kiểm kê token theo issuer, subject, audience, scope, loại token, nơi lưu trữ, kênh truyền, thời hạn, cơ chế xác minh và consumer. Mục tiêu là bảo đảm mỗi token chỉ đại diện cho đúng danh tính, quyền, mục đích và tài nguyên; chỉ đi qua các thành phần được phép; có vòng đời và cơ chế thu hồi phù hợp; đồng thời không xuất hiện trong log, URL, telemetry hoặc kho lưu trữ không an toàn.

## 1. Token và token flow

Token là một giá trị được hệ thống phát hành hoặc tạo ra để một thành phần khác có thể chứng minh một điều gì đó. Ý nghĩa của token phụ thuộc vào giao thức và issuer. Không phải mọi chuỗi trông giống token đều có cùng ngữ nghĩa, cách xác minh hoặc mức tin cậy.

Các ví dụ thường gặp:

- **Session token:** đại diện cho phiên đăng nhập hoặc phiên làm việc của người dùng.
- **Access token:** cho phép client gọi một resource server trong phạm vi và thời hạn được cấp.
- **Refresh token:** cho phép client yêu cầu access token mới theo policy của authorization server.
- **ID token:** trong OpenID Connect, chứa assertion về việc xác thực người dùng dành cho client.
- **Authorization code:** mã ngắn hạn được đổi lấy token sau khi người dùng hoàn tất authorization flow.
- **API key:** credential tĩnh hoặc bán tĩnh để nhận diện ứng dụng/tích hợp; không tự động có semantics như OAuth access token.
- **Password reset hoặc email verification token:** token dùng một lần hoặc trong thời gian ngắn cho một quy trình cụ thể.
- **Service/workload token:** token đại diện cho workload, service account hoặc danh tính máy.
- **CSRF token:** giá trị gắn với phiên hoặc request để chống giả mạo request; không phải access token.

Token flow có thể mô tả theo chu trình:

~~~mermaid
flowchart LR
    User["User / workload"] --> Client["Client application"]
    Client --> AS["Identity / authorization server"]
    AS -->|code or token| Client
    Client -->|access token| API["API gateway / resource server"]
    API --> Validate["Validate issuer, audience, expiry, scope"]
    Validate --> Service["Authorized operation"]
    Client -->|refresh token| AS
    AS -->|new access token| Client
    AS --> Revoke["Revocation / expiry / session end"]
~~~

Sơ đồ chỉ thể hiện luồng khái quát. Một kiến trúc có thể dùng cookie session, opaque token, JWT, token exchange, mTLS hoặc workload identity. Cần mô hình hóa đúng giao thức và các trust boundary thực tế của hệ thống.

## 2. Vì sao token flow là attack surface?

Token thường mang quyền truy cập hoặc cho phép tạo quyền mới. Kẻ tấn công có thể tìm cách lấy token, khiến token được chấp nhận ở sai nơi, giữ token sau khi phiên kết thúc hoặc khiến token mới được cấp với quyền rộng hơn dự kiến.

Các nhóm rủi ro chính:

- **Theft:** đánh cắp token từ browser storage, cookie, log, URL, memory dump, crash report, source code, CI output hoặc endpoint bị compromise.
- **Replay:** gửi lại token đã bị lấy cắp trong khi token vẫn còn hiệu lực.
- **Forgery/tampering:** sửa token hoặc tạo token giả khi resource server xác minh chữ ký, thuật toán hay claim sai.
- **Confused deputy:** dịch vụ chấp nhận token dành cho audience khác hoặc nhầm ID token với access token.
- **Privilege escalation:** token có scope, role, tenant hoặc claim rộng hơn nhiệm vụ.
- **Token substitution:** thay token của một loại, issuer hoặc flow khác vào vị trí không tương thích.
- **Refresh abuse:** đánh cắp refresh token, sử dụng lại token đã rotate hoặc duy trì quyền truy cập sau khi credential bị lộ.
- **Session fixation/hijacking:** ép hoặc chiếm session identifier, rồi sử dụng phiên của nạn nhân.
- **Cross-tenant access:** token hoặc claim tenant không được ràng buộc đúng với resource.
- **Weak revocation:** token vẫn được chấp nhận sau khi user bị khóa, quyền bị thu hồi hoặc incident đã xảy ra.

Token là một phần của data flow và trust boundary. Kiểm soát token phải bao gồm cả nơi phát hành, nơi truyền, nơi xác minh, nơi lưu và các hệ thống có thể ghi lại token.

## 3. Thành phần trong một token flow

| Thành phần | Vai trò | Câu hỏi bảo mật |
|---|---|---|
| User hoặc workload | Khởi tạo nhu cầu truy cập | Danh tính được xác thực bằng cách nào? |
| Client | Nhận và sử dụng token | Token được lưu và truyền ở đâu? |
| Identity provider | Xác thực danh tính | MFA, credential và session được quản lý ra sao? |
| Authorization server | Cấp token và quyền | Issuer, audience, scope, expiry và grant có đúng không? |
| Redirect/callback endpoint | Nhận authorization response | Có ràng buộc state, PKCE và redirect URI không? |
| API gateway | Chuyển tiếp và có thể xác minh token | Gateway có bỏ qua hoặc làm yếu validation không? |
| Resource server | Tiêu thụ token và bảo vệ tài nguyên | Có kiểm tra issuer, audience, expiry, scope và object policy không? |
| Key/JWKS service | Cung cấp public key xác minh | Key rotation, cache và issuer trust được quản lý ra sao? |
| Session/token store | Lưu trạng thái phiên hoặc refresh token | Có mã hóa, access control, TTL và revocation không? |
| Audit/telemetry | Ghi nhận hoạt động | Có redaction token và dữ liệu nhạy cảm không? |
| Revocation/introspection service | Kiểm tra trạng thái token | Resource server xử lý trạng thái không xác định thế nào? |

Một token flow có thể đi qua nhiều domain quản trị. Không nên coi tất cả service nội bộ là trusted chỉ vì chúng nằm trong cùng VPC, cluster hoặc network.

## 4. Phân biệt các loại token quan trọng

### 4.1. Access token

Access token được client gửi đến resource server để truy cập tài nguyên. Nó thường mang hoặc tham chiếu đến thông tin như issuer, subject, audience, scope, client, tenant và thời hạn. Access token phải có phạm vi đủ hẹp cho resource và hành động cần thiết.

Access token có thể là:

- **Opaque/reference token:** giá trị không chứa claim có thể đọc trực tiếp; resource server thường gọi introspection hoặc tra cứu trạng thái với authorization server.
- **Self-contained token:** thường là JWT, chứa claim và được resource server xác minh bằng chữ ký hoặc cơ chế mật mã phù hợp.

Opaque token dễ hỗ trợ trạng thái tập trung và thu hồi tức thời hơn khi resource server kiểm tra introspection, nhưng tạo phụ thuộc availability và latency vào authorization server. JWT có thể xác minh cục bộ, giảm round trip, nhưng việc thu hồi trước expiry khó hơn nếu không có denylist, introspection hoặc cơ chế trạng thái bổ sung.

### 4.2. Refresh token

Refresh token được dùng để yêu cầu access token mới. Nó thường có thời hạn dài hơn access token và vì vậy là credential có giá trị cao. Refresh token chỉ nên được cấp cho client và flow được phép; phải được bảo vệ khi lưu, truyền và sử dụng.

Các biện pháp:

- Dùng refresh token rotation khi phù hợp: mỗi lần refresh thành công phát hành token mới và vô hiệu token cũ.
- Phát hiện reuse token đã bị rotate và xử lý theo policy, thường thu hồi token family/session liên quan.
- Ràng buộc refresh token với client, grant, scope, resource và trạng thái consent.
- Thu hồi khi logout, password reset, account compromise hoặc quyền bị thu hồi theo policy.
- Không đưa refresh token vào JavaScript storage hoặc log.
- Dùng sender-constrained token khi hệ sinh thái và client hỗ trợ.

Rotation không tự động bảo vệ nếu hệ thống không lưu trạng thái token family hoặc không phát hiện việc dùng lại token cũ.

### 4.3. ID token

ID token thuộc OpenID Connect và thông báo cho client về kết quả xác thực người dùng. Nó dành cho relying party/client có audience tương ứng. ID token không phải access token để gọi API. Resource server cần yêu cầu access token đúng audience và semantics của API.

Client xác minh ID token theo OpenID Connect, bao gồm chữ ký, issuer, audience, thời hạn và các ràng buộc của authentication request như nonce khi được sử dụng. Không dùng việc “JWT có chữ ký hợp lệ” làm lý do chấp nhận ID token như bearer access token.

### 4.4. Authorization code

Authorization code là mã ngắn hạn được trả về redirect URI của client trong authorization code flow. Client đổi code tại token endpoint. Code phải dùng một lần, ràng buộc với client và redirect URI; PKCE ràng buộc code với code verifier của client đã khởi tạo flow.

Không lưu authorization code trong log hoặc analytics. Không cho phép redirect URI tùy ý do caller cung cấp. Code bị đánh cắp vẫn có thể bị lợi dụng nếu client không dùng PKCE hoặc server không xác minh đầy đủ ràng buộc.

### 4.5. Session token và cookie

Session token thường là một giá trị ngẫu nhiên khó đoán được dùng làm khóa tra cứu trạng thái phiên phía server. Nếu dùng cookie để mang session ID, cookie nên có thuộc tính Secure, HttpOnly và SameSite phù hợp; phạm vi Domain/Path phải hẹp và session phải được rotate sau các sự kiện xác thực hoặc thay đổi đặc quyền quan trọng.

Cookie tự động được trình duyệt gửi theo request, vì vậy ứng dụng dùng cookie-based authentication cần có biện pháp chống CSRF. HttpOnly giảm khả năng JavaScript đọc cookie nhưng không ngăn XSS thực hiện request thay người dùng.

### 4.6. API key và token nghiệp vụ

API key thường là credential tĩnh dùng để nhận diện ứng dụng hoặc tích hợp. Không nên coi API key là bằng chứng danh tính người dùng hoặc authorization đầy đủ. Nếu cần quyền chi tiết, hãy gắn key với owner, scope, resource, quota, expiry và quy trình rotation.

Password reset, email verification và invitation token cần purpose riêng, thời hạn ngắn, ràng buộc với account/action và thường chỉ dùng một lần. Không chấp nhận token xác minh email để đổi mật khẩu hoặc token reset password để xác thực API.

## 5. Thiết kế authorization code flow và PKCE

Với ứng dụng người dùng, authorization code flow cùng PKCE là lựa chọn phổ biến cho web, native app và public client. Client chuyển hướng người dùng đến authorization server; sau khi xác thực và đồng ý, authorization server trả authorization code về redirect URI. Client đổi code bằng code verifier đã tạo trước đó.

Các thành phần cần kiểm soát:

1. Client tạo ngẫu nhiên code verifier có entropy phù hợp và giữ nó trong giao dịch đăng nhập.
2. Client tạo code challenge theo phương thức được hỗ trợ, thường là S256.
3. Client gửi authorization request với client ID, redirect URI, response type, scope, state, code challenge và nonce nếu flow OIDC cần.
4. Authorization server xác thực user, áp dụng MFA/consent và xác minh redirect URI.
5. Authorization server trả code cùng state đến redirect URI đã đăng ký.
6. Client xác minh state, sau đó gửi code, redirect URI, client ID và code verifier đến token endpoint.
7. Authorization server xác minh code chưa dùng, đúng client/redirect URI và PKCE verifier khớp challenge.
8. Client nhận token và sử dụng đúng loại token cho đúng mục đích.

### 5.1. State, nonce và PKCE có mục đích khác nhau

| Giá trị | Mục đích chính | Cần ràng buộc với |
|---|---|---|
| state | Liên kết authorization response với request do client khởi tạo, giảm login CSRF | Browser/client transaction |
| nonce | Liên kết ID token với authentication request và giảm replay/substitution trong OIDC | Authentication request và ID token |
| code verifier/challenge | Bảo vệ authorization code khỏi bị đổi bởi client không sở hữu verifier | Authorization code và client transaction |

Các giá trị này không thay thế nhau. PKCE không loại bỏ nhu cầu kiểm tra state trong mọi kiến trúc; nonce không thay thế xác minh issuer/audience; state không thay thế PKCE.

### 5.2. Redirect URI

- Đăng ký redirect URI cụ thể, chính xác và chỉ dùng wildcard khi có lý do cùng quy tắc kiểm soát chặt.
- Không nhận redirect URI tùy ý từ query parameter hoặc user input.
- Tránh open redirect trên domain được tin cậy.
- Dùng HTTPS cho redirect URI trong môi trường production, theo ngoại lệ được giao thức cho phép.
- Với native app, ưu tiên claimed HTTPS/app-claimed links hoặc cơ chế redirect phù hợp với nền tảng; dùng PKCE.
- Không đưa token hoặc code vào trang có third-party script không cần thiết.

### 5.3. Các flow cần tránh

Không thiết kế hệ thống mới dựa trên implicit grant hoặc Resource Owner Password Credentials grant. Các flow này có rủi ro và không phù hợp với hướng dẫn bảo mật OAuth hiện đại. Dùng authorization code với PKCE hoặc flow machine-to-machine phù hợp với loại client.

## 6. Phát hành token: issuer, subject, audience và scope

Khi phát hành token, authorization server cần xác định:

- **Issuer (iss):** authority phát hành token.
- **Subject (sub):** user, workload hoặc principal được đại diện.
- **Audience (aud):** resource server hoặc client được phép nhận token.
- **Scope/permissions:** hành động hoặc tài nguyên được phép.
- **Client identity:** ứng dụng đã yêu cầu token.
- **Tenant/context:** phạm vi tổ chức nếu hệ thống multi-tenant.
- **Issued-at/expiry:** thời điểm phát hành và hết hạn.
- **Token type/purpose:** access, ID, refresh, reset hoặc token chuyên biệt.
- **Authentication context:** phương thức xác thực, MFA hoặc mức assurance khi cần.

Không thêm claim chỉ vì có sẵn trong user profile. Mỗi claim làm tăng dữ liệu được chia sẻ và có thể trở thành đầu vào cho policy. Tránh đưa password hash, secret, private key, dữ liệu cá nhân không cần thiết hoặc thông tin nội bộ vào token.

### 6.1. Audience restriction

Token cần được phát hành cho đúng resource server. Một access token dành cho API thanh toán không nên được chấp nhận bởi API nhân sự chỉ vì cùng tin issuer. Resource server phải kiểm tra audience chính xác theo contract.

Nếu một token có nhiều audience, cần xác định rõ lý do và giới hạn quyền ở từng resource. Không dùng một token có audience quá rộng cho mọi API chỉ để đơn giản hóa client.

### 6.2. Scope và permission

Scope nên thể hiện quyền cần thiết, ví dụ read:profile, write:contact hoặc invoices:read. Resource server vẫn cần kiểm tra object ownership, tenant, relationship và business rule; scope không thay thế authorization trên từng object hoặc field.

Tránh scope chung chung như admin, full_access hoặc all nếu không thực sự cần. Khi có thể, dùng scope nhỏ, resource-specific và giới hạn thời gian.

### 6.3. Tenant claim

Nếu token mang tenant claim, claim đó phải được issuer phát hành dựa trên membership/authorization đã xác minh. Không tin tenant ID do client tự đưa vào token request hoặc header. Resource server cần xác minh resource thuộc tenant và không chỉ dựa vào claim mà bỏ qua object-level authorization.

## 7. JWT: xác minh chữ ký và claim đúng cách

JWT là định dạng token có cấu trúc. JWS thường cung cấp chữ ký hoặc MAC để kiểm tra tính toàn vẹn; JWE cung cấp mã hóa nội dung. JWT được ký không mặc nhiên được mã hóa: payload của JWS thường có thể đọc được nếu có token. Không đưa dữ liệu bí mật vào payload chỉ vì token đã được ký.

Khi xác minh JWT:

- Chỉ cho phép thuật toán được cấu hình rõ ràng và phù hợp với issuer.
- Không chấp nhận thuật toán none hoặc thuật toán yếu/không tương thích.
- Xác minh chữ ký bằng key được tin cậy cho đúng issuer.
- Kiểm tra iss, aud, exp và các claim thời gian như nbf/iat theo policy.
- Kiểm tra typ hoặc token profile khi cần để phân biệt access token với ID token hoặc JWT khác.
- Kiểm tra scope/permission và client identity.
- Kiểm tra tenant, subject và resource context.
- Xử lý clock skew có giới hạn và đồng bộ thời gian hệ thống.
- Từ chối token sai định dạng, thiếu claim bắt buộc hoặc có claim mâu thuẫn.

### 7.1. Key selection và header không đáng tin

JWT header do bên tạo token cung cấp. Resource server không được tùy tiện tải key từ URL do token chỉ định. Chỉ lấy JWKS từ issuer đã cấu hình và xác minh TLS, issuer identity, key use, algorithm và key type.

kid chỉ là key identifier để chọn key trong tập key đã tin cậy. Không dùng kid làm đường dẫn file, truy vấn SQL hoặc URL. Không để token tự chỉ định jku/x5u rồi khiến server fetch nội dung tùy ý.

### 7.2. Algorithm confusion

Resource server phải ràng buộc thuật toán với cấu hình issuer/key, không chọn thuật toán chỉ dựa trên header token. Không dùng public key như HMAC secret hoặc chấp nhận nhiều loại thuật toán không cần thiết. Thư viện JWT nên được cấu hình rõ issuer, audience và algorithm allowlist.

### 7.3. Claim validation

| Claim/field | Kiểm tra |
|---|---|
| iss | Khớp issuer được cấu hình, không chấp nhận issuer tùy ý |
| aud | Chứa đúng resource server/client theo token profile |
| exp | Chưa hết hạn, xử lý clock skew có giới hạn |
| nbf | Chỉ chấp nhận sau thời điểm bắt đầu hiệu lực |
| iat | Không ở tương lai bất hợp lý; hỗ trợ kiểm tra tuổi token |
| sub | Principal tồn tại/được phép trong context |
| scope/roles | Chỉ các permission được API hiểu và chấp nhận |
| jti | Có thể dùng cho correlation/revocation/replay control nếu thiết kế hỗ trợ |
| tenant | Khớp tenant/resource context đã xác minh |
| typ | Đúng token type/profile mong đợi khi có quy ước |

Không phải mọi JWT đều bắt buộc có cùng claim. Resource server cần xác định profile token cụ thể và kiểm tra các claim bắt buộc của profile đó.

## 8. Opaque token và introspection

Opaque token không để resource server tự đọc claim. Resource server có thể gửi token đến introspection endpoint của authorization server để hỏi token có active hay không và nhận thông tin scope, client, subject, audience hoặc expiry theo cấu hình.

Kiểm soát:

- Chỉ resource server được phép gọi introspection.
- Xác thực client với introspection endpoint.
- Không gửi token qua network không được bảo vệ; dùng TLS.
- Cache kết quả trong thời gian phù hợp với expiry và revocation requirement.
- Khi introspection timeout hoặc không khả dụng, quyết định fail closed hay degrade phải theo mức nhạy cảm của resource.
- Không log token trong request introspection hoặc debug trace.
- Giới hạn quyền và audience của opaque token như với access token khác.

Cache introspection quá lâu có thể khiến token đã bị thu hồi vẫn được chấp nhận. Cache quá ngắn có thể làm tăng tải authorization server. TTL cần cân bằng giữa hiệu năng và thời gian thu hồi tối đa chấp nhận được.

## 9. Truyền token qua các trust boundary

Access token thường được gửi trong HTTP Authorization header theo Bearer scheme:

~~~http
GET /v1/profile HTTP/1.1
Host: api.example.test
Authorization: Bearer eyJ...example-token
~~~

Token là bearer credential: bất kỳ bên nào sở hữu token có thể sử dụng nó nếu không có sender constraint bổ sung. Vì vậy:

- Chỉ truyền qua TLS.
- Không gửi token trong URL query, path hoặc fragment.
- Không gửi token trong referrer, analytics event hoặc browser history.
- Không chuyển tiếp token đến downstream service không thuộc audience.
- Không đưa token vào error message hoặc tracing attribute.
- Không để proxy/gateway ghi Authorization header nguyên vẹn.
- Không copy token sang clipboard hoặc ticket hỗ trợ nếu không có quy trình an toàn.

### 9.1. Header forwarding

API gateway có thể xác minh token rồi chuyển request đến backend. Cần xác định backend có xác minh token độc lập hay tin vào identity header do gateway thêm. Nếu backend tin header như X-User hoặc X-Roles, chỉ gateway được phép tạo header đó và đường kết nối gateway-backend phải được bảo vệ; client không được gửi header giả mạo trực tiếp đến backend.

Nếu gateway chuyển tiếp bearer token, chỉ chuyển token đến service có audience phù hợp. Không gửi token người dùng đến mọi downstream chỉ vì request có đi qua gateway.

### 9.2. Token trong URL

Token trong URL dễ xuất hiện trong access log, proxy log, browser history, referrer, analytics và screenshot. Không dùng query parameter như access_token để gọi API. Nếu callback protocol bắt buộc mang authorization code trong query, code phải ngắn hạn, một lần, ràng buộc redirect URI và PKCE; trang callback cần tránh third-party content và logging nhạy cảm.

## 10. Lưu trữ token ở browser, web app và mobile app

### 10.1. Browser

Lựa chọn lưu trữ phụ thuộc kiến trúc:

- **Backend for Frontend (BFF):** browser giữ session cookie của BFF; BFF giữ token server-side và gọi API thay browser. Cần bảo vệ session cookie và CSRF.
- **Cookie session:** dùng cookie Secure, HttpOnly, SameSite phù hợp, domain/path hẹp, session rotation và CSRF defense.
- **SPA giữ access token:** nếu kiến trúc buộc client giữ token, giảm thời gian sống, tránh persistent storage khi có thể, bảo vệ khỏi XSS và không lưu refresh token dài hạn trong localStorage.

LocalStorage và sessionStorage có thể bị JavaScript đọc khi có XSS. HttpOnly cookie giảm việc script đọc cookie nhưng không ngăn script độc hại gửi request qua browser. CSP, output encoding, dependency hygiene và CSRF defense vẫn quan trọng.

### 10.2. Mobile/native app

- Dùng system browser hoặc external user agent cho authorization flow khi phù hợp.
- Dùng authorization code + PKCE.
- Lưu refresh token trong secure storage của hệ điều hành như Keychain/Keystore.
- Không nhúng client secret vào ứng dụng native; binary có thể bị reverse engineer.
- Ràng buộc redirect URI/app link và xác minh domain association.
- Tránh custom URL scheme dễ bị app khác chiếm nếu nền tảng có cơ chế claimed link an toàn hơn.
- Xóa token khi logout, account removal hoặc thiết bị bị revoke theo policy.
- Không ghi token vào crash report, debug log hoặc backup không bảo vệ.

### 10.3. Desktop và command-line client

CLI/desktop tool cần tránh ghi token vào shell history, process argument, terminal transcript hoặc file cấu hình plaintext. Ưu tiên OS credential store, device authorization flow hoặc browser-based authorization phù hợp. Token trong environment variable có thể bị lộ qua process inspection, dump hoặc log; chỉ dùng khi có kiểm soát và thời hạn rõ ràng.

## 11. Cookie, session và CSRF

Cookie-based session có thể an toàn khi thiết kế đúng, nhưng trình duyệt tự động đính kèm cookie vào request theo domain/path và SameSite rules. Vì vậy, ứng dụng cần chống CSRF cho hành động thay đổi trạng thái.

Biện pháp:

- Cookie có Secure và HttpOnly; chọn SameSite phù hợp kiến trúc.
- Dùng CSRF token hoặc cơ chế kiểm tra origin/referer phù hợp.
- Không dùng GET để thực hiện hành động thay đổi trạng thái.
- Xác minh Content-Type và method; không coi CORS là CSRF protection.
- Rotate session ID sau login, MFA, privilege elevation và thay đổi credential quan trọng.
- Hủy session server-side khi logout hoặc revoke.
- Đặt idle timeout và absolute lifetime.
- Không chia sẻ session cookie giữa subdomain không cần thiết.

SameSite là một lớp bảo vệ hữu ích nhưng không thay thế toàn bộ CSRF design. Cần xem xét same-site subdomain, legacy browser behavior, cross-site integration và các request được phép từ bên ngoài.

## 12. Refresh token rotation, reuse detection và session lifecycle

Refresh token tồn tại lâu hơn access token và thường cho phép tiếp tục phiên. Thiết kế nên xác định:

- Refresh token được cấp cho loại client nào.
- Token family/session được lưu ở đâu.
- Mỗi lần refresh có rotate token không.
- Token cũ được đánh dấu consumed/revoked ra sao.
- Reuse token cũ kích hoạt hành động nào.
- Logout, password reset, account disable và incident response thu hồi những token nào.
- Có giới hạn số thiết bị/session không.

### 12.1. Rotation flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Authorization Server
    participant S as Token Store
    C->>A: Refresh token R1
    A->>S: Check R1 active and unused
    S-->>A: Valid
    A->>S: Mark R1 consumed, create R2
    A-->>C: New access token + refresh token R2
    C->>A: Later refresh with R2
    A->>S: Validate R2 and rotate to R3
    Note over A,S: Reuse of consumed R1 signals possible theft
~~~

Khi phát hiện reuse, authorization server có thể thu hồi toàn bộ token family hoặc session liên quan và yêu cầu người dùng xác thực lại. Cần thiết kế concurrency để hai request refresh đồng thời không tạo false positive hoặc cấp nhiều nhánh token hợp lệ ngoài ý muốn.

### 12.2. Logout

Logout cần xác định rõ phạm vi: logout local session, revoke refresh token, revoke token family, end identity provider session hay logout mọi thiết bị. Chỉ xóa token ở client không bảo đảm token đã bị đánh cắp không còn sử dụng được.

## 13. Token revocation và thời hạn

Access token nên có thời hạn phù hợp với rủi ro và nhu cầu vận hành. Token ngắn hạn giảm thời gian khai thác khi bị lộ, nhưng refresh và re-auth flow phải được thiết kế an toàn.

Các cơ chế thu hồi:

- **Opaque token introspection:** resource server hỏi trạng thái active/revoked.
- **Revocation endpoint:** client yêu cầu authorization server thu hồi token theo giao thức.
- **JWT denylist:** resource server kiểm tra jti hoặc token identifier trong danh sách thu hồi đến expiry.
- **Session/version check:** token mang session/version claim và server so sánh với trạng thái hiện tại.
- **Signing key rotation:** vô hiệu key bị compromise; ảnh hưởng có thể rộng và cần quản lý key rollover.
- **Short expiry:** giảm thời gian token bị chấp nhận nếu không có revocation tức thời.

JWT stateless thường không thể thu hồi tức thời nếu resource server chỉ xác minh chữ ký và expiry. Nếu cần revoke nhanh, phải có một nguồn trạng thái online hoặc chấp nhận giới hạn thời gian đến khi token hết hạn. Tuyên bố logout đã thu hồi token cần dựa trên hành vi thực tế của resource server.

### 13.1. Chọn lifetime theo rủi ro

Không có một thời hạn phù hợp cho mọi token. Access token cho thao tác rủi ro cao hoặc thiết bị không tin cậy có thể cần lifetime ngắn hơn. Token workload nội bộ có thể có lifetime và sender constraint riêng. Refresh token cần rotation, binding và phát hiện reuse.

Đặt:

- Access token lifetime.
- Refresh token absolute lifetime và idle lifetime.
- Session idle timeout và maximum lifetime.
- Authorization code lifetime.
- Password reset/verification token lifetime.
- Revocation propagation target.
- Clock skew allowance.

Không dùng thời hạn dài để tránh phải xây dựng revocation; không dùng thời hạn quá ngắn đến mức client phải lưu credential lâu dài theo cách kém an toàn hơn.

## 14. Sender-constrained token: mTLS và DPoP

Bearer token có thể được sử dụng bởi bất kỳ bên nào lấy được giá trị. Sender-constrained token gắn token với một khóa hoặc danh tính của client để giảm khả năng sử dụng token bị đánh cắp ở nơi khác.

### 14.1. Mutual TLS

mTLS xác thực cả client và server bằng certificate. Trong một số OAuth deployment, access token được ràng buộc với certificate của client; resource server kiểm tra client certificate tương ứng khi token được sử dụng.

Kiểm soát:

- Quản lý cấp phát, rotation, revoke và bảo vệ private key.
- Xác minh certificate chain, identity và binding đúng.
- Đảm bảo proxy/load balancer chuyển tiếp certificate identity an toàn.
- Không tin header certificate do client gửi nếu proxy chưa xác minh và xóa header giả.
- Xác định behavior khi certificate hết hạn hoặc bị revoke.

### 14.2. DPoP

Demonstrating Proof of Possession (DPoP) dùng proof JWT do client ký bằng khóa riêng để ràng buộc request với key của client. Resource server kiểm tra proof, method, target URI, thời gian, token binding và chống replay theo khả năng triển khai.

DPoP giảm giá trị của bearer token bị đánh cắp đơn lẻ nhưng không ngăn mã độc trên chính client sử dụng khóa hoặc thực hiện request thay người dùng. Vẫn cần XSS defense, key protection, token lifetime và authorization đúng.

Sender constraint chỉ hiệu quả nếu mọi thành phần trên đường đi kiểm tra binding. Nếu gateway bỏ qua proof hoặc backend chỉ chấp nhận bearer token, ranh giới bảo vệ có thể bị phá vỡ.

## 15. Token exchange và delegation giữa các dịch vụ

Trong kiến trúc nhiều service, không nên chuyển tiếp cùng một token người dùng đến mọi downstream. Token exchange có thể tạo token mới cho audience và scope cụ thể, đồng thời giữ thông tin delegation/on-behalf-of cần thiết.

Ví dụ:

1. Client có access token dành cho API gateway.
2. Gateway xác minh token và kiểm tra request.
3. Gateway yêu cầu authorization server đổi token cho service Orders với scope orders:read.
4. Service Orders nhận token có audience riêng và chỉ quyền cần thiết.
5. Nếu cần gọi service Billing, Orders lấy token khác cho Billing với scope hẹp.

~~~mermaid
flowchart LR
    Client["Client token: audience Gateway"] --> Gateway["API Gateway"]
    Gateway -->|Exchange / downscope| AS["Authorization Server"]
    AS -->|Token: audience Orders| Orders["Orders service"]
    Orders -->|Exchange / delegated token| AS
    AS -->|Token: audience Billing| Billing["Billing service"]
~~~

### 15.1. Delegation và impersonation

Phân biệt:

- **Delegation/on-behalf-of:** service hành động thay người dùng trong phạm vi được ủy quyền; cần giữ actor và subject để audit.
- **Service identity:** service hành động với quyền của chính workload.
- **Impersonation:** một principal được xem như principal khác; cần kiểm soát đặc biệt vì dễ làm mất attribution.

Token downstream nên giữ thông tin cần thiết để biết ai là subject, ai là actor/client và request đi qua service nào. Không ghi đè subject thành service identity nếu nghiệp vụ cần audit người dùng gốc.

### 15.2. Downscoping

Token exchange nên giảm scope/audience theo từng bước. Không cấp token mới rộng hơn token gốc nếu không có authorization decision riêng. Resource server vẫn phải kiểm tra object, tenant và field.

## 16. Service-to-service và workload identity

Workload cần xác thực khi gọi service khác. Có thể dùng OAuth client credentials, private_key_jwt, mTLS, workload identity federation hoặc token do platform cấp.

Kiểm soát:

- Mỗi workload có identity riêng, không dùng một credential chung cho nhiều ứng dụng.
- Dùng short-lived token hoặc credential rotation tự động.
- Hạn chế scope và audience theo service đích.
- Ưu tiên workload identity federation/managed identity khi có thể thay cho secret tĩnh.
- Không lưu client secret trong source code, container image hoặc repository.
- Không cấp quyền admin chỉ để một job có thể gọi API.
- Xác minh identity ở resource server và ghi audit theo workload.
- Tách môi trường development, staging và production.

Trong Kubernetes, service account token cần được giới hạn audience, quyền RBAC và thời gian; không mount token vào container không cần nó. Với cloud workload, kiểm soát metadata service, federated credential subject/audience và trust policy để workload khác không thể lấy identity của service.

## 17. Key management và JWKS rotation

Nếu dùng JWT ký số, private signing key là tài sản quan trọng. Việc compromise key có thể cho phép tạo token giả cho nhiều service.

Biện pháp:

- Lưu private key trong KMS/HSM hoặc hệ thống quản lý khóa phù hợp.
- Hạn chế principal được phép ký token.
- Tách key theo môi trường, issuer, token purpose hoặc trust domain khi phù hợp.
- Dùng thuật toán và key size theo chuẩn hiện hành.
- Công bố public key qua JWKS từ issuer đã tin cậy.
- Dùng kid để chọn key; duy trì overlap khi rotation.
- Có quy trình emergency rotation khi key bị compromise.
- Audit key creation, access, signing, rotation và deletion.
- Không đưa private key vào image, source control hoặc CI artifact.

### 17.1. Rotation bình thường

1. Tạo key mới và gắn key ID mới.
2. Công bố public key mới trong JWKS.
3. Chờ resource server cập nhật JWKS hoặc có cơ chế refresh khi gặp kid mới.
4. Chuyển issuer sang ký bằng key mới.
5. Duy trì public key cũ trong khoảng thời gian cần thiết cho token còn hiệu lực và cache.
6. Gỡ key cũ sau khi token cũ hết hạn hoặc đã có kế hoạch revoke.

### 17.2. Emergency rotation

Nếu private key bị lộ, chỉ chờ token hết hạn có thể không đủ. Cần ngừng ký bằng key bị compromise, loại key khỏi trust set theo quy trình, buộc refresh JWKS/introspection, thu hồi session/token liên quan và đánh giá token giả đã được phát hành. Việc rotate key có thể gây gián đoạn nếu resource server cache key cũ; cần chuẩn bị kênh cập nhật khẩn cấp.

## 18. Token trong multi-tenant và federation

Token có thể được phát hành bởi nhiều issuer hoặc dùng cho nhiều tenant. Resource server cần biết chính xác issuer nào được tin, issuer đó được phép phát hành cho tenant nào và audience nào được chấp nhận.

Kiểm soát:

- Allowlist issuer và discovery/JWKS endpoint.
- Không lấy issuer hoặc JWKS URL tùy ý từ token hoặc user input.
- Kiểm tra issuer/tenant mapping đã được provision.
- Kiểm tra audience và scope theo từng resource server.
- Không chỉ dựa vào email domain để xác định tenant hoặc quyền.
- Ràng buộc subject với account/membership hiện tại.
- Kiểm tra trạng thái user, consent và federation trust.
- Xử lý account linking và subject migration an toàn.

Với multi-tenant SaaS, một token hợp lệ của tenant A không tự động cho phép truy cập object tenant B. Tenant claim cần được đối chiếu với resource ownership và policy phía server.

## 19. Token leakage qua log, telemetry và vận hành

Token có thể bị lộ khi hệ thống ghi lại request hoặc exception. Những nơi thường bị bỏ quên:

- Reverse proxy, ingress và API gateway access log.
- Application debug log và HTTP wire log.
- APM span, tracing baggage và metrics label.
- Crash dump, heap dump và core dump.
- Browser console, analytics SDK và session replay.
- CI/CD log, build artifact và test fixture.
- Support ticket, screenshot và chat transcript.
- URL, redirect, referer và browser history.
- Message queue dead-letter, retry payload và event archive.

Kiểm soát:

- Redact Authorization, Cookie, Set-Cookie, refresh token, authorization code và secret field.
- Không log request/response nguyên bản ở production nếu có credential.
- Dùng allowlist cho tracing attribute.
- Không dùng token làm metric label hoặc request tag.
- Dùng synthetic token trong test, không dùng token production.
- Hạn chế quyền truy cập APM/log và đặt retention.
- Xóa hoặc rotate credential nếu token xuất hiện trong log không kiểm soát.
- Kiểm tra bản sao trong backup, export và hệ thống log tập trung.

Không ghi token đã che một phần nếu phần còn lại vẫn đủ để brute force hoặc tương quan phiên. Với audit, ghi token identifier đã hash/pseudonymize hoặc jti theo policy thay cho token nguyên vẹn.

## 20. Attack path và threat modeling cho token flow

Mô hình hóa đường đi từ nguồn cấp đến resource server, gồm cả bản sao và đường phụ. Ví dụ:

| Attack path | Tác động | Kiểm soát chính |
|---|---|---|
| XSS đọc token từ localStorage | Chiếm phiên và gọi API | BFF/HttpOnly cookie, CSP, giảm token lifetime, XSS defense |
| Token lộ trong proxy log | Replay đến khi revoke/expire | Redaction, access control log, revoke và rotate |
| ID token gửi đến API | Nhầm audience/type, access không đúng | Token profile và audience validation |
| JWT chấp nhận alg/header sai | Forgery hoặc key confusion | Algorithm allowlist, trusted JWKS, strict claim validation |
| Token có audience quá rộng | Dùng token ở service khác | Audience restriction, token exchange/downscope |
| Refresh token bị đánh cắp | Duy trì phiên lâu dài | Rotation, reuse detection, secure storage, revoke |
| Gateway tin header identity từ client | Giả mạo user/role | Strip untrusted header, authenticate gateway-backend |
| Token tenant A dùng với object tenant B | Cross-tenant access | Tenant/object authorization ở resource server |
| Token không bị revoke sau incident | Tiếp tục truy cập | Introspection/denylist/session version/short expiry |
| JWKS URL do token chỉ định | SSRF hoặc key substitution | Chỉ dùng issuer/JWKS endpoint đã cấu hình |
| Cache introspection quá lâu | Token revoked vẫn active | TTL theo revocation SLA và invalidation |
| Refresh race tạo nhiều nhánh token | Token family không nhất quán | Atomic rotation và concurrency control |

Threat model cần xem xét:

- Tài sản: access/refresh/session token, signing key, client secret, identity claim và resource.
- Threat actor: user độc hại, malware trên client, insider, workload bị compromise, attacker ở network hoặc supply chain.
- Entry point: authorization endpoint, callback, token endpoint, API, introspection, JWKS, logout, refresh và admin console.
- Trust boundary: browser/server, issuer/client, gateway/backend, service/service, tenant/tenant và cloud account.
- Security property: confidentiality, integrity, authenticity, audience, least privilege, freshness và revocability.
- Abuse case: theft, replay, substitution, forgery, privilege escalation, confused deputy và denial of service.

## 21. Phản ứng khi token bị lộ hoặc bị lạm dụng

Khi token hoặc signing key bị compromise, cần xử lý cả token hiện tại, refresh/session family, client credential, key và các bản sao trong hệ thống vận hành.

Quy trình tham khảo:

1. Xác định loại token, issuer, subject/client, audience, scope, tenant và thời gian hiệu lực.
2. Xác định nguồn lộ: browser, mobile, log, proxy, CI, workload, support tool hoặc key store.
3. Tìm token identifier/jti hoặc correlation data trong audit mà không phát tán token nguyên vẹn.
4. Xác định resource server nào đã chấp nhận token và request nào đã được thực hiện.
5. Thu hồi token, refresh token family, session hoặc client credential liên quan.
6. Nếu signing key bị lộ, thực hiện emergency key rotation và cập nhật trust set.
7. Nếu token có thể đã lộ dữ liệu hoặc cho phép thay đổi, đánh giá tác động đến resource và tenant.
8. Rotate secret/API key/certificate liên quan theo dependency map.
9. Xóa token khỏi log/artifact/ticket theo quy trình và kiểm soát backup/retention.
10. Kiểm tra gateway, downstream service và cache có còn chấp nhận token cũ không.
11. Phát hành credential mới, yêu cầu re-authentication hoặc re-consent khi cần.
12. Ghi nhận nguyên nhân gốc, thời gian phát hiện, thời gian revoke và khoảng thời gian token còn được chấp nhận.

Không coi việc xóa token khỏi browser là containment đầy đủ. Token có thể đã bị sao chép sang log, thiết bị khác hoặc attacker-controlled system.

## 22. Inventory và baseline token flow

Mỗi loại token cần có inventory riêng hoặc record trong danh mục credential:

| Trường | Nội dung cần ghi |
|---|---|
| Token type | Access, refresh, ID, session, API key, reset, workload hoặc loại khác |
| Issuer | Identity/authorization server phát hành |
| Subject/client | User, service, application hoặc workload |
| Audience | Resource server/client được phép nhận |
| Scope/permissions | Hành động và tài nguyên được cấp |
| Tenant/context | Tenant, organization hoặc relationship |
| Format | Opaque, JWT/JWS/JWE, cookie session hoặc custom format |
| Storage | Browser, OS secure store, server-side store, secret manager hoặc memory |
| Transport | Header, cookie, back channel hoặc protocol-specific callback |
| Lifetime | Issued-at, expiry, idle/absolute timeout và rotation |
| Validation | Issuer, signature, audience, scope, claims, introspection hoặc binding |
| Revocation | Endpoint, token family, denylist, session store hoặc key rotation |
| Consumer | API, gateway, service, browser, mobile app hoặc operator |
| Logging | Redaction, token identifier và audit source |
| Owner | Service owner, identity owner và security contact |
| Evidence | Configuration, policy, test result, flow diagram và review date |

### 22.1. Baseline khuyến nghị

| Miền | Baseline |
|---|---|
| Protocol | Dùng OAuth/OIDC flow phù hợp; authorization code + PKCE cho public client |
| Token type | Phân biệt access, ID, refresh, session và token nghiệp vụ |
| Audience | Ràng buộc token với resource server cụ thể |
| Scope | Least privilege, scope hẹp và purpose rõ |
| Claims | Tối thiểu hóa; không đưa secret hoặc PII không cần |
| JWT | Algorithm allowlist, trusted issuer/JWKS và strict claim validation |
| Opaque token | Introspection được xác thực, TLS và cache TTL phù hợp |
| Transport | TLS; không đặt access token trong URL |
| Browser | Ưu tiên BFF/HttpOnly cookie khi phù hợp; CSRF/XSS controls |
| Native app | PKCE và OS secure storage; không nhúng client secret |
| Refresh | Rotation, reuse detection, binding và revocation |
| Session | Rotate ID sau login/privilege change; idle và absolute timeout |
| Service identity | Identity riêng, token ngắn hạn, audience/scope hẹp |
| Delegation | Token exchange/downscope; giữ actor và subject |
| Key management | KMS/HSM, rotation, audit và emergency procedure |
| Revocation | Có SLA rõ và test propagation đến mọi resource server |
| Logging | Redact token, code, cookie và secret ở mọi sink |
| Testing | Test positive/negative, replay, substitution, audience, expiry và tenant |
| Lifecycle | Review khi đổi issuer, client, scope, key, API hoặc flow |

## 23. Quy trình review token flow có kiểm soát

Một review nên đi theo data flow từ lúc token được tạo đến khi token hết hiệu lực:

1. **Chốt phạm vi:** issuer, client, resource server, môi trường, tenant và loại người dùng/workload.
2. **Lập token inventory:** loại, format, issuer, subject, audience, scope, lifetime, storage và owner.
3. **Vẽ sequence/data flow:** authorization request, callback, token endpoint, API call, refresh, exchange, logout và revoke.
4. **Đánh dấu trust boundary:** browser/server, client/issuer, gateway/backend, service/service, tenant/tenant và logging system.
5. **Kiểm tra issuance:** client registration, redirect URI, PKCE, state, nonce, consent và claim minimization.
6. **Kiểm tra token profile:** issuer, audience, type, algorithm, signature, expiry, scope và tenant.
7. **Kiểm tra storage:** browser, mobile, server, secret manager, CI và memory dump.
8. **Kiểm tra transport:** TLS, header/cookie, proxy forwarding, URL và log redaction.
9. **Kiểm tra downstream:** token exchange, audience, delegation, actor/subject và service identity.
10. **Kiểm tra lifecycle:** refresh rotation, reuse detection, logout, revocation, expiry và key rotation.
11. **Kiểm tra abuse path:** theft, replay, substitution, confused deputy, scope escalation và cross-tenant.
12. **Chạy test matrix:** đúng/sai issuer, audience, scope, signature, time, token type, client và tenant.
13. **Đánh giá vận hành:** introspection availability, JWKS cache, clock sync, audit và emergency response.
14. **Khắc phục và xác minh:** kiểm tra lại từng consumer và xác nhận token cũ không còn được chấp nhận theo SLA.

Chỉ kiểm thử trong môi trường, tenant, client và resource server thuộc phạm vi được phép. Dùng token giả lập và key test; không replay token production, không tạo token giả cho issuer thật và không thử thu hồi session của người dùng thật.

## 24. Checklist kiểm thử

| Trường hợp | Kết quả mong đợi |
|---|---|
| Access token đúng issuer/audience/scope và còn hạn | Được chấp nhận theo object policy |
| Token hết hạn | Bị từ chối |
| Token có issuer không được tin cậy | Bị từ chối |
| Token có audience dành cho API khác | Bị từ chối |
| ID token được gửi đến resource server | Bị từ chối như access token |
| JWT có chữ ký sai hoặc thuật toán ngoài allowlist | Bị từ chối |
| JWT thiếu claim bắt buộc của token profile | Bị từ chối |
| JWT header chỉ định JWKS URL không tin cậy | Không fetch URL đó |
| Token có scope vượt policy endpoint | Chỉ quyền được cấp mới được thực hiện |
| Token tenant A gọi object tenant B | Bị từ chối |
| Authorization code đã dùng lần hai | Bị từ chối |
| Authorization code đổi với PKCE verifier sai | Bị từ chối |
| Redirect URI không khớp đăng ký | Bị từ chối |
| State không khớp authorization transaction | Response bị từ chối |
| Nonce trong ID token không khớp request | ID token bị từ chối |
| Refresh token đã rotate bị dùng lại | Reuse detection kích hoạt policy |
| Refresh token bị revoke | Không thể cấp access token mới |
| Token nằm trong query string | Không được API chấp nhận theo contract |
| Authorization/Cookie header đi vào log | Được redact |
| Gateway nhận identity header do client giả | Header bị loại bỏ hoặc không được tin |
| Downstream nhận token sai audience | Bị từ chối |
| Introspection timeout | Xử lý fail closed/degrade theo policy đã duyệt |
| JWKS rotation | Key mới được nhận và key cũ ngừng tin theo kế hoạch |
| Logout hoặc account disable | Session/refresh bị revoke theo phạm vi đã định |
| Signing key bị compromise trong diễn tập | Emergency rotation và propagation được xác minh |

Ghi lại token type, test issuer, audience, scope, principal giả lập, request ID, policy version, kết quả và thời gian. Không lưu token nguyên vẹn hoặc private key vào báo cáo kiểm thử.

## 25. Sai lầm thường gặp

- **Coi mọi JWT là access token:** ID token, reset token và assertion khác có audience/purpose khác nhau.
- **Chỉ xác minh chữ ký:** bỏ qua issuer, audience, expiry, scope, tenant và token type.
- **Dùng token có audience rộng:** một token bị lộ có thể truy cập nhiều service hơn nhu cầu.
- **Đưa token vào URL:** token có thể lọt vào log, referrer và browser history.
- **Lưu refresh token trong localStorage:** XSS có thể lấy credential sống lâu.
- **Không dùng PKCE cho public client:** authorization code có thể bị chặn và đổi trái phép.
- **Coi state, nonce và PKCE là một:** mỗi cơ chế bảo vệ một ràng buộc khác nhau.
- **Tin redirect URI từ client:** open redirect hoặc code leakage có thể xảy ra.
- **Chuyển tiếp bearer token đến mọi downstream:** token bị chấp nhận ở sai audience và quyền quá rộng.
- **Không kiểm tra tenant ở resource server:** claim hoặc ID do client gửi có thể dẫn đến cross-tenant access.
- **JWT stateless nhưng tuyên bố revoke tức thời:** resource server vẫn có thể chấp nhận token đến expiry.
- **Refresh rotation không có reuse detection:** token cũ bị đánh cắp có thể tiếp tục được dùng.
- **Tin JWKS URL trong JWT header:** có thể tạo key substitution hoặc SSRF.
- **Log Authorization header để debug:** tạo thêm bản sao credential khó thu hồi.
- **Dùng chung service credential:** khó giới hạn scope và xác định workload gây hành động.
- **Không test key rotation và clock skew:** token hợp lệ bị từ chối hoặc token không hợp lệ được chấp nhận.
- **Chỉ xóa token ở client khi logout:** token đã bị sao chép vẫn có thể hoạt động.

## 26. Tự kiểm tra

1. Token flow gồm những giai đoạn nào từ issuance đến revocation?
2. Access token, refresh token, ID token, authorization code và session token khác nhau ra sao?
3. Vì sao resource server phải kiểm tra audience và token type?
4. State, nonce và PKCE bảo vệ những ràng buộc nào?
5. JWT ký có đồng nghĩa payload được mã hóa không?
6. Resource server cần xác minh những claim và thuật toán nào?
7. Opaque token introspection có ưu điểm và trade-off gì so với JWT self-contained?
8. Refresh token rotation và reuse detection hoạt động như thế nào?
9. Vì sao bearer token cần TLS và không nên xuất hiện trong URL/log?
10. BFF, HttpOnly cookie và secure mobile storage giải quyết những rủi ro nào?
11. Token exchange và downscoping giúp giới hạn quyền giữa các service ra sao?
12. Khi token hoặc signing key bị lộ, cần revoke và rotate những thành phần nào?

Khi trả lời được các câu hỏi này, bạn có thể vẽ và kiểm kê token flow, xác minh đúng issuer/audience/scope, bảo vệ token ở client và network, giới hạn quyền downstream, quản lý refresh/revocation/key rotation và phát hiện đường token bị lộ. Một token flow an toàn bảo đảm token chỉ được phát hành cho đúng chủ thể, chỉ được sử dụng ở đúng tài nguyên, chỉ mang quyền cần thiết và có thể được vô hiệu hóa trong thời gian đã cam kết.
