# OAuth 2.0 Security Best Current Practice

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, OAuth 2.0 cung cấp cơ chế ủy quyền để client truy cập protected resource; OpenID Connect (OIDC) bổ sung lớp xác thực danh tính người dùng. Một hệ thống an toàn phải bảo vệ toàn bộ chuỗi từ lúc client khởi tạo authorization request, người dùng xác thực và consent, authorization server phát hành code/token, đến khi resource server xác minh token và kiểm tra quyền.

**OAuth 2.0 Security Best Current Practice (BCP)** được chuẩn hóa trong RFC 9700. Tài liệu này tổng hợp các rủi ro đã được quan sát trong triển khai OAuth và đưa ra yêu cầu bảo vệ hiện đại. Trọng tâm là giảm khả năng đánh cắp hoặc phát lại authorization code/token, ngăn giả mạo authorization server và redirect, giới hạn quyền token, bảo vệ refresh token, đồng thời giữ ranh giới tin cậy rõ giữa client, authorization server và resource server.

BCP áp dụng cho ứng dụng web, ứng dụng trình duyệt, mobile native, CLI và service-to-service. Không có một cấu hình duy nhất phù hợp mọi client: loại client, khả năng giữ bí mật, cách nhận redirect, loại token và threat model quyết định biện pháp cụ thể. Bài học trình bày các nguyên tắc giao thức và kiến trúc chung, không phụ thuộc Java, Spring hay Spring Security.

## 1. Mục tiêu và ranh giới bảo mật của OAuth/OIDC

Một triển khai cần bảo vệ các tài sản sau:

- Danh tính và phiên đăng nhập của người dùng.
- Authorization code đang chờ đổi token.
- Access token và refresh token.
- Client credential, private key và certificate.
- Consent, scope, audience và quan hệ ủy quyền.
- Dữ liệu và thao tác tại resource server.
- Metadata issuer, endpoint và khóa ký token.

Các ranh giới chính:

| Thành phần | Trách nhiệm bảo mật |
|---|---|
| User-Agent / browser | Hiển thị trang xác thực, consent và chuyển hướng; không được để lộ credential qua script hoặc extension không tin cậy |
| OAuth client / OIDC RP | Tạo authorization request an toàn, giữ transaction state, bảo vệ code/token và xác minh response |
| Authorization server (AS) | Xác thực người dùng/client, kiểm tra request, consent, phát hành code/token và hỗ trợ revoke |
| OpenID Provider (OP) | Cung cấp xác thực OIDC và phát hành ID token |
| Resource server (RS) | Xác minh access token, audience, scope và policy trước khi trả dữ liệu hoặc thực hiện hành động |
| Gateway / proxy | Giữ trust boundary, bảo vệ header và không chuyển token sang upstream ngoài dự kiến |

Bảo mật phải được áp dụng ở từng ranh giới. HTTPS không sửa được redirect URI yếu; chữ ký JWT hợp lệ không thay thế audience check; PKCE không thay thế xác minh issuer; consent không thay thế authorization tại API.

## 2. Chọn authorization code flow với PKCE

Với ứng dụng tương tác người dùng, Authorization Code Flow là lựa chọn mặc định. Client nhận authorization code qua redirect rồi đổi code tại token endpoint. Code có thời hạn ngắn, chỉ dùng một lần và không trực tiếp cấp quyền gọi API.

PKCE theo RFC 7636 ràng buộc authorization request với token request bằng một verifier bí mật tạm thời:

1. Client tạo code_verifier ngẫu nhiên đủ mạnh cho từng authorization transaction.
2. Client tính code_challenge, thường dùng phương thức S256.
3. Client gửi code_challenge và code_challenge_method trong authorization request.
4. Authorization server lưu challenge gắn với authorization code.
5. Khi đổi code, client gửi code_verifier.
6. Authorization server tính lại challenge và chỉ cấp token nếu khớp.

