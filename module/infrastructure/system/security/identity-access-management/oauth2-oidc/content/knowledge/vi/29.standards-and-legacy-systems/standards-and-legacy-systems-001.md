# OAuth 2.0 core và các extension

OAuth 2.0 là một framework ủy quyền cho phép client nhận quyền truy cập tài nguyên được bảo vệ thông qua authorization server (AS), theo sự chấp thuận của resource owner hoặc policy của tổ chức. OAuth không tự định nghĩa một giao thức đăng nhập người dùng hoàn chỉnh. OpenID Connect (OIDC) xây dựng lớp xác thực danh tính trên OAuth 2.0, bổ sung ID token, UserInfo và các quy tắc xác minh danh tính.

RFC 6749 định nghĩa lõi OAuth 2.0: vai trò, endpoint, authorization grant, token request/response và error. Những RFC khác bổ sung từng năng lực như PKCE, device authorization, token revocation, introspection, resource indicators, token exchange, PAR, JAR, DPoP và mTLS. Một extension chỉ nên được dùng khi AS, client và resource server cùng hỗ trợ, hiểu đúng profile và cấu hình tương ứng. Ghép nhiều extension không tự động tạo ra một hệ thống an toàn nếu ranh giới tin cậy, audience, scope và vòng đời token chưa được xác định.

## 1. Các vai trò và ranh giới của OAuth 2.0

OAuth 2.0 có bốn vai trò nền tảng:

| Vai trò | Trách nhiệm | Ví dụ |
|---|---|---|
| Resource owner | Chủ thể có quyền cấp quyền truy cập tài nguyên; thường là người dùng hoặc tổ chức. | Người dùng cho phép ứng dụng đọc đơn hàng. |
| Client | Ứng dụng yêu cầu quyền truy cập tài nguyên thay mặt resource owner hoặc theo quyền của chính client. | Website, mobile app, CLI hoặc backend service. |
| Authorization server (AS) | Xác thực/đánh giá yêu cầu, xử lý consent và phát hành token. | Dịch vụ quản lý danh tính và quyền truy cập. |
| Resource server (RS) | Bảo vệ API/tài nguyên và kiểm tra access token. | Orders API, Payments API hoặc User Profile API. |

Một tổ chức có thể triển khai AS và RS trong cùng một sản phẩm hoặc ở các hệ thống riêng. Dù kiến trúc nào, token được phát hành cho một resource/audience cụ thể; RS chỉ chấp nhận token phù hợp hợp đồng đã thống nhất.

OAuth trả lời câu hỏi: **client được phép truy cập tài nguyên nào và trong phạm vi nào?** OAuth không tự trả lời đầy đủ câu hỏi người dùng là ai, phiên đăng nhập có còn hoạt động không, hay một email có được xác minh không. Những vấn đề đó cần OIDC hoặc cơ chế danh tính khác.

## 2. OAuth 2.0 core: endpoint, grant và token

RFC 6749 định nghĩa các endpoint và loại grant cơ bản. Tùy loại client và luồng, một hệ thống có thể sử dụng:

- **Authorization endpoint:** nơi client điều hướng user-agent để yêu cầu authorization; người dùng có thể xác thực và consent tại đây.
- **Token endpoint:** nơi client đổi authorization code, refresh token hoặc thực hiện grant khác để nhận token.
- **Redirection endpoint:** callback đã đăng ký của client để nhận authorization response.
- **Access token:** credential mà client trình bày với resource server để truy cập API.
- **Refresh token:** credential gửi đến token endpoint để xin access token mới theo grant đã cấp.
- **Scope:** chuỗi hoặc tập quyền mà client yêu cầu và AS cấp theo policy.

Access token có thể là opaque hoặc JWT. OAuth core không bắt buộc mọi access token phải là JWT. RS cần biết cách kiểm tra token theo hợp đồng: xác minh chữ ký/claim đối với JWT hoặc introspection/trạng thái đối với opaque token.

### Các grant còn có vai trò trong hệ thống hiện đại

