# Tích hợp danh tính tổ chức và đăng nhập thống nhất

> **Chương:** Danh tính và quyền  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Bối cảnh:** Internal Developer Platform (IDP) là một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, yêu cầu compute/network/storage, triển khai qua lộ trình chuẩn và tìm kết quả trong service catalog. Nền tảng phải vừa giảm ma sát đăng nhập vừa bảo vệ quyền thực thi trên tài nguyên tổ chức.

## 1. Bài toán: đăng nhập một lần nhưng quyền phải đúng từng hành động

Một công ty có cổng đăng nhập doanh nghiệp, thư mục nhân sự, nhiều nhóm kỹ thuật và các hệ thống như source control, CI/CD, service catalog, cloud account. Nhóm **billing** muốn mở developer portal, xem dịch vụ do mình phụ trách, tạo môi trường staging, rồi dùng CLI xem tiến trình cấp phát. Họ kỳ vọng không phải tự tạo một mật khẩu thứ hai cho nền tảng.

Một yêu cầu tưởng đơn giản — **“Dùng tài khoản công ty để đăng nhập IDP”** — thực ra có nhiều câu hỏi:

- Làm sao portal tin được người dùng đã xác thực bởi hệ thống danh tính của tổ chức?
- Nếu người đó đổi email, chuyển team hoặc nghỉ việc, service catalog và quyền provisioner phản ánh thế nào?
- Một người đăng nhập thành công có được phép tạo database production hoặc xem tài nguyên của team khác không?
- CLI, API và GitOps automation dùng cơ chế danh tính nào để không chia sẻ mật khẩu hoặc token dài hạn?
- Khi hệ thống SSO lỗi, có thể khôi phục nền tảng bằng kênh được kiểm soát không?
- Làm sao tránh biến tài khoản đăng nhập của nhân viên thành quyền cloud admin mặc định?

**Đăng nhập thống nhất (Single Sign-On, SSO)** giúp người dùng xác thực qua một **nhà cung cấp danh tính tổ chức** thay vì duy trì các kho mật khẩu riêng cho mỗi ứng dụng. Nhưng SSO **không tự giải quyết phân quyền**, không tự rút quyền phiên đã phát khi nhân viên nghỉ việc và không chứng minh mọi API token thuộc đúng audience.

Trong bài này, cần phân biệt hai chữ viết tắt dễ nhầm:

- **Internal Developer Platform (IDP):** sản phẩm nội bộ cung cấp trải nghiệm developer, catalog, template, self-service API và provisioning.
- **Identity Provider (IdP):** hệ thống xác thực người dùng, phát hành danh tính và tín hiệu tổ chức phục vụ ứng dụng.

IDP tích hợp với IdP; chúng không phải cùng một thành phần chỉ vì tên viết tắt gần giống.

### Kết quả mong muốn sau bài học

Người học có thể:

1. Phân biệt authentication, SSO, identity lifecycle, authorization, session và workload identity.
2. Thiết kế trust boundary giữa portal, identity provider, platform API, catalog và provisioner.
3. Giải thích OIDC/OAuth 2.0 và SAML SSO ở mức luồng, chứng chỉ/token và điểm cần kiểm chứng.
4. Chọn mô hình session phù hợp cho browser, CLI và automation mà không phát tán secret.
5. Đồng bộ user/team/role và xử lý joiner–mover–leaver với SCIM/JIT hoặc directory API.
6. Định nghĩa quyền tối thiểu, phân quyền theo team/resource/environment và approval độc lập với đăng nhập.
7. Xây cơ chế quan sát, xử lý lỗi, migration IdP, break-glass và test bảo mật/khả dụng.

## 2. Những khái niệm cần tách bạch

| Khái niệm | Câu hỏi nó trả lời | Ví dụ ở developer platform |
|---|---|---|
| **Authentication (AuthN)** | Người hoặc workload thực sự là ai? | Người dùng đăng nhập bằng tài khoản doanh nghiệp |
| **SSO** | Có thể dùng phiên danh tính chung để vào nhiều ứng dụng không? | Portal chuyển người dùng đến IdP rồi nhận danh tính đã xác thực |
| **Federation** | Hai miền tin cậy trao đổi danh tính theo giao thức nào? | IDP tin một IdP qua OIDC hoặc SAML |
| **Identity lifecycle** | Ai được tạo, cập nhật, vô hiệu hóa và xóa danh tính? | Nhân viên nghỉ việc bị khóa và mất quyền |
| **Authorization (AuthZ)** | Principal đã xác thực được làm gì trên resource nào? | Team owner có thể xem preview hoặc xin cấp storage staging |
| **Role/group mapping** | Tín hiệu tổ chức được dịch thành quyền sản phẩm ra sao? | Nhóm directory `platform-operators` được gán quyền vận hành giới hạn |
| **Session** | Trình duyệt duy trì trạng thái đăng nhập với ứng dụng như thế nào? | Cookie phiên của portal hết hạn hoặc bị thu hồi |
| **Delegation** | Một ứng dụng được phép hành động thay principal tới mức nào? | Portal gọi platform API với quyền và audience phù hợp |
| **Workload identity** | Tiến trình hoặc job tự xác thực như thế nào? | CI runner nhận token federation ngắn hạn để triển khai |
| **Audit identity** | Có thể truy nguyên người/automation ra quyết định không? | Operation ID gắn requester, approver và runner |

**Danh tính không phải quyền.** Việc IdP xác thực user `user-73` và cho biết họ thuộc phòng kỹ thuật chưa cho phép IDP kết luận họ được xóa database. Cần xác thực **đối tượng, hành động, resource, environment và chính sách hiện tại**.

**Service identity trong catalog không phải credential.** `service://billing/invoice-api` là định danh logic của sản phẩm; runtime principal sử dụng để gọi cloud/API phải được phát hành và xác minh theo cơ chế workload identity riêng.

### Một ví dụ giới hạn quyền

Một người thuộc team billing có thể:

- Xem catalog và các runbook đã được phép truy cập.
- Tạo preview hoặc apply thay đổi compute staging trong quota.
- Yêu cầu database production nhưng phải có phê duyệt của người có thẩm quyền.
- Không được tự cấp quyền IAM admin hoặc đọc raw secrets/terraform state vì đã đăng nhập bằng SSO.

Các quy tắc này thuộc **authorization của IDP**, không thuộc riêng giao thức OIDC hay SAML.

## 3. Kiến trúc tích hợp danh tính với IDP

Một kiến trúc thường có bốn lớp: **IdP tổ chức**, **ứng dụng truy cập của developer**, **control plane của nền tảng** và **backend cấp phát tài nguyên**.

~~~mermaid
flowchart TB
    U["Nhân viên / developer"] --> PORTAL["Developer portal / BFF"]
    U --> CLI["Platform CLI"]
    PORTAL --> AUTH["Identity Provider tổ chức"]
    CLI --> AUTH
    PORTAL --> API["Platform API + session/token validation"]
    CLI --> API
    API --> DIRECTORY["Directory/group sync + owner registry"]
    AUTH --> DIRECTORY
    API --> POLICY["Policy engine: resource/action/environment"]
    API --> CATALOG["Service catalog + ownership"]
    API --> OPS["Operation store: request + approver + audit"]
    POLICY --> OPS
    OPS --> RUNNER["Privileged IaC/Cloud runner"]
    RUNNER --> CLOUD["Cloud / Kubernetes / managed service"]
    RUNNER --> INVENTORY["Resource inventory + observed state"]
    INVENTORY --> CATALOG
~~~

**Mỗi mũi tên có trust boundary**:

- Portal không tin trường `email` do browser tự gửi; nó chỉ tin identity được xác thực sau khi kiểm tra kết quả federation.
- Platform API không tin header `X-User` đến từ một client không được bảo vệ hoặc token có issuer/audience không đúng.
- Runner không chạy lệnh cloud admin chỉ vì API request chứa tên service hợp lệ; control plane phải xác thực và phê duyệt quyền.
- Catalog có thể hiển thị metadata, nhưng group membership, permissions và ownership ảnh hưởng bảo mật phải được xác minh từ hệ thống có thẩm quyền.

### Những nguồn sự thật thường cần phân biệt

| Nguồn | Nó sở hữu điều gì? | Không nên dùng thay cho |
|---|---|---|
| Identity provider | Thực tế đăng nhập, user principal, phiên IdP, MFA signals nếu hỗ trợ | Quyết định xóa một resource cụ thể của nền tảng |
| Directory/HR/SCIM | Membership, trạng thái nhân viên, nhóm và thông tin tổ chức | Access token hợp lệ ở thời điểm gọi API |
| Platform identity mapping | Ánh xạ external subject ↔ internal user ID | Credential của người dùng |
| Service catalog | Service, team owner, lifecycle, resource relationships | Khẳng định trực tiếp thành viên nhóm có quyền nếu chưa kiểm chứng |
| Policy/authorization service | Quyết định principal/action/resource/context | Công cụ đăng nhập, password store |
| Operation/audit store | Hành động ai yêu cầu, ai phê duyệt, kết quả | Trạng thái hạ tầng hiện tại từ provider |

Thiết kế tốt **không bắt developer đăng nhập riêng vào Terraform, cloud console hoặc catalog** để thực hiện thao tác chuẩn. Thay vào đó, product API có quyền rõ ràng sẽ vận hành runner với danh tính automation tách biệt.

## 4. Chọn OIDC, OAuth 2.0 hoặc SAML đúng vai trò

**OpenID Connect (OIDC)** là lớp xác thực danh tính trên nền các luồng OAuth 2.0, cho phép ứng dụng nhận thông tin về người dùng đã đăng nhập. **OAuth 2.0** chủ yếu là khung ủy quyền truy cập; bản thân một access token không tự chứng minh ai đang đăng nhập nếu ứng dụng không kiểm tra ngữ nghĩa và audience đúng.