~~~mermaid
sequenceDiagram
    participant C as OAuth/OIDC Client
    participant B as Browser
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>C: Tạo code_verifier và S256 challenge
    C->>B: Authorization request + challenge + state
    B->>AS: Chuyển request
    AS->>B: Xác thực và consent
    AS-->>B: Redirect về client với authorization code
    B-->>C: Code + state
    C->>C: Kiểm tra state
    C->>AS: Token request + code_verifier
    AS->>AS: Kiểm tra PKCE và code
    AS-->>C: Access token (và ID token nếu OIDC)
    C->>RS: API request với access token
    RS->>RS: Xác minh token và quyền
~~~

PKCE làm cho authorization code bị đánh cắp khó đổi thành token nếu attacker không có verifier. Dùng PKCE cho public client là yêu cầu bảo vệ quan trọng; confidential client cũng nên dùng để giảm rủi ro code injection và interception.

## 3. Không dùng implicit grant và Resource Owner Password Credentials

Implicit grant trả access token trực tiếp trong authorization response của user-agent. Cách này làm token đi qua front channel và tăng nguy cơ lộ qua browser history, URL, script, referrer hoặc thành phần trung gian. RFC 9700 khuyến nghị không dùng implicit grant; ứng dụng nên dùng Authorization Code Flow với PKCE.

Resource Owner Password Credentials (ROPC), còn gọi password grant, yêu cầu client thu thập trực tiếp username/password của người dùng. Client khi đó phải xử lý credential của người dùng, làm suy yếu ranh giới xác thực và không tương thích tốt với MFA, passkey, federation hoặc step-up authentication. Không dùng ROPC cho hệ thống mới; chuyển sang authorization code flow hoặc grant phù hợp với workload.

Không thay implicit bằng một biến thể tự chế đưa access token qua URL fragment hoặc query. Token cần được trả qua token endpoint trong back-channel theo flow đã chuẩn hóa.

## 4. Redirect URI phải được đăng ký và so khớp chính xác

Redirect URI là điểm quay lại của authorization response. Nếu authorization server chấp nhận URI quá rộng, attacker có thể lợi dụng open redirector, wildcard hoặc biến thể URI để lấy authorization code.

Nguyên tắc:

- Đăng ký redirect URI cụ thể cho từng client.
- So khớp chính xác với URI đã đăng ký theo quy tắc của RFC 9700.
- Không dùng wildcard host/path hoặc pattern quá rộng.
- Không cho phép redirect URI do người dùng cuối tùy ý nhập.
- Không dùng endpoint redirect có open redirect hoặc có thể chuyển tiếp đến domain ngoài.
- Kiểm tra scheme, host, port và path theo registration; tránh biến thể encoding hoặc normalization khác nhau giữa proxy và ứng dụng.
- Giữ redirect URI nhất quán trong authorization request và token request khi flow yêu cầu.

Với native app, tuân theo RFC 8252 và cơ chế redirect dành cho nền tảng như claimed HTTPS URI hoặc loopback redirect phù hợp. Không giả định custom URI scheme độc quyền nếu scheme có thể bị ứng dụng khác chiếm. Dù nền tảng dùng loại redirect nào, authorization server phải áp dụng quy tắc registration và client phải kiểm tra callback đúng transaction.

## 5. Bảo vệ state, nonce và PKCE đúng mục đích

Ba giá trị thường xuất hiện trong OIDC Authorization Code Flow nhưng không thay thế nhau:

| Giá trị | Mục đích | Kiểm tra ở đâu |
|---|---|---|
| state | Liên kết authorization response với transaction do client khởi tạo; hỗ trợ chống CSRF/callback injection | Client so khớp response với state lưu cho transaction |
| nonce | Ràng buộc ID token với OIDC authentication request và chống replay | Client so khớp claim nonce trong ID token |
| code_verifier / code_challenge | Ràng buộc authorization code với client đã khởi tạo request | Authorization server xác minh khi đổi code |