| Grant/flow | Trường hợp sử dụng | Ghi chú bảo mật |
|---|---|---|
| Authorization Code | Ứng dụng cần quyền thay mặt người dùng. | Dùng PKCE; public client phải dùng PKCE theo OAuth Security BCP. Ưu tiên `S256`. |
| Client Credentials | Dịch vụ máy-máy truy cập API bằng quyền của chính client. | Không đại diện cho người dùng cuối; giới hạn scope và xác thực client mạnh. |
| Refresh Token | Xin access token mới trong phạm vi grant đã cấp. | Bảo vệ như credential dài hạn; áp dụng rotation/reuse detection hoặc sender constraint theo loại client. |
| Device Authorization Grant | Thiết bị hạn chế nhập liệu như TV, CLI hoặc thiết bị IoT. | Dùng device code/user code, polling đúng interval và consent rõ ràng. |
| Extension Grant | Một cơ chế grant bổ sung được chuẩn hóa hoặc được AS hỗ trợ. | Phải hiểu profile, trust boundary và policy riêng; không tự tạo grant tùy ý. |

Authorization Code Flow thường là lựa chọn mặc định cho ứng dụng có người dùng. Client nhận authorization code qua redirect URI rồi đổi code tại token endpoint. PKCE ràng buộc code với giao dịch đã tạo verifier, giảm rủi ro code bị đánh cắp và đổi ở client khác.

## 3. OAuth core và OpenID Connect không phải cùng một đặc tả

OIDC là lớp xác thực dựa trên OAuth 2.0. Một OIDC Authentication Request thường bao gồm scope `openid`; OP có thể trả ID token chứa kết quả xác thực. OIDC Core định nghĩa cách tạo và xác minh ID token, UserInfo endpoint, Authentication Request và các claim chuẩn.

| Khía cạnh | OAuth 2.0 | OpenID Connect |
|---|---|---|
| Mục tiêu | Ủy quyền truy cập tài nguyên. | Xác thực người dùng và truyền thông tin danh tính cho client. |
| Token chính | Access token; có thể có refresh token. | ID token cùng access token; có thể có refresh token. |
| Bên tiêu thụ | Access token được resource server tiêu thụ. | ID token được OIDC client xác minh; UserInfo dùng access token. |
| Phạm vi | Scope API/resource theo policy. | Scope `openid` cùng các scope OIDC như `profile`, `email`, `address`, `phone`. |
| Câu hỏi | Client được làm gì với resource? | Người dùng đã được OP xác thực như thế nào? |

Không gửi ID token đến API thay access token. Audience của ID token thường là client ID; audience của access token phải phù hợp resource server. Chữ ký hợp lệ không làm hai loại token có thể thay thế nhau.

OIDC Discovery thường công bố issuer, authorization endpoint, token endpoint, JWKS URI, UserInfo endpoint và các capability được hỗ trợ. Client phải lấy metadata từ issuer đã tin cậy, kiểm tra issuer chính xác và không tự suy đoán URL.

## 4. Bản đồ các RFC nền tảng

Các RFC sau tạo thành nền tảng thường gặp trong một hệ thống OAuth 2.0/OIDC:

| RFC | Chủ đề | Vai trò trong kiến trúc |
|---|---|---|
| RFC 6749 | OAuth 2.0 Authorization Framework | Định nghĩa core roles, endpoints, grants và token exchange cơ bản. |
| RFC 6750 | Bearer Token Usage | Quy tắc gửi bearer access token đến resource server và xử lý lỗi. |
| RFC 8414 | OAuth 2.0 Authorization Server Metadata | Công bố metadata endpoint và capability của AS. |
| RFC 7636 | Proof Key for Code Exchange (PKCE) | Ràng buộc authorization code với client đã tạo code verifier. |
| RFC 8252 | OAuth 2.0 for Native Apps | Hướng dẫn cho ứng dụng native, dùng external user-agent và PKCE. |
| RFC 9700 | OAuth 2.0 Security Best Current Practice | Tổng hợp biện pháp bảo mật hiện đại và khuyến nghị loại bỏ một số flow cũ. |

