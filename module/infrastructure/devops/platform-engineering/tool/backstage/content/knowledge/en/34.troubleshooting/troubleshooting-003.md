# Chẩn đoán đăng nhập thất bại, callback lỗi hoặc sign-in resolver không tìm thấy user

Đăng nhập Backstage là một chuỗi bước phối hợp giữa trình duyệt, identity provider (IdP), auth backend, cấu hình ứng dụng và Software Catalog. Người dùng có thể xác thực thành công ở IdP nhưng vẫn không vào được portal; callback có thể bị từ chối vì redirect URI hoặc cookie; token có thể hợp lệ nhưng sign-in resolver không ánh xạ được danh tính thành một User entity trong Catalog. Vì vậy, thông báo “login failed” chưa đủ để kết luận lỗi nằm ở IdP hay Backstage.

Bài học này thuộc chương **Xử lý sự cố** của module **DEVOPS_BACKSTAGE**. Module xây dựng cổng thông tin lập trình viên với Software Catalog, metadata sở hữu, Software Templates, TechDocs, plugin và tích hợp công cụ DevOps; đồng thời quản lý danh tính và triển khai portal an toàn. Bài này tập trung chẩn đoán luồng sign-in, callback, session và identity resolution, sau đó phục hồi đúng cấu hình hoặc dữ liệu danh tính mà không mở quyền quá rộng hay làm lộ credential.

## 1. Mục tiêu và nguyên tắc chẩn đoán

Sau bài này, người học có thể:

1. Mô tả luồng đăng nhập từ browser qua Backstage auth backend tới IdP và quay lại callback.
2. Phân biệt authentication, sign-in resolution, identity mapping và authorization.
3. Chẩn đoán lỗi redirect URI, callback URL, state/nonce, PKCE, cookie, session và proxy headers.
4. Kiểm tra issuer, audience, signature, JWKS, token expiry, scope và clock skew.
5. Phân tích lỗi sign-in resolver khi không tìm thấy User entity hoặc ánh xạ sai user/group.
6. Thu thập log và trace có ích nhưng không làm lộ access token, refresh token, authorization code, cookie hoặc client secret.
7. Thực hiện thay đổi nhỏ, kiểm thử bằng tài khoản đại diện và xác minh cả login lẫn quyền sau đăng nhập.

**Nguyên tắc:** tách từng giai đoạn và xác định chặng đầu tiên có bằng chứng thất bại. IdP trả về thành công không có nghĩa Backstage đã tạo được session. Backstage tạo được identity không có nghĩa user có quyền với mọi plugin. Một user có thể tồn tại trong Catalog nhưng resolver vẫn chọn sai entity do email, namespace, case hoặc nguồn identity không khớp.

Không giải quyết lỗi đăng nhập bằng cách tắt kiểm tra state/nonce, bỏ xác minh chữ ký token, cho phép mọi user đăng nhập không cần ánh xạ, hoặc cấp quyền admin toàn cục. Những thay đổi đó che lỗi và có thể mở lỗ hổng xác thực/phân quyền.

## 2. Bản đồ luồng sign-in

Một luồng OIDC Authorization Code thường có các bước:

1. Người dùng chọn Sign in tại Backstage.
2. Frontend yêu cầu auth backend bắt đầu đăng nhập với provider đã cấu hình.
3. Backstage tạo state, nonce và PKCE challenge nếu provider/flow hỗ trợ.
4. Browser được chuyển tới authorization endpoint của IdP.
5. Người dùng xác thực và IdP chuyển browser về redirect/callback URI đã đăng ký, kèm authorization code và state.
6. Auth backend xác minh state, đổi code lấy token tại token endpoint.
7. Với OIDC, backend xác minh ID token, issuer, audience, chữ ký, thời hạn và nonce; có thể lấy profile/user claims theo provider.
8. Sign-in resolver ánh xạ danh tính từ provider sang user identity của Backstage.
9. Backend tạo hoặc làm mới session/token của Backstage và browser lưu cookie theo cơ chế cấu hình.
10. Frontend dùng session để gọi API plugin và permission policy quyết định quyền truy cập.

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant F as Backstage Frontend
    participant B as Backstage Auth Backend
    participant I as Identity Provider
    participant C as Software Catalog
    U->>F: Chọn Sign in
    F->>B: Bắt đầu auth provider
    B-->>U: Redirect tới authorization endpoint
    U->>I: Login / consent
    I-->>U: Redirect callback + code + state
    U->>B: Callback
    B->>I: Đổi code lấy token
    I-->>B: ID token / access token
    B->>B: Verify token, state, nonce
    B->>C: Resolve external identity → User entity
    C-->>B: User entity / ownership refs
    B-->>U: Session hoặc auth response
    U->>F: Gọi API với session
~~~

Không phải mọi provider dùng cùng giao thức hoặc cùng callback path. OAuth 2.0 thuần có thể không cung cấp ID token; SAML có assertion và Assertion Consumer Service (ACS); provider plugin có thể bọc callback trong route riêng. Dùng Network tab và cấu hình provider thực tế để xác định route, đừng suy luận callback chỉ từ một ví dụ.

## 3. Phân biệt authentication, identity resolution và authorization

| Giai đoạn | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| Authentication | Người dùng có chứng minh được danh tính với IdP không? | Sai password, MFA thất bại, callback/PKCE lỗi, token không hợp lệ |
| Sign-in resolution | Danh tính bên ngoài tương ứng với User entity nào trong Backstage? | Email không khớp, không tìm thấy entity, nhiều entity cùng email |
| Authorization | User đã đăng nhập được phép làm hành động nào? | 403 khi tạo component, đọc TechDocs riêng tư hoặc chạy template |

Dấu hiệu thường gặp:

- **401 hoặc login loop:** kiểm tra authentication, callback, session và token.
- **Sign-in resolver error:** IdP có thể đã xác thực user nhưng Backstage không thể ánh xạ identity.
- **Đăng nhập được nhưng 403:** kiểm tra authorization, permission policy, group membership và quyền trên resource.
- **Đăng nhập được nhưng owner/group trống:** kiểm tra identity resolver và Catalog relationships; không nhất thiết là authentication thất bại.

