# Lựa chọn và cấu hình auth provider cho tổ chức

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định yêu cầu danh tính và truy cập của tổ chức trước khi chọn authentication provider cho Backstage.
2. Phân biệt **authentication**, **sign-in identity resolution**, **access delegation** và **authorization**.
3. So sánh các lựa chọn phổ biến như OIDC, GitHub, proxy provider và Guest provider theo môi trường sử dụng.
4. Cài đặt provider module ở backend, cấu hình provider trong `app-config.yaml` và kết nối với trang đăng nhập frontend.
5. Thiết lập callback URL, client credentials, session, scopes và resolver theo từng môi trường.
6. Lập kế hoạch kiểm thử, triển khai và vận hành auth provider an toàn cho developer portal.

> **Ngữ cảnh DEVOPS_BACKSTAGE:** Portal kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời tích hợp công cụ DevOps, quản lý danh tính và triển khai an toàn. Auth provider là cửa vào của trải nghiệm này: nó xác thực người dùng và có thể cấp quyền truy cập ủy quyền tới dịch vụ bên ngoài. Việc chọn provider phải phù hợp với nguồn danh tính, cách tổ chức quản lý nhân sự và các hệ thống mà portal cần tích hợp.

## 1. Auth provider giải quyết những vấn đề nào?

Một developer portal thường phải kết nối với nhiều hệ thống:

- Identity Provider (IdP) của doanh nghiệp để đăng nhập bằng tài khoản công ty.
- GitHub, GitLab hoặc Azure DevOps để truy cập repository.
- Hệ thống CI/CD để xem hoặc kích hoạt pipeline.
- Catalog và permission framework để xác định quyền trên Component, Group, System và Template.
- Các dịch vụ nội bộ khác yêu cầu danh tính người dùng hoặc token ủy quyền.

Một auth provider của Backstage tích hợp với nhà cung cấp bên ngoài để thực hiện luồng xác thực OAuth/OIDC hoặc cơ chế tương ứng. Tùy cấu hình, provider có thể phục vụ hai mục đích khác nhau:

1. **Sign-in:** đăng nhập người dùng vào Backstage và tạo Backstage user identity.
2. **Access delegation:** cấp token để Backstage gọi API của hệ thống bên ngoài thay mặt người dùng.

Hai mục đích này không tự động bật cùng nhau. Theo thiết kế mặc định, provider được cấu hình cho access delegation; nếu muốn dùng provider để đăng nhập, tổ chức phải bật sign-in và chỉ rõ cách ánh xạ identity bằng sign-in resolver. [Backstage — Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/).

### 1.1. Phân biệt bốn khái niệm

| Khái niệm | Câu hỏi | Thành phần chịu trách nhiệm | Ví dụ |
| --- | --- | --- | --- |
| Authentication | Người dùng đã chứng minh danh tính thành công chưa? | IdP và auth provider | Nhân viên đăng nhập bằng OIDC qua Okta |
| Identity resolution | Tài khoản ngoài tương ứng với User nào trong Backstage? | Sign-in resolver | OIDC subject được ánh xạ thành user:default/jane.doe |
| Access delegation | Backstage có thể gọi dịch vụ ngoài thay mặt người dùng không? | Provider và OAuth access token | Plugin dùng GitHub token để đọc repository |
| Authorization | Người dùng có được phép thực hiện hành động này không? | Permission policy và hệ thống đích | Chỉ owner mới được chạy thao tác unregister Component |

Đăng nhập thành công không có nghĩa người dùng được phép thực hiện mọi thao tác. Tương tự, có GitHub token để đọc repository không đồng nghĩa token đó xác định đầy đủ quyền của người dùng trong Backstage.

### 1.2. Luồng sign-in điển hình

```mermaid
sequenceDiagram
    actor U as Developer
    participant FE as Backstage frontend
    participant AUTH as Auth backend
    participant IDP as Enterprise IdP
    participant CAT as Software Catalog
    U->>FE: Chọn Sign in
    FE->>AUTH: Bắt đầu OAuth/OIDC flow
    AUTH->>IDP: Chuyển hướng tới authorization endpoint
    IDP->>U: Xác thực, MFA và consent theo policy
    U->>IDP: Hoàn tất đăng nhập
    IDP-->>AUTH: Authorization response / callback
    AUTH->>AUTH: Xác minh response và lấy profile
    AUTH->>CAT: Sign-in resolver tìm User entity
    CAT-->>AUTH: User entity và membership
    AUTH->>AUTH: Phát hành Backstage identity token
    AUTH-->>FE: Trả kết quả sign-in
    FE->>U: Hiển thị portal
```

Các bước cụ thể có thể khác theo provider và frontend system. Tuy nhiên, nguyên tắc chung là provider xác thực danh tính bên ngoài, resolver nối danh tính đó với Backstage, rồi Backstage phát hành identity token dùng trong portal.

## 2. Thu thập yêu cầu trước khi chọn provider

Không nên bắt đầu bằng câu hỏi “Backstage hỗ trợ provider nào?”. Hãy bắt đầu từ mô hình danh tính và cách người dùng sẽ sử dụng portal.

