# Khai báo thành viên, nhóm cha và cơ cấu tổ chức

## Mục tiêu học tập

Sau bài học thuộc chương **Tổ chức và danh tính** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Mô hình hóa nhân viên, nhóm, nhóm cha và nhóm con bằng entity **User** và **Group** trong Software Catalog.
2. Khai báo đúng các trường **spec.profile**, **spec.memberOf**, **spec.members**, **spec.parent** và **spec.children**.
3. Đọc các relation **memberOf**, **hasMember**, **childOf** và **parentOf**, đồng thời phân biệt thành viên trực tiếp với thành viên kế thừa.
4. Chọn nguồn đồng bộ tổ chức phù hợp như GitHub, GitLab, Microsoft Entra ID hoặc LDAP.
5. Kết nối danh tính từ nhà cung cấp đăng nhập với User entity của Backstage bằng sign-in resolver.
6. Xử lý sai lệch nhóm, thành viên, namespace và ownership mà không biến metadata Catalog thành cơ chế phân quyền runtime.

## 1. Vì sao portal cần mô hình tổ chức?

Một developer portal chỉ hữu ích khi lập trình viên biết dịch vụ nào thuộc trách nhiệm của ai, tìm đúng người hỗ trợ và hiểu các nhóm liên hệ với nhau như thế nào. Ví dụ, Component **payment-api** có thể thuộc Group **payments**; Group này là nhóm con của đơn vị **engineering**; một người dùng có thể tham gia cả nhóm **payments** và nhóm trực vận hành **oncall**.

Nếu Catalog chỉ có Component và Resource mà không có User/Group, thông tin **spec.owner** sẽ trỏ tới một nhóm không tồn tại hoặc không có hồ sơ để người dùng điều hướng đến. Việc quản lý danh tính cũng trở nên khó khăn: khi người dùng đăng nhập qua SSO, Backstage cần ánh xạ danh tính bên ngoài sang một định danh người dùng nhất quán trong hệ sinh thái Backstage.

Backstage mô hình hóa dữ liệu tổ chức bằng hai kind chính:

- **User:** một người dùng, chẳng hạn nhân viên, nhà thầu hoặc cộng tác viên.
- **Group:** một nhóm tổ chức, chẳng hạn team phát triển, bộ phận, đơn vị kinh doanh hoặc nhóm cộng đồng.

Các entity này thuộc Software Catalog, có thể được khai báo thủ công hoặc đồng bộ từ nguồn dữ liệu tổ chức. Chúng giúp tạo quan hệ thành viên, cấu trúc nhóm và ownership để các trang Catalog có thể hiển thị ngữ cảnh tổ chức.

### 1.1. Ba lớp cần phân biệt

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Nguồn tổ chức | Ai là nhân viên, nhóm nào tồn tại và ai thuộc nhóm nào? | Microsoft Entra ID, LDAP, GitHub Organization, GitLab |
| Catalog User/Group | Backstage biểu diễn người và nhóm bằng entity nào? | user:default/mai, group:default/payments |
| Danh tính đăng nhập | Người đang đăng nhập được ánh xạ thành User nào và có ownership references nào? | OIDC/GitHub Auth + sign-in resolver |

Nguồn tổ chức và nhà cung cấp xác thực có thể là hai hệ thống khác nhau. Ví dụ, công ty dùng Microsoft Entra ID để đăng nhập nhưng dùng GitHub Organization làm nguồn team; Backstage cần một quy tắc ánh xạ rõ ràng để hai nguồn cùng quy chiếu tới đúng User và Group.

**Org data provider không phải auth provider.** Provider nhập User/Group vào Catalog; auth provider xác minh phiên đăng nhập. Sign-in resolver kết nối hai khái niệm bằng cách ánh xạ danh tính bên ngoài sang Backstage identity.

## 2. Cấu trúc Group và User

Cả hai entity dùng **apiVersion: backstage.io/v1alpha1**, **kind** tương ứng và phần **metadata** chung. Trường **spec** phụ thuộc kind.

### 2.1. Group: mô hình một nhóm

Một Group mô tả team, đơn vị hoặc tập hợp người. Các trường quan trọng:

| Trường | Bắt buộc? | Ý nghĩa |
| --- | --- | --- |
| spec.type | Có | Phân loại nhóm, ví dụ team, business-unit, product-area, root |
| spec.profile | Không | Thông tin hiển thị như displayName, email, picture |
| spec.parent | Không | Nhóm cha trực tiếp; một Group tối đa có một parent |
| spec.children | Có | Danh sách nhóm con trực tiếp; có thể là [] |
| spec.members | Không | Danh sách User là thành viên trực tiếp của nhóm |

spec.children phải luôn hiện diện trong Group descriptor, kể cả khi nhóm chưa có nhóm con. spec.parent có thể không có nếu đây là nhóm ở gốc cây; Catalog hỗ trợ nhiều cây tổ chức độc lập.

Ví dụ Group Engineering:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  namespace: default
  name: engineering
  description: Khối kỹ thuật
spec:
  type: business-unit
  profile:
    displayName: Engineering
    email: engineering@example.com
  children:
    - group:default/platform
    - group:default/payments
  members: []
~~~

Ví dụ Group Payments là nhóm con:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  namespace: default
  name: payments
  description: Nhóm phát triển dịch vụ thanh toán
spec:
  type: team
  profile:
    displayName: Payments Team
    email: payments@example.com
  parent: group:default/engineering
  children: []
  members:
    - user:default/mai
    - user:default/an
~~~

spec.type là taxonomy do tổ chức quy định; Backstage không áp một danh sách giá trị cố định cho mọi tổ chức. Có thể thống nhất business-unit, team, product-area và root, sau đó dùng cùng cách phân loại trong toàn Catalog.

