# Lập ma trận hỗ trợ trước tích hợp

Trước khi tích hợp một ứng dụng với Authorization Server (AS), OpenID Provider (OP), API gateway hoặc hệ thống định danh cũ, đội kỹ thuật cần lập **ma trận hỗ trợ** cho các chuẩn và khả năng thực tế của từng thành phần. Ma trận này ghi rõ giao thức, profile, grant, phương thức xác thực client, loại token, cơ chế bảo vệ, endpoint, claim, giới hạn vận hành và kết quả kiểm thử mà mỗi bên hỗ trợ. Nó giúp phát hiện sớm những khác biệt giữa tiêu chuẩn, tài liệu nhà cung cấp và hành vi thật của môi trường triển khai.

OAuth 2.0 và OpenID Connect gồm nhiều RFC, profile và tùy chọn. Hai hệ thống cùng tuyên bố “hỗ trợ OAuth 2.0” chưa chắc tương thích: một bên có thể yêu cầu PKCE `S256`, bên kia chỉ hỗ trợ client secret; một bên phát hành JWT access token có audience, bên kia phát hành opaque token; một bên có PAR, DPoP hoặc mTLS, bên kia không có. Ma trận hỗ trợ làm rõ các điều kiện này trước khi viết adapter, cấu hình client hoặc đưa dữ liệu người dùng vào luồng tích hợp.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, ma trận hỗ trợ giúp đánh giá khả năng tương thích của web, mobile, service, API và hệ thống legacy trên cùng một ngôn ngữ giao thức. Nó bao quát ủy quyền OAuth 2.0, xác thực OIDC, token, phiên, consent, thu hồi và phòng vệ. Các nguyên tắc áp dụng chung, không phụ thuộc Java, Spring hay Spring Security.

## 1. Vì sao cần lập ma trận trước khi tích hợp?

Tên chuẩn chỉ cho biết một phần hợp đồng. Một nhà cung cấp có thể tuyên bố hỗ trợ OAuth 2.0 nhưng chỉ hỗ trợ một số grant, một kiểu client authentication hoặc một dạng token. Hệ thống legacy có thể hỗ trợ SAML 2.0 nhưng không có OIDC; API cũ có thể nhận API key hoặc session cookie mà không hiểu bearer token. Nếu không làm rõ từ đầu, nhóm tích hợp dễ phát hiện thiếu tính năng ở giai đoạn muộn, rồi phải hạ mức bảo vệ để chạy được.

Ma trận giúp trả lời các câu hỏi:

- Thành phần nào đóng vai trò OAuth client, AS/OP, resource server, gateway hoặc identity broker?
- Flow nào được hỗ trợ cho browser, mobile, service và workload?
- PKCE, redirect URI, client authentication và token endpoint có tuân thủ profile mong muốn không?
- Access token là JWT hay opaque; audience, scope, issuer và token type được biểu diễn thế nào?
- JWKS, introspection, revocation, refresh token rotation, PAR, JAR, DPoP hoặc mTLS có sẵn không?
- Claim, consent, logout, MFA và session semantics có tương thích không?
- Có giới hạn nào về thời hạn token, kích thước request, rate limit, clock skew, cache hoặc số lượng key?
- Các yêu cầu bảo mật nào chưa đáp ứng, và rủi ro có thể được xử lý ở đâu?

Ma trận cũng là tài liệu ra quyết định. Nó cho phép phân biệt tính năng bắt buộc, tùy chọn, không hỗ trợ và chưa được xác minh. Không nên ghi “supported” chỉ dựa trên brochure hoặc một lần thử happy path.

## 2. Xác định vai trò và ranh giới của từng hệ thống

Trước khi so sánh chuẩn, cần ghi rõ vai trò của từng thành phần. Một sản phẩm có thể đảm nhiệm nhiều vai trò, nhưng mỗi luồng phải xác định bên nào chịu trách nhiệm cho từng bước.

| Vai trò | Trách nhiệm chính | Câu hỏi cần xác minh |
|---|---|---|
| OAuth client | Khởi tạo authorization request, nhận code/token và gọi API | Public hay confidential? Có PKCE? Có client authentication nào? |
| Authorization Server (AS) | Xác thực client, xử lý grant, cấp token và quản lý consent | Hỗ trợ grant, scope, resource, refresh, revocation và policy nào? |
| OpenID Provider (OP) | AS cung cấp chức năng OIDC để xác thực người dùng | Discovery, ID token, nonce, UserInfo, logout và claim nào? |
| Resource server | Bảo vệ API và xác minh access token | JWT hay introspection? Kiểm tra audience/scope/actor ra sao? |
| API gateway | Định tuyến, xác minh token hoặc áp dụng policy ở biên | Có giữ nguyên token? Có token exchange? Downstream xác minh gì? |
| Identity broker | Kết nối IdP/OIDC/SAML hoặc directory khác | Mapping subject, session, MFA và logout thế nào? |
| Legacy application | Ứng dụng cũ dùng session, SAML, LDAP hoặc cơ chế riêng | Có thể liên kết danh tính? Có adapter? Có giới hạn không thể thay đổi? |

Vẽ luồng tin cậy trước khi điền ma trận. Ví dụ: browser → BFF → AS/OP → BFF → API gateway → resource server. Với mỗi hop, ghi loại credential, bên phát hành, bên nhận, cách xác minh và dữ liệu được truyền. Việc này tránh nhầm ID token với access token hoặc coi session cookie của ứng dụng là OAuth credential.

## 3. Quy ước trạng thái hỗ trợ

Nên dùng trạng thái rõ ràng và có bằng chứng, thay vì ghi chú tự do như “có vẻ hỗ trợ”. Một bộ trạng thái thực dụng:

| Trạng thái | Ý nghĩa | Điều kiện ghi nhận |
|---|---|---|
| `REQUIRED` | Khả năng bắt buộc cho thiết kế | Được security/architecture requirement phê duyệt |
| `SUPPORTED` | Thành phần hỗ trợ và đã kiểm chứng | Có tài liệu phiên bản và test evidence |
| `PARTIAL` | Chỉ hỗ trợ một phần hoặc có điều kiện | Ghi rõ điều kiện, giới hạn và tác động |
| `UNSUPPORTED` | Thành phần không hỗ trợ | Có xác nhận từ tài liệu/nhà cung cấp hoặc thử nghiệm |
| `UNKNOWN` | Chưa đủ bằng chứng | Cần hỏi nhà cung cấp hoặc chạy test |
| `NOT_APPLICABLE` | Không liên quan đến vai trò/luồng đang xét | Có lý do rõ ràng, không dùng để che thiếu sót |
| `BLOCKED` | Có điều kiện phụ thuộc chưa đáp ứng | Ghi dependency, owner và cách gỡ blocker |

Không dùng `SUPPORTED` cho một tính năng chỉ vì endpoint tồn tại. Cần xác minh cả hành vi thành công, lỗi, giới hạn và cấu hình bảo mật. Nếu nhà cung cấp hỗ trợ DPoP nhưng chỉ ở token endpoint, chưa hỗ trợ tại resource server, hãy ghi `PARTIAL` thay vì `SUPPORTED` chung chung.

Mỗi ô quan trọng nên có các trường: trạng thái, phiên bản/spec, bằng chứng, môi trường đã thử, người xác nhận, ngày xác minh và ghi chú giới hạn. Một ma trận không có bằng chứng hoặc ngày cập nhật sẽ nhanh chóng trở thành tài liệu lỗi thời.

## 4. Ma trận tổng quan giao thức và profile

Bắt đầu bằng bảng tổng quan cho từng thành phần. Ví dụ dưới đây là mẫu để điền, không khẳng định một nhà cung cấp cụ thể hỗ trợ các tính năng này.

| Nhóm | Khả năng cần ghi | Client | AS/OP | Resource server/API |
|---|---|---|---|---|
| Giao thức | OAuth 2.0, OIDC Core, SAML 2.0, SCIM | Flow client sử dụng | Authorization/authentication protocol | Token/profile được chấp nhận |
| Authorization flow | Authorization Code, Client Credentials, Device Authorization | Khởi tạo grant nào | Grant nào được cấp | Không áp dụng trực tiếp hoặc kiểm tra kết quả token |
| Public client | PKCE `S256`, redirect URI | Có tạo verifier/challenge | Có bắt buộc và xác minh | Không áp dụng trực tiếp |
| Client authentication | `none`, client secret, `private_key_jwt`, mTLS | Phương thức client có thể dùng | Phương thức AS chấp nhận | Xác thực token/peer nếu có |
| Token | JWT/opaque, access/ID/refresh | Có parse/xác minh đúng mục đích | Định dạng và claim phát hành | Cách xác minh và policy |
| Key management | JWKS, `kid`, thuật toán, rotation | Có tin issuer metadata | Công bố khóa và xoay khóa | Cache, refresh và allowlist |
| Token protection | DPoP, mTLS-bound token | Có giữ khóa/chứng thư | Có ràng buộc token | Có xác minh sender proof |
| Request protection | PAR, JAR, `request_uri` | Có gửi request đã push/ký | Có xác minh và giới hạn URI | Không áp dụng trực tiếp |
| Token lifecycle | Refresh rotation, revocation, introspection | Có cập nhật token an toàn | Có rotation/revoke/introspect | Có nhận biết thu hồi |
| Identity | ID token, UserInfo, claim mapping | Có xác minh OIDC | Có phát hành claim | Chỉ dùng claim cần cho API policy |
| Session | SSO, logout, timeout | Có kết thúc phiên | Có quản lý OP session | Có session/token state nếu cần |

Ma trận tổng quan chỉ là lớp đầu. Sau đó cần bảng chi tiết theo từng luồng và từng cặp tích hợp, vì một tính năng có thể hỗ trợ ở một endpoint nhưng không hỗ trợ ở endpoint khác.

## 5. Ma trận authorization flow và client type

Không phải grant nào cũng phù hợp với mọi loại client. Ghi rõ loại client, flow và cách xác thực client trước khi triển khai.

| Loại client/tình huống | Flow thường cân nhắc | Khả năng cần kiểm tra | Cảnh báo |
|---|---|---|---|
| SPA chạy trong browser | Authorization Code + PKCE | Public client, PKCE `S256`, redirect URI, CORS, refresh policy | Không nhúng client secret; token trong browser chịu rủi ro XSS |
| Mobile/native app | Authorization Code + PKCE qua external user-agent | Claimed HTTPS/custom scheme, browser handoff, PKCE, secure storage | Không dùng embedded webview để thu credential; không có secret nhúng |
| Web app có BFF | Authorization Code, confidential client | Client authentication, server-side session/token store, CSRF | BFF phải kiểm tra quyền và bảo vệ proxy |
| Backend service | Client Credentials | Client authentication, audience/resource, scope, key rotation | Chỉ dùng cho quyền của workload, không giả danh người dùng |
| Thiết bị nhập liệu hạn chế | Device Authorization Grant | User code, verification URI, polling interval, expiry, `slow_down` | Chống brute force và phishing; không poll quá mức |
| Ứng dụng cần đăng nhập người dùng | Authorization Code + OIDC | `openid`, state, nonce, ID token validation | OAuth authorization không tự chứng minh danh tính |
| Hệ thống legacy chỉ có SAML | Identity broker/federation | SAML assertion, mapping subject, session/logout | Không tự chuyển SAML assertion thành access token nếu không có trust contract |

