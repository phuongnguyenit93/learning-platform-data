# Credential flow

Credential flow là toàn bộ đường đi của thông tin xác thực và bằng chứng danh tính qua các thành phần của hệ thống: từ lúc credential được tạo hoặc cấp phát, lưu giữ, truyền đi, xác minh, đổi lấy token, sử dụng để truy cập resource, gia hạn, thu hồi cho đến khi hết vòng đời. Credential có thể là password, API key, access token, refresh token, client secret, certificate, private key, SSH key, session cookie hoặc credential ngắn hạn do cloud identity provider cấp.

Trong data flow và trust, credential flow là một luồng dữ liệu đặc biệt nhạy cảm. Nó đi qua nhiều ranh giới tin cậy: người dùng, browser, mobile app, identity provider (IdP), authorization server, secret manager, API gateway, workload, service mesh và resource đích. Nếu credential bị lộ, bị dùng sai audience, được cấp quyền quá rộng hoặc không thể thu hồi kịp thời, attacker có thể mạo danh principal và di chuyển qua các hệ thống liên quan.

Mục tiêu là lập bản đồ credential theo nguồn phát hành, chủ thể sử dụng, điểm truyền, nơi lưu, nơi xác minh, phạm vi quyền, thời hạn và đường thu hồi. Mỗi luồng phải có owner, trust boundary, mục đích, điều kiện xác thực, policy authorization, telemetry và quy trình ứng phó. Không chỉ bảo vệ nơi lưu credential; cần bảo vệ cả các bước tạo, cấp, trao đổi, sử dụng, cache và revoke.

## 1. Credential flow là gì?

Credential flow mô tả credential hoặc token di chuyển giữa các actor và hệ thống trong một hoạt động xác thực hoặc truy cập. Nó bao gồm cả giá trị bí mật lẫn metadata và bằng chứng được dùng để xác minh danh tính.

Một flow thường trả lời:

- **Issuer:** ai hoặc hệ thống nào tạo/cấp credential?
- **Subject:** credential đại diện cho user, workload, service hay client nào?
- **Holder:** thành phần nào đang lưu hoặc sử dụng credential?
- **Verifier:** thành phần nào xác minh chữ ký, secret, certificate hoặc token?
- **Audience/resource:** credential được phép trình cho dịch vụ nào?
- **Purpose/scope:** nó cho phép hành động gì?
- **Path:** credential đi qua những network, process, queue, proxy hoặc storage nào?
- **Lifetime:** thời hạn, refresh và expiry ra sao?
- **Revocation:** ai có thể thu hồi và các consumer nhận biết thay đổi khi nào?

Ví dụ, người dùng đăng nhập bằng authorization code flow: browser chuyển hướng đến IdP, người dùng xác thực, IdP trả authorization code về redirect URI, client đổi code lấy token, rồi gửi access token tới API. Mỗi bước có trust boundary và yêu cầu bảo vệ khác nhau.

## 2. Credential, token, assertion và session khác nhau

Các thuật ngữ có liên quan nhưng không đồng nghĩa:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Credential | Bằng chứng dùng để xác thực hoặc chứng minh quyền sở hữu | Password, API key, private key |
| Access token | Token cho phép truy cập resource theo scope/audience | OAuth access token |
| Refresh token | Credential dùng để lấy access token mới | OAuth refresh token |
| ID token | Assertion về authentication event và user identity cho client | OpenID Connect ID token |
| Assertion | Tuyên bố được issuer ký hoặc bảo vệ | SAML assertion |
| Session | Trạng thái đăng nhập/ủy quyền duy trì giữa các request | Server session và cookie |
| Proof of possession | Bằng chứng client sở hữu key gắn với token/request | mTLS hoặc DPoP proof |
| Workload identity | Danh tính được cấp cho process/service | Managed identity, service account |

Một ID token không mặc nhiên là access token cho API. Refresh token không nên được gửi tới resource server. Session cookie có thể là bearer credential dù không được gọi là token. Phải xác định semantics của từng loại theo protocol và implementation.

## 3. Thành phần trong credential flow

Một hệ thống có thể có các actor sau:

| Actor | Trách nhiệm | Câu hỏi bảo mật |
|---|---|---|
| User/client | Khởi tạo đăng nhập hoặc request | Credential được thu thập và lưu thế nào? |
| Browser/mobile app | Giữ session hoặc token | Có bị lộ qua storage, log hay redirect không? |
| IdP | Xác thực user và phát assertion | MFA, recovery và account lifecycle ra sao? |
| Authorization server | Cấp và đổi token | Client, redirect, scope và audience được kiểm soát thế nào? |
| Secret manager | Lưu và cung cấp secret | Identity nào được đọc secret nào? |
| API gateway | Nhận và chuyển request | Token được validate và truyền tiếp ra sao? |
| Resource server | Xác minh token và thực thi quyền | Issuer, audience, scope và policy có đúng không? |
| Workload/service | Dùng identity để gọi dịch vụ khác | Credential có riêng, ngắn hạn và có thể revoke không? |
| Audit/monitoring | Ghi nhận hoạt động | Có thể liên kết issuer, subject, client và resource không? |

Trong thực tế một thành phần có thể đảm nhiệm nhiều vai trò, nhưng sơ đồ vẫn cần thể hiện ranh giới trách nhiệm. Không giả định API gateway đã xác minh mọi thứ nếu backend còn có thể được gọi trực tiếp.

## 4. Mô hình dữ liệu và luồng tổng quát

Credential flow có thể được biểu diễn theo chuỗi: enrollment hoặc workload bootstrap, issuance, storage, presentation, verification, authorization, renewal và revocation.

```mermaid
flowchart TD
    S[Subject / workload] --> E[Enrollment or bootstrap]
    E --> I[Identity provider / issuer]
    I --> C[Credential or token issuance]
    C --> H[Protected holder storage]
    H --> P[Credential presentation]
    P --> V[Verifier / resource server]
    V --> A[Authorization policy]
    A --> R[Protected resource]
    I --> X[Refresh / renewal]
    X --> H
    I --> Q[Revocation / expiry]
    Q --> V
    V --> L[Audit and monitoring]
```