**SAML 2.0** cũng là lựa chọn phổ biến cho SSO doanh nghiệp; nó chuyển các assertion đã ký giữa IdP và Service Provider (SP) theo cấu hình trust riêng. Một tổ chức có thể phải tích hợp SAML cho portal cũ hoặc khi IdP chỉ cung cấp lựa chọn đó.

| Tiêu chí | OIDC | SAML 2.0 |
|---|---|---|
| Định dạng dữ liệu trọng tâm | JWT/JSON và các endpoint giao thức | XML assertions và protocol bindings |
| Ứng dụng web hiện đại | Phổ biến, hỗ trợ browser và API ecosystem | Hỗ trợ tốt SSO trong môi trường doanh nghiệp |
| Token/metadata | ID token, discovery/JWKS, userinfo tùy thiết kế | Metadata và chứng chỉ ký, assertion/attributes |
| Định danh ổn định | Issuer + subject (`iss`, `sub`) | NameID/identifier theo thỏa thuận federation; cần chọn dạng bền vững |
| Quy trình login | Authorization code với PKCE cho client phù hợp | SP-initiated hoặc IdP-initiated theo khả năng |
| Logout/session | Cần thiết kế riêng cho application/IdP sessions | Logout cũng có giới hạn phụ thuộc triển khai |
| API authentication | Cần access token có audience/scope thích hợp | Assertion SAML không phải token API mặc định |
| Thay đổi provider | Cập nhật issuer, discovery, client registration | Cập nhật metadata, trust và certificate |

Đối với portal và các API hiện đại, **OIDC thường là một lựa chọn thuận lợi**, nhưng quyết định phải dựa trên IdP hiện có, yêu cầu doanh nghiệp, khả năng quản trị, ứng dụng sử dụng và threat model. Không tuyên bố SAML không an toàn chỉ vì nó dùng XML; cũng không cho rằng mọi tích hợp OIDC đều an toàn mà không kiểm tra các tham số.

### Những thuật ngữ OIDC quan trọng

- **Relying Party (RP)/Client:** ứng dụng (portal/BFF) muốn xác thực người dùng qua IdP.
- **Authorization endpoint:** nơi browser được điều hướng để đăng nhập/đồng ý theo chính sách.
- **Token endpoint:** nơi trao đổi authorization code lấy token.
- **ID token:** thông tin xác thực về subject đã đăng nhập dành cho client đúng audience.
- **Access token:** dùng để truy cập resource/API đúng audience và quyền được cấp; không coi là ID token.
- **Refresh token:** có thể giúp cấp token mới; là credential nhạy cảm và phải quản lý theo client, rotation và policy.
- **JWKS/discovery:** metadata và public keys giúp kiểm chứng chữ ký/issuer theo cơ chế IdP.
- **Issuer (`iss`), audience (`aud`), subject (`sub`):** các thuộc tính cần được xác minh theo token type và contract.

## 5. OIDC authorization code + PKCE cho developer portal

Một luồng OIDC điển hình cho ứng dụng có browser bắt đầu khi người dùng cần truy cập portal:

~~~mermaid
sequenceDiagram
    participant User as Browser
    participant Portal as Developer Portal/BFF
    participant IdP as Organization IdP
    participant API as Platform API
    User->>Portal: Truy cập trang cần xác thực
    Portal->>Portal: Tạo state, nonce, PKCE verifier/challenge
    Portal-->>User: Redirect đến authorization endpoint
    User->>IdP: Đăng nhập + MFA theo chính sách
    IdP-->>User: Redirect về callback với code + state
    User->>Portal: Callback code + state
    Portal->>Portal: Kiểm tra state/correlation
    Portal->>IdP: Đổi code + PKCE verifier lấy tokens
    IdP-->>Portal: ID token và token response
    Portal->>Portal: Validate issuer, audience, signature, exp, nonce
    Portal-->>User: Thiết lập session cookie có bảo vệ
    User->>Portal: Thực hiện tác vụ trong portal
    Portal->>API: Gọi API bằng danh tính/ủy quyền phù hợp
    API->>API: AuthN + AuthZ cho resource/action
    API-->>Portal: Kết quả operation hoặc lỗi có lý do
    Portal-->>User: Hiển thị kết quả, catalog và trạng thái
~~~

**PKCE** giúp ràng buộc việc trao đổi authorization code với client đã khởi tạo luồng. **state** giúp chống nhầm lẫn request/callback và CSRF trong quá trình đăng nhập; **nonce** hỗ trợ ràng buộc ID token với lần xác thực theo thiết kế OIDC. Chúng có vai trò riêng, không thay thế lẫn nhau.

### Kiểm tra ID token ở RP

RP cần dùng thư viện OIDC được duy trì và xác nhận ít nhất những thuộc tính liên quan:

1. **Issuer:** chỉ chấp nhận IdP/tenant issuer đã được allowlist cho ứng dụng.
2. **Signature và algorithm:** kiểm chứng chữ ký qua key hợp lệ và thuật toán được cho phép; không tin thuật toán do token tự chọn một cách vô điều kiện.
3. **Audience/authorized party:** ID token được cấp cho client phù hợp; nếu có nhiều audience, cần áp dụng quy tắc phù hợp.
4. **Expiration/time:** token còn hạn, `iat`/`nbf` nếu được dùng phải hợp lý với chính sách clock skew.
5. **Nonce:** tương ứng login request đã khởi tạo khi giao thức/flow yêu cầu.
6. **Session correlation:** callback gắn với state, redirect URI và giao dịch đã bắt đầu.
7. **Subject:** lấy internal user mapping từ issuer + subject đã xác thực, không dựa duy nhất vào tên hoặc email.

Đây là checklist khái niệm; các yêu cầu chính xác phụ thuộc client type, response mode, flow, implementation và thư viện chuẩn. Không tự viết JWT verification bằng cách decode base64 rồi tin payload.

### BFF và browser session

Đối với developer portal, kiến trúc **Backend-for-Frontend (BFF)** thường giúp giữ token/refresh token nhạy cảm ở server thay vì cung cấp chúng cho JavaScript chạy trên browser. Browser nhận **session cookie**; backend thực hiện trao đổi token và gọi các API phù hợp.

Cookie có thể sử dụng các thuộc tính như `Secure`, `HttpOnly` và `SameSite` theo nhu cầu điều hướng/SSO, cùng CSRF protection cho các thao tác thay đổi trạng thái. Một cookie HttpOnly **không tự ngăn CSRF**; SameSite cũng có những ngoại lệ và giới hạn tùy điều kiện triển khai. Cần có session timeout, session rotation, logout và bảo vệ XSS phù hợp.

Một SPA dùng PKCE mà không có BFF vẫn có thể là lựa chọn hợp lệ nếu được thiết kế đúng threat model, nhưng phải chú trọng bảo vệ token, lưu trữ, XSS và không dựa vào client-side role checks như cơ chế authorization cuối.

## 6. Cấu hình OIDC: môi trường và ranh giới tin cậy

Một cấu hình giả định của portal, **không có secret hoặc endpoint nhà cung cấp thực**, có thể mô tả:

~~~yaml
# Ví dụ minh họa: chỉ lưu giá trị công khai và reference bí mật
authentication:
  protocol: oidc
  issuer: https://identity.example.org/organizations/company
  clientId: developer-portal
  redirectUris:
    - https://developer.example.org/auth/callback
  postLogoutRedirectUris:
    - https://developer.example.org/
  scopes:
    - openid
    - profile
    - email
  pkce: required
  session:
    idleTimeoutMinutes: 30
    absoluteTimeoutHours: 8
    cookie:
      secure: true
      httpOnly: true
      sameSite: Lax
  clientCredentialRef: secretref://platform/portal/oidc-client
~~~

Các thời gian, URI, clientId và settings ở trên **chỉ là giá trị giả định**, không phải khuyến nghị mặc định cho mọi tổ chức. Tùy browser navigation, SAML/OIDC callback và ứng dụng cross-site, thiết lập cookie cần được kiểm chứng trên môi trường thực. Client credential nếu cần phải được lưu trong kho bí mật với phân quyền và rotation; không điền vào file repo hoặc catalog.

### Những điểm cấu hình dễ sai

| Vấn đề | Điều có thể xảy ra | Kiểm soát |
|---|---|---|
| Redirect URI wildcard quá rộng | Code/token bị đưa tới trang không tin cậy | Allowlist URI chính xác và environment-specific |
| Trust issuer theo tham số client | Chấp nhận token từ tenant giả hoặc không hợp lệ | Ràng buộc issuer/tenant theo cấu hình đã duyệt |
| Không validate audience | API nhận token dành cho ứng dụng khác | Verify aud và scope/permissions của API |
| Dùng email làm primary key | Đổi email, tái sử dụng địa chỉ hoặc alias gây nhầm user | Stable issuer + subject |
| Client secret trong Git | Credentials có thể bị lộ, fork, sao chép | Secret manager + rotation + scan |
| Chấp nhận ID token như API access token | API bỏ qua phân biệt audience và token purpose | Validate đúng token type và resource server contract |
| Không bảo vệ callback | Login CSRF, mix-up, replay hoặc redirect sai | State, nonce, PKCE, issuer and redirect checks |
| Không giới hạn phiên | Phiên ở máy cũ vẫn có quyền lâu | Session expiry, logout, revocation và kiểm tra quyền ở server |
| Tin mọi group claim | Một nhóm sai nguồn trở thành admin | Directory mapping, trust, version và policy |

**Mỗi môi trường có thể cần client registration và redirect URIs riêng.** Không đưa callback thử nghiệm của staging vào production tùy tiện vì quyền/cookie/token boundary có thể bị mở rộng.

## 7. SAML SSO: khi IdP tổ chức dùng assertion và metadata

Một portal hoặc gateway có thể tích hợp SAML 2.0 như **Service Provider (SP)**, tin một tổ chức **Identity Provider (IdP)** qua metadata, certificate và các điều kiện assertion đã cấu hình.