RFC 9700 là tài liệu Best Current Practice quan trọng khi thiết kế mới hoặc rà soát hệ thống cũ. Không nên chỉ triển khai đúng cú pháp RFC 6749 rồi bỏ qua các khuyến nghị bảo mật mới hơn.

## 5. Các extension cho request, client và thiết bị

| RFC | Extension | Khi nào hữu ích? |
|---|---|---|
| RFC 7591 | OAuth 2.0 Dynamic Client Registration | Cho phép đăng ký client động theo policy của AS. Cần kiểm soát quyền đăng ký, redirect URI và metadata. |
| RFC 8628 | OAuth 2.0 Device Authorization Grant | Thiết bị không có bàn phím/trình duyệt thuận tiện yêu cầu người dùng xác nhận trên thiết bị khác. |
| RFC 9101 | JWT-Secured Authorization Request (JAR) | Đóng gói authorization parameters trong Request Object JWT có chữ ký và/hoặc mã hóa. |
| RFC 9126 | Pushed Authorization Requests (PAR) | Gửi authorization request qua back channel đến AS trước khi redirect browser. |
| RFC 9207 | Authorization Server Issuer Identification | Thêm issuer identification trong authorization response để chống nhầm lẫn issuer trong một số kiến trúc. |
| RFC 9396 | Rich Authorization Requests (RAR) | Biểu diễn yêu cầu quyền chi tiết bằng `authorization_details`, vượt ngoài scope chuỗi đơn giản khi cần. |

JAR và PAR có thể kết hợp: client ký Request Object rồi gửi qua PAR endpoint; AS xác minh và lưu request, sau đó trả `request_uri` tham chiếu ngắn hạn. JAR by reference với `request_uri` do client cung cấp khác với PAR `request_uri` do AS phát hành. Khi AS truy xuất URI do client cung cấp, phải phòng SSRF, DNS rebinding, redirect abuse và truy cập mạng nội bộ.

Device Authorization Grant có polling protocol riêng: client tuân thủ `interval`, xử lý `authorization_pending`, `slow_down`, `access_denied` và `expired_token`. Không polling liên tục và không nhầm `device_code` với `user_code`.

## 6. Các extension cho token, resource và delegation

| RFC | Extension | Mục đích |
|---|---|---|
| RFC 7009 | Token Revocation | Thu hồi refresh token hoặc access token theo khả năng của AS. |
| RFC 7662 | Token Introspection | Cho RS hỏi AS token còn active và metadata liên quan hay không. |
| RFC 8707 | Resource Indicators | Cho client chỉ định resource/audience mà access token được yêu cầu dành cho. |
| RFC 8693 | OAuth 2.0 Token Exchange | Đổi token hiện có thành token phù hợp với resource hoặc delegation context khác. |
| RFC 9068 | JWT Profile for OAuth 2.0 Access Tokens | Chuẩn hóa profile claim/header cho JWT access token. |

Token Exchange hữu ích khi một dịch vụ cần gọi downstream API thay mặt subject. AS xác minh subject token, actor token nếu có, client, resource, scope và policy trước khi cấp token mới. Nó không phải OIDC login, account linking hay cấp phiên ứng dụng.

Resource Indicators giúp phân biệt token dành cho API nào. Nếu client gọi `orders-api` và `shipping-api`, không nên dùng một access token có audience rộng tùy tiện cho mọi dịch vụ. Hãy yêu cầu token có resource phù hợp, hoặc dùng Token Exchange để đổi token trong ranh giới delegation được cho phép.

Introspection thường dùng với opaque token và cũng có thể được dùng khi kiến trúc cần kiểm tra trạng thái trực tuyến. Cache introspection làm tăng hiệu năng nhưng tạo độ trễ khi thu hồi; TTL phải được chọn theo rủi ro và không vượt quá thời hạn token.