Luồng không phải lúc nào cũng tuyến tính. Token có thể được exchange sang token khác; service có thể delegated call; credential có thể được lấy động từ vault; session có thể được revoke qua back-channel. Ghi nhận các nhánh, cache và đường fallback vì chúng thường tạo ra đường tấn công bị bỏ sót.

## 5. Trust boundary và data flow mapping

Mỗi khi credential đi qua một boundary, cần xác định ai kiểm soát thành phần gửi/nhận, kênh truyền có được bảo vệ không và credential có thay đổi semantics không.

Các boundary thường gặp:

- User device tới browser/mobile app.
- Client tới IdP hoặc authorization server.
- Authorization server tới token endpoint.
- Application tới secret manager.
- API gateway tới resource server.
- Service trong cùng cluster hoặc khác trust domain.
- Cloud workload tới metadata/identity endpoint.
- CI runner tới package registry hoặc cloud API.
- On-premises identity tới cloud federation.
- Production tới observability, backup và support tooling.

Vẽ cả data flow và control flow. Ví dụ, approval system có thể không nhận token nhưng quyết định ai được cấp role; đó là control flow ảnh hưởng credential flow. Ghi điểm credential được tạo, biến đổi, lưu, log, cache và xóa.

## 6. Phân loại credential theo đặc tính

Credential cần được phân loại theo khả năng sử dụng lại, phạm vi quyền và cách xác minh:

- **Shared secret:** password, client secret, API key; người giữ secret có thể trình nó để chứng minh danh tính.
- **Asymmetric key pair:** private key giữ bí mật, public key được dùng để xác minh chữ ký hoặc mã hóa.
- **Bearer token:** bất kỳ ai nắm token có thể dùng trong giới hạn của token.
- **Bound token:** token được ràng buộc với client key, certificate hoặc proof of possession.
- **Federated credential:** token/assertion ngắn hạn được phát hành dựa trên trust giữa các hệ thống.
- **Derived/session credential:** cookie hoặc session identifier được cấp sau authentication.
- **Dynamic credential:** credential được tạo theo yêu cầu và có lease/TTL.

Đặc tính quyết định cách bảo vệ. Bearer token cần ngăn sao chép và replay; private key cần bảo vệ thao tác ký và quyền export; shared secret cần phân phối an toàn, rotation và tránh reuse; session cookie cần cookie flags, CSRF defense và session invalidation.

## 7. Credential enrollment và identity proofing

Trước khi cấp credential, hệ thống cần xác định ai hoặc workload nào đang đăng ký và liệu requester có quyền nhận danh tính đó hay không.

Rà soát:

- User identity được xác minh qua quy trình nào?
- Ai phê duyệt service account hoặc workload identity?
- Domain/repository/cluster ownership được chứng minh ra sao?
- Có chống đăng ký trùng, account takeover và email/phone recycling không?
- Recovery factor có yếu hơn quy trình đăng nhập chính không?
- Credential ban đầu được chuyển tới subject qua kênh nào?
- Có log người tạo, người phê duyệt và thời điểm enrollment không?

Không gửi credential bootstrap qua kênh không xác minh người nhận. Đối với workload, ưu tiên identity federation hoặc managed identity thay cho cấp một API key dài hạn ngay từ đầu.

## 8. Credential issuance và issuer trust

Issuer tạo credential hoặc token dựa trên authentication, client registration, policy và yêu cầu. Issuer là một trust anchor quan trọng: nếu issuer bị compromise hoặc policy cấp phát quá rộng, nhiều resource server có thể chấp nhận credential không mong muốn.

Kiểm soát:

- Xác định issuer URL/identity và cấu hình trust được phê duyệt.
- Bảo vệ signing key và client registration.
- Giới hạn client, grant type, redirect URI và subject.
- Kiểm soát scope, audience, lifetime và claims.
- Tách issuer hoặc signing key theo trust domain khi cần.
- Audit token issuance, key rotation và policy change.
- Có quy trình thu hồi hoặc ngừng tin issuer.

Resource server phải validate issuer chính xác. Không chấp nhận token chỉ vì chữ ký hợp lệ nếu token đến từ issuer không được tin cậy.

## 9. Password và password-based authentication

Password là shared secret do user biết và trình cho verifier. Server không nên lưu password plaintext hoặc mã hóa có thể giải ngược. Password cần được lưu bằng password hashing chuyên dụng với salt riêng và tham số chi phí phù hợp, ví dụ Argon2id, scrypt hoặc bcrypt theo yêu cầu nền tảng.

Kiểm soát:

- Chặn password phổ biến/bị lộ bằng cơ chế kiểm tra phù hợp.
- Hỗ trợ password manager và passphrase dài.
- Rate limit và phát hiện credential stuffing.
- MFA hoặc phishing-resistant authentication cho tài khoản nhạy cảm.
- Không log password hoặc gửi qua email/chat.
- Có quy trình reset/recovery chống account takeover.
- Không ép đổi password định kỳ nếu không có dấu hiệu compromise hoặc yêu cầu policy có căn cứ.
- Revoke session sau reset hoặc nghi ngờ compromise theo policy.

Password hashing bảo vệ database dump nhưng không ngăn phishing, keylogging hoặc session theft. Credential flow cần bao gồm cả cách password được nhập, gửi qua TLS và xác minh tại server.

## 10. API key và client secret

API key và client secret thường là bearer/shared secret. Chúng có thể xác định client hoặc ứng dụng, nhưng không phải lúc nào cũng đại diện cho user cuối hay chứng minh mức độ tin cậy của request.

Thiết kế:

- Tạo key riêng theo client, environment và purpose.
- Cấp scope/resource tối thiểu.
- Đặt expiry, rotation và owner.
- Lưu trong secret manager hoặc secure keystore.
- Không đặt key trong source code, mobile bundle, URL query hoặc public config.
- Không gửi key qua log, analytics hoặc support ticket.
- Có thể revoke từng key mà không ảnh hưởng client khác.
- Theo dõi last-used, source, audience và hành vi bất thường.

API key dài hạn không tự có cơ chế expiry hoặc audience. Nếu nền tảng hỗ trợ, ưu tiên token ngắn hạn hoặc workload identity thay cho key tĩnh.

## 11. OAuth 2.0: vai trò và token flow

OAuth 2.0 là framework ủy quyền cho client truy cập resource thay mặt resource owner hoặc chính client, tùy grant. Các vai trò chính:

- Resource owner: thường là user hoặc chủ thể có dữ liệu.
- Client: ứng dụng yêu cầu access.
- Authorization server: xác thực/ủy quyền và phát token.
- Resource server: API kiểm tra token và cung cấp resource.

OAuth access token mang quyền theo scope, audience và policy của issuer. Client không nên tự suy đoán quyền từ tên token hoặc coi mọi token là JWT có thể đọc. Token có thể opaque và cần introspection.

Chọn grant theo loại client và use case. Authorization Code với PKCE thường phù hợp public client như browser SPA và mobile app; Client Credentials dùng cho machine-to-machine khi client đại diện chính nó. Không dùng Resource Owner Password Credentials grant trong thiết kế mới.

## 12. Authorization Code và PKCE

Authorization Code flow tách việc xác thực user tại authorization server khỏi việc client nhận token. PKCE ràng buộc authorization code với một verifier do client tạo, giúp giảm nguy cơ code interception.

Các bước khái quát:

1. Client tạo `code_verifier` ngẫu nhiên và tính `code_challenge`.
2. Client chuyển browser tới authorization endpoint với client ID, redirect URI, scope, state, nonce khi dùng OIDC và code challenge.
3. Authorization server xác thực user và thực hiện consent/policy.
4. Server chuyển browser về redirect URI với authorization code.
5. Client gửi code, redirect URI và code verifier tới token endpoint.
6. Authorization server kiểm tra code, client context và PKCE rồi phát token.
7. Client lưu token theo loại ứng dụng và gọi resource server.

Kiểm soát:

- So khớp redirect URI chính xác; tránh wildcard rộng.
- Dùng PKCE với `S256`, không dùng `plain` nếu không có lý do tương thích.
- Kiểm tra `state` để chống CSRF và liên kết response với request.
- Với OIDC, kiểm tra `nonce` trong ID token.
- Code phải ngắn hạn, dùng một lần và gắn với client/redirect.
- Không để code hoặc token trong log, referrer hoặc analytics.

`state`, `nonce` và PKCE giải quyết các vấn đề khác nhau; không thay thế lẫn nhau.

## 13. Client Credentials và machine-to-machine

Client Credentials grant cho phép confidential client lấy access token để gọi resource thay mặt chính client, không có user tham gia trực tiếp.

Rà soát:

- Client authentication dùng secret, private key, mTLS hay federation?
- Secret/private key được lưu và rotate ở đâu?
- Token có audience và scope đúng API đích không?
- Client có thể yêu cầu scope ngoài nhiệm vụ không?
- Token TTL có phù hợp với workload không?
- Có tách client identity theo service và environment không?

Ưu tiên private key JWT, mTLS hoặc workload federation khi hệ sinh thái hỗ trợ và có quản lý key tốt. Client secret vẫn có thể cần trong hệ thống cũ nhưng phải có owner, expiry, storage và rotation.

## 14. OpenID Connect và ID token

OpenID Connect (OIDC) thêm lớp authentication trên OAuth 2.0. ID token là JWT assertion mô tả authentication event và subject cho client. Nó không mặc nhiên là token để gọi API.

Client cần kiểm tra:

- Issuer (`iss`) chính xác.
- Audience (`aud`) chứa client ID phù hợp.
- Authorized party (`azp`) khi áp dụng.
- Expiry (`exp`), issued-at (`iat`) và thời gian hợp lệ.
- Signature theo thuật toán và key được tin cậy.
- Nonce khớp request khi đã gửi.
- Authentication context (`acr`, `amr`) nếu policy yêu cầu.

Không dùng ID token làm bearer token cho resource server nếu API không được thiết kế để chấp nhận loại token đó. Resource server cần access token với audience và scope của chính API.

## 15. SAML assertion và federation

SAML thường dùng để truyền authentication/attribute assertion giữa Identity Provider và Service Provider, đặc biệt trong enterprise SSO.

Rà soát:

- Issuer, recipient, audience và destination có đúng không?
- Assertion có chữ ký hợp lệ và certificate được tin cậy không?
- `NotBefore` và `NotOnOrAfter` được kiểm tra không?
- `InResponseTo` liên kết với AuthnRequest không?
- Assertion ID có được chống replay không?
- NameID/attribute mapping có đúng tenant và user không?
- RelayState có được kiểm soát và chống open redirect không?
- Clock skew có giới hạn và được giám sát không?

Không chỉ kiểm tra chữ ký XML. Parser phải chống XML Signature Wrapping và xử lý an toàn XML; dùng thư viện SAML được duy trì thay vì tự viết parser.

## 16. Token validation tại resource server

Resource server phải xác minh token trước khi thực hiện action. Việc decode JWT chỉ đọc được claim, không chứng minh token hợp lệ.

Các bước cần có tùy loại token:

- Xác minh signature hoặc introspection response.
- Xác minh issuer được phép.
- Xác minh audience đúng resource server.
- Kiểm tra expiry và not-before.
- Kiểm tra scope/role/authorization detail.
- Kiểm tra client/subject/tenant mapping.
- Kiểm tra token type và proof-of-possession nếu áp dụng.
- Áp dụng authorization trên resource và action cụ thể.

