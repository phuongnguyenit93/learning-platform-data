# Kiểm tra khả năng hỗ trợ SAML hoặc OIDC theo edition

## 1. Mục tiêu và phạm vi

Sonatype Nexus Repository hỗ trợ đăng nhập một lần (Single Sign-On — SSO) thông qua các hệ thống quản lý danh tính bên ngoài. Hai giao thức thường gặp là **SAML 2.0** và **OpenID Connect (OIDC)**. Tuy nhiên, việc một Identity Provider (IdP) hỗ trợ giao thức không có nghĩa mọi edition Nexus đều được phép tích hợp.

Bài học thuộc chương **Xác thực**, tập trung **kiểm tra khả năng hỗ trợ SAML hoặc OIDC theo edition** trước khi thiết kế hoặc thay đổi hệ thống. Người vận hành cần kiểm tra edition/license, deployment model, phiên bản Nexus, tính năng giao thức, cấu hình IdP, ánh xạ claim/group sang role và phương thức xác thực cho CLI/format clients.

Sau bài học, bạn có thể tra ma trận edition; phân biệt mốc OIDC 3.86, custom SSL truststore 3.92 và OIDC Security Management API 3.93; hiểu SAML/OIDC browser flow; xác định khác biệt self-hosted và Cloud; kiểm tra HTTPS, callback/ACS, certificate, claim và external role mapping; chẩn đoán login/authorization; lập kế hoạch thử nghiệm, migration và rollback.

> **Ngày đối chiếu tài liệu:** 30/11/2026. Bài sử dụng ma trận edition và tài liệu SAML/OIDC chính thức của Sonatype tại thời điểm này. Tính khả dụng cuối cùng phụ thuộc subscription/entitlement, deployment, build và cấu hình tenant cụ thể. Nếu instance có hợp đồng riêng hoặc feature flag, xác nhận với quản trị license/Sonatype trước cutover.

## 2. Ma trận hỗ trợ SAML/OIDC theo edition

Theo **Nexus Repository Editions and Feature Availability**, tính năng **SAML 2.0 / OIDC and Single Sign-On** có trong Pro, Pro+ và Enterprise; Community được đánh dấu N/A.

| Edition hiện hành | Self-hosted | Cloud/SaaS | SAML 2.0 SSO | OIDC SSO |
|---|---|---|---|---|
| **Community** | Có | Không | **Không** theo feature matrix | **Không** theo feature matrix |
| **Pro** | Có | Có | Có | Có; OIDC từ 3.86+ |
| **Pro+** | Có | Có | Có | Có; OIDC từ 3.86+ |
| **Enterprise** | Có | Có | Có | Có; kiểm tra tier/tenant |

Nguồn: [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html).

### 2.1. Cách kết luận cho từng môi trường

- **Community self-hosted:** không thiết kế SAML/OIDC như tính năng có sẵn. Đánh giá nâng cấp entitlement lên edition phù hợp hoặc dùng phương thức xác thực khác được hỗ trợ, chẳng hạn local authentication/LDAP theo khả năng của bản.
- **Pro self-hosted:** SAML/OIDC có thể được cấu hình khi version và license đáp ứng.
- **Pro+ hoặc Enterprise:** ma trận hiện tại liệt kê SAML/OIDC; vẫn kiểm tra feature của build và cách quản lý Identity Provider phù hợp deployment.
- **Cloud:** không thực hiện thao tác quản trị Realm self-hosted. Sonatype quản lý service và tenant kết nối IdP qua portal/quy trình Cloud.

Không suy edition chỉ từ giao diện Nexus hoặc từ việc tài khoản có thể login bằng local password. Đọc license/tenant subscription thực tế và xác nhận deployment model.

### 2.2. Ba khái niệm không được gộp chung

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **Protocol support** | Nexus có SAML/OIDC realm | Sản phẩm hiểu luồng xác thực giao thức |
| **Edition entitlement** | Pro/Pro+/Enterprise | Subscription cho phép dùng tính năng |
| **Version/build support** | OIDC mới từ 3.86 | Build chứa implementation và fix cần thiết |

Có đúng protocol nhưng sai edition vẫn không được hỗ trợ; có đúng edition nhưng version quá cũ vẫn không có chức năng hoặc API mới.