Resource Owner Password Credentials Grant không nên được dùng cho triển khai mới; RFC 9700 khuyến nghị không sử dụng grant này. Implicit Grant cũng không nên là lựa chọn cho ứng dụng mới; Authorization Code với PKCE là hướng chuẩn cho public client.

## 6. Ma trận PKCE, redirect URI và client authentication

Các kiểm soát này cần được xác minh riêng. Một client có thể dùng PKCE nhưng vẫn cấu hình redirect URI quá rộng; confidential client có thể xác thực bằng private key nhưng vẫn không kiểm tra state.

| Kiểm soát | Client cần làm | AS cần làm | Bằng chứng cần thu thập |
|---|---|---|---|
| PKCE | Sinh verifier mới, challenge `S256` | Bắt buộc/kiểm tra verifier khớp challenge | Test code không có verifier, verifier sai và flow hợp lệ |
| Redirect URI | Dùng URI đã đăng ký chính xác | So khớp theo quy tắc đăng ký, không redirect tùy ý | Test URI khác host/path, wildcard và open redirect |
| `state` | Tạo ngẫu nhiên, gắn transaction, kiểm tra callback | Giữ state trong authorization response theo flow | Test state thiếu/sai và callback replay |
| `nonce` | Gửi nonce mới cho OIDC và xác minh ID token | Đưa nonce đúng vào ID token | Test nonce sai/thiếu và token replay |
| Client authentication | Dùng phương thức đăng ký | Xác minh client tại token/PAR endpoint | Test credential sai, key rotation và method mismatch |
| Public client | Không gửi secret | Không yêu cầu secret không thể giữ kín | Test app không chứa client secret |
| Confidential client | Giữ credential server-side | Chỉ chấp nhận method đã đăng ký | Kiểm tra secret/private key không lộ trong browser/log |

Nếu AS cho phép bỏ PKCE với public client, ghi rõ là blocker hoặc rủi ro cần xử lý. Không hạ xuống `plain` chỉ vì SDK cũ không hỗ trợ `S256` mà không có quyết định security được phê duyệt.

## 7. Ma trận token và claim

Token format là một điểm tương thích lớn. Một API có thể chỉ hiểu JWT, trong khi AS phát hành opaque token; một client có thể cố đọc claim từ access token dù token không phải định dạng dành cho client.

| Thuộc tính | Access token JWT | Opaque access token | ID token |
|---|---|---|---|
| Mục đích | Gọi API | Gọi API | Xác minh đăng nhập OIDC |
| Bên nhận | Resource server/audience | Resource server | OIDC client/audience client ID |
| Cách xác minh | Chữ ký, issuer, audience, thời hạn, profile | Introspection hoặc cơ chế AS công bố | Chữ ký và quy tắc OIDC Core |
| Claim cần quan tâm | `iss`, `aud`, `exp`, scope, client/subject theo profile | `active`, audience, scope, expiry và metadata được trả | `iss`, `sub`, `aud`, `exp`, `iat`, `nonce`, `azp` khi áp dụng |
| Client có nên parse? | Không giả định; phụ thuộc profile và mục đích | Không | Có, nhưng phải xác minh trước khi tin |
| Dùng làm bearer credential cho API? | Có nếu đúng token/profile/audience | Có theo cơ chế opaque token | Không |

Ma trận cần ghi rõ access token có claim nào, claim nào bắt buộc, kiểu dữ liệu, namespace claim tùy chỉnh, semantics của `sub`, `client_id`, `scope`, `aud`, `act` hoặc `cnf`. Không chỉ ghi “JWT support”.

### Ma trận audience và resource

| API | Resource identifier | Audience mong đợi | Scope tối thiểu | Có chấp nhận multi-audience? |
|---|---|---|---|---|
| API hồ sơ | `https://api.example.org/profile` | Cùng định danh resource | `profile.read` | Không, trừ khi có quyết định |
| API đơn hàng | `https://api.example.org/orders` | Cùng định danh resource | `orders.read` | Không, trừ khi có quyết định |
| API thanh toán | `https://api.example.org/payments` | Cùng định danh resource | `payments.read`/`payments.write` | Thường nên tách riêng |

Định danh trong bảng là ví dụ. Cần dùng resource identifier thực tế đã đăng ký với AS. API phải từ chối token có audience không dành cho nó; cùng issuer hoặc cùng chữ ký không làm token trở thành hợp lệ cho mọi API.

## 8. Ma trận ký token, JWKS và thuật toán

Đối với JWT, cần kiểm tra cả thuật toán, key type, nguồn JWKS và quy trình xoay khóa.

| Hạng mục | Câu hỏi cần xác minh | Test tối thiểu |
|---|---|---|
| Thuật toán ký | AS ký access/ID token bằng thuật toán nào? | Thuật toán đúng được chấp nhận; thuật toán ngoài allowlist bị từ chối |
| Key type | RSA, EC hay OKP? | Key type không khớp bị từ chối |
| `kid` | Có duy nhất trong phạm vi issuer không? | Unknown `kid` kích hoạt refresh có kiểm soát |
| JWKS URI | Lấy từ discovery/config tin cậy nào? | Không tải `jku`/`x5u` tùy ý từ token |
| Rotation | Có overlap key cũ/mới bao lâu? | Token ký bằng key mới được xác minh sau refresh |
| Cache | TTL, refresh rate, outage policy? | JWKS outage không làm tắt xác minh chữ ký |
| Issuer | `iss` được xác minh chính xác ra sao? | Token từ issuer khác bị từ chối |
| Token type | Có `typ=at+jwt` hoặc type profile không? | ID token không được chấp nhận như access token |
| Clock skew | Mức lệch thời gian cho phép? | Test `exp`, `nbf`, `iat` ở biên |

