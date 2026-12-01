# Phân biệt entity người dùng với tài khoản đăng nhập bên ngoài

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Phân biệt **User entity** trong Software Catalog, tài khoản tại nhà cung cấp danh tính bên ngoài và **Backstage user identity** được tạo sau khi đăng nhập.
- Giải thích vai trò riêng của Authentication Provider, Sign-In Resolver, User entity và Group entity.
- Mô tả cách ánh xạ tài khoản GitHub, Microsoft Entra ID hoặc một IdP doanh nghiệp sang một danh tính thống nhất trong Backstage.
- Khai báo User/Group metadata, quan hệ membership và annotation dùng để tìm User tương ứng.
- Chọn resolver phù hợp, kiểm tra domain/email/ID và tránh ánh xạ nhầm người dùng.
- Thiết kế luồng onboarding, đồng bộ tổ chức và sign-in an toàn cho portal **DEVOPS_BACKSTAGE**.

## 1. Vì sao cần phân biệt người dùng và tài khoản đăng nhập?

Trong một tổ chức, cùng một người có thể có nhiều thông tin nhận diện: tài khoản Microsoft Entra ID để đăng nhập công ty, tài khoản GitHub để làm việc với mã nguồn, email doanh nghiệp, mã nhân viên và một hồ sơ trong Backstage. Những thông tin này có thể liên quan tới cùng một con người nhưng không phải cùng một loại dữ liệu.

Backstage tách riêng hai nhu cầu:

- **Mô tả tổ chức và con người trong Software Catalog:** ai là nhân viên/đối tác, thuộc nhóm nào, nhóm chịu trách nhiệm về dịch vụ nào, hồ sơ liên hệ ra sao.
- **Xác thực người đang truy cập portal:** người đăng nhập đã chứng minh danh tính với nhà cung cấp nào, và Backstage sẽ nhận diện họ bằng user identity nào.

Hai nhu cầu có thể dùng chung một nguồn dữ liệu, nhưng có quy trình và trách nhiệm khác nhau. Ví dụ GitHub có thể vừa là nơi lưu tài khoản, nhóm và thành viên, vừa là nhà cung cấp OAuth để đăng nhập. Trong Backstage, **GitHub Org provider** đồng bộ User/Group vào Catalog; **GitHub Auth Provider** xử lý luồng xác thực. Cài provider tổ chức không tự tạo chức năng đăng nhập, và cấu hình OAuth không tự bảo đảm Catalog đã có User/Group.

### 1.1. Bốn khái niệm cần tách biệt

| Khái niệm | Nó mô tả điều gì? | Ví dụ |
| --- | --- | --- |
| **External account / tài khoản bên ngoài** | Tài khoản của một người tại hệ thống khác. | Tài khoản GitHub jane-doe, tài khoản Microsoft Entra có object ID. |
| **User entity** | Hồ sơ người dùng được quản lý trong Software Catalog. | user:default/jane-doe, có email, display name và membership. |
| **Authentication Provider** | Cơ chế xác thực với một dịch vụ danh tính bên ngoài. | GitHub OAuth, Microsoft, Google, Okta, Keycloak hoặc OIDC provider. |
| **Backstage user identity** | Danh tính Backstage cấp cho phiên đăng nhập sau khi ánh xạ thành công. | user:default/jane-doe cùng các ownership references của người đó. |

```mermaid
flowchart LR
    EXT[Tài khoản bên ngoài<br/>GitHub / Entra ID / OIDC] --> AUTH[Authentication Provider]
    AUTH --> PROFILE[External identity / profile]
    PROFILE --> RES[Sign-In Resolver]
    USER[User entity trong Catalog] --> RES
    GROUP[Group entity và membership] --> RES
    RES --> ID[Backstage user identity]
    ID --> PORTAL[Backstage portal và plugins]
```

Nhà cung cấp bên ngoài chứng minh người dùng kiểm soát tài khoản của họ. Resolver xác định tài khoản đó tương ứng với danh tính nào trong Backstage. Catalog cung cấp hồ sơ và quan hệ tổ chức để portal tra cứu, hiển thị ownership và hỗ trợ các plugin cần thông tin người dùng.

## 2. User entity — hồ sơ người dùng trong Software Catalog

### 2.1. User entity đại diện cho một người

Kind User mô tả một cá nhân như nhân viên, cộng tác viên hoặc đối tác. Entity này có định danh ổn định trong Catalog và có thể chứa thông tin hồ sơ cũng như nhóm mà người đó là thành viên.

Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jane-doe
  title: Jane Doe
  annotations:
    github.com/user-id: "12345678"
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@acme.org
    picture: https://avatars.example.org/jane-doe.png
  memberOf:
    - team-platform
    - employees