### 2.1. Xác định nhóm người dùng

| Nhóm người dùng | Nguồn danh tính có thể dùng | Yêu cầu cần làm rõ |
| --- | --- | --- |
| Nhân viên nội bộ | Microsoft Entra ID, Okta, Keycloak hoặc IdP OIDC của công ty | SSO, MFA, conditional access, vòng đời tài khoản |
| Lập trình viên thuộc tổ chức GitHub | GitHub hoặc GitHub Enterprise | Ánh xạ GitHub user ID, membership organization, quyền repository |
| Nhà thầu/đối tác | IdP B2B hoặc tenant được tổ chức cho phép | Giới hạn tenant, thời hạn hợp đồng, quyền truy cập |
| Cộng đồng hoặc người dùng thử nghiệm | Provider riêng cho sandbox hoặc Guest ở local | Phân tách dữ liệu, không dùng chung identity production |
| Dịch vụ chạy tự động | Service-to-service credentials | Không dùng luồng đăng nhập tương tác của con người |

Một tổ chức có thể có nhiều nhóm người dùng, nhưng không nhất thiết phải đưa tất cả vào cùng một trang đăng nhập. Hãy xác định ai thực sự cần portal và ai chịu trách nhiệm phê duyệt tài khoản.

### 2.2. Bộ tiêu chí lựa chọn

Đánh giá mỗi provider theo các tiêu chí:

- **Nguồn sự thật:** hệ thống nào quản lý tài khoản, trạng thái nhân viên và nhóm?
- **Định danh ổn định:** provider có trả về subject hoặc ID duy nhất, ít thay đổi không?
- **MFA và chính sách truy cập:** có hỗ trợ chính sách xác thực đa yếu tố, thiết bị tin cậy, vị trí và điều kiện truy cập của doanh nghiệp không?
- **Vòng đời tài khoản:** tài khoản bị khóa, nhân viên chuyển nhóm hoặc nghỉ việc được phản ánh thế nào?
- **Membership:** thông tin nhóm có thể đồng bộ vào User/Group entity hay không?
- **Access delegation:** plugin có cần token gọi API của provider không; scope tối thiểu là gì?
- **Topology triển khai:** backend có nhận được callback từ IdP; portal có đi qua reverse proxy hay gateway không?
- **Vận hành:** ai quản lý client registration, secret rotation, callback URL và xử lý sự cố?
- **Tính tương thích:** provider module, frontend auth API và resolver có phù hợp phiên bản Backstage của dự án không?

### 2.3. Bảng lựa chọn provider thường gặp

| Lựa chọn | Phù hợp khi | Ưu điểm | Điểm cần kiểm soát |
| --- | --- | --- | --- |
| OIDC với IdP doanh nghiệp | Công ty đã có Entra ID, Okta, Keycloak hoặc IdP tương thích OIDC | Dùng một danh tính tổ chức, tích hợp SSO và policy hiện có | Metadata URL, subject mapping, client secret, session và callback |
| GitHub / GitHub Enterprise | Danh tính developer gắn với GitHub organization | Thuận tiện cho portal thiên về mã nguồn và SCM | Username có thể đổi; ưu tiên GitHub numeric user ID để map User |
| Proxy provider | Hạ tầng đã có oauth2-proxy, ALB, Cloudflare Access hoặc identity-aware proxy | Tái sử dụng cơ chế xác thực ở lớp ingress | Backend phải được bảo vệ để không thể truy cập vòng qua proxy |
| Guest | Phát triển local hoặc demo không có dữ liệu nhạy cảm | Thiết lập nhanh | Mọi người có thể dùng chung identity; không phù hợp production |
| Provider tùy chỉnh | IdP nội bộ có giao thức/claim riêng và không có module phù hợp | Kiểm soát được quy tắc ánh xạ | Tăng chi phí phát triển, bảo trì và kiểm thử bảo mật |

**Khuyến nghị cho portal doanh nghiệp:** nếu tổ chức đã có IdP hỗ trợ OIDC, hãy bắt đầu bằng một OIDC provider làm phương thức sign-in chính. Dùng GitHub/GitLab provider riêng khi plugin cần access delegation tới SCM hoặc khi tổ chức có lý do rõ ràng để dùng GitHub làm nguồn đăng nhập. Giữ một phương thức sign-in chính giúp giảm nhầm lẫn danh tính và rủi ro account linking.