~~~mermaid
sequenceDiagram
    participant Browser
    participant SP as Developer Portal/SP
    participant IdP as Organization SAML IdP
    Browser->>SP: Mở portal
    SP-->>Browser: AuthnRequest / redirect
    Browser->>IdP: Đăng nhập và chính sách MFA
    IdP-->>Browser: SAML Response theo binding
    Browser->>SP: POST assertion tới ACS URL
    SP->>SP: Verify issuer, signature, audience, recipient, InResponseTo, time
    SP-->>Browser: App session cookie
~~~

Mô tả là luồng **SP-initiated** đơn giản hóa; SAML có nhiều binding và lựa chọn triển khai khác. Điểm quan trọng là SP phải kiểm chứng đúng trust và assertion, chứ không chỉ parse XML để lấy email.

### Những kiểm tra thiết yếu

- Chữ ký assertion/response và chứng chỉ được trust, sử dụng đúng vị trí mà cấu hình quy định.
- Issuer chính xác và audience restriction phù hợp entity ID của SP.
- Recipient/ACS URL, destination và `InResponseTo` được xác minh theo luồng đang sử dụng.
- Conditions như `NotBefore`/`NotOnOrAfter` và cơ chế phát hiện replay.
- XML parsing chống nhầm element hoặc signature wrapping; không tự viết parser bảo mật nếu có thư viện đã được kiểm chứng.
- NameID/identifier ổn định và ánh xạ theo tenant/domain rõ ràng.
- Metadata/certificate rotation có quy trình, không để hết hạn làm toàn bộ nhân viên không đăng nhập được.
- SP-initiated và IdP-initiated flow có mức bảo đảm/correlation khác; chọn và hạn chế theo threat model.

Nếu dùng gateway chuyển **SAML authentication thành app session/OIDC** để phục vụ nhiều sản phẩm, cần bảo vệ gateway như một trust boundary quan trọng. Không trao quyền quản trị cloud cho một gateway chỉ vì nó biết xác thực người dùng.

## 8. Danh tính bền vững: đừng lấy email làm khóa chính

Trong tổ chức, email có thể đổi vì đổi tên, chuyển miền, sáp nhập hoặc tái cấp cho nhân viên khác. Một tên hiển thị cũng có thể trùng.

Với OIDC, thường có thể dùng cặp **`issuer + subject`** để ánh xạ external identity sang một stable internal principal ID. Với SAML, phải chọn identifier ổn định từ federation/IdP và quản lý tương ứng. Không giả định NameID dạng email tự có tính bền vững.

Ví dụ record nội bộ minh họa:

~~~yaml
apiVersion: platform.example.org/v1
kind: PlatformPrincipal
metadata:
  principalRef: user://internal/8b24a
spec:
  identities:
    - protocol: oidc
      issuer: https://identity.example.org/organizations/company
      subject: "00u-example-subject-73"
  profile:
    displayName: Nguyen A
    email: developer@example.org
  organization:
    status: active
    directoryRef: directory-user://employee-73
status:
  lastAuthenticatedAt: "2026-12-01T09:00:00Z"
  lastSynchronizedAt: "2026-12-01T08:45:00Z"
~~~

Trong thực tế, thông tin nhân viên và thời điểm login là dữ liệu cá nhân: cần có mục đích xử lý, phạm vi xem, lưu giữ và audit phù hợp. Không đưa toàn bộ directory profile lên service catalog khi developer chỉ cần thấy owner team.

### Vì sao cần internal principal ID?

- Giữ lịch sử audit khi người dùng đổi email.
- Kết nối requester/approver với operation đã phê duyệt.
- Quản lý nhiều cách đăng nhập hợp lệ mà không ghép nhầm người.
- Xử lý transfer ownership và thu hồi quyền.
- Tránh trao quyền cũ cho người được cấp lại địa chỉ email.

**Account linking** giữa hai IdP/tenant không được thực hiện chỉ dựa trên email trùng. Cần quy trình xác minh và quyền thích hợp, tránh để người dùng từ tenant không tin cậy chiếm internal principal đã tồn tại.

## 9. Tích hợp group và team: nguồn sự thật của quyền là gì?

Doanh nghiệp có thể quản lý nhóm trong directory, nhưng **group trong IdP**, **team trong service catalog** và **role có quyền trong IDP** là ba đối tượng khác nhau.

Một người có thể thuộc `engineering` nhưng chỉ được áp dụng thay đổi trên service của nhóm mình; một SRE có thể được phép quản lý nhiều service trong thời gian incident; một reviewer có thể phê duyệt thay đổi ngân sách nhưng không có quyền lấy secret.

### Ánh xạ theo tầng

~~~mermaid
flowchart LR
    USER["OIDC/SAML principal"] --> DIR["Directory membership"]
    DIR --> TEAM["Verified team membership"]
    TEAM --> SERVICE["Catalog ownership edges"]
    USER --> ROLES["Platform-specific roles"]
    SERVICE --> POL["Authorization policy"]
    ROLES --> POL
    REQ["Action + resource + environment"] --> POL
    POL --> DECISION["Allow / Deny / Approval required"]
~~~

Những nguồn dữ liệu có thể hỗ trợ nhau, nhưng cần định nghĩa **nguồn có thẩm quyền** cho từng quan hệ:

| Quan hệ | Nguồn gợi ý | Rủi ro cần tránh |
|---|---|---|
| Employee active status | HR/directory được tổ chức ủy quyền | Người đã nghỉ vẫn có tài khoản hợp lệ |
| Directory group membership | IdP/group directory hoặc SCIM sync | Nhóm cũ/claim thiếu thành viên |
| Team membership trong sản phẩm | Team registry đồng bộ có kiểm soát | User tự khai team để lấy quyền |
| Service owner | Catalog ownership được xác thực | Ai cũng có thể sửa owner field |
| Environment role | Platform authorization policy | Staging admin được nâng thành prod admin |
| Emergency privilege | Workflow break-glass có hạn dùng | Quyền admin cấp vĩnh viễn vì một incident |
| Approval authority | Policy theo resource, mức rủi ro, separation of duties | Người yêu cầu tự phê duyệt một thay đổi phá hủy |

### RBAC và ABAC thường phối hợp

- **RBAC (Role-Based Access Control):** quyền gắn với role có phạm vi, ví dụ service-maintainer hoặc platform-operator.
- **ABAC (Attribute-Based Access Control):** quyết định dựa thêm trên team, environment, data class, resource owner, trạng thái nhân viên và hành động.
- **Quan hệ ownership:** một điều kiện quan trọng; không được suy quyền từ việc tên team trùng một label resource chưa xác minh.

Pseudocode khái niệm:

~~~text
authorize(principal, action, resource, context):
    require(principal.authenticated)
    require(principal.organizationStatus == "active")
    require(principal.membershipFreshEnoughFor(action))
    require(resource.ownerVerified)

    if action == "view":
        return policy.canView(principal, resource)

    if action == "provision":
        require(policy.teamOwnsService(principal, resource.serviceRef))
        require(policy.allowedEnvironment(principal, context.environment))
        return policy.evaluateQuotaAndGuardrails(resource, context)

    if action == "delete-production-data":
        require(policy.permitsRequest(principal, resource))
        return "APPROVAL_REQUIRED"  # data-owner + independent reviewer

    return "DENY"
~~~

Đây là mô hình giáo dục, không phải policy engine chạy được. Trong hệ thống thật cần quyết định **Allow/Deny/ApprovalRequired**, nguyên nhân, policy version, nguồn thuộc tính và logging có phân quyền.

## 10. Group claims không phải directory đầy đủ

Một số IdP đưa danh sách group hoặc role vào token; một số chỉ đưa mã định danh, một số giới hạn số nhóm trong claim, hoặc yêu cầu ứng dụng gọi directory API. Không nên giả định mọi access/ID token luôn chứa đầy đủ tất cả membership.

### Những lỗi thường gặp

- **Token quá lớn:** user thuộc nhiều nhóm khiến token vượt giới hạn header/cookie.
- **Claim overage:** IdP không gửi danh sách đầy đủ; một token nhìn có vẻ thiếu nhóm.
- **Stale membership:** user bị rút khỏi nhóm nhưng phiên/token cũ vẫn còn claim.
- **Tên group thay đổi:** mapping bằng display name hỏng khi đổi tên hoặc localization.
- **Role escalation:** mapping wildcard như `contains("admin")` có thể nhận nhầm một group không liên quan.
- **Cross-tenant confusion:** cùng group name tồn tại ở hai tenant có quyền khác nhau.

### Mô hình hiệu quả

1. Map group bằng **ID ổn định đã đăng ký và issuer/tenant** được cho phép.
2. Duy trì team registry hoặc authorization service với **refresh/TTL** tương xứng mức rủi ro.
3. Với hành động nhạy cảm, kiểm tra quyền ở backend bằng dữ liệu tin cậy đủ mới; không tin role trong giao diện.
4. Xử lý group overage hoặc directory API failure có trạng thái rõ; không tự suy ra “không thuộc nhóm” hoặc “thuộc tất cả”.
5. Ghi nguồn và thời điểm cập nhật cho quyết định quan trọng.

**Việc thiếu một claim không tự chứng minh không có quyền**, nhưng khi dữ liệu cần thiết chưa xác minh được, hệ thống cần xử lý theo chính sách an toàn, thường là **không cho thực hiện thao tác đặc quyền cho tới khi xác minh được**; đồng thời hiển thị thông báo lỗi có thể xử lý.

## 11. Provisioning người dùng: JIT, SCIM và joiner–mover–leaver

SSO xác thực khi người dùng đăng nhập, còn **vòng đời danh tính** quyết định hồ sơ và quyền trong IDP được tạo, cập nhật và thu hồi thế nào.

### Hai cách phổ biến

- **Just-in-Time (JIT) provisioning:** tạo user record nội bộ sau lần login hợp lệ đầu tiên; tiện cho onboarding nhưng chưa đủ để biết ngay người đã nghỉ việc nếu họ không đăng nhập lại.
- **SCIM hoặc directory sync:** hệ thống tổ chức đẩy/đồng bộ user, group và trạng thái tới IDP; hữu ích cho thay đổi/quyền bị thu hồi mà không chờ login tiếp theo.