Không thay đổi permission policy để chữa lỗi resolver. Resolver cần xác định đúng danh tính; permission cần đánh giá quyền của danh tính đó ở bước sau.

## 4. Triage: thu thập thông tin trước khi sửa

Với mỗi báo cáo, ghi lại:

- Thời điểm xảy ra và múi giờ.
- Môi trường, portal URL, provider và phương thức đăng nhập.
- Người dùng/nhóm bị ảnh hưởng; một user hay tất cả user?
- Browser, network/VPN và region nếu có liên quan.
- Redirect chain, callback URL, HTTP status và request/correlation ID.
- Giai đoạn cuối cùng thành công: mở trang login, IdP login, callback, token exchange, resolver hay gọi API sau login.
- Thay đổi gần nhất: domain, Ingress, base URL, IdP app registration, certificate, secret, resolver, Catalog user entity hoặc group provider.

Không yêu cầu người dùng gửi password, OTP, authorization code, cookie, raw token, refresh token, private key hoặc client secret. HAR và screenshot phải được redaction trước khi đưa vào ticket.

### 4.1. Xác định phạm vi

| Phạm vi | Hướng ưu tiên |
|---|---|
| Tất cả user, tất cả provider | Backend auth plugin, portal base URL, proxy, cookie/session hoặc database dùng chung |
| Tất cả user, một provider | Provider config, IdP app, issuer, certificate, callback registration |
| Một nhóm user | Group/claim mapping, tenant, conditional access hoặc resolver rule |
| Một user | User entity, email/username claim, account linking, duplicate identity |
| Login thành công, API bị 403 | Permission policy và group/ownership sau sign-in |
| Chỉ một browser/network | Cookie policy, third-party cookie, proxy, DNS hoặc clock/client state |

### 4.2. Lập timeline của một lần đăng nhập

Ghi các mốc theo thứ tự:

1. Click Sign in.
2. Browser nhận redirect tới IdP.
3. IdP hoàn tất authentication.
4. Browser nhận callback redirect.
5. Auth backend nhận callback.
6. Token exchange/validation hoàn tất.
7. Resolver chọn User entity.
8. Session được tạo.
9. Frontend gọi API đầu tiên.

Nếu IdP ghi nhận login success nhưng không có callback request tới Backstage, tập trung vào redirect URI, DNS/TLS, browser policy hoặc proxy. Nếu callback tới backend nhưng token exchange lỗi, kiểm tra code, client authentication, PKCE, token endpoint và thời gian. Nếu token hợp lệ nhưng resolver lỗi, chuyển sang Catalog/claim mapping.

## 5. Browser DevTools: kiểm tra redirect và cookie

### 5.1. Network tab

Bật Preserve log, thực hiện một lần đăng nhập và kiểm tra:

- Request bắt đầu auth provider.
- URL authorization endpoint và các query parameter không nhạy cảm.
- Redirect chain và hostname ở từng bước.
- Callback URL, method và HTTP status.
- Request token exchange nếu được log ở backend; browser thường không trực tiếp thực hiện bước này trong server-side flow.
- Response headers Location, Set-Cookie và request cookie có được gửi lại không.
- CORS, CSP hoặc mixed-content error nếu frontend gọi backend khác origin.

Không copy nguyên URL callback có authorization code hoặc state vào ticket. Chỉ lưu hostname, path, status và tên parameter; che giá trị nhạy cảm.

### 5.2. Cookie và session

Sau callback, xem browser có nhận cookie session hay không và request API tiếp theo có gửi cookie đúng không. Kiểm tra thuộc tính:

- **Secure:** cookie chỉ được gửi qua HTTPS.
- **HttpOnly:** JavaScript không đọc được cookie; đây thường là hành vi bảo vệ mong muốn.
- **SameSite:** ảnh hưởng việc cookie được gửi trong ngữ cảnh điều hướng cross-site; cần phù hợp với flow và browser.
- **Domain:** cookie có phạm vi hostname đúng không.
- **Path:** cookie có áp dụng cho API route không.
- **Expiry/Max-Age:** session có hết hạn ngay hoặc clock sai không.

Không hạ SameSite hoặc bỏ Secure theo phản xạ. Trước tiên xác định callback là top-level navigation hay flow khác, hostname frontend/backend có cùng site không, và browser có chặn cookie do policy hay không. Chọn thuộc tính cookie theo kiến trúc và hướng dẫn bảo mật của phiên bản Backstage/provider đang dùng.

### 5.3. Phân biệt cookie không được đặt và cookie không được gửi

- Không có Set-Cookie ở response callback: backend có thể không tạo session, callback lỗi trước bước session hoặc cookie bị cấu hình sai.
- Có Set-Cookie nhưng browser đánh dấu blocked: xem lý do trong DevTools Issues/Network và thuộc tính cookie.
- Cookie đã lưu nhưng request API không gửi: kiểm tra Domain, Path, Secure, SameSite, expiry, origin và browser privacy policy.
- Cookie được gửi nhưng API trả 401: kiểm tra session validation, signing/encryption key, backend replicas có dùng cùng key/config và session store nếu triển khai có dùng.

Đừng yêu cầu người dùng paste giá trị cookie. Chỉ cần trạng thái có/không, thuộc tính và lý do browser block.

## 6. Callback URL, redirect URI và reverse proxy

Một lỗi phổ biến là portal được truy cập bằng HTTPS nhưng backend tự tạo callback URL theo HTTP hoặc hostname nội bộ. IdP so sánh redirect URI với giá trị đã đăng ký và từ chối nếu không khớp theo quy tắc của provider.

### 6.1. So sánh chính xác redirect URI

Đối chiếu bốn giá trị:

1. Public portal origin/path mà browser truy cập.
2. Callback URL mà Backstage auth backend thực sự tạo.
3. Redirect URI được đăng ký trong IdP application.
4. Host/scheme/path mà Ingress/proxy chuyển tới backend.

