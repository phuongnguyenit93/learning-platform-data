# Kiểm tra threat model trước khi đưa vào sử dụng

Một tích hợp OAuth 2.0 hoặc OpenID Connect (OIDC) có thể hoạt động đúng trong luồng đăng nhập thử nghiệm nhưng vẫn chứa rủi ro nghiêm trọng khi triển khai thực tế. Ví dụ, redirect URI có thể cho phép chuyển hướng tới domain ngoài, access token có thể bị ghi vào log, API có thể chấp nhận token sai audience, hoặc một dịch vụ trung gian có thể chuyển tiếp token tới resource server không được phép. Các lỗi này thường nằm ở ranh giới giữa nhiều thành phần và không thể phát hiện chỉ bằng cách kiểm tra màn hình đăng nhập.

**Threat modeling** là quy trình nhận diện tài sản, chủ thể, luồng dữ liệu, ranh giới tin cậy, cách attacker có thể lạm dụng hệ thống và biện pháp kiểm soát tương ứng. Với OAuth/OIDC, threat model cần bao quát cả authorization server, identity provider, client, trình duyệt hoặc ứng dụng native, API/resource server, hệ thống lưu token, gateway, dịch vụ downstream và quy trình vận hành khóa. Kết quả phải dẫn tới quyết định có bằng chứng: rủi ro nào đã được giảm, rủi ro nào còn tồn tại, ai chịu trách nhiệm và điều kiện nào phải hoàn tất trước go-live.

Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, threat model là bước thiết kế tích hợp cho web, mobile và dịch vụ. Nó áp dụng ở mức giao thức, kiến trúc và vận hành chung; không phụ thuộc Java, Spring hoặc Spring Security.

## 1. Threat model trả lời những câu hỏi nào?

Trước khi đưa tích hợp vào production, nhóm cần trả lời được:

1. Hệ thống bảo vệ tài sản nào: danh tính, authorization code, access token, refresh token, session, dữ liệu API, khóa ký hay consent?
2. Ai tham gia: người dùng, client, authorization server, identity provider, resource server, workload, quản trị viên và bên thứ ba?
3. Dữ liệu đi qua những thành phần và ranh giới tin cậy nào?
4. Attacker có thể đánh cắp, sửa, phát lại, giả mạo hoặc chuyển tiếp dữ liệu nào?
5. Nếu một thành phần bị compromise, attacker có thể đi tới tài nguyên nào?
6. Mỗi rủi ro được ngăn chặn, phát hiện, giới hạn thiệt hại hoặc phục hồi bằng kiểm soát nào?
7. Bằng chứng nào chứng minh kiểm soát hoạt động đúng trong cấu hình production?
8. Rủi ro còn lại do ai chấp nhận, trong thời hạn bao lâu và với điều kiện gì?

Threat model không chỉ là danh sách lỗ hổng. Nó là mô tả có thể kiểm tra được về hệ thống, các giả định và các quyết định bảo mật. Nếu kiến trúc, issuer, client type, token format, redirect URI, resource server hoặc luồng dữ liệu thay đổi, threat model cần được cập nhật.

## 2. Xác định phạm vi và mục tiêu đánh giá

Không bắt đầu bằng việc liệt kê mọi tấn công OAuth có thể xảy ra. Trước tiên, xác định tích hợp cụ thể cần đánh giá:

- Ứng dụng là server-rendered web, browser-based SPA, mobile/native app, CLI hay backend service?
- Dùng OAuth để ủy quyền, OIDC để xác thực hay cả hai?
- Client là public hay confidential? Credential được bảo vệ ở đâu?
- Authorization server/OP là nội bộ, nhà cung cấp SaaS hay nhiều issuer liên kết?
- Dùng Authorization Code, Device Authorization, Client Credentials hay token exchange?
- Token là JWT hay opaque; API xác minh cục bộ hay dùng introspection?
- Có refresh token, logout SSO, federation, nhiều tenant hoặc service-to-service delegation không?
- Tài nguyên và dữ liệu nhạy cảm nào nằm trong phạm vi?

Phạm vi nên ghi rõ cả những thành phần bên ngoài mà nhóm không kiểm soát. Ví dụ, ứng dụng có thể tin cậy một IdP đối tác để xác thực người dùng, nhưng không kiểm soát cách IdP lưu mật khẩu hoặc xử lý MFA. Khi đó, threat model phải ghi nhận giả định về IdP và xác định kiểm soát ở phía resource tenant để giới hạn quyền nếu IdP gặp sự cố.

## 3. Liệt kê actor và thành phần hệ thống

Một mô hình OAuth/OIDC thường có các actor và thành phần sau:

| Actor/thành phần | Vai trò | Câu hỏi bảo mật |
| --- | --- | --- |
| Resource Owner / end user | Người dùng yêu cầu truy cập tài nguyên. | Có bị phishing, session theft hoặc consent lừa đảo không? |
| Client / Relying Party | Ứng dụng khởi tạo authorization request và sử dụng token. | Là public hay confidential? Token và credential được lưu ở đâu? |
| Authorization Server / OpenID Provider | Xác thực, consent, phát hành code và token. | Issuer, endpoint, khóa, client registration và policy có được tin cậy không? |
| User-Agent | Browser hoặc external browser thực hiện redirect. | URL, cookie, history, extension và referrer có thể làm lộ dữ liệu nào? |
| Resource Server / API | Xác minh access token và bảo vệ tài nguyên. | Có kiểm tra audience, scope, tenant và object-level permission không? |
| API Gateway / reverse proxy | Định tuyến và có thể xác thực token ở lớp biên. | Có ghi token vào log hoặc chuyển token sai đích không? |
| Downstream service | Dịch vụ được gọi tiếp theo. | Token có đúng audience? Có delegation rõ ràng không? |
| Key/secret management | Lưu signing key, client key, certificate và secret. | Ai có thể đọc, sử dụng, xoay vòng hoặc xuất khóa? |
| Operations / administrator | Triển khai, cấu hình, hỗ trợ và xử lý sự cố. | Quyền quản trị có quá rộng? Thay đổi cấu hình có được audit không? |

Không gộp authorization server, identity provider, client và resource server thành một hộp “OAuth”. Mỗi vai trò có trách nhiệm và ranh giới tin cậy riêng, ngay cả khi cùng một nhà cung cấp triển khai nhiều vai trò.

## 4. Vẽ data-flow diagram và trust boundary

Vẽ các luồng dữ liệu thực tế cho từng loại client. Đánh dấu request, response, token, cookie, key, metadata và dữ liệu người dùng đi qua đâu. Một sơ đồ tổng quát:

```mermaid
flowchart LR
    U[Người dùng] -->|Browser / native app| C[OAuth/OIDC Client]
    C -->|Authorization request| AS[Authorization Server / OP]
    AS -->|Code hoặc JARM response| C
    C -->|Token request + PKCE verifier| AS
    AS -->|Access token / ID Token| C
    C -->|Access token| GW[API Gateway]
    GW --> RS[Resource Server]
    RS --> DB[(Dữ liệu và tenant)]
    C --> K[Token / session storage]
    AS --> KM[Signing key / KMS]
    RS --> JWKS[Trusted JWKS / introspection]
```

Trong sơ đồ, xác định ít nhất các trust boundary:

- Thiết bị và mạng của người dùng so với hạ tầng của tổ chức.
- Browser/user-agent so với client backend.
- Client so với authorization server.
- Authorization server so với resource server.
- API gateway so với các dịch vụ downstream.
- Tenant A so với tenant B.
- Production so với staging, development và CI/CD.
- Ứng dụng so với secret manager, KMS/HSM và hệ thống log.

Một luồng đi qua trust boundary cần chỉ rõ dữ liệu được xác minh, mã hóa, giới hạn hoặc làm sạch như thế nào. Không coi private network, cùng cloud account hoặc cùng cluster là bằng chứng đủ để tin cậy mọi service.

## 5. Xác định tài sản và mục tiêu bảo mật

Tài sản cần bảo vệ không chỉ là access token. Có thể phân nhóm:

| Nhóm tài sản | Ví dụ | Mục tiêu bảo vệ |
| --- | --- | --- |
| Credential người dùng | Mật khẩu, MFA session, recovery method. | Không bị client hoặc bên thứ ba thu thập ngoài luồng xác thực được tin cậy. |
| Authorization transaction | `state`, `nonce`, PKCE verifier, authorization code. | Bí mật, toàn vẹn, liên kết đúng request và chỉ dùng một lần. |
| Token | Access token, refresh token, ID Token, Logout Token. | Đúng issuer/audience, không bị lộ hoặc replay ngoài phạm vi. |
| Session | OP session, RP session, device session. | Chống session fixation/theft và thu hồi đúng phạm vi. |
| Client credential | Client secret, private key, certificate, workload identity. | Chỉ workload được phép mới có thể xác thực và sử dụng. |
| Signing/encryption key | AS signing key, client decryption key, mTLS key. | Bảo mật, toàn vẹn, rotation và khả năng thu hồi. |
| Consent/grant | User consent, admin consent, authorization grant. | Đúng client, user, tenant, resource và quyền được chấp thuận. |
| API/data | Hồ sơ, đơn hàng, thanh toán, tài liệu, dữ liệu tenant. | Confidentiality, integrity, availability và authorization chính xác. |
| Audit/configuration | Issuer allowlist, redirect URI, policy, log. | Không bị thay đổi trái phép và có thể truy vết. |

Với mỗi tài sản, ghi chủ sở hữu, nơi lưu, thời gian tồn tại, ai có quyền đọc/ghi và hậu quả nếu bị lộ, sửa hoặc xóa. Ví dụ, refresh token có thể tồn tại lâu và tạo access token mới; do đó cần mức bảo vệ cao hơn một authorization code ngắn hạn.

## 6. Phân tích theo STRIDE và abuse case

STRIDE là một cách phân loại mối đe dọa theo sáu nhóm. Có thể dùng nó để rà soát từng thành phần và luồng dữ liệu:

| Nhóm | Câu hỏi | Ví dụ OAuth/OIDC |
| --- | --- | --- |
| Spoofing | Attacker giả mạo ai hoặc thành phần nào? | Giả issuer, client, redirect endpoint hoặc workload identity. |
| Tampering | Dữ liệu nào có thể bị sửa? | Sửa authorization response, scope, tenant ID hoặc callback parameter. |
| Repudiation | Có thể phủ nhận hành động vì thiếu bằng chứng không? | Không có audit cho admin consent, token exchange hoặc thay đổi redirect URI. |
| Information Disclosure | Credential hoặc dữ liệu nào có thể bị lộ? | Token trong log, URL, crash dump, browser storage hoặc trace. |
| Denial of Service | Có thể làm gián đoạn thành phần nào? | Flood token endpoint, introspection, JWKS refresh hoặc callback. |
| Elevation of Privilege | Có thể tăng quyền bằng cách nào? | Scope/audience escalation, BOLA, tenant crossing hoặc confused deputy. |

STRIDE không thay thế phân tích theo flow. Một rủi ro có thể thuộc nhiều nhóm. Ví dụ, authorization code injection vừa có thể là tampering vừa dẫn tới elevation of privilege. Ngoài STRIDE, hãy viết abuse case bằng ngôn ngữ hành động: “Attacker kiểm soát browser session, thay redirect URI, lấy code của nạn nhân và đổi code thành token”.

## 7. Phân tích authorization request và callback

Đây là khu vực thường xuyên đi qua browser và chịu ảnh hưởng của input bên ngoài. Threat model cần kiểm tra:

- Redirect URI có được đăng ký chính xác và kiểm tra nhất quán ở authorization endpoint và token exchange không?
- Có open redirect, wildcard host, wildcard path hoặc callback động dựa trên query/header không?
- Client có tạo `state` ngẫu nhiên cho mỗi transaction và xác minh khi callback không?
- Authorization Code Flow có dùng PKCE `S256` cho public client và theo policy cho confidential client không?
- OIDC có tạo `nonce` và xác minh trong ID Token không?
- Client hỗ trợ nhiều issuer có ràng buộc transaction với issuer dự kiến để chống mix-up không?
- Callback có từ chối response mơ hồ, tham số trùng lặp hoặc transaction đã dùng không?
- Error response có được xử lý an toàn, không render HTML hoặc tự mở URL từ dữ liệu chưa tin cậy không?
- Query string, fragment và form body có bị log hoặc chuyển tiếp sang trang khác không?

### Abuse case: authorization code bị đánh cắp

Attacker lấy code từ callback URL, browser history, log hoặc redirect URI không an toàn rồi thử đổi code tại token endpoint.

Biện pháp cần có:

1. Authorization Code có thời hạn ngắn và chỉ dùng một lần.
2. PKCE `S256` ràng buộc code với verifier do client giữ.
3. Redirect URI được so khớp chính xác.
4. Client authentication được áp dụng với confidential client.
5. `state` và OIDC `nonce` được xác minh đúng vai trò.
6. Callback và token exchange không ghi code/verifier vào log.

## 8. Phân tích issuer, discovery và key distribution

Discovery và JWKS là nguồn cấu hình tin cậy của client và resource server. Một issuer sai hoặc metadata bị thay thế có thể dẫn tới token validation sai.

Threat model cần hỏi:

- Issuer được cấu hình từ đâu và ai phê duyệt?
- Client có chấp nhận issuer từ query parameter, email domain hoặc token chưa xác minh không?
- Discovery URL có thể bị attacker điều khiển để gây SSRF hoặc tải metadata từ host tùy ý không?
- `issuer` trong metadata có khớp chính xác issuer dự kiến không?
- JWKS có được lấy từ URL gắn với issuer đã tin cậy không?
- Khi `kid` không tồn tại, hệ thống có refresh JWKS từ nguồn tin cậy có giới hạn hay fail-open?
- Rotation key có overlap phù hợp và có quy trình khi private key bị compromise không?
- TLS certificate, DNS, proxy và cache metadata có được bảo vệ không?

Không tải metadata/JWKS từ `jku`, `x5u` hoặc URL do JWT chưa xác minh cung cấp. Không cho người dùng nhập issuer tùy ý rồi để backend fetch URL đó nếu không có allowlist, kiểm tra SSRF và quy trình onboarding.

## 9. Phân tích client type và client authentication

Phân loại client là bước quan trọng vì public client không thể bảo vệ secret tĩnh như backend confidential client.

| Client type | Ví dụ | Rủi ro trọng tâm |
| --- | --- | --- |
| Confidential web client | Web app có backend. | Secret/private key bị lộ qua config, log, CI/CD hoặc quyền vận hành. |
| Browser-based SPA | JavaScript chạy trong browser. | XSS, token exposure, malicious dependency, browser storage và CSRF với cookie. |
| Native/mobile app | Ứng dụng cài trên thiết bị. | Thiết bị bị compromise, custom URI scheme interception, local storage và embedded secret. |
| CLI/device | Công cụ terminal hoặc thiết bị hạn chế nhập liệu. | Shell history, terminal output, device code phishing và credential cache. |
| Machine-to-machine client | Service, worker hoặc automation. | Workload credential theft, overbroad client permission và lateral movement. |