## 7. Các extension cho xác thực client và ràng buộc token

| RFC | Cơ chế | Bảo vệ chính |
|---|---|---|
| RFC 7523 | JWT Bearer Assertion / JWT Client Authentication | Dùng JWT assertion trong grant hoặc xác thực client; phải kiểm tra issuer, subject, audience, thời gian và replay. |
| RFC 8705 | OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens | Xác thực client bằng chứng thư TLS và có thể ràng buộc access token với chứng thư. |
| RFC 9449 | Demonstrating Proof of Possession (DPoP) | Ràng buộc token/request với private key của client thông qua proof JWT. |

Client secret chỉ phù hợp khi client có môi trường giữ bí mật. SPA và ứng dụng native phân phối rộng là public client; không nhúng một secret dùng chung vào JavaScript bundle hoặc binary. Confidential client có thể dùng `client_secret_basic`, `private_key_jwt` hoặc mTLS theo năng lực vận hành.

DPoP và mTLS giảm rủi ro bearer token bị đánh cắp rồi phát lại từ bên khác. Resource server phải xác minh proof/chứng thư và mối liên hệ với token; chỉ thấy header DPoP hoặc có TLS không đủ. Sender constraint cũng không thay thế kiểm tra issuer, audience, thời hạn và scope.

## 8. Các chuẩn OIDC và ranh giới với OAuth extension

OIDC có bộ đặc tả riêng bên cạnh RFC OAuth:

- **OpenID Connect Core 1.0:** Authentication Request, ID token, UserInfo và quy tắc xác minh.
- **OpenID Provider Configuration / Discovery:** metadata của OP và các endpoint/capability.
- **OpenID Connect Dynamic Client Registration:** quy tắc đăng ký client cho OIDC.
- **RP-Initiated Logout:** RP yêu cầu OP kết thúc SSO session bằng `end_session_endpoint`.
- **Front-Channel Logout và Back-Channel Logout:** OP thông báo logout đến RP qua browser hoặc server-to-server.
- **Session Management:** cơ chế iframe/session state để RP nhận biết thay đổi OP session, chịu ảnh hưởng của chính sách cookie trình duyệt.

Các đặc tả OIDC không biến OAuth thành giao thức xác thực chung. Ví dụ, `id_token_hint` là tham số logout OIDC; nó không phải access token. Logout OP cũng không mặc nhiên thu hồi mọi access token hoặc refresh token. RP phải kết thúc local session và xử lý token revocation riêng theo policy.

Khi một sản phẩm nói “hỗ trợ OAuth/OIDC”, cần hỏi rõ hỗ trợ phiên bản/profile nào: Authorization Code + PKCE, Device Flow, PAR, JAR, DPoP, mTLS, Token Exchange, OIDC UserInfo, logout liên kênh hay chỉ một tập con. Không suy luận capability từ nhãn marketing.

## 9. Grant và pattern legacy cần loại bỏ hoặc giới hạn

Một số flow từng phổ biến nhưng không còn phù hợp cho triển khai mới:

| Flow/pattern cũ | Rủi ro chính | Hướng xử lý |
|---|---|---|
| Implicit Grant (`response_type=token`) | Access token đi qua front channel, tăng nguy cơ lộ token qua browser history, redirect và script. | Không dùng cho ứng dụng mới; chuyển sang Authorization Code + PKCE. |
| Resource Owner Password Credentials (ROPC/password grant) | Client thu thập mật khẩu người dùng, phá vỡ phân tách credential và không phù hợp MFA/federation. | RFC 9700 nêu rõ MUST NOT sử dụng; thay bằng Authorization Code + PKCE hoặc luồng phù hợp với thiết bị. |
| Authorization Code không PKCE | Code có thể bị đánh cắp và đổi nếu không có ràng buộc verifier. | Bổ sung PKCE `S256`; kiểm tra redirect URI chính xác và `state`/OIDC `nonce` khi áp dụng. |
| Bearer token trong query string | Token dễ xuất hiện trong log, lịch sử, referrer và hệ thống quan sát. | Gửi qua header `Authorization` hoặc cơ chế được profile quy định; không đặt token trong URL. |
| Redirect URI wildcard/quá rộng | Code hoặc response có thể bị gửi đến endpoint không đáng tin. | Đăng ký URI chính xác; chỉ cho phép ngoại lệ có kiểm soát. |
| Shared client secret trong SPA/mobile | Secret có thể bị trích xuất từ bundle, binary hoặc runtime. | Phân loại public client; dùng PKCE, không nhúng secret dùng chung. |
| JWT tự chế/không có profile | Claim, audience, thuật toán và cách xác minh không nhất quán. | Dùng profile đã thống nhất như RFC 9068 hoặc opaque token/introspection. |