Tạo giá trị ngẫu nhiên đủ mạnh, không tái sử dụng giữa các transaction và lưu tạm an toàn. Không dùng một state cố định cho mọi người dùng. Không đưa dữ liệu nhạy cảm trực tiếp vào state nếu không được bảo vệ và xác thực.

PKCE bảo vệ code interception/injection; state vẫn hữu ích để quản lý transaction và kiểm tra callback. OIDC nonce bảo vệ liên kết authentication response; nó không thay cho state hoặc PKCE.

## 6. Chống authorization server mix-up

Trong hệ thống có nhiều authorization server hoặc issuer, client có thể bị lừa gửi code đến token endpoint sai hoặc chấp nhận response từ issuer không mong đợi. Đây là nhóm tấn công authorization server mix-up.

Biện pháp quan trọng:

- Client xác định issuer dự kiến từ cấu hình hoặc discovery metadata đã tin cậy.
- Dùng issuer identification trong authorization response theo RFC 9207 khi được hỗ trợ và xác minh giá trị iss.
- Hoặc dùng redirect URI riêng biệt cho từng authorization server khi phù hợp.
- Chỉ đổi code tại token endpoint của issuer đã khởi tạo transaction.
- Không lấy token endpoint từ dữ liệu chưa xác minh trong response hoặc từ URL do caller cung cấp.
- Với multi-tenant/multi-issuer, ánh xạ tenant/client sang allow-list issuer có kiểm soát.

Không chỉ dựa vào việc code có vẻ hợp lệ. Code được cấp bởi issuer A không được gửi đến token endpoint của issuer B.

## 7. Dùng PAR và JAR để bảo vệ authorization request

Authorization request có thể chứa redirect URI, scope, resource, state, nonce và nhiều tham số khác. Nếu request được truyền qua browser hoặc bị sửa trên đường đi, attacker có thể thay đổi tham số.

Hai cơ chế bổ sung:

- **Pushed Authorization Requests (PAR, RFC 9126):** client gửi authorization parameters trực tiếp đến authorization server qua back-channel; server trả request_uri ngắn hạn để browser tham chiếu.
- **JWT-Secured Authorization Request (JAR, RFC 9101):** client đóng gói request parameters trong JWT được ký hoặc bảo vệ theo profile để authorization server xác minh nguồn gốc và tính toàn vẹn.

PAR giảm lượng tham số nhạy cảm đi qua front channel và giúp AS áp dụng policy trước khi người dùng tương tác. JAR bảo vệ tính toàn vẹn của authorization request. Hai cơ chế có thể kết hợp theo hỗ trợ của provider; chúng không thay thế PKCE, redirect URI validation hoặc consent.

## 8. Bảo vệ client credential

Confidential client phải xác thực tại token endpoint bằng phương thức đã đăng ký. Không coi client_id là bí mật. Client secret tĩnh cần được lưu trong secret manager, giới hạn quyền đọc, xoay vòng và giám sát.

Các lựa chọn mạnh hơn tùy kiến trúc:

- Private Key JWT: client ký assertion bằng private key; authorization server xác minh public key đã đăng ký.
- Mutual TLS (mTLS, RFC 8705): client chứng minh sở hữu certificate qua TLS.
- Secret-based authentication chỉ khi phù hợp với khả năng bảo vệ và policy.

Public client như SPA hoặc native mobile app không thể giữ client secret dùng chung một cách bí mật. Không nhúng secret vào binary, bundle JavaScript hoặc file cấu hình phân phối cho người dùng. PKCE bảo vệ authorization code; nó không biến public client thành confidential client.

## 9. Bảo vệ token endpoint

Token endpoint là nơi đổi authorization code, refresh token hoặc thực hiện grant khác. Đây là endpoint nhạy cảm vì response có thể chứa access token và refresh token.

Kiểm soát cần có:

- Bắt buộc HTTPS và xác minh TLS.
- Xác thực confidential client theo phương thức đăng ký.
- Xác minh redirect URI và PKCE khi đổi authorization code.
- Kiểm tra code chưa hết hạn, chưa dùng và thuộc đúng client.
- Ràng buộc refresh token với client và grant phù hợp.
- Giới hạn grant type được phép cho từng client.
- Áp dụng rate limit và phát hiện credential stuffing/token abuse.
- Trả response token với cache-control phù hợp, thường là no-store.
- Không ghi code, token, client secret hoặc assertion thô vào log.

Token endpoint phải từ chối grant hoặc token type không được client registration cho phép. Không suy ra quyền từ việc client gửi tham số scope hoặc audience.

## 10. Access token phải giới hạn audience và resource

Access token cần được phát hành cho resource server cụ thể. Nếu token dùng được ở nhiều API không liên quan, việc rò rỉ một token có thể mở rộng ảnh hưởng.

Các biện pháp:

- Dùng audience/resource restriction.
- Chỉ cấp scope cần thiết cho API đích.
- Dùng Resource Indicators theo RFC 8707 khi kiến trúc hỗ trợ.
- Không gửi token của API A sang API B.
- Resource server xác minh aud và từ chối token dành cho resource khác.
- Downstream service dùng token riêng hoặc Token Exchange khi cần audience khác.

Audience restriction giảm khả năng token bị phát lại ở API khác. Scope restriction giảm hành động được phép trong API. Cả hai đều cần được kiểm tra ở resource server.

## 11. Bảo vệ Bearer token và cân nhắc sender-constrained token

Bearer token có thể được sử dụng bởi bên nào nắm giữ token. Vì vậy:

- Chỉ truyền qua HTTPS.
- Không đặt token trong URL, query string hoặc fragment.
- Không ghi token vào log, trace, analytics, crash report hoặc telemetry.
- Không gửi token đến host tùy ý hoặc chuyển tiếp qua redirect không an toàn.
- Giữ token trong memory/secure storage phù hợp với nền tảng.
- Dùng access token có thời hạn phù hợp.

Với rủi ro replay cao, có thể dùng sender-constrained token:

- **mTLS-bound token:** ràng buộc token với certificate của client.
- **DPoP (RFC 9449):** ràng buộc token với khóa của client và proof gắn với HTTP request.

Resource server phải thực thi binding tương ứng. Không coi token DPoP-bound là Bearer thông thường rồi bỏ qua proof; không cho rằng chỉ bật TLS client certificate đã tự động ràng buộc token nếu AS không phát hành token theo profile đó.

## 12. Refresh token: rotation hoặc sender constraint

Refresh token thường sống lâu hơn access token và có thể cấp access token mới. Nếu bị đánh cắp, attacker có thể duy trì quyền truy cập sau khi access token cũ hết hạn.

Với public client, RFC 9700 yêu cầu biện pháp phát hiện replay phù hợp, thường là:

- **Refresh token rotation:** mỗi lần sử dụng, AS phát hành refresh token mới và vô hiệu hóa token cũ; nếu token cũ bị dùng lại, AS có thể phát hiện reuse và thu hồi token family/grant.
- **Sender-constrained refresh token:** ràng buộc token với client key/certificate để token bị sao chép không dễ dùng từ nơi khác.

Ngoài ra:

- Ràng buộc refresh token với client và grant ban đầu.
- Đặt idle timeout và absolute lifetime theo rủi ro.
- Giới hạn scope/resource của token mới.
- Thu hồi token family khi phát hiện reuse hoặc compromise.
- Lưu refresh token trong OS-protected storage hoặc secret store.
- Không ghi refresh token vào log hoặc URL.

Không triển khai rotation chỉ ở client. Authorization server phải quản lý trạng thái token family và phát hiện reuse một cách nhất quán.

## 13. OIDC: xác minh ID token và không nhầm với access token

ID token là assertion xác thực dành cho OIDC client (Relying Party). Client phải xác minh tối thiểu theo OIDC Core và cấu hình issuer:

- Chữ ký hợp lệ theo khóa và thuật toán được tin cậy.
- iss khớp issuer đã cấu hình.
- aud chứa client_id của RP.
- azp được kiểm tra khi có nhiều audience theo quy tắc OIDC.
- exp chưa hết hạn; iat hợp lý theo policy.
- nonce khớp với giá trị client đã gửi nếu request có nonce.
- Các kiểm tra bổ sung theo flow/profile, ví dụ auth_time khi có max_age.

Không chỉ decode payload rồi tin claim. Không dùng ID token làm access token gọi API. Resource server phải xác minh access token theo audience và token profile dành cho API.

OIDC xác nhận danh tính và ngữ cảnh đăng nhập; OAuth access token ủy quyền truy cập resource. Hai loại token có mục đích và audience khác nhau.

## 14. Scope, consent và least privilege

Client chỉ nên yêu cầu scope cần thiết cho chức năng người dùng vừa khởi tạo. Scope rộng làm tăng hậu quả khi token bị lộ hoặc client bị xâm nhập.

Nguyên tắc:

- Chia quyền theo hành động và resource.
- Không xin admin hoặc wildcard scope nếu không cần.
- Hiển thị consent rõ ràng, nêu client và dữ liệu/quyền được yêu cầu.
- Không coi consent một lần là quyền vô thời hạn nếu policy yêu cầu re-consent.
- Hỗ trợ thu hồi consent/grant khi người dùng hoặc quản trị viên cần.
- Resource server vẫn kiểm tra quyền trên object và tenant, không chỉ dựa vào scope.

Consent là quyết định của người dùng trong một ngữ cảnh; authorization server vẫn phải áp dụng policy và resource server vẫn phải enforcement quyền.

## 15. Redirect, browser và cookie session

Browser-based client có các rủi ro như XSS, CSRF, open redirect và rò rỉ token qua storage. Cần:

- Dùng Authorization Code Flow với PKCE.
- So khớp redirect URI chính xác.
- Không lưu token dài hạn trong nơi JavaScript không tin cậy có thể đọc.
- Cân nhắc Backend for Frontend (BFF) để giữ token ở server-side và dùng cookie phiên có thuộc tính bảo vệ.
- Nếu dùng cookie, đặt Secure, HttpOnly và SameSite phù hợp; có CSRF protection cho thao tác thay đổi trạng thái.
- CSP, output encoding, dependency hygiene và XSS prevention.
- Không coi CORS là cơ chế xác thực hoặc authorization.

Nếu SPA giữ access token, cần threat model rõ về XSS, thời gian lưu và cách bảo vệ. BFF giảm việc để token tiếp xúc với JavaScript nhưng tạo yêu cầu bảo vệ session cookie và CSRF ở backend.

## 16. Native mobile và ứng dụng desktop

Native app là public client, không thể giữ client secret dùng chung. Theo RFC 8252:

- Dùng external user-agent/system browser cho authorization.
- Dùng Authorization Code Flow với PKCE.
- Không thu thập mật khẩu người dùng trong app hoặc WebView nhúng.
- Dùng redirect URI dành cho native app đã đăng ký.
- Bảo vệ token trong secure storage của hệ điều hành.
- Không đưa token vào clipboard, log, notification hoặc backup không kiểm soát.
- Hỗ trợ logout, revocation và xử lý thiết bị mất.

Không dùng embedded user-agent để đăng nhập nếu có thể dùng system browser; embedded browser có thể cho app quan sát credential hoặc cookie của người dùng. Với desktop CLI, Device Authorization Grant có thể phù hợp khi không có browser tương tác trực tiếp.

## 17. Client Credentials và service-to-service

Client Credentials Grant phù hợp khi workload gọi API bằng danh tính của chính workload, không đại diện người dùng cuối. Dùng cho machine-to-machine, job nền hoặc service account theo policy.

Biện pháp:

- Ưu tiên private_key_jwt hoặc mTLS khi phù hợp thay cho shared secret tĩnh.
- Cấp scope và audience tối thiểu.
- Xoay credential và quản lý vòng đời certificate/key.
- Không chia sẻ một client credential giữa nhiều service không liên quan.
- Resource server phân biệt client/workload principal với user principal.
- Không dùng Client Credentials để giả lập delegated user context.
- Nếu cần gọi thay mặt người dùng, dùng delegation/token exchange theo policy được hỗ trợ.