Kiểm tra phương thức client authentication: `client_secret_basic`, `private_key_jwt`, mTLS hoặc workload identity theo khả năng AS. Client secret đóng gói trong SPA/mobile binary không phải secret đáng tin cậy. Với public client, ưu tiên PKCE và cơ chế sender constraint phù hợp thay vì giả vờ biến client thành confidential bằng cách obfuscate.

## 10. Phân tích token lifecycle và replay

Token có mục đích, audience và vòng đời khác nhau. Threat model phải theo dõi token từ lúc phát hành, lưu trữ, sử dụng, refresh đến thu hồi.

| Token | Rủi ro chính | Kiểm soát cần xem xét |
| --- | --- | --- |
| Authorization code | Interception, injection, replay. | PKCE, short lifetime, one-time use, exact redirect URI. |
| Access token | Theft, replay, wrong audience, overbroad scope. | TLS, short TTL, audience/scope restriction, sender constraint, revocation strategy. |
| Refresh token | Theft và tạo access token mới kéo dài. | Secure storage, rotation/reuse detection hoặc sender constraint, revocation. |
| ID Token | Replay hoặc dùng nhầm làm API credential. | Xác minh OIDC claims, nonce, issuer/audience; không dùng thay access token. |
| Logout Token | Forgery, replay hoặc logout nhầm session. | Verify signature/issuer/audience/event/jti và correlation theo sid/sub. |
| Token Exchange output | Delegation abuse, audience/scope escalation. | Subject/actor policy, target allowlist, scope ceiling, short TTL và audit. |

Đối với JWT access token, resource server có thể xác minh cục bộ và không biết token vừa bị thu hồi nếu không có cơ chế bổ sung. Với opaque token, introspection có thể cung cấp trạng thái tập trung nhưng tạo dependency mạng và cache trade-off. Threat model phải nêu rõ thời gian tối đa một token bị thu hồi vẫn có thể được chấp nhận.

## 11. Phân tích refresh token và session

Refresh token thường có giá trị cao vì có thể cấp access token mới. Hãy kiểm tra:

- Refresh token được lưu ở đâu, ai đọc được và có bị backup/log không?
- Có rotation, reuse detection hoặc sender constraint không?
- Khi phát hiện refresh token cũ được dùng lại, AS thu hồi token family/grant hay chỉ từ chối request?
- Có idle timeout và absolute lifetime phù hợp không?
- Logout local, logout SSO và token revocation được phân biệt rõ không?
- Session cookie có `Secure`, `HttpOnly`, `SameSite` phù hợp và được hủy phía server không?
- Session fixation, concurrent sessions, device management và account recovery được xử lý ra sao?
- Khi user bị disable hoặc guest membership bị thu hồi, session và refresh token bị ảnh hưởng thế nào?

### Abuse case: refresh token bị replay

Attacker lấy refresh token từ storage hoặc backup. Nếu AS chấp nhận refresh token lâu dài mà không rotation/reuse detection, attacker có thể liên tục lấy access token mới.

Biện pháp gồm secure storage, rotation hoặc sender constraint, phát hiện reuse, thu hồi token family, giới hạn lifetime và audit sự kiện refresh bất thường. Không giả định xóa cookie ở một RP sẽ tự thu hồi refresh token tại AS.

## 12. Phân tích resource server và API authorization

Xác minh access token là điều kiện cần, nhưng API còn phải kiểm tra quyền trên hành động và dữ liệu cụ thể.

Resource server cần xác minh theo token profile:

- Chữ ký hoặc trạng thái introspection.
- `iss` khớp issuer tin cậy.
- `aud` dành cho API hiện tại.
- `exp`, `nbf` và các điều kiện thời gian.
- Scope/permission cần cho endpoint/action.
- Token type và sender constraint nếu sử dụng.
- Subject, client, actor và tenant context theo policy.
- Object-level authorization và business state.

Các câu hỏi bổ sung:

- Có endpoint nào chỉ kiểm tra đăng nhập mà không kiểm tra object permission không?
- Có API list/search/export/bulk nào bỏ sót tenant filter không?
- Gateway có xác minh token rồi downstream lại tin header do gateway tự gửi mà không có trust boundary rõ không?
- Access token có bị chuyển tiếp tới service không nằm trong audience không?
- ID Token có bị sử dụng nhầm làm bearer token gọi API không?
- CORS có bị nhầm là authorization control không? CORS không thay thế xác thực và phân quyền phía server.

### Abuse case: token đúng chữ ký nhưng sai audience

Attacker lấy token dành cho Orders API và gửi tới Payments API. Nếu Payments API chỉ kiểm tra chữ ký và thời hạn mà bỏ qua `aud`, token có thể được chấp nhận ngoài mục đích ban đầu.