Verifier nên dùng allowlist thuật toán theo issuer và token purpose. Không để `alg` trong header tự quyết định thuật toán hoặc loại khóa; không thử fallback giữa HMAC và RSA/ECDSA. JWKS cache phải phân vùng theo issuer, không chỉ theo `kid`.

## 9. Ma trận bảo vệ token: PAR, JAR, DPoP và mTLS

Các tính năng nâng cao không phải lúc nào cũng được hỗ trợ đồng đều. Ghi rõ endpoint, loại client và loại token được bảo vệ.

| Cơ chế | Mục tiêu | Client | AS/OP | Resource server |
|---|---|---|---|---|
| PAR (RFC 9126) | Đẩy authorization request qua back-channel, nhận request URI ngắn hạn | Gửi request đã xác thực, dùng handle đúng hạn | Kiểm tra và lưu request, bind với client | Không áp dụng trực tiếp |
| JAR (RFC 9101) | Bảo vệ authorization request bằng JWT Request Object | Tạo/ký Request Object theo profile | Xác minh chữ ký, issuer, audience, expiry và policy | Không áp dụng trực tiếp |
| DPoP (RFC 9449) | Ràng buộc token với public key và proof theo request | Giữ private key, tạo proof mới | Có thể bind authorization/token với key | Xác minh proof, `ath`, `htm`, `htu`, nonce và `cnf.jkt` |
| mTLS (RFC 8705) | Xác thực client và ràng buộc token với certificate | Có certificate/private key phù hợp | Xác minh certificate và phát token bound | Xác minh certificate binding theo profile |
| PKCE (RFC 7636) | Chống authorization code interception | Tạo verifier/challenge | Xác minh verifier khi đổi code | Không áp dụng trực tiếp |

Một cột `SUPPORTED` chung cho DPoP là không đủ. Cần biết AS hỗ trợ DPoP ở authorization/token endpoint nào, có phát `token_type=DPoP`, có gắn `cnf.jkt`, resource server nào xác minh proof, nonce và replay detection có hoạt động không. Tương tự, mTLS có thể được hỗ trợ để xác thực client nhưng không đồng nghĩa access token đã được certificate-bound.

## 10. Ma trận vòng đời token và phiên

Khả năng cấp token chỉ là một phần của tích hợp. Cần xác minh refresh, rotation, revocation, introspection, logout và hành vi khi tài khoản/consent thay đổi.

| Khả năng | Câu hỏi cần xác minh | Tác động nếu thiếu |
|---|---|---|
| Access token lifetime | Lifetime theo client/resource/scope có cấu hình được không? | Khó cân bằng bảo mật và trải nghiệm |
| Refresh token | Client loại nào được cấp? Có giới hạn absolute/idle không? | Phiên có thể kéo dài hoặc buộc đăng nhập thường xuyên |
| Rotation | Mỗi lần refresh có cấp successor và tiêu thụ token cũ không? | Token bị sao chép khó phát hiện |
| Reuse detection | Dùng lại predecessor có phát hiện và thu hồi family không? | Attacker có thể tiếp tục refresh |
| Revocation (RFC 7009) | Endpoint nhận loại token nào và phạm vi thu hồi ra sao? | Logout/compromise không chặn được cấp token mới |
| Introspection (RFC 7662) | API có kiểm tra `active` và audience không? | Opaque token khó xác minh hoặc thu hồi nhanh |
| Logout | RP-initiated/front-channel/back-channel có hỗ trợ? | Phiên OP/RP có thể không đồng bộ |
| Consent revocation | Khi người dùng thu hồi consent, token/family nào bị ảnh hưởng? | Quyền cũ có thể tiếp tục tồn tại |
| Session timeout | Idle và absolute timeout có tách biệt? | Phiên có thể tồn tại quá lâu |
| Account disable | Token/session đang hoạt động bị xử lý thế nào? | Tài khoản bị khóa vẫn có thể truy cập |

Đặc biệt, thu hồi refresh token không đảm bảo access token JWT đã phát hành mất hiệu lực ngay. Nếu API chỉ xác minh chữ ký và `exp`, token có thể tiếp tục dùng đến khi hết hạn. Ma trận phải ghi rõ độ trễ thu hồi thực tế, cache introspection và biện pháp giảm thiểu.

## 11. Ma trận OIDC: Discovery, ID token và UserInfo

Nếu tích hợp OIDC, cần kiểm tra discovery metadata và semantics claim, không chỉ endpoint `/authorize` và `/token`.

| Hạng mục | Cần xác minh |
|---|---|
| Discovery | `issuer`, `authorization_endpoint`, `token_endpoint`, `jwks_uri`, `userinfo_endpoint`, `end_session_endpoint` nếu có |
| Supported response types | Authorization Code và response type thực sự được client dùng |
| Supported scopes | `openid`, `profile`, `email` và scope tùy chỉnh |
| ID token signing alg | Thuật toán ký và allowlist phía client |
| Claims | `sub`, `iss`, `aud`, `exp`, `iat`, `nonce`, `auth_time`, `acr`, `amr`, `azp` khi áp dụng |
| UserInfo | Bearer access token, subject consistency giữa UserInfo và ID token |
| `prompt`/`max_age` | Hành vi login, consent, reauthentication |
| Logout | Endpoint, post-logout redirect URI, state và session semantics |
| Pairwise subject | `sub` có ổn định trong sector/client hay thay đổi theo client không? |
| Claim release | Claim nào luôn có, claim nào chỉ có sau consent hoặc theo scope? |

Không giả định `email` luôn tồn tại, duy nhất hoặc đã được xác minh. Không dùng email làm khóa liên kết tài khoản nếu hệ thống cần subject ổn định và có quy tắc account linking an toàn. `sub` là định danh theo issuer; mapping giữa các issuer cần được quản trị rõ.