Các khác biệt dễ gây lỗi:

- http và https.
- Host public và host nội bộ.
- Port mặc định và port tường minh.
- Path prefix hoặc trailing slash.
- Callback path của provider khác nhau.
- Environment staging/prod dùng nhầm client registration.
- URL do proxy tạo từ forwarded headers không đáng tin cậy.

Ví dụ minh họa:

~~~text
Public portal:      https://portal.example.internal
Expected callback:  https://portal.example.internal/api/auth/oidc/handler/frame
Registered URI:     https://portal.example.internal/api/auth/oidc/handler/frame
Actual callback:    http://backstage:7007/api/auth/oidc/handler/frame
~~~

Ở ví dụ này, backend tạo URL nội bộ HTTP thay vì URL công khai HTTPS. Kiểm tra cấu hình base URL và proxy forwarded headers trước khi sửa IdP registration. Đừng đăng ký thêm mọi biến thể URL để “cho chạy”; chỉ giữ URI cần thiết và chính xác.

### 6.2. Backstage base URL và proxy

Cấu hình dưới đây chỉ minh họa trường hợp frontend và backend được công bố cùng origin:

~~~yaml
app:
  baseUrl: https://portal.example.internal

backend:
  baseUrl: https://portal.example.internal
~~~

Nếu frontend/backend dùng hostname khác nhau, hoặc backend nằm sau path prefix, hãy cấu hình theo topology thực tế và phiên bản Backstage. Các biến thể cấu hình có thể khác giữa các thế hệ backend.

Kiểm tra Ingress/proxy:

- TLS termination và scheme gửi tới backend.
- Host header và forwarded host/proto.
- Path rewrite có làm thay đổi callback route không.
- Backend chỉ tin forwarded headers từ proxy tin cậy.
- Không cho client trực tiếp giả mạo X-Forwarded-Host hoặc X-Forwarded-Proto.
- Callback URI ở IdP trùng với URL public mà backend sử dụng.

Không cấu hình backend tin mọi forwarded header từ mọi nguồn. Nếu backend có thể bị truy cập trực tiếp từ mạng không tin cậy, header giả có thể ảnh hưởng URL/redirect được tạo.

### 6.3. Callback route của provider

Provider có thể dùng callback path khác nhau tùy plugin và phiên bản. Lấy đường dẫn từ Network tab của flow, log auth backend đã redacted, tài liệu đúng phiên bản hoặc cấu hình app registration trong IdP.

Kiểm tra route có được mount ở backend và Ingress có chuyển đúng method/path không. 404 thường gợi ý route/path mismatch; 502/503 gợi ý upstream/service; 400 có thể liên quan state, code hoặc validation. Đọc response và backend log trước khi kết luận.

## 7. State, nonce và PKCE

Các tham số bảo vệ flow không phải chi tiết tùy chọn để bỏ qua khi gặp lỗi.

- **State:** liên kết request đăng nhập ban đầu với callback, giúp chống CSRF và callback giả.
- **Nonce:** liên kết ID token với authentication request trong OIDC, giúp chống token replay.
- **PKCE:** ràng buộc authorization code với verifier của client/backend flow, giảm nguy cơ code bị đánh cắp sử dụng lại.
- **Authorization code:** thường ngắn hạn và dùng một lần; không thể giả định retry callback với cùng code sẽ thành công.

### 7.1. Dấu hiệu và hướng kiểm tra

| Lỗi | Nguyên nhân cần kiểm tra |
|---|---|
| State mismatch hoặc missing state | Cookie/session bị mất, nhiều tab, callback sai host, state store không dùng chung hoặc browser chặn cookie |
| Nonce mismatch | ID token thuộc một flow khác, state/session bị lệch, token/provider response không đúng |
| PKCE verifier mismatch | Flow bắt đầu và callback xử lý khác session/instance, code verifier không được giữ đúng |
| Authorization code invalid/used | Callback bị gọi lặp, code hết hạn, code đã đổi thành công ở lần trước |
| Callback replay/retry | Browser refresh callback hoặc proxy/client retry không phù hợp |

Không tắt state, nonce hoặc PKCE để “fix” login. Nếu có nhiều backend replica, xác minh session/state store hoặc cơ chế mã hóa/ký cookie được cấu hình nhất quán giữa các replica. Kiểm tra sticky session chỉ khi kiến trúc flow thực sự phụ thuộc local state; ưu tiên state store dùng chung hoặc cơ chế được provider hỗ trợ thay vì ép mọi request vào một Pod mà không có lý do.

### 7.2. Browser refresh và nhiều tab

Người dùng có thể mở nhiều tab login, refresh callback hoặc quay lại trang callback bằng Back/Forward. Một authorization code dùng một lần có thể đã được đổi ở tab đầu tiên. Khi tái sử dụng, flow sau có thể báo invalid/used code.

Hướng dẫn người dùng đóng các tab login cũ và bắt đầu một flow mới chỉ sau khi đã xác định đây là trường hợp callback replay. Không yêu cầu người dùng xóa toàn bộ browser data nếu chỉ một session bị lỗi; thao tác đó có thể làm mất trạng thái làm việc khác.

## 8. OIDC/OAuth: issuer, audience, chữ ký và JWKS

Khi callback tới được backend nhưng token validation thất bại, kiểm tra token metadata và provider configuration. Không log hoặc gửi raw JWT vào ticket công khai; JWT có thể chứa thông tin nhận dạng và bearer capability.

### 8.1. Issuer

Issuer trong token phải khớp issuer mà provider/backend tin cậy, theo quy tắc chuẩn hóa của IdP. Kiểm tra:

- Issuer URL trong discovery document.
- iss claim của token.
- Tenant/realm/organization đúng.
- Environment không dùng nhầm IdP app hoặc tenant.
- Discovery endpoint và TLS chain truy cập được từ backend.

Một số IdP có issuer riêng cho từng tenant/realm. Không tự bỏ qua kiểm tra issuer vì hai URL “trông gần giống nhau”.