```

Trong ví dụ:

- metadata.name là định danh của User entity trong Catalog; nó không bắt buộc phải giống username của nhà cung cấp đăng nhập.
- metadata.title và spec.profile.displayName giúp hiển thị tên người dùng. Profile còn có thể chứa email và URL ảnh đại diện.
- github.com/user-id là annotation minh họa để lưu định danh ổn định của tài khoản GitHub. Resolver của GitHub có thể dùng annotation này để tìm đúng User.
- spec.memberOf liệt kê các Group mà User trực tiếp tham gia. Trường này bắt buộc phải có; nếu người dùng chưa thuộc nhóm nào, khai báo danh sách rỗng.

Email, username và display name có thể thay đổi. Khi có thể, nên ánh xạ bằng ID ổn định do hệ thống danh tính cấp và duy trì annotation tương ứng. Không nên coi metadata.name là bằng chứng rằng người đăng nhập đang kiểm soát tài khoản cùng tên.

### 2.2. Entity reference định danh User

Một entity trong Catalog được định danh bởi ba thành phần: kind, namespace và name. Ví dụ:

```text
user:default/jane-doe
group:default/team-platform
```

Nếu không khai báo metadata.namespace, entity thường thuộc namespace default. Khi cấu hình resolver hoặc tham chiếu entity, nên dùng full entity reference để tránh nhầm lẫn giữa User/Group hoặc giữa các namespace.

user:default/jane-doe là định danh của hồ sơ người dùng trong Backstage. Nó không phải email, GitHub username hay Microsoft object ID. Một tài khoản bên ngoài có thể được ánh xạ tới User entity này thông qua resolver.

### 2.3. User entity không phải tài khoản đăng nhập

User entity không chứa mật khẩu đăng nhập Backstage và không tự xác thực người dùng. Nó là dữ liệu Catalog được tạo từ một nguồn sự thật, ví dụ:

- Microsoft Entra ID / Microsoft Graph.
- GitHub organization hoặc GitHub Enterprise.
- GitLab group.
- LDAP/Active Directory.
- HR system hoặc CMDB nội bộ.
- Repository tổ chức do nhóm nền tảng quản lý.

Việc có User entity giúp portal hiển thị hồ sơ và quan hệ nhóm. Một số built-in sign-in resolver tìm User entity tương ứng trước khi cấp danh tính; một số kịch bản tùy chỉnh có thể cấp danh tính mà không cần User entity. Vì vậy, không nên kết luận rằng mọi cách đăng nhập đều bắt buộc phải có User entity, nhưng việc đồng bộ User/Group thường đem lại mô hình ownership và trải nghiệm tổ chức tốt hơn.

## 3. Group entity — mô tả nhóm và cơ cấu tổ chức

Kind Group đại diện cho một nhóm người, nhóm kỹ thuật, bộ phận hoặc đơn vị tổ chức. Group có thể chứa User, nhóm con và quan hệ cha-con.

Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-platform
  description: Nhóm xây dựng và vận hành nền tảng lập trình viên
spec:
  type: team
  profile:
    displayName: Platform Engineering
    email: platform@acme.org
  parent: engineering
  children: []
  members:
    - jane-doe
    - alex-nguyen
```

Các trường thường gặp:

| Trường | Ý nghĩa |
| --- | --- |
| spec.type | Loại Group, ví dụ team, department, business-unit; taxonomy do tổ chức thống nhất. |
| spec.profile.displayName | Tên hiển thị của nhóm. |
| spec.profile.email | Email liên hệ chung nếu có. |
| spec.parent | Group cha mà nhóm này trực thuộc. |
| spec.children | Các Group con. |
| spec.members | User hoặc Group là thành viên trực tiếp. |

Quan hệ membership có thể được khai báo từ phía User qua spec.memberOf hoặc từ phía Group qua spec.members. Nên chọn một nguồn khai báo chính để tránh dữ liệu mâu thuẫn khi đồng bộ. Catalog có thể tạo các quan hệ nghịch đảo tương ứng trong entity relations.

Group giúp Backstage hiểu một User thuộc những nhóm nào. Ví dụ, Jane có thể là thành viên team-platform và employees; một component có owner là group:default/team-platform có thể được hiển thị trong danh sách tài sản nhóm đó chịu trách nhiệm.

### 3.1. Membership không phải quyền truy cập tự động

Quan hệ memberOf giúp biểu diễn cơ cấu tổ chức và hỗ trợ tính ownership. Nó không tự cấp quyền vào GitHub repository, cloud account, CI/CD hoặc production. Muốn giới hạn hành động trong Backstage, cần cấu hình Permission Framework và các policy liên quan; hệ thống đích vẫn phải kiểm tra quyền riêng của nó.

## 4. External account — tài khoản tại nhà cung cấp danh tính

### 4.1. Tài khoản bên ngoài có định danh riêng

Nhà cung cấp danh tính thường cấp một định danh riêng cho mỗi tài khoản:

| Nhà cung cấp | Dữ liệu nhận diện có thể gặp | Lưu ý |
| --- | --- | --- |
| GitHub | Numeric user ID, node ID, username, email. | Username có thể đổi; nên ưu tiên ID ổn định do GitHub cấp. |
| Microsoft Entra ID | Tenant ID, object ID, user principal name, email. | Object ID có phạm vi tenant; cần xét tenant khi tổ chức dùng nhiều tenant. |
| Google Workspace | Subject ID, email, hosted domain. | Email và domain cần được xác minh theo chính sách của tổ chức. |
| Okta / OIDC | Issuer (iss), subject (sub), claims. | sub thường chỉ duy nhất trong phạm vi issuer; cần ghép đúng issuer. |
| LDAP / Active Directory | DN, object GUID, username hoặc thuộc tính tổ chức. | DN/username có thể thay đổi khi di chuyển OU hoặc đổi tên. |

Một email có thể xuất hiện ở nhiều hệ thống hoặc thay đổi theo thời gian. Một username có thể được tái sử dụng. Do đó, việc ánh xạ chỉ dựa trên tên hiển thị hoặc chuỗi email chưa được xác minh có thể khiến hai tài khoản khác nhau bị gán nhầm vào cùng một User entity.

### 4.2. External identity khác Backstage identity

Khi người dùng đăng nhập bằng GitHub, nhà cung cấp xác thực tài khoản GitHub và trả kết quả xác thực cho Backstage Auth backend. Kết quả này có thể chứa profile và định danh từ GitHub. Backstage sau đó cần một quy tắc ánh xạ sang entity reference của chính nó, chẳng hạn user:default/jane-doe.

Vì vậy:

- GitHub user ID không tự động là Backstage User entity reference.
- Email từ IdP không tự động trở thành metadata.name.
- Đăng nhập OAuth thành công chưa chắc đồng nghĩa người dùng được phép vào Backstage.
- Một User entity trong Catalog không thể thay thế bước xác thực tài khoản.

## 5. Authentication Provider — xác thực và ủy quyền truy cập dịch vụ ngoài

Backstage Auth hỗ trợ hai nhu cầu khác nhau:

1. **Sign-in:** xác thực người đang truy cập Backstage và thiết lập danh tính của họ trong portal.
2. **Access delegation:** cho phép plugin yêu cầu quyền truy cập một dịch vụ bên ngoài thay mặt người dùng, ví dụ đọc thông tin GitHub hoặc kích hoạt lại pipeline CI.

Một Authentication Provider có thể hỗ trợ một hoặc cả hai nhu cầu tùy cấu hình. Theo mặc định, provider không tự được chọn làm sign-in method; cần cấu hình rõ luồng đăng nhập và resolver.

### 5.1. Phân biệt các cấu hình GitHub

Trong app-config.yaml, hai nhánh cấu hình sau phục vụ mục tiêu khác nhau:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_INTEGRATION_TOKEN}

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

integrations.github cấu hình credential để backend đọc repository, organization hoặc nội dung SCM. auth.providers.github cấu hình OAuth provider để xác thực người dùng. Hai nhánh có thể cùng dùng GitHub nhưng không thay thế nhau.

Để hoàn tất sign-in, ứng dụng còn phải cấu hình giao diện đăng nhập ở frontend để hiển thị provider GitHub (thông qua SignInPage). Cấu hình backend xác thực và resolver xử lý danh tính; frontend cung cấp lựa chọn đăng nhập và nhận kết quả identity.

Resolver userIdMatchingUserEntityAnnotation là resolver đặc thù của GitHub provider. Nó dùng định danh tài khoản GitHub để tìm User entity có annotation tương ứng. User entity cần được đồng bộ vào Catalog và annotation phải khớp với tài khoản đang đăng nhập.

### 5.2. Guest provider chỉ phù hợp cho phát triển

Ứng dụng Backstage được tạo bởi @backstage/create-app thường có cấu hình Guest để nhanh chóng chạy local. Guest provider cho mọi người dùng chung một danh tính guest. Đây là cách thuận tiện để khám phá portal khi phát triển, nhưng không phù hợp cho production và provider Guest mặc định sẽ từ chối hoạt động trong môi trường production.

Trước khi triển khai DEVOPS_BACKSTAGE cho người dùng thực tế, nhóm nền tảng cần chọn provider xác thực phù hợp với tổ chức, thiết lập sign-in resolver và kiểm tra cách identity/ownership được tạo ra.

## 6. Sign-In Resolver — ánh xạ tài khoản ngoài sang User của Backstage

### 6.1. Resolver làm gì?

Sign-In Resolver là hàm xác định danh tính Backstage tương ứng với kết quả đăng nhập từ Authentication Provider. Resolver nhận thông tin đăng nhập thành công và context có các hàm tra cứu User entity, tính ownership references và phát hành token.