### 2.2. User: mô hình một người dùng

User đại diện một người. Profile chỉ phục vụ hiển thị và liên hệ; các trường displayName, email và picture đều tùy chọn.

Trường membership quan trọng là **spec.memberOf**:

- Đây là danh sách Group mà User là thành viên trực tiếp.
- Trường này bắt buộc phải có, nhưng có thể là danh sách rỗng [].
- Mỗi phần tử là entity reference của một Group.
- Danh sách không bảo đảm thứ tự.

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  namespace: default
  name: mai
  annotations:
    github.com/user-id: '12345678'
spec:
  profile:
    displayName: Mai Nguyen
    email: mai@example.com
  memberOf:
    - group:default/payments
    - group:default/oncall
~~~

Annotation github.com/user-id là ví dụ về mã định danh GitHub dùng cho resolver tương ứng; nó không phải field bắt buộc của mọi User và chỉ có ý nghĩa nếu cấu hình tích hợp/auth dùng đến nó.

Nếu một User chưa thuộc nhóm nào, vẫn khai báo:

~~~yaml
spec:
  profile:
    displayName: An Tran
  memberOf: []
~~~

Không bỏ hẳn memberOf khỏi User descriptor vì đây là trường bắt buộc theo descriptor format của Backstage.

### 2.3. Phân biệt Group và User

| Thuộc tính | Group | User |
| --- | --- | --- |
| Đại diện cho | Team, bộ phận, đơn vị, nhóm cộng đồng | Một người |
| spec.type | Bắt buộc | Không có trong schema User mặc định |
| spec.profile | Tùy chọn | Tùy chọn |
| Membership | spec.members tùy chọn | spec.memberOf bắt buộc |
| Cấu trúc cha/con | spec.parent tùy chọn, spec.children bắt buộc | Không có parent/children |
| Quan hệ tạo ra | hasMember, childOf, parentOf | memberOf |

Entity reference vẫn phải phân biệt kind, namespace và name. group:default/payments và user:default/payments là hai entity khác nhau dù phần name giống nhau.

## 3. Nhóm cha, nhóm con và quan hệ thành viên

Cơ cấu tổ chức trong Catalog có hai loại quan hệ độc lập:

1. **Quan hệ phân cấp nhóm:** một Group có thể có parent hoặc children.
2. **Quan hệ thành viên:** một User thuộc trực tiếp một hoặc nhiều Group.

Không nên đồng nhất nhóm cha với quyền thành viên. Một nhóm con có thể thuộc một bộ phận, nhưng điều đó không tự động có nghĩa mọi User của nhóm con được coi là thành viên trực tiếp của nhóm cha trong mọi phép tính.

### 3.1. Quan hệ phân cấp

Các field tạo relation:

| Field nguồn | Relation được tạo | Target |
| --- | --- | --- |
| Group spec.parent | childOf | Group cha trực tiếp |
| Group spec.children | parentOf | Các Group con trực tiếp |

Ví dụ:

~~~mermaid
flowchart TD
    ENG["Group: engineering"]
    PLAT["Group: platform"]
    PAY["Group: payments"]
    ONCALL["Group: oncall"]

    ENG -->|"parentOf"| PLAT
    ENG -->|"parentOf"| PAY
    PAY -->|"parentOf"| ONCALL
~~~

Trong sơ đồ, engineering có hai nhóm con trực tiếp; oncall có thể là nhóm con của payments. Một Group chỉ có tối đa một parent, nhưng có thể có nhiều children. Nếu một nhóm cần xuất hiện trong nhiều đơn vị tổ chức, cần xác định đâu là parent chính thức; các mối liên hệ chéo khác có thể được mô hình hóa bằng membership hoặc quan hệ riêng phù hợp, không khai báo nhiều spec.parent.

### 3.2. Quan hệ thành viên

Các field tạo relation:

| Field nguồn | Relation được tạo | Target |
| --- | --- | --- |
| User spec.memberOf | memberOf | Group trực tiếp |
| Group spec.members | hasMember | User trực tiếp |

Hai chiều là cách biểu diễn cùng một quan hệ. Ví dụ User Mai là thành viên của Payments:

~~~mermaid
flowchart LR
    U["User: mai"] -->|"memberOf"| G["Group: payments"]
    G -->|"hasMember"| U
~~~

Có thể khai báo membership từ phía User bằng spec.memberOf hoặc từ phía Group bằng spec.members. Nếu descriptor được quản lý thủ công ở cả hai phía, hãy giữ hai danh sách nhất quán. Với provider, hãy để provider tạo các trường và relations theo nguồn tổ chức thay vì chỉnh tay entity đã được provider quản lý.

### 3.3. Membership trực tiếp và membership kế thừa

Giả sử:

- Mai là thành viên trực tiếp của Group payments.
- Group payments là con của Group engineering.

Catalog mô tả hai sự thật khác nhau:

- Mai memberOf payments.
- payments childOf engineering.

User.spec.memberOf là danh sách nhóm trực tiếp, không phải danh sách membership bắc cầu. Không nên tự thêm engineering vào memberOf của Mai chỉ vì payments là nhóm con của Engineering, trừ khi chính sách tổ chức hoặc provider có chủ đích đưa membership kế thừa vào dữ liệu.

Điều này quan trọng với sign-in resolver: logic ownership chuẩn dựa trên quan hệ memberOf trực tiếp của User. Nếu muốn token có cả nhóm cha, cần thiết kế resolver/provider để tính toán rõ ràng; không giả định Catalog tự suy ra toàn bộ membership kế thừa từ cây Group.