### 8.2. Audience và authorized party

- aud xác định client/resource mà token được phát hành cho.
- azp có thể xác định authorized party trong một số ID token nhiều audience.
- Access token audience có thể khác ID token audience.

Kiểm tra token loại nào đang được dùng ở bước nào. Không dùng access token của API khác thay cho ID token chỉ vì token còn hạn. Đừng nới audience thành wildcard để xử lý mismatch.

### 8.3. Signature, algorithm và JWKS

Backend xác minh chữ ký dựa trên key được công bố qua JWKS/discovery hoặc cấu hình tin cậy của provider. Khi lỗi:

- Kiểm tra kid trong header token có key tương ứng trong JWKS không.
- Kiểm tra backend có truy cập được JWKS endpoint không.
- Kiểm tra proxy/cache có giữ JWKS cũ sau key rotation không.
- Kiểm tra thuật toán ký được cho phép và provider thực sự sử dụng.
- Kiểm tra certificate/key rollover và thời gian hiệu lực.
- Kiểm tra nhiều replica có cache key set khác nhau không.

Không tắt signature validation hoặc cho phép thuật toán yếu để khắc phục. Nếu IdP vừa rotate signing key, xác minh discovery/JWKS và refresh key cache theo cơ chế thư viện hỗ trợ; tránh flush mọi cache hoặc restart toàn bộ hệ thống khi chưa xác định phạm vi.

### 8.4. Token expiry và clock skew

Kiểm tra exp, iat, nbf và clock của node/container/IdP. Clock lệch có thể làm token bị coi là chưa có hiệu lực hoặc đã hết hạn. Dùng NTP/time synchronization ở hạ tầng; chỉ cấu hình clock tolerance theo hướng dẫn bảo mật và mức lệch đã đo được.

Không kéo dài token lifetime vô hạn hoặc bỏ kiểm tra expiry để giảm lỗi. Nếu token hết hạn do flow kéo dài, xử lý latency, user interaction hoặc refresh/session behavior.

### 8.5. OAuth 2.0 không đồng nghĩa OIDC

OAuth 2.0 tập trung vào authorization; không phải mọi OAuth provider đều cấp ID token hoặc đảm bảo profile claim theo chuẩn OIDC. Nếu cần xác định user, provider có thể cần userinfo endpoint hoặc API profile riêng và scope tương ứng.

Kiểm tra provider thực tế cung cấp loại token và claim nào. Không giả định mọi access token là JWT hoặc có thể decode để tin cậy identity; opaque token cần introspection hoặc profile API theo provider contract.

## 9. SAML: ACS, Entity ID và signing certificate

Nếu Backstage dùng SAML provider hoặc một lớp broker chuyển SAML thành OIDC, các điểm kiểm tra khác với OIDC thuần:

- Service Provider Entity ID / Audience.
- Assertion Consumer Service (ACS) URL.
- IdP metadata và Single Sign-On URL.
- Signing certificate và thời hạn.
- Assertion signature và issuer.
- NameID format và attribute mapping.
- RelayState và request correlation.
- Clock skew và assertion validity window.
- Audience restriction và recipient/destination.

ACS URL phải trùng với endpoint mà IdP gửi assertion. Reverse proxy có thể khiến ứng dụng tạo ACS URL nội bộ sai host/scheme. Kiểm tra metadata thực tế, cấu hình SP/IdP và log đã redacted.

Không chấp nhận assertion unsigned hoặc bỏ kiểm tra audience/recipient để chữa lỗi. Khi certificate sắp hết hạn, triển khai rollover theo overlap được IdP/SP hỗ trợ và xác minh cả hai phía đã tin key mới trước khi ngừng key cũ.

Nếu SAML được chuyển đổi qua identity broker, cần xác định lỗi phát sinh ở SAML IdP, broker hay OIDC provider mà Backstage thực sự gọi.

## 10. Sign-in resolver: từ external identity tới User entity

Đây là điểm thường gây nhầm lẫn: IdP xác thực user thành công nhưng Backstage không tìm được danh tính nội bộ để tạo user identity.

Resolver thường đọc một hoặc nhiều claim từ provider, sau đó tìm hoặc xác định User entity trong Software Catalog. Các thuộc tính thường được dùng gồm:

- Username hoặc immutable subject identifier.
- Email/profile email.
- Display name.
- Provider account ID.
- Group/organization membership.
- Claim riêng của tenant hoặc directory.

Một User entity trong Catalog có thể có dạng:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: linh.nguyen
spec:
  profile:
    displayName: Linh Nguyen
    email: linh.nguyen@example.internal
  memberOf:
    - platform-engineering
~~~

Đây là ví dụ entity; schema và quy tắc định danh phải theo catalog model của portal. metadata.name thường được dùng trong entity reference, còn email/profile và group relationship có thể là thuộc tính dùng để tìm hoặc cấp ownership.

### 10.1. Resolver theo username

Nếu resolver dùng username:

- Claim username có thực sự tồn tại không?
- Claim có thay đổi theo tenant/domain không?
- Case normalization có nhất quán không?
- User entity name có đúng namespace không?
- Username có thể tái sử dụng hoặc đổi theo thời gian không?

Không giả định preferred_username, upn, login hoặc claim tương tự luôn có ở mọi IdP. Xem token/profile schema được provider trả về, nhưng chỉ ghi tên claim và giá trị đã pseudonymize.

### 10.2. Resolver theo email

Nếu resolver tìm User entity theo email:

- Claim email có được cấp không?
- Scope/profile API có trả email không?
- Email có được IdP đánh dấu verified không?
- Catalog entity có email tương ứng không?
- Email có khác chữ hoa/thường hoặc alias không?
- User có nhiều địa chỉ hoặc email đã đổi không?
- Có nhiều User entity cùng email không?

Không dùng email chưa xác minh làm bằng chứng duy nhất để tự động liên kết tài khoản nhạy cảm. Email có thể thay đổi hoặc được tái cấp. Với môi trường yêu cầu bảo đảm identity mạnh, ưu tiên immutable subject/provider ID hoặc mapping đã được quản trị và kiểm chứng.