Không dùng một khóa xác minh chung cho mọi issuer hoặc mọi trust domain nếu không có policy. Khi dùng JWKS, kiểm soát issuer, key ID, thuật toán và cache; không tải key từ URL tùy ý do token cung cấp.

## 17. Audience, scope, issuer và subject

Các claim và thuộc tính này xác định token được phát hành bởi ai, cho ai và đại diện cho chủ thể nào.

| Thuộc tính | Câu hỏi | Sai cấu hình thường gặp |
|---|---|---|
| Issuer | Ai phát hành token? | Chấp nhận issuer ngoài trust |
| Subject | Token đại diện cho ai/workload nào? | Subject mapping nhầm tenant |
| Audience | Token dành cho resource nào? | Một API chấp nhận token dành cho API khác |
| Scope | Client được phép làm action nào? | Scope quá rộng hoặc không kiểm tra |
| Client ID | Ứng dụng nào yêu cầu token? | Client khác dùng token không đúng |
| Tenant | Token thuộc boundary nào? | Cross-tenant access |
| Expiry | Token còn hiệu lực đến khi nào? | Token tồn tại quá lâu |

Audience restriction giúp ngăn token bị dùng lại ở dịch vụ khác. Scope là một phần của authorization; API vẫn phải kiểm tra quyền trên object/tenant và điều kiện nghiệp vụ. Không tin `sub` hoặc tenant claim nếu issuer và mapping không được xác minh.

## 18. Refresh token, rotation và reuse detection

Refresh token có thể sống lâu hơn access token và thường cho phép lấy access token mới. Vì vậy, refresh token cần được bảo vệ như credential có giá trị cao.

Biện pháp:

- Lưu refresh token trong secure storage phù hợp với loại client.
- Dùng refresh token rotation nếu authorization server hỗ trợ.
- Phát hiện reuse token cũ sau rotation và revoke token family/session.
- Gắn refresh token với client, subject và grant.
- Áp dụng idle timeout và absolute lifetime.
- Revoke khi logout, password reset, account compromise hoặc consent bị thu hồi theo policy.
- Không gửi refresh token tới resource server.
- Không log token hoặc lưu trong browser local storage nếu có phương án an toàn hơn.

Rotation không có ý nghĩa nếu server chấp nhận vô hạn token cũ. Cần hiểu semantics của token family, concurrent refresh và xử lý race giữa nhiều tab/device.

## 19. Token exchange và delegation

Một service có thể đổi token nhận được thành token khác phù hợp với downstream service. Token exchange giúp giới hạn audience và scope, nhưng cũng tạo thêm issuer, trust và delegation path.

Rà soát:

- Service nào được phép exchange token?
- Token đầu vào và token đầu ra có issuer/audience khác nhau thế nào?
- Subject và actor có được giữ rõ ràng không?
- Scope có bị mở rộng trong quá trình exchange không?
- Có giới hạn delegation chain và depth không?
- Downstream có kiểm tra actor/subject và audience không?
- Exchange event có audit được không?

Phân biệt **on-behalf-of** (service gọi thay user) với **client credentials** (service gọi thay chính nó). Không truyền token của user tới mọi downstream service nếu service chỉ cần identity của workload.

## 20. Workload identity và secretless authentication

Workload identity cho phép service chứng minh danh tính dựa trên môi trường chạy, ví dụ managed identity, Kubernetes service account federation, cloud instance identity hoặc OIDC federation từ CI. Secretless authentication giảm nhu cầu lưu API key/client secret dài hạn.

Kiểm soát:

- Trust policy giới hạn issuer, subject, audience và workload attributes.
- Tách identity theo application, environment và trust boundary.
- Token có TTL ngắn và quyền tối thiểu.
- Metadata endpoint hoặc identity socket chỉ truy cập được từ workload phù hợp.
- Không để container không tin cậy dùng chung node identity quá rộng.
- Audit token issuance, exchange và role assumption.
- Có quy trình disable workload và thu hồi trust.

Secretless không có nghĩa không có credential; private key, token ngắn hạn hoặc metadata assertion vẫn cần được bảo vệ. Rủi ro chuyển từ quản lý secret tĩnh sang bảo vệ identity bootstrap và federation policy.

## 21. Credential storage trên client, server và workload

Nơi lưu quyết định ai có thể đọc, sao chép hoặc dùng lại credential.

| Nơi lưu | Rủi ro | Kiểm soát |
|---|---|---|
| Browser cookie | XSS, CSRF, theft | HttpOnly, Secure, SameSite, CSRF control |
| Browser storage | Script cùng origin đọc được | Tránh lưu bearer token dài hạn; giảm XSS |
| Mobile secure storage | Backup/debug/rooted device | Keychain/Keystore, device binding khi phù hợp |
| Server memory | Dump hoặc debug access | Giảm thời gian sống, hạn chế dump |
| Environment variable | Process inspection, child process, crash dump | Scope process, redact, không dump |
| File/config | Commit, backup, permission sai | Secret manager, file permission, encryption |
| CI variable | Workflow log/fork exposure | Protected secret, approval, isolated runner |
| Container image | Credential tồn tại trong layer | Không bake secret vào image |
| Cache/queue | Retention và consumer access | TTL, access control, encryption |

Không dùng cùng một storage pattern cho mọi credential. Browser, mobile, server và workload có threat model khác nhau.

## 22. Credential transmission và channel protection

Credential chỉ nên được truyền qua kênh xác thực và được bảo vệ bằng TLS với certificate/hostname validation đúng. Tuy nhiên, TLS không bảo vệ credential sau khi endpoint giải mã hoặc khỏi log ở application.

Nguyên tắc:

- Không truyền password, API key hoặc token trong URL query string.
- Không gửi credential qua HTTP plaintext.
- Không đặt secret trong redirect URI hoặc referrer.
- Không đưa credential vào message body của analytics/telemetry.
- Dùng header chuẩn như `Authorization` theo protocol.
- Hạn chế forwarding token qua proxy hoặc service không cần nó.
- Xác minh TLS peer ở cả client và backend hop.
- Redact header/body nhạy cảm tại gateway, APM và error reporting.