Một số nguồn có semantics kế thừa riêng. Ví dụ GitLab Org provider có các tùy chọn INHERITED, DESCENDANTS và SHARED_FROM_GROUPS; đây là cấu hình riêng của GitLab provider, không phải thuộc tính chung của mọi Group trong Catalog.

## 4. Mô hình hóa một tổ chức hoàn chỉnh

Ví dụ một công ty có cơ cấu như sau:

~~~mermaid
flowchart TD
    ROOT["Group: engineering"]
    PLATFORM["Group: platform"]
    PAYMENTS["Group: payments"]
    ONCALL["Group: oncall"]
    MAI["User: mai"]
    AN["User: an"]
    LINH["User: linh"]

    ROOT -->|"parentOf"| PLATFORM
    ROOT -->|"parentOf"| PAYMENTS
    PAYMENTS -->|"parentOf"| ONCALL
    MAI -->|"memberOf"| PAYMENTS
    AN -->|"memberOf"| PAYMENTS
    LINH -->|"memberOf"| PLATFORM
    LINH -->|"memberOf"| ONCALL
~~~

Bộ descriptor tương ứng có thể gồm nhiều YAML documents trong một file:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: engineering
spec:
  type: business-unit
  profile:
    displayName: Engineering
  children:
    - group:default/platform
    - group:default/payments
---
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform
spec:
  type: team
  parent: group:default/engineering
  children: []
  members:
    - user:default/linh
---
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
spec:
  type: team
  parent: group:default/engineering
  children:
    - group:default/oncall
  members:
    - user:default/mai
    - user:default/an
---
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: oncall
spec:
  type: team
  parent: group:default/payments
  children: []
  members:
    - user:default/an
    - user:default/linh
---
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: mai
spec:
  profile:
    displayName: Mai Nguyen
  memberOf:
    - group:default/payments
---
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: an
spec:
  profile:
    displayName: An Tran
  memberOf:
    - group:default/payments
    - group:default/oncall
---
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: linh
spec:
  profile:
    displayName: Linh Pham
  memberOf:
    - group:default/platform
    - group:default/oncall
~~~

Đây là ví dụ đơn giản với namespace default. Trong tổ chức lớn có nhiều nguồn hoặc nhiều đơn vị có thể trùng tên nhóm, hãy dùng namespace có quy ước rõ ràng và entity reference đầy đủ.

### 4.1. Group không phải Domain hay System

Backstage còn có các kind Domain và System trong mô hình phần mềm:

- **Group** mô tả cơ cấu tổ chức và thành viên.
- **Domain** mô tả một bounded context hoặc vùng nghiệp vụ của phần mềm.
- **System** mô tả tập hợp Component và Resource có liên hệ.
- **Component** mô tả dịch vụ, website, thư viện hoặc đơn vị phần mềm.

Một Group có thể sở hữu Domain/System/Component thông qua spec.owner, nhưng Group không thay thế Domain hoặc System. Ví dụ payments là team chịu trách nhiệm, còn commerce là System chứa payment-api và database của nó.

### 4.2. Ownership và membership là hai relation khác nhau

- memberOf cho biết người dùng là thành viên của Group.
- ownedBy cho biết entity phần mềm có một owner chịu trách nhiệm.
- ownerOf là relation ngược của ownedBy.

Ví dụ payment-api có thể ownedBy Group payments. Khi Mai đăng nhập và có ownership reference tới group:default/payments, Backstage có thể xác định Mai là người có liên hệ ownership với Component đó. Điều này hỗ trợ hiển thị và những plugin sử dụng ownership claims.

**Ownership trong Catalog không phải RBAC của hệ thống ngoài.** Nó không tự cấp quyền deploy Kubernetes, truy cập cloud, đọc repository riêng tư hoặc chạy pipeline. Các quyền đó phải được thực thi bởi IAM, Git provider, CI/CD, Kubernetes và policy của từng hệ thống.

## 5. Khai báo thủ công User và Group

Với tổ chức nhỏ hoặc giai đoạn thử nghiệm, có thể khai báo dữ liệu tổ chức trong một file, ví dụ org.yaml, rồi đăng ký file đó làm Catalog location.

~~~yaml
catalog:
  locations:
    - type: file
      target: ../../org.yaml
      rules:
        - allow: [User, Group]
~~~

Đường dẫn target phụ thuộc vị trí file cấu hình và cách đóng gói ứng dụng. Nếu dùng URL trong Git, cần bảo đảm backend có quyền đọc repository và URL trỏ đến đúng branch/file.

Ưu điểm của khai báo thủ công:

- Dễ review bằng pull request.
- Lịch sử thay đổi nằm trong Git.
- Phù hợp khi tổ chức nhỏ và cơ cấu ít biến động.
- Có thể áp dụng quy tắc metadata nhất quán.

Hạn chế:

- Phải cập nhật membership khi nhân sự thay đổi.
- Dễ sai lệch với HR/IdP/SCM nếu có nhiều nguồn dữ liệu.
- Không thuận tiện khi có hàng nghìn User hoặc Group.
- Cần quy trình offboarding rõ ràng.

Khi dùng file tổ chức thủ công, nên xác định ai chịu trách nhiệm cập nhật và thời hạn cập nhật sau thay đổi nhân sự. Không để một file tĩnh trở thành bản sao lỗi thời của danh bạ công ty.

## 6. Đồng bộ User và Group từ GitHub Organization

GitHub Org provider nhập User và Group trực tiếp từ GitHub Organization hoặc GitHub Enterprise. Nó có thể tạo cây Group tương ứng với Organization/Team và tạo membership dựa trên dữ liệu thành viên GitHub.

### 6.1. Cài backend module

Provider không được cài mặc định. Cài package:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github-org
~~~

Đăng ký module trong backend system hiện đại:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github-org'));