RFC 9700 yêu cầu không sử dụng Resource Owner Password Credentials Grant. Implicit Grant không nên được dùng trong thiết kế mới; Authorization Code với PKCE giảm các rủi ro của việc trả token trực tiếp qua front channel. Các hệ thống cũ vẫn có thể còn endpoint hoặc client dùng flow cũ; cần lập kế hoạch chuyển đổi và theo dõi việc loại bỏ thay vì chỉ tắt đột ngột gây gián đoạn.

## 10. Tích hợp hệ thống legacy theo ranh giới tin cậy

Hệ thống cũ có thể dùng session cookie, API key, HTTP Basic, SAML 2.0, token proprietary hoặc một OAuth profile đã lỗi thời. Không nên chuyển nguyên credential cũ giữa các miền tin cậy rồi gọi đó là OAuth. Hãy xác định ranh giới nơi token hiện đại được xác minh và nơi credential legacy được sử dụng.

### Mô hình gateway hoặc broker

Một API gateway hoặc token broker có thể đứng giữa client hiện đại và service legacy:

```text
Modern client
    |
    | OAuth access token (audience=legacy-gateway)
    v
API gateway / token broker
    |-- verify issuer, audience, expiry, scope
    |-- map subject, actor, tenant and permission
    |-- enforce policy and audit
    |-- use narrowly scoped legacy credential if required
    v
Legacy service
```

Gateway phải xác minh token đầy đủ trước khi chuyển tiếp request. Nếu service legacy chỉ hiểu một credential nội bộ, gateway có thể thực hiện chuyển đổi ở ranh giới được kiểm soát, nhưng cần:

- Không chuyển refresh token hoặc ID token đến legacy API.
- Không biến token cho một audience thành token có quyền rộng hơn.
- Ánh xạ subject, actor, tenant và permission có quy tắc, có thể audit.
- Dùng credential legacy riêng, giới hạn quyền và có rotation; không dùng một mật khẩu quản trị chung cho mọi request.
- Bảo vệ kết nối gateway-service và ngăn client gọi thẳng service để bỏ qua policy.
- Ghi nhận correlation ID và quyết định authorization, không ghi token/secret.

### Tích hợp SAML hoặc identity provider cũ

SAML 2.0 và OIDC là các giao thức federation/identity khác nhau; assertion SAML không phải OAuth access token. Một identity broker có thể xác minh assertion SAML, ánh xạ danh tính theo issuer và subject ổn định, rồi tham gia OIDC Authorization Code Flow để cấp ID token/access token phù hợp. Không hợp nhất tài khoản chỉ theo email; cần định danh nguồn và quy trình linking rõ ràng.

Nếu hệ thống cũ chỉ hỗ trợ session cookie, gateway có thể duy trì một phiên server-side sau khi xác minh access token hiện đại. Phiên legacy cần timeout, logout và audit riêng; không giả định việc thu hồi OAuth token tự động xóa cookie legacy.

## 11. Lộ trình hiện đại hóa client và API

Một lộ trình chuyển đổi có thể triển khai theo từng nhóm:

1. **Kiểm kê:** xác định client, loại client public/confidential, grant đang dùng, issuer, audience, scope, redirect URI, token format và service tiêu thụ.
2. **Đặt hợp đồng:** thống nhất issuer, audience/resource, token type, scope, claim, client authentication, lifetime và revocation.
3. **Ưu tiên flow hiện đại:** Authorization Code + PKCE cho ứng dụng người dùng; Client Credentials/workload identity cho máy-máy; Device Authorization cho thiết bị hạn chế nhập liệu.
4. **Nâng cấp xác minh RS:** kiểm tra issuer, audience, thời hạn, token profile, scope và quyền nghiệp vụ; dùng JWKS hoặc introspection theo loại token.
5. **Bổ sung extension theo nhu cầu:** PAR/JAR cho request protection, DPoP/mTLS cho sender constraint, Token Exchange cho delegation, revocation/introspection cho kiểm soát vòng đời.
6. **Chuyển đổi legacy có kiểm soát:** dùng gateway/broker, ánh xạ quyền tối thiểu và giữ credential cũ trong vùng tin cậy hẹp.
7. **Loại bỏ flow yếu:** di chuyển khỏi ROPC, Implicit Grant, shared secret trong public client và redirect URI rộng; theo dõi client còn sử dụng.
8. **Kiểm thử và giám sát:** kiểm thử replay, token sai audience, scope vượt quyền, redirect sai, token bị thu hồi, key rotation và hành vi lỗi của provider.
9. **Thu hồi và decommission:** tắt client/grant cũ sau khi đã xác minh traffic chuyển đổi; xóa credential và redirect URI không còn dùng.

Không bật tất cả extension cùng lúc. Chọn theo threat model và khả năng của provider; ưu tiên các yêu cầu bảo mật nền tảng trước, sau đó thêm extension khi có nhu cầu rõ ràng. Mỗi extension phải có owner, cấu hình, kiểm thử tương thích và kế hoạch vận hành.

## 12. Checklist đọc và áp dụng tiêu chuẩn

Khi thiết kế hoặc đánh giá một hệ thống OAuth 2.0/OIDC, hãy kiểm tra:

1. Đã phân biệt OAuth authorization với OIDC authentication; không dùng access token và ID token thay nhau.
2. Mỗi client được phân loại public/confidential theo khả năng giữ credential thực tế.
3. Ứng dụng người dùng dùng Authorization Code + PKCE `S256`; public client không nhúng secret.
4. ROPC không được dùng; Implicit Grant và các pattern front-channel cũ có kế hoạch loại bỏ.
5. AS công bố metadata tin cậy; client không tự suy đoán endpoint hoặc JWKS URI.
6. RS kiểm tra issuer, audience, token type, thời hạn, scope và quyền nghiệp vụ.
7. Token có resource/audience hẹp; scope theo least privilege.
8. Refresh token được bảo vệ, rotation/reuse detection hoặc sender constraint được áp dụng theo loại client.
9. PAR/JAR, Device Flow, Token Exchange, DPoP/mTLS và RAR chỉ được dùng khi provider hỗ trợ và policy đã rõ.
10. Revocation/introspection có TTL/cache và hành vi lỗi phù hợp với yêu cầu bảo mật.
11. OIDC logout, local session logout và token revocation được xử lý như các hoạt động riêng.
12. Hệ thống legacy được tích hợp qua ranh giới tin cậy; không chuyển token/credential không kiểm soát hoặc nâng quyền khi ánh xạ.
13. Có inventory, audit, key/secret rotation, kiểm thử bảo mật và kế hoạch decommission flow cũ.

OAuth 2.0 core cung cấp framework ủy quyền; các RFC extension bổ sung khả năng bảo vệ request, ràng buộc token, introspection, thu hồi, thiết bị và delegation. OIDC bổ sung lớp xác thực danh tính riêng. Khi lựa chọn đúng đặc tả cho từng nhiệm vụ và tích hợp hệ thống cũ qua ranh giới tin cậy rõ ràng, tổ chức có thể hiện đại hóa quyền truy cập từng bước mà vẫn giữ được khả năng tương thích và kiểm soát rủi ro.