Khi có nhiều hop, xác định token có được forward nguyên vẹn hay exchange sang credential mới. Mỗi hop phải có audience phù hợp.

## 23. Browser session và cookie

Sau authentication, web application thường duy trì session bằng cookie hoặc token. Session cookie là credential nếu người nắm giữ có thể dùng nó để đại diện user.

Kiểm soát cookie:

- `Secure` để chỉ gửi qua HTTPS.
- `HttpOnly` để JavaScript không đọc trực tiếp cookie.
- `SameSite` phù hợp với luồng cross-site và CSRF defense.
- Path/Domain hạn chế trong phạm vi cần.
- Session ID ngẫu nhiên, đủ entropy và rotate sau login/privilege change.
- Idle timeout và absolute timeout.
- Revoke session khi logout, account recovery hoặc compromise.
- Không ghi cookie/session ID vào log hoặc URL.

Cookie flags không thay thế CSRF token/origin validation trong mọi flow. Nếu ứng dụng dùng bearer token trong JavaScript storage, đánh giá XSS và token theft kỹ lưỡng.

## 24. Mobile, desktop và public client

Public client không thể giữ client secret một cách đáng tin cậy chỉ bằng cách nhúng secret vào binary. APK, IPA, desktop package hoặc JavaScript bundle có thể bị phân tích và trích xuất.

Thiết kế:

- Dùng Authorization Code + PKCE cho native/public client khi phù hợp.
- Dùng system browser và redirect URI/app link được xác minh.
- Lưu token trong platform secure storage.
- Không hardcode client secret hoặc private key dùng chung trong app.
- Giới hạn token audience/scope và lifetime.
- Dùng app attestation/device signal như một tín hiệu bổ sung, không phải bằng chứng duy nhất.
- Có remote logout/revoke và xử lý thiết bị mất.
- Bảo vệ deep link và custom URL scheme khỏi interception.

Không coi obfuscation hoặc certificate pinning là cách giữ bí mật client secret. Nếu một secret được phân phối cho mọi bản cài đặt, cần giả định attacker có thể lấy nó.

## 25. Credential forwarding và service-to-service calls

Trong kiến trúc nhiều service, credential có thể được forward qua API gateway, BFF, message consumer hoặc backend service. Forwarding token rộng có thể làm downstream service nhận nhiều quyền hơn cần thiết.

Nguyên tắc:

- Mỗi service chỉ nhận credential có audience phù hợp.
- Dùng token exchange khi cần giảm scope hoặc đổi audience.
- Phân biệt user delegation với workload identity.
- Không chuyển refresh token tới downstream.
- Không forward cookie browser tới internal service nếu không cần.
- Ràng buộc service identity bằng mTLS/workload identity.
- Hạn chế quyền gọi ngược hoặc lateral movement.
- Audit chain gồm initiating subject, actor service và downstream target.

Nếu gateway đã xác thực user, backend vẫn cần xác minh bằng chứng mà nó tin cậy. Không tin header identity do client gửi trực tiếp; chỉ chấp nhận header được gateway đáng tin xóa và ghi đè.

## 26. Credential trong message queue và asynchronous flow

Message queue làm credential flow phức tạp vì message có thể tồn tại lâu, được retry, replay hoặc xử lý bởi consumer khác.

Rà soát:

- Message có chứa credential/token trực tiếp không?
- Consumer identity được xác thực với broker thế nào?
- Producer và consumer có role riêng không?
- Message có tenant/subject/audience context được ký hoặc xác minh không?
- Retry/dead-letter queue giữ dữ liệu bao lâu?
- Có log payload hoặc copy message sang analytics không?
- Token có thể hết hạn trước khi message được xử lý không?

Ưu tiên không nhúng bearer credential dài hạn vào message. Truyền reference hoặc business context cần thiết, rồi consumer dùng workload identity để lấy quyền. Nếu cần delegation, dùng token có audience và expiry phù hợp với xử lý bất đồng bộ.

## 27. Credential trong CI/CD và software supply chain

Pipeline có thể giữ registry token, cloud credential, signing key và deploy token. Một pull request hoặc dependency script không tin cậy có thể thực thi trong runner có secret nếu workflow không tách trust boundary.

Kiểm soát:

- Tách build/test untrusted khỏi publish/sign/deploy trusted.
- Dùng workload federation/OIDC thay cho long-lived cloud keys.
- Chỉ expose secret cho protected branch/environment và job đã phê duyệt.
- Tách quyền registry read, package publish, artifact sign và deploy.
- Giới hạn token theo repository, branch, workflow, audience và TTL.
- Không đưa secret vào artifact, cache hoặc build log.
- Rotate/revoke credential khi runner hoặc repository bị compromise.
- Audit token issuance và role assumption theo workflow identity.

Không cho fork pull request nhận production secret. Đánh giá mọi action/plugin có thể chạy trước bước sử dụng credential.

## 28. Credential rotation, expiry và revocation

Rotation thay credential bằng credential mới; expiry làm credential hết hiệu lực theo thời gian; revocation vô hiệu hóa trước hạn. Ba cơ chế giải quyết các tình huống khác nhau.

Một kế hoạch tốt xác định:

- Credential owner và consumer.
- Loại credential, issuer và nơi lưu.
- Thời hạn, rotation interval hoặc event trigger.
- Overlap window giữa credential cũ và mới.
- Cách phân phối credential mới tới consumer.
- Cách xác minh mọi consumer đã chuyển.
- Cách revoke credential cũ và cache/session liên quan.
- Rollback khi rollout lỗi mà không khôi phục credential đã compromise.

Với token tự chứa, revoke có thể cần denylist, introspection, key rotation hoặc short lifetime. Với API key, revoke thường dựa trên trạng thái phía issuer. Với certificate, cần CA revocation/deny policy và trust store cập nhật. Không giả định một nút “revoke” sẽ lập tức vô hiệu hóa mọi bản sao đã được cache.