// Các plugin và module khác của ứng dụng...
backend.start();
~~~

### 6.2. Cấu hình provider

Ví dụ đồng bộ Organization acme:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}

catalog:
  providers:
    githubOrg:
      - id: corporate-github
        githubUrl: https://github.com
        orgs:
          - acme
        schedule:
          initialDelay: { seconds: 30 }
          frequency: { hours: 1 }
          timeout: { minutes: 50 }
~~~

Các điểm cần chú ý:

- id là provider ID ổn định. Không đổi tùy tiện vì entity được gắn với provider này; thay đổi có thể dẫn đến orphan hoặc conflict.
- githubUrl phải khớp host trong GitHub integration.
- orgs giới hạn Organization được đồng bộ.
- schedule quy định lịch refresh.
- Có thể điều chỉnh pageSizes cho teams, team members và organization members khi gặp giới hạn truy vấn GraphQL.

Nếu cấu hình một Organization, Group được tạo thường dùng namespace default; nếu nhập nhiều Organization, namespace có thể được đặt theo tên Organization để tránh trùng entity reference. Cần kiểm tra hành vi namespace trước khi liên kết spec.owner từ các Component.

### 6.3. Webhook và transformer

GitHub Org provider hỗ trợ event topics liên quan đến installation, membership, organization và team. Có thể cài GitHub Events module để chuyển webhook thành event cho provider. Webhook cần gửi các sự kiện organization, team và membership; lịch schedule vẫn hữu ích để đối soát định kỳ.

Nếu muốn đổi cách ánh xạ User/Team, provider hỗ trợ custom transformer. Ví dụ có thể bổ sung email tổ chức đã xác minh vào User profile hoặc bỏ qua một số tài khoản kỹ thuật. Transformer phải giữ đúng schema User/Group và quy tắc định danh đã thống nhất.

### 6.4. GitHub Org provider không đăng nhập thay người dùng

Provider chỉ nhập User/Group. Muốn dùng GitHub để đăng nhập, cần cài và cấu hình GitHub auth provider riêng, rồi thiết lập sign-in resolver để ánh xạ GitHub identity sang User entity.

Không coi việc một người xuất hiện trong GitHub Organization là bằng chứng họ đã được phép đăng nhập Backstage. Auth provider và resolver vẫn phải áp dụng chính sách người dùng được phép truy cập.

## 7. Đồng bộ cơ cấu từ GitLab

GitLab Org provider nhập User và Group từ GitLab, bao gồm group/subgroup và membership. Cần cài hai package:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-gitlab @backstage/plugin-catalog-backend-module-gitlab-org
~~~

Đăng ký module:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend-module-gitlab-org'));
~~~

Ví dụ cấu hình GitLab SaaS:

~~~yaml
integrations:
  gitlab:
    - host: gitlab.com
      token: ${GITLAB_TOKEN}

catalog:
  providers:
    gitlab:
      engineeringOrg:
        host: gitlab.com
        orgEnabled: true
        group: acme/engineering
        relations:
          - INHERITED
          - DESCENDANTS
          - SHARED_FROM_GROUPS
        restrictUsersToGroup: true
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 3 }
~~~

Token cần scope read_api; User/Group được lấy là những đối tượng mà tài khoản cấp token có thể nhìn thấy. Với GitLab.com, khi orgEnabled: true, phải khai báo group để giới hạn ingestion trong group đó và các subgroup. Giá trị group không kết thúc bằng dấu /.

Các tùy chọn membership:

| Tùy chọn | Ý nghĩa |
| --- | --- |
| Không cấu hình relations | Thành viên trực tiếp của GitLab group được đưa vào Group tương ứng |
| INHERITED | Thành viên của group cha được tính là thành viên của subgroup |
| DESCENDANTS | Thành viên của subgroup được tính là thành viên của group cha |
| SHARED_FROM_GROUPS | Thành viên của các group được mời/chia sẻ được tính vào group mời |

Đây là cách GitLab provider mô phỏng membership semantics của GitLab. Chỉ bật các tùy chọn mà tổ chức thực sự muốn phản ánh trong Backstage; membership kế thừa có thể làm ownership references rộng hơn.

Với GitLab tự quản, phạm vi User mặc định có thể rộng hơn toàn bộ instance. Dùng restrictUsersToGroup: true hoặc các filter phù hợp nếu chỉ muốn nhập người dùng thuộc phạm vi tổ chức đang quản lý.

## 8. Đồng bộ từ Microsoft Entra ID

Microsoft Entra ID (trước đây là Azure Active Directory) có thể cung cấp User và Group qua Microsoft Graph API.

### 8.1. Cài module và cấu hình

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-msgraph
~~~

~~~ts
backend.add(import('@backstage/plugin-catalog-backend-module-msgraph'));
~~~

Ví dụ cấu hình:

~~~yaml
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
~~~

Filter Group ở ví dụ này chỉ chọn nhóm thỏa các điều kiện Microsoft Graph được nêu; nó không đại diện cho mọi loại Group trong tenant. Hãy điều chỉnh user.filter, group.filter, search hoặc các tham số membership theo loại nhóm mà tổ chức muốn đồng bộ.

### 8.2. Xác thực Microsoft Graph

Khi chạy trong Azure service hỗ trợ Managed Identity, có thể sử dụng danh tính được gán cho workload. Nếu dùng App Registration, provider cần các Application permissions Microsoft Graph như:

- GroupMember.Read.All
- User.Read.All

Các quyền này thường cần admin consent. Dùng Client Secret hoặc certificate qua biến môi trường/secret manager; không commit credential vào app-config.yaml.

### 8.3. Tenant lớn