Backstage cung cấp nhiều provider tích hợp sẵn, nhưng chỉ nên bật những provider thực sự cần dùng. [Backstage — Authentication](https://backstage.io/docs/auth/).

## 3. Chọn OIDC, GitHub hay proxy?

### 3.1. OIDC với IdP doanh nghiệp

OIDC thường là lựa chọn phù hợp khi doanh nghiệp có một hệ thống danh tính trung tâm. IdP xử lý đăng nhập, MFA, chính sách tài khoản và có thể cung cấp các claim cần thiết. Backstage nhận kết quả qua OIDC và ánh xạ người dùng sang Catalog.

Ví dụ các IdP có thể cung cấp OIDC:

- Microsoft Entra ID.
- Okta.
- Keycloak.
- Google Identity.
- Một hệ thống SSO nội bộ có OIDC discovery endpoint.

Với OIDC, cần đăng ký một client application cho Backstage, lấy client ID và client secret, xác định metadata URL và callback URL. Resolver phải dùng một claim đáng tin cậy để tìm đúng User entity.

OIDC provider tổng quát của Backstage không được bật mặc định. Cần cài backend module, cấu hình provider, thiết lập resolver và thêm provider vào Sign-in page frontend. [Backstage — OIDC provider from scratch](https://backstage.io/docs/auth/oidc/).

### 3.2. GitHub và GitHub Enterprise

GitHub provider phù hợp khi người dùng portal chủ yếu là developer đã có tài khoản GitHub. Provider có thể hỗ trợ đăng nhập và cấp quyền truy cập GitHub API tùy cấu hình.

Các điểm cần phân biệt:

- GitHub OAuth App và GitHub App có mô hình cấp quyền/scope khác nhau.
- GitHub Enterprise cần cấu hình đúng enterpriseInstanceUrl.
- Homepage URL trỏ tới frontend Backstage.
- Authorization callback URL trỏ tới auth backend, ví dụ `https://backstage.example.com/api/auth/github/handler/frame`.
- Nếu cần map User entity, nên dùng resolver userIdMatchingUserEntityAnnotation với annotation github.com/user-id.

GitHub username có thể thay đổi và có thể được người khác sử dụng sau đó. Vì vậy, dùng numeric user ID ổn định sẽ an toàn hơn dùng username làm khóa ánh xạ. [Backstage — GitHub Authentication Provider](https://backstage.io/docs/auth/github/provider/).

### 3.3. Proxy provider

Một số tổ chức đã xác thực người dùng ở reverse proxy hoặc ingress. Backstage có thể dùng proxy provider như oauth2Proxy để nhận danh tính đã được proxy xác thực.

Ví dụ cấu hình khái niệm:

```yaml
auth:
  environment: production
  providers:
    oauth2Proxy:
      signIn:
        resolvers:
          - resolver: forwardedUserMatchingUserEntityName
```

Với proxy provider, các header như x-forwarded-user có thể được dùng để tìm User entity. Vì vậy, lớp mạng phải bảo đảm:

- Backend không thể bị truy cập trực tiếp từ Internet hoặc mạng người dùng bỏ qua proxy.
- Proxy xóa header do client gửi và tự ghi header danh tính đã xác thực.
- Chỉ proxy đáng tin cậy được phép gọi backend.
- Có kiểm soát TLS, network policy và log để truy vết.
- Resolver không tin giá trị header từ một request có thể đi vòng qua proxy.

Tài liệu Backstage nêu rõ OAuth2 Proxy không tự xác thực từng request đến Backstage; tổ chức phải bảo đảm instance chỉ có thể truy cập thông qua proxy. [Backstage — OAuth2 Proxy Provider](https://backstage.io/docs/auth/oauth2-proxy/provider/).

### 3.4. Guest chỉ dành cho phát triển

Guest provider giúp tạo trải nghiệm local nhanh chóng nhưng mọi người có thể chia sẻ một identity guest. Nó không đại diện cho từng nhân viên, không thể hiện membership thực và không phù hợp để bảo vệ dữ liệu production.

Không để Guest xuất hiện trên Sign-in page production. Hãy tách cấu hình development khỏi staging/production và kiểm tra frontend không vô tình hiển thị phương thức Guest ở môi trường thật.

## 4. Cài đặt provider ở backend và frontend

Để người dùng đăng nhập, cần hoàn thiện cả backend lẫn frontend. Chỉ thêm cấu hình YAML hoặc chỉ cài package không đủ để tạo một luồng sign-in hoàn chỉnh.

### 4.1. Cài auth backend và provider module

Với OIDC provider, cài module ở package backend:

```bash
yarn --cwd packages/backend add @backstage/plugin-auth-backend-module-oidc-provider
```

Trong backend system mới, đăng ký auth backend và OIDC provider module tại packages/backend/src/index.ts:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-auth-backend'));
backend.add(import('@backstage/plugin-auth-backend-module-oidc-provider'));

backend.start();
```

Đây là ví dụ rút gọn. Nếu backend đã đăng ký @backstage/plugin-auth-backend, chỉ cần thêm module provider tương ứng. Không đăng ký trùng một plugin/module đã có.

Với GitHub, package provider module tương ứng là:

```bash
yarn --cwd packages/backend add @backstage/plugin-auth-backend-module-github-provider
```

Sau đó đăng ký:

```ts
backend.add(import('@backstage/plugin-auth-backend'));
backend.add(import('@backstage/plugin-auth-backend-module-github-provider'));
```

### 4.2. Thêm provider vào Sign-in page

Frontend phải cung cấp một Sign-in page sử dụng đúng provider API tương ứng.

Trong frontend system mới, trang đăng nhập thường được đăng ký qua SignInPageBlueprint và createFrontendModule. Với provider có auth API ref dựng sẵn như GitHub, Sign-in page dùng githubAuthApiRef. Với generic OIDC, tài liệu Backstage yêu cầu tạo auth API ref riêng và kết nối nó với OIDC strategy; tên hiển thị cho người dùng có thể dùng thương hiệu IdP như Keycloak hoặc Entra ID.

Ở frontend system cũ, dự án có thể dùng SignInPage app component từ @backstage/core-components và truyền provider hoặc providers. Hãy kiểm tra frontend system đang sử dụng trước khi sao chép ví dụ.

Trang đăng nhập cần trùng provider ID với backend configuration. Ví dụ generic OIDC dùng provider ID oidc ở backend, kể cả khi nút trên giao diện hiển thị tên “Keycloak”.

### 4.3. Các bước để provider hoạt động

| Bước | Nơi cấu hình | Kết quả cần có |
| --- | --- | --- |
| 1. Đăng ký client | IdP hoặc developer console | Client ID, client secret và callback URL |
| 2. Cài backend module | packages/backend/package.json | Backend có provider module |
| 3. Đăng ký module | packages/backend/src/index.ts | Auth backend nạp provider |
| 4. Cấu hình provider | app-config.yaml | Provider có endpoint, credentials, environment và resolver |
| 5. Đồng bộ User/Group | Catalog providers hoặc entity sources | User entity và membership cần thiết đã có |
| 6. Cấu hình Sign-in page | packages/app | Người dùng thấy đúng phương thức đăng nhập |
| 7. Kiểm thử callback | IdP + Backstage deployment | Luồng đăng nhập quay lại đúng backend và frontend |
| 8. Kiểm thử quyền | Permission policy và plugin | User identity được áp dụng đúng khi gọi API |

## 5. Cấu hình OIDC cho một tổ chức

### 5.1. Chuẩn bị ở Identity Provider

Tạo một OIDC client application dành riêng cho Backstage. Thu thập:

- Issuer hoặc OIDC discovery metadata URL.
- Client ID.
- Client secret.
- Redirect/callback URL.
- Các scope/claim cần thiết.
- Chính sách người dùng/nhóm được phép đăng nhập.

Ví dụ metadata URL thường có dạng:

```text
https://sso.example.com/.well-known/openid-configuration
```

Đường dẫn thực tế phụ thuộc IdP và tenant. Hãy dùng metadata URL được IdP cung cấp, không tự đoán issuer path.

### 5.2. Cấu hình app-config.yaml

Ví dụ cấu hình cho môi trường production:

```yaml
auth:
  environment: production
  session:
    secret: ${AUTH_SESSION_SECRET}
  providers:
    oidc:
      production:
        metadataUrl: https://sso.example.com/.well-known/openid-configuration
        clientId: ${AUTH_OIDC_CLIENT_ID}
        clientSecret: ${AUTH_OIDC_CLIENT_SECRET}
        prompt: auto
        signIn:
          resolvers:
            - resolver: emailMatchingUserEntityProfileEmail
```

Ý nghĩa các trường:

- auth.environment: chọn cấu hình provider theo môi trường hiện tại.
- auth.session.secret: secret dùng cho session của auth backend; OIDC provider yêu cầu giá trị này.
- metadataUrl: URL tài liệu discovery của OIDC provider.
- clientId và clientSecret: thông tin client đăng ký tại IdP.
- prompt: auto: gợi ý trình duyệt khởi động sign-in nếu người dùng chưa có session IdP.
- signIn.resolvers: quy tắc nối identity bên ngoài với User entity trong Catalog.

OIDC mặc định yêu cầu các scope openid, profile, email. Nếu cần thêm scope, dùng additionalScopes; không khai báo scope trực tiếp trong cấu hình OIDC provider vì provider có thể từ chối cấu hình đó. Chỉ yêu cầu scope bổ sung khi có use case và sự phê duyệt phù hợp. [OIDC provider configuration](https://backstage.io/docs/auth/oidc/).

### 5.3. Cấu hình callback URL

Callback URL phải trỏ tới auth backend của Backstage. Ví dụ cho OIDC:

```text
https://backstage.example.com/api/auth/oidc/handler/frame
```

Ví dụ cho GitHub:

```text
https://backstage.example.com/api/auth/github/handler/frame
```

Với local development, frontend thường chạy ở http://localhost:3000, backend ở http://localhost:7007, nên callback URL của GitHub trong ví dụ chính thức là http://localhost:7007/api/auth/github/handler/frame.

Các nguyên tắc:

- Đăng ký đúng callback URL cho từng môi trường.
- Scheme, hostname, port và path phải khớp với URL mà provider gửi về.
- Nếu backend nằm sau ingress/reverse proxy, dùng địa chỉ công khai mà IdP có thể truy cập.
- Không dùng callback staging cho production.
- Chỉ override callbackUrl khi có lý do triển khai rõ ràng, ví dụ một intermediate service nhận callback thay cho Backstage.

### 5.4. Ánh xạ OIDC identity

Ví dụ dùng emailMatchingUserEntityProfileEmail chỉ an toàn khi email do provider cung cấp là authoritative và đã được xác minh hoặc được provision từ nguồn danh tính đáng tin cậy. Việc Catalog có User với email giống nhau không tự chứng minh người đăng nhập sở hữu địa chỉ đó.

Nếu tổ chức có định danh nhân viên bất biến hoặc OIDC subject ổn định, nên cân nhắc custom resolver nối khóa đó với annotation của User entity. Với OIDC, subject (sub) cần được hiểu trong phạm vi issuer (iss); không giả định sub của hai tenant/provider là cùng một namespace.

Đảm bảo User/Group đã được đồng bộ từ source of truth trước khi bật sign-in. Nếu resolver không tìm thấy User, người dùng sẽ xác thực thành công ở IdP nhưng vẫn không thể hoàn tất đăng nhập Backstage.

## 6. Cấu hình GitHub cho tổ chức developer

Nếu GitHub là nguồn đăng nhập chính hoặc cần được bật như provider riêng, ví dụ:

```yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
```

User entity trong Catalog cần có annotation tương ứng:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jane.doe
  annotations:
    github.com/user-id: "12345678"
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@example.com
  memberOf:
    - group:default/platform-engineering
```

Resolver dùng GitHub user ID để tìm User entity. Username GitHub có thể thay đổi, do đó không nên dùng usernameMatchingUserEntityName cho thiết kế mới nếu có thể sử dụng ID bất biến.

Nếu dùng GitHub Enterprise, thêm enterpriseInstanceUrl theo hostname instance. Khi dùng GitHub App, cần kiểm tra quyền và scope ở cấp cài đặt App; scope truyền từ frontend có thể không điều khiển quyền theo cách OAuth App hoạt động. Hãy đối chiếu quyền cần thiết của từng plugin và chỉ cấp tối thiểu.

## 7. Phân biệt sign-in provider và provider phục vụ access delegation

Một Backstage instance có thể dùng một provider để đăng nhập và một số provider khác để truy cập dịch vụ ngoài.

Ví dụ:

| Provider | Mục đích | Sign-in resolver? | Token được dùng để |
| --- | --- | --- | --- |
| OIDC doanh nghiệp | Đăng nhập nhân viên | Có | Tạo Backstage user identity |
| GitHub | Đọc repository hoặc thao tác SCM | Chỉ khi GitHub cũng là phương thức đăng nhập | Gọi GitHub API theo quyền được cấp |
| GitLab | Truy cập project/repository | Chỉ khi được chọn làm phương thức đăng nhập | Gọi GitLab API |
| Cloud provider/proxy | Tái sử dụng danh tính hoặc truy cập dịch vụ tương ứng | Tùy provider và topology | Gọi API hoặc nhận identity từ proxy |

Một provider có thể chỉ phục vụ access delegation mà không xuất hiện trên Sign-in page. Điều này giúp portal dùng SSO doanh nghiệp làm danh tính chính nhưng vẫn kết nối GitHub/GitLab cho Scaffolder, Catalog Import hoặc plugin SCM.

Khi frontend plugin cần gọi backend Backstage, nên dùng API phù hợp như FetchApi để gửi Backstage token. Khi cần gọi dịch vụ ngoài thay mặt người dùng, sử dụng auth API của provider tương ứng và chỉ yêu cầu scope cần thiết. Không nhầm token dùng cho hệ thống ngoài với Backstage identity token.

## 8. Cấu hình nhiều môi trường và quản lý secret

### 8.1. Tách cấu hình development và production

auth.environment chọn block cấu hình tương ứng bên dưới từng provider. Ví dụ:

```yaml
auth:
  environment: development
  providers:
    oidc:
      development:
        metadataUrl: https://sso-dev.example.com/.well-known/openid-configuration
        clientId: ${AUTH_OIDC_DEV_CLIENT_ID}
        clientSecret: ${AUTH_OIDC_DEV_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: emailMatchingUserEntityProfileEmail
      production:
        metadataUrl: https://sso.example.com/.well-known/openid-configuration
        clientId: ${AUTH_OIDC_CLIENT_ID}
        clientSecret: ${AUTH_OIDC_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: emailMatchingUserEntityProfileEmail
```

Khi triển khai production, đặt auth.environment: production qua config phù hợp. Không dùng client credentials của development trong production.

### 8.2. Quản lý secret

Các giá trị sau phải được bảo vệ:

- OIDC/GitHub client secret.
- auth.session.secret.
- Private key hoặc client credential nếu provider yêu cầu.
- Secret của proxy hoặc header xác thực nội bộ.

Nguồn cấp phù hợp có thể là Kubernetes Secret, Vault hoặc secret manager được tổ chức phê duyệt. Chỉ backend cần đọc secret; không nhúng vào frontend bundle, file cấu hình public, entity annotation hoặc log.

Không commit secret thật vào Git. Khi xoay vòng client secret hoặc session secret, lập kế hoạch cập nhật IdP và deployment, rollout backend, rồi kiểm tra lại callback, refresh session và đăng nhập.

### 8.3. Thay đổi auth config cần restart

Backstage hiện chưa hỗ trợ hot reload cấu hình auth provider theo cách mặc định. Khi thay đổi cấu hình provider trong app-config.yaml, cần restart/redeploy backend để cấu hình mới được nạp. Vì vậy, quy trình thay đổi secret, callback hoặc resolver cần có rollout và smoke test rõ ràng.

## 9. Bảo mật và kiểm soát truy cập

### 9.1. Chỉ bật provider cần thiết

Mỗi provider được bật làm tăng bề mặt tích hợp và số lượng client credentials cần quản lý. Chỉ bật provider thực sự được dùng. Đối với đa số tổ chức, một phương thức sign-in chính là dễ quản trị và dễ kiểm soát nhất.

### 9.2. Resolver là ranh giới bảo mật

Sign-in resolver quyết định người dùng bên ngoài được ánh xạ thành identity Backstage nào. Resolver sai có thể cho phép tài khoản không được phép đăng nhập hoặc ánh xạ nhầm sang User có quyền cao.

- Chọn khóa định danh duy nhất và có nguồn xác thực.
- Không dựa vào display name hoặc email chưa xác minh.
- Giới hạn domain/tenant nếu resolver dựa trên email.
- Không fallback sang identity khác khi gặp lỗi xác thực hoặc lỗi hệ thống.
- Nếu có nhiều resolver, hiểu rõ thứ tự và điều kiện fallback; tài liệu Backstage khuyến nghị chỉ cấu hình một resolver cho mỗi provider nếu không có lý do đặc biệt.
- Nếu có nhiều provider sign-in, bảo đảm cùng một người luôn được ánh xạ tới cùng một Backstage identity.

### 9.3. Không dùng Guest trong production

Guest thường tạo một identity chung cho mọi người. Khi dùng chung identity, permission policy không thể phân biệt chính xác ai đang thực hiện hành động. Không cung cấp Guest trên Sign-in page production và không dựa vào nó để bảo vệ thao tác Scaffolder, Catalog hoặc plugin DevOps.

### 9.4. Sign-in page không thay thế backend authorization

Sign-in page điều khiển trải nghiệm đăng nhập; nó không phải cơ chế bảo vệ dữ liệu backend. Backend phải xác thực request và áp dụng permission policy phù hợp. Các API nhạy cảm phải kiểm tra quyền ở server, kể cả khi frontend đã ẩn nút hoặc trang tương ứng.

Nếu dùng proxy provider, phải ngăn đường truy cập trực tiếp tới Backstage backend và chỉ tin header danh tính từ proxy đã xác thực. Với các hệ thống đích như Git, CI/CD và cloud, vẫn phải áp dụng ACL riêng của hệ thống đó.

### 9.5. Sign-in không bảo vệ static frontend bundle

Không nên xem trang đăng nhập là cơ chế che giấu toàn bộ ứng dụng. Theo tài liệu Backstage, identity management và Sign-in page chỉ chặn request tới backend khi sử dụng backend system mới và không tắt default auth policy bằng cấu hình `backend.auth.dangerouslyDisableDefaultAuthPolicy`. Frontend bundle tĩnh vẫn có thể được tải xuống trực tiếp; nếu cần kiểm soát entry point của frontend, hãy xem xét cơ chế public entry point đang ở trạng thái experimental và đánh giá theo threat model của dự án.

Vì vậy, không đưa dữ liệu nhạy cảm hoặc bí mật vào JavaScript bundle, static assets hay cấu hình frontend-visible. Bảo vệ dữ liệu bằng xác thực request, permission policy và ACL ở backend/hệ thống đích; kiểm thử trực tiếp API khi không có session để xác nhận request bị từ chối.

### 9.6. Session và token lifecycle

Xác định thời gian sống session phù hợp với mức độ nhạy cảm của portal và chính sách IdP. Cần kiểm tra:

- Session hết hạn và refresh.
- Đăng xuất khỏi Backstage và hành vi session tại IdP.
- Tài khoản bị khóa hoặc nhân viên nghỉ việc.
- Membership thay đổi và ownership claims mới.
- Client secret rotation và token signing key rotation nếu dự án quản lý khóa riêng.
- Log và audit không chứa access token, refresh token hoặc session secret.

## 10. Quy trình triển khai auth provider theo từng bước

Một kế hoạch triển khai có thể chia thành các giai đoạn:

| Giai đoạn | Công việc | Bằng chứng hoàn thành |
| --- | --- | --- |
| 1. Khảo sát | Xác định IdP, user population, tenant, MFA, source of truth | Quyết định provider và phạm vi người dùng |
| 2. Thiết kế identity | Chọn User entity reference, stable ID, Group mapping | Quy tắc resolver và nguồn User/Group |
| 3. Đăng ký client | Tạo OAuth/OIDC client, callback và scope | Client credentials được cấp qua secret manager |
| 4. Cài backend | Cài auth backend/provider module | Backend khởi động và đăng ký provider |
| 5. Cấu hình frontend | Thêm Sign-in page/SignInPageBlueprint | Giao diện có đúng phương thức đăng nhập |
| 6. Cấu hình resolver | Chọn built-in hoặc custom resolver | Người được phép đăng nhập map đúng User |
| 7. Kiểm thử | Positive/negative tests, callback, refresh, logout, permission | Báo cáo kiểm thử |
| 8. Triển khai | Đưa config/secret vào môi trường, rollout backend | Smoke test production pass |
| 9. Vận hành | Rotation, onboarding/offboarding, alert và audit | Runbook và owner chịu trách nhiệm |

### 10.1. Checklist trước khi bật production

- [ ] Provider đã được chọn dựa trên IdP chính thức của tổ chức.
- [ ] Callback URL khớp public URL của backend.
- [ ] Frontend và backend cùng cấu hình provider.
- [ ] Sign-in resolver được cấu hình tường minh.
- [ ] User/Group entity được đồng bộ từ nguồn có thẩm quyền.
- [ ] Client secret và session secret nằm trong secret manager.
- [ ] Scope được giới hạn theo use case.
- [ ] Guest không xuất hiện trên Sign-in page production.
- [ ] Backend không thể bị truy cập vòng qua proxy nếu dùng proxy provider.
- [ ] Permission policy và ACL hệ thống đích đã được kiểm thử.
- [ ] Đã thử tài khoản không được phép, tài khoản chưa có Catalog User và tài khoản bị thu hồi.
- [ ] Có quy trình secret rotation, logout, deprovisioning và xử lý sự cố.

## 11. Kiểm thử và chẩn đoán lỗi

### 11.1. Các kịch bản cần kiểm thử

| Kịch bản | Kết quả mong muốn |
| --- | --- |
| Nhân viên hợp lệ đăng nhập | IdP xác thực và resolver trả về đúng User entity |
| Người ngoài tổ chức thử đăng nhập | Bị IdP policy hoặc resolver từ chối |
| User chưa được đồng bộ vào Catalog | Sign-in thất bại có thông báo/log phù hợp |
| Email trùng hoặc chưa xác minh | Không ánh xạ nhầm tài khoản |
| Callback URL sai | Phát hiện lỗi redirect/callback, không tạo session |
| Client secret hết hạn | Backend/provider báo lỗi có thể điều tra |
| Session hết hạn | Luồng refresh hoặc đăng nhập lại hoạt động theo thiết kế |
| Nhân viên chuyển nhóm | Ownership claims mới phản ánh membership sau khi dữ liệu và token được cập nhật |
| Nhân viên nghỉ việc | IdP thu hồi truy cập, session/token được xử lý theo chính sách |
| Proxy bị bypass | Network policy ngăn request trực tiếp tới backend |

### 11.2. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| provider is not configured to support sign-in | Chưa cấu hình signIn.resolvers hoặc sai cấu hình provider | Kiểm tra block auth.providers.<provider>.<environment>.signIn.resolvers và chạy config check |
| unable to resolve user identity | Resolver không tìm thấy User entity phù hợp | Kiểm tra Catalog User, annotation, email hoặc subject mapping |
| redirect_uri_mismatch | Callback URL trong IdP khác URL Backstage gửi | So sánh scheme, hostname, port và callback path |
| Provider không khởi động | Thiếu module, config sai hoặc secret chưa được cấp | Kiểm tra backend registration, environment và backend log |
| OIDC discovery thất bại | metadataUrl sai, DNS/TLS/network lỗi | Mở metadata URL từ môi trường backend và kiểm tra chứng thư |
| Đăng nhập local được nhưng production lỗi | Sai auth.environment, callback hoặc client credentials | Kiểm tra config block production và deployment secrets |
| User đăng nhập nhưng thiếu quyền của nhóm | User/Group provider chưa đồng bộ hoặc membership sai | Kiểm tra User spec.memberOf, Group entity và permission policy |
| Access delegation không hoạt động | Thiếu scope hoặc provider chỉ cấu hình cho sign-in | Kiểm tra use case, provider API và scope plugin yêu cầu |
| Proxy provider nhận sai user | Header bị client giả mạo hoặc backend có thể bị bypass | Kiểm tra proxy overwrite header và network isolation |
| Thay đổi config không có hiệu lực | Backend chưa restart hoặc nạp nhầm config | Kiểm tra config files, auth.environment và rollout |

Khi xử lý sự cố, lần theo thứ tự: **IdP → callback → auth backend/provider → sign-in resolver → Catalog User/Group → Backstage token → permission policy → hệ thống đích**. Không sửa resolver để che lỗi callback hoặc sửa permission policy để bù cho identity mapping sai.

## 12. Bài thực hành: chọn auth provider cho doanh nghiệp

**Bối cảnh:** Một công ty có 300 lập trình viên, dùng Microsoft Entra ID cho nhân viên, GitHub Enterprise cho source code và một hệ thống CI nội bộ. Backstage được triển khai sau ingress, backend chạy riêng và Catalog đồng bộ User/Group từ directory.

**Nhiệm vụ:**

1. Đề xuất provider sign-in chính và giải thích vì sao lựa chọn đó phù hợp với nguồn danh tính của tổ chức.
2. Quyết định GitHub Enterprise chỉ phục vụ access delegation hay cũng được dùng làm sign-in provider.
3. Vẽ luồng đăng nhập từ frontend qua backend tới IdP và Catalog resolver.
4. Xác định User entity reference và khóa mapping ổn định cho Entra ID.
5. Thiết kế cấu hình OIDC cho development và production, bao gồm metadata URL, client ID/secret, session secret và resolver.
6. Xác định callback URL cần đăng ký tại IdP khi backend nằm sau ingress.
7. Chỉ ra các package/module cần có ở backend và cách frontend hiển thị Sign-in page.
8. Thiết kế scope tối thiểu cho plugin đọc repository và plugin thao tác CI.
9. Đề xuất policy để chỉ owner hoặc nhóm platform được chạy một Software Template có khả năng tạo repository.
10. Viết test case cho tài khoản chưa được onboard, email trùng, User chuyển nhóm, secret hết hạn và callback URL sai.
11. Đề xuất quy trình rotation client secret và offboarding khi nhân viên rời tổ chức.

Mẫu ghi chép:

```markdown
# Authentication provider decision

- Primary sign-in provider: ...
- Identity source of truth: ...
- Sign-in audience: ...
- Backend topology: ...
- Frontend system: ...

| Provider | Purpose | Backend module | Sign-in resolver | Scope |
| --- | --- | --- | --- | --- |
| Enterprise OIDC | ... | ... | ... | ... |
| GitHub Enterprise | ... | ... | ... | ... |

OIDC configuration:
- Metadata URL: ...
- Client ID reference: ...
- Client secret reference: ...
- Session secret reference: ...
- Callback URL: ...
- Resolver: ...

Identity and access:
- Canonical User entity: ...
- Group source: ...
- Permission policy: ...
- External system ACL: ...

Operations:
- Secret rotation: ...
- User offboarding: ...
- Session revocation: ...
- Monitoring and audit: ...
```

### Tiêu chí tự đánh giá

- Chọn provider dựa trên nguồn danh tính và yêu cầu tổ chức, không chỉ dựa trên mức độ phổ biến.
- Phân biệt sign-in với access delegation.
- Có resolver rõ ràng và ánh xạ tới User entity chuẩn.
- Cấu hình đúng cả backend và frontend.
- Callback URL, session và secret được quản lý theo môi trường.
- Scope và permission theo nguyên tắc tối thiểu.
- Có kiểm thử negative case, rotation và offboarding.

## 13. Kết nối với các chủ đề DEVOPS_BACKSTAGE

Auth provider tạo nền tảng danh tính cho các năng lực tiếp theo:

- **Software Catalog:** liên kết người đăng nhập với User/Group và metadata sở hữu.
- **Software Templates:** xác định ai khởi tạo tài nguyên, kiểm tra quyền và truyền ngữ cảnh người dùng.
- **TechDocs:** áp dụng quyền truy cập nếu tài liệu hoặc backend API có giới hạn theo người dùng/nhóm.
- **Plugin DevOps:** dùng provider access delegation hoặc backend integration để truy cập SCM/CI/CD.
- **Permission framework:** đánh giá quyền theo identity, ownership và điều kiện trên entity.
- **Triển khai portal an toàn:** bảo vệ callback, session, credential, proxy và API backend.

Chọn đúng provider chỉ là bước đầu. Một hệ thống auth đáng tin cậy còn cần User/Group được đồng bộ, resolver chính xác, permission policy có kiểm soát, scope tối thiểu và quy trình vận hành vòng đời tài khoản.

## Tài liệu tham khảo

Tài liệu chính thức của Backstage:

- [Authentication in Backstage](https://backstage.io/docs/auth/): tổng quan provider, cấu hình frontend và backend, sign-in page và access delegation.
- [Included Authentication Providers](https://backstage.io/docs/auth/): danh sách provider tích hợp sẵn và tài liệu riêng cho từng provider.
- [OIDC provider from scratch](https://backstage.io/docs/auth/oidc/): cài module OIDC, metadata URL, client credentials, session secret, scopes và sign-in page.
- [Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/): resolver, identity mapping và ownership references.
- [GitHub Authentication Provider](https://backstage.io/docs/auth/github/provider/): GitHub OAuth, callback URL, scopes và resolver theo immutable user ID.
- [OAuth2 Proxy Provider](https://backstage.io/docs/auth/oauth2-proxy/provider/): cấu hình proxy provider và các điều kiện bảo vệ backend.
- [Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/): lỗi cấu hình provider và sign-in resolver.
- [Backstage Threat Model](https://backstage.io/docs/overview/threat-model/): ranh giới bảo mật của authentication, authorization và frontend bundle.