### 10.3. Resolver không tìm thấy User entity

Khi resolver báo không tìm thấy user:

1. Xác nhận authentication và token validation đã thành công.
2. Xác định resolver thực tế được cấu hình cho provider/environment.
3. Xác định claim đầu vào mà resolver sử dụng.
4. Kiểm tra User entity có tồn tại trong Catalog không.
5. Kiểm tra namespace, entity name, email và profile mapping.
6. Kiểm tra catalog processing error hoặc entity bị loại khỏi catalog.
7. Kiểm tra provider/user/group ingestion và thời điểm refresh.
8. Sửa nguồn mapping hoặc entity theo quy trình quản trị danh tính, sau đó thử lại bằng tài khoản đại diện.

Không tạo User entity ngẫu nhiên chỉ để làm lỗi biến mất. Entity phải gắn với nguồn danh tính có thẩm quyền và owner phù hợp.

### 10.4. Nhiều entity cùng khớp

Nếu resolver tìm theo email hoặc thuộc tính không duy nhất, có thể gặp nhiều User entity cùng khớp. Chọn entity đầu tiên trong kết quả hoặc fallback tùy tiện có thể gắn sai ownership và quyền.

Cần:

- Xác định quy tắc uniqueness.
- Dọn duplicate theo quy trình Catalog governance.
- Chọn immutable provider subject hoặc mapping rõ ràng nếu có thể.
- Kiểm thử tình huống không tìm thấy, một kết quả và nhiều kết quả.
- Ghi audit cho thay đổi resolver/mapping.

### 10.5. User entity tồn tại nhưng identity vẫn sai

Có thể resolver trả về một entity hợp lệ nhưng không phải entity của người đang đăng nhập. Kiểm tra:

- Provider account ID được map tới user nào.
- Username/email claim có collision không.
- Namespace mặc định có đúng không.
- Account linking có được cho phép và kiểm soát không.
- Resolver có fallback sang một claim yếu hơn không.
- Ownership entity refs có được tạo từ membership đúng không.

Không tự động liên kết hai account chỉ vì display name giống nhau. Dùng nguồn định danh có thẩm quyền và quy trình xác minh phù hợp.

## 11. Group membership và ownership

Sau khi user được resolve, Backstage có thể dùng group/ownership relationships để hiển thị owner, lọc dữ liệu hoặc đánh giá quyền. Đây là lớp dữ liệu riêng với xác thực.

Kiểm tra:

- IdP có phát group claim không?
- Group claim có bị giới hạn số lượng hoặc trả dạng overage/reference không?
- Catalog có Group entity tương ứng không?
- Group name/namespace có đúng không?
- User entity có quan hệ memberOf phù hợp không?
- Group provider có ingest và refresh thành công không?
- Resolver có trả ownership entity refs đúng không?

Một số IdP không đưa toàn bộ group vào token khi user thuộc nhiều group; thay vào đó cần gọi API hoặc dùng group provider. Kiểm tra cách provider thực tế biểu diễn membership, không giả định token luôn có danh sách đầy đủ.

Không lấy group name do client gửi làm quyền. Group membership phải đến từ IdP/catalog source đáng tin cậy, và authorization policy phải kiểm tra resource/action phù hợp.

## 12. Cấu hình provider và resolver trong Backstage

Cấu hình provider thay đổi theo loại IdP, plugin và thế hệ backend. Đọc tài liệu đúng phiên bản đang triển khai và so sánh cấu hình đã render với cấu hình mong muốn.

Một cấu hình OIDC mang tính khái niệm có thể có các trường:

~~~yaml
auth:
  environment: production
  providers:
    oidc:
      production:
        metadataUrl: https://id.example.internal/.well-known/openid-configuration
        clientId: backstage-portal
        clientSecret: AUTH_OIDC_CLIENT_SECRET
        callbackUrl: https://portal.example.internal/api/auth/oidc/handler/frame
        signIn:
          resolvers:
            - resolver: emailMatchingUserEntityProfileEmail
~~~

Tên provider, cấu trúc resolver, metadata field và callback route phải được xác minh theo package/version thực tế. Đoạn trên chỉ minh họa những thành phần thường cần đối chiếu, không phải file cấu hình có thể sao chép nguyên trạng cho mọi Backstage deployment.

### 12.1. Kiểm tra cấu hình đã render

Đối chiếu:

- Provider key mà frontend chọn có trùng backend provider không?
- Environment key có đúng môi trường không?
- Client ID có khớp app registration không?
- Secret reference có được resolve không, và Pod có quyền đọc không?
- Metadata/discovery URL có truy cập được từ backend không?
- Callback URL có đúng public host/scheme/path không?
- Resolver được cấu hình ở đúng provider/environment không?
- Catalog user/group entity đã được ingest trước khi mở sign-in chưa?

Không in toàn bộ config có chứa secret vào log hoặc terminal output. Dùng config validation/secret metadata và redacted diff.

### 12.2. Không có resolver hoặc resolver fallback quá rộng

Nếu provider xác thực được user nhưng không có sign-in resolver phù hợp, Backstage có thể không tạo được user identity như mong muốn. Resolver fallback quá rộng cũng nguy hiểm nếu cho phép đăng nhập mà không ánh xạ user theo quy tắc rõ ràng.

Cần quy định rõ:

- Ai được phép sign-in.
- Claim nào là nguồn identity có thẩm quyền.
- User entity nào tương ứng với claim đó.
- Hành vi khi user không tồn tại.
- Hành vi khi có duplicate hoặc ambiguous match.
- Cách xử lý user bị disable/offboard.
- Cách đồng bộ group membership.

Không bật chế độ guest hoặc allow-all như cách chữa resolver production trừ khi portal được thiết kế công khai và rủi ro đã được phê duyệt. Guest identity không tương đương danh tính cá nhân và không nên nhận quyền theo user thật.