Client Credentials token đại diện client; nó không tự chứng minh người dùng đã đăng nhập hoặc đồng ý một thao tác.

## 18. Authorization server và quản lý khóa ký

Authorization server là trust anchor cho token. Cần bảo vệ:

- Private signing key trong HSM/KMS hoặc hệ thống quản lý khóa phù hợp.
- Quy trình tạo, phân quyền truy cập, rotation và thu hồi khóa.
- Thuật toán ký theo allow-list, tránh algorithm confusion.
- JWKS chỉ công bố public key phù hợp.
- Metadata/discovery endpoint được phục vụ qua HTTPS.
- Không tải jku/x5u hoặc URL khóa tùy ý từ token để xác minh chính token đó.
- Rate limit endpoint đăng nhập, consent, PAR, token và revocation.
- Giám sát thay đổi cấu hình issuer, redirect URI, client credential và signing key.

Khi xoay khóa, cần giai đoạn overlap phù hợp để resource server cập nhật JWKS; khi khóa bị compromise, cần quy trình purge cache và vô hiệu hóa token liên quan theo khả năng hệ thống.

## 19. Resource server phải tự thực thi authorization

Resource server không được mặc định tin rằng token hợp lệ đồng nghĩa request được phép. Với JWT, cần kiểm tra chữ ký, iss, aud, exp, nbf, token profile và scope. Với opaque token, dùng introspection hoặc cơ chế tin cậy phù hợp.

Sau token validation, kiểm tra:

- Principal là user, client hay actor nào.
- Scope có đủ cho endpoint/action không.
- Resource có thuộc tenant hoặc owner được phép không.
- Field nhạy cảm có được hiển thị/cập nhật không.
- Policy contextual hoặc relationship có thỏa mãn không.

Nếu token không hợp lệ, thường trả 401. Nếu token hợp lệ nhưng thiếu quyền, thường trả 403; có thể dùng 404 để che giấu sự tồn tại của resource theo policy nhất quán.

## 20. Logout, revocation và session management

Logout cục bộ, OP logout và token revocation có phạm vi khác nhau:

- Local logout xóa trạng thái và credential tại client.
- OIDC RP-Initiated Logout yêu cầu OP kết thúc phiên SSO theo endpoint và policy hỗ trợ.
- OAuth Token Revocation theo RFC 7009 yêu cầu AS thu hồi token/grant.
- Resource server có thể cần introspection, denylist hoặc access token TTL ngắn để phản ánh revocation.

Không giả định xóa token trên thiết bị thu hồi bản sao bị đánh cắp. JWT tự chứa có thể vẫn được chấp nhận đến exp nếu resource server không kiểm tra trạng thái thu hồi. Refresh token cần rotation/sender constraint và remote revoke khi thiết bị mất.

## 21. Legacy: loại bỏ luồng và cấu hình yếu

Khi nâng cấp hệ thống cũ, ưu tiên thay thế:

| Cấu hình/luồng cũ | Hướng chuyển đổi |
|---|---|
| Implicit grant | Authorization Code + PKCE |
| ROPC/password grant | OIDC Authorization Code hoặc grant workload phù hợp |
| Public client dùng client_secret nhúng | Public client + PKCE; không giả vờ secret là bí mật |
| Redirect URI wildcard/open redirect | URI đăng ký cụ thể và exact matching |
| Token trong URL | Authorization header hoặc response handling chuẩn |
| Access token dùng chung nhiều API | Audience/resource restriction |
| Refresh token không có replay detection | Rotation hoặc sender constraint |
| Dùng ID token gọi API | Access token đúng audience |
| Tin role/tenant từ client header | Principal và attributes từ nguồn tin cậy |
| JWKS URL lấy từ token header | Issuer cấu hình sẵn và JWKS URI tin cậy |