Quy trình tổng quát:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant IDP as External IdP
    participant AUTH as Backstage Auth Backend
    participant RES as Sign-In Resolver
    participant CAT as Software Catalog
    participant APP as Backstage Portal

    U->>IDP: Đăng nhập / xác thực
    IDP-->>AUTH: External profile và định danh
    AUTH->>RES: Chuyển kết quả đăng nhập
    RES->>CAT: Tìm User entity tương ứng
    CAT-->>RES: User và membership
    RES->>RES: Tạo user identity và ownership refs
    RES-->>AUTH: Phát hành Backstage token
    AUTH-->>APP: Kết quả sign-in
    APP->>APP: Hiển thị portal theo identity
```

Resolver không nên chỉ lấy một chuỗi từ profile rồi phát token mà không xác minh người đó thuộc tổ chức hoặc được phép đăng nhập. Resolver là ranh giới bảo mật quan trọng: nó quyết định external account nào được liên kết với Backstage identity nào.

### 6.2. Backstage user identity gồm những gì?

Danh tính Backstage thường được xây dựng từ:

- **User entity reference:** định danh người dùng trong Backstage, ví dụ user:default/jane-doe.
- **Ownership references:** tập entity references mà người dùng được xem là sở hữu hoặc đại diện, thường bao gồm chính User và các Group trực tiếp mà người đó là thành viên.

Ví dụ, Jane có identity user:default/jane-doe và ownership references:

```text
user:default/jane-doe
group:default/team-platform
group:default/employees
```

Nhờ đó, portal có thể xác định Jane sở hữu trực tiếp entity của mình và entity được gán cho những Group mà Jane thuộc về. Cách tính ownership cụ thể phụ thuộc resolver và membership trong Catalog.

Backstage token chứa thông tin identity được dùng giữa các plugin. Trong mô hình token cũ, user entity reference được lưu ở claim sub và ownership references ở claim ent; trong backend system mới, ownership information được cung cấp qua user info API thay vì phụ thuộc vào cách đọc claim cũ. Khi triển khai hoặc debug, cần theo tài liệu của backend version đang dùng.

### 6.3. Built-in resolver phổ biến

Một số resolver thường gặp:

| Resolver | Cách ánh xạ | Điều kiện và lưu ý |
| --- | --- | --- |
| userIdMatchingUserEntityAnnotation | Dùng ID từ provider để tìm User entity qua annotation. | Resolver phụ thuộc provider cụ thể; phù hợp khi có ID ổn định như GitHub user ID. |
| emailMatchingUserEntityProfileEmail | So khớp email profile với spec.profile.email của User entity. | Email phải được xác minh hoặc đến từ nguồn tổ chức đáng tin cậy; tránh email alias hoặc email chưa verified. |
| emailLocalPartMatchingUserEntityName | Lấy phần trước @ để tìm metadata.name của User. | Chỉ dùng khi quy tắc đặt tên thống nhất và giới hạn domain được phép. |

Danh sách resolver phụ thuộc từng provider. Hãy kiểm tra tài liệu của provider đang dùng trước khi chọn; không phải mọi resolver đều có sẵn cho mọi IdP.

Với mỗi Authentication Provider, thông thường chỉ cấu hình **một sign-in resolver**. Nếu cho phép nhiều cách đăng nhập, hãy bảo đảm mọi resolver ánh xạ cùng một người về cùng User entity và hiểu rõ cách resolver được thử theo thứ tự. Nhiều đường đăng nhập làm tăng nguy cơ một resolver yếu hơn bị lợi dụng để chiếm danh tính.

### 6.4. Ví dụ cấu hình resolver theo email

Giả sử User entity có:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jane-doe
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@acme.org
  memberOf:
    - team-platform
```

Có thể cấu hình resolver dùng email:

```yaml
auth:
  providers:
    google:
      production:
        clientId: ${AUTH_GOOGLE_CLIENT_ID}
        clientSecret: ${AUTH_GOOGLE_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: emailMatchingUserEntityProfileEmail
```

Ví dụ chỉ phù hợp khi Google provider được cấu hình để chỉ cho phép người dùng dự kiến đăng nhập và email trả về là authoritative/verified. Không nên dùng email resolver chỉ vì hai chuỗi email trùng nhau; cần xác minh nguồn phát hành email và domain.

Nếu dùng emailLocalPartMatchingUserEntityName, hãy giới hạn allowedDomains theo domain doanh nghiệp:

```yaml
auth:
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: emailLocalPartMatchingUserEntityName
              allowedDomains:
                - acme.org
```

Resolver này chỉ phù hợp nếu local part của email luôn trùng tên User entity và email domain được kiểm soát. Nếu username hoặc email có thể đổi, nên ưu tiên ID ổn định.

### 6.5. Custom resolver khi quy tắc tổ chức đặc thù

Nếu resolver có sẵn không đáp ứng được quy tắc của tổ chức, có thể viết resolver riêng. Ví dụ sau minh họa cách tìm User qua annotation email đã được tổ chức chuẩn hóa, sau đó để Backstage tính ownership references:

```ts
import { stringifyEntityRef } from '@backstage/catalog-model';

async signInResolver(info, ctx) {
  const email = info.profile.email;

  if (!email) {
    throw new Error('Login failed: identity provider returned no email');
  }

  if (!email.toLowerCase().endsWith('@acme.org')) {
    throw new Error('Login failed: account is outside the allowed organization');
  }

  const { entity } = await ctx.findCatalogUser({
    annotations: {
      'acme.org/verified-email': email.toLowerCase(),
    },
  });

  const { ownershipEntityRefs } = await ctx.resolveOwnershipEntityRefs(entity);

  return ctx.issueToken({
    claims: {
      sub: stringifyEntityRef(entity),
      ent: ownershipEntityRefs,
    },
  });
}
```

Đây là phần thân resolver theo helper API hiện hành; import stringifyEntityRef được đặt ở đầu tệp. Cách khai báo provider module và kiểu info cụ thể phụ thuộc provider/backend version. Trong code thực tế, hãy dùng đúng kiểu TypeScript của package đang cài.

Resolver nên từ chối đăng nhập nếu thiếu thông tin định danh cần thiết, không tìm được User duy nhất hoặc dữ liệu không vượt qua policy. Không nên tự chọn bản ghi đầu tiên khi có nhiều User cùng email/annotation.

## 7. Đồng bộ User và Group từ nguồn tổ chức

### 7.1. Vì sao nên có một nguồn sự thật?

Nếu nhóm nền tảng tạo User thủ công nhưng nhân viên đổi email, chuyển phòng ban hoặc nghỉ việc mà Catalog không được cập nhật, resolver có thể ánh xạ sai hoặc membership không còn chính xác. Tổ chức nên xác định một nguồn sự thật cho dữ liệu con người và nhóm:

- HR/Identity directory có thể quản lý trạng thái nhân viên, mã nhân viên và phòng ban.
- Microsoft Entra ID có thể quản lý User, Group và membership.
- GitHub Organization có thể quản lý GitHub users và teams.
- LDAP/Active Directory có thể là nguồn danh tính nội bộ.

Backstage Catalog nên nhận dữ liệu từ nguồn phù hợp qua entity provider, Location hoặc quy trình đồng bộ được quản lý. Tránh để nhiều provider cùng ghi một User reference nếu không có chiến lược xung đột.

### 7.2. GitHub Org provider không phải GitHub Auth provider

GitHub Org provider nhập dữ liệu tổ chức từ GitHub organization vào Catalog dưới dạng User và Group. Nó tạo cấu trúc người dùng/nhóm phản ánh tổ chức GitHub nhưng **không cung cấp authentication**. Để người dùng đăng nhập bằng GitHub, vẫn cần cấu hình GitHub Auth provider và Sign-In Resolver.

Ví dụ cấu hình provider tổ chức:

```yaml
catalog:
  providers:
    githubOrg:
      - id: production
        githubUrl: https://github.com
        orgs:
          - acme
        schedule:
          initialDelay: { seconds: 30 }
          frequency: { hours: 1 }
          timeout: { minutes: 50 }
```

Backend cần cài module @backstage/plugin-catalog-backend-module-github-org và đăng ký trong backend:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github-org'));
```

Provider có thể đồng bộ users/teams và quan hệ membership. id cần ổn định; thay đổi ID provider có thể làm entity cũ trở thành orphan hoặc gây xung đột. Cần cấp quyền GitHub phù hợp và kiểm tra phạm vi organization mà credential truy cập được.

### 7.3. Microsoft Entra ID / Microsoft Graph provider

Nếu tổ chức sử dụng Microsoft 365 và Entra ID làm directory chính, có thể dùng Microsoft Graph Org provider để đồng bộ User và Group:

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-msgraph
```

Ví dụ cấu hình rút gọn:

```yaml
catalog:
  providers:
    microsoftGraphOrg:
      default:
        tenantId: ${AZURE_TENANT_ID}
        user:
          filter: userType eq 'member'
        group:
          filter: >
            securityEnabled eq false
            and mailEnabled eq true
            and groupTypes/any(c:c+eq+'Unified')
        schedule:
          frequency: PT1H
          timeout: PT50M
```

Provider cần được cấu hình credential Azure theo một phương thức được hỗ trợ như Managed Identity hoặc App Registration và cấp quyền Graph phù hợp. Ví dụ filter trên chỉ là lựa chọn minh họa; tổ chức cần điều chỉnh theo loại Group và User thực tế mà portal cần hiển thị.

Tương tự GitHub Org provider, Microsoft Graph provider chỉ đồng bộ dữ liệu tổ chức vào Catalog. Nó không thay thế Microsoft Auth provider hoặc OIDC sign-in resolver.

### 7.4. Khi nguồn tổ chức không có provider phù hợp

Có thể viết custom entity provider để đọc HR API hoặc hệ thống directory nội bộ. Provider cần:

- Dùng một ID ổn định để tạo metadata.name và annotation liên kết external account.
- Chỉ lấy các User/Group được phép hiển thị trong Catalog.
- Đồng bộ trạng thái active/inactive và membership khi có thay đổi.
- Xử lý xóa hoặc chuyển giao entity có kế hoạch, tránh xóa nhầm dữ liệu do provider khác quản lý.
- Không đưa thông tin nhạy cảm như số giấy tờ, ngày sinh hoặc dữ liệu cá nhân không cần thiết vào Catalog.

Nếu một User có nhiều tài khoản ngoài, có thể lưu nhiều annotation để phục vụ resolver hoặc tích hợp, nhưng phải định nghĩa rõ mỗi annotation thuộc nhà cung cấp nào và bảo đảm không tạo ánh xạ mơ hồ.

## 8. Quy tắc ánh xạ an toàn

### 8.1. Ưu tiên định danh ổn định

Thứ tự ưu tiên thực tế thường là:

1. ID bất biến do IdP cấp và có phạm vi rõ ràng, ví dụ GitHub numeric ID hoặc Entra object ID kết hợp tenant.
2. OIDC issuer và subject nếu issuer được tin cậy và subject duy nhất trong phạm vi issuer.
3. Email doanh nghiệp đã xác minh, nếu tổ chức bảo đảm tính duy nhất và không tái sử dụng.
4. Username/local part chỉ khi tổ chức có quy tắc định danh rõ và kiểm soát domain.

Không dùng display name làm khóa ánh xạ vì nhiều người có thể trùng tên và người dùng có thể đổi tên.

### 8.2. Một external identity chỉ ánh xạ tới đúng một Backstage identity

Nếu một người đăng nhập bằng nhiều provider, các resolver phải tạo cùng một Backstage user identity cho cùng một cá nhân. Ví dụ, GitHub và Microsoft login của Jane đều nên ánh xạ tới user:default/jane-doe.

Nếu hai provider tạo ra hai User identity khác nhau cho cùng người, ownership, lịch sử và các tính năng phụ thuộc user reference có thể bị phân tán. Ngược lại, nếu hai người khác nhau bị ánh xạ vào cùng một User, họ có thể thừa hưởng ownership hoặc quyền không thuộc về mình.

Backstage cho phép nhiều provider hỗ trợ sign-in, nhưng việc này làm tăng độ phức tạp và nguy cơ account hijacking. Với phần lớn tổ chức, một phương thức sign-in chính sẽ dễ quản trị hơn. Nếu có nhiều provider, phải bảo đảm chúng ánh xạ nhất quán và không có cách đăng nhập yếu hơn để chiếm identity của provider khác.

### 8.3. Không bật bỏ qua User entity một cách tùy tiện

Một số resolver có tùy chọn dangerouslyAllowSignInWithoutUserInCatalog. Tùy chọn này bỏ qua bước xác nhận User entity tồn tại trong Catalog. Nó có thể hữu ích cho một số mô hình đặc biệt, nhưng trong production có nguy cơ cho phép người chưa được onboarding đăng nhập và có thể khiến ownership/permission không áp dụng như mong đợi.

Nếu không dùng Catalog làm allow-list người dùng, resolver phải tự xác minh người đăng nhập bằng nguồn tin cậy khác, chẳng hạn domain doanh nghiệp, tenant, nhóm được phép hoặc trạng thái nhân viên. Không nên bật tùy chọn này chỉ để xử lý lỗi User not found.

### 8.4. Tách authentication và authorization

Authentication xác minh người dùng là ai. Authorization quyết định người đó được làm gì. Việc resolver ánh xạ Jane thành user:default/jane-doe không tự động cho phép Jane triển khai production hoặc xem secret.

Quyền thực tế có thể phụ thuộc:

- Backstage Permission Framework và policy được cài đặt.
- Ownership claims hoặc quan hệ Group mà plugin sử dụng.
- Quyền repository, cloud, CI/CD và API ở hệ thống đích.
- Vai trò và điều kiện bổ sung như môi trường, trạng thái dịch vụ hoặc phê duyệt.

Đặc biệt, Catalog spec.owner là metadata ownership để hiển thị và điều hướng trách nhiệm. Nó không phải ACL thay thế cho hệ thống đích.

## 9. Vòng đời người dùng và thay đổi tổ chức

Một mô hình identity tốt phải xử lý cả thay đổi sau khi onboarding:

| Sự kiện | Dữ liệu nguồn cần cập nhật | Hành vi mong đợi trong Backstage |
| --- | --- | --- |
| Nhân viên mới gia nhập | Tạo account và membership trong IdP/HR. | Provider đồng bộ User/Group; resolver tìm được User khi người đó đăng nhập. |
| Đổi tên hoặc email | Cập nhật profile nhưng giữ ID định danh ổn định. | User entity được cập nhật; resolver vẫn ánh xạ về cùng identity. |
| Chuyển nhóm | Cập nhật membership tại nguồn sự thật. | Quan hệ memberOf/Group được đồng bộ; ownership qua nhóm thay đổi theo dữ liệu mới. |
| Tài khoản bị khóa hoặc nhân viên nghỉ việc | Vô hiệu hóa account và thu hồi session/credential ở IdP. | Người dùng không thể tiếp tục sign-in mới; quyền ngoài Backstage được thu hồi theo quy trình. |
| Đổi nhà cung cấp IdP | Xác định ánh xạ account cũ sang định danh mới. | Resolver mới vẫn ánh xạ về cùng Backstage User entity nếu là cùng người. |
| Nhóm đổi tên hoặc tái cơ cấu | Cập nhật Group reference, parent/children và owner của entity. | Catalog phản ánh membership/ownership mới; xử lý tham chiếu cũ có kế hoạch. |

Không nên xóa User entity chỉ vì một tài khoản ngoài tạm thời không đăng nhập được. Cần phân biệt account bị khóa, account bị xóa, nhân viên đã nghỉ và lỗi đồng bộ. Một số tổ chức giữ User entity ở trạng thái lịch sử để bảo toàn quan hệ ownership của dịch vụ, trong khi sign-in bị chặn ở IdP.

## 10. Troubleshooting các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Đăng nhập OAuth thành công nhưng báo User not found | Resolver cần User entity nhưng Catalog chưa có entity tương ứng. | Kiểm tra provider đồng bộ User/Group, entity reference, annotation và email profile. |
| Báo provider chưa được cấu hình để sign-in | Chưa cấu hình signIn.resolvers hoặc config sai. | Kiểm tra auth.providers.<provider>.<environment>.signIn.resolvers và chạy yarn backstage-cli config:check --strict. |
| Resolver không tìm thấy User theo email | Email từ IdP khác email trong Catalog, chưa verified hoặc dùng alias. | Kiểm tra profile nguồn và spec.profile.email; cân nhắc ánh xạ bằng ID ổn định. |
| Hai tài khoản ngoài đăng nhập thành cùng User | Resolver dùng email/local part không duy nhất hoặc domain chưa được giới hạn. | Rà soát resolver, kiểm tra ID, issuer/domain và dữ liệu Catalog; khóa đường ánh xạ mơ hồ. |
| Một người có hai Backstage identity | Các provider dùng resolver khác nhau hoặc metadata không nhất quán. | Chuẩn hóa một entity reference cho người đó và bảo đảm các resolver cùng ánh xạ tới reference này. |
| Group membership không đúng | Provider không đồng bộ team/group hoặc mapping thành viên sai. | Kiểm tra nguồn sự thật, filter provider, spec.memberOf, spec.members và lịch đồng bộ. |
| GitHub Org provider chạy nhưng không đăng nhập được | Org provider chỉ nhập User/Group, không cung cấp auth. | Cài và cấu hình riêng GitHub Auth provider cùng sign-in resolver. |
| User entity tồn tại nhưng vẫn không sign-in | Resolver tìm theo annotation sai hoặc auth profile không có dữ liệu cần thiết. | Kiểm tra đúng provider-specific resolver, annotation key/value và log Auth backend. |
| Người đã nghỉ vẫn vào được portal | IdP chưa khóa account, session còn hiệu lực hoặc resolver chưa kiểm tra trạng thái. | Thu hồi session/credential ở IdP, kiểm tra chính sách session và luồng deprovisioning. |
| Guest identity xuất hiện trong production | Sign-in page hoặc auth backend còn bật Guest provider. | Loại bỏ Guest sign-in khỏi production và cấu hình provider doanh nghiệp. |

## 11. Bài thực hành: ánh xạ tài khoản GitHub vào User entity

### Đề bài

Tổ chức Acme dùng GitHub organization acme để quản lý mã nguồn và muốn kỹ sư đăng nhập Backstage bằng GitHub. Catalog cần hiển thị User, Group và ownership của các service.

Hãy thiết kế cấu hình sao cho:

- GitHub Org provider đồng bộ users/teams vào Catalog.
- Mỗi User có annotation chứa GitHub user ID ổn định.
- GitHub Auth provider xác thực người dùng.
- Sign-In Resolver ánh xạ tài khoản GitHub sang User entity đúng.
- Người dùng không thuộc tổ chức hoặc không có User mapping không được tự động cấp danh tính.

### Bước 1. Khai báo User entity mẫu

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jane-doe
  annotations:
    github.com/user-id: "12345678"
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@acme.org
  memberOf:
    - team-platform