## 12. Ma trận claim mapping và hệ thống legacy

Khi kết nối directory, SAML IdP hoặc ứng dụng cũ, cần lập bảng mapping giữa danh tính nguồn và claim/token đích.

| Thuộc tính nguồn | Claim/thuộc tính đích | Quy tắc mapping | Rủi ro cần xử lý |
|---|---|---|---|
| Directory object ID | `sub` hoặc external ID | Dùng định danh ổn định, không tái sử dụng | ID bị thay đổi hoặc trùng |
| Email | `email` | Chuẩn hóa; xác định `email_verified` từ nguồn đáng tin | Email đổi hoặc chưa xác minh |
| Group | Role/entitlement claim | Ánh xạ theo allowlist và policy | Group legacy có quyền quá rộng |
| Department/organization | Tenant/org claim | Xác minh nguồn và membership | Tenant spoofing/cross-tenant access |
| SAML NameID | External subject mapping | Xác định format, issuer và persistent/transient semantics | NameID transient không phù hợp làm ID lâu dài |
| Legacy role | API permission/scope | Chuyển đổi qua policy được phê duyệt | Đồng nhất role UI với quyền API |

Không ánh xạ trực tiếp mọi group directory thành scope OAuth. Scope là quyền được AS cấp cho client/resource theo policy; group là dữ liệu thành viên hoặc thuộc tính danh tính. Cần một lớp authorization policy để chuyển membership thành quyền API một cách có kiểm soát.

### Account linking

Nếu một người có tài khoản ở nhiều IdP, không tự động liên kết chỉ vì email giống nhau. Cần xác minh issuer, subject, email verification, quy trình chứng minh quyền sở hữu cả hai tài khoản và audit. Nếu không, attacker có thể chiếm tài khoản bằng email trùng hoặc dữ liệu directory cũ.

## 13. Ma trận consent và claim release

Consent không chỉ là một màn hình. Cần biết AS ghi nhận quyền nào, theo client/resource nào, có thể thu hồi ra sao và thay đổi scope ảnh hưởng token cũ thế nào.

| Câu hỏi | Nội dung cần ghi |
|---|---|
| Consent bắt buộc? | Theo client, scope, resource, user hoặc organization policy |
| Consent granularity | Theo scope, nhóm scope, resource hoặc purpose |
| Remember consent | Thời hạn ghi nhớ và điều kiện yêu cầu lại |
| Admin consent | Ai có thể cấp quyền organization-wide? |
| Claim release | Claim nào được trả theo scope/consent? |
| Revocation | User/admin thu hồi ở đâu và tác động đến family/session nào? |
| Scope change | Tăng/giảm scope có yêu cầu consent hoặc authorization mới không? |
| Audit | Có ghi ai cấp/thu hồi, client, scope, resource và thời điểm không? |

Nếu một hệ thống legacy không hỗ trợ consent granular, ghi rõ giới hạn và xem xét broker/policy layer. Không giả định việc người dùng đăng nhập đồng nghĩa đã đồng ý mọi quyền API.

## 14. Ma trận endpoint và giao thức vận hành

Đối với mỗi endpoint, ghi URL môi trường, phương thức HTTP, authentication, TLS, request/response schema, timeout, rate limit và error semantics.

| Endpoint | Phương thức | Cần ghi trong ma trận |
|---|---|---|
| Authorization | Browser redirect/GET theo profile | Response type, scopes, resource, state, nonce, PKCE/PAR/JAR |
| Token | POST back-channel | Grant types, client authentication, PKCE, DPoP/mTLS, error response |
| PAR | POST | Client authentication, request fields, `request_uri`, `expires_in`, rate limit |
| JWKS | GET | Cache headers, key format, `kid`, rotation, outage behavior |
| UserInfo | GET/POST theo OIDC | Bearer access token, claims, subject consistency, error |
| Introspection | POST | Client authentication, token type hint, `active`, cache policy |
| Revocation | POST | Token types, client authentication, idempotency semantics |
| Discovery | GET | Issuer metadata, supported algorithms, endpoint changes |
| Logout | Theo profile triển khai | RP-initiated/front/back-channel, redirect, state, session behavior |

Endpoint tồn tại không đồng nghĩa endpoint được bật cho client hoặc hoạt động theo chuẩn. Kiểm tra metadata discovery, client registration và test trên môi trường thực tế.

## 15. Ma trận lỗi, retry và giới hạn vận hành

Khả năng tương thích còn phụ thuộc cách hai bên xử lý lỗi và giới hạn. Ghi lại cả mã lỗi chuẩn và lỗi riêng của provider.

| Tình huống | Hành vi cần xác minh | Điều client/API nên làm |
|---|---|---|
| `invalid_request` | Tham số thiếu/sai hoặc request không hợp lệ | Sửa request; không retry y nguyên |
| `invalid_client` | Client authentication thất bại | Kiểm tra registration/credential; không retry liên tục |
| `invalid_grant` | Code/refresh token không hợp lệ, hết hạn hoặc đã dùng | Dừng retry credential cũ; authorization mới khi cần |
| `invalid_scope` | Scope không được phép | Yêu cầu scope phù hợp theo policy |
| `unauthorized_client` | Client không được dùng grant/response type | Thay đổi registration theo phê duyệt |
| `unsupported_grant_type` | AS không hỗ trợ grant | Chọn flow được hỗ trợ; không giả lập flow khác |
| `use_dpop_nonce` | Server yêu cầu DPoP nonce | Tạo proof mới với nonce, giới hạn retry |
| `slow_down` | Device flow polling quá nhanh | Tăng interval theo quy tắc giao thức |
| `temporarily_unavailable` | Dịch vụ tạm thời không sẵn sàng | Backoff có jitter và giới hạn deadline |
| JWKS `kid` unknown | Khóa chưa có trong cache | Refresh JWKS có kiểm soát rồi từ chối nếu vẫn không có |