Có thể phối hợp hai cách. SCIM có mô hình tài nguyên user/group và đồng bộ thuộc tính nhưng **bản thân SCIM không phải cơ chế đăng nhập**; khi dùng SCIM cần xác thực endpoint provisioning, kiểm soát quyền client, chống replay/idempotency, xử lý paging/partial failures và bảo vệ PII.

### Ba tình huống

| Tình huống | Điều cần xảy ra trong IDP | Điểm dễ bỏ sót |
|---|---|---|
| **Joiner:** nhân viên mới | Directory account active; đăng nhập SSO; internal principal được tạo/link; nhóm hợp lệ được map | Tự tạo admin role từ email domain |
| **Mover:** chuyển team | Membership/team ownership được cập nhật; quyền cũ được đánh giá/thu hồi; quyền mới cấp theo policy | Phiên/token cũ còn nhóm cũ; service ownership chưa chuyển |
| **Leaver:** nghỉ việc | Tài khoản bị vô hiệu; session/refresh token có thể thu hồi theo khả năng; quyền API/CLI, approvals và memberships được xử lý | Token đã phát chưa hết hạn; bot/service account còn do người đó sở hữu |

### Trạng thái deactivation phải lan tới quyền

Khi người dùng không còn active, IDP nên:

1. Chặn login mới khi IdP/directory cho biết tài khoản không hợp lệ.
2. Đánh dấu internal principal disabled theo nguồn đáng tin cậy.
3. Thu hồi session/refresh grants mà nền tảng kiểm soát và ngăn tạo session mới.
4. Buộc API kiểm tra principal hiện active và các quyền nhạy cảm ở thời điểm sử dụng.
5. Xem lại approvals chưa thực thi, access grants tạm thời và quyền break-glass.
6. Chuyển ownership của các tài nguyên/automation mà người dùng là owner duy nhất sang owner team hợp lệ.
7. Giữ audit theo retention/policy thay vì xóa dấu vết người đã hành động.

**Disable ở IdP không nhất thiết làm mọi access token đã phát lập tức vô hiệu** nếu resource server xác minh offline và token còn hạn. Đây là lý do cần token TTL, revocation/introspection hoặc kiểm tra trạng thái principal/phân quyền phù hợp rủi ro.

### Tránh account takeover qua tái sử dụng email

Nếu email của người cũ được cấp cho người mới, internal principal không tự chuyển theo email. Cần stable external subject và quy trình account linking/termination rõ ràng.

## 12. Session, logout và MFA: các điều kiện thực sự cần quản trị

Tích hợp SSO thành công không đồng nghĩa nền tảng đã có session management an toàn. Portal có thể duy trì phiên riêng, IdP duy trì phiên đăng nhập chung, CLI giữ token và API có các access tokens với thời hạn khác nhau.

### Mô hình nhiều phiên

~~~mermaid
flowchart TB
    LOGIN["IdP SSO session"] --> PORTAL["Portal application session"]
    LOGIN --> OTHER["Ứng dụng doanh nghiệp khác"]
    PORTAL --> API["Platform API authorization"]
    CLI["CLI token / device authorization"] --> API
    BOT["Workload token"] --> API
    API --> PERM["Policy evaluation + directory freshness"]
~~~

**Logout khỏi portal** thường kết thúc phiên ứng dụng, nhưng không mặc định đăng xuất hoàn toàn khỏi IdP hoặc mọi ứng dụng SSO khác. Ngược lại, logout ở IdP không phải lúc nào cũng hủy ngay session cookie của portal nếu chưa có cơ chế tích hợp phù hợp. Front-channel/back-channel logout, session invalidation và token revocation phải được thiết kế theo hỗ trợ thực tế của IdP/client.

### MFA ở lớp nào?

Tổ chức có thể cấu hình MFA hoặc xác thực chống phishing ở IdP dựa trên conditional access policy. IDP cần xác định:

- Người dùng có phải trải qua MFA khi đăng nhập không?
- Hành động nguy hiểm (xóa dữ liệu prod, thay policy mạng, phê duyệt đặc quyền) có cần **step-up authentication** hoặc re-authentication gần thời điểm thực hiện không?
- Có thể tin tín hiệu authentication context/acr/amr từ IdP không và nó có nghĩa gì trong triển khai cụ thể?
- Session bao lâu cần revalidate? Những thay đổi trạng thái nhân viên/quyền nào phải khiến phiên bị hạn chế?

**Thấy claim `amr: mfa` trong token không đủ nếu không xác minh token, issuer, session freshness và cách IdP định nghĩa tín hiệu đó.** Với hành động nhạy cảm, policy phải xét trust và recency, không chỉ kiểm tra một chuỗi bất kỳ.

### Các tham số cần quyết định có cơ sở

| Tham số | Câu hỏi thiết kế |
|---|---|
| Idle session timeout | Người dùng không hoạt động bao lâu thì cần đăng nhập lại? |
| Absolute session lifetime | Tối đa phiên ứng dụng tồn tại bao lâu bất kể hoạt động? |
| Token lifetime | Access token sống bao lâu với mức rủi ro API tương ứng? |
| Refresh token policy | Có rotation, reuse detection, revocation không? |
| MFA freshness | Step-up có hiệu lực bao lâu cho hành động high-risk? |
| Device trust | Có giới hạn máy/quản trị thiết bị không? |
| Concurrent sessions | Có thể liệt kê/thu hồi phiên khác không? |
| Logout scope | Chỉ portal hay federated logout khi được hỗ trợ? |

**Không có một TTL phù hợp cho mọi hệ thống.** Cần dựa trên độ nhạy cảm, khả năng phát hiện misuse, hỗ trợ IdP, nhu cầu developer và chính sách tổ chức.

## 13. Tách API authorization khỏi phiên portal

Portal có thể có session cookie; platform API phải kiểm tra **identity và quyền ở phía server** cho từng operation quan trọng. Đừng dùng trạng thái hiển thị nút trong frontend làm hàng rào cuối.

### Mẫu phân quyền theo resource

~~~http
POST /v1/services/invoice-api/environments/production/resources
Authorization: Bearer <access-token-for-platform-api>
Content-Type: application/json

{
  "capability": "managed-database",
  "profile": "production-standard",
  "reason": "Capacity growth"
}
~~~

Token trong ví dụ là placeholder, **không phải token thật**. Nếu ứng dụng dùng session cookie/BFF, browser có thể chỉ giao tiếp với BFF, còn BFF dùng token/ủy quyền thích hợp để gọi API; không buộc browser gửi raw bearer token.

API nên kiểm tra theo bước:

1. Token/session được phát hành từ issuer/nguồn tin cậy và đúng audience/API.
2. Token còn hạn, signature/type và điều kiện bảo mật phù hợp.
3. Principal còn active theo mức freshness yêu cầu.
4. Quyền trên service/environment/resource đã xác minh; nhóm/role không bị spoof.
5. Capability, quota và policy chấp nhận hành động dự kiến.
6. Với thay đổi cần duyệt, approval đúng plan/resource/approver vẫn hợp lệ.
7. Runner chỉ được gọi sau khi quyết định đã được lưu và truy vết.

### Không lẫn `ID token` với `access token`

ID token chứng thực login cho client; API phải chấp nhận **access token dành cho chính API hoặc app session được backend tin cậy**. Dùng ID token từ portal làm bearer token gọi mọi backend có thể gây lỗi audience/confused deputy. Ngay cả với JWT access token, server cần xác minh issuer, signature, audience, expiry và claims phù hợp; không chỉ decode để lấy `sub`.

### Scope không phải quyền trên mọi resource

Scope `infrastructure.write` có thể chỉ nói token được phép **yêu cầu thao tác thuộc nhóm đó**; vẫn phải kiểm tra người gửi có quyền trên `service://billing/invoice-api`, môi trường production và operation cụ thể. Không suy từ một scope tổng quát rằng được xóa mọi resource của tổ chức.

## 14. Đăng nhập CLI: developer không nên copy token dài hạn

Trong IDP, developer thường chạy các lệnh từ terminal để tạo preview, xem logs, yêu cầu environment hoặc cập nhật resource. CLI cần **xác thực người dùng tổ chức** nhưng không nên yêu cầu nhập mật khẩu vào CLI, lưu client secret doanh nghiệp trong máy cá nhân hoặc sao chép token từ developer portal.

### Các cách tích hợp phù hợp với loại client

| Cách | Khi phù hợp | Cần kiểm soát |
|---|---|---|
| **Authorization code + PKCE** | CLI có thể mở browser và nhận redirect cục bộ theo thiết kế client | State, PKCE, redirect/callback security, loopback handling |
| **OAuth 2.0 device authorization** | CLI không thuận tiện mở browser/callback | Hiển thị user code, xác minh domain, chống phishing, polling/rate limit |
| **Token từ helper/credential broker đáng tin** | Doanh nghiệp có một CLI login broker | Scope, audience, storage, rotation, revocation |
| **Personal access token (PAT)** | Một số hệ thống legacy cần token thủ công | Phạm vi tối thiểu, TTL, rotation, không dùng làm lựa chọn mặc định |
| **Username/password trực tiếp** | Thông thường không nên cho IDP hiện đại | Nguy cơ lấy mật khẩu, bypass MFA/conditional access |

### Device authorization flow

~~~mermaid
sequenceDiagram
    participant CLI as Platform CLI
    participant AS as Organization Authorization Server
    participant User as Developer Browser
    participant API as Platform API
    CLI->>AS: Start device authorization
    AS-->>CLI: device_code, user_code, verification_uri
    CLI-->>User: Hướng dẫn mở URI + nhập mã
    User->>AS: Xác thực SSO và xác nhận ứng dụng/yêu cầu
    AS-->>User: Authorization status
    CLI->>AS: Poll token endpoint theo interval
    AS-->>CLI: Access token sau khi hoàn tất
    CLI->>API: Gọi API với token đúng audience/scope
    API->>API: Verify AuthN + resource AuthZ
    API-->>CLI: Operation ID / kết quả