## 13. Kiểm tra IdP application và directory

### 13.1. App registration

Kiểm tra ở IdP:

- Client/application ID đúng environment.
- Redirect URI đúng tuyệt đối.
- Grant/response type phù hợp với flow.
- Client authentication method và secret/certificate còn hiệu lực.
- Allowed scopes và consent.
- Tenant/organization restriction.
- Logout/callback URI nếu có sử dụng.
- Conditional access/MFA policy.

Không gửi client secret qua chat hoặc ticket. Nếu nghi secret bị lộ, rotate theo quy trình và cập nhật secret reference; không chỉ sửa config rồi để credential cũ tiếp tục có hiệu lực.

### 13.2. Claims và scopes

Một resolver có thể cần profile email, username hoặc group. Kiểm tra:

- Scope có được yêu cầu và IdP có cấp không?
- Claim có nằm trong ID token, access token hay userinfo response?
- Tên claim có khác giữa tenant/provider không?
- Claim có bị optional hoặc không được phát khi thiếu consent?
- Group overage hoặc pagination có làm thiếu membership không?

Không yêu cầu scope rộng hơn cần thiết. Chỉ thêm scope sau khi xác định trường dữ liệu cần lấy và xác minh chính sách của IdP.

### 13.3. User/group provisioning

Nếu Catalog nhận User/Group từ LDAP, Git provider, directory provider hoặc nguồn khác, kiểm tra:

- Provider job có chạy không?
- Credential đọc directory có quyền cần thiết không?
- Mapping user/group có thay đổi không?
- Entity YAML có parse/validate thành công không?
- Entity ref có đổi do namespace/name normalization không?
- Refresh interval có phù hợp không?
- Có duplicate entity hoặc orphan membership không?

Nếu resolver phụ thuộc Catalog mà provider ingestion đang lỗi, sửa ingestion trước hoặc dùng quy trình provisioning đã được quản trị. Không tự tạo bản sao User entity cho từng lần đăng nhập.

## 14. Kiểm tra backend và nhiều replica

Khi một số lần login thành công, một số lần thất bại, hãy xem xét sự khác biệt giữa backend replicas:

- Các replica có cùng image/version và provider config không?
- Secret/key dùng để ký hoặc mã hóa session có đồng nhất không?
- State/nonce/PKCE verifier có được lưu ở nơi mọi replica truy cập được không?
- Có sticky session hoặc session store dùng chung theo thiết kế không?
- Clock của node/container có đồng bộ không?
- Có Pod nào chưa nhận config/secret revision mới không?
- Load balancer có route callback tới một backend khác với backend khởi tạo flow không?

Lệnh đọc trạng thái Kubernetes minh họa:

~~~bash
kubectl -n backstage get pods -l app=backstage -o wide
kubectl -n backstage get deployment backstage -o yaml
kubectl -n backstage describe service backstage
kubectl -n backstage get endpointslices
kubectl -n backstage get events --sort-by=.lastTimestamp
kubectl -n backstage logs deployment/backstage --all-containers=true --since=20m --prefix
~~~

Tên label, namespace và Deployment cần thay theo cluster thực tế. Trước khi restart hoặc rollout, lưu log, events, image digest, config revision và thời điểm lỗi.

Nếu backend dùng key mã hóa session/cookie, mọi replica cần cấu hình tương thích theo yêu cầu của phiên bản đang chạy. Không tạo key mới riêng cho từng Pod nếu session phải được xác thực ở bất kỳ replica nào. Việc rotate key cần có kế hoạch overlap/rollout để không vô hiệu hóa mọi session bất ngờ.

## 15. Log và observability an toàn cho auth flow

Log hữu ích nên ghi metadata vừa đủ để ghép luồng:

- Provider và environment.
- Request/correlation ID.
- Auth phase: start, callback, token exchange, validation, resolver, session.
- Error category/code và HTTP status.
- Issuer/tenant identifier đã được phép ghi.
- Claim name được dùng; giá trị có thể pseudonymize.
- User entity ref sau khi đã xác định và được phép ghi.
- Thời gian từng bước và dependency latency.
- Resolver outcome: matched, not found, ambiguous, disabled.

Không ghi:

- Password, OTP, MFA recovery code.
- Authorization code.
- Raw ID/access/refresh token.
- Session cookie hoặc CSRF/state secret.
- Client secret/private key.
- Full SAML assertion.
- Raw profile/claim chứa PII không cần thiết.

### 15.1. Metric đề xuất

| Metric | Mục đích |
|---|---|
| Sign-in attempts | Theo dõi số lần bắt đầu login |
| Callback success/failure | Phát hiện lỗi callback |
| Token exchange latency/error | Phân biệt IdP/network với resolver |
| Token validation failure by category | Issuer/audience/signature/expiry |
| Resolver matched/not-found/ambiguous | Phát hiện Catalog mapping |
| Session creation/refresh failure | Cookie/session backend |
| Login success by provider/environment | Phát hiện provider cụ thể |
| 401/403 after sign-in | Phân biệt auth và permission |
| IdP/JWKS/discovery availability | Theo dõi dependency auth |

Tránh metric label có user ID, email, token hoặc giá trị claim không giới hạn; chúng tạo rủi ro riêng tư và cardinality cao. Dùng provider, environment, error category và release version.

### 15.2. Trace một login

Một trace lý tưởng liên kết:

- Browser start request.
- Auth backend callback.
- Token endpoint request.
- JWKS/discovery fetch nếu xảy ra.
- Resolver/catalog lookup.
- Session creation.
- API request đầu tiên.

Nếu IdP không hỗ trợ trace context, ghi request ID phía backend và timestamp/IdP event correlation ID theo cách an toàn. Không giả định mọi hệ thống ngoài chia sẻ cùng trace.

## 16. Quy trình xử lý theo loại lỗi

### Trường hợp A — Redirect URI mismatch