Ghi thêm timeout kết nối, timeout đọc, rate limit, kích thước request, số redirect, clock skew, thời gian cache và giới hạn đồng thời. Không dùng retry vô hạn cho lỗi xác thực hoặc replay; không tắt kiểm tra security để khắc phục outage.

## 16. Đánh giá hệ thống legacy

Hệ thống legacy có thể không hỗ trợ OAuth/OIDC hiện đại. Ma trận giúp phân loại phần nào có thể tích hợp trực tiếp, phần nào cần adapter/broker và phần nào là blocker.

| Cơ chế legacy | Có thể làm gì? | Giới hạn/rủi ro cần ghi |
|---|---|---|
| SAML 2.0 | Dùng identity broker để liên kết authentication/federation | Assertion audience, recipient, expiry, replay, NameID và logout semantics |
| LDAP/directory bind | Dùng làm nguồn danh tính qua IdP/broker | Không biến LDAP bind thành API access token; bảo vệ mật khẩu và kênh LDAP |
| Session cookie riêng | BFF hoặc gateway có thể duy trì session theo hợp đồng | CSRF, session fixation, cookie scope, logout và session revocation |
| API key | Có thể giữ cho tích hợp cũ trong phạm vi hạn chế | Khó biểu diễn user delegation, rotation, audience và scope granular |
| Basic authentication | Có thể cần adapter tạm thời nếu chưa thay được | Credential dài hạn, replay qua TLS termination và quản lý secret |
| Header identity nội bộ | Chỉ dùng qua trust boundary được xác thực và bảo vệ toàn vẹn | Header spoofing, proxy trust và confused deputy |
| Proprietary token | Cần adapter xác minh theo đặc tả được quản trị | Khóa, thuật toán, expiry, audience, replay và revocation không chuẩn hóa |

Không chuyển đổi credential legacy sang OAuth token chỉ bằng cách sao chép username/role vào JWT. Adapter phải xác minh credential nguồn, ánh xạ subject và quyền theo policy, phát hành token đúng audience/lifetime và ghi audit. Nếu không thể chứng minh nguồn hoặc quyền, không cấp token.

### Kế hoạch chuyển đổi từng bước

1. Kiểm kê ứng dụng, user population, API, credential và session hiện có.
2. Xác định hệ thống nguồn danh tính và nguồn authorization thực sự.
3. Chọn broker/adapter hoặc thay đổi trực tiếp dựa trên khả năng chuẩn.
4. Thiết kế subject mapping, group/role mapping và account linking.
5. Đặt token audience, scope, lifetime và revocation semantics.
6. Chạy song song trong môi trường thử nghiệm với test negative.
7. Chuyển một nhóm client/API nhỏ, theo dõi lỗi và audit.
8. Thu hồi dần credential cũ, tắt đường legacy theo kế hoạch có rollback.

Không để chế độ tương thích tồn tại vô thời hạn. Mỗi ngoại lệ cần owner, lý do, phạm vi, biện pháp giảm thiểu và ngày xem xét lại.

## 17. Từ ma trận đến quyết định kiến trúc

Sau khi thu thập trạng thái, cần biến ma trận thành quyết định cụ thể. Mỗi yêu cầu bảo mật nên được phân loại:

- **Must-have:** không thể tích hợp nếu thiếu, ví dụ Authorization Code + PKCE `S256` cho public client.
- **Should-have:** cần có trừ khi có ngoại lệ được phê duyệt, ví dụ refresh token rotation hoặc sender constraint khi cấp refresh token cho public client.
- **Conditional:** chỉ áp dụng trong một kiến trúc, ví dụ mTLS cho workload có PKI.
- **Optional:** cải thiện vận hành hoặc trải nghiệm nhưng không phải điều kiện tích hợp.
- **Legacy exception:** tạm chấp nhận với owner, expiry và compensating control.

Ví dụ quyết định:

| Yêu cầu | Trạng thái hệ thống | Quyết định |
|---|---|---|
| Public client dùng PKCE S256 | AS chỉ hỗ trợ PKCE `plain` | Blocker; không hạ chuẩn để tiếp tục |
| API kiểm tra audience | API legacy chỉ kiểm tra chữ ký | Blocker hoặc đặt gateway/adapter có kiểm soát và kế hoạch sửa API |
| Opaque token introspection | AS có endpoint, API chưa tích hợp | `PARTIAL`; cần triển khai introspection hoặc đổi profile token |
| DPoP | AS hỗ trợ, API không xác minh proof | Không tuyên bố sender-constrained end-to-end; token vẫn chưa được bảo vệ tại resource server |
| Logout nhanh | AS revoke refresh token, API cache JWT dài | Ghi rõ access token còn hiệu lực đến `exp`; giảm lifetime hoặc bổ sung trạng thái |
| Legacy SAML | Broker hỗ trợ SAML nhưng claim mapping chưa kiểm chứng | `BLOCKED` cho production đến khi mapping và account linking được test |

Không đánh đổi một kiểm soát bắt buộc bằng một tính năng khác không cùng mục đích. Ví dụ CORS không thay audience validation; TLS không thay PKCE; client secret không thay authorization của người dùng; logout UI không thay token revocation.

## 18. Kiểm thử tương thích theo lớp

Một ma trận đáng tin cần test nhiều lớp, không chỉ test endpoint trả HTTP 200.

### Lớp 1: Discovery và registration

- Issuer metadata đúng và ổn định.
- Endpoint và JWKS URI trùng cấu hình tin cậy.
- Client registration có redirect URI, grant, scope và authentication method đúng.
- Key/algorithm allowlist phù hợp.