```

Trong triển khai thực tế, User entity này nên được tạo bởi GitHub Org provider hoặc nguồn tổ chức chuẩn, không nhập tay trùng lặp nếu provider đã quản lý.

### Bước 2. Cấu hình GitHub Org provider

Cài @backstage/plugin-catalog-backend-module-github-org, đăng ký module trong backend và cấu hình organization acme, provider ID ổn định cùng schedule đồng bộ. Cấp quyền đọc organization, users, teams và membership cho GitHub App hoặc credential phù hợp.

### Bước 3. Cấu hình GitHub Auth provider

Tạo OAuth App hoặc cấu hình provider theo hướng dẫn của GitHub Auth. Đặt clientId và clientSecret qua biến môi trường hoặc secret store; không commit credential vào repository.

### Bước 4. Cấu hình sign-in resolver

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

Resolver phải khớp annotation do provider tạo ra. Hãy xác nhận annotation thực tế trong User entity sau lần đồng bộ đầu tiên; không giả định username hoặc email là khóa thay thế cho user ID.

### Bước 5. Kiểm tra luồng đăng nhập

1. Xác nhận Jane xuất hiện trong Catalog dưới user:default/jane-doe.
2. Kiểm tra annotation github.com/user-id trùng ID do GitHub cung cấp.
3. Kiểm tra team-platform tồn tại và User có membership.
4. Đăng nhập bằng tài khoản GitHub của Jane.
5. Xác nhận resolver trả đúng Backstage user identity.
6. Kiểm tra ownership của các entity được gán cho team-platform.
7. Thử một tài khoản không thuộc tổ chức hoặc không có User mapping và xác nhận bị từ chối.

### Tiêu chí hoàn thành

- [ ] Phân biệt được GitHub Org provider và GitHub Auth provider.
- [ ] User entity có entity reference ổn định và annotation ID.
- [ ] Group entity và membership được đồng bộ đúng.
- [ ] Sign-In Resolver ánh xạ external account tới đúng User.
- [ ] Không dùng Guest provider trong production.
- [ ] Tài khoản không hợp lệ hoặc không được phép bị từ chối.
- [ ] Ownership và quyền truy cập được kiểm tra riêng.

### Câu hỏi tự kiểm tra

**1. User entity có phải tài khoản đăng nhập Backstage không?**

Không. User entity là hồ sơ người dùng trong Catalog. Tài khoản đăng nhập nằm ở nhà cung cấp danh tính bên ngoài; resolver ánh xạ tài khoản đó sang Backstage identity.

**2. GitHub Org provider có cho phép người dùng đăng nhập không?**

Không. Provider này đồng bộ User/Group từ GitHub organization vào Catalog. Muốn đăng nhập bằng GitHub phải cấu hình GitHub Auth provider và sign-in resolver riêng.

**3. Vì sao không nên chỉ ánh xạ bằng display name?**

Display name không duy nhất và có thể thay đổi. Dùng ID ổn định hoặc email đã xác minh từ nguồn tin cậy giúp giảm nguy cơ gán nhầm identity.

**4. spec.memberOf có cấp quyền deploy không?**

Không. Nó mô tả membership trong Catalog. Quyền deploy cần được kiểm tra ở Backstage permission policy và hệ thống CI/CD/cloud.

**5. Có thể cho phép đăng nhập nếu User entity chưa tồn tại không?**

Có thể triển khai custom resolver hoặc tùy chọn bỏ qua kiểm tra Catalog, nhưng phải tự xác minh người dùng bằng nguồn tin cậy. Bỏ qua User entity trong production có thể làm onboarding và permission không chính xác.

## Tài liệu tham khảo

- [Backstage — Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/): Backstage user identity, ownership references, built-in/custom resolver và sign-in không có User entity.
- [Backstage — Authentication](https://backstage.io/docs/auth/): Authentication Provider, sign-in và access delegation.
- [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/): User và Group entity, profile và membership.
- [Backstage — GitHub Organizational Data](https://backstage.io/docs/integrations/github/org/): đồng bộ User/Group từ GitHub organization và cấu hình provider.
- [Backstage — Microsoft Entra Tenant Data](https://backstage.io/docs/integrations/azure/org/): đồng bộ User/Group từ Microsoft Graph.
- [Backstage — Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/): lỗi sign-in resolver, User not found và kiểm tra cấu hình.
- [Backstage — Entity References](https://backstage.io/docs/features/software-catalog/references/): cách định danh và tham chiếu entity.

## Kết luận

**User entity**, **external account** và **Backstage user identity** là ba lớp dữ liệu có liên quan nhưng khác vai trò. User/Group trong Catalog mô tả con người và cơ cấu tổ chức; Authentication Provider xác thực tài khoản bên ngoài; Sign-In Resolver ánh xạ kết quả xác thực thành user identity cùng ownership references trong Backstage. Với DEVOPS_BACKSTAGE, việc đồng bộ User/Group từ nguồn sự thật, dùng định danh ổn định và cấu hình resolver có kiểm soát giúp portal hiển thị ownership chính xác, hỗ trợ onboarding và bảo vệ quyền truy cập trong suốt vòng đời nhân sự.
