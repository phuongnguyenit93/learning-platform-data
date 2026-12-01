# Đồng bộ người dùng hoặc nhóm từ nguồn danh tính được chọn

## Mục tiêu học tập

Sau bài học thuộc chương **Tổ chức và danh tính**, bạn có thể:

1. Phân biệt nguồn dữ liệu tổ chức (directory) với nhà cung cấp xác thực dùng để đăng nhập Backstage.
2. Chọn nguồn có thẩm quyền cho User, Group và quan hệ thành viên.
3. Cấu hình provider có sẵn để đồng bộ tổ chức từ Microsoft Entra ID, LDAP hoặc GitHub.
4. Ánh xạ dữ liệu nguồn thành entity User/Group, giữ định danh ổn định và lọc dữ liệu phù hợp.
5. Kết nối danh tính đăng nhập với User entity trong Catalog bằng sign-in resolver.
6. Kiểm tra độ mới, membership, quyền, lỗi đồng bộ và quá trình chuyển giao khi người dùng hoặc nhóm thay đổi.

Trong mô-đun **DEVOPS_BACKSTAGE**, Backstage dùng Software Catalog để hiển thị chủ sở hữu service, nhóm phát triển, người liên hệ và các quan hệ tổ chức. Muốn những thông tin này đáng tin cậy, portal cần đồng bộ User và Group từ một nguồn tổ chức có thẩm quyền. Bài học tập trung vào cách chọn nguồn, cấu hình provider, ánh xạ membership và liên kết dữ liệu đó với danh tính người đăng nhập.

## 1. Hai luồng khác nhau: dữ liệu tổ chức và đăng nhập

Một nhầm lẫn phổ biến là xem việc cấu hình OAuth/OIDC đồng nghĩa với việc Backstage đã có dữ liệu nhân sự và nhóm. Thực tế, đây là hai luồng độc lập:

- **Đồng bộ tổ chức vào Catalog:** đưa các bản ghi User, Group và quan hệ thành viên từ directory hoặc nền tảng quản lý tổ chức vào Software Catalog.
- **Xác thực và đăng nhập:** kiểm tra người dùng qua OIDC, OAuth hoặc provider phù hợp, sau đó ánh xạ danh tính bên ngoài thành một Backstage user identity.

Sơ đồ tổng quan:

```mermaid
flowchart TB
  DIR["Nguồn tổ chức có thẩm quyền<br/>Entra ID / LDAP / GitHub / GitLab"]
  PROVIDER["Catalog Entity Provider"]
  CATALOG["Software Catalog<br/>User + Group + membership"]
  IDP["Identity Provider<br/>OIDC / OAuth / SSO"]
  RESOLVER["Sign-in Resolver<br/>external identity → User entity"]
  USER["Backstage user identity<br/>user ref + ownership refs"]
  PORTAL["Backstage UI / plugins"]
  DIR --> PROVIDER
  PROVIDER --> CATALOG
  IDP --> RESOLVER
  CATALOG --> RESOLVER
  RESOLVER --> USER
  USER --> PORTAL
  CATALOG --> PORTAL
```

Ví dụ: Microsoft Entra ID có thể là nguồn dữ liệu User/Group, trong khi một OIDC provider khác đảm nhiệm đăng nhập. Backstage cần cả provider đồng bộ tổ chức lẫn sign-in resolver để liên kết tài khoản đăng nhập với User entity đúng.