~~~

Ở đây `device_code` và `user_code` có vai trò khác nhau. **User code không phải mật khẩu** và phải được xác minh trên trang domain tin cậy, tránh kẻ tấn công mồi người dùng nhập mã của một phiên đăng nhập do họ khởi tạo. CLI cần hiển thị chính xác ứng dụng, tổ chức và thao tác đang được phê duyệt nếu có hỗ trợ, không mô tả mập mờ.

### Bảo vệ token CLI

- Chỉ lưu trong credential storage phù hợp nền tảng máy trạm; không ghi plaintext vào repo hoặc dotfile công khai.
- Ưu tiên token ngắn hạn và hạn chế refresh token; nếu có refresh token thì áp dụng chính sách rotation, revocation và chống tái sử dụng.
- Không in bearer token trong stdout, shell history, debug logs hoặc issue attachments.
- Phân biệt profile dev/staging/prod và tránh dùng token của một API cho backend khác.
- Khi token hết hạn hoặc người dùng bị deactivated, CLI hiển thị đường đăng nhập lại và lỗi có thể hành động.
- Hỗ trợ `logout` theo phạm vi ứng dụng; không hứa thu hồi mọi IdP session khi cơ chế không hỗ trợ.

Một CLI có thể hiển thị `whoami`, active organization/tenant, token expiry/scope summary và service permissions để giảm sai sót thao tác production, nhưng không được hiển thị raw secrets.

## 15. Danh tính automation khác danh tính nhân viên

SSO chủ yếu giải quyết **người dùng tương tác**. CI runner, GitOps controller, scheduled jobs, service template publisher và IaC provisioning backend cần **non-human identity** riêng.

### Những trường hợp thường gặp

| Principal | Nhiệm vụ | Cơ chế tin cậy phù hợp |
|---|---|---|
| Nhân viên trên portal | Chọn template, xem catalog, yêu cầu resource | SSO OIDC/SAML + portal session |
| Developer qua CLI | Gọi self-service API | Interactive OIDC/device flow + token có audience |
| GitOps pipeline | Gửi desired revision hoặc yêu cầu apply | Workload identity federation hoặc automation credential ngắn hạn |
| IaC runner | Tạo/sửa tài nguyên cloud theo approved plan | Provider scoped role/identity theo operation |
| Catalog synchronizer | Cập nhật metadata từ nguồn tin cậy | Service principal có quyền ghi đúng resource namespace |
| Resource controller | Reconcile desired và actual state | Service identity chỉ đủ quyền trong account/namespace |

**Không dùng tài khoản SSO của một nhân viên làm identity của production pipeline.** Khi người đó đổi team hoặc nghỉ việc, automation sẽ dừng hoặc tiếp tục hoạt động bằng quyền khó audit. Dùng service principal riêng với owner team, TTL, workload attestation và quy trình rotation.

### Workload federation và short-lived credentials

Một workflow chuẩn có thể:

1. CI/CD phát hành token xác nhận job/repository/ref đã được hệ thống tin cậy kiểm tra.
2. Platform authorization broker xác minh issuer, audience, subject, workload claims và deployment environment.
3. Broker phát một credential/token ngắn hạn dành cho platform API hoặc provider theo phạm vi được duyệt.
4. Runner lấy resource/plan từ control plane, kiểm tra policy và ghi audit.
5. Sau operation, credential hết hạn hoặc bị thu hồi theo cơ chế phù hợp.

~~~mermaid
flowchart LR
    CI["CI/GitOps trusted runner"] --> ASSERT["Job identity assertion"]
    ASSERT --> BROKER["Token exchange / trust broker"]
    BROKER --> POLICY["Check repo, ref, environment, approval"]
    POLICY --> TOKEN["Short-lived scoped identity"]
    TOKEN --> API["Platform API"]
    API --> OPS["Approved operation"]
    OPS --> RUNNER["IaC runner identity"]
    RUNNER --> CLOUD["Provision resource"]
~~~

Một automation token không tự đại diện cho người phê duyệt. Audit nên phân biệt **requestedBy** (người/PR), **approvedBy** (người có thẩm quyền), **executedBy** (runner) và **sourceRevision**.

### Khi chưa có federation

Một vài backend cũ có thể buộc dùng credential lưu trong secret manager. Khi đó cần giới hạn scope, rotation, access audit, TTL hoặc tính năng phát hành tạm nếu có. Không nên tự phát mật khẩu lâu dài vào repository chỉ vì triển khai SSO người dùng đã thành công.

## 16. SSO và authorization cho các hành động có rủi ro

Một người đăng nhập thành công không thể vì vậy mà tự cấp database production, tăng quota ngân sách vô hạn hoặc thay đổi IAM policy của team khác.

### Ma trận quyền mẫu

| Hành động | Developer cùng service | Service owner | Platform operator | Data/security approver |
|---|---|---|---|---|
| Xem phần catalog được phép | Có | Có | Theo phạm vi công việc | Theo phạm vi công việc |
| Tạo service từ template | Theo chính sách/team | Có | Theo nhiệm vụ | Thường không cần |
| Xem preview hạ tầng | Trong service | Trong service | Theo phạm vi hỗ trợ | Theo phê duyệt |
| Apply low-risk staging | Có thể tự phục vụ | Có thể tự phục vụ | Có | Thường không cần |
| Tạo database production | Yêu cầu qua workflow | Có thể được đề nghị | Theo policy | Có thể cần phê duyệt |
| Xóa dữ liệu production | Không tự động | Yêu cầu theo role | Chỉ qua workflow | Phê duyệt độc lập khi cần |
| Xem raw IaC state/secrets | Không mặc định | Không mặc định | Chỉ khi được ủy quyền | Quyền đặc thù |
| Force-unlock hoặc break-glass | Không | Không | Trong incident đã phê duyệt | Giám sát/audit |

Bảng chỉ là **ví dụ chính sách**, không phải quy tắc bắt buộc mọi tổ chức. Có thể dùng separation of duties: requester không được tự phê duyệt plan phá hủy dữ liệu mà mình yêu cầu nếu policy cần người duyệt độc lập.

### Ngữ nghĩa `ApprovalRequired`

Khi policy yêu cầu phê duyệt, lưu một bản quyết định gắn:

- ResourceRef, serviceRef, environment và tenant.
- Request revision, plan ID/digest và tác động dự kiến.
- Identity của requester, approver và cơ quan có thẩm quyền.
- Điều kiện MFA/step-up hoặc tính mới của membership nếu cần.
- Thời hạn, lý do và các điều kiện phải đạt trước apply.

Nếu plan thay đổi, không được dùng approval cũ cho một action khác chỉ vì requester vẫn đã đăng nhập qua SSO. **Chứng thực con người và phê duyệt thay đổi là hai sự kiện độc lập.**

### Revalidation ngay trước apply

Giữa lúc đăng nhập và lúc backend chạy, người dùng có thể mất quyền, owner có thể thay hoặc plan có thể lỗi thời. Control plane cần kiểm tra lại authorization, approval, state/policy version và actor status cho các hành động quan trọng; không chỉ dùng quyết định từ đầu request.

## 17. Tổ chức có nhiều tenant, miền hoặc IdP

Một doanh nghiệp có thể có nhiều tổ chức con, công ty được mua lại, đối tác hoặc tài khoản contractor. Đây là nơi việc kiểm tra issuer, subject và tenant trở nên thiết yếu.

### Các lựa chọn federation

- **Một IdP tổ chức chính:** portal chỉ tin một issuer/domain theo chính sách.
- **Nhiều IdP được cho phép:** từng tenant có trust config, group mapping và policy riêng.
- **Identity broker:** một thành phần trung gian xác thực với các IdP upstream, phát subject đã được chuẩn hóa cho portal.
- **External collaborator:** tài khoản đối tác được cấp phạm vi giới hạn và thời hạn rõ, không trở thành nhân viên mặc định.

### Nguy cơ cross-tenant

| Sai sót | Hậu quả | Biện pháp |
|---|---|---|
| Cho phép mọi issuer trên Internet | Người dùng tenant lạ truy cập portal | Issuer/tenant allowlist và exact trust config |
| Map user theo email trùng | Account takeover khi trùng hoặc tái sử dụng địa chỉ | Issuer + subject + verified linking |
| Map group theo display name | Group của tenant khác thành admin | Stable group ID + tenant scope |
| Dùng một role chung cho mọi cloud account | Contractor vào tài nguyên production | Tenant/environment isolation, policy |
| Cho phép tự đổi `organizationId` trong request | Cross-tenant privilege escalation | Derive tenant từ identity và quan hệ được xác minh |
| Chấp nhận issuer alias không kiểm chứng | Token mix-up, misrouting | Kiểm tra issuer chính xác theo cấu hình |

### M&A và đổi nhà cung cấp danh tính

Khi công ty đổi IdP hoặc hợp nhất directory, external `iss + sub` có thể đổi. Không tự gộp hai user chỉ vì email giống nhau. Cần quy trình migration có owner, mapping đã chứng thực, audit, dual-running nếu được cho phép, kiểm tra permissions và rollback plan.

**Stable internal principal ID** giúp bảo toàn lịch sử operation và approval khi external federation thay đổi, nhưng việc liên kết external identity mới phải vượt kiểm tra danh tính nghiêm ngặt.

## 18. Bảo vệ luồng SCIM và đồng bộ directory

SCIM/directory synchronization có thể tạo/cập nhật user/team trong nền tảng. Đây là **đường thay đổi quyền rất nhạy cảm**: một bản ghi giả có thể thêm tài khoản vào nhóm platform operator.

### Quyền và bảo vệ endpoint provisioning