Không thay đổi flow mà bỏ qua client capability, redirect URI và token semantics. Nên di chuyển theo client group, theo dõi lỗi tương thích và thu hồi luồng cũ sau khi client đã chuyển đổi.

## 22. Các tấn công cần đưa vào threat model

| Tấn công | Điều kiện tạo rủi ro | Biện pháp chính |
|---|---|---|
| Authorization code interception | Code bị lộ qua redirect hoặc app khác | PKCE, redirect URI chặt, code ngắn hạn một lần |
| Code injection | Attacker chèn code vào callback | PKCE và state/transaction binding |
| CSRF/login CSRF | Callback không gắn với request do client khởi tạo | state, PKCE và kiểm tra transaction |
| Mix-up | Client nhầm issuer/token endpoint | issuer identification hoặc redirect riêng |
| Open redirect | Redirect URI chuyển tiếp đến domain attacker | exact redirect matching, loại open redirector |
| Token replay | Bearer token bị sao chép | TLS, audience restriction, short TTL, DPoP/mTLS |
| Refresh token replay | Refresh token cũ bị dùng lại | Rotation hoặc sender constraint |
| Consent phishing | Người dùng bị lừa cấp quyền rộng | Hiển thị client/scope rõ, least privilege, revoke |
| SSRF qua jku/x5u | Token điều khiển URL fetch khóa | Không tin URL từ token; JWKS từ issuer trust |
| Client impersonation | Secret/public client bị giả mạo | Client authentication phù hợp, key protection |
| BOLA/BFLA | Token hợp lệ nhưng API thiếu object/function checks | Authorization tại resource server |

Threat model cần xem xét cả lỗi cấu hình, log leakage, dependency compromise và vận hành khóa; không chỉ các lỗi trong giao thức.

## 23. Logging, monitoring và incident response

Theo dõi các tín hiệu:

- Tỷ lệ authorization error, token error và PKCE failure tăng đột biến.
- Redirect URI hoặc issuer không khớp.
- Refresh token reuse.
- Nhiều token request bất thường từ cùng client.
- Unknown kid/JWKS refresh bất thường.
- Scope hoặc audience request vượt baseline.
- Consent mới cho quyền nhạy cảm.
- Token được dùng từ thiết bị/địa điểm hoặc workload bất thường.

Log nên ghi request ID, client reference, issuer alias, audience, scope đã chuẩn hóa, decision và reason code. Không ghi authorization code, access token, refresh token, client secret, private key hoặc toàn bộ ID token. Dữ liệu subject và IP phải tuân thủ policy bảo vệ dữ liệu.

Khi credential hoặc signing key bị lộ, cần có playbook: vô hiệu hóa client/key, revoke grant/token family, purge JWKS cache khi cần, yêu cầu đăng nhập lại, kiểm tra audit, đánh giá API đã bị truy cập và thông báo theo quy trình sự cố.

## 24. Checklist OAuth/OIDC Security Best Current Practice

Trước khi phát hành hệ thống, hãy xác nhận:

- [ ] Dùng Authorization Code Flow với PKCE cho client tương tác phù hợp.
- [ ] Không dùng implicit grant hoặc ROPC cho hệ thống mới.
- [ ] Redirect URI được đăng ký và exact-match; không có open redirector.
- [ ] state, nonce và PKCE được tạo ngẫu nhiên, lưu theo transaction và kiểm tra đúng mục đích.
- [ ] Client xác minh issuer/authorization server; chống mix-up bằng iss response hoặc redirect URI riêng.
- [ ] PAR/JAR được cân nhắc cho authorization request có yêu cầu bảo vệ cao.
- [ ] Public client không nhúng client_secret; confidential client bảo vệ credential và xác thực tại token endpoint.
- [ ] Token endpoint xác minh code, client, redirect URI, PKCE, grant và thời hạn.
- [ ] Access token bị giới hạn audience/resource và scope.
- [ ] Bearer token chỉ đi qua HTTPS, không ở URL hoặc log.
- [ ] DPoP/mTLS được áp dụng khi cần chống replay và được RS thực thi đầy đủ.
- [ ] Refresh token có rotation hoặc sender constraint phù hợp, phát hiện reuse và có revoke.
- [ ] OIDC client xác minh chữ ký, iss, aud, azp, exp, iat và nonce khi áp dụng.
- [ ] ID token không được dùng thay access token.
- [ ] Consent hiển thị rõ client và quyền; scope tuân theo least privilege.
- [ ] Resource server kiểm tra token và authorization trên action, object, tenant và field.
- [ ] Logout, OP logout, revocation và remote session management có semantics rõ.
- [ ] Signing key, JWKS, metadata và rotation được quản lý an toàn.
- [ ] Log/trace redaction token và secret; có giám sát và incident response.
- [ ] Có kiểm thử negative cho redirect mismatch, state/nonce mismatch, PKCE failure, mix-up, replay, audience/scope sai và refresh token reuse.

## 25. Tài liệu chuẩn cần tham chiếu

- **RFC 9700:** Best Current Practice for OAuth 2.0 Security.
- **RFC 6749:** The OAuth 2.0 Authorization Framework.
- **RFC 7636:** Proof Key for Code Exchange by OAuth Public Clients (PKCE).
- **RFC 8252:** OAuth 2.0 for Native Apps.
- **RFC 9207:** OAuth 2.0 Authorization Server Issuer Identification.
- **RFC 9126:** OAuth 2.0 Pushed Authorization Requests.
- **RFC 9101:** The OAuth 2.0 Authorization Framework: JWT-Secured Authorization Request (JAR).
- **RFC 8707:** Resource Indicators for OAuth 2.0.
- **RFC 8705:** OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens.
- **RFC 9449:** OAuth 2.0 Demonstrating Proof of Possession (DPoP).
- **RFC 7009:** OAuth 2.0 Token Revocation.
- **RFC 7662:** OAuth 2.0 Token Introspection.
- **OpenID Connect Core 1.0:** Authentication, ID Token và RP validation.

Khi áp dụng tiêu chuẩn, cần đọc đúng profile và phiên bản mà authorization server, client và resource server cùng hỗ trợ. Không lấy một tham số hoặc hành vi riêng của nhà cung cấp làm quy tắc phổ quát của OAuth/OIDC.

## 26. Những điểm cần ghi nhớ

- RFC 9700 là nền tảng BCP hiện đại cho việc bảo vệ OAuth 2.0.
- Authorization Code Flow với PKCE là lựa chọn chính cho client tương tác; tránh implicit grant và ROPC.
- Redirect URI phải đăng ký cụ thể và so khớp chính xác.
- state, nonce và PKCE có mục đích riêng; cần kiểm tra đúng transaction.
- Client phải xác minh issuer để tránh authorization server mix-up.
- Public client không thể giữ client secret; confidential client cần client authentication và credential management.
- Access token phải giới hạn audience/resource và scope; resource server luôn tự kiểm tra quyền.
- Refresh token cần rotation hoặc sender constraint, phát hiện replay và khả năng thu hồi.
- ID token dành cho OIDC client; access token dành cho resource server.
- HTTPS, bảo vệ storage, redaction log, key management và monitoring là các lớp bảo vệ bắt buộc.
- Logout, OP logout và token revocation là những hành động khác nhau.
- BCP cần được áp dụng xuyên suốt client, authorization server, OpenID Provider và resource server.

OAuth/OIDC an toàn khi mỗi thành phần chỉ tin dữ liệu đến từ nguồn đã xác minh, mỗi token chỉ mang quyền cần thiết và mọi redirect, code, token, phiên cùng quyết định authorization đều được ràng buộc với đúng client, issuer, người dùng và resource. RFC 9700 cung cấp baseline để thiết kế và rà soát các ràng buộc đó trong cả hệ thống mới lẫn hệ thống legacy.