Biện pháp là audience restriction, scope/resource policy và xác minh độc lập tại từng resource server. Không dựa vào gateway như lớp duy nhất nếu downstream có thể được truy cập trực tiếp.

## 13. Phân tích federation và multi-tenancy

Với nhiều issuer hoặc tenant, threat model cần xác định chính xác trust mapping:

- Issuer nào được tin cậy cho client hoặc tenant nào?
- Identity được khóa theo `(iss, sub)` hay một mapping nội bộ có kiểm chứng?
- Home tenant và resource tenant được phân biệt thế nào?
- Guest invitation được ràng buộc với identity nào và có expiry/one-time use không?
- Tenant context đến từ claim tin cậy, membership server-side hay input của client?
- Group/role claim có thể bị stale hoặc vượt giới hạn kích thước không?
- Admin consent có cấp application permission quá rộng không?
- Khi user rời home tenant hoặc guest membership hết hạn, token/session hiện tại bị vô hiệu hóa thế nào?

Không dùng email, domain hint hoặc `X-Tenant-ID` do client gửi làm bằng chứng duy nhất. Resource server phải kiểm tra membership, tenant boundary và object-level permission. Nếu một user có mặt ở nhiều tenant, policy cần xác định tenant đang hoạt động cho từng transaction.

## 14. Phân tích token forwarding, delegation và service-to-service

Trong kiến trúc microservice, token có thể đi qua gateway và nhiều dịch vụ. Mỗi lần chuyển tiếp là một trust decision.

Threat model cần xem xét:

- Service A có chuyển nguyên bearer token sang B dù token chỉ dành cho A không?
- B có xác minh audience và issuer độc lập không?
- Một service có thể bị dụ dùng quyền của nó thay mặt subject (confused deputy) không?
- Token exchange có allowlist audience/resource và scope ceiling theo client không?
- Subject và actor có được phân biệt trong delegation context không?
- Workload identity có tách khỏi user identity không?
- Redirect HTTP client có thể chuyển Authorization header sang origin khác không?
- SSRF có thể khiến service gửi token tới URL do attacker kiểm soát không?

Nếu A cần gọi B thay mặt người dùng, cân nhắc token exchange theo RFC 8693 để lấy token mới dành cho B với scope tối thiểu. Nếu A gọi bằng quyền của chính workload, dùng client/workload identity riêng. Không chuyển tiếp token gốc như một giải pháp mặc định.

## 15. Phân tích consent và quyền quản trị

Consent là một tài sản và một quyết định authorization. Threat model cần hỏi:

- Người dùng có hiểu ứng dụng nào đang yêu cầu quyền và quyền đó dùng cho resource nào không?
- Scope có vượt quá chức năng thực tế của client không?
- Có phân biệt delegated permission và application permission không?
- Admin consent có được phê duyệt theo tenant, owner và mục đích không?
- Có thể xem, thu hồi hoặc rà soát consent/grant không?
- Ứng dụng có thể đổi redirect URI, publisher metadata hoặc scope mà không qua review không?
- Consent screen có thể bị giả mạo hoặc bị lợi dụng để phishing không?

Không coi việc người dùng bấm “Accept” là bằng chứng rằng scope được thiết kế hợp lý. Client chỉ nên yêu cầu quyền cần thiết; AS và resource server phải thực thi grant đã cấp. Quyền tenant-wide hoặc app-only cần phê duyệt và audit riêng.

## 16. Phân tích logout và thu hồi

Logout thường gồm nhiều lớp: local RP session, OP SSO session, token revocation, front-channel/back-channel logout và session ở downstream. Threat model cần xác định cam kết chính xác của nút “Đăng xuất”.

- Local logout có hủy session phía server và xóa cookie đúng domain/path không?
- RP-Initiated Logout dùng `end_session_endpoint` từ metadata issuer tin cậy không?
- `post_logout_redirect_uri` có đăng ký chính xác không?
- `state` logout có ngẫu nhiên, ngắn hạn, một lần và được xác minh không?
- Back-channel Logout Token có được xác minh chữ ký, issuer, audience, event, `jti`, `sid`/`sub` và từ chối `nonce` không?
- Event trùng hoặc đến trễ có thể hủy nhầm session mới không?
- Token đã phát hành còn hiệu lực bao lâu sau logout/revocation?
- Các node, cache, job nền và RP khác có đồng bộ trạng thái không?

Không thông báo “đã đăng xuất mọi ứng dụng” chỉ vì OP đã redirect về callback. Cần có bằng chứng và định nghĩa thời gian đồng bộ phù hợp.

## 17. Xếp hạng rủi ro và ưu tiên xử lý

Sau khi xác định threat, đánh giá rủi ro theo tác động và khả năng xảy ra. Có thể dùng ma trận đơn giản:

| Mức | Hướng dẫn đánh giá | Ví dụ |
| --- | --- | --- |
| Critical | Có thể chiếm quyền diện rộng, lộ dữ liệu nhạy cảm hoặc bypass xác thực/phân quyền với khả năng khai thác thực tế. | Private signing key bị lộ; token sai audience được chấp nhận ở nhiều API; client đặc quyền exchange sang admin resource không giới hạn. |
| High | Có thể chiếm tài khoản, replay token hoặc truy cập dữ liệu quan trọng trong phạm vi đáng kể. | Refresh token bị đánh cắp không rotation; redirect URI cho phép lấy authorization code. |
| Medium | Tác động có giới hạn hoặc cần điều kiện khai thác bổ sung. | Một số log nội bộ chứa metadata phiên nhưng chưa có token; logout propagation chậm trong một số RP. |
| Low | Tác động nhỏ, khó khai thác và có kiểm soát bù trừ. | Thiếu một cảnh báo vận hành không làm thay đổi quyết định authorization. |

Đánh giá cần ghi rõ:

- **Impact:** dữ liệu, người dùng, tenant hoặc dịch vụ bị ảnh hưởng.
- **Likelihood:** mức độ dễ khai thác, exposure, yêu cầu quyền và khả năng attacker đạt điều kiện.
- **Exploit path:** các bước attacker phải thực hiện và thành phần bị lợi dụng.
- **Existing controls:** kiểm soát hiện tại và bằng chứng chúng hoạt động.
- **Residual risk:** rủi ro còn lại sau khi áp dụng kiểm soát.
- **Owner/due date:** người chịu trách nhiệm và thời hạn xử lý.

Không dùng điểm số để che lấp một đường khai thác đã được chứng minh. Nếu một lỗi cho phép truy cập trái phép dữ liệu tenant khác, cần xử lý theo tác động thực tế và policy của tổ chức.

## 18. Chọn cách xử lý rủi ro

Với mỗi threat, chọn một hoặc nhiều cách:

1. **Avoid:** bỏ tính năng hoặc flow không cần thiết, ví dụ loại bỏ Password Grant.
2. **Mitigate:** áp dụng PKCE, exact redirect URI, audience restriction, secure storage hoặc rate limit.
3. **Detect:** audit token exchange, cảnh báo refresh token reuse, theo dõi issuer/key mismatch.
4. **Limit blast radius:** scope tối thiểu, token TTL ngắn, tenant isolation, sender constraint và workload identity riêng.
5. **Recover:** revocation, key rotation, credential reset, session invalidation và incident response.
6. **Accept:** chỉ khi có người có thẩm quyền chấp nhận residual risk, nêu lý do, thời hạn và kiểm soát bù trừ.

Không ghi “đã xử lý” chỉ vì có một cấu hình được bật. Cần xác định cấu hình áp dụng cho đúng client/resource/tenant, có hiệu lực ở production và được kiểm thử bằng cả positive lẫn negative case.

## 19. Ma trận threat và control cho OAuth/OIDC

| Threat | Tài sản bị ảnh hưởng | Kiểm soát phòng ngừa/phát hiện |
| --- | --- | --- |
| Authorization code interception | Authorization code, session. | Authorization Code + PKCE `S256`, exact redirect URI, short-lived one-time code. |
| CSRF/login CSRF | Browser transaction và session. | `state`, transaction binding, CSRF protection cho cookie-based endpoint. |
| OIDC replay/mix-up | Authentication response, ID Token. | Issuer binding, `nonce`, audience validation, transaction-specific issuer. |
| Open redirect | Code/token và user navigation. | Exact redirect registration, loại open redirect, allowlist destination. |
| Token theft/replay | Access/refresh token. | TLS, secure storage, redacted logs, short TTL, rotation, DPoP/mTLS khi phù hợp. |
| Wrong audience | API data/action. | Resource-specific audience và validation tại từng API. |
| Scope/role escalation | Privileged operation. | Least privilege, server-side policy, admin consent review. |
| BOLA/IDOR | Object và tenant data. | Object-level authorization, tenant predicate, negative tests. |
| Client credential compromise | Token endpoint và downstream API. | KMS/secret manager, workload identity, rotation, client allowlist, kill switch. |
| SSRF/discovery abuse | Metadata, JWKS, token hoặc internal endpoint. | Trusted issuer registry, URL allowlist, egress control, DNS/IP validation. |
| Refresh token reuse | Long-lived grant. | Rotation/reuse detection hoặc sender constraint, revoke token family. |
| Logout desynchronization | RP session, API access. | Back-channel/front-channel policy, session mapping, token lifecycle, reconciliation. |
| Federation trust abuse | Identity và tenant membership. | Issuer onboarding, `(iss, sub)` binding, tenant membership validation. |
| DoS against AS/RS | Availability. | Rate limit, quotas, timeout, bounded JWKS refresh, circuit breaker. |

Ma trận này là điểm khởi đầu. Mỗi hệ thống cần bổ sung threat riêng theo flow, dữ liệu, nhà cung cấp và mức độ nhạy cảm.

## 20. Kế hoạch kiểm thử trước go-live

Threat model chỉ có giá trị khi các kiểm soát được kiểm tra. Lập test case cho luồng bình thường và trường hợp bị từ chối:

| Kiểm thử | Hành vi mong đợi |
| --- | --- |
| State thiếu, sai hoặc replay | Client từ chối callback và không tạo session. |
| PKCE verifier sai hoặc thiếu | Token endpoint từ chối đổi code theo policy. |
| Redirect URI sai một ký tự | AS từ chối request. |
| Response từ issuer khác transaction | Client từ chối mix-up. |
| ID Token sai `iss`, `aud`, `exp` hoặc `nonce` | Client từ chối authentication. |
| Access token sai audience | Resource server từ chối. |
| Token thiếu scope | API từ chối action tương ứng. |
| Token đúng nhưng object/tenant sai | API từ chối và không tiết lộ dữ liệu ngoài phạm vi. |
| Refresh token reuse | AS phát hiện reuse hoặc từ chối theo policy. |
| Client credential bị thu hồi | Token endpoint từ chối client. |
| `kid` không tìm thấy/JWKS lỗi | Hệ thống refresh từ nguồn tin cậy có giới hạn hoặc fail closed. |
| Logout event giả hoặc replay | RP từ chối hoặc xử lý idempotent theo event đã xác minh. |
| Token trong log/tracing | Không có credential thô trong log, trace hoặc analytics. |
| Redirect outbound từ HTTP client | Authorization header không bị gửi sang origin ngoài trust policy. |
| Token exchange yêu cầu audience/scope ngoài allowlist | AS từ chối hoặc chỉ cấp đúng quyền được policy cho phép. |

Kiểm thử cần chạy với cấu hình production-equivalent, không chỉ môi trường mock. Ghi lại phiên bản client, issuer, metadata, redirect URI, policy, token profile và kết quả test. Với nhà cung cấp bên ngoài, lưu bằng chứng cấu hình hoặc chứng nhận phù hợp và vẫn kiểm tra phần tích hợp do tổ chức tự kiểm soát.

## 21. Go-live gate: điều kiện tối thiểu trước khi phát hành

Một tích hợp không nên được đưa vào production nếu chưa đáp ứng các điều kiện liên quan đến phạm vi của nó:

- [ ] Sơ đồ data-flow, actor, trust boundary và tài sản đã được review.
- [ ] Issuer/OP được phê duyệt; discovery metadata và JWKS đến từ nguồn tin cậy.
- [ ] Client type, redirect URI và client authentication được phân loại/cấu hình đúng.
- [ ] Authorization Code dùng PKCE `S256`; `state` và OIDC `nonce` được xử lý đúng.
- [ ] Không dùng flow đã lỗi thời hoặc không phù hợp với threat model.
- [ ] Access token có audience, scope, TTL và token type phù hợp.
- [ ] Resource server xác minh token và thực thi object/tenant authorization.
- [ ] Refresh token, session, logout và revocation có vòng đời được xác định.
- [ ] Client credential, signing key và encryption key có owner, storage, rotation và recovery plan.
- [ ] Log/trace không chứa token, secret, authorization code hoặc PKCE verifier.
- [ ] Các negative security test quan trọng đã pass và có bằng chứng.
- [ ] Threat mức Critical/High đã được xử lý hoặc có quyết định risk acceptance hợp lệ.
- [ ] Monitoring, alert, incident response và rollback plan đã sẵn sàng.
- [ ] Có owner vận hành, lịch review và điều kiện kích hoạt threat model lại.

Go-live approval cần dựa trên bằng chứng kiểm soát, không chỉ dựa trên việc login demo thành công. Nếu còn rủi ro Critical/High chưa xử lý, phải có quyết định của người có thẩm quyền theo quy trình risk acceptance; nhóm triển khai không tự bỏ qua chỉ để kịp lịch phát hành.

## 22. Ví dụ threat model: mobile app gọi API qua gateway

Một mobile app dùng OIDC Authorization Code + PKCE để đăng nhập. App nhận access token có audience dành cho API gateway. Gateway định tuyến đến Orders API; Orders API có thể gọi Inventory API.

### Tài sản và giả định

- Access token và refresh token trên thiết bị.
- PKCE verifier và authorization transaction.
- User session và tenant membership.
- Orders và Inventory data.
- Client registration, issuer metadata và signing key.
- Giả định IdP và TLS trust chain được quản trị.

### Threat được ưu tiên

1. Malware trên thiết bị lấy refresh token.
2. Attacker dùng token dành cho gateway gọi trực tiếp Inventory API.
3. Gateway log Authorization header.
4. Orders API chuyển tiếp bearer token sang Inventory dù audience không phù hợp.
5. Guest đổi tenant ID để truy cập order của tenant khác.
6. Client credential hoặc workload identity của Orders service bị compromise.

### Kiểm soát

- Dùng external user-agent, PKCE `S256`, redirect URI native app phù hợp và state/nonce.
- Lưu refresh token trong secure storage của hệ điều hành; áp dụng rotation/reuse detection hoặc sender constraint nếu hỗ trợ.
- Token có audience hẹp; mỗi API xác minh audience độc lập.
- Gateway redacts Authorization header; trace chỉ dùng correlation ID.
- Orders dùng token exchange để lấy token dành cho Inventory, hoặc workload identity riêng theo nghiệp vụ.
- Tenant context lấy từ membership/claim tin cậy; truy vấn có tenant predicate và object-level authorization.
- Credential workload được quản lý qua secret manager/KMS, có rotation và kill switch.