- Chỉ chấp nhận client đã được tổ chức cấp quyền, xác thực qua credential hoặc cơ chế phù hợp.
- Scope endpoint theo tenant và tập user/group mà client thực sự sở hữu.
- Validate schema, immutable identifiers, parent relationships và membership changes.
- Chống duplicate/retry: cùng sự kiện không tạo hai internal principals hoặc nhóm trùng.
- Xử lý sai thứ tự: vô hiệu hóa người dùng không bị event stale “active” ghi đè.
- Log event ID, source, operation version, người quản trị connector và kết quả; không log PII ngoài nhu cầu.
- Có reconciliation định kỳ để phục hồi khi webhook/event bị mất.
- Cho phép quarantine những bản ghi conflict cần review trước khi ảnh hưởng quyền production.

### Trường hợp group sync bị lỗi

Giả sử user bị rút khỏi nhóm `platform-operators` trong directory, nhưng SCIM connector lỗi suốt một giờ. Nếu policy dùng cache cũ không có điều kiện freshness, người đó vẫn có thể thực hiện hành động đặc quyền.

Với thao tác high-risk, IDP nên có quy tắc như “membership must be verified fresh enough” hoặc kiểm tra trực tiếp nguồn tin cậy, thay vì mặc định giữ quyền cũ vô thời hạn. Tuy nhiên, việc gọi directory API cho mọi request cũng có thể gây độ trễ và giảm khả dụng; cần thiết kế cache TTL, revocation path và risk-based checks rõ ràng.

### Khi IdP không gửi đầy đủ group

Một lỗi sync group không nên khiến nền tảng tự tạo tài khoản admin hoặc cho phép “fallback owner” không kiểm chứng. Cần hiển thị trạng thái `IdentityDataIncomplete` hoặc mã lỗi tương đương, giới hạn hành động phụ thuộc thuộc tính thiếu và chỉ ra cách sửa connector.

## 19. Xử lý sự cố IdP, SSO outage và khôi phục có kiểm soát

SSO tập trung giúp trải nghiệm thống nhất, nhưng IdP mất kết nối có thể ảnh hưởng toàn bộ developer portal. Để vận hành như sản phẩm nội bộ, IDP cần **kế hoạch availability và recovery**.

### Phân biệt các lỗi thường gặp

| Tình huống | Dấu hiệu | Phản ứng phù hợp |
|---|---|---|
| IdP login endpoint outage | Người mới không thể hoàn tất login | Cảnh báo, trạng thái phụ thuộc, không vô hiệu hóa bảo mật |
| JWKS/discovery tạm lỗi | Không lấy được metadata/key mới | Chính sách cache/refresh an toàn, không tắt signature verification |
| Certificate/key rollover | Token/assertion mới không kiểm chứng được | Kiểm tra trust config, overlap rotation, rollback |
| SCIM sync chậm | Membership không cập nhật kịp | Cảnh báo stale identity data, tăng kiểm tra high-risk |
| Portal session store outage | Người đã login liên tục bị lỗi phiên | Khôi phục session store, không phát token tùy tiện |
| Directory API rate limit | Authorization membership lookup timeout | Retry/backoff, cache theo mức rủi ro, không fail-open quyền đặc quyền |
| Federation tenant mismatch | User bị đưa sang tổ chức sai | Chặn login, kiểm tra issuer/tenant routing |
| IdP/portal logout không đồng bộ | Người dùng vẫn còn session ở một nơi | Hiển thị session scope, thực hiện revocation nếu hỗ trợ |

**Không tắt MFA, bỏ kiểm tra chữ ký hoặc chấp nhận mọi issuer chỉ để hệ thống login trở lại.** Đây là các hành động thay đổi trust boundary nghiêm trọng.

### Truy cập khẩn cấp (break-glass)

Một tổ chức có thể cần **principal vận hành khẩn cấp** khi IdP doanh nghiệp không hoạt động, nhưng không nên coi tài khoản local admin không kiểm soát là giải pháp tiện lợi.

Thiết kế break-glass có thể yêu cầu:

1. Owner được chỉ định và phạm vi môi trường/tài nguyên giới hạn.
2. Credential/biện pháp xác thực khẩn cấp được bảo vệ và thử định kỳ.
3. Quy trình kích hoạt với sự kiện incident, lý do, người chịu trách nhiệm và duyệt theo mức rủi ro.
4. Phiên và quyền có TTL ngắn, quyền tối thiểu; không cấp quyền cloud vô hạn.
5. Log/audit tách biệt, cảnh báo khi kích hoạt, giám sát hai người nếu phù hợp.
6. Thu hồi và xoay credential sau incident; đánh giá lại mọi thay đổi đã thực hiện.
7. Diễn tập khôi phục mà không phá an toàn dữ liệu production.

Không nhất thiết tất cả công ty cần một cơ chế bypass IdP do chính platform quản lý. Có thể dùng cơ chế emergency access của hệ thống danh tính hoặc quy trình vận hành đã được tổ chức cho phép. Quan trọng là **khả năng phục hồi không được đánh đổi bằng cửa hậu không có kiểm soát**.

## 20. Migration IdP, xoay khóa và thay đổi trust

Vòng đời tích hợp SSO gồm cả cấu hình ban đầu lẫn hoạt động lâu dài: certificate rotation, key rollover, client secret rotation, đổi domain, thay IdP và nâng cấp ứng dụng.

### Rotation OIDC và SAML

- OIDC: lưu ý JWKS cache, key ID, issuer metadata, client credentials, chính sách accepted algorithms.
- SAML: metadata, signing certificate, entity ID, ACS endpoint, kế hoạch chồng lấn chứng chỉ khi thay đổi.
- Portal/session: cookie signing/encryption keys, active sessions, refresh grants, logout behavior.
- CLI/automation: issuer/audience/client registration và các phiên chưa hết hạn.

Một lần xoay khóa không đúng có thể khiến mọi developer bị đăng xuất hoặc các API từ chối token đang hợp lệ. Một lần tin song song khóa mới/cũ quá rộng lại có thể kéo dài thời gian sử dụng khóa bị lộ. Cần **rotation policy dựa trên rủi ro, thời gian hiệu lực và khả năng phát hiện**.

### Thay IdP mà vẫn giữ audit và quyền

~~~mermaid
flowchart TD
    A["Inventory apps, issuers, clients, groups, roles"] --> B["Thiết kế trust/mapping và policy migration"]
    B --> C["Pilot với internal principals thử nghiệm"]
    C --> D["Conformance tests: login, role, CLI, logout, MFA"]
    D --> E["Dual trust có kiểm soát hoặc cutover theo kế hoạch"]
    E --> F["Reconcile stable principal IDs và memberships"]
    F --> G["Verify authz, deprovisioning, audit continuity"]
    G --> H["Revoke old trust/client credentials đúng thời điểm"]
    H --> I["Observe incidents và đóng migration"]
~~~

Không áp dụng dual trust nếu không có biện pháp ngăn account linking sai. Mỗi giai đoạn cần biết active users, nhóm quyền cao, API consumers, service principals và runbook rollback.

### Đặc biệt với SSO của developer platform

Một sự cố login có thể cản việc tạo tài nguyên mới, nhưng không nên đương nhiên làm **workload production đang chạy** mất quyền runtime nếu nó dùng cơ chế workload identity riêng đúng thiết kế. Đây là một lợi ích của việc không gộp workforce SSO và workload credential vào một thứ.

## 21. Audit, riêng tư và quan sát

Authentication và authorization là các năng lực cần quan sát, nhưng log có thể chứa dữ liệu cá nhân và thông tin nhạy cảm. Thiết kế phải cân bằng điều tra sự cố với quyền riêng tư và retention của tổ chức.

### Nên ghi sự kiện gì?

| Sự kiện | Thuộc tính gợi ý | Tránh |
|---|---|---|
| Login success/failure | Correlation ID, issuer, internal principal ref, client, reason | Raw password, code, ID/access/refresh token |
| MFA/step-up result | Context ID, method category, time, decision | Bí mật dùng để chứng minh MFA |
| Session created/revoked | Session reference, client, expiry, reason | Full cookie value |
| SCIM user/group update | Source, version, principal/team refs, change type | Toàn bộ hồ sơ nhân sự không cần thiết |
| Authorization decision | Principal, action, resourceRef, environment, policy version, allow/deny | Secret trong request hoặc raw IAM state |
| Approval action | Requester, approver, plan digest, timestamp, evidence reference | Token của approver |
| Automation execution | CI identity, repo/ref, operation ID, runner ID | Cloud credentials |
| Break-glass | Incident ID, who/what/when, duration, audit outcome | Vật liệu xác thực |
| IdP trust rotation | Operator, configuration version, effect, rollback | Private keys |

Nên dùng **stable internal principal ID** để nối audit xuyên email change/IdP migration; chỉ cấp quyền xem danh tính nhân viên khi cần thiết. Retention, truy xuất và xóa dữ liệu cá nhân cần tuân theo chính sách tổ chức và luật áp dụng.

### Trace từ login đến provisioning

~~~text
authentication_event_id
  -> principalRef + sessionRef
  -> platform_request_id
  -> serviceRef / environmentRef / resourceRef
  -> authorization_decision + policy_version
  -> plan_digest + approval_decision
  -> operation_id + execution_identity
  -> provider_result + verified_conditions
  -> catalog_inventory_update
~~~

**Không lưu raw token trong trace**. Sử dụng correlation IDs, opaque references và metadata phù hợp để điều tra.

### Những gì developer thấy trong UI

Portal nên chỉ cung cấp mức thông tin thích hợp: ai là owner team, điều kiện cấp quyền, trạng thái “permission required” và kênh hỗ trợ. Nó không cần liệt kê toàn bộ directory memberships hoặc token claims của người khác. Với yêu cầu thiếu quyền, nêu resource/action và hướng xin access; tránh tiết lộ topology của team khác.

## 22. Threat model: các đường tấn công cần kiểm soát