Provider chuẩn tải dữ liệu theo tập lớn hơn trong bộ nhớ. Với tenant rất lớn, có module incremental ingestion xử lý từng trang và lưu cursor để tiếp tục sau khi pod khởi động lại. Tuy nhiên, provider incremental không hỗ trợ một số tùy chọn membership/subgroup như userGroupMember* và groupIncludeSubGroups; cần đánh đổi giữa bộ nhớ và khả năng mô hình hóa quan hệ.

Đừng bắt đầu bằng việc nhập toàn bộ tenant. Hãy thử với filter hẹp, kiểm tra số User/Group và quan hệ được tạo, rồi mới mở rộng.

## 9. Đồng bộ từ LDAP hoặc Active Directory

LDAP Org provider có thể đọc dữ liệu từ OpenLDAP-compatible server, Active Directory hoặc FreeIPA. Provider hỗ trợ mapping thuộc tính LDAP thành User/Group entity.

Cài module:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-ldap
~~~

Cấu hình cơ bản:

~~~yaml
catalog:
  providers:
    ldapOrg:
      default:
        target: ldaps://directory.example.com
        bind:
          dn: uid=backstage-reader,ou=service-accounts,dc=example,dc=com
          secret: ${LDAP_SECRET}
        users:
          - dn: ou=people,dc=example,dc=com
            options:
              scope: sub
              filter: (uid=*)
            map:
              rdn: uid
              name: uid
              displayName: cn
              email: mail
              memberOf: memberOf
        groups:
          - dn: ou=groups,dc=example,dc=com
            options:
              scope: sub
              filter: (objectClass=groupOfNames)
        schedule:
          frequency: PT1H
          timeout: PT15M
~~~

Các phần cần tùy chỉnh theo directory thực tế:

- target: URL LDAP/LDAPS.
- bind: tài khoản đọc và secret dùng để xác thực.
- users.dn, groups.dn: cây thư mục cần đọc.
- options.filter: lọc các entry cần nhập, ví dụ loại tài khoản bị vô hiệu hóa hoặc group không liên quan.
- map: ánh xạ LDAP attributes sang metadata/profile/membership của entity.
- schedule: chu kỳ đồng bộ.

LDAP attribute names thay đổi theo vendor/schema. Ví dụ memberOf, member, uid, cn, mail có thể khác giữa Active Directory và OpenLDAP. Cần kiểm tra attribute thật trong directory trước khi chốt mapping. Khi đọc User và Group từ cùng provider block, provider có thể phát hiện membership dựa trên memberOf. Nếu directory dùng thuộc tính member để biểu diễn nhóm lồng nhau, hãy ánh xạ nó sang parent/children theo schema Group; đừng nhầm danh sách DN của User với danh sách Group con.

Dùng LDAPS hoặc TLS phù hợp, xác minh certificate của directory và giới hạn tài khoản bind ở quyền đọc cần thiết. Tránh tắt xác minh certificate trong production chỉ để vượt qua lỗi kết nối.

## 10. Chọn nguồn tổ chức và tránh đồng bộ trùng

| Nguồn | Thích hợp khi | Điểm cần chú ý |
| --- | --- | --- |
| GitHub Organization | Nhóm kỹ thuật và team được quản lý trong GitHub | Provider nhập User/Group, không cung cấp auth; quyền API và verified email cần được kiểm tra |
| GitLab | Cơ cấu nhóm, subgroup và membership được quản lý trong GitLab | Có semantics kế thừa/invited group; cần read_api và giới hạn group |
| Microsoft Entra ID | Danh bạ nhân viên, nhóm Microsoft 365/security group | Microsoft Graph permissions, filter và quy mô tenant |
| LDAP/Active Directory | Directory doanh nghiệp là nguồn chuẩn | DN, LDAP schema, memberOf/member mapping và TLS |
| Custom Entity Provider | Nguồn HR/CMDB nội bộ hoặc nhiều nguồn cần hợp nhất | Phải tự định nghĩa mapping, identity, ownership và lifecycle |

Một tổ chức có thể dùng nhiều provider, nhưng cần xác định rõ **nguồn có thẩm quyền cho từng loại dữ liệu**. Ví dụ:

- Entra là nguồn chuẩn cho User và email công ty.
- GitHub là nguồn chuẩn cho team kỹ thuật và repository membership.
- HR system là nguồn chuẩn cho trạng thái nhân sự và ngày nghỉ việc.
- Backstage descriptor trong Git là nguồn chuẩn cho Component owner.

Nếu nhiều provider cùng phát một entity reference, Catalog có thể gặp conflict hoặc dữ liệu bị provider này ghi đè/xóa theo lifecycle. Hãy dùng namespace/provider ID có chủ đích, transformer để chuẩn hóa dữ liệu và tránh cho hai provider quản lý cùng một User/Group identity nếu chưa có quy tắc hợp nhất rõ ràng.

## 11. Ánh xạ danh tính đăng nhập với User entity

Đăng nhập và dữ liệu tổ chức là hai luồng riêng:

~~~mermaid
flowchart TD
    IDP["Identity Provider<br/>GitHub / Entra / Okta / OIDC"]
    IDP --> AUTH["Backstage Auth Provider<br/>Xác minh người đăng nhập"]
    AUTH --> RES["Sign-in Resolver<br/>Ánh xạ external identity"]
    RES --> USER["Backstage User Entity Ref<br/>user:default/mai"]
    ORG["Org Entity Provider<br/>Đồng bộ User và Group"] --> CAT["Software Catalog"]
    USER --> TOKEN["Backstage Identity Token<br/>user ref + ownership refs"]
    CAT --> RES
    TOKEN --> PLUGINS["Backstage plugins"]
~~~

### 11.1. Backstage identity gồm những gì?