### Lớp 2: Flow end-to-end

- Authorization Code + PKCE thành công.
- Callback state mismatch bị từ chối.
- ID token nonce mismatch bị từ chối.
- Redirect URI không đăng ký bị từ chối.
- Code hết hạn/đã dùng không đổi được lần nữa.
- Client secret không được gửi từ browser public client.

### Lớp 3: Token và API

- JWT chữ ký sai, issuer sai, audience sai hoặc hết hạn bị từ chối.
- ID token không được API chấp nhận như access token.
- Scope thiếu dẫn đến từ chối phù hợp.
- Opaque token được introspect và kiểm tra audience/active.
- Multi-tenant/object-level authorization được kiểm thử.

### Lớp 4: Lifecycle và vận hành

- Refresh rotation và reuse detection.
- Revocation và độ trễ nhận biết ở API.
- Logout ở RP/OP theo profile.
- JWKS key rotation và unknown `kid`.
- Clock skew, outage, timeout, rate limit và retry.
- Audit log không chứa credential.

### Lớp 5: Negative/security tests

- Token substitution giữa hai API.
- Open redirect và SSRF qua request URI.
- Algorithm confusion và key source injection.
- DPoP proof replay/wrong key nếu hỗ trợ.
- CSRF/XSS cho browser/BFF.
- Device code brute force/polling abuse nếu hỗ trợ Device Authorization Grant.
- Header identity spoofing và confused deputy trong downstream.

## 19. Mẫu ma trận hỗ trợ để điền

Bảng sau có thể được sao chép vào hồ sơ tích hợp. Mỗi dòng nên có trạng thái, bằng chứng và owner.

| Nhóm | Tiêu chí | Trạng thái | Bằng chứng/phiên bản | Owner | Ghi chú/giới hạn |
|---|---|---|---|---|---|
| Discovery | OIDC discovery metadata | `UNKNOWN` | Chưa xác minh | Identity team |  |
| Flow | Authorization Code | `UNKNOWN` | Chưa xác minh | Client team |  |
| Flow | Client Credentials | `UNKNOWN` | Chưa xác minh | Platform team |  |
| Public client | PKCE `S256` bắt buộc | `UNKNOWN` | Chưa xác minh | Identity team |  |
| Client auth | `private_key_jwt`/mTLS/secret | `UNKNOWN` | Chưa xác minh | Identity team |  |
| Request | PAR/JAR | `UNKNOWN` | Chưa xác minh | Identity team |  |
| Token | JWT/opaque access token | `UNKNOWN` | Chưa xác minh | API team |  |
| Token | Audience/resource indicator | `UNKNOWN` | Chưa xác minh | API team |  |
| Key | JWKS/algorithm/key rotation | `UNKNOWN` | Chưa xác minh | Identity team |  |
| Lifecycle | Refresh rotation/reuse detection | `UNKNOWN` | Chưa xác minh | Identity team |  |
| Lifecycle | Revocation/introspection | `UNKNOWN` | Chưa xác minh | API team |  |
| Sender constraint | DPoP/mTLS-bound token | `UNKNOWN` | Chưa xác minh | Security team |  |
| Identity | ID token/claim mapping/UserInfo | `UNKNOWN` | Chưa xác minh | Identity team |  |
| Session | SSO/logout/timeout | `UNKNOWN` | Chưa xác minh | App team |  |
| Legacy | SAML/LDAP/session adapter | `UNKNOWN` | Chưa xác minh | Integration team |  |
| Operations | Rate limit/clock skew/outage behavior | `UNKNOWN` | Chưa xác minh | Platform team |  |

Không để `UNKNOWN` ở trạng thái production mà không có quyết định. Mỗi `UNKNOWN` cần được chuyển thành `SUPPORTED`, `PARTIAL`, `UNSUPPORTED`, `BLOCKED` hoặc `NOT_APPLICABLE` dựa trên bằng chứng.

## 20. Mẫu ghi bằng chứng cho từng khả năng

Đối với từng dòng quan trọng, ghi một hồ sơ nhỏ:

```text
Capability: Authorization Code + PKCE S256
Component: Authorization Server A
Version / environment: staging, build or product version
Status: SUPPORTED
Specification/profile: RFC 6749 + RFC 7636 + RFC 9700
Configuration: public client, exact redirect URI, S256 required
Positive evidence: valid code + verifier returns token
Negative evidence: missing/wrong verifier rejected
Operational limits: code lifetime, token endpoint rate limit
Owner: Identity Platform
Verified at: YYYY-MM-DD
Next review: YYYY-MM-DD
Exceptions: none
```

Không đưa secret, token thật hoặc dữ liệu cá nhân vào bằng chứng. Dùng token test, client test và dữ liệu giả lập. Lưu response đã redacted, request ID, phiên bản môi trường và kết quả test.

## 21. Phiên bản, thay đổi chuẩn và quản lý tương thích

Chuẩn và sản phẩm thay đổi theo thời gian. Một tích hợp có thể đang hoạt động nhưng bị ảnh hưởng khi AS đổi signing algorithm, JWKS URI, claim mapping, redirect policy hoặc thời hạn token. Ma trận phải được quản lý như một artifact sống.

Quy trình quản lý thay đổi:

1. Theo dõi phiên bản RFC/profile và release note của nhà cung cấp.
2. Ghi version/build của AS, client SDK, gateway và resource server.
3. Đăng ký thay đổi endpoint, thuật toán, claim, grant hoặc token lifetime.
4. Phân tích thành phần và luồng bị ảnh hưởng.
5. Chạy regression test positive/negative ở staging.
6. Cập nhật ma trận và bằng chứng trước production rollout.
7. Triển khai theo đợt, có telemetry và rollback.
8. Loại bỏ compatibility mode/legacy exception khi không còn cần.