Khi tích hợp SSO và API đặc quyền, cần đánh giá tình huống kẻ tấn công có quyền kiểm soát browser, session, token hoặc metadata đầu vào.

| Mối đe dọa | Tình huống | Biện pháp cốt lõi |
|---|---|---|
| **Phishing/cookie theft** | Người dùng đăng nhập vào trang giả hoặc session bị lộ | MFA chống phishing khi phù hợp, cookie/session protection, education |
| **Authorization code interception** | Code bị chuyển sang client khác | PKCE, redirect URI chính xác, state/correlation |
| **Login CSRF/mix-up** | Callback gắn sai người/issuer | State, nonce, issuer validation, session binding |
| **Token substitution** | Dùng ID token làm API bearer | Validate token purpose, audience, issuer |
| **JWT validation error** | Decode payload rồi tin role/issuer | Signature, algorithm, key validation, time checks |
| **XML signature wrapping** | SAML parser lấy sai element | SAML library được kiểm chứng, signature/element validation |
| **Group-based escalation** | User tự khai `platform-admins` trong request | Mapping từ nguồn tin cậy, server-side policy |
| **Confused deputy** | Controller có quyền cloud rộng làm việc cho team khác | Service ownership + resource authorization trước dùng runner |
| **Cross-tenant collision** | Email trùng từ tenant ngoài được map vào user cũ | Stable issuer+subject và account linking verification |
| **Stale privilege** | User nghỉ việc nhưng token/role chưa hết | Deprovisioning, revocation, TTL, freshness checks |
| **Refresh token leakage** | Browser/log/repo chứa credential dài hạn | Token handling, storage, rotation, auditing |
| **SCIM connector compromise** | Kẻ tấn công thêm member nhóm vận hành | Scope provisioning client, detection, approval và reconciliation |
| **Break-glass misuse** | Emergency admin không có hạn dùng | TTL, dual control, audit, post-incident review |
| **API authorization bypass** | Chặn nút trên UI nhưng API vẫn cho xóa | Policy tại backend cho mỗi action/resource |
| **Privilege inheritance across environments** | Quyền staging được dùng cho production | Environment-specific policies và credentials |

### Một nguyên tắc xuyên suốt

**Không coi “SSO login success” là chứng nhận đáng tin cho mọi thao tác sau đó.** Nền tảng phải kiểm chứng phiên, nguồn tín hiệu tổ chức, quyền theo ngữ cảnh và trạng thái tài nguyên cho mỗi hành động thích hợp.

### Bảo vệ thông tin đăng nhập trong môi trường phát triển

- Không gửi session cookies/token vào issue tracker, PR hoặc chat.
- Không cấu hình CORS wildcard kèm credentials trên portal/API.
- Không cho trình duyệt redirect đến URL không được allowlist sau login.
- Không đưa bí mật ứng dụng vào frontend bundle.
- Không ghi full HTTP Authorization header vào logs mặc định.
- Không cấp quyền cloud admin cho service chỉ vì nó chạy cùng namespace với portal.

Các điểm này cần được kiểm thử, không chỉ viết trong tài liệu.

## 23. Lộ trình triển khai tích hợp SSO cho IDP

Một nhóm platform có thể đưa SSO vào sản phẩm theo các giai đoạn:

### Giai đoạn A — Hiểu nguồn danh tính và nhu cầu

- Xác định IdP tổ chức và các domain/tenant được cho phép.
- Thu thập yêu cầu MFA, conditional access, contractor, external collaborators.
- Liệt kê tất cả client: portal, API, CLI, GitOps/CI và admin tools.
- Xác định nguồn sự thật của user, group, team, service owner và approval.
- Xác định mức nhạy cảm của resource và environment; viết threat model.

**Đầu ra:** Bảng trust boundary, identity provider registration và bản đồ principal/action/resource.

### Giai đoạn B — Tích hợp login cho portal

- Đăng ký OIDC hoặc SAML client/SP theo protocol được chọn.
- Thiết lập callback/redirect URI chính xác, trust keys/certificates, secret handling.
- Xây session cookie/BFF và callback validation phù hợp.
- Ánh xạ issuer+subject sang principal nội bộ.
- Xử lý lỗi đăng nhập có thông điệp rõ mà không rò thông tin nhạy cảm.
- Thực hiện session expiration, logout và MFA policy.

**Đầu ra:** Portal SSO hoạt động với tài khoản thử nghiệm được phê duyệt, có audit và bảo vệ callback/session.

### Giai đoạn C — Đồng bộ tổ chức và policy

- Tích hợp SCIM/directory hoặc JIT với nguồn membership có thẩm quyền.
- Map group ID sang team/role rõ, có version và owner.
- Ràng buộc quyền với resource/action/environment, không chỉ role toàn cục.
- Tách service owner, approver và operator.
- Thử joiner/mover/leaver, mất dữ liệu directory, group overage, tenant mismatch.

**Đầu ra:** Quyền tự phục vụ đúng từng team và có cơ chế thu hồi.

### Giai đoạn D — CLI, API và automation

- Đưa CLI vào OIDC auth code + PKCE hoặc device authorization tùy client.
- API kiểm tra access token đúng audience, expiry, issuer và authorization.
- Thiết lập workload federation cho GitOps/CI, runner và catalog sync.
- Tách robot identity khỏi user SSO và gắn owner/rotation.
- Truy vết requester, approver và executor cho mỗi operation.

**Đầu ra:** Portal, CLI và API nhất quán về danh tính/quyền; automation không cần human password.

### Giai đoạn E — Vận hành production

- Theo dõi login/error/session, group sync lag và authorization denies.
- Xây runbook cho IdP outage, key rollover, expired SAML certificates, SCIM drift.
- Kiểm thử break-glass theo policy tổ chức và theo dõi việc kích hoạt.
- Đánh giá quyền tối thiểu/privilege creep theo chu kỳ.
- Tập diễn migration IdP hoặc client key rotation ở môi trường thử nghiệm.
- Đặt SLO, hỗ trợ người dùng và cơ chế feedback cho developer experience.

**Đầu ra:** SSO như một khả năng nền tảng được vận hành, không chỉ một nút “Login with company account”.

## 24. Ma trận kiểm thử tích hợp danh tính và SSO

Một tập test đủ tốt phải chứng minh cả **người được phép vào đúng nơi** lẫn **người không được phép không vượt qua trust boundary**.

| Kịch bản | Kết quả mong muốn |
|---|---|
| Login OIDC đúng issuer/client | Phiên portal tạo được, internal principal được map đúng |
| Token từ issuer/tenant không tin cậy | Login/API bị từ chối |
| ID token thiếu hoặc sai audience | Không tạo phiên hợp lệ |
| Token hết hạn/chữ ký sai | Bị từ chối, không bỏ qua kiểm tra |
| Callback sai state/nonce | Bị từ chối; không gắn nhầm session |
| Redirect URI không khớp | Bị chặn |
| SAML assertion sai recipient/audience/time | Bị từ chối |
| SAML signing cert hết hạn/thay đổi | Có lỗi đúng, rotation runbook giải quyết được |
| User đổi email nhưng cùng stable subject | Giữ internal principal/audit/owner đúng |
| Email tái sử dụng với subject mới | Không kế thừa quyền/identity cũ |
| JIT login lần đầu | Principal tạo có quyền tối thiểu, không tự admin |
| SCIM thêm user/group | Mapping idempotent và đúng tenant |
| SCIM deactivate user | Chặn login/action mới, session/quyền xử lý theo policy |
| Mover khỏi team có quyền | Quyền cũ bị thu hồi trong độ trễ công bố |
| Group claim thiếu/overage | Không tự cấp quyền cao; xử lý bằng nguồn tin cậy |
| User xem resource team khác | API từ chối hoặc chỉ công bố metadata được phép |
| Developer staging yêu cầu xóa prod | Không vượt policy chỉ vì SSO thành công |
| User tự điền `approvedBy` hoặc `role=admin` | Không được coi là quyền |
| CLI device flow chưa duyệt/hết hạn | CLI không có token; có hướng retry an toàn |
| CLI token dành cho API khác | Platform API từ chối sai audience |
| Automation dùng personal account | Vi phạm policy/không đủ quyền deploy |
| CI token sai repo/ref/environment | Federation/broker từ chối |
| Session cookie thiếu CSRF protection | Test phát hiện rủi ro và cơ chế bảo vệ được áp dụng |
| Portal logout và session reuse | Session ứng dụng bị vô hiệu; scope logout được công bố |
| IdP key rollover | Token hợp lệ mới được chấp nhận theo trust policy, không tắt verification |
| Directory outage | High-risk action xử lý fail-safe và thông báo nguyên nhân |
| Break-glass activation | Có incident, TTL, hạn quyền, alert, audit và thu hồi |
| Raw token trong log | Kiểm tra cho thấy bị lọc/không xuất hiện |

### Các lớp kiểm thử

1. **Unit tests:** mapping issuer/subject, group role, policy decisions, session state.
2. **Contract tests:** OIDC/SAML claims, error handling, directory/SCIM schema và version.
3. **Integration tests:** login thật trên môi trường IdP thử nghiệm, MFA/callback/logout/session và API access.
4. **Security tests:** token substitution, audience mismatch, CSRF, SAML wrapping, spoofed group, cross-tenant.
5. **Deprovisioning tests:** joiner/mover/leaver, SCIM race, lost event, stale membership.
6. **Failure-injection:** IdP timeout, JWKS caching, key rotation, session store outage, directory rate limit.
7. **End-to-end tests:** cùng một principal qua portal và CLI tạo resource staging, production bị chặn hoặc yêu cầu approval đúng policy.

Không cần kiểm thử phá hủy resource production thật. Dùng môi trường sandbox, test accounts, resource giả lập hoặc dữ liệu không nhạy cảm, đồng thời xác minh quyền bị từ chối theo đúng trust boundary.

## 25. Đo trải nghiệm developer và hiệu quả bảo mật