## 3. Các mốc phiên bản cần phân biệt

| Mốc Nexus | Tính năng | Cách hiểu |
|---|---|---|
| Trước 3.86 | Chưa có OIDC theo release feature mới | Kiểm tra các phương thức SSO/realm khác đã được edition cấp phép |
| **3.86.0** | **OIDC authentication** được giới thiệu | Tài liệu nêu Nexus Repository Cloud và Nexus Repository Pro từ 3.86 trở lên |
| **3.92.0** | Custom certificate được import vào SSL Certificates để Nexus gọi HTTPS tới OpenID Provider qua truststore | Có trong Cloud và Pro; truststore option cho self-hosted từ 3.92 |
| **3.93.0** | OIDC Configuration REST API cho self-hosted Nexus Pro | Mốc API GET/PUT/DELETE cấu hình OAuth2; **không phải** mốc bắt đầu hỗ trợ OIDC login |
| **3.89.0-09** | SAML login yêu cầu cookie SAML2_AUTH_REQUEST | Reverse proxy/browser flow cần giữ cookie |

Nguồn: [OpenID Connect](https://help.sonatype.com/en/openid-connect.html), [SAML](https://help.sonatype.com/en/saml.html), [Security Management API](https://help.sonatype.com/en/security-management-api.html).

### 3.1. OIDC UI và OIDC API có mốc khác nhau

OIDC được công bố **New in 3.86.0**. Trang Security Management API ghi OIDC endpoints cho self-hosted **New in 3.93.0**:

~~~text
GET    /service/rest/v1/security/oauth2   # đọc OIDC configuration
PUT    /service/rest/v1/security/oauth2   # tạo/cập nhật configuration
DELETE /service/rest/v1/security/oauth2   # xóa configuration
~~~

Do vậy, instance có OIDC UI/realm chưa chắc có đúng REST management endpoints như tài liệu API mới. Mở System → API trên instance để kiểm tra OpenAPI spec thực tế.

## 4. SAML 2.0 và OIDC giải quyết việc gì?

| Thuộc tính | SAML 2.0 | OpenID Connect |
|---|---|---|
| Nền tảng | XML-based federation protocol | Identity layer trên OAuth 2.0 |
| Token/Assertion | SAML Assertion | ID Token (JWT), có thể kèm Access Token |
| Mục đích phổ biến | Enterprise browser SSO | Web/mobile/API-oriented identity ecosystem, browser SSO |
| Thành phần IdP | SAML Identity Provider | OpenID Provider |
| Thành phần phía Nexus | Service Provider | Relying Party / OIDC client |
| Thông tin mapping | SAML attributes/groups | ID Token claims, groups/roles |
| Client registry tooling | Không trực tiếp dùng SAML browser SSO; cần User Token | Không trực tiếp dùng OIDC browser SSO; cần credential/token client phù hợp |

Hai giao thức đều có thể tạo SSO cho Nexus UI và gắn identity/group với role nội bộ. Sự khác biệt về protocol không thay đổi nguyên tắc **Authentication vs Authorization**: IdP xác minh danh tính; Nexus vẫn phải cấp role/privilege để user truy cập repository.

## 5. SAML: phạm vi hỗ trợ và luồng đăng nhập

Trang SAML của Sonatype ghi tính năng chỉ có trong **licensed Nexus Repository entitlements**. Feature matrix hiện tại đánh dấu SAML SSO là N/A ở Community, Available ở Pro, Pro+ và Enterprise.

Nexus triển khai **SAML 2.0 Web Browser SSO Profile**. Tài liệu ghi:

- HTTP-POST là binding mặc định cho sign-on.
- HTTP-Redirect được hỗ trợ cho request tới IdP.
- HTTP-POST được hỗ trợ cho response từ IdP.
- Basic Attribute Profile dùng để lấy thông tin subject/attributes.

### 5.1. Luồng SAML

~~~mermaid
sequenceDiagram
    participant U as User Browser
    participant N as Nexus (SP)
    participant I as SAML Identity Provider
    U->>N: Truy cập Nexus UI
    N-->>U: Chuyển hướng tới IdP
    U->>I: Gửi yêu cầu đăng nhập
    I-->>U: Trang xác thực / MFA
    U->>I: Xác thực thành công
    I-->>U: SAML Response / Assertion
    U->>N: POST ACS response
    N->>N: Xác minh assertion và tạo session
    N-->>U: Nexus UI đã đăng nhập
~~~

Nexus sử dụng assertion để xác định người dùng và thông tin attribute. Role có thể được quản trị viên gán hoặc ánh xạ từ group theo cấu hình. SAML login thành công không tự cấp quyền upload/delete repository.

### 5.2. Edition và điều kiện trước khi cấu hình

1. Xác nhận license thuộc entitlement có SAML.
2. Xác nhận self-hosted/Cloud và cách quản trị IdP tương ứng.
3. Đọc version/build và SAML release notes, đặc biệt nếu từ 3.89.0-09 trở lên.
4. Đảm bảo Nexus truy cập bằng HTTPS với URL công khai ổn định.
5. Lấy metadata/certificate/SSO URL của IdP.
6. Xác định username, email, display name và group attributes.
7. Chuẩn bị external role mapping và tài khoản break-glass/admin theo runbook.

### 5.3. Những điểm cấu hình IdP/Nexus phải khớp

| Giá trị | Bên IdP | Bên Nexus |
|---|---|---|
| Entity ID / Audience | Đăng ký SP entity ID được Nexus cung cấp | SP Entity ID tương ứng |
| ACS URL | Địa chỉ IdP gửi SAML response | Callback URL Nexus expose |
| IdP SSO URL | Endpoint login IdP | Cấu hình IdP connection |
| IdP signing certificate | Dùng để ký response/assertion | Import/cấu hình certificate trust |
| NameID / username attribute | Xác định user duy nhất | Mapping user identity |
| Email/name/group attributes | Attribute IdP gửi | Attribute/role mapping |

Giá trị chính xác phụ thuộc UI và version. Không đoán ACS URL, Entity ID hoặc attribute từ ví dụ của tenant khác; xuất metadata và lấy giá trị từ đúng instance.

### 5.4. SAML và client tooling

SAML cung cấp đăng nhập cho **Nexus UI**. Maven, Docker và npm format clients không thực hiện browser SSO theo SAML. Sonatype hướng dẫn dùng **User Tokens** để các client này xác thực với Nexus.

Do đó SAML UI login pass không chứng minh Maven deploy pass; Docker login không dùng SAML browser cookie; user token cần entitlement phù hợp và phải được cấu hình riêng trong client; revoke IdP access không tự động thu hồi token đã tạo tại Nexus.

### 5.5. SAML cookie từ 3.89.0-09

Từ **3.89.0-09**, SAML authentication yêu cầu cookie SAML2_AUTH_REQUEST để hoàn tất login flow. Nếu reverse proxy, WAF hoặc browser policy làm mất cookie, login có thể thất bại sau khi đã chuyển qua IdP.

Khi debug:

- Xác minh cookie được browser gửi lại ở callback.
- Không cache hoặc strip cookie tại reverse proxy.
- Kiểm tra SameSite/Secure/Path/Domain policy theo HTTPS và host công khai.
- Đối chiếu SAML request/response correlation trong logs mà không ghi assertion/token nhạy cảm.

## 6. OIDC: phạm vi hỗ trợ và luồng đăng nhập

OpenID Connect là lớp xác thực danh tính trên OAuth 2.0. Nexus hoạt động như **Relying Party (RP)**, còn hệ thống danh tính tổ chức (Okta, Keycloak, Microsoft Entra ID/Azure AD hoặc IdP tương thích) là **OpenID Provider (OP)**.

Theo tài liệu Sonatype:

- OIDC được giới thiệu trong Nexus Repository **3.86.0**.
- Hỗ trợ **Nexus Repository Cloud** và **Nexus Repository Pro từ 3.86 trở lên**.
- Feature matrix edition hiện tại đánh dấu SAML/OIDC có trong Pro, Pro+ và Enterprise; Community không có.
- Custom certificate import vào SSL để Nexus gọi HTTPS tới OP được hỗ trợ từ **3.92**; self-hosted truststore option cũng từ 3.92.

### 6.1. Luồng OIDC

~~~mermaid
sequenceDiagram
    participant U as User Browser
    participant N as Nexus RP
    participant O as OpenID Provider
    U->>N: Truy cập tài nguyên bảo vệ
    N-->>U: Redirect authorization endpoint
    U->>O: Đăng nhập / MFA / consent
    O-->>U: Authorization response
    U->>N: Redirect callback với authorization code
    N->>O: Đổi code tại token endpoint
    O-->>N: ID Token + Access Token
    N->>N: Verify token và map claims/groups
    N-->>U: Session Nexus
~~~

Tài liệu Sonatype mô tả Nexus xác minh token, provision local user và map groups/roles từ token sang Nexus Repository roles.

### 6.2. Điều kiện trước khi cấu hình

- Nexus Repository Cloud hoặc self-hosted Nexus Repository Pro/edition entitlement phù hợp.
- OpenID Provider hoạt động và tuân thủ OIDC.
- Administrator access vào cả Nexus và OP.
- Nexus được truy cập qua HTTPS với certificate hợp lệ, được tin cậy.
- Nếu OP dùng CA private/self-signed, import certificate vào SSL Certificates khi build/deployment hỗ trợ truststore option (self-hosted từ 3.92).
- Đối với self-hosted Nexus Pro, cấu hình property OIDC theo tài liệu release.

Ví dụ nexus.properties:

~~~properties
nexus.security.oauth2.enabled=true
nexus.jwt.enabled=true
~~~

Không áp dụng property này vào Community rồi coi đó là cách mở tính năng bị giới hạn theo edition. Cấu hình JVM/property cần restart theo quy trình vận hành và phải được kiểm tra release-specific.

### 6.3. Đăng ký client ở OpenID Provider

Tạo client application dành riêng cho Nexus trong IdP. Các giá trị cần ghi:

| Trường | Ý nghĩa |
|---|---|
| Client ID | Định danh client Nexus tại OP |
| Client Secret | Secret giữa Nexus client và OP; bảo vệ trong secret manager |
| Redirect URI | Callback Nexus; tài liệu nêu dạng https://<nexus-host>/oidc/callback |
| Grant Type | Authorization Code được khuyến nghị; tài liệu cũng nêu Implicit |
| Scopes | openid bắt buộc; profile, email, groups thường dùng cho user/role mapping |
| Issuer URL | Base URL của OpenID Provider |
| Authorization/Token endpoints | Lấy từ OIDC discovery document |
| JWKS URL | Endpoint public signing keys để verify JWT |

Nhiều OP có discovery document tại /.well-known/openid-configuration. Dùng endpoint từ đúng issuer, kiểm tra TLS và không copy endpoint của realm/tenant khác.

### 6.4. Configure Nexus

**Nexus One UI:** Settings → OAuth 2.0.

**Classic UI:** Settings → Security → OAuth 2.0.

Các trường quan trọng:

- Client ID và Client Secret.
- Authorization URL, Token URL, Logout URL.
- JSON Web Key URL.
- Tùy chọn dùng Nexus Repository Truststore nếu OP certificate đã được import.
- Claim Mappings: Username, First Name, Last Name, Email và Groups claim.
- JWT Signature Algorithm, ví dụ RS256 nếu OP ký bằng RSA.

Sau đó đưa **OAuth2 Realm** vào Active Realms. Tài liệu hướng dẫn đặt OAuth2 Realm phía trên Local Authenticating Realm để external authentication được thử trước. Trước khi Save, bảo đảm còn realm/admin path có thể dùng để khắc phục nếu IdP không hoạt động.

## 7. External Role Mapping: SSO không tự sinh quyền

SAML assertion hoặc OIDC ID Token có thể mang group/role claims. Nexus cần map tên group bên IdP sang Nexus role và privileges.

| IdP claim/group | Nexus role | Privilege ví dụ |
|---|---|---|
| nexus-readers | artifact-readers | Read/browse các Group được phép |
| nexus-maven-publishers | maven-publisher | Add/edit Maven Hosted cụ thể |
| nexus-admins | repository-operators | Chỉ quyền quản trị được duyệt |

Tên mapping phải khớp claim/group thực tế, kể cả phân biệt hoa thường nếu cấu hình yêu cầu. Không gán group admin mặc định cho mọi user authenticated.

### 7.1. SAML role mapping

1. Xác định attribute chứa group từ SAML assertion.
2. Kiểm tra giá trị được Nexus đọc trong user/identity details theo release.
3. Tạo external role mapping hoặc gán role theo khả năng cấu hình.
4. Gắn privilege read/publish/admin tối thiểu.
5. Thử user thuộc group và user ngoài group.

### 7.2. OIDC external role mapping

Theo tài liệu OIDC:

1. Mở Settings → Roles.
2. Chọn Create Role.
3. Chọn Type là **External Role Mapping**.
4. Chọn External Source là **OAuth2**.
5. Điền Mapped Role đúng tên group claim từ OP.
6. Chọn Role Name, Applied Privileges và Applied Roles.
7. Save và lặp lại với từng group cần cấp quyền.

OIDC Groups Claim phải được map đúng tên claim OP thực sự gửi. Nếu token chỉ có groups nhưng Nexus cấu hình claim roles, user có thể login thành công mà thiếu quyền.

## 8. Self-hosted và Cloud: trách nhiệm cấu hình khác nhau

| Hạng mục | Self-hosted | Nexus Repository Cloud |
|---|---|---|
| Edition | License/entitlement cài tại instance | Tenant subscription do Sonatype quản lý |
| Realm | Admin vào Settings → Realms để activate/deactivate | Sonatype quản lý realm/service; tenant cấu hình IdP qua portal |
| OIDC configuration | UI hoặc API trên Pro theo version | Cấu hình IdP qua my.sonatype.com theo hướng dẫn Cloud |
| SAML | Cấu hình SP/IdP trong Nexus theo entitlement | Theo Cloud Identity Provider configuration |
| SSL/truststore | Admin quản lý SSL Certificates và Nexus truststore theo version | Quản trị theo khả năng Cloud/portal |
| Upgrade/restart | Do khách hàng vận hành | Sonatype vận hành service |
| Backup/rollback | Admin tổ chức chịu trách nhiệm | Theo mô hình vận hành Cloud |

Không đưa nexus.properties self-hosted vào Cloud runbook. Không yêu cầu Cloud user tự activate Realm nếu Sonatype quản lý phần đó.

## 9. OIDC Configuration REST API và cách kiểm tra edition

Security Management API ghi OIDC endpoints **New in 3.93.0** cho self-hosted Nexus Repository Pro:

| Method | Endpoint | Mục đích |
|---|---|---|
| GET | /service/rest/v1/security/oauth2 | Đọc OIDC configuration |
| PUT | /service/rest/v1/security/oauth2 | Tạo/cập nhật configuration |
| DELETE | /service/rest/v1/security/oauth2 | Xóa configuration |

Đây là endpoint có tác động bảo mật. Không gửi PUT/DELETE trong production chỉ bằng payload ví dụ; xem OpenAPI của instance, bảo vệ client secret và có change approval.

### 9.1. Kiểm tra feature trước khi thay đổi

1. Ghi **full Nexus version/build** từ About/System Information.
2. Xác định edition/license: Community, Pro, Pro+ hay Enterprise.
3. Xác định deployment: self-hosted, SAGE hay Cloud.
4. Đối chiếu bảng edition và giao thức yêu cầu.
5. Với OIDC, xác nhận version tối thiểu 3.86; custom truststore option tối thiểu 3.92; OIDC management API tối thiểu 3.93.
6. Xem UI: OIDC/OAuth 2.0 hoặc SAML có xuất hiện ở khu vực được tài liệu mô tả không.
7. Xem Active Realms/Cloud IdP configuration theo deployment.
8. Nếu edition/entitlement không rõ, xác nhận với Sonatype account/contract owner.

Menu không hiển thị có thể do edition, quyền quản trị, phiên bản hoặc giao diện. Không suy một nguyên nhân duy nhất chỉ từ ảnh chụp UI.

## 10. REST API và quản lý thông tin nhạy cảm

API chỉ nên được gọi bằng account quản trị có scope cần thiết. Ví dụ đọc OIDC config nếu build hỗ trợ:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_ADMIN_USER" \
  -H "Accept: application/json" \
  "https://nexus.example.internal/service/rest/v1/security/oauth2"
~~~

Tùy endpoint/version, response có thể ẩn hoặc không trả lại secret. Không giả định GET là nơi có thể lấy lại Client Secret đã lưu. Lưu secret ban đầu trong secret manager; API output và audit log không được phát tán.

Đối với SAML/OIDC:

- Không ghi SAML assertion, OIDC ID Token, Access Token hoặc Refresh Token vào ticket/log.
- Không paste Client Secret vào shell history hay command line.
- Bảo vệ metadata signing certificate/private key và IdP application secrets.
- Dùng HTTPS và certificate chain đáng tin cậy.
- Giới hạn redirect URI chính xác theo host; không dùng wildcard rộng ngoài yêu cầu tài liệu.
- Tách environment dev/staging/production bằng client registration/secret phù hợp.

## 11. CLI và format clients: SSO chỉ cho browser flow

SAML/OIDC giải quyết đăng nhập tương tác cho Nexus UI. Các format clients như Maven, Docker và npm không dùng SSO browser flow để upload/download trực tiếp.

| Client | Cách xác thực nên kiểm tra |
|---|---|
| Maven/Gradle | User Token hoặc credential method phù hợp trong settings/build secret |
| Docker | Docker Bearer Token flow / user token theo hướng dẫn Docker repository |
| npm | Registry auth token/user token theo client/Nexus config |
| REST automation | User token hoặc service credential được cấp quyền tối thiểu |
| Browser UI | SAML hoặc OIDC SSO tùy edition/version |

User login UI bằng IdP nhưng CI trả 401 không phải bằng chứng SAML/OIDC bị lỗi. Kiểm tra credential dành cho client, User Token entitlement, token realm và role/privilege.

## 12. SSO không tự giải quyết user lifecycle

Sonatype hiện ghi **SCIM không được hỗ trợ trực tiếp** trong Nexus Repository. SSO xác thực user nhưng provisioning/deprovisioning và group membership từ IdP không được tự đồng bộ toàn diện sang Nexus.

Điều này có hệ quả:

- User record OIDC được tạo sau lần xác thực thành công; identity có thể được tạo/liên kết theo flow của realm.
- Group claim mapping có thể điều khiển role, nhưng thay đổi group phải được kiểm chứng với token/session mới.
- Disable account ở IdP không tự đảm bảo thu hồi mọi Nexus User Token đã phát hành.
- External role mapping vẫn cần được cấu hình, duy trì và audit.
- User lifecycle cần manual management hoặc custom API integration được quản trị.

### 12.1. OIDC không dùng LDAP-to-SAML token migration task

Sonatype ghi existing LDAP user accounts không tự động migrate thành OIDC identities. User record OIDC được tạo sau khi xác thực thành công qua OP. **LDAP-to-SAML user token migration task/script không hỗ trợ chuyển User Tokens sang OIDC.**

Nếu chuyển LDAP sang OIDC:

1. Backup database trước khi thay đổi authentication.
2. Cấu hình OIDC trong khi giữ LDAP hoạt động.
3. Thêm OAuth2 Realm và đặt thứ tự đúng theo hướng dẫn.
4. Test một nhóm nhỏ user.
5. Tạo external role mapping cho OIDC groups.
6. Xác minh user record, role và truy cập repository.
7. Người dùng cần token phải login OIDC trước, sau đó tạo token mới hoặc admin tạo qua User Token API.
8. Chỉ remove LDAP Realm sau khi auth và authorization được xác minh.

Không xóa LDAP Realm trước khi có user/admin path OIDC đã thử và backup.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Không thấy SAML/OIDC option | Community edition, thiếu entitlement, quyền admin hoặc version | Kiểm tra license, edition matrix, version/build và deployment |
| OIDC option có nhưng login không hoạt động | Chưa đủ 3.86, chưa bật property self-hosted hoặc realm chưa active | Kiểm tra build, nexus.properties, OAuth2 Realm |
| SAML login redirect loop | ACS/Entity ID, metadata/certificate, cookie hoặc reverse proxy | So IdP metadata, callback URL, SAML2_AUTH_REQUEST cookie và externally visible host |
| OIDC redirect URI mismatch | OP đăng ký sai callback URL | Kiểm tra chính xác /oidc/callback, scheme/host/path |
| OIDC invalid token | Client Secret, issuer, JWKS URL, JWT algorithm, time skew | So discovery document, signing key, token claims và đồng hồ |
| PKIX Path Building Failed | Nexus không trust certificate của OP | Import CA/cert vào SSL Certificates; bật truststore option khi version hỗ trợ |
| User login được nhưng thiếu role | Group claim mapping/external role mapping sai | Kiểm tra claim name/value, case, mapped role và privilege |
| OIDC API 404 | Build trước 3.93 hoặc endpoint chưa có | Phân biệt OIDC UI capability 3.86 với management API 3.93 |
| SAML login lỗi sau upgrade | Cookie yêu cầu từ 3.89.0-09 hoặc reverse proxy strip cookie | Kiểm tra SAML2_AUTH_REQUEST và browser callback |
| CLI vẫn 401 sau SSO | Client không hỗ trợ SAML/OIDC browser SSO | Dùng User Token/credential dành cho format client |
| IdP disabled user nhưng token vẫn dùng | User Token tồn tại độc lập session SSO | Revoke/expire token ở Nexus và rotate CI secret |
| Cloud không có menu Realms/anonymous | Cloud operational model khác self-hosted | Dùng IdP configuration qua my.sonatype.com/support flow |
| SAML/OIDC có ở staging nhưng không có production | Edition/license hoặc build khác nhau | So full build, license, deployment và feature matrix |

### 13.1. Phân loại lỗi theo bước

- **Edition/entitlement:** tính năng không được cấp phép.
- **Version:** build chưa chứa OIDC hoặc API/SSL enhancement cần thiết.
- **Network/TLS:** Nexus không gọi được OP hoặc không tin certificate.
- **Protocol configuration:** metadata, callback, Entity ID, issuer, JWKS, signing algorithm.
- **Claim mapping:** username/email/groups không khớp.
- **Authorization:** external role mapping hoặc Nexus privileges thiếu.
- **Client credential:** Maven/Docker/npm chưa dùng User Token/credential tương thích.
- **Lifecycle:** user/token/group mapping chưa được revoke/sync.

Không giải quyết lỗi auth bằng cách cấp nx-admin cho mọi user hoặc tắt TLS/signature verification.

## 14. Bài thực hành: chọn SAML hay OIDC theo edition

**Bối cảnh:** công ty có hai Nexus instance: Community 3.98 self-hosted cho team thử nghiệm và Pro 3.91 self-hosted cho production. IdP hỗ trợ cả SAML và OIDC. Security muốn dùng SSO và đồng bộ group tới Nexus.

### Nhiệm vụ A — đánh giá khả năng

1. Community 3.98 có được feature matrix cấp SAML/OIDC SSO không?
2. Pro 3.91 có OIDC không?
3. Pro 3.91 có custom certificate truststore option cho outbound OP HTTPS không?
4. Pro 3.91 có OIDC Security Management API không?
5. SAML có dùng được với Pro entitlement không?

### Nhiệm vụ B — đề xuất triển khai

1. Xác nhận production license/edition và quyền Pro.
2. Chọn SAML hoặc OIDC theo IdP, claim/group và yêu cầu vận hành.
3. Nếu chọn OIDC, lên kế hoạch upgrade tới version đáp ứng yêu cầu (OIDC từ 3.86; custom truststore từ 3.92 nếu cần).
4. Đăng ký client/Service Provider ở IdP, bảo vệ secret/certificate.
5. Cấu hình Nexus và Active Realm theo bản self-hosted.
6. Map IdP groups sang Nexus roles/privileges.
7. Kiểm tra UI login, repository read/write và CLI user tokens.
8. Giữ break-glass administrator path, backup và rollback.

### Nhiệm vụ C — phân tích kết quả mẫu

| Kết quả | Diễn giải |
|---|---|
| Community 3.98 không có SAML/OIDC SSO | Phù hợp feature matrix hiện hành: Community N/A |
| Pro 3.91 cấu hình OIDC login bằng UI thành công | Phù hợp OIDC support từ 3.86 |
| Pro 3.91 cần custom private CA truststore | Option custom cert cho outbound OP HTTPS chỉ từ 3.92; cần nâng version nếu use case cần option đó |
| OIDC REST GET/PUT chưa có ở Pro 3.91 | API config có từ 3.93; không phủ nhận OIDC UI support 3.86 |
| User login nhưng không thấy Maven Hosted | Kiểm tra external role mapping/privilege |
| Maven CLI 401 dù UI SSO thành công | CLI cần User Token/credential tương thích |

### Đáp án định hướng

- Community không có SAML/OIDC SSO trong feature matrix hiện hành.
- Pro 3.91 có thể hỗ trợ OIDC vì OIDC xuất hiện từ 3.86.
- Custom certificate truststore option cho kết nối outbound tới OP có từ 3.92, nên 3.91 chưa đạt yêu cầu đó.
- OIDC management REST API có từ 3.93; đây không phải điều kiện bắt buộc để UI OIDC tồn tại.
- SAML được cấp trong licensed Nexus Repository entitlements và ma trận hiện đánh dấu Pro/Pro+/Enterprise.

**Tiêu chí đạt:** người học chọn edition/build đúng, phân biệt ba mốc OIDC, cấu hình SSO test, map group sang role, kiểm tra CLI token và lập kế hoạch rollback không khóa administrator.

## 15. Checklist trước khi bật SAML/OIDC production

- [ ] Edition/license có SAML/OIDC entitlement theo feature matrix.
- [ ] Đã ghi full Nexus version/build và deployment model.
- [ ] Đã phân biệt OIDC login 3.86, custom truststore 3.92 và REST API 3.93.
- [ ] Đã xác định IdP, owner, client/Service Provider registration và callback.
- [ ] HTTPS certificate của Nexus hợp lệ; Nexus trust OP certificate.
- [ ] SAML Entity ID, ACS, metadata, signing certificate và attributes khớp.
- [ ] OIDC issuer, authorization/token/JWKS endpoints, client ID/secret và redirect URI khớp.
- [ ] Scopes/claims username, email, groups được trả đúng.
- [ ] External role mapping cấp đúng least-privilege roles.
- [ ] Active Realms được sắp thứ tự có chủ đích; vẫn giữ admin break-glass.
- [ ] Reverse proxy không làm mất SAML/OIDC cookies hoặc sai host/scheme.
- [ ] UI login và quyền repository read/write được kiểm thử riêng.
- [ ] Maven/Docker/npm/REST clients đã có credential/token phù hợp.
- [ ] User token lifecycle, offboarding, revoke và SCIM limitation có runbook.
- [ ] LDAP-to-OIDC migration không dùng nhầm LDAP-to-SAML token task.
- [ ] Có database/config backup, staging test, rollback và owner phê duyệt.
- [ ] Log/ticket không chứa SAML assertion, ID token, access token, client secret hoặc private key.

## 16. Nguồn tham khảo chính thức

1. [Sonatype — Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html): ma trận SAML/OIDC theo Community, Pro, Pro+ và Enterprise.
2. [Sonatype — SAML](https://help.sonatype.com/en/saml.html): licensed entitlements, SAML 2.0 Web Browser SSO, binding, cookie 3.89.0-09 và user token cho clients.
3. [Sonatype — OpenID Connect](https://help.sonatype.com/en/openid-connect.html): OIDC 3.86, edition/deployment, custom SSL truststore 3.92, prerequisites, claims và realm configuration.
4. [Sonatype — Security Management API](https://help.sonatype.com/en/security-management-api.html): OIDC configuration REST API từ 3.93 cho self-hosted Pro.
5. [Sonatype — Authentication](https://help.sonatype.com/en/authentication.html): realms, authentication sources và SCIM limitation.
6. [Sonatype — Configure Identity Provider](https://help.sonatype.com/en/configure-identity-provider-idp.html): cấu hình IdP cho Cloud.
7. [Sonatype — Migrating from LDAP to OpenID Connect](https://help.sonatype.com/en/migrating-from-ldap-to-openid-connect.html): migration user records, group mapping và giới hạn user-token migration.
8. [Sonatype — 3.86.0–3.86.5 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-86-0-release-notes.html): OIDC được giới thiệu ở 3.86.

**Ghi nhớ:** Ma trận hiện hành đánh dấu Community **không có** SAML/OIDC SSO; Pro, Pro+ và Enterprise **có**. OIDC login bắt đầu từ **3.86** cho Cloud và Pro trở lên; custom truststore cho certificate riêng của OP từ **3.92**; OIDC configuration REST API cho self-hosted Pro từ **3.93**. SAML chỉ có trong licensed entitlements. Sau khi xác nhận edition/version, vẫn phải kiểm tra HTTPS, callback/ACS, claims, external role mapping, quyền repository và credential riêng cho CLI clients.