Identity trong Backstage có hai thành phần quan trọng:

- **User entity reference:** định danh duy nhất của người đăng nhập, ví dụ user:default/mai.
- **Ownership references:** tập entity references mà người dùng được xem là sở hữu, thường gồm chính User và các Group membership.

Token Backstage mang thông tin identity. Trong mô hình token cũ, user ref nằm ở claim sub, ownership refs ở claim ent; với backend mới, ownership information được cung cấp qua user info API của auth backend. Khi tích hợp, luôn dùng entity reference đầy đủ, không dựa vào tên rút gọn như mai hoặc user:mai.

### 11.2. Sign-in resolver làm nhiệm vụ gì?

Resolver ánh xạ thông tin từ auth provider bên ngoài sang Backstage User. Ví dụ GitHub trả user ID, còn Catalog có User entity chứa annotation github.com/user-id. Resolver userIdMatchingUserEntityAnnotation có thể tìm đúng entity tương ứng.

Ví dụ cấu hình sign-in GitHub:

~~~yaml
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
~~~

User entity tương ứng có annotation:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: mai
  annotations:
    github.com/user-id: '12345678'
spec:
  profile:
    displayName: Mai Nguyen
  memberOf:
    - group:default/payments
~~~

Provider GitHub Org có thể nhập User/Group; GitHub Auth provider xác minh đăng nhập; resolver tìm User dựa trên annotation. Ba bước có mục đích khác nhau và cần được cấu hình đầy đủ.

### 11.3. Email resolver và giới hạn domain

Một số resolver có thể so khớp email profile với spec.profile.email hoặc lấy local part của email làm User name. Nếu dùng email, cần bảo đảm:

- Email do auth provider cung cấp là email đã xác minh hoặc được cấp từ nguồn tin cậy.
- Domain được giới hạn bằng allowedDomains nếu resolver hỗ trợ.
- Email không bị thay đổi hoặc tái sử dụng theo cách khiến người khác chiếm danh tính cũ.
- User name không bị trùng khi nhiều domain có cùng local part.

Email matching chỉ nên được dùng khi nguồn email có thẩm quyền và chính sách đăng nhập rõ ràng. Khi cần định danh bền vững, ưu tiên external immutable ID hoặc custom resolver kiểm tra nguồn identity đáng tin cậy.

### 11.4. Cẩn trọng với nhiều resolver

Một auth provider nên chỉ có một sign-in resolver trừ khi tổ chức có chủ đích cho phép nhiều phương thức đăng nhập. Nếu cùng một người có thể đăng nhập qua nhiều provider, các provider phải ánh xạ họ về cùng Backstage identity. Nếu không, một người có thể xuất hiện dưới hai User ref và nhận ownership claims khác nhau.

Không dùng guest auth trong production. Guest provider có thể hữu ích cho local development nhưng làm mọi người chia sẻ một danh tính chung, không phù hợp với cổng thông tin doanh nghiệp.

## 12. Membership và ownership references

Khi resolver dùng ctx.signInWithCatalogUser, Backstage có thể tra User entity và tính ownership references từ User cùng các relation memberOf trực tiếp tới Group.

Ví dụ User Mai có:

~~~yaml
spec:
  memberOf:
    - group:default/payments
    - group:default/oncall
~~~

Ownership references có thể gồm:

~~~text
user:default/mai
group:default/payments
group:default/oncall
~~~

Những reference này giúp plugin có thể xác định các entity thuộc phạm vi ownership của Mai. Tuy nhiên:

- Membership trong Catalog không tự tạo quyền IAM ở GitHub, GitLab, Kubernetes hoặc cloud.
- Group cha không nhất thiết được đưa vào ownership claims nếu chỉ có membership trực tiếp.
- Nếu cần membership kế thừa, phải xác định provider hoặc resolver sẽ tính toán nó.
- Khi User rời Group, cần đồng bộ membership mới và xem xét phiên/token đã phát hành trước đó theo cơ chế hết hạn/refresh.

Một user có thể thuộc nhiều Group trực tiếp, ví dụ team phát triển và nhóm trực vận hành. Điều đó không có nghĩa mọi Group có cùng quyền hoặc cùng trách nhiệm; policy của từng plugin/hệ thống phải diễn giải ownership theo mục đích cụ thể.

## 13. Quản lý vòng đời nhân sự và nhóm

Dữ liệu tổ chức luôn thay đổi: người mới gia nhập, chuyển team, đổi tên nhóm, nghỉ việc hoặc nhóm bị giải thể. Provider cần đồng bộ các thay đổi này theo schedule hoặc event.

| Sự kiện | Cập nhật Catalog | Việc cần kiểm tra |
| --- | --- | --- |
| Nhân viên mới | Tạo User và membership | Resolver có tìm được User sau khi họ đăng nhập? |
| Chuyển team | Cập nhật memberOf/members | Ownership refs cũ có còn hợp lệ? |
| Nhóm đổi tên | Cập nhật entity ref hoặc mapping theo provider | Các spec.owner và relation có còn trỏ đúng? |
| Nhóm bị giải thể | Xóa hoặc thay Group theo nguồn chuẩn | Component owner phải được chuyển giao trước |
| Nhân viên nghỉ việc | Disable identity ở IdP, đồng bộ User/membership | Session, token, quyền SCM và quyền runtime đã được thu hồi? |
| Nhà thầu hết hạn | Loại khỏi phạm vi provider hoặc đánh dấu theo chính sách | Không để account kỹ thuật hoặc external identity còn quyền |