SSO là một phần trải nghiệm sản phẩm: nếu login chậm, permission khó hiểu hoặc CLI liên tục yêu cầu token, developer sẽ quay lại các đường ngoài luồng. Cần đo cả độ thuận tiện và an toàn.

| Chỉ số | Định nghĩa gợi ý | Hành động cải tiến |
|---|---|---|
| **SSO login success rate** | Tỷ lệ login hợp lệ hoàn tất theo ứng dụng/client | Tìm lỗi redirect, issuer, cert và browser |
| **Login latency p50/p95** | Từ lúc bắt đầu đến khi portal có session hợp lệ | Cải thiện callback, IdP dependency và session store |
| **CLI auth completion rate** | Tỷ lệ device/PKCE flow hoàn tất đúng | Cải thiện UX, mã, timeout và hướng dẫn |
| **Identity mapping errors** | Tỷ lệ login map sai/không map được principal | Sửa account linking và directory sync |
| **Group sync freshness** | Độ trễ từ directory change đến quyền trong IDP | Giảm stale privileges |
| **Deprovisioning latency** | Từ sự kiện disable đến khi hành động bị chặn | Kiểm soát leaver risk |
| **Authorization denial quality** | Tỷ lệ denied có lý do và kênh xin quyền phù hợp | Giảm support tickets |
| **Privileged role review coverage** | Tỷ lệ role đặc quyền được rà soát đúng kỳ | Kiểm soát privilege creep |
| **SSO/IdP availability impact** | Phần thời gian không thể login/gọi API do identity dependency | Nâng resilience và runbook |
| **Break-glass activation** | Tần suất/lý do/thời gian và kết quả audit | Phát hiện lạm dụng hoặc lỗ hổng availability |
| **Support tickets about access** | Số ticket vì login, membership, token hoặc ownership | Cải thiện self-service support |
| **Developer satisfaction** | Mức dễ đăng nhập, hiểu quyền và thao tác qua CLI | Đo giá trị sản phẩm nội bộ |

### Phân biệt “không đăng nhập được” với “không được phép”

Khi user login thành công nhưng thiếu quyền tạo database prod, đó là **authorization denial có thể đúng policy**, không phải SSO failure. Ngược lại, token sai issuer là **authentication failure**, không phải user thiếu role.

Nếu dashboard gộp chúng thành “login error”, đội vận hành sẽ không biết cần sửa IdP, mapping team, authorization service hay hỗ trợ người dùng xin access.

### SLO cần dựa trên dịch vụ thật

Một mục tiêu như “99% login hợp lệ hoàn thành trong mức thời gian đã thống nhất” là **ví dụ cách đặt SLO**, không phải chuẩn cố định. Cần phân đoạn theo browser, CLI, region, IdP, tenant và tình trạng upstream. Không tối ưu tốc độ bằng cách tắt MFA hoặc bỏ kiểm tra chữ ký.

## 26. Tình huống thực hành: chuyển nhóm giữa lúc chờ phê duyệt database

Giả sử có hệ thống IDP nội bộ với:

- IdP tổ chức hỗ trợ OIDC và SCIM group sync.
- Team **billing** sở hữu `service://billing/invoice-api`.
- Team **platform-ops** có quyền xử lý IaC operation giới hạn.
- Developer **user-73** trước đây là thành viên billing, đã login portal qua SSO.
- Một yêu cầu tạo database production của invoice-api đang ở `AwaitingApproval`.
- Trước khi được phê duyệt, user-73 chuyển sang team analytics. Directory cập nhật group membership, nhưng portal session vẫn còn hiệu lực.
- Một CI workflow của repository billing tiếp tục deploy qua workload identity federation.

### Câu hỏi

1. Vì sao session SSO còn hiệu lực **không chứng minh user-73 vẫn có quyền** trên invoice-api?
2. Khi chuyển team, những quan hệ/role nào cần được đồng bộ và revalidate?
3. ID token cũ có group billing thì API nên xử lý ra sao khi biết directory đã đổi?
4. Một approval do người có quyền thực hiện trước khi chuyển team có nên giữ hiệu lực không? Điều kiện nào quyết định?
5. CI workflow có nên ngừng chỉ vì người tạo repository đã chuyển team?
6. Nếu user-73 thử gọi API bằng ID token của portal thay access token đúng audience, API trả lời thế nào?
7. Làm sao giữ audit operation nhưng không trao quyền cũ cho một người mới dùng lại email?
8. Khi SCIM sync tạm lỗi, production delete/provision nên dùng chính sách freshness nào?
9. Portal nên hiển thị lời giải thích và đường xin lại quyền như thế nào?
10. Những bài kiểm thử nào xác nhận quyền được thu hồi trước khi apply?

### Hướng phân tích

**Authentication:** SSO xác nhận user-73 là một principal; nó không xác nhận quyền hiện tại trên service billing. API phải dùng stable internal principal + nguồn membership/authorization đủ mới và ngữ cảnh resource/action.

**Authorization:** Sau chuyển team, quyền trên billing có thể bị thu hồi. Nếu request đang chờ approval, IDP cần xét policy: một request được tạo hợp lệ có thể được phép tiếp tục theo quy trình có owner mới, hoặc phải bị hủy/re-authorize. **Không có một quy tắc chung** rằng mọi approval tự mất hiệu lực hoặc tự giữ nguyên; điều đó phải được định nghĩa, áp dụng và audit. Những thay đổi nhạy cảm cần tái kiểm tra quyền/phê duyệt trước apply.

**Automation:** CI dùng workload identity riêng, thuộc repository/service/environment và policy của tổ chức. Không gắn toàn bộ vận hành vào tài khoản SSO cá nhân. Khi người sở hữu service chuyển team, quyền quản trị repository/CI phải được rà soát, nhưng runtime/workload identity không tự trở thành tài khoản nhân viên đó.

**Token:** Platform API từ chối token sai audience/token purpose. Thông báo nên chỉ ra “token không hợp lệ cho API này” mà không tiết lộ secrets.

**Audit:** Dùng internal principal ID bất biến để lưu requester và approvals; email chỉ là thuộc tính hiển thị có thể thay đổi. Với người dùng mới có cùng email, IDP không nối nhầm subject.

**UX:** Portal nên nói “Bạn đã đăng nhập, nhưng không còn quyền thực hiện action trên invoice-api; kiểm tra team membership hoặc liên hệ service owner” thay vì “SSO lỗi” chung chung.

## 27. Checklist nghiệm thu cho tích hợp SSO tổ chức

- [ ] IdP (identity provider) và IDP (developer platform) được phân biệt rõ vai trò.
- [ ] Portal tin một hoặc nhiều issuer/tenant được allowlist, có trust config và owner.
- [ ] OIDC auth code/PKCE hoặc SAML SSO được triển khai bằng thư viện/connector phù hợp.
- [ ] OIDC callback kiểm tra state/nonce, redirect URI, issuer, signature, audience, lifetime.
- [ ] SAML SP kiểm chứng assertion signature, issuer, audience, recipient, time và replay theo flow.
- [ ] Internal principal dùng stable identity mapping, không dùng email làm primary key.
- [ ] Session cookie/token được quản lý an toàn, có expiry, logout và CSRF/XSS controls.
- [ ] MFA/step-up dựa trên policy IdP và ngữ nghĩa tín hiệu đã được kiểm chứng.
- [ ] Team/group/role được map từ nguồn đáng tin cậy, không tin claim tự khai của client.
- [ ] Group ID và tenant scope ổn định; có cách xử lý overage, stale membership và directory outage.
- [ ] JIT/SCIM hoặc directory sync bao quát joiner–mover–leaver và deactivation.
- [ ] Deprovisioning ảnh hưởng session, quyền, approvals, automation ownership theo chính sách.
- [ ] API xác minh đúng access token audience/scope, không dùng ID token tùy tiện.
- [ ] Authorization thực thi tại backend theo principal, action, resource, environment và context.
- [ ] Owner service/capability trong catalog không tự sinh quyền quản trị cloud.
- [ ] CLI dùng PKCE/device authorization hoặc broker có kiểm soát, không yêu cầu nhập mật khẩu trong CLI.
- [ ] Non-human identities cho GitOps/CI/IaC runner tách khỏi human SSO, có scope và TTL.
- [ ] Quyết định approval gắn với plan digest và quyền của approver, có revalidation trước apply.
- [ ] Federation đa tenant/IdP có issuer và subject mapping chống nhầm user.
- [ ] SCIM connector và sync endpoints có RBAC, idempotency, audit và xử lý event trễ.
- [ ] IdP outage, key rotation, session store failure và SCIM lag có monitoring/runbook.
- [ ] Emergency access được phê duyệt, có thời hạn, scope, alert và audit; không tắt kiểm tra bảo mật.
- [ ] Raw tokens, passwords, cookie values và secrets không bị lộ qua catalog/logs.
- [ ] Có unit, contract, integration, security, deprovisioning và failure-injection tests.
- [ ] Portal, CLI, API có thông báo phân biệt AuthN/SSO failure và AuthZ denial.
- [ ] Có chỉ số login latency/success, group freshness, access-denial quality và developer satisfaction.

### Kết luận

**Tích hợp danh tính tổ chức và đăng nhập thống nhất** là năng lực nền tảng của một Internal Developer Platform. Nó giúp developer sử dụng tài khoản doanh nghiệp để truy cập portal và CLI, giảm mật khẩu riêng lẻ và tạo điểm kiểm soát tập trung cho danh tính con người.

Tuy nhiên, một nền tảng tốt không dừng ở nút **“Đăng nhập bằng SSO”**. Nó cần **federation đáng tin cậy, định danh bền vững, đồng bộ vòng đời nhân viên, session/token protection, authorization theo service/resource, danh tính automation riêng, audit và khả năng phục hồi sự cố**. Khi các lớp này hoạt động đồng bộ, IDP có thể vừa đơn giản hóa trải nghiệm tự phục vụ vừa bảo vệ các thao tác cấp phát và triển khai có quyền lực lớn trên hạ tầng tổ chức.