Không chỉ ghi “OAuth 2.0 version”. OAuth 2.0 là framework được mở rộng bởi nhiều RFC; cần liệt kê profile và extension thực sự được dùng, ví dụ PKCE RFC 7636, PAR RFC 9126, JAR RFC 9101, DPoP RFC 9449, mTLS RFC 8705 hoặc Token Exchange RFC 8693.

## 22. Những lỗi thường gặp khi lập ma trận

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Ghi “OAuth 2.0 supported” mà không nêu grant | Client chọn flow không được AS hỗ trợ | Liệt kê grant theo client type và endpoint |
| Coi hỗ trợ OIDC đồng nghĩa hỗ trợ mọi claim | Ứng dụng phụ thuộc claim không được bảo đảm | Ghi claim, scope, optionality và semantics |
| Ghi DPoP supported khi chỉ AS hỗ trợ | API vẫn chấp nhận bearer token không proof | Kiểm tra end-to-end từ token issuance đến resource server |
| Coi có revocation endpoint là logout tức thời | JWT có thể còn hiệu lực đến expiry | Đo propagation/cache và ghi độ trễ thực tế |
| Không kiểm tra negative cases | Hệ thống chỉ hoạt động trong happy path | Test sai issuer/audience/scope/state/nonce/key/replay |
| Gộp client secret và public client | Lộ secret trong browser/mobile | Tách registration và phương thức xác thực |
| Không ghi version/bằng chứng | Ma trận không thể tái lập hoặc audit | Ghi version, môi trường, ngày và test artifact |
| Dùng `NOT_APPLICABLE` để che thiếu khả năng | Rủi ro bị bỏ qua | Yêu cầu lý do và người phê duyệt |
| Mapping group trực tiếp thành scope | Quyền directory có thể bị mở rộng ngoài ý muốn | Dùng authorization policy có kiểm soát |
| Không ghi semantics legacy session/logout | Phiên giữa hệ thống không đồng bộ | Kiểm tra timeout, revoke và federation behavior |
| Không có owner cho blocker | Tích hợp bị treo hoặc ngoại lệ tồn tại vô thời hạn | Gán owner, deadline và quyết định xử lý |

## 23. Checklist trước khi bắt đầu tích hợp

- Vai trò OAuth/OIDC của từng thành phần đã được xác định chưa?
- Có sơ đồ luồng và trust boundary cho browser, mobile, BFF, AS/OP và API không?
- Client type và grant type đã được chọn theo đúng use case chưa?
- Authorization Code + PKCE `S256` có được hỗ trợ và kiểm chứng cho public client không?
- Redirect URI, state, nonce và client authentication có ma trận riêng không?
- Token format, token type, issuer, audience, scope và claim semantics đã rõ chưa?
- JWKS, thuật toán, key type, cache và rotation đã được kiểm tra chưa?
- PAR/JAR, DPoP/mTLS, introspection và revocation đã được xác minh end-to-end nếu là yêu cầu không?
- Refresh rotation, reuse detection, logout, consent revoke và account disable có hành vi rõ không?
- Claim mapping, subject stability, account linking và tenant mapping đã được phê duyệt chưa?
- Legacy SAML/LDAP/session/API key có adapter và giới hạn được tài liệu hóa chưa?
- Error code, retry, timeout, rate limit, clock skew và outage behavior đã rõ chưa?
- Có positive, negative, lifecycle và security test evidence không?
- Mọi `UNKNOWN`, `PARTIAL`, `UNSUPPORTED` hoặc `BLOCKED` đều có owner và quyết định không?
- Có kế hoạch versioning, regression, rollout và rollback không?
- Ngoại lệ legacy có phạm vi, compensating control, owner và ngày hết hạn không?

## 24. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 – RFC 6749:** framework ủy quyền, client, grant và token endpoint.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị bảo mật OAuth hiện hành.
- **OpenID Connect Core 1.0:** xác thực, ID token, UserInfo và claim.
- **Proof Key for Code Exchange (PKCE) – RFC 7636:** bảo vệ authorization code cho public client.
- **JWT Profile for OAuth 2.0 Access Tokens – RFC 9068:** profile access token JWT.
- **OAuth 2.0 Token Introspection – RFC 7662:** kiểm tra trạng thái opaque token.
- **OAuth 2.0 Token Revocation – RFC 7009:** thu hồi token.
- **Pushed Authorization Requests (PAR) – RFC 9126:** đẩy authorization request qua back-channel.
- **JWT-Secured Authorization Request (JAR) – RFC 9101:** bảo vệ authorization request bằng JWT.
- **OAuth 2.0 Demonstrating Proof of Possession (DPoP) – RFC 9449:** ràng buộc token với khóa client.
- **OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens – RFC 8705:** xác thực client và token gắn chứng thư.
- **OAuth 2.0 Token Exchange – RFC 8693:** delegation và token dành cho downstream.
- **OAuth 2.0 Resource Indicators – RFC 8707:** chỉ rõ resource server nhận token.
- **OAuth 2.0 for Native Apps – RFC 8252:** hướng dẫn OAuth cho ứng dụng native.

Ma trận hỗ trợ tốt biến tuyên bố “có OAuth/OIDC” thành một hợp đồng tích hợp có thể kiểm chứng. Hãy ghi rõ vai trò, flow, client type, token, claim, key, endpoint, lifecycle, legacy mapping và giới hạn vận hành; mỗi khả năng quan trọng cần có bằng chứng positive/negative, phiên bản, owner và ngày xác minh. Chỉ bắt đầu tích hợp production khi các yêu cầu bắt buộc đã được xác nhận hoặc ngoại lệ đã có quyết định, biện pháp giảm thiểu và thời hạn rõ ràng.