### Bằng chứng go-live

- Test sai redirect URI, state, PKCE và nonce bị từ chối.
- Token sai audience bị cả gateway và API từ chối.
- Guest không thể đổi tenant hoặc đọc object không được chia sẻ.
- Log/trace được kiểm tra không có token thô.
- Refresh token reuse và credential revocation được diễn tập.
- Incident response xác định được client, subject, actor, audience và thời điểm mà không cần lưu token nguyên bản.

## 23. Vận hành, giám sát và cập nhật threat model

Threat model không kết thúc ở ngày go-live. Các thay đổi sau cần kích hoạt review:

- Thêm issuer, tenant, client type, redirect URI hoặc resource server.
- Thay đổi grant, response mode, token format, scope hoặc audience.
- Bật token exchange, federation, admin consent hoặc workload identity mới.
- Thay đổi session store, gateway, proxy, cache, log pipeline hoặc secret manager.
- Key rotation, key compromise, refresh token reuse hoặc incident bảo mật.
- Thay đổi nhà cung cấp IdP/AS, SDK, browser policy hoặc mobile platform.
- Xuất hiện CVE, RFC/BCP mới hoặc khuyến nghị bảo mật mới ảnh hưởng flow đang dùng.

Theo dõi các tín hiệu như authorization failure bất thường, redirect mismatch, issuer/audience mismatch, refresh reuse, token exchange ngoài mẫu, JWKS refresh thất bại, login từ thiết bị mới và truy cập cross-tenant. Log phải hỗ trợ điều tra nhưng không lưu token hoặc secret thô.

Mỗi threat nên có owner, trạng thái, control, test evidence, residual risk và ngày review tiếp theo. Khi một kiểm soát bị tắt, cấu hình thay đổi hoặc telemetry cho thấy giả định không còn đúng, đánh giá lại mức rủi ro.

## 24. Mẫu ghi nhận threat và quyết định

Có thể dùng mẫu sau cho từng threat:

```yaml
threat_id: OIDC-THREAT-014
title: Access token bị chuyển tiếp tới resource server sai audience
component: Orders API -> Inventory API
asset: Access token và dữ liệu Inventory
actor: Attacker kiểm soát request hoặc Orders workload
preconditions:
  - Orders API nhận bearer token dành cho Orders API
  - Outbound client có thể chuyển tiếp Authorization header
attack_path:
  - Attacker kích hoạt request khiến Orders gọi Inventory
  - Orders chuyển tiếp token gốc
  - Inventory bỏ qua audience validation
impact: Unauthorized access to Inventory data
likelihood: Medium
severity: High
controls:
  - Inventory xác minh aud độc lập
  - Orders dùng token exchange hoặc workload identity
  - Outbound client không forward token sang origin ngoài allowlist
verification:
  - Test token aud=Orders tại Inventory phải bị từ chối
owner: API Platform
status: Mitigated
residual_risk: Low
review_trigger: Thay đổi service topology hoặc token policy
```

Mẫu này chỉ là định dạng quản lý nội bộ; các giá trị phải được thay bằng dữ liệu thực của hệ thống. Không đưa access token, refresh token, private key hoặc secret vào threat register.

## 25. Checklist tổng hợp trước khi đưa tích hợp vào sử dụng

- [ ] Xác định scope, loại client, issuer, grant, resource server và dữ liệu trong phạm vi.
- [ ] Liệt kê actor, thành phần, tài sản và trust boundary.
- [ ] Vẽ data-flow cho từng client type và đường service-to-service.
- [ ] Phân tích STRIDE cùng abuse case theo từng flow.
- [ ] Kiểm tra authorization request, redirect URI, state, PKCE, nonce và issuer binding.
- [ ] Kiểm tra discovery, JWKS, TLS, SSRF và key rotation.
- [ ] Kiểm tra client authentication và bảo vệ credential.
- [ ] Kiểm tra access token, refresh token, ID Token, audience, scope và replay.
- [ ] Kiểm tra API authorization, tenant boundary và object-level access.
- [ ] Kiểm tra consent, admin permission, federation và guest lifecycle.
- [ ] Kiểm tra token forwarding, token exchange và confused deputy.
- [ ] Kiểm tra logout, revocation, cache và session consistency.
- [ ] Đánh giá log, monitoring, rate limit, availability và incident response.
- [ ] Xếp hạng rủi ro, gán owner và xử lý Critical/High trước go-live.
- [ ] Chạy positive/negative security tests trên cấu hình gần production.
- [ ] Lưu bằng chứng, residual risk, quyết định chấp nhận và ngày review.

## Tài liệu tham khảo

- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 7636 – Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 8252 – OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 8414 – OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 9207 – OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
- [RFC 8693 – OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 – OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 – OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
- [OWASP Threat Modeling](https://owasp.org/www-community/Threat_Modeling)