1. Lấy callback URL thực tế từ browser/backend log đã redacted.
2. So sánh với callback URI trong IdP app registration.
3. Kiểm tra base URL và forwarded headers.
4. Kiểm tra host/scheme/path rewrite tại Ingress.
5. Sửa một phía có bằng chứng sai; không thêm wildcard redirect.
6. Thử login từ browser mới và xác nhận callback thành công.

### Trường hợp B — Callback tới backend nhưng state/nonce/PKCE lỗi

1. Xác định flow bắt đầu ở provider/environment nào.
2. Kiểm tra cookie/session và browser có chặn cookie không.
3. Kiểm tra nhiều replica có chia sẻ state/session/key theo thiết kế không.
4. Kiểm tra callback bị gọi lại hoặc authorization code đã dùng chưa.
5. Kiểm tra clock và proxy route.
6. Khởi tạo flow mới sau khi đã loại bỏ nguyên nhân; không tắt state/nonce/PKCE.

### Trường hợp C — Token validation thất bại

1. Xác định token type: ID token, access token hay opaque token.
2. Kiểm tra issuer, audience, expiry và authorized party.
3. Kiểm tra JWKS/discovery reachability và key rotation.
4. Kiểm tra thuật toán, signature và clock skew.
5. Đối chiếu IdP app/tenant đúng environment.
6. Chỉ điều chỉnh trust configuration sau khi xác minh metadata chính thức.

### Trường hợp D — Resolver không tìm thấy user

1. Xác nhận token/profile validation pass.
2. Xác định resolver và claim đầu vào.
3. Kiểm tra claim có được cấp đúng scope.
4. Tìm User entity theo nguồn dữ liệu có thẩm quyền.
5. Kiểm tra entity ref, namespace, email/username và Catalog processing.
6. Kiểm tra duplicate/ambiguous match.
7. Sửa mapping hoặc ingestion, rồi thử bằng user đại diện.

### Trường hợp E — Login thành công nhưng 403

1. Xác nhận user entity và identity refs.
2. Kiểm tra permission decision của action/resource.
3. Kiểm tra group membership và owner relationship.
4. Kiểm tra policy rule và plugin resource reference.
5. Sửa quyền tối thiểu; kiểm thử cả user được phép và không được phép.

## 17. Phục hồi an toàn và thứ tự thay đổi

Một lần phục hồi nên có kế hoạch:

1. **Contain:** nếu nhiều user không login được, xác định có thể dùng provider dự phòng đã được phê duyệt hay không; không mở guest/allow-all.
2. **Preserve:** lưu log, request ID, IdP event ID, image digest và config revision.
3. **Classify:** chọn lỗi redirect, callback/state, token validation, resolver, session hay authorization.
4. **Change:** chỉ sửa cấu hình hoặc mapping đã có bằng chứng sai.
5. **Test:** thử với một user đại diện, một user không thuộc nhóm được phép và một user có group membership cần thiết.
6. **Verify:** kiểm tra session, API Catalog, trang plugin và quyền sau login.
7. **Observe:** theo dõi tỷ lệ login, callback, resolver và 401/403.
8. **Document:** ghi thay đổi, người thực hiện, thời điểm, kết quả và rủi ro còn lại.

### 17.1. Khi nào rollback cấu hình?

Rollback config phù hợp khi revision mới gây lỗi và revision cũ vẫn tương thích với IdP, domain, certificate, key và user mapping hiện tại. Nếu IdP đã rotate signing certificate hoặc secret cũ đã revoke, không khôi phục credential đã bị thu hồi chỉ để làm config cũ chạy lại. Tạo recovery revision dùng endpoint/key/secret đang active và tương thích với backend.

### 17.2. Không rollback mọi thứ cùng lúc

Nếu đồng thời thay callback URL, cookie policy, resolver và group mapping, sẽ khó biết thay đổi nào giải quyết sự cố và có thể tạo lỗi quyền mới. Thực hiện từng thay đổi có thể quan sát, trừ khi có một recovery procedure đã được kiểm thử yêu cầu cập nhật nguyên tử.

## 18. Kịch bản thực hành

### Kịch bản A — IdP login thành công nhưng callback báo redirect mismatch

**Triệu chứng:** người dùng xác thực và hoàn thành MFA ở IdP; sau đó nhận thông báo redirect URI không hợp lệ.

**Nhiệm vụ:**

1. Thu thập callback host/scheme/path đã redacted.
2. So sánh callback thực tế, Backstage base URL và URI đăng ký.
3. Kiểm tra forwarded host/proto và Ingress rewrite.
4. Đề xuất thay đổi nhỏ nhất.
5. Xác minh login sau thay đổi.

**Kết quả cần có:** chỉ ra giá trị sai và bằng chứng callback URI đã khớp; không dùng wildcard redirect.

### Kịch bản B — Chỉ một nhóm user bị resolver not found

**Triệu chứng:** nhân viên Platform đăng nhập được; nhân viên một nhóm mới chuyển tenant thì resolver báo không tìm thấy User entity.

**Nhiệm vụ:**

1. Xác định claim username/email/subject của hai nhóm (chỉ dùng dữ liệu đã pseudonymized).
2. Kiểm tra scope và profile response của IdP.
3. Kiểm tra Catalog user entities và namespace.
4. Kiểm tra provider ingestion/group sync.
5. Xác định có duplicate email hoặc username collision không.
6. Đề xuất mapping có nguồn định danh có thẩm quyền.

**Kết quả cần có:** resolver match đúng user, không liên kết theo display name và không tạo user trùng.

### Kịch bản C — Login được nhưng gọi Scaffolder trả 403

**Triệu chứng:** người dùng đăng nhập và xem Catalog được, nhưng tạo component qua template bị từ chối.

**Nhiệm vụ:**

1. Phân biệt authentication đã thành công hay chưa.
2. Xác định API/action trả 403.
3. Kiểm tra user entity, group membership, ownership và permission policy.
4. So sánh user có quyền và user không có quyền.
5. Sửa policy ở đúng resource/action và kiểm thử âm.

**Kết quả cần có:** user được phép tạo component; user ngoài nhóm vẫn bị từ chối.