Không nên chỉ xóa User entity khỏi Catalog rồi coi như đã offboard hoàn tất. Cần thu hồi phiên đăng nhập và quyền tại IdP, SCM, CI/CD, cloud và các hệ thống đích. Catalog giúp hiển thị trạng thái tổ chức và ownership, nhưng không thay thế quy trình offboarding bảo mật.

### 13.1. Provider ID và xóa entity

Entity provider có ID ổn định và sở hữu tập User/Group mà nó phát ra. Đổi provider ID hoặc gỡ provider có thể làm entity bị orphan hoặc bị xóa theo chiến lược provider của Catalog. Trước khi thay provider:

1. Xác định entity refs mà provider đang quản lý.
2. Kiểm tra có provider khác thay thế hay không.
3. Kiểm tra namespace/name có giữ nguyên không.
4. Quyết định giữ hay xóa entity khi provider ngừng hoạt động.
5. Thử thay đổi trên môi trường staging và quan sát Catalog trước khi áp dụng production.

Đặc biệt, không thay đổi metadata.name chỉ để hiển thị tên đẹp hơn. Dùng spec.profile.displayName cho tên hiển thị; giữ định danh ổn định để các spec.owner, memberOf và relation không bị đứt.

## 14. Bảo mật và quyền riêng tư

Dữ liệu tổ chức có thông tin cá nhân và quan hệ nội bộ. Khi đưa vào Catalog, chỉ nhập trường cần cho trải nghiệm developer portal.

- **Data minimization:** chỉ nhập tên hiển thị, email liên hệ công việc và membership cần thiết; không đưa số định danh nhạy cảm, thông tin cá nhân không liên quan hoặc thuộc tính HR bí mật vào metadata.
- **Credential:** token GitHub/GitLab, Microsoft Graph client secret và LDAP bind secret phải lưu ở secret manager/biến môi trường, không commit vào YAML.
- **Scope:** giới hạn organization/group/tenant/OU và quyền đọc theo nhu cầu.
- **Identity mapping:** dùng external immutable ID hoặc email đã xác minh; tránh ghép danh tính chỉ dựa vào tên hiển thị.
- **Offboarding:** đồng bộ việc vô hiệu hóa tài khoản và thu hồi quyền ở IdP/SCM/runtime.
- **RBAC:** không dùng spec.owner hay memberOf như cơ chế thay thế kiểm tra quyền ở hệ thống đích.
- **Audit:** theo dõi provider run, số User/Group được thêm/xóa, lỗi mapping và các thay đổi membership lớn.

Nếu ảnh profile hoặc email được lấy từ nguồn bên ngoài, kiểm tra chính sách hiển thị và khả năng truy cập trước khi đưa vào Catalog. User/Group profile chủ yếu phục vụ trải nghiệm hiển thị; không cần đưa mọi thuộc tính từ directory vào Backstage.

## 15. Điều tra lỗi User, Group và membership

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| Đăng nhập báo không tìm được User | Resolver không tìm thấy User entity phù hợp | So sánh external identity, annotation/email và entity ref |
| User có trong Catalog nhưng không có nhóm | Provider không đọc membership hoặc filter loại Group | Kiểm tra scope, memberOf, members và quyền API |
| Group không xuất hiện | Provider chưa cài, filter quá hẹp hoặc thiếu quyền đọc | Kiểm tra module, schedule, source filter và log |
| Group có nhưng cây cha/con sai | parent hoặc children không khớp, nguồn không cung cấp hierarchy | Đối chiếu DN/path/parent group và entity refs |
| User thuộc subgroup nhưng không có parent membership | Provider chỉ phát membership trực tiếp | Kiểm tra provider có tùy chọn kế thừa hay resolver có tính transitive không |
| Component owner không điều hướng được | spec.owner trỏ sai namespace/name hoặc Group chưa ingest | Tra cứu entity ref đầy đủ |
| Một người có hai User entity | Hai auth provider/resolver tạo định danh khác nhau | Chuẩn hóa immutable ID và chỉ dùng resolver phù hợp |
| Entity biến mất sau thay đổi provider | Provider ID bị đổi/gỡ hoặc nguồn không còn phát entity | Kiểm tra provider ownership và chiến lược orphan |
| Email User trống | Nguồn không cung cấp email hoặc token thiếu quyền | Kiểm tra provider transformer và permission |
| Đồng bộ directory quá chậm | Tenant lớn, schedule quá ngắn hoặc truy vấn quá rộng | Lọc dữ liệu, phân trang/incremental ingestion và điều chỉnh lịch |

### 15.1. Lỗi unable to resolve user identity

Lỗi này thường xuất hiện khi sign-in resolver không tìm thấy User tương ứng. Kiểm tra theo thứ tự:

1. Auth provider đã được cấu hình để hỗ trợ sign-in chưa?
2. Resolver đã được khai báo đúng trong provider config chưa?
3. External identity mà provider trả về là ID, username hay email?
4. User entity có tồn tại trong Catalog và có annotation/profile phù hợp không?
5. Namespace/name có khớp với resolver không?
6. Provider org data có chạy thành công và hoàn tất processing chưa?
7. Nếu dùng email, email có được xác minh và thuộc domain cho phép không?

Không bật dangerouslyAllowSignInWithoutUserInCatalog chỉ để che lỗi mapping trong production. Tùy chọn này có thể cho phép người chưa được onboard đăng nhập nếu không có kiểm tra bổ sung phù hợp.

### 15.2. Membership không phản ánh đúng

Khi người dùng thuộc team trong GitHub/GitLab nhưng Backstage không hiển thị, hãy xác minh nguồn có thật sự phát quan hệ đó không. Với LDAP, kiểm tra attribute memberOf/member; với GitLab, xác định membership trực tiếp, kế thừa hay invited group; với Entra, kiểm tra provider đang nhập User theo filter nào và có lấy direct group member hay không.