## 29. Clock skew, TTL và refresh race

Credential ngắn hạn phụ thuộc đồng hồ và cơ chế refresh. Clock skew có thể khiến token bị từ chối sớm hoặc được chấp nhận lâu hơn dự kiến nếu validator xử lý sai.

Rà soát:

- Các node có đồng bộ thời gian không?
- Validator có leeway hợp lý cho `nbf`, `iat`, `exp` không?
- Client refresh trước expiry đủ thời gian không?
- Nhiều replica có refresh đồng thời gây token storm không?
- Refresh token rotation có xử lý concurrency/race giữa nhiều tab/device không?
- Cache có lưu expiry thực tế hay chỉ TTL mặc định?
- Clock rollback hoặc time drift có được phát hiện không?

Không đặt leeway quá rộng để “sửa” lỗi đồng hồ. Sửa đồng bộ thời gian và giữ tolerance nhỏ theo protocol/operational need.

## 30. Credential leakage qua log, trace và error handling

Credential có thể bị ghi ngoài ý muốn bởi application log, reverse proxy, APM, tracing, crash dump, debug output, support bundle hoặc command history.

Kiểm soát:

- Redact `Authorization`, cookie, password, client secret và token fields.
- Không log request/response body mặc định khi có dữ liệu xác thực.
- Không đưa token vào trace baggage hoặc metric label.
- Mask hoặc hash identifier nếu cần correlation.
- Bảo vệ log access, retention và export.
- Test redaction bằng canary credential.
- Không trả raw token validation error hoặc internal key details cho client.
- Xử lý crash dump và diagnostic artifact như dữ liệu nhạy cảm.

Log cần giữ đủ metadata để điều tra: issuer, client, subject đã pseudonymize, audience, scope, request ID, decision và timestamp; không cần lưu credential value.

## 31. Credential theft, replay và credential stuffing

Credential có thể bị đánh cắp qua phishing, malware, browser extension độc hại, source leak, log leak, misconfigured storage, supply chain hoặc compromised endpoint.

Các tình huống thường gặp:

- Password reuse dẫn đến credential stuffing.
- Bearer token bị lấy từ browser storage hoặc log.
- Refresh token bị sao chép và tái sử dụng.
- API key bị commit vào repository.
- Private key bị export từ build runner.
- Session cookie bị đánh cắp qua XSS hoặc thiết bị bị compromise.
- Workload token bị lấy qua metadata endpoint hoặc container boundary sai.
- Attacker replay credential từ network/client khác.

Giảm rủi ro bằng phishing-resistant MFA, token ngắn hạn, audience restriction, proof-of-possession khi phù hợp, device/workload identity, rate limit, secret scanning, secure storage và rapid revocation. MFA không bảo vệ token/session đã bị đánh cắp sau authentication.

## 32. Credential flow và privilege escalation

Credential flow có thể mở ra privilege escalation khi credential mới được phát hành dựa trên credential cũ, hoặc service có thể exchange/delegate token sang scope rộng hơn.

Các đường cần xem xét:

- User token được exchange sang service token có audience quá rộng.
- Workload có quyền đọc secret chứa credential của workload khác.
- CI identity có thể assume deployment/admin role.
- Token endpoint cho phép client yêu cầu scope không được phê duyệt.
- API gateway xác thực nhưng backend chấp nhận header giả.
- Refresh token không bị revoke sau account disable.
- Service account có thể mint credential cho principal khác.
- Certificate trust cho phép client identity ánh xạ vào role admin.

Vẽ attack path từ initial credential compromise đến resource quan trọng. Đánh giá từng bước có yêu cầu identity, policy và approval nào; tìm chỗ token đổi subject, actor, audience hoặc privilege.

## 33. Credential inventory và flow register

Inventory phải theo dõi cả credential object lẫn flow sử dụng nó. Một credential có thể được dùng bởi nhiều consumer; một consumer có thể nhận credential từ nhiều issuer.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | Credential ID, type, fingerprint/reference | Nhận diện mà không lưu value |
| Issuer | IdP, authorization server, CA, vault | Xác định nguồn tin cậy |
| Subject/client | User, workload, app, service account | Xác định danh tính |
| Holder | Browser, process, pod, runner, device | Xác định nơi lưu/dùng |
| Verifier | API, gateway, broker, resource server | Xác định nơi kiểm tra |
| Audience/scope | API/resource/action | Giới hạn quyền |
| Path | Source, hop, destination, trust boundary | Vẽ luồng |
| Storage | Vault, secure storage, cookie, memory | Đánh giá exposure |
| Lifetime | Issued, expires, refresh, idle timeout | Quản lý vòng đời |
| Delegation | Exchange, actor, downstream | Truy vết chuỗi quyền |
| Revocation | Method, owner, propagation time | Đánh giá khả năng thu hồi |
| Monitoring | Issuance, use, failure, anomaly | Phát hiện |
| Governance | Owner, purpose, approval, review date | Giao trách nhiệm |
| Evidence | Last verified, test, audit reference | Xác minh |

Ví dụ bản ghi:

```yaml
credential_flow_id: orders-api-to-inventory
credential:
  type: workload_access_token
  value_storage: process_memory
issuer:
  type: workload_identity_provider
  trust_domain: production-workloads
subject:
  workload: orders-api
  environment: production
holder:
  runtime: orders-api-pod
verifier:
  resource_server: inventory-api
  expected_issuer: approved-workload-issuer
  expected_audience: inventory-api
authorization:
  scopes:
    - inventory.read
  resource_boundary: orders-tenant
lifecycle:
  lifetime: short-lived
  refresh: workload_identity_exchange
  revocation: disable-workload-and-revoke-trust
governance:
  owner: orders-platform
  purpose: read-inventory-for-order-processing
  review_date: recorded-in-evidence
monitoring:
  issuance_audit: enabled
  resource_access_audit: enabled
```