### Kịch bản D — Một số Pod chấp nhận callback, một số Pod báo state mismatch

**Triệu chứng:** login không ổn định sau khi scale backend từ hai lên bốn replica.

**Nhiệm vụ:**

1. So sánh image/config/key revision của các Pod.
2. Xác định state/nonce/PKCE verifier được lưu ở đâu.
3. Kiểm tra session cookie signing/encryption key và session store.
4. Đối chiếu callback request với Pod nhận callback.
5. Đề xuất giải pháp state/session nhất quán.

**Kết quả cần có:** giải thích được sự khác nhau giữa replica và xác nhận flow hoạt động ổn định qua load balancer.

### Kịch bản E — OIDC signing key được rotate

**Triệu chứng:** sau khi IdP rotate signing key, một số backend replica báo không tìm thấy kid trong JWKS.

**Nhiệm vụ:**

1. Kiểm tra discovery/JWKS từ đúng network của backend.
2. So sánh key set và cache giữa replica.
3. Xác minh token issuer, kid và thuật toán.
4. Làm mới key cache theo cơ chế thư viện hỗ trợ.
5. Xác minh token mới được kiểm tra chữ ký thành công mà không tắt signature validation.

**Kết quả cần có:** các replica nhận được key set hiện hành và không còn lỗi xác minh chữ ký.

## 19. Checklist nghiệm thu đăng nhập

### Flow và callback

- [ ] Provider/environment đúng.
- [ ] Redirect URI thực tế khớp app registration.
- [ ] Public base URL, scheme, host và path đúng.
- [ ] Ingress forwarded headers chỉ được tin từ proxy phù hợp.
- [ ] State, nonce và PKCE được giữ và xác minh.
- [ ] Authorization code không bị retry/replay.
- [ ] Callback route được mount và chuyển đúng backend.

### Token và session

- [ ] Issuer, audience/authorized party và token type đúng.
- [ ] Signature, algorithm và JWKS được xác minh.
- [ ] Token expiry và clock đồng bộ.
- [ ] Cookie Secure/HttpOnly/SameSite/Domain/Path phù hợp.
- [ ] Backend replicas có key/session state tương thích.
- [ ] Không có raw token/cookie/secret trong log.

### Identity resolution

- [ ] Resolver được cấu hình cho đúng provider/environment.
- [ ] Claim đầu vào có thật và đúng scope.
- [ ] User entity tồn tại trong Catalog.
- [ ] Namespace/name/email/username mapping nhất quán.
- [ ] Không có ambiguous hoặc duplicate identity.
- [ ] Group membership và ownership refs đúng nguồn.
- [ ] User không tồn tại bị từ chối theo policy đã định.

### Authorization và vận hành

- [ ] Authentication và authorization được kiểm tra riêng.
- [ ] User được phép và không được phép có kết quả đúng.
- [ ] Permission không bị mở rộng quá mức để chữa lỗi login.
- [ ] Dashboard có callback/resolver/session metrics.
- [ ] Có runbook, owner và phương án recovery.
- [ ] Có kiểm tra sau phục hồi qua các plugin đại diện.

## 20. Mẫu ghi nhận incident auth

~~~text
Incident ID:
Environment / portal URL:
Provider / tenant:
Start time / detected time:
Affected users / groups:
Browser / network / region:
Auth phase last succeeded:
  - Sign-in start:
  - IdP authentication:
  - Callback:
  - Token exchange/validation:
  - Sign-in resolver:
  - Session creation:
  - First API request:
HTTP status / error category:
Callback host/path (values redacted):
Request ID / IdP event correlation ID:
Issuer / audience metadata (no raw token):
Resolver name / claim key (claim value pseudonymized):
Catalog User entity ref (if known):
Backend pod / image / config revision:
Evidence:
Recent changes:
Fact:
Hypothesis:
Recovery action / revision:
Post-recovery verification:
Residual risk / owner:
~~~

Ghi rõ fact và hypothesis riêng. Ví dụ “IdP event báo authentication success” là fact; “proxy làm sai callback scheme” chỉ là hypothesis cho đến khi callback URL thực tế được xác minh. Không đưa raw token, assertion, cookie, authorization code hoặc client secret vào incident record.

## 21. Tiêu chí hoàn thành

Người học hoàn thành bài khi có thể:

- Vẽ và giải thích luồng sign-in từ browser đến IdP, callback, backend và resolver.
- Chỉ ra giai đoạn cuối cùng thành công từ Network tab và log.
- Chẩn đoán redirect URI/callback, state/nonce/PKCE, cookie/session và token validation.
- Phân biệt OIDC, OAuth 2.0 và SAML ở các điểm cần thiết cho troubleshooting.
- Ánh xạ external identity tới User entity bằng claim có thẩm quyền.
- Xử lý trường hợp user không tồn tại, duplicate hoặc group mapping thiếu.
- Phân biệt resolver failure với authorization 403.
- Thực hiện phục hồi có kiểm soát, không tắt security validation và không làm lộ credential.
- Lưu incident note có bằng chứng, recovery revision và kết quả xác minh.

## 22. Ghi nhớ

Đăng nhập Backstage là một chuỗi gồm redirect, callback, token validation, sign-in resolver, session và authorization. Hãy xác định giai đoạn cuối cùng thành công, đối chiếu callback URL với proxy/base URL và IdP registration, kiểm tra state/nonce/PKCE, cookie, issuer/audience/signature/JWKS rồi mới điều tra resolver và Catalog identity.

Nếu IdP xác thực thành công nhưng resolver không tìm thấy user, kiểm tra claim có thẩm quyền, User entity, namespace, email/username và group ingestion. Nếu login thành công nhưng API trả 403, điều tra permission policy riêng. Giữ nguyên các kiểm tra bảo mật, không dùng allow-all hoặc admin rộng làm giải pháp, và không ghi raw token/cookie/secret vào log. Chỉ kết luận phục hồi sau khi người dùng đăng nhập, được ánh xạ đúng identity và thực hiện được đúng các thao tác được phép.