Sau khi sửa mapping, chờ provider refresh rồi đọc lại User/Group entity và relation. Không sửa thủ công một entity đang do provider quản lý vì lần đồng bộ tiếp theo có thể ghi đè thay đổi.

## 16. Checklist triển khai cơ cấu tổ chức

- [ ] Xác định nguồn có thẩm quyền cho User, Group và membership.
- [ ] Quy định namespace và cách đặt tên ổn định cho User/Group.
- [ ] Khai báo Group.spec.type theo taxonomy chung.
- [ ] Mọi Group có spec.children, kể cả nhóm không có children ([]).
- [ ] spec.parent chỉ trỏ tới một Group cha trực tiếp hoặc được bỏ nếu là root.
- [ ] User.spec.memberOf luôn có mặt; dùng [] nếu chưa thuộc nhóm.
- [ ] Membership trực tiếp và membership kế thừa được phân biệt rõ.
- [ ] spec.owner của Component/System/API trỏ tới Group/User tồn tại.
- [ ] Provider chỉ nhập dữ liệu trong phạm vi cần thiết.
- [ ] Credential và quyền đọc được giới hạn.
- [ ] Auth provider có sign-in resolver ánh xạ đúng external identity.
- [ ] Resolver không cho phép nhầm danh tính hoặc tài khoản ngoài phạm vi.
- [ ] Offboarding thu hồi quyền tại IdP và hệ thống runtime, không chỉ xóa Catalog entity.
- [ ] Provider ID và chính sách xóa/giữ entity được quản lý qua thay đổi có review.
- [ ] Theo dõi lỗi đồng bộ, membership drift và entity conflict.

## 17. Bài tập thực hành

Một tổ chức có cơ cấu:

- Engineering là đơn vị cha.
- Payments và Platform là hai team con của Engineering.
- Mai thuộc Payments.
- An thuộc Payments và On-call.
- Linh thuộc Platform và On-call.
- payment-api do Payments sở hữu.

Hãy thực hiện:

1. Viết Group entity cho Engineering, Payments, Platform và On-call.
2. Viết User entity cho Mai, An và Linh.
3. Khai báo parent, children, members và memberOf sao cho nhất quán.
4. Xác định các relation childOf, parentOf, memberOf, hasMember.
5. Xác định ownership references có thể được resolver chuẩn tạo cho An nếu chỉ tính membership trực tiếp.
6. Giải thích vì sao việc An thuộc Payments không tự động chứng minh An có quyền deploy production.
7. Chọn provider phù hợp nếu nguồn tổ chức là Microsoft Entra ID; nêu package, Graph permissions và cách lọc User/Group.

**Gợi ý đối chiếu:**

- Engineering có children: [group:default/payments, group:default/platform].
- Payments và Platform có parent: group:default/engineering; mỗi Group có children: [] nếu không có subgroup.
- An có memberOf: [group:default/payments, group:default/oncall].
- Group Payments có thể khai members: [user:default/mai, user:default/an]; On-call có An và Linh; Platform có Linh.
- Ownership refs trực tiếp của An gồm user:default/an, group:default/payments và group:default/oncall nếu resolver sử dụng membership chuẩn.
- Quyền deploy production phải được kiểm tra bởi permission/policy và hệ thống triển khai.
- Entra dùng @backstage/plugin-catalog-backend-module-msgraph, Microsoft Graph Application permissions GroupMember.Read.All và User.Read.All, filter phù hợp với tenant và lịch đồng bộ.

## 18. Ghi nhớ

- User mô tả một người; Group mô tả team hoặc đơn vị tổ chức.
- Group.spec.children là trường bắt buộc và chứa nhóm con trực tiếp; Group.spec.parent là nhóm cha trực tiếp, tối đa một parent.
- User.spec.memberOf là trường bắt buộc và chỉ mô tả nhóm thành viên trực tiếp.
- Group.spec.members mô tả User trực tiếp thuộc nhóm; parentOf/childOf mô tả cây tổ chức.
- Cây Group không đồng nghĩa membership kế thừa. Provider hoặc resolver phải thể hiện rõ nếu muốn tính membership bắc cầu.
- Org data provider nhập User/Group; auth provider xác minh đăng nhập; sign-in resolver ánh xạ external identity sang User entity.
- Ownership references giúp Backstage hiểu quan hệ sở hữu, nhưng không thay thế IAM/RBAC ở Git, CI/CD, Kubernetes hoặc cloud.
- Chọn một nguồn có thẩm quyền, chuẩn hóa định danh và quản lý vòng đời nhân sự/nhóm để Catalog luôn đáng tin cậy.

## Tài liệu tham khảo

1. [Backstage — Descriptor Format: Group and User](https://backstage.io/docs/features/software-catalog/descriptor-format/) — schema Group, User, profile, parent/children và membership.
2. [Backstage — Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/) — Backstage identity, ownership references và sign-in resolver.
3. [Backstage — GitHub Organizational Data](https://backstage.io/docs/integrations/github/org/) — GitHub Org provider, User/Group ingestion, schedule, webhook và transformers.
4. [Backstage — GitLab Organizational Data](https://backstage.io/docs/integrations/gitlab/org/) — GitLab Org provider, group/subgroup và membership inheritance.
5. [Backstage — Microsoft Entra Tenant Data](https://backstage.io/docs/integrations/azure/org/) — Microsoft Graph provider, filters, permissions và incremental ingestion.
6. [Backstage — LDAP Organizational Data](https://backstage.io/docs/integrations/ldap/org/) — LDAP provider, attribute mapping, membership và TLS.
7. [Backstage — Authentication](https://backstage.io/docs/auth/) — cấu hình auth provider và sign-in flow.