Các giá trị chỉ minh họa. Không lưu token, password, private key hoặc secret value trong inventory. Dùng secret reference, fingerprint và metadata cần thiết để liên kết hệ thống.

## 34. Kiểm thử credential flow có phạm vi

Kiểm thử phải xác định credential type, issuer, client, subject, audience, resource server và thao tác được phép. Dùng account/tenant thử nghiệm, token canary và key không có quyền production.

Kế hoạch nên ghi:

- Issuer, client, subject và resource nằm trong scope.
- Credential type và grant/flow được kiểm tra.
- Expected audience, scope, lifetime và trust boundary.
- Storage/transport/logging location được phép kiểm tra.
- Read-only test hay issuance/revocation trong sandbox.
- Không thu thập hoặc replay credential production.
- Giới hạn request, thời gian và số lần token exchange.
- Điều kiện dừng, owner, rollback và contact.
- Evidence lưu metadata, không lưu credential value.

Các bước xác minh:

1. Vẽ source, issuer, holder, verifier, resource và mọi hop.
2. Kiểm tra credential được cấp cho đúng subject/client và trust domain.
3. Xác minh issuer, signature/introspection, audience, scope và expiry.
4. Kiểm tra redirect URI, PKCE/state/nonce hoặc federation claims theo flow.
5. Kiểm tra credential không xuất hiện trong URL, log, trace, artifact hoặc cache không bảo vệ.
6. Xác minh downstream chỉ nhận token có audience và scope cần thiết.
7. Kiểm tra refresh rotation, reuse detection và revocation trong sandbox.
8. Thử token sai issuer/audience, hết hạn hoặc scope không đủ để xác nhận bị từ chối.
9. Kiểm tra service/workload identity và delegation chain.
10. Xác minh logout/account disable/revoke có tác động tới session/token theo policy.
11. Kiểm tra alert và audit liên kết issuance với resource access.
12. Sau khắc phục, lặp lại test và cập nhật flow register.

Không thử dùng credential thật để truy cập resource ngoài scope hoặc phát lại token của người dùng. Không ghi token canary đầy đủ vào evidence; chỉ lưu fingerprint hoặc identifier đã mask.

## 35. Ứng phó khi credential flow bị compromise

Khi phát hiện token, key, password hoặc session bị lộ, cần xác định credential nào, issuer nào, consumer nào và resource nào đã chấp nhận nó.

Quy trình:

1. Xác định credential type, issuer, subject/client, audience, scope và thời gian.
2. Bảo toàn issuance log, token exchange event, resource access log và config history.
3. Xác định nơi credential có thể đã bị sao chép: browser, process, runner, log, cache, queue hoặc artifact.
4. Revoke token/session/key hoặc disable client/workload theo runbook.
5. Rotate shared secret/private key/certificate nếu có khả năng bị lộ.
6. Thu hồi refresh token family, session cookie và downstream credential liên quan.
7. Xác định token exchange/delegation chain và resource đã bị truy cập.
8. Kiểm tra persistence như API key mới, service account, OAuth client hoặc trust policy.
9. Khôi phục issuer/authorization policy và triển khai credential mới.
10. Xác minh consumer đã nhận credential mới và credential cũ bị từ chối.
11. Cập nhật inventory, detection, rotation policy và access review.

Không chỉ đổi password nếu attacker vẫn giữ session cookie hoặc refresh token. Cần revoke mọi credential dẫn xuất và session liên quan, đồng thời kiểm tra đường mint/exchange để ngăn cấp lại quyền.

## 36. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên dựa trên giá trị credential, khả năng replay, privilege, phạm vi audience, thời gian sống, số consumer và khả năng revoke.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Credential power | Credential cho phép đọc dữ liệu thường hay quản trị identity/platform? |
| Exposure | Có nằm trong browser, log, artifact, cache hoặc runner không? |
| Issuer trust | Issuer và signing key có được bảo vệ không? |
| Audience | Token có thể dùng ở nhiều resource không cần thiết không? |
| Scope | Quyền có vượt nhu cầu của client/subject không? |
| Lifetime | Credential sống bao lâu và có refresh không? |
| Binding | Bearer hay gắn với key/device/workload? |
| Delegation | Có thể exchange hoặc forward sang downstream nào? |
| Revocation | Có thể revoke và propagate trong thời gian mục tiêu không? |
| Monitoring | Có thể liên kết issuance, holder và resource use không? |

Các trường hợp thường cần ưu tiên cao:

- Refresh token hoặc API key dài hạn không có rotation.
- Token audience rộng hoặc được nhiều API chấp nhận.
- Credential production được lưu trong client bundle, log hoặc build artifact.
- Workload identity có thể đọc secret hoặc assume role ngoài scope.
- Issuer signing key hoặc client registration có quyền quá rộng.
- Backend forward bearer token không giới hạn.
- Logout/account disable không revoke session/token quan trọng.
- Không có log để xác định token đã được dùng ở resource nào.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ credential có owner và purpose | Đo inventory coverage |
| Tỷ lệ workload dùng short-lived/federated credential | Đo giảm secret dài hạn |
| Tỷ lệ token có audience restriction | Đo giới hạn phạm vi |
| Tỷ lệ client dùng PKCE/strong client authentication khi phù hợp | Đo flow hardening |
| Số credential lộ qua source/log/artifact | Theo dõi exposure |
| Tỷ lệ refresh token có rotation/reuse detection | Đo refresh control |
| Thời gian revoke và propagation tới verifier | Đo containment |
| Số token exchange/delegation ngoài policy | Phát hiện trust path bất thường |
| Tỷ lệ flow có issuer/holder/verifier/resource mapping | Đo flow visibility |
| Tỷ lệ consumer được xác định khi rotation | Đo lifecycle readiness |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không dùng số lượng secret trong vault làm chỉ số duy nhất; cần đánh giá nơi credential được trình, validate, forward và revoke.

## 37. Ví dụ thực hành: credential flow từ browser tới hai API