GitHub Org provider cũng có thể đưa User và Group vào Catalog, nhưng bản thân provider đó **không cung cấp authentication**. Cần cấu hình GitHub Auth hoặc một hệ thống SSO riêng cho luồng đăng nhập. [GitHub Organizational Data](https://backstage.io/docs/integrations/github/org/)

## 2. Chọn nguồn có thẩm quyền

Trước khi cài provider, hãy xác định hệ thống nào thực sự quản lý từng loại dữ liệu. Một tổ chức có thể có nhiều bản sao của tên nhóm hoặc email, nhưng chỉ nên có một nơi được quyền quyết định giá trị chính thức cho mỗi trường.

| Dữ liệu | Nguồn có thể có thẩm quyền | Vai trò trong Backstage |
| --- | --- | --- |
| Định danh nhân viên | HR directory, Entra ID, LDAP hoặc directory doanh nghiệp | Xác định User ổn định |
| Tên hiển thị và email công việc | Directory đã được tổ chức xác minh | Hiển thị hồ sơ và hỗ trợ liên hệ |
| Thành viên của nhóm | Directory/IdP hoặc hệ thống quản lý team | Tạo quan hệ User–Group |
| Cấu trúc nhóm cha/con | Directory hoặc quy ước tổ chức | Tạo cây Group |
| Nhóm GitHub/GitLab | Nền tảng SCM | Có thể phản ánh team kỹ thuật hoặc nhóm repository |
| Quyền đăng nhập Backstage | Chính sách sign-in và IdP | Quyết định ai được xác thực và ánh xạ thành identity |
| Quyền deploy, sửa repo hoặc cloud | Hệ thống đích và policy tương ứng | Không được suy ra chỉ từ membership trong Catalog |

Không phải mọi nhóm trong GitHub hoặc GitLab đều là nhóm tổ chức chính thức. Ví dụ, một GitHub team có thể chỉ được tạo để cấp quyền cho một repository. Nếu import tất cả các team đó thành Group nghiệp vụ, trang Ownership có thể trở nên nhiễu. Hãy chọn nguồn phản ánh đúng trách nhiệm mà portal cần hiển thị.

### Nguyên tắc chọn nguồn

1. **Một chủ quản cho mỗi trường:** xác định nơi được quyền sửa tên, email, membership và cấu trúc nhóm.
2. **Định danh bền vững:** ưu tiên object ID hoặc mã nhân sự bất biến; tránh dùng email làm định danh duy nhất nếu email có thể đổi.
3. **Phạm vi nhập rõ ràng:** chỉ import user và group thuộc phạm vi Backstage cần hỗ trợ.
4. **Quan hệ có thể kiểm chứng:** membership phải phản ánh quan hệ trực tiếp và có quy tắc rõ với nhóm lồng nhau.
5. **Quy trình offboarding:** xác định cách xử lý tài khoản bị khóa, nhân viên nghỉ việc, nhóm giải thể hoặc đổi tên.
6. **Khả năng truy vết:** biết entity nào đến từ provider nào và lần đồng bộ gần nhất có thành công không.

Nếu tổ chức dùng SCIM để cung cấp dữ liệu directory, hãy xác định connector tương thích với phiên bản Backstage đang triển khai. SCIM là giao thức trao đổi thông tin danh tính; không nên giả định mọi ứng dụng Backstage đều cài sẵn một SCIM provider. Khi chưa có provider phù hợp, có thể xây dựng custom entity provider để đọc API SCIM, chuyển đổi User/Group và quản lý vòng đời các entity đó.

## 3. User và Group trong Software Catalog

Backstage biểu diễn con người bằng entity User và nhóm bằng entity Group. Entity ref có dạng:

```text
user:default/jdoe
group:default/team-billing
```

`kind`, `namespace` và `name` kết hợp tạo định danh. Khi tích hợp nhiều directory hoặc nhiều tổ chức, namespace giúp tránh trùng tên; cần thống nhất quy tắc đặt tên trước khi import số lượng lớn.

### Ví dụ User

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jdoe
  annotations:
    corp.example.com/employee-id: "E10482"
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@example.com
  memberOf:
    - team-billing
```

`spec.profile` chứa thông tin hiển thị như display name, email và picture. `spec.memberOf` là danh sách Group mà User trực tiếp tham gia; trường này phải có mặt, có thể là danh sách rỗng nếu người dùng chưa thuộc nhóm nào.

Annotation `corp.example.com/employee-id` trong ví dụ là khóa minh họa do tổ chức tự định nghĩa để giữ liên kết tới định danh nguồn. Không đưa dữ liệu nhạy cảm không cần thiết vào metadata Catalog.

### Ví dụ Group

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-billing
spec:
  type: team
  profile:
    displayName: Billing Team
    email: team-billing@example.com
  parent: engineering
  children: []
```

`spec.type` phân loại Group theo quy ước của tổ chức, ví dụ `team`, `business-unit`, `product-area` hoặc `root`. `spec.parent` biểu diễn Group cha trực tiếp; `spec.children` là danh sách Group con trực tiếp và phải có mặt, kể cả khi danh sách rỗng. `spec.members` có thể dùng để khai báo User thành viên trực tiếp.

Trong mô hình trên, membership được khai báo ở User bằng `memberOf`, còn Group dùng `parent`/`children` để mô tả cấu trúc nhóm. Descriptor format cũng hỗ trợ `Group.spec.members`. Khi thiết kế nguồn đồng bộ, chọn cách biểu diễn membership nhất quán và tránh để hai nguồn khai báo mâu thuẫn về cùng một quan hệ.

Catalog tạo relations từ những khai báo này:

| Khai báo | Relation được tạo |
| --- | --- |
| User `spec.memberOf: [team-billing]` | User có `memberOf` tới Group; Group có quan hệ ngược `hasMember` |
| Group `spec.parent: engineering` | Group con có `childOf` tới Group cha; Group cha có `parentOf` |
| Group `spec.children: [team-billing]` | Group cha có `parentOf` tới Group con; chiều ngược là `childOf` |
| Group `spec.members: [jdoe]` | Group có `hasMember` tới User; chiều ngược là `memberOf` |

User membership trong descriptor là **membership trực tiếp**. Không nên tự thêm tất cả nhóm cha vào `spec.memberOf` chỉ để làm cho danh sách trông đầy đủ; cấu trúc Group đã mô tả quan hệ cha/con.

## 4. Đồng bộ từ Microsoft Entra ID

Nếu tổ chức dùng Microsoft Entra ID (trước đây là Azure Active Directory), Backstage có module Catalog provider đọc User và Group qua Microsoft Graph API.

### Cài provider

Từ thư mục gốc ứng dụng Backstage:

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-msgraph
```

Thêm module vào backend:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-msgraph'));
```

Provider này không nhất thiết đã được cài trong ứng dụng mới. Sau khi thêm dependency và backend module, cấu hình `catalog.providers.microsoftGraphOrg` trong `app-config.yaml`.

### Cấu hình minh họa

```yaml
catalog:
  providers:
    microsoftGraphOrg:
      default:
        tenantId: ¤{AZURE_TENANT_ID}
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

Các filter trên chỉ là ví dụ lựa chọn user và group phù hợp với một kiểu tổ chức. Cần điều chỉnh theo loại group, quy tắc membership, guest account và chính sách directory của doanh nghiệp. Không sao chép filter mẫu mà chưa kiểm tra tập kết quả.

### Quyền truy cập Microsoft Graph

Khi dùng App Registration hoặc Managed Identity, provider cần các Application permissions phù hợp. Tài liệu hiện hành nêu các quyền mặc định thường dùng:

- `GroupMember.Read.All`
- `User.Read.All`

Những quyền này có thể yêu cầu administrator consent. Nên dùng danh tính chỉ đọc và giới hạn quyền theo nhu cầu provider. Khi triển khai trên nền tảng hỗ trợ Managed Identity, ưu tiên workload identity thay vì lưu client secret dài hạn nếu phù hợp.

Với local development, có thể xác thực qua Azure CLI hoặc Azure PowerShell. Khi dùng client secret, cấp qua biến môi trường như `AZURE_CLIENT_SECRET`, không commit vào file cấu hình.

### Tenant lớn

Provider tiêu chuẩn có thể tải một lượng lớn dữ liệu vào bộ nhớ. Với tenant rất lớn, Backstage có module incremental ingestion cho Microsoft Graph để xử lý theo trang và tiếp tục từ cursor khi tiến trình khởi động lại. Module incremental có một số giới hạn về tùy chọn membership và nested groups; cần đối chiếu tài liệu trước khi chọn.

Tài liệu: [Microsoft Entra Tenant Data](https://backstage.io/docs/integrations/azure/org/).

## 5. Đồng bộ từ LDAP hoặc Active Directory

Nếu tổ chức quản lý danh tính qua LDAP hoặc Active Directory, có thể dùng `@backstage/plugin-catalog-backend-module-ldap`.

### Cài provider

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-ldap
```

Thêm backend module:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-ldap'));
```

### Cấu hình minh họa

```yaml
catalog:
  providers:
    ldapOrg:
      default:
        target: ldaps://directory.example.com
        bind:
          dn: uid=backstage-reader,ou=service-accounts,dc=example,dc=com
          secret: ¤{LDAP_SECRET}
        users:
          - dn: ou=people,dc=example,dc=com
            options:
              filter: (uid=*)
        groups:
          - dn: ou=groups,dc=example,dc=com
            options:
              filter: (objectClass=groupOfNames)
        schedule:
          frequency: PT1H
          timeout: PT15M
```

Các DN, object class và filter phải được điều chỉnh theo schema LDAP thực tế. Một số directory dùng `groupOfNames`, một số dùng `groupOfUniqueNames`, `posixGroup` hoặc schema riêng. Không giả định mọi server đều có cùng thuộc tính `memberOf`.

### Mapping thuộc tính

LDAP provider cho phép cấu hình `map` và `set` để chuyển thuộc tính LDAP thành trường entity. Ví dụ, thuộc tính `displayName` có thể ánh xạ sang `spec.profile.displayName`, hoặc một thuộc tính mô tả nội bộ sang `metadata.description`. Cần kiểm tra mapping trên một số bản ghi thực tế trước khi bật đồng bộ toàn bộ directory.

Kết nối production nên dùng LDAPS hoặc TLS được cấu hình đúng, service account chỉ có quyền đọc các OU cần thiết và secret bind password được quản lý ngoài Git. Tránh dùng tài khoản directory có quyền quản trị.

Tài liệu: [LDAP Organizational Data](https://backstage.io/docs/integrations/ldap/org/).

## 6. Đồng bộ từ GitHub hoặc GitLab

Một số tổ chức quản lý team kỹ thuật và membership trực tiếp trong nền tảng SCM. Backstage có provider để import dữ liệu tổ chức từ GitHub/GitHub Enterprise hoặc GitLab.

### GitHub Org provider

Cài package:

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github-org
```

Thêm module:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github-org'));
```

Cấu hình ví dụ:

```yaml
catalog:
  providers:
    githubOrg:
      - id: production
        githubUrl: https://github.com
        orgs:
          - example-org
        schedule:
          initialDelay: { seconds: 30 }
          frequency: { hours: 1 }
          timeout: { minutes: 50 }
```

`id` của provider cần ổn định. Thay đổi ID có thể làm entity bị orphan hoặc gây xung đột vì Catalog dùng ID này để xác định nguồn quản lý. Provider tạo User và Group theo tổ chức/team trên GitHub; namespace của Group phụ thuộc số tổ chức được cấu hình.

Provider cần credential và quyền đọc tổ chức phù hợp. GitHub App thường cho mô hình cấp quyền và giới hạn tốt hơn token cá nhân trong môi trường tổ chức. GitHub Org provider chỉ nhập dữ liệu tổ chức; nó không cấu hình sign-in cho Backstage.

Provider hỗ trợ đồng bộ theo lịch và có thể nhận sự kiện membership/team/organization thông qua EventsService khi tổ chức cấu hình webhook và event router phù hợp. Nếu chỉ dùng schedule, thay đổi membership sẽ xuất hiện theo chu kỳ đồng bộ.

Tài liệu: [GitHub Organizational Data](https://backstage.io/docs/integrations/github/org/).

### GitLab Org provider

GitLab cũng có provider tổ chức để nhập User và Group. Package cài đặt, backend module, quyền API và cấu hình cần đối chiếu theo phiên bản GitLab/Backstage đang sử dụng:

[GitLab Organizational Data](https://backstage.io/docs/integrations/gitlab/org/).

Không import mọi group hoặc subgroup một cách mặc định. Hãy chọn namespace, nhóm cha và phạm vi membership để dữ liệu trong Catalog phản ánh cấu trúc mà tổ chức muốn công bố.

## 7. Khi không có provider phù hợp: custom entity provider

Nếu nguồn tổ chức là HR platform, CMDB, SCIM endpoint hoặc hệ thống nội bộ, có thể xây dựng custom entity provider.

Provider tùy chỉnh nên thực hiện các trách nhiệm:

1. Kết nối tới API nguồn bằng credential có quyền đọc tối thiểu.
2. Phân trang và lấy đủ tập User/Group theo phạm vi đã chọn.
3. Chuyển đổi bản ghi nguồn thành entity `User` và `Group` đúng descriptor format.
4. Duy trì mapping giữa ID nguồn và entity ref Backstage.
5. Phát entity mới/cập nhật và loại bỏ entity đã bị xóa theo quy tắc có kiểm soát.
6. Ghi log và metric cho lần đồng bộ, số bản ghi, lỗi và độ trễ.

Ví dụ mapping khái niệm:

| Bản ghi nguồn | Entity Backstage | Mapping gợi ý |
| --- | --- | --- |
| Employee ID / immutable object ID | `metadata.name` hoặc annotation | Giữ định danh ổn định, không phụ thuộc display name |
| Full name | `spec.profile.displayName` | Dùng để hiển thị |
| Verified work email | `spec.profile.email` | Chỉ dùng nếu nguồn xác minh và được phép công bố |
| Department/team ID | Group entity ref | Chuẩn hóa namespace và name |
| Direct membership | `User.spec.memberOf` hoặc `Group.spec.members` | Chọn một quy ước nguồn rõ ràng |
| Parent group ID | `Group.spec.parent` | Xây dựng cấu trúc tổ chức |
| Account disabled / terminated | Quy tắc lọc hoặc lifecycle riêng theo policy | Xử lý offboarding có chủ đích |

Không nên dùng tên hiển thị làm định danh vì tên có thể thay đổi hoặc trùng nhau. Nếu cần đổi `metadata.name`, hãy xem đó là thay đổi entity ref và có kế hoạch cập nhật mọi tham chiếu.

### Entity provider và processor

Entity provider phù hợp để lấy và quản lý tập entity từ một hệ thống bên ngoài. Processor phù hợp để validate, chuẩn hóa hoặc tạo quan hệ trong chu trình xử lý Catalog. Không nên biến processor thành một tác vụ đồng bộ directory nặng, gọi API phân trang liên tục mỗi lần entity được xử lý.

Provider phải có ID ổn định và sở hữu rõ tập entity mà nó phát ra. Nếu có hai provider cùng phát một entity ref, Catalog có thể gặp xung đột nguồn. Trước khi import, cần xác định provider nào là nguồn chính của User và Group.

## 8. Liên kết đăng nhập với User entity

Khi người dùng đăng nhập qua OIDC/OAuth, Backstage cần ánh xạ danh tính ngoài thành entity ref nội bộ, ví dụ `user:default/jdoe`. Công việc này do **sign-in resolver** đảm nhiệm.

Ví dụ, nếu provider xác thực trả về email công việc đã được xác minh và User entity có cùng email đáng tin cậy, có thể chọn resolver tương ứng:

```yaml
auth:
  providers:
    oidc:
      production:
        signIn:
          resolvers:
            - resolver: emailMatchingUserEntityProfileEmail
```

Đây chỉ là phần cấu hình resolver minh họa; provider OIDC còn cần các thiết lập issuer, client ID, client secret, callback và cấu hình frontend phù hợp.

Email resolver chỉ an toàn khi provider xác thực cung cấp email có thẩm quyền, được xác minh hoặc được cấp từ nguồn tổ chức bất biến. Không dùng email do người dùng tự khai báo hoặc chưa xác minh làm bằng chứng duy nhất để liên kết tài khoản.

Với provider chuyên biệt, có thể dùng resolver theo ID/annotation của provider. Ví dụ, GitHub provider có resolver dựa trên annotation định danh người dùng; cần bảo đảm annotation được provider hoặc transformer tạo ra từ ID đáng tin cậy.

### Ownership references khi đăng nhập

Backstage user identity gồm:

- User entity reference của người đăng nhập, ví dụ `user:default/jdoe`.
- Tập ownership references mà người dùng được phép đại diện, thường bao gồm chính User và các Group trực tiếp mà User là thành viên.

Resolver có thể dùng Catalog User entity để tìm membership và tạo ownership claims. Vì vậy, việc đồng bộ Group/User chính xác giúp plugin và permission policy hiểu người dùng thuộc nhóm nào.

Theo cơ chế ownership resolution chuẩn, `memberOf` trực tiếp được dùng để xác định Group ownership; không nên mặc định mọi membership bắc cầu qua nhiều cấp Group đều tự động xuất hiện trong ownership claims. Nếu tổ chức cần tính membership lồng nhau, phải thiết kế và kiểm chứng resolver/policy tương ứng.

Không nên bật tùy chọn bỏ qua việc User tồn tại trong Catalog cho production nếu chưa đánh giá kỹ. Cấu hình kiểu `dangerouslyAllowSignInWithoutUserInCatalog` có thể cho phép tài khoản ngoài phạm vi onboarding đăng nhập và khiến ownership/permission không hoạt động như mong đợi.

Tài liệu: [Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/).

## 9. Lọc, chuẩn hóa và bảo vệ dữ liệu tổ chức

Không phải mọi trường directory đều nên được đưa vào Catalog. Hãy chỉ import dữ liệu cần cho việc khám phá, ownership và trải nghiệm portal.

### Lọc bản ghi

- Loại tài khoản dịch vụ, tài khoản thử nghiệm hoặc người dùng ngoài phạm vi nếu họ không cần xuất hiện trong portal.
- Xác định rõ cách xử lý guest, contractor, suspended và disabled users.
- Chỉ import các nhóm kỹ thuật/nghiệp vụ có ý nghĩa với ownership.
- Tránh import mailing list, security group hoặc nhóm quyền hệ thống như team sản phẩm nếu chúng không có trách nhiệm phần mềm.
- Với tổ chức lớn, dùng filter và pagination để giới hạn khối lượng dữ liệu.

### Chuẩn hóa định danh

- Chọn quy tắc `metadata.name` ổn định, chữ thường và không phụ thuộc display name.
- Dùng namespace nhất quán khi có nhiều nguồn hoặc nhiều tổ chức.
- Giữ external immutable ID trong annotation nếu cần truy vết.
- Chuẩn hóa email về dạng được nguồn xác minh; tránh tạo nhiều User entity cho cùng một người.
- Xác định quy tắc đổi tên, hợp nhất và tách nhóm.

### Bảo vệ dữ liệu cá nhân

- Chỉ công bố email công việc hoặc ảnh đại diện khi chính sách tổ chức cho phép.
- Không đưa số giấy tờ, địa chỉ nhà, số điện thoại cá nhân, dữ liệu nhân sự nhạy cảm hoặc thông tin không phục vụ developer portal vào Catalog.
- Hạn chế ai có thể truy cập dữ liệu directory qua Catalog API.
- Bảo vệ log provider, vì log có thể chứa ID, email hoặc lỗi trả về từ directory.
- Giữ credential đồng bộ trong secret manager hoặc biến môi trường của backend.

Catalog là nguồn dữ liệu có thể được nhiều plugin đọc. Một trường đã được import có thể xuất hiện trên giao diện hoặc API theo quyền truy cập của portal; hãy đánh giá khả năng hiển thị trước khi đồng bộ.

## 10. Membership, nhóm lồng nhau và quan hệ owner

Giả sử `jdoe` trực tiếp thuộc `team-billing`, còn `team-billing` là nhóm con của `engineering`.

```mermaid
flowchart TB
  U["User: jdoe"] -->|"memberOf"| T["Group: team-billing"]
  T -->|"childOf"| E["Group: engineering"]
  E -->|"parentOf"| T
  T -->|"hasMember"| U
```

Khai báo membership trực tiếp trên User:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jdoe
spec:
  profile:
    displayName: Jane Doe
  memberOf:
    - team-billing
```

Khai báo cấu trúc Group:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-billing
spec:
  type: team
  parent: engineering
  children: []
```

Quan hệ `memberOf` mô tả thành viên trực tiếp; `childOf` mô tả cấu trúc nhóm. Hai loại quan hệ phục vụ mục đích khác nhau. Khi Component khai báo `spec.owner: group:default/team-billing`, Catalog tạo quan hệ ownership tới Group đó. Người dùng thuộc nhóm có thể được xem là có ownership claim phù hợp khi sign-in resolver tính membership.

Đừng dùng membership như quyền truy cập ngầm. Một người thuộc `team-billing` không tự động được deploy production hoặc đọc secret. Backstage Permission Framework và hệ thống đích vẫn phải kiểm tra quyền của từng hành động.

## 11. Lịch đồng bộ, thay đổi và xóa entity

Organization provider thường chạy theo lịch và có thể hỗ trợ sự kiện. Khi chọn lịch, cân nhắc:

- Số lượng User và Group.
- Rate limit và thời gian phản hồi của directory.
- Mức độ thường xuyên thay đổi membership.
- Thời gian chấp nhận được để portal phản ánh thay đổi.
- Khả năng chạy đồng bộ đồng thời và tải backend.

Không đặt chu kỳ quá ngắn chỉ để thấy thay đổi nhanh hơn. Với GitHub provider, có thể tích hợp webhook/event router để cập nhật theo sự kiện; với Entra/LDAP, lịch đồng bộ cần phù hợp kích thước directory và giới hạn API.

### Khi người dùng đổi thông tin

Provider cần cập nhật profile và membership mà không tạo User entity mới. Định danh ổn định giúp giữ nguyên các tham chiếu owner và lịch sử.

### Khi người dùng bị khóa hoặc rời tổ chức

Tổ chức phải chọn policy rõ ràng: ngừng import User, giữ entity với trạng thái phù hợp, hoặc loại bỏ entity khỏi Catalog. Cần cân nhắc các Component vẫn đang trỏ tới Group/User đó và cập nhật owner nếu nhóm đã chuyển giao.

### Khi nhóm đổi tên hoặc giải thể

Nếu đổi `metadata.name`, entity ref thay đổi. Phải cập nhật `spec.owner`, `memberOf`, `parent`, `children` và các tham chiếu khác. Nếu chỉ đổi display name, giữ entity ref ổn định để không phá quan hệ.

### Khi provider gặp lỗi

Không diễn giải một lần API timeout, thiếu credential hoặc lỗi phân trang thành việc toàn bộ User/Group đã bị xóa. Provider cần phân biệt lỗi đọc dữ liệu với xác nhận xóa thực sự, có retry/backoff và chỉ phát thay đổi xóa khi nguồn đã được đọc thành công theo hợp đồng.

Với provider có `id`, giữ ID ổn định qua các lần triển khai. Thay đổi provider ID có thể khiến Catalog xem tập entity cũ và mới là hai nguồn khác nhau, dẫn tới orphan hoặc xung đột.

## 12. Kiểm tra sau khi đồng bộ

Sau khi bật provider, không chỉ nhìn thấy một User trên giao diện rồi kết luận tích hợp đã đúng. Cần kiểm tra dữ liệu, quan hệ và luồng đăng nhập.

### Kiểm tra User và Group

Catalog API có thể truy vấn entity theo định danh:

```text
GET /api/catalog/entities/by-name/user/default/jdoe
GET /api/catalog/entities/by-name/group/default/team-billing
```

Xác minh:

- `kind`, `metadata.namespace`, `metadata.name` đúng và không trùng.
- `spec.profile` chứa thông tin cần thiết, không có dữ liệu thừa.
- `User.spec.memberOf` thể hiện đúng membership trực tiếp.
- `Group.spec.parent`, `children` và `members` phù hợp mô hình đã chọn.
- Relations `memberOf`, `hasMember`, `childOf`, `parentOf` trỏ tới entity đích tồn tại.
- Provider/location metadata cho thấy nguồn quản lý đúng.

### Kiểm tra đăng nhập

1. Đăng nhập bằng một tài khoản đã được đồng bộ.
2. Xác nhận sign-in resolver ánh xạ đúng User entity ref.
3. Kiểm tra ownership references có User và Group dự kiến.
4. Thử một tài khoản không thuộc phạm vi được phép và xác nhận đăng nhập bị từ chối theo policy.
5. Kiểm tra permission trên thao tác nhạy cảm; xác minh membership không tự cấp quyền ngoài dự kiến.

### Chỉ số vận hành

| Chỉ số | Ý nghĩa |
| --- | --- |
| Số User/Group được đồng bộ | Phát hiện dữ liệu tăng/giảm bất thường |
| Thời điểm đồng bộ thành công gần nhất | Biết dữ liệu directory mới đến đâu |
| Tỷ lệ provider run thành công | Đo độ tin cậy tích hợp |
| Processing errors / duplicate entity refs | Phát hiện dữ liệu sai hoặc xung đột nguồn |
| User không có Group trực tiếp | Phát hiện mapping membership thiếu, nếu chính sách yêu cầu |
| Owner ref không tồn tại | Phát hiện service đang trỏ tới Group/User không có trong Catalog |
| Sign-in resolver failures | Phát hiện mapping tài khoản không tìm được User entity |

## 13. Tình huống đầu cuối: onboarding một thành viên mới

**Bối cảnh:** nhân viên mới Jane được thêm vào directory và thuộc nhóm Billing. Backstage cần hiển thị Jane trong Catalog, cho phép đăng nhập và xác định đúng ownership.

| Bước | Hệ thống | Kết quả |
| --- | --- | --- |
| 1 | HR/Entra ID hoặc LDAP | Tạo user và membership chính thức |
| 2 | Catalog organization provider | Đọc user/group theo filter và schedule |
| 3 | Entity mapping/transformer | Tạo `user:default/jdoe` và quan hệ membership |
| 4 | Catalog processing/stitching | Final User/Group entities và relations được cập nhật |
| 5 | OIDC/OAuth provider | Xác thực thông tin đăng nhập của Jane |
| 6 | Sign-in resolver | Ánh xạ external identity sang `user:default/jdoe` |
| 7 | Backstage identity | Tạo identity và ownership references phù hợp |
| 8 | Portal/permission policy | Hiển thị dữ liệu và cho phép các hành động đúng quyền |

Nếu Jane đăng nhập được nhưng không thấy ownership của `team-billing`, hãy kiểm tra `memberOf`, entity Group, relation và resolver. Nếu Jane không đăng nhập được dù User entity đã tồn tại, hãy kiểm tra identity mapping, email/annotation dùng để match và cấu hình sign-in provider.

## 14. Bài thực hành

**Bối cảnh:** công ty có Microsoft Entra ID quản lý nhân viên và nhóm; Backstage dùng OIDC để đăng nhập. Nhóm Billing có User, Group và các Component do nhóm sở hữu.

**Yêu cầu:**

1. Chọn package và cấu hình Catalog provider để đồng bộ User/Group từ Entra ID.
2. Viết mẫu User và Group entity với membership trực tiếp và cấu trúc nhóm cha/con.
3. Xác định external immutable ID nào sẽ được giữ để ánh xạ ổn định sang `metadata.name` hoặc annotation.
4. Cấu hình sign-in resolver liên kết email đã xác minh từ OIDC với User entity.
5. Chỉ ra quyền Microsoft Graph tối thiểu cần cấp và cách quản lý credential.
6. Mô tả cách xử lý user disabled, group renamed và lỗi đồng bộ tạm thời.
7. Đề xuất kiểm tra Catalog API, relations, ownership claims và permission sau onboarding.

**Tiêu chí hoàn thành:** User và Group được đồng bộ đúng nguồn; membership trực tiếp và hierarchy không mâu thuẫn; sign-in resolver ánh xạ đúng người; quyền directory ở mức đọc tối thiểu; thay đổi hoặc lỗi nguồn không gây xóa dữ liệu ngoài ý muốn.

## 15. Câu hỏi tự kiểm tra

1. Vì sao Organization Entity Provider và OAuth/OIDC Auth Provider là hai thành phần khác nhau?
2. User và Group được biểu diễn bằng kind nào trong Catalog?
3. `User.spec.memberOf` có biểu diễn cả membership bắc cầu qua nhóm cha không?
4. Khi nào nên dùng Microsoft Graph provider, LDAP provider hoặc GitHub Org provider?
5. Vì sao provider ID phải ổn định?
6. Email có phải lúc nào cũng là định danh tốt để liên kết đăng nhập với User entity không?
7. Vì sao membership trong Catalog không tự cấp quyền deploy?
8. Khi provider timeout, vì sao không nên coi tập kết quả rỗng là yêu cầu xóa toàn bộ User/Group?

**Gợi ý:** Org provider đưa User/Group vào Catalog còn Auth provider xác thực; `memberOf` là membership trực tiếp; chọn provider theo nguồn có thẩm quyền; ID provider và entity ref cần ổn định; email phải được xác minh và có thẩm quyền; authorization phải kiểm tra riêng; lỗi đọc dữ liệu cần được phân biệt với xóa thật.

## Tài liệu tham khảo

- [Backstage – Descriptor Format: Group](https://backstage.io/docs/features/software-catalog/descriptor-format/#kind-group) — cấu trúc Group, parent, children và members.
- [Backstage – Descriptor Format: User](https://backstage.io/docs/features/software-catalog/descriptor-format/#kind-user) — User profile và membership trực tiếp.
- [Backstage – Microsoft Entra Tenant Data](https://backstage.io/docs/integrations/azure/org/) — đồng bộ User/Group qua Microsoft Graph.
- [Backstage – LDAP Organizational Data](https://backstage.io/docs/integrations/ldap/org/) — đồng bộ directory qua LDAP.
- [Backstage – GitHub Organizational Data](https://backstage.io/docs/integrations/github/org/) — nhập User và Group từ GitHub Organization.
- [Backstage – GitLab Organizational Data](https://backstage.io/docs/integrations/gitlab/org/) — nhập User và Group từ GitLab.
- [Backstage – Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/) — ánh xạ danh tính bên ngoài sang Backstage identity.
- [Backstage – Authentication](https://backstage.io/docs/auth/) — cấu hình đăng nhập và các provider xác thực.

Ví dụ trong bài là cấu hình tham khảo. Package, schema, filter, quyền directory, cách mapping và hành vi provider cần được kiểm tra theo phiên bản Backstage cùng chính sách danh tính thực tế của tổ chức.