Một ứng dụng web cho phép nhân viên xem đơn hàng và tra cứu tồn kho. Browser chuyển user tới IdP bằng OIDC Authorization Code + PKCE. Sau login, BFF nhận session cookie và giữ access/refresh token phía server. BFF gọi Orders API; Orders API cần dữ liệu từ Inventory API.

Ban đầu, BFF forward nguyên access token tới cả hai API dù token chỉ có audience Orders API. Inventory API chỉ kiểm tra chữ ký mà không kiểm tra audience. Refresh token được ghi vào debug log trong một số lỗi timeout.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Token audience Orders được gửi tới Inventory | Token confusion/cross-resource use | Token exchange để lấy token audience Inventory |
| Inventory không kiểm tra audience | Chấp nhận token dành cho API khác | Enforce issuer, audience, scope và expiry |
| Refresh token xuất hiện trong debug log | Credential dài hạn có thể bị replay | Redact log, revoke/rotate token family |
| BFF và API dùng chung client identity | Khó phân biệt actor và scope | Tách workload identity theo service |
| Không có inventory consumer | Khó xác định impact khi revoke | Ghi flow register và owner |

Nhóm giữ refresh token ở server-side storage được bảo vệ, dùng session cookie HttpOnly/Secure/SameSite, tắt log token, cấu hình Orders API chỉ nhận audience của nó và dùng token exchange cho Inventory API. Inventory API kiểm tra issuer, audience, scope và tenant. Kiểm thử sandbox xác nhận token Orders bị từ chối ở Inventory, token sai scope bị từ chối và refresh token cũ không thể dùng lại sau rotation.

Ví dụ cho thấy token có chữ ký hợp lệ vẫn có thể bị dùng sai dịch vụ nếu audience không được kiểm tra. Cần kiểm soát toàn bộ chuỗi issuance, holder, exchange, validation và downstream authorization.

## 38. Sai lầm thường gặp

- **Gọi mọi credential là token:** bỏ qua khác biệt giữa password, key, assertion và session.
- **Chỉ bảo vệ secret manager:** bỏ sót browser, runner, log, cache và downstream copy.
- **Coi JWT decode là validation:** không kiểm tra signature, issuer, audience và expiry.
- **Dùng ID token để gọi API:** nhầm authentication assertion với access token.
- **Dùng token cho nhiều API:** audience rộng làm tăng khả năng replay/cross-resource use.
- **Forward bearer token qua mọi service:** tạo delegation chain không kiểm soát.
- **Dùng client secret trong public client:** secret có thể trích xuất từ app bundle.
- **Không dùng PKCE/state/nonce đúng vai trò:** mở rủi ro code interception, CSRF hoặc token substitution.
- **Không rotate refresh token:** token bị sao chép có thể sống lâu.
- **Chỉ logout ở UI:** session hoặc refresh token phía server vẫn còn hiệu lực.
- **Không tách workload identity:** compromise một service ảnh hưởng nhiều service khác.
- **Ghi Authorization header vào log:** biến telemetry thành nơi lưu credential.
- **Không kiểm tra message queue:** token tồn tại lâu trong retry/dead-letter queue.
- **Cho CI fork access production secret:** code không tin cậy có thể lấy credential.
- **Chỉ revoke credential gốc:** bỏ quên token dẫn xuất, session và downstream credential.
- **Không tính clock skew và refresh race:** token hợp lệ bị từ chối hoặc refresh storm.

## 39. Checklist quản lý credential flow

- [ ] Đã lập bản đồ issuer, subject, holder, verifier, audience và resource.
- [ ] Mỗi credential có type, owner, purpose, scope, lifetime và revocation method.
- [ ] Trust boundary và mọi hop truyền/lưu/cache credential được ghi nhận.
- [ ] Password được hash bằng thuật toán chuyên dụng; không lưu plaintext.
- [ ] API key/client secret có scope hẹp, expiry, owner và rotation.
- [ ] OAuth grant phù hợp loại client; không dùng password grant trong thiết kế mới.
- [ ] Authorization Code public client dùng PKCE và redirect URI được kiểm soát.
- [ ] OIDC ID token được phân biệt với access token và validate đầy đủ.
- [ ] Resource server kiểm tra signature/introspection, issuer, audience, expiry và scope.
- [ ] Refresh token được bảo vệ, rotate và có reuse detection khi hỗ trợ.
- [ ] Token exchange/delegation giữ subject, actor, audience và scope rõ ràng.
- [ ] Workload dùng identity federation/managed identity khi phù hợp.
- [ ] Credential storage phù hợp browser, mobile, server, CI và workload.
- [ ] TLS peer được xác minh; credential không đi qua URL hoặc plaintext channel.
- [ ] Session cookie có Secure, HttpOnly, SameSite và timeout phù hợp.
- [ ] Service-to-service chỉ forward credential cần thiết và đúng audience.
- [ ] Queue, cache, artifact, trace và log không lưu credential ngoài policy.
- [ ] CI/CD tách untrusted workflow khỏi publish/sign/deploy credential.
- [ ] Rotation, expiry, revocation và propagation được kiểm thử.
- [ ] Clock sync, TTL, refresh race và cache invalidation được quản lý.
- [ ] Có detection cho credential stuffing, replay, token reuse và bất thường.
- [ ] Incident response revoke cả credential gốc, session và credential dẫn xuất.
- [ ] Kiểm thử dùng account/token/key canary trong scope và không replay credential production.
- [ ] Inventory có owner, consumer, trust boundary, evidence và review date.

Credential flow là đường đi của bằng chứng danh tính và quyền truy cập qua hệ thống. Khi tổ chức kiểm soát issuer, subject, holder, verifier, audience, scope, storage, delegation, expiry và revocation trên từng trust boundary, credential chỉ được sử dụng cho đúng principal, đúng resource và đúng thời gian; sự cố cũng có thể được khoanh vùng và thu hồi mà không bỏ sót các token hoặc session dẫn xuất.
